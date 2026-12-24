#!/usr/bin/env python3
"""
TIKTOK RADAR · Monitor y Bot Interactivo de WhatsApp en Servidor AWS
1. Notificaciones Automáticas:
   - Registra el avance de los planos localmente y entrega por WhatsApp cada montaje final revisado,
     incluidas las versiones finales corregidas.
2. Interacción Bidireccional con Antigravity (`agy`):
   - Escucha mensajes entrantes desde WhatsApp (Webhook) y los procesa ejecutando `agy`
     en modo desatendido (`--dangerously-skip-permissions -p "pregunta"`), respondiendo directamente a tu WhatsApp.
"""

import argparse
import base64
from contextlib import contextmanager
import fcntl
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Dict, Any, Optional

if __package__:
    from .media_timing import flow_video_duration
else:
    from media_timing import flow_video_duration

try:
    from env_loader import load_radar_env
    load_radar_env()
except Exception:
    pass

CONFIG_FILE = Path(os.path.expanduser("~/.whatsapp_config.json"))
STATUS_FILE = Path(os.path.expanduser("~/.tiktok_radar_status.json"))
ROOT_DIR = Path(__file__).resolve().parent.parent
ENTREGAS_DIR = ROOT_DIR / "entregas"
LOG_FILE = Path(os.path.expanduser("~/produccion_radar.log"))


def write_production_status(
    payload: Dict[str, Any],
    status_path: Optional[Path] = None,
) -> None:
    """Guarda de forma atómica el estado en tiempo real de la producción activa/última."""
    target = status_path or STATUS_FILE
    try:
        new_run = payload.get("state") == "running" and "started_at" in payload
        current = {} if new_run else read_production_status(target)
        current.update(payload)
        current["updated_at"] = datetime.now(timezone.utc).isoformat()
        current["pid"] = os.getpid()
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(target)
    except OSError as error:
        print(f"[ESTADO] No se pudo guardar {target}: {error}", file=sys.stderr)


def read_production_status(status_path: Optional[Path] = None) -> Dict[str, Any]:
    """Lee el estado estructurado más reciente de producción."""
    target = status_path or STATUS_FILE
    try:
        if target.exists():
            data = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def update_live_progress(payload: Dict[str, Any], status_path: Optional[Path] = None) -> None:
    """Actualiza telemetría viva (porcentaje/ETA/plano) solo si este proceso posee la corrida activa."""
    target = status_path or STATUS_FILE
    try:
        current = read_production_status(target)
        if current.get("state") != "running" or current.get("pid") != os.getpid():
            return
        write_production_status(payload, status_path=target)
    except Exception:
        pass


def load_config() -> Dict[str, Any]:
    if CONFIG_FILE.exists():
        try:
            cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(cfg, dict):
                return cfg
        except Exception:
            pass
    return {
        "provider": "callmebot",  # 'callmebot' (100% gratuito) o 'twilio'
        "phone": os.getenv("WHATSAPP_PHONE", ""),
        "apikey": os.getenv("CALLMEBOT_APIKEY", ""),
        "twilio_sid": os.getenv("TWILIO_SID", ""),
        "twilio_token": os.getenv("TWILIO_TOKEN", ""),
        "twilio_from": os.getenv("TWILIO_FROM", "whatsapp:+14155238886"),
    }


def read_qc_summary(qc_path: Path) -> dict:
    """Lee QC_AUDIT_REPORT.json soportando el esquema actual y campos heredados."""
    try:
        qc_data = json.loads(qc_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        qc_data = None
    return _qc_summary(qc_data)


def _qc_summary(qc_data):
    if not isinstance(qc_data, dict):
        return {"present": False, "verdict": "DESCONOCIDO", "score": 0, "errors": ["Auditoría pendiente o ilegible"], "failed": True}
    verdict = str(qc_data.get("verdict", "DESCONOCIDO")).upper()
    score = qc_data.get("score", qc_data.get("overall_score", 0))
    errors = qc_data.get("errors") or []
    try:
        critical_count = int(qc_data.get("critical_failures") or 0)
    except (TypeError, ValueError):
        critical_count = 1
    if not isinstance(errors, list):
        errors = ["Campo errors inválido"]
    if critical_count and not errors:
        errors = [f"Fallos críticos declarados: {critical_count}"]
    failed = verdict not in ("PASS", "WARN") or bool(errors)
    return {
        "present": True,
        "verdict": verdict,
        "score": score,
        "errors": errors,
        "failed": failed,
    }


def _confirms_message(message_id, ack) -> bool:
    return isinstance(message_id, str) and bool(message_id.strip()) and type(ack) is int and ack >= 1


def _confirms_package(receipt: object, master_hash: str, cover_hash: str) -> bool:
    return (
        isinstance(receipt, dict)
        and receipt.get("sha256_master") == master_hash
        and receipt.get("sha256_portada") == cover_hash
        and _confirms_message(receipt.get("messageId"), receipt.get("ack"))
        and _confirms_message(receipt.get("portada_messageId"), receipt.get("portada_ack"))
    )


def _reviewed_package_hashes(delivery_dir: Path):
    from visual_originality import MASTER, digest, read_json
    qc_path = delivery_dir / "QC_AUDIT_REPORT.json"
    try:
        qc = read_json(qc_path)
        if _qc_summary(qc)["failed"]:
            return None
        metadata = delivery_dir / "metadata.json"
        meta = read_json(metadata) if metadata.exists() else {}
        visual = delivery_dir / "REVISION_VISUAL.json"
        local = delivery_dir / "REVISION_LOCAL.json"
        from revision_miga import approved
        report = read_json(visual)
        if not meta.get("serie") and (report.get("modalidad") != "noticia" or not report.get("firma_editorial")):
            return None
        if meta.get("serie") and report.get("modalidad", "serie") != "serie":
            return None
        beats = (None if meta.get("serie") else meta.get("beat_timeline")) or meta.get("beats")
        rows = report.get("planos")
        if not isinstance(beats, list) or not beats or not isinstance(rows, list):
            return None
        experiment = "discovery" in meta or any("discovery_stage" in beat for beat in beats)
        child = meta.get("revision_infantil", False)
        if not isinstance(child, bool) or (child and (not meta.get("serie") or meta.get("presenter") != "Karlo")):
            return None
        if ([row["id"] for row in rows] != [beat["shot_id"] for beat in beats]
                or not approved(report, require_location=meta.get("revision_lugar_por_plano") is True,
                                require_experiment=experiment, require_child=child)):
            return None
        if experiment and (not meta.get("serie") or meta.get("presenter") != "Karlo"
                or not isinstance(meta.get("discovery"), dict)
                or len(meta.get("shots", [])) != len(beats)
                or any(beat["discovery_stage"] not in meta["discovery"]
                       or shot["experiment"]["stage"] != beat["discovery_stage"]
                       for beat,shot in zip(beats,meta["shots"]))):
            return None
        if meta.get("setting") and report.get("escenario_reconocible") is not True:
            return None
        if meta.get("serie") and meta.get("presenter") == "Karlo":
            shots = meta.get("shots", [])
            if (not meta.get("setting", "").strip() or not report.get("firma_editorial")
                    or report.get("apertura_con_accion") is not True or len(shots) != len(rows)):
                return None
            if any(shot["id"] != row["id"] or not shot.get("location", "").strip()
                   or (shot.get("reactionAt") is not None and row.get("reaccion_posterior") is not True)
                   for shot, row in zip(shots, rows)):
                return None
        if meta.get("serie") and report.get("firma_editorial"):
            checked = read_json(local)
            if checked.get("estado") != "conservar" or checked.get("sha256_master") != report.get("sha256_master"):
                return None
        if not all((delivery_dir / name).stat().st_size for name in (MASTER, "PORTADA_TIKTOK_916.jpg")):
            return None
        master_hash = digest(delivery_dir / MASTER)
        cover_hash = digest(delivery_dir / "PORTADA_TIKTOK_916.jpg")
        if (master_hash == report.get("sha256_master") and cover_hash == report.get("sha256_portada")
                and master_hash == qc.get("sha256_master", qc.get("visual_originality", {}).get("sha256"))
                and cover_hash == qc.get("sha256_portada", cover_hash)):
            return master_hash, cover_hash
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        pass
    return None


def confirms_saved_delivery(delivery_dir, hashes=None, target=None):
    from visual_originality import MASTER, digest
    receipt_path = delivery_dir / "WHATSAPP_RECIBO.json"
    if hashes is None:
        try:
            hashes = digest(delivery_dir / MASTER), digest(delivery_dir / "PORTADA_TIKTOK_916.jpg")
        except OSError:
            return False
    master_hash, cover_hash = hashes
    try:
        saved = json.loads(receipt_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = None
    if _confirms_package(saved, master_hash, cover_hash):
        if target:
            return hashlib.sha256(target.encode()).hexdigest() == saved.get("destinatario_sha256")
        if not saved.get("destinatario_sha256"):
            return True  # Los primeros recibos del dueño aún carecen de esta huella.
        try:
            owner = json.loads((Path.home() / ".whatsapp_owner.json").read_text(encoding="utf-8"))["ownerWid"]
            if hashlib.sha256(owner.encode()).hexdigest() == saved["destinatario_sha256"]:
                return True
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            pass  # El bot puede volver a comprobar el destinatario.

    return False


@contextmanager
def delivery_lock(delivery_dir: Path):
    with (delivery_dir / ".whatsapp.lock").open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        yield


def request_delivery(folder, progress=None):
    from reintento_diseno import save
    with delivery_lock(folder):
        record = {"pedido": progress.path.stem, "target": progress.data.get("target")} if progress else {}
        save(folder / "WHATSAPP_PENDIENTE", record)


def send_whatsapp_delivery(
    delivery_dir: Path,
    max_retries: int = 3,
    retry_delay: float = 3.0,
    send_text_fallback: bool = True,
) -> bool:
    """Todos los emisores automáticos comprueban la orden dentro del mismo cerrojo."""
    with delivery_lock(delivery_dir):
        return _send_whatsapp_delivery_locked(delivery_dir, max_retries, retry_delay, send_text_fallback)


def _send_whatsapp_delivery_locked(
    delivery_dir: Path,
    max_retries: int = 3,
    retry_delay: float = 3.0,
    send_text_fallback: bool = True,
) -> bool:
    """
    Envía el paquete completo de entrega a WhatsApp (Portada 9:16 + Vídeo MP4 + Copy/Hashtags).
    Devuelve True ÚNICAMENTE si el adjunto multimedia fue entregado por `/send-delivery`.
    Si falla tras reintentos, envía aviso honesto de respaldo (opcional) y devuelve False
    para permitir reintentos posteriores sin confundir texto con adjunto MP4.
    """
    hashes = _reviewed_package_hashes(delivery_dir)
    if not hashes:
        print(f"[MONITOR] Entrega bloqueada. Comprueba el máster, la portada y sus informes: {delivery_dir.name}")
        return False
    master_hash, cover_hash = hashes
    receipt_path = delivery_dir / "WHATSAPP_RECIBO.json"
    try:
        raw = (delivery_dir / "WHATSAPP_PENDIENTE").read_text(encoding="utf-8").strip()
        intent = json.loads(raw) if raw else {}
        if not isinstance(intent, dict):
            return False
        job = intent.get("pedido")
        if job:
            from control_turno import state_directory
            if not isinstance(job, str) or not re.fullmatch(r"\d+-[0-9a-f-]{36}", job):
                return False
            queue = state_directory() / "pedidos"
            if any((queue / (job + suffix)).is_file() for suffix in (".cancelado", ".cancelacion")):
                return False
        target = intent.get("target") or ""
    except ValueError:
        return False
    except FileNotFoundError:
        target = None
    if confirms_saved_delivery(delivery_dir, hashes, target):
        return True

    if target is None:
        return False

    # El bot puede recuperar el acuse histórico del MP4 y confirmar únicamente la portada pendiente.
    payload = {"deliveryDir": str(delivery_dir.resolve())}
    if target:
        payload["expectedOwner"] = target
    data = json.dumps(payload).encode("utf-8")
    attempts = max(1, int(max_retries))
    for attempt in range(1, attempts + 1):
        try:
            req = urllib.request.Request(
                "http://127.0.0.1:5050/send-delivery",
                data=data,
                headers={"Content-Type": "application/json", "User-Agent": "TikTokRadarMonitor/2.0"},
            )
            with urllib.request.urlopen(req, timeout=300) as resp:
                status_code = getattr(resp, "status", 200)
                receipt = json.load(resp)
                if (status_code != 200 or not _confirms_package(receipt, master_hash, cover_hash)
                        or receipt.get("success") is not True
                        or receipt.get("deliveryDir") != payload["deliveryDir"]
                        or (target and receipt.get("destinatario_sha256") != hashlib.sha256(target.encode()).hexdigest())):
                    raise ValueError("El bot aún no confirma esta portada y este MP4.")
                if _reviewed_package_hashes(delivery_dir) != hashes:
                    return False
                # El recibo acompaña al vídeo incluso después de que cron retire el pendiente.
                record = {key: receipt[key] for key in ("sha256_master", "messageId", "ack",
                                                        "sha256_portada", "portada_messageId", "portada_ack")}
                if receipt.get("destinatario_sha256"):
                    record["destinatario_sha256"] = receipt["destinatario_sha256"]
                record["comprobado_utc"] = datetime.now(timezone.utc).isoformat()
                out = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=delivery_dir, delete=False)
                receipt_tmp = Path(out.name)
                try:
                    with out:
                        json.dump(record, out, indent=2)
                        out.write("\n")
                    receipt_tmp.replace(receipt_path)
                finally:
                    receipt_tmp.unlink(missing_ok=True)
                print(f"[MONITOR] ✅ Documento MP4 confirmado por WhatsApp: {delivery_dir.name}")
                return True
        except urllib.error.HTTPError as exc:
            print(f"[MONITOR] Aviso HTTP {exc.code} en /send-delivery (intento {attempt}/{attempts}): {exc}")
            if exc.code in (400, 404):
                break
        except Exception as e:
            print(f"[MONITOR] Aviso conectando a /send-delivery (intento {attempt}/{attempts}): {e}")
        if attempt < attempts and retry_delay > 0:
            time.sleep(retry_delay)

    # Fallback honesto: notificar que el máster está listo pero el adjunto MP4 quedó pendiente de reenvío
    if send_text_fallback:
        send_whatsapp(
            f"⚠️ *MÁSTER TERMINADO PERO ADJUNTO MP4 PENDIENTE*\n"
            f"📁 Carpeta: `{delivery_dir.name}`\n"
            f"✅ Vídeo renderizado y aprobado por QC, pero falló temporalmente la subida del archivo a WhatsApp.\n"
            f"💡 El sistema puede reintentarlo o escribe *!video* para recibir el MP4 como documento."
        )
    return False


def send_whatsapp(message: str, media_path: Optional[str] = None) -> bool:
    """Envía un mensaje o archivo directamente a WhatsApp usando primero el Bot Propio en AWS (puerto 5050),
    con fallback a CallMeBot o Twilio si el bot propio no está activo."""
    # 1. Intentar con el Bot Propio Nativo en localhost:5050 (Sin intermediarios)
    try:
        payload = {"message": message}
        if media_path:
            if not Path(media_path).is_file():
                return False
            payload["mediaPath"] = str(Path(media_path).resolve())
            if Path(media_path).suffix.lower() == ".mp4":
                payload["asDocument"] = True
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            "http://127.0.0.1:5050/send",
            data=data,
            headers={"Content-Type": "application/json", "User-Agent": "TikTokRadarMonitor/2.0"},
        )
        with urllib.request.urlopen(req, timeout=120 if media_path else 8) as resp:
            if resp.status == 200:
                return True
    except Exception:
        pass  # Si el bot local aún no está activo, usar fallback
    if media_path:
        return False  # Los proveedores de respaldo configurados aquí solo transmiten texto.

    # 2. Fallback a configuración tradicional (CallMeBot / Twilio)
    cfg = load_config()
    provider = cfg.get("provider", "callmebot")
    phone = cfg.get("phone", "").strip()
    apikey = cfg.get("apikey", "").strip()

    if not phone:
        print(f"[WHATSAPP-DRY-RUN] No se configuró número ni bot local activo. Mensaje:\n{message}\n")
        return False

    try:
        if provider == "callmebot":
            clean_phone = re.sub(r"[^\d+]", "", phone)
            encoded_text = urllib.parse.quote(message)
            url = f"https://api.callmebot.com/whatsapp.php?phone={clean_phone}&text={encoded_text}&apikey={apikey}"
            req = urllib.request.Request(url, headers={"User-Agent": "TikTokRadarBot/1.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status == 200
        elif provider == "twilio":
            sid = cfg.get("twilio_sid", "")
            token = cfg.get("twilio_token", "")
            from_num = cfg.get("twilio_from", "whatsapp:+14155238886")
            to_num = f"whatsapp:{phone}" if not phone.startswith("whatsapp:") else phone
            url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
            data = urllib.parse.urlencode({"To": to_num, "From": from_num, "Body": message}).encode("utf-8")
            req = urllib.request.Request(url, data=data)
            auth_str = f"{sid}:{token}".encode("ascii")
            req.add_header("Authorization", f"Basic {base64.b64encode(auth_str).decode('ascii')}")
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status in (200, 201)
    except Exception as e:
        print(f"[WHATSAPP ERROR] Falló al enviar mensaje: {e}", flush=True)
        return False
    return False


def ask_agy(prompt: str) -> str:
    """Ejecuta una consulta al agente Antigravity instalado en el servidor usando --dangerously-skip-permissions."""
    agy_bin = shutil_which("agy") or os.path.expanduser("~/.local/bin/agy")
    if not os.path.exists(agy_bin):
        return f"Error: No se encontró el binario 'agy' en {agy_bin}."

    try:
        cmd = [
            agy_bin,
            "--dangerously-skip-permissions",
            "-p",
            f"Eres el supervisor del servidor AWS en ~/TIKTOK-NEWS. Responde de forma muy concisa para WhatsApp: {prompt}",
        ]
        proc = subprocess.run(
            cmd,
            cwd=str(ROOT_DIR),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=120,
        )
        out = proc.stdout.strip()
        if not out and proc.stderr:
            out = f"Aviso de agy: {proc.stderr[:200]}"
        return out or "Antigravity procesó la solicitud pero no generó texto de salida."
    except Exception as e:
        return f"Error al ejecutar agy: {e}"


def shutil_which(cmd: str) -> Optional[str]:
    import shutil
    return shutil.which(cmd)


def _get_planned_shots_count(delivery_dir: Path) -> int:
    for fname, key in (
        ("metadata.json", "shots"),
        ("metadata.json", "storyboard"),
        ("PROMPTS_PRODUCCION.json", "planos"),
    ):
        fpath = delivery_dir / fname
        if fpath.exists():
            try:
                data = json.loads(fpath.read_text(encoding="utf-8"))
                items = data.get(key)
                if isinstance(items, list) and len(items) > 0:
                    return len(items)
            except Exception:
                pass
    return 13


def scan_delivery_state(cur_dir: Path, state: Dict[str, Any], notify: bool = True) -> None:
    """Actualiza el estado por entrega activa, reiniciando al cambiar de carpeta."""
    if state.get("active_dir") != cur_dir.name:
        state["active_dir"] = cur_dir.name
        state["reported_shots"] = set()
        state["reported_final"] = False
        state["fallback_notified"] = False

    reported_shots = state["reported_shots"]
    total_shots = _get_planned_shots_count(cur_dir)

    shots_dir = cur_dir / "shots"
    if shots_dir.exists():
        for shot_file in sorted(shots_dir.glob("SH*.mp4")):
            shot_id = shot_file.stem
            if shot_id not in reported_shots and flow_video_duration(shot_file) > 0:
                reported_shots.add(shot_id)
                if notify:
                    print(f"[MONITOR] {shot_id} verificado ({len(reported_shots)}/{total_shots} planos).")

    final_mp4 = cur_dir / "NOTICIERO_FINAL_62S.mp4"
    if final_mp4.is_file() and (cur_dir / "WHATSAPP_PENDIENTE").is_file() and not state["reported_final"]:
        if read_qc_summary(cur_dir / "QC_AUDIT_REPORT.json")["failed"]:
            return
        if not notify:
            return
        print(f"[MONITOR] Notificando y enviando MÁSTER FINAL + PORTADA 9:16 + HASHTAGS para {cur_dir.name}...")
        already_warned = bool(state.get("fallback_notified", False))
        delivered = (
            send_whatsapp_delivery(cur_dir, send_text_fallback=False)
            if already_warned
            else send_whatsapp_delivery(cur_dir)
        )
        if delivered:
            state["reported_final"] = True
        else:
            state["fallback_notified"] = True


def monitor_loop(poll_interval: int = 10) -> None:
    """Registra el avance local y atiende las entregas finales pendientes."""
    print("Iniciando Monitor de WhatsApp para TikTok Radar...", flush=True)

    state: Dict[str, Any] = {
        "active_dir": None,
        "reported_shots": set(),
        "reported_final": False,
    }
    first_pass = True

    while True:
        try:
            if ENTREGAS_DIR.exists():
                latest_dirs = sorted(
                    [d for d in ENTREGAS_DIR.iterdir() if d.is_dir() and (d / "metadata.json").exists()],
                    key=lambda x: x.stat().st_mtime,
                    reverse=True,
                )
                if latest_dirs:
                    # En arranque inicial sembramos lo ya existente para no reenviar alertas viejas
                    scan_delivery_state(latest_dirs[0], state, notify=not first_pass)
            first_pass = False
        except Exception as e:
            print(f"[MONITOR AVISO] {e}", flush=True)

        time.sleep(poll_interval)


def parse_webhook_payload(raw_body: str) -> tuple[str, str]:
    """Extrae (mensaje, remitente) soportando form-urlencoded Twilio (Body/From) y genérico (text/phone)."""
    parsed = urllib.parse.parse_qs(raw_body or "")
    incoming_vals = parsed.get("Body") or parsed.get("text") or [""]
    from_vals = parsed.get("From") or parsed.get("phone") or [""]
    incoming_msg = str(incoming_vals[0]).strip() if incoming_vals else ""
    from_number = str(from_vals[0]).strip() if from_vals else ""
    return incoming_msg, from_number


def authorized_webhook(body, headers, sender, cfg):
    def phone_number(value):
        value = str(value or "").removeprefix("whatsapp:").strip()
        return value.lstrip("+") if re.fullmatch(r"\+?[0-9]+", value) else ""

    owner = phone_number(cfg.get("phone") or os.getenv("WHATSAPP_PHONE"))
    if not owner or phone_number(sender) != owner:
        return False
    token = os.getenv("WHATSAPP_WEBHOOK_TOKEN", "")
    bearer = headers.get("Authorization", "").encode()
    if token and hmac.compare_digest(bearer, f"Bearer {token}".encode()):
        return True
    url = os.getenv("TWILIO_WEBHOOK_URL", "")
    secret = cfg.get("twilio_token") or os.getenv("TWILIO_TOKEN")
    signature = headers.get("X-Twilio-Signature", "")
    if not (url.startswith("https://") and secret and signature):
        return False
    fields = urllib.parse.parse_qs(body, keep_blank_values=True)
    # Para esta ruta se espera un solo valor por campo firmado.
    if any(len(values) != 1 for values in fields.values()):
        return False
    signed = url + "".join(key + fields[key][0] for key in sorted(fields))
    expected = base64.b64encode(hmac.digest(secret.encode(), signed.encode(), "sha1"))
    return hmac.compare_digest(expected, signature.encode())


class WhatsAppWebhookHandler(BaseHTTPRequestHandler):
    """Maneja mensajes entrantes de WhatsApp para responder usando agy."""

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            self.send_error(400)
            return
        if not 0 < length <= 65536:
            self.send_error(413 if length > 65536 else 400)
            return
        body = self.rfile.read(length).decode("utf-8", errors="replace")
        incoming_msg, from_number = parse_webhook_payload(body)
        if not authorized_webhook(body, self.headers, from_number, load_config()):
            self.send_error(403)
            return

        if incoming_msg:
            answer = ask_agy(incoming_msg)
            reply = f"🤖 *Respuesta de Antigravity (AWS):*\n{answer}"
            send_whatsapp(reply)

        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"OK")

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"WhatsApp Bot Active for TikTok Radar")


def run_webhook_server(port: int = 5055):
    server = HTTPServer(("127.0.0.1", port), WhatsAppWebhookHandler)
    print(f"Servidor Webhook de WhatsApp escuchando en puerto {port}...", flush=True)
    server.serve_forever()


def send_pending_deliveries() -> bool:
    """Reintenta solo los montajes solicitados. Mantiene cada marca hasta confirmar ambos adjuntos."""
    complete = True
    for marker in sorted(ENTREGAS_DIR.glob("*/WHATSAPP_PENDIENTE")):
        if marker.is_symlink() or marker.parent.is_symlink():
            continue
        try:
            with delivery_lock(marker.parent):
                if not marker.is_file():
                    continue
                if _send_whatsapp_delivery_locked(marker.parent, max_retries=1, send_text_fallback=False):
                    marker.unlink(missing_ok=True)
                else:
                    complete = False
        except OSError as exc:
            print(f"[MONITOR] Sigue pendiente {marker.parent.name} ({exc})", flush=True)
            complete = False
    return complete


def main():
    parser = argparse.ArgumentParser(description="Monitor y Bot de WhatsApp para TikTok Radar")
    parser.add_argument("--solo-pendientes", action="store_true", help="Procesar las entregas pendientes y salir")
    parser.add_argument("--test-msg", type=str, default=None, help="Enviar mensaje de prueba y salir")
    parser.add_argument("--server", action="store_true", help="Iniciar servidor webhook para preguntas bidireccionales")
    parser.add_argument("--port", type=int, default=5055, help="Puerto para webhook")
    args = parser.parse_args()

    if args.solo_pendientes:
        sys.exit(0 if send_pending_deliveries() else 1)

    if args.test_msg:
        ok = send_whatsapp(args.test_msg)
        print("Mensaje enviado con éxito." if ok else "Fallo al enviar mensaje.")
        sys.exit(0 if ok else 1)

    if args.server:
        import threading
        t = threading.Thread(target=monitor_loop, daemon=True)
        t.start()
        run_webhook_server(args.port)
    else:
        monitor_loop()


if __name__ == "__main__":
    main()
