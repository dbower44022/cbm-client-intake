"""One header, one menu and Help, phase 3 (UI_HEADER; prds/ui-standards-build-plan.md).

The switch injects the header (and the shared pop-up when UI_POPUPS is off);
GET /api/portal/me says who is signed in and renews the sign-in (UI-33); the
script keeps UI-30's menu order, opens Help with F1, folds the page's own
title away, and turns a 401 into a sign-in pop-up for staff pages only.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core import branding
from core.config import Settings, get_settings
from tests.test_home_v2 import _app, _login

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "frontend" / "shared" / "header.js").read_text()
PAGE = ('<html><head><script src="/shared/textsize.js"></script><link rel="stylesheet" href="/shared/tokens.css" /></head>'
        '<body><p>x</p></body></html>')


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_off_nothing_is_injected():
    out = branding.render_page(PAGE, Settings())
    assert "header.js" not in out


def test_on_alone_it_brings_the_pop_up_it_needs_without_the_bridge_class():
    out = branding.render_page(PAGE, Settings(ui_header=True))
    assert "/shared/header.js" in out and "/shared/dialog.js" in out
    assert "cbm-ui-header" in out and "cbm-ui-popups" not in out


def test_with_pop_ups_on_the_pop_up_is_loaded_once():
    out = branding.render_page(PAGE, Settings(ui_header=True, ui_popups=True))
    assert out.count("/shared/dialog.js") == 1


def test_the_switch_changes_the_brand_key():
    assert branding.brand_key(Settings()) != branding.brand_key(Settings(ui_header=True))


def test_me_needs_a_sign_in(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        assert c.get("/api/portal/me").status_code == 401


def test_me_says_who_is_signed_in_and_marks_a_training_sign_in(monkeypatch):
    with TestClient(_app(monkeypatch, TRAINING_SIGNINS="Mentor: jdoe / secret")) as c:
        _login(monkeypatch, c)
        d = c.get("/api/portal/me").json()
        assert d["name"] == "Jane Doe" and d["userName"] == "jdoe"
        assert set(d["links"]) == {"docs", "trainingCenter", "myProfile", "mySettings"}
        assert isinstance(d["training"], bool)


def test_me_answers_401_when_the_crm_sign_in_has_ended(monkeypatch):
    from assignments.auth import AuthError

    with TestClient(_app(monkeypatch)) as c:
        _login(monkeypatch, c)

        async def ended(settings, user):
            raise AuthError("Your session has expired — please sign in again.")

        monkeypatch.setattr("portal.router.refresh_membership", ended)
        assert c.get("/api/portal/me").status_code == 401


# --- the script keeps UI-30 and UI-33 --------------------------------------------

def test_the_menu_is_in_ui_30_order():
    fill = JS[JS.index("function fillMenu"):JS.index("// The application's own items")]
    order = [fill.index(s) for s in ('"cbm-hdr__who"', "opts.appItems", '"Help"', '"My Settings"', '"Sign Out"')]
    assert order == sorted(order)


def test_f1_opens_help():
    assert 'ev.key === "F1"' in JS and "help()" in JS


def test_only_staff_pages_get_the_header_or_the_sign_in_pop_up():
    assert 'script[src*="textsize.js"]' in JS
    assert "isStaffPage()" in JS[JS.index("window.fetch = function"):]


def test_the_sign_in_endpoints_never_trigger_the_pop_up():
    assert "login|forgot-password|logout" in JS


def test_the_idle_limit_is_eight_hours():
    assert "8 * 60 * 60 * 1000" in JS


def test_whats_new_is_valid_and_plain():
    rows = json.loads((ROOT / "frontend" / "shared" / "whats-new.json").read_text())
    assert rows and all({"date", "title", "text"} <= set(r) for r in rows)
    assert not any("!" in r["text"] for r in rows)


def test_text_is_never_parsed_as_html():
    assert "innerHTML" not in JS


def test_the_home_page_opens_applications_in_their_own_tab():
    """UI-30, Doug 12-10-26: the home page stays available."""
    app = (ROOT / "portal" / "frontend" / "app.js").read_text()
    assert "location.assign(url)" not in app and 'window.open(url, name || "_blank")' in app


def test_back_to_close_and_home_follow_ui_30():
    assert '"\\u2190 Back to " + prev.name' in JS
    assert "ENGAGEMENT = /^\\/(mentorsessions|partnersessions|sponsorsessions)\\/record\\//" in JS
    assert 'el("button", "cbm-hdr__back", "Close")' in JS
    assert 'var HOME_TAB = "cbm-home"' in JS and "goHome()" in JS
    assert "history.back()" in JS


def test_home_closes_the_application_tab():
    """Doug, 12-10-26: Home closes the app and makes the home tab active."""
    go = JS[JS.index("function goHome()"):JS.index("function readTrail()")]
    assert "window.opener" in go and "home.focus()" in go and "window.close()" in go


def test_a_signed_in_line_folds_wherever_the_page_draws_it():
    assert "function foldSignedInLines()" in JS and "foldSignedInLines();" in JS
