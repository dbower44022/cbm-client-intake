"""Telling people about a review (prds/179-review-email-templates-plan.md,
task 3; RT7): the Reminders, and the email to the people the author names."""

from __future__ import annotations

import pytest

from comms import template_reminders as tr
from core.config import get_settings
from portal import needs, reminder_store
from tests.test_template_review import ADA, ANA, API, REY, SAM, Room, _user

KIM = _user("u-kim", "Kim Third")


class Reader:
    """The chapter's own key: the team, and where each person is written to."""

    def __init__(self):
        self.users = [{"id": u["userId"], "name": u["name"], "isActive": True} for u in (ANA, REY, KIM)]
        self.users.append({"id": "u-old", "name": "Gone Long Ago", "isActive": False})
        self.mail = {"u-ana": "ana@chapter.org", "u-rey": "rey@chapter.org", "u-kim": "kim@bma.test"}

    async def list(self, entity, **kw):
        if entity != "Team":
            return {"list": []}
        return {"list": [{"id": "team1", "name": "Marketing Admin Team"}, {"id": "x", "name": "Another"}]}

    async def list_related(self, entity, rid, link, **kw):
        assert (entity, rid, link) == ("Team", "team1", "users")
        return {"list": self.users}

    async def get(self, entity, rid, select=None):
        return {"id": rid, "emailAddress": self.mail.get(rid, "")}


class Dismissed:
    def __init__(self):
        self.rows = {}

    async def dismissed(self, uid):
        return {k: None for u, k in self.rows if u == uid}

    async def dismiss(self, uid, key, detail=None):
        self.rows[uid, key] = detail


@pytest.fixture
def room(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("HOME_V2", "true")
    monkeypatch.setenv("HOME_REMINDER_RULES", "true")
    monkeypatch.setenv("OPS_MAILBOX", "info@chapter.org")
    monkeypatch.setenv("MENTOR_EMAIL_DOMAIN", "chapter.org")
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", "bma.test")
    monkeypatch.setenv("APP_BASE_URL", "https://apps.chapter.org/")
    r = Room(monkeypatch)
    r.reader, r.sent, r.gone = Reader(), [], Dismissed()
    monkeypatch.setattr("portal.router._org_client", lambda settings: r.reader)
    monkeypatch.setattr("portal.router.current_user", lambda request, key=None: r.user)
    reminder_store.use(r.gone)

    async def send(settings, to, subject, body):
        r.sent.append((to, subject, body))
    monkeypatch.setattr("passwords.mail.send_shared", send)

    async def own(client, uid):
        return "kim@bma.test" if uid == "u-kim" else None
    monkeypatch.setattr("sessions.service.resolve_user_mailbox", own)
    yield r
    from comms import template_comments, template_drafts

    template_drafts.use(None)
    template_comments.use(None)
    reminder_store.use(None)
    get_settings.cache_clear()


def _rows(room, user):
    room.by(user)
    room.user.clear()
    room.user.update(user)
    got = room.http.get("/api/portal/home/needs").json()
    assert "templates" not in got["unavailable"], got
    return [i for i in got["items"] if i["kind"] in ("review", "reviewed")]


# --- the Reminders ------------------------------------------------------------


def test_everyone_in_the_group_but_the_author_is_reminded_until_it_is_decided(room):
    d = room.by(ANA).act(room.by(ANA).draft(subject="New"), "send")
    for who in (REY, KIM, ADA):
        (row,) = _rows(room, who)
        assert (row["kind"], row["chip"], row["tone"], row["name"]) == ("review", "Review", "amber", "Welcome")
        assert row["reason"] == "Email template to review, sent by Ana Author"
        assert row["url"] == f"/shared/template-editor.html?draft={d['id']}" and row["dismissUrl"] == needs.DISMISS_URL
    assert _rows(room, ANA) == [] and _rows(room, SAM) == []
    room.by(REY).act(d, "approve")
    assert _rows(room, KIM) == []
    (row,) = _rows(room, ANA)
    assert row["kind"] == "reviewed" and row["reason"] == "Email template approved by Rey Reviewer. It can be released"
    room.by(ANA).act(d, "release")
    assert _rows(room, ANA) == []


def test_it_ends_on_a_return_and_on_taking_back(room):
    d = room.by(ANA).act(room.by(ANA).draft(subject="New"), "send")
    room.by(ANA).act(d, "take-back")
    assert _rows(room, REY) == []
    room.by(ANA).act(d, "send")
    room.by(REY).act(d, "return", comment="Shorter")
    assert _rows(room, KIM) == []
    (row,) = _rows(room, ANA)
    assert row["reason"] == "Email template returned by Rey Reviewer, with comments" and "Shorter" not in str(row)


def test_dismissed_it_stays_away_until_the_draft_is_sent_again(room):
    d = room.by(ANA).act(room.by(ANA).draft(subject="New"), "send")
    (row,) = _rows(room, REY)
    assert room.http.post(needs.DISMISS_URL, json={"key": row["dismiss"]}).status_code == 200
    assert _rows(room, REY) == [] and len(_rows(room, KIM)) == 1
    room.by(ANA).act(d, "take-back")
    room.by(ANA).act(d, "send")
    from datetime import timedelta
    room.store.rows[d["id"]]["submitted_at"] += timedelta(seconds=5)
    (again,) = _rows(room, REY)
    assert again["dismiss"] != row["dismiss"]


def test_the_types_are_switched_off_and_are_on_the_settings_screen_only_with_the_review(room, monkeypatch):
    from portal import reminder_rules

    room.by(ANA).act(room.by(ANA).draft(subject="New"), "send")
    keys = [t["key"] for t in reminder_rules.screen(get_settings())["types"]]
    assert "review" in keys and "reviewed" in keys
    monkeypatch.setenv("HOME_REMINDER_SETTINGS", '{"types": {"review": {"on": false}}}')
    get_settings.cache_clear()
    assert _rows(room, REY) == []
    monkeypatch.setenv("HOME_REMINDER_SETTINGS", "")
    monkeypatch.setenv("TEMPLATE_REVIEW", "false")
    get_settings.cache_clear()
    assert _rows(room, REY) == [] and "review" not in [t["key"] for t in reminder_rules.screen(get_settings())["types"]]


# --- the email ----------------------------------------------------------------


def test_nobody_named_no_email(room):
    got = room.by(ANA).call("POST", f"/drafts/{room.by(ANA).draft(subject='New')['id']}/send", {"version": 1})
    assert got["told"] == [] and room.sent == []


def test_only_the_people_named_are_emailed_at_their_chapter_address(room):
    d = room.by(ANA).draft(subject="Secret new subject")
    assert [p["name"] for p in room.by(ANA).call("GET", f"/drafts/{d['id']}/people")["people"]] == ["Kim Third", "Rey Reviewer"]
    got = room.by(ANA).call("POST", f"/drafts/{d['id']}/send", {"version": 1, "notify": ["u-rey"]})
    ((to, subject, body),) = room.sent
    assert to == ["rey@chapter.org"] and subject == "Please review the email template “Welcome”"
    assert f"https://apps.chapter.org/shared/template-editor.html?draft={d['id']}" in body
    assert "Secret new subject" not in body + subject and got["told"] == ["Emailed: Rey Reviewer."]
    logged = room.logged[-1]["details"]["fields"]
    assert logged["emailed"] == {"from": "", "to": "Rey Reviewer"}


def test_a_training_address_and_an_unknown_one_are_skipped_and_said(room):
    room.reader.users.append({"id": "u-lee", "name": "Lee Outside", "isActive": True})
    room.reader.mail["u-lee"] = "lee@gmail.com"
    d = room.by(ANA).draft(subject="New")
    got = room.by(ANA).call("POST", f"/drafts/{d['id']}/send", {"version": 1, "notify": ["u-kim", "u-lee", "u-rey"]})
    assert [m[0] for m in room.sent] == [["rey@chapter.org"]] and got["draft"]["state"] == "review"
    said = " ".join(got["told"])
    assert "Kim Third: a training address" in said and "Lee Outside: no chapter email address" in said


def test_an_email_that_fails_never_stops_the_review(room, monkeypatch):
    async def down(*a):
        raise RuntimeError("no mail")
    monkeypatch.setattr("passwords.mail.send_shared", down)
    d = room.by(ANA).draft(subject="New")
    got = room.by(ANA).call("POST", f"/drafts/{d['id']}/send", {"version": 1, "notify": ["u-rey"]})
    assert got["draft"]["state"] == "review" and "could not be sent" in " ".join(got["told"])


@pytest.mark.parametrize("who", ["u-ana", "u-sam", "u-old", "anyone@example.com"])
def test_an_author_an_outsider_or_an_address_cannot_be_named(room, who):
    d = room.by(ANA).draft(subject="New")
    said = room.by(ANA).call("POST", f"/drafts/{d['id']}/send", {"version": 1, "notify": [who]}, ok=False)
    assert "no longer among those who can review" in said and room.sent == []
    assert room.store.rows[d["id"]]["state"] == "draft"


def test_with_no_shared_mailbox_the_author_is_told(room, monkeypatch):
    monkeypatch.setenv("OPS_MAILBOX", "")
    get_settings.cache_clear()
    d = room.by(ANA).draft(subject="New")
    assert room.by(ANA).call("POST", f"/drafts/{d['id']}/send", {"version": 1, "notify": ["u-rey"]})["told"] == [tr.NO_MAILBOX]
    assert API and room.sent == []
