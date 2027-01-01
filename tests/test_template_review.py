"""Reviewing email templates before release (TEMPLATE_REVIEW;
prds/179-review-email-templates-plan.md, task 1; rulings RT1, RT4, RT5). Every
rule is tried through the routes, as a page or anyone with a sign-in would."""

from __future__ import annotations

import base64
import copy
import json
import re
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from comms import template_comments, template_drafts, template_editor, template_review, templates
from core.config import Settings, get_settings
from core.espo import EspoError
from tests.test_template_editor import FIELDS, Crm, _app

ROOT = Path(__file__).resolve().parent.parent
API = "/email-templates/api"
FIELDS_OWNED = {**FIELDS, "assignedUser": {"type": "link"}}


def _user(uid, name, teams=("Marketing Admin Team",), admin=False):
    return {"userId": uid, "userName": name.lower().replace(" ", "."), "name": name, "isAdmin": admin,
            "teams": list(teams), "token": "t"}


ANA, REY = _user("u-ana", "Ana Author"), _user("u-rey", "Rey Reviewer")
SAM = _user("u-sam", "Sam Staff", ["Client Administration Team"])
ADA = _user("u-ada", "Ada Admin", [], admin=True)


class Room:
    """The routes, with whoever is named signed in."""

    def __init__(self, monkeypatch, **env):
        self.user, self.logged = dict(ANA), []
        self.crm = Crm(fields=FIELDS_OWNED)
        self.store = template_drafts.MemoryDraftStore()
        template_drafts.use(self.store)
        self.talk = template_comments.MemoryCommentStore(self.store)
        template_comments.use(self.talk)
        env = {"EMAIL_TEMPLATE_EDITOR": "true", "TEMPLATE_REVIEW": "true", **env}
        self.http = TestClient(_app(monkeypatch, self.user, self.crm, self.logged, **env))

    def by(self, user):
        """``room.by(REY).act(…)``: Rey signs in when the call is made (its
        arguments may have been someone else's calls) and stays signed in."""
        room = self

        class As:
            def __getattr__(self, name):
                def call(*args, **kw):
                    room.user.clear()
                    room.user.update(user)
                    return getattr(room, name)(*args, **kw)
                return call
        return As()

    def call(self, method, path, body=None, ok=True):
        r = self.http.request(method, API + path, json=body)
        if ok:
            assert r.status_code == 200, r.text
            return r.json()
        assert r.status_code >= 400, r.text
        self.status = r.status_code
        return r.json()["detail"]

    def draft(self, template_id="t2", **fields):
        shown = self.call("GET", f"/templates/{template_id}")["mark"] if template_id else ""
        return self.call("POST", "/drafts", {"templateId": template_id, "mark": shown, "fields": fields})["draft"]

    def act(self, d, what, ok=True, **more):
        got = self.call("POST", f"/drafts/{d['id']}/{what}", {"version": d["version"], **more}, ok)
        return got if not ok else got.get("draft") or got

    def save(self, d, ok=True, **changes):
        got = self.call("PUT", f"/drafts/{d['id']}", {"version": d["version"], "changes": changes}, ok)
        return got["draft"] if ok else got

    def attach(self, d, name="map.pdf", data=b"ABC", ok=True):
        got = self.call("POST", f"/drafts/{d['id']}/attachments", {
            "version": d["version"], "filename": name, "contentType": "application/pdf",
            "dataBase64": base64.b64encode(data).decode()}, ok)
        return got["draft"] if ok else got

    def approved(self, **fields):
        d = self.by(ANA).act(self.by(ANA).draft(**(fields or {"subject": "New words"})), "send")
        return self.by(REY).act(d, "approve")


@pytest.fixture
def room(monkeypatch):
    get_settings.cache_clear()
    yield Room(monkeypatch)
    template_drafts.use(None)
    template_comments.use(None)
    get_settings.cache_clear()


# --- nobody approves their own ------------------------------------------------


@pytest.mark.parametrize("author", [ANA, {**ADA, "teams": ["Marketing Admin Team"]}])
def test_an_author_cannot_approve_whatever_name_or_id_is_sent(room, author):
    d = room.by(author).act(room.by(author).draft(subject="New"), "send")
    said = room.act(d, "approve", ok=False, userId="u-rey", name="Rey Reviewer", actorId="u-rey",
                    approvedBy={"id": "u-rey"}, authors=[], isAuthor=False)
    assert room.status == 403 and "You wrote part of this draft" in said
    assert (room.store.rows[d["id"]]["state"], room.crm.updates) == ("review", [])
    # The page is told the same words, so the button can say them.
    assert "You wrote part" in room.call("GET", f"/drafts/{d['id']}")["draft"]["why"]["approve"]


def test_everyone_who_saved_is_an_author_a_file_included(room):
    d = room.draft(subject="New")
    d = room.by(REY).attach(d)
    assert d["authors"] == ["Ana Author", "Rey Reviewer"]
    d = room.by(ANA).act(d, "send")
    assert "You wrote part" in room.by(REY).act(d, "approve", ok=False)
    assert room.by(ADA).act(d, "approve")["state"] == "approved"


def test_only_reviewers_approve_and_return(room):
    d = room.act(room.draft(subject="New"), "send")
    assert "Only the Marketing Admin Team" in room.by(SAM).act(d, "approve", ok=False) and room.status == 403
    assert "Only the Marketing Admin Team" in room.act(d, "return", ok=False, comment="x")
    assert room.by(REY).act(d, "approve")["approvedByName"] == "Rey Reviewer"


def test_a_draft_not_sent_cannot_be_approved(room):
    d = room.draft(subject="New")
    assert "not in review" in room.by(REY).act(d, "approve", ok=False)


def test_a_sign_in_with_no_id_does_nothing(room):
    d = room.act(room.draft(subject="New"), "send")
    room.by({**REY, "userId": ""}).act(d, "approve", ok=False)
    assert room.status == 401


# --- an approval covers one wording -------------------------------------------


def test_a_save_after_approval_cancels_it(room):
    d = room.approved()
    d = room.by(ANA).save(d, body="<p>More</p>")
    assert (d["state"], d["approvedByName"], d["version"]) == ("draft", "", 2)
    assert "has not been approved" in room.act(d, "release", ok=False)
    assert room.crm.updates == []


def test_a_file_added_or_removed_after_approval_cancels_it(room):
    d = room.by(ANA).attach(room.approved())
    assert d["state"] == "draft"
    d = room.by(REY).act(room.by(ANA).act(d, "send"), "approve")
    got = room.by(ANA).call("DELETE", f"/drafts/{d['id']}/attachments/a1?version={d['version']}")["draft"]
    assert got["state"] == "draft" and [a["name"] for a in got["attachments"]] == ["map.pdf"]


def test_a_save_that_changes_nothing_keeps_the_approval_and_writes_nothing(room):
    d, n = room.approved(), len(room.logged)
    assert room.by(ANA).save(d, subject="New words")["state"] == "approved"
    assert len(room.logged) == n


def test_an_approval_of_an_older_version_is_refused(room):
    seen = room.act(room.draft(subject="New"), "send")
    now = room.save(seen, subject="Newer")
    assert (now["state"], now["version"]) == ("review", 2)
    said = room.by(REY).act(seen, "approve", ok=False)
    assert room.status == 409 and "Ana Author changed this draft" in said and "version 2" in said


def test_the_release_judges_the_approval_itself(room):
    d = room.approved()
    room.store.rows[d["id"]]["approved_version"] = 0
    assert "does not cover this version" in room.by(REY).act(d, "release", ok=False)
    room.store.rows[d["id"]].update(approved_version=1, approved_by_id="u-ana")
    assert "does not cover this version" in room.act(d, "release", ok=False)
    assert room.crm.updates == []


# --- saving -------------------------------------------------------------------


def test_a_save_on_an_older_version_is_refused_in_words(room):
    d = room.draft(subject="One")
    room.by(REY).save(d, subject="Two")
    said = room.by(ANA).save(d, ok=False, subject="Three")
    assert room.status == 409 and said.startswith("Rey Reviewer changed this draft")
    assert room.store.rows[d["id"]]["subject"] == "Two"


def test_one_open_draft_for_each_template(room):
    mark = room.call("GET", "/templates/t2")["mark"]
    room.draft(subject="One")
    said = room.by(REY).call("POST", "/drafts", {"templateId": "t2", "mark": mark, "fields": {"subject": "Two"}}, ok=False)
    assert room.status == 409 and "Someone started a draft" in said
    assert room.call("GET", "/templates/t2")["draft"]["subject"] == "One"


def test_a_draft_starts_from_the_wording_shown(room):
    mark = room.call("GET", "/templates/t2")["mark"]
    room.crm.records["t2"]["subject"] = "Changed in the CRM"
    said = room.call("POST", "/drafts", {"templateId": "t2", "mark": mark, "fields": {"body": "<p>x</p>"}}, ok=False)
    assert "changed in the CRM while you had it open" in said and not room.store.rows


def test_the_editors_own_checks_hold_for_a_draft(room):
    room.call("POST", "/drafts", {"fields": {"name": "A", "body": "<p>{{eventName}}</p>"}}, ok=False)
    assert "already exists" in room.call("POST", "/drafts", {"fields": {"name": "Welcome"}}, ok=False)
    room.draft("", name="Thanks")
    assert "Ana Author has a draft named" in room.by(REY).call("POST", "/drafts", {"fields": {"name": "Thanks"}}, ok=False)
    d = room.draft("t1", subject="Soon: [[eventName]]")
    said = room.save(d, ok=False, name="Other")
    assert "cannot be renamed" in said and "Event emails" in said
    # A name that became protected after the draft was renamed is still kept.
    d = room.by(ANA).draft("t2", name="Hello")
    d = room.by(REY).act(room.by(ANA).act(d, "send"), "approve")
    room.crm.records["t2"]["name"] = "Welcome"
    get_settings().ops_reply_template = "Welcome"
    assert "cannot be renamed" in room.act(d, "release", ok=False) and room.crm.updates == []


def test_nothing_is_saved_in_the_crm_while_templates_are_reviewed(room):
    for method, path, body in (
            ("POST", "/templates", {"name": "New"}), ("PUT", "/templates/t2", {"changes": {"subject": "x"}}),
            ("POST", "/templates/t2/attachments", {"filename": "a.pdf", "dataBase64": "QUJD"}),
            ("DELETE", "/templates/t2/attachments/a1", None)):
        assert "reviewed before they are released" in room.call(method, path, body, ok=False), path
        assert room.status == 409
    assert room.crm.updates == [] and room.crm.uploads == [] and len(room.crm.records) == 2


# --- return, take back, discard -----------------------------------------------


def test_return_needs_a_comment_and_the_author_sends_it_again(room):
    d = room.act(room.draft(subject="New"), "send")
    assert "Write what should change" in room.by(REY).act(d, "return", ok=False, comment="  ")
    d = room.act(d, "return", comment="Shorter, please")
    assert (d["state"], d["returnComment"], d["returnedByName"]) == ("returned", "Shorter, please", "Rey Reviewer")
    d = room.by(ANA).save(d, subject="N")
    assert d["state"] == "returned"
    assert room.act(d, "send")["state"] == "review"
    assert room.logged[-3]["details"]["fields"]["comment"] == {"from": "", "to": "Shorter, please"}


def test_a_draft_the_same_as_the_wording_in_use_is_not_sent(room):
    assert "nothing to review" in room.act(room.draft(), "send", ok=False)


def test_take_back_and_discard(room):
    d = room.act(room.draft(subject="New"), "send")
    assert room.by(REY).act(d, "take-back", ok=False)
    d = room.by(ANA).act(d, "take-back")
    assert d["state"] == "draft"
    room.by(SAM).call("DELETE", f"/drafts/{d['id']}?version=1", ok=False)
    got = room.by(ANA).call("DELETE", f"/drafts/{d['id']}?version=1")
    assert got["draft"] is None and got["subject"] == "Welcome"
    assert "was discarded" in room.save(d, ok=False, subject="x")
    new = room.draft("", name="Thanks")
    assert room.call("DELETE", f"/drafts/{new['id']}?version=1")["closed"] is True


def test_deleting_a_template_needs_no_approval_and_takes_its_draft(room):
    d = room.draft(subject="New")
    room.call("DELETE", "/templates/t2")
    assert room.store.rows[d["id"]]["state"] == "discarded"
    assert [x["action"] for x in room.logged][-2:] == ["Template deleted", "Template draft discarded"]
    room.draft("t1", subject="Soon")
    assert "cannot be deleted" in room.call("DELETE", "/templates/t1", ok=False)


# --- a draft is in no email ---------------------------------------------------


async def test_a_draft_appears_in_no_email_window_and_no_automatic_email(room):
    before = copy.deepcopy(room.crm.records)
    new = room.draft("", name="Unapproved", subject="Secret", body="<p>Unapproved words</p>")
    old = room.draft("t1", subject="Unapproved subject")
    room.attach(new)
    room.act(new | {"version": 2}, "send")
    room.act(old, "send")
    room.by(REY).act(old, "approve")
    room.call("POST", f"/drafts/{old['id']}/preview", {})
    # The CRM, the one place every email window and automatic email reads, is as it was.
    assert room.crm.records == before and room.crm.updates == [] and room.crm.uploads == []
    offered = await templates.list_templates(room.crm)
    assert {t["name"] for t in offered["templates"]} == {"EventReminder", "Welcome"}
    assert (await templates.parse_template(room.crm, "t1"))["subject"] == "Reminder: [[eventName]]"


def test_only_the_review_and_its_editor_read_the_drafts():
    """An email sender that read the drafts could send an unapproved word."""
    readers = {str(p.relative_to(ROOT)) for p in ROOT.rglob("*.py")
               if ".venv" not in p.parts and p.parts[len(ROOT.parts)] not in ("tests", "scripts", "alembic")
               and re.search(r"template_drafts|template_review\b(?! *[:=])|email_template_draft", p.read_text(encoding="utf-8"))}
    assert readers == {"comms/template_comments.py", "comms/template_drafts.py", "comms/template_review.py", "comms/template_editor.py",
                       "comms/template_editor_router.py", "comms/template_review_routes.py",
                       # It reads a draft's name and who sent it, and its email carries no word of it (task 3).
                       "comms/template_reminders.py",
                       # It asks whether a draft is open before it puts the shared wording into use (task 5).
                       "comms/template_sync.py",
                       # It reads the switch, to know which guides are true here (task 6).
                       "helpdesk/agent.py",
                       # The central system's shared templates (task 4): it sends no email.
                       "central/templates/editor_router.py", "central/templates/library.py", "central/templates/service.py",
                       "central/templates/store.py", "core/config.py", "core/sandbox_reset.py",
                       "core/settings_areas.py", "core/settings_registry.py"}


# --- the release --------------------------------------------------------------


def test_the_wording_in_use_changes_at_the_release_and_not_before(room):
    d = room.approved(subject="New words")
    assert room.crm.records["t2"]["subject"] == "Welcome"
    got = room.by(ANA).act(d, "release")
    assert room.crm.updates == [("t2", {"subject": "New words"})]
    assert got["draft"] is None and got["subject"] == "New words" and got["changedOutside"] == []
    row = room.store.rows[d["id"]]
    assert row["state"] == "released" and row["closed_at"] and row["released_wording"]["subject"] == "New words"


def test_who_may_release(room):
    d = room.approved()
    other = _user("u-oth", "Otto Other")
    assert "Only someone who wrote this draft (Ana Author) or Rey Reviewer" in room.by(other).act(d, "release", ok=False)
    room.by(REY).act(d, "release")


def test_a_new_template_is_made_at_the_release_and_assigned_to_its_author(room):
    d = room.draft("", name="Thanks", subject="Thank you", body="<p>Hi</p>", categoryId="c1")
    d = room.attach(d)
    d = room.by(REY).act(room.by(ANA).act(d, "send"), "approve")
    got = room.act(d, "release")
    made = room.crm.records[got["id"]]
    assert made["assignedUserId"] == "u-ana" and made["categoryId"] == "c1" and made["attachmentsIds"] == ["a9"]
    assert room.store.data == {}


def test_a_wording_changed_in_the_crm_stops_the_release_and_shows_both(room):
    d = room.approved(subject="Ours")
    room.crm.records["t2"]["body"] = "<p>By an administrator</p>"
    assert room.call("GET", "/templates/t2")["changedOutside"] == ["Body"]
    said = room.by(ANA).act(d, "release", ok=False)
    assert room.status == 409 and "changed in the CRM" in said["message"] and said["changed"] == ["Body"]
    assert said["crm"]["body"] == "<p>By an administrator</p>" and said["draft"]["subject"] == "Ours"
    assert room.crm.updates == [] and room.store.rows[d["id"]]["state"] == "approved"
    assert room.store.rows[d["id"]]["claim"] is None
    # Going on from the CRM's wording is a save: it is reviewed again.
    room.crm.records["t2"]["subject"] = "Once more"
    room.act(d, "accept-crm", ok=False, mark=said["crm"]["mark"])
    mark = room.act(d, "release", ok=False)["crm"]["mark"]
    got = room.act(d, "accept-crm", mark=mark)
    assert (got["state"], got["subject"], got["body"]) == ("draft", "Ours", "<p>By an administrator</p>")
    room.by(REY).act(room.by(ANA).act(got, "send"), "approve")
    room.act(got, "release")
    assert room.crm.records["t2"]["subject"] == "Ours"


def test_the_crms_own_tidying_is_not_a_change(room):
    d = room.approved(name="Welcome all")
    room.crm.records["t2"].update(body="<p>Hello</p>\r\n", categoryId="c1")
    room.act(d, "release")
    assert room.crm.updates == [("t2", {"name": "Welcome all"})]


def test_a_template_deleted_in_the_crm_stops_the_release(room):
    d = room.approved()
    del room.crm.records["t2"]
    assert "no longer in the CRM" in room.act(d, "release", ok=False)
    assert room.call("GET", f"/drafts/{d['id']}")["gone"] is True


def test_a_wording_changed_after_the_release_is_shown(room):
    room.act(room.approved(), "release")
    room.crm.records["t2"]["subject"] = "By hand"
    got = room.call("GET", "/templates/t2")
    assert got["changedOutside"] == ["Subject"] and got["releasedAt"]


def test_attachments_follow_the_draft(room):
    d = room.attach(room.draft(), "map.pdf")
    d = room.call("DELETE", f"/drafts/{d['id']}/attachments/a1?version={d['version']}")["draft"]
    assert room.crm.records["t2"]["attachmentsIds"] == ["a1"] and room.crm.uploads == []
    d = room.by(REY).act(room.by(ANA).act(d, "send"), "approve")
    room.act(d, "release")
    assert room.crm.records["t2"]["attachmentsIds"] == ["a9"]
    assert base64.b64decode(room.crm.uploads[0]["data_base64"]) == b"ABC"


def test_file_limits_and_a_bad_file(room, monkeypatch):
    d = room.draft()
    assert "empty file" in room.attach(d, data=b"", ok=False)
    monkeypatch.setattr(template_review, "MAX_FILE", 5)
    monkeypatch.setattr(template_review, "MAX_FILES", 8)
    assert "smaller than 10 MB" in room.attach(d, data=b"123456", ok=False)
    d = room.attach(d, data=b"12345")
    assert "20 MB" in room.attach(d, data=b"12345", ok=False)
    room.attach({**d, "version": 1}, data=b"1", ok=False)
    assert len(room.store.data) == 1, "a file the draft refused is not kept"


def test_a_refused_or_cut_off_release_can_be_pressed_again(room):
    d = room.approved()
    room.crm.deny.add("update")
    assert "CRM role" in room.act(d, "release", ok=False) and room.status == 403
    assert room.store.rows[d["id"]]["state"] == "approved"
    room.crm.deny.clear()
    # Written to the CRM, then cut off before it was recorded.
    room.crm.records["t2"]["subject"] = "New words"
    room.act(d, "release")
    assert room.crm.updates == []


def test_a_new_template_is_never_made_twice(room):
    d = room.by(REY).act(room.by(ANA).act(room.by(ANA).draft("", name="Thanks", subject="Hi"), "send"), "approve")
    room.crm.records["t9"] = {"id": "t9", "name": "Thanks", "subject": "Hi", "body": "", "attachmentsIds": []}
    assert room.act(d, "release")["id"] == "t9" and len(room.crm.records) == 3
    d = room.by(REY).act(room.by(ANA).act(room.by(ANA).draft("", name="Bye", subject="Hi"), "send"), "approve")
    room.crm.records["t8"] = {"id": "t8", "name": "Bye", "subject": "Someone else's", "body": ""}
    assert "was made in the CRM" in room.act(d, "release", ok=False)


def test_nothing_changes_a_draft_while_it_is_released(room):
    d = room.approved()
    row = room.store.rows[d["id"]]
    row.update(claim="x", claimed_at=template_drafts.now())
    assert "being released just now" in room.by(ANA).save(d, ok=False, subject="x")
    assert "being released just now" in room.act(d, "release", ok=False)
    row["claimed_at"] -= timedelta(seconds=template_drafts.CLAIM_SECONDS + 1)
    room.act(d, "release")


# --- the two settings ---------------------------------------------------------


def test_approval_not_required_lets_the_author_release_or_send(room, monkeypatch):
    monkeypatch.setattr(get_settings(), "template_approval_required", False)
    d = room.draft(subject="New")
    assert d["why"]["release"] == "" and d["why"]["send"] == ""
    assert "Only someone who wrote" in room.by(REY).act(d, "release", ok=False)
    d = room.by(ANA).act(d, "send")
    assert "You wrote part" in room.act(d, "approve", ok=False)
    assert "in review" in room.act(d, "release", ok=False)
    room.act(room.act(d, "take-back"), "release")
    assert room.crm.records["t2"]["subject"] == "New"


def test_the_defaults_and_the_editor_unchanged_when_off(monkeypatch):
    fresh = Settings(_env_file=None)
    assert fresh.template_review is False and fresh.template_approval_required is True
    get_settings.cache_clear()
    try:
        r = Room(monkeypatch, TEMPLATE_REVIEW="false")
        r.store.rows["kept"] = {"template_id": "t2"}
        assert "review" not in r.call("GET", "/session")
        assert not {"review", "draft", "mark"} & set(r.call("GET", "/templates/t2"))
        assert "draft" not in r.call("GET", "/templates")["templates"][0]
        assert r.call("PUT", "/templates/t2", {"changes": {"subject": "Now"}})["saved"] == ["subject"]
        r.call("POST", "/drafts", {"fields": {"name": "x"}}, ok=False)
        assert r.status == 404 and r.store.rows == {"kept": {"template_id": "t2"}}
    finally:
        template_drafts.use(None)
        get_settings.cache_clear()


def test_with_no_database_nothing_is_saved_in_the_crm_instead(room):
    template_drafts.use(None)
    assert "database" in room.call("POST", "/drafts", {"fields": {"name": "x"}}, ok=False) and room.status == 503
    room.call("PUT", "/templates/t2", {"changes": {"subject": "x"}}, ok=False)
    assert room.crm.updates == []


# --- the action log -----------------------------------------------------------


def test_every_action_is_recorded_with_old_and_new_values(room):
    d = room.attach(room.draft(subject="New", body="<p>Private words</p>"))
    d = room.act(d, "send")
    d = room.act(d, "take-back")
    d = room.by(REY).act(room.by(ANA).act(d, "send"), "return", comment="Shorter")
    d = room.act(room.by(ANA).save(d, subject="N"), "send")
    d = room.by(REY).act(d, "approve")
    room.crm.records["t2"]["name"] = "Welcome!"
    mark = room.by(ANA).act(d, "release", ok=False)["crm"]["mark"]
    d = room.by(ANA).act(d, "accept-crm", mark=mark)
    d = room.call("DELETE", f"/drafts/{d['id']}/attachments/a1?version={d['version']}")["draft"]
    d = room.by(REY).act(room.act(d, "send"), "approve")
    room.act(d, "release")
    assert [x["action"].replace("Template ", "") for x in room.logged] == [
        "draft started", "draft file added", "draft sent for review", "draft taken back", "draft sent for review",
        "draft returned", "draft saved", "draft sent for review", "draft approved",
        "draft carried on from the CRM's wording", "draft file removed", "draft sent for review", "draft approved",
        "released"]
    for entry in room.logged:
        assert entry["details"]["fields"], entry["action"]
        for name, pair in entry["details"]["fields"].items():
            assert set(pair) == {"from", "to"}, (entry["action"], name)
    first, approved, released = room.logged[0], room.logged[8], room.logged[-1]
    assert first["details"]["fields"]["subject"] == {"from": "Welcome", "to": "New"}
    assert first["details"]["bodyChanged"] is True and "Private words" not in json.dumps(room.logged, default=str)
    assert approved["details"]["fields"] == {"state": {"from": "In review", "to": "Approved"}}
    assert approved["actor_id"] == "u-rey" and approved["details"]["draftVersion"] == 3
    assert released["details"]["fields"]["state"] == {"from": "Approved", "to": "In use"}
    assert released["details"]["fields"]["subject"] == {"from": "Welcome", "to": "N"}
    assert released["details"]["fields"]["attachments"] == {"from": "guide.pdf", "to": "new.pdf"}


# --- the list, the preview, the page ------------------------------------------


def test_the_list_shows_drafts_and_new_templates_first(room):
    room.act(room.draft(subject="New"), "send")
    room.draft("", name="Zebra", subject="Stripes")
    got = room.call("GET", "/templates")
    assert [(r["name"], (r["draft"] or {}).get("stateLabel")) for r in got["templates"]] == [
        ("Zebra", "Draft"), ("EventReminder", None), ("Welcome", "In review")]
    assert (got["total"], got["allTotal"]) == (3, 3)
    pages = [room.call("GET", f"/templates?offset={n}&limit=1")["templates"][0]["name"] for n in range(3)]
    assert pages == ["Zebra", "EventReminder", "Welcome"]
    assert [r["name"] for r in room.call("GET", "/templates?draft=review")["templates"]] == ["Welcome"]
    assert [r["name"] for r in room.call("GET", "/templates?draft=draft&draft=review")["templates"]] == ["Zebra", "Welcome"]
    none = room.call("GET", "/templates?draft=approved")
    assert (none["templates"], none["total"], none["allTotal"]) == ([], 0, 3)
    assert [r["name"] for r in room.call("GET", "/templates?q=stripes")["templates"]][0] == "Zebra"


def test_preview_fills_an_invented_person_and_no_real_one_for_a_reviewer(room):
    d = room.draft(subject="Hi {Person.firstName}", body="<p>{Contact.name}, {Parent.name} at [[eventName]]</p>")
    got = room.by(REY).call("POST", f"/drafts/{d['id']}/preview", {})
    assert got["subject"] == "Hi Jordan" and "Jordan Example" in got["bodyHtml"] and got["invented"] is True
    assert got["leftoverTokens"] == ["{Parent.name}"] and got["appTokens"] == ["[[eventName]]"]
    assert "invented person" in room.call("POST", f"/drafts/{d['id']}/preview", {"contactId": "k1"}, ok=False)
    assert "Dana Whitcomb" in room.by(ANA).call("POST", f"/drafts/{d['id']}/preview", {"contactId": "k1"})["bodyHtml"]
    assert template_review.fill("", "{Person.name}", {"name": "<b>A</b>"})[1] == "&lt;b&gt;A&lt;/b&gt;"


def test_the_page_draws_the_review_only_when_it_is_on():
    page = (ROOT / "frontend/shared/template-editor.html").read_text()
    for name in ("sendBtn", "approveBtn", "returnBtn", "releaseBtn"):
        assert re.search(rf'id="{name}" data-review hidden>', page), name
    js = (ROOT / "frontend/shared/template-editor.js").read_text()
    assert "if (who.review) reviewOn();" in js and ".disabled" not in js
    assert "if (d.why[key]) { notice(o.cannot, d.why[key]); return; }" in js


def test_a_crm_that_fails_after_the_action_says_it_was_done(room, monkeypatch):
    d = room.act(room.draft(subject="New"), "send")

    async def down(*a, **k):
        raise EspoError("get EmailTemplate/t2 failed: HTTP 502")
    monkeypatch.setattr(template_editor, "read_one", down)
    assert "That was done" in room.by(REY).act(d, "approve", ok=False)
    assert room.store.rows[d["id"]]["state"] == "approved"
