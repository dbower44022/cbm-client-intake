"""SIGNIN_GUARD (v0.403.0): a page acts only as the person it was opened for.

Found 12-07-26: on the Association a tab opened for Joe Mentor showed "Your
CRM role can't view this" after another tab of the same browser signed in as
a different login. One browser holds one sign-in, so every open tab silently
became the new person. Now every staff answer names who it served, a page
sends that id back, and a request from a page opened for someone else is
refused before any work is done.
"""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import unquote

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from assignments import auth
from core import signin_guard
from core.app import create_app
from core.config import get_settings
from forms import info_request

ROOT = Path(__file__).resolve().parent.parent

_JOE = {"userId": "u-joe", "userName": "joe.mentor", "name": "Joe Mentor", "token": "t1",
        "isAdmin": False, "teams": ["Marketing Admin Team"], "roles": []}
_ADMIN = {"userId": "u-adm", "userName": "admin", "name": "Mentor Admin", "token": "t2",
          "isAdmin": True, "teams": [], "roles": []}


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _app(monkeypatch, on=True):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("MEMBERSHIP_REFRESH_SECONDS", "900")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    monkeypatch.setenv("SIGNIN_GUARD", "true" if on else "false")
    get_settings.cache_clear()
    app = create_app([info_request.SPEC])
    calls = []

    async def login_as(who: str, request: Request):
        auth.set_session(request, _JOE if who == "joe" else _ADMIN)
        return {"ok": True}

    async def logout(request: Request):
        auth.clear_session(request)
        return {"ok": True}

    async def work(request: Request):
        calls.append(request.method)
        return {"done": True}

    app.add_api_route("/testonly/api/login/{who}", login_as, methods=["POST"])
    app.add_api_route("/testonly/api/logout", logout, methods=["POST"])
    app.add_api_route("/testonly/api/work", work, methods=["GET", "POST"])
    return app, calls


def _signin(resp):
    raw = resp.headers.get(signin_guard.SIGNIN_HEADER)
    return json.loads(unquote(raw)) if raw else raw


def test_every_staff_answer_names_who_it_served(monkeypatch):
    app, _ = _app(monkeypatch)
    with TestClient(app) as c:
        c.post("/testonly/api/login/joe")
        r = c.get("/testonly/api/work")
    assert _signin(r) == {"id": "u-joe", "user": "joe.mentor", "name": "Joe Mentor"}
    assert signin_guard.CHANGED_HEADER not in r.headers


def test_a_matching_page_passes(monkeypatch):
    app, calls = _app(monkeypatch)
    with TestClient(app) as c:
        c.post("/testonly/api/login/joe")
        r = c.post("/testonly/api/work", headers={"X-CBM-As-User": "u-joe"})
    assert r.status_code == 200 and calls == ["POST"]


def test_a_page_opened_for_someone_else_is_refused_before_any_work(monkeypatch):
    app, calls = _app(monkeypatch)
    with TestClient(app) as c:
        c.post("/testonly/api/login/admin")      # another tab signed in as Admin
        r = c.post("/testonly/api/work", headers={"X-CBM-As-User": "u-joe"})
    assert r.status_code == 409
    body = r.json()
    assert body["reason"] == "signed_in_elsewhere"
    assert body["signedInAs"]["name"] == "Mentor Admin"
    assert body["openedFor"] == "u-joe"
    assert "Nothing was done" in body["detail"]
    assert calls == []                             # refused before the work ran
    assert _signin(r)["id"] == "u-adm"


def test_administrators_are_checked_too(monkeypatch):
    app, calls = _app(monkeypatch)
    with TestClient(app) as c:
        c.post("/testonly/api/login/joe")
        r = c.get("/testonly/api/work", headers={"X-CBM-As-User": "u-adm"})
    assert r.status_code == 409 and calls == []


def test_no_name_sent_passes_unchecked(monkeypatch):
    app, calls = _app(monkeypatch)
    with TestClient(app) as c:
        c.post("/testonly/api/login/admin")
        r = c.get("/testonly/api/work")
    assert r.status_code == 200 and calls == ["GET"]


def test_signed_out_passes_to_the_gate(monkeypatch):
    app, calls = _app(monkeypatch)
    with TestClient(app) as c:
        r = c.get("/testonly/api/work", headers={"X-CBM-As-User": "u-joe"})
    assert r.status_code == 200 and calls == ["GET"]
    assert signin_guard.SIGNIN_HEADER not in r.headers


def test_signing_in_or_out_is_never_refused_and_is_flagged(monkeypatch):
    app, _ = _app(monkeypatch)
    with TestClient(app) as c:
        c.post("/testonly/api/login/joe")
        r = c.post("/testonly/api/login/admin", headers={"X-CBM-As-User": "u-joe"})
        assert r.status_code == 200
        assert r.headers[signin_guard.CHANGED_HEADER] == "1"
        assert _signin(r)["id"] == "u-adm"
        r = c.post("/testonly/api/logout", headers={"X-CBM-As-User": "u-joe"})
        assert r.status_code == 200
        assert r.headers[signin_guard.CHANGED_HEADER] == "1"
        assert r.headers[signin_guard.SIGNIN_HEADER] == ""


def test_switch_off_does_nothing(monkeypatch):
    app, calls = _app(monkeypatch, on=False)
    with TestClient(app) as c:
        c.post("/testonly/api/login/admin")
        r = c.get("/testonly/api/work", headers={"X-CBM-As-User": "u-joe"})
    assert r.status_code == 200 and calls == ["GET"]
    assert signin_guard.SIGNIN_HEADER not in r.headers


def test_the_browser_side_is_wired():
    """busy.js sends the page's person and draws the pop-up; the sign-in box
    asks the other tabs before switching them."""
    busy = (ROOT / "frontend/shared/busy.js").read_text()
    for needle in ("X-CBM-As-User", "X-CBM-Signin", "X-CBM-Signin-Changed",
                   "signed_in_elsewhere", "cbm-signin", "CBMTextSize"):
        assert needle in busy, needle
    signin = (ROOT / "frontend/shared/signin.js").read_text()
    assert "CBMSigninGuard" in signin and "Sign in anyway" in signin


def test_the_cover_offers_close_this_tab():
    """Doug 12-11-26 (option A): the cover offers Close this tab, between
    Reload and Sign in again, on both of its versions. It closes the tab and
    brings the home page's tab forward, reloaded as the person signed in now;
    a tab the browser will not close becomes the home page, and the home
    page's own tab only reloads."""
    busy = (ROOT / "frontend/shared/busy.js").read_text()
    assert busy.count('button("Close this tab", false, closeTab)') == 2
    reload_at = busy.index('button("Reload as "')
    close_at = busy.index('button("Close this tab"')
    again_at = busy.index('button("Sign in again as "')
    assert reload_at < close_at < again_at
    body = busy[busy.index("var closeTab = function"):busy.index("var first;", busy.index("var closeTab"))]
    assert '"cbm-home"' in body and "window.close()" in body and 'location.href = "/"' in body
