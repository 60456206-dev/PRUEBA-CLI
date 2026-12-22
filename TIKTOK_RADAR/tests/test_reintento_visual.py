import os
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from ensamblador_final import assemble_final_video
from original_episode import (
    VisualCorrectionRequired, request_visual_correction, restore_visual_retry, revision_destination,
)
from revision_local_miga import LayoutCorrectionRequired
from revision_miga import preserve_preview
from visual_originality import MASTER, digest, read_json, save_json


class VisualRetryTests(unittest.TestCase):
    def test_rejection_identifies_failed_shots_instead_of_praising_the_cover(self):
        review = {
            "recomendacion": "ajustar",
            "motivo": "El texto del titular es perfectamente legible.",
            "portada_legible": True,
            "escenario_reconocible": False,
            "apertura_con_accion": False,
            "planos": [
                {"id": "SH01", "visible": True, "observacion": "Karlo saluda."},
                {"id": "SH02", "visible": False, "observacion": "La torre tapa la válvula. " + "Detalles " * 30},
                *[{"id": shot, "visible": False, "observacion": "Falta el giro."}
                  for shot in ("SH04", "SH05", "SH08")],
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            with self.assertRaises(VisualCorrectionRequired) as caught:
                request_visual_correction(work, work / "piloto", {}, None, review)
            self.assertEqual(read_json(work / "piloto_AJUSTES.json"), review)
        message = str(caught.exception)
        self.assertLessEqual(len(message), 140)
        for text in ("SH02", "SH04", "SH05", "SH08", "Escenario", "Apertura", "La torre tapa la válvula"):
            self.assertIn(text, message)
        self.assertNotIn("SH01", message)
        self.assertNotIn("legible", message)

    def test_revision_number_follows_surviving_and_archived_revisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "piloto_R4"
            source.mkdir()
            (source / MASTER).touch()
            (source.parent / "piloto_R6").mkdir()
            (source.parent / "otra_serie_R25").mkdir()
            (source.parent / "piloto_R40_AJUSTES.json").touch()
            self.assertEqual(revision_destination(source).name, "piloto_R7")
            self.assertEqual(revision_destination(source, [{"episode": "piloto_R10"}]).name, "piloto_R11")

    def test_automatic_retry_and_restart_keep_latest_notes_and_same_recording(self):
        for interrupt_receipt, layout_first in ((False, False), (True, False), (False, True)):
            with self.subTest(interrupt_receipt=interrupt_receipt, layout_first=layout_first):
                self.run_interrupted_retry(interrupt_receipt, layout_first)

    def run_interrupted_retry(self, interrupt_receipt, layout_first):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "entregas" / "piloto_R2"
            source.mkdir(parents=True)
            source.with_name("piloto_R3").mkdir()
            (source / MASTER).write_bytes(b"master publicado")
            (source / "voz.mp3").write_bytes(b"voz publicada")
            save_json(source / "metadata.json", dict(serie="ingenieria", audio_file="voz.mp3", script="Hola.",
                      genre="E3", observaciones_visuales={"motivo":"revision anterior ya resuelta"}))
            # Un informe antiguo de otro MP4 tampoco debe gobernar esta revisión.
            save_json(source.with_name("piloto_R2_AJUSTES.json"), {"sha256_master":"otro","motivo":"anterior"})
            expected = {"voz.mp3":b"voz del nuevo montaje",
                        "WORD_BOUNDARIES.json":b'[{"text":"Hola.","start":0.1,"end":0.7}]',
                        "SENTENCE_BOUNDARIES.json":b'[{"text":"Hola.","start":0.0,"end":0.8}]'}
            notes, reports = [], []
            receipt = source.with_name("piloto_R4_AJUSTES.json")
            preview = source / ".revision_pendiente"
            replace = os.replace

            def publish(staged, target):
                if interrupt_receipt and Path(target) == receipt and len(reports) == 2:
                    raise OSError("interrupción al guardar la ficha")
                return replace(staged, target)

            async def record_voice(script, path, **kwargs):
                for name, data in expected.items():
                    (path.parent / name).write_bytes(data)

            def design(meta, *args):
                notes.append(meta.get("observaciones_visuales"))
                return [{"strategy":"Mostrar el giro"}]

            def render(scenes, starts, duration, audio, captions, master, cover, *, cache):
                if layout_first and len(notes) == 1:
                    error = LayoutCorrectionRequired([{"id": "SH01", "incidencias": ["mando oculto"]}])
                    reports.append(error.review)
                    raise error
                cache.mkdir(exist_ok=True)
                captions.touch()
                master.write_text(f"montaje {len(notes)}")

            def check_visual(folder, meta, *args, **kwargs):
                for name, data in expected.items():
                    self.assertEqual((folder / name).read_bytes(), data)
                if len(notes) == 3:
                    return True
                report = {"recomendacion":"ajustar", "motivo":f"ajuste {len(notes)}", "sha256_master":digest(folder/MASTER)}
                save_json(folder / "REVISION_VISUAL.json", report)
                reports.append(report)
                preserve_preview(folder)
                return False

            with ExitStack() as stack:
                def mock(target, *args, **kwargs):
                    return stack.enter_context(patch(target, *args, **kwargs))

                mock("original_episode.__file__", str(root / "tools" / "original_episode.py"))
                voice = mock("pipeline_autonomo.synthesize_voiceover", side_effect=record_voice)
                mock("original_episode.load_history", return_value=[])
                mock("ensamblador_final.probe_duration", return_value=1)
                mock("original_episode.timed_beats", return_value=[{"shot_id":"SH01", "start_sec":0}])
                mock("original_episode.design_scenes", side_effect=design)
                mock("original_episode.validate_scene")
                mock("original_episode.check_strategies")
                mock("ensamblador_final.generate_kinetic_ass")
                mock("ensamblador_final.synthesize_broadcast_audio_master")
                mock("miga.render", side_effect=render)
                mock("original_episode.describe_episode")
                mock("original_episode.os.replace", side_effect=publish)
                mock("original_episode.subprocess.run")
                mock("revision_miga.verify", side_effect=check_visual)
                mock("original_episode.record", side_effect=lambda video, *_: {"sha256":digest(video),"shots":[{}]})
                mock("original_episode.check_pictures")
                qc = mock("video_qc_inspector.VideoQCInspector")
                qc.return_value.run_full_qc.return_value = {
                    "verdict":"PASS", "score":100, "artifacts":{}, "stream_info":{"duration":1},
                    "audio_qc":{"integrated_lufs":-14},
                }
                with self.assertRaises(OSError if interrupt_receipt else VisualCorrectionRequired):
                    assemble_final_video(source)
                self.assertEqual(read_json(receipt), reports[0] if interrupt_receipt else reports[1])
                self.assertFalse(source.with_name("piloto_R4").exists())
                self.assertEqual(digest(preview / MASTER), reports[1]["sha256_master"])
                if interrupt_receipt:
                    (preview / MASTER).write_bytes(b"otra previsualizacion")
                master = assemble_final_video(source)

            self.assertEqual(notes, [None, *reports])
            self.assertEqual(read_json(source.with_name("piloto_R2_AJUSTES.json"))["motivo"], "anterior")
            voice.assert_awaited_once()
            self.assertEqual(master, source.with_name("piloto_R4") / MASTER)
            self.assertEqual((source / "voz.mp3").read_bytes(), b"voz publicada")
            self.assertEqual((source / MASTER).read_bytes(), b"master publicado")
            self.assertEqual((root / "historial_visual" / "masters" / (digest(master) + ".mp4")).read_bytes(),
                             master.read_bytes())
            for name, data in expected.items():
                self.assertEqual((master.parent / name).read_bytes(), data)
            self.assertFalse((source / ".render_miga").exists())
            self.assertEqual(preview.exists(), interrupt_receipt)
            if preview.exists():
                self.assertEqual((preview / MASTER).read_bytes(), b"otra previsualizacion")

    def test_legacy_destination_receipt_belongs_to_this_sources_rejected_master(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "piloto"
            preview = source / ".revision_pendiente"
            work = source / ".montaje-test"
            preview.mkdir(parents=True)
            work.mkdir()
            destination = source.with_name("piloto_R3")
            receipt = destination.with_name("piloto_R3_AJUSTES.json")
            (preview / MASTER).write_bytes(b"rechazado")
            (preview / "voz.mp3").write_bytes(b"voz que se reviso")
            save_json(preview / "metadata.json", {"script":"Hola."})
            save_json(preview / "WORD_BOUNDARIES.json", [{"text":"Hola.","start":0,"end":1}])
            for sha, script in [("otro", "Hola."), (digest(preview/MASTER), "Otro guion.")]:
                save_json(receipt, {"sha256_master":sha})
                self.assertIsNone(restore_visual_retry(source, destination, work, "voz.mp3", "origen", script)[1])
                self.assertEqual(list(work.iterdir()), [])
            review = {"sha256_master":digest(preview / MASTER),"motivo":"El mando salió de cuadro"}
            save_json(receipt, review)
            self.assertEqual(restore_visual_retry(source, destination, work, "voz.mp3", "origen", "Hola.")[1], review)
            self.assertEqual((work / "voz.mp3").read_bytes(), (preview / "voz.mp3").read_bytes())
            self.assertEqual((work / "WORD_BOUNDARIES.json").read_bytes(), (preview / "WORD_BOUNDARIES.json").read_bytes())
            self.assertFalse((work / "SENTENCE_BOUNDARIES.json").exists())
