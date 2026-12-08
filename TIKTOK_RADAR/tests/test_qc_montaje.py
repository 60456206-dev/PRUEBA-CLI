import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from revision_miga import contact_sheet
from video_qc_inspector import VideoQCInspector
from visual_originality import MASTER, digest


class MontajeQCTests(unittest.TestCase):
    def test_revision_reviews_the_verified_source_and_keeps_portable_paths(self):
        from original_episode import certify
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, target = root / "central", root / "central_R2"
            for folder, color in ((source, "red"), (target, "blue")):
                folder.mkdir()
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                                f"color={color}:s=90x160:r=24:d=1", "-f", "lavfi", "-i", "sine=duration=1",
                                "-c:v", "libx264", "-c:a", "aac", str(folder / MASTER)], check=True)
            (source / "metadata.json").write_text(json.dumps({"script":"Agua y luz."}))
            sha = digest(source / MASTER)
            meta = dict(script="Agua y luz.", serie="ingenieria", presenter="Karlo",
                        revision_de=source.name, sha256_revision_de=sha)
            report = dict(verdict="PASS", score=100, artifacts={"json_report":str(target / "QC_AUDIT_REPORT.json")},
                          stream_info={"duration":1}, audio_qc={"integrated_lufs":-14})
            with patch("revision_miga.verify", return_value=True) as review, \
                 patch.object(VideoQCInspector, "run_full_qc", return_value=report), patch("original_episode.preserve_master"):
                certify(target, target, meta, [], None, [{"sha256":sha}])
            self.assertEqual(review.call_args.args[2], [])
            with Image.open(review.call_args.kwargs["origin_sheet"]) as sheet:
                r, _, b = sheet.getpixel((100,180))
                self.assertGreater(r, b + 100)
            self.assertEqual(report["visual_originality"]["master_de_origen"], sha)
            self.assertEqual((report["output_dir"], report["video_path"]), (".", MASTER))
            self.assertEqual(report["artifacts"]["json_report"], "QC_AUDIT_REPORT.json")
            self.assertTrue(json.loads((target / "metadata.json").read_text())["revision_lugar_por_plano"])

    def test_contact_sheet_samples_stay_within_each_cut_and_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                "color=c=red:s=90x160:r=24:d=0.25[a];color=c=blue:s=90x160:r=24:d=0.25[b];"
                "[a][b]concat=n=2:v=1:a=0", "-r", "24", str(folder / MASTER),
            ], check=True)
            beats = [dict(shot_id="SH01", start_sec=0, end_sec=.25),
                     dict(shot_id="SH02", start_sec=.25, end_sec=.5)]
            contact_sheet(folder, beats, [{"reactionAt": .85}, {"reactionAt": .85}])
            with Image.open(folder / "REVISION_PLANOS.jpg") as sheet:
                for i in range(6):
                    red, _, blue = sheet.getpixel((160 * i + 80, 140))
                    self.assertGreater(red if i < 3 else blue, 200)

    def test_freeze_at_eof_ends_with_the_video_track(self):
        with tempfile.TemporaryDirectory() as tmp:
            master = Path(tmp) / MASTER
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=90x160:r=24:d=0.5",
                "-f", "lavfi", "-i", "anullsrc=d=3", "-vf", "tpad=stop_mode=clone:stop_duration=1.5",
                str(master),
            ], check=True)
            qc = VideoQCInspector(master)
            qc.inspect_streams()
            visual = qc.inspect_visual_artifacts()
            self.assertFalse(visual["clean_playback"])
            self.assertEqual(visual["freeze_count"], 1)
            self.assertEqual(visual["freeze_events"][0]["end"], 2.0)

    def test_partial_ffmpeg_scans_cannot_report_a_clean_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            master = Path(tmp) / MASTER
            master.touch()
            qc = VideoQCInspector(master)
            partial = subprocess.CompletedProcess(["ffmpeg"], 1, stdout="I: -14.0 LUFS\nPeak: -1.0 dBFS")
            with patch("video_qc_inspector.subprocess.run", return_value=partial):
                self.assertFalse(qc.inspect_audio()["measurement_ok"])
                self.assertFalse(qc.inspect_visual_artifacts()["clean_playback"])
            qc.results["stream_info"] = dict(width=1080, height=1920, fps=24, duration=62)
            qc.results["audio_qc"] = dict(integrated_lufs=-14, true_peak_dbfs=-1)
            self.assertEqual(qc.evaluate_verdict()["verdict"], "FAIL")
