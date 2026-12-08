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

from PIL import Image, ImageDraw

from visual_originality import MASTER, PLAN, digest, read_json, save_json
from revision_local_miga import inspect_master


def contact_sheet(folder, beats):
    tile_w, tile_h = 160, 284
    sheet = Image.new("RGB", (tile_w*9, ((len(beats)+2)//3)*(tile_h+20)), "#21252b")
    draw = ImageDraw.Draw(sheet)
    for index, beat in enumerate(beats):
        x, y = index%3*tile_w*3, index//3*(tile_h+20)
        draw.text((x+3,y+2), beat["shot_id"],fill="white")
        for column, fraction in enumerate((0.10,0.52,0.90)):
            time = beat["start_sec"] + fraction*(beat["end_sec"] - beat["start_sec"])
            pixels = subprocess.check_output(["ffmpeg","-nostdin","-v","error","-ss",str(time),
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
            and review.get("repeticiones")==[] and review.get("recomendacion")=="conservar")


def verify(folder, meta):
    beats = meta["beats"]
    expected = [b["shot_id"] for b in beats]
    plan_path = folder/PLAN
    local = inspect_master(folder, read_json(plan_path), beats)
    save_json(folder/"REVISION_LOCAL.json",local)
    audit_path = folder/"REVISION_VISUAL.json"
    signature = hashlib.sha256(json.dumps([local["sha256_master"], digest(plan_path),
        digest(folder/"PORTADA_TIKTOK_916.jpg"), [(b["shot_id"],b["text"],b["start_sec"],b["end_sec"]) for b in beats],
        [(s["id"],s.get("action","")) for s in meta.get("shots",[])], "miga-editorial-3"],ensure_ascii=False).encode()).hexdigest()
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
        if (isinstance(review,dict) and review.get("firma_editorial")==signature and
                isinstance(review.get("planos"),list) and
                all(isinstance(r,dict) for r in review["planos"]) and
                [r.get("id") for r in review["planos"]]==expected):
            if not (folder/"REVISION_PLANOS.jpg").exists():
                contact_sheet(folder,beats)
            if path!=audit_path:
                save_json(audit_path,review)
            return approved(review)
    contact_sheet(folder,beats)
    actions = {shot["id"]: shot.get("action", "") for shot in meta.get("shots", [])}
    prompt = ("Examina de izquierda a derecha los tres instantes de cada plano y la portada. "
              "Juzga por lo que aparece en pantalla si un espectador que ve el episodio una vez puede identificar "
              "qué cambia, qué lo provoca y cuál es el resultado. Comprueba que los subtítulos, el brillo del vidrio, "
              "las sombras, los movimientos secundarios y la cámara dejan ver la acción principal. "
              "Evalúa que el objeto principal sea "
              "reconocible, la imagen explique su frase, la presentadora de bloques y su pasador turquesa "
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
    def append_image(im):
        buf=io.BytesIO()
        im.convert("RGB").save(buf,format="JPEG",quality=89)
        parts.append({"inlineData":{"mimeType":"image/jpeg","data":base64.b64encode(buf.getvalue()).decode()}})

    with Image.open(folder/"REVISION_PLANOS.jpg") as sheet:
        # Dos filas por imagen, para que cada muestra llegue a la revisión al tamaño de exportación.
        for y in range(0,sheet.height,608):
            append_image(sheet.crop((0,y,sheet.width,min(y+608,sheet.height))))
    with Image.open(folder/"PORTADA_TIKTOK_916.jpg") as cover:
        cover.thumbnail((810,1440))
        append_image(cover)
    body=json.dumps({"contents":[{"parts":parts}],"generationConfig":{"responseMimeType":"application/json"}}).encode()
    for model in ("gemini-4-hydrogen","gemini-flash-lite-latest","gemini-3.5-flash"):
        req=urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"Content-Type":"application/json","x-goog-api-key":os.environ["GEMINI_API_KEY"]},data=body)
        try:
            with urllib.request.urlopen(req,timeout=90) as resp:
                answer=json.load(resp)["candidates"][0]["content"]["parts"]
            review=json.loads("".join(p.get("text","") for p in answer if not p.get("thought")))
            rows=review["planos"]
            if [r["id"] for r in rows] != expected:
                continue
            review["modelo"]=model
            review["sha256_master"]=local["sha256_master"]
            review["firma_editorial"]=signature
            save_json(folder/"REVISION_VISUAL.json",review)
            ok = approved(review)
            if not ok:
                preserve_preview(folder)
            return ok
        except (OSError,ValueError,KeyError,IndexError,TypeError):
            continue
    save_json(folder/"REVISION_VISUAL.json", {"estado":"pendiente de revisión", "motivo":"Servicio visual sin respuesta verificable"})
    preserve_preview(folder)
    raise RuntimeError("No se pudo comprobar la revisión visual de cada plano.")
