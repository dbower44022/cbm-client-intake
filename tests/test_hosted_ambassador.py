"""Program figures in Ambassador Review (topic 124, task 6; Doug's rulings
AA2 and AA4, 12-19-26; ``prds/124-analytics-access-plan.md``).

- the button is declared among the review list toolbar's page actions, and is
  left out while ``HOSTED_FIGURES`` is off;
- the page loads ``busy.js`` first, then ``textsize.js``, the scripts the
  shared header needs, ``charts.js``, ``analytics-drill.js`` and
  ``hosted-page.js``, and mounts the ``ambassador-review`` host's Ambassador
  Program page;
- Back names the review list and returns to it;
- the page served from the ambassador-review host holds all eleven panels; a
  member outside the program's review team is refused with the team named.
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
    AMBASSADOR_PANELS,
    MARKETING,
    MENTOR_ADMIN,
    PROGRAM,
    PROGRAM_TEAM,
    _get,
    _panels,
    _setup,
)

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "ambassador" / "frontend" / "review"
INDEX = (FRONT / "index.html").read_text(encoding="utf-8")
FIGURES = (FRONT / "figures.html").read_text(encoding="utf-8")
REVIEW_JS = (FRONT / "review.js").read_text(encoding="utf-8")
HOST = "/analytics/api/hosted/ambassador-review/ambassador"


# --- the button on the review list's toolbar ------------------------------------------------

def _review_actions() -> str:
    m = re.search(r'<div class="amr__baractions" id="reviewActions">(.*?)</div>', INDEX, re.S)
    assert m, "the review list's page actions are declared in #reviewActions"
    return m.group(1)


def test_the_button_is_among_the_review_lists_page_actions():
    actions = _review_actions()
    m = re.search(r'<button[^>]*id="figuresBtn"[^>]*>([^<]*)</button>', actions)
    assert m, "Program figures is one of the review toolbar's page actions"
    assert m.group(1).strip() == "Program figures"
    tag = m.group(0)
    # Left out by design while switched off (UI-8), never disabled.
    assert " hidden" in tag and "disabled" not in tag
    # The same look as the toolbar's other action, Refresh (UI-20).
    assert 'class="cbm-action--second"' in tag
    # The review list hands #reviewActions to the shared toolbar (UI-31).
    assert re.search(r'actions:\s*\$\("reviewActions"\)', REVIEW_JS)


def test_the_button_follows_the_switch():
    assert '$("figuresBtn").hidden = !s.hostedFigures' in REVIEW_JS
    assert 'location.href = "/ambassador/review/figures.html"' in REVIEW_JS
    assert "disabled" not in re.search(r"function openFigures\(\)[\s\S]*?\n  }\n", REVIEW_JS).group(0)


_USER = {"userId": "u1", "userName": "rev", "name": "Rae Reviewer", "token": "t",
         "teams": [PROGRAM_TEAM]}


def _session(monkeypatch, **env) -> dict:
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("AMBASSADOR_PROGRAM", "true")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("ambassador.router.current_user", lambda r: _USER)
    with TestClient(create_app([info_request.SPEC])) as c:
        return c.get("/ambassador/api/session").json()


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
    # The shared header is drawn over a staff page from its own header.
    assert '<meta name="cbm-org" content="{{org}}" />' in FIGURES
    assert re.search(r'<header class="am__header">[\s\S]*<h1>Ambassador Review</h1>', FIGURES)


def test_the_page_mounts_the_ambassador_review_hosts_program_page():
    assert re.search(r'CBMHostedPage\.mount\(document\.getElementById\("hostedPage"\),\s*'
                     r'\{\s*host:\s*"ambassador-review",\s*page:\s*"ambassador"\s*\}', FIGURES)
    assert "<title>Program figures · Ambassador Review · {{org}}</title>" in FIGURES


def test_back_names_the_review_list_and_returns_to_it():
    m = re.search(r'<button[^>]*id="figuresBackBtn"[^>]*>([^<]*)</button>', FIGURES)
    assert m and m.group(1).strip() == "← Back to the review list"
    assert 'var LIST = "/ambassador/review/"' in FIGURES and "history.back()" in FIGURES
    # The list restores its search and scroll on the one return.
    assert "restoreList();" in REVIEW_JS and "ambassador.reviewReturn" in REVIEW_JS


def test_no_button_on_the_page_is_disabled():
    assert "disabled" not in FIGURES


def test_the_page_is_served_under_ambassador_review(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("AMBASSADOR_PROGRAM", "true")
    get_settings.cache_clear()
    with TestClient(create_app([info_request.SPEC])) as c:
        r = c.get("/ambassador/review/figures.html")
    assert r.status_code == 200
    assert "{{org}}" not in r.text and "/shared/hosted-page.js" in r.text


# --- what the program's review team is sent -------------------------------------------------

def test_all_eleven_panels_reach_the_review_team(monkeypatch):
    status, body = _get(monkeypatch, PROGRAM, HOST)
    assert status == 200, body
    assert _panels(body) == AMBASSADOR_PANELS
    assert len(body["panels"]) == 11
    assert body["host"]["title"] == "Program figures" and body["host"]["app"] == "Ambassador Review"


@pytest.mark.parametrize("user", [MARKETING, MENTOR_ADMIN], ids=["marketing", "mentoradmin"])
def test_a_member_outside_the_team_is_refused_with_the_team_named(monkeypatch, user):
    status, body = _get(monkeypatch, user, HOST)
    assert status == 403 and PROGRAM_TEAM in body["detail"]


def test_switched_off_the_page_answers_as_an_unknown_page(monkeypatch):
    status, body = _get(monkeypatch, PROGRAM, HOST, HOSTED_FIGURES="false")
    assert status == 404 and body["detail"] == "Analytics page not found."


def test_the_program_switched_off_answers_as_an_unknown_page(monkeypatch):
    status, body = _get(monkeypatch, PROGRAM, HOST, AMBASSADOR_PROGRAM="false")
    assert status == 404
