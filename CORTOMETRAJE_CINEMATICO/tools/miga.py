"""Identidad del personaje y composición de los planos originales en Remotion."""
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
from contextlib import nullcontext
from pathlib import Path


def _normalize_hex_color(value):
    if not isinstance(value, str):
        return value
    raw = value.strip()
    if raw.lower().startswith("0x"):
        raw = "#" + raw[2:]
    elif re.fullmatch(r"[0-9a-fA-F]{6}|[0-9a-fA-F]{3}", raw):
        raw = "#" + raw
    if re.fullmatch(r"#[0-9a-fA-F]{3}", raw):
        raw = "#" + "".join(ch * 2 for ch in raw[1:])
    return raw.lower() if re.fullmatch(r"#[0-9a-fA-F]{6}", raw) else value


VECTOR = {"type":"ARRAY","items":{"type":"NUMBER"},"minItems":3,"maxItems":3}
MATERIALS = ("paint", "rubber", "cloth", "metal", "glass", "ceramic", "wood", "signal", "stone", "skin", "water")
CAMERA_MOVES = ("locked", "arc", "dolly", "truck", "pedestal")
LIGHTING = {"type":"OBJECT","properties":{
    "key":{"type":"STRING"}, "fill":{"type":"STRING"}, "rim":{"type":"STRING"},
    "exposure":{"type":"NUMBER","minimum":0.7,"maximum":1.25}},
    "required":["key","fill","rim","exposure"]}
PRIMITIVE = {"type":"OBJECT","properties":{
    "shape":{"type":"STRING","enum":["box","sphere","torus","cylinder","cone"]},
    "color":{"type":"STRING"}, "pos":VECTOR,"size":VECTOR,"rot":VECTOR,
    "material":{"type":"STRING","enum":list(MATERIALS)},
    "curve":{"type":"STRING","enum":["smooth","linear","fall"]},
    "visibleDuring":{"type":"ARRAY","items":{"type":"NUMBER"},"minItems":2,"maxItems":2},
    "midPos":VECTOR,"midRot":VECTOR,"endPos":VECTOR,"endRot":VECTOR},
    "required":["shape","pos","size","color"]}
SCENE_SCHEMA = {"type":"OBJECT","properties":{
    "sky":{"type":"ARRAY","items":{"type":"STRING"},"minItems":2,"maxItems":2},
    "lighting":LIGHTING,
    "camera":{"type":"OBJECT","properties":{"pos":VECTOR,"at":VECTOR,"fov":{"type":"NUMBER"},"move":{"type":"STRING","enum":list(CAMERA_MOVES)}},
              "required":["pos","at","fov"]},
    "sound":{"type":"OBJECT","properties":{
        "cue":{"type":"STRING","enum":["paper","click","highlighter"]},
        "at":{"type":"NUMBER","minimum":0,"maximum":1}},"required":["cue","at"]},
    "gesture":{"type":"STRING","enum":["rest","point","hold","react"]},
    "reactionAt":{"type":"NUMBER","minimum":0.05,"maximum":0.85},
    "nodes":{"type":"ARRAY","items":PRIMITIVE,"minItems":3},
    "subjectIndex":{"type":"INTEGER","minimum":0},
    "evidence":{"type":"ARRAY","items":{"type":"OBJECT","properties":{
        "nodeIndex":{"type":"INTEGER","minimum":0},"name":{"type":"STRING"}},
        "required":["nodeIndex","name"]}},
    "motion":{"type":"OBJECT","properties":{
        "nodeIndex":{"type":"INTEGER","minimum":0},"field":{"type":"STRING","enum":["pos","rot"]},
        "mid":VECTOR,"end":VECTOR},"required":["nodeIndex","field","end"]}},
    "required":["sky","lighting","camera","nodes","subjectIndex","motion"]}


def author_scene(spec, *, beat=None, marks=None, frames=None):
    from editorial_director import _call_gemini_json
    motion_direction = (
        "Para volver al inicio, indica un punto intermedio en mid. Describe anticipación, acción y "
        "consecuencia con pos, midPos y endPos o rotaciones. Anima una respuesta secundaria motivada. "
        if beat is None else
        "Indica solo el destino de la pieza principal en motion.end. El motor calcula el tiempo y "
        "la respuesta. Anima otras piezas solo si su movimiento se deriva del cambio de la principal. "
    )
    instruction = (
        " Modela las piezas del mecanismo y sus conexiones inmediatas. Construye sus detalles funcionales "
        "con unas 10 a 30 piezas cuando la acción lo requiera. El entorno más lejano se modela después. "
        "Usa las piezas necesarias para distinguir la escala, "
        "las superficies de apoyo y el entorno a distintas distancias. En un general, dedica geometría "
        "a la silueta del lugar. En un detalle, conserva una conexión visible con su instalación. "
        "Simplifica lo lejano y detalla la pieza que actúa. "
        "Todos los vectores son [x,y,z]. Elige uno o dos colores vivos para los objetos que explican la frase "
        "y escoge los pigmentos de paredes, suelo y carpintería propios del lugar. En lighting define los colores "
        "hexadecimales de la fuente principal (key), el relleno ambiental (fill) y el contraluz (rim), y la "
        "exposición entre 0.7 y 1.25. Motívalos por el espacio y conserva detalle en piel y superficies claras. "
        "Elige material por pieza. Usa glass para vidrio real y metal "
        "para superficies pulidas. Usa wood para madera, cloth para tejido, stone para piedra y water para agua. "
        "En curve elige linear para un giro uniforme o una cinta, fall solo para la caída libre desde el reposo "
        "con posición final más baja, y smooth para gestos controlados. "
        "En subjectIndex indica el índice de la pieza que explica la frase (la primera es 0). "
        "En motion indica el índice de la pieza que se mueve, el campo pos o rot y su valor final absoluto "
        f"en end. {motion_direction}Esa acción debe verse mientras suena la frase. "
        "En evidence enumera solo las otras piezas imprescindibles para demostrarla, "
        "mediante nodeIndex y su función en la acción. Puedes dejar evidence vacío. "
        "El decorado queda en nodes. "
        "Si la acción la revela en el transcurso del plano, visibleDuring son dos fracciones entre 0 y 1. "
        "Solo si ocurre un contacto reconocible, indica en sound el instante at (fracción de 0 a 1) y "
        "el efecto cue: click para un mecanismo, paper para papel, highlighter para un trazo. "
        "Elige un movimiento de cámara que revele la acción. Usa locked si el espectador compara posiciones. "
        "Conserva contraste de luminosidad entre figura y fondo. Organiza primer término, acción y entorno "
        "en tres profundidades y evita que se solapen las siluetas de las pruebas. "
        "Reserva debajo de la acción el espacio de subtítulos. sky son dos colores hexadecimales. "
        "Deja sitio para Karlo si participa. Elige su gesto en gesture. Su cuerpo se añade por separado. "
        "Usa react solo si la acción del desglose pide que Karlo reaccione a un resultado visible. En reactionAt indica "
        "la fracción del plano en que se revela ese resultado (0.05 a 0.85). Mantén la evidencia a la vista.")
    schema = SCENE_SCHEMA
    if beat is not None:
        from karlo_experiment import experiment_schema, choreograph, direction
        instruction += direction(beat)
        schema = experiment_schema(schema)
        if beat.get("discovery_stage") in ("explicacion","reto"):
            schema["properties"]["highlight"] = {"type":"STRING"}
            instruction += (
                " Si una frase breve ayuda al dibujo, en highlight copia de dos a cinco palabras "
                "consecutivas de la locución de este plano para rotular el cambio. No inventes cifras. "
                "Omite el campo cuando el gráfico se entiende sin rótulo."
            )
    scene = _call_gemini_json(spec + instruction, timeout_sec=100, response_schema=schema)
    if not scene:
        raise ValueError("Los servicios de diseño no devolvieron una maqueta.")
    label = scene.pop("highlight", None)
    if beat and isinstance(label,str):
        words = label.strip().split()
        literal = " ".join(words)
        if (2 <= len(words) <= 5 and len(literal) <= 32 and
                " "+literal+" " in " "+" ".join(beat["text"].split())+" "):
            scene["highlight"] = literal
    nodes = scene.get("nodes")
    if not isinstance(nodes, list) or not nodes or not all(isinstance(n, dict) for n in nodes):
        raise ValueError("Faltan las piezas de la maqueta.")
    if isinstance(scene.get("sky"), list):
        scene["sky"] = [_normalize_hex_color(c) for c in scene["sky"]]
    if isinstance(scene.get("lighting"), dict):
        for k in ("key", "fill", "rim"):
            if k in scene["lighting"]:
                scene["lighting"][k] = _normalize_hex_color(scene["lighting"][k])
        exp = scene["lighting"].get("exposure")
        if type(exp) in (int, float) and not isinstance(exp, bool):
            scene["lighting"]["exposure"] = round(min(1.25, max(0.7, float(exp))), 3)
    for node in nodes:
        if "color" in node:
            node["color"] = _normalize_hex_color(node["color"])
    def selected(index):
        if type(index) is not int or not 0 <= index < len(nodes):
            raise ValueError("El índice debe señalar una pieza existente, empezando en cero.")
        return nodes[index]
    if "subjectIndex" in scene:
        selected(scene.pop("subjectIndex"))["focus"] = True
    for item in scene.pop("evidence", []):
        name = item.get("name") if isinstance(item, dict) else None
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Indica qué demuestra cada pieza incluida en evidence.")
        selected(item.get("nodeIndex")).update(focus=True, proof=name.strip())
    moving = None
    if "motion" in scene:
        motion = scene.pop("motion")
        if not isinstance(motion, dict) or motion.get("field") not in ("pos", "rot"):
            raise ValueError("La acción necesita una posición o rotación final.")
        moving = selected(motion.get("nodeIndex"))
        moving["focus"] = True
        field = motion["field"]
        end = motion.get("end")
        initial = moving.get(field, [0,0,0])
        mid_field = "mid" + field.title()
        mid = motion.get("mid", moving.get(mid_field, initial))
        has_other_anim = any(
            any(k in n for k in ("midPos", "endPos", "midRot", "endRot")) for n in nodes
        )
        if not isinstance(end, list) or len(end) != 3 or (end == initial and mid == initial and not has_other_anim):
            raise ValueError("La pieza elegida necesita un desplazamiento o giro visible.")
        if end != initial or mid != initial:
            if "mid" in motion:
                moving[mid_field] = mid
            moving["end" + field.title()] = end
    for node in nodes:
        keys = []
        for prefix, time in (("mid", .48), ("end", 1)):
            pose = {field:node.pop(prefix + field.title()) for field in ("pos","rot")
                    if prefix + field.title() in node}
            if pose:
                keys.append(dict(t=time, **pose))
        if keys:
            node["keys"] = keys
    if beat is not None:
        if not isinstance(scene.get("demonstration"), dict) or not moving or not moving.get("keys"):
            raise ValueError("El experimento necesita una demostración y un movimiento principal.")
        choreograph(scene, motion, beat, marks, frames)
    return scene


def location_geometry(setting, location, scene):
    """Construye el lugar alrededor de la acción en unidades de ancho de encuadre."""
    from editorial_director import _call_gemini_json

    piece = {"type":"OBJECT","properties":{k:PRIMITIVE["properties"][k] for k in ("shape","color","pos","size","rot")}}
    piece["properties"].update(count={"type":"INTEGER"},step=VECTOR,
                               material={"type":"STRING","enum":list(MATERIALS)})
    piece["required"] = ["shape","color","pos","size"]
    landmark = {"type":"OBJECT","properties":{"name":{"type":"STRING"},"pieces":{
        "type":"ARRAY","items":piece,"minItems":2}},"required":["name","pieces"]}
    schema = {"type":"OBJECT","properties":{"ground":{"type":"STRING"},"landmarks":{
        "type":"ARRAY","items":landmark,"minItems":3,"maxItems":5}},"required":["ground","landmarks"]}
    prompt = (f"Escenografía de miniaturas para {setting}. Localización concreta: {location}. "
              f"Acción que ya existe en primer término: {scene['strategy']}. Diseña de tres a cinco elementos "
              "reconocibles que sólo tengan sentido allí. Construye cada silueta con varias piezas. "
              "Distribuye estructuras cercanas, intermedias y lejanas. Modela el terreno y los límites del "
              "lugar; en interiores incluye paredes o aberturas. Evita una tarima sobre un degradado vacío. "
              "La escena se mira desde +Z. Coordenadas [x,y,z], suelo y=0, un ancho de encuadre=1. "
              "Zona principal x entre -0.65 y 0.65, y entre 0 y 1.5, z entre -1.8 y 0. "
              "Deja aire tras el centro del mecanismo, reparte siluetas a ambos lados. "
              "ground es el pigmento del terreno. pos es el centro de la pieza, size su tamaño completo, "
              "rot en grados. count y step repiten postes, ventanas, plantas o gradas cuando corresponde. "
              "Elige colores de paredes, suelo, aberturas y carpintería por el lugar y su uso. Declara el "
              "material de sus piezas, usa colores hexadecimales y un máximo de 72 sólidos.")
    cam = scene["camera"]
    target = cam["at"]
    dx, dy, dz = (e-t for e,t in zip(cam["pos"],target))
    width = 2*math.sqrt(dx*dx+dy*dy+dz*dz)*math.tan(math.radians(cam.get("fov",36)/2))*9/16
    angle = math.atan2(dx,dz)
    floors = [n["pos"][1]-n["size"][1]/2 for n in scene["nodes"] if n.get("shape")=="box" and
              "pos" in n and "size" in n and not n.get("keys") and not any(n.get("rot",[0,0,0])[::2])
              and n["size"][1]<min(n["size"][0],n["size"][2]) and n["size"][0]*n["size"][2]>.10*width**2]
    floor_y = min(floors,default=target[1]-.62*width)
    for node in scene["nodes"]:
        if node.get("character") in ("Karlo","Miga"):
            feet = [p["pos"][1] for p in [node,*node.get("keys",[])] if "pos" in p]
            floor_y = min([floor_y,*feet])
    for _ in range(3):
        design = _call_gemini_json(prompt,timeout_sec=90,response_schema=schema) or {}
        try:
            group = build_location(design)
            group.update(pos=[target[0]-.85*width*math.sin(angle),floor_y,
                              target[2]-.85*width*math.cos(angle)],
                         rot=[0,math.degrees(angle),0],size=[width]*3,scenery=location)
            return group
        except (KeyError,TypeError,ValueError) as error:
            prompt += f" Corrige la geometría del lugar: {error}."
    raise ValueError(f"No se pudo construir el escenario {location}.")


def build_location(design):
    from visual_originality import validate_scene
    ground = block([0,-.18,-1],[10,.32,7],_normalize_hex_color(design["ground"]))
    features = []
    total = 0
    for landmark in design["landmarks"]:
        parts = []
        for piece in landmark["pieces"]:
            if "color" in piece:
                piece = {**piece, "color": _normalize_hex_color(piece["color"])}
            count = piece.get("count",1)
            if type(count) is not int or not 1 <= count <= 12:
                raise ValueError("Repetición de piezas fuera de rango")
            pos,step = piece["pos"],piece.get("step",[0,0,0])
            if len(pos)!=3 or len(step)!=3 or (count>1 and not any(step)):
                raise ValueError("Posición o separación de piezas inválida")
            if len(piece["size"])!=3 or any(not -2.5<=v<=2.5 for v in pos) or any(not 0<v<=6 for v in piece["size"]):
                raise ValueError("Las piezas deben caber en la localización indicada")
            for i in range(count):
                parts.append({**{k:piece[k] for k in ("shape","color","size","rot","material") if k in piece},
                              "pos":[round(a+i*b,4) for a,b in zip(pos,step)]})
        if len(parts)<2 or not landmark["name"].strip():
            raise ValueError("Falta la forma reconocible de un elemento del lugar")
        features.append(dict(landmark=landmark["name"],children=parts))
        total+=len(parts)
    if not 3<=len(features)<=5 or not 9<=total<=72:
        raise ValueError("Construye de tres a cinco elementos con entre 9 y 72 sólidos en total")
    group = dict(children=[ground,*features])
    # Comprobar pigmentos, tamaños y formas antes de añadir el decorado al plano animado.
    validate_scene(dict(strategy="Comprobar decorado",sky=["#ffffff","#ffffff"],
                        camera=dict(pos=[0,1,4],at=[0,0,0],keys=[dict(t=1,pos=[0,1,4])]),nodes=[group]))
    return group


def block(pos, size, color):
    return dict(shape="box", pos=pos, size=size, color=color)


def contextual_outfit(label):
    label = label.casefold()
    space = "espacial" in label or "astr" in label
    vest = "chaleco" in label
    coat = "bata" in label or "abrigo" in label
    base = "#ddd8ca" if space or coat else "#f09739" if vest else "#347483"
    pieces = [block([0,.85,0],[.56,.56,.40],base),
              block([0,.84,.211],[.035,.50,.025],"#273c50"),
              block([.14,.92,.22],[.13,.10,.035],"#598aa1")]
    if vest:
        for y in (.70,.98):
            pieces.append(block([0,y,.218],[.56,.05,.026],"#e9e9ae"))
    elif "delantal" in label:
        pieces.extend([dict(block([0,.67,.24],[.56,.34,.034],"#21847e"),material="cloth"),
                       dict(block([0,.99,.24],[.31,.24,.033],"#21847e"),material="cloth"),
                       block([0,.73,.268],[.56,.045,.026],"#edaf59"),
                       block([.13,.80,.271],[.14,.10,.022],"#df7058")])
        for x in (-.13,.13):
            pieces.append(block([x,1.10,.19],[.045,.21,.045],"#edaf59"))
    elif space:
        pieces.extend([block([0,.85,-.23],[.38,.52,.18],"#586074"),
                       block([-.17,1.02,.22],[.12,.05,.035],"#ec884b")])
    elif coat:
        pieces.append(block([0,.55,0],[.56,.23,.40],base))
    pieces[0]["material"] = "cloth"
    return pieces


def place_host(scene, label="chaleco"):
    pose = scene.pop("host", None)
    if not isinstance(pose, dict):
        cam = scene["camera"]
        target, eye = cam["at"], cam["pos"]
        dx, dy, dz = [a-b for a,b in zip(eye,target)]
        distance = math.sqrt(dx*dx+dy*dy+dz*dz)
        horizontal = max(.01,math.hypot(dx,dz))
        height = 2*distance*math.tan(math.radians(cam.get("fov",36))/2)
        side, step = -.21*height, .05*distance
        x = target[0] + (side*dz+step*dx)/horizontal
        z = target[2] + (-side*dx+step*dz)/horizontal
        scale = .28*height
        pose = dict(pos=[x,target[1]-.70*scale,z],size=[scale]*3,
                    rot=[0,math.degrees(math.atan2(dx,dz)),0])
    outfit = pose.pop("outfit", None)
    if not isinstance(outfit,list) or not (1 <= len(outfit) <= 15):
        outfit = contextual_outfit(label)
    # El pivote de la cabeza está en el cuello y el de cada brazo, en el hombro.
    skin, hair, ink = "#bf8662", "#392e35", "#252c3a"
    def part(pos, size, color, material="paint"):
        return dict(block(pos, size, color), material="skin" if color in (skin,"#b57a5b") else material)
    head = [
        part([0,.31,0],[.63,.61,.52],skin),
        part([0,.64,-.012],[.67,.16,.56],hair),
        part([-.20,.55,.236],[.25,.16,.10],hair),
        part([-.31,.39,-.02],[.09,.33,.43],hair),
        part([.25,.52,-.15],[.17,.27,.26],hair),
        part([-.07,.68,.08],[.38,.09,.25],"#493640"),
        part([.22,.54,.29],[.17,.065,.07],"#18cfbe","ceramic"),
        part([.29,.59,.29],[.065,.08,.07],"#18cfbe","ceramic"),
        part([0,.255,.269],[.072,.068,.055],"#b57a5b"),
        dict(part([0,.16,.269],[.135,.029,.025],"#753e3c"), facial="mouth"),
    ]
    for side in (-1,1):
        x = side*.15
        head.extend([part([side*.318,.31,-.008],[.068,.138,.14],skin),
                     dict(part([x,.441,.263],[.118,.033,.028],hair), facial="brow"),
                     dict(facial="eye",pos=[x,.342,.263], keys=[dict(t=.54,size=[1,1,1]),
                          dict(t=.57,size=[1,.12,1]),dict(t=.607,size=[1,1,1])],
                          children=[part([0,0,.012],[.096,.105,.033],ink),
                                    part([-.018,.026,.032],[.024,.022,.012],"#fff7df")])])
    gesture = pose.get("gesture", scene.pop("gesture", "rest"))
    head_keys = [dict(t=.32,rot=[2,5,-1]),dict(t=.63,rot=[1,4,0]),dict(t=1,rot=[0,1,0])]
    cue = scene.pop("reactionAt", None)
    if gesture == "react":
        cue = pose.get("reactionAt", cue)
        if type(cue) not in (int, float) or not .05 <= cue <= .85:
            raise ValueError("Para react, indica en reactionAt el instante en que se ve el resultado (0.05–0.85).")
        scene["reactionAt"] = cue
        peak = min(cue + .12, .97)
        head_keys = [dict(t=cue, rot=[0,-3,0]), dict(t=peak, rot=[-12,0,7]), dict(t=1, rot=[-5,0,3])]
    parts = [dict(pos=[0,1.12,0], rot=[0,-3,0], keys=head_keys,
                  children=head), part([0,.85,0],[.53,.53,.36],"#475671","cloth")]
    base = outfit[0].get("color","#71848e")
    for side in (-1,1):
        lift = (68 if gesture=="hold" or (gesture=="point" and side==1) else 9)
        arm = dict(pos=[side*.324,1.045,0],rot=[-lift*.75,0,side*5],
                   keys=[dict(t=.47,rot=[-lift,side*4,side*8]),dict(t=1,rot=[-lift*.9,side*2,side*6])],
                   children=[part([0,-.10,0],[.166,.24,.20],base,"cloth"),
                             part([0,-.235,0],[.157,.055,.193],"#536479","cloth"),
                             part([0,-.314,.02],[.148,.145,.18],skin)])
        if gesture == "point" and side == 1:
            # Anticipar en el hombro y extender el antebrazo alrededor del codo.
            arm["keys"] = [dict(t=.14,rot=[-41,-4,12]), dict(t=.43,rot=[-61,-11,17]),
                           dict(t=.68,rot=[-58,-9,15]),dict(t=1,rot=[-48,-4,9])]
            wrist, hand = arm["children"][1:]
            wrist["pos"][1] += .2
            hand["pos"][1] += .2
            elbow = dict(pos=[0,-.20,0],rot=[-9,0,0],keys=[
                dict(t=.18,rot=[-27,0,0]),dict(t=.51,rot=[-12,0,0]),dict(t=1,rot=[-16,0,0])],
                children=[wrist,hand,part([0,-.20,.06],[.07,.10,.07],skin)])
            arm["children"][1:] = [elbow]
        if gesture == "react":
            arm["keys"] = [dict(t=cue, rot=arm["rot"]), dict(t=peak, rot=[-32,0,side*48]),
                           dict(t=1, rot=[-15,0,side*24])]
        parts.extend([arm,part([side*.15,.31,0],[.215,.52,.30],"#37465d","cloth"),
                      part([side*.15,.08,.035],[.24,.16,.39],ink,"rubber"),
                      part([side*.15,.033,.052],[.248,.042,.405],"#66727d","rubber")])
    parts.extend(outfit)
    scene["nodes"].append({**{k:pose[k] for k in ("pos","rot","size","keys") if k in pose},
                           "children":parts,"focus":True,"character":"Karlo"})


# Remotion cuenta los extremos del intervalo y anima en el reloj del plano completo.
FRAMES_PER_SEGMENT = 48
FRAME_SIZE = (1080, 1920)


def signed_clip(clip):
    from visual_originality import digest
    receipt = clip.with_suffix(".sha256")
    return clip.is_file() and receipt.is_file() and receipt.read_bytes() == digest(clip).encode("ascii")


def verify_frames(clip, frames, label):
    """No confiar en el contador del contenedor si se perdió un fotograma."""
    try:
        probe = subprocess.run([
            "ffprobe", "-v", "error", "-err_detect", "explode", "-select_streams", "V:0",
            "-show_frames", "-show_entries",
            "stream=width,height,nb_frames,r_frame_rate:frame=best_effort_timestamp_time", "-of", "json", str(clip),
        ], capture_output=True, check=True, timeout=max(30,frames//4))
        if probe.stderr.strip():
            raise ValueError("Error al decodificar")
        result = json.loads(probe.stdout)
        stream = result["streams"][0]
        times = [float(row["best_effort_timestamp_time"]) for row in result["frames"]]
        if len(times) != frames:
            raise RuntimeError(f"{label} incompleto: {len(times)} de {frames} fotogramas.")
        if ((stream["width"],stream["height"]) != FRAME_SIZE
                or stream.get("r_frame_rate") != "24/1"
                or stream.get("nb_frames") not in (None,"N/A",str(frames))
                or any(not math.isfinite(t) or abs(t - i/24) > .002 for i,t in enumerate(times))):
            raise ValueError("Formato o reloj inesperado")
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError, IndexError) as error:
        raise RuntimeError(f"{label} inválido para el montaje vertical a 24 fps: {error}") from error


def sign_clip(clip, frames, label):
    from visual_originality import digest
    receipt = clip.with_suffix(".sha256")
    receipt.unlink(missing_ok=True)
    verify_frames(clip, frames, label)
    temporary = receipt.with_suffix(".sha256.tmp")
    temporary.write_text(digest(clip), encoding="ascii")
    os.replace(temporary, receipt)


def render_segment(job, clip, frames, label):
    from remotion_renderer import render_remotion_batch
    # Solo repetir una salida recibida pero dañada. Una interrupción del navegador
    # conserva el punto de reanudación del supervisor.
    for attempt in range(2):
        result = render_remotion_batch([dict(job, outputLocation=str(clip))], concurrency=1,
                                       timeout_sec=180 * (frames + 2))
        if not result.get(str(clip)):
            raise RuntimeError(f"Remotion interrumpió el {label}.")
        try:
            sign_clip(clip, frames, label)
            return
        except RuntimeError as error:
            if attempt:
                raise
            print(f"[MIGA] {error} Se repite únicamente el tramo afectado.", flush=True)


def render_shot(job, clip, frames, label):
    if signed_clip(clip):
        return
    if frames <= FRAMES_PER_SEGMENT:
        render_segment(job, clip, frames, label)
        return

    parts = clip.with_suffix(".partes")
    parts.mkdir(exist_ok=True)
    order = []
    for start in range(0, frames, FRAMES_PER_SEGMENT):
        stop = min(frames, start + FRAMES_PER_SEGMENT)
        part = parts / f"{start:06d}-{stop-1:06d}.mp4"
        if not signed_clip(part):
            render_segment(dict(job, frameRange=[start, stop-1]), part, stop-start,
                           f"{label}, fotogramas {start}–{stop-1}")
        print(f"[MIGA] {label}, {stop}/{frames} fotogramas verificados.", flush=True)
        order.extend([f"file {part.name}", f"duration {(stop-start)/24:.9f}"])
    playlist = parts / "segmentos.ffconcat"
    playlist.write_text("\n".join(order) + "\n", encoding="ascii")
    assembled = parts / "plano.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-y", "-f", "concat",
                    "-i", str(playlist), "-map", "0:v:0", "-c", "copy", str(assembled)], check=True)
    sign_clip(assembled, frames, label)
    os.replace(assembled, clip)
    os.replace(assembled.with_suffix(".sha256"), clip.with_suffix(".sha256"))
    shutil.rmtree(parts)


def render_shots(scenes, starts, total_frames, cache, *, backend="remotion"):
    from ensamblador_final import _scene_source_hash

    if not scenes or len(starts) != len(scenes) or starts[0] != 0:
        raise ValueError("Cada escena necesita un inicio en la línea de montaje.")
    cache.mkdir(exist_ok=True)
    if backend == "egl":
        from original_scene_renderer import Studio, camera_tracks, render_silent_shot
        from visual_originality import digest
        engine = Path(__file__).resolve().parents[1] / "motion_engine"
        # EGL dibuja la geometría declarada. Solo la cámara y sus dependencias provienen de Three.
        inputs = (Path(__file__).with_name("original_scene_renderer.py"), engine / "MigaCamera.mjs",
                  engine / "inspect_miga.mjs", engine / "package-lock.json")
        engine_hash = "egl-" + "".join(digest(path) for path in inputs)
    elif backend == "remotion":
        engine_hash = _scene_source_hash()
    else:
        raise ValueError("Motor de miniaturas desconocido.")
    order = []
    render_t0 = time.monotonic()
    frames_done = 0
    try:
        from whatsapp_monitor import update_live_progress
    except Exception:
        update_live_progress = None
    for index, (scene, start, end) in enumerate(zip(scenes, starts, [*starts[1:], total_frames]), 1):
        frames = end - start
        if frames <= 0:
            raise ValueError(f"El plano {index} carece de fotogramas.")
        props = dict(scenes=[scene], starts=[0], durationInFrames=frames)
        job = dict(compositionId="SerieMiga", inputProps=props, crf=15)
        signature = hashlib.sha256(json.dumps([engine_hash, job], sort_keys=True).encode()).hexdigest()
        clip = cache / f"SH{index:02d}-{signature}.mp4"
        if backend == "egl" and not signed_clip(clip):
            cameras = camera_tracks([scene],[frames])[0]
            with tempfile.TemporaryDirectory(dir=cache) as staging:
                staged = Path(staging)/clip.name
                studio = Studio(1080,1920)
                try:
                    render_silent_shot(studio, scene, cameras, staged)
                finally:
                    studio.close()
                sign_clip(staged,frames,f"plano {index}")
                os.replace(staged,clip)
                os.replace(staged.with_suffix(".sha256"),clip.with_suffix(".sha256"))
        elif backend == "remotion":
            render_shot(job, clip, frames, f"plano {index}/{len(scenes)}")
        frames_done += frames
        if update_live_progress is not None and total_frames > 0:
            frac = min(1.0, frames_done / total_frames)
            pct = min(87, max(45, round(45 + frac * 42)))
            elapsed = max(0.1, time.monotonic() - render_t0)
            rem_frames = max(0, total_frames - frames_done)
            eta = round((elapsed / max(1, frames_done)) * rem_frames + 35)
            update_live_progress({
                "progress_pct": pct,
                "phase": f"3/3 Renderizando planos 3D ({index}/{len(scenes)})",
                "step_detail": f"Plano {index}/{len(scenes)} listo ({frames_done}/{total_frames} fotogramas)",
                "shots_rendered": index,
                "shots_total": len(scenes),
                "frames_done": frames_done,
                "frames_total": total_frames,
                "eta_sec": eta,
            })
        print(f"[MIGA] Plano {index}/{len(scenes)} verificado ({frames} fotogramas).", flush=True)
        order.extend([f"file {clip.name}", f"duration {frames / 24:.9f}"])
    playlist = cache / "orden.ffconcat"
    playlist.write_text("\n".join(order) + "\n", encoding="ascii")
    return playlist


def render(scenes, starts, duration, audio, captions, output, cover, *, cache=None, backend="remotion", plan=None):
    from revision_local_miga import prepare_layout
    total_frames = round(duration*24)
    prepare_layout(scenes, starts, total_frames)
    silent = captions.parent / "remotion.mp4"
    workspace = nullcontext(cache) if cache is not None else tempfile.TemporaryDirectory(dir=captions.parent)
    with workspace as folder:
        if backend == "hybrid":
            from hybrid_render import plan_shots, render as render_hybrid
            counts = [b-a for a,b in zip(starts, [*starts[1:],total_frames])]
            intended = plan_shots(scenes, counts)
            if starts[0] != 0 or (plan is not None and intended != plan):
                raise ValueError("El reparto híbrido no corresponde a los cortes de voz.")
            render_hybrid(scenes,starts,total_frames,Path(folder),silent,output.parent,intended)
        else:
            playlist = render_shots(scenes, starts, total_frames, Path(folder),backend=backend)
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat",
                            "-i", str(playlist), "-map", "0:v:0", "-c", "copy", str(silent)], check=True)
    verify_frames(silent,total_frames,"montaje de planos")
    first_frames = starts[1] if len(starts) > 1 else total_frames
    cover_frame = round((first_frames - 1)*scenes[0].get("reactionAt",.35))
    if backend == "hybrid" and scenes[0].get("experiment"):
        cover_frame = scenes[0]["experiment"]["result_frame"]
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-ss",str(cover_frame/24),
                    "-i",str(silent),"-frames:v","1",str(cover)], check=True)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(silent),"-i",str(audio),
                    "-vf",f"ass={captions.name}","-map","0:v","-map","1:a","-c:v","libx264","-preset","veryfast",
                    "-crf","17","-c:a","copy","-movflags","+faststart",str(output)],cwd=captions.parent,check=True)
