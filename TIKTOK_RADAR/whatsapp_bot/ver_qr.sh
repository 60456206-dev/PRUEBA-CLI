#!/usr/bin/env bash
# Ejecutar desde una terminal privada del usuario del bot.
set -eu
cd "$(dirname "${BASH_SOURCE[0]}")"
python3 - <<'PY'
import json
import sys
import time
from pathlib import Path
from urllib.request import urlopen

def check_status():
    try:
        with urlopen("http://127.0.0.1:5050/status", timeout=5) as response:
            state = json.load(response)
    except (OSError, ValueError):
        raise SystemExit("El servicio de WhatsApp aún no responde.")
    if state.get("unreadRecovery") == "wrong_account":
        raise SystemExit("Esa cuenta no corresponde al bot registrado. Los envíos están bloqueados.")
    return state


def follow_local_qr(status):
    if not sys.stdout.isatty():
        raise SystemExit("Abre el QR en una terminal privada del Codespace.")
    qr = Path.home() / ".wwebjs_auth" / "qr_ascii.txt"
    previous = None
    print("\033[?1049h\033[?25l", end="", flush=True)
    try:
        while not status.get("ready"):
            screen = "Esperando a WhatsApp…"
            if status.get("hasQR"):
                screen = "Esperando un QR nuevo…"
                try:
                    # Después del primer QR, WhatsApp cambia el código cada 20 segundos.
                    if time.time() - qr.stat().st_mtime < 20:
                        screen = "WhatsApp del bot → Dispositivos vinculados → Vincular\n" + qr.read_text()
                except FileNotFoundError:
                    pass  # El bot retira el QR al cambiar el código o al autenticarse.
            if screen != previous:
                print("\033[H\033[2J\033[97;40m" + screen + "\033[0m", end="", flush=True)
                previous = screen
            time.sleep(1)
            status = check_status()
    except KeyboardInterrupt:
        raise SystemExit("El bot sigue en segundo plano.")
    finally:
        print("\033[0m\033[?25h\033[?1049l", end="", flush=True)
    print("WhatsApp conectado. El bot comprobará las entregas pendientes.")


status = check_status()
if status.get("ready"):
    print("WhatsApp ya está conectado.")
elif status.get("deliveryOnly"):
    follow_local_qr(status)
elif status.get("hasQR"):
    qr = Path("qr_ascii.txt")
    try:
        if time.time() - qr.stat().st_mtime < 75:
            print("WhatsApp → Dispositivos vinculados → Vincular un dispositivo")
            print(qr.read_text())
        else:
            print("El código ha caducado. Vuelve a ejecutar el comando en unos segundos.")
    except FileNotFoundError:
        print("El código está cambiando. Vuelve a ejecutar el comando en unos segundos.")
else:
    print("Vinculación en curso. Vuelve a comprobar el estado en unos segundos.")
PY
