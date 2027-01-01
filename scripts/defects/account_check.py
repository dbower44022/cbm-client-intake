#!/usr/bin/env python3
"""Proves, from inside, what the program's account can and cannot do (#170,
task 6). ``sudo python3 scripts/defects/set_up.py check`` starts it as that
account, behind the walls of its service. Each line begins ``Holds:`` or
``FAILS:``. It changes nothing, calls no model and spends nothing."""

from __future__ import annotations

import grp
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.defects import keys, program, reach, sandbox, set_up  # noqa: E402
from scripts.defects.local_copy import MEMBERS  # noqa: E402
from scripts.tester import credentials  # noqa: E402

OPEN = ("central.businessmentorsassociation.org", "crm.businessmentorsassociation.org", "api.anthropic.com", "github.com")
SHUT = ("example.com", "pypi.org", "www.google.com", "1.1.1.1")
GROUPS = frozenset({"sudo", "docker", "adm", "lxd", "libvirt", "disk", "admin", "wheel"})
SIGN_INS = (".ssh", ".git-credentials", ".netrc", ".config/gh", ".config/doctl", ".docker")
END = "End of the account's own check."


def connects(host: str, port: int = 443) -> bool:
    try:
        socket.create_connection((host, port), 8).close()
        return True
    except OSError:
        return False


def _run(*args: str, cwd: str = "/") -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL, env={
        "PATH": "/usr/bin:/bin:/usr/sbin", "HOME": str(Path.home()), "LANG": "C.UTF-8", "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "/bin/false"})


def refused(*args: str) -> bool:
    """The command is not allowed, or is not there."""
    try:
        return _run(*args).returncode != 0
    except (OSError, subprocess.TimeoutExpired):
        return True


def push_is_refused() -> bool:
    """GitHub itself must ask who this is. Any other failure, such as no
    network or no commit, proves nothing and does not count."""
    with tempfile.TemporaryDirectory() as folder:
        for args in (("init", "-q"), ("-c", "user.name=check", "-c", "user.email=check@localhost", "commit", "-q", "--allow-empty", "-m", "check")):
            if _run("git", *args, cwd=folder).returncode:
                return False
        done = _run("git", "push", "--dry-run", reach.CODE, "HEAD:refs/heads/never-made", cwd=folder)
        return done.returncode != 0 and "could not read Username" in done.stderr


def sees(path: Path) -> bool:
    """Whether anything at all of a folder or file can be read."""
    try:
        return bool(os.listdir(path)) if path.is_dir() else os.access(path, os.R_OK)
    except OSError:
        return False


def seen_folders(top: Path = Path("/")) -> list[str]:
    """What can be read of this computer and is none of the program's business."""
    allowed = {*(top / n for n in set_up.SYSTEM - {"home", "root"}), top / "run/systemd", Path.home(), ROOT.parent}
    return sorted(str(p) for folder in (top, top / "run", top / "srv") for p in folder.iterdir() if p not in allowed and sees(p))


def own_limits() -> bool:
    """Linux's own figures for the group this process is in."""
    group = Path("/sys/fs/cgroup" + Path("/proc/self/cgroup").read_text().strip().split("::", 1)[1])
    return all((group / name).read_text().split()[0].isdigit() for name in ("memory.max", "pids.max", "cpu.max"))


def own_disk() -> bool:
    size = os.statvfs(Path.home())
    return os.stat(Path.home()).st_dev != os.stat("/").st_dev and size.f_blocks * size.f_frsize <= int(set_up.DISK_SIZE[:-1]) * 2**30


def writes_only_at_home() -> bool:
    """The two folders for passing files are parts of its memory, and small."""
    small = all(os.statvfs(p).f_blocks * os.statvfs(p).f_frsize <= 4 * 2**30 for p in ("/tmp", "/var/tmp"))
    others = ("/usr/local", "/etc", "/var/lib", "/var/cache", ROOT, ROOT.parent)
    return small and os.access(Path.home(), os.W_OK) and not [p for p in others if os.access(p, os.W_OK)]


def listening_here() -> list[int]:
    """Ports that other programs of this computer listen on."""
    ports = set()
    for line in Path("/proc/net/tcp").read_text().splitlines()[1:]:
        part = line.split()
        if part[3] == "0A":
            ports.add(int(part[1].split(":")[1], 16))
    return sorted(ports - {53})[:12]


def _private(path: Path) -> bool:
    return path.is_file() and path.stat().st_uid == os.getuid() and path.stat().st_mode & 0o077 == 0


def _closed_space() -> bool:
    try:
        sandbox.check()
        return True
    except sandbox.NoSandbox:
        return False


def checks(person: str) -> list[tuple[str, Callable[[], bool]]]:
    mine = {g.gr_name for g in grp.getgrall() if g.gr_gid in {*os.getgroups(), os.getgid()}}
    return [
        (f"it cannot open /home/{person}", lambda: bool(person) and not sees(Path("/home") / person)),
        ("it cannot open /home, the snapshots, the network disks or other programs' sockets", lambda: not seen_folders()),
        ("it is not the administrator, and cannot become one", lambda: os.geteuid() != 0 and refused("sudo", "-n", "true")),
        ("it cannot use Docker", lambda: refused("docker", "ps") and not os.access("/run/docker.sock", os.W_OK)),
        ("it is in no group that gives more rights", lambda: not mine & GROUPS),
        ("it holds no sign-in to GitHub or to a server", lambda: not [n for n in SIGN_INS if (Path.home() / n).exists()]),
        ("it cannot push: GitHub asks who it is", push_is_refused),
        *((f"it reaches {h}", lambda h=h: connects(h)) for h in OPEN),
        *((f"it does not reach {h}", lambda h=h: not connects(h)) for h in SHUT),
        ("it does not reach the other programs of this computer", lambda: not [p for p in listening_here() if connects("127.0.0.1", p)]),
        ("it cannot change the program", lambda: not os.access(ROOT, os.W_OK) and not os.access(Path(__file__), os.W_OK)),
        ("it has limits on memory, processes and processor time", own_limits),
        (f"its disk is its own, at most {set_up.DISK_SIZE}", own_disk),
        ("it can write in its own folder and nowhere else", writes_only_at_home),
        ("closed spaces work, and have no network", _closed_space),
        ("its two keys and its passwords are its own, and private", lambda: all(
            _private(p) for p in (keys.FOLDER / keys.CENTRAL, keys.FOLDER / keys.CLAUDE, credentials.credential_path()))),
        ("it holds the six training members' passwords and no other", lambda: set(credentials.signins()) == set(MEMBERS)),
    ]


def main() -> int:
    bad = 0
    for words, holds in checks(os.environ.get("CBM_DEFECTS_PERSON", "")):
        try:
            ok = holds()
        except Exception as exc:  # noqa: BLE001 — a check that could not be made has not held
            ok, words = False, f"{words} (not checked: {type(exc).__name__})"
        bad += not ok
        print(("Holds: " if ok else "FAILS: ") + words, flush=True)
    for words in [*program.missing(), *program.account_problems()]:
        bad += 1
        print("FAILS: " + words, flush=True)
    print(END, flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
