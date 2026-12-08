"""Build and review each production in an isolated directory; retain compact shot history."""

import asyncio
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from respaldo_masters import preserve_master
from revision_local_miga import LayoutCorrectionRequired
from visual_originality import (
    MASTER,
    PLAN,
    archive,
    check_pictures,
    check_strategies,
    describe,
    design_scenes,
    digest,
    load_history,
    read_json,
    record,
    save_json,
    strategy_conflicts,
    validate_scene,
)


class VisualCorrectionRequired(ValueError):
    pass


def revision_destination(delivery, history=()):
    if not (delivery / MASTER).is_file():
        return delivery
    base = re.sub(r"_R[0-9]+$", "", delivery.name)
    pattern = re.compile(re.escape(base) + r"_R([0-9]+)")
    names = {path.name for path in delivery.parent.iterdir()}
    names.update(entry["episode"] for entry in history)
    latest = 1
    for name in names:
        match = pattern.fullmatch(name)
        if match:
            latest = max(latest, int(match[1]))
    return delivery.parent / f"{base}_R{latest + 1}"


def history_for_revision(delivery, meta, history):
    """Una corrección del mismo guion conserva el escenario de su máster de origen."""
    base = meta.get("revision_de")
    if not base:
        return history
    if not isinstance(base,str) or Path(base).name != base or base.startswith(".") or base == delivery.name:
        raise ValueError("La revisión debe señalar otra entrega del archivo.")
    source = delivery.parent / base
    sha = meta.get("sha256_revision_de")
    script = meta.get("script")
    if (not isinstance(script, str) or not script.strip() or not sha or not (source / MASTER).is_file()
            or digest(source / MASTER) != sha or read_json(source / "metadata.json").get("script") != script):
        raise ValueError("El máster y el guion no corresponden al origen de la revisión.")
    return [entry for entry in history if entry.get("sha256") != sha]


def restore_visual_retry(delivery, destination, work, voice_name, source_sha, script):
    """Recupera como unidad las observaciones, la toma rechazada y sus marcas."""
    identity = json.dumps([destination.name, source_sha, script, voice_name], ensure_ascii=False)
    key = hashlib.sha256(identity.encode()).hexdigest()
    packet = delivery / ".render_miga" / f"reintento-{key}.zip"
    if packet.is_file():
        with zipfile.ZipFile(packet) as saved:
            for name in (voice_name, "WORD_BOUNDARIES.json", "SENTENCE_BOUNDARIES.json"):
                if name != "SENTENCE_BOUNDARIES.json" or name in saved.namelist():
                    (work / name).write_bytes(saved.read(name))
            return packet, json.loads(saved.read("REVISION_VISUAL.json"))

    # Antes del paquete atómico, la ficha se guardaba junto al destino y la toma bajo el origen.
    preview = delivery / ".revision_pendiente"
    feedback = destination.with_name(destination.name + "_AJUSTES.json")
    if feedback.is_file() and (preview / MASTER).is_file() and (preview / "metadata.json").is_file():
        review = read_json(feedback)
        if (review.get("sha256_master") == digest(preview / MASTER)
                and read_json(preview / "metadata.json").get("script") == script):
            for name in (voice_name, "WORD_BOUNDARIES.json", "SENTENCE_BOUNDARIES.json"):
                source = preview / name
                if name != "SENTENCE_BOUNDARIES.json" or source.is_file():
                    shutil.copy2(source, work / name)
            return packet, review
    return packet, None


def request_visual_correction(work, destination, meta, packet, review):
    staged = work / "_AJUSTES.tmp"
    save_json(staged, review)
    if packet is not None:
        packet.parent.mkdir(exist_ok=True)
        archive_path = work / "reintento.zip"
        with zipfile.ZipFile(archive_path, "w") as saved:
            voice_name = meta.get("audio_file", "LOCUCION_NOTICIERO_62S.mp3")
            for name in (voice_name, "WORD_BOUNDARIES.json", "SENTENCE_BOUNDARIES.json"):
                if name != "SENTENCE_BOUNDARIES.json" or (work / name).is_file():
                    saved.write(work / name, name)
            saved.write(staged, "REVISION_VISUAL.json")
        os.replace(archive_path, packet)
    os.replace(staged, destination.with_name(destination.name + "_AJUSTES.json"))
    raise VisualCorrectionRequired("La revisión visual pide ajustes.")


@contextmanager
def assembly_workspace(delivery, registry):
    with (registry / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        abandoned = [p for p in delivery.glob(".montaje-????????") if p.is_dir() and not p.is_symlink()]
        with tempfile.TemporaryDirectory(prefix=".montaje-", dir=delivery) as temp:
            yield Path(temp)
        # Solo retirar los restos de un montaje interrumpido después de certificar su sustituto.
        for folder in abandoned:
            shutil.rmtree(folder)


def make_cover(directory, meta):
    from generador_portada import FONT_BOLD, generate_tiktok_hashtags

    base = Image.open(directory / "PORTADA_AI_BASE.jpg").convert("RGB")
    draw = ImageDraw.Draw(base, "RGBA")
    font = ImageFont.truetype(FONT_BOLD, 74)
    lines = []
    current = ""
    for word in meta["title"].upper().split():
        combined = (current + " " + word).strip()
        if current and draw.textlength(combined, font=font) > 880:
            lines.append(current)
            current = word
        else:
            current = combined
    lines.append(current)
    start = 165
    for i, line in enumerate(lines):
        x, y = 72, start + i * 89
        draw.rounded_rectangle(
            (x - 15, y - 6, x + draw.textlength(line, font=font) + 16, y + 79),
            radius=10,
            fill=(21, 34, 52, 236),
        )
        draw.text(
            (x, y),
            line,
            font=font,
            fill="#ffcf79" if i == 0 else "#fff6e5",
            stroke_width=0,
        )
    meta["cover_file"] = "PORTADA_TIKTOK_916.jpg"
    base.save(directory / meta["cover_file"], quality=94)
    tags = generate_tiktok_hashtags(
        meta["genre"], meta["title"], meta.get("source", "")
    )
    meta.update({k: tags[k] for k in ("hashtags", "hashtags_str", "tiktok_caption")})
    (directory / "HASHTAGS_TIKTOK.txt").write_text(
        tags["tiktok_caption"], encoding="utf-8"
    )


def timed_beats(meta, words, duration):
    from ensamblador_final import align_beats_to_audio

    if not meta.get("beats"):
        from editorial_director import build_narrative_beat_sheet

        meta["beats"] = build_narrative_beat_sheet(
            meta["script"], meta.get("shots", []), news=meta, genre_label=meta["genre"]
        )
    return align_beats_to_audio(meta["beats"], words, [], duration, meta["script"])


def describe_episode(directory, meta, scenes, beats):
    meta["beats"] = []
    meta["shots"] = []
    for i, (beat, scene) in enumerate(zip(beats, scenes), 1):
        sid = f"SH{i:02d}"
        meta["beats"].append(
            {
                **beat,
                "shot_id": sid,
                "variant": "primary",
                "transition_in": "cut",
                "start_trim": 0,
            }
        )
        meta["shots"].append(
            {
                "id": sid,
                "type": "Animación 3D original",
                "render_mode": "original_3d",
                "action": scene["strategy"],
                "location": scene.get("location", ""),
                **({"reactionAt": scene["reactionAt"]} if scene.get("reactionAt") is not None else {}),
                "dur": beat["duration_sec"],
                "sec": f"{beat['start_sec']:.2f}–{beat['end_sec']:.2f} s",
            }
        )
    meta.update(
        render_engine=("egl_serie_karlo" if meta.get("miniature_renderer") == "egl" else "remotion_serie_miga")
        if meta.get("serie") else "original_3d_egl", shots_count=len(scenes), beats_count=len(beats)
    )
    card = [
        f"# {meta['title']}",
        meta["script"],
        meta.get("visual_treatment", ""),
        f"Fuente: {meta.get('url') or meta.get('source', '')}",
        "## Planos",
    ]
    if meta.get("setting"):
        card.insert(-1, f"Escenario · {meta['setting']}")
    card.extend(" · ".join(filter(None, [f"- {s['id']}", s["sec"], s["location"], s["action"]])) for s in meta["shots"])
    (directory / "PAQUETE_NOTICIERO_LISTO.md").write_text(
        "\n\n".join(card) + "\n", encoding="utf-8"
    )
    save_json(directory / PLAN, scenes)
    make_cover(directory, meta)
    save_json(directory / "metadata.json", meta)


def certify(directory, destination, meta, words, scenes, history, *, comparison_stills=(), retry_packet=None):
    from video_qc_inspector import VideoQCInspector

    master = directory / MASTER
    history = history_for_revision(destination, meta, history)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            str(master),
            "-map",
            "0:v",
            "-map",
            "0:a",
            "-f",
            "null",
            "-",
        ],
        check=True,
    )
    if meta.get("serie"):
        from revision_miga import verify
        origin_sheet = None
        if meta.get("revision_de") and not comparison_stills:
            origin = destination.parent / meta["revision_de"] / MASTER
            origin_sheet = VideoQCInspector(origin, output_dir=directory).generate_contact_sheet(directory / "PLANOS_DE_ORIGEN.jpg")
        if not verify(directory, meta, history, comparison_stills=comparison_stills, origin_sheet=origin_sheet):
            revision = read_json(directory / "REVISION_VISUAL.json")
            request_visual_correction(directory, destination, meta, retry_packet, revision)
    entry = record(master, meta, words, scenes)
    entry["episode"] = destination.name
    check_pictures(entry, history)
    qc = VideoQCInspector(master, output_dir=directory).run_full_qc()
    if qc["verdict"] == "FAIL":
        raise ValueError("La revisión técnica rechazó el máster: " + str(qc["errors"]))
    # El paquete se abre también en las otras copias, fuera del directorio de montaje.
    qc.update(video_path=MASTER, output_dir=".")
    qc["artifacts"] = {k: Path(v).name for k, v in qc["artifacts"].items() if v}
    qc["visual_originality"] = {
        "previous_masters": len(history),
        "shots": len(entry["shots"]),
        "sample_fps": 3,
        "sha256": entry["sha256"],
    }
    if meta.get("revision_de"):
        qc["visual_originality"]["master_de_origen"] = meta["sha256_revision_de"]
    save_json(directory / "QC_AUDIT_REPORT.json", qc)
    if meta.get("serie") and meta.get("presenter") == "Karlo":
        meta["revision_lugar_por_plano"] = True
    meta.update(
        qc_verdict=qc["verdict"],
        qc_score=qc["score"],
        final_duration=qc["stream_info"]["duration"],
        integrated_lufs=qc["audio_qc"]["integrated_lufs"],
    )
    save_json(directory / "metadata.json", meta)
    preserve_master(Path(__file__).resolve().parents[1] / "historial_visual", master, entry["sha256"])
    return entry


def assemble(delivery, legacy, render_engine):
    from ensamblador_final import (
        generate_kinetic_ass,
        probe_duration,
        synthesize_broadcast_audio_master,
    )

    root = Path(__file__).resolve().parents[1]
    delivery = delivery.resolve()
    registry = root / "historial_visual"
    registry.mkdir(exist_ok=True)
    with assembly_workspace(delivery, registry) as work:
        history = load_history(root)
        meta = read_json(delivery / "metadata.json")
        destination = revision_destination(delivery, history)
        if destination == delivery:
            history = history_for_revision(delivery, meta, history)
        else:
            # El origen declarado en un paquete terminado describe esa edición concreta.
            meta.pop("revision_de", None)
            meta.pop("sha256_revision_de", None)
        voice = delivery / meta.get("audio_file", "LOCUCION_NOTICIERO_62S.mp3")
        if voice.parent != delivery:
            raise ValueError("La voz debe pertenecer a esta entrega")
        retry_packet = None
        review = None
        restored_voice = False
        if meta.get("serie"):
            source_sha = digest(delivery / MASTER) if destination != delivery else digest(voice)
            retry_packet, review = restore_visual_retry(
                delivery, destination, work, voice.name, source_sha, meta["script"]
            )
            restored_voice = review is not None
            feedback = delivery.with_name(delivery.name + "_AJUSTES.json")
            if review is None and feedback.is_file():
                proposal = read_json(feedback)
                if not proposal.get("sha256_master") or (destination != delivery and proposal["sha256_master"] == source_sha):
                    review = proposal
            if review is not None:
                meta["observaciones_visuales"] = review
            else:
                meta.pop("observaciones_visuales", None)
        if destination != delivery and review is None:
            from pipeline_autonomo import synthesize_voiceover

            compact = meta.get("content_mode") != "edutainment_3d_npc"
            asyncio.run(synthesize_voiceover(meta["script"], work / voice.name, compact=compact))
        elif not restored_voice:
            for source in [
                voice,
                delivery / "WORD_BOUNDARIES.json",
                delivery / "SENTENCE_BOUNDARIES.json",
            ]:
                if source.is_file():
                    shutil.copy2(source, work / source.name)
        voice = work / voice.name
        save_json(work / "metadata.json", meta)
        if not (work / "WORD_BOUNDARIES.json").exists():
            from audio_generator import (
                extract_word_boundaries_acoustic,
                extract_word_boundaries_whisper,
            )

            audio = work / voice.name
            if not extract_word_boundaries_whisper(audio, script=meta["script"]):
                extract_word_boundaries_acoustic(audio, meta["script"])
        words = read_json(work / "WORD_BOUNDARIES.json")
        duration = probe_duration(voice)
        meta.update(duration_seconds=duration, is_monetizable=duration >= 60.1)
        beats = timed_beats(meta, words, duration)
        ids = [b["shot_id"] for b in beats]
        original = meta.get("visual_style") == "blocky_scholar_cinema" and not any(
            s.get("render_mode") == "flow" for s in meta.get("shots", [])
        )
        scenes = None
        external = {s.get("id"): s for s in meta.get("shots", [])}
        render_options = {}
        if (
            original
            or (delivery / MASTER).exists()
            or len(set(ids)) != len(ids)
            or strategy_conflicts(
                [describe(external.get(sid, {})) for sid in ids], history
            )
        ):
            if meta.get("serie"):
                from miga import render
                render_options["cache"] = delivery / ".render_miga"
                if meta.get("miniature_renderer"):
                    render_options["backend"] = meta["miniature_renderer"]
            else:
                from original_scene_renderer import render

            authored = delivery / PLAN
            if authored.exists() and review is None and destination == delivery:
                scenes = read_json(authored)
                if meta.get("serie") and (not meta.get("setting") or not all(s.get("location") for s in scenes)):
                    scenes = None
            if scenes is not None:
                conflicts = strategy_conflicts(
                    [s["strategy"] for s in scenes],
                    history,
                    meta.get("visual_treatment", ""),
                    meta.get("setting", ""),
                    [s.get("location","") for s in scenes],
                )
                if conflicts:
                    raise ValueError(
                        f"El desglose propuesto repite estrategias: {conflicts}"
                    )
            else:
                if meta.get("serie"):
                    cuts = [round(b["start_sec"] * 24) for b in beats] + [round(duration * 24)]
                    scenes = design_scenes(meta, history, delivery / ".diseno_en_curso.json",
                                           [end - start for start, end in zip(cuts, cuts[1:])])
                else:
                    scenes = design_scenes(meta, history)
            if not scenes or len(scenes) != len(beats):
                raise ValueError("Cada corte necesita una escena propia.")
            for scene in scenes:
                validate_scene(scene)
            check_strategies(scenes, history)
            if meta.get("serie") and not (delivery / MASTER).exists():
                tmp_plan = delivery / (PLAN + ".tmp")
                save_json(tmp_plan, scenes)
                os.replace(tmp_plan, authored)
                save_json(delivery / "metadata.json", meta)
            with tempfile.TemporaryDirectory(dir=work) as assets:
                scratch = Path(assets)
                captions = scratch / "subtitles.ass"
                mixed = scratch / "mixed.m4a"
                generate_kinetic_ass(
                    meta["script"],
                    duration,
                    captions,
                    meta.get("source", ""),
                    voice,
                    work / "SENTENCE_BOUNDARIES.json",
                    work / "WORD_BOUNDARIES.json",
                )
                synthesize_broadcast_audio_master(
                    voice, duration, [], mixed, genre=meta["genre"]
                )
                try:
                    render(
                        scenes,
                        [round(b["start_sec"] * 24) for b in beats],
                        duration,
                        mixed,
                        captions,
                        work / MASTER,
                        work / "PORTADA_AI_BASE.jpg",
                        **render_options,
                    )
                except LayoutCorrectionRequired as error:
                    request_visual_correction(work, destination, meta, retry_packet, error.review)
                shutil.copyfile(captions, work / "SUBTITULOS_KINETIC.ass")
            describe_episode(work, meta, scenes, beats)
            (delivery / ".diseno_en_curso.json").unlink(missing_ok=True)
        else:
            # External shots belong to this package; compare their rendered pictures before delivery.
            if (delivery / "shots").is_dir():
                shutil.copytree(delivery / "shots", work / "shots")
            legacy(
                work, force_rebuild=True, clean_cache=True, render_engine=render_engine
            )
            meta = read_json(work / "metadata.json")
        entry = certify(work, destination, meta, words, scenes, history, retry_packet=retry_packet)
        if destination != delivery:
            research = delivery / "INVESTIGACION.md"
            if research.is_file():
                shutil.copy2(research, work / research.name)
            # Directory and master become visible together. The previous version stays playable.
            work.rename(destination)
        else:
            for file in work.iterdir():
                if file.is_file() and file.name != MASTER:
                    os.replace(file, delivery / file.name)
            os.replace(work / MASTER, delivery / MASTER)
        archive(root, entry)
        if render_options:
            shutil.rmtree(render_options["cache"])
            preview = delivery / ".revision_pendiente"
            if (review and review.get("sha256_master") and not preview.is_symlink()
                    and (preview / MASTER).is_file() and digest(preview / MASTER) == review["sha256_master"]):
                shutil.rmtree(preview)
        return destination / MASTER
