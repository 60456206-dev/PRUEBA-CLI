"""Retoma los documentos de WhatsApp pendientes sin producir ni reenviar otros vídeos."""
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
from reintento_diseno import MARKER, due, read_retry

from ejecutar_todo import acquire_production_lock, ProductionBusyError
from retencion_entregas import ROOT, rotate
from visual_originality import MASTER
from whatsapp_monitor import read_production_status, send_whatsapp_delivery, write_production_status


def complete_retried_delivery(folder):
    status = read_production_status()
    current = status.get("delivery_dir")
    if not current or Path(current).resolve() != folder.resolve():
        return
    failed_delivery = (status.get("state") == "failed" and
                       status.get("last_error") in (f"RuntimeError: El MP4 queda pendiente de envío en {folder.name}",
                                                    f"El MP4 queda pendiente de envío en {folder.name}"))
    interrupted_delivery = (status.get("state") == "running" and
                            str(status.get("phase", "")).startswith("Enviando paquete final"))
    if failed_delivery or interrupted_delivery:
        now = datetime.now(timezone.utc)
        update = {"state": "completed", "phase": "Completado tras reintento de WhatsApp",
                  "progress_pct": 100, "step_detail": "Vídeo y portada confirmados", "eta_sec": 0,
                  "whatsapp_attachment_sent": True, "last_error": "", "failed_at": "",
                  "final_mp4": str(folder / MASTER), "completed_at": now.isoformat()}
        started = status.get("started_epoch")
        if isinstance(started, (int, float)):
            update["elapsed_sec"] = round(now.timestamp() - started, 1)
        write_production_status(update)


def main():
    failures = False
    try:
        with acquire_production_lock():
            sent = False
            for pending in sorted((ROOT / "entregas").glob("*/WHATSAPP_PENDIENTE")):
                try:
                    if not (pending.parent / MASTER).is_file():
                        raise FileNotFoundError(MASTER)
                    if send_whatsapp_delivery(pending.parent, max_retries=1, send_text_fallback=False):
                        complete_retried_delivery(pending.parent)
                        pending.unlink(missing_ok=True)
                        sent = True
                        continue
                    reason = "acuse del paquete pendiente"
                except OSError as exc:
                    reason = str(exc)
                failures = True
                print(f"[ERROR] Reintento de WhatsApp en {pending.parent.name}: {reason}", flush=True)
            if sent:
                rotate(ROOT,apply=True)
    except ProductionBusyError:
        return 0
    for marker in sorted((ROOT / "entregas").glob("*/" + MARKER)):
        try:
            if marker.is_symlink() or marker.parent.is_symlink():
                continue
            record = read_retry(marker.parent)
            if not record.get("pedido") and due(marker.parent, record):
                worker = Path(__file__).with_name("ejecutar_todo.py")
                result = subprocess.run([sys.executable, str(worker), "--retomar-diseno", "--dir", str(marker.parent)])
                failures |= result.returncode != 0
        except (OSError, ValueError, TypeError, KeyError) as error:
            print(f"[ERROR] Reintento de diseño en {marker.parent.name}: {error}", flush=True)
            failures = True
    return int(failures)


if __name__ == "__main__":
    raise SystemExit(main())
