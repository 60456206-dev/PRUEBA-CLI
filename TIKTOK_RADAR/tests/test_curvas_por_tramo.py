"""El render y el control geométrico deben ver la misma acción al mismo tiempo."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from original_scene_renderer import value_at
from revision_local_miga import inspect_layout, shot_jobs


class SegmentMotion(unittest.TestCase):
    def assert_track(self, node, field, times, expected):
        program = """
            import {vector} from './MigaCamera.mjs';
            const [node,field,times]=JSON.parse(process.argv[1]);
            console.log(JSON.stringify(times.map(t=>vector(node,field,t,[0,0,0]))));
        """
        three = json.loads(subprocess.check_output(
            ["node", "--input-type=module", "-e", program, json.dumps([node, field, times])],
            cwd=ROOT / "motion_engine", timeout=30,
        ))
        egl = [value_at(node, field, t, [0, 0, 0]) for t in times]
        np.testing.assert_allclose(three, expected, atol=1e-10)
        np.testing.assert_allclose(egl, expected, atol=1e-10)

    def test_drop_then_rebound_preserves_horizontal_velocity_and_independent_spin(self):
        ball = dict(pos=[0, 4, 0], curve="linear", keys=[
            dict(t=.25, pos=[0, 4, 0], ease="hold"),
            dict(t=.375, rot=[0, 90, 0]),
            dict(t=.75, pos=[4, 0, 2], rot=[0, 180, 0], ease="gravity"),
            dict(t=1, pos=[4, 1, 2], ease="decelerate"),
        ])
        self.assert_track(ball, "pos", [.2, .375, .5, .75, .875, 1],
                          [[0, 4, 0], [1, 3.75, .5], [2, 3, 1], [4, 0, 2],
                           [4, .75, 2], [4, 1, 2]])
        self.assert_track(ball, "rot", [.25, .5, 1], [[0, 60, 0], [0, 120, 0], [0, 180, 0]])

    def test_latch_changes_at_key_then_resumes_legacy_curve(self):
        latch = dict(keys=[
            dict(t=.25, rot=[0, 0, 90], ease="hold"),
            dict(t=.5, rot=[0, 0, 180], ease="linear"),
            dict(t=1, rot=[0, 0, 360]),
        ])
        self.assert_track(latch, "rot", [.249999, .25, .3125, .625, 1],
                          [[0, 0, x] for x in [0, 90, 112.5, 208.125, 360]])
        latch["curve"] = "linear"
        latch["keys"][-1]["ease"] = "smooth"
        self.assert_track(latch, "rot", [.625], [[0, 0, 208.125]])

    def test_inspector_detects_one_frame_of_obstruction_between_regular_samples(self):
        proof = dict(shape="box", color="#ffee33", size=[.35]*3, focus=True, proof="piloto")
        shutter = dict(shape="box", color="#446699", size=[.8, .8, .1], pos=[1, 0, 1], keys=[
            dict(t=.318, pos=[0, 0, 1], ease="hold"),
            dict(t=.329, pos=[1, 0, 1], ease="hold"),
        ])
        camera = dict(pos=[0, 0, 6], at=[0, 0, 0])
        scenes = [dict(camera=camera, nodes=[proof]), dict(camera=camera, nodes=[proof, shutter])]
        clear, blocked = inspect_layout(shot_jobs(scenes, [0, 101], 202))
        self.assertEqual(clear["incidencias"], [])
        self.assertIn("piloto queda oculto", blocked["incidencias"])
        row = blocked["sujetos"][0]
        self.assertEqual(row["muestras_comprobadas"] - row["muestras_visibles"], 1)

    def test_experiment_checks_auxiliary_keys_with_inherited_curves(self):
        proof = dict(shape="box", color="#ffee33", size=[.35]*3, focus=True, proof="piloto")
        shutter = dict(shape="box", color="#446699", size=[.8, .8, .1], pos=[1, 0, 1],
                       curve="linear", keys=[dict(t=.31, pos=[1, 0, 1]),
                                             dict(t=.32, pos=[0, 0, 1]),
                                             dict(t=.33, pos=[1, 0, 1])])
        scene = dict(camera=dict(pos=[0, 0, 6], at=[0, 0, 0]), nodes=[proof, shutter],
                     experiment=dict(action_frame=50, result_frame=65))
        report, = inspect_layout(shot_jobs([scene], [0], 101))
        self.assertIn("piloto queda oculto", report["incidencias"])
