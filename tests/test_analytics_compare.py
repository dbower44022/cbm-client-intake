"""Comparison with an earlier period (prds/analytics-upgrade-plan.md, AU3)."""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from analytics import compare, fiscal
from analytics.registry import (MetricSpec, PageSpec, PanelSpec, breakdown, scalar,
                                series)
from analytics.service import build_time_range, render_page
from analytics.store import MemoryAnalyticsStore
from core.config import get_settings

NOW = datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc)
TODAY = NOW.date()


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_the_plans_example_same_period_last_year():
    # AU3: on December 8, Q2 FY2027 so far is compared with October 1 to
    # December 8, 2025, never with the whole of Q2 FY2026.
    p = fiscal.resolve("fq", TODAY, 7)
    e = fiscal.earlier_for_period(p, fiscal.COMPARE_YEAR, TODAY, 7)
    assert e.span == fiscal.Span(date(2025, 10, 1), date(2025, 12, 9))
    assert e.full == fiscal.Span(date(2025, 10, 1), date(2026, 1, 1))
    assert e.partial


def test_previous_period_is_the_same_day_of_the_previous_quarter():
    p = fiscal.resolve("fq", TODAY, 7)
    e = fiscal.earlier_for_period(p, fiscal.COMPARE_PREVIOUS, TODAY, 7)
    # December 8 is day 69 of Q2; day 69 of Q1 is September 7.
    assert fiscal.days_run(p.full.start, TODAY) == 69
    assert e.span == fiscal.Span(date(2026, 7, 1), date(2026, 9, 8))
    assert e.full == fiscal.Span(date(2026, 7, 1), date(2026, 10, 1))


def test_a_completed_period_compares_whole_to_whole():
    p = fiscal.resolve("fq-1", TODAY, 7)
    e = fiscal.earlier_for_period(p, fiscal.COMPARE_YEAR, TODAY, 7)
    assert e.span == e.full == fiscal.Span(date(2025, 7, 1), date(2025, 10, 1))
    assert not e.partial
    y = fiscal.resolve("fytd", TODAY, 7)
    e = fiscal.earlier_for_period(y, fiscal.COMPARE_PREVIOUS, TODAY, 7)
    assert e.span == fiscal.Span(date(2025, 7, 1), date(2025, 12, 9))


def test_a_custom_or_rolling_range_compares_with_the_span_before_or_a_year_back():
    cur = fiscal.Span(date(2026, 3, 1), date(2026, 4, 1))
    assert fiscal.earlier_for_span(cur, fiscal.COMPARE_PREVIOUS).span == fiscal.Span(
        date(2026, 1, 29), date(2026, 3, 1))
    assert fiscal.earlier_for_span(cur, fiscal.COMPARE_YEAR).span == fiscal.Span(
        date(2025, 3, 1), date(2025, 4, 1))


def test_no_plan_while_the_upgrade_is_off_or_for_all_time():
    off = build_time_range("quarter", now=NOW)
    assert compare.plan(off, "year", NOW).mode == "none"
    allt = build_time_range("all", now=NOW, fiscal_first_month=7)
    assert compare.plan(allt, "year", NOW).reason == compare.NO_EARLIER


def test_difference():
    assert compare.difference(60, 50) == {"current": 60, "earlier": 50, "diff": 10, "pct": 20.0}
    assert compare.difference(5, 0)["pct"] is None


def _spec(key, fn, shape, time_aware=True):
    return MetricSpec(key=key, name=key, compute=fn, shape=shape, time_aware=time_aware,
                      cache_mode="cached", source="store")


@pytest.mark.asyncio
async def test_render_page_computes_the_earlier_span_and_caches_it_under_its_own_key():
    seen = []

    async def count(ctx):
        seen.append((ctx.time_range.start.date(), ctx.time_range.end.date()))
        return scalar(10 if ctx.time_range.start.year == 2026 else 8)

    async def trend(ctx):
        return series([{"bucket": "a", "label": "Oct", "value": 2}, {"bucket": "b", "label": "Nov", "value": 3}])

    async def flat(ctx):
        return breakdown([{"label": "x", "value": 1}])

    specs = {"c": _spec("c", count, "scalar"), "t": _spec("t", trend, "series"),
             "f": _spec("f", flat, "breakdown", time_aware=False)}
    page = PageSpec(key="p", title="P", panels=[PanelSpec("c", "C", "c", "stat"),
                                                PanelSpec("t", "T", "t", "line"),
                                                PanelSpec("f", "F", "f", "bar")])
    store = MemoryAnalyticsStore()
    tr = build_time_range("fq", now=NOW, fiscal_first_month=7)
    body = await render_page(page, user={"isAdmin": True, "teams": []}, settings=get_settings(),
                             espo=None, store=store, time_range=tr, metric_lookup=specs.get,
                             compare_mode="year")
    panels = {p["key"]: p for p in body["panels"]}
    c = panels["c"]["comparison"]
    assert c["available"] and c["summary"] == {"current": 10.0, "earlier": 8.0, "diff": 2.0, "pct": 25.0}
    assert c["partial"] and c["fullTotal"] == 8.0
    assert c["earlierSpan"] == "Oct 1, 2025 to Dec 8, 2025"
    assert (date(2025, 10, 1), date(2025, 12, 8)) in seen      # the same days
    assert (date(2025, 10, 1), date(2025, 12, 31)) in seen     # the whole, for the hover
    assert panels["t"]["comparison"]["points"][1]["value"] == 3
    assert panels["f"]["comparison"] == {"available": False, "reason": compare.NOT_TIME_AWARE}
    assert body["compare"]["mode"] == "year"
    keys = {k[2] for k in store._rows}
    assert "cmp@2025-10-01:2025-12-09" in keys and "fq@2026-10-01:2026-12-08" in keys


@pytest.mark.asyncio
async def test_no_comparison_computes_each_panel_once_as_before():
    calls = []

    async def count(ctx):
        calls.append(1)
        return scalar(1)

    page = PageSpec(key="p", title="P", panels=[PanelSpec("c", "C", "c", "stat")])
    tr = build_time_range("fq", now=NOW, fiscal_first_month=7)
    body = await render_page(page, user={"isAdmin": True, "teams": []}, settings=get_settings(),
                             espo=None, store=None, time_range=tr,
                             metric_lookup={"c": _spec("c", count, "scalar")}.get)
    assert len(calls) == 1 and "comparison" not in body["panels"][0]
