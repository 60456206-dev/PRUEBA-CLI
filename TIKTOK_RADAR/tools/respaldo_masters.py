"""Conserva los másteres certificados y coteja las entregas con su historial."""
import argparse
import fcntl
import os
import re
import shutil
import tempfile
from pathlib import Path

from visual_originality import MASTER, digest, read_json


def copy_verified(source, destination, sha):
    """Publica una copia completa y comprobada sin reemplazar un archivo existente."""
    if destination.is_symlink() or not source.is_file() or source.is_symlink():
        raise ValueError(f"Ruta de máster inválida: {source} → {destination}")
    if destination.exists():
        if not destination.is_file() or digest(destination) != sha:
            raise ValueError(f"Huella distinta en {destination}")
        if digest(source) != sha:
            raise ValueError(f"Huella distinta en {source}")
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent) as tmp:
        with source.open("rb") as stream:
            shutil.copyfileobj(stream, tmp)
            source_stat = os.fstat(stream.fileno())
        tmp.flush()
        # El bot usa el mtime para elegir la última entrega. Una recuperación conserva su orden.
        os.utime(tmp.name, ns=(source_stat.st_atime_ns, source_stat.st_mtime_ns))
        os.fsync(tmp.fileno())
        if digest(Path(tmp.name)) != sha:
            raise ValueError(f"El contenido de {source} difiere de su huella archivada")
        try:
            os.link(tmp.name, destination)
        except FileExistsError:
            if destination.is_symlink() or not destination.is_file() or digest(destination) != sha:
                raise ValueError(f"Conflicto al guardar {destination}")


def preserve_master(registry, master, sha):
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError("Huella de máster inválida")
    backups = registry / "masters"
    if registry.is_symlink() or backups.is_symlink():
        raise ValueError(f"Directorio de respaldo enlazado en {registry}")
    copy_verified(master, backups / (sha + ".mp4"), sha)


def read_manifest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Falta la huella visual en {path}")
    entry = read_json(path)
    sha = path.stem
    episode = entry.get("episode") if isinstance(entry, dict) else None
    if (not isinstance(episode, str) or not episode or episode.startswith(".")
            or Path(episode).name != episode or not re.fullmatch(r"[0-9a-f]{64}", sha)
            or entry.get("sha256") != sha):
        raise ValueError(f"Huella o episodio inválido en {path}")
    return entry


def audit(root, complete=False):
    registry = root / "historial_visual"
    deliveries = root / "entregas"
    backups = registry / "masters"
    if any(p.is_symlink() for p in (registry, deliveries, backups)):
        raise ValueError("Ruta enlazada en el archivo de másteres")
    entries = sorted(registry.glob("*.json"))
    verified = 0
    episode_hashes = {}
    registered_hashes = set()
    for path in entries:
        try:
            entry = read_manifest(path)
            sha, episode = entry["sha256"], entry["episode"]
            episode_hashes.setdefault(episode, []).append(sha)
            registered_hashes.add(sha)
        except (ValueError, OSError) as error:
            print(f"Pendiente {path.name} · {error}")
    for episode, hashes in episode_hashes.items():
        if len(hashes) != 1:
            print(f"Pendiente {episode} · hay varias huellas para la misma entrega: {', '.join(hashes)}")
            continue
        sha = hashes[0]
        try:
            master = deliveries / episode / MASTER
            backup = backups / (sha + ".mp4")
            if any(p.is_symlink() for p in (master.parent, master, backup)):
                raise ValueError(f"Ruta de máster enlazada en {episode}")
            if complete and not master.exists() and backup.is_file():
                copy_verified(backup, master, sha)
                print(f"Restaurado {episode}")
            if not master.is_file() or digest(master) != sha:
                print(f"Pendiente {episode} · {sha} · máster ausente o distinto")
                continue
            if complete and not backup.exists():
                preserve_master(registry, master, sha)
            if not backup.is_file() or digest(backup) != sha:
                print(f"Pendiente {episode} · {sha} · respaldo ausente o distinto")
                continue
            verified += 1
        except (ValueError, OSError) as error:
            print(f"Pendiente {episode} · {sha} · {error}")
    unregistered = [
        master for master in sorted(deliveries.glob("*/" + MASTER))
        if not master.parent.name.startswith(".") and master.parent.name not in episode_hashes
    ]
    unregistered.extend(p for p in sorted(backups.glob("*.mp4")) if p.stem not in registered_hashes)
    for orphan in unregistered:
        print(f"Sin huella archivada · {orphan.relative_to(root)}")
    print(f"{verified}/{len(entries)} másteres con original y respaldo verificados")
    return verified == len(entries) and not unregistered


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--completar", action="store_true",
                        help="Respaldar originales verificados y restaurar archivos ausentes desde su respaldo")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    registry = root / "historial_visual"
    if registry.is_symlink():
        raise ValueError("Directorio de respaldo enlazado")
    registry.mkdir(exist_ok=True)
    with (registry / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX if args.completar else fcntl.LOCK_SH)
        raise SystemExit(0 if audit(root, args.completar) else 1)
