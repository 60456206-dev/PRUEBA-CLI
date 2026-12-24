#!/usr/bin/env python3
"""Suite de verificación integral (unittest estándar) para `CORTOMETRAJE_CINEMATICO`."""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from foley_cinematic_mixer import mix_and_master_shortfilm_audio
from hybrid_render import render_plate, source_keys
from miga import render_segment, verify_frames
from music_finder_adapter import (
    SAMPLE_RATE,
    build_dramatic_score,
    score_search_candidate,
)
from remotion_renderer import render_remotion_batch
from shortfilm_director import design_shortfilm, format_proposal_markdown


def _create_synthetic_interstellar_arc_wav(path: Path, total_sec: float = 210.0) -> Path:
    """
    Crea una pista estéreo de 3.5 min con estructura real de banda sonora:
    - 0..70s: pulso muy suave (intro)
    - 70..120s: subida progresiva de tensión
    - 120..146s: gran clímax orquestal/órgano grave + armónicos (que debe quedar en Acto 3)
    - 146..210s: caída contemplativa
    """
    n = int(round(total_sec * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float32) / SAMPLE_RATE

    env = np.full_like(t, 0.08)
    m_rise = (t >= 70.0) & (t < 120.0)
    env[m_rise] = 0.08 + 0.34 * ((t[m_rise] - 70.0) / 50.0)
    m_climax = (t >= 120.0) & (t < 146.0)
    env[m_climax] = 0.88 - 0.12 * np.cos(2 * math.pi * (t[m_climax] - 120.0) / 26.0)
    m_outro = t >= 146.0
    env[m_outro] = 0.24 * np.exp(-(t[m_outro] - 146.0) / 35.0) + 0.05

    beat_env = 0.78 + 0.22 * (np.sin(2 * math.pi * (96.0 / 60.0) * t) > 0.75).astype(np.float32)
    organ = (
        0.52 * np.sin(2 * math.pi * 65.4 * t)
        + 0.31 * np.sin(2 * math.pi * 130.8 * t)
        + 0.18 * np.sin(2 * math.pi * 392.0 * t)
        + 0.09 * np.sin(2 * math.pi * 1568.0 * t)
    ) * env * beat_env

    stereo = np.column_stack((organ * 0.85, organ * 0.83)).astype(np.float32)
    pcm16 = (np.clip(stereo, -0.98, 0.98) * 32767.0).astype("<i2")
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y",
            "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "2", "-i", "-",
            "-c:a", "pcm_s16le", str(path),
        ],
        input=pcm16.tobytes(),
        check=True,
    )
    return path


class TestCortometrajeCinematicoEngine(unittest.TestCase):
    def test_music_candidate_ranking_prefers_official_full_track(self) -> None:
        query = "Interstellar Hans Zimmer"
        official = {"title": "Hans Zimmer - Cornfield Chase (Interstellar Official Soundtrack)", "duration": 126, "view_count": 45_000_000}
        loop_1h = {"title": "Interstellar Theme 1 Hour Loop", "duration": 3600, "view_count": 2_000_000}
        short_clip = {"title": "Interstellar #shorts", "duration": 22, "view_count": 5_000_000}
        karaoke = {"title": "Interstellar Piano Tutorial Karaoke Cover", "duration": 130, "view_count": 100_000}

        self.assertGreater(score_search_candidate(official, query), score_search_candidate(karaoke, query))
        self.assertLess(score_search_candidate(loop_1h, query), -1e5)
        self.assertLess(score_search_candidate(short_clip, query), -1e5)

    def test_high_impact_window_captures_true_climax_in_act3(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            long_wav = _create_synthetic_interstellar_arc_wav(tmp_path / "interstellar_test_ost.wav", total_sec=210.0)
            score = build_dramatic_score(str(long_wav), tmp_path / "score_work", min_sec=62.0, max_sec=110.0, preferred_sec=76.0)

            win = score["selected_window"]
            self.assertTrue(61.0 <= score["duration_sec"] <= 115.0)
            self.assertGreaterEqual(win["start_sec"], 50.0, f"Tomó intro plana en lugar del clímax: {win}")
            self.assertLessEqual(win["start_sec"], 125.0)
            self.assertGreaterEqual(win["end_sec"], 135.0)
            self.assertTrue(0.45 <= win["climax_offset_ratio"] <= 0.90)
            self.assertEqual(score["inferred_mood"], "suspense_cosmic")
            self.assertGreaterEqual(len(score["shots"]), 10)
            self.assertTrue(Path(score["adapted_music_wav"]).is_file())

    def test_multi_genre_silent_director_and_multi_character_foley(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            wav = _create_synthetic_interstellar_arc_wav(tmp_path / "corazon_de_melon_demo.wav", total_sec=95.0)
            score_rom = build_dramatic_score(str(wav), tmp_path / "rom", mood_hint="romantic_warm")

            plan_rom = design_shortfilm(score_rom, theme="amor y miradas Corazón de melón", visual_style="auto")
            self.assertEqual(plan_rom["visual_style"], "stylized_3d")
            self.assertFalse(plan_rom["voice_enabled"])
            self.assertFalse(plan_rom["subtitles_enabled"])
            self.assertIn("Karlo", plan_rom["cast"])
            self.assertIn("Elena", plan_rom["cast"])
            self.assertTrue(all(card["dialogue"] == "" and card["voice_enabled"] is False for card in plan_rom["shot_cards"]))
            kinds = {ev["kind"] for ev in plan_rom["foley_events"]}
            self.assertTrue({"footstep", "breath"} <= kinds)

            plan_soc = design_shortfilm(score_rom, theme="la deshumanización del hombre en el trabajo", visual_style="auto")
            self.assertEqual(plan_soc["archetype_id"], "deshumanizacion_cabinas_luz")
            self.assertGreaterEqual(len(plan_soc["cast"]), 3)
            md = format_proposal_markdown(plan_soc)
            self.assertIn("DESACTIVADOS (0% voz", md)

    def test_foley_4_layer_and_continuous_music_ebur128_mastering(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            wav = _create_synthetic_interstellar_arc_wav(tmp_path / "time_monster.wav", total_sec=66.0)
            score = build_dramatic_score(str(wav), tmp_path / "work_audio")
            plan = design_shortfilm(score, theme="el tiempo como un monstruo", visual_style="flow_hyperreal")

            report = mix_and_master_shortfilm_audio(
                Path(score["adapted_music_wav"]),
                tmp_path / "work_audio",
                total_frames=plan["total_frames"],
                foley_events=plan["foley_events"],
                room_tone_kind=plan["room_tone"],
                energy_curve_24fps=score["energy_curve_24fps"],
            )
            self.assertFalse(report["voice_present"])
            self.assertTrue(report["continuous_music"])
            self.assertTrue(-16.0 <= report["ebur128_integrated_lufs"] <= -13.6)
            self.assertLessEqual(report["ebur128_true_peak_dbtp"], -0.9)
            self.assertGreater(report["foley_event_counts"]["footstep"], 0)
            self.assertGreater(report["foley_event_counts"]["breath"], 0)
            self.assertGreater(report["foley_event_counts"]["metaphor"], 0)
            self.assertTrue(Path(report["master_audio_m4a"]).is_file())

    def test_blender_45_multi_character_silent_plate_and_remotion_composer(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            wav = _create_synthetic_interstellar_arc_wav(tmp_path / "short.wav", total_sec=65.0)
            score = build_dramatic_score(str(wav), tmp_path / "e2e", mood_hint="romantic_warm")
            plan = design_shortfilm(score, theme="romance Corazón de melón", visual_style="stylized_3d")

            # Elegir un plano doble (`two_shot_interaction`) para verificar a Karlo + Elena juntos en Blender 4.5
            two_shot_idx = next(
                (i for i, c in enumerate(plan["shot_cards"]) if c["camera_scale"] == "two_shot_interaction"),
                0,
            )
            scene = plan["scenes_3d"][two_shot_idx]
            test_frames = 24
            cache = tmp_path / "cache"
            cache.mkdir()
            keys = source_keys()
            plate = render_plate(scene, {"shot_id": "SH01", "frames": test_frames, "base": "blender"}, cache, keys)
            verify_frames(plate, test_frames, "plano Blender 4.5 multi-personaje mudo")
            self.assertTrue(plate.with_suffix(".blend").is_file())

            composed_mp4 = tmp_path / "composed_shortfilm.mp4"
            render_segment(
                {
                    "compositionId": "ShortFilmMaster",
                    "crf": 16,
                    "inputProps": {
                        "cuts": [{"shotId": "SH01", "start": 0, "frames": test_frames, "src": "__LOCAL_MEDIA__:" + str(plate.resolve())}],
                        "durationInFrames": test_frames,
                        "colorGrade": "melon_warm_romance",
                        "energyCurve": [0.45] * test_frames,
                    },
                },
                composed_mp4,
                test_frames,
                "composición ShortFilmMaster",
            )
            verify_frames(composed_mp4, test_frames, "salida Remotion ShortFilmMaster")

            hero_png = tmp_path / "hero.png"
            subprocess.run(
                ["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", "0.5", "-i", str(composed_mp4), "-frames:v", "1", str(hero_png)],
                check=True,
            )
            cover_jpg = tmp_path / "PORTADA_TIKTOK_916.jpg"
            res = render_remotion_batch(
                [
                    {
                        "kind": "still",
                        "compositionId": "ShortFilmCover",
                        "outputLocation": str(cover_jpg),
                        "imageFormat": "jpeg",
                        "jpegQuality": 92,
                        "inputProps": {
                            "src": "__LOCAL_MEDIA__:" + str(hero_png.resolve()),
                            "title": plan["title"],
                            "colorGrade": "melon_warm_romance",
                        },
                    }
                ],
                concurrency=1,
            )
            self.assertTrue(res.get(str(cover_jpg)) and cover_jpg.is_file())

            scratch_dir = os.environ.get("CORTOMETRAJE_VERIFY_SCRATCH", "").strip()
            if scratch_dir:
                out_s = Path(scratch_dir)
                out_s.mkdir(parents=True, exist_ok=True)
                shutil.copy2(hero_png, out_s / "verify_frame_shortfilm.png")
                shutil.copy2(cover_jpg, out_s / "verify_cover_shortfilm.jpg")


    def test_cosmic_interstellar_zones_have_zero_3d_clipping_and_unique_sublocations(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            long_wav = _create_synthetic_interstellar_arc_wav(tmp_path / "interstellar_arc.wav", total_sec=130.0)
            score = build_dramatic_score(str(long_wav), tmp_path / "cosmic", preferred_sec=68.0, mood_hint="suspense_cosmic")
            plan = design_shortfilm(score, theme="el tiempo como un monstruo y lo desconocido", visual_style="auto")

            sub_locs = [c["sub_location"] for c in plan["shot_cards"]]
            self.assertEqual(len(sub_locs), len(set(sub_locs)), f"Sub-espacios repetidos: {sub_locs}")
            scales = {c["camera_scale"] for c in plan["shot_cards"]}
            self.assertIn("extreme_closeup_eyes", scales)
            self.assertIn("medium_closeup_tesseract", scales)

            import json
            jobs = [{"id": c["shot_id"], "frames": int(c["frames"]), "scene": sc} for c, sc in zip(plan["shot_cards"], plan["scenes_3d"])]
            res = subprocess.run(
                ["node", str(ROOT / "motion_engine" / "inspect_miga.mjs")],
                input=json.dumps(jobs),
                text=True,
                capture_output=True,
                check=True,
            )
            issues = [r for r in json.loads(res.stdout) if r.get("incidencias")]
            self.assertEqual(issues, [], f"Incidencias geométricas detectadas: {issues}")


if __name__ == "__main__":
    unittest.main()
