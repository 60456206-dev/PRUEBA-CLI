"""Selección de temas, investigación y ficha editorial de Karlo."""
import json
import re

from scholar_researcher import ScriptReviewError

# La consulta de mecanismo se complementa con otra búsqueda sobre contexto.
CATALOGO = {
    "paradoja": [
        ("¿Por qué añadir una carretera puede alargar el viaje de todos?", "Braess paradox", "chaleco de movilidad"),
        ("¿Cómo pueden coincidir dos cumpleaños en un grupo de veintitrés?", "Birthday problem", "delantal de organizadora"),
        ("¿Por qué cambia una comparación al juntar dos grupos?", "Simpson's paradox", "bata de estadística"),
        ("¿Por qué el cielo es oscuro de noche si hay tantas estrellas?", "Olbers' paradox", "abrigo de observatorio"),
        ("¿Cómo puede un sólido rodar cuesta arriba a simple vista?", "Uphill roller", "mono de taller"),
    ],
    "ingenieria": [
        ("¿Qué hace el aire cuando un ala sostiene un avión?", "Airfoil lift", "mono de túnel de viento"),
        ("¿Cómo avanza un cohete en el vacío?", "Rocket propulsion momentum conservation", "overol de ingeniería espacial"),
        ("¿Cómo sube el agua por un tornillo que gira?", "Archimedes screw pump", "peto de hidráulica"),
        ("¿Qué mantiene en pie un arco de piedra?", "Masonry arch thrust line", "chaleco de obra"),
        ("¿Cómo se lleva el calor una nevera?", "Vapor compression refrigeration cycle", "chaqueta de refrigeración"),
    ],
}
PAUTA = {
    "paradoja": "Una sola paradoja. Pide una predicción concreta, muestra la contradicción aparente, el supuesto oculto y un ejemplo que lo resuelva. Sitúa de dónde surgió o por qué se estudia. Nombra autores y fechas únicamente con respaldo.",
    "ingenieria": "Construye una maqueta virtual por pasos en primera persona. Presenta la función buscada, un primer intento y su consecuencia visible. Cambia una sola variable y observa el resultado. Explica el principio y sus límites con objetos cotidianos. Cohetes y aeronaves se explican con maquetas conceptuales y fuerzas.",
}
PILAR = {"paradoja": "E4_ESPACIO_PARADOJAS", "ingenieria": "E3_INGENIERIA_MENTE"}


def choose_topic(series, topic, rank, used):
    from edutainment_researcher import is_topic_already_used, slugify_topic
    from editorial_director import _call_gemini_json

    pool = [row for row in CATALOGO[series] if not is_topic_already_used(
        series + "_" + slugify_topic(row[1]), row[0], used)]
    if not topic and rank < len(pool):
        return pool[rank]
    request = ("Investiga exactamente este tema: " + topic if topic else
               "Propón otro tema distinto a estos: " + json.dumps(used["used_titles"], ensure_ascii=False))
    result = _call_gemini_json(
        f"Serie {series}. {request}. Devuelve title (pregunta breve española), query "
        "(nombre técnico específico en inglés de hasta ocho palabras), outfit (una prenda específica en español)."
    ) or {}
    fields = [str(result.get(k) or "").strip() for k in ("title", "query", "outfit")]
    if not all(fields) or (not topic and is_topic_already_used(series + "_" + slugify_topic(fields[1]), fields[0], used)):
        raise ScriptReviewError("No se obtuvo un tema original con consulta y vestuario.")
    return (topic or fields[0], *fields[1:])


def research(series, topic, rank, used, fetch_remote, notes):
    from edutainment_researcher import _build_verified_edutainment_item, slugify_topic
    from news_radar import is_article_link
    from scholar_researcher import fetch_scholar_dossier
    from editorial_director import _call_gemini_json

    title, query, outfit = choose_topic(series, topic, rank, used)
    context_query = query + (" origin paradox explanation" if series == "paradoja" else " physical mechanism experiment")
    topic_id = series + "_" + slugify_topic(query)
    dossier = fetch_scholar_dossier(title, topic_id, query, fetch_remote=fetch_remote,
                                   extra_query=context_query)
    if fetch_remote:
        candidates = [p for p in dossier["papers"] if is_article_link(p.get("url", "")) and
                      p.get("provider") and len(p.get("abstract") or "") >= 60]
        # Referencias por índice: el modelo clasifica y el texto citado sale del artículo.
        passages = []
        for index, paper in enumerate(candidates):
            for passage in re.split(r"(?<=[.!?])\s+", paper["abstract"].strip()):
                if len(passage) >= 30:
                    passages.append((index, passage))
        evidence = _call_gemini_json(
            "Elige pasajes que expliquen directamente el tema. Devuelve JSON "
            '{"evidence":[{"passage":0,"role":"mecanismo"}]}. Cada passage es el ID numérico '
            "de un pasaje existente. Selecciona al menos dos trabajos pertinentes distintos si los hay. "
            + json.dumps({"pregunta": title, "pasajes": [
                [i, candidates[idx]["title"], quote] for i, (idx, quote) in enumerate(passages)]},
                ensure_ascii=False), timeout_sec=60,
        ) if len(candidates) >= 2 else {}
        selected = {}
        for row in (evidence or {}).get("evidence", []):
            pid = row.get("passage") if isinstance(row, dict) else None
            if type(pid) is int and 0 <= pid < len(passages):
                idx, quote = passages[pid]
                paper = candidates[idx]
                selected[paper["url"]] = dict(paper, evidence=quote, role=str(row.get("role") or "mecanismo"))
        if len(selected) < 2:
            raise ScriptReviewError("La revisión requiere dos trabajos pertinentes con pasajes verificables.")
        dossier["papers"] = list(selected.values())
        dossier["top_paper"] = dossier["papers"][0]
        dossier["brick_plaque"] = dossier["top_paper"]["journal"] or dossier["top_paper"]["provider"]
        dossier["combined_academic_context"] = "\n".join(p["evidence"] for p in dossier["papers"])
    directions = (
        f"{PAUTA[series]} Cuenta el suceso en un lugar donde tenga sentido observarlo. "
        "Haz que una acción del lugar sea parte de la explicación. El personaje es Karlo. La producción añade «Soy Karlo» a la locución. Abre el texto del tema con «¡Mira esto!» unido al problema y "
        f"menciona tu {outfit} como parte de la acción inicial. Termina con algo que el público pueda aplicar. "
        "Cuenta la historia con acciones concretas. No leas instrucciones de producción como «presento la función», "
        "«consecuencia visible», «cambio una variable» o «supuesto oculto». Evita cifras y conclusiones de un modelo "
        "especializado que no necesites para la pregunta. Nunca generalices resultados que dependen de qué se "
        "mantiene constante. Si es un cohete, compara una maqueta flotante que retiene su masa con la misma "
        "maqueta que la expulsa; explica por qué no necesita empujar aire externo. "
        f"{notes or ''}"
    )
    seed = dict(title=title, topic_id=topic_id, wiki_en=query, pillar=PILAR[series])
    item = _build_verified_edutainment_item(seed, fetch_remote=fetch_remote, editorial_notes=directions, dossier=dossier)
    item.update(serie=series, npc_suit=outfit, genre_label=series.capitalize())
    return item


def research_card(item):
    dossier = item["scholar_dossier"]
    lines = [f"# Investigación · {item['title']}", "", f"Serie de {item['serie']}. Vestuario de Karlo · {item['npc_suit']}.",
             "", "## Consultas", "", *[f"- {q}" for q in dossier["queries"]],
             "", f"Google Scholar · {dossier['google_scholar_status']}", "", "## Evidencia seleccionada", ""]
    for paper in dossier["papers"]:
        lines.extend([f"- {paper['role']} · {paper['provider']} · [{paper['title']}]({paper['url']})",
                      "  " + paper["evidence"]])
    return "\n".join(lines) + "\n"
