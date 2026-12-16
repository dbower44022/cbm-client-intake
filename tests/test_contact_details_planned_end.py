"""A planned end date (#136, ruling CD13; ``prds/136-contact-details-plan.md``
revision 1.2).

End accepts an end date after today. The entry stays current until that date
and is ended from that date on. An entry is current when it has no end date
or its end date is after today, and every reader of "current" follows that
one definition (``core.contact_details.is_current``). The nightly check's
first step takes a value out of the built-in fields on the day its planned
end arrives. A start date, and either date of a Replace, is still never
after today (drafted, not ruled).

Every test runs on a fixed clock, against the in-memory CRM of
``scripts/dev/contact_details_crm.py``: no live system is touched. Each
reader is asked twice: with an entry ending tomorrow (still current) and
with one ending today (ended).
"""
from __future__ import annotations

import asyncio
import copy
import inspect
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "dev"))

import contact_details_crm as cdcrm  # noqa: E402

from comms import crm as comms_crm  # noqa: E402
from comms import scopes  # noqa: E402
from comms import service as comms_service  # noqa: E402
from comms.store import MemoryCommsStore  # noqa: E402
from core import action_log  # noqa: E402
from core import contact_detail_lists as lists  # noqa: E402
from core import contact_details as cd  # noqa: E402
from core import contact_details_check as check  # noqa: E402
from core.app import create_app  # noqa: E402
from core.config import get_settings  # noqa: E402
from forms import info_request  # noqa: E402
from sessions import details, gcal, service  # noqa: E402
from sessions.config import MENTOR, PARTNER, SPONSOR  # noqa: E402
from tests import test_contact_details_engine as eng  # noqa: E402
from tests import test_contact_details_form as form  # noqa: E402
from tests import test_contact_details_mail as mail  # noqa: E402
from tests import test_contact_details_screens as screens  # noqa: E402
from tests import test_record_contacts as rc  # noqa: E402

YESTERDAY, TODAY, TOMORROW, LATER = "2026-12-14", "2026-12-15", "2026-12-16", "2026-12-20"
PRIMARY, SECOND = "claire.dorsett@case.example", "ced109@case.example"
PIECE = (ROOT / "frontend/shared/contact-details.js").read_text()
On = eng.On


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def clock(monkeypatch, tmp_path):
    """The engine's own date, fixed. ``clock(day)`` moves it."""
    monkeypatch.chdir(tmp_path)          # no local .env
    for name in ("CONTACT_DETAILS", "CONTACT_ALL_ADDRESSES"):
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    check._memory_state.clear()
    comms_crm.reset_address_cache()
    scopes.reset()

    def move(day):
        monkeypatch.setattr(cd, "today_iso", lambda: day)

    move(TODAY)
    yield move
    get_settings.cache_clear()
    check._memory_state.clear()
    comms_crm.reset_address_cache()
    scopes.reset()


def _switch(monkeypatch, crm):
    monkeypatch.setenv("CONTACT_DETAILS", "true")
    get_settings.cache_clear()
    monkeypatch.setattr(details, "detail_system", lambda: crm)
    monkeypatch.setattr(lists, "detail_system", lambda: crm)
    monkeypatch.setattr(cd, "system_client", lambda settings=None: crm)


def _stored(crm, eid):
    return crm.records[cd.ENTITY][eid]


def _contact(crm, cid="claire"):
    return crm.records["Contact"][cid]


def _emails(crm, cid="claire"):
    return [r["emailAddress"] for r in _contact(crm, cid)["emailAddressData"]]


def _entries(crm, cid="claire", kind=cd.KIND_EMAIL):
    return {e["value"] or e["companyId"]: e
            for e in run(cd.read(crm, crm, cid, settings=On()))["entries"] if e["kind"] == kind}


def _plan(crm, cid, value, day, kind=cd.KIND_EMAIL, **more):
    """End one entry with a planned end date, as a member does."""
    eid = eng.entry_id(crm, kind=kind, contactId=cid, **({"value": value} if value else {}), **more)
    return eid, run(cd.end(crm, crm, cid, eid, end_date=day, member_dates=True, settings=On()))


# =====================================================================================
# The one definition
# =====================================================================================

@pytest.mark.parametrize("end, current", [
    ("", True), (None, True), (YESTERDAY, False), (TODAY, False), (TOMORROW, True), (LATER, True)])
def test_an_entry_is_current_with_no_end_date_or_one_after_today(end, current):
    assert cd.is_current({"endDate": end}) is current
    assert cd._entry({"endDate": end})["current"] is current
    assert cd._entry({"endDate": end})["plannedEnd"] == (end if end and current else "")


def test_today_is_the_engines_own_date_and_a_caller_on_one_day_names_it(clock):
    assert cd.is_current({"endDate": TOMORROW}) and not cd.is_current({"endDate": TOMORROW}, TOMORROW)
    clock(TOMORROW)
    assert not cd.is_current({"endDate": TOMORROW})          # ended from that date on
    # One definition: nothing else in the engine decides "current" from an end date.
    src = inspect.getsource(cd)
    assert 'not e.get("endDate")' not in src and 'not entry.get("endDate")' not in src
    assert '"current": is_current({"endDate": end})' in inspect.getsource(cd._entry)
    # The engine's date is UTC, as the CRM's own clock.
    assert src.count("datetime.now(timezone.utc).date().isoformat()") == 1 and src.count("def today_iso(") == 1


# =====================================================================================
# End with a date after today
# =====================================================================================

def test_end_accepts_a_date_after_today_and_the_entry_stays_current_until_then(clock):
    crm, claire = eng.converted()
    before = copy.deepcopy(_contact(crm))
    eid, done = _plan(crm, claire, SECOND, TOMORROW)
    assert done["planned"] == "set"
    assert (done["entry"]["current"], done["entry"]["plannedEnd"]) == (True, TOMORROW)
    assert _stored(crm, eid)["endDate"] == TOMORROW and _stored(crm, eid)["note"] == cd.PLANNED_NOTE
    # The built-in fields are not touched: the value is still in use.
    assert not done["builtin"] and _contact(crm) == before
    assert not [c for c in crm.calls if c[0] == "update" and c[1] == "Contact"]
    assert done["fields"] == {"Email": {"from": SECOND, "to": f"{SECOND}, ends {TOMORROW}"},
                              "End date": {"from": None, "to": TOMORROW}}
    assert _entries(crm)[SECOND]["current"] is True
    clock(TOMORROW)                                         # the day arrives
    assert _entries(crm)[SECOND]["current"] is False
    assert run(cd.find_contact(crm, crm, email=SECOND, settings=On()))["id"] == claire      # CD4: for good


def test_end_with_today_or_an_earlier_day_ends_it_now_as_before():
    crm, claire = eng.converted()
    eid, done = _plan(crm, claire, SECOND, TODAY)
    assert done["planned"] == "" and done["entry"]["current"] is False and done["builtin"]
    assert _emails(crm) == [PRIMARY] and not _stored(crm, eid).get("note")
    assert done["fields"] == {"Email": {"from": SECOND, "to": f"{SECOND}, ended {TODAY}"}}


def test_a_planned_end_is_still_not_before_the_start_date_and_is_a_complete_date():
    crm, claire = eng.converted()
    eid = eng.entry_id(crm, kind=cd.KIND_EMAIL, value=SECOND)
    run(cd.correct(crm, crm, claire, eid, start_date="2026-12-01", settings=On()))
    crm.calls.clear()
    for day, words in (("2026-11-30", cd.END_BEFORE_START), ("next month", cd.DATE_INCOMPLETE)):
        with pytest.raises(cd.ContactDetailDateError) as refused:
            run(cd.end(crm, crm, claire, eid, end_date=day, member_dates=True, settings=On()))
        assert (str(refused.value), refused.value.field) == (words, "endDate")
    assert not [c for c in crm.calls if c[0] in ("create", "update", "delete")]


def test_a_start_date_and_a_replace_date_after_today_are_refused():
    """Drafted with CD13, not ruled. One function holds the rule."""
    crm, claire = eng.converted()
    eid = eng.entry_id(crm, kind=cd.KIND_EMAIL, value=SECOND)
    crm.calls.clear()
    cases = [
        (lambda: cd.add(crm, crm, claire, cd.KIND_EMAIL, value="a@x.example", start_date=TOMORROW,
                        member_dates=True, settings=On()), cd.START_AFTER_TODAY, "startDate"),
        (lambda: cd.replace(crm, crm, claire, eid, value="b@x.example", start_date=TOMORROW, settings=On()),
         cd.START_AFTER_TODAY, "startDate"),
        (lambda: cd.replace(crm, crm, claire, eid, value="b@x.example", end_date=TOMORROW, settings=On()),
         cd.END_AFTER_TODAY, "endDate"),
        (lambda: cd.correct(crm, crm, claire, eid, start_date=TOMORROW, settings=On()),
         cd.START_AFTER_TODAY, "startDate"),
    ]
    for call, words, field in cases:
        with pytest.raises(cd.ContactDetailDateError) as refused:
            run(call())
        assert (str(refused.value), refused.value.field) == (words, field)
    assert not [c for c in crm.calls if c[0] in ("create", "update", "delete")]
    # The drafted rule is _not_after_today and its one call; End does not pass through it.
    src = inspect.getsource(cd)
    assert src.count("_not_after_today(") == 2
    assert "_not_after_today" not in inspect.getsource(cd._check_end_date)
    assert "_check_end_date(old[\"startDate\"], end_date)" in inspect.getsource(cd.end)
    for action in (cd.add, cd.replace, cd.start_on_record):
        assert "_check_dates(" in inspect.getsource(action) and "_check_end_date" not in inspect.getsource(action)


def test_a_planned_end_of_the_primary_keeps_it_the_primary_until_the_day():
    crm, claire = eng.converted()
    second = eng.entry_id(crm, kind=cd.KIND_EMAIL, value=SECOND)
    eid, done = _plan(crm, claire, PRIMARY, LATER)
    again = run(cd.end(crm, crm, claire, eid, end_date=LATER, member_dates=True, new_primary_id=second,
                       settings=On()))                      # a choice of new primary is not taken yet
    for result in (done, again):
        assert result["entry"]["primary"] is True and not result["builtin"]
    assert _stored(crm, eid)["isPrimary"] is True and not _stored(crm, second).get("isPrimary")
    assert _contact(crm)["emailAddress"] == PRIMARY
    assert "Primary email" not in done["fields"]
    assert done["fields"]["Email"] == {"from": f"{PRIMARY}, primary", "to": f"{PRIMARY}, primary, ends {LATER}"}
    assert cd.primary_entry(list(_entries(crm).values()), cd.KIND_EMAIL)["value"] == PRIMARY


def test_end_again_changes_a_planned_end_and_an_empty_date_removes_it():
    crm, claire = eng.converted()
    eid, _ = _plan(crm, claire, SECOND, LATER)
    moved = run(cd.end(crm, crm, claire, eid, end_date=TOMORROW, member_dates=True, settings=On()))
    assert moved["planned"] == "set" and _stored(crm, eid)["endDate"] == TOMORROW
    assert moved["fields"]["End date"] == {"from": LATER, "to": TOMORROW}
    removed = run(cd.end(crm, crm, claire, eid, cancel_planned=True, settings=On()))
    assert removed["planned"] == "removed" and removed["entry"]["current"] is True
    assert not _stored(crm, eid).get("endDate") and not _stored(crm, eid).get("note")
    assert removed["fields"] == {"Email": {"from": f"{SECOND}, ends {TOMORROW}", "to": SECOND},
                                 "End date": {"from": TOMORROW, "to": None}}
    assert _emails(crm) == [PRIMARY, SECOND]
    # With no planned end there is none to remove: an End, as before.
    ended = run(cd.end(crm, crm, claire, eid, cancel_planned=True, settings=On()))
    assert ended["planned"] == "" and _stored(crm, eid)["endDate"] == TODAY
    # A planned end changed to today ends it now, and the built-in fields follow.
    other, _ = _plan(crm, claire, "", LATER, kind=cd.KIND_PHONE)
    now = run(cd.end(crm, crm, claire, other, end_date=TODAY, member_dates=True, settings=On()))
    assert now["planned"] == "" and now["builtin"] and not _contact(crm)["phoneNumberData"]
    assert not _stored(crm, other).get("note")


def test_correct_leaves_a_planned_end_as_it_is_and_says_where_to_change_it():
    crm, claire = eng.converted()
    eid, _ = _plan(crm, claire, SECOND, LATER)
    done = run(cd.correct(crm, crm, claire, eid, label="Sends from", note="Her old one",
                          start_date="2024-01-01", end_date=LATER, settings=On()))
    row = _stored(crm, eid)
    assert (row["label"], row["startDate"], row["endDate"]) == ("Sends from", "2024-01-01", LATER)
    assert row["note"] == "Her old one\n" + cd.PLANNED_NOTE and done["entry"]["current"] is True
    assert not done["builtin"]
    for given in (TOMORROW, TODAY, ""):
        with pytest.raises(cd.ContactDetailDateError) as refused:
            run(cd.correct(crm, crm, claire, eid, end_date=given, settings=On()))
        assert (str(refused.value), refused.value.field) == (cd.STILL_CURRENT_PLANNED, "endDate")
    assert str(refused.value) == "This entry is still current. Use End to change or remove its planned end date."
    # The engine's own line is never shown, and a note typed again does not lose it.
    assert cd.plain_note(row["note"]) == "Her old one"
    run(cd.correct(crm, crm, claire, eid, note="Changed", settings=On()))
    assert _stored(crm, eid)["note"] == "Changed\n" + cd.PLANNED_NOTE


def test_the_same_value_cannot_be_added_while_its_planned_end_is_still_ahead():
    crm, claire = eng.converted()
    _plan(crm, claire, SECOND, TOMORROW)
    with pytest.raises(cd.ContactDetailError, match="already has that email as a current entry"):
        run(cd.add(crm, crm, claire, cd.KIND_EMAIL, value=SECOND, settings=On()))


def test_every_other_action_still_takes_an_entry_with_a_planned_end_as_current():
    crm, claire = eng.converted()
    eid, _ = _plan(crm, claire, SECOND, LATER)
    made = run(cd.make_primary(crm, crm, claire, eid, settings=On()))
    assert made["entry"]["primary"] is True and _contact(crm)["emailAddress"] == SECOND
    replaced = run(cd.replace(crm, crm, claire, eid, value="new@case.example", settings=On()))
    assert _stored(crm, eid)["endDate"] == TODAY and not _stored(crm, eid).get("note")
    assert replaced["entry"]["primary"] is True and _contact(crm)["emailAddress"] == "new@case.example"


# =====================================================================================
# The lookups (CD4): a current value still beats an ended one
# =====================================================================================

def _two_holders(first_end, second_end):
    crm = cdcrm.Crm()
    ids = [crm.put("Contact", cdcrm.contact(name, emails=(name.split()[0].lower() + "@x.example",)))["id"]
           for name in ("Ann One", "Bea Two")]
    eng.convert(crm)
    for cid, ended in zip(ids, (first_end, second_end)):
        eid = run(cd.add(crm, crm, cid, cd.KIND_EMAIL, value="shared@x.example", start_date="2025-01-01",
                         member_dates=True, settings=On()))["entry"]["id"]
        run(cd.end(crm, crm, cid, eid, end_date=ended, member_dates=True, settings=On()))
    return crm, ids


def test_the_lookup_takes_an_entry_ending_tomorrow_as_current_and_one_ending_today_as_ended(clock):
    crm, (ann, bea) = _two_holders(YESTERDAY, TOMORROW)
    found = run(cd.lookup(crm, email="shared@x.example", settings=On()))
    assert [(e["contactId"], e["current"]) for e in found] == [(bea, True), (ann, False)]
    assert run(cd.find_contact(crm, crm, email="shared@x.example", settings=On()))["id"] == bea
    many = run(cd.lookup_many(crm, emails=["shared@x.example"], settings=On()))
    assert [e["contactId"] for e in many["shared@x.example"]] == [bea, ann]
    people = run(cd.find_people(crm, emails=["shared@x.example"], system=crm, settings=On()))
    assert people["shared@x.example"]["id"] == bea
    assert [c["id"] for c in run(cd.holders(crm, email="shared@x.example", system=crm, settings=On()))] == [bea]
    assert run(cd.find_person(crm, email="shared@x.example", system=crm, settings=On()))["id"] == bea
    clock(TOMORROW)                                 # Bea's ends today now: ended for both, the latest wins
    found = run(cd.lookup(crm, email="shared@x.example", settings=On()))
    assert [(e["contactId"], e["current"]) for e in found] == [(bea, False), (ann, False)]
    assert [c["id"] for c in run(cd.holders(crm, email="shared@x.example", system=crm, settings=On()))] == [bea]


def test_a_current_holder_beats_one_whose_planned_end_has_come(clock):
    crm, (ann, bea) = _two_holders(TOMORROW, LATER)
    clock(TOMORROW)                                 # Ann's ends today; Bea's is still ahead
    found = run(cd.lookup(crm, email="shared@x.example", settings=On()))
    assert [(e["contactId"], e["current"]) for e in found] == [(bea, True), (ann, False)]


# =====================================================================================
# The nightly check's first step
# =====================================================================================

def test_the_check_does_nothing_before_the_day_and_takes_the_value_out_on_the_day(clock):
    crm, claire = eng.converted()
    eid, _ = _plan(crm, claire, SECOND, TOMORROW)
    before = copy.deepcopy(crm.records)
    early = eng.nightly(crm, today=TODAY)
    assert not early.ops and crm.records == before and "nothing differs" in early.summary()

    clock(TOMORROW)
    dry = eng.nightly(crm, apply=False, today=TOMORROW)             # Check contact details now, first step
    assert crm.records == before
    assert dry.lines() == [
        f"Claire Dorsett: would record the planned end reached for Email {SECOND}, ended {TOMORROW}; "
        f"would take out of the contact's own fields Email {SECOND}"]
    assert "1 planned end(s) would be reached" in dry.summary()

    report = eng.nightly(crm, today=TOMORROW)
    assert [(o.action, o.kind) for o in report.ops] == [(check.BUILTIN, cd.KIND_EMAIL), (check.PLANNED, cd.KIND_EMAIL)]
    assert not report.errors and (report.started, report.ended, report.planned) == (0, 0, 1)
    assert _emails(crm) == [PRIMARY] and _contact(crm)["emailAddress"] == PRIMARY
    assert _stored(crm, eid)["endDate"] == TOMORROW and not _stored(crm, eid).get("note")
    # Not adopted again as new: one entry holds the value, and it is ended.
    assert len(crm.entries(kind=cd.KIND_EMAIL, value=SECOND)) == 1
    assert report.summary().endswith(
        "0 entries started, 0 ended, 0 re-marked; 0 error(s); 1 planned end(s) reached; contacts: Claire Dorsett")
    again = eng.nightly(crm, today=TOMORROW)
    assert not again.ops and "nothing differs" in again.summary()
    assert "planned end" not in again.summary()


def test_when_the_planned_end_of_the_primary_arrives_the_longest_held_entry_becomes_primary(clock):
    """Drafted with CD13, not ruled; the rule is ``cd.successor`` alone."""
    crm, claire = eng.converted()
    newest = run(cd.add(crm, crm, claire, cd.KIND_EMAIL, value="claire@home.example", start_date="2026-06-01",
                        member_dates=True, settings=On()))["entry"]["id"]
    second = eng.entry_id(crm, kind=cd.KIND_EMAIL, value=SECOND)
    run(cd.correct(crm, crm, claire, second, start_date="2024-03-01", settings=On()))
    eid, _ = _plan(crm, claire, PRIMARY, TOMORROW)
    clock(TOMORROW)
    # Before the check has run, the readers already name the entry the check will choose.
    assert cd.primary_entry(list(_entries(crm).values()), cd.KIND_EMAIL)["value"] == SECOND
    assert cd.successor(list(_entries(crm).values()), cd.KIND_EMAIL)["id"] == second
    report = eng.nightly(crm, today=TOMORROW)
    assert not report.errors
    assert _contact(crm)["emailAddress"] == SECOND
    assert sorted(_emails(crm)) == [SECOND, "claire@home.example"]
    assert [r["emailAddress"] for r in _contact(crm)["emailAddressData"] if r["primary"]] == [SECOND]
    assert _stored(crm, second)["isPrimary"] is True
    assert not _stored(crm, eid)["isPrimary"] and not _stored(crm, newest).get("isPrimary")
    assert report.new_primaries() == ["Claire Dorsett (Email)"]
    assert ("1 planned end(s) reached, the primary moved to the longest-held entry for: "
            "Claire Dorsett (Email)") in report.summary()
    assert any("now the primary: held the longest, after a planned end" in line for line in report.lines())
    assert not eng.nightly(crm, today=TOMORROW).ops
    # A start date that is not known counts as the longest held.
    assert cd.successor([{"kind": "Email", "startDate": "2020-01-01", "createdAt": "1", "endDate": ""},
                         {"kind": "Email", "startDate": "", "createdAt": "2", "endDate": ""},
                         {"kind": "Email", "startDate": "", "createdAt": "0", "endDate": YESTERDAY}],
                        "Email")["createdAt"] == "2"
    assert "cd.successor(" in inspect.getsource(check._take_out)


def test_a_planned_end_of_a_phone_an_address_and_a_company_arrives(clock):
    crm, claire = eng.converted()
    crm.put("Account", {"id": "acme2", "name": "Acme Two"})
    run(cd.add(crm, crm, claire, cd.KIND_COMPANY, company_id="acme", company_name="Acme", title="Advisor",
               settings=On()))
    run(cd.add(crm, crm, claire, cd.KIND_ADDRESS, address={"Street": "9 Lake Ave", "City": "Lakewood"},
               settings=On()))
    run(cd.add(crm, crm, claire, cd.KIND_PHONE, value="216-555-0177", label="Mobile", settings=On()))
    phone, _ = _plan(crm, claire, "+12165550100", TOMORROW, kind=cd.KIND_PHONE)
    address = eng.entry_id(crm, kind=cd.KIND_ADDRESS, contactId=claire, postalAddressStreet="1 Main St")
    run(cd.end(crm, crm, claire, address, end_date=TOMORROW, member_dates=True, settings=On()))
    company, _ = _plan(crm, claire, "", TOMORROW, kind=cd.KIND_COMPANY, companyId="case")
    before = copy.deepcopy(_contact(crm))
    assert not eng.nightly(crm, today=TODAY).ops and _contact(crm) == before
    clock(TOMORROW)
    report = eng.nightly(crm, today=TOMORROW)
    assert not report.errors and report.planned == 3 and report.started == report.ended == 0
    now = _contact(crm)
    assert [r["phoneNumber"] for r in now["phoneNumberData"]] == ["+12165550177"] and now["phoneNumber"] == "+12165550177"
    assert (now["addressStreet"], now["addressCity"], now.get("addressPostalCode")) == ("9 Lake Ave", "Lakewood", None)
    # The company link stays, marked inactive; the other company is the contact's company now.
    assert set(now["accountsIds"]) == {"case", "acme"} and now["accountId"] == "acme"
    assert now["accountsColumns"]["case"] == {"role": "Director", "isInactive": True}
    assert now["accountsColumns"]["acme"]["isInactive"] is False
    assert report.new_primaries() == ["Claire Dorsett (Company)", "Claire Dorsett (Phone)",
                                      "Claire Dorsett (Postal address)"]
    assert any("(the link is marked inactive)" in line for line in report.lines())
    for eid in (phone, address, company):
        assert not _stored(crm, eid).get("note") and not _stored(crm, eid)["isPrimary"]
    assert not eng.nightly(crm, today=TOMORROW).ops


def test_an_ended_value_put_back_in_the_crm_is_still_adopted_as_new(clock):
    """CD8, unchanged: only an entry the engine marked as a planned end is
    taken out; an entry ended on its day and put back in the CRM is new."""
    crm, claire = eng.converted()
    eid, _ = _plan(crm, claire, SECOND, TODAY)               # ended today, in the ordinary way
    assert _emails(crm) == [PRIMARY]
    row = _contact(crm)
    row["emailAddressData"].append(cdcrm.email_row(SECOND))   # somebody put it back, in the CRM
    clock(TOMORROW)
    report = eng.nightly(crm, today=TOMORROW)
    assert [(o.action, o.kind) for o in report.ops] == [(check.START, cd.KIND_EMAIL)] and report.planned == 0
    assert _emails(crm) == [PRIMARY, SECOND]
    assert len(crm.entries(kind=cd.KIND_EMAIL, value=SECOND)) == 2


def test_a_contact_write_that_is_refused_leaves_the_entry_for_the_next_night(clock):
    crm, claire = eng.converted()
    eid, _ = _plan(crm, claire, SECOND, TOMORROW)
    clock(TOMORROW)
    crm.fail.add(("update", "Contact"))
    report = eng.nightly(crm, today=TOMORROW)
    assert len(report.errors) == 2 and _emails(crm) == [PRIMARY, SECOND]
    assert _stored(crm, eid)["note"] == cd.PLANNED_NOTE          # still marked: tried again
    assert not crm.entries(kind=cd.KIND_EMAIL, value=SECOND, endDate=None)     # and not adopted as new
    crm.fail.clear()
    assert eng.nightly(crm, today=TOMORROW).planned == 1 and _emails(crm) == [PRIMARY]


def test_the_conversion_sees_a_planned_end_that_has_come_and_leaves_it_creating_nothing(clock):
    crm, claire = eng.converted()
    eid, _ = _plan(crm, claire, SECOND, TOMORROW)
    clock(TOMORROW)
    before = copy.deepcopy(crm.records)
    crm.calls.clear()
    report = run(check.run(crm, mode=check.MODE_CONVERT, apply=True, today=TOMORROW))
    assert crm.records == before and report.started == 0 and report.left == 2
    assert not [c for c in crm.calls if c[0] in ("create", "update", "delete")]


def test_the_check_records_a_planned_end_with_old_and_new_values(clock, monkeypatch):
    crm, claire = eng.converted()
    _plan(crm, claire, PRIMARY, TOMORROW)
    clock(TOMORROW)
    logged = []

    async def log_action(**kw):
        logged.append(kw)
        return True

    monkeypatch.setattr(action_log, "log_action", log_action)
    report = eng.nightly(crm, today=TOMORROW)
    assert run(check.record_history(report)) == 1
    fields = logged[0]["details"]["fields"]
    assert all(set(v) == {"from", "to"} for v in fields.values())
    assert fields["Email"] == {"from": PRIMARY, "to": "taken out of the contact's own fields"}
    assert {"from": "planned end", "to": f"{PRIMARY}, ended {TOMORROW}"} in fields.values()
    assert logged[0]["parent_type"] == "Contact" and logged[0]["parent_id"] == claire
    assert "planned end reached for Email" in logged[0]["summary"]


def test_check_contact_details_now_says_what_it_would_do_before_it_does_it(clock, monkeypatch):
    crm, claire = eng.converted()
    _plan(crm, claire, SECOND, TOMORROW)
    clock(TOMORROW)
    monkeypatch.setattr(cd, "system_client", lambda settings=None: crm)

    async def log_action(**kw):
        return True

    monkeypatch.setattr(action_log, "log_action", log_action)
    before = copy.deepcopy(crm.records)
    would = run(check.job_dry_run(On()))
    assert crm.records == before
    assert "1 planned end(s) would be reached" in would
    assert f"would take out of the contact's own fields Email {SECOND}" in would
    did = run(check.job_apply(On()))
    assert f"took out of the contact's own fields Email {SECOND}" in did and _emails(crm) == [PRIMARY]
    assert "nothing differs" in run(check.job_dry_run(On()))


def test_an_engine_save_after_the_day_takes_the_value_out_itself(clock):
    """Any action of that kind writes the built-in fields as the current
    entries, so the check then has nothing left to do."""
    crm, claire = eng.converted()
    eid, _ = _plan(crm, claire, PRIMARY, TOMORROW)
    clock(TOMORROW)
    second = eng.entry_id(crm, kind=cd.KIND_EMAIL, value=SECOND)
    run(cd.correct(crm, crm, claire, second, label="Work", settings=On()))
    assert _emails(crm) == [SECOND] and _contact(crm)["emailAddress"] == SECOND
    assert not _stored(crm, eid).get("note") and _stored(crm, second)["isPrimary"] is True
    assert not eng.nightly(crm, today=TOMORROW).ops


# =====================================================================================
# The lists on every screen
# =====================================================================================

def test_the_lists_show_a_planned_end_among_the_current_entries_until_the_day(clock, monkeypatch):
    crm = form.seeded()
    _switch(monkeypatch, crm)
    office = eng.entry_id(crm, kind=cd.KIND_PHONE, value="+12165550140")
    run(cd.end(crm, crm, "rosa", office, end_date=TOMORROW, member_dates=True, settings=On()))
    view = run(lists.contact_lists(crm, crm, "rosa"))
    phones = next(x for x in view["lists"] if x["kind"] == "Phone")
    row = next(r for r in phones["current"] if r["id"] == office)
    assert (row["current"], row["endDate"], row["note"]) == (True, TOMORROW, "")      # reads "Ends"; no mark shown
    assert office not in [r["id"] for r in phones["ended"]]
    # A read-only view names the day beside a value that is still current.
    others = lists.view_parts(view)["others"]["Phone"]
    assert [(i["label"], i["value"]) for i in others] == [("Office phone, ends Dec 16, 2026", "+12165550140")]
    clock(TOMORROW)
    view = run(lists.contact_lists(crm, crm, "rosa"))
    phones = next(x for x in view["lists"] if x["kind"] == "Phone")
    assert office not in [r["id"] for r in phones["current"]]
    assert next(r for r in phones["ended"] if r["id"] == office)["endDate"] == TOMORROW
    assert view["today"] == TOMORROW
    # The read-only views follow the same lists.
    parts = lists.view_parts(view)
    assert parts["others"]["Phone"] == [] and any(i["name"] == "detail-" + office for i in parts["history"])


def test_the_lists_name_the_stand_in_primary_between_the_day_and_the_check(clock, monkeypatch):
    crm = form.seeded()
    _switch(monkeypatch, crm)
    mobile = eng.entry_id(crm, kind=cd.KIND_PHONE, value="+12165550112")
    run(cd.end(crm, crm, "rosa", mobile, end_date=TOMORROW, member_dates=True, settings=On()))
    phones = next(x for x in run(lists.contact_lists(crm, crm, "rosa"))["lists"] if x["kind"] == "Phone")
    assert [(r["value"], r["primary"]) for r in phones["current"]] == [
        ("+12165550112", True), ("+12165550140", False)]
    clock(TOMORROW)
    phones = next(x for x in run(lists.contact_lists(crm, crm, "rosa"))["lists"] if x["kind"] == "Phone")
    assert [(r["value"], r["primary"]) for r in phones["current"]] == [("+12165550140", True)]


def test_a_sign_in_takes_the_primary_current_phone_through_a_planned_end(clock):
    from users import contact_link

    crm = form.seeded()
    mobile = eng.entry_id(crm, kind=cd.KIND_PHONE, value="+12165550112")
    run(cd.end(crm, crm, "rosa", mobile, end_date=TOMORROW, member_dates=True, settings=On()))
    stale = {"rosa": {"id": "rosa", "phoneNumber": "+10000000000"}}
    get = lambda: run(contact_link._primary_phones(crm, copy.deepcopy(stale)))["rosa"]["phoneNumber"]  # noqa: E731
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(cd, "on", lambda settings=None: True)
        assert get() == "+12165550112"                  # ends tomorrow: still the primary
        clock(TOMORROW)
        assert get() == "+12165550140"                  # ends today: the one the check will choose


def test_a_companys_people_and_the_analytics_count_follow_a_planned_end(clock, monkeypatch):
    from analytics import records

    crm = screens.seeded()
    _switch(monkeypatch, crm)
    chamber = eng.entry_id(crm, kind=cd.KIND_COMPANY, contactId="rosa", companyId="chamber")
    run(cd.end(crm, crm, "rosa", chamber, end_date=TOMORROW, member_dates=True, settings=On()))
    people = run(lists.company_contacts(crm, crm, "chamber"))
    assert [p["name"] for p in people["current"]] == ["Rosa Rivera"] and people["former"] == []
    ctx = SimpleNamespace(espo=crm, record_id="chamber")
    assert [p["id"] for p in run(records._company_people(ctx, "chamber"))] == ["rosa"]
    clock(TOMORROW)
    people = run(lists.company_contacts(crm, crm, "chamber"))
    assert people["current"] == [] and [(p["name"], p["endDate"]) for p in people["former"]] == [
        ("Rosa Rivera", TOMORROW)]
    assert run(records._company_people(ctx, "chamber")) == []


# =====================================================================================
# A record's contacts
# =====================================================================================

@pytest.mark.parametrize("cfg", [MENTOR, PARTNER, SPONSOR], ids=lambda c: c.slug)
def test_a_record_contact_with_a_planned_end_is_active_until_the_day(clock, monkeypatch, cfg):
    crm = rc.seeded()
    _switch(monkeypatch, crm)
    record_id = rc.RECORD[cfg.parent_entity]
    done = run(cd.end_on_record(crm, cfg.parent_entity, record_id, "luis", end_date=TOMORROW,
                                member_dates=True, settings=On()))
    assert done == {"fields": {"Contact on this record": {"from": "Active", "to": f"Active until {TOMORROW}"},
                               "End date": {"from": None, "to": TOMORROW}},
                    "endDate": TOMORROW, "planned": "set"}
    entry = crm.record_entries("luis", cfg.parent_entity, record_id)[0]
    assert (entry["endDate"], entry["note"]) == (TOMORROW, cd.PLANNED_NOTE)
    view = run(details.build_details(cfg, crm, record_id, "u-joe"))
    assert [(c["name"], c["recordPlannedEnd"]) for c in view["contacts"]] == [
        ("Rosa Rivera", ""), ("Luis Rivera", TOMORROW)]
    assert [c["name"] for c in view["formerContacts"]] == ["Dana Whitfield"]
    # Still offered by the composer and as an attendee; still a contact of the record.
    assert [r["name"] for r in run(service.record_contacts(cfg, crm, record_id))] == ["Rosa Rivera", "Luis Rivera"]
    assert run(cd.former_on_record(cfg.parent_entity, record_id, system=crm, settings=On())) == {"dana"}
    assert "luis" not in run(gcal._former_contact_ids(cfg, crm, {"id": "s-1"}, record_id))
    assert [r["recordId"] for r in run(cd.contact_records(crm, "luis", settings=On()))
            if r["recordType"] == cfg.parent_entity] == [record_id]

    clock(TOMORROW)                                     # the day: a former contact, with nothing written
    writes = len(crm.writes())
    view = run(details.build_details(cfg, crm, record_id, "u-joe"))
    assert [c["name"] for c in view["contacts"]] == ["Rosa Rivera"]
    assert [(c["name"], c["recordEndDate"]) for c in view["formerContacts"]] == [
        ("Luis Rivera", TOMORROW), ("Dana Whitfield", "2025-06-30")]
    assert [r["name"] for r in run(service.record_contacts(cfg, crm, record_id))] == ["Rosa Rivera"]
    assert run(cd.former_on_record(cfg.parent_entity, record_id, system=crm, settings=On())) == {"dana", "luis"}
    assert "luis" in run(gcal._former_contact_ids(cfg, crm, {"id": "s-1"}, record_id))
    assert len(crm.writes()) == writes
    assert "luis" in crm.links[(cfg.parent_entity, record_id, cfg.parent_contacts_link)]      # never unlinked


def test_a_record_contact_with_a_planned_end_is_surveyed_and_sent_an_evaluation_until_the_day(clock, monkeypatch):
    from evaluation import sending as evaluation_sending
    from feedback import flow, sending

    crm = rc.seeded()
    _switch(monkeypatch, crm)
    crm.records["CEngagement"]["e1"]["engagementClientId"] = "cp1"
    crm.put("CClientProfile", {"id": "cp1", "name": "Riverside Bakery", "linkedCompanyName": "Riverside Bakery LLC"})
    settings = SimpleNamespace(mentor_email_domain="chapter.example")
    run(cd.end_on_record(crm, "CEngagement", "e1", "rosa", end_date=TOMORROW, member_dates=True))
    _eng, who = run(sending.engagement_recipient(crm, "e1", settings))
    assert who["email"] == "rosa@bakery.example"                              # the primary, still active
    assert [p["email"] for p in run(flow.engagement_people(crm, "e1"))[1]] == [
        "rosa@bakery.example", "luis@bakery.example"]
    assert run(evaluation_sending.engagement_context(crm, "e1"))["contactId"] == "rosa"
    clock(TOMORROW)
    _eng, who = run(sending.engagement_recipient(crm, "e1", settings))
    assert who["email"] == "luis@bakery.example"
    assert [p["email"] for p in run(flow.engagement_people(crm, "e1"))[1]] == ["luis@bakery.example"]
    with pytest.raises(evaluation_sending.SendError, match="is now a former contact"):
        run(evaluation_sending.engagement_context(crm, "e1"))


def test_end_on_a_record_again_changes_the_day_and_an_empty_date_removes_it():
    crm = rc.seeded()
    run(cd.end_on_record(crm, "CPartnerProfile", "p1", "luis", end_date=LATER, member_dates=True, settings=On()))
    moved = run(cd.end_on_record(crm, "CPartnerProfile", "p1", "luis", end_date=TOMORROW, member_dates=True,
                                 settings=On()))
    assert moved["fields"] == {
        "Contact on this record": {"from": f"Active until {LATER}", "to": f"Active until {TOMORROW}"},
        "End date": {"from": LATER, "to": TOMORROW}}
    removed = run(cd.end_on_record(crm, "CPartnerProfile", "p1", "luis", cancel_planned=True, settings=On()))
    assert removed == {"fields": {"Contact on this record": {"from": f"Active until {TOMORROW}", "to": "Active"},
                                  "End date": {"from": TOMORROW, "to": None}},
                       "endDate": "", "planned": "removed"}
    entry = crm.record_entries("luis", "CPartnerProfile", "p1")[0]
    assert not entry.get("endDate") and not entry.get("note")
    assert len(crm.record_entries("luis", "CPartnerProfile", "p1")) == 1
    # A planned end before the start date is refused, as any end date is.
    with pytest.raises(cd.ContactDetailDateError, match=cd.END_BEFORE_START):
        run(cd.end_on_record(crm, "CPartnerProfile", "p1", "luis", end_date="2026-08-01", member_dates=True,
                             settings=On()))
    # A contact with no entry yet gets one that is still current until the day.
    crm.put("Contact", cdcrm.contact("Nia New", id="nia"))
    crm.link("CPartnerProfile", "p1", "contacts", "nia")
    run(cd.end_on_record(crm, "CPartnerProfile", "p1", "nia", end_date=TOMORROW, member_dates=True, settings=On()))
    assert run(cd.record_standings(crm, "CPartnerProfile", "p1", settings=On()))["nia"]["active"] is True


def test_the_check_says_when_a_record_contacts_planned_end_has_come(clock):
    crm = rc.seeded()
    run(cd.end_on_record(crm, "CPartnerProfile", "p1", "luis", end_date=TOMORROW, member_dates=True, settings=On()))
    plan = lambda day: check.plan_record(                                                 # noqa: E731
        "CPartnerProfile", {"id": "p1", "name": "Riverside Bakery"},
        [{"id": i, "name": i} for i in ("rosa", "luis", "dana")],
        run(cd.list_entries(crm, cd._record_where("CPartnerProfile", "p1"))), today=day)
    assert plan(TODAY) == []
    clock(TOMORROW)
    ops = plan(TOMORROW)
    assert [(o.action, o.kind, o.contact_id, o.payload) for o in ops] == [
        (check.PLANNED, cd.KIND_RECORD, "luis", {"note": None, "isPrimary": False})]
    assert ops[0].words(True) == (
        f"planned end reached for Record contact Riverside Bakery, a former contact from {TOMORROW}")


# =====================================================================================
# Mail: the scope, the send guard, the composer
# =====================================================================================

def _plan_row(crm, **match):
    """Give a seeded entry a planned end, as the engine stores one."""
    row = crm.entries(**{k: v for k, v in match.items() if k != "day"})[0]
    row.update(endDate=match["day"], note=cd.PLANNED_NOTE)


async def test_mail_is_filed_for_a_record_contact_until_the_day_and_by_its_date_after(clock):
    crm = mail.seeded()
    _plan_row(crm, contactId="claire", kind=cd.KIND_RECORD, day=TOMORROW)
    p1 = mail._record(await comms_crm.build_scopes(crm, mail.CfgOn()), "P1")
    assert "claire" in p1.contact_ids and {mail.PRIMARY, mail.SECOND} <= p1.addresses
    assert mail.PRIMARY not in p1.former                               # active: no date test
    clock(TOMORROW)
    comms_crm.reset_address_cache()
    scopes.reset()
    scope = (await comms_crm.build_scopes(crm, mail.CfgOn()))[0]
    p1 = mail._record([scope], "P1")
    assert "claire" not in p1.contact_ids and mail.PRIMARY not in p1.addresses
    assert p1.former[mail.PRIMARY] == (TOMORROW, "claire")
    assert [r.id for r in scope.records_for({mail.PRIMARY}, f"{TOMORROW} 23:59:59")] == ["P1"]
    assert scope.records_for({mail.PRIMARY}, "2026-12-17 00:00:01") == []


async def test_an_address_with_a_planned_end_is_written_to_until_the_day_and_refused_from_it(clock, monkeypatch):
    crm = mail.seeded()
    mail._web(monkeypatch, crm)
    _plan_row(crm, contactId="claire", kind=cd.KIND_EMAIL, value=mail.SECOND, day=TOMORROW)
    rows = [{"id": "claire", "name": "Claire Dorsett", "emailAddress": mail.PRIMARY}]
    await comms_service.offer_addresses(crm, rows)
    assert [e["address"] for e in rows[0]["emails"]] == [mail.PRIMARY, mail.SECOND]
    gmail, _result = await mail._send(crm, [mail.SECOND])
    assert len(gmail.sent) == 1
    p1 = mail._record(await comms_crm.build_scopes(crm, mail.CfgBoth()), "P1")
    assert mail.SECOND in p1.addresses

    clock(TOMORROW)             # ended from today; the built-in list still holds it until the check runs
    assert mail.SECOND in [r["emailAddress"] for r in crm.records["Contact"]["claire"]["emailAddressData"]]
    rows = [{"id": "claire", "name": "Claire Dorsett", "emailAddress": mail.PRIMARY}]
    await comms_service.offer_addresses(crm, rows)
    assert "emails" not in rows[0]                                     # the primary alone: never the ended one
    gmail = mail.SendGmail()
    with pytest.raises(comms_service.CommsError) as refused:
        await comms_service.send_message(
            settings=None, api_client=crm, store=MemoryCommsStore(), gmail=gmail, cfg=mail.PARTNER_CFG,
            parent_id="P1", user=mail.USER, to=[mail.SECOND], subject="Hello", body_html="<p>Hello</p>")
    assert str(refused.value).startswith(f"{mail.SECOND} is an ended email address of Claire Dorsett.")
    assert gmail.sent == []
    # Mail from it is still filed: an ended address identifies its contact for good (CD4).
    comms_crm.reset_address_cache()
    scopes.reset()
    p1 = mail._record(await comms_crm.build_scopes(crm, mail.CfgBoth()), "P1")
    assert mail.SECOND in p1.addresses and "claire" in p1.contact_ids


async def test_a_primary_address_whose_planned_end_has_come_is_not_offered(clock, monkeypatch):
    crm = mail.seeded()
    mail._web(monkeypatch, crm)
    _plan_row(crm, contactId="claire", kind=cd.KIND_EMAIL, value=mail.PRIMARY, day=TOMORROW)
    clock(TOMORROW)
    rows = [{"id": "claire", "name": "Claire Dorsett", "emailAddress": mail.PRIMARY}]
    await comms_service.offer_addresses(crm, rows)
    assert [e["address"] for e in rows[0]["emails"]] == [mail.SECOND]
    mailed = comms_crm.contact_mail("CPartnerProfile", "P1", "claire", {mail.PRIMARY, mail.SECOND},
                                    (await comms_crm.mail_entries(crm, ["claire"]))["claire"])
    assert mail.PRIMARY not in mailed.current and mail.PRIMARY in mailed.ended and mail.SECOND in mailed.current


# =====================================================================================
# The endpoints: Client, Partner and Funder Management alike
# =====================================================================================

def _world(monkeypatch, crm, user):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    w = SimpleNamespace(crm=crm, user=user, logged=[])
    _switch(monkeypatch, crm)
    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: w.user)
    monkeypatch.setattr("sessions.router.client_for", lambda settings, u: w.crm)
    monkeypatch.setattr("core.espo.DryRunEspoClient", lambda *a, **kw: w.crm)

    async def log_action(**kw):
        w.logged.append(kw)
        return True

    monkeypatch.setattr(action_log, "log_action", log_action)
    return w


@pytest.fixture
def form_world(monkeypatch):
    w = _world(monkeypatch, form.seeded(), form.MEMBER)
    with TestClient(create_app([info_request.SPEC])) as client:
        w.http = client
        yield w


@pytest.fixture
def record_world(monkeypatch):
    w = _world(monkeypatch, rc.seeded(), rc.MEMBER)
    with TestClient(create_app([info_request.SPEC])) as client:
        w.http = client
        yield w


@pytest.mark.parametrize("slug", form.SLUGS)
def test_the_end_endpoint_takes_a_planned_end_changes_it_and_removes_it(form_world, slug):
    w = form_world
    base = f"/{slug}/api/contacts/rosa/details"
    office = form._id(w.http.get(base).json(), "Phone", "0140")
    r = w.http.post(f"{base}/{office}/end", json={"endDate": LATER})
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["planned"], body["plannedEnd"]) == ("set", LATER)
    phones = next(x for x in body["lists"] if x["kind"] == "Phone")
    assert next(x for x in phones["current"] if x["id"] == office)["endDate"] == LATER
    assert len(w.crm.records["Contact"]["rosa"]["phoneNumberData"]) == 2          # still in use
    logged = w.logged[-1]
    assert logged["action"] == "Contact Detail Ended"
    assert logged["summary"] == f"Set a phone number of Rosa Rivera to end on {LATER}."
    assert logged["details"]["fields"]["End date"] == {"from": None, "to": LATER}
    assert logged["details"]["fields"]["Phone"]["to"].endswith(f"ends {LATER}")
    # Correct says where a planned end is changed.
    r = w.http.put(f"{base}/{office}", json={"value": "+12165550140", "endDate": TOMORROW})
    assert (r.status_code, r.json()["detail"]) == (400, cd.STILL_CURRENT_PLANNED)
    # End again: another day.
    r = w.http.post(f"{base}/{office}/end", json={"endDate": TOMORROW})
    assert r.status_code == 200 and w.logged[-1]["details"]["fields"]["End date"] == {"from": LATER, "to": TOMORROW}
    # The date sent empty removes it.
    r = w.http.post(f"{base}/{office}/end", json={"endDate": ""})
    assert r.status_code == 200 and r.json()["planned"] == "removed"
    assert w.logged[-1]["summary"] == "Removed the planned end date of a phone number of Rosa Rivera."
    assert w.logged[-1]["details"]["fields"]["End date"] == {"from": TOMORROW, "to": None}
    assert not w.crm.records[cd.ENTITY][office].get("endDate")


@pytest.mark.parametrize("slug", form.SLUGS)
def test_a_start_date_and_a_replace_date_after_today_are_refused_by_the_server(form_world, slug):
    w = form_world
    base = f"/{slug}/api/contacts/rosa/details"
    office = form._id(w.http.get(base).json(), "Phone", "0140")
    w.crm.calls.clear()
    for r, words in (
        (w.http.post(base, json={"kind": "Email", "value": "a@b.example", "startDate": TOMORROW}),
         "The start date cannot be after today."),
        (w.http.post(f"{base}/{office}/replace", json={"value": "216-555-0155", "startDate": TOMORROW}),
         "The start date cannot be after today."),
        (w.http.post(f"{base}/{office}/replace", json={"value": "216-555-0155", "endDate": TOMORROW}),
         "The end date cannot be after today."),
    ):
        assert (r.status_code, r.json()["detail"]) == (400, words)
    assert not w.logged and not [c for c in w.crm.calls if c[0] in ("create", "update", "delete")]


@pytest.mark.parametrize("slug", rc.SLUGS)
def test_end_on_this_record_takes_a_planned_end_and_leaves_the_primary_contact(record_world, slug):
    w = record_world
    cfg, record_id, base = rc._base(slug)
    primary_before = w.crm.records[cfg.parent_entity][record_id][rc.PRIMARY_FIELD[cfg.parent_entity]]
    r = w.http.post(f"{base}/rosa/end", json={"endDate": LATER})      # the primary contact; nobody is named
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["endDate"], body["planned"], body["primaryKept"]) == (LATER, "set", True)
    assert w.crm.records[cfg.parent_entity][record_id][rc.PRIMARY_FIELD[cfg.parent_entity]] == primary_before
    assert w.logged[-1]["action"] == "Record Contact Ended"
    assert w.logged[-1]["summary"] == f"Rosa Rivera is set to become a former contact on {LATER}."
    assert w.logged[-1]["details"]["fields"]["Contact on this record"] == {
        "from": "Active", "to": f"Active until {LATER}"}
    view = run(details.build_details(cfg, w.crm, record_id, "u-joe"))
    rosa = next(c for c in view["contacts"] if c["name"] == "Rosa Rivera")
    assert rosa["recordPlannedEnd"] == LATER
    assert "Rosa Rivera" not in [c["name"] for c in view["formerContacts"]]
    # The date sent empty removes the planned end; the person stays an active contact.
    r = w.http.post(f"{base}/rosa/end", json={"endDate": ""})
    assert r.status_code == 200 and r.json()["planned"] == "removed"
    assert w.logged[-1]["summary"] == "Rosa Rivera stays an active contact: the planned end date was removed."
    assert not w.crm.record_entries("rosa", cfg.parent_entity, record_id)[0].get("endDate")
    # A start date after today is still refused.
    r = w.http.post(f"{base}/dana/start", json={"startDate": TOMORROW})
    assert (r.status_code, r.json()["detail"]) == (400, "The start date cannot be after today.")


@pytest.mark.parametrize("slug", rc.SLUGS)
def test_ending_a_company_with_a_planned_end_plans_the_end_on_its_ticked_records(record_world, slug):
    w = record_world
    cfg = rc.CFG[slug]
    key = f"{cfg.parent_entity}:{rc.RECORD[cfg.parent_entity]}"
    r = w.http.post(f"/{slug}/api/contacts/rosa/details/co-bake/end", json={"endDate": LATER, "endRecords": [key]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["planned"] == "set"
    assert [(d["recordType"], d["endDate"]) for d in body["recordsEnded"]] == [(cfg.parent_entity, LATER)]
    entry = w.crm.record_entries("rosa", cfg.parent_entity, rc.RECORD[cfg.parent_entity])[0]
    assert (entry["endDate"], entry["note"]) == (LATER, cd.PLANNED_NOTE)
    assert run(cd.record_standings(w.crm, cfg.parent_entity, rc.RECORD[cfg.parent_entity],
                                   settings=On()))["rosa"]["active"] is True
    by = {(x["parent_type"], x["action"]): x for x in w.logged}
    assert by[(cfg.parent_entity, "Record Contact Ended")]["summary"] == (
        f"Rosa Rivera is set to become a former contact on {LATER}.")
    assert by[("Contact", "Contact Detail Ended")]["summary"] == f"Set a company of Rosa Rivera to end on {LATER}."
    # The company is still the contact's company until the day.
    assert w.crm.records["Contact"]["rosa"]["accountId"] == "bake"
    assert w.crm.records["Contact"]["rosa"]["accountsColumns"]["bake"]["isInactive"] is False


def test_the_other_screens_take_a_planned_end_through_the_same_action(monkeypatch):
    """The Workspace Directories, Mentor Administration and My Profile call
    ``contact_detail_lists.act``, as Client, Partner and Funder Management do."""
    crm = form.seeded()
    _switch(monkeypatch, crm)
    office = eng.entry_id(crm, kind=cd.KIND_PHONE, value="+12165550140")
    out = run(lists.act(crm, crm, crm, "rosa", "end", entry_id=office, body={"endDate": LATER},
                        kinds=lists.OWN_KINDS))
    assert (out["planned"], out["plannedEnd"]) == ("set", LATER)
    word, summary, logged = lists.log_details("end", out)
    assert (word, summary) == ("Contact Detail Ended", f"Set a phone number of Rosa Rivera to end on {LATER}.")
    assert logged["fields"]["End date"] == {"from": None, "to": LATER}


# =====================================================================================
# The page
# =====================================================================================

def test_the_page_accepts_a_later_end_date_on_end_only_and_reads_ends():
    code = form._code(PIECE)
    part = code[code.index("function datesPart(action, row, data)"):code.index("function mount(host, opts)")]
    # End's end date is never asked whether it is after today; Replace's is.
    assert 'else eText = action === "end" ? "" : afterToday(e, today, "end");' in part
    assert "sText = afterToday(s, today, \"start\");" in part
    record = code[code.index("function recordContact(o)"):code.index("root.CBMContactDetails = {")]
    assert 'else if (!ending) bad = afterToday(v, today, "start");' in record
    assert code.count("afterToday(") == 4                  # its definition, two in datesPart, one start date
    # A planned end reads "Ends" among the current entries.
    assert 'else if (row.endDate) dates.appendChild(fact("Ends", fmtDate(row.endDate)));' in code
    # The pop-up says what a later date does, changes one already set and removes it.
    for said in ("A later day plans the end: it stays in use until that day.",
                 "Change the day, or empty the box to remove the planned end date.",
                 " is set to end on ", "Change the planned end", "Save end date",
                 "Until that day it stays the primary ",
                 " is set to stop being a contact of ", " stays an active contact until that day."):
        assert said in code, said
    # Never a disabled button, never a browser dialog (UI-8, UI-10).
    for banned in ("disabled", "confirm(", "alert(", "prompt("):
        assert banned not in code
    # Client, Partner and Funder Management's table shows the day, in the member's date format.
    app = (ROOT / "sessions/frontend/app.js").read_text()
    assert 'ends.textContent = "Ends " + recordDate(sec.recordPlannedEnd);' in app
    assert 'plannedEnd: ending ? (sec.recordPlannedEnd || "") : "",' in app


def test_the_refusals_read_the_same_on_the_page_and_on_the_server():
    assert (cd.START_AFTER_TODAY, cd.END_AFTER_TODAY, cd.END_BEFORE_START) == (
        "The start date cannot be after today.", "The end date cannot be after today.",
        "The end date cannot be before the start date.")
    assert '"The " + which + " date cannot be after today."' in PIECE
    assert 'var END_BEFORE_START = "The end date cannot be before the start date.";' in PIECE
