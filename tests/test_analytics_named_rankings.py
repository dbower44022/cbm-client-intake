"""A ranking names people: only the Analytics team and CRM administrators
receive one, wherever it is drawn (Doug's ruling 12-18-26, #133).

The rule is ``analytics/named.py``, applied in ``service.render_page`` (the
Analytics application, Chapter Analytics, My Analytics, a record's Analytics
tab, a panel's download) and in ``router._drill_context`` (a drill-down).
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import analytics  # noqa: F401 — registers the metrics and the starter pages
from analytics import named
from analytics import router as an_router
from analytics.registry import (
    METRIC_REGISTRY,
    SHAPE_BREAKDOWN,
    MetricSpec,
    PageSpec,
    PanelSpec,
    breakdown,
    get_metric,
)
from analytics.service import build_time_range, render_page
from analytics.store import MemoryAnalyticsStore
from core.config import get_settings
from tests.test_home_analytics import ADMIN_TEAM, _home, _panel, _stored_home
from tests.test_home_chapter import MENTOR_TEAM

RANKED = "test_sessions_by_mentor_ranked"
NAME = "Alice Mentorname"


async def _ranked(ctx):
    return breakdown([{"label": NAME, "value": 9, "rank": 1, "id": "p1"},
                      {"label": "Bob Mentorname", "value": 4, "rank": 2, "id": "p2"}])


def _ranking_spec(applies_to=("system",)) -> MetricSpec:
    return MetricSpec(
        key=RANKED, name="Sessions by mentor", compute=_ranked, shape=SHAPE_BREAKDOWN,
        default_viz="rank", applies_to=applies_to,
        builder_definition={"entity": "CSession", "filters": [],
                            "aggregation": {"kind": "rank", "by": ["engagement", "mentorProfile"],
                                            "via_entity": "CEngagement"}})


@pytest.fixture(autouse=True)
def _ranking(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setitem(METRIC_REGISTRY, RANKED, _ranking_spec(("system", "CMentorProfile")))
    yield
    get_settings.cache_clear()


def _user(teams=(), admin=False):
    return {"userId": "u1", "userName": "joe", "isAdmin": admin, "teams": list(teams), "roles": []}


# --- the rule --------------------------------------------------------------------------

class Meta:
    """The CRM's field metadata: ``entityDefs.<Entity>.fields.<field>``."""

    TYPES = {
        "CEngagement": {"engagementStatus": "enum", "startDate": "date", "isRenewal": "bool",
                        "sessionCount": "int", "industries": "multiEnum",
                        "mentorProfile": "link", "name": "varchar", "clientEmail": "email",
                        "company": "foreign", "number": "autoincrement"},
    }

    def __init__(self, fail=False):
        self.fail, self.keys = fail, []

    async def metadata(self, key):
        self.keys.append(key)
        if self.fail:
            raise RuntimeError("CRM down")
        _, entity, _, field = key.split(".")
        t = self.TYPES.get(entity, {}).get(field)
        return None if t is None else {"type": t}


def _grouped(field, field2=None, entity="CEngagement", key="test_grouped") -> MetricSpec:
    agg = {"kind": "group_by", "field": field} | ({"field2": field2} if field2 else {})

    async def _compute(ctx):
        return breakdown([{"label": NAME, "value": 3}])

    return MetricSpec(key=key, name="Grouped", compute=_compute, shape=SHAPE_BREAKDOWN,
                      builder_definition={"entity": entity, "filters": [], "aggregation": agg})


async def test_a_ranking_names_people_and_a_count_or_a_grouping_by_status_does_not():
    assert await named.names_people(get_metric(RANKED)) is True
    assert await named.names_people(get_metric("engagements_by_status"), Meta()) is False
    assert await named.names_people(get_metric("chapter_sessions_held")) is False
    assert await named.names_people(None) is False
    assert named.is_ranking(get_metric(RANKED)) is True


@pytest.mark.parametrize("field", ["engagementStatus", "startDate", "isRenewal", "sessionCount",
                                   "industries"])
async def test_a_breakdown_by_an_option_list_a_date_a_number_or_yes_no_names_no_one(field):
    assert await named.names_people(_grouped(field), Meta()) is False


@pytest.mark.parametrize("field", ["mentorProfile", "name", "clientEmail", "company", "number",
                                   "mentorProfileName", "mentorProfileId", "goneField"])
async def test_a_breakdown_by_a_name_a_link_a_text_or_an_unknown_field_names_people(field):
    assert await named.names_people(_grouped(field), Meta()) is True


async def test_a_two_field_breakdown_names_people_when_either_field_does():
    assert await named.names_people(_grouped("engagementStatus", "startDate"), Meta()) is False
    assert await named.names_people(_grouped("engagementStatus", "mentorProfile"), Meta()) is True
    assert await named.names_people(_grouped("mentorProfile", "engagementStatus"), Meta()) is True


async def test_it_fails_closed_when_the_type_cannot_be_read():
    assert await named.names_people(_grouped("engagementStatus"), Meta(fail=True)) is True
    assert await named.names_people(_grouped("engagementStatus"), None) is True
    assert await named.names_people(_grouped("engagementStatus"), object()) is True


async def test_the_field_is_read_as_its_dict_never_its_scalar_type_key():
    meta = Meta()
    await named.names_people(_grouped("engagementStatus"), meta)
    assert meta.keys == ["entityDefs.CEngagement.fields.engagementStatus"]


async def test_the_analytics_team_reads_no_metadata_for_it():
    meta = Meta()
    assert await named.withheld(_user((ADMIN_TEAM,)), get_settings(), _grouped("mentorProfile"), meta) is False
    assert meta.keys == []
    assert await named.withheld(_user((MENTOR_TEAM,)), get_settings(), _grouped("mentorProfile"), meta) is True


@pytest.mark.parametrize("teams, admin, sees", [
    ((MENTOR_TEAM,), False, False),
    (("Client Administration Team", "Board Team"), False, False),
    ((ADMIN_TEAM,), False, True),            # the default of both Analytics settings
    ((), True, True),                        # a CRM administrator
])
def test_who_may_see_a_named_ranking(teams, admin, sees):
    assert named.may_see_named(_user(teams, admin), get_settings()) is sees


def test_a_separate_view_team_counts_as_the_analytics_team(monkeypatch):
    monkeypatch.setenv("ANALYTICS_VIEW_ALLOWED_TEAMS", "Analytics Readers")
    get_settings.cache_clear()
    assert named.may_see_named(_user(("Analytics Readers",)), get_settings()) is True
    assert named.may_see_named(_user((ADMIN_TEAM,)), get_settings()) is True


# --- every place a dashboard is drawn goes through render_page --------------------------

def _page(scope="system", visibility=None):
    return PageSpec(key="t", title="T", scope=scope, panels=[
        PanelSpec(key="held", title="Sessions", metric_key="chapter_sessions_held", viz="stat"),
        PanelSpec(key="ranked", title="Top mentors", metric_key=RANKED, viz="rank",
                  visibility=visibility),
    ])


async def _keys(user, page):
    body = await render_page(page, user=user, settings=get_settings(), espo=object(), store=None,
                             time_range=build_time_range("ytd"))
    return [p["key"] for p in body["panels"]], json.dumps(body, default=str)


@pytest.mark.parametrize("scope", ["system", "CMentorProfile"])
async def test_a_member_outside_the_analytics_team_gets_no_ranking_and_no_name(scope):
    keys, text = await _keys(_user((MENTOR_TEAM,)), _page(scope))
    assert "ranked" not in keys and "held" in keys
    assert NAME not in text


async def test_visible_to_cannot_widen_it():
    keys, text = await _keys(_user((MENTOR_TEAM,)), _page(visibility=(MENTOR_TEAM,)))
    assert "ranked" not in keys and NAME not in text


@pytest.mark.parametrize("user", [_user((ADMIN_TEAM,)), _user((), admin=True)])
async def test_the_analytics_team_and_administrators_see_it(user):
    keys, text = await _keys(user, _page())
    assert "ranked" in keys and NAME in text


# --- the home page's Chapter Analytics, end to end ----------------------------------------

def test_chapter_analytics_shows_a_ranking_to_the_analytics_team_only(monkeypatch):
    store = MemoryAnalyticsStore()
    c = _home(monkeypatch, teams=(ADMIN_TEAM,), store=store)
    _stored_home(c, [
        _panel("chapter_sessions_held", "Sessions"),
        dict(_panel(RANKED, "Top mentors"), viz="rank", visibility=[MENTOR_TEAM, ADMIN_TEAM]),
    ])

    def seen(teams):
        body = _home(monkeypatch, teams=teams, store=store).get("/analytics/api/portal").json()
        return [p["title"] for p in body["panels"]], json.dumps(body)

    titles, text = seen((MENTOR_TEAM,))
    assert titles == ["Sessions"] and NAME not in text
    titles, text = seen((ADMIN_TEAM,))
    assert titles == ["Sessions", "Top mentors"] and NAME in text


# --- the drill-down and the download refuse it --------------------------------------------

async def test_a_drill_down_on_a_ranking_is_refused_to_a_member(monkeypatch):
    monkeypatch.setenv("ANALYTICS_UPGRADE", "true")
    get_settings.cache_clear()
    page = _page(scope="CMentorProfile")

    class Client:
        async def get(self, *a, **kw):
            return {"id": "p1"}

    async def resolve(key, store):
        return page

    async def lookup(store):
        return get_metric

    monkeypatch.setattr(an_router, "_resolve_page", resolve)
    monkeypatch.setattr(an_router, "_metric_lookup", lookup)
    monkeypatch.setattr(an_router, "client_for", lambda settings, u: Client())
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace()))
    body = an_router.DrillIn(page="t", panel="ranked", record={"entity": "CMentorProfile", "id": "p1"})

    monkeypatch.setattr(an_router, "_signed_in", lambda r: _user((MENTOR_TEAM,)))
    with pytest.raises(HTTPException) as exc:
        await an_router._drill_context(body, request)
    assert exc.value.status_code == 404

    monkeypatch.setattr(an_router, "_signed_in", lambda r: _user((ADMIN_TEAM,)))
    got = await an_router._drill_context(body, request)
    assert got[3].key == "ranked"


# --- a breakdown by a name field, wherever it is drawn (Doug, 12-18-26) -------------------

def _grouped_page(scope="system", visibility=None):
    return PageSpec(key="t", title="T", scope=scope, panels=[
        PanelSpec(key="status", title="By status", metric_key="test_by_status", viz="bar"),
        PanelSpec(key="mentor", title="By mentor", metric_key="test_by_mentor", viz="bar",
                  visibility=visibility),
    ])


@pytest.fixture
def _grouped_metrics(monkeypatch):
    monkeypatch.setitem(METRIC_REGISTRY, "test_by_status", _grouped("engagementStatus", key="test_by_status"))
    monkeypatch.setitem(METRIC_REGISTRY, "test_by_mentor", _grouped("mentorProfile", key="test_by_mentor"))


async def _grouped_keys(user, page, espo):
    body = await render_page(page, user=user, settings=get_settings(), espo=espo, store=None,
                             time_range=build_time_range("ytd"))
    return [p["key"] for p in body["panels"]]


@pytest.mark.parametrize("scope", ["system", "CMentorProfile"])
async def test_a_member_gets_a_breakdown_by_status_but_not_one_by_mentor(scope, _grouped_metrics):
    keys = await _grouped_keys(_user((MENTOR_TEAM,)), _grouped_page(scope), Meta())
    assert keys == ["status"]


async def test_a_breakdowns_visible_to_cannot_widen_it(_grouped_metrics):
    keys = await _grouped_keys(_user((MENTOR_TEAM,)), _grouped_page(visibility=(MENTOR_TEAM,)), Meta())
    assert keys == ["status"]


@pytest.mark.parametrize("user", [_user((ADMIN_TEAM,)), _user((), admin=True)])
async def test_the_analytics_team_and_administrators_get_every_breakdown(user, _grouped_metrics):
    assert await _grouped_keys(user, _grouped_page(), Meta()) == ["status", "mentor"]


async def test_with_no_metadata_a_member_gets_no_breakdown_at_all(_grouped_metrics):
    assert await _grouped_keys(_user((MENTOR_TEAM,)), _grouped_page(), Meta(fail=True)) == []


async def test_chapter_analytics_keeps_engagements_by_status_for_every_member():
    page = PageSpec(key="t", title="T", scope="system", panels=[
        PanelSpec(key="s", title="Engagements by status", metric_key="engagements_by_status", viz="bar")])

    class Org(Meta):
        async def list(self, entity, **kw):
            return {"total": 1, "list": [{"id": "e1", "engagementStatus": "Active"}]}

    assert await _grouped_keys(_user((MENTOR_TEAM,)), page, Org()) == ["s"]


async def test_a_drill_down_on_a_breakdown_by_mentor_is_refused_to_a_member(monkeypatch, _grouped_metrics):
    monkeypatch.setenv("ANALYTICS_UPGRADE", "true")
    get_settings.cache_clear()
    page = _grouped_page()

    async def resolve(key, store):
        return page

    async def lookup(store):
        return get_metric

    monkeypatch.setattr(an_router, "_resolve_page", resolve)
    monkeypatch.setattr(an_router, "_metric_lookup", lookup)
    monkeypatch.setattr(an_router, "_system_client", lambda settings: Meta())
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace()))
    monkeypatch.setattr(an_router, "_signed_in", lambda r: _user((MENTOR_TEAM,)))
    monkeypatch.setattr(an_router, "_require_user", lambda r, admin=False: _user((MENTOR_TEAM,)))
    monkeypatch.setattr(an_router, "_can_view_page", lambda u, p, s: True)

    with pytest.raises(HTTPException) as exc:
        await an_router._drill_context(an_router.DrillIn(page="t", panel="mentor"), request)
    assert exc.value.status_code == 404
    got = await an_router._drill_context(an_router.DrillIn(page="t", panel="status"), request)
    assert got[3].key == "status"
