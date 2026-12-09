"""Comparison with an earlier period (prds/analytics-upgrade-plan.md, AU3).

A page offers *Compare with*: nothing, the previous period, or the same period
last year. The page's author sets the default (stored in the page's options)
and any viewer may change it. Every metric that follows the date range is
computed a second time over the earlier span, which :mod:`analytics.fiscal`
works out: a period not yet over is compared with the same days of the earlier
period, a completed one whole to whole, a rolling or custom range with the
equal span before it or the same dates a year earlier.

The earlier result is cached under its own span (``cmp@<start>:<end>``), so
the cache key carries the comparison. While the current period is not over,
the earlier period's whole span is computed too, for the hover that shows its
full total. A metric that does not follow the date range shows no comparison
and says why.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from . import fiscal
from .registry import (
    SHAPE_BREAKDOWN,
    SHAPE_MATRIX,
    SHAPE_ROWS,
    SHAPE_SCALAR,
    SHAPE_SERIES,
    TimeRange,
)

NOT_TIME_AWARE = ("This figure does not follow the date range, so it has no earlier "
                  "period to compare with.")
NO_EARLIER = "All time has no earlier period to compare with."
A_LIST = "A list has no figure to compare."


def mode_of(value: Optional[str]) -> str:
    return value if value in fiscal.COMPARE_MODES else fiscal.COMPARE_NONE


@dataclass
class Plan:
    """What a page's comparison computes: the earlier range, and the earlier
    period's whole range while the current period is not over."""

    mode: str
    earlier: Optional[TimeRange]
    full: Optional[TimeRange]
    current_span: Optional[fiscal.Span]
    earlier_span: Optional[fiscal.Span]
    reason: str = ""

    def label(self) -> str:
        if self.earlier_span is None:
            return ""
        return f"Compared with {self.earlier_span.label()}"


def _range_for(span: fiscal.Span, granularity: str) -> TimeRange:
    start = fiscal.day_start(span.start)
    end = fiscal.day_last_moment(span.end)
    key = f"cmp@{span.start.isoformat()}:{span.end.isoformat()}"
    return TimeRange(key, span.label(), start, end, granularity, cache_key=key)


def plan(tr: TimeRange, mode: str, now: Optional[datetime] = None) -> Plan:
    """The earlier span for a page's range. Only while the upgrade is on."""
    mode = mode_of(mode)
    if mode == fiscal.COMPARE_NONE or not tr.fiscal_month:
        return Plan(fiscal.COMPARE_NONE, None, None, None, None)
    if tr.start is None:
        return Plan(mode, None, None, None, None, NO_EARLIER)
    now = now or datetime.now(timezone.utc)
    end_day = fiscal.to_day(tr.end or now)
    # The range's own last day is "today" for a period not yet over, so the
    # earlier span matches the days the range was built on.
    today = end_day if tr.period is not None and tr.period.current else now.astimezone(timezone.utc).date()
    current = fiscal.Span(fiscal.to_day(tr.start), end_day + timedelta(days=1))
    if tr.period is not None:
        e = fiscal.earlier_for_period(tr.period, mode, today, tr.fiscal_month)
    else:
        e = fiscal.earlier_for_span(current, mode)
    if e is None:
        return Plan(fiscal.COMPARE_NONE, None, None, None, None)
    full = _range_for(e.full, tr.granularity) if e.partial else None
    return Plan(mode, _range_for(e.span, tr.granularity), full, current, e.span)


# --- the figure a panel shows, and its difference ------------------------------------

def total(payload: Optional[dict[str, Any]]) -> Optional[float]:
    """The one figure a result carries: a number's value, a trend's total
    (its last point for a running total), a breakdown's total. None for a
    list, an error or no data."""
    if not payload or payload.get("error"):
        return None
    data = payload.get("data") or {}
    shape = payload.get("shape")
    if shape == SHAPE_SCALAR:
        v = data.get("value")
        return float(v) if isinstance(v, (int, float)) else None
    if shape == SHAPE_SERIES:
        pts = data.get("points") or []
        if data.get("cumulative"):
            return float(pts[-1].get("value") or 0) if pts else 0.0
        return float(sum(p.get("value") or 0 for p in pts))
    if shape == SHAPE_BREAKDOWN:
        if data.get("funnel"):
            items = data.get("items") or []
            return float(items[-1].get("value") or 0) if items else None
        return float(sum(i.get("value") or 0 for i in data.get("items") or []))
    if shape == SHAPE_MATRIX:
        return float(sum(r.get("total") or sum(r.get("values") or []) for r in data.get("rows") or []))
    return None


def difference(now_v: Optional[float], then_v: Optional[float]) -> dict[str, Any]:
    """The difference and the percentage; no percentage from zero."""
    if now_v is None or then_v is None:
        return {"current": now_v, "earlier": then_v, "diff": None, "pct": None}
    diff = round(now_v - then_v, 2)
    pct = round(100.0 * diff / then_v, 1) if then_v else None
    return {"current": now_v, "earlier": then_v, "diff": diff, "pct": pct}


def _by_key(items: list[dict[str, Any]]) -> dict[str, Any]:
    return {str(i.get("id") or i.get("label")): i.get("value") for i in items}


def attach(panel: dict[str, Any], p: Plan, earlier: Optional[dict[str, Any]],
           full: Optional[dict[str, Any]], *, time_aware: bool) -> None:
    """Put the comparison on a panel's payload, or the reason it has none."""
    result = panel.get("result") or {}
    if not time_aware:
        panel["comparison"] = {"available": False, "reason": NOT_TIME_AWARE}
        return
    if p.reason:
        panel["comparison"] = {"available": False, "reason": p.reason}
        return
    if result.get("shape") == SHAPE_ROWS:
        panel["comparison"] = {"available": False, "reason": A_LIST}
        return
    if earlier is None or earlier.get("error") or result.get("error"):
        panel["comparison"] = {"available": False,
                               "reason": "The earlier period could not be computed just now."}
        return
    body: dict[str, Any] = {
        "available": True,
        "mode": p.mode,
        "modeLabel": fiscal.COMPARE_LABELS[p.mode],
        "label": p.label(),
        "currentSpan": p.current_span.label() if p.current_span else "",
        "earlierSpan": p.earlier_span.label() if p.earlier_span else "",
        "partial": full is not None,
        "summary": difference(total(result), total(earlier)),
        "fullTotal": total(full) if full is not None else None,
        "fullSpan": (f"{fiscal.fmt_day(fiscal.to_day(p.full.start))} to "
                     f"{fiscal.fmt_day(fiscal.to_day(p.full.end))}") if p.full is not None else "",
    }
    edata = earlier.get("data") or {}
    if result.get("shape") == SHAPE_SERIES:
        body["points"] = edata.get("points") or []
    if result.get("shape") == SHAPE_BREAKDOWN:
        body["items"] = _by_key(edata.get("items") or [])
    panel["comparison"] = body
