"""Contact details with a history: the engine, the nightly check and the
conversion (#136, task 3; ``prds/136-contact-details-plan.md``).

Behind ``CONTACT_DETAILS`` (off by default) and the ``CContactDetail`` record
type (feature-detected). Everything runs against the in-memory CRM of
``scripts/dev/contact_details_crm.py``: no live system is touched.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "dev"))

from contact_details_crm import Crm, contact  # noqa: E402

from core import action_log  # noqa: E402
from core import contact_details as cd  # noqa: E402
from core import contact_details_check as check  # noqa: E402
from core.config import get_settings  # noqa: E402
from core.settings_registry import SETTINGS  # noqa: E402

SWITCH = "CONTACT_DETAILS"
TODAY = "2026-12-15"


class On:                       # the settings of one pass, switch on
    contact_details = True
    espo_dry_run = False
    espo_api_key = "key"
    database_url = ""
    app_encryption_key = ""


class Off(On):
    contact_details = False


@pytest.fixture(autouse=True)
def _clear(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)          # no local .env
    monkeypatch.delenv(SWITCH, raising=False)
    get_settings.cache_clear()
    check._memory_state.clear()
    monkeypatch.setattr(cd, "today_iso", lambda: TODAY)
    yield
    get_settings.cache_clear()
    check._memory_state.clear()


def run(coro):
    return asyncio.run(coro)


def crm_with_claire() -> tuple[Crm, str]:
    crm = Crm()
    crm.put("Account", {"id": "acme", "name": "Acme"})
    crm.put("Account", {"id": "case", "name": "Case University"})
    claire = crm.put("Contact", contact(
        "Claire Dorsett", id="claire",
        emails=("claire.dorsett@case.example", "ced109@case.example"),
        phones=(("+12165550100", "Office"),),
        address={"Street": "1 Main St", "City": "Cleveland", "State": "OH", "PostalCode": "44106"},
        companies=(("case", "Director", False),)))
    return crm, claire["id"]


def convert(crm: Crm, apply: bool = True) -> check.Report:
    return run(check.run(crm, mode=check.MODE_CONVERT, apply=apply, today=TODAY))


def nightly(crm: Crm, apply: bool = True, since=None, today: str = TODAY) -> check.Report:
    return run(check.run(crm, mode=check.MODE_CHECK, apply=apply, since=since, today=today))


def current(crm: Crm, kind: str, contact_id: str = "claire") -> list[dict]:
    return [e for e in crm.entries(kind=kind, contactId=contact_id) if not e.get("endDate")]


# --- the setting and feature detection ---------------------------------------------------

def test_the_switch_is_off_by_default_registered_for_both_components_and_placed():
    from core import settings_areas

    assert get_settings().contact_details is False
    assert cd.on() is False
    spec = next(s for s in SETTINGS if s.key == "contact_details")
    assert spec.kind == "bool" and spec.component == "both"
    fixture = json.loads((ROOT / "tests/fixtures/setup_payload_before_integrations.json").read_text())
    rows = [s for g in fixture["groups"] for s in g["settings"] if s["key"] == "contact_details"]
    assert len(rows) == 1 and rows[0]["component"] == "both" and rows[0]["help"] == spec.help
    assert "contact_details" in Path(settings_areas.__file__).read_text()


def test_the_switch_follows_the_settings_object_it_is_given(monkeypatch):
    assert cd.on(On()) is True
    assert cd.on(Off()) is False
    assert cd.on(object()) is False         # an older settings object: off
    monkeypatch.setenv(SWITCH, "true")
    get_settings.cache_clear()
    assert cd.on() is True


def test_the_record_type_is_feature_detected_and_fails_closed():
    assert run(cd.available(Crm())) is True
    assert run(cd.available(Crm(record_type=False))) is False

    class Broken:
        async def metadata(self, key):
            raise RuntimeError("no answer")

    assert run(cd.available(Broken())) is False
    assert run(cd.active(Crm(), On())) is True
    assert run(cd.active(Crm(), Off())) is False
    assert run(cd.active(Crm(record_type=False), On())) is False
    assert run(cd.active(None, On())) is False


# --- off, or no record type: the built-in fields alone ----------------------------------

@pytest.mark.parametrize("settings,record_type", [(Off(), True), (On(), False)])
def test_without_the_engine_a_read_comes_from_the_built_in_fields(settings, record_type):
    crm, claire = crm_with_claire()
    crm.record_type = record_type
    got = run(cd.read(crm, crm, claire, settings))
    assert got["source"] == "builtin"
    assert [(e["kind"], cd.describe(e), e["primary"]) for e in got["entries"]] == [
        ("Email", "claire.dorsett@case.example", True),
        ("Email", "ced109@case.example", False),
        ("Phone", "+12165550100 (Office)", True),
        ("Postal address", "1 Main St, Cleveland, OH, 44106", True),
        ("Company", "Case University, Director", True),
    ]
    assert crm.count("list", cd.ENTITY) == 0          # Contact Detail is never asked


@pytest.mark.parametrize("settings,record_type", [(Off(), True), (On(), False)])
def test_without_the_engine_the_lookup_and_a_records_contacts_work_as_before(settings, record_type):
    crm, claire = crm_with_claire()
    crm.record_type = record_type
    crm.put("CPartnerProfile", {"id": "p1", "name": "think[box]"})
    crm.link("CPartnerProfile", "p1", "contacts", claire)
    found = run(cd.find_contact(crm, crm, email="CED109@case.example", settings=settings))
    assert found["id"] == claire
    rows = run(cd.record_contacts(crm, crm, "CPartnerProfile", "p1", settings=settings))
    assert [(r["id"], r["active"]) for r in rows] == [(claire, True)]
    assert crm.count("list", cd.ENTITY) == 0


@pytest.mark.parametrize("settings,record_type", [(Off(), True), (On(), False)])
def test_without_the_engine_an_action_refuses_in_words_and_writes_nothing(settings, record_type):
    crm, claire = crm_with_claire()
    crm.record_type = record_type
    with pytest.raises(cd.ContactDetailsUnavailable) as exc:
        run(cd.add(crm, crm, claire, cd.KIND_EMAIL, value="new@case.example", settings=settings))
    assert "history" in str(exc.value)
    assert crm.count("update") == 0 and crm.count("create") == 0


def test_off_the_check_does_not_run_and_the_operation_says_why():
    crm, _ = crm_with_claire()
    assert run(check.run_nightly(Off(), system=crm)) is None
    assert crm.calls == []
    with pytest.raises(RuntimeError) as exc:
        run(check.job_dry_run(Off()))
    assert "switched off" in str(exc.value)


def test_on_without_the_record_type_the_nightly_pass_does_nothing():
    crm, _ = crm_with_claire()
    crm.record_type = False
    assert run(check.run_nightly(On(), system=crm)) is None
    assert crm.count("create") == 0 and crm.count("list") == 0


# --- the conversion --------------------------------------------------------------------------

def test_the_conversion_makes_one_entry_for_every_value_with_the_start_date_not_known():
    crm, claire = crm_with_claire()
    report = convert(crm)
    made = crm.entries(contactId=claire)
    assert sorted((e["kind"], e.get("value") or e.get("companyId") or e.get("postalAddressStreet"),
                   e["isPrimary"]) for e in made) == [
        ("Company", "case", True),
        ("Email", "ced109@case.example", False),
        ("Email", "claire.dorsett@case.example", True),
        ("Phone", "+12165550100", True),
        ("Postal address", "1 Main St", True),
    ]
    assert all("startDate" not in e and "endDate" not in e for e in made)
    assert next(e for e in made if e["kind"] == "Phone")["label"] == "Office"
    assert next(e for e in made if e["kind"] == "Company")["title"] == "Director"
    assert report.started == 5 and report.ended == 0 and not report.errors
    assert report.builtin == {"Email": 2, "Phone": 1, "Postal address": 1, "Company": 1}


def test_the_conversion_changes_no_contact_and_a_second_run_creates_nothing():
    crm, claire = crm_with_claire()
    crm.put("CEngagement", {"id": "e1", "name": "Riverside Bakery"})
    crm.link("CEngagement", "e1", "engagementContacts", claire)
    before = json.dumps(crm.records["Contact"], sort_keys=True)
    first = convert(crm)
    assert first.started == 6
    creates = crm.count("create")
    second = convert(crm)
    assert second.started == 0 and second.ops == [] and crm.count("create") == creates
    assert "nothing differs" in second.summary()
    # Contact Detail is the only record type ever written.
    assert {c[1] for c in crm.calls if c[0] in ("create", "update", "delete")} == {cd.ENTITY}
    assert json.dumps(crm.records["Contact"], sort_keys=True) == before


def test_a_dry_run_writes_nothing_and_plans_what_the_apply_then_does():
    crm, _ = crm_with_claire()
    plan = convert(crm, apply=False)
    assert plan.started == 5 and crm.count("create") == 0
    assert "would start Email ced109@case.example" in plan.text()
    done = convert(crm)
    assert done.started == plan.started
    assert "started Email ced109@case.example" in done.text()


def test_an_inactive_company_link_converts_to_an_ended_entry_dated_today():
    crm = Crm()
    crm.put("Account", {"id": "old", "name": "Old Co"})
    crm.put("Account", {"id": "new", "name": "New Co"})
    crm.put("Contact", contact("Sam Lee", id="sam",
                               companies=(("old", "Clerk", True), ("new", "Manager", False))))
    convert(crm)
    old = crm.entries(contactId="sam", companyId="old")[0]
    new = crm.entries(contactId="sam", companyId="new")[0]
    assert old["endDate"] == TODAY and old["note"] == cd.END_UNKNOWN_NOTE and old["isPrimary"] is False
    assert "startDate" not in old
    assert "endDate" not in new and new["isPrimary"] is True
    assert convert(crm).ops == []            # and the ended entry is not made twice


def test_the_conversion_only_creates_what_a_check_would_end_is_counted_and_left():
    crm, claire = crm_with_claire()
    convert(crm)
    # The address leaves the CRM, and a new one arrives, before a second conversion.
    crm.records["Contact"][claire]["emailAddressData"] = [
        {"emailAddress": "claire.dorsett@case.example", "primary": True},
        {"emailAddress": "claire@new.example", "primary": False}]
    report = convert(crm)
    assert report.started == 1 and report.ended == 0 and report.left == 1
    assert len(current(crm, "Email")) == 3   # nothing was ended by the conversion
    assert crm.count("update", cd.ENTITY) == 0


def test_page_sizes_never_exceed_200_with_more_contacts_than_a_page():
    crm = Crm()                              # this CRM refuses a page over 200, as the real one does
    for n in range(450):
        crm.put("Contact", contact(f"Person {n:03d}", emails=(f"p{n}@x.example",)))
    report = convert(crm)
    assert report.contacts == 450 and report.started == 450 and not report.errors
    sizes = [c[2] for c in crm.calls if c[0] == "list"]
    assert sizes and max(sizes) <= 200
    assert cd.PAGE <= 200 and cd.ID_BATCH <= 200
    # One list read of entries per batch of contacts, never one per contact.
    assert crm.count("list", cd.ENTITY) < 20
    assert convert(crm).started == 0


# --- the nightly check ------------------------------------------------------------------------

def test_the_check_adopts_a_value_added_in_the_crm_and_ends_one_removed_there():
    crm, claire = crm_with_claire()
    convert(crm)
    # In the CRM directly: the sending address is replaced by a new one (CD8).
    crm.records["Contact"][claire]["emailAddressData"] = [
        {"emailAddress": "claire.dorsett@case.example", "primary": True},
        {"emailAddress": "claire@new.example", "primary": False}]
    report = nightly(crm)
    assert report.started == 1 and report.ended == 1
    old = crm.entries(contactId=claire, value="ced109@case.example")[0]
    new = crm.entries(contactId=claire, value="claire@new.example")[0]
    assert old["endDate"] == TODAY                       # ended, never deleted
    assert new["startDate"] == TODAY and "endDate" not in new
    assert report.lines() == [
        "Claire Dorsett: ended Email ced109@case.example; started Email claire@new.example"]
    assert "Claire Dorsett" in report.summary()
    assert nightly(crm).ops == []                         # and it converges


def test_the_check_compares_as_a_reader_would():
    crm, claire = crm_with_claire()
    convert(crm)
    rec = crm.records["Contact"][claire]
    # The same facts, written differently: case, spaces, a phone's punctuation,
    # an empty string where the entry holds nothing.
    rec["emailAddress"] = "Claire.Dorsett@CASE.example "
    rec["emailAddressData"][0]["emailAddress"] = " Claire.Dorsett@CASE.example"
    rec["phoneNumber"] = "(216) 555-0100"
    rec["phoneNumberData"][0]["phoneNumber"] = "(216) 555-0100"
    rec["addressStreet"] = "1  main st\r\n"
    rec["addressCountry"] = ""
    rec["accountsColumns"]["case"]["role"] = "Director "
    assert nightly(crm, apply=False).ops == []


def test_the_primary_marks_follow_the_built_in_fields():
    crm, claire = crm_with_claire()
    convert(crm)
    rec = crm.records["Contact"][claire]
    rec["emailAddress"] = "ced109@case.example"
    for row in rec["emailAddressData"]:
        row["primary"] = row["emailAddress"] == "ced109@case.example"
    report = nightly(crm)
    assert report.started == 0 and report.ended == 0 and report.remarked == 2
    assert [e["value"] for e in current(crm, "Email") if e["isPrimary"]] == ["ced109@case.example"]


def test_a_changed_postal_address_is_a_replace_and_a_cleared_one_is_ended():
    crm, claire = crm_with_claire()
    convert(crm)
    crm.records["Contact"][claire]["addressStreet"] = "9 Oak Ave"
    report = nightly(crm)
    assert report.started == 1 and report.ended == 1
    assert [e["postalAddressStreet"] for e in current(crm, "Postal address")] == ["9 Oak Ave"]
    for part in cd.ADDRESS_PARTS:
        crm.records["Contact"][claire]["address" + part] = None
    report = nightly(crm, today="2026-12-16")
    assert report.ended == 1 and current(crm, "Postal address") == []
    assert len(crm.entries(kind="Postal address", contactId=claire)) == 2      # both kept, ended


def test_a_company_marked_inactive_ends_its_entry_and_a_new_company_starts_one():
    crm, claire = crm_with_claire()
    convert(crm)
    rec = crm.records["Contact"][claire]
    rec["accountsIds"] = ["case", "acme"]
    rec["accountsColumns"] = {"case": {"role": "Director", "isInactive": True},
                              "acme": {"role": "Advisor", "isInactive": False}}
    rec["accountId"] = "acme"
    report = nightly(crm)
    assert report.started == 1 and report.ended == 1
    assert [(e["companyId"], e["title"], e["isPrimary"]) for e in current(crm, "Company")] == [
        ("acme", "Advisor", True)]
    assert crm.entries(contactId=claire, companyId="case")[0]["endDate"] == TODAY
    assert nightly(crm).ops == []


def test_a_contact_that_is_gone_is_passed_over_not_an_error():
    crm, claire = crm_with_claire()
    crm.put("Contact", {"id": "ghost", "name": "Deleted Person", "deleted": True,
                        "emailAddress": "ghost@x.example"})
    report = convert(crm)
    assert report.contacts == 1 and not report.errors
    assert crm.entries(contactId="ghost") == []


def test_one_refused_write_is_reported_and_does_not_stop_the_pass():
    crm, _ = crm_with_claire()
    crm.fail.add(("create", cd.ENTITY))
    report = convert(crm)
    assert report.started == 0 and len(report.errors) == 5
    assert "NOT DONE" in report.text() and "403" in report.text()


# --- a record's contacts ------------------------------------------------------------------

def partner_crm() -> Crm:
    crm, claire = crm_with_claire()
    crm.put("Contact", contact("Dana Ruiz", id="dana", emails=("dana@case.example",)))
    crm.put("CPartnerProfile", {"id": "p1", "name": "think[box]"})
    crm.link("CPartnerProfile", "p1", "contacts", claire, "dana")
    return crm


def test_a_records_contacts_get_an_entry_each_and_all_are_active():
    crm = partner_crm()
    report = convert(crm)
    assert report.records == 1 and report.builtin["Record contact"] == 2
    made = crm.entries(kind="Record contact", partnerProfileId="p1")
    assert sorted(e["contactId"] for e in made) == ["claire", "dana"]
    rows = run(cd.record_contacts(crm, crm, "CPartnerProfile", "p1", settings=On()))
    assert [(r["id"], r["active"]) for r in rows] == [("claire", True), ("dana", True)]


def test_end_on_this_record_never_unlinks_and_a_former_contact_stays_former():
    crm = partner_crm()
    convert(crm)
    done = run(cd.end_on_record(crm, "CPartnerProfile", "p1", "dana", settings=On()))
    assert done["fields"] == {"Contact on this record": {"from": "Active", "to": f"Former, ended {TODAY}"}}
    assert crm.links[("CPartnerProfile", "p1", "contacts")] == ["claire", "dana"]     # still linked
    assert crm.count("unrelate") == 0
    active = run(cd.record_contacts(crm, crm, "CPartnerProfile", "p1", settings=On()))
    assert [r["id"] for r in active] == ["claire"]
    everyone = run(cd.record_contacts(crm, crm, "CPartnerProfile", "p1", include_former=True, settings=On()))
    assert [(r["id"], r["active"], r["endDate"]) for r in everyone] == [
        ("claire", True, ""), ("dana", False, TODAY)]
    # The check leaves a former contact who is still linked exactly as they are.
    assert nightly(crm, today="2026-12-16").ops == []
    # Made active again: a new entry starts; the ended one is kept.
    run(cd.start_on_record(crm, "CPartnerProfile", "p1", "dana", settings=On()))
    assert len(crm.entries(kind="Record contact", contactId="dana")) == 2
    with pytest.raises(cd.ContactDetailError):
        run(cd.start_on_record(crm, "CPartnerProfile", "p1", "dana", settings=On()))


def test_a_contact_unlinked_in_the_crm_is_ended_and_linked_again_starts_anew():
    crm = partner_crm()
    convert(crm)
    crm.links[("CPartnerProfile", "p1", "contacts")] = ["claire"]         # an older screen's Remove
    report = nightly(crm)
    assert report.lines() == ["Dana Ruiz: ended Record contact think[box]"]
    ended = crm.entries(kind="Record contact", contactId="dana")[0]
    assert ended["endDate"] == TODAY and cd.UNLINKED_NOTE in ended["note"]
    crm.links[("CPartnerProfile", "p1", "contacts")] = ["claire", "dana"]
    report = nightly(crm, today="2026-12-20")
    assert report.started == 1
    assert [e.get("startDate") for e in crm.entries(kind="Record contact", contactId="dana")
            if not e.get("endDate")] == ["2026-12-20"]
    assert nightly(crm, today="2026-12-21").ops == []


def test_a_record_whose_contacts_cannot_be_read_ends_nobody():
    crm = partner_crm()
    convert(crm)
    crm.fail.add(("list_related", "CPartnerProfile"))
    report = nightly(crm)
    assert report.ended == 0 and len(report.errors) == 1
    assert "could not be read" in report.errors[0]


# --- the shared lookup (CD4) ---------------------------------------------------------------

def lookup_crm() -> Crm:
    crm = Crm()
    for cid, name in (("a", "Ann"), ("b", "Bo"), ("c", "Cy")):
        crm.put("Contact", {"id": cid, "name": name})

    def entry(contact_id, end=None, kind="Email", value="shared@x.example"):
        crm.put(cd.ENTITY, {"kind": kind, "value": value, "contactId": contact_id,
                            **({"endDate": end} if end else {})})
    crm.entry = entry
    return crm


def test_the_lookup_prefers_current_over_ended():
    crm = lookup_crm()
    crm.entry("a", end="2026-11-30")
    crm.entry("b")
    crm.entry("c", end="2026-12-10")
    found = run(cd.find_contact(crm, crm, email="Shared@X.example ", settings=On()))
    assert found["id"] == "b"
    assert [e["contactId"] for e in run(cd.lookup(crm, email="shared@x.example", settings=On()))] == ["b", "c", "a"]


def test_among_ended_holders_the_most_recently_ended_wins():
    crm = lookup_crm()
    crm.entry("a", end="2026-11-30")
    crm.entry("c", end="2026-12-10")
    crm.entry("b", end="2025-01-01")
    assert run(cd.find_contact(crm, crm, email="shared@x.example", settings=On()))["id"] == "c"


def test_an_ended_address_still_identifies_its_contact_and_a_gone_holder_is_passed_over():
    crm = lookup_crm()
    crm.entry("a", end="2026-11-30")
    assert run(cd.find_contact(crm, crm, email="shared@x.example", settings=On()))["id"] == "a"
    crm.entry("gone")                                     # current, but the contact is deleted
    assert run(cd.find_contact(crm, crm, email="shared@x.example", settings=On()))["id"] == "a"


def test_a_phone_is_found_however_it_is_written_and_an_unadopted_value_by_the_built_in_fields():
    crm = lookup_crm()
    crm.entry("a", kind="Phone", value="+12165550100")
    assert run(cd.find_contact(crm, crm, phone="(216) 555-0100", settings=On()))["id"] == "a"
    # No entry yet (added in the CRM since the last check): the built-in fields answer.
    crm.records["Contact"]["b"]["emailAddress"] = "fresh@x.example"
    assert run(cd.find_contact(crm, crm, email="fresh@x.example", settings=On()))["id"] == "b"
    assert run(cd.find_contact(crm, crm, email="nobody@x.example", settings=On())) is None


# --- the actions (CD7): the entry AND the built-in fields ---------------------------------

def converted() -> tuple[Crm, str]:
    crm, claire = crm_with_claire()
    convert(crm)
    crm.calls.clear()
    return crm, claire


def entry_id(crm: Crm, **match) -> str:
    return crm.entries(**match)[0]["id"]


def test_add_writes_the_entry_and_the_full_built_in_list():
    crm, claire = converted()
    done = run(cd.add(crm, crm, claire, cd.KIND_EMAIL, value="Claire@Home.example",
                      label="Personal", settings=On()))
    made = crm.entries(contactId=claire, value="claire@home.example")[0]
    assert made["label"] == "Personal" and made["startDate"] == TODAY and made["isPrimary"] is False
    rec = crm.records["Contact"][claire]
    assert [(r["emailAddress"], r["primary"]) for r in rec["emailAddressData"]] == [
        ("claire.dorsett@case.example", True), ("ced109@case.example", False),
        ("claire@home.example", False)]
    assert rec["emailAddress"] == "claire.dorsett@case.example"
    assert done["fields"] == {"Email": {"from": None, "to": "claire@home.example (Personal)"}}
    assert done["builtin"] is True and done["warning"] is None
    assert nightly(crm, apply=False).ops == []            # the two agree at once
    with pytest.raises(cd.ContactDetailError):            # the same value twice is refused in words
        run(cd.add(crm, crm, claire, cd.KIND_EMAIL, value="claire@home.example", settings=On()))


def test_add_keeps_an_opt_out_mark_on_an_address_the_contact_already_holds():
    crm, claire = converted()
    crm.records["Contact"][claire]["emailAddressData"][1]["optOut"] = True
    run(cd.add(crm, crm, claire, cd.KIND_EMAIL, value="third@case.example", settings=On()))
    rows = {r["emailAddress"]: r for r in crm.records["Contact"][claire]["emailAddressData"]}
    assert rows["ced109@case.example"]["optOut"] is True


def test_replace_keeps_the_old_value_as_ended_and_moves_the_primary():
    crm, claire = converted()
    old_id = entry_id(crm, contactId=claire, value="claire.dorsett@case.example")
    done = run(cd.replace(crm, crm, claire, old_id, value="claire.dorsett@newcase.example", settings=On()))
    old = crm.records[cd.ENTITY][old_id]
    new = crm.entries(contactId=claire, value="claire.dorsett@newcase.example")[0]
    assert old["endDate"] == TODAY and old["isPrimary"] is False and old["value"] == "claire.dorsett@case.example"
    assert new["startDate"] == TODAY and new["isPrimary"] is True
    rec = crm.records["Contact"][claire]
    assert rec["emailAddress"] == "claire.dorsett@newcase.example"
    assert sorted(r["emailAddress"] for r in rec["emailAddressData"]) == [
        "ced109@case.example", "claire.dorsett@newcase.example"]       # the ended one has left the CRM's list
    assert done["fields"]["Email"] == {"from": "claire.dorsett@case.example, primary",
                                       "to": "claire.dorsett@newcase.example, primary"}
    assert done["fields"]["Primary email"] == {"from": "claire.dorsett@case.example",
                                               "to": "claire.dorsett@newcase.example"}
    # The ended address still identifies her (CD4).
    assert run(cd.find_contact(crm, crm, email="claire.dorsett@case.example", settings=On()))["id"] == claire
    assert nightly(crm, apply=False).ops == []


def test_correct_fixes_in_place_and_keeps_no_history():
    crm, claire = converted()
    eid = entry_id(crm, contactId=claire, value="ced109@case.example")
    count = len(crm.entries(contactId=claire))
    done = run(cd.correct(crm, crm, claire, eid, value="ced110@case.example", label="Sends from", settings=On()))
    entry = crm.records[cd.ENTITY][eid]
    assert entry["value"] == "ced110@case.example" and entry["label"] == "Sends from"
    assert "endDate" not in entry and len(crm.entries(contactId=claire)) == count
    assert "ced110@case.example" in [r["emailAddress"] for r in crm.records["Contact"][claire]["emailAddressData"]]
    assert done["fields"] == {"Email": {"from": "ced109@case.example", "to": "ced110@case.example (Sends from)"}}
    assert nightly(crm, apply=False).ops == []


def test_a_label_only_correction_writes_no_contact():
    crm, claire = converted()
    eid = entry_id(crm, contactId=claire, value="ced109@case.example")
    done = run(cd.correct(crm, crm, claire, eid, label="Sends from", settings=On()))
    assert done["builtin"] is False and crm.count("update", "Contact") == 0
    assert crm.records[cd.ENTITY][eid]["label"] == "Sends from"


def test_end_of_the_primary_makes_the_chosen_entry_primary():
    crm, claire = converted()
    run(cd.add(crm, crm, claire, cd.KIND_EMAIL, value="third@case.example", settings=On()))
    primary = entry_id(crm, contactId=claire, value="claire.dorsett@case.example")
    third = entry_id(crm, contactId=claire, value="third@case.example")
    done = run(cd.end(crm, crm, claire, primary, new_primary_id=third, settings=On()))
    assert crm.records[cd.ENTITY][primary]["endDate"] == TODAY
    assert crm.records[cd.ENTITY][third]["isPrimary"] is True
    rec = crm.records["Contact"][claire]
    assert rec["emailAddress"] == "third@case.example"
    assert "claire.dorsett@case.example" not in [r["emailAddress"] for r in rec["emailAddressData"]]
    assert done["fields"]["Primary email"]["to"] == "third@case.example"
    with pytest.raises(cd.ContactDetailError):
        run(cd.end(crm, crm, claire, primary, settings=On()))
    assert nightly(crm, apply=False).ops == []


def test_make_primary_moves_the_built_in_primary():
    crm, claire = converted()
    run(cd.add(crm, crm, claire, cd.KIND_PHONE, value="216-555-0111", label="Mobile", settings=On()))
    eid = entry_id(crm, contactId=claire, value="+12165550111")
    run(cd.make_primary(crm, crm, claire, eid, settings=On()))
    rec = crm.records["Contact"][claire]
    assert rec["phoneNumber"] == "+12165550111"
    assert [(r["phoneNumber"], r["type"], r["primary"]) for r in rec["phoneNumberData"]] == [
        ("+12165550100", "Office", False), ("+12165550111", "Mobile", True)]
    assert [e["value"] for e in current(crm, "Phone") if e["isPrimary"]] == ["+12165550111"]
    assert nightly(crm, apply=False).ops == []


def test_a_second_postal_address_leaves_the_built_in_one_until_it_is_primary():
    crm, claire = converted()
    run(cd.add(crm, crm, claire, cd.KIND_ADDRESS, label="Seasonal", settings=On(),
               address={"Street": "5 Beach Rd", "City": "Naples", "State": "FL"}))
    assert crm.records["Contact"][claire]["addressStreet"] == "1 Main St"
    assert crm.count("update", "Contact") == 0
    eid = entry_id(crm, contactId=claire, postalAddressStreet="5 Beach Rd")
    run(cd.make_primary(crm, crm, claire, eid, settings=On()))
    rec = crm.records["Contact"][claire]
    assert (rec["addressStreet"], rec["addressCity"], rec["addressPostalCode"]) == ("5 Beach Rd", "Naples", None)
    assert nightly(crm, apply=False).ops == []


def test_ending_a_company_keeps_the_link_marked_inactive_and_adding_one_links_it():
    crm, claire = converted()
    run(cd.add(crm, crm, claire, cd.KIND_COMPANY, company_id="acme", company_name="Acme",
               title="Advisor", settings=On()))
    rec = crm.records["Contact"][claire]
    assert rec["accountsIds"] == ["case", "acme"] and rec["accountId"] == "case"
    assert rec["accountsColumns"]["acme"] == {"role": "Advisor", "isInactive": False}
    case = entry_id(crm, contactId=claire, companyId="case")
    done = run(cd.end(crm, crm, claire, case, settings=On()))
    rec = crm.records["Contact"][claire]
    assert rec["accountsIds"] == ["case", "acme"]                         # still linked
    assert rec["accountsColumns"]["case"] == {"role": "Director", "isInactive": True}
    assert rec["accountId"] == "acme"                                     # the remaining company is primary
    assert done["fields"]["Primary company"] == {"from": "Case University, Director", "to": "Acme, Advisor"}
    assert nightly(crm, apply=False).ops == []


def test_remove_is_for_staff_administrators_and_says_so():
    crm, claire = converted()
    eid = entry_id(crm, contactId=claire, value="ced109@case.example")
    with pytest.raises(cd.ContactDetailError) as exc:
        run(cd.remove(crm, crm, claire, eid, is_admin=False, settings=On()))
    assert "staff administrator" in str(exc.value)
    assert crm.count("delete") == 0 and crm.count("update") == 0
    done = run(cd.remove(crm, crm, claire, eid, is_admin=True, settings=On()))
    assert eid not in crm.records[cd.ENTITY]
    assert [r["emailAddress"] for r in crm.records["Contact"][claire]["emailAddressData"]] == [
        "claire.dorsett@case.example"]
    assert done["fields"] == {"Email": {"from": "ced109@case.example", "to": None}}
    assert nightly(crm, apply=False).ops == []


def test_a_member_who_may_not_change_the_contact_changes_nothing():
    crm, claire = converted()
    member = Crm()
    member.records, member.links = crm.records, crm.links
    member.fail.add(("update", "Contact"))
    with pytest.raises(Exception) as exc:
        run(cd.add(member, crm, claire, cd.KIND_EMAIL, value="new@case.example", settings=On()))
    assert "403" in str(exc.value)
    assert crm.count("create", cd.ENTITY) == 0            # the Contact write is the gate


def test_a_history_write_that_fails_does_not_fail_the_save_and_the_check_heals_it():
    crm, claire = converted()
    crm.fail.add(("create", cd.ENTITY))
    done = run(cd.add(crm, crm, claire, cd.KIND_EMAIL, value="new@case.example", settings=On()))
    assert done["builtin"] is True and "nightly check" in done["warning"]
    crm.fail.clear()
    report = nightly(crm)
    assert report.lines() == ["Claire Dorsett: started Email new@case.example"]


@pytest.mark.parametrize("kind,entered,words", [
    (cd.KIND_EMAIL, {"value": "not an address"}, "complete email address"),
    (cd.KIND_PHONE, {"value": "12345"}, "10 to 15 digits"),
    (cd.KIND_ADDRESS, {"address": {}}, "at least one line"),
    (cd.KIND_COMPANY, {"title": "Boss"}, "Choose a company"),
    (cd.KIND_EMAIL, {"value": "a@x.example", "label": "x" * 51}, "at most 50"),
    (cd.KIND_RECORD, {}, "Contacts tab"),
])
def test_a_value_that_cannot_be_an_entry_is_refused_in_words(kind, entered, words):
    crm, claire = converted()
    with pytest.raises(cd.ContactDetailError) as exc:
        run(cd.add(crm, crm, claire, kind, settings=On(), **entered))
    assert words in str(exc.value)
    assert crm.count("update") == 0 and crm.count("create") == 0


# --- the worker's pass: when it runs, what it logs, monitoring ----------------------------

class Memory:                     # core/app_config's store, in memory
    def __init__(self):
        self.data = {}

    async def get_json(self, key):
        return self.data.get(key)

    async def set_json(self, key, value):
        self.data[key] = json.loads(json.dumps(value))


def test_the_nightly_pass_runs_once_a_night_changed_contacts_only_and_every_contact_weekly(caplog):
    crm, claire = crm_with_claire()
    crm.put("Contact", contact("Dana Ruiz", id="dana", emails=("dana@case.example",),
                               modifiedAt="2026-12-01 00:00:00"))
    store, alerts = Memory(), []

    async def alert(settings, text):
        alerts.append(text)

    start = datetime(2026, 12, 15, 5, 0, tzinfo=timezone.utc)
    caplog.set_level("INFO", logger="cbm_intake.contact_details_check")
    first = run(check.run_nightly(On(), system=crm, store=store, now=start, alert=alert))
    assert first.full and first.contacts == 2 and first.started == 6
    assert any("contact details check (every contact): 2 contact(s)" in r.message
               and "6 entries started, 0 ended" in r.message and "Claire Dorsett" in r.message
               for r in caplog.records)
    # A restart an hour later does not repeat it.
    assert run(check.run_nightly(On(), system=crm, store=store, now=start + timedelta(hours=1), alert=alert)) is None
    # The next night: only the contact changed since (the address was edited in the CRM).
    crm.records["Contact"][claire]["modifiedAt"] = "2026-12-15 12:00:00"
    crm.records["Contact"][claire]["emailAddressData"].pop()
    crm.calls.clear()
    second = run(check.run_nightly(On(), system=crm, store=store, now=start + timedelta(days=1), alert=alert))
    assert not second.full and second.contacts == 1 and second.ended == 1
    assert crm.count("get", "Contact") == 1
    assert crm.entries(value="ced109@case.example")[0]["endDate"] == "2026-12-16"
    # A week after the full pass, every contact again.
    third = run(check.run_nightly(On(), system=crm, store=store, now=start + timedelta(days=7), alert=alert))
    assert third.full and third.contacts == 2
    assert alerts == []
    assert store.data[check.STATE_KEY]["lastFull"] == "2026-12-22 05:00:00"


def test_a_contact_changed_night_after_night_names_itself_and_raises_an_alert(caplog):
    crm, claire = crm_with_claire()
    store, alerts = Memory(), []

    async def alert(settings, text):
        alerts.append(text)

    start = datetime(2026, 12, 15, 5, 0, tzinfo=timezone.utc)
    run(check.run_nightly(On(), system=crm, store=store, now=start, alert=alert))
    caplog.set_level("INFO", logger="cbm_intake.contact_details_check")
    for night in (1, 2, 3):
        # Something rewrites her address every day: the check never comes to rest.
        rec = crm.records["Contact"][claire]
        rec["modifiedAt"] = f"2026-12-{15 + night} 00:00:00"
        rec["emailAddressData"][1]["emailAddress"] = f"flip{night}@case.example"
        run(check.run_nightly(On(), system=crm, store=store, now=start + timedelta(days=night), alert=alert))
        if night == 1:      # the second check in a row: named in the log, no alert yet
            assert alerts == []
            assert any("changed again, checks in a row: Claire Dorsett (2)" in r.message for r in caplog.records)
        if night == 2:      # the third: the alert
            assert len(alerts) == 1
    assert len(alerts) == 1 and "Claire Dorsett" in alerts[0] and "never come to agree" in alerts[0]
    assert store.data[check.STATE_KEY]["streaks"] == {claire: 4}


def test_streaks_end_when_a_full_pass_finds_the_contact_agrees():
    report = check.Report(mode=check.MODE_CHECK, applied=True, today=TODAY)
    report.ops.append(check.Op(check.START, "Email", "a", "Ann", "a@x.example"))
    assert check.next_streaks({"a": 2, "b": 5}, report, checked_all=True) == {"a": 3}
    assert check.next_streaks({"a": 2, "b": 5}, report, checked_all=False) == {"a": 3, "b": 5}


def test_the_worker_asks_for_the_pass_and_reads_the_switch_from_its_own_settings():
    source = (ROOT / "worker.py").read_text()
    assert "settings.contact_details and" in source
    assert "from core.contact_details_check import run_nightly" in source


# --- History --------------------------------------------------------------------------------

def test_the_check_records_old_and_new_values_per_contact(monkeypatch):
    rows = []

    async def fake_log(**kw):
        rows.append(kw)
        return True

    monkeypatch.setattr(action_log, "log_action", fake_log)
    crm, claire = crm_with_claire()
    convert(crm)
    crm.records["Contact"][claire]["emailAddressData"][1]["emailAddress"] = "claire@new.example"
    report = nightly(crm)
    assert run(check.record_history(report)) == 1
    row = rows[0]
    assert row["action"] == action_log.ACT_CONTACT_DETAILS_ADOPTED == "Contact Details Adopted"
    assert (row["parent_type"], row["parent_id"]) == ("Contact", claire)
    assert row["actor_name"].startswith(action_log.SYSTEM_ACTOR_PREFIX)
    fields = row["details"]["fields"]
    assert all(set(v) == {"from", "to"} for v in fields.values())
    assert {"from": "ced109@case.example", "to": f"ended {TODAY}"} in fields.values()
    assert {"from": None, "to": "claire@new.example"} in fields.values()


# --- System Settings: Check contact details now ------------------------------------------

def test_the_operation_is_listed_two_step_and_its_plan_is_stable(monkeypatch):
    from setup import jobs

    spec = jobs.BY_KEY["contact_details_check"]
    assert spec.name == "Check contact details now" and spec.mutating and spec.runnable
    crm, claire = crm_with_claire()
    convert(crm)
    crm.records["Contact"][claire]["emailAddressData"][1]["emailAddress"] = "claire@new.example"
    monkeypatch.setattr(cd, "system_client", lambda settings=None: crm)
    logged = []

    async def fake_log(**kw):
        logged.append(kw)
        return True

    monkeypatch.setattr(action_log, "log_action", fake_log)
    plan = run(spec.dry_run(On()))
    assert plan == run(spec.dry_run(On()))                 # the same text twice: its fingerprint holds
    assert "1 entries would be started, 1 would be ended" in plan
    assert "Claire Dorsett: would end Email ced109@case.example; would start Email claire@new.example" in plan
    assert crm.count("create", cd.ENTITY) == 5             # the dry run wrote nothing
    done = run(spec.apply(On()))
    assert "Claire Dorsett: ended Email ced109@case.example; started Email claire@new.example" in done
    assert len(logged) == 1
    assert "nothing differs" in run(spec.dry_run(On()))


def test_the_operation_says_when_the_crm_has_no_record_type(monkeypatch):
    crm = Crm(record_type=False)
    monkeypatch.setattr(cd, "system_client", lambda settings=None: crm)
    with pytest.raises(RuntimeError) as exc:
        run(check.job_dry_run(On()))
    assert "does not have the Contact Detail record type" in str(exc.value)


# --- the conversion script -------------------------------------------------------------------

def test_the_conversion_script_prints_the_numbers_and_is_a_dry_run_unless_told(capsys):
    sys.path.insert(0, str(ROOT / "scripts"))
    import convert_contact_details as script

    crm = partner_crm()
    assert run(script.convert(crm, apply=False)) == 0
    out = capsys.readouterr().out
    assert crm.count("create") == 0
    assert "Dry run only. Nothing was changed." in out
    rows = {line[:50].strip(): line[50:].split() for line in out.splitlines() if line[:50].strip()}
    assert rows["Email addresses"] == ["3", "0", "3"]
    assert rows["Phone numbers"] == ["1", "0", "1"]
    assert rows["Postal addresses"] == ["1", "0", "1"]
    assert rows["Companies (links, active and inactive)"] == ["1", "0", "1"]
    assert rows["Record contacts (partners, funders, engagements)"] == ["2", "0", "2"]
    assert rows["Total"] == ["8", "0", "8"]
    assert "Contacts read: 2." in out and "WOULD CREATE" in out
    assert run(script.convert(crm, apply=True)) == 0
    assert "Applied." in capsys.readouterr().out
    assert run(script.convert(crm, apply=False)) == 0
    out = capsys.readouterr().out
    rows = {line[:50].strip(): line[50:].split() for line in out.splitlines() if line[:50].strip()}
    assert rows["Total"] == ["8", "8", "0"]               # a second run creates nothing
    assert "WOULD CREATE" not in out
    assert run(script.convert(Crm(record_type=False), apply=False)) == 2


# --- the dates a member sets (ruling CD12; added with task 4) -----------------------------
# Every earlier test in this file is unchanged and still passes: an action
# called without the new arguments does exactly what it did.

def _stored(crm: Crm, eid: str) -> dict:
    return crm.records[cd.ENTITY][eid]


def test_cd12_add_takes_the_start_date_the_member_gives_and_records_it():
    crm, claire = converted()
    done = run(cd.add(crm, crm, claire, cd.KIND_EMAIL, value="claire@home.example",
                      start_date="2026-06-01", member_dates=True, settings=On()))
    assert _stored(crm, done["entry"]["id"])["startDate"] == "2026-06-01"
    assert done["fields"]["Start date"] == {"from": None, "to": "2026-06-01"}
    # Not given: today, as before.
    plain = run(cd.add(crm, crm, claire, cd.KIND_EMAIL, value="third@case.example", member_dates=True,
                       settings=On()))
    assert _stored(crm, plain["entry"]["id"])["startDate"] == TODAY


def test_cd12_a_caller_that_names_no_member_date_gets_exactly_what_it_got_before():
    """The null-fill of the public forms and every earlier caller: no date
    check runs and the history holds no date key."""
    crm, claire = converted()
    done = run(cd.add(crm, crm, claire, cd.KIND_EMAIL, value="a@x.example", start_date="2031-01-01",
                      settings=On()))                       # not checked: no member gave it
    assert _stored(crm, done["entry"]["id"])["startDate"] == "2031-01-01"
    assert set(done["fields"]) == {"Email"}
    eid = entry_id(crm, kind=cd.KIND_PHONE, contactId=claire)
    corrected = run(cd.correct(crm, crm, claire, eid, label="Mobile", settings=On()))
    assert "Start date" not in corrected["fields"] and "End date" not in corrected["fields"]
    assert _stored(crm, eid).get("startDate") in (None, "")
    ended = run(cd.end(crm, crm, claire, done["entry"]["id"], end_date="2020-01-01", settings=On()))
    assert _stored(crm, done["entry"]["id"])["endDate"] == "2020-01-01"      # before its start: not checked
    assert "End date" not in ended["fields"]
    old = entry_id(crm, kind=cd.KIND_EMAIL, value="ced109@case.example")
    replaced = run(cd.replace(crm, crm, claire, old, value="new@case.example", settings=On()))
    assert _stored(crm, old)["endDate"] == TODAY and _stored(crm, replaced["entry"]["id"])["startDate"] == TODAY
    assert "Start date" not in replaced["fields"] and "End date" not in replaced["fields"]


@pytest.mark.parametrize("given,words,field", [
    ("2026-12-16", "The start date cannot be after today.", "startDate"),
    ("12/09/2026", "Enter a complete date, such as 12/09/2026.", "startDate"),
    ("2026-02-30", "Enter a complete date, such as 12/09/2026.", "startDate"),
])
def test_cd12_a_start_date_that_cannot_be_is_refused_in_words_and_writes_nothing(given, words, field):
    crm, claire = converted()
    with pytest.raises(cd.ContactDetailDateError) as refused:
        run(cd.add(crm, crm, claire, cd.KIND_EMAIL, value="a@x.example", start_date=given,
                   member_dates=True, settings=On()))
    assert str(refused.value) == words and refused.value.field == field
    assert isinstance(refused.value, cd.ContactDetailError)
    assert not [c for c in crm.calls if c[0] in ("create", "update", "delete", "get")]   # before anything is read


def test_cd12_end_takes_a_past_end_date_and_the_built_in_fields_hold_current_values_only():
    crm, claire = converted()
    run(cd.correct(crm, crm, claire, entry_id(crm, kind=cd.KIND_EMAIL, value="ced109@case.example"),
                   start_date="2024-03-01", settings=On()))
    eid = entry_id(crm, kind=cd.KIND_EMAIL, value="ced109@case.example")
    done = run(cd.end(crm, crm, claire, eid, end_date="2026-10-31", member_dates=True, settings=On()))
    assert _stored(crm, eid)["endDate"] == "2026-10-31" and _stored(crm, eid)["startDate"] == "2024-03-01"
    assert done["fields"]["Email"]["to"].endswith("ended 2026-10-31")
    contact_now = crm.records["Contact"][claire]
    assert [r["emailAddress"] for r in contact_now["emailAddressData"]] == ["claire.dorsett@case.example"]
    # An ended address still identifies its contact (CD4).
    assert run(cd.find_contact(crm, crm, email="ced109@case.example", settings=On()))["id"] == claire


def test_cd12_an_end_date_before_the_start_date_is_refused_and_nothing_is_written():
    crm, claire = converted()
    eid = entry_id(crm, kind=cd.KIND_EMAIL, value="ced109@case.example")
    run(cd.correct(crm, crm, claire, eid, start_date="2024-03-01", settings=On()))
    crm.calls.clear()
    # CD13: an end date after today is no longer refused on End (it is a planned end).
    for end_date, words in (("2024-02-29", "The end date cannot be before the start date."),):
        with pytest.raises(cd.ContactDetailDateError) as refused:
            run(cd.end(crm, crm, claire, eid, end_date=end_date, member_dates=True, settings=On()))
        assert str(refused.value) == words and refused.value.field == "endDate"
    assert not [c for c in crm.calls if c[0] in ("create", "update", "delete")]
    assert not _stored(crm, eid).get("endDate")
    # The same day is not before: an entry may start and end on one day.
    run(cd.end(crm, crm, claire, eid, end_date="2024-03-01", member_dates=True, settings=On()))
    assert _stored(crm, eid)["endDate"] == "2024-03-01"


def test_cd12_replace_takes_the_day_the_old_one_ended_and_the_day_the_new_one_started():
    crm, claire = converted()
    old = entry_id(crm, kind=cd.KIND_EMAIL, value="claire.dorsett@case.example")
    done = run(cd.replace(crm, crm, claire, old, value="claire@newcase.example",
                          end_date="2026-11-30", start_date="2026-12-01", settings=On()))
    assert _stored(crm, old)["endDate"] == "2026-11-30"
    assert _stored(crm, done["entry"]["id"])["startDate"] == "2026-12-01"
    assert done["fields"]["End date"] == {"from": None, "to": "2026-11-30"}
    assert done["fields"]["Start date"] == {"from": None, "to": "2026-12-01"}
    contact_now = crm.records["Contact"][claire]
    assert contact_now["emailAddress"] == "claire@newcase.example"
    assert sorted(r["emailAddress"] for r in contact_now["emailAddressData"]) == [
        "ced109@case.example", "claire@newcase.example"]
    # One date given: the other is today.
    other = entry_id(crm, kind=cd.KIND_EMAIL, value="ced109@case.example")
    again = run(cd.replace(crm, crm, claire, other, value="ced110@case.example", end_date="2026-12-01",
                           settings=On()))
    assert _stored(crm, other)["endDate"] == "2026-12-01"
    assert _stored(crm, again["entry"]["id"])["startDate"] == TODAY
    with pytest.raises(cd.ContactDetailDateError, match="The start date cannot be after today."):
        run(cd.replace(crm, crm, claire, again["entry"]["id"], value="z@case.example",
                       start_date="2027-01-01", settings=On()))


def test_cd12_correct_changes_either_date_including_a_start_date_that_reads_not_known():
    crm, claire = converted()
    eid = entry_id(crm, kind=cd.KIND_PHONE, contactId=claire)
    assert not _stored(crm, eid).get("startDate")                    # converted: "Not known"
    done = run(cd.correct(crm, crm, claire, eid, start_date="2019-03-03", settings=On()))
    assert _stored(crm, eid)["startDate"] == "2019-03-03"
    assert done["fields"] == {"Start date": {"from": "Not known", "to": "2019-03-03"}}
    assert not done["builtin"]                                       # the Contact itself is not written
    cleared = run(cd.correct(crm, crm, claire, eid, start_date="", settings=On()))
    assert not _stored(crm, eid).get("startDate")
    assert cleared["fields"] == {"Start date": {"from": "2019-03-03", "to": "Not known"}}
    # An ended entry: both dates.
    mail = entry_id(crm, kind=cd.KIND_EMAIL, value="ced109@case.example")
    run(cd.end(crm, crm, claire, mail, settings=On()))
    both = run(cd.correct(crm, crm, claire, mail, start_date="2020-01-15", end_date="2026-06-30", settings=On()))
    assert (_stored(crm, mail)["startDate"], _stored(crm, mail)["endDate"]) == ("2020-01-15", "2026-06-30")
    assert both["fields"]["End date"] == {"from": TODAY, "to": "2026-06-30"}
    assert both["fields"]["Start date"] == {"from": "Not known", "to": "2020-01-15"}
    assert both["entry"]["current"] is False


def test_cd12_correct_refuses_dates_that_cannot_be_in_words():
    crm, claire = converted()
    mail = entry_id(crm, kind=cd.KIND_EMAIL, value="ced109@case.example")
    phone = entry_id(crm, kind=cd.KIND_PHONE, contactId=claire)
    run(cd.end(crm, crm, claire, mail, settings=On()))
    run(cd.correct(crm, crm, claire, mail, start_date="2020-01-15", settings=On()))
    crm.calls.clear()
    cases = [
        (mail, {"end_date": "2020-01-14"}, "The end date cannot be before the start date.", "endDate"),
        (mail, {"start_date": "2026-12-16"}, "The end date cannot be before the start date.", "endDate"),
        (mail, {"end_date": ""}, "An ended entry keeps an end date. To use it again, add it as a new entry.", "endDate"),
        (mail, {"end_date": "2026-12-16"}, "The end date cannot be after today.", "endDate"),
        (phone, {"end_date": "2026-01-01"}, "This entry is still current. Use End to give it an end date.", "endDate"),
        (phone, {"start_date": "2026-12-16"}, "The start date cannot be after today.", "startDate"),
        (phone, {"start_date": "yesterday"}, "Enter a complete date, such as 12/09/2026.", "startDate"),
    ]
    for eid, dates, words, field in cases:
        with pytest.raises(cd.ContactDetailDateError) as refused:
            run(cd.correct(crm, crm, claire, eid, settings=On(), **dates))
        assert (str(refused.value), refused.value.field) == (words, field), dates
    assert not [c for c in crm.calls if c[0] in ("create", "update", "delete")]


def test_cd12_the_date_after_today_rule_is_one_function_called_from_one_line():
    """Drafted with CD12 and not yet ruled: removing the rule is removing
    one line."""
    import inspect

    src = inspect.getsource(cd)
    assert src.count("_not_after_today(") == 2                       # its definition and its one call
    assert "_not_after_today(start, end)" in inspect.getsource(cd._check_dates)
    assert src.count("today_iso()") == src.replace(inspect.getsource(cd._not_after_today), "").count("today_iso()") + 1


def test_cd12_the_nightly_check_leaves_the_dates_a_member_set():
    """An entry whose dates a member set is neither re-dated nor started
    again: the check compares values, never dates."""
    crm, claire = converted()
    old = entry_id(crm, kind=cd.KIND_EMAIL, value="claire.dorsett@case.example")
    new = run(cd.replace(crm, crm, claire, old, value="claire@newcase.example",
                         end_date="2026-11-30", start_date="2026-12-01", settings=On()))["entry"]["id"]
    phone = entry_id(crm, kind=cd.KIND_PHONE, contactId=claire)
    run(cd.correct(crm, crm, claire, phone, start_date="2019-03-03", settings=On()))
    added = run(cd.add(crm, crm, claire, cd.KIND_EMAIL, value="claire@home.example", start_date="2026-06-01",
                       member_dates=True, settings=On()))["entry"]["id"]
    ended = entry_id(crm, kind=cd.KIND_EMAIL, value="ced109@case.example")
    run(cd.end(crm, crm, claire, ended, end_date="2026-10-31", member_dates=True, settings=On()))
    before = {eid: dict(row) for eid, row in crm.records[cd.ENTITY].items()}
    report = nightly(crm, today="2026-12-20")
    assert not report.ops, [vars(op) for op in report.ops]
    assert crm.records[cd.ENTITY] == before
    assert (_stored(crm, old)["endDate"], _stored(crm, new)["startDate"]) == ("2026-11-30", "2026-12-01")
    assert _stored(crm, phone)["startDate"] == "2019-03-03" and _stored(crm, added)["startDate"] == "2026-06-01"
    assert _stored(crm, ended)["endDate"] == "2026-10-31"


def test_cd12_among_ended_holders_the_end_date_a_member_set_decides():
    """CD4 as before: the most recently ended holder wins, by the end date
    the member gave."""
    crm = Crm()
    ids = []
    for name in ("Ann One", "Bea Two"):
        ids.append(crm.put("Contact", contact(name, emails=(name.split()[0].lower() + "@x.example",)))["id"])
    convert(crm)
    for cid, ended in zip(ids, ("2026-03-01", "2026-09-01")):
        eid = run(cd.add(crm, crm, cid, cd.KIND_EMAIL, value="shared@x.example", start_date="2025-01-01",
                         member_dates=True, settings=On()))["entry"]["id"]
        run(cd.end(crm, crm, cid, eid, end_date=ended, member_dates=True, settings=On()))
    found = run(cd.lookup(crm, email="shared@x.example", settings=On()))
    assert [e["contactId"] for e in found] == [ids[1], ids[0]]
