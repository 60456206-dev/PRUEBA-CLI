import asyncio
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import audio_generator as audio
from caption_timing import rendered_captions
from ensamblador_final import build_kinetic_caption_bursts, generate_kinetic_ass
from flow_generator import verify_mp4
from pipeline_autonomo import synthesize_voiceover
from video_qc_inspector import VideoQCInspector


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


class CoberturaAudiovisual(unittest.TestCase):
    def test_flow_decodes_silent_video_but_rejects_truncation_audio_and_short_picture(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "SH01.mp4"
            ffmpeg("-f", "lavfi", "-i", "sine=d=4", "-b:a", "128k", clip)
            self.assertFalse(verify_mp4(clip))
            ffmpeg("-f", "lavfi", "-i", "testsrc2=s=120x180:r=24:d=1", "-f", "lavfi", "-i", "sine=d=4", clip)
            self.assertFalse(verify_mp4(clip))
            ffmpeg("-f", "lavfi", "-i", "testsrc2=s=120x180:r=24:d=2", "-movflags", "+faststart", clip)
            self.assertTrue(verify_mp4(clip))
            data = clip.read_bytes()
            clip.write_bytes(data[:-len(data)//8])
            self.assertFalse(verify_mp4(clip))

    def test_qc_counts_only_flow_sources_with_decodable_picture(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            master = root / "master.mp4"
            master.touch()
            shots = root / "shots"
            shots.mkdir()
            ffmpeg("-f", "lavfi", "-i", "color=s=64x96:r=24:d=2", shots / "SH01.mp4")
            ffmpeg("-f", "lavfi", "-i", "sine=d=4", "-b:a", "128k", shots / "SH02.mp4")
            inspector = VideoQCInspector(master)
            inspector.metadata = {"shots": [{"id": sid, "render_mode": "flow"} for sid in ("SH01", "SH02")]}
            self.assertEqual(inspector.inspect_safezone_and_editorial()["missing_flow_shots"], ["SH02"])

    def test_monitor_and_cover_ignore_audio_and_use_small_valid_shot(self):
        from generador_portada import generate_ai_cover_background
        from whatsapp_monitor import scan_delivery_state

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shots = root / "shots"
            shots.mkdir()
            (root / "WHATSAPP_AVISOS").touch()
            ffmpeg("-f", "lavfi", "-i", "sine=d=8", "-b:a", "192k", shots / "SH01.mp4")
            ffmpeg("-f", "lavfi", "-i", "color=c=red:s=64x96:r=24:d=1.5", shots / "SH02.mp4")
            state = {}
            with patch("whatsapp_monitor.send_whatsapp") as send, patch("urllib.request.urlopen") as http:
                scan_delivery_state(root, state)
                cover = generate_ai_cover_background("G4", "Ensayo", root)
                http.assert_not_called()
                self.assertEqual(state["reported_shots"], {"SH02"})
                send.assert_called_once()
                self.assertIn("SH02", send.call_args.args[0])
                red, green, blue, _ = cover.getpixel((540, 960))
                self.assertGreater(red - max(green, blue), 200)

    def test_partial_or_incorrect_marks_are_recovered_by_sentence_or_reported(self):
        script = "uno dos tres cuatro cinco seis siete ocho nueve diez"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wb, sb, ass = [root / name for name in ("WORD_BOUNDARIES.json", "SENTENCE_BOUNDARIES.json", "sub.ass")]
            marks = [dict(text=w, start=i, end=i+1) for i,w in enumerate(script.split())]
            wrong = [dict(mark, text="otra") for mark in marks]
            for rows in (marks[:7], wrong, [dict(marks[0], start=3), *marks[1:]]):
                wb.write_text(json.dumps(rows))
                sb.unlink(missing_ok=True)
                with self.assertRaises(ValueError):
                    build_kinetic_caption_bursts(script, 10, word_boundaries_file=wb)
                with self.assertRaises(ValueError):
                    generate_kinetic_ass(script, 10, ass, "Fuente", word_boundaries_file=wb)
                sb.write_text(json.dumps([dict(text=script.upper() + ".", start=0, end=10)]))
                burst = build_kinetic_caption_bursts(script, 10, sentence_boundaries_file=sb, word_boundaries_file=wb)
                generate_kinetic_ass(script, 10, ass, "Fuente", sentence_boundaries_file=sb, word_boundaries_file=wb)
                meta = {"script": script}
                self.assertGreater(rendered_captions(ass, meta, 10), 0)
                meta.update(render_engine="remotion_master_v1", caption_bursts=burst)
                self.assertEqual(rendered_captions(ass, meta, 10), 10)
                burst[-1]["words"][-1]["text"] = "distinta"
                with self.assertRaisesRegex(ValueError, "guion"):
                    rendered_captions(ass, meta, 10)

    def test_qc_blocks_empty_subtitles_and_undocumented_silence_with_valid_streams(self):
        with tempfile.TemporaryDirectory() as tmp:
            master = Path(tmp) / "master.mp4"
            master.touch()
            script = "Soy Karlo."
            qc = VideoQCInspector(master)
            qc.metadata = dict(script=script)
            qc.results["stream_info"] = dict(width=1080, height=1920, fps=24, duration=62)
            qc.results["audio_qc"] = dict(integrated_lufs=-14, true_peak_dbfs=-1,
                                          silence_events=[dict(start=40, end=52, duration=12)])
            ass = master.with_name("SUBTITULOS_KINETIC.ass")
            ass.write_text("[Events]\n")
            qc.inspect_safezone_and_editorial()
            result = qc.evaluate_verdict()
            self.assertEqual(result["verdict"], "FAIL")
            self.assertTrue(any("Silencio" in error for error in result["errors"]))
            self.assertTrue(any("Subtítulo" in error for error in result["errors"]))
            marks = master.with_name("WORD_BOUNDARIES.json")
            marks.write_text(json.dumps([dict(text="Soy", start=0, end=.36), dict(text="Karlo.", start=.55,end=1.06)]))
            generate_kinetic_ass(script, 62, ass, "Estudio", word_boundaries_file=marks)
            qc.metadata["editorial_pauses"] = [dict(start=40, end=52, reason="Lectura del resultado")]
            qc.inspect_safezone_and_editorial()
            self.assertEqual(qc.evaluate_verdict()["errors"], [])
            ass.write_text(ass.read_text().replace("0:00:01.06", "0:00:12.00"))
            qc.inspect_safezone_and_editorial()
            self.assertEqual(qc.evaluate_verdict()["verdict"], "FAIL")

    def test_music_after_the_last_word_does_not_certify_a_long_recording(self):
        def fake_voice(text, output, **kwargs):
            ffmpeg("-f", "lavfi", "-i", "sine=d=62", output)
            output.with_name("WORD_BOUNDARIES.json").write_text(json.dumps([
                dict(text=text, start=0, end=10)]))
            audio.write_voice_profile(output, {"body": {"provider": "gemini", "voice": "Puck"}})
            return 62

        with tempfile.TemporaryDirectory() as tmp, patch("pipeline_autonomo.generate_speech", side_effect=fake_voice):
            path = Path(tmp) / "voz.mp3"
            with self.assertRaisesRegex(ValueError, "cierre de voz"):
                asyncio.run(synthesize_voiceover("Texto demasiado breve.", path))
            self.assertFalse(path.exists())
