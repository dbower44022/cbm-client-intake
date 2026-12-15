"""Every place that finds a person by an address or a number goes through
the contact details engine's shared lookup (#136, task 6;
``prds/136-contact-details-plan.md``, ruling CD4).

With ``CONTACT_DETAILS`` on, a person who writes from an address, or texts
from a number, that the CRM knows only as ended, or only as a second value,
is the contact they are; no second contact is made. With it off, each place
makes exactly the read it made before.

Everything runs against the in-memory CRM of
``scripts/dev/contact_details_crm.py``: no live system is touched.
"""

from __future__ import annotations

import asyncio
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "dev"))

from contact_details_crm import Crm, contact  # noqa: E402

from core import contact_details as cd  # noqa: E402
from core import contact_details_check as check  # noqa: E402
from core import crm_upsert  # noqa: E402
from core.config import get_settings  # noqa: E402
from core.espo import EspoError  # noqa: E402

SWITCH = "CONTACT_DETAILS"
TODAY = "2026-12-15"

PRIMARY = "pat@new.example"
SECOND = "pat.second@new.example"
ENDED = "pat@old.example"
UNKNOWN = "nobody@else.example"
PHONE = "+12165550111"
PHONE_SECOND = "+12165550122"
PHONE_ENDED = "+12165550199"


class LiveCrm(Crm):
    """The in-memory CRM, with what these places also ask of the real one: a
    filter on ``emailAddress`` or ``phoneNumber`` matches ANY of a contact's
    values while the row comes back with its primary only (live fact 2), and
    the ``or``, ``contains``, ``startsWith`` and ``endsWith`` filters."""

    def _matches(self, record, clause):
        kind, attr, value = clause["type"], clause.get("attribute"), clause.get("value")
        if kind == "or":
            return any(self._matches(record, c) for c in value)
        held = [record.get(attr)]
        if attr in ("emailAddress", "phoneNumber"):
            held += [r.get(attr) for r in record.get(attr + "Data") or []]
        held = [str(h).lower() for h in held if h]
        if attr in ("emailAddress", "phoneNumber") and kind == "equals":
            return str(value).lower() in held
        if attr in ("emailAddress", "phoneNumber") and kind == "in":
            return any(h in [str(v).lower() for v in value] for h in held)
        if kind == "contains":
            return any(str(value).lower() in h for h in held)
        if kind == "startsWith":
            return any(h.startswith(str(value).lower()) for h in held)
        if kind == "endsWith":
            return any(h.endswith(str(value).lower()) for h in held)
        return super()._matches(record, clause)

    async def relate(self, *a, **k):
        self.calls.append(("relate", *a))

    async def metadata_enum_options(self, *a, **k):
        return None

    def touched_engine(self) -> list[tuple]:
        """Every call that asked for, or about, Contact Detail."""
        return [c for c in self.calls if any(cd.ENTITY in str(part) for part in c[1:2])]

    def finds(self) -> list[tuple]:
        return [c for c in self.calls if c[0] == "find_one"]

    def made(self, entity: str = "Contact") -> list[dict]:
        return [c[2] for c in self.calls if c[0] == "create" and c[1] == entity]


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


def ended_entry(crm: Crm, contact_id: str, kind: str, value: str, end: str = "2026-06-01",
                name: str = "") -> None:
    run(crm.create(cd.ENTITY, cd.entry_payload(
        contact_id, kind, {"value": value, "startDate": "2025-01-01", "endDate": end}, name)))


def crm_with_pat() -> LiveCrm:
    """Pat Lee: a primary and a second address, a primary and a second number,
    and one address and one number Pat no longer uses, which only Contact
    Detail remembers."""
    crm = LiveCrm()
    crm.put("Contact", contact(
        "Pat Lee", id="pat", firstName="Pat", lastName="Lee", cContactType=["Client"],
        cSmsOptIn=True, cMarketingOptIn=True,
        emails=(PRIMARY, SECOND), phones=((PHONE, "Mobile"), (PHONE_SECOND, "Office"))))
    run(check.run(crm, mode=check.MODE_CONVERT, apply=True, today=TODAY))
    ended_entry(crm, "pat", cd.KIND_EMAIL, ENDED, name="Pat Lee")
    ended_entry(crm, "pat", cd.KIND_PHONE, PHONE_ENDED, name="Pat Lee")
    crm.calls.clear()
    return crm


def switch(monkeypatch, crm, on: bool = True) -> None:
    """The switch, and the organisation-wide key's client the places reach
    for when they are given none."""
    if on:
        monkeypatch.setenv(SWITCH, "true")
    else:
        monkeypatch.delenv(SWITCH, raising=False)
    get_settings.cache_clear()
    monkeypatch.setattr(cd, "system_client", lambda settings=None: crm)


def settings_obj(on: bool = True, **more):
    return SimpleNamespace(contact_details=on, espo_dry_run=False, espo_api_key="key", **more)


# --- the shared lookup as the places call it ------------------------------------------------

@pytest.mark.parametrize("address", [PRIMARY, SECOND, ENDED, ENDED.upper()])
def test_find_person_knows_a_primary_a_second_and_an_ended_address(monkeypatch, address):
    crm = crm_with_pat()
    switch(monkeypatch, crm)
    assert run(cd.find_person(crm, email=address, select="id,name"))["id"] == "pat"


@pytest.mark.parametrize("number", [PHONE, PHONE_SECOND, PHONE_ENDED, "(216) 555-0199"])
def test_find_person_knows_a_primary_a_second_and_an_ended_number(monkeypatch, number):
    crm = crm_with_pat()
    switch(monkeypatch, crm)
    assert run(cd.find_person(crm, phone=number))["id"] == "pat"


def test_find_person_current_beats_ended_and_the_latest_ended_otherwise(monkeypatch):
    crm = crm_with_pat()
    crm.put("Contact", contact("Sam Roe", id="sam", emails=("sam@x.example",)))
    ended_entry(crm, "sam", cd.KIND_EMAIL, ENDED, end="2026-09-01")      # ended later than Pat's
    switch(monkeypatch, crm)
    assert run(cd.find_person(crm, email=ENDED))["id"] == "sam"
    # Now the address is CURRENT for a third person: current wins over both.
    crm.put("Contact", contact("Kim Day", id="kim", emails=(ENDED,)))
    run(check.run(crm, mode=check.MODE_CONVERT, apply=True, today=TODAY))
    assert run(cd.find_person(crm, email=ENDED))["id"] == "kim"


def test_find_person_with_the_switch_off_is_the_one_find_one_it_always_was(monkeypatch):
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=False)
    assert run(cd.find_person(crm, email=ENDED, select="id,name")) is None
    assert run(cd.find_person(crm, email=PRIMARY, select="id,name"))["id"] == "pat"
    assert crm.calls == [("find_one", "Contact", "emailAddress", ENDED),
                         ("find_one", "Contact", "emailAddress", PRIMARY)]


@pytest.mark.parametrize("on", [True, False])
def test_find_person_with_an_empty_address_is_still_the_read_on_the_address(monkeypatch, on):
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=on)
    assert run(cd.find_person(crm, email="", select="id")) is None
    assert crm.calls == [("find_one", "Contact", "emailAddress", "")]


def test_find_person_falls_back_to_the_plain_lookup_when_the_engine_fails(monkeypatch, caplog):
    crm = crm_with_pat()
    switch(monkeypatch, crm)
    crm.fail.add(("list", cd.ENTITY))               # Contact Detail refuses its read
    with caplog.at_level("WARNING"):
        assert run(cd.find_person(crm, email=PRIMARY))["id"] == "pat"
    assert "looking up as before" in caplog.text
    assert ("find_one", "Contact", "emailAddress", PRIMARY) in crm.calls


def test_find_person_where_the_crm_has_no_record_type_is_the_plain_lookup(monkeypatch):
    crm = LiveCrm(record_type=False)
    crm.put("Contact", contact("Pat Lee", id="pat", emails=(PRIMARY,)))
    switch(monkeypatch, crm)
    assert run(cd.find_person(crm, email=PRIMARY))["id"] == "pat"
    assert not [c for c in crm.calls if c[0] == "list"]


def test_find_person_in_dry_run_never_builds_a_client(monkeypatch):
    crm = crm_with_pat()
    monkeypatch.setenv(SWITCH, "true")
    get_settings.cache_clear()                      # dry run by default: no key, no system client
    assert run(cd.find_person(crm, email=ENDED)) is None
    assert crm.calls == [("find_one", "Contact", "emailAddress", ENDED)]


def test_find_people_and_holders_are_empty_with_the_switch_off(monkeypatch):
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=False)
    assert run(cd.find_people(crm, emails=[PRIMARY, ENDED])) == {}
    assert run(cd.holders(crm, phone=PHONE)) == []
    assert crm.calls == []


def test_find_people_reads_many_values_in_pages_of_200_at_most(monkeypatch):
    crm = LiveCrm()
    for n in range(130):
        crm.put("Contact", contact(f"P{n}", id=f"c{n}", emails=(f"p{n}@x.example",)))
    run(check.run(crm, mode=check.MODE_CONVERT, apply=True, today=TODAY))
    crm.calls.clear()
    switch(monkeypatch, crm)
    got = run(cd.find_people(crm, emails=[f"P{n}@x.example" for n in range(130)] + [UNKNOWN]))
    assert len(got) == 130 and got["p7@x.example"]["id"] == "c7" and UNKNOWN not in got
    assert all(c[2] <= 200 for c in crm.calls if c[0] == "list")
    assert crm.count("get") == 0, "a list read by id, never one read per contact"


def test_find_people_passes_over_a_contact_that_is_gone(monkeypatch):
    crm = crm_with_pat()
    ended_entry(crm, "ghost", cd.KIND_EMAIL, ENDED, end="2026-11-01")    # ended later, but deleted
    switch(monkeypatch, crm)
    assert run(cd.find_people(crm, emails=[ENDED]))[ENDED]["id"] == "pat"


# --- the public forms and every other caller of find_create_or_fill ------------------------

def _upsert(crm, email, **payload):
    create = {"firstName": "Pat", "lastName": "Lee", "emailAddress": email,
              "cContactType": ["Prospect"], **payload}
    return run(crm_upsert.find_create_or_fill(
        crm, "Contact", match_attr="emailAddress", match_value=email, create_payload=create,
        fill_keys=[k for k in create if k not in ("emailAddress", "cContactType")]))


@pytest.mark.parametrize("address", [SECOND, ENDED])
def test_a_form_from_a_second_or_an_ended_address_reuses_the_contact(monkeypatch, address):
    crm = crm_with_pat()
    switch(monkeypatch, crm)
    assert _upsert(crm, address) == ("pat", "matched")
    assert crm.made() == []
    assert crm.records["Contact"]["pat"]["emailAddress"] == PRIMARY, "never overwritten"
    assert crm.records["Contact"]["pat"]["cContactType"] == ["Client"], "the type is never merged"


def test_a_form_from_an_unknown_address_still_creates_a_contact(monkeypatch):
    crm = crm_with_pat()
    switch(monkeypatch, crm)
    contact_id, action = _upsert(crm, UNKNOWN)
    assert action == "created" and contact_id != "pat"
    assert crm.made()[0]["emailAddress"] == UNKNOWN


def test_a_form_with_the_switch_off_looks_up_exactly_as_before(monkeypatch):
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=False)
    contact_id, action = _upsert(crm, ENDED)
    assert action == "created" and contact_id != "pat", "an ended address is not known when off"
    assert crm.calls[0] == ("find_one", "Contact", "emailAddress", ENDED)
    assert len(crm.finds()) == 1 and not crm.touched_engine()
    assert not [c for c in crm.calls if c[0] in ("get", "list", "metadata")]


def test_a_match_on_another_record_type_never_asks_the_engine(monkeypatch):
    crm = crm_with_pat()
    crm.put("CClientProfile", {"id": "prof", "linkedCompanyId": "acme"})
    switch(monkeypatch, crm)
    got = run(crm_upsert.find_create_or_fill(
        crm, "CClientProfile", match_attr="linkedCompanyId", match_value="acme",
        create_payload={"linkedCompanyId": "acme"}, fill_keys=()))
    assert got == ("prof", "matched")
    assert crm.calls == [("find_one", "CClientProfile", "linkedCompanyId", "acme")]


def test_a_failing_lookup_never_loses_the_submission(monkeypatch):
    crm = crm_with_pat()
    switch(monkeypatch, crm)
    crm.fail.add(("list", cd.ENTITY))
    assert _upsert(crm, PRIMARY) == ("pat", "matched")
    contact_id, action = _upsert(crm, UNKNOWN)
    assert action == "created"


def test_consent_still_wins_true_over_false_on_a_contact_found_by_an_ended_address(monkeypatch):
    crm = crm_with_pat()
    crm.records["Contact"]["pat"]["cMarketingOptIn"] = False
    switch(monkeypatch, crm)
    got = run(crm_upsert.find_create_or_fill(
        crm, "Contact", match_attr="emailAddress", match_value=ENDED,
        create_payload={"emailAddress": ENDED, "lastName": "Other", "cMarketingOptIn": True},
        fill_keys=["lastName", "cMarketingOptIn"], true_wins=("cMarketingOptIn",)))
    assert got == ("pat", "updated")
    pat = crm.records["Contact"]["pat"]
    assert pat["cMarketingOptIn"] is True and pat["lastName"] == "Lee"


# --- the null-fill of a phone and a postal address goes through the engine ------------------

def crm_with_bare_contact() -> LiveCrm:
    crm = LiveCrm()
    crm.put("Contact", contact("Jo Bare", id="jo", firstName="Jo", lastName="Bare",
                               emails=("jo@x.example",)))
    run(check.run(crm, mode=check.MODE_CONVERT, apply=True, today=TODAY))
    crm.calls.clear()
    return crm


def test_a_null_filled_phone_gets_its_entry_in_the_same_write(monkeypatch):
    crm = crm_with_bare_contact()
    switch(monkeypatch, crm)
    assert _upsert(crm, "jo@x.example", phoneNumber="+12165550177") == ("jo", "updated")
    jo = crm.records["Contact"]["jo"]
    assert jo["phoneNumber"] == "+12165550177"
    assert [r["phoneNumber"] for r in jo["phoneNumberData"]] == ["+12165550177"]
    entry, = crm.entries(contactId="jo", kind=cd.KIND_PHONE)
    assert entry["value"] == "+12165550177" and entry["isPrimary"] and entry["startDate"] == TODAY


def test_a_null_filled_address_gets_its_entry_and_a_lacking_part_is_a_correction(monkeypatch):
    crm = crm_with_bare_contact()
    switch(monkeypatch, crm)
    assert _upsert(crm, "jo@x.example", addressPostalCode="44106") == ("jo", "updated")
    assert crm.records["Contact"]["jo"]["addressPostalCode"] == "44106"
    entry, = crm.entries(contactId="jo", kind=cd.KIND_ADDRESS)
    assert entry["postalAddressPostalCode"] == "44106" and entry["isPrimary"]
    # A later form gives the city: the same address gains a part, in place.
    assert _upsert(crm, "jo@x.example", addressPostalCode="99999", addressCity="Cleveland") == ("jo", "updated")
    jo = crm.records["Contact"]["jo"]
    assert (jo["addressCity"], jo["addressPostalCode"]) == ("Cleveland", "44106"), "null-fill, never overwrite"
    entry, = crm.entries(contactId="jo", kind=cd.KIND_ADDRESS)
    assert (entry["postalAddressCity"], entry["postalAddressPostalCode"], entry.get("endDate")) == \
        ("Cleveland", "44106", None)


def test_a_null_fill_the_engine_refuses_is_written_as_before(monkeypatch, caplog):
    crm = crm_with_bare_contact()
    switch(monkeypatch, crm)
    crm.fail.add(("create", cd.ENTITY))
    crm.fail.add(("list", cd.ENTITY))
    with caplog.at_level("WARNING"):
        assert _upsert(crm, "jo@x.example", phoneNumber="+12165550177", addressCity="Akron") == ("jo", "updated")
    jo = crm.records["Contact"]["jo"]
    assert (jo["phoneNumber"], jo["addressCity"]) == ("+12165550177", "Akron")
    assert "as before" in caplog.text


def test_a_null_fill_with_the_switch_off_is_the_one_update_it_always_was(monkeypatch):
    crm = crm_with_bare_contact()
    switch(monkeypatch, crm, on=False)
    assert _upsert(crm, "jo@x.example", phoneNumber="+12165550177", addressCity="Akron") == ("jo", "updated")
    assert crm.calls == [
        ("find_one", "Contact", "emailAddress", "jo@x.example"),
        ("update", "Contact", "jo", {"phoneNumber": "+12165550177", "addressCity": "Akron"}),
    ]


# --- the mentor profile hold on the volunteer form ------------------------------------------

@pytest.mark.parametrize("address,on,held", [
    (PRIMARY, True, True), (SECOND, True, True), (ENDED, True, True), (UNKNOWN, True, False),
    (PRIMARY, False, True), (ENDED, False, False),
])
def test_the_mentor_profile_hold_knows_a_volunteer_by_any_address(monkeypatch, address, on, held):
    crm = crm_with_pat()
    crm.put("CMentorProfile", {"id": "mp1", "name": "Pat Lee", "mentorStatus": "Active",
                               "contactRecordId": "pat", "cbmEmail": "pat.lee@chapter.example"})
    switch(monkeypatch, crm, on=on)
    got = run(crm_upsert.existing_mentor_profile(crm, address))
    assert (got is not None) == held
    if held:
        assert got.profile_id == "mp1" and got.by_contact
    if not on:
        assert crm.calls[0] == ("find_one", "Contact", "emailAddress", address)
        assert not crm.touched_engine()


# --- information request, newsletter, event registration -----------------------------------

def _info(email):
    from forms.info_request.schemas import InfoRequest
    return InfoRequest(first_name="Pat", last_name="Lee", email=email,
                       message="Please tell me more about mentoring.", submission_token="tok-lookup01")


@pytest.mark.parametrize("address", [SECOND, ENDED])
def test_an_information_request_lands_on_the_contact_it_came_from(monkeypatch, address):
    from forms.info_request.orchestrator import INFO_REQUEST, submit_request
    crm = crm_with_pat()
    switch(monkeypatch, crm)
    ids = run(submit_request(_info(address), crm))
    assert ids["contactId"] == "pat" and crm.made() == []
    assert "Information request" in crm.records["Contact"]["pat"]["description"]
    assert crm.made(INFO_REQUEST)[0]["contactId"] == "pat"


def test_an_information_request_with_the_switch_off_looks_up_as_before(monkeypatch):
    from forms.info_request.orchestrator import submit_request
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=False)
    ids = run(submit_request(_info(ENDED), crm))
    assert ids["contactId"] != "pat" and len(crm.made()) == 1
    assert ("find_one", "Contact", "emailAddress", ENDED) in crm.calls
    assert len([c for c in crm.finds() if c[2] == "emailAddress"]) == 1 and not crm.touched_engine()


def _signup(email):
    from forms.newsletter.schemas import NewsletterSignup
    return NewsletterSignup(first_name="Pat", last_name="Lee", email=email, marketing_consent=True,
                            submission_token="tok-lookup02")


@pytest.mark.parametrize("address,on,known", [(SECOND, True, True), (ENDED, True, True),
                                              (UNKNOWN, True, False), (ENDED, False, False)])
def test_a_newsletter_signup_finds_the_contact(monkeypatch, address, on, known):
    from forms.newsletter.orchestrator import submit_signup
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=on)
    ids = run(submit_signup(_signup(address), crm))
    assert (ids["contactId"] == "pat") == known
    assert len(crm.made()) == (0 if known else 1)
    if not on:
        assert len([c for c in crm.finds() if c[2] == "emailAddress"]) == 1 and not crm.touched_engine()


def _events_crm():
    from tests.test_events_registration import FakeCrm

    class EventsCrm(FakeCrm):
        def __init__(self, **kw):
            super().__init__(**kw)
            self.found: list[tuple] = []

        async def find_one(self, entity, attr, value, select=None):
            self.found.append((entity, attr, value))
            return await super().find_one(entity, attr, value, select)

        async def get(self, entity, record_id, select=None):
            if entity == "Contact":
                for row in self.contacts:
                    if row.get("id") == record_id:
                        return row
                raise EspoError(f"get Contact/{record_id} failed: HTTP 404 Not Found")
            return await super().get(entity, record_id, select)

    return EventsCrm(contacts=[{"id": "pat", "emailAddress": PRIMARY, "cContactType": ["Client"],
                                "firstName": "Pat", "lastName": "Lee"}])


def _entries_for_pat() -> Crm:
    """Contact Detail alone, as the organisation-wide key reads it."""
    entries = Crm()
    for value, end in ((PRIMARY, None), (SECOND, None), (ENDED, "2026-06-01")):
        run(entries.create(cd.ENTITY, cd.entry_payload(
            "pat", cd.KIND_EMAIL, {"value": value, "startDate": "2025-01-01", "endDate": end,
                                   "primary": value == PRIMARY})))
    entries.calls.clear()
    return entries


@pytest.mark.parametrize("address,on,known", [(SECOND, True, True), (ENDED, True, True),
                                              (UNKNOWN, True, False), (ENDED, False, False)])
def test_an_event_registration_finds_the_contact(monkeypatch, address, on, known):
    from forms.event_registration.orchestrator import deliver
    from tests.test_events_registration import NoZoom, submission
    crm, entries = _events_crm(), _entries_for_pat()
    switch(monkeypatch, entries, on=on)
    run(deliver(submission(email=address), crm, settings=NoZoom()))
    made = [p for e, p in crm.created if e == "Contact"]
    assert len(made) == (0 if known else 1)
    registration = next(p for e, p in crm.created if e != "Contact")
    assert (registration["contactId"] == "pat") == known
    for entity, _, payload in crm.updated:
        if entity == "Contact":
            assert "cContactType" not in payload and "emailAddress" not in payload
    if not on:
        assert crm.found == [("Contact", "emailAddress", address)] * 2 and entries.calls == []


@pytest.mark.parametrize("address,on,known", [(ENDED, True, True), (ENDED, False, False)])
def test_a_registrant_added_by_staff_is_the_contact_they_are(monkeypatch, address, on, known):
    from events import service
    crm, entries = _events_crm(), _entries_for_pat()
    switch(monkeypatch, entries, on=on)
    run(service.add_registrant(crm, crm.events[0]["id"], first_name="Pat", last_name="Lee", email=address))
    assert len([p for e, p in crm.created if e == "Contact"]) == (0 if known else 1)
    if not on:
        assert crm.found == [("Contact", "emailAddress", address)] * 2 and entries.calls == []


@pytest.mark.parametrize("address,on,known", [(SECOND, True, True), (ENDED, True, True),
                                              (UNKNOWN, True, False), (ENDED, False, False)])
def test_a_member_registering_is_found_by_any_address(monkeypatch, address, on, known):
    from events import member
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=on)
    who = run(member._member_identity(crm, {"userName": address, "name": "Pat Lee"}))
    assert who["contactId"] == ("pat" if known else None)
    if not on:
        assert crm.calls == [("find_one", "Contact", "emailAddress", address)]


# --- lead conversion and imports ----------------------------------------------------------

@pytest.mark.parametrize("address,on,known", [(SECOND, True, True), (ENDED, True, True),
                                              (UNKNOWN, True, False), (ENDED, False, False)])
def test_an_imported_row_is_already_known_by_any_address(monkeypatch, address, on, known):
    from campaigns import imports
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=on)
    got = run(imports.already_known(crm, {"email": address}))
    assert (got or {}).get("id") == ("pat" if known else None)
    if known:
        assert got == {"kind": "contact", "id": "pat", "name": "Pat Lee", "by": "email"}
    if not on:
        assert crm.calls == [("find_one", "Contact", "emailAddress", address)]


def test_the_known_index_matches_any_value_not_only_the_primary(monkeypatch):
    from campaigns import imports
    rows = [{"email": a} for a in (PRIMARY, SECOND, ENDED, UNKNOWN)]
    crm = crm_with_pat()
    switch(monkeypatch, crm)
    idx = run(imports.KnownIndex.build(crm, rows))
    assert [(idx.match(r) or {}).get("id") for r in rows] == ["pat", "pat", "pat", None]
    assert idx.match(rows[2]) == {"kind": "contact", "id": "pat", "name": "Pat Lee", "by": "email"}


def test_the_known_index_with_the_switch_off_compares_with_the_primary_as_before(monkeypatch):
    from campaigns import imports
    rows = [{"email": a} for a in (PRIMARY, SECOND, ENDED, UNKNOWN)]
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=False)
    idx = run(imports.KnownIndex.build(crm, rows))
    assert [(idx.match(r) or {}).get("id") for r in rows] == ["pat", None, None, None]
    assert crm.calls == [("list", "Contact", 200, 0)]


def test_a_pasted_file_of_addresses_names_the_contact_by_any_value(monkeypatch):
    from campaigns import audience
    crm = crm_with_pat()
    crm.put("Contact", contact("Sam Roe", id="sam", emails=("sam@x.example",)))
    switch(monkeypatch, crm)
    assert run(audience._import_ids(crm, "contact", [ENDED, UNKNOWN])) == (["pat"], 1)
    assert run(audience._import_ids(crm, "contact", [SECOND, "sam@x.example", "pat"])) == (["pat", "sam"], 0)


def test_a_pasted_file_with_the_switch_off_is_read_as_before(monkeypatch):
    from campaigns import audience
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=False)
    assert run(audience._import_ids(crm, "contact", [ENDED, UNKNOWN])) == ([], 2)
    # The CRM's own filter finds Pat by a second address; the row is still
    # counted as matching nothing, because the count compares with the primary.
    assert run(audience._import_ids(crm, "contact", [SECOND])) == (["pat"], 1)
    assert crm.calls == [("list", "Contact", 200, 0)] * 2


# --- the campaign send report and the STOP reply -------------------------------------------

def test_the_send_report_matches_any_value_not_only_the_primary(monkeypatch):
    from campaigns import send_report
    crm = crm_with_pat()
    switch(monkeypatch, crm)
    got = run(send_report.contacts_for(crm, [PRIMARY, SECOND, ENDED, UNKNOWN]))
    assert got == {PRIMARY: "pat", SECOND: "pat", ENDED: "pat"}
    # The campaign's own list still comes first.
    got = run(send_report.contacts_for(crm, [ENDED], from_list={ENDED: "listed"}))
    assert got == {ENDED: "listed"}


def test_the_send_report_with_the_switch_off_compares_with_the_primary_as_before(monkeypatch):
    from campaigns import send_report
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=False)
    assert run(send_report.contacts_for(crm, [PRIMARY, SECOND, ENDED, UNKNOWN])) == {PRIMARY: "pat"}
    assert crm.calls == [("list", "Contact", 200, 0), ("list", "CMentorProfile", 200, 0)]


@pytest.mark.parametrize("number", [PHONE, PHONE_SECOND, PHONE_ENDED])
def test_a_stop_reply_from_any_of_a_contacts_numbers_opts_them_out(monkeypatch, number):
    from campaigns import sms
    crm = crm_with_pat()
    switch(monkeypatch, crm)
    assert run(sms.apply_stop(crm, number)) == ["pat"]
    assert crm.records["Contact"]["pat"]["cSmsOptIn"] is False


def test_a_stop_reply_from_a_number_now_someone_elses_opts_out_its_current_holder_only(monkeypatch):
    from campaigns import sms
    crm = crm_with_pat()
    crm.put("Contact", contact("Sam Roe", id="sam", cSmsOptIn=True, phones=((PHONE_ENDED, "Mobile"),)))
    run(check.run(crm, mode=check.MODE_CONVERT, apply=True, today=TODAY))
    switch(monkeypatch, crm)
    assert run(sms.apply_stop(crm, PHONE_ENDED)) == ["sam"]
    assert crm.records["Contact"]["pat"]["cSmsOptIn"] is True


def test_a_stop_reply_with_the_switch_off_compares_with_the_primary_as_before(monkeypatch):
    from campaigns import sms
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=False)
    assert run(sms.apply_stop(crm, PHONE_SECOND)) == []
    assert run(sms.apply_stop(crm, PHONE_ENDED)) == []
    assert [c[0] for c in crm.calls] == ["list", "list"] and not crm.touched_engine()
    assert run(sms.apply_stop(crm, PHONE)) == ["pat"]


# --- the mailing list's unsubscribe pull ------------------------------------------------------

@pytest.mark.parametrize("address,on,line", [
    (SECOND, True, "marked opted out"),
    (ENDED, True, "already opted out"),          # the person is known; nothing is sent to an ended address
    (UNKNOWN, True, "not in the CRM"),
    (ENDED, False, "not in the CRM"),
])
def test_the_unsubscribe_pull_knows_the_person_by_any_address(monkeypatch, address, on, line):
    from core import mailing_sync as sync
    from tests import test_mailing_sync as fakes
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=on)
    mail = fakes.FakeMail(unsubscribed=[fakes.vendor("v1", address)])
    store = fakes.FakeStore(fakes.connection())
    result = run(sync.run_pull(fakes.settings(contact_details=on), apply=True, crm=crm, mail=mail, store=store))
    assert result.ok and line in result.text, result.text
    if line == "marked opted out":
        marks = {r["emailAddress"]: r["optOut"] for r in crm.records["Contact"]["pat"]["emailAddressData"]}
        assert marks == {PRIMARY: False, SECOND: True}
    assert len(crm.records["Contact"]) == 1, "never created"
    if not on:
        assert crm.calls == [("find_one", "Contact", "emailAddress", address)]


# --- the Ambassador lookups ---------------------------------------------------------------

def _ambassador_settings(on):
    from tests.ambassador_fakes import settings
    return settings(contact_details=on, espo_dry_run=False, espo_api_key="key")


@pytest.mark.parametrize("address,on,kind", [(SECOND, True, "person"), (ENDED, True, "person"),
                                             (UNKNOWN, True, "none"), (ENDED, False, "none")])
def test_the_ambassador_form_fills_in_a_person_by_any_address(monkeypatch, address, on, kind):
    from ambassador import lookup
    crm = crm_with_pat()
    crm.records["Contact"]["pat"]["cContactType"] = ["Client"]
    switch(monkeypatch, crm, on=on)
    got = run(lookup.by_email(_ambassador_settings(on), crm, address))
    assert got["kind"] == kind
    if kind == "person":
        assert got["person"]["contactId"] == "pat"
    if not on:
        assert crm.calls[0] == ("find_one", "Contact", "emailAddress", address) and not crm.touched_engine()


def test_the_ambassador_form_reads_the_person_as_the_mentor(monkeypatch):
    """The entries are read under the organisation-wide key; the contact is
    still read as the mentor, so a contact the mentor may not read stays
    unknown to them."""
    from ambassador import lookup
    mentor, entries = LiveCrm(), crm_with_pat()
    mentor.fail.add(("get", "Contact"))
    switch(monkeypatch, entries)
    assert run(lookup.by_email(_ambassador_settings(True), mentor, ENDED))["kind"] == "none"
    assert ("get", "Contact", "pat") in mentor.calls and not [c for c in entries.calls if c[0] == "get"]


@pytest.mark.parametrize("address,on,state", [(PRIMARY, True, "known"), (SECOND, True, "known"),
                                              (ENDED, True, "known"), (UNKNOWN, True, "unknown"),
                                              (ENDED, False, "unknown")])
def test_an_ambassador_report_is_classified_by_any_address(monkeypatch, address, on, state):
    from ambassador import delivery
    crm = crm_with_pat()
    crm.records["Contact"]["pat"]["cContactType"] = ["Client"]
    switch(monkeypatch, crm, on=on)
    got = run(delivery.classify(crm, _ambassador_settings(on), {"email": address}))
    assert got["state"] == state
    if state == "known":
        assert got["contact"]["id"] == "pat"
    if not on:
        assert [c[0] for c in crm.calls if c[0] != "metadata"] == ["list"] and not crm.touched_engine()


def test_an_address_two_contacts_hold_today_is_still_many(monkeypatch):
    from ambassador import delivery
    crm = crm_with_pat()
    crm.put("Contact", contact("Sam Roe", id="sam", emails=(PRIMARY,)))
    switch(monkeypatch, crm)
    assert run(delivery.classify(crm, _ambassador_settings(True), {"email": PRIMARY})) == {"state": "many"}


@pytest.mark.parametrize("address,on,known", [(SECOND, True, True), (ENDED, True, True),
                                              (UNKNOWN, True, False), (ENDED, False, False)])
def test_a_referred_person_is_the_contact_they_are(monkeypatch, address, on, known):
    """``ambassador/referrals.py`` and ``ambassador/service.py`` find the
    person through ``find_create_or_fill``, with these arguments."""
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=on)
    payload = {"firstName": "Pat", "lastName": "Lee", "emailAddress": address}
    contact_id, action = run(crm_upsert.find_create_or_fill(
        crm, "Contact", match_attr="emailAddress", match_value=address, create_payload=payload))
    assert (contact_id == "pat") == known and (action == "created") != known


# --- lead enrichment's new person -----------------------------------------------------------

@pytest.mark.parametrize("address,on,refused", [(PRIMARY, True, True), (SECOND, True, True),
                                                (ENDED, True, True), (UNKNOWN, True, False),
                                                (PRIMARY, False, True), (ENDED, False, False)])
def test_enrichment_never_makes_a_second_contact_for_a_known_address(monkeypatch, address, on, refused):
    from enrichment import runs
    crm = crm_with_pat()
    crm.put("Account", {"id": "acme", "name": "Acme"})
    switch(monkeypatch, crm, on=on)
    finding = {"personEmail": address, "personName": "Pat Lee"}
    if refused:
        with pytest.raises(runs.EnrichmentError, match="already belongs to the contact Pat Lee"):
            run(runs._create_person(crm, finding, "acme", "Staff"))
        assert crm.made() == []
    else:
        assert "created" in run(runs._create_person(crm, finding, "acme", "Staff"))
    if not on:
        assert crm.calls[0] == ("list", "Contact", 1, 0) and not crm.touched_engine()
        assert not crm.finds()


# --- the guard: no lookup of its own outside the engine ----------------------------------------

_FIND_ONE = re.compile(r"""find_one\(\s*[^,()]+,\s*["'](emailAddress|phoneNumber)["']""")
#: Files that still hold a lookup of their own, with how many and which task
#: of #136 takes each away. Nothing is added here without a ruling.
_NOT_YET = {
    "sessions/service.py": (1, "the quick add of a partner or funder: task 5, record-contacts"),
}
_SKIP_DIRS = {"tests", "scripts", ".venv", ".git", "node_modules", "alembic"}


def _lookups_outside_the_engine() -> dict[str, int]:
    found: dict[str, int] = {}
    for path in sorted(ROOT.rglob("*.py")):
        rel = path.relative_to(ROOT)
        if rel.parts[0] in _SKIP_DIRS or rel.as_posix() == "core/contact_details.py":
            continue
        hits = len(_FIND_ONE.findall(path.read_text(encoding="utf-8")))
        if hits:
            found[rel.as_posix()] = hits
    return found


def test_no_place_outside_the_engine_finds_a_contact_by_an_address_or_a_number_itself():
    found = _lookups_outside_the_engine()
    new = {f: n for f, n in found.items() if n > _NOT_YET.get(f, (0, ""))[0]}
    assert not new, (
        f"{new}: a find_one( on emailAddress or phoneNumber outside core/contact_details.py. "
        "Find the person with core.contact_details.find_person (or find_people, holders): "
        "it knows a second and an ended value (#136, ruling CD4).")
    stale = {f for f, (n, _why) in _NOT_YET.items() if found.get(f, 0) < n}
    assert not stale, f"{stale}: converted; take it off _NOT_YET in this test"


def test_the_guard_sees_a_lookup_written_on_one_line_or_across_lines():
    assert _FIND_ONE.search('await client.find_one("Contact", "emailAddress", email)')
    assert _FIND_ONE.search('await c.find_one(\n    CONTACT, "phoneNumber", number,\n    select="id")')
    assert _FIND_ONE.search("await client.find_one(cfg.CONTACT, 'emailAddress', e)")
    assert not _FIND_ONE.search('await admin.find_one(USER, "userName", name, select="id,emailAddress")')
    assert not _FIND_ONE.search('await client.find_one(TOUCH, "vendorPieceId", message_id)')


def test_a_member_whose_contact_cannot_be_looked_up_still_registers_with_no_contact(monkeypatch):
    """The lookup's failure is logged, never raised (the log line named a
    variable that did not exist, so the failure itself raised)."""
    from events import member
    crm = crm_with_pat()
    switch(monkeypatch, crm, on=False)

    async def refuse(*a, **k):
        raise EspoError("find Contact failed: HTTP 403 Forbidden")
    monkeypatch.setattr(crm, "find_one", refuse)
    who = run(member._member_identity(crm, {"userName": PRIMARY, "name": "Pat Lee"}))
    assert who["contactId"] is None and who["email"] == PRIMARY
