import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from edutainment_researcher import load_used_topics
from miga import author_scene, block, place_host, render_shots
from original_episode import assemble, assembly_workspace
from retencion_entregas import rotate
from visual_originality import archive, fingerprint_scene, digest, save_json, MASTER


class MigaTests(unittest.TestCase):
    def test_material_focus_and_two_phases_reach_the_render_plan(self):
        from visual_originality import validate_scene
        sphere = {"shape":"sphere","pos":[0,0,0],"size":[1,1,1],"color":"#66bbaa",
                  "material":"glass","focus":True,"midPos":[0,1,0],"endPos":[1,1,0]}
        spec = {"camera":{"pos":[0,0,5],"at":[0,0,0],"fov":36,"move":"arc"},
                "sky":["#112233","#223344"],"nodes":[sphere,block([1,0,0],[1,1,1],"#334455"),
                block([-1,0,0],[1,1,1],"#445566")]}
        with patch("editorial_director._call_gemini_json",return_value=spec):
            scene = author_scene("La esfera sube y después se desplaza.")
        scene["strategy"] = "desplazamiento en dos fases"
        validate_scene(scene)
        self.assertEqual(sphere["keys"],[{"t":.48,"pos":[0,1,0]},{"t":1,"pos":[1,1,0]}])
        self.assertTrue(sphere["focus"])
        sphere["material"] = "inexistente"
        with self.assertRaisesRegex(ValueError,"Material"):
            validate_scene(scene)

    @unittest.skipUnless((Path(__file__).resolve().parents[1]/"motion_engine/node_modules/three").is_dir(),"Requiere el motor 3D")
    def test_local_control_finds_clipping_and_repairs_the_framing(self):
        from revision_local_miga import inspect_layout, prepare_layout, shot_jobs
        ball = dict(shape="sphere",pos=[0,0,0],size=[.5]*3,color="#cc8844",proof="pelota",
                    keys=[dict(t=1,pos=[1.6,0,0])])
        scene = dict(sky=["#112233","#334455"],camera=dict(pos=[0,0,3],at=[0,0,0],fov=32),
                     nodes=[ball])
        scenes=[scene]
        first=inspect_layout(shot_jobs(scenes,[0],24))[0]
        self.assertGreater(first["sujetos"][0]["fotogramas_recortados"],0)
        self.assertEqual(prepare_layout(scenes,[0],24)[0]["incidencias"],[])
        self.assertEqual(scenes[0]["nodes"][0]["keys"],ball["keys"])
        wall=block([0,0,.65],[2,2,.12],"#444444")
        scene["nodes"]=[dict(ball,keys=[]),wall]
        self.assertIn("pelota queda oculto",inspect_layout(shot_jobs([scene],[0],24))[0]["incidencias"])

    def test_identical_visual_review_is_reused_and_local_rejection_skips_ai(self):
        from PIL import Image
        from revision_miga import verify
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/"prueba"
            folder.mkdir()
            (folder/MASTER).write_bytes(b"master")
            save_json(folder/"DIRECCION_VISUAL.json",[])
            for name in ("PORTADA_TIKTOK_916.jpg","REVISION_PLANOS.jpg"):
                Image.new("RGB",(160,284),"#334455").save(folder/name)
            meta={"beats":[{"shot_id":"SH01","text":"pelota","start_sec":0,"end_sec":1}]}
            local={"estado":"conservar","sha256_master":digest(folder/MASTER),"planos":[{"id":"SH01","incidencias":[]}]}
            review={"planos":[{"id":"SH01","visible":True}],"portada_legible":True,
                    "repeticiones":[],"recomendacion":"conservar"}
            reply=json.dumps({"candidates":[{"content":{"parts":[{"text":json.dumps(review)}]}}]}).encode()
            import io
            with patch("revision_miga.inspect_master",return_value=local), patch("revision_miga.contact_sheet"), \
                 patch.dict(os.environ,{"GEMINI_API_KEY":"test"}), \
                 patch("revision_miga.urllib.request.urlopen",side_effect=lambda *a,**kw: io.BytesIO(reply)) as network:
                self.assertTrue(verify(folder,meta))
                self.assertTrue(verify(folder,meta))
                self.assertEqual(network.call_count,1)
                Image.new("RGB",(160,284),"#009966").save(folder/"PORTADA_TIKTOK_916.jpg")
                self.assertTrue(verify(folder,meta))
                self.assertEqual(network.call_count,2)
                local["estado"]="ajustar"
                local["planos"][0]["incidencias"]=["pelota oculta"]
                self.assertFalse(verify(folder,meta))
                self.assertEqual(network.call_count,2)

    def test_visual_revision_keeps_recording_boundaries_and_research(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            delivery = root / "entregas" / "piloto"
            delivery.mkdir(parents=True)
            (delivery / MASTER).write_bytes(b"version original")
            (delivery / "voz.mp3").write_bytes(b"voz aprobada")
            (delivery / "INVESTIGACION.md").write_text("Fuente editorial")
            words = [{"text": "Hola", "start": 0, "end": 1}]
            save_json(delivery / "WORD_BOUNDARIES.json", words)
            save_json(delivery / "SENTENCE_BOUNDARIES.json", words)
            save_json(delivery / "metadata.json", dict(audio_file="voz.mp3", serie="ingenieria", script="Hola", genre="E3"))
            save_json(delivery.parent / "piloto_AJUSTES.json", {"recomendacion": "ajustar"})

            def render(scenes, starts, duration, audio, captions, master, cover, *, cache):
                cache.mkdir()
                captions.touch()
                master.write_bytes(b"revision")

            with (
                patch("original_episode.__file__", str(root / "tools" / "original_episode.py")),
                patch("original_episode.load_history", return_value=[]),
                patch("ensamblador_final.probe_duration", return_value=1),
                patch("original_episode.timed_beats", return_value=[{"shot_id": "SH01", "start_sec": 0}]),
                patch("original_episode.design_scenes", return_value=[{}]),
                patch("original_episode.validate_scene"), patch("original_episode.check_strategies"),
                patch("ensamblador_final.generate_kinetic_ass"), patch("ensamblador_final.synthesize_broadcast_audio_master"),
                patch("miga.render", side_effect=render), patch("original_episode.describe_episode"),
                patch("original_episode.certify"), patch("original_episode.archive"),
                patch("pipeline_autonomo.synthesize_voiceover", side_effect=AssertionError("Locución duplicada")),
            ):
                result = assemble(delivery, Mock(), "auto")
            self.assertEqual(result.parent.name, "piloto_R2")
            self.assertEqual(result.read_bytes(), b"revision")
            self.assertEqual((delivery / MASTER).read_bytes(), b"version original")
            for name in ("voz.mp3", "WORD_BOUNDARIES.json", "SENTENCE_BOUNDARIES.json", "INVESTIGACION.md"):
                self.assertEqual((result.parent / name).read_bytes(), (delivery / name).read_bytes())
            self.assertFalse((delivery / ".render_miga").exists())

    def test_resumed_topic_remains_used_after_its_master_rotates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            deliveries = root / "entregas"
            for name in ("certificado", "borrador"):
                folder = deliveries / name
                folder.mkdir(parents=True)
                save_json(folder / "metadata.json", {"topic_id": name, "title": name})
            archive(root, {"sha256": "0" * 64, "episode": "certificado", "shots": [{"strategy": "prueba"}]})
            used = load_used_topics(root / "temas.json", deliveries)
            self.assertEqual(used, {"used_ids": {"certificado"}, "used_titles": ["certificado"]})

    def test_cleanup_waits_for_success_and_respects_other_deliveries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            delivery = root / "episodio"
            stale = delivery / ".montaje-a1b2c3d4"
            other = root / "otro" / ".montaje-a1b2c3d4"
            stale.mkdir(parents=True)
            other.mkdir(parents=True)
            link = delivery / ".montaje-01234567"
            link.symlink_to(other, target_is_directory=True)
            with self.assertRaises(RuntimeError), assembly_workspace(delivery, root) as current:
                raise RuntimeError("interrupción")
            self.assertFalse(current.exists())
            self.assertTrue(stale.is_dir())
            with assembly_workspace(delivery, root):
                self.assertTrue(stale.is_dir())
            self.assertFalse(stale.exists())
            self.assertTrue(link.is_symlink())
            self.assertTrue(other.is_dir())

    def test_resume_checks_the_scene_duration_engine_and_clip_contents(self):
        scenes = [{"sky": "azul"}, {"sky": "rojo"}]
        rendered = []
        interrupted = True
        engine = "primero"

        def render_batch(jobs, **kwargs):
            job = jobs[0]
            props = job["inputProps"]
            color = props["scenes"][0]["sky"]
            rendered.append(color)
            if interrupted and color == "rojo":
                return {}
            output = Path(job["outputLocation"])
            output.write_text(str(props["durationInFrames"]))
            return {str(output): output}

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("ensamblador_final._scene_source_hash", side_effect=lambda: engine),
            patch("remotion_renderer.render_remotion_batch", side_effect=render_batch),
            patch("miga.subprocess.check_output", side_effect=lambda args, **kw: Path(args[-1]).read_text()),
        ):
            cache = Path(tmp)
            with self.assertRaisesRegex(RuntimeError, "2/2"):
                render_shots(scenes, [0, 12], 24, cache)
            interrupted = False
            playlist = render_shots(scenes, [0, 12], 24, cache)
            self.assertEqual(rendered, ["azul", "rojo", "rojo"])
            self.assertEqual(playlist.read_text().count("duration 0.500000000"), 2)
            rendered.clear()
            render_shots(scenes, [0, 12], 24, cache)
            self.assertEqual(rendered, [])
            next(cache.glob("SH01-*.mp4")).write_text("dañado")
            render_shots(scenes, [0, 12], 24, cache)
            scenes[0]["sky"] = "verde"
            render_shots(scenes, [0, 12], 24, cache)
            render_shots(scenes, [0, 12], 25, cache)
            engine = "actualizado"
            render_shots(scenes, [0, 12], 25, cache)
            self.assertEqual(rendered, ["azul", "verde", "rojo", "verde", "rojo"])

    def test_truncated_shot_cannot_be_reused(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("ensamblador_final._scene_source_hash", return_value="motor"),
            patch("remotion_renderer.render_remotion_batch",
                  side_effect=lambda jobs, **kw: {jobs[0]["outputLocation"]: True}),
            patch("miga.subprocess.check_output", return_value="11"),
        ):
            cache = Path(tmp)
            with self.assertRaisesRegex(RuntimeError, "11 de 12"):
                render_shots([{}], [0], 12, cache)
            self.assertEqual(list(cache.glob("*.sha256")), [])

    def test_costume_cannot_mask_a_repeated_set(self):
        prop = block([1,1,0],[1,1,1],"#ffaaee")
        def scene(x):
            value = {"nodes":[prop],"host":{"pos":[x,0,0],"outfit":[prop]}}
            place_host(value)
            return value
        self.assertEqual(fingerprint_scene(scene(1)), fingerprint_scene(scene(-1)))

    def test_rotation_preserves_pending_recent_and_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folders=[]
            history=[]
            for i in range(1,6):
                folder=root/"entregas"/f"2026-12-0{i}_EDU"
                folder.mkdir(parents=True)
                master=folder/MASTER
                master.write_bytes(bytes([i]))
                (folder/"VIDEO_QC_SAFEZONE.mp4").write_bytes(b"proxy")
                os.utime(master,(i,i))
                (folder/"metadata.json").write_text("{}")
                folders.append(folder)
                history.append({"sha256":digest(master),"shots":[{"strategy":"s"}]})
            (folders[1]/"WHATSAPP_PENDIENTE").touch()
            with patch("retencion_entregas.load_history",return_value=history):
                rotate(root,apply=True)
                rotate(root,apply=True)
            self.assertTrue(all((f/MASTER).is_file() for f in folders))
            self.assertEqual([(f/"VIDEO_QC_SAFEZONE.mp4").exists() for f in folders],[False,True,False,True,True])
            self.assertTrue(all((f/"metadata.json").exists() for f in folders))
