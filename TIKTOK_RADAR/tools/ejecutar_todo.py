#!/usr/bin/env python3
"""
TIKTOK RADAR · Orquestador Maestro de Producción Autónoma Híbrida (1-Click / Cron)
Ejecuta de principio a fin las 3 fases en el servidor AWS:
  Fase 1 (`pipeline_autonomo.py`): Escaneo de noticias en vivo, guion monetizable (>60s),
                                   13 prompts con render_mode híbrido y síntesis de voz Gemini TTS.
  Fase 2 (`flow_generator.py`):    Inyección autónoma en Google Flow Modo Híbrido (8 planos cinematográficos,
                                   ahorrando créditos al omitir los 5 planos infográficos).
  Fase 3 (`ensamblador_final.py`): Edición algorítmica profesional (5 infografías vectoriales HUD FFmpeg
                                   + transiciones `xfade` + cámara dinámica + subtítulos Kinetic ASS + audio -14.8 LUFS).
"""

import argparse
import asyncio
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
import fcntl
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Iterator, Optional

sys.path.append(str(Path(__file__).parent))
try:
    from env_loader import load_radar_env
    load_radar_env()
except Exception:
    pass
from edutainment_researcher import register_used_topic
from pipeline_autonomo import run_pipeline
from ensamblador_final import assemble_final_video, get_latest_delivery_dir
from whatsapp_monitor import read_qc_summary as _read_qc_summary, write_production_status

LOCK_FILE = Path(os.environ.get("TIKTOK_RADAR_LOCK_FILE", "/tmp/tiktok_radar_production.lock"))


class ProductionBusyError(RuntimeError):
    """Ya existe un proceso maestro de producción en ejecución."""


class DeferredDesignError(RuntimeError):
    """El cron retomará el diseño dentro del pedido que lo solicitó."""


class PendingDeliveryError(RuntimeError):
    """El paquete ya está certificado y su envío sigue pendiente."""


class QualityControlError(RuntimeError):
    """El máster quedó bloqueado por la auditoría de calidad."""


@contextmanager
def acquire_production_lock(lock_path: Path = LOCK_FILE, enabled: bool = True, *, wait: bool = False) -> Iterator[None]:
    """Garantiza exclusión mutua real entre ejecuciones concurrentes de CLI/WhatsApp/Cron."""
    if not enabled:
        yield
        return
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = lock_path.open("a+", encoding="utf-8")
    try:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            if not wait:
                raise ProductionBusyError("Ya hay una producción activa ejecutándose en este servidor.") from exc
            print("[CRON] Turno en espera hasta que termine la operación activa.", flush=True)
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        fh.seek(0)
        fh.truncate()
        fh.write(f"{os.getpid()} {datetime.now(timezone.utc).isoformat()}\n")
        fh.flush()
        yield
    finally:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        fh.close()


def _dispatch_whatsapp_outcome(delivery_dir: Path, send_whatsapp_flag: bool, qc_summary: dict) -> bool:
    """Envía la entrega final a WhatsApp o bloquea con alerta si QC marcó FAIL. Devuelve True si se envió el MP4."""
    if not send_whatsapp_flag:
        print("[WHATSAPP] Envío automático omitido por bandera --no-whatsapp.")
        return False
    try:
        from whatsapp_monitor import send_whatsapp as notify_whatsapp_text, send_whatsapp_delivery

        if qc_summary.get("failed"):
            errors = qc_summary.get("errors") or []
            err_preview = "; ".join(str(e) for e in errors[:3]) or "Revisa QC_AUDIT_REPORT.json"
            alert_msg = (
                f"⚠️ *BLOQUEO QC EN ENTREGA* ({delivery_dir.name})\n"
                f"Veredicto: *{qc_summary.get('verdict', 'FAIL')}* | Score: {qc_summary.get('score', 0)}/100\n"
                f"Errores críticos ({len(errors)}): {err_preview}\n"
                f"El vídeo no se envió automáticamente como listo para publicar."
            )
            print("[WHATSAPP] QC en FAIL: enviando alerta de bloqueo en lugar del paquete final...")
            notify_whatsapp_text(alert_msg)
            return False

        print("[WHATSAPP] Enviando paquete completo a WhatsApp (Portada 9:16 + Vídeo + Hashtags)...")
        return bool(send_whatsapp_delivery(delivery_dir))
    except Exception as e:
        print(f"[WHATSAPP] Aviso al enviar entrega a WhatsApp: {e}")
        return False


def produce_single_genre(
    genre_key: Optional[str] = None,
    skip_flow: bool = False,
    custom_dir: Optional[str] = None,
    rank_index: int = 0,
    send_whatsapp: bool = True,
    custom_topic: Optional[str] = None,
    content_mode: str = "auto",
    editorial_notes: Optional[str] = None,
    job_progress=None,
) -> Path:
    started_ts = time.time()
    started_iso = datetime.now(timezone.utc).isoformat()
    target_desc = f"TEMA: {custom_topic}" if custom_topic else f"{genre_key or 'AUTOMÁTICO'} | Rank {rank_index}"

    write_production_status({
        "state": "running",
        "phase": "1/3 Investigación académica, guion contrastado y voz Puck",
        "progress_pct": 6,
        "step_detail": "Consultando literatura científica y redactando guion",
        "target": target_desc,
        "topic": custom_topic or "",
        "editorial_notes": editorial_notes or "",
        "started_at": started_iso,
        "started_epoch": round(started_ts, 2),
        "delivery_dir": custom_dir or "",
        "last_error": "",
    })

    if custom_dir:
        delivery_dir = get_latest_delivery_dir(custom_dir)
        print(f"[FASE 1] Reutilizando paquete existente en: {delivery_dir}\n")
    else:
        print(f"[FASE 1] Ejecutando Investigador Verificado + Guión + Voz Gemini TTS ({target_desc})...")
        delivery_dir = run_pipeline(
            genre_key,
            rank_index=rank_index,
            custom_topic=custom_topic,
            content_mode=content_mode,
            editorial_notes=editorial_notes,
            register_topic=False,
            **({"on_directory": job_progress.remember} if job_progress else {}),
        )
        print("")

    from whatsapp_monitor import delivery_lock
    with delivery_lock(delivery_dir):
        # Una reconstrucción necesita una nueva certificación antes de habilitar el envío.
        (delivery_dir / "WHATSAPP_PENDIENTE").unlink(missing_ok=True)
        progress_notice = delivery_dir / "WHATSAPP_AVISOS"
        if send_whatsapp:
            progress_notice.touch()
        else:
            progress_notice.unlink(missing_ok=True)

    meta_obj: dict = {}
    meta_path = delivery_dir / "metadata.json"
    if meta_path.exists():
        try:
            meta_obj = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            meta_obj = {}

    active_title = str(meta_obj.get("title") or custom_topic or delivery_dir.name)
    needs_flow = not skip_flow
    if needs_flow and meta_obj:
        shots_list = meta_obj.get("shots") or []
        if shots_list and not any(s.get("render_mode") == "flow" for s in shots_list):
            needs_flow = False
            print(
                "[FASE 2] Animación 3D original: "
                "0 planos Flow requeridos, diseñando cada plano para esta entrega.\n"
            )

    if needs_flow:
        write_production_status({
            "state": "running",
            "phase": "2/3 Generando planos cinemáticos en Google Flow",
            "title": active_title,
            "delivery_dir": str(delivery_dir),
        })
        print("[FASE 2] Iniciando Inyector Autónomo Google Flow Modo Híbrido (8 Planos Flow + 5 Remotion/HUD)...")
        from flow_generator import run_flow_generator
        flow_ok = asyncio.run(run_flow_generator(delivery_dir))
        if not flow_ok:
            print(
                "\n⚠️ [AVISO FASE 2] Algunos planos no se pudieron descargar de Flow en esta tanda. "
                "El Ensamblador NLE completará automáticamente los planos faltantes con placas Remotion/HUD 3D.\n"
            )
    elif skip_flow:
        print("[FASE 2] Omitida por bandera --skip-flow.\n")

    write_production_status({
        "state": "running",
        "phase": "3/3 Renderizando planos originales, mezclando audio y verificando la entrega",
        "progress_pct": 22,
        "step_detail": "Iniciando diseño y montaje 3D de escenas originales",
        "title": active_title,
        "delivery_dir": str(delivery_dir),
    })
    print("[FASE 3] Ejecutando Ensamblador Algorítmico NLE (Remotion + Vector HUD + Transiciones + Subtítulos Kinetic + Audio -14.8 LUFS)...")
    from original_episode import TechnicalRejection, VisualCorrectionRequired
    from reintento_diseno import DELAYS, MARKER, SceneDesignError, schedule
    corrected = False
    resumed = False
    while True:
        try:
            final_mp4 = assemble_final_video(delivery_dir)
            break
        except TechnicalRejection as error:
            write_production_status({
                "state": "blocked_qc", "phase": "Entrega bloqueada por control de calidad",
                "title": active_title, "delivery_dir": str(delivery_dir),
                "qc_report": str(error.path), "qc_verdict": "FAIL", "qc_score": error.report.get("score"),
                "last_error": str(error), "whatsapp_attachment_sent": False,
                "failed_at": datetime.now(timezone.utc).isoformat(),
            })
            raise QualityControlError(str(error)) from error
        except VisualCorrectionRequired:
            if corrected:
                raise
            corrected = True
            write_production_status({"state": "running", "phase": "Aplicando ajustes de revisión visual",
                                     "title": active_title, "delivery_dir": str(delivery_dir)})
        except SceneDesignError as error:
            if not meta_obj.get("serie"):
                raise
            if resumed or (delivery_dir / MARKER).exists():
                if send_whatsapp:
                    if job_progress:
                        schedule(delivery_dir, error, send_whatsapp, pedido=job_progress.path.stem)
                        attempts = json.loads((delivery_dir / MARKER).read_text())["intentos"]
                        if attempts < len(DELAYS):
                            raise DeferredDesignError(str(error)) from error
                    else:
                        schedule(delivery_dir, error, send_whatsapp)
                raise
            resumed = True
            write_production_status({"state": "running", "phase": "Esperando para reanudar el diseño",
                                     "step_detail": str(error), "delivery_dir": str(delivery_dir)})
            time.sleep(90)
    if job_progress:
        job_progress.remember(final_mp4.parent)
    design_marker = delivery_dir / MARKER
    delivery_dir = final_mp4.parent
    print(f"✅ VÍDEO COMPLETADO: {final_mp4}\n")

    qc_path = delivery_dir / "QC_AUDIT_REPORT.json"
    qc_summary = _read_qc_summary(qc_path)
    if qc_summary["failed"]:
        reason = "; ".join(str(e) for e in qc_summary["errors"][:3]) or f"Revisa {qc_path.name}"
        write_production_status({
            "state": "blocked_qc", "phase": "Entrega bloqueada por control de calidad",
            "title": active_title, "delivery_dir": str(delivery_dir), "final_mp4": str(final_mp4),
            "qc_verdict": qc_summary["verdict"], "qc_score": qc_summary["score"],
            "whatsapp_attachment_sent": False, "last_error": reason,
            "elapsed_sec": round(time.time() - started_ts, 1),
            "failed_at": datetime.now(timezone.utc).isoformat(),
        })
        _dispatch_whatsapp_outcome(delivery_dir, send_whatsapp, qc_summary)
        raise QualityControlError(f"{delivery_dir.name} · QC {qc_summary['verdict']} · {reason}")

    print(f"✅ [QC] Auditoría final: {qc_summary['verdict']} (Score: {qc_summary['score']}/100)")
    if (not custom_dir or job_progress) and meta_obj.get("content_mode") == "edutainment_3d_npc":
        register_used_topic({
            "topic_id": meta_obj.get("topic_id") or "",
            "title": active_title,
            "pillar": meta_obj.get("genre") or genre_key or "E1_CIENCIA_CUERPO",
            "source_name": meta_obj.get("source") or "",
            "link": meta_obj.get("url") or "",
        })

    if send_whatsapp:
        write_production_status({
            "state": "running",
            "phase": "Enviando paquete final (Portada 9:16 + MP4 documento) a WhatsApp",
            "progress_pct": 97,
            "step_detail": "Subiendo Portada 9:16 y Documento MP4 sin compresión",
            "eta_sec": 15,
            "title": active_title,
            "delivery_dir": str(delivery_dir),
            "qc_verdict": qc_summary.get("verdict", ""),
            "qc_score": qc_summary.get("score", 0),
        })

    # Notificar y enviar a WhatsApp automáticamente (Portada 9:16 + Vídeo + Hashtags) o bloquear si QC falló
    pending = delivery_dir / "WHATSAPP_PENDIENTE"
    if send_whatsapp:
        from whatsapp_monitor import request_delivery
        request_delivery(delivery_dir, job_progress)
    progress_notice.unlink(missing_ok=True)
    design_marker.unlink(missing_ok=True)
    attachment_sent = _dispatch_whatsapp_outcome(delivery_dir, send_whatsapp, qc_summary)

    maintenance_warning = ""
    if attachment_sent:
        from retencion_entregas import ROOT, rotate
        try:
            pending.unlink(missing_ok=True)
            if delivery_dir.parent.resolve() == (ROOT / "entregas").resolve():
                rotate(ROOT, apply=True)
        except (OSError, ValueError) as error:
            maintenance_warning = f"No se completó la limpieza posterior al envío: {error}"
            print(f"[RETENCIÓN] {maintenance_warning}", file=sys.stderr)
    if send_whatsapp and not attachment_sent:
        raise PendingDeliveryError(f"El MP4 queda pendiente de envío en {delivery_dir.name}")
    write_production_status({
        "state": "completed",
        "phase": "Completado" if attachment_sent else "Máster certificado sin envío",
        "progress_pct": 100,
        "step_detail": "Vídeo certificado y entregado" if attachment_sent else "Envío omitido por --no-whatsapp",
        "eta_sec": 0,
        "title": active_title,
        "delivery_dir": str(delivery_dir),
        "final_mp4": str(final_mp4),
        "qc_verdict": qc_summary.get("verdict", ""),
        "qc_score": qc_summary.get("score", 0),
        "whatsapp_attachment_sent": bool(attachment_sent),
        "maintenance_warning": maintenance_warning,
        "elapsed_sec": round(time.time() - started_ts, 1),
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "last_error": "",
    })

    return final_mp4


def parse_production_args(argv=None):
    parser = argparse.ArgumentParser(description="Orquestador Maestro TikTok Radar 24/7")
    parser.add_argument("--skip-flow", action="store_true", help="Omitir generación en Flow y ensamblar directamente")
    parser.add_argument("--no-whatsapp", action="store_true", help="Omitir envío automático de paquete por WhatsApp")
    parser.add_argument("--dir", type=str, default=None, help="Usar carpeta de entrega existente en vez de crear nueva")
    parser.add_argument("--topic", type=str, default=None, help="Tema o pregunta educativa manual (ej: '¿Qué pasa si caes en Júpiter?')")
    parser.add_argument("--editorial-notes", type=str, default=None, help="Instrucciones adicionales del usuario para el enfoque del guion")
    lock_mode = parser.add_mutually_exclusive_group()
    lock_mode.add_argument("--no-lock", action="store_true", help="Omitir cerrojo exclusivo de instancia única")
    lock_mode.add_argument("--wait-for-lock", action="store_true", help="Esperar el turno si la fábrica está ocupada")
    parser.add_argument("--mode", type=str, default="auto", choices=["auto", "edutainment_3d", "news_25d"], help="Modo de contenido")
    parser.add_argument("--genre", type=str, default=None, choices=[
        "E1_CIENCIA_CUERPO", "E2_HISTORIA_SUPERVIVENCIA",
        "E3_INGENIERIA_MENTE", "E4_ESPACIO_PARADOJAS",
        "E1", "E2", "E3", "E4",
        "G1_AVIACION_CATASTROFES", "G2_CIBERATAQUES_HACKERS",
        "G3_IA_ROBOTICA", "G4_ESPACIO_CIENCIA",
        "G1_AVIACION",
        "G1", "G2", "G3", "G4", "AUTO",
        "SLOT_1", "SLOT_2", "TECH", "CIENCIA"
    ], help="Producir un pilar educativo 3D (E1..E4), slot diario, AUTO o género legado G1..G4")
    parser.add_argument("--rank", type=int, default=0, help="Posición del candidato fresco (0 = primero disponible)")
    parser.add_argument("--count", type=int, default=1, help="Número de vídeos a producir en serie")
    parser.add_argument("--all", action="store_true", help="Producir los 4 pilares automáticamente en lote")
    parser.add_argument("--retomar-diseno", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--pedido", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    args.control_turno = not args.no_lock
    if args.pedido and (args.no_lock or not re.fullmatch(r"\d+-[0-9a-f-]{36}", args.pedido)):
        parser.error("Pedido de cola inválido.")
    if args.count < 1 or args.rank < 0:
        parser.error("El número de vídeos debe ser positivo y la posición inicial, cero o mayor.")
    if (args.all or args.count > 1) and args.dir:
        parser.error("--dir reanuda una única entrega.")
    if args.all and args.count != 1:
        parser.error("Usa --all o --count para definir el lote.")

    return args


def main():
    args = parse_production_args()
    try:
        _run_production(args)
    except QualityControlError:
        # El bloqueo ya quedó registrado y se gestionó su aviso dentro del cerrojo.
        raise
    except Exception as error:
        if isinstance(error, ProductionBusyError) and (args.retomar_diseno or args.pedido):
            return
        if not args.no_whatsapp:
            try:
                from whatsapp_monitor import send_whatsapp
                from scholar_researcher import ScriptReviewError
                if isinstance(error, ProductionBusyError):
                    reason = str(error)
                elif isinstance(error, ScriptReviewError):
                    reason = str(error)
                else:
                    reason = f"Error de producción ({type(error).__name__}: {str(error)[:140]})."
                send_whatsapp(f"⚠️ TikTok Radar detuvo la producción. {reason} Consulta el registro con !fallas.")
            except Exception as notify_error:
                print(f"[WHATSAPP] Falló el aviso de producción detenida: {type(notify_error).__name__}", flush=True)
        raise


def _run_production(args):
    with acquire_production_lock(enabled=not getattr(args, "no_lock", False), wait=getattr(args, "wait_for_lock", False)):
        from control_turno import active_turn, state_directory
        with active_turn(getattr(args, "pedido", None)) if getattr(args, "control_turno", False) else nullcontext():
            if getattr(args, "retomar_diseno", False):
                from reintento_diseno import claim, MARKER
                from visual_originality import MASTER
                from whatsapp_monitor import _reviewed_package_hashes, delivery_lock
                folder = Path(args.dir).resolve()
                if not (folder / MARKER).is_file():
                    return
                with delivery_lock(folder):
                    pending = folder / "WHATSAPP_PENDIENTE"
                    try:
                        record = claim(folder, omit_delivery=args.no_whatsapp)
                        if record is not None:
                            args.no_whatsapp = not record["enviar"]
                    finally:
                        if args.no_whatsapp:
                            pending.unlink(missing_ok=True)
                            (folder / "WHATSAPP_AVISOS").unlink(missing_ok=True)
                    if record is None:
                        return
                    if (folder / MASTER).is_file():
                        if not _reviewed_package_hashes(folder):
                            (folder / MARKER).rename((folder / MARKER).with_suffix(".revision"))
                            raise ValueError("El máster existente requiere revisión antes de recuperar la entrega.")
                        if record["enviar"]:
                            pending.touch()
                        (folder / MARKER).unlink()
                        return
            claimed = None
            if getattr(args, "pedido", None):
                waiting = state_directory() / "pedidos" / (args.pedido + ".json")
                claimed = waiting.with_suffix(".en-curso")
                from procesar_pedidos import OrderProgress
                progress = OrderProgress(claimed)
                if claimed.is_file() and claimed.with_suffix(".cancelacion").is_file():
                    claimed.rename(claimed.with_suffix(".cancelado"))
                    write_production_status({"state": "cancelled", "phase": "Pedido detenido a petición del titular",
                                             "last_error": "Parada solicitada"})
                    return
                if waiting.is_file():
                    record = json.loads(waiting.read_text(encoding="utf-8"))
                    progress.data["target"] = record.get("targetChat")
                    progress.save()
                    try:
                        waiting.rename(claimed)
                    except FileNotFoundError:
                        return  # !parar retiró el pedido antes de la reclamación.
                elif not claimed.is_file():
                    return
                else:
                    try:
                        progress.load()
                    except (FileNotFoundError, ValueError) as error:
                        claimed.rename(claimed.with_suffix(".revision"))
                        reason = f"El pedido {args.pedido} requiere conciliación del registro {progress.path.name}: {error}"
                        write_production_status({"state": "failed", "phase": "Revisión del pedido",
                                                 "last_error": reason, "failed_at": datetime.now(timezone.utc).isoformat()})
                        raise ValueError(reason) from error
                args.job_progress = progress
            try:
                _run_production_unlocked(args)
                if claimed:
                    claimed.rename(claimed.with_suffix(".completado"))
            except DeferredDesignError as error:
                write_production_status({"state": "deferred", "phase": "Diseño pendiente de reintento",
                                         "last_error": str(error)})
                return
            except PendingDeliveryError as error:
                write_production_status({"state": "failed", "phase": "Esperando acuses del paquete",
                                         "last_error": str(error), "failed_at": datetime.now(timezone.utc).isoformat()})
                raise
            except QualityControlError:
                if claimed:
                    claimed.rename(claimed.with_suffix(".fallido"))
                raise
            except Exception as error:
                if claimed:
                    claimed.rename(claimed.with_suffix(".fallido"))
                # El siguiente turno puede empezar en cuanto se suelte el cerrojo.
                write_production_status({
                    "state": "failed",
                    "phase": "Detenido por incidencia",
                    "last_error": f"{type(error).__name__}: {error}",
                    "failed_at": datetime.now(timezone.utc).isoformat(),
                })
                raise


def _run_production_unlocked(args):
    print("======================================================================")
    print("🚀 INICIANDO FÁBRICA AUTÓNOMA EDUTAINMENT 3D NPC (TIKTOK RADAR >60s)")
    print("======================================================================\n")

    genre_map = {
        "E1": "E1_CIENCIA_CUERPO",
        "E2": "E2_HISTORIA_SUPERVIVENCIA",
        "E3": "E3_INGENIERIA_MENTE",
        "E4": "E4_ESPACIO_PARADOJAS",
        "G1": "G1_AVIACION_CATASTROFES",
        "G2": "G2_CIBERATAQUES_HACKERS",
        "G3": "G3_IA_ROBOTICA",
        "G4": "G4_ESPACIO_CIENCIA",
        "SLOT_1": "SLOT_1",
        "SLOT_2": "SLOT_2",
        "TECH": "SLOT_2",
        "CIENCIA": "SLOT_2",
        "AUTO": None,
    }

    if args.all:
        genres = (
            ["G1_AVIACION_CATASTROFES", "G2_CIBERATAQUES_HACKERS", "G3_IA_ROBOTICA", "G4_ESPACIO_CIENCIA"]
            if args.mode == "news_25d"
            else ["E1_CIENCIA_CUERPO", "E2_HISTORIA_SUPERVIVENCIA", "E3_INGENIERIA_MENTE", "E4_ESPACIO_PARADOJAS"]
        )
        turns = [(genre, args.rank) for genre in genres]
    else:
        genre = genre_map.get(args.genre, args.genre) if args.genre else None
        turns = [(genre, args.rank + offset) for offset in range(args.count)]

    progress = getattr(args, "job_progress", None)
    finished = len(progress.data["completed"]) if progress else 0
    for genre, rank in turns[finished:]:
        current_folder = progress.data["folder"] if progress else None
        master = None
        if current_folder:
            from visual_originality import MASTER
            folder = Path(current_folder)
            if (folder / MASTER).is_file():
                master = _resume_certified_order(folder, not args.no_whatsapp, progress)
            elif not (folder / "metadata.json").is_file():
                # El corte fue durante la primera fase, antes de poder iniciar ningún render.
                current_folder = None
            else:
                from reintento_diseno import MARKER, claim
                if (folder / MARKER).is_file() and not claim(folder):
                    if progress.waiting_for_design():
                        raise DeferredDesignError("El reintento de diseño sigue programado.")
                    raise ValueError(f"El pedido agotó los reintentos de diseño en {folder.name}.")
        if master is None:
            master = produce_single_genre(
                genre, skip_flow=args.skip_flow, custom_dir=current_folder or args.dir, rank_index=rank,
                send_whatsapp=not args.no_whatsapp, custom_topic=args.topic, content_mode=args.mode,
                editorial_notes=getattr(args, "editorial_notes", None),
                **({"job_progress": progress} if progress else {}),
            )
        if progress:
            progress.complete(master)
        print(f"Producción completada: {master}")


def _resume_certified_order(folder, send, progress):
    from visual_originality import MASTER
    from whatsapp_monitor import _reviewed_package_hashes, confirms_saved_delivery, send_whatsapp_delivery, request_delivery
    master = folder / MASTER
    delivered = send and confirms_saved_delivery(folder, target=progress.data.get("target"))
    if not delivered:
        if not _reviewed_package_hashes(folder):
            reason = f"El máster del pedido requiere revisión en {folder.name}."
            write_production_status({"state": "blocked_qc", "phase": "Revisión del máster recuperado",
                                     "delivery_dir": str(folder), "last_error": reason})
            raise QualityControlError(reason)
        if send:
            request_delivery(folder, progress)
            if not send_whatsapp_delivery(folder):
                raise PendingDeliveryError(f"El MP4 queda pendiente de envío en {folder.name}")
    (folder / "WHATSAPP_PENDIENTE").unlink(missing_ok=True)
    (folder / "WHATSAPP_AVISOS").unlink(missing_ok=True)
    write_production_status({"state": "completed", "phase": "Pedido recuperado", "progress_pct": 100,
                             "delivery_dir": str(folder), "final_mp4": str(master), "last_error": "",
                             "completed_at": datetime.now(timezone.utc).isoformat(), "whatsapp_attachment_sent": send})
    return master


if __name__ == "__main__":
    main()
