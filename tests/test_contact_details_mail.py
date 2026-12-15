"""Mail and a contact's details (#136, prds/136-contact-details-plan.md, task 7).

Behind ``CONTACT_DETAILS``, where the CRM has the Contact Detail record type:

- mail is filed on a record by every address, current and ended, of its
  ACTIVE contacts; a former contact's address files only mail dated on or
  before the day they ended on the record;
- where two contacts hold one address, the contact for whom it is current
  wins (CD4);
- the composer offers a contact's current addresses with their labels, the
  send guard accepts a current second address and refuses an ended one in
  words;
- the scopes' change check watches Contact Detail with one more one-row
  read a pass, and a new entry triggers the backfill of past mail.

Off, each of these is task 1's behaviour where ``CONTACT_ALL_ADDRESSES`` is
on, else what it was before either.
"""
from __future__ import annotations

import copy
import logging
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "dev"))

import contact_details_crm as cdcrm  # noqa: E402

from comms import crm as comms_crm  # noqa: E402
from comms import scopes  # noqa: E402
from comms import service as comms_service  # noqa: E402
from comms.store import MemoryCommsStore  # noqa: E402
from comms.sync import ingest_message, sync_mailbox  # noqa: E402
from core import contact_details as cd  # noqa: E402
from core.config import get_settings  # noqa: E402
from core.espo import EspoError  # noqa: E402
from core.gmail import parse_message  # noqa: E402
from sessions import service as sessions_service  # noqa: E402
from tests.test_comms_sync import FakeEspo, FakeGmail, raw_message  # noqa: E402

PRIMARY = "claire.dorsett@case.example"
SECOND = "ced109@case.example"
ENDED = "claire@oldjob.example"          # Claire ended it; it is Bob's current address now
ENDED_ONLY = "claire@first.example"      # Claire ended it; nobody holds it now
DANA = "dana@case.example"               # a former contact of the partner
BOB = "bob@other.example"
DANA_ENDED = "2026-05-28"                # the day Dana ended on the partner
# tests.test_comms_sync.raw_message is dated 1780000000000 ms: 2026-05-28 UTC.


class MailCrm(cdcrm.Crm):
    """The in-memory CRM, which also answers a manager's records and takes
    the links the ingest writes."""

    RECORDS = {"managedPartners": "CPartnerProfile", "engagements1": "CEngagement"}

    async def list_related(self, entity, record_id, link, *, select=None, max_size=200, **kw):
        if entity == comms_crm.MENTOR_PROFILE:
            self.calls.append(("list_related", entity, record_id, link))
            if link not in self.RECORDS:
                raise EspoError(f"list_related {entity}/{link} failed: HTTP 404 Not Found")
            rows = self.records.get(self.RECORDS[link], {})
            return {"list": [copy.deepcopy(rows[i]) for i in self.links.get((entity, record_id, link), [])]}
        return await super().list_related(entity, record_id, link, select=select, max_size=max_size)

    async def relate(self, entity, record_id, link, related_id):
        self.calls.append(("relate", entity, record_id, link, related_id))

    def lists_of(self, entity):
        return [c for c in self.calls if c[0] == "list" and c[1] == entity]


def _entry(crm, contact_id, kind, **fields):
    crm._names(crm.put(cdcrm.ENTITY, {"kind": kind, "contactId": contact_id, "isPrimary": False,
                                      "startDate": "2025-01-01", "endDate": None, **fields}))


def seeded(record_type: bool = True) -> MailCrm:
    """One manager with two partners. think[box] (P1): Claire Dorsett, an
    active contact with two current addresses and two ended ones, and Dana
    Whitfield, a former contact. Other Org (P2): Bob, whose current address
    is one Claire ended."""
    crm = MailCrm(record_type=record_type)
    crm.put("CMentorProfile", {"id": "mp1", "name": "Mentor One", "cbmEmail": "m1@cbmentors.org",
                               "assignedUserId": "u1", "contactRecordId": "c-m1"})
    crm.put("CPartnerProfile", {"id": "P1", "name": "think[box]", "partnershipStatus": "Active"})
    crm.put("CPartnerProfile", {"id": "P2", "name": "Other Org", "partnershipStatus": "Active"})
    crm.link("CMentorProfile", "mp1", "managedPartners", "P1", "P2")
    crm.put("Contact", cdcrm.contact("Claire Dorsett", id="claire", emails=(PRIMARY, SECOND)))
    crm.put("Contact", cdcrm.contact("Dana Whitfield", id="dana", emails=(DANA,)))
    crm.put("Contact", cdcrm.contact("Bob Other", id="bob", emails=(BOB, ENDED)))
    crm.link("CPartnerProfile", "P1", "contacts", "claire", "dana")
    crm.link("CPartnerProfile", "P2", "contacts", "bob")
    if record_type:
        _entry(crm, "claire", cd.KIND_EMAIL, value=PRIMARY, label="Work", isPrimary=True)
        _entry(crm, "claire", cd.KIND_EMAIL, value=SECOND, label="Sends from")
        _entry(crm, "claire", cd.KIND_EMAIL, value=ENDED, endDate="2024-05-01")
        _entry(crm, "claire", cd.KIND_EMAIL, value=ENDED_ONLY, endDate="2022-03-01")
        _entry(crm, "claire", cd.KIND_RECORD, partnerProfileId="P1")
        _entry(crm, "dana", cd.KIND_EMAIL, value=DANA, isPrimary=True)
        _entry(crm, "dana", cd.KIND_RECORD, partnerProfileId="P1", startDate="2023-02-01", endDate=DANA_ENDED)
        _entry(crm, "bob", cd.KIND_EMAIL, value=BOB, isPrimary=True)
        _entry(crm, "bob", cd.KIND_EMAIL, value=ENDED)
        _entry(crm, "bob", cd.KIND_RECORD, partnerProfileId="P2")
    crm.calls.clear()
    return crm


class Cfg:
    comms_scope_rebuild_seconds = 3600
    comms_engagement_statuses_list = ["Active"]
    comms_partner_excluded_statuses_list: list = []
    comms_internal_domains_list = ["cbmentors.org"]
    mentor_email_domain = "cbmentors.org"
    gmail_backfill = "newer_than:365d"
    gmail_dead_letter_passes = 5
    request_timeout_seconds = 20


class CfgOn(Cfg):
    contact_details = True


class CfgBoth(CfgOn):
    contact_all_addresses = True


class CfgTask1(Cfg):
    contact_all_addresses = True


@pytest.fixture(autouse=True)
def _clear(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)          # no local .env
    for name in ("CONTACT_DETAILS", "CONTACT_ALL_ADDRESSES"):
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    comms_crm.reset_address_cache()
    scopes.reset()
    yield
    get_settings.cache_clear()
    comms_crm.reset_address_cache()
    scopes.reset()


def _web(monkeypatch, crm, *, details=True, all_addresses=False):
    """The web process's switches, and the in-memory CRM as the
    organisation-wide key's client."""
    if details:
        monkeypatch.setenv("CONTACT_DETAILS", "true")
    if all_addresses:
        monkeypatch.setenv("CONTACT_ALL_ADDRESSES", "true")
    get_settings.cache_clear()
    monkeypatch.setattr(cd, "system_client", lambda settings=None: crm)


def _record(found, record_id):
    return next(r for s in found for r in s.records if r.id == record_id)


# --- the scope of a record -------------------------------------------------------------------

async def test_a_records_scope_holds_every_address_of_its_active_contacts_and_none_of_a_former_one():
    found = await comms_crm.build_scopes(seeded(), CfgOn())
    p1 = _record(found, "P1")
    # Claire is active: her two current addresses and the ended one nobody
    # else holds. ENDED is Bob's current address now, so it is not hers (CD4).
    assert p1.addresses == {PRIMARY, SECOND, ENDED_ONLY}
    assert p1.contact_ids == {"claire"}
    # Dana is a former contact: nothing of hers is in the record's addresses.
    assert DANA not in p1.addresses and "dana" not in p1.contact_ids
    assert p1.former == {DANA: (DANA_ENDED, "dana")}


async def test_an_address_two_contacts_hold_goes_to_the_one_for_whom_it_is_current():
    found = await comms_crm.build_scopes(seeded(), CfgOn())
    assert _record(found, "P2").addresses == {BOB, ENDED}
    assert ENDED not in _record(found, "P1").addresses
    scope = found[0]
    assert [r.id for r in scope.records_for({ENDED}, "2026-05-28 10:00:00")] == ["P2"]


async def test_an_address_ended_for_everyone_goes_to_whoever_ended_it_last():
    crm = seeded()
    _entry(crm, "bob", cd.KIND_EMAIL, value=ENDED_ONLY, endDate="2020-01-01")   # Bob ended it first
    found = await comms_crm.build_scopes(crm, CfgOn())
    assert ENDED_ONLY in _record(found, "P1").addresses         # Claire ended it in 2022
    assert ENDED_ONLY not in _record(found, "P2").addresses


async def test_an_address_two_contacts_hold_as_current_files_on_both_records_as_before():
    crm = seeded()
    _entry(crm, "bob", cd.KIND_EMAIL, value=SECOND)             # a shared mailbox, current for both
    found = await comms_crm.build_scopes(crm, CfgOn())
    assert SECOND in _record(found, "P1").addresses and SECOND in _record(found, "P2").addresses


async def test_an_internal_address_in_an_entry_never_defines_a_scope():
    crm = seeded()
    _entry(crm, "claire", cd.KIND_EMAIL, value="claire@cbmentors.org")
    found = await comms_crm.build_scopes(crm, CfgOn())
    assert "claire@cbmentors.org" not in _record(found, "P1").addresses


async def test_a_record_whose_contacts_are_all_former_still_files_their_past_mail():
    crm = seeded()
    crm.links[("CPartnerProfile", "P1", "contacts")] = ["dana"]
    found = await comms_crm.build_scopes(crm, CfgOn())
    p1 = _record(found, "P1")
    assert p1.addresses == set() and p1.former == {DANA: (DANA_ENDED, "dana")}


async def test_the_entries_cost_one_list_read_for_all_contacts_not_one_per_contact():
    crm = seeded()
    await comms_crm.build_scopes(crm, CfgOn())
    # One read of every contact's Email and Record contact entries, and one
    # lookup of the ended addresses. No single read of any contact.
    assert len(crm.lists_of(cdcrm.ENTITY)) == 2
    assert crm.count("get", "Contact") == 0
    assert all(call[2] <= 200 for call in crm.lists_of(cdcrm.ENTITY))


# --- a former contact: past mail is filed, new mail is not -----------------------------------

async def test_a_former_contacts_mail_is_filed_by_the_messages_date():
    scope = (await comms_crm.build_scopes(seeded(), CfgOn()))[0]
    on_the_day = scope.records_for({DANA}, f"{DANA_ENDED} 23:59:59")
    assert [r.id for r in on_the_day] == ["P1"]
    # The copy names the former contact too, so the conversation is linked to her.
    assert on_the_day[0].contact_ids == {"claire", "dana"}
    assert _record([scope], "P1").contact_ids == {"claire"}            # the scope itself is unchanged
    assert [r.id for r in scope.records_for({DANA}, "2025-01-15 09:00:00")] == ["P1"]
    assert scope.records_for({DANA}, "2026-05-29 00:00:01") == []      # the day after: new mail
    assert scope.records_for({DANA}, "") == []                         # no date is never "past"
    # An active contact's address has no date test.
    assert [r.id for r in scope.records_for({SECOND}, "2031-01-01 00:00:00")] == ["P1"]


async def test_new_mail_from_a_former_contact_is_not_filed_and_past_mail_is():
    scope = (await comms_crm.build_scopes(seeded(), CfgOn()))[0]
    espo, store = FakeEspo(), MemoryCommsStore()
    past = parse_message(raw_message(mid="m-past", thread="t-past", frm=DANA, to=scope.mailbox))
    assert past.sent_at.startswith(DANA_ENDED)
    conv = await ingest_message(espo, store, scope, past)
    assert conv and (comms_crm.CONVERSATION, conv, "partnerProfiles", "P1") in espo.relates
    assert (comms_crm.CONVERSATION, conv, comms_crm.CONTACTS_LINK, "dana") in espo.relates

    new = raw_message(mid="m-new", thread="t-new", frm=DANA, to=scope.mailbox)
    new["internalDate"] = str(1780000000000 + 2 * 86400 * 1000)        # two days later
    relates = list(espo.relates)
    assert await ingest_message(espo, store, scope, parse_message(new)) is None
    assert espo.relates == relates                                     # nothing was linked


async def test_mail_from_an_ended_address_of_an_active_contact_is_filed():
    scope = (await comms_crm.build_scopes(seeded(), CfgOn()))[0]
    espo = FakeEspo()
    late = raw_message(mid="m1", frm=ENDED_ONLY, to=scope.mailbox)
    late["internalDate"] = str(1780000000000 + 400 * 86400 * 1000)     # long after it ended
    conv = await ingest_message(espo, MemoryCommsStore(), scope, parse_message(late))
    assert conv and (comms_crm.CONVERSATION, conv, "partnerProfiles", "P1") in espo.relates


# --- the switches ----------------------------------------------------------------------------

async def test_switch_off_the_scope_is_todays_and_with_task_ones_switch_it_is_task_ones():
    crm = seeded()
    today = await comms_crm.build_scopes(crm, Cfg())
    # Every linked contact, the primary address each; Dana is a contact as before.
    assert _record(today, "P1").addresses == {PRIMARY, DANA}
    assert _record(today, "P1").contact_ids == {"claire", "dana"}
    assert _record(today, "P1").former == {} and crm.lists_of(cdcrm.ENTITY) == []
    assert not any(c[0] == "metadata" for c in crm.calls)

    crm = seeded()
    task1 = await comms_crm.build_scopes(crm, CfgTask1())
    assert _record(task1, "P1").addresses == {PRIMARY, SECOND, DANA}   # the built-in list, nothing ended
    assert _record(task1, "P1").former == {} and crm.lists_of(cdcrm.ENTITY) == []


async def test_both_switches_on_adds_what_the_built_in_list_holds():
    crm = seeded()
    crm.records["Contact"]["claire"]["emailAddressData"].append(cdcrm.email_row("claire@new.example"))
    found = await comms_crm.build_scopes(crm, CfgBoth())
    # An address added in the CRM directly, not yet adopted by the nightly check.
    assert _record(found, "P1").addresses == {PRIMARY, SECOND, ENDED_ONLY, "claire@new.example"}


async def test_a_crm_without_the_record_type_builds_the_scope_as_with_the_switch_off():
    crm = seeded(record_type=False)
    found = await comms_crm.build_scopes(crm, CfgOn())
    assert _record(found, "P1").addresses == {PRIMARY, DANA}
    assert _record(found, "P1").contact_ids == {"claire", "dana"}
    assert crm.lists_of(cdcrm.ENTITY) == []


@pytest.mark.parametrize("settings, expected", [(CfgOn, {PRIMARY, DANA}), (CfgBoth, {PRIMARY, SECOND, DANA})])
async def test_entries_that_cannot_be_read_fall_back_and_say_so(caplog, settings, expected):
    crm = seeded()
    crm.fail.add(("list", cdcrm.ENTITY))
    with caplog.at_level(logging.WARNING, logger="cbm_intake.comms.crm"):
        found = await comms_crm.build_scopes(crm, settings())
    p1 = _record(found, "P1")
    assert p1.addresses == expected and p1.contact_ids == {"claire", "dana"} and p1.former == {}
    assert "contact details unreadable" in caplog.text


async def test_a_failing_lookup_of_ended_addresses_changes_no_record(monkeypatch, caplog):
    async def boom(*a, **kw):
        raise RuntimeError("lookup down")

    monkeypatch.setattr(cd, "lookup_many", boom)
    with caplog.at_level(logging.WARNING, logger="cbm_intake.comms.crm"):
        found = await comms_crm.build_scopes(seeded(), CfgOn())
    # Nothing half-applied: Dana is not former, no ended address is added.
    assert _record(found, "P1").addresses == {PRIMARY, DANA} and _record(found, "P1").former == {}
    assert "contact details unreadable" in caplog.text


# --- how the scopes learn of a change to the entries -----------------------------------------

def _checks(crm):
    return [c[1] for c in crm.calls if c[0] == "list" and c[2] == 1]


async def test_the_change_check_asks_about_contact_detail_once_a_pass_only_with_the_switch_on():
    crm = seeded()
    first = await scopes.scopes_for_pass(crm, CfgOn())
    crm.calls.clear()
    assert await scopes.scopes_for_pass(crm, CfgOn()) is first
    # One one-row read per watched record type and one for Contact Detail: nothing else.
    assert _checks(crm) == [*scopes.WATCHED_ENTITIES, cdcrm.ENTITY]
    assert len(crm.calls) == len(scopes.WATCHED_ENTITIES) + 1

    scopes.reset()
    crm = seeded()
    first = await scopes.scopes_for_pass(crm, Cfg())
    crm.calls.clear()
    assert await scopes.scopes_for_pass(crm, Cfg()) is first
    assert _checks(crm) == list(scopes.WATCHED_ENTITIES)               # switch off: as before


async def test_ending_a_contact_on_a_record_rebuilds_the_scopes_at_the_next_pass():
    crm = seeded()
    first = await scopes.scopes_for_pass(crm, CfgOn())
    assert _record(first, "P1").contact_ids == {"claire"}
    # End on this record writes the entry alone: neither the partner nor the
    # contact is modified, so only the Contact Detail check can see it.
    entry = crm.entries(kind=cd.KIND_RECORD, contactId="claire")[0]
    entry["endDate"], entry["modifiedAt"] = "2026-12-15", "2099-01-01 00:00:00"
    second = await scopes.scopes_for_pass(crm, CfgOn())
    assert second is not first
    assert _record(second, "P1").addresses == set()
    assert set(_record(second, "P1").former) == {PRIMARY, SECOND, ENDED_ONLY, DANA}


async def test_a_crm_without_the_record_type_is_not_rebuilt_every_pass():
    crm = seeded(record_type=False)
    first = await scopes.scopes_for_pass(crm, CfgOn())
    assert await scopes.scopes_for_pass(crm, CfgOn()) is first         # the 404 is "nothing to watch"


async def test_a_change_check_on_contact_detail_that_fails_rebuilds():
    crm = seeded()
    first = await scopes.scopes_for_pass(crm, CfgOn())
    crm.fail.add(("list", cdcrm.ENTITY))
    second = await scopes.scopes_for_pass(crm, CfgOn())
    assert second is not first                                         # fail open to freshness
    # And the rebuild itself fell back: every linked contact, the primary each.
    assert _record(second, "P1").addresses == {PRIMARY, DANA}


class QueryGmail(FakeGmail):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.queries: list[str] = []

    async def list_messages(self, query, page_token=None, max_results=100):
        self.queries.append(query)
        return await super().list_messages(query, page_token, max_results)


async def test_a_new_entry_triggers_the_backfill_of_past_mail_for_that_address():
    crm, store, espo = seeded(), MemoryCommsStore(), FakeEspo()
    scope = (await scopes.scopes_for_pass(crm, CfgOn()))[0]
    await store.save_sync_state(scope.mailbox, history_id="100", initial_done=True,
                                known_addresses=scope.query_addresses)
    # A member adds an address to Claire: a new entry, modified now.
    _entry(crm, "claire", cd.KIND_EMAIL, value="claire@new.example", modifiedAt="2099-01-01 00:00:00")
    scope = (await scopes.scopes_for_pass(crm, CfgOn()))[0]
    assert "claire@new.example" in scope.all_addresses
    gmail = QueryGmail(scope.mailbox, history=[], profile_history="200", messages={
        "old1": raw_message(mid="old1", frm="claire@new.example", to=scope.mailbox)})
    stats = await sync_mailbox(gmail, espo, store, scope, CfgOn())
    assert len(gmail.queries) == 1 and "claire@new.example" in gmail.queries[0]
    assert PRIMARY not in gmail.queries[0]                             # only the new address
    assert stats["stored"] == 1
    state = await store.get_sync_state(scope.mailbox)
    assert "claire@new.example" in state.known_addresses
    # The next pass has nothing new to backfill.
    again = QueryGmail(scope.mailbox, history=[], profile_history="200")
    await sync_mailbox(again, espo, store, scope, CfgOn())
    assert again.queries == []


async def test_ending_a_contact_runs_no_backfill_and_their_address_stays_searched():
    crm, store = seeded(), MemoryCommsStore()
    scope = (await comms_crm.build_scopes(crm, CfgOn()))[0]
    assert DANA in scope.query_addresses and DANA not in scope.all_addresses
    await store.save_sync_state(scope.mailbox, history_id="100", initial_done=True,
                                known_addresses=scope.query_addresses)
    entry = crm.entries(kind=cd.KIND_RECORD, contactId="claire")[0]
    entry["endDate"] = "2026-12-15"
    scope = (await comms_crm.build_scopes(crm, CfgOn()))[0]
    gmail = QueryGmail(scope.mailbox, history=[], profile_history="200")
    await sync_mailbox(gmail, FakeEspo(), store, scope, CfgOn())
    assert gmail.queries == []


# --- the send guard --------------------------------------------------------------------------

PARTNER_CFG = SimpleNamespace(parent_entity="CPartnerProfile", parent_contacts_link="contacts")
USER = {"userId": "u1", "userName": "m1", "name": "Mentor One"}


class SendGmail:
    mailbox = "m1@cbmentors.org"

    def __init__(self):
        self.sent = []

    async def send(self, mime, thread_id=None):
        self.sent.append(mime)
        return {"id": "gsent1"}

    async def get_message(self, message_id):
        return raw_message(mid=message_id, frm=self.mailbox, to=SECOND, rfc_id="sent-rfc")


async def _send(crm, to, **kw):
    gmail = SendGmail()
    result = await comms_service.send_message(
        settings=None, api_client=crm, store=MemoryCommsStore(), gmail=gmail, cfg=PARTNER_CFG,
        parent_id="P1", user=USER, to=to, subject="Hello", body_html="<p>Hello</p>", **kw)
    return gmail, result


async def test_the_send_guard_accepts_a_current_second_address(monkeypatch):
    crm = seeded()
    _web(monkeypatch, crm)
    gmail, result = await _send(crm, [SECOND])
    assert len(gmail.sent) == 1 and gmail.sent[0]["To"] == SECOND
    assert result["gmailMessageId"] == "gsent1"


@pytest.mark.parametrize("confirmed", [False, True])
async def test_the_send_guard_refuses_an_ended_address_in_words(monkeypatch, confirmed):
    crm = seeded()
    _web(monkeypatch, crm)
    gmail = SendGmail()
    with pytest.raises(comms_service.CommsError) as refused:
        await comms_service.send_message(
            settings=None, api_client=crm, store=MemoryCommsStore(), gmail=gmail, cfg=PARTNER_CFG,
            parent_id="P1", user=USER, to=[PRIMARY], cc=[ENDED_ONLY], subject="Hello",
            body_html="<p>Hello</p>", allow_unknown_recipients=confirmed)
    assert str(refused.value) == (
        "claire@first.example is an ended email address of Claire Dorsett. Nothing is sent to an "
        "ended address. Choose a current address for this person, or remove this address.")
    assert gmail.sent == []                                            # refused whole, never dropped silently


async def test_two_ended_addresses_are_each_named():
    words = comms_service.ended_address_words({"a@x.example": "Ann Lee", "b@x.example": ""})
    assert words == ("a@x.example is an ended email address of Ann Lee. b@x.example is an ended email "
                     "address. Nothing is sent to an ended address. Choose a current address for each "
                     "person, or remove these addresses.")


async def test_an_address_someone_else_now_holds_is_an_unknown_recipient_not_an_ended_one(monkeypatch):
    crm = seeded()
    _web(monkeypatch, crm)
    with pytest.raises(comms_service.CommsError) as refused:
        await _send(crm, [ENDED])                                      # Bob's current address (CD4)
    assert "aren't contacts on this record" in str(refused.value)
    gmail, _ = await _send(crm, [ENDED], allow_unknown_recipients=True)
    assert len(gmail.sent) == 1


async def test_a_former_contact_is_an_unknown_recipient_the_member_must_confirm(monkeypatch):
    crm = seeded()
    _web(monkeypatch, crm)
    with pytest.raises(comms_service.CommsError) as refused:
        await _send(crm, [DANA])
    assert "aren't contacts on this record: " + DANA in str(refused.value)
    gmail, _ = await _send(crm, [DANA], allow_unknown_recipients=True)
    assert len(gmail.sent) == 1


async def test_the_record_reference_sorts_active_former_current_and_ended(monkeypatch):
    crm = seeded()
    _web(monkeypatch, crm)
    ref = await comms_service._record_ref(crm, PARTNER_CFG, "P1")
    assert ref.contact_ids == {"claire"}
    assert ref.sendable == {PRIMARY, SECOND}
    assert ref.addresses == {PRIMARY, SECOND, ENDED, ENDED_ONLY}       # ended ones still match her mail
    assert ref.ended_addresses == {ENDED: "Claire Dorsett", ENDED_ONLY: "Claire Dorsett"}
    assert ref.former == {DANA: (DANA_ENDED, "dana")}
    assert ref.contact_by_address[SECOND] == "claire"


@pytest.mark.parametrize("all_addresses, known", [(False, {PRIMARY, DANA}), (True, {PRIMARY, SECOND, DANA})])
async def test_switch_off_the_send_guard_is_todays_or_task_ones(monkeypatch, all_addresses, known):
    crm = seeded()
    _web(monkeypatch, crm, details=False, all_addresses=all_addresses)
    ref = await comms_service._record_ref(crm, PARTNER_CFG, "P1")
    assert ref.addresses == known and ref.sendable is None and ref.former == {}
    assert ref.contact_ids == {"claire", "dana"} and crm.lists_of(cdcrm.ENTITY) == []
    # An ended address is, as before, only an address that is not a contact's.
    with pytest.raises(comms_service.CommsError) as refused:
        await _send(crm, [ENDED_ONLY])
    assert "aren't contacts on this record" in str(refused.value)
    gmail, _ = await _send(crm, [ENDED_ONLY], allow_unknown_recipients=True)
    assert len(gmail.sent) == 1
    assert crm.lists_of(cdcrm.ENTITY) == []


async def test_the_send_guard_still_works_when_the_entries_cannot_be_read(monkeypatch, caplog):
    crm = seeded()
    _web(monkeypatch, crm)
    crm.fail.add(("list", cdcrm.ENTITY))
    with caplog.at_level(logging.WARNING):
        gmail, _ = await _send(crm, [PRIMARY])
    assert len(gmail.sent) == 1 and "contact details unreadable" in caplog.text


async def test_the_contact_pages_reference_allows_current_addresses_and_refuses_an_ended_one(monkeypatch):
    crm = seeded()
    _web(monkeypatch, crm)
    ref = await comms_service.contact_ref(crm, "claire")
    assert ref.sendable == {PRIMARY, SECOND} and ENDED_ONLY in ref.addresses
    gmail = SendGmail()
    with pytest.raises(comms_service.CommsError) as refused:
        await comms_service.send_message(
            settings=None, api_client=crm, store=MemoryCommsStore(), gmail=gmail, user=USER, ref=ref,
            to=[ENDED_ONLY], subject="Hello", body_html="<p>Hello</p>", allow_unknown_recipients=True)
    assert "is an ended email address of Claire Dorsett" in str(refused.value) and gmail.sent == []


# --- what the composer is offered -------------------------------------------------------------

async def test_the_composer_is_offered_a_contacts_current_addresses_with_their_labels(monkeypatch):
    crm = seeded()
    _web(monkeypatch, crm)
    rows = [{"id": "claire", "name": "Claire Dorsett", "emailAddress": PRIMARY},
            {"id": "dana", "name": "Dana Whitfield", "emailAddress": DANA}]
    await comms_service.offer_addresses(crm, rows)
    assert rows[0]["emails"] == [
        {"address": PRIMARY, "label": "Work", "primary": True},
        {"address": SECOND, "label": "Sends from", "primary": False},
    ]
    assert "emails" not in rows[1]                                     # one address: the row is as before
    assert all(e["address"] not in (ENDED, ENDED_ONLY) for e in rows[0]["emails"])
    assert len(crm.lists_of(cdcrm.ENTITY)) == 1                        # one read for every row


async def test_a_records_detail_hands_the_composer_the_choice(monkeypatch):
    from sessions import details
    from sessions.config import PARTNER

    crm = seeded()
    _web(monkeypatch, crm)
    monkeypatch.setattr(details, "detail_system", lambda: crm)
    rows = [sessions_service._contact_row(c) for c in await sessions_service.record_contacts(
        PARTNER, crm, "P1", select="name,emailAddress,phoneNumber,title")]
    await comms_service.offer_addresses(sessions_service.contacts_system(), rows)
    assert [r["name"] for r in rows] == ["Claire Dorsett"]             # Dana is former: not offered at all
    assert rows[0]["email"] == PRIMARY
    assert [e["address"] for e in rows[0]["emails"]] == [PRIMARY, SECOND]
    code = (ROOT / "sessions/service.py").read_text(encoding="utf-8")
    detail = code[code.index("async def get_detail("):code.index("sessions_data = await client.list_related(")]
    assert "await comms_service.offer_addresses(contacts_system(), contacts)" in detail


@pytest.mark.parametrize("why", ["switch off", "no record type", "unreadable", "no client"])
async def test_the_composer_is_offered_the_primary_alone_where_no_history_is_kept(monkeypatch, why):
    crm = seeded(record_type=why != "no record type")
    _web(monkeypatch, crm, details=why != "switch off")
    if why == "unreadable":
        crm.fail.add(("list", cdcrm.ENTITY))
    rows = [{"id": "claire", "name": "Claire Dorsett", "emailAddress": PRIMARY}]
    await comms_service.offer_addresses(None if why == "no client" else crm, rows)
    assert rows == [{"id": "claire", "name": "Claire Dorsett", "emailAddress": PRIMARY}]


def test_the_composer_draws_the_choice_and_refuses_an_ended_address_in_its_message_place():
    js = (ROOT / "frontend/shared/compose.js").read_text(encoding="utf-8")
    # The choice: one select per contact with several current addresses,
    # named for a screen reader, each choice with its label.
    for part in ('pick.className = "sx__addr-select"', '"Email address for " + (c.name || c.email)',
                 "function addressChoiceText(o)", "function offeredAddresses(c)"):
        assert part in js, part
    # The refusal: the lookup's own words, in the foot, and no row to add it.
    refusal = js[js.index("var endedWords"):js.index('var head = document.createElement("p"); head.className = "sx__notice is-warn";')]
    assert "lookups[a].ended" in refusal and "footErr(endedWords.join" in refusal and "return;" in refusal
    # Nothing here disables a control (UI-8).
    choice = js[js.index("function offeredAddresses(c)"):js.index("// Free-entry field for anyone not on the record")]
    assert ".disabled" not in choice
    css = (ROOT / "frontend/shared/compose.css").read_text(encoding="utf-8")
    assert ".sx__addr-select" in css and ".sx__addr-pick" in css


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_page_scripts_parse():
    subprocess.run(["node", "--check", str(ROOT / "frontend/shared/compose.js")], check=True)
    subprocess.run(["node", "--check", str(ROOT / "directory/frontend/record.js")], check=True)


def test_the_contact_page_collects_other_current_addresses_and_never_an_ended_one():
    js = (ROOT / "directory/frontend/record.js").read_text(encoding="utf-8")
    collect = js[js.index("function collectContactEmails()"):js.index("// ---- Communications: conversation list")]
    # A field from the lists is taken only when it is an email (a current
    # one): an ended entry travels as text and is never an email field.
    assert 'f.type !== "email" || !f.value || !f.detail || !detail.contactLists' in collect
    assert "other: other" in collect and "Primary email" in collect
    assert "!c.other" in js                                            # offered unticked


# --- the address lookup and Add an address ---------------------------------------------------

async def test_the_lookup_says_an_ended_address_is_ended_in_the_guards_words(monkeypatch):
    crm = seeded()
    _web(monkeypatch, crm)
    found = await comms_service.lookup_contact_by_email(crm, ENDED_ONLY.upper())
    assert found["found"] is True and found["ended"] is True
    assert found["contact"] == {"id": "claire", "name": "Claire Dorsett"}
    assert found["message"] == comms_service.ended_address_words({ENDED_ONLY: "Claire Dorsett"})


async def test_the_lookup_names_the_current_holder_of_an_address_another_contact_ended(monkeypatch):
    crm = seeded()
    _web(monkeypatch, crm)
    found = await comms_service.lookup_contact_by_email(crm, ENDED)
    assert found["found"] is True and "ended" not in found
    assert found["contact"]["id"] == "bob"


async def test_the_lookup_knows_a_second_current_address(monkeypatch):
    crm = seeded()
    _web(monkeypatch, crm)
    found = await comms_service.lookup_contact_by_email(crm, SECOND)
    assert found["found"] is True and found["contact"]["id"] == "claire" and "ended" not in found


async def test_switch_off_the_lookup_is_the_read_it_always_was(monkeypatch):
    crm = seeded()
    _web(monkeypatch, crm, details=False)
    found = await comms_service.lookup_contact_by_email(crm, ENDED_ONLY)
    assert found == {"found": False}                                   # the built-in fields do not hold it
    assert crm.lists_of(cdcrm.ENTITY) == []
    assert [c[1] for c in crm.calls] == ["Contact"]


async def test_add_an_address_goes_through_the_engine(monkeypatch):
    crm = seeded()
    _web(monkeypatch, crm)
    monkeypatch.setattr(cd, "today_iso", lambda: "2026-12-15")
    result = await comms_service.add_contact_address(crm, "claire", " Claire@Third.example ")
    entry = crm.entries(kind=cd.KIND_EMAIL, contactId="claire", value="claire@third.example")
    assert len(entry) == 1 and entry[0]["startDate"] == "2026-12-15" and not entry[0].get("endDate")
    held = [r["emailAddress"] for r in crm.records["Contact"]["claire"]["emailAddressData"]]
    assert held == [PRIMARY, SECOND, "claire@third.example"]           # the built-in list, same action
    assert result["fields"][cd.KIND_EMAIL] == {"from": None, "to": "claire@third.example"}
    # Adding it again writes nothing.
    writes = [c for c in crm.calls if c[0] in ("create", "update")]
    assert await comms_service.add_contact_address(crm, "claire", "claire@third.example") == {}
    assert [c for c in crm.calls if c[0] in ("create", "update")] == writes


async def test_add_an_address_with_the_switch_off_is_task_ones_write_or_todays(monkeypatch):
    crm = seeded()
    _web(monkeypatch, crm, details=False, all_addresses=True)
    assert await comms_service.add_contact_address(crm, "dana", "dana@two.example") == {}
    assert crm.entries(contactId="dana", value="dana@two.example") == []
    assert [r["emailAddress"] for r in crm.records["Contact"]["dana"]["emailAddressData"]] == [DANA, "dana@two.example"]

    crm = seeded()
    _web(monkeypatch, crm, details=False)
    monkeypatch.delenv("CONTACT_ALL_ADDRESSES")
    get_settings.cache_clear()
    assert await comms_service.add_contact_address(crm, "dana", "dana@two.example") == {}
    assert [r["emailAddress"] for r in crm.records["Contact"]["dana"]["emailAddressData"]] == [DANA, "dana@two.example"]
    assert crm.lists_of(cdcrm.ENTITY) == []
