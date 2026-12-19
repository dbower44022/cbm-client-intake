"""Feedback figures in Mentor Administration (topic 124, task 4; Doug's
rulings AA2, AA3 and AA4, 12-19-26; ``prds/124-analytics-access-plan.md``).

- the button is declared among the roster toolbar's page actions, and is left
  out while ``HOSTED_FIGURES`` (or feedback surveys) is off;
- the page loads ``busy.js`` first, then ``textsize.js``, the scripts the
  shared header needs, ``charts.js``, ``analytics-drill.js`` and
  ``hosted-page.js``, and mounts the ``mentoradmin`` host's Feedback page;
- Back names the roster and returns to it;
- the page served from the mentoradmin host holds seven panels: By mentor in,
  By event out; a member outside the Mentor Administration Team is refused.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from forms import info_request
from tests.test_hosted_pages import (  # noqa: F401 — _setup is the autouse fixture
    FEEDBACK_PANELS,
    MARKETING,
    MENTOR_ADMIN,
    _get,
    _panels,
    _setup,
)

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "mentoradmin" / "frontend"
INDEX = (FRONT / "index.html").read_text(encoding="utf-8")
FIGURES = (FRONT / "figures.html").read_text(encoding="utf-8")
APP_JS = (FRONT / "app.js").read_text(encoding="utf-8")


# --- the button on the roster's toolbar -----------------------------------------------------

def _roster_actions() -> str:
    m = re.search(r'<span class="ma__actions" id="rosterActions">(.*?)</span>', INDEX, re.S)
    assert m, "the roster's page actions are declared in #rosterActions"
    return m.group(1)


def test_the_button_is_among_the_rosters_page_actions():
    actions = _roster_actions()
    m = re.search(r"<button[^>]*id=\"figuresBtn\"[^>]*>([^<]*)</button>", actions)
    assert m, "Feedback figures is one of the roster toolbar's page actions"
    assert m.group(1).strip() == "Feedback figures"
    tag = m.group(0)
    # Left out by design while switched off (UI-8), never disabled.
    assert " hidden" in tag and "disabled" not in tag
    # The roster hands #rosterActions to the shared toolbar (UI-31).
    assert re.search(r'actions:\s*\$\("rosterActions"\)', APP_JS)


def test_the_button_follows_the_switch_and_the_feedback_switch():
    assert re.search(r"hostedFigures\s*=\s*!!user\.hostedFigures\s*&&\s*!!user\.feedbackEnabled", APP_JS)
    assert '$("figuresBtn").hidden = !hostedFigures' in APP_JS
    assert 'location.href = "/mentoradmin/figures.html"' in APP_JS
    assert "disabled" not in re.search(r"function openFigures\(\)[\s\S]*?\n  }\n", APP_JS).group(0)


_USER = {"userId": "u1", "userName": "boss", "name": "Mentor Boss", "isAdmin": True, "token": "tok"}


def _session(monkeypatch, **env) -> dict:
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("mentoradmin.router.current_user", lambda request, key=None: _USER)
    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: object())
    with TestClient(create_app([info_request.SPEC])) as c:
        return c.get("/mentoradmin/api/session").json()


@pytest.mark.parametrize("value", ["true", "false"])
def test_the_session_says_whether_the_switch_is_on(monkeypatch, value):
    assert _session(monkeypatch, HOSTED_FIGURES=value)["hostedFigures"] is (value == "true")


# --- the figures page -----------------------------------------------------------------------

def _scripts(html: str) -> list[str]:
    return re.findall(r'<script src="([^"]+)"', html)


def test_the_page_loads_the_shared_pieces_in_order():
    s = _scripts(FIGURES)
    assert s[0] == "/shared/busy.js" and s[1] == "/shared/textsize.js"   # UI-1, UI-2
    for need in ("/shared/charts.js", "/shared/analytics-drill.js", "/shared/hosted-page.js",
                 "/shared/gridbar.js", "/shared/grid.js", "/shared/dropmenu.js"):
        assert need in s, need
    assert s.index("/shared/charts.js") < s.index("/shared/analytics-drill.js") < s.index("/shared/hosted-page.js")
    for css in ("/shared/tokens.css", "/shared/charts.css", "/shared/hosted-page.css"):
        assert f'href="{css}"' in FIGURES, css
    # The shared header is drawn over a staff page (one that loads
    # textsize.js) from the page's own header and its <h1>.
    assert '<meta name="cbm-org" content="{{org}}" />' in FIGURES
    assert re.search(r'<header class="ma__header">[\s\S]*<h1>Mentor Administration</h1>', FIGURES)


def test_the_page_mounts_the_mentoradmin_hosts_feedback_page():
    assert re.search(r'CBMHostedPage\.mount\(document\.getElementById\("hostedPage"\),\s*\{\s*host:\s*"mentoradmin",\s*page:\s*"feedback"\s*\}', FIGURES)
    assert "<title>Feedback figures · Mentor Administration · {{org}}</title>" in FIGURES


def test_back_names_the_roster_and_returns_to_it():
    m = re.search(r'<button[^>]*id="figuresBackBtn"[^>]*>([^<]*)</button>', FIGURES)
    assert m and m.group(1).strip() == "← Back to Mentors"
    assert 'var ROSTER = "/mentoradmin/"' in FIGURES and "history.back()" in FIGURES
    # The roster restores its search and scroll on the one return.
    assert "restoreRoster();" in APP_JS and "mentoradmin.rosterReturn" in APP_JS


def test_no_button_on_the_page_is_disabled():
    assert "disabled" not in FIGURES


def test_the_page_is_served_under_mentor_administration(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    get_settings.cache_clear()
    with TestClient(create_app([info_request.SPEC])) as c:
        r = c.get("/mentoradmin/figures.html")
    assert r.status_code == 200
    assert "{{org}}" not in r.text and "/shared/hosted-page.js" in r.text


# --- what the Mentor Administration Team is sent --------------------------------------------

def test_seven_panels_with_by_mentor_and_without_by_event(monkeypatch):
    status, body = _get(monkeypatch, MENTOR_ADMIN, "/analytics/api/hosted/mentoradmin/feedback")
    assert status == 200, body
    assert _panels(body) == FEEDBACK_PANELS - {"by_event"}
    assert len(body["panels"]) == 7
    assert body["host"]["title"] == "Feedback figures" and body["host"]["app"] == "Mentor Administration"


def test_a_member_outside_the_team_is_refused_with_the_team_named(monkeypatch):
    status, body = _get(monkeypatch, MARKETING, "/analytics/api/hosted/mentoradmin/feedback")
    assert status == 403 and "Mentor Administration Team" in body["detail"]


def test_switched_off_the_page_answers_as_an_unknown_page(monkeypatch):
    status, body = _get(monkeypatch, MENTOR_ADMIN, "/analytics/api/hosted/mentoradmin/feedback",
                        HOSTED_FIGURES="false")
    assert status == 404 and body["detail"] == "Analytics page not found."
