import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import ejecutar_todo as runner
import news_radar
import pipeline_autonomo
import reintento_diseno as retry
from procesar_pedidos import next_command
from respaldo_masters import audit
from visual_originality import MASTER


class TurnosRadarTests(unittest.TestCase):
    def test_ciencia_uses_paradox_in_both_clis_and_keeps_rss_slot(self):
        def run_turn(argv):
            runner._run_production_unlocked(runner.parse_production_args(argv))

        for entry in (run_turn, pipeline_autonomo.main):
            for mode in ("auto", "edutainment_3d", "news_25d"):
                with (self.subTest(entry=entry.__name__, mode=mode), redirect_stdout(StringIO()),
                      patch.object(runner, "write_production_status"),
                      patch("edutainment_researcher.load_used_topics", return_value={}),
                      patch("serie_educativa.research", side_effect=RuntimeError("serie")) as research,
                      patch.object(news_radar, "ranked_news_candidates", side_effect=RuntimeError("rss")) as rss,
                      patch.object(news_radar, "get_top_news_by_genre", return_value=[])):
                    with self.assertRaisesRegex(RuntimeError, "rss" if mode == "news_25d" else "serie"):
                        entry(["--genre", "CIENCIA", "--mode", mode])
                    if mode == "news_25d":
                        rss.assert_called_once_with(("G3_IA_ROBOTICA", "G2_CIBERATAQUES_HACKERS", "G4_ESPACIO_CIENCIA"))
                    else:
                        self.assertEqual(research.call_args.args[0], "paradoja")

    def test_renderer_is_validated_and_saved_only_for_series(self):
        item = dict(title="Pregunta", source_name="Fuente", serie="paradoja")
        story = dict(title="Pregunta", source="Fuente", link="", script="Soy Karlo.", word_count=2, shots=[])
        with (tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()),
              patch.dict(os.environ), patch.object(pipeline_autonomo, "ENTREGAS_DIR", Path(tmp)),
              patch.object(pipeline_autonomo, "select_verified_curiosity", return_value=item),
              patch.object(pipeline_autonomo, "generate_monetizable_storyboard", return_value=story),
              patch("serie_educativa.research_card", return_value=""),
              patch.object(pipeline_autonomo, "synthesize_voiceover", return_value=63.) as voice,
              patch.object(pipeline_autonomo, "read_voice_profile", return_value={})):
            def metadata():
                folder = pipeline_autonomo.run_pipeline("E4", register_topic=False)
                return json.loads((folder / "metadata.json").read_text())

            os.environ["TIKTOK_MINIATURE_RENDERER"] = "desconocido"
            with self.assertRaisesRegex(ValueError, "TIKTOK_MINIATURE_RENDERER"):
                metadata()
            voice.assert_not_called()
            del os.environ["TIKTOK_MINIATURE_RENDERER"]
            self.assertEqual(metadata()["miniature_renderer"], "hybrid")
            for mode in ("hybrid", "egl", "remotion"):
                os.environ["TIKTOK_MINIATURE_RENDERER"] = mode
                self.assertEqual(metadata()["miniature_renderer"], mode)
            del item["serie"]
            self.assertNotIn("miniature_renderer", metadata())

    def test_empty_archive_is_healthy_only_without_orphans(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertTrue(audit(root))
            master = root / "entregas" / "uno" / MASTER
            master.parent.mkdir(parents=True)
            master.write_bytes(b"sin huella")
            self.assertFalse(audit(root))

    def test_failed_news_sources_stop_before_script_and_voice(self):
        with (patch.object(news_radar, "scan_all_sources", return_value=[]),
              patch.object(pipeline_autonomo, "generate_monetizable_storyboard") as script):
            self.assertEqual(news_radar.get_daily_4_genres(), {})
            with self.assertRaisesRegex(pipeline_autonomo.ScriptReviewError, "Sin artículo"):
                pipeline_autonomo.run_pipeline("G1",content_mode="news_25d")
            script.assert_not_called()
        candidate = dict(source_id="rss", link="https://ejemplo.org/articulo",title="Título")
        with (patch.object(news_radar, "get_top_news_by_genre", return_value=[candidate]),
              patch.object(pipeline_autonomo,"enrich_news_item",return_value=dict(
                  fetched_ok=False, receipt_quote="Título",article_text="Solo un resumen")),
              patch.object(pipeline_autonomo,"generate_monetizable_storyboard") as script):
            with self.assertRaisesRegex(pipeline_autonomo.ScriptReviewError,"Sin artículo"):
                pipeline_autonomo.run_pipeline("G1",content_mode="news_25d")
            script.assert_not_called()

    def test_lot_preserves_topic_notes_and_starting_rank(self):
        args = SimpleNamespace(all=False, count=2, genre="SLOT_1", rank=3, topic="Péndulo",
                               editorial_notes="Mostrar el reloj",skip_flow=False,no_whatsapp=True,
                               dir=None,mode="auto")
        with patch.object(runner,"produce_single_genre") as produce, redirect_stdout(StringIO()):
            runner._run_production_unlocked(args)
        self.assertEqual([call.kwargs["rank_index"] for call in produce.call_args_list],[3,4])
        for call in produce.call_args_list:
            self.assertEqual(call.kwargs["custom_topic"],args.topic)
            self.assertEqual(call.kwargs["editorial_notes"],args.editorial_notes)
            self.assertFalse(call.kwargs["send_whatsapp"])

    def test_only_due_original_design_is_resumed_and_attempts_are_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "voz.mp3").write_bytes(b"voz")
            (folder / "metadata.json").write_text(json.dumps(dict(serie="paradoja",script="Guion",audio_file="voz.mp3")))
            with patch.object(retry.time,"time",return_value=100):
                retry.schedule(folder,RuntimeError("diseño"),True)
                self.assertIsNone(retry.claim(folder))
            with patch.object(retry.time,"time",return_value=1000):
                (folder / "voz.mp3").write_bytes(b"otra")
                with self.assertRaisesRegex(ValueError,"identidad"): retry.claim(folder)
                self.assertFalse(retry.claim(folder))
                marker = folder / retry.MARKER
                marker.with_suffix(".revision").rename(marker)
                (folder / "voz.mp3").write_bytes(b"voz")
                self.assertTrue(retry.claim(folder)["enviar"])
                self.assertFalse(retry.due(folder))
            with patch.object(retry.time,"time",return_value=4600):
                self.assertEqual(retry.claim(folder)["intentos"],2)
            with patch.object(retry.time,"time",return_value=99999):
                self.assertFalse(retry.due(folder))
                self.assertIsNone(retry.claim(folder))

    def test_design_uses_same_episode_after_service_recovers(self):
        from reintento_diseno import SceneDesignError
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "metadata.json").write_text(json.dumps({"serie": "ingenieria", "title": "Ala"}))
            master = folder / MASTER
            with (patch.object(runner, "get_latest_delivery_dir", return_value=folder),
                  patch.object(runner, "assemble_final_video", side_effect=[SceneDesignError("503"), master]) as assemble,
                  patch.object(runner.time, "sleep") as wait,
                  patch.object(runner, "_read_qc_summary", return_value={"failed": False, "verdict": "PASS", "score": 100}),
                  patch.object(runner, "write_production_status") as status,
                  redirect_stdout(StringIO())):
                self.assertEqual(runner.produce_single_genre("E3", skip_flow=True, custom_dir=tmp,
                                                            send_whatsapp=False), master)
                self.assertEqual([call.args[0] for call in assemble.call_args_list], [folder, folder])
                wait.assert_called_once_with(90)
                self.assertFalse(status.call_args.args[0]["whatsapp_attachment_sent"])
                self.assertIn("sin envío", status.call_args.args[0]["phase"])

    def test_external_turn_leaves_job_queued_then_claims_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "pedidos"
            folder.mkdir()
            job_id = "1000-00000000-0000-0000-0000-000000000001"
            pending = folder / (job_id + ".json")
            pending.write_text(json.dumps({"args":["tools/ejecutar_todo.py","--genre","SLOT_1"]}))
            args = SimpleNamespace(pedido=job_id,no_lock=False,wait_for_lock=False)
            lock = Path(tmp) / "lock"
            acquire = runner.acquire_production_lock
            with (patch.dict(os.environ,TIKTOK_RADAR_STATE_DIR=tmp),
                  patch.object(runner,"acquire_production_lock",side_effect=lambda **kw: acquire(lock,**kw)),
                  patch.object(runner,"_run_production_unlocked") as run):
                with acquire(lock), self.assertRaises(runner.ProductionBusyError):
                    runner._run_production(args)
                self.assertEqual(next_command(folder)[-2:],["--pedido",job_id])
                runner._run_production(args)
                runner._run_production(args)
                run.assert_called_once()
                self.assertIsNone(next_command(folder))

    def test_stop_addresses_only_the_registered_process_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ,TIKTOK_RADAR_STATE_DIR=tmp,PYTHONPATH=str(TOOLS))
            # Los dos procesos son auxiliares del ensayo. El segundo queda fuera del grupo del turno.
            fixture = ("import time,whatsapp_monitor; from pathlib import Path; "
                       "from control_turno import active_turn; "
                       f"whatsapp_monitor.STATUS_FILE=Path({tmp!r})/'estado.json'; "
                       "ctx=active_turn(); ctx.__enter__(); time.sleep(20)")
            with (subprocess.Popen([sys.executable,"-c",fixture],env=env,start_new_session=True) as turn,
                  subprocess.Popen(["sleep","20"],start_new_session=True) as other):
                try:
                    path = Path(tmp) / "turno.sock"
                    for _ in range(100):
                        if path.exists(): break
                        time.sleep(.03)
                    for command,expected in ((b"estado\n",b"activo\n"),(b"parar\n",b"deteniendo\n")):
                        with socket.socket(socket.AF_UNIX) as client:
                            client.settimeout(3)
                            # Como el servidor, permite rutas de trabajo mayores que sun_path.
                            dirfd = os.open(tmp, os.O_RDONLY | os.O_DIRECTORY)
                            try:
                                client.connect(f"/proc/self/fd/{dirfd}/turno.sock")
                            finally:
                                os.close(dirfd)
                            client.sendall(command)
                            self.assertEqual(client.recv(32),expected)
                    self.assertLess(turn.wait(timeout=4),0)
                    self.assertIsNone(other.poll())
                finally:
                    for child in (turn,other):
                        if child.poll() is None: child.terminate()
