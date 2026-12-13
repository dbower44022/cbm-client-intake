"""Central services, phase 1 (prds/central-services-plan.md CS2 to CS6): the
chapter record, enrollment, the handshake, the administrator's screens and the
chapter's side."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from central import contract, service
from central import store as central_store
from core.app import create_app
from core.config import Settings, get_settings
from core.crypto import SecretCipher
from core.enrollment import digest
from forms import info_request
from reporting import service as reporting
from reporting import store as link_store_mod
from tests.central_fakes import (MemoryChapterStore, MemoryLinkStore, MemoryPeopleStore,
                                 MemorySettingsStore)

ROOT = Path(__file__).resolve().parent.parent
T0 = datetime(2026, 12, 12, 17, 0, tzinfo=timezone.utc)
KEY = SecretCipher.generate_key()
HDRS = {contract.HEADER_VERSION: "0.449.0", contract.HEADER_RELEASE: "v0.449.0",
        contract.HEADER_API: "1.0"}


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def _clear(monkeypatch):
    get_settings.cache_clear()
    central_store.use(None)
    central_store.use_people(None)
    link_store_mod.use(None)

    async def _no_refresh(store, settings):
        return False

    monkeypatch.setattr("core.settings_store.refresh_into_config", _no_refresh)
    yield
    get_settings.cache_clear()
    central_store.use(None)
    central_store.use_people(None)
    link_store_mod.use(None)


async def _chapter(store, name="Business Mentors Association", abbr="BMA", now=T0):
    return await service.add_chapter(store, {"name": name, "abbreviation": abbr,
                                             "appUrl": "https://apps.example.org/"}, "Ada", now=now)


# --- the chapter record ----------------------------------------------------------------


def test_add_cleans_values_and_refuses_duplicates_in_words():
    store = MemoryChapterStore()
    c = run(service.add_chapter(store, {
        "name": "  Cleveland   Business Mentors ", "abbreviation": "cbm", "shortName": "Cleveland",
        "appUrl": "https://apps.example.org/", "crmUrl": "",
        "supportContacts": [{"name": "Doug", "email": "Doug@Example.org", "role": "Chair"},
                            {"name": "", "email": "", "phone": ""}]}, "Ada", now=T0))
    assert c["name"] == "Cleveland Business Mentors" and c["abbreviation"] == "CBM"
    assert c["app_url"] == "https://apps.example.org" and c["status"] == "enrolling"
    assert c["support_contacts"] == [{"name": "Doug", "role": "Chair", "email": "doug@example.org", "phone": ""}]
    with pytest.raises(ValueError, match="already listed"):
        run(service.add_chapter(store, {"name": "cleveland business mentors"}, "Ada"))
    with pytest.raises(ValueError, match="abbreviation CBM"):
        run(service.add_chapter(store, {"name": "Other", "abbreviation": "CBM"}, "Ada"))
    with pytest.raises(ValueError, match="full web address"):
        run(service.add_chapter(store, {"name": "Other", "appUrl": "apps.example.org"}, "Ada"))
    with pytest.raises(ValueError, match="needs a name"):
        run(service.add_chapter(store, {"name": "Other", "supportContacts": [{"email": "a@b.org"}]}, "Ada"))
    with pytest.raises(ValueError, match="email address or a phone"):
        run(service.add_chapter(store, {"name": "Other", "supportContacts": [{"name": "Al"}]}, "Ada"))
    with pytest.raises(ValueError, match="Give the chapter a name"):
        run(service.add_chapter(store, {"name": "  "}, "Ada"))


def test_edit_saves_only_changed_fields_with_from_and_to():
    store = MemoryChapterStore()
    c = run(_chapter(store))
    row, changes = run(service.edit_chapter(store, c["id"], {"name": c["name"], "shortName": "Association"}, now=T0))
    assert changes == {"short_name": {"from": "", "to": "Association"}}
    assert row["short_name"] == "Association" and row["updated_at"] == T0
    _, none = run(service.edit_chapter(store, c["id"], {"shortName": "Association"}))
    assert none == {}


def test_public_chapter_never_carries_a_hash():
    store = MemoryChapterStore()
    c = run(_chapter(store))
    _, code, _ = run(service.issue_code(store, c["id"], "Ada", now=T0))
    answer = run(service.enroll(store, {"code": code}, HDRS, now=T0))
    run(service.revoke(store, c["id"], "Ada", now=T0))
    row = run(store.get(c["id"]))
    out = service.public_chapter(row, now=T0)
    text = json.dumps(out, default=str)
    assert not any("hash" in k.lower() for k in out)
    for h in (row["used_code_hash"], row["revoked_token_hash"], digest(answer["token"])):
        assert h and h not in text
    assert code not in text and answer["token"] not in text


# --- enrollment ----------------------------------------------------------------------


def test_code_lifetime_is_three_days_and_a_code_works_once():
    assert service.CODE_HOURS == 72
    store = MemoryChapterStore()
    c = run(_chapter(store))
    _, code, expires = run(service.issue_code(store, c["id"], "Ada", now=T0))
    assert expires == T0 + timedelta(hours=72)
    assert run(store.get(c["id"]))["enroll_code_hash"] == digest(code)
    answer = run(service.enroll(store, {"code": " " + code.lower() + " "}, HDRS, now=T0 + timedelta(hours=71)))
    assert answer["token"] and answer["chapter"]["status"] == "active"
    row = run(store.get(c["id"]))
    assert row["token_hash"] == digest(answer["token"]) and row["enroll_code_hash"] is None
    assert (row["last_version"], row["last_release_tag"], row["last_api_version"]) == ("0.449.0", "v0.449.0", "1.0")
    with pytest.raises(service.Refused, match="already been used") as used:
        run(service.enroll(store, {"code": code}, HDRS))
    assert used.value.status == 401


def test_expired_and_unknown_codes_are_refused_in_words():
    store = MemoryChapterStore()
    c = run(_chapter(store))
    _, code, _ = run(service.issue_code(store, c["id"], "Ada", now=T0))
    with pytest.raises(service.Refused, match="expired on Dec 15, 2026"):
        run(service.enroll(store, {"code": code}, HDRS, now=T0 + timedelta(hours=73)))
    with pytest.raises(service.Refused, match="does not know this enrollment code"):
        run(service.enroll(store, {"code": "AAAA-BBBB-CCCC"}, HDRS))
    with pytest.raises(service.Refused, match="no enrollment code") as empty:
        run(service.enroll(store, {}, HDRS))
    assert empty.value.status == 400


def test_issue_code_refused_while_enrolled_suspended_or_left():
    store = MemoryChapterStore()
    c = run(_chapter(store))
    _, code, _ = run(service.issue_code(store, c["id"], "Ada", now=T0))
    run(service.enroll(store, {"code": code}, HDRS, now=T0))
    with pytest.raises(ValueError, match="already enrolled"):
        run(service.issue_code(store, c["id"], "Ada"))
    run(service.set_status(store, c["id"], "suspended", "Ada"))
    with pytest.raises(ValueError, match="is suspended"):
        run(service.issue_code(store, c["id"], "Ada"))
    run(service.set_status(store, c["id"], "left", "Ada"))
    with pytest.raises(ValueError, match="left the network"):
        run(service.issue_code(store, c["id"], "Ada"))


# --- the handshake -------------------------------------------------------------------


def _enrolled(store):
    c = run(_chapter(store))
    _, code, _ = run(service.issue_code(store, c["id"], "Ada", now=T0))
    token = run(service.enroll(store, {"code": code}, HDRS, now=T0))["token"]
    return c, token


def test_every_request_records_version_release_and_time():
    store = MemoryChapterStore()
    c, token = _enrolled(store)
    later = T0 + timedelta(minutes=5)
    hdrs = {contract.HEADER_VERSION: "0.450.0", contract.HEADER_RELEASE: "", contract.HEADER_API: "1.2"}
    chapter = run(service.authenticate(store, f"Bearer {token}", hdrs, now=later))
    assert chapter["id"] == c["id"]
    row = run(store.get(c["id"]))
    assert (row["last_version"], row["last_release_tag"], row["last_api_version"], row["last_heard_at"]) == (
        "0.450.0", "", "1.2", later)
    assert service.public_chapter(row)["apiRelation"] == "ahead"


def test_a_revoked_token_is_refused_with_the_chapters_status():
    store = MemoryChapterStore()
    c, token = _enrolled(store)
    row, changes = run(service.revoke(store, c["id"], "Ada", now=T0))
    assert row["status"] == "enrolling" and changes == {"status": {"from": "active", "to": "enrolling"}}
    with pytest.raises(service.Refused) as refused:
        run(service.authenticate(store, f"Bearer {token}", HDRS))
    assert refused.value.status == 401
    assert "revoked this chapter's token on Dec 12, 2026" in refused.value.detail
    assert "listed as Enrolling" in refused.value.detail
    with pytest.raises(ValueError, match="holds no token"):
        run(service.revoke(store, c["id"], "Ada"))
    with pytest.raises(service.Refused, match="does not know this chapter's token"):
        run(service.authenticate(store, "Bearer nonsense", HDRS))
    with pytest.raises(service.Refused, match="carries no chapter token"):
        run(service.authenticate(store, "", HDRS))


def test_suspend_refuses_with_403_but_still_hears_and_restore_serves_again():
    store = MemoryChapterStore()
    c, token = _enrolled(store)
    run(service.set_status(store, c["id"], "suspended", "Ada"))
    with pytest.raises(service.Refused, match="is suspended") as refused:
        run(service.authenticate(store, f"Bearer {token}", HDRS, now=T0 + timedelta(hours=1)))
    assert refused.value.status == 403
    assert run(store.get(c["id"]))["last_heard_at"] == T0 + timedelta(hours=1)
    row, changes = run(service.set_status(store, c["id"], "restore", "Ada"))
    assert row["status"] == "active" and changes["status"] == {"from": "suspended", "to": "active"}
    assert run(service.authenticate(store, f"Bearer {token}", HDRS))["id"] == c["id"]
    with pytest.raises(ValueError, match="only a suspended chapter"):
        run(service.set_status(store, c["id"], "restore", "Ada"))


def test_leaving_revokes_the_token_and_restore_returns_as_enrolling():
    store = MemoryChapterStore()
    c, token = _enrolled(store)
    row, _ = run(service.set_status(store, c["id"], "left", "Ada", now=T0))
    assert row["status"] == "left" and row["token_hash"] is None
    with pytest.raises(service.Refused, match="Left the network"):
        run(service.authenticate(store, f"Bearer {token}", HDRS))
    row, _ = run(service.set_status(store, c["id"], "restore", "Ada"))
    assert row["status"] == "enrolling"


# --- the administrator's screens ------------------------------------------------------

_MEMBER = {"userId": "u9", "userName": "s", "name": "Sam", "isAdmin": False,
           "teams": ["System Management Team"], "token": "t"}
_ADMIN = {**_MEMBER, "userId": "u1", "name": "Ada", "isAdmin": True}


def _app(monkeypatch, user, store=None, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("APP_BASE_URL", "https://central.example.org")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("central.router.current_user", lambda request, key=None: user)
    logged = []

    async def _log(**kw):
        logged.append(kw)
        return True

    monkeypatch.setattr("core.action_log.log_action", _log)
    central_store.use(store if store is not None else MemoryChapterStore())
    central_store.use_people(MemoryPeopleStore())
    app = create_app([info_request.SPEC])
    app.state.logged = logged
    return app


def test_switched_off_everything_answers_not_found(monkeypatch):
    client = TestClient(_app(monkeypatch, _ADMIN))
    assert client.get("/central/api/chapters").status_code == 404
    assert client.post("/central/api/v1/enroll", json={"code": "X"}).status_code == 404
    assert client.post("/central/api/v1/handshake").status_code == 404


def test_without_a_hand_off_only_a_crm_administrator_may_name_the_first_administrator(monkeypatch):
    # Phase 2: a CRM administrator's own sign-in works only while no central
    # administrator is listed (central/access.py); anyone else is sent to their
    # chapter's application, in words.
    client = TestClient(_app(monkeypatch, _MEMBER, CENTRAL_SERVICES="true"))
    r = client.get("/central/api/session")
    assert r.status_code == 401 and "from your chapter's application" in r.json()["detail"]
    assert client.post("/central/api/chapters", json={"name": "X"}).status_code == 401
    client = TestClient(_app(monkeypatch, None, CENTRAL_SERVICES="true"))
    assert client.get("/central/api/chapters").status_code == 401
    client = TestClient(_app(monkeypatch, _ADMIN, CENTRAL_SERVICES="true"))
    me = client.get("/central/api/session").json()
    assert me["bootstrap"] and me["isAdministrator"] and me["via"] == "own"


def test_the_administrators_actions_are_each_recorded(monkeypatch):
    store = MemoryChapterStore()
    app = _app(monkeypatch, _ADMIN, store, CENTRAL_SERVICES="true")
    client = TestClient(app)
    assert client.get("/central/api/session").json()["codeHours"] == 72
    r = client.post("/central/api/chapters", json={"name": "Business Mentors Association", "abbreviation": "BMA"})
    assert r.status_code == 200
    cid = r.json()["chapter"]["id"]
    assert client.post("/central/api/chapters", json={"name": "Business Mentors Association"}).status_code == 400
    r = client.put(f"/central/api/chapters/{cid}", json={"crmUrl": "https://crm.example.org"})
    assert r.json()["changed"] == ["crm_url"]
    r = client.post(f"/central/api/chapters/{cid}/code")
    code = r.json()["code"]
    assert r.json()["centralUrl"] == "https://central.example.org" and r.json()["hours"] == 72
    # The chapter's application enrolls and checks in.
    r = client.post("/central/api/v1/enroll", json={"code": code, "unknownField": 1}, headers=HDRS)
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    r = client.post("/central/api/v1/handshake", headers={**HDRS, "Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and r.json()["chapter"]["status"] == "active"
    page = client.get(f"/central/api/chapters/{cid}").json()["chapter"]
    assert page["lastVersion"] == "0.449.0" and page["lastReleaseTag"] == "v0.449.0" and page["lastHeardAt"]
    assert client.post(f"/central/api/chapters/{cid}/code").status_code == 409
    assert client.post(f"/central/api/chapters/{cid}/revoke").status_code == 200
    r = client.post("/central/api/v1/handshake", headers={**HDRS, "Authorization": f"Bearer {token}"})
    assert r.status_code == 401 and "listed as Enrolling" in r.json()["detail"]
    assert client.post(f"/central/api/chapters/{cid}/suspend").status_code == 200
    assert client.post(f"/central/api/chapters/{cid}/restore").status_code == 200
    assert client.post(f"/central/api/chapters/{cid}/left").status_code == 200
    assert client.post(f"/central/api/chapters/{cid}/left").status_code == 409
    actions = [e["action"] for e in app.state.logged]
    assert actions == ["Add chapter", "Edit chapter", "Issue enrollment code", "Revoke token",
                       "Suspend chapter", "Restore chapter", "Mark chapter as left"]
    edit = app.state.logged[1]
    assert edit["details"]["fields"] == {"crm_url": {"from": "", "to": "https://crm.example.org"}}
    assert app.state.logged[3]["details"]["fields"] == {"status": {"from": "active", "to": "enrolling"}}
    assert all(e["app"] == "Central services" for e in app.state.logged)
    assert code not in json.dumps(app.state.logged, default=str)


def test_the_page_is_served_and_the_tile_shows_for_administrators_only(monkeypatch):
    client = TestClient(_app(monkeypatch, _ADMIN, CENTRAL_SERVICES="true"))
    html = client.get("/central/").text
    scripts = [line.strip() for line in html.splitlines() if "<script src=" in line]
    assert scripts[0].startswith('<script src="/shared/busy.js"')
    assert scripts[1].startswith('<script src="/shared/textsize.js"')
    from portal.router import ROUTE_TEAM_SETTINGS, ROUTE_TITLES, _apps_for

    assert ROUTE_TEAM_SETTINGS["central"] == () and ROUTE_TITLES["central"] == "Central services"
    s = get_settings()
    assert any(a["url"] == "/central/" for a in _apps_for(_ADMIN, s))
    assert not any(a["url"] == "/central/" for a in _apps_for({**_ADMIN, "isAdmin": False}, s))


def test_the_page_never_uses_browser_dialogs_or_disabled_buttons():
    js = (ROOT / "central" / "frontend" / "app.js").read_text()
    for banned in ("alert(", "confirm(", "prompt(", ".disabled", "vh;", "vw;"):
        assert banned not in js, banned


# --- the chapter's side ---------------------------------------------------------------


def _chapter_settings(**kw):
    base = dict(central_reporting=True, central_services_url="https://central.example.org/",
                app_encryption_key=KEY, database_url="postgresql://x/y", espo_dry_run=True)
    base.update(kw)
    return Settings(**base)


def _central(monkeypatch, store):
    """The central system as an ASGI app the chapter's client talks to."""
    app = _app(monkeypatch, _ADMIN, store, CENTRAL_SERVICES="true")
    return httpx.ASGITransport(app=app)


def test_the_chapter_enrolls_keeps_the_token_encrypted_and_clears_the_code(monkeypatch):
    central = MemoryChapterStore()
    transport = _central(monkeypatch, central)
    c = run(_chapter(central))
    _, code, _ = run(service.issue_code(central, c["id"], "Ada"))
    link, settings_store = MemoryLinkStore(), MemorySettingsStore({"central_enrollment_code": code})
    s = _chapter_settings(central_enrollment_code=code)
    state = run(reporting.run_once(s, link, settings_store, transport=transport))
    assert state["enrolled"] and state["ok"] is True, state
    assert "Enrolled as Business Mentors Association" in state["summary"]
    assert state["chapterStatusWords"] == "Active"
    row = link.row
    assert row["central_url"] == "https://central.example.org" and row["spent_code_hash"] == digest(code)
    token = SecretCipher(KEY).decrypt(row["token"])
    assert token and token not in row["token"]
    assert settings_store.cleared == [("central_enrollment_code", reporting.ACTOR)]
    heard = run(central.get(c["id"]))
    from core.version import __version__

    assert heard["last_version"] == __version__ and heard["last_api_version"] == contract.API_VERSION
    assert heard["token_hash"] == digest(token)
    # The same code, still in memory before the refresh, is never sent twice.
    state = run(reporting.run_once(s, link, settings_store, transport=transport))
    assert state["ok"] is True and not state["codeWaiting"]


def test_a_revoked_chapter_reports_the_refusal_in_words_and_enrolls_again(monkeypatch):
    central = MemoryChapterStore()
    transport = _central(monkeypatch, central)
    c = run(_chapter(central))
    _, code, _ = run(service.issue_code(central, c["id"], "Ada"))
    link = MemoryLinkStore()
    run(reporting.run_once(_chapter_settings(central_enrollment_code=code), link,
                           MemorySettingsStore({"central_enrollment_code": code}), transport=transport))
    run(service.revoke(central, c["id"], "Ada"))
    state = run(reporting.run_once(_chapter_settings(), link, None, force=True, transport=transport))
    assert state["ok"] is False and state["result"] == "refused"
    assert "refused the last request" in state["summary"]
    assert "revoked this chapter's token" in state["message"] and "listed as Enrolling" in state["message"]
    _, code2, _ = run(service.issue_code(central, c["id"], "Ada"))
    state = run(reporting.run_once(_chapter_settings(central_enrollment_code=code2), link,
                                   MemorySettingsStore({"central_enrollment_code": code2}), transport=transport))
    assert state["ok"] is True and run(central.get(c["id"]))["status"] == "active"


def test_a_refused_code_is_reported_and_not_sent_again(monkeypatch):
    central = MemoryChapterStore()
    transport = _central(monkeypatch, central)
    link, ss = MemoryLinkStore(), MemorySettingsStore({"central_enrollment_code": "AAAA-BBBB-CCCC"})
    s = _chapter_settings(central_enrollment_code="AAAA-BBBB-CCCC")
    state = run(reporting.run_once(s, link, ss, transport=transport))
    assert not state["enrolled"] and state["ok"] is False
    assert "refused the enrollment code" in state["message"] and "does not know" in state["message"]
    assert ss.cleared and link.row["spent_code_hash"] == digest("AAAA-BBBB-CCCC")
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(500)

    run(reporting.run_once(s, link, ss, transport=httpx.MockTransport(handler)))
    assert calls == []


def test_the_token_is_never_sent_to_another_address(monkeypatch):
    central = MemoryChapterStore()
    transport = _central(monkeypatch, central)
    c = run(_chapter(central))
    _, code, _ = run(service.issue_code(central, c["id"], "Ada"))
    link = MemoryLinkStore()
    run(reporting.run_once(_chapter_settings(central_enrollment_code=code), link, None, transport=transport))
    calls = []
    other = httpx.MockTransport(lambda request: calls.append(request) or httpx.Response(200, json={}))
    state = run(reporting.run_once(_chapter_settings(central_services_url="https://elsewhere.example.org"),
                                   link, None, force=True, transport=other))
    assert calls == [] and state["ok"] is False and "not at the address now set" in state["summary"]


def test_an_unreachable_central_system_is_reported_and_retried():
    def down(request):
        raise httpx.ConnectError("refused", request=request)

    link = MemoryLinkStore()
    s = _chapter_settings(central_enrollment_code="AAAA-BBBB-CCCC")
    state = run(reporting.run_once(s, link, None, transport=httpx.MockTransport(down)))
    assert state["result"] == "unreachable" and "could not be reached" in state["message"]
    assert state["codeWaiting"]  # the code is kept and tried again


def test_the_handshake_waits_five_minutes_unless_forced(monkeypatch):
    central = MemoryChapterStore()
    transport = _central(monkeypatch, central)
    c = run(_chapter(central))
    _, code, _ = run(service.issue_code(central, c["id"], "Ada"))
    link = MemoryLinkStore()
    run(reporting.run_once(_chapter_settings(central_enrollment_code=code), link, None, transport=transport,
                           now=T0))
    calls = []

    def ok(request):
        calls.append(request)
        return httpx.Response(200, json={"chapter": {"name": "BMA", "status": "active"}})

    s = _chapter_settings()
    run(reporting.run_once(s, link, None, transport=httpx.MockTransport(ok), now=T0 + timedelta(minutes=4)))
    assert calls == []
    run(reporting.run_once(s, link, None, transport=httpx.MockTransport(ok), now=T0 + timedelta(minutes=5)))
    assert len(calls) == 1
    req = calls[0]
    assert req.headers["Authorization"].startswith("Bearer ")
    assert req.headers[contract.HEADER_API] == contract.API_VERSION and req.headers[contract.HEADER_VERSION]


def test_status_words_before_anything_is_sent():
    assert "switched off" in reporting.status(_chapter_settings(central_reporting=False), None)["summary"]
    assert "web address first" in reporting.status(_chapter_settings(central_services_url=""), None)["summary"]
    assert "encryption key" in reporting.status(_chapter_settings(app_encryption_key=""), None)["summary"]
    assert "Enter the enrollment code" in reporting.status(_chapter_settings(), None)["summary"]
    waiting = reporting.status(_chapter_settings(central_enrollment_code="K7QM-2XPA-9RTE"), None)
    assert waiting["codeWaiting"] and "within a minute" in waiting["summary"]


def test_the_settings_and_the_new_tables_are_registered():
    from core.sandbox_reset import KEEP_TABLES
    from core.settings_registry import BY_KEY, is_secret
    from core.worker_switches import LABELS

    for key in ("central_services", "central_reporting", "central_services_url", "central_enrollment_code"):
        assert key in BY_KEY
    assert is_secret("central_enrollment_code")
    assert {"central_chapter", "central_link"} <= KEEP_TABLES
    assert "central_reporting" in LABELS
    rotate = (ROOT / "scripts" / "rotate_encryption_key.py").read_text()
    assert "(central_link, \"id\", [\"token\"], None)" in rotate
