#!/usr/bin/env python3
"""
Motor Cinematográfico de Sonido Contextual (Foley de 4 Capas Sin Voz) + Música Continua (-14.8 LUFS).

Reglas estrictas del formato:
1. CERO voz humana hablada (sin TTS, sin diálogos, sin susurros articulados).
2. La música adaptada suena de principio a fin conduciendo toda la emoción del cortometraje.
3. El Foley nace únicamente de lo que ocurre físicamente en escena según el contexto:
   - Capa 1: Room Tone espacial continuo (aire cósmico, zumbido fluorescente sutil, brisa de atardecer).
   - Capa 2: Caminatas orgánicas diferenciadas por superficie (`stone_echo`, `wood_warm`, `metal_corridor`)
     y estado emocional (`cautious`, `tired_drag`, `normal`, `urgent_run`) con paneo estéreo real.
   - Capa 3: Respiraciones fisiológicas contextuales (`calm_nasal`, `tense_inhale_hold`, `heavy_pant`, `warm_sigh`).
   - Capa 4: Micro-detalles de primerísimo plano (`eye_focus_blink`, `cloth_rustle`, `hand_touch`)
     y sonidos metafóricos (`clock_tick_clean` -> `clock_tick_monster`, `light_switch_click`, `anomaly_sub_pulse`).
4. Tejido dinámico Música <-> Foley + Masterización EBU R128 en 2 pasadas (-14.8 LUFS, -1.5 dBTP).
"""

from __future__ import annotations

import json
import math
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

SAMPLE_RATE = 48000
FPS = 24


def _bandpass_fft(signal: np.ndarray, low_hz: float, high_hz: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    n = signal.size
    if n < 8:
        return signal
    spec = np.fft.rfft(signal)
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    mask = ((freqs >= low_hz) & (freqs <= high_hz)).astype(np.float32)
    # Suavizar bordes del filtro para evitar timbre metálico artificial
    if mask.size > 12:
        mask = np.convolve(mask, [0.15, 0.7, 0.15], mode="same")
    return np.fft.irfft(spec * mask, n=n).astype(np.float32)


def _pan_stereo(mono: np.ndarray, pan: float) -> np.ndarray:
    p = max(-0.9, min(0.9, float(pan)))
    angle = (p + 1.0) * (math.pi / 4.0)
    left = math.cos(angle)
    right = math.sin(angle)
    return np.column_stack((mono * left, mono * right)).astype(np.float32)


def _add_early_echo(stereo: np.ndarray, delay_ms: float, decay: float) -> np.ndarray:
    delay = int(round((delay_ms / 1000.0) * SAMPLE_RATE))
    if delay <= 0 or decay <= 0.01:
        return stereo
    out = np.zeros((stereo.shape[0] + delay * 2, 2), dtype=np.float32)
    out[: stereo.shape[0]] += stereo
    # Cruzar ligeramente L/R en la reflexión para sensación espacial real
    out[delay : delay + stereo.shape[0], 0] += stereo[:, 1] * decay
    out[delay : delay + stereo.shape[0], 1] += stereo[:, 0] * (decay * 0.92)
    out[delay * 2 : delay * 2 + stereo.shape[0]] += stereo * (decay * 0.35)
    return out


def synth_room_tone(kind: str, total_samples: int, rng: np.random.Generator) -> np.ndarray:
    """Genera aire espacial continuo muy sutil (-33 dB a -29 dB) para que nunca haya vacío digital muerto."""
    white_l = rng.standard_normal(total_samples).astype(np.float32)
    white_r = rng.standard_normal(total_samples).astype(np.float32)
    t = np.arange(total_samples, dtype=np.float32) / SAMPLE_RATE

    if kind == "office_fluorescent_hum":
        air_l = _bandpass_fft(white_l, 90.0, 950.0) * 0.012
        air_r = _bandpass_fft(white_r, 90.0, 950.0) * 0.012
        hum = (0.0055 * np.sin(2 * math.pi * 60.0 * t) + 0.0022 * np.sin(2 * math.pi * 180.0 * t)).astype(np.float32)
        return np.column_stack((air_l + hum, air_r + hum))

    if kind == "warm_evening_breeze":
        swell = (0.65 + 0.35 * np.sin(2 * math.pi * 0.11 * t)).astype(np.float32)
        breeze_l = _bandpass_fft(white_l, 140.0, 1800.0) * 0.015 * swell
        breeze_r = _bandpass_fft(white_r, 140.0, 1800.0) * 0.015 * swell
        return np.column_stack((breeze_l, breeze_r))

    # cosmic_void_air (por defecto: profundidad sub-grave suave + aire frío)
    swell = (0.60 + 0.40 * np.sin(2 * math.pi * 0.07 * t)).astype(np.float32)
    void_l = _bandpass_fft(white_l, 38.0, 420.0) * 0.018 * swell
    void_r = _bandpass_fft(white_r, 38.0, 420.0) * 0.018 * swell
    sub = (0.007 * np.sin(2 * math.pi * 46.0 * t) * swell).astype(np.float32)
    return np.column_stack((void_l + sub, void_r + sub))


def synth_footstep(surface: str, pace: str, pan: float, rng: np.random.Generator) -> np.ndarray:
    """Sintetiza una pisada física realista con contacto de talón + apoyo de suela + reflexión del lugar."""
    jitter = float(rng.uniform(0.93, 1.08))
    dur_s = 0.34 if pace == "tired_drag" else 0.19 if pace == "urgent_run" else 0.25
    n = int(round(dur_s * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
    noise = rng.standard_normal(n).astype(np.float32)

    if surface == "wood_warm":
        thump = np.sin(2 * math.pi * (105.0 * jitter) * t) * np.exp(-t * 36.0)
        sole = _bandpass_fft(noise, 260.0, 2100.0) * np.exp(-np.maximum(0.0, t - 0.025) * 28.0)
        sig = 0.55 * thump + 0.40 * sole
        echo_ms, echo_decay = 28.0, 0.16
    elif surface == "metal_corridor":
        thump = (
            0.6 * np.sin(2 * math.pi * (135.0 * jitter) * t)
            + 0.3 * np.sin(2 * math.pi * (420.0 * jitter) * t)
        ) * np.exp(-t * 30.0)
        sole = _bandpass_fft(noise, 500.0, 3800.0) * np.exp(-t * 32.0)
        sig = 0.50 * thump + 0.42 * sole
        echo_ms, echo_decay = 54.0, 0.26
    else:  # stone_echo
        thump = np.sin(2 * math.pi * (82.0 * jitter) * t) * np.exp(-t * 40.0)
        grit = _bandpass_fft(noise, 400.0, 3400.0) * np.exp(-np.maximum(0.0, t - 0.018) * 34.0)
        sig = 0.52 * thump + 0.44 * grit
        echo_ms, echo_decay = 68.0, 0.28

    if pace == "tired_drag":
        scuff = _bandpass_fft(noise, 350.0, 1900.0) * np.exp(-((t - 0.11) ** 2) / 0.006) * 0.28
        sig = sig * 0.72 + scuff
    elif pace == "cautious":
        sig *= 0.65
    elif pace == "urgent_run":
        sig *= 1.15

    gain = 0.14 * float(rng.uniform(0.88, 1.10))
    st = _pan_stereo((sig * gain).astype(np.float32), pan)
    return _add_early_echo(st, echo_ms, echo_decay)


def synth_breath(style: str, pan: float, rng: np.random.Generator) -> np.ndarray:
    """
    Sintetiza respiración humana fisiológica pura (flujo de aire por formantes nasales/orales, CERO cuerdas vocales).
    """
    if style == "heavy_pant":
        dur_s = 0.52
    elif style == "tense_inhale_hold":
        dur_s = 0.78
    elif style == "warm_sigh":
        dur_s = 1.05
    else:
        dur_s = 0.88

    n = int(round(dur_s * SAMPLE_RATE))
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    raw = rng.standard_normal(n).astype(np.float32)

    # Formantes suaves de cavidad respiratoria (sin fonación ni voz)
    f1 = _bandpass_fft(raw, 240.0, 680.0) * 0.55
    f2 = _bandpass_fft(raw, 900.0, 2300.0) * 0.35
    f3 = _bandpass_fft(raw, 2600.0, 4600.0) * 0.12
    air = f1 + f2 + f3

    if style == "tense_inhale_hold":
        # Inhalación contenida que se corta en silencio tenso
        env = (np.maximum(0.0, np.sin(np.clip(t / 0.72, 0.0, 1.0) * math.pi)) ** 1.4) * (t < 0.74).astype(np.float32)
        gain = 0.055
    elif style == "heavy_pant":
        env = np.maximum(0.0, np.sin(t * math.pi)) ** 0.9
        gain = 0.068
    elif style == "warm_sigh":
        env = (np.maximum(0.0, t) ** 0.35) * np.exp(-t * 3.1) * 2.1
        gain = 0.048
    else:  # calm_nasal
        env = np.maximum(0.0, np.sin(t * math.pi)) ** 1.6
        gain = 0.038

    mono = (air * env * gain * float(rng.uniform(0.9, 1.08))).astype(np.float32)
    return _pan_stereo(mono, pan)


def synth_micro_or_metaphor(event: Dict[str, Any], rng: np.random.Generator) -> np.ndarray:
    """Sintetiza micro-sonidos de primer plano (parpadeo/roce) y sonidos ancla metafóricos."""
    kind = event.get("kind", "")
    sub = event.get("subtype", "")
    pan = float(event.get("pan", 0.0))

    if kind == "eye_micro":
        # Sutilísimo detalle orgánico (-28 dB) de parpadeo / micro-giro de mirada en primer plano
        n = int(round(0.085 * SAMPLE_RATE))
        t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
        noise = _bandpass_fft(rng.standard_normal(n).astype(np.float32), 650.0, 3200.0)
        soft_click = np.sin(2 * math.pi * 240.0 * t) * np.exp(-t * 95.0) * 0.25
        sig = (noise * np.exp(-t * 55.0) * 0.75 + soft_click) * 0.028
        return _pan_stereo(sig.astype(np.float32), pan)

    if kind == "cloth_or_touch":
        n = int(round(0.32 * SAMPLE_RATE))
        t = np.linspace(0.0, 1.0, n, dtype=np.float32)
        rustle = _bandpass_fft(rng.standard_normal(n).astype(np.float32), 450.0, 3600.0)
        env = np.maximum(0.0, np.sin(t * math.pi)) ** 1.5
        if sub == "hand_touch":
            tap = np.sin(2 * math.pi * 130.0 * t * 0.32) * np.exp(-t * 24.0) * 0.4
            sig = (rustle * env * 0.5 + tap) * 0.065
        else:
            sig = rustle * env * 0.052
        return _pan_stereo(sig.astype(np.float32), pan)

    if sub in ("clock_tick_clean", "clock_tick_monster"):
        weight = float(event.get("morph_weight", 1.0 if sub == "clock_tick_monster" else 0.0))
        dur_s = 0.16 + 0.48 * weight
        n = int(round(dur_s * SAMPLE_RATE))
        t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
        # El tic-tac limpio (1400 Hz) va mutando hacia un golpe cavernoso de bestia/péndulo (52 Hz)
        clean_tick = np.sin(2 * math.pi * 1380.0 * t) * np.exp(-t * 95.0) * (1.0 - 0.55 * weight)
        monster_step = (
            np.sin(2 * math.pi * (58.0 - 14.0 * weight) * t) * np.exp(-t * (14.0 - 6.0 * weight))
            + 0.35 * _bandpass_fft(rng.standard_normal(n).astype(np.float32), 45.0, 260.0) * np.exp(-t * 11.0)
        ) * weight
        sig = (0.075 * clean_tick + 0.165 * monster_step).astype(np.float32)
        return _add_early_echo(_pan_stereo(sig, pan), 82.0, 0.32 * weight)

    if sub == "anomaly_sub_pulse":
        n = int(round(1.35 * SAMPLE_RATE))
        t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
        freq_sweep = 68.0 - 26.0 * (t / 1.35)
        sub_wave = np.sin(2 * math.pi * freq_sweep * t) * np.exp(-t * 2.4)
        shimmer = _bandpass_fft(rng.standard_normal(n).astype(np.float32), 900.0, 3400.0) * np.exp(-t * 3.2) * 0.18
        return _add_early_echo(_pan_stereo(((sub_wave + shimmer) * 0.18).astype(np.float32), 0.0), 95.0, 0.30)

    if sub in ("light_switch_click", "machine_relay_click"):
        n = int(round(0.11 * SAMPLE_RATE))
        t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
        snap = (
            np.sin(2 * math.pi * 1950.0 * t) * np.exp(-t * 140.0)
            + 0.6 * _bandpass_fft(rng.standard_normal(n).astype(np.float32), 800.0, 4800.0) * np.exp(-t * 110.0)
        ) * 0.11
        return _add_early_echo(_pan_stereo(snap.astype(np.float32), pan), 38.0, 0.20)

    # paper_note_flutter u objeto delicado por defecto
    n = int(round(0.28 * SAMPLE_RATE))
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    flutter = _bandpass_fft(rng.standard_normal(n).astype(np.float32), 900.0, 5200.0) * (np.maximum(0.0, np.sin(t * math.pi)) ** 1.4) * 0.055
    return _pan_stereo(flutter.astype(np.float32), pan)


def build_foley_stem(
    total_frames: int,
    foley_events: List[Dict[str, Any]],
    *,
    room_tone_kind: str,
    energy_curve_24fps: List[float],
    seed: int = 42,
) -> Tuple[np.ndarray, Dict[str, int]]:
    """Construye la pista estéreo completa de Foley a 48 kHz sincronizada al milisegundo."""
    rng = np.random.default_rng(seed)
    total_samples = total_frames * (SAMPLE_RATE // FPS)
    stem = synth_room_tone(room_tone_kind, total_samples, rng)
    counts: Dict[str, int] = {"footstep": 0, "breath": 0, "eye_micro": 0, "cloth_or_touch": 0, "metaphor": 0}

    for ev in foley_events:
        t_sec = float(ev.get("time_sec", 0.0))
        start_idx = int(round(t_sec * SAMPLE_RATE))
        if start_idx < 0 or start_idx >= total_samples - 200:
            continue

        kind = str(ev.get("kind") or "")
        if kind == "footstep":
            clip = synth_footstep(
                str(ev.get("surface") or "stone_echo"),
                str(ev.get("pace") or "normal"),
                float(ev.get("pan") or 0.0),
                rng,
            )
        elif kind == "breath":
            clip = synth_breath(str(ev.get("style") or "calm_nasal"), float(ev.get("pan") or 0.0), rng)
        else:
            clip = synth_micro_or_metaphor(ev, rng)

        counts[kind] = counts.get(kind, 0) + 1

        # Atenuación adaptativa inteligente según la energía de la música en ese fotograma:
        # En pasajes suaves el Foley suena íntimo (1.0x); en pleno clímax musical cede espacio (0.58x)
        # salvo los golpes metafóricos que conservan presencia (0.85x).
        f_idx = min(len(energy_curve_24fps) - 1, max(0, int(round(t_sec * FPS))))
        m_energy = float(energy_curve_24fps[f_idx]) if energy_curve_24fps else 0.4
        if kind == "metaphor":
            dyn_gain = 1.0 - 0.18 * m_energy
        else:
            dyn_gain = 1.05 - 0.46 * m_energy

        end_idx = min(total_samples, start_idx + clip.shape[0])
        seg_len = end_idx - start_idx
        if seg_len > 0:
            stem[start_idx:end_idx] += clip[:seg_len] * dyn_gain

    # Suavizar extremos 0.3s para evitar cualquier clic al inicio/cierre
    edge = min(int(0.3 * SAMPLE_RATE), total_samples // 10)
    if edge > 0:
        stem[:edge] *= np.linspace(0.0, 1.0, edge, dtype=np.float32)[:, None]
        stem[-edge:] *= np.linspace(1.0, 0.0, edge, dtype=np.float32)[:, None]

    return np.clip(np.nan_to_num(stem, nan=0.0, posinf=0.0, neginf=0.0), -0.98, 0.98), counts


def _write_pcm16_wav(path: Path, stereo: np.ndarray) -> None:
    pcm16 = (np.clip(stereo, -0.995, 0.995) * 32767.0).astype("<i2")
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y",
            "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "2", "-i", "-",
            "-c:a", "pcm_s16le", str(path),
        ],
        input=pcm16.tobytes(),
        check=True,
        timeout=60,
    )


def _measure_ebur128(audio_path: Path) -> Dict[str, float]:
    proc = subprocess.run(
        [
            "ffmpeg", "-nostdin", "-hide_banner", "-i", str(audio_path),
            "-af", "loudnorm=I=-14.8:TP=-1.5:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        timeout=90,
    )
    log = (proc.stderr or "") + "\n" + (proc.stdout or "")
    matches = list(re.finditer(r"\{\s*\"input_i\"\s*:.*?\}", log, flags=re.DOTALL))
    if not matches:
        raise RuntimeError(f"No se pudo medir sonoridad EBU R128 en {audio_path}")
    data = json.loads(matches[-1].group(0))
    return {
        "input_i": float(data["input_i"]),
        "input_tp": float(data["input_tp"]),
        "input_lra": float(data["input_lra"]),
        "input_thresh": float(data["input_thresh"]),
        "target_offset": float(data["target_offset"]),
    }


def mix_and_master_shortfilm_audio(
    adapted_music_wav: Path,
    work_dir: Path,
    *,
    total_frames: int,
    foley_events: List[Dict[str, Any]],
    room_tone_kind: str,
    energy_curve_24fps: List[float],
    target_lufs: float = -14.8,
    target_tp: float = -1.5,
) -> Dict[str, Any]:
    """
    Genera `FOLEY_CONTEXTUAL_SIN_VOZ.wav` y lo integra con `MUSICA_ADAPTADA.wav` (música continua 100% del tiempo)
    mediante masterización EBU R128 de 2 pasadas en `MASTER_AUDIO_CORTOMETRAJE.m4a`.
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    foley_stereo, event_counts = build_foley_stem(
        total_frames,
        foley_events,
        room_tone_kind=room_tone_kind,
        energy_curve_24fps=energy_curve_24fps,
    )
    foley_wav = work_dir / "FOLEY_CONTEXTUAL_SIN_VOZ.wav"
    _write_pcm16_wav(foley_wav, foley_stereo)

    premix_wav = work_dir / "_PREMIX_MUSICA_MAS_FOLEY.wav"
    total_dur = total_frames / FPS

    # Música protagonista continua (1.0) + Foley contextual orgánico (0.82) con limitador preventivo antes de loudnorm
    filter_premix = (
        "[0:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume=1.0[music];"
        "[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
        "highpass=f=32,lowpass=f=14500,volume=0.84[foley];"
        "[music][foley]amix=inputs=2:duration=first:normalize=0,"
        "alimiter=limit=0.93:level=false[premix]"
    )
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y",
            "-i", str(adapted_music_wav),
            "-i", str(foley_wav),
            "-filter_complex", filter_premix,
            "-map", "[premix]",
            "-t", f"{total_dur:.6f}",
            "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
            str(premix_wav),
        ],
        check=True,
        timeout=90,
    )

    pass1 = _measure_ebur128(premix_wav)
    master_m4a = work_dir / "MASTER_AUDIO_CORTOMETRAJE.m4a"
    loudnorm_2pass = (
        f"loudnorm=I={target_lufs}:TP={target_tp}:LRA=11:"
        f"measured_I={pass1['input_i']}:measured_TP={pass1['input_tp']}:"
        f"measured_LRA={pass1['input_lra']}:measured_thresh={pass1['input_thresh']}:"
        f"offset={pass1['target_offset']}:linear=true:print_format=summary,"
        f"aresample={SAMPLE_RATE}"
    )
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y",
            "-i", str(premix_wav),
            "-af", loudnorm_2pass,
            "-t", f"{total_dur:.6f}",
            "-ar", str(SAMPLE_RATE), "-ac", "2",
            "-c:a", "aac", "-b:a", "256k",
            str(master_m4a),
        ],
        check=True,
        timeout=90,
    )
    premix_wav.unlink(missing_ok=True)
    final_metrics = _measure_ebur128(master_m4a)

    report = {
        "voice_present": False,
        "continuous_music": True,
        "foley_wav": str(foley_wav.resolve()),
        "master_audio_m4a": str(master_m4a.resolve()),
        "duration_sec": round(total_dur, 3),
        "foley_event_counts": event_counts,
        "ebur128_integrated_lufs": round(final_metrics["input_i"], 2),
        "ebur128_true_peak_dbtp": round(final_metrics["input_tp"], 2),
    }
    (work_dir / "CONTROL_SONIDO_FOLEY.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return report
