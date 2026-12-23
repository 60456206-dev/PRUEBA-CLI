"""Compare staging decisions and sampled pictures with completed Radar episodes."""

import base64
import hashlib
import json
import os
import re
import subprocess
import unicodedata
from pathlib import Path

import numpy as np

MASTER = "NOTICIERO_FINAL_62S.mp4"
PLAN = "DIRECCION_VISUAL.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def normalized(value):
    return " ".join(
        re.findall(
            r"[a-z0-9]+",
            unicodedata.normalize("NFKD", value.casefold())
            .encode("ascii", "ignore")
            .decode(),
        )
    )


def describe(shot):
    p = shot.get("remotion_props") or {}
    if p.get("worldKind"):
        return " / ".join(
            str(p[k])
            for k in ("worldKind", "pompeiiScene", "cutawayKind", "action", "propKind")
            if p.get(k) not in (None, "", "none")
        )
    return str(
        shot.get("action") or shot.get("scene_variant") or shot.get("type") or ""
    )


def fingerprint_scene(scene):
    # Identical geometry with another camera, palette or key timing is still the same shot.
    def structure(n):
        return {
            k: ([structure(x) for x in v] if k == "children" else v)
            for k, v in n.items()
            if k in ("children", "pos", "rot", "size", "shape")
        }

    return hashlib.sha256(
        json.dumps([structure(n) for n in scene["nodes"]
                    if not n.get("scenery") and n.get("character") not in ("Miga", "Karlo")], sort_keys=True).encode()
    ).hexdigest()


def record(video, meta, boundaries, scenes=None):
    from ensamblador_final import align_beats_to_audio, probe_duration

    dur = probe_duration(video)
    beats = align_beats_to_audio(
        meta.get("beats", []), boundaries, [], dur, meta.get("script", "")
    )
    if not beats:
        # Legacy exports without a cut list still contribute their pixels.
        beats = [{"shot_id": "archivo", "start_sec": 0.0, "end_sec": dur}]
    samples = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(video),
            "-an",
            "-vf",
            "fps=3,crop=iw:trunc(ih*0.62/2)*2:0:0,scale=12:16:flags=area,format=gray",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    images = np.frombuffer(samples, np.uint8).reshape(-1, 192)
    by_id = {s.get("id"): s for s in meta.get("shots", [])}
    shots = []
    for i, beat in enumerate(beats):
        start, end = beat["start_sec"], beat["end_sec"]
        segment = images[
            min(len(images) - 1, round(start * 3)) : max(
                round(start * 3) + 1, round(end * 3)
            )
        ]
        if not len(segment):
            raise ValueError(f"No se pudo muestrear {beat['shot_id']}")
        shots.append(
            {
                "strategy": scenes[i]["strategy"]
                if scenes
                else describe(by_id.get(beat["shot_id"], {})),
                "geometry": fingerprint_scene(scenes[i]) if scenes else "",
                "location": scenes[i].get("location", "") if scenes else "",
                "frames": base64.b64encode(segment.tobytes()).decode("ascii"),
            }
        )
    return {
        "episode": video.parent.name,
        "title": meta.get("title", ""),
        "treatment": meta.get("visual_treatment", ""),
        "setting": meta.get("setting", ""),
        "sha256": digest(video),
        "shots": shots,
    }


def load_history(root):
    directory = root / "historial_visual"
    directory.mkdir(exist_ok=True)
    archived = {}
    # Las huellas de temporadas retiradas sirven para comparar, sin restaurar las entregas.
    reference_dir = os.environ.get("TIKTOK_HUELLAS_ANTERIORES")
    paths = list(directory.glob("*.json"))
    if root.resolve() == Path(__file__).resolve().parents[1]:
        # Conservar la memoria de temporadas retiradas sin volver a publicar sus entregas.
        previous_dir = Path.home()/".local/state/tiktok-radar/huellas_anteriores"
        paths = sorted(previous_dir.glob("*.json")) + paths
    if reference_dir:
        previous = sorted(Path(reference_dir).glob("*.json"))
        if not previous:
            raise ValueError("El archivo de huellas anteriores configurado está vacío o no existe.")
        paths = previous + paths
    for path in paths:
        try:
            entry = read_json(path)
            if entry["episode"].startswith("."):
                continue
            if entry["sha256"] != path.stem or not isinstance(entry["shots"], list):
                raise ValueError("identidad o planos inválidos")
            archived[path.stem] = entry
        except (OSError, ValueError, AttributeError, KeyError, TypeError) as error:
            raise ValueError(f"Huella visual ilegible en {path}: {error}") from error
    for video in sorted((root / "entregas").glob("*/" + MASTER)):
        if video.parent.name.startswith("."):
            continue
        sha = digest(video)
        if sha in archived:
            continue
        path = video.parent
        meta = (
            read_json(path / "metadata.json")
            if (path / "metadata.json").exists()
            else {}
        )
        words = (
            read_json(path / "WORD_BOUNDARIES.json")
            if (path / "WORD_BOUNDARIES.json").exists()
            else []
        )
        scenes = read_json(path / PLAN) if (path / PLAN).exists() else None
        print(f"[ARCHIVO] Reconstruyendo la huella ausente de {path.name}.", flush=True)
        entry = record(video, meta, words, scenes)
        archive(root, entry)
        archived[sha] = entry
    return list(archived.values())


def archive(root, entry):
    directory = root / "historial_visual"
    directory.mkdir(exist_ok=True)
    path = directory / (entry["sha256"] + ".json")
    temp = path.with_suffix(".tmp")
    save_json(temp, entry)
    temp.replace(path)


def check_strategies(scenes, history):
    words = {normalized(s["strategy"]) for e in history for s in e["shots"]}
    meshes = {s["geometry"] for e in history for s in e["shots"] if s["geometry"]}
    for i, scene in enumerate(scenes):
        name, geometry = normalized(scene["strategy"]), fingerprint_scene(scene)
        if not name or name in words or geometry in meshes:
            raise ValueError(
                f"Plano {i + 1}: estrategia o geometría repetida ({scene['strategy']})"
            )
        words.add(name)
        meshes.add(geometry)


class RepeatedShot(ValueError):
    def __init__(self, index, reference):
        self.index = index
        self.reference = reference
        super().__init__(f"Plano {index + 1}: composición visual demasiado próxima a {reference}")


def check_pictures(entry, history):
    def features(s):
        a = (
            np.frombuffer(base64.b64decode(s["frames"]), np.uint8)
            .reshape(-1, 192)
            .astype("float32")
        )
        a -= a.mean(axis=1, keepdims=True)
        return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1)

    previous = [(f"{e['episode']} SH{n:02d}", features(s)) for e in history for n, s in enumerate(e["shots"], 1)]
    for i, shot in enumerate(entry["shots"]):
        images = features(shot)
        idx = np.rint(
            (len(images) - 1) * np.array([0.15, 0.35, 0.55, 0.75, 0.90])
        ).astype(int)
        for label, other in previous:
            similarity = (images[idx] @ other.T).max(axis=1)
            if (similarity > 0.985).sum() >= 3:
                raise RepeatedShot(i, label)
        previous.append((f"plano {i + 1} de esta entrega", images))


def validate_scene(scene):
    def vector(v):
        return (
            isinstance(v, list)
            and len(v) == 3
            and all(type(x) in (float, int) and abs(x) <= 3600 for x in v)
        )

    def pigment(c):
        return isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c)

    def transforms(node, fields):
        for k in fields:
            if k in node and (
                not vector(node[k]) or (k == "size" and min(node[k]) <= 0)
            ):
                raise ValueError(f"Transformación 3D inválida: {k}")
        last = 0
        keys = node.get("keys", [])
        if not isinstance(keys, list) or len(keys) > 32:
            raise ValueError("Curva de movimiento inválida")
        for key in keys:
            if (not isinstance(key, dict) or type(key.get("t")) not in (int,float)
                    or not last < key["t"] <= 1):
                raise ValueError("Fotogramas clave fuera de orden")
            last = key["t"]
            if "ease" in key and (key["ease"] not in ("smooth","linear","gravity","decelerate","hold")
                                  or not any(k in key for k in fields)):
                raise ValueError("Curva del tramo inválida")
            for k in set(key) - {"t","ease"}:
                if (
                    k not in fields
                    or not vector(key[k])
                    or (k == "size" and min(key[k]) <= 0)
                ):
                    raise ValueError("Valor animado inválido")

    if (
        not isinstance(scene, dict)
        or not isinstance(scene.get("strategy"), str)
        or not scene["strategy"].strip()
    ):
        raise ValueError("Falta describir la acción del plano")
    if len(scene.get("sky", [])) != 2 or not all(map(pigment, scene["sky"])):
        raise ValueError("Falta paleta de fondo")
    if "lighting" in scene:
        light = scene["lighting"]
        if (not isinstance(light, dict) or not all(pigment(light.get(k)) for k in ("key","fill","rim"))
                or type(light.get("exposure")) not in (int,float) or not .7 <= light["exposure"] <= 1.25):
            raise ValueError("La iluminación requiere tres colores y una exposición entre 0.7 y 1.25.")
    if "reactionAt" in scene:
        cue = scene["reactionAt"]
        if type(cue) not in (int,float) or not .05 <= cue <= .85:
            raise ValueError("Instante de reacción de Karlo inválido")
    if "sound" in scene:
        sound = scene["sound"]
        if (not isinstance(sound,dict) or sound.get("cue") not in ("paper","click","highlighter")
                or type(sound.get("at")) not in (int,float) or not 0 <= sound["at"] <= 1):
            raise ValueError("Acento de sonido inválido")
    cam = scene["camera"]
    if (
        not vector(cam["pos"])
        or not vector(cam["at"])
        or not 15 <= cam.get("fov", 36) <= 80
    ):
        raise ValueError("Cámara fuera de rango")
    from miga import CAMERA_MOVES, MATERIALS
    if cam.get("move", "locked") not in CAMERA_MOVES:
        raise ValueError("Movimiento de cámara desconocido")
    transforms(cam, ("pos", "at"))
    for t in (cam, *cam.get("keys", [])):
        sight = np.subtract(t.get("pos", cam["pos"]), t.get("at", cam["at"]))
        if np.linalg.norm(np.cross(sight, [0, 1, 0])) < 0.01:
            raise ValueError("Cámara sin eje horizontal")
    count = 0
    animated = False

    def visit(nodes, depth):
        nonlocal count, animated
        if not isinstance(nodes, list) or depth > 8:
            raise ValueError("Árbol de escena inválido")
        for n in nodes:
            if not isinstance(n, dict) or n.get("curve","smooth") not in ("smooth","linear","fall"):
                raise ValueError("Pieza o trayectoria de movimiento inválida")
            if n.get("material", "paint") not in MATERIALS or not isinstance(n.get("focus", False), bool):
                raise ValueError("Material o sujeto de encuadre inválido")
            if "speech" in n:
                sizes = n["speech"]
                if (n.get("facial") != "mouth" or not isinstance(sizes,list) or not sizes
                        or any(not vector(v) or min(v) <= 0 or max(v) > .2 for v in sizes)):
                    raise ValueError("Curva facial inválida")
            if "proof" in n and (not isinstance(n["proof"],str) or not n["proof"].strip()):
                raise ValueError("La evidencia del plano necesita un nombre")
            if "visibleDuring" in n:
                times = n["visibleDuring"]
                if (not isinstance(times,list) or len(times)!=2 or any(type(t) not in (int,float) for t in times)
                        or not 0 <= times[0] < times[1] <= 1):
                    raise ValueError("Intervalo de visibilidad inválido")
            count += 1
            if count > 220:
                raise ValueError("Demasiados objetos por plano")
            transforms(n, ("pos", "rot", "size"))
            previous_pos = n.get("pos")
            for key in n.get("keys", []):
                if key.get("ease") == "gravity" and (not previous_pos or "pos" not in key
                                                      or key["pos"][1] >= previous_pos[1]):
                    raise ValueError("La gravedad requiere que la pieza descienda en ese tramo.")
                previous_pos = key.get("pos", previous_pos)
            if n.get("curve") == "fall":
                path = [k["pos"] for k in n.get("keys",[]) if "pos" in k]
                if len(path) != 1 or "pos" not in n or path[0][1] >= n["pos"][1]:
                    raise ValueError("La caída necesita una única posición final bajo la inicial.")
            animated = animated or bool(n.get("keys"))
            if "shape" in n and (
                n["shape"] not in ("box", "sphere", "torus", "cone", "cylinder")
                or not pigment(n.get("color"))
            ):
                raise ValueError("Geometría o material desconocidos")
            if "shape" not in n and not n.get("children"):
                raise ValueError("Objeto vacío")
            visit(n.get("children", []), depth + 1)

    visit(scene["nodes"], 0)
    if count < 3 or not (animated or cam.get("keys")):
        raise ValueError("Faltan acción o elementos de escena")


def past_treatments(history):
    # Preserve shot order in older productions that predate a written treatment.
    return [
        e.get("treatment")
        or " → ".join(s["strategy"] for s in e["shots"] if s["strategy"])
        for e in history
    ]


def strategy_conflicts(names, history, treatment="", setting="", locations=()):
    from editorial_director import _call_gemini_json

    past = sorted({s["strategy"] for e in history for s in e["shots"] if s["strategy"]})
    labels = [normalized(n) for n in names]
    prior_labels = {normalized(n) for n in past}
    repeated = [
        n
        for idx, n in enumerate(labels)
        if not n or n in prior_labels or n in labels[:idx]
    ]
    if treatment and normalized(treatment) in {
        normalized(t) for t in past_treatments(history)
    }:
        repeated.append(treatment)
    settings = sorted({e["setting"] for e in history if e.get("setting")})
    if setting and normalized(setting) in {normalized(place) for place in settings}:
        repeated.append(f"Escenario ya utilizado: {setting}")
    if repeated:
        return repeated
    review_prompt = (
        "Audita únicamente los planos de propuestas, enumerados desde uno. El archivo es histórico y "
        "puede tener repeticiones internas. Una coincidencia exige el mismo mecanismo visual, acción y "
        "posición relativa, aunque se cambien colores o vestuario. Compartir un objeto, personaje, tema "
        "o técnica no basta. Cuando se presenta un escenario, revísalo independientemente de los planos. "
        "Rechaza una propuesta que repita el mismo lugar y disposición espacial aunque cambien el experimento, "
        "el nombre, los colores o los muebles. Si el archivo carece de lugar explícito, usa lo que muestran "
        "sus tratamientos y estrategias. Un detalle de instrumento puede aparecer dentro de distintos lugares. "
        "Valora si el lugar propuesto explica el suceso narrado. Por cada repetición "
        "indica el número del plano NUEVO, el plano con que coincide y el motivo concreto. "
        "Si ninguno se repite responde approved=true y repeats=[]. "
        + json.dumps({"propuestas":list(enumerate(names,1)), "archivo":past, "tratamiento":treatment,
                      "tratamientos_archivados":past_treatments(history), "escenario":setting,
                      "recorrido":locations, "escenarios_archivados":settings},ensure_ascii=False))
    schema = {"type":"OBJECT","properties":{"approved":{"type":"BOOLEAN"},"repeats":{
        "type":"ARRAY","items":{"type":"STRING"}}},"required":["approved","repeats"]}
    review = _call_gemini_json(review_prompt,timeout_sec=55,response_schema=schema) or {}
    if review.get("approved") is True and review.get("repeats") == []:
        return []
    return review.get("repeats") or ["No se pudo confirmar la originalidad del desglose."]



def _continuity_schema():
    """Piezas que un niño debe poder reconocer de un corte al siguiente."""
    from miga import PRIMITIVE

    fields = {k: PRIMITIVE["properties"][k] for k in ("shape", "color", "size")}
    fields.update(name={"type": "STRING"}, count={"type": "INTEGER", "minimum": 1})
    return {
        "type": "OBJECT",
        "properties": {
            "subject": {"type": "STRING"},
            "reference": {"type": "STRING"},
            "pieces": {"type": "ARRAY", "minItems": 1, "maxItems": 4, "items": {
                "type": "OBJECT", "properties": fields, "required": list(fields)}},
        },
        "required": ["subject", "reference", "pieces"],
    }


def _valid_continuity(card):
    from miga import PRIMITIVE

    if not isinstance(card, dict) or not all(
        isinstance(card.get(k), str) and card[k].strip() for k in ("subject", "reference")
    ):
        return False
    pieces = card.get("pieces")
    if not isinstance(pieces, list) or not 1 <= len(pieces) <= 4:
        return False
    colors = set()
    for p in pieces:
        if (not isinstance(p, dict) or not isinstance(p.get("name"), str) or not p["name"].strip()
                or p.get("shape") not in PRIMITIVE["properties"]["shape"]["enum"]
                or type(p.get("count")) is not int or p["count"] < 1
                or not isinstance(p.get("size"), list) or len(p["size"]) != 3
                or not all(type(v) in (int, float) and 0 < v <= 3600 for v in p["size"])
                or not isinstance(p.get("color"), str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", p["color"])
                or p["color"].lower() in colors):
            return False
        colors.add(p["color"].lower())
    return sum(p["count"] for p in pieces) <= 220


def _protect_continuity(scene, card):
    """Comprueba las mallas reales y las incorpora al control de recortes y oclusiones."""
    def parts(nodes):
        for node in nodes:
            if node.get("character") or node.get("scenery"):
                continue
            if "shape" in node:
                yield node
            yield from parts(node.get("children", []))

    solids = list(parts(scene["nodes"]))
    demo = scene["experiment"]
    action = [scene["nodes"][demo[key]] for key in ("primary", "referenceIndex")]
    colors = {n["color"].lower() for n in parts(action)}
    for p in card["pieces"]:
        matches = [n for n in solids if n["color"].lower() == p["color"].lower()]
        if len(matches) != p["count"] or any(
                n["shape"] != p["shape"] or n.get("size") != p["size"] for n in matches):
            raise ValueError(
                f"Conserva {p['name']} en la maqueta. Se necesitan {p['count']} piezas "
                f"{p['shape']} de tamaño {p['size']} y color reservado {p['color']}.")
        for node in matches:
            node.update(focus=True, proof=node.get("proof") or p["name"], visibleDuring=[0, 1])
    if not any(p["color"].lower() in colors for p in card["pieces"]):
        raise ValueError("Usa el protagonista o una de sus marcas en motion o como referenceIndex.")


def protect_episode_continuity(meta, scenes):
    """También los planes guardados y los escritos a mano pasan por la ficha de piezas."""
    if meta.get("revision_infantil") is not True:
        return
    card = meta.get("visual_continuity")
    if not _valid_continuity(card):
        raise ValueError("Falta la ficha de continuidad del experimento infantil.")
    for index, scene in enumerate(scenes, 1):
        try:
            _protect_continuity(scene, card)
        except ValueError as exc:
            raise ValueError(f"Plano {index}. {exc}") from exc


def design_scenes(meta, history, checkpoint=None, frame_counts=None, *, marks=None):
    from editorial_director import _call_gemini_json
    from reintento_diseno import SceneDesignError

    lines = [b["text"] for b in meta["beats"]]
    experiment = bool(meta.get("serie") and meta.get("discovery"))
    child = experiment and meta.get("revision_infantil") is True
    if experiment and (not marks or frame_counts is None):
        raise ValueError("Faltan el reloj y las marcas de palabra del experimento.")
    past = sorted({s["strategy"] for e in history for s in e["shots"] if s["strategy"]})
    prompt = (
        f"Dirige un corto educativo 3D de miniaturas para {meta['title']}. Necesito exactamente {len(lines)} planos. No fusiones frases. Frases en orden: "
        f'{json.dumps(lines, ensure_ascii=False)}. Devuelve treatment (progresión visual), setting (lugar físico principal), '
        "locations (lugar o punto de vista físico de cada frase) y strategies (acción de cada frase). Elige un "
        "escenario propio del suceso. Sitúa al espectador en la apertura mediante arquitectura, terreno, escala "
        "u objetos que expliquen dónde ocurre. Traza un recorrido con continuidad entre espacios, vistas generales "
        "y detalles de uso. La ciudad es una opción cuando interviene en la historia. Escenarios ya usados: "
        f"{json.dumps(sorted({e['setting'] for e in history if e.get('setting')}), ensure_ascii=False)}. Una puesta en escena concreta "
        "por frase. Cada una tiene que usar una acción, composición y recurso narrativo distintos dentro "
        "del vídeo y frente al archivo. Cambiar colores, palabras, vestuario o cámara "
        f"no crea una estrategia nueva. Evita expositor frente a maqueta. Elige también un tratamiento global nuevo. Tratamientos anteriores: {json.dumps(past_treatments(history), ensure_ascii=False)}. Archivo: {json.dumps(past, ensure_ascii=False)}."
    )
    notes = meta.get("observaciones_visuales")
    if notes:
        prompt += " Rediseña las acciones afectadas según la revisión del montaje anterior: " + json.dumps(notes, ensure_ascii=False)
    if meta.get("serie"):
        prompt += (f" Karlo viste {meta['npc_suit']}. Integra su acción en la apertura "
                   "y en el descubrimiento central. El espectador debe ver el mecanismo al oírlo.")
    if experiment:
        from karlo_experiment import STAGING
        prompt += (" Dirige cada frase según su etapa. Conserva la identidad y la escala de las piezas, "
                   "los apoyos y el sentido del movimiento. Muestra la variable modificada y su efecto. "
                   "Antes del resultado deja al espectador decidir. Evita anticipar la solución. "
                   + json.dumps([b["discovery_stage"] for b in meta["beats"]]) + " "
                   + json.dumps(STAGING, ensure_ascii=False))
    if meta.get("serie") or meta.get("presenter") == "Karlo":
        prompt += (" Karlo se presenta en primera persona mientras ya se ve el suceso en la apertura. "
                   "Referencia visual complementaria: @thevanroblox. Si ayuda a explicar una frase, pasa "
                   "de una vista del lugar a un encuadre más cercano en el que se lean el resultado y la "
                   "reacción corporal de Karlo. Conserva un objeto del entorno como referencia entre vistas. "
                   "Diseña la acción para este episodio con personajes y escenarios propios. Escoge este "
                   "recurso solo cuando aporte más que mostrar directamente el experimento.")
    retained, setting_to_keep = None, None
    if child:
        prompt += (
            " Muestra el objeto en acción desde que Karlo se presenta, sin una visita previa al lugar. "
            "Un niño de siete años debe poder seguir la misma pieza durante toda la prueba. "
            "Presenta la pista antes de pedirle una predicción y deja que descubra el resultado. "
            "Cada plano empieza donde acabó el anterior o muestra cómo se prepara otra prueba. "
            "Para cada frase inventa una acción nueva que avance la explicación, manteniendo la pieza "
            "y la referencia de medida. No las sustituyas por dibujos, iconos o botones de colores. "
            "Karlo señala qué mirar, acompaña la prueba, reacciona después del cambio y propone el reto."
        )
        if isinstance(notes, dict) and notes:
            previous_place = meta.get("setting")
            if (previous_place and not notes.get("repeticiones")
                    and notes.get("escenario_reconocible") is not False
                    and not any(normalized(e.get("setting") or "") == normalized(previous_place) for e in history)):
                setting_to_keep = previous_place
                prompt += f" Conserva exactamente el escenario {previous_place}. "
            feedback = notes.get("comprension_infantil")
            if not isinstance(feedback, dict):
                feedback = {}
            if (feedback.get("pista_continua") is not False and feedback.get("objeto_reconocible") is not False
                    and _valid_continuity(meta.get("visual_continuity"))):
                retained = meta["visual_continuity"]
                prompt += " Conserva esta ficha de piezas. " + json.dumps(retained, ensure_ascii=False)
            if meta.get("visual_treatment"):
                prompt += (" Corrige solo lo señalado. Mantén la identidad del objeto y los aciertos de "
                           "la demostración anterior. " + meta["visual_treatment"])
        if not retained:
            prompt += (
                " En visual_continuity describe el objeto protagonista y su orientación en subject, "
                "y la referencia fija que permite comparar el antes y el después en reference. "
                "En pieces fija de una a cuatro familias de sólidos reconocibles en TODOS los planos. "
                "La primera identifica el objeto y las siguientes son las marcas que hay que seguir. "
                "Elige partes que siempre queden a la vista y no cambien de tamaño. Indica en name "
                "su función y dónde van, en count la cantidad exacta de piezas iguales, en size "
                "sus tres dimensiones absolutas y en color un #rrggbb distinto reservado para cada familia."
            )

    def signature_of(parts):
        return hashlib.sha256(json.dumps(parts,ensure_ascii=False).encode()).hexdigest()
    archive_entries = sorted((e.get("sha256",""),e.get("setting","")) for e in history)
    archive_signature = signature_of(archive_entries)
    signature = signature_of(["escenarios-v2",meta.get("title"),lines,notes,meta.get("serie"),
                              meta.get("presenter"),meta.get("npc_suit")])
    if experiment:
        signature = signature_of(["experimento-v1",signature,meta["discovery"],marks,frame_counts])
    if child:
        signature = signature_of(["continuidad-infantil-v1", signature])
    saved = read_json(checkpoint) if checkpoint and checkpoint.exists() else {}
    if not experiment and saved.get("signature") == signature_of(["escenarios-v1",lines,notes,archive_entries]):
        saved.update(signature=signature,archive_signature=archive_signature)
    elif saved.get("signature") != signature:
        saved = {}
    list_per_shot = {"type":"ARRAY","items":{"type":"STRING"},"minItems":len(lines),"maxItems":len(lines)}
    schema = {"type":"OBJECT","properties":{"treatment":{"type":"STRING"},"setting":{"type":"STRING"},
              "locations":list_per_shot,"strategies":list_per_shot},"required":["treatment","setting","locations","strategies"]}
    if child and not retained:
        schema["properties"]["visual_continuity"] = _continuity_schema()
        schema["required"].append("visual_continuity")
    if setting_to_keep:
        schema["properties"]["setting"]["enum"] = [setting_to_keep]
    for attempt in range(4):
        result = saved if attempt == 0 and saved else _call_gemini_json(prompt, timeout_sec=75,response_schema=schema) or {}
        names = result.get("strategies")
        treatment = result.get("treatment")
        setting, locations = result.get("setting"), result.get("locations")
        if setting_to_keep and setting != setting_to_keep:
            prompt += f" El campo setting debe conservar literalmente {setting_to_keep}."
            continue
        if child:
            card = retained or result.get("visual_continuity")
            if not _valid_continuity(card):
                prompt += (" Corrige visual_continuity. Define el sujeto, una referencia fija y las "
                           "piezas con medidas positivas, cantidad y colores hexadecimales exclusivos.")
                continue
        if (
            not isinstance(treatment, str)
            or not treatment.strip()
            or not isinstance(names, list)
            or len(names) != len(lines)
            or not all(isinstance(n, str) and n.strip() for n in names)
            or not isinstance(setting, str) or not setting.strip()
            or not isinstance(locations, list) or len(locations) != len(lines)
            or not all(isinstance(place,str) and place.strip() for place in locations)
        ):
            print(f"[ARTE] Desglose incompleto; esperados {len(lines)}, recibidos {len(names) if isinstance(names,list) else 0}.", flush=True)
            prompt += f" Especifica el escenario físico en setting. locations y strategies deben tener {len(lines)} cadenas cada una."
            continue
        previously_checked = result is saved and saved.get("archive_signature")==archive_signature
        conflicts = [] if previously_checked else strategy_conflicts(names, history, treatment, setting, locations)
        if not conflicts:
            meta["visual_treatment"] = treatment
            meta["setting"] = setting
            if result is not saved:
                saved = dict(signature=signature, strategies=names, treatment=treatment, setting=setting, locations=locations, scenes=[])
            if child:
                meta["visual_continuity"] = saved["visual_continuity"] = card
            saved["archive_signature"] = archive_signature
            break
        print(f"[ARTE] Ajustando el desglose: {str(conflicts)[:500]}", flush=True)
        prompt += " Corrige estas colisiones: " + str(conflicts)
    else:
        raise SceneDesignError(
            "No se consiguió un desglose original para todas las frases."
        )
    layout_feedback = dict(saved.get("layout_feedback", {}))
    def fit_scene(scene, index, *, add_location=False):
        if experiment:
            from karlo_experiment import validate_experiment
            validate_scene(scene)
            validate_experiment(scene, meta["beats"][index], marks, frame_counts[index])
            if child:
                _protect_continuity(scene, card)
        if add_location:
            from miga import location_geometry
            scene["nodes"].append(location_geometry(setting, locations[index], scene))
            validate_scene(scene)
        if frame_counts is None:
            return scene
        from revision_local_miga import LayoutCorrectionRequired, prepare_layout
        candidate = [scene]
        try:
            prepare_layout(candidate, [0], frame_counts[index])
        except LayoutCorrectionRequired as error:
            issues = [issue for row in error.review["planos"] for issue in row["incidencias"]]
            raise ValueError("Recoloca las piezas o la cámara: " + ", ".join(issues)) from error
        return candidate[0]

    def construct(index, previous=None):
        line, name = lines[index], names[index]
        spec = f"""Construye una única maqueta 3D editorial con formas artesanales, reconocible y con detalles.
Tratamiento global: {treatment}. Acción obligatoria: {name}. Voz: {line}. Devuelve SOLO JSON con sky: dos colores #rrggbb, camera:
{{"pos":[1,1,7],"at":[0,0,0],"fov":38,"keys":[{{"t":1,"pos":[0,1,6]}}]}} y nodes.
Cada nodo es {{"shape":"box|sphere|torus|cylinder|cone","color":"#rrggbb","pos":[x,y,z],"size":[ancho,alto,fondo],
"rot":[gradosX,gradosY,gradosZ]}} o un grupo con children. Eje vertical Y, frente +Z, origen en el sujeto.
El toro tiene el agujero vertical. Sólidos unitarios. Escala positiva. Animación de objeto obligatoria:
keys es una lista en orden con t de 0.01 a 1, y pos, rot o size absolutas. Escenifica la acción,
no solo la cámara. 12 a 35 piezas bien colocadas. Encuadre vertical 9:16 de ancho visible aproximado 2.8
unidades, que mantenga el sujeto dentro. Sin texto, URLs ni medios externos. Color en formato #rrggbb."""
        beat = meta["beats"][index]
        discovery = beat.get("music_drop") if experiment else index == len(lines)//2
        needs_host = bool(meta.get("serie")) and (index == 0 or discovery or meta["npc_suit"].casefold() in line.casefold())
        if index == 0 and meta.get("presenter") == "Karlo":
            needs_host = True
            spec += " Reserva espacio para Karlo junto a la acción. Su figura se añade al montar la escena."
        if meta.get("serie"):
            from miga import author_scene
            spec = (f"Construye una miniatura 3D vertical que ilustre esta voz: {line}. Acción: {name}. "
                    f"Tratamiento: {treatment}. Eje Y vertical, frente +Z. Usa suficientes piezas diferenciadas para "
                    "reconocer el sujeto y su acción. La cámara vertical debe mantener la demostración dentro de campo. "
                    "El motor añade a Karlo con el vestuario de la narración. Reserva su sitio y construye "
                    "las piezas del experimento y su entorno.")
            needs_host = needs_host or bool(re.search(r"\bKarlo\b", name, re.IGNORECASE))
        if child:
            needs_host = needs_host or index == len(lines) - 1
            spec += (
                " Mantén esta ficha común. " + json.dumps(card, ensure_ascii=False)
                + " Construye en nodes todas las copias de cada familia de pieces. Respeta exactamente "
                "shape, size, count y color. Reserva esos colores para esas piezas, visibles durante todo "
                "el plano. Usa al menos una de estas piezas en motion o como referenceIndex. "
                "Si una marca viaja con la pieza, mantenla unida con attached cuando proceda. "
                "Conserva el sentido del movimiento y la referencia fija. La pieza ocupa el centro de la "
                "acción. Cada comparación debe poder entenderse siguiendo la misma marca sin leer. "
            )
            if index:
                spec += " Continúa desde la acción anterior. " + names[index - 1]
            if index + 1 < len(lines):
                spec += " Deja preparada la siguiente acción sin adelantarla. " + names[index + 1]
            if needs_host:
                spec += " Reserva sitio para Karlo a un lado. Su mirada y su gesto guían hacia la prueba."
        spec += (f" El episodio transcurre en {setting}. Este plano se sitúa en {locations[index]}. "
                 "Construye en nodes los elementos que identifican ese lugar y usa al menos uno en la acción. "
                 "Integra el sujeto en el espacio: una conexión, un borde, un apoyo o una abertura reales. "
                 "Distingue distancias por escala, silueta y oclusión. Deja legibles el mecanismo y los subtítulos.")
        if str(index) in layout_feedback:
            spec += " En el encuadre anterior: " + layout_feedback[str(index)]
        for _ in range(5):
            try:
                if experiment:
                    words = marks[beat["word_start_idx"]:beat["word_end_idx"]+1]
                    scene = author_scene(spec,beat=beat,marks=words,frames=frame_counts[index])
                else:
                    scene = author_scene(spec) if meta.get("serie") else _call_gemini_json(spec, timeout_sec=75)
                if not scene:
                    raise ValueError("Los servicios de diseño no devolvieron una maqueta.")
                scene["strategy"] = name
                scene["location"] = locations[index]
                if meta.get("serie") and not any(n.get("focus") or n.get("proof") for n in scene.get("nodes",[])):
                    raise ValueError("Indica en subjectIndex la pieza que explica la frase.")
                if meta.get("serie") and not any(n.get("keys") for n in scene["nodes"]):
                    raise ValueError("Anima la pieza que explica la frase en motion.")
                if needs_host or (meta.get("serie") and scene.get("gesture") == "react"):
                    from miga import place_host
                    place_host(scene, meta.get("npc_suit") or "chaleco")
                if not experiment:
                    validate_scene(scene)
                if meta.get("serie"):
                    scene = fit_scene(scene, index, add_location=True)
                check_strategies((previous or []) + [scene], history)
                break
            except (ValueError, KeyError, TypeError) as exc:
                print(f"[ARTE] Ajustando plano {index+1}: {exc}", flush=True)
                reason = str(exc)
                spec += (" Corrige la pieza principal y su movimiento en subjectIndex y motion. "
                         if meta.get("serie") else " Corrige las piezas animadas y sus keys. ") + reason
        else:
            raise SceneDesignError(f"No se pudo generar el plano {index+1}/{len(lines)} ({name}): {reason}")
        return scene

    # Las estrategias ya se auditaron en conjunto. Dos solicitudes simultáneas acortan
    # la espera de red sin cargar dos renders en memoria.
    from concurrent.futures import ThreadPoolExecutor, as_completed
    scenes = list(saved.get("scenes", []))[:len(lines)]
    scenes.extend([None] * (len(lines) - len(scenes)))
    if frame_counts is not None:
        if len(frame_counts) != len(lines) or any(n <= 0 for n in frame_counts):
            raise ValueError("Cada plano necesita su duración en fotogramas.")
        for i, scene in enumerate(scenes):
            if scene is not None:
                try:
                    scenes[i] = fit_scene(scene, i)
                except (ValueError, KeyError, TypeError, IndexError) as exc:
                    layout_feedback[str(i)] = str(exc)
                    scenes[i] = None

    def save_progress():
        if checkpoint:
            tmp = checkpoint.with_suffix(".tmp")
            pending_notes = {str(i):layout_feedback[str(i)] for i, scene in enumerate(scenes)
                             if scene is None and str(i) in layout_feedback}
            save_json(tmp, {**saved, "scenes":scenes, "layout_feedback":pending_notes})
            tmp.replace(checkpoint)

    save_progress()
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {pool.submit(construct, i):i for i, scene in enumerate(scenes) if scene is None}
        failure = None
        for task in as_completed(futures):
            if task.cancelled():
                continue
            index = futures[task]
            try:
                scenes[index] = task.result()
            except Exception as exc:
                layout_feedback[str(index)] = str(exc)
                save_progress()
                if failure is None:
                    failure = exc
                    for pending in futures:
                        pending.cancel()
            else:
                save_progress()
                done_cnt = sum(1 for s in scenes if s is not None)
                try:
                    from whatsapp_monitor import update_live_progress
                    update_live_progress({
                        "progress_pct": min(44, max(23, round(22 + (done_cnt / max(1, len(lines))) * 22))),
                        "phase": f"3/3 Diseñando maquetas 3D originales ({done_cnt}/{len(lines)})",
                        "step_detail": f"Plano {done_cnt}/{len(lines)} diseñado ({setting})",
                        "shots_designed": done_cnt,
                        "shots_total": len(lines),
                    })
                except Exception:
                    pass
                print(f"[ARTE] Plano original {index+1}/{len(lines)} diseñado.", flush=True)
        if failure is not None:
            raise failure
    for index in range(len(scenes)):
        try:
            check_strategies(scenes[:index+1], history)
        except ValueError:
            scenes[index] = construct(index, scenes[:index])
            save_progress()
    return scenes
