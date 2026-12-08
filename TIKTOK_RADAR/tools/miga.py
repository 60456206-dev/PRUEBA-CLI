"""Identidad de la presentadora y composición de los planos originales en Remotion."""
import math
import subprocess


VECTOR = {"type":"ARRAY","items":{"type":"NUMBER"}}
PRIMITIVE = {"type":"OBJECT","properties":{
    "shape":{"type":"STRING","enum":["box","sphere","torus","cylinder","cone"]},
    "color":{"type":"STRING"}, "pos":VECTOR,"size":VECTOR,"rot":VECTOR,
    "endPos":VECTOR,"endRot":VECTOR},
    "required":["shape","pos","size","color"]}
SCENE_SCHEMA = {"type":"OBJECT","properties":{
    "sky":{"type":"ARRAY","items":{"type":"STRING"}},
    "camera":{"type":"OBJECT","properties":{"pos":VECTOR,"at":VECTOR,"fov":{"type":"NUMBER"}},
              "required":["pos","at","fov"]},
    "nodes":{"type":"ARRAY","items":PRIMITIVE}},
    "required":["sky","camera","nodes"]}


def author_scene(spec):
    from editorial_director import _call_gemini_json
    instruction = (" El esquema final usa una lista plana de 8 a 24 sólidos. sky son 2 colores y todos los vectores son tres números [x,y,z]. Describe la pose inicial "
                   "con pos, rot, size; anima al menos un sólido con endPos o endRot. Colores hexadecimales. "
                   "La cámara mira hacia el objeto. Deja espacio al lado izquierdo para Miga si participa. "
                   "No construyas su cuerpo ni rostro. Prioriza un mecanismo fácil de reconocer.")
    scene = _call_gemini_json(spec + instruction, timeout_sec=80, response_schema=SCENE_SCHEMA) or {}
    for node in scene.get("nodes",[]):
        end = {field:node.pop(key) for key,field in (("endPos","pos"),("endRot","rot")) if key in node}
        if end:
            node["keys"] = [dict(t=1,**end)]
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
    # El origen es el suelo. La ropa y la puesta en escena pertenecen al episodio.
    skin, hair, ink = "#c58b65", "#392e35", "#292b38"
    parts = [block([0,1.43,0],[.63,.61,.52],skin),
             block([0,1.76,-.01],[.67,.16,.55],hair),
             block([-.21,1.65,.23],[.24,.19,.13],hair),
             block([-.32,1.52,0],[.08,.32,.46],hair),
             block([.22,1.66,.29],[.17,.065,.07],"#1ad9c4"),
             block([.29,1.71,.29],[.065,.08,.07],"#1ad9c4"),
             block([0,1.28,.265],[.14,.034,.024],"#854841"),
             block([0,.85,0],[.53,.53,.36],"#475671")]
    for side in [-1,1]:
        parts.extend([block([side*.15,1.46,.268],[.087,.105,.027],ink),
                      block([side*.15,.30,0],[.22,.55,.31],"#324258"),
                      block([side*.15,.075,.05],[.24,.15,.41],ink),
                      block([side*.34,.84,0],[.14,.46,.18],skin)])
    parts.extend(outfit)
    scene["nodes"].append({**{k:pose[k] for k in ("pos","rot","size","keys") if k in pose},
                           "children":parts, "character":"Miga"})


def render(scenes, starts, duration, audio, captions, output, cover):
    from remotion_renderer import render_remotion_batch
    silent = captions.parent / "remotion.mp4"
    props = dict(scenes=scenes, starts=starts, durationInFrames=round(duration*24))
    job = dict(compositionId="SerieMiga", outputLocation=str(silent), inputProps=props)
    if not render_remotion_batch([job], concurrency=1, crf=17, timeout_sec=3600).get(str(silent)):
        raise RuntimeError("No se completó la animación de Miga en Remotion.")
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-ss",str(max(0,starts[1]/72) if len(starts)>1 else 0),
                    "-i",str(silent),"-frames:v","1",str(cover)], check=True)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(silent),"-i",str(audio),
                    "-vf","ass=subtitles.ass","-map","0:v","-map","1:a","-c:v","libx264","-preset","veryfast",
                    "-crf","17","-c:a","copy","-movflags","+faststart",str(output)],cwd=captions.parent,check=True)
