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

Phase 1 runs no actions: any action the application sends is answered
"refused — not built yet" (the action menu is phase 3, § 5.3).
"""

from __future__ import annotations

import glob
import gzip
import hashlib
import json
import os
import platform
import re
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

AGENT_VERSION = "1.1.0"

CONFIG_PATH = os.environ.get("CBM_AGENT_CONFIG", "/etc/cbm-agent/agent.json")
STATE_PATH = os.environ.get("CBM_AGENT_STATE", "/var/lib/cbm-agent/state.json")
DUMP_DIR = "/var/backups/cbm-crm"
DUMP_KEEP = 7
DUMP_HOUR = 2
DB_CONTAINER = "espocrm-db"
CRM_CONTAINER = "espocrm"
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


def run(args: list[str], timeout: int = TIMEOUT, input_bytes: bytes | None = None) -> tuple[int, str]:
    """Run a command, never through a shell; (exit code, stdout+stderr)."""
    try:
        p = subprocess.run(args, input=input_bytes, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=timeout)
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
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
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
        r: dict = {
            "taken_at": iso(utcnow()),
            "host": host(),
            "cpu_percent": cpu_percent(self.prev_cpu, now_cpu),
            "memory": memory(),
            "disks": disks(),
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
            "agent": {"version": AGENT_VERSION, "started_at": self.started_at},
        }
        self.prev_cpu = now_cpu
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


def once(cfg: dict, state: dict, collector: Collector) -> dict:
    """One report: send the reading, take a token on enrollment, answer any
    actions. Returns the application's answer."""
    reading = collector.reading(state)
    payload: dict = {"agent_version": AGENT_VERSION, "reading": reading,
                     "action_results": state.pop("pending_results", [])}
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
    results = []
    for action in answer.get("actions", []) or []:
        # Phase 1: no action menu yet (§ 5.3, phase 3).
        results.append({"id": action.get("id"), "state": "refused",
                        "output": "This agent version runs no actions yet."})
    if results:
        state["pending_results"] = state.get("pending_results", []) + results
    return answer


def main() -> int:
    cfg = load_json(CONFIG_PATH)
    if not cfg.get("app_url") or not (cfg.get("token") or cfg.get("enrollment_code")):
        log(f"not configured: {CONFIG_PATH} needs app_url and a token or enrollment_code")
        return 78
    state = load_json(STATE_PATH)
    collector = Collector()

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
            answer = once(cfg, state, collector)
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
