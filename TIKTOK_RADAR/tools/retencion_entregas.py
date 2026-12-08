"""Rota medios de distribución sin tocar las fuentes de los planos ni sus huellas."""
import argparse
import fcntl
import re
from pathlib import Path

from respaldo_masters import preserve_master, read_manifest
from visual_originality import MASTER, digest

ROOT = Path(__file__).resolve().parents[1]


def rotate(root, apply=False):
    registry = root / "historial_visual"
    deliveries = root / "entregas"
    backups = registry / "masters"
    if any(path.is_symlink() for path in (registry, deliveries, backups)):
        raise ValueError("Ruta enlazada en el archivo de másteres")
    registry.mkdir(exist_ok=True)
    with (registry / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        masters = [p for p in deliveries.glob("*/" + MASTER)
                   if re.match(r"^\d{4}-\d{2}-\d{2}_", p.parent.name)
                   and p.is_file() and not p.is_symlink() and not p.parent.is_symlink()]
        masters.sort(key=lambda p: (p.stat().st_mtime_ns,p.parent.name), reverse=True)
        if len(masters) <= 2:
            return []
        candidates = []
        for master in masters[2:]:
            folder = master.parent
            if (folder/"WHATSAPP_PENDIENTE").exists():
                continue
            outputs = [folder/"VIDEO_QC_SAFEZONE.mp4"]
            build = folder/"_build_nle"
            if build.is_dir() and not build.is_symlink():
                outputs.extend(build.glob("*.mp4"))
            outputs = [p for p in outputs if p.is_file() and not p.is_symlink()]
            if not outputs:
                continue
            sha = digest(master)
            entry = read_manifest(registry / (sha + ".json"))
            if entry["episode"] != folder.name or not entry.get("shots"):
                raise ValueError(f"Falta la huella visual de {folder.name}")
            backup = backups / (sha + ".mp4")
            if apply:
                preserve_master(registry, master, sha)
            elif backup.is_symlink() or (backup.exists() and (not backup.is_file() or digest(backup) != sha)):
                raise ValueError(f"Huella distinta en {backup}")
            elif not backup.exists():
                print(f"Respaldo previsto para {folder.name}")
            candidates.extend(outputs)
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
