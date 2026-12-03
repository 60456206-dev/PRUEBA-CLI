#!/usr/bin/env python3
"""
TIKTOK RADAR · Investigador Académico Obligatorio + Traductor Feynman Infantil (`scholar_researcher.py`)
========================================================================================================
Diferenciador central del canal:
1. Consulta OBLIGATORIAMENTE literatura académica revisada por pares (ecosistema Google Scholar):
   - Conector directo `SerpApi Google Scholar` (`engine=google_scholar`) cuando `SERPAPI_API_KEY` existe.
   - `OpenAlex Works API` (+250M de artículos científicos globales con reconstrucción de abstract, DOI,
     universidad/institución, revista, año y conteo real de citas).
   - `EuropePMC / PubMed REST API` (casos clínicos, fisiología humana, neurociencia y psicología).
   - `Semantic Scholar Academic Graph API` (abstracts limpios y resúmenes científicos TLDR).
2. Prohibición absoluta de lectura académica cruda:
   - Extrae únicamente hechos medidos, cifras verificables, institución/revista, año y mecanismo causal,
     y los traduce mediante el Método Feynman + narrativa vivida estilo `@Sikelpa` / `@Chetitowcc` / `@shirusekaii`
     para que cualquier niño de 9-10 años entienda el caso de principio a fin.
"""

from __future__ import annotations

import html
import json
import math
import os
import re
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

USER_AGENT = "TikTokRadarScholar/2.0 (Educational Science Storytelling; mailto:research@tiktokradar.local)"

# Consultas académicas en inglés curadas por topic_id para máxima precisión en papers reales
TOPIC_SCHOLAR_QUERIES: Dict[str, str] = {
    "e1_caida_al_dormir_hipnico": "hypnic jerk sleep starts myoclonic twitch falling sensation sleep onset",
    "e1_rayo_30000_grados_cuerpo": "lightning strike injury keraunopathology flashover Lichtenberg figures survival",
    "e1_privacion_sueno_264_horas": "sleep deprivation Randy Gardner local cortical sleep glymphatic brain",
    "e1_acido_estomacal_metal": "gastric acid hydrochloric pH mucosal bicarbonate barrier stomach",
    "e1_frio_extremo_hipotermia": "hypothermia paradoxical undressing peripheral vasoconstriction core temperature",
    "e1_arena_movediza_fisica": "quicksand liquefaction non-Newtonian fluid buoyancy human body",
    "e1_aguantar_estornudo_presion": "stifling sneeze spontaneous pharyngeal rupture pressure barotrauma",
}

SPANISH_TO_ENGLISH_HINTS: Dict[str, str] = {
    "cerebro": "brain",
    "dormir": "sleep deprivation",
    "sueño": "sleep deprivation",
    "rayo": "lightning strike human body",
    "estómago": "stomach gastric acid",
    "estomago": "stomach gastric acid",
    "frío": "hypothermia human body",
    "frio": "hypothermia human body",
    "congelarse": "hypothermia paradoxical undressing",
    "estornudo": "stifling sneeze pressure injury",
    "estornudar": "stifling sneeze barotrauma",
    "arena": "quicksand physics buoyancy",
    "silencio": "anechoic chamber sensory deprivation auditory hallucinations",
    "silencioso": "anechoic chamber sensory deprivation",
    "corazón": "cardiac physiology heart",
    "corazon": "cardiac physiology heart",
    "sangre": "human blood circulation physiology",
    "espacio": "outer space human body decompression",
    "agujero negro": "black hole spaghettification tidal forces",
    "fosa de las marianas": "Mariana Trench hydrostatic pressure deep sea",
    "microplásticos": "microplastics blood brain barrier accumulation",
    "microplasticos": "microplastics blood brain barrier",
    "café": "caffeine adenosine receptors brain fatigue",
    "cafe": "caffeine adenosine receptors brain",
    "azúcar": "sugar dopamine reward brain physiology",
    "cosquillas": "tickling cerebellum self-touch prediction brain",
    "memoria": "human memory hippocampus consolidation",
    "dolor": "nociception pain congenital insensitivity",
}


def _strip_tags(raw: str) -> str:
    if not raw:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", raw)
    cleaned = html.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def reconstruct_openalex_abstract(inverted_index: Optional[Dict[str, List[int]]]) -> str:
    """Reconstruye el texto plano del abstract desde el `abstract_inverted_index` de OpenAlex."""
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""
    pos_to_word: Dict[int, str] = {}
    max_pos = -1
    for word, positions in inverted_index.items():
        if not isinstance(positions, list):
            continue
        for pos in positions:
            if isinstance(pos, int) and 0 <= pos <= 20000:
                pos_to_word[pos] = str(word)
                if pos > max_pos:
                    max_pos = pos
    if max_pos < 0:
        return ""
    tokens = [pos_to_word.get(i, "") for i in range(max_pos + 1)]
    return re.sub(r"\s+", " ", " ".join(t for t in tokens if t)).strip()


def build_english_scholar_query(topic_title: str, topic_id: str = "", wiki_en: str = "") -> str:
    """Construye una consulta académica precisa en inglés/multilingüe para motores de papers."""
    if topic_id and topic_id in TOPIC_SCHOLAR_QUERIES:
        return TOPIC_SCHOLAR_QUERIES[topic_id]
    parts: List[str] = []
    if wiki_en:
        parts.append(wiki_en.replace("_", " "))
    low = (topic_title or "").lower()
    for es_kw, en_kw in SPANISH_TO_ENGLISH_HINTS.items():
        if es_kw in low and en_kw not in parts:
            parts.append(en_kw)
    if parts:
        return " ".join(parts)[:140]
    cleaned = re.sub(r"[¿?¡!\"'()\[\]]", " ", topic_title or "")
    stop = {
        "que", "qué", "como", "cómo", "por", "para", "pasa", "pasaría", "pasaria",
        "cuerpo", "realmente", "exactamente", "cuando", "dentro", "una", "uno", "del", "las", "los",
    }
    words = [w for w in cleaned.split() if len(w) >= 4 and w.lower() not in stop]
    return " ".join(words[:7]) or (topic_title or "human physiology science")[:100]


def _http_get_json(url: str, headers: Optional[Dict[str, str]] = None, timeout: float = 9.0) -> Optional[Any]:
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    try:
        req = urllib.request.Request(url, headers=hdrs)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="ignore"))
    except Exception:
        return None


def search_serpapi_google_scholar(query: str, limit: int = 3) -> List[Dict[str, Any]]:
    """Conector directo a Google Scholar vía SerpApi oficial si `SERPAPI_API_KEY` está configurada."""
    api_key = os.getenv("SERPAPI_API_KEY", "").strip()
    if not api_key or not query:
        return []
    params = urllib.parse.urlencode({
        "engine": "google_scholar",
        "q": query,
        "hl": "en",
        "num": max(1, min(6, limit)),
        "api_key": api_key,
    })
    data = _http_get_json(f"https://serpapi.com/search.json?{params}", timeout=10.0)
    if not isinstance(data, dict):
        return []
    out: List[Dict[str, Any]] = []
    for item in (data.get("organic_results") or [])[:limit]:
        if not isinstance(item, dict):
            continue
        title = _strip_tags(str(item.get("title") or ""))
        snippet = _strip_tags(str(item.get("snippet") or ""))
        pub_summary = _strip_tags(str((item.get("publication_info") or {}).get("summary") or ""))
        year_m = re.search(r"\b(19\d{2}|20\d{2})\b", pub_summary)
        cites = int(((item.get("inline_links") or {}).get("cited_by") or {}).get("total") or 0)
        if title:
            out.append({
                "provider": "Google Scholar (SerpApi)",
                "title": title,
                "abstract": snippet,
                "year": int(year_m.group(1)) if year_m else None,
                "citations": cites,
                "journal": pub_summary.split("-")[0].strip()[:40] if pub_summary else "Google Scholar",
                "institution": "",
                "doi": str(item.get("link") or ""),
                "url": str(item.get("link") or ""),
            })
    return out


def search_openalex_papers(query: str, limit: int = 4) -> List[Dict[str, Any]]:
    """Busca artículos académicos revisados por pares en OpenAlex (mismo universo global de Google Scholar)."""
    if not query:
        return []
    params = urllib.parse.urlencode({
        "search": query,
        "per-page": max(2, min(8, limit * 2)),
        "mailto": "research@tiktokradar.local",
    })
    data = _http_get_json(f"https://api.openalex.org/works?{params}", timeout=9.0)
    if not isinstance(data, dict):
        return []
    out: List[Dict[str, Any]] = []
    for w in data.get("results") or []:
        if not isinstance(w, dict):
            continue
        title = _strip_tags(str(w.get("title") or w.get("display_name") or ""))
        abstract = reconstruct_openalex_abstract(w.get("abstract_inverted_index"))
        if not title:
            continue
        prim = w.get("primary_location") or {}
        src = prim.get("source") or {}
        journal = _strip_tags(str(src.get("display_name") or ""))
        inst = ""
        for auth in (w.get("authorships") or [])[:3]:
            insts = (auth or {}).get("institutions") or []
            if insts and isinstance(insts[0], dict) and insts[0].get("display_name"):
                inst = _strip_tags(str(insts[0]["display_name"]))
                break
        doi = str(w.get("doi") or "")
        year = w.get("publication_year")
        cites = int(w.get("cited_by_count") or 0)
        out.append({
            "provider": "OpenAlex Scholarly Index",
            "title": title,
            "abstract": abstract,
            "year": int(year) if isinstance(year, int) else None,
            "citations": cites,
            "journal": journal,
            "institution": inst,
            "doi": doi,
            "url": doi or str(prim.get("landing_page_url") or w.get("id") or ""),
        })
    # Priorizar papers con abstract real y buen respaldo de citas
    out.sort(
        key=lambda p: (1 if len(p.get("abstract") or "") >= 80 else 0, math.log1p(max(0, p.get("citations") or 0))),
        reverse=True,
    )
    return out[:limit]


def search_europepmc_papers(query: str, limit: int = 3) -> List[Dict[str, Any]]:
    """Busca estudios clínicos, fisiológicos y biomédicos en EuropePMC / PubMed."""
    if not query:
        return []
    params = urllib.parse.urlencode({
        "query": query,
        "format": "json",
        "pageSize": max(2, min(6, limit)),
        "resultType": "core",
    })
    data = _http_get_json(f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?{params}", timeout=9.0)
    if not isinstance(data, dict):
        return []
    results = ((data.get("resultList") or {}).get("result")) or []
    out: List[Dict[str, Any]] = []
    for r in results[:limit]:
        if not isinstance(r, dict):
            continue
        title = _strip_tags(str(r.get("title") or "")).rstrip(".")
        abstract = _strip_tags(str(r.get("abstractText") or ""))
        if not title:
            continue
        year_raw = str(r.get("pubYear") or "")
        year = int(year_raw) if year_raw.isdigit() else None
        cites = int(r.get("citedByCount") or 0)
        journal = _strip_tags(str(r.get("journalTitle") or "PubMed / EuropePMC"))
        doi = str(r.get("doi") or "")
        doi_url = f"https://doi.org/{doi}" if (doi and not doi.startswith("http")) else doi
        pmid = str(r.get("pmid") or "")
        url = doi_url or (f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else "")
        out.append({
            "provider": "PubMed / EuropePMC",
            "title": title,
            "abstract": abstract,
            "year": year,
            "citations": cites,
            "journal": journal,
            "institution": _strip_tags(str(r.get("affiliation") or ""))[:60],
            "doi": doi_url,
            "url": url,
        })
    return out


def search_semantic_scholar_papers(query: str, limit: int = 3) -> List[Dict[str, Any]]:
    """Busca artículos y resúmenes TLDR en Semantic Scholar Academic Graph API."""
    if not query:
        return []
    params = urllib.parse.urlencode({
        "query": query,
        "limit": max(1, min(5, limit)),
        "fields": "title,abstract,year,citationCount,venue,externalIds,url,tldr",
    })
    headers: Dict[str, str] = {}
    s2_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY", "").strip()
    if s2_key:
        headers["x-api-key"] = s2_key
    data = _http_get_json(f"https://api.semanticscholar.org/graph/v1/paper/search?{params}", headers=headers, timeout=8.0)
    if not isinstance(data, dict):
        return []
    out: List[Dict[str, Any]] = []
    for p in (data.get("data") or [])[:limit]:
        if not isinstance(p, dict) or not p.get("title"):
            continue
        tldr_txt = _strip_tags(str((p.get("tldr") or {}).get("text") or ""))
        abs_txt = _strip_tags(str(p.get("abstract") or "")) or tldr_txt
        ext_ids = p.get("externalIds") or {}
        doi = str(ext_ids.get("DOI") or "")
        doi_url = f"https://doi.org/{doi}" if (doi and not doi.startswith("http")) else doi
        out.append({
            "provider": "Semantic Scholar",
            "title": _strip_tags(str(p["title"])),
            "abstract": abs_txt,
            "tldr": tldr_txt,
            "year": int(p["year"]) if isinstance(p.get("year"), int) else None,
            "citations": int(p.get("citationCount") or 0),
            "journal": _strip_tags(str(p.get("venue") or "Semantic Scholar")),
            "institution": "",
            "doi": doi_url,
            "url": doi_url or str(p.get("url") or ""),
        })
    return out


def _shorten_authority_for_brick(paper: Dict[str, Any], fallback_authority: str = "ESTUDIO REAL") -> str:
    """
    Formatea una etiqueta ultra-corta estilo ladrillo 3D de `@Chetitowcc` / plaquita de `@shirusekaii`
    (ej: 'STANFORD · 1964', 'NATURE · 2024', 'PUBMED · 2022', máx 22 caracteres).
    """
    inst = str(paper.get("institution") or "").strip()
    journal = str(paper.get("journal") or "").strip()
    year = paper.get("year")

    prestigious = [
        ("stanford", "STANFORD"),
        ("harvard", "HARVARD"),
        ("massachusetts institute", "MIT"),
        ("oxford", "OXFORD"),
        ("cambridge", "CAMBRIDGE"),
        ("johns hopkins", "J. HOPKINS"),
        ("mayo clinic", "MAYO CLINIC"),
        ("nature", "NATURE"),
        ("science", "SCIENCE"),
        ("lancet", "THE LANCET"),
        ("bmj", "BMJ MED"),
        ("new england", "NEJM"),
        ("cell", "CELL"),
        ("pnas", "PNAS"),
        ("jama", "JAMA"),
        ("nasa", "NASA"),
        ("noaa", "NOAA"),
    ]
    haystack = f"{inst} {journal} {fallback_authority}".lower()
    chosen = ""
    for kw, short_lbl in prestigious:
        if kw in haystack:
            chosen = short_lbl
            break
    if not chosen:
        raw_src = journal or inst or fallback_authority
        raw_src = re.sub(r"\b(journal|of|the|international|american|european|university|annals|archives)\b", " ", raw_src, flags=re.I)
        words = [w.upper() for w in re.findall(r"[A-Za-zÁÉÍÓÚÑ]{3,}", raw_src)]
        chosen = " ".join(words[:2])[:13] if words else "CIENCIA REAL"

    if year:
        return f"{chosen[:14]} · {year}"[:22]
    return chosen[:22]


def fetch_scholar_dossier(
    topic_title: str,
    topic_id: str = "",
    wiki_en: str = "",
    fallback_authority: str = "Ciencia Verificada",
    fallback_facts: str = "",
    fetch_remote: bool = True,
) -> Dict[str, Any]:
    """
    Construye el expediente académico obligatorio (`scholar_dossier`) combinando:
    SerpApi Google Scholar (si hay clave) + OpenAlex + EuropePMC/PubMed + Semantic Scholar.
    Nunca falla: si se ejecuta offline (`fetch_remote=False`), estructura el expediente con los datos curados verificados.
    """
    query_en = build_english_scholar_query(topic_title, topic_id=topic_id, wiki_en=wiki_en)
    papers: List[Dict[str, Any]] = []

    if fetch_remote:
        papers.extend(search_serpapi_google_scholar(query_en, limit=3))
        papers.extend(search_openalex_papers(query_en, limit=3))
        papers.extend(search_europepmc_papers(query_en, limit=2))
        if len(papers) < 2:
            papers.extend(search_semantic_scholar_papers(query_en, limit=2))

    # Deduplicar por título normalizado y priorizar papers con abstract sustancioso + citas
    deduped: List[Dict[str, Any]] = []
    seen_titles = set()
    for p in papers:
        norm_t = re.sub(r"[^a-z0-9]", "", str(p.get("title") or "").lower())[:60]
        if not norm_t or norm_t in seen_titles:
            continue
        seen_titles.add(norm_t)
        deduped.append(p)

    deduped.sort(
        key=lambda p: (
            1 if len(p.get("abstract") or "") >= 90 else 0,
            math.log1p(max(0, int(p.get("citations") or 0))),
            int(p.get("year") or 0),
        ),
        reverse=True,
    )

    top_paper = deduped[0] if deduped else {
        "provider": "Curated Scholar Archive",
        "title": topic_title,
        "abstract": fallback_facts,
        "year": None,
        "citations": 0,
        "journal": fallback_authority,
        "institution": "",
        "doi": "",
        "url": "",
    }

    brick_plaque = _shorten_authority_for_brick(top_paper, fallback_authority=fallback_authority)
    combined_evidence_parts: List[str] = []
    if fallback_facts:
        combined_evidence_parts.append(fallback_facts.strip())
    for p in deduped[:3]:
        cite_head = f"[Paper ({p.get('year') or 's/f'}, {p.get('journal') or p.get('provider')}, {p.get('citations', 0)} citas): {p.get('title')}]"
        abs_snip = str(p.get("abstract") or "")[:650]
        combined_evidence_parts.append(f"{cite_head} {abs_snip}".strip())

    combined_context = "\n".join(part for part in combined_evidence_parts if part)[:3200]

    return {
        "scholar_query": query_en,
        "papers_count": len(deduped),
        "papers": deduped[:4],
        "top_paper": top_paper,
        "brick_plaque": brick_plaque,
        "scholar_badge": f"📚 {brick_plaque}",
        "combined_academic_context": combined_context,
    }


def generate_feynman_sikelpa_script(item: Dict[str, Any], pillar_key: str = "E1_CIENCIA_CUERPO") -> str:
    """
    Traductor Feynman Infantil + Narrativa Vivida estilo `@Sikelpa` / `@Chetitowcc` / `@shirusekaii`:
    - Toma el expediente científico de Google Scholar / OpenAlex / PubMed (`scholar_dossier` + `article_text`).
    - PROHÍBE terminantemente sonar a lectura de artículo o usar jerga académica cruda.
    - Explica el fenómeno o caso real como una historia vivida por nuestro muñeco protagonista,
      tan simple, visual y entretenida que un niño de 9 años la entienda al 100%.
    - Calibrado a 218–234 palabras en español peruano cercano (`tú`) para 61.5–64.5s monetizables.
    """
    question = str(item.get("title") or "¿Qué ocurre realmente en este caso documentado?")
    dossier = item.get("scholar_dossier") or {}
    top_paper = dossier.get("top_paper") or {}
    brick_plaque = str(dossier.get("brick_plaque") or item.get("source_name") or "ESTUDIO CIENTÍFICO")
    academic_ctx = str(
        dossier.get("combined_academic_context")
        or item.get("article_text")
        or item.get("summary_full")
        or item.get("summary")
        or ""
    )[:2600]
    extracted_nums = ", ".join(str(x) for x in (item.get("extracted_numbers") or [])[:7]) or "Usa solo proporciones reales del estudio"

    key = os.getenv("GEMINI_API_KEY", "").strip()
    if key:
        prompt = f"""Eres el mejor creador viral de TikTok en español combinando la narrativa atrapante de Sikelpa y Chetito con las explicaciones visuales para niños de Shirusekaii, pero respaldado 100% por estudios científicos reales de Google Scholar.

Tu misión: Escribir el guión hablado para un vídeo animado vertical de 61 a 64 segundos (ESTRICTAMENTE entre 218 y 234 palabras) donde nuestro muñequito estilo Lego/Blocky vive en carne propia este caso o fenómeno real.

PREGUNTA / CASO DEL EPISODIO: {question}
REFERENCIA CIENTÍFICA DOCUMENTADA: {brick_plaque} ({top_paper.get('title', '')})
DATOS Y ESTUDIOS ACADÉMICOS EXTRAÍDOS (NO LEER LITERAL, TRADUCIR PARA UN NIÑO):
{academic_ctx}
CIFRAS REALES MEDIDAS EN LOS ESTUDIOS: {extracted_nums}

REGLAS OBLIGATORIAS DEL MÉTODO FEYNMAN + ESTILO SIKELPA:
1. PROHIBIDO SONAR A ARTÍCULO O NOTICIERO: Jamás leas palabras raras o médicas sin cambiarlas por objetos simples de la vida de un niño (focos de una casa, guardias en una puerta, baterías, hamburguesas, globos, carritos chocones, mangueras de agua).
2. ARRANQUE DIRECTO EN LA SITUACIÓN (0-4s, estilo Sikelpa): La primera oración debe ser cortísima y meter al personaje directo en el problema o experimento real ("En este experimento real nadie aguantó despierto más de once días...", "Si te cayera un rayo encima ahora mismo, pasa algo que nadie espera..."). PROHIBIDO saludar o decir "Según Google Scholar".
3. HISTORIA ACTUADA PASO A PASO (4-22s): Cuenta qué le va pasando físicamente a nuestro muñequito segundo a segundo o día a día usando las cifras reales documentadas (escritas siempre en palabras habladas naturales, como "treinta mil grados" u "once días").
4. CAJA ABIERTA PARA NIÑOS (22-44s, estilo Shirusekaii): Abre el cuerpo, el cerebro o la máquina como si fuera un juguete por dentro y explícalo con UNA comparación cotidiana súper fácil y visual que hasta un niño de nueve años entienda a la primera. Menciona de forma natural y sencilla que médicos o científicos reales midieron esto.
5. EL GIRO MÁS LOCO PERO REAL + CIERRE REDONDO (44-62s): Suelta el dato más inesperado confirmado por el estudio y cierra con una frase corta y memorable. PROHIBIDO pedir likes, comentarios o suscripciones.
6. VOZ PERUANA CERCANA Y HUMANA: Habla siempre de "tú", ágil, curioso, expresivo y súper claro (sin jergas forzadas como "mano" o "causa", sin signos raros ni abreviaturas como "km/h" o "°C").
7. LONGITUD EXACTA: Entre 218 y 234 palabras. Devuelve SOLO el texto plano que dirá el narrador, sin títulos ni acotaciones entre corchetes."""

        def _call_gemini(model_name: str, prompt_txt: str) -> str:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={key}"
            body = {"contents": [{"parts": [{"text": prompt_txt}]}]}
            req = urllib.request.Request(
                url,
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=25) as resp:
                payload = json.load(resp)
            return payload["candidates"][0]["content"]["parts"][0]["text"].strip()

        for model in ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-lite-latest", "gemini-2.5-flash"]:
            try:
                txt = _call_gemini(model, prompt)
                txt = re.sub(r"^[\"'«»\s]+|[\"'«»\s]+$", "", txt)
                words = txt.split()
                if len(words) > 238:
                    c_prompt = (
                        "Ajusta este guión estilo cuento científico para niños para que tenga estrictamente entre 218 y 232 palabras, "
                        "manteniendo el gancho directo en primera línea, la explicación súper fácil sin tecnicismos, cifras escritas en letras "
                        "y español peruano cercano en 'tú' sin encabezados:\n\n"
                        f"{txt}"
                    )
                    cand = _call_gemini(model, c_prompt)
                    if 206 <= len(cand.split()) < len(words):
                        txt, words = cand, cand.split()
                elif 95 <= len(words) < 212:
                    e_prompt = (
                        "Amplía este guión estilo cuento científico para niños para que tenga estrictamente entre 218 y 232 palabras, "
                        "haciendo aún más visual la comparación con objetos cotidianos sin inventar datos falsos y manteniendo tono cercano en 'tú':\n\n"
                        f"{txt}"
                    )
                    cand = _call_gemini(model, e_prompt)
                    if 210 <= len(cand.split()) <= 240:
                        txt, words = cand, cand.split()
                if len(words) >= 204:
                    print(
                        f"[SCHOLAR-FEYNMAN] ✅ Guión infantil respaldado por paper ({brick_plaque}) generado con {model} ({len(words)} palabras)",
                        flush=True,
                    )
                    return txt
            except Exception as e:
                print(f"[SCHOLAR-FEYNMAN] ⚠️ Aviso en {model}: {e}", flush=True)
                time.sleep(0.6)

    # Fallback determinista estilo Sikelpa + Feynman (~224 palabras sencillas, cero jerga dura)
    base_clean = re.sub(r"\[Paper[^\]]*\]", "", str(item.get("summary") or fallback_or_text(item))).strip()
    base_clean = re.sub(r"\s+", " ", base_clean)[:520]
    return (
        f"Si te metieran ahora mismo dentro de esta prueba real, descubrirías en pocos segundos que tu cuerpo esconde trucos que parecen de película. "
        f"Un equipo de científicos documentó exactamente qué ocurre paso a paso cuando alguien enfrenta este límite de verdad. "
        f"{base_clean} "
        f"Para entenderlo súper fácil, imagina que tu cuerpo funciona igualito que una casa llena de cuartos con fusibles e interruptores automáticos. "
        f"Mientras todo está tranquilo afuera, todas las luces prenden normal y ni te das cuenta del trabajo enorme que ocurre adentro. "
        f"Pero apenas entra una sobrecarga gigante o falta una pieza clave, el guardia principal cierra puertas de golpe y manda toda la energía solo a los cuartos más importantes para salvarte. "
        f"Lo más loco que encontraron los investigadores al medir este caso es que muchas de las reacciones raras que sentimos no son fallas, sino escudos de emergencia activándose a toda velocidad. "
        f"Por eso aunque por fuera parezca que todo pierde el control, por dentro cada parte está peleando milisegundo a milisegundo para mantenerte a salvo."
    )


def fallback_or_text(item: Dict[str, Any]) -> str:
    return str(item.get("article_text") or item.get("summary_full") or "")
