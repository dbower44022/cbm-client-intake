"""Server Administration — the rules (prds/server-admin-plan.md).

Phase 1: enrolling a server, taking the agent's reports, judging each
server's state in words, the silence alarm (SA2) and the hourly roll-up of
readings (SA6). The page, the DigitalOcean API and the alerts on readings
are phase 2; the action menu is phase 3.

Tokens and enrollment codes are never stored, only their SHA-256 hashes.
"""

from __future__ import annotations

import hashlib
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

log = logging.getLogger("cbm_intake.servers")

APP = "Server Administration"
CODE_MINUTES = 30
INTERVAL = 60
#: The agent program the application serves and installs.
AGENT_PATH = Path(__file__).resolve().parent.parent / "server_agent" / "cbm_server_agent.py"
INSTALL_PATH = Path(__file__).resolve().parent.parent / "server_agent" / "install.sh"
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I

# The thresholds § 5.4 names; phase 2 sends alerts on them, phase 1 shows them.
DISK_AMBER = 85.0
DISK_RED = 95.0
CERT_DAYS = 14
JOBS_MINUTES = 15
DUMP_DAYS = 2
WEB_UID = 33


class ReportRefused(Exception):
    """The agent's report is not accepted; ``status`` is the HTTP answer."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _now() -> datetime:
    return datetime.now(timezone.utc)


def digest(secret: str) -> str:
    return hashlib.sha256(secret.strip().encode("utf-8")).hexdigest()


def new_code() -> str:
    """A one-time enrollment code, typed or pasted on the server:
    three groups of four, such as K7QM-2XPA-9RTE."""
    raw = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(12))
    return f"{raw[:4]}-{raw[4:8]}-{raw[8:]}"


def agent_source() -> bytes:
    return AGENT_PATH.read_bytes()


def agent_version() -> str:
    m = re.search(rb'^AGENT_VERSION = "([^"]+)"', agent_source(), re.M)
    return m.group(1).decode() if m else ""


def install_script(app_url: str) -> str:
    """The install script with this application's address and the agent's
    checksum filled in."""
    text = INSTALL_PATH.read_text(encoding="utf-8")
    return (text.replace("__APP_URL__", app_url.rstrip("/"))
            .replace("__AGENT_SHA256__", hashlib.sha256(agent_source()).hexdigest()))


def install_command(app_url: str, code: str) -> str:
    return (f"curl -fsSL {app_url.rstrip('/')}/servers/api/agent/install.sh "
            f"| bash -s -- {code}")


# --- enrollment -----------------------------------------------------------------------


def clean_name(name: str) -> str:
    name = re.sub(r"\s+", " ", (name or "").strip())
    if not name:
        raise ValueError("Give the server a name, such as Cleveland production CRM.")
    if len(name) > 120:
        raise ValueError("A server's name can be at most 120 characters.")
    return name


async def add_server(store: Any, name: str, actor: str,
                     now: Optional[datetime] = None) -> tuple[dict[str, Any], str]:
    """A new server waiting for its agent; returns it and its one-time code."""
    when = now or _now()
    taken = {s["name"].lower() for s in await store.list_servers()}
    name = clean_name(name)
    if name.lower() in taken:
        raise ValueError(f"A server named {name} is already listed. Give this one another name.")
    code = new_code()
    server = await store.create_server(name, digest(code), when + timedelta(minutes=CODE_MINUTES),
                                       created_by=actor, now=when)
    return server, code


async def renew_code(store: Any, server_id: str,
                     now: Optional[datetime] = None) -> tuple[dict[str, Any], str]:
    """A fresh code for a server whose agent has not reported yet."""
    server = await store.get_server(server_id)
    if not server or server.get("removed_at"):
        raise LookupError("That server is not listed.")
    if server.get("token_hash"):
        raise ValueError(f"{server['name']} is already connected; it needs no code.")
    code = new_code()
    await store.new_code(server_id, digest(code), (now or _now()) + timedelta(minutes=CODE_MINUTES))
    return server, code


# --- the agent's report -----------------------------------------------------------------


async def take_report(store: Any, authorization: str, payload: dict[str, Any],
                      alert: Optional[Callable[[str], Awaitable[None]]] = None,
                      now: Optional[datetime] = None) -> dict[str, Any]:
    """Accept one report. The agent proves who it is with its token, or on its
    first report with its enrollment code, which is traded for a token here."""
    when = now or _now()
    answer: dict[str, Any] = {"actions": [], "interval": INTERVAL}
    token = ""
    if authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if token:
        server = await store.find_by_token(digest(token))
        if not server:
            raise ReportRefused(401, "This agent is not connected to this application.")
    else:
        code = str(payload.get("enrollment_code") or "").strip().upper()
        server = await store.find_by_code(digest(code)) if code else None
        if not server:
            raise ReportRefused(401, "The enrollment code is not known.")
        expires = server.get("enroll_expires_at")
        if expires is None or expires <= when:
            raise ReportRefused(401, "The enrollment code has expired. Make a new one on the page.")
        token = secrets.token_urlsafe(32)
        await store.enroll(server["id"], digest(token), now=when)
        answer["token"] = token
        log.info("server administration: %s enrolled", server["name"])

    reading = payload.get("reading")
    if not isinstance(reading, dict):
        raise ReportRefused(400, "The report carries no reading.")
    errors = None
    err = reading.get("errors")
    if isinstance(err, dict) and isinstance(err.get("lines"), list):
        errors = [str(x)[:400] for x in err["lines"][:50]]
        reading = {**reading, "errors": {"hash": err.get("hash", "")}}
    await store.record_report(server["id"], reading, str(payload.get("agent_version") or ""),
                              errors=errors, now=when)
    if server.get("silence_alerted_at"):
        await store.set_silence(server["id"], None)
        if alert:
            await alert(f"Server Administration: {server['name']} is reporting again "
                        f"(silent since {_clock(server.get('last_report_at'))}).")
    return answer


# --- the state in words ----------------------------------------------------------------------


def _parse(stamp: Any) -> Optional[datetime]:
    if isinstance(stamp, datetime):
        return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)
    if not stamp:
        return None
    try:
        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None


def _clock(stamp: Any) -> str:
    d = _parse(stamp)
    return d.strftime("%m-%d-%y %H:%M UTC") if d else "never"


def judge(server: dict[str, Any], silence_minutes: int, latest_agent: str = "",
          now: Optional[datetime] = None) -> dict[str, Any]:
    """The server's state as a colour and the reasons in words, worst first."""
    when = now or _now()
    if not server.get("token_hash"):
        expires = _parse(server.get("enroll_expires_at"))
        if expires and expires > when:
            return {"level": "waiting", "reasons": [
                f"Waiting for its agent. The code lasts until {_clock(expires)}."]}
        return {"level": "waiting", "reasons": [
            "Waiting for its agent. Its code has expired; make a new one."]}
    red: list[str] = []
    amber: list[str] = []
    last = _parse(server.get("last_report_at"))
    if not last or when - last > timedelta(minutes=max(silence_minutes, 1)):
        red.append(f"Silent: no report since {_clock(last)}.")
    r = server.get("last_reading") or {}
    for c in r.get("containers") or []:
        if c.get("state") not in (None, "running"):
            red.append(f"Container {c.get('name')} is {c.get('state')}.")
        elif c.get("health") == "unhealthy":
            red.append(f"Container {c.get('name')} is running but unhealthy.")
    for d in r.get("disks") or []:
        pct = float(d.get("percent") or 0)
        if pct >= DISK_RED:
            red.append(f"Disk {d.get('mount')} is {pct:.0f}% full.")
        elif pct >= DISK_AMBER:
            amber.append(f"Disk {d.get('mount')} is {pct:.0f}% full.")
    jobs = r.get("jobs") or {}
    if jobs.get("ok") is False:
        amber.append("The CRM's scheduled jobs could not be read.")
    else:
        ran = _parse(jobs.get("last_run_at"))
        if jobs and (not ran or when - ran > timedelta(minutes=JOBS_MINUTES)):
            red.append(f"The CRM's scheduled jobs last ran {_clock(ran)}.")
        if int(jobs.get("overdue") or 0) > 0:
            amber.append(f"{jobs['overdue']} CRM jobs are overdue.")
    for f in (r.get("certificate") or {}).get("files") or []:
        left = f.get("days_left")
        if left is not None and left < CERT_DAYS:
            (red if left < 3 else amber).append(f"The certificate expires in {left} days.")
    dump = r.get("dump") or {}
    newest = _parse(dump.get("newest_at"))
    if not newest:
        amber.append("No database copy has been written yet.")
    elif when - newest > timedelta(days=DUMP_DAYS):
        amber.append(f"The newest database copy is from {_clock(newest)}.")
    if dump.get("last_error"):
        amber.append("The last database copy failed.")
    upd = r.get("updates") or {}
    if int(upd.get("security") or 0):
        amber.append(f"{upd['security']} security updates are waiting.")
    if upd.get("reboot_required"):
        amber.append("The server needs a reboot to finish its updates.")
    up = r.get("upload") or {}
    if up.get("ok") is False:
        amber.append(f"The CRM's upload folder belongs to user {up.get('uid')}, not the web "
                     f"user ({WEB_UID}); uploads will fail.")
    if latest_agent and server.get("agent_version") and server["agent_version"] != latest_agent:
        amber.append(f"The agent is version {server['agent_version']}; {latest_agent} is available.")
    level = "red" if red else "amber" if amber else "green"
    return {"level": level, "reasons": red + amber or ["All readings are normal."]}


def public_server(server: dict[str, Any], silence_minutes: int, latest_agent: str,
                  now: Optional[datetime] = None) -> dict[str, Any]:
    """What the page receives: never a hash."""
    keep = ("id", "name", "droplet_id", "created_at", "created_by", "enrolled_at",
            "last_report_at", "agent_version", "last_reading", "last_errors", "enroll_expires_at")
    out = {k: server.get(k) for k in keep}
    out["connected"] = bool(server.get("token_hash"))
    out["state"] = judge(server, silence_minutes, latest_agent, now)
    return out


# --- the worker's jobs -------------------------------------------------------------------------


async def silence_check(store: Any, silence_minutes: int,
                        alert: Callable[[str], Awaitable[None]],
                        now: Optional[datetime] = None) -> int:
    """One alert per server that has gone quiet (SA2); the all-clear is sent
    when its next report arrives (``take_report``). Returns alerts sent."""
    when = now or _now()
    sent = 0
    for s in await store.list_servers():
        if not s.get("token_hash") or s.get("silence_alerted_at"):
            continue
        last = _parse(s.get("last_report_at"))
        if last and when - last <= timedelta(minutes=max(silence_minutes, 1)):
            continue
        await alert(f"Server Administration: {s['name']} has sent no report since "
                    f"{_clock(last)}. The server, its agent or its connection to this "
                    "application may be down.")
        await store.set_silence(s["id"], when)
        sent += 1
    return sent


def _figures(readings: list[dict[str, Any]]) -> dict[str, Any]:
    def avg(xs: list[float]) -> Optional[float]:
        return round(sum(xs) / len(xs), 1) if xs else None

    cpu = [float(r["cpu_percent"]) for r in readings if r.get("cpu_percent") is not None]
    mem = [float((r.get("memory") or {}).get("used_mb") or 0) for r in readings if r.get("memory")]
    load = [float(((r.get("host") or {}).get("load") or [0])[0]) for r in readings if r.get("host")]
    disk = [max([float(d.get("percent") or 0) for d in r.get("disks") or []] or [0]) for r in readings]
    return {"count": len(readings), "cpu_avg": avg(cpu), "cpu_max": max(cpu) if cpu else None,
            "mem_used_avg_mb": avg(mem), "mem_used_max_mb": max(mem) if mem else None,
            "load1_avg": avg(load), "disk_max_percent": max(disk) if disk else None}


async def roll_up(store: Any, now: Optional[datetime] = None) -> int:
    """Average each complete hour of readings into one hourly row (SA6), then
    prune. Returns the hours written."""
    when = now or _now()
    this_hour = when.replace(minute=0, second=0, microsecond=0)
    floor = this_hour - timedelta(days=7)
    written = 0
    for s in await store.list_servers():
        last = await store.last_hour_rolled(s["id"])
        start = max(_parse(last) + timedelta(hours=1), floor) if last else floor
        if start >= this_hour:
            continue
        buckets: dict[datetime, list[dict[str, Any]]] = {}
        for row in await store.readings(s["id"], start, this_hour):
            taken = _parse(row["taken_at"])
            if taken:
                buckets.setdefault(taken.replace(minute=0, second=0, microsecond=0), []).append(row["reading"])
        for hour in sorted(buckets):
            await store.save_hour(s["id"], hour, _figures(buckets[hour]))
            written += 1
    await store.prune(now=when)
    return written
