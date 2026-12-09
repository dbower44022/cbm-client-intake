"""Dashboard filters (prds/analytics-upgrade-plan.md, AU7)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from analytics import filters as flt
from analytics.builder import builder_spec
from analytics.registry import MetricContext, PageSpec, PanelSpec
from analytics.service import build_time_range, render_page
from analytics.store import MemoryAnalyticsStore
from core.config import get_settings
from tests.test_analytics_drill import _ADMIN, _VIEWER, _app, _clear  # noqa: F401
from tests.where_match import where_rows


class Fake:
    def __init__(self):
        self.calls = 0
        self.data = {
            "Account": [{"id": f"a{i}", "name": f"Co {i}", "industry": "Retail" if i % 2 else "Food"}
                        for i in range(1, 101)],
            "CEngagement": [{"id": f"e{i}", "name": f"E{i}", "clientOrganizationId": f"a{i}",
                             "mentorProfileId": "m1" if i <= 30 else "m2",
                             "engagementStatus": "Active", "createdAt": "2026-11-01 10:00:00"}
                            for i in range(1, 101)],
        }

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0,
                   order_by=None, order=None):
        self.calls += 1
        rows = where_rows(self.data.get(entity, []), where)
        return {"total": len(rows), "list": rows[offset:offset + max_size]}

    async def metadata(self, key):
        if key == "entityDefs.CEngagement.links":
            return {"clientOrganization": {"type": "belongsTo", "entity": "Account"},
                    "mentorProfile": {"type": "belongsTo", "entity": "CMentorProfile"}}
        if key.endswith(".links"):
            return {}
        if key == "entityDefs.Account.fields.industry":
            return {"type": "enum", "options": ["Food", "Retail"]}
        return None


INDUSTRY = flt.Filter("industry", "Industry", "Account", "industry", "enum")
MENTOR = flt.Filter("mentor", "Mentor", "CEngagement", "mentorProfile", "link")


@pytest.mark.asyncio
async def test_direct_and_one_link_reach_and_what_cannot_be_reached():
    fake = Fake()
    n = await flt.narrowing("CEngagement", [(MENTOR, "m1")], fake)
    assert n.clauses == [{"type": "equals", "attribute": "mentorProfileId", "value": "m1"}]
    n = await flt.narrowing("CEngagement", [(INDUSTRY, "Retail")], fake)
    assert n.applied == ["Industry"] and n.id_sets[0][0] == "clientOrganizationId"
    assert len(n.id_sets[0][1]) == 50            # a long list is applied while reading
    n = await flt.narrowing("CSession", [(INDUSTRY, "Retail")], fake)
    assert n.missed == ["Industry"] and not n.applied
    assert (await flt.narrowing(None, [(INDUSTRY, "Retail")], fake)).missed == ["Industry"]


@pytest.mark.asyncio
async def test_a_filtered_figure_counts_through_a_long_id_list():
    fake = Fake()
    spec = builder_spec({"key": "k", "name": "K", "entity": "CEngagement", "result_shape": "scalar",
                         "definition": {"filters": [], "aggregation": {"kind": "count"}}})
    ctx = MetricContext(settings=get_settings(), espo=fake, time_range=build_time_range("all"))
    out, nctx, n = await flt.narrow_spec(spec, ctx, [(INDUSTRY, "Retail"), (MENTOR, "m1")])
    assert out.cache_mode == "live"
    res = await out.compute(nctx)
    # Odd-numbered companies are Retail; engagements 1 to 30 are m1's: 15 of them.
    assert res.data["value"] == 15


@pytest.mark.asyncio
async def test_render_page_marks_reach_hides_the_baseline_and_never_caches():
    fake = Fake()
    row = {"key": "eng", "name": "Eng", "entity": "CEngagement", "result_shape": "scalar",
           "cache_mode": "cached", "definition": {"filters": [], "aggregation": {"kind": "count"}}}
    from analytics.registry import MetricSpec, scalar

    async def code(ctx):
        return scalar(7)

    specs = {"eng": builder_spec(row),
             "code": MetricSpec(key="code", name="Code", compute=code, shape="scalar", source="store")}
    page = PageSpec(key="p", title="P", panels=[PanelSpec("eng", "Eng", "eng", "stat"),
                                                PanelSpec("code", "Code", "code", "stat")])
    store = MemoryAnalyticsStore()
    tr = build_time_range("fq", fiscal_first_month=7)
    body = await render_page(page, user=_ADMIN, settings=get_settings(), espo=fake, store=store,
                             time_range=tr, metric_lookup=specs.get,
                             baselines={"eng": {"higher": True, "yearly": {2027: 5.0}, "quarterly": {}}},
                             active_filters=[(MENTOR, "m1")])
    p = {x["key"]: x for x in body["panels"]}
    assert p["eng"]["result"]["data"]["value"] == 30
    assert p["eng"]["filtered"] == {"applied": ["Mentor"], "missed": []}
    assert p["eng"]["baseline"]["hidden"]
    assert p["code"]["filtered"] == {"applied": [], "missed": ["Mentor"]}
    assert p["code"]["result"]["data"]["value"] == 7
    assert not store._rows                     # a filtered figure is never cached


def test_check_and_chosen():
    ok = flt.check([{"entity": "Account", "field": "industry", "kind": "enum", "label": "Industry",
                     "values": [{"value": "Retail"}], "default": "Retail"}], {"Account"})
    assert ok[0]["key"] == "industry" and ok[0]["values"] == [{"value": "Retail", "label": "Retail"}]
    for bad in ([{"entity": "Nope", "field": "x", "kind": "enum", "label": "X"}],
                [{"entity": "Account", "field": "x", "kind": "text", "label": "X"}],
                [{"entity": "Account", "field": "x", "kind": "enum", "label": ""}],
                [{"entity": "Account", "field": "x", "kind": "enum", "label": "X",
                  "values": [{"value": "a"}], "default": "b"}]):
        with pytest.raises(ValueError):
            flt.check(bad, {"Account"})
    fl = flt.parse(ok)
    assert flt.chosen(fl, {}, use_defaults=True) == {"industry": "Retail"}
    assert flt.chosen(fl, {"industry": ""}, use_defaults=True) == {}      # "All" chosen


def test_the_page_carries_its_filter_bar_and_the_address_narrows_it(monkeypatch):
    org = Fake()
    app = _app(monkeypatch, user=_ADMIN, org=org, viewer=org)
    store = app.state.analytics_store
    with TestClient(app) as c:
        r = c.post("/analytics/api/admin/pages", json={
            "title": "Filtered", "panels": [{"metric_key": "active_engagements", "title": "Active"}],
            "options": {"filters": [{"entity": "CEngagement", "field": "mentorProfile", "kind": "link",
                                     "label": "Mentor", "values": [{"value": "m1", "label": "Mo"},
                                                                   {"value": "m2", "label": "Max"}]}]}})
        assert r.status_code == 200, r.text
        body = c.get("/analytics/api/pages/filtered?f.mentor=m1").json()
        assert body["filters"][0]["value"] == "m1"
        assert body["panels"][0]["result"]["data"]["value"] == 30
        body = c.get("/analytics/api/pages/filtered?f.mentor=zz").json()     # not offered
        assert body["filters"][0]["value"] == "" and body["panels"][0]["result"]["data"]["value"] == 100
        bad = c.post("/analytics/api/admin/pages", json={
            "title": "Bad", "panels": [{"metric_key": "active_engagements"}],
            "options": {"filters": [{"entity": "CEngagement", "field": "x", "kind": "text", "label": "X"}]}})
        assert bad.status_code == 422
