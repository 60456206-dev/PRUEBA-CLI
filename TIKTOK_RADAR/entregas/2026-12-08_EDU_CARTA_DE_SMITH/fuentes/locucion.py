"""Ejecutar desde la carpeta del episodio con los tools de TikTok Radar en PYTHONPATH."""
from pathlib import Path
import json
import math
import os
import shutil
import subprocess as sp
import tempfile
from audio_generator import generate_speech, probe_duration
from whatsapp_monitor import write_production_status

d = Path.cwd()
write_production_status(dict(state="running", phase="Locución de la carta de Smith", title="La carta de Smith", last_error=""))
text = " ".join((d/"fuentes/guion.txt").read_text().split())
with tempfile.TemporaryDirectory(dir=d) as tmp:
    w = Path(tmp)
    audio = w/"LOCUCION_NOTICIERO_62S.mp3"
    dur = generate_speech(text, audio, voice_gemini="Puck", tighten=False,
        style="Español latinoamericano, cálido, claro y técnico, unas 175 palabras por minuto. Pronuncia Smith como esmit. Pausa breve tras círculo finito. Lee todo el texto tal como está escrito, sin añadir palabras.")
    assert dur > 35
    words = json.loads((w/"WORD_BOUNDARIES.json").read_text())
    assert [e["text"] for e in words] == text.split()
    target = 64
    factor = dur / (target - .45)
    assert .82 <= factor <= 1.28, f"Revisar velocidad de voz: {dur}"
    done = w/"ajustada.mp3"
    sp.run(["ffmpeg","-nostdin","-loglevel","error","-y","-i",str(audio),"-af",
        f"atempo={factor:.8f},apad", "-t",str(target),"-ar","48000","-b:a","256k",str(done)],check=True)
    assert abs(probe_duration(done)-target)<.1
    for filename in ["SENTENCE_BOUNDARIES.json","WORD_BOUNDARIES.json"]:
        rows = json.loads((w/filename).read_text())
        for row in rows:
            for key in ("start","end"):
                row[key] = round(row[key]/factor,4)
        (d/filename).write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    os.replace(done,d/audio.name)
    print("VOZ_LISTA",len(words), "palabras",target,"segundos",flush=True)
