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


def flow_video_duration(path: Path) -> float:
    """Mide la imagen decodificada de un plano Flow. Devuelve cero si el plano no es apto."""
    if not path.is_file():
        return 0.0
    try:
        probe = subprocess.run([
            "ffprobe", "-v", "error", "-err_detect", "explode", "-select_streams", "V:0",
            "-show_frames", "-show_entries",
            "stream=width,height,nb_frames:frame=best_effort_timestamp_time,duration_time,pkt_duration_time",
            "-of", "json", str(path),
        ], capture_output=True, check=True, timeout=30)
        if probe.stderr.strip():
            return 0.0
        data = json.loads(probe.stdout)
        stream = data["streams"][0]
        frames = data["frames"]
        if min(stream["width"], stream["height"]) <= 0 or len(frames) < 2:
            return 0.0
        if stream.get("nb_frames") not in (None, "N/A") and int(stream["nb_frames"]) != len(frames):
            return 0.0
        start = float(frames[0]["best_effort_timestamp_time"])
        end = float(frames[-1]["best_effort_timestamp_time"])
        last_duration = frames[-1].get("duration_time") or frames[-1].get("pkt_duration_time")
        duration = end - start + float(last_duration or 0)
        return duration if duration >= 1.5 else 0.0
    except (OSError, ValueError, IndexError, KeyError, subprocess.SubprocessError):
        return 0.0
