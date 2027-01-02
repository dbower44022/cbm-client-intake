"""Workspace Directory engine: live-layout columns, list/search/filter/paginate,
the view+edit detail payload, the owned-record edit gate, and the router gate."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from directory import service
from directory.config import COMPANIES, MENTORS
from forms import info_request, volunteer
from tests import pictures


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


# --- a configurable fake EspoClient -----------------------------------------

class FakeClient:
    def __init__(self, *, layouts, i18n, fields, records, acl=None, related=None):
        self.layouts = layouts        # {(entity, name): data}
        self._i18n = i18n             # {entity: {"fields": {...}}}
        self.fields = fields          # {entity: {field: def}}
        self.records = records        # {entity: [record, ...]}
        self.acl = acl or {}
        self.related = related or {}  # {(entity, id, link): [record, ...]}
        self.updated = []

    async def list_related(self, entity, record_id, link, *, select=None, max_size=200):
        return {"list": list(self.related.get((entity, record_id, link), []))}

    async def layout(self, entity, name="list"):
        return self.layouts[(entity, name)]

    async def i18n(self, scope):
        return {scope: self._i18n.get(scope, {})}

    async def metadata(self, key):
        return self.fields[key.split(".")[1]]

    async def app_user(self):
        return {"acl": {"table": self.acl}}

    async def list(self, entity, *, where=None, select=None, max_size=50,
                   offset=0, order_by=None, order=None):
        def _matches(r, cl):
            t = cl["type"]
            if t == "or":
                return any(_matches(r, sub) for sub in cl["value"])
            attr = cl.get("attribute")
            if t == "contains":
                return cl["value"].lower() in str(r.get(attr, "")).lower()
            return True

        rows = list(self.records.get(entity, []))
        for cl in where or []:
            t, attr = cl["type"], cl.get("attribute")
            if t in ("contains", "or"):
                rows = [r for r in rows if _matches(r, cl)]
            elif t == "in":
                rows = [r for r in rows if r.get(attr) in cl["value"]]
            elif t == "arrayAnyOf":
                rows = [r for r in rows if set(r.get(attr) or []) & set(cl["value"])]
            elif t == "isTrue":
                rows = [r for r in rows if r.get(attr)]
            elif t == "isFalse":
                rows = [r for r in rows if not r.get(attr)]
        total = len(rows)
        return {"total": total, "list": rows[offset:offset + max_size]}

    async def get(self, entity, record_id, select=None):
        for r in self.records.get(entity, []):
            if r["id"] == record_id:
                return dict(r)
        raise AssertionError("record not found")

    async def update(self, entity, record_id, payload):
        self.updated.append((entity, record_id, payload))
        return {"id": record_id, **payload}


def _accounts_client(acl_edit="own"):
    return FakeClient(
        layouts={
            ("Account", "list"): [
                {"name": "name", "link": True},
                {"name": "cCompanyType"},
                {"name": "website", "notSortable": True},
            ],
            ("Account", "detail"): [
                {"customLabel": "Identification", "rows": [
                    [{"name": "name"}],
                    [{"name": "cCompanyType"}, {"name": "website"}],
                    [{"name": "shippingAddress"}, {"name": "emailAddress"}],
                    [{"name": "description"}, False],
                ]},
                {"customLabel": "Client Profile", "rows": [[{"name": "clientStage"}]]},
                {"customLabel": "Partner Profile", "rows": [[{"name": "partnerTier"}]]},
            ],
        },
        i18n={"Account": {"fields": {"cCompanyType": "Company Type", "website": "Website", "name": "Name"}}},
        fields={"Account": {
            "name": {"type": "varchar"},
            "cCompanyType": {"type": "multiEnum", "options": ["Client", "Partner", "Sponsor"]},
            "website": {"type": "url"},
            "description": {"type": "text"},
            "clientStage": {"type": "varchar"},
            "partnerTier": {"type": "varchar"},
            "emailAddress": {"type": "email"},
            "shippingAddress": {"type": "address"},
            "shippingAddressStreet": {"type": "text"},
            "shippingAddressCity": {"type": "varchar"},
            "shippingAddressState": {"type": "varchar"},
            "shippingAddressPostalCode": {"type": "varchar"},
            "shippingAddressCountry": {"type": "varchar"},
        }},
        records={"Account": [
            {"id": "a1", "name": "Acme", "cCompanyType": ["Client"], "website": "acme.com",
             "description": "note", "clientStage": "Active", "partnerTier": "Gold",
             "emailAddress": "hello@acme.com",
             "shippingAddressStreet": "1 Main St", "shippingAddressCity": "Cleveland",
             "shippingAddressState": "OH", "shippingAddressPostalCode": "44113",
             "shippingAddressCountry": "USA",
             "assignedUsersIds": ["u1"]},
            {"id": "a2", "name": "Beta", "cCompanyType": ["Partner"], "website": "",
             "clientStage": "Active", "partnerTier": "Gold", "assignedUsersIds": []},
            {"id": "a3", "name": "Gamma", "cCompanyType": ["Sponsor"], "assignedUsersIds": ["u9"]},
        ]},
        acl={"Account": {"edit": acl_edit}},
        related={("Account", "a1", "contacts"): [
            {"id": "c1", "name": "Andy Axle", "emailAddress": "andy@acme.com", "phoneNumber": "+12160001111"},
            {"id": "c2", "name": "Bea Bolt", "emailAddress": "bea@acme.com", "phoneNumber": None},
        ]},
    )


# --- columns / filters (read from the live layout) ---------------------------

@pytest.mark.asyncio
async def test_columns_come_from_the_list_layout():
    cols = await service.columns(_accounts_client(), COMPANIES)
    assert [c["key"] for c in cols] == ["name", "cCompanyType", "website"]
    assert [c["label"] for c in cols] == ["Name", "Company Type", "Website"]
    assert [c["type"] for c in cols] == ["text", "array", "url"]
    assert cols[0]["link"] is True
    assert cols[2]["sortable"] is False  # website is notSortable in the layout


@pytest.mark.asyncio
async def test_filters_resolve_options_from_metadata():
    flt = await service.filters(_accounts_client(), COMPANIES)
    assert flt == [{"key": "cCompanyType", "label": "Company Type", "type": "multi",
                    "allLabel": "All company types",
                    "options": ["Client", "Partner", "Sponsor"]}]


def test_each_filter_is_declared_to_the_shared_panel():
    """Doug, 12-14-26 (rulings GS1, GS2), replacing the drop-down lists of
    12-06-26: every directory grid declares its filters to the one shared
    filter panel, and writes no filter control of its own."""
    page = (Path(__file__).resolve().parent.parent / "directory/frontend/index.html").read_text()
    assert 'id="dirBar"' in page and 'id="filterBar"' not in page and "<select" not in page
    app = (Path(__file__).resolve().parent.parent / "directory/frontend/app.js").read_text()
    assert "function dirFilters()" in app and "filters: dirFilters()" in app
    assert "function renderFilters()" not in app and 'el("select", "dir__filter")' not in app


# --- list / search / filter / paginate --------------------------------------

@pytest.mark.asyncio
async def test_list_paginates_and_flags_more():
    page = await service.list_records(_accounts_client(), COMPANIES, page=1, page_size=2)
    assert page["total"] == 3 and len(page["rows"]) == 2 and page["hasMore"] is True
    page2 = await service.list_records(_accounts_client(), COMPANIES, page=2, page_size=2)
    assert len(page2["rows"]) == 1 and page2["hasMore"] is False
    # rows carry exactly the column keys + id
    assert set(page["rows"][0]) == {"id", "name", "cCompanyType", "website"}


@pytest.mark.asyncio
async def test_search_and_filter():
    hit = await service.list_records(_accounts_client(), COMPANIES, q="acme")
    assert [r["name"] for r in hit["rows"]] == ["Acme"]
    partners = await service.list_records(
        _accounts_client(), COMPANIES, applied_filters={"cCompanyType": ["Partner"]}
    )
    assert [r["name"] for r in partners["rows"]] == ["Beta"]


# --- detail: CRM-arranged panels + owned-record edit gate --------------------

@pytest.mark.asyncio
async def test_detail_panels_and_edit_gate_owner():
    d = await service.detail(_accounts_client(), COMPANIES, "a1", user_id="u1")
    assert d["name"] == "Acme"
    assert d["editable"] is True and d["isOwn"] is True
    titles = [p["title"] for p in d["panels"]]
    assert "Identification" in titles
    ident = next(p for p in d["panels"] if p["title"] == "Identification")
    website = next(f for f in ident["fields"] if f["key"] == "website")
    assert website["value"] == "acme.com" and website["editable"] is True


@pytest.mark.asyncio
async def test_detail_edit_gate_non_owner_readonly():
    # edit=own and the user does not own a2 => not editable (view only).
    d = await service.detail(_accounts_client(), COMPANIES, "a2", user_id="u1")
    assert d["editable"] is False and d["isOwn"] is False
    assert all(not f["editable"] for p in d["panels"] for f in p["fields"])


@pytest.mark.asyncio
async def test_company_detail_shows_only_the_matching_type_profile():
    # a1 is a Client -> Client Profile shown, Partner Profile hidden.
    d = await service.detail(_accounts_client(), COMPANIES, "a1", user_id="u1")
    titles = [p["title"] for p in d["panels"]]
    assert "Identification" in titles          # non-profile panels always show
    assert "Client Profile" in titles
    assert "Partner Profile" not in titles
    # a2 is a Partner -> the reverse.
    d2 = await service.detail(_accounts_client(), COMPANIES, "a2", user_id="u1")
    t2 = [p["title"] for p in d2["panels"]]
    assert "Partner Profile" in t2 and "Client Profile" not in t2
    # a3 is a Sponsor -> neither Client nor Partner profile shows.
    d3 = await service.detail(_accounts_client(), COMPANIES, "a3", user_id="u1")
    t3 = [p["title"] for p in d3["panels"]]
    assert "Client Profile" not in t3 and "Partner Profile" not in t3


@pytest.mark.asyncio
async def test_company_detail_composes_address_and_shows_email():
    d = await service.detail(_accounts_client(), COMPANIES, "a1", user_id="u1")
    ident = next(p for p in d["panels"] if p["title"] == "Identification")
    fields = {f["key"]: f for f in ident["fields"]}
    # Company email renders (email type).
    assert fields["emailAddress"]["type"] == "email"
    assert fields["emailAddress"]["value"] == "hello@acme.com"
    # Shipping address composes from its sub-fields + is editable via them.
    addr = fields["shippingAddress"]
    assert addr["type"] == "address"
    assert addr["value"] == "1 Main St\nCleveland, OH 44113\nUSA"
    assert addr["editable"] is True
    assert [s["key"] for s in addr["subFields"]] == [
        "shippingAddressStreet", "shippingAddressCity", "shippingAddressState",
        "shippingAddressPostalCode", "shippingAddressCountry",
    ]


@pytest.mark.asyncio
async def test_company_address_not_editable_when_readonly():
    # Non-owner (edit=own) -> address is shown but carries no editable sub-fields.
    d = await service.detail(_accounts_client(), COMPANIES, "a1", user_id="someone-else")
    ident = next(p for p in d["panels"] if p["title"] == "Identification")
    addr = next(f for f in ident["fields"] if f["key"] == "shippingAddress")
    assert addr["value"] == "1 Main St\nCleveland, OH 44113\nUSA"
    assert addr["editable"] is False and addr["subFields"] == []


@pytest.mark.asyncio
async def test_company_detail_lists_contacts():
    d = await service.detail(_accounts_client(), COMPANIES, "a1", user_id="u1")
    assert [c["name"] for c in d["contacts"]] == ["Andy Axle", "Bea Bolt"]
    assert d["contacts"][0] == {"id": "c1", "name": "Andy Axle",
                                "email": "andy@acme.com", "phone": "+12160001111"}


@pytest.mark.asyncio
async def test_mentor_detail_has_no_contacts_list():
    # Only kinds with a contacts_link get a contacts list.
    d = await service.detail(_mentor_client(), MENTORS, "m1", user_id="u1")
    assert d["contacts"] == []


@pytest.mark.asyncio
async def test_detail_edit_all_makes_owner_irrelevant():
    d = await service.detail(_accounts_client(acl_edit="all"), COMPANIES, "a3", user_id="u1")
    assert d["editable"] is True  # edit=all: not gated on ownership


# --- save: whitelist + enum-drift drop --------------------------------------

@pytest.mark.asyncio
async def test_save_whitelists_and_drops_drifted_enum():
    client = _accounts_client()
    await service.save(client, COMPANIES, "a1", {
        "website": "new.example.com",
        "cCompanyType": ["Client", "Bogus"],   # Bogus not a live option
        "notAField": "x",                        # not editable → dropped
    })
    assert len(client.updated) == 1
    _, rid, payload = client.updated[0]
    assert rid == "a1"
    assert payload["website"] == "new.example.com"
    assert payload["cCompanyType"] == ["Client"]   # Bogus dropped
    assert "notAField" not in payload


# --- mentors: no inline edit; handoff --------------------------------------

def _mentor_client():
    return FakeClient(
        layouts={
            ("CMentorProfile", "list"): [{"name": "name", "link": True}, {"name": "mentorStatus"}],
            ("CMentorProfile", "detail"): [
                {"tabLabel": "Status", "rows": [[{"name": "mentorStatus"}]]},
            ],
        },
        i18n={"CMentorProfile": {"fields": {"mentorStatus": "Mentor Status"}}},
        fields={"CMentorProfile": {
            "name": {"type": "varchar"},
            "mentorStatus": {"type": "enum", "options": ["Active", "Approved"]},
            "mentorTitle": {"type": "varchar"},
            "aboutMentor": {"type": "text"},
            "areaOfExpertise": {"type": "multiEnum"},
            "cbmEmail": {"type": "varchar"},
            # A computed/foreign field: must NOT be searched (a contains errors).
            "availableCapacity": {"type": "int", "notStorable": True},
        }},
        records={"CMentorProfile": [
            {"id": "m1", "name": "Pat Mentor", "mentorStatus": "Active",
             "mentorTitle": "Retired CFO", "aboutMentor": "Loves spreadsheets",
             "areaOfExpertise": ["Marketing", "Finance"], "cbmEmail": "pat@cbmentors.org",
             "assignedUsersIds": ["u1"]},
            {"id": "m2", "name": "Sam Guide", "mentorStatus": "Approved",
             "mentorTitle": "Growth advisor", "aboutMentor": "Scaled three startups",
             "areaOfExpertise": ["Operations"], "cbmEmail": "sam@cbmentors.org",
             "assignedUsersIds": ["u2"]},
        ]},
        acl={"CMentorProfile": {"edit": "all"}},
    )


@pytest.mark.asyncio
async def test_mentors_are_inline_read_only_with_handoff():
    d = await service.detail(_mentor_client(), MENTORS, "m1", user_id="u1")
    # Even with CRM edit=all, the mentor directory hands editing off.
    assert d["editable"] is False
    assert d["editHandoff"] == "/mentorprofile/"
    assert d["isOwn"] is True


@pytest.mark.asyncio
async def test_mentor_search_matches_any_field():
    client = _mentor_client()
    # The mentor directory searches ALL stored text-ish fields, not just name.
    async def _search(q):
        page = await service.list_records(client, MENTORS, q=q)
        return {r["name"] for r in page["rows"]}

    assert await _search("Pat") == {"Pat Mentor"}          # name
    assert await _search("CFO") == {"Pat Mentor"}          # mentorTitle
    assert await _search("spreadsheets") == {"Pat Mentor"} # aboutMentor (text)
    assert await _search("Marketing") == {"Pat Mentor"}    # areaOfExpertise (multiEnum)
    assert await _search("sam@cbm") == {"Sam Guide"}       # cbmEmail
    assert await _search("advisor") == {"Sam Guide"}       # mentorTitle, other record
    assert await _search("nobody") == set()


@pytest.mark.asyncio
async def test_mentor_search_excludes_non_stored_fields():
    # A free-text search must not build a `contains` on a computed/foreign field
    # (it would error CRM-side and break the whole search).
    from directory.service import _Meta, _search_fields

    client = _mentor_client()
    fields = await _search_fields(_Meta(client, "CMentorProfile"), MENTORS)
    assert "availableCapacity" not in fields  # notStorable
    assert {"name", "mentorTitle", "aboutMentor", "areaOfExpertise", "cbmEmail"} <= set(fields)


@pytest.mark.asyncio
async def test_company_search_stays_single_field():
    # Companies are not search_all_fields → only cfg.search_attr (name).
    from directory.service import _Meta, _search_fields

    fields = await _search_fields(_Meta(_accounts_client(), "Account"), COMPANIES)
    assert fields == ["name"]


@pytest.mark.asyncio
async def test_saving_a_handoff_kind_is_refused():
    with pytest.raises(service.DirectoryError):
        await service.save(_mentor_client(), MENTORS, "m1", {"mentorStatus": "Approved"})


# --- router gate -------------------------------------------------------------

def _app(monkeypatch, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    return create_app([info_request.SPEC, volunteer.SPEC])


def _login(monkeypatch, teams):
    user = {"userId": "u1", "userName": "jdoe", "name": "Jane Doe", "token": "tok",
            "isAdmin": False, "teams": teams, "roles": []}

    async def fake_auth(settings, username, password, *, gate=True, **kwargs):
        return user

    async def fake_refresh(settings, session_user):
        return dict(session_user)

    monkeypatch.setattr("portal.router.authenticate", fake_auth)
    monkeypatch.setattr("portal.router.refresh_membership", fake_refresh)


def test_partners_directory_is_registered():
    from directory.config import DIRECTORIES
    partners = DIRECTORIES.get("partners")
    assert partners is not None
    assert partners.entity == "CPartnerProfile"
    assert partners.editable is True and partners.edit_handoff is None


def test_companies_have_company_page_flag():
    """The Company record page is opt-in through DirectoryConfig.company_page,
    the sibling of contact_page and mentor_page. Doug's §17.5 ruling (real
    Company record page, not the pop-up)."""
    from directory.config import DIRECTORIES
    companies = DIRECTORIES["companies"]
    assert companies.company_page is True
    assert companies.contact_page is False  # Companies talk through their people


def test_all_directory_kinds_have_routes(monkeypatch):
    app = _app(monkeypatch)
    paths = {r.path for r in app.routes if isinstance(getattr(r, "path", None), str)}
    for kind in ("companies", "contacts", "mentors", "partners"):
        assert f"/directory/{kind}/api/session" in paths


def test_record_pages_mount_for_the_kinds_that_have_one(monkeypatch):
    """contact_page, company_page and mentor_page each add a /record/{id} route
    that serves the record's HTML shell. Partners intentionally have none."""
    monkeypatch.setenv("ASSIGNMENTS_ENABLED", "true")
    app = _app(monkeypatch)
    paths = {r.path for r in app.routes if isinstance(getattr(r, "path", None), str)}
    assert "/directory/contacts/record/{record_id}" in paths
    assert "/directory/companies/record/{record_id}" in paths
    assert "/directory/mentors/record/{record_id}" in paths
    assert "/directory/partners/record/{record_id}" not in paths


def test_companies_session_reports_company_page(monkeypatch):
    """/session tells the frontend whether this kind's rows open a full record
    page and which kind — the switch that drives the tab wiring and the grid's
    row-click behavior."""
    _login(monkeypatch, teams=["Workspace"])
    monkeypatch.setenv("WORKSPACE_ALLOWED_TEAMS", "Workspace")

    async def _no_filters(client, cfg):
        return []

    monkeypatch.setattr("directory.service.filters", _no_filters)
    monkeypatch.setattr("directory.router.client_for", lambda settings, user: object())
    with TestClient(_app(monkeypatch)) as c:
        c.post("/api/portal/login", json={"username": "x", "password": "y"})
        body = c.get("/directory/companies/api/session").json()
    assert body["companyPage"] is True
    assert body["contactPage"] is False
    assert body["entity"] == "Account"


def test_directory_requires_authentication(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        assert c.get("/directory/companies/api/session").status_code == 401
        assert c.get("/directory/partners/api/session").status_code == 401


def test_directory_403_for_non_workspace_team(monkeypatch):
    _login(monkeypatch, teams=["Marketing Admin Team"])  # not the workspace team
    with TestClient(_app(monkeypatch)) as c:
        c.post("/api/portal/login", json={"username": "x", "password": "y"})
        r = c.get("/directory/companies/api/session")
        assert r.status_code == 403
        assert "not authorized" in r.json()["detail"].lower()


# --- the rich mentor profile page -------------------------------------------

from datetime import date

from core.espo import EspoError


class _MentorFake:
    """Minimal fake for the mentor-profile reads: records by (entity, id),
    with selected ids configured to raise (a forbidden Contact)."""

    def __init__(self, records, *, forbid=(), related=None):
        self.records = records          # {(entity, id): {...}}
        self.forbid = set(forbid)       # {(entity, id)} -> raise EspoError
        self.photos = {}                # {attachment_id: (bytes, ct)}
        self.related = related or {}    # {(entity, id, link): [rows]}

    async def get(self, entity, record_id, select=None):
        if (entity, record_id) in self.forbid:
            raise EspoError(f"get {entity}/{record_id} failed: 403 Forbidden")
        rec = self.records.get((entity, record_id))
        if rec is None:
            raise EspoError("not found")
        return dict(rec)

    async def download_attachment(self, attachment_id):
        return self.photos[attachment_id]

    async def list_related(self, entity, record_id, link, *, select=None, max_size=200):
        key = (entity, record_id, link)
        if key in self.forbid:
            raise EspoError("forbidden relationship read")
        return {"list": list(self.related.get(key, []))}


def _mentor_profile_fake():
    return _MentorFake({
        ("CMentorProfile", "m1"): {
            "id": "m1", "name": "Pat Mentor", "mentorTitle": "Turnaround CFO",
            "mentorStatus": "Active", "mentorType": "Mentor",
            "acceptingNewClients": True,
            "areaOfExpertise": ["Finance", "Operations"],
            "industryExperience": ["Manufacturing"],
            "fluentLanguages": ["English", "Spanish"],
            "mentorBusinessStagePref": ["Growth"],
            "yearsOfExperience": 30, "mentorStartDate": "2019-01-01",
            "maximumClientCapacity": 5,
            "aboutMentor": "<p>Loves a good spreadsheet.</p>",
            "mentorProfessionalBio": "<p>Ran three companies.</p>",
            "description": "Sailing, jazz, and grandkids.",
            "cbmEmail": "pat@cbmentors.org",
            "profilePhotoId": "att1", "contactRecordId": "c1",
        },
        ("Contact", "c1"): {
            "id": "c1", "firstName": "Patricia", "lastName": "Mentor",
            "emailAddress": "pat@home.test", "phoneNumber": "+12160001234",
            "cLinkedInProfile": "linkedin.com/in/pat",
            "cBirthday": "1965-05-04", "cSpouseName": "Jamie",
            "addressCity": "Cleveland",
        },
    }, related={
        ("CMentorProfile", "m1", "engagements1"): [
            {"engagementStatus": "Active"}, {"engagementStatus": "Assigned"},
            {"engagementStatus": "Completed"},  # not an active client
        ],
    })


@pytest.mark.asyncio
async def test_mentor_profile_is_a_curated_payload():
    p = await service.mentor_profile(_mentor_profile_fake(), "m1")
    # Name comes from the linked Contact's first+last.
    assert p["name"] == "Patricia Mentor"
    assert p["headline"] == "Turnaround CFO"
    assert p["acceptingNewClients"] is True
    assert p["hasPhoto"] is True
    pr = p["professional"]
    assert pr["expertise"] == ["Finance", "Operations"]
    assert pr["industries"] == ["Manufacturing"]
    assert pr["languages"] == ["English", "Spanish"]
    assert pr["yearsExperience"] == 30
    assert pr["maxCapacity"] == 5
    # yearsMentoring is computed from mentorStartDate to today.
    expected = date.today().year - 2019 - ((date.today().month, date.today().day) < (1, 1))
    assert pr["yearsMentoring"] == expected
    assert "spreadsheet" in pr["about"]
    per = p["personal"]
    assert per["interests"] == "Sailing, jazz, and grandkids."
    assert per["birthday"] == "1965-05-04"
    assert per["spouse"] == "Jamie"
    assert per["city"] == "Cleveland"
    # Availability is attached by the router, not the base service payload.
    assert p["availability"] is None
    ct = p["contact"]
    assert ct["cbmEmail"] == "pat@cbmentors.org"
    assert ct["personalEmail"] == "pat@home.test"
    assert ct["linkedIn"] == "linkedin.com/in/pat"


@pytest.mark.asyncio
async def test_mentor_profile_best_effort_when_contact_forbidden():
    fake = _MentorFake({
        ("CMentorProfile", "m2"): {
            "id": "m2", "name": "Sam Solo", "mentorStartDate": None,
            "areaOfExpertise": [], "description": "",
            "profilePhotoId": None, "contactRecordId": "cX",
        },
    }, forbid=[("Contact", "cX")])
    p = await service.mentor_profile(fake, "m2")
    # Falls back to the profile name; personal/contact fields stay blank; no raise.
    assert p["name"] == "Sam Solo"
    assert p["hasPhoto"] is False
    assert p["professional"]["yearsMentoring"] is None
    assert p["personal"]["birthday"] is None
    assert p["contact"]["personalEmail"] == ""


@pytest.mark.asyncio
async def test_mentor_availability_counts_active_openings():
    fake = _mentor_profile_fake()
    # 2 active (Active + Assigned), Completed ignored; capacity 5 -> 3 open.
    av = await service.mentor_availability(fake, "m1", 5)
    assert av == {"active": 2, "max": 5, "available": 3, "unlimited": False}

    # Unlimited capacity (-1) -> no cap, no openings number.
    av2 = await service.mentor_availability(fake, "m1", -1)
    assert av2["unlimited"] is True and av2["available"] is None

    # Fully committed: capacity 2, 2 active -> 0 open (never negative).
    av3 = await service.mentor_availability(fake, "m1", 2)
    assert av3["available"] == 0


@pytest.mark.asyncio
async def test_mentor_availability_is_best_effort():
    fake = _MentorFake({}, forbid=[("CMentorProfile", "m9", "engagements1")])
    assert await service.mentor_availability(fake, "m9", 5) is None


@pytest.mark.asyncio
async def test_mentor_photo_returns_bytes_or_none():
    fake = _mentor_profile_fake()
    fake.photos["att1"] = (pictures.JPEG, "image/jpeg")
    data, ct = await service.mentor_photo(fake, "m1")
    assert data == pictures.JPEG and ct == "image/jpeg"

    # A mentor with no photo -> None (the endpoint turns this into a 404).
    fake.records[("CMentorProfile", "m3")] = {"id": "m3", "profilePhotoId": None}
    assert await service.mentor_photo(fake, "m3") is None


# --- include_unplaced: the "Other fields" sweep ------------------------------

@pytest.mark.asyncio
async def test_detail_include_unplaced_appends_other_fields_panel():
    d = await service.detail(
        _mentor_client(), MENTORS, "m1", user_id="u1", include_unplaced=True
    )
    last = d["panels"][-1]
    assert last["title"] == "Other fields" and last["key"] == "unplaced"
    keys = {f["key"] for f in last["fields"]}
    assert {"mentorTitle", "aboutMentor", "cbmEmail"} <= keys
    assert "mentorStatus" not in keys          # placed on the detail layout
    assert "availableCapacity" not in keys     # computed (notStorable)
    assert all(f["editable"] is False for f in last["fields"])
    # cbmEmail gets the product-wide compose-link treatment (varchar -> email).
    cbm = next(f for f in last["fields"] if f["key"] == "cbmEmail")
    assert cbm["type"] == "email" and cbm["value"] == "pat@cbmentors.org"


@pytest.mark.asyncio
async def test_detail_default_has_no_other_fields_panel():
    # The directory pop-up stays exactly the CRM's own arrangement.
    d = await service.detail(_mentor_client(), MENTORS, "m1", user_id="u1")
    assert all(p["title"] != "Other fields" for p in d["panels"])


def test_pages_load_the_shared_detail_renderer():
    """detail-render.js moved to /shared/ (Client Administration's mentor popup
    loads it too) — every page rendering CRM-layout panels must use that path."""
    from pathlib import Path

    base = Path(__file__).resolve().parent.parent
    assert (base / "frontend/shared/detail-render.js").is_file()
    for page in (
        "directory/frontend/index.html", "directory/frontend/record.html",
        "directory/frontend/mentor.html", "assignments/frontend/index.html",
    ):
        assert "/shared/detail-render.js" in (base / page).read_text(), page
