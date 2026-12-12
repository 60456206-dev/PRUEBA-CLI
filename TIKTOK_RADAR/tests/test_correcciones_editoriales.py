"""Casos de la auditoría editorial con fuentes, redactores y transporte simulados."""
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import edutainment_researcher as education
import news_radar as radar
import pipeline_autonomo as pipeline
import scholar_researcher as scholar
import serie_educativa


class Page(io.BytesIO):
    def __init__(self, url, *paragraphs, html=None):
        if html is None:
            html = "<article>" + "".join(f"<p>{p}</p>" for p in paragraphs) + "</article>"
        super().__init__(html.encode())
        self.url = url
        self.headers = {"Content-Type": "text/html; charset=utf-8"}

    def geturl(self):
        return self.url


class TestEditorial(unittest.TestCase):
    def test_manual_requires_a_retrieved_passage_and_keeps_its_source(self):
        question = "Cromatóforos del pulpo"
        extract = "Los cromatóforos son órganos pigmentarios presentes en la piel del pulpo."
        url = "https://es.wikipedia.org/wiki/Cromat%C3%B3foro"
        with (patch.object(education, "search_wikipedia_for_query", return_value=None),
              patch.object(education, "fetch_wikipedia_verified_extract", return_value={"ok": False}) as wiki,
              patch.object(education, "fetch_scholar_dossier", return_value={"papers_count": 0}),
              patch.object(pipeline, "generate_monetizable_storyboard") as script,
              patch.object(pipeline, "synthesize_voiceover") as voice):
            with self.assertRaisesRegex(scholar.ScriptReviewError, "Sin evidencia"):
                pipeline.run_pipeline("E1", custom_topic=question)
            script.assert_not_called()
            voice.assert_not_called()
            wiki.return_value = {"ok": True, "extract": extract, "url": url}
            item = education.select_verified_curiosity("E1", custom_topic=question, editorial_notes="Usar un espejo")
            self.assertEqual(item["evidence_passages"], [{"text": extract, "url": url, "provider": "Wikipedia es"}])
            pack = scholar.build_verified_reference_pack(item)
            self.assertIn(extract, pack)
            self.assertIn(url, pack)
            self.assertNotIn("Usar un espejo", pack)
            wiki.return_value = {"ok": True, "extract": "La luz de la Luna ilumina el lago.", "url": url}
            with self.assertRaisesRegex(scholar.ScriptReviewError, "Sin evidencia"):
                education.select_verified_curiosity("E1", custom_topic=question)
        self.assertFalse(scholar.build_verified_reference_pack({"summary": question}))

    def test_reviewed_catalog_script_and_explicit_sources_are_reusable(self):
        seed = next(s for s in education.CURATED_VERIFIED_TOPICS if s.get("reviewed_script"))
        item = education.select_verified_curiosity("E1", custom_topic=seed["title"], fetch_remote=False)
        self.assertEqual(item["reviewed_sources"], seed["reviewed_sources"])
        with patch.object(scholar, "_request_script_text") as model:
            self.assertEqual(scholar.generate_feynman_sikelpa_script(item), seed["reviewed_script"])
            model.assert_not_called()

    def test_qualified_educational_audits_exhaust_repairs_before_voice(self):
        script = " ".join(["La evidencia se puede contrastar con el estudio."] * 27)
        item = {"title": "El ejemplo", "source_name": "Instituto", "pillar": "E1_CIENCIA_CUERPO",
                "content_mode": "edutainment_3d_npc", "evidence_passages": [
                    {"provider":"Instituto", "url":"https://example.org/estudio", "text":"Pasaje recuperado."}]}
        with (patch.object(pipeline, "select_verified_curiosity", return_value=item),
              patch.dict(os.environ, {"GEMINI_API_KEY":"prueba"}),
              patch.object(scholar, "ACTIVE_SCRIPT_MODELS", ["simulado"]),
              patch.object(scholar, "_request_script_text", side_effect=[
                  script, "RESPALDADO parcialmente", script, "REVISAR: falta fuente", script,
                  "RESPALDADO\nREVISAR: la cifra es incorrecta"]) as model,
              patch.object(pipeline, "synthesize_voiceover") as voice):
            with self.assertRaisesRegex(scholar.ScriptReviewError, "cifra es incorrecta"):
                pipeline.run_pipeline("E1", custom_topic="El ejemplo")
            self.assertEqual(model.call_count, 6)
            voice.assert_not_called()

    def test_audit_requires_unqualified_approval_of_entire_response(self):
        for verdict in ("", "RESPALDADO parcialmente", "RESPALDADO\nREVISAR: falta la cifra",
                        "REVISAR: atribución incorrecta"):
            with self.subTest(verdict=verdict):
                ok, reason = scholar._parse_audit_verdict(verdict)
                self.assertFalse(ok)
                self.assertTrue(reason)
        self.assertTrue(scholar._parse_audit_verdict(" **Respaldado** ")[0])

    title = "Aurora estudia el brillo del cometa"
    article = ("El observatorio Aurora estudia el brillo del cometa con imágenes de varias noches. "
               "El equipo explicó que todavía se desconoce la causa del cambio de brillo.")
    paywall = ("Suscríbete para tener acceso ilimitado a todas nuestras investigaciones y disfruta "
               "cada día de nuevos artículos especiales disponibles exclusivamente en esta página.")
    url = "https://agencia.test/cometa"

    def test_article_text_requires_relevant_editorial_content(self):
        unrelated = ("El festival de música reunirá a intérpretes de distintos países en la plaza de la ciudad. "
                     "Las entradas están disponibles desde hoy.")
        for paragraphs, expected in (([self.paywall], False), ([self.article, self.paywall], True), ([unrelated], False)):
            with self.subTest(paragraphs=paragraphs), patch("urllib.request.urlopen", return_value=Page(self.url, *paragraphs)):
                ctx = radar.fetch_full_article_context(self.url, fallback_summary=self.title, title=self.title)
                self.assertEqual(ctx["fetched_ok"], expected)
                self.assertTrue(ctx["downloaded"])
                self.assertEqual(bool(ctx["rejection_reason"]), not expected)
                if expected:
                    self.assertIn(ctx["receipt_quote"], self.article)
                    self.assertNotIn(self.paywall, ctx["article_text"])

    def test_paywall_does_not_promote_an_adjacent_story_to_article_body(self):
        teaser = ("En otra noticia, el observatorio Aurora ofrecerá un curso sobre el brillo "
                  "del cometa y la fotografía nocturna durante el próximo mes.")
        paywall = f"<p>{self.paywall}</p>"
        card = f"<article><p>{teaser}</p></article>"
        blocked = {
            "article y párrafo vecino": f"<main><article>{paywall}</article><div><p>{teaser}</p></div></main>",
            "main y párrafo vecino": f"<main>{paywall}</main><div><p>{teaser}</p></div>",
            "artículos hermanos": f"<main><article>{paywall}</article>{card}</main>",
            "artículos hermanos sin main": f"<article>{paywall}</article>{card}",
            "artículo anidado": f"<main><article>{paywall}{card}</article></main>",
        }
        for layout, html in blocked.items():
            with self.subTest(layout=layout):
                with patch("urllib.request.urlopen", return_value=Page(self.url, html=html)):
                    ctx = radar.fetch_full_article_context(self.url, title=self.title)
                self.assertFalse(ctx["fetched_ok"])
                self.assertNotIn(teaser, ctx["article_text"])
        story = f"<p>{self.article}</p>"
        for html in (f"<main>{story}</main>", f"<div>{story}</div>",
                     f"{card}<main><article>{story}{card}</article>{card}</main>"):
            with self.subTest(html=html):
                self.assertEqual(radar.extract_article_text_from_html(html), self.article)

    def test_article_with_only_the_rss_teaser_has_no_independent_body(self):
        with patch("urllib.request.urlopen", return_value=Page(self.url, self.article, self.paywall)):
            ctx = radar.fetch_full_article_context(self.url, fallback_summary=self.article, title=self.title)
        self.assertTrue(ctx["downloaded"])
        self.assertFalse(ctx["fetched_ok"])
        self.assertIn("RSS", ctx["rejection_reason"])

    def test_auto_reaches_second_page_and_only_audited_rss_copy_reaches_voice(self):
        inaccessible = "https://agencia.test/observatorio"
        feeds = [dict(id="a"), dict(id="b")]
        def feed_rows(feed):
            items = [("Se inaugura un nuevo observatorio", inaccessible, 10)] if feed["id"] == "a" else [
                (self.title, self.url, 9)]
            return [dict(title=t, link=u, score=s, timestamp=0, genre="G4_ESPACIO_CIENCIA",
                         source_id=feed["id"], source_name="Aurora", summary="") for t, u, s in items]

        wrong_language = ("The school announced that its new music program would begin next year. " * 18).strip()
        unsupported = ("Aurora afirma que el brillo del cometa aumentó por una colisión. " * 20).strip()
        fixed = ("Según Aurora el brillo del cometa ha cambiado y su causa se investiga. " * 17).strip()
        def response(request, **kwargs):
            if request.full_url == self.url:
                return Page(self.url, self.article, self.paywall)
            self.assertEqual(request.full_url, inaccessible)
            return Page(inaccessible, self.paywall)
        def storyboard(news):
            return {"script": pipeline.generate_dynamic_news_script(news, "G4"), "genre_canonical": "G4"}
        with (tempfile.TemporaryDirectory() as temp, patch.object(pipeline, "ENTREGAS_DIR", Path(temp)),
              patch.object(radar, "FEEDS", feeds), patch.object(radar, "fetch_feed", side_effect=feed_rows) as rss,
              patch.object(radar, "rerank_by_human_impact_gemini", side_effect=lambda rows, genre_key: rows),
              patch("urllib.request.urlopen", side_effect=response) as pages,
              patch.dict(os.environ, {"GEMINI_API_KEY": "test"}),
              patch.object(pipeline, "_request_script_text", side_effect=[wrong_language,
                  "REVISAR: idioma y tema ajenos", unsupported, "REVISAR: causa sin fuente", fixed,
                  "RESPALDADO"]) as model, patch.object(pipeline, "generate_monetizable_storyboard", side_effect=storyboard),
              patch.object(pipeline, "synthesize_voiceover", side_effect=RuntimeError("entrada TTS interceptada")) as voice):
            with self.assertRaisesRegex(RuntimeError, "entrada TTS interceptada"):
                pipeline.run_pipeline("AUTO", content_mode="news_25d")
            self.assertEqual([c.args[0] for c in rss.call_args_list], feeds)
            self.assertEqual(pages.call_count, 2)
            self.assertEqual(model.call_count, 6)
            self.assertIn("causa sin fuente", model.call_args_list[4].args[1])
            self.assertIn(self.article, model.call_args.args[1])
            self.assertNotIn(self.paywall, model.call_args.args[1])
            self.assertEqual(voice.call_args.args[0], fixed)

    def test_rss_audit_exhausts_repairs_and_retains_last_observation(self):
        article = {"article_text":self.article, "receipt_quote":self.article, "fetched_ok":True,
                   "source_name":"Aurora", "title":self.title, "link":self.url}
        wrong = ("La causa del cambio fue una colisión que dejó marcas en el cometa. " * 17).strip()
        with (patch.dict(os.environ, {"GEMINI_API_KEY": "test"}),
              patch.object(pipeline, "_request_script_text",
                           side_effect=[wrong, "REVISAR: colisión sin fuente"] * 3) as model):
            with self.assertRaisesRegex(scholar.ScriptReviewError, "colisión sin fuente"):
                pipeline.generate_dynamic_news_script(article, "G4")
            self.assertEqual(model.call_count, 6)

    def test_slot_rank_uses_distinct_verified_stories_and_refreshes_snapshot(self):
        second_url = "https://agencia.test/sonda"
        article = "La misión interplanetaria ha completado el primer ensayo y la sonda ya puede volar."
        rows = [dict(title=title, score=10-i, source_id="feed", link=url, genre="G4_ESPACIO_CIENCIA",
                     source_name="Agencia", summary="") for i, (title, url) in enumerate([
            (self.title, self.url), ("Una alerta distinta", self.url),
            (self.title, self.url+"-copia"), ("La sonda interplanetaria inicia su misión", second_url)])]
        with (patch.object(radar, "scan_all_sources", return_value=rows) as scan,
              patch.dict(os.environ, {"GEMINI_API_KEY": ""}),
              patch.object(pipeline, "enrich_news_item", side_effect=lambda c, **kw: dict(
                  c, fetched_ok=True, article_text=article, receipt_quote=article)) as read,
              patch.object(pipeline, "generate_monetizable_storyboard", side_effect=RuntimeError("seleccionado")) as chosen):
            for slot in ("AUTO", "SLOT_2"):
                with self.assertRaisesRegex(RuntimeError, "seleccionado"):
                    pipeline.run_pipeline(slot, content_mode="news_25d", rank_index=1)
                self.assertEqual(chosen.call_args.args[0]["link"], second_url)
            self.assertEqual(read.call_count, 4)
            self.assertEqual(scan.call_count, 2)

    def test_series_merges_scholar_snippets_with_openalex_evidence(self):
        prefix = "A detailed investigation of this paradox in different laboratory settings "
        titles = [prefix+"A", prefix+"B"]
        short = [dict(title=t, provider="Scholar", url="https://example.org/"+str(i),
                      abstract="Snippet", journal="Journal") for i, t in enumerate(titles)]
        full = [dict(p, provider="OpenAlex", doi=f"10.4321/{i}", url=f"https://doi.org/10.4321/{i}",
                     abstract=f"The example mechanism in setting {i} leads to a measurable change in the result.")
                for i, p in enumerate(short)]
        with (patch.object(scholar, "search_serpapi_google_scholar", return_value=short),
              patch.object(scholar, "search_openalex_papers", return_value=list(reversed(full))),
              patch.object(scholar, "search_europepmc_papers", return_value=[]),
              patch.object(education, "fetch_wikipedia_verified_extract", return_value={"ok": False}),
              patch("editorial_director._call_gemini_json", return_value={"evidence": [{"passage":0}, {"passage":1}]})):
            item = serie_educativa.research("paradoja", None, 0, {"used_ids": [], "used_titles": []}, True, "")
        dossier = item["scholar_dossier"]
        self.assertEqual(dossier["papers_count"], 2)
        self.assertCountEqual([p["evidence"] for p in dossier["papers"]], [p["abstract"] for p in full])
        self.assertEqual({p["provider"] for p in dossier["papers"]}, {"OpenAlex"})
        self.assertCountEqual(item["evidence_passages"],
                              [{"provider": "OpenAlex", "text": p["abstract"], "url": p["url"]} for p in full])
        pack = scholar.build_verified_reference_pack(item)
        for p in full:
            self.assertIn(f"[OpenAlex · {p['url']}]\n{p['abstract']}", pack)
        for records in (short+full, full+short):
            self.assertEqual({p["url"] for p in scholar._merge_paper_records(records, "mechanism")},
                             {p["url"] for p in full})

