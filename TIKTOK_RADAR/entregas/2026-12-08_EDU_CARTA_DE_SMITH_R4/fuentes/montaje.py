"""Montar la revisión de escenario con la pista de audio y los subtítulos de R3."""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PARENT = "2026-12-08_EDU_CARTA_DE_SMITH_R3"
EDITION = "2026-12-08_EDU_CARTA_DE_SMITH_R4"


def audio_hash(master):
    return subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-i", str(master),
        "-map", "0:a:0", "-c", "copy", "-f", "streamhash", "-hash", "sha256", "-"])


def animated_objects(scene):
    def moves(node):
        return bool(node.get("keys")) or any(moves(child) for child in node.get("children", []))

    return [node for node in scene["nodes"] if moves(node)]


def main():
    source = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=source.parents[1])
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    sys.path.insert(0, str(root/"tools"))
    from ejecutar_todo import acquire_production_lock
    from continuidad import compare_frames, describe_actions
    from miga import render
    from original_episode import certify, describe_episode
    from visual_originality import MASTER, PLAN, archive, check_strategies, digest, load_history, read_json

    parent = root/"entregas"/PARENT
    destination = root/"entregas"/EDITION
    with acquire_production_lock(wait=True):
        if (destination/MASTER).exists():
            raise FileExistsError("Esta revisión ya tiene máster.")
        if digest(parent/MASTER) != "757c918a75b176c57910ae0c376e003d4b9fb40be0d1a5de93c4de0abb7e85eb":
            raise ValueError("El audio debe proceder del máster R3 revisado.")
        history = load_history(root)
        scenes = read_json(source/PLAN)
        parent_scenes = read_json(parent/PLAN)
        if [animated_objects(s) for s in scenes] != [animated_objects(s) for s in parent_scenes]:
            raise ValueError("Esta revisión de escenario debe conservar las animaciones de R3.")
        check_strategies(scenes, history)
        meta = read_json(source/"metadata.json")
        beats, words = meta["beats"], read_json(source/"WORD_BOUNDARIES.json")
        def cuts(edition):
            return [(b["text"], b["start_sec"], b["end_sec"]) for b in edition["beats"]]
        if cuts(meta) != cuts(read_json(parent/"metadata.json")):
            raise ValueError("Las frases y los cortes de esta revisión deben coincidir con R3.")
        for name in ("LOCUCION_NOTICIERO_62S.mp3", "SUBTITULOS_KINETIC.ass",
                     "WORD_BOUNDARIES.json", "SENTENCE_BOUNDARIES.json"):
            if digest(source/name) != digest(parent/name):
                raise ValueError(f"{name} difiere de la versión R3.")
        starts = [round(24*b["start_sec"]) for b in beats]
        # El bot sólo debe encontrar el MP4 cuando ya tenga sus informes.
        with tempfile.TemporaryDirectory(dir=destination.parent,prefix=".emisora-") as tmp:
            work = Path(tmp)
            for name in ("LOCUCION_NOTICIERO_62S.mp3","WORD_BOUNDARIES.json","SENTENCE_BOUNDARIES.json",
                         "SUBTITULOS_KINETIC.ass","INVESTIGACION.md"):
                shutil.copy2(source/name,work/name)
            shutil.copytree(source/"fuentes",work/"fuentes",ignore=shutil.ignore_patterns("__pycache__"))
            with tempfile.TemporaryDirectory(dir=work) as mixing:
                mix = Path(mixing)
                captions = mix/"subtitles.ass"
                shutil.copy2(work/"SUBTITULOS_KINETIC.ass",captions)
                audio = mix/"voz-y-musica.m4a"
                subprocess.run(["ffmpeg","-nostdin","-v","error","-i",str(parent/MASTER),"-map","0:a:0",
                                "-c:a","copy",str(audio)],check=True)
                render(scenes,starts,meta["duration_seconds"],audio,captions,work/MASTER,
                       work/"PORTADA_AI_BASE.jpg",cache=args.cache.resolve())
            if audio_hash(work/MASTER) != audio_hash(parent/MASTER):
                raise ValueError("El audio del montaje difiere de R3.")
            caption = {key:meta[key] for key in ("hashtags","hashtags_str","tiktok_caption")}
            describe_actions(scenes)
            check_strategies(scenes, history)
            describe_episode(work,meta,scenes,beats)
            meta.update(caption)
            (work/"HASHTAGS_TIKTOK.txt").write_text(meta["tiktok_caption"]+"\n",encoding="utf-8")
            comparison = compare_frames(parent/MASTER, work/MASTER, work)
            entry = certify(work,destination,meta,words,scenes,history,comparison_stills=comparison)
            if destination.exists():
                # Fuentes preparadas de antemano en el repositorio local.
                for path in sorted(work.iterdir(),key=lambda p:p.name==MASTER):
                    if path.is_dir():
                        shutil.copytree(path,destination/path.name,dirs_exist_ok=True)
                    else:
                        path.replace(destination/path.name)
            else:
                work.rename(destination)
            archive(root, entry)
            print("Máster certificado",entry["sha256"],flush=True)


if __name__ == "__main__":
    main()
