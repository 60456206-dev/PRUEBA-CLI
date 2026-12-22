"""Selección de temas, investigación y ficha editorial de Karlo."""
import json
import re

from scholar_researcher import ScriptReviewError
from karlo_voice import ITALIAN_OPENING, SERIES_GREETING

# La consulta de mecanismo se complementa con otra búsqueda sobre contexto.
CATALOGO = {
    "paradoja": [
        ("¿Por qué añadir una carretera puede alargar el viaje de todos?", "Braess paradox", "chaleco de movilidad"),
        ("¿Cómo pueden coincidir dos cumpleaños en un grupo de veintitrés?", "Birthday problem", "delantal de organizadora"),
        ("¿Por qué cambia una comparación al juntar dos grupos?", "Simpson's paradox", "bata de estadística"),
        ("¿Por qué el cielo es oscuro de noche si hay tantas estrellas?", "Olbers' paradox", "abrigo de observatorio"),
        ("¿Cómo puede un sólido rodar cuesta arriba a simple vista?", "Uphill roller", "overol de taller"),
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
    "paradoja": "Resuelve una sola paradoja. Haz visible la intuición que falla con un caso pequeño que se pueda seguir paso a paso. Explica qué se pasó por alto. Incluye el origen cuando ayude y exista respaldo. En probabilidades, distingue el ejemplo de la probabilidad general.",
    "ingenieria": "Construye una maqueta virtual por pasos. Compara el estado inicial con el resultado de una sola intervención. Si los pasajes solo documentan el funcionamiento, parte del mecanismo en reposo y activa su entrada. Sigue la transmisión hasta la salida. Reserva las variaciones de diseño o rendimiento para fuentes que comparen esas condiciones expresamente.",
}
PILAR = {"paradoja": "E4_ESPACIO_PARADOJAS", "ingenieria": "E3_INGENIERIA_MENTE"}

# Cada tramo contiene exclusivamente palabras pronunciadas. El orden no depende
# del orden de las propiedades en la respuesta del proveedor.
DISCOVERY_STAGES = ("prediccion", "experimento", "resultado", "explicacion", "reto")
# Palabras antes del saludo grabado. La duración válida se mide en la toma real.
MIN_DISCOVERY_WORDS = 165
DISCOVERY_WORD_RANGE = (170, 180)
DISCOVERY_SCHEMA = {
    "type": "OBJECT",
    "properties": {stage: {"type": "STRING"} for stage in DISCOVERY_STAGES},
    "required": list(DISCOVERY_STAGES),
}
EVIDENCE_STAGES = ("resultado", "explicacion", "reto")
AUDIT_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "primera_respuesta": {"type": "STRING", "description": "Primera oración literal del GUION que revela qué ocurrió."},
        "solucion_reto": {"type": "STRING", "description": "Responde al reto y explica por qué en una frase sencilla usando solo el guion. Deja vacío si falta algún paso."},
        **{stage: {"type": "STRING", "description": f"Una o más oraciones completas y literales de las REFERENCIAS que respalden {stage}. "
                   "Conserva su idioma. Campo vacío si falta respaldo."} for stage in EVIDENCE_STAGES},
        "relacion_directa": {"type": "BOOLEAN"},
        "observaciones": {"type": "STRING"},
        "dictamen": {"type": "STRING", "enum": ["RESPALDADO", "REVISAR"]},
    },
    "required": ["primera_respuesta", "solucion_reto", *EVIDENCE_STAGES, "relacion_directa", "observaciones", "dictamen"],
}
AUDIT_DIRECTIONS = """Devuelve JSON. Lee el GUION desde el comienzo. Identifica la pregunta inicial y copia en primera_respuesta la PRIMERA oración completa del GUION que permite saber la respuesta, con su puntuación. Cuenta también una revelación indirecta antes de la conclusión. Si falta, deja el campo vacío.
Comprueba primero qué entendería un niño de siete años al oírlo una sola vez, sin ver el título, las referencias ni las notas de producción. Marca REVISAR si falla cualquiera de estas pruebas y cita en observaciones la frase concreta y el paso que falta.
- ¿La primera acción muestra el fenómeno? ¿Antes de pedir una predicción ya se sabe qué objeto seguir y qué dos posibilidades comparar? Descarta entradas al lugar, saludos adicionales o montaje de piezas que retrasan la prueba.
- ¿Se reconoce la misma pieza por su nombre durante la prueba y la explicación? ¿La pista se presenta antes del cambio que permite medir? Si aparece después del primer intento, exige que Karlo repita la prueba con esa pista.
- ¿Se puede volver a contar qué cambió y por qué con palabras del guion? Rechaza jerga sin explicación previa, analogías que sustituyan la causa, saltos lógicos, adornos y frases añadidas solo para alargar.
Resuelve el reto final en solucion_reto como lo contaría el niño. Da la respuesta y su causa en una frase. Si basta recordar un color, si requiere conocimientos ajenos a la explicación o si introduce otro mecanismo, deja la solución vacía y pide una aplicación concreta de lo demostrado.
Extrae las tres citas de evidencia exclusivamente de las REFERENCIAS. El GUION es el objeto de revisión y nunca sirve como fuente.
- En resultado copia de una fuente la frase original que respalda el cambio observado al modificar la condición elegida.
- En explicacion copia el pasaje que demuestra la causa y en reto el que permite resolver la nueva pregunta.
- Para cada cita copia una o más oraciones completas y consecutivas del mismo pasaje, con su puntuación e idioma originales. Descarta extractos cortados y puntos suspensivos, incluso si aparecen en la fuente. Omite título y enlace.
- La cita debe expresar la relación física o lógica que justifica el paso. Nombrar el fenómeno, formular la pregunta o anunciar que un estudio propone una solución es insuficiente. Si falta respaldo explícito, deja el campo vacío y marca REVISAR.
- Contrasta cada afirmación, incluso las condiciones iniciales, los supuestos de la pregunta y lo que implica una comparación. Comprueba si las fuentes conectan precisamente la condición que cambia con el efecto observado. Una descripción de cómo funciona un mecanismo no permite deducir por sí sola cómo variará su rendimiento al modificar sus dimensiones. Si el guion afirma que una magnitud permanece constante, incluye la condición en la cita correspondiente. No completes con conocimientos externos.
- Solo si todas las relaciones están justificadas, marca relacion_directa=true. Si cualquier criterio falla, usa dictamen REVISAR y detalla en observaciones qué falla y qué cambio sí avalan los pasajes. Para aprobar, usa dictamen RESPALDADO y observaciones vacías."""
DISCOVERY_DIRECTIONS = f"""Escribe de {DISCOVERY_WORD_RANGE[0]} a {DISCOVERY_WORD_RANGE[1]} palabras sin contar el saludo grabado. El mínimo es {MIN_DISCOVERY_WORDS}. Si el mecanismo necesita más pasos, conserva los necesarios.
Karlo juega a descubrir una sola cosa con un niño de siete años. El niño debe poder contar en sus palabras qué pasó y por qué tras oírlo una vez. Usa palabras de casa, frases cortas y una acción visible por frase. Conserva el mismo nombre para cada pieza y señal. Explica primero con algo que se ve y omite los términos técnicos prescindibles.
Escribe en español claro de tú. Las preguntas, la causa y el reto se entienden íntegramente en español. Karlo habla con acento italiano. Si encaja, integra una reacción breve como «Mamma mia,» o «Ecco,» en una frase de acción después del hallazgo. No la dejes como frase aislada. El saludo italiano se añade aparte.
Entrega un objeto JSON con cinco textos de locución en este orden. Como guía, reparte unas 23 palabras en la predicción, 18 en la prueba, 28 en el resultado, 91 en la explicación y 15 en el reto. Usa el tiempo para que el niño compare, compruebe y descubra la causa. Evita repetir oraciones o rellenar.
- prediccion. El saludo ya está grabado. Empieza con «¡Mira esto!» y una acción de Karlo que muestre de inmediato el fenómeno en su lugar. La maqueta ya está lista. Nombra el objeto y da una pista visible para elegir entre dos posibilidades. Solo entonces haz una pregunta breve y reserva la respuesta. Máximo 35 palabras.
- experimento. En primera persona, señala una referencia que quede fija y qué mirar mientras intervienes. Evita preparativos. Termina al hacer la única intervención. Reserva todo efecto para el resultado.
- resultado. Intenta llegar aquí en el primer cuarto del episodio. Abre con una oración completa que nombre la pieza y el cambio visible. Deja tiempo para observar el recorrido. Karlo reacciona a la sorpresa y compara con la pista antes de explicar la causa.
- explicacion. Vuelve al momento decisivo y demuéstralo despacio con la misma pieza y referencia. Haz una comparación visual familiar cuando ayude. Di «imagina» o «se parece a», explica qué corresponde a qué y vuelve a la maqueta. Une cada efecto a su causa en palabras sencillas. Conserva las condiciones que hacen posible la prueba. Evita inventar cifras, velocidades, presiones o supuestos de uniformidad.
- reto. Cierra con una pregunta breve que cambie una condición respaldada y se resuelva aplicando lo aprendido. Evita pedir comentarios o preguntar de qué color era una señal.
Cada texto va sin rótulos, notas de actuación ni una segunda presentación. Escribe todas las preguntas con ¿ y ?."""


def _unique_stages(pairs):
    stages = dict(pairs)
    if len(stages) != len(pairs):
        raise ValueError("Hay un tramo repetido. Entrega una sola versión de cada etapa.")
    return stages


def _words(text):
    return re.findall(r"[^\W_]+", text.casefold())


def _check_repetition(parts):
    """La repetición de una oración no debe servir para alcanzar el mínimo de locución."""
    seen = set()
    for stage, text in parts.items():
        for sentence in re.split(r"[.!?]+\s+|[.!?]+$", text):
            words = tuple(_words(sentence))
            # Se puede repetir una exclamación breve al ver el resultado.
            if len(words) < 6:
                continue
            if words in seen:
                raise ValueError(f"Frase repetida en {stage}: «{sentence[:120]}». Muestra un paso nuevo "
                                 "de la causa o una comparación visible en la misma maqueta.")
            seen.add(words)


# Evitar que una cita sobre el funcionamiento general se tome por una medición
# de régimen uniforme. Los pasajes de esta serie suelen venir en inglés o español.
_QUANTITIES = {
    "velocidad": r"velocidad|speed|velocity|rpm",
    "giro": r"giro|rotación|rotation|speed|rpm",
    "rotación": r"giro|rotación|rotation|speed|rpm",
    "presión": r"presión|pressure",
    "caudal": r"caudal|flow rate|discharge",
    "potencia": r"potencia|power",
    "aceleración": r"aceleración|acceleration",
}


def _check_constant_values(text, quote):
    names = "|".join(_QUANTITIES)
    for quantity, terms in _QUANTITIES.items():
        if not re.search(rf"\b{quantity}\b(?:(?!\b(?:{names})\b)[^.!?;]){{0,40}}\b(?:constante|uniforme)\b", text, re.I):
            continue
        if not any(re.search(rf"\b(?:{terms})\b", clause, re.I)
                   and re.search(r"\b(?:constant[e]?|uniform[e]?|steady|unchanged)\b", clause, re.I)
                   for clause in re.split(r"[.!?;]", quote)):
            raise ValueError(f"La cita no indica {quantity} constante. Limita el guion al efecto observado "
                             "sin atribuirle uniformidad.")


def _complete_quote(text, passages):
    """Exigir oraciones íntegras incluso cuando el buscador devuelve un recorte literal."""
    if len(text) < 20 or re.search(r"[…⋯]|\.\s*\.\s*\.", text):
        return False
    initial = text.lstrip("«“‘\"'¡¿([")[:1]
    if not (initial.isupper() or initial.isdigit()):
        return False
    closing = r"""[»”’"')\]]*"""
    if not re.search(rf"[.!]{closing}$", text):
        return False
    # Descarta recortes que empiezan dentro de una frase o terminan en el punto de un decimal.
    literal = re.compile(rf"(?:^|(?<!\.)[.!?]{closing} ){re.escape(text)}(?= |$)")
    return any(literal.search(passage) for passage in passages)


def review_evidence(raw, reference_pack, parts):
    """Comprobar las citas contra los pasajes enviados, sin admitir un visto bueno aislado."""
    try:
        report = json.loads(raw, object_pairs_hook=_unique_stages)
    except ValueError as exc:
        if raw.strip().upper().startswith(("REVISAR", "RESPALDADO")):
            raise ValueError("Dictamen sin citas verificables. " + raw[:700]) from exc
        raise ValueError("La auditoría necesita un dictamen y tres citas verificables.") from exc
    if not isinstance(report, dict) or set(report) != set(AUDIT_SCHEMA["required"]):
        raise ValueError("Faltan campos o hay reservas adicionales en el dictamen.")
    notes = report["observaciones"]
    if (report["dictamen"] != "RESPALDADO" or report["relacion_directa"] is not True
            or not isinstance(notes, str) or notes.strip()):
        raise ValueError(str(notes or "Falta una relación directa entre la prueba y las fuentes.")[:700])
    # El auditor lee el guion corrido, sin conocer dónde se programó la revelación.
    answer = report["primera_respuesta"]
    answer = " ".join(answer.split()) if isinstance(answer, str) else ""
    first = re.split(r"(?<=[.!?])\s+", parts["resultado"], maxsplit=1)[0]
    if (answer != first
            or answer.casefold() in (parts["prediccion"] + " " + parts["experimento"]).casefold()):
        raise ValueError("Reserva la respuesta para la primera frase del resultado. Termina el experimento "
                         f"al intervenir. La primera respuesta que se detectó fue «{answer[:200]}».")
    solution = report["solucion_reto"]
    if not isinstance(solution, str) or not re.search(r"\w", solution) or "?" in solution:
        raise ValueError("El reto necesita una solución concreta que se deduzca de la explicación.")
    # Elegir literalmente una opción («el punto rojo») no demuestra que se entienda el porqué.
    answer_words = " ".join(_words(solution))
    if not answer_words or f" {answer_words} " in " " + " ".join(_words(parts["reto"])) + " ":
        raise ValueError("La solución solo repite una opción del reto. Resuelve la pregunta y explica la causa "
                         "en una frase sencilla a partir de la prueba.")
    # Los encabezados identifican al proveedor y la URL. No son evidencia del fenómeno.
    passages = [" ".join(block.split()) for block in re.split(r"(?m)^\[[^\n]+\]\n", reference_pack)]
    evidence = {}
    for stage in EVIDENCE_STAGES:
        quote = report[stage]
        text = " ".join(quote.split()) if isinstance(quote, str) else ""
        if not _complete_quote(text, passages):
            raise ValueError(f"Falta una cita literal verificable para {stage}. Usa oraciones completas sin "
                             "recortes ni puntos suspensivos que expliquen la relación entre causa y efecto.")
        if stage in ("resultado", "explicacion"):
            _check_constant_values(parts[stage], text)
        evidence[stage] = text
    return evidence


class DiscoveryTooShort(ValueError):
    """Guion ya estructurado que aún necesita desarrollar la explicación."""

    schema = {"type": "OBJECT", "properties": {"ampliacion": {"type": "STRING"}},
              "required": ["ampliacion"]}

    def __init__(self, parts, message):
        super().__init__(message)
        self.parts = parts

    def extend(self, raw):
        fragment = json.loads(raw, object_pairs_hook=_unique_stages)
        if not isinstance(fragment, dict) or set(fragment) != {"ampliacion"}:
            raise ValueError("Entrega únicamente la ampliación solicitada.")
        extra = fragment["ampliacion"]
        if not isinstance(extra, str) or not extra.strip():
            raise ValueError("Faltan las frases nuevas de la explicación.")
        extended = {**self.parts, "explicacion": self.parts["explicacion"] + " " + extra.strip()}
        _check_repetition(extended)
        return json.dumps(extended, ensure_ascii=False)


def read_discovery(raw):
    """Verificar la estructura antes de auditar contenido y pasar el texto a locución."""
    try:
        data = json.loads(raw, object_pairs_hook=_unique_stages)
    except json.JSONDecodeError as exc:
        raise ValueError("Entrega los cinco tramos en un único objeto JSON válido.") from exc
    if not isinstance(data, dict) or data.keys() != set(DISCOVERY_STAGES):
        raise ValueError("El guion necesita exactamente estos tramos: " + ", ".join(DISCOVERY_STAGES))
    parts = {}
    for stage in DISCOVERY_STAGES:
        value = data[stage]
        text = " ".join(value.split()) if isinstance(value, str) else ""
        if stage == "prediccion":
            # El saludo se graba aparte. Retirar una única presentación inicial
            # antes de medir y auditar el texto que realmente se leerá.
            text = ITALIAN_OPENING.sub("", text)
            intro = re.match(r"^(¡Mira esto! )?(?:Yo )?Soy Karlo(?:[.!] |, (?:y )?| y )", text, re.I)
            if intro:
                rest = text[intro.end():]
                text = (intro[1] or "") + rest[:1].upper() + rest[1:]
        if not text or text[-1] not in ".!?" or not re.search(r"[a-záéíóúñ]", text, re.I):
            raise ValueError(f"Falta la locución completa y puntuada de {stage}.")
        if re.search(r"\[|\]|\*|\bCiao\b|\b(?:soy|me llamo|mi nombre es) (?:Karlo|Miga)\b|"
                     r"\(\s*(?:pausa|silencio|susurra|sonr[ií]e|r[ií]e|con asombro|con sorpresa)\b|"
                     r"\b(?:Karlo|Miga|narrador|predicci[oó]n|experimento|resultado|explicaci[oó]n|reto)\s*:|"
                     r"presento (?:primero )?la función|(?:su )?consecuencia visible|la función buscada|"
                     r"(?:el )?supuesto oculto|la predicción lógica indica|cambio una variable", text, re.I):
            raise ValueError(f"Reemplaza rótulos, saludos o instrucciones en {stage} por acciones concretas.")
        # La primera pausa de reflexión de Puck sigue al primer signo de cierre.
        questions = re.findall(r"¿[^¿?]*\?", text)
        if (len(questions) != text.count("¿") or len(questions) != text.count("?")
                or any(not re.search(r"[^\W_]", question) for question in questions)):
            raise ValueError(f"Escribe preguntas completas entre ¿ y ? en {stage}.")
        if stage == "prediccion" and len(questions) != 1:
            raise ValueError("Reserva la única pregunta de la apertura para el final de la predicción.")
        if stage == "resultado":
            first = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)[0]
            if len(first.split()) < 2 or first.endswith("?"):
                raise ValueError("Abre el resultado con una oración que nombre la pieza y el cambio visible. "
                                 "Evita preguntas e interjecciones sueltas en ese primer plano.")
        if stage in ("prediccion", "reto") and not text.endswith("?"):
            raise ValueError(f"Termina {stage} con una pregunta concreta entre ¿ y ?.")
        parts[stage] = text
    if not parts["prediccion"].casefold().startswith("¡mira esto! "):
        raise ValueError("Comienza con ¡Mira esto! y pasa directamente a la acción, sin presentarte.")
    clue = parts["prediccion"][len("¡Mira esto! "):].partition("¿")[0]
    if not _words(clue):
        raise ValueError("Antes de preguntar, presenta una pista visible del objeto que va a cambiar.")
    opening = len(parts["prediccion"].split())
    if opening > 35:
        raise ValueError(f"La predicción tiene {opening} palabras y admite 35. Acorta la apertura a una sola "
                         "acción y una pregunta. Pasa los detalles del lugar y la prueba al experimento.")
    if len({text.casefold() for text in parts.values()}) != len(parts):
        raise ValueError("Cada tramo necesita una acción nueva. El reto debe aplicar la explicación a otra situación.")
    _check_repetition(parts)
    count = sum(len(text.split()) for text in parts.values())
    if count < MIN_DISCOVERY_WORDS:
        extra = sum(DISCOVERY_WORD_RANGE) // 2 - count
        sentences = round(extra/13)
        expansion = "una frase nueva" if sentences <= 1 else f"{sentences} frases nuevas"
        raise DiscoveryTooShort(parts, f"Hay {count} palabras. Añade unas {extra} palabras en {expansion}. "
                                       "Desarrolla la comparación y la causa con apoyo en las fuentes.")
    intro = len(SERIES_GREETING.marks)
    before_result = intro + len(parts["prediccion"].split()) + len(parts["experimento"].split())
    if before_result >= (count + intro) / 2:
        raise ValueError("Llega al resultado en la primera mitad. Abrevia el planteamiento y deja espacio para explicar la causa.")
    return parts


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


def episode_directions(series, title, query, outfit, notes):
    # Los ejemplos de otro tema pueden acabar tanto en la voz como en los criterios del auditor.
    subject = f"{title} {query}"
    specific = ""
    if re.search(r"\b(?:cohetes?|rockets?)\b", subject, re.I):
        specific = ("Compara una maqueta flotante que retiene su masa con la misma maqueta que la expulsa. "
                    "Explica las fuerzas y por qué no necesita empujar aire externo. ")
    elif re.search(r"\b(?:ala|avión|aviones|aeronaves?|airfoil|aircraft)\b", subject, re.I):
        specific = "Explica las fuerzas sobre una maqueta conceptual. "
    return (
        f"{PAUTA[series]} Cuenta el suceso en un lugar donde tenga sentido observarlo. "
        "Entra con el fenómeno ya a la vista. El lugar se reconoce por la prueba, sin recorrer el decorado. "
        "Karlo ya se presentó en la grabación inicial. "
        f"Abre con «¡Mira esto!». Karlo lleva {outfit} mientras realiza la primera acción del tema. "
        "La prenda es solo vestuario. No actúa ni observa. Evita una frase sobre la ropa. "
        "Evita cifras y conclusiones de un modelo especializado que no necesites para la pregunta. "
        "Nunca generalices resultados que dependan de qué se mantiene constante. "
        f"{specific}{notes or ''}"
    ).strip()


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
        records = [*dossier.get("full_text", []), *dossier["papers"]]
        candidates = [p for p in records if is_article_link(p.get("url", "")) and
                      p.get("provider") and len(p.get("passage") or p.get("abstract") or "") >= 60]
        # Referencias por índice: el modelo clasifica y el texto citado sale del artículo.
        passages = []
        for index, paper in enumerate(candidates):
            source = (paper.get("passage") or paper["abstract"]).strip()
            for passage in re.split(r"(?<=[.!?])\s+", source):
                if len(passage) >= 30 and _complete_quote(passage, [source]):
                    passages.append((index, passage))
        evidence = _call_gemini_json(
            "Elige oraciones completas que expliquen directamente la relación física o lógica del tema. "
            "Descarta fragmentos truncados, puntos suspensivos y anuncios del objetivo del estudio. Devuelve JSON "
            '{"evidence":[{"passage":0,"role":"mecanismo"}]}. Cada passage es el ID numérico '
            "de un pasaje existente. Selecciona al menos dos trabajos pertinentes distintos si los hay. "
            + json.dumps({"pregunta": title, "pasajes": [
                [i, candidates[idx]["title"], quote] for i, (idx, quote) in enumerate(passages)]},
                ensure_ascii=False), timeout_sec=60,
        ) if len(candidates) >= 2 else {}
        # Un mismo trabajo puede sustentar varios pasos sin contar como dos fuentes.
        selected = {}
        rows = evidence.get("evidence") if isinstance(evidence, dict) else None
        for row in rows if isinstance(rows, list) else []:
            pid = row.get("passage") if isinstance(row, dict) else None
            if type(pid) is int and 0 <= pid < len(passages):
                idx, _ = passages[pid]
                source, roles = selected.setdefault(candidates[idx]["url"], (idx, {}))
                if source == idx:
                    roles.setdefault(pid, str(row.get("role") or "mecanismo"))
        if len(selected) < 2:
            raise ScriptReviewError("La revisión requiere dos trabajos pertinentes con pasajes verificables.")
        dossier["papers"] = [
            dict(candidates[idx], evidence="\n".join(passages[pid][1] for pid in sorted(roles)),
                 role=", ".join(dict.fromkeys(roles.values())))
            for idx, roles in selected.values()
        ]
        dossier["top_paper"] = dossier["papers"][0]
        dossier["brick_plaque"] = dossier["top_paper"]["journal"] or dossier["top_paper"]["provider"]
        dossier["combined_academic_context"] = "\n".join(p["evidence"] for p in dossier["papers"])
    directions = episode_directions(series, title, query, outfit, notes)
    seed = dict(title=title, topic_id=topic_id, wiki_en=query, pillar=PILAR[series])
    item = _build_verified_edutainment_item(seed, fetch_remote=fetch_remote, editorial_notes=directions, dossier=dossier)
    if dossier.get("demonstrations"):
        item["evidence_passages"] = dossier["demonstrations"] + item.get("evidence_passages", [])
    item.update(serie=series, npc_suit=outfit, genre_label=series.capitalize())
    return item


def research_card(item):
    dossier = item["scholar_dossier"]
    lines = [f"# Investigación · {item['title']}", "", f"Serie de {item['serie']}. Vestuario de Karlo · {item['npc_suit']}.",
             "", "## Consultas", "", *[f"- {q}" for q in dossier["queries"]],
             "", f"Google Scholar · {dossier['google_scholar_status']}", "", "## Evidencia seleccionada", ""]
    for paper in dossier["papers"]:
        lines.append(f"- {paper['role']} · {paper['provider']} · [{paper['title']}]({paper['url']})")
        lines.extend("  " + quote for quote in paper["evidence"].splitlines())
    if dossier.get("demonstrations"):
        lines.extend(["", "## Demostraciones complementarias", ""])
        for demo in dossier["demonstrations"]:
            lines.extend([f"- [{demo['provider']}]({demo['url']})", "  " + demo["text"]])
    if item.get("discovery"):
        lines.extend(["", "## Experimento del guion revisado", ""])
        for stage, label in zip(DISCOVERY_STAGES, ("Predicción", "Experimento", "Resultado", "Explicación", "Reto")):
            lines.extend([f"### {label}", "", item["discovery"][stage], ""])
            if stage in item.get("discovery_evidence", {}):
                lines.extend(["> " + item["discovery_evidence"][stage], ""])
    return "\n".join(lines) + "\n"
