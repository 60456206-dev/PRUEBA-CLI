#!/usr/bin/env python3
"""
TIKTOK RADAR · Generador y Gestor de Audio de Alta Fidelidad (Broadcast)
1. Locución: Voz humana de estudio vía Gemini TTS (`gemini-3.8-flash-tts`, voz `Charon` con
   respaldo automático `gemini-3.1-flash-tts-preview` / `gemini-2.5-flash-preview-tts`),
   alineación acústica DP palabra a palabra (`WORD_BOUNDARIES.json`) y fallback Edge-TTS / ElevenLabs.
2. Música y Foley: Epidemic Sound MCP API con descarga y caché de stems (BASS + INSTRUMENTS) y SFX de estudio.
"""

import asyncio
import base64
import concurrent.futures
import difflib
import fcntl
import gc
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
import wave
from functools import partial
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

if __package__:
    from . import karlo_voice
    from .caption_timing import script_spans
    from .media_timing import probe_duration as media_duration
else:
    import karlo_voice
    from caption_timing import script_spans
    from media_timing import probe_duration as media_duration

# Cargar .env si existe
for env_path in [
    Path.home() / ".api_keys.env",
    Path(__file__).resolve().parent.parent / ".env",
    Path(__file__).resolve().parent.parent.parent / ".env",
]:
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("export "):
                line = line[7:]
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
EPIDEMIC_SOUND = os.getenv("EPIDEMIC_SOUND", "")

MCP_URL = "https://www.epidemicsound.com/a/mcp-service/mcp"
ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "config_produccion.json"
DEFAULT_ASSETS_DIR = ROOT_DIR / "audio_assets"
DEFAULT_ASSETS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_LOCUCION_CONFIG: Dict[str, Any] = {
    "motor_principal": "gemini",
    "acento": "es-PE (Peruano coloquial cercano)",
    "voz_gemini": "Puck",
    "voz_gemini_fallback": "Puck",
    "gemini_models": [
        "gemini-3.8-flash-tts",
        "gemini-3.8-flash-lite-tts",
        "gemini-3.1-flash-tts-preview",
        "gemini-2.5-flash-preview-tts",
    ],
    "voz_edge": "en-US-AndrewMultilingualNeural",
    "rate_edge": "+6%",
    "pitch_edge": "+0Hz",
    "tighten_silencios": False,
    "palabras_objetivo": "220-236",
    "elevenlabs_enabled": False,
    "elevenlabs_voice_id": "pNInz6obpgDQGcFmaJgB",
    "elevenlabs_model_id": "eleven_multilingual_v2",
    "elevenlabs_stability": 0.40,
    "elevenlabs_similarity_boost": 0.78,
    "elevenlabs_style": 0.42,
    "elevenlabs_speed": 1.04,
}

DEFAULT_PERUVIAN_COLLOQUIAL_STYLE = (
    "Chico peruano de Lima (28 a 32 años) con acento peruano 100% auténtico, natural y coloquial — "
    "cadencia limeña/peruana genuina, cálida, cercana y súper familiar, como conversando en confianza con un amigo "
    "o contando una historia increíble frente a cámara en YouTube/TikTok (cero locutor acartonado de noticiero, "
    "cero formalidad rígida, cero acento mexicano, colombiano ni español). "
    "Habla con energía real, ágil y fluida (alrededor de 185 a 195 palabras por minuto; NADA lento ni arrastrado, "
    "tampoco atropellado), con entonación viva y expresiva en cada giro de la historia, énfasis orgánico en los datos clave "
    "y respiraciones suaves y limpias en micrófono de estudio sin jadeos ruidosos."
)
DEFAULT_COSTA_RICA_STYLE = DEFAULT_PERUVIAN_COLLOQUIAL_STYLE
DEFAULT_HUMAN_NARRATOR_STYLE = DEFAULT_PERUVIAN_COLLOQUIAL_STYLE


def load_locucion_config() -> Dict[str, Any]:
    """Lee la configuración de locución desde config_produccion.json con valores peruanos coloquiales."""
    cfg = dict(DEFAULT_LOCUCION_CONFIG)
    if CONFIG_PATH.exists():
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            loc = raw.get("locucion")
            if isinstance(loc, dict):
                cfg.update(loc)
        except Exception:
            pass
    return cfg


BOUNDARY_FILES = ("WORD_BOUNDARIES.json", "SENTENCE_BOUNDARIES.json")


def _clear_stale_boundaries(output_path: Path) -> None:
    """Elimina marcas previas de palabras/oraciones antes de una nueva síntesis."""
    for name in BOUNDARY_FILES:
        (output_path.parent / name).unlink(missing_ok=True)


VOICE_PROFILE = "PERFIL_LOCUCION.json"


def write_voice_profile(path, data):
    data = {**data, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    path.with_name(VOICE_PROFILE).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def read_voice_profile(path):
    profile_path = path.with_name(VOICE_PROFILE)
    if not profile_path.is_file():
        return {}
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    if profile["sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
        raise ValueError("El perfil de locución corresponde a otra toma.")
    return profile


def _publish_voice_take(take: Path, destination: Path) -> None:
    """Instala la toma y sus marcas, incluso si dos síntesis terminan a la vez."""
    directory = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        # Una interrupción puede dejar marcas por reconstruir, nunca las de la voz anterior.
        _clear_stale_boundaries(destination)
        destination.with_name(VOICE_PROFILE).unlink(missing_ok=True)
        take.replace(destination)
        for name in (*BOUNDARY_FILES, VOICE_PROFILE):
            marks = take.parent / name
            if marks.is_file():
                marks.replace(destination.parent / name)
    finally:
        os.close(directory)


def _run_coro_sync(coro: Any) -> Any:
    """Ejecuta una corrutina incluso si ya existe un event loop activo en el hilo actual."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()

# ==============================================================================
# Catálogo Maestro de Soundtracks Cinematográficos Epidemic Sound por Categoría
# Seleccionados y arreglados a ~65s FULL (tambores + cuerdas + clímax)
# ==============================================================================
GENRE_SOUNDTRACK_CATALOG = {
    "G3_IA_HARDWARE": {
        "title": "Observatory",
        "artist": "Out To The World",
        "bpm": 128,
        "style": "Modern Investigative Documentary / Energetic Tech Synth & Crisp Drums",
        "id": "0c47304b-4e50-43b2-8230-2397e7991316",
        "full_file": "G3_TECH_OBSERVATORY_64S_FULL.mp3",
        "bass_file": "G3_TECH_STYLE_BASS.mp3",
        "inst_file": "G3_TECH_STYLE_INSTRUMENTS.mp3",
    },
    "G2_CIBERATAQUES": {
        "title": "Dark Future Rock Beat",
        "artist": "Def Lev",
        "bpm": 100,
        "style": "Cyberpunk Dark Thriller / Driving Electronic Pulse & Heavy Drums",
        "id": "db5e6eb9-deb3-46dc-85a8-664f08902fb8",
        "full_file": "G2_CYBER_DARKFUTURE_64S_FULL.mp3",
        "bass_file": "G2_CYBER_DEADLOCK_BASS.mp3",
        "inst_file": "G2_CYBER_DEADLOCK_INSTRUMENTS.mp3",
    },
    "G1_AVIACION": {
        "title": "One",
        "artist": "Hampus Naeselius",
        "bpm": 125,
        "style": "Cinematic Action Thriller / Hans Zimmer Style Tension Strings & Drums",
        "id": "171be0bd-6cbe-4932-bff8-1b8129c471f0",
        "full_file": "G1_AVIATION_ONE_64S_FULL.mp3",
        "bass_file": "G1_AVIATION_TRACE_BASS.mp3",
        "inst_file": "G1_AVIATION_TRACE_INSTRUMENTS.mp3",
    },
    "G4_ESPACIO": {
        "title": "Last Frontier",
        "artist": "Hampus Naeselius",
        "bpm": 87,
        "style": "Epic Cosmic Documentary / Interstellar Style Strings & Orchestral Climax",
        "id": "10cdcb7d-e251-444a-af68-4f989b23a593",
        "full_file": "G4_SPACE_LASTFRONTIER_64S_FULL.mp3",
        "bass_file": "G4_SPACE_MINDSCAPE_BASS.mp3",
        "inst_file": "G4_SPACE_MINDSCAPE_INSTRUMENTS.mp3",
    },
}

# Stems y SFX complementarios
EPIDEMIC_PRESETS = {
    "music": [
        ("NEWS_THRILLER_BASS", "55900695-564d-45bd-bde7-672cca5e827e", "BASS", "Oro (Bass) - Tensión oscura de noticiero"),
        ("NEWS_THRILLER_INSTRUMENTS", "55900695-564d-45bd-bde7-672cca5e827e", "INSTRUMENTS", "Oro (Instruments) - Pulso rítmico"),
        ("PULSE_ACTION_BASS", "87893ebf-9476-46ff-9cc1-f1227748c791", "BASS", "Shifting Ground (Bass) - Urgencia táctica"),
        ("PULSE_ACTION_INSTRUMENTS", "87893ebf-9476-46ff-9cc1-f1227748c791", "INSTRUMENTS", "Shifting Ground (Instruments) - Cuerdas de alerta"),
    ],
    "sfx": [
        ("SFX_RISER_LOW", "e705e6f7-6b2b-4083-99de-2ef6327a6771", "Designed Riser Low - Subida de tensión antes del corte"),
        ("SFX_DARK_BOOM", "582229d4-ce16-4e09-8c9e-6b0d9ecace82", "Cinematic Dark Boom - Impacto en transiciones clave"),
        ("SFX_RUMBLE_RISING", "bfaede35-d903-46d5-9c01-548e591177d3", "Low Rising Rumble - Tensión continua de fondo"),
    ]
}


def _resolve_genre_soundtrack_key(genre: str) -> str:
    """Mapea el género o pilar educativo a la clave canónica de GENRE_SOUNDTRACK_CATALOG."""
    genre_upper = (genre or "G1").upper()
    if genre_upper.startswith("E1") or "CIENCIA_CUERPO" in genre_upper or "CUERPO" in genre_upper:
        return "G1_AVIACION"
    if genre_upper.startswith("E2") or "HISTORIA" in genre_upper or "SUPERVIVENCIA" in genre_upper:
        return "G2_CIBERATAQUES"
    if genre_upper.startswith("E3") or "INGENIERIA" in genre_upper or "MENTE" in genre_upper:
        return "G3_IA_HARDWARE"
    if genre_upper.startswith("E4") or "PARADOJA" in genre_upper or "ABISAL" in genre_upper:
        return "G4_ESPACIO"
    if any(k in genre_upper for k in ["G1", "AVIACION", "AVIACIÓN", "MAYDAY", "VUELO", "AEREO", "AÉREO", "AVION", "AVIÓN", "ACCIDENTE"]):
        return "G1_AVIACION"
    if any(k in genre_upper for k in ["G2", "CIBER", "HACKER", "CYBER", "RANSOMWARE"]):
        return "G2_CIBERATAQUES"
    if any(k in genre_upper for k in ["G4", "ESPACIO", "NASA", "ORBITA", "ÓRBITA", "CIENCIA", "STARSHIP"]):
        return "G4_ESPACIO"
    if any(k in genre_upper for k in ["G3", "ROBOTICA", "ROBÓTICA", "HARDWARE", "CHIP", "SEMICONDUCTOR"]) or re.search(r"\bIA\b|\bAI\b", genre_upper):
        return "G3_IA_HARDWARE"
    return "G3_IA_HARDWARE"


def _extract_mcp_json_data(res: Dict[str, Any]) -> Dict[str, Any]:
    txt = res.get("result", {}).get("content", [{}])[0].get("text", "{}")
    return json.loads(txt) if isinstance(txt, str) and txt.strip().startswith("{") else {}


def download_arranged_soundtrack_65s(
    recording_id: str,
    dest_path: Path,
    target_ms: int = 65000,
    session_id: Optional[str] = None,
) -> bool:
    """
    Solicita un arreglo automático de ~65s en Epidemic Sound (`EditRecording`) con intro, cuerpo y
    clímax comprimido para TikTok; descarga el máster FULL editado con respaldo automático a `DownloadRecording(FULL)`.
    """
    key_env = os.getenv("EPIDEMIC_SOUND") or EPIDEMIC_SOUND
    if not key_env:
        return False

    try:
        sid = session_id
        if not sid:
            sid, _ = mcp_call({
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "tiktok_radar", "version": "2.0.0"},
                },
            })

        dest_path.parent.mkdir(parents=True, exist_ok=True)
        _, edit_res = mcp_call({
            "jsonrpc": "2.0",
            "id": 81,
            "method": "tools/call",
            "params": {
                "name": "EditRecording",
                "arguments": {
                    "id": recording_id,
                    "input": {
                        "targetDurationMs": int(target_ms),
                        "downloadAudioFormat": "MP3",
                        "skipStems": True,
                        "maxResults": 1,
                    },
                },
            },
        }, sid)
        edit_data = _extract_mcp_json_data(edit_res)
        job_id = ((edit_data.get("data") or {}).get("recordingEdit") or {}).get("id")

        asset_url: Optional[str] = None
        if job_id:
            for _ in range(15):
                _, poll_res = mcp_call({
                    "jsonrpc": "2.0",
                    "id": 82,
                    "method": "tools/call",
                    "params": {"name": "PollEditRecordingJob", "arguments": {"id": job_id}},
                }, sid)
                poll_data = _extract_mcp_json_data(poll_res)
                job_obj = (poll_data.get("data") or {}).get("recordingEditJob") or {}
                status = str(job_obj.get("status") or "").upper()
                if status == "COMPLETED":
                    edit_obj = job_obj.get("edit") or (job_obj.get("edits") or [None])[0] or {}
                    edit_id = edit_obj.get("id")
                    if edit_id:
                        try:
                            _, dl_res = mcp_call({
                                "jsonrpc": "2.0",
                                "id": 83,
                                "method": "tools/call",
                                "params": {
                                    "name": "DownloadRecordingEdit",
                                    "arguments": {"input": {"jobId": job_id, "editId": edit_id}},
                                },
                            }, sid)
                            dl_data = _extract_mcp_json_data(dl_res).get("data") or {}
                            for k in ("recordingEditDownload", "downloadRecordingEdit", "recordingDownload"):
                                if isinstance(dl_data.get(k), dict) and dl_data[k].get("assetUrl"):
                                    asset_url = dl_data[k]["assetUrl"]
                                    break
                            if not asset_url:
                                m_url = re.search(r"https://[^\s\"']+\.(?:mp3|wav)[^\s\"']*", json.dumps(dl_data))
                                if m_url:
                                    asset_url = m_url.group(0)
                        except Exception:
                            asset_url = None
                    if not asset_url:
                        asset_url = edit_obj.get("fullMixPreviewUrl")
                    break
                if status in ("FAILED", "ERROR"):
                    break
                time.sleep(1.5)

        if not asset_url:
            _, full_res = mcp_call({
                "jsonrpc": "2.0",
                "id": 84,
                "method": "tools/call",
                "params": {
                    "name": "DownloadRecording",
                    "arguments": {"id": recording_id, "options": {"fileType": "MP3", "stemType": "FULL"}},
                },
            }, sid)
            full_data = _extract_mcp_json_data(full_res)
            asset_url = ((full_data.get("data") or {}).get("recordingDownload") or {}).get("assetUrl")

        if asset_url:
            tmp_dl = dest_path.with_suffix(".dl.tmp.mp3")
            download_file(asset_url, tmp_dl)
            if tmp_dl.exists() and tmp_dl.stat().st_size > 20_000:
                tmp_dl.replace(dest_path)
                return True
            tmp_dl.unlink(missing_ok=True)
    except Exception as e:
        print(f"[AUDIO-EPIDEMIC] Aviso al arreglar/descargar soundtrack 65s ({recording_id}): {e}", flush=True)
    return False


def get_genre_full_soundtrack(genre: str, target_dir: Optional[Path] = None) -> Optional[Path]:
    """
    Devuelve la ruta local del soundtrack FULL arreglado a ~65s (`*_64S_FULL.mp3`) para la categoría.
    Si no existe localmente y hay clave `EPIDEMIC_SOUND`, lo arregla y descarga vía MCP.
    """
    assets_dir = target_dir or DEFAULT_ASSETS_DIR
    key = _resolve_genre_soundtrack_key(genre)
    entry = GENRE_SOUNDTRACK_CATALOG[key]
    full_name = entry.get("full_file")
    if not full_name:
        return None
    full_path = assets_dir / full_name
    if full_path.exists() and full_path.stat().st_size > 20_000:
        return full_path
    if download_arranged_soundtrack_65s(entry["id"], full_path, target_ms=65000):
        return full_path
    return None


def get_genre_soundtrack(genre: str, target_dir: Optional[Path] = None) -> Tuple[Path, Path]:
    """
    Devuelve las rutas locales de los stems (BASS, INSTRUMENTS) oficiales de Epidemic Sound
    para el género de noticia seleccionado. Si no existen localmente, intenta descargarlos vía MCP.
    """
    assets_dir = target_dir or DEFAULT_ASSETS_DIR
    key = _resolve_genre_soundtrack_key(genre)

    entry = GENRE_SOUNDTRACK_CATALOG[key]
    bass_path = assets_dir / entry["bass_file"]
    inst_path = assets_dir / entry["inst_file"]

    # Si ya existen, retornarlos inmediatamente
    if bass_path.exists() and inst_path.exists():
        return bass_path, inst_path

    # Si falta alguno y hay credenciales de Epidemic Sound, intentar descarga
    key_env = os.getenv("EPIDEMIC_SOUND") or EPIDEMIC_SOUND
    if key_env:
        try:
            sid, _ = mcp_call({
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "tiktok_radar", "version": "2.0.0"},
                },
            })
            for stem_type, path in [("BASS", bass_path), ("INSTRUMENTS", inst_path)]:
                if not path.exists():
                    _, res = mcp_call({
                        "jsonrpc": "2.0",
                        "id": 80,
                        "method": "tools/call",
                        "params": {
                            "name": "DownloadRecording",
                            "arguments": {"id": entry["id"], "options": {"fileType": "MP3", "stemType": stem_type}},
                        },
                    }, sid)
                    txt = res["result"]["content"][0]["text"]
                    url = json.loads(txt)["data"]["recordingDownload"]["assetUrl"]
                    download_file(url, path)
            if bass_path.exists() and inst_path.exists():
                return bass_path, inst_path
        except Exception as e:
            print(f"[AUDIO-EPIDEMIC] Aviso al descargar stems de {key}: {e}", flush=True)

    # Fallback general a los archivos ya cacheados
    fb_bass = assets_dir / "NEWS_THRILLER_BASS.mp3"
    fb_inst = assets_dir / "NEWS_THRILLER_INSTRUMENTS.mp3"
    if fb_bass.exists() and fb_inst.exists():
        return fb_bass, fb_inst

    return bass_path, inst_path


def probe_duration(path: Path) -> float:
    """Devuelve cero cuando el proveedor todavía no ha producido audio legible."""
    try:
        return media_duration(path)
    except (OSError, subprocess.SubprocessError, ValueError):
        return 0.0


def _verified_voice_duration(path: Path) -> float:
    """Exige que la locución contenga audio y se pueda decodificar hasta el final."""
    duration = probe_duration(path)
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("La locución carece de duración válida.")
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-abort_on", "empty_output",
         "-i", str(path), "-map", "0:a:0", "-f", "null", "-"],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    return duration


# -----------------------------------------------------------------------------
# 1. Locución Profesional Hiperhumana con Gemini TTS
# -----------------------------------------------------------------------------

def _clean_text_for_tts(text: str) -> str:
    """Limpia marcas Markdown simples sin alterar palabras ni signos de puntuación."""
    cleaned = re.sub(r"[*_`~]+", "", text or "")
    return re.sub(r"\s+", " ", cleaned).strip()


def _wrap_pcm_as_wav(raw: bytes, mime_type: str = "") -> bytes:
    """Envuelve PCM L16 crudo en una cabecera WAV válida si la respuesta no trae RIFF."""
    if raw[:4] == b"RIFF":
        return raw
    rate_m = re.search(r"rate=(\d+)", mime_type or "", flags=re.IGNORECASE)
    sample_rate = int(rate_m.group(1)) if rate_m else 24000
    ch_m = re.search(r"channels=(\d+)", mime_type or "", flags=re.IGNORECASE)
    channels = int(ch_m.group(1)) if ch_m else 1
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(raw)
    return buf.getvalue()


def _finalize_voice_audio(raw_wav: bytes, output_path: Path) -> None:
    """
    Recorta únicamente silencio muerto inicial y final (preservando respiraciones internas)
    y exporta la locución limpia a 48 kHz de alta fidelidad.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_wav = output_path.with_suffix(".gemini_raw.wav")
    tmp_wav.write_bytes(raw_wav)
    af_trim = (
        "silenceremove=start_periods=1:start_duration=0.04:start_threshold=-46dB,"
        "areverse,silenceremove=start_periods=1:start_duration=0.04:start_threshold=-46dB,areverse,"
        "afade=t=in:st=0:d=0.008"
    )
    try:
        if output_path.suffix.lower() == ".wav":
            cmd = [
                "ffmpeg", "-y", "-i", str(tmp_wav),
                "-af", af_trim,
                "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                str(output_path),
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-i", str(tmp_wav),
                "-af", af_trim,
                "-ar", "48000", "-ac", "1", "-b:a", "256k",
                str(output_path),
            ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        if output_path.suffix.lower() == ".mp3":
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(tmp_wav), "-ar", "48000", "-b:a", "256k", str(output_path)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        else:
            output_path.write_bytes(raw_wav)
    finally:
        tmp_wav.unlink(missing_ok=True)


def _voice_gains(greeting: Path, narration: Path, balance: bool) -> Tuple[float, float]:
    """Acercar la intensidad de ambas tomas sin desplazar marcas ni saturar picos."""
    import numpy as np

    def levels(path):
        raw = subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path),
            "-map", "0:a:0", "-ar", "48000", "-ac", "1", "-f", "f32le", "-",
        ], check=True, stdout=subprocess.PIPE, timeout=90).stdout
        samples = np.frombuffer(raw, dtype="<f4")
        # Comparar ventanas de voz activa en los dos lados del empalme.
        count = min(samples.size // 2400, 160)
        if not count or not np.isfinite(samples).all():
            raise ValueError("La toma de Karlo carece de muestras válidas.")
        rms = np.sqrt(np.mean(samples[:2400*count].reshape(count,2400)**2, axis=1))
        voiced = rms[rms > .003]
        if not voiced.size:
            raise ValueError("La toma de Karlo empieza sin voz audible.")
        return float(np.percentile(voiced,75)), float(np.max(np.abs(samples)))

    reference,head_peak = levels(greeting)
    level,peak = levels(narration)
    if balance:
        # Si subir el cuerpo saturaría una cresta, bajar el saludo al nivel alcanzable.
        target = min(.92*reference, 1.41*level, .90*reference/head_peak, .90*level/peak)
        return round(target/reference, 5), round(target/level, 5)
    return .92, round(min(.94/peak, max(.71,min(1.41,.92*reference/level))),5)


def _match_narration_gain(greeting: Path, narration: Path) -> float:
    return _voice_gains(greeting, narration, balance=False)[1]


def generate_presented_speech(
    script: str, output_path: Path, *, educational=False, previous_seconds=None, **voice_options,
) -> float:
    """Monta la toma revisada de Puck y traslada las marcas originales del cuerpo del episodio."""
    presentation = karlo_voice.greeting_for(script)
    if not presentation or script == presentation.text:
        return generate_speech(script, output_path, **voice_options)
    italian = presentation == karlo_voice.SERIES_GREETING
    intro = presentation.text
    body = script[len(intro):].strip()
    greeting = ROOT_DIR / "audio_assets" / presentation.filename
    greeting_duration = probe_duration(greeting)
    if not math.isfinite(greeting_duration) or greeting_duration < presentation.marks[-1][2]:
        raise ValueError("La duración del saludo no coincide con las marcas de Karlo.")
    offset = greeting_duration + .12
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output_path.parent) as folder:
        work = Path(folder)
        body_dir = work / "cuerpo"
        body_dir.mkdir()
        narration = body_dir / "locucion.wav"
        if educational or italian:
            style = karlo_voice.narration_style(body, previous_seconds, italian=italian)
        else:
            style = voice_options.get("style") or DEFAULT_PERUVIAN_COLLOQUIAL_STYLE
            style += (
                " Empieza con curiosidad, como continuación de tu saludo. Cuenta la demostración a una sola persona. "
                "Haz una breve pausa antes del hallazgo y baja ligeramente el tono al explicar la causa. "
                "Destaca solo una palabra por idea. Lee cada cifra y su unidad juntas y cierra con calma. "
                "Respeta el texto literalmente, sin añadir otro saludo ni leer las indicaciones."
            )
        if italian:
            voice_options["target_wpm"] = karlo_voice.SERIES_WPM
            voice_options["preferred_model"] = karlo_voice.SERIES_MODEL
        generate_speech(body, narration, **{**voice_options, "style": style, "voice_gemini": "Puck",
                                            "require_gemini": True, "educational": educational})
        body_profile = read_voice_profile(narration)
        if body_profile.get("body") != {"provider": "gemini", "voice": "Puck"}:
            raise ValueError("No se acreditó una toma de Puck para el cuerpo de Karlo.")
        if italian:
            body_profile["acento"] = karlo_voice.SERIES_ACCENT
        words_path = body_dir / "WORD_BOUNDARIES.json"
        if not words_path.exists():
            if not extract_word_boundaries_whisper(narration, script=body):
                extract_word_boundaries_acoustic(narration, body)
        if not words_path.is_file():
            raise ValueError("Faltan las marcas de la narración que sigue a Karlo.")
        words = json.loads(words_path.read_text(encoding="utf-8"))
        if not words:
            raise ValueError("Faltan las marcas de la narración que sigue a Karlo.")
        if educational:
            words, events = karlo_voice.reflection_pauses(narration, body, words, offset, len(intro.split()))
            body_profile.setdefault("direction", {})["reflections"] = events
        head_gain, gain = _voice_gains(greeting, narration, balance=educational)
        mixed = work / output_path.name
        layout = "stereo" if output_path.suffix.lower() == ".wav" else "mono"
        audio_filter = (f"[0:a]aresample=48000,aformat=channel_layouts={layout},volume={head_gain},"
                        f"afade=t=out:st={greeting_duration-.020:.6f}:d=0.020,apad=pad_dur=0.12[a];"
                        f"[1:a]aresample=48000,aformat=channel_layouts={layout},volume={gain},afade=t=in:d=0.006[b];"
                        "[a][b]concat=n=2:v=0:a=1")
        subprocess.run(["ffmpeg","-nostdin","-v","error","-i",str(greeting),"-i",str(narration),
                        "-filter_complex",audio_filter,"-b:a","256k",str(mixed)],check=True)
        shifted = [{"text":word, "start":start, "end":round(end,3)}
                   for word, start, end in presentation.marks]
        for word in words:
            shifted.append({**word, "start":round(word["start"]+offset,3), "end":round(word["end"]+offset,3)})
        sentence_marks = body_dir / "SENTENCE_BOUNDARIES.json"
        sentences = _reconstruct_sentences_from_words(shifted)
        if not educational and not italian and sentence_marks.is_file():
            body_sentences = json.loads(sentence_marks.read_text(encoding="utf-8"))
            if body_sentences:
                sentences = [{"text":intro, "start":0.0, "end":shifted[1]["end"]}]
                sentences.extend({**s,"start":round(s["start"]+offset,3),"end":round(s["end"]+offset,3)}
                                 for s in body_sentences)
        for filename, rows in (("WORD_BOUNDARIES.json", shifted), ("SENTENCE_BOUNDARIES.json", sentences)):
            (work/filename).write_text(json.dumps(rows,ensure_ascii=False),encoding="utf-8")
        duration = _verified_voice_duration(mixed)
        if educational:
            script_spans(script, shifted, duration)
            script_spans(script, sentences, duration)
            body_profile["direction"].update(greeting_gain=head_gain, take_wpm=round(len(shifted)*60/duration, 1))
            if previous_seconds is not None:
                body_profile["direction"]["previous_source_seconds"] = previous_seconds
        write_voice_profile(mixed, {**body_profile, "narration_gain": gain, "greeting": {"provider": "gemini", "voice": "Puck",
                                         "sha256": hashlib.sha256(greeting.read_bytes()).hexdigest()}})
        _publish_voice_take(mixed, output_path)
        return duration


def generate_speech_gemini(
    text: str,
    output_path: Path,
    voice: str = "Puck",
    style: Optional[str] = None,
    models: Optional[List[str]] = None,
) -> bool:
    """Genera locución hiperhumana con Gemini TTS soportando esquemas 3.8 y 3.1/2.5 + PCM crudo."""
    key = os.getenv("GEMINI_API_KEY") or GEMINI_API_KEY
    if not key or not (text or "").strip():
        return False

    _clear_stale_boundaries(output_path)
    clean_text = _clean_text_for_tts(text)

    if not style:
        style = DEFAULT_COSTA_RICA_STYLE
    if re.search(r"\bKarlo\b", clean_text[:55], re.IGNORECASE):
        # Grafía fonética solo para el sintetizador. Las marcas y los subtítulos usan el guion original.
        clean_text = re.sub(r"\bKarlo\b", "Kár-lo", clean_text, flags=re.IGNORECASE)
        style += (" En la presentación, el nombre tiene dos sílabas con acento en la primera, "
                  "y termina con la vocal o, como el nombre italiano Carlo. Haz una breve pausa ahí.")

    loc_cfg = load_locucion_config()
    models_to_try = list(
        models
        or loc_cfg.get("gemini_models")
        or [
            "gemini-3.8-flash-tts",
            "gemini-3.8-flash-lite-tts",
            "gemini-3.1-flash-tts-preview",
            "gemini-2.5-flash-preview-tts",
        ]
    )

    for model in models_to_try:
        is_v38 = "3.8" in model
        if is_v38:
            body: Dict[str, Any] = {
                "contents": [{
                    "role": "user",
                    "parts": [{
                        "text": clean_text,
                        "speech_metadata": {
                            "style": style
                        }
                    }]
                }],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {
                            "voice": voice
                        }
                    }
                }
            }
        else:
            prompt_text = f"{style}\n\nLee exactamente el siguiente guion con voz humana natural:\n\n{clean_text}"
            body = {
                "contents": [{
                    "role": "user",
                    "parts": [{"text": prompt_text}]
                }],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {
                            "prebuiltVoiceConfig": {
                                "voiceName": voice
                            }
                        }
                    }
                }
            }

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )

        try:
            print(f"[AUDIO-TTS] Generando locución con {model} (Voz: {voice})...", flush=True)
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.load(resp)
            parts = data["candidates"][0]["content"]["parts"]
            inline = next(p["inlineData"] for p in parts if "inlineData" in p)
            raw = base64.b64decode(inline["data"])
            if len(raw) < 1024:
                raise RuntimeError("Respuesta de audio demasiado corta.")
            raw_wav = _wrap_pcm_as_wav(raw, inline.get("mimeType", ""))
            _finalize_voice_audio(raw_wav, output_path)

            dur = _verified_voice_duration(output_path)
            print(f"[AUDIO-TTS] ✅ Locución Gemini completada: {output_path.name} ({dur:.2f} s)", flush=True)
            return True
        except urllib.error.HTTPError as e:
            print(f"[AUDIO-TTS] ⚠️ Error HTTP {e.code} con {model}: {e}. Probando alternativa...", flush=True)
            if e.code == 429:
                time.sleep(2.0)
        except Exception as e:
            print(f"[AUDIO-TTS] ⚠️ Error con {model}: {e}. Probando alternativa...", flush=True)

    return False


def _alignment_chars_to_word_boundaries(alignment: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Convierte alignment carácter a carácter de ElevenLabs en marcas de palabra exactas."""
    chars = alignment.get("characters") or []
    starts = alignment.get("character_start_times_seconds") or []
    ends = alignment.get("character_end_times_seconds") or []
    n = min(len(chars), len(starts), len(ends))
    if n == 0:
        return []

    words: List[Dict[str, Any]] = []
    buf: List[str] = []
    w_start: Optional[float] = None
    w_end: float = 0.0

    for i in range(n):
        ch = str(chars[i])
        st = float(starts[i])
        en = float(ends[i])
        if ch.isspace():
            if buf and w_start is not None:
                words.append({
                    "text": "".join(buf),
                    "start": round(w_start, 3),
                    "end": round(max(w_start + 0.05, w_end), 3),
                })
                buf = []
                w_start = None
                w_end = 0.0
        else:
            if w_start is None:
                w_start = st
            buf.append(ch)
            w_end = max(w_end, en)

    if buf and w_start is not None:
        words.append({
            "text": "".join(buf),
            "start": round(w_start, 3),
            "end": round(max(w_start + 0.05, w_end), 3),
        })
    return words


def generate_speech_elevenlabs(
    text: str,
    output_path: Path,
    voice_id: str,
    model_id: str = "eleven_multilingual_v2",
    voice_settings: Optional[Dict[str, Any]] = None,
    api_key: Optional[str] = None,
) -> bool:
    """
    Sintetiza locución con ElevenLabs (`/with-timestamps`) y escribe WORD_BOUNDARIES.json
    y SENTENCE_BOUNDARIES.json directamente desde el alineamiento oficial de la respuesta.
    """
    key = (api_key or os.getenv("ELEVENLABS_API_KEY", "")).strip()
    if not key or not text.strip() or not voice_id.strip():
        return False

    _clear_stale_boundaries(output_path)
    loc_cfg = load_locucion_config()
    settings = dict(voice_settings or {
        "stability": float(loc_cfg.get("elevenlabs_stability", 0.45)),
        "similarity_boost": float(loc_cfg.get("elevenlabs_similarity_boost", 0.78)),
        "style": float(loc_cfg.get("elevenlabs_style", 0.35)),
        "use_speaker_boost": True,
        "speed": float(loc_cfg.get("elevenlabs_speed", 0.96)),
    })

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps"
    payload = {
        "text": text,
        "model_id": model_id,
        "voice_settings": settings,
        "apply_text_normalization": "auto",
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "xi-api-key": key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        print(f"[AUDIO-TTS] Generando locución ElevenLabs ({model_id} | voice={voice_id})...", flush=True)
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.load(resp)
        b64_audio = data.get("audio_base64") or ""
        if not b64_audio:
            return False
        raw = base64.b64decode(b64_audio)
        if len(raw) < 512:
            return False

        output_path.parent.mkdir(parents=True, exist_ok=True)
        if output_path.suffix.lower() == ".wav":
            tmp_mp3 = output_path.with_suffix(".el_tmp.mp3")
            tmp_mp3.write_bytes(raw)
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(tmp_mp3), "-ar", "48000", "-ac", "2", str(output_path)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            tmp_mp3.unlink(missing_ok=True)
        else:
            output_path.write_bytes(raw)

        dur = _verified_voice_duration(output_path)
        alignment = data.get("alignment") or data.get("normalized_alignment") or {}
        word_entries = _alignment_chars_to_word_boundaries(alignment) if isinstance(alignment, dict) else []
        if word_entries:
            (output_path.parent / "WORD_BOUNDARIES.json").write_text(
                json.dumps(word_entries, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            sentences = _reconstruct_sentences_from_words(word_entries)
            if sentences:
                (output_path.parent / "SENTENCE_BOUNDARIES.json").write_text(
                    json.dumps(sentences, indent=2, ensure_ascii=False), encoding="utf-8"
                )
        print(f"[AUDIO-TTS] ✅ Locución ElevenLabs completada ({len(word_entries)} palabras): {output_path.name} ({dur:.2f} s)", flush=True)
        return True
    except Exception as e:
        print(f"[AUDIO-TTS] ⚠️ Error ElevenLabs TTS: {e}. Activando fallback local...", flush=True)
        return False


def _reconstruct_sentences_from_words(word_entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Agrupa marcas de palabra (WordBoundary) en oraciones completas con [start, end]."""
    sentences: List[Dict[str, Any]] = []
    cur_words: List[str] = []
    cur_start: Optional[float] = None
    cur_end: float = 0.0

    for entry in word_entries:
        txt = str(entry.get("text", "")).strip()
        if not txt:
            continue
        w_start = float(entry.get("start", 0.0))
        w_end = float(entry.get("end", w_start))
        if cur_start is None:
            cur_start = w_start
        cur_words.append(txt)
        cur_end = max(cur_end, w_end)
        if txt.endswith((".", "?", "!", ":", ";")):
            sentences.append({
                "text": " ".join(cur_words),
                "start": round(cur_start, 3),
                "end": round(cur_end, 3),
            })
            cur_words = []
            cur_start = None
            cur_end = 0.0

    if cur_words and cur_start is not None:
        sentences.append({
            "text": " ".join(cur_words),
            "start": round(cur_start, 3),
            "end": round(cur_end, 3),
        })
    return sentences


def _normalize_align_token(word: str) -> str:
    """Normaliza palabra en español quitando tildes y signos para alineación forzada 1:1."""
    raw = (word or "").strip().lower()
    decomp = unicodedata.normalize("NFD", raw)
    no_accents = "".join(ch for ch in decomp if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^\w]", "", no_accents)


def align_whisper_words_to_script(
    whisper_words: List[Dict[str, Any]],
    script_words: List[str],
    total_dur: float,
) -> List[Dict[str, Any]]:
    """
    Alinea de forma monótona los timestamps fonéticos reales extraídos por Whisper
    (`word_timestamps=True`) contra los tokens exactos de `script.split()`, garantizando
    conteo 1:1 exacto y precisión de ~30-50 ms incluso si Whisper transcribe dígitos ("48")
    donde el guion tiene palabras ("cuarenta y ocho").
    """
    n_s = len(script_words)
    n_w = len(whisper_words)
    if n_s == 0 or n_w == 0:
        return []

    s_norm = [_normalize_align_token(w) for w in script_words]
    w_norm = [_normalize_align_token(str(w.get("text", ""))) for w in whisper_words]
    weights = [_phonetic_word_weight(w) for w in script_words]

    matcher = difflib.SequenceMatcher(a=s_norm, b=w_norm, autojunk=False)
    opcodes = matcher.get_opcodes()

    aligned: List[Optional[Tuple[float, float]]] = [None] * n_s
    unmatched_spans: List[Tuple[int, int, int, int]] = []

    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            for offset in range(i2 - i1):
                ww = whisper_words[j1 + offset]
                aligned[i1 + offset] = (float(ww["start"]), float(ww["end"]))
        elif tag == "replace" and (i2 - i1) == (j2 - j1):
            # Emparejar 1:1 directo cuando tienen igual longitud (ej. "munequito" vs "muñequito" o "11" vs "once")
            for offset in range(i2 - i1):
                ww = whisper_words[j1 + offset]
                aligned[i1 + offset] = (float(ww["start"]), float(ww["end"]))
        else:
            unmatched_spans.append((i1, i2, j1, j2))

    # Resolver bloques M:N (ej. "48" -> "cuarenta y ocho") o huecos puntuales usando los bordes acústicos exactos
    for i1, i2, j1, j2 in unmatched_spans:
        if i2 <= i1:
            continue
        if j2 > j1:
            win_start = float(whisper_words[j1]["start"])
            win_end = float(whisper_words[j2 - 1]["end"])
        else:
            left_end = aligned[i1 - 1][1] if (i1 > 0 and aligned[i1 - 1] is not None) else (
                float(whisper_words[j1 - 1]["end"]) if j1 > 0 else 0.0
            )
            right_start = aligned[i2][0] if (i2 < n_s and aligned[i2] is not None) else (
                float(whisper_words[j2]["start"]) if j2 < n_w else total_dur
            )
            if right_start <= left_end + 0.02:
                pad = 0.045 * (i2 - i1)
                win_start = max(0.0, left_end - pad * 0.5)
                win_end = min(total_dur, right_start + pad * 0.5)
            else:
                win_start, win_end = left_end, right_start

        span_w = max(1e-6, sum(weights[i1:i2]))
        cur_t = win_start
        tot_win = max(0.04 * (i2 - i1), win_end - win_start)
        for k in range(i1, i2):
            d_k = (weights[k] / span_w) * tot_win
            aligned[k] = (cur_t, cur_t + d_k)
            cur_t += d_k

    # Garantizar monotonía estricta sin solapes ni duraciones nulas
    out: List[Dict[str, Any]] = []
    prev_end = 0.0
    safe_total = max(0.2, float(total_dur))
    for idx, tok in enumerate(script_words):
        pair = aligned[idx]
        if pair is None:
            st = prev_end
            en = min(safe_total, st + 0.12)
        else:
            st, en = pair
        st = max(prev_end, min(safe_total - 0.03, st))
        if idx + 1 < n_s and aligned[idx + 1] is not None:
            next_st = aligned[idx + 1][0]
            if en > next_st and next_st > st + 0.035:
                en = next_st
        en = max(st + 0.035, min(safe_total, en))
        out.append({
            "text": tok,
            "start": round(st, 3),
            "end": round(en, 3),
        })
        prev_end = en

    return out


def extract_word_boundaries_whisper(
    audio_path: Path,
    language: str = "es",
    script: str = "",
) -> Optional[Path]:
    """
    Si faster-whisper está instalado, extrae timestamps fonéticos reales por palabra
    (WORD_BOUNDARIES.json) y los alinea 1:1 contra `script` si se proporciona, logrando
    precisión de estudio (~35 ms) para subtítulos y cortes de escena.
    """
    if not audio_path.exists():
        return None
    try:
        import numpy as np
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError:
        return None

    model = None
    segments = None
    try:
        model_size = os.getenv("WHISPER_MODEL_SIZE", "base")
        model = WhisperModel(model_size, device="cpu", compute_type="int8")

        # Decodificar PCM 16 kHz mono directamente con FFmpeg para evitar incompatibilidades de PyAV (metadata_errors)
        pcm_bytes = subprocess.check_output(
            [
                "ffmpeg", "-v", "error", "-i", str(audio_path),
                "-ac", "1", "-ar", "16000", "-f", "s16le", "-",
            ],
            stderr=subprocess.PIPE,
            timeout=45,
        )
        audio_np = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        if audio_np.size < 1600:
            return None

        # Sin initial_prompt del guion para evitar que Whisper asuma que las primeras palabras ya fueron dichas
        segments, _ = model.transcribe(
            audio_np,
            language=language,
            word_timestamps=True,
            condition_on_previous_text=False,
        )
        raw_words: List[Dict[str, Any]] = []
        raw_sentences: List[Dict[str, Any]] = []
        for seg in segments:
            s_text = (seg.text or "").strip()
            if s_text:
                raw_sentences.append({
                    "text": s_text,
                    "start": round(float(seg.start), 3),
                    "end": round(float(seg.end), 3),
                })
            for w in getattr(seg, "words", None) or []:
                w_txt = (getattr(w, "word", "") or "").strip()
                if w_txt:
                    raw_words.append({
                        "text": w_txt,
                        "start": round(float(w.start), 3),
                        "end": round(float(w.end), 3),
                    })

        if not raw_words:
            return None

        script_tokens = (script or "").split()
        total_dur = probe_duration(audio_path) or max(float(raw_words[-1]["end"]), 1.0)
        if script_tokens and len(raw_words) >= max(2, int(len(script_tokens) * 0.55)):
            words = align_whisper_words_to_script(raw_words, script_tokens, total_dur)
            sentences = _reconstruct_sentences_from_words(words)
        else:
            words = raw_words
            sentences = raw_sentences or _reconstruct_sentences_from_words(words)

        if words:
            wb_path = audio_path.parent / "WORD_BOUNDARIES.json"
            wb_path.write_text(json.dumps(words, indent=2, ensure_ascii=False), encoding="utf-8")
            if sentences:
                (audio_path.parent / "SENTENCE_BOUNDARIES.json").write_text(
                    json.dumps(sentences, indent=2, ensure_ascii=False), encoding="utf-8"
                )
            print(
                f"[AUDIO-TTS] ✅ Marcas exactas por palabra extraídas con Whisper + Alineación 1:1: "
                f"{len(words)} palabras ({len(sentences)} oraciones).",
                flush=True,
            )
            return wb_path
    except Exception as e:
        print(f"[AUDIO-TTS] Aviso Whisper word_timestamps omitido: {e}", flush=True)
    finally:
        segments = None
        if model is not None:
            del model
            gc.collect()
    return None


async def _generate_speech_edge_async(
    text: str,
    output_path: Path,
    voice: str = "es-CR-JuanNeural",
    rate: str = "-4%",
    pitch: str = "+0Hz",
) -> bool:
    try:
        import edge_tts

        _clear_stale_boundaries(output_path)
        # Capturar WordBoundary reales además de reconstruir SentenceBoundary
        communicate = edge_tts.Communicate(
            text,
            voice,
            rate=rate,
            pitch=pitch,
            boundary="WordBoundary",
        )
        word_entries: List[Dict[str, Any]] = []
        sentences: List[Dict[str, Any]] = []
        audio_data = bytearray()
        async for chunk in communicate.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                audio_data.extend(chunk["data"])
            elif ctype == "WordBoundary":
                w_start = round(chunk.get("offset", 0) / 10_000_000, 3)
                w_end = round((chunk.get("offset", 0) + chunk.get("duration", 0)) / 10_000_000, 3)
                word_entries.append({
                    "text": chunk.get("text", ""),
                    "start": w_start,
                    "end": max(w_start + 0.05, w_end),
                })
            elif ctype == "SentenceBoundary":
                sentences.append({
                    "text": chunk.get("text", ""),
                    "start": round(chunk.get("offset", 0) / 10_000_000, 3),
                    "end": round((chunk.get("offset", 0) + chunk.get("duration", 0)) / 10_000_000, 3)
                })

        if not audio_data:
            raise RuntimeError("Edge-TTS devolvió stream de audio vacío.")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        if output_path.suffix.lower() == ".wav":
            tmp_mp3 = output_path.with_suffix(".tmp.mp3")
            tmp_mp3.write_bytes(audio_data)
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(tmp_mp3), "-ar", "48000", "-ac", "1", str(output_path)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            tmp_mp3.unlink(missing_ok=True)
        else:
            output_path.write_bytes(audio_data)

        dur = _verified_voice_duration(output_path)
        if word_entries:
            (output_path.parent / "WORD_BOUNDARIES.json").write_text(
                json.dumps(word_entries, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            if not sentences:
                sentences = _reconstruct_sentences_from_words(word_entries)

        if sentences:
            bounds_file = output_path.parent / "SENTENCE_BOUNDARIES.json"
            bounds_file.write_text(json.dumps(sentences, indent=2, ensure_ascii=False), encoding="utf-8")

        print(
            f"[AUDIO-TTS] ✅ Locución Edge-TTS ({voice} | rate={rate}) completada con marcas "
            f"({len(word_entries)} palabras): {output_path.name} ({dur:.2f} s)",
            flush=True,
        )
        return True
    except Exception as e:
        print(f"[AUDIO-TTS] ❌ Falló Edge-TTS: {e}", flush=True)
        return False


def tighten_audio_dead_air(
    input_path: Path,
    margin_sec: float = 0.15,
    silent_speed: float = 2.0,
    min_monetizable_duration: float = 60.5
) -> float:
    """
    Aplica auto-editor de forma no destructiva para acelerar micropausas
    de la locución sin distorsionar el tono ni romper la duración monetizable (>60s).
    """
    auto_editor_bin = shutil.which("auto-editor") or str(Path.home() / ".local" / "bin" / "auto-editor")
    if not auto_editor_bin or not os.path.exists(auto_editor_bin):
        return probe_duration(input_path)

    curr_dur = probe_duration(input_path)
    if curr_dur <= min_monetizable_duration:
        return curr_dur

    out_file = input_path.parent / f"_tight_{input_path.name}"
    cmd = [
        auto_editor_bin, str(input_path),
        "-m", f"{margin_sec}s",
        "--when-silent", f"speed:{silent_speed}",
        "-o", str(out_file),
        "-q"
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if res.returncode == 0 and out_file.exists():
            new_dur = _verified_voice_duration(out_file)
            if new_dur >= min_monetizable_duration:
                shutil.move(str(out_file), str(input_path))
                # Las marcas previas ya no coinciden tras recortar silencios
                if abs(new_dur - curr_dur) > 0.05:
                    for stale_name in ("SENTENCE_BOUNDARIES.json", "WORD_BOUNDARIES.json"):
                        stale_bounds = input_path.parent / stale_name
                        if stale_bounds.exists():
                            try:
                                stale_bounds.unlink()
                            except Exception:
                                pass
                print(f"[AUDIO-TTS] ⚡ auto-editor: pausas ajustadas ({curr_dur:.2f}s -> {new_dur:.2f}s)", flush=True)
                return new_dur
            else:
                if out_file.exists():
                    out_file.unlink()
    except Exception as e:
        print(f"[AUDIO-TTS] ⚠️ auto-editor omitido: {e}", flush=True)
    return curr_dur


def _phonetic_word_weight(word: str) -> float:
    """Estima peso temporal fonético de una palabra en español según sílabas, longitud y puntuación."""
    clean = re.sub(r"[^\wáéíóúüñ]", "", (word or "").lower(), flags=re.UNICODE)
    syllables = max(1, len(re.findall(r"[aeiouáéíóúü]+", clean)))
    punct_bonus = 0.45 if word.endswith((".", "?", "!")) else (0.25 if word.endswith((",", ";", ":")) else 0.0)
    return max(0.5, 0.65 * syllables + 0.12 * len(clean) + punct_bonus)


def _speech_pos_to_timeline(pos_in_speech: float, spans: List[Tuple[float, float]], is_start: bool) -> float:
    """Mapea una posición acumulada de habla activa a tiempo real en el audio."""
    rem = max(0.0, pos_in_speech)
    for idx, (s_start, s_end) in enumerate(spans):
        dur = max(0.01, s_end - s_start)
        if is_start:
            if rem < dur - 1e-6 or idx == len(spans) - 1:
                return min(s_end, s_start + rem)
        else:
            if rem <= dur + 1e-6 or idx == len(spans) - 1:
                return min(s_end, s_start + rem)
        rem -= dur
    return spans[-1][1]


def extract_word_boundaries_acoustic(audio_path: Path, script: str) -> Optional[Path]:
    """
    Alinea palabras del guion a la envolvente RMS real del audio mediante programación dinámica
    monotónica anclada a pausas acústicas reales (>=0.14s), generando WORD_BOUNDARIES.json y
    SENTENCE_BOUNDARIES.json con conteo exacto 1:1 respecto a `script.split()`.
    """
    words = (script or "").split()
    if not audio_path.exists() or not words:
        return None
    try:
        import numpy as np
    except ImportError:
        return None

    try:
        sr = 16000
        hop = 160  # 10 ms por cuadro
        pcm_bytes = subprocess.check_output(
            [
                "ffmpeg", "-v", "error", "-i", str(audio_path),
                "-ac", "1", "-ar", str(sr), "-f", "s16le", "-",
            ],
            stderr=subprocess.PIPE,
            timeout=30,
        )
        samples = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        total_dur = len(samples) / float(sr)
        if len(samples) < sr * 0.2:
            return None

        n_frames = len(samples) // hop
        if n_frames < 5:
            return None
        frames = samples[: n_frames * hop].reshape(n_frames, hop)
        rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
        db = 20.0 * np.log10(rms + 1e-9)

        active_db = db[db > -65.0]
        if active_db.size == 0:
            return None
        ref_db = float(np.percentile(active_db, 95))
        thresh_db = max(-55.0, ref_db - 26.0)
        mask = (db >= thresh_db).copy()

        # Cerrar micro-huecos < 90ms (oclusivas sordas /p, t, k/)
        idx = 0
        while idx < n_frames:
            if not mask[idx]:
                j = idx
                while j < n_frames and not mask[j]:
                    j += 1
                if idx > 0 and j < n_frames and (j - idx) < 9:
                    mask[idx:j] = True
                idx = j
            else:
                idx += 1

        # Extraer tramos activos descartando ráfagas aisladas < 60ms
        raw_spans: List[Tuple[float, float]] = []
        idx = 0
        while idx < n_frames:
            if mask[idx]:
                j = idx
                while j < n_frames and mask[j]:
                    j += 1
                if (j - idx) >= 6:
                    raw_spans.append((round(idx * 0.01, 3), round(min(total_dur, j * 0.01), 3)))
                idx = j
            else:
                idx += 1

        speech_spans = raw_spans if raw_spans else [(0.0, round(total_dur, 3))]
        span_durs = [max(0.02, e - s) for s, e in speech_spans]
        total_speech_dur = sum(span_durs)

        # Identificar pausas reales (>= 0.16s) entre tramos activos
        gaps: List[Dict[str, float]] = []
        cum_s = 0.0
        for i in range(len(speech_spans) - 1):
            cum_s += span_durs[i]
            g_dur = speech_spans[i + 1][0] - speech_spans[i][1]
            if g_dur >= 0.16:
                gaps.append({"cum_speech": cum_s, "dur": g_dur})

        weights = [_phonetic_word_weight(w) for w in words]
        total_w = max(1e-6, sum(weights))
        cum_w: List[float] = []
        acc_w = 0.0
        for wt in weights:
            acc_w += wt
            cum_w.append(acc_w)
        exp_speech_t = [(cw / total_w) * total_speech_dur for cw in cum_w]

        # Alinear finales de oración fuerte con silencios reales mediante DP con cotas físicas de habla humana
        sent_ends = [i for i, w in enumerate(words[:-1]) if w.endswith((".", "?", "!", ";", ":"))]
        matched_pairs: List[Tuple[int, float]] = []
        if sent_ends and gaps:
            tol = min(2.4, max(1.1, 0.045 * total_speech_dur))
            n_s, n_g = len(sent_ends), len(gaps)
            dp = [[0.0] * (n_g + 1) for _ in range(n_s + 1)]
            choice = [[0] * (n_g + 1) for _ in range(n_s + 1)]  # 1: skip s, 2: skip g, 3: match

            for i in range(1, n_s + 1):
                w_idx = sent_ends[i - 1]
                exp_t = exp_speech_t[w_idx]
                for j in range(1, n_g + 1):
                    best = dp[i - 1][j]
                    act = 1
                    if dp[i][j - 1] > best:
                        best = dp[i][j - 1]
                        act = 2
                    drift = abs(gaps[j - 1]["cum_speech"] - exp_t)
                    if drift <= tol:
                        cand = (
                            dp[i - 1][j - 1]
                            + 1.0
                            + min(0.6, gaps[j - 1]["dur"]) * 2.2
                            - 1.15 * ((drift / tol) ** 2)
                        )
                        if cand > best:
                            best = cand
                            act = 3
                    dp[i][j] = best
                    choice[i][j] = act

            raw_matches: List[Tuple[int, float]] = []
            i, j = n_s, n_g
            while i > 0 and j > 0:
                act = choice[i][j]
                if act == 3:
                    raw_matches.append((sent_ends[i - 1], gaps[j - 1]["cum_speech"]))
                    i -= 1
                    j -= 1
                elif act == 1:
                    i -= 1
                else:
                    j -= 1
            raw_matches.reverse()

            # Filtrar anclas cuya velocidad silábica sea físicamente posible en español hablado (~130-310 WPM)
            prev_w_excl = 0
            prev_s = 0.0
            n_words = len(words)
            for w_end_idx, g_cum in raw_matches:
                w_excl = w_end_idx + 1
                rem_words = n_words - w_excl
                seg_words = w_excl - prev_w_excl
                prev_exp = exp_speech_t[prev_w_excl - 1] if prev_w_excl > 0 else 0.0
                seg_exp = max(0.2, exp_speech_t[w_end_idx] - prev_exp)
                rem_exp = max(0.15, total_speech_dur - exp_speech_t[w_end_idx])
                seg_actual = g_cum - prev_s
                rem_actual = total_speech_dur - g_cum
                if (
                    seg_words >= 1
                    and seg_actual >= max(0.15 * seg_words, 0.62 * seg_exp)
                    and seg_actual <= 1.48 * seg_exp
                    and rem_actual >= max(0.14 * max(1, rem_words), 0.60 * rem_exp)
                ):
                    matched_pairs.append((w_excl, g_cum))
                    prev_w_excl = w_excl
                    prev_s = g_cum

        anchors: List[Tuple[int, float]] = [(0, 0.0), *matched_pairs, (len(words), total_speech_dur)]
        word_entries: List[Dict[str, Any]] = []
        prev_end = 0.0

        for a_idx in range(len(anchors) - 1):
            w0, s0 = anchors[a_idx]
            w1, s1 = anchors[a_idx + 1]
            if w1 <= w0:
                continue
            seg_wt = max(1e-6, sum(weights[w0:w1]))
            cur_s = s0
            for k in range(w0, w1):
                dur_s = (weights[k] / seg_wt) * max(0.01, s1 - s0)
                t_start = _speech_pos_to_timeline(cur_s, speech_spans, is_start=True)
                t_end = _speech_pos_to_timeline(cur_s + dur_s, speech_spans, is_start=False)
                t_start = max(prev_end, min(total_dur - 0.04, t_start))
                t_end = max(t_start + 0.04, min(total_dur, t_end))
                word_entries.append({
                    "text": words[k],
                    "start": round(t_start, 3),
                    "end": round(t_end, 3),
                })
                prev_end = t_end
                cur_s += dur_s

        if len(word_entries) != len(words):
            return None

        wb_path = audio_path.parent / "WORD_BOUNDARIES.json"
        wb_path.write_text(json.dumps(word_entries, indent=2, ensure_ascii=False), encoding="utf-8")
        sentences = _reconstruct_sentences_from_words(word_entries)
        if sentences:
            (audio_path.parent / "SENTENCE_BOUNDARIES.json").write_text(
                json.dumps(sentences, indent=2, ensure_ascii=False), encoding="utf-8"
            )
        print(
            f"[AUDIO-TTS] ✅ Alineación acústica DP completada ({len(word_entries)} palabras, "
            f"{len(matched_pairs)} pausas ancladas).",
            flush=True,
        )
        return wb_path
    except Exception as e:
        print(f"[AUDIO-TTS] Aviso alineación acústica omitida: {e}", flush=True)
        return None


def generate_speech(
    text: str,
    output_path: Path,
    voice_gemini: Optional[str] = None,
    voice_edge: Optional[str] = None,
    style: Optional[str] = None,
    tighten: Optional[bool] = None,
    prefer_edge: Optional[bool] = None,
    rate_edge: Optional[str] = None,
    pitch_edge: Optional[str] = None,
    *, require_gemini: bool = False, educational: bool = False,
    target_wpm: int = karlo_voice.TARGET_WPM, preferred_model: Optional[str] = None,
) -> float:
    """Genera locución hiperhumana (ElevenLabs si está activado y hay clave, Gemini TTS por defecto y fallback Edge-TTS)."""
    loc_cfg = load_locucion_config()
    motor = str(loc_cfg.get("motor_principal", "gemini")).lower()
    use_edge_first = prefer_edge if prefer_edge is not None else (motor == "edge_tts")
    edge_voice = voice_edge or str(loc_cfg.get("voz_edge", "en-US-AndrewMultilingualNeural"))
    edge_rate = rate_edge or str(loc_cfg.get("rate_edge", "+6%"))
    edge_pitch = pitch_edge or str(loc_cfg.get("pitch_edge", "+0Hz"))
    gem_voice = voice_gemini or str(loc_cfg.get("voz_gemini") or loc_cfg.get("voz_gemini_fallback", "Puck"))
    resolved_style = style or DEFAULT_COSTA_RICA_STYLE
    should_tighten = bool(loc_cfg.get("tighten_silencios", False)) if tighten is None else tighten

    def edge(take: Path) -> bool:
        return _run_coro_sync(_generate_speech_edge_async(
            text, take, voice=edge_voice, rate=edge_rate, pitch=edge_pitch,
        ))

    gemini = partial(generate_speech_gemini, text, voice=gem_voice, style=resolved_style)
    models = loc_cfg.get("gemini_models") or []
    if preferred_model and preferred_model in models:
        # Conservar el orden de los respaldos y respetar la lista de modelos habilitados.
        gemini = partial(gemini, models=[preferred_model, *(m for m in models if m != preferred_model)])
    providers = [("gemini", gem_voice, gemini), ("edge_tts", edge_voice, edge)]
    if require_gemini:
        providers = providers[:1]
    else:
        if use_edge_first:
            providers.reverse()
        el_enabled = motor == "elevenlabs" or bool(loc_cfg.get("elevenlabs_enabled", False))
        if el_enabled and os.getenv("ELEVENLABS_API_KEY", "").strip():
            voice_id = str(loc_cfg.get("elevenlabs_voice_id", "pNInz6obpgDQGcFmaJgB"))
            providers.insert(0, ("elevenlabs", voice_id, partial(
                generate_speech_elevenlabs, text, voice_id=voice_id,
                model_id=str(loc_cfg.get("elevenlabs_model_id", "eleven_multilingual_v2")),
            )))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    for provider, voice, synthesize in providers:
        with tempfile.TemporaryDirectory(prefix=".locucion-", dir=output_path.parent) as folder:
            take = Path(folder) / output_path.name
            if not synthesize(take):
                continue
            duration = tighten_audio_dead_air(take) if should_tighten and not educational else probe_duration(take)
            if not take.is_file() or not math.isfinite(duration) or duration <= 0:
                continue
            profile = {"body": {"provider": provider, "voice": voice}}
            if educational:
                direction = karlo_voice.pace_narration(take, text, duration, target_wpm)
                if direction["body_tempo"] != 1.:
                    _clear_stale_boundaries(take)
                    duration = _verified_voice_duration(take)
                profile["direction"] = direction
            words = take.parent / "WORD_BOUNDARIES.json"
            if not words.is_file():
                extract_word_boundaries_whisper(take, script=text)
            if not words.is_file():
                extract_word_boundaries_acoustic(take, text)
            write_voice_profile(take, profile)
            _publish_voice_take(take, output_path)
            return duration
    if require_gemini:
        raise RuntimeError("No se pudo generar la locución de Karlo con Gemini Puck. Reintentar la toma.")
    raise RuntimeError("Ningún proveedor pudo generar una locución válida para este guion.")


def _write_stereo_wav(path: Path, sig_l: Any, sig_r: Any, sample_rate: int = 48000) -> Path:
    import numpy as np
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = max(float(np.max(np.abs(sig_l))), float(np.max(np.abs(sig_r))), 1e-8)
    scale = min(1.0, 0.72 / peak)
    pcm = np.stack([sig_l * scale, sig_r * scale], axis=1)
    pcm_i16 = np.clip(pcm * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_i16.tobytes())
    return path


def ensure_editorial_sfx_palette(assets_dir: Optional[Path] = None) -> Dict[str, Path]:
    """
    Garantiza una paleta de SFX diegéticos sutiles en audio_assets/ junto al boom/riser existentes:
    - SFX_PAPER_FLIP.wav (~0.32s): roce táctil de papel archival.
    - SFX_HIGHLIGHTER_SWIPE.wav (~0.45s): barrido de marcador fieltro sobre papel.
    - SFX_TECH_CLICK.wav (~0.12s): clic mecánico de relé / obturador.
    """
    import numpy as np

    out_dir = Path(assets_dir) if assets_dir else DEFAULT_ASSETS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    sr = 48000
    rng = np.random.default_rng(seed=2026)

    paper_wav = out_dir / "SFX_PAPER_FLIP.wav"
    if not (paper_wav.exists() and paper_wav.stat().st_size > 1000):
        dur = 0.32
        n = int(round(dur * sr))
        t = np.linspace(0.0, dur, n, endpoint=False)
        noise = rng.normal(0.0, 1.0, n)
        # Paso-banda simple por diferencia de medias móviles para textura de fibra de papel
        k_short = np.ones(6) / 6.0
        k_long = np.ones(48) / 48.0
        bp = np.convolve(noise, k_short, mode="same") - np.convolve(noise, k_long, mode="same")
        env = np.sin(np.pi * np.clip(t / dur, 0.0, 1.0)) ** 1.4 * np.exp(-5.0 * np.maximum(0.0, t - 0.07))
        thump = 0.18 * np.sin(2 * np.pi * 135.0 * t) * np.exp(-32.0 * np.abs(t - 0.06))
        sig_l = bp * env * 0.75 + thump
        sig_r = np.roll(bp, 11) * env * 0.75 + thump
        _write_stereo_wav(paper_wav, sig_l, sig_r, sr)

    highlighter_wav = out_dir / "SFX_HIGHLIGHTER_SWIPE.wav"
    if not (highlighter_wav.exists() and highlighter_wav.stat().st_size > 1000):
        dur = 0.45
        n = int(round(dur * sr))
        t = np.linspace(0.0, dur, n, endpoint=False)
        noise = rng.normal(0.0, 1.0, n)
        felt = np.convolve(noise, np.ones(14) / 14.0, mode="same") - np.convolve(noise, np.ones(70) / 70.0, mode="same")
        env = np.sin(np.pi * np.clip(t / dur, 0.0, 1.0)) ** 1.15
        sweep = 0.22 * np.sin(2 * np.pi * (420.0 + 360.0 * (t / dur)) * t) * env
        sig_l = (felt * 0.65 * env) + sweep
        sig_r = (np.roll(felt, 19) * 0.65 * env) + sweep * 0.92
        _write_stereo_wav(highlighter_wav, sig_l, sig_r, sr)

    click_wav = out_dir / "SFX_TECH_CLICK.wav"
    if not (click_wav.exists() and click_wav.stat().st_size > 1000):
        dur = 0.12
        n = int(round(dur * sr))
        t = np.linspace(0.0, dur, n, endpoint=False)
        impulse = (
            0.55 * np.sin(2 * np.pi * 1650.0 * t) * np.exp(-65.0 * t)
            + 0.35 * np.sin(2 * np.pi * 420.0 * t) * np.exp(-42.0 * t)
            + 0.20 * rng.normal(0.0, 1.0, n) * np.exp(-90.0 * t)
        )
        _write_stereo_wav(click_wav, impulse, impulse * 0.96, sr)

    return {
        "boom": out_dir / "SFX_DARK_BOOM.wav",
        "riser": out_dir / "SFX_RISER_LOW.wav",
        "paper": paper_wav,
        "highlighter": highlighter_wav,
        "click": click_wav,
    }


# -----------------------------------------------------------------------------
# 2. Epidemic Sound MCP API (Música y Efectos de Estudio)
# -----------------------------------------------------------------------------

def mcp_call(payload: dict, session_id: Optional[str] = None) -> Tuple[Optional[str], dict]:
    key = os.getenv("EPIDEMIC_SOUND") or EPIDEMIC_SOUND
    if not key:
        return None, {"error": "No EPIDEMIC_SOUND key provided"}

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "Authorization": f"Bearer {key}",
        "User-Agent": "TikTokRadar-MCP-Client/2.0",
    }
    if session_id:
        headers["Mcp-Session-Id"] = session_id

    req = urllib.request.Request(MCP_URL, data=json.dumps(payload).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        sid = resp.headers.get("Mcp-Session-Id") or resp.headers.get("mcp-session-id")
        body = resp.read().decode()
        for line in body.splitlines():
            if line.startswith("data: {"):
                return sid, json.loads(line[6:])
        return sid, {"raw": body}


def download_file(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 1000:
        return True
    req = urllib.request.Request(url, headers={"User-Agent": "TikTokRadar-MCP-Client/2.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        dest.write_bytes(resp.read())
    return True


def ensure_epidemic_assets(target_dir: Optional[Path] = None) -> Dict[str, Path]:
    """
    Descarga o reutiliza los stems de música y SFX de Epidemic Sound en target_dir.
    Devuelve un diccionario con las rutas locales listas para FFmpeg.
    """
    out_dir = target_dir or DEFAULT_ASSETS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    results: Dict[str, Path] = {}

    key = os.getenv("EPIDEMIC_SOUND") or EPIDEMIC_SOUND
    if not key:
        print("[AUDIO-EPIDEMIC] ⚠️ No se detectó EPIDEMIC_SOUND. Se usará fallback sintético.", flush=True)
        return results

    # Comprobar si ya están todos en caché
    all_cached = True
    for name, _, _, _ in EPIDEMIC_PRESETS["music"]:
        dest = out_dir / f"{name}.wav"
        if not (dest.exists() and dest.stat().st_size > 5000):
            all_cached = False
    for name, _, _ in EPIDEMIC_PRESETS["sfx"]:
        dest = out_dir / f"{name}.wav"
        if not (dest.exists() and dest.stat().st_size > 5000):
            all_cached = False

    if all_cached:
        for name, _, _, _ in EPIDEMIC_PRESETS["music"]:
            results[name] = out_dir / f"{name}.wav"
        for name, _, _ in EPIDEMIC_PRESETS["sfx"]:
            results[name] = out_dir / f"{name}.wav"
        return results

    try:
        sid, _ = mcp_call({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "tiktok_radar", "version": "2.0.0"},
            },
        })

        # Descargar Stems de Música
        for name, rec_id, stem, desc in EPIDEMIC_PRESETS["music"]:
            dest = out_dir / f"{name}.wav"
            if dest.exists() and dest.stat().st_size > 5000:
                results[name] = dest
                continue

            print(f"[AUDIO-EPIDEMIC] Descargando stem {name} ({stem})...", flush=True)
            _, res = mcp_call({
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {
                    "name": "DownloadRecording",
                    "arguments": {"id": rec_id, "options": {"fileType": "WAV", "stemType": stem}},
                },
            }, sid)
            data = json.loads(res["result"]["content"][0]["text"])
            asset_url = data["data"]["recordingDownload"]["assetUrl"]
            download_file(asset_url, dest)
            results[name] = dest

        # Descargar Efectos SFX
        for name, sfx_id, desc in EPIDEMIC_PRESETS["sfx"]:
            dest = out_dir / f"{name}.wav"
            if dest.exists() and dest.stat().st_size > 5000:
                results[name] = dest
                continue

            print(f"[AUDIO-EPIDEMIC] Descargando SFX {name}...", flush=True)
            _, res = mcp_call({
                "jsonrpc": "2.0",
                "id": 20,
                "method": "tools/call",
                "params": {
                    "name": "DownloadSoundEffect",
                    "arguments": {"id": sfx_id, "options": {"fileType": "WAV"}},
                },
            }, sid)
            data = json.loads(res["result"]["content"][0]["text"])
            asset_url = data["data"]["soundEffectDownload"]["assetUrl"]
            download_file(asset_url, dest)
            results[name] = dest

    except Exception as e:
        print(f"[AUDIO-EPIDEMIC] ⚠️ Falló descarga de activos Epidemic: {e}. Se mantendrán los archivos existentes o fallback.", flush=True)

    return results


if __name__ == "__main__":
    print("Probando audio_generator...")
    test_out = Path("/tmp/test_gemini_tts.mp3")
    dur = generate_speech("Atención, prueba de locución periodística de alta fidelidad.", test_out)
    print("Duración generada:", dur, "segundos.")
