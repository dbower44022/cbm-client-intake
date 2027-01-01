"""A chapter's own version of a shared email template
(prds/179-review-email-templates-plan.md, task 5; RT6), through the editor's
routes, with the chapter's review on and off."""

from __future__ import annotations

import pytest

from comms import shared_templates, template_comments, template_drafts, template_sync as sync
from comms.template_drafts import now
from core.config import get_settings
from tests.test_template_review import ANA, REY, SAM, Room

SHARED = {"subject": "Welcome", "body": "<p>Hello</p>", "category": "", "attachments": []}


@pytest.fixture(params=["reviewed", "unreviewed"])
def room(request, monkeypatch):
    get_settings.cache_clear()
    r = Room(monkeypatch, TEMPLATES_FROM_CENTRAL="true", TEMPLATE_REVIEW="true" if request.param == "reviewed" else "false")
    r.reviewed = request.param == "reviewed"
    r.kept = shared_templates.MemorySharedStore()
    shared_templates.use(r.kept)

    import asyncio

    async def follow():
        wording, modified = await sync._read(r.crm, "t2")
        await r.kept.put({"id": "s1", "name": "Welcome", "revision": 1, "wording": SHARED, "received_at": now(), "local": None,
                          "crm": {"id": "t2", "modified": modified, "mark": sync._mark(wording), "revision": 1, "files": None}})
    asyncio.run(follow())
    yield r
    shared_templates.use(None)
    template_drafts.use(None)
    template_comments.use(None)
    get_settings.cache_clear()


def _change(room, ok=True, local=False, **fields):
    """Change t2's wording the way this chapter does."""
    if not room.reviewed:
        return room.call("PUT", "/templates/t2", {"changes": fields, "local": local}, ok)
    mark = room.by(ANA).call("GET", "/templates/t2")["mark"]
    got = room.by(ANA).call("POST", "/drafts", {"templateId": "t2", "mark": mark, "fields": fields, "local": local}, ok)
    if not ok:
        return got
    d = room.by(REY).act(room.by(ANA).act(got["draft"], "send"), "approve")
    return room.by(ANA).act(d, "release")


def _newer(room, **wording):
    row = room.kept.data["s1"]
    row.update(revision=row["revision"] + 1, wording={**SHARED, **wording})


def test_a_shared_template_is_changed_only_as_a_local_version(room):
    page = room.call("GET", "/templates/t2")
    assert page["shared"] == {"revision": 1, "latest": 1, "local": False, "since": "", "by": "", "compare": False, "problem": ""}
    said = _change(room, ok=False, subject="Ours")
    assert room.status == 409 and "Make a local version" in said and room.crm.updates == []
    _change(room, local=True, subject="Ours")
    shared = room.call("GET", "/templates/t2")["shared"]
    assert shared["local"] is True and shared["by"] == "Ana Author" and shared["compare"] is False
    # From then on it is changed as any other.
    _change(room, subject="Ours again")
    assert room.crm.records["t2"]["subject"] == "Ours again"
    assert {t["name"]: bool(t["shared"]) for t in room.call("GET", "/templates")["templates"]} == {"EventReminder": False, "Welcome": True}


def test_a_change_of_the_category_alone_is_not_a_local_version(room):
    _change(room, local=True, categoryId="")
    assert room.call("GET", "/templates/t2")["shared"]["local"] is False


def test_an_attachment_is_wording_too(room):
    if room.reviewed:
        return                          # files go on a draft, which was started as a local version
    body = {"filename": "a.pdf", "contentType": "application/pdf", "dataBase64": "QUJD"}
    assert "Make a local version" in room.call("POST", "/templates/t2/attachments", body, ok=False)
    assert "Make a local version" in room.call("DELETE", "/templates/t2/attachments/a1", ok=False)
    assert room.call("DELETE", "/templates/t2/attachments/a1?local=true")["shared"]["local"] is True


def test_it_is_not_deleted_here(room):
    assert "would arrive again" in room.call("DELETE", "/templates/t2", ok=False) and "t2" in room.crm.records


def test_new_shared_wording_is_compared_and_kept_or_used(room):
    _change(room, local=True, subject="Ours")
    _newer(room, subject="Theirs", body="<p>Theirs, [[orgName]]</p>")
    assert room.call("GET", "/templates/t2")["shared"]["compare"] is True
    both = room.call("GET", "/templates/t2/shared")
    assert (both["ours"]["subject"], both["shared"]["subject"], both["revision"]) == ("Ours", "Theirs", 2)
    room.by(REY).call("POST", "/templates/t2/shared/keep", {"revision": 2})
    assert room.call("GET", "/templates/t2")["shared"]["compare"] is False and room.crm.records["t2"]["subject"] == "Ours"
    _newer(room, subject="Theirs at last")
    assert room.call("GET", "/templates/t2")["shared"]["compare"] is True
    assert "Newer shared wording" in room.call("POST", "/templates/t2/shared/use", {"revision": 2, "mark": both["ours"]["mark"]}, ok=False)
    assert "was changed while" in room.call("POST", "/templates/t2/shared/use", {"revision": 3, "mark": "x"}, ok=False)
    room.call("POST", "/templates/t2/shared/use", {"revision": 3, "mark": both["ours"]["mark"]})
    assert room.crm.records["t2"]["subject"] == "Theirs at last"
    page = room.call("GET", "/templates/t2")
    assert page["shared"]["local"] is False and page["shared"]["revision"] == 3
    fields = room.logged[-1]["details"]["fields"]
    assert fields["subject"] == {"from": "Ours", "to": "Theirs at last"} and fields["version"]["to"] == "Shared, revision 3"


def test_the_shared_wording_is_not_a_change_in_the_crm(room, monkeypatch):
    if not room.reviewed:
        return                          # the line is the review's
    _change(room, local=True, subject="Ours")
    _newer(room, subject="Theirs")
    mark = room.call("GET", "/templates/t2/shared")["ours"]["mark"]
    room.by(REY).call("POST", "/templates/t2/shared/use", {"revision": 2, "mark": mark})
    assert room.call("GET", "/templates/t2")["changedOutside"] == []
    monkeypatch.setenv("TEMPLATES_FROM_CENTRAL", "false")
    get_settings.cache_clear()
    assert room.call("GET", "/templates/t2")["changedOutside"] == []
    # A change by hand after that is still told.
    room.crm.records["t2"]["subject"] = "By hand"
    assert "Subject" in room.call("GET", "/templates/t2")["changedOutside"]


def test_only_those_who_approve_choose_and_an_open_draft_comes_first(room):
    _change(room, local=True, subject="Ours")
    _newer(room, subject="Theirs")
    mark = room.call("GET", "/templates/t2/shared")["ours"]["mark"]
    for what in ("keep", "use"):
        assert "Only the Marketing Admin Team" in room.by(SAM).call("POST", f"/templates/t2/shared/{what}", {"revision": 2, "mark": mark}, ok=False)
    if room.reviewed:
        room.by(ANA).draft("t2", subject="Half done")
        said = room.by(REY).call("POST", "/templates/t2/shared/use", {"revision": 2, "mark": mark}, ok=False)
        assert "has a draft" in said and room.crm.records["t2"]["subject"] == "Ours"


def test_switched_off_the_editor_is_as_before(room, monkeypatch):
    monkeypatch.setenv("TEMPLATES_FROM_CENTRAL", "false")
    get_settings.cache_clear()
    assert "shared" not in room.call("GET", "/templates/t2") and "fromCentral" not in room.call("GET", "/session")
    _change(room, subject="Ours")
    room.call("GET", "/templates/t2/shared", ok=False)
    assert room.status == 404
