"""The code-seeded System Analytics dashboard (Analytics Phase A flagship).

Five metrics spanning all four panel types, all sourced from EspoCRM:

  * Total Active Mentors            — scalar (cheap: list total, live)
  * Active Client Engagements       — scalar (cheap: list total, live)
  * New client engagements / month  — series  (sweep + month buckets, cached)
  * Engagements by status           — breakdown (sweep + group-by, cached)
  * Oldest unassigned engagements   — rows   (Submitted, oldest first, cached)

Importing this module registers the metrics and the ``system-overview`` page.
Builder metrics (Phase B) execute the same CRM primitives via
:mod:`analytics.builder`; the panel/page layer here is the shape those fill.
"""

from __future__ import annotations

import asyncio

from core import member_kinds
from core.session_kinds import mentoring_only, where_mentoring

from . import crm
from .registry import (
    SHAPE_BREAKDOWN,
    SHAPE_ROWS,
    SHAPE_SCALAR,
    SHAPE_SERIES,
    VIZ_BAR,
    VIZ_LINE,
    VIZ_STAT,
    VIZ_TABLE,
    MetricContext,
    PageSpec,
    PanelSpec,
    breakdown,
    metric,
    register_page,
    rows,
    scalar,
    series,
)

# Engagement statuses considered "active" for the org-wide count. Kept local so
# the metric doesn't couple to the comms/assignments status sets (a power user
# can refine this in the Phase B builder).
ACTIVE_ENGAGEMENT_STATUSES = ("Active", "Assigned", "Pending Acceptance", "On-Hold")


# --- metrics -----------------------------------------------------------------
@metric(
    key="active_mentors",
    name="Total Active Mentors",
    shape=SHAPE_SCALAR,
    default_viz=VIZ_STAT,
    cache_mode="live",
    description="Mentors whose profile status is Active (members are not mentors).",
    builder_definition={
        "entity": "CMentorProfile",
        # The builder adds the member rule itself for every Mentors metric.
        "filters": [{"type": "equals", "attribute": "mentorStatus", "value": "Active"}],
        "aggregation": {"kind": "count"},
    },
)
async def _active_mentors(ctx: MetricContext):
    n = await crm.count(
        ctx.espo,
        "CMentorProfile",
        [{"type": "equals", "attribute": "mentorStatus", "value": "Active"},
         member_kinds.where_mentoring_profile()],
    )
    return scalar(n, unit="mentors")


@metric(
    key="active_engagements",
    name="Active Client Engagements",
    shape=SHAPE_SCALAR,
    default_viz=VIZ_STAT,
    cache_mode="live",
    description="Client engagements in an active status.",
    builder_definition={
        "entity": "CEngagement",
        "filters": [{"type": "in", "attribute": "engagementStatus",
                     "value": list(ACTIVE_ENGAGEMENT_STATUSES)}],
        "aggregation": {"kind": "count"},
    },
)
async def _active_engagements(ctx: MetricContext):
    n = await crm.count(
        ctx.espo,
        "CEngagement",
        [{"type": "in", "attribute": "engagementStatus", "value": list(ACTIVE_ENGAGEMENT_STATUSES)}],
    )
    return scalar(n, unit="engagements")


@metric(
    key="engagements_per_month",
    name="New client engagements per month",
    shape=SHAPE_SERIES,
    default_viz=VIZ_LINE,
    cache_mode="cached",
    refresh_seconds=3600,
    time_aware=True,
    description="Count of engagements created each month, over the selected range.",
    builder_definition={
        "entity": "CEngagement", "filters": [],
        "aggregation": {"kind": "bucket"}, "time_field": "createdAt",
    },
)
async def _engagements_per_month(ctx: MetricContext):
    records = await crm.sweep(
        ctx.espo, "CEngagement", "createdAt", order_by="createdAt", order="asc"
    )
    return series(crm.bucket_by_month(records, "createdAt", ctx.time_range))


@metric(
    key="engagements_by_status",
    name="Engagements by status",
    shape=SHAPE_BREAKDOWN,
    default_viz=VIZ_BAR,
    cache_mode="cached",
    refresh_seconds=3600,
    description="Current count of engagements grouped by status.",
    builder_definition={
        "entity": "CEngagement", "filters": [],
        "aggregation": {"kind": "group_by", "field": "engagementStatus"},
    },
)
async def _engagements_by_status(ctx: MetricContext):
    records = await crm.sweep(ctx.espo, "CEngagement", "engagementStatus")
    counts: dict[str, int] = {}
    for r in records:
        label = r.get("engagementStatus") or "(none)"
        counts[label] = counts.get(label, 0) + 1
    items = [
        {"label": k, "value": v}
        for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    return breakdown(items)


@metric(
    key="oldest_unassigned_engagements",
    name="Oldest unassigned engagements",
    shape=SHAPE_ROWS,
    default_viz=VIZ_TABLE,
    cache_mode="cached",
    refresh_seconds=1800,
    description="Submitted engagements awaiting a mentor, oldest first.",
    builder_definition={
        "entity": "CEngagement",
        "filters": [{"type": "equals", "attribute": "engagementStatus", "value": "Submitted"}],
        "aggregation": {
            "kind": "list", "orderBy": "createdAt", "order": "asc", "limit": 10,
            "select": ["name", "createdAt"],
            "columns": [{"key": "name", "label": "Engagement", "link": "record"},
                        {"key": "createdAt", "label": "Created"}],
        },
    },
)
async def _oldest_unassigned(ctx: MetricContext):
    records = await crm.sweep(
        ctx.espo,
        "CEngagement",
        "name,createdAt,engagementStatus",
        where=[{"type": "equals", "attribute": "engagementStatus", "value": "Submitted"}],
        order_by="createdAt",
        order="asc",
    )
    records = records[:10]
    columns = [
        {"key": "name", "label": "Engagement", "link": "record"},
        {"key": "created", "label": "Created"},
        {"key": "days", "label": "Days waiting", "align": "right"},
    ]
    out = []
    for r in records:
        out.append({
            "name": r.get("name") or "(unnamed engagement)",
            "created": crm.fmt_date(r.get("createdAt")),
            "days": crm.days_since(r.get("createdAt")),
            "entity": "CEngagement",
            "recordId": r.get("id"),
        })
    return rows(columns, out)


# --- the chapter's three figures (Doug's ruling R5, 12-13-26) ------------------
# Clients served, sessions held and hours mentored, counted by the home
# page's own rules (``portal.chapter.figures``: an engagement with at least
# one Completed session, the sessions, their total length) over the page's
# date range, so nothing is counted in two places by two sets of rules.
# Ambassador Contacts never count (core/session_kinds). One read of the
# range's Completed sessions serves all three in a render; each is cached
# for everyone for fifteen minutes, as the hand-written panel kept them.
CHAPTER_FIGURES_SECONDS = 15 * 60
#: 20,000 sessions, the hand-written panel's own ceiling.
CHAPTER_MAX_PAGES = 100


def _range_where(tr) -> list[dict]:
    fmt = "%Y-%m-%d %H:%M:%S"
    out = []
    if tr is not None and tr.start is not None:
        out.append({"type": "greaterThanOrEquals", "attribute": "dateStart",
                    "value": tr.start.strftime(fmt)})
    if tr is not None and tr.end is not None:
        out.append({"type": "lessThanOrEquals", "attribute": "dateStart",
                    "value": tr.end.strftime(fmt)})
    return out


async def _read_chapter_figures(ctx: MetricContext) -> dict:
    from portal import chapter

    recs = await crm.sweep(
        ctx.espo, "CSession", "dateStart,dateEnd,engagementId,sessionType",
        where=[{"type": "equals", "attribute": "status", "value": "Completed"},
               where_mentoring(), *_range_where(ctx.time_range)],
        order_by="dateStart", order="asc", max_pages=CHAPTER_MAX_PAGES)
    return chapter.figures(chapter.session_facts(mentoring_only(recs)))


async def chapter_figures(ctx: MetricContext) -> dict:
    """The three figures for the context's date range, read once a render."""
    tr = ctx.time_range
    key = ("chapter.figures", tr.store_key if tr is not None else "all")
    task = ctx.shared.get(key)
    if task is None:
        task = ctx.shared[key] = asyncio.ensure_future(_read_chapter_figures(ctx))
    return await asyncio.shield(task)


@metric(
    key="chapter_clients_served",
    name="Clients served",
    shape=SHAPE_SCALAR, default_viz=VIZ_STAT,
    cache_mode="cached", refresh_seconds=CHAPTER_FIGURES_SECONDS, time_aware=True,
    description="Client engagements with at least one Completed session in the date range "
                "(a client with two engagements counts twice).",
)
async def _chapter_clients_served(ctx: MetricContext):
    return scalar((await chapter_figures(ctx))["clients"], unit="clients")


@metric(
    key="chapter_sessions_held",
    name="Sessions held",
    shape=SHAPE_SCALAR, default_viz=VIZ_STAT,
    cache_mode="cached", refresh_seconds=CHAPTER_FIGURES_SECONDS, time_aware=True,
    description="Completed sessions in the date range (an Ambassador Contact never counts).",
)
async def _chapter_sessions_held(ctx: MetricContext):
    return scalar((await chapter_figures(ctx))["sessions"], unit="sessions")


@metric(
    key="chapter_hours_mentored",
    name="Hours mentored",
    shape=SHAPE_SCALAR, default_viz=VIZ_STAT,
    cache_mode="cached", refresh_seconds=CHAPTER_FIGURES_SECONDS, time_aware=True,
    description="The total length of the Completed sessions in the date range.",
)
async def _chapter_hours_mentored(ctx: MetricContext):
    return scalar((await chapter_figures(ctx))["hours"], unit="hours")


# --- the seeded system page --------------------------------------------------
#: The default of ASSIGN_ALLOWED_TEAMS (the Client Administration gate).
ASSIGN_TEAM_DEFAULT = "Client Administration Team"

#: The words a member reads above this page on their home page (ruling R4).
PORTAL_HEADING = "Chapter Analytics"

# The home page's Chapter Analytics (ruling R4): every signed-in member sees
# the page flagged ``portal_dashboard`` on their home page, whether or not
# they may open the application. The year to date is the fiscal year while
# the analytics upgrade is on, the calendar year otherwise (ruling R3).
register_page(
    PageSpec(
        key="system-overview",
        title=PORTAL_HEADING,
        subtitle="Organization-wide activity across mentors, clients, and engagements.",
        scope="system",
        portal_dashboard=True,
        default_range="ytd",
        panels=[
            # The chapter's three figures for the year (ruling R5).
            PanelSpec("chapter_clients", "Clients served this year", "chapter_clients_served", VIZ_STAT, width=4),
            PanelSpec("chapter_sessions", "Sessions held this year", "chapter_sessions_held", VIZ_STAT, width=4),
            PanelSpec("chapter_hours", "Hours mentored this year", "chapter_hours_mentored", VIZ_STAT, width=4),
            PanelSpec("active_mentors", "Total Active Mentors", "active_mentors", VIZ_STAT, width=3),
            PanelSpec("active_engagements", "Active Client Engagements", "active_engagements", VIZ_STAT, width=3),
            PanelSpec("engagements_per_month", "New client engagements per month", "engagements_per_month", VIZ_LINE, width=6),
            PanelSpec("engagements_by_status", "Engagements by status", "engagements_by_status", VIZ_BAR, width=6),
            # Every member sees this page, so nothing on it names a client to
            # everyone (ruling R9, 12-13-26): the one table of engagements by
            # name is limited to the team that assigns mentors. Panel
            # visibility holds team NAMES, so this is the default name of
            # ASSIGN_ALLOWED_TEAMS; a chapter that renamed the team edits the
            # panel's Visible to box. Every other panel is a count or a chart.
            PanelSpec("oldest_unassigned", "Oldest unassigned engagements", "oldest_unassigned_engagements",
                      VIZ_TABLE, width=6, visibility=(ASSIGN_TEAM_DEFAULT,)),
            # "Items awaiting processing" is no longer here (ruling R8,
            # 12-13-26): the Reminders panel carries each queue's count for
            # the staff who work it, the home page's one place for waiting
            # work. The metric ``attention_queue`` stays in the library.
        ],
    )
)
