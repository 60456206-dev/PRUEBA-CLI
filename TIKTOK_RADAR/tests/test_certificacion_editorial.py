import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import ejecutar_todo
import ensamblador_final
import original_episode as episode
import revision_miga as reviewer
import visual_originality as history
import whatsapp_monitor as monitor
from generador_portada import generate_tiktok_hashtags


class CertificacionEditorial(unittest.TestCase):
    def test_response_is_sampled_before_karlo_reacts_and_checked_before_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"episodio"
            folder.mkdir()
            master = folder/history.MASTER
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=90x160:r=24:d=1",
                            str(master)], check=True)
            Image.new("RGB",(180,320),"blue").save(folder/"PORTADA_TIKTOK_916.jpg")
            demo = dict(stage="resultado",mode="response",anchor="baja",cause="carga",effect="giro",
                        frames=24,action_frame=8,result_frame=16)
            scene = dict(location="Banco",reactionAt=16/23,experiment=demo)
            beat = dict(shot_id="SH01",text="La barra baja.",start_sec=0,end_sec=1,discovery_stage="resultado")
            meta = dict(title="Balanza",serie="ingenieria",presenter="Karlo",setting="Taller",
                        discovery={"resultado":beat["text"]},beats=[beat],shots=[dict(id="SH01",**scene)])
            history.save_json(folder/history.PLAN,[scene])
            history.save_json(folder/"metadata.json",meta)
            sha = history.digest(master)
            history.save_json(folder/"QC_AUDIT_REPORT.json",dict(verdict="PASS",sha256_master=sha))
            local = dict(estado="conservar",fotogramas=24,sha256_master=sha,planos=[])
            row = dict(id="SH01",visible=True,lugar_visible=True,detalle_lugar="Banco del taller",
                       reaccion_posterior=True,demostracion_clara=True,evidencia_observada="La barra se inclina.")
            report = dict(escenario_reconocible=True,observacion_escenario="Banco y balanza.",
                          apertura_con_accion=True,planos=[row],portada_legible=True,
                          repeticiones=[],recomendacion="conservar")

            def respond(request, **kwargs):
                schema = json.loads(request.data)["generationConfig"]["responseSchema"]
                required = schema["properties"]["planos"]["items"]["required"]
                self.assertIn("demostracion_clara",required)
                self.assertIn("evidencia_observada",required)
                payload = {"candidates":[{"content":{"parts":[{"text":json.dumps(report)}]}}]}
                return io.BytesIO(json.dumps(payload).encode())

            with patch.object(reviewer,"inspect_master",return_value=local), \
                 patch.dict(os.environ,{"GEMINI_API_KEY":"simulada"}), patch("urllib.request.urlopen",side_effect=respond):
                self.assertTrue(reviewer.verify(folder,meta))
            self.assertIsNotNone(monitor._reviewed_package_hashes(folder))
            audit = folder/"REVISION_VISUAL.json"
            checked = history.read_json(audit)
            for edits in ({"demostracion_clara":False},{"evidencia_observada":" "},{"demostracion_clara":None}):
                changed = {**row,**edits}
                if changed["demostracion_clara"] is None:
                    del changed["demostracion_clara"]
                history.save_json(audit,dict(checked,planos=[changed]))
                self.assertIsNone(monitor._reviewed_package_hashes(folder))
            history.save_json(audit,checked)
            demo["stage"]="prediccion"
            history.save_json(folder/"metadata.json",meta)
            self.assertIsNone(monitor._reviewed_package_hashes(folder))

    def test_title_backgrounds_fit_both_crops_and_caption_uses_published_title(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            base = Image.new("RGB", (1080, 1920), "#ffffff")
            base.save(folder / "PORTADA_AI_BASE.jpg")
            for title in ("La turbina", "¿Qué ocurre con la probabilidad de dos cumpleaños el mismo día?",
                          "¿Cómo influyó la presión del océano en el diseño del batiscafo?"):
                meta = {"genre": "E4", "title": title}
                episode.make_cover(folder, meta)
                with Image.open(folder / meta["cover_file"]) as cover:
                    box = ImageChops.difference(base, cover).getbbox()
                    self.assertIsNotNone(box)
                    left, top, right, bottom = reviewer.cover_crop_box(cover.size)
                    self.assertTrue(left <= box[0] < box[2] <= right and top <= box[1] < box[3] <= bottom)
                self.assertEqual(meta["tiktok_caption"], (folder / "HASHTAGS_TIKTOK.txt").read_text())
                self.assertIn(title, meta["tiktok_caption"])
        for genre, title, expected, excluded in [
            ("E4", "La paradoja de los cumpleaños", "#cumpleaños", ["#oceano", "#astronomia", "Datos físicos"]),
            ("G1", "Se inaugura una terminal de pasajeros", "#terminal", ["#boeing", "peritos", "#accidenteaereo"]),
            ("G1", "Boeing investiga una vibración en el ala", "#boeing", ["#accidenteaereo"]),
        ]:
            caption = generate_tiktok_hashtags(genre, title)["tiktok_caption"]
            self.assertIn(expected, caption)
            self.assertFalse(any(term in caption for term in excluded))

    def test_news_review_checks_the_actual_crop_and_shot_without_a_scene_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "episodio"
            folder.mkdir()
            master = folder / history.MASTER
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=90x160:r=24:d=1",
                            str(master)], check=True)
            Image.new("RGB", (180, 320), "blue").save(folder / "PORTADA_TIKTOK_916.jpg")
            meta = {"title":"Puerto", "presenter":"Karlo", "serie":"", "beat_timeline":[{"shot_id":"SH01", "text":"Llega el barco.",
                    "start_sec":0, "end_sec":1}]}
            history.save_json(folder / "metadata.json", meta)
            history.save_json(folder / "QC_AUDIT_REPORT.json", {
                "verdict":"PASS", "sha256_master":history.digest(master),
                "sha256_portada":history.digest(folder / "PORTADA_TIKTOK_916.jpg")})
            self.assertIsNone(monitor._reviewed_package_hashes(folder))
            review = {"planos":[{"id":"SH01","visible":True}], "repeticiones":[],
                      "portada_legible":True, "recomendacion":"conservar"}

            def respond(request, **kwargs):
                parts = json.loads(request.data)["contents"][0]["parts"]
                prompt = " ".join(part.get("text", "") for part in parts)
                self.assertIn("Llega el barco.", prompt)
                self.assertIn("Puerto", prompt)
                self.assertNotIn("pasador turquesa", prompt)
                views = [Image.open(io.BytesIO(base64.b64decode(part["inlineData"]["data"]))).size
                         for part in parts if "inlineData" in part]
                self.assertEqual(views[-2:], [(180, 320), (180, 240)])
                return io.BytesIO(json.dumps({"candidates":[{"content":{"parts":[{"text":json.dumps(review)}]}}]}).encode())

            with patch.dict(os.environ, {"GEMINI_API_KEY":"simulada"}), patch("urllib.request.urlopen", side_effect=respond):
                self.assertTrue(reviewer.verify(folder, meta))
                self.assertIsNotNone(monitor._reviewed_package_hashes(folder))
                for field in ("portada_legible", "visible"):
                    (folder / "REVISION_VISUAL.json").unlink()
                    if field == "visible":
                        review["planos"][0]["visible"] = False
                    review["portada_legible"] = field != "portada_legible"
                    self.assertFalse(reviewer.verify(folder, meta))
                    self.assertIsNone(monitor._reviewed_package_hashes(folder))

    def test_failed_candidate_preserves_approved_package_and_diagnostic_after_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            delivery = Path(tmp) / "episodio"
            delivery.mkdir()
            registry = Path(tmp) / "historial_visual"
            registry.mkdir()
            history.save_json(delivery / "metadata.json", {"title":"Puerto"})
            for name in (history.MASTER, "QC_AUDIT_REPORT.json", "WHATSAPP_RECIBO.json"):
                (delivery / name).write_bytes(b"original")
            rejected = {"verdict":"FAIL", "score":20, "errors":["subtítulos vacíos"]}

            def assemble(source):
                with episode.assembly_workspace(source, registry) as work:
                    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=90x160:d=0.5",
                                    "-f","lavfi","-i","sine=d=0.5", str(work / history.MASTER)], check=True)
                    episode.certify(work, source.with_name("episodio_R2"), {}, [], None, [])
            with patch("video_qc_inspector.VideoQCInspector.run_full_qc", return_value=rejected), \
                 patch.object(ejecutar_todo,"assemble_final_video",side_effect=assemble), \
                 patch.object(ejecutar_todo,"write_production_status") as status, \
                 patch("whatsapp_monitor.send_whatsapp_delivery") as send:
                with self.assertRaisesRegex(ejecutar_todo.QualityControlError,"subtítulos vacíos"):
                    ejecutar_todo.produce_single_genre("G1", custom_dir=str(delivery), skip_flow=True, send_whatsapp=False)
                send.assert_not_called()
            final = status.call_args.args[0]
            self.assertEqual(final["state"], "blocked_qc")
            report = history.read_json(Path(final["qc_report"]))
            self.assertEqual(report["entrega"], "episodio_R2")
            self.assertEqual(len(report["sha256_master"]), 64)
            self.assertEqual(report["errors"], ["subtítulos vacíos"])
            self.assertFalse(list(delivery.glob(".montaje-*")))
            for name in (history.MASTER, "QC_AUDIT_REPORT.json", "WHATSAPP_RECIBO.json"):
                self.assertEqual((delivery / name).read_bytes(), b"original")

    def test_duplicate_pixels_save_the_exact_phrase_reference_and_retry_take(self):
        import numpy as np
        rng = np.random.default_rng(39)
        sample = base64.b64encode(rng.bytes(12 * 192)).decode()
        shot = {"strategy":"Giro del mando", "geometry":"modelo", "frames":sample}
        for internal in (False, True):
            with self.subTest(internal=internal), tempfile.TemporaryDirectory() as tmp:
                source = Path(tmp) / "episodio"
                work = source / ".montaje-prueba"
                work.mkdir(parents=True)
                master = work / history.MASTER
                master.write_bytes(b"montaje repetido")
                (work / "voz.mp3").write_bytes(b"locucion")
                (work / "WORD_BOUNDARIES.json").write_text("[]")
                scenes = [shot, shot] if internal else [shot]
                previous = [] if internal else [{"episode":"puerto","shots":[shot]}]
                beats = [{"shot_id":f"SH{i+1:02d}", "text":f"Frase {i+1}."} for i in range(len(scenes))]
                meta = {"audio_file":"voz.mp3","beats":beats}
                packet, _ = episode.restore_visual_retry(source, source, work, "voz.mp3", "origen", "guion")
                with (patch("original_episode.subprocess.run"),
                      patch("original_episode.record", return_value={"sha256":history.digest(master),"shots":scenes}),
                      patch("video_qc_inspector.VideoQCInspector.run_full_qc",return_value={"verdict":"PASS"}),
                      self.assertRaises(episode.VisualCorrectionRequired)):
                    episode.certify(work,source,meta,[],None,previous,retry_packet=packet)
                resumed = source / "reanudacion"
                resumed.mkdir()
                _, feedback = episode.restore_visual_retry(source,source,resumed,"voz.mp3","origen","guion")
                self.assertEqual(feedback["frase"], beats[-1]["text"])
                self.assertEqual(feedback["plano"], beats[-1]["shot_id"])
                self.assertIn("esta entrega" if internal else "puerto SH01", feedback["referencia"])
                self.assertEqual(feedback["sha256_master"], history.digest(master))
                self.assertEqual((resumed / "voz.mp3").read_bytes(), b"locucion")
                self.assertEqual((resumed / "WORD_BOUNDARIES.json").read_text(), "[]")
                self.assertFalse((source / history.MASTER).exists())

    def test_public_rebuild_and_clean_flags_survive_the_visual_retry(self):
        folder = Path("episodio")
        with patch.object(episode, "assemble", side_effect=[episode.VisualCorrectionRequired("SH01"), folder]) as assemble:
            self.assertEqual(ensamblador_final.assemble_final_video(folder, True, True, "ffmpeg"), folder)
        self.assertEqual(len(assemble.call_args_list), 2)
        for call in assemble.call_args_list:
            self.assertEqual(call.kwargs, {"force_rebuild":True, "clean_cache":True})
