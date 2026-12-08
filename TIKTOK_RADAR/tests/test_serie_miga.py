import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from miga import block, place_host
from retencion_entregas import rotate
from visual_originality import fingerprint_scene, digest, MASTER


class MigaTests(unittest.TestCase):
    def test_costume_cannot_mask_a_repeated_set(self):
        prop = block([1,1,0],[1,1,1],"#ffaaee")
        def scene(x):
            value = {"nodes":[prop],"host":{"pos":[x,0,0],"outfit":[prop]}}
            place_host(value)
            return value
        self.assertEqual(fingerprint_scene(scene(1)), fingerprint_scene(scene(-1)))

    def test_rotation_preserves_pending_recent_and_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folders=[]
            history=[]
            for i in range(1,6):
                folder=root/"entregas"/f"2026-12-0{i}_EDU"
                folder.mkdir(parents=True)
                master=folder/MASTER
                master.write_bytes(bytes([i]))
                os.utime(master,(i,i))
                (folder/"metadata.json").write_text("{}")
                folders.append(folder)
                history.append({"sha256":digest(master),"shots":[{"strategy":"s"}]})
            (folders[1]/"WHATSAPP_PENDIENTE").touch()
            with patch("retencion_entregas.load_history",return_value=history):
                rotate(root,apply=True)
                rotate(root,apply=True)
            self.assertEqual([(f/MASTER).exists() for f in folders],[False,True,False,True,True])
            self.assertTrue(all((f/"metadata.json").exists() for f in folders))
