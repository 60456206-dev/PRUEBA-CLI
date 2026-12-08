"""Duración que utilizan la locución y el montaje para fijar los cortes."""
import json
import subprocess
from pathlib import Path


def probe_duration(path: Path) -> float:
    path = Path(path)
    if path.suffix.lower() == ".mp3":
        # Algunas versiones de FFprobe incluyen el relleno del codificador en format.duration.
        result = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "a:0",
            "-show_entries", "stream=sample_rate:frame=nb_samples", "-of", "json", str(path),
        ]))
        samples = sum(frame["nb_samples"] for frame in result.get("frames", []))
        if not samples:
            raise ValueError(f"La pista MP3 carece de muestras de audio: {path.name}")
        return samples / int(result["streams"][0]["sample_rate"])

    return float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ]))
