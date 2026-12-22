import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import ensamblador_final as edit
from caption_timing import rendered_captions


class SubtitulosInfantiles(unittest.TestCase):
    def test_saludo_italiano_conserva_los_grupos_de_lectura(self):
        script = "Ciao, amici! Soy Karlo. ¡Mira esto! Fíjate en el punto rojo."
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "sub.ass"
            edit.generate_kinetic_ass(script, 7., target, "")
            self.assertGreater(rendered_captions(target, {"script":script}, 7.), 0)
            lines = [re.sub(r"\{[^}]*\}", "", line.split(",", 9)[9])
                     for line in target.read_text(encoding="utf-8-sig").splitlines() if line.startswith("Dialogue:")]
            self.assertEqual(lines[:2], ["CIAO, AMICI!", "SOY KARLO."])
            self.assertIn("EN EL PUNTO ROJO.", lines)

    def test_pistas_completas_con_las_marcas_originales(self):
        script = ("Soy Karlo. ¡Mira esto! Fíjate en el punto rojo. "
                  "Dibujo una raya blanca a su altura. Mira los dos conos.")
        marks = [dict(text=w, start=i * .4, end=i * .4 + .35)
                 for i, w in enumerate(script.split())]
        duration = len(marks) * .4
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "sub.ass"
            timestamps = Path(temp) / "WORD_BOUNDARIES.json"
            timestamps.write_text(json.dumps(marks))
            edit.generate_kinetic_ass(script, duration, target, "", word_boundaries_file=timestamps)
            events = [line.split(",", 9)[9] for line in target.read_text(encoding="utf-8-sig").splitlines()
                      if line.startswith("Dialogue:")]
            # El control del montaje coteja texto, orden, inicio y fin de cada grupo.
            self.assertEqual(rendered_captions(target, {"script": script}, duration), len(events))
        lines = [re.sub(r"\{[^}]*\}", "", event) for event in events]
        for phrase in ("EN EL PUNTO ROJO.", "UNA RAYA BLANCA", "DOS CONOS."):
            self.assertTrue(any(phrase in line for line in lines), lines)
        self.assertFalse(any(edit._is_proclitic_word(line.split()[-1]) for line in lines), lines)
        red = events[lines.index("EN EL PUNTO ROJO.")]
        for start in (400, 800, 1200):
            self.assertIn(rf"\t({start},{start + 45},", red)

    def test_pausa_real_prevalece_sobre_el_color(self):
        words = ["El", "punto", "rojo", "baja."]
        marks = [dict(text=w, start=t, end=t + .4) for w, t in zip(words, [0., .4, 1.4, 1.8])]
        lines = list(edit._caption_lines([], marks, karlo=True))
        self.assertEqual([group for group, size in lines], [marks[:2], marks[2:]])

    def test_evitar_destello_antes_de_la_pista(self):
        marks = [dict(text=w, start=start, end=end) for w, start, end in zip(
            "Dibujo una raya blanca".split(), [0, .22, .42, .60], [.22, .42, .60, .92])]
        lines = list(edit._karlo_caption_lines(marks, lambda words: 54 * len(" ".join(words)), 780))
        self.assertEqual([group for group, size in lines], [marks])
        self.assertGreaterEqual(lines[0][1], 48)

    def test_referencias_nuevas_caben_sin_desbordar_la_pantalla(self):
        words = "Los círculos azules van sobre la mesa verde.".split()
        marks = [dict(text=w, start=i * .4, end=(i+1) * .4) for i, w in enumerate(words)]
        with patch.object(edit, "_caption_font", return_value=None):
            lines = list(edit._caption_lines([], marks, karlo=True))
        texts = [" ".join(row["text"] for row in group) for group, size in lines]
        self.assertEqual(" ".join(texts), " ".join(words))
        self.assertTrue(any("círculos azules" in text for text in texts), texts)
        self.assertTrue(any("mesa verde." in text for text in texts), texts)
        for text, (_, size) in zip(texts, lines):
            self.assertGreaterEqual(size, 48)
            self.assertLessEqual(65.2 * len(text) * size / 78 * 1.06, 1080 - 65 - 170 - 18)
