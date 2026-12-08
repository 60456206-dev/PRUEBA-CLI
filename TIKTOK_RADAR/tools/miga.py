"""Identidad de la presentadora y composición de los planos originales en Remotion."""
import hashlib
import json
import math
import subprocess
import tempfile
from contextlib import nullcontext
from pathlib import Path


VECTOR = {"type":"ARRAY","items":{"type":"NUMBER"}}
MATERIALS = ("paint", "rubber", "cloth", "metal", "glass", "ceramic", "wood", "signal")
CAMERA_MOVES = ("locked", "arc", "dolly", "truck", "pedestal")
PRIMITIVE = {"type":"OBJECT","properties":{
    "shape":{"type":"STRING","enum":["box","sphere","torus","cylinder","cone"]},
    "color":{"type":"STRING"}, "pos":VECTOR,"size":VECTOR,"rot":VECTOR,
    "material":{"type":"STRING","enum":list(MATERIALS)}, "focus":{"type":"BOOLEAN"},
    "proof":{"type":"STRING"}, "visibleDuring":{"type":"ARRAY","items":{"type":"NUMBER"}},
    "midPos":VECTOR,"midRot":VECTOR,"endPos":VECTOR,"endRot":VECTOR},
    "required":["shape","pos","size","color"]}
SCENE_SCHEMA = {"type":"OBJECT","properties":{
    "sky":{"type":"ARRAY","items":{"type":"STRING"}},
    "camera":{"type":"OBJECT","properties":{"pos":VECTOR,"at":VECTOR,"fov":{"type":"NUMBER"},"move":{"type":"STRING","enum":list(CAMERA_MOVES)}},
              "required":["pos","at","fov"]},
    "gesture":{"type":"STRING","enum":["rest","point","hold"]},
    "nodes":{"type":"ARRAY","items":PRIMITIVE}},
    "required":["sky","camera","nodes"]}


def author_scene(spec):
    from editorial_director import _call_gemini_json
    instruction = (
        " Construye entre 10 y 30 piezas con volumen, uniones y detalles funcionales. "
        "Todos los vectores son [x,y,z]. Elige uno o dos colores vivos para los objetos que explican la frase "
        "y una paleta más tranquila para el fondo. Elige material por pieza. Usa glass para vidrio real y metal "
        "para superficies pulidas. Marca con focus=true las piezas que deben verse juntas para explicar la frase. "
        "Pon en proof un nombre corto a la evidencia indispensable, como la punta de un vector. "
        "Si la acción la revela en el transcurso del plano, visibleDuring son dos fracciones entre 0 y 1. "
        "Describe anticipación, acción y consecuencia con pos, midPos y endPos o rotaciones. "
        "Anima al menos una respuesta secundaria motivada: giro de rueda, articulación, aguja o pieza que se libera. "
        "Elige un movimiento de cámara que revele la acción. Usa locked si el espectador compara posiciones. "
        "Reserva debajo de la acción el espacio de subtítulos. sky son dos colores hexadecimales. "
        "Deja sitio para Miga si participa. Elige su gesto en gesture. Su cuerpo se añade por separado.")
    scene = _call_gemini_json(spec + instruction, timeout_sec=100, response_schema=SCENE_SCHEMA) or {}
    for node in scene.get("nodes", []):
        keys = []
        for prefix, time in (("mid", .48), ("end", 1)):
            pose = {field:node.pop(prefix + field.title()) for field in ("pos","rot")
                    if prefix + field.title() in node}
            if pose:
                keys.append(dict(t=time, **pose))
        if keys:
            node["keys"] = keys
    return scene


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
    elif space:
        pieces.extend([block([0,.85,-.23],[.38,.52,.18],"#586074"),
                       block([-.17,1.02,.22],[.12,.05,.035],"#ec884b")])
    elif coat:
        pieces.append(block([0,.55,0],[.56,.23,.40],base))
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
        side, step = -.13*height, .16*distance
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
        return dict(block(pos, size, color), material=material)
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
        part([0,.16,.269],[.135,.029,.025],"#844c46"),
    ]
    for side in (-1,1):
        x = side*.15
        head.extend([part([side*.318,.31,-.008],[.068,.138,.14],skin),
                     part([x,.441,.263],[.118,.033,.028],hair),
                     dict(pos=[x,.342,.263], keys=[dict(t=.54,size=[1,1,1]),
                          dict(t=.57,size=[1,.12,1]),dict(t=.607,size=[1,1,1])],
                          children=[part([0,0,.012],[.096,.105,.033],ink),
                                    part([-.018,.026,.032],[.024,.022,.012],"#fff7df")])])
    parts = [dict(pos=[0,1.12,0], rot=[0,-3,0], keys=[dict(t=.65,rot=[1,3,0]),dict(t=1,rot=[0,2,0])],
                  children=head), part([0,.85,0],[.53,.53,.36],"#475671","cloth")]
    gesture = pose.get("gesture", scene.pop("gesture", "rest"))
    base = outfit[0].get("color","#71848e")
    for side in (-1,1):
        lift = (68 if gesture=="hold" or (gesture=="point" and side==1) else 9)
        arm = dict(pos=[side*.324,1.045,0],rot=[-lift*.75,0,side*5],
                   keys=[dict(t=.47,rot=[-lift,side*4,side*8]),dict(t=1,rot=[-lift*.9,side*2,side*6])],
                   children=[part([0,-.10,0],[.166,.24,.20],base,"cloth"),
                             part([0,-.235,0],[.157,.055,.193],"#536479","cloth"),
                             part([0,-.314,.02],[.148,.145,.18],skin)])
        parts.extend([arm,part([side*.15,.31,0],[.215,.52,.30],"#37465d","cloth"),
                      part([side*.15,.08,.035],[.24,.16,.39],ink,"rubber"),
                      part([side*.15,.033,.052],[.248,.042,.405],"#66727d","rubber")])
    parts.extend(outfit)
    scene["nodes"].append({**{k:pose[k] for k in ("pos","rot","size","keys") if k in pose},
                           "children":parts,"focus":True,"character":"Miga"})


def render_shots(scenes, starts, total_frames, cache):
    from ensamblador_final import _scene_source_hash
    from remotion_renderer import render_remotion_batch
    from visual_originality import digest

    if not scenes or len(starts) != len(scenes) or starts[0] != 0:
        raise ValueError("Cada escena necesita un inicio en la línea de montaje.")
    cache.mkdir(exist_ok=True)
    engine_hash = _scene_source_hash()
    order = []
    for index, (scene, start, end) in enumerate(zip(scenes, starts, [*starts[1:], total_frames]), 1):
        frames = end - start
        if frames <= 0:
            raise ValueError(f"El plano {index} carece de fotogramas.")
        props = dict(scenes=[scene], starts=[0], durationInFrames=frames)
        job = dict(compositionId="SerieMiga", inputProps=props, crf=15)
        signature = hashlib.sha256(json.dumps([engine_hash, job], sort_keys=True).encode()).hexdigest()
        clip = cache / f"SH{index:02d}-{signature}.mp4"
        receipt = clip.with_suffix(".sha256")
        verified = clip.is_file() and receipt.is_file() and receipt.read_bytes() == digest(clip).encode("ascii")
        if not verified:
            result = render_remotion_batch([dict(job, outputLocation=str(clip))], concurrency=1, timeout_sec=3600)
            if not result.get(str(clip)):
                raise RuntimeError(f"Remotion interrumpió el plano {index}/{len(scenes)}.")
            count = subprocess.check_output([
                "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                "stream=nb_frames", "-of", "csv=p=0", str(clip),
            ], text=True).strip()
            if count != str(frames):
                raise RuntimeError(f"Plano {index} incompleto: {count} de {frames} fotogramas.")
            receipt.write_text(digest(clip), encoding="ascii")
        print(f"[MIGA] Plano {index}/{len(scenes)} verificado ({frames} fotogramas).", flush=True)
        order.extend([f"file {clip.name}", f"duration {frames / 24:.9f}"])
    playlist = cache / "orden.ffconcat"
    playlist.write_text("\n".join(order) + "\n", encoding="ascii")
    return playlist


def render(scenes, starts, duration, audio, captions, output, cover, *, cache=None):
    from revision_local_miga import prepare_layout
    total_frames = round(duration*24)
    feedback = cache.parent.with_name(cache.parent.name+"_AJUSTES.json") if cache is not None else None
    prepare_layout(scenes, starts, total_frames, feedback)
    silent = captions.parent / "remotion.mp4"
    workspace = nullcontext(cache) if cache is not None else tempfile.TemporaryDirectory(dir=captions.parent)
    with workspace as folder:
        playlist = render_shots(scenes, starts, total_frames, Path(folder))
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat",
                        "-i", str(playlist), "-map", "0:v:0", "-c", "copy", str(silent)], check=True)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-ss",str(max(0,starts[1]/72) if len(starts)>1 else 0),
                    "-i",str(silent),"-frames:v","1",str(cover)], check=True)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(silent),"-i",str(audio),
                    "-vf","ass=subtitles.ass","-map","0:v","-map","1:a","-c:v","libx264","-preset","veryfast",
                    "-crf","17","-c:a","copy","-movflags","+faststart",str(output)],cwd=captions.parent,check=True)
