"""Contrasta el inicio, la acción y la consecuencia de cada plano con su locución."""
import base64
import hashlib
import io
import json
import os
import subprocess
import shutil
import tempfile
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

from visual_originality import MASTER, PLAN, digest, read_json, save_json
from revision_local_miga import inspect_master

try:
    from env_loader import load_radar_env
    load_radar_env()
except Exception:
    pass


def cover_crop_box(size):
    width, height = size
    crop_width = min(width, height * 3 // 4)
    crop_height = min(height, width * 4 // 3)
    left, top = (width - crop_width) // 2, (height - crop_height) // 2
    return left, top, left + crop_width, top + crop_height


def review_frames(scene, frames):
    """Usar el reloj de la acción, incluso si la palabra decisiva llega al final."""
    span = frames - 1
    demo = scene.get("experiment")
    if demo:
        hit, result = demo["action_frame"], demo["result_frame"]
        if demo["frames"] != frames or not 0 < hit <= result < span:
            raise ValueError("Las muestras del experimento no coinciden con el plano.")
        after = min(span, result + max(1, round(.12 * span)))
        # Cuando una segunda pieza responde, la acción y el resultado son instantes distintos.
        if result > hit and scene.get("reactionAt") is not None:
            return (0, hit, result, after)
        return (0, hit, after)
    cue = scene.get("reactionAt")
    fractions = (0.10,0.52,0.90) if cue is None else (min(.10,cue/2), cue, cue+.12)
    return tuple(round(f * span) for f in fractions)


def _samples(beats, scenes, total_frames, include_cuts):
    starts = [round(24 * beat["start_sec"]) for beat in beats]
    ends = [*starts[1:], total_frames if total_frames is not None else round(24 * beats[-1]["end_sec"])]
    selections = []
    for i, (start, end) in enumerate(zip(starts, ends)):
        offsets = review_frames(scenes[i] if scenes else {}, end-start)
        if include_cuts:
            # La reacción puede terminar mucho antes del corte. Ver ambos lados del empalme.
            offsets = sorted({0, *offsets, end-start-1})
        selections.append([start + offset for offset in offsets])
    return selections


def contact_sheet(folder, beats, scenes=None, total_frames=None, *, include_cuts=False):
    tile_w, tile_h = 160, 284
    selections = _samples(beats, scenes, total_frames, include_cuts)
    width = max(map(len, selections))
    per_row = (10 if include_cuts else 9) // width
    height = (len(beats)+per_row-1)//per_row
    sheet = Image.new("RGB", (tile_w*width*per_row, height*(tile_h+20)), "#21252b")
    draw = ImageDraw.Draw(sheet)
    for index, beat in enumerate(beats):
        x, y = index%per_row*tile_w*width, index//per_row*(tile_h+20)
        samples = selections[index]
        draw.text((x+3,y+2), beat["shot_id"],fill="white")
        for column, frame in enumerate(samples):
            # Los cortes del render son intervalos de fotogramas con el extremo final excluido.
            start_us = frame * 1_000_000 // 24
            pixels = subprocess.check_output(["ffmpeg","-nostdin","-v","error","-ss",f"{start_us}us",
                "-i",str(folder/MASTER),"-frames:v","1","-vf",f"scale={tile_w}:{tile_h}",
                "-pix_fmt","rgb24","-f","rawvideo","-"])
            sheet.paste(Image.frombytes("RGB",(tile_w,tile_h),pixels),(x+column*tile_w,y+20))
    sheet.save(folder/"REVISION_PLANOS.jpg",quality=90)


def preserve_preview(folder):
    # El ensamblador usa un directorio temporal. Retener la última revisión fallida permite
    # inspeccionar el montaje exacto sin gastar otra generación ni exponerlo al bot.
    destination = folder.parent / ".revision_pendiente"
    destination.mkdir(exist_ok=True)
    for file in folder.iterdir():
        if file.is_file():
            with tempfile.NamedTemporaryFile(dir=destination,delete=False) as out:
                with file.open("rb") as source:
                    shutil.copyfileobj(source,out)
            os.replace(out.name, destination/file.name)


CHILD_CHECKS = {
    "lenguaje_sencillo": "Explica los términos difíciles con palabras cotidianas.",
    "objeto_reconocible": "Conserva el objeto o muestra cómo cambia entre los planos.",
    "pista_continua": "Presenta la pista antes de la prueba y mantén su identidad.",
    "resultado_visible": "Deja tiempo para comparar el antes y el después en pantalla.",
    "causa_clara": "Muestra por qué ocurre el cambio antes de plantear el reto.",
}
CHILD_EVIDENCE = ("pista_observada", "resultado_observado", "relato_infantil")


def _child_complete(check, ids):
    """Un fallo explícito pide ajustes. La falta de pruebas exige otro dictamen."""
    if (not isinstance(check, dict)
            or not all(isinstance(check.get(k), bool) for k in CHILD_CHECKS)
            or not all(isinstance(check.get(k), str) and check[k].strip() for k in CHILD_EVIDENCE)
            or not all(isinstance(check.get(k), str) and check[k].strip() and check[k] in ids
                       for k in ("plano_pista", "plano_resultado"))
            or not isinstance(check.get("ajustes"), list)):
        return False
    return all(isinstance(item, dict) and item.get("plano") in ids
               and isinstance(item.get("cambio"), str) and item["cambio"].strip()
               for item in check["ajustes"])


def _child_issues(check, ids):
    issues = [f"{item['plano']} — {item['cambio']}" for item in check["ajustes"]]
    if ids.index(check["plano_pista"]) >= ids.index(check["plano_resultado"]):
        issues.append("La pista y el resultado deben poder seguirse entre dos planos en ese orden.")
    issues.extend(message for key, message in CHILD_CHECKS.items() if not check[key])
    return issues


def _child_schema(ids):
    text = {"type": "STRING"}
    shot = {"type": "STRING", "enum": ids}
    change = {"plano": shot, "cambio": text}
    fields = {key: {"type": "BOOLEAN"} for key in CHILD_CHECKS}
    fields.update({key: text for key in CHILD_EVIDENCE})
    fields.update(plano_pista=shot, plano_resultado=shot,
                  ajustes={"type": "ARRAY", "items": {"type": "OBJECT", "properties": change,
                                                       "required": list(change)}})
    return {"type": "OBJECT", "properties": fields, "required": list(fields)}


def _child_prompt(beats, scenes, total):
    frames = _samples(beats, scenes, total, include_cuts=True)
    times = {beat["shot_id"]: [round(frame / 24, 3) for frame in samples]
             for beat, samples in zip(beats, frames)}
    return (
        "En comprension_infantil evalúa la secuencia completa desde la perspectiva de un niño de siete "
        "años que la ve una sola vez. Usa las imágenes, los tiempos y las frases que oye. El niño desconoce "
        "el plan de rodaje y las explicaciones del director. Compara el último fotograma de cada plano con "
        "el primero del siguiente. Segundos de cada muestra de izquierda a derecha " + json.dumps(times) + ". "
        "Elige un único intento donde se comprueba la causa. Si hay repeticiones, elige el intento "
        "en el que mejor se ve la referencia de medida. En plano_pista cita el plano que muestra "
        "el estado inicial de esa referencia. En plano_resultado cita un plano POSTERIOR del mismo "
        "intento donde se ve qué cambió respecto a ella. Comprueba los segundos de ambas muestras. "
        "Una analogía que explica la forma del objeto no sirve como pista de una prueba anterior. "
        "En pista_observada y resultado_observado describe qué se ve en cada uno y qué se puede comparar. "
        "Si la pista o el resultado faltan, cita los planos donde deberían verse y describe la ausencia. "
        "Evalúa objeto_reconocible y pista_continua siguiendo el objeto y las marcas por todos los cortes. "
        "Un cambio de forma, color, número o significado de las marcas sin una transición comprensible, "
        "o una pista que se presenta después del resultado que debería explicar, es un fallo. "
        "En resultado_visible comprueba si hay tiempo para ver el cambio respecto de una referencia estable. "
        "En relato_infantil cuenta en una frase sencilla qué pasó y por qué, usando solo lo que enseña el vídeo. "
        "Si no se puede, indica qué falta. Marca lenguaje_sencillo como falso si para entenderlo hace falta "
        "conocer términos sin explicar. Marca causa_clara como falso si solo se puede adivinar la respuesta "
        "del reto o si falta un paso entre la prueba y la explicación. Un fallo basta para recomendar ajustar "
        "aunque cada plano por separado parezca claro. Para cada fallo añade a ajustes el plano y un cambio "
        "concreto. Si se entiende de principio a fin, devuelve ajustes vacío."
    )


def approved(review, *, require_location=False, require_experiment=False, require_child=False):
    rows = review["planos"]
    if require_child or "comprension_infantil" in review:
        check = review.get("comprension_infantil")
        ids = [row.get("id") for row in rows]
        if not _child_complete(check, ids) or _child_issues(check, ids):
            return False
    if require_experiment and not all(row.get("demostracion_clara") is True
            and isinstance(row.get("evidencia_observada"), str) and row["evidencia_observada"].strip()
            for row in rows):
        return False
    if require_location or any("lugar_visible" in row or "detalle_lugar" in row for row in rows):
        if not all(row.get("lugar_visible") is True and isinstance(row.get("detalle_lugar"), str)
                   and row["detalle_lugar"].strip() for row in rows):
            return False
    return (all(r.get("visible") is True for r in review["planos"]) and review.get("portada_legible") is True
            and review.get("repeticiones")==[] and review.get("recomendacion")=="conservar"
            and review.get("escenario_reconocible",True) is True
            and review.get("apertura_con_accion",True) is True
            and all(r.get("reaccion_posterior",True) is True and r.get("demostracion_clara",True) is True
                    for r in review["planos"]))


def setting_references(deliveries, history, master_sha):
    references = {}
    for entry in sorted(history, key=lambda e: e.get("episode", ""), reverse=True):
        name = entry.get("episode")
        if not name or Path(name).name != name or entry.get("sha256") == master_sha:
            continue
        place = entry.get("setting") or name
        if place in references:
            continue
        for filename in ("PORTADA_AI_BASE.jpg", "PORTADA_TIKTOK_916.jpg"):
            path = deliveries / name / filename
            if path.is_file():
                references[place] = path
                break
    return references


def disputed_references(folder, references, master_sha, correction=None):
    """Amplía las aperturas señaladas con planos del episodio histórico comprobable."""
    # La ficha que motivó el nuevo montaje aporta referencias incluso si ya cambió el MP4.
    reviews = [correction] if isinstance(correction, dict) else []
    for path in (folder/"REVISION_VISUAL.json",folder.parent/".revision_pendiente"/"REVISION_VISUAL.json"):
        try:
            review = read_json(path)
        except (OSError,ValueError):
            continue
        if isinstance(review, dict) and review.get("sha256_master") == master_sha:
            reviews.append(review)
    labels = []
    for review in reviews:
        for field in ("referencias_ampliadas","repeticiones","evidencia_de_repeticion"):
            items = review.get(field)
            if isinstance(items,list):
                labels.extend(r.get("referencia","") if isinstance(r,dict) else r for r in items)
    result = {}
    for place, cover in references.items():
        if not any(place in label or cover.parent.name in label for label in labels if isinstance(label,str)):
            continue
        for name in ("REVISION_PLANOS.jpg","CONTACT_SHEET_QC.jpg"):
            sheet = cover.with_name(name)
            if sheet.is_file():
                result[place] = sheet
                break
    return result


def verify(folder, meta, history=(), comparison_stills=(), *, origin_sheet=None):
    series = bool(meta.get("serie"))
    beats = (meta.get("beat_timeline") if not series else None) or meta.get("beats")
    if not beats or not all(b.get("text") and b.get("shot_id") and "start_sec" in b and "end_sec" in b for b in beats):
        raise ValueError("La revisión visual requiere las frases y los cortes del montaje.")
    expected = [b["shot_id"] for b in beats]
    plan_path = folder/PLAN
    scenes = read_json(plan_path) if series or plan_path.is_file() else []
    locations = [s.get("location", "") for s in scenes]
    if series:
        local = inspect_master(folder, scenes, beats)
        save_json(folder/"REVISION_LOCAL.json",local)
    else:
        local = {"sha256_master": digest(folder / MASTER), "estado": "conservar"}
    audit_path = folder/"REVISION_VISUAL.json"
    karlo = meta.get("presenter") == "Karlo" and bool(meta.get("serie"))
    child = meta.get("revision_infantil", False)
    if not isinstance(child, bool) or (child and (not karlo or len(set(expected)) < 2)):
        raise ValueError("La revisión infantil requiere una secuencia de Karlo con al menos dos planos.")
    if karlo and (not (meta.get("setting") or "").strip() or len(locations) != len(beats)
                  or not all(isinstance(place,str) and place.strip() for place in locations)):
        save_json(audit_path, {"recomendacion":"ajustar", "motivo":"Falta el escenario o el lugar de un plano.",
                               "sha256_master":local["sha256_master"]})
        preserve_preview(folder)
        return False
    reactions = [beat["shot_id"] for beat, scene in zip(beats, scenes) if scene.get("reactionAt") is not None]
    experiments = [s.get("experiment") for s in scenes] if meta.get("discovery") else []
    if meta.get("discovery") and (len(experiments) != len(beats) or not all(experiments)):
        raise ValueError("Faltan las demostraciones de la revisión educativa.")

    def complete(review):
        rows = review.get("planos")
        if child and not _child_complete(review.get("comprension_infantil"), expected):
            return False
        if not isinstance(review.get("repeticiones"),list):
            return False
        if karlo and review.get("repeticiones"):
            evidence = review.get("evidencia_de_repeticion")
            if not isinstance(evidence,list) or len(evidence) != len(review["repeticiones"]):
                return False
            for pair in evidence:
                if (not isinstance(pair,dict) or pair.get("plano_actual") not in expected
                        or not all(isinstance(pair.get(k),str) and pair[k].strip()
                                   for k in ("referencia","indicio_actual","indicio_archivo"))):
                    return False
        return (isinstance(rows, list) and all(isinstance(r, dict) and isinstance(r.get("visible"), bool) for r in rows)
                and [r.get("id") for r in rows] == expected
                and (not experiments or all(isinstance(r.get("demostracion_clara"), bool)
                     and isinstance(r.get("evidencia_observada"), str) and r["evidencia_observada"].strip()
                     for r in rows))
                and isinstance(review.get("portada_legible"), bool)
                and isinstance(review.get("repeticiones"), list)
                and all(isinstance(item, str) for item in review["repeticiones"])
                and review.get("recomendacion") in ("conservar", "ajustar")
                and (not karlo or isinstance(review.get("apertura_con_accion"), bool))
                and (not karlo or all(isinstance(r.get("lugar_visible"), bool)
                     and isinstance(r.get("detalle_lugar"), str) and r["detalle_lugar"].strip() for r in rows))
                and (not meta.get("setting") or (isinstance(review.get("escenario_reconocible"), bool)
                     and isinstance(review.get("observacion_escenario"), str)
                     and bool(review["observacion_escenario"].strip())))
                and all(isinstance(r.get("reaccion_posterior"), bool) for r in rows if r["id"] in reactions))
    references = setting_references(Path(__file__).resolve().parents[1]/"entregas", history, local["sha256_master"])
    expanded = disputed_references(folder, references, local["sha256_master"], meta.get("observaciones_visuales"))
    cover_bytes = (folder / "PORTADA_TIKTOK_916.jpg").read_bytes()
    cover_hash = hashlib.sha256(cover_bytes).hexdigest()
    signature_parts = [local["sha256_master"], digest(plan_path) if plan_path.is_file() else None, meta.get("title"),
        cover_hash, [(b["shot_id"],b["text"],b["start_sec"],b["end_sec"]) for b in beats],
        [(s["id"],s.get("action","")) for s in meta.get("shots",[])],
        meta.get("setting",""), locations, [(place,digest(path)) for place,path in references.items()],
        series, karlo, "editorial-9-recorte", [(place,digest(path)) for place,path in expanded.items()]]
    if comparison_stills:
        signature_parts.append([(p.name, digest(p)) for p in comparison_stills])
    if experiments:
        signature_parts.append(["descubrimiento-v2",meta["discovery"]])
    if child:
        signature_parts.append("comprension-infantil-v2")
    if origin_sheet is not None:
        signature_parts.append([meta["sha256_revision_de"], digest(origin_sheet)])
    signature = hashlib.sha256(json.dumps(signature_parts,ensure_ascii=False).encode()).hexdigest()
    if local["estado"]!="conservar":
        save_json(audit_path,{"recomendacion":"ajustar","control":"local","sha256_master":local["sha256_master"],
                              "planos":[r for r in local["planos"] if r["incidencias"]]})
        preserve_preview(folder)
        return False
    previous = [audit_path]
    if folder.name.startswith(".montaje-"):
        previous += [folder.parent/"REVISION_VISUAL.json",folder.parent/".revision_pendiente"/"REVISION_VISUAL.json"]
    for path in previous:
        try:
            review = read_json(path)
        except (OSError, ValueError):
            continue
        if isinstance(review,dict) and review.get("firma_editorial")==signature and complete(review):
            if not (folder/"REVISION_PLANOS.jpg").exists():
                contact_sheet(folder, beats, scenes, local.get("fotogramas"), include_cuts=child)
            if path != audit_path or review.get("sha256_portada") != cover_hash:
                # La firma editorial anterior ya incluía la huella de esta misma portada.
                review["sha256_portada"] = cover_hash
                save_json(audit_path,review)
            return approved(review, require_child=child)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        save_json(audit_path, {"estado": "pendiente de revisión", "motivo": "Falta GEMINI_API_KEY.",
                              "sha256_master": local["sha256_master"], "referencias_ampliadas": list(expanded)})
        preserve_preview(folder)
        raise RuntimeError("Falta GEMINI_API_KEY para la revisión visual.")
    contact_sheet(folder, beats, scenes, local.get("fotogramas"), include_cuts=child)
    actions = {shot["id"]: shot.get("action", "") for shot in meta.get("shots", [])}
    prompt = ("Examina de izquierda a derecha los instantes de cada plano y la portada. "
              "Juzga por lo que aparece en pantalla si un espectador que ve el episodio una vez puede identificar "
              "qué cambia, qué lo provoca y cuál es el resultado. Comprueba que los subtítulos, el brillo del vidrio, "
              "las sombras, los movimientos secundarios y la cámara dejan ver la acción principal. "
              "Evalúa que el objeto principal sea "
              "reconocible, la imagen explique su frase y no haya planos repetidos. "
              "Compara la frase y la acción prevista con lo que se distingue dentro del encuadre. "
              "Marca visible=false si falta la parte que explica la acción (por ejemplo, la punta que "
              "indica la dirección de una flecha de fuerza), o si los objetos salen antes de que pueda "
              "verse su relación. Describe en qué muestra ocurre. La descripción de la acción expresa "
              "la intención del director y no prueba que aparezca en la imagen. Una metáfora clara es válida. "
              "Recomienda ajustar si algún plano falla. "
              'Devuelve JSON {"planos":[{"id":"SH01","visible":true,"observacion":"..."}],'
              '"portada_legible":true,"repeticiones":[],"recomendacion":"conservar|ajustar"}. '
              +json.dumps([{"id":b["shot_id"], "frase":b["text"], "accion":actions.get(b["shot_id"], "")}
                           for b in beats],ensure_ascii=False))
    parts = [{"text":prompt}]
    if child:
        parts.append({"text": _child_prompt(beats, scenes, local.get("fotogramas"))})
    parts.append({"text": f"Titular editorial: {meta.get('title', '')}. Comprueba que la portada corresponde "
                  "al titular, el texto completo es legible en las dos vistas y deja visible la acción principal. "
                  "Si alguna vista falla, indica portada_legible=false y explica el ajuste en motivo."})
    if series:
        parts.append({"text": "Comprueba el personaje de bloques, su pasador turquesa y el vestuario de la apertura."})
    if experiments:
        parts.append({"text": "En cada plano indica demostracion_clara (booleano) y evidencia_observada "
                      "(qué cambia entre las muestras y con qué se compara). Se ven el inicio, la acción "
                      "en la palabra elegida y la consecuencia. En prediccion y reto comprueba que se vean "
                      "las alternativas sin revelar la solución. En experimento, resultado y explicacion "
                      "verifica la relación física o la comparación que muestra la maqueta. Marca false si la "
                      "imagen contradice la frase, el objeto atraviesa el apoyo, solo cambia la cámara o falta "
                      "la consecuencia. Describe el ajuste. Contrasta estas intenciones con lo visible: "
                      + json.dumps([{k:d[k] for k in ("stage","mode","anchor","cause","effect")}
                                    for d in experiments], ensure_ascii=False)})
    if karlo:
        parts.append({"text":"Devuelve apertura_con_accion (booleano). Karlo se presenta con el fenómeno "
                      "ya en cuadro y la primera acción del tema ocurre en ese mismo plano. Un saludo aislado falla. "
                      "En cada plano indica lugar_visible y detalle_lugar. Identifica en los píxeles una pista "
                      "del lugar o una conexión física entre el detalle y la instalación. Un degradado o el color "
                      "por sí solos no bastan. Si la exposición borra las pistas o el decorado tapa la acción, "
                      "marca false y describe lo que se pierde. Una superficie naturalmente clara es válida."})
    if reactions:
        order = (" sigue el orden de acción, resultado y gesto, hasta el último fotograma antes del corte. "
                 if child else " las dos últimas muestras corresponden al resultado previsto y al gesto posterior. "
                 "Si hay cuatro muestras, la segunda muestra la acción que provoca el resultado. ")
        parts.append({"text":"En " + ", ".join(reactions) + order + "En cada uno de esos planos devuelve "
                      "reaccion_posterior (booleano). Comprueba que el resultado se ve y que Karlo "
                      "reacciona después. Si se anticipa o la secuencia es ilegible, marca false."})
    if meta.get("setting"):
        parts.append({"text": "Comprueba en las imágenes si la apertura permite identificar el lugar y si el "
                      "entorno participa en el suceso a lo largo del recorrido. Describe dos pistas visibles en "
                      "observacion_escenario. Devuelve escenario_reconocible (booleano) y recomienda ajustar si "
                      "sólo ves objetos expuestos sobre la misma mesa o un fondo intercambiable. Escenario y recorrido previstos: "
                      + json.dumps([meta["setting"],locations],ensure_ascii=False)})
    def append_image(im):
        buf=io.BytesIO()
        im.convert("RGB").save(buf,format="JPEG",quality=89)
        parts.append({"inlineData":{"mimeType":"image/jpeg","data":base64.b64encode(buf.getvalue()).decode()}})

    with Image.open(folder/"REVISION_PLANOS.jpg") as sheet:
        # Dos filas por imagen, para que cada muestra llegue a la revisión al tamaño de exportación.
        for y in range(0,sheet.height,608):
            append_image(sheet.crop((0,y,sheet.width,min(y+608,sheet.height))))
    with Image.open(io.BytesIO(cover_bytes)) as cover:
        crop = cover.crop(cover_crop_box(cover.size))
        cover.thumbnail((810,1440))
        append_image(cover)
        crop.thumbnail((810,1080))
        append_image(crop)
    if origin_sheet is not None:
        parts.append({"text":"Estos fotogramas proceden del máster de origen del mismo guion. Contrasta "
                      "las acciones y el recorrido por el lugar con las muestras de la revisión actual. "
                      "La continuidad con ese origen forma parte del encargo."})
        with Image.open(origin_sheet) as original:
            append_image(original)
    if comparison_stills:
        parts.append({"text": "Estas hojas comparan dos versiones del MISMO episodio y guion. "
                      "La fila superior es su máster de origen y la inferior la corrección actual. "
                      "Esta continuidad está solicitada. Usa las referencias históricas identificadas después para comparar episodios distintos. "
                      "Examina el contacto, el desplazamiento y el resultado en la fila inferior. "
                      "Valora la visibilidad de la acción también en el encuadre completo."})
        for path in comparison_stills:
            parts.append({"text": path.stem})
            with Image.open(path) as still:
                append_image(still)
    if references:
        parts.append({"text":"Estas son referencias visuales archivadas, algunas con el titular de portada. "
                      "Contrasta los lugares visibles con el nuevo vídeo. Registra en repeticiones cualquier "
                      "escenario equivalente. Cada entrada debe identificar el plano actual, la referencia "
                      "por su nombre exacto y las pistas concretas visibles en ambas imágenes. "
                      "Fundamenta la coincidencia en el lugar o en la acción y composición. Compartir un "
                      "instrumento o el personaje es válido. Las miniaturas de apertura sólo muestran la apertura."})
        items = list(references.items())
        for start in range(0, len(items), 5):
            group = items[start:start+5]
            parts.append({"text":"De izquierda a derecha: "+json.dumps([place for place,_ in group],ensure_ascii=False)})
            strip = Image.new("RGB", (180*len(group),320))
            for i, (_, path) in enumerate(group):
                with Image.open(path) as still:
                    strip.paste(still.convert("RGB").resize((180,320)),(180*i,0))
            append_image(strip)
    for place,path in expanded.items():
        parts.append({"text":f"Planos del archivo {place} ({path.parent.name}) ampliados para contrastar la coincidencia señalada."})
        with Image.open(path) as historical_sheet:
            historical_sheet.thumbnail((1440,1500))
            append_image(historical_sheet)
    boolean = {"type":"BOOLEAN"}
    string = {"type":"STRING"}
    row = {"id":string, "visible":boolean, "observacion":string}
    if karlo:
        row.update(lugar_visible=boolean, detalle_lugar=string)
    if experiments:
        row.update(demostracion_clara=boolean, evidencia_observada=string)
    if reactions:
        row["reaccion_posterior"] = boolean
        parts.append({"text":"En los planos que no tienen gesto de reacción previsto, indica reaccion_posterior=true."})
    fields = {"planos":{"type":"ARRAY","items":{"type":"OBJECT","properties":row,"required":list(row)}},
              "portada_legible":boolean, "motivo":string, "repeticiones":{"type":"ARRAY","items":string},
              "recomendacion":{"type":"STRING","enum":["conservar","ajustar"]}}
    if karlo:
        pair = {k:string for k in ("plano_actual","referencia","indicio_actual","indicio_archivo")}
        fields["evidencia_de_repeticion"] = {"type":"ARRAY","items":{"type":"OBJECT","properties":pair,"required":list(pair)}}
        parts.append({"text":"Por cada repetición da una fila de evidencia_de_repeticion con la acción o lugar "
                      "visible en el plano actual y en la referencia concreta. Si no encuentras coincidencias ambas listas van vacías."})
    if karlo:
        fields["apertura_con_accion"] = boolean
    if child:
        fields["comprension_infantil"] = _child_schema(expected)
    if meta.get("setting"):
        fields.update(escenario_reconocible=boolean, observacion_escenario=string)
    schema = {"type":"OBJECT","properties":fields,"required":list(fields)}
    body=json.dumps({"contents":[{"parts":parts}],"generationConfig":{
        "responseMimeType":"application/json","responseSchema":schema}}).encode()
    attempts = {}
    for model in ("gemini-3.5-flash","gemini-3.5-flash-lite","gemini-3.1-flash-lite",
                  "gemini-flash-lite-latest","gemini-flash-latest","gemini-2.5-flash","gemini-4-hydrogen"):
        req=urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"Content-Type":"application/json","x-goog-api-key":api_key},data=body)
        try:
            with urllib.request.urlopen(req,timeout=90) as resp:
                answer=json.load(resp)["candidates"][0]["content"]["parts"]
            review=json.loads("".join(p.get("text","") for p in answer if not p.get("thought")))
            if not isinstance(review,dict) or not complete(review):
                attempts[model] = "Respuesta incompleta o planos fuera de orden"
                continue
            if meta.get("setting"):
                review["escenarios_comparados"] = list(references)
            if expanded:
                review["referencias_ampliadas"] = list(expanded)
            if child:
                check = review["comprension_infantil"]
                issues = _child_issues(check, expected)
                # Una aprobación que cita el después antes del antes carece de evidencia válida.
                # Conservar cualquier objeción editorial real, aun si los planos están invertidos.
                if (expected.index(check["plano_pista"]) >= expected.index(check["plano_resultado"])
                        and not check["ajustes"] and all(check[key] for key in CHILD_CHECKS)
                        and approved({k: v for k, v in review.items() if k != "comprension_infantil"},
                                     require_location=karlo, require_experiment=bool(experiments))):
                    attempts[model] = "Dictamen favorable con referencias fuera de orden"
                    continue
                if issues:
                    review["motivo"] = " ".join(["Comprensión infantil.", *issues, review.get("motivo") or ""]).strip()
            if not approved(review, require_child=child):
                review["recomendacion"]="ajustar"
            review["modalidad"]="serie" if series else "noticia"
            review["modelo"]=model
            review["sha256_master"]=local["sha256_master"]
            review["sha256_portada"]=cover_hash
            review["firma_editorial"]=signature
            save_json(folder/"REVISION_VISUAL.json",review)
            ok = approved(review, require_child=child)
            if not ok:
                preserve_preview(folder)
            return ok
        except (OSError,ValueError,KeyError,IndexError,TypeError) as error:
            attempts[model] = f"HTTP {error.code}" if hasattr(error,"code") else type(error).__name__
    save_json(folder/"REVISION_VISUAL.json", {"estado":"pendiente de revisión",
              "motivo":"Servicio visual sin respuesta verificable","intentos":attempts,
              "sha256_master":local["sha256_master"],"referencias_ampliadas":list(expanded)})
    preserve_preview(folder)
    raise RuntimeError("No se pudo comprobar la revisión visual de cada plano.")
