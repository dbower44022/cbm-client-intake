"""Central services, phase 2 (prds/central-services-plan.md CS7, CS9, CS14):
the hand-off from a chapter's application, the people list and its roles, and
the first administrator."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from central import access, contract, service
from central import store as central_store
from core.app import create_app
from core.config import Settings, get_settings
from core.crypto import SecretCipher
from forms import info_request
from reporting import service as reporting
from reporting import store as link_store_mod
from tests.central_fakes import MemoryChapterStore, MemoryLinkStore, MemoryPeopleStore

ROOT = Path(__file__).resolve().parent.parent
KEY = SecretCipher.generate_key()
BASE = "https://testserver"
_ADMIN = {"userId": "a1", "userName": "admin", "name": "Admin", "isAdmin": True, "token": "t"}
DOUG = {"userId": "u-doug", "userName": "doug.bower", "name": "Doug Bower",
        "email": "doug.bower@example.org"}
MARK = {"userId": "u-mark", "userName": "mark.marketing", "name": "Mark Marketing",
        "email": "mark.marketing@example.org"}


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def _clear(monkeypatch):
    get_settings.cache_clear()

    async def _no_refresh(store, settings):
        return False

    monkeypatch.setattr("core.settings_store.refresh_into_config", _no_refresh)
    yield
    get_settings.cache_clear()
    central_store.use(None)
    central_store.use_people(None)
    link_store_mod.use(None)


class World:
    """One central system (an app with in-memory stores) and one enrolled chapter."""

    def __init__(self, monkeypatch, own=None):
        monkeypatch.setenv("SESSION_SECRET", "test-secret")
        monkeypatch.setenv("APP_BASE_URL", "https://central.example.org")
        monkeypatch.setenv("CENTRAL_SERVICES", "true")
        get_settings.cache_clear()
        self.own = own
        monkeypatch.setattr("central.router.current_user", lambda request, key=None: self.own)
        self.logged = []

        async def _log(**kw):
            self.logged.append(kw)
            return True

        monkeypatch.setattr("core.action_log.log_action", _log)
        self.chapters, self.people = MemoryChapterStore(), MemoryPeopleStore()
        central_store.use(self.chapters)
        central_store.use_people(self.people)
        self.app = create_app([info_request.SPEC])
        self.transport = httpx.ASGITransport(app=self.app)
        self.link = MemoryLinkStore()
        c = run(service.add_chapter(self.chapters, {"name": "Business Mentors Association",
                                                     "abbreviation": "BMA"}, "Ada"))
        self.chapter_id = c["id"]
        _, code, _ = run(service.issue_code(self.chapters, c["id"], "Ada"))
        state = run(reporting.run_once(self.settings(central_enrollment_code=code), self.link, None,
                                       transport=self.transport))
        assert state["ok"] is True, state

    def settings(self, **kw):
        base = dict(central_reporting=True, central_services_url="https://central.example.org",
                    app_encryption_key=KEY, database_url="postgresql://x/y", espo_dry_run=True)
        base.update(kw)
        return Settings(**base)

    def open_url(self, user):
        return run(reporting.open_central(self.settings(), self.link, user, transport=self.transport))

    def browser(self, user=None):
        """A browser that has clicked the tile as ``user``."""
        client = TestClient(self.app, base_url=BASE)
        if user is not None:
            url = self.open_url(user)
            assert url.startswith("https://central.example.org/central/handoff?ticket=")
            r = client.get(url.replace("https://central.example.org", ""), follow_redirects=False)
            assert r.status_code == 303 and r.headers["location"] == "/central/", r.text
        return client

    def bootstrap_grant(self, user, role="administrator"):
        own, self.own = self.own, _ADMIN
        admin = TestClient(self.app, base_url=BASE)
        r = admin.post(f"/central/api/people/{self.chapter_id}/{user['userId']}/grant", json={"role": role})
        self.own = own
        return r


# --- the hand-off ------------------------------------------------------------------------


def test_the_tile_opens_a_member_page_and_the_person_is_listed_by_internal_id(monkeypatch):
    w = World(monkeypatch)
    assert w.link.row["central_api_version"] == contract.API_VERSION == "1.1"
    assert reporting.can_open(w.settings(), w.link.row)
    client = w.browser(MARK)
    me = client.get("/central/api/session").json()
    assert me["name"] == "Mark Marketing" and me["chapterName"] == "Business Mentors Association"
    assert me["roleWords"] == ["Member"] and not me["isAdministrator"] and me["via"] == "chapter"
    for path in ("/central/api/chapters", "/central/api/people", f"/central/api/chapters/{w.chapter_id}"):
        r = client.get(path)
        assert r.status_code == 403 and "for central services administrators" in r.json()["detail"], path
    person = run(w.people.get(w.chapter_id, "u-mark"))
    assert person["user_name"] == "mark.marketing" and person["roles"] == []
    # A different account with the same user name is a different person (CS7).
    w.browser({**MARK, "userId": "u-mark-recreated"})
    assert len(run(w.people.list())) == 2


def test_a_forged_a_used_and_an_expired_ticket_are_refused_in_words(monkeypatch):
    w = World(monkeypatch)
    client = TestClient(w.app, base_url=BASE)
    r = client.get("/central/handoff?ticket=made-up", follow_redirects=False)
    assert r.status_code == 401 and "does not know this sign-in link" in r.text
    assert client.get("/central/handoff", follow_redirects=False).status_code == 400
    path = w.open_url(MARK).replace("https://central.example.org", "")
    assert client.get(path, follow_redirects=False).status_code == 303
    r = TestClient(w.app, base_url=BASE).get(path, follow_redirects=False)
    assert r.status_code == 401 and "already been used" in r.text
    # Expired: the ticket is a minute old.
    past = datetime.now(timezone.utc) - timedelta(seconds=access.TICKET_SECONDS + 5)
    answer = run(access.issue_ticket(w.people, run(w.chapters.get(w.chapter_id)), {"userId": "u1"},
                                     now=past))
    with pytest.raises(service.Refused, match="has expired"):
        run(access.redeem(w.chapters, w.people, answer["ticket"]))
    # A failed sign-in opens no session.
    assert TestClient(w.app, base_url=BASE).get("/central/api/session").status_code == 401


def test_a_suspended_revoked_or_departed_chapter_cannot_sign_anyone_in(monkeypatch):
    w = World(monkeypatch)
    client = w.browser(MARK)
    assert client.get("/central/api/session").status_code == 200
    # A ticket issued before the suspension is refused on arrival.
    path = w.open_url(DOUG).replace("https://central.example.org", "")
    run(service.set_status(w.chapters, w.chapter_id, "suspended", "Ada"))
    r = TestClient(w.app, base_url=BASE).get(path, follow_redirects=False)
    assert r.status_code == 403 and "is suspended" in r.text
    # An open session from that chapter is refused on its next request, and ends.
    r = client.get("/central/api/session")
    assert r.status_code == 403 and "is suspended" in r.json()["detail"]
    with pytest.raises(reporting.NotOpened, match="is suspended"):
        w.open_url(MARK)
    run(service.set_status(w.chapters, w.chapter_id, "restore", "Ada"))
    assert client.get("/central/api/session").status_code == 401  # the session was ended
    w.open_url(MARK)
    run(service.revoke(w.chapters, w.chapter_id, "Ada"))
    with pytest.raises(reporting.NotOpened, match="revoked this chapter's token"):
        w.open_url(MARK)
    run(service.set_status(w.chapters, w.chapter_id, "left", "Ada"))
    with pytest.raises(reporting.NotOpened, match="revoked"):
        w.open_url(MARK)


def test_the_central_session_ends_and_the_person_is_sent_back_to_their_chapter(monkeypatch):
    w = World(monkeypatch)
    client = w.browser(MARK)
    real = access._now
    monkeypatch.setattr(access, "_now", lambda: real() + timedelta(minutes=access.SESSION_MINUTES + 1))
    r = client.get("/central/api/session")
    assert r.status_code == 401 and "Open Central services again from your chapter" in r.json()["detail"]


# --- the chapter's side, and versions ------------------------------------------------------


def test_a_central_system_behind_the_chapter_leaves_the_tile_dark(monkeypatch):
    w = World(monkeypatch)
    assert not reporting.can_open(w.settings(), {**w.link.row, "central_api_version": "1.0"})
    assert not reporting.can_open(w.settings(), {**w.link.row, "central_api_version": ""})
    assert not reporting.can_open(w.settings(central_reporting=False), w.link.row)
    assert not reporting.can_open(w.settings(central_services_url="https://elsewhere.example.org"),
                                  w.link.row)
    assert contract.offers("1.1", "handoff") and contract.offers("1.4", "handoff")
    assert not contract.offers("1.0", "handoff") and not contract.offers("2.0", "handoff")
    old = httpx.MockTransport(lambda request: httpx.Response(404, json={"detail": "Not Found"}))
    with pytest.raises(reporting.NotOpened, match="runs an older version"):
        run(reporting.open_central(w.settings(), w.link, MARK, transport=old))


def test_a_chapter_ahead_is_served_and_a_bad_answer_never_redirects_elsewhere(monkeypatch):
    w = World(monkeypatch)
    token = SecretCipher(KEY).decrypt(w.link.row["token"])
    client = TestClient(w.app, base_url=BASE)
    r = client.post(contract.ENDPOINTS["handoff"]["path"],
                    json={"userId": "u9", "fromTheFuture": {"x": 1}},
                    headers={contract.HEADER_API: "1.9", "Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    for field in contract.ENDPOINTS["handoff"]["answers"]:
        assert field in r.json(), field
    r = client.post(contract.ENDPOINTS["handoff"]["path"], json={},
                    headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 400 and "names no person" in r.json()["detail"]
    r = client.post(contract.ENDPOINTS["handoff"]["path"], json={"userId": "u9"},
                    headers={"Authorization": "Bearer forged"})
    assert r.status_code == 401
    evil = httpx.MockTransport(lambda request: httpx.Response(200, json={"url": "https://evil.example/x"}))
    with pytest.raises(reporting.NotOpened, match="did not carry a sign-in link"):
        run(reporting.open_central(w.settings(), w.link, MARK, transport=evil))


def test_the_home_page_tile_and_the_open_route(monkeypatch):
    w = World(monkeypatch)
    link_store_mod.use(w.link)
    from portal.router import _central_tile

    assert run(_central_tile(w.settings()))["url"] == "/reporting/open"
    assert run(_central_tile(w.settings(central_reporting=False))) is None
    client = TestClient(w.app, base_url=BASE)
    r = client.get("/reporting/open", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/?next=")

    async def refused(settings, store, user, **kw):
        raise reporting.NotOpened("The central system refused this chapter's request: no.")

    monkeypatch.setattr("reporting.router.current_user", lambda request, key=None: MARK)

    async def alive(settings, user):
        return user

    monkeypatch.setattr("reporting.router.refresh_membership", alive)
    monkeypatch.setattr("reporting.router.set_session", lambda request, user: None)
    monkeypatch.setattr("reporting.service.open_central", refused)
    r = client.get("/reporting/open", follow_redirects=False)
    assert r.status_code == 409 and "refused this chapter&#x27;s request" in r.text and 'href="/"' in r.text

    from assignments.auth import AuthError

    async def dead(settings, user):
        raise AuthError("expired")

    monkeypatch.setattr("reporting.router.refresh_membership", dead)
    monkeypatch.setattr("reporting.router.clear_session", lambda request: None)
    r = client.get("/reporting/open", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/?next=")


# --- roles ---------------------------------------------------------------------------------


def test_the_first_administrator_and_role_changes_take_effect_on_the_next_request(monkeypatch):
    w = World(monkeypatch)
    doug = w.browser(DOUG)
    mark = w.browser(MARK)
    # While no administrator is listed, the deployment's own CRM administrator acts as one.
    assert w.bootstrap_grant(DOUG).status_code == 200
    assert doug.get("/central/api/chapters").status_code == 200
    assert doug.get("/central/api/people").json()["people"][0]["roleWords"] == ["Administrator"]
    # From then on, the own sign-in no longer opens the screens.
    w.own = _ADMIN
    r = TestClient(w.app, base_url=BASE).get("/central/api/session")
    assert r.status_code == 401
    w.own = None
    # Doug grants Mark administrator, then removes it: Mark's next request is refused.
    r = doug.post(f"/central/api/people/{w.chapter_id}/u-mark/grant", json={"role": "administrator"})
    assert r.status_code == 200
    assert mark.get("/central/api/chapters").status_code == 200
    r = doug.post(f"/central/api/people/{w.chapter_id}/u-mark/grant", json={"role": "administrator"})
    assert r.status_code == 409 and "already holds" in r.json()["detail"]
    assert doug.post(f"/central/api/people/{w.chapter_id}/u-mark/grant", json={"role": "committee"}).status_code == 200
    r = doug.post(f"/central/api/people/{w.chapter_id}/u-mark/remove", json={"role": "administrator"})
    assert r.status_code == 200 and r.json()["person"]["roleWords"] == ["Committee"]
    r = mark.get("/central/api/chapters")
    assert r.status_code == 403 and "for central services administrators" in r.json()["detail"]
    assert mark.get("/central/api/session").json()["roleWords"] == ["Committee"]
    # The last administrator's role cannot be removed.
    r = doug.post(f"/central/api/people/{w.chapter_id}/u-doug/remove", json={"role": "administrator"})
    assert r.status_code == 409 and "only administrator" in r.json()["detail"]
    r = doug.post(f"/central/api/people/{w.chapter_id}/u-mark/grant", json={"role": "owner"})
    assert r.status_code == 409 and "Choose a role" in r.json()["detail"]
    assert doug.post(f"/central/api/people/{w.chapter_id}/nobody/grant",
                     json={"role": "support"}).status_code == 404
    # Every change is recorded with from and to.
    changes = [e for e in w.logged if e["category"] == "People"]
    assert [e["action"] for e in changes] == ["Grant role", "Grant role", "Grant role", "Remove role"]
    assert changes[-1]["details"]["fields"] == {"roles": {"from": ["administrator", "committee"],
                                                          "to": ["committee"]}}
    assert changes[1]["actor_name"] == "Doug Bower (Business Mentors Association)"
    assert changes[-1]["details"]["userId"] == "u-mark"


def test_sign_out_ends_the_central_session(monkeypatch):
    w = World(monkeypatch)
    client = w.browser(MARK)
    assert client.post("/central/api/logout").status_code == 200
    assert client.get("/central/api/session").status_code == 401


def test_the_page_offers_the_people_tab_and_never_disables_a_button():
    html = (ROOT / "central" / "frontend" / "index.html").read_text()
    js = (ROOT / "central" / "frontend" / "app.js").read_text()
    for needed in ('id="tabPeople"', 'id="grantBtn"', 'id="memberView"', 'id="peopleGrid"'):
        assert needed in html, needed
    assert "Remove a role" in js and "CBMGrid.enhance($(\"peopleGrid\")" in js
    for banned in ("alert(", "confirm(", "prompt(", ".disabled", "vh;", "vw;"):
        assert banned not in js, banned
