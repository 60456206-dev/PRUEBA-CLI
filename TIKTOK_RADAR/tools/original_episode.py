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
from textwrap import shorten

from PIL import Image, ImageDraw, ImageFont
from audio_generator import VOICE_PROFILE, read_voice_profile
from respaldo_masters import preserve_master
from revision_local_miga import LayoutCorrectionRequired
from visual_originality import (
    MASTER,
    PLAN,
    RepeatedShot,
    archive,
    check_pictures,
    check_strategies,
    describe,
    design_scenes,
    digest,
    load_history,
    protect_episode_continuity,
    read_json,
    record,
    save_json,
    strategy_conflicts,
    validate_scene,
)


class TechnicalRejection(ValueError):
    def __init__(self, path, report):
        self.path = path
        self.report = report
        super().__init__("; ".join(map(str, report.get("errors") or ["QC FAIL"])))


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
            for name in (voice_name, "WORD_BOUNDARIES.json", "SENTENCE_BOUNDARIES.json", VOICE_PROFILE):
                if name in (voice_name, "WORD_BOUNDARIES.json") or name in saved.namelist():
                    (work / name).write_bytes(saved.read(name))
            return packet, json.loads(saved.read("REVISION_VISUAL.json"))

    # Antes del paquete atómico, la ficha se guardaba junto al destino y la toma bajo el origen.
    preview = delivery / ".revision_pendiente"
    feedback = destination.with_name(destination.name + "_AJUSTES.json")
    if feedback.is_file() and (preview / MASTER).is_file() and (preview / "metadata.json").is_file():
        review = read_json(feedback)
        if (review.get("sha256_master") == digest(preview / MASTER)
                and read_json(preview / "metadata.json").get("script") == script):
            for name in (voice_name, "WORD_BOUNDARIES.json", "SENTENCE_BOUNDARIES.json", VOICE_PROFILE):
                source = preview / name
                if name in (voice_name, "WORD_BOUNDARIES.json") or source.is_file():
                    shutil.copy2(source, work / name)
            return packet, review
    return packet, None


def visual_rejection_reason(review, destination):
    """El motivo general puede describir una portada aprobada."""
    rows = review.get("planos", [])
    hidden = [row for row in rows if row.get("visible") is False]
    failures = {}
    for row in hidden or rows:
        if row.get("visible") is False:
            detail = row.get("observacion") or "No se distingue la acción."
        elif row.get("demostracion_clara") is False:
            detail = row.get("evidencia_observada") or "Demostración poco clara."
        elif row.get("lugar_visible") is False:
            detail = row.get("detalle_lugar") or "No se distingue el lugar."
        elif row.get("reaccion_posterior") is False:
            detail = "No se aprecia la reacción después del resultado."
        elif row.get("incidencias"):
            detail = row["incidencias"][0]
        else:
            continue
        failures[row.get("id") or "plano sin identificar"] = detail

    issues = []
    if failures:
        issues.append("Revisar " + ", ".join(failures) + ".")
    if review.get("escenario_reconocible") is False:
        issues.append("Escenario irreconocible.")
    if review.get("apertura_con_accion") is False:
        issues.append("Apertura sin acción.")
    if failures:
        shot, detail = next(iter(failures.items()))
        issues.append(f"{shot} — {detail}")
    elif review.get("escenario_reconocible") is False and review.get("observacion_escenario"):
        issues.append(review["observacion_escenario"])
    elif review.get("repeticiones"):
        issues.append(f"Repetición de plano o lugar — {review['repeticiones'][0]}")
    elif review.get("portada_legible") is False:
        issues.append("Portada ilegible. " + (review.get("motivo") or ""))
    if not issues:
        return review.get("motivo") or f"La revisión visual pide ajustes: {destination.name}"
    return shorten(" ".join(issues), width=140, placeholder="…")


def request_visual_correction(work, destination, meta, packet, review):
    staged = work / "_AJUSTES.tmp"
    save_json(staged, review)
    if packet is not None:
        packet.parent.mkdir(exist_ok=True)
        archive_path = work / "reintento.zip"
        with zipfile.ZipFile(archive_path, "w") as saved:
            voice_name = meta.get("audio_file", "LOCUCION_NOTICIERO_62S.mp3")
            for name in (voice_name, "WORD_BOUNDARIES.json", "SENTENCE_BOUNDARIES.json", VOICE_PROFILE):
                if name in (voice_name, "WORD_BOUNDARIES.json") or (work / name).is_file():
                    saved.write(work / name, name)
            saved.write(staged, "REVISION_VISUAL.json")
        os.replace(archive_path, packet)
    os.replace(staged, destination.with_name(destination.name + "_AJUSTES.json"))
    raise VisualCorrectionRequired(visual_rejection_reason(review, destination))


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
    from generador_portada import generate_tiktok_hashtags
    meta["cover_file"] = "PORTADA_TIKTOK_916.jpg"
    if meta.get("miniature_renderer") == "hybrid":
        from remotion_renderer import render_remotion_batch
        target = directory / meta["cover_file"]
        props = dict(src="__LOCAL_MEDIA__:" + str((directory/"PORTADA_AI_BASE.jpg").resolve()),
                     title=meta["title"])
        job = dict(compositionId="KarloCover", kind="still", inputProps=props,
                   outputLocation=str(target), jpegQuality=96)
        if not render_remotion_batch([job],concurrency=1).get(str(target)):
            raise RuntimeError("Remotion no pudo componer la portada de Karlo.")
        with Image.open(target) as image:
            if image.size != (1080,1920):
                raise ValueError("La portada debe medir 1080 × 1920.")
            image.verify()
    else:
        _draw_cover(directory, meta)
    tags = generate_tiktok_hashtags(meta["genre"], meta["title"], meta.get("source", ""))
    if meta.get("miniature_renderer") == "hybrid":
        import re
        chosen = meta.get("publication_tags") or [
            t for t in tags["hashtags"] if t not in {"#cuál", "#siente", "#dónde", "#quién", "#tiene"}
        ][:2]
        if not isinstance(chosen, list) or not all(isinstance(t,str) and re.fullmatch(r"#\w+",t) for t in chosen):
            raise ValueError("Etiquetas de publicación inválidas.")
        items = list(dict.fromkeys(["#Karlo",*chosen,"#Ciencia","#Animacion3D","#Curiosidades"]))[:5]
        text = " ".join(items)
        tags.update(hashtags=items, hashtags_str=text, tiktok_caption=meta["title"]+"\n\n"+text)
    meta.update({k: tags[k] for k in ("hashtags", "hashtags_str", "tiktok_caption")})
    (directory / "HASHTAGS_TIKTOK.txt").write_text(tags["tiktok_caption"], encoding="utf-8")


def _draw_cover(directory, meta):
    from generador_portada import FONT_BOLD

    base = Image.open(directory / "PORTADA_AI_BASE.jpg").convert("RGB")
    draw = ImageDraw.Draw(base, "RGBA")
    from revision_miga import cover_crop_box
    left, top, right, bottom = cover_crop_box(base.size)
    margin = max(8, (right - left) // 18)
    max_width = right - left - 2 * margin
    words = meta["title"].upper().split()
    for size in range(max(12, round(base.width * 0.07)), 11, -1):
        font = ImageFont.truetype(FONT_BOLD, size)
        lines = []
        for word in words:
            joined = f"{lines[-1]} {word}" if lines else word
            if lines and draw.textlength(joined, font=font) <= max_width:
                lines[-1] = joined
            else:
                lines.append(word)
        pad = max(2, size // 7)
        boxes = [draw.textbbox((0, 0), line, font=font) for line in lines]
        height = sum(b - t + 3 * pad for _, t, _, b in boxes)
        if (boxes and all(r - l <= max_width for l, _, r, _ in boxes)
                and height <= (bottom - top) * .45):
            break
    else:
        raise ValueError("El título no cabe de forma legible en el recorte de portada.")
    y = top + margin
    for i, (line, (l, t, r, b)) in enumerate(zip(lines, boxes)):
        x = left + margin
        draw.rounded_rectangle((x-pad, y-pad, x+r-l+pad, y+b-t+pad),
                               radius=pad, fill=(21, 34, 52, 236))
        draw.text((x-l, y-t), line, font=font, fill="#ffcf79" if i == 0 else "#fff6e5")
        y += b - t + 3 * pad
    base.save(directory / meta["cover_file"], quality=94)


def timed_beats(meta, words, duration):
    from ensamblador_final import align_beats_to_audio

    if not meta.get("beats"):
        from editorial_director import build_narrative_beat_sheet

        meta["beats"] = build_narrative_beat_sheet(
            meta["script"], meta.get("shots", []), news=meta, genre_label=meta["genre"]
        )
    if meta.get("discovery"):
        from karlo_experiment import apply_discovery
        from caption_timing import script_spans
        apply_discovery(meta["beats"], meta["discovery"], meta["script"])
        script_spans(meta["script"], words, duration)
        if len(words) != len(meta["script"].split()):
            raise ValueError("El experimento requiere una marca de tiempo por palabra.")
    return align_beats_to_audio(meta["beats"], words, [], duration, meta["script"])


def describe_episode(directory, meta, scenes, beats):
    meta.pop("beat_timeline", None)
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
                **({"experiment": scene["experiment"]} if scene.get("experiment") else {}),
                **({"reactionAt": scene["reactionAt"]} if scene.get("reactionAt") is not None else {}),
                "dur": beat["duration_sec"],
                "sec": f"{beat['start_sec']:.2f}–{beat['end_sec']:.2f} s",
            }
        )
    meta.update(
        render_engine={"hybrid":"blender_remotion_karlo", "egl":"egl_serie_karlo"}.get(
            meta.get("miniature_renderer"),"remotion_serie_miga")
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
    inspector = VideoQCInspector(master, output_dir=directory)
    try:
        subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(master),
             "-map", "0:v", "-map", "0:a", "-f", "null", "-"],
            check=True, stderr=subprocess.PIPE, text=True,
        )
        qc = inspector.run_full_qc()
    except (subprocess.SubprocessError, RuntimeError, ValueError) as error:
        detail = getattr(error, "stderr", None) or str(error)
        qc = {**inspector.results, "verdict": "FAIL", "errors": [str(detail).strip()]}
    if qc["verdict"] == "FAIL":
        # El informe vive fuera del temporal y fuera del paquete aprobado.
        from uuid import uuid4
        attempt = uuid4().hex
        folder = destination.parent / ".intentos_qc" / destination.name
        folder.mkdir(parents=True, exist_ok=True)
        report_path = folder / (attempt + ".json")
        qc.update(intento=attempt, entrega=destination.name, sha256_master=digest(master))
        staged = report_path.with_suffix(".tmp")
        save_json(staged, qc)
        staged.replace(report_path)
        raise TechnicalRejection(report_path, qc)
    entry = record(master, meta, words, scenes)
    entry["episode"] = destination.name
    try:
        check_pictures(entry, history)
    except RepeatedShot as error:
        beat = meta["beats"][error.index]
        shot = entry["shots"][error.index]
        review = {"recomendacion": "ajustar", "motivo": str(error),
                  "sha256_master": entry["sha256"], "plano": beat["shot_id"],
                  "frase": beat["text"], "referencia": error.reference,
                  "estrategia_rechazada": shot["strategy"], "geometria_rechazada": shot["geometry"]}
        request_visual_correction(directory, destination, meta, retry_packet, review)

    from revision_miga import verify
    origin_sheet = None
    if meta.get("revision_de") and not comparison_stills:
        origin = destination.parent / meta["revision_de"] / MASTER
        origin_sheet = VideoQCInspector(origin, output_dir=directory).generate_contact_sheet(directory / "PLANOS_DE_ORIGEN.jpg")
    if not verify(directory, meta, history, comparison_stills=comparison_stills, origin_sheet=origin_sheet):
        revision = read_json(directory / "REVISION_VISUAL.json")
        request_visual_correction(directory, destination, meta, retry_packet, revision)
    # El paquete se abre también en las otras copias, fuera del directorio de montaje.
    qc.update(video_path=MASTER, output_dir=".")
    qc["artifacts"] = {k: Path(v).name for k, v in qc["artifacts"].items() if v}
    qc["visual_originality"] = {
        "previous_masters": len(history),
        "comparacion_interna": len(entry["shots"]) > 1,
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


def assemble(delivery, legacy, render_engine, *, force_rebuild=False, clean_cache=False):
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
            asyncio.run(synthesize_voiceover(meta["script"], work / voice.name, compact=compact,
                                           require_puck=bool(meta.get("serie"))))
        elif not restored_voice:
            for source in [
                voice,
                delivery / "WORD_BOUNDARIES.json",
                delivery / "SENTENCE_BOUNDARIES.json",
                delivery / VOICE_PROFILE,
            ]:
                if source.is_file():
                    shutil.copy2(source, work / source.name)
        voice = work / voice.name
        profile = meta.get("voice_profile", {}).copy()
        for key in ("sha256", "body", "greeting", "coverage", "narration_gain", "direction"):
            profile.pop(key, None)
        meta["voice_profile"] = {**profile, **read_voice_profile(voice)}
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
        cuts = [round(b["start_sec"] * 24) for b in beats] + [round(duration * 24)]
        counts = [end - start for start, end in zip(cuts, cuts[1:])]
        if meta.get("discovery"):
            from karlo_experiment import validate_experiment
            meta["beats"] = beats
        ids = [b["shot_id"] for b in beats]
        original = meta.get("visual_style") == "blocky_scholar_cinema" and not any(
            s.get("render_mode") == "flow" for s in meta.get("shots", [])
        )
        scenes = None
        external = {s.get("id"): s for s in meta.get("shots", [])}
        render_options = {}
        if (
            original or review is not None
            or (delivery / MASTER).exists()
            or len(set(ids)) != len(ids)
            or strategy_conflicts(
                [describe(external.get(sid, {})) for sid in ids], history
            )
        ):
            if meta.get("serie"):
                from miga import render
                render_options["cache"] = (work if force_rebuild else delivery) / ".render_miga"
                if meta.get("miniature_renderer"):
                    render_options["backend"] = meta["miniature_renderer"]
            else:
                from original_scene_renderer import render

            design_history = history
            authored = delivery / PLAN
            if authored.exists() and review is None and destination == delivery:
                scenes = read_json(authored)
                if meta.get("serie") and (not meta.get("setting") or not all(s.get("location") for s in scenes)):
                    scenes = None
                if scenes is not None and meta.get("discovery"):
                    try:
                        for scene, beat, frames in zip(scenes, beats, counts, strict=True):
                            validate_experiment(scene, beat, words, frames)
                        protect_episode_continuity(meta, scenes)
                    except (ValueError, KeyError, TypeError, IndexError):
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
                if review and review.get("estrategia_rechazada"):
                    rejected_shot = {"strategy": review["estrategia_rechazada"],
                                     "geometry": review.get("geometria_rechazada", "")}
                    design_history = [*history, {"episode": "montaje rechazado", "shots": [rejected_shot],
                                                  "sha256": review["sha256_master"]}]
                if meta.get("serie"):
                    scenes = design_scenes(meta, design_history, delivery / ".diseno_en_curso.json",
                                           counts, **({"marks": words} if meta.get("discovery") else {}))
                else:
                    scenes = design_scenes(meta, design_history)
            if not scenes or len(scenes) != len(beats):
                raise ValueError("Cada corte necesita una escena propia.")
            for scene in scenes:
                validate_scene(scene)
            audio_options = {}
            if meta.get("serie"):
                from karlo_performance import direct_episode
                score = direct_episode(scenes, beats, words, duration, voice)
                meta["karlo_performance"] = score
                if render_options.get("backend") == "hybrid":
                    from hybrid_render import plan_shots
                    plan = plan_shots(scenes,counts)
                    render_options["plan"] = plan
                    meta["hybrid_plan"] = dict(
                        fps=24, shots=plan, composition="KarloHybrid",
                        blender_frames=sum(p["frames"] for p in plan if p["base"]=="blender"),
                        total_frames=sum(counts),
                    )
                audio_options = {k:score[k] for k in ("sfx_events","music_drop_window")}
            check_strategies(scenes, design_history)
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
                    voice, duration, [], mixed, genre=meta["genre"], **audio_options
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
                work, force_rebuild=force_rebuild, clean_cache=clean_cache, render_engine=render_engine
            )
            meta = read_json(work / "metadata.json")
            meta["beats"] = meta.get("beat_timeline") or beats
        entry = certify(work, destination, meta, words, scenes, history, retry_packet=retry_packet)
        if force_rebuild and render_options:
            shutil.rmtree(render_options["cache"])
        if (work / "_build_nle").is_dir():
            shutil.rmtree(work / "_build_nle")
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
        if (delivery / ".render_miga").is_dir():
            shutil.rmtree(delivery / ".render_miga")
            preview = delivery / ".revision_pendiente"
            if (review and review.get("sha256_master") and not preview.is_symlink()
                    and (preview / MASTER).is_file() and digest(preview / MASTER) == review["sha256_master"]):
                shutil.rmtree(preview)
        return destination / MASTER
