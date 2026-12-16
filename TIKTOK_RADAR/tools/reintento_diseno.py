"""Reanuda un diseño inconcluso usando la voz y el progreso de su propia entrega."""
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import time

from visual_originality import MASTER, digest

MARKER = "REINTENTO_DISENO.json"
DELAYS = (15 * 60, 60 * 60)


class SceneDesignError(RuntimeError):
    """Se agotaron los intentos de diseñar una escena o su desglose."""


def save(path, record):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            json.dump(record, out, ensure_ascii=False)
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def identity(folder):
    meta = json.loads((folder / "metadata.json").read_text())
    audio = folder / (meta.get("audio_file") or "LOCUCION_NOTICIERO_62S.mp3")
    if audio.parent != folder or audio.is_symlink() or not meta.get("serie"):
        raise ValueError("La ficha de reintento requiere la locución de esta serie")
    return {"episodio": folder.name, "serie": meta["serie"], "voz": digest(audio),
            "guion": hashlib.sha256(meta["script"].encode()).hexdigest()}


def schedule(folder, error, send, *, pedido=None):
    path = folder / MARKER
    if (folder / MASTER).exists() or path.exists():
        return
    save(path, {**identity(folder), "enviar": send, "pedido": pedido, "intentos": 0,
                "desde": time.time() + DELAYS[0], "motivo": str(error)})


def read_retry(folder):
    record = json.loads((folder / MARKER).read_text())
    if (not isinstance(record, dict) or type(record.get("enviar")) is not bool
            or type(record.get("intentos")) is not int or not 0 <= record["intentos"] <= len(DELAYS)
            or type(record.get("desde")) not in (int, float) or not math.isfinite(record["desde"])):
        raise ValueError(f"Ficha de reintento inválida en {folder.name}")
    return record


def claim(folder, *, omit_delivery=False):
    # El proceso maestro ya posee el cerrojo compartido por cron, CLI y WhatsApp.
    path = folder / MARKER
    if not path.is_file():
        return None
    record = read_retry(folder)
    if omit_delivery and record["enviar"]:
        record["enviar"] = False
        save(path, record)
    count = record["intentos"]
    has_master = (folder / MASTER).is_file()
    if not has_master and (count >= len(DELAYS) or record["desde"] > time.time()):
        return None
    if any(record.get(k) != v for k, v in identity(folder).items()):
        path.rename(path.with_suffix(".revision"))
        raise ValueError("Cambió la identidad del episodio pendiente de diseño")
    if has_master:
        return record
    record.update(intentos=count + 1, desde=time.time() + DELAYS[-1])
    save(path, record)
    return record


def due(folder, record=None):
    if record is None:
        record = read_retry(folder)
    return (folder / MASTER).is_file() or (record["intentos"] < len(DELAYS) and record["desde"] <= time.time())
