import asyncio
import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import audio_generator as audio
import pipeline_autonomo


class ReintentoLocucionTests(unittest.TestCase):
    def test_failed_providers_preserve_the_previous_recording_and_both_timelines(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            voice = root / "voz.mp3"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1",
                            str(voice)], check=True)
            for name in audio.BOUNDARY_FILES:
                (root / name).write_text('[{"text":"Anterior","start":0,"end":1}]')
            previous = {p.name: p.read_bytes() for p in root.iterdir()}

            def partial_take(text, path, **kwargs):
                path.write_bytes(b"incompleta")
                (path.parent / "WORD_BOUNDARIES.json").write_text("[]")
                return False

            with patch.object(audio, "generate_speech_gemini", side_effect=partial_take), \
                 patch.object(audio, "_generate_speech_edge_async", return_value=False), \
                 patch.dict(os.environ, {"ELEVENLABS_API_KEY": ""}):
                with self.assertRaisesRegex(RuntimeError, "locución"):
                    asyncio.run(pipeline_autonomo.synthesize_voiceover("Otra frase.", voice))
            self.assertEqual({p.name: p.read_bytes() for p in root.iterdir()}, previous)

    def test_unreadable_elevenlabs_audio_falls_back_without_reusing_its_timestamps(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / "voz.mp3"
            (root / "SENTENCE_BOUNDARIES.json").write_text('[{"text":"Vieja."}]')
            payload = {"audio_base64": base64.b64encode(b"invalido" * 150).decode(),
                       "alignment": {"characters": ["X"], "character_start_times_seconds": [0],
                                     "character_end_times_seconds": [.5]}}

            def gemini(text, path, **kwargs):
                self.assertFalse((path.parent / "WORD_BOUNDARIES.json").exists())
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1",
                                str(path)], check=True)
                (path.parent / "WORD_BOUNDARIES.json").write_text(json.dumps([{"text": text, "start": 0, "end": 1}]))
                return True

            with patch.dict(os.environ, {"ELEVENLABS_API_KEY": "test"}), \
                 patch.object(audio, "load_locucion_config", return_value={"motor_principal": "elevenlabs"}), \
                 patch.object(audio.urllib.request, "urlopen", return_value=io.BytesIO(json.dumps(payload).encode())), \
                 patch.object(audio, "generate_speech_gemini", side_effect=gemini) as fallback, \
                 patch.object(audio, "_generate_speech_edge_async") as edge:
                duration = audio.generate_speech("Nueva.", target)
            fallback.assert_called_once()
            edge.assert_not_called()
            self.assertAlmostEqual(duration, audio.probe_duration(target))
            self.assertGreater(duration, 0)
            self.assertEqual(json.loads((root / "WORD_BOUNDARIES.json").read_text())[0]["text"], "Nueva.")
            self.assertEqual({p.name for p in root.iterdir()}, {"voz.mp3", "WORD_BOUNDARIES.json", audio.VOICE_PROFILE})
