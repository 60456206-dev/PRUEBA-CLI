"""Alineación de los textos publicados con el guion y los tiempos de locución."""
import json
import math
import re
import unicodedata
from pathlib import Path


def normalized(word):
    return re.sub(r"[^\w]", "", unicodedata.normalize("NFKC", word).casefold())


def script_spans(script, rows, duration):
    """Devuelve cortes del guion original para marcas de palabra, oración o subtítulo."""
    words = script.split()
    cursor = 0
    previous = 0.0
    spans = []
    for row in rows:
        start, end = float(row["start"]), float(row["end"])
        if not (math.isfinite(start) and math.isfinite(end)
                and previous - .001 <= start < end <= duration + .05 and start >= 0):
            raise ValueError(f"Tiempo de subtítulo inválido en {row.get('text', '')!r}: {start}–{end} s.")
        tokens = row["text"].split()
        selected = words[cursor:cursor + len(tokens)]
        if not tokens or list(map(normalized, selected)) != list(map(normalized, tokens)):
            raise ValueError(f"Texto distinto del guion cerca de la palabra {cursor + 1}: {' '.join(selected)!r}.")
        spans.append((start, min(end, duration), selected))
        previous = end
        cursor += len(tokens)
    if cursor < len(words) or not spans:
        raise ValueError(f"Faltan subtítulos desde la palabra {cursor + 1}: {' '.join(words[cursor:cursor + 4])!r}.")
    return spans


def read_marks(script, duration, word_file, sentence_file):
    """Prioriza marcas individuales y recupera una cobertura parcial con oraciones completas."""
    reason = None
    for path in (word_file, sentence_file):
        if path and Path(path).is_file():
            try:
                rows = json.loads(Path(path).read_text(encoding="utf-8"))
                return script_spans(script, rows, duration), None
            except (OSError, KeyError, ValueError, TypeError) as err:
                reason = str(err)
    return [], reason


def distribute_words(words, start, end):
    weights = [max(1, len(word)) for word in words]
    unit = (end - start) / sum(weights)
    cursor = start
    result = []
    for word, weight in zip(words, weights):
        stop = cursor + unit * weight
        result.append({"text": word, "start": cursor, "end": stop})
        cursor = stop
    return result


def _seconds(timestamp):
    h, m, s = timestamp.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def rendered_captions(ass_file, metadata, duration):
    """Lee la representación entregada al renderizador, incluidos los resaltados sucesivos ASS."""
    script = metadata.get("script", "")
    rows = []
    if metadata.get("render_engine") == "remotion_master_v1":
        previous = 0.
        for burst in metadata.get("caption_bursts", []):
            start, end = burst["startSec"], burst["endSec"]
            if not (previous <= start < end <= duration + .05):
                raise ValueError("Tiempos de ráfaga Remotion fuera de orden o de la duración del máster.")
            previous = end
            for token in burst["words"]:
                if not (start - .001 <= token["startSec"] < token["endSec"] <= end + .001):
                    raise ValueError(f"Palabra fuera de la ráfaga Remotion: {token['text']}.")
                rows.append({"start": token["startSec"], "end": token["endSec"], "text": token["text"]})
    else:
        for line in ass_file.read_text(encoding="utf-8-sig").splitlines():
            if not line.startswith("Dialogue:"):
                continue
            fields = line.split(",", 9)
            if fields[3].casefold() == "hookpill":
                continue
            text = re.sub(r"\{[^}]*\}", "", fields[9]).replace(r"\N", " ").replace(r"\n", " ").replace(r"\h", " ")
            rows.append({"start": _seconds(fields[1]), "end": _seconds(fields[2]), "text": text})
    # Un resaltado por palabra en ASS puede repetir un mismo grupo durante intervalos contiguos.
    # Una frase realmente repetida se conserva si el guion la vuelve a pedir.
    expected = list(map(normalized, script.split()))
    cursor = 0
    captions = []
    for row in rows:
        tokens = list(map(normalized, row["text"].split()))
        if (captions and metadata.get("render_engine") != "remotion_master_v1"
                and row["text"] == captions[-1]["text"] and abs(row["start"] - captions[-1]["end"]) <= .02
                and expected[cursor:cursor + len(tokens)] != tokens and row["end"] > row["start"]):
            captions[-1]["end"] = row["end"]
        else:
            captions.append(row)
            cursor += len(tokens)
    spans = script_spans(script, captions, duration)
    # Marcas exactas y ASS redondeado a centésimas admiten una tolerancia de dos fotogramas.
    word_file = ass_file.with_name("WORD_BOUNDARIES.json")
    sentence_file = ass_file.with_name("SENTENCE_BOUNDARIES.json")
    marks, _ = read_marks(script, duration, word_file, sentence_file)
    if marks:
        words = [word for start, end, group in marks for word in distribute_words(group, start, end)]
        cursor = 0
        for start, end, group in spans:
            first = words[cursor]
            cursor += len(group)
            if max(abs(first["start"] - start), abs(words[cursor-1]["end"] - end)) > .09:
                raise ValueError(f"Subtítulo desincronizado en {' '.join(group)!r} a {start:.2f} s.")
    return len(spans)
