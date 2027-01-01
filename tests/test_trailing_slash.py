"""Every application page answers without its final slash (#133).

``/users`` answered 404 where ``/users/`` answered the page: the single-segment
alias route in ``core/app.py`` caught it ahead of the mount's own redirect.
This test builds the app with every switch on, walks every mounted page
address without its slash, and fails on a 404, so a new application cannot
bring the fault back.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from starlette.routing import Mount

from core.config import Settings, get_settings

# Switches that are not features: left as they are.
_NOT_FEATURES = {"espo_dry_run", "central_only", "session_cookie_secure", "settings_overrides"}


@pytest.fixture
def full_app(monkeypatch):
    for name, field in Settings.model_fields.items():
        if field.annotation is bool and name not in _NOT_FEATURES:
            monkeypatch.setenv(name.upper(), "true")
    for key, value in {
        "SESSION_SECRET": "test-secret",
        "SESSION_COOKIE_SECURE": "false",
        "SETTINGS_OVERRIDES": "false",
        "ESPO_DRY_RUN": "false",
        "ESPO_BASE_URL": "http://crm.invalid",
        "ESPO_API_KEY": "k",
        "DATABASE_URL": "postgresql://u:p@127.0.0.1:1/db",
        # The practice mailbox exists only on a training system (#156).
        "PRACTICE_MAILBOX": "practice@training.example.org",
        "SANDBOX_ADDRESS_DOMAIN": "bma.test",
    }.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    try:
        from core.app import create_app
        from forms import ALL_SPECS

        # Resources has no page until the central system offers it (#158), and
        # this app has no database to read the connection from.
        async def offered(*_args, **_kw) -> bool:
            return True

        monkeypatch.setattr("resources.service.offered", offered)
        yield create_app(ALL_SPECS)
    finally:
        get_settings.cache_clear()


def _page_addresses(app) -> list[str]:
    """Every page address the app mounts, without its final slash."""
    found = set()
    for route in app.routes:
        path = getattr(route, "path", "")
        if isinstance(route, Mount):
            if getattr(route.app, "html", False):
                found.add(path)
        elif (
            path.endswith("/")
            and path != "/"
            and "{" not in path
            and "GET" in (getattr(route, "methods", None) or ())
        ):
            found.add(path.rstrip("/"))
    return sorted(found)


def test_the_walk_finds_the_applications(full_app):
    pages = _page_addresses(full_app)
    for expected in ("/users", "/servers", "/mysettings", "/assignments",
                     "/mentorsessions", "/webinars", "/client-intake"):
        assert expected in pages


def test_every_page_answers_without_its_final_slash(full_app):
    client = TestClient(full_app)
    failed = []
    for path in _page_addresses(full_app):
        resp = client.get(path, follow_redirects=False)
        if resp.status_code in (301, 302, 307, 308):
            location = resp.headers["location"]
            if not location.split("?")[0].endswith(path + "/"):
                failed.append(f"{path} -> {location}")
                continue
            resp = client.get(location)
        if resp.status_code == 404:
            failed.append(f"{path} -> 404")
    assert not failed, failed


def test_the_redirect_keeps_the_query_string(full_app):
    client = TestClient(full_app)
    for path in ("/users", "/mentoradmin", "/webinars", "/client-intake"):
        resp = client.get(f"{path}?next=%2Fops%2F&a=1", follow_redirects=False)
        assert resp.status_code == 307, path
        assert resp.headers["location"] == f"{path}/?next=%2Fops%2F&a=1", path


def test_unknown_and_asset_only_addresses_stay_404(full_app):
    client = TestClient(full_app)
    assert client.get("/nope", follow_redirects=False).status_code == 404
    # An asset-only folder has no page; it is not redirected.
    assert client.get("/shared", follow_redirects=False).status_code == 404


def test_api_routes_are_not_redirected(full_app):
    client = TestClient(full_app)
    resp = client.post("/api/portal/login", json={}, follow_redirects=False)
    assert resp.status_code not in (301, 302, 307, 308)
