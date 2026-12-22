"""Pruebas del director con una maqueta que tiene dos marcas solidarias."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import visual_originality as visual
from miga import block
from reintento_diseno import SceneDesignError
from revision_local_miga import inspect_layout


class ContinuityTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.checkpoint = Path(folder.name) / "progreso.json"
        self.card = dict(subject="Bola con dos marcas", reference="Borde del carril", pieces=[
            dict(name="bola", shape="sphere", size=[.5]*3, color="#ff3300", count=1),
            dict(name="marcas", shape="sphere", size=[.1]*3, color="#ffff22", count=2),
        ])
        self.meta = dict(revision_infantil=True, serie="ingenieria", presenter="Karlo",
                         title="La bola", npc_suit="chaleco",
                         discovery={"prediccion": "Pongo la bola.", "resultado": "La bola avanza."},
                         beats=[dict(discovery_stage="prediccion", text="Soy Karlo. Pongo la bola.",
                                     start_sec=0, word_start_idx=0, word_end_idx=4, music_drop=False),
                                dict(discovery_stage="resultado", text="La bola avanza.",
                                     start_sec=2, word_start_idx=5, word_end_idx=7, music_drop=True)])
        self.marks = [dict(text=w, start=i*.4, end=i*.4+.3)
                      for i, w in enumerate("Soy Karlo. Pongo la bola. La bola avanza.".split())]
        self.plan = dict(treatment="Prueba de distancia", setting="Bolera del pueblo",
                         locations=["Salida", "Meta"], strategies=["Coloca la esfera", "Cruza la meta"],
                         visual_continuity=self.card)
        self.outlines, self.shots = [], []
        for p in (patch("editorial_director._call_gemini_json", side_effect=self.generate),
                  patch("visual_originality.strategy_conflicts", return_value=[]),
                  patch("miga.location_geometry", return_value=dict(
                      scenery="pista", children=[block([0,-1,-1], [3,.1,1], "#111111")])),
                  patch("whatsapp_monitor.update_live_progress"),
                  patch("revision_local_miga.prepare_layout")):
            p.start()
            self.addCleanup(p.stop)

    def generate(self, prompt, *, response_schema, timeout_sec):
        if "strategies" in response_schema["properties"]:
            self.outlines.append(response_schema)
            return copy.deepcopy(self.plan)
        self.shots.append(prompt)
        first = "Soy Karlo." in prompt
        x = -.36 if first else .14
        ball = dict(shape="sphere", color="#ff3300", size=[.5]*3, pos=[x,.35,0])
        marks = [dict(shape="sphere", size=[.1]*3, pos=[x+dx,.35,.253], color="#FFFF22")
                 for dx in (-.09, .09)]
        return dict(sky=["#ddeeff","#eeccbb"], camera=dict(pos=[0,1,6], at=[0,.72,0], fov=36),
                    nodes=[ball, block([0,0,0], [2,.2,1], "#333333"), *marks], subjectIndex=0,
                    motion=dict(nodeIndex=0, field="pos", end=[x+.5,.35,0]),
                    demonstration=dict(mode="compare", anchor="Pongo" if first else "avanza",
                                       referenceIndex=1, cause="bola", effect="carril", attached=[2,3]))

    def design(self):
        return visual.design_scenes(self.meta, [], self.checkpoint, [48,36], marks=self.marks)

    def test_identity_and_actions_shared_across_independent_calls(self):
        scenes = self.design()
        self.assertIn("visual_continuity", self.outlines[0]["required"])
        self.assertEqual(self.meta["visual_continuity"], self.card)
        for prompt in self.shots:
            self.assertIn(json.dumps(self.card, ensure_ascii=False), prompt)
            for action in self.plan["strategies"]:
                self.assertIn(action, prompt)
        for scene in scenes:
            for n in scene["nodes"][0]["children"]:
                self.assertTrue(n["focus"] and n["proof"])
                self.assertEqual(n["visibleDuring"], [0,1])

    def test_saved_plan_checks_markers_before_render(self):
        scenes = self.design()
        first = scenes[0]["nodes"][0]["children"][1]
        first.pop("proof")
        visual.protect_episode_continuity(self.meta, scenes)
        self.assertEqual(first["proof"], "marcas")
        scenes[1]["nodes"][0]["children"][1]["color"] = "#341212"
        with self.assertRaisesRegex(ValueError, "Plano 2"):
            visual.protect_episode_continuity(self.meta, scenes)
        with self.assertRaisesRegex(ValueError, "ficha"):
            visual.protect_episode_continuity({"revision_infantil": True}, scenes)
        visual.protect_episode_continuity({}, scenes)

    def test_resume_rebuilds_only_the_damaged_shot(self):
        original = self.design()
        saved = json.loads(self.checkpoint.read_text())
        self.assertEqual(saved["visual_continuity"], self.card)
        saved["scenes"][1]["nodes"][0]["children"][1]["color"] = "#221177"
        self.checkpoint.write_text(json.dumps(saved))
        self.assertEqual(self.design(), original)
        self.assertEqual((len(self.outlines), len(self.shots)), (1, 3))
        self.assertIn("Se necesitan 2 piezas", self.shots[-1])

    def test_inspector_rejects_a_marker_hidden_behind_the_ball(self):
        first, second = self.design()
        hidden = copy.deepcopy(second)
        hidden["nodes"][0]["children"][1]["pos"][2] = -.253
        jobs = [dict(id="SH01", scene=first, frames=48), dict(id="SH02", scene=second, frames=36),
                dict(id="tapado", scene=hidden, frames=36)]
        a, b, bad = inspect_layout(jobs)
        self.assertEqual(a["incidencias"] + b["incidencias"], [])
        self.assertTrue(any("marcas" in issue and "oculto" in issue for issue in bad["incidencias"]))

    def test_shape_dimensions_and_number_of_pieces_are_checked(self):
        scene = self.design()[0]
        for change in (dict(shape="box"), dict(size=[.8]*3), dict(color="#775533")):
            damaged = copy.deepcopy(scene)
            damaged["nodes"][0]["children"][0].update(change)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "bola"):
                visual._protect_continuity(damaged, self.card)
        scene["nodes"].append(copy.deepcopy(scene["nodes"][0]["children"][1]))
        with self.assertRaisesRegex(ValueError, "marcas"):
            visual._protect_continuity(scene, self.card)

    def test_protagonist_cannot_be_relegated_to_decoration(self):
        scene = self.design()[0]
        scene["nodes"].append(block([.9,.36,0], [.5]*3, "#22ff77"))
        scene["experiment"]["primary"] = len(scene["nodes"]) - 1
        with self.assertRaisesRegex(ValueError, "motion"):
            visual._protect_continuity(scene, self.card)

    def test_unrelated_corrections_preserve_location_and_identity(self):
        self.design()
        self.meta["observaciones_visuales"] = {"portada_legible": False}
        del self.plan["visual_continuity"]
        self.design()
        self.assertEqual(self.outlines[-1]["properties"]["setting"]["enum"], [self.plan["setting"]])
        self.assertNotIn("visual_continuity", self.outlines[-1]["required"])
        self.assertEqual(self.meta["visual_continuity"], self.card)
        self.meta["observaciones_visuales"] = dict(
            escenario_reconocible=False, comprension_infantil={"pista_continua": False})
        self.plan["visual_continuity"] = self.card
        self.design()
        self.assertNotIn("enum", self.outlines[-1]["properties"]["setting"])
        self.assertIn("visual_continuity", self.outlines[-1]["required"])

    def test_ambiguous_plan_does_not_reach_scene_design(self):
        self.card["pieces"][1]["color"] = "#FF3300"
        with self.assertRaises(SceneDesignError):
            self.design()
        self.assertFalse(self.shots)

    def test_unflagged_episode_keeps_original_schema(self):
        del self.meta["revision_infantil"], self.plan["visual_continuity"]
        self.design()
        self.assertNotIn("visual_continuity", self.outlines[0]["properties"])
        self.assertNotIn("visual_continuity", self.meta)


if __name__ == "__main__":
    unittest.main()
