"""Shared email templates on the central system
(prds/179-review-email-templates-plan.md, task 4; RT1, RT4, RT5, RT8): the
Marketing role, the review through the tab's own routes, the chapter API at
1.8 behind CENTRAL_TEMPLATES, and the loading of the starting templates."""

from __future__ import annotations

import base64
import inspect
import io
import re
from datetime import timedelta
from pathlib import Path

import pytest

from central import access, contract
from central.templates import service, starting
from central.templates import store as template_store
from comms.template_drafts import now
from core.config import Settings, get_settings
from scripts import import_templates_to_central as script
from tests.test_central_signin import DOUG, MARK, World, _clear, run  # noqa: F401 — _clear is a fixture

ROOT = Path(__file__).resolve().parent.parent
API = "/central/api/email-templates"
ANN = {"userId": "u-ann", "userName": "ann", "name": "Ann Author", "email": "ann@example.org"}


class Room(World):
    """The central system with the switch on and two people in the Marketing role."""

    def __init__(self, monkeypatch):
        monkeypatch.setenv("CENTRAL_TEMPLATES", "true")
        super().__init__(monkeypatch)
        self.stores = template_store.memory_stores()
        template_store.use(self.stores)
        self.seats = {}
        for who in (ANN, MARK, DOUG):
            self.seats[who["userId"]] = self.browser(who)
        self.role(ANN, ["marketing"])
        self.role(MARK, ["marketing"])
        self.role(DOUG, ["administrator"])

    def role(self, who, roles):
        run(self.people.set_roles(self.chapter_id, who["userId"], roles, by="Ada"))

    def call(self, who, method, path, body=None, status=200):
        r = self.seats[who["userId"]].request(method, API + path, json=body)
        assert r.status_code == status, r.text
        return r.json() if status == 200 else r.json()["detail"]

    def draft(self, who=ANN, template_id="", **fields):
        mark = self.call(who, "GET", f"/templates/{template_id}")["mark"] if template_id else ""
        if not template_id:
            fields = {"name": "Welcome", "subject": "Hi", "body": "<p>Hello</p>", **fields}
        return self.call(who, "POST", "/drafts", {"templateId": template_id, "mark": mark, "fields": fields})["draft"]

    def act(self, who, d, what, status=200, **more):
        got = self.call(who, "POST", f"/drafts/{d['id']}/{what}", {"version": d["version"], **more}, status)
        return got if status != 200 else got.get("draft") or got

    def release(self, d):
        d = self.act(MARK, self.act(ANN, d, "send"), "approve")
        return self.act(MARK, d, "release")

    def ask(self, name, body=None, file_id="", token=None, **headers):
        from core.crypto import SecretCipher
        from tests.test_central_signin import KEY

        token = token or SecretCipher(KEY).decrypt(self.link.row["token"])
        return self.seats["u-ann"].post(contract.ENDPOINTS[name]["path"].replace("{file_id}", file_id), json=body or {},
                                        headers={"Authorization": f"Bearer {token}", **headers})


@pytest.fixture
def room(monkeypatch):
    yield Room(monkeypatch)
    template_store.use(None)


NAMES = [n for n in contract.ENDPOINTS if n.startswith("email_template")]


# --- the switch and the role --------------------------------------------------


def test_switched_off_the_endpoints_answer_404_and_the_role_is_not_offered(room, monkeypatch):
    keys = [r["key"] for r in room.seats["u-doug"].get("/central/api/people").json()["roles"]]
    assert keys[-1] == "marketing" and access.ROLE_WORDS["marketing"] == "Marketing"
    assert room.seats["u-ann"].get("/central/api/session").json()["templatesOn"] is True
    monkeypatch.delenv("CENTRAL_TEMPLATES")
    get_settings.cache_clear()
    for name in NAMES:
        r = room.ask(name, file_id="x")
        assert r.status_code == 404 and r.json()["detail"] == service.OFF, name
    for path in ("/session", "/templates", "/categories", "/drafts/x", "/comments/x/picture"):
        assert room.call(ANN, "GET", path, status=404) == service.OFF
    me = room.seats["u-ann"].get("/central/api/session").json()
    assert me["roles"] == [] and me["templatesOn"] is False
    admin = room.seats["u-doug"]
    assert "marketing" not in [r["key"] for r in admin.get("/central/api/people").json()["roles"]]
    r = admin.post(f"/central/api/people/{room.chapter_id}/u-doug/grant", json={"role": "marketing"})
    assert r.status_code == 409 and "Marketing" not in r.json()["detail"]
    # Held all the same, for when it is on again.
    assert run(room.people.get(room.chapter_id, "u-ann"))["roles"] == ["marketing"]


def test_courses_and_templates_are_offered_apart():
    assert access.offered(False, True) == ("administrator", "support", "committee", "marketing")
    assert access.offered(True) == ("administrator", "support", "committee", "trainer", "course_approver")
    assert access.offered(True, True, True) == access.ROLES


def test_someone_without_the_role_gets_403_in_words(room):
    d = room.draft()
    for method, path, body in (("GET", "/templates", None), ("GET", f"/drafts/{d['id']}", None),
                               ("POST", "/drafts", {"fields": {"name": "x"}}), ("DELETE", "/templates/x", None),
                               ("POST", f"/drafts/{d['id']}/approve", {"version": 1}), ("GET", "/session", None),
                               ("GET", "/comments/x/picture", None)):
        assert room.call(DOUG, method, path, body, status=403) == service.NO_ROLE
    # A role taken away holds on the next request.
    room.role(ANN, [])
    assert room.call(ANN, "GET", "/templates", status=403) == service.NO_ROLE


# --- the review ---------------------------------------------------------------


def test_an_author_cannot_approve_whatever_is_sent(room):
    d = room.act(ANN, room.draft(), "send")
    said = room.act(ANN, d, "approve", status=403, userId="u-mark", authors=[], chapterId="other")
    assert "You wrote part of this draft" in said and "Marketing team" in said
    assert "You wrote part" in d["why"]["approve"]
    # Someone who saves becomes an author too.
    d = room.call(MARK, "PUT", f"/drafts/{d['id']}", {"version": 1, "changes": {"subject": "Hi there"}})["draft"]
    assert "You wrote part" in room.act(MARK, d, "approve", status=403)


def test_the_same_user_id_in_another_chapter_is_another_person(room):
    from comms import template_review as review

    d = room.draft()
    row = run(room.stores.drafts.get(d["id"]))
    assert row["authors"][0]["id"] == f"{room.chapter_id}/u-ann"
    assert not review.is_author(row, service.person({"chapterId": "another", "userId": "u-ann"}, "Ann"))


def test_no_setting_turns_the_approval_off(room, monkeypatch):
    monkeypatch.setenv("TEMPLATE_APPROVAL_REQUIRED", "false")
    get_settings.cache_clear()
    d = room.draft()
    assert "has not been approved" in room.act(ANN, d, "release", status=403)
    d = room.act(ANN, d, "send")
    for who in (ANN, MARK):
        assert "has not been approved" in room.act(who, d, "release", status=403)
    assert room.stores.library.rows == {}
    with pytest.raises(AttributeError):
        service.SharedRules().template_approval_required = False
    assert "template_approval_required" not in inspect.signature(service.SharedRules).parameters


def test_each_release_is_one_revision_on_and_the_released_wording_stays_until_then(room):
    d = room.draft(category="")
    d = room.call(ANN, "POST", f"/drafts/{d['id']}/attachments", {
        "version": 1, "filename": "map.pdf", "contentType": "application/pdf",
        "dataBase64": base64.b64encode(b"%PDF-1").decode()})["draft"]
    page = room.release(d)
    assert (page["revision"], page["name"], page["draft"]) == (1, "Welcome", None)
    tid = page["id"]
    d = room.draft(template_id=tid, subject="Hi again", categoryId="Partner")
    assert room.ask("email_templates").json()["templates"][0]["subject"] == "Hi"
    page = room.release(d)
    assert (page["revision"], page["subject"], page["categoryName"]) == (2, "Hi again", "Partner")
    assert [a["name"] for a in page["attachments"]] == ["map.pdf"]
    (row,) = room.call(ANN, "GET", "/templates?q=again&category=Partner")["templates"]
    assert (row["revision"], row["local"]) == (2, 0)
    done = [h for h in run(room.people.list_history()) if h["category"] == "Email templates"]
    last = next(h for h in done if h["action"] == "Template released")
    assert last["details"]["fields"]["subject"] == {"from": "Hi", "to": "Hi again"} and "Mark Marketing" in last["actor_name"]


def test_the_discussion_goes_with_the_draft_and_its_pictures_need_the_role(room):
    d = room.act(ANN, room.draft(), "send")
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n123").decode()
    got = room.call(MARK, "POST", f"/drafts/{d['id']}/comments", {"version": 1, "text": "Shorter?", "pictureBase64": png,
                                                                  "pictureText": "A box"})
    (c,) = got["comments"]
    assert "(Business Mentors Association)" in c["author"] and c["picture"]
    url = f"{API}/comments/{c['id']}/picture"
    assert room.seats["u-mark"].get(url).headers["content-type"] == "image/png"
    assert room.seats["u-doug"].get(url).status_code == 403
    # An open comment the approver was not shown stops the approval.
    assert "have not been shown" in room.act(MARK, d, "approve", status=409)
    assert room.act(MARK, d, "approve", shown=[c["id"]])["state"] == "approved"


# --- a chapter's name in plain words ------------------------------------------


def _named(text, **chapter):
    return service.chapters_named({"subject": "", "body": text}, [{"name": "Lakeside Mentors", **chapter}])


@pytest.mark.parametrize("text, found", [
    ("<p>Join Lakeside Mentors</p>", ["Lakeside Mentors"]),
    ("<p>join lakeside <strong>mentors</strong> today</p>", ["Lakeside Mentors"]),
    ("<p>Lakeside&nbsp;Mentors.</p>", ["Lakeside Mentors"]),
    ("<p>From LSM, with thanks</p>", ["LSM"]),
    ("<p>Lakeside</p><p>Mentors help</p>", ["Lakeside Mentors"]),
    ("<p>[[orgName]] and [[orgAbbr]]</p>", []),
    ("<p>calms LSMX lsm</p>", []),
    ("<p>Lakeside Mentorship</p>", []),
])
def test_a_chapters_name_is_found_as_a_reader_sees_it(text, found):
    assert _named(text, abbreviation="LSM") == found


def test_a_template_with_a_chapters_name_is_not_released(room):
    d = room.draft(subject="From Business Mentors Association")
    page = room.call(ANN, "GET", f"/drafts/{d['id']}")
    assert "[[orgName]]" in page["warning"]          # said from the first save
    d = room.act(MARK, room.act(ANN, d, "send"), "approve")
    assert "names a chapter in plain words" in d["why"]["release"]
    said = room.act(MARK, d, "release", status=400)
    assert "“Business Mentors Association”" in said and "[[orgName]]" in said
    assert room.stores.library.rows == {}
    d = room.call(ANN, "PUT", f"/drafts/{d['id']}", {"version": 1, "changes": {"subject": "From [[orgName]]"}})["draft"]
    assert room.release(d)["revision"] == 1


# --- retiring, and the chapters' local versions -------------------------------


def test_retiring_takes_it_from_the_list_and_tells_the_chapters(room):
    tid = room.release(room.draft())["id"]
    room.draft(template_id=tid, subject="Never released")
    before = room.ask("email_templates_version").json()
    room.call(MARK, "DELETE", f"/templates/{tid}")
    assert room.call(ANN, "GET", "/templates")["templates"] == []
    assert "no longer on the central system" in room.call(ANN, "GET", f"/templates/{tid}", status=404)
    got = room.ask("email_templates").json()
    assert got["templates"] == [] and [(r["id"], r["name"]) for r in got["retired"]] == [(tid, "Welcome")]
    after = room.ask("email_templates_version").json()
    assert after["version"] != before["version"] and after["count"] == 0
    assert room.stores.library.rows[tid]["body"]      # kept
    # Its name is free again.
    assert room.release(room.draft(subject="New"))["id"] != tid


def test_a_template_found_by_its_name_is_not_retired(room):
    tid = room.release(room.draft(name="EventReminder"))["id"]
    said = room.call(MARK, "DELETE", f"/templates/{tid}", status=400)
    assert "cannot be retired" in said and "by its name" in said
    assert room.stores.library.rows[tid]["retired_at"] is None


def test_which_chapters_have_a_local_version_by_name_and_date(room):
    tid = room.release(room.draft())["id"]
    made = (now() - timedelta(days=3)).isoformat()
    r = room.ask("email_templates_local", {"templates": [{"id": tid, "madeAt": made, "body": "secret"}, {"id": "unknown"}]})
    assert r.json()["count"] == 1
    page = room.call(ANN, "GET", f"/templates/{tid}")
    assert [x["chapter"] for x in page["local"]] == ["Business Mentors Association"]
    assert page["local"][0]["madeAt"][:16] == made[:16] and "secret" not in str(room.stores.library.locals)
    assert room.call(ANN, "GET", "/templates")["templates"][0]["local"] == 1
    # The list is whole each time; a date still to come is not believed.
    room.ask("email_templates_local", {"templates": [{"id": tid, "madeAt": "2999-01-01"}]})
    assert room.call(ANN, "GET", f"/templates/{tid}")["local"][0]["madeAt"] < "2999"
    assert room.ask("email_templates_local", {"templates": []}).json()["count"] == 0
    assert room.ask("email_templates_local", {}).status_code == 400


# --- the chapter API at 1.8 ---------------------------------------------------


def test_the_endpoints_are_added_at_1_8_and_an_older_chapter_is_answered_as_before(room):
    assert contract.parse(contract.API_VERSION) >= (1, 8) and len(NAMES) == 5
    for name in NAMES:
        assert contract.ENDPOINTS[name]["since"] == "1.8"
        assert contract.offers("1.8", name) and not contract.offers("1.7", name)
    path = contract.ENDPOINTS["handshake"]["path"]
    from core.crypto import SecretCipher
    from tests.test_central_signin import KEY

    token = SecretCipher(KEY).decrypt(room.link.row["token"])
    for headers in ({}, {contract.HEADER_API: "1.0"}, {contract.HEADER_API: "1.7", contract.HEADER_VERSION: "0.461.0"}):
        r = room.seats["u-ann"].post(path, json={}, headers={"Authorization": f"Bearer {token}", **headers})
        assert r.status_code == 200 and set(r.json()) == {"apiVersion", "majors", "chapter", "heardAt"}


def test_a_chapter_is_given_the_released_wording_and_never_a_draft(room):
    d = room.call(ANN, "POST", f"/drafts/{room.draft()['id']}/attachments", {
        "version": 1, "filename": "map.pdf", "contentType": "application/pdf",
        "dataBase64": base64.b64encode(b"%PDF-1").decode()})["draft"]
    assert room.ask("email_templates").json()["templates"] == []
    room.release(d)
    room.draft(name="Unapproved", subject="Secret words")
    got = room.ask("email_templates", {"aFieldFromTheFuture": 1}).json()
    assert set(contract.ENDPOINTS["email_templates"]["answers"]) <= set(got) and "Secret words" not in str(got)
    (t,) = got["templates"]
    (a,) = t["attachments"]
    f = room.ask("email_template_file", file_id=a["id"]).json()["file"]
    assert base64.b64decode(f["data"]) == b"%PDF-1" and f["digest"] == a["digest"] and f["size"] == 6
    # A file no released template carries, a draft's among them, is not handed out.
    (other,) = run(room.stores.drafts.files(room.draft(name="With a file")["id"])) or ["none"]
    assert room.ask("email_template_file", file_id=other).status_code == 404
    assert room.ask("email_templates", token="wrong").status_code == 401


def test_who_a_review_waits_for_is_told_to_their_own_chapter(room):
    d = room.act(ANN, room.draft(), "send")
    (p,) = room.ask("email_template_reviews").json()["people"]
    assert p["userId"] == "u-mark" and p["decided"] == []
    assert (p["waiting"][0]["draftId"], p["waiting"][0]["name"]) == (d["id"], "Welcome")
    assert "Ann Author" in p["waiting"][0]["sentBy"] and p["waiting"][0]["sentAt"]
    assert p["waiting"][0]["named"] is False
    assert room.ask("email_template_reviews", {"userId": "u-ann"}).json()["people"] == []
    d = room.act(ANN, d, "take-back")
    (who,) = room.call(ANN, "GET", f"/drafts/{d['id']}/people")["people"]
    assert who["name"] == "Mark Marketing (Business Mentors Association)"
    got = room.call(ANN, "POST", f"/drafts/{d['id']}/send", {"version": 1, "notify": [who["id"]]})
    assert "Their own chapter emails them" in got["told"][0]
    (p,) = room.ask("email_template_reviews").json()["people"]
    assert p["waiting"][0]["named"] is True
    room.act(MARK, d, "return", comment="Shorter, please")
    (p,) = room.ask("email_template_reviews").json()["people"]
    assert p["userId"] == "u-ann" and p["waiting"] == [] and p["decided"][0]["state"] == "returned"
    assert "Shorter" not in str(p)
    # Another chapter is told of nobody here.
    assert run(service.reviews(room.stores.drafts, run(room.people.list()), "another")) == []


def test_a_sign_in_link_may_name_a_draft_and_nothing_else(room):
    d = room.draft()
    for draft, where in ((d["id"], f"/central/?view=templates&draft={d['id']}"), ("//evil.example", "/central/"), ("", "/central/")):
        url = room.open_url(ANN).replace("https://central.example.org", "")
        r = room.seats["u-ann"].get(url, params={"ticket": url.split("ticket=")[1], "draft": draft}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == where


# --- the starting templates (RT8) ---------------------------------------------


def _load(room, apply):
    out = io.StringIO()
    assert run(script.run(apply, out=out, stores=room.stores, people=room.people)) == 0
    return out.getvalue()


def test_the_dry_run_writes_nothing_and_a_second_run_adds_nothing(room):
    names = [t["name"] for t in starting.templates()]
    assert len(names) == 11 and len(set(names)) == 11
    said = _load(room, False)
    assert "Dry run" in said and "11 would load" in said and room.stores.drafts.rows == {}
    assert "11 loaded" in _load(room, True)
    assert sorted(d["name"] for d in room.stores.drafts.rows.values()) == sorted(names)
    history = [h for h in run(room.people.list_history()) if h["action"] == "Load starting templates"]
    # Whatever the group has done with one since: renamed, discarded, released.
    rows = {d["name"]: d for d in room.call(ANN, "GET", "/templates")["templates"]}
    a, b, c = (rows[n]["draft"] | {"version": 1} for n in ("EventSurvey", "EventNoShow", "EventReminder"))
    room.call(ANN, "PUT", f"/drafts/{a['id']}", {"version": 1, "changes": {"name": "Renamed"}})
    room.call(ANN, "DELETE", f"/drafts/{b['id']}?version=1")
    assert room.act(MARK, room.act(ANN, c, "approve"), "release", status=403).startswith("Only someone who wrote")
    room.act(ANN, c, "release")
    before = str(room.stores.drafts.rows)
    assert "11 held" in _load(room, True) and str(room.stores.drafts.rows) == before
    assert len(history) == 1 == len([h for h in run(room.people.list_history()) if h["action"] == "Load starting templates"])


def test_a_template_written_by_hand_before_the_load_is_left(room):
    room.draft(name="EventReminder", subject="Ours")
    room.release(room.draft(name="EventSurvey", subject="Ours too"))
    said = _load(room, True)
    assert "EventReminder: held (someone has a draft" in said and "EventSurvey: held (the central system already" in said


def test_the_script_writes_nothing_while_the_switch_is_off(room, monkeypatch):
    monkeypatch.delenv("CENTRAL_TEMPLATES")
    get_settings.cache_clear()
    out = io.StringIO()
    assert run(script.run(True, out=out, stores=room.stores)) == 2
    assert "CENTRAL_TEMPLATES" in out.getvalue() and room.stores.drafts.rows == {}


def test_every_starting_template_can_be_released_as_it_is():
    from comms import template_editor as editor

    chapters = [{"name": "Cleveland Business Mentors", "abbreviation": "CBM"}]
    for t in starting.templates():
        editor._check_content(t["subject"], t["body"])
        assert service.chapters_named(t, chapters) == [], t["name"]
        assert t["category"] in ("", *service_categories()), t["name"]
        assert editor.protected_reason(t["name"], Settings()), t["name"]


def service_categories():
    from central.templates.library import CATEGORIES

    return CATEGORIES


# --- the wiring ---------------------------------------------------------------


def test_the_setting_and_the_tables_are_registered():
    from core.sandbox_reset import KEEP_TABLES
    from core.settings_areas import AREAS
    from core.settings_registry import BY_KEY

    assert Settings(_env_file=None).central_templates is False
    assert BY_KEY["central_templates"].kind == "bool" and "central_templates" in repr(AREAS)
    tables = {t.name for t in template_store.metadata.tables.values() if t.name.startswith("central_template")}
    assert len(tables) == 6 and tables <= KEEP_TABLES


def test_the_tab_uses_the_shared_editor_and_writes_none_of_it_again():
    js = (ROOT / "central/frontend/templates.js").read_text()
    assert "/shared/template-editor.html" in js and "CBMTemplateEditor.open(" in js
    assert ".disabled" not in js and "innerHTML" not in js and len(js.splitlines()) < 130
    router = (ROOT / "central/templates/editor_router.py").read_text()
    assert "add_routes(router, desk)" in router and "/drafts" not in re.sub(r'""".*?"""', "", router, flags=re.S)
