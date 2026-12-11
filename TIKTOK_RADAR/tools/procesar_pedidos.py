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
        from reintento_diseno import due, DELAYS, MARKER
        folder = self.data.get("folder")
        if not folder:
            return False
        marker = Path(folder) / MARKER
        if not marker.is_file():
            return False
        record = json.loads(marker.read_text())
        if not isinstance(record, dict):
            raise ValueError(f"Reintento de diseño ilegible: {marker}")
        return record.get("pedido") == self.path.stem and record["intentos"] < len(DELAYS) and not due(Path(folder))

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


def next_command(folder):
    for path in sorted((*folder.glob("*.en-curso"), *folder.glob("*.json"))):
        if path.is_symlink() or not re.fullmatch(r"\d+-[0-9a-f-]{36}", path.stem):
            continue
        try:
            job = json.loads(path.read_text())
        except FileNotFoundError:
            continue
        args = job["args"]
        if not isinstance(args, list) or not args or args[0] != "tools/ejecutar_todo.py":
            raise ValueError(f"Pedido inválido: {path.name}")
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
