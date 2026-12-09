"""Carga ligera e idempotente de variables desde ~/.api_keys.env y .env sin pisar os.environ existente."""

import os
from pathlib import Path


def load_radar_env() -> None:
    root_dir = Path(__file__).resolve().parent.parent
    candidates = (
        Path.home() / ".api_keys.env",
        root_dir / ".env",
        root_dir.parent / ".env",
    )
    for env_path in candidates:
        try:
            if not env_path.is_file():
                continue
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("export "):
                    line = line[7:].strip()
                if "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                if key:
                    os.environ.setdefault(key, val.strip().strip('"').strip("'"))
        except OSError:
            continue
