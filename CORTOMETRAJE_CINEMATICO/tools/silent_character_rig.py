#!/usr/bin/env python3
"""
Rig de Actuación Muda 3D + Multi-Personaje + Emisión Exacta de Eventos Físicos para Foley.

Reemplaza la antigua articulación por voz (`karlo_performance.py`) con actuación cinematográfica sin palabras:
- Cero movimiento de habla en la boca (labios cerrados, tensión, asombro silencioso o sonrisa cálida).
- Piernas articuladas desde la cadera con ciclo de caminata real, balanceo opuesto de brazos y rebote vertical.
- Respiración visible en torso y hombros sincronizada con eventos `breath` en la pista Foley.
- Micro-movimientos oculares (sácadas), cruce real de miradas 3D entre múltiples personajes y parpadeo lento.
- Soporte para múltiples personajes en escena: `Karlo`, `Elena` (interacción romántica/emocional),
  `Sombra` (el tiempo/presencia psicológica) y `Trabajador_N` (multitud sincronizada de crítica social).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

FPS = 24

CHARACTER_PALETTES: Dict[str, Dict[str, Any]] = {
    "Karlo": {
        "skin": "#bf8662",
        "nose": "#b57a5b",
        "hair": "#392e35",
        "hair_hi": "#493640",
        "eye": "#252c3a",
        "jacket": "#345b73",
        "shirt": "#dfd7c8",
        "pants": "#2b3648",
        "shoe": "#1e2430",
        "accent": "#18cfbe",
        "sculpted_blender_head": True,
    },
    "Elena": {
        "skin": "#d69e7e",
        "nose": "#c48a6b",
        "hair": "#5b2c26",
        "hair_hi": "#783c33",
        "eye": "#231f2e",
        "jacket": "#c95b4b",
        "shirt": "#fff3e2",
        "pants": "#3c4359",
        "shoe": "#2c242d",
        "accent": "#ffcb53",
        "sculpted_blender_head": False,
    },
    "Sombra": {
        "skin": "#222834",
        "nose": "#1b202b",
        "hair": "#131720",
        "hair_hi": "#1d2432",
        "eye": "#9ad8ff",
        "jacket": "#151a24",
        "shirt": "#1c2230",
        "pants": "#11151d",
        "shoe": "#0c0f15",
        "accent": "#64b5f6",
        "sculpted_blender_head": False,
    },
    "Trabajador": {
        "skin": "#9ea4ad",
        "nose": "#8c929b",
        "hair": "#3a3f47",
        "hair_hi": "#474d57",
        "eye": "#22262e",
        "jacket": "#4d545e",
        "shirt": "#68707a",
        "pants": "#363b42",
        "shoe": "#202429",
        "accent": "#7b838f",
        "sculpted_blender_head": False,
    },
}

EMOTION_PROFILES: Dict[str, Dict[str, float]] = {
    "suspense": {"smile": 0.02, "mouth_open": 0.019, "mouth_width": 0.130, "brow_lift": 0.008, "breath_hz": 0.34, "breath_amp": 0.026},
    "awe": {"smile": 0.08, "mouth_open": 0.036, "mouth_width": 0.106, "brow_lift": 0.021, "breath_hz": 0.28, "breath_amp": 0.034},
    "fear": {"smile": 0.0, "mouth_open": 0.028, "mouth_width": 0.124, "brow_lift": 0.018, "breath_hz": 0.62, "breath_amp": 0.042},
    "warmth": {"smile": 0.68, "mouth_open": 0.020, "mouth_width": 0.144, "brow_lift": 0.011, "breath_hz": 0.25, "breath_amp": 0.022},
    "shy_tenderness": {"smile": 0.54, "mouth_open": 0.018, "mouth_width": 0.138, "brow_lift": 0.009, "breath_hz": 0.27, "breath_amp": 0.024},
    "numb_routine": {"smile": 0.0, "mouth_open": 0.018, "mouth_width": 0.132, "brow_lift": -0.006, "breath_hz": 0.20, "breath_amp": 0.014},
    "melancholy": {"smile": 0.05, "mouth_open": 0.019, "mouth_width": 0.128, "brow_lift": 0.005, "breath_hz": 0.22, "breath_amp": 0.025},
}


def _block(pos: List[float], size: List[float], color: str, material: str = "paint") -> Dict[str, Any]:
    return {"shape": "box", "pos": [round(v, 4) for v in pos], "size": [round(v, 4) for v in size], "color": color, "material": material}


def _silent_mouth_track(frames: int, emotion: str, accent_ratio: float, breath_hz: float) -> Tuple[List[List[float]], float]:
    """
    Genera micro-tensión labial y respiración sutil SIN HABLAR.
    Nunca articula sílabas ni abre la boca como locución.
    """
    prof = EMOTION_PROFILES.get(emotion, EMOTION_PROFILES["suspense"])
    base_w = prof["mouth_width"]
    base_h = prof["mouth_open"]
    smile = prof["smile"]

    track: List[List[float]] = []
    for f in range(max(1, frames)):
        t = f / max(1, frames - 1)
        sec = f / FPS
        # Oscilación fisiológica mínima al exhalar/inhalar (imperceptible como habla, viva en primer plano)
        breath_wave = 0.5 * (1.0 - math.cos(2.0 * math.pi * breath_hz * sec))
        # Si es asombro o miedo, pequeño respingo silencioso al llegar al acento musical
        gasp = 0.0
        if emotion in ("awe", "fear") and t >= accent_ratio - 0.04:
            dist = abs(t - (accent_ratio + 0.06))
            gasp = max(0.0, 1.0 - dist / 0.18) * (0.016 if emotion == "awe" else 0.012)

        h = round(base_h + 0.0035 * breath_wave + gasp, 4)
        w = round(base_w - 0.006 * gasp, 4)
        track.append([w, h, 0.025])
    return track, smile


def _build_head(role: str, palette: Dict[str, Any], frames: int, emotion: str, accent_ratio: float, gaze_dir_x: int) -> List[Dict[str, Any]]:
    skin = palette["skin"]
    hair = palette["hair"]
    eye_col = palette["eye"]
    prof = EMOTION_PROFILES.get(emotion, EMOTION_PROFILES["suspense"])
    mouth_track, smile_val = _silent_mouth_track(frames, emotion, accent_ratio, prof["breath_hz"])

    head: List[Dict[str, Any]] = [
        _block([0, 0.31, 0], [0.63, 0.61, 0.52], skin, "skin"),
        _block([0, 0.64, -0.012], [0.67, 0.16, 0.56], hair, "cloth"),
        _block([-0.31, 0.39, -0.02], [0.09, 0.33, 0.43], hair, "cloth"),
        _block([0, 0.255, 0.269], [0.072, 0.068, 0.055], palette["nose"], "skin"),
        {
            **_block([0, 0.16, 0.269], [mouth_track[0][0], mouth_track[0][1], 0.025], "#753e3c", "skin"),
            "facial": "mouth",
            "speech": mouth_track,
            "smile": smile_val,
        },
    ]

    if role == "Elena":
        # Cabello largo estilizado con caída lateral y broche dorado cálido
        head.extend(
            [
                _block([0.22, 0.55, 0.23], [0.26, 0.15, 0.10], hair, "cloth"),
                _block([-0.33, 0.18, -0.05], [0.11, 0.48, 0.38], hair, "cloth"),
                _block([0.33, 0.18, -0.05], [0.11, 0.48, 0.38], hair, "cloth"),
                _block([0, 0.22, -0.24], [0.58, 0.54, 0.12], hair, "cloth"),
                _block([-0.23, 0.54, 0.29], [0.14, 0.06, 0.07], palette["accent"], "ceramic"),
            ]
        )
    else:
        head.extend(
            [
                _block([-0.20, 0.55, 0.236], [0.25, 0.16, 0.10], hair, "cloth"),
                _block([0.25, 0.52, -0.15], [0.17, 0.27, 0.26], hair, "cloth"),
                _block([-0.07, 0.68, 0.08], [0.38, 0.09, 0.25], palette["hair_hi"], "cloth"),
                _block([0.22, 0.54, 0.29], [0.17, 0.065, 0.07], palette["accent"], "ceramic"),
                _block([0.29, 0.59, 0.29], [0.065, 0.08, 0.07], palette["accent"], "ceramic"),
            ]
        )

    # Parpadeos emocionales y sácadas oculares (evitando el instante exacto del acento musical)
    blinks: List[Dict[str, Any]] = []
    if frames >= 30:
        blink_centers = [int(frames * 0.28), int(frames * 0.74)] if frames >= 72 else [int(frames * 0.38)]
        for c in blink_centers:
            if abs((c / max(1, frames - 1)) - accent_ratio) > 0.11 and 3 <= c <= frames - 4:
                span = max(1, frames - 1)
                blinks.extend(
                    [
                        {"t": round((c - 2) / span, 4), "size": [1, 1, 1]},
                        {"t": round(c / span, 4), "size": [1, 0.08, 1]},
                        {"t": round((c + 3) / span, 4), "size": [1, 1, 1]},
                    ]
                )

    for side in (-1, 1):
        x = round(side * 0.15, 4)
        brow_y = 0.441
        lift = prof["brow_lift"]
        peak_t = min(0.95, round(accent_ratio + 0.09, 4))
        brow_keys = [
            {"t": round(max(0.02, accent_ratio - 0.04), 4), "pos": [x, brow_y, 0.263]},
            {"t": peak_t, "pos": [x, round(brow_y + lift, 4), 0.263]},
            {"t": 1.0, "pos": [x, round(brow_y + lift * 0.65, 4), 0.263]},
        ]

        # Micro-sácadas de mirada hacia el interlocutor u objeto simbólico
        gx = round(x + gaze_dir_x * 0.013, 4)
        gy = round(0.342 + (0.004 if emotion in ("awe", "warmth") else -0.004 if emotion == "shy_tenderness" else 0.0), 4)
        gaze_keys = [
            {"t": round(max(0.04, accent_ratio - 0.15), 4), "pos": [round(x - gaze_dir_x * 0.004, 4), 0.339, 0.263]},
            {"t": round(accent_ratio, 4), "pos": [gx, gy, 0.263]},
            {"t": 1.0, "pos": [gx, 0.342, 0.263]},
        ]
        by_t: Dict[float, Dict[str, Any]] = {}
        for k in blinks + gaze_keys:
            by_t.setdefault(k["t"], {}).update(k)
        eye_keys = [by_t[t_val] for t_val in sorted(by_t)]

        head.extend(
            [
                _block([side * 0.318, 0.31, -0.008], [0.068, 0.138, 0.14], skin, "skin"),
                {**_block([x, brow_y, 0.263], [0.118, 0.033, 0.028], hair, "cloth"), "facial": "brow", "keys": brow_keys},
                {
                    "facial": "eye",
                    "pos": [x, 0.342, 0.263],
                    "keys": eye_keys,
                    "children": [
                        # Esclerótica clara + iris oscuro + brillo vivo para armonizar con el rostro esculpido
                        _block([0, 0, 0.006], [0.118, 0.122, 0.024], "#f6efe4" if role != "Sombra" else "#1b2432", "ceramic"),
                        _block([round(gaze_dir_x * 0.010, 4), -0.003, 0.016], [0.082, 0.094, 0.028], eye_col, "ceramic"),
                        _block([round(-0.016 + gaze_dir_x * 0.008, 4), 0.024, 0.032], [0.026, 0.024, 0.012], "#fffdf5", "signal" if role == "Sombra" else "paint"),
                    ],
                },
            ]
        )
    if smile_val >= 0.40:
        # Comisuras cálidas ascendentes en emociones tiernas/románticas para personajes no esculpidos
        for side in (-1, 1):
            head.append(_block([round(side * 0.072, 4), 0.172, 0.268], [0.026, 0.022, 0.024], "#753e3c", "skin"))
    return head


def build_silent_character(
    spec: Dict[str, Any],
    *,
    shot_start_frame: int,
    shot_frames: int,
    accent_ratio: float,
    surface: str = "stone_echo",
    is_eye_closeup: bool = False,
    focus_mode: str = "full_body",
    emit_foley: bool = True,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Construye el nodo 3D completo de un personaje mudo (con caminata, respiración y mirada)
    y devuelve `(character_node, foley_events)`.
    """
    role = str(spec.get("role") or "Karlo")
    base_role = "Trabajador" if role.startswith("Trabajador") else role
    palette = CHARACTER_PALETTES.get(base_role, CHARACTER_PALETTES["Karlo"])

    emotion = str(spec.get("emotion") or "suspense")
    action = str(spec.get("action") or "stand_breathe")
    start_pos = list(spec.get("pos") or [0.0, 0.0, 0.0])
    end_pos = list(spec.get("endPos") or start_pos)
    rot_y = float((spec.get("rot") or [0.0, 0.0, 0.0])[1])
    scale = float(spec.get("scale") or 1.0)
    gaze_dir_x = int(spec.get("gaze_dir_x") or 0)

    prof = EMOTION_PROFILES.get(emotion, EMOTION_PROFILES["suspense"])
    foley_events: List[Dict[str, Any]] = []
    duration_sec = shot_frames / FPS
    shot_start_sec = shot_start_frame / FPS

    # Calcular desplazamiento y pasos reales si hay caminata
    dx = end_pos[0] - start_pos[0]
    dz = end_pos[2] - start_pos[2]
    travel_dist = math.hypot(dx, dz)
    walking = action.startswith("walk") or travel_dist > 0.12

    if walking and travel_dist > 0.02:
        rot_y = math.degrees(math.atan2(dx, dz))

    stride_len = 0.52 * max(0.6, scale)
    if action == "walk_urgent":
        steps_count = max(3, int(round(max(travel_dist, duration_sec * 1.6) / (stride_len * 0.9))))
        swing_deg = 32.0
        pace = "urgent_run"
    elif action == "walk_cautious":
        steps_count = max(2, int(round(max(travel_dist, duration_sec * 0.75) / (stride_len * 0.85))))
        swing_deg = 17.0
        pace = "cautious"
    elif action == "walk_tired" or emotion == "numb_routine":
        steps_count = max(2, int(round(max(travel_dist, duration_sec * 0.85) / stride_len)))
        swing_deg = 14.0
        pace = "tired_drag"
    elif walking:
        steps_count = max(2, int(round(max(travel_dist, duration_sec * 1.05) / stride_len)))
        swing_deg = 23.0
        pace = "normal"
    else:
        steps_count = 0
        swing_deg = 0.0
        pace = "still"

    # Claves de piernas (pivote en cadera y=0.57) y brazos (pivote en hombro y=1.045)
    leg_keys_l: List[Dict[str, Any]] = []
    leg_keys_r: List[Dict[str, Any]] = []
    arm_keys_l: List[Dict[str, Any]] = []
    arm_keys_r: List[Dict[str, Any]] = []
    root_keys: List[Dict[str, Any]] = []

    if walking and steps_count >= 2:
        samples = max(steps_count * 2 + 1, 5)
        for i in range(1, samples + 1):
            u = round(i / samples, 4)
            phase = u * steps_count * math.pi
            leg_angle = round(math.sin(phase) * swing_deg, 2)
            bob = round(abs(math.cos(phase)) * 0.022 * scale, 4)
            px = round(start_pos[0] + dx * u, 4)
            py = round(start_pos[1] + (end_pos[1] - start_pos[1]) * u + bob, 4)
            pz = round(start_pos[2] + dz * u, 4)
            root_keys.append({"t": u, "pos": [px, py, pz], "ease": "linear"})
            leg_keys_l.append({"t": u, "rot": [leg_angle, 0, 0]})
            leg_keys_r.append({"t": u, "rot": [-leg_angle, 0, 0]})
            arm_keys_l.append({"t": u, "rot": [-leg_angle * 0.65 - 6, 0, -5]})
            arm_keys_r.append({"t": u, "rot": [leg_angle * 0.65 - 6, 0, 5]})

        # Cada medio ciclo (k + 0.5)/steps_count planta un pie en el suelo
        if emit_foley:
            for k in range(steps_count):
                u_step = (k + 0.48) / steps_count
                if 0.04 <= u_step <= 0.97:
                    step_x = start_pos[0] + dx * u_step
                    pan = max(-0.75, min(0.75, step_x / 2.2))
                    foley_events.append(
                        {
                            "kind": "footstep",
                            "time_sec": round(shot_start_sec + u_step * duration_sec, 3),
                            "surface": surface,
                            "pace": pace,
                            "foot": "L" if k % 2 == 0 else "R",
                            "pan": round(pan, 3),
                            "character": role,
                        }
                    )
    else:
        # En reposo: gestos silenciosos expresivos (extender mano, llevar mano al pecho o contemplar)
        if action in ("reach_out", "touch_object", "offer_hand"):
            peak_u = round(min(0.88, max(0.30, accent_ratio)), 4)
            arm_keys_r = [
                {"t": round(max(0.05, peak_u - 0.22), 4), "rot": [-14, 0, 6]},
                {"t": peak_u, "rot": [-68, -10, 8]},
                {"t": 1.0, "rot": [-62, -8, 6]},
            ]
            arm_keys_l = [{"t": 0.5, "rot": [-12, 0, -6]}, {"t": 1.0, "rot": [-10, 0, -5]}]
            if emit_foley:
                foley_events.append(
                    {
                        "kind": "cloth_or_touch",
                        "subtype": "hand_touch" if action == "touch_object" else "cloth_rustle",
                        "time_sec": round(shot_start_sec + peak_u * duration_sec, 3),
                        "pan": round(max(-0.7, min(0.7, start_pos[0] / 2.2)), 3),
                        "character": role,
                    }
                )
        elif action == "step_back_awe":
            peak_u = round(min(0.85, max(0.25, accent_ratio)), 4)
            back_z = round(start_pos[2] - 0.22 * math.cos(math.radians(rot_y)), 4)
            back_x = round(start_pos[0] - 0.22 * math.sin(math.radians(rot_y)), 4)
            root_keys = [
                {"t": round(max(0.04, peak_u - 0.08), 4), "pos": start_pos},
                {"t": round(min(0.96, peak_u + 0.14), 4), "pos": [back_x, start_pos[1], back_z]},
            ]
            arm_keys_l = [{"t": peak_u, "rot": [-28, 0, -24]}, {"t": 1.0, "rot": [-18, 0, -14]}]
            arm_keys_r = [{"t": peak_u, "rot": [-28, 0, 24]}, {"t": 1.0, "rot": [-18, 0, 14]}]
            if emit_foley:
                foley_events.append(
                    {
                        "kind": "footstep",
                        "time_sec": round(shot_start_sec + (peak_u + 0.10) * duration_sec, 3),
                        "surface": surface,
                        "pace": "cautious",
                        "foot": "R",
                        "pan": round(max(-0.7, min(0.7, start_pos[0] / 2.2)), 3),
                        "character": role,
                    }
                )

    # Respiración física en el torso + emisión de eventos `breath` contextuales
    breath_hz = prof["breath_hz"]
    breath_amp = prof["breath_amp"]
    cycles = max(1, int(round(duration_sec * breath_hz)))
    torso_keys: List[Dict[str, Any]] = []
    for c_idx in range(cycles):
        u_inhale = round((c_idx + 0.42) / cycles, 4)
        u_exhale = round((c_idx + 0.94) / cycles, 4)
        if 0.05 < u_inhale < 0.96:
            torso_keys.append(
                {
                    "t": u_inhale,
                    "size": [round(1.0 + breath_amp * 0.65, 4), round(1.0 + breath_amp, 4), round(1.0 + breath_amp * 1.15, 4)],
                }
            )
            if emit_foley and role in ("Karlo", "Elena"):
                b_style = (
                    "tense_inhale_hold" if emotion in ("suspense", "awe")
                    else "heavy_pant" if emotion == "fear" or action == "walk_urgent"
                    else "warm_sigh" if emotion in ("warmth", "shy_tenderness")
                    else "calm_nasal"
                )
                # En escenas con pareja evitamos pisar respiraciones idénticas en el mismo milisegundo
                offset = 0.24 if role == "Elena" else 0.0
                b_time = shot_start_sec + u_inhale * duration_sec + offset
                if b_time < shot_start_sec + duration_sec - 0.25:
                    foley_events.append(
                        {
                            "kind": "breath",
                            "style": b_style,
                            "time_sec": round(b_time, 3),
                            "pan": round(max(-0.65, min(0.65, start_pos[0] / 2.2)), 3),
                            "character": role,
                        }
                    )
        if 0.10 < u_exhale <= 1.0:
            torso_keys.append({"t": u_exhale, "size": [1.0, 1.0, 1.0]})

    # Micro-sonido sutilísimo de mirada / parpadeo SOLO en primerísimo primer plano de ojos
    if emit_foley and is_eye_closeup and role in ("Karlo", "Elena"):
        foley_events.append(
            {
                "kind": "eye_micro",
                "subtype": "eye_focus_blink",
                "time_sec": round(shot_start_sec + accent_ratio * duration_sec, 3),
                "pan": 0.0,
                "character": role,
            }
        )

    # Animación expresiva del cuello/cabeza
    head_pitch_peak = -10.0 if emotion == "awe" else 7.0 if emotion in ("melancholy", "numb_routine") else -4.0
    head_yaw_target = gaze_dir_x * 14.0
    head_keys = [
        {"t": round(max(0.05, accent_ratio - 0.16), 4), "rot": [2.0, round(head_yaw_target * 0.35, 2), 0.0]},
        {"t": round(min(0.94, accent_ratio + 0.06), 4), "rot": [head_pitch_peak, round(head_yaw_target, 2), round(gaze_dir_x * 2.5, 2)]},
        {"t": 1.0, "rot": [round(head_pitch_peak * 0.55, 2), round(head_yaw_target * 0.85, 2), 0.0]},
    ]

    head_children = _build_head(base_role, palette, shot_frames, emotion, accent_ratio, gaze_dir_x)

    torso_group = {
        "pos": [0.0, 0.85, 0.0],
        "size": [1.0, 1.0, 1.0],
        "keys": torso_keys,
        **({"focus": True} if focus_mode == "upper_body_hands" else {}),
        "children": [
            _block([0, 0, 0], [0.55, 0.55, 0.38], palette["jacket"], "cloth"),
            _block([0, 0.02, 0.196], [0.18, 0.49, 0.024], palette["shirt"], "cloth"),
        ],
    }

    arm_l = {
        "pos": [-0.324, 1.045, 0.0],
        "rot": [-8, 0, -5],
        **({"keys": arm_keys_l} if arm_keys_l else {}),
        "children": [
            _block([0, -0.11, 0], [0.162, 0.25, 0.195], palette["jacket"], "cloth"),
            _block([0, -0.245, 0], [0.152, 0.055, 0.185], palette["shirt"], "cloth"),
            _block([0, -0.32, 0.018], [0.142, 0.142, 0.172], palette["skin"], "skin"),
        ],
    }
    arm_r = {
        "pos": [0.324, 1.045, 0.0],
        "rot": [-8, 0, 5],
        **({"focus": True} if focus_mode in ("hands_prop", "upper_body_hands") else {}),
        **({"keys": arm_keys_r} if arm_keys_r else {}),
        "children": [
            _block([0, -0.11, 0], [0.162, 0.25, 0.195], palette["jacket"], "cloth"),
            _block([0, -0.245, 0], [0.152, 0.055, 0.185], palette["shirt"], "cloth"),
            _block([0, -0.32, 0.018], [0.142, 0.142, 0.172], palette["skin"], "skin"),
        ],
    }

    def _leg(side: int, keys: List[Dict[str, Any]]) -> Dict[str, Any]:
        return {
            "pos": [round(side * 0.15, 4), 0.57, 0.0],
            "rot": [0, 0, 0],
            **({"keys": keys} if keys else {}),
            "children": [
                _block([0, -0.25, 0], [0.212, 0.50, 0.29], palette["pants"], "cloth"),
                _block([0, -0.49, 0.035], [0.236, 0.15, 0.385], palette["shoe"], "rubber"),
                _block([0, -0.538, 0.05], [0.245, 0.04, 0.40], "#5c6672", "rubber"),
            ],
        }

    head_group = {
        "pos": [0.0, 1.12, 0.0],
        "rot": [0.0, 0.0, 0.0],
        "keys": head_keys,
        **({"focus": True} if focus_mode in ("face_eyes", "upper_body_hands") else {}),
        "children": head_children,
    }

    char_node: Dict[str, Any] = {
        "character": role,
        "sculpted_head": bool(palette["sculpted_blender_head"] and role == "Karlo"),
        "focus": bool(focus_mode == "full_body"),
        "pos": [round(v, 4) for v in start_pos],
        "rot": [0.0, round(rot_y, 2), 0.0],
        "size": [round(scale, 4)] * 3,
        **({"keys": root_keys} if root_keys else {}),
        "children": [
            head_group,
            torso_group,
            arm_l,
            arm_r,
            _leg(-1, leg_keys_l),
            _leg(1, leg_keys_r),
        ],
    }
    return char_node, foley_events
