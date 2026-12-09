"""Drill-down (prds/analytics-upgrade-plan.md, AU5)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from analytics import drill
from analytics.builder import builder_spec
from analytics.registry import MetricContext, get_metric
from analytics.service import build_time_range
from analytics.store import MemoryAnalyticsStore
from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from forms import info_request
from tests.where_match import where_rows

_ADMIN = {"userName": "an", "name": "Ana", "isAdmin": True, "userId": "u", "token": "t",
          "teams": [], "roles": []}
_VIEWER = {"userName": "vi", "name": "Vic", "isAdmin": False, "userId": "v", "token": "tv",
           "teams": ["Analytics Admin Team"], "roles": []}


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class Fake:
    """A CRM over in-memory rows; ``visible`` limits what this client reads."""

    def __init__(self, visible=None):
        self.visible = visible
        self.data = {
            "CEngagement": [
                {"id": "e1", "name": "Alpha", "engagementStatus": "Active", "mentorProfileId": "m1",
                 "mentorProfileName": "Mo", "createdAt": "2026-10-05 10:00:00"},
                {"id": "e2", "name": "Bravo", "engagementStatus": "Submitted", "mentorProfileId": "m2",
                 "mentorProfileName": "Max", "createdAt": "2026-11-11 10:00:00"},
                {"id": "e3", "name": "Charlie", "engagementStatus": "Submitted", "mentorProfileId": "m1",
                 "mentorProfileName": "Mo", "createdAt": "2026-11-20 10:00:00"},
                {"id": "e4", "name": "Delta", "engagementStatus": None, "createdAt": "2026-12-01 10:00:00"},
            ],
            "CSession": [
                {"id": "s1", "name": "S1", "engagementId": "e1", "createdAt": "2026-11-01 10:00:00"},
                {"id": "s2", "name": "S2", "engagementId": "e3", "createdAt": "2026-11-02 10:00:00"},
                {"id": "s3", "name": "S3", "engagementId": "e2", "createdAt": "2026-11-03 10:00:00"},
            ],
            "CMentorProfile": [],
        }

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0,
                   order_by=None, order=None):
        rows = where_rows(self.data.get(entity, []), where)
        if self.visible is not None:
            rows = [r for r in rows if r["id"] in self.visible]
        if order_by:
            rows.sort(key=lambda r: r.get(order_by) or "", reverse=(order == "desc"))
        return {"total": len(rows), "list": rows[offset:offset + max_size]}

    async def metadata(self, key):
        if key.endswith(".fields.createdAt"):
            return {"type": "datetime"}
        if key.endswith(".fields"):
            return {"name": {"type": "varchar"}, "engagementStatus": {"type": "enum"},
                    "createdAt": {"type": "datetime"}}
        return None

    async def layout(self, entity, name="list"):
        return [{"name": "name"}, {"name": "engagementStatus"}]

    async def i18n(self, scope):
        return {scope: {"fields": {"engagementStatus": "Status"}}}

    async def get(self, entity, rid, select=None):
        return {"id": rid}


def _row(agg, entity="CEngagement", filters=None, time_field=None):
    return {"key": "k", "name": "K", "entity": entity, "result_shape": "scalar",
            "definition": {"filters": filters or [], "aggregation": agg, "time_field": time_field}}


def _ctx(fake, tr=None):
    return MetricContext(settings=get_settings(), espo=fake, time_range=tr or build_time_range("all"))


async def _ids(spec, item, fake, tr=None):
    q = await drill.query_for(spec, item, _ctx(fake, tr))
    listing = await drill.read(q, reader=fake, org_espo=fake, full=True)
    return [r["recordId"] for r in listing.rows], listing


@pytest.mark.asyncio
async def test_a_bar_opens_its_value_none_and_other():
    fake = Fake()
    spec = builder_spec(_row({"kind": "group_by", "field": "engagementStatus"}))
    assert sorted((await _ids(spec, {"label": "Submitted"}, fake))[0]) == ["e2", "e3"]
    assert (await _ids(spec, {"label": "(none)"}, fake))[0] == ["e4"]
    got = (await _ids(spec, {"label": "Other", "shown": ["Submitted", "Other"]}, fake))[0]
    assert got == ["e1"]


@pytest.mark.asyncio
async def test_a_trend_point_opens_its_days():
    fake = Fake()
    tr = build_time_range("last12mo")
    spec = builder_spec(_row({"kind": "bucket"}, time_field="createdAt"))
    ids, _ = await _ids(spec, {"bucket": "2026-11", "label": "Nov 2026"}, fake, tr)
    assert sorted(ids) == ["e2", "e3"]


@pytest.mark.asyncio
async def test_a_ranked_person_opens_their_records_one_link_or_two():
    fake = Fake()
    one = builder_spec(_row({"kind": "rank", "by": ["mentorProfile"]}))
    assert sorted((await _ids(one, {"id": "m1", "label": "Mo"}, fake))[0]) == ["e1", "e3"]
    two = builder_spec(_row({"kind": "rank", "by": ["engagement", "mentorProfile"],
                             "via_entity": "CEngagement"}, entity="CSession"))
    assert sorted((await _ids(two, {"id": "m1"}, fake))[0]) == ["s1", "s2"]


@pytest.mark.asyncio
async def test_a_built_in_reads_through_its_definition_and_code_says_why():
    fake = Fake()
    ids, listing = await _ids(get_metric("engagements_by_status"), {"label": "Active"}, fake)
    assert ids == ["e1"]
    assert [c["key"] for c in listing.columns] == ["name", "engagementStatus"]
    assert listing.columns[1]["label"] == "Status"
    assert listing.rows[0]["href"] == "/assignments/?engagement=e1"
    with pytest.raises(drill.CannotDrill):
        await drill.query_for(get_metric("attention_queue"), {}, _ctx(fake))


@pytest.mark.asyncio
async def test_read_as_the_viewer_counts_what_lies_outside():
    org, viewer = Fake(), Fake(visible={"e2"})
    spec = builder_spec(_row({"kind": "count"}, filters=[
        {"type": "equals", "attribute": "engagementStatus", "value": "Submitted"}]))
    q = await drill.query_for(spec, {}, _ctx(org))
    got = await drill.read(q, reader=viewer, org_espo=org, full=False)
    assert got.total == 1 and got.outside == 1
    assert got.heading() == "2 records; 1 within your access"
    nobody = await drill.read(q, reader=Fake(visible=set()), org_espo=org, full=False)
    assert nobody.heading() == "2 records; none are within your access"


@pytest.mark.asyncio
async def test_a_refused_read_is_an_empty_list_not_an_error():
    org = Fake()

    class Refuses(Fake):
        async def list(self, *a, **k):
            raise EspoError("list CEngagement failed: HTTP 403 Forbidden")

    spec = builder_spec(_row({"kind": "count"}))
    q = await drill.query_for(spec, {}, _ctx(org))
    got = await drill.read(q, reader=Refuses(), org_espo=org, full=False)
    assert got.total == 0 and got.outside == 4


def _app(monkeypatch, *, user, upgrade=True, org=None, viewer=None):
    monkeypatch.setenv("SESSION_SECRET", "s")
    monkeypatch.setenv("ANALYTICS_ENABLED", "true")
    monkeypatch.setenv("ESPO_DRY_RUN", "false")
    monkeypatch.setenv("ESPO_API_KEY", "k")
    monkeypatch.setenv("ANALYTICS_UPGRADE", "true" if upgrade else "false")
    get_settings.cache_clear()
    app = create_app([info_request.SPEC])
    app.state.analytics_store = MemoryAnalyticsStore()
    monkeypatch.setattr("analytics.router.current_user", lambda r: user)
    monkeypatch.setattr("analytics.router._system_client", lambda s: org)
    monkeypatch.setattr("analytics.router.client_for", lambda s, u: viewer)
    return app


def test_the_endpoint_reads_as_the_viewer_and_admins_get_full_lists(monkeypatch):
    org, viewer = Fake(), Fake(visible={"e1"})
    body = {"page": "system-overview", "panel": "engagements_by_status", "item": {"label": "Submitted"}}
    with TestClient(_app(monkeypatch, user=_VIEWER, org=org, viewer=viewer)) as c:
        r = c.post("/analytics/api/drill", json=body)
        assert r.status_code == 200, r.text
        out = r.json()
        assert out["readAs"] == "viewer" and out["total"] == 0 and out["outside"] == 2
        assert out["heading"] == "2 records; none are within your access"
        cannot = c.post("/analytics/api/drill", json=dict(body, panel="attention_queue")).json()
        assert cannot["available"] is False and "cannot" in cannot["reason"]
        assert c.post("/analytics/api/drill", json=dict(body, panel="nope")).status_code == 404
    with TestClient(_app(monkeypatch, user=_ADMIN, org=org, viewer=viewer)) as c:
        out = c.post("/analytics/api/drill", json=body).json()
        assert out["readAs"] == "full" and out["total"] == 2 and out["outside"] is None


def test_the_endpoint_is_off_with_the_switch(monkeypatch):
    with TestClient(_app(monkeypatch, user=_ADMIN, upgrade=False, org=Fake(), viewer=Fake())) as c:
        r = c.post("/analytics/api/drill", json={"page": "system-overview", "panel": "engagements_by_status"})
        assert r.status_code == 404
