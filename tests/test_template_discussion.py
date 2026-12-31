"""The Discussion beside a draft email template (TEMPLATE_REVIEW;
prds/179-review-email-templates-plan.md, task 2; rulings RT2, RT3, RT4), tried
through the routes. The page and the drawing tool:
``test_template_discussion_browser.py``."""

from __future__ import annotations

import base64

import pytest

from comms import template_review
from core.config import get_settings
from core.espo import EspoError
from tests.test_template_review import ANA, API, REY, SAM, _user, room  # noqa: F401 (room is a fixture)

PNG = b"\x89PNG\r\n\x1a\n" + b"p" * 20
JPEG = b"\xff\xd8\xff\xe0" + b"j" * 20
OUT = _user("u-out", "Olga Outside", ["Mentor Team"])


def _say(room, d, text="Shorten it", ok=True, picture=None, shows="A box round the subject", version=None):
    body = {"version": version or d["version"], "text": text}
    if picture is not None:
        body.update(pictureBase64=base64.b64encode(picture).decode(), pictureText=shows)
    return room.call("POST", f"/drafts/{d['id']}/comments", body, ok)


def _get(room, path):
    return room.http.get(API + path)


def test_a_comment_names_its_writer_and_its_version_and_changes_no_draft(room):
    d = room.act(room.draft(subject="New"), "send")
    got = room.by(REY).call(
        "POST", f"/drafts/{d['id']}/comments", {"version": 1, "text": " Shorten it\nplease ", "author": "Ana", "author_id": "u-ana"})
    (c,) = got["comments"]
    assert (c["text"], c["author"], c["version"], c["dealt"], c["picture"]) == ("Shorten it\nplease", "Rey Reviewer", 1, False, False)
    # Commenting makes nobody an author, so Rey may still approve.
    now = room.call("GET", f"/drafts/{d['id']}")
    assert now["draft"]["authors"] == ["Ana Author"] and now["draft"]["why"]["approve"] == ""
    assert now["discussion"]["comments"] == [c] and room.call("GET", "/templates/t2")["discussion"]["comments"] == [c]
    # A comment on the version read, after someone saved another; never on one that does not exist.
    d = room.by(ANA).save(d, subject="Newer")
    assert [c["version"] for c in _say(room, d, version=1)["comments"]] == [1, 1]
    assert "no such version" in _say(room, d, ok=False, version=3)
    assert "Write a comment" in _say(room, d, "  ", ok=False) and "longer than 4,000" in _say(room, d, "x" * 4001, ok=False)


@pytest.mark.parametrize("data, kind", [(PNG, "image/png"), (JPEG, "image/jpeg")])
def test_a_picture_is_kept_and_served_as_what_it_is(room, data, kind):
    d = room.draft(subject="New")
    (c,) = _say(room, d, "", picture=data)["comments"]
    assert c["picture"] is True and c["pictureText"] == "A box round the subject"
    r = _get(room, f"/comments/{c['id']}/picture")
    assert r.content == data and r.headers["content-type"] == kind
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["cache-control"] == "private, no-store"


def test_a_picture_too_large_or_of_another_kind_is_refused_in_words(room):
    d = room.draft(subject="New")
    exact = PNG + b"\0" * (template_review.MAX_PICTURE - len(PNG))
    assert len(_say(room, d, picture=exact)["comments"]) == 1
    for big in (exact + b"\0", exact + b"\0" * 5_000_000):
        assert "larger than 1.5 MB" in _say(room, d, ok=False, picture=big)
    for other in (b"GIF89a....", b"<svg xmlns='http://www.w3.org/2000/svg' onload='alert(1)'/>", b"<html>", b"%PDF-1.4"):
        assert "Only a PNG or JPEG" in _say(room, d, ok=False, picture=other)
    assert "Say in words" in _say(room, d, ok=False, picture=PNG, shows=" ")
    assert "could not be read" in room.call("POST", f"/drafts/{d['id']}/comments",
                                            {"version": 1, "pictureBase64": "@@@", "pictureText": "x"}, ok=False)
    assert len(room.talk.rows) == 1


def test_nobody_outside_the_teams_gets_a_comment_a_picture_or_a_file(room, monkeypatch):
    d = room.attach(room.draft(subject="New"))
    (c,) = _say(room, d, picture=PNG)["comments"]
    own = d["attachments"][1]["file"]
    paths = [f"/comments/{c['id']}/picture", f"/drafts/{d['id']}/comments", f"/drafts/{d['id']}/attachments/{own}",
             f"/drafts/{d['id']}/attachments/a1"]
    room.crm.download_attachment = None                    # never asked
    room.user.clear()
    room.user.update(OUT)
    for path in paths:
        r = _get(room, path)
        assert r.status_code == 403 and b"ABC" not in r.content and PNG not in r.content, path
    assert "may not open" in _say(room, d, ok=False)
    assert room.http.post(f"{API}/comments/{c['id']}/dealt", json={"dealt": True}).status_code == 403
    room.user.clear()                                      # signed out
    monkeypatch.setattr("comms.template_editor_router.current_user", lambda request, key=None: None)
    assert [_get(room, p).status_code for p in paths] == [401] * 4
    assert len(room.talk.rows) == 1 and not room.talk.rows[c["id"]]["dealt_at"]


def test_with_the_review_off_the_routes_are_not_there(room, monkeypatch):
    d = room.draft(subject="New")
    (c,) = _say(room, d, picture=PNG)["comments"]
    monkeypatch.setattr(get_settings(), "template_review", False)
    assert _get(room, f"/comments/{c['id']}/picture").status_code == 404
    assert _get(room, f"/drafts/{d['id']}/attachments/a1").status_code == 404
    _say(room, d, ok=False)
    assert room.status == 404 and "discussion" not in room.call("GET", "/templates/t2")


def test_a_file_attached_to_a_draft_opens_as_a_safe_type(room):
    d = room.draft(subject="New")
    d = room.attach(d, name="plan “A”.pdf", data=b"%PDF-1.4 x")
    d = room.attach(d, name="page.html", data=b"<script>1</script>")
    pdf, page = [a["file"] for a in d["attachments"][1:]]

    async def download(attachment_id):
        assert attachment_id == "a1"
        return b"<svg onload='1'/>", "image/svg+xml"
    room.crm.download_attachment = download
    room.by(SAM).call("GET", f"/drafts/{d['id']}")         # any member of the teams, a reviewer too
    r = _get(room, f"/drafts/{d['id']}/attachments/{pdf}")
    assert (r.content, r.headers["content-type"]) == (b"%PDF-1.4 x", "application/pdf")
    assert r.headers["content-disposition"] == "inline; filename*=UTF-8''plan%20%E2%80%9CA%E2%80%9D.pdf"
    # A page or a drawing that could run is only ever a download, whatever the CRM or the sender calls it.
    for file_id in (page, "a1"):
        r = _get(room, f"/drafts/{d['id']}/attachments/{file_id}")
        assert r.headers["content-type"] == "application/octet-stream" and r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["content-disposition"].startswith("attachment;")


def test_only_the_drafts_own_files_open(room):
    d = room.draft(subject="New")

    async def gone(attachment_id):
        raise EspoError("download attachment a1 failed: HTTP 404 Not Found")
    room.crm.download_attachment = gone
    assert "no longer attached" in room.call("GET", f"/drafts/{d['id']}/attachments/another-crm-file", ok=False)
    assert "“guide.pdf” is no longer in the CRM" in room.call("GET", f"/drafts/{d['id']}/attachments/a1", ok=False)
    other = room.attach(room.draft("", name="Other"))
    room.call("GET", f"/drafts/{d['id']}/attachments/{other['attachments'][0]['file']}", ok=False)
    assert room.status == 404


def test_dealt_with_and_open_again(room):
    d = room.draft(subject="New")
    (c,) = room.by(REY).call(
        "POST", f"/drafts/{d['id']}/comments", {"version": 1, "text": "Shorten it"})["comments"]
    got = room.by(ANA).call("POST", f"/comments/{c['id']}/dealt", {"dealt": True})["comments"][0]
    assert got["dealt"] and got["dealtBy"] == "Ana Author" and got["dealtAt"]
    n = len(room.logged)
    room.by(REY).call("POST", f"/comments/{c['id']}/dealt", {"dealt": True})
    assert len(room.logged) == n and room.talk.rows[c["id"]]["dealt_by_name"] == "Ana Author"
    assert room.call("POST", f"/comments/{c['id']}/dealt", {"dealt": False})["comments"][0]["dealt"] is False
    assert "no longer exists" in room.call("POST", "/comments/none/dealt", {"dealt": True}, ok=False)


def test_an_approval_names_every_open_comment_it_was_shown(room):
    d = room.act(room.draft(subject="New"), "send")
    a = _say(room, d, "One")["comments"][0]["id"]
    assert "have not been shown" in room.by(REY).act(d, "approve", ok=False) and room.status == 409
    b = _say(room, d, "Two")["comments"][1]["id"]
    assert "have not been shown" in room.act(d, "approve", ok=False, shown=[a])
    room.call("POST", f"/comments/{b}/dealt", {"dealt": True})
    assert room.act(d, "approve", shown=[a])["state"] == "approved"


def test_comments_stay_after_a_release_and_go_with_a_discarded_draft(room):
    d = room.act(room.draft(subject="New"), "send")
    c = _say(room, d, "Kept", picture=PNG)["comments"][0]["id"]
    d = room.by(REY).act(d, "approve", shown=[c])
    page = room.call("POST", f"/drafts/{d['id']}/release", {"version": 1})
    assert page["draft"] is None and page["discussion"]["comments"] == []
    (review,) = page["discussion"]["earlier"]
    assert review["releasedAt"] and [x["text"] for x in review["comments"]] == ["Kept"]
    assert _get(room, f"/comments/{c}/picture").content == PNG
    assert "was released" in _say(room, d, ok=False)
    # Dealt with after the release, while the next draft is written.
    new = room.by(ANA).draft(subject="Next")
    _say(room, new, "On the next")
    got = room.call("POST", f"/comments/{c}/dealt", {"dealt": True})
    assert [x["text"] for x in got["comments"]] == ["On the next"] and got["earlier"][0]["comments"][0]["dealt"]
    # An open comment of an earlier review does not hold up the next approval's list.
    room.call("POST", f"/comments/{c}/dealt", {"dealt": False})
    page = room.call("DELETE", f"/drafts/{new['id']}?version=1")
    assert page["discussion"]["comments"] == [] and len(room.talk.rows) == 1
    room.by(ANA).draft(subject="Again")
    room.call("DELETE", "/templates/t2")
    assert room.store.rows[new["id"]]["state"] == "discarded"


def test_every_comment_and_mark_reaches_the_action_log(room):
    d = room.draft(subject="New")
    c = _say(room, d, "Shorten it", picture=PNG)["comments"][0]["id"]
    room.call("POST", f"/comments/{c}/dealt", {"dealt": True})
    room.call("POST", f"/comments/{c}/dealt", {"dealt": False})
    said, dealt, again = room.logged[-3:]
    assert [e["action"] for e in (said, dealt, again)] == [
        "Template draft comment added", "Template draft comment dealt with", "Template draft comment opened again"]
    assert said["details"]["fields"] == {"comment": {"from": "", "to": "Shorten it"},
                                         "picture": {"from": "", "to": "A box round the subject"}}
    assert dealt["details"]["fields"] == {"commentState": {"from": "Open", "to": "Dealt with"}}
    assert dealt["details"]["draftId"] == d["id"] and "Shorten it" in dealt["summary"]


def test_no_database_word_reaches_the_member(room, monkeypatch):
    d = room.draft(subject="New")

    async def down(*a, **k):
        raise OSError("connection refused")
    monkeypatch.setattr(room.talk, "add", down)
    assert _say(room, d, ok=False) == "The comment could not be posted: the application's database did not answer. Try again."
