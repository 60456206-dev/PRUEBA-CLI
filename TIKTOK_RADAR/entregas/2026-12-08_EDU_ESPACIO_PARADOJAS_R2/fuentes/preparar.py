"""Prepara el corte desde la toma del turno, retirando la segunda presentación de Karlo."""
import argparse
import subprocess
from pathlib import Path
from salon import SETTING,TREATMENT,design
from media_timing import probe_duration
from visual_originality import read_json,save_json,PLAN


def prepare(source, destination):
    meta=read_json(source/"metadata.json")
    words=read_json(source/"WORD_BOUNDARIES.json")
    if [w["text"] for w in words[:2]]!=["Soy","Karlo."] or [w["text"] for w in words[14:16]]!=["Soy","Karlo."]:
        raise ValueError("La toma no coincide con las dos presentaciones revisadas.")
    # Cortes en el silencio a ambos lados del saludo y en múltiplos exactos de 1/24 s.
    left,right=117/24,143/24
    def trim(rows):
        result=[]
        for row in rows:
            if row["end"]<=left:
                result.append(row)
            elif row["start"]>=right:
                result.append(dict(row,start=round(row["start"]-right+left,6),end=round(row["end"]-right+left,6)))
            elif row["start"]<left or row["end"]>right:
                raise ValueError("El corte pisa una marca de locución.")
        return result
    voice=destination/meta["audio_file"]
    if source.resolve()==destination.resolve():
        raise ValueError("La toma original debe conservarse en otra carpeta.")
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(source/voice.name),"-filter_complex",
                    f"[0:a]asplit[a][b];[a]atrim=end={left:.9f},asetpts=PTS-STARTPTS[x];"
                    f"[b]atrim=start={right:.9f},asetpts=PTS-STARTPTS[y];[x][y]concat=n=2:v=0:a=1[voz]",
                    "-map","[voz]","-c:a","libmp3lame","-q:a","1",str(voice)],check=True)
    clean=trim(words)
    save_json(destination/"WORD_BOUNDARIES.json",clean)
    save_json(destination/"SENTENCE_BOUNDARIES.json",trim(read_json(source/"SENTENCE_BOUNDARIES.json")))
    starts=[0,14,31]+[b["word_start_idx"]-2 for b in meta["beats"][3:]]
    scenes=design()
    beats=[]
    for i,(a,b) in enumerate(zip(starts,[*starts[1:],len(clean)])):
        beats.append(dict(shot_id=f"SH{i+1:02}",text=" ".join(x["text"] for x in clean[a:b]),word_start_idx=a,word_end_idx=b-1))
    assert len(beats)==len(scenes)
    meta.update(script=" ".join(b["text"] for b in beats),beats=beats,beats_count=len(beats),
                word_count=len(clean),setting=SETTING,visual_treatment=TREATMENT,
                duration_seconds=probe_duration(voice),miniature_renderer="egl",render_engine="egl_serie_karlo",
                shots=[dict(id=b["shot_id"],action=s["strategy"],location=s["location"],render_mode="original_3d") for b,s in zip(beats,scenes)])
    meta.pop("story_metrics",None)
    save_json(destination/"metadata.json",meta)
    save_json(destination/PLAN,scenes)
    dossier=(source/"INVESTIGACION.md").read_text()
    (destination/"INVESTIGACION.md").write_text(dossier+
        "\n\nEl recuento supone días equiprobables, nacimientos independientes y un año de 365 días. "
        "La procedencia del problema es incierta. El cajón ilustra la atribución oral a Davenport hacia 1927. "
        "[Cálculo y cautela histórica de Berkeley](https://data140.org/textbook/content/chapter-01/birthday-problem/) · "
        "[Revisión histórica en Mathematics](https://www.mdpi.com/2227-7390/12/24/3882)\n")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("toma_original",type=Path)
    prepare(parser.parse_args().toma_original,Path(__file__).resolve().parents[1])
