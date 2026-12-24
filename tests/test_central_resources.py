"""Resources on the central system (#158, prds/158-resources-design-plan.md,
task 3): who sees what, through every endpoint chapters call at API 1.7."""

from __future__ import annotations

import asyncio
import hashlib
import itertools
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from central import contract, service as central_service
from central import store as central_store
from central.resources import files, router, service
from central.resources import store as resource_store
from central.resources.store import CENTRAL
from core.config import Settings
from tests.central_fakes import MemoryChapterStore, MemoryPeopleStore, MemoryResourceStore
from tests.storage_standin import KEY_ID, REGION, SECRET, StandIn

PDF, VIDEO, VTT = files.TYPES["pdf"], files.VIDEO, files.TYPES["vtt"]
T0 = datetime(2026, 12, 1, 9, tzinfo=timezone.utc)
MINE = {name: e for name, e in contract.ENDPOINTS.items() if e["path"].startswith(contract.PREFIX + "/resources")}
UNKNOWN = "11111111-2222-3333-4444-555555555555"
AUDIENCES = ("members", "clients", "public")


def run(coro):
    return asyncio.run(coro)


def sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


MEMBER = {"kind": "member", "userId": "u-ann", "name": "Ann Member"}
COMMITTEE = {"kind": "member", "userId": "u-cora", "name": "Cora Committee", "committee": True}
CLIENT = {"kind": "client", "linkHash": sha("the client's token")}
PUBLIC = {"kind": "public"}
PEOPLE = {"member": MEMBER, "client": CLIENT, "public": PUBLIC}


class World:
    """A central system with two chapters, *here* and *there*, and a store of
    files. Requests are made as *here* unless told otherwise."""

    def __init__(self, monkeypatch, **env):
        from core.app import create_app
        from core.config import get_settings
        from forms import info_request

        for k, v in {"SESSION_SECRET": "test-secret", "CENTRAL_SERVICES": "true",
                     "CENTRAL_RESOURCES": "true", "DATABASE_URL": "postgresql://x/y", **env}.items():
            monkeypatch.setenv(k, v)
        get_settings.cache_clear()
        self.chapters, self.people = MemoryChapterStore(), MemoryPeopleStore()
        self.store = MemoryResourceStore()
        central_store.use(self.chapters)
        central_store.use_people(self.people)
        resource_store.use(self.store)
        self.files = StandIn()
        router.use_storage(files.Storage(region=REGION, bucket=self.files.bucket, key_id=KEY_ID,
                                         secret=SECRET, http=self.files.client(), clock=self.files.clock))
        self.ids, self.tokens = {}, {}
        for name in ("here", "there"):
            c = run(central_service.add_chapter(self.chapters, {"name": name.title()}, "Ada"))
            _, code, _ = run(central_service.issue_code(self.chapters, c["id"], "Ada"))
            self.ids[name] = c["id"]
            self.tokens[name] = run(central_service.enroll(self.chapters, {"code": code}, {}))["token"]
        self.http = TestClient(create_app([info_request.SPEC]), base_url="https://central.example.org")
        self.category = run(self.store.add("category", {"name": "Planning", "created_at": T0}))["id"]
        self.links = 0
        self.link(CLIENT["linkHash"])

    def call(self, name, body=None, *, chapter="here", **ids):
        path = MINE[name]["path"].format(**ids) if ids else MINE[name]["path"]
        assert "{" not in path, path
        return self.http.post(path, json=body or {},
                              headers={"Authorization": f"Bearer {self.tokens[chapter]}"})

    def ok(self, name, body=None, **kw):
        r = self.call(name, body, **kw)
        assert r.status_code == 200, r.text
        return r.json()

    def link(self, token_hash, *, chapter="here", contact="con-1", engagement="eng-1", **more):
        self.links += 1
        return run(self.store.add_link({
            "chapter_id": self.ids[chapter], "engagement_id": engagement, "contact_id": contact,
            "token_hash": token_hash, "status": "active", "sent_by_user_id": "u-ann",
            "sent_at": T0 + timedelta(hours=self.links), **more}))

    def resource(self, title, *, owner="here", audience="members", status="published", listed=False,
                 url="", kind=PDF, versions=1, **more):
        """A resource with its approved versions, straight into the store."""
        s = self.store
        r = run(s.add("resource", {
            "owner": CENTRAL if owner == "central" else self.ids[owner], "title": title,
            "description": "How to plan", "category_id": self.category, "audience": audience,
            "status": status, "created_at": T0, **more}))
        for n in range(1, versions + 1):
            v = run(s.add("version", {"resource_id": r["id"], "change_note": f"Change {n}",
                                      "video_url": url, "summary": f"Summary {n}",
                                      "created_at": T0 + timedelta(days=n)}))
            if not url:
                self.file(r["id"], v["id"], kind=kind)
            run(s.publish(r["id"], v["id"], {"user_id": "u-cora"}, now=T0 + timedelta(days=n))
                if status != "retired" else asyncio.sleep(0))
        if status != "published":
            run(s.change("resource", r["id"], {"status": status}))
        if listed:
            run(s.set_listed(self.ids["here"], r["id"], True, {}))
        return r["id"]

    def file(self, resource_id, version_id, *, kind=PDF, role="main", state="passed"):
        key = files.file_key(resource_id, version_id)
        self.files.files[key] = (b"the file of " + version_id.encode(), kind, "private")
        return run(self.store.add_file({
            "resource_id": resource_id, "version_id": version_id, "role": role, "state": state,
            "storage_key": key, "content_type": kind, "size": 100, "created_at": T0}))

    def get(self, url):
        async def ask():
            async with self.files.client() as c:
                return await c.get(url)
        return run(ask())

    def rows(self, table):
        return list(self.store.rows[table].values())


@pytest.fixture(autouse=True)
def _clear(monkeypatch):
    from core.config import get_settings

    async def _no_refresh(store, settings):
        return False

    monkeypatch.setattr("core.settings_store.refresh_into_config", _no_refresh)
    files.forget_proofs()
    yield
    files.forget_proofs()
    get_settings.cache_clear()
    central_store.use(None)
    central_store.use_people(None)
    resource_store.use(None)
    router.use_storage(None)


@pytest.fixture
def world(monkeypatch):
    return World(monkeypatch)


# --- the switch, the token and the contract -------------------------------------------------


def _any(name):
    """A body and ids with which any endpoint can be called."""
    ids = {k: UNKNOWN for k in ("resource_id", "version_id", "flag_id", "link_id")
           if "{" + k + "}" in MINE[name]["path"]}
    return {"person": COMMITTEE}, ids


@pytest.mark.parametrize("env", [{"CENTRAL_RESOURCES": "false"}, {"CENTRAL_SERVICES": "false"}])
def test_switched_off_every_endpoint_answers_404_and_nothing_is_read(monkeypatch, env):
    w = World(monkeypatch, **env)

    class Untouched:
        def __getattr__(self, name):
            raise AssertionError(f"the store was asked for {name}")

    resource_store.use(Untouched())
    assert len(MINE) >= 30
    for name in MINE:
        body, ids = _any(name)
        r = w.call(name, body, **ids)
        assert r.status_code == 404 and "not switched on" in r.json()["detail"], name


def test_every_endpoint_needs_a_live_chapter_token(world):
    good = dict(world.tokens)
    world.tokens["here"] = "not-a-token"
    for name in MINE:
        body, ids = _any(name)
        assert world.call(name, body, **ids).status_code == 401, name
    world.tokens.update(good)
    run(central_service.set_status(world.chapters, world.ids["here"], "suspended", "Ada"))
    assert world.call("resources", {"person": MEMBER}).status_code == 403


def test_every_endpoint_answers_every_field_it_promises(world):
    """The whole of 1.7, once each, in the order a chapter would use it."""
    answered = {}

    def ok(name, body=None, **kw):
        answered[name] = world.ok(name, body, **kw)
        return answered[name]

    c, m = {"person": COMMITTEE}, {"person": MEMBER}
    new = ok("resource_new", {**c, "title": "Plan", "description": "How", "categoryId": world.category,
                              "audience": "clients"})["resourceId"]
    v = ok("resource_version_new", {**c, "changeNote": "First"}, resource_id=new)["versionId"]
    at = {"resource_id": new, "version_id": v}
    up = ok("resource_upload", {**c, "contentType": PDF, "size": 4}, **at)["upload"]
    world.files.files[world.store.rows["file"][up["fileId"]]["incoming_key"]] = (b"%PDF", PDF, "private")
    assert ok("resource_uploaded", {**c, "fileId": up["fileId"]}, **at)["file"]["state"] == "waiting"
    world.store.rows["file"][up["fileId"]].update(state="passed", storage_key=files.file_key(new, v))
    ok("resource_summary", {**c, "summary": "A plan"}, **at)
    ok("resource_publish", c, **at)
    ok("resource_list", {**c, "listed": True}, resource_id=new)
    ok("resource_edit", {**c, "title": "A plan"}, resource_id=new)
    ok("resources", m), ok("resource_categories"), ok("resource", m, resource_id=new)
    ok("resource_open", m, resource_id=new)
    ok("resource_rate", {**m, "stars": 4}, resource_id=new)
    flag = ok("resource_flag", {**m, "note": "A typing error"}, resource_id=new)["flag"]["id"]
    ok("resource_queues", c)
    ok("resource_flag_decide", {**c, "status": "fixed", "reply": "Thanks"}, flag_id=flag)
    ok("resource_ask", {**m, "question": "A plan?"}), ok("resource_usage")
    s = ok("resource_suggest", {**m, "title": "Mine"})
    ok("resources_own", c), ok("resource_own", c, resource_id=s["resourceId"])
    ok("resource_suggestion_decide", {**c, "decision": "taken"}, resource_id=s["resourceId"])
    ok("resource_retire", c, resource_id=s["resourceId"])
    ok("resource_submit", c, resource_id=new)
    link = ok("resource_link_new", {**m, "engagementId": "eng-2", "contactId": "con-2",
                                    "tokenHash": sha("two")})["link"]["id"]
    ok("resource_links", {**m, "engagementId": "eng-2"}), ok("resource_link_check", {"linkHash": sha("two")})
    ok("resource_link_off", m, link_id=link)
    ok("resource_access_client", {**m, "engagementId": "eng-1"})
    ok("resource_access_member", {**m, "userId": "u-ann"})
    assert set(answered) == set(MINE)
    for name, answer in answered.items():
        assert answer["apiVersion"] == contract.API_VERSION
        for field in MINE[name]["answers"]:
            node = answer
            for part in field.split("."):
                assert part in node, (name, field)
                node = node[part]


def test_the_api_version_is_the_next_minor_and_an_older_central_system_offers_none():
    assert contract.API_VERSION == "1.7" and all(e["since"] == "1.7" for e in MINE.values())
    assert contract.offers("1.7", "resources") and not contract.offers("1.6", "resources")


# --- the one rule, through every way in ------------------------------------------------------


def may(person, owner, audience, status, listed):
    """The plan's rule, written again from its words."""
    if status != "published" or owner == "there":
        return False
    return {"member": True, "client": audience != "members",
            "public": audience == "public" and listed}[person]


CASES = list(itertools.product(("central", "here", "there"), AUDIENCES,
                               ("draft", "published", "retired"), (True, False)))


@pytest.mark.parametrize("kind", PEOPLE)
def test_who_sees_what_by_the_list_the_search_the_page_and_the_link(world, kind):
    made = {world.resource(f"plan {'-'.join(map(str, case))}", owner=case[0], audience=case[1],
                           status=case[2], listed=case[3]): case for case in CASES}
    allowed = {i for i, (owner, audience, status, listed) in made.items()
               if may(kind, owner, audience, status, listed)}
    assert allowed and allowed != set(made)
    person = {"person": PEOPLE[kind]}
    assert {r["id"] for r in world.ok("resources", person)["resources"]} == allowed
    assert {r["id"] for r in world.ok("resources", {**person, "words": "plan"})["resources"]} == allowed
    for i, case in made.items():
        for name in ("resource", "resource_open"):
            r = world.call(name, person, resource_id=i)
            assert r.status_code == (200 if i in allowed else 404), (name, case)
            if i not in allowed:
                assert r.json()["detail"] == service.NOT_FOUND
        if kind != "public":
            for name, more in (("resource_rate", {"stars": 5}), ("resource_flag", {"note": "Wrong"})):
                r = world.call(name, {**person, **more}, resource_id=i)
                assert r.status_code == (200 if i in allowed else 404), (name, case)


def test_an_unexpected_value_is_not_seen():
    p = service.Person("client", "c1", id="x")
    good = {"status": "published", "owner": CENTRAL, "audience": "public", "listed": True}
    assert service.visible(p, good)
    for change in ({"status": ""}, {"owner": ""}, {"owner": "c2"}, {"audience": "everyone"}, {"audience": ""}):
        assert not service.visible(p, {**good, **change}), change
    assert not service.visible(service.Person("robot", "c1"), good)
    assert not service.visible(service.Person("member", ""), {**good, "owner": ""})


def test_a_client_never_receives_a_members_resource_by_any_endpoint(world):
    secret = world.resource("Zebra ethics", owner="central", listed=True, versions=2)
    own = world.resource("Zebra ledger", listed=True, created_by_user_id="con-1", suggestion="waiting")
    versions = {r: world.rows("version") for r in (secret, own)}
    world.ok("resource_flag", {"person": MEMBER, "note": "Zebra note"}, resource_id=secret)
    (flag,) = world.rows("flag")
    everything = {"words": "zebra", "stars": 5, "note": "x", "question": "zebra?", "listed": True,
                  "engagementId": "eng-1", "contactId": "con-1", "userId": "u-ann", "tokenHash": sha("n"),
                  "title": "x", "changeNote": "x", "contentType": PDF, "size": 3, "reply": "x",
                  "status": "fixed", "decision": "taken", "version": 1, "scope": "all"}
    for name, resource_id in itertools.product(MINE, (secret, own)):
        v = next(x["id"] for x in versions[resource_id] if x["resource_id"] == resource_id)
        for extra in ({}, {"versionId": v}):
            ids = {"resource_id": resource_id, "version_id": v, "flag_id": flag["id"], "link_id": UNKNOWN}
            ids = {k: x for k, x in ids.items() if "{" + k + "}" in MINE[name]["path"]}
            text = world.call(name, {**everything, **extra, "person": CLIENT}, **ids).text
            assert "ebra" not in text and "X-Amz" not in text, name
    assert not [a for a in world.rows("access") if a["person_kind"] == "client"]
    # The same resource, once its committee changes its audience (RD8).
    run(world.store.change("resource", secret, {"audience": "clients"}))
    assert "Zebra ethics" in world.call("resource", {"person": CLIENT}, resource_id=secret).text


def test_a_client_may_not_open_an_earlier_version_and_a_member_may(world):
    """An earlier version may have been made for members only."""
    i = world.resource("Plan", audience="public", versions=3, listed=True)
    first = world.ok("resource_open", {"person": MEMBER, "version": 1}, resource_id=i)["link"]
    assert first["version"] == 1
    for person in (CLIENT, PUBLIC):
        r = world.call("resource_open", {"person": person, "version": 1}, resource_id=i)
        assert r.status_code == 404 and "url" not in r.text
        assert world.ok("resource_open", {"person": person}, resource_id=i)["link"]["version"] == 3
    for wrong in (9, -1, "1", True, 10 ** 30):
        assert world.call("resource_open", {"person": MEMBER, "version": wrong},
                          resource_id=i).status_code == 404


@pytest.mark.parametrize("person", [MEMBER, COMMITTEE, CLIENT, PUBLIC], ids=lambda p: p["kind"])
def test_another_chapters_resource_answers_as_an_unknown_one_does(world, person):
    theirs = world.resource("Zebra", owner="there", audience="public")
    (v,) = [x["id"] for x in world.rows("version")]
    body = {"person": person, "stars": 5, "note": "x", "listed": True, "title": "x", "changeNote": "x",
            "contentType": PDF, "size": 3, "fileId": UNKNOWN, "decision": "taken", "versionId": v}
    for name in MINE:
        if "{resource_id}" not in MINE[name]["path"]:
            continue
        more = {"version_id": v} if "{version_id}" in MINE[name]["path"] else {}
        for b in (body, {k: x for k, x in body.items() if k != "versionId"}):
            real = world.call(name, b, resource_id=theirs, **more)
            unknown = world.call(name, b, resource_id=UNKNOWN, **more)
            assert (real.status_code, real.text) == (unknown.status_code, unknown.text), name
            assert real.status_code in (403, 404), name
    # Its own chapter still has it, and a listing here cannot bring it in.
    assert world.ok("resource", {"person": MEMBER}, resource_id=theirs, chapter="there")
    run(world.store.set_listed(world.ids["here"], theirs, True, {}))
    assert not world.ok("resources", {"person": person})["resources"]


def test_a_new_version_reaches_every_chapter_on_the_next_request(world):
    i = world.resource("Plan", owner="central", audience="public")
    assert world.ok("resource", {"person": MEMBER}, resource_id=i, chapter="there")["resource"]["version"] == 1
    v = run(world.store.add("version", {"resource_id": i, "change_note": "Clearer", "summary": "New",
                                        "created_at": T0 + timedelta(days=9)}))
    world.file(i, v["id"])
    page = world.ok("resource", {"person": MEMBER}, resource_id=i, chapter="there")["resource"]
    assert page["version"] == 1 and len(page["versions"]) == 1, "a draft is not shown"
    run(world.store.publish(i, v["id"], {"user_id": "x"}))
    for chapter in ("here", "there"):
        page = world.ok("resource", {"person": MEMBER}, resource_id=i, chapter=chapter)["resource"]
        assert (page["version"], page["summary"]) == (2, "New")
        assert [x["changeNote"] for x in page["versions"]] == ["Clearer", "Change 1"]
        url = world.ok("resource_open", {"person": MEMBER}, resource_id=i, chapter=chapter)["link"]["url"]
        assert world.get(url).content.endswith(v["id"].encode())
    run(world.store.change("resource", i, {"status": "retired"}))
    assert world.call("resource", {"person": MEMBER}, resource_id=i, chapter="there").status_code == 404


# --- the list -------------------------------------------------------------------------------


def test_our_chapter_the_filters_and_the_search(world):
    mine = world.resource("Budget sheet")
    listed = world.resource("Pitch deck", owner="central", audience="public", listed=True)
    other = world.resource("Zoning rules", owner="central", audience="clients")

    def ids(**body):
        return [r["id"] for r in world.ok("resources", {"person": MEMBER, **body})["resources"]]

    assert ids() == [mine, listed, other]
    assert ids(scope="chapter") == [mine, listed]
    assert ids(audience="clients") == [other] and ids(categoryId="none") == []
    assert ids(categoryId=world.category) == [mine, listed, other]
    assert ids(words="deck") == [listed] and ids(words="deck", audience="clients") == []
    assert world.call("resources", {"person": MEMBER, "words": "x" * 500}).status_code == 400
    card = world.ok("resources", {"person": PUBLIC})["resources"]
    assert [(c["id"], c["owner"], c["type"], c["category"], c["listed"]) for c in card] == [
        (listed, "central", "pdf", "Planning", True)]


def test_taking_a_resource_off_the_list_ends_the_entry_and_nothing_else(world):
    i = world.resource("Pitch", owner="central", audience="public")
    on = {"person": COMMITTEE, "listed": True}
    world.ok("resource_list", on, resource_id=i), world.ok("resource_list", on, resource_id=i)
    assert world.ok("resources", {"person": PUBLIC})["resources"]
    assert not world.ok("resources", {"person": PUBLIC}, chapter="there")["resources"]
    world.ok("resource_list", {**on, "listed": False}, resource_id=i)
    assert not world.ok("resources", {"person": PUBLIC})["resources"]
    assert world.ok("resource", {"person": MEMBER}, resource_id=i)["resource"]["listed"] is False
    (entry,) = world.rows("listing")
    assert entry["listed_by_user_id"] == "u-cora" and entry["ended_by_user_id"] == "u-cora"
    assert len([h for h in world.people.history if h["category"] == "Resources"]) == 2
    draft = world.resource("Mine", status="draft")
    assert "Publish" in world.call("resource_list", on, resource_id=draft).json()["detail"]
    assert world.call("resource_list", {**on, "listed": "yes"}, resource_id=i).status_code == 400


# --- opening a file, and the record ---------------------------------------------------------


@pytest.mark.parametrize("person", [MEMBER, CLIENT, PUBLIC], ids=lambda p: p["kind"])
def test_the_access_is_recorded_before_the_link_is_returned(world, person):
    i = world.resource("Año plan", audience="public", listed=True)
    page = world.ok("resource", {"person": person}, resource_id=i)
    assert "http" not in json.dumps(page), "the page carries no address"
    link = world.ok("resource_open", {"person": person}, resource_id=i)["link"]
    assert link["seconds"] == 300 and link["play"] is False
    r = world.get(link["url"])
    assert r.status_code == 200 and "A%C3%B1o%20plan%20v1.pdf" in r.headers["content-disposition"]
    view, download = world.rows("access")
    assert (view["action"], download["action"]) == ("view", "download")
    whose = {"member": ("u-ann", "", ""), "public": ("", "", ""),
             "client": ("con-1", "eng-1", world.rows("link")[0]["id"])}[person["kind"]]
    for a in (view, download):
        assert (a["person_id"], a["engagement_id"], a["link_id"]) == whose
        assert a["person_kind"] == person["kind"] and a["chapter_id"] == world.ids["here"]
        assert a["resource_id"] == i and a["version_id"] == world.rows("version")[0]["id"]


@pytest.mark.parametrize("url", ["", "https://videos.example.org/1"])
def test_when_the_access_cannot_be_recorded_there_is_no_link(world, url):
    i = world.resource("Plan", audience="public", url=url)
    add = world.store.add

    async def broken(table, values):
        if table == "access":
            raise RuntimeError("the database went away")
        return await add(table, values)

    world.store.add = broken
    r = world.call("resource_open", {"person": MEMBER}, resource_id=i)
    assert r.status_code == 503 and "http" not in r.text and "X-Amz" not in r.text


def test_a_video_plays_for_hours_and_a_public_one_is_an_address(world):
    held = world.resource("Ethics", kind=VIDEO)
    link = world.ok("resource_open", {"person": MEMBER}, resource_id=held)["link"]
    assert link["seconds"] == 4 * 3600 and link["play"] and link["type"] == "video"
    assert world.get(link["url"]).headers["content-disposition"].startswith("inline")
    site = world.resource("Welcome", audience="public", url="https://videos.example.org/1")
    link = world.ok("resource_open", {"person": CLIENT}, resource_id=site)["link"]
    assert link["url"] == "https://videos.example.org/1" and link["site"]
    assert [a["action"] for a in world.rows("access")] == ["play", "play"]


def test_no_storage_or_one_that_is_down_is_said_and_nothing_is_recorded(world):
    i = world.resource("Plan")
    router.use_storage(None)
    r = world.call("resource_open", {"person": MEMBER}, resource_id=i)
    assert r.status_code == 503 and r.json()["detail"] == service.NO_STORAGE
    s = StandIn(faults=("public-list",))
    router.use_storage(files.Storage(region=REGION, bucket=s.bucket, key_id=KEY_ID, secret=SECRET,
                                     http=s.client(), clock=s.clock))
    r = world.call("resource_open", {"person": MEMBER}, resource_id=i)
    assert r.status_code == 503 and r.json()["detail"] == service.STORAGE_DOWN
    assert not world.rows("access")


def test_a_file_that_has_not_passed_its_check_does_not_open(world):
    i = world.resource("Plan")
    world.rows("file")[0]["state"] = "refused"
    r = world.call("resource_open", {"person": MEMBER}, resource_id=i)
    assert r.status_code == 409 and not world.rows("access")


def test_what_a_client_and_a_member_opened(world):
    i = world.resource("Plan", audience="clients")
    for person in (CLIENT, MEMBER, COMMITTEE):
        world.ok("resource", {"person": person}, resource_id=i)
    world.ok("resource_open", {"person": CLIENT}, resource_id=i)
    got = world.ok("resource_access_client", {"person": MEMBER, "engagementId": "eng-1"})["accesses"]
    assert [(a["action"], a["title"], a["version"], a["personId"]) for a in got] == [
        ("download", "Plan", 1, "con-1"), ("view", "Plan", 1, "con-1")]
    got = world.ok("resource_access_member", {"person": COMMITTEE, "userId": "u-ann"})["accesses"]
    assert [a["action"] for a in got] == ["view"]
    for name, body in (("resource_access_client", {"engagementId": "eng-1"}),
                       ("resource_access_member", {"userId": "u-ann"})):
        assert world.ok(name, {"person": MEMBER, **body}, chapter="there")["accesses"] == []
        assert world.call(name, {"person": CLIENT, **body}).status_code == 403
        assert world.call(name, {"person": MEMBER}).status_code == 400


# --- the client's link ----------------------------------------------------------------------


def test_a_switched_off_link_is_refused_on_the_next_request_by_every_endpoint(world):
    i = world.resource("Plan", audience="public")
    client = {"person": CLIENT}
    assert world.ok("resources", client)["resources"]
    link = world.ok("resource_links", {"person": MEMBER, "engagementId": "eng-1"})["links"][0]
    assert link["status"] == "active" and "hash" not in json.dumps(link).lower()
    assert world.call("resource_link_off", {"person": MEMBER}, chapter="there",
                      link_id=link["id"]).status_code == 404
    off = world.ok("resource_link_off", {"person": MEMBER}, link_id=link["id"])["link"]
    assert (off["status"], off["offReason"], off["offByUserId"]) == ("off", "switched_off", "u-ann")
    for name in MINE:
        if "person.kind" not in MINE[name]["requires"]:
            continue
        ids = {k: x for k, x in {"resource_id": i, "version_id": UNKNOWN, "flag_id": UNKNOWN,
                                 "link_id": link["id"]}.items() if "{" + k + "}" in MINE[name]["path"]}
        r = world.call(name, {**client, "question": "x", "stars": 5, "note": "x"}, **ids)
        assert r.status_code == 403 and r.json()["detail"] == service.LINK_OFF, name
    # The chapter's server is told why, so that the page can say so.
    assert world.ok("resource_link_check", {"linkHash": CLIENT["linkHash"]})["link"]["status"] == "off"
    # A new link works and never brings the old one back.
    world.ok("resource_link_new", {"person": MEMBER, "engagementId": "eng-1", "contactId": "con-1",
                                   "tokenHash": sha("new")})
    assert world.ok("resources", {"person": {"kind": "client", "linkHash": sha("new")}})["resources"]
    assert world.call("resources", client).status_code == 403
    assert len([h for h in world.people.history if "link" in h["action"].lower()]) == 2


def test_sending_again_stops_the_link_before_it_for_that_contact_only(world):
    other = sha("a colleague's")
    world.link(other, contact="con-2")
    world.ok("resource_link_new", {"person": MEMBER, "engagementId": "eng-1", "contactId": "con-1",
                                   "tokenHash": sha("again")})
    check = world.ok("resource_link_check", {"linkHash": CLIENT["linkHash"]})["link"]
    assert (check["status"], check["offReason"]) == ("off", "replaced")
    assert world.ok("resources", {"person": {"kind": "client", "linkHash": other}})["resources"] == []
    r = world.call("resource_link_new", {"person": MEMBER, "engagementId": "eng-1", "contactId": "con-1",
                                         "tokenHash": sha("again")})
    assert r.status_code == 409


def test_a_link_past_its_last_day_is_refused_and_a_later_day_brings_it_back(world):
    today = datetime.now(timezone.utc).date()
    check = {"linkHash": CLIENT["linkHash"]}

    def day(n):
        return {**check, "expiresOn": (today + timedelta(days=n)).isoformat()}

    assert world.ok("resource_link_check", check)["link"]["expiresOn"] is None
    assert world.ok("resource_link_check", day(0))["link"]["status"] == "active"
    assert world.ok("resources", {"person": CLIENT})
    assert world.ok("resource_link_check", day(-1))["link"]["status"] == "expired"
    r = world.call("resources", {"person": CLIENT})
    assert r.status_code == 403 and r.json()["detail"] == service.LINK_EXPIRED
    assert world.ok("resource_link_check", check)["link"]["status"] == "expired", "not said: not changed"
    assert world.ok("resource_link_check", {**check, "expiresOn": None})["link"]["status"] == "active"
    assert world.call("resource_link_check", {**check, "expiresOn": "soon"}).status_code == 400


def test_a_link_belongs_to_its_chapter(world):
    r = world.call("resources", {"person": CLIENT}, chapter="there")
    assert r.status_code == 403 and r.json()["detail"] == service.LINK_UNKNOWN
    assert world.call("resource_link_check", {"linkHash": CLIENT["linkHash"]},
                      chapter="there").status_code == 403
    for bad in (None, "", "x", sha("the client's token").upper(), ["a"]):
        assert world.call("resources", {"person": {"kind": "client", "linkHash": bad}}).status_code == 400


def test_a_clients_name_never_reaches_the_records(world):
    """A client's request that carries a name, an address or ids of its own
    choosing: none is kept, and a name cannot stand where an id belongs."""
    i = world.resource("Plan", audience="clients")
    named = {**CLIENT, "name": "Maria Lopez", "userId": "u-Lopez", "email": "maria@lopez.example",
             "engagementId": "eng-Lopez", "contactId": "con-Lopez", "committee": True}
    body = {"person": named, "clientName": "Maria Lopez"}
    world.ok("resource", body, resource_id=i), world.ok("resource_open", body, resource_id=i)
    world.ok("resource_rate", {**body, "stars": 5}, resource_id=i)
    world.ok("resource_flag", {**body, "note": "Page 2 is blank"}, resource_id=i)
    world.ok("resource_ask", {**body, "question": "A plan?"})
    new = {"person": MEMBER, "engagementId": "eng-2", "contactId": "con-2", "tokenHash": sha("2"),
           "contactName": "Maria Lopez", "clientName": "Maria Lopez"}
    for bad in ("Maria Lopez", "maria@lopez.example", "María", ""):
        assert world.call("resource_link_new", {**new, "contactId": bad}).status_code == 400
        assert world.call("resource_link_new", {**new, "engagementId": bad}).status_code == 400
    world.ok("resource_link_new", new)
    kept = repr(world.store.rows) + repr(world.people.history) + repr(world.people.people)
    assert "Lopez" not in kept and "lopez" not in kept
    assert "con-1" in kept, "the client is known by the Contact's id"
    clients = [c.name for t, _ in resource_store.TABLES.values() for c in t.c
               if "client" in c.name or "contact" in c.name]
    assert clients == ["contact_id"]


# --- ratings and flags ----------------------------------------------------------------------


def test_one_person_one_rating_shown_to_everybody(world):
    i = world.resource("Plan", owner="central", audience="public", listed=True)
    world.ok("resource_rate", {"person": MEMBER, "stars": 1}, resource_id=i)
    assert world.ok("resource_rate", {"person": MEMBER, "stars": 5}, resource_id=i) ["rating"] == {
        "average": 5.0, "count": 1}
    world.ok("resource_rate", {"person": CLIENT, "stars": 2}, resource_id=i)
    # The same Contact by another engagement's link is the same person.
    world.link(sha("second engagement"), engagement="eng-9")
    world.ok("resource_rate", {"person": {"kind": "client", "linkHash": sha("second engagement")},
                               "stars": 4}, resource_id=i)
    # The same user id in another chapter is another person.
    world.ok("resource_rate", {"person": MEMBER, "stars": 3}, resource_id=i, chapter="there")
    page = world.ok("resource", {"person": PUBLIC}, resource_id=i)["resource"]
    assert page["rating"] == {"average": 4.0, "count": 3} and page["yourStars"] is None
    assert world.ok("resource", {"person": CLIENT}, resource_id=i)["resource"]["yourStars"] == 4
    for bad in (0, 6, 4.5, "5", True, None):
        assert world.call("resource_rate", {"person": MEMBER, "stars": bad}, resource_id=i).status_code == 400
    assert world.call("resource_rate", {"person": PUBLIC, "stars": 5}, resource_id=i).status_code == 403
    assert world.call("resource_flag", {"person": PUBLIC, "note": "x"}, resource_id=i).status_code == 403


def test_a_flag_goes_to_the_committee_that_owns_the_resource(world):
    own, network = world.resource("Ours", audience="clients"), world.resource("Theirs", owner="central")
    world.ok("resource_flag", {"person": CLIENT, "note": "A page is missing"}, resource_id=own)
    world.ok("resource_flag", {"person": MEMBER, "note": "Out of date"}, resource_id=network)
    (seen,) = world.ok("resource_queues", {"person": COMMITTEE})["flags"]
    assert (seen["title"], seen["personKind"], seen["engagementId"]) == ("Ours", "client", "eng-1")
    central = next(f for f in world.rows("flag") if f["resource_id"] == network)
    answer = {"person": COMMITTEE, "status": "fixed", "reply": "Page added"}
    assert world.call("resource_flag_decide", answer, flag_id=central["id"]).status_code == 404
    assert world.call("resource_flag_decide", answer, flag_id=seen["id"], chapter="there").status_code == 404
    assert world.call("resource_flag_decide", {**answer, "reply": ""}, flag_id=seen["id"]).status_code == 400
    world.ok("resource_flag_decide", answer, flag_id=seen["id"])
    assert world.call("resource_flag_decide", answer, flag_id=seen["id"]).status_code == 409
    assert not world.ok("resource_queues", {"person": COMMITTEE})["flags"]
    (mine,) = world.ok("resource", {"person": CLIENT}, resource_id=own)["resource"]["yourFlags"]
    assert (mine["status"], mine["reply"]) == ("fixed", "Page added")
    assert world.ok("resource", {"person": MEMBER}, resource_id=own)["resource"]["yourFlags"] == []


# --- the committee --------------------------------------------------------------------------

COMMITTEE_ONLY = [n for n, e in MINE.items() if "person.committee" in e["requires"]]


def test_only_the_committee_does_the_committees_work(world):
    i = world.resource("Plan")
    v = world.rows("version")[0]["id"]
    ids = {"resource_id": i, "version_id": v, "flag_id": UNKNOWN}
    assert len(COMMITTEE_ONLY) == 11
    before = repr(world.store.rows)
    for name in COMMITTEE_ONLY:
        for person in (MEMBER, {**MEMBER, "committee": "yes"}, CLIENT, {**CLIENT, "committee": True}, PUBLIC):
            r = world.call(name, {"person": person, "title": "x", "changeNote": "x", "listed": True},
                           **{k: x for k, x in ids.items() if "{" + k + "}" in MINE[name]["path"]})
            assert r.status_code == 403, (name, person)
    assert repr(world.store.rows) == before


def test_a_chapter_does_not_change_the_networks_resource(world):
    i = world.resource("Plan", owner="central")
    r = world.call("resource_edit", {"person": COMMITTEE, "title": "Ours"}, resource_id=i)
    assert r.status_code == 403 and r.json()["detail"] == service.CENTRAL_OWNED
    for name in ("resource_retire", "resource_submit", "resource_own"):
        assert world.call(name, {"person": COMMITTEE}, resource_id=i).status_code == 403, name


def _draft(world, **body):
    i = world.ok("resource_new", {"person": COMMITTEE, "title": "Plan", "description": "How",
                                  "categoryId": world.category, **body})["resourceId"]
    v = world.ok("resource_version_new", {"person": COMMITTEE, "changeNote": "First"},
                 resource_id=i)["versionId"]
    return i, v


def _send(world, link, body):
    async def put():
        async with world.files.client() as c:
            return await c.put(link["url"], headers=link["headers"], content=body)
    return run(put())


def test_a_draft_its_upload_and_its_publication(world):
    i, v = _draft(world)
    at, who = {"resource_id": i, "version_id": v}, {"person": COMMITTEE}
    assert world.call("resource", who, resource_id=i).status_code == 404, "a draft is nobody's page"
    assert "check" in world.call("resource_publish", who, **at).json()["detail"]
    up = world.ok("resource_upload", {**who, "contentType": PDF, "size": 9}, **at)["upload"]
    sent = {**who, "fileId": up["fileId"]}
    assert "not arrived" in world.call("resource_uploaded", sent, **at).json()["detail"]
    assert _send(world, up, b"%PDF-1.7\n").status_code == 200
    for _ in range(2):
        assert world.ok("resource_uploaded", sent, **at)["file"]["state"] == "waiting"
    assert world.call("resource_publish", who, **at).status_code == 409, "not checked yet"
    assert world.call("resource_open", {**who, "versionId": v}, resource_id=i).status_code == 409
    f = world.store.rows["file"][up["fileId"]]
    assert f["etag"] and f["size"] == 9
    key = files.file_key(i, v)
    world.files.files[key] = world.files.files[f["incoming_key"]]
    f.update(state="passed", storage_key=key)
    link = world.ok("resource_open", {**who, "versionId": v}, resource_id=i)["link"]
    assert "Plan%20draft.pdf" in world.get(link["url"]).headers["content-disposition"]
    assert world.call("resource_open", {"person": MEMBER, "versionId": v}, resource_id=i).status_code == 404
    world.ok("resource_summary", {**who, "summary": "What is inside"}, **at)
    page = world.ok("resource_publish", who, **at)["resource"]
    assert page["status"] == "published" and page["versions"][0]["number"] == 1
    assert world.ok("resource", {"person": MEMBER}, resource_id=i)["resource"]["summary"] == "What is inside"
    # What is approved stays as it was approved.
    for name, more in (("resource_upload", {"contentType": PDF, "size": 9}), ("resource_publish", {}),
                       ("resource_summary", {"summary": "Other"}), ("resource_uploaded", sent)):
        assert world.call(name, {**who, **more}, **at).status_code == 409, name
    actions = [h["action"] for h in world.people.history if h["category"] == "Resources"]
    assert actions == ["Add a resource", "Add a version", "Publish a version"]


def test_what_an_upload_may_be(world):
    i, v = _draft(world)
    at, who = {"resource_id": i, "version_id": v}, {"person": COMMITTEE}

    def status(**body):
        return world.call("resource_upload", {**who, **body}, **at).status_code

    assert status(contentType="text/html", size=5) == 400
    assert status(contentType=files.TYPES["txt"], size=5) == 400, "a text file is a transcript only"
    assert status(contentType=PDF, size=5, role="transcript") == 400
    for size in (0, -1, "5", None, True, 50 * 1024 * 1024 + 1):
        assert status(contentType=PDF, size=size) == 400, size
    assert status(contentType=PDF, size=50 * 1024 * 1024) == 200
    assert status(contentType=VIDEO, size=60 * 1024 * 1024) == 200
    assert status(contentType=VTT, size=5, role="transcript") == 200
    assert [f["state"] for f in world.rows("file")] == ["replaced", "uploading", "uploading"]
    old = world.rows("file")[0]["id"]
    assert world.call("resource_uploaded", {**who, "fileId": old}, **at).status_code == 404


def test_a_file_that_differs_from_the_one_announced_is_refused(world):
    i, v = _draft(world)
    at, who = {"resource_id": i, "version_id": v}, {"person": COMMITTEE}
    up = world.ok("resource_upload", {**who, "contentType": PDF, "size": 9}, **at)["upload"]
    f = world.store.rows["file"][up["fileId"]]
    for body, kind in ((b"longer than nine", PDF), (b"123456789", "text/html")):
        world.files.files[f["incoming_key"]] = (body, kind, "private")
        assert world.call("resource_uploaded", {**who, "fileId": f["id"]}, **at).status_code == 409
    assert f["state"] == "uploading"


def test_a_video_on_a_public_site_is_for_the_public_only(world):
    i, _ = _draft(world)
    new = {"person": COMMITTEE, "changeNote": "Film", "videoUrl": "https://videos.example.org/1"}
    r = world.call("resource_version_new", new, resource_id=i)
    assert r.status_code == 409 and r.json()["detail"] == service.PUBLIC_VIDEO
    world.ok("resource_edit", {"person": COMMITTEE, "audience": "public"}, resource_id=i)
    for bad in ("http://videos.example.org/1", "javascript:alert(1)", "https://", "videos.example.org",
                "https://a:b@example.org/", 'https://example.org/"x', "https://localhost/1"):
        assert world.call("resource_version_new", {**new, "videoUrl": bad}, resource_id=i).status_code == 400, bad
    v = world.ok("resource_version_new", new, resource_id=i)["versionId"]
    at = {"resource_id": i, "version_id": v}
    assert world.call("resource_upload", {"person": COMMITTEE, "contentType": VIDEO, "size": 5},
                      **at).status_code == 409
    world.ok("resource_edit", {"person": COMMITTEE, "audience": "members"}, resource_id=i)
    for name, ids, more in (("resource_publish", at, {}),
                            ("resource_submit", {"resource_id": i}, {"versionId": v})):
        assert world.call(name, {"person": COMMITTEE, **more}, **ids).status_code == 409, name
    world.ok("resource_edit", {"person": COMMITTEE, "audience": "public"}, resource_id=i)
    world.ok("resource_publish", {"person": COMMITTEE}, **at)
    r = world.call("resource_edit", {"person": COMMITTEE, "audience": "clients"}, resource_id=i)
    assert r.status_code == 409 and world.store.rows["resource"][i]["audience"] == "public"


def test_an_edit_is_recorded_with_what_it_was(world):
    i = world.resource("Plan")
    who = {"person": COMMITTEE}
    world.ok("resource_edit", {**who, "title": "  A \x00 better\nplan ", "description": "How to plan"},
             resource_id=i)
    (h,) = [h for h in world.people.history if h["category"] == "Resources"]
    assert h["details"]["fields"] == {"title": {"from": "Plan", "to": "A better plan"}}
    assert h["actor_name"] == "Cora Committee (Here)"
    for bad in ({"title": ""}, {"title": "x" * 201}, {"audience": "all"}, {"categoryId": UNKNOWN},
                {"categoryId": ["x"]}):
        assert world.call("resource_edit", {**who, **bad}, resource_id=i).status_code == 400, bad
    for bad in ({"description": ""}, {"categoryId": ""}):
        assert world.call("resource_edit", {**who, **bad}, resource_id=i).status_code == 409, bad


def test_a_published_resource_needs_a_description_and_a_category(world):
    i, v = _draft(world, description="", categoryId="")
    world.file(i, v)
    at = {"resource_id": i, "version_id": v}
    assert "description" in world.call("resource_publish", {"person": COMMITTEE}, **at).json()["detail"]
    world.ok("resource_edit", {"person": COMMITTEE, "description": "How"}, resource_id=i)
    assert "category" in world.call("resource_publish", {"person": COMMITTEE}, **at).json()["detail"]
    world.ok("resource_edit", {"person": COMMITTEE, "categoryId": world.category}, resource_id=i)
    world.ok("resource_publish", {"person": COMMITTEE}, **at)


def test_a_retired_resource_leaves_every_list_and_keeps_its_history(world):
    i = world.resource("Plan", audience="public", listed=True)
    r = world.ok("resource_retire", {"person": COMMITTEE}, resource_id=i)["resource"]
    assert r["status"] == "retired" and len(r["versions"]) == 1
    for person in PEOPLE.values():
        assert not world.ok("resources", {"person": person})["resources"]
    for name in ("resource_retire", "resource_edit", "resource_submit"):
        assert world.call(name, {"person": COMMITTEE, "title": "x"}, resource_id=i).status_code == 409, name


# --- submissions ----------------------------------------------------------------------------


def test_a_submission_holds_the_resource_still_until_it_is_decided(world):
    i = world.resource("Plan", audience="public", listed=True)
    who = {"person": COMMITTEE}
    s = world.ok("resource_submit", {**who, "note": "Widely used"}, resource_id=i)["submission"]
    v = world.rows("version")[0]["id"]
    for name, more in (("resource_submit", {}), ("resource_edit", {"title": "Other"}),
                       ("resource_version_new", {"changeNote": "x"}), ("resource_retire", {})):
        r = world.call(name, {**who, **more}, resource_id=i)
        assert r.status_code == 409 and "waiting" in r.json()["detail"], name
    (own,) = world.ok("resources_own", who)["resources"]
    assert own["status"] == "published" and own["submitted"], "members go on using it"
    assert world.ok("resources", {"person": MEMBER})["resources"]
    assert not world.ok("resources", {"person": MEMBER}, chapter="there")["resources"]
    (seen,) = world.ok("resource_queues", who)["submissions"]
    assert (seen["id"], seen["status"], seen["versionId"]) == (s["id"], "waiting", v)
    # Approved: the network's, the same resource, still on this chapter's list.
    world.ok("resource_rate", {"person": MEMBER, "stars": 4}, resource_id=i)
    run(world.store.decide(s["id"], "approved", {"chapter_id": world.ids["there"], "user_id": "z"}, "Good"))
    got = world.ok("resource", {"person": MEMBER}, resource_id=i, chapter="there")["resource"]
    assert got["owner"] == "central" and got["rating"]["count"] == 1 and got["version"] == 1
    assert world.ok("resources", {"person": PUBLIC})["resources"][0]["listed"]
    assert world.call("resource_edit", {**who, "title": "Ours"}, resource_id=i).status_code == 403
    assert world.ok("resource_queues", who)["submissions"][0]["decisionNote"] == "Good"


def test_a_draft_may_be_submitted_and_reads_as_submitted(world):
    i, v = _draft(world)
    who = {"person": COMMITTEE}
    assert world.call("resource_submit", {**who, "versionId": v}, resource_id=i).status_code == 409
    world.file(i, v)
    assert world.call("resource_submit", who, resource_id=i).status_code == 404, "no current version to submit"
    s = world.ok("resource_submit", {**who, "versionId": v}, resource_id=i)["submission"]
    assert world.ok("resource_own", who, resource_id=i)["resource"]["status"] == "submitted"
    assert not world.ok("resources", {"person": MEMBER})["resources"]
    at = {"resource_id": i, "version_id": v}
    for name, more in (("resource_upload", {"contentType": PDF, "size": 9}), ("resource_publish", {}),
                       ("resource_summary", {"summary": "x"})):
        assert world.call(name, {**who, **more}, **at).status_code == 409, name
    run(world.store.decide(s["id"], "returned", {"chapter_id": world.ids["there"]}, "Say more"))
    assert world.ok("resource_own", who, resource_id=i)["resource"]["status"] == "draft"


# --- suggestions ----------------------------------------------------------------------------


def test_a_members_suggestion(world):
    other = {**MEMBER, "userId": "u-bob"}
    s = world.ok("resource_suggest", {"person": MEMBER, "title": "Mine", "note": "I use it",
                                      "audience": "public"})
    at = {"resource_id": s["resourceId"], "version_id": s["versionId"]}
    assert world.store.rows["resource"][s["resourceId"]]["audience"] == "members"
    assert world.ok("resource_upload", {"person": MEMBER, "contentType": PDF, "size": 9}, **at)
    for person in (other, CLIENT):
        assert world.call("resource_upload", {"person": person, "contentType": PDF, "size": 9},
                          **at).status_code in (403, 404)
        assert world.call("resource_own", {"person": person}, resource_id=s["resourceId"]).status_code in (403, 404)
    assert len(world.ok("resources_own", {"person": MEMBER})["resources"]) == 1
    assert world.ok("resources_own", {"person": other})["resources"] == []
    assert world.call("resource_suggest", {"person": CLIENT, "title": "x"}).status_code == 403
    (q,) = world.ok("resource_queues", {"person": COMMITTEE})["suggestions"]
    assert (q["title"], q["suggestionNote"], q["createdByUserId"]) == ("Mine", "I use it", "u-ann")
    decide = {"person": COMMITTEE, "decision": "declined"}
    assert world.call("resource_suggestion_decide", decide, resource_id=s["resourceId"]).status_code == 400
    world.ok("resource_suggestion_decide", {**decide, "reply": "We have one"}, resource_id=s["resourceId"])
    assert world.call("resource_suggestion_decide", {**decide, "reply": "x"},
                      resource_id=s["resourceId"]).status_code == 409
    mine = world.ok("resource_own", {"person": MEMBER}, resource_id=s["resourceId"])["resource"]
    assert (mine["suggestion"], mine["suggestionReply"]) == ("declined", "We have one")
    assert world.call("resource_upload", {"person": MEMBER, "contentType": PDF, "size": 9}, **at).status_code == 404


# --- the assistant, not built yet -----------------------------------------------------------


def test_the_assistant_is_not_available_yet(world):
    for person in (MEMBER, CLIENT):
        r = world.ok("resource_ask", {"person": person, "question": "A plan?", "questionLimit": 10})
        assert r["available"] is False and "not available yet" in r["message"]
    assert world.call("resource_ask", {"person": PUBLIC, "question": "A plan?"}).status_code == 403


def test_a_chapters_use_of_the_assistant_against_its_limit(world):
    now = datetime.now(timezone.utc)
    here = {"chapter_id": world.ids["here"], "person_kind": "client", "engagement_id": "eng-1",
            "kind": "question"}
    for cost, at, more in ((19.99, now, {}), (50, now - timedelta(days=40), {}),
                           (50, now, {"chapter_id": world.ids["there"]})):
        run(world.store.add("ai_use", {**here, "cost": cost, "at": at, **more}))
    assert world.ok("resource_usage") == {**world.ok("resource_usage"), "limit": 0.0, "spent": 19.99,
                                          "warning": False, "month": f"{now:%Y-%m}"}
    run(world.store.set_chapter(world.ids["here"], {"monthly_limit": 25.0}))
    assert world.ok("resource_usage")["warning"] is False
    run(world.store.add("ai_use", {**here, "cost": 0.01, "at": now}))
    assert world.ok("resource_usage")["warning"] is True


# --- odd requests ---------------------------------------------------------------------------


def test_a_request_must_say_who_is_asking(world):
    for person in (None, "member", {}, {"kind": "admin"}, {"kind": ["member"]}, {"kind": "member"},
                   {"kind": "member", "userId": "Ann Member"}, {"kind": "member", "userId": 7}):
        assert world.call("resources", {"person": person}).status_code == 400, person


def test_an_id_that_cannot_be_one_is_unknown_and_never_reaches_the_database(world):
    r = world.http.post(contract.PREFIX + "/resources/%00", json={"person": MEMBER},
                        headers={"Authorization": f"Bearer {world.tokens['here']}"})
    assert r.status_code == 404 and r.json()["detail"] == service.NOT_FOUND
    i = world.resource("Plan")
    for bad in ("\x00", {"a": 1}, "x" * 100):
        assert world.call("resource_open", {"person": COMMITTEE, "versionId": bad},
                          resource_id=i).status_code == 404


# --- the store: the same checks against Postgres in test_central_resources_store_pg.py ------


async def _store_body(s):
    here, there, who = "c-here", "c-there", {"chapter_id": "c-here", "user_id": "u", "name": "Cora"}
    judge = {"chapter_id": "c-there", "user_id": "z", "name": "Zed"}

    async def resource(title, owner=here, **more):
        return (await s.add("resource", {"owner": owner, "title": title, "audience": "members",
                                         "created_at": T0, **more}))["id"]

    async def version(rid, passed=True, **more):
        v = await s.add("version", {"resource_id": rid, "created_at": T0, "change_note": "x", **more})
        f = await s.add_file({"resource_id": rid, "version_id": v["id"], "role": "main", "size": 5,
                              "state": "passed" if passed else "waiting", "content_type": PDF,
                              "created_at": T0})
        return v["id"], f["id"]

    one, two = await resource("One"), await resource("Two", owner=CENTRAL)
    (row,) = await s.catalogue(here, resource_id=one)
    assert row["status"] == "draft" and row["listed"] is False and row["version_number"] is None
    assert (row["rating_average"], row["rating_count"], row["summary"]) == (0, 0, "")
    # Versions: a number only when approved, one file in use, nothing after approval.
    v1, f1 = await version(one, passed=False, summary="First")
    for work in (s.publish(one, v1, who), s.submit({"resource_id": one, "version_id": v1,
                                                    "chapter_id": here, "submitted_at": T0})):
        with pytest.raises(resource_store.Conflict, match="check"):
            await work
    (claimed,) = await s.claim_files(T0, T0 + timedelta(minutes=5))
    assert claimed["id"] == f1 and await s.claim_files(T0, T0 + timedelta(minutes=5)) == []
    assert [f["id"] for f in await s.claim_files(T0 + timedelta(minutes=6), T0 + timedelta(minutes=9))] == [f1]
    assert not await s.change("file", f1, {"state": "passed"}, state="uploading")
    assert await s.change("file", f1, {"state": "passed"}, state="waiting")
    # What a file left in the storage, for the sweep: never a waiting one's.
    day = T0 + timedelta(days=1)
    for n, (state, keys) in enumerate((("waiting", ("a", "b", "c")), ("uploading", ("a", "", "")), ("passed", ("a", "", "c")),
                                       ("refused", ("", "b", "")), ("replaced", ("", "", "c")),
                                       ("passed", ("", "", "c")), ("refused", ("", "", "")))):
        x = (await s.add("version", {"resource_id": two, "created_at": T0}))["id"]
        await s.add_file({"resource_id": two, "version_id": x, "role": "main", "size": 5, "state": state,
                          "content_type": PDF, "created_at": T0 + timedelta(minutes=n),
                          **dict(zip(("incoming_key", "held_key", "storage_key"), keys))})
    assert [f["state"] for f in await s.leftover_files(day)] == ["uploading", "passed", "refused", "replaced"]
    assert [f["state"] for f in await s.leftover_files(T0)] == ["refused", "replaced"]
    assert len(await s.leftover_files(day, limit=1)) == 1
    v2, _ = await version(one, summary="Second")
    await s.publish(one, v2, who, now=T0)
    await s.publish(one, v1, who, now=T0 + timedelta(days=1))
    (row,) = await s.catalogue(here, resource_id=one)
    assert (row["current_version_id"], row["version_number"], row["summary"]) == (v1, 2, "First")
    assert (row["content_type"], row["size"]) == (PDF, 5) and (await s.get("version", v2))["number"] == 1
    assert (await s.get("version", v1))["approved_by_name"] == "Cora"
    with pytest.raises(resource_store.Conflict):
        await s.publish(one, v2, who)
    with pytest.raises(resource_store.Conflict):
        await s.add_file({"resource_id": one, "version_id": v1, "role": "main", "state": "passed",
                          "content_type": PDF, "size": 1, "created_at": T0})
    # The list: one entry at a time, each kept.
    assert [await s.set_listed(here, one, x, who) for x in (True, True, False, False, True)] == [
        True, False, True, False, True]
    assert len(await s.find("listing", resource_id=one)) == 2
    assert len(await s.find("listing", resource_id=one, ended_at=None)) == 1
    assert (await s.catalogue(here, resource_id=one))[0]["listed"] is True
    assert (await s.catalogue(there, resource_id=one))[0]["listed"] is False
    # Ratings: one per person.
    ann = {"chapter_id": here, "person_kind": "member", "person_id": "u-ann", "engagement_id": ""}
    cli = {"chapter_id": here, "person_kind": "client", "person_id": "con", "engagement_id": "eng"}
    for person, stars in ((ann, 1), (ann, 5), (cli, 2)):
        await s.rate(one, person, stars)
    (row,) = await s.catalogue(here, resource_id=one)
    assert (row["rating_average"], row["rating_count"]) == (3.5, 2)
    # Submissions: one waiting, never decided by the chapter that sent it, once.
    sent = {"resource_id": one, "version_id": v1, "chapter_id": here, "submitted_at": T0}
    sub = (await s.submit(sent))["id"]
    with pytest.raises(resource_store.Conflict, match="waiting"):
        await s.submit(sent)
    v3 = (await s.add("version", {"resource_id": one, "created_at": T0}))["id"]
    with pytest.raises(resource_store.Conflict, match="waiting"):
        await s.add_file({"resource_id": one, "version_id": v3, "role": "main", "state": "uploading",
                          "content_type": PDF, "size": 1, "created_at": T0})
    with pytest.raises(resource_store.Conflict, match="own chapter"):
        await s.decide(sub, "approved", who)
    assert (await s.get("submission", sub))["status"] == "waiting"
    done = await s.decide(sub, "approved", judge, "Good")
    assert (done["status"], done["decided_by_name"], done["decision_note"]) == ("approved", "Zed", "Good")
    with pytest.raises(resource_store.Conflict, match="already"):
        await s.decide(sub, "declined", judge)
    (row,) = await s.catalogue(there, resource_id=one)
    assert row["owner"] == CENTRAL and row["version_number"] == 2 and row["status"] == "published"
    # Links: the same Contact's earlier one stops; another's does not.
    link = {"chapter_id": here, "engagement_id": "eng", "contact_id": "con", "sent_at": T0}
    a = await s.add_link({**link, "token_hash": "a" * 64})
    b = await s.add_link({**link, "token_hash": "b" * 64, "contact_id": "other"})
    c = await s.add_link({**link, "token_hash": "c" * 64})
    assert [(await s.get("link", x["id"]))["status"] for x in (a, b, c)] == ["off", "active", "active"]
    assert [x["id"] for x in await s.find("link", token_hash="c" * 64, chapter_id=here)] == [c["id"]]
    # Who opened what, and a person taken out of it with every count kept (RD5).
    for n, person in enumerate((ann, cli, {**cli, "person_id": "other"}, ann)):
        await s.add("access", {"at": T0 + timedelta(minutes=n), **person, "resource_id": one,
                               "version_id": v1, "action": "view"})
    got = await s.accesses(here, engagement_id="eng")
    assert [(x["person_id"], x["title"], x["version_number"]) for x in got] == [("other", "One", 2),
                                                                                ("con", "One", 2)]
    assert len(await s.accesses(here, user_id="u-ann")) == 2 and not await s.accesses(there, user_id="u-ann")
    await s.add("flag", {"resource_id": one, "version_id": v1, **ann, "note": "x", "created_at": T0})
    await s.rate(two, ann, 3)
    assert await s.forget_person(here, "member", "u-ann") == 2
    assert await s.forget_person(here, "member", "u-ann") == 0 and await s.forget_person(here, "public", "") == 0
    assert not await s.accesses(here, user_id="u-ann") and len(await s.find("access")) == 4
    assert not await s.find("flag", person_id="u-ann") and not await s.find("rating", person_id="u-ann")
    assert (await s.catalogue(here, resource_id=one))[0]["rating_count"] == 2
    # What the assistant cost: a month, a chapter, an engagement.
    for at, cost in ((T0, 0.5), (T0 + timedelta(days=1), 0.25), (T0 - timedelta(days=2), 9)):
        await s.add("ai_use", {"at": at, **cli, "kind": "question", "cost": cost})
    assert await s.spent(here, T0) == 0.75 and await s.spent(there, T0) == 0
    assert await s.questions(here, "eng", T0) == 2 and await s.questions(here, "x", T0) == 0
    await s.set_chapter(here, {"monthly_limit": 25.0})
    await s.set_chapter(here, {"warned_month": "2026-12"})
    kept = await s.get("chapter", here)
    assert (kept["monthly_limit"], kept["warned_month"]) == (25.0, "2026-12")


async def test_the_store():
    await _store_body(MemoryResourceStore())


# --- the migration, the reset and the switch ------------------------------------------------


def test_the_nightly_reset_keeps_the_library_and_empties_what_names_a_crm_record():
    from core.sandbox_reset import KEEP_TABLES, RESET_TABLES

    tables = {t.name for t, _ in resource_store.TABLES.values()}
    emptied = {f"central_resource_{x}" for x in ("link", "access", "rating", "flag")}
    assert tables & set(RESET_TABLES) == emptied and tables - emptied <= KEEP_TABLES
    # A file's record is never emptied: the bucket keeps the file.
    assert "central_resource_file" in KEEP_TABLES


def test_the_migration_makes_every_table():
    text = (Path(__file__).parents[1] / "alembic/versions/0077_central_resources.py").read_text()
    assert 'revision = "0077_central_resources"' in text and len("0077_central_resources") <= 32
    assert 'down_revision = "0076_home_reminder_dismissal"' in text
    for t, _ in resource_store.TABLES.values():
        assert f'"{t.name}"' in text, t.name


def test_the_switch_is_off_by_default():
    assert Settings(_env_file=None).central_resources is False
