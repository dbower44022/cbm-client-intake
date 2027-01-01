"""The practice mailbox page on a mailbox that is not its own (#156): the
standing test member's, which holds her own mail too. Only practice mail may
show, and a conversation that holds one message of hers never does."""

from __future__ import annotations

import pytest

from core.app import create_app  # noqa: F401 - the fixtures of the next import need it
from practicemail import rules, service
from scripts.tester.set_member_password import TEST_MEMBER
from tests.practice_gmail import FakeGmail, raw, recipients
from tests.test_practice_mailbox import _clear, _client, _settings  # noqa: F401 - _clear is a fixture

HOME = TEST_MEMBER.partition("@")[2]
D = f"training.{HOME}"
INFO = f"info@{HOME}"
RILEY, MORGAN = f"riley.js@{D}", f"morgan.js@{D}"
SECRET = "SECRET-481516"
ENV = dict(PRACTICE_MAILBOX=TEST_MEMBER, PRACTICE_MAIL_DOMAIN=D, OPS_MAILBOX=INFO,
           MENTOR_EMAIL_DOMAIN=HOME, COMMS_INTERNAL_DOMAINS=HOME)
SET = {k.lower(): v for k, v in ENV.items()}


def got(mid, to=RILEY, **over):
    """A message Google's rule passed on from a practice address."""
    return raw(mid, **{"sender": f"Chapter <{INFO}>", "to": to, "subject": "Hello", "routed": to, **over})


def hers(mid, **over):
    """A message to the test member herself."""
    return raw(mid, **{"sender": f"Chapter <{INFO}>", "to": TEST_MEMBER, "subject": SECRET, "text": SECRET, **over})


def _rows(c):
    return c.get("/practicemail/api/conversations").json()["conversations"]


def _nothing_shows(monkeypatch, messages, mid="m1", thread="t"):
    """By the list, by the conversation's id as anybody, and by an answer to the message's id."""
    gmail = FakeGmail(TEST_MEMBER, messages)
    with _client(monkeypatch, gmail, **ENV) as c:
        r = c.get("/practicemail/api/conversations")
        assert r.status_code == 200 and r.json() == {"conversations": [], "more": False}
        for person in (RILEY, MORGAN, TEST_MEMBER, f"tess.tester@{D}", INFO, ""):
            r = c.get("/practicemail/api/conversation", params={"id": thread, "person": person})
            assert r.status_code == 400 and SECRET not in r.text
            for each in {mid, *(m["id"] for m in messages)}:
                r = c.post("/practicemail/api/reply", json={"messageId": each, "person": person, "body": "Hi"})
                assert r.status_code == 400 and SECRET not in r.text
    assert gmail.sent == []


# --- the mailbox and the domain ---------------------------------------------------

def test_the_one_member_is_the_testers_own_and_the_setting_is_empty_by_default():
    assert rules.TEST_MEMBER == TEST_MEMBER
    assert _settings().practice_mail_domain == "" and not rules.borrowed(_settings())


def test_the_test_members_mailbox_opens_with_a_training_domain(monkeypatch):
    gmail = FakeGmail(TEST_MEMBER, [got("m1")])

    async def never(*a):
        raise AssertionError("the constant decides, not the CRM")

    monkeypatch.setattr(service, "_check_not_a_members", never)
    with _client(monkeypatch, gmail, **ENV) as c:
        assert c.get("/practicemail/api/me").json()["domain"] == D
        assert [r["person"] for r in _rows(c)] == [RILEY]
    assert set(c.asked) == {TEST_MEMBER}


@pytest.mark.parametrize("over, words", [
    ({"practice_mail_domain": ""}, "the chapter's own mail domain"),
    ({"practice_mail_domain": HOME}, "the chapter's own mail domain"),
    ({"sandbox_address_domain": ""}, "the chapter's own mail domain"),
    ({"practice_mailbox": f"joe.mentor@{HOME}"}, "the chapter's own mail domain"),
    ({"practice_mailbox": f"tess.tester+x@{HOME}"}, "the chapter's own mail domain"),
    ({"practice_mailbox": INFO}, "the chapter itself uses"),
    ({"ops_mailbox": TEST_MEMBER}, "the chapter itself uses"),
    ({"alert_email_from": TEST_MEMBER}, "the chapter itself uses"),
    ({"practice_mail_domain": "gmail.com"}, "not beneath"),
    ({"practice_mail_domain": f"x{HOME}"}, "not beneath"),
    ({"practice_mail_domain": "training"}, "not a domain"),
    ({"practice_mail_domain": f"{D} x"}, "not a domain"),
    ({"practice_mail_domain": "bma.test"}, "can never receive mail"),
])
def test_nobody_elses_mailbox_and_no_other_domain(over, words):
    assert words in rules.mailbox_problem(_settings(**{**SET, **over}))


def test_her_own_mailbox_is_accepted():
    assert rules.mailbox_problem(_settings(**SET)) == ""


@pytest.mark.parametrize("found, status", [(None, 200), ({"id": "m"}, 400)])
def test_any_other_mailbox_is_still_checked_against_the_members(monkeypatch, found, status):
    box = "practice@other.example"

    class Crm:
        async def find_one(self, entity, attribute, value, select=None):
            assert value == box
            return found

    monkeypatch.setattr(service, "_crm", lambda settings: Crm())
    with _client(monkeypatch, FakeGmail(box, [got("m1")]), **{**ENV, "PRACTICE_MAILBOX": box}) as c:
        assert c.get("/practicemail/api/conversations").status_code == status


# --- what never shows -------------------------------------------------------------

@pytest.mark.parametrize("message", [
    hers("m1", thread="t"),
    hers("m1", thread="t", to=RILEY, cc=TEST_MEMBER, routed=RILEY),
    hers("m1", thread="t", to=f"{RILEY}, Tess <{TEST_MEMBER.upper()}>", routed=RILEY),
    hers("m1", thread="t", to=TEST_MEMBER, cc=RILEY, routed=RILEY),
    hers("m1", thread="t", to=RILEY),                                     # Bcc: it came to her directly
    hers("m1", thread="t", to=RILEY, bcc=TEST_MEMBER, routed=RILEY),
    hers("m1", thread="t", to=f"members@{HOME}", cc=RILEY, routed=RILEY),  # a group she may be in
    hers("m1", thread="t", to=RILEY, cc=f"tess.tester+a@{HOME}", routed=RILEY),
    hers("m1", thread="t", to=TEST_MEMBER, routed=RILEY),                 # forwarded, still addressed to her
    hers("m1", thread="t", to="list@lists.example", routed=RILEY),
    hers("m1", thread="t", to=f"tess.tester@{D}", routed=f"tess.tester@{D}"),
    hers("m1", thread="t", sender=TEST_MEMBER, to=RILEY, labels=("SENT",)),  # she wrote or forwarded it
    hers("m1", thread="t", sender=TEST_MEMBER, to=RILEY, routed=RILEY),
    hers("m1", thread="t", sender=TEST_MEMBER, to=INFO, reply_to="x@gmail.com", labels=("SENT",)),
    hers("m1", thread="t", sender=TEST_MEMBER, to=INFO, reply_to=RILEY),   # forged: never sent from here
    hers("m1", thread="t", sender=TEST_MEMBER, to=TEST_MEMBER, reply_to=RILEY, labels=("SENT",)),
], ids=["to", "cc", "to-both", "cc-practice", "bcc", "bcc-seen", "group", "plus", "forwarded", "list", "her-name",
        "she-wrote", "she-wrote-routed", "strange-reply-to", "forged", "to-herself"])
def test_a_message_of_hers_never_shows_alone_or_with_practice_mail(monkeypatch, message):
    _nothing_shows(monkeypatch, [message])
    service.reset_caches()
    _nothing_shows(monkeypatch, [got("p1", thread="t", ago=90), message, got("p2", thread="t", ago=10)], mid="p1")


@pytest.mark.parametrize("over", [{"ago": 30 * 86400}, {"labels": ("TRASH",)}, {"labels": ("SPAM",)}, {"labels": ("DRAFT",)}])
def test_an_old_or_binned_message_of_hers_still_hides_the_conversation(monkeypatch, over):
    _nothing_shows(monkeypatch, [hers("h1", thread="t", **over), got("m1", thread="t")])


def test_a_message_of_hers_that_comes_later_hides_what_was_listed(monkeypatch):
    gmail = FakeGmail(TEST_MEMBER, [got("m1", thread="t"), got("m2")])
    with _client(monkeypatch, gmail, **ENV) as c:
        assert len(_rows(c)) == 2
        _rows(c)
        assert gmail.calls.count("thread t") == 1  # asked once while nothing changes
        gmail.messages.append(hers("h1", thread="t", ago=1))
        assert [r["threadId"] for r in _rows(c)] == ["tm2"]


def test_her_mail_beside_practice_mail_leaves_no_trace(monkeypatch):
    gmail = FakeGmail(TEST_MEMBER, [got("m1"), hers("h1"), hers("h2", sender="Google <no-reply@accounts.google.com>")])
    with _client(monkeypatch, gmail, **ENV) as c:
        r = c.get("/practicemail/api/conversations")
        assert [x["threadId"] for x in r.json()["conversations"]] == ["tm1"]
        assert SECRET not in r.text and TEST_MEMBER not in r.text
        for path in ("attachment", "attachments/h1", "message", "message/h1", "search?q=" + SECRET):
            assert c.get(f"/practicemail/api/{path}").status_code == 404


# --- what still works ----------------------------------------------------------------

def test_practice_mail_is_read_written_and_answered_as_before(monkeypatch):
    gmail = FakeGmail(TEST_MEMBER, [got("m1", thread="t", text="Thank you for asking."),
                                    got("m2", to=MORGAN, sender="News <n@x.example>", subject="Spring")])
    with _client(monkeypatch, gmail, **ENV) as c:
        r = c.post("/practicemail/api/reply", json={"messageId": "m1", "person": RILEY, "body": "Thanks"})
        assert r.status_code == 200
        w = {"person": "riley", "initials": "JS", "subject": "JS", "body": "Hi"}
        assert c.post("/practicemail/api/write", json={**w, "to": MORGAN}).status_code == 200
        for to in (TEST_MEMBER, f"joe@{HOME}", f"tess.tester@{D}", "x@gmail.com"):
            r = c.post("/practicemail/api/write", json={**w, "to": to})
            assert r.status_code == 400 and "outside the training" in r.json()["detail"]
        assert {(x["person"], x["subject"]) for x in _rows(c)} == {(RILEY, "Hello"), (MORGAN, "Spring"), (RILEY, "JS"), (MORGAN, "JS")}
        one = c.get("/practicemail/api/conversation", params={"id": "t", "person": RILEY}).json()
        assert [m["direction"] for m in one["messages"]] == ["received", "sent"]
        assert TEST_MEMBER not in str(one)
    assert [recipients(m) for m, _ in gmail.sent] == [[INFO], [MORGAN]]
    assert {m["Reply-To"] for m, _ in gmail.sent} == {f"Riley Asker JS <{RILEY}>"}


def test_submission_admin_still_tells_her_from_a_practice_person():
    from core.gmail import parse_message

    s = _settings(**SET)
    page = raw("a", sender=TEST_MEMBER, to=INFO, subject="a", reply_to=RILEY)
    own = raw("b", sender=TEST_MEMBER, to=INFO, subject="a")
    assert rules.as_person(parse_message(page), s).from_address == RILEY
    assert rules.as_person(parse_message(own), s).from_address == TEST_MEMBER
