"""Mentor Admin router + service: auth gating, list/detail/update, whitelist."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from forms import info_request
from mentoradmin import service

_USER = {"userId": "u1", "userName": "boss", "name": "Mentor Boss", "isAdmin": True, "token": "tok"}


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


# --- service-level fake client ---

class FakeClient:
    """Captures get/update calls and returns canned records."""

    def __init__(self, record=None, metadata=None):
        self.record = record or {"id": "m1", "name": "Jane Mentor", "mentorStatus": "Active"}
        self._metadata = metadata or {}
        self.updates = []
        self.gets = []

    async def get(self, entity, record_id, select=None):
        self.gets.append((entity, record_id, select))
        return dict(self.record, id=record_id)

    async def update(self, entity, record_id, payload):
        self.updates.append((entity, record_id, payload))
        self.record.update(payload)
        return dict(self.record, id=record_id)

    async def metadata(self, key):
        return self._metadata


# --- service tests ---

@pytest.mark.asyncio
async def test_update_mentor_whitelists_fields():
    client = FakeClient()
    await service.update_mentor(
        client, "m1",
        {"mentorStatus": "Inactive", "id": "hacked", "totalMentoringHours": 999, "name": "New Name"},
    )
    assert len(client.updates) == 1
    _, rid, payload = client.updates[0]
    assert rid == "m1"
    # only whitelisted editable fields survive
    assert payload == {"mentorStatus": "Inactive", "name": "New Name"}
    assert "id" not in payload and "totalMentoringHours" not in payload


@pytest.mark.asyncio
async def test_update_mentor_no_editable_changes_skips_update():
    client = FakeClient()
    await service.update_mentor(client, "m1", {"totalMentoringHours": 5, "id": "x"})
    assert client.updates == []  # nothing whitelisted -> no write
    assert client.gets  # still re-reads the record


# --- enum sanitization on save (a drifted value never blocks the save) ---

_HOW_HEARD_META = {"howDidYouHearAboutCBM": {"type": "enum", "options": ["Online Search", "Other"]}}


@pytest.mark.asyncio
async def test_update_mentor_drops_drifted_enum_and_warns():
    """A value the live CRM enum no longer offers is dropped (logged + a
    plain-language warning returned); the REST of the save still happens."""
    client = FakeClient(metadata=_HOW_HEARD_META)
    result = await service.update_mentor(
        client, "m1", {"howDidYouHearAboutCBM": "Online search", "name": "New Name"}
    )
    assert len(client.updates) == 1
    _, _, payload = client.updates[0]
    assert payload == {"name": "New Name"}  # the drifted enum never reaches the CRM
    assert len(result["warnings"]) == 1
    assert "How they heard about CBM" in result["warnings"][0]
    assert "Online search" in result["warnings"][0]


@pytest.mark.asyncio
async def test_update_mentor_multienum_keeps_valid_members():
    meta = {"industryExperience": {"type": "multiEnum", "options": ["Education", "Retail"]}}
    client = FakeClient(metadata=meta)
    result = await service.update_mentor(
        client, "m1", {"industryExperience": ["Education", "Gone Industry"]}
    )
    _, _, payload = client.updates[0]
    assert payload == {"industryExperience": ["Education"]}
    assert "Gone Industry" in result["warnings"][0]


@pytest.mark.asyncio
async def test_update_mentor_only_drifted_change_still_saves_cleanly():
    """If the only change was the drifted value, nothing is written but the
    save still succeeds with the warning (no 4xx/5xx to the user)."""
    client = FakeClient(metadata=_HOW_HEARD_META)
    result = await service.update_mentor(client, "m1", {"howDidYouHearAboutCBM": "SBA"})
    assert client.updates == []
    assert result["warnings"]


@pytest.mark.asyncio
async def test_update_mentor_enum_sanitize_fails_open():
    """Options unavailable => keep the value (never drop what can't be verified)."""

    class NoMeta(FakeClient):
        async def metadata(self, key):
            raise EspoError("metadata failed: HTTP 500")

    client = NoMeta()
    result = await service.update_mentor(client, "m1", {"howDidYouHearAboutCBM": "Other"})
    _, _, payload = client.updates[0]
    assert payload == {"howDidYouHearAboutCBM": "Other"}
    assert "warnings" not in result


def test_field_spec_layout():
    """Lock the requested detail-form layout."""
    by = {f["name"]: f for f in service.EDITABLE_FIELDS}
    # how-did-you-hear is a live-options enum (the CRM field is a real enum
    # now — a static list here drifted and 400'd a prod save 2026-07-11)
    assert by["howDidYouHearAboutCBM"]["type"] == "enum"
    assert "options" not in by["howDidYouHearAboutCBM"]
    assert "howDidYouHearAboutCBM" in service._ENUM_FIELDS
    # start date moved to Status; Dates tab renamed Departure (no more "Dates")
    assert by["mentorStartDate"]["group"] == "Status"
    assert by["departureDate"]["group"] == "Departure"
    assert by["departureReason"]["group"] == "Departure"
    assert not any(f["group"] == "Dates" for f in service.EDITABLE_FIELDS)
    # Status: status/type share a row, pause window on the line beneath them
    assert by["mentorStatus"]["row"] == "statustype" and by["mentorType"]["row"] == "statustype"
    # Employment status sits right next to the start date (Doug, 2026-09-01),
    # and lives on the linked Contact (the volunteer form's field).
    assert by["mentorStartDate"]["row"] == "startrow"
    assert by["cEmploymentStatus"]["row"] == "startrow"
    assert by["cEmploymentStatus"]["group"] == "Status"
    assert by["cEmploymentStatus"]["entity"] == service.CONTACT_ENTITY
    assert by["cEmploymentStatus"]["type"] == "enum"
    assert "options" not in by["cEmploymentStatus"]   # live options, never static
    assert "cEmploymentStatus" in service._CONTACT_ENUM_FIELDS
    assert "cEmploymentStatus" not in service._ENUM_FIELDS
    assert by["mentorPauseStartDate"]["group"] == "Status" and by["mentorPauseStartDate"]["row"] == "pause"
    assert by["mentorPauseEndDate"]["group"] == "Status" and by["mentorPauseEndDate"]["row"] == "pause"
    # Expertise carries industry experience, not the (removed) focus areas / sector
    assert by["industryExperience"]["group"] == "Expertise"
    assert "mentoringFocusAreas" not in by
    assert "industrySector" not in by
    # Compliance: checkboxes on the top row, dates on the bottom
    comp = [f for f in service.EDITABLE_FIELDS if f["group"] == "Compliance"]
    assert all(f["row"] == "checks" for f in comp if f["type"] == "bool")
    assert all(f["row"] == "dates" for f in comp if f["type"] == "date")


@pytest.mark.asyncio
async def test_get_mentor_selects_contact_info_foreign_fields():
    """The read-only summary card needs the Contact-mirrored foreign fields."""
    client = FakeClient()
    await service.get_mentor(client, "m1")
    _, _, select = client.gets[0]
    cols = select.split(",")
    for f in ("personalEmail", "contactPhone", "contactStreet", "contactCity", "postalCode"):
        assert f in cols
    # these stay read-only — never in the editable whitelist
    assert not (service.EDITABLE_NAMES & {"personalEmail", "contactPhone", "postalCode"})


# --- Contact tab: view + edit the linked Contact's info from the detail form ---

def test_contact_tab_field_spec():
    contact = [f for f in service.EDITABLE_FIELDS if f.get("entity") == service.CONTACT_ENTITY]
    assert {f["name"] for f in contact} == {
        "firstName", "lastName", "emailAddress", "phoneNumber",
        "addressStreet", "addressCity", "addressState", "addressPostalCode",
        "cLinkedInProfile", "cEmploymentStatus",
    }
    # LinkedIn (Profile tab) and employment status (Status tab) are
    # Contact-backed but deliberately shown elsewhere.
    assert all(
        f["group"] == "Contact" for f in contact
        if f["name"] not in ("cLinkedInProfile", "cEmploymentStatus")
    )
    by = {f["name"]: f for f in contact}
    assert by["cLinkedInProfile"]["group"] == "Profile"
    assert by["cEmploymentStatus"]["group"] == "Status"
    # Contact fields never leak into the CMentorProfile select/update whitelist,
    # but they ARE editable (accepted by the update endpoint).
    assert not (service.PROFILE_EDIT_NAMES & service.CONTACT_NAMES)
    assert service.CONTACT_NAMES <= service.EDITABLE_NAMES


class ContactClient(FakeClient):
    """A fake whose Contact record is distinct from the mentor profile."""

    def __init__(self, record=None, contact=None):
        super().__init__(record=record)
        self.contact = contact or {}

    async def get(self, entity, record_id, select=None):
        self.gets.append((entity, record_id, select))
        if entity == "Contact":
            return dict(self.contact, id=record_id)
        return dict(self.record, id=record_id)


@pytest.mark.asyncio
async def test_get_mentor_merges_linked_contact_fields():
    client = ContactClient(
        record={"id": "m1", "name": "Jane Mentor", "contactRecordId": "c1"},
        contact={"firstName": "Jane", "lastName": "Doe", "emailAddress": "jane@example.com",
                 "phoneNumber": "+12165551234", "addressCity": "Cleveland"},
    )
    rec = await service.get_mentor(client, "m1")
    assert rec["firstName"] == "Jane" and rec["lastName"] == "Doe"
    assert rec["emailAddress"] == "jane@example.com"
    assert rec["addressCity"] == "Cleveland"
    assert rec["addressStreet"] is None  # unset Contact fields render blank
    contact_get = [g for g in client.gets if g[0] == "Contact"][0]
    assert set(contact_get[2].split(",")) == service.CONTACT_NAMES


@pytest.mark.asyncio
async def test_get_mentor_without_contact_still_loads():
    client = FakeClient()  # record has no contactRecordId
    rec = await service.get_mentor(client, "m1")
    assert not [g for g in client.gets if g[0] == "Contact"]
    assert "firstName" not in rec


@pytest.mark.asyncio
async def test_update_mentor_routes_contact_fields_to_contact():
    client = ContactClient(record={"id": "m1", "name": "Jane", "contactRecordId": "c1"})
    await service.update_mentor(client, "m1", {
        "firstName": "Janet", "addressCity": "Cleveland",
        "phoneNumber": "(216) 555-1234",  # normalized to E.164 at the CRM boundary
        "mentorStatusNotes": "x",
    })
    profile_updates = [u for u in client.updates if u[0] == service.MENTOR_PROFILE]
    contact_updates = [u for u in client.updates if u[0] == "Contact"]
    assert profile_updates[0][2] == {"mentorStatusNotes": "x"}
    assert contact_updates[0] == ("Contact", "c1", {
        "firstName": "Janet", "addressCity": "Cleveland", "phoneNumber": "+12165551234",
    })


@pytest.mark.asyncio
async def test_contact_changes_without_linked_contact_fail_before_any_write():
    client = FakeClient()  # no contactRecordId
    with pytest.raises(service.MentorAdminError, match="no linked Contact"):
        await service.update_mentor(client, "m1", {"phoneNumber": "2165551234", "name": "New"})
    assert client.updates == []  # nothing half-saved — not even the profile part


@pytest.mark.asyncio
async def test_get_mentor_attaches_app_computed_client_counts():
    """The detail card shows the SAME counts as the roster grid — computed from
    CEngagement, not the CRM's buggy currentActiveClients/availableCapacity."""

    class Client(FakeClient):
        async def list(self, entity, **kwargs):
            assert entity == "CEngagement"
            return {"list": [
                {"mentorProfileId": "m1", "engagementStatus": "Active"},
                {"mentorProfileId": "m1", "engagementStatus": "Completed"},
                {"mentorProfileId": "other", "engagementStatus": "Active"},
            ]}

    client = Client(record={"id": "m1", "name": "Jane", "maximumClientCapacity": 5})
    rec = await service.get_mentor(client, "m1")
    assert rec["clientCounts"] == {
        "activeClients": 1, "assignedLast30": 0, "lifetimeClients": 2,
        "availableCapacity": 4, "maxCapacity": 5,
    }
    # The CRM-computed fields are no longer selected.
    _, _, select = client.gets[0]
    cols = select.split(",")
    assert "currentActiveClients" not in cols and "availableCapacity" not in cols


@pytest.mark.asyncio
async def test_get_mentor_counts_blank_when_engagements_unreadable():
    class Client(FakeClient):
        async def list(self, entity, **kwargs):
            raise EspoError("list CEngagement failed: HTTP 403 forbidden")

    client = Client(record={"id": "m1", "maximumClientCapacity": 3})
    rec = await service.get_mentor(client, "m1")
    cc = rec["clientCounts"]
    assert cc["activeClients"] is None and cc["lifetimeClients"] is None
    assert cc["availableCapacity"] is None
    assert cc["maxCapacity"] == 3  # the stored field still shows


class EntityMetaClient(FakeClient):
    """A fake whose metadata differs per entityDefs key."""

    def __init__(self, per_entity):
        super().__init__()
        self._per_entity = per_entity
        self.metadata_keys = []

    async def metadata(self, key):
        self.metadata_keys.append(key)
        return self._per_entity.get(key, {})


@pytest.mark.asyncio
async def test_field_options_reads_live_enums():
    client = EntityMetaClient({
        "entityDefs.CMentorProfile.fields": {
            "mentorStatus": {"type": "enum", "options": ["Active", "Inactive"]},
            "industryExperience": {"type": "multiEnum", "options": ["Finance", "Marketing"]},
            "name": {"type": "varchar"},  # not an enum -> excluded
        },
        "entityDefs.Contact.fields": {
            "cEmploymentStatus": {"type": "enum",
                                  "options": ["Yes, Full-time", "Yes, Part-time", "No"]},
        },
    })
    opts = await service.field_options(client)
    assert opts["mentorStatus"] == ["Active", "Inactive"]
    assert opts["industryExperience"] == ["Finance", "Marketing"]
    # Contact-entity enums are read from CONTACT metadata, not CMentorProfile's.
    assert opts["cEmploymentStatus"] == ["Yes, Full-time", "Yes, Part-time", "No"]
    assert "name" not in opts
    assert "entityDefs.Contact.fields" in client.metadata_keys


@pytest.mark.asyncio
async def test_update_mentor_routes_and_sanitizes_employment_status():
    """cEmploymentStatus writes to the linked Contact, and a drifted value is
    dropped with a warning instead of 400ing the save."""
    client = EntityMetaClient({
        "entityDefs.Contact.fields": {
            "cEmploymentStatus": {"type": "enum", "options": ["No"]},
        },
    })
    client.record = {"id": "m1", "contactRecordId": "c9"}
    res = await service.update_mentor(client, "m1", {"cEmploymentStatus": "No"})
    assert ("Contact", "c9", {"cEmploymentStatus": "No"}) in client.updates
    assert res.get("warnings", []) == [] or "warnings" not in res or not res["warnings"]

    drifted = EntityMetaClient({
        "entityDefs.Contact.fields": {
            "cEmploymentStatus": {"type": "enum", "options": ["No"]},
        },
    })
    drifted.record = {"id": "m1", "contactRecordId": "c9"}
    res = await service.update_mentor(
        drifted, "m1", {"cEmploymentStatus": "Yes, Full-time"}
    )
    # The drifted value was dropped -> no Contact write at all, one warning.
    assert not [u for u in drifted.updates if u[0] == "Contact"]
    assert any("Employment status" in w for w in res["warnings"])


# --- data-structure completeness ---

class CompletenessClient:
    """Returns a Contact with a given assignedUserId / assignedUsersIds
    (for the Active checks). Contact uses the collaborators field since
    2026-07-16, so the check must accept either shape."""
    def __init__(self, contact_user=None, contact_multi=None):
        self.contact_user = contact_user
        self.contact_multi = contact_multi or []

    async def get(self, entity, record_id, select=None):
        return {"id": record_id, "assignedUserId": self.contact_user,
                "assignedUsersIds": self.contact_multi}


def _complete_rec(**over):
    # NB: background check is deliberately NOT set here — it is optional, so a rec
    # without it must still be Complete.
    rec = {
        "contactRecordId": "c1", "assignedUserId": "u1", "mentorStatus": "Active",
        "cbmEmail": "jane.doe@cbmentors.org",
        "ethicsAgreementAccepted": True,
        "trainingCompleted": True, "termsAccepted": True,
    }
    rec.update(over)
    return rec


@pytest.mark.asyncio
async def test_completeness_complete_active():
    r = await service.check_completeness(CompletenessClient(contact_user="u1"), _complete_rec())
    assert r == {"status": "Complete", "issues": []}


@pytest.mark.asyncio
async def test_completeness_missing_signoff_flag():
    r = await service.check_completeness(CompletenessClient("u1"), _complete_rec(trainingCompleted=False))
    assert r["status"] == "Incomplete" and any("training" in i for i in r["issues"])


@pytest.mark.asyncio
async def test_completeness_no_contact_record():
    r = await service.check_completeness(CompletenessClient(), _complete_rec(contactRecordId=None, mentorStatus="Candidate"))
    assert r["status"] == "Incomplete" and any("Contact" in i for i in r["issues"])


@pytest.mark.asyncio
async def test_completeness_active_requires_user_on_member_and_contact():
    # member has no user
    r = await service.check_completeness(CompletenessClient("u1"), _complete_rec(assignedUserId=None))
    assert r["status"] == "Incomplete" and any("no User assigned to the mentor" in i for i in r["issues"])
    # contact assigned to a different user
    r2 = await service.check_completeness(CompletenessClient("uX"), _complete_rec())
    assert r2["status"] == "Incomplete" and any("different User" in i for i in r2["issues"])
    # contact has no user
    r3 = await service.check_completeness(CompletenessClient(None), _complete_rec())
    assert r3["status"] == "Incomplete" and any("no User assigned to the Contact" in i for i in r3["issues"])


@pytest.mark.asyncio
async def test_completeness_accepts_contact_collaborators_shape():
    """Contact was switched to Multiple Assigned Users (2026-07-16): the single
    assignedUserId reads null even when the contact is assigned. Membership in
    assignedUsersIds must count — this was the 'every mentor reads Incomplete:
    no User assigned to the Contact' regression."""
    # mentor's user only in the multi list (possibly alongside a co-mentor)
    r = await service.check_completeness(
        CompletenessClient(None, contact_multi=["u-co", "u1"]), _complete_rec())
    assert r == {"status": "Complete", "issues": []}
    # multi list populated but the mentor's user is not in it
    r2 = await service.check_completeness(
        CompletenessClient(None, contact_multi=["u-other"]), _complete_rec())
    assert r2["status"] == "Incomplete" and any("different User" in i for i in r2["issues"])


@pytest.mark.asyncio
async def test_completeness_contact_read_failure_reports_once():
    """An unreadable Contact reports the read failure — not a bogus
    'no User assigned to the Contact' on top of it."""
    class Failing:
        async def get(self, entity, record_id, select=None):
            raise RuntimeError("403 denied")

    r = await service.check_completeness(Failing(), _complete_rec())
    assert r["status"] == "Incomplete"
    assert any("could not read the Contact" in i for i in r["issues"])
    assert not any("no User assigned to the Contact" in i for i in r["issues"])


@pytest.mark.asyncio
async def test_completeness_active_requires_cbm_email():
    r = await service.check_completeness(CompletenessClient("u1"), _complete_rec(cbmEmail=""))
    assert r["status"] == "Incomplete" and any("CBM email" in i for i in r["issues"])


@pytest.mark.asyncio
async def test_completeness_ignores_public_profile():
    # publicProfile is not part of completeness: on, with no About/expertise, a
    # record with the required flags is still Complete.
    r = await service.check_completeness(CompletenessClient("u1"), _complete_rec(
        publicProfile=True, aboutMentor="<p></p>", areaOfExpertise=[]))
    assert r == {"status": "Complete", "issues": []}


@pytest.mark.asyncio
async def test_completeness_background_check_optional():
    # Background check false (or absent) must NOT make a record Incomplete.
    r = await service.check_completeness(CompletenessClient("u1"), _complete_rec(
        backgroundCheckCompleted=False))
    assert r == {"status": "Complete", "issues": []}
    joined = " ".join(r["issues"])
    assert "background check" not in joined


@pytest.mark.asyncio
async def test_completeness_non_active_ignores_user_links():
    # Not Active -> user/contact-user not required; flags + contact still are.
    r = await service.check_completeness(CompletenessClient(), _complete_rec(mentorStatus="Candidate", assignedUserId=None))
    assert r == {"status": "Complete", "issues": []}


class _RecordStatusClient:
    def __init__(self):
        self.updates = []

    async def update(self, entity, record_id, payload):
        self.updates.append((entity, record_id, payload))
        return {"id": record_id}


@pytest.mark.asyncio
async def test_sync_record_status_writes_on_change():
    c = _RecordStatusClient()
    out = await service.sync_record_status(c, "m1", {"recordStatus": "Incomplete"}, "Complete")
    assert out == "Complete"
    assert c.updates == [("CMentorProfile", "m1", {"recordStatus": "Complete"})]


@pytest.mark.asyncio
async def test_sync_record_status_noop_when_unchanged():
    c = _RecordStatusClient()
    out = await service.sync_record_status(c, "m1", {"recordStatus": "Complete"}, "Complete")
    assert out == "Complete" and c.updates == []


@pytest.mark.asyncio
async def test_sync_record_status_preserves_manual_duplicate():
    c = _RecordStatusClient()
    out = await service.sync_record_status(c, "m1", {"recordStatus": "Duplicate"}, "Incomplete")
    assert out == "Duplicate" and c.updates == []


# --- approval -> user provisioning ---

class ProvisionClient:
    """Captures get/update/create/find_one/list for the approval flow."""

    def __init__(self, *, profile=None, contact=None, team={"id": "team1", "name": "Mentor Team"},
                 existing_users=frozenset()):
        self.profile = profile or {
            "id": "m1", "name": "Jane Doe", "mentorStatus": "Candidate",
            "assignedUserId": None, "cbmEmail": "", "contactRecordId": "c1",
        }
        self.contact = contact or {"id": "c1", "firstName": "Jane", "lastName": "Doe"}
        self.team = team
        self.existing_users = existing_users
        self.created = []
        self.updates = []

    async def get(self, entity, record_id, select=None):
        if entity == "Contact":
            return dict(self.contact)
        return dict(self.profile, id=record_id)

    async def update(self, entity, record_id, payload):
        self.updates.append((entity, record_id, payload))
        self.profile.update(payload)
        return dict(self.profile, id=record_id)

    async def create(self, entity, payload):
        self.created.append((entity, payload))
        return {"id": "user-new"}

    async def find_one(self, entity, attribute, value, select="id"):
        if entity == "Team":
            return self.team
        if entity == "User":
            return {"id": "u-x"} if value in self.existing_users else None
        return None

    async def list(self, entity, **kwargs):
        return {"list": [self.team] if (entity == "Team" and self.team) else []}


def _link_update(c):
    return next(u[2] for u in c.updates if u[2].get("assignedUserId"))


def _afactory(c):
    """An async factory that yields the given fake client (mirrors the router)."""
    async def f():
        return c
    return f


def test_cbm_email_for():
    assert service.cbm_email_for("Mary Jane", "O'Brien") == "maryjane.obrien@cbmentors.org"
    assert service.cbm_email_for("", "") == "mentor@cbmentors.org"


@pytest.mark.asyncio
async def test_approval_provisions_user():
    c = ProvisionClient()
    result = await service.update_mentor(c, "m1", {"mentorStatus": "Approved"}, team_name="Mentor Team", admin_client_factory=_afactory(c))
    assert len(c.created) == 1
    entity, payload = c.created[0]
    assert entity == "User"
    assert payload["userName"] == "jane.doe@cbmentors.org"
    assert payload["emailAddress"] == "jane.doe@cbmentors.org"
    assert payload["type"] == "regular" and payload["isActive"] is True
    assert payload["teamsIds"] == ["team1"] and payload["defaultTeamId"] == "team1"
    assert payload["sendAccessInfo"] is True
    link = _link_update(c)
    assert link["assignedUserId"] == "user-new"
    # Write BOTH the single and collaborators link so it persists on prod
    # (CMentorProfile.assignedUser is disabled there — assignedUsers is used).
    assert link["assignedUsersIds"] == ["user-new"]
    # cbmEmail is written BEFORE the User is created (P2, reliability review
    # 2026-07-17) — a failed link write can no longer defeat the reuse guard
    # into minting jane.doe2@… on the next save.
    email_writes = [u[2] for u in c.updates if "cbmEmail" in u[2]]
    assert email_writes and email_writes[0]["cbmEmail"] == "jane.doe@cbmentors.org"
    assert result["provision"] == {
        "ok": True, "userId": "user-new", "userName": "jane.doe@cbmentors.org",
        "email": "jane.doe@cbmentors.org", "team": "Mentor Team", "reused": False,
    }


@pytest.mark.asyncio
async def test_cbm_email_persisted_before_user_creation():
    """P2 duplicate-User fix: the profile carries cbmEmail before any User
    exists, so a crash/failed link write after the create still leaves the
    reuse guard armed for the next save."""

    class OrderedClient(ProvisionClient):
        def __init__(self):
            super().__init__()
            self.log: list[str] = []

        async def update(self, entity, record_id, payload):
            if "cbmEmail" in payload:
                self.log.append("write-cbmEmail")
            return await super().update(entity, record_id, payload)

        async def create(self, entity, payload):
            self.log.append(f"create-{entity}")
            return await super().create(entity, payload)

    c = OrderedClient()
    await service.update_mentor(
        c, "m1", {"mentorStatus": "Approved"},
        team_name="Mentor Team", admin_client_factory=_afactory(c),
    )
    assert "write-cbmEmail" in c.log and "create-User" in c.log
    assert c.log.index("write-cbmEmail") < c.log.index("create-User")


@pytest.mark.asyncio
async def test_provision_reuses_existing_login_no_duplicate():
    """A mentor whose cbmEmail is already set and whose CBM User already exists
    must be LINKED to that User — never get a duplicate (jane.doe2@…) created."""
    c = ProvisionClient(
        profile={"id": "m1", "name": "Jane Doe", "mentorStatus": "Candidate",
                 "assignedUserId": None, "cbmEmail": "jane.doe@cbmentors.org",
                 "contactRecordId": "c1"},
        existing_users={"jane.doe@cbmentors.org"},
    )
    result = await service.update_mentor(
        c, "m1", {"mentorStatus": "Active"},
        team_name="Mentor Team", admin_client_factory=_afactory(c),
    )
    assert c.created == []                      # no new User created
    link = _link_update(c)
    assert link["assignedUserId"] == "u-x"      # the EXISTING user
    assert link["assignedUsersIds"] == ["u-x"]  # both fields, for prod
    assert result["provision"]["reused"] is True
    assert result["provision"]["userId"] == "u-x"


@pytest.mark.asyncio
async def test_no_admin_client_means_no_provisioning():
    """Without a privileged client, approval never tries to create a user — but
    it reports that provisioning is disabled so the UI can say so."""
    c = ProvisionClient()
    res = await service.update_mentor(c, "m1", {"mentorStatus": "Approved"}, team_name="Mentor Team")
    assert c.created == []
    assert res["provision"] == {
        "ok": False, "disabled": True,
        "error": "mentor provisioning is disabled on this server",
    }


@pytest.mark.asyncio
async def test_approval_skips_when_user_already_linked():
    c = ProvisionClient(profile={"id": "m1", "name": "Jane Doe", "mentorStatus": "Candidate",
                                 "assignedUserId": "u9", "cbmEmail": "", "contactRecordId": "c1"})
    res = await service.update_mentor(c, "m1", {"mentorStatus": "Approved"}, team_name="Mentor Team", admin_client_factory=_afactory(c))
    assert c.created == [] and "provision" not in res


@pytest.mark.asyncio
async def test_non_provisioning_status_does_not_provision():
    # A status that isn't Approved or Active never provisions.
    c = ProvisionClient()
    await service.update_mentor(c, "m1", {"mentorStatus": "Inactive"}, team_name="Mentor Team", admin_client_factory=_afactory(c))
    assert c.created == []


@pytest.mark.asyncio
async def test_active_without_user_provisions():
    # Set straight to Active (skipping Approved) with no user -> provisions.
    c = ProvisionClient()
    res = await service.update_mentor(c, "m1", {"mentorStatus": "Active"}, team_name="Mentor Team", admin_client_factory=_afactory(c))
    assert len(c.created) == 1 and res["provision"]["ok"] is True


@pytest.mark.asyncio
async def test_already_approved_without_user_provisions_on_resave():
    # Recovery: a mentor left Approved by a failed prior attempt (no user) gets
    # provisioned on the next save even if this save re-sends the same status.
    c = ProvisionClient(profile={"id": "m1", "name": "Jane Doe", "mentorStatus": "Approved",
                                 "assignedUserId": None, "cbmEmail": "", "contactRecordId": "c1"})
    res = await service.update_mentor(c, "m1", {"mentorStatus": "Approved"}, team_name="Mentor Team", admin_client_factory=_afactory(c))
    assert len(c.created) == 1 and res["provision"]["ok"] is True


@pytest.mark.asyncio
async def test_already_approved_provisions_on_unrelated_field_save():
    # Recovery via a non-status edit (the real-world case): mentor already
    # Approved, no user, save only changes cbmEmail -> still provisions.
    c = ProvisionClient(profile={"id": "m1", "name": "Jane Doe", "mentorStatus": "Approved",
                                 "assignedUserId": None, "cbmEmail": "", "contactRecordId": "c1"})
    res = await service.update_mentor(c, "m1", {"description": "note"}, team_name="Mentor Team", admin_client_factory=_afactory(c))
    assert len(c.created) == 1 and res["provision"]["ok"] is True


# --- Google Workspace mailbox gate + creation ---

class FakeDirectory:
    """A stand-in for core.google_directory.GoogleDirectory. ``status`` is the
    mailbox state; after a create_user() call it flips to EXISTS (so polling
    succeeds), unless ``create_error`` is set or ``stays_missing`` is True.
    ``group_error`` makes the group-membership add fail."""

    def __init__(self, status, *, create_error=None, stays_missing=False, group_error=None):
        self._status = status
        self.create_error = create_error
        self.stays_missing = stays_missing
        self.group_error = group_error
        self.created = []
        self.group_adds = []

    async def add_group_member(self, group_email, member_email):
        from core.google_directory import GoogleDirectoryError
        if self.group_error:
            raise GoogleDirectoryError(self.group_error)
        self.group_adds.append((group_email, member_email))

    async def is_group_member(self, group_email, member_email):
        return (group_email, member_email) in self.group_adds

    async def mailbox_status(self, email):
        return self._status

    async def create_user(self, primary_email, first, last, *, recovery_email, temp_password):
        from core.google_directory import GoogleDirectoryError
        if self.create_error:
            raise GoogleDirectoryError(self.create_error)
        self.created.append({"email": primary_email, "recovery": recovery_email, "password": temp_password})
        if not self.stays_missing:
            from core.google_directory import MailboxStatus
            self._status = MailboxStatus.EXISTS


async def _drain(gen):
    return [ev async for ev in gen]


@pytest.mark.asyncio
async def test_missing_mailbox_blocks_when_create_disabled():
    # Inline update_mentor never creates; a missing mailbox still blocks.
    from core.google_directory import MailboxStatus
    c = ProvisionClient()
    res = await service.update_mentor(
        c, "m1", {"mentorStatus": "Approved"}, team_name="Mentor Team",
        admin_client_factory=_afactory(c), directory=FakeDirectory(MailboxStatus.MISSING),
    )
    assert c.created == []  # the EspoCRM User is NOT created
    assert res["provision"]["ok"] is False
    assert "does not exist" in res["provision"]["error"].lower()


@pytest.mark.asyncio
async def test_existing_mailbox_allows_provisioning():
    from core.google_directory import MailboxStatus
    c = ProvisionClient()
    res = await service.update_mentor(
        c, "m1", {"mentorStatus": "Approved"}, team_name="Mentor Team",
        admin_client_factory=_afactory(c), directory=FakeDirectory(MailboxStatus.EXISTS),
    )
    assert len(c.created) == 1 and res["provision"]["ok"] is True


@pytest.mark.asyncio
async def test_unknown_mailbox_fails_open():
    # An inconclusive check must NOT block — a Google outage can't freeze approvals.
    from core.google_directory import MailboxStatus
    c = ProvisionClient()
    res = await service.update_mentor(
        c, "m1", {"mentorStatus": "Approved"}, team_name="Mentor Team",
        admin_client_factory=_afactory(c), directory=FakeDirectory(MailboxStatus.UNKNOWN),
    )
    assert len(c.created) == 1 and res["provision"]["ok"] is True


# --- streaming provisioning generator (the live status window) ---

async def _noop_sleep(_seconds):
    return None


@pytest.mark.asyncio
async def test_steps_existing_mailbox_sequence():
    from core.google_directory import MailboxStatus
    c = ProvisionClient()
    events = await _drain(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team",
        directory=FakeDirectory(MailboxStatus.EXISTS), create_mailbox=True, sleep=_noop_sleep,
    ))
    steps = [(e["step"], e["status"]) for e in events]
    assert ("mailbox", "done") in steps
    assert ("login", "done") in steps
    assert events[-1]["step"] == "done"
    assert events[-1]["result"]["userName"] == "jane.doe@cbmentors.org"
    assert len(c.created) == 1  # EspoCRM User created


@pytest.mark.asyncio
async def test_steps_missing_creates_then_provisions():
    from core.google_directory import MailboxStatus
    c = ProvisionClient(contact={"id": "c1", "firstName": "Jane", "lastName": "Doe",
                                 "emailAddress": "jane.personal@example.com"})
    d = FakeDirectory(MailboxStatus.MISSING)
    events = await _drain(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team",
        directory=d, create_mailbox=True, poll_seconds=1, poll_timeout=5, sleep=_noop_sleep,
    ))
    # the mailbox was created with the personal email as recovery
    assert d.created and d.created[0]["recovery"] == "jane.personal@example.com"
    assert d.created[0]["email"] == "jane.doe@cbmentors.org"
    # provisioning completed; the final result advertises the new mailbox + temp pw
    final = events[-1]
    assert final["step"] == "done"
    assert final["result"]["mailboxCreated"] is True
    assert final["result"]["tempPassword"]
    assert len(c.created) == 1


@pytest.mark.asyncio
async def test_steps_create_failure_stops_before_espo_user():
    from core.google_directory import MailboxStatus
    c = ProvisionClient()
    d = FakeDirectory(MailboxStatus.MISSING, create_error="license exhausted")
    events = await _drain(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team",
        directory=d, create_mailbox=True, sleep=_noop_sleep,
    ))
    assert events[-1]["status"] == "error"
    assert "license exhausted" in events[-1]["message"]
    assert c.created == []  # never reached EspoCRM User creation


@pytest.mark.asyncio
async def test_steps_created_but_not_active_reports_pending():
    from core.google_directory import MailboxStatus
    c = ProvisionClient()
    d = FakeDirectory(MailboxStatus.MISSING, stays_missing=True)  # never becomes active
    events = await _drain(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team",
        directory=d, create_mailbox=True, poll_seconds=1, poll_timeout=3, sleep=_noop_sleep,
    ))
    assert d.created  # the create was attempted
    assert events[-1]["status"] == "error"
    assert "not active yet" in events[-1]["message"]
    assert events[-1].get("mailboxCreated") is True
    assert c.created == []  # login deferred to a later save


# --- Accepted-Provisional: the email account, the group, the status advance ---
# Two provisioning events (Doug's ruling 2026-08-17): the Google account is made
# at Accepted-Provisional and the record then moves to Provisional; the EspoCRM
# login still waits for Approved/Active.

GROUP = "allmembers@cbmentors.org"


def _provisional_client(status=service.STATUS_ACCEPTED_PROVISIONAL, **kw):
    profile = {
        "id": "m1", "name": "Jane Doe", "mentorStatus": status,
        "assignedUserId": None, "cbmEmail": "", "contactRecordId": "c1",
    }
    profile.update(kw)
    return ProvisionClient(profile=profile)


def _status_writes(c):
    return [u[2]["mentorStatus"] for u in c.updates if "mentorStatus" in u[2]]


@pytest.mark.asyncio
async def test_accepted_provisional_creates_account_group_and_advances_status():
    from core.google_directory import MailboxStatus
    c = _provisional_client()
    d = FakeDirectory(MailboxStatus.MISSING)
    events = await _drain(service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=d, create_mailbox=True,
        members_group=GROUP, poll_seconds=1, poll_timeout=5, sleep=_noop_sleep,
    ))
    # the Google account was created and joined the group
    assert d.created and d.created[0]["email"] == "jane.doe@cbmentors.org"
    assert d.group_adds == [(GROUP, "jane.doe@cbmentors.org")]
    # NO EspoCRM login — that is the approval event, not this one
    assert c.created == []
    # the address is stored, and the record advanced
    assert c.profile["cbmEmail"] == "jane.doe@cbmentors.org"
    assert _status_writes(c) == [service.STATUS_PROVISIONAL]
    final = events[-1]
    assert final["step"] == "done"
    assert final["result"]["statusAdvanced"] is True
    assert final["result"]["mentorStatus"] == service.STATUS_PROVISIONAL
    assert final["result"]["tempPassword"]  # relayed to the mentor by a human
    assert final["result"]["groupAdded"] is True


@pytest.mark.asyncio
async def test_accepted_provisional_existing_mailbox_advances_without_creating():
    """An admin who made the mailbox by hand still gets the status advance — the
    signal is "the account exists", not "we made it"."""
    from core.google_directory import MailboxStatus
    c = _provisional_client()
    d = FakeDirectory(MailboxStatus.EXISTS)
    events = await _drain(service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=d, create_mailbox=True,
        members_group=GROUP, sleep=_noop_sleep,
    ))
    assert d.created == []                       # nothing created
    assert d.group_adds == [(GROUP, "jane.doe@cbmentors.org")]
    assert _status_writes(c) == [service.STATUS_PROVISIONAL]
    assert events[-1]["result"]["statusAdvanced"] is True
    assert "tempPassword" not in events[-1]["result"]


@pytest.mark.asyncio
async def test_accepted_provisional_unknown_mailbox_leaves_the_status_alone():
    """The mailbox check fails OPEN for the login flow, but an unverifiable
    account must never be recorded as existing: no status write, no group add."""
    from core.google_directory import MailboxStatus
    c = _provisional_client()
    d = FakeDirectory(MailboxStatus.UNKNOWN)
    events = await _drain(service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=d, create_mailbox=True,
        members_group=GROUP, sleep=_noop_sleep,
    ))
    assert _status_writes(c) == []
    assert d.group_adds == []
    assert c.profile["cbmEmail"] == ""           # nothing asserted about the account
    assert events[-1]["result"]["statusAdvanced"] is False


@pytest.mark.asyncio
async def test_accepted_provisional_inactive_mailbox_does_not_advance():
    """Created but not live yet: the run stops, the status stays, and the temp
    password still reaches the screen so nothing is lost on the retry."""
    from core.google_directory import MailboxStatus
    c = _provisional_client()
    d = FakeDirectory(MailboxStatus.MISSING, stays_missing=True)
    events = await _drain(service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=d, create_mailbox=True,
        members_group=GROUP, poll_seconds=1, poll_timeout=3, sleep=_noop_sleep,
    ))
    assert d.created and d.group_adds == []
    assert _status_writes(c) == []
    assert events[-1]["status"] == "error"
    assert events[-1].get("tempPassword")


@pytest.mark.asyncio
async def test_accepted_provisional_missing_mailbox_with_create_off_explains_itself():
    from core.google_directory import MailboxStatus
    c = _provisional_client()
    events = await _drain(service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=FakeDirectory(MailboxStatus.MISSING),
        create_mailbox=False, members_group=GROUP, sleep=_noop_sleep,
    ))
    assert events[-1]["status"] == "error"
    # the login flow's "before approving this mentor" wording would be nonsense here
    assert "Create missing mailboxes" in events[-1]["message"]
    assert _status_writes(c) == []


@pytest.mark.asyncio
async def test_no_directory_configured_cannot_create_an_account():
    c = _provisional_client()
    events = await _drain(service.provision_mentor_email_steps(c, "m1", directory=None))
    assert events[-1]["status"] == "error"
    assert "isn't configured" in events[-1]["message"]
    assert _status_writes(c) == []


@pytest.mark.asyncio
async def test_provisional_recovery_run_writes_no_status():
    """A mentor already at Provisional whose account went missing: re-run the
    account steps, but there is no status left to advance."""
    from core.google_directory import MailboxStatus
    c = _provisional_client(status=service.STATUS_PROVISIONAL)
    d = FakeDirectory(MailboxStatus.MISSING)
    events = await _drain(service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=d, create_mailbox=True,
        members_group=GROUP, advance_status=False,
        poll_seconds=1, poll_timeout=5, sleep=_noop_sleep,
    ))
    assert d.created and _status_writes(c) == []
    assert events[-1]["result"]["statusAdvanced"] is False


@pytest.mark.asyncio
async def test_login_flow_never_demotes_to_provisional():
    """A mentor jumping straight from Accepted-Provisional to Approved gets a
    login — and MUST NOT be moved back to Provisional by the account stage."""
    from core.google_directory import MailboxStatus
    c = _provisional_client(status=service.STATUS_ACCEPTED_PROVISIONAL)
    events = await _drain(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team",
        directory=FakeDirectory(MailboxStatus.EXISTS), create_mailbox=True,
        members_group=GROUP, sleep=_noop_sleep,
    ))
    assert len(c.created) == 1                   # the login WAS created
    assert _status_writes(c) == []               # nothing touched the status
    assert events[-1]["result"]["userName"] == "jane.doe@cbmentors.org"


@pytest.mark.asyncio
async def test_group_failure_is_never_fatal():
    """All Members is a distribution list, not the account's existence: the run
    reports the failure, advances the status, and (on approval) still logs in."""
    from core.google_directory import MailboxStatus
    c = _provisional_client()
    d = FakeDirectory(MailboxStatus.EXISTS, group_error="not authorized")
    events = await _drain(service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=d, create_mailbox=True,
        members_group=GROUP, sleep=_noop_sleep,
    ))
    assert ("group", "error") in [(e.get("step"), e.get("status")) for e in events]
    assert events[-1]["step"] == "done"          # the run still completed
    assert events[-1]["result"]["groupAdded"] is False
    assert _status_writes(c) == [service.STATUS_PROVISIONAL]

    c2 = ProvisionClient()
    await _drain(service.provision_mentor_user_steps(
        c2, c2, "m1", team_name="Mentor Team",
        directory=FakeDirectory(MailboxStatus.EXISTS, group_error="not authorized"),
        create_mailbox=True, members_group=GROUP, sleep=_noop_sleep,
    ))
    assert len(c2.created) == 1                  # the login is unaffected


@pytest.mark.asyncio
async def test_no_group_configured_skips_the_group_step():
    from core.google_directory import MailboxStatus
    c = _provisional_client()
    d = FakeDirectory(MailboxStatus.EXISTS)
    events = await _drain(service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=d, create_mailbox=True,
        members_group="", sleep=_noop_sleep,
    ))
    assert d.group_adds == []
    assert [e for e in events if e.get("step") == "group"] == []
    assert "groupAdded" not in events[-1]["result"]
    assert _status_writes(c) == [service.STATUS_PROVISIONAL]


@pytest.mark.asyncio
async def test_status_advance_skipped_when_the_crm_has_no_provisional_option():
    """The two CRMs drift: a missing status option is a note, not a 400 that
    would read as a failed provisioning."""
    from core.google_directory import MailboxStatus

    class NoProvisionalClient(ProvisionClient):
        async def metadata(self, key):
            return {"mentorStatus": {"options": ["Candidate", "Approved", "Active"]}}

    c = NoProvisionalClient(profile={
        "id": "m1", "name": "Jane Doe", "mentorStatus": service.STATUS_ACCEPTED_PROVISIONAL,
        "assignedUserId": None, "cbmEmail": "", "contactRecordId": "c1",
    })
    events = await _drain(service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=FakeDirectory(MailboxStatus.EXISTS),
        create_mailbox=True, sleep=_noop_sleep,
    ))
    assert _status_writes(c) == []
    assert events[-1]["step"] == "done"          # the account itself succeeded
    assert events[-1]["result"]["statusAdvanced"] is False


# --- #118: a slow CRM while creating the login ---
# On 12-15-26 the Association's CRM saved the User, then spent a minute failing
# to send its welcome email; the 20-second read timeout fired and the run
# reported a bare ReadTimeout, leaving the login unlinked and the mailbox's
# temporary password unshown.

class SlowCreateClient(ProvisionClient):
    """``create("User")`` raises a transport error. ``saved`` says whether the
    CRM kept the User anyway (found by user name afterwards); ``lookup_error``
    makes every User lookup after the create fail too."""

    def __init__(self, *, saved=True, lookup_error=False, **kw):
        super().__init__(**kw)
        self.saved = saved
        self.lookup_error = lookup_error
        self.create_attempted = False
        self.user_lookups = []

    async def create(self, entity, payload):
        from core.espo import EspoTransportError
        self.create_attempted = True
        self.created.append((entity, payload))
        if self.saved:
            self.existing_users = set(self.existing_users) | {payload["userName"]}
        raise EspoTransportError(
            "create User failed: could not reach the CRM (crm.example.org): ReadTimeout: "
        )

    async def find_one(self, entity, attribute, value, select="id"):
        if entity == "User":
            self.user_lookups.append(value)
            if self.lookup_error and self.create_attempted:
                from core.espo import EspoTransportError
                raise EspoTransportError("get User failed: could not reach the CRM")
            return {"id": "user-late"} if value in self.existing_users else None
        return await super().find_one(entity, attribute, value, select)


def _creds_client(cls=ProvisionClient, **kw):
    return cls(contact={"id": "c1", "firstName": "Jane", "lastName": "Doe",
                        "emailAddress": "jane.personal@example.com"}, **kw)


async def _run_with_new_mailbox(c):
    from core.google_directory import MailboxStatus
    return await _drain(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team",
        directory=FakeDirectory(MailboxStatus.MISSING), create_mailbox=True,
        poll_seconds=1, poll_timeout=5, sleep=_noop_sleep,
    ))


@pytest.mark.asyncio
async def test_a_welcome_email_is_never_reported_as_sent():
    """The CRM makes the login and only logs that its email was refused, as at
    Boston on 12-03-26 (#97), so the window may not say the email was sent."""
    events = await _run_with_new_mailbox(_creds_client(ProvisionClient))
    said = [e["message"] for e in events if e["step"] == "login" and e["status"] == "done"][-1]
    assert "sent a welcome email" not in said
    assert "does not report whether the email went" in said and "Ask the mentor whether it arrived" in said


@pytest.mark.asyncio
async def test_create_timeout_finds_the_saved_login_and_links_it():
    c = _creds_client(SlowCreateClient, saved=True)
    events = await _run_with_new_mailbox(c)
    final = events[-1]
    assert final["step"] == "done"
    assert final["result"]["userId"] == "user-late"
    assert final["result"]["recovered"] is True and final["result"]["reused"] is False
    # the temp password still reaches the browser on the done step
    assert final["result"]["mailboxCreated"] is True and final["result"]["tempPassword"]
    link = _link_update(c)
    assert link["assignedUserId"] == "user-late" and link["assignedUsersIds"] == ["user-late"]
    login_done = [e for e in events if e["step"] == "login" and e["status"] == "done"][-1]
    assert "answered too slowly" in login_done["message"]
    assert "welcome email may not have been sent" in login_done["message"]
    assert not any(e["status"] == "error" for e in events)
    assert len(c.created) == 1  # never a second create


@pytest.mark.asyncio
async def test_create_timeout_with_no_login_found_says_it_may_have_been_made():
    c = _creds_client(SlowCreateClient, saved=False)
    events = await _run_with_new_mailbox(c)
    last = events[-1]
    assert last["step"] == "login" and last["status"] == "error"
    assert "may have been made" in last["message"]
    assert "saving links it" in last["message"]
    assert not last["message"].startswith("ReadTimeout")
    # the mailbox this run created: its password is not lost
    assert last["mailboxCreated"] is True and last["tempPassword"]
    assert last["email"] == "jane.doe@cbmentors.org"
    assert last["recoveryEmail"] == "jane.personal@example.com"
    assert not any("assignedUserId" in u[2] for u in c.updates)


@pytest.mark.asyncio
async def test_create_timeout_and_failed_lookup_reports_the_same_way():
    c = _creds_client(SlowCreateClient, saved=True, lookup_error=True)
    events = await _run_with_new_mailbox(c)
    last = events[-1]
    assert last["status"] == "error" and "may have been made" in last["message"]
    assert last["tempPassword"]
    assert len(c.created) == 1


@pytest.mark.asyncio
async def test_create_timeout_recovered_login_still_meets_the_reuse_guard(monkeypatch):
    from core import login_guard
    monkeypatch.setattr(login_guard, "enabled", lambda: True)

    async def other(_client, _mentor_id, _user_id):
        return {"id": "m-other", "name": "Other Mentor"}

    monkeypatch.setattr(login_guard, "refuse_login_reuse", other)
    c = _creds_client(SlowCreateClient, saved=True)
    events = await _run_with_new_mailbox(c)
    last = events[-1]
    assert last["status"] == "error" and "already linked to another mentor profile" in last["message"]
    assert last["tempPassword"]
    assert not any("assignedUserId" in u[2] for u in c.updates)


@pytest.mark.asyncio
async def test_login_error_after_a_new_mailbox_carries_the_temp_password():
    """Any login error after this run made the mailbox carries what the done
    step would have: the password exists nowhere else."""

    class RefusingClient(ProvisionClient):
        async def create(self, entity, payload):
            raise EspoError("create User failed: HTTP 400")

    c = _creds_client(RefusingClient)
    events = await _run_with_new_mailbox(c)
    last = events[-1]
    assert last["step"] == "login" and last["status"] == "error"
    assert last["mailboxCreated"] is True and last["tempPassword"]
    assert last["email"] == "jane.doe@cbmentors.org"


@pytest.mark.asyncio
async def test_login_error_without_a_new_mailbox_carries_no_password():
    from core.google_directory import MailboxStatus

    class RefusingClient(ProvisionClient):
        async def create(self, entity, payload):
            raise EspoError("create User failed: HTTP 400")

    c = RefusingClient()
    events = await _drain(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team",
        directory=FakeDirectory(MailboxStatus.EXISTS), sleep=_noop_sleep,
    ))
    last = events[-1]
    assert last["status"] == "error"
    assert "tempPassword" not in last and "mailboxCreated" not in last


@pytest.mark.asyncio
async def test_failed_existing_login_lookup_creates_nothing():
    """A failed read of the existing User must never fall through to a create,
    which would mint jane.doe2@… beside a login that may exist."""

    class UnreadableClient(ProvisionClient):
        async def find_one(self, entity, attribute, value, select="id"):
            if entity == "User":
                from core.espo import EspoTransportError
                raise EspoTransportError("get User failed: could not reach the CRM")
            return await super().find_one(entity, attribute, value, select)

    c = UnreadableClient(profile={
        "id": "m1", "name": "Jane Doe", "mentorStatus": "Approved",
        "assignedUserId": None, "cbmEmail": "jane.doe@cbmentors.org",
        "contactRecordId": "c1",
    })
    events = await _drain(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team", sleep=_noop_sleep,
    ))
    last = events[-1]
    assert last["step"] == "login" and last["status"] == "error"
    assert "could not be read" in last["message"] and "nothing was created" in last["message"]
    assert c.created == []


@pytest.mark.asyncio
async def test_reserved_address_skips_one_that_is_already_taken():
    """Since every mentor now reaches approval WITH a cbmEmail, the address must
    be free before it is stored — otherwise "has a cbmEmail" would stop meaning
    "that login is theirs" and two same-named mentors would share one."""

    class TakenClient(ProvisionClient):
        async def find_one(self, entity, attribute, value, select="id"):
            if entity == "User" and value == "jane.doe@cbmentors.org":
                return {"id": "u-someone-else"}
            if entity == "CMentorProfile" and value == "jane.doe2@cbmentors.org":
                return {"id": "m-another-jane"}   # a DIFFERENT mentor holds it
            return await super().find_one(entity, attribute, value, select)

    c = TakenClient(profile={
        "id": "m1", "name": "Jane Doe", "mentorStatus": service.STATUS_ACCEPTED_PROVISIONAL,
        "assignedUserId": None, "cbmEmail": "", "contactRecordId": "c1",
    })
    got = await service._reserve_cbm_email(c, c, "m1", "Jane", "Doe")
    assert got == "jane.doe3@cbmentors.org"


@pytest.mark.asyncio
async def test_reserved_address_keeps_the_mentors_own_stored_value():
    class OwnClient(ProvisionClient):
        async def find_one(self, entity, attribute, value, select="id"):
            if entity == "CMentorProfile" and value == "jane.doe@cbmentors.org":
                return {"id": "m1"}               # this very mentor
            return await super().find_one(entity, attribute, value, select)

    c = OwnClient()
    assert await service._reserve_cbm_email(c, c, "m1", "Jane", "Doe") == "jane.doe@cbmentors.org"


def test_resolved_google_prefers_the_stored_group_over_the_env_var():
    from core.google_directory import resolve_google_directory

    class S:
        google_directory_check = True
        google_service_account_json = '{"type": "service_account"}'
        google_delegated_admin = "admin@cbmentors.org"
        google_create_mailbox = False
        google_members_group = "env@cbmentors.org"
        request_timeout_seconds = 20

    env_only = resolve_google_directory(S(), None)
    assert env_only.members_group == "env@cbmentors.org"

    stored = resolve_google_directory(S(), {
        "service_account_json": '{"type": "service_account"}',
        "delegated_admin": "admin@cbmentors.org",
        "members_group": "stored@cbmentors.org",
    })
    assert stored.members_group == "stored@cbmentors.org"
    # A blank stored group means blank — the whole config comes from one place.
    blanked = resolve_google_directory(S(), {
        "service_account_json": '{"type": "service_account"}',
        "delegated_admin": "admin@cbmentors.org",
    })
    assert blanked.members_group == ""


def test_google_directory_disabled_without_config():
    from core.google_directory import GoogleDirectory

    class S:
        google_directory_check = False
        google_service_account_json = ""
        google_delegated_admin = ""
        request_timeout_seconds = 20

    assert GoogleDirectory.from_settings(S()) is None


def test_google_directory_bad_json_disables():
    from core.google_directory import GoogleDirectory

    class S:
        google_directory_check = True
        google_service_account_json = "not-json"
        google_delegated_admin = "admin@cbmentors.org"
        request_timeout_seconds = 20

    assert GoogleDirectory.from_settings(S()) is None


@pytest.mark.asyncio
async def test_google_directory_unknown_when_no_token(monkeypatch):
    from core.google_directory import GoogleDirectory, MailboxStatus
    gd = GoogleDirectory({"x": 1}, "admin@cbmentors.org")

    async def no_token():
        return None

    monkeypatch.setattr(gd, "_access_token", no_token)
    assert await gd.mailbox_status("x@cbmentors.org") is MailboxStatus.UNKNOWN


@pytest.mark.asyncio
async def test_google_directory_maps_status_codes(monkeypatch):
    import httpx
    from core.google_directory import GoogleDirectory, MailboxStatus
    gd = GoogleDirectory({"x": 1}, "admin@cbmentors.org")

    async def tok():
        return "tok"

    monkeypatch.setattr(gd, "_access_token", tok)

    def handler(request):
        return httpx.Response(200 if "exists" in str(request.url) else 404)

    real = httpx.AsyncClient

    def fake_client(*a, **k):
        k["transport"] = httpx.MockTransport(handler)
        return real(*a, **k)

    monkeypatch.setattr(httpx, "AsyncClient", fake_client)
    assert await gd.mailbox_status("exists@cbmentors.org") is MailboxStatus.EXISTS
    assert await gd.mailbox_status("missing@cbmentors.org") is MailboxStatus.MISSING


@pytest.mark.asyncio
async def test_username_collision_appends_suffix():
    c = ProvisionClient(existing_users={"jane.doe@cbmentors.org"})
    await service.update_mentor(c, "m1", {"mentorStatus": "Approved"}, team_name="Mentor Team", admin_client_factory=_afactory(c))
    assert c.created[0][1]["userName"] == "jane.doe2@cbmentors.org"


@pytest.mark.asyncio
async def test_existing_cbm_email_reused_and_not_backfilled():
    c = ProvisionClient(profile={"id": "m1", "name": "Jane Doe", "mentorStatus": "Candidate",
                                 "assignedUserId": None, "cbmEmail": "jdoe@cbmentors.org", "contactRecordId": "c1"})
    await service.update_mentor(c, "m1", {"mentorStatus": "Approved"}, team_name="Mentor Team", admin_client_factory=_afactory(c))
    assert c.created[0][1]["userName"] == "jdoe@cbmentors.org"
    assert "cbmEmail" not in _link_update(c)


@pytest.mark.asyncio
async def test_team_not_found_reports_error_without_failing_save():
    c = ProvisionClient(team=None)
    res = await service.update_mentor(c, "m1", {"mentorStatus": "Approved"}, team_name="Mentor Team", admin_client_factory=_afactory(c))
    assert c.created == []  # never reached user creation
    assert res["provision"]["ok"] is False
    assert "not found" in res["provision"]["error"].lower()


@pytest.mark.asyncio
async def test_admin_login_failure_is_captured_and_status_still_saved():
    """A failed service-admin login surfaces as a provision error, not a 500."""
    c = ProvisionClient()

    async def bad_factory():
        raise RuntimeError("Service account credentials were rejected.")

    res = await service.update_mentor(
        c, "m1", {"mentorStatus": "Approved"}, team_name="Mentor Team",
        admin_client_factory=bad_factory,
    )
    assert c.created == []
    # the status write still happened (not rolled back)
    assert any(u[2].get("mentorStatus") == "Approved" for u in c.updates)
    assert res["provision"]["ok"] is False
    assert "rejected" in res["provision"]["error"].lower()


# --- user-link reconciliation on save ---

@pytest.mark.asyncio
async def test_save_assigns_member_user_to_contact():
    # member has a User, Contact doesn't -> saving assigns it to the Contact.
    c = ProvisionClient(profile={"id": "m1", "name": "Jane", "mentorStatus": "Active",
                                 "assignedUserId": "u1", "cbmEmail": "", "contactRecordId": "c1"})
    await service.update_mentor(c, "m1", {"mentorStatusNotes": "x"})
    contact_updates = [u for u in c.updates if u[0] == "Contact"]
    assert contact_updates and contact_updates[-1][2]["assignedUserId"] == "u1"


@pytest.mark.asyncio
async def test_save_reconcile_noop_when_already_aligned():
    c = ProvisionClient(
        profile={"id": "m1", "name": "Jane", "mentorStatus": "Active",
                 "assignedUserId": "u1", "cbmEmail": "", "contactRecordId": "c1"},
        contact={"id": "c1", "firstName": "Jane", "lastName": "Doe", "assignedUserId": "u1"},
    )
    await service.update_mentor(c, "m1", {"mentorStatusNotes": "x"})
    assert not [u for u in c.updates if u[0] == "Contact"]


@pytest.mark.asyncio
async def test_save_reconcile_merges_into_contact_collaborators():
    """The Contact write must carry BOTH shapes (its single assignedUser is
    disabled since the 2026-07-16 Multiple-Assigned-Users switch) and MERGE
    into the existing list — a co-mentor stamped on the contact keeps access."""
    c = ProvisionClient(
        profile={"id": "m1", "name": "Jane", "mentorStatus": "Active",
                 "assignedUserId": "u1", "cbmEmail": "", "contactRecordId": "c1"},
        contact={"id": "c1", "firstName": "Jane", "lastName": "Doe",
                 "assignedUserId": None, "assignedUsersIds": ["u-co"]},
    )
    await service.update_mentor(c, "m1", {"mentorStatusNotes": "x"})
    contact_updates = [u for u in c.updates if u[0] == "Contact"]
    assert contact_updates
    payload = contact_updates[-1][2]
    assert payload["assignedUserId"] == "u1"
    assert payload["assignedUsersIds"] == ["u-co", "u1"]


@pytest.mark.asyncio
async def test_save_reconcile_noop_when_user_in_contact_collaborators():
    # The mentor's user already in the contact's assignedUsers -> nothing to do.
    c = ProvisionClient(
        profile={"id": "m1", "name": "Jane", "mentorStatus": "Active",
                 "assignedUserId": "u1", "cbmEmail": "", "contactRecordId": "c1"},
        contact={"id": "c1", "firstName": "Jane", "lastName": "Doe",
                 "assignedUserId": None, "assignedUsersIds": ["u-co", "u1"]},
    )
    await service.update_mentor(c, "m1", {"mentorStatusNotes": "x"})
    assert not [u for u in c.updates if u[0] == "Contact"]


@pytest.mark.asyncio
async def test_save_reconcile_noop_when_no_user_anywhere():
    c = ProvisionClient(profile={"id": "m1", "name": "Jane", "mentorStatus": "Active",
                                 "assignedUserId": None, "cbmEmail": "", "contactRecordId": "c1"})
    await service.update_mentor(c, "m1", {"mentorStatusNotes": "x"})
    assert not [u for u in c.updates if u[0] == "Contact"]


# --- router tests ---

def _app(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")  # enables session + router
    get_settings.cache_clear()
    return create_app([info_request.SPEC])


def _authed(monkeypatch):
    monkeypatch.setattr("mentoradmin.router.current_user", lambda request, key=None: _USER)
    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: object())


def test_requires_auth(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        assert c.get("/mentoradmin/api/mentors").status_code == 401
        assert c.get("/mentoradmin/api/session").status_code == 401


def test_lists_mentors(monkeypatch):
    _authed(monkeypatch)

    async def fake_list(client):
        return {"mentors": [{"id": "m1", "name": "Jane", "status": "Active"}],
                "metricsAvailable": True}

    monkeypatch.setattr("mentoradmin.router.assign_service.list_all_mentors", fake_list)
    with TestClient(_app(monkeypatch)) as c:
        data = c.get("/mentoradmin/api/mentors").json()
    assert data["mentors"][0]["name"] == "Jane"
    assert data["metricsAvailable"] is True


def test_fields_endpoint_returns_spec_and_options(monkeypatch):
    _authed(monkeypatch)

    async def fake_opts(client):
        return {"mentorStatus": ["Active", "Inactive"]}

    monkeypatch.setattr("mentoradmin.router.service.field_options", fake_opts)
    with TestClient(_app(monkeypatch)) as c:
        data = c.get("/mentoradmin/api/fields").json()
    assert data["options"]["mentorStatus"] == ["Active", "Inactive"]
    assert any(f["name"] == "mentorStatus" for f in data["fields"])


def test_get_and_update_mentor(monkeypatch):
    _authed(monkeypatch)

    async def fake_get(client, mentor_id):
        return {"id": mentor_id, "name": "Jane", "mentorStatus": "Active"}

    async def fake_update(client, mentor_id, changes, **kwargs):
        return {"id": mentor_id, "name": "Jane", **changes}

    monkeypatch.setattr("mentoradmin.router.service.get_mentor", fake_get)
    monkeypatch.setattr("mentoradmin.router.service.update_mentor", fake_update)
    with TestClient(_app(monkeypatch)) as c:
        got = c.get("/mentoradmin/api/mentors/m1").json()
        r = c.put("/mentoradmin/api/mentors/m1", json={"changes": {"mentorStatus": "Inactive"}})
    assert got["mentorStatus"] == "Active"
    # the router attaches a completeness summary to both responses
    assert got["completeness"]["status"] in ("Complete", "Incomplete")
    assert r.json()["mentorStatus"] == "Inactive"
    assert "completeness" in r.json()


def test_update_reports_mentor_admin_error_as_400(monkeypatch):
    """A save rejected by the service (e.g. contact info on a mentor with no
    linked Contact) surfaces its exact message, not a generic 500/502."""
    _authed(monkeypatch)

    async def fake_update(client, mentor_id, changes, **kwargs):
        raise service.MentorAdminError("This mentor has no linked Contact record, so contact information can't be saved.")

    monkeypatch.setattr("mentoradmin.router.service.update_mentor", fake_update)
    with TestClient(_app(monkeypatch)) as c:
        r = c.put("/mentoradmin/api/mentors/m1", json={"changes": {"phoneNumber": "2165551234"}})
    assert r.status_code == 400
    assert "no linked Contact" in r.json()["detail"]


def test_expired_token_returns_401(monkeypatch):
    _authed(monkeypatch)

    async def boom(client):
        raise EspoError("list CMentorProfile failed: HTTP 401 Unauthorized")

    monkeypatch.setattr("mentoradmin.router.assign_service.list_all_mentors", boom)
    with TestClient(_app(monkeypatch)) as c:
        r = c.get("/mentoradmin/api/mentors")
    assert r.status_code == 401
    assert "expired" in r.json()["detail"].lower()


def test_crm_validation_rejection_returns_readable_400(monkeypatch):
    """An EspoCRM validationFailure (e.g. an enum value the CRM no longer
    accepts, if one slips past sanitization) comes back as a readable 400
    naming the field — never a raw 502/504 (the Allen Ingram prod failure)."""
    _authed(monkeypatch)

    async def fake_update(client, mentor_id, changes, **kwargs):
        raise EspoError(
            'update CMentorProfile/m1 failed: HTTP 400 {"messageTranslation":'
            '{"label":"validationFailure","scope":null,"data":'
            '{"field":"howDidYouHearAboutCBM","type":"valid"}}}'
        )

    monkeypatch.setattr("mentoradmin.router.service.update_mentor", fake_update)
    with TestClient(_app(monkeypatch)) as c:
        r = c.put("/mentoradmin/api/mentors/m1", json={"changes": {"howDidYouHearAboutCBM": "SBA"}})
    assert r.status_code == 400
    detail = r.json()["detail"]
    assert "How Did You Hear About CBM" in detail
    assert "does not accept" in detail
    assert "502" not in detail and "messageTranslation" not in detail


def test_other_crm_error_returns_502(monkeypatch):
    _authed(monkeypatch)

    async def boom(client):
        raise EspoError("list CMentorProfile failed: HTTP 500 Server Error")

    monkeypatch.setattr("mentoradmin.router.assign_service.list_all_mentors", boom)
    with TestClient(_app(monkeypatch)) as c:
        r = c.get("/mentoradmin/api/mentors")
    assert r.status_code == 502


def test_request_gate_rejects_wrong_team_with_team_name(monkeypatch):
    """Sign-in is shared (portal); THIS app's team is enforced per request —
    a signed-in user outside the Mentor Administration Team gets a 403 that
    names the required team."""
    outsider = dict(_USER, isAdmin=False, teams=["Client Administration Team"], roles=[])
    monkeypatch.setattr("mentoradmin.router.current_user", lambda request, key=None: outsider)
    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: object())
    with TestClient(_app(monkeypatch)) as c:
        r = c.get("/mentoradmin/api/mentors")
    assert r.status_code == 403
    assert "Mentor Administration Team" in r.json()["detail"]


def test_request_gate_passes_team_member(monkeypatch):
    member = dict(_USER, isAdmin=False, teams=["Mentor Administration Team"], roles=[])
    monkeypatch.setattr("mentoradmin.router.current_user", lambda request, key=None: member)
    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: object())

    async def fake_list(client):
        return {"mentors": [], "metricsAvailable": True}

    monkeypatch.setattr("mentoradmin.router.assign_service.list_all_mentors", fake_list)
    with TestClient(_app(monkeypatch)) as c:
        assert c.get("/mentoradmin/api/mentors").status_code == 200


def _authed_nonadmin(monkeypatch):
    user = dict(_USER, isAdmin=False)
    monkeypatch.setattr("mentoradmin.router.current_user", lambda request, key=None: user)
    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: object())


def test_setup_get_requires_admin(monkeypatch):
    _authed_nonadmin(monkeypatch)
    with TestClient(_app(monkeypatch)) as c:
        assert c.get("/mentoradmin/api/setup/google").status_code == 403


def test_setup_get_reports_unavailable_without_db(monkeypatch):
    # No DATABASE_URL/APP_ENCRYPTION_KEY in the test env -> the in-app store is off.
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch)) as c:
        data = c.get("/mentoradmin/api/setup/google").json()
    assert data["available"] is False


def test_setup_put_requires_admin(monkeypatch):
    _authed_nonadmin(monkeypatch)
    with TestClient(_app(monkeypatch)) as c:
        r = c.put("/mentoradmin/api/setup/google", json={"delegated_admin": "a@b.org"})
    assert r.status_code == 403


def test_provision_stream_reports_disabled(monkeypatch):
    # With provisioning unconfigured, the SSE stream emits a clear error event
    # rather than touching the CRM.
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/mentoradmin/api/mentors/m1/provision")
    assert r.status_code == 200
    assert "turned off" in r.text.lower()


def test_provision_stream_requires_auth(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        assert c.post("/mentoradmin/api/mentors/m1/provision").status_code == 401


def _provisioning_enabled(monkeypatch, mentor_status, *, directory=None):
    """The /provision endpoint with provisioning switched on and one mentor at
    ``mentor_status``. Returns the fake client so a test can inspect the writes."""
    from core.google_directory import ResolvedGoogle

    client = ProvisionClient(profile={
        "id": "m1", "name": "Jane Doe", "mentorStatus": mentor_status,
        "assignedUserId": None, "cbmEmail": "", "contactRecordId": "c1",
    })
    monkeypatch.setenv("MENTOR_PROVISION_USERS", "true")
    monkeypatch.setattr("mentoradmin.router.current_user", lambda request, key=None: _USER)
    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: client)
    monkeypatch.setattr("mentoradmin.router.admin_client_factory", lambda settings: _afactory(client))

    async def resolved(settings):
        return ResolvedGoogle(directory, directory is not None, directory is not None, GROUP)

    monkeypatch.setattr("mentoradmin.router._resolve_google", resolved)
    # Keep the test off the action-history path (it would try to reach a CRM).
    async def no_log(*a, **kw):
        return None
    monkeypatch.setattr("mentoradmin.router.action_log.record_action", no_log)
    return client


def test_provision_stream_at_accepted_provisional_makes_an_account_not_a_login(monkeypatch):
    """The endpoint picks the event from the mentor's status — the browser only
    asks. Accepted-Provisional must not create an EspoCRM login."""
    from core.google_directory import MailboxStatus

    # EXISTS, so the endpoint test doesn't sit through the real create-then-poll
    # wait — the creation path itself is covered at the service level above.
    d = FakeDirectory(MailboxStatus.EXISTS)
    client = _provisioning_enabled(
        monkeypatch, service.STATUS_ACCEPTED_PROVISIONAL, directory=d,
    )
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/mentoradmin/api/mentors/m1/provision")
    assert r.status_code == 200
    assert "email account is ready" in r.text
    assert d.group_adds == [(GROUP, "jane.doe@cbmentors.org")]
    assert client.created == []                        # no EspoCRM User
    assert _status_writes(client) == [service.STATUS_PROVISIONAL]


def test_provision_stream_rejects_a_status_that_calls_for_neither(monkeypatch):
    _provisioning_enabled(monkeypatch, "Candidate")
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/mentoradmin/api/mentors/m1/provision")
    assert r.status_code == 200
    assert "Accepted-Provisional" in r.text and "Approved or Active" in r.text


# --- "Update Mentor Status" verification sweep ---

class VerifyClient:
    """Roster of mentors + a User table, for the status-check sweep."""

    def __init__(self, mentors, users=None, contact_user=None):
        # mentors: list of full CMentorProfile records (dicts with id).
        self.mentors = {m["id"]: dict(m) for m in mentors}
        self.users = users or {}
        self.contact_user = contact_user
        self.updates = []

    async def list(self, entity, **kwargs):
        assert entity == "CMentorProfile"
        return {"list": [{"id": m["id"], "name": m.get("name")} for m in self.mentors.values()]}

    async def get(self, entity, record_id, select=None):
        if entity == "CMentorProfile":
            return dict(self.mentors[record_id])
        if entity == "User":
            if record_id in self.users:
                return dict(self.users[record_id])
            raise EspoError(f"GET User/{record_id} -> 404 Not Found")
        if entity == "Contact":
            return {"id": record_id, "assignedUserId": self.contact_user}
        raise AssertionError(f"unexpected get {entity}")

    async def update(self, entity, record_id, payload):
        self.updates.append((entity, record_id, payload))
        if entity == "CMentorProfile":
            self.mentors[record_id].update(payload)
        return {"id": record_id}


class VerifyDirectory:
    """mailbox_status keyed by email; anything else -> MISSING."""

    def __init__(self, existing=()):
        self.existing = set(existing)
        self.checked = []

    async def mailbox_status(self, email):
        from core.google_directory import MailboxStatus
        self.checked.append(email)
        return MailboxStatus.EXISTS if email in self.existing else MailboxStatus.MISSING


def _mentor(id, name, *, user=None, cbm=None, status="Active", record="Complete"):
    return {
        "id": id, "name": name, "mentorStatus": status, "recordStatus": record,
        "assignedUserId": user, "cbmEmail": cbm, "contactRecordId": None,
        "ethicsAgreementAccepted": True, "trainingCompleted": True, "termsAccepted": True,
    }


@pytest.mark.asyncio
async def test_verify_sweep_reports_user_and_mailbox():
    client = VerifyClient(
        mentors=[
            _mentor("m1", "Has Everything", user="u9", cbm="a.b@cbmentors.org"),
            _mentor("m2", "No User", user=None, cbm="c.d@cbmentors.org"),
            _mentor("m3", "Dangling User", user="gone", cbm=None),
        ],
        users={"u9": {"id": "u9", "userName": "a.b@cbmentors.org", "isActive": True}},
    )
    directory = VerifyDirectory(existing={"a.b@cbmentors.org"})
    rows = await service.verify_all_mentor_statuses(client, directory=directory)
    by = {r["id"]: r for r in rows}

    assert by["m1"]["user"]["exists"] is True and by["m1"]["user"]["active"] is True
    assert by["m1"]["mailbox"]["status"] == "exists"

    assert by["m2"]["user"] == {"linked": False, "exists": False, "detail": "no login User linked"}
    assert by["m2"]["mailbox"]["status"] == "missing"

    assert by["m3"]["user"]["linked"] is True and by["m3"]["user"]["exists"] is False
    assert by["m3"]["mailbox"]["status"] == "no-email"
    # only mentors with a CBM email hit the directory
    assert sorted(directory.checked) == ["a.b@cbmentors.org", "c.d@cbmentors.org"]


@pytest.mark.asyncio
async def test_verify_sweep_without_directory_reports_unavailable():
    client = VerifyClient(
        mentors=[_mentor("m1", "Jane", user=None, cbm="j@cbmentors.org")],
    )
    rows = await service.verify_all_mentor_statuses(client, directory=None)
    assert rows[0]["mailbox"]["status"] == "unavailable"
    assert rows[0]["group"]["status"] == "unavailable"


@pytest.mark.asyncio
async def test_verify_sweep_reports_group_membership_and_never_joins():
    """Doug's ruling: the sweep REPORTS group membership. It must not add anyone —
    creating an account yields a temp password a human has to relay, so both
    actions stay in the per-mentor status window."""
    from core.google_directory import MailboxStatus

    class GroupDirectory(VerifyDirectory):
        def __init__(self, existing=(), members=()):
            super().__init__(existing)
            self.members = set(members)
            self.added = []

        async def is_group_member(self, group_email, member_email):
            return member_email in self.members

        async def add_group_member(self, group_email, member_email):
            self.added.append(member_email)  # must stay empty

    client = VerifyClient(mentors=[
        _mentor("m1", "In Group", user=None, cbm="a.b@cbmentors.org"),
        _mentor("m2", "Not In Group", user=None, cbm="c.d@cbmentors.org"),
    ])
    d = GroupDirectory(
        existing={"a.b@cbmentors.org", "c.d@cbmentors.org"},
        members={"a.b@cbmentors.org"},
    )
    rows = await service.verify_all_mentor_statuses(client, directory=d, members_group=GROUP)
    by = {r["id"]: r for r in rows}
    assert by["m1"]["group"] == {"status": "member", "group": GROUP}
    assert by["m2"]["group"]["status"] == "missing"
    assert d.added == []


@pytest.mark.asyncio
async def test_verify_sweep_flags_a_mentor_stranded_at_accepted_provisional():
    client = VerifyClient(mentors=[
        _mentor("m1", "Waiting", user=None, cbm=None,
                status=service.STATUS_ACCEPTED_PROVISIONAL),
        _mentor("m2", "Sorted", user=None, cbm="a.b@cbmentors.org",
                status=service.STATUS_ACCEPTED_PROVISIONAL),
        _mentor("m3", "Serving", user=None, cbm="c.d@cbmentors.org",
                status=service.STATUS_PROVISIONAL),
    ])
    d = VerifyDirectory(existing={"a.b@cbmentors.org", "c.d@cbmentors.org"})
    rows = await service.verify_all_mentor_statuses(client, directory=d)
    by = {r["id"]: r for r in rows}
    assert by["m1"]["needsEmailAccount"] is True    # accepted, no account
    assert by["m2"]["needsEmailAccount"] is False   # accepted, account exists
    assert by["m3"]["needsEmailAccount"] is False   # already past the signal


@pytest.mark.asyncio
async def test_verify_sweep_resyncs_record_status():
    # Stored recordStatus says Complete but the sign-offs are missing ->
    # the sweep recomputes Incomplete and persists it.
    m = _mentor("m1", "Stale", user=None, cbm=None, status="Candidate", record="Complete")
    m["ethicsAgreementAccepted"] = False
    m["contactRecordId"] = None
    client = VerifyClient(mentors=[m])
    rows = await service.verify_all_mentor_statuses(client)
    assert rows[0]["recordStatus"] == "Incomplete"
    assert ("CMentorProfile", "m1", {"recordStatus": "Incomplete"}) in client.updates


@pytest.mark.asyncio
async def test_verify_sweep_heals_contact_user_link():
    """The sweep reconciles the member<->Contact User links (best-effort) so
    'Update Mentor Status' FIXES a roster whose Contacts lost their effective
    assignment (the 2026-07-16 Multiple-Assigned-Users switch) — writing both
    shapes, since Contact's single assignedUser is now disabled."""
    m = _mentor("m1", "Jane", user="u9", cbm="jane.d@cbmentors.org")
    m["contactRecordId"] = "c1"
    client = VerifyClient(
        mentors=[m],
        users={"u9": {"id": "u9", "userName": "jane.d@cbmentors.org", "isActive": True}},
    )
    await service.verify_all_mentor_statuses(client)
    contact_updates = [u for u in client.updates if u[0] == "Contact"]
    assert contact_updates == [
        ("Contact", "c1", {"assignedUserId": "u9", "assignedUsersIds": ["u9"]})
    ]


@pytest.mark.asyncio
async def test_verify_sweep_computes_engagement_metrics_once():
    """P2 (reliability review 2026-07-17): the sweep was O(mentors ×
    engagements) — every per-mentor get_mentor re-scanned the full CEngagement
    table. It must run ONE scan for the whole roster."""

    class CountingClient(VerifyClient):
        def __init__(self, mentors):
            super().__init__(mentors)
            self.engagement_lists = 0

        async def list(self, entity, **kwargs):
            if entity == "CEngagement":
                self.engagement_lists += 1
                return {"list": []}
            return await super().list(entity, **kwargs)

    client = CountingClient(
        [_mentor(f"m{i}", f"Mentor {i}", user=None, cbm=None) for i in range(4)]
    )
    rows = await service.verify_all_mentor_statuses(client)
    assert len(rows) == 4
    assert client.engagement_lists == 1


def test_status_check_endpoint_requires_auth(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        assert c.post("/mentoradmin/api/mentors/status-check").status_code == 401


def test_status_check_endpoint_returns_rows(monkeypatch):
    _authed(monkeypatch)

    async def fake_verify(client, *, user_client=None, directory=None, members_group=""):
        return [{"id": "m1", "name": "Jane", "user": {"exists": True},
                 "mailbox": {"status": "unavailable"}}]

    monkeypatch.setattr("mentoradmin.router.service.verify_all_mentor_statuses", fake_verify)
    with TestClient(_app(monkeypatch)) as c:
        resp = c.post("/mentoradmin/api/mentors/status-check")
        assert resp.status_code == 200
        data = resp.json()
        assert data["mailboxCheckEnabled"] is False
        assert data["mentors"][0]["id"] == "m1"


@pytest.mark.asyncio
async def test_provisioning_stamps_the_mentors_contact():
    """ROOT-CAUSE fix (2026-07-20): provisioning linked the User to the
    PROFILE only — every newly provisioned mentor was born with an unstamped
    Contact, 403ing their own /mentorprofile contact saves. The flow now
    stamps the Contact too (merge-only, admin credential)."""
    c = ProvisionClient()
    await service.update_mentor(
        c, "m1", {"mentorStatus": "Approved"},
        team_name="Mentor Team", admin_client_factory=_afactory(c),
    )
    contact_links = [u for u in c.updates if u[0] == "Contact" and "assignedUsersIds" in u[2]]
    # The provisioning stamp is the FIRST contact write (the fake doesn't
    # persist contact updates, so the post-save reconcile re-writes — a no-op
    # against a real CRM).
    assert contact_links[0] == (
        "Contact", "c1", {"assignedUsersIds": ["user-new"], "assignedUserId": "user-new"}
    )


@pytest.mark.asyncio
async def test_provisioning_contact_stamp_merges_and_keeps_existing_owner():
    c = ProvisionClient(contact={
        "id": "c1", "firstName": "Jane", "lastName": "Doe",
        "assignedUserId": "u-staff", "assignedUsersIds": ["u-staff"],
    })
    await service.update_mentor(
        c, "m1", {"mentorStatus": "Approved"},
        team_name="Mentor Team", admin_client_factory=_afactory(c),
    )
    contact_links = [u for u in c.updates if u[0] == "Contact" and "assignedUsersIds" in u[2]]
    # Merge-only: the existing owner is kept, the single assignedUserId untouched.
    assert contact_links[0] == (
        "Contact", "c1", {"assignedUsersIds": ["u-staff", "user-new"]}
    )


@pytest.mark.asyncio
async def test_provisioning_contact_stamp_failure_is_not_fatal():
    class ContactRejecting(ProvisionClient):
        async def update(self, entity, record_id, payload):
            if entity == "Contact":
                raise EspoError("update Contact/c1 failed: HTTP 403 denied")
            return await super().update(entity, record_id, payload)

    c = ContactRejecting()
    result = await service.update_mentor(
        c, "m1", {"mentorStatus": "Approved"},
        team_name="Mentor Team", admin_client_factory=_afactory(c),
    )
    # The provisioning still succeeded — the stamp failure is a note, not an error.
    assert result["provision"]["ok"] is True
    assert result["provision"]["userId"] == "user-new"


# --- permission-team assignment (Status tab) ---

class TeamClient:
    """Fake staff+admin client for permission-team tests: a mentor profile with
    a linked login User, that User's teams, and the full Team list."""

    def __init__(self, *, profile=None, user=None, teams=None):
        self.profile = profile or {"id": "m1", "assignedUserId": "u9"}
        self.user = user or {
            "id": "u9", "teamsIds": ["t1"],
            "teamsNames": {"t1": "Mentor Team"}, "defaultTeamId": "t1",
        }
        self.teams = teams if teams is not None else [
            {"id": "t1", "name": "Mentor Team"},
            {"id": "t2", "name": "Client Administration Team"},
            {"id": "t3", "name": "Marketing Admin Team"},
        ]
        self.updates = []

    async def get(self, entity, record_id, select=None):
        if entity == "User":
            return dict(self.user)
        return dict(self.profile, id=record_id)

    async def update(self, entity, record_id, payload):
        self.updates.append((entity, record_id, payload))
        return {"id": record_id}

    async def list(self, entity, **kwargs):
        if entity == "Team":
            return {"list": [dict(t) for t in self.teams]}
        return {"list": []}


@pytest.mark.asyncio
async def test_get_mentor_teams_lists_and_marks_assigned():
    c = TeamClient()
    data = await service.get_mentor_teams(c, c, "m1")
    assert data["provisioned"] is True
    assert data["teams"][0]["name"] == "Mentor Team"
    assert data["assignedTeamIds"] == ["t1"]


@pytest.mark.asyncio
async def test_get_mentor_teams_no_login_still_lists_teams():
    c = TeamClient(profile={"id": "m1", "assignedUserId": None, "assignedUsersIds": []})
    data = await service.get_mentor_teams(c, c, "m1")
    assert data["provisioned"] is False
    assert data["assignedTeamIds"] == []
    assert len(data["teams"]) == 3  # control still renders every team


@pytest.mark.asyncio
async def test_set_mentor_teams_writes_user_teams_and_repoints_default():
    c = TeamClient()
    result = await service.set_mentor_teams(c, c, "m1", ["t2", "t3"])
    assert result["assignedTeamIds"] == ["t2", "t3"]
    entity, rid, payload = next(u for u in c.updates if u[0] == "User")
    assert entity == "User" and rid == "u9"
    assert payload["teamsIds"] == ["t2", "t3"]
    # old default t1 is no longer a member -> re-pointed to the first chosen
    assert payload["defaultTeamId"] == "t2"


@pytest.mark.asyncio
async def test_set_mentor_teams_keeps_default_when_still_a_member():
    c = TeamClient()
    await service.set_mentor_teams(c, c, "m1", ["t1", "t2"])
    payload = next(u[2] for u in c.updates if u[0] == "User")
    assert payload["teamsIds"] == ["t1", "t2"]
    assert "defaultTeamId" not in payload  # t1 still a member -> left alone


@pytest.mark.asyncio
async def test_set_mentor_teams_drops_unknown_ids():
    c = TeamClient()
    result = await service.set_mentor_teams(c, c, "m1", ["t2", "bogus"])
    assert result["assignedTeamIds"] == ["t2"]


@pytest.mark.asyncio
async def test_set_mentor_teams_empty_clears_default():
    c = TeamClient()
    await service.set_mentor_teams(c, c, "m1", [])
    payload = next(u[2] for u in c.updates if u[0] == "User")
    assert payload["teamsIds"] == []
    assert payload["defaultTeamId"] is None


@pytest.mark.asyncio
async def test_set_mentor_teams_no_login_raises_with_message():
    c = TeamClient(profile={"id": "m1", "assignedUserId": None, "assignedUsersIds": []})
    with pytest.raises(service.MentorAdminError) as ei:
        await service.set_mentor_teams(c, c, "m1", ["t1"])
    assert ei.value.args[0] == service.NO_LOGIN_TEAM_MESSAGE
    assert not c.updates  # nothing written


def _team_factory(monkeypatch):
    """Wire _provision_factory to return an admin-client factory (router tests)."""
    async def _call():
        return object()
    monkeypatch.setattr("mentoradmin.router._provision_factory", lambda settings: _call)


def test_teams_endpoint_unavailable_without_admin(monkeypatch):
    _authed(monkeypatch)
    monkeypatch.setattr("mentoradmin.router._provision_factory", lambda settings: None)
    with TestClient(_app(monkeypatch)) as c:
        data = c.get("/mentoradmin/api/mentors/m1/teams").json()
    assert data["available"] is False


def test_teams_get_returns_state(monkeypatch):
    _authed(monkeypatch)
    _team_factory(monkeypatch)

    async def fake_get(client, admin_client, mentor_id):
        return {"teams": [{"id": "t1", "name": "Mentor Team"}],
                "assignedTeamIds": ["t1"], "provisioned": True}

    monkeypatch.setattr("mentoradmin.router.service.get_mentor_teams", fake_get)
    with TestClient(_app(monkeypatch)) as c:
        data = c.get("/mentoradmin/api/mentors/m1/teams").json()
    assert data["available"] is True
    assert data["assignedTeamIds"] == ["t1"]


def test_teams_put_saves(monkeypatch):
    _authed(monkeypatch)
    _team_factory(monkeypatch)

    async def fake_set(client, admin_client, mentor_id, team_ids):
        return {"assignedTeamIds": team_ids}

    monkeypatch.setattr("mentoradmin.router.service.set_mentor_teams", fake_set)
    with TestClient(_app(monkeypatch)) as c:
        r = c.put("/mentoradmin/api/mentors/m1/teams", json={"teamIds": ["t1", "t2"]})
    assert r.status_code == 200
    assert r.json()["assignedTeamIds"] == ["t1", "t2"]


def test_teams_put_no_login_returns_400(monkeypatch):
    _authed(monkeypatch)
    _team_factory(monkeypatch)

    async def fake_set(client, admin_client, mentor_id, team_ids):
        raise service.MentorAdminError(service.NO_LOGIN_TEAM_MESSAGE)

    monkeypatch.setattr("mentoradmin.router.service.set_mentor_teams", fake_set)
    with TestClient(_app(monkeypatch)) as c:
        r = c.put("/mentoradmin/api/mentors/m1/teams", json={"teamIds": ["t1"]})
    assert r.status_code == 400
    assert r.json()["detail"] == service.NO_LOGIN_TEAM_MESSAGE


# --- action history for every Mentor Administration change (login integrity § 4.1) ---

def _capture_history(monkeypatch):
    rows: list[dict] = []

    async def fake_record_action(client, **kw):
        rows.append(kw)

    monkeypatch.setattr("mentoradmin.router.action_log.record_action", fake_record_action)
    return rows


@pytest.mark.asyncio
async def test_reconcile_reports_what_it_wrote():
    c = ProvisionClient(profile={"id": "m1", "name": "Jane", "mentorStatus": "Active",
                                 "assignedUserId": "u1", "cbmEmail": "", "contactRecordId": "c1"})
    assert await service.reconcile_user_links(c, "m1") == {
        "contactLoginAdded": {"contactId": "c1", "userId": "u1"}}
    c.contact["assignedUsersIds"] = ["u1"]  # the fake does not store Contact writes
    assert await service.reconcile_user_links(c, "m1") == {}   # second run: nothing to write


def _save_stubs(monkeypatch, before, after):
    _authed(monkeypatch)
    monkeypatch.setattr("mentoradmin.router._provision_factory", lambda settings: None)

    async def get_mentor(client, mentor_id, metrics=None):
        return dict(before)

    async def update_mentor(client, mentor_id, changes, **kw):
        return dict(after)

    async def completeness(client, rec):
        return {"status": "Complete", "issues": []}

    async def sync(client, mentor_id, rec, status):
        return status

    monkeypatch.setattr("mentoradmin.router.service.get_mentor", get_mentor)
    monkeypatch.setattr("mentoradmin.router.service.update_mentor", update_mentor)
    monkeypatch.setattr("mentoradmin.router.service.check_completeness", completeness)
    monkeypatch.setattr("mentoradmin.router.service.sync_record_status", sync)


def test_save_records_each_field_that_moved_with_before_and_after(monkeypatch):
    rows = _capture_history(monkeypatch)
    _save_stubs(monkeypatch,
                before={"mentorStatus": "Approved", "acceptingNewClients": False, "mentorStatusNotes": ""},
                after={"mentorStatus": "Active", "acceptingNewClients": True, "mentorStatusNotes": None,
                       "loginLinksReconciled": {"contactLoginAdded": {"contactId": "c1", "userId": "u1"}}})
    with TestClient(_app(monkeypatch)) as c:
        r = c.put("/mentoradmin/api/mentors/m1", json={"changes": {
            "mentorStatus": "Active", "acceptingNewClients": True, "mentorStatusNotes": ""}})
    assert r.status_code == 200
    assert "loginLinksReconciled" not in r.json()        # internal, never sent to the page
    assert len(rows) == 1
    row = rows[0]
    assert row["action"] == "Status Changed" and row["category"] == "Status Change"
    assert row["parent_type"] == "CMentorProfile" and row["parent_id"] == "m1"
    assert row["details"]["fields"] == {
        "mentorStatus": {"from": "Approved", "to": "Active"},
        "acceptingNewClients": {"from": False, "to": True},
    }                                                     # "" -> None is not a change
    assert row["details"]["loginLinks"] == {"contactLoginAdded": {"contactId": "c1", "userId": "u1"}}
    # The summary (and so the stream note a mentor can read) names fields, never values.
    assert "Approved" not in row["summary"] and "Active" not in row["summary"]
    assert row["summary"].startswith("Saved Status, ")
    assert "login added to the mentor's Contact" in row["summary"]


def test_save_that_moved_nothing_records_nothing(monkeypatch):
    rows = _capture_history(monkeypatch)
    _save_stubs(monkeypatch, before={"mentorType": "Mentor"}, after={"mentorType": "Mentor"})
    with TestClient(_app(monkeypatch)) as c:
        assert c.put("/mentoradmin/api/mentors/m1",
                     json={"changes": {"mentorType": "Mentor"}}).status_code == 200
    assert rows == []


def test_teams_change_records_names_added_and_removed(monkeypatch):
    rows = _capture_history(monkeypatch)
    _authed(monkeypatch)
    _team_factory(monkeypatch)

    async def fake_set(client, admin_client, mentor_id, team_ids):
        return {"assignedTeamIds": ["t1", "t3"], "previousTeamIds": ["t1", "t2"],
                "teamNames": {"t1": "Mentor Team", "t2": "Client Administration Team",
                              "t3": "Mentor Administration Team"}}

    monkeypatch.setattr("mentoradmin.router.service.set_mentor_teams", fake_set)
    with TestClient(_app(monkeypatch)) as c:
        body = c.put("/mentoradmin/api/mentors/m1/teams", json={"teamIds": ["t1", "t3"]}).json()
    assert set(body) == {"status", "assignedTeamIds"}
    assert rows[0]["action"] == "Teams Changed"
    assert rows[0]["summary"] == ("Teams changed: added Mentor Administration Team; "
                                  "removed Client Administration Team.")
    assert rows[0]["details"]["to"] == ["Mentor Team", "Mentor Administration Team"]


def test_status_sweep_records_one_entry_per_mentor_it_changed(monkeypatch):
    rows = _capture_history(monkeypatch)
    _authed(monkeypatch)
    monkeypatch.setattr("mentoradmin.router._provision_factory", lambda settings: None)

    async def fake_verify(client, *, user_client=None, directory=None, members_group=""):
        return [
            {"id": "m1", "name": "A", "changed": {"recordStatus": {"from": "Incomplete", "to": "Complete"}}},
            {"id": "m2", "name": "B"},
            {"id": "m3", "name": "C", "changed": {"profileLogin": {"from": None, "to": "u3"}}},
        ]

    monkeypatch.setattr("mentoradmin.router.service.verify_all_mentor_statuses", fake_verify)
    with TestClient(_app(monkeypatch)) as c:
        resp = c.post("/mentoradmin/api/mentors/status-check")
        assert resp.status_code == 200
        assert not any("changed" in m for m in resp.json()["mentors"])  # history only
    assert [(r["parent_id"], r["action"]) for r in rows] == [
        ("m1", "Record Status Updated"), ("m3", "User Links Reconciled")]
    assert rows[0]["summary"] == "Update Mentor Status: record status Incomplete → Complete."


@pytest.mark.asyncio
async def test_sweep_row_reports_its_writes():
    c = ProvisionClient(profile={"id": "m1", "name": "Jane", "mentorStatus": "Active",
                                 "assignedUserId": "u1", "cbmEmail": "", "contactRecordId": "c1"})
    row = await service.verify_mentor_status(c, "m1", metrics=None)
    assert row["changed"]["contactLoginAdded"] == {"contactId": "c1", "userId": "u1"}
    c.contact["assignedUsersIds"] = ["u1"]  # the fake does not store Contact writes
    row = await service.verify_mentor_status(c, "m1", metrics=None)
    assert "contactLoginAdded" not in row.get("changed", {})


def test_provision_failure_uses_the_crm_outcome_value():
    import inspect
    from mentoradmin import router as r
    # CActionLog.outcome is an enum of Success / Partial / Failed on both CRMs;
    # "Failure" made the CRM refuse every failed-provisioning row.
    assert 'outcome="Failed" if error' in inspect.getsource(r._log_provision)


def test_document_note_never_names_the_file(monkeypatch):
    """The CActionLog summary names the file; the stream note, which a mentor
    can read on their own profile, does not."""
    import asyncio
    from mentoradmin import router as r
    seen = {}

    async def fake_record_action(client, **kw):
        seen.update(kw)

    monkeypatch.setattr("mentoradmin.router.action_log.record_action", fake_record_action)
    asyncio.run(r._record(object(), {"name": "Staff Person"}, "m1",
                          category="Document", action="Document Uploaded",
                          summary="Document uploaded: Jane Doe agreement.pdf (Agreement).",
                          note_summary="Document uploaded (Agreement)."))
    assert "Jane Doe" in seen["summary"]
    assert "Jane Doe" not in seen["note"]
    assert seen["note"] == "[Mentor Administration] Document uploaded (Agreement). · by Staff Person"


def test_the_roster_and_documents_grids_fit_the_window():
    """UI-37 (#129): at a 600-pixel window the roster made the whole page
    scroll sideways. The roster and the Documents list ask the shared grid to
    fit, so each scrolls in its own box, and every roster heading names its
    kind of column."""
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / "mentoradmin" / "frontend"
    js = (root / "app.js").read_text()
    html = (root / "index.html").read_text()
    assert 'key: "mentoradmin.roster"' in js and 'key: "mentoradmin.documents", fit: true' in js
    roster = js[js.index('key: "mentoradmin.roster"'):]
    assert roster.index("fit: true") < roster.index("toolbar:")
    thead = html[html.index('id="mentorTable"'):html.index('id="mentorBody"')]
    assert thead.count("<th ") == thead.count("data-kind=")


# --- #122 (a): a sign-in failure that repeats word for word adds no History row ---

class _HistoryKey:
    """The org-wide key's CActionLog read, newest first."""

    def __init__(self, rows):
        self.rows = rows
        self.calls = 0

    async def list(self, entity, **kw):
        self.calls += 1
        assert entity == "CActionLog"
        assert {"type": "equals", "attribute": "recordId", "value": "m1"} in kw["where"]
        assert kw["order"] == "desc"
        return {"list": list(self.rows)}


def _failed_save(monkeypatch, rows, *, error="the CRM refused the user", moved=False):
    import json as _json
    history = _capture_history(monkeypatch)
    key = _HistoryKey([dict(r, details=_json.dumps(r["details"])) if isinstance(r.get("details"), dict)
                       else r for r in rows])
    monkeypatch.setattr("mentoradmin.router.action_log._actionlog_client", lambda: key)
    after = {"mentorStatus": "Approved", "acceptingNewClients": moved,
             "provision": {"ok": False, "error": error}}
    _save_stubs(monkeypatch, before={"mentorStatus": "Approved", "acceptingNewClients": False},
                after=after)
    changes = {"mentorStatus": "Approved"}
    if moved:
        changes["acceptingNewClients"] = True
    with TestClient(_app(monkeypatch)) as c:
        r = c.put("/mentoradmin/api/mentors/m1", json={"changes": changes})
    assert r.status_code == 200
    assert r.json()["provision"]["ok"] is False      # the page still hears of the failure
    return history, key


def test_repeated_identical_sign_in_failure_adds_no_history_row(monkeypatch):
    history, key = _failed_save(monkeypatch, [
        {"category": "Record Edit", "summary": "Saved Notes.", "details": {"fields": {}}},
        {"category": "Status Change", "summary": "login provisioning did not complete.",
         "details": {"fields": {}, "provision": {"ok": False, "error": "the CRM refused the user"}}},
    ])
    assert history == [] and key.calls == 1


def test_a_different_failure_text_is_recorded(monkeypatch):
    history, _ = _failed_save(monkeypatch, [
        {"category": "Status Change", "summary": "x",
         "details": {"provision": {"ok": False, "error": "the CRM refused the user"}}},
    ], error="the mailbox does not exist yet")
    assert len(history) == 1
    assert history[0]["details"]["provision"]["error"] == "the mailbox does not exist yet"
    assert history[0]["outcome"] == "Partial"


def test_first_failure_and_failure_after_a_success_are_recorded(monkeypatch):
    history, _ = _failed_save(monkeypatch, [])
    assert len(history) == 1
    history, _ = _failed_save(monkeypatch, [
        {"category": "Provisioning", "summary": "CRM login jane@x created.", "details": {}},
        {"category": "Status Change", "summary": "x",
         "details": {"provision": {"ok": False, "error": "the CRM refused the user"}}},
    ])
    assert len(history) == 1


def test_the_provisioning_windows_failure_row_counts_as_the_last_failure(monkeypatch):
    history, _ = _failed_save(monkeypatch, [
        {"category": "Provisioning",
         "summary": "CRM login jane@x created — did not complete: the CRM refused the user",
         "details": {}},
    ])
    assert history == []


def test_a_repeat_still_records_the_fields_the_save_moved(monkeypatch):
    history, _ = _failed_save(monkeypatch, [
        {"category": "Status Change", "summary": "x",
         "details": {"provision": {"ok": False, "error": "the CRM refused the user"}}},
    ], moved=True)
    assert len(history) == 1
    assert "provision" not in history[0]["details"]
    assert "did not complete" not in history[0]["summary"]
    assert history[0]["outcome"] == "Success"


def test_an_unreadable_history_writes_the_row(monkeypatch):
    class Broken:
        async def list(self, entity, **kw):
            raise RuntimeError("CRM down")
    history = _capture_history(monkeypatch)
    monkeypatch.setattr("mentoradmin.router.action_log._actionlog_client", lambda: Broken())
    _save_stubs(monkeypatch, before={"mentorStatus": "Approved"},
                after={"mentorStatus": "Approved", "provision": {"ok": False, "error": "e"}})
    with TestClient(_app(monkeypatch)) as c:
        assert c.put("/mentoradmin/api/mentors/m1",
                     json={"changes": {"mentorStatus": "Approved"}}).status_code == 200
    assert len(history) == 1


def test_an_ordinary_save_reads_no_history(monkeypatch):
    history = _capture_history(monkeypatch)

    def no_key():
        raise AssertionError("an ordinary save must not read the History")
    monkeypatch.setattr("mentoradmin.router.action_log._actionlog_client", no_key)
    _save_stubs(monkeypatch, before={"acceptingNewClients": False},
                after={"acceptingNewClients": True, "provision": {"ok": True}})
    with TestClient(_app(monkeypatch)) as c:
        assert c.put("/mentoradmin/api/mentors/m1",
                     json={"changes": {"acceptingNewClients": True}}).status_code == 200
    assert len(history) == 1


# --- training mentors (topic 146, rulings TM1 to TM4) --------------------------
# With TRAINING_MENTORS on and the Sandbox address domain set, a mentor whose
# personal email is on that domain gets no Google account, an address on the
# domain, a login with no welcome email, and the TM3 wording. Off, or with the
# domain empty, every path is unchanged (the tests above, run with neither set).

TRAINING_DOMAIN = "bma.test"


@pytest.fixture
def training_on(monkeypatch):
    monkeypatch.setenv("TRAINING_MENTORS", "true")
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", TRAINING_DOMAIN)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class NoGoogle:
    """A directory any call to which fails the test: a training mentor is never
    looked up, created or added to a group in Google Workspace."""

    def __getattr__(self, name):
        async def refuse(*args, **kwargs):
            raise AssertionError(f"Google Workspace was asked: {name}")
        return refuse


def _trainee(status=service.STATUS_ACCEPTED_PROVISIONAL, *, existing_users=frozenset(), **kw):
    profile = {
        "id": "m1", "name": "Pat Trainee", "mentorStatus": status,
        "assignedUserId": None, "cbmEmail": "", "contactRecordId": "c1",
    }
    profile.update(kw)
    return ProvisionClient(
        profile=profile,
        contact={"id": "c1", "firstName": "Pat", "lastName": "Trainee",
                 "emailAddress": "pat.trainee@bma.test"},
        existing_users=existing_users,
    )


def _lines(events):
    return [e["message"] for e in events if e.get("step") != "done"]


async def test_training_mentor_at_accepted_provisional_gets_no_google_account(training_on):
    c = _trainee()
    events = await _drain(service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=NoGoogle(), create_mailbox=True,
        members_group=GROUP, poll_seconds=1, poll_timeout=5, sleep=_noop_sleep,
    ))
    assert c.profile["cbmEmail"] == "pat.trainee@bma.test"
    assert _status_writes(c) == [service.STATUS_PROVISIONAL]
    assert c.created == []
    assert _lines(events) == [
        "Pat Trainee is a training mentor, so no email account was made. "
        "Their mentor address is pat.trainee@bma.test.",
        "Setting the status to Provisional…",
        "Status set to Provisional",
        "Pat Trainee is ready as a training mentor, with no email account.",
    ]
    final = events[-1]
    assert final["step"] == "done"
    assert final["message"] == "Pat Trainee is ready as a training mentor, with no email account."
    assert final["result"]["trainingMentor"] is True
    assert final["result"]["statusAdvanced"] is True
    assert "tempPassword" not in final["result"] and "groupAdded" not in final["result"]


async def test_training_mentor_needs_no_google_connection(training_on):
    c = _trainee()
    events = await _drain(service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=None, sleep=_noop_sleep,
    ))
    assert _status_writes(c) == [service.STATUS_PROVISIONAL]
    assert events[-1]["result"]["trainingMentor"] is True


async def test_an_ordinary_mentor_with_the_switch_on_still_needs_google(training_on):
    c = _provisional_client()  # Jane Doe, no email on the training domain
    events = await _drain(service.provision_mentor_email_steps(c, "m1", admin_client=c, directory=None))
    assert events[-1]["status"] == "error" and "isn't configured" in events[-1]["message"]
    assert c.updates == []


async def test_training_address_is_unique_on_the_training_domain(training_on):
    c = _trainee(existing_users=frozenset({"pat.trainee@bma.test"}))
    await _drain(service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=NoGoogle(), sleep=_noop_sleep,
    ))
    assert c.profile["cbmEmail"] == "pat.trainee2@bma.test"


async def test_training_mentor_keeps_an_address_already_set(training_on):
    c = _trainee(cbmEmail="pat.t@cbmentors.org")
    events = await _drain(service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=NoGoogle(), sleep=_noop_sleep,
    ))
    assert not [u for u in c.updates if "cbmEmail" in u[2]]
    assert "Their mentor address is pat.t@cbmentors.org." in _lines(events)[0]


async def test_training_mentor_at_approved_gets_a_login_with_no_welcome_email(training_on):
    c = _trainee(service.STATUS_APPROVED)
    events = await _drain(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team", directory=NoGoogle(), create_mailbox=True,
        members_group=GROUP, sleep=_noop_sleep,
    ))
    (entity, payload), = c.created
    assert entity == "User"
    assert payload["userName"] == "pat.trainee@bma.test"
    assert payload["emailAddress"] == "pat.trainee@bma.test"
    assert payload["sendAccessInfo"] is False
    assert "password" not in payload
    assert _status_writes(c) == []  # the login stage never writes the status
    login = [e["message"] for e in events if e.get("step") == "login" and e["status"] == "done"]
    assert login == ["Created the login pat.trainee@bma.test in Mentor Team. No welcome email "
                     "was sent, because Pat Trainee is a training mentor."]
    assert events[-1]["result"]["trainingMentor"] is True
    assert "tempPassword" not in events[-1]["result"]


async def test_inline_save_at_active_provisions_a_training_mentor_the_same_way(training_on):
    c = _trainee(service.STATUS_APPROVED)
    result = await service.update_mentor(
        c, "m1", {"mentorStatus": "Active"}, team_name="Mentor Team",
        admin_client_factory=_afactory(c), directory=NoGoogle(),
    )
    assert result["provision"]["ok"] is True
    assert c.created[0][1]["sendAccessInfo"] is False


async def test_with_the_switch_off_a_training_address_is_an_ordinary_mentor(monkeypatch):
    monkeypatch.delenv("TRAINING_MENTORS", raising=False)
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", TRAINING_DOMAIN)
    get_settings.cache_clear()
    from core.google_directory import MailboxStatus
    c = _trainee(service.STATUS_APPROVED)
    events = await _drain(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team", directory=FakeDirectory(MailboxStatus.EXISTS),
    ))
    get_settings.cache_clear()
    assert c.created[0][1]["userName"] == "pat.trainee@cbmentors.org"
    assert c.created[0][1]["sendAccessInfo"] is True
    assert "trainingMentor" not in events[-1]["result"]


async def test_with_the_domain_empty_the_switch_alone_changes_nothing(monkeypatch):
    monkeypatch.setenv("TRAINING_MENTORS", "true")
    monkeypatch.delenv("SANDBOX_ADDRESS_DOMAIN", raising=False)
    get_settings.cache_clear()
    c = _trainee()
    events = await _drain(service.provision_mentor_email_steps(c, "m1", admin_client=c, directory=None))
    get_settings.cache_clear()
    assert events[-1]["status"] == "error" and c.updates == []


async def test_status_sweep_reads_a_training_mentor_as_training(training_on):
    c = _trainee()
    row = await service.verify_mentor_status(
        c, "m1", directory=NoGoogle(), members_group=GROUP, metrics=None)
    assert row["mailbox"]["status"] == "training"
    assert row["group"] == {"status": "training"}
    assert row["needsEmailAccount"] is False  # left out of the banner
    assert row["trainingMentor"] is True


async def test_status_sweep_with_the_switch_off_flags_the_same_mentor(monkeypatch):
    monkeypatch.delenv("TRAINING_MENTORS", raising=False)
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", TRAINING_DOMAIN)
    get_settings.cache_clear()
    c = _trainee()
    row = await service.verify_mentor_status(c, "m1", metrics=None)
    get_settings.cache_clear()
    assert row["needsEmailAccount"] is True and "trainingMentor" not in row


def test_the_history_summaries_for_a_training_mentor(monkeypatch):
    import asyncio
    from mentoradmin import router as r
    rows = _capture_history(monkeypatch)
    asyncio.run(r._log_provision(object(), _USER, "m1", service.STATUS_ACCEPTED_PROVISIONAL, {
        "result": {"email": "pat.trainee@bma.test", "trainingMentor": True,
                   "statusAdvanced": True, "mentorStatus": "Provisional"}}))
    asyncio.run(r._log_provision(object(), _USER, "m1", service.STATUS_APPROVED, {
        "result": {"email": "pat.trainee@bma.test", "userName": "pat.trainee@bma.test",
                   "trainingMentor": True, "reused": False, "userId": "u9"}}))
    assert [(x["category"], x["action"], x["summary"], x["outcome"]) for x in rows] == [
        ("Provisioning", "Mailbox Provisioned",
         "Training mentor pat.trainee@bma.test: no email account made; status moved to Provisional.",
         "Success"),
        ("Provisioning", "Login Provisioned",
         "CRM login pat.trainee@bma.test created for a training mentor; no welcome email sent.",
         "Success"),
    ]


def test_the_sweep_page_reads_training_in_both_columns():
    from pathlib import Path
    js = (Path(__file__).resolve().parent.parent / "mentoradmin/frontend/app.js").read_text()
    assert 'mb.status === "training") return verifyNote("training mentor, no email account")' in js
    assert 'g.status === "training") return verifyNote("training mentor")' in js


# --- the set-up window's title for a training mentor (topic 146, answer 146.3) --

def _trainee_record_client():
    return ContactClient(
        record={"id": "m1", "name": "Pat Trainee", "contactRecordId": "c1",
                "mentorStatus": service.STATUS_ACCEPTED_PROVISIONAL},
        contact={"firstName": "Pat", "lastName": "Trainee",
                 "emailAddress": "pat.trainee@bma.test"},
    )


@pytest.mark.asyncio
async def test_get_mentor_says_a_training_mentor_is_one(training_on):
    rec = await service.get_mentor(_trainee_record_client(), "m1", metrics=None)
    assert rec["trainingMentor"] is True


@pytest.mark.asyncio
async def test_get_mentor_says_nothing_for_an_ordinary_mentor(training_on):
    client = ContactClient(
        record={"id": "m1", "name": "Jane Mentor", "contactRecordId": "c1"},
        contact={"emailAddress": "jane@example.com"},
    )
    rec = await service.get_mentor(client, "m1", metrics=None)
    assert "trainingMentor" not in rec


@pytest.mark.asyncio
async def test_get_mentor_says_nothing_with_the_switch_off(monkeypatch):
    monkeypatch.delenv("TRAINING_MENTORS", raising=False)
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", TRAINING_DOMAIN)
    get_settings.cache_clear()
    try:
        rec = await service.get_mentor(_trainee_record_client(), "m1", metrics=None)
    finally:
        get_settings.cache_clear()
    assert "trainingMentor" not in rec


def _setup_words(*calls):
    import json
    import shutil
    import subprocess
    from pathlib import Path
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    js = (Path(__file__).resolve().parent.parent / "mentoradmin/frontend/app.js").read_text()
    fn = js[js.index("  function setupWords("):js.index("  function rebaseline(")]
    script = fn + "console.log(JSON.stringify(" + json.dumps(list(calls)) + \
        ".map(function (c) { return setupWords(c[0], c[1], c[2]); })));"
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_the_window_title_names_a_training_mentor_and_nothing_else():
    assert _setup_words(
        ["mentor", "email account", True], ["mentor", "login", True],
        ["member", "login", True],
        ["mentor", "email account", False], ["mentor", "login", False],
        ["member", "email account", False], ["mentor", None, False],
    ) == [
        "a training mentor", "a training mentor's login", "a training member's login",
        "the mentor's email account", "the mentor's login",
        "the member's email account", "the mentor's login",
    ]


def test_the_title_banner_and_busy_line_share_the_one_wording():
    from pathlib import Path
    js = (Path(__file__).resolve().parent.parent / "mentoradmin/frontend/app.js").read_text()
    assert '"Saved. Setting up " + setupWords(personWord(current), what, current.trainingMentor)' in js
    assert 'h.textContent = "Setting up " + setupWords(who, what, training);' in js
    assert '"Still setting up " + setupWords(who, what, training)' in js
    assert "Setting up the \" + who" not in js
