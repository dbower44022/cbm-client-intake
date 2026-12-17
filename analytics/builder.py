"""Builder metrics — execute a stored entity + filters + aggregation definition.

A builder metric (``source='crm'``, an ``analytics_metric`` DB row) is turned
into a :class:`~analytics.registry.MetricSpec` by :func:`builder_spec`, so panels
reference it by key exactly like a code-registered metric. The definition JSON:

    {
      "filters": [{"type","attribute","value"}, ...],   # EspoCRM where clauses
      "aggregation": {"kind": "count|sum|avg|group_by|bucket|list|rank", ...},
      "time_field": "createdAt"                          # for bucket / range filter
    }

A ``rank`` aggregation (prds/ranking-metrics-plan.md, rulings RK1 to RK4) is a
stack ranking: ``{"kind": "rank", "by": ["mentorProfile"], "field": <numeric
field to sum, or absent to count>, "topN": 10, "time_field": <date field, or
absent for all time>, "time_field_type": "date|datetime", "credit_comentors":
false}``. ``by`` may name
two links, ``["engagement", "mentorProfile"]``, with ``"via_entity":
"CEngagement"``, the record type the first one reaches (one step only).
``credit_comentors`` (RK4) applies only when the ranking credits an
engagement's mentor. Its result is a
breakdown, highest first, each item carrying its place (ties share one).

The aggregation ``kind`` determines the result shape (validated on save).
"""

from __future__ import annotations

import calendar
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from core import member_kinds

from . import crm
from .links import parent_fields
from .registry import (
    SHAPE_BREAKDOWN,
    SHAPE_MATRIX,
    SHAPE_ROWS,
    SHAPE_SCALAR,
    SHAPE_SERIES,
    VIZ_BAR,
    VIZ_FUNNEL,
    VIZ_LINE,
    VIZ_RANK,
    VIZ_STACKED,
    VIZ_STAT,
    VIZ_TABLE,
    MetricContext,
    MetricResult,
    MetricSpec,
    breakdown,
    rows,
    scalar,
    series,
    unavailable,
)

AGG_KINDS = ("count", "sum", "avg", "group_by", "bucket", "list", "rank")
# The analytics upgrade (AU8): metrics built from saved metrics. Offered only
# while ANALYTICS_UPGRADE is on.
UPGRADE_KINDS = ("ratio", "funnel")
ALL_KINDS = AGG_KINDS + UPGRADE_KINDS

_SHAPE_FOR_KIND = {
    "count": SHAPE_SCALAR, "sum": SHAPE_SCALAR, "avg": SHAPE_SCALAR,
    "group_by": SHAPE_BREAKDOWN, "bucket": SHAPE_SERIES, "list": SHAPE_ROWS,
    "rank": SHAPE_BREAKDOWN,
    "ratio": SHAPE_SCALAR, "funnel": SHAPE_BREAKDOWN,
}
# Kinds that compute over the page's date range (the rest use their filters).
TIME_AWARE_KINDS = ("bucket", "rank")
RANK_TOP_DEFAULT = 10
_DEFAULT_VIZ = {
    SHAPE_SCALAR: VIZ_STAT, SHAPE_SERIES: VIZ_LINE,
    SHAPE_BREAKDOWN: VIZ_BAR, SHAPE_ROWS: VIZ_TABLE,
}


# Relative-date filter operators (resolved to a concrete datetime bound at
# compute time, so a count stays a cheap server-side query — e.g. "sessions
# created in the last 30 days"). `unit` ∈ {day, week, month}.
REL_FILTER_TYPES = ("relativeAfter", "relativeBefore")


def _shift_back(now: datetime, n: int, unit: str) -> datetime:
    if unit == "week":
        return now - timedelta(weeks=n)
    if unit == "month":
        y, m = now.year, now.month - n
        while m <= 0:
            m += 12
            y -= 1
        day = min(now.day, calendar.monthrange(y, m)[1])
        return now.replace(year=y, month=m, day=day)
    return now - timedelta(days=n)  # default: days


def resolve_filters(
    filters: list[dict[str, Any]], *, now: Optional[datetime] = None
) -> list[dict[str, Any]]:
    """Turn any relative-date clauses into concrete EspoCRM ``after`` / ``before``
    date filters (evaluated at compute time), leaving other clauses untouched."""
    now = now or datetime.now(timezone.utc)
    out: list[dict[str, Any]] = []
    for f in filters or []:
        if f.get("type") in REL_FILTER_TYPES:
            try:
                n = int(f.get("value") or 0)
            except (TypeError, ValueError):
                n = 0
            cutoff = _shift_back(now, n, f.get("unit", "day"))
            out.append({
                "type": "after" if f["type"] == "relativeAfter" else "before",
                "attribute": f.get("attribute"),
                "value": cutoff.strftime("%Y-%m-%d %H:%M:%S"),
            })
        else:
            out.append(f)
    return out


def shape_for_kind(kind: str) -> Optional[str]:
    return _SHAPE_FOR_KIND.get(kind)


def shape_for(agg: dict[str, Any]) -> Optional[str]:
    """The result shape of an aggregation: a grouping by two fields is a
    matrix (AU8); everything else follows its kind."""
    if agg.get("kind") == "group_by" and agg.get("field2"):
        return SHAPE_MATRIX
    return shape_for_kind(agg.get("kind"))


def default_viz_for_shape(shape: str) -> str:
    return _DEFAULT_VIZ.get(shape, VIZ_STAT)


def default_viz_for_kind(kind: str, agg: Optional[dict[str, Any]] = None) -> str:
    """A ranking opens as a ranked list, a funnel as a funnel, a grouping by
    two fields as stacked bars; every other kind by its shape."""
    if kind == "rank":
        return VIZ_RANK
    if kind == "funnel":
        return VIZ_FUNNEL
    if agg and shape_for(agg) == SHAPE_MATRIX:
        return VIZ_STACKED
    return default_viz_for_shape(shape_for_kind(kind) or SHAPE_SCALAR)


def is_time_aware(agg: dict[str, Any], parts_time_aware: bool = False) -> bool:
    """Whether a builder metric follows the page's date range: "Over time"
    always; a ranking when its author picked a date (RK2); a ratio or a
    funnel when any of its parts does (``parts_time_aware``, AU8)."""
    kind = agg.get("kind")
    if kind == "rank":
        return bool(agg.get("time_field"))
    if kind in UPGRADE_KINDS:
        return parts_time_aware
    return kind in TIME_AWARE_KINDS


def _range_filters(attribute: str, field_type: str, tr) -> list[dict[str, Any]]:
    """The page's date range as CRM filters on one date field (RK2). A
    ``date`` field compares by day; a ``datetime`` by the stored UTC stamp."""
    if tr is None:
        return []
    fmt = "%Y-%m-%d" if field_type == "date" else "%Y-%m-%d %H:%M:%S"
    out: list[dict[str, Any]] = []
    if tr.start is not None:
        out.append({"type": "greaterThanOrEquals", "attribute": attribute,
                    "value": tr.start.astimezone(timezone.utc).strftime(fmt)})
    if tr.end is not None:
        out.append({"type": "lessThanOrEquals", "attribute": attribute,
                    "value": tr.end.astimezone(timezone.utc).strftime(fmt)})
    return out


def rank_items(totals: dict[str, float], names: dict[str, str],
               top_n: Optional[int]) -> list[dict[str, Any]]:
    """Totals per person -> ranked breakdown items, highest first.

    Ties share a place and the next place skips (1, 2, 2, 4). ``top_n`` keeps
    the places up to N, so a tie at the last place keeps everyone in it.
    Names break ties in the order shown, never in the place."""
    ordered = sorted(totals.items(), key=lambda kv: (-kv[1], (names.get(kv[0]) or "").lower()))
    items: list[dict[str, Any]] = []
    place = 0
    prev = None
    for i, (pid, value) in enumerate(ordered, start=1):
        if value != prev:
            place, prev = i, value
        if top_n and place > top_n:
            break
        value = int(value) if float(value).is_integer() else round(value, 2)
        items.append({"label": names.get(pid) or pid, "value": value, "rank": place, "id": pid})
    return items


# Ids per read when a ranking follows a second link (RK3). The where clause
# rides in the GET query string, about 55 characters an id once encoded, and
# a web server refuses a request line over 8 KB: 40 ids is about 2.2 KB.
RANK_VIA_BATCH = 40


async def _second_link(espo, via_entity: str, link: str,
                       ids: list[str]) -> dict[str, tuple[str, str]]:
    """First-link record id -> (person id, name) through ``link`` on
    ``via_entity``, read in batches of ids (RK3, one step only)."""
    out: dict[str, tuple[str, str]] = {}
    for i in range(0, len(ids), RANK_VIA_BATCH):
        chunk = ids[i:i + RANK_VIA_BATCH]
        recs = await crm.sweep(espo, via_entity, f"id,{link}Id,{link}Name",
                               where=[{"type": "in", "attribute": "id", "value": chunk}])
        for r in recs:
            if r.get("id") and r.get(link + "Id"):
                out[r["id"]] = (r[link + "Id"], r.get(link + "Name") or "")
    return out


# What a ranked list counts, named by the record type it ranks: "8 mentors"
# (Doug's ruling 129 (d), 12-17-26). A record type not listed here leaves the
# count saying "records".
RANKED_NOUNS = {
    "CMentorProfile": "mentor|mentors",
    "CPartnerProfile": "partner|partners",
    "CSponsorProfile": "funder|funders",
    "CClientProfile": "client|clients",
    "CEngagement": "engagement|engagements",
    "CSession": "session|sessions",
    "CEvent": "event|events",
    "Account": "company|companies",
    "Contact": "contact|contacts",
    "User": "user|users",
}


async def ranked_noun(row: Optional[dict[str, Any]], espo) -> Optional[str]:
    """The noun a ranking's count names, as ``"mentor|mentors"``: the record
    type its last link reaches (RK3), read from the CRM's metadata. None for
    a metric that is not a ranking, a record type ``RANKED_NOUNS`` does not
    name, or a link the CRM does not describe; the page then says "records".
    Reads the link's whole definition and indexes it, never a scalar key
    (root ``CLAUDE.md``, the scalar metadata gotcha). Never raises."""
    agg = (((row or {}).get("definition") or {}).get("aggregation")) or {}
    if agg.get("kind") != "rank":
        return None
    by = agg.get("by") or []
    if isinstance(by, str):
        by = [by]
    if not by or len(by) > 2 or not all(isinstance(b, str) and b for b in by):
        return None
    source = row.get("entity") if len(by) == 1 else agg.get("via_entity")
    if not source or espo is None or not hasattr(espo, "metadata"):
        return None
    try:
        link = await espo.metadata(f"entityDefs.{source}.links.{by[-1]}")
    except Exception:  # noqa: BLE001 — a count's noun never fails a page
        return None
    foreign = link.get("entity") if isinstance(link, dict) else None
    return RANKED_NOUNS.get(foreign or "")


ENGAGEMENT = "CEngagement"
MENTOR_LINK = "mentorProfile"       # CEngagement's lead mentor
COMENTOR_LINK = "additionalMentors"  # CEngagement's co-mentors (a relationship)
# Mentors whose co-mentored engagements are read at once (RK4).
COMENTOR_READS_AT_ONCE = 5


def ranks_engagement_mentor(entity: str, by: list[str], via: Optional[str]) -> bool:
    """Whether a ranking credits an engagement's mentor: engagements ranked
    by their mentor, or records reaching it through their engagement. Only
    then does "Credit co-mentors too" apply (RK4)."""
    if len(by) == 1:
        return entity == ENGAGEMENT and by[0] == MENTOR_LINK
    return len(by) == 2 and via == ENGAGEMENT and by[1] == MENTOR_LINK


async def _comentors_by_engagement(espo) -> dict[str, list[tuple[str, str]]]:
    """Engagement id -> its co-mentors (id, name), read from each mentor's
    side: one relationship read per mentor, never one per engagement (RK4).

    ``additionalMentors`` is a relationship, so it cannot ride a list read;
    its reverse link on the mentor is read from the CRM's metadata. A mentor
    whose read fails is skipped and logged, so one refusal costs that
    mentor's co-mentor credit, never the ranking."""
    import asyncio
    import logging

    log = logging.getLogger("cbm_intake.analytics.builder")
    try:
        spec = await espo.metadata(f"entityDefs.{ENGAGEMENT}.links.{COMENTOR_LINK}")
    except Exception as exc:  # noqa: BLE001 — co-mentor credit is best-effort
        log.warning("ranking: co-mentor link not readable: %s", exc)
        return {}
    reverse = spec.get("foreign") if isinstance(spec, dict) else None
    mentor_entity = (spec.get("entity") if isinstance(spec, dict) else None) or "CMentorProfile"
    if not reverse:
        log.warning("ranking: %s.%s has no reverse link; co-mentors get no credit", ENGAGEMENT, COMENTOR_LINK)
        return {}
    # A member is never credited as a co-mentor (core/member_kinds, #102).
    mentors = await crm.sweep(espo, mentor_entity, "id,name",
                              where=[member_kinds.where_mentoring_profile()])
    out: dict[str, list[tuple[str, str]]] = {}
    gate = asyncio.Semaphore(COMENTOR_READS_AT_ONCE)

    async def one(m: dict[str, Any]) -> None:
        # One page of 200 (the CRM's limit): no mentor co-mentors more.
        async with gate:
            try:
                env = await espo.list_related(mentor_entity, m["id"], reverse, select="id",
                                              max_size=crm.SWEEP_PAGE)
            except Exception as exc:  # noqa: BLE001
                log.warning("ranking: co-mentored engagements of %s not readable: %s", m["id"], exc)
                return
            for e in (env or {}).get("list") or []:
                if e.get("id"):
                    out.setdefault(e["id"], []).append((m["id"], m.get("name") or ""))

    await asyncio.gather(*(one(m) for m in mentors if m.get("id")))
    return out


async def _member_ids(espo) -> set[str]:
    """The ids of the mentor profiles typed Member (core/member_kinds)."""
    import logging

    try:
        rows = await crm.sweep(espo, "CMentorProfile", "id",
                               where=[member_kinds.where_members()])
    except Exception as exc:  # noqa: BLE001 — a ranking never fails on this
        logging.getLogger("cbm_intake.analytics.builder").warning(
            "ranking: members not readable, so none is left out: %s", exc)
        return set()
    return {r["id"] for r in rows if r.get("id")}


async def _execute_rank(entity: str, agg: dict[str, Any], filters: list[dict[str, Any]],
                        ctx: MetricContext) -> MetricResult:
    """A stack ranking by a link on the record, or one step further (RK3)."""
    by = agg.get("by") or []
    if isinstance(by, str):
        by = [by]
    if not by or len(by) > 2 or not all(by):
        return unavailable(SHAPE_BREAKDOWN, "This ranking needs someone to rank by.")
    via = agg.get("via_entity") or None
    if len(by) == 2 and not via:
        return unavailable(SHAPE_BREAKDOWN, "This ranking does not say which record its first link reaches.")
    link = by[0]
    field = agg.get("field") or None
    tf = agg.get("time_field") or None
    where = list(filters)
    if tf:
        where += _range_filters(tf, agg.get("time_field_type") or "datetime", ctx.time_range)
    select = [link + "Id", link + "Name", "id"] + ([field] if field else [])
    recs = await crm.sweep(ctx.espo, entity, ",".join(dict.fromkeys(select)), where=where)

    # Who each record credits: its own link, or that link's record's link.
    if len(by) == 2:
        first_ids = list(dict.fromkeys(r[link + "Id"] for r in recs if r.get(link + "Id")))
        hop = await _second_link(ctx.espo, via, by[1], first_ids)
        credit = {fid: [p] for fid, p in hop.items()}
    else:
        credit = {}
        for r in recs:
            if r.get(link + "Id"):
                credit[r[link + "Id"]] = [(r[link + "Id"], r.get(link + "Name") or "")]

    # RK4: an engagement's co-mentors share its credit in full, when asked.
    # The engagement is the record itself (engagements ranked by mentor) or
    # the record's first link (sessions through their engagement).
    eng_of = None
    if agg.get("credit_comentors") and ranks_engagement_mentor(entity, by, via):
        eng_of = (lambda r: r.get("id")) if len(by) == 1 else (lambda r: r.get(link + "Id"))
        comentors = await _comentors_by_engagement(ctx.espo)

    # A member is never ranked as a mentor (core/member_kinds, #102). Their
    # ids are read once and dropped from the totals; ids are unique across
    # record types, so this touches no one ranked by another link. A failed
    # read leaves the ranking whole and says so in the log.
    members = await _member_ids(ctx.espo)

    totals: dict[str, float] = {}
    names: dict[str, str] = {}
    for r in recs:
        people = list(credit.get(r.get(link + "Id") or "") or [])
        if eng_of is not None:
            seen = {pid for pid, _ in people}
            people += [p for p in comentors.get(eng_of(r) or "", []) if p[0] not in seen]
        if not people:
            continue  # a record with no one to credit is left out of a ranking
        if field:
            try:
                add = float(r.get(field) or 0)
            except (TypeError, ValueError):
                continue
        else:
            add = 1
        for pid, name in people:
            if pid in members:
                continue
            totals[pid] = totals.get(pid, 0) + add
            if name:
                names[pid] = name
    top = agg.get("topN", RANK_TOP_DEFAULT)
    top = top if isinstance(top, int) and top > 0 else None
    return breakdown(rank_items(totals, names, top))


def base_filters(row: dict[str, Any], ctx: MetricContext) -> list[dict[str, Any]]:
    """The where clauses every computation of a builder metric starts from:
    its own filters, the record it is shown on, relative dates resolved, and
    the standing rules for Sessions and Mentors. The drill-down
    (``analytics/drill.py``) reads a figure's records with exactly these."""
    entity = row.get("entity")
    defn = row.get("definition") or {}
    filters = [dict(f) for f in (defn.get("filters") or [])]

    # Record-scoped injection (Phase C): the page injects the current record id.
    cp = row.get("context_param")
    if ctx.record and cp:
        filters.append({"type": "equals", "attribute": cp, "value": ctx.record.record_id})

    # Resolve relative-date filters ("in the last N days") into concrete date
    # bounds now, so they stay a server-side filter (a count never sweeps).
    filters = resolve_filters(filters)

    # Ambassador contacts are never mentoring, so no builder metric over
    # Sessions counts, totals, groups, lists or ranks them (Doug, 12-04-26;
    # core/session_kinds.py, as every other count of sessions).
    if entity == "CSession":
        from core.session_kinds import where_mentoring
        filters.append(where_mentoring())
    # Members are never mentors, so no builder metric over Mentors counts,
    # totals, groups, lists or ranks them (core/member_kinds, #102).
    if entity == "CMentorProfile":
        filters.append(member_kinds.where_mentoring_profile())
    return filters


async def execute(row: dict[str, Any], ctx: MetricContext) -> MetricResult:
    entity = row.get("entity")
    fallback_shape = row.get("result_shape") or SHAPE_SCALAR
    kind0 = ((row.get("definition") or {}).get("aggregation") or {}).get("kind")
    if kind0 in UPGRADE_KINDS:
        from . import composite

        return await composite.execute(row, ctx)
    if not entity:
        return unavailable(fallback_shape, "This metric has no entity configured.")
    defn = row.get("definition") or {}
    agg = defn.get("aggregation") or {}
    kind = agg.get("kind")
    filters = base_filters(row, ctx)

    if kind == "count":
        n = await crm.count(ctx.espo, entity, filters)
        return scalar(n, unit=agg.get("unit"))

    if kind in ("sum", "avg"):
        field = agg.get("field")
        if not field:
            return unavailable(SHAPE_SCALAR, "This metric needs a numeric field.")
        recs = await crm.sweep(ctx.espo, entity, field + ",id", where=filters)
        vals: list[float] = []
        for r in recs:
            try:
                vals.append(float(r.get(field)))
            except (TypeError, ValueError):
                continue
        v = sum(vals) if kind == "sum" else (sum(vals) / len(vals) if vals else 0)
        return scalar(round(v, 2), unit=agg.get("unit"))

    if kind == "group_by" and agg.get("field2"):
        return await _execute_matrix(entity, agg, filters, ctx)

    if kind == "group_by":
        field = agg.get("field")
        if not field:
            return unavailable(SHAPE_BREAKDOWN, "This metric needs a group-by field.")
        recs = await crm.sweep(ctx.espo, entity, field + ",id", where=filters)
        counts: dict[str, int] = {}
        for r in recs:
            k = r.get(field)
            k = "(none)" if k in (None, "") else str(k)
            counts[k] = counts.get(k, 0) + 1
        items = [{"label": k, "value": v} for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
        topn = agg.get("topN")
        if isinstance(topn, int) and topn > 0 and len(items) > topn:
            head = items[:topn]
            rest = sum(i["value"] for i in items[topn:])
            if rest:
                head.append({"label": "Other", "value": rest})
            items = head
        return breakdown(items)

    if kind == "rank":
        return await _execute_rank(entity, agg, filters, ctx)

    if kind == "bucket":
        tf = row.get("time_field") or defn.get("time_field") or "createdAt"
        recs = await crm.sweep(ctx.espo, entity, tf + ",id", where=filters, order_by=tf, order="asc")
        interval = agg.get("interval") or "month"
        cumulative = bool(agg.get("cumulative"))
        if interval == "month" and not cumulative:
            # Every trend saved before the upgrade: exactly as it was (AU8).
            return series(crm.bucket_by_month(recs, tf, ctx.time_range))
        if interval == "auto":
            interval = getattr(ctx.time_range, "granularity", None) or "month"
        tr = ctx.time_range
        res = series(crm.bucket_by_interval(
            recs, tf, tr, interval if interval in _INTERVALS else "month", cumulative=cumulative,
            first_month=(getattr(tr, "fiscal_month", 0) or 1)))
        res.data["cumulative"] = cumulative
        res.data["interval"] = interval
        return res

    if kind == "list":
        select_fields = agg.get("select") or ["name", "createdAt"]
        columns = agg.get("columns") or [
            {"key": "name", "label": "Name", "link": "record"},
            {"key": "createdAt", "label": "Created"},
        ]
        order_by = agg.get("orderBy") or "createdAt"
        order = agg.get("order") or "desc"
        limit = int(agg.get("limit") or 10)
        sel = ",".join(dict.fromkeys(list(select_fields) + ["id"] + parent_fields(entity)))
        recs = await crm.sweep(ctx.espo, entity, sel, where=filters, order_by=order_by, order=order)
        recs = recs[:limit]
        out = []
        for r in recs:
            item = {c["key"]: r.get(c.get("field") or c["key"]) for c in columns}
            item["entity"] = entity
            item["recordId"] = r.get("id")
            item.update({f: r.get(f) for f in parent_fields(entity) if r.get(f)})
            out.append(item)
        return rows(columns, out)

    return unavailable(fallback_shape, f"Unknown aggregation {kind!r}.")


_INTERVALS = ("day", "week", "month", "quarter", "fiscal_year")


async def _execute_matrix(entity: str, agg: dict[str, Any], filters: list[dict[str, Any]],
                          ctx: MetricContext) -> MetricResult:
    """Records counted by two fields (AU8): one row per value of the first,
    one column per value of the second, both largest first."""
    f1, f2 = agg.get("field"), agg.get("field2")
    if not f1 or not f2:
        return unavailable(SHAPE_MATRIX, "This metric needs two group-by fields.")
    recs = await crm.sweep(ctx.espo, entity, f"{f1},{f2},id", where=filters)

    def key(v):
        return "(none)" if v in (None, "") else str(v)

    cells: dict[tuple[str, str], int] = {}
    rtot: dict[str, int] = {}
    ctot: dict[str, int] = {}
    for r in recs:
        a, b = key(r.get(f1)), key(r.get(f2))
        cells[(a, b)] = cells.get((a, b), 0) + 1
        rtot[a] = rtot.get(a, 0) + 1
        ctot[b] = ctot.get(b, 0) + 1
    rows_ = sorted(rtot, key=lambda k: (-rtot[k], k))
    cols = sorted(ctot, key=lambda k: (-ctot[k], k))
    topn = agg.get("topN")
    if isinstance(topn, int) and topn > 0:
        rows_ = rows_[:topn]
    return MetricResult(SHAPE_MATRIX, {
        "rowField": f1, "colField": f2, "columns": cols,
        "rows": [{"label": a, "values": [cells.get((a, b), 0) for b in cols], "total": rtot[a]}
                 for a in rows_],
        "format": "number"})


def builder_spec(row: dict[str, Any]) -> MetricSpec:
    """Wrap a stored metric row as a MetricSpec (compute = execute the definition)."""

    async def compute(ctx: MetricContext) -> MetricResult:
        return await execute(row, ctx)

    shape = row.get("result_shape") or SHAPE_SCALAR
    spec = MetricSpec(
        key=row["key"],
        name=row.get("name") or row["key"],
        compute=compute,
        shape=shape,
        source=row.get("source") or "crm",
        default_viz=row.get("default_viz") or default_viz_for_shape(shape),
        applies_to=tuple(row.get("applies_to") or ["system"]),
        cache_mode=row.get("cache_mode") or "cached",
        refresh_seconds=int(row.get("refresh_seconds") or 0),
        time_aware=bool(row.get("time_aware")),
        description=row.get("description") or "",
    )
    spec.definition_row = row
    return spec
