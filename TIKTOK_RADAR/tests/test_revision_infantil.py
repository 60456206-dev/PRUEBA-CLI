"""Un plano correcto por sí solo no demuestra que se pueda seguir el experimento."""
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import revision_miga as reviewer
from visual_originality import MASTER, PLAN, digest, read_json, save_json
from whatsapp_monitor import _reviewed_package_hashes


class RevisionInfantil(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "episodio"
        self.folder.mkdir()
        self.audit = self.folder / "REVISION_VISUAL.json"
        (self.folder / MASTER).write_bytes(b"montaje")
        for name in ("PORTADA_TIKTOK_916.jpg", "REVISION_PLANOS.jpg"):
            Image.new("RGB", (180, 320), "blue").save(self.folder / name)
        sha = digest(self.folder / MASTER)
        save_json(self.folder / "QC_AUDIT_REPORT.json", dict(verdict="PASS", sha256_master=sha))
        self.local = dict(estado="conservar", sha256_master=sha, fotogramas=48)
        self.scenes, beats, shots, rows = [], [], [], []
        discovery = {"experimento": "Marca la altura de la punta.", "resultado": "La punta baja."}
        for i, (stage, phrase) in enumerate(discovery.items()):
            sid = f"SH{i+1:02d}"
            beats.append(dict(shot_id=sid, text=phrase, start_sec=i, end_sec=i+1, discovery_stage=stage))
            scene = dict(location="Balanza", reactionAt=16/23, experiment=dict(stage=stage,
                mode="response", anchor="punta", cause="Peso", effect="Giro",
                frames=24, action_frame=8, result_frame=16))
            self.scenes.append(scene)
            shots.append(dict(id=sid, **scene))
            rows.append(dict(id=sid, visible=True, reaccion_posterior=True, lugar_visible=True,
                             detalle_lugar="Pesas", demostracion_clara=True, evidencia_observada=phrase))
        self.meta = dict(serie="ingenieria", presenter="Karlo", setting="Mercado",
                         beats=beats, shots=shots, discovery=discovery, revision_infantil=True)
        save_json(self.folder / PLAN, self.scenes)
        self.report = dict(planos=rows, recomendacion="conservar", repeticiones=[], portada_legible=True,
                           escenario_reconocible=True, observacion_escenario="Pesas y frutas.",
                           apertura_con_accion=True, motivo="Se lee el título.")
        self.check = dict(lenguaje_sencillo=True, objeto_reconocible=True, pista_continua=True,
                          resultado_visible=True, causa_clara=True, plano_pista="SH01", plano_resultado="SH02",
                          pista_observada="La punta roja queda a la altura de la raya.",
                          resultado_observado="La punta roja queda por debajo de la raya.",
                          relato_infantil="Baja este lado porque le pusimos más manzanas.", ajustes=[])
        self.requests = []

    def verify(self):
        def reply(request, **kwargs):
            self.requests.append(json.loads(request.data))
            data = {"candidates": [{"content": {"parts": [{"text": json.dumps(self.report)}]}}]}
            return io.BytesIO(json.dumps(data).encode())

        save_json(self.folder / "metadata.json", self.meta)
        with patch.object(reviewer, "inspect_master", return_value=self.local), \
                patch.object(reviewer, "contact_sheet"), \
                patch.dict(os.environ, {"GEMINI_API_KEY": "simulada"}), \
                patch("urllib.request.urlopen", side_effect=reply):
            return reviewer.verify(self.folder, self.meta)

    def test_resamples_cuts_and_does_not_reuse_single_shot_assessment(self):
        frames = reviewer._samples(self.meta["beats"], self.scenes, 48, include_cuts=True)
        self.assertEqual(frames, [[0, 8, 16, 19, 23], [24, 32, 40, 43, 47]])
        del self.meta["revision_infantil"]
        self.assertTrue(self.verify())
        self.assertIsNotNone(_reviewed_package_hashes(self.folder))
        old = read_json(self.audit)
        self.meta["revision_infantil"] = True
        save_json(self.folder / "metadata.json", self.meta)
        self.assertIsNone(_reviewed_package_hashes(self.folder))
        self.report["comprension_infantil"] = self.check
        self.assertTrue(self.verify())
        self.assertNotEqual(read_json(self.audit)["firma_editorial"], old["firma_editorial"])
        self.assertIsNotNone(_reviewed_package_hashes(self.folder))
        self.assertTrue(self.verify())
        self.assertEqual(len(self.requests), 2)
        schema = self.requests[-1]["generationConfig"]["responseSchema"]
        self.assertIn("comprension_infantil", schema["required"])
        fields = schema["properties"]["comprension_infantil"]["required"]
        self.assertEqual(set(fields), set(self.check))
        for key in self.check:
            damaged = dict(self.check)
            del damaged[key]
            save_json(self.audit, dict(read_json(self.audit), comprension_infantil=damaged))
            self.assertIsNone(_reviewed_package_hashes(self.folder), key)

    def test_contradictory_cues_block_delivery_even_when_each_action_is_visible(self):
        self.report["comprension_infantil"] = dict(self.check, pista_continua=False,
            ajustes=[dict(plano="SH02", cambio="Conserva la punta roja al añadir la segunda manzana.")])
        self.assertFalse(self.verify())
        saved = read_json(self.audit)
        self.assertEqual(saved["recomendacion"], "ajustar")
        self.assertIn("SH02", saved["motivo"])
        self.assertIn("Conserva la punta roja", saved["motivo"])
        self.assertTrue((self.folder.parent / ".revision_pendiente" / MASTER).is_file())
        self.assertIsNone(_reviewed_package_hashes(self.folder))
        for edit in [*({k: False} for k in reviewer.CHILD_CHECKS), {"lenguaje_sencillo": 1},
                     {"relato_infantil": " "}, {"resultado_observado": ""},
                     {"plano_pista": "SH02", "plano_resultado": "SH01"}, {"plano_resultado": "SH01"},
                     {"ajustes": [{"plano": "SH02", "cambio": "Agrandar la punta roja."}]}]:
            save_json(self.audit, dict(saved, recomendacion="conservar", comprension_infantil=dict(self.check, **edit)))
            self.assertIsNone(_reviewed_package_hashes(self.folder), edit)

    def test_evidence_from_a_nonexistent_shot_never_certifies_the_master(self):
        self.report["comprension_infantil"] = dict(self.check, plano_pista="SH87")
        with self.assertRaisesRegex(RuntimeError, "revisión visual"):
            self.verify()
        self.assertEqual(read_json(self.audit)["estado"], "pendiente de revisión")
        self.assertIsNone(_reviewed_package_hashes(self.folder))

    def test_reversed_citations_are_not_a_valid_approval(self):
        self.report["comprension_infantil"] = dict(self.check, plano_pista="SH02", plano_resultado="SH01")
        with self.assertRaisesRegex(RuntimeError, "revisión visual"):
            self.verify()
        self.assertGreater(len(self.requests), 1)
        self.assertEqual(read_json(self.audit)["estado"], "pendiente de revisión")
        self.assertIsNone(_reviewed_package_hashes(self.folder))

    def test_reversed_citations_do_not_cancel_a_real_objection(self):
        self.report["comprension_infantil"] = dict(self.check, plano_pista="SH02", plano_resultado="SH01")
        self.report["portada_legible"] = False
        self.assertFalse(self.verify())
        self.assertEqual(len(self.requests), 1)
        self.assertEqual(read_json(self.audit)["recomendacion"], "ajustar")
        self.assertIsNone(_reviewed_package_hashes(self.folder))
