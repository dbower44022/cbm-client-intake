"""My Events on the home page (Doug's ruling I, 12-13-26).

One read, ``GET /api/portal/home/myevents``: the member's own coming sessions
and the chapter events they are registered for, inside the window the page
asks for (the member's next seven days, cut at their own local midnight, sent
as two UTC stamps: the server cannot know a browser's time zone).

- **Sessions** come from Client, Partner and Funder Management's own list
  (``sessions.service.list_records``, read as the member), never a second way
  to find a member's engagements. The client list is the read the home page
  already shares for 20 seconds per sign-in (``portal.router._member_records``);
  Partner and Funder Management are one code path over their two
  ``DomainConfig`` records. A session that is Cancelled, Completed or No Show
  is not coming, and an Ambassador Contact is not a mentoring session
  (``core/session_kinds.py``).
- **Registered events** are the events rail's own read
  (``events.service.portal_calendar`` and ``events/visibility.py`` decide what
  this member may see; ``events.member`` finds their registrations under the
  chapter-wide key), kept to the events the member holds a live registration
  for. An event the member may not see is simply absent.

Best-effort throughout: a part that cannot be read is named in
``unavailable`` and the rest still answers.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import HTTPException, Request

from assignments.auth import current_user, is_member
from assignments.espo_user import client_for
from core import session_kinds
from core.config import Settings, get_settings

log = logging.getLogger(__name__)

#: A session in one of these states is not coming.
NOT_COMING = frozenset({"Cancelled", "Completed", "No Show"})
#: The widest window answered: seven local days can span eight UTC dates.
MAX_WINDOW = timedelta(days=8)
#: How long one member's partner and funder lists, and their registered
#: events, are kept between the page's reads. Short: a sign-in, not a cache.
SHARED_READ_SECONDS = 20
STAMP = "%Y-%m-%d %H:%M:%S"


def window(start: Optional[str], end: Optional[str],
           now: Optional[datetime] = None) -> tuple[datetime, datetime]:
    """The UTC window to answer for. The page sends its own local midnight
    today and the midnight seven days on; without them, or with anything
    that does not read as a time, the answer is from 36 hours ago (every
    time zone's "today") for eight days. Never wider than ``MAX_WINDOW``."""
    now = now or datetime.now(timezone.utc)
    lo, hi = _parse(start), _parse(end)
    if lo is None or hi is None or hi <= lo:
        lo = now - timedelta(hours=36)
        hi = lo + MAX_WINDOW + timedelta(hours=36)
        return lo, hi
    return lo, min(hi, lo + MAX_WINDOW)


def _parse(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    text = str(value).strip().replace("T", " ").replace("Z", "")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _inside(stamp: Any, lo: datetime, hi: datetime) -> bool:
    """A CRM UTC stamp at or after ``lo`` and before ``hi``."""
    when = _parse(stamp if isinstance(stamp, str) else None)
    return when is not None and lo <= when < hi


def _with(row: dict[str, Any]) -> str:
    """Who the session is with: the company, else the profile, else the
    record's own name, as the home page names a client."""
    return row.get("company") or row.get("client") or row.get("name") or "(unnamed)"


def coming_sessions(result: dict[str, Any], kind: str, slug: str,
                    lo: datetime, hi: datetime) -> list[dict[str, Any]]:
    """One domain's list cut down to the sessions that are coming inside
    the window. ``kind`` is client, partner or funder."""
    out: list[dict[str, Any]] = []
    for row in result.get("records") or []:
        for s in session_kinds.mentoring_only(row.get("upcomingSessions") or []):
            if (s.get("status") or "") in NOT_COMING or not _inside(s.get("dateStart"), lo, hi):
                continue
            out.append({
                "id": s.get("id"),
                "kind": kind,
                "with": _with(row),
                "name": s.get("name") or "",
                "sessionType": s.get("sessionType") or "",
                "dateStart": s.get("dateStart"),
                "videoMeetingLink": s.get("videoMeetingLink") or "",
                "url": f"/{slug}/record/{row['id']}?tab=sessions",
                "target": f"cbm-rec-{slug}-{row['id']}",
            })
    return out


def registered_events(entries: list[dict[str, Any]],
                      lo: datetime, hi: datetime) -> list[dict[str, Any]]:
    """The rail's own entries kept to the ones this member holds a live
    registration for, inside the window. A cancelled registration has no
    ``myRegistration`` (``events.member.registration_summary``)."""
    out = []
    for e in entries:
        reg = e.get("myRegistration")
        if not reg or not _inside(e.get("startsAtUtc"), lo, hi):
            continue
        out.append({
            "id": e.get("id"),
            "title": e.get("topic") or "Event",     # the rail's payload calls the title "topic"
            "startsAtUtc": e.get("startsAtUtc"),
            "status": reg.get("status") or "Registered",
            "url": f"/portal/events/{e.get('id')}",
            "target": f"cbm-event-{e.get('id')}",
        })
    return out


async def _shared(request: Request, user: dict[str, Any], name: str, make) -> Any:
    """One awaited read per sign-in for ``SHARED_READ_SECONDS``, on the
    pattern of ``portal.router._member_records``; a failed read is never kept."""
    memo = request.app.state.__dict__.setdefault("home_myevents_reads", {})
    now = time.monotonic()
    for k in [k for k, (at, _) in memo.items() if now - at > SHARED_READ_SECONDS]:
        memo.pop(k, None)
    key = (name, user.get("userId"), user.get("token"))
    hit = memo.get(key)
    if hit is None:
        memo[key] = hit = (now, asyncio.ensure_future(make()))
    try:
        return await asyncio.shield(hit[1])
    except Exception:
        memo.pop(key, None)
        raise


async def _calendar_entries(request: Request, settings: Settings,
                            user: dict[str, Any]) -> list[dict[str, Any]]:
    """What the events rail shows this member, each with their own live
    registration: the rail's read, unchanged. A registration read that fails
    raises here, so the panel can say so."""
    from events import member, service

    client = member._client(request)
    rows = await service.portal_calendar(client, user)
    email = await member._member_email(client, user)
    mine = await member._my_registrations(
        client, email, [r["id"] for r in rows if r.get("id")], strict=True)
    return [member.calendar_entry(r, base_url=settings.events_public_base,
                                  my_registration=mine.get(r.get("id") or ""))
            for r in rows]


async def home_myevents(request: Request, start: Optional[str] = None,
                        end: Optional[str] = None) -> dict[str, Any]:
    """The member's coming sessions and registered events for the window.

    ``{"from", "to", "sessions": [{id, kind, with, name, sessionType,
    dateStart, videoMeetingLink, url, target}], "events": [{id, title,
    startsAtUtc, status, url, target}], "unavailable": [...]}``. Stamps are
    UTC; the page groups them by the member's own day."""
    settings = get_settings()
    if not settings.home_v2:
        raise HTTPException(status_code=404, detail="Not found.")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    lo, hi = window(start, end)
    sessions: list[dict[str, Any]] = []
    unavailable: list[str] = []

    from portal.router import _member_records
    from sessions import service as sessions_service
    from sessions.config import MENTOR, PARTNER, SPONSOR

    async def client_list():
        return await _member_records(request, settings, user)

    def manager_list(cfg):
        async def read():
            return await _shared(request, user, cfg.slug, lambda: sessions_service.list_records(
                cfg, client_for(settings, user), user))
        return read

    reads = [("client", MENTOR, client_list),
             ("partner", PARTNER, manager_list(PARTNER)),
             ("funder", SPONSOR, manager_list(SPONSOR))]
    wanted = [(kind, cfg, read) for kind, cfg, read in reads
              if is_member(user, getattr(settings, cfg.allowed_teams_attr))]
    results = await asyncio.gather(*(read() for _, _, read in wanted), return_exceptions=True)
    for (kind, cfg, _), result in zip(wanted, results):
        if isinstance(result, BaseException):
            log.warning("my events: the %s sessions could not be read for %s: %s",
                        kind, user.get("userName"), result)
            unavailable.append("sessions")
            continue
        sessions.extend(coming_sessions(result, kind, cfg.slug, lo, hi))
    sessions.sort(key=lambda s: s.get("dateStart") or "")

    events: list[dict[str, Any]] = []
    # Where the events rail is off there are no registered events to show,
    # and that is not an error.
    if settings.portal_calendar_active:
        try:
            entries = await _shared(request, user, "events",
                                    lambda: _calendar_entries(request, settings, user))
            events = registered_events(entries, lo, hi)
        except Exception as exc:  # noqa: BLE001 — the sessions still show
            log.warning("my events: registered events could not be read for %s: %s",
                        user.get("userName"), exc)
            unavailable.append("events")
    events.sort(key=lambda e: e.get("startsAtUtc") or "")
    return {"from": lo.strftime(STAMP), "to": hi.strftime(STAMP),
            "sessions": sessions, "events": events,
            "unavailable": sorted(set(unavailable))}
