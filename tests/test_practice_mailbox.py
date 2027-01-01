"""The practice mailbox of a training system (#156, prds/156-practice-mailbox-plan.md)."""

from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import Settings, get_settings
from core.espo import EspoError
from core.gmail import GmailError, parse_message
from forms import info_request
from practicemail import rules, service
from tests.practice_gmail import FakeGmail, raw, recipients

D = "training.example.org"
BOX = f"practice@{D}"
INFO = "info@chapter.example"
RILEY = f"riley.js@{D}"
TENTH = f"hannah.harbor@{D}"
ENV = dict(PRACTICE_MAIL="true", PRACTICE_MAILBOX=BOX, SANDBOX_ADDRESS_DOMAIN="bma.test", OPS_MAILBOX=INFO,
           MENTOR_EMAIL_DOMAIN="chapter.example", COMMS_INTERNAL_DOMAINS="chapter.example")
MARK = {"userId": "u-mark", "userName": "mark", "name": "Mark Marketing", "isAdmin": False, "teams": [], "token": "t"}


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    service.reset_caches()
    yield
    get_settings.cache_clear()
    service.reset_caches()


def _client(monkeypatch, gmail=None, user=MARK, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    for k, v in {**ENV, **env}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("practicemail.router.current_user", lambda request: user)
    asked = []

    async def open_(settings, mailbox):
        asked.append(mailbox)
        return gmail

    monkeypatch.setattr("comms.service.gmail_for_shared_mailbox", open_)
    c = TestClient(create_app([info_request.SPEC]))
    c.asked = asked
    return c


def _settings(**over):
    values = {k.lower(): v for k, v in ENV.items()}
    return Settings(_env_file=None, **{**values, **over})


# --- it exists only on a training system -----------------------------------------

@pytest.mark.parametrize("missing", [{"PRACTICE_MAIL": "false"}, {"PRACTICE_MAILBOX": ""}, {"SANDBOX_ADDRESS_DOMAIN": ""}])
def test_without_any_one_setting_there_is_no_page(monkeypatch, missing):
    gmail = FakeGmail(BOX)
    with _client(monkeypatch, gmail, **missing) as c:
        assert c.get("/practicemail/").status_code == 404
        for path in ("me", "conversations", "conversation?id=t1&person=" + RILEY):
            assert c.get(f"/practicemail/api/{path}").status_code == 404
        assert c.post("/practicemail/api/write", json={}).status_code == 404
        assert c.post("/practicemail/api/reply", json={"messageId": "m1"}).status_code == 404
    assert c.asked == [] and gmail.calls == []


def test_both_settings_are_off_by_default():
    s = Settings(_env_file=None)
    assert s.practice_mail is False and s.practice_mailbox == "" and not rules.active(s)


@pytest.mark.parametrize("on", [True, False])
def test_the_menu_names_it_only_while_it_exists(on):
    from portal.router import _extra_tiles

    out = asyncio.run(_extra_tiles({"apps": []}, MARK, _settings(practice_mail=on)))
    assert [a["url"] for a in out["apps"]] == (["/practicemail/"] if on else [])


def test_any_signed_in_member_and_nobody_else(monkeypatch):
    with _client(monkeypatch, FakeGmail(BOX), user=None) as c:
        assert c.get("/practicemail/api/conversations").status_code == 401
    with _client(monkeypatch, FakeGmail(BOX)) as c:
        assert "Practice Mailbox" in c.get("/practicemail/").text
        assert c.get("/practicemail/api/me").json()["sharedMailbox"] == INFO
        assert c.get("/practicemail/api/conversations").status_code == 200


# --- the one mailbox ----------------------------------------------------------------

@pytest.mark.parametrize("address, words", [
    (INFO, "the chapter itself uses"), ("Joe.Mentor@Chapter.Example", "the chapter's own mail domain"),
    ("practice@bma.test", "can never receive mail"), ("practice", "not an email address")])
def test_a_wrong_mailbox_is_refused_in_words(monkeypatch, address, words):
    gmail = FakeGmail(address)
    with _client(monkeypatch, gmail, PRACTICE_MAILBOX=address) as c:
        r = c.get("/practicemail/api/conversations")
        assert r.status_code == 400 and words in r.json()["detail"]
        r = c.post("/practicemail/api/reply", json={"messageId": "m1", "person": RILEY, "body": "x"})
        assert r.status_code == 400
    assert c.asked == [] and gmail.calls == []


class Crm:
    def __init__(self, found=None, fails=False):
        self.found, self.fails = found, fails

    async def find_one(self, entity, attribute, value, select=None):
        assert (entity, attribute, value) == ("CMentorProfile", "cbmEmail", BOX)
        if self.fails:
            raise EspoError("down")
        return self.found


@pytest.mark.parametrize("crm, words", [(Crm({"id": "m1"}), "is a member's chapter mailbox"),
                                        (Crm(fails=True), "could not check")])
def test_a_members_mailbox_is_refused_and_so_is_an_unchecked_one(monkeypatch, crm, words):
    gmail = FakeGmail(BOX, [raw("m1", sender=INFO, to=RILEY, subject="Hi")])
    monkeypatch.setattr(service, "_crm", lambda settings: crm)
    with _client(monkeypatch, gmail) as c:
        r = c.get("/practicemail/api/conversations")
    assert r.status_code == 400 and words in r.json()["detail"]
    assert not any(call.startswith(("list", "get")) for call in gmail.calls)


def test_an_address_google_opens_as_another_mailbox_is_refused(monkeypatch):
    gmail = FakeGmail(BOX, opened_as="doug@chapter.example")
    with _client(monkeypatch, gmail) as c:
        r = c.get("/practicemail/api/conversations")
    assert r.status_code == 400 and "another mailbox" in r.json()["detail"]
    assert not any(call.startswith("list") for call in gmail.calls)


def test_only_the_address_in_the_setting_is_ever_opened(monkeypatch):
    gmail = FakeGmail(BOX, [raw("m1", sender=INFO, to=RILEY, subject="Hi")])
    with _client(monkeypatch, gmail) as c:
        c.get("/practicemail/api/conversations?mailbox=joe@chapter.example")
        c.get("/practicemail/api/conversation", params={"id": "tm1", "person": RILEY})
        c.post("/practicemail/api/write", json={"person": "riley", "initials": "JS", "to": INFO, "subject": "a", "body": "b",
                                                "mailbox": "joe@chapter.example"})
    assert set(c.asked) == {BOX} and len(c.asked) == 3
    assert gmail.calls.count("profile") == 1 and gmail.calls.count("close") == 3


def test_a_mailbox_google_does_not_open_says_so(monkeypatch):
    gmail = FakeGmail(BOX)

    async def no():
        raise GmailError(f"Gmail auth failed for {BOX}: invalid_grant")

    gmail.profile = no
    with _client(monkeypatch, gmail) as c:
        r = c.get("/practicemail/api/conversations")
    assert r.status_code == 502 and "does not let the application open" in r.json()["detail"]
    assert "invalid_grant" not in r.text


# --- who mail may go to -----------------------------------------------------------------

def _write(c, **over):
    return c.post("/practicemail/api/write", json={"person": "riley", "initials": "JS", "to": INFO,
                                                   "subject": "JS Practice", "body": "Hello", **over})


@pytest.mark.parametrize("to", [INFO, INFO.upper(), TENTH])
def test_a_new_message_goes_to_the_shared_mailbox_or_the_training_domain(monkeypatch, to):
    gmail = FakeGmail(BOX)
    with _client(monkeypatch, gmail) as c:
        assert _write(c, to=to).status_code == 200
    assert recipients(gmail.sent[0][0]) == [to.lower()]


@pytest.mark.parametrize("to, words", [
    ("someone@gmail.com", "outside the training"), ("joe@chapter.example", "outside the training"),
    (f"a@sub.{D}", "outside the training"), (f"a@{D}.evil.com", "outside the training"),
    (BOX, "outside the training"), (f"{INFO}, x@gmail.com", "not one email address"),
    (f"{INFO}\nBcc: x@gmail.com", "not one email address"), (f"Riley <{RILEY}>", "not one email address"),
    (f"x@gmail.com {INFO}", "not one email address"), ("", "Type the address")])
def test_any_other_address_is_refused_in_words(monkeypatch, to, words):
    gmail = FakeGmail(BOX)
    with _client(monkeypatch, gmail) as c:
        r = _write(c, to=to)
    assert r.status_code == 400 and words in r.json()["detail"] and gmail.sent == []


def test_a_subject_cannot_add_a_recipient(monkeypatch):
    gmail = FakeGmail(BOX)
    with _client(monkeypatch, gmail) as c:
        assert _write(c, subject="Hi\r\nBcc: x@gmail.com").status_code == 200
    assert recipients(gmail.sent[0][0]) == [INFO] and gmail.sent[0][0]["Bcc"] is None


@pytest.mark.parametrize("over, words", [
    ({"person": "doug"}, "Choose who"), ({"person": "riley.x@gmail.com"}, "Choose who"), ({"initials": ""}, "initials"),
    ({"initials": "J"}, "initials"), ({"initials": "j@"}, "initials"), ({"initials": "JSX"}, "initials"),
    ({"body": "  "}, "Type a message"), ({"subject": " "}, "Type a subject"), ({"body": "x" * 10_001}, "too long")])
def test_the_writer_is_one_of_the_fixed_people(monkeypatch, over, words):
    gmail = FakeGmail(BOX)
    with _client(monkeypatch, gmail) as c:
        r = _write(c, **over)
    assert r.status_code == 400 and words in r.json()["detail"] and gmail.sent == []


def test_a_reply_goes_to_whoever_wrote_and_nowhere_the_page_names(monkeypatch):
    gmail = FakeGmail(BOX, [raw("m1", sender="Visitor <visitor@gmail.com>", to=RILEY, subject="Hello",
                                reply_to="third@party.example")])
    with _client(monkeypatch, gmail) as c:
        r = c.post("/practicemail/api/reply", json={"messageId": "m1", "person": RILEY, "body": "Hi",
                                                    "to": "x@gmail.com"})
        assert r.status_code == 200
    mime, thread = gmail.sent[0]
    assert recipients(mime) == ["visitor@gmail.com"] and thread == "tm1"
    assert mime["Subject"] == "Re: Hello" and mime["In-Reply-To"] == "<m1@example>"


@pytest.mark.parametrize("person", [TENTH, BOX, "x@gmail.com", ""])
def test_an_email_is_answered_only_as_the_person_it_was_sent_to(monkeypatch, person):
    gmail = FakeGmail(BOX, [raw("m1", sender=INFO, to=RILEY, subject="Hello")])
    with _client(monkeypatch, gmail) as c:
        r = c.post("/practicemail/api/reply", json={"messageId": "m1", "person": person, "body": "Hi"})
    assert r.status_code == 400 and gmail.sent == []


# --- what is shown --------------------------------------------------------------------------

def test_each_finds_their_own_mail_by_the_address_it_was_sent_to(monkeypatch):
    other = f"riley.ab@{D}"
    gmail = FakeGmail(BOX, [
        # One email to three people is one Google thread, since one mailbox gets every copy.
        raw("m1", sender="Chapter <info@chapter.example>", to=f"Hannah Harbor <{TENTH}>", subject="Spring", thread="t"),
        raw("m2", sender=INFO, to=RILEY, subject="Spring", thread="t"),
        raw("m3", sender=INFO, to=other, subject="Spring", thread="t"),
        raw("m4", sender="Google <no-reply@accounts.google.com>", to=BOX, subject="Security code 123456"),
        raw("m5", sender=INFO, to=RILEY, subject="Old", ago=8 * 86400),
        raw("m6", sender=INFO, to=RILEY, subject="Binned", labels=("TRASH",)),
        raw("m7", sender="News <n@x.example>", to=RILEY, subject="In spam", labels=("SPAM",)),
    ])
    with _client(monkeypatch, gmail) as c:
        rows = c.get("/practicemail/api/conversations").json()["conversations"]
        assert {(r["person"], r["subject"]) for r in rows} == {
            (TENTH, "Spring"), (RILEY, "Spring"), (other, "Spring"), (RILEY, "In spam")}
        assert {r["personName"] for r in rows} == {"Hannah Harbor", "Riley Asker JS", "Riley Asker AB"}
        assert [r["subject"] for r in rows if r["spam"]] == ["In spam"]
        one = c.get("/practicemail/api/conversation", params={"id": "t", "person": RILEY}).json()
        assert [m["id"] for m in one["messages"]] == ["m2"]
        for tid, person in (("tm4", BOX), ("tm4", RILEY), ("tm5", RILEY), ("tm6", RILEY)):
            r = c.get("/practicemail/api/conversation", params={"id": tid, "person": person})
            assert r.status_code == 400 and "123456" not in r.text
        r = c.post("/practicemail/api/reply", json={"messageId": "m5", "person": RILEY, "body": "Hi"})
        assert r.status_code == 400 and gmail.sent == []


def test_a_message_is_read_from_google_once(monkeypatch):
    gmail = FakeGmail(BOX, [raw("m1", sender=INFO, to=RILEY, subject="Hi")])
    with _client(monkeypatch, gmail) as c:
        c.get("/practicemail/api/conversations"), c.get("/practicemail/api/conversations")
    assert gmail.calls.count("get m1") == 1


def test_more_than_the_newest_500_is_said(monkeypatch):
    gmail = FakeGmail(BOX, [raw(f"m{i}", sender=INFO, to=RILEY, subject=str(i), ago=i) for i in range(520)])
    with _client(monkeypatch, gmail) as c:
        out = c.get("/practicemail/api/conversations").json()
    assert out["more"] is True and len(out["conversations"]) == 500 and out["conversations"][0]["subject"] == "0"


def test_received_html_is_cleaned_and_links_open_in_a_new_tab(monkeypatch):
    html = ('<p onclick="x()">Hi</p><script>alert(1)</script><form action="/x"><input></form>'
            '<a href="https://apps.example/c/abc" target="_self">See the workshops</a><a href=" JavaScript:alert(1)">bad</a>'
            '<a href="data:text/html,x">data</a><img src="cid:logo"><img src="https://x.example/p.png">')
    gmail = FakeGmail(BOX, [raw("m1", sender=INFO, to=RILEY, subject="Hi", html=html),
                            raw("m2", sender=INFO, to=RILEY, subject="Hi", text="Go to https://x.example/c/q?a=1. <b>", thread="tm1")])
    with _client(monkeypatch, gmail) as c:
        out = c.get("/practicemail/api/conversation", params={"id": "tm1", "person": RILEY}).json()["messages"]
    body = next(m for m in out if m["id"] == "m1")["bodyHtml"]
    low = body.lower()
    assert not any(bad in low for bad in ("<script", "onclick", "<form", "<input", "javascript:", "data:text", "cid:"))
    assert 'href="https://apps.example/c/abc" rel="noopener noreferrer" target="_blank"' in body or (
        'target="_blank"' in body and 'href="https://apps.example/c/abc"' in body and "noopener" in body)
    assert "_self" not in body and "https://x.example/p.png" in body
    plain = next(m for m in out if m["id"] == "m2")["bodyHtml"]
    assert 'href="https://x.example/c/q?a=1"' in plain and "&lt;b&gt;" in plain


# --- the courses' steps ------------------------------------------------------------------------

def test_email_course_section_4_the_stand_in_reaches_the_contact(monkeypatch):
    """Riley sends the campaign's link to one of the ten; the trainee opens it as her."""
    gmail = FakeGmail(BOX)
    link = "https://apps.example/c/k3m9"
    with _client(monkeypatch, gmail) as c:
        sent = _write(c, to=TENTH, subject="JS Practice: spring workshops", body=f"See the spring workshops: {link}").json()
        rows = c.get("/practicemail/api/conversations").json()["conversations"]
        assert {r["person"] for r in rows} == {TENTH, RILEY}
        one = c.get("/practicemail/api/conversation", params={"id": sent["threadId"], "person": TENTH}).json()
    assert one["messages"][0]["direction"] == "received" and one["messages"][0]["from"] == "Riley Asker JS"
    assert f'href="{link}"' in one["messages"][0]["bodyHtml"] and one["answer"]


def test_submission_course_2_2_riley_writes_to_the_chapter(monkeypatch):
    """Two trainees' emails stay two people at the chapter, and the reply finds its writer."""
    gmail = FakeGmail(BOX)
    with _client(monkeypatch, gmail) as c:
        sent = _write(c).json()
        _write(c, initials="ab")
        assert sent["person"] == RILEY
        first = rules.as_person(parse_message(gmail.messages[0]))
        second = rules.as_person(parse_message(gmail.messages[1]))
    assert parse_message(gmail.messages[0]).from_address == BOX  # what Google makes of it
    assert (first.from_address, first.from_name) == (RILEY, "Riley Asker JS")
    assert (second.from_address, second.from_name) == (f"riley.ab@{D}", "Riley Asker AB")


def _as_the_chapter_gets_it(message):
    """The same email as it lies in the shared mailbox."""
    return {**message, "labelIds": ["INBOX"]}


def test_submission_admin_reads_the_practice_person_as_the_sender(monkeypatch):
    from ops.inbound import run_inbound_cycle
    from ops.router import _clean_shared_messages
    from tests.test_ops_inbound import FakeInboundStore

    gmail = FakeGmail(BOX)
    with _client(monkeypatch, gmail) as c:
        _write(c, body="Do you run any workshops on bookkeeping this spring?")
        _write(c, initials="ab")
    chapter = FakeGmail(INFO, [_as_the_chapter_gets_it(m) for m in gmail.messages])

    async def open_(settings, mailbox):
        return chapter

    monkeypatch.setattr("comms.service.gmail_for_shared_mailbox", open_)
    store = FakeInboundStore()
    stats = asyncio.run(run_inbound_cycle(_settings(gmail_sync=True), store))
    assert stats["captured"] == 2 and stats["errors"] == 0
    got = {(r["payload"]["email"], r["payload"]["first_name"], r["payload"]["last_name"]) for r in store.rows.values()}
    assert got == {(RILEY, "Riley", "Asker JS"), (f"riley.ab@{D}", "Riley", "Asker AB")}
    assert {m["fromAddress"] for m in _clean_shared_messages(chapter.messages, INFO)} == {RILEY, f"riley.ab@{D}"}


def test_a_reply_to_changes_no_other_message(monkeypatch):
    """A Reply-To on anybody else's email, or on a system without the page, is never the sender."""
    on, off = _settings(), _settings(practice_mail=False)
    outside = raw("m1", sender="X <x@gmail.com>", to=INFO, subject="a", reply_to=RILEY)
    ours = raw("m2", sender=f"Riley <{BOX}>", to=INFO, subject="a", reply_to=RILEY)
    strange = raw("m3", sender=f"Riley <{BOX}>", to=INFO, subject="a", reply_to="x@gmail.com")
    assert rules.as_person(parse_message(outside), on).from_address == "x@gmail.com"
    assert rules.as_person(parse_message(ours), off).from_address == BOX
    assert rules.as_person(parse_message(strange), on).from_address == BOX
    assert rules.as_person(parse_message(ours), on).from_address == RILEY


def test_submission_course_4_3_and_5_3_riley_answers_twice_on_one_conversation(monkeypatch):
    gmail = FakeGmail(BOX, [raw("m1", sender=f"Chapter <{INFO}>", to=f"Riley Asker JS <{RILEY}>", subject="Your question",
                                text="Thank you for asking about mentoring.")])
    with _client(monkeypatch, gmail) as c:
        for text in ("Thanks. Could I come to a workshop first?", "One more question: is there parking?"):
            one = c.get("/practicemail/api/conversation", params={"id": "tm1", "person": RILEY}).json()
            assert one["answer"] == "m1"
            r = c.post("/practicemail/api/reply", json={"messageId": one["answer"], "person": RILEY, "body": text})
            assert r.status_code == 200 and r.json()["threadId"] == "tm1"
    assert [(recipients(m), t) for m, t in gmail.sent] == [([INFO], "tm1")] * 2
    assert {m["Reply-To"] for m, _ in gmail.sent} == {f"Riley Asker JS <{RILEY}>"}


def test_a_send_is_recorded_with_its_writer(monkeypatch):
    seen = []

    async def log_action(**kw):
        seen.append(kw)
        return True

    monkeypatch.setattr("core.action_log.log_action", log_action)
    with _client(monkeypatch, FakeGmail(BOX)) as c:
        _write(c)
        _write(c, to="x@gmail.com")
    assert len(seen) == 1 and seen[0]["actor_name"] == "Mark Marketing" and RILEY in seen[0]["summary"]


def test_an_unconfirmed_send_says_to_look_first(monkeypatch):
    gmail = FakeGmail(BOX)

    async def lost(mime, thread_id=None):
        raise GmailError("Gmail request failed: timed out")

    gmail.send = lost
    with _client(monkeypatch, gmail) as c:
        r = _write(c)
    assert r.status_code == 502 and "before you send it again" in r.json()["detail"]
