"""The terms at sign-in against every route the application has (#177, D5).

With every switch on: whatever a stranger may use is never refused to a
signed-in person who owes the terms, and every staff request is. A file of
its own, because its application is built on settings of its own."""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from starlette.routing import Mount

from assignments import auth
from core import terms
from core.app import create_app
from core.config import Settings, get_settings
from forms import ALL_SPECS

USER = {"userId": "u-1", "userName": "maya.owes", "name": "Maya Osei", "token": "t", "isAdmin": False,
        "teams": ["Mentor Team"], "roles": []}

#: The staff applications. A refused route outside them is a new address that
#: nobody has looked at: public, it joins ``terms.LET_THROUGH``; staff, this.
STAFF = re.compile(
    r"^/(activity|ambassador|analytics|assignments|campaigns|email-templates|enrichment|events|mentoradmin"
    r"|mentorprofile|mentorsessions|myemail|mysettings|news|ops|partnersessions|practicemail|reporting|resources|servers"
    r"|setup|sponsorsessions|users)/api/|^/directory/(companies|contacts|mentors|partners)/api/"
    r"|^/api/(portal|courses|help)/|^/api/setup/mailing/|^/reporting/open$")
#: Staff routes that do not answer 401 to a stranger, because they look at
#: something else first: a switch that is off, or what was sent.
SAYS_SOMETHING_ELSE = {400, 404, 422}


@pytest.fixture(scope="module")
def everything():
    """The application with every switch on, its routes, and an owed session."""
    patch = pytest.MonkeyPatch()
    for name, info in Settings.model_fields.items():
        if info.annotation is bool:
            patch.setenv(name.upper(), "true")
    for name, value in {
        "ESPO_DRY_RUN": "false", "CENTRAL_ONLY": "false", "ASYNC_DELIVERY": "false", "SESSION_COOKIE_SECURE": "false",
        "SESSION_SECRET": "x", "SETUP_PEER_TOKEN": "x", "ESPO_BASE_URL": "http://127.0.0.1:1", "ESPO_API_KEY": "k",
        "ESPO_PROVISION_USERNAME": "a", "ESPO_PROVISION_PASSWORD": "b", "INTAKE_RATE_LIMIT": "0",
        "DATABASE_URL": "postgresql://u:p@127.0.0.1:1/x",
    }.items():
        patch.setenv(name, value)
    get_settings.cache_clear()
    terms._accepted_here.clear()
    app = create_app(ALL_SPECS)

    async def owe(request: Request):
        auth.set_session(request, {**USER, "terms": {"state": terms.OWED}})
    app.add_api_route("/testonly/login", owe, methods=["POST"])

    def walk(routes):
        for route in routes:
            if isinstance(route, Mount):
                continue
            if getattr(route, "methods", None):
                yield from ((m, route.path, route) for m in sorted(route.methods - {"HEAD"}))
            elif hasattr(route, "original_router"):
                yield from walk(route.original_router.routes)
            elif hasattr(route, "routes"):
                yield from walk(route.routes)
    found = [(m, p, re.sub(r"\{[^}]+\}", "x1", p), r) for m, p, r in walk(app.routes) if not p.startswith("/testonly")]
    assert len(found) > 900
    yield SimpleNamespace(app=app, routes=found)
    patch.undo()
    get_settings.cache_clear()


def _client(app):
    return TestClient(app, raise_server_exceptions=False, follow_redirects=False)


def _asked(client, method, path):
    return client.request(method, path, **({} if method == "GET" else {"json": {}}))


def test_every_route_is_either_let_through_or_a_staff_application_s(everything):
    """A new public address cannot be refused unnoticed."""
    unknown = sorted({p for _, p, path, _ in everything.routes
                      if not terms.lets_through(path) and not STAFF.match(path)})
    assert not unknown, ("say what these are: a public address joins core/terms.LET_THROUGH, "
                         f"a staff one this test's STAFF: {unknown}")


def test_everything_refused_needs_a_sign_in_anyway(everything):
    """No route a stranger can use is ever refused."""
    client, public = _client(everything.app), []
    for method, shown, path, _ in everything.routes:
        if terms.lets_through(path):
            continue
        status = _asked(client, method, path).status_code
        if status != 401 and status not in SAYS_SOMETHING_ELSE and path not in terms.STAFF_PAGES:
            public.append((status, method, shown))
    assert not public, f"a stranger may use these, so they must be let through: {public}"


def test_every_staff_route_is_refused_for_a_person_who_owes_the_terms(everything):
    client, passed = _client(everything.app), []
    client.post("/testonly/login")
    for method, shown, path, _ in everything.routes:
        if terms.lets_through(path) or path in terms.STAFF_PAGES:
            continue
        r = _asked(client, method, path)
        if r.status_code != 409 or r.json().get("reason") != terms.REASON:
            passed.append((r.status_code, method, shown))
    assert not passed


def test_every_let_through_route_answers_a_person_who_owes_the_terms(everything):
    """Sign-in, sign-out, password recovery, and every public form, survey,
    evaluation, event, webinar, recording, campaign link, health and central
    services route, by asking each one."""
    refused, asked = [], set()
    client = _client(everything.app)
    client.post("/testonly/login")
    for method, shown, path, _ in everything.routes:
        if not terms.lets_through(path):
            continue
        if path.rsplit("/", 1)[-1] in ("logout", "login"):    # may end the session this test holds
            own = _client(everything.app)
            own.post("/testonly/login")
        else:
            own = client
        r = _asked(own, method, path)
        asked.add(shown)
        if r.status_code == 409 and terms.REASON in r.text:
            refused.append((method, shown))
    assert not refused
    for known in ("/healthz", "/api/portal/login", "/api/portal/logout", "/api/portal/forgot-password",
                  "/api/passwords/{token}", "/api/client-intake/intake", "/api/volunteer/intake", "/api/member/intake",
                  "/api/partner/intake", "/api/sponsor/intake", "/api/info-request/intake", "/api/newsletter/intake",
                  "/api/survey/{token}", "/evaluation/{token}", "/api/events/{slug}/register", "/webinars/",
                  "/api/events/recordings", "/c/{token}", "/api/campaigns/public/{campaign_id}",
                  "/central/api/v1/reports", "/central/handoff", "/resources/public/", "/password/{token}"):
        assert known in asked, known


def test_a_slash_at_the_end_changes_nothing(everything):
    for _, _, path, _ in everything.routes:
        if path != "/":
            assert terms.lets_through(path) == terms.lets_through(path.rstrip("/") + "/"), path
    client = _client(everything.app)
    client.post("/testonly/login")
    for path in ("/api/volunteer/intake/", "/api/member/intake/", "/api/portal/terms/", "/api/portal/me/"):
        assert client.post(path, json={}).status_code != 409
    assert client.get("/mentoradmin/api/mentors/").status_code == 409
    assert client.get("/reporting/open/").headers["location"] == "/"


def test_every_line_of_the_list_is_needed(everything):
    paths = {path for _, _, path, _ in everything.routes}
    idle = [pattern for pattern, _ in terms.LET_THROUGH
            if not any(re.search(pattern, path) for path in paths)
            and pattern != r"^/api/portal/preferences/ui\.textSize$"]      # one value of an address with a name in it
    assert not idle
