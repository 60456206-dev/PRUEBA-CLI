import base64
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import original_episode
import visual_originality as visual


class OriginalityTests(unittest.TestCase):
    def test_camera_palette_and_name_do_not_make_another_shot(self):
        scene = {
            "strategy": "El peldaño se desprende",
            "nodes": [{"shape": "box", "color": "#902066", "pos": [1, 0, 0]}],
        }
        other = copy.deepcopy(scene)
        other.update(strategy="La escalera que cae", camera={"pos": [1, 8, 4]})
        other["nodes"][0]["color"] = "#220000"
        for history, plan in [
            ([], [scene, other]),
            (
                [
                    {
                        "shots": [
                            {
                                "strategy": scene["strategy"],
                                "geometry": visual.fingerprint_scene(scene),
                            }
                        ]
                    }
                ],
                [other],
            ),
        ]:
            with self.assertRaisesRegex(ValueError, "repetida"):
                visual.check_strategies(plan, history)

    def test_different_labels_and_brightness_do_not_hide_replayed_footage(self):
        rng = np.random.default_rng(12)
        frames = rng.integers(10, 200, (15, 192), dtype=np.uint8)

        def shot(pixels):
            return {"frames": base64.b64encode(pixels.tobytes()).decode()}

        old = {"episode": "anterior", "shots": [shot(frames)]}
        replay = shot(frames[2:12] + 15)
        for history, shots in [([old], [replay]), ([], [old["shots"][0], replay])]:
            with self.assertRaisesRegex(ValueError, "próxima"):
                visual.check_pictures({"shots": shots}, history)
        visual.check_pictures({"shots": [shot(frames[:, ::-1])]}, [old])

    def test_same_episode_treatment_is_rejected_even_with_new_shot_names(self):
        history = [{"treatment": "Un diario de viaje", "shots": []}]
        self.assertTrue(
            visual.strategy_conflicts(["Objetos nuevos"], history, "Un diario de viaje")
        )

    def test_semantic_rejection_triggers_new_strategy(self):
        scene = {
            "sky": ["#002233", "#114455"],
            "camera": {"pos": [0, 1, 4], "at": [0, 0, 0]},
            "nodes": [
                {
                    "shape": "box",
                    "color": "#abcdef",
                    "pos": [i, 0, 0],
                    "keys": [{"t": 1, "pos": [0, 1, 0]}],
                }
                for i in range(3)
            ],
        }
        responses = [
            {
                "treatment": "Presentador delante de una vitrina",
                "strategies": ["Otra maqueta con presentador"],
            },
            {"approved": False, "repeats": ["presentador"]},
            {
                "treatment": "Teatro de origami",
                "strategies": ["Una pieza de papel se despliega"],
            },
            {"approved": True, "repeats": []},
            scene,
        ]
        with mock.patch(
            "editorial_director._call_gemini_json", side_effect=responses
        ) as call:
            plan = visual.design_scenes(
                {"title": "Ejemplo", "beats": [{"text": "Un doblez."}]}, []
            )
        self.assertEqual(plan[0]["strategy"], "Una pieza de papel se despliega")
        self.assertIn("presentador", call.call_args_list[2].args[0])

    def test_failed_render_releases_its_workspace_and_preserves_previous_master(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "entregas" / "episode"
            folder.mkdir(parents=True)
            (folder / visual.MASTER).write_bytes(b"previous")
            (folder / "voice.mp3").touch()
            visual.save_json(
                folder / "WORD_BOUNDARIES.json",
                [{"text": "Hola", "start": 0, "end": 1}],
            )
            visual.save_json(
                folder / "metadata.json",
                {
                    "title": "Hola",
                    "script": "Hola",
                    "genre": "E1",
                    "audio_file": "voice.mp3",
                    "visual_style": "blocky_scholar_cinema",
                    "beats": [{"text": "Hola", "shot_id": "SH01"}],
                },
            )
            scene = {
                "strategy": "Una flor se abre",
                "sky": ["#ffffff", "#444444"],
                "camera": {"pos": [0, 1, 4], "at": [0, 0, 0]},
                "nodes": [
                    {
                        "shape": "box",
                        "color": "#abcdef",
                        "pos": [i, 0, 0],
                        "keys": [{"t": 1, "pos": [0, 1, 0]}],
                    }
                    for i in range(3)
                ],
            }

            async def fresh_voice(script, path):
                path.write_bytes(b"new recording")
                visual.save_json(
                    path.parent / "WORD_BOUNDARIES.json",
                    [{"text": script, "start": 0, "end": 1}],
                )
                return 1

            with (
                mock.patch(
                    "pipeline_autonomo.synthesize_voiceover", side_effect=fresh_voice
                ),
                mock.patch.object(
                    original_episode,
                    "__file__",
                    str(root / "tools" / "original_episode.py"),
                ),
                mock.patch.object(original_episode, "load_history", return_value=[]),
                mock.patch.object(
                    original_episode, "design_scenes", return_value=[scene]
                ),
                mock.patch("ensamblador_final.probe_duration", return_value=1),
                mock.patch("ensamblador_final.generate_kinetic_ass"),
                mock.patch("ensamblador_final.synthesize_broadcast_audio_master"),
                mock.patch(
                    "original_scene_renderer.render",
                    side_effect=RuntimeError("render interrumpido"),
                ),
                self.assertRaisesRegex(RuntimeError, "interrumpido"),
            ):
                original_episode.assemble(folder, mock.Mock(), "auto")
            self.assertEqual((folder / visual.MASTER).read_bytes(), b"previous")
            self.assertEqual(list(folder.glob(".montaje-*")), [])
