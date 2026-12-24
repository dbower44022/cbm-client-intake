"""Reminders by rules on the home page (HOME_REMINDER_RULES;
prds/164-dismiss-reminders-plan.md, task 3, rulings DR1 to DR22)."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.config import get_settings
from core.espo import EspoError
from portal import needs, reminder_rules, reminder_store
from tests.test_home_header_options import CM, _data, _page
from tests.test_home_needs import (
    ALL_TEAMS, MANAGED, MENTOR_TEAM, NOW, SCHEDULED, OverdueClient, _ago, _app, _courses_on, _eng,
    _sign_in, _stamp, _standard)

ROOT = Path(__file__).resolve().parents[1]
RULES = reminder_rules.STARTING_RULES
URL = "/api/portal/home/reminders/dismiss"
STAFF_TEAM = "Client Administration Team"


class MemoryStore:
    def __init__(self):
        self.rows: dict[tuple[str, str], object] = {}
        self.broken = False

    async def dismissed(self, user_id):
        if self.broken:
            raise RuntimeError("database down")
        return {k: d for (u, k), d in self.rows.items() if u == user_id}

    async def dismiss(self, user_id, key, detail=None):
        if self.broken:
            raise RuntimeError("database down")
        self.rows[(user_id, key)] = detail


@pytest.fixture(autouse=True)
def _clean():
    get_settings.cache_clear()
    yield
    reminder_store.use(None)
    get_settings.cache_clear()


@pytest.fixture
def store():
    s = MemoryStore()
    reminder_store.use(s)
    return s


class Home:
    """One member's browser, against a fake CRM."""

    def __init__(self, monkeypatch, client, teams=(MENTOR_TEAM,), **env):
        self.c = TestClient(_app(monkeypatch, HOME_V2="true", **{"HOME_REMINDER_RULES": "true", **env}))
        self.crm = client
        _sign_in(monkeypatch, self.c, client, teams)

    def read(self):
        # The engagement list is shared for 20 seconds; each read here is a new visit.
        self.c.app.state.__dict__.pop("home_shared_reads", None)
        r = self.c.get("/api/portal/home/needs")
        assert r.status_code == 200, r.text
        return r.json()

    def rows(self, kind=None):
        return [i for i in self.read()["items"] if kind in (None, i["kind"])]

    def dismiss(self, item):
        assert item["dismissUrl"] == URL
        return self.c.post(URL, json={"key": item["dismiss"], "count": item.get("count")})


# --- the cadence and the contact rules ------------------------------------------------

@pytest.mark.parametrize("word,days", [
    ("Weekly", 7), ("Bi-Weekly", 14), ("Every 2 weeks", 14), ("Monthly", 30), ("Every 2 months", 61),
    ("Quarterly", 91), ("Every 3 months", 91), ("Semi-Annually", 182), ("Every 6 months", 182),
    ("Annually", 365), ("Yearly", 365), ("As Needed", None), ("As-Needed", None), ("As needed", None),
    ("", None), (None, None), ("biweekly", 14), ("BI WEEKLY", 14), ("every  6  Months", 182), (" monthly ", 30),
])
def test_every_word_for_a_cadence(word, days):
    assert reminder_rules.cadence_days(word) == days


def test_an_unknown_cadence_counts_as_none_and_is_logged_once(caplog, monkeypatch):
    monkeypatch.setattr(reminder_rules, "_unknown", set())
    with caplog.at_level(logging.WARNING, logger="cbm_intake.portal"):
        assert reminder_rules.cadence_days("Fortnightly") is None
        assert reminder_rules.cadence_days("fortnightly") is None
    assert len([r for r in caplog.records if "ortnightly" in r.getMessage()]) == 1


def _c(last, cadence=None, assigned=None, status="Active"):
    return {"id": "a", "name": "Company a", "status": status, "lastContact": last,
            "assignedDate": assigned, "cadence": cadence}


def _contact(*a, rules=RULES, **kw):
    rows = needs.contact_items([_c(*a, **kw)], NOW, rules)
    return rows[0] if rows else None


@pytest.mark.parametrize("cadence", ["Weekly", "Bi-Weekly", "Monthly", "Every 2 months", "Quarterly",
                                     "Semi-Annually", "Yearly"])
def test_a_client_at_199_200_and_300_percent_of_each_cadence(cadence):
    each = reminder_rules.cadence_days(cadence)
    assert _contact(_ago(each * 1.99), cadence) is None
    assert ":first:" in _contact(_ago(each * 2), cadence)["key"]
    assert ":first:" in _contact(_ago(each * 2.99), cadence)["key"]
    assert ":second:" in _contact(_ago(each * 3), cadence)["key"]


@pytest.mark.parametrize("cadence", [None, "", "As Needed", "Fortnightly"])
def test_without_an_interval_31_and_60_days(cadence):
    assert _contact(_ago(30.9), cadence) is None
    assert ":first:" in _contact(_ago(31), cadence)["key"]
    assert ":second:" in _contact(_ago(60), cadence)["key"]


def test_the_words_of_a_contact_row():
    row = _contact(_ago(62), "Monthly")
    assert row["reason"] == "You haven't contacted this client in 62 days. Agreed cadence: Monthly."
    assert (row["chip"], row["tone"], row["kind"]) == ("62 days", "red", "contact")
    assert row["url"] == "/mentorsessions/record/a"
    assert _contact(_ago(62))["reason"] == "You haven't contacted this client in 62 days."
    assert _contact(_ago(62), "As Needed")["reason"] == "You haven't contacted this client in 62 days."
    assert _contact(None, assigned=_ago(40))["reason"] == (
        "You haven't contacted this client since the assignment 40 days ago.")
    one = (reminder_rules.ContactRule("x", 100, 1),)
    assert _contact(_ago(1.5), rules=one)["reason"] == "You haven't contacted this client in 1 day."


def test_which_clients_a_contact_row_is_for():
    assert _contact(_ago(90), status="On-Hold") is None
    assert _contact(_ago(90), status="Completed") is None
    assert _contact(None) is None          # nothing to count from
    for status in ("Active", "Assigned", "Pending Acceptance"):
        assert _contact(_ago(90), status=status)


def test_the_highest_rule_is_the_one_that_takes_longest_whatever_the_order():
    assert ":second:" in _contact(_ago(400), "Monthly", rules=tuple(reversed(RULES)))["key"]
    assert _contact(_ago(400), rules=()) is None


def test_a_changed_percentage_keeps_the_key_and_new_contact_changes_it():
    changed = (reminder_rules.ContactRule("first", 180, 20), RULES[1])
    at = _ago(62)
    assert _contact(at, "Monthly")["key"] == _contact(at, "Monthly", rules=changed)["key"]
    assert _contact(at, "Monthly")["key"] != _contact(_ago(61), "Monthly")["key"]


# --- the keys: what makes a new Reminder ----------------------------------------------

def test_what_each_key_covers():
    rec = {"e1": {"name": "E", "slug": "mentorsessions"}}

    def overdue(days):
        return needs.overdue_items([{"id": "s1", "recordId": "e1", "dateStart": _ago(days)}], rec, NOW)[0]["key"]

    assert overdue(3).startswith("overdue:s1:") and overdue(3) != overdue(2)      # moved, and passed again
    new = [needs.new_items([{**_c(None, assigned=_ago(2)), "status": s}], NOW)[0]["key"]
           for s in ("Pending Acceptance", "Active")]
    assert new[0] == new[1]                                                        # both forms, one assignment
    course = {"id": "c", "title": "C", "url": "/courses/c"}
    keys = [needs.course_items([{**course, "revision": r}])[0]["key"] for r in ("1.0", "1.4", "2.0")]
    assert keys == ["course:c:1", "course:c:1", "course:c:2"]
    row = {"id": "e1", "name": "E", "declinedAt": _ago(1)}
    assert needs.declined_items([{**row, "declineId": "d2"}], NOW)[0]["key"] == "declined:d2"
    assert needs.call_items([{"id": "k", "name": "n", "reason": "r", "url": "/", "target": ""}])[0]["key"] == "calls:k"


# --- the endpoint ----------------------------------------------------------------------

def test_off_nothing_changes(monkeypatch, store):
    home = Home(monkeypatch, _standard(), HOME_REMINDER_RULES="false")
    data = home.read()
    assert {i["kind"] for i in data["items"]} == {"nocontact", "notes", "new"}
    assert not [i for i in data["items"] if {"dismiss", "key", "count"} & set(i)]
    assert "dismissalsUnread" not in data
    r = home.c.post(URL, json={"key": "notes:s1"})
    assert r.status_code == 409 and "Reload the page" in r.json()["detail"] and not store.rows


def test_every_row_can_be_dismissed_and_stays_away(monkeypatch, store):
    crm = OverdueClient(SCHEDULED, managed=MANAGED)
    crm.owned[0]["lastContactDate"] = _stamp(timedelta(days=-40))
    home = Home(monkeypatch, crm, teams=(*ALL_TEAMS, STAFF_TEAM))
    items = home.rows()
    assert {"contact", "overdue", "notes", "new", "staff"} <= {i["kind"] for i in items}
    assert all(i["dismiss"] and i["dismissUrl"] == URL and "key" not in i for i in items)
    for i in [x for x in items if x["kind"] != "staff"]:
        r = home.dismiss(i)
        assert r.status_code == 200 and r.json() == {"dismissed": i["dismiss"]}
    assert {i["kind"] for i in home.rows()} <= {"staff"}


def test_overdue_no_longer_needs_its_old_switch(monkeypatch, store):
    home = Home(monkeypatch, OverdueClient(SCHEDULED, managed=MANAGED), teams=ALL_TEAMS)
    assert len(home.rows("overdue")) == 5


def _one(cadence="Monthly", **kw):
    crm = _standard()
    crm.comentored, crm.completed = [], []
    crm.owned = [_eng("e1", "Active", meetingCadence=cadence, **kw)]
    return crm


def test_the_two_contact_rules_are_independent_and_new_contact_starts_both_again(monkeypatch, store):
    at = lambda days: _stamp(timedelta(days=-days))   # noqa: E731
    crm = _one(lastContactDate=at(65))
    home = Home(monkeypatch, crm)
    [first] = home.rows("contact")
    assert ":first:" in first["dismiss"] and "Agreed cadence: Monthly" in first["reason"]
    home.dismiss(first)
    assert home.rows("contact") == []

    # The same gap reaches 300%: time cannot pass here, so the cadence shortens.
    crm.owned[0]["meetingCadence"] = "Bi-Weekly"
    [second] = home.rows("contact")
    assert ":second:" in second["dismiss"]
    home.dismiss(second)
    assert home.rows("contact") == []                 # the first does not come back

    crm.owned[0].update(lastContactDate=at(64), meetingCadence="Monthly")
    assert ":first:" in home.rows("contact")[0]["dismiss"]
    crm.owned[0]["meetingCadence"] = "Bi-Weekly"
    assert ":second:" in home.rows("contact")[0]["dismiss"]


def test_dismissing_the_second_rule_alone_never_brings_back_the_first(monkeypatch, store):
    home = Home(monkeypatch, _one(lastContactDate=_stamp(timedelta(days=-100))))
    [second] = home.rows("contact")
    home.dismiss(second)
    assert home.rows("contact") == []


def test_a_crm_without_the_cadence_uses_the_days(monkeypatch, store):
    crm = _one(lastContactDate=_stamp(timedelta(days=-40)))
    del crm.owned[0]["meetingCadence"]
    [row] = Home(monkeypatch, crm).rows("contact")
    assert row["reason"] == "You haven't contacted this client in 40 days."


def test_one_members_dismissal_never_hides_anothers_row(monkeypatch, store):
    home = Home(monkeypatch, _standard())
    [row] = home.rows("notes")
    store.rows[("someone-else", row["dismiss"])] = None
    assert home.rows("notes")
    home.dismiss(row)
    assert ("u1", row["dismiss"]) in store.rows and not home.rows("notes")


def test_no_email_or_summary_row_and_the_unread_count_stays(monkeypatch, store):
    async def inbox(settings, client, st, user):
        return {"conversations": [
            {"id": "c1", "awaitingReply": True, "unread": True, "lastMessageAt": _stamp(timedelta(days=-9)),
             "records": []}, {"id": "c2", "unread": True}, {"id": "c3", "unread": False}]}

    monkeypatch.setattr("myemail.service.build_inbox", inbox)
    monkeypatch.setattr("comms.service.get_store", lambda settings: object())
    crm = _standard()
    crm.completed[0]["sessionAiSummary"] = "<p>What was said</p>"
    data = Home(monkeypatch, crm, GMAIL_SYNC="true").read()
    # A session with a summary has no Notes row either (DR4).
    assert not {"email", "summary", "notes"} & {i["kind"] for i in data["items"]}
    assert data["unreadTotal"] == 2


def test_a_failed_inbox_is_not_a_missing_reminder(monkeypatch, store):
    async def inbox(*a):
        raise RuntimeError("no inbox")

    monkeypatch.setattr("myemail.service.build_inbox", inbox)
    monkeypatch.setattr("comms.service.get_store", lambda settings: object())
    data = Home(monkeypatch, _standard(), GMAIL_SYNC="true").read()
    assert data["unavailable"] == [] and data["unreadTotal"] is None and data["items"]


# --- a staff queue ---------------------------------------------------------------------

class QueueClient:
    """A CRM whose waiting-clients queue the test sets."""

    def __init__(self, *ids):
        self.ids, self.reads, self.fail_ids = list(ids), [], False

    async def list(self, entity, **kw):
        if entity != "CEngagement" or kw["where"][0].get("value") != "Submitted":
            return {"list": [], "total": 0}
        if kw["max_size"] == 1:
            return {"list": [], "total": len(self.ids)}
        self.reads.append(kw.get("offset"))
        assert kw["max_size"] == 200
        if self.fail_ids:
            raise EspoError("CRM down")
        at = kw.get("offset") or 0
        return {"list": [{"id": i} for i in self.ids[at:at + 200]], "total": len(self.ids)}

    async def metadata(self, key):
        return None


def test_a_dismissed_queue_returns_only_when_something_joins(monkeypatch, store):
    crm = QueueClient("a", "b", "c")
    home = Home(monkeypatch, crm, teams=(STAFF_TEAM,))
    [row] = home.rows("staff")
    assert row["reason"] == "3 waiting" and row["count"] == 3 and crm.reads == []
    assert home.dismiss(row).json() == {"dismissed": "staff:engagements"}
    assert home.rows("staff") == []
    crm.ids = ["a", "c"]                      # one left: still dismissed
    assert home.rows("staff") == []
    crm.ids = ["a", "c", "d"]                 # one joined, the count is what it was
    [row] = home.rows("staff")
    assert row["count"] == 3
    home.dismiss(row)
    assert home.rows("staff") == []


def test_a_queue_that_grew_before_the_click_is_not_dismissed(monkeypatch, store):
    crm = QueueClient("a", "b")
    home = Home(monkeypatch, crm, teams=(STAFF_TEAM,))
    [row] = home.rows("staff")
    crm.ids.append("c")
    assert home.dismiss(row).json() == {"dismissed": None, "count": 3, "reason": "3 waiting"}
    assert not store.rows and home.rows("staff")


def test_a_large_queue_is_read_whole_in_pages_of_200(monkeypatch, store):
    crm = QueueClient(*(f"i{n}" for n in range(450)))
    home = Home(monkeypatch, crm, teams=(STAFF_TEAM,))
    home.dismiss(home.rows("staff")[0])
    assert crm.reads == [0, 200, 400]
    assert len(store.rows[("u1", "staff:engagements")]["ids"]) == 450
    crm.fail_ids = True                       # a queue that cannot be read is shown
    assert home.rows("staff")


def test_a_queue_is_dismissed_only_by_a_member_who_has_it(monkeypatch, store):
    home = Home(monkeypatch, QueueClient("a"), teams=(MENTOR_TEAM,))
    for key in ("staff:engagements", "staff:ops", "staff:nothing", "staff:faults"):
        assert home.c.post(URL, json={"key": key, "count": 9}).status_code == 400
    assert not store.rows


def test_every_queue_the_page_counts_can_be_read(monkeypatch):
    """Each queue name :func:`_attention_items` gives is one
    :func:`_queue_ids` knows."""
    from core import attention
    from portal import router

    src = Path(router.__file__).read_text()
    counted = src[src.index("async def _attention_items("):src.index("async def _queue_ids(")]
    reads = src[src.index("async def _queue_ids("):src.index("def _home_client_name")]
    names = set(re.findall(r'"queue": "([\w-]+)"', counted)) | set(re.findall(r'groups\.append\(\("([\w-]+)"', counted))
    assert names == {"faults", "ops", "ambassador", "ambassador-stories", "feedback", "feedback-events"}
    assert all(f'"{n}"' in reads for n in names)
    assert {t.key for t in attention.CRM_TYPES} == {"engagements", "mentors", "partners", "funders"}


# --- the other three stores, failures, refusals -----------------------------------------

def test_a_dismissed_course_goes_to_the_courses_own_store(monkeypatch, tmp_path, store):
    from courses import store as course_mod

    own = _courses_on(monkeypatch, tmp_path)
    try:
        home = Home(monkeypatch, _standard(), TRAINING_COURSES="true")
        [row] = home.rows("course")
        assert row["dismiss"] == "course:small:1"
        assert home.dismiss(row).status_code == 200
        assert [(d["course_id"], d["major"]) for d in asyncio.run(own.dismissals("u1"))] == [("small", 1)]
        assert not store.rows and home.rows("course") == []
        assert home.c.post(URL, json={"key": "course:unknown:1"}).status_code == 400
    finally:
        course_mod.use(None)


def test_feedback_and_report_dismissals_go_to_their_own_stores(monkeypatch, store):
    from reporting import store as rep

    seen, keys = [], []

    class Feedback:
        async def mark_seen(self, user, rid, how):
            seen.append((user, rid, how))

    class Reports:
        async def add(self, user, key, at):
            keys.append((user, key))

    monkeypatch.setattr("feedback.runtime.feedback_store", lambda s: Feedback())
    rep.use_dismissals(Reports())
    try:
        home = Home(monkeypatch, _standard())
        assert home.c.post(URL, json={"key": "feedback:r1"}).status_code == 200
        assert home.c.post(URL, json={"key": "report:m:p1:e1"}).status_code == 200
    finally:
        rep.use_dismissals(None)
    assert seen == [("u1", "r1", "dismissed")] and keys == [("u1", "m:p1:e1")] and not store.rows


def test_a_failed_read_of_the_dismissals_shows_the_reminders_and_says_so(monkeypatch, store):
    home = Home(monkeypatch, _standard())
    before = home.rows()
    home.dismiss(before[0])
    store.broken = True
    data = home.read()
    assert [i["dismiss"] for i in data["items"]] == [i["dismiss"] for i in before]
    assert data["dismissalsUnread"] is True and data["unavailable"] == []
    r = home.dismiss(before[1])
    assert r.status_code == 502 and "could not be saved" in r.json()["detail"]


def test_an_application_with_no_database_says_why(monkeypatch):
    home = Home(monkeypatch, _standard())
    rows = home.rows()
    assert rows and all(i["dismiss"] for i in rows)
    r = home.dismiss(rows[0])
    assert r.status_code == 503 and "it has no database" in r.json()["detail"]


@pytest.mark.parametrize("key", ["", "nonsense", "email:c1", "summary:s1", "notes:", "NOTES:s1", "notes:" + "x" * 190,
                                 "notes:a\nb", "contact:client:é"])
def test_a_key_no_row_has_is_refused(monkeypatch, store, key):
    assert Home(monkeypatch, _standard()).c.post(URL, json={"key": key}).status_code == 400
    assert not store.rows


def test_signed_out_and_switched_off(monkeypatch, store):
    with TestClient(_app(monkeypatch, HOME_V2="true", HOME_REMINDER_RULES="true")) as c:
        assert c.post(URL, json={"key": "notes:s1"}).status_code == 401
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, HOME_V2="false")) as c:
        assert c.post(URL, json={"key": "notes:s1"}).status_code == 404


def test_the_switch_is_on_system_settings_and_off_by_default():
    from core.settings_registry import SETTINGS

    spec = next(s for s in SETTINGS if s.key == "home_reminder_rules")
    assert spec.kind == "bool" and not spec.restart
    assert get_settings().home_reminder_rules is False


# --- the table -------------------------------------------------------------------------

def test_the_migration_and_the_store_agree_and_the_reset_empties_the_table():
    from core import sandbox_reset

    src = (ROOT / "alembic/versions/0076_home_reminder_dismissal.py").read_text()
    up = src.split("def downgrade", 1)[0]
    table = reminder_store.home_reminder_dismissal
    assert set(re.findall(r'sa\.Column\("(\w+)"', up)) == {c.name for c in table.columns}
    assert len(re.search(r'^revision = "([^"]+)"', src, re.M).group(1)) <= 32
    assert table.name in sandbox_reset.RESET_TABLES


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="set TEST_DATABASE_URL to run")
def test_the_store_against_postgres():
    async def go():
        from core.store import dispose_shared_engines

        s = reminder_store.ReminderStore(os.environ["TEST_DATABASE_URL"])
        user = f"u-{datetime.now(timezone.utc).timestamp()}"
        await s.dismiss(user, "notes:s1")
        await s.dismiss(user, "staff:ops", {"ids": ["a"]})
        await s.dismiss(user, "staff:ops", {"ids": ["a", "b"]})
        got, other = await s.dismissed(user), await s.dismissed(user + "x")
        await dispose_shared_engines()
        return got, other

    assert asyncio.run(go()) == ({"notes:s1": None, "staff:ops": {"ids": ["a", "b"]}}, {})


# --- the page --------------------------------------------------------------------------

def _row(n, kind="contact", **kw):
    return {"kind": kind, "tone": "red", "chip": "62 days", "name": f"Client {n}", "reason": "r",
            "url": "/x", "target": "t", "urgent": n == 0, "dismiss": f"{kind}:{n}", "dismissUrl": URL, **kw}


def test_no_button_is_disabled_and_the_words_for_the_limit():
    js = (ROOT / "portal/frontend/home.js").read_text()
    part = js[js.index("// --- Reminders"):js.index("  function loadNeeds(")]
    assert ".disabled" not in part and "aria-disabled" not in part
    assert 'contact: ["client to contact", "clients to contact"]' in part


def test_the_page_offers_dismiss_on_every_row_and_none_without_a_key():
    rows = [_row(0), _row(1), {k: v for k, v in _row(2).items() if not k.startswith("dismiss")}]
    out = _page(_data([CM], ["today", "needs"]), """
      out = frame("needs")._body.querySelectorAll("button").map(function (b) {
        return [b.tagName.toLowerCase(), b.type, b.title, b.getAttribute("aria-label"), b.textContent]; });
    """, answers={"/api/portal/home/needs": {"items": rows, "unreadTotal": None, "unavailable": []}})
    # A real button, drawn as an x: its tooltip and spoken name say Dismiss (#166).
    assert out == [["button", "button", "Dismiss", f"Dismiss: Client {n}", ""] for n in (0, 1)]


def test_the_x_answers_forty_pixels_and_never_covers_the_link_or_another_x():
    """Doug's exceptions to UI-6, UI-19 and UI-20 (12-23-26, #166)."""
    css = (ROOT / "portal/frontend/home.css").read_text()
    x = css[css.index("\n.home2__dismiss {"):]
    x = x[:x.index("}")]
    for want in ("width: 20px;", "height: 20px;", "color: #c8605a;", "border: 1px solid #ecc9c7;"):
        assert want in x, want
    # 18 pixels inside the border and 11 on each side: 40, in a row of 42,
    # and 10 to the left of the square, less than the row's gap of 12.
    assert '.home2__dismiss::after { content: ""; position: absolute; inset: -11px; }' in css
    row = css[css.index("\n.home2__need,\n"):]
    assert "gap: 12px;" in row[:row.index("}")] and "min-height: 42px;" in row[:row.index("}")]
    assert ".home2__dismiss:focus-visible { outline: 2px solid var(--cbm-navy)" in css
    assert ".home2__need:focus-within" in css


def test_the_page_says_when_the_dismissed_reminders_could_not_be_read():
    out = _page(_data([CM], ["today", "needs"]), 'out = frame("needs")._body.textContent;',
                answers={"/api/portal/home/needs": {"items": [_row(0)], "unreadTotal": None, "unavailable": [],
                                                    "dismissalsUnread": True}})
    assert "Your dismissed reminders could not be read, so some may show again." in out
