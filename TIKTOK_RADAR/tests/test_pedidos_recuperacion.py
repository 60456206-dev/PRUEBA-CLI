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
import reintento_diseno as retry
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
    def test_only_finished_edits_are_sent_once_each(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sent = []

            def render(folder):
                self.assertFalse((folder / "WHATSAPP_AVISOS").exists())
                self.assertFalse((folder / "WHATSAPP_PENDIENTE").exists())
                return render_package(folder)

            def deliver(request, **kwargs):
                self.assertTrue(request.full_url.endswith("/send-delivery"))
                sent.append(Path(json.loads(request.data)["deliveryDir"]).name)
                return receive(request, **kwargs)

            with (patch.object(runner, "assemble_final_video", side_effect=render),
                  patch.object(runner, "write_production_status"),
                  patch.object(monitor, "send_whatsapp") as text,
                  patch.object(monitor.urllib.request, "urlopen", side_effect=deliver)):
                for name in ("final", "final_corregido"):
                    folder = root / name
                    folder.mkdir()
                    (folder / "WHATSAPP_AVISOS").touch()
                    runner.produce_single_genre(skip_flow=True, custom_dir=str(folder), send_whatsapp=True)
                    self.assertTrue(monitor.confirms_saved_delivery(folder))
                    monitor.scan_delivery_state(folder, {})
                text.assert_not_called()
                self.assertEqual(sent, ["final", "final_corregido"])

    def test_design_retry_revokes_previous_intent_even_if_claim_fails(self):
        for damage in ("invalid_json", "changed_identity"):
            with self.subTest(damage=damage), tempfile.TemporaryDirectory() as temp:
                folder = Path(temp)
                (folder / "metadata.json").write_text(json.dumps({"serie": "ingenieria", "script": "Una turbina"}))
                narration = folder / "LOCUCION_NOTICIERO_62S.mp3"
                narration.write_bytes(b"voz")
                retry.schedule(folder, "diseno incompleto", True)
                if damage == "invalid_json":
                    (folder / retry.MARKER).write_text("{")
                else:
                    narration.write_bytes(b"otra voz")
                (folder / MASTER).touch()
                pending = folder / "WHATSAPP_PENDIENTE"
                notices = folder / "WHATSAPP_AVISOS"
                pending.touch()
                notices.touch()
                args = ["radar", "--retomar-diseno", "--dir", temp, "--no-whatsapp"]
                with (patch.object(sys, "argv", args), patch.object(runner, "acquire_production_lock"),
                      patch.object(monitor, "send_whatsapp") as text,
                      patch.object(monitor.urllib.request, "urlopen") as transport):
                    with self.assertRaises(ValueError):
                        runner.main()
                    self.assertFalse(pending.exists())
                    self.assertFalse(notices.exists())
                    monitor.scan_delivery_state(folder, {}, notify=True)
                    transport.assert_not_called()
                    text.assert_not_called()

    def test_cron_skips_damaged_retry_without_authorizing_a_send_or_stalling(self):
        import reintentar_entregas as cron

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second = [root / "entregas" / name for name in ("a", "b")]
            for folder in (first, second):
                folder.mkdir(parents=True)
                (folder / "metadata.json").write_text(json.dumps({"serie":"paradoja", "script":"Prueba"}))
                (folder / "LOCUCION_NOTICIERO_62S.mp3").write_bytes(b"voz")
                with patch.object(retry.time, "time", return_value=0):
                    retry.schedule(folder, "diseño", False)
            broken = retry.read_retry(first)
            for value in ([], dict(broken, enviar="false"), dict(broken, intentos=-1)):
                (first / retry.MARKER).write_text(json.dumps(value))
                with self.assertRaises(ValueError):
                    retry.claim(first)
                with (patch.object(cron, "ROOT", root), patch.object(cron, "acquire_production_lock"),
                      patch.object(cron.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as child,
                      patch.object(cron, "send_whatsapp_delivery") as send):
                    self.assertEqual(cron.main(), 1)
                    child.assert_called_once()
                    self.assertEqual(child.call_args.args[0][-1], str(second))
                    send.assert_not_called()

    def test_design_retry_persists_explicit_delivery_choice_before_cron_resumes(self):
        for omit_delivery in (True, False):
            with self.subTest(omit_delivery=omit_delivery), tempfile.TemporaryDirectory() as temp:
                folder = Path(temp)
                (folder / "metadata.json").write_text(json.dumps({"serie": "ingenieria", "script": "Una turbina"}))
                (folder / "LOCUCION_NOTICIERO_62S.mp3").write_bytes(b"voz")
                retry.schedule(folder, "diseno incompleto", True)
                args = ["radar", "--retomar-diseno", "--dir", temp]
                pending = folder / "WHATSAPP_PENDIENTE"
                pending.touch()
                with (patch.object(runner, "acquire_production_lock"),
                      patch.object(monitor, "send_whatsapp") as text,
                      patch.object(monitor.urllib.request, "urlopen", side_effect=receive) as transport):
                    # El turno aún no vence. La siguiente llamada simula el cron sin opciones.
                    with patch.object(sys, "argv", args + (["--no-whatsapp"] if omit_delivery else [])):
                        runner.main()
                    self.assertEqual(json.loads((folder / retry.MARKER).read_text())["enviar"], not omit_delivery)
                    self.assertEqual(pending.exists(), not omit_delivery)
                    meta_path = folder / "metadata.json"
                    source = json.loads(meta_path.read_text())
                    master = render_package(folder)
                    meta_path.write_text(json.dumps({**source, **json.loads(meta_path.read_text())}))
                    visual_path = folder / "REVISION_VISUAL.json"
                    report = json.loads(visual_path.read_text())
                    visual_path.write_text(json.dumps({**report, "modalidad": "serie"}))
                    (folder / "REVISION_LOCAL.json").write_text(json.dumps({
                        "estado": "conservar", "sha256_master": digest(master),
                    }))
                    with patch.object(sys, "argv", args):
                        runner.main()
                    monitor.scan_delivery_state(folder, {}, notify=True)
                    self.assertEqual(transport.call_count, int(not omit_delivery))
                    self.assertEqual((folder / "WHATSAPP_RECIBO.json").is_file(), not omit_delivery)
                    text.assert_not_called()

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

    def test_corrupt_checkpoint_preserves_order_and_unblocks_queue(self):
        for content in ("{", "[]", '{"completed": [null], "folder": null}'):
            with self.subTest(content=content), tempfile.TemporaryDirectory() as temp:
                queue = Path(temp) / "pedidos"
                queue.mkdir()
                first = queue / "100-aaaaaaaa-0000-0000-0000-000000000000.en-curso"
                second = queue / "101-bbbbbbbb-0000-0000-0000-000000000000.json"
                request = json.dumps({"args": ["tools/ejecutar_todo.py", "--no-whatsapp"]})
                first.write_text(request)
                first.with_suffix(".progreso").write_text(content)
                second.write_text(request)

                self.assertEqual(next_command(queue)[-1], first.stem)
                with (patch.dict(os.environ, TIKTOK_RADAR_STATE_DIR=temp),
                      patch.object(runner, "write_production_status") as status,
                      patch.object(runner, "_run_production_unlocked") as produce):
                    with self.assertRaisesRegex(ValueError, "conciliación"):
                        runner._run_production(SimpleNamespace(pedido=first.stem))
                    produce.assert_not_called()
                    self.assertIn(first.stem, status.call_args.args[0]["last_error"])
                self.assertEqual(first.with_suffix(".revision").read_text(), request)
                self.assertEqual(first.with_suffix(".progreso").read_text(), content)
                self.assertEqual(next_command(queue)[-1], second.stem)

    def test_broken_order_is_preserved_and_does_not_stop_next_order(self):
        for broken in ["{", "null", '{"args":[12]}',
                       '{"args":["tools/ejecutar_todo.py","--count","0"]}']:
            with self.subTest(broken=broken), tempfile.TemporaryDirectory() as temp:
                queue = Path(temp)
                first = queue / "100-aaaaaaaa-0000-0000-0000-000000000000.json"
                second = queue / "101-bbbbbbbb-0000-0000-0000-000000000000.json"
                first.write_text(broken)
                second.write_text(json.dumps({"args": ["tools/ejecutar_todo.py", "--no-whatsapp"]}))
                with (patch.object(runner, "acquire_production_lock") as lock,
                      patch.object(monitor, "write_production_status") as status,
                      patch.object(monitor, "send_whatsapp") as send):
                    lock.side_effect = runner.ProductionBusyError("ocupado")
                    next_command(queue)
                    self.assertTrue(first.exists())
                    status.assert_not_called()
                    lock.side_effect = None
                    self.assertEqual(next_command(queue)[-1], second.stem)
                    self.assertEqual(first.with_suffix(".revision").read_text(), broken)
                    self.assertIn(first.stem, status.call_args.args[0]["last_error"])
                    send.assert_not_called()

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
