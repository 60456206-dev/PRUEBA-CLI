"""Despacha el primer pedido persistente al orquestador bajo su cerrojo habitual."""
import json
import os
from pathlib import Path
import re
import sys

from control_turno import state_directory


def next_command(folder):
    for path in sorted(folder.glob("*.json")):
        if path.is_symlink() or not re.fullmatch(r"\d+-[0-9a-f-]{36}", path.stem):
            continue
        try:
            job = json.loads(path.read_text())
        except FileNotFoundError:
            continue
        args = job["args"]
        if not isinstance(args, list) or not args or args[0] != "tools/ejecutar_todo.py":
            raise ValueError(f"Pedido inválido: {path.name}")
        return [sys.executable, "-u", str(Path(__file__).with_name("ejecutar_todo.py")),
                *args[1:], "--pedido", path.stem]
    return None


if __name__ == "__main__":
    command = next_command(state_directory() / "pedidos")
    if command:
        os.execv(sys.executable, command)
