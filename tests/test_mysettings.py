"""My settings, phase 1 (prds/member-settings-plan.md)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from assignments.auth import AuthError
from core.app import create_app
from core.config import Settings, get_settings
from core.settings_registry import SETTINGS
from forms import info_request

ROOT = Path(__file__).resolve().parent.parent

JOE = {"userId": "u-joe", "userName": "joe", "name": "Joe Mentor", "isAdmin": False,
       "teams": ["Mentor Team", "Analytics Admin Team"], "token": "t"}


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _app(monkeypatch, user, refresh=None, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("mysettings.router.current_user", lambda request, key=None: user)

    async def _refresh(settings, u):
        if refresh is not None:
            return refresh(u)
        return u

    monkeypatch.setattr("mysettings.router.refresh_membership", _refresh)
    return create_app([info_request.SPEC])


def test_off_until_the_switch(monkeypatch):
    with TestClient(_app(monkeypatch, JOE)) as c:
        assert c.get("/mysettings/api/me").status_code == 404
        assert c.get("/mysettings/").status_code == 404


def test_every_signed_in_member_may_open_it(monkeypatch):
    with TestClient(_app(monkeypatch, None, MEMBER_SETTINGS="true")) as c:
        assert c.get("/mysettings/api/me").status_code == 401
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, {**JOE, "teams": []}, MEMBER_SETTINGS="true")) as c:
        r = c.get("/mysettings/api/me")
        assert r.status_code == 200
        assert r.json()["access"]["teams"] == []
        page = c.get("/mysettings/")
        assert page.status_code == 200 and "My settings" in page.text
        assert "{{org}}" not in page.text


def test_the_read_carries_the_sections_and_my_access(monkeypatch):
    env = dict(MEMBER_SETTINGS="true", HOME_V2="true", CHAPTER_NEWS="true", NEWS_DIGEST="true",
               TRAINING_COURSES="true", ESPO_DRY_RUN="false",
               ESPO_BASE_URL="https://crm.example.org/", ESPO_API_KEY="k")
    with TestClient(_app(monkeypatch, JOE, **env)) as c:
        body = c.get("/mysettings/api/me").json()
    assert body["user"] == {"id": "u-joe", "name": "Joe Mentor", "userName": "joe", "isAdmin": False}
    # Teams sorted as a reader would, whatever order the CRM gave them in.
    assert body["access"]["teams"] == ["Analytics Admin Team", "Mentor Team"]
    titles = [a["title"] for a in body["access"]["apps"]]
    assert "Client Management" in titles and "My Mentor Profile" in titles
    assert "Mentor Administration" not in titles
    assert body["sections"]["homePage"] is True
    assert body["sections"]["newsDigest"] is True
    assert body["sections"]["trainingReminders"] is True
    assert body["crmPreferencesUrl"] == "https://crm.example.org/#Preferences/edit/u-joe"


def test_the_sections_follow_their_switches(monkeypatch):
    with TestClient(_app(monkeypatch, JOE, MEMBER_SETTINGS="true", CHAPTER_NEWS="true")) as c:
        body = c.get("/mysettings/api/me").json()
    # The digest needs both switches; a dry run has no CRM to link to.
    assert body["sections"] == {"preferencesSaved": False, "homePage": False,
                                "newsDigest": False, "trainingReminders": False}
    assert body["crmPreferencesUrl"] == ""


def test_my_access_reads_the_membership_fresh(monkeypatch):
    fresh = lambda u: {**u, "teams": ["Mentor Administration Team"]}  # noqa: E731
    with TestClient(_app(monkeypatch, JOE, refresh=fresh, MEMBER_SETTINGS="true")) as c:
        body = c.get("/mysettings/api/me").json()
    assert body["access"]["teams"] == ["Mentor Administration Team"]
    assert "Mentor Administration" in [a["title"] for a in body["access"]["apps"]]


def test_a_failed_refresh_falls_back_and_a_dead_sign_in_is_401(monkeypatch):
    def broken(u):
        raise RuntimeError("CRM down")

    with TestClient(_app(monkeypatch, JOE, refresh=broken, MEMBER_SETTINGS="true")) as c:
        assert c.get("/mysettings/api/me").json()["access"]["teams"] == [
            "Analytics Admin Team", "Mentor Team"]
    get_settings.cache_clear()

    def dead(u):
        raise AuthError("Your session has expired.")

    with TestClient(_app(monkeypatch, JOE, refresh=dead, MEMBER_SETTINGS="true")) as c:
        assert c.get("/mysettings/api/me").status_code == 401


def test_the_home_page_offers_the_link_only_while_on(monkeypatch):
    from portal import router as portal_router

    monkeypatch.setattr(portal_router, "_home_payload_v1", lambda *a, **k: {})
    for on in (False, True):
        monkeypatch.setenv("HOME_V2", "true")
        monkeypatch.setenv("MEMBER_SETTINGS", "true" if on else "false")
        get_settings.cache_clear()
        payload = portal_router._home_payload(JOE, None, get_settings())
        assert payload["home"]["memberSettings"] is on
    js = (ROOT / "portal/frontend/home.js").read_text()
    assert 'data.home.memberSettings' in js and '"/mysettings/"' in js
    # Text size leaves the menu while My settings is on (Doug, 12-03-26).
    assert "(data.home && data.home.memberSettings) ? null : textSizeControl()" in js


def test_the_setting_is_on_the_setup_page_and_off_by_default():
    assert Settings().member_settings is False
    assert "member_settings" in {getattr(x, "key", None) for x in SETTINGS}


def test_the_page_follows_the_conventions():
    html = (ROOT / "mysettings" / "frontend" / "index.html").read_text()
    scripts = [line.strip() for line in html.splitlines() if "<script src=" in line]
    assert scripts[:2] == ['<script src="/shared/busy.js"></script>',
                           '<script src="/shared/textsize.js"></script>']
    assert '<meta name="cbm-org" content="{{org}}" />' in html
    js = (ROOT / "mysettings" / "frontend" / "app.js").read_text()
    # Never disables a button; every save goes to the endpoint that owns it.
    assert ".disabled" not in js and "disabled =" not in js
    for owner in ("CBMTextSize.set", "news.digest", "home.sections", "/remind"):
        assert owner in js, owner
