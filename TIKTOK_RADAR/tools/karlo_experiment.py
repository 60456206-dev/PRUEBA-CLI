"""Relacionar la predicción, la acción física y el resultado con la toma final de Karlo."""
import copy
import math

from caption_timing import normalized
from karlo_voice import LEGACY_GREETING, greeting_for

FPS = 24
STAGING = {
    "prediccion": "Presenta las opciones con una acción preparatoria. Deja la respuesta en suspenso.",
    "experimento": "Muestra qué hace Karlo, qué cambia y qué queda fijo. Conserva una referencia visible.",
    "resultado": "Haz visible la consecuencia antes del gesto de Karlo. Deja tiempo para compararla.",
    "explicacion": "Demuestra la causa en la maqueta. Si hay una analogía, muestra qué representa y su límite.",
    "reto": "Plantea otra situación con el mismo principio. Deja al espectador probar su respuesta.",
}
MODES = ("compare", "response", "contact", "roll")
DEMO_SCHEMA = {"type": "OBJECT", "properties": {
    "mode": {"type": "STRING", "enum": list(MODES)},
    "anchor": {"type": "STRING"},
    "referenceIndex": {"type": "INTEGER", "minimum": 0},
    "cause": {"type": "STRING"},
    "effect": {"type": "STRING"},
    "attached": {"type": "ARRAY", "items": {"type": "INTEGER", "minimum": 0}},
}, "required": ["mode", "anchor", "referenceIndex", "cause", "effect"]}


def experiment_schema(base):
    """El motor calcula los tiempos intermedios a partir de la locución."""
    schema = copy.deepcopy(base)
    schema["properties"]["demonstration"] = DEMO_SCHEMA
    schema["required"].append("demonstration")
    del schema["properties"]["motion"]["properties"]["mid"]
    for key in ("midPos", "midRot"):
        del schema["properties"]["nodes"]["items"]["properties"][key]
    return schema


def apply_discovery(beats, discovery, script):
    """Etiquetar cortes sin partir preguntas, alterar el guion auditado ni contar dos saludos."""
    from serie_educativa import DISCOVERY_STAGES
    from scholar_researcher import ScriptReviewError
    if not discovery:
        return
    if set(discovery) != set(DISCOVERY_STAGES):
        raise ScriptReviewError("Faltan etapas del experimento.")
    greeting = greeting_for(script)
    if not greeting:
        raise ScriptReviewError("La locución no comienza con la presentación de Karlo.")
    tokens = greeting.text.split()
    stages = [DISCOVERY_STAGES[0]] * len(tokens)
    for stage in DISCOVERY_STAGES:
        words = discovery[stage].split()
        tokens.extend(words)
        stages.extend([stage] * len(words))
    if tokens != script.split():
        raise ScriptReviewError("La locución ha cambiado tras aprobar el experimento.")
    cursor = 0
    seen = set()
    for beat in beats:
        end = beat["word_end_idx"] + 1
        if (beat["word_start_idx"] != cursor or not cursor < end <= len(tokens)
                or beat["text"].split() != tokens[cursor:end]
                or stages[cursor] != stages[end - 1]):
            raise ScriptReviewError("Un corte mezcla etapas o deja fuera palabras del experimento.")
        stage = stages[cursor]
        beat.update(discovery_stage=stage, music_drop=stage == "resultado" and stage not in seen)
        seen.add(stage)
        cursor = end
    if cursor != len(tokens) or seen != set(DISCOVERY_STAGES):
        raise ScriptReviewError("El montaje deja incompleto el experimento.")


def direction(beat):
    return (
        f" Etapa {beat['discovery_stage']}. {STAGING[beat['discovery_stage']]} "
        "En demonstration usa anchor con una a cuatro palabras consecutivas y únicas de esta frase, "
        "justo cuando debe verse el cambio. Evita el saludo. Describe en cause y effect las dos piezas "
        "y qué se observa. motion mueve la primera, con un único destino distinto del inicio. "
        "referenceIndex señala otra pieza. Selecciona mode según la demostración. "
        "compare compara con una pieza fija, incluso para contar o representar conceptos abstractos. "
        "response mueve la segunda pieza DESPUÉS de la primera, indica endPos o endRot en la segunda. "
        "En compare y response, si la primera arrastra otras piezas rígidamente, indica sus índices en "
        "attached. Modela esas piezas quietas en el estado inicial. El centro de la primera pieza es "
        "el pivote del grupo y su rotación inicial debe ser cero. Excluye la referencia de attached. "
        "contact desplaza una esfera o caja en un solo eje hasta tocar una caja fija, ambas sin rotación. "
        "roll hace rodar una esfera en X sobre una caja horizontal fija, el motor calcula el giro. "
        "Para contact y roll usa motion.field=pos y alinea los cuerpos en profundidad. "
        "La zona plana de la caja de apoyo ocupa el 86 % central de cada lado. Evita los bordes. "
        "Mantén las dos piezas a la vista de principio a fin. La cámara no sustituye el movimiento."
    )


def _event_frame(anchor, beat, marks, frames, response):
    # Una frase repetida no identifica un instante. Pedir un fragmento más específico.
    if not isinstance(anchor, str) or not anchor.strip():
        raise ValueError("Indica la acción hablada en anchor.")
    phrase = [normalized(w) for w in anchor.split()]
    tokens = [normalized(w["text"]) for w in marks]
    if tokens != [normalized(w) for w in beat["text"].split()]:
        raise ValueError("Las marcas de voz no corresponden al plano.")
    matches = [i for i in range(len(tokens)) if tokens[i:i+len(phrase)] == phrase]
    if not 1 <= len(phrase) <= 4 or not all(phrase) or len(matches) != 1:
        raise ValueError("Usa en anchor un fragmento literal y único de una a cuatro palabras.")
    i = matches[0]
    greeting = greeting_for(beat["text"]) or LEGACY_GREETING
    if beat["word_start_idx"] + i < len(greeting.marks):
        raise ValueError("Elige una palabra de la acción después del saludo de Karlo.")
    start = round(beat["start_sec"] * FPS)
    first = marks[i]["start"] * FPS - start
    last = marks[i+len(phrase)-1]["end"] * FPS - start
    # Dejar sitio para el desplazamiento, la respuesta y la lectura de la consecuencia.
    span = frames - 1
    lo = min(6, max(2, span // 5))
    hi = span - min(12 if response else 6, max(2, span // 3))
    hit = max(lo, min(hi, round((first + last) / 2)))
    if hi < lo or hit < first - 2 or hit > last + 2:
        raise ValueError("Elige un anchor con margen para ver el cambio antes del corte.")
    return hit, beat["word_start_idx"] + i


def _touch(moving, fixed, end, rolling):
    """Contacto con una cara plana sin penetración. Las dimensiones son diámetros completos."""
    if any(len(node[k]) != 3 or not all(type(x) in (float,int) and math.isfinite(x) for x in node[k])
           for node in (moving,fixed) for k in ("pos","size")) or min(*moving["size"],*fixed["size"]) <= 0:
        raise ValueError("Usa posiciones finitas y tres dimensiones positivas para cada pieza.")
    if (fixed["shape"] != "box" or moving["shape"] not in ("sphere", "box")
            or any(moving.get("rot", [])) or any(fixed.get("rot", []))):
        raise ValueError("Contacto requiere una caja fija y una esfera o caja, sin rotaciones.")
    start = moving["pos"]
    half = [(a+b)/2 for a,b in zip(moving["size"],fixed["size"])]
    center = fixed["pos"]
    axes = [i for i in range(3) if abs(end[i] - start[i]) > 1e-6]
    if len(axes) != 1 or (rolling and axes != [0]):
        raise ValueError("Indica un desplazamiento en un solo eje, X para rodar.")
    axis = 1 if rolling else axes[0]
    for i in range(3):
        if i != axis:
            # Los biseles dejan una cara plana de ±0,43 en EGL y ±0,455 en Three.
            # Una esfera apoya bajo su centro. Dos cajas deben solapar sus caras planas.
            limit = .43 * (fixed["size"][i] + (moving["size"][i] if moving["shape"] == "box" else 0))
            if max(abs(start[i]-center[i]), abs(end[i]-center[i])) >= limit:
                raise ValueError("La trayectoria no alcanza la cara de apoyo. Alinea las piezas.")
    if rolling:
        if (moving["shape"] != "sphere" or len(set(moving["size"])) != 1
                or abs(start[1]-center[1]-half[1]) > 1e-5):
            raise ValueError("Sitúa una esfera de diámetro uniforme sobre la superficie horizontal.")
        # Rodadura sin deslizamiento. El giro está en grados y se mide visto desde +Z.
        return [0, 0, -math.degrees((end[0]-start[0]) / (moving["size"][0]/2))]
    separation = start[axis]-center[axis]
    if abs(separation) <= half[axis] or (end[axis]-start[axis])*separation >= 0:
        raise ValueError("El contacto debe partir de cuerpos separados y acercarlos.")
    end[axis] = center[axis] + math.copysign(half[axis], separation)
    return None


def _rigid_group(nodes, primary, secondary, attached):
    """Las piezas solidarias comparten el pivote y el reloj local de la pieza conductora."""
    mover = nodes[primary]
    if (not isinstance(attached, list) or any(type(i) is not int or not 0 <= i < len(nodes)
                                             or i in (primary,secondary) for i in attached)
            or len(set(attached)) != len(attached) or any(mover.get("rot",[]))
            or any(nodes[i].get("keys") for i in attached)):
        raise ValueError("attached necesita piezas fijas distintas y un pivote inicial sin rotación.")
    pivot = mover["pos"]
    parts = [mover] + [nodes[i] for i in attached]
    group = dict(pos=pivot,keys=mover.pop("keys"),children=parts,focus=True)
    for part in parts:
        part["pos"] = [x - p for x,p in zip(part["pos"],pivot)]
    nodes[primary] = group
    for i in sorted(attached,reverse=True):
        nodes.pop(i)
    return primary-sum(i<primary for i in attached), secondary-sum(i<secondary for i in attached)


def _result_frame(hit, span, mode):
    return hit + max(1, round((span-hit)*.68)) if mode == "response" else hit


def choreograph(scene, motion, beat, marks, frames):
    """Compilar dos cuerpos y un instante hablado en claves para EGL, Remotion y el inspector."""
    spec = scene.pop("demonstration")
    mode = spec["mode"]
    primary, secondary = motion["nodeIndex"], spec["referenceIndex"]
    nodes = scene["nodes"]
    if (mode not in MODES or any(type(i) is not int or not 0 <= i < len(nodes)
                                for i in (primary,secondary)) or primary == secondary
            or not all(isinstance(spec.get(k),str) and spec[k].strip() for k in ("cause","effect"))):
        raise ValueError("Demuestra la acción con dos piezas distintas e identifica la causa y el efecto.")
    moving, other = nodes[primary], nodes[secondary]
    hit, word = _event_frame(spec.get("anchor"), beat, marks, frames, mode == "response")
    span = frames - 1
    finish = _result_frame(hit, span, mode)
    field = motion["field"]
    end = list(motion["end"])
    if (end == moving.get(field,[0,0,0]) or len(moving.get("keys", [])) != 1 or len(end) != 3
            or any(type(x) not in (float,int) or not math.isfinite(x) for x in end)):
        raise ValueError("Usa un solo destino en motion, distinto del inicio y sin punto intermedio.")
    curve = moving.get("curve","smooth")
    ease = {"smooth":"smooth", "linear":"linear", "fall":"gravity"}[curve]
    pose = {field:end}
    if mode in ("contact", "roll"):
        if field != "pos":
            raise ValueError("El desplazamiento hasta el contacto necesita una posición.")
        spin = _touch(moving,other,end,mode == "roll")
        if spin:
            pose["rot"] = spin
            ease = "linear"
        elif end[1] < moving["pos"][1] and "curve" not in moving:
            ease = "gravity"
    if mode == "compare":
        scene["camera"]["move"] = "locked"
        scene["camera"].pop("keys", None)
    if mode == "response":
        keys = other.get("keys",[])
        if len(keys) != 1 or keys[0]["t"] != 1:
            raise ValueError("La segunda pieza necesita endPos o endRot, sin punto intermedio.")
        final = {k:v for k,v in keys[0].items() if k in ("pos","rot")}
        hold = {k:other.get(k,[0,0,0]) for k in final}
        if not final or hold == final:
            raise ValueError("La respuesta necesita un cambio de posición o de giro.")
        response_curve = {"smooth":"decelerate","linear":"linear","fall":"gravity"}[other.pop("curve","smooth")]
        other["keys"] = [dict(t=hit/span,ease="hold",**hold),
                         dict(t=finish/span,ease=response_curve,**final)]
    else:
        if other.get("keys"):
            raise ValueError("La referencia debe quedarse fija. Para una pieza móvil usa response.")
    moving.pop("curve", None)
    moving["keys"] = [dict(t=hit/span, ease=ease, **pose)]
    attached = spec.pop("attached", [])
    if attached:
        if mode not in ("compare","response"):
            raise ValueError("Usa attached solo en compare o response.")
        primary, secondary = _rigid_group(nodes,primary,secondary,attached)
        spec["referenceIndex"] = secondary
        moving = nodes[primary]
    for node, name in ((moving,"cause"),(other,"effect")):
        node.update(focus=True,proof=node.get("proof") or spec[name],visibleDuring=[0,1])
    if scene.get("sound"):
        scene["sound"]["at"] = hit/span
    if scene.get("gesture") == "react" and beat["discovery_stage"] in ("prediccion","reto"):
        scene.update(gesture="point")
        scene.pop("reactionAt",None)
    if scene.get("gesture") == "react" or beat.get("music_drop"):
        if finish/span <= .85:
            scene.update(gesture="react",reactionAt=max(.05,finish/span))
        else:
            scene.update(gesture="point")
            scene.pop("reactionAt",None)
    scene["experiment"] = dict(**spec, stage=beat["discovery_stage"], primary=primary,
                               word_index=word, frames=frames, action_frame=hit, result_frame=finish)


def validate_experiment(scene, beat, words, frames):
    """Una escena guardada solo vale para su acción, su frase y su reloj de montaje."""
    demo = scene.get("experiment") or {}
    if (demo.get("stage") != beat["discovery_stage"] or demo.get("frames") != frames
            or demo.get("mode") not in MODES):
        raise ValueError("El experimento ha cambiado de etapa o de duración.")
    marks = words[beat["word_start_idx"]:beat["word_end_idx"]+1]
    response = demo["mode"] == "response"
    hit, word = _event_frame(demo["anchor"], beat, marks, frames, response)
    finish = demo["result_frame"]
    span = frames - 1
    if (demo["word_index"] != word or demo["action_frame"] != hit or not hit <= finish < span
            or finish != _result_frame(hit, span, demo["mode"])):
        raise ValueError("La demostración no coincide con las palabras de Karlo.")
    if demo["mode"] == "compare" and (scene["camera"].get("move") != "locked" or scene["camera"].get("keys")):
        raise ValueError("La cámara debe permanecer fija durante la comparación.")
    i, j = demo["primary"], demo["referenceIndex"]
    if i == j or not all(type(k) is int and 0 <= k < len(scene["nodes"]) for k in (i,j)):
        raise ValueError("Se necesitan dos piezas del experimento.")
    moving, other = scene["nodes"][i], scene["nodes"][j]
    for node in (moving,other):
        if (not node.get("proof") or not node.get("focus") or node.get("scenery") or node.get("character")
                or node.get("visibleDuring") != [0,1]):
            raise ValueError("Las piezas de prueba tienen que permanecer visibles.")
    keys = moving.get("keys",[])
    def changed(node, key):
        return any(key[k] != node.get(k,[0,0,0]) for k in ("pos","rot") if k in key)
    if (len(keys) != 1 or keys[0]["t"] != hit/span or not changed(moving,keys[0])
            or "size" in keys[0] or keys[0].get("ease") not in ("smooth","linear","gravity")):
        raise ValueError("La causa debe moverse hasta la palabra elegida.")
    following = other.get("keys",[])
    if response:
        if (len(following) != 2 or following[0]["t"] != hit/span or following[1]["t"] != finish/span
                or following[0].get("ease") != "hold" or changed(other,following[0])
                or any("size" in k for k in following)
                or following[1].get("ease") not in ("decelerate","linear","gravity")
                or not changed(other,following[1])
                or any(k in following[1] and k not in following[0] for k in ("pos","rot"))):
            raise ValueError("La consecuencia debe empezar después de la causa.")
    elif following:
        raise ValueError("La referencia debe permanecer fija.")
    if demo["mode"] in ("contact","roll"):
        end = list(keys[0]["pos"])
        spin = _touch(moving,other,end,demo["mode"] == "roll")
        if end != keys[0]["pos"] or spin != keys[0].get("rot"):
            raise ValueError("El contacto o la rodadura han cambiado.")
    if "reactionAt" in scene and scene["reactionAt"] < finish/span:
        raise ValueError("Karlo se anticipa al resultado.")
    if "sound" in scene and scene["sound"]["at"] != hit/span:
        raise ValueError("El sonido se adelanta o se retrasa respecto a la acción.")
