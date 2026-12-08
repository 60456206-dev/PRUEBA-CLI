"""Comparación de la toma y los indicadores en los dos másteres de la carta de Smith."""
import io
import subprocess

from PIL import Image, ImageDraw, ImageFont


def compare_frames(parent, master, directory):
    samples = [
        ("SH01", (.05, 2.0, 3.9, 6.7)),
        ("SH11", (75.0, 77.3, 79.6, 81.7)),
    ]
    evidence = []
    font = ImageFont.truetype("DejaVuSans.ttf", 18)
    for shot, times in samples:
        sheet = Image.new("RGB", (4 * 410, 2 * 406), "#26313c")
        labels = ImageDraw.Draw(sheet)
        for row, (version, video) in enumerate((("R3", parent), ("R4", master))):
            for col, time in enumerate(times):
                data = subprocess.check_output([
                    "ffmpeg", "-nostdin", "-v", "error", "-ss", str(time), "-i", str(video),
                    "-frames:v", "1", "-vf", "scale=410:730,crop=410:376:0:148",
                    "-f", "mjpeg", "-threads", "1", "-",
                ])
                x, y = 410 * col, 406 * row
                labels.text((x + 7, y + 3), f"{shot}  ·  {version}  ·  {time:.2f} s", font=font, fill="white")
                with Image.open(io.BytesIO(data)) as still:
                    sheet.paste(still, (x, y + 30))
        path = directory / f"CONTINUIDAD_{shot}.jpg"
        sheet.save(path, quality=94)
        evidence.append(path)
    return evidence


def describe_actions(scenes):
    scenes[0]["strategy"] = (
        "En la azotea, Miga señala la toma. El collar marfil de la clavija avanza hasta el puerto "
        "y el disco rojo del piloto aumenta de tamaño. El enchufe se mueve en la maqueta."
    )
    scenes[-1]["strategy"] = (
        "En la terraza, Miga observa dos indicadores. En el disco izquierdo la punta ámbar gira "
        "alrededor del eje turquesa a distancia fija. En el derecho el marcador rojo se desliza "
        "desde la derecha por la guía hasta cubrir el centro turquesa."
    )
