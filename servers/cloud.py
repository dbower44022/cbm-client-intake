"""What Server Administration reads from DigitalOcean (prds/server-admin-plan.md
§ 5.1, phase 2). Run by the worker every 5 minutes; each read is stored in
``server_cloud`` and the page reads it from there, so no page view waits on
DigitalOcean.

Keys: ``droplet:<id>`` (size, region, whether server backups are on, the
backups, snapshots and firewalls), ``account`` (spend this month) and
``hosting`` (the application's own App Platform app). Every part records its
own error, so a token without one permission still shows the rest and names
what is missing.

A server with no droplet yet is linked to the one droplet whose public
address the agent reported (``addresses`` in its reading).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from urllib.parse import urlparse

from core.digitalocean import DigitalOceanClient, DOError, DOForbidden, public_ipv4

log = logging.getLogger("cbm_intake.servers")

POLL_SECONDS = 300
#: A page view reads DigitalOcean itself when the stored read is older than
#: this, and shows a read older than STALE_SECONDS as not current, never as
#: fact (Doug, 12-02-26: "The screen should refresh when opened, or if it has
#: to wait for the server, should not show out of date data").
FRESH_SECONDS = 60
STALE_SECONDS = 120
REFRESH_TIMEOUT = 10.0


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _err(exc: Exception) -> str:
    return str(exc) if isinstance(exc, DOError) else f"Unexpected error: {exc}"


def droplet_summary(d: dict[str, Any]) -> dict[str, Any]:
    return {"id": str(d.get("id", "")), "name": d.get("name", ""),
            "size": d.get("size_slug", ""), "region": (d.get("region") or {}).get("slug", ""),
            "status": d.get("status", ""), "addresses": public_ipv4(d),
            "memory_mb": d.get("memory"), "vcpus": d.get("vcpus"), "disk_gb": d.get("disk"),
            "backups_on": "backups" in (d.get("features") or []),
            "next_backup_window": d.get("next_backup_window")}


def _images(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = [{"id": str(i.get("id", "")), "name": i.get("name", ""), "created_at": i.get("created_at"),
             "size_gb": i.get("size_gigabytes")} for i in items]
    return sorted(rows, key=lambda r: r["created_at"] or "", reverse=True)


def _rules(fw: dict[str, Any]) -> list[str]:
    out = []
    for r in fw.get("inbound_rules") or []:
        src = r.get("sources") or {}
        who = ", ".join((src.get("addresses") or []) + [f"tag {t}" for t in src.get("tags") or []]) or "nowhere"
        out.append(f"{r.get('protocol', '').upper()} {r.get('ports', '')} from {who}")
    return out


async def read_droplet(client: DigitalOceanClient, droplet_id: str,
                       firewalls: Optional[list[dict[str, Any]]]) -> dict[str, Any]:
    out: dict[str, Any] = {"errors": {}}
    try:
        out["droplet"] = droplet_summary(await client.droplet(droplet_id))
    except DOError as exc:
        out["errors"]["droplet"] = _err(exc)
    for part, fn in (("backups", client.backups), ("snapshots", client.snapshots)):
        try:
            out[part] = _images(await fn(droplet_id))
        except DOError as exc:
            out["errors"][part] = _err(exc)
    if firewalls is None:
        out["errors"]["firewalls"] = "The firewalls could not be read."
    else:
        mine = [fw for fw in firewalls if int(droplet_id) in [int(x) for x in fw.get("droplet_ids") or []]]
        out["firewalls"] = [{"name": fw.get("name", ""), "rules": _rules(fw)} for fw in mine]
    return out


def hosting_summary(app: dict[str, Any]) -> dict[str, Any]:
    active = app.get("active_deployment") or {}
    pending = app.get("in_progress_deployment") or {}
    return {"name": (app.get("spec") or {}).get("name", ""), "id": app.get("id", ""),
            "live_url": app.get("live_url", ""),
            "active": {"id": active.get("id", ""), "phase": active.get("phase", ""),
                       "cause": active.get("cause", ""), "updated_at": active.get("updated_at"),
                       "commit": ((active.get("services") or [{}])[0].get("source_commit_hash") or "")[:12]},
            "in_progress": {"phase": pending.get("phase", ""), "cause": pending.get("cause", ""),
                            "updated_at": pending.get("updated_at")} if pending else None,
            "last_active_at": app.get("last_deployment_active_at")}


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower() if url else ""


def match_app(apps: list[dict[str, Any]], app_base_url: str) -> Optional[dict[str, Any]]:
    """The App Platform app serving this application: its live address or one
    of its domains carries ``APP_BASE_URL``'s host."""
    host = _host(app_base_url)
    if not host:
        return None
    for app in apps:
        hosts = {_host(app.get("live_url", ""))}
        hosts |= {(d.get("domain") or "").lower() for d in (app.get("spec") or {}).get("domains") or []}
        if host in hosts:
            return app
    return None


def _read_at(entry: Any) -> Optional[datetime]:
    when = (entry or {}).get("read_at") if isinstance(entry, dict) else None
    if isinstance(when, str):
        try:
            when = datetime.fromisoformat(when.replace("Z", "+00:00"))
        except ValueError:
            return None
    if isinstance(when, datetime) and when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when


def oldest_read(store_cloud: dict[str, Any], servers: list[dict[str, Any]]) -> Optional[datetime]:
    """The oldest of the reads the page shows (each linked droplet, the
    account, the hosting); None when any is missing."""
    keys = ["account", "hosting"] + [f"droplet:{s['droplet_id']}" for s in servers if s.get("droplet_id")]
    times = [_read_at(store_cloud.get(k)) for k in keys]
    if any(t is None for t in times):
        return None
    return min(times) if times else None


_locks: dict[int, asyncio.Lock] = {}


async def refresh_if_stale(store: Any, settings: Any, now: Optional[datetime] = None,
                           poller: Any = None) -> bool:
    """Read DigitalOcean now when what is stored is older than FRESH_SECONDS
    (or missing). One read at a time per process; a page refreshing every
    30 seconds reads at most once a minute. Never raises; True when it read."""
    if not (getattr(settings, "do_api_token", "") or "").strip():
        return False
    when = now or _now()
    servers = await store.list_servers()
    oldest = oldest_read(await store.cloud(), servers)
    if oldest is not None and when - oldest < timedelta(seconds=FRESH_SECONDS):
        return False
    loop_id = id(asyncio.get_running_loop())
    lock = _locks.setdefault(loop_id, asyncio.Lock())
    if lock.locked():
        return False
    async with lock:
        try:
            await asyncio.wait_for((poller or poll)(store, settings), REFRESH_TIMEOUT)
            return True
        except Exception as exc:  # noqa: BLE001 — the page then shows the read as not current
            log.warning("server administration: page-view DigitalOcean read failed: %s", exc)
            return False


def mark_stale(entry: Any, now: Optional[datetime] = None) -> Any:
    """A stored read older than STALE_SECONDS, reduced to what the page may
    say about it: not current, and when it was last read."""
    if not isinstance(entry, dict):
        return entry
    when = _read_at(entry)
    if when is not None and (now or _now()) - when <= timedelta(seconds=STALE_SECONDS):
        return entry
    return {"stale": True, "read_at": entry.get("read_at")}


async def poll(store: Any, settings: Any, client: Optional[DigitalOceanClient] = None,
               app_client: Optional[DigitalOceanClient] = None,
               now: Optional[datetime] = None) -> dict[str, int]:
    """One pass over DigitalOcean. Returns counts for the worker's log line."""
    when = now or _now()
    token = (settings.do_api_token or "").strip()
    if client is None:
        if not token:
            return {"servers": 0, "skipped": 1}
        client = DigitalOceanClient(token)
    if app_client is None:
        app_token = (settings.do_app_api_token or "").strip()
        app_client = DigitalOceanClient(app_token) if app_token else client

    servers = await store.list_servers()
    droplets: Optional[list[dict[str, Any]]] = None
    linked = 0
    for s in servers:
        if s.get("droplet_id") or not s.get("token_hash"):
            continue
        mine = set((s.get("last_reading") or {}).get("addresses") or [])
        if not mine:
            continue
        if droplets is None:
            try:
                droplets = await client.droplets()
            except DOError as exc:
                log.warning("server administration: droplets unreadable: %s", exc)
                droplets = []
        hits = [d for d in droplets if mine & set(public_ipv4(d))]
        if len(hits) == 1:
            await store.set_droplet(s["id"], str(hits[0]["id"]))
            s["droplet_id"] = str(hits[0]["id"])
            linked += 1
            log.info("server administration: %s linked to droplet %s", s["name"], hits[0].get("name"))

    try:
        firewalls: Optional[list[dict[str, Any]]] = await client.firewalls()
    except DOError as exc:
        log.warning("server administration: firewalls unreadable: %s", exc)
        firewalls = None
    read = 0
    for s in servers:
        if s.get("droplet_id"):
            await store.put_cloud(f"droplet:{s['droplet_id']}",
                                  await read_droplet(client, s["droplet_id"], firewalls), now=when)
            read += 1

    try:
        b = await client.balance()
        await store.put_cloud("account", {"month_to_date_usage": b.get("month_to_date_usage"),
                                          "account_balance": b.get("account_balance"),
                                          "generated_at": b.get("generated_at")}, now=when)
    except DOError as exc:
        await store.put_cloud("account", {"error": _err(exc)}, now=when)

    try:
        app = match_app(await app_client.apps(), settings.app_base_url or "")
        value = hosting_summary(app) if app else {
            "error": "No App Platform app in this account serves "
                     f"{settings.app_base_url or 'APP_BASE_URL (not set)'}."}
    except DOForbidden as exc:
        value = {"error": _err(exc)}
    except DOError as exc:
        value = {"error": _err(exc)}
    await store.put_cloud("hosting", value, now=when)
    return {"servers": read, "linked": linked}
