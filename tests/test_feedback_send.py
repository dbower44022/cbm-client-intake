"""Asking a client for feedback (rulings FS1 to FS8, Doug, 12-14-26;
``prds/feedback-send-plan.md``): the pop-up's payload and that opening it
creates nothing; Send making the link, the email and the record together,
once, under a double press and a retry; the failed email; one open survey per
client, an automatic one included; the reminder; the cancel; the list of
surveys sent, old rows included; no figures on a mentor's tab; the mentor's
Reminders row; the opted-out and training checks on the mentor's path; the
thanks sentence; the "no longer valid" page's title; the staff send through
the same flow; the automatic moments; the migration.

The application database is ``tests/feedback_fakes.MemoryFeedbackStore`` and
``tests/survey_fakes.MemoryStore``; the CRM is ``tests/feedback_fakes.FakeCrm``."""
from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.branding import render_text
from feedback import channels, flow, moments, sending
from feedback import config as cfg
from feedback import email as fb_email
from feedback.purpose import WHO_READS, surveys
from surveys.definitions import latest
from tests.feedback_fakes import FakeCrm, MemoryFeedbackStore, Outbox, settings
from tests.survey_fakes import MemoryStore

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 14, 15, 0, tzinfo=timezone.utc)
ENG = "6620engagement01"
PROFILE = "6620mentorprof01"
JOE = {"userId": "u-joe", "userName": "joe.mentor", "name": "Joe Mentor", "isAdmin": False,
       "teams": ["Mentor Team", "Mentor Administration Team"], "roles": [], "token": "t"}
KITTY = {"userId": "u-kitty", "userName": "kitty.cat", "name": "Kitty Cat", "isAdmin": False,
         "teams": ["Mentor Administration Team"], "roles": [], "token": "t"}
TOKEN = "window-token-0001"


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _node(script: str) -> str:
    return subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True,
                          check=True).stdout


def _world():
    crm = FakeCrm()
    crm.add("CEngagement", {"id": ENG, "name": "Brightline — mentoring",
                            "clientOrganizationName": "Brightline Bakehouse",
                            "engagementStatus": "Active", "mentorProfileId": PROFILE,
                            "mentorProfileName": "Joe Mentor", "assignedUsersIds": ["u-joe"],
                            "primaryEngagementContactId": "c-dana"})
    for cid, name, email, extra in (
        ("c-dana", "Dana Whitcomb", "dana@example.com", {}),
        ("c-opt", "Omar Optout", "omar@example.com", {"emailAddressIsOptedOut": True}),
        ("c-none", "Nell Noaddress", "", {}),
        ("c-member", "Mia Member", "mia@example.com", {"cContactType": ["Mentor"]}),
        ("c-train", "Pat Trainee", "pat@bma.test", {}),
        ("c-lee", "Lee Second", "lee@example.com", {}),
    ):
        crm.add("Contact", {"id": cid, "name": name, "firstName": name.split()[0],
                            "emailAddress": email, "cContactType": ["Client"], **extra})
    crm.links[("CEngagement", ENG, "engagementContacts")] = [
        "c-dana", "c-opt", "c-none", "c-member", "c-train", "c-lee"]
    return crm


def _settings(**kw):
    return settings(sandbox_address_domain="bma.test", **kw)


def _channel(kind=flow.MENTOR, *, out=None, fail=None, unavailable="", user=None, pause=False):
    out = out if out is not None else []

    async def send(to, subject, body):
        if pause:
            await asyncio.sleep(0)
        if fail:
            raise fail
        out.append({"to": to, "subject": subject, "body": body})
        return None

    ch = flow.Channel(kind, user or (JOE if kind == flow.MENTOR else KITTY), send,
                      unavailable=unavailable, mailbox="joe@example-mentors.org",
                      signature_html="<p>Joe Mentor<br>Example Mentors</p>" if kind == flow.MENTOR else "")
    ch.out = out
    return ch


class World:
    def __init__(self, **kw):
        self.crm, self.store, self.links = _world(), MemoryFeedbackStore(), MemoryStore()
        self.s = _settings(**kw)

    def kw(self, channel):
        return dict(client=self.crm, store=self.store, survey_store=self.links,
                    surveys=surveys(), channel=channel)

    def preview(self, channel=None, **more):
        return run(flow.preview(self.s, **self.kw(channel or _channel()), engagement_id=ENG,
                                now=more.pop("now", NOW), **more))

    def send(self, channel=None, contact="c-dana", token=TOKEN, now=NOW, **more):
        return run(flow.send_now(self.s, **self.kw(channel or _channel()), engagement_id=ENG,
                                 contact_id=contact, token=token, now=now, **more))

    def remind(self, link_id, channel=None, token="remind-token-01", now=NOW, **more):
        return run(flow.remind(self.s, **self.kw(channel or _channel()), engagement_id=ENG,
                               link_id=link_id, token=token, now=now, **more))

    def sent(self, viewer=JOE, now=NOW, responses=None):
        return run(flow.sent_list(self.s, store=self.store, survey_store=self.links,
                                  engagement_ids=[ENG], viewer=viewer, responses=responses,
                                  now=now))

    def automatic(self, key="sessions:" + ENG, moment=cfg.MOMENT_SESSIONS, now=NOW, out=None,
                  when_open="skip", survey_key=cfg.SURVEY_MENTORING):
        who = run(sending.contact_recipient(self.crm, "c-dana"))
        return run(sending.send(
            self.s, store=self.store, survey_store=self.links, surveys=surveys(), send_key=key,
            survey_key=survey_key, moment=moment, entity_type="CEngagement", record_id=ENG,
            who=who, data={"engagement_id": ENG, "mentor_profile_id": PROFILE},
            display_name="Brightline Bakehouse",
            context={"mentorFirst": "Joe", "company": "Brightline Bakehouse"}, quiet=False,
            sender=out or Outbox(), now=now, when_open=when_open))


# --- FS1: the pop-up shows everything, and creates nothing ------------------------------

def test_the_pop_up_lists_every_contact_with_the_address_and_the_reason():
    w = World()
    p = w.preview()
    by = {c["id"]: c for c in p["contacts"]}
    assert [c["id"] for c in p["contacts"]][0] == "c-dana" and by["c-dana"]["primary"]
    assert by["c-dana"]["address"] == "dana@example.com" and by["c-dana"]["reason"] is None
    assert by["c-opt"]["reason"] == "Opted out of email"
    assert by["c-none"]["reason"] == "No email address"
    assert by["c-member"]["reason"] == render_text("A member of {{abbr}}, not a client")
    assert by["c-train"]["reason"] == "A training address, which this system never emails"
    assert by["c-lee"]["reason"] is None
    assert p["defaultContactId"] == "c-dana"
    # A contact who cannot be asked has no email to show.
    assert by["c-opt"]["message"] is None and by["c-dana"]["message"]["kind"] == "survey"


def test_the_reasons_are_the_automatic_sends_own_check():
    """One check for the three paths (FS8): every reason the pop-up words is
    one ``skip_reason`` gives, so they can never disagree."""
    w = World()
    for cid in ("c-opt", "c-none", "c-member", "c-train", "c-dana"):
        who = run(sending.contact_recipient(w.crm, cid))
        raw = run(sending.skip_reason(w.s, w.store, who, quiet=False, now=NOW, shared=False))
        shown = next(c["reason"] for c in w.preview()["contacts"] if c["id"] == cid)
        assert (raw is None) == (shown is None)
        if raw:
            assert raw in sending.REASON_ON_SCREEN


def test_the_questions_come_from_the_live_definition():
    p = World().preview()
    survey = latest(surveys(), cfg.SURVEY_MENTORING)
    want = [render_text(q.label) for s in survey.sections for q in s.questions]
    assert [q["label"] for q in p["survey"]["questions"]] == want
    assert [q["required"] for q in p["survey"]["questions"]] == [True] + [False] * (len(want) - 1)
    first = p["survey"]["questions"][0]
    assert first["how"] == "A number from 0 to 10 (0: Not at all likely, 10: Extremely likely)"
    assert p["survey"]["questions"][1]["how"] == "Yes or No"
    assert p["survey"]["whoReads"] == render_text(WHO_READS)
    assert "{{org}}" not in json.dumps(p)
    # The client's own page is built from the same line.
    from feedback.purpose import PAGE
    assert WHO_READS in PAGE.consent_intro


def test_the_email_is_shown_as_it_will_go_with_the_link_as_its_words():
    w = World()
    msg = next(c for c in w.preview()["contacts"] if c["id"] == "c-dana")["message"]
    assert msg["subject"] == "How is your mentoring going?"
    body = msg["bodyHtml"]
    assert "Hello Dana," in body and "our work together on Brightline Bakehouse" in body
    assert ">Answer the survey</span>" in body and "href" not in body and "/survey/" not in body
    assert body.endswith("<p>Joe Mentor<br>Example Mentors</p>")       # the signature
    assert body.index("Hello Dana,") < body.index(fb_email.NOTE_SLOT) < body.index("I would like")
    # What is shown with a note typed in is exactly what is sent with it.
    note = "Thank you for Tuesday.\nSee you soon.\n\n<b>Joe</b> & co"
    w.send(note=note)
    sent = _last(w)
    shown = body.replace(fb_email.NOTE_SLOT, fb_email.note_html(note))
    url = re.search(r'href="(https://apps\.example\.org/survey/[^"]+)"', sent["body"]).group(1)
    assert fb_email.for_preview(sent["body"].replace(url, fb_email.PREVIEW_LINK)) == shown
    assert "&lt;b&gt;Joe&lt;/b&gt; &amp; co" in sent["body"] and "<br>See you soon." in sent["body"]


def _last(w):
    return w._ch.out[-1]


@pytest.fixture(autouse=True)
def _one_channel(monkeypatch):
    """``World.send`` with no channel uses one kept on the world, so a test
    can read what went."""
    real_send, real_remind, real_preview = World.send, World.remind, World.preview

    def ch(self):
        if not hasattr(self, "_ch"):
            self._ch = _channel()
        return self._ch

    monkeypatch.setattr(World, "send", lambda self, channel=None, **kw: real_send(
        self, channel or ch(self), **kw))
    monkeypatch.setattr(World, "remind", lambda self, link_id, channel=None, **kw: real_remind(
        self, link_id, channel or ch(self), **kw))
    monkeypatch.setattr(World, "preview", lambda self, channel=None, **kw: real_preview(
        self, channel or ch(self), **kw))


def test_opening_the_pop_up_creates_nothing():
    w = World()
    w.preview()
    w.preview()
    assert w.store.sends == {} and w.links.links == {} and w.links.rows == {}
    assert w.crm.created == [] and w.crm.updated == [] and w._ch.out == []


def test_email_not_available_is_said_before_anything_is_typed_and_nothing_is_created():
    w = World()
    ch = _channel(unavailable="Email cannot be sent from this system.")
    p = w.preview(ch)
    assert p["sending"] == {"available": False, "reason": "Email cannot be sent from this system.",
                            "from": "joe@example-mentors.org"}
    with pytest.raises(flow.FlowError, match="Nothing was created") as err:
        w.send(ch)
    assert err.value.status == 503
    assert w.store.sends == {} and w.links.links == {} and ch.out == []


def test_the_mentor_channel_says_why_email_cannot_be_sent(monkeypatch):
    s = _settings(gmail_sync=False, espo_dry_run=True)
    ch = run(channels.mentor_channel(s, FakeCrm(), JOE, cfg=None, parent_id=ENG, api_client=None))
    assert "Email cannot be sent" in ch.unavailable and "Tell" in ch.unavailable
    s = _settings(gmail_sync=True)
    monkeypatch.setattr("comms.service.get_store", lambda settings: object())

    async def no_mailbox(client, user_id):
        return None

    monkeypatch.setattr("sessions.service.resolve_user_mailbox", no_mailbox)
    ch = run(channels.mentor_channel(s, FakeCrm(), JOE, cfg=None, parent_id=ENG, api_client=None))
    assert "Your profile has no" in ch.unavailable
    assert run(channels.staff_channel(_settings(ops_mailbox=""), KITTY)).unavailable
    assert not run(channels.staff_channel(_settings(), KITTY)).unavailable


# --- FS2: the fixed email and the one personal note ----------------------------------

def test_the_note_is_plain_text_escaped_with_its_line_breaks():
    assert fb_email.note_html("") == "" and fb_email.note_html("  \n ") == ""
    assert fb_email.note_html("a\nb\n\n\nc") == "<p>a<br>b</p><p>c</p>"
    out = fb_email.note_html('<a href="https://x.example">x</a> & "q" \'s')
    assert "<a" not in out and "&lt;a href=&quot;https://x.example&quot;&gt;" in out


def test_a_note_over_the_limit_is_refused_and_nothing_is_sent():
    w = World()
    with pytest.raises(flow.FlowError, match=f"The most a note can hold is {cfg.NOTE_MAX}"):
        w.send(note="x" * (cfg.NOTE_MAX + 1))
    assert w.store.sends == {} and w.links.links == {}
    assert w.send(note="x" * cfg.NOTE_MAX)["status"] == "sent"


def test_the_mentor_cannot_change_the_recipient_subject_or_text():
    """Send takes a contact of the engagement, a note and a token. Nothing
    else: an address, a subject or a body sent to the route is not read."""
    from sessions.router import FeedbackSendIn

    assert set(FeedbackSendIn.model_fields) == {"contactId", "note", "token"}
    w = World()
    with pytest.raises(flow.FlowError, match="not a client contact on this engagement"):
        w.send(contact="c-elsewhere")


def test_the_mentors_send_goes_from_their_own_mailbox_through_the_one_send_path(monkeypatch):
    calls = {}

    class Gmail:
        mailbox = "joe@example-mentors.org"

        async def aclose(self):
            calls["closed"] = True

    async def gmail_for_user(settings, client, user):
        return Gmail()

    async def send_message(**kw):
        calls["send"] = kw
        return {"writeBack": {"ok": False}, "ingestWarning": ""}

    async def signature(client, user_id):
        return "<p>Joe</p>"

    async def mailbox(client, user_id):
        return "joe@example-mentors.org"

    async def touch(cfg_, client, parent_id, when):
        calls["touched"] = parent_id

    monkeypatch.setattr("comms.service.get_store", lambda settings: "comms-store")
    monkeypatch.setattr("comms.service.gmail_for_user", gmail_for_user)
    monkeypatch.setattr("comms.service.send_message", send_message)
    monkeypatch.setattr("comms.service.user_signature", signature)
    monkeypatch.setattr("sessions.service.resolve_user_mailbox", mailbox)
    monkeypatch.setattr("sessions.service.touch_last_contact", touch)
    ch = run(channels.mentor_channel(_settings(gmail_sync=True), "crm", JOE, cfg="CFG",
                                     parent_id=ENG, api_client="API"))
    assert not ch.unavailable and ch.mailbox == "joe@example-mentors.org"
    assert ch.signature_html == "<p>Joe</p>"
    warning = run(ch.send("dana@example.com", "S", "<p>B</p>"))
    kw = calls["send"]
    assert kw["to"] == ["dana@example.com"] and kw["subject"] == "S" and kw["body_html"] == "<p>B</p>"
    assert kw["cfg"] == "CFG" and kw["parent_id"] == ENG and kw["user"] == JOE
    assert kw["user_client"] == "crm" and kw["api_client"] == "API" and kw["store"] == "comms-store"
    assert calls["touched"] == ENG and calls["closed"]
    assert warning == "The email was sent, but recording it in the CRM failed."


# --- FS3: Send creates and sends together, once ---------------------------------------

def test_send_makes_the_link_the_email_and_the_row_together():
    w = World()
    res = w.send(note="Thanks for Tuesday.")
    assert res["status"] == "sent" and not res["already"]
    assert res["toName"] == "Dana Whitcomb" and res["toAddress"] == "dana@example.com"
    [link] = w.links.links.values()
    [row] = w.store.sends.values()
    assert row["outcome"] == "sent" and row["link_id"] == link["id"] == res["linkId"]
    assert row["moment"] == cfg.MOMENT_ON_DEMAND and row["email"] == "dana@example.com"
    assert link["data"]["sent_by"] == "mentor" and link["data"]["sent_by_name"] == "Joe Mentor"
    [mail] = w._ch.out
    assert mail["to"] == "dana@example.com"
    assert f"https://apps.example.org/survey/{link['token']}" in mail["body"]
    assert "<p>Thanks for Tuesday.</p>" in mail["body"]
    assert "Your answers go to me and to the staff of Example Mentors." in mail["body"]


def test_a_second_press_and_a_retry_are_the_same_send():
    w = World()
    w.send()
    again = w.send()
    assert again == {"status": "sent", "already": True, "linkId": again["linkId"]}
    assert len(w._ch.out) == 1 and len(w.links.links) == 1 and len(w.store.sends) == 1


def test_two_presses_at_the_same_moment_send_one_survey():
    w = World()
    ch = _channel(pause=True)

    async def both():
        return await asyncio.gather(
            flow.send_now(w.s, **w.kw(ch), engagement_id=ENG, contact_id="c-dana", token=TOKEN, now=NOW),
            flow.send_now(w.s, **w.kw(ch), engagement_id=ENG, contact_id="c-dana", token=TOKEN, now=NOW),
            return_exceptions=True)

    first, second = run(both())
    assert first["status"] == "sent"
    assert isinstance(second, flow.FlowError) and second.code == "busy"
    assert len(ch.out) == 1 and len(w.links.links) == 1


def test_two_windows_send_one_survey():
    w = World()
    w.send(token="window-token-aaaa")
    with pytest.raises(flow.FlowError) as err:
        w.send(token="window-token-bbbb")
    assert err.value.code == "open" and err.value.status == 409
    assert len(w._ch.out) == 1 and len(w.links.links) == 1


def test_a_failed_email_leaves_no_working_link_and_nothing_counted():
    w = World()
    bad = _channel(fail=RuntimeError("Gmail said no"))
    with pytest.raises(flow.FlowError) as err:
        w.send(bad)
    text = str(err.value)
    assert err.value.code == "failed" and err.value.status == 502
    assert "The email to Dana Whitcomb was not sent." in text
    assert "No survey is out" in text and "Press Send to try again." in text
    [link] = w.links.links.values()
    assert link["replaced_at"] is not None and link["data"]["unsent"] is True
    [row] = w.store.sends.values()
    assert row["outcome"] == "failed"
    # Not counted towards the quiet period, not open, and never on the list.
    assert run(w.store.recently_sent("dana@example.com", NOW - timedelta(days=30))) is False
    who = run(sending.contact_recipient(w.crm, "c-dana"))
    assert run(flow.open_links(w.links, "CEngagement", ENG, who, NOW)) == []
    assert w.sent() == []
    # The client's page for that link is the "no longer valid" page.
    from surveys.service import link_is_open
    assert not link_is_open(link, NOW)
    # The same window pressed again sends, once.
    res = w.send()
    assert res["status"] == "sent" and len(w._ch.out) == 1
    assert [r["state"] for r in w.sent()] == ["waiting"]


def test_a_failed_automatic_send_closes_its_link_too():
    w = World()
    assert w.automatic(out=Outbox(fail=True), when_open="skip") == "failed"
    [link] = w.links.links.values()
    assert link["replaced_at"] is not None and link["data"]["unsent"] is True
    assert w.sent() == []


# --- FS8: the mentor's path applies the same checks -------------------------------------

@pytest.mark.parametrize("contact, words", [
    ("c-opt", "Omar Optout cannot be asked: opted out of email. Nothing was sent."),
    ("c-train", "Pat Trainee cannot be asked: a training address, which this system never "
                "emails. Nothing was sent."),
    ("c-none", "Nell Noaddress cannot be asked: no email address. Nothing was sent."),
])
def test_the_mentors_send_refuses_who_the_automatic_sends_refuse(contact, words):
    w = World()
    with pytest.raises(flow.FlowError) as err:
        w.send(contact=contact)
    assert str(err.value) == words
    assert w.store.sends == {} and w.links.links == {} and w._ch.out == []


def test_a_member_is_never_asked():
    w = World()
    with pytest.raises(flow.FlowError, match="Mia Member cannot be asked: a member of"):
        w.send(contact="c-member")


# --- FS4: one open survey per client at a time ----------------------------------------

def test_an_automatic_survey_that_is_open_stops_a_second_and_offers_a_reminder():
    w = World()
    assert w.automatic(now=NOW - timedelta(days=3)) == "sent"
    dana = next(c for c in w.preview()["contacts"] if c["id"] == "c-dana")
    [open_] = dana["open"]
    assert open_["why"] == "After the third session" and open_["toName"] == "Dana Whitcomb"
    assert open_["sentAt"].startswith("2026-12-11") and open_["until"].startswith("2027-01-10")
    assert dana["message"]["kind"] == "reminder"
    with pytest.raises(flow.FlowError) as err:
        w.send()
    assert err.value.code == "open"
    assert "has not been answered yet, so a second one was not sent" in str(err.value)
    assert len(w.links.links) == 1 and w._ch.out == []
    # Another contact of the same engagement has nothing open.
    assert w.send(contact="c-lee", token="window-token-lee1")["status"] == "sent"


def test_a_reminder_repeats_the_same_link_and_is_recorded():
    w = World(feedback_link_days=60)
    first = w.send(now=NOW - timedelta(days=40))
    [link] = w.links.links.values()
    res = w.remind(first["linkId"], note="Still keen to hear.")
    assert res["status"] == "sent" and res["linkId"] == link["id"]
    assert len(w.links.links) == 1                                   # no second link
    mail = w._ch.out[-1]
    assert mail["subject"] == "A reminder: a short survey about your mentoring"
    assert f"/survey/{link['token']}" in mail["body"] and "<p>Still keen to hear.</p>" in mail["body"]
    assert "went to you on November 4" in mail["body"]
    assert "The survey stays open until January 3." in mail["body"]
    rows = [r for r in w.store.sends.values() if r["moment"] == cfg.MOMENT_REMINDER]
    assert len(rows) == 1 and rows[0]["outcome"] == "sent" and rows[0]["link_id"] == link["id"]
    # A reminder does not extend the quiet period: only the survey counts.
    assert run(w.store.recently_sent("dana@example.com", NOW - timedelta(days=30))) is False
    [row] = w.sent()
    assert row["state"] == "waiting" and len(row["reminders"]) == 1
    # The same press again is the same reminder.
    assert w.remind(first["linkId"])["already"] is True and len(w._ch.out) == 2


def test_a_staff_reminder_speaks_for_the_organization():
    w = World()
    first = w.send()
    staff = _channel(flow.STAFF)
    w.remind(first["linkId"], staff)
    body = staff.out[0]["body"]
    assert "we would still like to hear from you" in body
    assert "your mentoring with Joe on Brightline Bakehouse" in body
    assert body.endswith("<p>Thank you,<br>Example Mentors</p>")


def test_a_failed_reminder_leaves_the_survey_as_it_was():
    w = World()
    first = w.send()
    with pytest.raises(flow.FlowError, match="The reminder to Dana Whitcomb was not sent") as err:
        w.remind(first["linkId"], _channel(fail=RuntimeError("no")))
    assert "The survey is still open and unchanged" in str(err.value)
    assert [r["state"] for r in w.sent()] == ["waiting"] and w.sent()[0]["reminders"] == []


def test_no_reminder_for_a_survey_that_is_no_longer_waiting():
    w = World()
    first = w.send()
    run(flow.cancel(w.s, survey_store=w.links, engagement_id=ENG, link_id=first["linkId"], now=NOW))
    with pytest.raises(flow.FlowError, match="That survey was cancelled, so no reminder was sent"):
        w.remind(first["linkId"])


# --- FS5: cancel, and the list of every survey sent ------------------------------------

def test_cancel_closes_the_link_and_lets_a_fresh_survey_go():
    w = World()
    first = w.send()
    out = run(flow.cancel(w.s, survey_store=w.links, engagement_id=ENG, link_id=first["linkId"],
                          now=NOW + timedelta(hours=1)))
    assert out["toName"] == "Dana Whitcomb"
    link = w.links.links[first["linkId"]]
    assert link["replaced_at"] is not None
    assert [r["state"] for r in w.sent(now=NOW + timedelta(hours=2))] == ["cancelled"]
    with pytest.raises(flow.FlowError, match="was cancelled, so there is nothing to cancel"):
        run(flow.cancel(w.s, survey_store=w.links, engagement_id=ENG, link_id=first["linkId"]))
    again = w.send(token="window-token-0002", now=NOW + timedelta(hours=2))
    assert again["status"] == "sent" and again["linkId"] != first["linkId"]
    assert [r["state"] for r in w.sent(now=NOW + timedelta(hours=3))] == ["waiting", "cancelled"]


def _old_flow_row(w, *, days_ago, created_by="joe.mentor"):
    """A row as the older flow wrote it: a link and a ``sent`` row made when
    the composer opened, with nothing saying who sent it or whether it went."""
    at = NOW - timedelta(days=days_ago)
    key = f"ondemand:old{days_ago}"
    run(w.store.claim(key, moment=cfg.MOMENT_ON_DEMAND, survey_key=cfg.SURVEY_MENTORING,
                      entity_type="CEngagement", record_id=ENG, email="dana@example.com",
                      contact_id="c-dana", created_by=created_by, now=at))
    link = run(w.links.create_link(
        purpose=cfg.PURPOSE, entity_type="CEngagement", record_id=ENG,
        data={"engagement_id": ENG, "survey_key": cfg.SURVEY_MENTORING,
              "moment": cfg.MOMENT_ON_DEMAND, "contact_id": "c-dana",
              "email": "dana@example.com", "name": "Dana Whitcomb"},
        display_name="Brightline Bakehouse", created_by=created_by, days=30,
        surveys=[(cfg.SURVEY_MENTORING, "mentoring-feedback.v2", None)], now=at))
    run(w.store.finish(key, "sent", link_id=link["id"], now=at))
    return link


def test_the_list_shows_each_survey_with_its_true_state_old_rows_included():
    w = World()
    expired = _old_flow_row(w, days_ago=45)
    answered = _old_flow_row(w, days_ago=20, created_by="someone.else")
    at = NOW - timedelta(days=18)
    run(w.links.submit(answered["id"], cfg.SURVEY_MENTORING, {"recommend": 9}, "tok", at))
    w.crm.add("CSurveyResponse", {"id": "r9", "surveyKey": cfg.SURVEY_MENTORING,
                                  "engagementId": ENG, "submittedAt": at.strftime("%Y-%m-%d %H:%M:%S")})
    responses = [{"id": "r9", "surveyKey": cfg.SURVEY_MENTORING, "engagementId": ENG,
                  "submittedAt": at.strftime("%Y-%m-%d %H:%M:%S")}]
    waiting = _old_flow_row(w, days_ago=5)
    rows = w.sent(responses=responses)
    assert [(r["linkId"], r["state"]) for r in rows] == [
        (waiting["id"], "waiting"), (answered["id"], "answered"), (expired["id"], "expired")]
    assert rows[0]["why"] == "Sent by you" and rows[1]["why"] == "Sent by hand"
    assert rows[1]["responseId"] == "r9" and rows[0]["responseId"] == ""
    assert rows[0]["toName"] == "Dana Whitcomb" and rows[0]["toAddress"] == "dana@example.com"
    assert rows[0]["survey"] == "Mentoring feedback" and rows[0]["until"].startswith("2027-01-08")
    # An old waiting row is open: a second survey is refused until it is
    # answered, cancelled or expired, and a reminder repeats its link.
    with pytest.raises(flow.FlowError) as err:
        w.send()
    assert err.value.code == "open"


def test_why_a_survey_went_is_said_in_plain_words():
    w = World(feedback_session_count=3)

    def link(moment, **data):
        return {"created_by": data.pop("created_by", "feedback sweep"),
                "data": {"moment": moment, **data}}

    said = lambda l, viewer=JOE: flow.why_words(l, viewer, w.s)   # noqa: E731
    assert said(link(cfg.MOMENT_SESSIONS)) == "After the third session"
    assert said(link(cfg.MOMENT_CLOSED)) == "When the engagement closed"
    assert said(link(cfg.MOMENT_EVALUATION)) == "After the evaluation"
    mine = link(cfg.MOMENT_ON_DEMAND, created_by="joe.mentor", sent_by="mentor", sent_by_name="Joe Mentor")
    assert said(mine) == "Sent by you" and said(mine, KITTY) == "Sent by Joe Mentor"
    staff = link(cfg.MOMENT_ON_DEMAND, created_by="kitty.cat", sent_by="staff", sent_by_name="Kitty Cat")
    assert said(staff) == "Sent by staff" and said(staff, KITTY) == "Sent by you"
    assert "On Demand" not in " ".join(said(l) for l in (mine, staff))
    assert flow.why_words(link(cfg.MOMENT_SESSIONS), JOE, _settings(feedback_session_count=12)) \
        == "After session 12"


# --- the automatic moments respect one open survey --------------------------------------

def test_an_automatic_moment_skips_a_client_with_an_open_survey_and_records_why():
    w = World()
    w.send()
    assert w.automatic() == "skipped:a survey is still open"
    row = w.store.sends["sessions:" + ENG]
    assert row["outcome"] == "skipped" and row["reason"] == sending.OPEN_SURVEY
    assert len(w.links.links) == 1
    # The evaluation survey counts the same open survey.
    assert w.automatic(key=f"evaluation:{ENG}:1", moment=cfg.MOMENT_EVALUATION,
                       survey_key=cfg.SURVEY_EVALUATION) == "skipped:a survey is still open"


def test_the_sweep_passes_the_rule_to_each_moment(monkeypatch):
    seen = []

    async def fake_send(settings_, **kw):
        seen.append((kw["moment"], kw["when_open"]))
        return "sent"

    monkeypatch.setattr(moments, "send", fake_send)
    w = World()
    sweep = moments.Sweep(w.s, w.crm, w.store, w.links, surveys(), now=NOW)
    run(sweep._send_engagement(ENG, key="a", survey_key=cfg.SURVEY_MENTORING,
                               moment=cfg.MOMENT_SESSIONS, quiet=True))
    run(sweep._send_engagement(ENG, key="b", survey_key=cfg.SURVEY_EVALUATION,
                               moment=cfg.MOMENT_EVALUATION, quiet=True))
    run(sweep._send_engagement(ENG, key="c", survey_key=cfg.SURVEY_MENTORING,
                               moment=cfg.MOMENT_CLOSED, quiet=False))
    # Ruling FS9: the closing survey replaces an open one; the others skip.
    assert seen == [(cfg.MOMENT_SESSIONS, "skip"), (cfg.MOMENT_EVALUATION, "skip"),
                    (cfg.MOMENT_CLOSED, "replace")]
    assert (flow.CLOSING_WHEN_OPEN, flow.AUTOMATIC_WHEN_OPEN) == ("replace", "skip")


@pytest.fixture
def _logged(monkeypatch):
    rows: list[dict] = []

    async def log_action(**kw):
        rows.append(kw)
        return True

    monkeypatch.setattr("core.action_log.log_action", log_action)
    return rows


def _closing(w, **kw):
    return w.automatic(key="closed:" + ENG, moment=cfg.MOMENT_CLOSED, when_open="replace", **kw)


def test_the_closing_survey_replaces_the_open_one(_logged):
    """Ruling FS9 (Doug, 12-14-26): the closing survey always goes (BE33) and
    the client has one open survey (FS4), the closing one."""
    w = World()
    first = w.send(now=NOW - timedelta(days=4))
    # The client had started the earlier survey and not submitted it.
    run(w.links.save_answers(first["linkId"], cfg.SURVEY_MENTORING, {"recommend": 7},
                             NOW - timedelta(days=1)))
    out = Outbox()
    assert _closing(w, out=out) == "sent"
    assert len(out.sent) == 1 and "has come to an end" in out.sent[0]["body"]
    old = w.links.links[first["linkId"]]
    new = next(l for l in w.links.links.values() if l["id"] != first["linkId"])
    # The earlier link is closed, so the client's old address shows the
    # engine's "no longer valid" page; the closing one is open.
    from surveys.service import link_is_open
    assert not link_is_open(old, NOW) and link_is_open(new, NOW)
    assert old["replaced_at"] == NOW and old["data"]["replaced_by"] == "closing"
    assert old["data"]["replaced_by_link"] == new["id"]
    who = run(sending.contact_recipient(w.crm, "c-dana"))
    assert [l["id"] for l in run(flow.open_links(w.links, "CEngagement", ENG, who, NOW))] == [new["id"]]
    # Nothing of the half-answered survey is submitted or carried over.
    old_rows = run(w.links.answers_for(first["linkId"]))
    assert [r["submitted_at"] for r in old_rows] == [None]
    assert run(w.links.answers_for(new["id"]))[0]["answers"] == {}
    assert w.crm.created == []                                    # no Survey Response
    # The tab: Cancelled, with the reason and the date; the new one Waiting.
    rows = {r["linkId"]: r for r in w.sent()}
    assert rows[first["linkId"]]["state"] == "cancelled"
    assert rows[first["linkId"]]["cancelReason"] == "replaced by the closing survey"
    assert rows[first["linkId"]]["cancelledAt"].startswith("2026-12-14")
    assert rows[new["id"]]["state"] == "waiting" and rows[new["id"]]["why"] == "When the engagement closed"
    assert rows[new["id"]]["cancelReason"] == ""
    # The action log: the automatic send's own entry, old and new as values.
    [entry] = _logged
    assert entry["action"] == "Feedback Survey Replaced" and entry["app"] == "System"
    assert entry["actor_name"] == "System: feedback surveys"
    assert entry["parent_type"] == "CEngagement" and entry["parent_id"] == ENG
    assert entry["summary"] == ("The feedback survey sent to Dana Whitcomb on 2026-12-10 was "
                                "replaced by the closing survey. Its link no longer works.")
    assert entry["details"]["fields"] == {
        "openFeedbackSurvey": {"from": "On Demand, sent 2026-12-10",
                               "to": "Engagement Closed, sent 2026-12-14"},
        "feedbackSurveyState": {"from": "Waiting", "to": "Cancelled"}}


def test_a_closing_email_that_fails_leaves_the_open_survey_open(_logged):
    """Send, then close: the earlier link is never closed for an email that
    did not go."""
    w = World()
    first = w.send(now=NOW - timedelta(days=4))
    assert _closing(w, out=Outbox(fail=True)) == "failed"
    old = w.links.links[first["linkId"]]
    assert old["replaced_at"] is None and "replaced_by" not in old["data"]
    assert [(r["linkId"], r["state"]) for r in w.sent()] == [(first["linkId"], "waiting")]
    assert _logged == []
    # The next pass sends it, and only then is the earlier one replaced.
    assert _closing(w, now=NOW + timedelta(hours=1)) == "sent"
    assert w.links.links[first["linkId"]]["replaced_at"] == NOW + timedelta(hours=1)
    assert sorted(r["state"] for r in w.sent(now=NOW + timedelta(hours=2))) == ["cancelled", "waiting"]
    assert len(_logged) == 1


def test_the_closing_survey_with_nothing_open_replaces_nothing(_logged):
    w = World()
    assert _closing(w) == "sent"
    assert _logged == [] and [r["state"] for r in w.sent()] == ["waiting"]
    # An answered or a cancelled survey is not open, so it is left as it is.
    w = World()
    first = w.send(now=NOW - timedelta(days=4))
    run(w.links.submit(first["linkId"], cfg.SURVEY_MENTORING, {"recommend": 9}, "t",
                       NOW - timedelta(days=1)))
    assert _closing(w) == "sent"
    assert w.links.links[first["linkId"]]["replaced_at"] is None and _logged == []


def test_a_replaced_survey_leaves_the_mentors_reminders_alone():
    """Reminders are about answers. A replaced survey has none."""
    from portal import needs

    w = World()
    w.send(now=NOW - timedelta(days=4))
    _closing(w)
    assert needs.feedback_items([], {ENG: "Brightline Bakehouse"}, NOW) == []
    assert w.store.seen_rows == {}


@node
def test_a_replaced_survey_reads_cancelled_with_its_reason():
    out = json.loads(_node("""
      const f = require('./frontend/shared/feedback.js').CBMFeedback;
      console.log(JSON.stringify([
        f.stateText({state: 'cancelled', cancelledAt: '2026-12-14T15:00:00+00:00',
                     cancelReason: 'replaced by the closing survey'}),
        f.stateText({state: 'cancelled', cancelledAt: '2026-12-14T15:00:00+00:00', cancelReason: ''}),
      ]));
    """))
    assert out == [["Cancelled", "replaced by the closing survey on Dec 14, 2026"],
                   ["Cancelled", "Dec 14, 2026"]]


# --- the routes: Client Management (the mentor) -----------------------------------------

def _app(monkeypatch, crm, *, user=JOE, home=False):
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request
    import feedback.runtime as rt

    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("FEEDBACK_SURVEYS", "true")
    monkeypatch.setenv("APP_BASE_URL", "https://apps.example.org")
    monkeypatch.setenv("OPS_MAILBOX", "info@example.org")
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", "bma.test")
    if home:
        monkeypatch.setenv("HOME_V2", "true")
    get_settings.cache_clear()
    for mod in ("sessions.router", "mentoradmin.router", "portal.router"):
        monkeypatch.setattr(f"{mod}.current_user", lambda request, key=None: user)
        monkeypatch.setattr(f"{mod}.client_for", lambda settings, u: crm)
    store, links = MemoryFeedbackStore(), MemoryStore()
    rt.use(feedback=store, surveys=links)
    out: list[dict] = []
    logged: list[dict] = []

    async def mentor_channel(settings_, client, u, *, cfg, parent_id, api_client):
        return _channel(out=out, user=u)

    async def shared(settings_, to, subject, body):
        out.append({"to": to[0], "subject": subject, "body": body, "shared": True})

    async def record_action(client, **kw):
        logged.append(kw)

    monkeypatch.setattr(channels, "mentor_channel", mentor_channel)
    monkeypatch.setattr(sending, "send_shared", shared)
    monkeypatch.setattr("core.action_log.record_action", record_action)
    app = create_app([info_request.SPEC])
    app.state.survey_store = links
    return app, store, links, out, logged


@pytest.fixture
def _stores_reset():
    yield
    import feedback.runtime as rt
    from core.config import get_settings

    rt.use()
    get_settings.cache_clear()


BASE = f"/mentorsessions/api/records/{ENG}/feedback"


def test_the_mentors_routes_preview_send_remind_cancel_and_log(monkeypatch, _stores_reset):
    crm = _world()
    app, store, links, out, logged = _app(monkeypatch, crm)
    with TestClient(app) as c:
        p = c.get(BASE + "/send-preview")
        assert p.status_code == 200, p.text
        body = p.json()
        assert body["host"] == "mentor" and body["note"] == {
            "allowed": True, "max": cfg.NOTE_MAX, "slot": fb_email.NOTE_SLOT}
        # Opening the pop-up: no link, no row, no action-log row, no email.
        assert links.links == {} and store.sends == {} and logged == [] and out == []

        r = c.post(BASE + "/send", json={"contactId": "c-dana", "note": "Hello there.", "token": TOKEN})
        assert r.status_code == 200, r.text
        assert r.json()["toName"] == "Dana Whitcomb" and "linkId" not in r.json()
        assert "/survey/" not in r.text                           # the link never reaches the page
        assert len(out) == 1 and len(links.links) == 1
        [entry] = logged
        assert entry["action"] == "Feedback Survey Sent" and entry["parent_id"] == ENG
        assert entry["summary"] == "Mentoring feedback survey sent to Dana Whitcomb."
        fields = entry["details"]["fields"]
        assert fields["feedbackSurveySentTo"] == {"from": None, "to": "Dana Whitcomb <dana@example.com>"}
        assert fields["personalNote"] == {"from": None, "to": "Hello there."}

        # The same press again: the same send, one email, one log row.
        again = c.post(BASE + "/send", json={"contactId": "c-dana", "token": TOKEN})
        assert again.status_code == 200 and again.json()["already"] is True
        assert len(out) == 1 and len(logged) == 1

        # A second survey is refused while that one is open.
        second = c.post(BASE + "/send", json={"contactId": "c-dana", "token": "another-window-1"})
        assert second.status_code == 409 and second.headers["X-CBM-Refusal"] == "open"

        listed = c.get(BASE).json()
        [row] = listed["sent"]
        assert row["state"] == "waiting" and row["why"] == "Sent by you"
        assert "contacts" not in listed

        rem = c.post(f"{BASE}/sends/{row['linkId']}/remind", json={"token": "remind-press-01"})
        assert rem.status_code == 200, rem.text
        assert logged[-1]["action"] == "Feedback Survey Reminder Sent"
        assert logged[-1]["details"]["fields"]["feedbackReminderSentTo"]["to"].startswith("Dana")
        assert len(out) == 2 and len(links.links) == 1
        assert len(c.get(BASE).json()["sent"][0]["reminders"]) == 1

        can = c.post(f"{BASE}/sends/{row['linkId']}/cancel", json={})
        assert can.status_code == 200 and can.json()["cancelled"] is True
        assert logged[-1]["action"] == "Feedback Survey Cancelled"
        assert logged[-1]["details"]["fields"]["feedbackSurveyState"] == {
            "from": "Waiting", "to": "Cancelled"}
        assert c.get(BASE).json()["sent"][0]["state"] == "cancelled"
        # The client's page for the cancelled link: no longer valid, titled for feedback.
        token = next(iter(links.links.values()))["token"]
        page = c.get(f"/survey/{token}")
        assert page.status_code == 404 and "This link is no longer valid" in page.text
        assert re.search(r"<title>[^<]* — Your feedback</title>", page.text)
        # A fresh survey may go now.
        fresh = c.post(BASE + "/send", json={"contactId": "c-dana", "token": "third-window-001"})
        assert fresh.status_code == 200 and len(links.links) == 2


def test_the_mentors_route_refuses_with_the_reason_and_logs_nothing(monkeypatch, _stores_reset):
    crm = _world()
    app, store, links, out, logged = _app(monkeypatch, crm)
    with TestClient(app) as c:
        r = c.post(BASE + "/send", json={"contactId": "c-opt", "token": TOKEN})
        assert r.status_code == 400
        assert r.json()["detail"] == "Omar Optout cannot be asked: opted out of email. Nothing was sent."
        r = c.post(BASE + "/send", json={"contactId": "c-train", "token": TOKEN})
        assert "a training address" in r.json()["detail"]
    assert out == [] and logged == [] and links.links == {} and store.sends == {}


def test_a_failed_email_is_told_plainly_and_not_logged_as_sent(monkeypatch, _stores_reset):
    crm = _world()
    app, store, links, out, logged = _app(monkeypatch, crm)

    async def broken(settings_, client, u, *, cfg, parent_id, api_client):
        return _channel(fail=RuntimeError("boom"), user=u)

    monkeypatch.setattr(channels, "mentor_channel", broken)
    with TestClient(app) as c:
        r = c.post(BASE + "/send", json={"contactId": "c-dana", "token": TOKEN})
        assert r.status_code == 502 and r.headers["X-CBM-Refusal"] == "failed"
        assert "was not sent" in r.json()["detail"] and "Press Send to try again" in r.json()["detail"]
        assert logged == [] and c.get(BASE).json()["sent"] == []


def test_opening_an_answer_takes_the_reminder_off_the_home_page(monkeypatch, _stores_reset):
    from portal import needs
    import portal.router as portal_router
    from core.config import get_settings

    crm = _world()
    when = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")
    crm.add("CSurveyResponse", {
        "id": "r-low", "name": "Mentoring feedback — Dana Whitcomb", "surveyKey": cfg.SURVEY_MENTORING,
        "moment": "On Demand", "recommendScore": 3, "needsFollowUp": True, "submittedAt": when,
        "contactId": "c-dana", "contactName": "Dana Whitcomb", "engagementId": ENG,
        "answers": json.dumps({"survey": "mentoring-feedback.v2",
                               "answers": {"recommend": 3, "do_better": "Answer my calls."}})})
    crm.add("CSurveyResponse", {"id": "r-other", "surveyKey": cfg.SURVEY_MENTORING,
                                "submittedAt": when, "contactName": "Someone Else",
                                "engagementId": "not-joes"})
    app, store, links, out, logged = _app(monkeypatch, crm, home=True)
    names = {ENG: "Brightline Bakehouse"}
    now = datetime.now(timezone.utc)

    def rows():
        return run(portal_router._needs_feedback(get_settings(), JOE, names, now))

    [item] = rows()
    assert item["kind"] == "feedback" and item["chip"] == "Feedback" and item["tone"] == "navy"
    assert item["name"] == "New feedback from Dana Whitcomb, Brightline Bakehouse"
    assert item["url"] == f"/mentorsessions/record/{ENG}?tab=feedback&response=r-low"
    assert item["dismiss"] == "feedback:r-low" and item["dismissUrl"] == needs.FEEDBACK_DISMISS_URL
    # Never the score, never the client's words, and the same for a flagged answer.
    # The reason is the kind and the day received, nothing else; the day is
    # compared exactly, so a "3" in the date never passes or fails this (#133).
    sent = datetime.strptime(when, "%Y-%m-%d %H:%M:%S")
    day = f"{sent:%b} {sent.day}" + (f", {sent.year}" if sent.year != now.year else "")
    assert item["reason"] == f"Mentoring feedback, received {day}"
    text = json.dumps(item)
    assert "3" not in item["name"] and "Answer my calls" not in text
    assert "follow" not in text.lower() and "score" not in text.lower()
    assert needs.RANK["new"] < needs.RANK["feedback"] < needs.RANK["staff"]
    with TestClient(app) as c:
        assert c.get(f"{BASE}/r-low").status_code == 200           # the mentor opens the answer
    assert rows() == []
    # Dismissed without opening.
    store.seen_rows.clear()
    assert len(rows()) == 1
    with TestClient(app) as c:
        d = c.post("/api/portal/home/feedback/dismiss", json={"key": "feedback:r-low"})
        assert d.status_code == 200, d.text
        assert c.post("/api/portal/home/feedback/dismiss", json={"key": "report:1"}).status_code == 400
    assert rows() == []
    assert store.seen_rows[("u-joe", "r-low")]["how"] == "dismissed"


def test_an_old_answer_leaves_the_reminders_by_itself():
    from portal import needs

    assert cfg.NEW_FEEDBACK_DAYS == 30
    out = needs.feedback_items([{"id": "r1", "engagementId": "e9", "contactName": "X"}], {}, NOW)
    assert out == []                                              # not one of the member's engagements


# --- the routes: Mentor Administration (staff), the same flow ----------------------------

MA = f"/mentoradmin/api/mentors/{PROFILE}/feedback"


def test_the_staff_send_goes_through_the_same_pop_up_and_rule(monkeypatch, _stores_reset):
    crm = _world()
    app, store, links, out, logged = _app(monkeypatch, crm, user=KITTY)
    with TestClient(app) as c:
        p = c.get(MA + f"/send-preview?engagementId={ENG}&survey=evaluation-feedback")
        assert p.status_code == 200, p.text
        body = p.json()
        assert body["host"] == "staff" and body["note"]["allowed"] is False
        assert body["sending"]["from"] == "info@example.org"
        assert body["survey"]["key"] == "evaluation-feedback"
        dana = next(x for x in body["contacts"] if x["id"] == "c-dana")
        assert dana["address"] == "dana@example.com"
        assert dana["message"]["subject"] == "How useful was your business evaluation?"
        assert "the staff of" in dana["message"]["bodyHtml"] and "href" not in dana["message"]["bodyHtml"]
        assert next(x for x in body["contacts"] if x["id"] == "c-opt")["reason"] == "Opted out of email"
        assert links.links == {} and store.sends == {} and logged == []

        r = c.post(MA + "/send", json={"engagementId": ENG, "survey": "mentoring-feedback",
                                       "contactId": "c-dana", "token": TOKEN})
        assert r.status_code == 200, r.text
        [mail] = out
        assert mail["shared"] and mail["to"] == "dana@example.com"
        assert "Your answers go to the staff of" in mail["body"]
        assert logged[-1]["action"] == "Feedback Survey Sent" and logged[-1]["app"] == "Mentor Administration"
        assert logged[-1]["details"]["fields"]["feedbackSurveySentTo"]["to"] == \
            "Dana Whitcomb <dana@example.com>"
        # One open survey per client for staff too, whichever survey.
        again = c.post(MA + "/send", json={"engagementId": ENG, "survey": "evaluation-feedback",
                                           "contactId": "c-dana", "token": "staff-window-0002"})
        assert again.status_code == 409 and again.headers["X-CBM-Refusal"] == "open"
        listed = c.get(MA).json()
        [row] = listed["sent"]
        assert row["company"] == "Brightline Bakehouse" and row["why"] == "Sent by you"
        rem = c.post(f"{MA}/sends/{row['linkId']}/remind",
                     json={"engagementId": ENG, "token": "staff-remind-001"})
        assert rem.status_code == 200 and out[-1]["shared"] and len(links.links) == 1
        assert "A reminder" in out[-1]["subject"]
        can = c.post(f"{MA}/sends/{row['linkId']}/cancel", json={"engagementId": ENG})
        assert can.status_code == 200 and c.get(MA).json()["sent"][0]["state"] == "cancelled"
        # Not this mentor's engagement.
        bad = c.post("/mentoradmin/api/mentors/other/feedback/send",
                     json={"engagementId": ENG, "contactId": "c-dana", "token": "staff-window-0003"})
        assert bad.status_code == 400


def test_the_two_hosts_use_one_button_name_and_the_old_dialogs_are_gone():
    cm = (ROOT / "sessions/frontend/app.js").read_text(encoding="utf-8")
    ma = (ROOT / "mentoradmin/frontend/app.js").read_text(encoding="utf-8")
    ev = (ROOT / "events/frontend/app.js").read_text(encoding="utf-8")
    for src in (cm, ma):
        assert '"Send feedback survey"' in src and "panel.openSend()" in src.replace("feedbackPanel", "panel")
    assert "Send a survey" not in ma and "Open the email" not in cm
    assert "fbSendDialog" not in cm and "feedbackSendDialog" not in ma
    # A mentor's own tab shows no figures; staff hosts do (FS6). One piece decides.
    assert re.search(r"about: \"engagement\",\s*figures: false", cm)
    assert re.search(r"about: \"mentor\",\s*figures: true", ma)
    assert re.search(r"about: \"event\",\s*figures: true", ev)
    assert "send:" not in ev[ev.index("CBMFeedback.mount"):ev.index("feedbackOpenId = null")]
    shared = (ROOT / "frontend/shared/feedback.js").read_text(encoding="utf-8")
    assert "alert(" not in shared and "confirm(" not in shared and ".disabled" not in shared


# --- the shared script, under node --------------------------------------------------------

@node
def test_a_mentor_sees_the_count_and_no_figures():
    out = json.loads(_node("""
      const f = require('./frontend/shared/feedback.js').CBMFeedback;
      const rows = [{score: 9}, {score: 4, needsFollowUp: true}, {score: 10}];
      console.log(JSON.stringify([f.summaryText(rows, false), f.summaryText(rows, true),
                                  f.summaryText([], false), f.summaryText([{score: 8}], false)]));
    """))
    assert out[0] == "3 responses" and out[3] == "1 response" and out[2] == ""
    assert "average 7.7 out of 10" in out[1] and "net promoter score +33" in out[1]
    assert "1 to follow up" in out[1]


@node
def test_the_note_in_the_pop_up_is_the_note_in_the_email():
    samples = ["", "  ", "One line", "a\nb", "a\n\nb", "a\n\n\nb\n", "<b>x</b> & \"y\" 'z'",
               "tab\there\r\nwindows\r\n\r\nline", "https://example.com/x?y=1&z=2", "  lead\n  trail  "]
    out = json.loads(_node(
        "const f = require('./frontend/shared/feedback.js').CBMFeedback;"
        f"console.log(JSON.stringify({json.dumps(samples)}.map(f.noteHtml)));"))
    assert out == [fb_email.note_html(s) for s in samples]


@node
def test_the_list_and_the_pop_up_say_the_state_in_words():
    out = json.loads(_node("""
      const f = require('./frontend/shared/feedback.js').CBMFeedback;
      const y = new Date().getFullYear();
      console.log(JSON.stringify([
        f.stateText({state: 'waiting', until: y + '-12-20T15:00:00+00:00'}),
        f.stateText({state: 'answered', answeredAt: y + '-12-03T15:00:00+00:00'}),
        f.stateText({state: 'cancelled'}), f.stateText({state: 'expired'}),
        f.remindersText([y + '-12-10T15:00:00+00:00', y + '-12-12T15:00:00+00:00']),
        f.openText({name: 'Dana Whitcomb', open: []}),
        f.openText({name: 'Dana Whitcomb', open: [{toName: 'Dana Whitcomb',
          sentAt: y + '-12-03T15:00:00+00:00', until: (y + 1) + '-01-02T15:00:00+00:00',
          why: 'Sent by you', reminders: []}]}),
      ]));
    """))
    assert out[0][0] == "Waiting" and out[0][1].startswith("open until Dec 20")
    assert out[1][0] == "Answered" and out[2] == ["Cancelled", ""] and out[3] == ["Expired", ""]
    assert re.fullmatch(r"2 reminders: Dec 10, \d{4} \u00b7 Dec 12, \d{4}", out[4])
    assert out[5] == ["Nothing is waiting for an answer from Dana Whitcomb."]
    assert re.match(r"A survey was sent to Dana Whitcomb on Dec 3, \d{4} and has not been "
                    r"answered\. It stays open until Jan 2, \d{4}\. Sent by you\.$", out[6][0])
    assert "A second survey cannot be sent while this one is open." in out[6][1]


# --- FS8: the thanks sentence and the page's title ---------------------------------------

def _titles() -> list[str]:
    import yaml

    out = []
    for folder in ("feedback/surveys", "evaluation/surveys"):
        for path in sorted((ROOT / folder).glob("*.yaml")):
            out.append(yaml.safe_load(path.read_text(encoding="utf-8"))["title"])
    return sorted(set(out))


@node
def test_the_thanks_sentence_reads_correctly_for_every_survey_title():
    src = (ROOT / "surveys/frontend/app.js").read_text(encoding="utf-8")
    fn = src[src.index("// >>> thanks-sentence"):src.index("// <<< thanks-sentence")]
    titles = _titles()
    assert "Your mentoring" in titles and len(titles) >= 5
    out = json.loads(_node(fn + f";console.log(JSON.stringify({json.dumps(titles)}.map(thanksSentence)))"))
    said = dict(zip(titles, out))
    assert said["Your mentoring"] == "Your mentoring answers have been submitted. Thank you."
    assert said["Your business evaluation"] == \
        "Your business evaluation answers have been submitted. Thank you."
    assert said["Finance"] == "Your Finance answers have been submitted. Thank you."
    assert said["The event"] == "Your answers to “The event” have been submitted. Thank you."
    for sentence in out:
        assert "Your Your" not in sentence and "Your The" not in sentence and "Your About" not in sentence
        assert sentence.endswith("have been submitted. Thank you.")
    assert '"Your " + current.title' not in src


def test_a_closed_feedback_link_is_titled_for_feedback_not_business_evaluation(monkeypatch, _stores_reset):
    app, store, links, out, logged = _app(monkeypatch, _world())
    now = datetime.now(timezone.utc)

    def make(purpose, days_ago):
        return run(links.create_link(
            purpose=purpose, entity_type="CEngagement", record_id=ENG,
            data={"survey_key": cfg.SURVEY_MENTORING}, display_name="X", created_by="t", days=30,
            surveys=[], now=now - timedelta(days=days_ago)))

    expired, live = make("feedback", 40), make("feedback", 1)
    run(links.end_link(live["id"], now))
    with TestClient(app) as c:
        for link in (expired, live):
            page = c.get(f"/survey/{link['token']}")
            assert page.status_code == 404 and "This link is no longer valid" in page.text
            assert "Your feedback</title>" in page.text and "Business Evaluation" not in page.text
        # An unknown link has no purpose: the shared words, as before.
        unknown = c.get("/survey/" + "x" * 32)
        assert unknown.status_code == 404 and "Business Evaluation</title>" in unknown.text
        assert "[[title]]" not in unknown.text


# --- the data ---------------------------------------------------------------------------

def test_the_migration_adds_one_table_and_its_id_fits():
    path = ROOT / "alembic/versions/0070_feedback_seen.py"
    text = path.read_text(encoding="utf-8")
    revision = re.search(r'^revision = "([^"]+)"', text, re.M).group(1)
    assert revision == "0070_feedback_seen" and len(revision) <= 32
    assert 'down_revision = "0069_central_history"' in text
    assert text.count("op.create_table(") == 1 and "feedback_seen" in text
    from core.sandbox_reset import RESET_TABLES
    assert "feedback_seen" in RESET_TABLES
    from feedback.store import feedback_seen
    assert {c.name for c in feedback_seen.columns} == {"user_id", "response_id", "how", "at"}


def test_the_flow_writes_nothing_to_the_crm():
    """The flow keeps its data in the application's own tables: no CRM field
    or record type is written, so no CRM change is needed."""
    src = (ROOT / "feedback/flow.py").read_text(encoding="utf-8")
    assert "client.create(" not in src and "client.update(" not in src
