"""The other screens that show and edit a contact's lists (#136, task 8;
``prds/136-contact-details-plan.md``): the Workspace Directories' Contact and
Company pages, Mentor Administration and My Profile.

Everything runs over the engine's in-memory CRM
(``scripts/dev/contact_details_crm.py``); nothing touches a live system.
"""
from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "dev"))
sys.path.insert(0, str(ROOT / "tests"))

import contact_details_crm as cdcrm  # noqa: E402
import test_contact_details_form as form  # noqa: E402  (its seeded CRM and its people)

from core import action_log  # noqa: E402
from core import contact_detail_lists as lists  # noqa: E402
from core import contact_details as cd  # noqa: E402
from core.app import create_app  # noqa: E402
from core.config import get_settings  # noqa: E402
from forms import info_request  # noqa: E402

TODAY = "2026-12-15"
MEMBER, ADMIN = form.MEMBER, form.ADMIN
ROSA = {**MEMBER, "userId": "u-rosa", "userName": "rosa", "name": "Rosa Rivera", "teams": ["Mentor Team"]}
STAFF = {**MEMBER, "userId": "u-morgan", "userName": "morgan", "name": "Morgan Staff",
         "teams": ["Mentor Administration Team"]}
SHARED = ROOT / "frontend/shared"
PAGES = {
    "the Directories' record page": ROOT / "directory/frontend/record.js",
    "the Directories' grid page": ROOT / "directory/frontend/app.js",
    "Mentor Administration": ROOT / "mentoradmin/frontend/app.js",
    "My Profile": ROOT / "mentorprofile/frontend/app.js",
}


def run(coro):
    return asyncio.run(coro)


def seeded() -> form.Crm:
    """Rosa Rivera of the form's tests, who is also a member here: a mentor
    profile and a sign-in of her own. Luis has one email and one company
    entry, ended, at Rosa's company."""
    crm = form.seeded()
    crm.put("CMentorProfile", {"id": "mp-rosa", "name": "Rosa Rivera", "contactRecordId": "rosa",
                               "assignedUserId": "u-rosa", "cbmEmail": "rosa.rivera@chapter.example",
                               "mentorType": "Mentor"})
    crm.put("CMentorProfile", {"id": "mp-none", "name": "No Contact", "contactRecordId": None})
    crm.put("User", {"id": "u-rosa", "userName": "rosa.rivera@chapter.example", "cLinkedContactId": "rosa"})
    crm.put("User", {"id": "u-joe"})
    crm.put("Contact", cdcrm.contact("Luis Rivera", id="luis", emails=("luis@bakery.example",),
                                     phones=(("+12165550113", "Mobile"),),
                                     companies=(("bake", "Head baker", True),)))
    form._entry(crm, "luis", "Email", value="luis@bakery.example", primary=True, start="2026-08-20")
    form._entry(crm, "luis", "Phone", value="+12165550113", label="Mobile", primary=True, start="2026-08-20")
    form._entry(crm, "luis", "Company", company="bake", title="Head baker", start="2019-05-01", end="2025-06-30")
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


def _on(monkeypatch):
    monkeypatch.setenv("CONTACT_DETAILS", "true")
    get_settings.cache_clear()


@pytest.fixture
def world(monkeypatch):
    """The application over the in-memory CRM with the switch on.
    ``world.user`` is who is signed in; ``world.logged`` is what the routes
    recorded through ``core/action_log.py``."""
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    _on(monkeypatch)
    w = SimpleNamespace(crm=seeded(), user=MEMBER, logged=[])
    for module in ("directory.router", "mentoradmin.router", "mentorprofile.router"):
        monkeypatch.setattr(f"{module}.current_user", lambda request, key=None: w.user)
        monkeypatch.setattr(f"{module}.client_for", lambda settings, u: w.crm)
    monkeypatch.setattr(lists, "detail_system", lambda: w.crm)
    monkeypatch.setattr("core.espo.DryRunEspoClient", lambda *a, **kw: w.crm)

    async def log_action(**kw):
        w.logged.append(kw)
        return True

    async def record_action(client, **kw):
        w.logged.append(kw)
        return True

    monkeypatch.setattr(action_log, "log_action", log_action)
    monkeypatch.setattr(action_log, "record_action", record_action)

    # Whose mentor profile a sign-in is on: Rosa's; nobody else's.
    async def own_profile(client, user_id):
        return ("mp-rosa", ["mp-rosa"]) if user_id == "u-rosa" else (None, [])

    async def no_heal(*a, **kw):
        return None

    monkeypatch.setattr("mentorprofile.service.resolve_manager_profile_detail", own_profile)
    monkeypatch.setattr("mentorprofile.service.heal_own_contact_stamp", no_heal)
    with TestClient(create_app([info_request.SPEC])) as client:
        w.http = client
        yield w


def _values(view, kind, which="current"):
    entry = next(x for x in view["lists"] if x["kind"] == kind)
    return [r["value"] or r["companyName"] or r["address"].get("Street") for r in entry[which]]


def _id(crm, **match):
    return crm.entries(**match)[0]["id"]


# --- what moved out of sessions/ ---------------------------------------------------------

def test_sessions_uses_the_moved_lists_labels_and_actions_under_the_same_names():
    from sessions import details, router

    for name in ("DETAIL_LISTS", "DETAIL_LABELS", "DETAIL_ACTIONS", "REMOVE_REFUSED", "contact_lists",
                 "detail_labels", "detail_summary", "search_companies",
                 "ACT_DETAIL_ADDED", "ACT_DETAIL_REMOVED", "_detail_row", "_detail_kind"):
        assert getattr(details, name) is getattr(lists, name), name
    assert router.ContactDetailIn is lists.ContactDetailIn
    # The action itself is the shared one, given this package's own way to end
    # the person on a company's records (task 5).
    import inspect

    wrapper = inspect.getsource(details.contact_list_action)
    assert "_contact_list_action(" in wrapper and "end_records=end_company_records" in wrapper
    assert details._contact_list_action is lists.contact_list_action
    # Where Client, Partner and Funder Management find the key's client stays theirs.
    assert details.detail_system.__module__ == "sessions.details"
    assert details.contact_lists_on.__module__ == "sessions.details"


def test_there_is_one_set_of_labels_actions_and_refusals():
    """No application writes its own: the words live in one module."""
    for path in ("directory/router.py", "directory/service.py", "directory/viewservice.py",
                 "mentoradmin/router.py", "mentoradmin/service.py", "mentorprofile/router.py",
                 "mentorprofile/service.py", "sessions/details.py", "sessions/router.py"):
        text = (ROOT / path).read_text()
        assert "Sends from" not in text and "Only a staff administrator can remove" not in text, path
        assert "Contact Detail Added" not in text, path


# --- the Workspace Directories -----------------------------------------------------------

DIR = "/directory/contacts/api/contacts/rosa/details"


def test_the_contact_page_and_the_company_page_serve_the_same_lists(world):
    a = world.http.get(DIR).json()
    b = world.http.get("/directory/companies/api/contacts/rosa/details").json()
    assert a == b and a["available"] is True
    assert [x["kind"] for x in a["lists"]] == ["Email", "Phone", "Postal address", "Company"]
    assert _values(a, "Email") == ["rosa@bakery.example", "rr109@bakery.example"]
    assert _values(a, "Email", "ended") == ["rosa1979@mailbox.example", "rosa@oldmill.example"]
    # The Directories whose records are not contacts or companies have no such routes.
    for kind in ("mentors", "partners"):
        assert world.http.get(f"/directory/{kind}/api/contacts/rosa/details").status_code == 404


def test_a_directory_action_goes_through_the_engine_and_records_old_and_new_values(world):
    res = world.http.post(DIR, json={"kind": "Email", "value": "Rosa@New.example", "label": "Personal",
                                     "startDate": "2026-12-01"})
    assert res.status_code == 200, res.text
    assert _values(res.json(), "Email")[-1] == "rosa@new.example"
    contact = world.crm.records["Contact"]["rosa"]
    assert [r["emailAddress"] for r in contact["emailAddressData"]] == [
        "rosa@bakery.example", "rr109@bakery.example", "rosa@new.example"]
    logged = world.logged[-1]
    assert logged["app"] == action_log.APP_DIRECTORIES and logged["action"] == lists.ACT_DETAIL_ADDED
    assert (logged["parent_type"], logged["parent_id"]) == ("Contact", "rosa")
    assert logged["details"]["fields"]["Email"] == {"from": None, "to": "rosa@new.example (Personal)"}
    assert logged["details"]["fields"]["Start date"] == {"from": None, "to": "2026-12-01"}
    assert "rosa@new.example" not in logged["summary"]            # never the value in the one line


def test_every_action_has_a_directory_endpoint(world):
    office = _id(world.crm, contactId="rosa", value="+12165550140")
    mobile = _id(world.crm, contactId="rosa", value="+12165550112")
    r = world.http.put(f"{DIR}/{office}", json={"value": "216 555 0141", "label": "Office"})
    assert r.status_code == 200 and "+12165550141" in _values(r.json(), "Phone")
    r = world.http.post(f"{DIR}/{office}/primary")
    assert r.status_code == 200 and _values(r.json(), "Phone")[0] == "+12165550141"
    r = world.http.post(f"{DIR}/{mobile}/replace", json={"value": "216 555 0188", "label": "Mobile"})
    assert r.status_code == 200 and "+12165550112" in _values(r.json(), "Phone", "ended")
    r = world.http.post(f"{DIR}/{office}/end", json={"endDate": "2026-12-10"})
    assert r.status_code == 200 and "+12165550141" in _values(r.json(), "Phone", "ended")
    assert [x["action"] for x in world.logged] == [
        lists.ACT_DETAIL_CORRECTED, lists.ACT_DETAIL_PRIMARY, lists.ACT_DETAIL_REPLACED, lists.ACT_DETAIL_ENDED]
    assert all(set(v) == {"from", "to"} for x in world.logged for v in x["details"]["fields"].values())
    r = world.http.get(f"{DIR}/companies", params={"q": "harbor"})
    assert sorted(c["id"] for c in r.json()["companies"]) == ["harbor1", "harbor2"]


def test_the_engines_date_refusals_reach_a_directory_action(world):
    home = _id(world.crm, contactId="rosa", value="+12165550140")          # started 2025-01-15
    r = world.http.post(f"{DIR}/{home}/end", json={"endDate": "2024-01-01"})
    assert r.status_code == 400 and r.json()["detail"] == cd.END_BEFORE_START
    r = world.http.post(DIR, json={"kind": "Email", "value": "a@b.example", "startDate": "2027-01-01"})
    assert r.status_code == 400 and r.json()["detail"] == cd.START_AFTER_TODAY


def test_remove_in_the_directories_is_for_a_staff_administrator_and_says_so(world):
    old = _id(world.crm, contactId="rosa", value="rosa@oldmill.example")
    before = len(world.crm.records[cdcrm.ENTITY])
    r = world.http.delete(f"{DIR}/{old}")
    assert r.status_code == 403 and r.json()["detail"] == lists.REMOVE_REFUSED
    assert len(world.crm.records[cdcrm.ENTITY]) == before and not world.logged
    world.user = ADMIN
    r = world.http.delete(f"{DIR}/{old}")
    assert r.status_code == 200 and "rosa@oldmill.example" not in _values(r.json(), "Email", "ended")
    assert world.logged[-1]["action"] == lists.ACT_DETAIL_REMOVED
    assert world.logged[-1]["details"]["fields"]["Email"]["to"] is None


def test_a_directory_save_of_one_email_goes_through_the_engine(world):
    """A form that still holds single boxes (a page opened before the switch)
    keeps the history too: the old value is ended, never discarded."""
    r = world.http.put("/directory/contacts/api/records/rosa",
                       json={"changes": {"emailAddress": "rosa@moved.example", "firstName": "Rosalind"}})
    assert r.status_code == 200, r.text
    entries = {e["value"]: e for e in world.crm.entries(contactId="rosa", kind="Email")}
    assert entries["rosa@bakery.example"]["endDate"] == TODAY
    assert entries["rosa@moved.example"]["isPrimary"] is True and not entries["rosa@moved.example"].get("endDate")
    contact = world.crm.records["Contact"]["rosa"]
    assert contact["emailAddress"] == "rosa@moved.example" and contact["firstName"] == "Rosalind"
    logged = world.logged[-1]
    assert logged["app"] == action_log.APP_DIRECTORIES
    assert logged["details"]["fields"]["Primary email"] == {
        "from": "rosa@bakery.example (Work)", "to": "rosa@moved.example (Work)"}
    assert "detailFields" not in r.json()


def test_save_single_values_adds_ends_and_makes_primary(world):
    crm = world.crm
    # A value the contact already holds as another current entry becomes the primary.
    rest, fields = run(lists.save_single_values(crm, crm, "rosa", {"phoneNumber": "(216) 555-0140", "cSpouseName": "Al"}))
    assert rest == {"cSpouseName": "Al"} and "Primary phone" in fields
    assert crm.records["Contact"]["rosa"]["phoneNumber"] == "+12165550140"
    assert len(crm.entries(contactId="rosa", kind="Phone")) == 3            # nothing new, nothing ended
    # One part of the postal address changed: a Replace of the whole primary address.
    rest, fields = run(lists.save_single_values(crm, crm, "rosa", {"addressCity": "Cleveland"}))
    assert rest == {} and crm.records["Contact"]["rosa"]["addressCity"] == "Cleveland"
    assert crm.records["Contact"]["rosa"]["addressStreet"] == "410 River Rd"
    assert [e["endDate"] for e in crm.entries(contactId="rosa", kind="Postal address")
            if e.get("postalAddressCity") == "Lakewood"] == [TODAY]
    # Emptied: an End. Where there was none: an Add.
    run(lists.save_single_values(crm, crm, "luis", {"phoneNumber": ""}))
    assert crm.entries(contactId="luis", kind="Phone")[0]["endDate"] == TODAY
    run(lists.save_single_values(crm, crm, "luis", {"addressStreet": "5 Elm St", "addressCity": "Parma"}))
    assert crm.entries(contactId="luis", kind="Postal address")[0]["isPrimary"] is True
    # An unchanged value writes nothing.
    crm.calls.clear()
    rest, fields = run(lists.save_single_values(crm, crm, "rosa", {"emailAddress": "ROSA@bakery.example"}))
    assert (rest, fields) == ({}, {}) and not crm.count("update") and not crm.count("create")


def test_switch_off_each_directory_screen_is_todays(world, monkeypatch):
    monkeypatch.delenv("CONTACT_DETAILS")
    get_settings.cache_clear()
    crm = world.crm
    before = json.dumps(crm.records, sort_keys=True, default=str)
    assert world.http.get(DIR).json()["available"] is False
    r = world.http.post(DIR, json={"kind": "Email", "value": "x@example.com"})
    assert r.status_code == 409 and "not switched on" in r.json()["detail"]
    assert json.dumps(crm.records, sort_keys=True, default=str) == before
    # A save is today's: nothing is taken out of it.
    changes = {"emailAddress": "rosa@moved.example", "addressCity": "Parma"}
    assert run(lists.save_single_values(crm, crm, "rosa", changes)) == (changes, {})
    assert run(lists.company_contacts(crm, crm, "bake")) is None
    panels = [{"title": "", "fields": [{"key": "emailAddress", "editable": True, "subFields": []}]}]
    from directory import service
    from directory.config import DIRECTORIES

    assert run(service._with_contact_lists(crm, DIRECTORIES["contacts"], "rosa", panels)) is False
    assert panels[0]["fields"][0]["editable"] is True and len(panels) == 1


def test_a_crm_without_the_record_type_is_todays(monkeypatch):
    _on(monkeypatch)
    crm = cdcrm.Crm(record_type=False)
    crm.put("Contact", cdcrm.contact("Rosa", id="rosa", emails=("rosa@bakery.example",)))
    assert run(lists.lists_on(crm)) is False
    changes = {"emailAddress": "new@example.com"}
    assert run(lists.save_single_values(crm, crm, "rosa", changes)) == (changes, {})


def test_the_contact_view_shows_other_current_values_and_a_history(world):
    """UI-25: the primary values as before, the other current ones beneath
    them with their labels, the ended ones under History; the Edit pop-up
    leaves out the boxes the lists replace."""
    from directory import viewservice

    def item(name, kind="text", value="x"):
        return {"name": name, "label": name, "kind": kind, "value": value, "always": True, "attention": None}

    groups = [
        {"title": "How to reach them", "items": [item("emailAddress", "email"), item("phoneNumber", "phone"),
                                                 item("address", "address"), item("cLinkedInProfile", "url")]},
        {"title": "At the chapter", "items": [item("cContactType"), item("cPrimaryCompany", "link"), item("title")]},
        {"title": "Record", "muted": True, "items": [item("createdAt")]},
    ]
    facts = [{"name": "cContactType", "value": ["Client"]}, {"name": "cPrimaryCompanyName", "value": "Stale Co."},
             {"name": "title", "value": "Stale"}]
    edit = [{"title": "How to reach them", "fields": [{"name": "emailAddress"}, {"name": "phoneNumber"},
                                                       {"name": "address"}, {"name": "cLinkedInProfile"}]},
            {"title": "At the chapter", "fields": [{"name": "title"}]}]
    assert run(viewservice._contact_details(world.crm, "rosa", groups, facts, edit)) is True
    reach = [(i["label"], i["kind"], i["value"]) for i in groups[0]["items"]]
    assert reach[:2] == [("emailAddress", "email", "x"), ("Sends from email", "email", "rr109@bakery.example")]
    assert ("Office phone", "phone", "+12165550140") in reach
    assert ("Home address", "address", ["88 Shore Dr", "Rocky River, OH 44116"]) in reach
    chapter = {i["name"]: i for i in groups[1]["items"]}
    assert chapter["company"]["value"] == {"id": "bake", "name": "Riverside Bakery LLC"}
    assert chapter["company"]["href"] == "/directory/companies/record/bake"
    assert chapter["companyTitle"]["value"] == "Owner"
    assert "cPrimaryCompany" not in chapter and "title" not in chapter
    assert [i["label"] for i in groups[1]["items"]][-1] == "Other company"
    assert [g["title"] for g in groups] == ["How to reach them", "At the chapter", "History", "Record"]
    history = groups[2]["items"]
    assert len(history) == 5 and {i["kind"] for i in history} == {"parts"}      # never a compose link
    old = next(i for i in history if "rosa@oldmill.example" in i["value"]["parts"])
    assert old["label"] == "Work email"
    assert old["value"]["parts"][2:] == [{"date": "2012-04-02"}, " to ", {"date": "2017-12-22"}]
    unknown = next(i for i in history if "rosa1979@mailbox.example" in i["value"]["parts"])
    assert "Start not known" in unknown["value"]["parts"]
    assert [f["value"] for f in facts] == [["Client"], "Riverside Bakery LLC", "Owner"]
    assert edit == [{"title": "How to reach them", "fields": [{"name": "cLinkedInProfile"}]}]


def test_the_older_pop_up_gets_the_same_for_reading_and_no_boxes_to_edit(world):
    from directory import service
    from directory.config import DIRECTORIES

    panels = [{"title": "Overview", "fields": [
        {"key": "emailAddress", "type": "email", "value": "rosa@bakery.example", "editable": True},
        {"key": "address", "type": "address", "editable": True, "subFields": [{"key": "addressCity", "editable": True}]},
        {"key": "cSpouseName", "type": "text", "editable": True}]}]
    assert run(service._with_contact_lists(world.crm, DIRECTORIES["contacts"], "rosa", panels)) is True
    fields = {f["key"]: f for f in panels[0]["fields"]}
    assert fields["emailAddress"]["editable"] is False and fields["address"]["subFields"] == []
    assert fields["cSpouseName"]["editable"] is True
    assert [p["title"] for p in panels[1:]] == ["Other emails, phones, addresses and companies", "History"]
    others = panels[1]["fields"]
    assert ("Sends from email", "email", "rr109@bakery.example") in [(f["label"], f["type"], f["value"]) for f in others]
    assert all(f["detail"] and not f["editable"] for p in panels[1:] for f in p["fields"])
    # An ended address is text with its dates, never an address to write to.
    ended = next(f for f in panels[2]["fields"] if "rosa@oldmill.example" in f["value"])
    assert ended["type"] == "text" and ended["value"].endswith("Apr 2, 2012 to Dec 22, 2017")
    # A company's page shows nothing of the kind: the lists are a contact's.
    company = [{"title": "", "fields": [{"key": "emailAddress", "editable": True}]}]
    assert run(service._with_contact_lists(world.crm, DIRECTORIES["companies"], "bake", company)) is False


def test_a_staff_only_field_stays_out_of_the_directories(world):
    from directory import service
    from directory.views import CONTACT_VIEW

    assert service.STAFF_ONLY_FIELDS == {"CMentorProfile": frozenset({"clientPreferences"})}
    staff_only = set().union(*service.STAFF_ONLY_FIELDS.values())
    view = world.http.get(DIR).json()
    assert "clientPreferences" not in json.dumps(view)
    assert not staff_only & set(lists.REPLACED_FIELDS) and not staff_only & CONTACT_VIEW.names()
    # What the lists send is an entry's own fields and nothing of a record.
    row = view["lists"][0]["current"][0]
    assert set(row) <= {"id", "kind", "value", "address", "companyId", "companyName", "title", "label", "primary",
                        "startDate", "endDate", "note", "current", "text", "optOut", "invalid"}
    # The Mentors directory, whose record holds the staff-only field, gets no lists.
    assert world.http.get("/directory/mentors/api/contacts/rosa/details").status_code == 404
    for kind in ("contacts", "companies", "mentors"):
        session = world.http.get(f"/directory/{kind}/api/session")
        if session.status_code == 200:
            assert session.json()["contactLists"] is (kind != "mentors")


def test_a_companys_people_come_from_the_engine_current_then_former(world):
    from directory import service
    from directory.config import DIRECTORIES

    people = run(service.company_people(world.crm, DIRECTORIES["companies"], "bake"))
    assert [(p["name"], p["title"], p["startDate"], p["endDate"]) for p in people["contacts"]] == [
        ("Rosa Rivera", "Owner", "2018-01-08", "")]
    assert [(p["name"], p["title"], p["startDate"], p["endDate"]) for p in people["former"]] == [
        ("Luis Rivera", "Head baker", "2019-05-01", "2025-06-30")]
    # A second company of Rosa's lists her too, though her built-in company is the first.
    chamber = run(service.company_people(world.crm, DIRECTORIES["companies"], "chamber"))
    assert [p["name"] for p in chamber["contacts"]] == ["Rosa Rivera"] and chamber["former"] == []
    assert max(c[2] for c in world.crm.calls if c[0] == "list") <= 200


def test_analytics_counts_a_companys_contacts_as_the_directories_list_them(world):
    from analytics import records
    from directory import service
    from directory.config import DIRECTORIES

    ctx = SimpleNamespace(espo=world.crm, record_id="chamber")
    people = run(records._company_people(ctx, "chamber"))
    listed = run(service.company_people(world.crm, DIRECTORIES["companies"], "chamber"))["contacts"]
    assert [p["id"] for p in people] == [p["id"] for p in listed] == ["rosa"]
    assert people[0]["title"] == "Board member"          # her title at THIS company
    # Counted by the built-in company alone she would be missed: it is the bakery.
    assert world.crm.records["Contact"]["rosa"]["accountId"] == "bake"


# --- Mentor Administration ---------------------------------------------------------------

MA = "/mentoradmin/api/mentors/mp-rosa/contactdetails"


def test_mentor_administration_shows_the_linked_contacts_lists(world):
    in_the_directories = world.http.get(DIR).json()          # as a member of the Workspace team
    world.user = STAFF
    view = world.http.get(MA).json()
    assert view == in_the_directories                         # the same entries in both places
    assert [x["kind"] for x in view["lists"]] == ["Email", "Phone", "Postal address", "Company"]
    assert "rosa.rivera@chapter.example" not in json.dumps(view)        # the chapter address is not a contact detail


def test_a_mentor_administration_action_is_in_the_mentors_history_with_old_and_new_values(world):
    world.user = STAFF
    office = _id(world.crm, contactId="rosa", value="+12165550140")
    r = world.http.post(f"{MA}/{office}/end", json={})
    assert r.status_code == 200, r.text
    assert world.crm.entries(id=office)[0]["endDate"] == TODAY
    logged = world.logged[-1]
    assert logged["app"] == action_log.APP_MENTOR_ADMIN and logged["action"] == lists.ACT_DETAIL_ENDED
    assert (logged["parent_type"], logged["parent_id"]) == ("CMentorProfile", "mp-rosa")
    assert logged["details"]["fields"]["Phone"] == {
        "from": "+12165550140 (Office)", "to": f"+12165550140 (Office), ended {TODAY}"}
    # The stream note on the profile is the summary: what was done, never a value.
    assert logged["summary"] == "Ended a phone number of Rosa Rivera."


def test_mentor_administration_resolves_the_contact_from_the_mentor_never_from_the_page(world):
    world.user = STAFF
    r = world.http.get("/mentoradmin/api/mentors/mp-none/contactdetails")
    assert r.status_code == 400 and "no linked Contact" in r.json()["detail"]
    luis = _id(world.crm, contactId="luis", kind="Email")
    r = world.http.put(f"{MA}/{luis}", json={"value": "hacked@example.com"})      # another contact's entry
    assert r.status_code == 400 and "no longer there" in r.json()["detail"]
    assert world.crm.entries(id=luis)[0]["value"] == "luis@bakery.example"
    # Not on the Mentor Administration Team: the application's own gate answers.
    world.user = MEMBER
    assert world.http.get(MA).status_code == 403
    # Remove needs a staff administrator, here as everywhere.
    world.user = STAFF
    old = _id(world.crm, contactId="rosa", value="rosa@oldmill.example")
    r = world.http.delete(f"{MA}/{old}")
    assert r.status_code == 403 and r.json()["detail"] == lists.REMOVE_REFUSED


def test_a_mentor_administration_save_of_the_contact_goes_through_the_engine(world, monkeypatch):
    from mentoradmin import service

    async def nothing(*a, **kw):
        return []

    async def record(client, mentor_id, **kw):
        return {"id": mentor_id}

    monkeypatch.setattr(service, "_sanitize_enum_changes", nothing)
    monkeypatch.setattr(service, "reconcile_user_links", nothing)
    monkeypatch.setattr(service, "get_mentor", record)
    run(service.update_mentor(world.crm, "mp-rosa", {"phoneNumber": "216 555 0166", "lastName": "Rivera-Lake"}))
    phones = {e["value"]: e for e in world.crm.entries(contactId="rosa", kind="Phone")}
    assert phones["+12165550112"]["endDate"] == TODAY and phones["+12165550166"]["isPrimary"] is True
    contact = world.crm.records["Contact"]["rosa"]
    assert contact["phoneNumber"] == "+12165550166" and contact["lastName"] == "Rivera-Lake"
    assert sorted(r["phoneNumber"] for r in contact["phoneNumberData"]) == ["+12165550140", "+12165550166"]
    # A refusal of the engine is said in the application's own error, before that value is written.
    with pytest.raises(service.MentorAdminError, match="10 to 15 digits"):
        run(service.update_mentor(world.crm, "mp-rosa", {"phoneNumber": "12"}))


def test_the_mentor_view_shows_other_current_values_companies_and_a_history(world):
    from mentoradmin import views

    view = {"header": [{"name": "emailAddress", "col": 1, "tag": "Personal"}, {"name": "phoneNumber", "col": 1},
                       {"name": "address", "col": 2}],
            "groups": [{"title": "Mentor Status", "items": []}, {"title": "Mentor Settings", "items": []}, {"title": "Record", "muted": True, "items": []}]}
    run(views._contact_details(world.crm, "rosa", view))
    assert [(h["name"].startswith("detail-"), h.get("tag"), h["col"]) for h in view["header"]] == [
        (False, "Personal", 1), (True, "Sends from", 1), (False, None, 1), (True, "Office", 1),
        (False, None, 2), (True, "Home", 2)]
    assert [g["title"] for g in view["groups"]] == ["Mentor Status", "Companies", "History", "Mentor Settings", "Record"]
    assert [i["value"]["name"] for i in view["groups"][1]["items"]] == [
        "Riverside Bakery LLC, Owner", "Lakewood Chamber, Board member"]
    assert len(view["groups"][2]["items"]) == 5


# --- My Profile ----------------------------------------------------------------------------

MP = "/mentorprofile/api/contactdetails"


def test_my_profile_shows_the_members_own_emails_phones_and_addresses(world):
    world.user = ROSA
    view = world.http.get(MP).json()
    assert view["contactId"] == "rosa" and view["canRemove"] is False
    assert [x["kind"] for x in view["lists"]] == ["Email", "Phone", "Postal address"]       # no companies
    assert world.http.get(f"{MP}/companies").status_code in (404, 405)
    # The chapter address is a field of the mentor profile, not a contact detail.
    assert "rosa.rivera@chapter.example" not in json.dumps(view)


def test_no_route_of_my_profile_names_a_contact():
    from mentorprofile.router import router

    paths = sorted({r.path for r in router.routes if "contactdetails" in r.path})
    assert paths == ["/mentorprofile/api/contactdetails", "/mentorprofile/api/contactdetails/{entry_id}",
                     "/mentorprofile/api/contactdetails/{entry_id}/end",
                     "/mentorprofile/api/contactdetails/{entry_id}/primary",
                     "/mentorprofile/api/contactdetails/{entry_id}/replace"]
    assert not any("contact_id" in p or "mentor_id" in p for p in paths)


def test_my_profile_acts_only_on_the_members_own_contact(world):
    """The contact is resolved on the server from the sign-in. A contact id
    sent in the address or the body is not read, and another contact's entry
    is not there to be changed."""
    world.user = ROSA
    luis_before = json.dumps(world.crm.records["Contact"]["luis"], sort_keys=True)
    luis_entries = json.dumps(world.crm.entries(contactId="luis"), sort_keys=True)
    r = world.http.post(f"{MP}?contactId=luis&contact_id=luis",
                        json={"kind": "Email", "value": "mine@example.com", "contactId": "luis", "contact_id": "luis"})
    assert r.status_code == 200, r.text
    assert r.json()["contactId"] == "rosa" and "mine@example.com" in _values(r.json(), "Email")
    assert world.crm.entries(value="mine@example.com")[0]["contactId"] == "rosa"
    # Every way to name another contact's entry is refused, and nothing of theirs moves.
    for entry in world.crm.entries(contactId="luis"):
        for method, path, body in (("put", f"{MP}/{entry['id']}", {"value": "x@example.com"}),
                                   ("post", f"{MP}/{entry['id']}/replace", {"value": "x@example.com"}),
                                   ("post", f"{MP}/{entry['id']}/end", {}),
                                   ("post", f"{MP}/{entry['id']}/primary", None)):
            r = getattr(world.http, method)(path, **({"json": body} if body is not None else {}))
            assert r.status_code == 400, (method, path, r.text)
    assert json.dumps(world.crm.records["Contact"]["luis"], sort_keys=True) == luis_before
    assert json.dumps(world.crm.entries(contactId="luis"), sort_keys=True) == luis_entries
    # Every write the engine made was to her own Contact.
    assert {c[2] for c in world.crm.calls if c[0] == "update" and c[1] == "Contact"} == {"rosa"}
    logged = world.logged[-1]
    assert (logged["parent_type"], logged["parent_id"], logged["actor_id"]) == ("Contact", "rosa", "u-rosa")


def test_my_profile_replace_keeps_the_old_phone_as_ended(world):
    world.user = ROSA
    mobile = _id(world.crm, contactId="rosa", value="+12165550112")
    r = world.http.post(f"{MP}/{mobile}/replace", json={"value": "216 555 0188", "label": "Mobile"})
    assert r.status_code == 200, r.text
    assert _values(r.json(), "Phone")[0] == "+12165550188"
    assert "+12165550112" in _values(r.json(), "Phone", "ended")
    assert world.crm.records["Contact"]["rosa"]["phoneNumber"] == "+12165550188"
    fields = world.logged[-1]["details"]["fields"]
    assert fields["Primary phone"] == {"from": "+12165550112 (Mobile)", "to": "+12165550188 (Mobile)"}
    assert world.logged[-1]["app"] == action_log.APP_MENTOR_PROFILE


def test_my_profile_refuses_remove_and_a_company_in_words(world):
    world.user = ROSA
    old = _id(world.crm, contactId="rosa", value="rosa@oldmill.example")
    count = len(world.crm.records[cdcrm.ENTITY])
    r = world.http.delete(f"{MP}/{old}")
    assert r.status_code == 403 and r.json()["detail"] == lists.REMOVE_REFUSED
    r = world.http.post(MP, json={"kind": "Company", "companyId": "harbor1"})
    assert r.status_code == 400 and r.json()["detail"] == lists.KIND_REFUSED
    company = _id(world.crm, contactId="rosa", kind="Company", companyId="chamber")
    r = world.http.post(f"{MP}/{company}/end", json={})
    assert r.status_code == 400 and r.json()["detail"] == lists.KIND_REFUSED
    assert len(world.crm.records[cdcrm.ENTITY]) == count and not world.logged
    assert not world.crm.entries(id=company)[0].get("endDate")
    # A staff administrator's own profile: Remove acts, on their own entry.
    world.user = {**ROSA, "isAdmin": True}
    assert world.http.delete(f"{MP}/{old}").status_code == 200


def test_a_sign_in_with_no_contact_is_told_so(world):
    world.user = MEMBER                    # u-joe: no mentor profile, no linked Contact
    r = world.http.get(MP)
    assert r.status_code == 400 and "no linked Contact" in r.json()["detail"]
    r = world.http.post(MP, json={"kind": "Email", "value": "a@b.example"})
    assert r.status_code == 400 and not world.crm.entries(value="a@b.example")


def test_my_profiles_page_gets_no_single_boxes_and_its_save_goes_through_the_engine(world, monkeypatch):
    from mentorprofile import service

    spec = run(service.own_fields(world.crm, "u-rosa"))
    names = {f["name"] for f in spec}
    assert not names & set(lists.REPLACED_FIELDS) and {"firstName", "lastName", "cSpouseName"} <= names
    # cbmEmail was never a field of this page, and is not one now.
    assert "cbmEmail" not in names and "cbmEmail" not in service.EDIT_NAMES
    # The save's own whitelist keeps the single values and takes them through the engine.
    assert {"emailAddress", "phoneNumber", "addressCity"} <= service.CONTACT_NAMES

    async def profile(client, user_id, settings=None):
        return {"profileFound": True}

    monkeypatch.setattr(service, "get_own_profile", profile)
    run(service.update_own_profile(world.crm, "u-rosa", {"emailAddress": "rosa@home.example", "cbmEmail": "x@y.example"}))
    emails = {e["value"]: e for e in world.crm.entries(contactId="rosa", kind="Email")}
    assert emails["rosa@bakery.example"]["endDate"] == TODAY and emails["rosa@home.example"]["isPrimary"] is True
    assert world.crm.records["CMentorProfile"]["mp-rosa"]["cbmEmail"] == "rosa.rivera@chapter.example"


def test_switch_off_my_profile_and_mentor_administration_are_todays(world, monkeypatch):
    from mentorprofile import service

    monkeypatch.delenv("CONTACT_DETAILS")
    get_settings.cache_clear()
    names = {f["name"] for f in run(service.own_fields(world.crm, "u-rosa"))}
    assert {"emailAddress", "phoneNumber", "addressStreet", "addressCity"} <= names
    world.user = ROSA
    assert world.http.get(MP).json()["available"] is False
    assert world.http.post(MP, json={"kind": "Email", "value": "x@example.com"}).status_code == 409
    world.user = STAFF
    assert world.http.get(MA).json()["available"] is False
    office = _id(world.crm, contactId="rosa", value="+12165550140")
    assert world.http.post(f"{MA}/{office}/end", json={}).status_code == 409
    assert not world.crm.entries(id=office)[0].get("endDate") and not world.logged
    assert run(service.own_lists_on("rosa")) is False


# --- a sign-in's phone, and the phone copy ---------------------------------------------

def test_the_phone_a_sign_in_takes_is_the_primary_current_phone_from_the_engine(world):
    from users import contact_link

    crm = world.crm
    stale = {"rosa": {"id": "rosa", "phoneNumber": "+10000000000"},             # the engine says otherwise
             "new": {"id": "new", "phoneNumber": "+12165550001"},              # no phone entry yet: kept
             "luis": {"id": "luis"}}                                            # the read did not return it: left out
    out = run(contact_link._primary_phones(crm, stale))
    assert out["rosa"]["phoneNumber"] == "+12165550112"
    assert out["new"]["phoneNumber"] == "+12165550001" and "phoneNumber" not in out["luis"]
    # A contact whose every phone is ended has no phone to copy.
    mobile = _id(crm, contactId="luis", kind="Phone")
    run(cd.end(crm, crm, "luis", mobile))
    assert run(contact_link._primary_phones(crm, {"luis": {"id": "luis", "phoneNumber": "+1"}}))["luis"]["phoneNumber"] is None


def test_switch_off_the_phone_copy_reads_the_built_in_field(world, monkeypatch):
    from users import contact_link

    monkeypatch.delenv("CONTACT_DETAILS")
    get_settings.cache_clear()
    world.crm.calls.clear()
    stale = {"rosa": {"id": "rosa", "phoneNumber": "+10000000000"}}
    assert run(contact_link._primary_phones(world.crm, stale))["rosa"]["phoneNumber"] == "+10000000000"
    assert not world.crm.count("list", cdcrm.ENTITY)


def test_a_phone_action_copies_to_the_sign_in_as_every_contact_save_does(world, monkeypatch):
    copied = []

    async def copy_on_save(contact_id):
        copied.append(contact_id)
        return ["The Contact was saved, but its name or phone was not copied."]

    monkeypatch.setattr("users.contact_link.copy_on_save", copy_on_save)
    mobile = _id(world.crm, contactId="rosa", value="+12165550112")
    r = world.http.post(f"{DIR}/{mobile}/replace", json={"value": "216 555 0188"})
    assert copied == ["rosa"] and "not copied" in r.json()["warning"]
    world.http.post(DIR, json={"kind": "Email", "value": "a@b.example"})
    assert copied == ["rosa"]                                                   # an email is not copied


# --- the field check's markings (UI-25) ----------------------------------------------------

def test_every_field_of_the_record_type_is_shown_in_the_lists_or_left_out():
    from directory.views import CONTACT_DETAIL_VIEW, CONTACT_VIEW, VIEWS
    from mentoradmin.views import MENTOR_VIEW
    from scripts.check_view_fields import unplaced

    plan = json.loads((ROOT / "scripts/plans/contact-detail.json").read_text())
    fields = {f["name"]: {"type": f["type"]} for f in plan["fields"]}
    fields.update({link["link"]: {"type": "link"} for link in plan["links"]})
    # What every record type of this kind has besides.
    fields.update({n: {"type": "varchar"} for n in ("name", "description", "createdAt", "modifiedAt")})
    fields.update({n: {"type": "link"} for n in ("createdBy", "modifiedBy", "assignedUser")})
    fields["teams"] = {"type": "linkMultiple"}
    for part in cd.ADDRESS_PARTS:
        fields["postalAddress" + part] = {"type": "varchar"}
    assert unplaced(fields, CONTACT_DETAIL_VIEW) == []
    fields["somethingNew"] = {"type": "varchar"}
    assert unplaced(fields, CONTACT_DETAIL_VIEW) == ["somethingNew (varchar)"]
    # The engine's own select names nothing the marking does not know.
    known = CONTACT_DETAIL_VIEW.names() | {n for n, _ in CONTACT_DETAIL_VIEW.left_out}
    for name in cd.ENTRY_SELECT.split(","):
        base = re.sub(r"(Id|Name|Street|City|State|PostalCode|Country)$", "", name)
        assert name == "id" or name in known or base in known, name
    # The two screens that show the lists say so; the record type has no page of its own.
    assert CONTACT_VIEW.details and MENTOR_VIEW.details and not VIEWS["companies"].details
    assert CONTACT_DETAIL_VIEW not in VIEWS.values()
    left = dict(CONTACT_VIEW.left_out)
    assert "contact's details" in left["account"] and "accounts" in left


# --- the pages ---------------------------------------------------------------------------

@pytest.mark.parametrize("page", sorted(PAGES))
def test_every_screen_uses_the_one_shared_piece_and_no_copy(page):
    text = PAGES[page].read_text()
    assert 'js.src = "/shared/contact-details.js";' in text and 'css.href = "/shared/contact-details.css";' in text
    assert "CBMContactDetails." in text
    # None draws a list, a label list or an action's pop-up of its own.
    for own in ("cbm-cd__", "Make primary", "No longer used", "Sends from"):
        assert own not in text, own
    # Mentor Administration's own Other Actions ▾ menu (UI-9, #149 task 4) is not a copy of the contact-details pop-up.
    assert "Other Actions" not in _added(page), "Other Actions"


def test_the_pages_load_the_piece_only_when_needed():
    for name in ("directory/frontend/record.html", "directory/frontend/index.html",
                 "mentoradmin/frontend/index.html", "mentorprofile/frontend/index.html"):
        assert "contact-details" not in (ROOT / name).read_text(), name


def _added(page: str) -> str:
    """The part of a page script this task added: its contact lists block."""
    text = PAGES[page].read_text()
    start = text.index("#136, task 8")
    return text[start:text.index("\n  function ", text.index("loadContactDetailsPiece().then", start))]


@pytest.mark.parametrize("page", sorted(PAGES))
def test_no_button_is_disabled_and_no_browser_dialog_is_used(page):
    added = _added(page)
    assert ".disabled" not in added and "disabled" not in added.replace("never disabled", "")
    assert not re.search(r"\b(confirm|alert|prompt)\(", added)
    assert "max-width" not in added and "maxWidth" not in added          # UI-4


def test_the_lists_pop_up_of_the_shared_piece_is_one_pop_up_at_a_time():
    piece = (SHARED / "contact-details.js").read_text()
    assert re.search(r"root\.CBMContactDetails = \{[^}]*\bopen: open\b[^}]*\};", piece)
    assert "recordContact: recordContact" in piece            # task 5's export is kept
    opened = piece[piece.index("  function open(opts) {"):piece.index("  root.CBMContactDetails = ")]
    # The lists' pop-up closes before an action's pop-up opens, and comes back after.
    assert "before: function () { acting = true; handle.close(); }" in opened
    assert re.search(r"after: function \(changed, data, kind\) \{[^}]*show\(\);", opened, re.S)
    assert 'close: "Close"' in opened and "disabled" not in opened
    # Where a screen has a pop-up of its own, it steps aside the same way.
    assert "pilotPop.hidden = true" in _added("Mentor Administration")
    assert "closeModal();" in _added("the Directories' grid page")


def test_my_profile_asks_for_no_contact_and_says_where_the_chapter_address_is():
    text = PAGES["My Profile"].read_text()
    added = _added("My Profile")
    assert 'api("/contactdetails" + (path || "")' in added
    assert "encodeURIComponent" not in added                              # no id of any kind in its addresses
    assert "Your chapter email address is kept by staff and is not in these lists." in text
    assert "Fellow members can see your primary email" in text            # MP6: said under the lists


def test_the_directories_reach_the_lists_by_a_button_in_plain_words():
    record = PAGES["the Directories' record page"].read_text()
    assert 'out.push({ label: "Change contact details"' in record          # Other actions (UI-9)
    assert 'el("button", "cbm-button cbm-button--secondary dir__sm", "Change contact details")' in record
    # The composer's own addresses stay the record's email fields (task 7 changes that collection).
    assert 'if (f.type !== "email" || !f.value || f.detail) return;' in record
    assert '"Former: " + from + " to " + listDate(c.endDate)' in record


def test_the_action_log_words_are_plain():
    for action in lists.DETAIL_ACTIONS:
        word, summary, details = lists.log_details(action, {"kind": "Email", "name": "Rosa Rivera", "fields": {}})
        assert word == lists.DETAIL_ACTIONS[action][0] and "Rosa Rivera" in summary and "@" not in summary
        assert details == {"kind": "Email", "fields": {}}
    assert lists.failure(cd.ContactDetailError(lists.REMOVE_REFUSED))[0] == 403
    assert lists.failure(cd.ContactDetailsUnavailable("x"))[0] == 409
    assert lists.failure(cd.ContactDetailDateError(cd.END_BEFORE_START, "endDate")) == (400, cd.END_BEFORE_START)


# --- ending a company asks about that company's records (task 5's rule) ----------------

def test_ending_a_company_asks_about_its_records_where_the_page_shows_companies(world):
    chamber = _id(world.crm, contactId="rosa", kind="Company", companyId="chamber")
    r = world.http.get(f"{DIR}/{chamber}/records")
    assert r.status_code == 200 and set(r.json()) == {"records", "hidden"}
    world.user = STAFF
    r = world.http.get(f"{MA}/{chamber}/records")
    assert r.status_code == 200 and set(r.json()) == {"records", "hidden"}
    # My Profile shows no companies, so it has no such question.
    world.user = ROSA
    assert world.http.get(f"{MP}/{chamber}/records").status_code in (404, 405)
    for page in ("the Directories' record page", "the Directories' grid page", "Mentor Administration"):
        assert 'companyRecords: function (row) { return api(base + "/" + encodeURIComponent(row.id) + "/records"); }' \
            in PAGES[page].read_text(), page
    assert "companyRecords" not in PAGES["My Profile"].read_text()
    # The lists' own pop-up hands the question on to the lists it holds.
    assert "companyRecords: opts.companyRecords" in (SHARED / "contact-details.js").read_text()


def test_the_shared_action_ends_a_companys_records_only_through_the_applications_own_function(world):
    crm = world.crm
    chamber = _id(crm, contactId="rosa", kind="Company", companyId="chamber")
    asked = []

    async def end_records(client, system, contact_id, company_id, keys, **kw):
        asked.append((contact_id, company_id, keys, kw["user_id"]))
        return {"recordsEnded": [], "recordsLeft": [{"name": "A record", "reason": "No."}]}

    out = run(lists.act(crm, crm, crm, "rosa", "end", entry_id=chamber, body={"endRecords": ["CPartnerProfile:r1"]},
                        user_id="u-joe", end_records=end_records))
    assert asked == [("rosa", "chamber", ["CPartnerProfile:r1"], "u-joe")]
    assert "A record: No." in out["warning"] and out["recordsLeft"]
    # With none given (My Profile), the entry's End does nothing more.
    bake = _id(crm, contactId="rosa", kind="Company", companyId="bake")
    out = run(lists.act(crm, crm, crm, "rosa", "end", entry_id=bake, body={"endRecords": ["CPartnerProfile:r1"]}))
    assert "recordsEnded" not in out and len(asked) == 1


# --- Topic 149 (answer 149.5): the email list keeps Google's recovery email in step ------
# A change of the member's own primary email through My Profile's list updates
# the chapter mailbox's recovery email in Google, by the Email box's own rule
# (mentorprofile.router._sync_recovery_email). Staff actions in Mentor
# Administration never do.

class _Google:
    def __init__(self, *, error=None):
        from core.google_directory import DirectoryUser
        self.user = DirectoryUser(found=True, recovery_email="rosa@bakery.example", is_admin=False)
        self.error, self.writes = error, []

    async def get_user(self, email):
        return self.user

    async def set_recovery_email(self, email, recovery):
        from core.google_directory import GoogleDirectoryError
        if self.error:
            raise GoogleDirectoryError(self.error)
        self.writes.append((email, recovery))


def _google(monkeypatch, *, on=True, sandbox="", error=None):
    from core.google_directory import ResolvedGoogle

    g = _Google(error=error)
    monkeypatch.setenv("TEMP_PASSWORD_EMAIL", "true" if on else "false")
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", sandbox)
    get_settings.cache_clear()

    async def resolved(settings):
        return ResolvedGoogle(g, True, True, "")

    monkeypatch.setattr("core.google_directory.resolve_google_stored", resolved)
    return g


def test_replacing_the_primary_email_in_my_profiles_list_updates_google(world, monkeypatch):
    g = _google(monkeypatch)
    world.user = ROSA
    work = _id(world.crm, contactId="rosa", value="rosa@bakery.example")
    r = world.http.post(f"{MP}/{work}/replace", json={"value": "rosa@home.example", "label": "Personal"})
    assert r.status_code == 200, r.text
    assert g.writes == [("rosa.rivera@chapter.example", "rosa@home.example")]
    assert not r.json().get("warning")
    assert [x["action"] for x in world.logged] == [lists.ACT_DETAIL_REPLACED, "Recovery Email Updated"]
    assert world.logged[-1]["summary"] == "Recovery email for rosa.rivera@chapter.example updated in Google."


def test_making_another_email_primary_in_my_profiles_list_updates_google(world, monkeypatch):
    g = _google(monkeypatch)
    world.user = ROSA
    sends = _id(world.crm, contactId="rosa", value="rr109@bakery.example")
    r = world.http.post(f"{MP}/{sends}/primary")
    assert r.status_code == 200, r.text
    assert g.writes == [("rosa.rivera@chapter.example", "rr109@bakery.example")]


def test_a_list_action_that_leaves_the_primary_email_writes_nothing_to_google(world, monkeypatch):
    g = _google(monkeypatch)
    world.user = ROSA
    assert world.http.post(MP, json={"kind": "Email", "value": "extra@example.com"}).status_code == 200
    mobile = _id(world.crm, contactId="rosa", value="+12165550112")
    assert world.http.post(f"{MP}/{mobile}/replace", json={"value": "216 555 0188"}).status_code == 200
    assert g.writes == []


def test_switch_off_the_list_writes_nothing_to_google(world, monkeypatch):
    g = _google(monkeypatch, on=False)
    world.user = ROSA
    sends = _id(world.crm, contactId="rosa", value="rr109@bakery.example")
    assert world.http.post(f"{MP}/{sends}/primary").status_code == 200
    assert g.writes == [] and [x["action"] for x in world.logged] == [lists.ACT_DETAIL_PRIMARY]


def test_a_sandbox_address_from_the_list_is_never_written_to_google(world, monkeypatch):
    g = _google(monkeypatch, sandbox="bma.test")
    world.user = ROSA
    work = _id(world.crm, contactId="rosa", value="rosa@bakery.example")
    r = world.http.post(f"{MP}/{work}/replace", json={"value": "rosa@bma.test"})
    assert r.status_code == 200 and not r.json().get("warning") and g.writes == []


def test_a_google_failure_after_a_list_change_warns_and_the_change_stands(world, monkeypatch):
    from mentorprofile import service

    g = _google(monkeypatch, error="HTTP 503")
    world.user = ROSA
    sends = _id(world.crm, contactId="rosa", value="rr109@bakery.example")
    r = world.http.post(f"{MP}/{sends}/primary")
    assert r.status_code == 200, r.text
    assert r.json()["warning"] == service.RECOVERY_EMAIL_WARNING
    assert world.crm.records["Contact"]["rosa"]["emailAddress"] == "rr109@bakery.example"
    assert g.writes == [] and [x["action"] for x in world.logged] == [lists.ACT_DETAIL_PRIMARY]


def test_a_staff_change_in_mentor_administration_never_writes_google(world, monkeypatch):
    g = _google(monkeypatch)
    world.user = STAFF
    sends = _id(world.crm, contactId="rosa", value="rr109@bakery.example")
    assert world.http.post(f"{MA}/{sends}/primary").status_code == 200
    assert world.crm.records["Contact"]["rosa"]["emailAddress"] == "rr109@bakery.example"
    assert g.writes == []


def test_the_list_and_the_email_box_share_one_sync():
    """One rule, one place: the Google write is in the service's one
    function, called from the router's one function, which both paths use."""
    router = (ROOT / "mentorprofile/router.py").read_text()
    service = (ROOT / "mentorprofile/service.py").read_text()
    assert service.count("set_recovery_email(") == 1
    assert router.count("service.sync_recovery_email(") == 1
    assert router.count("await _sync_recovery_email(") == 2
