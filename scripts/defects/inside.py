"""Runs inside the closed space (``sandbox.py``), with Python's own library only.

``--relay PORT=SOCKET`` listens on the space's loopback and passes each
connection to a socket file. ``--postgres DATA`` first makes and starts a
PostgreSQL of its own on port 5432, then applies the migrations of the code it
stands in. What follows ``--`` then takes this process's place as its child.
"""

import glob
import os
import socket
import subprocess
import sys
import threading
import time


def _pass(a, b):
    try:
        while True:
            data = a.recv(65536)
            if not data:
                break
            b.sendall(data)
    except OSError:
        pass
    finally:
        for s in (a, b):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def relay(port, path):
    here = socket.create_server(("127.0.0.1", port), backlog=128)

    def serve():
        while True:
            conn, _ = here.accept()
            far = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                far.connect(path)
            except OSError:
                conn.close()
                continue
            threading.Thread(target=_pass, args=(conn, far), daemon=True).start()
            threading.Thread(target=_pass, args=(far, conn), daemon=True).start()

    threading.Thread(target=serve, daemon=True).start()


def postgres(data):
    found = sorted(glob.glob("/usr/lib/postgresql/*/bin")) or sorted(glob.glob(os.environ.get("DEFECTS_POSTGRES", "-")))
    if not found:
        sys.exit("No PostgreSQL is installed on this computer (/usr/lib/postgresql/<version>/bin).")
    bin_ = found[-1]
    subprocess.run([bin_ + "/initdb", "-D", data, "-U", "cbm", "--auth=trust", "--encoding=UTF8", "--locale=C.UTF-8", "--no-sync"],
                   check=True, stdout=subprocess.DEVNULL)
    subprocess.Popen([bin_ + "/postgres", "-D", data, "-h", "127.0.0.1", "-p", "5432", "-k", data, "-c", "fsync=off"])
    for _ in range(120):
        if subprocess.run([bin_ + "/pg_isready", "-h", "127.0.0.1", "-U", "cbm"], stdout=subprocess.DEVNULL).returncode == 0:
            break
        time.sleep(0.25)
    subprocess.run([bin_ + "/createdb", "-h", "127.0.0.1", "-U", "cbm", "cbm"], check=True)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)


def main(argv):
    at = argv.index("--")
    for a in argv[:at]:
        what, _, rest = a.partition("=")
        if what == "--relay":
            port, _, path = rest.partition(":")
            relay(int(port), path)
        elif what == "--postgres":
            postgres(rest)
    sys.exit(subprocess.run(argv[at + 1:]).returncode)


if __name__ == "__main__":
    main(sys.argv[1:])
