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
    from . import actions as _actions

    await _actions.take_results(store, server, payload.get("action_results") or [], alert, now=when)
    answer["actions"] = await _actions.hand_out(store, server, now=when)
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


class Limits:
    """The thresholds of § 5.4, from the settings."""

    def __init__(self, settings: Any = None, **kw: Any) -> None:
        g = (lambda k, d: getattr(settings, k, d)) if settings is not None else (lambda k, d: d)
        self.silence_minutes = int(kw.get("silence_minutes", g("server_silence_minutes", 5)) or 5)
        self.disk = float(kw.get("disk", g("server_disk_alert_percent", DISK_AMBER)) or DISK_AMBER)
        self.cert_days = int(kw.get("cert_days", g("server_cert_alert_days", CERT_DAYS)) or CERT_DAYS)
        self.backup_days = int(kw.get("backup_days", g("server_backup_alert_days", DUMP_DAYS)) or DUMP_DAYS)
        self.update_days = int(kw.get("update_days", g("server_update_alert_days", 7)) or 7)


def conditions(server: dict[str, Any], limits: Limits, latest_agent: str = "",
               cloud: Optional[dict[str, Any]] = None,
               now: Optional[datetime] = None) -> list[dict[str, Any]]:
    """Everything wrong with a connected server, worst first. Each condition:
    ``key`` (stable, for the alert state), ``level`` (red / amber), ``text``,
    and ``alert`` (whether § 5.4 sends an email for it) with ``after``, the
    seconds it must last first. The page and the alerts share this list."""
    when = now or _now()
    out: list[dict[str, Any]] = []

    def add(key: str, level: str, text: str, alert: bool = False, after: int = 0) -> None:
        out.append({"key": key, "level": level, "text": text, "alert": alert, "after": after})

    last = _parse(server.get("last_report_at"))
    hold = _parse(server.get("silence_hold_until"))
    if hold and hold > when:
        add("rebooting", "amber", f"Rebooting: reports are expected again by {_clock(hold)}.")
    elif not last or when - last > timedelta(minutes=max(limits.silence_minutes, 1)):
        add("silent", "red", f"Silent: no report since {_clock(last)}.")
    r = server.get("last_reading") or {}
    for c in r.get("containers") or []:
        name = c.get("name")
        if c.get("state") not in (None, "running"):
            add(f"container:{name}", "red", f"Container {name} is {c.get('state')}.", True, 120)
        elif c.get("health") == "unhealthy":
            add(f"container:{name}", "red", f"Container {name} is running but unhealthy.", True, 120)
    for d in r.get("disks") or []:
        pct = float(d.get("percent") or 0)
        if pct >= max(limits.disk, DISK_RED):
            add(f"disk:{d.get('mount')}", "red", f"Disk {d.get('mount')} is {pct:.0f}% full.", True)
        elif pct >= limits.disk:
            add(f"disk:{d.get('mount')}", "amber", f"Disk {d.get('mount')} is {pct:.0f}% full.", True)
    jobs = r.get("jobs") or {}
    if jobs.get("ok") is False:
        add("jobs-unread", "amber", "The CRM's scheduled jobs could not be read.")
    elif jobs:
        ran = _parse(jobs.get("last_run_at"))
        if not ran or when - ran > timedelta(minutes=JOBS_MINUTES):
            add("jobs", "red", f"The CRM's scheduled jobs last ran {_clock(ran)}.", True)
        if int(jobs.get("overdue") or 0) > 0:
            add("jobs-overdue", "amber", f"{jobs['overdue']} CRM jobs are overdue.")
    cert = r.get("certificate") or {}
    for f in cert.get("files") or []:
        left = f.get("days_left")
        if left is not None and left < limits.cert_days:
            add("certificate", "red" if left < 3 else "amber",
                f"The certificate expires in {left} days.", True)
    renewal = cert.get("renewal") or {}
    if renewal and renewal.get("ok") is False:
        add("renewal", "amber", "The certificate's last renewal run did not end with Done.")
    dump = r.get("dump") or {}
    newest = _parse(dump.get("newest_at"))
    if not newest:
        add("dump", "amber", "No database copy has been written yet.", True, 6 * 3600)
    elif when - newest > timedelta(days=limits.backup_days):
        add("dump", "amber", f"The newest database copy is from {_clock(newest)}.", True)
    if dump.get("last_error"):
        add("dump-failed", "amber", "The last database copy failed.", True)
    upd = r.get("updates") or {}
    if int(upd.get("security") or 0):
        add("security-updates", "amber", f"{upd['security']} security updates are waiting.",
            True, limits.update_days * 86400)
    if upd.get("reboot_required"):
        add("reboot", "amber", "The server needs a reboot to finish its updates.")
    up = r.get("upload") or {}
    if up.get("ok") is False:
        add("upload", "amber", f"The CRM's upload folder belongs to user {up.get('uid')}, not the "
            f"web user ({WEB_UID}); uploads will fail.", True)
    if latest_agent and server.get("agent_version") and server["agent_version"] != latest_agent:
        add("agent", "amber", f"The agent is version {server['agent_version']}; {latest_agent} is "
            "available. Run the install command again without a code to update it.")
    if cloud is not None and cloud.get("stale"):
        add("do-stale", "amber", f"DigitalOcean's view is not current: last read {_clock(cloud.get('read_at'))}, "
            "and it could not be read just now.")
        cloud = None
    if cloud is not None:
        errs = cloud.get("errors") or {}
        if errs:
            add("do-unread", "amber", "DigitalOcean could not be read ("
                + ", ".join(sorted(errs)) + "): its token is refused or lacks a permission. "
                "Test the DigitalOcean integration in System Settings.")
        drop = cloud.get("droplet") or {}
        if drop and not drop.get("backups_on"):
            add("do-backups-off", "amber", "DigitalOcean's server backups are switched off for "
                "this droplet; the database copies are the only backup.")
        backups = cloud.get("backups")
        if drop.get("backups_on") and backups is not None:
            nb = _parse(backups[0]["created_at"]) if backups else None
            if not nb or when - nb > timedelta(days=max(limits.backup_days, 8)):
                add("do-backup", "amber", f"The newest DigitalOcean backup is from {_clock(nb)}.", True)
    return sorted(out, key=lambda c: 0 if c["level"] == "red" else 1)


def judge(server: dict[str, Any], limits: Any, latest_agent: str = "",
          now: Optional[datetime] = None, cloud: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """The server's state as a colour and the reasons in words, worst first."""
    if not isinstance(limits, Limits):
        limits = Limits(silence_minutes=limits)
    when = now or _now()
    if not server.get("token_hash"):
        expires = _parse(server.get("enroll_expires_at"))
        if expires and expires > when:
            return {"level": "waiting", "reasons": [
                f"Waiting for its agent. The code lasts until {_clock(expires)}."]}
        return {"level": "waiting", "reasons": [
            "Waiting for its agent. Its code has expired; make a new one."]}
    found = conditions(server, limits, latest_agent, cloud, when)
    level = ("red" if any(c["level"] == "red" for c in found)
             else "amber" if found else "green")
    return {"level": level, "reasons": [c["text"] for c in found] or ["All readings are normal."]}


def public_server(server: dict[str, Any], limits: Any, latest_agent: str,
                  now: Optional[datetime] = None,
                  cloud: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """What the page receives: never a hash."""
    keep = ("id", "name", "droplet_id", "created_at", "created_by", "enrolled_at",
            "last_report_at", "agent_version", "last_reading", "last_errors", "enroll_expires_at")
    out = {k: server.get(k) for k in keep}
    out["connected"] = bool(server.get("token_hash"))
    out["state"] = judge(server, limits, latest_agent, now, cloud)
    out["cloud"] = cloud
    return out


async def alert_check(store: Any, limits: Limits, latest_agent: str,
                      alert: Callable[[str], Awaitable[None]],
                      cloud: Optional[dict[str, dict[str, Any]]] = None,
                      now: Optional[datetime] = None) -> int:
    """The alerts on readings (§ 5.4): one email when a condition has lasted
    its ``after`` seconds, one when it clears. Silence has its own check.
    Returns emails sent."""
    when = now or _now()
    sent = 0
    for s in await store.list_servers():
        if not s.get("token_hash") or s.get("silence_alerted_at"):
            continue
        c = (cloud or {}).get(f"droplet:{s.get('droplet_id')}") if s.get("droplet_id") else None
        found = {x["key"]: x for x in conditions(s, limits, latest_agent, c, when)
                 if x["alert"]}
        state = dict(s.get("alert_state") or {})
        changed = False
        for key, cond in found.items():
            entry = state.get(key)
            if entry is None:
                entry = state[key] = {"since": when.isoformat(), "sent": False,
                                      "text": cond["text"]}
                changed = True
            since = _parse(entry["since"]) or when
            if not entry["sent"] and (when - since).total_seconds() >= cond["after"]:
                await alert(f"Server Administration: {s['name']}: {cond['text']}")
                entry["sent"] = True
                changed = True
                sent += 1
        for key in [k for k in state if k not in found]:
            if state[key].get("sent"):
                await alert(f"Server Administration: {s['name']}: resolved. It was: "
                            f"{state[key].get('text') or key}")
                sent += 1
            del state[key]
            changed = True
        if changed:
            await store.set_alert_state(s["id"], state)
    return sent


# --- the Set up panel (phase 5b) --------------------------------------------------------------


def setup_steps(settings: Any, servers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What setting Server Administration up still needs, in order. Each:
    ``key``, ``done``, ``text`` (in words) and ``where`` (``setup`` for the
    DigitalOcean sub-tab, ``add`` for the Add a server box, ``server``)."""
    in_use = bool(getattr(settings, "digitalocean_in_use", True))
    read = bool((getattr(settings, "do_api_token", "") or "").strip())
    snap = bool((getattr(settings, "do_snapshot_token", "") or "").strip())
    steps = []
    if in_use:
        steps.append({"key": "read_token", "done": read, "where": "setup",
                      "text": "Give the read-only DigitalOcean token, so the page can show the "
                              "server's backups, snapshots, firewall and spend."})
        steps.append({"key": "snapshot_token", "done": snap, "where": "setup",
                      "text": "Give the DigitalOcean snapshot token, so the actions that can change "
                              "data can take their snapshot first."})
    steps.append({"key": "server", "done": bool(servers), "where": "add",
                  "text": "Add the CRM server, and run the install command it gives as root on "
                          "the server."})
    for s in servers:
        if not s.get("token_hash"):
            steps.append({"key": f"connect:{s['id']}", "done": False, "where": "server",
                          "text": f"Run the install command on {s['name']}: its agent has not "
                                  "reported yet. Make a new code on its card if the last one expired."})
    return steps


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
        hold = _parse(s.get("silence_hold_until"))
        if hold and hold > when:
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


def _net(r: dict[str, Any], key: str) -> Optional[float]:
    v = (r.get("network") or {}).get(key)
    return float(v) if v is not None else None


def _figures(readings: list[dict[str, Any]]) -> dict[str, Any]:
    def avg(xs: list[float]) -> Optional[float]:
        return round(sum(xs) / len(xs), 1) if xs else None

    def avg3(xs: list[float]) -> Optional[float]:
        return round(sum(xs) / len(xs), 3) if xs else None

    cpu = [float(r["cpu_percent"]) for r in readings if r.get("cpu_percent") is not None]
    mem = [float((r.get("memory") or {}).get("used_mb") or 0) for r in readings if r.get("memory")]
    load = [float(((r.get("host") or {}).get("load") or [0])[0]) for r in readings if r.get("host")]
    disk = [max([float(d.get("percent") or 0) for d in r.get("disks") or []] or [0]) for r in readings]
    memp = [100.0 * float(r["memory"]["used_mb"]) / float(r["memory"]["total_mb"])
            for r in readings if (r.get("memory") or {}).get("total_mb")]
    per_disk: dict[str, float] = {}
    for r in readings:
        for d in r.get("disks") or []:
            m = str(d.get("mount") or "")
            if m:
                per_disk[m] = max(per_disk.get(m, 0.0), float(d.get("percent") or 0))
    n_in = [v for v in (_net(r, "in_mbps") for r in readings) if v is not None]
    n_out = [v for v in (_net(r, "out_mbps") for r in readings) if v is not None]
    return {"count": len(readings), "cpu_avg": avg(cpu), "cpu_max": max(cpu) if cpu else None,
            "mem_used_avg_mb": avg(mem), "mem_used_max_mb": max(mem) if mem else None,
            "load1_avg": avg(load), "disk_max_percent": max(disk) if disk else None,
            "mem_used_percent": avg(memp), "disks": per_disk,
            "net_in_avg": avg3(n_in), "net_in_max": max(n_in) if n_in else None,
            "net_out_avg": avg3(n_out), "net_out_max": max(n_out) if n_out else None}


def _bucketed(rows: list[tuple[datetime, dict[str, Any]]], width: timedelta,
              label_fmt: str, labels: Optional[list[str]] = None) -> dict[str, dict[str, Any]]:
    """Average figures into buckets of ``width``; one chart series per figure
    key met in any row (``disk:/`` and the like included)."""
    buckets: dict[datetime, list[dict[str, Any]]] = {}
    epoch = datetime(2000, 1, 1, tzinfo=timezone.utc)
    for when, fig in rows:
        start = epoch + ((when - epoch) // width) * width
        buckets.setdefault(start, []).append(fig)
    names: list[str] = ["cpu", "memory", "disk"]
    for _, fig in rows:
        names += [k for k in fig if k not in names]
    series: dict[str, list[dict[str, Any]]] = {n: [] for n in names}
    for index, start in enumerate(sorted(buckets)):
        figs = buckets[start]
        label = start.strftime(label_fmt)
        if labels is not None:
            labels.append(label)
        for name in series:
            vals = [f[name] for f in figs if f.get(name) is not None]
            if vals:
                digits = 3 if name.startswith("net_") else 1
                # ``i`` places the point on ``labels``: a label alone repeats at
                # the ends of a 24-hour range (05:00 yesterday and today).
                series[name].append({"label": label, "value": round(sum(vals) / len(vals), digits),
                                     "i": index})
    return {name: {"points": pts} for name, pts in series.items()}


def _shape_trend(span: str, flat: dict[str, dict[str, Any]], labels: list[str]) -> dict[str, Any]:
    """The trend as the Performance tab draws it: processor, memory, one line
    per disk (``disks``), network in and out; ``networkCollected`` says
    whether any reading in the range carried network figures (agent 1.3.0)."""
    series = {k: v for k, v in flat.items() if not k.startswith("disk:")}
    series["disks"] = {k[5:]: v for k, v in flat.items() if k.startswith("disk:")}
    series.setdefault("net_in", {"points": []})
    series.setdefault("net_out", {"points": []})
    return {"span": span, "unit": "%", "series": series, "labels": labels,
            "networkCollected": bool(series["net_in"]["points"] or series["net_out"]["points"])}


async def trend(store: Any, server_id: str, span: str,
                now: Optional[datetime] = None) -> dict[str, Any]:
    """Processor %, memory %, each disk's % full and network in and out
    (megabits per second) for the last 24 hours (from minute readings, in
    15-minute averages) or 30 days (from the hourly roll-up, in 6-hour
    averages). Times are UTC."""
    when = now or _now()
    rows: list[tuple[datetime, dict[str, Any]]] = []
    if span == "24h":
        for row in await store.readings(server_id, when - timedelta(hours=24)):
            r, taken = row["reading"], _parse(row["taken_at"])
            if not taken:
                continue
            mem = r.get("memory") or {}
            disks = [float(d.get("percent") or 0) for d in r.get("disks") or []]
            fig: dict[str, Any] = {
                "cpu": r.get("cpu_percent"),
                "memory": round(100.0 * mem["used_mb"] / mem["total_mb"], 1)
                if mem.get("total_mb") else None,
                "disk": max(disks) if disks else None,
                "net_in": _net(r, "in_mbps"), "net_out": _net(r, "out_mbps")}
            for d in r.get("disks") or []:
                if d.get("mount"):
                    fig["disk:" + str(d["mount"])] = float(d.get("percent") or 0)
            rows.append((taken, fig))
        labels: list[str] = []
        flat = _bucketed(rows, timedelta(minutes=15), "%H:%M", labels)
        return _shape_trend(span, flat, labels)
    for row in await store.hours(server_id, when - timedelta(days=30)):
        f, hour = row["figures"], _parse(row["hour"])
        if not hour:
            continue
        fig = {"cpu": f.get("cpu_avg"), "memory": f.get("mem_used_percent"),
               "disk": f.get("disk_max_percent"),
               "net_in": f.get("net_in_avg"), "net_out": f.get("net_out_avg")}
        for m, v in (f.get("disks") or {}).items():
            fig["disk:" + m] = v
        rows.append((hour, fig))
    labels = []
    flat = _bucketed(rows, timedelta(hours=6), "%m-%d %H:00", labels)
    return _shape_trend(span, flat, labels)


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
