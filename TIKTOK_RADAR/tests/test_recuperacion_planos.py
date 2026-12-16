import copy
import io
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import miga
import visual_originality as visual
from whatsapp_monitor import read_production_status, write_production_status


def model_scene(x):
    return {
        "sky": ["#334455", "#667788"], "camera": {"pos":[0,1,5], "at":[0,0,0]},
        "nodes": [miga.block([x,0,0], [1,1,1], "#334455"),
                  miga.block([0,1,0], [.2,.2,.2], "#ffee99"),
                  miga.block([0,2,0], [.6,.3,.6], "#668899")],
    }


class RecuperacionPlanosTests(unittest.TestCase):
    def test_design_uses_a_responsive_model_after_quota_and_a_partial_reply(self):
        import editorial_director as director
        calls = []
        def request(req, **kwargs):
            model = req.full_url.split("/models/")[1].split(":")[0]
            calls.append(model)
            if model == "gemini-4-hydrogen":
                raise HTTPError("", 429, "Cuota", {}, None)
            payload = {"sky":[]} if model == "gemini-flash-lite-latest" else {"nodes":[1]}
            response = {"candidates":[{"content":{"parts":[{"text":json.dumps(payload)}]}}]}
            return io.BytesIO(json.dumps(response).encode())
        with (patch.dict("os.environ", {"GEMINI_API_KEY":"prueba"}), patch.object(director, "_LAST_JSON_MODEL", None),
              patch("urllib.request.urlopen", side_effect=request), patch("time.sleep")):
            for _ in range(2):
                self.assertEqual(director._call_gemini_json("Escena", response_schema={"required":["nodes"]}), {"nodes":[1]})
        self.assertEqual(calls, ["gemini-4-hydrogen","gemini-flash-lite-latest","gemini-3.5-flash","gemini-3.5-flash"])

    def test_director_declares_the_subject_and_the_moving_part(self):
        scene = dict(model_scene(1), subjectIndex=0, evidence=[{"nodeIndex":2,"name":"Tope de la válvula"}],
                     motion={"nodeIndex":1, "field":"rot", "end":[0,0,40]})
        with patch("editorial_director._call_gemini_json", return_value=copy.deepcopy(scene)) as api:
            built = miga.author_scene("Se abre la válvula junto al depósito.")
        schema = api.call_args.kwargs["response_schema"]
        self.assertIn("subjectIndex", schema["required"])
        self.assertIn("motion", schema["required"])
        self.assertTrue(built["nodes"][0]["focus"])
        self.assertTrue(built["nodes"][1]["focus"])
        self.assertEqual(built["nodes"][2]["proof"], "Tope de la válvula")
        self.assertEqual(built["nodes"][1]["keys"], [{"t":1, "rot":[0,0,40]}])
        visual.validate_scene(dict(built, strategy="Abrir la válvula"))
        for index in (-1, 3, False):
            with patch("editorial_director._call_gemini_json", return_value=dict(scene, subjectIndex=index)):
                with self.assertRaisesRegex(ValueError, "índice"):
                    miga.author_scene("La válvula.")
        with patch("editorial_director._call_gemini_json", return_value=None):
            with self.assertRaisesRegex(ValueError, "servicios de diseño"):
                miga.author_scene("La válvula.")
        swing = dict(scene, motion={"nodeIndex":1, "field":"rot", "mid":[0,0,40], "end":[0,0,0]})
        with patch("editorial_director._call_gemini_json", return_value=copy.deepcopy(swing)):
            keys = miga.author_scene("La aguja vuelve al cero.")["nodes"][1]["keys"]
        self.assertEqual([k["rot"][2] for k in keys], [40, 0])

    def test_unavailable_first_shot_preserves_a_finished_later_shot(self):
        later_started = threading.Event()
        plan = dict(treatment="Recorrer el taller", setting="Taller de válvulas",
                    strategies=["Cerrar la llave", "Vaciar el conducto"], locations=["Entrada", "Desagüe"])
        meta = dict(title="Ensayo de caudal", beats=[{"text":"Cierro la llave."},{"text":"Sale el agua."}])
        def scene(x):
            built = model_scene(x)
            built["nodes"][1]["keys"] = [{"t":1, "pos":[0,2,0]}]
            return built
        def interrupted(prompt, **kwargs):
            if "exactamente 2 planos" in prompt:
                return plan
            if "Audita únicamente" in prompt:
                return {"approved":True, "repeats":[]}
            if "Acción obligatoria: Vaciar" in prompt:
                later_started.set()
                return scene(2)
            self.assertTrue(later_started.wait(5))
            return None
        with tempfile.TemporaryDirectory() as tmp:
            checkpoint = Path(tmp) / "diseno.json"
            with patch("editorial_director._call_gemini_json", side_effect=interrupted):
                with self.assertRaisesRegex(RuntimeError, "plano 1/2.*servicios de diseño"):
                    visual.design_scenes(meta, [], checkpoint)
            state = visual.read_json(checkpoint)
            self.assertIn("servicios de diseño",state["layout_feedback"]["0"])
            saved = state["scenes"]
            self.assertIsNone(saved[0])
            self.assertEqual(saved[1]["strategy"], "Vaciar el conducto")
            new_history = [dict(sha256="otro",setting="Puerto",shots=[],treatment="Muelle")]
            with patch("editorial_director._call_gemini_json", return_value=scene(1)) as api, \
                 patch("visual_originality.strategy_conflicts",return_value=[]) as recheck:
                completed = visual.design_scenes(meta, new_history, checkpoint)
            recheck.assert_called_once()
            self.assertEqual(api.call_count, 1)
            self.assertEqual(completed[1], saved[1])
            self.assertEqual([s["strategy"] for s in completed], plan["strategies"])

    def test_interrupted_range_resumes_on_the_original_frame_clock(self):
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "reloj.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=96x160:rate=24",
                            "-frames:v","12","-c:v","libx264","-crf","0",str(source)], check=True)
            def render(jobs, **kwargs):
                job = jobs[0]
                self.assertEqual(job["inputProps"]["durationInFrames"], 12)
                first, last = job["frameRange"]
                calls.append((first, last))
                if len(calls) == 2:
                    return {}
                clip = job["outputLocation"]
                subprocess.run(["ffmpeg","-v","error","-i",str(source),"-vf",
                                f"trim=start_frame={first}:end_frame={last+1},setpts=PTS-STARTPTS",
                                "-c:v","libx264","-crf","0",clip], check=True)
                return {clip:True}
            with (patch.object(miga, "FRAMES_PER_SEGMENT", 5), patch.object(miga, "FRAME_SIZE", (96,160)),
                  patch("remotion_renderer.render_remotion_batch", side_effect=render)):
                clip = folder / "SH01.mp4"
                job = dict(inputProps={"durationInFrames":12})
                with self.assertRaisesRegex(RuntimeError, "fotogramas 5–9"):
                    miga.render_shot(job, clip, 12, "plano 1/1")
                self.assertFalse(clip.exists())
                miga.render_shot(job, clip, 12, "plano 1/1")
            self.assertEqual(calls, [(0,4),(5,9),(5,9),(10,11)])
            self.assertTrue(miga.signed_clip(clip))
            def pixels(path):
                return subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-f","rawvideo","-"])
            self.assertEqual(pixels(clip), pixels(source))
            self.assertFalse(clip.with_suffix(".partes").exists())

    def test_resume_redesigns_only_the_occluded_scene_with_its_feedback(self):
        from revision_local_miga import LayoutCorrectionRequired
        meta = dict(title="Ensayo", serie="ingenieria", npc_suit="chaleco",
                    beats=[{"text":"Gira."}, {"text":"Se abre."}])
        plan = dict(treatment="Abrir por etapas", setting="Molino", locations=["Exterior","Canal"],
                    strategies=["Hacer girar las aspas", "Elevar la compuerta"])
        def build(prompt):
            scene = model_scene(1 if "aspas" in prompt else 2)
            scene["nodes"][0].update(focus=True, keys=[{"t":1, "rot":[0,0,35]}])
            return scene
        def inspect(scenes, starts, length):
            if scenes[0].get("oculto"):
                raise LayoutCorrectionRequired([{"incidencias":["compuerta oculta"]}])
        with (tempfile.TemporaryDirectory() as tmp, patch("editorial_director._call_gemini_json", return_value=plan),
              patch.object(visual, "strategy_conflicts", return_value=[]),
              patch.object(miga, "location_geometry", return_value=miga.block([0,-1,0], [4,.1,2], "#223344")),
              patch.object(miga, "author_scene", side_effect=build) as author,
              patch("revision_local_miga.prepare_layout", side_effect=inspect) as layout):
            checkpoint = Path(tmp) / "plan.json"
            initial = visual.design_scenes(meta, [], checkpoint, [17,29])
            saved = visual.read_json(checkpoint)
            saved["scenes"][1]["oculto"] = True
            visual.save_json(checkpoint, saved)
            author.reset_mock()
            layout.reset_mock()
            rebuilt = visual.design_scenes(meta, [], checkpoint, [17,29])
            author.assert_called_once()
            self.assertIn("compuerta oculta", author.call_args.args[0])
            self.assertEqual(initial[0], rebuilt[0])
            self.assertEqual(sorted(call.args[2] for call in layout.call_args_list), [17,29,29])

    def test_failed_turn_has_no_receipt_or_master_from_an_earlier_turn(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "estado.json"
            write_production_status(dict(state="completed", final_mp4="anterior.mp4",
                                         whatsapp_attachment_sent=True, qc_score=90, completed_at="antes"), path)
            write_production_status(dict(state="running", started_at="ahora", title="Pelton"), path)
            write_production_status(dict(state="failed", last_error="plano 5/9"), path)
            status = read_production_status(path)
            self.assertEqual(status["title"], "Pelton")
            self.assertEqual(status["last_error"], "plano 5/9")
            self.assertTrue({"final_mp4", "whatsapp_attachment_sent", "qc_score", "completed_at"}.isdisjoint(status))
