#!/usr/bin/env python3
"""Sets up, checks and removes the account the repair program runs in (#170,
prds/170-defect-resolution-plan.md, ruling DR2, task 6).

    python3 scripts/defects/set_up.py                     shows every step; changes nothing
    sudo python3 scripts/defects/set_up.py do             shows them, asks for "yes", then does them
    sudo python3 scripts/defects/set_up.py key claude     puts the Claude key in its file (or: key central)
    sudo python3 scripts/defects/set_up.py check          proves what the account can and cannot do
    sudo python3 scripts/defects/set_up.py start trial    starts the program (or: start production)
    sudo python3 scripts/defects/set_up.py stop           stops it, and it stays stopped
    sudo python3 scripts/defects/set_up.py update         brings the newest released code
    sudo python3 scripts/defects/set_up.py undo <step>    takes one step back
    sudo python3 scripts/defects/set_up.py remove         takes everything back, both accounts and the keys included

Only Doug runs it, in his own terminal: it needs administrator rights, which
``sudo`` asks him for and this script never sees. It asks for no secret and
shows none. The two keys are typed into ``store_key.py``, which runs as the
account; the training passwords are copied from Doug's file to the account's,
the six members' alone, without being shown.

**Two accounts.** ``cbm-defects`` runs the program and holds the keys; it cannot
change the program. ``cbm-defects-files`` owns the program, its Python packages
and its browser; it holds no key, runs nothing by itself, and is the one that
downloads. So a package that misbehaves while it is installed meets no secret.

As the administrator this script writes only in folders neither account owns.
What goes into an account's own folder is written as that account. The services
run a copy of this script that neither account can change.

Python's own library only: it runs before anything is installed.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import pwd
import re
import shutil
import socket
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional, Sequence

ACCOUNT, FILES = "cbm-defects", "cbm-defects-files"
HOME, STORE = Path("/srv/cbm-defects"), Path("/srv/cbm-defects-files")
LIB, STATE = Path("/usr/local/lib/cbm-defects"), Path("/var/lib/cbm-defects-setup")
UNITS = Path("/etc/systemd/system")
PROGRAM = STORE / "program"
PYTHON = PROGRAM / ".venv" / "bin" / "python"
BROWSERS = STORE / "browsers"
HAND_OVER = HOME / "work" / "hand-over"
PASSWORDS = HOME / ".config" / "cbm-bma" / "tester-credentials.json"
CLUSTER = Path("/etc/postgresql-common/createcluster.conf")
CODE = "https://github.com/dbower44022/cbm-client-intake.git"
#: The trial works on a branch with a defect put there on purpose, never on main.
BRANCHES = {"trial": "trial/170-defect", "production": "main"}
CENTRALS = {"trial": "https://apps.businessmentorsassociation.org", "production": "https://central.businessmentorsassociation.org"}
MEMBERS = ("joe.mentor@bma.test", "kitty.cat@bma.test", "mentor.admin@bma.test", "partner.manager@bma.test", "sally.sponsor@bma.test",
           "mark.marketing@bma.test")

#: What the account may open, on port 443. By name: read again every two minutes.
NAMES = ("crm.businessmentorsassociation.org", "central.businessmentorsassociation.org", "apps.businessmentorsassociation.org",
         "api.anthropic.com", "github.com")
#: By range, as published on 01-01-27: Anthropic's, https://platform.claude.com/docs/en/api/ip-addresses;
#: GitHub's own four, https://api.github.com/meta.
RANGES = ("160.79.104.0/23", "153.61.224.0/22", "140.82.112.0/20", "143.55.64.0/20", "185.199.108.0/22", "192.30.252.0/22")
REMEMBER = 24 * 3600

#: The program's limits and walls, the same in its service and in the check.
LIMITS = ("MemoryMax=16G", "MemorySwapMax=2G", "TasksMax=4096", "CPUQuota=1200%", "Nice=10", "IOSchedulingClass=idle", "LimitCORE=0")
WALLS = ("NoNewPrivileges=yes", "ProtectSystem=strict", "ProtectHome=yes", "PrivateTmp=yes", f"ReadWritePaths={HOME}",
         "InaccessiblePaths=-/run/docker.sock -/run/containerd", "CapabilityBoundingSet=", "UMask=0022")

#: A package, and the program that shows it is there.
PACKAGES = (("bubblewrap", "/usr/bin/bwrap"), ("git", "/usr/bin/git"), ("nodejs", "/usr/bin/node"), ("nftables", "/usr/sbin/nft"),
            ("postgresql-16", "/usr/lib/postgresql/*/bin/initdb"))


class Stop(Exception):
    """The set-up cannot go on; the words are for Doug."""


OURS = frozenset({HOME, STORE, LIB, STATE, CLUSTER})


def may_delete(path: Path) -> bool:
    """Whether a path is this script's own, by its whole name."""
    return path in OURS or path.parent in (LIB, STATE) or path.parent == UNITS and path.name.startswith("cbm-defects")


class Computer:
    """Everything this script does to the computer goes through here, so that
    the tests can put a stand-in in its place."""

    def run(self, args: Sequence[str], *, user: str = "", env: Optional[dict[str, str]] = None, ok: Sequence[int] = (0,),
            show: bool = False, data: Optional[str] = None) -> str:
        line = list(args)
        if user:
            given = {"HOME": pwd.getpwnam(user).pw_dir, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", **(env or {})}
            line = ["/usr/sbin/runuser", "-u", user, "--", "/usr/bin/env", "-i", *(f"{k}={v}" for k, v in given.items()), *line]
        done = subprocess.run(line, cwd="/", stdout=None if show else subprocess.PIPE, stderr=None if show else subprocess.STDOUT, text=True,
                              errors="replace", input=data)
        if done.returncode not in ok:
            raise Stop(f"This command did not work: {' '.join(args)}\n" + (done.stdout or "")[-1500:])
        return done.stdout or ""

    def write(self, path: Path, text: str, mode: int = 0o644) -> None:
        """A file of the administrator's, whole or not at all."""
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".new.")
        try:
            os.fchmod(fd, mode)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def read(self, path: Path) -> str:
        return path.read_text(encoding="utf-8")

    def exists(self, pattern: str) -> bool:
        return bool(glob.glob(pattern)) or os.path.lexists(pattern)

    def delete(self, path: Path) -> None:
        """One of this script's own files or folders, and nothing else."""
        if not may_delete(path):
            raise Stop(f"{path} is not this script's to delete.")
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)

    def account(self, name: str) -> Optional[int]:
        try:
            return pwd.getpwnam(name).pw_uid
        except KeyError:
            return None

    def addresses(self, name: str) -> list[str]:
        try:
            return sorted({str(a[4][0]) for a in socket.getaddrinfo(name, 443, socket.AF_INET, socket.SOCK_STREAM)})
        except OSError:
            return []

    def now(self) -> float:
        return time.time()

    def files_in(self, path: Path) -> list[str]:
        return sorted(p.name for p in path.iterdir()) if path.is_dir() else []


# --- what was done -----------------------------------------------------------------------------------------


@dataclass
class Notes:
    """What this script itself made, so that it takes back that and no more."""
    computer: Computer
    data: dict[str, Any] = field(default_factory=dict)
    path = STATE / "state.json"

    def load(self) -> "Notes":
        self.data = json.loads(self.computer.read(self.path)) if self.computer.exists(str(self.path)) else {}
        return self

    def get(self, key: str) -> list[str]:
        return list(self.data.get(key, []))

    def put(self, key: str, value: list[str]) -> None:
        self.data[key] = value
        self.computer.run(["/usr/bin/install", "-d", "-m", "700", str(STATE)])
        self.computer.write(self.path, json.dumps(self.data, indent=1) + "\n", 0o600)


# --- the texts that are written ------------------------------------------------------------------------------


def environment() -> dict[str, str]:
    return {"CBM_DEFECTS_HOME": str(HOME / "work"), "PLAYWRIGHT_BROWSERS_PATH": str(BROWSERS), "PYTHONDONTWRITEBYTECODE": "1"}


def service_text(central: str, branch: str = "main") -> str:
    lines = [*(f"Environment={k}={v}" for k, v in environment().items()), *LIMITS, *WALLS]
    return f"""# Written by set_up.py (#170). Change it there.
[Unit]
Description=Verifies and repairs reported defects (#170)
Requires=cbm-defects-firewall.service
After=cbm-defects-firewall.service network-online.target
Wants=network-online.target

[Service]
User={ACCOUNT}
Group={ACCOUNT}
WorkingDirectory={HOME}
# Without the firewall's rule the program does not start.
ExecStartPre=+/usr/sbin/nft list table inet cbm_defects
ExecStart={PYTHON} {PROGRAM}/scripts/defects/program.py --loop --central {central} --branch {branch}
Restart=on-failure
RestartSec=300
KillMode=control-group
TimeoutStopSec=60
""" + "\n".join(lines) + """

[Install]
WantedBy=multi-user.target
"""


FIREWALL_UNIT = f"""# Written by set_up.py (#170). Change it there.
[Unit]
Description=The addresses the account {ACCOUNT} may open (#170)
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/python3 -I {LIB}/set_up.py addresses
ExecStop=-/usr/sbin/nft delete table inet cbm_defects

[Install]
WantedBy=multi-user.target
"""
ADDRESSES_UNIT = f"""# Written by set_up.py (#170). Change it there.
[Unit]
Description=Reads again the addresses the account {ACCOUNT} may open (#170)

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -I {LIB}/set_up.py addresses
"""
TIMER_UNIT = """# Written by set_up.py (#170). Change it there.
[Unit]
Description=Every two minutes (#170)

[Timer]
OnBootSec=2min
OnUnitActiveSec=2min

[Install]
WantedBy=timers.target
"""
FIREWALL_UNITS = (("cbm-defects-firewall.service", FIREWALL_UNIT), ("cbm-defects-addresses.service", ADDRESSES_UNIT),
                  ("cbm-defects-addresses.timer", TIMER_UNIT))
SERVICE = "cbm-defects.service"


def firewall_text(uid: int, addresses: Sequence[str]) -> str:
    """The whole rule, put in place in one piece. It is about this account
    alone: every other account's traffic leaves the chain at its first line."""
    known = f"elements = {{ {', '.join(addresses)} }};" if addresses else ""
    return f"""table inet cbm_defects {{}}
delete table inet cbm_defects
table inet cbm_defects {{
  set ranges {{ type ipv4_addr; flags interval; elements = {{ {', '.join(RANGES)} }}; }}
  set named {{ type ipv4_addr; {known} }}
  chain out {{
    type filter hook output priority 0; policy accept;
    meta skuid != {uid} accept
    ip daddr 127.0.0.53 udp dport 53 accept
    ip daddr 127.0.0.53 tcp dport 53 accept
    ip daddr @ranges tcp dport 443 accept
    ip daddr @named tcp dport 443 accept
    counter reject with icmpx type admin-prohibited
  }}
}}
"""


# --- the steps --------------------------------------------------------------------------------------------------


class SetUp:
    def __init__(self, computer: Computer, doug: str, say: Callable[[str], None] = print, source: Path = Path(__file__).resolve()) -> None:
        self.c, self.doug, self.say, self.source = computer, doug, say, source
        self.notes = Notes(computer).load()

    # packages
    def packages(self) -> None:
        lacking = [name for name, found in PACKAGES if not self.c.exists(found)]
        if "postgresql-16" in lacking and not self.c.exists(str(CLUSTER)):
            # Without this, the package starts a database server of its own.
            self.notes.put("cluster", ["made"])
            self.c.run(["/usr/bin/install", "-d", "-m", "755", str(CLUSTER.parent)])
            self.c.write(CLUSTER, "# Written by set_up.py (#170): no database server is started.\ncreate_main_cluster = false\n")
        if lacking:
            self.notes.put("packages", sorted({*self.notes.get("packages"), *lacking}))
            self.c.run(["/usr/bin/apt-get", "update", "-q"], show=True)
            self._apt("install", "--no-install-recommends", *lacking)

    def _apt(self, what: str, *rest: str) -> None:
        self.c.run(["/usr/bin/env", "DEBIAN_FRONTEND=noninteractive", "/usr/bin/apt-get", what, "-y", "-q", *rest], show=True)

    def packages_back(self) -> None:
        if self.notes.get("packages"):
            self._apt("remove", *self.notes.get("packages"))
            self.notes.put("packages", [])
        if self.notes.get("cluster"):
            self.c.delete(CLUSTER)
            self.notes.put("cluster", [])

    # accounts
    def accounts(self) -> None:
        mine = self.notes.get("accounts")
        for name, home in ((ACCOUNT, HOME), (FILES, STORE)):
            if name not in mine and (self.c.account(name) is not None or self.c.exists(str(home))):
                raise Stop(f"There is already an account {name} or a folder {home}, and this script did not make it. It is not touched.")
        for name, home in ((ACCOUNT, HOME), (FILES, STORE)):
            if self.c.account(name) is None:
                self.notes.put("accounts", sorted({*self.notes.get("accounts"), name}))
                # No password is set, so nobody can sign in, and it is in its own group alone.
                self.c.run(["/usr/sbin/useradd", "--system", "--user-group", "--no-create-home", "--home-dir", str(home),
                            "--shell", "/usr/sbin/nologin", "--comment", "Repair program (#170)", name])

    def accounts_back(self) -> None:
        for name in self.notes.get("accounts"):
            if self.c.account(name) is not None:
                self.c.run(["/usr/bin/pkill", "-KILL", "-u", name], ok=(0, 1))
                self.c.run(["/usr/sbin/userdel", name])
        self.notes.put("accounts", [])

    # folders
    def _folder(self, path: Path, mode: str, user: str) -> None:
        """Inside an account's own folder, made as that account."""
        self.c.run(["/usr/bin/install", "-d", "-m", mode, str(path)], user=user)

    def folders(self) -> None:
        for path, mode, name in ((HOME, "711", ACCOUNT), (STORE, "755", FILES), (LIB, "755", "root")):
            self.c.run(["/usr/bin/install", "-d", "-o", name, "-g", name, "-m", mode, str(path)])
        for inner, mode in ((".config", "700"), (".config/cbm-defects", "700"), (".config/cbm-bma", "700"), ("work", "711"), ("work/hand-over", "755")):
            self._folder(HOME / inner, mode, ACCOUNT)

    def folders_back(self) -> None:
        mine = self.notes.get("accounts")
        for path, name in ((HOME, ACCOUNT), (STORE, FILES)):
            if name in mine and self.c.exists(str(path)):
                self.c.delete(path)
        if self.c.exists(str(LIB)):
            self.c.delete(LIB)

    # the program
    def _as_files(self, *args: str) -> None:
        self.c.run(args, user=FILES, show=True, env={
            "UV_CACHE_DIR": f"{STORE}/cache", "UV_PYTHON_INSTALL_DIR": f"{STORE}/python", "UV_LINK_MODE": "copy",
            "UV_PYTHON_PREFERENCE": "only-managed", "PLAYWRIGHT_BROWSERS_PATH": str(BROWSERS), "GIT_TERMINAL_PROMPT": "0"})

    def program(self) -> None:
        uv = next((p for p in (f"/home/{self.doug}/.local/bin/uv", "/usr/local/bin/uv", "/usr/bin/uv") if self.c.exists(p)), None)
        if uv is None:
            raise Stop(f"The program uv was not found in /home/{self.doug}/.local/bin.")
        self.c.run(["/usr/bin/install", "-o", "root", "-g", "root", "-m", "755", uv, f"{LIB}/uv"])
        if not self.c.exists(str(PROGRAM / ".git")):
            self._as_files("/usr/bin/git", "clone", "--quiet", "--branch", "main", "--single-branch", CODE, str(PROGRAM))
        self.newest()

    def newest(self) -> None:
        git = ("/usr/bin/git", "-C", str(PROGRAM))
        self._as_files(*git, "fetch", "--quiet", "origin", "main")
        self._as_files(*git, "checkout", "--quiet", "--force", "--detach", "origin/main")
        self._as_files(f"{LIB}/uv", "sync", "--frozen", "--project", str(PROGRAM))
        self._as_files(str(PROGRAM / ".venv/bin/playwright"), "install", "chromium")

    def program_back(self) -> None:
        self.stop()
        if self.c.account(FILES) is not None and self.c.exists(str(STORE)):
            self.c.run(["/usr/bin/rm", "-rf", "--one-file-system", "--",
                        *(f"{STORE}/{name}" for name in ("program", "python", "browsers", "cache"))], user=FILES)
        if self.c.exists(f"{LIB}/uv"):
            self.c.delete(LIB / "uv")

    # the training passwords
    def passwords(self) -> None:
        """Copies the six members' passwords, and never an administrator's."""
        source = Path(f"/home/{self.doug}/.config/cbm-bma/tester-credentials.json")
        if not self.c.exists(str(source)):
            raise Stop(f"{source} was not found. It holds the training members' passwords.")
        try:
            held = json.loads(self.c.read(source))
            six = {name: held[name] for name in MEMBERS}
        except (ValueError, KeyError, TypeError):
            # Never the error's own words: they can quote the file.
            raise Stop(f"{source} does not hold all six training members. Nothing was copied.") from None
        self.c.run(["/usr/bin/sh", "-c", 'umask 077; cat > "$1.new" && mv "$1.new" "$1"', "sh", str(PASSWORDS)], user=ACCOUNT,
                   data=json.dumps(six) + "\n")
        self.say("  The six training members' passwords are copied. None is shown.")

    def passwords_back(self) -> None:
        if self.c.account(ACCOUNT) is not None:
            self.c.run(["/usr/bin/rm", "-f", "--", str(PASSWORDS)], user=ACCOUNT)

    # the firewall
    def _systemctl(self, *args: str, ok: Sequence[int] = (0,)) -> str:
        return self.c.run(["/usr/bin/systemctl", *args], ok=ok)

    def firewall(self) -> None:
        self.c.write(LIB / "set_up.py", self.c.read(self.source), 0o755)
        for name, text in FIREWALL_UNITS:
            self.c.write(UNITS / name, text)
        self._systemctl("daemon-reload")
        self._systemctl("enable", "--quiet", "cbm-defects-firewall.service", "cbm-defects-addresses.timer")
        self._systemctl("restart", "cbm-defects-firewall.service")
        self._systemctl("start", "cbm-defects-addresses.timer")

    def firewall_back(self) -> None:
        self.stop()
        for name, _ in reversed(FIREWALL_UNITS):
            if self.c.exists(str(UNITS / name)):
                self._systemctl("disable", "--now", "--quiet", name, ok=(0, 1, 5))
                self.c.delete(UNITS / name)
        self.c.run(["/usr/sbin/nft", "delete", "table", "inet", "cbm_defects"], ok=(0, 1))
        if self.c.exists(str(LIB / "set_up.py")):
            self.c.delete(LIB / "set_up.py")
        self._systemctl("daemon-reload")

    def addresses(self) -> None:
        """Reads the names again and puts the rule in place. An address stays a
        day after it was last seen, because these systems change theirs."""
        uid = self.c.account(ACCOUNT)
        if uid is None:
            raise Stop(f"There is no account {ACCOUNT}.")
        path, now = STATE / "addresses.json", self.c.now()
        try:
            seen = json.loads(self.c.read(path)) if self.c.exists(str(path)) else {}
        except ValueError:
            seen = {}
        seen = {a: t for a, t in seen.items() if now - t < REMEMBER}
        seen.update({a: now for name in NAMES for a in self.c.addresses(name)})
        self.c.write(path, json.dumps(seen) + "\n", 0o600)
        self.c.write(STATE / "firewall.nft", firewall_text(uid, sorted(seen)), 0o600)
        for only_read in (["-c"], []):           # read by nft first, then put in place
            self.c.run(["/usr/sbin/nft", *only_read, "-f", str(STATE / "firewall.nft")])

    # the service
    def service(self) -> None:
        self.c.write(UNITS / SERVICE, service_text(CENTRALS["trial"], BRANCHES["trial"]))
        self._systemctl("daemon-reload")
        said = self.c.run(["/usr/bin/systemd-analyze", "verify", "--man=no", str(UNITS / SERVICE)], ok=range(256))
        wrong = [x for x in said.splitlines() if "cbm-defects" in x]
        if wrong:
            raise Stop("systemd does not accept the service: " + " ".join(wrong)[:800])

    def service_back(self) -> None:
        self.stop()
        if self.c.exists(str(UNITS / SERVICE)):
            self.c.delete(UNITS / SERVICE)
            self._systemctl("daemon-reload")

    # --- what the words on the command line do ---

    def start(self, which: str) -> None:
        if {s.name for s in STEPS} - set(self.notes.get("done")):
            raise Stop("The set-up is not finished. Run it first with: do")
        self.c.write(UNITS / SERVICE, service_text(CENTRALS[which], BRANCHES[which]))
        self._systemctl("daemon-reload")
        self._systemctl("enable", "--quiet", SERVICE)
        self._systemctl("restart", SERVICE)
        self.say(f"STARTED, for the {which} central system. It asks for work every five minutes.\n"
                 "From now on it spends money on Claude whenever a report waits. To stop it: sudo python3 scripts/defects/set_up.py stop")

    def stop(self) -> None:
        if self.c.exists(str(UNITS / SERVICE)):
            self._systemctl("disable", "--now", "--quiet", SERVICE, ok=(0, 1, 5))

    def update(self) -> None:
        running = self._systemctl("is-active", SERVICE, ok=(0, 3, 4)).strip() == "active"
        if running:
            self._systemctl("stop", SERVICE)
        self.newest()
        if running:
            self._systemctl("start", SERVICE)
        self.say("UPDATED. The newest code is in place." + (" The program runs again." if running else " The program is stopped, as before."))

    def key(self, which: str) -> None:
        """``store_key.py`` asks for it, as the account, with nothing shown."""
        self.c.run([str(PYTHON), str(PROGRAM / "scripts/defects/store_key.py"), which], user=ACCOUNT, show=True,
                   env={"PYTHONDONTWRITEBYTECODE": "1"})

    def check(self) -> bool:
        """Runs ``account_check.py`` behind the service's own walls, then asks
        what only an administrator can ask."""
        props = [x for p in (*LIMITS, *WALLS, f"User={ACCOUNT}", f"Group={ACCOUNT}", f"WorkingDirectory={HOME}") for x in ("-p", p)]
        env = [x for k, v in {**environment(), "CBM_DEFECTS_PERSON": self.doug}.items() for x in ("-E", f"{k}={v}")]
        out = self.c.run(["/usr/bin/systemd-run", "--wait", "--pipe", "--quiet", "--collect", *props, *env, str(PYTHON),
                          str(PROGRAM / "scripts/defects/account_check.py")], ok=range(256))
        lines = [x for x in out.splitlines() if x.startswith(("Holds: ", "FAILS: "))]
        if not lines or "End of the account's own check." not in out:
            lines.append("FAILS: the account's own check did not finish. Its last words: " + out[-800:])

        def line(holds: bool, words: str) -> None:
            lines.append(("Holds: " if holds else "FAILS: ") + words)

        def as_doug(*args: str) -> bool:
            return self.c.run(["/usr/bin/sh", "-c", '"$@" >/dev/null 2>&1 && echo yes || echo no', "sh", *args], user=self.doug).strip() == "yes"

        line("not allowed to run sudo" in self.c.run(["/usr/bin/sudo", "-l", "-U", ACCOUNT], ok=(0, 1)), "sudo gives the account nothing")
        line("cbm_defects" in self.c.run(["/usr/sbin/nft", "list", "tables"]), "the firewall's rule for the account is in place")
        line(as_doug("ls", str(HAND_OVER)), f"{self.doug} can open the folder of finished repairs, {HAND_OVER}")
        line(not as_doug("ls", str(HOME / ".config")) and not as_doug("ls", str(HOME)), f"{self.doug} cannot open the account's other folders")
        line(not as_doug("test", "-w", str(PROGRAM)), f"{self.doug}'s own programs cannot change the program")
        shown = self._systemctl("show", SERVICE, "-p", "MemoryMax", "-p", "TasksMax", "-p", "CPUQuotaPerSecUSec")
        line("MemoryMax=" in shown and "infinity" not in shown, "the service has limits on memory, processes and processor time")
        for x in lines:
            self.say(x)
        bad = [x for x in lines if x.startswith("FAILS")]
        self.say(f"\n{len(lines) - len(bad)} of {len(lines)} hold. "
                 + ("NOT READY: the program must not be started." if bad else "READY: the account is as it should be."))
        return not bad

    def do(self) -> None:
        self.stop()
        for i, s in enumerate(STEPS, 1):
            self.say(f"[{i} of {len(STEPS)}] {s.about}")
            self.notes.put("begun", [*(x for x in self.notes.get("begun") if x != s.name), s.name])
            try:
                s.do(self)
            except Stop as exc:
                raise Stop(f"It stopped at step {i}, {s.name}. {exc}\nThe program does not run. To take everything back: "
                           "sudo python3 scripts/defects/set_up.py remove") from None
            self.notes.put("done", [*(x for x in self.notes.get("done") if x != s.name), s.name])
        self.say("\nDONE. The program is not started.")

    def undo(self, name: str) -> None:
        step = next(s for s in STEPS if s.name == name)
        later = [s.name for s in STEPS[STEPS.index(step) + 1:] if s.name in self.notes.get("begun")]
        if later:
            raise Stop("Nothing was changed. Take these steps back first, in this order: " + ", ".join(reversed(later))
                       + ". Or take everything back with: remove")
        self._back(step)

    def _back(self, step: "Step") -> None:
        self.say("Taking back: " + step.about)
        step.undo(self)
        for key in ("begun", "done"):
            self.notes.put(key, [x for x in self.notes.get(key) if x != step.name])

    def remove(self, with_repairs: bool) -> None:
        waiting = self.c.files_in(HAND_OVER)
        if waiting and not with_repairs:
            raise Stop("Nothing was changed. Finished repairs still wait for the coordinator: " + ", ".join(waiting)
                       + ".\nTo delete them too: sudo python3 scripts/defects/set_up.py remove --with-repairs")
        for s in reversed(STEPS):
            if s.name in self.notes.get("begun"):
                self._back(s)
        if self.c.exists(str(STATE)):
            self.c.delete(STATE)
        self.say("\nREMOVED. Both accounts, their folders, the two keys on this computer, the firewall's rule and the service are gone.\n"
                 "The Claude key still exists at Anthropic: delete it there too.")


@dataclass(frozen=True)
class Step:
    name: str
    about: str
    undoes: str
    do: Callable[[SetUp], None]
    undo: Callable[[SetUp], None]


STEPS = (
    Step("packages", "Installs what is missing of bubblewrap, git, Node, nftables and PostgreSQL 16. No database server is started.",
         "Removes the packages this script installed, and no other.", SetUp.packages, SetUp.packages_back),
    Step("accounts", f"Makes two accounts nobody can sign in to: {ACCOUNT}, which runs the program, and {FILES}, which owns its files.",
         "Deletes the two accounts.", SetUp.accounts, SetUp.accounts_back),
    Step("folders", f"Makes the folders {HOME}, {STORE} and {LIB}.", "Deletes these folders with everything in them, the keys too.",
         SetUp.folders, SetUp.folders_back),
    Step("program", "Downloads the program from GitHub, its Python packages and its own Chromium.", "Deletes those files.",
         SetUp.program, SetUp.program_back),
    Step("passwords", "Copies the six training members' passwords from your file to the account's. None is shown, and no "
         "administrator's password is copied.", "Deletes the account's copy. Yours is not touched.", SetUp.passwords, SetUp.passwords_back),
    Step("firewall", f"Lets {ACCOUNT} reach the central system, the training CRM, Anthropic and GitHub, and nothing else. No other "
         "account on this computer is affected.", "Stops the program, then takes the rule away.", SetUp.firewall, SetUp.firewall_back),
    Step("service", "Writes the service that runs the program, with limits on memory, processes and processor time. It is not started.",
         "Stops and deletes the service.", SetUp.service, SetUp.service_back),
)


def plan(say: Callable[[str], None] = print) -> None:
    say("What this does, in order. Nothing has been changed.\n")
    for i, s in enumerate(STEPS, 1):
        say(f"{i}. {s.name}: {s.about}\n   To take it back: {s.undoes}")
    say("\nIt costs nothing. The program is started later, by a command of its own. Only then can it spend money on Claude.\n"
        "One command takes everything back: sudo python3 scripts/defects/set_up.py remove")


def main(argv: Optional[list[str]] = None, computer: Optional[Computer] = None, ask: Callable[[str], str] = input) -> int:
    p = argparse.ArgumentParser(description="The repair program's account (#170).")
    sub = p.add_subparsers(dest="what")
    for name in ("plan", "do", "check", "stop", "update", "addresses"):
        sub.add_parser(name)
    sub.add_parser("key").add_argument("which", choices=("claude", "central"))
    sub.add_parser("start").add_argument("which", choices=tuple(CENTRALS))
    sub.add_parser("undo").add_argument("step", choices=[s.name for s in STEPS])
    sub.add_parser("remove").add_argument("--with-repairs", action="store_true")
    a = p.parse_args(argv)
    if a.what in (None, "plan"):
        plan()
        return 0
    if computer is None:
        if os.geteuid() != 0:
            print("This needs administrator rights. Put sudo in front of the line.")
            return 2
        computer = Computer()
    doug = os.environ.get("SUDO_USER") or ""
    if a.what != "addresses" and (doug == "root" or not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", doug)):
        print("Run this with sudo from your own account, not as root.")
        return 2
    try:
        s = SetUp(computer, doug)
        if a.what == "do":
            plan()
            if ask("\nType yes and press Enter to do all of it. Anything else stops here: ").strip().lower() != "yes":
                print("Nothing was changed.")
                return 1
            s.do()
        elif a.what == "check":
            return 0 if s.check() else 1
        elif a.what == "key":
            s.key(a.which)
        elif a.what == "start":
            s.start(a.which)
        elif a.what == "stop":
            s.stop()
            print("STOPPED. It stays stopped after a restart of the computer.")
        elif a.what == "update":
            s.update()
        elif a.what == "addresses":
            s.addresses()
        elif a.what == "undo":
            s.undo(a.step)
        elif a.what == "remove":
            print("This deletes both accounts, their folders, the keys on this computer, the firewall's rule and the service.")
            if ask("Type remove and press Enter. Anything else stops here: ").strip().lower() != "remove":
                print("Nothing was changed.")
                return 1
            s.remove(a.with_repairs)
    except Stop as exc:
        print(f"\nFAILED. {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
