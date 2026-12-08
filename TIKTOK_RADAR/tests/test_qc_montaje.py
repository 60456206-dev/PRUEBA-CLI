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
from visual_originality import MASTER


class MontajeQCTests(unittest.TestCase):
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
