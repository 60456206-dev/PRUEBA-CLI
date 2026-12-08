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


def contact_sheet(folder, beats, scenes=None, total_frames=None):
    tile_w, tile_h = 160, 284
    sheet = Image.new("RGB", (tile_w*9, ((len(beats)+2)//3)*(tile_h+20)), "#21252b")
    draw = ImageDraw.Draw(sheet)
    starts = [round(24 * beat["start_sec"]) for beat in beats]
    ends = [*starts[1:], total_frames if total_frames is not None else round(24 * beats[-1]["end_sec"])]
    for index, beat in enumerate(beats):
        x, y = index%3*tile_w*3, index//3*(tile_h+20)
        draw.text((x+3,y+2), beat["shot_id"],fill="white")
        cue = scenes[index].get("reactionAt") if scenes else None
        fractions = (0.10,0.52,0.90) if cue is None else (min(.10,cue/2), cue, cue+.12)
        for column, fraction in enumerate(fractions):
            # Los cortes del render son intervalos de fotogramas con el extremo final excluido.
            frame = starts[index] + round(fraction * (ends[index] - starts[index] - 1))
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


def approved(review):
    return (all(r.get("visible") is True for r in review["planos"]) and review.get("portada_legible") is True
            and review.get("repeticiones")==[] and review.get("recomendacion")=="conservar"
            and review.get("escenario_reconocible",True) is True
            and review.get("apertura_con_accion",True) is True
            and all(r.get("reaccion_posterior",True) is True for r in review["planos"]))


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


def verify(folder, meta, history=(), comparison_stills=()):
    beats = meta["beats"]
    expected = [b["shot_id"] for b in beats]
    plan_path = folder/PLAN
    scenes = read_json(plan_path)
    locations = [s.get("location", "") for s in scenes]
    local = inspect_master(folder, scenes, beats)
    save_json(folder/"REVISION_LOCAL.json",local)
    audit_path = folder/"REVISION_VISUAL.json"
    karlo = meta.get("presenter") == "Karlo" and bool(meta.get("serie"))
    if karlo and (not (meta.get("setting") or "").strip() or len(locations) != len(beats)
                  or not all(isinstance(place,str) and place.strip() for place in locations)):
        save_json(audit_path, {"recomendacion":"ajustar", "motivo":"Falta el escenario o el lugar de un plano.",
                               "sha256_master":local["sha256_master"]})
        preserve_preview(folder)
        return False
    reactions = [beat["shot_id"] for beat, scene in zip(beats, scenes) if scene.get("reactionAt") is not None]

    def complete(review):
        rows = review.get("planos")
        return (isinstance(rows, list) and all(isinstance(r, dict) and isinstance(r.get("visible"), bool) for r in rows)
                and [r.get("id") for r in rows] == expected
                and isinstance(review.get("portada_legible"), bool)
                and isinstance(review.get("repeticiones"), list)
                and all(isinstance(item, str) for item in review["repeticiones"])
                and review.get("recomendacion") in ("conservar", "ajustar")
                and (not karlo or isinstance(review.get("apertura_con_accion"), bool))
                and (not meta.get("setting") or (isinstance(review.get("escenario_reconocible"), bool)
                     and isinstance(review.get("observacion_escenario"), str)
                     and bool(review["observacion_escenario"].strip())))
                and all(isinstance(r.get("reaccion_posterior"), bool) for r in rows if r["id"] in reactions))
    references = setting_references(Path(__file__).resolve().parents[1]/"entregas", history, local["sha256_master"]) if meta.get("setting") else {}
    cover_bytes = (folder / "PORTADA_TIKTOK_916.jpg").read_bytes()
    cover_hash = hashlib.sha256(cover_bytes).hexdigest()
    signature_parts = [local["sha256_master"], digest(plan_path),
        cover_hash, [(b["shot_id"],b["text"],b["start_sec"],b["end_sec"]) for b in beats],
        [(s["id"],s.get("action","")) for s in meta.get("shots",[])],
        meta.get("setting",""), locations, [(place,digest(path)) for place,path in references.items()],
        karlo, "miga-editorial-6"]
    if comparison_stills:
        signature_parts.append([(p.name, digest(p)) for p in comparison_stills])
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
                contact_sheet(folder, beats, scenes, local.get("fotogramas"))
            if path != audit_path or review.get("sha256_portada") != cover_hash:
                # La firma editorial anterior ya incluía la huella de esta misma portada.
                review["sha256_portada"] = cover_hash
                save_json(audit_path,review)
            return approved(review)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        save_json(audit_path, {"estado": "pendiente de revisión", "motivo": "Falta GEMINI_API_KEY."})
        preserve_preview(folder)
        raise RuntimeError("Falta GEMINI_API_KEY para la revisión visual.")
    contact_sheet(folder, beats, scenes, local.get("fotogramas"))
    actions = {shot["id"]: shot.get("action", "") for shot in meta.get("shots", [])}
    prompt = ("Examina de izquierda a derecha los tres instantes de cada plano y la portada. "
              "Juzga por lo que aparece en pantalla si un espectador que ve el episodio una vez puede identificar "
              "qué cambia, qué lo provoca y cuál es el resultado. Comprueba que los subtítulos, el brillo del vidrio, "
              "las sombras, los movimientos secundarios y la cámara dejan ver la acción principal. "
              "Evalúa que el objeto principal sea "
              "reconocible, la imagen explique su frase, el personaje de bloques y su pasador turquesa "
              "aparezcan en la apertura, el vestuario cuadre con el episodio y no haya planos repetidos. "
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
    if karlo:
        parts.append({"text":"Devuelve apertura_con_accion (booleano). Karlo se presenta con el fenómeno "
                      "ya en cuadro y la primera acción del tema ocurre en ese mismo plano. Un saludo aislado falla."})
    if reactions:
        parts.append({"text":"En " + ", ".join(reactions) + " las tres muestras corresponden al inicio, al "
                      "resultado previsto y al gesto posterior. En cada una de esas filas devuelve "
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
        cover.thumbnail((810,1440))
        append_image(cover)
    if comparison_stills:
        parts.append({"text": "Las hojas siguientes amplían fotogramas decodificados en los mismos tiempos "
                      "de la revisión anterior (fila superior) y del máster actual (fila inferior). "
                      "Examina el contacto, el desplazamiento y el resultado en la fila inferior. "
                      "Valora la visibilidad de la acción también en el encuadre completo."})
        for path in comparison_stills:
            parts.append({"text": path.stem})
            with Image.open(path) as still:
                append_image(still)
    if references:
        parts.append({"text":"Estas son referencias visuales archivadas, algunas con el titular de portada. "
                      "Contrasta los lugares visibles con el nuevo vídeo. Registra en repeticiones cualquier "
                      "escenario equivalente. Compartir solo un instrumento o personaje es válido."})
        items = list(references.items())
        for start in range(0, len(items), 5):
            group = items[start:start+5]
            parts.append({"text":"De izquierda a derecha: "+json.dumps([place for place,_ in group],ensure_ascii=False)})
            strip = Image.new("RGB", (180*len(group),320))
            for i, (_, path) in enumerate(group):
                with Image.open(path) as still:
                    strip.paste(still.convert("RGB").resize((180,320)),(180*i,0))
            append_image(strip)
    boolean = {"type":"BOOLEAN"}
    string = {"type":"STRING"}
    row = {"id":string, "visible":boolean, "observacion":string}
    if reactions:
        row["reaccion_posterior"] = boolean
        parts.append({"text":"En los planos que no tienen gesto de reacción previsto, indica reaccion_posterior=true."})
    fields = {"planos":{"type":"ARRAY","items":{"type":"OBJECT","properties":row,"required":list(row)}},
              "portada_legible":boolean, "repeticiones":{"type":"ARRAY","items":string},
              "recomendacion":{"type":"STRING","enum":["conservar","ajustar"]}}
    if karlo:
        fields["apertura_con_accion"] = boolean
    if meta.get("setting"):
        fields.update(escenario_reconocible=boolean, observacion_escenario=string)
    schema = {"type":"OBJECT","properties":fields,"required":list(fields)}
    body=json.dumps({"contents":[{"parts":parts}],"generationConfig":{
        "responseMimeType":"application/json","responseSchema":schema}}).encode()
    attempts = {}
    for model in ("gemini-4-hydrogen","gemini-flash-lite-latest","gemini-3.5-flash","gemini-3.5-flash-lite"):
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
            if not approved(review):
                review["recomendacion"]="ajustar"
            review["modelo"]=model
            review["sha256_master"]=local["sha256_master"]
            review["sha256_portada"]=cover_hash
            review["firma_editorial"]=signature
            save_json(folder/"REVISION_VISUAL.json",review)
            ok = approved(review)
            if not ok:
                preserve_preview(folder)
            return ok
        except (OSError,ValueError,KeyError,IndexError,TypeError) as error:
            attempts[model] = f"HTTP {error.code}" if hasattr(error,"code") else type(error).__name__
    save_json(folder/"REVISION_VISUAL.json", {"estado":"pendiente de revisión",
              "motivo":"Servicio visual sin respuesta verificable","intentos":attempts})
    preserve_preview(folder)
    raise RuntimeError("No se pudo comprobar la revisión visual de cada plano.")
