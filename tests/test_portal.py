"""Portal: the authenticated home page + single sign-on session (/api/portal)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from forms import info_request, volunteer


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _app(monkeypatch, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    # ASSIGN_ALLOWED_TEAMS deliberately NOT set: the default must be the real
    # team name ("Client Administration Team") so unset deploys still gate
    # correctly (it used to default empty, hiding the tool from team members).
    # TestClient talks plain HTTP; a Secure cookie would never be replayed.
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    return create_app([info_request.SPEC, volunteer.SPEC])


def _fake_login(monkeypatch, user, refreshed=None):
    async def fake_auth(settings, username, password, *, gate=True, **kwargs):
        assert gate is False  # the portal must sign in ungated
        return user

    async def fake_refresh(settings, session_user):
        # default: membership unchanged since login (pass-through)
        return dict(session_user, **(refreshed or {}))

    monkeypatch.setattr("portal.router.authenticate", fake_auth)
    monkeypatch.setattr("portal.router.refresh_membership", fake_refresh)


def _user(**overrides):
    base = {"userId": "u1", "userName": "jdoe", "name": "Jane Doe", "token": "tok",
            "isAdmin": False, "teams": [], "roles": []}
    base.update(overrides)
    return base


# --- the root page swap ------------------------------------------------------

def test_root_serves_portal_when_staff_stack_on(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        r = c.get("/")
    assert r.status_code == 200
    assert "Sign in" in r.text
    assert "portal/app.js" in r.text
    assert r.headers["cache-control"] == "no-store"
    # The public form list is NOT on the page (login only).
    assert "/volunteer/" not in r.text


def test_root_serves_public_index_without_session_secret(monkeypatch):
    monkeypatch.delenv("SESSION_SECRET", raising=False)
    get_settings.cache_clear()
    with TestClient(create_app([info_request.SPEC, volunteer.SPEC])) as c:
        r = c.get("/")
    assert "CBM Intake Forms" in r.text
    assert "/volunteer/" in r.text  # dev app keeps the public index


# --- login + session ---------------------------------------------------------

def test_login_returns_entitlements_and_sets_session(monkeypatch):
    _fake_login(monkeypatch, _user(teams=["Client Administration Team"]))
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/api/portal/login", json={"username": "jdoe", "password": "pw"})
        assert r.status_code == 200
        data = r.json()
        # the session now works without re-login
        s = c.get("/api/portal/session")
        assert s.status_code == 200 and s.json() == data
    assert data["user"] == {"userName": "jdoe", "name": "Jane Doe", "isAdmin": False}
    assert data["apps"] == [
        {"title": "Client Administration", "url": "/assignments/", "target": "cbm-assignments"}
    ]
    assert data["directories"] == []  # not on the workspace (Mentor) team
    assert "crmUrl" not in data  # no link to the CRM for anyone (Doug, 12-08-26)
    assert {f["url"] for f in data["forms"]} == {"/info-request/", "/volunteer/"}


def test_session_requires_login(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        assert c.get("/api/portal/session").status_code == 401


def test_logout_clears_session(monkeypatch):
    _fake_login(monkeypatch, _user(isAdmin=True))
    with TestClient(_app(monkeypatch)) as c:
        c.post("/api/portal/login", json={"username": "a", "password": "b"})
        assert c.get("/api/portal/session").status_code == 200
        c.post("/api/portal/logout")
        assert c.get("/api/portal/session").status_code == 401


# --- entitlements ------------------------------------------------------------

def _login_payload(monkeypatch, user):
    _fake_login(monkeypatch, user)
    with TestClient(_app(monkeypatch)) as c:
        return c.post("/api/portal/login", json={"username": "x", "password": "y"}).json()


def test_mentor_team_sees_crm_forms_and_mentor_sessions(monkeypatch):
    # Mentor Team gates the CRM link, the public forms, AND the Client
    # Management tool — the retitled /mentorsessions app
    # (SESSION_MENTOR_ALLOWED_TEAMS defaults to Mentor Team).
    data = _login_payload(monkeypatch, _user(teams=["Mentor Team"]))
    assert data["apps"] == [
        {"title": "My Mentor Profile", "url": "/mentorprofile/", "target": "cbm-mentorprofile"},
        {"title": "Client Management", "url": "/mentorsessions/", "target": "cbm-mentorsessions"},
    ]
    # Mentor Team is the default workspace team, so the directories show too.
    assert [d["url"] for d in data["directories"]] == [
        "/directory/companies/", "/directory/contacts/",
        "/directory/mentors/", "/directory/partners/",
    ]
    assert "crmUrl" not in data  # not even for the Mentor Team (Doug, 12-08-26)
    assert len(data["forms"]) == 2


def test_no_team_user_sees_only_public_forms(monkeypatch):
    data = _login_payload(monkeypatch, _user())
    assert data["apps"] == [] and "crmUrl" not in data
    assert len(data["forms"]) == 2


def test_docs_link_for_every_signed_in_user(monkeypatch):
    # The documentation site shows regardless of teams (the guides cover all
    # the apps); an empty DOCS_SITE_URL hides it.
    data = _login_payload(monkeypatch, _user())
    assert data["docsUrl"] == "https://docs.clevelandbusinessmentors.org"

    _fake_login(monkeypatch, _user())
    with TestClient(_app(monkeypatch, DOCS_SITE_URL="")) as c:
        data = c.post("/api/portal/login", json={"username": "x", "password": "y"}).json()
    assert data["docsUrl"] is None


def test_each_admin_team_maps_to_its_app(monkeypatch):
    data = _login_payload(monkeypatch, _user(teams=["Mentor Administration Team"]))
    assert data["apps"] == [
        {"title": "Mentor Administration", "url": "/mentoradmin/", "target": "cbm-mentoradmin"}
    ]
    data = _login_payload(monkeypatch, _user(teams=["Marketing Admin Team"]))
    assert data["apps"] == [{"title": "Submission Admin", "url": "/ops/", "target": "cbm-ops"}]


def test_admin_sees_everything(monkeypatch):
    data = _login_payload(monkeypatch, _user(isAdmin=True))
    assert [a["url"] for a in data["apps"]] == [
        "/assignments/", "/mentoradmin/", "/ops/", "/mentorprofile/",
        "/mentorsessions/", "/partnersessions/", "/sponsorsessions/",
    ]
    assert "crmUrl" not in data  # administrators too (Doug, 12-08-26, option A)


def test_multiple_teams_union(monkeypatch):
    data = _login_payload(
        monkeypatch,
        _user(teams=["Client Administration Team", "Marketing Admin Team", "Mentor Team"]),
    )
    assert [a["url"] for a in data["apps"]] == [
        "/assignments/", "/ops/", "/mentorprofile/", "/mentorsessions/",
    ]
    assert "crmUrl" not in data


def test_session_picks_up_new_team_memberships(monkeypatch):
    """Teams granted in the CRM AFTER login show on the next portal visit — the
    session restore re-reads membership from the CRM instead of trusting the
    teams cached in the cookie at login time."""
    _fake_login(
        monkeypatch, _user(teams=["Mentor Administration Team"]),
        refreshed={"teams": ["Mentor Administration Team", "Client Administration Team"]},
    )
    with TestClient(_app(monkeypatch)) as c:
        login = c.post("/api/portal/login", json={"username": "x", "password": "y"}).json()
        assert [a["url"] for a in login["apps"]] == ["/mentoradmin/"]
        data = c.get("/api/portal/session").json()
        assert [a["url"] for a in data["apps"]] == ["/assignments/", "/mentoradmin/"]


def test_session_expired_token_clears_session(monkeypatch):
    """A dead CRM token on session restore signs the user out (401 + cleared
    session) instead of serving stale entitlements."""
    from assignments.auth import AuthError

    _fake_login(monkeypatch, _user())

    async def expired(settings, session_user):
        raise AuthError("Your session has expired — please sign in again.")

    with TestClient(_app(monkeypatch)) as c:
        c.post("/api/portal/login", json={"username": "x", "password": "y"})
        monkeypatch.setattr("portal.router.refresh_membership", expired)
        r = c.get("/api/portal/session")
        assert r.status_code == 401 and "expired" in r.json()["detail"].lower()
        # the session was cleared — the next restore is plain unauthenticated
        assert c.get("/api/portal/session").status_code == 401


# --- forgot password ----------------------------------------------------------

def _fake_reset_response(monkeypatch, status=200, reason=""):
    """Stub the CRM's User/passwordChangeRequest endpoint; returns the calls."""
    calls = []

    class FakeResp:
        status_code = status
        headers = {"X-Status-Reason": reason} if reason else {}
        text = ""

    async def fake_post(base_url, payload, timeout):
        calls.append((base_url, payload))
        return FakeResp()

    monkeypatch.setattr("assignments.auth._password_change_request", fake_post)
    return calls


def test_forgot_password_success_proxies_to_crm(monkeypatch):
    calls = _fake_reset_response(monkeypatch, status=200)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/api/portal/forgot-password",
                   json={"username": " jdoe ", "emailAddress": " j@x.org "})
    assert r.status_code == 200
    assert "reset email" in r.json()["message"]
    # exactly one CRM call, whitespace-trimmed values
    assert calls == [(get_settings().espo_base_url,
                      {"userName": "jdoe", "emailAddress": "j@x.org"})]


def test_forgot_password_not_found_is_a_readable_400(monkeypatch):
    _fake_reset_response(monkeypatch, status=404)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/api/portal/forgot-password",
                   json={"username": "nobody", "emailAddress": "n@x.org"})
    assert r.status_code == 400
    assert "No user with that username and email address" in r.json()["detail"]


def test_forgot_password_disabled_or_throttled(monkeypatch):
    _fake_reset_response(monkeypatch, status=403, reason="Disabled")
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/api/portal/forgot-password",
                   json={"username": "jdoe", "emailAddress": "j@x.org"})
    assert r.status_code == 400
    assert "already sent recently" in r.json()["detail"]


def test_forgot_password_crm_unreachable(monkeypatch):
    import httpx

    async def boom(base_url, payload, timeout):
        raise httpx.ConnectError("no route")

    monkeypatch.setattr("assignments.auth._password_change_request", boom)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/api/portal/forgot-password",
                   json={"username": "jdoe", "emailAddress": "j@x.org"})
    assert r.status_code == 400
    assert "could not be reached" in r.json()["detail"]


def test_forgot_password_needs_no_session(monkeypatch):
    """The endpoint is reachable logged-out (that's the point) but still
    validates its input."""
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/api/portal/forgot-password", json={"username": "", "emailAddress": ""})
    assert r.status_code == 422


def test_login_page_has_forgot_password_link(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        r = c.get("/")
    # Since v0.361.0 the portal draws the shared sign-in box, which carries
    # the link and the reset form.
    assert "/shared/signin.js" in r.text
    from pathlib import Path
    box = Path("frontend/shared/signin.js").read_text(encoding="utf-8")
    assert "Forgot your password?" in box and '"/forgot-password"' in box


# --- SSO: one portal login works in the staff apps ---------------------------

def test_portal_login_carries_into_staff_apps(monkeypatch):
    """The single portal sign-in is THE staff session: a Mentor-Admin-team user
    can call /mentoradmin/api directly, and gets a 403 (not a login prompt)
    from an app their teams don't include."""
    _fake_login(monkeypatch, _user(teams=["Mentor Administration Team"]))

    async def fake_list(client):
        return {"mentors": [], "metricsAvailable": True}

    monkeypatch.setattr("mentoradmin.router.assign_service.list_all_mentors", fake_list)
    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: object())
    with TestClient(_app(monkeypatch)) as c:
        c.post("/api/portal/login", json={"username": "x", "password": "y"})
        assert c.get("/mentoradmin/api/mentors").status_code == 200
        r = c.get("/assignments/api/engagements")
        assert r.status_code == 403
        assert "Client Administration Team" in r.json()["detail"]


# --- F5: the portal calendar switch and the member page ----------------------

def test_session_says_whether_the_events_rail_renders(monkeypatch):
    """`eventsCalendar` is what tells the home page to fetch the rail. It needs
    the switch AND the events feature (the endpoints ride on it)."""
    _fake_login(monkeypatch, _user())
    with TestClient(_app(monkeypatch)) as c:
        c.post("/api/portal/login", json={"username": "jdoe", "password": "x"})
        assert c.get("/api/portal/session").json()["eventsCalendar"] is False
    with TestClient(_app(monkeypatch, PORTAL_CALENDAR="true")) as c:
        c.post("/api/portal/login", json={"username": "jdoe", "password": "x"})
        assert c.get("/api/portal/session").json()["eventsCalendar"] is False  # events off
    with TestClient(_app(monkeypatch, PORTAL_CALENDAR="true", EVENTS_ENABLED="true")) as c:
        c.post("/api/portal/login", json={"username": "jdoe", "password": "x"})
        assert c.get("/api/portal/session").json()["eventsCalendar"] is True


def test_member_page_is_served_only_with_the_switch_on(monkeypatch):
    """/portal/events/{id} is a route ahead of the /portal static mount. Off,
    it 404s; on, it serves the branded page whose script does the gated read
    and sends a signed-out visitor to sign in."""
    with TestClient(_app(monkeypatch, EVENTS_ENABLED="true")) as c:
        assert c.get("/portal/events/abc123").status_code == 404
    with TestClient(_app(monkeypatch, PORTAL_CALENDAR="true", EVENTS_ENABLED="true",
                         ORGANIZATION_NAME="Lakeside Business Mentors")) as c:
        r = c.get("/portal/events/abc123")
    assert r.status_code == 200
    assert "Lakeside Business Mentors" in r.text
    assert "{{org}}" not in r.text
    assert "/shared/event-body.js" in r.text
    assert r.text.index("/shared/busy.js") < r.text.index("/portal/event.js")
    assert r.headers["cache-control"] == "no-store"


def test_home_page_carries_the_rail_and_the_strip():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    html = (root / "portal" / "frontend" / "index.html").read_text()
    for needle in ('id="eventsRail"', 'id="eventsStrip"', 'id="filterInternal"',
                   'id="filterPublic"', 'id="eventsFold"', 'class="portal__main"'):
        assert needle in html, needle
    css = (root / "portal" / "frontend" / "styles.css").read_text()
    # The width cap is gone (the no-width-caps ruling); the rail folds at 767px.
    assert "max-width: var(--cbm-container-narrow)" not in css
    assert "max-width: none" in css
    assert "@media (max-width: 767px)" in css
    js = (root / "portal" / "frontend" / "app.js").read_text()
    assert "/portal/events/" in js          # the sign-in deep-link rule
    assert "eventsCalendar" in js



def test_login_show_button_is_in_the_tab_order():
    """Doug 12-11-26 (page audit question 42, reversing his 2026-10-11 ruling):
    Tab reaches the Show button beside the password (UI-34); Enter in the
    password box still signs in."""
    import re
    from pathlib import Path
    # The portal draws the shared sign-in box (v0.361.0): its Show button.
    box = Path("frontend/shared/signin.js").read_text(encoding="utf-8")
    btn = re.search(r'var toggle = el\("button", \{[^}]*\}', box)
    assert btn and "tabindex" not in btn.group(0)
    html = Path("portal/frontend/index.html").read_text(encoding="utf-8")
    assert "/shared/signin.js" in html


def test_portal_sign_in_keeps_its_field_names():
    """A browser's saved password matches on the field names and ids: the
    shared box names them username and password, and the portal keeps its
    old ids (v0.361.0)."""
    from pathlib import Path
    box = Path("frontend/shared/signin.js").read_text(encoding="utf-8")
    assert '"username", "username")' in box and '"current-password", "password")' in box
    app = Path("portal/frontend/app.js").read_text(encoding="utf-8")
    assert 'ids: { username: "username", password: "password" }' in app
    assert "onSignedIn: function (data) { enter(data); }" in app
