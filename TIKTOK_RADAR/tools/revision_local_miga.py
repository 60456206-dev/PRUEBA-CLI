"""Comprueba el encuadre del desglose y el movimiento que quedó en el máster."""
import copy
import json
import math
import subprocess
from pathlib import Path

import numpy as np

from visual_originality import MASTER, digest, save_json

ENGINE = Path(__file__).resolve().parents[1] / "motion_engine"


class LayoutCorrectionRequired(ValueError):
    def __init__(self, rows):
        self.review = {"recomendacion": "ajustar", "control": "encuadre", "planos": rows}
        super().__init__("La maqueta oculta o corta un objeto principal: " + json.dumps(rows, ensure_ascii=False))


def inspect_layout(jobs, inspector=None):
    if not jobs:
        return []
    inspector = inspector or ENGINE / "inspect_miga.mjs"
    result = subprocess.run(["node", str(inspector)], input=json.dumps(jobs), text=True,
                            capture_output=True, check=True, timeout=300)
    return json.loads(result.stdout)


def shot_jobs(scenes, starts, total):
    ends = [*starts[1:], total]
    if not scenes or len(scenes) != len(starts) or starts[0] != 0 or any(b <= a for a,b in zip(starts,ends)):
        raise ValueError("Los cortes deben cubrir el montaje en fotogramas consecutivos.")
    return [dict(id=f"SH{i:02}", scene=scene, frames=end-start)
            for i,(scene,start,end) in enumerate(zip(scenes,starts,ends),1)]


def protect_parts(node):
    if node.get("proof"):
        node["focus"] = True
    for child in node.get("children", []):
        protect_parts(child)


def alternate_view(scene, angle):
    candidate = copy.deepcopy(scene)
    for node in candidate["nodes"]:
        protect_parts(node)
    camera = candidate["camera"]
    target = camera["at"]
    rad = math.radians(angle)
    for pose in (camera, *camera.get("keys", [])):
        target = pose.get("at",target)
        if "pos" in pose:
            x,y,z = (a-b for a,b in zip(pose["pos"],target))
            pose["pos"] = [target[0]+x*math.cos(rad)+z*math.sin(rad), target[1]+y,
                           target[2]-x*math.sin(rad)+z*math.cos(rad)]
    return candidate


def prepare_layout(scenes, starts, total, feedback=None):
    jobs = shot_jobs(scenes,starts,total)
    report = inspect_layout(jobs)
    for i,row in enumerate(report):
        if not row["incidencias"]:
            continue
        # Mismo mecanismo y tiempos. Se prueba primero el encuadre sin girar el eje.
        candidates = [dict(jobs[i],scene=alternate_view(scenes[i],angle)) for angle in (0,12,-12,24,-24)]
        checks = inspect_layout(candidates)
        for candidate,check in zip(candidates,checks):
            if not check["incidencias"]:
                scenes[i] = candidate["scene"]
                report[i] = check
                break
    failures = [row for row in report if row["incidencias"]]
    if failures:
        error = LayoutCorrectionRequired(failures)
        if feedback:
            save_json(feedback, error.review)
        raise error
    return report


def inspect_master(folder, scenes, beats):
    master = folder/MASTER
    stream = json.loads(subprocess.check_output([
        "ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=nb_frames,r_frame_rate",
        "-of","json",str(master)],text=True))["streams"][0]
    if stream["r_frame_rate"] != "24/1":
        raise ValueError("El control de la serie requiere el montaje de 24 fps.")
    total = int(stream["nb_frames"])
    starts = [round(24*b["start_sec"]) for b in beats]
    report = inspect_layout(shot_jobs(scenes,starts,total))
    # Los subtítulos no cuentan como movimiento de la maqueta. Se mantiene el reloj de fotogramas del máster.
    data = subprocess.check_output(["ffmpeg","-nostdin","-v","error","-threads","1","-i",str(master),
        "-an","-vf",r"select=not(mod(n\,4)),crop=iw:trunc(ih*.64/2)*2:0:0,scale=96:112:flags=area",
        "-fps_mode","vfr","-pix_fmt","rgb24","-f","rawvideo","-"])
    samples = np.frombuffer(data,np.uint8).reshape(-1,112,96,3)
    if len(samples) != (total+3)//4:
        raise ValueError("El número de muestras del máster no corresponde a su duración.")
    for row,start,end in zip(report,starts,[*starts[1:],total]):
        pixels=samples[(start+3)//4:(end+3)//4]
        row["muestras_del_master"] = len(pixels)
        if len(pixels):
            rgb = pixels.astype(np.int16)
            chroma = rgb.max(axis=-1)-rgb.min(axis=-1)
            bright = rgb @ np.array([.2126,.7152,.0722]) >= 170
            row["fraccion_clara_poco_saturada"] = round(float(((chroma<=32) & bright).mean()),4)
        if len(pixels)<3:
            continue
        delta=np.abs(np.diff(pixels.astype(np.int16),axis=0)).max(axis=-1)
        moving=float((delta>8).mean(axis=(1,2)).max())
        row["fraccion_en_movimiento_maxima"] = round(moving,5)
        if moving<.0007:
            row["incidencias"].append("No se aprecia movimiento de la maqueta en el vídeo decodificado.")
    return {"sha256_master":digest(master),"fotogramas":total,"planos":report,
            "estado":"ajustar" if any(r["incidencias"] for r in report) else "conservar"}
