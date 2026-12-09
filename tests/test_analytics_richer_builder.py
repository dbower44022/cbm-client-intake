"""The richer builder (prds/analytics-upgrade-plan.md, AU8)."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from analytics import crm, fiscal
from analytics import filters as flt
from analytics.builder import builder_spec, execute
from analytics.registry import MetricContext
from analytics.service import build_time_range, render_page
from analytics.registry import PageSpec, PanelSpec
from core.config import get_settings
from tests.test_analytics_drill import _ADMIN, _app, _clear  # noqa: F401
from tests.where_match import where_rows

NOW = datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc)


class Fake:
    def __init__(self):
        self.data = {"CEngagement": [
            {"id": "e1", "engagementStatus": "Active", "industry": "Food", "createdAt": "2026-10-02 09:00:00", "mentorProfileId": "m1"},
            {"id": "e2", "engagementStatus": "Active", "industry": "Retail", "createdAt": "2026-10-09 09:00:00", "mentorProfileId": "m1"},
            {"id": "e3", "engagementStatus": "Closed", "industry": "Retail", "createdAt": "2026-11-20 09:00:00", "mentorProfileId": "m2"},
            {"id": "e4", "engagementStatus": "Active", "industry": None, "createdAt": "2026-12-01 09:00:00", "mentorProfileId": "m2"},
        ]}

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0, order_by=None, order=None):
        rows = where_rows(self.data.get(entity, []), where)
        return {"total": len(rows), "list": rows[offset:offset + max_size]}

    async def metadata(self, key):
        return None


def _row(key, agg, filters=None, time_field=None):
    return {"key": key, "name": key.title(), "entity": "CEngagement", "result_shape": "scalar",
            "cache_mode": "live", "definition": {"filters": filters or [], "aggregation": agg,
                                                 "time_field": time_field}}


def _ctx(tr=None, lookup=None, filters=None):
    return MetricContext(settings=get_settings(), espo=Fake(),
                         time_range=tr or build_time_range("all"), lookup=lookup, filters=filters or [])


@pytest.mark.asyncio
async def test_group_by_two_fields_is_a_matrix():
    res = await execute(_row("m", {"kind": "group_by", "field": "engagementStatus", "field2": "industry"}), _ctx())
    assert res.shape == "matrix"
    assert res.data["columns"] == ["Retail", "(none)", "Food"]
    assert res.data["rows"][0] == {"label": "Active", "values": [1, 1, 1], "total": 3}


@pytest.mark.asyncio
async def test_intervals_and_running_totals():
    tr = build_time_range("fq", now=NOW, fiscal_first_month=7)       # Q2 FY2027: Oct 1 to Dec 8
    week = await execute(_row("w", {"kind": "bucket", "interval": "week"}, time_field="createdAt"), _ctx(tr))
    assert week.data["points"][0]["label"] == "Week of Sep 28, 2026"
    assert sum(p["value"] for p in week.data["points"]) == 4
    q = await execute(_row("q", {"kind": "bucket", "interval": "quarter"}, time_field="createdAt"), _ctx(tr))
    assert [p["label"] for p in q.data["points"]] == ["Q2 FY2027"]
    run = await execute(_row("r", {"kind": "bucket", "interval": "month", "cumulative": True},
                             time_field="createdAt"), _ctx(tr))
    assert [p["value"] for p in run.data["points"]] == [2, 3, 4] and run.data["cumulative"]
    auto = await execute(_row("a", {"kind": "bucket", "interval": "auto"}, time_field="createdAt"), _ctx(tr))
    assert auto.data["interval"] == tr.granularity
    fy = fiscal.buckets(datetime(2025, 8, 1).date(), datetime(2026, 12, 8).date(), "fiscal_year", 7)
    assert [fiscal.bucket_label(s.start, "fiscal_year", 7) for s in fy] == ["FY2026", "FY2027"]


@pytest.mark.asyncio
async def test_a_ratio_and_a_zero_denominator():
    specs = {
        "active": builder_spec(_row("active", {"kind": "count"}, [{"type": "equals", "attribute": "engagementStatus", "value": "Active"}])),
        "all": builder_spec(_row("all", {"kind": "count"})),
        "none": builder_spec(_row("none", {"kind": "count"}, [{"type": "equals", "attribute": "engagementStatus", "value": "Nope"}])),
    }
    pct = await execute(_row("share", {"kind": "ratio", "numerator": "active", "denominator": "all", "as": "percent"}),
                        _ctx(lookup=specs.get))
    assert pct.data["value"] == 75.0 and pct.data["format"] == "percent"
    num = await execute(_row("per", {"kind": "ratio", "numerator": "all", "denominator": "active", "as": "number"}),
                        _ctx(lookup=specs.get))
    assert num.data["value"] == 1.33
    zero = await execute(_row("z", {"kind": "ratio", "numerator": "all", "denominator": "none"}), _ctx(lookup=specs.get))
    assert zero.data["value"] is None and zero.error is None


@pytest.mark.asyncio
async def test_a_funnel_and_a_filter_narrowing_each_part():
    specs = {
        "all": builder_spec(_row("all", {"kind": "count"})),
        "active": builder_spec(_row("active", {"kind": "count"}, [{"type": "equals", "attribute": "engagementStatus", "value": "Active"}])),
    }
    f = await execute(_row("f", {"kind": "funnel", "steps": ["all", "active"]}), _ctx(lookup=specs.get))
    assert [(i["value"], i["conversion"]) for i in f.data["items"]] == [(4, None), (3, 75.0)]
    mentor = flt.Filter("mentor", "Mentor", "CEngagement", "mentorProfile", "link")
    narrowed = await execute(_row("f", {"kind": "funnel", "steps": ["all", "active"]}),
                             _ctx(lookup=specs.get, filters=[(mentor, "m2")]))
    assert [i["value"] for i in narrowed.data["items"]] == [2, 1]


def test_saving_needs_the_upgrade_and_checks_the_parts(monkeypatch):
    with TestClient(_app(monkeypatch, user=_ADMIN, upgrade=False, org=Fake(), viewer=Fake())) as c:
        r = c.post("/analytics/api/admin/metrics", json={"name": "R", "entity": "",
                   "definition": {"aggregation": {"kind": "ratio", "numerator": "a", "denominator": "b"}}})
        assert r.status_code == 422
        r = c.post("/analytics/api/admin/metrics", json={"name": "T", "entity": "CEngagement",
                   "definition": {"aggregation": {"kind": "bucket", "interval": "week"}}})
        assert r.status_code == 422
    with TestClient(_app(monkeypatch, user=_ADMIN, org=Fake(), viewer=Fake())) as c:
        r = c.post("/analytics/api/admin/metrics", json={"name": "R", "entity": "",
                   "definition": {"aggregation": {"kind": "ratio", "numerator": "active_engagements",
                                                  "denominator": "nope"}}})
        assert r.status_code == 422 and "nope" in r.text
        r = c.post("/analytics/api/admin/metrics", json={"name": "Engaged share", "entity": "",
                   "definition": {"aggregation": {"kind": "ratio", "numerator": "active_engagements",
                                                  "denominator": "active_mentors", "as": "number"}}})
        assert r.status_code == 200, r.text
        m = r.json()["metric"]
        assert m["entity"] == "CEngagement" and m["result_shape"] == "scalar" and m["time_aware"] is False
        r = c.post("/analytics/api/admin/metrics", json={"name": "Nested", "entity": "",
                   "definition": {"aggregation": {"kind": "funnel", "steps": ["engaged_share", "active_mentors"]}}})
        assert r.status_code == 422 and "itself a ratio" in r.text
        r = c.post("/analytics/api/admin/metrics/share", json={"name": "Active share", "entity": "CEngagement",
                   "part_filters": [{"type": "equals", "attribute": "engagementStatus", "value": "Active"}]})
        assert r.status_code == 200, r.text
        assert [p["key"] for p in r.json()["parts"]] == ["active_share_all_records", "active_share_the_share"]
        assert r.json()["metric"]["definition"]["aggregation"]["as"] == "percent"


@pytest.mark.asyncio
async def test_a_ratio_on_a_page_shows_dash_for_zero_and_compares():
    specs = {
        "all": builder_spec(dict(_row("all", {"kind": "bucket"}, time_field="createdAt"), time_aware=True)),
        "act": builder_spec(dict(_row("act", {"kind": "bucket"}, [{"type": "equals", "attribute": "engagementStatus",
                                                                    "value": "Active"}], "createdAt"), time_aware=True)),
    }
    specs["r"] = builder_spec(dict(_row("r", {"kind": "ratio", "numerator": "act", "denominator": "all",
                                              "as": "percent"}), time_aware=True))
    page = PageSpec(key="p", title="P", panels=[PanelSpec("r", "Share", "r", "stat")])
    tr = build_time_range("fq", now=NOW, fiscal_first_month=7)
    body = await render_page(page, user=_ADMIN, settings=get_settings(), espo=Fake(), store=None,
                             time_range=tr, metric_lookup=specs.get, compare_mode="year")
    p = body["panels"][0]
    assert p["result"]["data"]["value"] == 75.0
    assert p["comparison"]["available"] and p["comparison"]["summary"]["earlier"] is None
