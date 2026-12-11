"""Control local del proceso que posee el cerrojo de esta instalación de Radar."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import signal
import socket
import stat
from threading import Event, Thread


def state_directory():
    root = Path(__file__).resolve().parents[1]
    key = hashlib.sha256(os.fsencode(root)).hexdigest()[:12]
    return Path(os.environ.get("TIKTOK_RADAR_STATE_DIR") or
                Path.home() / ".local" / "state" / "tiktok-radar" / key)


@contextmanager
def active_turn(job_id=None):
    # Se entra bajo el cerrojo de producción. El turno crea su propio grupo antes
    # de iniciar FFmpeg, Chromium u otros procesos que deban detenerse con él.
    if os.getpgrp() != os.getpid():
        os.setpgid(0, 0)
    directory = state_directory()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    address = directory / "turno.sock"
    if address.exists() or address.is_symlink():
        if not stat.S_ISSOCK(address.lstat().st_mode):
            raise RuntimeError(f"La ruta de control está ocupada: {address}")
        address.unlink()
    closed = Event()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
        # Linux limita la longitud del nombre de sockaddr_un, también en los checkouts largos.
        dirfd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            server.bind(f"/proc/self/fd/{dirfd}/turno.sock")
        finally:
            os.close(dirfd)
        try:
            address.chmod(0o600)
            server.listen(4)
            server.settimeout(0.25)

            def listen():
                while not closed.is_set():
                    try:
                        conn, _ = server.accept()
                    except TimeoutError:
                        continue
                    with conn:
                        try:
                            conn.settimeout(1)
                            with conn.makefile("rb") as stream:
                                command = stream.readline(24)
                            if command == b"parar\n" and not closed.is_set():
                                from whatsapp_monitor import write_production_status
                                write_production_status({"state": "cancelled", "phase": "Turno detenido a petición del usuario",
                                                         "last_error": "Parada solicitada"})
                                if job_id:
                                    running = directory / "pedidos" / (job_id + ".en-curso")
                                    if running.exists():
                                        running.rename(running.with_suffix(".cancelado"))
                                try:
                                    conn.sendall(b"deteniendo\n")
                                except OSError:
                                    pass
                                os.killpg(os.getpid(), signal.SIGTERM)
                            elif command == b"estado\n":
                                conn.sendall(b"activo\n")
                        except OSError:
                            continue

            watcher = Thread(target=listen, daemon=True)
            watcher.start()
            try:
                yield
            finally:
                closed.set()
                watcher.join()
        finally:
            address.unlink(missing_ok=True)
