#!/usr/bin/env bash
# Ejecutar desde una terminal privada del usuario del bot.
set -eu
cd "$(dirname "${BASH_SOURCE[0]}")"
python3 - <<'PY'
import json
import time
from pathlib import Path
from urllib.request import urlopen

try:
    with urlopen("http://127.0.0.1:5050/status", timeout=5) as response:
        status = json.load(response)
except (OSError, ValueError):
    raise SystemExit("El servicio de WhatsApp aún no responde.")
if status.get("ready"):
    print("WhatsApp ya está conectado.")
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
