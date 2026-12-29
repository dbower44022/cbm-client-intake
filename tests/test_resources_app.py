"""The Resources application, the chapter's side (#158, task 7; RS8, RS15): a
chapter's application and the central system beside it, asked through the
application's own addresses."""

from __future__ import annotations

import json
import re
from pathlib import Path

import httpx
import pytest

from central.resources import files
from central.resources import service as rules
from core.config import get_settings
from core.crypto import SecretCipher
from portal import router as portal
from reporting import service as reporting
from reporting import store as link_store_mod
from resources import service
from resources.router import router as resources_router
from tests.central_fakes import MemoryLinkStore
from tests.test_central_resources import UNKNOWN, World, _clear, run  # noqa: F401 — a fixture

ROOT = Path(__file__).resolve().parents[1]
API = "/resources/api"
MIA = {"userId": "u-mia", "userName": "mia.m", "name": "Mia Member", "isAdmin": False, "teams": ["Mentor Team"],
       "roles": [], "token": "t"}
CARL = {**MIA, "userId": "u-carl", "userName": "carl.c", "name": "Carl Committee",
        "teams": ["Mentor Team", "Marketing Admin Team"]}
CENTRAL_URL = "https://central.example.org"


class Chapter(World):
    """The world of the central tests, with the chapter *here* asking through
    its own application. ``sent`` holds every body the central system was sent."""

    def __init__(self, monkeypatch, **env):
        key = SecretCipher.generate_key()
        super().__init__(monkeypatch, **{
            "RESOURCES": "true", "CENTRAL_REPORTING": "true", "CENTRAL_SERVICES_URL": CENTRAL_URL,
            "APP_ENCRYPTION_KEY": key, "ESPO_DRY_RUN": "true", **env})
        self.mp, self.user, self.sent, self.down = monkeypatch, MIA, [], None
        self.link_row = MemoryLinkStore()
        run(self.link_row.save(central_url=CENTRAL_URL, token=SecretCipher(key).encrypt(self.tokens["here"]),
                               central_api_version="1.7", result="ok"))
        link_store_mod.use(self.link_row)
        monkeypatch.setattr("resources.router.current_user", lambda request, key=None: self.user)
        inside, real = httpx.ASGITransport(app=self.http.app), reporting._post

        async def answer(request):
            self.sent.append((request.url.path, json.loads(request.content or b"{}")))
            if self.down is not None:
                return self.down(request)
            return await inside.handle_async_request(request)

        async def _post(url, settings, token="", body=None, transport=None):
            return await real(url, settings, token=token, body=body, transport=httpx.MockTransport(answer))

        monkeypatch.setattr("reporting.service._post", _post)

    def ask(self, method, path, user=MIA, **body):
        self.user = user
        return self.http.request(method, API + path, json=body if method == "POST" else None)

    def good(self, method, path, user=MIA, **body):
        r = self.ask(method, path, user, **body)
        assert r.status_code == 200, (path, r.text)
        return r.json()

    def switch(self, key, value):
        self.mp.setenv(key, value)
        get_settings.cache_clear()

    def draft(self):
        """A draft of ours whose file passed its check."""
        i = self.good("POST", "/committee/new", CARL, title="Plan", description="How", categoryId=self.category)["resourceId"]
        v = self.good("POST", f"/committee/items/{i}/versions/new", CARL, changeNote="First")["versionId"]
        self.file(i, v)
        return i, v


@pytest.fixture
def ch(monkeypatch):
    yield Chapter(monkeypatch)
    link_store_mod.use(None)


def routes():
    """The members' and the committee's; a client's are ``tests/test_resources_client.py``'s."""
    return [(next(iter(r.methods)), r.path[len(API):]) for r in resources_router.routes
            if r.path.startswith(API) and not r.path.startswith(API + "/client/")]


def fill(path):
    return re.sub(r"\{\w+\}", UNKNOWN, path)


# --- the switch, and the API version -----------------------------------------------------------


@pytest.mark.parametrize("off", ["switch", "version", "never heard", "another address", "no link"])
def test_off_or_not_offered_there_is_no_entry_and_every_address_answers_404(ch, off):
    assert run(portal._resources_tile(get_settings())) == {
        "title": "Resources", "url": "/resources/", "target": "cbm-resources"}
    assert ch.http.get("/resources/").status_code == 200
    if off == "switch":
        ch.switch("RESOURCES", "false")
    elif off == "another address":
        ch.switch("CENTRAL_SERVICES_URL", "https://other.example.org")
    elif off == "no link":
        link_store_mod.use(MemoryLinkStore())
    else:
        run(ch.link_row.save(central_api_version="1.6" if off == "version" else ""))
    assert run(portal._resources_tile(get_settings())) is None
    for page in ("/resources", "/resources/", "/resources/index.html"):
        assert ch.http.get(page).status_code == 404
    assert len(routes()) > 20
    for method, path in routes():
        assert ch.ask(method, fill(path), CARL).status_code == 404, path
    assert ch.sent == []


def test_the_entry_joins_the_members_applications(ch):
    out = run(portal._extra_tiles({"apps": []}, MIA, get_settings()))
    assert "/resources/" in [a["url"] for a in out["apps"]]


def test_signed_out_every_address_answers_401_and_asks_nobody(ch):
    for method, path in routes():
        assert ch.ask(method, fill(path), None).status_code == 401, path
    assert ch.sent == []


# --- the committee --------------------------------------------------------------------------------


def test_a_member_outside_the_committee_is_refused_every_committee_action(ch):
    i, v = ch.draft()
    before = json.dumps(ch.store.rows, default=str)
    ch.sent.clear()
    theirs = [(m, p) for m, p in routes() if p.startswith("/committee")]
    assert len(theirs) >= 13
    for method, path in theirs:
        path = path.replace("{resource_id}", i).replace("{version_id}", v).replace("{flag_id}", UNKNOWN)
        r = ch.ask(method, path, MIA, title="x", listed=True, committee=True, person={"committee": True})
        assert r.status_code == 403 and "Marketing Admin Team" in r.json()["detail"], path
    assert ch.sent == [] and json.dumps(ch.store.rows, default=str) == before


def test_the_page_cannot_say_who_is_asking(ch):
    """What a member sends of a person is dropped, by every address of theirs."""
    i, v = ch.draft()
    lie = {"kind": "member", "userId": "u-carl", "committee": True, "name": "Zed"}
    for method, path in routes():
        if path.startswith("/committee"):
            continue
        path = path.replace("{resource_id}", i).replace("{version_id}", v)
        ch.ask(method, path, MIA, person=lie, committee=True, userId="u-carl", versionId=v, contentType=files.TYPES["pdf"],
               size=5, title="t", stars=5, note="n", fileId=UNKNOWN)
    people = [b["person"] for _, b in ch.sent if b.get("person")][-20:]
    assert people
    for _, b in ch.sent:
        if b["person"]["userId"] == "u-mia":
            assert b["person"]["committee"] is False and "u-carl" not in json.dumps(b) and "Zed" not in json.dumps(b)
    assert ch.ask("POST", f"/items/{i}/open", MIA, versionId=v).status_code == 404, "a draft is the committee's"


def test_another_team_can_be_the_committee(ch):
    ch.switch("RESOURCES_COMMITTEE_TEAMS", "Mentor Team")
    assert ch.good("GET", "/list")["committee"] is True and ch.ask("GET", "/committee/own").status_code == 200


def test_the_committees_work_from_a_draft_to_the_network(ch):
    i, v = ch.draft()
    assert ch.good("GET", "/list")["resources"] == []
    ch.good("POST", f"/committee/items/{i}/versions/{v}/summary", CARL, summary="Eight sections")
    ch.good("POST", f"/committee/items/{i}/versions/{v}/publish", CARL)
    assert [r["id"] for r in ch.good("GET", "/list")["resources"]] == [i]
    ch.good("POST", f"/committee/items/{i}/list", CARL, listed=True)
    assert ch.good("GET", "/list?scope=chapter")["resources"][0]["listed"] is True
    ch.good("POST", f"/committee/items/{i}/edit", CARL, title="A plan")
    # A new version shows on the member's next request.
    v2 = ch.good("POST", f"/committee/items/{i}/versions/new", CARL, changeNote="Shorter")["versionId"]
    ch.file(i, v2)
    assert ch.good("GET", f"/items/{i}")["resource"]["version"] == 1
    ch.good("POST", f"/committee/items/{i}/versions/{v2}/publish", CARL)
    page = ch.good("GET", f"/items/{i}")["resource"]
    assert (page["version"], page["title"], page["versions"][0]["changeNote"]) == (2, "A plan", "Shorter")
    ch.good("POST", f"/committee/items/{i}/submit", CARL, note="Please")
    q = ch.good("GET", "/committee/queues", CARL)
    assert [(s["title"], s["status"]) for s in q["submissions"]] == [("A plan", "waiting")]
    r = ch.ask("POST", f"/committee/items/{i}/edit", CARL, title="B")
    assert r.status_code == 409 and r.json()["detail"], "held while it waits, in words"


def test_a_suggestion_from_the_member_to_the_committees_answer(ch):
    s = ch.good("POST", "/suggest", title="Mine", note="Look")
    at = f"/items/{s['resourceId']}/versions/{s['versionId']}"
    up = ch.good("POST", at + "/upload", contentType=files.TYPES["pdf"], size=4)["upload"]
    assert set(up) == {"fileId", "secretUrl", "headers"} and set(up["headers"]) == {"content-type", "x-amz-acl"}
    key = ch.store.rows["file"][up["fileId"]]["incoming_key"]
    ch.files.files[key] = (b"%PDF", files.TYPES["pdf"], "private")
    assert ch.good("POST", at + "/uploaded", fileId=up["fileId"])["file"]["state"] == "waiting"
    ch.store.rows["file"][up["fileId"]].update(state="refused", message="It carries macros.")
    (mine,) = ch.good("GET", "/mine")["resources"]
    assert (mine["title"], mine["suggestion"], mine["file"]) == ("Mine", "waiting", "refused")
    page = ch.good("GET", f"/mine/{s['resourceId']}")["resource"]
    assert page["versions"][0]["files"][0]["message"] == "It carries macros."
    assert ch.good("GET", "/mine", CARL)["resources"] == [], "a committee member's own, not the chapter's"
    (queued,) = ch.good("GET", "/committee/queues", CARL)["suggestions"]
    assert queued["createdBy"] == "Mia Member"
    r = ch.ask("POST", f"/committee/items/{s['resourceId']}/suggestion", CARL, decision="declined")
    assert r.status_code == 400 and "reply" in r.json()["detail"]
    ch.good("POST", f"/committee/items/{s['resourceId']}/suggestion", CARL, decision="declined", reply="No")
    assert ch.good("GET", "/mine")["resources"][0]["suggestionReply"] == "No"


# --- who is named ------------------------------------------------------------------------------------


def test_a_member_is_named_only_with_what_they_make_or_decide(ch):
    i = ch.resource("Plan", owner="central", audience="public")
    for method, path, body in (("GET", "/list", {}), ("GET", "/search?words=plan", {}), ("GET", f"/items/{i}", {}),
                               ("POST", f"/items/{i}/open", {}), ("POST", f"/items/{i}/rate", {"stars": 4}),
                               ("POST", f"/items/{i}/flag", {"note": "Wrong"}), ("GET", "/mine", {})):
        ch.good(method, path, **body)
    assert len(ch.sent) >= 7
    for path, body in ch.sent:
        assert body["person"] == {"kind": "member", "userId": "u-mia", "committee": False}, path
        assert "Mia" not in json.dumps(body) and "mia.m" not in json.dumps(body)
    ch.sent.clear()
    ch.good("POST", "/suggest", title="Mine")
    assert ch.sent[0][1]["person"]["name"] == "Mia Member"


def test_the_committee_reads_who_reported_a_problem_from_its_own_chapter(ch, monkeypatch):
    i = ch.resource("Plan")
    ch.good("POST", f"/items/{i}/flag", note="Wrong date")

    async def names(settings, ids):
        assert list(ids) == ["u-mia"]
        return {"u-mia": "Mia Member"}

    assert ch.good("GET", "/committee/queues", CARL)["flags"][0]["by"] == "A member"
    monkeypatch.setattr(service, "member_names", names)
    (flag,) = ch.good("GET", "/committee/queues", CARL)["flags"]
    assert flag["by"] == "Mia Member" and "personId" not in flag
    ch.good("POST", f"/committee/flags/{flag['id']}/decide", CARL, status="fixed", reply="Corrected")
    (told,) = ch.good("GET", f"/items/{i}")["resource"]["yourFlags"]
    assert (told["status"], told["reply"]) == ("fixed", "Corrected")


# --- opening a file (RD2), and what never reaches the browser -----------------------------------------


def test_a_file_opens_by_a_fresh_link_each_time_recorded_first_and_never_kept(ch):
    i = ch.resource("Plan", versions=2)
    page = ch.ask("GET", f"/items/{i}")
    assert "X-Amz" not in page.text and "X-Amz" not in ch.ask("GET", "/list").text
    first = ch.ask("POST", f"/items/{i}/open")
    assert first.headers["cache-control"] == "no-store"
    ch.files.clock.now += 5
    second = ch.good("POST", f"/items/{i}/open")["link"]
    assert first.json()["link"]["secretUrl"] != second["secretUrl"] and "url" not in second
    assert ch.get(second["secretUrl"]).status_code == 200
    assert [a["action"] for a in ch.rows("access")] == ["view", "download", "download"]
    assert {a["person_id"] for a in ch.rows("access")} == {"u-mia"}
    assert ch.good("POST", f"/items/{i}/open", version=1)["link"]["version"] == 1


def test_the_name_the_link_travels_under_is_one_a_defect_report_hides():
    said = re.search(r"var SECRET_KEY = /(.+)/i;", (ROOT / "frontend/shared/busy.js").read_text()).group(1)
    assert re.search(said, "secretUrl", re.I)


def test_only_a_web_address_is_ever_handed_to_the_browser():
    for bad in ("javascript:alert(1)", "", "data:text/html,x", "//x"):
        with pytest.raises(service.Refused):
            service.opened({"url": bad})


def test_a_video_without_a_transcript_says_so(ch):
    i = ch.resource("Film", kind=files.VIDEO)
    r = ch.ask("POST", f"/items/{i}/open", role="transcript")
    assert (r.status_code, r.json()["detail"]) == (409, service.NO_TRANSCRIPT)


def test_the_chapters_token_never_reaches_the_browser(ch):
    i, v = ch.draft()
    token, told = ch.tokens["here"], []
    for down in (None, lambda request: httpx.Response(401, json={"detail": "Not known."})):
        ch.down = down
        for user in (MIA, CARL):
            for method, path in routes():
                path = path.replace("{resource_id}", i).replace("{version_id}", v).replace("{flag_id}", UNKNOWN)
                r = ch.ask(method, path, user, title="t", changeNote="c")
                told.append(r.text + str(r.headers))
    told.append(ch.http.get("/resources/").text)
    assert len(told) > 80 and not [t for t in told if token in t or "Bearer" in t]


# --- the central system does not answer ------------------------------------------------------------------


def _cut(request):
    raise httpx.ConnectError("no route", request=request)


@pytest.mark.parametrize("down", [
    _cut, lambda r: httpx.Response(502, text="<html>bad gateway"), lambda r: httpx.Response(200, text="<html>"),
    lambda r: httpx.Response(200, json=[]), lambda r: httpx.Response(401, json={"detail": "Token unknown."}),
    lambda r: httpx.Response(503, text="busy"), lambda r: (_ for _ in ()).throw(httpx.ReadTimeout("slow", request=r))],
    ids=["cut", "502", "html", "a list", "token refused", "503", "slow"])
def test_unreachable_says_so_in_plain_words_and_the_home_page_is_untouched(ch, down):
    ch.down = down
    for path in ("/list", f"/items/{UNKNOWN}", "/mine"):
        r = ch.ask("GET", path)
        assert (r.status_code, r.json()["detail"]) == (503, service.DOWN), path
    assert not re.search(r"Error|HTTP|\d{3}", service.DOWN)
    ch.sent.clear()
    assert ch.http.get("/resources/").status_code == 200
    assert run(portal._resources_tile(get_settings())) and ch.sent == [], "the home page asks nobody"


def test_a_suspended_chapter_and_a_central_system_without_resources(ch):
    ch.down = lambda r: httpx.Response(403, json={"detail": "Here is suspended."})
    assert ch.ask("GET", "/list").json()["detail"] == service.DOWN
    ch.down = None
    ch.switch("CENTRAL_RESOURCES", "false")
    r = ch.ask("GET", "/list")
    assert (r.status_code, r.json()["detail"]) == (503, service.NOT_ON)


def test_a_refusal_keeps_the_central_systems_words(ch):
    r = ch.ask("GET", f"/items/{UNKNOWN}")
    assert (r.status_code, r.json()["detail"]) == (404, rules.NOT_FOUND)
    i = ch.resource("Net", owner="central")
    r = ch.ask("POST", f"/committee/items/{i}/edit", CARL, title="x")
    assert (r.status_code, r.json()["detail"]) == (403, rules.CENTRAL_OWNED)


@pytest.mark.parametrize("bad", ["a%3Fb", "x" * 65, "a.b", "%2e%2e"])
def test_an_id_that_cannot_be_one_never_becomes_part_of_an_address(ch, bad):
    assert ch.ask("GET", f"/items/{bad}").status_code == 404 and ch.sent == []


# --- the grids -----------------------------------------------------------------------------------------------


def test_each_grid_declares_its_filters():
    app = (ROOT / "resources/frontend/app.js").read_text()
    committee = (ROOT / "resources/frontend/committee.js").read_text()
    keys = re.compile(r'key: "(\w+)", label: "([\w ]+)"')
    assert dict(keys.findall(app)) == {"category": "Category", "audience": "For", "listed": "On our list", "type": "Type",
                                       "stars": "Rating at least", "owner": "From"}
    assert 'statusFilter("Status"' in committee and 'statusFilter("Answer"' in committee
    assert app.count("CBMGrid.enhance(") == 1 and "CBMGrid.enhance(" not in committee


def test_nothing_on_the_page_is_disabled_or_kept_in_the_browser():
    for name in ("app.js", "committee.js", "send.js", "index.html"):
        text = (ROOT / "resources/frontend" / name).read_text()
        for banned in (".disabled", " disabled", "localStorage", "sessionStorage", "innerHTML", "confirm(", "alert("):
            assert banned not in text, (name, banned)


# --- the rules held twice: each on its own ----------------------------------------------------------------


def test_the_switch_alone_and_the_sign_in_alone_decide(ch):
    row = run(ch.link_row.get())
    assert service.connected(get_settings(), row)
    ch.switch("RESOURCES", "false")
    assert not service.connected(get_settings(), row)
    ch.switch("RESOURCES", "true")
    run(service.ask(get_settings(), MIA, "resources", {"person": {"kind": "member", "userId": "u-carl", "committee": True}}))
    assert ch.sent[-1][1]["person"] == {"kind": "member", "userId": "u-mia", "committee": False}
