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
    def test_same_script_revision_compares_every_other_edition(self):
        from original_episode import history_for_revision
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)/"pelton"
            base.mkdir()
            (base/MASTER).write_bytes(b"original")
            save_json(base/"metadata.json",{"script":"El agua baja."})
            sha = digest(base/MASTER)
            history = [{"sha256":sha},{"sha256":"otra"}]
            meta = dict(revision_de=base.name,sha256_revision_de=sha,script="El agua baja.")
            target = base.with_name("pelton_R2")
            self.assertEqual(history_for_revision(target,meta,history),history[1:])
            with self.assertRaisesRegex(ValueError,"guion"):
                history_for_revision(target,dict(meta,script="Otro episodio."),history)

    def test_apron_has_a_bib_ties_and_front_pocket(self):
        from miga import contextual_outfit
        outfit = contextual_outfit("delantal de organizadora")
        self.assertIn([.31,.24,.033],[p["size"] for p in outfit if p.get("material")=="cloth"])
        self.assertEqual(sum(p["size"]==[.045,.21,.045] for p in outfit),2)
        self.assertIn([.14,.10,.022],[p["size"] for p in outfit])

    def test_karlo_introduction_is_in_the_script_and_the_first_action(self):
        from pipeline_autonomo import introduce_presenter, generate_monetizable_storyboard
        action = "La aguja gira al pasar el imán."
        draft = f"¡Mira esto! {action} Ahora invierto el imán."
        item = dict(genre="E3_INGENIERIA_MENTE", title="La aguja", source_name="Museo",
                    content_mode="edutainment_3d_npc", visual_style="blocky_scholar_cinema", article_text=action)
        with patch("pipeline_autonomo.generate_edutainment_3d_script", return_value=draft):
            board = generate_monetizable_storyboard(item)
        self.assertEqual(board["script"], f"Soy Karlo. {draft}")
        self.assertEqual(board["beats"][0]["text"], f"Soy Karlo. ¡Mira esto! {action}")
        self.assertEqual(board["shots"][0]["action"], board["beats"][0]["text"])
        self.assertEqual(" ".join(b["text"] for b in board["beats"]), board["script"])
        self.assertEqual(introduce_presenter(board["script"]), board["script"])
        self.assertEqual(introduce_presenter("¡Mira esto! ¿Coinciden? Soy Karlo. Abro el registro."),
                         "Soy Karlo. ¡Mira esto! ¿Coinciden? Abro el registro.")
        self.assertEqual(introduce_presenter("¡Mira esto! Soy Miga y traigo un imán."),
                         "Soy Karlo. ¡Mira esto! Traigo un imán.")
        news = dict(item, genre="G3_IA_HARDWARE", content_mode="news", visual_style="")
        with patch("pipeline_autonomo.generate_dynamic_news_script", return_value=action):
            self.assertEqual(generate_monetizable_storyboard(news)["script"], "Soy Karlo. " + action)

        for opening in ("¡Mira esto! Soy Miga.", "Me llamo Karlo. ¡Mira esto!", "Yo soy Karlo.",
                        "Soy Karlo, ¡mira esto!", "¡Mira esto! Soy Karlo y acerco el imán."):
            with self.subTest(opening=opening), patch("pipeline_autonomo.generate_edutainment_3d_script",
                                                      return_value=f"{opening} {action} Ahora lo retiro."):
                board = generate_monetizable_storyboard(item)
                first = board["beats"][0]["text"]
                self.assertIn("Karlo", first)
                self.assertIn("imán", first)
                self.assertEqual(board["shots"][0]["action"], first)
                self.assertEqual(" ".join(b["text"] for b in board["beats"]), board["script"])

    def test_reaction_waits_for_the_result_and_is_optional(self):
        from miga import SCENE_SCHEMA

        def joints(**direction):
            scene = {"nodes": [], "host": {"pos": [0,0,0]}, **direction}
            place_host(scene)
            return [part for part in scene["nodes"][0]["children"] if part.get("keys")]

        self.assertIn("react", SCENE_SCHEMA["properties"]["gesture"]["enum"])
        self.assertEqual(joints(), joints(gesture="rest"))
        for cue in (None, 0, .99, True, "tarde"):
            with self.subTest(cue=cue), self.assertRaisesRegex(ValueError,"reactionAt"):
                joints(gesture="react", reactionAt=cue)
        for cue in (.25, .85):
            moving = joints(gesture="react", reactionAt=cue)
            self.assertEqual(len(moving), 3)
            for joint in moving:
                hold, peak, settle = joint["keys"]
                self.assertEqual(hold, {"t": cue, "rot": joint["rot"]})
                self.assertTrue(cue < peak["t"] < settle["t"] == 1)
                self.assertNotEqual(peak["rot"], hold["rot"])

    def test_puck_greeting_and_subtitles_share_the_recorded_timeline(self):
        import asyncio
        import subprocess
        from audio_generator import generate_presented_speech
        from pipeline_autonomo import synthesize_voiceover

        def render_body(text, path, **kwargs):
            self.assertEqual(text,"Se inclina.")
            self.assertTrue(kwargs["require_gemini"])
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","sine=frequency=440:duration=1",
                            str(path)],check=True)
            save_json(path.parent/"WORD_BOUNDARIES.json",
                      [{"text":"Se","start":.12,"end":.4},{"text":"inclina.","start":.45,"end":.96}])
            from audio_generator import write_voice_profile
            write_voice_profile(path, {"body":{"provider":"gemini", "voice":"Puck"}})
            return 1

        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)/"locucion.wav"
            script = "Soy Karlo. Se inclina."
            with patch("audio_generator.generate_speech",side_effect=render_body):
                duration = generate_presented_speech(script,out)
            self.assertAlmostEqual(duration,2.1805,places=2)
            words = json.loads((out.parent/"WORD_BOUNDARIES.json").read_text())
            self.assertEqual([w["text"] for w in words],script.split())
            self.assertAlmostEqual(words[2]["start"],1.3005,places=2)
            from audio_generator import read_voice_profile
            profile = read_voice_profile(out)
            self.assertEqual(profile["greeting"]["voice"], profile["body"]["voice"])
            self.assertEqual(profile["body"]["provider"], "gemini")
            with patch("audio_generator.generate_speech_gemini", return_value=False), \
                 patch("audio_generator._generate_speech_edge_async") as edge:
                with self.assertRaisesRegex(RuntimeError, "Gemini Puck"):
                    asyncio.run(synthesize_voiceover(script,out,require_puck=True))
                edge.assert_not_called()
            self.assertEqual(read_voice_profile(out), profile)

    def test_location_repeats_physical_parts_without_moving_the_experiment(self):
        from miga import location_geometry
        stone = {"shape":"box","color":"#988470","pos":[-.6,.12,-.3],"size":[.1,.1,.1],
                 "count":3,"step":[.15,0,0],"material":"wood"}
        design = {"ground":"#447733","landmarks":[{"name":name,"pieces":[stone]} for name in
                                                ("Canal","Bancal","Muro de piedra")]}
        scene = {"strategy":"Se abre la compuerta","camera":{"pos":[3,1,0],"at":[0,0,0],"fov":36},
                 "nodes":[block([0,-.4,0],[3,.2,2],"#555555")]}
        with patch("editorial_director._call_gemini_json",return_value=design):
            group = location_geometry("Huerta","Canal",scene)
        self.assertEqual(group["rot"],[0,90,0])
        self.assertLess(group["pos"][0],0)
        self.assertEqual(group["pos"][1],-.5)
        self.assertEqual(len(scene["nodes"]),1)
        self.assertEqual([p["pos"][0] for p in group["children"][1]["children"]],[-.6,-.45,-.3])
        self.assertEqual(group["children"][1]["children"][0]["material"],"wood")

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
        scene["lighting"] = dict(key="#ffe1aa",fill="#809bbf",rim="#ffac61",exposure=.9)
        validate_scene(scene)
        with self.assertRaisesRegex(ValueError,"iluminación"):
            validate_scene(dict(scene,lighting={**scene["lighting"],"exposure":8}))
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
            meta={"serie":"ingenieria","beats":[{"shot_id":"SH01","text":"pelota","start_sec":0,"end_sec":1}]}
            local={"estado":"conservar","sha256_master":digest(folder/MASTER),"planos":[{"id":"SH01","incidencias":[]}]}
            review={"planos":[{"id":"SH01","visible":True}],"portada_legible":True,
                    "repeticiones":[],"recomendacion":"conservar"}
            reply=json.dumps({"candidates":[{"content":{"parts":[{"text":json.dumps(review)}]}}]}).encode()
            import io
            with patch("revision_miga.inspect_master",return_value=local), patch("revision_miga.contact_sheet"), \
                 patch.dict(os.environ,{"GEMINI_API_KEY":"test"}), \
                 patch("revision_miga.urllib.request.urlopen",side_effect=lambda *a,**kw: io.BytesIO(reply)) as network:
                self.assertTrue(verify(folder,meta))
                visual_path = folder / "REVISION_VISUAL.json"
                previous = json.loads(visual_path.read_text())
                self.assertEqual(previous.pop("sha256_portada"), digest(folder / "PORTADA_TIKTOK_916.jpg"))
                save_json(visual_path, previous)
                self.assertTrue(verify(folder,meta))
                self.assertEqual(json.loads(visual_path.read_text())["sha256_portada"], digest(folder / "PORTADA_TIKTOK_916.jpg"))
                self.assertEqual(network.call_count,1)
                Image.new("RGB",(160,284),"#009966").save(folder/"PORTADA_TIKTOK_916.jpg")
                self.assertTrue(verify(folder,meta))
                self.assertEqual(network.call_count,2)
                local["estado"]="ajustar"
                local["planos"][0]["incidencias"]=["pelota oculta"]
                self.assertFalse(verify(folder,meta))
                self.assertEqual(network.call_count,2)
                local["estado"]="conservar"
                meta["setting"]="Presa del valle"
                review.update(escenario_reconocible=False,observacion_escenario="Se ve una vitrina de estudio.")
                reply=json.dumps({"candidates":[{"content":{"parts":[{"text":json.dumps(review)}]}}]}).encode()
                self.assertFalse(verify(folder,meta))
                checked=json.loads((folder/"REVISION_VISUAL.json").read_text())
                self.assertEqual(checked["recomendacion"],"ajustar")

    def test_karlo_review_requires_visible_opening_and_ordered_reaction(self):
        import io
        from PIL import Image
        from revision_miga import verify
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"montaje"
            folder.mkdir()
            (folder/MASTER).write_bytes(b"karlo")
            save_json(folder/"DIRECCION_VISUAL.json", [{"location":"Muelle", "reactionAt":.65}])
            for name in ("PORTADA_TIKTOK_916.jpg","REVISION_PLANOS.jpg"):
                Image.new("RGB",(160,284)).save(folder/name)
            beat = dict(shot_id="SH01",text="Soy Karlo. Se inclina.",start_sec=0,end_sec=1)
            meta = dict(serie="ingenieria",presenter="Karlo",setting="Puerto",beats=[beat])
            local = dict(estado="conservar",sha256_master=digest(folder/MASTER),planos=[])
            row = dict(id="SH01",visible=True,lugar_visible=True,detalle_lugar="Bolardo junto a la grúa.")
            review = dict(planos=[row],portada_legible=True,repeticiones=[],recomendacion="conservar",
                          escenario_reconocible=True,observacion_escenario="Grúa y muelle.")
            def response(*args, **kwargs):
                data = {"candidates":[{"content":{"parts":[{"text":json.dumps(review)}]}}]}
                return io.BytesIO(json.dumps(data).encode())
            with patch("revision_miga.inspect_master",return_value=local), patch("revision_miga.contact_sheet"), \
                 patch.dict(os.environ,{"GEMINI_API_KEY":"test"}), patch("urllib.request.urlopen",side_effect=response):
                with self.assertRaisesRegex(RuntimeError,"revisión visual"):
                    verify(folder,meta)
                # Un servicio que omite su dictamen no ha rechazado la toma.
                review["apertura_con_accion"], row["reaccion_posterior"] = True, True
                row.pop("visible")
                with self.assertRaisesRegex(RuntimeError, "revisión visual"):
                    verify(folder, meta)
                self.assertEqual(json.loads((folder / "REVISION_VISUAL.json").read_text())["estado"],
                                 "pendiente de revisión")
                row["visible"] = True
                with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
                    with self.assertRaisesRegex(RuntimeError, "GEMINI_API_KEY"):
                        verify(folder, meta)
                    self.assertEqual((folder.parent / ".revision_pendiente" / MASTER).read_bytes(), b"karlo")
                for opening, reaction in ((False, True),(True, False),(True, True)):
                    (folder/"REVISION_VISUAL.json").unlink(missing_ok=True)
                    review["apertura_con_accion"], row["reaccion_posterior"] = opening, reaction
                    self.assertEqual(verify(folder,meta),opening and reaction)
                row["lugar_visible"] = False
                (folder/"REVISION_VISUAL.json").unlink()
                self.assertFalse(verify(folder,meta))
                self.assertFalse(verify(folder,dict(meta,setting="")))

    def test_reference_strip_covers_older_and_unnamed_locations(self):
        from revision_miga import setting_references
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            history = []
            for i in range(9):
                folder = root/f"episodio-{i}"
                folder.mkdir()
                (folder/"PORTADA_TIKTOK_916.jpg").touch()
                history.append(dict(episode=folder.name,setting=f"Lugar {i}" if i else "",sha256=str(i)))
            references = setting_references(root, history, "8")
            self.assertEqual(set(references), {"episodio-0", *[f"Lugar {i}" for i in range(1,8)]})

    def test_corrected_master_inherits_comparison_images_from_its_feedback(self):
        from revision_miga import disputed_references
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work = root / "montaje"
            work.mkdir()
            references = {}
            for place in ("Muelle", "Banco", "Taller"):
                folder = root / place
                folder.mkdir()
                references[place] = folder / "PORTADA_AI_BASE.jpg"
                (folder / "REVISION_PLANOS.jpg").touch()
            pending = root / ".revision_pendiente"
            pending.mkdir()
            save_json(pending / "REVISION_VISUAL.json", dict(sha256_master="ajeno", repeticiones=["Taller"]))
            save_json(work / "REVISION_VISUAL.json", dict(sha256_master="nuevo", referencias_ampliadas=["Muelle"]))
            feedback = dict(sha256_master="rechazado", evidencia_de_repeticion=[{"referencia":"Banco"}])
            expanded = disputed_references(work, references, "nuevo", feedback)
            self.assertEqual(expanded, {k: references[k].with_name("REVISION_PLANOS.jpg") for k in ("Muelle", "Banco")})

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
            patch("miga.verify_frames", side_effect=lambda path, n, _: self.assertEqual(int(path.read_text()),n)),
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

    def test_egl_cache_depends_on_the_camera_and_ignores_browser_assets(self):
        from visual_originality import digest as file_digest
        camera = "encuadre inicial"
        def source_digest(path):
            return camera if path.name == "MigaCamera.mjs" else file_digest(path)
        def draw(studio, scene, cameras, clip):
            clip.write_bytes(b"un fotograma")
        with tempfile.TemporaryDirectory() as temp, \
             patch("ensamblador_final._scene_source_hash", side_effect=AssertionError("recursos de Remotion")), \
             patch("visual_originality.digest", side_effect=source_digest), patch("original_scene_renderer.Studio"), \
             patch("original_scene_renderer.camera_tracks", return_value=[[{}]]), \
             patch("original_scene_renderer.render_silent_shot", side_effect=draw) as render, \
             patch("miga.verify_frames", side_effect=lambda path, n, _: self.assertEqual(n,1)):
            for camera in ("frontal", "frontal", "lateral"):
                render_shots([{}], [0], 1, Path(temp), backend="egl")
            self.assertEqual(render.call_count, 2)

    def test_truncated_shot_cannot_be_reused(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("ensamblador_final._scene_source_hash", return_value="motor"),
            patch("remotion_renderer.render_remotion_batch",
                  side_effect=lambda jobs, **kw: {jobs[0]["outputLocation"]: True}),
            patch("miga.subprocess.run", return_value=Mock(stderr=b"",stdout=json.dumps({
                "streams":[dict(width=1080,height=1920,nb_frames="12")],
                "frames":[dict(best_effort_timestamp_time=i/24) for i in range(11)]}))),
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
        current, archived = scene(1), scene(-1)
        self.assertEqual(current["nodes"][-1]["character"], "Karlo")
        archived["nodes"][-1]["character"] = "Miga"
        self.assertEqual(fingerprint_scene(current), fingerprint_scene(archived))

    def test_rotation_preserves_pending_recent_and_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folders=[]
            for i in range(1,6):
                folder=root/"entregas"/f"2026-12-0{i}_EDU"
                folder.mkdir(parents=True)
                master=folder/MASTER
                master.write_bytes(bytes([i]))
                (folder/"VIDEO_QC_SAFEZONE.mp4").write_bytes(b"proxy")
                os.utime(master,(i,i))
                (folder/"metadata.json").write_text("{}")
                folders.append(folder)
                archive(root, {"episode":folder.name, "sha256":digest(master), "shots":[{"strategy":"s"}]})
            (folders[1]/"WHATSAPP_PENDIENTE").touch()
            rotate(root,apply=True)
            rotate(root,apply=True)
            self.assertTrue(all((f/MASTER).is_file() for f in folders))
            self.assertEqual([(f/"VIDEO_QC_SAFEZONE.mp4").exists() for f in folders],[False,True,False,True,True])
            self.assertTrue(all((f/"metadata.json").exists() for f in folders))

    def test_gemini_json_cools_down_rate_limited_models_and_author_scene_normalizes_llm_quirks(self):
        import io
        import urllib.error
        import editorial_director
        from visual_originality import validate_scene

        called_models = []

        def fake_urlopen(req, timeout=22):
            url = req.full_url
            m_name = url.split("/models/")[1].split(":")[0]
            called_models.append(m_name)
            if m_name in ("gemini-4-hydrogen", "gemini-flash-lite-latest"):
                raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
            payload = {
                "sky": ["#abc", "223344"],
                "lighting": {"key": "ffe1aa", "fill": "#809bbf", "rim": "#ffac61", "exposure": 1.45},
                "camera": {"pos": [0, 0, 5], "at": [0, 0, 0], "fov": 36},
                "nodes": [
                    {"shape": "box", "pos": [-1, 0, 0], "size": [1, 1, 1], "color": "#334455"},
                    {"shape": "box", "pos": [1, 0, 0], "size": [1, 1, 1], "color": "445566"},
                    {"shape": "sphere", "pos": [0, 0, 0], "size": [1, 1, 1], "color": "0x66bbaa"},
                ],
                "subjectIndex": 2,
                "motion": {"nodeIndex": 2, "field": "pos", "end": [0, 0.8, 0]},
            }
            body = json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]}).encode()
            return io.BytesIO(body)

        editorial_director._LAST_JSON_MODEL = None
        editorial_director._MODEL_COOLDOWN_UNTIL.clear()
        try:
            with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
                 patch("editorial_director.urllib.request.urlopen", side_effect=fake_urlopen):
                s1 = author_scene("La esfera sube.")
                editorial_director._LAST_JSON_MODEL = None  # incluso sin modelo preferido, respeta cooldown
                s2 = author_scene("La esfera vuelve a subir.")
            self.assertEqual(
                called_models[:4],
                ["gemini-4-hydrogen", "gemini-flash-lite-latest", "gemini-3.5-flash", "gemini-3.5-flash"],
            )
            s1["strategy"] = "subida normalizada"
            validate_scene(s1)
            self.assertEqual(s1["sky"], ["#aabbcc", "#223344"])
            self.assertEqual(s1["lighting"]["exposure"], 1.25)
            self.assertTrue(s1["nodes"][2]["focus"])
            self.assertEqual(s1["nodes"][2]["color"], "#66bbaa")
            self.assertEqual(s2["lighting"]["key"], "#ffe1aa")
        finally:
            editorial_director._LAST_JSON_MODEL = None
            editorial_director._MODEL_COOLDOWN_UNTIL.clear()

    @unittest.skipUnless((Path(__file__).resolve().parents[1]/"motion_engine/node_modules/three").is_dir(),"Requiere el motor 3D")
    def test_prepare_layout_pushes_occluding_scenery_behind_subject(self):
        from revision_local_miga import inspect_layout, prepare_layout, shot_jobs
        ball = dict(shape="sphere", pos=[0, 0, 0], size=[.6]*3, color="#ee7733", focus=True, proof="esfera",
                    keys=[dict(t=1, pos=[0, .35, 0])])
        scenery_wall = dict(
            scenery="Muro",
            pos=[0, 0, .55],
            size=[1, 1, 1],
            children=[block([0, 0, 0], [.55, 1.4, .12], "#445566")],
        )
        scene = dict(sky=["#112233", "#334455"], camera=dict(pos=[0, 0, 4.2], at=[0, 0, 0], fov=36),
                     nodes=[ball, scenery_wall])
        self.assertIn("esfera queda oculto", inspect_layout(shot_jobs([scene], [0], 24))[0]["incidencias"])
        scenes = [scene]
        fixed = prepare_layout(scenes, [0], 24)
        self.assertEqual(fixed[0]["incidencias"], [])
