#!/usr/bin/env python3
"""The Server Administration agent (prds/server-admin-plan.md, SA1 to SA3).

Runs on a chapter's CRM server as a system service, as root. Once a minute it
collects a reading of the server and sends it to the application that
enrolled it (SA2: the agent only ever opens connections outward). Every night
at 02:00 server time it writes a database dump and keeps the newest seven
(SA11).

Standard library only, so it runs on the server's own Python 3.8 or newer
with nothing installed. Configuration: ``/etc/cbm-agent/agent.json``,
written by the install script; state: ``/var/lib/cbm-agent/state.json``.

The action menu (§ 5.3, phase 3): the application hands named actions out
in its answer; the agent runs them one at a time on a background thread, so
reports keep flowing, and sends each result in a later report. Each action
is an argument list, never a shell line. ``/etc/cbm-agent/actions.conf``
lists the actions this server allows (SA8); an action not listed there is
refused whatever the application asks.
"""

from __future__ import annotations

import glob
import gzip
import hashlib
import json
import os
import platform
import queue
import re
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

AGENT_VERSION = "1.4.1"

CONFIG_PATH = os.environ.get("CBM_AGENT_CONFIG", "/etc/cbm-agent/agent.json")
ACTIONS_CONF = os.environ.get("CBM_AGENT_ACTIONS", "/etc/cbm-agent/actions.conf")
ALL_ACTIONS = ("restart_container", "clear_cache_rebuild", "crm_patch", "os_updates", "reboot",
               "clean_disk", "renew_certificate", "fix_upload_owner")
STATE_PATH = os.environ.get("CBM_AGENT_STATE", "/var/lib/cbm-agent/state.json")
DUMP_DIR = "/var/backups/cbm-crm"
DUMP_KEEP = 7
DUMP_HOUR = 2
DB_CONTAINER = "espocrm-db"
CRM_CONTAINER = "espocrm"
NGINX_CONTAINER = "espocrm-nginx"
WEB_UID = 33  # www-data in the CRM image; the upload folder must belong to it.
INTERVAL = 60
TIMEOUT = 20

# How often each slower part of a reading is refreshed, in seconds. Between
# refreshes the last value is sent again, so every report is complete.
SLOW = {"updates": 3600, "certificate": 3600, "jobs": 300, "ssh": 600, "errors": 300,
        "dump": 600, "upload": 600, "ports": 600, "admins": 3600, "addresses": 3600}

_stop = False


def log(msg: str) -> None:
    print(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} {msg}", flush=True)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime | None) -> str | None:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if dt else None


def run(args: list[str], timeout: int = TIMEOUT, input_bytes: bytes | None = None,
        cwd: str | None = None, env: dict | None = None) -> tuple[int, str]:
    """Run a command, never through a shell; (exit code, stdout+stderr).
    Standard input is closed unless input is given: a command never reads
    or waits on the agent's own (plan phase 8, fault 5)."""
    stdin = {"input": input_bytes} if input_bytes is not None else {"stdin": subprocess.DEVNULL}
    try:
        p = subprocess.run(args, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=timeout, cwd=cwd,
                           env={**os.environ, **env} if env else None, **stdin)
        return p.returncode, p.stdout.decode("utf-8", "replace")
    except FileNotFoundError:
        return 127, f"{args[0]}: not installed"
    except subprocess.TimeoutExpired:
        return 124, f"{args[0]}: timed out after {timeout} s"


# --- configuration and state ------------------------------------------------------


def load_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_json(path: str, data: dict, mode: int = 0o600) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    os.replace(tmp, path)


# --- the reading ----------------------------------------------------------------------


def cpu_times() -> tuple[int, int]:
    with open("/proc/stat", encoding="ascii") as fh:
        parts = [int(x) for x in fh.readline().split()[1:]]
    idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
    return sum(parts), idle


def cpu_percent(prev: tuple[int, int] | None, now: tuple[int, int]) -> float | None:
    """Busy share of the processor since the previous sample."""
    if not prev:
        return None
    total, idle = now[0] - prev[0], now[1] - prev[1]
    if total <= 0:
        return None
    return round(100.0 * (total - idle) / total, 1)


def memory() -> dict:
    info: dict[str, int] = {}
    with open("/proc/meminfo", encoding="ascii") as fh:
        for line in fh:
            key, _, rest = line.partition(":")
            info[key] = int(rest.split()[0])  # kB
    mb = lambda k: round(info.get(k, 0) / 1024)  # noqa: E731
    return {"total_mb": mb("MemTotal"), "available_mb": mb("MemAvailable"),
            "used_mb": mb("MemTotal") - mb("MemAvailable"),
            "swap_total_mb": mb("SwapTotal"), "swap_used_mb": mb("SwapTotal") - mb("SwapFree")}


def disks() -> list[dict]:
    out, seen = [], set()
    with open("/proc/mounts", encoding="ascii") as fh:
        for line in fh:
            dev, mount, fstype = line.split()[:3]
            if not dev.startswith("/dev/") or fstype in ("squashfs", "iso9660") or dev in seen:
                continue
            seen.add(dev)
            try:
                u = shutil.disk_usage(mount)
            except OSError:
                continue
            out.append({"mount": mount, "total_gb": round(u.total / 1e9, 1),
                        "used_gb": round(u.used / 1e9, 1),
                        "percent": round(100.0 * u.used / u.total, 1) if u.total else 0.0})
    return out


def default_interface() -> str | None:
    """The network card the default route leaves by (/proc/net/route), so a
    reading counts the server's own traffic and not Docker's internal
    bridges, which would count every request twice."""
    try:
        with open("/proc/net/route", encoding="ascii") as fh:
            next(fh, None)
            for line in fh:
                f = line.split()
                if len(f) > 3 and f[1] == "00000000" and int(f[3], 16) & 2:
                    return f[0]
    except OSError:
        return None
    return None


def net_counters(iface: str | None) -> tuple[int, int] | None:
    """Bytes received and sent by ``iface`` since boot (/proc/net/dev)."""
    if not iface:
        return None
    try:
        with open("/proc/net/dev", encoding="ascii") as fh:
            for line in fh:
                name, _, rest = line.partition(":")
                if name.strip() == iface:
                    f = rest.split()
                    return int(f[0]), int(f[8])
    except (OSError, ValueError, IndexError):
        return None
    return None


def net_rate(prev: tuple[float, tuple[int, int]] | None, now: tuple[float, tuple[int, int]] | None,
             iface: str | None) -> dict | None:
    """Megabits per second in and out since the previous sample. A counter
    that went backwards (a reboot, a reset card) gives no figures."""
    if not now:
        return None
    out: dict = {"interface": iface, "in_mbps": None, "out_mbps": None}
    if prev:
        secs = now[0] - prev[0]
        rx, tx = now[1][0] - prev[1][0], now[1][1] - prev[1][1]
        if secs > 0 and rx >= 0 and tx >= 0:
            out["in_mbps"] = round(rx * 8 / secs / 1e6, 3)
            out["out_mbps"] = round(tx * 8 / secs / 1e6, 3)
    return out


def host() -> dict:
    osname = ""
    for line in open("/etc/os-release", encoding="utf-8").read().splitlines():
        if line.startswith("PRETTY_NAME="):
            osname = line.split("=", 1)[1].strip('"')
    with open("/proc/uptime", encoding="ascii") as fh:
        up = float(fh.read().split()[0])
    return {"hostname": socket.gethostname(), "os": osname, "kernel": platform.release(),
            "uptime_s": int(up), "python": platform.python_version(),
            "load": [round(x, 2) for x in os.getloadavg()]}


def containers() -> list[dict]:
    code, ids = run(["docker", "ps", "-aq"])
    if code != 0:
        return [{"name": "docker", "state": "unreadable", "detail": ids.strip()[:200]}]
    ids_list = ids.split()
    if not ids_list:
        return []
    fmt = ('{{json .Name}} {{json .Config.Image}} {{json .State.Status}} {{.RestartCount}} '
           '{{json .State.StartedAt}} {{if .State.Health}}{{json .State.Health.Status}}{{else}}""{{end}}')
    code, out = run(["docker", "inspect", "--format", fmt] + ids_list)
    rows = []
    for line in out.splitlines():
        try:
            name, image, state, restarts, started, health = line.split(" ", 5)
            rows.append({"name": json.loads(name).lstrip("/"), "image": json.loads(image),
                         "state": json.loads(state), "restarts": int(restarts),
                         "started_at": json.loads(started), "health": json.loads(health)})
        except ValueError:
            continue
    return sorted(rows, key=lambda r: r["name"])


def mount_source(container: str, destination: str) -> str | None:
    code, out = run(["docker", "inspect", "--format",
                     '{{range .Mounts}}{{.Source}}|{{.Destination}}{{"\\n"}}{{end}}', container])
    if code != 0:
        return None
    for line in out.splitlines():
        src, _, dst = line.partition("|")
        if dst == destination:
            return src
    return None


def compose_dir() -> str | None:
    code, out = run(["docker", "inspect", "--format",
                     '{{index .Config.Labels "com.docker.compose.project.working_dir"}}', CRM_CONTAINER])
    out = out.strip()
    return out if code == 0 and out and out != "<no value>" else None


def db_sql(query: str) -> tuple[int, str]:
    """Run one read query as the database's root, inside its container; the
    password is read there from the container's own settings, never here."""
    script = ('p="${MARIADB_ROOT_PASSWORD:-$MYSQL_ROOT_PASSWORD}"; '
              'db="${MARIADB_DATABASE:-$MYSQL_DATABASE}"; '
              'exec mariadb -uroot -p"$p" "$db" -N -B -e "$1"')
    return run(["docker", "exec", DB_CONTAINER, "sh", "-c", script, "sh", query])


def jobs() -> dict:
    """When the CRM's scheduled jobs last ran, and how many are overdue."""
    code, out = db_sql(
        "SELECT MAX(last_run) FROM scheduled_job WHERE deleted=0 AND status='Active'; "
        "SELECT COUNT(*) FROM job WHERE deleted=0 AND status='Pending' "
        "AND execute_time < UTC_TIMESTAMP() - INTERVAL 10 MINUTE;")
    if code != 0:
        return {"ok": False, "error": out.strip()[-300:]}
    lines = [x.strip() for x in out.splitlines() if x.strip() and not x.startswith("mariadb:")]
    try:
        last = None if lines[0] == "NULL" else lines[0].replace(" ", "T") + "Z"
        return {"ok": True, "last_run_at": last, "overdue": int(lines[1])}
    except (IndexError, ValueError):
        return {"ok": False, "error": "unexpected answer: " + out.strip()[-200:]}


def cert_expiry(path: str) -> datetime | None:
    try:
        decoded = ssl._ssl._test_decode_cert(path)  # type: ignore[attr-defined]
        return datetime.strptime(decoded["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
    except Exception:  # noqa: BLE001 — fall back to the openssl command
        code, out = run(["openssl", "x509", "-enddate", "-noout", "-in", path])
        m = re.search(r"notAfter=(.+)", out)
        if code != 0 or not m:
            return None
        try:
            return datetime.strptime(m.group(1).strip(), "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
        except ValueError:
            return None


def certificate(cdir: str | None) -> dict:
    paths = set(glob.glob("/etc/letsencrypt/live/*/fullchain.pem"))
    if cdir:
        paths |= set(glob.glob(os.path.join(cdir, "data", "*", "ssl", "live", "*", "fullchain.pem")))
        paths |= set(glob.glob(os.path.join(cdir, "data", "letsencrypt", "live", "*", "fullchain.pem")))
    files = []
    now = utcnow()
    for p in sorted(paths):
        exp = cert_expiry(p)
        files.append({"path": p, "expires_at": iso(exp),
                      "days_left": (exp - now).days if exp else None})
    renew = {}
    if cdir:
        logf = os.path.join(cdir, "data", "letsencrypt", "renew.log")
        if os.path.exists(logf):
            text = open(logf, encoding="utf-8", errors="replace").read()
            tail = [x for x in text.splitlines() if x.strip()][-3:]
            renew = {"log_tail": tail, "ok": bool(tail) and tail[-1].strip() == "Done",
                     "log_at": iso(datetime.fromtimestamp(os.path.getmtime(logf), timezone.utc))}
    return {"files": files, "renewal": renew}


def updates() -> dict:
    code, out = run(["apt", "list", "--upgradable"], timeout=60)
    lines = [x for x in out.splitlines() if "/" in x and "[upgradable" in x]
    return {"waiting": len(lines) if code == 0 else None,
            "security": sum(1 for x in lines if "-security" in x) if code == 0 else None,
            "reboot_required": os.path.exists("/var/run/reboot-required"),
            "checked_at": iso(utcnow())}


def ssh_failures() -> int | None:
    code, out = run(["journalctl", "-q", "--no-pager", "-u", "ssh", "-u", "sshd",
                     "--since", "1 hour ago"], timeout=30)
    if code != 0:
        return None
    return sum(1 for x in out.splitlines() if "Failed password" in x or "Invalid user" in x)


def upload(data_dir: str | None) -> dict:
    if not data_dir:
        return {"ok": None, "error": "the CRM's data folder was not found"}
    path = os.path.join(data_dir, "upload")
    try:
        st = os.stat(path)
    except OSError as exc:
        return {"path": path, "ok": None, "error": str(exc)}
    return {"path": path, "uid": st.st_uid, "ok": st.st_uid == WEB_UID}


def error_lines(data_dir: str | None) -> list[str]:
    """The newest 50 error lines from the CRM's own log, the CRM container
    (PHP) and the web server, over the last hour."""
    lines: list[str] = []
    if data_dir:
        logs = sorted(glob.glob(os.path.join(data_dir, "logs", "espo-*.log")))[-1:]
        for f in logs:
            with open(f, encoding="utf-8", errors="replace") as fh:
                lines += [f"crm: {x.strip()}" for x in fh.read().splitlines()[-2000:]
                          if "ERROR" in x or "CRITICAL" in x]
    for name, label in ((CRM_CONTAINER, "php"), ("espocrm-nginx", "web")):
        code, out = run(["docker", "logs", "--since", "1h", "--tail", "2000", name], timeout=30)
        if code == 0:
            lines += [f"{label}: {x.strip()}" for x in out.splitlines()
                      if re.search(r"\b(error|fatal|crit|emerg)\b", x, re.I)]
    return [x[:400] for x in lines[-50:]]


def addresses() -> list[str]:
    """The server's public IPv4 addresses, so the application can find its
    droplet (phase 2)."""
    code, out = run(["ip", "-j", "-4", "addr", "show", "scope", "global"])
    if code != 0:
        return []
    found = []
    try:
        for iface in json.loads(out or "[]"):
            for a in iface.get("addr_info", []):
                ip = a.get("local", "")
                if ip and not ip.startswith(("10.", "172.", "192.168.")):
                    found.append(ip)
    except ValueError:
        return []
    return sorted(set(found))


def ports() -> list[dict]:
    """Every TCP port listening on an outside-facing address, with the
    program behind it. Docker's published ports bypass the firewall, so this
    is what the internet can actually reach (phase 0, open item 94)."""
    code, out = run(["ss", "-tlnpH"])
    if code != 0:
        return []
    rows = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        local = parts[3]
        host, _, port = local.rpartition(":")
        host = host.strip("[]")
        if host.startswith("127.") or host in ("::1",) or host.endswith("%lo"):
            continue
        m = re.search(r'\(\("([^"]+)"', line)
        key = (port, m.group(1) if m else "")
        rows[key] = {"port": int(port) if port.isdigit() else port, "program": key[1]}
    return sorted(rows.values(), key=lambda r: (not isinstance(r["port"], int), r["port"] if isinstance(r["port"], int) else 0, str(r["port"])))


def crm_admins() -> dict:
    """The CRM's active administrator logins, by user name."""
    code, out = db_sql("SELECT user_name FROM user WHERE deleted=0 AND is_active=1 "
                       "AND type IN ('admin','super-admin') ORDER BY user_name;")
    if code != 0:
        return {"ok": False, "error": out.strip()[-300:]}
    names = [x.strip() for x in out.splitlines() if x.strip() and not x.startswith("mariadb:")]
    return {"ok": True, "names": names}


# --- the nightly database copy (SA11) ------------------------------------------------


def dumps() -> list[str]:
    return sorted(glob.glob(os.path.join(DUMP_DIR, "crm-*.sql.gz")))


def dump_status(state: dict) -> dict:
    files = dumps()
    newest = files[-1] if files else None
    return {"count": len(files),
            "newest_at": iso(datetime.fromtimestamp(os.path.getmtime(newest), timezone.utc)) if newest else None,
            "newest_bytes": os.path.getsize(newest) if newest else None,
            "last_error": state.get("dump_error")}


def write_dump(state: dict, reason: str = "nightly") -> dict:
    """Write one full database dump, gzip it and keep the newest DUMP_KEEP.
    Returns {"ok", "path", "bytes"} or {"ok": False, "error"}."""
    os.makedirs(DUMP_DIR, mode=0o700, exist_ok=True)
    stamp = utcnow().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(DUMP_DIR, f"crm-{stamp}-{reason}.sql.gz")
    tmp = path + ".part"
    script = ('p="${MARIADB_ROOT_PASSWORD:-$MYSQL_ROOT_PASSWORD}"; '
              'd=$(command -v mariadb-dump || command -v mysqldump); '
              'exec "$d" -uroot -p"$p" --single-transaction --quick --routines --events '
              '--triggers --all-databases')
    try:
        proc = subprocess.Popen(["docker", "exec", DB_CONTAINER, "sh", "-c", script],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE)
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb") as gz:
            assert proc.stdout is not None
            for chunk in iter(lambda: proc.stdout.read(1 << 20), b""):
                gz.write(chunk)
        err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        code = proc.wait(timeout=3600)
        if code != 0 or os.path.getsize(tmp) < 1024:
            raise RuntimeError(f"dump exited {code}: {err.strip()[-300:]}")
        os.replace(tmp, path)
    except Exception as exc:  # noqa: BLE001 — reported, never fatal
        try:
            os.remove(tmp)
        except OSError:
            pass
        state["dump_error"] = f"{iso(utcnow())} {exc}"
        log(f"database copy failed: {exc}")
        return {"ok": False, "error": str(exc)}
    for old in dumps()[:-DUMP_KEEP]:
        try:
            os.remove(old)
        except OSError:
            pass
    state["dump_error"] = None
    log(f"database copy written: {path}")
    return {"ok": True, "path": path, "bytes": os.path.getsize(path)}


def dump_due(state: dict, now_local: datetime) -> bool:
    """Once a day, at or after DUMP_HOUR server time."""
    return now_local.hour >= DUMP_HOUR and state.get("dump_day") != now_local.strftime("%Y-%m-%d")


# --- the report -------------------------------------------------------------------------


class Collector:
    """Builds each report's reading; slow parts are refreshed on their own
    cadence (SLOW) and repeated in between."""

    def __init__(self) -> None:
        self.prev_cpu: tuple[int, int] | None = None
        self.prev_net: tuple[float, tuple[int, int]] | None = None
        self.cache: dict[str, tuple[float, object]] = {}
        self.cdir = compose_dir()
        self.data_dir = mount_source(CRM_CONTAINER, "/var/www/html/data")
        self.last_errors_hash = ""
        self.started_at = iso(utcnow())

    def _slow(self, key: str, fn):
        at, value = self.cache.get(key, (0.0, None))
        if time.monotonic() - at >= SLOW[key] or value is None:
            try:
                value = fn()
            except Exception as exc:  # noqa: BLE001 — one bad part never sinks the report
                value = {"error": str(exc)[:300]}
            self.cache[key] = (time.monotonic(), value)
        return value

    def reading(self, state: dict) -> dict:
        now_cpu = cpu_times()
        iface = default_interface()
        counters = net_counters(iface)
        now_net = (time.monotonic(), counters) if counters else None
        r: dict = {
            "taken_at": iso(utcnow()),
            "host": host(),
            "cpu_percent": cpu_percent(self.prev_cpu, now_cpu),
            "memory": memory(),
            "disks": disks(),
            "network": net_rate(self.prev_net, now_net, iface),
            "containers": containers(),
            "jobs": self._slow("jobs", jobs),
            "certificate": self._slow("certificate", lambda: certificate(self.cdir)),
            "updates": self._slow("updates", updates),
            "ssh_failures_1h": self._slow("ssh", ssh_failures),
            "upload": self._slow("upload", lambda: upload(self.data_dir)),
            "dump": dump_status(state),
            "addresses": self._slow("addresses", addresses),
            "ports": self._slow("ports", ports),
            "crm_admins": self._slow("admins", crm_admins),
            "actions_allowed": allowed_actions(),
            "agent": {"version": AGENT_VERSION, "started_at": self.started_at},
        }
        self.prev_cpu = now_cpu
        self.prev_net = now_net
        errors = self._slow("errors", lambda: error_lines(self.data_dir))
        digest = hashlib.sha256(json.dumps(errors).encode()).hexdigest()[:16]
        r["errors"] = {"hash": digest}
        if digest != self.last_errors_hash:
            r["errors"]["lines"] = errors
        return r

    def sent(self, reading: dict) -> None:
        if "lines" in reading.get("errors", {}):
            self.last_errors_hash = reading["errors"]["hash"]


def post(url: str, payload: dict, token: str | None) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": f"cbm-server-agent/{AGENT_VERSION}"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30, context=ssl.create_default_context()) as resp:
        return json.loads(resp.read().decode("utf-8") or "{}")


# --- the action menu (§ 5.3, phase 3) --------------------------------------------------

_TAG = re.compile(r"^(\d+)\.(\d+)\.(\d+)-fpm$")
_CONTAINER = re.compile(r"^espocrm[a-z0-9-]*$")
PHP_SERVICES = ("espocrm", "espocrm-daemon", "espocrm-websocket")


def allowed_actions() -> list[str]:
    """The actions this server allows (SA8). No file: all of them."""
    try:
        with open(ACTIONS_CONF, encoding="utf-8") as fh:
            lines = [x.split("#", 1)[0].strip() for x in fh]
    except OSError:
        return list(ALL_ACTIONS)
    return [a for a in ALL_ACTIONS if a in set(lines)]


def _tail(text: str, lines: int = 200) -> str:
    return "\n".join(text.splitlines()[-lines:])


def act_restart_container(params: dict, ctx: "Collector") -> tuple[bool, str]:
    name = str(params.get("container") or "")
    names = {c["name"] for c in containers() if "name" in c}
    if not _CONTAINER.match(name) or name not in names:
        return False, f"{name or '(none)'} is not one of this server's CRM containers."
    code, out = run(["docker", "restart", name], timeout=300)
    return code == 0, out


def act_clear_cache_rebuild(params: dict, ctx: "Collector") -> tuple[bool, str]:
    outs = []
    for cmd in ("clear-cache", "rebuild"):
        code, out = run(["docker", "exec", "-u", "www-data", "-w", "/var/www/html", CRM_CONTAINER,
                         "php", "command.php", cmd], timeout=900)
        outs.append(f"$ {cmd}\n{out}")
        if code != 0:
            return False, "\n".join(outs)
    return True, "\n".join(outs)


def _image_tag(name: str) -> str:
    code, out = run(["docker", "inspect", "--format", "{{.Config.Image}}", name])
    return out.strip().split(":")[-1] if code == 0 else ""


# EspoCRM 10's start-up, read from its image's docker-entrypoint.sh (10.1.5)
# and php-fpm: plan phase 8, SA16.
LOG_READY = "ready to handle connections"
LOG_MIGRATION_FAILED = "Migration failed"
LOG_INSTALL = 'Running "install" action'
READY_WAIT = 900
POLL = 5
# app-check lines that never decide (SA16): cron is off on purpose on some servers.
APP_CHECK_IGNORED = ("Cron is enabled",)
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def _wait(seconds: float) -> None:
    time.sleep(seconds)


def _patch_refusal(cur: "re.Match", new: "re.Match") -> str | None:
    """None when ``new`` is a later patch or a later minor version of the
    same major (SA15); otherwise the refusal in words."""
    c, n = tuple(int(x) for x in cur.group(1, 2, 3)), tuple(int(x) for x in new.group(1, 2, 3))
    if n[0] != c[0]:
        return (f"Refused: {new.group(0)} is a new major version of {cur.group(0)}; "
                "a major version is upgraded by hand, not by the button.")
    if n <= c:
        return f"Refused: {new.group(0)} is not later than {cur.group(0)}."
    return None


def app_check_failures(text: str) -> tuple[list[str], list[str]]:
    """EspoCRM's ``app-check`` output as (every line read, the failing lines
    that decide). Its lines read "Database: OK" or "Database: FAIL"."""
    lines, failing = [], []
    for raw in _ANSI.sub("", text).splitlines():
        line = raw.strip()
        if not (line.endswith(": OK") or line.endswith(": FAIL")):
            continue
        lines.append(line)
        if line.endswith(": FAIL") and not line.startswith(APP_CHECK_IGNORED):
            failing.append(line)
    return lines, failing


def _empty_folder(path: str) -> None:
    for name in os.listdir(path):
        full = os.path.join(path, name)
        if os.path.isdir(full) and not os.path.islink(full):
            shutil.rmtree(full)
        else:
            os.remove(full)


def act_crm_patch(params: dict, ctx: "Collector") -> tuple[bool, str]:
    """Move the CRM to a later patch or minor version (plan phase 8)."""
    tag = str(params.get("tag") or "")
    new = _TAG.match(tag)
    cur = _TAG.match(_image_tag(CRM_CONTAINER))
    if not new or not cur:
        return False, f"Refused: the release must look like 10.1.6-fpm, and the CRM's own must too (it is {_image_tag(CRM_CONTAINER) or 'unreadable'})."
    refusal = _patch_refusal(cur, new)
    if refusal:
        return False, refusal
    if not ctx.cdir:
        return False, "Refused: the CRM's compose folder was not found."
    if not ctx.data_dir:
        return False, "Refused: the CRM's data folder was not found, so its cache cannot be emptied."
    code, services = run(["docker", "compose", "config", "--services"], cwd=ctx.cdir)
    missing = [s for s in PHP_SERVICES if s not in services.split()]
    if code != 0 or missing:
        return False, f"Refused: the compose file lacks the services {', '.join(missing) or '?'}."
    out_lines: list[str] = []

    def done(ok: bool, words: str) -> tuple[bool, str]:
        out_lines.append(words)
        return ok, "\n".join(out_lines)

    # 1. The new image, while the CRM still runs.
    code, out = run(["docker", "compose", "pull", *PHP_SERVICES], timeout=1800, cwd=ctx.cdir)
    out_lines.append(_tail(out, 20))
    if code != 0:
        return done(False, f"Could not download {tag}; nothing was changed.")
    # 2. The compose file, saved first and checked after.
    compose = os.path.join(ctx.cdir, "docker-compose.yml")
    backup = f"{compose}.pre-agent-{utcnow():%Y%m%d-%H%M%S}"
    shutil.copy2(compose, backup)
    with open(compose, encoding="utf-8") as fh:
        text = fh.read()
    text2, n = re.subn(r"(image:\s*espocrm/espocrm:)\S+", r"\g<1>" + tag, text)
    with open(compose, "w", encoding="utf-8") as fh:
        fh.write(text2)
    code, out = run(["docker", "compose", "config", "-q"], cwd=ctx.cdir)
    if code != 0:
        shutil.copy2(backup, compose)
        return done(False, "Refused: the changed compose file did not parse; the saved one is back "
                           f"and nothing was restarted. {out.strip()[-300:]}")
    out_lines.append(f"Compose file saved as {backup}; {n} image lines now {tag}.")

    def restore_old(words: str) -> tuple[bool, str]:
        shutil.copy2(backup, compose)
        code, out = run(["docker", "compose", "up", "-d", "--no-deps", *PHP_SERVICES],
                        timeout=300, cwd=ctx.cdir)
        started = "started again" if code == 0 else f"NOT started again ({out.strip()[-200:]})"
        return done(False, f"{words} The old release is back in the compose file and the CRM was {started}.")

    # 3. The cache guard (SA17): stopped, cache emptied, proven installed.
    run(["docker", "compose", "stop", "espocrm-daemon", "espocrm-websocket", CRM_CONTAINER],
        timeout=180, cwd=ctx.cdir)
    cache = os.path.join(ctx.data_dir, "cache")
    try:
        if os.path.isdir(cache):
            _empty_folder(cache)
    except OSError as exc:
        return restore_old(f"EspoCRM's cache could not be emptied ({exc}).")
    code, out = run(["docker", "compose", "run", "--rm", "--no-deps", "-T", "--entrypoint",
                     "bin/command", CRM_CONTAINER, "config:get", "isInstalled"],
                    timeout=180, cwd=ctx.cdir)
    answer = (out.strip().splitlines() or [""])[-1].strip()
    if answer == "false":
        return restore_old(f"EspoCRM {tag} did not report the CRM installed, so it was not started: "
                           "it would have run its install action.")
    if answer != "true":
        # Seen 12-06-26: an image damaged on disk ("exec format error").
        return restore_old(f"EspoCRM {tag} did not run here (it said '{answer[:120]}'), so it was "
                           "not started; its image may be damaged: remove it on the server and try again.")
    out_lines.append("Cache emptied; EspoCRM reports the CRM installed.")
    # 4. The CRM alone (never its database: --no-deps), then its start-up read.
    since = iso(utcnow() - timedelta(seconds=5)) or ""
    code, out = run(["docker", "compose", "up", "-d", "--no-deps", CRM_CONTAINER],
                    timeout=300, cwd=ctx.cdir)
    if code != 0:
        return done(False, f"The CRM container did not start on {tag}: {out.strip()[-300:]} "
                           "The way back is the snapshot taken before this action.")
    deadline, state, logs = time.monotonic() + READY_WAIT, "", ""
    while time.monotonic() < deadline:
        _, logs = run(["docker", "logs", "--since", since, CRM_CONTAINER], timeout=30)
        if LOG_INSTALL in logs:
            state = "install"
            break
        if LOG_MIGRATION_FAILED in logs:
            state = "migration"
            break
        if LOG_READY in logs:
            state = "ready"
            break
        _wait(POLL)
    useful = [ln for ln in logs.splitlines() if "NOTICE" not in ln or LOG_READY in ln]
    out_lines.append(_tail("\n".join(useful), 12))
    if state == "install":
        return done(False, "EspoCRM ran its install action instead of its upgrade: restore the "
                           "snapshot taken before this action.")
    if state == "migration":
        return done(False, f"EspoCRM could not move the database to {tag}: customizations may be "
                           "incompatible. The way back is the snapshot taken before this action.")
    if state != "ready":
        return done(False, f"EspoCRM did not say it was ready within {READY_WAIT // 60} minutes.")
    code, health = run(["docker", "inspect", "--format",
                        "{{if .State.Health}}{{.State.Health.Status}}{{end}}", CRM_CONTAINER])
    out_lines.append(f"{CRM_CONTAINER} is ready on {tag}"
                     + (f" (its health check reads {health.strip()})." if health.strip() else "."))
    # 5. The other two PHP containers, then nginx, which keeps the old address.
    code, out = run(["docker", "compose", "up", "-d", "--no-deps", "--force-recreate",
                     "espocrm-websocket", "espocrm-daemon"], timeout=300, cwd=ctx.cdir)
    if code != 0:
        return done(False, f"The websocket and daemon containers did not start: {out.strip()[-300:]}")
    code, out = run(["docker", "restart", NGINX_CONTAINER], timeout=120)
    if code != 0:
        return done(False, f"{NGINX_CONTAINER} did not restart, so the CRM may answer 502 until it "
                           f"is restarted: {out.strip()[-200:]}")
    out_lines.append(f"{NGINX_CONTAINER} restarted.")
    # 6. EspoCRM's own check (SA16), then the version.
    _wait(POLL)
    code, out = run(["docker", "exec", CRM_CONTAINER, "bin/command", "app-check"], timeout=120)
    lines, failing = app_check_failures(out)
    if not lines:
        return done(False, f"EspoCRM's app-check gave no answer: {out.strip()[-300:]}")
    out_lines.append("app-check: " + "; ".join(lines))
    if failing:
        return done(False, "EspoCRM's app-check failed: " + "; ".join(failing) + ".")
    code, out = run(["docker", "exec", CRM_CONTAINER, "bin/command", "config:get", "version"])
    want = tag.split("-")[0]
    if out.strip() != want:
        return done(False, f"The CRM reports version {out.strip()[:40] or 'nothing'}, not {want}.")
    return done(True, f"The CRM runs EspoCRM {want}.")


def act_os_updates(params: dict, ctx: "Collector") -> tuple[bool, str]:
    env = {"DEBIAN_FRONTEND": "noninteractive"}
    code, out = run(["apt-get", "update"], timeout=600, env=env)
    if code != 0:
        return False, _tail(out)
    if params.get("mode") == "all":
        args = ["apt-get", "-y", "-o", "Dpkg::Options::=--force-confdef",
                "-o", "Dpkg::Options::=--force-confold", "upgrade"]
    else:
        args = ["unattended-upgrade", "-v"]
    code, out2 = run(args, timeout=3600, env=env)
    note = "\nA reboot is needed to finish." if os.path.exists("/var/run/reboot-required") else ""
    return code == 0, _tail(out2) + note


def act_clean_disk(params: dict, ctx: "Collector") -> tuple[bool, str]:
    before = shutil.disk_usage("/").used
    outs = []
    for args in (["docker", "image", "prune", "-af", "--filter", "until=168h"],
                 ["journalctl", "--vacuum-time=14d"], ["apt-get", "clean"]):
        code, out = run(args, timeout=900)
        outs.append(f"$ {' '.join(args)}\n{_tail(out, 20)}")
    freed = (before - shutil.disk_usage("/").used) / 1e9
    outs.append(f"Freed {freed:.1f} GB on /.")
    return True, "\n".join(outs)


def act_renew_certificate(params: dict, ctx: "Collector") -> tuple[bool, str]:
    script = os.path.join(ctx.cdir or "", "command.sh")
    if not ctx.cdir or not os.access(script, os.X_OK):
        return False, "Refused: this server has no certificate renewal command the agent knows (command.sh cert-renew)."
    code, out = run([script, "cert-renew"], timeout=900, cwd=ctx.cdir)
    if code != 0:
        return False, _tail(out)
    code2, out2 = run(["docker", "exec", "espocrm-nginx", "nginx", "-s", "reload"])
    return code2 == 0, _tail(out) + "\n" + out2


def act_fix_upload_owner(params: dict, ctx: "Collector") -> tuple[bool, str]:
    if not ctx.data_dir:
        return False, "Refused: the CRM's data folder was not found."
    path = os.path.join(ctx.data_dir, "upload")
    code, out = run(["chown", "-R", f"{WEB_UID}:{WEB_UID}", path], timeout=900)
    return code == 0, out or f"{path} now belongs to user {WEB_UID}."


ACTION_FUNCS = {"restart_container": act_restart_container,
                "clear_cache_rebuild": act_clear_cache_rebuild, "crm_patch": act_crm_patch,
                "os_updates": act_os_updates, "clean_disk": act_clean_disk,
                "renew_certificate": act_renew_certificate, "fix_upload_owner": act_fix_upload_owner}


class Runner:
    """Runs handed-out actions one at a time on a background thread."""

    def __init__(self, ctx: Collector) -> None:
        self.ctx = ctx
        self.queue: "queue.Queue[dict]" = queue.Queue()
        self.lock = threading.Lock()
        self.results: list[dict] = []
        self.seen: set = set()
        self.urgent = threading.Event()
        self.flushed = threading.Event()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def submit(self, action: dict) -> None:
        key = (action.get("id"), action.get("step"))
        if key in self.seen:
            return
        self.seen.add(key)
        self.queue.put(action)

    def drain(self) -> list[dict]:
        with self.lock:
            out, self.results = self.results, []
        return out

    def _done(self, result: dict) -> None:
        with self.lock:
            self.results.append(result)

    def _loop(self) -> None:
        while True:
            a = self.queue.get()
            try:
                self._done(execute(a, self.ctx, self))
            except Exception as exc:  # noqa: BLE001 — a crashed action is a failed action
                self._done({"id": a.get("id"), "step": a.get("step"), "state": "failed",
                            "output": f"The agent failed: {exc}"})

    def reboot_after_report(self) -> None:
        """Send the result first, then reboot (the application holds the
        silence alarm for 10 minutes)."""
        self.flushed.clear()
        self.urgent.set()
        self.flushed.wait(timeout=120)
        time.sleep(3)
        run(["systemctl", "reboot"])


def execute(a: dict, ctx: Collector, runner: Runner | None = None) -> dict:
    name, step, params = a.get("action", ""), a.get("step"), a.get("params") or {}
    base = {"id": a.get("id"), "step": step}
    if step == "dump":
        st: dict = {}
        res = write_dump(st, "before-" + name.replace("_", "-"))
        if res.get("ok"):
            return {**base, "state": "finished", "dump_path": res["path"],
                    "output": f"Database copy {res['path']} ({res['bytes'] // 1_000_000} MB)."}
        return {**base, "state": "failed", "output": res.get("error", "")}
    if name not in allowed_actions():
        return {**base, "state": "refused",
                "output": f"{name} is switched off on this server ({ACTIONS_CONF})."}
    if name == "reboot":
        result = {**base, "state": "finished", "output": "Rebooting now."}
        if runner is not None:
            runner._done(result)
            threading.Thread(target=runner.reboot_after_report, daemon=True).start()
            return {"id": None}
        return result
    fn = ACTION_FUNCS.get(name)
    if fn is None:
        return {**base, "state": "refused", "output": f"{name} is not on this agent's menu."}
    ok, output = fn(params, ctx)
    state = "finished" if ok else ("refused" if output.startswith("Refused:") else "failed")
    return {**base, "state": state, "output": _tail(output)}


def once(cfg: dict, state: dict, collector: Collector, runner: Runner | None = None) -> dict:
    """One report: send the reading, take a token on enrollment, answer any
    actions. Returns the application's answer."""
    reading = collector.reading(state)
    fresh = [r for r in (runner.drain() if runner else []) if r.get("id")]
    payload: dict = {"agent_version": AGENT_VERSION, "reading": reading,
                     "action_results": state.pop("pending_results", []) + fresh}
    token = cfg.get("token")
    if not token and cfg.get("enrollment_code"):
        payload["enrollment_code"] = cfg["enrollment_code"]
    try:
        answer = post(cfg["app_url"].rstrip("/") + "/servers/api/agent/report", payload, token)
    except Exception:
        state["pending_results"] = payload["action_results"] + state.get("pending_results", [])
        raise
    collector.sent(reading)
    if answer.get("token"):
        cfg["token"] = answer["token"]
        cfg.pop("enrollment_code", None)
        save_json(CONFIG_PATH, cfg)
        log("enrolled: token received and saved")
    if runner is not None:
        runner.flushed.set()
    for action in answer.get("actions", []) or []:
        if runner is None:
            state["pending_results"] = state.get("pending_results", []) + [
                {"id": action.get("id"), "step": action.get("step"), "state": "refused",
                 "output": "This agent is not running its action menu."}]
        else:
            runner.submit(action)
    return answer


def main() -> int:
    cfg = load_json(CONFIG_PATH)
    if not cfg.get("app_url") or not (cfg.get("token") or cfg.get("enrollment_code")):
        log(f"not configured: {CONFIG_PATH} needs app_url and a token or enrollment_code")
        return 78
    state = load_json(STATE_PATH)
    collector = Collector()
    runner = Runner(collector)

    def _term(*_a):
        global _stop
        _stop = True

    signal.signal(signal.SIGTERM, _term)
    signal.signal(signal.SIGINT, _term)
    log(f"agent {AGENT_VERSION} started; reporting to {cfg['app_url']}")
    interval = INTERVAL
    while not _stop:
        started = time.monotonic()
        if dump_due(state, datetime.now()):
            state["dump_day"] = datetime.now().strftime("%Y-%m-%d")
            write_dump(state)
        try:
            answer = once(cfg, state, collector, runner)
            interval = max(30, min(int(answer.get("interval") or INTERVAL), 600))
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                log(f"the application refused this agent ({exc.code}); it was removed or its "
                    "enrollment code has expired. Stopping.")
                save_json(STATE_PATH, state)
                return 77
            log(f"report failed: HTTP {exc.code}")
        except Exception as exc:  # noqa: BLE001 — keep reporting
            log(f"report failed: {exc}")
        save_json(STATE_PATH, state)
        while not _stop and time.monotonic() - started < interval:
            if runner.urgent.is_set():
                runner.urgent.clear()
                break
            time.sleep(1)
    log("agent stopped")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--once":
        # A dry look at one reading, printed, nothing sent (install check).
        st = load_json(STATE_PATH)
        print(json.dumps(Collector().reading(st), indent=2))
        sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "--dump-now":
        st = load_json(STATE_PATH)
        result = write_dump(st, "manual")
        save_json(STATE_PATH, st)
        print(json.dumps(result))
        sys.exit(0 if result.get("ok") else 1)
    sys.exit(main())
