import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from respaldo_masters import audit, preserve_master
from retencion_entregas import rotate
from visual_originality import MASTER, archive, digest, save_json


class RespaldoMastersTests(unittest.TestCase):
    def test_restores_exact_original_and_date_without_replacing_changed_master(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "entregas" / "episodio"
            folder.mkdir(parents=True)
            master = folder / MASTER
            master.write_bytes(b"master certificado")
            os.utime(master, (1000, 1000))
            sha = digest(master)
            registry = root / "historial_visual"
            registry.mkdir()
            save_json(registry / (sha + ".json"), {"sha256": sha, "episode": folder.name})
            self.assertTrue(audit(root, complete=True))
            master.write_bytes(b"otro montaje")
            self.assertFalse(audit(root, complete=True))
            self.assertEqual(master.read_bytes(), b"otro montaje")
            master.unlink()
            self.assertFalse(audit(root))
            self.assertTrue(audit(root, complete=True))
            self.assertEqual(master.read_bytes(), b"master certificado")
            self.assertEqual(master.stat().st_mtime, 1000)

    def test_invalid_source_leaves_no_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            master = root / MASTER
            master.write_bytes(b"otra version")
            with self.assertRaises(ValueError):
                preserve_master(root, master, "a" * 64)
            self.assertEqual(list((root / "masters").iterdir()), [])

    def test_audit_reports_unregistered_delivery_and_orphan_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            deliveries = root / "entregas"
            master = deliveries / "episodio" / MASTER
            master.parent.mkdir(parents=True)
            master.write_bytes(b"certificado")
            sha = digest(master)
            archive(root, {"sha256": sha, "episode": master.parent.name})
            self.assertTrue(audit(root, complete=True))
            extra = deliveries / "otra" / MASTER
            extra.parent.mkdir()
            extra.write_bytes(b"master sin registrar")
            orphan = root / "historial_visual" / "masters" / ("1" * 64 + ".mp4")
            orphan.write_bytes(b"respaldo sin registrar")
            with redirect_stdout(StringIO()) as output:
                self.assertFalse(audit(root, complete=True))
            for path in (extra, orphan):
                self.assertIn(str(path.relative_to(root)), output.getvalue())
            self.assertEqual(len(list((root / "historial_visual").glob("*.json"))), 1)

    def test_broken_manifest_and_damaged_backup_do_not_prevent_other_backups(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            masters = []
            for i in range(2):
                master = root / "entregas" / str(i) / MASTER
                master.parent.mkdir(parents=True)
                master.write_bytes(bytes([i]))
                sha = digest(master)
                archive(root, {"sha256": sha, "episode": master.parent.name})
                masters.append((sha, master))
            registry = root / "historial_visual"
            (registry / "000.json").write_text("{")
            (bad_sha, _), (good_sha, good_master) = sorted(masters)
            backups = registry / "masters"
            backups.mkdir()
            bad_copy = backups / (bad_sha + ".mp4")
            bad_copy.write_bytes(b"incompleto")
            self.assertFalse(audit(root, complete=True))
            self.assertEqual(bad_copy.read_bytes(), b"incompleto")
            self.assertEqual((backups / (good_sha + ".mp4")).read_bytes(), good_master.read_bytes())

    def test_competing_manifests_cannot_restore_an_arbitrary_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            registry = root / "historial_visual"
            master = root / "entregas" / "episodio" / MASTER
            master.parent.mkdir(parents=True)
            for content in (b"primera version", b"otra version"):
                master.write_bytes(content)
                sha = digest(master)
                archive(root, {"sha256": sha, "episode": master.parent.name})
                preserve_master(registry, master, sha)
            master.unlink()
            with redirect_stdout(StringIO()) as output:
                self.assertFalse(audit(root, complete=True))
            self.assertIn("varias huellas", output.getvalue())
            self.assertFalse(master.exists())

    def test_rotation_requires_historical_identity_and_a_verified_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i in range(1, 4):
                master = root / "entregas" / f"2026-12-0{i}_EDU" / MASTER
                master.parent.mkdir(parents=True)
                master.write_bytes(bytes([i]))
                os.utime(master, (i, i))
                if i == 1:
                    oldest = master
                    proxy = master.with_name("VIDEO_QC_SAFEZONE.mp4")
                    proxy.write_bytes(b"proxy")
            registry = root / "historial_visual"
            sha = digest(oldest)
            with self.assertRaisesRegex(ValueError, "huella visual"):
                rotate(root)
            self.assertFalse(list(registry.glob("*.json")))
            archive(root, {"sha256": sha, "episode": "otra", "shots": [{"strategy": "s"}]})
            with self.assertRaisesRegex(ValueError, "huella visual"):
                rotate(root, apply=True)
            archive(root, {"sha256": sha, "episode": oldest.parent.name, "shots": [{"strategy": "s"}]})
            self.assertEqual(rotate(root), [proxy])
            self.assertFalse((registry / "masters").exists())
            backup = registry / "masters" / (sha + ".mp4")
            backup.parent.mkdir()
            backup.write_bytes(b"incompleto")
            with self.assertRaisesRegex(ValueError, "Huella distinta"):
                rotate(root, apply=True)
            self.assertEqual(proxy.read_bytes(), b"proxy")
            backup.unlink()
            self.assertEqual(rotate(root, apply=True), [proxy])
            self.assertFalse(proxy.exists())
            self.assertEqual(digest(backup), sha)
            self.assertEqual(digest(oldest), sha)
