import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from video_qc_inspector import VideoQCInspector
from visual_originality import MASTER, digest


class DuracionPistasTests(unittest.TestCase):
    def test_mp3_cut_uses_decoded_samples_in_both_production_stages(self):
        from audio_generator import probe_duration as voice_duration
        from ensamblador_final import probe_duration as edit_duration

        with tempfile.TemporaryDirectory() as tmp:
            voice = Path(tmp) / "voz.mp3"
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                "sine=sample_rate=48000:duration=1.01", "-c:a", "libmp3lame", str(voice),
            ], check=True)
            for probe in (voice_duration, edit_duration):
                duration = probe(voice)
                self.assertAlmostEqual(duration, 1.01, places=6)
                self.assertEqual(round(24 * duration), 24)

    def test_reauditing_keeps_only_the_originality_check_for_the_same_master(self):
        with tempfile.TemporaryDirectory() as tmp:
            master = Path(tmp) / MASTER
            master.write_bytes(b"primer montaje")
            report = master.with_name("QC_AUDIT_REPORT.json")
            comparison = {"sha256": digest(master), "previous_masters": 7, "shots": 11}
            report.write_text(json.dumps({"verdict": "PASS", "visual_originality": comparison}))
            qc = VideoQCInspector(master)
            qc.results["verdict"] = "FAIL"
            qc._save_qc_report()
            fresh = json.loads(report.read_text())
            self.assertEqual(fresh["verdict"], "FAIL")
            self.assertEqual(fresh["visual_originality"], comparison)
            master.write_bytes(b"otro montaje")
            qc._save_qc_report()
            self.assertNotIn("visual_originality", json.loads(report.read_text()))

    def test_cli_blocks_short_picture_even_when_the_audio_keeps_playing(self):
        with tempfile.TemporaryDirectory() as tmp:
            episode = Path(tmp) / "episodio"
            episode.mkdir()
            video = episode / "maqueta #1.mp4"
            (episode / "metadata.json").write_text('{"render_engine":"remotion_serie_miga"}')
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=24:d=0.25",
                "-f", "lavfi", "-i", "sine=duration=62", "-af", "volume=7dB",
                "-c:v", "libx264", "-preset", "ultrafast", "-threads", "1", str(video),
            ], check=True)
            output = Path(tmp) / "auditoria"
            script = Path(__file__).resolve().parents[1] / "tools/video_qc_inspector.py"
            run = subprocess.run([sys.executable, str(script), "--video", str(video), "--output-dir", str(output),
                                  "--no-safezone-video", "--no-contact-sheet"], capture_output=True, text=True)
            report = json.loads((output / "QC_AUDIT_REPORT.json").read_text())
            self.assertEqual(run.returncode, 1)
            self.assertEqual(report["verdict"], "FAIL")
            self.assertEqual(report["stream_info"]["video_duration"], .25)
            self.assertEqual(report["stream_info"]["audio_duration"], 62)
            self.assertTrue(any("Duración de la pista de vídeo" in e for e in report["errors"]))
            self.assertTrue(any("intervalos distintos" in e for e in report["errors"]))
            self.assertEqual(report["safezone_qc"]["render_engine"], "remotion_serie_miga")
            self.assertIn('src="../episodio/maqueta%20%231.mp4"', (output / "REPORTE_INSPECCION.html").read_text())
            self.assertFalse((episode / "QC_AUDIT_REPORT.json").exists())

    def test_audio_must_cover_the_picture_with_mux_rounding_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            master = Path(tmp) / MASTER
            master.touch()
            qc = VideoQCInspector(master)
            qc.metadata["content_mode"] = "edutainment_3d_npc"
            qc.results["audio_qc"] = {"integrated_lufs": -14, "true_peak_dbfs": -1}
            stream = dict(width=1080, height=1920, fps=24, duration=82.01, video_duration=82, video_start=0)
            for start, duration, verdict in [(0, 82.01, "PASS"), (0, 82.15, "PASS"), (0, 82.151, "FAIL"),
                                            (0, 61, "FAIL"), (1, 81, "FAIL")]:
                with self.subTest(start=start, duration=duration):
                    qc.results["stream_info"] = dict(stream, audio_start=start, audio_duration=duration)
                    self.assertEqual(qc.evaluate_verdict()["verdict"], verdict)

    def test_individual_durations_when_only_the_container_reports_its_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "pistas.mkv"
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=90x160:r=24:d=1",
                "-f", "lavfi", "-i", "sine=duration=2", "-c:v", "ffv1", "-c:a", "pcm_s16le", str(video),
            ], check=True)
            times = VideoQCInspector(video).inspect_streams()
            self.assertAlmostEqual(times["video_duration"], 1, places=2)
            self.assertAlmostEqual(times["audio_duration"], 2, places=2)
