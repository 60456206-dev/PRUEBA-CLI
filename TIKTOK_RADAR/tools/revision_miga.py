"""Compara dos muestras de cada plano final con la frase que se escucha."""
import base64
import io
import json
import os
import subprocess
import shutil
import tempfile
import urllib.request

from PIL import Image, ImageDraw

from visual_originality import MASTER, read_json, save_json


def contact_sheet(folder, beats):
    tile_w, tile_h = 144, 256
    sheet = Image.new("RGB", (tile_w*8, ((len(beats)+3)//4)*(tile_h+20)), "#21252b")
    draw = ImageDraw.Draw(sheet)
    for index, beat in enumerate(beats):
        x, y = index%4*tile_w*2, index//4*(tile_h+20)
        draw.text((x+3,y+2), beat["shot_id"],fill="white")
        for column, fraction in enumerate((0.23,0.77)):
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


def verify(folder, meta):
    beats = meta["beats"]
    contact_sheet(folder,beats)
    expected = [b["shot_id"] for b in beats]
    prompt = ("Examina las dos muestras de cada plano y la portada. Evalúa que el objeto principal sea "
              "reconocible, la imagen explique su frase, la presentadora de bloques y su pasador turquesa "
              "aparezcan en la apertura, el vestuario cuadre con el episodio y no haya planos repetidos. "
              "Una metáfora visual clara es válida. Da observaciones concretas. "
              'Devuelve JSON {"planos":[{"id":"SH01","visible":true,"observacion":"..."}],'
              '"portada_legible":true,"repeticiones":[],"recomendacion":"conservar|ajustar"}. '
              +json.dumps([(b["shot_id"],b["text"]) for b in beats],ensure_ascii=False))
    parts = [{"text":prompt}]
    for name in ("REVISION_PLANOS.jpg","PORTADA_TIKTOK_916.jpg"):
        with Image.open(folder/name) as im:
            im.thumbnail((1200,1600))
            buf=io.BytesIO()
            im.convert("RGB").save(buf,format="JPEG",quality=86)
        parts.append({"inlineData":{"mimeType":"image/jpeg","data":base64.b64encode(buf.getvalue()).decode()}})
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
            save_json(folder/"REVISION_VISUAL.json",review)
            ok = (all(r.get("visible") is True for r in rows) and review.get("portada_legible") is True
                    and review.get("repeticiones")==[] and review.get("recomendacion")=="conservar")
            if not ok:
                preserve_preview(folder)
            return ok
        except (OSError,ValueError,KeyError,IndexError,TypeError):
            continue
    save_json(folder/"REVISION_VISUAL.json", {"estado":"pendiente de revisión", "motivo":"Servicio visual sin respuesta verificable"})
    preserve_preview(folder)
    raise RuntimeError("No se pudo comprobar la revisión visual de cada plano.")
