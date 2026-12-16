"""A contact's form with its four lists (#136, task 4;
``prds/136-contact-details-plan.md``, rulings CD1, CD3, CD5, CD7).

Behind ``CONTACT_DETAILS`` and the ``CContactDetail`` record type. In Client,
Partner and Funder Management a contact's emails, phones, postal addresses
and companies are four lists with labels and dates, ended entries apart, with
Add, Correct, Replace, End, Make primary and Remove on each. Everything runs
against the in-memory CRM of ``scripts/dev/contact_details_crm.py``: no live
system is touched.
"""
from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "dev"))

import contact_details_crm as cdcrm  # noqa: E402

from core import action_log  # noqa: E402
from core import contact_details as cd  # noqa: E402
from core.app import create_app  # noqa: E402
from core.config import get_settings  # noqa: E402
from forms import info_request  # noqa: E402
from sessions import details  # noqa: E402
from sessions.config import MENTOR, PARTNER, SPONSOR  # noqa: E402

TODAY = "2026-12-15"
SLUGS = ("mentorsessions", "partnersessions", "sponsorsessions")
PIECE = (ROOT / "frontend/shared/contact-details.js").read_text()
PIECE_CSS = (ROOT / "frontend/shared/contact-details.css").read_text()
APP_JS = (ROOT / "sessions/frontend/app.js").read_text()

MEMBER = {"userId": "u-joe", "userName": "joe", "name": "Joe Mentor", "isAdmin": False, "token": "tok",
          "teams": ["Mentor Team", "Partner Management Team", "Sponsor Management Team"], "roles": []}
ADMIN = {**MEMBER, "userId": "u-avery", "userName": "avery", "name": "Avery Admin", "isAdmin": True, "teams": []}


class Crm(cdcrm.Crm):
    """The engine's in-memory CRM, with a search by a name that contains
    some text (the company picker's read)."""

    def _matches(self, record, clause):
        if clause["type"] == "contains":
            return str(clause.get("value") or "").lower() in str(record.get(clause.get("attribute")) or "").lower()
        if clause["type"] == "equals" and clause.get("attribute") == "name":
            return str(record.get("name") or "").lower() == str(clause.get("value") or "").lower()
        return super()._matches(record, clause)

    async def app_user(self):
        return {"acl": {"table": {}}}

    async def metadata(self, key):
        parts = key.split(".")
        if len(parts) == 3 and parts[2] == "fields" and parts[1] != cdcrm.ENTITY:
            return {"name": {"type": "varchar"}, "firstName": {"type": "varchar"},
                    "emailAddress": {"type": "email"}, "phoneNumber": {"type": "phone"}}
        return await super().metadata(key)

    async def list_related(self, entity, record_id, link, *, select=None, max_size=200):
        if "ontact" not in link:
            from core.espo import EspoError
            raise EspoError("list failed: HTTP 404")
        return await super().list_related(entity, record_id, link, select=select, max_size=max_size)


def _entry(crm, contact_id, kind, *, start, end=None, primary=False, label="", value="", address=None,
           company="", title=""):
    row = {"kind": kind, "contactId": contact_id, "isPrimary": primary and not end, "label": label or None,
           "startDate": start, "endDate": end}
    if value:
        row["value"] = value
    for part, text in (address or {}).items():
        row["postalAddress" + part] = text
    if company:
        row.update(companyId=company, title=title or None)
    crm._names(crm.put(cdcrm.ENTITY, row))
    return row


def seeded() -> Crm:
    """Rosa Rivera with several entries of each kind, ended ones included,
    and built-in fields that hold the current values only."""
    crm = Crm()
    for cid, name in (("bake", "Riverside Bakery LLC"), ("chamber", "Lakewood Chamber"), ("mill", "Old Mill Bread Co."),
                      ("harbor1", "Harbor Foods"), ("harbor2", "Harbor Foods")):
        crm.put("Account", {"id": cid, "name": name, "website": ""})
    crm.put("Contact", cdcrm.contact(
        "Rosa Rivera", id="rosa", firstName="Rosa", lastName="Rivera",
        emails=("rosa@bakery.example", "rr109@bakery.example"),
        phones=(("+12165550112", "Mobile"), ("+12165550140", "Office")),
        address={"Street": "410 River Rd", "City": "Lakewood", "State": "OH", "PostalCode": "44107"},
        companies=(("bake", "Owner", False), ("chamber", "Board member", False), ("mill", "Baker", True)),
        primary_company="bake"))
    _entry(crm, "rosa", "Email", value="rosa@bakery.example", label="Work", primary=True, start="2018-01-08")
    _entry(crm, "rosa", "Email", value="rr109@bakery.example", label="Sends from", start="2026-11-02")
    _entry(crm, "rosa", "Email", value="rosa@oldmill.example", label="Work", start="2012-04-02", end="2017-12-22")
    _entry(crm, "rosa", "Email", value="rosa1979@mailbox.example", label="Personal", start=None, end="2024-02-29")
    _entry(crm, "rosa", "Phone", value="+12165550112", label="Mobile", primary=True, start=None)
    _entry(crm, "rosa", "Phone", value="+12165550140", label="Office", start="2025-01-15")
    _entry(crm, "rosa", "Phone", value="+12165550199", label="Home", start="2012-04-02", end="2023-09-30")
    _entry(crm, "rosa", "Postal address", label="Work", primary=True, start="2018-01-08",
           address={"Street": "410 River Rd", "City": "Lakewood", "State": "OH", "PostalCode": "44107"})
    _entry(crm, "rosa", "Postal address", label="Home", start="2023-10-01",
           address={"Street": "88 Shore Dr", "City": "Rocky River", "State": "OH", "PostalCode": "44116"})
    _entry(crm, "rosa", "Postal address", label="Home", start="2012-04-02", end="2023-09-30",
           address={"Street": "12 Mill St", "City": "Cleveland", "State": "OH", "PostalCode": "44113"})
    _entry(crm, "rosa", "Company", company="bake", title="Owner", primary=True, start="2018-01-08")
    _entry(crm, "rosa", "Company", company="chamber", title="Board member", start="2025-03-01")
    _entry(crm, "rosa", "Company", company="mill", title="Baker", start="2012-04-02", end="2017-12-22")
    for entity, record_id, link in (("CEngagement", "r1", "engagementContacts"),
                                    ("CPartnerProfile", "r1", "contacts"),
                                    ("CSponsorProfile", "r1", "sponsorContacts")):
        crm.put(entity, {"id": record_id, "name": "A record"})
        crm.link(entity, record_id, link, "rosa")
    crm.calls.clear()
    return crm


@pytest.fixture(autouse=True)
def _clear(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)          # no local .env
    for name in ("CONTACT_DETAILS", "CONTACT_ALL_ADDRESSES"):
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    monkeypatch.setattr(cd, "today_iso", lambda: TODAY)
    yield
    get_settings.cache_clear()


def _on(monkeypatch, name="CONTACT_DETAILS"):
    monkeypatch.setenv(name, "true")
    get_settings.cache_clear()


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def world(monkeypatch):
    """The application over the in-memory CRM, the switch on, signed in as an
    ordinary member; ``world.user`` changes who is signed in, ``world.logged``
    holds what the routes recorded."""
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    _on(monkeypatch)

    class World:
        crm = seeded()
        user = MEMBER
        logged: list[dict] = []

    w = World()
    w.logged = []
    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: w.user)
    monkeypatch.setattr("sessions.router.client_for", lambda settings, u: w.crm)
    monkeypatch.setattr(details, "detail_system", lambda: w.crm)
    monkeypatch.setattr("core.espo.DryRunEspoClient", lambda *a, **kw: w.crm)

    async def log_action(**kw):
        w.logged.append(kw)
        return True

    monkeypatch.setattr(action_log, "log_action", log_action)
    with TestClient(create_app([info_request.SPEC])) as client:
        w.http = client
        yield w


def _rows(view, kind, which="current"):
    return next(lst for lst in view["lists"] if lst["kind"] == kind)[which]


def _id(view, kind, text, which="current"):
    return next(r["id"] for r in _rows(view, kind, which) if text in (r["value"] + r["companyName"] + r["text"]))


# --- the labels (CD1; Doug's to change) ----------------------------------------------------

def test_the_labels_offered_per_kind():
    assert details.DETAIL_LABELS == {
        "Email": ("Work", "Personal", "Sends from", "Other"),
        "Phone": ("Mobile", "Office", "Home", "Fax", "Other"),
        "Postal address": ("Home", "Work", "Mailing", "Seasonal", "Other"),
        "Company": (),                      # no label: the title serves
    }
    assert [(kind, title) for kind, title, _noun in details.DETAIL_LISTS] == [
        ("Email", "Emails"), ("Phone", "Phones"), ("Postal address", "Postal addresses"), ("Company", "Companies")]


def test_a_phones_labels_are_the_crms_own_kinds_of_number():
    class Kinds(Crm):
        async def metadata(self, key):
            if key == "entityDefs.Contact.fields.phoneNumber":
                return {"typeList": ["Mobile", "Office", "Home"]}
            return await super().metadata(key)

    labels = run(details.detail_labels(Kinds()))
    assert labels["Phone"] == ["Mobile", "Office", "Home", "Other"]      # Other always lets a label be typed
    assert labels["Email"] == ["Work", "Personal", "Sends from", "Other"]


# --- the four lists ------------------------------------------------------------------------

def test_the_form_gets_four_lists_with_ended_entries_apart(world):
    view = world.http.get("/partnersessions/api/contacts/rosa/details").json()
    assert view["available"] is True and view["name"] == "Rosa Rivera" and view["today"] == TODAY
    assert [lst["title"] for lst in view["lists"]] == ["Emails", "Phones", "Postal addresses", "Companies"]
    emails = _rows(view, "Email")
    assert [(r["value"], r["label"], r["primary"], r["startDate"]) for r in emails] == [
        ("rosa@bakery.example", "Work", True, "2018-01-08"),          # the primary leads
        ("rr109@bakery.example", "Sends from", False, "2026-11-02")]
    ended = _rows(view, "Email", "ended")
    assert [(r["value"], r["startDate"], r["endDate"]) for r in ended] == [
        ("rosa1979@mailbox.example", "", "2024-02-29"),                # the latest ended first; start not known
        ("rosa@oldmill.example", "2012-04-02", "2017-12-22")]
    assert all(r["primary"] is False and r["current"] is False for r in ended)
    assert _rows(view, "Phone")[0]["startDate"] == ""                  # reads "Not known" on the page
    company = _rows(view, "Company")[0]
    assert (company["companyName"], company["title"], company["label"]) == ("Riverside Bakery LLC", "Owner", "")
    address = _rows(view, "Postal address")[0]
    assert address["address"]["Street"] == "410 River Rd" and address["text"].startswith("410 River Rd")
    assert view["lists"][0]["labels"] == ["Work", "Personal", "Sends from", "Other"]
    assert view["lists"][3]["labels"] == []
    # A contact's place on a record is not one of the four lists.
    assert all(lst["kind"] != "Record contact" for lst in view["lists"])


@pytest.mark.parametrize("cfg", [MENTOR, PARTNER, SPONSOR], ids=["client", "partner", "funder"])
def test_the_details_payload_marks_each_contact_for_the_lists(monkeypatch, cfg):
    _on(monkeypatch)
    _on(monkeypatch, "CONTACT_ALL_ADDRESSES")
    crm = seeded()
    monkeypatch.setattr(details, "detail_system", lambda: crm)
    out = run(details.build_details(cfg, crm, "r1", "u1"))
    assert [c.get("contactDetails") for c in out["contacts"]] == [True]
    # The lists take the place of task 1's list of other addresses.
    assert "allAddresses" not in out and "otherEmails" not in out["contacts"][0]


@pytest.mark.parametrize("cfg", [MENTOR, PARTNER, SPONSOR], ids=["client", "partner", "funder"])
def test_switch_off_the_contact_form_is_todays_with_task_1s_list_where_its_switch_is_on(monkeypatch, cfg):
    crm = seeded()
    monkeypatch.setattr(details, "detail_system", lambda: crm)
    out = run(details.build_details(cfg, crm, "r1", "u1"))
    assert "contactDetails" not in out["contacts"][0] and "allAddresses" not in out
    assert not crm.count("list", cdcrm.ENTITY)                       # Contact Detail is never read
    _on(monkeypatch, "CONTACT_ALL_ADDRESSES")
    out = run(details.build_details(cfg, crm, "r1", "u1"))
    assert out["allAddresses"] is True and out["contacts"][0]["otherEmails"] == ["rr109@bakery.example"]
    assert "contactDetails" not in out["contacts"][0]


def test_on_a_crm_without_the_record_type_the_form_is_todays(monkeypatch):
    _on(monkeypatch)
    crm = seeded()
    crm.record_type = False
    monkeypatch.setattr(details, "detail_system", lambda: crm)
    out = run(details.build_details(PARTNER, crm, "r1", "u1"))
    assert "contactDetails" not in out["contacts"][0]
    assert run(details.contact_lists(crm, crm, "rosa"))["available"] is False


# --- every action has an endpoint that records old and new values ------------------------------

def _all_actions(world, slug):
    """Each of the six actions once, through its endpoint. Returns what each
    answered and what was recorded, with ids taken out."""
    http, base = world.http, f"/{slug}/api/contacts/rosa/details"
    view = http.get(base).json()
    world.user = MEMBER
    steps = [
        ("add", http.post(base, json={"kind": "Email", "value": "Rosa@Boston.example", "label": "Boston chapter"})),
        ("correct", http.put(f"{base}/{_id(view, 'Phone', '0140')}", json={"value": "+12165550140", "label": "Home"})),
        ("replace", http.post(f"{base}/{_id(view, 'Email', 'rosa@bakery')}/replace",
                              json={"value": "rosa@bakes.example", "label": "Work"})),
        ("end", http.post(f"{base}/{_id(view, 'Phone', '0112')}/end",
                          json={"newPrimaryId": _id(view, "Phone", "0140")})),
        ("primary", http.post(f"{base}/{_id(view, 'Postal address', '88 Shore')}/primary")),
    ]
    world.user = ADMIN
    steps.append(("remove", http.delete(f"{base}/{_id(view, 'Company', 'Old Mill', 'ended')}")))
    world.user = MEMBER
    return steps


@pytest.mark.parametrize("slug", SLUGS)
def test_every_action_has_an_endpoint_that_records_old_and_new_values(world, slug):
    steps = _all_actions(world, slug)
    assert [(name, r.status_code) for name, r in steps] == [
        ("add", 200), ("correct", 200), ("replace", 200), ("end", 200), ("primary", 200), ("remove", 200)]
    assert [row["action"] for row in world.logged] == [
        "Contact Detail Added", "Contact Detail Corrected", "Contact Detail Replaced",
        "Contact Detail Ended", "Contact Detail Made Primary", "Contact Detail Removed"]
    for row in world.logged:
        assert (row["parent_type"], row["parent_id"]) == ("Contact", "rosa")
        assert row["category"] == action_log.CAT_CONTACT
        fields = row["details"]["fields"]
        assert fields and all(set(v) == {"from", "to"} for v in fields.values())     # never old/new
    by = {row["action"]: row for row in world.logged}
    assert by["Contact Detail Added"]["details"]["fields"] == {
        "Email": {"from": None, "to": "rosa@boston.example (Boston chapter)"}}
    assert by["Contact Detail Corrected"]["details"]["fields"] == {
        "Phone": {"from": "+12165550140 (Office)", "to": "+12165550140 (Home)"}}
    assert by["Contact Detail Replaced"]["details"]["fields"] == {
        "Email": {"from": "rosa@bakery.example (Work), primary", "to": "rosa@bakes.example (Work), primary"},
        "Primary email": {"from": "rosa@bakery.example (Work)", "to": "rosa@bakes.example (Work)"}}
    assert by["Contact Detail Ended"]["details"]["fields"]["Phone"] == {
        "from": "+12165550112 (Mobile), primary", "to": f"+12165550112 (Mobile), ended {TODAY}"}
    assert by["Contact Detail Ended"]["details"]["fields"]["Primary phone"]["to"] == "+12165550140 (Home)"
    assert by["Contact Detail Removed"]["details"]["fields"]["Company"]["to"] is None
    # The one line names the action and the kind, never the value.
    assert by["Contact Detail Replaced"]["summary"] == "Replaced an email address of Rosa Rivera."
    assert by["Contact Detail Added"]["summary"] == "Added an email address to Rosa Rivera."
    assert by["Contact Detail Made Primary"]["summary"] == "Made a postal address the primary one of Rosa Rivera."
    assert by["Contact Detail Removed"]["actor_name"] == "Avery Admin"
    assert not any("@" in row["summary"] or "555" in row["summary"] for row in world.logged)


def test_after_the_actions_the_built_in_fields_hold_the_current_values_only(world):
    _all_actions(world, "partnersessions")
    rosa = world.crm.records["Contact"]["rosa"]
    assert rosa["emailAddress"] == "rosa@bakes.example"
    assert sorted(r["emailAddress"] for r in rosa["emailAddressData"]) == [
        "rosa@bakes.example", "rosa@boston.example", "rr109@bakery.example"]      # the replaced one is gone
    assert [(r["phoneNumber"], r["type"], r["primary"]) for r in rosa["phoneNumberData"]] == [
        ("+12165550140", "Home", True)]                                            # the ended one is gone
    assert rosa["addressStreet"] == "88 Shore Dr" and rosa["addressCity"] == "Rocky River"
    assert rosa["accountId"] == "bake" and "mill" not in rosa["accountsIds"]       # the removed company's link too
    # The history keeps what the built-in fields dropped.
    view = world.http.get("/partnersessions/api/contacts/rosa/details").json()
    assert [(r["value"], r["endDate"]) for r in _rows(view, "Email", "ended")][0] == ("rosa@bakery.example", TODAY)
    assert [(r["value"], r["endDate"]) for r in _rows(view, "Phone", "ended")][0] == ("+12165550112", TODAY)
    assert [r["text"][:11] for r in _rows(view, "Postal address") if r["primary"]] == ["88 Shore Dr"]


def test_an_action_answers_with_the_fresh_lists(world):
    out = world.http.post("/sponsorsessions/api/contacts/rosa/details",
                          json={"kind": "Phone", "value": "(216) 555-0177", "label": "Fax"}).json()
    assert out["status"] == "ok" and out["action"] == "add" and out["kind"] == "Phone" and out["warning"] is None
    assert [(r["value"], r["label"], r["startDate"]) for r in _rows(out, "Phone")][-1] == (
        "+12165550177", "Fax", TODAY)


# --- Partner and Funder Management never differ (and Client Management with them) --------------

def test_partner_and_funder_management_never_differ(monkeypatch, world):
    """One code path keyed by nothing: the same presses give the same
    answers and the same history in Partner, Funder and Client Management,
    apart from the application's own title."""
    seen = {}
    for slug in SLUGS:
        world.crm, world.logged, world.user = seeded(), [], MEMBER
        answers = []
        for name, r in _all_actions(world, slug):
            body = r.json()
            answers.append((name, r.status_code, body.get("kind"), body.get("fields"),
                            [[(x["text"], x["label"], x["primary"], x["startDate"], x["endDate"])
                              for x in lst["current"] + lst["ended"]] for lst in body["lists"]]))
        refused = world.http.delete(f"/{slug}/api/contacts/rosa/details/nothing")
        history = [{k: v for k, v in row.items() if k != "app"} for row in world.logged]
        seen[slug] = (answers, history, refused.status_code, refused.json())
        assert {row["app"] for row in world.logged} == {
            {"mentorsessions": MENTOR, "partnersessions": PARTNER, "sponsorsessions": SPONSOR}[slug].title}
    assert seen["sponsorsessions"] == seen["partnersessions"]          # never differ
    assert seen["mentorsessions"] == seen["partnersessions"]
    # The routes are the same in each application.
    routes = {slug: sorted((sorted(r.methods), r.path.replace(f"/{slug}", ""))
                           for r in world.http.app.routes
                           if getattr(r, "path", "").startswith(f"/{slug}/api/contact")
                           and ("details" in r.path or "contactcompanies" in r.path))
              for slug in SLUGS}
    assert routes["partnersessions"] == routes["sponsorsessions"] == routes["mentorsessions"]
    assert len(routes["partnersessions"]) == 9      # task 5 added a company's records
    # The page's code for the lists never asks which application it is in.
    start = APP_JS.index("// === Contact details: four lists")
    block = APP_JS[start:APP_JS.index("// A contact's other email addresses, one per line", start)]
    assert "SLUG" not in _code(block) and "function contactDetailsBlock(sec, key, unsaved)" in block
    for word in ("SLUG", "partner", "sponsor", "funder", "mentorsessions"):
        assert word not in _code(PIECE)


# --- Remove: staff administrators only, said in words -------------------------------------------

@pytest.mark.parametrize("slug", SLUGS)
def test_remove_refuses_a_member_who_is_not_a_staff_administrator_in_words(world, slug):
    view = world.http.get(f"/{slug}/api/contacts/rosa/details").json()
    assert view["canRemove"] is False
    entry = _id(view, "Email", "oldmill", "ended")
    before = len(world.crm.entries())
    world.crm.calls.clear()
    r = world.http.delete(f"/{slug}/api/contacts/rosa/details/{entry}")
    assert r.status_code == 403
    assert r.json()["detail"] == ("Only a staff administrator can remove an entry. "
                                  "Use End for a value that is no longer used.")
    assert len(world.crm.entries()) == before and not world.logged
    assert not world.crm.calls                                        # refused before anything is read
    # The page says the same words without asking the server.
    assert "Only a staff administrator can remove an entry. " in PIECE


def test_a_staff_administrator_removes_an_entry_made_by_mistake(world):
    world.user = ADMIN
    view = world.http.get("/partnersessions/api/contacts/rosa/details").json()
    assert view["canRemove"] is True
    entry = _id(view, "Email", "oldmill", "ended")
    r = world.http.delete(f"/partnersessions/api/contacts/rosa/details/{entry}")
    assert r.status_code == 200
    assert not world.crm.entries(id=entry)
    assert "rosa@oldmill.example" not in [x["value"] for x in _rows(r.json(), "Email", "ended")]
    assert world.logged[0]["action"] == "Contact Detail Removed"
    assert world.logged[0]["details"]["fields"]["Email"] == {
        "from": "rosa@oldmill.example (Work), ended 2017-12-22", "to": None}


# --- refusals, in words -----------------------------------------------------------------------

def test_what_cannot_be_saved_is_refused_in_words_and_writes_nothing(world):
    base = "/partnersessions/api/contacts/rosa/details"
    view = world.http.get(base).json()
    world.crm.calls.clear()
    cases = [
        (world.http.post(base, json={"kind": "Email", "value": "not-an-address"}),
         "Enter a complete email address, such as name@example.com."),
        (world.http.post(base, json={"kind": "Phone", "value": "12"}), "Enter a phone number with 10 to 15 digits."),
        (world.http.post(base, json={"kind": "Postal address", "address": {}}),
         "Enter at least one line of the postal address."),
        (world.http.post(base, json={"kind": "Company"}), "Choose a company."),
        (world.http.post(base, json={"kind": "Email", "value": "rr109@bakery.example"}),
         "This contact already has that email as a current entry."),
        (world.http.post(base, json={"kind": "Email", "value": "a@b.example", "label": "x" * 51}),
         "A label can be at most 50 characters."),
        (world.http.post(base, json={"kind": "Record contact"}),
         "Choose what to add: an email, a phone, a postal address or a company."),
        (world.http.put(f"{base}/gone", json={"value": "a@b.example"}),
         "That entry is no longer there. Reload the contact and try again."),
        (world.http.post(f"{base}/{_id(view, 'Email', 'oldmill', 'ended')}/end", json={}),
         "That entry has already been ended."),
        (world.http.post(f"{base}/{_id(view, 'Email', 'oldmill', 'ended')}/primary"),
         "An ended entry cannot be the primary. Add it again as a new entry first."),
    ]
    for r, words in cases:
        assert (r.status_code, r.json()["detail"]) == (400, words)
    assert not world.logged
    assert not [c for c in world.crm.calls if c[0] in ("create", "update", "delete")]


def test_switch_off_the_endpoints_refuse_in_words_and_write_nothing(world, monkeypatch):
    monkeypatch.delenv("CONTACT_DETAILS")
    get_settings.cache_clear()
    base = "/partnersessions/api/contacts/rosa/details"
    assert world.http.get(base).json() == {"contactId": "rosa", "name": "Rosa Rivera", "available": False}
    world.crm.calls.clear()
    r = world.http.post(base, json={"kind": "Email", "value": "new@x.example"})
    assert r.status_code == 409
    assert r.json()["detail"] == "Contact details with a history are not switched on here."
    assert not [c for c in world.crm.calls if c[0] in ("create", "update", "delete")] and not world.logged


def test_a_member_the_crm_refuses_changes_nothing(world):
    """The member's own write of the Contact is the gate: refused there,
    nothing reaches Contact Detail."""
    world.crm.fail.add(("update", "Contact"))
    before = len(world.crm.entries())
    r = world.http.post("/sponsorsessions/api/contacts/rosa/details", json={"kind": "Email", "value": "new@x.example"})
    assert r.status_code == 403
    assert "your CRM role is missing edit access to Contact records" in r.json()["detail"]
    assert len(world.crm.entries()) == before and not world.logged


def test_a_history_that_could_not_be_written_does_not_fail_the_save(world):
    world.crm.fail.add(("create", cdcrm.ENTITY))
    r = world.http.post("/partnersessions/api/contacts/rosa/details", json={"kind": "Email", "value": "new@x.example"})
    assert r.status_code == 200
    assert r.json()["warning"].startswith("The change is saved on the contact, but its history could not be written.")
    assert "new@x.example" in [x["emailAddress"] for x in world.crm.records["Contact"]["rosa"]["emailAddressData"]]


# --- companies: the picker and its rule for a name that is not known ---------------------------

def test_a_company_is_picked_or_confirmed_as_new(world):
    base = "/partnersessions/api/contacts/rosa/details"
    found = world.http.get("/partnersessions/api/contactcompanies", params={"q": "harbor"}).json()["companies"]
    assert [(c["id"], c["name"]) for c in found] == [("harbor1", "Harbor Foods"), ("harbor2", "Harbor Foods")]
    assert world.http.get("/partnersessions/api/contactcompanies").json() == {"companies": []}   # nothing typed
    picked = world.http.post(base, json={"kind": "Company", "companyId": "harbor2", "title": "Buyer"}).json()
    assert [(r["companyId"], r["companyName"], r["title"]) for r in _rows(picked, "Company")][-1] == (
        "harbor2", "Harbor Foods", "Buyer")
    # A name confirmed as new is found or created by the composer's own rule.
    made = world.http.post(base, json={"kind": "Company", "newCompanyName": " Shoreline  Flour Mill ",
                                       "title": "Advisor"}).json()
    row = _rows(made, "Company")[-1]
    assert (row["companyName"], row["title"]) == ("Shoreline Flour Mill", "Advisor")
    assert [a["name"] for a in world.crm.records["Account"].values()].count("Shoreline Flour Mill") == 1
    # A name the CRM already holds is reused, never made twice.
    again = world.http.post(base, json={"kind": "Company", "newCompanyName": "old mill bread co."})
    assert again.status_code == 200
    assert [a["name"].lower() for a in world.crm.records["Account"].values()].count("old mill bread co.") == 1
    assert "accountsIds" in world.crm.records["Contact"]["rosa"]
    assert row["companyId"] in world.crm.records["Contact"]["rosa"]["accountsIds"]


def _function(src: str, name: str) -> str:
    start = src.index("function " + name + "(")
    depth = 0
    for j in range(src.index("{", start), len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[start:j + 1]
    raise AssertionError("unbalanced " + name)


def test_the_company_rule_is_the_add_a_partner_dialogs_own(tmp_path):
    """A name typed and never picked (Doug's rulings 10-30-26): the lists'
    copy of the rule answers exactly as ``qaddCompanyIntent`` does."""
    node = shutil.which("node")
    if not node:
        pytest.skip("no node runtime")
    companies = [{"id": "A1", "name": "Ironwood Credit Union"}, {"id": "A2", "name": "Key Bank"},
                 {"id": "A3", "name": "Key Bank"}, {"id": "A4", "name": "Westlake Porter Library"},
                 {"id": "A5", "name": "Co"}]
    cases = [["", companies], ["  ", companies], ["ironwood  credit union ", companies],
             ["Brand New Bakery", companies], ["Westlake Porter", companies],
             ["Ironwood Credit Union Inc", companies], ["Key Bank", companies], ["Acme Corp", companies],
             ["Anything", []]]
    (tmp_path / "cases.json").write_text(json.dumps(cases))
    answers = []
    for src, name in ((APP_JS, "qaddCompanyIntent"), (PIECE, "companyIntent")):
        (tmp_path / "fn.js").write_text(_function(src, name))
        (tmp_path / "harness.js").write_text(
            'const fs = require("fs"), vm = require("vm"); const s = {}; vm.createContext(s);\n'
            f'vm.runInContext(fs.readFileSync(process.argv[2], "utf8") + "\\nthis.f = {name};", s);\n'
            'const cases = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));\n'
            "console.log(JSON.stringify(cases.map((c) => s.f(c[0], c[1]))));\n")
        out = subprocess.run([node, str(tmp_path / "harness.js"), str(tmp_path / "fn.js"),
                              str(tmp_path / "cases.json")], capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr
        answers.append(json.loads(out.stdout))
    assert answers[0] == answers[1]
    assert answers[1][2]["kind"] == "exact" and answers[1][6]["several"] is True
    # Two same-named companies are never guessed between, and a new name is
    # created only on a second press, after the pop-up's foot has asked.
    assert "More than one company is named" in PIECE
    assert "is not a company we know." in PIECE and "To create it as a new company, press" in PIECE
    assert "if (confirmed && confirmed === intent.name.toLowerCase()) return { newCompanyName: intent.name };" in PIECE


# --- the shared piece and the page (UI-8, UI-9, UI-10, UI-13, UI-18, UI-27) --------------------

def _code(js: str) -> str:
    """The script without its comments."""
    js = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    return "\n".join(line for line in js.splitlines() if not line.strip().startswith("//"))


def test_no_button_is_disabled_or_left_out_for_want_of_a_permission():
    code = _code(PIECE)
    assert "disabled" not in code                                    # never greyed out (UI-8)
    start = APP_JS.index("// === Contact details: four lists")
    block = _code(APP_JS[start:APP_JS.index("// A contact's other email addresses, one per line", start)])
    assert "disabled" not in block
    assert "disabled" not in PIECE_CSS and "pointer-events" not in PIECE_CSS and "opacity" not in PIECE_CSS
    # Every row offers the same actions whoever is signed in; Remove says why when it cannot act.
    assert ('[["Correct", "correct"], ["Replace", "replace"], ["End", "end"], '
            '["Make primary", "primary"], ["Remove", "remove"]]') in code
    assert 'if (action === "remove" && !data.canRemove) {' in code
    assert 'refusal = ["Make primary", words(row) + " is already the primary "' in code
    assert 'if (busy) { h.say("Still saving…"); return; }' in code   # a second press says so


def test_every_action_opens_a_pop_up_that_says_what_it_will_do():
    code = _code(PIECE)
    # Never the browser's own boxes (UI-10).
    assert not re.search(r"(^|[^.\w])(window\.)?(alert|confirm|prompt)\(", code)
    for title in ('title = "Add " + list.noun', 'title = "Correct " + list.noun', 'title = "Replace " + list.noun',
                  'title = "End " + list.noun', 'title = "Make primary"', 'title = "Remove " + list.noun'):
        assert title in code
    for said in ("This adds ", "This fixes a mistake in ", "No history is kept", "This ends ",
                 "It stays in the history and still identifies ", "Nothing is sent to it.",
                 "This makes ", "This deletes ", "It cannot be undone."):
        assert said in code
    # Ending the primary asks which remaining entry becomes primary.
    assert '"Which " + noun + " becomes the primary?"' in code and "body.newPrimaryId = picked ? picked.value" in code
    # A delete is never the Enter key's action (UI-18).
    assert "actions: [{ label: label, main: !danger, danger: danger, run: run }]" in code
    # One pop-up at a time: the host gets out of the way first, and a note
    # about the save is shown only after the action's pop-up has closed.
    assert "Promise.resolve(opts.before ? opts.before() : null).then(function () {" in code
    assert code.index("handle.close();") < code.index("function open()") or "onClose: finish" in code
    # The pop-up of its own keeps UI-18: no corner x, Cancel or Close rightmost, Escape cancels.
    assert "×" not in PIECE and "&times;" not in PIECE and "✕" not in PIECE
    own = code[code.index('var dlg = el("dialog"'):code.index("function tell(")]
    assert own.index('"cbm-cd__btn cbm-cd__btn--close"') > own.index("(opts.actions || []).forEach")
    assert 'dlg.addEventListener("cancel", function (ev) { ev.preventDefault(); handle.close(); });' in own
    assert "backdrop" not in own and "innerHTML" not in PIECE
    # An action is a button, never a link (UI-9).
    assert 'createElement("a")' not in code and 'el("a"' not in code


def test_the_form_draws_the_lists_only_where_the_server_marks_the_contact():
    assert 'var listsOn = sec.entity === "Contact" && sec.contactDetails === true;' in APP_JS
    assert "layoutForm(buildSec, listsOn ? contactLayoutWithLists() : detailsLayoutFor(sec.entity))" in APP_JS
    assert "var CONTACT_LIST_FIELDS = { emailAddress: 1, phoneNumber: 1, title: 1 };" in APP_JS
    assert "return !cell.addr && !CONTACT_LIST_FIELDS[cell.name];" in APP_JS
    # Task 1's list shows only where the lists do not.
    form = APP_JS[APP_JS.index("function panelEditForm(sec, key)"):APP_JS.index("// === Contact details: four lists")]
    assert form.index("if (listsOn) {") < form.index("} else if (sec.entity === \"Contact\" && currentDetails && currentDetails.allAddresses")
    # The shared piece loads only when a form needs it.
    assert 'js.src = "/shared/contact-details.js";' in APP_JS and 'css.href = "/shared/contact-details.css";' in APP_JS
    assert "contact-details" not in (ROOT / "sessions/frontend/index.html").read_text()
    # The contact's own Edit pop-up closes before an action's pop-up opens,
    # keeps what was typed, and opens again afterwards (UI-18).
    block = APP_JS[APP_JS.index("function contactDetailsBlock(sec, key, unsaved)"):
                   APP_JS.index("// A contact's other email addresses, one per line")]
    assert "stash = unsaved();" in block and "if (typed) detailsDraftApply[k] = typed;" in block
    assert "if (d) { delete uiEditDlgs[key]; delete detailsEditSet[key]; d.close(); }" in block
    assert '"/contacts/" + encodeURIComponent(sec.id) + "/details" + (path || "")' in block
    assert '"/contactcompanies?q=" + encodeURIComponent(text)' in block
    assert ".sxd__cdetails" in (ROOT / "sessions/frontend/styles.css").read_text()


def test_the_lists_show_labels_dates_and_ended_entries_apart():
    code = _code(PIECE)
    assert 'el("span", "cbm-cd__primary", "Primary")' in code          # Primary as a word
    assert 'row.startDate ? fmtDate(row.startDate) : "Not known"' in code
    assert 'if (!row.current) dates.appendChild(fact("Ended", fmtDate(row.endDate)));' in code
    assert 'el("div", "cbm-cd__sub", "No longer used")' in code
    assert 'var add = btn("Add " + list.noun);' in code
    assert 'menuButton("Other Actions", words(row)' in code
    # A postal address takes a pasted address (UI-13).
    assert "window.CBMAddress.attach({" in PIECE
    # A marker is a coloured word: nothing but a button has a fill (UI-20).
    for marker in ("cbm-cd__primary", "cbm-cd__warn", "cbm-cd__label"):
        rule = re.search(r"\." + marker + r"\s*\{([^}]*)\}", PIECE_CSS).group(1)
        assert "background" not in rule and "border" not in rule
    # No width cap but the one on a line of running text (UI-4), no text under 13 pixels (UI-34).
    plain = re.sub(r"/\*.*?\*/", "", PIECE_CSS, flags=re.S)
    caps = re.findall(r"([^{}]+)\{[^}]*max-width:\s*([^;]+);", plain)
    assert [(s.strip(), v.strip()) for s, v in caps if v.strip() != "none"] == [(".cbm-cd__say", "75ch")]
    assert all(int(px) >= 13 for px in re.findall(r"font-size:\s*(\d+)px", PIECE_CSS))
    assert "var(--cbm-button-height, 36px)" in PIECE_CSS


def test_the_screen_text_is_plain_and_names_no_internal_word():
    start = APP_JS.index("// === Contact details: four lists")
    block = APP_JS[start:APP_JS.index("// A contact's other email addresses, one per line", start)]
    shown = " ".join(re.findall(r'"((?:[^"\\]|\\.)*)"', _code(PIECE) + _code(block)))
    for word in ("CContactDetail", "Contact Detail", "CONTACT_DETAILS", "entity", "isPrimary", "emailAddressData",
                 "simply", "just ", "ensure", "Oops", "seamless", "!"):
        assert word not in shown, word
    words = " ".join([details.REMOVE_REFUSED, *(v[1] for v in details.DETAIL_ACTIONS.values())])
    assert "CContactDetail" not in words


# --- the member sets the dates (ruling CD12) ----------------------------------------------------

def _entry_of(world, eid):
    return world.crm.records[cdcrm.ENTITY][eid]


@pytest.mark.parametrize("slug", SLUGS)
def test_cd12_add_and_replace_take_started_and_replace_and_end_take_ended(world, slug):
    base = f"/{slug}/api/contacts/rosa/details"
    view = world.http.get(base).json()
    added = world.http.post(base, json={"kind": "Email", "value": "rosa@summer.example", "startDate": "2026-06-01"})
    assert added.status_code == 200
    row = next(r for r in _rows(added.json(), "Email") if r["value"] == "rosa@summer.example")
    assert row["startDate"] == "2026-06-01"
    office = _id(view, "Phone", "0140")
    replaced = world.http.post(f"{base}/{office}/replace", json={
        "value": "216-555-0155", "label": "Office", "endDate": "2026-11-30", "startDate": "2026-12-01"})
    assert replaced.status_code == 200
    assert _entry_of(world, office)["endDate"] == "2026-11-30"
    assert [r["startDate"] for r in _rows(replaced.json(), "Phone") if r["value"] == "+12165550155"] == ["2026-12-01"]
    chamber = _id(view, "Company", "Lakewood")
    ended = world.http.post(f"{base}/{chamber}/end", json={"endDate": "2026-10-15"})
    assert ended.status_code == 200 and _entry_of(world, chamber)["endDate"] == "2026-10-15"
    # The history row records each date the member set as {"from", "to"}.
    by = {row["action"]: row["details"]["fields"] for row in world.logged}
    assert by["Contact Detail Added"]["Start date"] == {"from": None, "to": "2026-06-01"}
    assert by["Contact Detail Replaced"]["End date"] == {"from": None, "to": "2026-11-30"}
    assert by["Contact Detail Replaced"]["Start date"] == {"from": None, "to": "2026-12-01"}
    assert by["Contact Detail Ended"]["Company"]["to"].endswith("ended 2026-10-15")
    # A past end date leaves the built-in fields with the current values only.
    rosa = world.crm.records["Contact"]["rosa"]
    assert "+12165550140" not in [r["phoneNumber"] for r in rosa["phoneNumberData"]]
    assert rosa["accountsColumns"]["chamber"]["isInactive"] is True
    # No date sent: today, as before the ruling.
    plain = world.http.post(base, json={"kind": "Email", "value": "rosa@today.example"}).json()
    assert [r["startDate"] for r in _rows(plain, "Email") if r["value"] == "rosa@today.example"] == [TODAY]


@pytest.mark.parametrize("slug", SLUGS)
def test_cd12_correct_changes_either_date_including_one_that_reads_not_known(world, slug):
    base = f"/{slug}/api/contacts/rosa/details"
    view = world.http.get(base).json()
    mobile = _id(view, "Phone", "0112")
    assert _rows(view, "Phone")[0]["startDate"] == ""                 # reads "Not known"
    r = world.http.put(f"{base}/{mobile}", json={"value": "+12165550112", "label": "Mobile", "startDate": "2019-03-03"})
    assert r.status_code == 200 and _entry_of(world, mobile)["startDate"] == "2019-03-03"
    assert world.logged[-1]["details"]["fields"] == {"Start date": {"from": "Not known", "to": "2019-03-03"}}
    old = _id(view, "Email", "oldmill", "ended")
    r = world.http.put(f"{base}/{old}", json={"value": "rosa@oldmill.example", "label": "Work",
                                              "startDate": "", "endDate": "2017-12-29"})
    assert r.status_code == 200
    assert (_entry_of(world, old).get("startDate"), _entry_of(world, old)["endDate"]) == (None, "2017-12-29")
    fields = world.logged[-1]["details"]["fields"]
    assert fields["Start date"] == {"from": "2012-04-02", "to": "Not known"}
    assert fields["End date"] == {"from": "2017-12-22", "to": "2017-12-29"}
    # A correction that sends no date leaves both as they are.
    r = world.http.put(f"{base}/{old}", json={"value": "rosa@oldmill.example", "label": "Personal"})
    assert r.status_code == 200 and _entry_of(world, old)["endDate"] == "2017-12-29"
    assert set(world.logged[-1]["details"]["fields"]) == {"Email"}


@pytest.mark.parametrize("slug", SLUGS)
def test_cd12_the_server_refuses_dates_that_cannot_be_in_words(world, slug):
    base = f"/{slug}/api/contacts/rosa/details"
    view = world.http.get(base).json()
    office, old = _id(view, "Phone", "0140"), _id(view, "Email", "oldmill", "ended")
    world.crm.calls.clear()
    cases = [
        (world.http.post(f"{base}/{office}/end", json={"endDate": "2025-01-14"}),
         "The end date cannot be before the start date."),                         # it started 2025-01-15
        (world.http.post(f"{base}/{office}/replace", json={"value": "216-555-0155", "endDate": "2025-01-01"}),
         "The end date cannot be before the start date."),
        (world.http.put(f"{base}/{old}", json={"value": "rosa@oldmill.example", "endDate": "2012-04-01"}),
         "The end date cannot be before the start date."),
        (world.http.post(base, json={"kind": "Email", "value": "a@b.example", "startDate": "2026-12-16"}),
         "The start date cannot be after today."),
        # CD13: End with a date after today is no longer refused (a planned end);
        # tests/test_contact_details_planned_end.py holds what it does instead.
        (world.http.post(f"{base}/{office}/replace", json={"value": "216-555-0155", "startDate": "2027-01-01"}),
         "The start date cannot be after today."),
        (world.http.post(base, json={"kind": "Email", "value": "a@b.example", "startDate": "next week"}),
         "Enter a complete date, such as 12/09/2026."),
        (world.http.put(f"{base}/{office}", json={"value": "+12165550140", "endDate": "2026-01-01"}),
         "This entry is still current. Use End to give it an end date."),
        (world.http.put(f"{base}/{old}", json={"value": "rosa@oldmill.example", "endDate": ""}),
         "An ended entry keeps an end date. To use it again, add it as a new entry."),
    ]
    for r, words in cases:
        assert (r.status_code, r.json()["detail"]) == (400, words)
    assert not world.logged
    assert not [c for c in world.crm.calls if c[0] in ("create", "update", "delete")]


def test_cd12_each_pop_up_shows_its_date_in_the_shared_date_box():
    code = _code(PIECE)
    part = code[code.index("function datesPart(action, row, data)"):code.index("function mount(host, opts)")]
    # Started on Add and Replace (and Correct); Ended on Replace and End (and Correct of an ended entry).
    assert 'if (action === "add" || action === "replace" || correcting) {' in part
    assert 'if (action === "replace" || action === "end" || (correcting && !row.current)) {' in part
    assert 'field("Started", dateInput(correcting ? row.startDate : today)' in part       # set to today
    assert 'field("Ended", dateInput(correcting ? row.endDate : today)' in part
    assert 'var dates = action === "primary" || action === "remove" ? null : datesPart(action, row, data);' in code
    # The shared date-only control (UI-11): a date input, enhanced by /shared/datefield.js; never a date and time box.
    assert 'i.type = "date";' in code and "datetime-local" not in PIECE
    assert "CBMDateField" in (ROOT / "frontend/shared/datefield.js").read_text()
    # Refused under the field, in the server's own words (UI-28).
    assert 'var END_BEFORE_START = "The end date cannot be before the start date.";' in code
    assert cd.END_BEFORE_START == "The end date cannot be before the start date."
    assert '"The " + which + " date cannot be after today."' in code
    assert (cd.START_AFTER_TODAY, cd.END_AFTER_TODAY) == (
        "The start date cannot be after today.", "The end date cannot be after today.")
    assert "if (dates && e && e.status === 400 && dates.fail(said))" in code
    assert 'fields.forEach(function (f) { f.input.addEventListener("change", problems); });' in part
    # On Replace and End the end date is checked against the entry's own start date.
    assert 'var from = action === "replace" || action === "end" ? (row.startDate || "") : s;' in part
    # The date-after-today rule is one function on the page too.
    assert code.count("function afterToday(") == 1 and part.count("afterToday(") == 2
    # A date shown follows UI-32, through the shared formatter.
    assert "root.CBMFormat.date(s)" in code
    for said in ("Its start date is today, ", "Each date is today, ", "Its end date is today, ", "unless you change it"):
        assert said in code
