"""Ranking metrics — a builder ranking by a direct link (stop 1) and one
step further (stop 2) (prds/ranking-metrics-plan.md, rulings RK1 to RK4)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from analytics.builder import execute, is_time_aware, rank_items
from analytics.registry import COMPATIBLE_VIZ, SHAPE_BREAKDOWN, MetricContext, TimeRange
from analytics.store import MemoryAnalyticsStore
from core.config import get_settings
from tests.test_analytics_authoring import _app, _authed


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class RankEspo:
    """Sessions credited to the person who entered them; records every
    query so a test can read the filters a ranking sent."""

    def __init__(self):
        self.calls = []
        self.data = {
            "CEngagement": [
                {"id": "e1", "mentorProfileId": "m1", "mentorProfileName": "Mia"},
                {"id": "e2", "mentorProfileId": "m2", "mentorProfileName": "Noor"},
                {"id": "e3", "mentorProfileId": None},
            ],
            "CSession": [
                {"id": "s1", "engagementId": "e1", "createdById": "u1", "createdByName": "Ana", "hours": 2, "dateStart": "2026-03-01 10:00:00"},
                {"id": "s2", "engagementId": "e2", "createdById": "u1", "createdByName": "Ana", "hours": 1, "dateStart": "2026-03-02 10:00:00"},
                {"id": "s3", "engagementId": "e2", "createdById": "u2", "createdByName": "Ben", "hours": 5, "dateStart": "2026-03-03 10:00:00"},
                {"id": "s4", "createdById": "u3", "createdByName": "Cy", "hours": 1, "dateStart": "2025-01-01 10:00:00"},
                {"id": "s5", "engagementId": "e3", "createdById": None, "createdByName": None, "hours": 9, "dateStart": "2026-03-04 10:00:00"},
                {"id": "s6", "createdById": "u3", "createdByName": "Cy", "hours": 1, "dateStart": "2026-03-05 10:00:00",
                 "sessionType": "Ambassador Contact"},
            ],
        }

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0, order_by=None, order=None):
        self.calls.append({"entity": entity, "where": where, "select": select})
        rows = list(self.data.get(entity, []))
        for c in where or []:
            t, a, v = c["type"], c.get("attribute"), c.get("value")
            if t == "greaterThanOrEquals":
                rows = [r for r in rows if (r.get(a) or "") >= v]
            elif t == "lessThanOrEquals":
                rows = [r for r in rows if (r.get(a) or "") <= v]
            elif t == "in":
                rows = [r for r in rows if r.get(a) in set(v)]
            elif t == "or":  # where_mentoring(): not an ambassador contact
                rows = [r for r in rows if r.get("sessionType") != "Ambassador Contact"]
        return {"total": len(rows), "list": rows[offset:offset + max_size]}

    async def metadata(self, key):
        if key == "entityDefs.CEngagement.links":
            return {"mentorProfile": {"type": "belongsTo", "entity": "CMentorProfile"},
                    "assignedUsers": {"type": "hasMany", "entity": "User"}}
        if key.endswith(".links"):
            return {"createdBy": {"type": "belongsTo", "entity": "User"},
                    "engagement": {"type": "belongsTo", "entity": "CEngagement"},
                    "attendees": {"type": "hasMany", "entity": "Contact"}}
        return {"hours": {"type": "int"}, "dateStart": {"type": "datetime"}, "name": {"type": "varchar"}}


def _row(agg):
    return {"key": "k", "entity": "CSession", "result_shape": SHAPE_BREAKDOWN,
            "definition": {"filters": [], "aggregation": agg}}


def _run(agg, espo=None, time_range=None):
    espo = espo or RankEspo()
    ctx = MetricContext(settings=get_settings(), espo=espo, store=None, time_range=time_range)
    return asyncio.run(execute(_row(agg), ctx)), espo


def test_places_share_ties_and_keep_everyone_tied_at_the_cut():
    items = rank_items({"a": 5, "b": 3, "c": 3, "d": 1}, {"a": "A", "b": "B", "c": "C", "d": "D"}, None)
    assert [(i["label"], i["rank"]) for i in items] == [("A", 1), ("B", 2), ("C", 2), ("D", 4)]
    cut = rank_items({"a": 5, "b": 3, "c": 3, "d": 1}, {}, 2)
    assert [i["rank"] for i in cut] == [1, 2, 2]          # both tied at place 2 stay
    assert rank_items({"a": 2.5, "b": 2.0}, {}, None)[1]["value"] == 2   # whole numbers read whole


def test_counts_per_person_highest_first_without_the_uncredited_or_ambassador():
    result, espo = _run({"kind": "rank", "by": ["createdBy"], "topN": 10})
    items = result.data["items"]
    assert [(i["label"], i["value"], i["rank"]) for i in items] == [("Ana", 2, 1), ("Ben", 1, 2), ("Cy", 1, 2)]
    sent = espo.calls[0]
    assert "createdById" in sent["select"] and "createdByName" in sent["select"]
    assert any(c["type"] == "or" for c in sent["where"])   # ambassador contacts left out


def test_totals_a_numeric_field():
    result, _ = _run({"kind": "rank", "by": "createdBy", "field": "hours", "topN": 0})
    assert [(i["label"], i["value"]) for i in result.data["items"]] == [("Ben", 5), ("Ana", 3), ("Cy", 1)]


def test_follows_the_page_date_range_on_the_chosen_date():
    tr = TimeRange("ytd", "Year to date", datetime(2026, 1, 1, tzinfo=timezone.utc),
                   datetime(2026, 12, 4, tzinfo=timezone.utc), "month")
    result, espo = _run({"kind": "rank", "by": ["createdBy"], "time_field": "dateStart"}, time_range=tr)
    assert {i["label"] for i in result.data["items"]} == {"Ana", "Ben"}   # Cy's 2025 session is out
    sent = {c["type"]: c["value"] for c in espo.calls[0]["where"] if c.get("attribute") == "dateStart"}
    assert sent == {"greaterThanOrEquals": "2026-01-01 00:00:00", "lessThanOrEquals": "2026-12-04 00:00:00"}
    result_d, espo_d = _run({"kind": "rank", "by": ["createdBy"], "time_field": "dateStart",
                             "time_field_type": "date"}, time_range=tr)
    assert {c["value"] for c in espo_d.calls[0]["where"] if c.get("attribute") == "dateStart"} == {"2026-01-01", "2026-12-04"}


def test_time_aware_only_with_a_date():
    assert is_time_aware({"kind": "rank", "time_field": "dateStart"})
    assert not is_time_aware({"kind": "rank"})
    assert is_time_aware({"kind": "bucket"}) and not is_time_aware({"kind": "count"})


def test_ranked_list_is_a_breakdown_display():
    assert "rank" in COMPATIBLE_VIZ[SHAPE_BREAKDOWN]


def _rank_metric(**agg):
    return {"name": "Sessions per person", "entity": "CSession",
            "definition": {"filters": [], "aggregation": {"kind": "rank", **agg}}}


def test_saving_a_ranking(monkeypatch):
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store=MemoryAnalyticsStore(), fake=RankEspo())) as c:
        ok = c.post("/analytics/api/admin/metrics", json=_rank_metric(by=["createdBy"], topN=10, time_field="dateStart"))
        all_time = c.post("/analytics/api/admin/metrics",
                          json={**_rank_metric(by=["createdBy"]), "name": "All-time sessions"})
        nobody = c.post("/analytics/api/admin/metrics", json={**_rank_metric(), "name": "x"})
        two = c.post("/analytics/api/admin/metrics", json={**_rank_metric(by=["a", "b"]), "name": "y"})   # no via
        bad_top = c.post("/analytics/api/admin/metrics", json={**_rank_metric(by=["createdBy"], topN=-1), "name": "z"})
        links = c.get("/analytics/api/admin/fields?entity=CSession").json()["links"]
    assert ok.status_code == 200
    m = ok.json()["metric"]
    assert m["result_shape"] == "breakdown" and m["default_viz"] == "rank" and m["time_aware"] is True
    assert all_time.json()["metric"]["time_aware"] is False
    assert nobody.status_code == 422 and two.status_code == 422 and bad_top.status_code == 422
    assert {ln["name"] for ln in links} == {"createdBy", "engagement"}   # belongsTo only


def test_one_step_further_credits_the_engagements_mentor():
    """Sessions per mentor: a session reaches its mentor through its engagement."""
    result, espo = _run({"kind": "rank", "by": ["engagement", "mentorProfile"], "via_entity": "CEngagement"})
    # s1 -> e1 -> Mia; s2, s3 -> e2 -> Noor; s5 -> e3 (no mentor) left out;
    # s4 has no engagement; s6 is an ambassador contact.
    assert [(i["label"], i["value"], i["rank"]) for i in result.data["items"]] == [("Noor", 2, 1), ("Mia", 1, 2)]
    hop = [c for c in espo.calls if c["entity"] == "CEngagement"]
    assert len(hop) == 1 and hop[0]["where"][0]["type"] == "in"
    assert set(hop[0]["where"][0]["value"]) == {"e1", "e2", "e3"}


def test_one_step_further_reads_in_batches(monkeypatch):
    monkeypatch.setattr("analytics.builder.RANK_VIA_BATCH", 2)
    result, espo = _run({"kind": "rank", "by": ["engagement", "mentorProfile"], "via_entity": "CEngagement"})
    assert len([c for c in espo.calls if c["entity"] == "CEngagement"]) == 2
    assert [i["label"] for i in result.data["items"]] == ["Noor", "Mia"]


def test_rank_by_offers_one_step_further(monkeypatch):
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store=MemoryAnalyticsStore(), fake=RankEspo())) as c:
        paths = c.get("/analytics/api/admin/fields?entity=CSession").json()["rankPaths"]
        ok = c.post("/analytics/api/admin/metrics", json=_rank_metric(
            by=["engagement", "mentorProfile"], via_entity="CEngagement"))
        no_via = c.post("/analytics/api/admin/metrics", json={**_rank_metric(by=["engagement", "mentorProfile"]), "name": "n"})
        three = c.post("/analytics/api/admin/metrics", json={**_rank_metric(
            by=["a", "b", "c"], via_entity="CEngagement"), "name": "t"})
    got = {tuple(p["by"]): p for p in paths}
    assert ("createdBy",) in got and ("engagement",) in got
    two = got[("engagement", "mentorProfile")]
    assert two["via_entity"] == "CEngagement" and two["foreign"] == "CMentorProfile"
    assert two["label"] == "Engagement → Mentor Profile (CMentorProfile)"
    assert not any(p["by"][0] == "createdBy" and len(p["by"]) == 2 for p in paths)   # User is not a builder record type
    assert ok.status_code == 200 and no_via.status_code == 422 and three.status_code == 422


def test_previewing_a_ranking(monkeypatch):
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store=MemoryAnalyticsStore(), fake=RankEspo())) as c:
        r = c.post("/analytics/api/admin/preview", json={
            "entity": "CSession", "definition": {"aggregation": {"kind": "rank", "by": ["createdBy"], "topN": 1}},
        }).json()
    assert r["shape"] == "breakdown" and r["viz"] == "rank"
    assert [i["label"] for i in r["result"]["data"]["items"]] == ["Ana"]


# --- stop 3: co-mentor credit (RK4) -------------------------------------------
class CoEspo(RankEspo):
    """Mia leads e1 and Noor e2; Noor co-mentors e1, and Mia co-mentors her
    own e1 too (credited once). Ola's read is refused."""

    def __init__(self):
        super().__init__()
        self.data["CMentorProfile"] = [
            {"id": "m1", "name": "Mia"}, {"id": "m2", "name": "Noor"}, {"id": "m3", "name": "Ola"},
        ]
        self.related = {"m1": ["e1"], "m2": ["e1"], "m3": None}
        self.related_calls = []

    async def metadata(self, key):
        if key == "entityDefs.CEngagement.links.additionalMentors":
            return {"type": "hasMany", "entity": "CMentorProfile", "foreign": "comentorEngagements"}
        return await super().metadata(key)

    async def list_related(self, entity, record_id, link, *, select=None, max_size=200):
        self.related_calls.append((entity, record_id, link))
        ids = self.related.get(record_id)
        if ids is None:
            from core.espo import EspoError
            raise EspoError("403")
        return {"list": [{"id": i} for i in ids]}


def test_comentors_share_the_credit_in_full():
    agg = {"kind": "rank", "by": ["engagement", "mentorProfile"], "via_entity": "CEngagement",
           "credit_comentors": True}
    result, espo = _run(agg, espo=CoEspo())
    # e1 holds s1: Mia (lead) 1, Noor (co-mentor) +1; e2 holds s2, s3: Noor 2.
    assert [(i["label"], i["value"]) for i in result.data["items"]] == [("Noor", 3), ("Mia", 1)]
    assert {c[2] for c in espo.related_calls} == {"comentorEngagements"}
    assert len(espo.related_calls) == 3                     # one read per mentor


def test_comentor_box_off_or_not_applicable_changes_nothing():
    off, espo = _run({"kind": "rank", "by": ["engagement", "mentorProfile"], "via_entity": "CEngagement"},
                     espo=CoEspo())
    assert [(i["label"], i["value"]) for i in off.data["items"]] == [("Noor", 2), ("Mia", 1)]
    assert espo.related_calls == []
    other, espo2 = _run({"kind": "rank", "by": ["createdBy"], "credit_comentors": True}, espo=CoEspo())
    assert espo2.related_calls == [] and other.data["items"][0]["label"] == "Ana"


def test_engagements_ranked_by_mentor_credit_comentors():
    espo = CoEspo()
    ctx = MetricContext(settings=get_settings(), espo=espo, store=None, time_range=None)
    row = {"key": "k", "entity": "CEngagement", "result_shape": SHAPE_BREAKDOWN,
           "definition": {"filters": [], "aggregation": {"kind": "rank", "by": ["mentorProfile"],
                                                         "credit_comentors": True}}}
    result = asyncio.run(execute(row, ctx))
    # Noor leads e2 and co-mentors e1 = 2; Mia leads e1 and is listed as its
    # co-mentor too, credited once = 1; e3 has no mentor at all.
    assert [(i["label"], i["value"], i["rank"]) for i in result.data["items"]] == [("Noor", 2, 1), ("Mia", 1, 2)]


def test_saving_comentor_credit_only_where_it_applies(monkeypatch):
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store=MemoryAnalyticsStore(), fake=CoEspo())) as c:
        ok = c.post("/analytics/api/admin/metrics", json=_rank_metric(
            by=["engagement", "mentorProfile"], via_entity="CEngagement", credit_comentors=True))
        wrong = c.post("/analytics/api/admin/metrics", json={**_rank_metric(
            by=["createdBy"], credit_comentors=True), "name": "w"})
    assert ok.status_code == 200 and wrong.status_code == 422


# --- every builder measure over Sessions leaves out Ambassador Contacts ---------
@pytest.mark.parametrize("agg", [
    {"kind": "count"},
    {"kind": "sum", "field": "hours"},
    {"kind": "group_by", "field": "createdByName"},
    {"kind": "list"},
])
def test_builder_sessions_leave_out_ambassador_contacts(agg):
    result, espo = _run(agg)
    sent = espo.calls[-1]
    assert sent["entity"] == "CSession"
    assert any(c["type"] == "or" for c in sent["where"])     # where_mentoring()
    if agg["kind"] == "sum":
        assert result.data["value"] == 18                     # 2+1+5+1+9; s6, the ambassador contact, left out


def test_builder_other_records_are_untouched():
    espo = RankEspo()
    ctx = MetricContext(settings=get_settings(), espo=espo, store=None, time_range=None)
    row = {"key": "k", "entity": "CEngagement", "result_shape": "scalar",
           "definition": {"filters": [], "aggregation": {"kind": "count"}}}
    asyncio.run(execute(row, ctx))
    assert espo.calls[-1]["where"] == []
