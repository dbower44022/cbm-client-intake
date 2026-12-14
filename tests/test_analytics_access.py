"""Who opens the Analytics application (Doug's ruling 12-13-26, option C).

Only the teams named in ANALYTICS_VIEW_ALLOWED_TEAMS and
ANALYTICS_ADMIN_ALLOWED_TEAMS, and CRM administrators. The two later ways in
are gone: the Mentor Administration and Marketing Admin teams no longer open
it for the Feedback page while FEEDBACK_SURVEYS is on, and the Ambassador
program team no longer opens it for the Ambassador Program page while
AMBASSADOR_PROGRAM is on. The panels outside the application are untouched:
a record's Analytics tab still answers for anyone who can read the record.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from forms import info_request
from tests.test_analytics_record import FakeEspo


def _user(*teams: str) -> dict:
    return {"userName": "u", "name": "U", "isAdmin": False, "userId": "u-1", "token": "t",
            "teams": list(teams), "roles": []}


OUTSIDER = _user("Mentor Team")
MENTOR_ADMIN = _user("Mentor Administration Team")
MARKETING = _user("Marketing Admin Team")
PROGRAM = _user("Ambassador Program Team")
ANALYTICS = _user("Analytics Admin Team")


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _switches_on(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "s")
    monkeypatch.setenv("ANALYTICS_ENABLED", "true")
    monkeypatch.setenv("FEEDBACK_SURVEYS", "true")
    monkeypatch.setenv("AMBASSADOR_PROGRAM", "true")
    # A program team of its own, so the test does not lean on the default
    # (the Marketing Admin Team).
    monkeypatch.setenv("AMBASSADOR_REVIEW_TEAMS", "Ambassador Program Team,Marketing Admin Team")
    get_settings.cache_clear()


def _app(monkeypatch, user, fake=None):
    _switches_on(monkeypatch)
    app = create_app([info_request.SPEC])
    app.state.analytics_store = None
    fake = fake or FakeEspo()
    monkeypatch.setattr("analytics.router.current_user", lambda r: user)
    monkeypatch.setattr("analytics.router._system_client", lambda s: fake)
    monkeypatch.setattr("analytics.router.client_for", lambda s, u: fake)
    return app


def _refusal(monkeypatch, user, path="/analytics/api/session"):
    with TestClient(_app(monkeypatch, user)) as c:
        r = c.get(path)
    return r.status_code, r.json().get("detail")


@pytest.mark.parametrize("user", [MENTOR_ADMIN, MARKETING, PROGRAM],
                         ids=["mentor-administration", "marketing-admin", "ambassador-program"])
def test_the_other_teams_are_refused_in_the_words_any_non_member_gets(monkeypatch, user):
    expected = _refusal(monkeypatch, OUTSIDER)
    assert expected[0] == 403 and "Analytics Admin Team" in expected[1]
    assert _refusal(monkeypatch, user) == expected
    # The pages they used to open are refused the same way.
    for key in ("feedback", "ambassador"):
        assert _refusal(monkeypatch, user, f"/analytics/api/pages/{key}") == expected
    assert _refusal(monkeypatch, user, "/analytics/api/pages") == expected


@pytest.mark.parametrize("user", [OUTSIDER, MENTOR_ADMIN, MARKETING, PROGRAM],
                         ids=["mentor", "mentor-administration", "marketing-admin",
                              "ambassador-program"])
def test_the_home_page_lists_no_analytics_entry_for_them(monkeypatch, user):
    from portal.router import _apps_for

    _switches_on(monkeypatch)
    assert not any(a["url"] == "/analytics/" for a in _apps_for(user, get_settings()))


def test_the_analytics_team_and_an_administrator_keep_the_entry(monkeypatch):
    from portal.router import _apps_for

    _switches_on(monkeypatch)
    s = get_settings()
    assert any(a["url"] == "/analytics/" for a in _apps_for(ANALYTICS, s))
    assert any(a["url"] == "/analytics/" for a in _apps_for({**OUTSIDER, "isAdmin": True}, s))


def test_the_analytics_team_still_sees_the_feedback_and_ambassador_pages(monkeypatch):
    with TestClient(_app(monkeypatch, ANALYTICS)) as c:
        keys = [p["key"] for p in c.get("/analytics/api/session").json()["pages"]]
        assert "feedback" in keys and "ambassador" in keys
        for key in ("feedback", "ambassador"):
            body = c.get(f"/analytics/api/pages/{key}")
            assert body.status_code == 200, body.text
        panels = {p["key"] for p in c.get("/analytics/api/pages/feedback").json()["panels"]}
    # The Analytics team reads both tables, as before.
    assert {"by_mentor", "by_event"} <= panels


def test_the_two_pages_follow_who_may_view_and_name_no_other_team():
    import analytics  # noqa: F401
    from analytics.registry import PAGE_REGISTRY

    assert PAGE_REGISTRY["feedback"].team_gate == ()
    assert PAGE_REGISTRY["ambassador"].team_gate == ()


def test_the_removed_ways_in_are_gone():
    import analytics.router as ar
    import portal.router as pr

    for name in ("feedback_viewer", "ambassador_viewer"):
        assert not hasattr(ar, name)
    for name in ("_analytics_feedback_viewer", "_analytics_ambassador_viewer"):
        assert not hasattr(pr, name)


def test_a_records_analytics_tab_still_answers_for_a_non_analytics_member(monkeypatch):
    """The record's own access is the gate there, never the Analytics team."""
    with TestClient(_app(monkeypatch, MENTOR_ADMIN)) as c:
        assert c.get("/analytics/api/session").status_code == 403
        r = c.get("/analytics/api/record/CMentorProfile/m1")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["available"] is True and body["record"]["name"] == "Mentor One"
    # The mentor tab's two feedback panels are still on it (staff only).
    assert {"feedback_nps", "feedback_month"} <= {p["key"] for p in body["panels"]}


def test_the_home_page_panel_still_gates_itself(monkeypatch):
    """GET /analytics/api/portal answers every signed-in member: the dashboard
    for the Analytics team, ``available: false`` for everyone else."""
    with TestClient(_app(monkeypatch, MENTOR_ADMIN)) as c:
        assert c.get("/analytics/api/portal").json() == {"available": False}
