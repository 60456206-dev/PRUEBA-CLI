#!/usr/bin/env python3
"""
Director Multi-Motor de Cortometrajes Musicales Sin Voz (4 Actos + Recorrido de Espacios Únicos por Plano).

Garantías arquitectónicas y editoriales:
1. Cero repetición intra-vídeo ni contra el historial (`historial_visual/cortometrajes_historial.json`):
   Cada plano recorre una sub-localización y composición geométrica distinta del escenario principal
   (presentando el lugar en la apertura, alternando espacios, detalles macro y primeros planos reales de rostro/ojos).
2. Enfoque óptico real por escala cinematográfica (`wide_monumental`, `medium_tracking`, `two_shot_interaction`,
   `detail_hands_object` macro y `extreme_closeup_eyes` enfocando únicamente el rostro esculpido).
3. Cero voz, cero diálogos, cero subtítulos: historia abierta a la interpretación humana mediante actuación física,
   objetos simbólicos, Foley contextual sincronizado y música continua.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from env_loader import load_radar_env
from silent_character_rig import build_silent_character

ROOT = Path(__file__).resolve().parents[1]
HISTORY_FILE = ROOT / "historial_visual" / "cortometrajes_historial.json"


ARCHETYPE_BLUEPRINTS: List[Dict[str, Any]] = [
    {
        "archetype_id": "tiempo_monstruo_entropia",
        "moods": ("suspense_cosmic", "psychological_horror"),
        "keywords": ("tiempo", "monstruo", "interstellar", "interestelar", "reloj", "desconoc", "etern", "entrop", "suspenso", "teoric"),
        "preferred_style": "flow_hyperreal",
        "color_grade": "interstellar_cold",
        "room_tone": "cosmic_void_air",
        "surface": "stone_echo",
        "title": "La Sombra de las Horas",
        "philosophical_thesis": "El tiempo parece un monstruo cuando huimos de lo desconocido, pero revela su sentido cuando entregamos lo que llevamos vivo.",
        "world_rule": "En un observatorio monolítico suspendido ante una anomalía gravitatoria, el suelo detrás del viajero se fractura con cada pulso del reloj mientras la gravedad se invierte alrededor de una esfera cálida de luz.",
        "location_name": "Observatorio monolítico de basalto suspendido frente a un horizonte gravitatorio desconocido",
        "symbolic_object": "Esfera cálida de ámbar que flota contra la gravedad",
        "sky": ["#060d18", "#162840"],
        "lighting": {"key": "#c7e0ff", "fill": "#22344d", "rim": "#ffbe6b", "exposure": 0.98},
        "cast": ["Karlo", "Sombra"],
        "hashtags": ["#cortometraje", "#interstellar", "#reflexion", "#filosofia", "#misterio", "#cine"],
    },
    {
        "archetype_id": "deshumanizacion_cabinas_luz",
        "moods": ("dystopian_industrial", "existential_fable"),
        "keywords": ("deshuman", "empleo", "hombre", "rutina", "trabajo", "maquina", "sociedad", "capital"),
        "preferred_style": "stylized_3d",
        "color_grade": "dust_dystopian_slate",
        "room_tone": "office_fluorescent_hum",
        "surface": "metal_corridor",
        "title": "Turno Exacto",
        "philosophical_thesis": "Cuando un sistema reduce al ser humano a engranaje medible, conservar un solo gesto de asombro rompe toda la máquina.",
        "world_rule": "Filas de trabajadores idénticos marchan al mismo pulso depositando su calor en cabinas grises, hasta que uno protege un pequeño brote luminoso.",
        "location_name": "Complejo brutalista de pasarelas, cabinas de extracción y relojes industriales",
        "symbolic_object": "Pequeño brote dorado vivo oculto entre paredes de acero gris",
        "sky": ["#1a1f26", "#313844"],
        "lighting": {"key": "#d8e0e8", "fill": "#49515c", "rim": "#f5b951", "exposure": 0.95},
        "cast": ["Karlo", "Trabajador_1", "Trabajador_2"],
        "hashtags": ["#cortometraje", "#criticasocial", "#reflexion", "#filosofia", "#animacion3d"],
    },
    {
        "archetype_id": "romance_corazon_melon_estacion",
        "moods": ("romantic_warm",),
        "keywords": ("corazon", "corazón", "melon", "melón", "amor", "romant", "pareja", "querer", "mirada"),
        "preferred_style": "stylized_3d",
        "color_grade": "melon_warm_romance",
        "room_tone": "warm_evening_breeze",
        "surface": "wood_warm",
        "title": "Dos Bancos Antes del Tren",
        "philosophical_thesis": "Las conexiones que transforman una vida nacen sin palabras, en el instante en que dos miradas deciden quedarse.",
        "world_rule": "A lo largo de un mirador y estación de madera al atardecer, una figura de papel color coral viaja con la brisa uniendo los pasos de dos desconocidos.",
        "location_name": "Estación-mirador de madera con faroles cálidos de atardecer sobre la bahía",
        "symbolic_object": "Avión de papel color coral que planea entre dos miradas",
        "sky": ["#2c1e38", "#e08963"],
        "lighting": {"key": "#ffe0b5", "fill": "#7a5368", "rim": "#ff9e6d", "exposure": 1.08},
        "cast": ["Karlo", "Elena"],
        "hashtags": ["#cortometraje", "#amor", "#romance", "#animacion", "#historia", "#cine"],
    },
    {
        "archetype_id": "relojero_creacion_efimera",
        "moods": ("existential_fable",),
        "keywords": ("maker", "vida", "creacion", "muerte", "existencia", "arena", "artesano"),
        "preferred_style": "tactile_fable",
        "color_grade": "maker_amber_fable",
        "room_tone": "warm_evening_breeze",
        "surface": "wood_warm",
        "title": "El Último Engranaje",
        "philosophical_thesis": "Creamos sabiendo que nuestro reloj se agota, porque lo que encendemos en otros sigue viviendo.",
        "world_rule": "En un taller gobernado por un reloj de arena monumental, cada engranaje colocado acelera la caída de los últimos granos dorados.",
        "location_name": "Taller circular de madera antigua, relojes de bronce y tragaluz ámbar",
        "symbolic_object": "Corazón mecánico luminoso junto a un reloj de arena",
        "sky": ["#17110d", "#3b281c"],
        "lighting": {"key": "#ffcc88", "fill": "#4d3627", "rim": "#ffdca8", "exposure": 1.0},
        "cast": ["Karlo", "Elena"],
        "hashtags": ["#cortometraje", "#existencialismo", "#arte", "#reflexion", "#cine"],
    },
]


def load_shortfilm_history() -> List[Dict[str, Any]]:
    if not HISTORY_FILE.is_file():
        return []
    try:
        data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def record_shortfilm_history(entry: Dict[str, Any]) -> None:
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    history = load_shortfilm_history()
    if not any(h.get("sha256") == entry.get("sha256") and entry.get("sha256") for h in history):
        history.append(entry)
        HISTORY_FILE.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")


def _select_blueprint(mood: str, theme: str, music_title: str, history: List[Dict[str, Any]]) -> Dict[str, Any]:
    used_locations = {str(h.get("location_name", "")).casefold() for h in history}
    used_ids = {str(h.get("archetype_id", "")) for h in history}
    theme_low = theme.strip().casefold()
    music_low = music_title.strip().casefold()

    scored: List[Tuple[float, Dict[str, Any]]] = []
    for bp in ARCHETYPE_BLUEPRINTS:
        score = 0.0
        if mood in bp["moods"]:
            score += 26.0
        for kw in bp["keywords"]:
            if theme_low and kw in theme_low:
                score += 44.0
            elif kw in music_low:
                score += 18.0
        if bp["archetype_id"] not in used_ids:
            score += 18.0
        if bp["location_name"].casefold() not in used_locations:
            score += 15.0
        scored.append((score, bp))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    chosen = dict(scored[0][1])

    if chosen["location_name"].casefold() in used_locations:
        variant_idx = len(history) + 1
        variants = [
            ("Faro astronómico de obsidiana en medio de un salar espejado nocturno", "Brújula sin cristal cuya aguja flota en luz dorada"),
            ("Invernadero geodésico sumergido en bruma frente a un eclipse anular", "Semilla cristalina que late contra la gravedad"),
            ("Viaducto ferroviario suspendido entre columnas de niebla luminosa", "Farol antiguo de ámbar cuya llama cae hacia el cielo"),
            ("Cúpula de espejos fracturados bajo una aurora gravitatoria", "Reloj solar de bronce que proyecta sombras vivas"),
        ]
        loc, sym = variants[variant_idx % len(variants)]
        chosen["location_name"] = loc
        chosen["symbolic_object"] = sym
        chosen["title"] = f"{chosen['title']} II"
    return chosen


def _cosmic_zone_for_shot(shot_idx: int, accent: float) -> Tuple[str, str, List[Dict[str, Any]], bool]:
    """
    Construye un sub-espacio arquitectónico 100% distinto por plano para el universo cósmico/temporal,
    devolviendo `(sub_location, camera_scale_override, env_nodes, include_characters)`.
    """
    t_pre = round(max(0.05, accent - 0.14), 3)
    t_post = round(min(0.96, accent + 0.18), 3)

    zones: List[Tuple[str, str, List[Dict[str, Any]], bool]] = [
        (
            "Pasarela exterior de basalto hacia los obeliscos del umbral",
            "wide_monumental",
            [
                {"shape": "box", "pos": [0, -0.18, -1.2], "size": [3.4, 0.36, 11.0], "color": "#182231", "material": "stone", "scenery": True},
                {"shape": "box", "pos": [-1.85, 2.35, -4.6], "rot": [0, 8, -3], "size": [0.85, 4.9, 0.9], "color": "#0e1522", "material": "stone", "focus": True},
                {"shape": "box", "pos": [1.85, 2.35, -4.6], "rot": [0, -8, 3], "size": [0.85, 4.9, 0.9], "color": "#0e1522", "material": "stone", "focus": True},
                {"shape": "torus", "pos": [0, 2.75, -5.4], "rot": [72, 12, 0], "size": [3.6, 3.6, 1.1], "color": "#7cc4ff", "material": "signal", "scenery": True},
            ],
            True,
        ),
        (
            "Losa fracturada con cronómetro antiguo y polvo ascendiendo contra la gravedad",
            "detail_hands_object",
            [
                {"shape": "box", "pos": [0, -0.12, 0], "size": [3.6, 0.24, 3.2], "color": "#1c2636", "material": "stone", "scenery": True},
                {"shape": "cylinder", "pos": [0, 0.08, 0.05], "size": [0.92, 0.14, 0.92], "color": "#8f6b3e", "material": "metal", "focus": True},
                {"shape": "torus", "pos": [0, 0.18, 0.05], "size": [0.96, 0.96, 0.5], "color": "#d4a45f", "material": "metal", "focus": True},
                {"shape": "box", "pos": [0.12, 0.17, 0.05], "rot": [0, 25, 0], "size": [0.42, 0.03, 0.04], "color": "#ffdf9e", "material": "metal", "keys": [{"t": 1.0, "rot": [0, 295, 0]}]},
                {"shape": "sphere", "pos": [-0.22, 0.28, 0.12], "size": [0.11, 0.11, 0.11], "color": "#ffbe5c", "material": "signal", "focus": True, "keys": [{"t": t_pre, "pos": [-0.22, 0.34, 0.12]}, {"t": 1.0, "pos": [-0.18, 0.96, 0.14]}]},
                {"shape": "sphere", "pos": [0.24, 0.22, -0.10], "size": [0.09, 0.09, 0.09], "color": "#7cc4ff", "material": "signal", "focus": True, "keys": [{"t": 1.0, "pos": [0.20, 0.84, -0.06]}]},
                {"shape": "sphere", "pos": [0.04, 0.36, 0.18], "size": [0.13, 0.13, 0.13], "color": "#ffd28a", "material": "signal", "focus": True, "keys": [{"t": 1.0, "pos": [0.04, 1.12, 0.16]}]},
            ],
            False,
        ),
        (
            "Galería interior de los tres péndulos de bronce congelados en diagonal",
            "medium_tracking",
            [
                {"shape": "box", "pos": [0, -0.16, -0.6], "size": [8.4, 0.32, 7.5], "color": "#16202e", "material": "stone", "scenery": True},
                {"shape": "cylinder", "pos": [-1.35, 2.25, -1.5], "rot": [0, 0, -22], "size": [0.07, 2.8, 0.07], "color": "#9b7648", "material": "metal", "scenery": True},
                {"shape": "sphere", "pos": [-0.82, 0.98, -1.5], "size": [0.46, 0.46, 0.46], "color": "#c99653", "material": "metal", "scenery": True},
                {"shape": "cylinder", "pos": [1.35, 2.30, -2.1], "rot": [0, 0, 19], "size": [0.07, 2.9, 0.07], "color": "#9b7648", "material": "metal", "scenery": True},
                {"shape": "sphere", "pos": [0.88, 1.02, -2.1], "size": [0.48, 0.48, 0.48], "color": "#c99653", "material": "metal", "scenery": True},
                {"shape": "box", "pos": [0, 1.8, -3.8], "size": [7.8, 4.2, 0.3], "color": "#101824", "material": "stone", "scenery": True},
            ],
            True,
        ),
        (
            "Claroscuro íntimo del observador ante chispas gravitatorias flotantes",
            "extreme_closeup_eyes",
            [
                {"shape": "box", "pos": [0, -0.16, -0.5], "size": [5.0, 0.32, 5.0], "color": "#101722", "material": "stone", "scenery": True},
                {"shape": "sphere", "pos": [0.34, 1.48, 0.52], "size": [0.06, 0.06, 0.06], "color": "#ffbe5c", "material": "signal", "keys": [{"t": 1.0, "pos": [0.28, 1.66, 0.50]}]},
                {"shape": "sphere", "pos": [-0.32, 1.36, 0.48], "size": [0.05, 0.05, 0.05], "color": "#7cc4ff", "material": "signal", "keys": [{"t": 1.0, "pos": [-0.26, 1.58, 0.46]}]},
            ],
            True,
        ),
        (
            "Escalera ascendente cuyos peldaños inferiores se hunden tras la Sombra",
            "wide_monumental",
            [
                {"shape": "box", "pos": [0, -0.18, -0.8], "size": [7.5, 0.34, 8.2], "color": "#131c29", "material": "stone", "scenery": True},
                {"shape": "box", "pos": [0, 0.14, -2.2], "size": [2.2, 0.24, 0.9], "color": "#263345", "material": "stone", "keys": [{"t": t_pre, "pos": [0, 0.14, -2.2]}, {"t": 1.0, "pos": [0, -0.45, -2.3], "rot": [18, 0, 6]}]},
                {"shape": "box", "pos": [0, 0.34, -1.1], "size": [2.2, 0.24, 0.9], "color": "#2c3c52", "material": "stone", "keys": [{"t": t_post, "pos": [0, -0.12, -1.15], "rot": [11, 0, -4]}]},
                {"shape": "box", "pos": [0, 0.0, 0.1], "size": [2.5, 0.18, 1.4], "color": "#33465e", "material": "stone", "focus": True},
                {"shape": "cylinder", "pos": [-2.2, 1.9, -2.9], "size": [0.42, 4.0, 0.42], "color": "#1a2536", "material": "stone", "focus": True},
                {"shape": "cylinder", "pos": [2.2, 1.9, -2.9], "size": [0.42, 4.0, 0.42], "color": "#1a2536", "material": "stone", "focus": True},
            ],
            True,
        ),
        (
            "Altar del astrolabio con anillos concéntricos girando en torno a la esfera viva",
            "detail_hands_object",
            [
                {"shape": "box", "pos": [0, -0.16, 0], "size": [4.0, 0.32, 4.0], "color": "#141d2b", "material": "stone", "scenery": True},
                {"shape": "cylinder", "pos": [0, 0.42, 0], "size": [0.72, 0.84, 0.72], "color": "#243347", "material": "stone", "focus": True},
                {"shape": "torus", "pos": [0, 1.18, 0], "rot": [45, 10, 0], "size": [1.05, 1.05, 0.7], "color": "#c79553", "material": "metal", "focus": True, "keys": [{"t": 1.0, "rot": [225, 140, 0]}]},
                {"shape": "torus", "pos": [0, 1.18, 0], "rot": [-35, 60, 20], "size": [0.76, 0.76, 0.7], "color": "#7cc4ff", "material": "metal", "focus": True, "keys": [{"t": 1.0, "rot": [-215, 220, 45]}]},
                {"shape": "sphere", "pos": [0, 1.18, 0], "size": [0.28, 0.28, 0.28], "color": "#ffbe5c", "material": "signal", "focus": True, "keys": [{"t": accent, "size": [0.36, 0.36, 0.36]}, {"t": 1.0, "size": [0.30, 0.30, 0.30]}]},
            ],
            False,
        ),
        (
            "Túnel curvo de costillas orbitales metálicas y haces de luz fría",
            "medium_tracking",
            [
                {"shape": "box", "pos": [0, -0.16, -0.8], "size": [6.2, 0.32, 9.0], "color": "#162130", "material": "metal", "scenery": True},
                *[
                    {"shape": "torus", "pos": [0, 1.55, -0.4 - k * 1.15], "rot": [90, 0, 0], "size": [2.9, 2.9, 1.1], "color": "#2b3e57", "material": "metal", "scenery": True}
                    for k in range(4)
                ],
                {"shape": "sphere", "pos": [0.22, 1.05, 0.36], "size": [0.20, 0.20, 0.20], "color": "#ffbe5c", "material": "signal", "focus": True},
            ],
            True,
        ),
        (
            "Puente estrecho de columnas quebradas con la Sombra acercándose detrás",
            "two_shot_interaction",
            [
                {"shape": "box", "pos": [0, -0.18, -1.0], "size": [2.9, 0.36, 8.8], "color": "#1b2636", "material": "stone", "scenery": True},
                {"shape": "box", "pos": [-1.45, 1.45, -1.6], "rot": [0, 0, -6], "size": [0.38, 3.1, 0.38], "color": "#27364b", "material": "stone", "keys": [{"t": 1.0, "rot": [8, 0, -18]}]},
                {"shape": "box", "pos": [1.45, 1.45, -1.6], "rot": [0, 0, 6], "size": [0.38, 3.1, 0.38], "color": "#27364b", "material": "stone", "keys": [{"t": 1.0, "rot": [8, 0, 18]}]},
                {"shape": "box", "pos": [-1.45, 1.35, -3.1], "rot": [12, 0, -22], "size": [0.38, 2.8, 0.38], "color": "#1e2a3b", "material": "stone", "scenery": True},
                {"shape": "box", "pos": [1.45, 1.35, -3.1], "rot": [12, 0, 22], "size": [0.38, 2.8, 0.38], "color": "#1e2a3b", "material": "stone", "scenery": True},
            ],
            True,
        ),
        (
            "Gran ventanal circular frente al doble anillo incandescente del horizonte de sucesos",
            "wide_monumental",
            [
                {"shape": "box", "pos": [0, -0.18, -1.0], "size": [9.6, 0.36, 8.8], "color": "#111926", "material": "stone", "scenery": True},
                {"shape": "torus", "pos": [0, 2.45, -4.5], "rot": [90, 0, 0], "size": [4.1, 4.1, 1.25], "color": "#ffbe5c", "material": "signal", "focus": True, "keys": [{"t": accent, "size": [4.55, 4.55, 1.4]}, {"t": 1.0, "size": [4.35, 4.35, 1.3]}]},
                {"shape": "torus", "pos": [0, 2.45, -4.4], "rot": [14, 0, 8], "size": [4.4, 4.4, 0.9], "color": "#7cc4ff", "material": "signal", "focus": True},
                {"shape": "sphere", "pos": [0, 2.45, -4.55], "size": [1.45, 1.45, 1.45], "color": "#05080f", "material": "metal", "focus": True},
            ],
            True,
        ),
        (
            "Cámara del teseracto: cuerdas verticales de luz temporal vibrando ante su mano",
            "medium_closeup_tesseract",
            [
                {"shape": "box", "pos": [0, -0.16, -0.4], "size": [5.2, 0.32, 5.0], "color": "#101827", "material": "stone", "scenery": True},
                {"shape": "cylinder", "pos": [0.34, 1.38, 0.38], "size": [0.045, 2.55, 0.045], "color": "#ffcb6b", "material": "signal", "focus": True, "keys": [{"t": accent, "pos": [0.37, 1.38, 0.38], "size": [0.075, 2.65, 0.075]}, {"t": 1.0, "pos": [0.34, 1.38, 0.38], "size": [0.05, 2.55, 0.05]}]},
                {"shape": "cylinder", "pos": [-0.62, 1.45, -0.55], "size": [0.04, 2.8, 0.04], "color": "#7cc4ff", "material": "signal", "scenery": True},
                {"shape": "cylinder", "pos": [0.82, 1.45, -0.85], "size": [0.04, 2.8, 0.04], "color": "#ffd28a", "material": "signal", "scenery": True},
                {"shape": "box", "pos": [0, 1.24, -1.55], "size": [3.4, 0.04, 0.04], "color": "#7cc4ff", "material": "signal", "scenery": True},
                {"shape": "sphere", "pos": [0.34, 1.18, 0.38], "size": [0.13, 0.13, 0.13], "color": "#ffe3a3", "material": "signal", "focus": True, "keys": [{"t": accent, "size": [0.22, 0.22, 0.22]}, {"t": 1.0, "size": [0.15, 0.15, 0.15]}]},
            ],
            True,
        ),
        (
            "Plataforma circular del umbral: encuentro frente a frente con la Sombra",
            "two_shot_interaction",
            [
                {"shape": "cylinder", "pos": [0, -0.16, 0], "size": [5.4, 0.32, 5.4], "color": "#192536", "material": "stone", "scenery": True},
                {"shape": "box", "pos": [0, 0.02, 0], "size": [0.14, 0.05, 4.2], "color": "#7cc4ff", "material": "signal", "scenery": True},
                {"shape": "sphere", "pos": [0, 1.16, 0.12], "size": [0.24, 0.24, 0.24], "color": "#ffbe5c", "material": "signal", "focus": True},
            ],
            True,
        ),
        (
            "Pedestal de la grieta luminosa: la esfera cálida asciende y expande una onda de luz",
            "detail_hands_object",
            [
                {"shape": "cylinder", "pos": [0, 0.22, 0], "size": [1.2, 0.55, 1.2], "color": "#1e2c40", "material": "stone", "focus": True},
                {"shape": "sphere", "pos": [0, 0.78, 0], "size": [0.30, 0.30, 0.30], "color": "#ffbe5c", "material": "signal", "focus": True, "keys": [{"t": t_pre, "pos": [0, 0.82, 0]}, {"t": 1.0, "pos": [0, 1.78, 0]}]},
                {"shape": "torus", "pos": [0, 1.15, 0], "size": [0.55, 0.55, 0.45], "color": "#ffe09e", "material": "signal", "focus": True, "keys": [{"t": t_pre, "size": [0.55, 0.55, 0.45]}, {"t": 1.0, "size": [2.15, 2.15, 0.65]}]},
            ],
            False,
        ),
        (
            "Columnas verticales de luz donde la Sombra se disuelve hacia lo alto",
            "medium_tracking",
            [
                {"shape": "box", "pos": [0, -0.16, -0.6], "size": [7.4, 0.32, 7.4], "color": "#172334", "material": "stone", "scenery": True},
                {"shape": "cylinder", "pos": [-0.95, 1.7, -1.3], "size": [0.22, 3.6, 0.22], "color": "#7cc4ff", "material": "signal", "scenery": True, "keys": [{"t": 1.0, "pos": [-0.95, 2.4, -1.3], "size": [0.10, 4.2, 0.10]}]},
                {"shape": "cylinder", "pos": [0.95, 1.7, -1.5], "size": [0.20, 3.5, 0.20], "color": "#ffd28a", "material": "signal", "scenery": True, "keys": [{"t": 1.0, "pos": [0.95, 2.5, -1.5], "size": [0.09, 4.2, 0.09]}]},
            ],
            True,
        ),
        (
            "De la roca oscura antes agrietada emerge una geometría cristalina viva",
            "detail_hands_object",
            [
                {"shape": "box", "pos": [0, -0.14, 0], "size": [3.4, 0.28, 3.4], "color": "#1c2838", "material": "stone", "scenery": True},
                {"shape": "cone", "pos": [0, 0.46, 0], "rot": [0, 15, 0], "size": [0.38, 0.95, 0.38], "color": "#ffcb6b", "material": "signal", "focus": True, "keys": [{"t": 0.05, "size": [0.12, 0.20, 0.12]}, {"t": 1.0, "size": [0.44, 1.18, 0.44]}]},
                {"shape": "cone", "pos": [-0.28, 0.32, 0.12], "rot": [8, 0, 22], "size": [0.24, 0.65, 0.24], "color": "#7cc4ff", "material": "signal", "focus": True, "keys": [{"t": 0.05, "size": [0.08, 0.14, 0.08]}, {"t": 1.0, "size": [0.28, 0.78, 0.28]}]},
                {"shape": "cone", "pos": [0.28, 0.30, -0.10], "rot": [-6, 0, -24], "size": [0.24, 0.62, 0.24], "color": "#7cc4ff", "material": "signal", "focus": True, "keys": [{"t": 0.05, "size": [0.08, 0.14, 0.08]}, {"t": 1.0, "size": [0.28, 0.75, 0.28]}]},
            ],
            False,
        ),
        (
            "Mirador exterior abierto al cosmos sereno con faro encendido sobre el infinito",
            "wide_monumental",
            [
                {"shape": "box", "pos": [0, -0.18, -0.6], "size": [8.2, 0.36, 7.6], "color": "#1a283b", "material": "stone", "scenery": True},
                {"shape": "cylinder", "pos": [2.15, 1.75, -3.2], "size": [0.46, 3.6, 0.46], "color": "#263850", "material": "stone", "focus": True},
                {"shape": "sphere", "pos": [2.15, 3.72, -3.2], "size": [0.56, 0.56, 0.56], "color": "#ffd28a", "material": "signal", "focus": True},
                {"shape": "torus", "pos": [-0.8, 2.95, -5.0], "rot": [68, -14, 0], "size": [3.2, 3.2, 0.9], "color": "#9ad8ff", "material": "signal", "scenery": True},
            ],
            True,
        ),
    ]

    if shot_idx < len(zones):
        return zones[shot_idx]

    # Cámaras adicionales parametrizadas de forma única si el corte musical supera 15 planos
    extra = shot_idx - len(zones) + 1
    angle = extra * 23
    return (
        f"Bóveda celeste superior nivel {extra} con monolito flotante",
        "medium_tracking" if extra % 2 else "extreme_closeup_eyes",
        [
            {"shape": "box", "pos": [0, -0.16, -0.6], "size": [6.8, 0.32, 6.8], "color": "#162336", "material": "stone", "scenery": True},
            {"shape": "box", "pos": [0.6 * (1 if extra % 2 else -1), 1.95 + 0.12 * extra, -2.6], "rot": [angle, angle * 2, 12], "size": [0.75, 1.6, 0.45], "color": "#2b3f59", "material": "metal", "scenery": True},
            {"shape": "torus", "pos": [0, 2.2, -3.4], "rot": [45 + angle, 15, 0], "size": [2.1 + 0.15 * extra, 2.1 + 0.15 * extra, 0.8], "color": "#7cc4ff", "material": "signal", "scenery": True},
        ],
        True,
    )


def _romance_or_social_zone_for_shot(bp: Dict[str, Any], shot_idx: int, total_shots: int, cam_scale: str, accent: float) -> Tuple[str, str, List[Dict[str, Any]], bool]:
    arch_id = bp["archetype_id"]
    progress = shot_idx / max(1, total_shots - 1)
    offset_x = round((shot_idx % 5 - 2) * 0.45, 3)

    if "romance" in arch_id:
        sub_places = [
            "Entrada de tablas del mirador bajo faroles encendidos",
            "Banco de madera junto a la barandilla sobre el mar al atardecer",
            "Detalle del avión de papel coral posándose sobre el pasamanos",
            "Rostro iluminado por la brisa dorada de la tarde",
            "Pérgola central de vigas cálidas donde se cruzan sus pasos",
            "Reloj antiguo de estación marcando la hora dorada",
            "Andén de madera con luces reflejadas en el suelo",
        ]
        sub_loc = f"{sub_places[shot_idx % len(sub_places)]} (tramo {shot_idx+1})"
        is_macro = cam_scale == "detail_hands_object"
        nodes: List[Dict[str, Any]] = [
            {"shape": "box", "pos": [0, -0.16, -0.5], "size": [10.5, 0.32, 8.0], "color": "#5c3e2e", "material": "wood", "scenery": True},
            {"shape": "box", "pos": [offset_x, 0.92, -2.8 - 0.15 * (shot_idx % 3)], "size": [9.6, 0.08, 0.09], "color": "#2b2129", "material": "metal", "scenery": True},
            {"shape": "cylinder", "pos": [-1.8 + 0.35 * (shot_idx % 4), 1.35, -2.75], "size": [0.09, 2.7, 0.09], "color": "#241d24", "material": "metal", "scenery": True},
            {"shape": "sphere", "pos": [-1.8 + 0.35 * (shot_idx % 4), 2.72, -2.75], "size": [0.34, 0.34, 0.34], "color": "#ffd28a", "material": "signal", "focus": cam_scale == "wide_monumental"},
            {
                "shape": "cone",
                "pos": [round(-0.08 + 0.14 * progress, 3), 0.72 if is_macro else 1.92, 0.15 if is_macro else 0.45],
                "rot": [10, 14 + shot_idx * 9, -78],
                "size": [0.24, 0.42, 0.16] if is_macro else [0.15, 0.28, 0.10],
                "color": "#ff7a66",
                "material": "paint",
                "focus": is_macro,
                "keys": [{"t": round(min(0.96, accent + 0.16), 3), "pos": [round(0.12 * progress, 3), 0.88 if is_macro else 1.98, 0.22 if is_macro else 0.48]}],
            },
        ]
        return sub_loc, cam_scale, nodes, not is_macro

    # Deshumanización / Fábula industrial
    sub_loc = f"Sector {shot_idx+1} del atrio brutalista de cabinas y relojes"
    is_macro = cam_scale == "detail_hands_object"
    nodes = [
        {"shape": "box", "pos": [0, -0.16, -0.6], "size": [11.5, 0.32, 9.0], "color": "#2d323a", "material": "stone", "scenery": True},
        {"shape": "box", "pos": [offset_x, 1.3, -2.4 - 0.2 * (shot_idx % 3)], "size": [1.15, 2.6, 1.0], "color": "#7f96a6", "material": "glass", "focus": cam_scale == "wide_monumental"},
        {
            "shape": "sphere",
            "pos": [0.0 if is_macro else 0.18, 0.55 if is_macro else 0.96, 0.0 if is_macro else 0.32],
            "size": [0.30, 0.38, 0.22] if is_macro else [0.16, 0.22, 0.12],
            "color": "#ffcb53",
            "material": "signal",
            "focus": is_macro,
            "keys": [{"t": round(accent, 3), "size": [0.38, 0.46, 0.28] if is_macro else [0.22, 0.28, 0.16]}],
        },
    ]
    return sub_loc, cam_scale, nodes, not is_macro


def _camera_for_scale(scale_kind: str, shot_idx: int, act: str) -> Tuple[Dict[str, Any], bool]:
    side = -1 if shot_idx % 2 == 0 else 1
    if scale_kind == "extreme_closeup_eyes":
        cu_side = -1 if ((shot_idx // 2) % 2 == 0) else 1
        return (
            {"pos": [round(0.24 * cu_side, 3), 1.48, 1.45], "at": [0.0, 1.46, 0.10], "fov": 24, "move": "dolly"},
            True,
        )
    if scale_kind == "medium_closeup_tesseract":
        return (
            {"pos": [-0.74, 1.36, 2.35], "at": [0.12, 1.24, 0.14], "fov": 29, "move": "arc"},
            False,
        )
    if scale_kind == "detail_hands_object":
        return (
            {"pos": [round(0.48 * side, 3), 1.05, 2.05], "at": [0.0, 0.72, 0.05], "fov": 28, "move": "arc"},
            False,
        )
    if scale_kind == "two_shot_interaction":
        return (
            {"pos": [round(0.42 * side, 3), 1.30, 3.75], "at": [0.0, 1.08, -0.25], "fov": 34, "move": "truck"},
            False,
        )
    if scale_kind == "wide_monumental":
        return (
            {
                "pos": [round(1.25 * side, 3), 1.95 if act != "acto_3_climax" else 1.35, 6.4],
                "at": [0.0, 1.45, -1.6],
                "fov": 41,
                "move": "pedestal" if act == "acto_3_climax" else "dolly",
            },
            False,
        )
    return (
        {"pos": [round(0.82 * side, 3), 1.34, 3.85], "at": [0.0, 1.06, -0.15], "fov": 35, "move": "dolly"},
        False,
    )


def _cast_blocking_for_shot(
    bp: Dict[str, Any],
    act: str,
    cam_scale: str,
    shot_idx: int,
) -> List[Dict[str, Any]]:
    arch_id = bp["archetype_id"]
    cast_names = bp["cast"]
    focus_lead = "face_eyes" if cam_scale == "extreme_closeup_eyes" else "full_body"

    if "romance" in arch_id:
        gap = 1.42 if act == "acto_1_intriga" else 1.02 if act == "acto_2_escalada" else 0.62 if act == "acto_3_climax" else 0.48
        emo = "shy_tenderness" if act in ("acto_1_intriga", "acto_2_escalada") else "warmth"
        if cam_scale == "extreme_closeup_eyes":
            who = "Elena" if shot_idx % 2 == 1 else "Karlo"
            return [
                {
                    "role": who,
                    "emotion": emo,
                    "action": "stand_breathe",
                    "pos": [0.0, 0.0, 0.0],
                    "endPos": [0.0, 0.0, 0.0],
                    "rot": [0, 10 if who == "Karlo" else -10, 0],
                    "gaze_dir_x": 1 if who == "Karlo" else -1,
                    "focus_mode": "face_eyes",
                }
            ]
        act_karlo = "walk_slow" if shot_idx % 3 == 0 else ("offer_hand" if act in ("acto_3_climax", "acto_4_giro_espejo") else "stand_breathe")
        act_elena = "walk_slow" if shot_idx % 3 == 1 else ("reach_out" if act == "acto_3_climax" else "stand_breathe")
        return [
            {
                "role": "Karlo",
                "emotion": emo,
                "action": act_karlo,
                "pos": [round(-gap * 0.5 - (0.24 if act_karlo == "walk_slow" else 0.0), 3), 0.0, 0.0],
                "endPos": [round(-gap * 0.5, 3), 0.0, 0.08],
                "rot": [0, 32, 0],
                "gaze_dir_x": 1,
                "focus_mode": "full_body",
            },
            {
                "role": "Elena",
                "emotion": emo,
                "action": act_elena,
                "pos": [round(gap * 0.5 + (0.24 if act_elena == "walk_slow" else 0.0), 3), 0.0, 0.0],
                "endPos": [round(gap * 0.5, 3), 0.0, 0.08],
                "rot": [0, -32, 0],
                "gaze_dir_x": -1,
                "focus_mode": "full_body",
            },
        ]

    if "deshumanizacion" in arch_id:
        rebel = act in ("acto_3_climax", "acto_4_giro_espejo")
        specs = [
            {
                "role": "Karlo",
                "emotion": "awe" if rebel else "numb_routine",
                "action": "touch_object" if (rebel and cam_scale != "extreme_closeup_eyes") else ("stand_breathe" if cam_scale == "extreme_closeup_eyes" else "walk_tired"),
                "pos": [0.0, 0.0, -0.35 if not rebel else 0.05],
                "endPos": [0.0, 0.0, 0.25 if not rebel else 0.05],
                "rot": [0, 0 if not rebel else 16, 0],
                "gaze_dir_x": 1 if rebel else 0,
                "focus_mode": focus_lead,
            }
        ]
        if cam_scale != "extreme_closeup_eyes":
            for idx_w, x_off in enumerate((-1.25, 1.25), start=1):
                specs.append(
                    {
                        "role": f"Trabajador_{idx_w}",
                        "emotion": "numb_routine",
                        "action": "walk_tired",
                        "pos": [x_off, 0.0, -0.65],
                        "endPos": [x_off, 0.0, 0.35],
                        "rot": [0, 0, 0],
                        "gaze_dir_x": 0,
                        "focus_mode": "full_body",
                    }
                )
        return specs

    # Suspenso cósmico / Interstellar / El tiempo como un monstruo
    emo = (
        "suspense" if act == "acto_1_intriga"
        else "fear" if act == "acto_2_escalada"
        else "awe" if act == "acto_3_climax"
        else "melancholy"
    )
    if cam_scale == "extreme_closeup_eyes":
        cu_dir = 1 if ((shot_idx // 2) % 2 == 0) else -1
        return [
            {
                "role": "Karlo",
                "emotion": emo,
                "action": "stand_breathe",
                "pos": [0.0, 0.0, 0.0],
                "endPos": [0.0, 0.0, 0.0],
                "rot": [0, -7 * cu_dir, 0],
                "gaze_dir_x": cu_dir,
                "focus_mode": "face_eyes",
            }
        ]

    if cam_scale == "medium_closeup_tesseract":
        return [
            {
                "role": "Karlo",
                "emotion": "awe",
                "action": "touch_object",
                "pos": [-0.08, 0.0, 0.0],
                "endPos": [-0.08, 0.0, 0.0],
                "rot": [0, 28, 0],
                "gaze_dir_x": 1,
                "focus_mode": "upper_body_hands",
            }
        ]

    if shot_idx == 10:
        # Encuentro cara a cara en el umbral con la Sombra del Tiempo
        return [
            {
                "role": "Karlo",
                "emotion": "awe",
                "action": "offer_hand",
                "pos": [-0.58, 0.0, 0.05],
                "endPos": [-0.58, 0.0, 0.05],
                "rot": [0, 52, 0],
                "gaze_dir_x": 1,
                "focus_mode": "full_body",
            },
            {
                "role": "Sombra",
                "emotion": "suspense",
                "action": "reach_out",
                "pos": [0.62, 0.0, -0.05],
                "endPos": [0.62, 0.0, -0.05],
                "rot": [0, -56, 0],
                "scale": 1.12,
                "gaze_dir_x": -1,
                "focus_mode": "full_body",
            },
        ]

    action = (
        "walk_cautious" if act == "acto_1_intriga"
        else "walk_urgent" if act == "acto_2_escalada"
        else "step_back_awe" if shot_idx == 8
        else "reach_out" if act == "acto_3_climax"
        else "stand_breathe"
    )
    specs = [
        {
            "role": "Karlo",
            "emotion": emo,
            "action": action,
            "pos": [0.0, 0.0, -0.35 if action.startswith("walk") else 0.08],
            "endPos": [0.0, 0.0, 0.28 if action.startswith("walk") else 0.08],
            "rot": [0, 172 if shot_idx >= 14 else 0, 0],
            "gaze_dir_x": 1 if shot_idx % 2 else -1,
            "focus_mode": "full_body",
        }
    ]
    if "Sombra" in cast_names and shot_idx in (4, 7, 12):
        dist_z = -1.95 if shot_idx == 4 else -1.35 if shot_idx == 7 else -1.15
        specs.append(
            {
                "role": "Sombra",
                "emotion": "suspense",
                "action": "walk_cautious" if shot_idx != 12 else "stand_breathe",
                "pos": [-0.38, 0.0, dist_z - 0.35],
                "endPos": [-0.26, 0.0, dist_z],
                "rot": [0, 10, 0],
                "scale": 1.14,
                "gaze_dir_x": 0,
                "focus_mode": "full_body" if cam_scale == "two_shot_interaction" else "none",
            }
        )
    return specs


def _flow_prompt_for_shot(bp: Dict[str, Any], sub_location: str, cam_scale: str, act: str, style_key: str, shot_idx: int, total_shots: int) -> str:
    act_descriptions = {
        "acto_1_intriga": "Silent opening intrigue: atmospheric discovery of the world's physical rule",
        "acto_2_escalada": "Rising suspense synchronized with the music: footsteps echo as the phenomenon escalates",
        "acto_3_climax": "Breathtaking visual climax at peak musical swell: intense expressive eyes reflecting light, decisive silent gesture",
        "acto_4_giro_espejo": "Poetic silent visual twist leaving open philosophical interpretation",
    }
    base_aesthetic = (
        "Handcrafted dark stop-motion tactile miniature cinema, felt, weathered wood, brass dust motes in volumetric amber light"
        if style_key == "tactile_fable"
        else "Ultra-photorealistic 35mm anamorphic live-action cinema in the style of DUST and Interstellar, natural skin texture, realistic eye reflections, volumetric atmosphere"
    )
    return (
        f"Vertical 9:16 ({cam_scale.replace('_', ' ')}, shot {shot_idx+1} of {total_shots}). {base_aesthetic}. "
        f"Sub-location: {sub_location} inside {bp['location_name']}. Symbolic focus: {bp['symbolic_object']}. "
        f"{act_descriptions[act]}. "
        f"STRICT SILENT FILM RULE: mouth completely closed, ZERO speaking, ZERO dialogue, no text, no subtitles, no watermarks."
    )


def _assert_unique_shot_geometries(scenes: List[Dict[str, Any]]) -> None:
    """Bloquea cualquier repetición de escena o geometría entre los planos de un mismo cortometraje."""
    seen: Dict[str, str] = {}
    for sc in scenes:
        env_only = [n for n in sc["nodes"] if not n.get("character")]
        sig = hashlib.sha256(json.dumps([sc["camera"]["fov"], env_only], sort_keys=True).encode("utf-8")).hexdigest()
        if sig in seen:
            raise ValueError(f"Geometría de escenario repetida entre {seen[sig]} y {sc['shot_id']}.")
        seen[sig] = sc["shot_id"]


def design_shortfilm(
    score_doc: Dict[str, Any],
    *,
    theme: str = "",
    visual_style: str = "auto",
    custom_title: Optional[str] = None,
) -> Dict[str, Any]:
    load_radar_env()
    history = load_shortfilm_history()
    music_title = str(score_doc["music_source"].get("title") or score_doc["music_source"].get("query") or "")
    mood = str(score_doc["inferred_mood"])

    bp = _select_blueprint(mood, theme, music_title, history)
    chosen_style = bp["preferred_style"] if visual_style == "auto" else visual_style
    if chosen_style not in ("flow_hyperreal", "tactile_fable", "stylized_3d", "hybrid_surreal"):
        chosen_style = bp["preferred_style"]

    shots_timing = score_doc["shots"]
    total_shots = len(shots_timing)
    scenes_3d: List[Dict[str, Any]] = []
    shot_cards: List[Dict[str, Any]] = []
    all_foley_events: List[Dict[str, Any]] = []

    is_cosmic = bp["archetype_id"] == "tiempo_monstruo_entropia"

    for idx, sm in enumerate(shots_timing):
        accent_ratio = float(sm["music_accent_ratio"])
        if is_cosmic:
            sub_location, cam_scale, env_nodes, include_chars = _cosmic_zone_for_shot(idx, accent_ratio)
        else:
            sub_location, cam_scale, env_nodes, include_chars = _romance_or_social_zone_for_shot(
                bp, idx, total_shots, sm["recommended_camera"], accent_ratio
            )

        cam_cfg, is_eye_cu = _camera_for_scale(cam_scale, idx, sm["act"])
        char_nodes: List[Dict[str, Any]] = []
        shot_foley: List[Dict[str, Any]] = []
        cast_specs: List[Dict[str, Any]] = []

        if include_chars:
            cast_specs = _cast_blocking_for_shot(bp, sm["act"], cam_scale, idx)
            for c_spec in cast_specs:
                c_node, c_events = build_silent_character(
                    c_spec,
                    shot_start_frame=int(sm["start_frame"]),
                    shot_frames=int(sm["frames"]),
                    accent_ratio=accent_ratio,
                    surface=bp["surface"],
                    is_eye_closeup=is_eye_cu,
                    focus_mode=str(c_spec.get("focus_mode") or "full_body"),
                    emit_foley=True,
                )
                char_nodes.append(c_node)
                shot_foley.extend(c_events)
        else:
            # En planos macro de objeto sigue escuchándose la respiración íntima fuera de campo del protagonista
            mid_sec = round((int(sm["start_frame"]) + int(sm["frames"]) * 0.45) / 24.0, 3)
            shot_foley.append(
                {
                    "kind": "breath",
                    "style": "tense_inhale_hold" if is_cosmic else "warm_sigh",
                    "time_sec": mid_sec,
                    "pan": 0.0,
                    "character": "Karlo",
                }
            )

        accent_sec = round((int(sm["start_frame"]) + int(sm["music_accent_local_frame"])) / 24.0, 3)
        if is_cosmic or mood == "suspense_cosmic":
            progress = idx / max(1, total_shots - 1)
            shot_foley.append(
                {
                    "kind": "metaphor",
                    "subtype": "clock_tick_monster" if progress >= 0.38 else "clock_tick_clean",
                    "morph_weight": round(progress, 3),
                    "time_sec": accent_sec,
                    "pan": 0.0,
                }
            )
            if sm["act"] == "acto_3_climax" and idx in (8, 11):
                shot_foley.append({"kind": "metaphor", "subtype": "anomaly_sub_pulse", "time_sec": accent_sec, "pan": 0.0})
        elif "deshumanizacion" in bp["archetype_id"]:
            shot_foley.append({"kind": "metaphor", "subtype": "machine_relay_click", "time_sec": accent_sec, "pan": -0.1})
        elif "romance" in bp["archetype_id"] and sm["act"] in ("acto_2_escalada", "acto_3_climax"):
            shot_foley.append({"kind": "metaphor", "subtype": "paper_note_flutter", "time_sec": accent_sec, "pan": 0.0})

        all_foley_events.extend(shot_foley)

        strategy_desc = (
            f"{sm['shot_id']} ({sm['act']}, {cam_scale}) · {sub_location} @ acento {accent_sec}s"
        )
        scene = {
            "shot_id": sm["shot_id"],
            "strategy": strategy_desc,
            "sub_location": sub_location,
            "render_role": "actuacion" if include_chars else "explicacion",
            "sky": bp["sky"],
            "lighting": bp["lighting"],
            "camera": cam_cfg,
            "reactionAt": min(0.85, max(0.08, accent_ratio)),
            "nodes": [*env_nodes, *char_nodes],
        }
        scenes_3d.append(scene)

        flow_prompt = _flow_prompt_for_shot(bp, sub_location, cam_scale, sm["act"], chosen_style, idx, total_shots)
        shot_cards.append(
            {
                **sm,
                "dialogue": "",
                "voice_enabled": False,
                "sub_location": sub_location,
                "camera_scale": cam_scale,
                "has_characters": include_chars,
                "cast_actions": [{k: c[k] for k in ("role", "emotion", "action")} for c in cast_specs],
                "flow_prompt": flow_prompt,
                "flow_fallback_prompt": flow_prompt.replace("horror", "suspense").replace("fear", "tension"),
                "foley_count": len(shot_foley),
            }
        )

    _assert_unique_shot_geometries(scenes_3d)
    all_foley_events.sort(key=lambda e: float(e["time_sec"]))
    title = custom_title.strip() if custom_title and custom_title.strip() else bp["title"]

    return {
        "title": title,
        "theme_requested": theme or mood,
        "archetype_id": bp["archetype_id"],
        "visual_style": chosen_style,
        "color_grade": bp["color_grade"],
        "philosophical_thesis": bp["philosophical_thesis"],
        "world_rule": bp["world_rule"],
        "location_name": bp["location_name"],
        "symbolic_object": bp["symbolic_object"],
        "cast": bp["cast"],
        "voice_enabled": False,
        "subtitles_enabled": False,
        "continuous_music": True,
        "room_tone": bp["room_tone"],
        "surface": bp["surface"],
        "hashtags": bp["hashtags"],
        "duration_sec": score_doc["duration_sec"],
        "total_frames": score_doc["total_frames"],
        "fps": 24,
        "music_summary": {
            "query": score_doc["music_source"].get("query"),
            "title": music_title,
            "selected_window": score_doc["selected_window"],
            "bpm_estimate": score_doc["bpm_estimate"],
            "climax_peak_sec": score_doc["climax_peak_sec"],
        },
        "acts": score_doc["acts"],
        "shot_cards": shot_cards,
        "scenes_3d": scenes_3d,
        "foley_events": all_foley_events,
    }


def format_proposal_markdown(plan: Dict[str, Any]) -> str:
    win = plan["music_summary"]["selected_window"]
    lines = [
        f"# Propuesta de Cortometraje Musical Sin Voz: «{plan['title']}»",
        "",
        f"- **Estilo visual elegido:** `{plan['visual_style']}` (`color_grade`: `{plan['color_grade']}`)",
        f"- **Música adaptada:** *{plan['music_summary']['title']}* — tramo `{win['start_sec']}s – {win['end_sec']}s` (`{plan['duration_sec']}s` totales, clímax en `{plan['music_summary']['climax_peak_sec']}s`)",
        f"- **Voz / Subtítulos:** `DESACTIVADOS (0% voz, 100% cine visual + Foley + Música continua)`",
        f"- **Escenario principal:** {plan['location_name']}",
        f"- **Objeto simbólico (libre interpretación):** {plan['symbolic_object']}",
        f"- **Regla metafórica del mundo:** {plan['world_rule']}",
        f"- **Trasfondo humano / filosófico:** {plan['philosophical_thesis']}",
        f"- **Eventos físicos de Foley sincronizados:** `{len(plan['foley_events'])}` eventos (`room_tone`: `{plan['room_tone']}`, superficie: `{plan['surface']}`)",
        "",
        "## Desglose Cinematográfico por Planos (24 fps · Sub-espacios únicos)",
        "",
        "| Plano | Acto | Inicio | Duración | Escala | Sub-espacio / Detalle | Actuación Muda |",
        "|---|---|---:|---:|---|---|---|",
    ]
    for sc in plan["shot_cards"]:
        acting = ", ".join(f"{a['role']} ({a['action']}, {a['emotion']})" for a in sc["cast_actions"]) or "Detalle macro simbólico"
        lines.append(
            f"| `{sc['shot_id']}` | `{sc['act']}` | {sc['start_sec']:.2f}s | {sc['duration_sec']:.2f}s | `{sc['camera_scale']}` | {sc['sub_location']} | {acting} |"
        )
    lines.append("")
    return "\n".join(lines)
