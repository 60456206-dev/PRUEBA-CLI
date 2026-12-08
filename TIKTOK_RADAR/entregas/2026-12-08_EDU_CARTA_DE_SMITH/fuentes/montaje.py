"""Monta el render y la voz, guarda fuentes y compara los planos con el archivo de Radar.
Uso: PYTHONPATH=... python3 fuentes/montaje.py carta-final.mp4 RUTA_DE_ENTREGA
"""
from pathlib import Path
from PIL import Image
from io import BytesIO
import json
import math
import re
import shutil
import subprocess as sp
import sys
import tempfile
from carta import ACTIONS, BASE, FPS, SECONDS, Plate, paint, timeline, gamma
from ensamblador_final import generate_kinetic_ass
from revision_miga import contact_sheet
from video_qc_inspector import VideoQCInspector
from visual_originality import (MASTER, PLAN, digest, save_json, read_json, record,
                               load_history, check_strategies, check_pictures)

SHAPES=[
    [("real-axis-compression",[0,.5,1,3,10])],
    [("mobius-renormalization",[-.78,0]),("positive-limit",[1,0])],
    [("impedance-cursor",[.38,.56]),("orthogonal-projections",[0,0])],
    [("reflection-vector-collapse",[.55,.32]),("magnitude-fronts",[.28,.56,.82])],
    [("diameter-endpoint-comparison",[-1,1])],
    [("constant-resistance-cycle",[.5])],
    [("conjugate-reactance-arcs",[1,-1])],
    [("reference-axis-division",[50,50])],
    [("resistance-reactance-intersection",[1,1])],
    [("radial-amplitude-ruler",[.2,.4])],
    [("series-reactance-cancellation",[1,1,0])],
]
def ff(*params, capture=False):
    return sp.run(["ffmpeg","-nostdin","-y",*map(str,params)],stdout=sp.PIPE if capture else sp.DEVNULL,
                  stderr=sp.PIPE,check=True)
def stamp(v):
    n=round(v*1000)
    return f"{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}"
def main():
    silent,target=map(lambda s:Path(s).resolve(),sys.argv[1:3])
    root=target.parent.parent
    stage=BASE/"paquete";stage.mkdir(exist_ok=True)
    beats=timeline();words=read_json(BASE/"WORD_BOUNDARIES.json")
    assert abs(gamma(1,1)-(.2+.4j))<1e-12 and abs(gamma(1))<1e-12
    for f in ("LOCUCION_NOTICIERO_62S.mp3","WORD_BOUNDARIES.json","SENTENCE_BOUNDARIES.json","INVESTIGACION.md","SCHOLAR.json"):
        shutil.copy2(BASE/f,stage/f)
    shutil.copytree(BASE/"fuentes",stage/"fuentes",dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
    title="Carta de Smith: el infinito en un círculo finito"
    script=" ".join(b["text"] for b in beats)
    assert "Es como atrapar el infinito en un círculo finito." in script
    scenes=[dict(strategy=a,nodes=[dict(shape=name,pos=values) for name,values in shapes])
            for a,shapes in zip(ACTIONS,SHAPES)]
    cuts=[{k:v for k,v in b.items() if k!="words"} for b in beats]
    for b in cuts:b["duration_sec"]=round(b["end_sec"]-b["start_sec"],4)
    shots=[dict(id=b["shot_id"],type="Gráfico vectorial animado",render_mode="grafico_matematico",
                action=a,dur=b["duration_sec"]) for b,a in zip(cuts,ACTIONS)]
    tags="#CartaDeSmith #Radiofrecuencia #Ingeniería #Electrónica #Telecomunicaciones"
    caption="¿Dónde cabe una resistencia infinita? Sigue el punto en la carta de Smith. En una línea de 50 Ω, la carga de 50 + j50 Ω devuelve cerca del 45 % de la amplitud de tensión.\n\n"+tags
    meta=dict(title=title,genre="E3_INGENIERIA_MENTE",topic_id="ingenieria_carta_de_smith",serie="ingenieria",
        source="Michael Steer · Keysight Technologies",url="https://helpfiles.keysight.com/csg/e5080a/s1_settings/data_format.htm",
        script=script,beats=cuts,shots=shots,render_engine="cairo_smith_vectorial",
        visual_style="diagrama_matematico_sobre_negro",visual_treatment="Una carta analítica sobre negro puro. La transformación de Möbius, las curvas de impedancia y el radio graduado explican la reflexión.",
        shots_count=len(shots),duration_seconds=SECONDS,voice="Puck",tiktok_caption=caption,hashtags_str=tags,
        subtitulos="Archivo español SRT opcional. El MP4 muestra únicamente la carta y sus anotaciones.")
    save_json(stage/"metadata.json",meta);save_json(stage/PLAN,scenes)
    (stage/"HASHTAGS_TIKTOK.txt").write_text(caption+"\n")
    (stage/"PAQUETE_NOTICIERO_LISTO.md").write_text("# "+title+"\n\n"+script+"\n\n"+
        "\n".join(f"- {b['shot_id']} · {b['start_sec']:.2f}–{b['end_sec']:.2f} s · {a}" for b,a in zip(cuts,ACTIONS))+"\n")
    plate=Plate()
    with BytesIO() as buf:
        paint(plate,beats,beats[1]["end_sec"]-.09).write_to_png(buf)
        buf.seek(0);Image.open(buf).convert("RGB").save(stage/"PORTADA_TIKTOK_916.jpg",quality=96,subsampling=0)
    generate_kinetic_ass(script,SECONDS,stage/"SUBTITULOS_KINETIC.ass",meta["source"],
                         voice_audio=stage/"LOCUCION_NOTICIERO_62S.mp3",word_boundaries_file=stage/"WORD_BOUNDARIES.json")
    lines=[]
    for b in beats:
        for i in range(0,len(b["words"]),6):
            group=b["words"][i:i+6]
            lines.extend([str(len(lines)//4+1),stamp(group[0]["start"])+" --> "+stamp(group[-1]["end"]),
                          " ".join(w["text"] for w in group),""])
    (stage/"SUBTITULOS_ES.srt").write_text("\n".join(lines)+"\n")
    audio=stage/"LOCUCION_NOTICIERO_62S.mp3"
    layout="aformat=channel_layouts=stereo,"
    loud="loudnorm=I=-14.1:LRA=7:TP=-1.5"
    raw=ff("-hide_banner","-i",audio,"-af",layout+loud+":print_format=json","-f","null","-").stderr.decode()
    levels=json.loads(re.search(r'\{\s*"input_i".*?\}',raw,re.S)[0])
    adj=loud+(":measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:"
              "measured_thresh={input_thresh}:offset={target_offset}:linear=true").format(**levels)
    ff("-v","error","-i",silent,"-i",audio,"-map","0:v:0","-map","1:a:0",
       "-af",layout+adj,"-ar","48000","-ac","2","-c:v","copy","-c:a","aac","-b:a","192k",
       "-t",str(SECONDS),
       "-movflags","+faststart",stage/MASTER)
    ff("-v","error","-xerror","-i",stage/MASTER,"-map","0:v:0","-map","0:a:0","-f","null","-")
    history=load_history(root);check_strategies(scenes,history)
    entry=record(stage/MASTER,meta,words,scenes);entry["episode"]=target.name
    check_pictures(entry,history)
    save_json(BASE/"huella.json",entry)
    contact_sheet(stage,cuts)
    qc=VideoQCInspector(stage/MASTER,output_dir=stage).run_full_qc()
    qc.update(video_path=str(target/MASTER),output_dir=str(target))
    qc["artifacts"]={k:str(target/Path(v).name) for k,v in qc["artifacts"].items() if v}
    qc["visual_originality"]=dict(previous_masters=len(history),shots=len(shots),sample_fps=3,sha256=entry["sha256"])
    save_json(stage/"QC_AUDIT_REPORT.json",qc)
    save_json(stage/"metadata.json",dict(meta,qc_verdict=qc["verdict"],qc_score=qc["score"],
             integrated_lufs=qc["audio_qc"]["integrated_lufs"],final_duration=qc["stream_info"]["duration"]))
    print("QC",qc["verdict"],qc["score"],qc["errors"],qc["warnings"],"Historial:",len(history),flush=True)
    assert qc["verdict"] in ("PASS","WARN") and not qc["errors"] and qc["visual_qc"]["clean_playback"]
if __name__=="__main__":main()
