"""A table written in code declares what its lines name, and ``analytics/named.py``
decides who receives it (rulings AA3 and AA7, 12-19-26, topic 124; ruling 133).

- a table that names mentors reaches the Analytics team, CRM administrators and
  *Mentor Administration teams*, and no one else;
- one that names events reaches the same, with *Event Administration teams*;
- a work list (records waiting for work) reaches whoever may see its page;
- a code table with no declaration names nothing;
- a drill-down and a download refuse a withheld panel in the words used for a
  panel not on the page.

The Feedback page's three tables carry the declarations, so the tests run the
real metrics with their computation replaced.
"""

from __future__ import annotations

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import analytics  # noqa: F401 — registers the metrics and the starter pages
from analytics import named
from analytics import router as an_router
from analytics.registry import (
    METRIC_REGISTRY,
    NAMES_EVENTS,
    NAMES_KINDS,
    NAMES_MENTORS,
    NAMES_NOTHING,
    NAMES_PEOPLE,
    NAMES_WORK_LIST,
    SHAPE_ROWS,
    MetricSpec,
    PageSpec,
    PanelSpec,
    get_metric,
    rows,
)
from analytics.service import build_time_range, render_page
from core.config import get_settings

ANALYTICS_TEAM = "Analytics Admin Team"
MENTOR_ADMIN_TEAM = "Mentor Administration Team"
MARKETING_TEAM = "Marketing Admin Team"
MENTOR_TEAM = "Mentor Team"

MENTOR_NAME = "Alice Mentorname"
EVENT_NAME = "Spring Pricing Workshop"
ANSWERER = "Carol Answerer"

TABLES = {
    "feedback_by_mentor": MENTOR_NAME,
    "feedback_by_event": EVENT_NAME,
    "feedback_open_follow_ups": ANSWERER,
}
PANEL_OF = {"by_mentor": "feedback_by_mentor", "by_event": "feedback_by_event",
            "open": "feedback_open_follow_ups"}


def _user(teams=(), admin=False):
    return {"userId": "u1", "userName": "joe", "isAdmin": admin, "teams": list(teams), "roles": []}


def _fake(name):
    async def compute(ctx):
        return rows([{"key": "name", "label": "Name"}], [{"name": name}])
    return compute


@pytest.fixture(autouse=True)
def _feedback_on(monkeypatch):
    monkeypatch.setenv("FEEDBACK_SURVEYS", "true")
    monkeypatch.setenv("ANALYTICS_UPGRADE", "true")
    get_settings.cache_clear()
    for key, name in TABLES.items():
        monkeypatch.setitem(METRIC_REGISTRY, key, replace(get_metric(key), compute=_fake(name)))
    yield
    get_settings.cache_clear()


def _page():
    """The Feedback page's three tables with no Visible to, so the rule alone
    decides; the page's own gate is the caller's."""
    return PageSpec(key="t", title="T", scope="system", panels=[
        PanelSpec(key=k, title=k, metric_key=m, viz="table") for k, m in PANEL_OF.items()])


async def _seen(user):
    body = await render_page(_page(), user=user, settings=get_settings(), espo=object(),
                             store=None, time_range=build_time_range("ytd"))
    return {p["key"] for p in body["panels"]}, json.dumps(body, default=str)


# --- the declarations ---------------------------------------------------------------------

def test_the_feedback_tables_declare_what_they_name():
    assert get_metric("feedback_by_mentor").names == NAMES_MENTORS
    assert get_metric("feedback_by_event").names == NAMES_EVENTS
    assert get_metric("feedback_open_follow_ups").names == NAMES_WORK_LIST
    assert set(NAMES_KINDS) == {NAMES_NOTHING, NAMES_PEOPLE, NAMES_MENTORS, NAMES_EVENTS,
                                NAMES_WORK_LIST}


async def test_a_code_table_with_no_declaration_names_nothing():
    async def compute(ctx):
        return rows([{"key": "name", "label": "Name"}], [{"name": MENTOR_NAME}])

    spec = MetricSpec(key="test_plain_table", name="Plain", compute=compute, shape=SHAPE_ROWS)
    assert spec.names == NAMES_NOTHING
    assert await named.names_people(spec) is False
    assert await named.withheld(_user((MENTOR_TEAM,)), get_settings(), spec) is False


@pytest.mark.parametrize("kind", [NAMES_PEOPLE, NAMES_MENTORS, NAMES_EVENTS, NAMES_WORK_LIST])
async def test_a_declared_table_names(kind):
    spec = MetricSpec(key="t", name="T", compute=_fake(""), shape=SHAPE_ROWS, names=kind)
    assert await named.names_people(spec) is True


# --- who receives each ----------------------------------------------------------------------

@pytest.mark.parametrize("user, sees", [
    (_user((ANALYTICS_TEAM,)), True),
    (_user((), admin=True), True),
    (_user((MENTOR_ADMIN_TEAM,)), True),
    (_user((MARKETING_TEAM,)), False),
    (_user((MENTOR_TEAM,)), False),
])
async def test_a_mentor_naming_table(user, sees):
    keys, text = await _seen(user)
    assert ("by_mentor" in keys) is sees
    assert (MENTOR_NAME in text) is sees


@pytest.mark.parametrize("user, sees", [
    (_user((ANALYTICS_TEAM,)), True),
    (_user((), admin=True), True),
    (_user((MARKETING_TEAM,)), True),        # the default of Event Administration teams
    (_user((MENTOR_ADMIN_TEAM,)), False),
    (_user((MENTOR_TEAM,)), False),
])
async def test_an_event_naming_table(user, sees):
    keys, text = await _seen(user)
    assert ("by_event" in keys) is sees
    assert (EVENT_NAME in text) is sees


@pytest.mark.parametrize("teams", [(MENTOR_TEAM,), (MARKETING_TEAM,), (MENTOR_ADMIN_TEAM,),
                                   ("Board Team",), ()])
async def test_a_work_list_reaches_anyone_the_page_reaches(teams):
    keys, text = await _seen(_user(teams))
    assert "open" in keys and ANSWERER in text


async def test_the_team_settings_are_read_not_the_default_names(monkeypatch):
    monkeypatch.setenv("MENTOR_ADMIN_ALLOWED_TEAMS", "Mentor Stewards")
    monkeypatch.setenv("EVENTS_ALLOWED_TEAMS", "Event Crew")
    get_settings.cache_clear()
    assert (await _seen(_user(("Mentor Stewards",))))[0] == {"by_mentor", "open"}
    assert (await _seen(_user(("Event Crew",))))[0] == {"by_event", "open"}
    assert (await _seen(_user((MENTOR_ADMIN_TEAM, MARKETING_TEAM))))[0] == {"open"}


async def test_people_or_an_unknown_declaration_reaches_the_analytics_team_only():
    for kind in (NAMES_PEOPLE, "clients"):
        spec = MetricSpec(key="t", name="T", compute=_fake(""), shape=SHAPE_ROWS, names=kind)
        for teams in ((MENTOR_ADMIN_TEAM,), (MARKETING_TEAM,), (MENTOR_TEAM,)):
            assert await named.withheld(_user(teams), get_settings(), spec) is True
        assert await named.withheld(_user((ANALYTICS_TEAM,)), get_settings(), spec) is False


async def test_visible_to_still_narrows_the_real_feedback_page():
    from analytics.registry import get_page

    page = get_page("feedback")
    body = await render_page(page, user=_user((MARKETING_TEAM,)), settings=get_settings(),
                             espo=object(), store=None, time_range=build_time_range("ytd"))
    keys = {p["key"] for p in body["panels"]}
    assert "by_mentor" not in keys and "by_event" in keys and "open" in keys
    body = await render_page(page, user=_user((MENTOR_ADMIN_TEAM,)), settings=get_settings(),
                             espo=object(), store=None, time_range=build_time_range("ytd"))
    keys = {p["key"] for p in body["panels"]}
    assert "by_mentor" in keys and "by_event" not in keys and "open" in keys


# --- the drill-down and the download --------------------------------------------------------

@pytest.fixture
def _drill(monkeypatch):
    page = _page()

    async def resolve(key, store):
        return page

    async def lookup(store):
        return get_metric

    monkeypatch.setattr(an_router, "_resolve_page", resolve)
    monkeypatch.setattr(an_router, "_metric_lookup", lookup)
    monkeypatch.setattr(an_router, "_system_client", lambda settings: None)
    monkeypatch.setattr(an_router, "_can_view_page", lambda u, p, s: True)

    def as_user(teams):
        u = _user(teams)
        monkeypatch.setattr(an_router, "_signed_in", lambda r: u)
        monkeypatch.setattr(an_router, "_require_user", lambda r, admin=False: u)

    return as_user


REQUEST = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace()))


async def _refusal(call):
    with pytest.raises(HTTPException) as exc:
        await call
    return exc.value.status_code, exc.value.detail


async def test_a_withheld_panel_is_refused_in_the_words_for_a_panel_not_on_the_page(_drill):
    _drill((MARKETING_TEAM,))
    absent = await _refusal(an_router._drill_context(
        an_router.DrillIn(page="t", panel="no_such_panel"), REQUEST))
    assert absent == (404, "That panel is not on this page.")
    withheld = await _refusal(an_router._drill_context(
        an_router.DrillIn(page="t", panel="by_mentor"), REQUEST))
    assert withheld == absent
    download = await _refusal(an_router.export_panel(
        an_router.ExportIn(page="t", panel="by_mentor"), REQUEST))
    assert download == absent
    got = await an_router._drill_context(an_router.DrillIn(page="t", panel="by_event"), REQUEST)
    assert got[3].key == "by_event"
    got = await an_router._drill_context(an_router.DrillIn(page="t", panel="open"), REQUEST)
    assert got[3].key == "open"


async def test_the_mentor_administration_team_drills_into_by_mentor_not_by_event(_drill):
    _drill((MENTOR_ADMIN_TEAM,))
    got = await an_router._drill_context(an_router.DrillIn(page="t", panel="by_mentor"), REQUEST)
    assert got[3].key == "by_mentor"
    refused = await _refusal(an_router.export_panel(
        an_router.ExportIn(page="t", panel="by_event"), REQUEST))
    assert refused == (404, "That panel is not on this page.")
