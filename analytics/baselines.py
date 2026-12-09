"""Baselines (prds/analytics-upgrade-plan.md, AU4).

An Analytics Admin Team member gives a metric one figure per fiscal year and,
for a seasonal metric, optional quarter figures, and ticks whether higher or
lower is better. A figure then shows its baseline beside it: "60 · baseline 57
· 5% above", green on the good side, red on the other.

**Which baseline.** A metric that follows the date range builds up over time,
so its baseline is spread by days (:func:`analytics.fiscal.spread`): 300 a
year gives about 57 for October 1 to December 8. A current-state metric (one
that does not follow the date range) and a percentage take the figure as
written for the quarter or fiscal year the range ends in. A trend draws the
baseline as a dashed line, each point spread over its own days.

**When it is hidden.** While a dashboard filter is set (AU7): the figure is
then a slice, and the baseline was set for the whole. A list has no figure.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from . import compare, fiscal
from .registry import SHAPE_ROWS, SHAPE_SERIES, TimeRange

HIDDEN_FILTERED = "The baseline is hidden while a filter is set: it was set for the whole."
HIDDEN_UNBOUNDED = "A baseline needs a date range with a start; All time has none."


def is_percentage(result: dict[str, Any]) -> bool:
    return ((result or {}).get("data") or {}).get("format") == "percent"


def point_span(point: dict[str, Any], tr: TimeRange) -> Optional[fiscal.Span]:
    """The days one trend point covers, clipped to the range: its own
    ``start``/``end`` when it carries them, else its ``YYYY-MM`` month."""
    try:
        if point.get("start"):
            start = date.fromisoformat(str(point["start"])[:10])
            end = date.fromisoformat(str(point["end"])[:10])
        else:
            b = str(point.get("bucket") or "")
            start = date(int(b[:4]), int(b[5:7]), 1)
            end = date(start.year + (start.month == 12), start.month % 12 + 1, 1)
    except (ValueError, TypeError, KeyError):
        return None
    lo = fiscal.to_day(tr.start) if tr.start else start
    hi = (fiscal.to_day(tr.end) + timedelta(days=1)) if tr.end else end
    start, end = max(start, lo), min(end, hi)
    return fiscal.Span(start, end) if end > start else None


def _side(figure: float, base: float, higher: bool) -> str:
    if figure == base:
        return "even"
    return "good" if (figure > base) == higher else "bad"


def compute(result: dict[str, Any], bset: dict[str, Any], tr: TimeRange, *,
            time_aware: bool) -> Optional[dict[str, Any]]:
    """The baseline payload for one panel's result, or None when there is
    nothing to show."""
    if not bset or (not bset.get("yearly") and not bset.get("quarterly")):
        return None
    if not result or result.get("error") or result.get("shape") == SHAPE_ROWS:
        return None
    figure = compare.total(result)
    if figure is None:
        return None
    fm = tr.fiscal_month or 1
    yearly, quarterly = bset.get("yearly") or {}, bset.get("quarterly") or {}
    written = (not time_aware) or is_percentage(result)
    if written:
        day = fiscal.to_day(tr.end) if (time_aware and tr.end) else datetime.now(timezone.utc).date()
        base = fiscal.as_written(yearly, quarterly, day, fm)
        points = None
    else:
        if tr.start is None:
            return {"hidden": True, "reason": HIDDEN_UNBOUNDED}
        span = fiscal.Span(fiscal.to_day(tr.start), fiscal.to_day(tr.end) + timedelta(days=1))
        base = fiscal.spread(yearly, quarterly, span, fm)
        points = None
        if result.get("shape") == SHAPE_SERIES:
            pts = (result.get("data") or {}).get("points") or []
            each = []
            for p in pts:
                s = point_span(p, tr)
                each.append(fiscal.spread(yearly, quarterly, s, fm) if s else None)
            if (result.get("data") or {}).get("cumulative"):
                run, acc = 0.0, []
                for v in each:
                    run += v or 0
                    acc.append(round(run, 2))
                each = acc
            points = each
    if base is None:
        return None
    diff = round(figure - base, 2)
    pct = round(100.0 * diff / base, 1) if base else None
    higher = bool(bset.get("higher", True))
    return {"value": base, "figure": figure, "diff": diff, "pct": pct,
            "higherIsBetter": higher, "side": _side(figure, base, higher),
            "asWritten": written, "points": points}


def attach(panel: dict[str, Any], bset: Optional[dict[str, Any]], tr: TimeRange, *,
           time_aware: bool, filtered: bool) -> None:
    """Put the baseline on a panel's payload, when the metric has one."""
    if not bset:
        return
    if filtered:
        panel["baseline"] = {"hidden": True, "reason": HIDDEN_FILTERED}
        return
    body = compute(panel.get("result") or {}, bset, tr, time_aware=time_aware)
    if body is not None:
        panel["baseline"] = body


def check_figures(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The Manage view's rows, checked: a fiscal year, a quarter 0 (the year)
    to 4, a number; one figure per year and quarter. Raises ValueError in
    words."""
    out: dict[tuple[int, int], float] = {}
    for f in raw or []:
        try:
            fy = int(f.get("fiscal_year"))
            q = int(f.get("quarter") or 0)
            v = float(f.get("value"))
        except (TypeError, ValueError):
            raise ValueError("Each baseline needs a fiscal year and a number.")
        if not 1990 <= fy <= 2200:
            raise ValueError(f"{fy} is not a fiscal year this page can take.")
        if q not in (0, 1, 2, 3, 4):
            raise ValueError("A quarter is 1 to 4.")
        if (fy, q) in out:
            raise ValueError(f"FY{fy} has two figures for the same {'year' if q == 0 else f'Q{q}'}.")
        out[(fy, q)] = v
    return [{"fiscal_year": fy, "quarter": q, "value": v} for (fy, q), v in sorted(out.items())]
