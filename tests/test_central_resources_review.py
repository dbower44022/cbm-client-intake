"""The Resources tab of the central system (#158,
prds/158-resources-design-plan.md, task 6), through its endpoints: who may do
what, the decision on a submission, a revision, flags, categories, a chapter's
limit (RD7) and a person's history (RD5)."""

from __future__ import annotations

import json
import re
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from central.resources import editor_router, files, review, router, service, summary
from central.resources.store import CENTRAL, now_utc
from tests.test_central_resources import (CLIENT, COMMITTEE, MEMBER, MINE, PDF, T0, UNKNOWN, VIDEO, VTT,  # noqa: F401
                                          World, _clear, _send, run)
from tests.test_central_resources_uploads import Claude

API = "/central/api/resources"
GONE = 404
ROLES = {"committee": ["committee"], "admin": ["administrator"], "support": ["support"], "member": [],
         "trainer": ["trainer"]}


class Desk(World):
    """The world of task 3, with people signed in to the central screens: each
    named by a role and a chapter."""

    def __init__(self, monkeypatch, **env):
        super().__init__(monkeypatch, **env)
        self.browsers = {}

    def as_(self, role="committee", chapter="there"):
        key = f"u-{role}"
        if (role, chapter) not in self.browsers:
            r = self.http.post("/central/api/v1/handoff", json={"userId": key, "name": f"{role.title()} {chapter.title()}"},
                               headers={"Authorization": f"Bearer {self.tokens[chapter]}"})
            client = TestClient(self.http.app, base_url="https://central.example.org")
            assert client.get(r.json()["url"], follow_redirects=False).status_code == 303
            run(self.people.set_roles(self.ids[chapter], key, ROLES[role], by="Ada"))
            self.browsers[role, chapter] = client
        return self.browsers[role, chapter]

    def ask(self, method, path, body=None, **who):
        client = self.as_(**who)
        return client.get(API + path) if method == "GET" else client.post(API + path, json=body or {})

    def read(self, path, **who):
        r = self.ask("GET", path, **who)
        assert r.status_code == 200, r.text
        return r.json()

    def do(self, path, body=None, **who):
        r = self.ask("POST", path, body, **who)
        assert r.status_code == 200, r.text
        return r.json()

    def refused(self, path, body=None, **who):
        r = self.ask("POST", path, body, **who)
        assert r.status_code >= 400, r.text
        return r.status_code, r.json()["detail"]

    def submitted(self, title="Plan", *, chapter="here", summary="What it holds.", kind=PDF, versions=0, **more):
        """A chapter's draft with a new version, submitted. Answers the
        submission's, the resource's and the version's ids."""
        rid = self.resource(title, owner=chapter, versions=versions, status="published" if versions else "draft", **more)
        v = run(self.store.add("version", {"resource_id": rid, "change_note": "New", "summary": summary,
                                           "summary_source": "person" if summary else "", "created_at": T0 + timedelta(days=9)}))
        self.file(rid, v["id"], kind=kind)
        s = self.ok("resource_submit", {"person": COMMITTEE, "versionId": v["id"], "note": "Please"},
                    chapter=chapter, resource_id=rid)["submission"]["id"]
        return s, rid, v["id"]

    def history(self):
        return [(h["action"], h) for h in self.people.history if h["category"] == service.CATEGORY]


@pytest.fixture
def desk(monkeypatch):
    return Desk(monkeypatch)


def ok(text="What it holds."):
    return {"summary": text, "basedOn": text}


# --- the switch, and who may do what -------------------------------------------------------------

ROUTES = [(m, r.path.removeprefix("/resources")) for r in editor_router.router.routes for m in r.methods]


def _path(path):
    return re.sub(r"\{\w+\}", UNKNOWN, path)


@pytest.mark.parametrize("env", [{"CENTRAL_RESOURCES": "false"}, {"CENTRAL_SERVICES": "false"}])
def test_switched_off_every_endpoint_answers_404_and_the_tab_is_not_offered(monkeypatch, env):
    d = Desk(monkeypatch)
    who = d.as_()
    assert who.get("/central/api/session").json()["resourcesOn"] is True
    from core.config import get_settings

    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    assert len(ROUTES) >= 30
    for method, path in ROUTES:
        r = d.ask(method, _path(path))
        assert r.status_code == 404 and "not switched on" in r.json()["detail"], path
    if "CENTRAL_RESOURCES" in env:
        assert who.get("/central/api/session").json()["resourcesOn"] is False


def test_each_endpoint_is_for_the_committee_or_the_administrator_and_for_nobody_else(desk):
    """Every endpoint but the overview refuses everyone who lacks its one role,
    before it says whether the thing asked about exists."""
    admin = {p for _, p in ROUTES if p.startswith(("/limits", "/person"))}
    assert len(admin) == 4
    outside = TestClient(desk.http.app, base_url="https://central.example.org")
    for method, path in ROUTES:
        assert outside.request(method, API + _path(path), json={}).status_code == 401, path
        if path == "":
            continue
        may = "admin" if path in admin else "committee"
        words = review.ADMIN_ONLY if path in admin else review.COMMITTEE_ONLY
        for role in ROLES:
            r = desk.ask(method, _path(path), role=role)
            if role == may:
                assert r.status_code != 403, (path, role, r.text)
            else:
                assert (r.status_code, r.json()["detail"]) == (403, words), (path, role)
    assert not desk.history()


def test_a_role_taken_away_ends_the_review_on_the_next_request(desk):
    s, *_ = desk.submitted()
    desk.read(f"/submissions/{s}")
    run(desk.people.set_roles(desk.ids["there"], "u-committee", [], by="Ada"))
    assert desk.ask("GET", f"/submissions/{s}").status_code == 403
    assert desk.refused(f"/submissions/{s}/approve", ok())[0] == 403


def test_a_chapters_request_never_makes_itself_the_central_committee(desk):
    rid = desk.resource("The network's", owner="central")
    person = {**COMMITTEE, "central": True, "owns": CENTRAL, "roles": ["committee"]}
    for name in ("resource_edit", "resource_retire", "resource_own", "resource_version_new"):
        r = desk.call(name, {"person": person, "title": "Mine", "changeNote": "x"}, resource_id=rid)
        assert r.status_code == 403 and r.json()["detail"] == service.CENTRAL_OWNED, name


# --- deciding a submission (RS4, RS16) -------------------------------------------------------------


@pytest.mark.parametrize("what", ["approve", "return", "decline", "summary"])
def test_nobody_decides_a_submission_of_their_own_chapter(desk, what):
    s, rid, v = desk.submitted(chapter="there")
    page = desk.read(f"/submissions/{s}")["submission"]
    assert page["ownChapter"] is True and page["mayDecide"] is False
    before = json.dumps(desk.store.rows, default=str)
    assert desk.refused(f"/submissions/{s}/{what}", {**ok(), "note": "No"}) == (403, review.OWN_CHAPTER)
    assert json.dumps(desk.store.rows, default=str) == before and not [h for h in desk.history() if "Submit" not in h[0]]
    # They may read it, and a member of another chapter decides it.
    assert desk.do(f"/submissions/{s}/open")["secretLink"]["url"]
    assert desk.do(f"/submissions/{s}/{what}", {**ok(), "note": "No"}, chapter="here")


def test_an_approved_submission_is_the_networks_on_a_chapters_next_request(desk):
    s, rid, v = desk.submitted("Cash flow", audience="clients", versions=1)
    assert desk.call("resource", {"person": MEMBER}, chapter="there", resource_id=rid).status_code == GONE
    got = desk.do(f"/submissions/{s}/approve", {"summary": "Better words.", "basedOn": "What it holds.", "note": "Thanks"})
    assert got["submission"]["status"] == "approved" and got["submission"]["mayDecide"] is False
    shown = desk.ok("resource", {"person": MEMBER}, chapter="there", resource_id=rid)["resource"]
    assert (shown["version"], shown["owner"], shown["summary"]) == (2, "central", "Better words.")
    assert desk.ok("resource", {"person": CLIENT}, resource_id=rid)["resource"]["version"] == 2
    told = desk.ok("resource_queues", {"person": COMMITTEE})["submissions"][0]
    assert (told["status"], told["decisionNote"]) == ("approved", "Thanks")
    (_, entry), = [h for h in desk.history() if h[0] == "Approve a submission"]
    assert entry["details"]["chapter"] == "Here" and "Committee There" in entry["actor_name"]
    assert entry["details"]["fields"] == {"status": {"from": "waiting", "to": "approved"}}


@pytest.mark.parametrize("what, status", [("return", "returned"), ("decline", "declined")])
def test_a_returned_or_declined_resource_is_the_chapters_again(desk, what, status):
    s, rid, v = desk.submitted("Secret title", description="Secret words", summary="Secret summary")
    assert desk.refused(f"/submissions/{s}/{what}", {"note": "  "})[0] == 400, "the chapter is told why"
    got = desk.do(f"/submissions/{s}/{what}", {"note": "Take the bank's name out"})["submission"]
    assert (got["status"], got["decisionNote"], got["version"]) == (status, "Take the bank's name out", None)
    assert desk.ok("resource_queues", {"person": COMMITTEE})["submissions"][0]["status"] == status
    assert desk.store.rows["resource"][rid]["owner"] == desk.ids["here"]
    # Nothing of it is open to the Committee any more.
    for path in (f"/submissions/{s}", "/submissions", "/library"):
        text = desk.ask("GET", path).text
        assert "Secret words" not in text and "Secret summary" not in text and v not in text, path
    assert desk.refused(f"/submissions/{s}/open") == (409, review.CLOSED)
    assert desk.refused(f"/library/{rid}/open", {"versionId": v})[0] == 404
    assert {h[0] for h in desk.history()} >= {f"{what.title()} a submission"}


def test_a_submission_is_decided_once(desk):
    s, *_ = desk.submitted()
    desk.do(f"/submissions/{s}/decline", {"note": "No"})
    for what in ("approve", "return", "decline", "summary"):
        assert desk.refused(f"/submissions/{s}/{what}", {**ok(), "note": "Yes"}) == (409, review.CLOSED)
    assert len([h for h in desk.history() if "submission" in h[0]]) == 1


def test_the_committee_never_reads_a_chapters_resource_that_was_not_submitted(desk):
    rid = desk.resource("A chapter's own", versions=2)
    (v, *_) = [x["id"] for x in desk.rows("version") if x["resource_id"] == rid]
    assert "A chapter's own" not in desk.ask("GET", "/library").text + desk.ask("GET", "/submissions").text
    assert desk.ask("GET", f"/library/{rid}").status_code == 404
    for path in (f"/library/{rid}/{x}" for x in ("open", "edit", "retire", "versions")):
        assert desk.refused(path, {"versionId": v, "title": "x", "changeNote": "x"}) == (404, service.NOT_FOUND), path


# --- the file, its transcript and its summary --------------------------------------------------------


def test_the_file_opens_by_a_link_that_expires_and_is_recorded_first(desk, monkeypatch):
    s, rid, v = desk.submitted()
    link = desk.do(f"/submissions/{s}/open")["secretLink"]
    assert desk.get(link["url"]).content == b"the file of " + v.encode() and link["seconds"] == 300
    (a,) = desk.rows("access")
    assert (a["person_id"], a["chapter_id"], a["version_id"], a["action"]) == (
        "u-committee", desk.ids["there"], v, "download")
    desk.files.clock.now += 301
    assert desk.get(link["url"]).status_code == 403

    async def broken(*a, **k):
        raise RuntimeError

    monkeypatch.setattr(service, "_record", broken)
    r = desk.ask("POST", f"/submissions/{s}/open")
    assert r.status_code == 503 and "X-Amz" not in r.text


def test_a_signed_address_is_kept_out_of_a_defect_report(desk):
    """``busy.js`` hides a value whose name says *secret*, and so does the central system."""
    from central.reports import mask_secrets

    s, rid, _ = desk.submitted()
    assert list(desk.do(f"/submissions/{s}/open")) == ["secretLink"]
    js = (Path(__file__).parent.parent / "frontend/shared/busy.js").read_text()
    pattern = re.search(r"var SECRET_KEY = /(.+?)/i;", js)[1]
    assert re.search(pattern, "secretLink", re.I) and re.search(pattern, "secretUpload", re.I)
    assert "abc" not in mask_secrets('{"secretLink": "abc"}')


@pytest.mark.parametrize("transcript, said", [(None, True), ("passed", False)])
def test_a_video_without_a_transcript_says_so(desk, transcript, said):
    s, rid, v = desk.submitted(kind=VIDEO)
    if transcript:
        key = files.file_key(rid, v)
        desk.store._new("file", {"resource_id": rid, "version_id": v, "role": "transcript", "state": transcript,
                                 "storage_key": key, "content_type": VTT, "size": 5, "created_at": T0})
    version = desk.read(f"/submissions/{s}")["submission"]["version"]
    assert version["type"] == "video" and version["noTranscript"] is said
    assert desk.read(f"/submissions/{desk.submitted('A file')[0]}")["submission"]["version"]["noTranscript"] is False


def test_a_summary_is_needed_and_the_one_approved_is_the_one_read(desk):
    s, rid, v = desk.submitted(summary="")
    assert desk.refused(f"/submissions/{s}/approve", {"summary": " ", "basedOn": ""}) == (409, review.NO_SUMMARY)
    assert desk.do(f"/submissions/{s}/summary", {"summary": "First", "basedOn": ""})["summary"] == "First"
    # A colleague changes it while this page is open.
    desk.store.rows["version"][v]["summary"] = "Theirs"
    for path in ("approve", "summary"):
        assert desk.refused(f"/submissions/{s}/{path}", ok("First")) == (409, review.SUMMARY_CHANGED)
    assert desk.store.rows["version"][v]["summary"] == "Theirs" and desk.store.rows["submission"][s]["status"] == "waiting"
    desk.do(f"/submissions/{s}/approve", ok("Theirs"))
    assert [h[0] for h in desk.history()].count("Change a summary") == 1


def test_claudes_draft_is_asked_for_kept_and_counted_against_the_reviewers_chapter(desk, monkeypatch):
    from core.config import get_settings

    s, rid, v = desk.submitted(summary="", versions=1)
    got = desk.do(f"/submissions/{s}/summary", {"draft": True})
    assert got["drafted"] is False and got["message"] == summary.NO_KEY
    monkeypatch.setenv("RESOURCES_ASSISTANT_DEFAULT_BUDGET", "5")
    get_settings.cache_clear()
    router.use_claude(Claude())
    try:
        for f in desk.rows("file"):
            f["size"] = len(desk.files.files[f["storage_key"]][0])
        got = desk.do(f"/submissions/{s}/summary", {"draft": True})
        # The version submitted may be one the chapter has already published.
        run(desk.store.change("version", v, {"number": 2, "summary": "", "summary_source": ""}))
        again = desk.do(f"/submissions/{s}/summary", {"draft": True})
    finally:
        router.use_claude(None)
    assert got["drafted"] and again["drafted"] and desk.store.rows["version"][v]["summary"] == "A guide to planning."
    assert {u["chapter_id"] for u in desk.rows("ai_use")} == {desk.ids["there"]}
    assert desk.read(f"/submissions/{s}")["submission"]["version"]["summarySource"] == "assistant"
    assert "Draft a summary" in [h[0] for h in desk.history()]


# --- a revision of one of the network's resources (RS5) ------------------------------------------------


@pytest.fixture
def central(desk):
    """One of the network's resources with a revision started."""
    desk.rid = desk.resource("Ethics", owner="central", audience="clients", from_chapter_id=desk.ids["here"])
    page = desk.do(f"/library/{desk.rid}/versions", {"changeNote": "New wording"})["resource"]
    desk.vid = page["drafts"][0]["id"]
    desk.at = f"/library/{desk.rid}/versions/{desk.vid}"
    return desk


def _sent(desk, kind=PDF, role="main", data=b"%PDF"):
    up = desk.do(f"{desk.at}/upload", {"contentType": kind, "size": len(data), "role": role})["secretUpload"]
    assert _send(desk, up, data).status_code == 200
    desk.do(f"{desk.at}/uploaded", {"fileId": up["fileId"]})
    return desk.store.rows["file"][up["fileId"]]


def _passed(desk, f):
    f.update(state="passed", storage_key=files.file_key(desk.rid, desk.vid))


def test_a_published_revision_is_what_every_chapter_shows_on_its_next_request(central):
    d = central
    f = _sent(d)
    assert f["state"] == "waiting"
    assert d.refused(f"{d.at}/publish", {"summary": "New", "basedOn": ""})[0] == 409, "not checked yet"
    _passed(d, f)
    seen = lambda chapter: d.ok("resource", {"person": MEMBER}, chapter=chapter, resource_id=d.rid)["resource"]  # noqa: E731
    assert seen("here")["version"] == 1
    page = d.do(f"{d.at}/publish", {"summary": "New words", "basedOn": d.store.rows["version"][d.vid]["summary"]})["resource"]
    assert page["version"] == 2 and page["drafts"] == []
    for chapter in ("here", "there"):
        assert (seen(chapter)["version"], seen(chapter)["summary"]) == (2, "New words")
    entry = dict(d.history())["Publish a revision"]
    assert entry["details"]["fields"] == {"version": {"from": 1, "to": 2}}
    assert d.refused(f"{d.at}/publish", ok("New words"))[0] == 409


def test_a_refused_transcript_blocks_publishing_until_it_is_replaced_or_removed(central):
    d = central
    _passed(d, _sent(d, VIDEO))
    bad = _sent(d, VTT, "transcript", b"WEBVTT")
    bad.update(state="refused", message="Not text.")
    body = {"summary": "S", "basedOn": ""}
    assert d.refused(f"{d.at}/publish", body)[0] == 409
    assert d.refused(f"{d.at}/remove-file", {"fileId": UNKNOWN})[0] == 404
    d.do(f"{d.at}/summary", body)
    page = d.do(f"{d.at}/remove-file", {"fileId": bad["id"]})["resource"]
    assert [f["role"] for f in page["drafts"][0]["files"]] == ["main"] and page["drafts"][0]["noTranscript"] is True
    assert bad["state"] == "replaced", "the worker deletes what it left"
    assert d.refused(f"{d.at}/remove-file", {"fileId": bad["id"]})[0] == 404
    assert d.do(f"{d.at}/publish", ok("S"))["resource"]["version"] == 2
    main = next(f for f in d.rows("file") if f["version_id"] == d.vid and f["role"] == "main")
    assert d.refused(f"{d.at}/remove-file", {"fileId": main["id"]})[0] == 409 and main["state"] == "passed"


def test_one_revision_at_a_time_and_its_text_can_be_changed(central):
    d = central
    assert d.refused(f"/library/{d.rid}/versions", {"changeNote": "Another"}) == (409, review.ONE_DRAFT)
    d.do(f"{d.at}/edit", {"changeNote": "Clearer wording"})
    assert d.store.rows["version"][d.vid]["change_note"] == "Clearer wording"
    assert dict(d.history())["Edit a revision"]["details"]["fields"] == {
        "what changed": {"from": "New wording", "to": "Clearer wording"}}
    assert d.refused(f"{d.at}/edit", {"changeNote": ""})[0] == 400


def test_the_details_and_retiring(central):
    d = central
    page = d.do(f"/library/{d.rid}/edit", {"audience": "members", "title": "Ethics for mentors"})["resource"]
    assert (page["audience"], page["title"]) == ("members", "Ethics for mentors")
    assert d.call("resource", {"person": CLIENT}, resource_id=d.rid).status_code == GONE, "RD8, at once"
    d.do(f"/library/{d.rid}/retire")
    assert d.call("resource", {"person": MEMBER}, resource_id=d.rid).status_code == GONE
    page = d.read(f"/library/{d.rid}")["resource"]
    assert page["status"] == "retired" and page["retiredBy"] == "Committee There" and page["versions"]
    for path in ("edit", "retire", "versions"):
        assert d.refused(f"/library/{d.rid}/{path}", {"title": "x", "changeNote": "x"})[0] == 409, path
    # Any version still opens here, and nowhere else.
    assert d.do(f"/library/{d.rid}/open", {"versionId": page["currentVersionId"]})["secretLink"]["url"]
    assert {"Edit a resource", "Retire a resource"} <= set(dict(d.history()))


# --- flags and categories ----------------------------------------------------------------------------------


def test_flags_on_the_networks_resources_are_the_committees_to_answer(desk):
    ours, theirs = desk.resource("Ours", owner="central"), desk.resource("Theirs")
    for rid in (ours, theirs):
        desk.ok("resource_flag", {"person": MEMBER, "note": f"Wrong in {rid}"}, resource_id=rid)
    (f,) = desk.read("/flags")["flags"]
    assert (f["title"], f["chapter"], f["personKind"], f["status"]) == ("Ours", "Here", "member", "open")
    assert "u-ann" not in json.dumps(f) and desk.read("")["openFlags"] == 1
    other = next(x["id"] for x in desk.rows("flag") if x["resource_id"] == theirs)
    answer = {"status": "fixed", "reply": "Corrected"}
    assert desk.refused(f"/flags/{other}/decide", answer) == (404, service.NO_FLAG)
    assert desk.refused(f"/flags/{f['id']}/decide", {"status": "fixed"})[0] == 400
    desk.do(f"/flags/{f['id']}/decide", answer)
    assert desk.refused(f"/flags/{f['id']}/decide", answer)[0] == 409
    assert desk.ok("resource", {"person": MEMBER}, resource_id=ours)["resource"]["yourFlags"][0]["reply"] == "Corrected"
    assert "Answer a flag" in dict(desk.history())
    # Its own committee answers the other, and never this one.
    assert desk.call("resource_flag_decide", {"person": COMMITTEE, **answer}, flag_id=f["id"]).status_code == 404
    assert desk.ok("resource_flag_decide", {"person": COMMITTEE, **answer}, flag_id=other)


def test_the_category_list_as_every_chapter_offers_it(desk):
    def offered():
        return [c["name"] for c in desk.ok("resource_categories")["categories"]]

    for name in ("Money", "Hiring"):
        desk.do("/categories", {"name": name, "description": "x"})
    assert desk.refused("/categories", {"name": "money "})[0] == 409
    assert offered() == ["Planning", "Money", "Hiring"]
    ids = {c["name"]: c["id"] for c in desk.read("/categories")["categories"]}
    desk.do(f"/categories/{ids['Hiring']}/move", {"by": -1})
    assert offered() == ["Planning", "Hiring", "Money"]
    assert desk.refused(f"/categories/{ids['Planning']}/move", {"by": -1})[0] == 409
    assert desk.refused(f"/categories/{ids['Money']}/move", {"by": 5})[0] == 400
    desk.do(f"/categories/{ids['Hiring']}/edit", {"name": "People", "description": "x"})
    rid = desk.resource("Uses it")
    got = desk.do(f"/categories/{ids['Planning']}/retire")["categories"]
    assert offered() == ["People", "Money"]
    assert (got[-1]["name"], got[-1]["retired"], got[-1]["used"]) == ("Planning", True, 1)
    assert desk.ok("resource", {"person": MEMBER}, resource_id=rid)["resource"]["category"] == "Planning", "it keeps it"
    assert desk.refused(f"/categories/{ids['Planning']}/retire")[0] == 409
    desk.do(f"/categories/{ids['Planning']}/restore")
    assert "Planning" in offered()
    assert [h[0] for h in desk.history()] == ["Add a category"] * 2 + [
        "Move a category", "Edit a category", "Retire a category", "Bring back a category"]


# --- the administrator's part ---------------------------------------------------------------------------------


def test_a_chapters_monthly_limit(desk, monkeypatch):
    from core.config import get_settings

    monkeypatch.setenv("RESOURCES_ASSISTANT_DEFAULT_BUDGET", "25")
    get_settings.cache_clear()
    here = desk.ids["here"]
    run(desk.store.add("ai_use", {"at": now_utc(), "chapter_id": here, "person_kind": "member",
                                  "kind": "question", "cost": 9.0}))
    row = lambda: next(c for c in desk.read("/limits", role="admin")["chapters"] if c["id"] == here)  # noqa: E731
    assert (row()["limit"], row()["own"], row()["warning"]) == (25.0, False, False)
    desk.do(f"/limits/{here}", {"limit": 10}, role="admin")
    assert (row()["limit"], row()["own"], row()["warning"]) == (10.0, True, True)
    assert desk.ok("resource_usage")["limit"] == 10.0, "the chapter is held to it on its next request"
    assert desk.ok("resource_usage", chapter="there")["limit"] == 25.0
    r = desk.as_("admin").post(f"{API}/limits/{here}", content='{"limit": NaN}', headers={"Content-Type": "application/json"})
    assert r.status_code == 400
    for bad in (-1, "10", True, 10 ** 400, [1]):
        assert desk.refused(f"/limits/{here}", {"limit": bad}, role="admin")[0] == 400, bad
    assert desk.refused(f"/limits/{here}", {}, role="admin")[0] == 400
    assert desk.refused(f"/limits/{UNKNOWN}", {"limit": 1}, role="admin")[0] == 404
    desk.do(f"/limits/{here}", {"limit": None}, role="admin")
    assert (row()["limit"], row()["own"]) == (25.0, False)
    (_, entry), *_ = desk.history()
    assert entry["details"]["fields"] == {"monthly limit": {"from": 25.0, "to": 10.0}} and entry["details"]["chapter"] == "Here"


@pytest.mark.parametrize("kind, person, pid", [("member", MEMBER, "u-ann"), ("client", CLIENT, "con-1")])
def test_removing_a_persons_history_keeps_every_count(desk, kind, person, pid):
    rid = desk.resource("Plan", owner="central", audience="clients")
    other = {**MEMBER, "userId": "u-other"}
    for p in (person, other):
        desk.ok("resource", {"person": p}, resource_id=rid)
        desk.ok("resource_open", {"person": p}, resource_id=rid)
        desk.ok("resource_rate", {"person": p, "stars": 4}, resource_id=rid)
        desk.ok("resource_flag", {"person": p, "note": "Wrong"}, resource_id=rid)
    body = {"chapterId": desk.ids["here"], "kind": kind, "personId": pid}
    counts = {t: len(desk.rows(t)) for t in ("access", "rating", "flag")}
    before = desk.ok("resource", {"person": other}, resource_id=rid)["resource"]["rating"]
    counts["access"] += 1
    found = desk.do("/person", body, role="admin")["person"]
    assert (found["opened"], found["rated"], found["flagged"], found["liveLink"]) == (2, 1, 1, kind == "client")
    assert any(a["person_id"] == pid for a in desk.rows("access")), "finding removes nothing"
    for wrong in ({**body, "chapterId": desk.ids["there"]}, {**body, "kind": "client" if kind == "member" else "member"}):
        assert desk.refused("/person/remove", wrong, role="admin") == (404, review.NOTHING_RECORDED)
    for wrong in ({**body, "personId": ""}, {**body, "personId": "Ann Member"}, {**body, "kind": "public"}, {}):
        assert desk.refused("/person/remove", wrong, role="admin")[0] == 400
    desk.do("/person/remove", body, role="admin")
    for t in ("access", "rating", "flag"):
        assert len(desk.rows(t)) == counts[t] and pid not in [x["person_id"] for x in desk.rows(t)], t
        assert "u-other" in [x["person_id"] for x in desk.rows(t)], t
    assert desk.ok("resource", {"person": other}, resource_id=rid)["resource"]["rating"] == before
    assert desk.refused("/person", body, role="admin") == (404, review.NOTHING_RECORDED)
    (_, entry), = [h for h in desk.history() if h[0] == "Remove a person's history"]
    assert pid not in json.dumps(entry, default=str) and "2 opened, 1 rated, 1 flagged" in entry["summary"]


def test_every_action_is_in_the_central_history(desk):
    """Each address that changes something writes an entry: the test above and
    the ones before it name them. An endpoint added later is held to the same."""
    source = Path(editor_router.__file__).read_text()
    quiet = {"submission_open", "resource_open", "version_upload", "person_find"}   # an access record, or nothing changed
    for block in source.split("\n@_on(")[1:]:
        if block.startswith('"POST"'):
            name = re.search(r"async def (\w+)", block)[1]
            assert name in quiet or "desk.log(" in block or "await _decide(" in block, name


# --- the grids are on the grid standard (UI-31), as tests/test_grid_toolbar.py holds every converted page ---


def test_the_tab_writes_no_filter_control_count_or_drop_down_of_its_own():
    folder = Path(__file__).parent.parent / "central/frontend"
    html, js = (folder / "index.html").read_text(), (folder / "resources.js").read_text()
    part = html[html.index("<!-- The Resources tab"):html.index('<div id="resPage"')]
    for banned in ("<select", "<details", "<input", "Previous", "▾", "aria-haspopup", "cs__empty"):
        assert banned not in part, banned
    code = js[js.index("// --- the grids"):js.index("// --- the parts")]
    for banned in ('el("select"', 'el("input"', "localStorage", '"Clear', '"Reset', "wireMenu(", 'kind: "long"', "wide:", "many:"):
        assert banned not in code, banned
    assert "toolbar: " in code and "fit: true" in code
    for name in ("resSubmissions", "resLibrary", "resFlags", "resCategories", "resLimits"):
        for what in ("Part", "Bar", "Actions", "Grid", "Rows"):
            assert f'id="{name}{what}"' in part


def test_no_button_of_the_tab_is_disabled_and_no_browser_dialog_is_used():
    js = (Path(__file__).parent.parent / "central/frontend/resources.js").read_text()
    for banned in (".disabled", "window.confirm", "alert(", "prompt(", "beforeunload", "innerHTML = \"<"):
        assert banned not in js, banned
