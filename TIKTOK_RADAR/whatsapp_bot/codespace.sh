#!/usr/bin/env bash
# Un solo cliente local por Codespace, sin consumir los pedidos que procesa AWS.
set -euo pipefail
umask 077
bot_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
private_dir="$HOME/.local/state/tiktok-radar/whatsapp-codespace"
mkdir -p "$private_dir"
chmod 700 "$private_dir"
cd "$private_dir"

if [[ ! -f "$HOME/.whatsapp_owner.json" ]]; then
  echo 'Falta la configuración privada del titular de TikTok Radar.' >&2
  exit 1
fi
if [[ ! -f "$bot_dir/node_modules/whatsapp-web.js/package.json" ]]; then
  npm ci --prefix "$bot_dir" --ignore-scripts --no-audit --no-fund
fi

if ! curl -fsS -o /dev/null --max-time 3 http://127.0.0.1:5050/status 2>/dev/null; then
  WA_DELIVERY_ONLY=1 PORT=5050 TIKTOK_WORKSPACE_DIR="$(dirname "$bot_dir")" \
    setsid -f flock -n -F bot.lock node "$bot_dir/bot.js" >>bot.log 2>&1 </dev/null
fi

python3 - <<'PY'
import json
import time
from urllib.request import urlopen

for _ in range(90):
    try:
        with urlopen("http://127.0.0.1:5050/status", timeout=2) as response:
            status = json.load(response)
    except (OSError, ValueError):
        status = None
    if status is not None:
        if status.get("deliveryOnly") is not True:
            raise SystemExit("El puerto 5050 ya está ocupado por otro servicio.")
        if status.get("unreadRecovery") == "wrong_account":
            raise SystemExit("La cuenta vinculada no corresponde al bot. Envíos bloqueados.")
        if status.get("ready") or status.get("hasQR"):
            break
    time.sleep(1)
else:
    raise SystemExit("WhatsApp no está listo. Comprueba ~/.local/state/tiktok-radar/whatsapp-codespace/bot.log")
PY
if [[ "${1:-}" != "--iniciar" ]]; then
  exec bash "$bot_dir/ver_qr.sh"
fi
