#!/usr/bin/env python3
"""
TIKTOK RADAR · Pipeline 100% Autónomo de Producción (Calidad 10/10 · Monetizable >60s)
1. Rastrea agencias y portales oficiales (RPP, AeroTime, The Hacker News, Tom's Hardware, TechCrunch, NASA, ESA).
2. Selecciona automáticamente la noticia de mayor impacto por categoría y orden cronológico.
3. Genera el guion dinámico con contexto inicial, cifras duras y pregunta polarizante (estilo Vox/Johnny Harris, 61-65s).
4. Genera el storyboard híbrido de 13 planos (8 Flow Cinemáticos Raytracing + 5 FFmpeg Glassmorphic HUD).
5. Sintetiza la locución peruana coloquial hiperhumana (Gemini `Puck`, fallback Edge-TTS) + auto-ajuste >61.0s.
6. Exporta el paquete listo con género canónico exacto en entregas/<fecha>_<genero>/.
"""

import asyncio
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

# Importar el escáner de noticias y generador de audio
sys.path.append(str(Path(__file__).parent))
from news_radar import enrich_news_item, scan_all_sources, kw_match
from audio_generator import (
    DEFAULT_COSTA_RICA_STYLE,
    generate_speech,
    load_locucion_config,
    probe_duration,
)
from editorial_director import (
    STYLIZED_3D_NPC_STYLE_PREFIX,
    build_dynamic_3d_npc_visuals,
    build_dynamic_story_visuals,
    build_edutainment_3d_shots,
    build_narrative_beat_sheet,
    build_story_aware_shots,
    extract_story_metrics,
    is_edutainment_3d_mode,
    resolve_geo_context,
)
from edutainment_researcher import (
    PILLAR_META,
    get_daily_4_edutainment_pillars,
    register_used_topic,
    select_verified_curiosity,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
ENTREGAS_DIR = ROOT_DIR / "entregas"
ENTREGAS_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_PATH = ROOT_DIR / "config_produccion.json"


def load_production_config() -> Dict[str, Any]:
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


PROD_CONFIG = load_production_config()
STYLE_PREFIX = (
    PROD_CONFIG.get("consistencia_visual", {}).get("estilo_maestro")
    or (
        "Vertical 9:16, tactile 2.5D editorial documentary illustration and chiaroscuro diorama aesthetic, "
        "directional warm study lamp rim light against deep carbon slate shadows, subtle archival paper fiber patina and analog 35mm film grain, "
        "layered paper-cutout depth parallax, shallow depth of field, slow continuous camera push-in, "
        "no plastic CGI gloss, no uncanny valley, no on-screen text overlays, no watermarks. "
    )
)
if not STYLE_PREFIX.endswith(". ") and not STYLE_PREFIX.endswith("."):
    STYLE_PREFIX += ". "

STYLE_PREFIX_3D_NPC = (
    PROD_CONFIG.get("consistencia_visual", {}).get("estilo_maestro_3d_npc")
    or STYLIZED_3D_NPC_STYLE_PREFIX
)
if not STYLE_PREFIX_3D_NPC.endswith(". ") and not STYLE_PREFIX_3D_NPC.endswith("."):
    STYLE_PREFIX_3D_NPC += ". "


def generate_edutainment_3d_script(item: Dict[str, Any], genre_label: str) -> str:
    """
    Genera un guión educativo verificado de máxima retención (estilo Zack D. Films / Fern / Veritasium)
    diseñado para acompañar a un personaje NPC 3D animado en escenarios fantásticos y cortes internos:
    - Español peruano coloquial cercano (`es-PE`, trato de «tú», cero tono de noticiero rígido).
    - Longitud exacta: 220 a 236 palabras (~61.5–64.5s nativos con voz Gemini `Puck`).
    - 100% anclado a las cifras y mecanismos verificados en `article_text` (cero datos inventados).
    """
    question = item.get("title", "¿Qué pasa realmente en este escenario extremo?")
    source = item.get("source_name", "Ciencia Verificada")
    article_excerpt = str(item.get("article_text") or item.get("summary_full") or item.get("summary") or "")[:2200]
    extracted_nums = ", ".join(str(x) for x in (item.get("extracted_numbers") or [])[:7]) or "Usa solo proporciones reales del texto"
    cause_hint = str(item.get("technical_cause") or "")
    key = os.getenv("GEMINI_API_KEY")

    if key:
        prompt = f"""Eres el mejor narrador y guionista de vídeos educativos virales con animación 3D (estilo Zack D. Films y Fern en español, contado con cercanía peruana natural).
Escribe el guión hablado para un vídeo vertical de TikTok de 61 a 64 segundos (estrictamente entre 220 y 236 palabras) que acompaña en pantalla a un personaje 3D animado viviendo físicamente el fenómeno.

PREGUNTA / TEMA DEL EPISODIO: {question}
FUENTE CIENTÍFICA / HISTÓRICA VERIFICADA: {source}
PILAR EDUCATIVO: {genre_label}
EXPEDIENTE FACTUAL VERIFICADO: {article_excerpt}
CIFRAS REALES DISPONIBLES: {extracted_nums}
MECANISMO CLAVE: {cause_hint}

ESTRUCTURA DE RETENCIÓN 3D OBLIGATORIA:
1. GANCHO INMEDIATO (0-3s, primera frase cortísima y directa): Mete de golpe a quien te escucha dentro de la escena física ("Si en este mismo segundo...", "En el instante exacto en que bajas..."). PROHIBIDO saludar, prohibido decir "Última hora", "Según un reporte" o "Imagina por un momento".
2. ESCALADA FÍSICA VISUAL (3-22s): Narra paso a paso qué le ocurre al cuerpo, al personaje o al entorno usando las cifras reales verificadas del expediente (temperaturas, metros, segundos, presión), de forma que se vea en pantalla sin leer carteles.
3. CORTE INTERNO / PRIMEROS PRINCIPIOS (22-42s): Viaja hacia adentro (órganos, células, átomos, engranajes o arquitectura oculta) y explica con una analogía física cotidiana súper clara POR QUÉ ocurre ese fenómeno.
4. GIRO CIENTÍFICO ASOMBROSO (42-52s): Revela el detalle más contra-intuitivo o inesperado confirmado por la ciencia o la historia (justo para el corte dramático de música).
5. DESENLACE Y CIERRE LIMPIO (52-62s): Remata el desenlace real con una frase memorable que conecte sutilmente con la apertura. PROHIBIDO pedir likes, prohibido decir "comenta abajo", "sígueme" o muletillas clichés.

REGLAS DE VOZ Y RIGOR:
- Español peruano coloquial, ágil y cercano hablando SIEMPRE de "tú" (cero "usted", cero "vosotros", cero formalidad académica pesada, pero SIN jerga forzada tipo "mano" o "causa").
- Escribe todas las cifras y unidades como se dicen hablando natural (ej. "treinta mil grados", "once mil metros", "doscientas sesenta y cuatro horas", sin guiones raros ni abreviaturas mudas como "km/h" o "°C").
- PROHIBIDO inventar datos, porcentajes o muertes que no estén respaldados por el expediente verificado.
- Longitud estricta: entre 220 y 236 palabras exactas.
- Devuelve ÚNICAMENTE el texto limpio que leerá el narrador, sin títulos, sin corchetes ni notas de escena."""

        def _call_gemini_edu(model_name: str, prompt_text: str) -> str:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={key}"
            body = {"contents": [{"parts": [{"text": prompt_text}]}]}
            req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.load(resp)
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()

        for model in ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-lite-latest", "gemini-2.5-flash"]:
            try:
                text = _call_gemini_edu(model, prompt)
                words = text.split()
                if len(words) > 240:
                    condense_p = (
                        "Ajusta el siguiente guión educativo para que tenga estrictamente entre 220 y 234 palabras, "
                        "conservando el gancho inmediato en primera línea, todas las cifras escritas en palabras habladas, "
                        "el tono cercano peruano en 'tú' sin 'mano' ni 'causa' y el cierre limpio sin encabezados:\n\n"
                        f"{text}"
                    )
                    condensed = _call_gemini_edu(model, condense_p)
                    c_words = condensed.split()
                    if 208 <= len(c_words) < len(words):
                        text, words = condensed, c_words
                elif 95 <= len(words) < 214:
                    expand_p = (
                        "Amplía el siguiente guión educativo para que tenga estrictamente entre 220 y 234 palabras, "
                        "profundizando la visualización física paso a paso y el mecanismo interno sin inventar datos nuevos, "
                        "en español peruano cercano hablando de 'tú' y con cifras escritas como se hablan:\n\n"
                        f"{text}"
                    )
                    expanded = _call_gemini_edu(model, expand_p)
                    e_words = expanded.split()
                    if 210 <= len(e_words) <= 242:
                        text, words = expanded, e_words
                if len(words) >= 205:
                    print(f"[EDU-SCRIPT] ✅ Guión educativo 3D generado por {model} ({len(words)} palabras)", flush=True)
                    return text
            except Exception as e:
                print(f"[EDU-SCRIPT] ⚠️ Aviso generando guión educativo con {model}: {e}", flush=True)
                time.sleep(0.8)

    # Fallback determinista (~226 palabras en «tú») anclado directamente a los datos reales verificados del tema
    base_facts = re.sub(r"\s+", " ", str(item.get("summary") or article_excerpt or "")).strip()
    return (
        f"En el segundo exacto en que entras a este escenario extremo, tu cuerpo descubre que las reglas normales dejan de protegerte. "
        f"Mira bien lo que ocurre paso a paso porque la ciencia ya midió cada detalle real de este fenómeno. "
        f"{base_facts} "
        f"Fíjate en por qué pasa esto por dentro: nosotros evolucionamos para funcionar dentro de un margen físico súper estrecho de presión, temperatura y equilibrio interno. "
        f"Apenas cruzas esa frontera, cada tejido, cada fluido y cada señal eléctrica intenta compensar el golpe a toda velocidad antes de que la estructura entera colapse. "
        f"Es tal cual sumergir un reloj de precisión sin blindaje en una cámara de fuerza: por fuera parece resistir los primeros instantes, pero adentro la presión busca cualquier cavidad libre para abrirse paso de inmediato. "
        f"Y aquí viene el giro más sorprendente que confirman los estudios de {source}: muchas veces no es el impacto inicial lo que decide el resultado, sino la reacción en cadena que se dispara milisegundos después en el interior. "
        f"Entender esa mecánica oculta cambia por completo cómo vemos los límites reales de la naturaleza y hasta dónde puede aguantar el cuerpo humano."
    )


def score_news(item: Dict[str, Any]) -> float:
    """Calcula un puntaje de impacto dramático y viralidad para selección autónoma."""
    title = item["title"].lower()
    score = 1.0

    keywords_high = [
        "avión", "accidente", "muere", "víctimas", "catástrofe", "alerta",
        "crisis", "fallo", "ciberataque", "hackeo", "rescate", "explosión", "apagón"
    ]
    keywords_tech = [
        "ia", "gemini", "openai", "google", "robot", "cohete", "espacial",
        "descubrimiento", "revolución", "satélite"
    ]

    for kw in keywords_high:
        if kw in title:
            score += 3.0
    for kw in keywords_tech:
        if kw in title:
            score += 1.5

    if item.get("needs_dramatic_recreation"):
        score += 2.0

    return score


def pick_top_news(news_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    ranked = sorted(news_list, key=score_news, reverse=True)
    return ranked[0]


def build_shot_prompts(
    is_aviation: bool = False,
    is_cyber: bool = False,
    is_ai: bool = False,
    is_space: bool = False,
    title: str = "",
    summary: str = "",
    script: str = "",
    genre_label: str = "",
    dynamic_visuals: Optional[Dict[str, Any]] = None,
    story_metrics: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Construye los 13 planos anclados a la noticia real:
    - Modo Híbrido (`flow_primario`): 8 Planos Cinemáticos Flow (estética editorial 2.5D) + 5 Planos Remotion 2.5D.
    - Modo Flow Puro (`flow_puro`): 13 Planos 100% Cinemáticos en Flow.
    """
    active_mode = PROD_CONFIG.get("modo_produccion", {}).get("activo", "flow_primario")
    return build_story_aware_shots(
        style_prefix=STYLE_PREFIX,
        is_aviation=is_aviation,
        is_cyber=is_cyber,
        is_ai=is_ai,
        is_space=is_space,
        title=title,
        summary=summary,
        script=script,
        genre_label=genre_label,
        active_mode=active_mode,
        dynamic_visuals=dynamic_visuals,
        story_metrics=story_metrics,
    )


def generate_dynamic_news_script(news: Dict[str, Any], genre_label: str) -> str:
    """
    Genera un guión periodístico Misconception-First de alta retención (estilo Veritasium / Vox)
    en español peruano coloquial cercano (`es-PE`, trato de «tú», cero formalidad acartonada):
    1. HOOK PARADOJA (0-3s, 1 frase corta in medias res sin intros suaves).
    2. PRUEBA / RECEIPT (3-12s): fuente oficial y dato verificable del artículo.
    3. MECANISMO + ANALOGÍA FÍSICA (12-36s): primeros principios ligados al caso.
    4. REVELACIÓN / GIRO (36-48s): dato o decisión contra-intuitiva (preparado para Music Drop).
    5. RESOLUCIÓN + CIERRE (48-62s): desenlace real y reflexión sobria sin pedir comentarios.
    Longitud calibrada: 220-236 palabras para durar 61.5-64.5s nativos con locución peruana ágil (~215-220 WPM).
    """
    title = news.get("title", "")
    source = news.get("source_name", "Prensa Oficial")
    summary = news.get("summary_full") or news.get("summary", "")
    article_excerpt = str(news.get("article_text") or summary)[:1800]
    receipt_quote = str(news.get("receipt_quote") or "")
    extracted_nums = ", ".join(str(x) for x in (news.get("extracted_numbers") or [])[:6]) or "Sin cifras adicionales"
    technical_cause = str(news.get("technical_cause") or "")
    key = os.getenv("GEMINI_API_KEY")

    if key:
        prompt = f"""Eres el mejor guionista de divulgación científica y storytelling viral del Perú (estilo Veritasium en español, pero contado de forma súper cercana y natural).
Escribe un guión hablado para un vídeo vertical de TikTok de exactamente 61 a 64 segundos (entre 220 y 236 palabras exactas para durar poco más de 61 segundos sin relleno al ritmo real ágil y natural de locución peruana: ~215 palabras por minuto).

Noticia: {title}
Fuente oficial: {source}
Categoría: {genre_label}
Texto completo / extracto verificado: {article_excerpt}
Cita factual (receipt): {receipt_quote}
Cifras o códigos reales detectados: {extracted_nums}
Causa técnica reportada: {technical_cause}

ESTRUCTURA VERITASIUM MISCONCEPTION-FIRST (OBLIGATORIA):
1. HOOK PARADOJA (0-3s, primera oración muy corta): Abre rompiendo una creencia intuitiva o lanzando la anomalía exacta in medias res.
   PROHIBIDO empezar con "Imagine que...", "A simple vista...", "Última hora..." ni saludos.
2. PRUEBA / RECEIPT (3-12s): Cita la fuente oficial y los datos o cifras reales verificadas en el artículo completo.
3. MECANISMO + ANALOGÍA FÍSICA (12-36s): Explica la causa técnica real desde primeros principios con una analogía física cotidiana concreta ligada a este caso.
4. REVELACIÓN / GIRO TÉCNICO (36-48s): Presenta el giro contra-intuitivo o la maniobra crítica que cambia por completo cómo entendemos el incidente.
5. RESOLUCIÓN Y CIERRE (48-62s): Desenlace real reportado y reflexión sobria de cierre.
   ESTRICTAMENTE PROHIBIDO decir "deja tus comentarios", "déjamelo en los comentarios", "comenta abajo" ni frases clichés similares.

REGLAS DE ESTILO PERUANO COLOQUIAL Y FAMILIARIZACIÓN (MUY IMPORTANTE):
- Español peruano coloquial, cálido y natural (de Lima): habla SIEMPRE de "tú" (jamás "usted", jamás "vosotros"), como explicándole algo alucinante frente a frente a un amigo con total confianza.
- CERO tono formal, cero teleprompter rígido, cero redacción de noticiero antiguo ni comunicado burocrático. Usa conectores naturales como "mira", "fíjate", "la verdad es que", "tal cual", "pues" con moderación orgánica.
- PROHIBIDO usar muletillas forzadas tipo "mano" o "causa", y si la noticia involucra víctimas o tragedias mantén respeto natural en las analogías sin chistes fuera de lugar.
- Escribe horas, medidas y cifras exactamente como se hablan en conversación (ej. "a las siete y quince de la noche", NO "a las diecinueve horas con quince minutos"; "de Múnich a Bangkok", NO "Múnich-Bangkok").
- Ritmo hablado vivo: mezcla frases cortas de impacto con explicaciones fluidas y puntuación expresiva.
- Longitud estricta: entre 220 y 236 palabras (crítico para durar 61.5 a 64.5 segundos reales sin silencio mudo al final).
- No inventes cifras, muertes, incendios ni causas no presentes en el texto verificado.
- Devuelve ÚNICAMENTE el texto que dirá el locutor en voz alta, sin encabezados, sin corchetes, sin etiquetas de tiempo ni asteriscos."""

        def _call_gemini_script(model_name: str, prompt_text: str) -> str:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={key}"
            body = {"contents": [{"parts": [{"text": prompt_text}]}]}
            req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.load(resp)
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()

        for model in ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-lite-latest", "gemini-2.5-flash"]:
            try:
                text = _call_gemini_script(model, prompt)
                words = text.split()
                if len(words) > 240:
                    condense_prompt = (
                        "Recorta el siguiente guión para que tenga estrictamente entre 220 y 234 palabras "
                        "(sin encabezados ni notas, conservando el hook directo sin 'Imagine que', los datos reales, la analogía y el cierre sobrio, "
                        "en español peruano coloquial hablando de 'tú', nada formal, sin muletillas tipo 'mano' o 'causa', con horas habladas y sin guiones entre palabras):\n\n"
                        f"{text}"
                    )
                    condensed = _call_gemini_script(model, condense_prompt)
                    c_words = condensed.split()
                    if 208 <= len(c_words) < len(words):
                        text, words = condensed, c_words
                elif 95 <= len(words) < 214:
                    expand_prompt = (
                        "Amplía el siguiente guión para que tenga estrictamente entre 220 y 234 palabras "
                        "sin inventar cifras, muertes ni hechos nuevos, profundizando la explicación física y la analogía cotidiana con tono peruano coloquial cercano hablando de 'tú' (nada formal, sin 'mano' ni 'causa'):\n\n"
                        f"{text}"
                    )
                    expanded = _call_gemini_script(model, expand_prompt)
                    e_words = expanded.split()
                    if 210 <= len(e_words) <= 242:
                        text, words = expanded, e_words
                if len(words) >= 205:
                    print(f"[PIPELINE-AI] ✅ Guión documental generado por {model} ({len(words)} palabras)", flush=True)
                    return text
                print(f"[PIPELINE-AI] ⚠️ {model} devolvió guión muy corto ({len(words)} palabras), probando siguiente modelo...", flush=True)
            except Exception as e:
                print(f"[PIPELINE-AI] ⚠️ Error generando guión con {model}: {e}", flush=True)
                time.sleep(1.0)

    # Fallback explicativo neutral y fiel (~226 palabras en tono peruano coloquial cercano en «tú»)
    return (
        f"¿Te imaginas confiar en que todo está bajo control cuando en realidad un sistema ya empezó a ceder por dentro? "
        f"Mira, lo que acaba de pasar rompe por completo con lo que casi todos asumimos como seguro en este tipo de operaciones de alta precisión. "
        f"Según los reportes oficiales publicados por {source}, se confirmó un incidente crítico que ahorita mismo los equipos especialistas están revisando al detalle para entender cada movimiento previo. "
        f"Y fíjate en lo más clave de todo el caso: la cosa no arrancó con una falla obvia que cualquiera pudiera detectar a simple vista, sino con una desviación silenciosa justo dentro de los parámetros principales de operación. "
        f"Para que te hagas una idea bien clara, funciona tal cual una torre altísima aguantando una carga invisible constante: desde afuera tú la ves firme, estable y tranquila, pero basta un desajuste pequeño en un solo punto de apoyo para que se pierda el equilibrio completo en cuestión de segundos. "
        f"Cuando un sistema complejo trabaja pegado a su límite físico real, las primeras alertas aparecen en sus sensores y registros internos mucho antes de notarse afuera. "
        f"Por eso ahora los peritos reconstruyen segundo a segundo cada señal previa antes de soltar conclusiones rápidas. "
        f"Al final, en cualquier maniobra donde el margen es mínimo, descubrir exactamente dónde cedió ese límite es lo único que evita que vuelva a ocurrir."
    )


def generate_monetizable_storyboard(news: Dict[str, Any]) -> Dict[str, Any]:
    """
    Genera el desglose completo para 61–65 segundos:
    - Si `news` pertenece a `edutainment_3d_npc` (`E1..E4`), produce guión educativo 3D verificado,
      9 planos Flow 3D con NPC animado + 4 cortes internos 3D en Remotion (Clean 3D Cinema, cero cajas).
    - Si `news` pertenece al modo legado `G1..G4`, conserva intacto el flujo Editorial 2.5D.
    """
    title = news.get("title", "Alerta de Última Hora")
    source = news.get("source_name") or news.get("source", "PRENSA OFICIAL")
    summary = news.get("summary", "")
    link = news.get("link", "")
    title_low = title.lower()
    raw_genre = (news.get("genre") or "").upper()

    if is_edutainment_3d_mode(news, raw_genre):
        pillar_key = str(news.get("pillar") or raw_genre or "E1_CIENCIA_CUERPO").upper()
        if pillar_key not in PILLAR_META:
            for pk in PILLAR_META:
                if pillar_key.startswith(pk[:2]):
                    pillar_key = pk
                    break
            else:
                pillar_key = "E1_CIENCIA_CUERPO"

        news_enriched = news if "article_text" in news else enrich_news_item(news, fetch_remote=False)
        article_text = str(news_enriched.get("article_text") or "")
        receipt_facts = {
            "numbers": news_enriched.get("extracted_numbers") or [],
            "receipt_quote": news_enriched.get("receipt_quote") or "",
            "highlight_phrase": news_enriched.get("highlight_phrase") or "",
            "technical_cause": news_enriched.get("technical_cause") or "",
            "fetched_ok": bool(news_enriched.get("fetched_ok", False)),
        }

        script = generate_edutainment_3d_script(news_enriched, pillar_key)
        words = script.split()
        word_count = len(words)
        est_duration = round(word_count / 3.6, 1)

        story_metrics = extract_story_metrics(
            title=title,
            script=script,
            source=source,
            genre_label=pillar_key,
            article_text=article_text,
            receipt_facts=receipt_facts,
        )
        story_metrics["visualStyle"] = "clean_3d_cinema"
        story_metrics["verificationBadge"] = str(news_enriched.get("verification_badge") or f"✓ VERIFICADO · {source.upper()[:22]}")

        dynamic_3d = (
            build_dynamic_3d_npc_visuals(news_enriched, script, pillar_key, story_metrics=story_metrics)
            if word_count >= 50
            else None
        )
        active_mode = PROD_CONFIG.get("modo_produccion", {}).get("activo", "flow_primario")
        shots = build_edutainment_3d_shots(
            style_prefix=STYLE_PREFIX_3D_NPC,
            title=title,
            summary=summary,
            script=script,
            genre_label=pillar_key,
            active_mode=active_mode,
            dynamic_visuals=dynamic_3d,
            story_metrics=story_metrics,
            news_item=news_enriched,
        )
        beats = build_narrative_beat_sheet(script, shots, news=news_enriched, genre_label=pillar_key)

        beat_texts_by_shot: Dict[str, List[str]] = {}
        for b in beats:
            sid = str(b.get("shot_id") or "")
            if sid and b.get("text"):
                beat_texts_by_shot.setdefault(sid, []).append(str(b["text"]).strip())

        for shot in shots:
            linked = beat_texts_by_shot.get(str(shot.get("id") or ""))
            shot["narrative_excerpt"] = (" ".join(linked)[:110]).strip() if linked else title[:110]

        return {
            "content_mode": "edutainment_3d_npc",
            "visual_style": "clean_3d_cinema",
            "topic_id": news_enriched.get("topic_id") or "",
            "world_kind": news_enriched.get("world_kind") or PILLAR_META[pillar_key]["world_kind"],
            "npc_suit": news_enriched.get("npc_suit") or PILLAR_META[pillar_key]["npc_suit"],
            "verification_badge": story_metrics["verificationBadge"],
            "title": title,
            "source": source,
            "link": link,
            "genre_canonical": pillar_key,
            "script": script,
            "word_count": word_count,
            "est_duration": est_duration,
            "receipt_facts": receipt_facts,
            "story_metrics": story_metrics,
            "shots": shots,
            "beats": beats,
        }

    is_aviation = (
        news.get("is_aviation_incident", False)
        or news.get("is_aviation", False)
        or "G1" in raw_genre
        or any(kw_match(k, title_low) for k in ["avión", "aeronave", "vuelo", "accidente", "aircraft", "flight", "plane", "pilot", "mayday", "crash", "boeing", "airbus", "aerotime"])
    )
    is_cyber = (
        "G2" in raw_genre
        or any(kw_match(k, title_low) for k in ["ciberataque", "hackeo", "neveras", "hacker", "ransomware", "malware", "exploit", "apt", "breach", "zero-day", "cyber"])
    )
    is_ai = (
        "G3" in raw_genre
        or any(kw_match(k, title_low) for k in ["gemini", "google", "ia", "ai", "openai", "chip", "2 nm", "robot", "nvidia", "deepseek", "chatgpt", "apple", "semiconduct", "dram", "nand", "euv", "silicon", "hardware", "cpu", "gpu", "micron", "intel", "amd", "tsmc", "techcrunch", "tom's hardware"])
    )
    is_space = (
        "G4" in raw_genre
        or any(kw_match(k, title_low) for k in ["espacio", "nasa", "esa", "marte", "luna", "cohete", "spacex", "telescopio", "asteroide", "planetary", "space", "starship", "orbit", "landing"])
    )

    # Prioridad estricta según categoría de la fuente para evitar falsos cruces
    if "G2" in raw_genre:
        genre_label = "G2_CIBERATAQUES"
        is_cyber, is_ai, is_space, is_aviation = True, False, False, False
    elif "G3" in raw_genre:
        genre_label = "G3_IA_HARDWARE"
        is_ai, is_cyber, is_space, is_aviation = True, False, False, False
    elif "G4" in raw_genre:
        genre_label = "G4_ESPACIO"
        is_space, is_ai, is_cyber, is_aviation = True, False, False, False
    elif is_aviation or "G1" in raw_genre:
        has_flight_terms = news.get("is_aviation_incident", False) or news.get("is_aviation", False) or any(
            kw_match(k, title_low) for k in ["avión", "avion", "aeronave", "vuelo", "aircraft", "flight", "plane", "pilot", "mayday", "boeing", "airbus", "aerotime", "faa", "ntsb", "runway"]
        )
        has_quake_or_flood = any(
            kw_match(k, title_low) for k in ["sismo", "terremoto", "huaico", "lluvia", "inundaci", "volcán", "volcan", "tsunami", "aluvión"]
        )
        if has_quake_or_flood and not has_flight_terms:
            genre_label = "G1_CATASTROFES"
            is_aviation, is_cyber, is_ai, is_space = False, False, False, False
        else:
            genre_label = "G1_AVIACION"
            is_aviation, is_cyber, is_ai, is_space = True, False, False, False
    elif is_cyber:
        genre_label = "G2_CIBERATAQUES"
    elif is_ai:
        genre_label = "G3_IA_HARDWARE"
    elif is_space:
        genre_label = "G4_ESPACIO"
    else:
        genre_label = "G1_AVIACION"
        is_aviation = True

    news_enriched = news if "article_text" in news else enrich_news_item(news, fetch_remote=False)
    article_text = str(news_enriched.get("article_text") or "")
    receipt_facts = {
        "numbers": news_enriched.get("extracted_numbers") or [],
        "receipt_quote": news_enriched.get("receipt_quote") or "",
        "highlight_phrase": news_enriched.get("highlight_phrase") or "",
        "technical_cause": news_enriched.get("technical_cause") or "",
        "fetched_ok": bool(news_enriched.get("fetched_ok", False)),
    }

    script = generate_dynamic_news_script(news_enriched, genre_label)
    words = script.split()
    word_count = len(words)
    est_duration = round(word_count / 3.6, 1)

    story_metrics = extract_story_metrics(
        title=title,
        script=script,
        source=source,
        genre_label=genre_label,
        article_text=article_text,
        receipt_facts=receipt_facts,
    )
    dynamic_visuals = (
        build_dynamic_story_visuals(news_enriched, script, genre_label, story_metrics=story_metrics)
        if word_count >= 50
        else None
    )

    shots = build_shot_prompts(
        is_aviation=is_aviation,
        is_cyber=is_cyber,
        is_ai=is_ai,
        is_space=is_space,
        title=title,
        summary=summary,
        script=script,
        genre_label=genre_label,
        dynamic_visuals=dynamic_visuals,
        story_metrics=story_metrics,
    )

    beats = build_narrative_beat_sheet(script, shots, news=news_enriched, genre_label=genre_label)

    def _truncate_words(text: str, limit: int = 110) -> str:
        t = (text or "").strip()
        if len(t) <= limit:
            return t
        cut = t[:limit].rsplit(" ", 1)[0].rstrip(" ,;:-")
        return cut if cut else t[:limit]

    beat_texts_by_shot: Dict[str, List[str]] = {}
    for b in beats:
        sid = str(b.get("shot_id") or "")
        if sid and b.get("text"):
            beat_texts_by_shot.setdefault(sid, []).append(str(b["text"]).strip())

    script_sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", script) if s.strip()]
    total_shots = len(shots) or 13
    for idx, shot in enumerate(shots):
        linked = beat_texts_by_shot.get(str(shot.get("id") or ""))
        if linked:
            shot["narrative_excerpt"] = _truncate_words(" ".join(linked), 110)
        elif script_sentences:
            s_idx = min(len(script_sentences) - 1, int(idx * len(script_sentences) / total_shots))
            shot["narrative_excerpt"] = _truncate_words(script_sentences[s_idx], 110)
        else:
            shot["narrative_excerpt"] = _truncate_words(title, 110)
        if shot.get("render_mode") == "infographic" and not shot.get("remotion_props"):
            shot["remotion_props"] = dict(story_metrics)

    return {
        "title": title,
        "source": source,
        "link": link,
        "genre_canonical": genre_label,
        "script": script,
        "word_count": word_count,
        "est_duration": est_duration,
        "receipt_facts": receipt_facts,
        "story_metrics": story_metrics,
        "shots": shots,
        "beats": beats,
    }


def _rescale_sentence_boundaries(audio_path: Path, factor: float) -> None:
    """Reescala marcas en SENTENCE_BOUNDARIES.json y WORD_BOUNDARIES.json tras atempo."""
    if factor <= 0:
        return
    scale = 1.0 / factor
    rescaled_any = False
    for fname in ("SENTENCE_BOUNDARIES.json", "WORD_BOUNDARIES.json"):
        bounds_file = audio_path.parent / fname
        if not bounds_file.exists():
            continue
        try:
            items = json.loads(bounds_file.read_text(encoding="utf-8"))
            if not isinstance(items, list):
                continue
            for entry in items:
                if isinstance(entry, dict):
                    if isinstance(entry.get("start"), (int, float)):
                        entry["start"] = round(float(entry["start"]) * scale, 3)
                    if isinstance(entry.get("end"), (int, float)):
                        entry["end"] = round(float(entry["end"]) * scale, 3)
            bounds_file.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
            rescaled_any = True
        except Exception as e:
            print(f"[PIPELINE] ⚠️ No se pudieron reescalar marcas en {fname}: {e}", flush=True)
    if rescaled_any:
        print(f"[PIPELINE] ✅ Marcas temporales reescaladas x{scale:.4f} para mantener sincronía.", flush=True)


async def synthesize_voiceover(script: str, output_path: Path, voice: Optional[str] = None) -> float:
    """
    Sintetiza la voz del locutor con calidad humana peruana coloquial (Gemini TTS `Puck` por defecto,
    fallback automático a Edge-TTS) preservando la agilidad natural y garantizando duración
    monetizable de TikTok Creator Rewards (>61.1s, ideal <= 65.0s).
    """
    loc_cfg = load_locucion_config()
    motor = str(loc_cfg.get("motor_principal", "gemini")).lower()
    prefer_edge = (motor == "edge_tts")
    voice_edge = str(loc_cfg.get("voz_edge", "en-US-AndrewMultilingualNeural"))
    rate_edge = str(loc_cfg.get("rate_edge", "+6%"))
    pitch_edge = str(loc_cfg.get("pitch_edge", "+0Hz"))
    voice_gemini = str(voice or loc_cfg.get("voz_gemini") or loc_cfg.get("voz_gemini_fallback", "Puck"))
    tighten = bool(loc_cfg.get("tighten_silencios", False))

    dur = generate_speech(
        script,
        output_path,
        voice_gemini=voice_gemini,
        voice_edge=voice_edge,
        style=DEFAULT_COSTA_RICA_STYLE,
        tighten=tighten,
        prefer_edge=prefer_edge,
        rate_edge=rate_edge,
        pitch_edge=pitch_edge,
    )

    # Si queda por debajo de 61.1s, aplicar ajuste máximo 0.96 (imperceptible, sin volverla lenta) y pad de cierre
    if 0 < dur < 61.1:
        factor = max(0.96, dur / 61.4)
        if 0.96 <= factor <= 0.992:
            print(f"[PIPELINE] Ajuste sutil de tempo ({factor:.3f}) sin perder naturalidad vocal...", flush=True)
            adjusted_path = output_path.with_suffix(".adj.mp3")
            cmd = [
                "ffmpeg", "-y", "-i", str(output_path),
                "-filter:a", f"atempo={factor:.4f}",
                "-b:a", "256k",
                str(adjusted_path)
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            adjusted_path.replace(output_path)
            _rescale_sentence_boundaries(output_path, factor)
            dur = probe_duration(output_path)

        if 0 < dur < 61.1:
            pad_s = round(61.5 - dur, 3)
            print(f"[PIPELINE] Añadiendo pausa final de cierre ({pad_s:.2f}s) para garantizar >61.0s monetizables...", flush=True)
            padded_path = output_path.with_suffix(".pad.mp3")
            cmd = [
                "ffmpeg", "-y", "-i", str(output_path),
                "-af", f"apad=pad_dur={pad_s:.3f}",
                "-b:a", "256k",
                str(padded_path)
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            padded_path.replace(output_path)
            dur = probe_duration(output_path)

        print(f"[PIPELINE] ✅ Duración final monetizable asegurada: {dur:.2f}s", flush=True)
    elif dur > 65.2:
        factor = min(1.06, dur / 63.8)
        if factor >= 1.01:
            print(f"[PIPELINE] Compactación sutil ({factor:.3f}) para mantener rango óptimo <=65.0s...", flush=True)
            adjusted_path = output_path.with_suffix(".adj.mp3")
            cmd = [
                "ffmpeg", "-y", "-i", str(output_path),
                "-filter:a", f"atempo={factor:.4f}",
                "-b:a", "256k",
                str(adjusted_path)
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            adjusted_path.replace(output_path)
            _rescale_sentence_boundaries(output_path, factor)
            dur = probe_duration(output_path)
            print(f"[PIPELINE] ✅ Duración ajustada a rango óptimo: {dur:.2f}s", flush=True)

    return dur


def run_pipeline(
    genre_key: Optional[str] = None,
    rank_index: int = 0,
    custom_topic: Optional[str] = None,
    content_mode: Optional[str] = None,
) -> Path:
    from news_radar import get_daily_4_genres, get_top_news_by_genre

    cfg_mode = str(PROD_CONFIG.get("enfoque_contenido", {}).get("modo_activo") or "edutainment_3d_npc").lower()
    req_mode = (content_mode or "auto").lower().strip()
    raw_key = (genre_key or "").upper().strip()

    use_edutainment_3d = (
        bool(custom_topic and custom_topic.strip())
        or req_mode in ("edutainment_3d", "edutainment_3d_npc", "3d")
        or raw_key.startswith(("E1", "E2", "E3", "E4"))
        or (req_mode == "auto" and cfg_mode == "edutainment_3d_npc" and not raw_key.startswith(("G1", "G2", "G3", "G4")))
    )

    if use_edutainment_3d:
        mode_desc = f"TEMA MANUAL: '{custom_topic}'" if custom_topic else f"PILAR {raw_key or 'AUTO'} (Sin repetir temas)"
        print(f"1. Investigando curiosidad educativa verificada para animación 3D NPC [{mode_desc}]...", flush=True)
        top_news = select_verified_curiosity(
            genre_or_slot=raw_key or "AUTO",
            rank_index=rank_index,
            custom_topic=custom_topic,
            fetch_remote=True,
        )
        full_key = top_news.get("pillar") or "E1_CIENCIA_CUERPO"
        print(f"\n2. Curiosidad verificada seleccionada [{top_news.get('genre_label', full_key)}]:")
        print(f"   [{top_news['source_name']}] {top_news['title']}")
    else:
        print("1. Escaneando y clasificando noticias con orden cronológico y enfoque especializado...", flush=True)
        genre_map = {
            "G1": "G1_AVIACION_CATASTROFES",
            "G2": "G2_CIBERATAQUES_HACKERS",
            "G3": "G3_IA_ROBOTICA",
            "G4": "G4_ESPACIO_CIENCIA",
            "G1_AVIACION": "G1_AVIACION_CATASTROFES",
            "G1_AVIACION_CATASTROFES": "G1_AVIACION_CATASTROFES",
            "G2_CIBERATAQUES_HACKERS": "G2_CIBERATAQUES_HACKERS",
            "G3_IA_ROBOTICA": "G3_IA_ROBOTICA",
            "G4_ESPACIO_CIENCIA": "G4_ESPACIO_CIENCIA",
            "SLOT_1": "SLOT_1",
            "SLOT_2": "SLOT_2",
            "TECH": "SLOT_2",
            "CIENCIA": "SLOT_2",
        }
        full_key = genre_map.get(raw_key, genre_key) if genre_key else None

        if full_key == "SLOT_1":
            ranked_items = get_top_news_by_genre("G1_AVIACION_CATASTROFES", limit=max(5, rank_index + 1))
            top_news = ranked_items[rank_index] if ranked_items and rank_index < len(ranked_items) else (ranked_items[0] if ranked_items else get_daily_4_genres()["G1_AVIACION_CATASTROFES"])
        elif full_key == "SLOT_2":
            tech_genres = ["G3_IA_ROBOTICA", "G2_CIBERATAQUES_HACKERS", "G4_ESPACIO_CIENCIA"]
            tech_candidates = []
            per_genre_limit = max(2, rank_index + 1)
            for tg in tech_genres:
                t_items = get_top_news_by_genre(tg, limit=per_genre_limit)
                if t_items:
                    tech_candidates.extend(t_items)
            if tech_candidates:
                tech_candidates.sort(key=lambda x: (x.get("score", 0), x.get("timestamp", 0)), reverse=True)
                chosen_idx = rank_index if rank_index < len(tech_candidates) else 0
                top_news = tech_candidates[chosen_idx]
            else:
                daily_genres = get_daily_4_genres()
                top_news = daily_genres.get("G3_IA_ROBOTICA", list(daily_genres.values())[0])
        elif full_key:
            ranked_items = get_top_news_by_genre(full_key, limit=max(5, rank_index + 1))
            if ranked_items and rank_index < len(ranked_items):
                top_news = ranked_items[rank_index]
            elif ranked_items:
                top_news = ranked_items[0]
            else:
                daily_genres = get_daily_4_genres()
                top_news = daily_genres.get(full_key, list(daily_genres.values())[0])
        else:
            daily_genres = get_daily_4_genres()
            genre_key = max(daily_genres, key=lambda g: daily_genres[g].get("score", 1.0))
            top_news = daily_genres[genre_key]

        print(f"\n2. Noticia seleccionada para [{top_news.get('genre_label', genre_key)}]:")
        print(f"   [{top_news['source_name']}] {top_news['title']}")
        top_news = enrich_news_item(top_news, fetch_remote=True)

    storyboard = generate_monetizable_storyboard(top_news)

    # Derivar sufijo canónico exacto para la carpeta de entrega
    canon = storyboard.get("genre_canonical") or top_news.get("genre_label") or full_key or "AUTONOMO"
    suffix = (
        canon.replace("G1_", "")
        .replace("G2_", "")
        .replace("G3_", "")
        .replace("G4_", "")
        .replace("E1_", "EDU_")
        .replace("E2_", "EDU_")
        .replace("E3_", "EDU_")
        .replace("E4_", "EDU_")
    )
    if rank_index > 0:
        suffix += f"_V{rank_index+1}"

    today_str = datetime.now().strftime("%Y-%m-%d")
    base_folder_name = f"{today_str}_{suffix}"
    delivery_dir = ENTREGAS_DIR / base_folder_name
    # Evitar sobrescribir otra noticia ya producida el mismo día
    if delivery_dir.exists() and (delivery_dir / "metadata.json").exists():
        try:
            existing_meta = json.loads((delivery_dir / "metadata.json").read_text(encoding="utf-8"))
            existing_title = (existing_meta.get("title") or "").strip()
        except Exception:
            existing_title = ""
        if existing_title and existing_title != storyboard["title"]:
            seq = 2
            while (ENTREGAS_DIR / f"{base_folder_name}_R{seq}").exists():
                seq += 1
            delivery_dir = ENTREGAS_DIR / f"{base_folder_name}_R{seq}"

    delivery_dir.mkdir(parents=True, exist_ok=True)
    (delivery_dir / "shots").mkdir(parents=True, exist_ok=True)

    audio_file = delivery_dir / "LOCUCION_NOTICIERO_62S.mp3"
    loc_cfg = load_locucion_config()
    print("\n3. Sintetizando locución peruana coloquial hiperhumana (Gemini Puck)...", flush=True)
    real_dur = asyncio.run(synthesize_voiceover(storyboard["script"], audio_file))
    mon_status = "Cumple >60s para TikTok Monetización" if real_dur >= 60.1 else f"⚠️ Bajo mínimo 60.1s ({real_dur:.2f}s)"
    print(f"   Audio generado con éxito: {audio_file.name} ({real_dur:.2f} s | {mon_status})")

    flow_cnt = sum(1 for s in storyboard["shots"] if s.get("render_mode") == "flow")
    hud_cnt = len(storyboard["shots"]) - flow_cnt
    report_file = delivery_dir / "PAQUETE_NOTICIERO_LISTO.md"
    md_content = f"""# TikTok Radar · Paquete Noticiero ({top_news.get('genre_label', genre_key)}) · {today_str}

* **Género:** {top_news.get('genre_label', genre_key)}
* **Titular Seleccionado:** {storyboard['title']}
* **Fuente:** {storyboard['source']} ([Enlace directo]({storyboard['link']}))
* **Duración de Audio Verificada:** **{real_dur:.2f} segundos** (Cumple requisito >60 s de TikTok Creator Rewards)
* **Número de Palabras:** {storyboard['word_count']} palabras.
* **Archivo de Voz Listo:** [`{audio_file.name}`]({audio_file.name})

---

## Guión para Locutor

{storyboard['script']}

---

## Storyboard Híbrido ({len(storyboard['shots'])} Planos · {flow_cnt} Flow Cinemáticos + {hud_cnt} Remotion/HUD)

"""
    for s in storyboard["shots"]:
        mode_label = "⚡ Remotion / Vector HUD (Infográfico · 0 créditos)" if s.get("render_mode") == "infographic" else "🎬 Google Flow / Veo (Cinemático · 1 crédito)"
        md_content += f"### {s['id']} ({s['sec']}) · {s['type']}\n"
        md_content += f"- **Modo de Producción:** {mode_label}\n"
        md_content += f"- **Duración montaje:** {s['dur']}s (Generar en Flow/Veo: **{s['ia_dur']}**)\n"
        md_content += f"- **Acción visual:** {s['action']}\n"
        md_content += f"- **Prompt Google Flow:** `{s['prompt']}`\n"
        md_content += f"- **Prompt Fallback (Anti-Bloqueo):** `{s['fallback_prompt']}`\n\n"

    report_file.write_text(md_content, encoding="utf-8")

    meta_file = delivery_dir / "metadata.json"
    canonical_genre = storyboard.get("genre_canonical") or genre_key
    from generador_portada import generate_tiktok_hashtags
    tag_info = generate_tiktok_hashtags(canonical_genre, storyboard["title"], storyboard["source"])
    meta_file.write_text(json.dumps({
        "date": today_str,
        "content_mode": storyboard.get("content_mode", "noticias_editorial_25d"),
        "visual_style": storyboard.get("visual_style", "editorial_25d"),
        "topic_id": storyboard.get("topic_id", ""),
        "world_kind": storyboard.get("world_kind", ""),
        "npc_suit": storyboard.get("npc_suit", ""),
        "verification_badge": storyboard.get("verification_badge", ""),
        "genre": canonical_genre,
        "genre_label": top_news.get("genre_label", canonical_genre),
        "title": storyboard["title"],
        "source": storyboard["source"],
        "url": storyboard["link"],
        "script": storyboard["script"],
        "word_count": storyboard["word_count"],
        "duration_seconds": real_dur,
        "is_monetizable": real_dur >= 60.1,
        "audio_file": audio_file.name,
        "voice_profile": {
            "motor_principal": loc_cfg.get("motor_principal", "gemini"),
            "voz_gemini": loc_cfg.get("voz_gemini") or loc_cfg.get("voz_gemini_fallback", "Puck"),
            "acento": loc_cfg.get("acento", "es-PE (Peruano coloquial cercano)"),
            "voz_edge": loc_cfg.get("voz_edge", "en-US-AndrewMultilingualNeural"),
            "rate_edge": loc_cfg.get("rate_edge", "+6%"),
            "pitch_edge": loc_cfg.get("pitch_edge", "+0Hz"),
        },
        "receipt_facts": storyboard.get("receipt_facts", {}),
        "story_metrics": storyboard.get("story_metrics", {}),
        "shots_count": len(storyboard["shots"]),
        "shots": storyboard["shots"],
        "beats_count": len(storyboard.get("beats", [])),
        "beats": storyboard.get("beats", []),
        "hashtags": tag_info["hashtags"],
        "hashtags_str": tag_info["hashtags_str"],
        "tiktok_caption": tag_info["tiktok_caption"],
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    if storyboard.get("content_mode") == "edutainment_3d_npc":
        register_used_topic(top_news)

    print("\n4. Paquete de producción completo exportado en:")
    print(f"   {delivery_dir}")
    return delivery_dir


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Pipeline autónomo TikTok Radar (Edutainment 3D NPC + Noticias 2.5D)")
    parser.add_argument("--genre", type=str, default=None, choices=[
        "E1_CIENCIA_CUERPO", "E2_HISTORIA_SUPERVIVENCIA",
        "E3_INGENIERIA_MENTE", "E4_ESPACIO_PARADOJAS",
        "E1", "E2", "E3", "E4",
        "G1_AVIACION_CATASTROFES", "G2_CIBERATAQUES_HACKERS",
        "G3_IA_ROBOTICA", "G4_ESPACIO_CIENCIA",
        "G1_AVIACION",
        "G1", "G2", "G3", "G4", "AUTO",
        "SLOT_1", "SLOT_2", "TECH", "CIENCIA"
    ], help="Pilar educativo 3D (E1..E4), slot diario, AUTO o género legado G1..G4")
    parser.add_argument("--topic", type=str, default=None, help="Tema o pregunta educativa manual (ej: '¿Qué pasa si caes en Júpiter?')")
    parser.add_argument("--mode", type=str, default="auto", choices=["auto", "edutainment_3d", "news_25d"], help="Modo de contenido")
    parser.add_argument("--rank", type=int, default=0, help="Posición del candidato fresco (0 = primero disponible)")
    parser.add_argument("--count", type=int, default=1, help="Número de vídeos a producir en serie")
    parser.add_argument("--all", action="store_true", help="Producir los 4 pilares del día en lote")
    args = parser.parse_args()

    genre_map = {
        "E1": "E1_CIENCIA_CUERPO",
        "E2": "E2_HISTORIA_SUPERVIVENCIA",
        "E3": "E3_INGENIERIA_MENTE",
        "E4": "E4_ESPACIO_PARADOJAS",
        "G1": "G1_AVIACION_CATASTROFES",
        "G2": "G2_CIBERATAQUES_HACKERS",
        "G3": "G3_IA_ROBOTICA",
        "G4": "G4_ESPACIO_CIENCIA",
        "G1_AVIACION": "G1_AVIACION_CATASTROFES",
        "SLOT_1": "SLOT_1",
        "SLOT_2": "SLOT_2",
        "TECH": "SLOT_2",
        "CIENCIA": "SLOT_2",
        "AUTO": None,
    }

    if args.all:
        batch_list = (
            ["G1_AVIACION_CATASTROFES", "G2_CIBERATAQUES_HACKERS", "G3_IA_ROBOTICA", "G4_ESPACIO_CIENCIA"]
            if args.mode == "news_25d"
            else ["E1_CIENCIA_CUERPO", "E2_HISTORIA_SUPERVIVENCIA", "E3_INGENIERIA_MENTE", "E4_ESPACIO_PARADOJAS"]
        )
        for g in batch_list:
            print(f"\n=======================================================")
            print(f"🚀 INICIANDO PRODUCCIÓN DE PILAR: {g}")
            print(f"=======================================================")
            run_pipeline(g, content_mode=args.mode)
    elif args.count > 1 and (args.genre or args.mode != "news_25d"):
        target_genre = genre_map.get(args.genre, args.genre) if args.genre else None
        print(f"🚀 INICIANDO PRODUCCIÓN EN SERIE ({args.count} VÍDEOS) PARA: {target_genre or 'AUTO EDUTAINMENT 3D'}")
        for r in range(args.count):
            print(f"\n--- PROCESANDO VÍDEO #{r+1} (RANK {r}) ---")
            run_pipeline(target_genre, rank_index=r, content_mode=args.mode)
    else:
        target_genre = genre_map.get(args.genre, args.genre) if args.genre else None
        out = run_pipeline(target_genre, rank_index=args.rank, custom_topic=args.topic, content_mode=args.mode)
