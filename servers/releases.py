"""The CRM's version and any newer EspoCRM release (plan phase 7, ruling SA14).

The version is the image tag the agent already reports for the ``espocrm``
container. The list of releases is read from Docker Hub by the WEB process,
at most once every ``FRESH_SECONDS``, and kept in memory: never on the worker,
never by the agent (which only connects to this application, SA2).

SA14: a newer release is shown on the page only. Nothing here feeds
``service.conditions``, so it never turns a server amber and never alerts.
"""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx

log = logging.getLogger("cbm_intake.servers")

CRM_CONTAINER = "espocrm"
TAGS_URL = "https://hub.docker.com/v2/repositories/espocrm/espocrm/tags"
#: A good read is kept this long; a failed one is retried sooner.
FRESH_SECONDS = 6 * 3600
RETRY_SECONDS = 600
TIMEOUT = 10.0
MAX_PAGES = 5

#: An exact release, as the agent's patch action accepts it: ``10.0.12-fpm``.
#: Moving tags (``10-fpm``, ``10.0-fpm``, ``fpm``) never count.
_EXACT = re.compile(r"^(\d+)\.(\d+)\.(\d+)-fpm$")

_cache: dict[str, Any] = {"tags": None, "checked_at": None, "error": None, "tried_at": None}
_locks: dict[int, asyncio.Lock] = {}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _version(tag: str) -> Optional[tuple[int, int, int]]:
    m = _EXACT.match(tag or "")
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def _label(v: tuple[int, int, int]) -> str:
    return "%d.%d.%d" % v


async def fetch_tags(transport: Optional[httpx.AsyncBaseTransport] = None) -> list[str]:
    """Every exact ``-fpm`` release Docker Hub lists, newest first. Raises on
    any failure; the caller turns that into "could not check"."""
    found: list[str] = []
    url: Optional[str] = TAGS_URL
    params: Optional[dict] = {"page_size": 100, "name": "-fpm", "ordering": "last_updated"}
    async with httpx.AsyncClient(timeout=TIMEOUT, transport=transport) as client:
        for _ in range(MAX_PAGES):
            if not url:
                break
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            body = resp.json()
            found += [t.get("name", "") for t in body.get("results") or []
                      if _version(t.get("name", ""))]
            url, params = body.get("next"), None
    return found


async def refresh_if_stale(now: Optional[datetime] = None, fetcher: Any = None) -> None:
    """Read Docker Hub when the kept list is older than FRESH_SECONDS (or a
    failed read older than RETRY_SECONDS). One read at a time; never raises."""
    when = now or _now()
    good = _cache["checked_at"]
    tried = _cache["tried_at"]
    if good and when - good < timedelta(seconds=FRESH_SECONDS) and not _cache["error"]:
        return
    if tried and _cache["error"] and when - tried < timedelta(seconds=RETRY_SECONDS):
        return
    lock = _locks.setdefault(id(asyncio.get_running_loop()), asyncio.Lock())
    if lock.locked():
        return
    async with lock:
        _cache["tried_at"] = when
        try:
            tags = await asyncio.wait_for((fetcher or fetch_tags)(), TIMEOUT * 2)
            if not tags:
                raise ValueError("Docker Hub listed no releases")
            _cache.update(tags=tags, checked_at=when, error=None)
        except Exception as exc:  # noqa: BLE001 — the page says it could not check
            log.warning("server administration: reading EspoCRM releases failed: %s", exc)
            _cache["error"] = "Could not check for newer releases"


def page_state() -> dict[str, Any]:
    """The check's own state, for the page: when, and whether it failed."""
    at = _cache["tried_at"] if _cache["error"] else _cache["checked_at"]
    return {"checkedAt": at.isoformat() if at else None, "error": _cache["error"]}


def crm_image(reading: Any) -> str:
    """The CRM container's image tag from a reading, or ''."""
    for c in (reading or {}).get("containers") or []:
        if c.get("name") == CRM_CONTAINER:
            image = str(c.get("image") or "")
            return image.rsplit(":", 1)[1] if ":" in image else ""
    return ""


def compare(tag: str, tags: Optional[list[str]]) -> dict[str, Any]:
    """The server's version and the newest release of each kind above it.

    ``patch`` is the newest later release of the same major.minor version (the
    one the Apply a CRM patch action can install); ``minor`` the newest of a
    later minor version of the same major; ``major`` the newest of a later
    major version. Each is None when there is none, and all three are None
    when the list is unknown (``checked`` False)."""
    cur = _version(tag)
    out: dict[str, Any] = {"tag": tag or None, "version": _label(cur) if cur else None,
                           "exact": bool(cur), "checked": tags is not None,
                           "patch": None, "minor": None, "major": None}
    if not cur or tags is None:
        return out
    versions = sorted({v for v in (_version(t) for t in tags) if v}, reverse=True)
    for v in versions:
        if v[0] == cur[0] and v[1] == cur[1] and v[2] > cur[2] and not out["patch"]:
            out["patch"] = _label(v)
        elif v[0] == cur[0] and v[1] > cur[1] and not out["minor"]:
            out["minor"] = _label(v)
        elif v[0] > cur[0] and not out["major"]:
            out["major"] = _label(v)
    return out


def for_server(reading: Any) -> dict[str, Any]:
    """What the page shows for one server, from the kept list."""
    return compare(crm_image(reading), _cache["tags"])


def _reset() -> None:
    """Tests only."""
    _cache.update(tags=None, checked_at=None, error=None, tried_at=None)
