#!/usr/bin/env python3
"""
TIKTOK RADAR · Director Editorial 2.5D y Extractor de Contexto Visual por Noticia
1. Resuelve anclas geográficas reales (ciudades, aeropuertos, países) sin inventar rutas.
2. Extrae métricas e identificadores verificables desde titular y guión.
3. Genera prompts dinámicos para Google Flow (fieles al hecho real, estética editorial 2.5D)
   y props estructurados en español para las 4 composiciones Remotion (`Editorial25D*`).
"""

import json
import os
import re
import time
import urllib.request
from typing import Any, Dict, List, Optional, Tuple


# (display_name_es, code, lon, lat, world_atlas_country_name)
_GEO_GAZETTEER: Dict[str, Tuple[str, str, float, float, str]] = {
    "munich": ("MÚNICH", "MUC", 11.582, 48.135, "Germany"),
    "múnich": ("MÚNICH", "MUC", 11.582, 48.135, "Germany"),
    "frankfurt": ("FRÁNCFORT", "FRA", 8.682, 50.110, "Germany"),
    "berlin": ("BERLÍN", "BER", 13.405, 52.520, "Germany"),
    "berlín": ("BERLÍN", "BER", 13.405, 52.520, "Germany"),
    "alemania": ("ALEMANIA", "DE", 10.451, 51.165, "Germany"),
    "germany": ("ALEMANIA", "DE", 10.451, 51.165, "Germany"),
    "bangkok": ("BANGKOK", "BKK", 100.502, 13.756, "Thailand"),
    "tailandia": ("TAILANDIA", "TH", 100.992, 15.870, "Thailand"),
    "thailand": ("TAILANDIA", "TH", 100.992, 15.870, "Thailand"),
    "nueva delhi": ("NUEVA DELHI", "DEL", 77.209, 28.614, "India"),
    "new delhi": ("NUEVA DELHI", "DEL", 77.209, 28.614, "India"),
    "delhi": ("NUEVA DELHI", "DEL", 77.209, 28.614, "India"),
    "mumbai": ("BOMBAY", "BOM", 72.877, 19.076, "India"),
    "india": ("INDIA", "IN", 78.962, 20.593, "India"),
    "heathrow": ("LONDRES", "LHR", -0.454, 51.470, "United Kingdom"),
    "gatwick": ("LONDRES", "LGW", -0.182, 51.153, "United Kingdom"),
    "londres": ("LONDRES", "LHR", -0.127, 51.507, "United Kingdom"),
    "london": ("LONDRES", "LHR", -0.127, 51.507, "United Kingdom"),
    "reino unido": ("REINO UNIDO", "UK", -1.174, 52.355, "United Kingdom"),
    "paris": ("PARÍS", "CDG", 2.352, 48.856, "France"),
    "parís": ("PARÍS", "CDG", 2.352, 48.856, "France"),
    "francia": ("FRANCIA", "FR", 2.213, 46.227, "France"),
    "france": ("FRANCIA", "FR", 2.213, 46.227, "France"),
    "madrid": ("MADRID", "MAD", -3.703, 40.416, "Spain"),
    "barcelona": ("BARCELONA", "BCN", 2.173, 41.385, "Spain"),
    "españa": ("ESPAÑA", "ES", -3.749, 40.463, "Spain"),
    "spain": ("ESPAÑA", "ES", -3.749, 40.463, "Spain"),
    "roma": ("ROMA", "FCO", 12.496, 41.902, "Italy"),
    "rome": ("ROMA", "FCO", 12.496, 41.902, "Italy"),
    "amsterdam": ("ÁMSTERDAM", "AMS", 4.904, 52.367, "Netherlands"),
    "ámsterdam": ("ÁMSTERDAM", "AMS", 4.904, 52.367, "Netherlands"),
    "eindhoven": ("EINDHOVEN", "EIN", 5.469, 51.441, "Netherlands"),
    "países bajos": ("PAÍSES BAJOS", "NL", 5.291, 52.132, "Netherlands"),
    "netherlands": ("PAÍSES BAJOS", "NL", 5.291, 52.132, "Netherlands"),
    "estambul": ("ESTAMBUL", "IST", 28.978, 41.008, "Turkey"),
    "istanbul": ("ESTAMBUL", "IST", 28.978, 41.008, "Turkey"),
    "dubai": ("DUBÁI", "DXB", 55.270, 25.204, "United Arab Emirates"),
    "dubái": ("DUBÁI", "DXB", 55.270, 25.204, "United Arab Emirates"),
    "doha": ("DOHA", "DOH", 51.531, 25.285, "Qatar"),
    "tokio": ("TOKIO", "HND", 139.691, 35.689, "Japan"),
    "tokyo": ("TOKIO", "HND", 139.691, 35.689, "Japan"),
    "japón": ("JAPÓN", "JP", 138.252, 36.204, "Japan"),
    "japan": ("JAPÓN", "JP", 138.252, 36.204, "Japan"),
    "seúl": ("SEÚL", "ICN", 126.978, 37.566, "South Korea"),
    "seoul": ("SEÚL", "ICN", 126.978, 37.566, "South Korea"),
    "corea del sur": ("COREA DEL SUR", "KR", 127.766, 35.907, "South Korea"),
    "south korea": ("COREA DEL SUR", "KR", 127.766, 35.907, "South Korea"),
    "hsinchu": ("HSINCHU", "TWN", 120.967, 24.813, "Taiwan"),
    "taipei": ("TAIPÉI", "TPE", 121.565, 25.033, "Taiwan"),
    "taipéi": ("TAIPÉI", "TPE", 121.565, 25.033, "Taiwan"),
    "taiwán": ("TAIWÁN", "TW", 120.960, 23.697, "Taiwan"),
    "taiwan": ("TAIWÁN", "TW", 120.960, 23.697, "Taiwan"),
    "pekín": ("PEKÍN", "PEK", 116.407, 39.904, "China"),
    "beijing": ("PEKÍN", "PEK", 116.407, 39.904, "China"),
    "shanghái": ("SHANGHÁI", "PVG", 121.473, 31.230, "China"),
    "shanghai": ("SHANGHÁI", "PVG", 121.473, 31.230, "China"),
    "china": ("CHINA", "CN", 104.195, 35.861, "China"),
    "singapur": ("SINGAPUR", "SIN", 103.819, 1.352, "Malaysia"),
    "singapore": ("SINGAPUR", "SIN", 103.819, 1.352, "Malaysia"),
    "hong kong": ("HONG KONG", "HKG", 114.169, 22.319, "China"),
    "sídney": ("SÍDNEY", "SYD", 151.209, -33.868, "Australia"),
    "sydney": ("SÍDNEY", "SYD", 151.209, -33.868, "Australia"),
    "nueva york": ("NUEVA YORK", "JFK", -74.006, 40.712, "United States of America"),
    "new york": ("NUEVA YORK", "JFK", -74.006, 40.712, "United States of America"),
    "washington": ("WASHINGTON", "IAD", -77.036, 38.907, "United States of America"),
    "miami": ("MIAMI", "MIA", -80.191, 25.761, "United States of America"),
    "florida": ("FLORIDA", "FL", -81.515, 27.664, "United States of America"),
    "cabo cañaveral": ("CABO CAÑAVERAL", "KSC", -80.607, 28.392, "United States of America"),
    "cape canaveral": ("CABO CAÑAVERAL", "KSC", -80.607, 28.392, "United States of America"),
    "boca chica": ("STARBASE", "TX", -97.156, 25.997, "United States of America"),
    "houston": ("HOUSTON", "IAH", -95.369, 29.760, "United States of America"),
    "san francisco": ("SAN FRANCISCO", "SFO", -122.419, 37.774, "United States of America"),
    "silicon valley": ("SILICON VALLEY", "SJC", -121.886, 37.338, "United States of America"),
    "california": ("CALIFORNIA", "CA", -119.417, 36.778, "United States of America"),
    "los angeles": ("LOS ÁNGELES", "LAX", -118.243, 34.052, "United States of America"),
    "seattle": ("SEATTLE", "SEA", -122.332, 47.606, "United States of America"),
    "estados unidos": ("EE. UU.", "USA", -98.579, 39.828, "United States of America"),
    "united states": ("EE. UU.", "USA", -98.579, 39.828, "United States of America"),
    "toronto": ("TORONTO", "YYZ", -79.383, 43.653, "Canada"),
    "canadá": ("CANADÁ", "CA", -106.346, 56.130, "Canada"),
    "canada": ("CANADÁ", "CA", -106.346, 56.130, "Canada"),
    "ciudad de méxico": ("CDMX", "MEX", -99.133, 19.432, "Mexico"),
    "mexico city": ("CDMX", "MEX", -99.133, 19.432, "Mexico"),
    "méxico": ("MÉXICO", "MX", -102.552, 23.634, "Mexico"),
    "lima": ("LIMA", "LIM", -77.042, -12.046, "Peru"),
    "perú": ("PERÚ", "PE", -75.015, -9.189, "Peru"),
    "peru": ("PERÚ", "PE", -75.015, -9.189, "Peru"),
    "bogotá": ("BOGOTÁ", "BOG", -74.072, 4.711, "Colombia"),
    "santiago": ("SANTIAGO", "SCL", -70.669, -33.448, "Chile"),
    "buenos aires": ("BUENOS AIRES", "EZE", -58.381, -34.603, "Argentina"),
    "moscú": ("MOSCÚ", "SVO", 37.617, 55.755, "Russia"),
    "moscow": ("MOSCÚ", "SVO", 37.617, 55.755, "Russia"),
    "rusia": ("RUSIA", "RU", 105.318, 61.524, "Russia"),
    "russia": ("RUSIA", "RU", 105.318, 61.524, "Russia"),
    "kiev": ("KIEV", "KBP", 30.523, 50.450, "Ukraine"),
    "kyiv": ("KIEV", "KBP", 30.523, 50.450, "Ukraine"),
    "ucrania": ("UCRANIA", "UA", 31.165, 48.379, "Ukraine"),
    "ukraine": ("UCRANIA", "UA", 31.165, 48.379, "Ukraine"),
    "bruselas": ("BRUSELAS", "BRU", 4.351, 50.850, "Belgium"),
    "brussels": ("BRUSELAS", "BRU", 4.351, 50.850, "Belgium"),
    "israel": ("ISRAEL", "IL", 34.851, 31.046, "Israel"),
    "irán": ("IRÁN", "IR", 53.688, 32.427, "Iran"),
    "iran": ("IRÁN", "IR", 53.688, 32.427, "Iran"),
}


def _clean_short(text: str, limit: int) -> str:
    clean = " ".join((text or "").split()).strip()
    if len(clean) <= limit:
        return clean
    cut = clean[:limit].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return cut if len(cut) >= int(limit * 0.5) else clean[:limit].strip()


def resolve_geo_context(text: str, genre_label: str = "") -> Dict[str, Any]:
    """
    Detecta ubicaciones reales en titular/resumen/guión ordenadas por aparición.
    Nunca inventa ciudades ni rutas si no aparecen en la noticia.
    """
    low = (text or "").lower()
    hits: List[Tuple[int, str, Tuple[str, str, float, float, str]]] = []
    seen_display = set()

    for key in sorted(_GEO_GAZETTEER.keys(), key=len, reverse=True):
        m = re.search(rf"\b{re.escape(key)}\b", low)
        if not m:
            continue
        entry = _GEO_GAZETTEER[key]
        if entry[0] in seen_display:
            continue
        seen_display.add(entry[0])
        hits.append((m.start(), key, entry))

    hits.sort(key=lambda x: x[0])
    places = [
        {
            "name": entry[0],
            "code": entry[1],
            "lon": entry[2],
            "lat": entry[3],
            "country": entry[4],
        }
        for _, _, entry in hits
    ]

    if not places:
        return {"has_geo": False}

    # Filtrar país redundante si ya tenemos ciudad de ese país y hay más lugares
    if len(places) >= 3:
        cities = [p for p in places if len(p["code"]) == 3]
        if len(cities) >= 2:
            places = cities + [p for p in places if p not in cities and p["country"] not in {c["country"] for c in cities}]

    highlight = list(dict.fromkeys(p["country"] for p in places[:3]))
    is_diversion_story = any(
        w in low for w in ("desvía", "desvia", "desvío", "desvio", "divert", "diversion", "emergencia a", "alternate")
    )

    if len(places) >= 3 and is_diversion_story:
        return {
            "has_geo": True,
            "mapMode": "diversion",
            "origin": {"name": places[0]["name"], "code": places[0]["code"], "lon": places[0]["lon"], "lat": places[0]["lat"]},
            "plannedDest": {"name": places[1]["name"], "code": places[1]["code"], "lon": places[1]["lon"], "lat": places[1]["lat"]},
            "diversionDest": {"name": places[2]["name"], "code": places[2]["code"], "lon": places[2]["lon"], "lat": places[2]["lat"]},
            "highlightCountries": highlight,
        }
    if len(places) >= 2:
        return {
            "has_geo": True,
            "mapMode": "route",
            "origin": {"name": places[0]["name"], "code": places[0]["code"], "lon": places[0]["lon"], "lat": places[0]["lat"]},
            "plannedDest": {"name": places[1]["name"], "code": places[1]["code"], "lon": places[1]["lon"], "lat": places[1]["lat"]},
            "highlightCountries": highlight,
        }
    return {
        "has_geo": True,
        "mapMode": "epicenter",
        "origin": {"name": places[0]["name"], "code": places[0]["code"], "lon": places[0]["lon"], "lat": places[0]["lat"]},
        "highlightCountries": highlight[:1],
    }


def extract_story_metrics(
    title: str,
    script: str,
    source: str,
    genre_label: str,
    article_text: str = "",
    receipt_facts: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Extrae métricas, identificadores y anclas geográficas reales directamente desde el titular,
    guión y artículo completo (nunca inventa cifras falsas) para contextualizar Remotion.
    """
    combined_metrics = f"{title}. {script}. {article_text}".strip()
    combined_geo = f"{title}. {script}".strip()
    metrics: Dict[str, Any] = {
        "sourceTag": f"FUENTE: {(source or 'PRENSA OFICIAL').upper()[:28]}",
    }

    flight_m = re.search(
        r"\b(?!(?:EN|DE|EL|LA|AL|UN|IN|ON|AT|TO|BY|OF|AS|OR|NO|SI|SE|ES|SU|LO|DEL|LOS|LAS|CON|POR|SIN|JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\b)"
        r"(?:[A-Z]{2,3}[-\s]?\d{2,4}|(?i:Flight\s+\d{1,4}|Vuelo\s+\d{1,4}|Boeing\s+7\d{2}[A-Z0-9-]*|Airbus\s+A3\d{2}[A-Za-z0-9-]*|A3\d{2}neo|Sikorsky\s+S-?\d{2}))\b",
        combined_metrics,
    )
    if flight_m:
        metrics["flightNumber"] = flight_m.group(0).upper()[:22]

    alt_vals: List[int] = []
    for raw_num in re.findall(r"\b(\d{1,2}[.,]\d{3}|\d{3,5})\s*(?:ft|pies|feet)\b", combined_metrics, re.IGNORECASE):
        try:
            alt_vals.append(int(raw_num.replace(".", "").replace(",", "")))
        except ValueError:
            pass
    if len(alt_vals) >= 2:
        metrics["initialAlt"] = alt_vals[0]
        metrics["finalAlt"] = alt_vals[1]
    elif len(alt_vals) == 1:
        metrics["initialAlt"] = alt_vals[0]

    nm_m = re.search(r"\b(\d+(?:\.\d+)?)\s*nm\b", combined_metrics, re.IGNORECASE)
    if nm_m:
        metrics["nodeSize"] = f"{nm_m.group(1)} NM"

    cve_m = re.search(r"\b(CVE-\d{4}-\d{4,7})\b", combined_metrics, re.IGNORECASE)
    if cve_m:
        metrics["cveSeverity"] = cve_m.group(1).upper()

    quant_matches = re.findall(
        r"\b(\d+(?:[.,]\d+)?\s*(?:%|°C|grados\s+Celsius|atmósferas|bares|decibelios|dB|km/h|mph|nm|GHz|kHz|TFLOPS|TOPS|GB|TB|GW|MW|Gbps|Mbps|pisos|millones|billones|personas|pasajeros|satélites|vuelos|años|días|horas|minutos|segundos|milisegundos|kilómetros|metros|G|ft|pies)|(?:Flight|Vuelo)\s+\d{1,4})\b",
        combined_metrics,
        re.IGNORECASE,
    )
    if quant_matches:
        first_q = re.sub(r"\s+", " ", quant_matches[0]).strip()
        metrics["multiplierTag"] = f"DATO DETECTADO: {first_q.upper()[:24]}"
        metrics["heroValue"] = first_q.upper()[:20]

    rf = dict(receipt_facts or {})
    extracted_nums = list(rf.get("numbers") or [])
    for q in quant_matches:
        q_clean = re.sub(r"\s+", " ", q).strip()
        if q_clean and q_clean.lower() not in {x.lower() for x in extracted_nums}:
            extracted_nums.append(q_clean)
        if len(extracted_nums) >= 6:
            break

    metrics["extractedNumbers"] = extracted_nums[:6]
    numeric_only = [n for n in extracted_nums if re.search(r"\d", n) and not re.match(r"^(?:TG|BA|AA|DL|UA|LH|AF|IB)\d+", n, re.IGNORECASE)]
    metrics["hasQuantitativePair"] = len(numeric_only) >= 2 or len(alt_vals) >= 2

    if rf.get("receipt_quote"):
        metrics["receiptQuote"] = str(rf["receipt_quote"])
    if rf.get("highlight_phrase"):
        metrics["highlightPhrase"] = str(rf["highlight_phrase"])

    if "AVIACION" in (genre_label or "").upper() and title:
        metrics["warningText"] = f"ALERTA: {title[:34].upper()}"

    geo = resolve_geo_context(combined_geo, genre_label)
    if not geo.get("has_geo") and article_text:
        geo = resolve_geo_context(f"{title}. {article_text[:1000]}", genre_label)
    metrics["has_geo"] = bool(geo.get("has_geo"))
    if geo.get("has_geo"):
        for k in ("mapMode", "origin", "plannedDest", "diversionDest", "highlightCountries"):
            if k in geo:
                metrics[k] = geo[k]

    return metrics


def _detect_story_subject(title: str, genre_label: str) -> Dict[str, str]:
    """Detecta modelo de aeronave, entidad o contexto real para prompts offline fieles a la noticia."""
    low = (title or "").lower()
    aircraft = "commercial widebody jetliner"
    for pat, label in [
        (r"a350", "Airbus A350 widebody commercial airliner"),
        (r"a380", "Airbus A380 double-deck commercial airliner"),
        (r"a32[01](?:neo)?", "Airbus A320 narrowbody commercial jetliner"),
        (r"787", "Boeing 787 Dreamliner widebody commercial airliner"),
        (r"777", "Boeing 777 widebody commercial airliner"),
        (r"747", "Boeing 747 commercial airliner"),
        (r"737", "Boeing 737 commercial airliner"),
        (r"helic[oó]ptero|sikorsky|chopper", "twin-turbine utility helicopter"),
        (r"carguero|cargo", "heavy commercial cargo freighter aircraft"),
    ]:
        if re.search(pat, low):
            aircraft = label
            break

    has_crash_or_sea = any(w in low for w in ("mar", "océano", "ocean", "sea", "rescate", "rescue", "crash", "estrell", "fuego", "fire", "incendio"))
    is_diversion = any(w in low for w in ("desvía", "desvia", "desvío", "divert", "emergencia", "aterrizaje"))

    return {
        "aircraft": aircraft,
        "has_crash_or_sea": "1" if has_crash_or_sea else "",
        "is_diversion": "1" if is_diversion else "",
        "genre": (genre_label or "").upper(),
    }


def build_default_editorial_graphics(
    title: str,
    script: str,
    source: str,
    genre_label: str,
    story_metrics: Optional[Dict[str, Any]] = None,
) -> Dict[str, Dict[str, Any]]:
    """
    Construye props editoriales 2.5D en español para SH01, SH03, SH10, SH11 y SH13
    partiendo únicamente de hechos reales del titular/guión.
    """
    metrics = dict(story_metrics or extract_story_metrics(title, script, source, genre_label))
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", script or "") if s.strip()]
    first_sent = _clean_short(sentences[0] if sentences else title, 92)
    mid_sent = _clean_short(sentences[min(len(sentences) - 1, max(0, len(sentences) // 2))] if sentences else title, 92)
    last_sent = _clean_short(sentences[-1] if sentences else title, 140)

    g = (genre_label or "").upper()
    headline_short = _clean_short(title or "REPORTE DE ACTUALIDAD", 54).upper()
    source_upper = (source or "PRENSA OFICIAL").upper()[:28]

    geo_lines = []
    if metrics.get("origin"):
        o_name = metrics["origin"]["name"]
        if metrics.get("diversionDest"):
            geo_lines = [
                f"RUTA ORIGINAL: {o_name} → {metrics['plannedDest']['name']}",
                f"DESVÍO REGISTRADO HACIA {metrics['diversionDest']['name']}",
            ]
        elif metrics.get("plannedDest"):
            geo_lines = [
                f"CONEXIÓN: {o_name} → {metrics['plannedDest']['name']}",
                f"FUENTE: {source_upper}",
            ]
        else:
            geo_lines = [
                f"UBICACIÓN REPORTADA: {o_name}",
                f"FUENTE DIRECTA: {source_upper}",
            ]

    sh01_props: Dict[str, Any] = {
        "kicker": "CORREDOR AÉREO" if "AVIACION" in g else "UBICACIÓN DEL REPORTE",
        "headline": headline_short,
        "stampText": "DESVÍO EN RUTA" if metrics.get("diversionDest") else "REPORTE ACTIVO",
        "cardKicker": metrics.get("flightNumber") or "REGISTRO GEOGRÁFICO",
        "cardHeadline": _clean_short(metrics.get("flightNumber") or headline_short, 32).upper(),
        "cardLines": geo_lines or [_clean_short(first_sent, 44).upper(), f"FUENTE: {source_upper}"],
    }
    for gk in ("has_geo", "mapMode", "origin", "plannedDest", "diversionDest", "highlightCountries"):
        if gk in metrics:
            sh01_props[gk] = metrics[gk]

    hero_val = metrics.get("heroValue") or metrics.get("nodeSize") or metrics.get("cveSeverity") or metrics.get("flightNumber")
    raw_receipt = str(metrics.get("receiptQuote") or first_sent or headline_short).strip()
    raw_highlight = str(metrics.get("highlightPhrase") or "").strip()
    if not raw_highlight or raw_highlight.lower() not in raw_receipt.lower():
        r_words = raw_receipt.split()
        raw_highlight = " ".join(r_words[:min(5, len(r_words))]).strip(".,;:")

    sh03_props: Dict[str, Any] = {
        "has_receipt": True,
        "kicker": "EVIDENCIA DOCUMENTAL",
        "headline": _clean_short(headline_short, 54).upper(),
        "sourceName": source_upper,
        "publicationDate": "REGISTRO CONTRASTADO",
        "articleTitle": _clean_short(title or headline_short, 84),
        "receiptQuote": _clean_short(raw_receipt, 168),
        "highlightPhrase": raw_highlight,
        "keyMetricBadge": str(hero_val).upper()[:20] if hero_val else "",
        "bottomTakeaway": _clean_short(mid_sent or headline_short, 58).upper(),
    }

    if "CIBER" in g:
        diag_kind, c1t, c1d, s_lbl, s_cal, b_st = ("network", "VECTOR DE FALLO", "NODO VULNERABLE", "DEFENSA", "AISLAMIENTO DE RED", "CLAVE DIGITAL")
    elif "HARDWARE" in g or "IA" in g:
        diag_kind, c1t, c1d, s_lbl, s_cal, b_st = ("chip", "NÚCLEO DE SILICIO", "LÍMITE FÍSICO", "ARQUITECTURA", "OPTIMIZACIÓN DE FLUJO", "CLAVE TÉCNICA")
    elif "ESPACIO" in g:
        diag_kind, c1t, c1d, s_lbl, s_cal, b_st = ("spacecraft", "FASE CRÍTICA", "VENTANA ORBITAL", "CONTROL", "AJUSTE DE TRAYECTORIA", "CLAVE DE MISIÓN")
    elif "CATASTROF" in g:
        diag_kind, c1t, c1d, s_lbl, s_cal, b_st = ("seismic", "ZONA DE IMPACTO", "FENÓMENO ACTIVO", "RESPUESTA", "MEDIDA PREVENTIVA", "CLAVE DE PREVENCIÓN")
    else:
        diag_kind, c1t, c1d, s_lbl, s_cal, b_st = ("aircraft", "SISTEMA DE CABINA", "ALERTA PREVENTIVA", "RESPUESTA EN VUELO", "PROTOCOLO DE SEGURIDAD", "CLAVE OPERATIVA")

    sh10_props: Dict[str, Any] = {
        "kicker": "DECONSTRUCCIÓN TÉCNICA",
        "headline": "¿CÓMO SE PRODUCE ESTE MECANISMO?",
        "diagramKind": diag_kind,
        "calloutTitle": c1t,
        "calloutDetail": c1d,
        "secondaryLabel": s_lbl,
        "secondaryCallout": s_cal,
        "bottomStamp": b_st,
        "bottomTakeaway": _clean_short(mid_sent or "ACTUAR ANTES DE PERDER EL MARGEN", 54).upper(),
    }

    extracted_nums = metrics.get("extractedNumbers") or []
    has_quant = bool(metrics.get("hasQuantitativePair")) and len(extracted_nums) >= 2
    if has_quant:
        left_val = str(extracted_nums[0]).upper()[:24]
        right_val = str(extracted_nums[1]).upper()[:24]
        sh11_props: Dict[str, Any] = {
            "kicker": "CONTRASTE FÁCTICO",
            "headline": "DATOS VERIFICADOS DEL REPORTE",
            "mode": "comparison",
            "leftLabel": "PARÁMETRO BASE",
            "leftValue": left_val,
            "leftRatio": 44,
            "rightLabel": "MAGNITUD REPORTADA",
            "rightValue": right_val,
            "rightRatio": 88,
            "sourceStamp": f"VERIFICADO · {source_upper}",
            "bottomTakeaway": _clean_short(mid_sent or headline_short, 56).upper(),
        }
    else:
        sh11_props = {
            "kicker": "CONTRASTE FÁCTICO",
            "headline": "ESCENARIO PREVISTO VS. DECISIÓN REAL",
            "mode": "comparison",
            "leftLabel": "CONDICIÓN PREVISTA",
            "leftValue": _clean_short(metrics.get("plannedDest", {}).get("name") or "OPERACIÓN ESTÁNDAR", 24).upper(),
            "rightLabel": "HECHO REPORTADO",
            "rightValue": _clean_short(metrics.get("diversionDest", {}).get("name") or hero_val or "MANIOBRA CORRECTIVA", 24).upper(),
            "sourceStamp": f"VERIFICADO · {source_upper}",
            "bottomTakeaway": _clean_short(mid_sent or headline_short, 56).upper(),
        }

    sh13_props: Dict[str, Any] = {
        "kicker": "PRIMEROS PRINCIPIOS",
        "headline": "LO QUE DEJA ESTE CASO",
        "quote": last_sent if len(last_sent) >= 28 else "Cuando la complejidad sube, el verdadero margen de seguridad está en anticiparse al fallo.",
        "takeaway": "CRITERIO Y PREVENCIÓN ANTE LO IMPREVISTO",
        "sourceTag": source_upper,
    }

    return {
        "SH01": sh01_props,
        "SH03": sh03_props,
        "SH10": sh10_props,
        "SH11": sh11_props,
        "SH13": sh13_props,
    }


def build_story_aware_shots(
    style_prefix: str,
    is_aviation: bool = False,
    is_cyber: bool = False,
    is_ai: bool = False,
    is_space: bool = False,
    title: str = "",
    summary: str = "",
    script: str = "",
    genre_label: str = "",
    active_mode: str = "flow_primario",
    dynamic_visuals: Optional[Dict[str, Any]] = None,
    story_metrics: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Construye los 13 planos del storyboard anclados a la noticia real.
    Prioriza los prompts y gráficos generados por Gemini (`dynamic_visuals`) y usa
    respaldo determinista fiel a la historia (sin escenas recicladas de Florida/barcos).
    """
    is_full_flow = (active_mode == "flow_puro")
    ctx_text = f"{title}. {summary}"
    subj = _detect_story_subject(ctx_text, genre_label)
    title_clean = _clean_short(title or "actualidad técnica", 70)

    if is_aviation:
        aircraft = subj["aircraft"]
        calm_finale = (
            "Wide editorial chiaroscuro shot of coastal emergency rescue spotlights illuminating dark waves at dusk"
            if subj["has_crash_or_sea"]
            else f"Wide editorial chiaroscuro shot of {aircraft} taxiing calmly along an illuminated international airport runway at dusk after a safe landing"
        )
        climb_or_turn = (
            f"Dynamic editorial chiaroscuro tracking shot of {aircraft} banking smoothly through high-altitude clouds on a preventive diversion course, warm sunset rim light"
            if subj["is_diversion"] or not subj["has_crash_or_sea"]
            else f"Dynamic editorial chiaroscuro tracking shot of {aircraft} descending through dark storm clouds with bright wingtip beacons"
        )
        base_raw = [
            {"id": "SH01", "sec": "0-4s", "dur": 4.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Mapa Editorial 2.5D",
             "action": f"Mapa editorial 2.5D contextualizando el evento: {title_clean}.",
             "visual_en": f"Editorial 2.5D cartographic illustration highlighting the region and route of {title_clean}.",
             "fallback_en": "Editorial 2.5D dark archival world map with warm amber trajectory line."},
            {"id": "SH02", "sec": "4-9s", "dur": 5.0, "ia_dur": "5s", "render_mode": "flow", "type": "Entorno Inicial",
             "action": f"Vuelo de crucero inicial del {aircraft} relacionado con {title_clean}.",
             "visual_en": f"Tactile editorial documentary illustration of a {aircraft} cruising smoothly high above layered dusk clouds, warm amber directional light on fuselage, slow camera push-in.",
             "fallback_en": f"Editorial documentary view of a {aircraft} cruising smoothly above clouds at twilight."},
            {"id": "SH03", "sec": "9-14s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Recibo Documental 2.5D",
             "action": "Recorte editorial de la fuente oficial con resaltado de la prueba verificada.",
             "visual_en": f"Editorial 2.5D archival press receipt clipping highlighting verified evidence of {title_clean}.",
             "fallback_en": "Clean editorial archival document sheet with highlighted evidence quote."},
            {"id": "SH04", "sec": "14-18s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Tripulación en Cabina",
             "action": "Primer plano al comandante en cabina evaluando la situación con calma y foco.",
             "visual_en": f"Close-up editorial chiaroscuro illustration inside the flight deck of {aircraft}, commercial airline captain wearing aviation headset, warm amber panel glow on focused face, calm concentration.",
             "fallback_en": "Close-up editorial illustration of a commercial airline pilot focused inside an illuminated cockpit."},
            {"id": "SH05", "sec": "18-22s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Acción en Cabina",
             "action": "Manos ejecutando listas de verificación y ajustes en consola de vuelo.",
             "visual_en": "Close-up editorial illustration of pilot hands adjusting flight management switches and thrust levers on a dark matte aircraft pedestal under warm amber studio rim light.",
             "fallback_en": "Close-up editorial illustration of pilot hands adjusting cockpit flight controls."},
            {"id": "SH06", "sec": "22-26s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Macro Instrumentación",
             "action": "Macro a pantallas de cabina mostrando ruta y alerta preventiva.",
             "visual_en": "Extreme macro chiaroscuro shot of modern glass cockpit navigation displays showing subtle amber route deviation arcs and crisp instrument needles, shallow depth of field.",
             "fallback_en": "Macro shot of illuminated aircraft cockpit navigation instruments in dark chiaroscuro."},
            {"id": "SH07", "sec": "26-30s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Maniobra en Ruta",
             "action": "Aeronave cambiando de rumbo entre capas atmosféricas al atardecer.",
             "visual_en": climb_or_turn,
             "fallback_en": f"Editorial documentary tracking shot of a {aircraft} turning smoothly over twilight clouds."},
            {"id": "SH08", "sec": "30-34s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Detalle Estructural",
             "action": "Plano cercano al ala y motor en aproximación controlada.",
             "visual_en": f"Tight tracking illustration along the swept wing and turbofan engine of a {aircraft} slicing through golden dusk haze, subtle airframe texture, shallow depth of field.",
             "fallback_en": "Close-up editorial shot along a commercial airliner wing and engine above evening clouds."},
            {"id": "SH09", "sec": "34-38s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Control de Aproximación",
             "action": "Alineación final hacia aeropuerto alterno bajo luces de pista.",
             "visual_en": "Editorial chiaroscuro cockpit perspective over the pilot shoulder looking down at illuminated airport runway approach lights glowing warmly through evening mist.",
             "fallback_en": "Editorial view from cockpit looking toward illuminated runway lights at dusk."},
            {"id": "SH10", "sec": "38-44s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Diagrama Progresivo 2.5D",
             "action": "Croquis técnico 2.5D explicando el principio de seguridad detrás de la decisión.",
             "visual_en": "Editorial 2.5D progressive architectural sketch of an aircraft showing safety protocol.",
             "fallback_en": "Minimal dark archival technical sketch of an aircraft on paper cutout."},
            {"id": "SH11", "sec": "44-50s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Evidencia Documental 2.5D",
             "action": "Comparativa editorial entre el plan original y la resolución segura.",
             "visual_en": "Editorial 2.5D torn-paper evidence comparison sheet showing verified flight outcome.",
             "fallback_en": "Clean editorial torn-paper archival comparison note."},
            {"id": "SH12", "sec": "50-56s", "dur": 5.5, "ia_dur": "5s", "render_mode": "flow", "type": "Resolución en Tierra",
             "action": "Aterrizaje seguro y supervisión técnica en aeropuerto de destino.",
             "visual_en": calm_finale,
             "fallback_en": f"Wide editorial shot of a {aircraft} parked safely on an illuminated airport tarmac at dusk."},
            {"id": "SH13", "sec": "56-62.5s", "dur": 6.2, "ia_dur": "5s", "render_mode": "infographic", "type": "Cierre Documental 2.5D",
             "action": "Nota final de primeros principios sobre seguridad y criterio operativo.",
             "visual_en": "Editorial 2.5D documentary paper note summarizing the core safety lesson.",
             "fallback_en": "Minimal dark study desk lighting over archival paper note."},
        ]
    elif is_cyber:
        base_raw = [
            {"id": "SH01", "sec": "0-4s", "dur": 4.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Mapa Editorial 2.5D",
             "action": f"Mapa contextual de infraestructura digital afectada: {title_clean}.",
             "visual_en": "Editorial 2.5D dark cartographic map showing affected network regions.", "fallback_en": "Editorial 2.5D network map."},
            {"id": "SH02", "sec": "4-9s", "dur": 5.0, "ia_dur": "5s", "render_mode": "flow", "type": "Centro de Operaciones",
             "action": "Sala de servidores en penumbra con iluminación direccional ámbar y roja.",
             "visual_en": f"Tactile editorial illustration of a quiet high-density data center corridor related to {title_clean}, brushed dark steel racks, warm amber and subtle crimson LED reflections.",
             "fallback_en": "Editorial dark server room corridor with subtle warm and crimson indicator lights."},
            {"id": "SH03", "sec": "9-14s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Recibo Documental 2.5D",
             "action": "Recorte editorial de la fuente oficial con el vector o métrica verificada.",
             "visual_en": "Editorial 2.5D archival press receipt highlighting verified cyber evidence.", "fallback_en": "Clean editorial archival press receipt."},
            {"id": "SH04", "sec": "14-18s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Especialista Digital",
             "action": "Analista revisando registros de acceso bajo luz de escritorio.",
             "visual_en": "Close-up editorial illustration of a cybersecurity analyst in a dim studio, dark-framed glasses reflecting warm terminal traces, focused concentration.",
             "fallback_en": "Close-up editorial illustration of a security analyst reading monitor logs."},
            {"id": "SH05", "sec": "18-22s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Inspección de Código",
             "action": "Manos auditando paquetes y comandos de mitigación en consola.",
             "visual_en": "Close-up chiaroscuro shot of specialist hands inspecting network logs on a matte dark workstation keyboard under directional desk lamp.",
             "fallback_en": "Close-up of hands typing security commands on illuminated keyboard."},
            {"id": "SH06", "sec": "22-26s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Macro Conectores",
             "action": "Macro a enlaces de fibra óptica y puertos troncales.",
             "visual_en": "Extreme macro editorial shot of dark fiber-optic patch cables and brushed metal server ports catching a single warm spotlight.",
             "fallback_en": "Macro shot of fiber-optic server connectors under moody lighting."},
            {"id": "SH07", "sec": "26-30s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Alerta en Infraestructura",
             "action": "Pasillo de racks registrando anomalía de tráfico.",
             "visual_en": "Slow atmospheric tracking shot down a matte black server aisle as warm amber diagnostic lights pulse along rack blades.",
             "fallback_en": "Tracking shot down a dim server corridor with amber warning lights."},
            {"id": "SH08", "sec": "30-34s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Flujo Térmico y Cómputo",
             "action": "Detalle de turbinas de refrigeración y carga de procesamiento.",
             "visual_en": "Close-up chiaroscuro shot of matte aluminum server cooling fans spinning smoothly inside a dark data center bay.",
             "fallback_en": "Close-up of industrial server cooling fans under moody chiaroscuro lighting."},
            {"id": "SH09", "sec": "34-38s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Aislamiento Preventivo",
             "action": "Conmutación física de enlace para aislar el segmento comprometido.",
             "visual_en": "Close-up editorial shot of an engineer hand toggling a physical hardware isolation switch on a dark network rack.",
             "fallback_en": "Close-up of a hand switching a dark hardware control toggle."},
            {"id": "SH10", "sec": "38-44s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Diagrama Progresivo 2.5D",
             "action": "Esquema de topología de red mostrando el eslabón aislado.",
             "visual_en": "Editorial 2.5D network topology sketch on dark archival paper.", "fallback_en": "Editorial 2.5D network diagram."},
            {"id": "SH11", "sec": "44-50s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Evidencia Documental 2.5D",
             "action": "Contraste entre exposición inicial y protocolo de contención.",
             "visual_en": "Editorial 2.5D torn-paper contrast sheet.", "fallback_en": "Editorial archival contrast card."},
            {"id": "SH12", "sec": "50-56s", "dur": 5.5, "ia_dur": "5s", "render_mode": "flow", "type": "Estabilización",
             "action": "Centro de monitoreo retomando operación estable.",
             "visual_en": "Wide editorial chiaroscuro shot of a quiet network operations center returning to calm steady lighting after containment.",
             "fallback_en": "Wide editorial view of calm network operations room at night."},
            {"id": "SH13", "sec": "56-62.5s", "dur": 6.2, "ia_dur": "5s", "render_mode": "infographic", "type": "Cierre Documental 2.5D",
             "action": "Reflexión final sobre resiliencia digital.",
             "visual_en": "Editorial 2.5D closing paper note.", "fallback_en": "Minimal dark editorial desk with paper note."},
        ]
    elif is_ai:
        base_raw = [
            {"id": "SH01", "sec": "0-4s", "dur": 4.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Mapa Editorial 2.5D",
             "action": f"Contexto global de semiconductores e IA para: {title_clean}.",
             "visual_en": "Editorial 2.5D map of global silicon supply hubs.", "fallback_en": "Editorial 2.5D map."},
            {"id": "SH02", "sec": "4-9s", "dur": 5.0, "ia_dur": "5s", "render_mode": "flow", "type": "Laboratorio de Silicio",
             "action": "Sala limpia con luz dorada direccional y maquinaria de precisión.",
             "visual_en": f"Tactile editorial illustration of a semiconductor cleanroom and precision optical lithography chamber relevant to {title_clean}, warm golden rim light in deep shadow.",
             "fallback_en": "Editorial documentary illustration of a cleanroom laboratory with warm golden lighting."},
            {"id": "SH03", "sec": "9-14s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Recibo Documental 2.5D",
             "action": "Recorte editorial de la fuente oficial con el dato o cifra real del avance.",
             "visual_en": "Editorial 2.5D press receipt showing verified hardware evidence.", "fallback_en": "Clean editorial archival press receipt."},
            {"id": "SH04", "sec": "14-18s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Investigador",
             "action": "Ingeniero inspeccionando oblea de silicio con gafas protectoras claras.",
             "visual_en": "Close-up editorial illustration of a semiconductor researcher wearing crisp white lab coat and clear safety goggles, no face mask, focused eyes lit by warm instrument glow.",
             "fallback_en": "Close-up editorial illustration of hardware engineer with clear glasses inspecting silicon."},
            {"id": "SH05", "sec": "18-22s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Manejo de Precisión",
             "action": "Brazo mecánico transfiriendo oblea de silicio en cámara limpia.",
             "visual_en": "Close-up chiaroscuro shot of a precision robotic wafer handler delicately holding a reflective silicon disc under warm studio directional light.",
             "fallback_en": "Close-up editorial shot of precision robotic arm holding a silicon wafer."},
            {"id": "SH06", "sec": "22-26s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Macro Microarquitectura",
             "action": "Macro a circuitos grabados sobre silicio con reflejos cálidos.",
             "visual_en": "Extreme macro editorial illustration of intricate nanometer silicon circuit pathways catching warm amber and slate directional reflections.",
             "fallback_en": "Extreme macro shot of detailed microchip circuitry under directional studio light."},
            {"id": "SH07", "sec": "26-30s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Grabado Óptico",
             "action": "Óptica de precisión enfocando haz sobre sustrato.",
             "visual_en": "Atmospheric editorial close-up of high-precision optical mirrors inside an EUV lithography chamber projecting a subtle warm focal beam onto silicon.",
             "fallback_en": "Close-up editorial shot of precision optical mirrors in dark laboratory."},
            {"id": "SH08", "sec": "30-34s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Ensamblaje de Procesadores",
             "action": "Línea automatizada de empaquetado de chips.",
             "visual_en": "Slow tracking chiaroscuro shot along dark precision trays carrying finished microprocessor dies in an automated clean facility.",
             "fallback_en": "Tracking shot of precision microchips arranged on dark factory trays."},
            {"id": "SH09", "sec": "34-38s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Prueba en Banco",
             "action": "Mano conectando módulo de cómputo en banco de pruebas.",
             "visual_en": "Close-up editorial shot of an engineer hand seating a matte black processor module onto a test motherboard under warm desk lamp light.",
             "fallback_en": "Close-up of engineer hands placing a processor module on a test board."},
            {"id": "SH10", "sec": "38-44s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Diagrama Progresivo 2.5D",
             "action": "Croquis técnico de la arquitectura de silicio.",
             "visual_en": "Editorial 2.5D chip architecture sketch.", "fallback_en": "Editorial 2.5D technical chip diagram."},
            {"id": "SH11", "sec": "44-50s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Evidencia Documental 2.5D",
             "action": "Contraste editorial frente a la generación anterior.",
             "visual_en": "Editorial 2.5D comparison note.", "fallback_en": "Editorial archival contrast note."},
            {"id": "SH12", "sec": "50-56s", "dur": 5.5, "ia_dur": "5s", "render_mode": "flow", "type": "Escala Industrial",
             "action": "Vista abierta de centro de cómputo moderno en penumbra.",
             "visual_en": "Wide editorial chiaroscuro illustration of a sleek modern AI compute hall with warm directional architectural lighting and deep slate shadows.",
             "fallback_en": "Wide editorial view of modern high-tech compute hall in dim chiaroscuro."},
            {"id": "SH13", "sec": "56-62.5s", "dur": 6.2, "ia_dur": "5s", "render_mode": "infographic", "type": "Cierre Documental 2.5D",
             "action": "Reflexión final sobre el avance tecnológico.",
             "visual_en": "Editorial 2.5D closing paper note.", "fallback_en": "Minimal dark editorial paper note."},
        ]
    elif is_space:
        base_raw = [
            {"id": "SH01", "sec": "0-4s", "dur": 4.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Mapa Editorial 2.5D",
             "action": f"Ubicación y contexto de misión espacial: {title_clean}.",
             "visual_en": "Editorial 2.5D space launch site cartographic view.", "fallback_en": "Editorial 2.5D map."},
            {"id": "SH02", "sec": "4-9s", "dur": 5.0, "ia_dur": "5s", "render_mode": "flow", "type": "Vehículo en Órbita",
             "action": "Nave o módulo espacial sobre el horizonte terrestre.",
             "visual_en": f"Tactile editorial illustration of a metallic spacecraft orbiting softly above Earth's curved twilight horizon related to {title_clean}, warm golden rim light on solar foil.",
             "fallback_en": "Editorial documentary illustration of a spacecraft above Earth's horizon."},
            {"id": "SH03", "sec": "9-14s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Recibo Documental 2.5D",
             "action": "Recorte editorial de la fuente oficial con el hito verificado de la misión.",
             "visual_en": "Editorial 2.5D press receipt showing verified space telemetry.", "fallback_en": "Clean editorial archival press receipt."},
            {"id": "SH04", "sec": "14-18s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Control de Misión",
             "action": "Primer plano a director de vuelo observando trayectoria.",
             "visual_en": "Close-up editorial illustration of a space mission flight director wearing lightweight comms headset in a dim room, warm screen light on focused eyes.",
             "fallback_en": "Close-up editorial illustration of mission controller in dim control room."},
            {"id": "SH05", "sec": "18-22s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Secuencia de Mando",
             "action": "Manos operando consola de seguimiento orbital.",
             "visual_en": "Close-up chiaroscuro shot of operator hands adjusting precision switches on a matte aerospace telemetry console under warm desk illumination.",
             "fallback_en": "Close-up of hands operating aerospace telemetry console."},
            {"id": "SH06", "sec": "22-26s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Macro Instrumento",
             "action": "Macro a sensor óptico o tobera de maniobra en vacío.",
             "visual_en": "Extreme macro editorial shot of brushed titanium spacecraft attitude thrusters and golden thermal foil catching warm solar light in deep space.",
             "fallback_en": "Macro shot of metallic spacecraft thruster against deep dark space."},
            {"id": "SH07", "sec": "26-30s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Maniobra Orbital",
             "action": "Impulso controlado iluminando el casco metálico.",
             "visual_en": "Dynamic editorial chiaroscuro shot of spacecraft thrusters firing a soft luminous exhaust plume in cosmic darkness, slow camera drift.",
             "fallback_en": "Editorial shot of rocket stage firing gently in dark orbital space."},
            {"id": "SH08", "sec": "30-34s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Despliegue Estructural",
             "action": "Paneles solares o instrumentos desplegándose con precisión.",
             "visual_en": "Close-up editorial illustration of golden multi-junction solar panels unfolding calmly against a subtle starry velvet backdrop.",
             "fallback_en": "Close-up of satellite golden solar panels unfolding in space."},
            {"id": "SH09", "sec": "34-38s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Confirmación en Tierra",
             "action": "Antenas de espacio profundo captando la señal.",
             "visual_en": "Editorial twilight illustration of a large deep-space radio dish antenna pointing skyward under dusk clouds with warm ground spotlights.",
             "fallback_en": "Editorial shot of large radio telescope dish at twilight."},
            {"id": "SH10", "sec": "38-44s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Diagrama Progresivo 2.5D",
             "action": "Croquis técnico 2.5D del vehículo o instrumento.",
             "visual_en": "Editorial 2.5D spacecraft blueprint sketch.", "fallback_en": "Editorial 2.5D spacecraft technical diagram."},
            {"id": "SH11", "sec": "44-50s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Evidencia Documental 2.5D",
             "action": "Contraste factual de la misión reportada.",
             "visual_en": "Editorial 2.5D comparison sheet.", "fallback_en": "Editorial archival comparison sheet."},
            {"id": "SH12", "sec": "50-56s", "dur": 5.5, "ia_dur": "5s", "render_mode": "flow", "type": "Horizonte Cósmico",
             "action": "Vista amplia de la nave en ruta estable.",
             "visual_en": "Wide tactile editorial illustration of the spacecraft gliding steadily across deep slate cosmos toward a softly lit planetary limb.",
             "fallback_en": "Wide editorial view of spacecraft gliding smoothly in deep space."},
            {"id": "SH13", "sec": "56-62.5s", "dur": 6.2, "ia_dur": "5s", "render_mode": "infographic", "type": "Cierre Documental 2.5D",
             "action": "Reflexión final de primeros principios.",
             "visual_en": "Editorial 2.5D closing paper note.", "fallback_en": "Minimal dark editorial paper note."},
        ]
    else:
        base_raw = [
            {"id": "SH01", "sec": "0-4s", "dur": 4.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Mapa Editorial 2.5D",
             "action": f"Contexto y ubicación del evento: {title_clean}.",
             "visual_en": "Editorial 2.5D regional map highlighting the event.", "fallback_en": "Editorial 2.5D map."},
            {"id": "SH02", "sec": "4-9s", "dur": 5.0, "ia_dur": "5s", "render_mode": "flow", "type": "Escena de Apertura",
             "action": f"Plano atmosférico del entorno de la noticia: {title_clean}.",
             "visual_en": f"Tactile editorial documentary illustration establishing the real setting of '{title_clean}', directional warm twilight rim light and deep carbon shadows.",
             "fallback_en": "Editorial chiaroscuro establishing shot of modern infrastructure at dusk."},
            {"id": "SH03", "sec": "9-14s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Recibo Documental 2.5D",
             "action": "Recorte editorial de la fuente oficial con la prueba verificada del reporte.",
             "visual_en": "Editorial 2.5D archival press receipt.", "fallback_en": "Clean editorial archival press receipt."},
            {"id": "SH04", "sec": "14-18s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Especialista",
             "action": "Primer plano sobrio a especialista evaluando reportes.",
             "visual_en": "Close-up editorial illustration of a technical specialist studying printed charts and instruments under warm desk lamp light in deep shadow.",
             "fallback_en": "Close-up editorial illustration of a specialist reading technical instruments."},
            {"id": "SH05", "sec": "18-22s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Acción de Control",
             "action": "Manos operando instrumentos de medición y registro.",
             "visual_en": "Close-up chiaroscuro shot of hands adjusting precision instruments on a matte technical console under directional studio lighting.",
             "fallback_en": "Close-up of hands adjusting precision instruments on a console."},
            {"id": "SH06", "sec": "22-26s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Macro Evidencia",
             "action": "Detalle macro al indicador o mecanismo físico clave.",
             "visual_en": "Extreme macro editorial shot of brushed steel measurement dials and warning markers illuminated by a single warm amber rim light.",
             "fallback_en": "Macro shot of precision mechanical dials under warm directional light."},
            {"id": "SH07", "sec": "26-30s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Escena Central",
             "action": "Visualización atmosférica del fenómeno principal.",
             "visual_en": f"Dynamic editorial documentary illustration depicting the central event of '{title_clean}', moody volumetric haze and crisp directional rim light.",
             "fallback_en": "Dynamic editorial chiaroscuro scene with atmospheric lighting."},
            {"id": "SH08", "sec": "30-34s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Dinámica Física",
             "action": "Detalle de fuerzas físicas o respuesta en terreno.",
             "visual_en": "Close-up editorial illustration capturing subtle physical motion, layered matte textures and dramatic shadow depth.",
             "fallback_en": "Editorial physical detail shot with textured chiaroscuro lighting."},
            {"id": "SH09", "sec": "34-38s", "dur": 4.0, "ia_dur": "5s", "render_mode": "flow", "type": "Respuesta Técnica",
             "action": "Activación de protocolo preventivo o monitoreo.",
             "visual_en": "Close-up editorial shot inside a calm operations room as an operator logs a safety protocol check on a matte console.",
             "fallback_en": "Close-up of operator activating safety protocol on console."},
            {"id": "SH10", "sec": "38-44s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Diagrama Progresivo 2.5D",
             "action": "Esquema técnico 2.5D explicando la causa del suceso.",
             "visual_en": "Editorial 2.5D progressive mechanism sketch.", "fallback_en": "Editorial 2.5D diagram."},
            {"id": "SH11", "sec": "44-50s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic", "type": "Evidencia Documental 2.5D",
             "action": "Contraste factual entre condiciones y desenlace.",
             "visual_en": "Editorial 2.5D contrast sheet.", "fallback_en": "Editorial archival contrast sheet."},
            {"id": "SH12", "sec": "50-56s", "dur": 5.5, "ia_dur": "5s", "render_mode": "flow", "type": "Panorama Posterior",
             "action": "Vista general serena verificando estabilización.",
             "visual_en": "Wide editorial chiaroscuro establishing view of calm city infrastructure under soft twilight haze.",
             "fallback_en": "Wide editorial view of quiet modern infrastructure at twilight."},
            {"id": "SH13", "sec": "56-62.5s", "dur": 6.2, "ia_dur": "5s", "render_mode": "infographic", "type": "Cierre Documental 2.5D",
             "action": "Nota final documental por primeros principios.",
             "visual_en": "Editorial 2.5D closing paper note.", "fallback_en": "Minimal dark editorial paper note."},
        ]

    # Mezclar mejoras dinámicas generadas por Gemini cuando estén disponibles
    dyn_flow = (dynamic_visuals or {}).get("flow_shots") or {}
    dyn_ed = (dynamic_visuals or {}).get("editorial_graphics") or {}
    default_ed = build_default_editorial_graphics(
        title=title,
        script=script,
        source=(story_metrics or {}).get("sourceTag", "").replace("FUENTE:", "").strip() or "PRENSA OFICIAL",
        genre_label=genre_label,
        story_metrics=story_metrics,
    )

    shots: List[Dict[str, Any]] = []
    for s in base_raw:
        sid = s["id"]
        mode = "flow" if is_full_flow else s.get("render_mode", "flow")
        action = s["action"]
        visual_en = s["visual_en"]
        fallback_en = s["fallback_en"]

        if sid in dyn_flow and isinstance(dyn_flow[sid], dict):
            ov = dyn_flow[sid]
            action = str(ov.get("action") or action).strip()
            visual_en = str(ov.get("visual_en") or visual_en).strip()
            fallback_en = str(ov.get("fallback_en") or fallback_en).strip()

        item: Dict[str, Any] = {
            "id": sid,
            "sec": s["sec"],
            "dur": s["dur"],
            "ia_dur": s["ia_dur"],
            "render_mode": mode,
            "type": s["type"],
            "action": action,
            "prompt": style_prefix + visual_en,
            "fallback_prompt": style_prefix + fallback_en,
        }
        if mode == "infographic":
            merged_props = dict(story_metrics or {})
            merged_props.update(default_ed.get(sid, {}))
            if sid in dyn_ed and isinstance(dyn_ed[sid], dict):
                for k, v in dyn_ed[sid].items():
                    if v not in (None, "", [], {}):
                        merged_props[k] = v
            item["remotion_props"] = merged_props

        shots.append(item)
    return shots


STYLIZED_3D_NPC_STYLE_PREFIX = (
    "Vertical 9:16, high-end stylized 3D educational animation in the style of Zack D. Films and modern Pixar-Unreal Engine 5 diorama cinema, "
    "ultra-clean smooth 3D geometry with soft subsurface scattering, vivid studio global illumination and dramatic volumetric rim lighting, "
    "expressive stylized 3D test-subject NPC character (smooth matte-porcelain stylized human figure with expressive eyes, clean athletic explorer suit adapting to the scenario, clear silhouette), "
    "fantastical 3D environment and anatomical or mechanical cross-section cutaway view, smooth cinematic camera dolly and orbital motion, "
    "shallow depth of field, no clutter, no HUD boxes, no on-screen text overlays, no watermarks. "
)


def is_edutainment_3d_mode(item_or_genre: Any = None, genre_label: str = "") -> bool:
    """Detecta si el episodio pertenece al modo Edutainment 3D con NPC animado y edición limpia."""
    if isinstance(item_or_genre, dict):
        if str(item_or_genre.get("content_mode") or "").lower() == "edutainment_3d_npc":
            return True
        g_raw = str(item_or_genre.get("pillar") or item_or_genre.get("genre") or "")
    else:
        g_raw = str(item_or_genre or "")
    combined = f"{g_raw} {genre_label}".upper()
    return any(tag in combined for tag in ("E1_", "E2_", "E3_", "E4_", "EDUTAINMENT", "CIENCIA_CUERPO", "HISTORIA_SUPERVIVENCIA", "INGENIERIA_MENTE", "ESPACIO_PARADOJAS"))


def _resolve_world_kind_for_edutainment(genre_label: str, news: Optional[Dict[str, Any]] = None) -> str:
    if isinstance(news, dict) and news.get("world_kind"):
        return str(news["world_kind"])
    g = (genre_label or "").upper()
    if "E2" in g or "HISTORIA" in g:
        return "history_arena"
    if "E3" in g or "INGENIERIA" in g or "MENTE" in g:
        return "machine_core"
    if "E4" in g or "ESPACIO" in g or "PARADOJA" in g:
        return "cosmos_planet"
    return "bio_cutaway"


def build_edutainment_3d_shots(
    style_prefix: str = STYLIZED_3D_NPC_STYLE_PREFIX,
    title: str = "",
    summary: str = "",
    script: str = "",
    genre_label: str = "E1_CIENCIA_CUERPO",
    active_mode: str = "flow_primario",
    dynamic_visuals: Optional[Dict[str, Any]] = None,
    story_metrics: Optional[Dict[str, Any]] = None,
    news_item: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Construye los 13 planos en modo Clean 3D Cinema (Estilizado Fantástico 3D con NPC animado):
    - En `flow_primario`: 9 Planos Cinemáticos 3D en Google Flow (incluyendo SH01 Gancho 3D en t=0.0s)
      + 4 Escenas 3D de Corte Interno / Escala nativas en Remotion (`Edutainment3DNpcStage`, 0 créditos, cero cajas de papel).
    - En `flow_puro`: 13 Planos 100% Cinemáticos 3D en Google Flow.
    """
    is_full_flow = (active_mode == "flow_puro")
    prefix = (style_prefix or STYLIZED_3D_NPC_STYLE_PREFIX).strip()
    if not prefix.endswith("."):
        prefix += "."
    prefix += " "

    ni = news_item or {}
    world_kind = _resolve_world_kind_for_edutainment(genre_label, ni)
    npc_suit = str(ni.get("npc_suit") or "sleek cobalt-and-white scientific test explorer suit")
    npc_scenario = str(
        ni.get("npc_scenario_en")
        or f"expressive stylized 3D NPC character in {npc_suit} experiencing '{title}' inside a fantastical 3D cutaway environment"
    )
    title_clean = _clean_short(title or "fenómeno extremo verificado", 72)
    metrics = dict(story_metrics or {})
    vis_style = str(metrics.get("visualStyle") or ni.get("visual_style") or "").lower().strip()
    is_blocky_scholar = vis_style == "blocky_scholar_cinema"
    brick_plaque = str(metrics.get("brickPlaque") or ni.get("brick_plaque") or "").strip()[:24]
    extracted_nums = list(metrics.get("extractedNumbers") or ni.get("extracted_numbers") or [])
    m_primary = str(extracted_nums[0]).upper()[:22] if len(extracted_nums) >= 1 else str(metrics.get("heroValue") or "").upper()[:22]
    m_secondary = str(extracted_nums[1]).upper()[:22] if len(extracted_nums) >= 2 else ""
    source_badge = str(ni.get("verification_badge") or metrics.get("sourceTag") or "✓ DATO VERIFICADO").upper()[:36]

    base_3d = [
        {
            "id": "SH01", "sec": "0-3.5s", "dur": 3.5, "ia_dur": "5s", "render_mode": "flow",
            "type": "Gancho 3D Inmediato (NPC)",
            "scene_variant": "hook_danger",
            "action": f"Gancho visual inmediato en t=0s: el NPC 3D entra de lleno al escenario extremo de '{title_clean}'.",
            "visual_en": f"Immediate dramatic opening shot: {npc_scenario}, expressive wide-eyed reaction, dynamic 3D camera push-in, vivid volumetric lighting.",
            "fallback_en": f"Stylized 3D explorer NPC in {npc_suit} standing at the center of a dramatic glowing 3D simulation arena, fast cinematic dolly-in.",
        },
        {
            "id": "SH02", "sec": "3.5-8s", "dur": 4.5, "ia_dur": "5s", "render_mode": "flow",
            "type": "Escenario Fantástico 3D",
            "scene_variant": "world_orbit",
            "action": f"Plano general 3D revelando la escala colosal del entorno alrededor del NPC.",
            "visual_en": f"Wide sweeping 3D orbital camera around the stylized 3D NPC in {npc_suit} inside a colossal fantastical 3D environment illustrating '{title_clean}', glowing depth fog and clean Unreal Engine 5 lighting.",
            "fallback_en": f"Wide stylized 3D diorama view of explorer NPC surrounded by monumental glowing 3D structures and atmospheric light shafts.",
        },
        {
            "id": "SH03", "sec": "8-13s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic",
            "type": "Corte Transversal 3D (Escáner)",
            "scene_variant": "cutaway_scan",
            "action": "Corte transversal 3D limpio mostrando el primer impacto físico sobre el NPC.",
            "visual_en": f"Clean stylized 3D cross-section cutaway of {npc_scenario}, glowing internal scan plane revealing internal structure.",
            "fallback_en": "Clean 3D cross-section cutaway diagram of stylized human figure with glowing scan rings.",
            "floating_metric": m_primary,
            "floating_label": "MAGNITUD REAL MEDIDA" if m_primary else "",
        },
        {
            "id": "SH04", "sec": "13-17.5s", "dur": 4.5, "ia_dur": "5s", "render_mode": "flow",
            "type": "Reacción Física del NPC 3D",
            "scene_variant": "npc_closeup",
            "action": "Plano medio-corto al NPC 3D sintiendo el cambio de fuerzas, presión o temperatura.",
            "visual_en": f"Medium close-up stylized 3D animation of the expressive NPC in {npc_suit} reacting physically as shockwaves, particles or thermal gradients build around them in '{title_clean}'.",
            "fallback_en": f"Medium close-up of expressive stylized 3D NPC reacting to glowing physical force waves in studio lighting.",
        },
        {
            "id": "SH05", "sec": "17.5-22s", "dur": 4.5, "ia_dur": "5s", "render_mode": "flow",
            "type": "Viaje al Interior 3D",
            "scene_variant": "macro_dive",
            "action": "La cámara 3D atraviesa la superficie hacia el interior microscópico o estructural.",
            "visual_en": f"Seamless 3D macro camera dive passing from the stylized 3D NPC into a giant luminous internal cutaway world representing the mechanism of '{title_clean}', vivid depth of field.",
            "fallback_en": "Seamless 3D macro camera flying into a glowing translucent anatomical and physical cross-section cavern.",
        },
        {
            "id": "SH06", "sec": "22-26.5s", "dur": 4.5, "ia_dur": "5s", "render_mode": "flow",
            "type": " Analogía Visual 3D con NPC",
            "scene_variant": "analogy_action",
            "action": "El NPC 3D interactúa a escala miniatura con el mecanismo físico para hacerlo intuitivo.",
            "visual_en": f"Miniature stylized 3D NPC in {npc_suit} standing next to giant animated 3D physical components demonstrating the exact real-world analogy of '{title_clean}', Pixar-clean lighting.",
            "fallback_en": f"Miniature stylized 3D NPC standing beside giant clean 3D physics objects demonstrating force and pressure.",
        },
        {
            "id": "SH07", "sec": "26.5-31.5s", "dur": 5.0, "ia_dur": "5s", "render_mode": "flow",
            "type": "Escalada Crítica 3D",
            "scene_variant": "critical_escalation",
            "action": "El entorno 3D alcanza su punto crítico alrededor del personaje.",
            "visual_en": f"High-tension stylized 3D cinema shot: {npc_scenario} reaching peak physical intensity, glowing rim highlights, volumetric particles in slow motion.",
            "fallback_en": "Dramatic slow-motion 3D diorama shot of stylized NPC braced against intense glowing energy and pressure rings.",
        },
        {
            "id": "SH08", "sec": "31.5-36s", "dur": 4.5, "ia_dur": "5s", "render_mode": "flow",
            "type": "Detalle Microscópico / Interno 3D",
            "scene_variant": "micro_detail",
            "action": "Macro 3D cristalino a células, moléculas, ondas o engranajes en acción.",
            "visual_en": f"Ultra-clean 3D macro cutaway view of glowing internal cells, molecules or mechanical parts reacting during '{title_clean}', subsurface scattering and crisp lighting.",
            "fallback_en": "Ultra-clean 3D macro animation of glowing translucent biological and physical structures under studio rim light.",
        },
        {
            "id": "SH09", "sec": "36-41s", "dur": 5.0, "ia_dur": "5s", "render_mode": "flow",
            "type": "Giro Científico 3D (Music Drop)",
            "scene_variant": "twist_reveal",
            "action": "Revelación visual 3D contra-intuitiva sincronizada con el Music Drop.",
            "visual_en": f"Stunning 3D visual twist reveal: camera freezes and orbits 180 degrees around the stylized 3D NPC in {npc_suit} exposing the hidden scientific reason behind '{title_clean}'.",
            "fallback_en": "Bullet-time 180-degree 3D camera orbit around stylized NPC frozen mid-action with glowing cross-section aura.",
        },
        {
            "id": "SH10", "sec": "41-46.5s", "dur": 5.5, "ia_dur": "5s", "render_mode": "infographic",
            "type": "Núcleo del Mecanismo 3D",
            "scene_variant": "mechanism_core",
            "action": "Simulación 3D limpia del principio físico que explica el giro.",
            "visual_en": "Clean 3D simulation of the core physical mechanism with animated force vectors.",
            "fallback_en": "Stylized 3D simulation core with glowing force rings.",
            "floating_metric": m_secondary or m_primary,
            "floating_label": "MECANISMO VERIFICADO" if (m_secondary or m_primary) else "",
        },
        {
            "id": "SH11", "sec": "46.5-51.5s", "dur": 5.0, "ia_dur": "5s", "render_mode": "infographic",
            "type": "Escala Comparativa 3D",
            "scene_variant": "scale_compare",
            "action": "Comparación visual limpia de escala con el NPC 3D en escena.",
            "visual_en": "3D scale comparison stage with stylized NPC standing beside monumental phenomenon.",
            "fallback_en": "Clean 3D scale arena with stylized NPC silhouette.",
            "floating_metric": m_secondary if (m_secondary and m_secondary != m_primary) else "",
            "floating_label": source_badge,
        },
        {
            "id": "SH12", "sec": "51.5-57s", "dur": 5.5, "ia_dur": "5s", "render_mode": "flow",
            "type": "Desenlace del NPC 3D",
            "scene_variant": "resolution_wide",
            "action": "Desenlace físico real del fenómeno con el NPC 3D en plano abierto.",
            "visual_en": f"Cinematic stylized 3D aftermath shot of the NPC in {npc_suit} as the physical phenomenon of '{title_clean}' resolves under calm dramatic volumetric light.",
            "fallback_en": f"Wide stylized 3D shot of explorer NPC in {npc_suit} looking across the luminous 3D diorama horizon.",
        },
        {
            "id": "SH13", "sec": "57-62.5s", "dur": 5.5, "ia_dur": "5s", "render_mode": "infographic",
            "type": "Cierre 3D en Loop Limpio",
            "scene_variant": "loop_outro",
            "action": "Cámara 3D retrocediendo suavemente cerrando el bucle visual sin tarjetas invasivas.",
            "visual_en": "Slow 3D pullback camera from stylized NPC in luminous cosmic studio space.",
            "fallback_en": "Clean 3D pullback finale with stylized NPC silhouette.",
            "floating_metric": "",
            "floating_label": source_badge,
        },
    ]

    dyn_flow = (dynamic_visuals or {}).get("flow_shots") or {}
    dyn_3d = (dynamic_visuals or {}).get("clean_3d_stages") or {}

    shots: List[Dict[str, Any]] = []
    total_base = len(base_3d)
    for idx, s in enumerate(base_3d):
        sid = s["id"]
        mode = "flow" if is_full_flow else ("remotion" if is_blocky_scholar else s["render_mode"])
        action = s["action"]
        visual_en = s["visual_en"]
        fallback_en = s["fallback_en"]
        f_metric = str(s.get("floating_metric") or "")
        f_label = str(s.get("floating_label") or "")

        if sid in dyn_flow and isinstance(dyn_flow[sid], dict):
            ov = dyn_flow[sid]
            action = str(ov.get("action") or action).strip()
            visual_en = str(ov.get("visual_en") or visual_en).strip()
            fallback_en = str(ov.get("fallback_en") or fallback_en).strip()

        if sid in dyn_3d and isinstance(dyn_3d[sid], dict):
            st_ov = dyn_3d[sid]
            if st_ov.get("floatingMetric") is not None:
                f_metric = str(st_ov.get("floatingMetric") or "").strip()[:22]
            if st_ov.get("floatingLabel") is not None:
                f_label = str(st_ov.get("floatingLabel") or "").strip()[:36]

        if is_blocky_scholar and not is_full_flow:
            stage_props = infer_blocky_scholar_stage_props(
                beat_text=action or title,
                beat_idx=idx,
                total_beats=total_base,
                genre=genre_label,
                title=title,
                brick_plaque=brick_plaque,
                music_drop=(sid == "SH09"),
            )
            stage_props["shotId"] = sid
            remotion_comp = "BlockyScholarStage"
        else:
            stage_props = {
                "shotId": sid,
                "worldKind": world_kind,
                "sceneVariant": s["scene_variant"],
                "floatingMetric": f_metric,
                "floatingLabel": f_label,
                "verificationBadge": source_badge,
            }
            remotion_comp = "Edutainment3DNpcStage"

        item: Dict[str, Any] = {
            "id": sid,
            "sec": s["sec"],
            "dur": s["dur"],
            "ia_dur": s["ia_dur"],
            "render_mode": mode,
            "type": s["type"],
            "scene_variant": s["scene_variant"],
            "world_kind": world_kind,
            "action": action,
            "prompt": prefix + visual_en,
            "fallback_prompt": prefix + fallback_en,
            "remotion_composition": remotion_comp,
            "remotion_props": stage_props,
        }
        shots.append(item)
    return shots


SPOKEN_SPANISH_METRIC_PATTERNS: List[Tuple[str, str]] = [
    (r"\bdoscient[ao]s\s+sesenta\s+y\s+cuatro\s+horas\b", "🕒 264 HORAS"),
    (r"\bonce\s+d[ií]as\b", "📅 11 DÍAS SIN DORMIR"),
    (r"\bcuarenta\s+y\s+ocho\s+horas\b", "🕒 48 HORAS"),
    (r"\bsetenta\s+y\s+dos\s+horas\b", "🕒 72 HORAS"),
    (r"\bcatorce\s+horas\b", "😴 14 HORAS DE SUEÑO"),
    (r"\btreinta\s+mil\s+grados\b", "🌡️ 30,000 °C"),
    (r"\btrescientos\s+millones\b", "⚡ 300 MILLONES V"),
    (r"\btreinta\s+mil\s+amperios\b", "⚡ 30,000 AMPERIOS"),
    (r"\bmil\s+quinientos\s+metros\b", "📏 1,500 METROS"),
    (r"\bcinco\s+veces\s+m[aá]s\s+caliente\b", "☀️ 5X EL SOL"),
    (r"\b(?:noventa\s+por\s+ciento|nueve\s+de\s+cada\s+diez)\b", "🛡️ 9 DE 10 VIVEN"),
    (r"\bveinticuatro\s+veces\b", "💥 PRESIÓN X24"),
    (r"\bciento\s+sesenta\s+kil[oó]metros\b", "💨 160 KM/H"),
    (r"\btreinta\s+y\s+siete\s+grados\b", "🌡️ 37 °C NORMAL"),
    (r"\btreinta\s+y\s+cinco\s+grados\b", "❄️ BAJO 35 °C"),
    (r"\bveintiocho\s+grados\b", "🥶 BAJO 28 °C"),
    (r"\bcuarenta\s+y\s+cinco\s+minutos\b", "⏱️ 45 MINUTOS"),
]


def extract_beat_locked_metric(beat_text: str) -> str:
    """
    Extrae ÚNICAMENTE la cifra mencionada literalmente dentro de `beat_text`
    (ya sea escrita en palabras habladas o dígitos) para garantizar 0.000s de desfase voz-pantalla.
    """
    low = (beat_text or "").lower()
    for pat, label in SPOKEN_SPANISH_METRIC_PATTERNS:
        if re.search(pat, low):
            return label
    m_num = re.search(
        r"\b(\d+(?:[.,]\d+)?\s*(?:°C|grados|horas|d[ií]as|minutos|segundos|milisegundos|metros|kil[oó]metros|bares|dB|%|veces|millones))\b",
        beat_text or "",
        flags=re.IGNORECASE,
    )
    if m_num:
        return m_num.group(1).upper()[:24]
    return ""


def _theme_world_pool(genre: str, title_low: str) -> List[str]:
    """Devuelve el abanico de escenarios 3D contextuales para rotar locaciones sin repetir fondos."""
    g_up = (genre or "").upper()
    if "E4" in g_up or any(k in title_low for k in ("espacio", "planeta", "luna", "agujero", "sol", "órbita")):
        return [
            "cosmic_arena",
            "pastel_lab",
            "university_campus",
            "storm_peak",
            "deep_ocean",
            "night_dream",
        ]
    if any(k in title_low for k in ("océano", "abisal", "mar", "submarin", "presión")):
        return [
            "deep_ocean",
            "pastel_lab",
            "storm_peak",
            "university_campus",
            "hospital_clinic",
            "sunny_town",
        ]
    if any(k in title_low for k in ("dormir", "sueño", "duermes", "caes", "insomnio", "cerebro")):
        return [
            "university_campus",
            "cozy_bedroom",
            "hospital_clinic",
            "night_dream",
            "kitchen_diner",
            "pastel_lab",
            "brick_alley",
            "sunny_town",
        ]
    if "E2" in g_up or any(k in title_low for k in ("historia", "caso", "misterio", "supervivencia", "frío", "rayo")):
        return [
            "storm_peak",
            "brick_alley",
            "university_campus",
            "hospital_clinic",
            "sunny_town",
            "pastel_lab",
            "cozy_bedroom",
        ]
    return [
        "sunny_town",
        "hospital_clinic",
        "pastel_lab",
        "university_campus",
        "kitchen_diner",
        "cozy_bedroom",
        "brick_alley",
        "storm_peak",
    ]


def infer_blocky_scholar_stage_props(
    beat_text: str,
    beat_idx: int,
    total_beats: int,
    genre: str = "E1_CIENCIA_CUERPO",
    title: str = "",
    brick_plaque: str = "",
    punch_in: bool = False,
    music_drop: bool = False,
) -> Dict[str, Any]:
    """
    Bloqueo Semántico 1:1 (`Beat-to-Context & Multi-Camera Lock`):
    Traduce cada oración hablada (`beat_text`) en la locación arquitectónica 3D exacta,
    acción del protagonista Toy-Brick, emoción facial, utilería contextual, maqueta @shirusekaii
    diferenciada y ángulo cinematográfico.
    """
    low = f"{beat_text or ''}".lower()
    title_low = f"{title or ''}".lower()
    g_up = (genre or "").upper()
    pool = _theme_world_pool(genre, title_low)

    # 1. Traje temático según pilar o contexto del beat
    if "E4" in g_up or any(k in title_low for k in ("espacio", "planeta", "luna", "agujero", "sol")):
        costume = "astronaut"
    elif any(k in low for k in ("laboratorio", "científico", "experimento", "universidad", "stanford", "harvard", "estudio")):
        costume = "scientist" if "laboratorio" in low or "científico" in low else "investigator"
    elif any(k in title_low for k in ("dormir", "sueño", "duermes", "caes")):
        costume = "sleep_subject"
    elif "E3" in g_up:
        costume = "scientist"
    else:
        costume = "investigator"

    world_kind = pool[beat_idx % len(pool)]
    cutaway_backdrop = (["lab", "night", "clinic", "town"])[beat_idx % 4]
    emotion = "curious"
    action = "hero_present"
    camera_move = "hero_push"
    prop_kind = "none"
    cutaway_kind = "none"
    floor_clutter = "none"
    sky_callout = ""
    drama_level = "intrigue"
    hallucination_mode = False
    blush = False
    sweat_drop = False
    lightning_flash = False
    crowd_count = 1

    # Curva medida de tensión dramática por posición y contenido (sin exagerar: clímax reservado a gancho/revelación)
    if music_drop:
        drama_level = "climax"
    elif beat_idx == total_beats - 1:
        drama_level = "calm"
    elif any(
        k in low
        for k in (
            "pesadilla", "monstruo", "alucinac", "peligro", "apagan por la fuerza",
            "intoxican", "rayo", "colapso", "muere", "emergencia", "de golpe",
        )
    ):
        drama_level = "tension"
    elif any(
        k in low
        for k in (
            "descubr", "secreto", "por qué pasa", "lo más loco", "increíble",
            "experimento", "bajo la", "misterio",
        )
    ):
        drama_level = "intrigue"
    else:
        drama_level = "calm" if beat_idx > int(total_beats * 0.82) else "intrigue"

    # 2. Detección estricta de maqueta abierta (SOLO cuando explica explícitamente un mecanismo interno)
    is_wash_cutaway = any(
        k in low for k in ("manguera", "limpieza", "barrer", "basura tóxica", "lavar", "glinfático", "desechos")
    )
    is_eye_cutaway = any(
        k in low for k in ("ojos ya no obedecen", "microsueño", "duerme de pie", "párpados", "visión borrosa")
    )
    is_neural_cutaway = any(
        k in low for k in ("sinapsis", "de uno en uno", "apagarse solas", "impulsos", "señal eléctrica", "red neuronal")
    )
    is_burger_cutaway = any(
        k in low for k in ("capas", "hamburguesa", "mucosa", "bicarbonato", "renueva")
    )
    is_piston_cutaway = any(
        k in low for k in ("presión", "estornud", "pulmones", "tímpano", "aplasta", "compresión")
    )
    is_heart_cutaway = any(
        k in low for k in ("escudo", "barrera", "ácido", "válvula", "corazón por dentro")
    )
    is_brain_open_cutaway = any(
        k in low for k in ("abrimos la cabeza", "juguete de bloques", "por dentro", "focos", "luces", "apagan por la fuerza", "intoxican")
    )

    is_cutaway_phrase = (
        is_wash_cutaway
        or is_eye_cutaway
        or is_neural_cutaway
        or is_burger_cutaway
        or is_piston_cutaway
        or is_heart_cutaway
        or is_brain_open_cutaway
    )

    if is_cutaway_phrase and beat_idx not in (0, total_beats - 1):
        world_kind = "cutaway_toybox"
        camera_move = "cutaway_macro" if beat_idx % 2 == 1 else "cutaway_focus"
        action = "point_cutaway"
        if is_wash_cutaway:
            cutaway_kind = "glymphatic_wash"
            sky_callout = "SISTEMA DE LIMPIEZA"
            cutaway_backdrop = "lab"
            emotion = "awe_sparkle"
        elif is_eye_cutaway:
            cutaway_kind = "eye_focus_glitch"
            sky_callout = "MICROSUEÑO ACTIVO"
            cutaway_backdrop = "clinic"
            emotion = "dizzy_tired"
            sweat_drop = True
        elif is_neural_cutaway:
            cutaway_kind = "neural_sparks"
            sky_callout = "NEURONAS EN CORTO"
            cutaway_backdrop = "night"
            emotion = "panic_shock" if music_drop else "awe_sparkle"
        elif is_burger_cutaway:
            cutaway_kind = "burger_layers"
            sky_callout = "CAPAS DE ESCUDO"
            cutaway_backdrop = "town"
            emotion = "curious"
        elif is_piston_cutaway:
            cutaway_kind = "pressure_piston"
            sky_callout = "PRESIÓN INTERNA"
            cutaway_backdrop = "lab"
            emotion = "panic_shock"
            sweat_drop = True
        elif is_heart_cutaway:
            cutaway_kind = "heart_shield"
            sky_callout = "ESCUDO INTERNO"
            cutaway_backdrop = "clinic"
            emotion = "awe_sparkle"
        else:
            cutaway_kind = "brain_bulbs"
            sky_callout = "LUCES POR TURNOS" if ("turnos" in low or "focos" in low) else "APAGADO POR ZONAS"
            cutaway_backdrop = "night" if beat_idx % 2 == 0 else "lab"
            emotion = "panic_shock" if music_drop else "awe_sparkle"
    else:
        # 3. Selección de Locación 3D Contextual según el contenido exacto de la frase hablada
        if any(k in low for k in ("universidad", "stanford", "harvard", "mit", "experimento real", "lupa de la")):
            world_kind = "university_campus"
            prop_kind = "magnifying_glass" if "lupa" in low else "clipboard_chart"
            floor_clutter = "books_stack"
            emotion = "curious" if beat_idx > 0 else "panic_shock"
            action = "hold_prop_closeup" if prop_kind != "none" else "walk_story"
            camera_move = "establishing_wide"
        elif any(k in low for k in ("cuarto", "paredes", "monstruo", "pesadilla", "alucinac", "cama", "habitación", "sombras")):
            world_kind = "cozy_bedroom"
            hallucination_mode = any(k in low for k in ("paredes", "monstruo", "pesadilla", "alucinac", "moverse", "inventa"))
            prop_kind = "flashlight" if hallucination_mode else "alarm_clock"
            emotion = "panic_shock" if hallucination_mode else "dizzy_tired"
            action = "panic_hands_head" if hallucination_mode else "shiver_react"
            camera_move = "dutch_nightmare" if hallucination_mode else "isometric_diorama"
            sweat_drop = True
            blush = True
        elif any(k in low for k in ("comió", "comer", "comida", "cocina", "plato", "estómago", "hambre", "cinco minutos", "olvida")):
            world_kind = "kitchen_diner"
            prop_kind = "burger"
            emotion = "dizzy_tired" if "olvida" in low else "curious"
            action = "hold_prop_closeup"
            camera_move = "side_tracking_right"
            blush = True
        elif any(k in low for k in ("hospital", "clínica", "médico", "doctor", "paciente", "cuerpo sufre", "apagones", "mirando fijamente")):
            world_kind = "hospital_clinic"
            prop_kind = "clipboard_chart" if "médico" in low else "thermometer"
            floor_clutter = "medical_kit"
            emotion = "dizzy_tired"
            action = "sleepwalk_awake" if ("pie" in low or "camina" in low or "mirando" in low) else "hold_prop_closeup"
            camera_move = "side_tracking_left"
            blush = True
        elif any(k in low for k in ("científico", "laboratorio", "investig", "descubr", "estudio", "midieron", "químic")):
            world_kind = "pastel_lab"
            prop_kind = "flask_potion" if beat_idx % 2 == 0 else "magnifying_glass"
            emotion = "awe_sparkle" if ("loco" in low or "descubr" in low) else "curious"
            action = "dramatic_lean_in" if ("loco" in low or "descubr" in low or "por qué" in low) else "hold_prop_closeup"
            camera_move = "close_emotion" if action == "dramatic_lean_in" else "isometric_diorama"
        elif any(k in low for k in ("rayo", "voltios", "amperios", "corriente", "descarga", "tormenta")):
            world_kind = "storm_peak"
            prop_kind = "lightning_orb"
            floor_clutter = "sparks"
            lightning_flash = True
            emotion = "panic_shock"
            action = "panic_hands_head"
            camera_move = "dramatic_low"
            sweat_drop = True
            blush = True
        elif any(k in low for k in ("frío", "congel", "hielo", "hipotermia", "nieve", "montaña")):
            world_kind = "storm_peak"
            prop_kind = "thermometer"
            floor_clutter = "snow"
            emotion = "pain_ouch"
            action = "shiver_react"
            camera_move = "side_tracking_left"
            blush = True
        elif any(k in low for k in ("océano", "mar", "abisal", "profundo", "submarin", "agua")):
            world_kind = "deep_ocean"
            prop_kind = "water_hose" if "manguera" in low else "flashlight"
            emotion = "awe_sparkle"
            action = "hero_present"
            camera_move = "establishing_wide"
        elif any(k in low for k in ("corazón", "latido", "pecho", "sangre")):
            world_kind = "hospital_clinic"
            prop_kind = "heart_model"
            emotion = "panic_shock"
            action = "hold_prop_closeup"
            camera_move = "extreme_closeup_eyes"
        elif any(k in low for k in ("misterio", "secreto", "callejón", "pista", "ocult", "caminas")):
            world_kind = "brick_alley"
            prop_kind = "flashlight"
            floor_clutter = "parcel_box"
            emotion = "curious"
            action = "walk_story"
            camera_move = "corridor_sneak"
        elif any(k in low for k in ("dormir", "despierto", "sueño", "ojos", "horas", "días")):
            world_kind = "night_dream" if beat_idx % 2 == 0 else "cozy_bedroom"
            prop_kind = "alarm_clock"
            emotion = "dizzy_tired" if beat_idx > 0 else "panic_shock"
            action = "sleepwalk_awake" if beat_idx % 2 == 1 else "hold_prop_closeup"
            camera_move = "orbit_reveal" if beat_idx % 2 == 0 else "prop_pov"
            blush = True
            sweat_drop = beat_idx == 0
        else:
            world_kind = pool[beat_idx % len(pool)]
            is_reveal_turn = any(k in low for k in ("pero", "lo más", "verdadera", "secreto", "descubrimos"))
            action = (
                "dramatic_lean_in"
                if is_reveal_turn
                else ("walk_story" if beat_idx % 2 == 1 else "hero_present")
            )
            emotion = "skeptical" if "pero" in low else "curious"
            cam_varied = [
                "establishing_wide",
                "side_tracking_left",
                "isometric_diorama",
                "over_shoulder",
                "side_tracking_right",
                "orbit_reveal",
                "corridor_sneak",
                "wide_town",
            ]
            camera_move = cam_varied[beat_idx % len(cam_varied)]

        if any(k in low for k in ("nueve de cada diez", "noventa por ciento", "mayor parte", "mayoría")):
            crowd_count = 10
            world_kind = "sunny_town"
            camera_move = "establishing_wide"
            emotion = "happy"
            action = "hero_present"

    # Gancho inicial (B01), Music Drop y Cierre en Loop (último beat) con dramatización medida
    if beat_idx == 0:
        drama_level = "tension"
        if world_kind == "university_campus":
            camera_move = "establishing_wide"
        else:
            camera_move = "prop_pov" if prop_kind != "none" else "establishing_wide"
        if cutaway_kind == "none":
            action = "hold_prop_closeup" if prop_kind != "none" else "step_back_shock"
            emotion = "panic_shock"
            sweat_drop = True
            blush = True
    elif music_drop and cutaway_kind == "none":
        drama_level = "climax"
        camera_move = "dutch_nightmare" if hallucination_mode else "dramatic_low"
        if action not in ("panic_hands_head", "hold_prop_closeup"):
            action = "step_back_shock"
        emotion = "panic_shock"
        sweat_drop = True
    elif beat_idx == total_beats - 1:
        drama_level = "calm"
        world_kind = "cozy_bedroom" if "cierra los ojos" in low or "dormir" in title_low else pool[0]
        cutaway_kind = "none"
        hallucination_mode = False
        camera_move = "pullback_loop"
        action = "celebrate_loop"
        emotion = "confident"
        sweat_drop = False

    show_plaque = (
        beat_idx in (0, 1, total_beats - 1)
        or world_kind in ("pastel_lab", "university_campus")
        or any(k in low for k in ("estudio", "universidad", "stanford", "harvard", "médico", "científico"))
    )
    overhead_metric = extract_beat_locked_metric(beat_text)

    return {
        "worldKind": world_kind,
        "cutawayBackdrop": cutaway_backdrop,
        "emotion": emotion,
        "action": action,
        "cameraMove": camera_move,
        "propKind": prop_kind,
        "cutawayKind": cutaway_kind,
        "floorClutter": floor_clutter,
        "costume": costume,
        "brickPlaque": brick_plaque[:24] if (show_plaque and brick_plaque) else "",
        "overheadBadge": overhead_metric,
        "skyCallout": sky_callout if cutaway_kind != "none" else "",
        "speaking": True,
        "dramaLevel": drama_level,
        "hallucinationMode": hallucination_mode,
        "blush": blush,
        "sweatDrop": sweat_drop,
        "lightningFlash": lightning_flash,
        "crowdCount": crowd_count,
        "punchIn": punch_in,
        "seed": 11 + beat_idx * 13,
    }


def build_blocky_scholar_beat_sequence(
    aligned_beats: List[Dict[str, Any]],
    genre: str = "E1_CIENCIA_CUERPO",
    title: str = "",
    brick_plaque: str = "",
) -> List[Dict[str, Any]]:
    """
    Orquesta la secuencia completa de ~16-18 beats garantizando variedad cinematográfica total:
    1. CERO repetición del mismo ángulo de cámara en cortes consecutivos (`cam != prev_cam` y `cam != prev2_cam`).
    2. CERO estancamiento en el mismo escenario/fondo (`worldKind` rota entre locaciones contextuales si el beat anterior ya lo usó).
    3. CERO clones de maquetas abiertas (`cutaway_toybox` nunca sale 2 veces seguidas ni repite el mismo `cutawayKind` con igual encuadre).
    """
    total_n = max(1, len(aligned_beats))
    pool = _theme_world_pool(genre, (title or "").lower())
    dynamic_cams = [
        "establishing_wide",
        "side_tracking_left",
        "prop_pov",
        "isometric_diorama",
        "dutch_nightmare",
        "side_tracking_right",
        "over_shoulder",
        "extreme_closeup_eyes",
        "corridor_sneak",
        "orbit_reveal",
        "dramatic_low",
        "close_emotion",
        "wide_town",
        "hero_push",
    ]
    cutaway_variants = [
        ("brain_bulbs", "APAGADO POR ZONAS", "night"),
        ("glymphatic_wash", "SISTEMA DE LIMPIEZA", "lab"),
        ("eye_focus_glitch", "MICROSUEÑO ACTIVO", "clinic"),
        ("neural_sparks", "NEURONAS EN CORTO", "town"),
        ("clock_gears", "RELOJ BIOLÓGICO", "lab"),
    ]

    sequence_props: List[Dict[str, Any]] = []
    used_cutaways: List[str] = []
    pool_cursor = 0

    for idx, b in enumerate(aligned_beats):
        props = infer_blocky_scholar_stage_props(
            beat_text=str(b.get("text") or title),
            beat_idx=idx,
            total_beats=total_n,
            genre=genre,
            title=title,
            brick_plaque=brick_plaque,
            punch_in=bool(b.get("variant") == "punch_in"),
            music_drop=bool(b.get("music_drop")),
        )

        prev1 = sequence_props[-1] if len(sequence_props) >= 1 else None
        prev2 = sequence_props[-2] if len(sequence_props) >= 2 else None

        # Regla 1: Nunca dos maquetas abiertas seguidas ni más de 4 en todo el vídeo
        if props["worldKind"] == "cutaway_toybox":
            if (prev1 and prev1["worldKind"] == "cutaway_toybox") or len(used_cutaways) >= 4:
                # Convertir en escena 3D completa de acción contextual con utilería viva
                fallback_w = pool[pool_cursor % len(pool)]
                pool_cursor += 1
                if prev1 and fallback_w == prev1["worldKind"]:
                    fallback_w = pool[pool_cursor % len(pool)]
                    pool_cursor += 1
                props["worldKind"] = fallback_w
                props["cutawayKind"] = "none"
                props["skyCallout"] = ""
                props["action"] = "hold_prop_closeup" if idx % 2 == 0 else "walk_story"
                if props["propKind"] == "none":
                    props["propKind"] = (
                        "water_hose" if fallback_w == "pastel_lab"
                        else "clipboard_chart" if fallback_w in ("hospital_clinic", "university_campus")
                        else "alarm_clock"
                    )
                props["cameraMove"] = dynamic_cams[idx % len(dynamic_cams)]
            else:
                # Si este cutawayKind ya salió antes, rotar a otro mecanismo visual coherente y cambiar backdrop/cámara
                ck = props["cutawayKind"]
                if ck in used_cutaways:
                    for alt_ck, alt_sky, alt_bg in cutaway_variants:
                        if alt_ck not in used_cutaways:
                            props["cutawayKind"] = alt_ck
                            props["skyCallout"] = alt_sky
                            props["cutawayBackdrop"] = alt_bg
                            break
                used_cutaways.append(props["cutawayKind"])
                props["cameraMove"] = "cutaway_macro" if (len(used_cutaways) % 2 == 0) else "cutaway_focus"

        # Regla 2: Nunca repetir el mismo escenario de fondo en beats consecutivos
        if props["worldKind"] != "cutaway_toybox" and prev1 and props["worldKind"] == prev1["worldKind"]:
            for _ in range(len(pool)):
                cand_w = pool[pool_cursor % len(pool)]
                pool_cursor += 1
                if cand_w != prev1["worldKind"] and (not prev2 or cand_w != prev2["worldKind"]):
                    props["worldKind"] = cand_w
                    break

        # Regla 3: Multicámara real — jamás repetir ángulo de cámara respecto a los 2 planos previos
        if idx < total_n - 1 and props["worldKind"] != "cutaway_toybox":
            prev_cams = {
                prev1["cameraMove"] if prev1 else "",
                prev2["cameraMove"] if prev2 else "",
            }
            if props["cameraMove"] in prev_cams:
                for offset in range(len(dynamic_cams)):
                    cand_cam = dynamic_cams[(idx + offset) % len(dynamic_cams)]
                    if cand_cam not in prev_cams:
                        props["cameraMove"] = cand_cam
                        break

        # Regla 4: Dramatización medida — máximo 2 beats en "climax" en todo el episodio para que el giro destaque de verdad
        climax_so_far = sum(1 for sp in sequence_props if sp.get("dramaLevel") == "climax")
        if props.get("dramaLevel") == "climax" and climax_so_far >= 2:
            props["dramaLevel"] = "tension"
        if prev1 and prev1.get("action") == "panic_hands_head" and props.get("action") == "panic_hands_head":
            props["action"] = "step_back_shock"

        sequence_props.append(props)

    return sequence_props


def build_dynamic_3d_npc_visuals(
    news: Dict[str, Any],
    script: str,
    genre_label: str,
    story_metrics: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Usa Gemini para diseñar los 9 prompts cinematográficos 3D con NPC animado (estilo Zack D. Films / Pixar-Unreal)
    y las micro-etiquetas flotantes verificadas de las 4 escenas 3D de corte interno en Remotion.
    """
    if not os.getenv("GEMINI_API_KEY", "").strip():
        return None

    title = news.get("title", "")
    source = news.get("source_name") or "Ciencia Verificada"
    article_excerpt = str(news.get("article_text") or news.get("summary_full") or news.get("summary") or "")[:1800]
    npc_suit = str(news.get("npc_suit") or "sleek cobalt-and-white scientific test suit")
    extracted_nums = ", ".join(str(x) for x in (news.get("extracted_numbers") or [])[:6]) or "Sin cifras numéricas"

    prompt = f"""Eres el director de animación 3D de un canal educativo viral estilo Zack D. Films / Pixar-Unreal limpio.
Diseña los planos 3D para este episodio verificado donde UN MISMO PERSONAJE NPC 3D ESTILIZADO vive físicamente la explicación en escenarios fantásticos y cortes transversales internos.

PREGUNTA / TEMA: {title}
FUENTE CIENTÍFICA / HISTÓRICA: {source}
PILAR: {genre_label}
TRAJE DEL NPC 3D EN ESTE EPISODIO: {npc_suit}
DATOS Y CIFRAS REALES VERIFICADOS: {extracted_nums}
EXPEDIENTE VERIFICADO: {article_excerpt}
GUIÓN DE LOCUCIÓN:
{script}

REGLAS OBLIGATORIAS DE DIRECCIÓN 3D LIMPIA:
1. En TODOS los 9 planos de Google Flow (`SH01, SH02, SH04, SH05, SH06, SH07, SH08, SH09, SH12`), describe en INGLÉS la acción visual exacta del personaje NPC 3D (`expressive stylized 3D NPC character wearing {npc_suit}`) y del escenario 3D fantástico o corte transversal (`3D cutaway cross-section`), sin sangre explícita gore (usa luz interna médica/física limpia estilo Zack D. Films) para no activar filtros de bloqueo, CERO texto en pantalla, CERO cajas HUD.
2. `SH01` debe ser un GANCHO VISUAL INMEDIATO a los 0.0 segundos mostrando al NPC 3D en el momento más impactante de la pregunta.
3. Para las 4 escenas 3D nativas de Remotion (`SH03, SH10, SH11, SH13`), NO pongas párrafos largos: solo `floatingMetric` (una cifra real corta del expediente como "30,000 °C", "1,086 BARES", "264 HORAS", o cadena vacía "" si no aplica) y `floatingLabel` (máximo 3 palabras en español como "TEMPERATURA DEL RAYO"). PROHIBIDO inventar cifras que no estén en el expediente.

Devuelve ÚNICAMENTE un JSON válido con esta estructura:
{{
  "flow_shots": {{
    "SH01": {{"action": "acción breve en español", "visual_en": "detailed 3D NPC scene in English", "fallback_en": "safe clean 3D scene in English"}},
    "SH02": {{"action": "...", "visual_en": "...", "fallback_en": "..."}},
    "SH04": {{"action": "...", "visual_en": "...", "fallback_en": "..."}},
    "SH05": {{"action": "...", "visual_en": "...", "fallback_en": "..."}},
    "SH06": {{"action": "...", "visual_en": "...", "fallback_en": "..."}},
    "SH07": {{"action": "...", "visual_en": "...", "fallback_en": "..."}},
    "SH08": {{"action": "...", "visual_en": "...", "fallback_en": "..."}},
    "SH09": {{"action": "...", "visual_en": "...", "fallback_en": "..."}},
    "SH12": {{"action": "...", "visual_en": "...", "fallback_en": "..."}}
  }},
  "clean_3d_stages": {{
    "SH03": {{"floatingMetric": "CIFRA REAL O VACÍO", "floatingLabel": "MÁX 3 PALABRAS"}},
    "SH10": {{"floatingMetric": "CIFRA REAL O VACÍO", "floatingLabel": "MÁX 3 PALABRAS"}},
    "SH11": {{"floatingMetric": "CIFRA REAL O VACÍO", "floatingLabel": "MÁX 3 PALABRAS"}},
    "SH13": {{"floatingMetric": "", "floatingLabel": "DATO VERIFICADO"}}
  }}
}}"""

    parsed = _call_gemini_json(prompt, timeout_sec=24)
    if parsed and isinstance(parsed.get("flow_shots"), dict):
        print("[DIRECTOR-3D] ✅ Escenarios fantásticos 3D y acciones del NPC generados para el episodio.", flush=True)
        return parsed
    return None


def _call_gemini_json(prompt_text: str, timeout_sec: int = 22) -> Optional[Dict[str, Any]]:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    for model in ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-lite-latest", "gemini-2.5-flash"]:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            body = {
                "contents": [{"parts": [{"text": prompt_text}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                data = json.load(resp)
            raw_txt = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            raw_txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_txt, flags=re.DOTALL).strip()
            parsed = json.loads(raw_txt)
            if isinstance(parsed, dict):
                return parsed
        except Exception as e:
            print(f"[DIRECTOR-AI] ⚠️ Aviso {model}: {e}", flush=True)
            time.sleep(0.4)
    return None


def build_dynamic_story_visuals(
    news: Dict[str, Any],
    script: str,
    genre_label: str,
    story_metrics: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Usa Gemini para diseñar los 8 prompts de Google Flow (en inglés, estética 2.5D editorial)
    y los 5 gráficos editoriales en español estrictamente fieles a la noticia real.
    """
    if not os.getenv("GEMINI_API_KEY", "").strip():
        return None

    title = news.get("title", "")
    summary = news.get("summary_full") or news.get("summary", "")
    source = news.get("source_name") or news.get("source", "Prensa Oficial")
    article_excerpt = str(news.get("article_text") or summary)[:1600]
    receipt_hint = str(news.get("receipt_quote") or (story_metrics or {}).get("receiptQuote") or "")
    highlight_hint = str(news.get("highlight_phrase") or (story_metrics or {}).get("highlightPhrase") or "")

    prompt = f"""Eres el director de arte de un documental editorial 2.5D (estilo Vox / Johnny Harris / Veritasium: animación táctil en papel y claroscuro).
Debes diseñar el paquete visual completo para ESTA noticia exacta, sin reciclar escenas viejas ni inventar hechos no reportados.

NOTICIA: {title}
FUENTE: {source}
CATEGORÍA: {genre_label}
RESUMEN / EXTRACTO DEL ARTÍCULO: {article_excerpt}
CITA VERIFICABLE BASE: {receipt_hint}
GUIÓN DE LOCUCIÓN:
{script}

REGLAS ESTRICTAS DE RIGOR FÁCTUAL:
1. PROHIBIDO inventar fuego, explosiones, accidentes en el mar, barcos de rescate, caída de altitud o víctimas si la noticia NO los menciona.
2. Si la noticia trata de un modelo concreto (ej. Airbus A350 de Thai Airways, chip de 2nm, fallo específico), TODOS los prompts de Flow deben describir ese modelo/escenario exacto.
3. Estética de los 8 prompts Flow (`SH02, SH04, SH05, SH06, SH07, SH08, SH09, SH12`): en INGLÉS, sin texto en pantalla, sin palabras como "Veritasium" ni "Stylized 3D plastic", pidiendo iluminación editorial claroscuro, textura mate táctil y profundidad 2.5D.
4. Gráficos editoriales Remotion (`SH01, SH03, SH10, SH11, SH13`): en ESPAÑOL claro, legible en teléfono móvil, pocas palabras por campo. NUNCA inventes números que no aparezcan en el artículo, titular o guión.
5. Para `SH01` (Mapa 2.5D): incluye coordenadas reales (`lon`, `lat`) SOLO si la noticia tiene ubicaciones geográficas claras (`has_geo: true`). Si es un tema puramente conceptual sin ubicación relevante, pon `"has_geo": false`.
6. Para `SH03` (Recibo Documental 2.5D): usa una cita real y verificable (`receiptQuote`, máx 160 caracteres) basada en la noticia/artículo, y pon en `highlightPhrase` 3 a 7 palabras EXACTAS contenidas dentro de `receiptQuote`.
7. Para `SH10` (Diagrama 2.5D): elige `diagramKind` entre `"aircraft"`, `"chip"`, `"network"`, `"spacecraft"`, `"seismic"`.
8. Para `SH11` (Evidencia / Contraste): NUNCA inventes porcentajes ni ratios si no existen 2 cifras reales comparables; si el contraste es cualitativo, deja `leftRatio` y `rightRatio` omitidos o en `null`.

Devuelve ÚNICAMENTE un JSON válido con esta estructura exacta:
{{
  "flow_shots": {{
    "SH02": {{"action": "descripción breve en español", "visual_en": "scene prompt in English", "fallback_en": "simpler safe prompt in English"}},
    "SH04": {{"action": "...", "visual_en": "...", "fallback_en": "..."}},
    "SH05": {{"action": "...", "visual_en": "...", "fallback_en": "..."}},
    "SH06": {{"action": "...", "visual_en": "...", "fallback_en": "..."}},
    "SH07": {{"action": "...", "visual_en": "...", "fallback_en": "..."}},
    "SH08": {{"action": "...", "visual_en": "...", "fallback_en": "..."}},
    "SH09": {{"action": "...", "visual_en": "...", "fallback_en": "..."}},
    "SH12": {{"action": "...", "visual_en": "...", "fallback_en": "..."}}
  }},
  "editorial_graphics": {{
    "SH01": {{
      "has_geo": true,
      "mapMode": "diversion | route | epicenter",
      "kicker": "MÁX 3 PALABRAS",
      "headline": "TITULAR CORTO EN ESPAÑOL (MÁX 50 CARACTERES)",
      "origin": {{"name": "CIUDAD", "code": "COD", "lon": 0.0, "lat": 0.0}},
      "plannedDest": {{"name": "CIUDAD", "code": "COD", "lon": 0.0, "lat": 0.0}},
      "diversionDest": {{"name": "CIUDAD", "code": "COD", "lon": 0.0, "lat": 0.0}},
      "highlightCountries": ["CountryNameInEnglish"],
      "stampText": "ESTADO CORTO (EJ. DESVÍO EN VUELO, ALERTA ACTIVA; NO PONGAS EL NOMBRE DEL MEDIO)",
      "cardKicker": "SUBTÍTULO FICHA (MÁX 24 CARACTERES)",
      "cardHeadline": "DATO PRINCIPAL FICHA (MÁX 22 CARACTERES)",
      "cardLines": ["LÍNEA 1 CORTA (MÁX 38 CARACTERES)", "LÍNEA 2 CORTA (MÁX 38 CARACTERES)"]
    }},
    "SH03": {{
      "has_receipt": true,
      "kicker": "EVIDENCIA DOCUMENTAL",
      "headline": "LO QUE CONFIRMA EL REPORTE",
      "sourceName": "{source.upper()[:28]}",
      "publicationDate": "REGISTRO OFICIAL",
      "articleTitle": "TITULAR DEL ARTÍCULO EN ESPAÑOL (MÁX 78 CARACTERES)",
      "receiptQuote": "CITA FACTUAL VERIFICABLE EN ESPAÑOL (MÁX 160 CARACTERES)",
      "highlightPhrase": "3 A 7 PALABRAS EXACTAS DENTRO DE receiptQuote",
      "keyMetricBadge": "DATO NUMÉRICO O CÓDIGO REAL (O CADENA VACÍA SI NO HAY)",
      "bottomTakeaway": "CONCLUSIÓN CORTA LEGIBLE EN MÓVIL"
    }},
    "SH10": {{
      "kicker": "DECONSTRUCCIÓN TÉCNICA",
      "headline": "¿PREGUNTA O IDEA CENTRAL DEL MECANISMO?",
      "diagramKind": "aircraft | chip | network | spacecraft | seismic",
      "calloutTitle": "ETIQUETA 1",
      "calloutDetail": "DETALLE CORTO 1",
      "secondaryLabel": "ETIQUETA 2",
      "secondaryCallout": "DETALLE CORTO 2",
      "bottomStamp": "CLAVE OPERATIVA",
      "bottomTakeaway": "CONCLUSIÓN BREVE Y CLARA"
    }},
    "SH11": {{
      "kicker": "EVIDENCIA DEL CASO",
      "headline": "TITULAR DE CONTRASTE REAL",
      "mode": "comparison",
      "leftLabel": "ESCENARIO BASE",
      "leftValue": "DATO O HECHO A",
      "rightLabel": "DESENLACE REAL",
      "rightValue": "DATO O HECHO B",
      "sourceStamp": "FUENTE · {source.upper()[:24]}",
      "bottomTakeaway": "CONCLUSIÓN FÁCTICA EN ESPAÑOL"
    }},
    "SH13": {{
      "kicker": "PRIMEROS PRINCIPIOS",
      "headline": "LO QUE DEJA ESTE CASO",
      "quote": "Reflexión final concisa en español (máx 125 caracteres)",
      "takeaway": "FRASE DE CIERRE CORTA",
      "sourceTag": "{source.upper()[:28]}"
    }}
  }}
}}"""

    parsed = _call_gemini_json(prompt, timeout_sec=24)
    if not parsed:
        return None

    # Limpiar posibles campos nulos o coordenadas inválidas en SH01 y asegurar rigor en SH03/SH11
    ed = parsed.get("editorial_graphics")
    if isinstance(ed, dict):
        if isinstance(ed.get("SH01"), dict):
            s1 = ed["SH01"]
            if not s1.get("has_geo"):
                s1["has_geo"] = False
                for k in ("origin", "plannedDest", "diversionDest"):
                    s1.pop(k, None)
            else:
                for k in ("origin", "plannedDest", "diversionDest"):
                    place = s1.get(k)
                    if isinstance(place, dict):
                        try:
                            lon = float(place["lon"])
                            lat = float(place["lat"])
                            if abs(lon) < 0.001 and abs(lat) < 0.001:
                                s1.pop(k, None)
                            else:
                                place["lon"] = lon
                                place["lat"] = lat
                        except Exception:
                            s1.pop(k, None)
                    elif place is None:
                        s1.pop(k, None)
                if not isinstance(s1.get("origin"), dict):
                    if story_metrics and story_metrics.get("has_geo") and story_metrics.get("origin"):
                        for gk in ("has_geo", "mapMode", "origin", "plannedDest", "diversionDest", "highlightCountries"):
                            if gk in story_metrics:
                                s1[gk] = story_metrics[gk]
                    else:
                        s1["has_geo"] = False

        if isinstance(ed.get("SH03"), dict):
            s3 = ed["SH03"]
            s3["has_receipt"] = True
            rq = str(s3.get("receiptQuote") or receipt_hint or "").strip()
            hp = str(s3.get("highlightPhrase") or highlight_hint or "").strip()
            if rq and (not hp or hp.lower() not in rq.lower()):
                rw = rq.split()
                s3["highlightPhrase"] = " ".join(rw[:min(5, len(rw))]).strip(".,;:")

        if isinstance(ed.get("SH11"), dict):
            s11 = ed["SH11"]
            lv = str(s11.get("leftValue") or "")
            rv = str(s11.get("rightValue") or "")
            if not (re.search(r"\d", lv) and re.search(r"\d", rv)):
                s11.pop("leftRatio", None)
                s11.pop("rightRatio", None)

    print("[DIRECTOR-AI] ✅ Visuales y prompts dinámicos 2.5D generados para la noticia.", flush=True)
    return parsed


def _split_script_into_semantic_beats(script: str, target_beats: int = 17) -> List[Dict[str, Any]]:
    """
    Divide `script.split()` en ~16-18 beats semánticos respetando pausas de puntuación/cláusulas,
    garantizando partición exacta 1:1 de índices de palabra sin omitir ni duplicar palabras.
    """
    words = (script or "").split()
    n_words = len(words)
    if n_words == 0:
        return []

    # 1. Cortes primarios por puntuación fuerte o pausa de cláusula
    spans: List[Tuple[int, int]] = []
    cur_start = 0
    for idx, w in enumerate(words):
        at_punct = w.endswith((".", "?", "!", ";", ":"))
        at_comma = w.endswith(",") and (idx - cur_start + 1) >= 5
        if at_punct or at_comma:
            spans.append((cur_start, idx))
            cur_start = idx + 1
    if cur_start < n_words:
        spans.append((cur_start, n_words - 1))

    # 2. Subdividir segmentos largos (> 11 palabras) en pausas naturales o punto medio
    conj_words = {"pero", "porque", "donde", "cuando", "mientras", "aunque", "para", "como", "y"}
    refined: List[Tuple[int, int]] = []
    for s_idx, e_idx in spans:
        stack = [(s_idx, e_idx)]
        while stack:
            a, b = stack.pop(0)
            length = b - a + 1
            if length <= 11 or n_words < 24:
                refined.append((a, b))
                continue
            mid = a + length // 2
            split_pos = mid
            best_dist = length
            for k in range(a + 4, b - 3):
                tok_clean = re.sub(r"[^\wáéíóúñü]", "", words[k].lower())
                if tok_clean in conj_words or words[k - 1].endswith(","):
                    if abs(k - mid) < best_dist:
                        best_dist = abs(k - mid)
                        split_pos = k
            if split_pos <= a + 2 or split_pos > b - 2:
                split_pos = mid
            stack.insert(0, (split_pos, b))
            stack.insert(0, (a, split_pos - 1))

    # 3. Fusionar fragmentos diminutos (< 5 palabras) si el guión es largo y excede target_beats + 1
    merged: List[Tuple[int, int]] = []
    for a, b in refined:
        if merged and ((b - a + 1) < 5 or len(merged) >= target_beats) and (merged[-1][1] - merged[-1][0] + 1) <= 7:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))

    # 4. Si aún estamos muy por debajo de 16 beats en un guión largo (>= 95 palabras), dividir los bloques más largos
    if n_words >= 95:
        while len(merged) < 16:
            longest_i = max(range(len(merged)), key=lambda i: merged[i][1] - merged[i][0])
            a, b = merged[longest_i]
            length = b - a + 1
            if length < 8:
                break
            mid = a + length // 2
            merged = merged[:longest_i] + [(a, mid - 1), (mid, b)] + merged[longest_i + 1:]

    # 5. Si excede 18 beats, fusionar los dos bloques consecutivos más cortos
    while len(merged) > 18 and len(merged) >= 2:
        pair_i = min(
            range(len(merged) - 1),
            key=lambda i: (merged[i][1] - merged[i][0] + 1) + (merged[i + 1][1] - merged[i + 1][0] + 1),
        )
        merged = merged[:pair_i] + [(merged[pair_i][0], merged[pair_i + 1][1])] + merged[pair_i + 2:]

    return [
        {
            "word_start_idx": a,
            "word_end_idx": b,
            "text": " ".join(words[a:b + 1]),
        }
        for a, b in merged
    ]


def build_narrative_beat_sheet(
    script: str,
    shots: List[Dict[str, Any]],
    news: Optional[Dict[str, Any]] = None,
    genre_label: str = "",
) -> List[Dict[str, Any]]:
    """
    Construye un Beat Sheet narrativo (16-18 beats en guiones completos) con:
    - Roles estilo Veritasium/Vox (Hook Paradoja, Mapa, Receipt, Escalada, Mecanismo, Diagrama, Music Drop Reveal, Evidencia, Resolución, Cierre).
    - >75-80% hard cuts ('cut') y 'dissolve' exclusivamente al cambiar de Acto (1->2, 2->3, 3->4).
    - Reencuadres punch-in (variant='punch_in', start_trim=1.8) de planos Flow existentes sin consumir créditos extra.
    - 1 único music_drop en la revelación y SFX diegéticos mapeados por beat.
    """
    raw_beats = _split_script_into_semantic_beats(script, target_beats=17)
    n = len(raw_beats)
    if n == 0:
        return []

    available_ids = [s.get("id") for s in (shots or []) if s.get("id")]
    valid_set = set(available_ids)

    def _pick_shot(preferred: str, fallback: str = "SH02") -> str:
        if preferred in valid_set:
            return preferred
        if fallback in valid_set:
            return fallback
        return available_ids[0] if available_ids else preferred

    # Asignar actos, roles, planos, variantes, transiciones y cues SFX según n
    if n >= 12:
        act2_start = 3
        drop_idx = max(act2_start + 3, min(n - 4, int(round(n * 0.65))))
        act4_start = max(drop_idx + 2, n - 2)
        diag_idx = act2_start + max(2, (drop_idx - act2_start) // 2)
        evid_idx = min(act4_start - 1, drop_idx + 2) if (act4_start - drop_idx) >= 3 else -1

        act2_flow_cycle = [
            ("ESCALADA", "SH04", "primary", "none"),
            ("ESCALADA", "SH05", "primary", "none"),
            ("MECANISMO", "SH06", "primary", "click"),
            ("ANALOGIA", "SH07", "primary", "none"),
            ("MECANISMO", "SH04", "punch_in", "none"),
            ("ANALOGIA", "SH08", "primary", "none"),
            ("MECANISMO", "SH05", "punch_in", "none"),
            ("ESCALADA", "SH09", "primary", "none"),
        ]
        act3_cycle = [
            ("GIRO_TECNICO", "SH08", "punch_in"),
            ("GIRO_TECNICO", "SH07", "punch_in"),
            ("GIRO_TECNICO", "SH06", "punch_in"),
        ]

        beats: List[Dict[str, Any]] = []
        a2_cursor = 0
        a3_cursor = 0
        is_edu_3d = is_edutainment_3d_mode(news, genre_label)
        for i, rb in enumerate(raw_beats):
            variant = "primary"
            start_trim = 0.0
            music_drop = False
            sfx_cue = "none"

            if i == 0:
                if is_edu_3d:
                    act, role, shot_id, sfx_cue = 1, "HOOK_PARADOJA", _pick_shot("SH01", "SH02"), "boom"
                else:
                    act, role, shot_id, sfx_cue = 1, "HOOK_PARADOJA", _pick_shot("SH02"), "boom"
            elif i == 1:
                if is_edu_3d:
                    act, role, shot_id, sfx_cue = 1, "ESCENARIO_3D", _pick_shot("SH02", "SH01"), "none"
                else:
                    act, role, shot_id, sfx_cue = 1, "CONTEXTO_MAPA", _pick_shot("SH01", "SH02"), "paper"
            elif i == 2:
                if is_edu_3d:
                    act, role, shot_id, sfx_cue = 1, "CORTE_INTERNO_3D", _pick_shot("SH03", "SH02"), "click"
                else:
                    act, role, shot_id, sfx_cue = 1, "RECEIPT", _pick_shot("SH03", "SH02"), "highlighter"
            elif i < drop_idx:
                act = 2
                if i == diag_idx:
                    role, shot_id, sfx_cue = "DIAGRAMA", _pick_shot("SH10", "SH06"), "click"
                else:
                    role, pref_sh, variant, sfx_cue = act2_flow_cycle[a2_cursor % len(act2_flow_cycle)]
                    shot_id = _pick_shot(pref_sh)
                    a2_cursor += 1
                    if variant == "punch_in":
                        start_trim = 1.8
                if i == drop_idx - 1:
                    sfx_cue = "riser"
            elif i == drop_idx:
                act = 3
                role = "MUSIC_DROP_REVEAL"
                shot_id = _pick_shot("SH09", "SH07")
                music_drop = True
                sfx_cue = "boom"
            elif i < act4_start:
                act = 3
                if i == evid_idx:
                    role, shot_id, sfx_cue = "EVIDENCIA", _pick_shot("SH11", "SH08"), ("click" if is_edu_3d else "paper")
                else:
                    role, pref_sh, variant = act3_cycle[a3_cursor % len(act3_cycle)]
                    shot_id = _pick_shot(pref_sh)
                    start_trim = 1.8 if variant == "punch_in" else 0.0
                    a3_cursor += 1
            elif i == n - 2:
                act, role, shot_id = 4, "RESOLUCION", _pick_shot("SH12", "SH09")
            else:
                act, role, shot_id, sfx_cue = 4, "CIERRE", _pick_shot("SH13", "SH12"), ("none" if is_edu_3d else "paper")

            prev_act = beats[-1]["act"] if beats else act
            transition_in = "dissolve" if (beats and act != prev_act) else "cut"

            beats.append({
                "beat_id": f"B{i + 1:02d}",
                "role": role,
                "act": act,
                "text": rb["text"],
                "word_start_idx": rb["word_start_idx"],
                "word_end_idx": rb["word_end_idx"],
                "shot_id": shot_id,
                "variant": variant,
                "start_trim": start_trim,
                "transition_in": transition_in,
                "music_drop": music_drop,
                "sfx_cue": sfx_cue,
            })
        return beats

    # Caso compacto (< 12 beats, ej. scripts breves en tests)
    is_edu_3d = is_edutainment_3d_mode(news, genre_label)
    default_order = (
        ["SH01", "SH02", "SH03", "SH04", "SH06", "SH10", "SH07", "SH09", "SH11", "SH12", "SH13"]
        if is_edu_3d
        else ["SH02", "SH01", "SH03", "SH04", "SH06", "SH10", "SH07", "SH09", "SH11", "SH12", "SH13"]
    )
    drop_idx = max(1, min(n - 2, int(round(n * 0.65)))) if n >= 3 else -1
    beats = []
    for i, rb in enumerate(raw_beats):
        act = 1 if i == 0 else (4 if i == n - 1 else (3 if drop_idx >= 0 and i >= drop_idx else 2))
        prev_act = beats[-1]["act"] if beats else act
        shot_id = _pick_shot(default_order[min(i, len(default_order) - 1)])
        is_drop = (i == drop_idx)
        role = "HOOK_PARADOJA" if i == 0 else ("CIERRE" if i == n - 1 else ("MUSIC_DROP_REVEAL" if is_drop else "DESARROLLO"))
        if i == 0 or is_drop:
            sfx_val = "boom"
        elif is_edu_3d:
            sfx_val = "click" if shot_id in ("SH03", "SH10") else "none"
        else:
            sfx_val = "paper" if shot_id in ("SH01", "SH11", "SH13") else "none"
        beats.append({
            "beat_id": f"B{i + 1:02d}",
            "role": role,
            "act": act,
            "text": rb["text"],
            "word_start_idx": rb["word_start_idx"],
            "word_end_idx": rb["word_end_idx"],
            "shot_id": shot_id,
            "variant": "primary",
            "start_trim": 0.0,
            "transition_in": "dissolve" if (beats and act != prev_act) else "cut",
            "music_drop": is_drop,
            "sfx_cue": sfx_val,
        })
    return beats

