"""An Analytics system page drawn inside a team's own application (Doug's
rulings AA1, AA2 and AA4, 12-19-26, topic 124; ``analytics/hosts.py``).

- each host serves only its declared page; an unknown host or page answers
  404 in the words of an unknown page;
- a member outside the host's team gets 403 naming the team; a member of the
  host's team who is not in the Analytics team gets the page, and
  ``/analytics`` still refuses them;
- a page whose own switch is off answers 404;
- Visible to and the named-figure rule still apply: Submission Admin's copy
  has no *By mentor*, Mentor Administration's no *By event*;
- the drill-down and both downloads are gated by the host;
- ``HOSTED_FIGURES`` off gives 404 everywhere.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import analytics  # noqa: F401 — registers the metrics and the starter pages
from analytics import hosts
from analytics.registry import METRIC_REGISTRY, SHAPE_ROWS, get_metric, get_page, rows, scalar
from core.app import create_app
from core.config import Settings, get_settings
from forms import info_request
from tests.test_analytics_record import FakeEspo

ROOT = Path(__file__).resolve().parents[1]

ANALYTICS_TEAM = "Analytics Admin Team"
MENTOR_ADMIN_TEAM = "Mentor Administration Team"
MARKETING_TEAM = "Marketing Admin Team"
PROGRAM_TEAM = "Ambassador Program Team"


def _user(*teams: str, admin: bool = False) -> dict:
    return {"userName": "u", "name": "U", "isAdmin": admin, "userId": "u-1", "token": "t",
            "teams": list(teams), "roles": []}


OUTSIDER = _user("Mentor Team")
MENTOR_ADMIN = _user(MENTOR_ADMIN_TEAM)
MARKETING = _user(MARKETING_TEAM)
PROGRAM = _user(PROGRAM_TEAM)
ANALYTICS = _user(ANALYTICS_TEAM)

FEEDBACK_PANELS = {"responses", "nps", "mentoring_month", "event_month", "evaluation_month",
                   "by_mentor", "by_event", "open"}
AMBASSADOR_PANELS = {"active", "activities", "open", "review", "active_month", "by_type",
                     "referrals", "contacts", "events", "people", "stories"}


def _fake(spec):
    async def compute(ctx):
        if spec.shape == SHAPE_ROWS:
            return rows([{"key": "name", "label": "Name"}], [{"name": f"{spec.key} line"}])
        return scalar(7)
    return compute


@pytest.fixture(autouse=True)
def _setup(monkeypatch):
    for key in ("feedback", "ambassador"):
        for panel in get_page(key).panels:
            spec = get_metric(panel.metric_key)
            monkeypatch.setitem(METRIC_REGISTRY, panel.metric_key,
                                replace(spec, compute=_fake(spec)))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _env(monkeypatch, **over):
    env = {
        "SESSION_SECRET": "s",
        "ANALYTICS_ENABLED": "true",
        "ANALYTICS_UPGRADE": "true",
        "FEEDBACK_SURVEYS": "true",
        "AMBASSADOR_PROGRAM": "true",
        "HOSTED_FIGURES": "true",
        # A program team of its own, so the test does not lean on the default.
        "AMBASSADOR_REVIEW_TEAMS": PROGRAM_TEAM,
    }
    env.update(over)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()


def _client(monkeypatch, user, **over):
    _env(monkeypatch, **over)
    app = create_app([info_request.SPEC])
    app.state.analytics_store = None
    fake = FakeEspo()
    monkeypatch.setattr("analytics.router.current_user", lambda r: user)
    monkeypatch.setattr("analytics.router._system_client", lambda s: fake)
    monkeypatch.setattr("analytics.router.client_for", lambda s, u: fake)
    return TestClient(app)


def _get(monkeypatch, user, path, **over):
    with _client(monkeypatch, user, **over) as c:
        r = c.get(path)
    return r.status_code, r.json()


def _post(monkeypatch, user, path, body, **over):
    with _client(monkeypatch, user, **over) as c:
        r = c.post(path, json=body)
    try:
        data = r.json()
    except ValueError:
        data = None
    return r.status_code, data


def _panels(body) -> set[str]:
    return {p["key"] for p in body["panels"]}


# --- the list of hosts ---------------------------------------------------------------------

def test_the_three_hosts_and_their_pages_and_gates():
    assert {k: (h.page, h.teams_setting) for k, h in hosts.HOSTS.items()} == {
        "mentoradmin": ("feedback", "mentor_admin_allowed_teams_list"),
        "ops": ("feedback", "ops_allowed_teams_list"),
        "ambassador-review": ("ambassador", "ambassador_review_teams_list"),
    }
    for h in hosts.HOSTS.values():
        assert get_page(h.page) is not None
        assert hasattr(Settings, h.teams_setting)


def test_the_switch_is_off_by_default():
    assert Settings.model_fields["hosted_figures"].default is False
    from core.settings_registry import BY_KEY

    assert BY_KEY["hosted_figures"].kind == "bool"


# --- each host serves its own page to its own team ------------------------------------------

@pytest.mark.parametrize("host,page,user,expected", [
    ("mentoradmin", "feedback", MENTOR_ADMIN, FEEDBACK_PANELS - {"by_event"}),
    ("ops", "feedback", MARKETING, FEEDBACK_PANELS - {"by_mentor"}),
    ("ambassador-review", "ambassador", PROGRAM, AMBASSADOR_PANELS),
], ids=["mentoradmin", "ops", "ambassador-review"])
def test_the_hosts_team_gets_the_page_and_analytics_still_refuses_them(
        monkeypatch, host, page, user, expected):
    status, body = _get(monkeypatch, user, f"/analytics/api/hosted/{host}/{page}")
    assert status == 200, body
    assert _panels(body) == expected
    assert body["page"]["key"] == page
    assert body["host"]["key"] == host
    assert body["upgrade"] is True
    # The Analytics application is unchanged for them (ruling C, 12-13-26).
    status, refusal = _get(monkeypatch, user, f"/analytics/api/pages/{page}")
    assert status == 403 and ANALYTICS_TEAM in refusal["detail"]
    status, _ = _get(monkeypatch, user, "/analytics/api/session")
    assert status == 403


def test_refresh_answers_as_the_page_does(monkeypatch):
    status, body = _post(monkeypatch, MENTOR_ADMIN, "/analytics/api/hosted/mentoradmin/feedback/refresh",
                         None)
    assert status == 200 and "by_mentor" in _panels(body)
    status, _ = _post(monkeypatch, OUTSIDER, "/analytics/api/hosted/mentoradmin/feedback/refresh", None)
    assert status == 403


def test_a_range_is_honoured(monkeypatch):
    status, body = _get(monkeypatch, MARKETING, "/analytics/api/hosted/ops/feedback?range=last30d")
    assert status == 200 and body["timeRange"]["key"] == "last30d"


@pytest.mark.parametrize("host,page,team", [
    ("mentoradmin", "feedback", MENTOR_ADMIN_TEAM),
    ("ops", "feedback", MARKETING_TEAM),
    ("ambassador-review", "ambassador", PROGRAM_TEAM),
])
def test_a_member_outside_the_hosts_team_is_refused_naming_the_team(monkeypatch, host, page, team):
    for user in (OUTSIDER, ANALYTICS):
        status, body = _get(monkeypatch, user, f"/analytics/api/hosted/{host}/{page}")
        assert status == 403
        assert f"the {team}" in body["detail"]
        assert hosts.HOSTS[host].app in body["detail"]


def test_an_administrator_passes_every_host(monkeypatch):
    admin = _user(admin=True)
    status, body = _get(monkeypatch, admin, "/analytics/api/hosted/ops/feedback")
    assert status == 200 and _panels(body) == FEEDBACK_PANELS


def test_the_hosts_team_comes_from_its_setting(monkeypatch):
    status, _ = _get(monkeypatch, PROGRAM, "/analytics/api/hosted/mentoradmin/feedback",
                     MENTOR_ADMIN_ALLOWED_TEAMS=PROGRAM_TEAM)
    assert status == 200


@pytest.mark.parametrize("path", [
    "/analytics/api/hosted/mentoradmin/ambassador",
    "/analytics/api/hosted/ops/ambassador",
    "/analytics/api/hosted/ambassador-review/feedback",
    "/analytics/api/hosted/mentoradmin/dashboard",
    "/analytics/api/hosted/analytics/feedback",
    "/analytics/api/hosted/nobody/feedback",
    "/analytics/api/hosted/mentoradmin/no-such-page",
])
def test_each_host_serves_only_its_declared_page(monkeypatch, path):
    admin = _user(admin=True)
    status, body = _get(monkeypatch, admin, path)
    assert (status, body["detail"]) == (404, "Analytics page not found.")


def test_a_page_whose_own_switch_is_off_answers_404(monkeypatch):
    status, body = _get(monkeypatch, MENTOR_ADMIN, "/analytics/api/hosted/mentoradmin/feedback",
                        FEEDBACK_SURVEYS="false")
    assert (status, body["detail"]) == (404, "Analytics page not found.")
    status, _ = _get(monkeypatch, PROGRAM, "/analytics/api/hosted/ambassador-review/ambassador",
                     AMBASSADOR_PROGRAM="false")
    assert status == 404


def test_unauthenticated_is_401(monkeypatch):
    status, _ = _get(monkeypatch, None, "/analytics/api/hosted/mentoradmin/feedback")
    assert status == 401


# --- the drill-down and the two downloads ---------------------------------------------------

DRILL = "/analytics/api/drill"
EXPORT_PANEL = "/analytics/api/export/panel"
EXPORT_DRILL = "/analytics/api/export/drill"


@pytest.mark.parametrize("path", [DRILL, EXPORT_PANEL, EXPORT_DRILL])
def test_the_drill_down_and_downloads_are_gated_by_the_host(monkeypatch, path):
    body = {"page": "feedback", "panel": "responses", "host": "ops"}
    status, data = _post(monkeypatch, OUTSIDER, path, body)
    assert status == 403 and MARKETING_TEAM in data["detail"]
    # The Analytics team is not the host's team: the host gate, not
    # Analytics', decides.
    status, _ = _post(monkeypatch, ANALYTICS, path, body)
    assert status == 403
    # The host's team passes the gate. This test system has no CRM, so the
    # list's download says so (422); the drill-down and the panel's download
    # answer.
    status, _ = _post(monkeypatch, MARKETING, path, body)
    assert status == (422 if path == EXPORT_DRILL else 200)


def test_a_drill_down_from_the_host_answers_the_hosts_team(monkeypatch):
    status, data = _post(monkeypatch, MARKETING, DRILL,
                         {"page": "feedback", "panel": "responses", "host": "ops"})
    assert status == 200 and "available" in data
    # Without the host the click is the Analytics application's, and refused.
    status, _ = _post(monkeypatch, MARKETING, DRILL, {"page": "feedback", "panel": "responses"})
    assert status == 403


@pytest.mark.parametrize("path", [DRILL, EXPORT_PANEL, EXPORT_DRILL])
@pytest.mark.parametrize("host,user,panel", [
    ("ops", MARKETING, "by_mentor"),
    ("mentoradmin", MENTOR_ADMIN, "by_event"),
], ids=["ops-by-mentor", "mentoradmin-by-event"])
def test_a_panel_left_out_of_the_hosted_copy_is_refused(monkeypatch, path, host, user, panel):
    status, data = _post(monkeypatch, user, path, {"page": "feedback", "panel": panel, "host": host})
    assert (status, data["detail"]) == (404, "That panel is not on this page.")


def test_a_host_cannot_open_another_page_by_drill(monkeypatch):
    status, data = _post(monkeypatch, MARKETING, DRILL,
                         {"page": "ambassador", "panel": "active", "host": "ops"})
    assert (status, data["detail"]) == (404, "Analytics page not found.")


# --- the switch ------------------------------------------------------------------------------

@pytest.mark.parametrize("method,path,body", [
    ("get", "/analytics/api/hosted/mentoradmin/feedback", None),
    ("post", "/analytics/api/hosted/mentoradmin/feedback/refresh", None),
    ("post", DRILL, {"page": "feedback", "panel": "responses", "host": "mentoradmin"}),
    ("post", EXPORT_PANEL, {"page": "feedback", "panel": "responses", "host": "mentoradmin"}),
    ("post", EXPORT_DRILL, {"page": "feedback", "panel": "responses", "host": "mentoradmin"}),
])
def test_the_switch_off_gives_404_everywhere(monkeypatch, method, path, body):
    admin = _user(admin=True)
    if method == "get":
        status, data = _get(monkeypatch, admin, path, HOSTED_FIGURES="false")
    else:
        status, data = _post(monkeypatch, admin, path, body, HOSTED_FIGURES="false")
    assert status == 404


def test_the_switch_off_leaves_the_analytics_application_as_it_was(monkeypatch):
    status, body = _get(monkeypatch, ANALYTICS, "/analytics/api/pages/feedback", HOSTED_FIGURES="false")
    assert status == 200 and _panels(body) == FEEDBACK_PANELS


# --- the shared script -----------------------------------------------------------------------

def test_the_shared_script_sends_the_host_and_never_disables_a_button():
    js = (ROOT / "frontend" / "shared" / "hosted-page.js").read_text()
    assert "/analytics/api/hosted/" in js
    assert "host: opts.host" in js
    assert "CBMDrill.handler(" in js and "CBMDrill.panelMenu(" in js
    assert "CBMCharts.renderPanel(" in js
    assert ".disabled" not in js and "\"disabled\"" not in js
    assert "alert(" not in js and "confirm(" not in js
    css = (ROOT / "frontend" / "shared" / "hosted-page.css").read_text()
    assert "max-width" not in css


def test_the_hosted_panels_pack_with_no_hole_at_any_width():
    """The panels wrap as a row, so a panel left alone grows to the full width
    (topic 124: at 700 pixels the six-column grid left half of each span-4
    panel's row empty, and a hosted copy that leaves a panel out left half a
    row empty at every width)."""
    # Since #133 the packing is charts.css's own, for every page with panels.
    css = (ROOT / "frontend" / "shared" / "charts.css").read_text()
    assert ".an__grid { display: flex; flex-wrap: wrap;" in css
    assert "box-sizing: border-box; flex: 1 1 calc(var(--span, 4) * (100% + 1rem) / 12" in css
    assert "@media (width <= 900px)" in css and "@media (width <= 560px)" in css
    assert ".an-panel:has(table) { flex-basis: 100%; }" in css
    js = (ROOT / "frontend" / "shared" / "hosted-page.js").read_text()
    assert 'el("div", "an__grid hp__grid")' in js
    assert 'art.style.setProperty("--span", span)' in js


def test_the_drill_script_sends_the_host_with_each_request():
    """The drill-down, its list download and the panel download each carry
    the host, so the server gates the click by the host's team."""
    js = (ROOT / "frontend" / "shared" / "analytics-drill.js").read_text()
    # The drill-down's request (``req``, which the list download reuses) and
    # the panel download's body.
    assert js.count("host: base.host || null") == 2
    assert 'download("/export/drill", Object.assign({}, req' in js
