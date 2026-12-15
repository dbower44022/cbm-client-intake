"""Every address of a contact (#136, prds/136-contact-details-plan.md, task 1).

Behind ``CONTACT_ALL_ADDRESSES`` (off by default):

- the mail sync's scope holds every email address of a record's contacts;
- a save that changes a contact's primary email or phone sends the full list,
  with the old value kept;
- adding an address keeps the opt-out and invalid marks;
- the contact's form lists the other addresses, with Add.

Off, every one of these sends exactly what it sent before.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from comms import crm as comms_crm
from comms import service as comms_service
from core import contact_details
from core.config import get_settings
from core.espo import EspoError
from core.settings_registry import SETTINGS
from sessions import details
from sessions.config import PARTNER, SPONSOR

ROOT = Path(__file__).resolve().parents[1]
SWITCH = "CONTACT_ALL_ADDRESSES"


@pytest.fixture(autouse=True)
def _clear(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)          # no local .env
    monkeypatch.delenv(SWITCH, raising=False)
    get_settings.cache_clear()
    comms_crm.reset_address_cache()
    yield
    get_settings.cache_clear()
    comms_crm.reset_address_cache()


def _on(monkeypatch):
    monkeypatch.setenv(SWITCH, "true")
    get_settings.cache_clear()


def _entry(address, primary=False, opt_out=False, invalid=False):
    return {"emailAddress": address, "lower": address.lower(), "primary": primary,
            "optOut": opt_out, "invalid": invalid}


def _phone(number, primary=False, type_="Mobile"):
    return {"phoneNumber": number, "primary": primary, "type": type_, "optOut": False, "invalid": False}


CLAIRE = {
    "name": "Claire Dorsett", "emailAddress": "claire.dorsett@case.example",
    "emailAddressData": [_entry("claire.dorsett@case.example", primary=True),
                         _entry("ced109@case.example")],
    "phoneNumber": "+12165550100",
    "phoneNumberData": [_phone("+12165550100", primary=True, type_="Office")],
    "modifiedAt": "2026-12-14 10:00:00",
}


# --- the setting -------------------------------------------------------------------------------

def test_the_switch_is_off_by_default_and_registered_for_both_components():
    assert get_settings().contact_all_addresses is False
    assert contact_details.enabled() is False
    spec = next(s for s in SETTINGS if s.key == "contact_all_addresses")
    assert spec.kind == "bool" and spec.component == "both"
    fixture = json.loads((ROOT / "tests/fixtures/setup_payload_before_integrations.json").read_text())
    rows = [s for g in fixture["groups"] for s in g["settings"] if s["key"] == "contact_all_addresses"]
    assert len(rows) == 1 and rows[0]["component"] == "both"


def test_the_switch_follows_the_settings_object_it_is_given(monkeypatch):
    class Pass:                           # the worker's settings for one pass
        contact_all_addresses = True

    assert contact_details.enabled(Pass()) is True
    assert contact_details.enabled(object()) is False       # an older settings object: off
    _on(monkeypatch)
    assert contact_details.enabled() is True


# --- the lists (pure) -------------------------------------------------------------------------

def test_a_changed_primary_email_keeps_the_old_address_as_a_further_value():
    rows = contact_details.emails_with_primary(CLAIRE, "Claire@New.example")
    assert [(r["emailAddress"], r["primary"]) for r in rows] == [
        ("Claire@New.example", True),
        ("claire.dorsett@case.example", False),
        ("ced109@case.example", False),
    ]
    assert rows[0]["lower"] == "claire@new.example"
    # The contact's own record is not changed by building the list.
    assert CLAIRE["emailAddressData"][0]["primary"] is True


def test_promoting_an_address_the_contact_already_holds_keeps_its_marks():
    contact = {"emailAddress": "a@x.example", "emailAddressData": [
        _entry("a@x.example", primary=True), _entry("b@x.example", opt_out=True)]}
    rows = contact_details.emails_with_primary(contact, "B@x.example")
    assert rows == [_entry("a@x.example"), _entry("b@x.example", primary=True, opt_out=True)]


@pytest.mark.parametrize("new", ["", None, "  ", "CLAIRE.dorsett@case.example"])
def test_a_cleared_or_unchanged_email_is_left_to_the_plain_write(new):
    assert contact_details.emails_with_primary(CLAIRE, new) is None


def test_no_list_from_the_crm_means_the_plain_write():
    assert contact_details.emails_with_primary({"emailAddress": "a@x.example"}, "b@x.example") is None
    assert contact_details.phones_with_primary({"phoneNumber": "+12165550100"}, "+12165550111") is None


def test_a_changed_primary_phone_keeps_the_old_number_and_its_kind():
    rows = contact_details.phones_with_primary(CLAIRE, "+12165550111", "Mobile")
    assert rows == [_phone("+12165550111", primary=True, type_="Mobile"),
                    _phone("+12165550100", type_="Office")]
    # The same digits written another way are the same number.
    assert contact_details.phones_with_primary(CLAIRE, "+1 (216) 555-0100") is None
    assert contact_details.phones_with_primary(CLAIRE, "") is None


def test_other_emails_are_every_address_but_the_primary():
    assert contact_details.other_emails(CLAIRE) == ["ced109@case.example"]
    assert contact_details.email_addresses(CLAIRE) == [
        "claire.dorsett@case.example", "ced109@case.example"]
    assert contact_details.other_emails({"emailAddress": "a@x.example"}) == []


# --- the mail sync's scopes -------------------------------------------------------------------

class ScopeCfg:
    comms_engagement_statuses_list = ["Active"]
    comms_partner_excluded_statuses_list = []
    comms_internal_domains_list = ["cbmentors.org"]
    mentor_email_domain = "cbmentors.org"


class ScopeCfgOn(ScopeCfg):
    contact_all_addresses = True


class ScopeCrm:
    """One manager, one partner, one contact (Claire). ``contact`` is what a
    single read of the contact returns; the list row never carries the list."""

    def __init__(self, contact=None, fail_get=False):
        self.contact = dict(contact or CLAIRE)
        self.fail_get = fail_get
        self.gets: list[tuple[str, str]] = []
        self.contact_selects: list[str] = []

    async def list(self, entity, *, where=None, select=None, max_size=50, **kw):
        if entity == "CProspect":
            return {"list": []}
        return {"list": [{"id": "mp1", "name": "Mentor One", "cbmEmail": "m1@cbmentors.org",
                          "assignedUserId": "u1", "contactRecordId": "c-m1"}]}

    async def list_related(self, entity, record_id, link, *, select=None, max_size=50, **kw):
        if link == "managedPartners":
            return {"list": [{"id": "p1", "name": "think[box]", "partnershipStatus": "Active"}]}
        if link == "contacts":
            self.contact_selects.append(select)
            row = {"id": "c1", "name": self.contact["name"],
                   "emailAddress": self.contact["emailAddress"]}
            if "modifiedAt" in (select or ""):
                row["modifiedAt"] = self.contact["modifiedAt"]
            return {"list": [row]}
        return {"list": []}

    async def get(self, entity, record_id, select=None):
        self.gets.append((entity, record_id))
        if self.fail_get:
            raise EspoError("get Contact/c1 failed: HTTP 403")
        return {"id": record_id, **self.contact}


def _addresses(scopes):
    return {a for s in scopes for r in s.records for a in r.addresses}


def test_the_scope_build_includes_a_second_address():
    crm = ScopeCrm()
    scopes = asyncio.run(comms_crm.build_scopes(crm, ScopeCfgOn()))
    assert _addresses(scopes) == {"claire.dorsett@case.example", "ced109@case.example"}
    assert crm.gets == [("Contact", "c1")]                  # one read for the one contact


def test_switch_off_the_scope_build_reads_what_it_reads_today():
    crm = ScopeCrm()
    scopes = asyncio.run(comms_crm.build_scopes(crm, ScopeCfg()))
    assert _addresses(scopes) == {"claire.dorsett@case.example"}
    assert crm.gets == []                                   # no read per contact
    assert crm.contact_selects == ["name,emailAddress"]     # the select of before


def test_a_contact_is_read_again_only_when_its_modified_time_changes():
    crm = ScopeCrm()
    asyncio.run(comms_crm.build_scopes(crm, ScopeCfgOn()))
    second = asyncio.run(comms_crm.build_scopes(crm, ScopeCfgOn()))
    assert len(crm.gets) == 1                               # reused
    assert "ced109@case.example" in _addresses(second)      # and still in the scope
    crm.contact["modifiedAt"] = "2026-12-15 09:00:00"
    crm.contact["emailAddressData"] = CLAIRE["emailAddressData"] + [_entry("third@case.example")]
    third = asyncio.run(comms_crm.build_scopes(crm, ScopeCfgOn()))
    assert len(crm.gets) == 2
    assert "third@case.example" in _addresses(third)


def test_a_contact_that_cannot_be_read_keeps_its_primary_and_is_tried_again():
    crm = ScopeCrm(fail_get=True)
    scopes = asyncio.run(comms_crm.build_scopes(crm, ScopeCfgOn()))
    assert _addresses(scopes) == {"claire.dorsett@case.example"}
    crm.fail_get = False
    again = asyncio.run(comms_crm.build_scopes(crm, ScopeCfgOn()))
    assert "ced109@case.example" in _addresses(again)       # the failure was not cached


def test_an_internal_second_address_never_joins_a_record_scope():
    contact = {**CLAIRE, "emailAddressData": CLAIRE["emailAddressData"] + [_entry("claire@cbmentors.org")]}
    scopes = asyncio.run(comms_crm.build_scopes(ScopeCrm(contact), ScopeCfgOn()))
    assert "claire@cbmentors.org" not in _addresses(scopes)


def test_a_contact_no_longer_on_any_record_leaves_the_cache():
    asyncio.run(comms_crm.build_scopes(ScopeCrm(), ScopeCfgOn()))
    assert "c1" in comms_crm._address_cache

    class Empty(ScopeCrm):
        async def list_related(self, entity, record_id, link, **kw):
            return {"list": []}

    asyncio.run(comms_crm.build_scopes(Empty(), ScopeCfgOn()))
    assert comms_crm._address_cache == {}


# --- the send guard and the targeted ingest ---------------------------------------------------

class RefCrm:
    def __init__(self):
        self.selects: list[str] = []
        self.gets: list[str] = []

    async def list_related(self, entity, record_id, link, *, select=None, max_size=50, **kw):
        self.selects.append(select)
        return {"list": [{"id": "c1", "name": "Claire", "emailAddress": CLAIRE["emailAddress"]},
                         {"id": "c2", "name": "Sam", "emailAddress": "sam@case.example"}]}

    async def get(self, entity, record_id, select=None):
        self.gets.append(record_id)
        if record_id == "c2":
            raise EspoError("get Contact/c2 failed: HTTP 403")
        return {"id": "c1", **CLAIRE}


def test_the_record_reference_knows_a_second_address_and_whose_it_is(monkeypatch):
    _on(monkeypatch)
    crm = RefCrm()
    ref = asyncio.run(comms_service._record_ref(crm, PARTNER, "p1"))
    assert ref.addresses == {"claire.dorsett@case.example", "ced109@case.example", "sam@case.example"}
    assert ref.contact_by_address["ced109@case.example"] == "c1"
    assert sorted(crm.gets) == ["c1", "c2"]                 # the unreadable one kept its primary


def test_switch_off_the_record_reference_reads_what_it_reads_today():
    crm = RefCrm()
    ref = asyncio.run(comms_service._record_ref(crm, PARTNER, "p1"))
    assert ref.addresses == {"claire.dorsett@case.example", "sam@case.example"}
    assert crm.gets == [] and crm.selects == ["name,emailAddress"]


# --- a save of a changed primary --------------------------------------------------------------

CONTACT_META = {
    "firstName": {"type": "varchar"}, "lastName": {"type": "varchar"},
    "emailAddress": {"type": "email"}, "phoneNumber": {"type": "phone", "defaultType": "Mobile"},
    "doNotCall": {"type": "bool"},
}


class SaveCrm:
    def __init__(self, contact=None, fail_get=False):
        self.contact = dict(contact or CLAIRE)
        self.fail_get = fail_get
        self.gets: list[str] = []
        self.updates: list[tuple[str, str, dict]] = []

    async def metadata(self, key):
        parts = key.split(".")
        fields = CONTACT_META if parts[1] == "Contact" else {"name": {"type": "varchar"}}
        return fields if len(parts) == 3 else fields[parts[3]]

    async def get(self, entity, record_id, select=None):
        self.gets.append(select or "")
        if self.fail_get:
            raise EspoError("get failed: HTTP 403")
        return {"id": record_id, **self.contact}

    async def update(self, entity, record_id, payload):
        self.updates.append((entity, record_id, payload))
        return {"id": record_id}


def test_a_save_of_a_changed_primary_sends_the_full_list_with_the_old_value_kept(monkeypatch):
    _on(monkeypatch)
    crm = SaveCrm()
    out = asyncio.run(details.save_details(
        crm, "Contact", "c1", {"emailAddress": "claire@new.example", "phoneNumber": "(216) 555-0111"}))
    (_, _, sent), = crm.updates
    assert sent["emailAddress"] == "claire@new.example"
    assert [(r["emailAddress"], r["primary"]) for r in sent["emailAddressData"]] == [
        ("claire@new.example", True), ("claire.dorsett@case.example", False),
        ("ced109@case.example", False)]
    assert sent["phoneNumber"] == "+12165550111"
    assert [(r["phoneNumber"], r["primary"], r["type"]) for r in sent["phoneNumberData"]] == [
        ("+12165550111", True, "Mobile"), ("+12165550100", False, "Office")]
    # The page is told about the fields it sent, never about the lists.
    assert out["saved"] == ["emailAddress", "phoneNumber"]


def test_switch_off_a_save_sends_what_is_sent_today():
    crm = SaveCrm()
    changes = {"emailAddress": "claire@new.example", "phoneNumber": "(216) 555-0111"}
    asyncio.run(details.save_details(crm, "Contact", "c1", changes))
    assert crm.updates == [("Contact", "c1", {"emailAddress": "claire@new.example",
                                               "phoneNumber": "+12165550111"})]
    assert crm.gets == []                                   # and reads nothing more


def test_a_save_that_touches_neither_field_reads_and_adds_nothing(monkeypatch):
    _on(monkeypatch)
    crm = SaveCrm()
    asyncio.run(details.save_details(crm, "Contact", "c1", {"firstName": "Clare"}))
    assert crm.updates == [("Contact", "c1", {"firstName": "Clare"})]
    assert not any("emailAddressData" in g for g in crm.gets)


def test_another_record_type_is_never_given_a_list(monkeypatch):
    _on(monkeypatch)

    class Company(SaveCrm):
        async def metadata(self, key):
            return {"name": {"type": "varchar"}, "emailAddress": {"type": "email"}}

    crm = Company()
    asyncio.run(details.save_details(crm, "Account", "a1", {"emailAddress": "info@new.example"}))
    assert crm.updates == [("Account", "a1", {"emailAddress": "info@new.example"})]


def test_a_contact_that_cannot_be_read_is_saved_as_before(monkeypatch):
    _on(monkeypatch)
    crm = SaveCrm(fail_get=True)
    asyncio.run(details.save_details(crm, "Contact", "c1", {"emailAddress": "claire@new.example"}))
    assert crm.updates == [("Contact", "c1", {"emailAddress": "claire@new.example"})]


def test_switch_off_the_payload_is_the_callers_own_object():
    payload = {"emailAddress": "x@y.example"}
    crm = SaveCrm()
    assert asyncio.run(contact_details.with_kept_values(crm, "c1", payload)) is payload
    assert crm.gets == []


def test_mentor_administration_and_my_profile_save_a_contact_through_the_same_function():
    for path, count in (("mentoradmin/service.py", 1), ("mentorprofile/service.py", 2)):
        src = (ROOT / path).read_text()
        assert src.count("contact_details.with_kept_values(") == count, path
        # No Contact update of a member's typed changes goes round it.
        assert "client.update(CONTACT_ENTITY, contact_id, contact_payload)" not in src, path
        assert "client.update(CONTACT_ENTITY, contact_id, asked)" not in src, path


# --- adding an address ------------------------------------------------------------------------

def test_adding_an_address_keeps_an_opt_out_mark(monkeypatch):
    _on(monkeypatch)
    crm = SaveCrm({"emailAddress": "a@x.example", "emailAddressData": [
        _entry("a@x.example", primary=True, opt_out=True, invalid=True)]})
    asyncio.run(comms_service.add_contact_address(crm, "c1", " Second@X.example "))
    assert crm.updates == [("Contact", "c1", {"emailAddressData": [
        _entry("a@x.example", primary=True, opt_out=True, invalid=True),
        _entry("second@x.example")]})]


def test_adding_an_address_keeps_the_marks_when_the_crm_returns_no_list(monkeypatch):
    # The case that cleared an opt-out: a primary, and an empty list.
    _on(monkeypatch)
    crm = SaveCrm({"emailAddress": "a@x.example", "emailAddressData": [],
                   "emailAddressIsOptedOut": True, "emailAddressIsInvalid": False})
    asyncio.run(comms_service.add_contact_address(crm, "c1", "second@x.example"))
    (_, _, sent), = crm.updates
    assert sent["emailAddressData"][0] == _entry("a@x.example", primary=True, opt_out=True)
    assert sent["emailAddressData"][1] == _entry("second@x.example")
    assert "emailAddressIsOptedOut" in crm.gets[0]


def test_adding_an_address_the_contact_holds_writes_nothing(monkeypatch):
    _on(monkeypatch)
    crm = SaveCrm()
    asyncio.run(comms_service.add_contact_address(crm, "c1", "CED109@case.example"))
    assert crm.updates == []


def test_switch_off_adding_an_address_sends_what_is_sent_today():
    crm = SaveCrm({"emailAddress": "a@x.example", "emailAddressData": []})
    asyncio.run(comms_service.add_contact_address(crm, "c1", "second@x.example"))
    assert crm.gets == ["emailAddress,emailAddressData"]
    assert crm.updates == [("Contact", "c1", {"emailAddressData": [
        {"emailAddress": "a@x.example", "primary": True},
        {"emailAddress": "second@x.example", "primary": False, "optOut": False, "invalid": False}]})]


def test_an_address_that_is_not_one_is_refused_in_words_either_way(monkeypatch):
    for on in (False, True):
        if on:
            _on(monkeypatch)
        with pytest.raises(comms_service.CommsError, match="doesn't look like an email address"):
            asyncio.run(comms_service.add_contact_address(SaveCrm(), "c1", "not-an-address"))


# --- the Details payload and the contact's form -----------------------------------------------

class DetailsCrm(SaveCrm):
    async def metadata(self, key):
        entity = key.split(".")[1]
        return CONTACT_META if entity == "Contact" else {"name": {"type": "varchar"}}

    async def app_user(self):
        return {"acl": {"table": {}}}

    async def get(self, entity, record_id, select=None):
        self.gets.append(f"{entity}:{select or ''}")
        if entity == "Contact":
            if self.fail_get:
                raise EspoError("get Contact failed: HTTP 403")
            return {"id": record_id, **self.contact}
        return {"id": record_id, "name": "A record"}

    async def list_related(self, entity, record_id, link, *, select=None, max_size=50, **kw):
        if "ontacts" in link:
            return {"list": [{"id": "c1", "name": "Claire Dorsett", "firstName": "Claire",
                              "emailAddress": CLAIRE["emailAddress"]}]}
        raise EspoError("list failed: HTTP 404")

    async def list(self, entity, **kw):
        return {"list": []}


@pytest.mark.parametrize("cfg", [PARTNER, SPONSOR], ids=["partner", "funder"])
def test_the_details_payload_lists_a_contacts_other_addresses(monkeypatch, cfg):
    _on(monkeypatch)
    out = asyncio.run(details.build_details(cfg, DetailsCrm(), "r1", "u1"))
    assert out["allAddresses"] is True
    assert out["contacts"][0]["otherEmails"] == ["ced109@case.example"]


def test_a_contact_whose_addresses_cannot_be_read_says_so_and_the_tab_still_loads(monkeypatch):
    _on(monkeypatch)
    out = asyncio.run(details.build_details(PARTNER, DetailsCrm(fail_get=True), "r1", "u1"))
    assert out["contacts"][0]["otherEmails"] is None


@pytest.mark.parametrize("cfg", [PARTNER, SPONSOR], ids=["partner", "funder"])
def test_switch_off_the_details_payload_is_todays(cfg):
    crm = DetailsCrm()
    out = asyncio.run(details.build_details(cfg, crm, "r1", "u1"))
    assert "allAddresses" not in out
    assert "otherEmails" not in out["contacts"][0]
    assert not any(g.startswith("Contact:") for g in crm.gets)   # no read per contact


def _block():
    js = (ROOT / "sessions/frontend/app.js").read_text()
    start = js.index("function otherEmailsBlock(sec)")
    return js, js[start:js.index("\n  }\n", start)]


def test_the_form_draws_the_list_only_where_the_server_sends_it():
    js, _ = _block()
    assert ('sec.entity === "Contact" && currentDetails && currentDetails.allAddresses '
            '&& ("otherEmails" in sec)') in js
    assert js.count("otherEmailsBlock(sec)") == 2           # its definition and the one use


def test_add_calls_the_contacts_own_endpoint_and_is_never_greyed_out():
    _, block = _block()
    assert '"/contacts/" + encodeURIComponent(sec.id) + "/addresses"' in block
    assert 'method: "POST"' in block
    assert "Other email addresses" in block and "Add email address" in block
    assert ".disabled" not in block
    # A press that cannot act says why (UI-8).
    for words in ("Type the email address to add first.", "That does not look like an email address.",
                  "This contact already has that address.", "Still saving…",
                  "You don't have permission to change this contact."):
        assert words in block
    # No browser dialog (UI-10).
    assert "alert(" not in block and "confirm(" not in block
