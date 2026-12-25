"""Three field additions (Doug's rulings 12-13-26, 23:01 to 23:44).

F1  Go To Market Date on the client business profile (CClientProfile.goToMarketDate).
F2  The client's birthday: the Contact's own Birthday field (cBirthday), no new field.
F3  Client Preferences on the mentor profile (CMentorProfile.clientPreferences).

Each is offered only where the CRM's metadata holds its field. The CRM change
is ``crm-plans/field-additions.json``; ``field-additions-crm-handoff.md``.
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from directory import service as directory
from directory.config import MENTORS
from forms import info_request
from mentoradmin import views as mentor_views
from mentorprofile import service as profile
from sessions import details
from sessions.config import MENTOR, PARTNER, SPONSOR
from sessions.service import SessionError
from website import content as website

ROOT = Path(__file__).resolve().parents[1]
GTM = "goToMarketDate"
PREFS = "clientPreferences"


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


# --- a small CRM for the Details tab's save ---------------------------------------------------

CLIENT_PROFILE_META = {
    "name": {"type": "varchar"},
    "formationDate": {"type": "date"},
    "legalEntityType": {"type": "enum", "options": ["", "LLC", "Sole proprietor"]},
}
CONTACT_META = {
    "firstName": {"type": "varchar"}, "lastName": {"type": "varchar"},
    "emailAddress": {"type": "email"}, "phoneNumber": {"type": "phone"},
    "cBirthday": {"type": "date"}, "doNotCall": {"type": "bool"},
}


class Crm:
    """Reads return what is stored; an update stores all but ``refuses``, the
    fields a role's field rule drops with HTTP 200."""

    def __init__(self, meta, records=None, refuses=()):
        self.meta = meta
        self.records = records or {}
        self.refuses = set(refuses)
        self.updates: list[tuple[str, str, dict]] = []
        self.selects: list[str] = []

    async def metadata(self, key):
        return self.meta[key.split(".")[1]]

    async def get(self, entity, record_id, select=None):
        self.selects.append(select or "")
        return {"id": record_id, **self.records.get((entity, record_id), {})}

    async def update(self, entity, record_id, payload):
        self.updates.append((entity, record_id, dict(payload)))
        kept = {k: v for k, v in payload.items() if k not in self.refuses}
        self.records.setdefault((entity, record_id), {}).update(kept)
        return {"id": record_id}


def _with_gtm():
    return Crm({"CClientProfile": {**CLIENT_PROFILE_META, GTM: {"type": "date"}}})


# --- F1: Go To Market Date ----------------------------------------------------------------------

def test_f1_the_field_is_offered_only_where_the_crm_has_it():
    absent = details._field_spec(CLIENT_PROFILE_META, "CClientProfile")
    assert GTM not in {f["name"] for f in absent}
    assert GTM not in details._select_for(absent, CLIENT_PROFILE_META)      # never named in a select
    present = {f["name"]: f for f in details._field_spec(
        {**CLIENT_PROFILE_META, GTM: {"type": "date"}}, "CClientProfile")}
    f = present[GTM]
    assert f["label"] == "Go To Market Date" and f["type"] == "date" and f["editable"] is True
    assert f["help"] == "The first day the business offered its products in the market."
    assert "cannot be after today" in f["notAfterToday"]
    # No other date carries the rule.
    assert "notAfterToday" not in present["formationDate"]


def test_f1_a_crm_without_the_field_never_writes_it():
    crm = Crm({"CClientProfile": CLIENT_PROFILE_META})
    out = asyncio.run(details.save_details(crm, "CClientProfile", "cp1", {GTM: "2020-03-01"}))
    assert crm.updates == [] and out["saved"] == []


def test_f1_a_date_after_today_is_refused_before_any_write():
    crm = _with_gtm()
    late = (date.today() + timedelta(days=3)).isoformat()
    with pytest.raises(SessionError) as exc:
        asyncio.run(details.save_details(crm, "CClientProfile", "cp1",
                                         {GTM: late, "legalEntityType": "LLC"}))
    assert "cannot be after today" in str(exc.value) and "has not launched" in str(exc.value)
    assert crm.updates == []                     # nothing of the save was written


@pytest.mark.parametrize("value", [date.today().isoformat(), "2019-06-01", None])
def test_f1_today_a_past_date_and_no_date_are_saved(value):
    crm = _with_gtm()
    out = asyncio.run(details.save_details(crm, "CClientProfile", "cp1", {GTM: value}))
    assert crm.updates == [("CClientProfile", "cp1", {GTM: value})]
    assert out["saved"] == [GTM] and "warning" not in out


def test_f1_the_server_answers_400_in_plain_words(monkeypatch):
    user = {"userId": "u1", "userName": "joe", "name": "Joe Mentor", "isAdmin": False,
            "token": "t", "teams": ["Mentor Team"]}
    crm = _with_gtm()
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: user)
    monkeypatch.setattr("sessions.router.client_for", lambda settings, user: crm)
    late = (date.today() + timedelta(days=30)).isoformat()
    with TestClient(create_app([info_request.SPEC])) as c:
        r = c.put("/mentorsessions/api/details/CClientProfile/cp1", json={"changes": {GTM: late}})
        ok = c.put("/mentorsessions/api/details/CClientProfile/cp1", json={"changes": {GTM: "2021-05-05"}})
    assert r.status_code == 400 and "cannot be after today" in r.json()["detail"]
    assert ok.status_code == 200 and ok.json()["saved"] == [GTM]
    assert crm.updates == [("CClientProfile", "cp1", {GTM: "2021-05-05"})]


def test_f1_the_card_places_the_field_and_checks_it_on_the_click():
    js = (ROOT / "sessions/frontend/app.js").read_text()
    card = js[js.index("CClientProfile: { noExtras: true"):js.index("CPartnerProfile: { noExtras: true")]
    assert '{ name: "goToMarketDate", span: 4, label: "Go To Market Date" }' in card
    assert card.index('name: "formationDate"') < card.index('name: "goToMarketDate"') < card.index('name: "industrySector"')
    assert "function checkNotAfterToday(el)" in js and "data-not-after-today" in js
    save = js[js.index("async function savePanel("):js.index("function detailsReadField(")]
    assert save.index("checkNotAfterToday(el)") < save.index('api("/details/')     # refused before the request
    edit = js[js.index("function detailsEditField(f)"):js.index("function checkNotAfterToday(el)")]
    assert "f.help" in edit and "sxf__help" in edit
    css = (ROOT / "sessions/frontend/styles.css").read_text()
    assert ".sxf__help" in css and ".sxf__fielderr" in css
    # The public intake form never asks for it.
    for path in (ROOT / "forms/client_intake").rglob("*"):
        if path.is_file() and path.suffix in (".py", ".js", ".html"):
            assert GTM not in path.read_text(), path


# --- F2: a contact's birthday -------------------------------------------------------------------

def test_f2_the_contacts_own_birthday_field_is_in_the_spec_of_every_domain():
    # One Contact spec and one Contact form serve Client, Partner and Funder
    # Management: the three never differ here.
    spec = {f["name"]: f for f in details._field_spec(CONTACT_META, "Contact")}
    assert spec["cBirthday"] == {"name": "cBirthday", "label": "Birthday", "type": "date", "editable": True}
    assert "cBirthday" not in {f["name"] for f in details._field_spec(
        {k: v for k, v in CONTACT_META.items() if k != "cBirthday"}, "Contact")}
    for cfg in (MENTOR, PARTNER, SPONSOR):
        assert cfg.parent_contacts_link
    js = (ROOT / "sessions/frontend/app.js").read_text()
    form = js[js.index("    Contact: { noExtras: true"):js.index("var ACCOUNT_SYSTEM_FIELDS")]
    assert '{ name: "cBirthday", span: 4, label: "Birthday" }' in form
    assert "SLUG" not in form                                     # no domain gets a different form
    table = js[js.index("function contactsTable(items, isClient)"):js.index("function nameCell(")]
    assert 'f.name === "cBirthday"' in table and "birthdayText(vals.cBirthday)" in table
    assert "var showBirthday = isClient &&" in table              # never on the members' rows


def test_f2_a_member_on_the_cbm_contacts_card_has_no_birthday_to_edit():
    class C(Crm):
        async def list_related(self, entity, record_id, link, **kw):
            return {"list": []}

    crm = C({"Contact": CONTACT_META}, {
        ("CMentorProfile", "mp1"): {"name": "Joe Mentor", "contactRecordId": "c9"},
        ("Contact", "c9"): {"name": "Joe Mentor", "firstName": "Joe", "cBirthday": "1958-06-14"},
    })
    spec = details._field_spec(CONTACT_META, "Contact")
    rows = asyncio.run(details._cbm_contacts(
        MENTOR, crm, "e1", {"mentorProfileId": "mp1", "mentorProfileName": "Joe Mentor"},
        spec, CONTACT_META, {}, "u1"))
    section = rows[0]["contact"]
    assert "firstName" in {f["name"] for f in section["fields"]}
    assert "cBirthday" not in {f["name"] for f in section["fields"]}
    assert "cBirthday" not in section["values"]
    assert not any("cBirthday" in s for s in crm.selects)         # not even read


def test_f2_a_birthday_the_crm_dropped_is_named():
    # The Mentor Role's field rules can drop a Contact write with HTTP 200.
    crm = Crm({"Contact": CONTACT_META}, {("Contact", "c1"): {"cBirthday": None, "doNotCall": False}},
              refuses={"cBirthday"})
    out = asyncio.run(details.save_details(crm, "Contact", "c1",
                                           {"cBirthday": "1980-02-29", "doNotCall": True}))
    assert out["saved"] == ["doNotCall"]
    assert out["dropped"] == [{"name": "cBirthday", "label": "Birthday"}]
    assert out["warning"].startswith("The CRM did not keep Birthday.")
    assert "Everything else was saved." in out["warning"]


def test_f2_a_birthday_the_crm_kept_raises_no_warning():
    crm = Crm({"Contact": CONTACT_META}, {("Contact", "c1"): {"cBirthday": "1980-02-28"}})
    out = asyncio.run(details.save_details(crm, "Contact", "c1", {"cBirthday": "1980-02-29"}))
    assert out["saved"] == ["cBirthday"] and "dropped" not in out and "warning" not in out
    assert crm.records[("Contact", "c1")]["cBirthday"] == "1980-02-29"   # the year is kept as typed


def test_f2_a_value_the_crm_changed_itself_is_not_called_dropped():
    class Formula(Crm):
        async def update(self, entity, record_id, payload):
            await super().update(entity, record_id, payload)
            self.records[(entity, record_id)]["legalEntityType"] = "Sole proprietor"
            return {"id": record_id}

    crm = Formula({"CClientProfile": CLIENT_PROFILE_META},
                  {("CClientProfile", "cp1"): {"legalEntityType": ""}})
    out = asyncio.run(details.save_details(crm, "CClientProfile", "cp1", {"legalEntityType": "LLC"}))
    assert "dropped" not in out


def test_f2_a_failed_read_back_never_fails_the_save():
    class Blind(Crm):
        async def get(self, entity, record_id, select=None):
            raise EspoError("GET failed: HTTP 403")

    crm = Blind({"Contact": CONTACT_META})
    out = asyncio.run(details.save_details(crm, "Contact", "c1", {"cBirthday": "1980-02-29"}))
    assert out["saved"] == ["cBirthday"] and crm.updates


@pytest.mark.parametrize("slug,app_name", [("partnersessions", "Partner Management"),
                                           ("sponsorsessions", "Funder Management")])
def test_f2_partner_and_funder_saves_record_the_old_and_new_birthday(monkeypatch, slug, app_name):
    # The History rule (Q5.4) through the package's own logging. Client
    # Management records no Details save, by its standing ruling.
    class H(Crm):
        async def i18n(self, scope):
            return {scope: {"fields": {"cBirthday": "Birthday"}}}

    user = {"userId": "u1", "userName": "pat", "name": "Pat Staff", "isAdmin": True, "token": "t", "teams": []}
    logged = []

    async def fake(*a, **kw):
        logged.append(kw)
        return True
    monkeypatch.setattr("sessions.router.action_log.log_action", fake)
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: user)
    kept = H({"Contact": CONTACT_META}, {("Contact", "c1"): {"cBirthday": "1980-02-28"}})
    monkeypatch.setattr("sessions.router.client_for", lambda settings, u: kept)
    with TestClient(create_app([info_request.SPEC])) as c:
        r = c.put(f"/{slug}/api/details/Contact/c1", json={"changes": {"cBirthday": "1980-02-29"}})
    assert r.status_code == 200
    [kw] = logged
    assert kw["details"] == {"fields": {"cBirthday": {"from": "1980-02-28", "to": "1980-02-29"}}}
    assert kw["app"] == app_name and kw["summary"] == "Saved Birthday."
    # A write the CRM dropped is not recorded as a change.
    logged.clear()
    refused = H({"Contact": CONTACT_META}, {("Contact", "c2"): {"cBirthday": None}}, refuses={"cBirthday"})
    monkeypatch.setattr("sessions.router.client_for", lambda settings, u: refused)
    with TestClient(create_app([info_request.SPEC])) as c:
        r = c.put(f"/{slug}/api/details/Contact/c2", json={"changes": {"cBirthday": "1980-02-29"}})
    assert r.status_code == 200 and r.json()["dropped"] == [{"name": "cBirthday", "label": "Birthday"}]
    assert logged == []


def test_f2_the_page_names_the_dropped_field_instead_of_saying_saved():
    js = (ROOT / "sessions/frontend/app.js").read_text()
    save = js[js.index("async function savePanel("):js.index("function detailsReadField(")]
    assert 'if (saved && saved.warning) notice("detailsNotice", saved.warning, "warn");' in save


# --- F3: Client Preferences ---------------------------------------------------------------------

class ProfileCrm:
    def __init__(self, has_field, mentor_type="Mentor"):
        self.meta = {PREFS: {"type": "text"}} if has_field else {}
        self.record = {"id": "m1", "name": "Joe Mentor", "mentorTitle": "Retail", "mentorType": mentor_type,
                       "contactRecordId": None, PREFS: "Retail and food.\nNo franchises."}
        self.gets, self.updates = [], []

    async def list(self, entity, **kw):
        rows = [{"id": "m1", "assignedUserId": "u1", "mentorStatus": "Active"}]
        return {"list": rows[kw.get("offset", 0):], "total": 1}

    async def get(self, entity, record_id, select=None):
        self.gets.append(select or "")
        return dict(self.record)

    async def update(self, entity, record_id, payload):
        self.updates.append(dict(payload))
        self.record.update(payload)
        return {"id": record_id}

    async def metadata(self, key):
        return self.meta


def _field():
    return next(f for f in profile.PROFILE_FIELDS if f["name"] == PREFS)


def test_f3_the_field_is_plain_text_in_mentoring_preferences_with_its_own_line():
    f = _field()
    assert f["type"] == "text" and f["label"] == "Client Preferences"
    assert f["group"] == "Mentoring preferences" and f["group"] in profile.MENTORING_GROUPS
    assert f["note"].startswith("Only the Client Administration team reads this")
    assert "never shown on the website or to other members" in f["note"]
    assert "seen" not in f                       # fellow members never see it
    assert PREFS in profile.FEATURE_GATED_FIELDS
    assert PREFS not in profile.INLINE_IMAGE_FIELDS
    js = (ROOT / "mentorprofile/frontend/app.js").read_text()
    assert "var words = f.seen || f.note;" in js


def test_f3_only_a_mentor_is_shown_it_and_may_save_it():
    assert PREFS in {f["name"] for f in profile.fields_for(profile.KIND_MENTOR)}
    assert PREFS not in {f["name"] for f in profile.fields_for(profile.KIND_MEMBER)}
    assert PREFS not in {f["name"] for f in profile.fields_for(profile.KIND_SIGNIN)}
    member = ProfileCrm(True, mentor_type="Member")
    out = asyncio.run(profile.get_own_profile(member, "u1"))
    assert out["kind"] == profile.KIND_MEMBER and PREFS not in out["record"]
    asyncio.run(profile.update_own_profile(member, "u1", {PREFS: "smuggled"}))
    assert member.updates == []


def test_f3_absent_from_the_crm_it_is_never_offered_selected_or_written():
    crm = ProfileCrm(False)
    spec = asyncio.run(profile.field_spec_live(crm, profile.fields_for(profile.KIND_MENTOR)))
    assert PREFS not in {f["name"] for f in spec}
    asyncio.run(profile.get_own_profile(crm, "u1"))
    assert not any(PREFS in s for s in crm.gets)
    asyncio.run(profile.update_own_profile(crm, "u1", {PREFS: "Retail", "mentorTitle": "X"}))
    assert crm.updates == [{"mentorTitle": "X"}]


def test_f3_present_in_the_crm_the_mentor_reads_and_saves_it_as_typed():
    crm = ProfileCrm(True)
    spec = asyncio.run(profile.field_spec_live(crm, profile.fields_for(profile.KIND_MENTOR)))
    assert PREFS in {f["name"] for f in spec}
    out = asyncio.run(profile.get_own_profile(crm, "u1"))
    assert out["record"][PREFS] == "Retail and food.\nNo franchises."
    typed = "Start-ups.\n\nNot restaurants."
    asyncio.run(profile.update_own_profile(crm, "u1", {PREFS: typed}))
    assert crm.updates == [{PREFS: typed}]


def test_f3_never_on_the_website_its_preview_or_the_members_profile_page():
    assert PREFS not in website._MENTOR_SELECT
    assert PREFS not in directory._MENTOR_PROFILE_SELECT.split(",")
    secret = "PREFERS-ONLY-RETAIL-CLIENTS"
    rec = {"id": "m1", "name": "Joe Mentor", "mentorTitle": "Retail", "aboutMentor": "<p>About Joe.</p>",
           "areaOfExpertise": ["Sales"], PREFS: secret}
    mentor = website.mentor_record(rec, {"firstName": "Joe", "lastName": "Mentor"}, has_summary=True)
    assert secret not in json.dumps(mentor)
    assert secret not in website.profile_html(mentor, "")               # My Profile's preview draws this
    assert secret not in website.mentor_card("", mentor)
    assert secret not in json.dumps(website.page_mentors("", [mentor]))
    assert website.search([mentor], "retail-clients") == []


def _directory_crm(on_layouts: bool):
    from tests.test_directory import FakeClient

    extra_list = [{"name": PREFS}] if on_layouts else []
    extra_detail = [[{"name": PREFS}]] if on_layouts else []
    return FakeClient(
        layouts={("CMentorProfile", "list"): [{"name": "name", "link": True}, {"name": "mentorStatus"}] + extra_list,
                 ("CMentorProfile", "detail"): [{"customLabel": "Overview",
                                                 "rows": [[{"name": "name"}, {"name": "mentorStatus"}]] + extra_detail}]},
        i18n={"CMentorProfile": {"fields": {PREFS: "Client Preferences"}}},
        fields={"CMentorProfile": {"name": {"type": "varchar"}, "mentorStatus": {"type": "enum", "options": ["Active"]},
                                   "mentorTitle": {"type": "varchar"}, PREFS: {"type": "text"}}},
        records={"CMentorProfile": [{"id": "m1", "name": "Joe Mentor", "mentorStatus": "Active",
                                     "mentorTitle": "Retail", PREFS: "Only retail.\nNo franchises.",
                                     "assignedUsersIds": ["u1"]}]},
        acl={"CMentorProfile": {"edit": "all"}},
    )


@pytest.mark.parametrize("on_layouts", [True, False])
def test_f3_the_directory_never_lists_draws_or_searches_it(on_layouts):
    crm = _directory_crm(on_layouts)
    cols = asyncio.run(directory.columns(crm, MENTORS))
    assert PREFS not in [c["key"] for c in cols]
    page = asyncio.run(directory.list_records(crm, MENTORS))
    assert all(PREFS not in row for row in page["rows"])
    # The grid's whole-record search never matches on it.
    assert asyncio.run(directory.list_records(crm, MENTORS, q="franchises"))["rows"] == []
    assert asyncio.run(directory.list_records(crm, MENTORS, q="franchises", words=True))["rows"] == []
    assert len(asyncio.run(directory.list_records(crm, MENTORS, q="Retail"))["rows"]) == 1
    detail = asyncio.run(directory.detail(crm, MENTORS, "m1", user_id="u1"))
    assert "franchises" not in json.dumps(detail)
    assert PREFS not in [f["key"] for p in detail["panels"] for f in p["fields"]]


@pytest.mark.parametrize("on_layouts", [True, False])
def test_f3_client_administrations_mentor_pop_up_shows_it(on_layouts):
    crm = _directory_crm(on_layouts)
    detail = asyncio.run(directory.detail(crm, MENTORS, "m1", user_id="u1",
                                          include_unplaced=True, staff=True))
    field = next(f for p in detail["panels"] for f in p["fields"] if f["key"] == PREFS)
    assert field["value"] == "Only retail.\nNo franchises."         # the line break kept
    assert field["type"] == "longtext" and field["label"] == "Client Preferences"
    assert field["editable"] is False
    src = (ROOT / "assignments/service.py").read_text()
    assert "include_unplaced=True, staff=True" in src
    js = (ROOT / "frontend/shared/detail-render.js").read_text()
    assert 'if (type === "longtext") { node.style.whiteSpace = "pre-wrap";' in js


def test_f3_no_other_caller_asks_for_the_staff_fields():
    for path in ROOT.glob("*/*.py"):
        if path.parts[-2] in ("tests", "assignments"):
            continue
        assert ", staff=True" not in path.read_text(), path           # as an argument of a call


def test_f3_the_mentors_view_screen_shows_it_to_staff_where_the_crm_has_it():
    from tests.test_mentor_view import FDEFS, _rec

    text = "Retail and food.\nNo franchises."
    with_field = mentor_views.build_view(_rec(**{PREFS: text}), {**FDEFS, PREFS: {"type": "text"}}, "m1")
    items = {i["name"]: i for g in with_field["groups"] for i in g["items"]}
    assert items[PREFS]["value"] == text and items[PREFS]["kind"] == "longtext"
    assert items[PREFS]["label"] == "Client preference notes"
    group = next(g for g in with_field["groups"] if any(i["name"] == PREFS for i in g["items"]))
    assert group["title"] == "Client Preferences"
    without = mentor_views.build_view(_rec(**{PREFS: text}), FDEFS, "m1")
    assert PREFS not in {i["name"] for g in without["groups"] for i in g["items"]}
    # Empty, it says so: staff look for it here (Doug, 12-25-26, #173).
    empty = mentor_views.build_view(_rec(), {**FDEFS, PREFS: {"type": "text"}}, "m1")
    assert {i["name"]: i for g in empty["groups"] for i in g["items"]}[PREFS]["value"] is None
    assert PREFS in mentor_views.extra_select({PREFS: {"type": "text"}})
    assert PREFS not in mentor_views.extra_select({})
    assert PREFS in mentor_views.MENTOR_VIEW.names()                  # scripts/check_view_fields.py
    css = (ROOT / "frontend/shared/viewscreen.css").read_text()
    assert ".cbm-view__v--long" in css and "white-space: pre-wrap" in css


def test_f3_client_administrations_roster_has_no_column_for_it():
    from assignments import service as assign

    assert PREFS not in assign._MENTOR_SELECT
    assert PREFS not in (ROOT / "assignments/frontend/app.js").read_text()


# --- the CRM change: crm-plans/field-additions.json ---------------------------------------------

def _applier():
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("apply_crm_plan_field_additions", ROOT / "scripts/apply_crm_plan.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _plan():
    return json.loads((ROOT / "crm-plans/field-additions.json").read_text())


class _Resp:
    def __init__(self, status, body=None):
        self.status_code = status
        self.content = b"" if body is None else json.dumps(body).encode()
        self.text = self.content.decode()

    def json(self):
        return json.loads(self.content)


class PlanCrm:
    """A CRM with the two custom entities; a field exists once it is created."""

    _base = "https://crm.example/api/v1"

    def __init__(self):
        self.fields: dict[tuple[str, str], dict] = {}
        self.writes: list[tuple[str, str, dict]] = []

    async def _request(self, method, url, op="", params=None, json_body=None):
        if method != "GET":
            self.writes.append((method, url, json_body or {}))
            if "/Admin/fieldManager/" in url:
                entity = url.rsplit("/", 1)[1]
                self.fields[(entity, json_body["name"])] = dict(json_body)
            return _Resp(200, {})
        key = (params or {}).get("key", "")
        if key.startswith("scopes."):
            entity = key[len("scopes."):]
            return _Resp(200, {"isCustom": True, "entity": True}
                         if entity in ("CClientProfile", "CMentorProfile") else None)
        if key.startswith("entityDefs."):
            parts = key.split(".")
            have = {n: d for (e, n), d in self.fields.items() if e == parts[1]}
            return _Resp(200, have if len(parts) == 3 else have.get(parts[3]))
        if "/Admin/fieldManager/" in url:
            entity, name = url.rsplit("/", 2)[1:]
            return _Resp(200, self.fields[(entity, name)]) if (entity, name) in self.fields else _Resp(404)
        return _Resp(200)


def test_plan_adds_exactly_the_two_fields_named_as_typed_and_never_read_only():
    plan = _plan()
    assert [(f["entity"], f["name"], f["type"], f["label"]) for f in plan["fields"]] == [
        ("CClientProfile", GTM, "date", "Go To Market Date"),
        ("CMentorProfile", PREFS, "text", "Client Preferences"),
    ]
    assert not [f for f in plan["fields"] if f.get("readOnly") or f.get("required")]
    assert set(plan) == {"name", "description", "fields"}             # additive: no entity, link or option
    # The birthday needs no change: the Contact's own field is used.
    assert "cBirthday" not in json.dumps(plan["fields"])


def test_plan_dry_run_changes_nothing_and_names_the_stored_fields():
    applier, crm = _applier(), PlanCrm()
    app = applier.Applier(crm, _plan(), apply=False)
    asyncio.run(app.run())
    assert not app.failed and crm.writes == []
    assert app.actions == ["create field CClientProfile.goToMarketDate (date)",
                           "create field CMentorProfile.clientPreferences (text)"]


def test_plan_applies_then_a_second_run_changes_nothing():
    applier, crm = _applier(), PlanCrm()
    first = applier.Applier(crm, _plan(), apply=True)
    asyncio.run(first.run())
    assert not first.failed
    made = [(u.rsplit("/", 1)[1], b["name"], b["type"]) for m, u, b in crm.writes if "/Admin/fieldManager/" in u]
    assert made == [("CClientProfile", GTM, "date"), ("CMentorProfile", PREFS, "text")]
    assert not any(b.get("readOnly") for _m, _u, b in crm.writes)
    assert "verified field CClientProfile.goToMarketDate" in first.actions
    assert "verified field CMentorProfile.clientPreferences" in first.actions
    before = len([w for w in crm.writes if "/Admin/fieldManager/" in w[1]])
    again = applier.Applier(crm, _plan(), apply=True)
    asyncio.run(again.run())
    assert not again.failed
    assert len([w for w in crm.writes if "/Admin/fieldManager/" in w[1]]) == before   # idempotent
    assert again.skipped == ["field CClientProfile.goToMarketDate exists",
                             "field CMentorProfile.clientPreferences exists"]
    dry = applier.Applier(crm, _plan(), apply=False)
    asyncio.run(dry.run())
    assert dry.actions == []


def test_the_handoff_names_the_plan_and_both_dry_run_first_commands():
    text = (ROOT / "field-additions-crm-handoff.md").read_text()
    for line in ("scripts/apply_plan.sh bma crm-plans/field-additions.json",
                 "scripts/apply_plan.sh bma crm-plans/field-additions.json <fingerprint>",
                 "scripts/apply_plan.sh test crm-plans/field-additions.json",
                 "scripts/apply_plan.sh test crm-plans/field-additions.json <fingerprint>"):
        assert line in text, line
    assert "Sunday 17:00 UTC" in text and "Read-only" in text
