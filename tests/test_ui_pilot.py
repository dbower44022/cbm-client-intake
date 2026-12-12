"""The pilot screen, phase 5 (UI_PILOT; prds/ui-standards-build-plan.md).

The Company record's View screen is designed in directory/views.py with every
field marked; the field check finds unplaced fields; the payload combines and
marks fields as UI-25 asks; drafts are kept per member per record and never
in the CRM; and nothing is served with the switch off.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core import branding
from core.config import Settings, get_settings
from directory.views import ALWAYS, BOOKKEEPING, COMPANY_VIEW, FILLED, KINDS, VIEWS
from directory.viewservice import _value
from scripts.check_view_fields import unplaced
from tests.test_home_v2 import _app, _login

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


# --- the arrangement (UI-25) ------------------------------------------------------

def test_every_field_is_marked_always_or_filled_with_a_known_kind():
    for arr in VIEWS.values():
        for f in arr.fields():
            assert f.mark in (ALWAYS, FILLED), f.name
            assert f.kind in KINDS, f.name


def test_the_bookkeeping_group_comes_last():
    for arr in VIEWS.values():
        assert arr.groups[-1] is BOOKKEEPING


def test_a_left_out_field_is_never_also_shown_and_each_says_why():
    for arr in VIEWS.values():
        for name, why in arr.left_out:
            assert name not in arr.names() and why.strip()


def test_the_field_check_reports_a_field_nobody_placed():
    fields = {"phoneNumber": {"type": "phone"}, "name": {"type": "varchar"},
              "newThing": {"type": "varchar"}, "id": {"type": "id"},
              "contacts": {"type": "linkMultiple"}}
    assert unplaced(fields, COMPANY_VIEW) == ["newThing (varchar)"]


# --- the payload's values (UI-25) -------------------------------------------------

def test_an_address_is_one_block_laid_out_as_on_an_envelope():
    rec = {"billingAddressStreet": "1234 Main St\nSuite 200", "billingAddressCity": "Cleveland",
           "billingAddressState": "OH", "billingAddressPostalCode": "44113", "billingAddressCountry": "US"}
    assert _value(rec, "billingAddress", "address", {}) == ["1234 Main St", "Suite 200", "Cleveland, OH 44113"]
    assert _value({}, "billingAddress", "address", {}) is None


def test_a_user_field_reads_its_name():
    assert _value({"createdByName": "Kitty Cat"}, "createdBy", "user", {}) == "Kitty Cat"


# --- the switch and the endpoints ------------------------------------------------

def test_the_switch_injects_the_view_screen_and_edit_pop_up():
    page = "<html><head><script src='/shared/textsize.js'></script></head><body></body></html>"
    off = branding.render_page(page, Settings())
    on = branding.render_page(page, Settings(ui_pilot=True))
    assert "viewscreen.js" not in off
    assert all(x in on for x in ("/shared/viewscreen.js", "/shared/editform.js", "/shared/viewscreen.css",
                                 "/shared/dialog.js", "cbm-ui-pilot"))


class DraftStore:
    def __init__(self):
        self.rows = {}

    async def get_user_preference(self, user_id, key):
        return self.rows.get((user_id, key), (None,))[0]

    async def set_user_preference(self, user_id, key, value):
        self.rows[(user_id, key)] = (value, dt.datetime.now(dt.timezone.utc))

    async def list_user_preferences(self, user_id, prefix):
        return [(k, v[0], v[1]) for (u, k), v in self.rows.items() if u == user_id and k.startswith(prefix)]

    async def delete_user_preference(self, user_id, key):
        self.rows.pop((user_id, key), None)


def test_drafts_are_off_with_the_switch(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        _login(monkeypatch, c)
        assert c.get("/api/portal/drafts").status_code == 404


def test_a_draft_is_kept_listed_and_discarded_per_member(monkeypatch):
    app = _app(monkeypatch, UI_PILOT="true")
    with TestClient(app) as c:
        store = DraftStore()
        app.state.submission_store = store
        _login(monkeypatch, c)
        body = {"fields": {"phoneNumber": "(216) 555-0147"}, "name": "Riverside Bakery",
                "url": "/directory/companies/record/A1/"}
        assert c.put("/api/portal/drafts/companies/A1", json=body).status_code == 200
        assert c.post("/api/portal/drafts/companies/A1", json=body).status_code == 200  # sendBeacon
        listed = c.get("/api/portal/drafts").json()["drafts"]
        assert [(d["kind"], d["id"], d["name"]) for d in listed] == [("companies", "A1", "Riverside Bakery")]
        assert c.get("/api/portal/drafts/companies/A1").json()["draft"]["fields"] == body["fields"]
        assert c.delete("/api/portal/drafts/companies/A1").status_code == 200
        assert c.get("/api/portal/drafts").json()["drafts"] == []


def test_a_draft_names_only_a_plain_kind_and_id_and_has_a_size_limit(monkeypatch):
    app = _app(monkeypatch, UI_PILOT="true")
    with TestClient(app) as c:
        app.state.submission_store = DraftStore()
        _login(monkeypatch, c)
        assert c.put("/api/portal/drafts/../A1", json={}).status_code == 404
        assert c.put("/api/portal/drafts/companies/A%201", json={}).status_code == 404
        big = {"fields": {"description": "x" * 40000}}
        assert c.put("/api/portal/drafts/companies/A1", json=big).status_code == 400


def test_drafts_older_than_thirty_days_are_dropped(monkeypatch):
    app = _app(monkeypatch, UI_PILOT="true")
    with TestClient(app) as c:
        store = DraftStore()
        app.state.submission_store = store
        _login(monkeypatch, c)
        old = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=31)
        store.rows[("u1", "draft.companies.OLD")] = ({"fields": {"a": 1}, "name": "Old"}, old)
        assert c.get("/api/portal/drafts").json()["drafts"] == []
        assert ("u1", "draft.companies.OLD") not in store.rows


def test_the_edit_pop_up_keeps_drafts_out_of_the_record_and_never_parses_html():
    js = (ROOT / "frontend" / "shared" / "editform.js").read_text()
    assert "/api/portal/drafts/" in js and "sendBeacon" in js and "30 * 1000" in js
    assert "innerHTML" not in js
    view = (ROOT / "frontend" / "shared" / "viewscreen.js").read_text()
    assert "innerHTML" not in view and '"Not set"' in view


def test_edit_is_never_hidden_and_explains_itself_without_permission():
    view = (ROOT / "frontend" / "shared" / "viewscreen.js").read_text()
    assert "if (opts.onEdit) {" in view and "p.editable" in view
    assert "You do not have permission to edit" in view


# --- the Contact View screen (Doug approved 12-11-26) ------------------------------

def test_the_contact_screen_is_declared():
    from directory.views import CONTACT_VIEW
    assert VIEWS["contacts"] is CONTACT_VIEW and CONTACT_VIEW.person
    titles = [g.title for g in CONTACT_VIEW.groups]
    assert titles == ["How to reach them", "At the chapter", "Marketing", "Agreements",
                      "Personal", "Notes", "Record"]
    marks = {f.name: f.mark for f in CONTACT_VIEW.fields()}
    assert marks["emailAddress"] == ALWAYS and marks["phoneNumber"] == ALWAYS
    assert marks["cContactType"] == ALWAYS and marks["cPrimaryCompany"] == ALWAYS
    assert marks["cMarketingOptIn"] == ALWAYS and marks["agreements"] == ALWAYS
    assert marks["cBirthday"] == FILLED and marks["description"] == FILLED


def test_a_person_name_birthday_flag_and_link_read_as_designed():
    from directory.viewservice import _person_name
    rec = {"salutationName": "Mr.", "firstName": "Joseph", "lastName": "Mentor",
           "cSuffix": "Jr.", "cPreferredName": "Joe"}
    assert _person_name(rec) == "Mr. Joseph Mentor, Jr. (goes by Joe)"
    assert _person_name({"firstName": "Joe", "cPreferredName": "Joe", "lastName": "M"}) == "Joe M"
    assert _value({"cBirthday": "1970-03-09"}, "cBirthday", "birthday", {}) == "March 9"
    assert _value({"doNotCall": False}, "doNotCall", "flag", {}) is None
    assert _value({"doNotCall": True}, "doNotCall", "flag", {}) == "Yes"
    assert _value({"cPrimaryCompanyId": "a1", "cPrimaryCompanyName": "Acme"},
                  "cPrimaryCompany", "link", {}) == {"id": "a1", "name": "Acme"}
    assert _value({}, "cPrimaryCompany", "link", {}) is None


def test_the_contact_field_check_counts_the_agreement_boxes():
    from directory.views import CONTACT_VIEW
    fields = {"cTermsOfUseAccepted": {"type": "bool"}, "cPrivacyPolicyAccepted": {"type": "bool"},
              "cCodeOfConductAccepted": {"type": "bool"}, "brandNew": {"type": "varchar"}}
    assert unplaced(fields, CONTACT_VIEW) == ["brandNew (varchar)"]


def test_the_contact_edit_names_its_name_parts_and_skips_unstored_fields():
    src = (ROOT / "directory" / "viewservice.py").read_text()
    assert '"salutationName": "Salutation"' in src and '"firstName": "First name"' in src
    assert 'fdef.get("notStorable") or fdef.get("directUpdateDisabled")' in src


def test_company_fields_approved_12_11_26():
    titles = [g.title for g in COMPANY_VIEW.groups]
    assert titles == ["How to reach them", "Online", "The company", "As a client", "As a partner",
                      "As a funder", "Marketing", "About the company", "Record"]
    from directory.viewservice import _html_text
    assert _html_text("<p>One &amp; two</p><p>Three<br>Four</p>") == "One & two\nThree\nFour"
    assert _value({"cAnnualPledgeAmount": 5000, "cAnnualPledgeAmountCurrency": "USD"},
                  "cAnnualPledgeAmount", "money", {}) == {"amount": 5000, "currency": "USD"}
    # An address's parts and a currency's companions count as placed.
    fields = {"billingAddressCity": {"type": "varchar"}, "cAnnualPledgeAmountConverted": {"type": "currencyConverted"},
              "shippingAddressStreet": {"type": "text"}}
    assert unplaced(fields, COMPANY_VIEW) == []


def test_a_role_group_shows_only_on_a_company_of_that_type():
    only = {g.title: g.only_if for g in COMPANY_VIEW.groups}
    assert only["As a client"] == ("cCompanyType", "Client")
    assert only["As a partner"] == ("cCompanyType", "Partner")
    assert only["As a funder"] == ("cCompanyType", "Sponsor")
