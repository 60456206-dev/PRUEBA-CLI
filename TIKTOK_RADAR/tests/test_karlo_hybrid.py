"""Contrato de montaje, cámara y entrega de los episodios híbridos."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
import hybrid_render as hybrid
import miga
from original_scene_renderer import camera_tracks
from visual_originality import digest, read_json
import whatsapp_monitor


def panel():
    return dict(strategy="Prueba de descenso", sky=["#12607f", "#41d6dc"],
                camera=dict(pos=[0,1,8],at=[0,1,0],fov=38,move="arc"),
                nodes=[dict(shape="sphere",pos=[0,2,0],color="#ffffaa",size=[1,1,1],
                            keys=[dict(t=1,ease="gravity",pos=[1,0,0])],focus=True)])


class HybridTests(unittest.TestCase):
    def test_planning_uses_duration_and_keeps_action_in_one_piece(self):
        scenes = [panel() for _ in range(4)]
        scenes[1]["experiment"] = dict(stage="resultado")
        p = hybrid.plan_shots(scenes, [60,120,66,54])
        self.assertEqual([j["base"] for j in p],["blender","blender","egl","egl"])
        self.assertEqual(p[2]["shot_id"],"SH03")
        self.assertTrue(p[2]["graphics"])
        self.assertEqual(p,hybrid.plan_shots(scenes,[60,120,66,54]))

    def test_explanation_with_actor_keeps_face_and_has_graphics(self):
        s = panel()
        miga.place_host(s)
        s.update(render_role="explicacion")
        a,b = hybrid.plan_shots([panel(),s],[8,92])
        self.assertEqual([a["base"],b["base"]],["blender","blender"])
        self.assertTrue(b["graphics"])

    def test_incompatible_timelines_fail_before_rendering(self):
        for counts in ([],[0],[-2],[1.5],[20,21]):
            with self.assertRaises(ValueError):
                hybrid.plan_shots([panel()],counts)
        with self.assertRaises(ValueError):
            hybrid.plan_shots([{**panel(),"render_role":"desconocido"}],[12])

    def test_cue_cannot_exceed_clip_or_inject_a_media_path(self):
        self.assertEqual(hybrid.graphic_for(dict(experiment={"result_frame":8}),10)["at"],8)
        for g in (dict(at=10),dict(kind="script"),dict(src="archivo"),dict(labels=[1]),
                  dict(labels=["a","b","c"]),dict(title="a"*47)):
            with self.assertRaises(ValueError):
                hybrid.graphic_for(dict(graphic=g),10)

    def test_real_compiler_shares_projection_and_gravity_with_three(self):
        scene=panel()
        export = json.loads(subprocess.check_output(["node",str(hybrid.ENGINE/"blender_scene.mjs")],
                          input=json.dumps(dict(scene=scene,frames=5)).encode()))
        poses=export["nodes"][0]["poses"]
        self.assertEqual(poses[2][0],[.5,1.5,0])
        for frame, original in zip(export["track"], camera_tracks([scene],[5])[0], strict=True):
            np.testing.assert_allclose(frame["eye"], original["eye"])
            view=np.array(original["matrix"]).reshape((4,4),order="F")
            # La parte vertical de la fila de proyección excluye la desviación del eje óptico.
            np.testing.assert_allclose(np.linalg.norm(view[1,:3]+2*frame["shift"][1]*view[3,:3]),
                                       frame["focal"]/18, rtol=1e-7)

    def test_broken_editable_and_changed_animation_invalidate_the_cache(self):
        def fake(scene,n,folder):
            (folder/"plano.blend").write_bytes(b"proyecto")
            video=folder/"plano.mp4"
            video.write_bytes(b"plano")
            return video
        with tempfile.TemporaryDirectory() as tmp, patch.object(hybrid,"render_blender",side_effect=fake) as run, \
             patch.object(miga,"verify_frames"):
            part=panel()
            job=hybrid.plan_shots([part],[24])[0]
            def build():
                return hybrid.render_plate(part,job,Path(tmp),{"blender":"ensayo"})
            out=build()
            self.assertEqual(build(),out)
            self.assertEqual(run.call_count,1)
            out.with_suffix(".blend").write_bytes(b"corrupt")
            self.assertEqual(build(),out)
            self.assertEqual(run.call_count,2)
            part["nodes"][0]["pos"][0]=.15
            self.assertNotEqual(build(),out)

    def test_original_karlo_file_is_identified(self):
        control=read_json(hybrid.FACE.with_name("control.json"))
        self.assertEqual(digest(hybrid.FACE),control["sha256_proyecto"])

    def test_missing_blender_is_explicit(self):
        with patch.dict(os.environ, TIKTOK_BLENDER="/ruta/inexistente/blender"):
            with self.assertRaisesRegex(RuntimeError,"Blender"):
                hybrid.blender_binary()

    def test_automatic_overlay_requires_a_literal_caption(self):
        beat = dict(text="La bola toca la caja.",discovery_stage="explicacion",
                    word_start_idx=5,word_end_idx=9,start_sec=2)
        marks=[dict(text=w,start=2+i*.4,end=2+i*.4+.32) for i,w in enumerate(beat["text"].split())]
        for text,expected in [("La bola","La bola"),("A 90 grados",None),("bola",None)]:
            scene=panel()
            scene["highlight"]=text
            scene["nodes"].append(miga.block([0,0,0],[2,.2,1],"#446655"))
            scene.update(subjectIndex=0,motion=dict(nodeIndex=0,field="pos",end=[0,.6,0]),
                         demonstration=dict(mode="compare",anchor="toca",referenceIndex=1,
                                            cause="La bola se acerca",effect="La caja permanece fija."))
            with patch("editorial_director._call_gemini_json",return_value=scene):
                made=miga.author_scene("Ejemplo",beat=beat,marks=marks,frames=48)
            self.assertEqual(made.get("highlight"),expected)

    def test_whatsapp_keeps_original_mp4(self):
        with tempfile.TemporaryDirectory() as tmp, patch("urllib.request.urlopen") as post:
            post.return_value.__enter__.return_value.status = 200
            for name in ("Karlo.mp4","PORTADA_TIKTOK_916.jpg"):
                path = Path(tmp)/name
                path.write_bytes(b"muestra")
                self.assertTrue(whatsapp_monitor.send_whatsapp("#Karlo",str(path)))
                payload = json.loads(post.call_args.args[0].data)
                self.assertEqual(payload.get("asDocument",False),name.endswith(".mp4"))
                self.assertEqual(payload["message"],"#Karlo")
