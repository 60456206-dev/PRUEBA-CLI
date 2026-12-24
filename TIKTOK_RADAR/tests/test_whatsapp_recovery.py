import hashlib
import json
import os
import sys
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import reintentar_entregas as retry
import whatsapp_monitor as monitor


class TestWhatsAppRecovery(unittest.TestCase):
    def test_replica_retries_only_unconfirmed_packages_without_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second, other = (root / name for name in ("a", "b", "c"))
            for folder in (first, second, other):
                folder.mkdir()
            for folder in (first, second):
                (folder / "WHATSAPP_PENDIENTE").write_text("{}")
            attempts = []

            def reply(request, **kwargs):
                self.assertEqual(request.full_url, "http://127.0.0.1:5050/send-delivery")
                directory = json.loads(request.data)["deliveryDir"]
                attempts.append(directory)
                data = {"success": True, "deliveryDir": directory,
                        "sha256_master": "mp4", "sha256_portada": "jpg", "messageId": "video",
                        "ack": 1, "portada_messageId": "imagen", "portada_ack": 0 if len(attempts) == 1 else 1}
                from io import StringIO
                return StringIO(json.dumps(data))

            with mock.patch.object(monitor, "ENTREGAS_DIR", root), \
                 mock.patch.object(monitor, "_reviewed_package_hashes", return_value=("mp4", "jpg")), \
                 mock.patch.object(monitor.urllib.request, "urlopen", side_effect=reply), \
                 mock.patch.object(monitor, "send_whatsapp") as text:
                self.assertFalse(monitor.send_pending_deliveries())
                self.assertTrue((first / "WHATSAPP_PENDIENTE").exists())
                self.assertFalse((second / "WHATSAPP_PENDIENTE").exists())
                (second / "WHATSAPP_PENDIENTE").write_text("{}")
                self.assertTrue(monitor.send_pending_deliveries())
                self.assertEqual(attempts, [str(first), str(second), str(first)])
                self.assertFalse(list(root.glob("*/WHATSAPP_PENDIENTE")))
                text.assert_not_called()

    def test_failed_attachment_never_reports_success_from_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            media = Path(tmp) / "cover.jpg"
            with mock.patch.object(monitor.urllib.request, "urlopen", side_effect=OSError) as send, \
                 mock.patch.object(monitor, "load_config") as fallback:
                self.assertFalse(monitor.send_whatsapp("aviso", media))
                send.assert_not_called()
                media.write_bytes(b"portada")
                self.assertFalse(monitor.send_whatsapp("aviso", media))
                send.assert_called_once()
                fallback.assert_not_called()

    def test_saved_receipt_uses_current_owner_when_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            recipient_hash = hashlib.sha256(b"propietario").hexdigest()
            record = {"sha256_master": "mp4", "sha256_portada": "jpg", "messageId": "doc", "ack": 2,
                      "portada_messageId": "img", "portada_ack": 1, "destinatario_sha256": recipient_hash}
            (folder / "WHATSAPP_RECIBO.json").write_text(json.dumps(record))
            (folder / "WHATSAPP_PENDIENTE").touch()
            owner_path = folder / ".whatsapp_owner.json"
            with mock.patch.object(monitor.Path, "home", return_value=folder), \
                 mock.patch.object(monitor, "_reviewed_package_hashes", return_value=("mp4", "jpg")), \
                 mock.patch.object(monitor.urllib.request, "urlopen", side_effect=OSError) as send:
                owner_path.write_text(json.dumps({"ownerWid": "propietario"}))
                self.assertTrue(monitor.send_whatsapp_delivery(folder, max_retries=1, send_text_fallback=False))
                send.assert_not_called()
                owner_path.write_text(json.dumps({"ownerWid": "otro"}))
                self.assertFalse(monitor.send_whatsapp_delivery(folder, max_retries=1, send_text_fallback=False))
                send.assert_called_once()

    def test_retry_recovers_current_episode_and_reports_remaining_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, last = (root / "entregas" / name for name in ("01", "02"))
            for folder in (first, last):
                folder.mkdir(parents=True)
                (folder / "WHATSAPP_PENDIENTE").touch()
            (last / retry.MASTER).write_bytes(b"mp4")
            status = {"state": "failed", "last_error": "RuntimeError: El MP4 queda pendiente de envío en 02",
                      "delivery_dir": str(last)}
            with mock.patch.object(retry, "ROOT", root), \
                 mock.patch.object(retry, "acquire_production_lock", return_value=nullcontext()), \
                 mock.patch.object(retry, "read_production_status", return_value=status), \
                 mock.patch.object(retry, "write_production_status") as write, \
                 mock.patch.object(retry, "send_whatsapp_delivery", return_value=True) as send, \
                 mock.patch.object(retry, "rotate"):
                self.assertEqual(retry.main(), 1)
                send.assert_called_once_with(last, max_retries=1, send_text_fallback=False)
                self.assertEqual(write.call_args.args[0]["state"], "completed")
                self.assertTrue((first / "WHATSAPP_PENDIENTE").exists())
                self.assertFalse((last / "WHATSAPP_PENDIENTE").exists())
                write.reset_mock()
                retry.complete_retried_delivery(first)
                status["last_error"] = "Error de render"
                retry.complete_retried_delivery(last)
                write.assert_not_called()

    def test_webhook_checks_sender_and_gateway_or_twilio_signature(self):
        body = "MessageSid=simulado&From=whatsapp%3A%2B51999000111&Body=estado"
        sender = "whatsapp:+51999000111"
        cfg = {"phone": "+51999000111", "twilio_token": "test-only"}
        with mock.patch.dict(os.environ, {"TWILIO_WEBHOOK_URL": "https://example.test/wa",
                                         "WHATSAPP_WEBHOOK_TOKEN": "test-proxy"}, clear=True):
            signature = {"X-Twilio-Signature": "7l2A9N3R41LQvepR7tv77Mn3xjk="}
            self.assertTrue(monitor.authorized_webhook(body, signature, sender, cfg))
            self.assertFalse(monitor.authorized_webhook(body + "s", signature, sender, cfg))
            self.assertFalse(monitor.authorized_webhook(body, {}, sender, cfg))
            bearer = {"Authorization": "Bearer test-proxy"}
            self.assertTrue(monitor.authorized_webhook(body, bearer, sender, cfg))
            self.assertFalse(monitor.authorized_webhook(body, bearer, "51999000222", cfg))
