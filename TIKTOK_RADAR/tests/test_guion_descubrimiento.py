"""El texto que pasa a la voz debe ser el mismo experimento que se auditó."""
import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import pipeline_autonomo as pipeline
import scholar_researcher as scholar
import serie_educativa as serie


BALANZA = {
    "prediccion": (
        "¡Mira esto! Saco del bolsillo de mi chaleco dos fichas iguales y las pongo en esta balanza del taller. "
        "Si acerco una al centro, ¿hacia qué lado se inclinará la barra?"
    ),
    "experimento": (
        "Marco el centro de la barra, justo encima del apoyo. "
        "Cuelgo una ficha de cada extremo, a la misma distancia de esa marca. "
        "Se quedan a la misma altura. "
        "Mantengo quieta la ficha de la izquierda y deslizo la otra hasta la mitad de su recorrido hacia el centro. "
        "Retiro la mano."
    ),
    "resultado": (
        "¡Baja el extremo izquierdo! "
        "Mira la marca del centro y sigue la ficha de la derecha. "
        "Al acercarla al apoyo, su lado subió aunque las dos fichas siguen pesando lo mismo."
    ),
    "explicacion": (
        "Cada ficha intenta hacer girar la barra hacia su lado. "
        "Con la barra horizontal, cuanto más lejos del apoyo cuelga una ficha, mayor es el efecto de su peso sobre el giro. "
        "La de la izquierda quedó más lejos. "
        "Vuelvo a colocar la barra horizontal y cuelgo las dos fichas a igual distancia del apoyo. "
        "Ahora se equilibran otra vez."
    ),
    "reto": (
        "Te toca mover una ficha. "
        "Si quiero que baje el extremo derecho, ¿cuál de las dos acercarías al centro?"
    ),
}


class TestGuionDescubrimiento(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"GEMINI_API_KEY": "simulada"}))
        self.enterContext(patch.object(scholar, "ACTIVE_SCRIPT_MODELS", ["modelo"]))
        self.item = {
            "serie": "ingenieria", "pillar": "E3_INGENIERIA_MENTE",
            "title": "¿Qué inclina la balanza?", "npc_suit": "chaleco",
            "content_mode": "edutainment_3d_npc", "visual_style": "blocky_scholar_cinema",
            "source_name": "Instituto", "article_text": "Texto no auditado.",
            "evidence_passages": [
                {"provider": "Prueba", "url": "https://example.org/palanca",
                 "text": "Al acercar una carga al apoyo, disminuye el momento de su peso."},
                {"provider": "Prueba", "url": "https://example.org/balanza",
                 "text": "Con cargas iguales a la misma distancia, la balanza queda en equilibrio."},
            ],
        }

        first, second = (p["text"] for p in self.item["evidence_passages"])
        self.report = dict(primera_respuesta="¡Baja el extremo izquierdo!",
                           solucion_reto="Acercaría la ficha izquierda para reducir el efecto de su peso.",
                           resultado=first, explicacion=second, reto=first, relacion_directa=True,
                           dictamen="RESPALDADO", observaciones="")
        self.verdict = json.dumps(self.report)

    def test_structured_writer_and_reviewer_share_evidence_and_spoken_text(self):
        def response(text):
            return io.BytesIO(json.dumps({"candidates": [{"content": {"parts": [{"text": text}]}}]}).encode())

        # La representación JSON no garantiza el orden de sus claves.
        draft = json.dumps(dict(reversed(BALANZA.items())))
        with patch("urllib.request.urlopen", side_effect=[response(draft), response(self.verdict)]) as model:
            board = pipeline.generate_monetizable_storyboard(self.item)
        writer, reviewer = [json.loads(call.args[0].data) for call in model.call_args_list]
        self.assertEqual(writer["generationConfig"]["responseSchema"], serie.DISCOVERY_SCHEMA)
        self.assertEqual(reviewer["generationConfig"]["responseSchema"], serie.AUDIT_SCHEMA)
        self.assertEqual(self.item["discovery_evidence"], {k:self.report[k] for k in serie.EVIDENCE_STAGES})
        for body in [writer, reviewer]:
            prompt = body["contents"][0]["parts"][0]["text"]
            self.assertNotIn("Texto no auditado", prompt)
            self.assertIn("niño de siete años", prompt)
            for passage in self.item["evidence_passages"]:
                self.assertIn(passage["text"], prompt)
                self.assertIn(passage["url"], prompt)
        script = " ".join(BALANZA.values())
        self.assertIn(script, reviewer["contents"][0]["parts"][0]["text"])
        self.assertEqual(self.item["discovery"], BALANZA)
        self.assertEqual(tuple(self.item["discovery"]), serie.DISCOVERY_STAGES)
        self.assertEqual(board["script"], "Ciao, amici! Soy Karlo. " + script)
        self.assertIn("acento italiano", writer["contents"][0]["parts"][0]["text"])
        self.assertTrue(board["beats"][0]["text"].startswith("Ciao, amici! Soy Karlo. ¡Mira esto! Saco"))
        self.assertEqual(board["shots"][0]["action"], board["beats"][0]["text"])
        self.assertEqual(board["beats"][1]["word_start_idx"], len(board["beats"][0]["text"].split()))
        self.assertEqual(" ".join(b["text"] for b in board["beats"]), board["script"])
        self.assertEqual(board["discovery"], BALANZA)
        for stage, text in BALANZA.items():
            spoken = " ".join(b["text"] for b in board["beats"] if b["discovery_stage"] == stage)
            self.assertEqual(spoken.removeprefix("Ciao, amici! Soy Karlo. "), text)
        self.assertEqual([b["text"] for b in board["beats"] if b["music_drop"]], ["¡Baja el extremo izquierdo!"])

    def test_invalid_steps_or_performance_notes_cannot_reach_voice(self):
        for changes in (
            {"prediccion": "¡Mira esto! ¿Cuál de los dos lados de la balanza se inclinará primero?"},
            {"prediccion": "¡Mira esto! Mira cómo se inclina la balanza."},
            {"prediccion": BALANZA["prediccion"].replace("¡Mira esto!", "¡Mira esto! ¿Listo?")},
            {"experimento": "Retiro la mano."},
            {"experimento": BALANZA["experimento"] + " " + BALANZA["resultado"]},
            {"resultado": None},
            {"resultado": "¡Bam! " + BALANZA["resultado"]},
            {"resultado": "¿Qué pasó? " + BALANZA["resultado"]},
            {"resultado": "Karlo: " + BALANZA["resultado"]},
            {"resultado": "(pausa breve) " + BALANZA["resultado"]},
            {"explicacion": "Explicación: " + BALANZA["explicacion"]},
            {"reto": "¿Probamos? [Pausa]"},
            {"reto": BALANZA["reto"].split("¿")[0] + "¿ ?"},
            {"resultado": BALANZA["experimento"]},
            {"experimento": "Soy Karlo. " + BALANZA["experimento"]},
            {"experimento": "Ciao, amici! " + BALANZA["experimento"]},
            {"sorpresa": "¡Sorpresa!"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                serie.read_discovery(json.dumps({**BALANZA, **changes}))

    def test_rejects_duplicate_stage_in_provider_json(self):
        draft = '{"resultado": "Las dos fichas caen.", ' + json.dumps(BALANZA)[1:]
        with self.assertRaisesRegex(ValueError, "repetido"):
            serie.read_discovery(draft)

    def test_engineering_instructions_stay_with_their_own_subject(self):
        for title, query, propulsion in (("Turbina Pelton", "Pelton wheel", False),
                                         ("¿Cómo avanza en el vacío?", "Rocket propulsion", True),
                                         ("Dos cohetes", "momentum", True)):
            directions = serie.episode_directions("ingenieria", title, query, "chaleco", "Usa el taller.")
            self.assertEqual("empujar aire externo" in directions, propulsion)
            self.assertIn("Usa el taller.", directions)
            self.assertNotIn("Soy Karlo", directions)

    def test_uphill_roller_outfit_is_worn_by_karlo(self):
        title, query, outfit = next(row for row in serie.CATALOGO["paradoja"] if row[1] == "Uphill roller")
        self.assertEqual(outfit, "overol de taller")
        directions = serie.episode_directions("paradoja", title, query, outfit, "")
        self.assertIn("Karlo lleva overol de taller", directions)
        self.assertIn("La prenda es solo vestuario", directions)
        self.assertIn("No actúa ni observa", directions)

    def test_recorded_greeting_is_removed_from_the_opening_before_audit(self):
        for start in ("Soy Karlo. ¡Mira esto! Saco", "¡Mira esto! Soy Karlo. Saco", "¡Mira esto! Soy Karlo, saco",
                      "Ciao, amici! Soy Karlo. ¡Mira esto! Saco", "¡Ciao amici! ¡Mira esto! Saco"):
            draft = dict(BALANZA, prediccion=BALANZA["prediccion"].replace("¡Mira esto! Saco",start))
            with self.subTest(start=start), patch.object(scholar, "_request_script_text",
                    side_effect=[json.dumps(draft), self.verdict]) as provider:
                board = pipeline.generate_monetizable_storyboard(self.item)
                self.assertEqual(board["discovery"],BALANZA)
                self.assertEqual(board["script"],"Ciao, amici! Soy Karlo. " + " ".join(BALANZA.values()))
                self.assertEqual(pipeline.introduce_presenter(board["script"], series=True), board["script"])
                audited = provider.call_args.args[1].split("GUION:\n")[-1]
                self.assertEqual(audited,board["script"].removeprefix("Ciao, amici! Soy Karlo. "))
        with self.assertRaisesRegex(ValueError,"prediccion"):
            serie.read_discovery(json.dumps(dict(BALANZA,prediccion="Soy Karlo. Soy Karlo. "+BALANZA["prediccion"])))

    def test_first_result_must_begin_before_midpoint_including_the_spoken_greeting(self):
        parts = dict(BALANZA)
        parts["experimento"] += (
            " Antes de soltarla verifico que la ficha izquierda sigue en el mismo extremo "
            "y que el apoyo se mantiene justo en el centro."
        )
        # Con «Ciao, amici! Soy Karlo» hay 110 palabras antes del resultado en un guion de 220.
        with self.assertRaisesRegex(ValueError, "primera mitad"):
            serie.read_discovery(json.dumps(parts))
        parts["experimento"] = parts["experimento"].replace("justo en el centro.", "en el centro.")
        self.assertEqual(serie.read_discovery(json.dumps(parts)), parts)

    def test_repair_rechecks_structure_and_facts_before_attaching_corrected_plan(self):
        wrong = dict(BALANZA, resultado="¡El peso de la ficha cambió! " + BALANZA["resultado"])
        self.item.update(serie="paradoja", editorial_notes="Conservar el taller de Karlo.")
        with patch.object(scholar, "_request_script_text", side_effect=[
            "guion sin estructura", json.dumps(wrong), "REVISAR: El peso no cambió.",
            json.dumps(BALANZA), self.verdict,
        ]) as model:
            script = scholar.generate_feynman_sikelpa_script(self.item)
        self.assertEqual(script, " ".join(BALANZA.values()))
        self.assertEqual(self.item["discovery"], BALANZA)
        self.assertIn("JSON válido", model.call_args_list[1].args[1])
        self.assertIn("una sola paradoja", model.call_args_list[2].args[1])
        self.assertIn("El peso no cambió", model.call_args_list[3].args[1])
        self.assertIn("Conservar el taller de Karlo.", model.call_args_list[3].args[1])
        self.assertIn(script, model.call_args_list[4].args[1])
        for call in model.call_args_list:
            self.assertIn(self.item["title"], call.args[1])
            self.assertIn("Conservar el taller de Karlo.", call.args[1])

    def test_short_draft_accumulates_only_new_sentences_before_audit(self):
        short = dict(BALANZA, explicacion="Cada ficha intenta hacer girar la barra hacia su lado. "
                     "La izquierda está más lejos del apoyo que la derecha.")
        self.assertEqual(len(" ".join(short.values()).split()), 153)
        first = "Mide la distancia de cada ficha al apoyo."
        second = ("Con la barra horizontal, cuanto más lejos del apoyo cuelga una ficha, "
                  "mayor es el efecto de su peso sobre el giro.")
        expected = dict(short, explicacion=" ".join([short["explicacion"], first, second]))
        self.item["editorial_notes"] = "Usa el taller."
        with patch.object(scholar, "_request_script_text", side_effect=[
                json.dumps(short), json.dumps({"ampliacion": first}), json.dumps({"ampliacion": second}),
                self.verdict]) as model:
            script = scholar.generate_feynman_sikelpa_script(self.item)
        self.assertEqual(self.item["discovery"], expected)
        self.assertEqual(script, " ".join(expected.values()))
        for call in model.call_args_list[1:3]:
            self.assertEqual(call.kwargs["response_schema"]["required"], ["ampliacion"])
            self.assertIn("Usa el taller.", call.args[1])
            self.assertIn("niño de siete años", call.args[1])
            self.assertIn(self.item["evidence_passages"][0]["text"], call.args[1])
        self.assertIn(first, model.call_args_list[2].args[1])
        self.assertEqual(model.call_args.args[1].split("GUION:\n")[-1], script)

    def test_shorter_child_script_is_audited_at_165_words_without_padding(self):
        brief = dict(BALANZA, experimento=BALANZA["experimento"].replace("Se quedan a la misma altura. ", ""),
                     explicacion=(
            "Al principio, quedaron a igual altura. "
            "Cada ficha intenta hacer girar la barra hacia su lado. "
            "La izquierda está más lejos del apoyo que la derecha. "
            "Esa distancia hace que le sea más fácil hacer girar la barra."))
        script = " ".join(brief.values())
        self.assertEqual(len(script.split()), 165)
        with self.assertRaises(serie.DiscoveryTooShort):
            serie.read_discovery(json.dumps(brief).replace("Esa distancia", "Eso"))
        with patch.object(scholar, "_request_script_text", side_effect=[json.dumps(brief), self.verdict]) as model:
            self.assertEqual(scholar.generate_feynman_sikelpa_script(self.item), script)
        self.assertEqual(model.call_count, 2)
        self.assertIn("170 a 180 palabras", model.call_args_list[0].args[1])
        self.assertEqual(model.call_args.kwargs["response_schema"], serie.AUDIT_SCHEMA)

    def test_repeating_a_sentence_cannot_pad_a_short_explanation(self):
        short = dict(BALANZA, explicacion="Cada ficha intenta hacer girar la barra hacia su lado.")
        filler = short["explicacion"].upper().replace(".", "!")
        added = ("La distancia al apoyo cambia cuánto ayuda el peso a girar la barra. "
                 "A igual peso, la ficha que está más lejos del apoyo tiene ventaja para inclinar la barra.")
        with self.assertRaisesRegex(ValueError, "Frase repetida"):
            serie.read_discovery(json.dumps(dict(BALANZA, explicacion=BALANZA["explicacion"] + " " + filler)))
        with patch.object(scholar, "_request_script_text", side_effect=[
                json.dumps(short), json.dumps({"ampliacion": filler}), json.dumps({"ampliacion": added}),
                self.verdict]) as model:
            scholar.generate_feynman_sikelpa_script(self.item)
        self.assertIn("Frase repetida", model.call_args_list[2].args[1])
        self.assertEqual(self.item["discovery"], dict(short, explicacion=short["explicacion"] + " " + added))

    def test_a_colour_choice_is_not_an_explanation_even_with_a_positive_verdict(self):
        pack = scholar.build_verified_reference_pack(self.item)
        parts = dict(BALANZA, reto="¿Seguirías las marcas amarillas o el punto rojo?")
        report = dict(self.report, solucion_reto="El punto rojo.")
        with self.assertRaisesRegex(ValueError, "causa"):
            serie.review_evidence(json.dumps(report), pack, parts)

    def test_expansion_cannot_replace_result_or_skip_validation(self):
        short = dict(BALANZA, explicacion="Compara las dos distancias.")
        with patch.object(scholar, "_request_script_text", side_effect=[
                json.dumps(short), json.dumps({"ampliacion": "Otra frase.", "resultado": "Cambia todo."}),
                json.dumps({"ampliacion": "[Pausa] " + BALANZA["explicacion"]})]):
            with self.assertRaisesRegex(scholar.ScriptReviewError, "rótulos"):
                scholar.generate_feynman_sikelpa_script(self.item)
        self.assertNotIn("discovery", self.item)

    def test_verdict_requires_real_passages_and_no_reservations(self):
        pack = scholar.build_verified_reference_pack(self.item)
        for invalid in ({"resultado":"Reducir el diámetro disminuye la velocidad del giro."},
                        {"explicacion":""}, {"reto":"[Prueba · https://example.org/palanca]"},
                        {"relacion_directa":False}, {"observaciones":"Falta evidencia de la causa."},
                        {"solucion_reto":""}, {"solucion_reto":BALANZA["reto"]},
                        {"dictamen":"RESPALDADO parcialmente"}, {"nota":"Pendiente"}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                serie.review_evidence(json.dumps({**self.report,**invalid}),pack,BALANZA)
        with self.assertRaisesRegex(ValueError,"sin citas"):
            serie.review_evidence("RESPALDADO",pack,BALANZA)

    def test_literal_but_truncated_quotes_cannot_support_any_stage(self):
        pack = scholar.build_verified_reference_pack(self.item)
        truncated = (
            "We propose an analytic solution to the problem of the mechanical paradox consisting of a",
            "when the load moves closer to the pivot.",
            "… the lever rotates about the pivot.",
            "The distance … decreases the turning effect.",
            "The distance to the pivot decreases…",
            "The distance ... decreases the turning effect.",
            "The distance to the pivot decreases...",
            "The distance to the pivot decreases . . .",
        )
        for text in truncated:
            source = pack + "\n\n[Estudio]\n" + text
            for stage in serie.EVIDENCE_STAGES:
                with self.subTest(text=text, stage=stage), self.assertRaisesRegex(ValueError, stage):
                    serie.review_evidence(json.dumps({**self.report, stage: text}), source, BALANZA)

    def test_quote_boundaries_follow_sentences_in_the_source(self):
        quote = "A load at 1.5 m exerts more torque than the same load at 1 m. The lever turns."
        source = "We tested two positions. " + quote + " Each trial began at rest."
        report = dict(self.report, resultado=quote, explicacion=quote, reto=quote)
        self.assertEqual(serie.review_evidence(json.dumps(report), source, BALANZA)["resultado"], quote)
        for passage, fragment in (
            ("The caption reads " + quote, quote),
            ("The lever was measured at 1.5 m.", "The lever was measured at 1."),
            (quote, "A load at 1.5 m exerts more torque"),
            ("The lever turns... " + quote, quote),
        ):
            with self.subTest(fragment=fragment), self.assertRaisesRegex(ValueError, "resultado"):
                serie.review_evidence(json.dumps(dict(report, resultado=fragment)), passage, BALANZA)

    def test_reveal_must_match_the_first_visible_result_even_if_the_auditor_approves(self):
        early = "La barra ya cae a la izquierda."
        draft = dict(BALANZA, experimento=BALANZA["experimento"] + " " + early)
        verdict = json.dumps(dict(self.report, primera_respuesta=early))
        with patch.object(scholar, "_request_script_text", side_effect=[
            json.dumps(draft), verdict, json.dumps(BALANZA), self.verdict
        ]) as model:
            board = pipeline.generate_monetizable_storyboard(self.item)
        self.assertIn("Reserva la respuesta", model.call_args_list[2].args[1])
        self.assertNotIn(early, board["script"])
        self.assertEqual(board["discovery"], BALANZA)
        pack = scholar.build_verified_reference_pack(self.item)
        for answer in (None, "", "¡Baja", "Mira la marca del centro y sigue la ficha de la derecha."):
            with self.subTest(answer=answer), self.assertRaisesRegex(ValueError, "Reserva la respuesta"):
                serie.review_evidence(json.dumps(dict(self.report, primera_respuesta=answer)), pack, BALANZA)

    def test_rotation_alone_cannot_certify_constant_speed_or_pressure(self):
        motion = "The jet rotates the wheel."
        fixed = "The wheel was tested at constant rotational speed."
        pack = motion + " " + fixed
        answer = "La rueda gira con velocidad constante y uniforme."
        parts = dict(BALANZA, resultado=answer)
        report = dict(self.report, primera_respuesta=answer, resultado=motion, explicacion=motion, reto=motion)
        with self.assertRaisesRegex(ValueError, "velocidad constante"):
            serie.review_evidence(json.dumps(report), pack, parts)
        report["resultado"] = fixed
        self.assertEqual(serie.review_evidence(json.dumps(report), pack, parts)["resultado"], fixed)
        for quantity, phrase in (("presión", "El giro depende de que la presión del agua se mantenga constante."),
                                 ("giro", "El eje transmite el giro constante al generador."),
                                 ("rotación", "La rueda mantiene una rotación uniforme.")):
            parts["explicacion"] = phrase
            with self.subTest(quantity=quantity), self.assertRaisesRegex(ValueError, quantity + " constante"):
                serie.review_evidence(json.dumps(report), pack, parts)

    def test_series_cannot_reuse_stale_approval_or_bypass_failed_audit(self):
        self.item.update(discovery=BALANZA, discovery_evidence={"resultado":"antiguo"},
                         reviewed_script="Versión antigua.", reviewed_sources=["ficha"])
        with (patch.object(pipeline, "select_verified_curiosity", return_value=self.item),
              patch.object(scholar, "_request_script_text", side_effect=[
                  json.dumps(BALANZA), "RESPALDADO parcialmente",
                  json.dumps(BALANZA), "REVISAR: conservar la condición de equilibrio",
                  json.dumps(BALANZA), "RESPALDADO\nREVISAR: falta fuente",
              ]),
              patch.object(pipeline, "synthesize_voiceover") as voice):
            with self.assertRaisesRegex(scholar.ScriptReviewError, "falta fuente"):
                pipeline.run_pipeline("E3", custom_topic=self.item["title"])
            voice.assert_not_called()
        self.assertNotIn("discovery", self.item)
        self.assertNotIn("discovery_evidence", self.item)

    def test_research_filters_snippets_and_keeps_full_text_separate_from_demos(self):
        dossier = scholar.fetch_scholar_dossier("Doble cono", "paradoja_uphill_roller", fetch_remote=False)
        dossier["papers"] = [{"title":"Recorte", "url":"https://example.org/item", "provider":"Índice",
                              "abstract":"The double cone moves along the track as soon as … the inclined ramp."}]
        with (patch.object(scholar, "fetch_scholar_dossier", return_value=dossier),
              patch("edutainment_researcher.fetch_wikipedia_verified_extract", return_value={"ok": False}),
              patch("editorial_director._call_gemini_json", return_value={"evidence":[
                  {"passage":0}, {"passage":1}, {"passage":2}]})):
            item = serie.research("paradoja", None, 4, {"used_titles":[], "used_ids":[]}, True, "")
        pack = scholar.build_verified_reference_pack(item)
        card = serie.research_card(item)
        self.assertEqual(len(dossier["papers"]), 2)
        self.assertNotIn("Recorte", card)
        for source in dossier["full_text"] + dossier["demonstrations"]:
            quote = source.get("passage") or source["text"]
            self.assertTrue(serie._complete_quote(quote, [quote]))
            self.assertIn(quote, pack)
            self.assertIn(source["url"], card)

    def test_research_card_keeps_sources_separate_from_the_demonstration(self):
        papers = [{"provider": p["provider"], "url": p["url"], "abstract": p["text"],
                   "journal": "Revista de prueba", "title": "Estudio " + str(i)}
                  for i, p in enumerate(self.item["evidence_passages"])]
        omitted = "La mesa del laboratorio se construyó en otro lugar."
        second_quote = "La distancia se mide desde el apoyo de la barra."
        papers[0]["abstract"] += f" {omitted} {second_quote}"
        dossier = {"queries": ["lever"], "google_scholar_status": "simulado", "papers": papers}
        with (patch.object(serie, "choose_topic", return_value=(self.item["title"], "lever", "chaleco")),
              patch.object(scholar, "fetch_scholar_dossier", return_value=dossier),
              patch("edutainment_researcher.fetch_wikipedia_verified_extract", return_value={"ok": False}),
              patch("editorial_director._call_gemini_json", side_effect=[
                  {"evidence": [{"passage": 0}, {"passage": 2}]},
                  {"evidence": [{"passage": i} for i in (2, 3, 0, 2)]},
              ]),
              patch.object(scholar, "_request_script_text", side_effect=[json.dumps(BALANZA), self.verdict])):
            with self.assertRaisesRegex(scholar.ScriptReviewError, "dos trabajos"):
                serie.research("ingenieria", None, 0, {}, True, "")
            item = serie.research("ingenieria", None, 0, {}, True, "")
            board = pipeline.generate_monetizable_storyboard(item)
        self.assertEqual(board["discovery"], BALANZA)
        citations, script = serie.research_card(item).split("## Experimento del guion revisado")
        self.assertEqual(len(item["evidence_passages"]), 2)
        pack = scholar.build_verified_reference_pack(item)
        for text in (pack, citations):
            for passage in self.item["evidence_passages"]:
                self.assertIn(passage["text"], text)
                self.assertIn(passage["url"], text)
            self.assertEqual(text.count(second_quote), 1)
            self.assertNotIn(omitted, text)
        self.assertIn(BALANZA["reto"], script)
        self.assertIn("> " + self.report["reto"], script)
        self.assertNotIn(BALANZA["reto"], pack)
