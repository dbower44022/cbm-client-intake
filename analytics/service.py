"""The analytics engine: time-range building + metric resolution + page render.

``resolve_metric`` dispatches to the metric's ``compute`` (wrapped so a CRM
outage / missing grant / dry-run stub never 500s — it degrades to an
``unavailable`` result the panel shows as a message), applying the hybrid
cache: ``cached`` metrics are served from :class:`analytics.store.AnalyticsStore`
and recomputed on miss/expiry; ``live`` metrics always compute now.

``render_page`` resolves every panel the viewer may see (per-panel visibility on
top of the page gate) and returns the panel payloads for the frontend renderers.
"""

from __future__ import annotations

from core.branding import render_text

import asyncio
import logging
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from assignments.auth import is_member

from typing import Callable

from . import fiscal, named
from .registry import (
    MetricContext,
    MetricSpec,
    PageSpec,
    PanelSpec,
    RecordRef,
    TimeRange,
    get_metric,
    unavailable,
)

log = logging.getLogger("cbm_intake.analytics")


def _now() -> datetime:
    return datetime.now(timezone.utc)


# --- time ranges -------------------------------------------------------------
# Preset key -> (label, days back). "all"/"ytd"/"quarter" are computed specially.
_RANGE_DAYS = {
    "last7d": ("Last 7 days", 7),
    "last30d": ("Last 30 days", 30),
    "last90d": ("Last 90 days", 90),
    "last12mo": ("Last 12 months", 365),
}
RANGE_PRESETS = ("last7d", "last30d", "last90d", "quarter", "ytd", "last12mo", "all")
DEFAULT_RANGE = "last12mo"


def _granularity(start: Optional[datetime], end: datetime) -> str:
    if start is None:
        return "month"
    span = (end - start).days
    if span <= 31:
        return "day"
    if span <= 120:
        return "week"
    return "month"


#: The upgrade's presets (AU2): the rolling ones stay, the calendar quarter
#: and year to date give way to the fiscal choices, and a custom range keeps
#: every calendar period reachable.
UPGRADE_ROLLING = ("last7d", "last30d", "last90d", "last12mo", "all")
#: A page saved with a calendar preset opens on its fiscal twin once the
#: upgrade is on; with the default January start they are the same days.
LEGACY_TO_FISCAL = {"quarter": "fq", "ytd": "fytd"}


def fiscal_month(settings) -> Optional[int]:
    """The fiscal year's first month while ANALYTICS_UPGRADE is on, else None
    (the calendar presets, exactly as before)."""
    if not getattr(settings, "analytics_upgrade", False):
        return None
    return fiscal.valid_month(getattr(settings, "analytics_fiscal_year_start_month", 1))


def build_time_range(
    key: Optional[str],
    *,
    custom_from: Optional[str] = None,
    custom_to: Optional[str] = None,
    now: Optional[datetime] = None,
    fiscal_first_month: Optional[int] = None,
) -> TimeRange:
    """Resolve a range key (or a custom from/to pair) into a concrete window.

    ``fiscal_first_month`` (from :func:`fiscal_month`) turns on the fiscal
    presets of AU2; None keeps the calendar presets exactly as they were."""
    now = now or _now()
    key = key or DEFAULT_RANGE
    if fiscal_first_month:
        return _fiscal_time_range(key, custom_from, custom_to, now, fiscal_first_month)

    if key == "custom" and (custom_from or custom_to):
        start = _parse_dt(custom_from)
        end = _parse_dt(custom_to) or now
        ck = f"custom:{custom_from or ''}:{custom_to or ''}"
        return TimeRange(ck, "Custom range", start, end, _granularity(start, end))
    if key == "all":
        return TimeRange("all", "All time", None, now, "month")
    if key == "ytd":
        start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        return TimeRange("ytd", "Year to date", start, now, _granularity(start, now))
    if key == "quarter":
        q_start_month = 3 * ((now.month - 1) // 3) + 1
        start = now.replace(
            month=q_start_month, day=1, hour=0, minute=0, second=0, microsecond=0
        )
        return TimeRange("quarter", "This quarter", start, now, _granularity(start, now))
    label, days = _RANGE_DAYS.get(key, _RANGE_DAYS[DEFAULT_RANGE])
    key = key if key in _RANGE_DAYS else DEFAULT_RANGE
    start = now - timedelta(days=days)
    return TimeRange(key, label, start, now, _granularity(start, now))


def _fiscal_time_range(key: str, custom_from, custom_to, now: datetime, fm: int) -> TimeRange:
    """The upgrade's ranges: fiscal periods, the rolling presets, all time
    and a custom range whose end day is included."""
    key = LEGACY_TO_FISCAL.get(key, key)
    today = now.astimezone(timezone.utc).date()
    if key == "custom" and (custom_from or custom_to):
        start = _parse_dt(custom_from)
        end_day = fiscal.to_day(_parse_dt(custom_to))
        # A custom range names whole days: its end day is included.
        end = min(fiscal.day_last_moment(end_day + timedelta(days=1)), now) if end_day else now
        ck = f"custom:{custom_from or ''}:{custom_to or ''}"
        label = "Custom range"
        if start is not None and end_day is not None:
            label = fiscal.Span(start.date(), end_day + timedelta(days=1)).label()
        return TimeRange(ck, label, start, end, _granularity(start, end), fiscal_month=fm)
    period = fiscal.resolve(key, today, fm)
    if period is not None:
        start = fiscal.day_start(period.full.start)
        end = now if period.current else fiscal.day_last_moment(period.full.end)
        ck = f"{key}@{period.full.start.isoformat()}:{fiscal.to_day(end).isoformat()}"
        return TimeRange(period.key, period.label, start, end, _granularity(start, end),
                         cache_key=ck, period=period, fiscal_month=fm)
    tr = build_time_range(key if key in UPGRADE_ROLLING else DEFAULT_RANGE, now=now)
    tr.fiscal_month = fm
    return tr


def range_options(tr: TimeRange, now: Optional[datetime] = None) -> list[dict[str, str]]:
    """Every choice the period picker offers, with its words and its group."""
    if not tr.fiscal_month:
        return [{"key": k, "label": k, "group": ""} for k in RANGE_PRESETS]
    today = (now or _now()).astimezone(timezone.utc).date()
    rolling = {k: lbl for k, (lbl, _) in _RANGE_DAYS.items()}
    rolling["all"] = "All time"
    out = fiscal.picker(today, tr.fiscal_month)
    out += [{"key": k, "label": rolling[k], "group": "Rolling"} for k in UPGRADE_ROLLING]
    out.append({"key": "custom", "label": "Custom range…", "group": "Rolling"})
    return out


def range_payload(tr: TimeRange) -> dict[str, Any]:
    body = {
        "key": tr.key,
        "label": tr.label,
        "start": tr.start.isoformat() if tr.start else None,
        "end": tr.end.isoformat() if tr.end else None,
        "granularity": tr.granularity,
        "presets": list(RANGE_PRESETS),
    }
    if tr.fiscal_month:
        # The upgrade's picker: its choices carry their own words.
        body["options"] = range_options(tr)
        body["fiscalFirstMonth"] = tr.fiscal_month
    return body


def _parse_dt(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    text = value.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[: len(fmt) + 2].strip(), fmt).replace(
                tzinfo=timezone.utc
            )
        except ValueError:
            continue
    return None


# --- cache keys --------------------------------------------------------------
def _context_key(ctx: MetricContext) -> str:
    if ctx.record is None:
        return "system"
    return f"{ctx.record.entity}:{ctx.record.record_id}"


def _range_key(spec: MetricSpec, ctx: MetricContext) -> str:
    if not spec.time_aware or ctx.time_range is None:
        return "all"
    return ctx.time_range.store_key


# --- resolution --------------------------------------------------------------
async def _safe_compute(spec: MetricSpec, ctx: MetricContext):
    if spec.source == "crm" and ctx.espo is None:
        return unavailable(
            spec.shape,
            "Analytics data source isn't configured on this deployment.",
        )
    try:
        return await spec.compute(ctx)
    except Exception as exc:  # noqa: BLE001 — a metric error must never 500 the page
        log.warning("metric %s failed: %s", spec.key, exc)
        return unavailable(spec.shape, "This metric couldn't be computed right now.")


async def resolve_metric(
    spec: MetricSpec, ctx: MetricContext, *, force: bool = False
) -> dict[str, Any]:
    """Compute (or serve from cache) one metric; returns the panel payload."""
    context_key = _context_key(ctx)
    range_key = _range_key(spec, ctx)
    # Record-scoped metrics run AS THE USER (ACL-bounded), so they are NEVER
    # cached — a shared per-record cache could leak one viewer's ACL scope to
    # another. They're bounded to one record's related set, so live is cheap.
    cached_ok = (
        spec.cache_mode == "cached" and ctx.store is not None and ctx.record is None
    )

    if cached_ok and not force:
        hit = await ctx.store.get_cached(spec.key, context_key, range_key)
        if hit and hit["expires_at"] > _now():
            payload = dict(hit["result"])
            payload["cached"] = True
            return payload

    result = await _safe_compute(spec, ctx)
    payload = result.as_payload(computed_at=_now(), cached=False)
    if cached_ok and result.error is None:
        ttl = spec.refresh_seconds or ctx.settings.analytics_default_cache_ttl_seconds
        await ctx.store.put_cached(
            spec.key,
            context_key,
            range_key,
            result=payload,
            expires_at=_now() + timedelta(seconds=max(ttl, 1)),
        )
    return payload


async def invalidate_page_cache(
    page: PageSpec,
    *,
    store,
    time_range: TimeRange,
    record: Optional[RecordRef] = None,
    metric_lookup: Optional[Callable[[str], Optional[MetricSpec]]] = None,
) -> None:
    """Drop cached results for a page's metrics (manual Refresh) so the next
    render recomputes them."""
    if store is None:
        return
    lookup = metric_lookup or get_metric
    context_key = "system" if record is None else f"{record.entity}:{record.record_id}"
    for panel in page.panels:
        spec = lookup(panel.metric_key)
        if spec is None or spec.cache_mode != "cached":
            continue
        rk = time_range.store_key if spec.time_aware else "all"
        await store.invalidate(spec.key, context_key, rk)


def page_spec_from_row(row: dict) -> PageSpec:
    """Build a PageSpec from a stored ``analytics_page`` row (inline panels)."""
    panels = []
    for p in row.get("panels") or []:
        vis = p.get("visibility")
        panels.append(
            PanelSpec(
                key=p.get("key") or p.get("metric_key") or "panel",
                title=p.get("title") or "",
                metric_key=p.get("metric_key") or "",
                viz=p.get("viz") or "stat",
                width=int(p.get("width") or 4),
                config=p.get("config") or {},
                visibility=tuple(vis) if vis else None,
            )
        )
    return PageSpec(
        key=row["key"],
        title=row.get("title") or row["key"],
        scope=row.get("scope") or "system",
        subtitle=row.get("subtitle") or "",
        team_gate=tuple(row.get("team_gate") or ()),
        portal_dashboard=bool(row.get("portal_dashboard")),
        default_range=row.get("default_range") or "last12mo",
        panels=panels,
        options=row.get("options") if isinstance(row.get("options"), dict) else {},
    )


async def render_page(
    page: PageSpec,
    *,
    user: dict,
    settings,
    espo,
    store,
    time_range: TimeRange,
    record: Optional[RecordRef] = None,
    force: bool = False,
    metric_lookup: Optional[Callable[[str], Optional[MetricSpec]]] = None,
    submission_store=None,
    compare_mode: Optional[str] = None,
    baselines: Optional[dict[str, dict]] = None,
    filtered: bool = False,
    active_filters: Optional[list] = None,
    shared: Optional[dict] = None,
) -> dict[str, Any]:
    """Resolve every panel the viewer may see; panels compute concurrently.

    ``compare_mode`` (the analytics upgrade, AU3) computes every metric that
    follows the date range a second time over the earlier span; None or
    "none" computes each panel once, exactly as before."""
    lookup = metric_lookup or get_metric
    from . import compare
    from .registry import switched_off

    cmp_plan = compare.plan(time_range, compare_mode or fiscal.COMPARE_NONE)

    # One dict for every panel of this render (MetricContext.shared).
    shared = dict(shared or {})

    visible = [
        p
        for p in page.panels
        if (not p.visibility or is_member(user, list(p.visibility)))
        and not switched_off(p.metric_key, settings)
    ]

    async def _one(panel):
        spec = lookup(panel.metric_key)
        if spec is None:
            # The metric was deleted/hidden (or never existed) — drop the panel
            # cleanly rather than showing a broken tile.
            return None
        if await named.withheld(user, settings, spec, espo):
            # A ranking, or a breakdown by a field that names, names people:
            # only the Analytics team and CRM administrators receive one,
            # wherever it is drawn (Doug's rulings 12-18-26, #133;
            # analytics/named.py).
            return None
        ctx = MetricContext(
            settings=settings,
            espo=espo,
            store=store,
            submission_store=submission_store,
            time_range=time_range,
            record=record,
            lookup=lookup,
            shared=shared,
        )
        narrowed = None
        if active_filters:
            # A dashboard filter (AU7): the figure computed live, narrowed.
            from . import filters as flt

            n_spec, n_ctx, n = await flt.narrow_spec(spec, replace(ctx, lookup=lookup),
                                                     active_filters, lookup)
            if n_spec is not None:
                spec, ctx = n_spec, n_ctx
            narrowed = {"applied": n.applied if n_spec is not None else [], "missed": n.missed}
        result = await resolve_metric(spec, ctx, force=force)
        out = {
            "key": panel.key,
            "title": panel.title,
            "viz": panel.viz,
            "width": panel.width,
            "config": panel.config,
            "result": result,
        }
        if panel.viz == "rank":
            # What the ranked list counts, for its count: "8 mentors" (#129 (d)).
            from .builder import ranked_noun

            noun = await ranked_noun(spec.drill_row(), espo)
            if noun:
                out["noun"] = noun
        if narrowed is not None:
            # A ratio or a funnel names the filters its parts could not take.
            extra = ((result or {}).get("data") or {}).get("missedFilters") or []
            if extra:
                narrowed["missed"] = sorted(set(narrowed["missed"]) | set(extra))
            out["filtered"] = narrowed
        if cmp_plan.mode != fiscal.COMPARE_NONE:
            earlier = full = None
            if spec.time_aware and cmp_plan.earlier is not None:
                earlier, full = await asyncio.gather(
                    resolve_metric(spec, _with_range(ctx, cmp_plan.earlier), force=force),
                    resolve_metric(spec, _with_range(ctx, cmp_plan.full), force=force)
                    if cmp_plan.full is not None else _none(),
                )
            compare.attach(out, cmp_plan, earlier, full, time_aware=spec.time_aware)
        if baselines and time_range.fiscal_month:
            from . import baselines as bl

            bl.attach(out, baselines.get(spec.key), time_range,
                      time_aware=spec.time_aware, filtered=filtered or bool(active_filters))
        return out

    panels = [p for p in await asyncio.gather(*(_one(p) for p in visible)) if p is not None]
    body = {
        "page": {
            "key": page.key,
            "title": page.title,
            "subtitle": render_text(page.subtitle),
            "scope": page.scope,
            "defaultRange": page.default_range,
        },
        "timeRange": range_payload(time_range),
        "panels": list(panels),
    }
    if time_range.fiscal_month:
        body["compare"] = {
            "mode": cmp_plan.mode,
            "label": cmp_plan.label(),
            "reason": cmp_plan.reason,
            "default": compare.mode_of((page.options or {}).get("compare")),
            "options": [{"key": k, "label": fiscal.COMPARE_LABELS[k]} for k in fiscal.COMPARE_MODES],
        }
    return body


def _with_range(ctx: MetricContext, tr: TimeRange) -> MetricContext:
    """The same context over another range (the comparison's earlier span)."""
    return replace(ctx, time_range=tr)


async def _none():
    return None
