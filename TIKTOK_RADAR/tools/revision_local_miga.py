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
    rows = json.loads(result.stdout)
    if (not isinstance(rows,list) or len(rows) != len(jobs)
            or any(not isinstance(row,dict) or row.get("id") != job.get("id")
                   or row.get("fotogramas") != job["frames"]
                   or not isinstance(row.get("incidencias"),list)
                   for row,job in zip(rows,jobs))):
        raise ValueError("El control de encuadre no devolvió un dictamen por plano y duración.")
    return rows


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


def alternate_view(scene, angle, pitch=0.0, scenery_push=0.0):
    candidate = copy.deepcopy(scene)
    for node in candidate["nodes"]:
        protect_parts(node)
    camera = candidate["camera"]
    target = camera["at"]
    rad = math.radians(angle)
    pitch_rad = math.radians(pitch)
    for pose in (camera, *camera.get("keys", [])):
        target = pose.get("at",target)
        if "pos" in pose:
            x,y,z = (a-b for a,b in zip(pose["pos"],target))
            rx = x*math.cos(rad)+z*math.sin(rad)
            rz = -x*math.sin(rad)+z*math.cos(rad)
            if pitch_rad:
                horiz = math.hypot(rx, rz)
                if horiz > 0.05:
                    dist = math.sqrt(rx*rx + y*y + rz*rz)
                    cur_el = math.atan2(y, horiz)
                    new_el = min(math.radians(62.0), max(math.radians(-35.0), cur_el + pitch_rad))
                    new_h = dist * math.cos(new_el)
                    scale_h = new_h / horiz
                    rx *= scale_h
                    rz *= scale_h
                    y = dist * math.sin(new_el)
            pose["pos"] = [target[0]+rx, target[1]+y, target[2]+rz]
    if scenery_push:
        dx = camera["pos"][0] - camera["at"][0]
        dz = camera["pos"][2] - camera["at"][2]
        horiz = math.hypot(dx, dz)
        if horiz > 0.01:
            ux, uz = dx / horiz, dz / horiz
            for node in candidate["nodes"]:
                if node.get("scenery") and isinstance(node.get("pos"), list) and len(node["pos"]) == 3:
                    scale_w = node.get("size", [1, 1, 1])[0] if isinstance(node.get("size"), list) else 1.0
                    node["pos"] = [
                        node["pos"][0] - ux * scenery_push * scale_w,
                        node["pos"][1],
                        node["pos"][2] - uz * scenery_push * scale_w,
                    ]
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
        resolved = False
        for candidate,check in zip(candidates,checks):
            if not check["incidencias"]:
                scenes[i] = candidate["scene"]
                report[i] = check
                resolved = True
                break
        if not resolved:
            extended_specs = (
                (0, 0.0, 0.45),
                (16, 10.0, 0.45),
                (-16, 10.0, 0.45),
                (34, 12.0, 0.50),
                (-34, 12.0, 0.50),
                (0, 16.0, 0.50),
                (48, 10.0, 0.50),
                (-48, 10.0, 0.50),
            )
            ext_candidates = [
                dict(jobs[i], scene=alternate_view(scenes[i], ang, pitch=el, scenery_push=push))
                for ang, el, push in extended_specs
            ]
            ext_checks = inspect_layout(ext_candidates)
            for candidate, check in zip(ext_candidates, ext_checks):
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
