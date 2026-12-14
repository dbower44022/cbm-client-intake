"""The home page's My Analytics (Doug's rulings R1 to R3 and R7, 12-13-26).

The signed-in member's OWN figures, drawn by the engine, so the Analytics
team arranges them in the application with no release. It is a location of
its own, ``HOME_SCOPE`` ("My home page"): NOT the dashboard on a mentor's
record tab, which staff reading a mentor may want to hold other things (R2).
One dashboard for the location, enforced at save like every record type.

The location's record is the member's own ``CMentorProfile``, resolved on the
server by Client Management's own function (``sessions.service``: the rule
for one login on several profiles included) and never named by the browser.

**The rules** (each a rule the project already has, never a second one):

* A member's engagements are owned AND co-mentored, read the way Client
  Management reads them: the two links ``sessions.config.MENTOR`` names. The
  home page hands in the list it has already read for Today and Reminders
  (``MetricContext.shared``), so My Analytics adds no engagement read.
* The active statuses are ``assignments.service.ACTIVE_CLIENT_STATUSES``.
* A session counts when it is Completed and is not an Ambassador Contact
  (``core.session_kinds``). A co-mentored session counts for both mentors.
* Clients served, sessions held and hours mentored are counted by
  ``portal.chapter.figures`` itself: an engagement with at least one such
  session, the sessions, their total length.
* "This year" is the page's date range, which the starter page sets to the
  year to date: the engine's fiscal year (``analytics.fiscal``) while the
  analytics upgrade is on, the calendar year otherwise.

Like every record metric these run live as the member and are never cached.
One render reads the member's Completed sessions ONCE, whatever the number
of panels and whatever comparison is asked for.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from core.session_kinds import mentoring_only, where_mentoring

from . import crm
from .registry import (
    HOME_RECORD_ENTITY,
    HOME_SCOPE,
    SHAPE_SCALAR,
    VIZ_STAT,
    MetricContext,
    PageSpec,
    PanelSpec,
    metric,
    register_page,
    scalar,
    unavailable,
)

#: The built-in page of the location, and the words a member reads above it.
PAGE_KEY = "my-home"
HEADING = "My Analytics"

COMPLETED = "Completed"
#: How many engagement ids one session read names (an ``in`` filter travels
#: in the query string; the home page's Overdue read uses the same number).
IDS_PER_READ = 40
#: "Clients with no session in the last 30 days".
NO_SESSION_DAYS = 30

#: ``MetricContext.shared`` key the home page seeds with the engagements it
#: has already read: ``{profile id: [{"id", "status", "assigned"}, …]}``.
SEED = "home.engagements"


def _rid(ctx: MetricContext) -> Optional[str]:
    return ctx.record.record_id if ctx.record else None


def _no_record(shape: str):
    return unavailable(shape, "This figure only works on a member's home page or a mentor's Analytics tab.")


async def read_engagements(espo, profile_id: str) -> list[dict[str, Any]]:
    """The profile's engagements, owned and co-mentored, every status, as
    ``{"id", "status", "assigned"}``: Client Management's two links, read as
    the viewer. ``assigned`` is when the mentor got the client: the
    engagement's assignment date, else the day the engagement was created."""
    from sessions.config import MENTOR

    out: dict[str, dict[str, Any]] = {}
    for link in (MENTOR.manager_owned_link, MENTOR.manager_comentor_link):
        if not link:
            continue
        data = await espo.list_related(HOME_RECORD_ENTITY, profile_id, link,
                                       select="engagementStatus,engagementAssignedDate,createdAt",
                                       max_size=crm.SWEEP_PAGE)
        for r in data.get("list") or []:
            if r.get("id"):
                out.setdefault(r["id"], {
                    "id": r["id"], "status": r.get("engagementStatus"),
                    "assigned": r.get("engagementAssignedDate") or r.get("createdAt")})
    return list(out.values())


async def read_sessions(espo, engagement_ids: list[str]) -> list[dict[str, Any]]:
    """Every Completed mentoring session of these engagements, all time."""
    ids = sorted(set(engagement_ids))

    async def chunk(part: list[str]) -> list[dict[str, Any]]:
        return await crm.sweep(
            espo, "CSession", "dateStart,dateEnd,engagementId,status,sessionType",
            where=[{"type": "in", "attribute": "engagementId", "value": part},
                   {"type": "equals", "attribute": "status", "value": COMPLETED},
                   where_mentoring()],
            order_by="dateStart", order="asc")

    parts = await asyncio.gather(*(chunk(ids[i:i + IDS_PER_READ])
                                   for i in range(0, len(ids), IDS_PER_READ)))
    wanted = set(ids)
    rows = [s for part in parts for s in part
            if s.get("engagementId") in wanted and s.get("status") in (None, COMPLETED)]
    return mentoring_only(rows)


async def _load(ctx: MetricContext, rid: str) -> dict[str, Any]:
    seeded = (ctx.shared.get(SEED) or {}).get(rid)
    engagements = seeded if seeded is not None else await read_engagements(ctx.espo, rid)
    sessions = await read_sessions(ctx.espo, [e["id"] for e in engagements]) if engagements else []
    return {"engagements": engagements, "sessions": sessions}


async def _mine(ctx: MetricContext, rid: str) -> dict[str, Any]:
    """The member's engagements and Completed sessions, read once a render."""
    key = ("home.mine", rid)
    task = ctx.shared.get(key)
    if task is None:
        task = ctx.shared[key] = asyncio.ensure_future(_load(ctx, rid))
    return await asyncio.shield(task)


def in_range(sessions: list[dict[str, Any]], tr) -> list[dict[str, Any]]:
    """The sessions that start inside the page's date range."""
    if tr is None or (tr.start is None and tr.end is None):
        return list(sessions)
    out = []
    for s in sessions:
        when = crm.parse_crm_dt(s.get("dateStart"))
        if when is None:
            continue
        if tr.start is not None and when < tr.start:
            continue
        if tr.end is not None and when > tr.end:
            continue
        out.append(s)
    return out


def figures(sessions: list[dict[str, Any]]) -> dict[str, Any]:
    """Clients served, sessions held and hours mentored, by the chapter
    figures' own rules (``portal.chapter``)."""
    from portal import chapter

    return chapter.figures(chapter.session_facts(sessions))


def active_statuses() -> set[str]:
    from assignments.service import ACTIVE_CLIENT_STATUSES

    return set(ACTIVE_CLIENT_STATUSES)


def without_recent_session(engagements: list[dict[str, Any]], sessions: list[dict[str, Any]],
                           now: datetime, days: int = NO_SESSION_DAYS) -> int:
    """Current clients with no Completed session in the last ``days`` days.

    A client the mentor got within those days is left out (the coordinator's
    decision, 12-13-26): a new client is not a neglected one. "Got" is the
    engagement's assignment date (``engagementAssignedDate``), else the day
    the engagement was created; a client with neither date is counted."""
    since = now - timedelta(days=days)
    recent = {s.get("engagementId") for s in sessions
              if (crm.parse_crm_dt(s.get("dateStart")) or since) > since}
    active = active_statuses()

    def new(e: dict[str, Any]) -> bool:
        got = crm.parse_crm_dt(e.get("assigned"))
        return got is not None and got > since

    return sum(1 for e in engagements
               if e.get("status") in active and e["id"] not in recent and not new(e))


def _figure(name: str, *, ranged: bool, unit: str):
    async def compute(ctx: MetricContext):
        rid = _rid(ctx)
        if not rid:
            return _no_record(SHAPE_SCALAR)
        mine = await _mine(ctx, rid)
        rows = in_range(mine["sessions"], ctx.time_range) if ranged else mine["sessions"]
        return scalar(figures(rows)[name], unit=unit)

    return compute


_APPLIES = (HOME_SCOPE, HOME_RECORD_ENTITY)


def _register(key: str, name: str, description: str, compute, *, time_aware: bool = False) -> None:
    metric(key=key, name=name, shape=SHAPE_SCALAR, default_viz=VIZ_STAT, cache_mode="live",
           time_aware=time_aware, applies_to=_APPLIES, description=description)(compute)


async def _current_clients(ctx: MetricContext):
    rid = _rid(ctx)
    if not rid:
        return _no_record(SHAPE_SCALAR)
    mine = await _mine(ctx, rid)
    active = active_statuses()
    return scalar(sum(1 for e in mine["engagements"] if e.get("status") in active), unit="clients")


async def _no_recent_session(ctx: MetricContext):
    rid = _rid(ctx)
    if not rid:
        return _no_record(SHAPE_SCALAR)
    mine = await _mine(ctx, rid)
    return scalar(without_recent_session(mine["engagements"], mine["sessions"],
                                         datetime.now(timezone.utc)), unit="clients")


_register("my_current_clients", "My current clients",
          "The member's engagements in an active status (Active, Assigned, Pending Acceptance, "
          "On-Hold), owned and co-mentored.", _current_clients)
_register("my_clients_served", "My clients served",
          "The member's engagements, owned and co-mentored, with at least one Completed session "
          "in the page's date range.", _figure("clients", ranged=True, unit="clients"),
          time_aware=True)
_register("my_clients_served_all_time", "My clients served, all time",
          "The member's engagements, owned and co-mentored, with at least one Completed session, ever.",
          _figure("clients", ranged=False, unit="clients"))
_register("my_hours_mentored", "My hours mentored",
          "The total length of the member's Completed sessions in the page's date range.",
          _figure("hours", ranged=True, unit="hours"), time_aware=True)
_register("my_hours_mentored_all_time", "My hours mentored, all time",
          "The total length of every Completed session of the member's engagements.",
          _figure("hours", ranged=False, unit="hours"))
_register("my_sessions_held", "My sessions held",
          "The member's Completed sessions in the page's date range (a co-mentored session "
          "counts for both mentors; an Ambassador Contact never counts).",
          _figure("sessions", ranged=True, unit="sessions"), time_aware=True)
_register("my_clients_without_recent_session", "My clients with no recent session",
          f"The member's current clients with no Completed session in the last {NO_SESSION_DAYS} days. "
          f"A client assigned in the last {NO_SESSION_DAYS} days is left out.",
          _no_recent_session)


# --- the starter page -------------------------------------------------------------
# R3's figures. The year to date is the fiscal year while the analytics
# upgrade is on (service.LEGACY_TO_FISCAL), the calendar year otherwise; the
# comparison with the same period last year (AU3) shows on the three figures
# that follow the date range, while the upgrade is on.
register_page(PageSpec(
    key=PAGE_KEY, title=HEADING, scope=HOME_SCOPE,
    subtitle="Your own mentoring figures.",
    default_range="ytd",
    options={"compare": "year"},
    panels=[
        PanelSpec("current_clients", "Current clients", "my_current_clients", VIZ_STAT, width=3),
        PanelSpec("clients_year", "Clients this year", "my_clients_served", VIZ_STAT, width=3),
        PanelSpec("sessions_year", "Sessions held this year", "my_sessions_held", VIZ_STAT, width=3),
        PanelSpec("hours_year", "Hours mentored this year", "my_hours_mentored", VIZ_STAT, width=3),
        PanelSpec("clients_all", "Total clients served", "my_clients_served_all_time", VIZ_STAT, width=3),
        PanelSpec("hours_all", "Hours mentored, all time", "my_hours_mentored_all_time", VIZ_STAT, width=3),
        PanelSpec("no_recent", f"Clients with no session in the last {NO_SESSION_DAYS} days",
                  "my_clients_without_recent_session", VIZ_STAT, width=3),
    ],
))


# --- who has the panel (R7) ---------------------------------------------------------
def seed_from_records(result: dict[str, Any]) -> Optional[tuple[str, list[dict[str, Any]]]]:
    """(profile id, engagements) out of Client Management's own list
    (``sessions.service.list_records``), or None when the member has no
    profile to count for: none linked, or several and none chosen."""
    if result.get("profileChoice", {}).get("blocked") or result.get("profileFound") is False:
        return None
    pid = result.get("profileId")
    if not pid:
        return None
    return pid, [{"id": r["id"], "status": r.get("status"),
                  "assigned": r.get("engagementAssignedDate") or r.get("createdAt")}
                 for r in result.get("records") or [] if r.get("id")]
