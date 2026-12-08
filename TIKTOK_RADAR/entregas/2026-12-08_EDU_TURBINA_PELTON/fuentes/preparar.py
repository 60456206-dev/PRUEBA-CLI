"""Prepara la versión de nueve planos desde el expediente académico de la producción."""
import argparse
import asyncio
import json
import shutil
import sys
from pathlib import Path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origen",type=Path)
    parser.add_argument("destino",type=Path)
    args=parser.parse_args()
    parent=args.origen.resolve()
    dest=args.destino.resolve()
    root=parent.parents[1]
    sys.path.insert(0,str(root/"tools"))
    from pipeline_autonomo import synthesize_voiceover
    from visual_originality import MASTER, PLAN, read_json, save_json
    from maqueta_pelton import SETTING, TREATMENT, SCENES, apparatus

    if dest.parent != parent.parent or dest==parent or (dest/MASTER).exists():
        raise ValueError("La nueva edición requiere su propia carpeta de entrega.")
    dest.mkdir(exist_ok=True)
    sources=dest/"fuentes"
    sources.mkdir(exist_ok=True)
    for name in ("maqueta_pelton.py","guion.txt","preparar.py"):
        source=Path(__file__).resolve().with_name(name)
        if source != (sources/name):
            shutil.copy2(source,sources/name)
    dossier=(parent/"INVESTIGACION.md").read_text()
    references={
        "https://www.energy.gov/cmei/water/types-hydropower-turbines":"El chorro libre incide en cucharas de un rodete y el agua descarga a presión atmosférica.",
        "https://www.asce.org/about-civil-engineering/history-and-heritage/historic-landmarks/pelton-impulse-water-wheel/":"La cuchara doble divide y desvía el chorro.",
        "https://www.eia.gov/energyexplained/electricity/how-electricity-is-generated.php":"El eje acciona el rotor y el campo magnético variable induce tensión en el estator."
    }
    meta=read_json(parent/"metadata.json")
    lines=(sources/"guion.txt").read_text().strip().splitlines()
    script=" ".join(lines)
    voice=dest/meta["audio_file"]
    if voice.exists():
        if not (dest/"metadata.json").is_file() or read_json(dest/"metadata.json").get("script")!=script:
            raise ValueError("La pista previa no corresponde a este guion.")
        from ensamblador_final import probe_duration
        length=probe_duration(voice)
    else:
        length=asyncio.run(synthesize_voiceover(script,voice,compact=False))
    words=read_json(dest/"WORD_BOUNDARIES.json")
    if [w["text"] for w in words]!=script.split():
        raise ValueError("La locución y sus marcas deben seguir exactamente el guion.")
    if length<=60:
        raise ValueError("La locución no cubre un minuto.")
    beats=[]
    n=0
    for i,line in enumerate(lines,1):
        end=n+len(line.split())
        beats.append(dict(shot_id=f"SH{i:02}",text=line,word_start_idx=n,word_end_idx=end-1))
        n=end
    apparatus()
    if len(SCENES)!=len(beats):
        raise ValueError("Falta la miniatura de un corte.")
    (dest/"INVESTIGACION.md").write_text(dossier+"\n## Fuentes de contraste para el montaje\n\n"+
        "\n".join(f"- {fact} [Fuente]({link})" for link,fact in references.items())+"\n")
    sources_before=meta.get("reviewed_sources",[])
    meta.update(title="Turbina Pelton: del agua a la luz",script=script,word_count=n,
                setting=SETTING,visual_treatment=TREATMENT,beats=beats,beats_count=len(beats),
                shots=[dict(id=b["shot_id"],action=s["strategy"],render_mode="original_3d") for b,s in zip(beats,SCENES)],
                shots_count=len(beats),duration_seconds=length,is_monetizable=True,
                reviewed_sources=[*sources_before,*references.keys()])
    # Los recuentos y la auditoría de la primera locución son históricos de aquella versión.
    meta.pop("story_metrics",None)
    for key in ("qc_verdict","qc_score","final_duration","observaciones_visuales"):
        meta.pop(key,None)
    save_json(dest/PLAN,SCENES)
    save_json(dest/"metadata.json",meta)
    print(f"Guion locutado: {n} palabras, {len(beats)} planos y {length:.2f} segundos.",flush=True)


if __name__=="__main__":
    main()
