import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import ejecutar_todo as runner
import whatsapp_monitor as monitor
from procesar_pedidos import next_command, OrderProgress
from visual_originality import MASTER, digest


def render_package(folder):
    master = folder / MASTER
    master.write_bytes(folder.name.encode())
    cover = folder / "PORTADA_TIKTOK_916.jpg"
    cover.write_bytes(b"portada")
    hashes = {"sha256_master": digest(master), "sha256_portada": digest(cover)}
    (folder / "metadata.json").write_text(json.dumps({"beats": [{"shot_id": "SH01"}]}))
    (folder / "QC_AUDIT_REPORT.json").write_text(json.dumps(dict(verdict="PASS", score=100, **hashes)))
    (folder / "REVISION_VISUAL.json").write_text(json.dumps(dict(
        modalidad="noticia", firma_editorial="revision", recomendacion="conservar", repeticiones=[],
        portada_legible=True, planos=[dict(id="SH01", visible=True)], **hashes)))
    return master


def receive(request, **_):
    payload = json.loads(request.data)
    folder = Path(payload["deliveryDir"])
    record = dict(deliveryDir=str(folder), success=True, ack=1, messageId="doc", portada_messageId="foto",
                  portada_ack=1, sha256_master=digest(folder / MASTER), sha256_portada=digest(folder / "PORTADA_TIKTOK_916.jpg"))
    if payload.get("expectedOwner"):
        record["destinatario_sha256"] = hashlib.sha256(payload["expectedOwner"].encode()).hexdigest()
    return io.BytesIO(json.dumps(record).encode())


class OrderRecoveryTests(unittest.TestCase):
    def test_monitor_and_recovery_require_persistent_intent(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "WHATSAPP_PENDIENTE").touch()  # La nueva ejecución retira la orden anterior.
            state = {}
            with (patch.object(runner, "assemble_final_video", side_effect=render_package),
                  patch.object(runner, "write_production_status"),
                  patch.object(monitor, "send_whatsapp") as text,
                  patch.object(monitor.urllib.request, "urlopen", side_effect=receive) as transport,
                  redirect_stdout(io.StringIO())):
                runner.produce_single_genre(skip_flow=True, custom_dir=str(folder), send_whatsapp=False)
                for notify in [True, False, True]:
                    monitor.scan_delivery_state(folder, state, notify=notify)
                    state = {}
                self.assertFalse(monitor.send_whatsapp_delivery(folder))
                text.assert_not_called()
                transport.assert_not_called()
                self.assertFalse((folder / "WHATSAPP_RECIBO.json").exists())
                monitor.request_delivery(folder)
                with ThreadPoolExecutor(2) as workers:
                    results = list(workers.map(monitor.send_whatsapp_delivery, (folder, folder)))
                self.assertEqual(results, [True, True])
                transport.assert_called_once()
                self.assertTrue(monitor.confirms_saved_delivery(folder))

    def test_resume_after_claim_after_master_and_after_receipt_in_batch(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            queue = root / "pedidos"
            queue.mkdir()
            ident = "100-aaaaaaaa-0000-0000-0000-000000000000"
            (queue / (ident + ".json")).write_text(json.dumps(
                {"args": ["tools/ejecutar_todo.py", "--genre", "E1"], "targetChat": "11111@c.us"}))
            args = SimpleNamespace(pedido=ident, no_lock=False, all=False, genre="E1", rank=3, count=2,
                                   dir=None, skip_flow=True, no_whatsapp=False, topic="Faro", editorial_notes="Muelle",
                                   mode="auto")
            def research(genre, rank_index, custom_topic, editorial_notes, on_directory, **_):
                self.assertEqual((genre, custom_topic, editorial_notes), ("E1_CIENCIA_CUERPO", "Faro", "Muelle"))
                folder = root / str(rank_index)
                folder.mkdir()
                on_directory(folder)
                (folder / "metadata.json").write_text("{}")
                return folder

            built = []
            def render(folder):
                built.append(folder.name)
                master = render_package(folder)
                if len(built) == 1: raise KeyboardInterrupt  # Señal antes de crear el pendiente
                return master

            finish = OrderProgress.complete
            finished = []
            def checkpoint(progress, master):
                finished.append(master.parent.name)
                if len(finished) == 1: raise KeyboardInterrupt  # Acuses en disco, avance aún pendiente
                finish(progress, master)

            lock = runner.acquire_production_lock
            with (patch.dict(os.environ, TIKTOK_RADAR_STATE_DIR=temp),
                  patch.object(runner, "acquire_production_lock", side_effect=lambda **kw: lock(root/"lock", **kw)),
                  patch.object(monitor.urllib.request, "urlopen", side_effect=receive) as transport,
                  patch.object(runner, "run_pipeline", side_effect=research) as select,
                  patch.object(runner, "assemble_final_video", side_effect=render),
                  patch.object(runner, "write_production_status"),
                  patch.object(OrderProgress, "complete", checkpoint), redirect_stdout(io.StringIO())):
                with patch.object(runner, "_run_production_unlocked", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                    runner._run_production(args)
                for _ in range(2):
                    self.assertEqual(next_command(queue)[-1], ident)
                    with self.assertRaises(KeyboardInterrupt):
                        runner._run_production(args)
                runner._run_production(args)
                runner._run_production(args)
                self.assertIsNone(next_command(queue))
                self.assertEqual(built, ["3", "4"])
                self.assertEqual(select.call_count, 2)
                self.assertEqual(transport.call_count, 2)
                self.assertTrue((queue / (ident + ".completado")).is_file())
                progress = json.loads((queue / (ident + ".progreso")).read_text())
                self.assertEqual([item["receipt"]["messageId"] for item in progress["completed"]], ["doc"] * 2)

    def test_old_ambiguous_order_and_cancellation(self):
        with tempfile.TemporaryDirectory() as temp:
            queue = Path(temp) / "pedidos"
            queue.mkdir()
            ident = "101-aaaaaaaa-0000-0000-0000-000000000000"
            old = queue / (ident + ".en-curso")
            old.write_text(json.dumps({"args": ["tools/ejecutar_todo.py", "--genre", "E1"]}))
            args = SimpleNamespace(pedido=ident)
            with (patch.dict(os.environ,TIKTOK_RADAR_STATE_DIR=temp),
                  patch.object(runner, "write_production_status"), patch.object(runner, "produce_single_genre") as render):
                with self.assertRaisesRegex(ValueError, "conciliación"):
                    runner._run_production(args)
                self.assertTrue(old.with_suffix(".revision").exists())
                old.with_suffix(".revision").rename(old.with_suffix(".cancelado"))
                runner._run_production(args)
                self.assertIsNone(next_command(queue))
                render.assert_not_called()
