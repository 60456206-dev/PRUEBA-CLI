"""Verifica Google Scholar en AWS y guarda una credencial únicamente si funciona."""
import argparse
import getpass
import os
import sys
import tempfile

from scholar_researcher import SCHOLAR_KEY_PATH, search_serpapi_google_scholar


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--configurar", action="store_true", help="Leer la clave en una terminal privada")
    args = parser.parse_args()
    if args.configurar and not sys.stdin.isatty():
        parser.error("Abre una sesión SSH interactiva para introducir la clave.")
    key = getpass.getpass("Clave privada de SerpApi (oculta): ") if args.configurar else None
    status = []
    papers = search_serpapi_google_scholar("Braess paradox", limit=2, key=key, status=status)
    if not papers or not any(p.get("title") and p.get("url") for p in papers):
        print("Google Scholar pendiente · " + ", ".join(status))
        return 1
    if args.configurar:
        SCHOLAR_KEY_PATH.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.NamedTemporaryFile(mode="w", dir=SCHOLAR_KEY_PATH.parent, delete=False) as temp:
            temp.write(key.strip() + "\n")
        try:
            os.replace(temp.name, SCHOLAR_KEY_PATH)
        finally:
            if os.path.exists(temp.name):
                os.unlink(temp.name)
    print("Google Scholar conectado · " + papers[0]["title"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
