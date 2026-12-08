"""Rota medios de distribución sin tocar las fuentes de los planos ni sus huellas."""
import argparse
import fcntl
import re
from pathlib import Path

from visual_originality import MASTER, digest, load_history, read_json

ROOT = Path(__file__).resolve().parents[1]


def rotate(root, apply=False):
    registry = root / "historial_visual"
    registry.mkdir(exist_ok=True)
    with (registry / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        masters = [p for p in (root/"entregas").glob("*/" + MASTER)
                   if re.match(r"^\d{4}-\d{2}-\d{2}_", p.parent.name)
                   and p.is_file() and not p.is_symlink() and not p.parent.is_symlink()]
        masters.sort(key=lambda p: (p.stat().st_mtime_ns,p.parent.name), reverse=True)
        if len(masters) <= 2:
            return []
        # Archivar antes de retirar un solo byte. El historial sigue disponible al director.
        history = {e["sha256"]: e for e in load_history(root)}
        candidates = []
        for master in masters[2:]:
            folder = master.parent
            if (folder/"WHATSAPP_PENDIENTE").exists():
                continue
            entry = history.get(digest(master), {})
            if not entry.get("shots"):
                raise ValueError(f"Falta la huella visual de {folder.name}")
            outputs = [folder/"VIDEO_QC_SAFEZONE.mp4"]
            build = folder/"_build_nle"
            if build.is_dir() and not build.is_symlink():
                outputs.extend(build.glob("*.mp4"))
            # El máster al final permite reanudar si la limpieza se interrumpe.
            outputs.append(master)
            candidates.extend(p for p in outputs if p.is_file() and not p.is_symlink())
        size = sum(p.stat().st_size for p in candidates)
        print(f"{len(candidates)} archivos, {size/1024**2:.1f} MiB. Recientes: " +
              ", ".join(p.parent.name for p in masters[:2]))
        for path in candidates:
            print(("Retirando " if apply else "Previsto ") + str(path.relative_to(root)))
            if apply:
                path.unlink()
        return candidates


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aplicar", action="store_true")
    args = parser.parse_args()
    rotate(ROOT,args.aplicar)
