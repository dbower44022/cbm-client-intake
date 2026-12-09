"""Ratios and funnels: metrics built from saved metrics
(prds/analytics-upgrade-plan.md, AU8).

A **ratio** is one metric divided by another, shown as a number or a
percentage ("sessions per active client" works across record types). A zero
denominator shows "—". A **funnel** is an ordered list of metrics drawn as
narrowing bars with the conversion between steps.

Each part is a saved metric, resolved through the library
(``MetricContext.lookup``) and computed over the same range; a dashboard
filter narrows each part on its own, and a part it cannot reach is named.
A part is never itself a ratio or a funnel (checked when saving), so a
computation never loops.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Optional

from .registry import SHAPE_BREAKDOWN, SHAPE_SCALAR, MetricContext, MetricResult, get_metric, unavailable


async def _part(key: str, ctx: MetricContext) -> tuple[Optional[dict[str, Any]], str, list[str]]:
    """One part's payload, its name, and the filters that could not reach it."""
    from .service import resolve_metric

    spec = ctx.lookup(key) if ctx.lookup else get_metric(key)
    if spec is None:
        return None, key, []
    missed: list[str] = []
    c = replace(ctx, filters=[])
    if ctx.filters:
        from .filters import narrow_spec

        s2, c2, n = await narrow_spec(spec, c, ctx.filters, ctx.lookup)
        missed = n.missed
        if s2 is not None:
            spec, c = s2, replace(c2, filters=[])
    return await resolve_metric(spec, c), spec.name, missed


def _figure(payload: Optional[dict[str, Any]]) -> Optional[float]:
    from .compare import total

    return total(payload)


async def execute(row: dict[str, Any], ctx: MetricContext) -> MetricResult:
    agg = ((row.get("definition") or {}).get("aggregation") or {})
    kind = agg.get("kind")
    if kind == "ratio":
        return await _ratio(agg, ctx)
    if kind == "funnel":
        return await _funnel(agg, ctx)
    return unavailable(SHAPE_SCALAR, f"Unknown aggregation {kind!r}.")


async def _ratio(agg: dict[str, Any], ctx: MetricContext) -> MetricResult:
    num_k, den_k = agg.get("numerator"), agg.get("denominator")
    if not num_k or not den_k:
        return unavailable(SHAPE_SCALAR, "This ratio needs two metrics.")
    num, num_name, m1 = await _part(num_k, ctx)
    den, den_name, m2 = await _part(den_k, ctx)
    for p, name in ((num, num_name), (den, den_name)):
        if p is None:
            return unavailable(SHAPE_SCALAR, f"The metric “{name}” this ratio divides no longer exists.")
        if p.get("error"):
            return unavailable(SHAPE_SCALAR, f"“{name}” couldn't be computed: {p['error']}")
    a, b = _figure(num), _figure(den)
    percent = agg.get("as") == "percent"
    if a is None or b is None or b == 0:
        value = None            # a zero denominator shows "—" (AU8)
    else:
        value = round(100.0 * a / b, 1) if percent else round(a / b, 2)
    data = {"value": value, "prior": None, "unit": agg.get("unit"),
            "format": "percent" if percent else "number",
            "numerator": a, "denominator": b, "parts": [num_name, den_name]}
    missed = sorted(set(m1) | set(m2))
    if missed:
        data["missedFilters"] = missed
    return MetricResult(SHAPE_SCALAR, data)


async def _funnel(agg: dict[str, Any], ctx: MetricContext) -> MetricResult:
    steps = [s for s in agg.get("steps") or [] if s]
    if len(steps) < 2:
        return unavailable(SHAPE_BREAKDOWN, "A funnel needs at least two steps.")
    items: list[dict[str, Any]] = []
    missed: set[str] = set()
    prev: Optional[float] = None
    for key in steps:
        p, name, m = await _part(key, ctx)
        missed |= set(m)
        if p is None:
            return unavailable(SHAPE_BREAKDOWN, f"The funnel step “{name}” no longer exists.")
        if p.get("error"):
            return unavailable(SHAPE_BREAKDOWN, f"“{name}” couldn't be computed: {p['error']}")
        v = _figure(p) or 0
        conv = round(100.0 * v / prev, 1) if prev else None
        items.append({"label": name, "value": int(v) if float(v).is_integer() else round(v, 2),
                      "key": key, "conversion": conv})
        prev = v
    data = {"items": items, "format": "number", "funnel": True}
    if missed:
        data["missedFilters"] = sorted(missed)
    return MetricResult(SHAPE_BREAKDOWN, data)
