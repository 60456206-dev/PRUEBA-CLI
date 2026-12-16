"""Despacha el primer pedido persistente al orquestador bajo su cerrojo habitual."""
import json
import os
from pathlib import Path
import re
import sys

from control_turno import state_directory


class OrderProgress:
    """Avance por elemento del lote. El registro sobrevive a la parada del proceso."""
    def __init__(self, claimed):
        self.path = claimed.with_suffix(".progreso")
        self.data = {"completed": [], "folder": None}

    def load(self):
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if (not isinstance(data, dict) or not isinstance(data.get("completed"), list)
                or "folder" not in data or not isinstance(data["folder"], (str, type(None)))
                or any(not isinstance(item, dict) or not isinstance(item.get("master"), str)
                       for item in data["completed"])):
            raise ValueError(f"Avance de pedido ilegible: {self.path.name}")
        self.data = data

    def save(self):
        from reintento_diseno import save
        save(self.path, self.data)

    def waiting_for_design(self):
        from reintento_diseno import due, DELAYS, MARKER, read_retry
        folder = self.data.get("folder")
        if not folder:
            return False
        marker = Path(folder) / MARKER
        if not marker.is_file():
            return False
        record = read_retry(Path(folder))
        return (record.get("pedido") == self.path.stem and record["intentos"] < len(DELAYS)
                and not due(Path(folder), record))

    def remember(self, folder):
        self.data["folder"] = str(folder.resolve())
        self.save()

    def complete(self, master):
        receipt = master.parent / "WHATSAPP_RECIBO.json"
        record = {"master": str(master.resolve())}
        if receipt.is_file():
            record["receipt"] = json.loads(receipt.read_text(encoding="utf-8"))
        self.data["completed"].append(record)
        self.data["folder"] = None
        self.save()


def _read_command(path):
    from ejecutar_todo import parse_production_args

    job = json.loads(path.read_text(encoding="utf-8"))
    args = job.get("args") if isinstance(job, dict) else None
    if (not isinstance(args, list) or not args or args[0] != "tools/ejecutar_todo.py"
            or not all(isinstance(arg, str) and "\0" not in arg for arg in args)
            or (job.get("targetChat") is not None and not isinstance(job["targetChat"], str))):
        raise ValueError("Formato de pedido inválido")
    try:
        parsed = parse_production_args(args[1:])
    except SystemExit as error:
        raise ValueError("Opciones del pedido inválidas") from error
    if parsed.pedido or parsed.no_lock or parsed.retomar_diseno:
        raise ValueError("Opciones de control no válidas en la cola")
    return args


def _set_aside(path):
    """Retirar un pedido ilegible sin tocar el de un trabajador activo."""
    from ejecutar_todo import ProductionBusyError, acquire_production_lock
    from whatsapp_monitor import write_production_status

    try:
        with acquire_production_lock():
            try:
                _read_command(path)
            except FileNotFoundError:
                return
            except ValueError as error:
                dest = path.with_suffix(".revision")
                if dest.exists():
                    from uuid import uuid4
                    dest = path.with_name(f"{path.stem}-{uuid4().hex}.revision")
                try:
                    path.rename(dest)
                except FileNotFoundError:
                    return  # La cancelación pudo retirar el pedido al mismo tiempo.
                reason = f"El pedido {path.stem} requiere revisión en {dest.name}: {error}"
                print(reason, file=sys.stderr)
                write_production_status({"state": "failed", "phase": "Revisión del pedido",
                                         "last_error": reason})
    except ProductionBusyError:
        return


def next_command(folder):
    for path in sorted((*folder.glob("*.en-curso"), *folder.glob("*.json"))):
        if path.is_symlink() or not re.fullmatch(r"\d+-[0-9a-f-]{36}", path.stem):
            continue
        try:
            args = _read_command(path)
        except FileNotFoundError:
            continue
        except ValueError:
            _set_aside(path)
            continue
        if path.suffix == ".en-curso" and not path.with_suffix(".cancelacion").exists():
            progress = OrderProgress(path)
            try:
                progress.load()
                if progress.waiting_for_design():
                    continue
            except (FileNotFoundError, ValueError, KeyError, TypeError):
                # El trabajador concilia el pedido bajo el cerrojo antes de proceder.
                pass
        return [sys.executable, "-u", str(Path(__file__).with_name("ejecutar_todo.py")),
                *args[1:], "--pedido", path.stem]
    return None


if __name__ == "__main__":
    command = next_command(state_directory() / "pedidos")
    if command:
        os.execv(sys.executable, command)
