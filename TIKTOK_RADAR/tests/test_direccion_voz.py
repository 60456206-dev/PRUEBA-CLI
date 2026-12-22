"""Pruebas locales con la presentación de Puck y tomas PCM controladas."""
import asyncio
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import audio_generator as audio
import karlo_voice
import pipeline_autonomo as pipeline
from caption_timing import distribute_words, script_spans


def recording(path, seconds, gaps=()):
    rate = 24000
    pcm = (np.sin(np.arange(round(seconds*rate))*(2*np.pi*440/rate))*1200).astype("<i2")
    for a, b in gaps:
        pcm[round(rate*a):round(rate*b)] = 0
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        output.writeframes(pcm)


class VoiceDirection(unittest.TestCase):
    def test_italian_take_uses_the_chosen_greeting_once_with_matching_marks(self):
        first = "¡Mira esto! ¿Cuál se mueve?"
        rest = "Ecco, la ficha se mueve. " * 30 + "¿Y ahora?"
        body = first + " " + rest
        script = "Ciao, amici! Soy Karlo. " + body

        def take(text, path, *, style, voice, models):
            self.assertEqual((text, voice), (body, "Puck"))
            self.assertEqual(models[0], "gemini-3.1-flash-tts-preview")
            self.assertCountEqual(models, audio.load_locucion_config()["gemini_models"])
            self.assertIn("acento italiano", style)
            self.assertNotIn("limeño", style)
            recording(path, 66, [(2, 2.25), (65.6, 66)])
            marks = distribute_words(first.split(), 0, 2) + distribute_words(rest.split(), 2.25, 65.6)
            path.with_name("WORD_BOUNDARIES.json").write_text(json.dumps(marks))
            return True

        with tempfile.TemporaryDirectory() as folder, patch.object(audio, "generate_speech_gemini", side_effect=take):
            path = Path(folder)/"voz.mp3"
            duration = asyncio.run(pipeline.synthesize_voiceover(script, path, compact=False, require_puck=True))
            profile = audio.read_voice_profile(path)
            self.assertIn("italiano", profile["acento"])
            self.assertEqual(profile["greeting"]["sha256"],
                             "7238c5b3e824a8eb41292543fd2841a26164cc1f4de032dfdc8bf5a722b8b8db")
            self.assertEqual(profile["direction"]["target_wpm"], 150)
            words = json.loads(path.with_name("WORD_BOUNDARIES.json").read_text())
            sentences = json.loads(path.with_name("SENTENCE_BOUNDARIES.json").read_text())
            for marks in (words, sentences):
                script_spans(script, marks, duration)
            self.assertEqual([w["text"] for w in sentences[:3]], ["Ciao, amici!", "Soy Karlo.", "¡Mira esto!"])
            self.assertEqual([w["start"] for w in words[:5]], [.085, .495, 1.51, 1.91, 2.84])
            event = profile["direction"]["reflections"][0]
            self.assertEqual(words[event["word_index"]]["text"], "mueve?")
            self.assertAlmostEqual(event["end"] - event["start"], 1.1)
            self.assertAlmostEqual(duration, 2.84 + 66 + .85, places=2)

    def test_word_sentence_and_sound_share_the_prediction_gap(self):
        phrases = [
            ("¡Mira esto! ¿Cuál baja?", 0, 2),
            ("Muevo la ficha. " * 12 + "¿Y ahora?", 2.25, 16),
            ("La barra se inclina. " * 31 + "¿Qué cambiarías?", 17.3, 61.5),
        ]
        body = " ".join(text for text, _, _ in phrases)
        script = "Soy Karlo. " + body

        def take(text, path, *, style, voice):
            self.assertEqual(voice, "Puck")
            self.assertEqual(text, body)
            self.assertEqual(style, karlo_voice.narration_style(body))
            recording(path, 62, [(2, 2.25), (16, 17.3), (61.5, 62)])
            marks = [m for t, a, b in phrases for m in distribute_words(t.split(), a, b)]
            path.with_name("WORD_BOUNDARIES.json").write_text(json.dumps(marks))
            return True

        with tempfile.TemporaryDirectory() as folder, patch.object(audio, "generate_speech_gemini", side_effect=take):
            path = Path(folder)/"voz.mp3"
            duration = asyncio.run(pipeline.synthesize_voiceover(script, path, compact=False, require_puck=True))
            profile = audio.read_voice_profile(path)
            direction = profile["direction"]
            self.assertEqual(direction["delivered_wpm"], round(len(script.split())*60/duration, 1))
            self.assertEqual(profile["coverage"]["word_count"], len(script.split()))
            self.assertAlmostEqual(duration, 1.1805 + 62 + .85, places=2)
            self.assertLess(direction["greeting_gain"], .92)
            self.assertEqual(profile["narration_gain"], 1.41)
            first, second = direction["reflections"]
            self.assertEqual(first["status"], "extended")
            self.assertAlmostEqual(first["added_seconds"], .85)
            self.assertAlmostEqual(first["quiet_seconds"], 1.1)
            self.assertEqual(second["status"], "natural")
            self.assertEqual(second["added_seconds"], 0)
            words = json.loads(path.with_name("WORD_BOUNDARIES.json").read_text())
            sentences = json.loads(path.with_name("SENTENCE_BOUNDARIES.json").read_text())
            for marks in (sentences, words):
                script_spans(script, marks, duration)
            self.assertAlmostEqual(sentences[-1]["end"], words[-1]["end"], places=3)
            self.assertAlmostEqual(sentences[3]["start"], first["end"], places=3)
            raw = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path),
                                           "-ac", "1", "-ar", "12000", "-f", "f32le", "-"])
            samples = np.frombuffer(raw, dtype="<f4")
            for event in (first, second):
                index = event["word_index"]
                self.assertAlmostEqual(words[index]["end"], event["start"], places=3)
                self.assertAlmostEqual(words[index+1]["start"], event["end"], places=3)
                left, right = (round(event[key]*12000) for key in ("start", "end"))
                self.assertLess(np.max(np.abs(samples[left+300:right-300])), .001)
                self.assertGreater(np.max(np.abs(samples[right:right+300])), .02)

    def test_no_cut_in_speech_even_if_word_marks_suggest_a_gap(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"body.wav"
            recording(path, 2)
            source = path.read_bytes()
            marks = [dict(text="¿Sube?", start=0, end=.7), dict(text="Baja.", start=1., end=2)]
            words, events = karlo_voice.reflection_pauses(path, "¿Sube? Baja.", marks, 0., 0)
            self.assertEqual(events[0]["status"], "unverified")
            self.assertEqual(words, marks)
            self.assertEqual(path.read_bytes(), source)

    def test_contiguous_marks_inside_a_pause_follow_the_audible_words(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"body.wav"
            for right, added in [(1.2, .6), (1.9, 0)]:
                with self.subTest(right=right):
                    recording(path, 2.5, [(.7, right)])
                    marks = [dict(text="¿Sube?", start=0, end=1.), dict(text="Baja.", start=1., end=2.5)]
                    words, events = karlo_voice.reflection_pauses(path, "¿Sube? Baja.", marks, 0., 0)
                    self.assertAlmostEqual(words[0]["end"], .7)
                    self.assertAlmostEqual(words[1]["start"], right+added)
                    self.assertAlmostEqual(words[1]["end"], 2.5+added)
                    self.assertAlmostEqual(events[0]["start"], words[0]["end"])
                    self.assertAlmostEqual(events[0]["end"], words[1]["start"])
                    self.assertAlmostEqual(events[0]["added_seconds"], added)
                    with wave.open(str(path), "rb") as source:
                        self.assertAlmostEqual(source.getnframes()/source.getframerate(), words[1]["end"])

    def test_doubtful_pause_covering_a_whole_word_preserves_the_take(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"body.wav"
            recording(path, 2, [(.4, .9)])
            source = path.read_bytes()
            marks = [dict(text="¿Y", start=0, end=.5), dict(text="si?", start=.5, end=.7),
                     dict(text="Mira.", start=.8, end=2)]
            words, events = karlo_voice.reflection_pauses(path, "¿Y si? Mira.", marks, 0., 0)
            self.assertEqual(events[0]["status"], "unverified")
            self.assertEqual(words, marks)
            self.assertEqual(path.read_bytes(), source)

    def test_short_sentences_end_with_the_word_without_extending_into_the_next(self):
        words = [dict(text="¿Y?", start=0, end=.1), dict(text="Sigue.", start=.1, end=.9),
                 dict(text="¿No?", start=.91, end=1.)]
        sentences = audio._reconstruct_sentences_from_words(words)
        script_spans("¿Y? Sigue. ¿No?", sentences, 1.)
        self.assertEqual(sentences, words)

    def test_stories_outside_the_series_keep_their_own_cadence(self):
        def take(text, path, *, style, voice):
            self.assertIn(audio.DEFAULT_PERUVIAN_COLLOQUIAL_STYLE, style)
            self.assertEqual(text, "¿Qué pasó? Lo vemos.")
            recording(path, 2, [(.8, 1.1)])
            words = distribute_words(text.split()[:2], 0, .8) + distribute_words(text.split()[2:], 1.1, 2)
            path.with_name("WORD_BOUNDARIES.json").write_text(json.dumps(words))
            return True

        with tempfile.TemporaryDirectory() as folder, patch.object(audio, "generate_speech_gemini", side_effect=take):
            path = Path(folder)/"voz.mp3"
            duration = audio.generate_presented_speech("Soy Karlo. ¿Qué pasó? Lo vemos.", path)
            self.assertAlmostEqual(duration, 3.1805, places=2)
            self.assertNotIn("direction", audio.read_voice_profile(path))

    def test_fast_take_gets_one_bounded_correction_before_alignment(self):
        text = "Mira la ficha. " * 8

        def take(_, path, **options):
            recording(path, 6)
            path.with_name("WORD_BOUNDARIES.json").write_text("[]")
            return True

        with (tempfile.TemporaryDirectory() as folder, patch.object(audio, "generate_speech_gemini", side_effect=take),
              patch.object(audio, "extract_word_boundaries_whisper", return_value=None) as whisper):
            path = Path(folder)/"body.wav"
            duration = audio.generate_speech(text, path, require_gemini=True, educational=True)
            whisper.assert_called_once()
            self.assertAlmostEqual(duration, 6/.96, delta=.05)
            self.assertEqual(audio.read_voice_profile(path)["direction"]["body_tempo"], .96)
            marks = json.loads(path.with_name("WORD_BOUNDARIES.json").read_text())
            script_spans(text, marks, duration)
            self.assertAlmostEqual(marks[-1]["end"], duration, delta=.05)

    def test_bad_educational_marks_preserve_the_previous_take(self):
        def take(_, path, **options):
            recording(path, 2)
            path.with_name("WORD_BOUNDARIES.json").write_text(json.dumps([
                dict(text="¿Sube?", start=.1, end=.8)]))
            return True

        with tempfile.TemporaryDirectory() as folder, patch.object(audio, "generate_speech_gemini", side_effect=take):
            path = Path(folder)/"voz.mp3"
            path.write_bytes(b"toma anterior")
            audio.write_voice_profile(path, {"version": 1})
            with self.assertRaisesRegex(ValueError, "Faltan subtítulos"):
                audio.generate_presented_speech("Soy Karlo. ¿Sube? Baja.", path, educational=True)
            self.assertEqual(audio.read_voice_profile(path)["version"], 1)
            self.assertEqual(path.read_bytes(), b"toma anterior")

    def test_second_direction_uses_measured_seconds_and_the_same_text(self):
        # 175 palabras a 155 ppm dan la lectura objetivo de 68 segundos.
        script = "Soy Karlo. " + "Mira la ficha. " * 58 + "¿Sube?"
        styles = []

        def take(text, path, *, voice, style):
            self.assertEqual(text, script.removeprefix("Soy Karlo. ").strip())
            self.assertEqual(voice, "Puck")
            styles.append(style)
            recording(path, 54.91 if len(styles) == 1 else 68)
            return True

        with (tempfile.TemporaryDirectory() as folder, patch.object(audio, "generate_speech_gemini", side_effect=take),
              patch.object(audio, "extract_word_boundaries_whisper", return_value=None)):
            path = Path(folder)/"voice.mp3"
            seconds = asyncio.run(pipeline.synthesize_voiceover(script, path, require_puck=True))
            self.assertEqual(len(styles), 2)
            self.assertIn("54.91 segundos", styles[1])
            self.assertIn("68 segundos", styles[1])
            self.assertIn("155 palabras por minuto", styles[1])
            self.assertGreater(seconds, 69)
            profile = audio.read_voice_profile(path)
            self.assertAlmostEqual(profile["direction"]["previous_source_seconds"], 54.91, places=2)
            self.assertEqual(profile["direction"]["body_tempo"], 1.)
            self.assertEqual(profile["coverage"]["tempo"], 1.)
            self.assertLessEqual(profile["coverage"]["padding_seconds"], .45)

    def test_child_pace_retries_a_full_take_above_180_wpm(self):
        def take(script, path, **options):
            path.write_bytes(b"toma de prueba")
            audio.write_voice_profile(path, {"direction":{"source_seconds":62}})
            return 62 if options["previous_seconds"] is None else 73

        with (tempfile.TemporaryDirectory() as folder,
              patch.object(pipeline, "generate_presented_speech", side_effect=take) as record):
            pipeline._direct_puck("Mira la ficha. " * 63, Path(folder)/"voice.mp3", {})
            self.assertEqual(record.call_count, 2)
            self.assertEqual(record.call_args.kwargs["previous_seconds"], 62)

    def test_rapid_full_length_recordings_do_not_loop_or_replace_good_audio(self):
        def rapid(script, path, **options):
            path.write_bytes(b"voz acelerada")
            audio.write_voice_profile(path, {"direction":{"source_seconds":60}})
            return 62

        with (tempfile.TemporaryDirectory() as folder,
              patch.object(pipeline, "generate_presented_speech", side_effect=rapid) as recording_mock):
            path = Path(folder)/"voice.mp3"
            path.write_bytes(b"anterior")
            with self.assertRaisesRegex(ValueError, "dos tomas"):
                asyncio.run(pipeline.synthesize_voiceover("Soy Karlo. " + "Muevo la ficha. "*76, path, require_puck=True))
            self.assertEqual(recording_mock.call_count, 2)
            self.assertEqual(path.read_bytes(), b"anterior")
