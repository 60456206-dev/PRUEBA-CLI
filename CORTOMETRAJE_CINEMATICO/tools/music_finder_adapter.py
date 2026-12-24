#!/usr/bin/env python3
"""
Buscador de Música por Nombre + Selector Inteligente del Tramo de Mayor Impacto Visual (60-120s).

Responsabilidades:
1. Localizar y descargar la pista musical únicamente a partir de su nombre (vía yt-dlp con caché local),
   o aceptar una ruta/URL directa si se proporciona.
2. Analizar toda la canción en el reloj exacto de cine (24 fps, 48 kHz estéreo):
   - Curva RMS de energía, peso sub-grave (<220 Hz), cuerpo armónico (220-2500 Hz) y brillo/transientes (>2.5 kHz).
   - Flujo espectral positivo (onset strength), estimación de BPM y detección de pulsos/golpes dramáticos.
3. Seleccionar automáticamente la ventana continua de 60 a 120 segundos que maximiza el impacto visual:
   - Garantiza capturar el clímax real de la obra ubicándolo en el Acto 3 (55%-85% del cortometraje).
   - Maximiza el arco dramático (contraste entre la intriga/atmósfera del Acto 1-2 y la explosión del Acto 3).
   - Reserva el Acto 4 (85%-100%) para la resonancia emocional y el giro final abierto a interpretación.
   - Ajusta los puntos de entrada y salida a valles naturales de frase musical con fundidos orgánicos.
4. Generar `MUSICA_ADAPTADA.wav` y `PARTITURA_DRAMATICA.json` con la división exacta de planos al compás.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

FPS = 24
SAMPLE_RATE = 48000
SAMPLES_PER_FRAME = SAMPLE_RATE // FPS  # 2000 muestras exactas por fotograma a 24 fps

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CACHE_DIR = ROOT / "audio_assets" / "music_cache"

PENALTY_KEYWORDS = (
    "1 hour", "10 hours", "1 hora", "10 horas", "loop", "karaoke",
    "reaction", "reaccion", "tutorial", "piano tutorial", "8d audio",
    "chipmunk", "nightcore", "ringtone", "shorts",
)
REWARD_KEYWORDS = (
    "official", "soundtrack", "ost", "audio", "score", "original",
    "topic", "remastered", "hans zimmer", "main theme",
)


def _slugify(text: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().casefold()).strip("_")
    digest = hashlib.sha256(text.strip().casefold().encode("utf-8")).hexdigest()[:10]
    return f"{clean[:42] or 'track'}_{digest}"


def _yt_dlp_binary() -> str:
    candidates = [
        os.environ.get("YT_DLP_BIN", "").strip(),
        shutil.which("yt-dlp") or "",
        str(Path.home() / ".local" / "bin" / "yt-dlp"),
    ]
    for cand in candidates:
        if cand and Path(cand).is_file():
            return cand
    raise RuntimeError("No se encontró yt-dlp instalado para buscar la pista musical por nombre.")


def probe_audio_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
        timeout=30,
    ).strip()
    dur = float(out)
    if not math.isfinite(dur) or dur <= 1.0:
        raise ValueError(f"Duración de audio inválida en {path}: {out}")
    return dur


def score_search_candidate(entry: Dict[str, Any], query: str) -> float:
    """Puntúa resultados de búsqueda priorizando versiones completas oficiales (55s - 720s)."""
    title = str(entry.get("title") or "").casefold()
    channel = str(entry.get("uploader") or entry.get("channel") or "").casefold()
    duration = float(entry.get("duration") or 0.0)
    q_low = query.casefold()

    if duration > 0 and (duration < 48.0 or duration > 900.0):
        return -1e6

    score = 0.0
    if 65.0 <= duration <= 420.0:
        score += 35.0
    elif 48.0 <= duration <= 720.0:
        score += 15.0

    tokens = [t for t in re.findall(r"[a-z0-9áéíóúñü]+", q_low) if len(t) >= 3]
    for tok in tokens:
        if tok in title:
            score += 18.0
        elif tok in channel:
            score += 8.0

    for kw in REWARD_KEYWORDS:
        if kw in title or kw in channel:
            score += 10.0

    for bad in PENALTY_KEYWORDS:
        if bad in title and bad not in q_low:
            score -= 45.0
    for soft_bad in ("cover", "live", "en vivo", "remix", "slowed"):
        if soft_bad in title and soft_bad not in q_low:
            score -= 22.0

    views = float(entry.get("view_count") or 0.0)
    if views > 0:
        score += min(18.0, math.log10(views + 10.0) * 2.5)
    return score


def find_music_by_name(
    query_or_path: str,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    min_track_sec: float = 50.0,
) -> Dict[str, Any]:
    """
    Recibe SOLO el nombre de una canción (ej. 'Interstellar Hans Zimmer' o 'Corazón de melón'),
    o opcionalmente una ruta local / URL, y devuelve la pista descargada en WAV estéreo 48 kHz.
    """
    raw = str(query_or_path or "").strip()
    if not raw:
        raise ValueError("Debes indicar el nombre de la música o canción.")

    direct_path = Path(raw).expanduser()
    if direct_path.is_file():
        dur = probe_audio_duration(direct_path)
        return {
            "query": raw,
            "title": direct_path.stem,
            "source": "local_file",
            "audio_path": str(direct_path.resolve()),
            "duration_sec": round(dur, 3),
        }

    # Normalizar alias frecuentes en español (ej. "interestelar", "música de interestelar", "interstellar")
    # hacia la pieza orquestal oficial de Hans Zimmer cuando no se pide otra pista específica.
    raw_low = raw.casefold()
    if (
        ("interestelar" in raw_low or "interstellar" in raw_low)
        and not raw.startswith(("http://", "https://"))
        and not any(specific in raw_low for specific in ("caution", "mountains", "stay", "detach", "day one", "tick"))
    ):
        raw = "Interstellar Cornfield Chase Hans Zimmer"

    cache_dir.mkdir(parents=True, exist_ok=True)
    slug = _slugify(raw)
    cached_wav = cache_dir / f"{slug}.wav"
    cached_meta = cache_dir / f"{slug}.json"
    if cached_wav.is_file() and cached_meta.is_file():
        try:
            meta = json.loads(cached_meta.read_text(encoding="utf-8"))
            dur = probe_audio_duration(cached_wav)
            if dur >= min_track_sec * 0.85:
                meta["audio_path"] = str(cached_wav.resolve())
                meta["duration_sec"] = round(dur, 3)
                meta["cached"] = True
                return meta
        except Exception:
            pass

    ytdlp = _yt_dlp_binary()
    is_url = raw.startswith(("http://", "https://"))
    ranked_targets: List[Tuple[str, str, str]] = []

    if is_url:
        ranked_targets.append((raw, raw, ""))
    else:
        # Priorizar SoundCloud (`scsearch8:`) que opera sin bloqueo anónimo en IPs cloud, con respaldo `ytsearch5:`
        search_queries = [
            f"scsearch8:{raw}",
            f"ytsearch5:{raw} official audio soundtrack",
        ]
        candidates: List[Dict[str, Any]] = []
        for sq in search_queries:
            proc = subprocess.run(
                [ytdlp, "--no-warnings", "--flat-playlist", "--dump-json", sq],
                capture_output=True,
                text=True,
                timeout=60,
            )
            batch: List[Dict[str, Any]] = []
            for line in (proc.stdout or "").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                    if sq.startswith("scsearch"):
                        item["_provider_bonus"] = 14.0
                    batch.append(item)
                except json.JSONDecodeError:
                    continue
            candidates.extend(batch)
            if len(candidates) >= 4:
                break

        if not candidates:
            raise RuntimeError(f"No se encontraron resultados musicales para '{raw}'.")

        ranked = sorted(
            candidates,
            key=lambda c: score_search_candidate(c, raw) + float(c.get("_provider_bonus", 0.0)),
            reverse=True,
        )
        for cand in ranked[:4]:
            cid = str(cand.get("id") or "")
            wurl = str(cand.get("webpage_url") or cand.get("url") or "")
            if not wurl.startswith("http") and cid:
                wurl = f"https://www.youtube.com/watch?v={cid}"
            if wurl.startswith("http"):
                ranked_targets.append((wurl, str(cand.get("title") or raw), cid))

    last_err = ""
    chosen_url, chosen_title, chosen_id = raw, raw, ""
    raw_media: Optional[Path] = None
    tmp_prefix = cache_dir / f".dl_{slug}"

    for target_url, target_title, target_id in ranked_targets:
        for stale in cache_dir.glob(f".dl_{slug}*"):
            stale.unlink(missing_ok=True)
        dl_cmd = [
            ytdlp,
            "--no-playlist",
            "--no-warnings",
            "-f", "bestaudio/best",
            "-o", f"{tmp_prefix}.%(ext)s",
            target_url,
        ]
        res = subprocess.run(dl_cmd, capture_output=True, text=True, timeout=180)
        downloaded = [p for p in cache_dir.glob(f".dl_{slug}.*") if p.is_file() and not p.name.endswith(".part")]
        if res.returncode == 0 and downloaded:
            raw_media = downloaded[0]
            chosen_url, chosen_title, chosen_id = target_url, target_title, target_id
            break
        last_err = (res.stderr or res.stdout)[-500:]

    if raw_media is None:
        raise RuntimeError(f"Error al descargar audio para '{raw}': {last_err}")
    try:
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-v", "error", "-y",
                "-i", str(raw_media),
                "-vn", "-ac", "2", "-ar", str(SAMPLE_RATE),
                "-c:a", "pcm_s16le",
                str(cached_wav),
            ],
            check=True,
            timeout=120,
        )
    finally:
        for temp_file in cache_dir.glob(f".dl_{slug}*"):
            temp_file.unlink(missing_ok=True)

    dur = probe_audio_duration(cached_wav)
    meta = {
        "query": raw,
        "title": chosen_title,
        "video_id": chosen_id,
        "source_url": chosen_url,
        "source": "yt_dlp_search" if not is_url else "yt_dlp_url",
        "audio_path": str(cached_wav.resolve()),
        "duration_sec": round(dur, 3),
        "cached": False,
    }
    cached_meta.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta


def decode_mono_and_stereo_48k(audio_path: Path) -> Tuple[np.ndarray, np.ndarray]:
    """Decodifica audio estéreo float32 a 48 kHz y devuelve (mono, stereo[N, 2])."""
    pcm = subprocess.run(
        [
            "ffmpeg", "-nostdin", "-v", "error",
            "-i", str(audio_path),
            "-vn", "-ac", "2", "-ar", str(SAMPLE_RATE),
            "-f", "f32le", "-",
        ],
        check=True,
        stdout=subprocess.PIPE,
        timeout=120,
    ).stdout
    raw = np.frombuffer(pcm, dtype="<f4")
    if raw.size < SAMPLE_RATE * 4:
        raise ValueError(f"La pista {audio_path} es demasiado corta para un cortometraje.")
    pairs = (raw.size // 2) * 2
    stereo = raw[:pairs].reshape(-1, 2)
    mono = 0.5 * (stereo[:, 0] + stereo[:, 1])
    return mono, stereo


def analyze_full_track_24fps(mono: np.ndarray) -> Dict[str, Any]:
    """Extrae curvas espectrales, energía, transientes y BPM alineados al reloj exacto de 24 fps."""
    n_frames = mono.size // SAMPLES_PER_FRAME
    if n_frames < FPS * 10:
        raise ValueError("Se requieren al menos 10 segundos de audio para análisis a 24 fps.")

    trimmed = mono[: n_frames * SAMPLES_PER_FRAME].reshape(n_frames, SAMPLES_PER_FRAME)
    rms = np.sqrt(np.mean(trimmed ** 2, axis=1) + 1e-12).astype(np.float64)

    window = np.hanning(SAMPLES_PER_FRAME).astype(np.float64)
    spectrum = np.abs(np.fft.rfft(trimmed * window[None, :], axis=1))
    freqs = np.fft.rfftfreq(SAMPLES_PER_FRAME, d=1.0 / SAMPLE_RATE)

    low_mask = (freqs >= 24.0) & (freqs < 220.0)
    mid_mask = (freqs >= 220.0) & (freqs < 2500.0)
    high_mask = freqs >= 2500.0

    low_e = np.sqrt(np.mean(spectrum[:, low_mask] ** 2, axis=1) + 1e-12)
    mid_e = np.sqrt(np.mean(spectrum[:, mid_mask] ** 2, axis=1) + 1e-12)
    high_e = np.sqrt(np.mean(spectrum[:, high_mask] ** 2, axis=1) + 1e-12)

    def _norm(arr: np.ndarray) -> np.ndarray:
        p98 = float(np.percentile(arr, 98))
        return np.clip(arr / max(p98, 1e-7), 0.0, 1.35)

    rms_n = _norm(rms)
    low_n = _norm(low_e)
    mid_n = _norm(mid_e)
    high_n = _norm(high_e)

    # Flujo espectral positivo (golpes rítmicos, entradas de órgano/cuerdas/percusión)
    d_low = np.maximum(0.0, np.diff(low_n, prepend=low_n[0]))
    d_mid = np.maximum(0.0, np.diff(mid_n, prepend=mid_n[0]))
    d_high = np.maximum(0.0, np.diff(high_n, prepend=high_n[0]))
    onset_raw = 0.42 * d_low + 0.36 * d_mid + 0.22 * d_high
    onset = _norm(np.convolve(onset_raw, [0.2, 0.6, 0.2], mode="same"))

    # Estimación de BPM por autocorrelación en [62..168] BPM
    ac_sig = onset - float(np.mean(onset))
    best_bpm = 96.0
    best_corr = -1.0
    for bpm in range(64, 166, 2):
        lag = int(round((60.0 / bpm) * FPS))
        if 4 <= lag < n_frames // 3:
            corr = float(np.dot(ac_sig[:-lag], ac_sig[lag:])) / max(1, n_frames - lag)
            if corr > best_corr:
                best_corr = corr
                best_bpm = float(bpm)

    # Energía suavizada para valles de frase y arco dramático
    kernel_1s = np.ones(FPS, dtype=np.float64) / FPS
    smooth_1s = np.convolve(rms_n, kernel_1s, mode="same")
    brightness_ratio = float(np.mean(high_n) / max(1e-4, float(np.mean(low_n)) + float(np.mean(mid_n))))
    dynamic_crest = float(np.percentile(smooth_1s, 95) / max(0.05, float(np.percentile(smooth_1s, 25))))

    return {
        "n_frames": n_frames,
        "duration_sec": n_frames / FPS,
        "rms": rms_n,
        "smooth_1s": smooth_1s,
        "low": low_n,
        "mid": mid_n,
        "high": high_n,
        "onset": onset,
        "bpm": best_bpm,
        "brightness_ratio": brightness_ratio,
        "dynamic_crest": dynamic_crest,
    }


def select_high_impact_window(
    features: Dict[str, Any],
    min_sec: float = 61.0,
    max_sec: float = 120.0,
    preferred_sec: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Encuentra la ventana continua [start_frame, end_frame] con MAYOR IMPACTO VISUAL Y DRAMÁTICO:
    - El clímax real de la canción debe caer en el Acto 3 (54% - 86% del cortometraje).
    - Debe existir progresión/contraste desde la intriga inicial (Actos 1-2) hacia la explosión (Acto 3).
    - El Acto 4 (86% - 100%) conserva respiración o resonancia para el giro final.
    - Los bordes se ajustan a valles de frase musical evitando silencios muertos iniciales.
    """
    n_frames = int(features["n_frames"])
    smooth = features["smooth_1s"]
    low = features["low"]
    onset = features["onset"]

    min_f = int(round(min_sec * FPS))
    max_f = int(round(max_sec * FPS))

    # Si la pista ya dura entre min_sec y max_sec, usarla íntegra (recortando solo silencio muerto extremo)
    if min_f <= n_frames <= max_f:
        peak_rel = int(np.argmax(smooth)) / max(1, n_frames)
        return {
            "start_frame": 0,
            "end_frame": n_frames,
            "start_sec": 0.0,
            "end_sec": round(n_frames / FPS, 3),
            "duration_sec": round(n_frames / FPS, 3),
            "impact_score": 0.92,
            "climax_offset_ratio": round(peak_rel, 3),
            "needs_loop_extension": False,
            "selection_reason": "La pista ya tiene la duración ideal de cortometraje (61-120s); se conserva su arco completo.",
        }

    if n_frames < min_f:
        return {
            "start_frame": 0,
            "end_frame": min_f,
            "start_sec": 0.0,
            "end_sec": round(min_f / FPS, 3),
            "duration_sec": round(min_f / FPS, 3),
            "impact_score": 0.78,
            "climax_offset_ratio": 0.70,
            "needs_loop_extension": True,
            "selection_reason": "Pista breve extendida con puente musical suave al compás para cubrir el mínimo de 61s.",
        }

    # Evaluar duraciones candidatas para pistas largas (> 120s, ej. bandas sonoras de 3-6 min)
    if preferred_sec is not None:
        clamped = max(min_sec, min(max_sec, float(preferred_sec)))
        cand_secs = sorted({round(clamped, 1), round(max(min_sec, clamped - 8.0), 1), round(min(max_sec, clamped + 8.0), 1)})
    else:
        cand_secs = [68.0, 76.0, 86.0, 96.0, 108.0, 118.0]
        cand_secs = [s for s in cand_secs if min_sec <= s <= max_sec]
        if not cand_secs:
            cand_secs = [min_sec, 0.5 * (min_sec + max_sec), max_sec]

    global_peak = max(1e-5, float(np.percentile(smooth, 99)))
    dramatic_power = 0.62 * smooth + 0.23 * low + 0.15 * onset
    global_power_max = max(1e-5, float(np.percentile(dramatic_power, 99)))

    best_choice: Optional[Dict[str, Any]] = None
    step_frames = FPS // 2  # paso de 0.5 s

    for dur_s in cand_secs:
        win_f = int(round(dur_s * FPS))
        if win_f > n_frames:
            continue

        for s0 in range(0, n_frames - win_f + 1, step_frames):
            s1 = s0 + win_f
            seg_smooth = smooth[s0:s1]
            seg_power = dramatic_power[s0:s1]
            seg_onset = onset[s0:s1]

            # División en 4 actos dentro de la ventana candidata
            a1_end = int(0.22 * win_f)
            a2_end = int(0.54 * win_f)
            a3_end = int(0.86 * win_f)

            act1 = seg_smooth[:a1_end]
            act2 = seg_smooth[a1_end:a2_end]
            act3 = seg_power[a2_end:a3_end]
            act4 = seg_smooth[a3_end:]

            # 1. Poder del clímax en Acto 3 respecto al máximo global de toda la canción
            act3_peak = float(np.percentile(act3, 95))
            climax_power_score = min(1.0, act3_peak / global_power_max)

            # Verificar que el pico máximo de esta ventana realmente ocurra en Acto 3 (52%-87%)
            local_max_idx = int(np.argmax(seg_power))
            peak_ratio = local_max_idx / max(1, win_f)
            if 0.54 <= peak_ratio <= 0.85:
                placement_bonus = 1.0
            elif 0.44 <= peak_ratio <= 0.90:
                placement_bonus = 0.72
            else:
                placement_bonus = 0.30

            # 2. Arco dramático de subida (Acto 1 -> Acto 2 -> Acto 3)
            m_act1 = float(np.median(act1))
            m_act2 = float(np.median(act2))
            m_act3 = float(np.percentile(seg_smooth[a2_end:a3_end], 88))
            contrast = max(0.0, m_act3 - m_act1) / max(0.12, global_peak)
            progression = (1.0 if m_act2 >= m_act1 * 0.88 else 0.55) * (1.0 if m_act3 > m_act2 * 1.06 else 0.6)
            arc_score = min(1.0, 0.65 * contrast + 0.35 * progression)

            # 3. Riqueza rítmica / golpes visuales para sincronizar cortes
            pulse_density = float(np.mean(seg_onset > 0.32))
            rhythm_score = 1.0 - min(1.0, abs(pulse_density - 0.14) / 0.14)

            # 4. Resolución en Acto 4 + limpieza de entrada (sin silencio muerto al arrancar)
            m_act4 = float(np.median(act4))
            resolution_score = 1.0 if m_act4 <= m_act3 * 0.95 else 0.65
            opening_4s = seg_smooth[: min(len(seg_smooth), FPS * 4)]
            dead_intro_penalty = 0.35 if float(np.mean(opening_4s)) < 0.035 else 0.0

            total_score = (
                0.34 * climax_power_score
                + 0.24 * placement_bonus
                + 0.24 * arc_score
                + 0.10 * rhythm_score
                + 0.08 * resolution_score
                - dead_intro_penalty
            )

            if best_choice is None or total_score > best_choice["raw_score"]:
                best_choice = {
                    "raw_score": total_score,
                    "start_frame": s0,
                    "end_frame": s1,
                    "win_frames": win_f,
                    "peak_ratio": peak_ratio,
                    "climax_power": climax_power_score,
                    "contrast": contrast,
                }

    assert best_choice is not None
    s0 = int(best_choice["start_frame"])
    win_f = int(best_choice["win_frames"])

    # Ajuste fino (±18 fotogramas) al valle natural de frase musical más cercano
    search_lo = max(0, s0 - 18)
    search_hi = min(n_frames - win_f, s0 + 18)
    if search_hi > search_lo:
        valley_offset = int(np.argmin(smooth[search_lo : search_hi + 1]))
        s0 = search_lo + valley_offset
    s1 = s0 + win_f

    peak_idx = int(np.argmax(dramatic_power[s0:s1]))
    peak_ratio = peak_idx / max(1, win_f)

    return {
        "start_frame": s0,
        "end_frame": s1,
        "start_sec": round(s0 / FPS, 3),
        "end_sec": round(s1 / FPS, 3),
        "duration_sec": round(win_f / FPS, 3),
        "impact_score": round(float(best_choice["raw_score"]), 4),
        "climax_offset_ratio": round(peak_ratio, 3),
        "needs_loop_extension": False,
        "selection_reason": (
            f"Tramo seleccionado ({s0/FPS:.1f}s - {s1/FPS:.1f}s) por capturar el pico dramático "
            f"({best_choice['climax_power']*100:.0f}% de potencia máxima) en el {peak_ratio*100:.0f}% del metraje "
            f"con progresión de intriga a clímax."
        ),
    }


def infer_music_mood(query: str, features: Dict[str, Any], mood_hint: Optional[str] = None) -> str:
    if mood_hint and mood_hint in (
        "suspense_cosmic", "romantic_warm", "dystopian_industrial", "psychological_horror", "existential_fable"
    ):
        return mood_hint
    q = query.casefold()
    if any(k in q for k in ("interstellar", "zimmer", "space", "cosmos", "time", "tiempo", "dust", "cornfield", "caution")):
        return "suspense_cosmic"
    if any(k in q for k in ("corazon", "corazón", "melon", "melón", "amor", "love", "romant", "beso", "contigo", "cariño")):
        return "romantic_warm"
    if any(k in q for k in ("empleo", "industria", "machine", "trabajo", "rutina", "deshuman", "cyber", "factory")):
        return "dystopian_industrial"
    if any(k in q for k in ("terror", "lights out", "horror", "dark", "sombra", "fear", "alter", "miedo")):
        return "psychological_horror"
    if any(k in q for k in ("maker", "alma", "fable", "vida", "clock", "reloj", "exist")):
        return "existential_fable"

    # Clasificación acústica de respaldo cuando el título no da pistas obvias
    bpm = float(features["bpm"])
    crest = float(features["dynamic_crest"])
    bright = float(features["brightness_ratio"])
    if crest >= 2.6 and bright < 0.34:
        return "suspense_cosmic"
    if 88 <= bpm <= 132 and bright >= 0.36:
        return "romantic_warm"
    return "existential_fable"


def _pick_beat_peaks(onset_slice: np.ndarray, min_gap_frames: int = 8, threshold: float = 0.24) -> List[int]:
    peaks: List[int] = []
    n = len(onset_slice)
    for i in range(2, n - 2):
        val = float(onset_slice[i])
        if val >= threshold and val >= float(onset_slice[i - 1]) and val >= float(onset_slice[i + 1]):
            if not peaks or (i - peaks[-1]) >= min_gap_frames:
                peaks.append(i)
            elif val > float(onset_slice[peaks[-1]]):
                peaks[-1] = i
    return peaks


def _partition_shots_on_music(
    total_frames: int,
    smooth_seg: np.ndarray,
    onset_seg: np.ndarray,
    beat_frames: List[int],
) -> Tuple[Dict[str, List[int]], List[Dict[str, Any]]]:
    """Divide el cortometraje en 4 actos y ~12-18 planos cinematográficos alineados a golpes musicales."""
    a1 = int(round(total_frames * 0.22))
    a2 = int(round(total_frames * 0.54))
    a3 = int(round(total_frames * 0.86))
    acts = {
        "acto_1_intriga": [0, a1],
        "acto_2_escalada": [a1, a2],
        "acto_3_climax": [a2, a3],
        "acto_4_giro_espejo": [a3, total_frames],
    }

    cuts = [0]
    cursor = 0
    beat_set = sorted(beat_frames)
    while cursor < total_frames:
        remaining = total_frames - cursor
        if remaining <= int(7.5 * FPS):
            cuts.append(total_frames)
            break

        # Ritmo adaptativo: contemplativo en Acto 1/4 (~5.8s), más ágil en subida/clímax (~4.4s)
        local_energy = float(np.mean(smooth_seg[cursor : min(total_frames, cursor + 5 * FPS)]))
        if cursor < a1 or cursor >= a3:
            target_len = int(round((5.8 - 0.8 * min(1.0, local_energy)) * FPS))
        else:
            target_len = int(round((4.8 - 1.1 * min(1.0, local_energy)) * FPS))
        target_len = max(int(3.4 * FPS), min(int(7.2 * FPS), target_len))
        ideal_cut = cursor + target_len

        # Ajustar el corte al golpe musical más cercano dentro de ±14 fotogramas
        nearby = [b for b in beat_set if abs(b - ideal_cut) <= 14 and (b - cursor) >= int(3.0 * FPS)]
        if nearby:
            chosen = max(nearby, key=lambda b: float(onset_seg[b]) - 0.01 * abs(b - ideal_cut))
        else:
            chosen = ideal_cut

        if total_frames - chosen < int(3.2 * FPS):
            cuts.append(total_frames)
            break
        cuts.append(chosen)
        cursor = chosen

    camera_cycle_by_act = {
        "acto_1_intriga": ["wide_monumental", "detail_hands_object", "medium_tracking", "extreme_closeup_eyes"],
        "acto_2_escalada": ["medium_tracking", "two_shot_interaction", "detail_hands_object", "extreme_closeup_eyes"],
        "acto_3_climax": ["wide_monumental", "extreme_closeup_eyes", "two_shot_interaction", "medium_tracking"],
        "acto_4_giro_espejo": ["extreme_closeup_eyes", "detail_hands_object", "wide_monumental"],
    }

    shots: List[Dict[str, Any]] = []
    for idx, (f0, f1) in enumerate(zip(cuts[:-1], cuts[1:]), start=1):
        mid = (f0 + f1) // 2
        if mid < a1:
            act_name = "acto_1_intriga"
        elif mid < a2:
            act_name = "acto_2_escalada"
        elif mid < a3:
            act_name = "acto_3_climax"
        else:
            act_name = "acto_4_giro_espejo"

        seg_e = float(np.mean(smooth_seg[f0:f1]))
        if seg_e < 0.30:
            intensity = "intimate_quiet"
        elif seg_e < 0.62:
            intensity = "rising_tension"
        elif act_name == "acto_3_climax" or seg_e >= 0.72:
            intensity = "high_climax"
        else:
            intensity = "resonant_aftermath"

        # Fotograma local donde ocurre el mayor acento musical dentro del plano
        inner = onset_seg[f0:f1]
        if len(inner) > 10:
            margin = min(4, len(inner) // 5)
            accent_local = margin + int(np.argmax(inner[margin : len(inner) - margin]))
        else:
            accent_local = len(inner) // 2

        cam_list = camera_cycle_by_act[act_name]
        shots.append(
            {
                "shot_id": f"SH{idx:02d}",
                "act": act_name,
                "start_frame": f0,
                "end_frame": f1,
                "frames": f1 - f0,
                "start_sec": round(f0 / FPS, 3),
                "duration_sec": round((f1 - f0) / FPS, 3),
                "energy_mean": round(seg_e, 4),
                "intensity": intensity,
                "recommended_camera": cam_list[(idx - 1) % len(cam_list)],
                "music_accent_local_frame": int(accent_local),
                "music_accent_ratio": round(accent_local / max(1, f1 - f0 - 1), 3),
            }
        )
    return acts, shots


def _write_wav_stereo_16bit(path: Path, stereo: np.ndarray) -> None:
    clipped = np.clip(stereo, -0.995, 0.995)
    pcm16 = (clipped * 32767.0).astype("<i2")
    proc = subprocess.run(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y",
            "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "2", "-i", "-",
            "-c:a", "pcm_s16le", str(path),
        ],
        input=pcm16.tobytes(),
        capture_output=True,
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Error guardando WAV adaptado: {proc.stderr.decode(errors='ignore')}")


def build_dramatic_score(
    query_or_path: str,
    work_dir: Path,
    *,
    min_sec: float = 61.0,
    max_sec: float = 120.0,
    preferred_sec: Optional[float] = None,
    mood_hint: Optional[str] = None,
    cache_dir: Path = DEFAULT_CACHE_DIR,
) -> Dict[str, Any]:
    """
    Pipeline completo de adaptación musical:
    Nombre de canción -> búsqueda/caché -> análisis 24 fps -> recorte de máximo impacto visual ->
    `MUSICA_ADAPTADA.wav` + `PARTITURA_DRAMATICA.json`.
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    track_info = find_music_by_name(query_or_path, cache_dir=cache_dir)
    source_audio = Path(track_info["audio_path"])

    mono, stereo = decode_mono_and_stereo_48k(source_audio)
    features = analyze_full_track_24fps(mono)
    window = select_high_impact_window(features, min_sec=min_sec, max_sec=max_sec, preferred_sec=preferred_sec)

    s0_samples = int(window["start_frame"]) * SAMPLES_PER_FRAME
    s1_samples = int(window["end_frame"]) * SAMPLES_PER_FRAME
    total_frames = int(window["end_frame"]) - int(window["start_frame"])

    if window["needs_loop_extension"]:
        target_samples = total_frames * SAMPLES_PER_FRAME
        xfade = min(SAMPLE_RATE * 3, stereo.shape[0] // 4)
        chunks = [stereo.copy()]
        cur_len = stereo.shape[0]
        while cur_len < target_samples + SAMPLES_PER_FRAME:
            prev = chunks[-1]
            nxt = stereo.copy()
            if xfade > 0:
                fade_out = np.linspace(1.0, 0.0, xfade, dtype=np.float32)[:, None]
                fade_in = np.linspace(0.0, 1.0, xfade, dtype=np.float32)[:, None]
                prev[-xfade:] = prev[-xfade:] * fade_out + nxt[:xfade] * fade_in
                chunks.append(nxt[xfade:])
                cur_len += nxt.shape[0] - xfade
            else:
                chunks.append(nxt)
                cur_len += nxt.shape[0]
        cut_stereo = np.concatenate(chunks, axis=0)[:target_samples].copy()
        idx_map = np.arange(total_frames) % int(features["n_frames"])
        smooth_seg = features["smooth_1s"][idx_map]
        onset_seg = features["onset"][idx_map]
    else:
        cut_stereo = stereo[s0_samples:s1_samples].copy()
        f0, f1 = int(window["start_frame"]), int(window["end_frame"])
        smooth_seg = features["smooth_1s"][f0:f1]
        onset_seg = features["onset"][f0:f1]

    # Fundido de entrada orgánico (si entramos avanzado en la pista) y cola resonante de cierre
    if int(window["start_frame"]) > FPS:
        fi_samples = min(int(1.25 * SAMPLE_RATE), cut_stereo.shape[0] // 8)
        if fi_samples > 0:
            curve_in = np.sin(np.linspace(0.0, math.pi / 2.0, fi_samples, dtype=np.float32))[:, None]
            cut_stereo[:fi_samples] *= curve_in

    fo_samples = min(int(2.4 * SAMPLE_RATE), cut_stereo.shape[0] // 6)
    if fo_samples > 0:
        curve_out = np.cos(np.linspace(0.0, math.pi / 2.0, fo_samples, dtype=np.float32))[:, None]
        cut_stereo[-fo_samples:] *= curve_out

    adapted_wav = work_dir / "MUSICA_ADAPTADA.wav"
    _write_wav_stereo_16bit(adapted_wav, cut_stereo)

    beat_frames = _pick_beat_peaks(onset_seg, min_gap_frames=8, threshold=0.22)
    accent_frames = _pick_beat_peaks(onset_seg, min_gap_frames=24, threshold=0.44)
    acts, shots = _partition_shots_on_music(total_frames, smooth_seg, onset_seg, beat_frames)
    climax_frame = int(np.argmax(smooth_seg))
    mood = infer_music_mood(str(track_info.get("title") or query_or_path), features, mood_hint=mood_hint)

    score_doc = {
        "fps": FPS,
        "sample_rate": SAMPLE_RATE,
        "total_frames": total_frames,
        "duration_sec": round(total_frames / FPS, 3),
        "music_source": track_info,
        "adapted_music_wav": str(adapted_wav.resolve()),
        "selected_window": window,
        "bpm_estimate": round(float(features["bpm"]), 1),
        "inferred_mood": mood,
        "climax_peak_frame": climax_frame,
        "climax_peak_sec": round(climax_frame / FPS, 3),
        "beat_frames": beat_frames,
        "accent_frames": accent_frames,
        "acts": acts,
        "shots": shots,
        "energy_curve_24fps": [round(float(v), 4) for v in np.clip(smooth_seg, 0.0, 1.0)],
    }

    score_json = work_dir / "PARTITURA_DRAMATICA.json"
    score_json.write_text(json.dumps(score_doc, indent=2, ensure_ascii=False), encoding="utf-8")
    return score_doc


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Buscador y selector de tramo musical de alto impacto (60-120s).")
    parser.add_argument("musica", help="Nombre de la canción (ej. 'Interstellar Hans Zimmer') o ruta local.")
    parser.add_argument("--out", default=str(ROOT / "entregas" / "_prueba_musica"), help="Carpeta de salida.")
    parser.add_argument("--min-sec", type=float, default=61.0)
    parser.add_argument("--max-sec", type=float, default=120.0)
    parser.add_argument("--preferred-sec", type=float, default=None)
    args = parser.parse_args()

    result = build_dramatic_score(
        args.musica,
        Path(args.out),
        min_sec=args.min_sec,
        max_sec=args.max_sec,
        preferred_sec=args.preferred_sec,
    )
    print(
        json.dumps(
            {
                "title": result["music_source"]["title"],
                "duration_sec": result["duration_sec"],
                "mood": result["inferred_mood"],
                "selected_window": result["selected_window"],
                "shots_count": len(result["shots"]),
            },
            indent=2,
            ensure_ascii=False,
        )
    )
