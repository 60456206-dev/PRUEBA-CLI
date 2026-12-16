#!/usr/bin/env python3
"""
Tests unitarios offline para las correcciones críticas de TIKTOK_RADAR/tools/.
"""

import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS_DIR))

import whatsapp_monitor
import scholar_researcher
import news_radar
import audio_generator
import flow_generator
import remotion_renderer
import pipeline_autonomo
import ensamblador_final
import ejecutar_todo
from video_qc_inspector import VideoQCInspector
import generador_portada


class TestPompeiiRevision(unittest.TestCase):
    def test_stage_follows_phrase_when_order_changes(self):
        import editorial_director
        title = "¿Qué ocurrió en Pompeya durante la lluvia de piedra pómez?"
        for phrase, expected in [("Las piedras pasan del blanco al gris.", "grey"),
                                 ("Corrientes de gas y ceniza.", "ash"),
                                 ("En el patio abierto se acumulan las piedras.", "courtyard")]:
            props = editorial_director.infer_blocky_scholar_stage_props(phrase, 0, 12, "E2", title)
            self.assertEqual((props["worldKind"], props["pompeiiScene"]), ("pompeii", expected))

    def test_solid_scene_ignores_one_sample_and_flags_sustained_wall(self):
        wall = bytes([113, 54, 20]) * 768
        varied = (bytes([113, 54, 20]) + bytes([34, 145, 178])) * 384
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "master.mp4"
            clip.touch()
            inspector = VideoQCInspector(clip)
            with mock.patch("subprocess.run", return_value=mock.Mock(stdout=wall+varied+wall+wall+varied)):
                self.assertEqual(inspector.inspect_solid_scene(), [{"start": 1, "end": 2}])

    def test_unapproved_video_cannot_trigger_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for report in [None, "{", '{"verdict":"FAIL","errors":["occlusion"]}']:
                if report is not None:
                    (d / "QC_AUDIT_REPORT.json").write_text(report)
                with mock.patch("urllib.request.urlopen") as send:
                    self.assertFalse(whatsapp_monitor.send_whatsapp_delivery(d))
                    send.assert_not_called()


class TestScriptRetries(unittest.TestCase):
    def test_transient_timeout_retries_the_same_request(self):
        response = io.BytesIO(json.dumps({"candidates": [{"content": {"parts": [
            {"text": "interno", "thought": True}, {"text": "guion"},
        ]}}]}).encode())
        with mock.patch("urllib.request.urlopen", side_effect=[TimeoutError(), response]) as fetch, \
             mock.patch.object(time, "sleep") as sleep:
            self.assertEqual(scholar_researcher._request_script_text("test", "pregunta", "key"), "guion")
        self.assertIs(fetch.call_args_list[0].args[0], fetch.call_args_list[1].args[0])
        sleep.assert_called_once_with(2)

    def test_permanent_error_skips_retry_and_outage_stops_at_three(self):
        for code, attempts in [(404, 1), (503, 3)]:
            with self.subTest(code=code):
                error = urllib.error.HTTPError("test", code, "simulado", {}, None)
                with mock.patch("urllib.request.urlopen", side_effect=error) as fetch, \
                     mock.patch.object(time, "sleep") as sleep, self.assertRaises(urllib.error.HTTPError):
                    scholar_researcher._request_script_text("test", "pregunta", "key")
                self.assertEqual(fetch.call_count, attempts)
                self.assertEqual(sleep.call_count, attempts - 1)

    def test_failed_script_alert_respects_delivery_flag(self):
        error = scholar_researcher.ScriptReviewError("Guion pendiente de revisión.")
        for notify in [True, False]:
            argv = ["ejecutar_todo.py"] + ([] if notify else ["--no-whatsapp"])
            with mock.patch.object(sys, "argv", argv), \
                 mock.patch.object(ejecutar_todo, "_run_production_unlocked", side_effect=error), \
                 mock.patch.object(ejecutar_todo, "acquire_production_lock"), \
                 mock.patch.object(ejecutar_todo, "write_production_status") as status, \
                 mock.patch.object(whatsapp_monitor, "send_whatsapp") as send, self.assertRaises(type(error)):
                ejecutar_todo.main()
            self.assertEqual(status.call_args.args[0]["state"], "failed")
            self.assertEqual(send.call_count, int(notify))
            if notify:
                self.assertIn("Guion pendiente", send.call_args.args[0])


class TestWhatsAppMonitor(unittest.TestCase):
    def test_parse_webhook_payload_twilio_and_generic(self):
        msg, sender = whatsapp_monitor.parse_webhook_payload("Body=%21estado&From=whatsapp%3A%2B34600111222")
        self.assertEqual(msg, "!estado")
        self.assertEqual(sender, "whatsapp:+34600111222")

        msg2, sender2 = whatsapp_monitor.parse_webhook_payload("text=hola+radar&phone=34699888777")
        self.assertEqual(msg2, "hola radar")
        self.assertEqual(sender2, "34699888777")

        self.assertEqual(whatsapp_monitor.parse_webhook_payload(""), ("", ""))

    def test_scan_delivery_state_resets_on_new_folder_and_respects_notify_false(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d1 = root / "2026-11-13_0800_G1"
            (d1 / "shots").mkdir(parents=True)
            (d1 / "metadata.json").write_text(
                json.dumps({"storyboard": [{"id": f"SH{i:02d}"} for i in range(1, 10)]}),
                encoding="utf-8",
            )
            sh1 = d1 / "shots" / "SH01.mp4"
            import subprocess
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                            "color=s=64x96:r=24:d=2", str(sh1)], check=True)

            d2 = root / "2026-11-13_1300_G3"
            (d2 / "shots").mkdir(parents=True)
            (d2 / "WHATSAPP_AVISOS").touch()
            sh2 = d2 / "shots" / "SH01.mp4"
            sh2.write_bytes(sh1.read_bytes())

            state = {"active_dir": None, "reported_shots": set(), "reported_final": False}
            with mock.patch.object(whatsapp_monitor, "send_whatsapp") as m_send, \
                 mock.patch.object(whatsapp_monitor, "send_whatsapp_delivery") as m_deliv:
                # Initial scan with notify=False seeds without spamming
                whatsapp_monitor.scan_delivery_state(d1, state, notify=False)
                self.assertEqual(state["active_dir"], d1.name)
                self.assertIn("SH01", state["reported_shots"])
                m_send.assert_not_called()
                m_deliv.assert_not_called()

                # Switching to d2 resets reported_shots and notifies for new SH01
                whatsapp_monitor.scan_delivery_state(d2, state, notify=True)
                self.assertEqual(state["active_dir"], d2.name)
                self.assertEqual(state["reported_shots"], {"SH01"})
                m_send.assert_called_once()
                self.assertIn("1/13 planos", m_send.call_args[0][0])

    def test_get_planned_shots_count_supports_shots_and_storyboard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d_shots = root / "shots_meta"
            d_shots.mkdir()
            (d_shots / "metadata.json").write_text(
                json.dumps({"shots": [{"id": f"SH{i:02d}"} for i in range(1, 10)]}),
                encoding="utf-8",
            )
            self.assertEqual(whatsapp_monitor._get_planned_shots_count(d_shots), 9)

            d_legacy = root / "storyboard_meta"
            d_legacy.mkdir()
            (d_legacy / "metadata.json").write_text(
                json.dumps({"storyboard": [{"id": f"SH{i:02d}"} for i in range(1, 12)]}),
                encoding="utf-8",
            )
            self.assertEqual(whatsapp_monitor._get_planned_shots_count(d_legacy), 11)


class TestNewsRadar(unittest.TestCase):
    def test_clean_rss_text_strips_tags_and_entities(self):
        raw = "<p>Breaking &amp; Critical &#8217;Mayday&#x2019; alert &mdash; Live</p>"
        cleaned = news_radar.clean_rss_text(raw)
        self.assertNotIn("<", cleaned)
        self.assertIn("& Critical", cleaned)
        self.assertIn("’Mayday’", cleaned)

    def test_kw_match_prevents_substring_false_positives(self):
        self.assertFalse(news_radar.kw_match("cure", "secure cloud architecture updated"))
        self.assertFalse(news_radar.kw_match("stall", "install latest driver update"))
        self.assertFalse(news_radar.kw_match("grant", "immigrant workforce policy"))
        self.assertTrue(news_radar.kw_match("mayday", "Pilot declares Mayday after engine fire"))
        self.assertTrue(news_radar.kw_match("cure", "Scientists discover a cure for rare disease"))

    def test_g1_incident_scores_far_above_commercial_regulation(self):
        now = time.time()
        incident = {
            "title": "Boeing 737 declares Mayday and performs emergency landing after severe engine fire",
            "summary": "200 passengers evacuated safely after cabin smoke and hydraulic failure triggered an emergency.",
            "timestamp": now - 3600,
            "source_weight": 1.6,
            "is_aviation": True,
            "genre": "G1_AVIACION_CATASTROFES",
        }
        regulation = {
            "title": "FAA proposes new airworthiness rules for commercial eVTOL airline quarterly earnings route",
            "summary": "Airline unveils new lounge schedule and quarterly profit forecast under FAA regulatory proposal.",
            "timestamp": now - 1800,
            "source_weight": 1.7,
            "is_aviation": True,
            "genre": "G1_AVIACION_CATASTROFES",
        }
        s_inc = news_radar.score_article(incident, now)
        s_reg = news_radar.score_article(regulation, now)
        self.assertTrue(incident["is_aviation_incident"])
        self.assertFalse(regulation["is_aviation_incident"])
        self.assertGreater(s_inc, s_reg + 30.0)

    def test_rerank_by_human_impact_preserves_g1_incidents(self):
        candidates = [
            {"title": "FAA updates eVTOL draft", "summary": "Policy schedule.", "source_name": "AeroTime", "score": 10.0, "timestamp": 200, "is_aviation_incident": False},
            {"title": "Cargo flight declares Mayday", "summary": "Engine fire.", "source_name": "AVweb", "score": 32.0, "timestamp": 100, "is_aviation_incident": True},
        ]
        mock_payload = json.dumps({
            "candidates": [{"content": {"parts": [{"text": '{"ranked_indices": [0, 1], "top_reason": "test"}'}]}}]
        }).encode("utf-8")

        class _FakeResp:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return mock_payload

        # json.load reads .read(), mock urllib.request.urlopen cleanly
        import io
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}), \
             mock.patch("urllib.request.urlopen", return_value=io.BytesIO(mock_payload)):
            out = news_radar.rerank_by_human_impact_gemini(candidates, genre_key="G1_AVIACION_CATASTROFES")
        self.assertEqual(out[0]["title"], "Cargo flight declares Mayday")


class TestRemotionRenderer(unittest.TestCase):
    def test_truncate_clean_respects_word_boundaries(self):
        out = remotion_renderer.truncate_clean("ARQUITECTURA DE SILICIO NANOSCÓPICA ULTRA COMPACTA", 26)
        self.assertLessEqual(len(out), 26)
        self.assertFalse(out.endswith("NANOSC"))
        self.assertEqual(out, "ARQUITECTURA DE SILICIO")

    def test_composition_selection_disambiguates_infographics_by_shot(self):
        genre = "G1_AVIACION_CATASTROFES"
        self.assertEqual(remotion_renderer.get_composition_for_shot(genre, "SH01", "Mapa Editorial 2.5D", has_geo=True), "Editorial25DMap")
        self.assertEqual(remotion_renderer.get_composition_for_shot(genre, "SH01", "Mapa Editorial 2.5D", has_geo=False), "Editorial25DFactSheet")
        self.assertEqual(remotion_renderer.get_composition_for_shot(genre, "SH03", "Dato Clave 2.5D", has_geo=True), "Editorial25DFactSheet")
        self.assertEqual(remotion_renderer.get_composition_for_shot(genre, "SH10", "Diagrama Progresivo 2.5D"), "Editorial25DDiagram")
        self.assertEqual(remotion_renderer.get_composition_for_shot(genre, "SH11", "Evidencia Documental 2.5D"), "Editorial25DFactSheet")
        self.assertEqual(remotion_renderer.get_composition_for_shot(genre, "SH13", "Cierre Documental 2.5D"), "Editorial25DOutro")

    def test_disaster_genre_maps_away_from_aircraft_diagram(self):
        self.assertEqual(remotion_renderer.get_composition_for_genre("G1_CATASTROFES"), "Editorial25DFactSheet")
        self.assertEqual(remotion_renderer.get_composition_for_genre("G1_AVIACION"), "Editorial25DMap")
        props = remotion_renderer.build_category_props(
            "G3_IA_HARDWARE",
            title="Chip de 2nm",
            composition_id="Editorial25DDiagram",
        )
        self.assertEqual(props["diagramKind"], "chip")
        self.assertNotIn("VERITASIUM", json.dumps(props).upper())

    def test_genre_mapping_avoids_ia_substring_false_positives_and_fake_metrics(self):
        self.assertEqual(remotion_renderer.get_composition_for_genre("G4_ESPACIO_CIENCIA"), "Editorial25DMap")
        self.assertEqual(
            remotion_renderer.get_composition_for_shot("G4_ESPACIO_CIENCIA", "SH10", "Diagrama de Sonda"),
            "Editorial25DDiagram",
        )
        props_space = remotion_renderer.build_category_props(
            "G4_ESPACIO_CIENCIA",
            title="Telescopio detecta señal en órbita",
            composition_id="Editorial25DFactSheet",
        )
        self.assertNotIn("$4.2B", json.dumps(props_space))
        self.assertNotIn("VERITASIUM", json.dumps(props_space).upper())
        self.assertNotIn("35,000", json.dumps(props_space))

        self.assertEqual(remotion_renderer.get_composition_for_genre("G3_IA_ROBOTICA"), "Editorial25DDiagram")
        props_ai = remotion_renderer.build_category_props(
            "G3_IA_ROBOTICA",
            title="Nuevo chip autónomo",
            composition_id="Editorial25DDiagram",
        )
        self.assertEqual(props_ai["diagramKind"], "chip")

    def test_verified_source_card_renders_cleanly_across_genres(self):
        with tempfile.TemporaryDirectory() as tmp:
            for genre in ("G1_AVIACION", "G2_CIBERSEGURIDAD", "G3_IA_HARDWARE", "G4_ESPACIO_CIENCIA"):
                out_png = Path(tmp) / f"{genre}.png"
                generated = ensamblador_final.generate_verified_source_card(
                    source_name="Reuters",
                    genre=genre,
                    out_png=out_png,
                )
                self.assertIsNotNone(generated)
                self.assertTrue(out_png.exists() and out_png.stat().st_size > 1000)


class TestPipelineAndSubtitles(unittest.TestCase):
    def test_flow_primario_keeps_hybrid_render_mode(self):
        cfg = json.loads((TOOLS_DIR.parent / "config_produccion.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["modo_produccion"]["activo"], "flow_primario")
        with mock.patch.object(pipeline_autonomo, "generate_dynamic_news_script", return_value="Frase uno. Frase dos. Frase tres."):
            sb = pipeline_autonomo.generate_monetizable_storyboard({
                "title": "Avión realiza aterrizaje de emergencia por falla hidráulica",
                "source_name": "AeroTime",
                "link": "https://example.com/av",
                "genre": "G1_AVIACION_CATASTROFES",
            })
        modes = [s["render_mode"] for s in sb["shots"]]
        self.assertEqual(modes.count("flow"), 8)
        self.assertEqual(modes.count("infographic"), 5)
        excerpts = {s["narrative_excerpt"] for s in sb["shots"]}
        self.assertGreaterEqual(len(excerpts), 2)

    def test_rescale_sentence_boundaries_scales_timestamps(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp) / "LOCUCION_GEMINI.mp3"
            bounds = Path(tmp) / "SENTENCE_BOUNDARIES.json"
            bounds.write_text(json.dumps([
                {"text": "Uno.", "start": 0.0, "end": 10.0},
                {"text": "Dos.", "start": 10.0, "end": 30.0},
            ]), encoding="utf-8")
            pipeline_autonomo._rescale_sentence_boundaries(audio, factor=0.95)
            scaled = json.loads(bounds.read_text(encoding="utf-8"))
            self.assertAlmostEqual(scaled[0]["end"], 10.526, places=3)
            self.assertAlmostEqual(scaled[1]["start"], 10.526, places=3)
            self.assertAlmostEqual(scaled[1]["end"], 31.579, places=3)

    def test_generate_kinetic_ass_uses_sentence_boundaries_and_safezone(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            bounds = d / "SENTENCE_BOUNDARIES.json"
            bounds.write_text(json.dumps([
                {"text": "Primera frase breve.", "start": 0.0, "end": 2.0},
                {"text": "Segunda frase final.", "start": 30.0, "end": 32.0},
            ]), encoding="utf-8")
            ass_path = d / "SUBTITULOS_KINETIC.ass"
            ensamblador_final.generate_kinetic_ass(
                "Primera frase breve. Segunda frase final.",
                total_duration=35.0,
                ass_path=ass_path,
                source_name="AeroTime",
                sentence_boundaries_file=bounds,
            )
            content = ass_path.read_text(encoding="utf-8")
            # CapCutBouncing MarginV=560 & MarginR=170 (Safe Zone derecha); sin HookPill invasivo
            self.assertIn(",65,170,560,1", content)
            self.assertNotIn("HookPill", content)
            self.assertNotIn("ÚLTIMA HORA", content)
            # Second sentence starts near 0:00:30.00, not linearly compressed
            self.assertIn("0:00:30.00", content)


class TestVideoQCAndCover(unittest.TestCase):
    def test_qc_inspector_never_fakes_lufs_and_flags_bad_safezone(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            fake_mp4 = d / "NOTICIERO_FINAL_62S.mp4"
            fake_mp4.write_bytes(b"not a real video")
            (d / "metadata.json").write_text(json.dumps({
                "genre": "G1_AVIACION",
                "script": "Texto sin cierre",
                "storyboard": [{"id": "SH01", "render_mode": "flow"}],
            }), encoding="utf-8")
            (d / "SUBTITULOS_KINETIC.ass").write_text(
                "Style: CapCutBouncing,Montserrat Black,78,&H00FFFFFF,&H0000EAFF,&H00000000,&H00000000,-1,0,0,0,100,100,1.2,0,1,7,0,2,80,80,140,1\n",
                encoding="utf-8",
            )
            qc = VideoQCInspector(fake_mp4)
            qc.results["stream_info"] = {"width": 1080, "height": 1920, "fps": 24.0, "duration": 62.0}
            with mock.patch("subprocess.run", side_effect=OSError("no ffmpeg")):
                audio = qc.inspect_audio()
            self.assertIsNone(audio["integrated_lufs"])
            self.assertIsNone(audio["true_peak_dbfs"])
            sz = qc.inspect_safezone_and_editorial()
            self.assertFalse(sz["capcut_safezone_ok"])
            self.assertEqual(sz["capcut_y_est"], 1920 - 140)
            self.assertFalse(sz["cover_present"])
            verdict = qc.evaluate_verdict()
            self.assertEqual(verdict["verdict"], "FAIL")

    def test_duration_warning_only_for_short_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "master.mp4"
            path.touch()
            qc = VideoQCInspector(path)
            qc.results["stream_info"] = dict(width=1080, height=1920, fps=24, duration=93)
            for mode, expected in [("edutainment_3d_npc", False), ("noticias_editorial_25d", True)]:
                qc.metadata["content_mode"] = mode
                warnings = qc.evaluate_verdict()["warnings"]
                self.assertEqual(any("Duración" in warning for warning in warnings), expected)
            qc.metadata["content_mode"] = "edutainment_3d_npc"
            qc.results["stream_info"]["duration"] = 59
            self.assertTrue(any("Duración" in msg for msg in qc.evaluate_verdict()["errors"]))

    def test_cover_non_aviation_disaster_badge(self):
        self.assertTrue(generador_portada._is_non_aviation_disaster("G1_CATASTROFES", "Terremoto magnitud 7.1 sacude zona urbana"))
        self.assertFalse(generador_portada._is_non_aviation_disaster("G1_AVIACION_CATASTROFES", "Boeing 737 declares Mayday"))
        is_cyber, is_ai, is_space = generador_portada._detect_category_flags("G3_IA_ROBOTICA", "Chip neuromórfico rompe récord")
        self.assertEqual((is_cyber, is_ai, is_space), (False, True, False))

    def test_cover_skips_unauthenticated_pollinations_watermark(self):
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.dict(os.environ, {"POLLINATIONS_API_KEY": ""}, clear=False), \
             mock.patch.object(generador_portada, "_try_gemini_image_cover", return_value=None), \
             mock.patch("urllib.request.urlopen") as m_urlopen:
            bg = generador_portada.generate_ai_cover_background("G4_ESPACIO", "Starship Flight 15", Path(tmp))
            m_urlopen.assert_not_called()
            self.assertEqual(bg.size, (1080, 1920))

    def test_synthesize_voiceover_rejects_short_take_and_preserves_previous_audio(self):
        import asyncio
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voz.mp3"
            path.write_bytes(b"anterior")

            def short(text, take, **kwargs):
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=10", str(take)], check=True)
                take.with_name("WORD_BOUNDARIES.json").write_text(
                    json.dumps([{"text": text, "start": .1, "end": 10}]))
                return 10

            with mock.patch.object(pipeline_autonomo, "generate_speech", side_effect=short):
                with self.assertRaisesRegex(ValueError, "Locución incompleta"):
                    asyncio.run(pipeline_autonomo.synthesize_voiceover("Guion de prueba.", path))
            self.assertEqual(path.read_bytes(), b"anterior")


class TestEjecutarTodoQCGuard(unittest.TestCase):
    def test_new_run_drops_the_previous_video_and_keeps_its_own_updates(self):
        with tempfile.TemporaryDirectory() as tmp:
            status = Path(tmp) / "status.json"
            whatsapp_monitor.write_production_status({
                "state": "completed", "qc_score": 100, "whatsapp_attachment_sent": True,
                "title": "Anterior", "completed_at": "ayer",
            }, status)
            whatsapp_monitor.write_production_status({
                "state": "running", "started_at": "hoy", "target": "SLOT_1",
            }, status)
            whatsapp_monitor.write_production_status({"phase": "render"}, status)
            saved = whatsapp_monitor.read_production_status(status)
            self.assertEqual((saved["target"], saved["phase"]), ("SLOT_1", "render"))
            self.assertFalse({"qc_score", "title", "completed_at", "whatsapp_attachment_sent"} & saved.keys())

    def test_failure_is_recorded_while_the_failing_turn_still_has_the_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_path = Path(tmp) / "lock"
            lock = ejecutar_todo.acquire_production_lock

            def check_state(update):
                self.assertEqual(update["state"], "failed")
                with self.assertRaises(ejecutar_todo.ProductionBusyError), lock(lock_path):
                    self.fail("El turno siguiente ya puede sobrescribir el estado")

            with mock.patch.object(ejecutar_todo, "acquire_production_lock", return_value=lock(lock_path)), \
                 mock.patch.object(ejecutar_todo, "_run_production_unlocked", side_effect=OSError("disco")), \
                 mock.patch.object(ejecutar_todo, "write_production_status", side_effect=check_state) as save:
                with self.assertRaisesRegex(OSError, "disco"):
                    ejecutar_todo._run_production(object())
                save.assert_called_once()

    def test_maintenance_failure_preserves_confirmed_delivery_status(self):
        import retencion_entregas
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "entregas" / "episodio"
            folder.mkdir(parents=True)
            (folder / "QC_AUDIT_REPORT.json").write_text('{"verdict":"PASS","score":95}')
            master = folder / "NOTICIERO_FINAL_62S.mp4"
            with mock.patch.object(retencion_entregas, "ROOT", root), \
                 mock.patch.object(retencion_entregas, "rotate", side_effect=ValueError("huella ausente")), \
                 mock.patch.object(ejecutar_todo, "assemble_final_video", return_value=master), \
                 mock.patch.object(whatsapp_monitor, "send_whatsapp_delivery", return_value=True) as send, \
                 mock.patch.object(ejecutar_todo, "write_production_status") as record:
                self.assertEqual(ejecutar_todo.produce_single_genre(skip_flow=True, custom_dir=str(folder)), master)
                send.assert_called_once_with(folder)
                final = record.call_args.args[0]
                self.assertEqual(final["state"], "completed")
                self.assertTrue(final["whatsapp_attachment_sent"])
                self.assertIn("huella ausente", final["maintenance_warning"])

    def test_configured_turns_match_cron_time_and_series(self):
        from datetime import datetime, timezone
        from zoneinfo import ZoneInfo
        import edutainment_researcher
        import serie_educativa
        config = json.loads((TOOLS_DIR.parent / "config_produccion.json").read_text())
        schedule = config["produccion_diaria"]
        turns = [line.split() for line in (TOOLS_DIR / "crontab_2videos_peru.tab").read_text().splitlines()
                 if "lanzador_programado.sh" in line]
        self.assertEqual(schedule["videos_por_dia"], len(turns))
        self.assertEqual(len(schedule["horarios_publicacion_peru"]), len(turns))
        for slot, turn in zip(schedule["horarios_publicacion_peru"], turns):
            minute, hour = map(int, turn[:2])
            utc = datetime(2026, 12, 8, hour, minute, tzinfo=timezone.utc)
            self.assertEqual(utc.strftime("%H:%M"), slot["inicio_servidor_utc"])
            self.assertEqual(utc.astimezone(ZoneInfo("America/Lima")).strftime("%H:%M"), slot["inicio_servidor_peru"])
            key = "SLOT_" + str(slot["slot"])
            self.assertIn(key, turn)
            with mock.patch.object(edutainment_researcher, "load_used_topics", return_value={}), \
                 mock.patch.object(serie_educativa, "research", side_effect=lambda series, *args: series):
                series = edutainment_researcher.select_verified_curiosity(key, fetch_remote=False)
                self.assertEqual(serie_educativa.PILAR[series], slot["especializacion"])

    def test_scheduled_turn_exits_with_qc_block_and_a_single_alert(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "QC_AUDIT_REPORT.json").write_text(json.dumps({
                "verdict": "FAIL", "score": 55, "errors": ["audio_clipping"],
            }))
            master = folder / "NOTICIERO_FINAL_62S.mp4"
            for notify in (True, False):
                args = ["radar", "--genre", "SLOT_1", "--wait-for-lock", "--skip-flow"]
                if not notify:
                    args.append("--no-whatsapp")
                with self.subTest(notify=notify), mock.patch.object(sys, "argv", args), \
                     mock.patch.object(ejecutar_todo, "acquire_production_lock"), \
                     mock.patch.object(ejecutar_todo, "run_pipeline", return_value=folder), \
                     mock.patch.object(ejecutar_todo, "assemble_final_video", return_value=master), \
                     mock.patch.object(ejecutar_todo, "write_production_status") as status, \
                     mock.patch.object(whatsapp_monitor, "send_whatsapp") as alert, \
                     mock.patch.object(whatsapp_monitor, "send_whatsapp_delivery") as send:
                    with self.assertRaisesRegex(ejecutar_todo.QualityControlError, "audio_clipping"):
                        ejecutar_todo.main()
                    self.assertEqual(status.call_args.args[0]["state"], "blocked_qc")
                    self.assertEqual(alert.call_count, int(notify))
                    send.assert_not_called()
                    self.assertFalse((folder / "WHATSAPP_PENDIENTE").exists())

    def test_qc_schema_and_fail_blocks_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            qc_file = d / "QC_AUDIT_REPORT.json"
            qc_file.write_text(json.dumps({
                "verdict": "FAIL",
                "score": 55,
                "errors": ["audio_clipping", "capcut_safezone_violation"],
                "warnings": ["missing_flow_shots"],
            }), encoding="utf-8")

            summary = ejecutar_todo._read_qc_summary(qc_file)
            self.assertTrue(summary["failed"])
            self.assertEqual(summary["score"], 55)
            self.assertEqual(len(summary["errors"]), 2)

            with mock.patch.object(whatsapp_monitor, "send_whatsapp") as m_alert, \
                 mock.patch.object(whatsapp_monitor, "send_whatsapp_delivery") as m_deliv:
                ejecutar_todo._dispatch_whatsapp_outcome(d, True, summary)
                m_deliv.assert_not_called()
                m_alert.assert_called_once()
                self.assertIn("BLOQUEO QC", m_alert.call_args[0][0])

    def test_qc_warn_still_allows_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            qc_file = d / "QC_AUDIT_REPORT.json"
            qc_file.write_text(json.dumps({
                "verdict": "WARN",
                "score": 88,
                "errors": [],
                "warnings": ["missing_flow_shots"],
            }), encoding="utf-8")

            summary = ejecutar_todo._read_qc_summary(qc_file)
            self.assertFalse(summary["failed"])
            with mock.patch.object(whatsapp_monitor, "send_whatsapp") as m_alert, \
                 mock.patch.object(whatsapp_monitor, "send_whatsapp_delivery") as m_deliv:
                ejecutar_todo._dispatch_whatsapp_outcome(d, True, summary)
                m_deliv.assert_called_once_with(d)
                m_alert.assert_not_called()


class TestRenderAndSyncUpgrades(unittest.TestCase):
    def test_word_boundaries_reconstruction_rescale_and_ass_sync(self):
        words = [
            {"text": "Cohete", "start": 0.20, "end": 0.65},
            {"text": "espacial", "start": 0.70, "end": 1.25},
            {"text": "despega.", "start": 1.30, "end": 1.95},
            {"text": "Misión", "start": 2.40, "end": 2.90},
            {"text": "crítica.", "start": 2.95, "end": 3.60},
        ]
        sentences = audio_generator._reconstruct_sentences_from_words(words)
        self.assertEqual(len(sentences), 2)
        self.assertEqual(sentences[0]["text"], "Cohete espacial despega.")
        self.assertAlmostEqual(sentences[0]["end"], 1.95, places=3)

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            audio = d / "LOCUCION_NOTICIERO_62S.mp3"
            wb = d / "WORD_BOUNDARIES.json"
            sb = d / "SENTENCE_BOUNDARIES.json"
            wb.write_text(json.dumps(words), encoding="utf-8")
            sb.write_text(json.dumps(sentences), encoding="utf-8")

            pipeline_autonomo._rescale_sentence_boundaries(audio, factor=0.90)
            rescaled_wb = json.loads(wb.read_text(encoding="utf-8"))
            self.assertAlmostEqual(rescaled_wb[3]["start"], 2.40 / 0.90, places=2)

            ass_path = d / "SUBTITULOS_KINETIC.ass"
            ensamblador_final.generate_kinetic_ass(
                "Cohete espacial despega. Misión crítica.",
                total_duration=5.0,
                ass_path=ass_path,
                source_name="Space.com",
                word_boundaries_file=wb,
            )
            content = ass_path.read_text(encoding="utf-8")
            self.assertIn("0:00:02.67", content)

    def test_extract_story_metrics_pulls_real_identifiers_and_filters_props(self):
        metrics_av = pipeline_autonomo.extract_story_metrics(
            "British Airways BA431 A321neo goes around near Heathrow",
            "El vuelo BA431 descendió desde 12.000 ft hasta 3200 ft cerca de Heathrow.",
            "Aviation24",
            "G1_AVIACION",
        )
        self.assertEqual(metrics_av["flightNumber"], "BA431")
        self.assertEqual(metrics_av["initialAlt"], 12000)
        self.assertEqual(metrics_av["finalAlt"], 3200)

        metrics_sp = pipeline_autonomo.extract_story_metrics(
            "On this day in space! Nov. 13, 1971: NASA's Mariner 9",
            "En 1971, la humanidad alcanzó el planeta rojo en noviembre.",
            "Space.com",
            "G4_ESPACIO",
        )
        self.assertNotIn("flightNumber", metrics_sp)

        props_chip = remotion_renderer.build_category_props(
            "G3_IA_HARDWARE",
            title="Nuevo procesador TSMC 2nm supera el 40%",
            composition_id="Editorial25DDiagram",
            extra_props={**metrics_av, "diagramKind": "chip"},
        )
        self.assertEqual(props_chip["diagramKind"], "chip")
        self.assertNotIn("flightNumber", props_chip)

        props_fact = remotion_renderer.build_category_props(
            "G3_IA_HARDWARE",
            title="Nuevo procesador TSMC 2nm supera el 40%",
            composition_id="Editorial25DFactSheet",
            extra_props={"nodeSize": "2 NM"},
        )
        self.assertEqual(props_fact["mode"], "metric")
        self.assertEqual(props_fact["heroValue"], "2 NM")

    def test_geo_resolver_and_story_aware_prompts_avoid_recycled_florida_boats(self):
        import editorial_director

        geo_div = editorial_director.resolve_geo_context(
            "Un Airbus A350 de Thai Airways volando de Múnich a Bangkok se desvía de emergencia a Nueva Delhi.",
            "G1_AVIACION",
        )
        self.assertTrue(geo_div["has_geo"])
        self.assertEqual(geo_div["mapMode"], "diversion")
        self.assertEqual(geo_div["origin"]["code"], "MUC")
        self.assertEqual(geo_div["plannedDest"]["code"], "BKK")
        self.assertEqual(geo_div["diversionDest"]["code"], "DEL")

        geo_none = editorial_director.resolve_geo_context(
            "Nuevo algoritmo de compresión reduce el consumo energético de centros de datos.",
            "G3_IA_HARDWARE",
        )
        self.assertFalse(geo_none["has_geo"])

        shots = pipeline_autonomo.build_shot_prompts(
            is_aviation=True,
            title="Thai Airways Airbus A350 flight TG925 from Munich to Bangkok diverts safely to New Delhi",
            summary="Precautionary diversion with safe runway landing.",
            genre_label="G1_AVIACION",
        )
        joined = json.dumps(shots, ensure_ascii=False).lower()
        self.assertIn("airbus a350", joined)
        self.assertNotIn("florida", joined)
        self.assertNotIn("rescue boats", joined)
        self.assertNotIn("twin-engine private jet", joined)
        self.assertNotIn("veritasium", joined)

    def test_dynamic_story_visuals_gemini_merges_into_storyboard(self):
        import io
        long_script = " ".join([f"palabra{i}." if i % 14 == 0 else f"palabra{i}" for i in range(1, 141)])
        mock_visuals = {
            "flow_shots": {
                "SH02": {
                    "action": "Airbus A350 sobre nubes al atardecer",
                    "visual_en": "Airbus A350 widebody cruising over warm dusk clouds",
                    "fallback_en": "Commercial airliner over dusk clouds",
                }
            },
            "editorial_graphics": {
                "SH01": {
                    "has_geo": True,
                    "mapMode": "diversion",
                    "kicker": "CORREDOR AÉREO",
                    "headline": "DESVÍO PREVENTIVO DEL VUELO TG925",
                    "origin": {"name": "MÚNICH", "code": "MUC", "lon": 11.582, "lat": 48.135},
                    "plannedDest": {"name": "BANGKOK", "code": "BKK", "lon": 100.502, "lat": 13.756},
                    "diversionDest": {"name": "NUEVA DELHI", "code": "DEL", "lon": 77.209, "lat": 28.614},
                    "highlightCountries": ["Germany", "India", "Thailand"],
                    "stampText": "DESVÍO EN VUELO",
                    "cardKicker": "THAI AIRWAYS",
                    "cardHeadline": "VUELO TG925 · A350",
                    "cardLines": ["RUTA MÚNICH A BANGKOK", "ATERRIZAJE SEGURO EN DELHI"],
                },
                "SH10": {
                    "diagramKind": "aircraft",
                    "headline": "¿POR QUÉ DESVIAR ANTES DE UN FALLO?",
                },
            },
        }
        payload = json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps(mock_visuals)}]}}]}).encode("utf-8")
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}), \
             mock.patch.object(pipeline_autonomo, "generate_dynamic_news_script", return_value=long_script), \
             mock.patch("urllib.request.urlopen", return_value=io.BytesIO(payload)):
            sb = pipeline_autonomo.generate_monetizable_storyboard({
                "title": "Thai Airways A350 TG925 Munich to Bangkok diverts to New Delhi",
                "source_name": "Aviation24 Global",
                "link": "https://example.com/tg925",
                "genre": "G1_AVIACION_CATASTROFES",
            })
        sh02 = next(s for s in sb["shots"] if s["id"] == "SH02")
        sh01 = next(s for s in sb["shots"] if s["id"] == "SH01")
        self.assertIn("Airbus A350 widebody cruising", sh02["prompt"])
        self.assertEqual(sh01["remotion_props"]["headline"], "DESVÍO PREVENTIVO DEL VUELO TG925")
        self.assertEqual(sh01["remotion_props"]["diversionDest"]["code"], "DEL")

    def test_remotion_batch_worker_payload_and_crf(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_mp4 = Path(tmp) / "SH01.mp4"

            def fake_run(cmd, **kwargs):
                if cmd[0] == "ffmpeg":
                    return mock.Mock(returncode=0)
                batch_json = Path(cmd[2])
                data = json.loads(batch_json.read_text(encoding="utf-8"))
                self.assertEqual(data["jobs"][0]["crf"], 14)
                self.assertEqual(data["jobs"][0]["compositionId"], "Editorial25DFactSheet")
                Path(data["jobs"][0]["outputLocation"]).write_bytes(b"0" * 15_000)
                return mock.Mock(returncode=0, stdout="[REMOTION-BATCH] ✅ SH01.mp4")

            with mock.patch("subprocess.run", side_effect=fake_run):
                res = remotion_renderer.render_remotion_batch([{
                    "compositionId": "Editorial25DFactSheet",
                    "outputLocation": str(out_mp4),
                    "inputProps": {"headline": "TEST"},
                }], crf=14)
            self.assertEqual(res[str(out_mp4)], out_mp4)

    def test_flow_select_prompt_for_attempt_respects_quota_vs_fallback(self):
        shot = {"prompt": "PRIMARY PROMPT", "fallback_prompt": "SAFE FALLBACK", "action": "acción"}
        p1, fb1 = flow_generator.select_prompt_for_attempt(shot, attempt=1, use_fallback=False)
        self.assertEqual((p1, fb1), ("PRIMARY PROMPT", False))
        p2_quota, fb2_quota = flow_generator.select_prompt_for_attempt(shot, attempt=2, use_fallback=False)
        self.assertEqual((p2_quota, fb2_quota), ("PRIMARY PROMPT", False))
        p2_policy, fb2_policy = flow_generator.select_prompt_for_attempt(shot, attempt=2, use_fallback=True)
        self.assertEqual((p2_policy, fb2_policy), ("SAFE FALLBACK", True))

    def test_render_two_pass_loudnorm_uses_linear_measurements(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_m4a = Path(tmp) / "master.m4a"
            calls = []

            def fake_run(cmd, **kwargs):
                calls.append(cmd)
                if len(calls) == 1:
                    fake_json = '{"input_i":"-18.50","input_tp":"-4.20","input_lra":"4.10","input_thresh":"-29.00","target_offset":"0.45"}'
                    return mock.Mock(returncode=0, stdout=fake_json)
                out_m4a.write_bytes(b"m4a" * 100)
                return mock.Mock(returncode=0, stdout="")

            with mock.patch("subprocess.run", side_effect=fake_run):
                ensamblador_final._render_two_pass_loudnorm(
                    inputs=["-i", "voice.mp3"],
                    fc_parts=["[0:a]anull[mixed]"],
                    raw_label="[mixed]",
                    total_dur=62.0,
                    master_m4a=out_m4a,
                )
            self.assertEqual(len(calls), 2)
            cmd2_str = " ".join(calls[1])
            self.assertIn("linear=true", cmd2_str)
            self.assertIn("measured_I=-18.50", cmd2_str)

    def test_flow_sequential_profile_discovery_and_cooldown_filtering(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            p1 = td / "flow-profile"
            p2 = td / "flow-profiles" / "cuenta_2"
            p3 = td / "flow-profiles" / "cuenta_3"
            for p in (p1, p2, p3):
                p.mkdir(parents=True, exist_ok=True)
            state_file = td / "state.json"

            env_val = f"{p1}:{p2}:{p3}:{p2}"
            with mock.patch.dict("os.environ", {"FLOW_PROFILE_DIRS": env_val, "FLOW_STATE_FILE": str(state_file)}):
                resolved = flow_generator.resolve_flow_profiles()
                self.assertEqual([p.resolve() for p in resolved], [p1.resolve(), p2.resolve(), p3.resolve()])

                flow_generator.mark_profile_state(p1, "quota_exhausted", cooldown_hours=12.0, state_file=state_file, now=1000.0)
                flow_generator.mark_profile_state(p2, "session_expired", cooldown_hours=24.0, state_file=state_file, now=1000.0)

                avail = flow_generator.select_available_profiles(resolved, state=flow_generator.load_flow_profile_state(state_file), now=1500.0)
                self.assertEqual([p.resolve() for p in avail], [p3.resolve()])

                # Tras vencer el cooldown de p1 (1000 + 12*3600 < 50000), p1 vuelve a estar disponible pero p2 sigue expirada
                avail_after = flow_generator.select_available_profiles(resolved, state=flow_generator.load_flow_profile_state(state_file), now=50000.0)
                self.assertEqual([p.resolve() for p in avail_after], [p1.resolve(), p3.resolve()])

    def test_flow_sequential_rotation_continues_pending_shots_on_second_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            p1 = td / "p1"
            p2 = td / "p2"
            p1.mkdir()
            p2.mkdir()
            state_file = td / "state.json"

            delivery = td / "delivery"
            shots_dir = delivery / "shots"
            shots_dir.mkdir(parents=True)
            (delivery / "metadata.json").write_text(json.dumps({
                "shots": [
                    {"id": "SH01", "render_mode": "remotion"},
                    {"id": "SH02", "render_mode": "flow", "prompt": "P2"},
                    {"id": "SH04", "render_mode": "flow", "prompt": "P4"},
                ]
            }), encoding="utf-8")

            calls = []

            async def fake_session(profile_dir, cdp_url, pending_shots, shots_dir, delivery_dir, chrome_exec):
                calls.append((profile_dir.name, [s["id"] for s in pending_shots]))
                if profile_dir.name == "p1":
                    (shots_dir / "SH02.mp4").write_bytes(b"ok" * 20000)
                    return "quota_exhausted", 1
                (shots_dir / "SH04.mp4").write_bytes(b"ok" * 20000)
                return "completed", 1

            def fake_verify(path: Path) -> bool:
                return path.exists() and path.stat().st_size > 25000

            with mock.patch.dict("os.environ", {"FLOW_PROFILE_DIRS": f"{p1}:{p2}", "FLOW_STATE_FILE": str(state_file)}), \
                 mock.patch.object(flow_generator, "async_playwright", new=object()), \
                 mock.patch.object(flow_generator, "generate_story_style_anchor", return_value=None), \
                 mock.patch.object(flow_generator, "verify_mp4", side_effect=fake_verify), \
                 mock.patch.object(flow_generator, "_run_single_profile_session", side_effect=fake_session), \
                 mock.patch("asyncio.sleep", new=mock.AsyncMock()):
                ok = flow_generator.asyncio.run(flow_generator.run_flow_generator(delivery))

            self.assertTrue(ok)
            self.assertEqual(calls, [("p1", ["SH02", "SH04"]), ("p2", ["SH04"])])
            st = flow_generator.load_flow_profile_state(state_file)
            self.assertEqual(st[str(p1.resolve())]["reason"], "quota_exhausted")
            self.assertEqual(st[str(p2.resolve())]["reason"], "ok")

    def test_flow_tile_detection_handles_identical_play_circle_text_and_credit_prompts(self):
        before = [
            {
                "idx": 0,
                "isGridTile": True,
                "isGenerating": False,
                "isReady": True,
                "isError": False,
                "videoSrc": "",
                "imgSrc": "https://flow.google.com/asb/OLD_TILE",
                "ariaLabel": "Artificial horizon indicator",
                "imgAlt": "Miniatura de video generada",
                "preview": "play_circle",
            },
            {
                "idx": 1,
                "isGridTile": False,
                "isGenerating": False,
                "isReady": True,
                "isError": False,
                "videoSrc": "",
                "imgSrc": "https://storage.googleapis.com/ai-sandbox-videofx/image/OLD_CHAT",
                "ariaLabel": "Galería de opciones de contenido multimedia",
                "imgAlt": "Prompt viejo",
                "preview": "play_circle",
            },
        ]
        current = [
            {
                "idx": 0,
                "isGridTile": True,
                "isGenerating": False,
                "isReady": True,
                "isError": False,
                "videoSrc": "",
                "imgSrc": "https://flow.google.com/asb/NEW_SH07_TILE",
                "ariaLabel": "Twin-engine jet descending",
                "imgAlt": "Miniatura de video generada",
                "preview": "play_circle",
            },
            *[{**t, "idx": t["idx"] + 1} for t in before],
            {
                "idx": 3,
                "isGridTile": False,
                "isGenerating": False,
                "isReady": True,
                "isError": False,
                "videoSrc": "",
                "imgSrc": "https://storage.googleapis.com/ai-sandbox-videofx/image/NEW_CHAT",
                "ariaLabel": "Galería de opciones de contenido multimedia",
                "imgAlt": "Prompt nuevo",
                "preview": "play_circle",
            },
        ]
        new_tiles = flow_generator._select_new_or_changed_tiles(before, current)
        self.assertEqual([t["idx"] for t in new_tiles], [0, 3])
        self.assertEqual(flow_generator._pick_ready_tile_idx(new_tiles, current), 0)

        # Even if two tiles had identical empty signatures, multiplicity still exposes the excess tile
        dup_before = [{"idx": 0, "isGridTile": True, "isGenerating": False, "isReady": True, "isError": False, "videoSrc": "", "imgSrc": "", "ariaLabel": "", "imgAlt": "", "preview": "play_circle"}]
        dup_current = [
            {"idx": 0, "isGridTile": True, "isGenerating": False, "isReady": True, "isError": False, "videoSrc": "", "imgSrc": "", "ariaLabel": "", "imgAlt": "", "preview": "play_circle"},
            {"idx": 1, "isGridTile": True, "isGenerating": False, "isReady": True, "isError": False, "videoSrc": "", "imgSrc": "", "ariaLabel": "", "imgAlt": "", "preview": "play_circle"},
        ]
        dup_new = flow_generator._select_new_or_changed_tiles(dup_before, dup_current)
        self.assertEqual(len(dup_new), 1)
        self.assertEqual(flow_generator._pick_ready_tile_idx(dup_new, dup_current), 0)

        self.assertEqual(
            flow_generator.classify_flow_body_status(
                "Generating this video requires 7 credits, but you currently have 3 credits remaining (refreshes on 2026-11-29 19:44 UTC)."
            ),
            "quota_limit",
        )
        self.assertEqual(
            flow_generator.classify_flow_body_status("Upgrade / Top up credits\nWait for credits to refresh"),
            "quota_limit",
        )
        self.assertIsNone(
            flow_generator.classify_flow_body_status("Te quedan pocos puntos de Google Flow. Tus puntos se restablecerán cada mes.")
        )

    def test_generate_kinetic_ass_silencedetect_avoids_one_frame_flashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            voice = d / "voice.mp3"
            voice.write_bytes(b"fake")
            ass_path = d / "SUBTITULOS_KINETIC.ass"
            script = " ".join([f"palabra{i}" for i in range(1, 31)])
            fake_blocks = [(0.10, 4.02), (4.50, 8.95), (9.45, 14.00)]
            with mock.patch.object(ensamblador_final, "extract_acoustic_speech_blocks", return_value=fake_blocks):
                ensamblador_final.generate_kinetic_ass(
                    script,
                    total_duration=14.2,
                    ass_path=ass_path,
                    source_name="Aviation24",
                    voice_audio=voice,
                )
            lines = [ln for ln in ass_path.read_text(encoding="utf-8").splitlines() if "CapCutBouncing" in ln and ln.startswith("Dialogue:")]
            self.assertGreaterEqual(len(lines), 10)
            def _to_sec(ts: str) -> float:
                h, m, s = ts.split(":")
                return int(h) * 3600 + int(m) * 60 + float(s)
            for ln in lines:
                parts = ln.split(",", 4)
                dur = _to_sec(parts[2]) - _to_sec(parts[1])
                self.assertGreaterEqual(dur, 0.30, f"Subtitle flash too short: {ln}")

    def test_human_voice_locucion_config_gemini_primary_pcm_and_active_loop_fallback(self):
        import asyncio
        import base64
        import io
        import struct
        import subprocess

        cfg = json.loads((TOOLS_DIR.parent / "config_produccion.json").read_text(encoding="utf-8"))
        loc = cfg["locucion"]
        self.assertEqual(loc["motor_principal"], "gemini")
        self.assertEqual(loc["voz_gemini"], "Puck")
        self.assertIn("es-PE", loc["acento"])
        self.assertEqual(loc["palabras_objetivo"], "220-236")
        self.assertEqual(loc["voz_edge"], "en-US-AndrewMultilingualNeural")
        self.assertEqual(loc["rate_edge"], "+6%")
        self.assertFalse(loc["tighten_silencios"])

        # Verificar resolución de los 4 soundtracks FULL arreglados a ~65s
        assets_dir = TOOLS_DIR.parent / "audio_assets"
        expected_full = {
            "G1_AVIACION": "G1_AVIATION_ONE_64S_FULL.mp3",
            "G2_CIBERATAQUES": "G2_CYBER_DARKFUTURE_64S_FULL.mp3",
            "G3_IA_HARDWARE": "G3_TECH_OBSERVATORY_64S_FULL.mp3",
            "G4_ESPACIO": "G4_SPACE_LASTFRONTIER_64S_FULL.mp3",
        }
        for g_key, fname in expected_full.items():
            resolved = audio_generator.get_genre_full_soundtrack(g_key, assets_dir)
            self.assertIsNotNone(resolved)
            self.assertEqual(resolved.name, fname)

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            out_mp3 = d / "LOCUCION_NOTICIERO_62S.mp3"
            stale_wb = d / "WORD_BOUNDARIES.json"
            stale_wb.write_text('[{"text":"viejo","start":0,"end":1}]', encoding="utf-8")

            # 1) Gemini primario: devuelve PCM crudo L16 (gemini-3.1-flash-tts-preview) -> _wrap_pcm_as_wav + alineación acústica
            raw_pcm = b"".join(struct.pack("<h", int(8000 * ((i % 40) / 40.0 - 0.5))) for i in range(24000))
            fake_gem_payload = json.dumps({
                "candidates": [{
                    "content": {
                        "parts": [{
                            "inlineData": {
                                "mimeType": "audio/l16; rate=24000; channels=1",
                                "data": base64.b64encode(raw_pcm).decode("ascii"),
                            }
                        }]
                    }
                }]
            }).encode("utf-8")

            with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}, clear=False), \
                 mock.patch("urllib.request.urlopen", return_value=io.BytesIO(fake_gem_payload)), \
                 mock.patch.object(audio_generator, "_generate_speech_edge_async") as m_edge, \
                 mock.patch.object(audio_generator, "extract_word_boundaries_whisper", return_value=None):
                ok = audio_generator.generate_speech_gemini(
                    "Prueba humana clara.", out_mp3, voice="Puck", models=["gemini-3.1-flash-tts-preview"]
                )
            self.assertTrue(ok)
            self.assertTrue(out_mp3.exists() and out_mp3.stat().st_size > 1000)
            self.assertFalse(stale_wb.exists())
            m_edge.assert_not_called()

            # 2) Desde un event loop activo: Gemini va primero (Puck es-PE) y genera WORD_BOUNDARIES.json acústicos
            out_loop = d / "LOCUCION_LOOP.mp3"
            subprocess.run(
                ["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=220:duration=2.0", "-b:a", "64k", str(out_loop)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )

            async def call_from_loop():
                return audio_generator.generate_speech("Uno dos. Tres cuatro.", out_loop)

            sample_audio = out_loop.read_bytes()

            def render_gemini(text, output_path, **options):
                output_path.write_bytes(sample_audio)
                return True

            with mock.patch.object(audio_generator, "generate_speech_gemini", side_effect=render_gemini) as m_gem_ok, \
                 mock.patch.object(audio_generator, "_generate_speech_edge_async") as m_edge_skip, \
                 mock.patch.object(audio_generator, "extract_word_boundaries_whisper", return_value=None):
                dur = asyncio.run(call_from_loop())

            self.assertAlmostEqual(dur, 2, places=2)
            m_gem_ok.assert_called_once()
            self.assertEqual(m_gem_ok.call_args.kwargs["voice"], "Puck")
            self.assertIn("peruano", m_gem_ok.call_args.kwargs["style"].lower())
            m_edge_skip.assert_not_called()
            wb_data = json.loads((d / "WORD_BOUNDARIES.json").read_text(encoding="utf-8"))
            self.assertEqual(len(wb_data), 4)

            # 3) Si Gemini falla dentro del event loop activo, cae a Edge-TTS (en-US-AndrewMultilingualNeural | +6%)
            edge_calls = []

            async def fake_edge(text, output_path, voice="en-US-AndrewMultilingualNeural", rate="+6%", pitch="+0Hz"):
                edge_calls.append((voice, rate, pitch))
                output_path.write_bytes(sample_audio)
                (output_path.parent / "WORD_BOUNDARIES.json").write_text("[]", encoding="utf-8")
                return True

            (d / "WORD_BOUNDARIES.json").unlink(missing_ok=True)
            with mock.patch.object(audio_generator, "generate_speech_gemini", return_value=False) as m_gem_fail, \
                 mock.patch.object(audio_generator, "_generate_speech_edge_async", side_effect=fake_edge):
                dur_fb = asyncio.run(call_from_loop())
            self.assertAlmostEqual(dur_fb, 2, places=2)
            self.assertEqual(audio_generator.read_voice_profile(out_loop)["body"]["provider"], "edge_tts")
            m_gem_fail.assert_called_once()
            self.assertEqual(edge_calls, [("en-US-AndrewMultilingualNeural", "+6%", "+0Hz")])

    def test_extract_word_boundaries_acoustic_aligns_sentences_with_pauses(self):
        import math
        import struct
        import wave

        script = "Primer dato clave. Segundo giro técnico. Cierre final seguro."
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            wav_p = d / "voice_3s.wav"
            sr = 16000
            total_s = 6.0
            n_samp = int(sr * total_s)
            # 3 ráfagas de voz separadas por pausas reales de 0.45s: [0.2-1.5], [1.95-3.45], [3.90-5.4]
            active_windows = [(0.20, 1.50), (1.95, 3.45), (3.90, 5.40)]
            with wave.open(str(wav_p), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                buf = bytearray()
                for i in range(n_samp):
                    t = i / sr
                    speaking = any(a <= t <= b for a, b in active_windows)
                    val = int(14000 * math.sin(2.0 * math.pi * 220.0 * t)) if speaking else 0
                    buf.extend(struct.pack("<h", val))
                wf.writeframes(bytes(buf))

            wb_path = audio_generator.extract_word_boundaries_acoustic(wav_p, script)
            self.assertIsNotNone(wb_path)
            wb = json.loads(wb_path.read_text(encoding="utf-8"))
            sb = json.loads((d / "SENTENCE_BOUNDARIES.json").read_text(encoding="utf-8"))
            self.assertEqual([w["text"] for w in wb], script.split())
            self.assertEqual(len(sb), 3)
            # La segunda oración debe iniciar después de la primera pausa (cerca de 1.95s)
            self.assertGreaterEqual(sb[1]["start"], 1.80)
            self.assertLessEqual(sb[1]["start"], 2.15)
            for idx in range(1, len(wb)):
                self.assertGreaterEqual(wb[idx]["start"], wb[idx - 1]["end"] - 0.001)

    def test_synthesize_voiceover_clamps_long_audio_and_preserves_natural_floor(self):
        import asyncio
        import subprocess

        script = " ".join(["Una frase completa."] * 60)
        def generated(text, path, **kwargs):
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                            f"sine=d={seconds}", str(path)], check=True)
            step = (seconds - .6) / len(text.split())
            rows = [{"text": w, "start": i * step + .1, "end": (i+1) * step + .1}
                    for i, w in enumerate(text.split())]
            path.with_name("WORD_BOUNDARIES.json").write_text(json.dumps(rows))
            audio_generator.write_voice_profile(path, {"body": {"provider": "gemini", "voice": "Puck"}})
            return seconds

        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(pipeline_autonomo, "generate_speech", side_effect=generated):
            path = Path(tmp) / "voz.mp3"
            for seconds, compact, minimum, maximum in [(66.8, False, 66.7, 66.9), (66.8, True, 63, 65),
                                                       (59, True, 61.1, 62)]:
                with self.subTest(seconds=seconds, compact=compact):
                    duration = asyncio.run(pipeline_autonomo.synthesize_voiceover(script, path, compact=compact))
                    self.assertTrue(minimum <= duration <= maximum)
                    coverage = audio_generator.read_voice_profile(path)["coverage"]
                    self.assertLessEqual(duration - coverage["last_voice_seconds"], 2)
                    self.assertEqual(coverage["word_count"], len(script.split()))

    def test_generate_dynamic_news_script_condenses_overlong_output(self):
        import io
        long_text = " ".join([f"palabra{i}" for i in range(265)])
        condensed_text = " ".join(("La alerta en cabina se registró".split() * 38))
        source_text = "El vuelo TG925 aterrizó tras recibir una alerta en cabina."
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}), \
             mock.patch.object(pipeline_autonomo, "_request_script_text",
                               side_effect=[long_text, condensed_text, "RESPALDADO"]) as request:
            out = pipeline_autonomo.generate_dynamic_news_script(
                {"title": "Prueba vuelo TG925", "source_name": "Aviation24",
                 "article_text": source_text, "receipt_quote": source_text, "fetched_ok": True},
                "G1_AVIACION",
            )
        self.assertEqual(request.call_count, 3)
        self.assertIn(condensed_text, request.call_args.args[1])
        self.assertEqual(len(out.split()), 228)


class TestVeritasiumBroadcastUpgrade(unittest.TestCase):
    def test_news_radar_extracts_html_text_and_verified_receipt_facts(self):
        html_doc = """
        <html><body>
          <nav>Inicio | Suscríbete ahora | Cookies</nav>
          <script>var secret = "ignore me";</script>
          <article>
            <p>Boeing 787 flight BA117 carrying 242 passengers diverted to Reykjavik after sensors reported a 35% hydraulic pressure drop.</p>
            <p>FAA investigators confirmed the precautionary diversion occurred due to a faulty bypass valve seal in the right manifold.</p>
          </article>
          <footer>Copyright 2026</footer>
        </body></html>
        """
        extracted = news_radar.extract_article_text_from_html(html_doc, max_chars=2000)
        self.assertNotIn("Suscríbete", extracted)
        self.assertNotIn("ignore me", extracted)
        self.assertIn("242 passengers", extracted)
        self.assertIn("faulty bypass valve seal", extracted)

        facts = news_radar.extract_verified_receipt_facts(
            extracted,
            title="Boeing 787 flight BA117 diverts over hydraulic alert",
            source="AeroTime",
        )
        self.assertTrue(any("242" in n or "35%" in n or "Boeing 787" in n for n in facts["numbers"]))
        self.assertTrue(facts["receipt_quote"])
        self.assertTrue(facts["highlight_phrase"])
        self.assertIn(facts["highlight_phrase"].lower(), facts["receipt_quote"].lower())

    def test_veritasium_beat_sheet_and_audio_first_alignment(self):
        import editorial_director

        sentences = [
            "Todos asumimos que perder un sensor obliga al piloto a aterrizar de inmediato.",
            "En realidad, el Boeing 787 del vuelo BA117 siguió volando con total control manual.",
            "Según AeroTime, los 242 pasajeros cruzaban el Atlántico cuando cayó la presión hidráulica.",
            "El sistema derecho perdió 35% de presión en pleno ascenso sobre el océano.",
            "Pero los ingenieros diseñan tres circuitos hidráulicos independientes desde el principio.",
            "Cada circuito alimenta superficies de control críticas sin compartir el mismo fluido.",
            "Cuando una válvula falla, una compuerta mecánica aísla la fuga en milisegundos.",
            "Así evita que una sola pérdida vacíe el resto de los acumuladores del avión.",
            "Sin embargo, las listas de verificación prohíben ignorar una degradación múltiple.",
            "Si aparece una segunda anomalía en ruta oceánica, el margen legal cambia por completo.",
            "Ahí está el verdadero motivo del desvío: no fue pánico, fue redundancia preventiva.",
            "Incluso con dos sistemas sanos, cruzar sin alternativa cercana reduce el margen de seguridad.",
            "Por eso el comandante viró hacia Islandia aunque la cabina mostraba estabilidad total.",
            "Los reportes de la FAA confirman que la válvula de desvío activó el aviso preventivo.",
            "Ese equilibrio entre autonomía y prudencia separa un susto de una emergencia real.",
            "Cuando un sistema complejo avisa antes del fallo, ese desvío en calma es el diseño funcionando.",
        ]
        script = " ".join(sentences)
        shots = [{"id": f"SH{i:02d}", "shot_type": "Escena"} for i in range(1, 14)]
        beats = editorial_director.build_narrative_beat_sheet(script, shots, genre_label="AVIACIÓN")

        self.assertGreaterEqual(len(beats), 14)
        self.assertLessEqual(len(beats), 20)
        hard_cuts = sum(1 for b in beats[1:] if b.get("transition_in") == "cut")
        self.assertGreaterEqual(hard_cuts / max(1, len(beats) - 1), 0.75)
        for idx in range(1, len(beats)):
            if beats[idx]["transition_in"] == "dissolve":
                self.assertNotEqual(beats[idx]["act"], beats[idx - 1]["act"])
        self.assertEqual(sum(1 for b in beats if b.get("music_drop")), 1)
        self.assertTrue(any(b.get("variant") == "punch_in" for b in beats))

        words = script.split()
        total_dur = 64.0
        dt = total_dur / len(words)
        wb = [
            {"text": w, "start": round(i * dt, 3), "end": round((i + 1) * dt - 0.01, 3)}
            for i, w in enumerate(words)
        ]
        aligned = ensamblador_final.align_beats_to_audio(beats, wb, [], total_dur, script=script)
        self.assertEqual(len(aligned), len(beats))
        self.assertLessEqual(max(b["sync_delta_sec"] for b in aligned), 0.15)
        self.assertAlmostEqual(aligned[-1]["end_sec"], total_dur, places=2)

    def test_music_drop_window_attenuates_music_at_least_20db(self):
        import math
        import shutil
        import struct
        import subprocess
        import wave

        if shutil.which("ffmpeg") is None:
            self.skipTest("ffmpeg no disponible")

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            voice_wav = d / "voice_ref.wav"
            sr = 48000
            total_dur = 7.5
            n_samples = int(sr * total_dur)
            # Pulso de referencia breve solo al inicio (0.15-0.35s) y silencio después para medir la caída limpia de música
            with wave.open(str(voice_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                frames = bytearray()
                for i in range(n_samples):
                    t = i / sr
                    val = int(12000 * math.sin(2.0 * math.pi * 440.0 * t)) if (0.15 <= t <= 0.35) else 0
                    frames.extend(struct.pack("<h", val))
                wf.writeframes(bytes(frames))

            master_m4a = d / "master.m4a"
            ensamblador_final.synthesize_broadcast_audio_master(
                voice_mp3=voice_wav,
                total_dur=total_dur,
                transition_times=[],
                master_m4a=master_m4a,
                genre="G1",
                sfx_events=[],
                music_drop_window=(2.6, 5.4),
            )
            self.assertTrue(master_m4a.exists())

            decoded_wav = d / "decoded.wav"
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(master_m4a), "-ac", "1", "-ar", "48000", str(decoded_wav)],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            with wave.open(str(decoded_wav), "rb") as wf:
                raw = wf.readframes(wf.getnframes())
            samples = struct.unpack(f"<{len(raw) // 2}h", raw)

            def rms_db(t0: float, t1: float) -> float:
                seg = samples[int(t0 * sr):int(t1 * sr)]
                mean_sq = sum(s * s for s in seg) / max(1, len(seg))
                return 10.0 * math.log10(max(1e-12, mean_sq / (32768.0 ** 2)))

            normal_db = rms_db(0.9, 2.2)
            drop_db = rms_db(3.1, 4.9)
            self.assertGreaterEqual(normal_db - drop_db, 20.0)

    def test_editorial_receipt_routing_and_factsheet_no_fake_ratios(self):
        comp_receipt = remotion_renderer.get_composition_for_shot(
            genre="G1", shot_id="SH03", shot_type="Recibo Documental 2.5D", has_geo=True, has_receipt=True
        )
        self.assertEqual(comp_receipt, "Editorial25DReceipt")

        receipt_props = remotion_renderer.build_category_props(
            genre="G1",
            title="Vuelo BA117 desviado a Islandia",
            subtitle="Alerta de sensor hidráulico confirmada",
            duration_frames=108,
            composition_id="Editorial25DReceipt",
            extra_props={
                "sourceName": "AeroTime",
                "receiptQuote": "El sensor reportó caída de presión en el circuito hidráulico derecho.",
                "highlightPhrase": "presión en el circuito hidráulico",
                "keyMetricBadge": "35% PRESIÓN",
            },
        )
        self.assertEqual(receipt_props["sourceName"], "AeroTime")
        self.assertIn("presión", receipt_props["highlightPhrase"].lower())

        fact_props = remotion_renderer.build_category_props(
            genre="G2",
            title="Incidente en nodo de red",
            subtitle="Aislamiento preventivo confirmado",
            duration_frames=108,
            composition_id="Editorial25DFactSheet",
        )
        self.assertNotIn("leftRatio", fact_props)
        self.assertNotIn("rightRatio", fact_props)
        tsx_src = (
            Path(__file__).resolve().parent.parent / "motion_engine" / "src" / "Editorial25DFactSheet.tsx"
        ).read_text(encoding="utf-8")
        self.assertIn("hasNumericPair", tsx_src)

    def test_minimalist_cover_and_elevenlabs_timestamps_mocked(self):
        from PIL import Image, ImageDraw

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "metadata.json").write_text(json.dumps({
                "title": "El fallo silencioso que obligó a desviar un Boeing 787",
                "genre": "G1",
                "source": "AeroTime",
            }), encoding="utf-8")
            drawn_texts = []
            orig_draw_text = ImageDraw.ImageDraw.text

            def spy_text(self_draw, xy, text, *args, **kwargs):
                drawn_texts.append(str(text))
                return orig_draw_text(self_draw, xy, text, *args, **kwargs)

            dark_bg = Image.new("RGBA", (1080, 1920), (14, 18, 28, 255))
            with mock.patch.dict(os.environ, {"GEMINI_API_KEY": ""}), \
                 mock.patch.object(generador_portada, "generate_ai_cover_background", return_value=dark_bg), \
                 mock.patch.object(ImageDraw.ImageDraw, "text", spy_text):
                out_cover = generador_portada.generate_tiktok_cover(d)

            self.assertTrue(out_cover.exists())
            joined = " | ".join(drawn_texts).upper()
            self.assertNotIn("INFORME EN 60S", joined)
            self.assertNotIn("FUENTE ·", joined)
            self.assertNotIn("ÚLTIMA HORA", joined)
            self.assertIn("BOEING 787", joined)

            # ElevenLabs /with-timestamps mockeado -> WORD_BOUNDARIES.json y SENTENCE_BOUNDARIES.json
            import base64
            import subprocess
            text_tts = "Hola mundo."
            chars = list(text_tts)
            starts = [round(i * 0.12, 3) for i in range(len(chars))]
            ends = [round(i * 0.12 + 0.10, 3) for i in range(len(chars))]
            fake_resp = {
                "audio_base64": base64.b64encode(subprocess.check_output([
                    "ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1.4",
                    "-f", "mp3", "pipe:1",
                ])).decode("ascii"),
                "alignment": {
                    "characters": chars,
                    "character_start_times_seconds": starts,
                    "character_end_times_seconds": ends,
                },
            }

            class FakeCtxResp:
                def __enter__(self):
                    return self

                def __exit__(self, exc_type, exc, tb):
                    return False

            out_mp3 = d / "LOCUCION_VOZ.mp3"
            with mock.patch.object(audio_generator.urllib.request, "urlopen", return_value=FakeCtxResp()), \
                 mock.patch.object(audio_generator.json, "load", return_value=fake_resp):
                ok = audio_generator.generate_speech_elevenlabs(
                    text_tts, out_mp3, voice_id="voice123", api_key="test-key"
                )
            self.assertTrue(ok)
            wb = json.loads((d / "WORD_BOUNDARIES.json").read_text(encoding="utf-8"))
            sb = json.loads((d / "SENTENCE_BOUNDARIES.json").read_text(encoding="utf-8"))
            self.assertEqual([w["text"] for w in wb], ["Hola", "mundo."])
            self.assertEqual(len(sb), 1)

    def test_flow_style_anchor_reuse_and_attach_reference_mocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            portada_ai = d / "PORTADA_AI_BASE.jpg"
            portada_ai.write_bytes(b"\xff\xd8\xff" + b"\x00" * 30_000)

            anchor = flow_generator.generate_story_style_anchor(d, "Título prueba", "G1")
            self.assertIsNotNone(anchor)
            self.assertTrue(anchor.exists())
            self.assertEqual(anchor.name, "FLOW_STYLE_ANCHOR.jpg")

            fake_input = mock.MagicMock()
            fake_input.count = mock.AsyncMock(return_value=1)
            fake_input.set_input_files = mock.AsyncMock()
            fake_page = mock.MagicMock()
            fake_locator = mock.MagicMock()
            fake_locator.first = fake_input
            fake_page.locator = mock.MagicMock(return_value=fake_locator)

            with mock.patch("asyncio.sleep", new=mock.AsyncMock()):
                attached = flow_generator.asyncio.run(flow_generator.attach_reference_image_to_flow(fake_page, anchor))
            self.assertTrue(attached)
            fake_input.set_input_files.assert_awaited_once_with(str(anchor))

    def test_remotion_master_timeline_props_and_kinetic_caption_bursts(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            shots_dir = d / "shots"
            shots_dir.mkdir()
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                            "color=s=64x96:r=24:d=2", str(shots_dir / "SH02.mp4")], check=True)
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                            "sine=d=4", "-b:a", "128k", str(shots_dir / "SH04.mp4")], check=True)
            self.assertLess((shots_dir / "SH02.mp4").stat().st_size, 25_000)
            self.assertGreater((shots_dir / "SH04.mp4").stat().st_size, 25_000)

            wb_file = d / "WORD_BOUNDARIES.json"
            wb_file.write_text(json.dumps([
                {"text": "FAA", "start": 0.15, "end": 0.45},
                {"text": "confirma", "start": 0.48, "end": 0.92},
                {"text": "emergencia.", "start": 0.95, "end": 1.48},
                {"text": "Doce", "start": 1.85, "end": 2.20},
                {"text": "segundos", "start": 2.22, "end": 2.75},
                {"text": "clave.", "start": 2.78, "end": 3.25},
            ]), encoding="utf-8")

            bursts = ensamblador_final.build_kinetic_caption_bursts(
                "FAA confirma emergencia. Doce segundos clave.",
                total_duration=16.0,
                word_boundaries_file=wb_file,
            )
            self.assertEqual(len(bursts), 2)
            self.assertEqual(bursts[0]["words"][0]["tone"], "cyan")    # FAA
            self.assertEqual(bursts[0]["words"][2]["tone"], "yellow")  # emergencia
            self.assertEqual(bursts[1]["words"][0]["tone"], "yellow")  # Doce

            shots_by_id = {
                "SH01": (0, {"id": "SH01", "render_mode": "infographic", "type": "Mapa Editorial 2.5D"}),
                "SH02": (1, {"id": "SH02", "render_mode": "flow", "type": "Cabina", "action": "Piloto en cabina"}),
                "SH04": (3, {"id": "SH04", "render_mode": "flow", "type": "Exterior", "action": "Viraje sobre nubes"}),
                "SH13": (12, {"id": "SH13", "render_mode": "infographic", "type": "Cierre Documental"}),
            }
            aligned_beats = [
                {"beat_id": "B01", "shot_id": "SH01", "start_sec": 0.0, "end_sec": 3.0, "duration_sec": 3.0, "transition_in": "cut", "act": 1, "text": "Inicio"},
                {"beat_id": "B02", "shot_id": "SH02", "start_sec": 3.0, "end_sec": 7.2, "duration_sec": 4.2, "transition_in": "cut", "act": 1, "text": "En cabina"},
                {"beat_id": "B03", "shot_id": "SH04", "start_sec": 7.2, "end_sec": 12.0, "duration_sec": 4.8, "transition_in": "dissolve", "variant": "punch_in", "act": 2, "text": "Viraje preventivo"},
                {"beat_id": "B04", "shot_id": "SH13", "start_sec": 12.0, "end_sec": 16.0, "duration_sec": 4.0, "transition_in": "dissolve", "act": 4, "text": "Conclusión final"},
            ]

            master_props = ensamblador_final.build_remotion_master_timeline_props(
                aligned_beats=aligned_beats,
                shots_by_id=shots_by_id,
                shots_dir=shots_dir,
                total_dur=16.0,
                genre="G1_AVIACION",
                title="Desvío preventivo en ruta",
                source_name="AeroTime",
                story_metrics={"origin": {"name": "MADRID", "code": "MAD", "lon": -3.7, "lat": 40.4}, "has_geo": True},
                caption_bursts=bursts,
                fps=24,
            )

            self.assertEqual(master_props["durationInFrames"], 384)
            self.assertEqual(len(master_props["beats"]), 4)
            self.assertEqual(master_props["beats"][0]["renderKind"], "remotion_graphic")
            self.assertEqual(master_props["beats"][0]["compositionId"], "Editorial25DMap")
            self.assertEqual(master_props["beats"][1]["renderKind"], "flow_video")
            self.assertEqual(master_props["beats"][1]["rawDurationSec"], 2.0)
            self.assertTrue(master_props["beats"][1]["mediaUrl"].startswith("__LOCAL_MEDIA__:"))
            self.assertEqual(master_props["beats"][2]["renderKind"], "editorial_story")
            self.assertEqual(master_props["beats"][2]["compositionId"], "Editorial25DStoryBeat")
            self.assertTrue(master_props["beats"][2]["punchIn"])
            self.assertEqual(master_props["beats"][3]["compositionId"], "Editorial25DOutro")
            self.assertIsNone(master_props["sourceBadge"])
            self.assertEqual(master_props["floatingFacts"], [])


class TestEdutainment3DNpcUpgrade(unittest.TestCase):
    def test_invalid_history_is_reported_and_preserved(self):
        import edutainment_researcher as research
        with tempfile.TemporaryDirectory() as tmp:
            history = Path(tmp) / "temas.json"
            for content in ('{"produced":[', '{"produced":null}'):
                history.write_text(content)
                with self.assertRaisesRegex(ValueError, "istorial"):
                    research.load_used_topics(history, Path(tmp) / "entregas")
                with self.assertRaisesRegex(ValueError, "istorial"):
                    research.register_used_topic({"topic_id": "nuevo"}, history)
                self.assertEqual(history.read_text(), content)

    def test_concurrent_history_updates_keep_each_topic_once(self):
        import edutainment_researcher as research
        from concurrent.futures import ThreadPoolExecutor
        with tempfile.TemporaryDirectory() as tmp:
            history = Path(tmp) / "temas.json"
            history.write_text('{"produced":[],"version":1}')
            ids = [f"tema_{i}" for i in range(12)]
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(lambda tid: research.register_used_topic({"topic_id": tid}, history), ids * 2))
            saved = json.loads(history.read_text())
            self.assertEqual(saved["version"], 1)
            self.assertCountEqual((row["topic_id"] for row in saved["produced"]), ids)

    def test_failed_history_write_leaves_previous_generation_readable(self):
        import edutainment_researcher as research
        with tempfile.TemporaryDirectory() as tmp:
            history = Path(tmp) / "temas.json"
            research.register_used_topic({"topic_id": "primero"}, history)
            with mock.patch.object(research.os, "replace", side_effect=OSError("disco lleno")), \
                 self.assertRaises(OSError):
                research.register_used_topic({"topic_id": "segundo"}, history)
            self.assertEqual(research.load_used_topics(history, Path(tmp) / "entregas")["used_ids"], {"primero"})

    def test_verified_curiosity_selection_and_anti_repetition(self):
        import edutainment_researcher

        with tempfile.TemporaryDirectory() as tmp:
            hist_file = Path(tmp) / "historial_temas.json"
            entregas_tmp = Path(tmp) / "entregas"
            entregas_tmp.mkdir()

            first = edutainment_researcher.select_verified_curiosity(
                genre_or_slot="E1",
                rank_index=0,
                fetch_remote=False,
                history_path=hist_file,
                entregas_dir=entregas_tmp,
            )
            self.assertEqual(first["content_mode"], "edutainment_3d_npc")
            self.assertEqual(first["pillar"], "E1_CIENCIA_CUERPO")
            self.assertTrue(first["extracted_numbers"])

            edutainment_researcher.register_used_topic(first, history_path=hist_file)
            second = edutainment_researcher.select_verified_curiosity(
                genre_or_slot="E1",
                rank_index=0,
                fetch_remote=False,
                history_path=hist_file,
                entregas_dir=entregas_tmp,
            )
            self.assertNotEqual(first["topic_id"], second["topic_id"])
            self.assertNotEqual(first["title"], second["title"])

    @mock.patch("scholar_researcher.scholar_key", lambda: "")
    def test_manual_topic_research_fetches_wikipedia_facts_mocked(self):
        import io
        import edutainment_researcher

        search_payload = json.dumps({
            "query": {"search": [{"title": "Nitrógeno líquido"}]}
        }).encode("utf-8")
        extract_payload = json.dumps({
            "query": {
                "pages": {
                    "12345": {
                        "pageid": 12345,
                        "title": "Nitrógeno líquido",
                        "extract": (
                            "El nitrógeno líquido hierve a menos 196 grados Celsius a presión atmosférica y se expande "
                            "casi 700 veces su volumen al pasar a gas, provocando el efecto Leidenfrost sobre superficies calientes."
                        ),
                    }
                }
            }
        }).encode("utf-8")

        with mock.patch("urllib.request.urlopen", side_effect=[io.BytesIO(search_payload), io.BytesIO(extract_payload)]):
            manual_item = edutainment_researcher.research_manual_curiosity(
                "¿Qué pasa si tocas nitrógeno líquido por un segundo?",
                pillar_hint="E1",
                fetch_remote=True,
            )

        import urllib.parse
        self.assertEqual(manual_item["content_mode"], "edutainment_3d_npc")
        self.assertIn("Nitrógeno_líquido", urllib.parse.unquote(manual_item["link"]))
        self.assertTrue(any("196" in n or "700" in n for n in manual_item["extracted_numbers"]))

    def test_clean_3d_cinema_storyboard_timeline_soundtrack_and_cover(self):
        import edutainment_researcher

        item = edutainment_researcher.select_verified_curiosity(
            genre_or_slot="E4",
            rank_index=0,
            fetch_remote=False,
        )
        # Modo explícito Clean 3D Cinema sigue funcionando al 100% como respaldo/opción
        item_clean3d = dict(item, visual_style="clean_3d_cinema")
        with mock.patch.object(
            pipeline_autonomo,
            "generate_edutainment_3d_script",
            return_value=(
                "En el segundo exacto en que desciendes once mil metros todo cambia. "
                "La presión alcanza mil ochenta y seis bares sobre el casco. "
                "La luz solar desaparece a los mil metros de profundidad. "
                "Las células abisales usan moléculas especiales para resistir el peso. "
                "Ese diseño biológico mantiene la vida en la oscuridad total."
            ),
        ), mock.patch.object(pipeline_autonomo, "build_dynamic_3d_npc_visuals", return_value=None):
            sb = pipeline_autonomo.generate_monetizable_storyboard(item_clean3d)

        self.assertEqual(sb["content_mode"], "edutainment_3d_npc")
        self.assertEqual(sb["visual_style"], "clean_3d_cinema")
        self.assertEqual(sb["genre_canonical"], "E4_ESPACIO_PARADOJAS")
        # SH01 es gancho 3D inmediato en Flow y hay 9 Flow + 4 escenas 3D nativas Remotion
        self.assertEqual(sb["shots"][0]["id"], "SH01")
        self.assertEqual(sb["shots"][0]["render_mode"], "flow")
        modes = [s["render_mode"] for s in sb["shots"]]
        self.assertEqual(modes.count("flow"), 9)
        self.assertEqual(modes.count("infographic"), 4)
        self.assertTrue(all(s["remotion_composition"] == "Edutainment3DNpcStage" for s in sb["shots"]))
        self.assertFalse(any(b.get("sfx_cue") in ("paper", "highlighter") for b in sb["beats"]))

        # Soundtrack por pilar E1..E4
        self.assertEqual(audio_generator._resolve_genre_soundtrack_key("E1_CIENCIA_CUERPO"), "G1_AVIACION")
        self.assertEqual(audio_generator._resolve_genre_soundtrack_key("E2_HISTORIA_SUPERVIVENCIA"), "G2_CIBERATAQUES")
        self.assertEqual(audio_generator._resolve_genre_soundtrack_key("E3_INGENIERIA_MENTE"), "G3_IA_HARDWARE")
        self.assertEqual(audio_generator._resolve_genre_soundtrack_key("E4_ESPACIO_PARADOJAS"), "G4_ESPACIO")

        # Timeline Remotion Clean 3D Cinema sin clips Flow -> usa Edutainment3DNpcStage (cero Editorial25DStoryBeat)
        with tempfile.TemporaryDirectory() as tmp:
            shots_dir = Path(tmp) / "shots"
            shots_dir.mkdir()
            shots_by_id = {s["id"]: (i, s) for i, s in enumerate(sb["shots"])}
            aligned = ensamblador_final.align_beats_to_audio(sb["beats"], [], [], 20.0, script=sb["script"])
            m_props = ensamblador_final.build_remotion_master_timeline_props(
                aligned_beats=aligned,
                shots_by_id=shots_by_id,
                shots_dir=shots_dir,
                total_dur=20.0,
                genre="E4_ESPACIO_PARADOJAS",
                title=sb["title"],
                source_name=sb["source"],
                story_metrics=sb["story_metrics"],
                caption_bursts=[],
                fps=24,
            )
            self.assertEqual(m_props["visualStyle"], "clean_3d_cinema")
            self.assertTrue(all(b["renderKind"] == "npc_3d_stage" for b in m_props["beats"]))
            self.assertTrue(all(b["compositionId"] == "Edutainment3DNpcStage" for b in m_props["beats"]))
            self.assertIsNone(m_props["sourceBadge"])
            self.assertEqual(m_props["floatingFacts"], [])

        # Hashtags y copy de Edutainment 3D sin jerga de última hora
        tags = generador_portada.generate_tiktok_hashtags("E1_CIENCIA_CUERPO", item["title"], item["source_name"])
        self.assertIn("#animacion3d", tags["hashtags"])
        self.assertIn("#curiosidades", tags["hashtags"])
        self.assertNotIn("última hora", tags["tiktok_caption"].lower())


class TestBlockyScholarAndFeynmanUpgrade(unittest.TestCase):
    @mock.patch("scholar_researcher.scholar_key", lambda: "")
    def test_scholar_dossier_reconstructs_openalex_and_formats_brick_plaque(self):
        import scholar_researcher

        fake_openalex = {
            "results": [
                {
                    "title": "Sleep starts and hypnic jerks at sleep onset",
                    "abstract_inverted_index": {
                        "Around": [0],
                        "70%": [1],
                        "of": [2],
                        "healthy": [3],
                        "adults": [4],
                        "experience": [5],
                        "sudden": [6],
                        "myoclonic": [7],
                        "twitches": [8],
                        "during": [9],
                        "stage": [10],
                        "1": [11],
                        "sleep": [12],
                        "onset": [13],
                        "measured": [14],
                        "in": [15],
                        "milliseconds.": [16],
                    },
                    "publication_year": 2023,
                    "cited_by_count": 148,
                    "doi": "https://doi.org/10.1093/sleep/zsad001",
                    "primary_location": {"source": {"display_name": "Mayo Clinic Proceedings"}},
                    "authorships": [{"institutions": [{"display_name": "Mayo Clinic"}]}],
                }
            ]
        }
        with mock.patch.object(
            scholar_researcher,
            "_http_get_json",
            side_effect=[fake_openalex, {"resultList": {"result": []}}, {"data": []}],
        ):
            dossier = scholar_researcher.fetch_scholar_dossier(
                topic_title="¿Por qué sientes que te caes al vacío justo cuando te estás quedando dormido?",
                topic_id="e1_caida_al_dormir_hipnico",
                wiki_en="Hypnic_jerk",
                fallback_authority="Mayo Clinic",
                fetch_remote=True,
            )

        self.assertGreaterEqual(dossier["papers_count"], 1)
        self.assertEqual(dossier["brick_plaque"], "MAYO CLINIC · 2023")
        self.assertIn("70%", dossier["combined_academic_context"])
        self.assertIn("doi.org/10.1093", dossier["top_paper"]["url"])

    def test_blocky_scholar_default_routing_semantic_beats_and_2word_captions(self):
        import edutainment_researcher
        import editorial_director

        with tempfile.TemporaryDirectory() as iso_tmp:
            item = edutainment_researcher.select_verified_curiosity(
                genre_or_slot="E1",
                rank_index=0,
                fetch_remote=False,
                history_path=Path(iso_tmp) / "historial.json",
                entregas_dir=Path(iso_tmp) / "entregas_vacias",
            )
        self.assertEqual(item["visual_style"], "blocky_scholar_cinema")
        self.assertTrue(any("60%" in n or "70%" in n for n in item["extracted_numbers"]))

        # Bloqueo semántico 1:1 (Gelo + Sikelpa + Chetito + Shirusekaii + Martin Detective)
        p_hook = editorial_director.infer_blocky_scholar_stage_props(
            beat_text="Llevas doscientas sesenta y cuatro horas despierto sin cerrar los ojos.",
            beat_idx=0,
            total_beats=12,
            genre="E1_CIENCIA_CUERPO",
            title="¿Qué pasa si no duermes?",
            brick_plaque="STANFORD · 1964",
        )
        self.assertEqual(p_hook["costume"], "sleep_subject")
        self.assertEqual(p_hook["worldKind"], "night_dream")
        self.assertEqual(p_hook["propKind"], "alarm_clock")
        self.assertEqual(p_hook["overheadBadge"], "")
        self.assertEqual(p_hook["brickPlaque"], "")
        self.assertEqual(p_hook["skyCallout"], "")

        p_cutaway = editorial_director.infer_blocky_scholar_stage_props(
            beat_text="Por dentro tu cerebro apaga sus focos por turnos para no quemarse.",
            beat_idx=3,
            total_beats=12,
            genre="E1_CIENCIA_CUERPO",
            title="¿Qué pasa si no duermes?",
            brick_plaque="STANFORD · 1964",
        )
        self.assertEqual(p_cutaway["worldKind"], "cutaway_toybox")
        self.assertEqual(p_cutaway["cutawayKind"], "brain_bulbs")
        self.assertEqual(p_cutaway["skyCallout"], "")
        self.assertEqual(p_cutaway["brickPlaque"], "")
        self.assertEqual(p_cutaway["overheadBadge"], "")

        with mock.patch.object(
            pipeline_autonomo,
            "generate_edutainment_3d_script",
            return_value=(
                "Sientes que te caes al vacío justo cuando te estás quedando dormido. "
                "El setenta por ciento de las personas vive este susto en la cama. "
                "Por dentro tu cerebro cree que resbalas y lanza una chispa eléctrica. "
                "Así tus piernas saltan de golpe para protegerte aunque estés seguro."
            ),
        ), mock.patch.object(pipeline_autonomo, "build_dynamic_3d_npc_visuals", return_value=None):
            sb = pipeline_autonomo.generate_monetizable_storyboard(item)

        self.assertEqual(sb["visual_style"], "blocky_scholar_cinema")
        self.assertTrue(all(s["render_mode"] == "remotion" for s in sb["shots"]))
        self.assertTrue(all(s["remotion_composition"] == "BlockyScholarStage" for s in sb["shots"]))
        with tempfile.TemporaryDirectory() as tmp:
            shots_dir = Path(tmp) / "shots"
            shots_dir.mkdir()
            shots_by_id = {s["id"]: (i, s) for i, s in enumerate(sb["shots"])}
            aligned = ensamblador_final.align_beats_to_audio(sb["beats"], [], [], 16.0, script=sb["script"])
            bursts = ensamblador_final.build_kinetic_caption_bursts(
                sb["script"],
                16.0,
                max_words_per_burst=2,
            )
            self.assertTrue(bursts)
            self.assertTrue(all(len(b["words"]) <= 2 for b in bursts))

            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                            "color=s=64x96:r=24:d=2", str(shots_dir / f"{aligned[0]['shot_id']}.mp4")], check=True)
            m_props = ensamblador_final.build_remotion_master_timeline_props(
                aligned_beats=aligned,
                shots_by_id=shots_by_id,
                shots_dir=shots_dir,
                total_dur=16.0,
                genre="E1_CIENCIA_CUERPO",
                title=sb["title"],
                source_name=sb["source"],
                story_metrics=sb["story_metrics"],
                caption_bursts=bursts,
                fps=24,
            )
            self.assertEqual(m_props["visualStyle"], "blocky_scholar_cinema")
            self.assertTrue(all(b["renderKind"] == "blocky_scholar_stage" for b in m_props["beats"]))
            self.assertTrue(all(b["compositionId"] == "BlockyScholarStage" for b in m_props["beats"]))

    def test_educational_cover_preserves_reviewed_title(self):
        title = "¿Cómo se protege la pared del estómago durante la digestión?"
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test"}), mock.patch("urllib.request.urlopen") as request:
            lines = generador_portada.extract_cover_headline(title, "E1_CIENCIA_CUERPO")
        self.assertEqual(" ".join(text for text, _ in lines), title.upper())
        request.assert_not_called()

    def test_journal_badge_preserves_publication(self):
        from scholar_researcher import _shorten_authority_for_brick
        paper = {"journal": "Neuroscience Letters", "year": 2020}
        self.assertTrue(_shorten_authority_for_brick(paper, "Science").startswith("NEUROSCIENCE"))
        self.assertEqual(_shorten_authority_for_brick({"journal": "Nature Aging"}), "NATURE AGING")

    def test_rejected_render_cannot_reuse_previous_episode(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "master.mp4"
            out.write_bytes(b"a" * 20000)
            with mock.patch.object(remotion_renderer, "is_remotion_available", return_value=True), mock.patch(
                "subprocess.run", return_value=mock.Mock(stdout="", returncode=1)
            ):
                result = remotion_renderer.render_remotion_batch([{"outputLocation": str(out), "compositionId": "TikTokRadarMaster"}])
            self.assertIsNone(result[str(out)])
            self.assertEqual(out.read_bytes(), b"a" * 20000)

    def test_gastric_scene_and_narration_agree(self):
        import edutainment_researcher as research
        import editorial_director as director
        import scholar_researcher as scholar
        seed = next(s for s in research.CURATED_VERIFIED_TOPICS if s.get("reviewed_script"))
        item = research._build_verified_edutainment_item(seed, fetch_remote=False)
        narration = scholar.generate_feynman_sikelpa_script(item)
        self.assertNotRegex(narration.lower(), r"metal|acero|tornillo|derretir")
        beats = director.build_narrative_beat_sheet(narration, [], news=item)
        self.assertEqual(" ".join(b["text"] for b in beats), narration)
        scenes = director.build_blocky_scholar_beat_sequence(beats, title=item["title"])
        self.assertEqual({s["cutawayKind"] for s in scenes}, {"none", "gastric_mixing", "gastric_barrier", "gastric_proteins", "gastric_gradient"})
        self.assertTrue(all(s["worldKind"] in ("cutaway_toybox", "kitchen_diner") for s in scenes))
        self.assertTrue(all(s["cutawayKind"] == "gastric_gradient" for b,s in zip(beats,scenes) if "bicarbonato" in b["text"]))
        self.assertGreater(len({s["costume"] for s in scenes}), 1)

    def test_whisper_script_alignment_prosodic_chunks_and_multiworld_choreography(self):
        import editorial_director

        # 1. Alineación forzada 1:1 de Whisper expandiendo números ("11" -> "once") sin perder conteo
        script_words = ["En", "este", "experimento", "aguantó", "once", "días", "enteros."]
        whisper_words = [
            {"text": "En", "start": 0.0, "end": 0.10},
            {"text": "este", "start": 0.10, "end": 0.28},
            {"text": "experimento", "start": 0.28, "end": 0.74},
            {"text": "aguanto", "start": 0.74, "end": 1.12},
            {"text": "11", "start": 1.12, "end": 1.52},
            {"text": "dias", "start": 1.52, "end": 1.80},
            {"text": "enteros.", "start": 1.80, "end": 2.25},
        ]
        aligned_w = audio_generator.align_whisper_words_to_script(whisper_words, script_words, 2.40)
        self.assertEqual(len(aligned_w), len(script_words))
        self.assertEqual(aligned_w[4]["text"], "once")
        self.assertAlmostEqual(aligned_w[4]["start"], 1.12, places=2)
        self.assertAlmostEqual(aligned_w[-1]["end"], 2.25, places=2)

        # 2. Prosodia española: nunca colgar preposiciones al final ("SOLAS DE")
        chunks = ensamblador_final._split_words_into_chunks(
            "pueden apagarse solas de uno en uno mientras caminas.".split(),
            max_words=2,
        )
        joined = [" ".join(c).upper() for c in chunks]
        self.assertNotIn("SOLAS DE", joined)
        self.assertIn("DE UNO", joined)
        self.assertIn("EN UNO", joined)

        # 3. Coreografía multicámara y multi-escenario sin clones consecutivos
        sample_beats = [
            {"beat_id": "B01", "text": "En la Universidad de Stanford un joven inició este experimento real."},
            {"beat_id": "B02", "text": "A las cuarenta y ocho horas su cuerpo sufre apagones en la clínica."},
            {"beat_id": "B03", "text": "Las paredes de su cuarto empiezan a moverse solas con monstruos."},
            {"beat_id": "B04", "text": "Olvida por completo qué comió hace cinco minutos en la cocina."},
            {"beat_id": "B05", "text": "Si abrimos la cabeza como juguete de bloques vemos qué ocurre."},
            {"beat_id": "B06", "text": "Una manguera de agua interna activa el sistema de limpieza para barrer basura tóxica."},
            {"beat_id": "B07", "text": "Los científicos en el laboratorio descubrieron algo increíble."},
            {"beat_id": "B08", "text": "Cierra los ojos hoy mismo y descansa."},
        ]
        seq = editorial_director.build_blocky_scholar_beat_sequence(
            sample_beats,
            genre="E1_CIENCIA_CUERPO",
            title="¿Qué pasa si pasas 11 días sin dormir?",
            brick_plaque="STANFORD · 1964",
        )
        self.assertEqual(len(seq), len(sample_beats))
        self.assertEqual(seq[0]["worldKind"], "university_campus")
        self.assertEqual(seq[2]["worldKind"], "cozy_bedroom")
        self.assertFalse(seq[2]["hallucinationMode"])
        self.assertEqual(seq[3]["worldKind"], "kitchen_diner")
        self.assertEqual(seq[4]["cutawayKind"], "brain_bulbs")
        self.assertEqual(seq[5]["cutawayKind"], "glymphatic_wash")
        self.assertEqual(seq[4]["worldKind"], seq[5]["worldKind"])
        self.assertTrue(all(s["dramaLevel"] == "calm" for s in seq))
        self.assertEqual(seq[-1]["dramaLevel"], "calm")

    def test_video_master_strips_all_top_codes_and_model_labels(self):
        import editorial_director

        gastric_props = editorial_director.infer_blocky_scholar_stage_props(
            beat_text="Los músculos del estómago mezclan la comida con el jugo gástrico.",
            beat_idx=0,
            total_beats=14,
            genre="E1_CIENCIA_CUERPO",
            title="¿Cómo se protege la pared del estómago durante la digestión?",
            brick_plaque="PMID 15591243",
        )
        self.assertEqual(gastric_props["cutawayKind"], "gastric_mixing")
        self.assertEqual(gastric_props["brickPlaque"], "")
        self.assertEqual(gastric_props["skyCallout"], "")
        self.assertEqual(gastric_props["overheadBadge"], "")

        stage_src = (TOOLS_DIR.parent / "motion_engine" / "src" / "BlockyScholarStage.tsx").read_text(encoding="utf-8")
        master_src = (TOOLS_DIR.parent / "motion_engine" / "src" / "TikTokRadarMaster.tsx").read_text(encoding="utf-8")
        self.assertNotIn("Modelo ·", stage_src)
        self.assertNotIn("<CleanVerifiedBadge", master_src)
        self.assertNotIn("<EditorialSourceBadge", master_src)
        self.assertNotIn("<FloatingFactOverlay", master_src)


class TestAutonomousResilienceAndSelfHealing(unittest.TestCase):
    def test_all_curated_topics_have_scholar_queries_and_full_reference_pack(self):
        import edutainment_researcher as research
        import scholar_researcher as scholar

        missing = [
            seed["topic_id"]
            for seed in research.CURATED_VERIFIED_TOPICS
            if seed["topic_id"] not in scholar.TOPIC_SCHOLAR_QUERIES
        ]
        self.assertEqual(missing, [])

        spacesuit_seed = next(
            s for s in research.CURATED_VERIFIED_TOPICS if s["topic_id"] == "e3_traje_espacial_vacio_15s"
        )
        item = research._build_verified_edutainment_item(spacesuit_seed, fetch_remote=False)
        ref_pack = scholar.build_verified_reference_pack(item)
        self.assertIn("14 capas", ref_pack)
        self.assertIn("Houston", ref_pack)

    def test_feynman_script_self_repairs_audit_feedback_and_supports_editorial_notes(self):
        import edutainment_researcher as research
        import scholar_researcher as scholar

        spacesuit_seed = next(
            s for s in research.CURATED_VERIFIED_TOPICS if s["topic_id"] == "e3_traje_espacial_vacio_15s"
        )
        item = research._build_verified_edutainment_item(spacesuit_seed, fetch_remote=False)
        draft_1 = " ".join(["palabra"] * 222)
        repaired = " ".join(["verificada"] * 305)

        calls = []

        def fake_req(model, prompt, api_key):
            calls.append((model, prompt))
            if len(calls) == 1:
                return draft_1
            if len(calls) == 2:
                return "REVISAR: Quitar afirmación no presente en las referencias."
            if len(calls) == 3:
                self.assertIn("Quitar afirmación no presente", prompt)
                return repaired
            return "RESPALDADO."

        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
             mock.patch.object(scholar, "_request_script_text", side_effect=fake_req):
            result = scholar.generate_feynman_sikelpa_script(item, pillar_key="E3_INGENIERIA_MENTE")

        self.assertEqual(result, repaired)
        self.assertEqual(len(calls), 4)
        self.assertEqual(calls[0][0], calls[2][0])

        # Si el usuario envía notas editoriales complementarias sobre un tema con reviewed_script, genera versión nueva
        pompeii_seed = next(
            s for s in research.CURATED_VERIFIED_TOPICS if s["topic_id"] == "e2_pompeya_18_horas_vesubio"
        )
        item_custom = research._build_verified_edutainment_item(
            pompeii_seed,
            fetch_remote=False,
            editorial_notes="Explicar en qué continente e Italia quedaba Pompeya y el contexto previo.",
        )
        self.assertEqual(item_custom["reviewed_script"], "")
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
             mock.patch.object(
                 scholar,
                 "_request_script_text",
                 side_effect=[repaired, "RESPALDADO"],
             ) as m_notes:
            out_notes = scholar.generate_feynman_sikelpa_script(item_custom, pillar_key="E2_HISTORIA_SUPERVIVENCIA")
        self.assertEqual(out_notes, repaired)
        self.assertIn("continente", m_notes.call_args_list[0].args[1])

    def test_run_pipeline_auto_fails_over_to_next_verified_candidate_on_script_error(self):
        import scholar_researcher as scholar

        with tempfile.TemporaryDirectory() as tmp:
            entregas_tmp = Path(tmp) / "entregas"
            entregas_tmp.mkdir()
            calls = {"sb": 0}

            def fake_select(genre_or_slot=None, rank_index=0, **kwargs):
                return {
                    "content_mode": "edutainment_3d_npc",
                    "visual_style": "blocky_scholar_cinema",
                    "pillar": "E3_INGENIERIA_MENTE",
                    "genre": "E3_INGENIERIA_MENTE",
                    "genre_label": "⚙️ INGENIERÍA EXTREMA",
                    "topic_id": f"cand_{rank_index}",
                    "title": f"Pregunta candidata {rank_index}",
                    "source_name": "NASA",
                    "link": "https://example.org",
                    "summary": "Datos verificados.",
                }

            def fake_sb(news):
                calls["sb"] += 1
                if news["topic_id"] == "cand_0":
                    raise scholar.ScriptReviewError("Fallo simulado en cand_0")
                return {
                    "content_mode": "edutainment_3d_npc",
                    "visual_style": "blocky_scholar_cinema",
                    "topic_id": news["topic_id"],
                    "title": news["title"],
                    "source": "NASA",
                    "link": "https://example.org",
                    "genre_canonical": "E3_INGENIERIA_MENTE",
                    "script": "Uno dos tres cuatro.",
                    "word_count": 4,
                    "est_duration": 61.5,
                    "shots": [],
                    "beats": [],
                }

            async def fake_vo(script, out_p, voice=None, *, compact, require_puck):
                self.assertFalse(compact)
                out_p.write_bytes(b"mp3")
                return 61.5

            with mock.patch.object(pipeline_autonomo, "ENTREGAS_DIR", entregas_tmp), \
                 mock.patch.object(pipeline_autonomo, "select_verified_curiosity", side_effect=fake_select), \
                 mock.patch.object(pipeline_autonomo, "generate_monetizable_storyboard", side_effect=fake_sb), \
                 mock.patch.object(pipeline_autonomo, "synthesize_voiceover", side_effect=fake_vo):
                out_dir = pipeline_autonomo.run_pipeline("AUTO", rank_index=0, register_topic=False)

            self.assertEqual(calls["sb"], 2)
            meta = json.loads((out_dir / "metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["topic_id"], "cand_1")

    def test_send_whatsapp_delivery_retries_and_distinguishes_attachment_from_text_fallback(self):
        from visual_originality import MASTER, digest

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "PORTADA_TIKTOK_916.jpg").write_bytes(b"jpg")
            (d / "NOTICIERO_FINAL_62S.mp4").write_bytes(b"x" * 1_200_000)
            hashes = {"sha256_master": digest(d / MASTER), "sha256_portada": digest(d / "PORTADA_TIKTOK_916.jpg")}
            news_meta = {"beats": [{"shot_id": "SH01"}]}
            news_review = {**hashes, "modalidad": "noticia", "firma_editorial": "revision",
                           "recomendacion": "conservar", "repeticiones": [], "portada_legible": True,
                           "planos": [{"id": "SH01", "visible": True}]}
            (d / "metadata.json").write_text(json.dumps(news_meta))
            (d / "REVISION_VISUAL.json").write_text(json.dumps(news_review))
            (d / "QC_AUDIT_REPORT.json").write_text(
                json.dumps({"verdict": "PASS", "score": 100, "errors": [], **hashes}),
                encoding="utf-8",
            )

            (d / "WHATSAPP_PENDIENTE").touch()
            receipt = {"success": True, "deliveryDir": str(d.resolve()), "messageId": "mp4-prueba",
                       "ack": 1, "portada_messageId": "imagen-prueba", "portada_ack": 1, **hashes}

            class OkResp:
                status = 200
                def __init__(self, payload=receipt): self.payload = payload
                def read(self): return json.dumps(self.payload).encode()
                def __enter__(self): return self
                def __exit__(self, *a): return False

            for changes in ({"ack": 0}, {"ack": True}, {"sha256_master": "otro"}, {"sha256_portada": "otra"},
                            {"portada_ack": 0}, {"portada_messageId": ""},
                            {"messageId": ""}, {"deliveryDir": "/otro"}, {"success": False}):
                with self.subTest(changes=changes), mock.patch("urllib.request.urlopen", return_value=OkResp({**receipt, **changes})):
                    self.assertFalse(whatsapp_monitor.send_whatsapp_delivery(d, max_retries=1, send_text_fallback=False))
                    self.assertFalse((d / "WHATSAPP_RECIBO.json").exists())

            # 1) Falla transitoria en intento 1, éxito en intento 2 -> True sin fallback de texto
            with mock.patch("urllib.request.urlopen", side_effect=[urllib.error.URLError("detached"), OkResp()]) as m_open, \
                 mock.patch.object(whatsapp_monitor, "send_whatsapp") as m_txt:
                ok = whatsapp_monitor.send_whatsapp_delivery(d, max_retries=2, retry_delay=0.0)
            self.assertTrue(ok)
            self.assertEqual(m_open.call_count, 2)
            m_txt.assert_not_called()
            saved = json.loads((d / "WHATSAPP_RECIBO.json").read_text())
            self.assertEqual(saved["messageId"], receipt["messageId"])
            self.assertEqual(saved["sha256_master"], receipt["sha256_master"])
            self.assertNotIn("target", saved)

            # Una caída entre guardar el recibo y retirar el pendiente no duplica el documento.
            with mock.patch("urllib.request.urlopen") as http:
                self.assertTrue(whatsapp_monitor.send_whatsapp_delivery(d))
                http.assert_not_called()

            cover_path = d / "PORTADA_TIKTOK_916.jpg"
            cover_path.write_bytes(b"otra portada")
            with mock.patch("urllib.request.urlopen") as http:
                self.assertFalse(whatsapp_monitor.send_whatsapp_delivery(d))
                cover_path.unlink()
                self.assertFalse(whatsapp_monitor.send_whatsapp_delivery(d))
                self.assertFalse(cover_path.exists())
                http.assert_not_called()
            cover_path.write_bytes(b"jpg")
            # Un recibo anterior tampoco aprueba una serie con planos de otro montaje.
            (d / "metadata.json").write_text(json.dumps({"serie": "ingenieria", "beats": [{"shot_id": "SH01"}]}))
            visual = {"recomendacion": "conservar", "repeticiones": [], "portada_legible": True, **hashes}
            with mock.patch("urllib.request.urlopen") as http:
                for shot_id, approved in (("SH02", False), ("SH01", True)):
                    (d / "REVISION_VISUAL.json").write_text(json.dumps({
                        **visual, "planos": [{"id": shot_id, "visible": True}],
                    }))
                    self.assertEqual(whatsapp_monitor.send_whatsapp_delivery(d), approved)
                http.assert_not_called()
            meta = {"serie":"ingenieria", "presenter":"Karlo", "setting":"Puerto",
                    "beats":[{"shot_id":"SH01"}], "shots":[{"id":"SH01","location":"Muelle"}]}
            (d / "REVISION_LOCAL.json").write_text(json.dumps({"estado":"conservar","sha256_master":hashes["sha256_master"]}))
            row = {"id":"SH01", "visible":True}
            for required, fields, allowed in (
                (False, {}, True), (True, {}, False), (False, {"lugar_visible":False}, False),
                (True, {"lugar_visible":True, "detalle_lugar":" "}, False),
                (True, {"lugar_visible":True, "detalle_lugar":"Bolardo del muelle"}, True),
            ):
                (d / "metadata.json").write_text(json.dumps({**meta, "revision_lugar_por_plano":required}))
                (d / "REVISION_VISUAL.json").write_text(json.dumps({
                    **visual, "firma_editorial":"revision", "apertura_con_accion":True, "escenario_reconocible":True,
                    "planos":[{**row, **fields}],
                }))
                self.assertEqual(whatsapp_monitor._reviewed_package_hashes(d) is not None, allowed)
            (d / "REVISION_LOCAL.json").unlink()
            (d / "metadata.json").write_text(json.dumps(news_meta))
            (d / "REVISION_VISUAL.json").write_text(json.dumps(news_review))
            receipt_path = d / "WHATSAPP_RECIBO.json"
            for invalid in ("{", "null", json.dumps({**saved, "ack": True}),
                            json.dumps({k: saved[k] for k in ("sha256_master","messageId","ack")}),
                            json.dumps({**saved, "messageId": " "}),
                            json.dumps({**saved, "sha256_master": "otro-video"})):
                receipt_path.write_text(invalid)
                with self.subTest(invalid=invalid), mock.patch("urllib.request.urlopen", return_value=OkResp()) as http:
                    self.assertTrue(whatsapp_monitor.send_whatsapp_delivery(d, max_retries=1))
                    http.assert_called_once()

            receipt_path.unlink()
            # 2) Fallo total en /send-delivery -> envía aviso honesto pero retorna False y monitor reintenta luego
            state = {"active_dir": None, "reported_shots": set(), "reported_final": False}
            with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")), \
                 mock.patch.object(whatsapp_monitor, "time") as m_time, \
                 mock.patch.object(whatsapp_monitor, "send_whatsapp", return_value=True) as m_txt2:
                m_time.sleep = lambda *_: None
                whatsapp_monitor.scan_delivery_state(d, state, notify=True)
            self.assertFalse(state["reported_final"])
            self.assertTrue(state["fallback_notified"])
            m_txt2.assert_called_once()

            # En el siguiente ciclo cuando el bot revive, entrega el adjunto y marca reported_final=True
            with mock.patch("urllib.request.urlopen", return_value=OkResp()):
                whatsapp_monitor.scan_delivery_state(d, state, notify=True)
            self.assertTrue(state["reported_final"])

    def test_production_lock_blocks_concurrent_run_and_writes_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_p = Path(tmp) / "prod.lock"
            status_p = Path(tmp) / "status.json"
            whatsapp_monitor.write_production_status({"state": "running", "phase": "1/3"}, status_path=status_p)
            loaded = whatsapp_monitor.read_production_status(status_path=status_p)
            self.assertEqual(loaded["state"], "running")

            with ejecutar_todo.acquire_production_lock(lock_path=lock_p, enabled=True):
                with self.assertRaises(ejecutar_todo.ProductionBusyError):
                    with ejecutar_todo.acquire_production_lock(lock_path=lock_p, enabled=True):
                        pass

    def test_scheduled_turn_waits_for_an_active_operation(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event

        with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=1) as pool:
            lock = Path(tmp) / "produccion.lock"
            waiting = Event()

            def scheduled_turn():
                with ejecutar_todo.acquire_production_lock(lock, wait=True):
                    return "iniciado"

            with mock.patch("builtins.print", side_effect=lambda *args, **kwargs: waiting.set()):
                with ejecutar_todo.acquire_production_lock(lock):
                    turn = pool.submit(scheduled_turn)
                    self.assertTrue(waiting.wait(timeout=5))
                    self.assertFalse(turn.done())
                self.assertEqual(turn.result(timeout=5), "iniciado")


if __name__ == "__main__":
    unittest.main(verbosity=2)
