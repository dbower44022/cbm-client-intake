"""A record's contacts have a history (#136, task 5;
``prds/136-contact-details-plan.md``, rulings CD10, CD11, CD12).

Behind ``CONTACT_DETAILS`` and the ``CContactDetail`` record type. The
contacts of a partner, funder or client engagement are listed as active and,
apart, former, each former contact with their dates. Remove is End on this
record, which never unrelates; a former contact can be made active again;
ending a company on a contact asks about that company's records. A former
contact is not offered by the composer, not invited to a session and not
sent a survey. Everything runs against the in-memory CRM of
``scripts/dev/contact_details_crm.py``: no live system is touched.
"""
from __future__ import annotations

import asyncio
import re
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
from core.espo import EspoError  # noqa: E402
from forms import info_request  # noqa: E402
from sessions import details, gcal, service  # noqa: E402
from sessions.config import DOMAINS, MENTOR, PARTNER, SPONSOR  # noqa: E402

TODAY = "2026-12-15"
SLUGS = ("mentorsessions", "partnersessions", "sponsorsessions")
CFG = {"mentorsessions": MENTOR, "partnersessions": PARTNER, "sponsorsessions": SPONSOR}
PIECE = (ROOT / "frontend/shared/contact-details.js").read_text()
APP_JS = (ROOT / "sessions/frontend/app.js").read_text()

MEMBER = {"userId": "u-joe", "userName": "joe", "name": "Joe Mentor", "isAdmin": False, "token": "tok",
          "teams": ["Mentor Team", "Partner Management Team", "Sponsor Management Team"], "roles": []}
ADMIN = {**MEMBER, "userId": "u-avery", "userName": "avery", "name": "Avery Admin", "isAdmin": True, "teams": []}

#: The record of each application in the seeded CRM, and its company field.
RECORD = {"CEngagement": "e1", "CPartnerProfile": "p1", "CSponsorProfile": "s1"}
COMPANY_FIELD = {"CEngagement": "clientOrganizationId", "CPartnerProfile": "partnerCompanyId",
                 "CSponsorProfile": "sponsorCompanyId"}
PRIMARY_FIELD = {"CEngagement": "primaryEngagementContactId", "CPartnerProfile": "primaryPartnercontactId",
                 "CSponsorProfile": "sponsorContactId"}


class Crm(cdcrm.Crm):
    """The engine's in-memory CRM, with what the three applications' own
    reads need, and the member's rights (``edit`` per record type)."""

    def __init__(self) -> None:
        super().__init__()
        self.edit: dict[str, str] = {}          # record type -> the member's edit level
        self.user_teams: list[str] = []

    async def app_user(self):
        return {"user": {"id": "u-joe", "teamsIds": self.user_teams},
                "acl": {"table": {e: {"read": "all", "edit": level} for e, level in self.edit.items()}}}

    async def metadata(self, key):
        parts = key.split(".")
        if len(parts) == 3 and parts[2] == "fields" and parts[1] != cdcrm.ENTITY:
            return {"name": {"type": "varchar"}, "firstName": {"type": "varchar"},
                    "emailAddress": {"type": "email"}, "phoneNumber": {"type": "phone"},
                    "assignedUsers": {"type": "linkMultiple"}, "teams": {"type": "linkMultiple"}}
        return await super().metadata(key)

    async def list_related(self, entity, record_id, link, *, select=None, max_size=200):
        if "ontact" not in link:
            return {"total": 0, "list": []}
        return await super().list_related(entity, record_id, link, select=select, max_size=max_size)

    async def relate(self, entity, record_id, link, related_id):
        self.calls.append(("relate", entity, record_id, link, related_id))
        if related_id not in self.links.setdefault((entity, record_id, link), []):
            self.links[(entity, record_id, link)].append(related_id)

    async def unrelate(self, entity, record_id, link, related_id):
        self.calls.append(("unrelate", entity, record_id, link, related_id))
        key = (entity, record_id, link)
        self.links[key] = [i for i in self.links.get(key, []) if i != related_id]

    def writes(self, entity=None):
        return [c for c in self.calls if c[0] in ("create", "update", "delete", "relate", "unrelate")
                and (entity is None or c[1] == entity)]

    def record_entries(self, contact_id, entity, record_id):
        link = cd.RECORD_LINKS[entity][0]
        return sorted(self.entries(kind=cd.KIND_RECORD, contactId=contact_id, **{link + "Id": record_id}),
                      key=lambda r: r["createdAt"])


def _on_record(crm, contact_id, entity, record_id, *, start, end=None, link=True):
    name, contacts = cd.RECORD_LINKS[entity]
    if link and contact_id not in crm.links.get((entity, record_id, contacts), []):
        crm.link(entity, record_id, contacts, contact_id)
    crm._names(crm.put(cdcrm.ENTITY, {"kind": cd.KIND_RECORD, "contactId": contact_id, name + "Id": record_id,
                                      "isPrimary": False, "startDate": start, "endDate": end}))


def seeded() -> Crm:
    """One record in each application, all of the company Riverside Bakery:
    Rosa Rivera (the primary contact) and Luis Rivera are active contacts,
    Dana Whitfield is a former one. Rosa is also an active contact of a
    second partner of the bakery, and of a partner of another company."""
    crm = Crm()
    crm.put("Account", {"id": "bake", "name": "Riverside Bakery LLC"})
    crm.put("Account", {"id": "chamber", "name": "Lakewood Chamber"})
    crm.put("Contact", cdcrm.contact(
        "Rosa Rivera", id="rosa", firstName="Rosa", lastName="Rivera", emails=("rosa@bakery.example",),
        phones=(("+12165550112", "Mobile"),),
        companies=(("bake", "Owner", False), ("chamber", "Board member", False)), primary_company="bake"))
    crm.put("Contact", cdcrm.contact("Luis Rivera", id="luis", firstName="Luis", lastName="Rivera",
                                     emails=("luis@bakery.example",)))
    crm.put("Contact", cdcrm.contact("Dana Whitfield", id="dana", firstName="Dana", lastName="Whitfield",
                                     emails=("dana@bakery.example",)))
    crm._names(crm.put(cdcrm.ENTITY, {"id": "co-bake", "kind": cd.KIND_COMPANY, "contactId": "rosa",
                                      "companyId": "bake", "title": "Owner", "isPrimary": True,
                                      "startDate": "2018-01-08"}))
    crm._names(crm.put(cdcrm.ENTITY, {"id": "co-chamber", "kind": cd.KIND_COMPANY, "contactId": "rosa",
                                      "companyId": "chamber", "title": "Board member", "isPrimary": False,
                                      "startDate": "2025-03-01"}))
    for entity, record_id in RECORD.items():
        crm.put(entity, {"id": record_id, "name": "Riverside Bakery", COMPANY_FIELD[entity]: "bake",
                         PRIMARY_FIELD[entity]: "rosa", PRIMARY_FIELD[entity][:-2] + "Name": "Rosa Rivera",
                         "assignedUsersIds": ["u-joe"], "teamsIds": ["t-mentors"]})
        _on_record(crm, "rosa", entity, record_id, start="2025-03-01")
        _on_record(crm, "luis", entity, record_id, start="2026-08-20")
        _on_record(crm, "dana", entity, record_id, start="2023-02-01", end="2025-06-30")
    crm.put("CPartnerProfile", {"id": "p2", "name": "Bakery Apprentices", "partnerCompanyId": "bake",
                                "assignedUsersIds": ["u-lee"], "teamsIds": ["t-other"]})
    _on_record(crm, "rosa", "CPartnerProfile", "p2", start="2025-09-01")
    crm.put("CPartnerProfile", {"id": "p3", "name": "Lakewood Chamber", "partnerCompanyId": "chamber",
                                "assignedUsersIds": ["u-joe"], "teamsIds": ["t-mentors"]})
    _on_record(crm, "rosa", "CPartnerProfile", "p3", start="2025-03-01")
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


def run(coro):
    return asyncio.run(coro)


def _switch(monkeypatch, crm, on=True):
    if on:
        monkeypatch.setenv("CONTACT_DETAILS", "true")
    else:
        monkeypatch.delenv("CONTACT_DETAILS", raising=False)
    get_settings.cache_clear()
    monkeypatch.setattr(details, "detail_system", lambda: crm)
    monkeypatch.setattr(cd, "system_client", lambda settings=None: crm)


@pytest.fixture
def world(monkeypatch):
    """The application over the in-memory CRM, the switch on, signed in as an
    ordinary member; ``world.logged`` holds what the routes recorded."""
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")

    class World:
        pass

    w = World()
    w.crm, w.user, w.logged = seeded(), MEMBER, []
    _switch(monkeypatch, w.crm)
    monkeypatch.setattr(details, "detail_system", lambda: w.crm)
    monkeypatch.setattr(cd, "system_client", lambda settings=None: w.crm)
    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: w.user)
    monkeypatch.setattr("sessions.router.client_for", lambda settings, u: w.crm)
    monkeypatch.setattr("core.espo.DryRunEspoClient", lambda *a, **kw: w.crm)

    async def log_action(**kw):
        w.logged.append(kw)
        return True

    monkeypatch.setattr(action_log, "log_action", log_action)
    with TestClient(create_app([info_request.SPEC])) as client:
        w.http = client
        yield w


def _base(slug):
    cfg = CFG[slug]
    return cfg, RECORD[cfg.parent_entity], f"/{slug}/api/records/{RECORD[cfg.parent_entity]}/contacts"


def _linked(crm, cfg):
    return list(crm.links[(cfg.parent_entity, RECORD[cfg.parent_entity], cfg.parent_contacts_link)])


def _names(rows):
    return [r["name"] for r in rows]


# --- the engine: the dates a member sets on a record contact (CD12) --------------------------

class On:
    contact_details = True


def test_the_engine_ends_and_starts_on_the_date_given_and_today_when_none():
    crm = seeded()
    done = run(cd.end_on_record(crm, "CPartnerProfile", "p1", "luis", end_date="2026-11-30",
                                member_dates=True, settings=On()))
    assert done["endDate"] == "2026-11-30"
    assert done["fields"] == {"Contact on this record": {"from": "Active", "to": "Former, ended 2026-11-30"},
                              "End date": {"from": None, "to": "2026-11-30"}}
    assert crm.record_entries("luis", "CPartnerProfile", "p1")[0]["endDate"] == "2026-11-30"
    again = run(cd.start_on_record(crm, "CPartnerProfile", "p1", "luis", settings=On()))
    assert again["startDate"] == TODAY and "Start date" not in again["fields"]       # today, not member-set
    rows = crm.record_entries("luis", "CPartnerProfile", "p1")
    assert [(r["startDate"], r.get("endDate")) for r in rows] == [("2026-08-20", "2026-11-30"), (TODAY, None)]


@pytest.mark.parametrize("date, words, field", [
    ("2026-08-01", cd.END_BEFORE_START, "endDate"),          # luis started 2026-08-20
    # CD13: an end date after today is no longer refused here (a planned end).
    ("12/09/2026", cd.DATE_INCOMPLETE, "endDate"),
])
def test_the_engine_refuses_an_end_date_that_cannot_be_and_writes_nothing(date, words, field):
    crm = seeded()
    with pytest.raises(cd.ContactDetailDateError) as refused:
        run(cd.end_on_record(crm, "CEngagement", "e1", "luis", end_date=date, member_dates=True, settings=On()))
    assert (str(refused.value), refused.value.field) == (words, field)
    assert not crm.writes()


@pytest.mark.parametrize("date, words", [
    ("2025-01-01", cd.START_BEFORE_LAST_END),               # dana last ended 2025-06-30
    ("2027-01-01", cd.START_AFTER_TODAY),
])
def test_the_engine_refuses_a_start_date_that_cannot_be_and_writes_nothing(date, words):
    crm = seeded()
    with pytest.raises(cd.ContactDetailDateError) as refused:
        run(cd.start_on_record(crm, "CSponsorProfile", "s1", "dana", start_date=date, member_dates=True,
                               settings=On()))
    assert (str(refused.value), refused.value.field) == (words, "startDate")
    assert not crm.writes()


def test_the_engine_names_a_records_former_contacts_and_a_contacts_records():
    crm = seeded()
    assert run(cd.former_on_record("CEngagement", "e1", system=crm, settings=On())) == {"dana"}
    standings = run(cd.record_standings(crm, "CEngagement", "e1", settings=On()))
    assert {k: v["active"] for k, v in standings.items()} == {"rosa": True, "luis": True, "dana": False}
    records = run(cd.contact_records(crm, "rosa", settings=On()))
    assert sorted((r["recordType"], r["recordId"]) for r in records) == [
        ("CEngagement", "e1"), ("CPartnerProfile", "p1"), ("CPartnerProfile", "p2"),
        ("CPartnerProfile", "p3"), ("CSponsorProfile", "s1")]
    assert run(cd.contact_records(crm, "dana", settings=On())) == []          # former everywhere


def test_the_engines_new_readers_answer_nobody_with_the_switch_off_or_on_a_failure(caplog):
    crm = seeded()

    class Off:
        contact_details = False

    assert run(cd.former_on_record("CEngagement", "e1", system=crm, settings=Off())) == set()
    assert run(cd.record_standings(crm, "CEngagement", "e1", settings=Off())) is None
    assert run(cd.contact_records(crm, "rosa", settings=Off())) == []
    assert not crm.calls                                                     # nothing was read
    crm.fail.add(("list", cd.ENTITY))
    with caplog.at_level("WARNING"):
        assert run(cd.former_on_record("CEngagement", "e1", system=crm, settings=On())) == set()
    assert "treating every contact as active" in caplog.text


# --- the Contacts table: active, and former apart with their dates ---------------------------

@pytest.mark.parametrize("cfg", [MENTOR, PARTNER, SPONSOR], ids=lambda c: c.slug)
def test_the_table_gets_active_contacts_and_former_contacts_apart_with_their_dates(monkeypatch, cfg):
    crm = seeded()
    _switch(monkeypatch, crm)
    view = run(details.build_details(cfg, crm, RECORD[cfg.parent_entity], "u-joe"))
    assert view["recordContacts"] is True and view["today"] == TODAY
    assert _names(view["contacts"]) == ["Rosa Rivera", "Luis Rivera"]
    assert [(c["name"], c["recordStartDate"]) for c in view["contacts"]] == [
        ("Rosa Rivera", "2025-03-01"), ("Luis Rivera", "2026-08-20")]
    assert [(c["name"], c["recordStartDate"], c["recordEndDate"]) for c in view["formerContacts"]] == [
        ("Dana Whitfield", "2023-02-01", "2025-06-30")]


@pytest.mark.parametrize("cfg", [MENTOR, PARTNER, SPONSOR], ids=lambda c: c.slug)
def test_switch_off_the_table_is_todays_and_every_linked_contact_is_a_contact(monkeypatch, cfg):
    crm = seeded()
    _switch(monkeypatch, crm, on=False)
    view = run(details.build_details(cfg, crm, RECORD[cfg.parent_entity], "u-joe"))
    assert "recordContacts" not in view and "formerContacts" not in view
    assert _names(view["contacts"]) == ["Rosa Rivera", "Luis Rivera", "Dana Whitfield"]
    assert not [c for c in crm.calls if cd.ENTITY in str(c[1:2])]                # Contact Detail never asked


def test_on_a_crm_without_the_record_type_the_table_is_todays(monkeypatch):
    crm = seeded()
    crm.record_type = False
    _switch(monkeypatch, crm)
    view = run(details.build_details(PARTNER, crm, "p1", "u-joe"))
    assert "formerContacts" not in view and len(view["contacts"]) == 3


def test_entries_that_cannot_be_read_do_not_take_the_page_down(monkeypatch, caplog):
    crm = seeded()
    _switch(monkeypatch, crm)
    crm.fail.add(("list", cd.ENTITY))
    with caplog.at_level("WARNING"):
        rows = run(service.record_contacts(PARTNER, crm, "p1"))
    assert _names(rows) == ["Rosa Rivera", "Luis Rivera", "Dana Whitfield"]       # as before the engine
    assert "reading the record's own contacts" in caplog.text
    crm.fail.add(("list_related", "CPartnerProfile"))                             # the member's own read
    with pytest.raises(EspoError):
        run(service.record_contacts(PARTNER, crm, "p1"))


# --- End on this record never unrelates ------------------------------------------------------

@pytest.mark.parametrize("slug", SLUGS)
def test_end_on_a_record_never_unrelates(world, slug):
    cfg, record_id, base = _base(slug)
    before = _linked(world.crm, cfg)
    r = world.http.post(f"{base}/luis/end", json={})
    assert r.status_code == 200, r.text
    assert r.json()["endDate"] == TODAY
    assert _linked(world.crm, cfg) == before                                     # still linked
    assert not [c for c in world.crm.calls if c[0] == "unrelate"]
    assert world.crm.record_entries("luis", cfg.parent_entity, record_id)[0]["endDate"] == TODAY
    view = world.http.get(f"/{slug}/api/details/{record_id}").json()
    assert _names(view["contacts"]) == ["Rosa Rivera"]
    assert [(c["name"], c["recordEndDate"]) for c in view["formerContacts"]] == [
        ("Luis Rivera", TODAY), ("Dana Whitfield", "2025-06-30")]                # latest ended first
    # Recorded at the router, on the record, with old and new values.
    assert len(world.logged) == 1
    row = world.logged[0]
    assert (row["app"], row["action"], row["parent_type"], row["parent_id"]) == (
        cfg.title, "Record Contact Ended", cfg.parent_entity, record_id)
    assert row["details"]["fields"] == {
        "Contact on this record": {"from": "Active", "to": f"Former, ended {TODAY}"}}
    assert row["summary"] == f"Luis Rivera became a former contact, ended {TODAY}."
    assert row["actor_name"] == "Joe Mentor"


@pytest.mark.parametrize("slug", SLUGS)
def test_remove_is_end_on_this_record_where_the_switch_is_on(world, slug):
    """The old Remove route no longer unlinks anybody."""
    cfg, record_id, base = _base(slug)
    before = _linked(world.crm, cfg)
    r = world.http.delete(f"{base}/luis")
    assert r.status_code == 200, r.text
    assert _linked(world.crm, cfg) == before and not [c for c in world.crm.calls if c[0] == "unrelate"]
    assert world.crm.record_entries("luis", cfg.parent_entity, record_id)[0]["endDate"] == TODAY
    assert world.logged[0]["action"] == "Record Contact Ended"


@pytest.mark.parametrize("slug", SLUGS)
def test_switch_off_remove_unlinks_as_today_and_the_new_routes_refuse_in_words(world, monkeypatch, slug):
    cfg, record_id, base = _base(slug)
    _switch(monkeypatch, world.crm, on=False)
    refused = world.http.post(f"{base}/luis/end", json={})
    assert refused.status_code == 409
    assert refused.json()["detail"] == "Contact details with a history are not switched on here."
    assert world.http.post(f"{base}/dana/start", json={}).status_code == 409
    assert not world.crm.writes()
    r = world.http.delete(f"{base}/luis")
    assert r.status_code == 200 and r.json() == {"status": "ok"}
    assert [c for c in world.crm.calls if c[0] == "unrelate"] == [
        ("unrelate", cfg.parent_entity, record_id, cfg.parent_contacts_link, "luis")]
    assert "luis" not in _linked(world.crm, cfg)
    assert not world.crm.writes(cd.ENTITY) and not world.logged
    # Stated plainly by the plan: a contact ended while the switch was on shows as a contact again.
    view = world.http.get(f"/{slug}/api/details/{record_id}").json()
    assert "Dana Whitfield" in _names(view["contacts"])


# --- the dates the member sets (CD12) --------------------------------------------------------

@pytest.mark.parametrize("slug", SLUGS)
def test_cd12_end_stores_the_date_the_member_gives(world, slug):
    cfg, record_id, base = _base(slug)
    r = world.http.post(f"{base}/luis/end", json={"endDate": "2026-11-30"})
    assert r.status_code == 200 and r.json()["endDate"] == "2026-11-30"
    assert world.crm.record_entries("luis", cfg.parent_entity, record_id)[0]["endDate"] == "2026-11-30"
    assert world.logged[0]["details"]["fields"]["End date"] == {"from": None, "to": "2026-11-30"}


@pytest.mark.parametrize("slug", SLUGS)
def test_cd12_the_server_refuses_dates_that_cannot_be_in_the_engines_words(world, slug):
    cfg, record_id, base = _base(slug)
    for path, body, words in (
        ("luis/end", {"endDate": "2026-08-01"}, "The end date cannot be before the start date."),
        # CD13: an end date after today is no longer refused on End on this record.
        ("dana/start", {"startDate": "2025-01-01"},
         "The start date cannot be before the day this person last ended on this record."),
        ("dana/start", {"startDate": "2027-01-01"}, "The start date cannot be after today."),
    ):
        r = world.http.post(f"{base}/{path}", json=body)
        assert (r.status_code, r.json()["detail"]) == (400, words), (path, body)
    assert not world.crm.writes() and not world.logged
    # The page says the same words under the field.
    code = _code(PIECE)
    assert 'var START_BEFORE_LAST_END = "The start date cannot be before the day this person last ended on this record.";' in code
    assert cd.START_BEFORE_LAST_END in code and "else if (ending && o.startDate && v < o.startDate) bad = END_BEFORE_START;" in code
    assert 'else if (!ending) bad = afterToday(v, today, "start");' in code      # CD13: only a start date


# --- a former contact can be made active again -----------------------------------------------

@pytest.mark.parametrize("slug", SLUGS)
def test_a_former_contact_is_made_active_again_which_starts_a_new_entry(world, slug):
    cfg, record_id, base = _base(slug)
    r = world.http.post(f"{base}/dana/start", json={"startDate": "2026-12-01"})
    assert r.status_code == 200 and r.json()["startDate"] == "2026-12-01"
    rows = world.crm.record_entries("dana", cfg.parent_entity, record_id)
    assert [(e["startDate"], e.get("endDate")) for e in rows] == [
        ("2023-02-01", "2025-06-30"), ("2026-12-01", None)]                       # the earlier entry stays
    assert not [c for c in world.crm.calls if c[0] in ("relate", "unrelate")]     # the link was never gone
    view = world.http.get(f"/{slug}/api/details/{record_id}").json()
    assert "Dana Whitfield" in _names(view["contacts"]) and view["formerContacts"] == []
    row = world.logged[0]
    assert (row["action"], row["parent_type"], row["parent_id"]) == (
        "Record Contact Made Active", cfg.parent_entity, record_id)
    assert row["details"]["fields"] == {
        "Contact on this record": {"from": "Former", "to": "Active, started 2026-12-01"},
        "Start date": {"from": None, "to": "2026-12-01"}}
    again = world.http.post(f"{base}/dana/start", json={})
    assert (again.status_code, again.json()["detail"]) == (
        400, "This person is already an active contact of this record.")
    twice = world.http.post(f"{base}/dana/end", json={}), world.http.post(f"{base}/dana/end", json={})
    assert (twice[1].status_code, twice[1].json()["detail"]) == (
        400, "This person is already a former contact of this record.")


def test_a_former_contact_added_again_from_the_add_button_is_active_again(world):
    r = world.http.post("/partnersessions/api/records/p1/contacts", json={"contactId": "dana"})
    assert r.status_code == 200, r.text
    rows = world.crm.record_entries("dana", "CPartnerProfile", "p1")
    assert [(e["startDate"], e.get("endDate")) for e in rows] == [("2023-02-01", "2025-06-30"), (TODAY, None)]
    # Adding someone who is already an active contact starts nothing.
    world.http.post("/partnersessions/api/records/p1/contacts", json={"contactId": "luis"})
    assert len(world.crm.record_entries("luis", "CPartnerProfile", "p1")) == 1


# --- who may change a record's contacts -------------------------------------------------------

@pytest.mark.parametrize("slug", SLUGS)
@pytest.mark.parametrize("level, teams, allowed", [
    ("no", [], False), ("own", [], True), ("team", ["t-mentors"], True), ("all", [], True),
])
def test_only_a_member_who_may_edit_the_record_changes_its_contacts(world, slug, level, teams, allowed):
    cfg, record_id, base = _base(slug)
    world.crm.edit[cfg.parent_entity], world.crm.user_teams = level, teams
    r = world.http.post(f"{base}/luis/end", json={})
    assert r.status_code == (200 if allowed else 403)
    if not allowed:
        assert r.json()["detail"].startswith("You do not have permission to change this record's contacts.")
        assert not world.crm.writes() and not world.logged


@pytest.mark.parametrize("level, teams", [("own", []), ("team", ["t-elsewhere"])])
def test_a_record_of_someone_else_is_refused_in_words_and_nothing_is_written(world, level, teams):
    world.crm.edit["CPartnerProfile"], world.crm.user_teams = level, teams
    r = world.http.post("/partnersessions/api/records/p2/contacts/rosa/end", json={})
    assert r.status_code == 403 and "permission" in r.json()["detail"]
    assert world.http.post("/partnersessions/api/records/p2/contacts/rosa/start", json={}).status_code == 403
    assert not world.crm.writes() and not world.logged
    world.user = ADMIN                                                         # a staff administrator may
    assert world.http.post("/partnersessions/api/records/p2/contacts/rosa/end", json={}).status_code == 200


def test_a_person_who_is_not_on_the_record_is_refused_in_words(world):
    r = world.http.post("/partnersessions/api/records/p3/contacts/luis/end", json={})
    assert (r.status_code, r.json()["detail"]) == (400, "That person is not a contact of this record.")
    assert not world.crm.writes()


# --- the record's primary contact -------------------------------------------------------------

@pytest.mark.parametrize("slug", ["partnersessions", "sponsorsessions"])
def test_ending_the_primary_contact_asks_who_takes_over_and_writes_that_first(world, slug):
    cfg, record_id, base = _base(slug)
    r = world.http.post(f"{base}/rosa/end", json={})
    assert (r.status_code, r.json()["detail"]) == (400, "Choose who becomes the primary contact.")
    r = world.http.post(f"{base}/rosa/end", json={"newPrimaryId": "dana"})      # a former contact cannot
    assert (r.status_code, r.json()["detail"]) == (400, "Choose who becomes the primary contact.")
    assert not world.crm.writes()
    r = world.http.post(f"{base}/rosa/end", json={"newPrimaryId": "luis"})
    assert r.status_code == 200 and r.json()["newPrimaryName"] == "Luis Rivera" and not r.json()["primaryKept"]
    assert world.crm.records[cfg.parent_entity][record_id][cfg.primary_contact_id_attr] == "luis"
    order = [c[1] for c in world.crm.writes() if c[0] in ("update", "create")]
    assert order.index(cfg.parent_entity) < order.index(cd.ENTITY)              # the primary first
    assert world.logged[0]["details"]["fields"]["Primary contact"] == {"from": "Rosa Rivera", "to": "Luis Rivera"}
    # A former contact cannot be made the primary contact.
    back = world.http.post(f"/{slug}/api/records/{record_id}/primarycontact", json={"contactId": "rosa"})
    assert back.status_code == 400 and "former contact of this record" in back.json()["detail"]


def test_ending_the_primary_contact_of_a_client_keeps_them_named_as_primary(world):
    r = world.http.post("/mentorsessions/api/records/e1/contacts/rosa/end", json={})
    assert r.status_code == 200 and r.json()["primaryKept"] is True
    assert world.crm.records["CEngagement"]["e1"]["primaryEngagementContactId"] == "rosa"
    assert not world.crm.writes("CEngagement")


# --- a former contact is not offered, not invited and not sent a survey -----------------------

@pytest.mark.parametrize("cfg", [MENTOR, PARTNER, SPONSOR], ids=lambda c: c.slug)
def test_a_former_contact_is_not_offered_by_the_composer_or_as_an_attendee(monkeypatch, cfg):
    """The record's ``contacts`` (``get_detail``) feed the Overview, the
    composer's To list and a session's attendee choices: active only."""
    crm = seeded()
    _switch(monkeypatch, crm)
    rows = run(service.record_contacts(cfg, crm, RECORD[cfg.parent_entity], select="name,emailAddress"))
    assert _names(rows) == ["Rosa Rivera", "Luis Rivera"]
    everyone = run(service.record_contacts(cfg, crm, RECORD[cfg.parent_entity], include_former=True))
    assert [(r["name"], r["active"]) for r in everyone] == [
        ("Rosa Rivera", True), ("Luis Rivera", True), ("Dana Whitfield", False)]
    # Every reader in the session engine goes through it: none reads the record's own link.
    code = (ROOT / "sessions/service.py").read_text()
    assert "contacts = [_contact_row(c) for c in await record_contacts(" in code      # get_detail
    reads = re.findall(r"list_related\(\s*cfg\.parent_entity,\s*\w+,\s*cfg\.parent_contacts_link", code)
    assert reads == [], "a reader of a record's contacts outside service.record_contacts"
    assert "cfg.parent_contacts_link" not in (ROOT / "sessions/details.py").read_text().replace(
        "await client.relate(cfg.parent_entity, parent_id, cfg.parent_contacts_link,", "").replace(
        "await client.unrelate(cfg.parent_entity, parent_id, cfg.parent_contacts_link, contact_id)", "")


def test_a_former_contact_is_not_invited_to_a_session(monkeypatch):
    crm = seeded()
    _switch(monkeypatch, crm)
    session = {"id": "s-1", "attendeeDetails": [
        {"id": "rosa", "email": "rosa@bakery.example"}, {"id": "dana", "email": "dana@bakery.example"}]}
    former = run(gcal._former_contact_ids(MENTOR, crm, session, "e1"))
    assert former == {"dana"}
    assert gcal._attendee_emails(session, "joe@chapter.example", {}, former) == ["rosa@bakery.example"]
    # The update path does not know the record: it is read off the session.
    crm.put("CSession", {"id": "s-1", MENTOR.session_parent_fk: "e1"})
    assert run(gcal._former_contact_ids(MENTOR, crm, session, None)) == {"dana"}
    # Both places that build the invitation pass the former contacts.
    code = (ROOT / "sessions/gcal.py").read_text()
    assert code.count("await _former_contact_ids(cfg, client, session, parent_id)") == 2
    # The follow-up session invites the record's active contacts.
    svc = (ROOT / "sessions/service.py").read_text()
    assert 'attendee_ids = [str(c["id"]) for c in await record_contacts(cfg, client, parent_id)]' in svc
    # Switch off: nobody is left out, and nothing is read.
    _switch(monkeypatch, crm, on=False)
    crm.calls.clear()
    assert run(gcal._former_contact_ids(MENTOR, crm, session, "e1")) == set() and not crm.calls
    assert gcal._attendee_emails(session, "joe@chapter.example", {}, set()) == [
        "rosa@bakery.example", "dana@bakery.example"]


def test_a_former_contact_is_not_sent_a_feedback_survey(monkeypatch):
    from types import SimpleNamespace

    from feedback import flow, sending

    crm = seeded()
    _switch(monkeypatch, crm)
    settings = SimpleNamespace(mentor_email_domain="chapter.example")
    eng, who = run(sending.engagement_recipient(crm, "e1", settings))
    assert who["email"] == "rosa@bakery.example"                              # the primary, active
    run(cd.end_on_record(crm, "CEngagement", "e1", "rosa"))
    eng, who = run(sending.engagement_recipient(crm, "e1", settings))
    assert who["email"] == "luis@bakery.example"                              # a former primary is passed over
    _eng, people = run(flow.engagement_people(crm, "e1"))
    assert [p["email"] for p in people] == ["luis@bakery.example"]            # neither rosa nor dana
    run(cd.end_on_record(crm, "CEngagement", "e1", "luis"))
    _eng, who = run(sending.engagement_recipient(crm, "e1", settings))
    assert not who["email"]                                                   # nobody is left to ask
    # Switch off: the recipients are who they were before.
    _switch(monkeypatch, crm, on=False)
    _eng, who = run(sending.engagement_recipient(crm, "e1", settings))
    assert who["email"] == "rosa@bakery.example"
    _eng, people = run(flow.engagement_people(crm, "e1"))
    assert [p["email"] for p in people] == ["rosa@bakery.example", "luis@bakery.example", "dana@bakery.example"]


def test_a_former_contact_is_not_sent_an_evaluation(monkeypatch):
    from evaluation import sending

    crm = seeded()
    _switch(monkeypatch, crm)
    crm.records["CEngagement"]["e1"]["engagementClientId"] = "cp1"
    crm.put("CClientProfile", {"id": "cp1", "name": "Riverside Bakery", "linkedCompanyName": "Riverside Bakery LLC"})
    assert run(sending.engagement_context(crm, "e1"))["contactId"] == "rosa"
    run(cd.end_on_record(crm, "CEngagement", "e1", "rosa"))
    with pytest.raises(sending.SendError) as refused:
        run(sending.engagement_context(crm, "e1"))
    assert str(refused.value) == (
        "Rosa Rivera is the primary contact of this client and is now a former contact, so an evaluation "
        "cannot be sent to them. Make them an active contact again in the client's contacts, then send "
        "the evaluation.")
    _switch(monkeypatch, crm, on=False)                                       # off: exactly as before
    assert run(sending.engagement_context(crm, "e1"))["contactId"] == "rosa"


# --- ending a company asks about that company's records ---------------------------------------

def test_ending_a_company_lists_only_that_companys_records_on_which_the_person_is_active(world):
    world.crm.edit["CPartnerProfile"] = "own"                                 # p2 is someone else's
    r = world.http.get("/partnersessions/api/contacts/rosa/details/co-bake/records")
    assert r.status_code == 200, r.text
    found = r.json()
    rows = {row["key"]: row for row in found["records"]}
    assert set(rows) == {"CEngagement:e1", "CPartnerProfile:p1", "CPartnerProfile:p2", "CSponsorProfile:s1"}
    assert "CPartnerProfile:p3" not in rows                                   # another company's record
    assert rows["CEngagement:e1"]["where"] == "Client Management"
    assert rows["CSponsorProfile:s1"]["where"] == "Funder Management"
    # A record the member may not change is named, with the reason, and cannot be ticked.
    assert rows["CPartnerProfile:p2"]["canEnd"] is False
    assert rows["CPartnerProfile:p2"]["reason"] == "You do not have permission to change this record's contacts."
    assert all(rows[k]["canEnd"] for k in rows if k != "CPartnerProfile:p2")
    # A record on which the person is already a former contact is not listed.
    world.http.post("/sponsorsessions/api/records/s1/contacts/rosa/end", json={"newPrimaryId": "luis"})
    again = world.http.get("/partnersessions/api/contacts/rosa/details/co-bake/records").json()
    assert "CSponsorProfile:s1" not in {row["key"] for row in again["records"]}
    # The other company's own records: one.
    other = world.http.get("/partnersessions/api/contacts/rosa/details/co-chamber/records").json()
    assert [row["key"] for row in other["records"]] == ["CPartnerProfile:p3"]


def test_a_record_the_member_cannot_read_is_counted_and_never_named(world):
    world.crm.fail.add(("get", "CSponsorProfile"))                            # the member's own read is refused
    real_get = world.crm.get

    async def get(entity, record_id, select=None):
        # The organisation-wide key still reads the record's company.
        if entity == "CSponsorProfile" and select and "sponsorCompanyId" in select:
            world.crm.fail.discard(("get", "CSponsorProfile"))
            try:
                return await real_get(entity, record_id, select)
            finally:
                world.crm.fail.add(("get", "CSponsorProfile"))
        return await real_get(entity, record_id, select)

    world.crm.get = get
    found = world.http.get("/partnersessions/api/contacts/rosa/details/co-bake/records").json()
    assert found["hidden"] == 1
    assert "CSponsorProfile:s1" not in {row["key"] for row in found["records"]}
    assert "Riverside Bakery" not in str([r for r in found["records"] if r["recordType"] == "CSponsorProfile"])


@pytest.mark.parametrize("slug", SLUGS)
def test_ending_a_company_ends_the_person_on_the_ticked_records_and_leaves_the_others(world, slug):
    world.crm.edit["CPartnerProfile"] = "own"
    links = {k: list(v) for k, v in world.crm.links.items()}
    r = world.http.post(f"/{slug}/api/contacts/rosa/details/co-bake/end", json={
        "endDate": "2026-12-10", "newPrimaryId": "co-chamber",
        # e1 and p1 ticked; s1 not; p2 (not the member's to change) and p3 (another company) sent by hand.
        "endRecords": ["CEngagement:e1", "CPartnerProfile:p1", "CPartnerProfile:p2", "CPartnerProfile:p3"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert sorted((d["recordType"], d["recordId"], d["endDate"]) for d in body["recordsEnded"]) == [
        ("CEngagement", "e1", "2026-12-10"), ("CPartnerProfile", "p1", "2026-12-10")]
    assert body["recordsLeft"] == [{"name": "Bakery Apprentices",
                                    "reason": "You do not have permission to change this record's contacts."}]
    assert "Bakery Apprentices: You do not have permission" in body["warning"]
    crm = world.crm
    assert crm.record_entries("rosa", "CEngagement", "e1")[0]["endDate"] == "2026-12-10"
    assert crm.record_entries("rosa", "CPartnerProfile", "p1")[0]["endDate"] == "2026-12-10"
    for entity, record_id in (("CSponsorProfile", "s1"), ("CPartnerProfile", "p2"), ("CPartnerProfile", "p3")):
        assert not crm.record_entries("rosa", entity, record_id)[0].get("endDate"), (entity, record_id)
    assert {k: list(v) for k, v in crm.links.items()} == links                 # nobody is unlinked
    assert not [c for c in crm.calls if c[0] == "unrelate"]
    # Each record's own history gets its line, with old and new values.
    by = {(row["parent_type"], row["parent_id"]): row for row in world.logged}
    assert set(by) == {("Contact", "rosa"), ("CEngagement", "e1"), ("CPartnerProfile", "p1")}
    assert by[("CPartnerProfile", "p1")]["action"] == "Record Contact Ended"
    assert by[("CPartnerProfile", "p1")]["details"]["fields"]["Contact on this record"] == {
        "from": "Active", "to": "Former, ended 2026-12-10"}
    assert by[("Contact", "rosa")]["action"] == "Contact Detail Ended"


def test_ending_a_company_with_nothing_ticked_ends_the_company_alone(world):
    r = world.http.post("/partnersessions/api/contacts/rosa/details/co-chamber/end", json={"endRecords": []})
    assert r.status_code == 200 and "recordsEnded" not in r.json()
    assert not world.crm.record_entries("rosa", "CPartnerProfile", "p3")[0].get("endDate")
    assert [row["parent_type"] for row in world.logged] == ["Contact"]


# --- the three applications behave alike -------------------------------------------------------

def test_partner_funder_and_client_management_behave_alike(world, monkeypatch):
    """One code path keyed by ``DomainConfig``: the same presses give the
    same answers and the same history in the three applications, apart from
    the application's own title and its record type."""
    seen = {}
    for slug in SLUGS:
        cfg, record_id, base = _base(slug)
        world.crm, world.logged = seeded(), []
        _switch(monkeypatch, world.crm)
        http = world.http
        steps = [
            ("end", http.post(f"{base}/luis/end", json={"endDate": "2026-12-01"})),
            ("end twice", http.post(f"{base}/luis/end", json={})),
            ("end before start", http.post(f"{base}/rosa/end", json={"endDate": "2020-01-01", "newPrimaryId": "luis"})),
            ("start", http.post(f"{base}/dana/start", json={})),
            ("start early", http.post(f"{base}/luis/start", json={"startDate": "2026-11-01"})),
            ("start", http.post(f"{base}/luis/start", json={"startDate": "2026-12-05"})),
            ("remove", http.delete(f"{base}/dana")),
            ("stranger", http.post(f"{base}/nobody/end", json={})),
        ]
        answers = [(name, r.status_code, {k: v for k, v in r.json().items() if k != "recordName"})
                   for name, r in steps]
        view = http.get(f"/{slug}/api/details/{record_id}").json()
        table = ([(c["name"], c["recordStartDate"]) for c in view["contacts"]],
                 [(c["name"], c["recordStartDate"], c["recordEndDate"]) for c in view["formerContacts"]])
        history = [{k: v for k, v in row.items() if k not in ("app", "parent_type", "parent_id")}
                   for row in world.logged]
        assert {row["app"] for row in world.logged} == {cfg.title}
        assert {(row["parent_type"], row["parent_id"]) for row in world.logged} == {(cfg.parent_entity, record_id)}
        assert not [c for c in world.crm.calls if c[0] == "unrelate"]
        seen[slug] = (answers, table, history)
    assert seen["sponsorsessions"] == seen["partnersessions"]                 # never differ
    assert seen["mentorsessions"] == seen["partnersessions"]
    assert [name for name, status, _ in seen["partnersessions"][0] if status == 200] == [
        "end", "start", "start", "remove"]
    # The same routes in each application.
    routes = {slug: sorted((sorted(r.methods), r.path.replace(f"/{slug}", ""))
                           for r in world.http.app.routes
                           if re.search(r"/api/records/\{parent_id\}/contacts/\{contact_id\}", getattr(r, "path", ""))
                           and r.path.startswith(f"/{slug}/"))
              for slug in SLUGS}
    assert routes["partnersessions"] == routes["sponsorsessions"] == routes["mentorsessions"]
    assert [path for _m, path in routes["partnersessions"]] == [
        "/api/records/{parent_id}/contacts/{contact_id}",
        "/api/records/{parent_id}/contacts/{contact_id}/end",
        "/api/records/{parent_id}/contacts/{contact_id}/start"]
    # The page's code for a record's contacts never asks which application it is in.
    start = APP_JS.index("// === Former contacts (#136, task 5")
    block = _code(APP_JS[start:APP_JS.index("function nameCell(item, sec, isClient)", start)])
    assert "SLUG" not in block
    for word in ("partnersessions", "sponsorsessions", "mentorsessions"):
        assert word not in block
    # One DomainConfig per application, and nothing else decides.
    assert {d.parent_entity for d in DOMAINS.values()} == set(cd.RECORD_LINKS)
    assert {d.parent_entity: d.parent_contacts_link for d in DOMAINS.values()} == {
        entity: contacts for entity, (_link, contacts) in cd.RECORD_LINKS.items()}


# --- the quick add of a partner or funder finds a known person ---------------------------------

def test_the_quick_add_finds_a_person_by_an_address_they_no_longer_use(monkeypatch):
    crm = seeded()
    _switch(monkeypatch, crm)
    run(crm.create(cd.ENTITY, cd.entry_payload("rosa", cd.KIND_EMAIL, {
        "value": "rosa@oldmill.example", "startDate": "2012-04-02", "endDate": "2017-12-22"}, "Rosa Rivera")))
    crm.calls.clear()

    async def no_stamps(*a, **k):
        return None

    monkeypatch.setattr(service, "_merge_owner_stamps", no_stamps)
    contact_id, created = run(service._create_quick_contact(
        PARTNER, crm, crm, {"firstName": "Rosa", "lastName": "Rivera", "emailAddress": "rosa@oldmill.example"},
        "bake", user_id="u-joe"))
    assert (contact_id, created) == ("rosa", False)                           # found, never made twice
    assert not [c for c in crm.calls if c[0] == "create" and c[1] == "Contact"]
    # Off, it is the read made before: an ended address is not known, so a contact is created.
    _switch(monkeypatch, crm, on=False)
    crm.calls.clear()
    finds = []
    real = crm.find_one

    async def find_one(entity, attribute, value, select="id"):
        finds.append((entity, attribute, value))
        return await real(entity, attribute, value, select)

    crm.find_one = find_one

    async def create(client, entity, payload):
        return {"id": "new"}

    monkeypatch.setattr(service, "create_dropping_invalid", create)
    assert run(service._create_quick_contact(
        PARTNER, crm, crm, {"firstName": "Rosa", "lastName": "R", "emailAddress": "rosa@oldmill.example"},
        "bake", user_id="u-joe")) == ("new", True)
    assert finds == [("Contact", "emailAddress", "rosa@oldmill.example")]


# --- the page ---------------------------------------------------------------------------------

def _code(js: str) -> str:
    """The script without its comments."""
    js = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    return "\n".join(line for line in js.splitlines() if not line.strip().startswith("//"))


def _block():
    start = APP_JS.index("// === Former contacts (#136, task 5")
    return _code(APP_JS[start:APP_JS.index("function nameCell(item, sec, isClient)", start)])


def test_remove_is_replaced_by_end_on_this_record_only_where_the_server_says_so():
    code = _code(APP_JS)
    assert "if (removable && isClient && currentDetails.recordContacts) {" in code
    assert 'others.push({ label: "End on this record", run: function () { endOnRecord(sec); } });' in code
    assert 'act.appendChild(recordContactBtn("End on this record", function () { endOnRecord(sec); }));' in code
    # The old Remove stays for the switch off, and for a member on the chapter's own contacts card.
    assert '} else if (removable) {' in code and "uiRemoveContact(item, sec, isClient)" in code
    # The former contacts are a card of their own, drawn only where the server sends them.
    block = _block()
    assert "if (!currentDetails || !currentDetails.recordContacts || !former.length) return null;" in block
    assert 'cardHeadEl("Former " + (contactsCfg().label || "Client Contacts"))' in block
    assert '["Name", "Phone", "Email", "Started", "Ended", ""]' in block
    assert 'recordContactBtn("Make active again", function () { makeActiveAgain(sec); })' in block


def test_no_button_is_disabled_and_every_action_opens_a_pop_up_never_a_browser_dialog():
    block = _block()
    assert "disabled" not in block                                            # never greyed out (UI-8)
    for banned in ("confirm(", "alert(", "prompt("):
        assert banned not in block.replace("uiConfirm(", "")                  # UI-10
    assert "window.CBMContactDetails.recordContact({" in block
    # A press that cannot act says why.
    assert "You don't have permission to change this record's contacts." in block
    assert "Still saving. Wait a moment; the table updates when it is done." in block
    # The pop-up of the shared piece: its date, set to today, and what it will do.
    code = _code(PIECE)
    part = code[code.index("function recordContact(o)"):code.index("root.CBMContactDetails = {")]
    assert "disabled" not in part
    assert 'var date = field(ending ? "Ended" : "Started", dateInput(today), { required: true });' in part
    assert 'var label = ending ? "End on this record" : "Make active again";' in part
    assert 'if (busy) { h.say("Still saving…"); return; }' in part
    assert "recordContact: recordContact" in code
    for said in ("a former contact of ", "The end date is today, ", "an active contact of ",
                 "The new start date is today, ", "unless you change it",
                 "is not invited to a session and is not sent a survey",
                 "Who becomes the primary contact?"):
        assert said in part, said


def test_the_former_contacts_table_is_on_the_grid_standard_with_nothing_below_it():
    block = _block()
    assert 'gridFresh(table, "contacts.former", "former contact|former contacts", "No former contacts.");' in block
    assert "card.appendChild(wrap);\n    return card;" in block                 # nothing after the grid
    for own in ('type = "search"', "sx__search", "Clear sort", "Reset columns"):
        assert own not in block                                               # the toolbar is the shared one
    # A former contact's address is plain text, never a compose link: nothing is sent to them.
    assert 'tr.appendChild(tdText(vals.emailAddress || ""));' in block and "emailComposeLink" not in block


def test_ending_a_company_shows_its_records_with_a_tick_on_by_default():
    code = _code(PIECE)
    assert 'if (action === "end" && row.kind === "Company" && opts.companyRecords) {' in code
    assert 'c.type = "checkbox"; c.value = r.key; c.checked = true;' in code
    assert 'if (action === "end" && records) body.endRecords = records.ticked();' in code
    assert '"Left as they are:"' in code and "which you do not have access to." in code
    app = _code(APP_JS)
    assert ('return api("/contacts/" + encodeURIComponent(sec.id) + "/details/" + encodeURIComponent(row.id) '
            '+ "/records");') in app
    # Ended here by a company: the page reloads its contacts and their form does not open again.
    assert "if (endedHere) { loadDetails(currentDetail.id).then(function () { refreshRecordViews(); }); return; }" in app


def test_the_screen_text_is_plain_and_names_no_internal_word():
    shown = _block() + _code(PIECE[PIECE.index("function recordsPart("):])
    for word in ("CContactDetail", "CPartnerProfile", "CSponsorProfile", "CEngagement", "CONTACT_DETAILS",
                 "entry id", "unrelate", "simply", "please note", "!\""):
        assert word not in shown, word
    for word in ("partner", "sponsor", "funder", "mentorsessions"):
        assert word not in _code(PIECE)                                       # the shared piece knows no page


# --- an outside invitee of a session is found by any email entry (#140, task 4) ----
# ``sessions/outside_invitees.py`` looks a person up through
# ``core.contact_details.find_person``: where a history of contact details is
# kept, a second address or an ENDED one names the contact it belongs to, and
# no second Contact is made. A former contact of the record is not an outside
# invitee, and is never invited.


def _vic(crm):
    """Vic Vendor, on no record: a primary address, a second current one
    and one that ended."""
    crm.put("Contact", cdcrm.contact("Vic Vendor", id="vic", firstName="Vic", lastName="Vendor",
                                     emails=("vic@vendor.example",)))
    for value, primary, end in (("vic@vendor.example", True, None),
                                ("vic.second@vendor.example", False, None),
                                ("vic.old@vendor.example", False, "2025-01-31")):
        crm._names(crm.put(cdcrm.ENTITY, {
            "kind": cd.KIND_EMAIL, "contactId": "vic", "value": value, "isPrimary": primary,
            "startDate": "2024-01-01", "endDate": end}))
    crm.calls.clear()


def _invitee(cfg, crm, email, mode, first="Vic", last="Vendor"):
    from sessions import outside_invitees

    return run(outside_invitees.find_or_make(
        cfg, crm, crm, RECORD[cfg.parent_entity],
        {"firstName": first, "lastName": last, "emailAddress": email},
        mode=mode, user_id="u-joe"))


@pytest.mark.parametrize("slug", SLUGS)
def test_an_outside_invitee_is_found_by_any_email_entry_current_or_ended(monkeypatch, slug):
    cfg, crm = CFG[slug], seeded()
    _switch(monkeypatch, crm)
    _vic(crm)
    for typed in ("vic@vendor.example", "Vic.Second@Vendor.example", "vic.old@vendor.example"):
        got = _invitee(cfg, crm, typed, "create", first="Victor", last="Other")
        assert got["found"] is True and got["created"] is False and got["added"] is True, typed
        person = got["contact"]
        assert (person["id"], person["name"], person["kind"]) == ("vic", "Vic Vendor", "outside")
        # The invitation uses the contact's primary address, and says so
        # where that is not the address typed.
        assert person["inviteAt"] == "vic@vendor.example" and person["canInvite"] is True
    assert got["message"] == ("vic.old@vendor.example belongs to Vic Vendor, whose address is "
                              "now vic@vendor.example. The invitation goes to vic@vendor.example.")
    assert crm.count("create", "Contact") == 0          # never a second Contact
    stored = crm.records["Contact"]["vic"]
    assert (stored["firstName"], stored["lastName"]) == ("Vic", "Vendor")   # never overwritten
    # Linked to nothing: not to the record, not to a session.
    assert not [c for c in crm.calls if c[0] == "relate"]
    assert "vic" not in crm.links.get((cfg.parent_entity, RECORD[cfg.parent_entity],
                                       cd.RECORD_LINKS[cfg.parent_entity][1]), [])

    # Switch off: the built-in address alone, as every lookup was before.
    _switch(monkeypatch, crm, on=False)
    assert _invitee(cfg, crm, "vic@vendor.example", "find")["contact"]["id"] == "vic"
    for typed in ("vic.second@vendor.example", "vic.old@vendor.example"):
        assert _invitee(cfg, crm, typed, "find")["found"] is False


@pytest.mark.parametrize("slug", SLUGS)
def test_a_former_contact_of_the_record_is_not_an_outside_invitee(monkeypatch, slug):
    cfg, crm = CFG[slug], seeded()
    _switch(monkeypatch, crm)
    crm.calls.clear()
    got = _invitee(cfg, crm, "dana@bakery.example", "add", first="Dana", last="Whitfield")
    assert got["found"] is True and got["added"] is False
    person = got["contact"]
    assert (person["kind"], person["former"], person["canInvite"]) == ("contact", True, False)
    assert person["reason"] == "a former contact"
    assert got["message"].startswith("Dana Whitfield is a former contact of this record")
    # An active contact of the record is not one either; nothing is written for either.
    got = _invitee(cfg, crm, "luis@bakery.example", "create", first="Luis", last="Rivera")
    assert got["added"] is False and got["contact"]["kind"] == "contact"
    assert got["contact"]["former"] is False
    assert crm.writes() == []
