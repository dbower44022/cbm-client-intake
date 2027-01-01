"""The closed space everything runs in that the program did not write itself:
the application at any version, a repair Claude wrote, its tests, and the
browser. It is made by bubblewrap (``bwrap``).

Inside there is **no network** but the space's own loopback, no home folder, no
environment variable but those named, no process of the computer, and no file
but those bound here, each of them read-only unless it is named in
``writable``. A code tree is never writable from inside: a program that could
change its ``.git`` could make the program's own git run something.

Two things pass the wall, each a socket file in one shared folder: the gate to
the Association's CRM (``crm_gate.py``) and the local copy's own page.

There is no way to run without it: :func:`check` refuses first.
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path
from typing import Mapping, Sequence

REPO = Path(__file__).resolve().parents[2]
INSIDE = Path(__file__).resolve().with_name("inside.py")
#: What programs need of the computer's own files. Never /etc whole.
_SYSTEM = ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/lib32", "/etc/alternatives", "/etc/fonts", "/etc/ld.so.cache",
           "/etc/ld.so.conf", "/etc/ld.so.conf.d", "/etc/localtime", "/etc/nsswitch.conf", "/etc/passwd", "/etc/group",
           "/etc/ssl/certs", "/etc/ssl/openssl.cnf", "/etc/postgresql-common")


class NoSandbox(Exception):
    """The closed space cannot be made on this computer."""


def browsers() -> Path:
    """Where Playwright keeps its Chromium."""
    return Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or Path.home() / ".cache" / "ms-playwright")


def python() -> Path:
    """The program's own Python environment, used for every version of the code."""
    return Path(sys.prefix) / "bin" / "python"


def command(args: Sequence[str], *, cwd: Path, env: Mapping[str, str], readable: Sequence[Path] = (),
            writable: Sequence[Path] = ()) -> list[str]:
    """The whole command line for ``args`` in a closed space."""
    out = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--cap-drop", "ALL",
           "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/dev/shm", "--dir", "/tmp/home"]
    for p in _SYSTEM:
        if os.path.islink(p):
            out += ["--symlink", os.readlink(p), p]
        elif os.path.exists(p):
            out += ["--ro-bind", p, p]
    # The environment's python is a link to the installed one, perhaps through another link.
    installed = Path(os.readlink(python())).parents[1] if python().is_symlink() else Path(sys.base_prefix)
    own = [Path(sys.prefix), *dict.fromkeys(p for p in (installed, installed.resolve(), Path(sys.base_prefix).resolve())
                                            if not str(p).startswith("/usr")), INSIDE]
    for p in [*own, *readable]:
        out += ["--ro-bind", str(p), str(p)]
    for p in writable:
        out += ["--bind", str(p), str(p)]
    given = {"HOME": "/tmp/home", "PATH": f"{Path(sys.prefix) / 'bin'}:/usr/bin:/bin", "LANG": "C.UTF-8", "TZ": "UTC",
             "PYTHONDONTWRITEBYTECODE": "1", **env}
    for k, v in given.items():
        out += ["--setenv", k, v]
    return [*out, "--chdir", str(cwd), "--", *args]


def check() -> None:
    """Refuses, in words, unless a closed space works here and has no network."""
    if not shutil.which("bwrap"):
        raise NoSandbox("bubblewrap (bwrap) is not installed, so nothing can be run safely.")
    look = "import os,socket\ns=socket.socket();s.settimeout(3)\ntry:\n s.connect(('1.1.1.1',443));print('open')\nexcept OSError:\n print('closed')"
    try:
        done = subprocess.run(command([str(python()), "-I", "-c", look], cwd=Path("/tmp"), env={}), capture_output=True,
                              text=True, timeout=30, env={"PATH": "/usr/bin:/bin"})
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise NoSandbox(f"bubblewrap does not work here ({type(exc).__name__}).") from None
    if done.stdout.strip() != "closed":
        raise NoSandbox("bubblewrap does not give a space without network here: " + (done.stderr.strip()[-300:] or done.stdout.strip()))


def start(args: Sequence[str], log: Path, **space: object) -> subprocess.Popen:
    """Something that keeps running, such as the local copy. Its words go to ``log``."""
    with open(log, "ab") as out:
        return subprocess.Popen(command(args, **space), stdin=subprocess.DEVNULL, stdout=out, stderr=out,  # type: ignore[arg-type]
                                env={"PATH": "/usr/bin:/bin"}, start_new_session=True)


def stop(proc: subprocess.Popen | None) -> None:
    """Ends a closed space this program started, and everything in it."""
    if proc is None or proc.poll() is not None:
        return
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
        except ProcessLookupError:
            return
        try:
            proc.wait(10)
            return
        except subprocess.TimeoutExpired:
            continue
