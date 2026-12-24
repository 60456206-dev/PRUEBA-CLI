"""Blender para actuación, Remotion para la explicación y el montaje de Karlo."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from visual_originality import digest

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "motion_engine"
STAGE = ROOT / "tools/blender_stage.py"
FACE = ROOT / "referencias_tiktok/karlo_blender/Karlo_entre_nubes.blend"
FPS = 24


def plan_shots(scenes, counts):
    """Aproximar el 60 % por duración sin fragmentar gestos ni recortar el experimento."""
    if not scenes or len(counts) != len(scenes) or any(type(n) is not int or n <= 0 for n in counts):
        raise ValueError("Se necesita una duración positiva por plano.")
    # Conservar la misma cabeza en todas las intervenciones de Karlo.
    choices = {0: (0, ())}
    for i, (scene, n) in enumerate(zip(scenes, counts)):
        host = any(node.get("character") == "Karlo" for node in scene["nodes"])
        role = scene.get("render_role")
        if role not in (None,"actuacion","explicacion"):
            raise ValueError("Papel de plano desconocido.")
        action = not i or host or role == "actuacion"
        explanation = role == "explicacion" or bool(scene.get("graphic"))
        stage = scene.get("experiment", {}).get("stage")
        prefer = stage in ("experimento", "resultado") or scene.get("reactionAt") is not None
        updated = {}
        for total, (penalty, roles) in choices.items():
            for use in (True, False):
                if (action and not use) or (not action and explanation and use):
                    continue
                size = total + n*use
                candidate = (penalty + n*(prefer != use), roles+(use,))
                if size not in updated or candidate < updated[size]:
                    updated[size] = candidate
        choices = updated
    target = sum(counts)*.60
    best = min(choices, key=lambda k: (abs(k-target)+.11*choices[k][0], choices[k]))
    roles = choices[best][1]
    return [dict(shot_id=f"SH{i+1:02d}", frames=n, base="blender" if use else "egl",
                 graphics=not use or bool(scene.get("graphic")) or scene.get("render_role")=="explicacion"
                 or (all(roles) and i==len(roles)-1))
            for i,(scene,n,use) in enumerate(zip(scenes,counts,roles))]


def blender_binary():
    binary = shutil.which(os.environ.get("TIKTOK_BLENDER") or "blender")
    if not binary and not os.environ.get("TIKTOK_BLENDER"):
        binary = shutil.which(str(Path.home()/".local/bin/blender"))
    if not binary:
        raise RuntimeError("Falta Blender 4.5 LTS. Configura TIKTOK_BLENDER con la ruta del ejecutable.")
    return binary


def source_keys():
    binary = blender_binary()
    version = subprocess.check_output([binary, "--version"], text=True, timeout=30).splitlines()
    if not version[0].startswith("Blender 4.5."):
        raise RuntimeError("El escenario de Karlo requiere Blender 4.5 LTS.")
    common = [Path(__file__), ENGINE/"MigaCamera.mjs", ENGINE/"package-lock.json"]
    return {key: [digest(path) for path in common+paths] + (version if key=="blender" else [])
            for key,paths in {"blender":[FACE, STAGE, ENGINE/"blender_scene.mjs"],
                              "egl":[ROOT/"tools/original_scene_renderer.py",ENGINE/"inspect_miga.mjs"]}.items()}


def render_blender(scene, frames, folder):
    with (folder/"scene.json").open("wb") as output:
        subprocess.run(["node",str(ENGINE/"blender_scene.mjs")], stdout=output, check=True,
                       input=json.dumps(dict(scene=scene,frames=frames),allow_nan=False).encode(),timeout=90)
    command = [blender_binary(), "-b", "--factory-startup", "--disable-autoexec",
               "--python-exit-code", "1", "-P", str(STAGE), "--", str(folder)]
    with (folder/"blender.log").open("w+") as log:
        result = subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,timeout=180+frames*90)
        if result.returncode or not (folder/"plano.blend").is_file():
            log.seek(0)
            raise RuntimeError(f"Error de Blender ({result.returncode}): {log.read()[-1800:]}")
    video, = folder.glob("plano_*.mp4")
    return video


def signature(values):
    return hashlib.sha256(json.dumps(values,sort_keys=True,allow_nan=False).encode()).hexdigest()


def render_plate(scene, job, cache, keys):
    """Guardar solo pares completos de vídeo y fuente. Reutilizar un plano idéntico."""
    from miga import sign_clip, signed_clip
    from original_scene_renderer import Studio, camera_tracks, render_silent_shot
    mode, frames = job["base"], job["frames"]
    identity = signature([keys[mode],frames,{k:v for k,v in scene.items() if k not in ("graphic","render_role")}])
    clip = cache / f"{job['shot_id']}-{identity}.mp4"
    source = clip.with_suffix(".blend")
    receipt = clip.with_suffix(".blend.sha256")
    if signed_clip(clip) and (mode!="blender" or (source.is_file() and receipt.is_file()
                                                and receipt.read_text()==digest(source))):
        return clip
    print(f"[KARLO] {job['shot_id']} · {mode} · {frames} fotogramas",flush=True)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        folder = Path(tmp)
        if mode == "blender":
            media = render_blender(scene,frames,folder)
        else:
            media = folder/"maqueta.mp4"
            cameras, = camera_tracks([scene],[frames])
            studio = Studio(1080,1920)
            try:
                render_silent_shot(studio,scene,cameras,media)
            finally:
                studio.close()
        sign_clip(media,frames,job["shot_id"])
        if mode == "blender":
            os.replace(folder/"plano.blend",source)
            receipt.write_text(digest(source))
        os.replace(media,clip)
        os.replace(media.with_suffix(".sha256"),clip.with_suffix(".sha256"))
    return clip


def graphic_for(scene, frames):
    demo = scene.get("experiment", {})
    cue = demo.get("result_frame",round(scene.get("reactionAt",.45)*(frames-1)))
    custom = scene.get("graphic") or {}
    if not isinstance(custom,dict) or set(custom)-{"title","labels","kind","at"}:
        raise ValueError("Gráfico de Karlo inválido.")
    kind = custom.get("kind","track")
    title = custom.get("title","")
    labels = custom.get("labels",[])
    if (kind not in ("track","choice","thermal","reading") or not isinstance(title,str)
            or len(title)>46 or not isinstance(labels,list) or len(labels)>2
            or any(not isinstance(v,str) or len(v)>22 for v in labels)):
        raise ValueError("Tipo o etiquetas fuera del formato vertical.")
    at = custom.get("at",cue)
    if type(at) is not int or not 0 <= at < frames:
        raise ValueError("El gráfico sale del intervalo de su plano.")
    return dict(kind=kind,title=title,labels=labels,at=at)


def render(scenes, starts, total, cache, output, destination, plan):
    from ensamblador_final import _scene_source_hash
    from miga import render_segment, signed_clip, verify_frames
    from whatsapp_monitor import update_live_progress
    cache.mkdir(exist_ok=True)
    keys = source_keys()
    cuts = []
    for i, (scene,job,start) in enumerate(zip(scenes,plan,starts,strict=True)):
        clip = render_plate(scene,job,cache,keys)
        if job["base"]=="blender":
            shutil.copyfile(clip.with_suffix(".blend"),destination/(job["shot_id"]+".blend"))
        frames = job["frames"]
        cut = dict(start=start,frames=frames,src="__LOCAL_MEDIA__:"+str(clip.resolve()))
        if job["graphics"]:
            cut.update(graphic=graphic_for(scene,frames),scene=scene)
        cuts.append(cut)
        update_live_progress({"progress_pct":45+round(32*(start+frames)/total),
                              "phase":f"Karlo · planos 3D ({i+1}/{len(plan)})",
                              "shots_rendered":i+1,"shots_total":len(plan),"frames_done":start+frames,
                              "frames_total":total})
    update_live_progress({"progress_pct":78,"phase":"Karlo · gráficos y montaje en React y Remotion"})
    props = dict(cuts=cuts, durationInFrames=total)
    comp = dict(compositionId="KarloHybrid", inputProps=props, crf=14)
    key = signature([_scene_source_hash(),comp, [digest(Path(c["src"].split(":",1)[1])) for c in cuts]])
    # Conservar los intervalos verificados si un navegador se interrumpe a mitad de episodio.
    playlist = []
    for start in range(0,total,240):
        end = min(total,start+240)
        clip = cache / f"montaje-{key}-{start}.mp4"
        if not signed_clip(clip):
            render_segment(dict(comp,frameRange=[start,end-1]),clip,end-start,"composición híbrida")
        playlist.extend([f"file {clip.name}", f"duration {(end-start)/FPS:.9f}"])
        update_live_progress({"progress_pct":78+round(9*end/total),"phase":"Composición en Remotion"})
    path = cache/"montaje.ffconcat"
    path.write_text("\n".join(playlist)+"\n")
    subprocess.run(["ffmpeg","-v","error","-nostdin","-y","-f","concat","-i",str(path),
                    "-map","0:v:0","-c","copy",str(output)],check=True)
    verify_frames(output,total,"composición híbrida")
