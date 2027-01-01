"""Shared email templates in a chapter (prds/179-review-email-templates-plan.md,
task 5; RT6, RT7, RT8): received over the real chapter API from a central
system in memory into a CRM in memory; local versions; the two wordings side by
side; and the reviews a chapter tells its own people of."""

from __future__ import annotations

import base64
import io
import json

import httpx
import pytest

from comms import shared_templates, template_drafts, template_sync as sync
from core.config import Settings, get_settings
from core.espo import EspoError
from scripts.dev.template_review_preview import Crm
from tests.test_central_signin import _clear, run  # noqa: F401 — _clear is a fixture
from tests.test_central_templates import ANN, MARK, Room


class ChapterCrm(Crm):
    """A chapter's CRM, whose clock moves at every change."""

    def __init__(self):
        super().__init__()
        self.records.clear()
        self.writes, self.deny, self.tick = [], False, 0

    def _stamped(self, rid):
        self.tick += 1
        self.records[rid]["modifiedAt"] = f"2027-01-01 00:{self.tick // 60:02}:{self.tick % 60:02}"

    async def create(self, entity, payload):
        if self.deny:
            raise EspoError("create EmailTemplate failed: HTTP 403 Forbidden")
        got = await super().create(entity, {"categoryId": "", "attachmentsIds": [], **payload})
        self._stamped(got["id"])
        self.writes.append(("create", payload["name"]))
        return got

    async def update(self, entity, rid, payload):
        if self.deny:
            raise EspoError("update EmailTemplate failed: HTTP 403 Forbidden")
        await super().update(entity, rid, payload)
        self._stamped(rid)
        self.writes.append(("update", self.records[rid]["name"]))

    def add(self, rid, name, subject, body):
        self.records[rid] = {"id": rid, "name": name, "subject": subject, "body": body, "categoryId": "", "attachmentsIds": []}
        self._stamped(rid)

    def named(self, name):
        return [r for r in self.records.values() if r["name"] == name]


class Chapter(Room):
    """The central system of ``Room``, and the chapter that is enrolled there."""

    def __init__(self, monkeypatch):
        monkeypatch.setenv("TEMPLATES_FROM_CENTRAL", "true")
        super().__init__(monkeypatch)
        self.kept = shared_templates.MemorySharedStore()
        shared_templates.use(self.kept)
        self.crm, self.sent = ChapterCrm(), []

        async def send(settings, to, subject, body):
            self.sent.append((to, subject, body))
        monkeypatch.setattr("passwords.mail.send_shared", send)
        self.here = dict(templates_from_central=True, ops_mailbox="info@chapter.org", mentor_email_domain="example.org",
                         app_base_url="https://apps.chapter.org")
        monkeypatch.setattr(sync, "shared_store", lambda settings: self.kept)

    def check(self, **more):
        run(sync.check_in(self.settings(**{**self.here, **more}), self.link, transport=self.transport, force=True, crm=self.crm))
        return self.kept.now

    def shared(self, **fields):
        """Released at the central system; its id there."""
        return self.release(self.draft(**fields))["id"]

    def again(self, tid, **fields):
        return self.release(self.draft(template_id=tid, **fields))

    def row(self, tid):
        return self.kept.data[tid]

    def on(self):
        return self.settings(**self.here)


@pytest.fixture
def ch(monkeypatch):
    yield Chapter(monkeypatch)
    from central.templates import store as template_store

    template_store.use(None)
    shared_templates.use(None)
    template_drafts.use(None)


PDF = {"filename": "map.pdf", "contentType": "application/pdf", "dataBase64": base64.b64encode(b"%PDF-1").decode()}


# --- receiving ----------------------------------------------------------------


def test_a_released_template_arrives_and_a_draft_never_does(ch):
    d = ch.draft(name="Client news", subject="From [[orgName]]")
    d = ch.call(ANN, "POST", f"/drafts/{d['id']}/attachments", {"version": 1, **PDF})["draft"]
    assert ch.check()["result"] == "ok" and ch.crm.records == {}
    tid = ch.release(d)["id"]
    ch.draft(name="Unapproved", subject="Secret")
    assert ch.check()["message"] == ""
    (r,) = ch.crm.records.values()
    assert (r["name"], r["subject"], r["body"]) == ("Client news", "From [[orgName]]", "<p>Hello</p>")
    assert [ch.crm.data[a] for a in r["attachmentsIds"]] == [b"%PDF-1"]
    assert ch.row(tid)["local"] is None and ch.row(tid)["crm"]["id"] == r["id"]
    # Nothing changed: nothing is fetched and nothing is written.
    n = len(ch.crm.writes)
    ch.check()
    assert len(ch.crm.writes) == n


def test_a_new_revision_arrives_and_the_chapters_category_stays(ch):
    tid = ch.shared()
    ch.check()
    (r,) = ch.crm.records.values()
    r["categoryId"] = "c-client"
    ch.crm._stamped(r["id"])
    ch.again(tid, subject="Better")
    ch.check()
    (r,) = ch.crm.records.values()
    assert (r["subject"], r["categoryId"]) == ("Better", "c-client") and ch.row(tid)["local"] is None
    assert ch.row(tid)["crm"]["revision"] == 2


def test_other_wording_of_the_same_name_is_never_overwritten(ch):
    ch.crm.add("mine", "Welcome", "Our subject", "<p>Our words</p>")
    before = json.dumps(ch.crm.records)
    tid = ch.shared()
    ch.check()
    ch.again(tid, body="<p>Newer</p>")
    ch.check()
    assert json.dumps(ch.crm.records) == before and ch.crm.writes == []
    assert ch.row(tid)["local"]["kept"] == 0 and sync.about(ch.row(tid))["compare"] is True
    # The network sees which chapter and since when, and no word of it.
    page = ch.call(ANN, "GET", f"/templates/{tid}")
    assert [x["chapter"] for x in page["local"]] == ["Business Mentors Association"] and "Our words" not in str(page)


def test_the_same_wording_is_taken_as_the_shared_one_and_an_empty_one_is_filled(ch):
    ch.crm.add("same", "Welcome", "Hi", "<p>Hello</p>\r\n")
    ch.crm.add("empty", "MentorAssignmentNotice", "New Client Assigned", "<p>&nbsp;</p>")
    a, b = ch.shared(), ch.shared(name="MentorAssignmentNotice", body="<p>Real words</p>")
    ch.check()
    assert ch.row(a)["crm"]["id"] == "same" and ch.row(a)["local"] is None
    assert ch.crm.records["empty"]["body"] == "<p>Real words</p>" and ch.row(b)["local"] is None
    assert ch.crm.writes == [("update", "MentorAssignmentNotice")]
    assert run(sync.status(ch.on())) == "Shared email templates: 2 received, 0 with a local version here."


def test_of_two_templates_of_one_name_none_is_overwritten(ch):
    ch.crm.add("a", "Welcome", "Hi", "<p>Hello</p>")
    ch.crm.add("b", "Welcome", "Hi", "<p>Another</p>")
    tid = ch.shared()
    ch.check()
    assert ch.crm.writes == [] and ch.row(tid)["local"] and ch.row(tid)["crm"]["id"] == "b"


@pytest.mark.parametrize("newer", [False, True])
def test_wording_changed_in_the_crm_becomes_a_local_version(ch, newer):
    tid = ch.shared()
    ch.check()
    (r,) = ch.crm.records.values()
    r["subject"] = "Changed by hand"
    ch.crm._stamped(r["id"])
    if newer:
        ch.again(tid, subject="Newer")
    ch.check()
    assert ch.crm.records[r["id"]]["subject"] == "Changed by hand" and ch.row(tid)["local"]["kept"] == 1
    assert sync.about(ch.row(tid))["compare"] is newer


def test_a_change_made_just_before_the_write_is_seen(ch):
    """The CRM's list is read once for every template; the wording is read
    again just before each write."""
    tid = ch.shared()
    ch.check()
    (r,) = ch.crm.records.values()
    ch.again(tid, subject="Newer")
    listed = ch.crm.list

    async def then_changed(entity, **kw):
        got = await listed(entity, **kw)
        if (kw.get("where") or [{}])[0].get("attribute") == "id":
            r["subject"] = "Typed this second"
        return got
    ch.crm.list = then_changed
    ch.check()
    assert r["subject"] == "Typed this second" and ch.row(tid)["local"]


def test_a_template_lost_from_the_crm_arrives_again(ch):
    """As after the training system's nightly reset."""
    tid = ch.shared()
    ch.check()
    ch.crm.records.clear()
    ch.check()
    assert len(ch.crm.named("Welcome")) == 1 and ch.row(tid)["crm"]["id"] in ch.crm.records


def test_a_retired_template_stays_as_the_chapters_own(ch):
    tid = ch.shared()
    ch.check()
    ch.call(MARK, "DELETE", f"/templates/{tid}")
    ch.check()
    assert len(ch.crm.records) == 1 and ch.row(tid)["retired_at"] is not None
    assert run(sync.rows_by_template(ch.on())) == {}


def test_the_central_system_not_answering_changes_nothing(ch, monkeypatch):
    tid = ch.shared()
    ch.check()
    ch.again(tid, subject="Newer")
    crm, rows = json.dumps(ch.crm.records), str(ch.kept.data)

    class Down(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            raise httpx.ConnectError("down")
    up, ch.transport = ch.transport, Down()
    state = ch.check()
    assert state["result"] == "unreachable" and "stays in use" in state["message"]
    assert json.dumps(ch.crm.records) == crm and str(ch.kept.data) == rows
    # Switched off there.
    ch.transport = up
    monkeypatch.delenv("CENTRAL_TEMPLATES")
    get_settings.cache_clear()
    assert ch.check()["result"] == "off" and json.dumps(ch.crm.records) == crm
    # An older central system is not even asked.
    monkeypatch.setenv("CENTRAL_TEMPLATES", "true")
    get_settings.cache_clear()
    ch.link.row["central_api_version"] = "1.7"
    assert ch.check()["result"] == "older" and json.dumps(ch.crm.records) == crm


def test_switched_off_nothing_arrives_and_what_came_stays(ch):
    tid = ch.shared()
    ch.check()
    ch.again(tid, subject="Newer")
    ch.check(templates_from_central=False)
    assert ch.crm.named("Welcome")[0]["subject"] == "Hi"
    assert Settings(_env_file=None, templates_from_central=False).templates_from_central is False
    assert run(sync.rows_by_template(ch.settings(templates_from_central=False))) == {}


def test_a_missing_grant_is_said_and_the_template_arrives_once_it_is_given(ch):
    ch.crm.deny = True
    tid = ch.shared()
    state = ch.check()
    assert state["result"] == "problem" and "create, read and edit on Email Templates" in state["message"]
    assert ch.row(tid)["crm"] is None and "create, read and edit" in run(sync.status(ch.on()))
    ch.crm.deny = False
    assert ch.check()["result"] == "ok" and ch.row(tid)["crm"]


def test_the_check_in_with_the_central_system_runs_it(ch, monkeypatch):
    from reporting import service as reporting

    ch.shared()
    monkeypatch.setattr(sync, "own_client", lambda settings: ch.crm)
    run(reporting.run_once(ch.on(), ch.link, None, force=True, transport=ch.transport))
    assert len(ch.crm.named("Welcome")) == 1
    ch.crm.records.clear()
    run(reporting.run_once(ch.settings(**{**ch.here, "templates_from_central": False}), ch.link, None, force=True,
                           transport=ch.transport))
    assert ch.crm.records == {}


# --- telling this chapter's own people (RT7) ----------------------------------


def test_reviews_at_the_central_system_are_reminders_here_and_only_the_named_get_an_email(ch, monkeypatch):
    async def own(client, uid):
        return {"u-mark": "mark@chapter.org"}.get(uid)
    monkeypatch.setattr("sessions.service.resolve_user_mailbox", own)
    d = ch.draft(name="Spring", subject="Secret subject")
    ch.call(ANN, "POST", f"/drafts/{d['id']}/send", {"version": 1, "notify": [f"{ch.chapter_id}/u-mark"]})
    ch.check()
    ((to, subject, body),) = ch.sent
    assert to == ["mark@chapter.org"] and "shared email template “Spring”" in subject
    assert f"https://apps.chapter.org/reporting/open?draft={d['id']}" in body and "Secret subject" not in body
    ch.check()
    assert len(ch.sent) == 1                       # once for each sending
    (r,) = run(sync.reminders(ch.on(), {"userId": "u-mark"}, chooses=False))
    assert (r["kind"], r["shared"], r["url"]) == ("review", True, f"/reporting/open?draft={d['id']}")
    from portal import needs

    (row,) = needs.template_items([r], r["at"])
    assert row["reason"].startswith("Shared email template to review, sent by Ann Author (Business Mentors Association)")
    assert len(row["key"]) < 190
    assert run(sync.reminders(ch.on(), {"userId": "u-ann"}, chooses=False)) == []
    ch.act(MARK, {**d, "version": 1}, "return", comment="Shorter")
    ch.check()
    assert run(sync.reminders(ch.on(), {"userId": "u-mark"}, chooses=False)) == []
    (r,) = run(sync.reminders(ch.on(), {"userId": "u-ann"}, chooses=False))
    assert (r["kind"], r["state"]) == ("reviewed", "returned") and ch.kept.now["emailed"] == []


def test_new_shared_wording_is_a_reminder_for_those_who_choose(ch):
    ch.crm.add("mine", "Welcome", "Ours", "<p>Ours</p>")
    tid = ch.shared()
    ch.check()
    assert run(sync.reminders(ch.on(), {"userId": "u-x"}, chooses=False)) == []
    (r,) = run(sync.reminders(ch.on(), {"userId": "u-x"}, chooses=True))
    assert (r["kind"], r["key"], r["url"]) == ("wording", f"{tid}:1", "/shared/template-editor.html?id=mine&compare=1")


# --- the release into the repository ------------------------------------------


def test_the_export_writes_only_what_the_program_holds_and_refuses_what_would_break(ch, tmp_path):
    from fastapi.testclient import TestClient

    from core.crypto import SecretCipher
    from scripts import export_templates_from_central as export
    from tests.test_central_signin import BASE, KEY

    for name, subject, body in (("EventReminder", "Soon: [[eventName]]", "<p>Come</p>"), ("Welcome", "Hi", "<p>Hello</p>"),
                                ("ClientResourcesLink", "Yours", "<p>No link here</p>")):
        ch.shared(name=name, subject=subject, body=body)
    path, out = tmp_path / "r.json", io.StringIO()
    path.write_text("{}")
    token = SecretCipher(KEY).decrypt(ch.link.row["token"])
    client = TestClient(ch.app, base_url=BASE)
    assert export.run(client, BASE, token, write=False, path=path, out=out) == 1
    assert path.read_text() == "{}" and "EventReminder: new" in out.getvalue() and "Dry run" in out.getvalue()
    assert "Welcome: not carried" in out.getvalue() and "ClientResourcesLink: refused" in out.getvalue()
    export.run(client, BASE, token, write=True, path=path, out=out)
    assert json.loads(path.read_text()) == {"EventReminder": {"subject": "Soon: [[eventName]]", "body": "<p>Come</p>", "revision": 1}}


def test_the_programs_wording_gives_way_to_the_released_one(monkeypatch):
    from comms import released_templates

    monkeypatch.setitem(released_templates.RELEASED, "EventReminder", {"subject": "S", "body": "B", "revision": 3})
    assert released_templates.wording("EventReminder", "old", "old") == ("S", "B")
    assert released_templates.wording("EventSurvey", "old", "body") == ("old", "body")
