#!/usr/bin/env bash
# Ensayo local de SRT. Solo acepta conexiones de esta misma computadora.
set -eu
cd -- "$(dirname -- "$0")"
imagen=KF3_PLANO_MEDIO_EXPLICANDO_50MM.jpg
if [[ ! -f "$imagen" ]]; then
    imagen="../../03_character_sheet/$imagen"
fi
audio=Piano_a_pedido_del_chat.mp3
if [[ ! -r "$imagen" || ! -r "$audio" ]]; then
    echo 'Falta la imagen o el piano. Extrae todo el ZIP en la misma carpeta.' >&2
    exit 1
fi
if ! command -v ffmpeg >/dev/null ||
   ! ffmpeg -hide_banner -protocols | grep -qw srt ||
   ! ffmpeg -hide_banner -encoders | grep -qw libx264; then
    echo 'Necesitas FFmpeg con SRT y libx264. Revisa el paquete ffmpeg de tu distribución.' >&2
    exit 1
fi
cat <<'AYUDA'
Esperando a OBS en esta computadora. Puedes cancelar con Ctrl+C.
En Fuentes, pulsa + y añade una Fuente multimedia. Desmarca Archivo local.
En Entrada pega la línea siguiente.
srt://127.0.0.1:9000?mode=caller
En Formato de entrada escribe mpegts. Pulsa Aceptar.
Verás el retrato fijo y el medidor de audio del piano durante unos 30 segundos.
No hace falta pulsar Iniciar transmisión. Para repetir el ensayo, vuelve a ejecutar el script.
AYUDA
exec ffmpeg -hide_banner -loglevel error -stats \
    -re -loop 1 -framerate 30 -i "$imagen" -stream_loop -1 -i "$audio" \
    -t 30 -vf scale=720:1280 -pix_fmt yuv420p -c:v libx264 -preset ultrafast \
    -tune zerolatency -g 30 -c:a aac -ar 48000 -b:a 128k \
    -f mpegts 'srt://127.0.0.1:9000?mode=listener&pkt_size=1316'
