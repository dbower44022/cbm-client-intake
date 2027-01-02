"""Session Management engine: config, service (list/detail/create/update), and
router auth-gating — across the three domains."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from forms import info_request
from sessions import details, service
from sessions.config import DOMAINS, MENTOR, PARTNER, SPONSOR
from tests import pictures

_USER = {"userId": "u1", "userName": "boss", "name": "The Boss", "isAdmin": True, "token": "tok"}


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


# --- fake CRM client -------------------------------------------------------

class Fake:
    def __init__(self, *, mentors=None, contacts=None, related=None, records=None, meta_fields=None, acl=None, entity_lists=None):
        self.mentors = mentors or []            # rows returned by list(CMentorProfile)
        self.contacts = contacts or []          # rows returned by list(Contact)
        self.entity_lists = entity_lists or {}  # entity -> [rows] for plain list()
        self.related = related or {}            # link name -> [rows]
        self.records = dict(records or {})      # (entity, id) -> dict
        self.meta_fields = meta_fields or {}
        self.acl = acl or {}                    # {entity: {"edit": "no"|"all"|...}}
        self.created = []
        self.updates = []
        self.relates = []
        self.unrelates = []
        self.list_calls = []
        self._seq = 0

    async def list(self, entity, **kw):
        self.list_calls.append((entity, kw))
        if entity in self.entity_lists:  # honors offset/max_size (pagination)
            rows = self.entity_lists[entity]
            off = kw.get("offset") or 0
            size = kw.get("max_size") or len(rows)
            return {"list": rows[off:off + size]}
        if entity == "CMentorProfile":
            return {"list": self.mentors}
        if entity == "Contact":
            return {"list": self.contacts}
        return {"list": []}

    async def list_related(self, entity, record_id, link, **kw):
        return {"list": self.related.get(link, [])}

    async def get(self, entity, record_id, select=None):
        return dict(self.records.get((entity, record_id), {}), id=record_id)

    async def create(self, entity, payload):
        self._seq += 1
        rid = f"{entity.lower()}-{self._seq}"
        self.created.append((entity, payload))
        self.records[(entity, rid)] = dict(payload, id=rid)
        return {"id": rid}

    async def update(self, entity, record_id, payload):
        self.updates.append((entity, record_id, payload))
        rec = self.records.setdefault((entity, record_id), {"id": record_id})
        rec.update(payload)
        return {"id": record_id}

    async def relate(self, entity, record_id, link, related_id):
        self.relates.append((entity, record_id, link, related_id))

    async def unrelate(self, entity, record_id, link, related_id):
        self.unrelates.append((entity, record_id, link, related_id))

    async def metadata(self, key):
        return self.meta_fields

    async def app_user(self):
        return {"acl": {"table": self.acl}}

    async def upload_attachment(self, *, filename, content_type, data_base64,
                                related_type, field, role="Attachment"):
        self._seq += 1
        aid = f"att-{self._seq}"
        self.attachments = getattr(self, "attachments", [])
        self.attachments.append({
            "id": aid, "filename": filename, "type": content_type,
            "relatedType": related_type, "field": field, "role": role,
            "size_b64": len(data_base64),
        })
        return aid

    async def download_attachment(self, attachment_id):
        return b"img-bytes-" + attachment_id.encode(), "image/png"


# --- config ----------------------------------------------------------------

def test_domains_registered():
    assert set(DOMAINS) == {"mentorsessions", "partnersessions", "sponsorsessions"}


def test_domain_links_match_crm():
    """Lock the live-verified CSession parent links / reverse links per domain."""
    assert MENTOR.session_parent_link == "engagement" and MENTOR.session_parent_fk == "engagementId"
    assert MENTOR.manager_owned_link == "engagements1"
    assert MENTOR.manager_comentor_link == "engagements"  # reverse of additionalMentors
    assert MENTOR.parent_sessions_link == "engagementSessions"
    assert MENTOR.supports_comentor is True
    assert MENTOR.status_values == ()  # no status pre-filter — the grid loads all

    assert PARTNER.session_parent_link == "partnerSession" and PARTNER.session_parent_fk == "partnerSessionId"
    assert PARTNER.manager_owned_link == "managedPartners"
    # Additional managers (v0.251.0, Doug's requirement 2026-10-11, both doors):
    # CPartnerProfile.additionalManagers <-> CMentorProfile.comanagedPartners.
    assert PARTNER.manager_comentor_link == "comanagedPartners"
    assert PARTNER.parent_sessions_link == "sessions"
    assert PARTNER.supports_comentor is True
    assert PARTNER.comanager_link == "additionalManagers"
    assert MENTOR.comanager_link == "additionalMentors"

    assert SPONSOR.session_parent_link == "sponsorProfile" and SPONSOR.session_parent_fk == "sponsorProfileId"
    assert SPONSOR.manager_owned_link == "managedSponsors"  # reverse of cBMSponsorManager
    assert SPONSOR.parent_sessions_link == "sponsorSessions"
    assert SPONSOR.manager_comentor_link == "comanagedSponsors"
    assert SPONSOR.comanager_link == "additionalManagers" and SPONSOR.supports_comentor is True


# --- resolve manager profile ----------------------------------------------

@pytest.mark.asyncio
async def test_resolve_manager_profile_single_field():
    fake = Fake(mentors=[{"id": "p9", "assignedUserId": "u1"}, {"id": "pX", "assignedUserId": "u2"}])
    assert await service.resolve_manager_profile(fake, "u1") == "p9"


@pytest.mark.asyncio
async def test_resolve_manager_profile_collaborators_field():
    # prod: CMentorProfile uses assignedUsers (collaborators), not assignedUser.
    fake = Fake(mentors=[{"id": "p9", "assignedUsersIds": ["u1"]}])
    assert await service.resolve_manager_profile(fake, "u1") == "p9"


@pytest.mark.asyncio
async def test_resolve_manager_profile_none_when_unlinked():
    fake = Fake(mentors=[{"id": "pX", "assignedUserId": "u2"}])
    assert await service.resolve_manager_profile(fake, "u1") is None


# --- default meeting link (Zoom PMI preference) -----------------------------

_PMI_META = {
    "preferredMeetingProvider": {
        "type": "enum", "options": ["Google Meet", "Zoom Personal Meeting"],
    },
    "zoomPersonalLink": {"type": "url"},
}


@pytest.mark.asyncio
async def test_default_meeting_link_none_until_crm_has_the_fields():
    fake = Fake(mentors=[{"id": "p9", "assignedUserId": "u1"}])
    assert await service.default_meeting_link(fake, "u1") is None


@pytest.mark.asyncio
async def test_default_meeting_link_returns_the_pmi_link():
    fake = Fake(
        mentors=[{"id": "p9", "assignedUserId": "u1"}],
        records={("CMentorProfile", "p9"): {
            "preferredMeetingProvider": "Zoom Personal Meeting",
            "zoomPersonalLink": "  https://us05web.zoom.us/j/123?pwd=x  ",
        }},
        meta_fields=_PMI_META,
    )
    link = await service.default_meeting_link(fake, "u1")
    assert link == "https://us05web.zoom.us/j/123?pwd=x"


@pytest.mark.asyncio
async def test_default_meeting_link_none_for_meet_preference_or_blank_link():
    # Google Meet preference (or unset) => None, even with a stored link.
    fake = Fake(
        mentors=[{"id": "p9", "assignedUserId": "u1"}],
        records={("CMentorProfile", "p9"): {
            "preferredMeetingProvider": "Google Meet",
            "zoomPersonalLink": "https://us05web.zoom.us/j/123",
        }},
        meta_fields=_PMI_META,
    )
    assert await service.default_meeting_link(fake, "u1") is None
    # Zoom preference but no stored link => None (falls back to Meet).
    fake.records[("CMentorProfile", "p9")] = {
        "preferredMeetingProvider": "Zoom Personal Meeting", "zoomPersonalLink": "",
    }
    assert await service.default_meeting_link(fake, "u1") is None


@pytest.mark.asyncio
async def test_default_meeting_link_none_without_profile_and_on_failure():
    assert await service.default_meeting_link(Fake(meta_fields=_PMI_META), "u1") is None

    class Boom(Fake):
        async def metadata(self, key):
            raise EspoError("metadata down")

    assert await service.default_meeting_link(Boom(), "u1") is None


@pytest.mark.asyncio
async def test_resolve_manager_profile_membership_not_first_entry():
    """P2 (reliability review 2026-07-17): on the collaborators shape a profile
    listing someone else FIRST must still resolve as the mentor's own — and the
    mentor must never resolve a profile they merely appear on ahead of their
    own... i.e. membership over the WHOLE list, not [0]."""
    fake = Fake(mentors=[{"id": "p9", "assignedUsersIds": ["u-other", "u1"]}])
    assert await service.resolve_manager_profile(fake, "u1") == "p9"
    # And a user on NO profile still resolves to None even when lists are long.
    assert await service.resolve_manager_profile(fake, "u-absent") is None


@pytest.mark.asyncio
async def test_resolve_manager_profile_prefers_active_when_several_match():
    """One login on several profiles (Lakeside, Jordan Mentor, 2026-09-15: a
    mass Assigned Users edit put the login on an empty Under Review profile
    that sorted FIRST, so the grid showed no clients). The Active profile wins
    regardless of list order; with no Active profile the first still wins."""
    fake = Fake(mentors=[
        {"id": "pU", "name": "Charles Farris", "mentorStatus": "Under Review", "assignedUsersIds": ["u1"]},
        {"id": "p9", "name": "Jordan Mentor", "mentorStatus": "Active", "assignedUsersIds": ["u1"]},
        {"id": "pX", "name": "Someone Else", "mentorStatus": "Active", "assignedUsersIds": ["u2"]},
    ])
    assert await service.resolve_manager_profile(fake, "u1") == "p9"
    cands = await service.resolve_manager_profiles(fake, "u1")
    assert [c["id"] for c in cands] == ["pU", "p9"]
    # Two Active: the first in CRM order, deterministically.
    assert service.choose_manager_profile([
        {"id": "a", "name": "A", "mentorStatus": "Active"},
        {"id": "b", "name": "B", "mentorStatus": "Active"},
    ]) == "a"
    # No Active at all: today's behaviour, the first match.
    assert service.choose_manager_profile([
        {"id": "a", "name": "A", "mentorStatus": "Under Review"},
        {"id": "b", "name": "B", "mentorStatus": ""},
    ]) == "a"
    assert service.choose_manager_profile([]) is None


# --- list_records ----------------------------------------------------------

@pytest.mark.asyncio
async def test_list_records_names_every_profile_when_several_match():
    """The grid acts as the Active profile AND reports every candidate, so an
    administrator knows which Assigned Users to clear. One match: no report."""
    related = {"engagements1": [{"id": "E1", "name": "Wiley Coyote", "engagementStatus": "Active",
                                 "createdAt": "2026-08-31 00:00:00"}]}

    class Recording(Fake):
        def __init__(self, **kw):
            super().__init__(**kw)
            self.related_reads = []

        async def list_related(self, entity, record_id, link, **kw):
            self.related_reads.append((entity, record_id, link))
            return await super().list_related(entity, record_id, link, **kw)

    fake = Recording(
        mentors=[
            {"id": "pU", "name": "Charles Farris", "mentorStatus": "Under Review", "assignedUsersIds": ["u1"]},
            {"id": "p9", "name": "Jordan Mentor", "mentorStatus": "Active", "assignedUsersIds": ["u1"]},
        ],
        related=related,
    )
    res = await service.list_records(MENTOR, fake, _USER)
    assert res["profileFound"] is True
    assert [r["id"] for r in res["records"]] == ["E1"]
    assert res["profileChoice"] == {
        "chosenId": "p9",
        "candidates": [
            {"id": "pU", "name": "Charles Farris", "status": "Under Review"},
            {"id": "p9", "name": "Jordan Mentor", "status": "Active"},
        ],
    }
    # The reverse links were read on the CHOSEN profile, not the first match.
    assert fake.related_reads and all(rid == "p9" for _, rid, _ in fake.related_reads)

    one = Fake(mentors=[{"id": "p9", "name": "Jordan Mentor", "mentorStatus": "Active",
                         "assignedUsersIds": ["u1"]}], related=related)
    res = await service.list_records(MENTOR, one, _USER)
    assert "profileChoice" not in res


@pytest.mark.asyncio
async def test_list_records_no_profile():
    # Mentor is a reverse-link domain: no linked CMentorProfile => empty +
    # profileFound False. (Partner/sponsor are list_all and never resolve it.)
    fake = Fake(mentors=[])
    res = await service.list_records(MENTOR, fake, _USER)
    assert res == {"records": [], "profileFound": False}


@pytest.mark.asyncio
async def test_sponsor_list_is_all_records_without_mentor_profile_read():
    """Sponsor is a list_all domain (2026-07-20): every CSponsorProfile the
    user's ACL can read, WITHOUT resolving their CMentorProfile — a sponsor-team
    role with no CMentorProfile grant must still load the grid."""

    class NoMentorRead(Fake):
        async def list(self, entity, select=None, max_size=200, offset=0, order_by=None, order=None):
            if entity == "CMentorProfile":
                raise AssertionError("sponsor list must never read CMentorProfile")
            return await super().list(entity, select=select, max_size=max_size,
                                      offset=offset, order_by=order_by, order=order)

    fake = NoMentorRead(
        mentors=[],  # user has NO linked profile — must not matter
        entity_lists={"CSponsorProfile": [
            {"id": "S1", "name": "Generous Corp", "sponsorCompanyName": "Generous Co",
             "sponsorContactName": "Sam", "sponsorContactId": "c9",
             "cBMSponsorManagerName": "Milt Sierra", "cBMSponsorManagerId": "mp7",
             "createdAt": "2026-01-02 00:00:00"},
        ]},
    )
    res = await service.list_records(SPONSOR, fake, _USER)
    assert res["profileFound"] is True
    row = res["records"][0]
    assert row["id"] == "S1" and row["name"] == "Generous Corp"
    assert row["company"] == "Generous Co"
    assert row["contact"] == "Sam" and row["contactId"] == "c9"
    # Sponsor Manager column links to the manager's mentor-profile pop-up.
    assert row["mentor"] == "Milt Sierra" and row["mentorId"] == "mp7"


@pytest.mark.asyncio
async def test_list_records_maps_columns():
    # Partner is a list_all domain: rows come from a plain CPartnerProfile list
    # (the user's ACL is the gate), not the manager's reverse link.
    fake = Fake(
        entity_lists={"CPartnerProfile": [
            {"id": "P1", "name": "Acme", "partnershipStatus": "Active",
             "partnerCompanyName": "Acme Co", "primaryPartnercontactName": "Pat",
             "primaryPartnercontactId": "c1", "partnershipStartDate": "2026-01-15",
             "partnerManagerName": "Milt Sierra", "partnerManagerId": "mp7",
             "createdAt": "2026-01-02 00:00:00"},
        ]},
    )
    res = await service.list_records(PARTNER, fake, _USER)
    assert res["profileFound"] is True
    row = res["records"][0]
    assert row["id"] == "P1" and row["name"] == "Acme"
    assert row["status"] == "Active" and row["company"] == "Acme Co"
    # trailing date column (Start Date) + primary-contact id for the pop-up link
    assert row["startDate"] == "2026-01-15"
    assert row["contact"] == "Pat" and row["contactId"] == "c1"
    # Partner Manager column links to the manager's mentor-profile pop-up
    # (whose email rows are compose links — the quick-email path).
    assert row["mentor"] == "Milt Sierra" and row["mentorId"] == "mp7"


@pytest.mark.asyncio
async def test_mentor_list_maps_next_session_and_start_inline():
    # Mentor grid lays both date columns out inline (Next Session + Start Date),
    # so no trailing date column is added.
    fake = Fake(
        mentors=[{"id": "p9", "assignedUserId": "u1"}],
        related={"engagements1": [
            {"id": "E1", "name": "Acme Eng", "engagementStatus": "Active",
             "engagementClientName": "Acme LLC", "clientOrganizationName": "Acme Co",
             "primaryEngagementContactName": "Pat", "primaryEngagementContactId": "c1",
             "nextSessionDateTime": "2026-08-04 15:30:00",
             "engagementStartDate": "2026-01-15", "createdAt": "2026-01-02 00:00:00"},
        ]},
    )
    res = await service.list_records(MENTOR, fake, _USER)
    row = res["records"][0]
    assert row["nextSession"] == "2026-08-04 15:30:00"
    assert row["startDate"] == "2026-01-15"
    assert row["company"] == "Acme Co" and row["client"] == "Acme LLC"
    assert row["contact"] == "Pat" and row["contactId"] == "c1"
    assert "created" not in row  # no trailing Created date column for mentor
    assert MENTOR.list_date_column is None


@pytest.mark.asyncio
async def test_mentor_list_includes_comentored_engagements():
    # Engagements where the mentor is a CO-mentor (additionalMentors reverse
    # link "engagements") are merged into the list, deduped against the ones
    # they're the assigned mentor of.
    fake = Fake(
        mentors=[{"id": "p9", "assignedUserId": "u1"}],
        related={
            "engagements1": [
                {"id": "E1", "name": "Mine", "engagementStatus": "Active",
                 "createdAt": "2026-01-03"},
            ],
            "engagements": [
                {"id": "E2", "name": "Co-mentored", "engagementStatus": "Active",
                 "createdAt": "2026-01-04"},
                {"id": "E1", "name": "Mine", "engagementStatus": "Active",
                 "createdAt": "2026-01-03"},  # also assigned — must not duplicate
            ],
        },
    )
    res = await service.list_records(MENTOR, fake, _USER)
    ids = [r["id"] for r in res["records"]]
    assert sorted(ids) == ["E1", "E2"]
    assert len(ids) == 2  # deduped


@pytest.mark.asyncio
async def test_sponsor_list_lists_all_readable():
    # The sponsor grid shows ALL sponsors the user can read (Doug's ruling
    # 2026-07-20, the partner precedent) — no manager-profile resolution, no
    # reverse-link read, and profileFound is True even without a linked profile.
    class Recording(Fake):
        def __init__(self, **kw):
            super().__init__(**kw)
            self.related_calls = []

        async def list_related(self, entity, record_id, link, **kw):
            self.related_calls.append(link)
            return await super().list_related(entity, record_id, link, **kw)

    fake = Recording(
        mentors=[],  # no linked profile — must not matter
        entity_lists={"CSponsorProfile": [
            {"id": "S1", "name": "Generous Corp", "createdAt": "2026-01-02"},
            {"id": "S2", "name": "Benefactor Inc", "createdAt": "2026-01-03"},
        ]},
    )
    res = await service.list_records(SPONSOR, fake, _USER)
    assert res["profileFound"] is True
    assert {r["id"] for r in res["records"]} == {"S1", "S2"}
    assert fake.related_calls == []  # never touches the reverse links
    assert not any(e == "CMentorProfile" for e, _ in fake.list_calls)


@pytest.mark.asyncio
async def test_partner_list_lists_all_readable():
    # The partner grid shows ALL partners the user can read (Doug's ruling
    # 2026-07-18) — no manager-profile resolution, no reverse-link read, and
    # profileFound is True even for a user with no linked CMentorProfile.
    class Recording(Fake):
        def __init__(self, **kw):
            super().__init__(**kw)
            self.related_calls = []

        async def list_related(self, entity, record_id, link, **kw):
            self.related_calls.append(link)
            return await super().list_related(entity, record_id, link, **kw)

    fake = Recording(
        mentors=[],  # no linked profile — must not matter
        entity_lists={"CPartnerProfile": [
            {"id": "P1", "name": "Acme", "createdAt": "2026-01-02"},
            {"id": "P2", "name": "Globex", "createdAt": "2026-01-03"},
        ]},
    )
    res = await service.list_records(PARTNER, fake, _USER)
    assert res["profileFound"] is True
    assert {r["id"] for r in res["records"]} == {"P1", "P2"}
    assert fake.related_calls == []  # never touches the reverse links
    assert not any(e == "CMentorProfile" for e, _ in fake.list_calls)


@pytest.mark.asyncio
async def test_partner_list_paginates_past_one_page():
    # More partners than one CRM page (200) — the plain list pages through.
    rows = [{"id": f"P{i}", "name": f"Partner {i}", "createdAt": "2026-01-02"}
            for i in range(250)]
    fake = Fake(entity_lists={"CPartnerProfile": rows})
    res = await service.list_records(PARTNER, fake, _USER)
    assert len(res["records"]) == 250


@pytest.mark.asyncio
async def test_mentor_list_includes_all_statuses():
    # The grid loads every engagement (any status); the UI's status filter narrows.
    fake = Fake(
        mentors=[{"id": "p9", "assignedUserId": "u1"}],
        related={"engagements1": [
            {"id": "E1", "name": "Active one", "engagementStatus": "Active", "createdAt": "2026-01-03"},
            {"id": "E2", "name": "Done one", "engagementStatus": "Completed", "createdAt": "2026-01-04"},
            {"id": "E3", "name": "Pending one", "engagementStatus": "Pending Acceptance", "createdAt": "2026-01-05"},
        ]},
    )
    res = await service.list_records(MENTOR, fake, _USER)
    ids = {r["id"] for r in res["records"]}
    assert ids == {"E1", "E2", "E3"}  # nothing excluded


@pytest.mark.asyncio
async def test_mentor_list_company_falls_back_to_profile_linked_company():
    # Intake-created engagements carry the Account on CClientProfile.linkedCompany
    # only (CEngagement.clientOrganization is null — the prod Agape case), so the
    # company is resolved through the client profile.
    fake = Fake(
        mentors=[{"id": "p9", "assignedUserId": "u1"}],
        related={"engagements1": [
            {"id": "E1", "name": "Agape — Intake", "engagementStatus": "Active",
             "engagementClientId": "cp1", "engagementClientName": "Agape W8loss",
             "createdAt": "2026-01-03"},
        ]},
        records={("CClientProfile", "cp1"):
                 {"linkedCompanyId": "a1", "linkedCompanyName": "Agape W8loss"}},
    )
    res = await service.list_records(MENTOR, fake, _USER)
    row = res["records"][0]
    assert row["company"] == "Agape W8loss"
    # the company pop-up aggregate carries the resolved Account too
    peek = {p["entity"]: p["id"] for p in row["companyPeek"]}
    assert peek == {"Account": "a1", "CClientProfile": "cp1"}


@pytest.mark.asyncio
async def test_company_fallback_degrades_when_profile_unreadable():
    class Forbidden(Fake):
        async def get(self, entity, record_id, select=None):
            if entity == "CClientProfile":
                raise EspoError("HTTP 403: forbidden")
            return await super().get(entity, record_id, select)

    fake = Forbidden(
        mentors=[{"id": "p9", "assignedUserId": "u1"}],
        related={"engagements1": [
            {"id": "E1", "name": "Agape — Intake", "engagementStatus": "Active",
             "engagementClientId": "cp1", "createdAt": "2026-01-03"},
        ]},
    )
    res = await service.list_records(MENTOR, fake, _USER)  # must not raise
    assert res["records"][0]["company"] is None


# --- get_detail ------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_detail_assembles_partner():
    fake = Fake(
        records={("CPartnerProfile", "P1"): {
            "name": "Acme", "partnershipStatus": "Active",
            "partnerCompanyName": "Acme Co", "partnerCompanyId": "acct1",
            "primaryPartnercontactId": "cprimary", "partnerNotes": "<p>key relationship</p>"}},
        related={
            "contacts": [{"id": "c1", "name": "Pat", "emailAddress": "pat@x.org"}],
            "sessions": [{"id": "s1", "name": "Kickoff", "status": "Held",
                          "dateStart": "2026-02-01 10:00:00", "sessionNotes": "<p>went well</p>"}],
            # attendees are read via the sessionAttendees relationship link
            "sessionAttendees": [{"id": "c1", "name": "Pat"}, {"id": "c9", "name": "Dana"}],
        },
    )
    d = await service.get_detail(PARTNER, fake, "P1")
    assert d["name"] == "Acme"
    # curated Overview facts (in config order), grouped into sections, with the
    # company linkable to a peek
    status = next(i for i in d["overview"] if i["label"] == "Partnership status")
    # The Overview status picker on every domain (Doug, 10-21-26).
    assert status == {"label": "Partnership status", "value": "Active",
                      "type": "badge", "block": False, "section": "key", "statusEdit": True}
    # single "Company" link aggregates the Account + the partner profile (parent)
    company = next(i for i in d["overview"] if i["label"] == "Company")
    assert company["value"] == "Acme Co"
    assert company["link"]["aggregate"] == [
        {"entity": "Account", "id": "acct1"},
        {"entity": "CPartnerProfile", "id": "P1"},
    ]
    # aggregated note feed carries each session's notes + attendees, stamped with time
    assert d["noteFeed"][0]["notes"] == "<p>went well</p>"
    assert d["noteFeed"][0]["dateStart"] == "2026-02-01 10:00:00"
    assert d["noteFeed"][0]["attendees"] == ["Pat", "Dana"]
    assert d["contacts"][0]["email"] == "pat@x.org"
    assert d["primaryContactId"] == "cprimary"
    assert d["sessions"][0]["status"] == "Held"
    # the same attendee names feed the Sessions grid's Participants column
    assert d["sessions"][0]["participants"] == ["Pat", "Dana"]
    # overall (partner-level) notes surface above the per-session feed, with
    # the entity/attr the Overview's inline editor PUTs through /details.
    assert d["overallNotes"] == {
        "label": "Partner Notes", "value": "<p>key relationship</p>", "type": "html",
        "entity": "CPartnerProfile", "attr": "partnerNotes",
    }
    # the only session is in the past => nothing scheduled ahead
    assert d["nextSession"] is None
    assert "coMentors" not in d  # partner domain has no co-mentors


@pytest.mark.asyncio
async def test_get_detail_overall_notes_panel_always_present():
    # Doug's ruling 2026-07-18: the record-level notes panel (Partner Notes /
    # Engagement Notes / Sponsor Notes) always shows at the top of the Overview
    # — an empty field returns an empty-value panel (the frontend renders a
    # muted placeholder), never None.
    fake = Fake(records={("CPartnerProfile", "P1"): {"name": "Acme"}})  # no partnerNotes
    d = await service.get_detail(PARTNER, fake, "P1")
    assert d["overallNotes"] == {
        "label": "Partner Notes", "value": "", "type": "html",
        "entity": "CPartnerProfile", "attr": "partnerNotes",
    }


@pytest.mark.asyncio
async def test_get_detail_next_session_is_soonest_upcoming():
    fake = Fake(
        records={("CPartnerProfile", "P1"): {"name": "Acme"}},
        related={"sessions": [
            {"id": "past", "dateStart": "2020-01-01 09:00:00"},
            {"id": "soon", "name": "Check-in", "sessionType": "Partner Session", "status": "Scheduled",
             "dateStart": "2099-03-01 09:00:00", "videoMeetingLink": "https://meet.example/x"},
            {"id": "later", "status": "Scheduled", "dateStart": "2099-09-01 09:00:00"},
        ]},
    )
    d = await service.get_detail(PARTNER, fake, "P1")
    assert d["nextSession"]["id"] == "soon"  # earliest still in the future
    assert d["nextSession"]["name"] == "Check-in"
    assert d["nextSession"]["videoMeetingLink"] == "https://meet.example/x"


@pytest.mark.asyncio
async def test_get_detail_note_feed_sorted_desc():
    fake = Fake(
        records={("CPartnerProfile", "P1"): {"name": "Acme"}},
        related={"sessions": [
            {"id": "old", "dateStart": "2026-01-01 09:00:00", "sessionNotes": "first"},
            {"id": "new", "dateStart": "2026-03-01 09:00:00", "sessionNotes": "latest"},
        ]},
    )
    d = await service.get_detail(PARTNER, fake, "P1")
    assert [n["id"] for n in d["noteFeed"]] == ["new", "old"]  # most recent first


@pytest.mark.asyncio
async def test_get_detail_company_falls_back_to_profile_linked_company():
    # Same fallback on the detail read: the Overview's aggregated Company link
    # gains the Account resolved through the client profile.
    fake = Fake(
        records={
            ("CEngagement", "E1"): {"name": "Agape — Intake", "engagementStatus": "Active",
                                    "engagementClientId": "cp1",
                                    "engagementClientName": "Agape W8loss"},
            ("CClientProfile", "cp1"): {"linkedCompanyId": "a1",
                                        "linkedCompanyName": "Agape W8loss"},
        },
    )
    d = await service.get_detail(MENTOR, fake, "E1")
    company = next(i for i in d["overview"] if i["label"] == "Company")
    assert company["value"] == "Agape W8loss"
    pairs = {p["entity"]: p["id"] for p in company["link"]["aggregate"]}
    assert pairs == {"Account": "a1", "CClientProfile": "cp1"}


@pytest.mark.asyncio
async def test_get_detail_carries_client_profile_id_for_analytics():
    """The Analytics tab renders a second, client-scoped dashboard alongside
    the engagement dashboard (Doug's §17.5 ruling 2). It needs the linked
    CClientProfile id — so the detail payload carries it as clientProfileId
    when the engagement has one, and None when it doesn't."""
    with_client = Fake(records={("CEngagement", "E1"): {
        "name": "Agape — Intake", "engagementStatus": "Active",
        "engagementClientId": "cp1", "engagementClientName": "Agape W8loss",
    }})
    d1 = await service.get_detail(MENTOR, with_client, "E1")
    assert d1["clientProfileId"] == "cp1"

    without_client = Fake(records={("CEngagement", "E2"): {
        "name": "Bare Engagement", "engagementStatus": "Active",
    }})
    d2 = await service.get_detail(MENTOR, without_client, "E2")
    assert d2["clientProfileId"] is None


@pytest.mark.asyncio
async def test_get_detail_overview_shows_assigned_mentor_above_cadence():
    # The assigned mentor is a key fact on the Overview rail, right above the
    # meeting cadence, linked to a CMentorProfile pop-up (Doug's ruling).
    fake = Fake(records={("CEngagement", "E1"): {
        "name": "Agape — Intake", "engagementStatus": "Active",
        "mentorProfileId": "mp1", "mentorProfileName": "Douglas Bower",
        "meetingCadence": "Weekly",
    }})
    d = await service.get_detail(MENTOR, fake, "E1")
    labels = [i["label"] for i in d["overview"]]
    assert labels.index("Assigned mentor") < labels.index("Meeting cadence")
    mentor = next(i for i in d["overview"] if i["label"] == "Assigned mentor")
    assert mentor["value"] == "Douglas Bower" and mentor["section"] == "key"
    assert mentor["link"] == {"entity": "CMentorProfile", "id": "mp1"}
    # its pop-up entity is allowlisted for the peek endpoint
    assert "CMentorProfile" in service.PEEK_FIELDS


@pytest.mark.asyncio
async def test_peek_allowlists_entities_and_drops_empties():
    fake = Fake(records={("Contact", "c1"): {
        "name": "Pat Lee", "emailAddress": "pat@x.org", "title": "COO", "phoneNumber": ""}})
    res = await service.peek(fake, "Contact", "c1")
    assert res["name"] == "Pat Lee"
    labels = {f["label"]: f["value"] for f in res["fields"]}
    assert labels["Email"] == "pat@x.org" and labels["Title"] == "COO"
    assert "Phone" not in labels  # empty value dropped

    with pytest.raises(service.SessionError):
        await service.peek(fake, "User", "u1")  # not on the allowlist


@pytest.mark.asyncio
async def test_peek_forbidden_read_degrades_to_restricted():
    """A 403 from the CRM (the user lacks read ACL on, e.g., the client's
    CClientProfile) must not become a 502 — peek returns a ``restricted`` marker
    so the pop-up shows a friendly note and the aggregate still renders the rest."""
    from core.espo import EspoError

    class Forbidden(Fake):
        async def get(self, entity, record_id, select=None):
            raise EspoError(
                f"get {entity}/{record_id} failed: HTTP 403 Forbidden"
            )

    res = await service.peek(Forbidden(), "CClientProfile", "cp1")
    assert res["restricted"] is True
    assert res["fields"] == [] and res["name"] is None


@pytest.mark.asyncio
async def test_peek_non_forbidden_error_propagates():
    """A non-403 CRM failure is still surfaced (mapped to 502 by the router)."""
    from core.espo import EspoError

    class Broken(Fake):
        async def get(self, entity, record_id, select=None):
            raise EspoError("get failed: HTTP 500 boom")

    with pytest.raises(EspoError):
        await service.peek(Broken(), "CClientProfile", "cp1")


@pytest.mark.asyncio
async def test_peek_contact_builds_copy_card_and_address():
    fake = Fake(records={("Contact", "c1"): {
        "name": "Pat Lee", "emailAddress": "pat@x.org", "phoneNumber": "+12165550142",
        "addressStreet": "1 Main St", "addressCity": "Cleveland",
        "addressState": "OH", "addressPostalCode": "44113"}})
    res = await service.peek(fake, "Contact", "c1")
    # paste-ready card: name, full address, email, phone (US display format)
    assert res["copyText"] == "Pat Lee\n1 Main St\nCleveland, OH 44113\npat@x.org\n(216) 555-0142"
    # a combined Address field is shown in the pop-up
    assert {"label": "Address", "value": "1 Main St\nCleveland, OH 44113", "type": "longtext"} in res["fields"]


@pytest.mark.asyncio
async def test_peek_mentor_profile_adds_personal_email_from_contact():
    """The mentor pop-up shows the linked Contact's personal (home) email right
    after the CBM address, so a colleague can also reach them personally."""
    fake = Fake(records={
        ("CMentorProfile", "mp1"): {
            "name": "Douglas Bower", "mentorType": "Mentor", "mentorStatus": "Active",
            "cbmEmail": "doug.bower@cbmentors.org", "contactRecordId": "c9"},
        ("Contact", "c9"): {"emailAddress": "doug@home.example"},
    })
    res = await service.peek(fake, "CMentorProfile", "mp1")
    labels = [f["label"] for f in res["fields"]]
    personal = next(f for f in res["fields"] if f["label"] == "Personal email")
    assert personal["value"] == "doug@home.example" and personal["type"] == "email"
    assert labels.index("Personal email") == labels.index("CBM email") + 1


@pytest.mark.asyncio
async def test_peek_mentor_profile_personal_email_without_cbm_email():
    # No CBM email stored: the personal email still shows, after the identity rows.
    fake = Fake(records={
        ("CMentorProfile", "mp1"): {
            "name": "Douglas Bower", "mentorType": "Mentor", "mentorStatus": "Active",
            "contactRecordId": "c9"},
        ("Contact", "c9"): {"emailAddress": "doug@home.example"},
    })
    res = await service.peek(fake, "CMentorProfile", "mp1")
    labels = [f["label"] for f in res["fields"]]
    assert labels == ["Mentor type", "Status", "Personal email"]


@pytest.mark.asyncio
async def test_peek_mentor_profile_personal_email_best_effort():
    """No linked Contact, or a forbidden/failed Contact read, just omits the row
    — it never breaks the pop-up."""
    fake = Fake(records={
        ("CMentorProfile", "mp1"): {"name": "D", "mentorStatus": "Active"}})
    res = await service.peek(fake, "CMentorProfile", "mp1")
    assert "Personal email" not in {f["label"] for f in res["fields"]}

    class ContactForbidden(Fake):
        async def get(self, entity, record_id, select=None):
            if entity == "Contact":
                raise EspoError("get Contact failed: HTTP 403 Forbidden")
            return await super().get(entity, record_id, select)

    fake2 = ContactForbidden(records={
        ("CMentorProfile", "mp1"): {"name": "D", "mentorStatus": "Active",
                                    "contactRecordId": "c9"}})
    res2 = await service.peek(fake2, "CMentorProfile", "mp1")
    assert "Personal email" not in {f["label"] for f in res2["fields"]}


@pytest.mark.asyncio
async def test_get_detail_includes_comentors_for_mentor():
    fake = Fake(
        records={("CEngagement", "E1"): {"name": "Eng", "engagementStatus": "Active"}},
        related={"additionalMentors": [
            {"id": "m2", "name": "Co Mentor", "contactRecordId": "ct9"},
            {"id": "m3", "name": "No Contact"},  # no linked Contact => not linkable
        ]},
    )
    d = await service.get_detail(MENTOR, fake, "E1")
    assert d["supportsComentor"] is True
    # each CBM contact carries its linked Contact id so the Overview can link to
    # the contact-info pop-up (None when no Contact is linked).
    assert d["coMentors"] == [
        {"id": "m2", "name": "Co Mentor", "contactId": "ct9"},
        {"id": "m3", "name": "No Contact", "contactId": None},
    ]


@pytest.mark.asyncio
async def test_get_detail_includes_additional_managers_for_a_funder():
    """Partner / funder records carry additional managers since v0.251.0 —
    read through the domain's own link, feature-detected on the live CRM."""
    fake = Fake(
        records={("CSponsorProfile", "S1"): {"name": "Harrowgate"}},
        related={"additionalManagers": [{"id": "m2", "name": "Sally Sponsor", "contactRecordId": "ct2"}]},
        meta_fields={"type": "hasMany", "entity": "CMentorProfile"},
    )
    d = await service.get_detail(SPONSOR, fake, "S1")
    assert d["supportsComentor"] is True
    assert d["coMentors"] == [{"id": "m2", "name": "Sally Sponsor", "contactId": "ct2"}]


@pytest.mark.asyncio
async def test_get_detail_stays_dark_on_a_crm_without_the_additional_managers_link():
    class NoLink(Fake):
        async def metadata(self, key):
            if ".links." in key:
                return None  # a key the CRM does not have answers nothing
            return self.meta_fields
    fake = NoLink(records={("CPartnerProfile", "P1"): {"name": "Key Bank"}},
                  related={"additionalManagers": [{"id": "m2", "name": "X"}]})
    d = await service.get_detail(PARTNER, fake, "P1")
    assert d["supportsComentor"] is False and "coMentors" not in d


@pytest.mark.asyncio
async def test_add_and_remove_additional_manager_on_a_partner_relate_and_note_only():
    """On a partner / funder the add is the link plus a history note: no
    visibility stamps (those roles read at team level, and the record types
    carry the single assignedUser only) and no session backfill."""
    notes = []

    async def fake_note(client, parent_type, parent_id, text):
        notes.append((parent_type, parent_id, text)); return True

    import sessions.service as svc
    orig = svc.post_stream_note
    svc.post_stream_note = fake_note
    try:
        fake = Fake(records={("CMentorProfile", "m2"): {"name": "Pat Partner", "assignedUserId": "u9"}})
        res = await service.add_comentor(fake, "P1", "m2", actor="Mark", cfg=PARTNER)
        assert res == {"status": "ok"}
        assert fake.relates == [("CPartnerProfile", "P1", "additionalManagers", "m2")]
        assert fake.updates == []                      # no stamps
        assert notes[-1][:2] == ("CPartnerProfile", "P1") and "additional manager Pat Partner" in notes[-1][2]
        res = await service.remove_comentor(fake, "P1", "m2", actor="Mark", cfg=PARTNER)
        assert fake.unrelates == [("CPartnerProfile", "P1", "additionalManagers", "m2")]
        assert "Removed additional manager Pat Partner" in notes[-1][2]
    finally:
        svc.post_stream_note = orig


@pytest.mark.asyncio
async def test_promote_additional_manager_swaps_with_the_former_manager():
    """Doug's request 2026-10-12: "Make primary" on a CBM contact. The manager
    link is written first (as the user), the new manager leaves the additional
    managers, and the FORMER manager joins them (Doug's ruling: option 1, the
    non-destructive swap)."""
    notes = []

    async def fake_note(client, parent_type, parent_id, text):
        notes.append((parent_type, parent_id, text)); return True

    import sessions.service as svc
    orig = svc.post_stream_note
    svc.post_stream_note = fake_note
    try:
        fake = Fake(
            records={
                ("CSponsorProfile", "S1"): {"name": "Harrowgate", "cBMSponsorManagerId": "m1"},
                ("CMentorProfile", "m1"): {"name": "Sally Sponsor"},
                ("CMentorProfile", "m2"): {"name": "Pat Partner"},
            },
            related={"additionalManagers": [{"id": "m2", "name": "Pat Partner"}]},
        )
        res = await service.promote_comanager(SPONSOR, fake, "S1", "m2", actor="Mark")
        assert res["changed"] is True and res["name"] == "Pat Partner"
        assert res["formerProfileId"] == "m1" and res["formerName"] == "Sally Sponsor"
        assert "warning" not in res
        assert fake.updates == [("CSponsorProfile", "S1", {"cBMSponsorManagerId": "m2"})]
        assert fake.unrelates == [("CSponsorProfile", "S1", "additionalManagers", "m2")]
        assert fake.relates == [("CSponsorProfile", "S1", "additionalManagers", "m1")]
        assert notes[-1][:2] == ("CSponsorProfile", "S1")
        assert "Pat Partner set as the funder manager" in notes[-1][2]
        assert "Sally Sponsor kept as an additional manager" in notes[-1][2]
    finally:
        svc.post_stream_note = orig


@pytest.mark.asyncio
async def test_promote_additional_manager_refuses_a_stranger_and_noops_the_manager():
    fake = Fake(
        records={("CPartnerProfile", "P1"): {"name": "Key Bank", "partnerManagerId": "m1"}},
        related={"additionalManagers": [{"id": "m2", "name": "Pat"}]},
    )
    with pytest.raises(service.SessionError):
        await service.promote_comanager(PARTNER, fake, "P1", "m9")
    assert fake.updates == [] and fake.relates == [] and fake.unrelates == []
    # The engagement never offers it — its mentor is Client Administration's.
    with pytest.raises(service.SessionError):
        await service.promote_comanager(MENTOR, fake, "E1", "m2")


@pytest.mark.asyncio
async def test_promote_additional_manager_warns_when_the_former_manager_cannot_be_kept():
    """Step 3 failing is a warning, never a failure — the promotion happened."""
    import sessions.service as svc
    orig = svc.post_stream_note

    async def fake_note(*a):
        return True

    class RelateRefused(Fake):
        async def relate(self, entity, record_id, link, related_id):
            raise EspoError("403 forbidden")

    svc.post_stream_note = fake_note
    try:
        fake = RelateRefused(
            records={
                ("CPartnerProfile", "P1"): {"name": "Key Bank", "partnerManagerId": "m1"},
                ("CMentorProfile", "m1"): {"name": "Old Manager"},
            },
            related={"additionalManagers": [{"id": "m2", "name": "New Manager"}]},
        )
        res = await service.promote_comanager(PARTNER, fake, "P1", "m2")
        assert res["changed"] is True
        assert "Old Manager could not be kept" in res["warning"]
        assert fake.updates == [("CPartnerProfile", "P1", {"partnerManagerId": "m2"})]
    finally:
        svc.post_stream_note = orig


@pytest.mark.asyncio
async def test_details_marks_the_manager_row_and_says_whether_it_is_settable():
    """The CBM Contacts rows: the manager row carries ``primary``; the payload
    says whether "Make primary" applies (partner / funder, never engagement)."""
    from sessions import details
    fake = Fake(
        records={
            ("CSponsorProfile", "S1"): {"name": "Harrowgate", "cBMSponsorManagerId": "m1",
                                        "cBMSponsorManagerName": "Sally Sponsor"},
            ("CMentorProfile", "m1"): {"name": "Sally Sponsor", "contactRecordId": None},
        },
        related={"additionalManagers": [{"id": "m2", "name": "Pat Partner", "contactRecordId": None}]},
        meta_fields={"type": "hasMany", "entity": "CMentorProfile"},
    )
    rows = await details._cbm_contacts(SPONSOR, fake, "S1",
                                       {"cBMSponsorManagerId": "m1", "cBMSponsorManagerName": "Sally Sponsor"},
                                       [], {}, {}, None)
    by_id = {r["profileId"]: r for r in rows}
    assert by_id["m1"].get("primary") is True and by_id["m1"]["role"] == "Funder Manager"
    assert "primary" not in by_id["m2"] and by_id["m2"]["role"] == "Additional manager"



@pytest.mark.asyncio
async def test_overview_notes_editor_follows_the_live_field_type():
    """Doug 2026-10-11: funder notes should be rich text. The CRM field is
    converted per instance, so the Overview's editor kind follows the field's
    LIVE type — wysiwyg => the rich editor, text => the plain box — and a
    failed read keeps the configured default."""
    class Typed(Fake):
        def __init__(self, ftype, **kw):
            super().__init__(**kw); self.ftype = ftype
        async def metadata(self, key):
            # The FIELD's defs, a dict. (A scalar ``.type`` key would come back
            # from EspoCRM as a bare unquoted string, which reads as None —
            # the first build of this read did that and stayed on the plain
            # box after the CRM was converted, crm-test 2026-10-11.)
            assert not key.endswith(".type"), "read the field defs, not the scalar"
            if key.endswith(".fields.description"):
                return {"type": self.ftype}
            return self.meta_fields
    recs = {("CSponsorProfile", "S1"): {"name": "Harrowgate", "description": "plain words"}}
    d = await service.get_detail(SPONSOR, Typed("wysiwyg", records=dict(recs)), "S1")
    assert d["overallNotes"]["type"] == "html"
    d = await service.get_detail(SPONSOR, Typed("text", records=dict(recs)), "S1")
    assert d["overallNotes"]["type"] == "longtext"

    class Broken(Fake):
        async def metadata(self, key):
            if key.endswith(".fields.description"):
                raise RuntimeError("metadata unavailable")
            return self.meta_fields
    d = await service.get_detail(SPONSOR, Broken(records=dict(recs)), "S1")
    assert d["overallNotes"]["type"] == SPONSOR.overall_notes_type


# --- Details tab -----------------------------------------------------------

def test_details_label_humanizes_field_names():
    assert details._label("partnershipStartDate") == "Partnership Start Date"
    assert details._label("cIndustrySector") == "Industry Sector"
    assert details._label("cBMValueProvided") == "CBM Value Provided"


def test_details_field_spec_filters_and_flags():
    spec = {f["name"]: f for f in details._field_spec({
        "name": {"type": "personName"},              # composite name — excluded
        "title": {"type": "varchar"},                # editable
        "industrySector": {"type": "enum", "options": ["A", "B", ""]},  # blank dropped
        "assignedUser": {"type": "link"},            # link — excluded
        "createdAt": {"type": "datetime"},           # system — excluded
        "emailAddressIsInvalid": {"type": "bool"},   # noise suffix — excluded
        "totalContribution": {"type": "currency"},   # shown but read-only
    })}
    assert spec["title"]["editable"] is True
    assert spec["industrySector"]["options"] == ["A", "B"]
    assert spec["totalContribution"]["editable"] is False
    for gone in ("name", "assignedUser", "createdAt", "emailAddressIsInvalid"):
        assert gone not in spec


def test_details_field_spec_hides_engagement_description():
    """CEngagement.description carries Client Administration's internal process
    notes (the /assignments Notes column) — never rendered or editable here."""
    fields = {"description": {"type": "text"}, "meetingCadence": {"type": "varchar"}}
    eng = [f["name"] for f in details._field_spec(fields, "CEngagement")]
    assert eng == ["meetingCadence"]
    # Only CEngagement hides it; other entities keep their description field.
    acct = [f["name"] for f in details._field_spec(fields, "Account")]
    assert "description" in acct


@pytest.mark.asyncio
async def test_save_details_drops_engagement_description():
    """A smuggled description change on CEngagement is dropped by the whitelist."""
    fake = Fake(meta_fields={
        "description": {"type": "text"},
        "meetingCadence": {"type": "varchar"},
    })
    res = await details.save_details(
        fake, "CEngagement", "e1",
        {"meetingCadence": "Weekly", "description": "smuggled"},
    )
    assert fake.updates == [("CEngagement", "e1", {"meetingCadence": "Weekly"})]
    assert res["saved"] == ["meetingCadence"]


def test_details_field_spec_hides_partner_profile_description():
    """CPartnerProfile.description holds the intake form's enum-drift triage
    note (Doug's 2026-07-18 ruling: not shown when editing a partner —
    `partnerNotes` is the one notes field, and it stays editable)."""
    fields = {"description": {"type": "text"}, "partnerNotes": {"type": "wysiwyg"}}
    names = [f["name"] for f in details._field_spec(fields, "CPartnerProfile")]
    assert names == ["partnerNotes"]


@pytest.mark.asyncio
async def test_save_details_drops_partner_profile_description():
    fake = Fake(meta_fields={
        "description": {"type": "text"},
        "partnerNotes": {"type": "wysiwyg"},
    })
    res = await details.save_details(
        fake, "CPartnerProfile", "P1",
        {"partnerNotes": "<p>key relationship</p>", "description": "smuggled"},
    )
    assert fake.updates == [("CPartnerProfile", "P1", {"partnerNotes": "<p>key relationship</p>"})]
    assert res["saved"] == ["partnerNotes"]


@pytest.mark.asyncio
async def test_save_details_whitelists_and_drops_drifted_enum():
    fake = Fake(meta_fields={
        "title": {"type": "varchar"},
        "industrySector": {"type": "enum", "options": ["A", "B"]},
    })
    res = await details.save_details(
        fake, "Account", "acct1",
        {"title": "COO", "industrySector": "Z", "bogus": "x", "id": "hack"},
    )
    # non-editable/unknown keys dropped, drifted enum "Z" dropped, title kept
    assert fake.updates == [("Account", "acct1", {"title": "COO"})]
    assert res["saved"] == ["title"]


@pytest.mark.asyncio
async def test_save_details_normalizes_phone_to_e164():
    """EspoCRM only accepts E.164 phones — a human-formatted entry on the
    Company/Contact edit forms must not 400 the whole save (Doug's live report:
    'Phone Number has a value the CRM does not accept' on a company update)."""
    fake = Fake(meta_fields={
        "phoneNumber": {"type": "phone"},
        "name": {"type": "varchar"},
    })
    res = await details.save_details(
        fake, "Account", "acct1",
        {"phoneNumber": "(216) 555-1234", "name": "Acme"},
    )
    assert fake.updates == [("Account", "acct1", {"phoneNumber": "+12165551234", "name": "Acme"})]
    assert sorted(res["saved"]) == ["name", "phoneNumber"]


@pytest.mark.asyncio
async def test_save_details_phone_blank_clears_and_e164_passes_through():
    fake = Fake(meta_fields={"phoneNumber": {"type": "phone"}})
    await details.save_details(fake, "Account", "a1", {"phoneNumber": ""})
    await details.save_details(fake, "Account", "a2", {"phoneNumber": "+12165551234"})
    assert fake.updates == [
        ("Account", "a1", {"phoneNumber": ""}),        # clearing stays a clear
        ("Account", "a2", {"phoneNumber": "+12165551234"}),  # already E.164 untouched
    ]


@pytest.mark.asyncio
async def test_build_details_splits_sections_and_contacts():
    fake = Fake(
        records={
            ("CPartnerProfile", "P1"): {"name": "Acme", "partnerCompanyId": "acct1"},
            ("Account", "acct1"): {"name": "Acme Co"},
        },
        related={"contacts": [{"id": "c1", "name": "Pat", "title": "COO"}]},
        meta_fields={"title": {"type": "varchar"}, "website": {"type": "url"}},
    )
    d = await details.build_details(PARTNER, fake, "P1")
    # org sections carry a kind: the parent record (summary strip) vs. org cards.
    kinds = [(s["title"], s["entity"], s["kind"]) for s in d["sections"]]
    assert kinds == [("Partnership", "CPartnerProfile", "parent"), ("Company", "Account", "org")]
    # related contacts are their own list (one table), not sections.
    assert [c["name"] for c in d["contacts"]] == ["Pat"]
    assert d["contacts"][0]["entity"] == "Contact"
    # the Contact field spec ships for the create-new-contact form.
    assert [f["name"] for f in d["contactSpec"]] == ["title", "website"]
    # no ACL restrictions => everything editable. The CBM card exists on the
    # partner domain since v0.251.0 (this fake answers every metadata key with
    # a dict, so the additional-managers link reads as present) — empty here.
    assert all(s["editable"] for s in d["sections"]) and d["contacts"][0]["editable"]
    assert d["cbmContacts"] == []


@pytest.mark.asyncio
async def test_build_details_mentor_cbm_contacts():
    """Mentor domain: the CBM Contacts card = the assigned mentor
    (CEngagement.mentorProfile) + co-mentors (additionalMentors), deduped, each
    resolved through the profile's linked Contact (contactRecord)."""
    fake = Fake(
        records={
            ("CEngagement", "E1"): {
                "name": "Eng", "clientOrganizationId": "acct1", "engagementClientId": "cp1",
                "mentorProfileId": "m1", "mentorProfileName": "Mentor One",
            },
            ("Account", "acct1"): {"name": "Acme Co"},
            ("CClientProfile", "cp1"): {"name": "Acme profile"},
            ("CMentorProfile", "m1"): {"name": "Mentor One", "contactRecordId": "ct1"},
            ("Contact", "ct1"): {"name": "Mentor One", "title": "Mentor"},
        },
        related={
            "engagementContacts": [{"id": "c1", "name": "Pat"}],
            "additionalMentors": [
                {"id": "m2", "name": "Co M", "contactRecordId": "ct2"},
                {"id": "m1", "name": "Mentor One"},  # also the primary -> deduped
            ],
        },
        meta_fields={"title": {"type": "varchar"}},
    )
    d = await details.build_details(MENTOR, fake, "E1")
    assert [s["kind"] for s in d["sections"]] == ["parent", "org", "org"]
    rows = d["cbmContacts"]
    assert [(p["role"], p["profileId"], p["name"]) for p in rows] == [
        ("Mentor", "m1", "Mentor One"), ("Co-mentor", "m2", "Co M"),
    ]
    # the mentor's linked Contact came back as a full editable section
    assert rows[0]["contact"]["entity"] == "Contact"
    assert rows[0]["contact"]["values"]["title"] == "Mentor"


@pytest.mark.asyncio
async def test_search_contacts_shape_and_min_length():
    fake = Fake(contacts=[{"id": "c1", "name": "Pat K", "emailAddress": "p@x.com",
                           "phoneNumber": "+12165550100", "accountName": "Acme"}])
    assert await details.search_contacts(fake, " a ") == []  # under 2 chars: no CRM call
    assert fake.list_calls == []
    res = await details.search_contacts(fake, "Pat")
    assert res == [{"id": "c1", "name": "Pat K", "email": "p@x.com",
                    "phone": "+12165550100", "company": "Acme"}]
    _, kw = fake.list_calls[0]
    assert kw["where"] == [{"type": "contains", "attribute": "name", "value": "Pat"}]


@pytest.mark.asyncio
async def test_link_contact_relates_and_backfills_missing_company():
    fake = Fake(records={
        ("CEngagement", "E1"): {"clientOrganizationId": "acct1"},
        ("Contact", "c9"): {"accountId": None},
    })
    await details.link_contact(MENTOR, fake, "E1", "c9")
    assert fake.relates == [("CEngagement", "E1", "engagementContacts", "c9")]
    assert fake.updates == [("Contact", "c9", {"accountId": "acct1"})]


@pytest.mark.asyncio
async def test_link_contact_never_overwrites_existing_company():
    fake = Fake(records={
        ("CEngagement", "E1"): {"clientOrganizationId": "acct1"},
        ("Contact", "c9"): {"accountId": "other-co"},
    })
    await details.link_contact(MENTOR, fake, "E1", "c9")
    assert fake.relates == [("CEngagement", "E1", "engagementContacts", "c9")]
    assert fake.updates == []


@pytest.mark.asyncio
async def test_link_contact_refuses_a_cbm_member():
    """A member's Contact attached to a client engagement took the client's
    company (production, 11-06-26). The attach now refuses before any write."""
    fake = Fake(records={
        ("CEngagement", "E1"): {"clientOrganizationId": "acct1"},
        ("Contact", "c9"): {"name": "Douglas Bower", "accountId": None,
                            "cContactType": ["Mentor"]},
    })
    with pytest.raises(service.SessionError, match="contacts card"):
        await details.link_contact(MENTOR, fake, "E1", "c9")
    assert fake.relates == []
    assert fake.updates == []


@pytest.mark.asyncio
async def test_unlink_contact_unrelates_only():
    # remove = the relation only; the Contact record itself is never touched
    fake = Fake()
    await details.unlink_contact(MENTOR, fake, "E1", "c9")
    assert fake.unrelates == [("CEngagement", "E1", "engagementContacts", "c9")]
    assert fake.updates == []


@pytest.mark.asyncio
async def test_unlink_contact_uses_each_domains_link():
    fake = Fake()
    await details.unlink_contact(PARTNER, fake, "P1", "c9")
    assert fake.unrelates == [("CPartnerProfile", "P1", "contacts", "c9")]


@pytest.mark.asyncio
async def test_create_contact_whitelists_stamps_company_and_links():
    fake = Fake(
        records={("CEngagement", "E1"): {"clientOrganizationId": "acct1"}},
        meta_fields={
            "firstName": {"type": "varchar"}, "lastName": {"type": "varchar"},
            "cPreferredContactMethod": {"type": "enum", "options": ["Email"]},
        },
    )
    res = await details.create_contact(MENTOR, fake, "E1", {
        "firstName": "Pat", "lastName": "K",
        "cPreferredContactMethod": "Fax",  # drifted enum -> dropped, never 400s
        "bogus": "x",                      # not a Contact field -> dropped
    })
    entity, payload = fake.created[0]
    assert entity == "Contact"
    assert payload == {"firstName": "Pat", "lastName": "K", "accountId": "acct1"}
    # created AND linked in the same operation, via the real relation
    assert fake.relates == [("CEngagement", "E1", "engagementContacts", res["id"])]


@pytest.mark.asyncio
async def test_create_contact_keeps_a_chosen_company_over_the_records():
    # The email composer's row: the person chose a company for the contact.
    # It used to ride in changes as accountId, where the whitelist dropped it
    # and the record's company was stamped instead (v0.302.1, Doug's ruling
    # 10-30-26, option A).
    fake = Fake(
        records={("CEngagement", "E1"): {"clientOrganizationId": "acct1"}},
        meta_fields={"firstName": {"type": "varchar"}, "lastName": {"type": "varchar"}},
    )
    await details.create_contact(MENTOR, fake, "E1", {"firstName": "Dana", "lastName": "Test"},
                                 company_id="lorain")
    assert fake.created[0][1] == {"firstName": "Dana", "lastName": "Test", "accountId": "lorain"}


_EMAIL_META = {
    "firstName": {"type": "varchar"}, "lastName": {"type": "varchar"},
    "emailAddress": {"type": "email"}, "phoneNumber": {"type": "phone"},
}


@pytest.mark.asyncio
async def test_create_contact_reuses_a_contact_whose_email_exists():
    """The Contacts tab is a door (Doug 10-18-26): a known email is linked
    and null-filled, never created a second time."""
    user = Fake(meta_fields=_EMAIL_META,
                records={("CPartnerProfile", "P1"): {"partnerCompanyId": "acct1"}})
    api = Fake(contacts=[{"id": "c7", "name": "Pat K", "firstName": "Pat",
                          "lastName": "", "phoneNumber": None, "cContactType": ["Client"]}])
    res = await details.create_contact(PARTNER, user, "P1", {
        "firstName": "Patricia", "lastName": "K", "emailAddress": "pat@example.com",
        "phoneNumber": "+12165550100",
    }, match_client=api)
    assert res["id"] == "c7" and res["matched"] is True
    assert user.created == []
    # the match ran under the API client, by email
    entity, kw = api.list_calls[0]
    assert entity == "Contact" and kw["where"][0]["value"] == "pat@example.com"
    # only EMPTY fields filled — the stored first name is kept
    fills = [u for u in user.updates if u[1] == "c7" and "accountId" not in u[2]]
    assert fills == [("Contact", "c7", {"lastName": "K", "phoneNumber": "+12165550100"})]
    assert ("CPartnerProfile", "P1", "contacts", "c7") in user.relates


@pytest.mark.asyncio
async def test_create_contact_refuses_a_member_email():
    user = Fake(meta_fields=_EMAIL_META)
    api = Fake(contacts=[{"id": "m1", "name": "Joe Mentor", "cContactType": ["Mentor"]}])
    with pytest.raises(service.SessionError, match="contacts card"):
        await details.create_contact(PARTNER, user, "P1", {
            "lastName": "Mentor", "emailAddress": "joe@example.com"}, match_client=api)
    assert user.created == [] and user.relates == []


@pytest.mark.asyncio
async def test_create_contact_with_an_unknown_email_creates():
    user = Fake(meta_fields=_EMAIL_META)
    api = Fake()
    res = await details.create_contact(PARTNER, user, "P1", {
        "lastName": "New", "emailAddress": "new@example.com"}, match_client=api)
    assert "matched" not in res
    assert user.created[0][1]["emailAddress"] == "new@example.com"


@pytest.mark.asyncio
async def test_create_contact_reuse_survives_a_refused_fill():
    class NoEdit(Fake):
        async def update(self, entity, record_id, payload):
            raise EspoError("update Contact failed: HTTP 403")
    user = NoEdit(meta_fields=_EMAIL_META)
    api = Fake(contacts=[{"id": "c7", "name": "Pat", "lastName": ""}])
    res = await details.create_contact(PARTNER, user, "P1", {
        "lastName": "K", "emailAddress": "pat@example.com"}, match_client=api)
    assert res["matched"] is True and res["filled"] == []
    assert ("CPartnerProfile", "P1", "contacts", "c7") in user.relates


@pytest.mark.asyncio
async def test_create_contact_requires_a_name():
    fake = Fake(meta_fields={"firstName": {"type": "varchar"}, "title": {"type": "varchar"}})
    with pytest.raises(service.SessionError):
        await details.create_contact(MENTOR, fake, "E1", {"title": "COO"})
    assert fake.created == []


@pytest.mark.asyncio
async def test_build_details_marks_readonly_when_user_cannot_edit():
    fake = Fake(
        records={("CPartnerProfile", "P1"): {"name": "Acme", "partnerCompanyId": "acct1"},
                 ("Account", "acct1"): {"name": "Acme Co"}},
        related={},
        meta_fields={"title": {"type": "varchar"}},
        acl={"Account": {"read": "all", "edit": "no"},          # can't edit companies
             "CPartnerProfile": {"read": "all", "edit": "all"}},  # can edit the profile
    )
    d = await details.build_details(PARTNER, fake, "P1", user_id="u1")
    by_entity = {s["entity"]: s for s in d["sections"]}
    assert by_entity["Account"]["editable"] is False
    assert by_entity["CPartnerProfile"]["editable"] is True


@pytest.mark.asyncio
async def test_build_details_own_level_checks_record_ownership():
    # edit:"own" — editable only on the record the user is assigned to. The
    # unowned Account (like crm-test's admin-created accounts) reads as read-only.
    fake = Fake(
        records={
            ("CPartnerProfile", "P1"): {"name": "Acme", "partnerCompanyId": "acct1", "assignedUserId": "u1"},
            ("Account", "acct1"): {"name": "Acme Co", "assignedUserId": None},
        },
        related={},
        meta_fields={"title": {"type": "varchar"}, "assignedUser": {"type": "link"}},
        acl={"Account": {"edit": "own"}, "CPartnerProfile": {"edit": "own"}},
    )
    d = await details.build_details(PARTNER, fake, "P1", user_id="u1")
    by_entity = {s["entity"]: s for s in d["sections"]}
    assert by_entity["Account"]["editable"] is False        # unassigned -> not owned
    assert by_entity["CPartnerProfile"]["editable"] is True  # assigned to u1


# --- create / update session ----------------------------------------------

@pytest.mark.asyncio
async def test_create_session_sets_parent_and_defaults_and_whitelists():
    fake = Fake()
    await service.create_session(
        PARTNER, fake, "P1",
        {"name": "Check-in", "sessionNotes": "<p>notes</p>", "id": "hack", "bogus": 1},
        ["c1", "c2"],
    )
    entity, payload = fake.created[0]
    assert entity == "CSession"
    assert payload["partnerSessionId"] == "P1"
    assert payload["sessionType"] == "Partner Session"  # domain default
    assert payload["status"] == "Scheduled"             # default
    assert payload["name"] == "Check-in" and payload["sessionNotes"] == "<p>notes</p>"
    assert "id" not in payload and "bogus" not in payload
    # attendees are attached via the relationship endpoint, not the create payload
    assert "sessionAttendeesIds" not in payload
    related = {(r[2], r[3]) for r in fake.relates}
    assert ("sessionAttendees", "c1") in related and ("sessionAttendees", "c2") in related


@pytest.mark.asyncio
async def test_create_session_attendee_relate_failure_is_warning_not_error():
    """P2 (reliability review 2026-07-17): once the CSession exists, a failed
    attendee relate must return success-with-warning naming the situation —
    'Could not create session' would invite a retry that duplicates it."""
    from core.espo import EspoError

    class FlakyRelate(Fake):
        async def relate(self, entity, record_id, link, related_id):
            if related_id == "c2":
                raise EspoError("relate CSession failed: HTTP 403 denied")
            await super().relate(entity, record_id, link, related_id)

    fake = FlakyRelate()
    session = await service.create_session(
        PARTNER, fake, "P1", {"name": "Check-in"}, ["c1", "c2", "c3"]
    )
    assert session["id"]  # created, not raised
    assert "1 of 3" in session["warning"]
    assert "Do not create it again" in session["warning"]
    # The other attendees still attached.
    related = {r[3] for r in fake.relates}
    assert related == {"c1", "c3"}


@pytest.mark.asyncio
async def test_create_session_keeps_explicit_type_and_status():
    fake = Fake()
    await service.create_session(
        MENTOR, fake, "E1", {"sessionType": "Other Session", "status": "Held"}, None
    )
    _, payload = fake.created[0]
    assert payload["sessionType"] == "Other Session" and payload["status"] == "Held"
    assert payload["engagementId"] == "E1"
    assert "sessionAttendeesIds" not in payload  # attendees=None => untouched


@pytest.mark.asyncio
async def test_create_session_stamps_owner_for_read_own():
    # The creating user is set as assignedUser (both shapes) so a read-own role
    # can still see the session they just made.
    fake = Fake()
    await service.create_session(MENTOR, fake, "E1", {"name": "S"}, None, owner_user_id="u1")
    _, payload = fake.created[0]
    assert payload["assignedUserId"] == "u1" and payload["assignedUsersIds"] == ["u1"]


@pytest.mark.asyncio
async def test_create_session_stamps_whole_mentor_team():
    # Mentor domain: every mentor on the engagement (assigned + co-mentors) is
    # stamped into assignedUsers so they ALL see the session under read=own.
    fake = Fake(
        records={
            ("CEngagement", "E1"): {"mentorProfileId": "mA"},
            ("CMentorProfile", "mA"): {"assignedUserId": "uA"},
        },
        related={"additionalMentors": [
            {"id": "m2", "assignedUserId": "u9"},
            {"id": "m3", "assignedUsersIds": ["u1"]},  # the creator — deduped
        ]},
    )
    await service.create_session(MENTOR, fake, "E1", {"name": "S"}, None, owner_user_id="u1")
    _, payload = fake.created[0]
    assert payload["assignedUserId"] == "u1"
    assert payload["assignedUsersIds"] == ["u1", "uA", "u9"]


@pytest.mark.asyncio
async def test_create_session_partner_domain_stamps_creator_only():
    # No co-mentor concept outside the mentor domain.
    fake = Fake(related={"additionalMentors": [{"id": "m2", "assignedUserId": "u9"}]})
    await service.create_session(PARTNER, fake, "P1", {"name": "S"}, None, owner_user_id="u1")
    _, payload = fake.created[0]
    assert payload["assignedUsersIds"] == ["u1"]


# --- follow-up session auto-creation (Completed + agreed next date) ---------

_FUTURE = "2999-01-05 14:00:00"


def _follow_up_fake(**over):
    """A mentor-domain world ready for the follow-up rule: engagement E1 with a
    manager (whose Contact is cm1), one client contact c1, and session S1."""
    kw = dict(
        records={
            ("CSession", "S1"): {"engagementId": "E1", "name": "Old",
                                  "status": "Scheduled"},
            ("CEngagement", "E1"): {"name": "Calvin Boss — Intake",
                                     "engagementStatus": "Active",
                                     "mentorProfileId": "mA"},
            ("CMentorProfile", "mA"): {"name": "Mentor A", "assignedUserId": "uA",
                                        "contactRecordId": "cm1"},
        },
        related={"engagementContacts": [{"id": "c1", "name": "Calvin Boss"}]},
    )
    kw.update(over)
    return Fake(**kw)


@pytest.mark.asyncio
async def test_completed_save_with_next_date_books_the_follow_up():
    fake = _follow_up_fake()
    res = await service.update_session(
        MENTOR, fake, "S1",
        {"status": "Completed", "nextSessionDateTime": _FUTURE}, user_id="u1",
    )
    made = [(e, p) for e, p in fake.created if e == "CSession"]
    assert len(made) == 1
    _, payload = made[0]
    assert payload["engagementId"] == "E1"
    assert payload["status"] == "Scheduled"
    assert payload["dateStart"] == _FUTURE
    assert payload["dateEnd"] == "2999-01-05 15:00:00"  # default one-hour slot
    assert payload["name"] == "2999-01-05 - Calvin Boss — Intake"
    # invited: the client contact + the manager's Contact
    related = {r[3] for r in fake.relates if r[2] == "sessionAttendees"}
    assert related == {"c1", "cm1"}
    fu = res["followUp"]
    assert fu["created"] is True and fu["dateStart"] == _FUTURE
    assert fu["parentId"] == "E1"


@pytest.mark.asyncio
async def test_notes_only_edit_never_books_a_follow_up():
    # The closed session already stores Completed + a future next date, but the
    # save touches neither trigger field — a reschedule of the created session
    # must not be resurrected by later notes edits.
    fake = _follow_up_fake()
    fake.records[("CSession", "S1")].update(
        {"status": "Completed", "nextSessionDateTime": _FUTURE}
    )
    res = await service.update_session(
        MENTOR, fake, "S1", {"sessionNotes": "<p>x</p>"}, user_id="u1"
    )
    assert [e for e, _ in fake.created] == []
    assert "followUp" not in res


@pytest.mark.asyncio
async def test_past_next_date_is_reference_only():
    fake = _follow_up_fake()
    res = await service.update_session(
        MENTOR, fake, "S1",
        {"status": "Completed", "nextSessionDateTime": "2020-01-01 10:00:00"},
        user_id="u1",
    )
    assert [e for e, _ in fake.created] == []
    assert "followUp" not in res


@pytest.mark.asyncio
async def test_existing_upcoming_session_blocks_the_follow_up():
    fake = _follow_up_fake(related={
        "engagementContacts": [{"id": "c1"}],
        "engagementSessions": [{"dateStart": "2999-02-01 10:00:00", "status": "Scheduled"}],
    })
    res = await service.update_session(
        MENTOR, fake, "S1",
        {"status": "Completed", "nextSessionDateTime": _FUTURE}, user_id="u1",
    )
    assert [e for e, _ in fake.created] == []
    assert "followUp" not in res


@pytest.mark.asyncio
async def test_session_already_at_the_agreed_date_blocks_even_when_cancelled():
    # The exact-date guard is status-agnostic: a Cancelled session at that
    # date/time means the follow-up was made once and then called off — a
    # re-save must not re-book it.
    fake = _follow_up_fake(related={
        "engagementContacts": [{"id": "c1"}],
        "engagementSessions": [{"dateStart": _FUTURE, "status": "Cancelled"}],
    })
    res = await service.update_session(
        MENTOR, fake, "S1",
        {"status": "Completed", "nextSessionDateTime": _FUTURE}, user_id="u1",
    )
    assert [e for e, _ in fake.created] == []
    assert "followUp" not in res


@pytest.mark.asyncio
async def test_follow_up_invite_decline_skips_the_calendar():
    fake = _follow_up_fake()
    res = await service.update_session(
        MENTOR, fake, "S1",
        {"status": "Completed", "nextSessionDateTime": _FUTURE},
        user_id="u1", skip_follow_up_invite=True,
    )
    assert res["followUp"]["created"] is True
    assert res["followUp"]["calendar"]["declined"] is True


@pytest.mark.asyncio
async def test_session_created_directly_as_completed_books_the_follow_up():
    # Recording a held meeting and its agreed next one in a single save.
    fake = _follow_up_fake()
    res = await service.create_session(
        MENTOR, fake, "E1",
        {"name": "Held", "status": "Completed", "dateStart": "2026-07-01 13:00:00",
         "nextSessionDateTime": _FUTURE},
        None, owner_user_id="u1",
    )
    made = [(e, p) for e, p in fake.created if e == "CSession"]
    assert len(made) == 2
    assert made[1][1]["status"] == "Scheduled" and made[1][1]["dateStart"] == _FUTURE
    assert res["followUp"]["created"] is True
    # len == 2 also proves no recursion: the Scheduled follow-up booked nothing.


@pytest.mark.asyncio
async def test_follow_up_create_failure_is_best_effort():
    class FailSecondCreate(Fake):
        async def create(self, entity, payload):
            if entity == "CSession" and payload.get("status") == "Scheduled":
                raise EspoError("create CSession failed: HTTP 403 denied")
            return await super().create(entity, payload)

    fake = _follow_up_fake()
    fake.__class__ = FailSecondCreate
    res = await service.update_session(
        MENTOR, fake, "S1",
        {"status": "Completed", "nextSessionDateTime": _FUTURE}, user_id="u1",
    )
    # The closing save itself succeeded; the follow-up reports its failure.
    assert res["followUp"]["created"] is False
    assert "denied" in res["followUp"]["error"]


# --- accept an assigned engagement from the grid ----------------------------

@pytest.mark.asyncio
async def test_accept_engagement_moves_pending_to_assigned():
    fake = Fake(records={("CEngagement", "E1"): {"engagementStatus": "Pending Acceptance"}})
    res = await service.accept_engagement(MENTOR, fake, "E1", actor="The Boss")
    assert res == {"status": "ok", "from": "Pending Acceptance", "to": "Assigned"}
    assert ("CEngagement", "E1", {"engagementStatus": "Assigned"}) in fake.updates
    # the v0.74.0 audit trail: a stream note naming the acting user
    notes = [p for e, p in fake.created if e == "Note"]
    assert len(notes) == 1 and notes[0]["parentId"] == "E1"
    assert "by The Boss" in notes[0]["post"]
    assert "Pending Acceptance" in notes[0]["post"] and "Assigned" in notes[0]["post"]


@pytest.mark.asyncio
async def test_accept_engagement_rejects_stale_status():
    # The stale-grid guard: the engagement already moved on => 400, nothing written.
    fake = Fake(records={("CEngagement", "E1"): {"engagementStatus": "Assigned"}})
    with pytest.raises(service.SessionError, match="no longer"):
        await service.accept_engagement(MENTOR, fake, "E1")
    assert fake.updates == [] and fake.created == []


@pytest.mark.asyncio
async def test_accept_engagement_only_on_domains_that_declare_it():
    fake = Fake(records={("CPartnerProfile", "P1"): {"partnershipStatus": "Active"}})
    with pytest.raises(service.SessionError):
        await service.accept_engagement(PARTNER, fake, "P1")
    assert fake.updates == []


# --- Overview status picker -------------------------------------------------
_STATUS_META = {"engagementStatus": {"options": ["Assigned", "Active", "On-Hold", "Completed"]}}


@pytest.mark.asyncio
async def test_set_status_changes_and_posts_note():
    fake = Fake(records={("CEngagement", "E1"): {"engagementStatus": "Assigned"}},
                meta_fields=_STATUS_META)
    res = await service.set_status(MENTOR, fake, "E1", "Active", actor="The Boss")
    assert res["from"] == "Assigned" and res["to"] == "Active" and res["changed"] is True
    assert ("CEngagement", "E1", {"engagementStatus": "Active"}) in fake.updates
    notes = [p for e, p in fake.created if e == "Note"]
    assert len(notes) == 1 and "by The Boss" in notes[0]["post"]
    assert "Assigned" in notes[0]["post"] and "Active" in notes[0]["post"]


@pytest.mark.asyncio
async def test_set_status_rejects_invalid_option():
    fake = Fake(records={("CEngagement", "E1"): {"engagementStatus": "Assigned"}},
                meta_fields=_STATUS_META)
    with pytest.raises(service.SessionError, match="valid status"):
        await service.set_status(MENTOR, fake, "E1", "Bogus")
    assert fake.updates == [] and fake.created == []


@pytest.mark.asyncio
async def test_set_status_noop_when_unchanged():
    fake = Fake(records={("CEngagement", "E1"): {"engagementStatus": "Active"}},
                meta_fields=_STATUS_META)
    res = await service.set_status(MENTOR, fake, "E1", "Active")
    assert res["changed"] is False
    assert fake.updates == [] and fake.created == []


@pytest.mark.asyncio
async def test_set_status_on_a_partner_too():
    """Every domain has the picker since 10-21-26; an invalid pick still writes nothing."""
    meta = {"partnershipStatus": {"options": ["", "Candidate", "Active"]}}
    fake = Fake(records={("CPartnerProfile", "P1"): {"partnershipStatus": "Active"}}, meta_fields=meta)
    with pytest.raises(service.SessionError):
        await service.set_status(PARTNER, fake, "P1", "Nonsense")
    assert fake.updates == []
    result = await service.set_status(PARTNER, fake, "P1", "Candidate")
    assert result["changed"] and fake.updates[-1][2] == {"partnershipStatus": "Candidate"}


@pytest.mark.asyncio
async def test_status_edit_options_reads_live_metadata():
    fake = Fake(meta_fields=_STATUS_META)
    assert await service.status_edit_options(MENTOR, fake) == ["Assigned", "Active", "On-Hold", "Completed"]
    assert await service.status_edit_options(PARTNER, fake) == []  # no partnershipStatus in this metadata


# --- first completed session activates the engagement -----------------------

def _eng_updates(fake):
    return [(rid, p) for e, rid, p in fake.updates if e == "CEngagement"]


@pytest.mark.asyncio
async def test_create_completed_session_activates_assigned_engagement():
    fake = Fake(records={("CEngagement", "E1"): {"engagementStatus": "Assigned"}})
    res = await service.create_session(MENTOR, fake, "E1", {"status": "Completed"}, None)
    assert _eng_updates(fake) == [("E1", {"engagementStatus": "Active"})]
    assert res["engagement"] == {"activated": True, "from": "Assigned", "to": "Active"}


@pytest.mark.asyncio
async def test_create_completed_session_activates_dormant_assignment():
    fake = Fake(records={("CEngagement", "E1"): {"engagementStatus": "Assignment Dormant"}})
    res = await service.create_session(MENTOR, fake, "E1", {"status": "Completed"}, None)
    assert _eng_updates(fake) == [("E1", {"engagementStatus": "Active"})]
    assert res["engagement"]["from"] == "Assignment Dormant"


@pytest.mark.asyncio
async def test_create_completed_session_leaves_other_engagement_statuses():
    # Already Active, or a status a staffer set deliberately => untouched.
    for status in ("Active", "On-Hold", "Completed", "Dormant"):
        fake = Fake(records={("CEngagement", "E1"): {"engagementStatus": status}})
        res = await service.create_session(MENTOR, fake, "E1", {"status": "Completed"}, None)
        assert _eng_updates(fake) == []
        assert "engagement" not in res


@pytest.mark.asyncio
async def test_create_scheduled_session_never_touches_engagement_status():
    fake = Fake(records={("CEngagement", "E1"): {"engagementStatus": "Assigned"}})
    res = await service.create_session(MENTOR, fake, "E1", {"status": "Scheduled"}, None)
    assert _eng_updates(fake) == []
    assert "engagement" not in res


@pytest.mark.asyncio
async def test_create_completed_session_partner_domain_no_engagement_rule():
    # The rule is mentor-domain only — a partner parent has no engagement lifecycle.
    fake = Fake(records={("CPartnerProfile", "P1"): {}})
    res = await service.create_session(PARTNER, fake, "P1", {"status": "Completed"}, None)
    assert _eng_updates(fake) == []
    assert "engagement" not in res


@pytest.mark.asyncio
async def test_update_to_completed_activates_assigned_engagement():
    fake = Fake(records={
        ("CSession", "s1"): {"engagementId": "E1"},
        ("CEngagement", "E1"): {"engagementStatus": "Assigned"},
    })
    res = await service.update_session(MENTOR, fake, "s1", {"status": "Completed"}, None)
    assert _eng_updates(fake) == [("E1", {"engagementStatus": "Active"})]
    assert res["engagement"]["activated"] is True


@pytest.mark.asyncio
async def test_update_without_status_change_never_touches_engagement():
    # A notes-only edit to an already-Completed session (status not in the diffed
    # payload) must not re-activate a deliberately parked engagement.
    fake = Fake(records={
        ("CSession", "s1"): {"engagementId": "E1", "status": "Completed"},
        ("CEngagement", "E1"): {"engagementStatus": "Assignment Dormant"},
    })
    res = await service.update_session(MENTOR, fake, "s1", {"sessionNotes": "<p>x</p>"}, None)
    assert _eng_updates(fake) == []
    assert "engagement" not in res


@pytest.mark.asyncio
async def test_activation_failure_never_fails_the_session_save():
    class Failing(Fake):
        async def update(self, entity, record_id, payload):
            if entity == "CEngagement":
                raise EspoError("forbidden")
            return await super().update(entity, record_id, payload)

    fake = Failing(records={("CEngagement", "E1"): {"engagementStatus": "Assigned"}})
    res = await service.create_session(MENTOR, fake, "E1", {"status": "Completed"}, None)
    assert res["id"]  # the session itself saved
    assert res["engagement"]["activated"] is False
    assert "forbidden" in res["engagement"]["error"]


@pytest.mark.asyncio
async def test_update_session_whitelists_fields_and_syncs_attendees():
    # existing attendee c1; user submits {c1, c3} -> relate c3, unrelate nothing;
    # c2 (not present, not submitted) untouched.
    fake = Fake(records={("CSession", "s1"): {"name": "old"}},
                related={"sessionAttendees": [{"id": "c1"}]})
    await service.update_session(MENTOR, fake, "s1", {"name": "new", "hack": 1}, ["c1", "c3"])
    entity, rid, payload = fake.updates[0]
    assert (entity, rid) == ("CSession", "s1")
    assert payload["name"] == "new" and "hack" not in payload
    assert "sessionAttendeesIds" not in payload            # synced via relate, not payload
    assert ("CSession", "s1", "sessionAttendees", "c3") in fake.relates  # added
    assert not fake.unrelates                              # nothing removed


@pytest.mark.asyncio
async def test_update_session_unrelates_removed_attendees():
    fake = Fake(records={("CSession", "s1"): {"name": "s"}},
                related={"sessionAttendees": [{"id": "c1"}, {"id": "c2"}]})
    await service.update_session(MENTOR, fake, "s1", {}, ["c1"])   # drop c2
    assert ("CSession", "s1", "sessionAttendees", "c2") in fake.unrelates
    assert not fake.relates                                # c1 already present


@pytest.mark.asyncio
async def test_update_drops_drifted_enum_but_keeps_valid_fields():
    # A stored sessionType value that's no longer a live option must be omitted
    # (not sent) rather than 400 the whole update; other fields still save.
    meta = {"sessionType": {"options": ["Client Session", "Follow-up"]}}
    fake = Fake(records={("CSession", "s1"): {}}, meta_fields=meta)
    await service.update_session(
        MENTOR, fake, "s1", {"sessionType": "In-Person", "name": "Kickoff"}, None
    )
    _, _, payload = fake.updates[0]
    assert "sessionType" not in payload      # drifted value dropped, not sent
    assert payload["name"] == "Kickoff"      # valid field still updated


@pytest.mark.asyncio
async def test_update_strips_embedded_data_images_and_warns():
    # A pasted image arrives as a base64 data: URI inside the notes HTML —
    # megabytes of text that blew past the CRM column and made EspoCRM 500
    # (live, 2026-07-24). It must be stripped before the CRM call, with the
    # rest of the edit saved and a warning pointing at the Documents tab.
    notes = '<p>before</p><img src="data:image/png;base64,iVBORw0KGgo=" alt="s"><p>after</p>'
    fake = Fake(records={("CSession", "s1"): {"name": "s"}})
    session = await service.update_session(
        MENTOR, fake, "s1", {"sessionNotes": notes, "name": "Kickoff"}, None
    )
    _, _, payload = fake.updates[0]
    assert "data:" not in payload["sessionNotes"]
    assert "<p>before</p>" in payload["sessionNotes"]
    assert "<p>after</p>" in payload["sessionNotes"]
    assert payload["name"] == "Kickoff"
    assert "Session notes" in session["warning"]
    assert "Documents tab" in session["warning"]


@pytest.mark.asyncio
async def test_create_strips_embedded_data_images_and_warns():
    fake = Fake()
    session = await service.create_session(
        PARTNER, fake, "P1",
        {"name": "S", "nextSteps": "<img src='data:image/jpeg;base64,AAAA'/>do it"},
        None,
    )
    _, payload = fake.created[0]
    assert "data:" not in payload["nextSteps"]
    assert "do it" in payload["nextSteps"]
    assert "Action items / next steps" in session["warning"]


@pytest.mark.asyncio
async def test_text_without_data_images_passes_untouched_no_warning():
    fake = Fake(records={("CSession", "s1"): {"name": "s"}})
    session = await service.update_session(
        MENTOR, fake, "s1",
        {"sessionNotes": '<p>see data: sheet</p><img src="https://x.test/a.png">'},
        None,
    )
    _, _, payload = fake.updates[0]
    assert payload["sessionNotes"] == '<p>see data: sheet</p><img src="https://x.test/a.png">'
    assert "warning" not in session


@pytest.mark.asyncio
async def test_upload_inline_image_creates_inline_attachment():
    fake = Fake()
    res = await service.upload_inline_image(
        fake, filename="shot.png", content_type="image/png",
        data_base64=pictures.b64(pictures.PNG), field="sessionNotes",
    )
    att = fake.attachments[0]
    assert res["id"] == att["id"]
    assert att["role"] == "Inline Attachment"     # EspoCRM's wysiwyg role
    assert att["relatedType"] == "CSession"
    assert att["field"] == "sessionNotes"
    assert att["filename"] == "shot.png"          # correct extension kept


@pytest.mark.asyncio
async def test_upload_inline_image_filename_gets_the_type_extension():
    # EspoCRM validates inline attachments by deriving the mime FROM THE
    # FILENAME EXTENSION and requiring it to match the declared type — an
    # extensionless "pasted-image" was 403'd live ("Not allowed file type.",
    # 2026-07-24), so the name must always carry the right extension.
    fake = Fake()
    cases = [
        ("pasted-image", "image/png", "pasted-image.png"),   # no extension
        ("shot.png", "image/jpeg", "shot.jpg"),              # wrong extension
        ("photo.jpeg", "image/jpeg", "photo.jpeg"),          # .jpeg also valid
        ("", "image/webp", "pasted-image.webp"),             # empty name
    ]
    for given, ctype, expected in cases:
        await service.upload_inline_image(
            fake, filename=given, content_type=ctype,
            data_base64=pictures.b64(pictures.PNG), field="sessionNotes",
        )
        assert fake.attachments[-1]["filename"] == expected, (given, ctype)


@pytest.mark.asyncio
async def test_upload_inline_image_validates_field_type_and_size():
    fake = Fake()
    with pytest.raises(service.SessionError):     # not a wysiwyg session field
        await service.upload_inline_image(
            fake, filename="x", content_type="image/png",
            data_base64=pictures.b64(pictures.PNG), field="status",
        )
    with pytest.raises(service.SessionError):     # not an image type
        await service.upload_inline_image(
            fake, filename="x", content_type="application/pdf",
            data_base64=pictures.b64(pictures.PNG), field="sessionNotes",
        )
    huge = "A" * (service.INLINE_IMAGE_MAX_MB * 1024 * 1024 * 4 // 3 + 8)
    with pytest.raises(service.SessionError) as exc:  # over the size cap
        await service.upload_inline_image(
            fake, filename="x", content_type="image/png",
            data_base64=huge, field="sessionNotes",
        )
    assert "too large" in str(exc.value)
    assert not getattr(fake, "attachments", [])   # nothing reached the CRM


@pytest.mark.asyncio
async def test_entrypoint_image_reference_passes_the_save_untouched():
    # The stored inline-image form (?entryPoint=attachment&amp;id=X) is tiny
    # text, not base64 — the strip guard must leave it alone so EspoCRM can
    # bind + render it.
    notes = '<p>hi</p><img src="?entryPoint=attachment&amp;id=att-9">'
    fake = Fake(records={("CSession", "s1"): {"name": "s"}})
    session = await service.update_session(MENTOR, fake, "s1", {"sessionNotes": notes}, None)
    _, _, payload = fake.updates[0]
    assert payload["sessionNotes"] == notes
    assert "warning" not in session


@pytest.mark.asyncio
async def test_oversized_text_field_is_a_readable_error_not_a_crm_500():
    # Even after image stripping, a text field the CRM column can't hold must
    # fail BEFORE the CRM call with a readable message (the CRM's own answer
    # is a bare HTTP 500).
    fake = Fake(records={("CSession", "s1"): {"name": "s"}})
    huge = "x" * (service._MAX_TEXT_FIELD_CHARS + 1)
    with pytest.raises(service.SessionError) as exc:
        await service.update_session(MENTOR, fake, "s1", {"sessionNotes": huge}, None)
    assert "Session notes" in str(exc.value)
    assert "too large" in str(exc.value)
    assert fake.updates == []  # nothing reached the CRM


@pytest.mark.asyncio
async def test_multienum_keeps_only_valid_values():
    meta = {"meetingType": {"options": ["Virtual", "Phone"]}}
    fake = Fake(records={("CSession", "s1"): {}}, meta_fields=meta)
    await service.update_session(
        MENTOR, fake, "s1", {"meetingType": ["Virtual", "Carrier Pigeon"]}, None
    )
    _, _, payload = fake.updates[0]
    assert payload["meetingType"] == ["Virtual"]


@pytest.mark.asyncio
async def test_field_required_reads_crm_metadata():
    # Only fields the CRM marks required (and are editable) are returned.
    meta = {
        "dateStart": {"type": "datetime", "required": True},
        "name": {"type": "varchar", "required": True},
        "status": {"type": "enum"},          # not required
        "notAField": {"required": True},      # not in the editable set
    }
    fake = Fake(meta_fields=meta)
    required = await service.field_required(fake)
    assert set(required) == {"dateStart", "name"}


@pytest.mark.asyncio
async def test_sanitizer_fails_open_when_options_unavailable():
    # No metadata options => can't verify => keep the value (never drop unverified).
    fake = Fake(records={("CSession", "s1"): {}})  # meta_fields={} => no options
    await service.update_session(MENTOR, fake, "s1", {"sessionType": "Anything"}, None)
    _, _, payload = fake.updates[0]
    assert payload["sessionType"] == "Anything"


@pytest.mark.asyncio
async def test_get_session_exposes_attendees():
    fake = Fake(records={("CSession", "s1"): {"name": "x"}},
                related={"sessionAttendees": [{"id": "c1", "name": "Pat"}, {"id": "c2", "name": "Dana"}]})
    rec = await service.get_session(fake, "s1")
    assert rec["attendees"] == ["c1", "c2"]           # ids for the editor picker
    assert rec["attendeeNames"] == ["Pat", "Dana"]    # names for the read-only view


@pytest.mark.asyncio
async def test_add_comentor_relates_and_stamps_assigned_users():
    # The co-mentor's login User is added to CEngagement.assignedUsers — the
    # Mentor Role reads engagements at "own" (= membership in assignedUsers), so
    # without the stamp the engagement never shows in the co-mentor's list.
    fake = Fake(records={
        ("CMentorProfile", "m2"): {"assignedUserId": "u9"},
        ("CEngagement", "E1"): {"assignedUsersIds": ["u1"]},
    })
    res = await service.add_comentor(fake, "E1", "m2")
    assert fake.relates == [("CEngagement", "E1", "additionalMentors", "m2")]
    assert ("CEngagement", "E1", {"assignedUsersIds": ["u1", "u9"]}) in fake.updates
    assert "warning" not in res


@pytest.mark.asyncio
async def test_add_comentor_skips_stamp_when_already_assigned():
    fake = Fake(records={
        ("CMentorProfile", "m2"): {"assignedUsersIds": ["u9"]},  # collaborators shape
        ("CEngagement", "E1"): {"assignedUsersIds": ["u1", "u9"]},
    })
    res = await service.add_comentor(fake, "E1", "m2")
    assert fake.updates == []
    assert "warning" not in res


# --- the foreign-record 403 on co-mentor linking -----------------------------
#
# EspoCRM checks edit on BOTH sides of a link, so attaching a co-mentor needs
# edit on the OTHER mentor's CMentorProfile. Prod's Mentor Role had edit:own
# (crm-test had edit:all — they drifted apart 2026-07-16), so every non-admin
# mentor's "+ Add CBM contact" 403'd. The user's token must still be the gate
# for the ENGAGEMENT; only the foreign half escalates.

_FOREIGN_403 = EspoError(
    "relate CEngagement/E1/additionalMentors failed: HTTP 403 "
    '[No foreign record access for link operation (CEngagement:additionalMentors).] '
    '{"messageTranslation":{"label":"noAccessToForeignRecord","scope":null,'
    '"data":{"action":"edit"}}}'
)


class ForeignDenied(Fake):
    """Refuses relate/unrelate the way EspoCRM refuses the foreign record."""

    async def relate(self, entity, record_id, link, related_id):
        raise _FOREIGN_403

    async def unrelate(self, entity, record_id, link, related_id):
        raise _FOREIGN_403


@pytest.mark.asyncio
async def test_add_comentor_retries_the_link_as_the_admin_on_a_foreign_403():
    denied = ForeignDenied(records={
        ("CMentorProfile", "m2"): {"assignedUserId": "u9"},
        ("CEngagement", "E1"): {"assignedUsersIds": ["u1"]},
    })
    admin = Fake()

    async def factory():
        return admin

    res = await service.add_comentor(denied, "E1", "m2", admin_factory=factory)
    # The link was made by the admin; everything else still ran as the user.
    assert admin.relates == [("CEngagement", "E1", "additionalMentors", "m2")]
    assert ("CEngagement", "E1", {"assignedUsersIds": ["u1", "u9"]}) in denied.updates
    assert "warning" not in res


@pytest.mark.asyncio
async def test_remove_comentor_escalates_the_same_way():
    denied = ForeignDenied(records={("CMentorProfile", "m2"): {}})
    admin = Fake()

    async def factory():
        return admin

    await service.remove_comentor(denied, "E1", "m2", admin_factory=factory)
    assert admin.unrelates == [("CEngagement", "E1", "additionalMentors", "m2")]


@pytest.mark.asyncio
async def test_no_admin_configured_surfaces_the_original_403():
    denied = ForeignDenied(records={("CMentorProfile", "m2"): {}})
    with pytest.raises(EspoError) as err:
        await service.add_comentor(denied, "E1", "m2")
    assert "noAccessToForeignRecord" in str(err.value)


@pytest.mark.asyncio
async def test_a_denial_on_the_engagement_is_never_escalated():
    """Only the FOREIGN half escalates — a user who may not edit the engagement
    must still be refused, admin credentials or not."""
    class EngagementDenied(Fake):
        async def relate(self, entity, record_id, link, related_id):
            raise EspoError("relate CEngagement/E1/additionalMentors failed: HTTP 403 No access")

    admin = Fake()

    async def factory():
        return admin

    with pytest.raises(EspoError):
        await service.add_comentor(EngagementDenied(), "E1", "m2", admin_factory=factory)
    assert admin.relates == []


@pytest.mark.asyncio
async def test_admin_fallback_failure_reports_the_users_error():
    denied = ForeignDenied(records={("CMentorProfile", "m2"): {}})

    async def factory():
        raise RuntimeError("admin login rejected")

    with pytest.raises(EspoError) as err:
        await service.add_comentor(denied, "E1", "m2", admin_factory=factory)
    # The actionable fact is the missing grant, not our login trouble.
    assert "noAccessToForeignRecord" in str(err.value)


@pytest.mark.asyncio
async def test_add_comentor_warns_when_profile_has_no_user():
    fake = Fake(records={("CMentorProfile", "m2"): {}})
    res = await service.add_comentor(fake, "E1", "m2")
    assert fake.relates == [("CEngagement", "E1", "additionalMentors", "m2")]
    assert fake.updates == []
    assert "no linked login user" in res["warning"]


@pytest.mark.asyncio
async def test_add_comentor_warns_when_stamp_rejected():
    # The relate stands; a 403 on the assignedUsers write (assignment permission)
    # comes back as a readable warning instead of failing the add.
    class NoAssign(Fake):
        async def update(self, entity, record_id, payload):
            raise EspoError("HTTP 403: Assignment failure")

    fake = NoAssign(records={
        ("CMentorProfile", "m2"): {"assignedUserId": "u9"},
        ("CEngagement", "E1"): {"assignedUsersIds": ["u1"]},
    })
    res = await service.add_comentor(fake, "E1", "m2")
    assert fake.relates == [("CEngagement", "E1", "additionalMentors", "m2")]
    assert "could not be given access" in res["warning"]


@pytest.mark.asyncio
async def test_add_comentor_backfills_existing_sessions():
    # The co-mentor must see the engagement's session HISTORY, not just new
    # sessions — their User is stamped onto every existing session.
    fake = Fake(
        records={
            ("CMentorProfile", "m2"): {"assignedUserId": "u9"},
            ("CEngagement", "E1"): {"assignedUsersIds": ["u1"]},
        },
        related={"engagementSessions": [
            {"id": "s1", "assignedUsersIds": ["u1"]},
            {"id": "s2", "assignedUsersIds": ["u1", "u9"]},  # already stamped
        ]},
    )
    res = await service.add_comentor(fake, "E1", "m2")
    assert ("CSession", "s1", {"assignedUsersIds": ["u1", "u9"]}) in fake.updates
    assert [u for u in fake.updates if u[0] == "CSession"] == [
        ("CSession", "s1", {"assignedUsersIds": ["u1", "u9"]})
    ]  # s2 untouched
    assert "warning" not in res


@pytest.mark.asyncio
async def test_add_comentor_session_stamp_failure_skips_and_continues():
    # Under edit=own the acting mentor may not be able to stamp a session
    # someone else owns — that session is skipped, the rest still get stamped.
    class Flaky(Fake):
        async def update(self, entity, record_id, payload):
            if (entity, record_id) == ("CSession", "s1"):
                raise EspoError("HTTP 403: forbidden")
            return await super().update(entity, record_id, payload)

    fake = Flaky(
        records={
            ("CMentorProfile", "m2"): {"assignedUserId": "u9"},
            ("CEngagement", "E1"): {"assignedUsersIds": ["u1"]},
        },
        related={"engagementSessions": [
            {"id": "s1", "assignedUsersIds": []},
            {"id": "s2", "assignedUsersIds": []},
        ]},
    )
    res = await service.add_comentor(fake, "E1", "m2")
    assert ("CSession", "s2", {"assignedUsersIds": ["u9"]}) in fake.updates
    # The member is told, and the history note gives the true number (#176).
    # No mentor on this engagement, so the nightly repair is not promised.
    assert "1 of the 2 sessions" in res["warning"] and "leaves this engagement out" in res["warning"]
    (note,) = [p["post"] for e, p in fake.created if e == "Note"]
    assert "1/2 of its session(s)" in note


@pytest.mark.parametrize("status,promised", [("Active", True), ("Completed", False)])
@pytest.mark.asyncio
async def test_add_comentor_promises_the_nightly_repair_only_where_it_runs(status, promised):
    class NoSessionEdit(Fake):
        async def update(self, entity, record_id, payload):
            if entity == "CSession":
                raise EspoError("HTTP 403: forbidden")
            return await super().update(entity, record_id, payload)

    fake = NoSessionEdit(
        records={("CMentorProfile", "m2"): {"assignedUserId": "u9", "name": "Robert Cohen"},
                 ("CEngagement", "E1"): {"assignedUsersIds": ["u1"], "mentorProfileId": "m1",
                                         "engagementStatus": status}},
        related={"engagementSessions": [{"id": "s1", "assignedUsersIds": ["u1"]}]},
    )
    res = await service.add_comentor(fake, "E1", "m2")
    assert res["status"] == "ok" and res["warning"].startswith("Robert Cohen was added, but 1 of the 1")
    assert ("The nightly repair shares them" in res["warning"]) is promised


@pytest.mark.asyncio
async def test_add_comentor_with_unreadable_sessions_still_shares_the_client_records():
    class NoSessionRead(Fake):
        async def list_related(self, entity, record_id, link, **kw):
            if link == "engagementSessions":
                raise EspoError("HTTP 403: forbidden")
            return await super().list_related(entity, record_id, link, **kw)

    fake = NoSessionRead(
        records={("CMentorProfile", "m2"): {"assignedUserId": "u9"},
                 ("CEngagement", "E1"): {"assignedUsersIds": ["u1"], "primaryEngagementContactId": "c1"}},
    )
    res = await service.add_comentor(fake, "E1", "m2")
    assert ("CEngagement", "E1", {"assignedUsersIds": ["u1", "u9"]}) in fake.updates
    assert ("Contact", "c1", {"assignedUsersIds": ["u9"]}) in fake.updates
    assert "the sessions already on this engagement could not be shared" in res["warning"]
    (note,) = [p["post"] for e, p in fake.created if e == "Note"]
    assert "none of its sessions" in note and "access to the engagement failed" not in note


@pytest.mark.asyncio
async def test_remove_comentor_unstamps_sessions_except_their_own():
    fake = Fake(
        records={
            ("CMentorProfile", "m2"): {"assignedUserId": "u9"},
            ("CMentorProfile", "mA"): {"assignedUserId": "uA"},
            ("CEngagement", "E1"): {"mentorProfileId": "mA",
                                    "assignedUsersIds": ["uA", "u9"]},
        },
        related={
            "additionalMentors": [],
            "engagementSessions": [
                {"id": "s1", "assignedUserId": "uA", "assignedUsersIds": ["uA", "u9"]},
                # s2 is the removed co-mentor's OWN session — stays theirs
                {"id": "s2", "assignedUserId": "u9", "assignedUsersIds": ["uA", "u9"]},
            ],
        },
    )
    await service.remove_comentor(fake, "E1", "m2")
    assert ("CSession", "s1", {"assignedUsersIds": ["uA"]}) in fake.updates
    assert not any(u[0] == "CSession" and u[1] == "s2" for u in fake.updates)


@pytest.mark.asyncio
async def test_remove_comentor_unrelates_and_unstamps_user():
    fake = Fake(
        records={
            ("CMentorProfile", "m2"): {"assignedUserId": "u9"},
            ("CMentorProfile", "mA"): {"assignedUserId": "uA"},
            ("CEngagement", "E1"): {"mentorProfileId": "mA",
                                    "assignedUsersIds": ["uA", "u9"]},
        },
        related={"additionalMentors": []},  # no co-mentors remain after unrelate
    )
    await service.remove_comentor(fake, "E1", "m2")
    assert fake.unrelates == [("CEngagement", "E1", "additionalMentors", "m2")]
    assert ("CEngagement", "E1", {"assignedUsersIds": ["uA"]}) in fake.updates


@pytest.mark.asyncio
async def test_remove_comentor_keeps_assigned_mentors_user():
    # Removing a co-mentor whose User is ALSO the assigned mentor's must not
    # strip the assigned mentor's visibility.
    fake = Fake(records={
        ("CMentorProfile", "m2"): {"assignedUserId": "uA"},
        ("CMentorProfile", "mA"): {"assignedUserId": "uA"},
        ("CEngagement", "E1"): {"mentorProfileId": "mA", "assignedUsersIds": ["uA"]},
    })
    await service.remove_comentor(fake, "E1", "m2")
    assert fake.unrelates == [("CEngagement", "E1", "additionalMentors", "m2")]
    assert fake.updates == []


@pytest.mark.asyncio
async def test_add_comentor_stamps_client_records_and_posts_note():
    # Doug's defect report 2026-07-16: the co-mentor became an assigned user on
    # the ENGAGEMENT only — the client's contact/profile/company stayed
    # invisible/read-only to them under read-own roles. The add now stamps those
    # too (company resolved through the client profile's linkedCompany when the
    # engagement's own link is empty — intake-created engagements), and a stream
    # note on the engagement records the whole action durably.
    fake = Fake(
        records={
            ("CMentorProfile", "m2"): {"assignedUserId": "u9", "name": "Robert Cohen"},
            ("CEngagement", "E1"): {
                "assignedUsersIds": ["u1"],
                "primaryEngagementContactId": "c1",
                "engagementClientId": "cp1",
                "clientOrganizationId": None,
            },
            ("Contact", "c1"): {"assignedUsersIds": ["u1"]},
            ("CClientProfile", "cp1"): {"linkedCompanyId": "a1", "assignedUsersIds": ["u1"]},
        },
        related={"engagementContacts": [{"id": "c1"}, {"id": "c2"}]},
    )
    res = await service.add_comentor(fake, "E1", "m2", actor="Dana Staff")
    assert "warning" not in res
    assert ("Contact", "c1", {"assignedUsersIds": ["u1", "u9"]}) in fake.updates
    assert ("Contact", "c2", {"assignedUsersIds": ["u9"]}) in fake.updates
    assert ("CClientProfile", "cp1", {"assignedUsersIds": ["u1", "u9"]}) in fake.updates
    assert ("Account", "a1", {"assignedUsersIds": ["u9"]}) in fake.updates  # linkedCompany fallback
    notes = [p for e, p in fake.created if e == "Note"]
    assert len(notes) == 1
    n = notes[0]
    assert n["type"] == "Post" and n["parentType"] == "CEngagement" and n["parentId"] == "E1"
    assert "Robert Cohen" in n["post"] and "session tools" in n["post"]
    assert "by Dana Staff" in n["post"]  # the note names the acting user
    assert "4/4" in n["post"]


@pytest.mark.asyncio
async def test_add_comentor_client_record_stamp_failure_continues():
    # Per-record best-effort: one client record rejecting the stamp (e.g. no
    # edit grant on Contact) never fails the add — the rest still stamp, and
    # the note reports the real count.
    class Flaky(Fake):
        async def update(self, entity, record_id, payload):
            if entity == "Contact":
                raise EspoError("HTTP 403: forbidden")
            return await super().update(entity, record_id, payload)

    fake = Flaky(
        records={
            ("CMentorProfile", "m2"): {"assignedUserId": "u9"},
            ("CEngagement", "E1"): {
                "assignedUsersIds": ["u1"],
                "primaryEngagementContactId": "c1",
                "engagementClientId": "cp1",
            },
        },
    )
    res = await service.add_comentor(fake, "E1", "m2")
    assert "warning" not in res
    notes = [p for e, p in fake.created if e == "Note"]
    assert len(notes) == 1 and "1/2" in notes[0]["post"]


@pytest.mark.asyncio
async def test_remove_comentor_unstamps_client_records():
    # Reverse of the add-time stamp: the removed co-mentor's user comes off the
    # client records' assignedUsers too (only where present; the single
    # assignedUser is never touched).
    fake = Fake(
        records={
            ("CMentorProfile", "m2"): {"assignedUserId": "u9"},
            ("CMentorProfile", "mA"): {"assignedUserId": "uA"},
            ("CEngagement", "E1"): {
                "mentorProfileId": "mA",
                "assignedUsersIds": ["uA", "u9"],
                "primaryEngagementContactId": "c1",
                "engagementClientId": "cp1",
                "clientOrganizationId": "a1",
            },
            ("Contact", "c1"): {"assignedUserId": "uA", "assignedUsersIds": ["uA", "u9"]},
            ("CClientProfile", "cp1"): {"assignedUsersIds": ["u9"]},
            ("Account", "a1"): {"assignedUsersIds": ["uA"]},  # u9 absent — untouched
        },
        related={"additionalMentors": []},
    )
    await service.remove_comentor(fake, "E1", "m2", actor="Dana Staff")
    assert ("CEngagement", "E1", {"assignedUsersIds": ["uA"]}) in fake.updates
    assert ("Contact", "c1", {"assignedUsersIds": ["uA"]}) in fake.updates
    assert ("CClientProfile", "cp1", {"assignedUsersIds": []}) in fake.updates
    assert not [u for u in fake.updates if u[0] == "Account"]
    notes = [p for e, p in fake.created if e == "Note"]
    assert len(notes) == 1 and "2/3" in notes[0]["post"]
    assert "by Dana Staff" in notes[0]["post"]  # the note names the acting user


@pytest.mark.asyncio
async def test_remove_comentor_keeps_user_shared_with_remaining_comentor():
    fake = Fake(
        records={
            ("CMentorProfile", "m2"): {"assignedUserId": "u9"},
            ("CEngagement", "E1"): {"assignedUsersIds": ["u9"]},
        },
        related={"additionalMentors": [{"id": "m3", "assignedUserId": "u9"}]},
    )
    await service.remove_comentor(fake, "E1", "m2")
    assert fake.updates == []


@pytest.mark.asyncio
async def test_field_options_reads_live_enums_and_drops_blank():
    fake = Fake(meta_fields={
        "status": {"type": "enum", "options": ["Planned", "Held", "Not Held"]},
        "meetingType": {"type": "multiEnum", "options": ["", "In Person", "Virtual Video"]},
        "name": {"type": "varchar"},
    })
    opts = await service.field_options(fake)
    assert opts["status"] == ["Planned", "Held", "Not Held"]
    assert opts["meetingType"] == ["In Person", "Virtual Video"]  # blank dropped
    assert "name" not in opts


@pytest.mark.asyncio
async def test_field_options_includes_duration_presets():
    # The CRM's virtual duration field carries its preset choices (seconds ints)
    # in metadata options — served to the editor like the enum options.
    fake = Fake(meta_fields={
        "duration": {"type": "duration", "options": [300, 1800, 3600]},
    })
    opts = await service.field_options(fake)
    assert opts["duration"] == [300, 1800, 3600]


def test_duration_is_not_writable_but_date_end_is():
    # duration is notStorable in the CRM (dateEnd − dateStart): the editor sends
    # the recomputed dateEnd; a stray duration key must never reach the payload.
    payload = service._session_payload(
        {"duration": 3600, "dateEnd": "2026-07-10 15:00:00", "dateStart": "2026-07-10 14:00:00"}
    )
    assert "duration" not in payload
    assert payload["dateEnd"] == "2026-07-10 15:00:00"
    assert payload["dateStart"] == "2026-07-10 14:00:00"


# --- router ----------------------------------------------------------------

def _app(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    get_settings.cache_clear()
    return create_app([info_request.SPEC])


def _as(monkeypatch, user):
    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: user)
    monkeypatch.setattr("sessions.router.client_for", lambda settings, user: object())


def test_requires_auth(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        assert c.get("/mentorsessions/api/records").status_code == 401
        assert c.get("/partnersessions/api/session").status_code == 401


def test_wrong_team_403_names_team(monkeypatch):
    _as(monkeypatch, dict(_USER, isAdmin=False, teams=["Mentor Team"], roles=[]))
    with TestClient(_app(monkeypatch)) as c:
        r = c.get("/partnersessions/api/records")
    assert r.status_code == 403
    assert "Partner Management Team" in r.json()["detail"]


def test_team_member_passes(monkeypatch):
    _as(monkeypatch, dict(_USER, isAdmin=False, teams=["Partner Management Team"], roles=[]))

    async def fake_list(cfg, client, user):
        return {"records": [{"id": "P1", "name": "Acme"}], "profileFound": True}

    monkeypatch.setattr("sessions.service.list_records", fake_list)
    with TestClient(_app(monkeypatch)) as c:
        r = c.get("/partnersessions/api/records")
    assert r.status_code == 200 and r.json()["records"][0]["name"] == "Acme"


def test_record_page_serves_frontend_with_base_href(monkeypatch):
    # /{slug}/record/{id} is the dedicated record page: the shared frontend,
    # with a <base> so its relative assets resolve against /{slug}/.
    with TestClient(_app(monkeypatch)) as c:
        r = c.get("/mentorsessions/record/abc123")
        assert r.status_code == 200
        assert '<base href="/mentorsessions/">' in r.text
        assert r.headers["cache-control"] == "no-store"
        r2 = c.get("/sponsorsessions/record/xyz")
        assert r2.status_code == 200
        assert '<base href="/sponsorsessions/">' in r2.text


def test_session_endpoint_reports_domain(monkeypatch):
    _as(monkeypatch, _USER)
    with TestClient(_app(monkeypatch)) as c:
        data = c.get("/mentorsessions/api/session").json()
    assert data["domain"] == "mentorsessions"
    assert data["supportsComentor"] is True
    assert data["defaultSessionType"] == "Client Session"
    # distinct empty-state text for profileFound=false (no linked CMentorProfile)
    assert "Assigned User" in data["noProfileMessage"]
    # The common detail tabs, plus Events — EV-72, mentor domain only: a client
    # is a company, so the rollup answers "did this CLIENT engage with the
    # programme?" across all of the engagement's contacts. Partner and funder
    # don't register the routes at all.
    tabs = data["detailTabs"]
    assert [t["key"] for t in tabs] == [
        "overview", "details", "sessions", "events", "communications", "documents",
    ]
    # All five tabs are built (Documents since DOC-MGMT Phase 1 — it gates on
    # docsEnabled client-side, not on a placeholder flag).
    assert not any("placeholder" in t for t in tabs)


def test_calendar_busy_endpoint_gated_and_degrades(monkeypatch):
    # Unauthenticated -> 401; signed in with GCAL_EVENTS off (the test env
    # default) -> a 200 that degrades to no shading, never an error.
    with TestClient(_app(monkeypatch)) as c:
        r = c.get("/mentorsessions/api/calendar/busy",
                  params={"timeMin": "2026-07-23 04:00:00", "timeMax": "2026-07-24 04:00:00"})
        assert r.status_code == 401
    _as(monkeypatch, _USER)
    with TestClient(_app(monkeypatch)) as c:
        r = c.get("/mentorsessions/api/calendar/busy",
                  params={"timeMin": "2026-07-23 04:00:00", "timeMax": "2026-07-24 04:00:00"})
    assert r.status_code == 200
    assert r.json() == {"available": False, "busy": []}


def test_session_config_reports_status_accept(monkeypatch):
    # The mentor grid's accept action rides the /session config; the other
    # domains have no engagement lifecycle so they report None.
    _as(monkeypatch, _USER)
    with TestClient(_app(monkeypatch)) as c:
        mentor = c.get("/mentorsessions/api/session").json()
        partner = c.get("/partnersessions/api/session").json()
    assert mentor["statusAccept"] == {"from": "Pending Acceptance", "to": "Assigned"}
    assert partner["statusAccept"] is None


def test_accept_endpoint_mentor_only(monkeypatch):
    _as(monkeypatch, _USER)

    async def fake_accept(cfg, client, parent_id, actor=None):
        return {"status": "ok", "from": "Pending Acceptance", "to": "Assigned",
                "actor": actor, "id": parent_id}

    monkeypatch.setattr("sessions.service.accept_engagement", fake_accept)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/mentorsessions/api/records/E1/accept")
        assert r.status_code == 200
        assert r.json()["to"] == "Assigned" and r.json()["actor"] == "The Boss"
        # registered only where the domain declares the transition — on partner
        # the path falls through to the static frontend mount (405 for POST)
        assert c.post("/partnersessions/api/records/P1/accept").status_code in (404, 405)


def test_accept_endpoint_maps_stale_guard_to_400(monkeypatch):
    _as(monkeypatch, _USER)

    async def stale(cfg, client, parent_id, actor=None):
        raise service.SessionError('This engagement is no longer "Pending Acceptance" — refresh the list.')

    monkeypatch.setattr("sessions.service.accept_engagement", stale)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/mentorsessions/api/records/E1/accept")
    assert r.status_code == 400 and "no longer" in r.json()["detail"]


def test_every_domain_has_the_comanager_picker_endpoint(monkeypatch):
    """The additional-manager picker is the same CBM-contact picker on all
    three doors (v0.251.0 — partners and funders gained additional managers)."""
    _as(monkeypatch, _USER)

    seen = []

    async def fake_mentors(client, *, mentoring=False):
        seen.append(mentoring)
        return []

    monkeypatch.setattr("sessions.service.mentor_options", fake_mentors)
    with TestClient(_app(monkeypatch)) as c:
        assert c.get("/partnersessions/api/mentors").status_code == 200
        assert c.get("/sponsorsessions/api/mentors").status_code == 200
        assert c.get("/mentorsessions/api/mentors").status_code == 200
    # Only Add Co-Mentors leaves members out; partner and funder managers keep
    # them (core/member_kinds, #102).
    assert seen == [False, False, True]


def test_add_comentors_picker_and_add_leave_members_out():
    import asyncio

    from sessions import service as svc

    class Fake:
        async def list(self, entity, **kw):
            return {"list": [{"id": "m1", "name": "Ann", "mentorType": "Mentor"},
                             {"id": "m2", "name": "Bob", "mentorType": "Member"},
                             {"id": "m3", "name": "Cy", "mentorType": None}]}

        async def get(self, entity, rid, select=None):
            return {"id": rid, "name": "Bob", "mentorType": "Member"}

    names = [r["name"] for r in asyncio.run(svc.mentor_options(Fake(), mentoring=True))]
    assert names == ["Ann", "Cy"]
    assert len(asyncio.run(svc.mentor_options(Fake()))) == 3
    try:
        asyncio.run(svc.add_comentor(Fake(), "e1", "m2"))
    except svc.SessionError as exc:
        assert "is a member, not a mentor" in str(exc)
    else:
        raise AssertionError("a member was added as a co-mentor")


def test_create_session_endpoint(monkeypatch):
    _as(monkeypatch, _USER)

    async def fake_create(cfg, client, parent_id, changes, attendees,
                          owner_user_id=None, settings=None, skip_calendar=False,
                          skip_follow_up_invite=False, **kwargs):
        return {"id": "s1", "parent": parent_id, "attendees": attendees,
                "owner": owner_user_id, "skipCal": skip_calendar, **changes}

    monkeypatch.setattr("sessions.service.create_session", fake_create)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/sponsorsessions/api/records/SP1/sessions",
                   json={"changes": {"name": "Visit"}, "attendees": ["c1"]})
        r2 = c.post("/sponsorsessions/api/records/SP1/sessions",
                    json={"changes": {"name": "Visit"}, "skipCalendar": True})
    assert r.status_code == 200
    body = r.json()
    assert body["parent"] == "SP1" and body["attendees"] == ["c1"] and body["name"] == "Visit"
    assert body["skipCal"] is False  # default: the calendar hook runs as usual
    # skipCalendar=true (user declined the invite prompt) reaches the service
    assert r2.json()["skipCal"] is True


def test_contact_search_and_add_endpoints(monkeypatch):
    _as(monkeypatch, _USER)

    async def fake_search(client, q):
        return [{"id": "c1", "name": "Pat (" + q + ")"}]

    linked, created = [], []

    async def fake_link(cfg, client, parent_id, contact_id):
        linked.append((cfg.slug, parent_id, contact_id))

    async def fake_create(cfg, client, parent_id, changes, *args, **kwargs):
        created.append((cfg.slug, parent_id, changes))
        return {"id": "new1"}

    monkeypatch.setattr("sessions.details.search_contacts", fake_search)
    monkeypatch.setattr("sessions.details.link_contact", fake_link)
    monkeypatch.setattr("sessions.details.create_contact", fake_create)
    with TestClient(_app(monkeypatch)) as c:
        r = c.get("/mentorsessions/api/contacts", params={"q": "Pat"})
        assert r.status_code == 200 and r.json()["contacts"][0]["name"] == "Pat (Pat)"
        r = c.post("/mentorsessions/api/records/E1/contacts", json={"contactId": "c9"})
        assert r.status_code == 200 and linked == [("mentorsessions", "E1", "c9")]
        r = c.post("/mentorsessions/api/records/E1/contacts", json={"changes": {"lastName": "K"}})
        assert r.status_code == 200 and r.json()["id"] == "new1"
        assert created == [("mentorsessions", "E1", {"lastName": "K"})]


def test_remove_contact_and_comentor_endpoints(monkeypatch):
    _as(monkeypatch, _USER)
    unlinked, removed = [], []

    async def fake_unlink(cfg, client, parent_id, contact_id):
        unlinked.append((cfg.slug, parent_id, contact_id))

    async def fake_remove(client, engagement_id, mentor_profile_id, actor=None,
                          admin_factory=None, cfg=None):
        removed.append((cfg.slug if cfg else None, engagement_id, mentor_profile_id))
        return {"status": "ok"}

    monkeypatch.setattr("sessions.details.unlink_contact", fake_unlink)
    monkeypatch.setattr("sessions.service.remove_comentor", fake_remove)
    with TestClient(_app(monkeypatch)) as c:
        r = c.delete("/mentorsessions/api/records/E1/contacts/c9")
        assert r.status_code == 200 and unlinked == [("mentorsessions", "E1", "c9")]
        r = c.delete("/mentorsessions/api/records/E1/comentors/m2")
        assert r.status_code == 200 and removed == [("mentorsessions", "E1", "m2")]
        # Since v0.251.0 the partner and funder doors carry the same route,
        # handing the service their own domain so it uses the right link.
        assert c.delete("/partnersessions/api/records/P1/comentors/m2").status_code == 200
        assert removed[-1] == ("partnersessions", "P1", "m2")


def test_contact_endpoints_require_auth(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        assert c.get("/mentorsessions/api/contacts?q=x").status_code == 401
        assert c.post("/mentorsessions/api/records/E1/contacts", json={"contactId": "c1"}).status_code == 401
        assert c.delete("/mentorsessions/api/records/E1/contacts/c1").status_code == 401
        assert c.delete("/mentorsessions/api/records/E1/comentors/m1").status_code == 401


def test_expired_token_returns_401(monkeypatch):
    _as(monkeypatch, _USER)

    async def boom(cfg, client, user):
        raise EspoError("list CMentorProfile failed: HTTP 401 Unauthorized")

    monkeypatch.setattr("sessions.service.list_records", boom)
    with TestClient(_app(monkeypatch)) as c:
        r = c.get("/mentorsessions/api/records")
    assert r.status_code == 401 and "expired" in r.json()["detail"].lower()


def test_other_crm_error_returns_502(monkeypatch):
    _as(monkeypatch, _USER)

    async def boom(cfg, client, user):
        raise EspoError("list failed: HTTP 500 Server Error")

    monkeypatch.setattr("sessions.service.list_records", boom)
    with TestClient(_app(monkeypatch)) as c:
        r = c.get("/mentorsessions/api/records")
    assert r.status_code == 502


@pytest.mark.asyncio
async def test_get_session_exposes_attendee_grid_details():
    # The session view's attendee grid (name/role/company/email/phone/status)
    # reads the richer related-contact rows; ids/names stay for the editor+feed.
    fake = Fake(
        records={("CSession", "s1"): {"name": "x"}},
        related={"sessionAttendees": [
            {"id": "c1", "name": "Pat", "emailAddress": "pat@acme.example",
             "phoneNumber": "(216) 555-0100", "accountName": "Acme", "accountId": "a1"},
            {"id": "c2", "name": "Dana"},
        ]},
    )
    rec = await service.get_session(fake, "s1")
    assert rec["attendeeDetails"][0] == {
        "id": "c1", "name": "Pat", "email": "pat@acme.example",
        "phone": "(216) 555-0100", "companyName": "Acme", "companyId": "a1",
    }
    assert rec["attendeeDetails"][1]["email"] is None
    assert rec["attendees"] == ["c1", "c2"]
    assert rec["attendeeNames"] == ["Pat", "Dana"]


@pytest.mark.asyncio
async def test_get_session_transcript_feature_detected():
    # §12.5: the transcript column is feature-gated on live CRM metadata —
    # absent field => flag False (the view renders no transcript zone at all).
    fake = Fake(records={("CSession", "s1"): {"name": "x"}})
    rec = await service.get_session(fake, "s1")
    assert rec["transcriptFieldExists"] is False

    fake = Fake(
        records={("CSession", "s1"): {"name": "x", "sessionTranscription": "<p>hi</p>"}},
        meta_fields={"sessionTranscription": {"type": "wysiwyg"}},
    )
    rec = await service.get_session(fake, "s1")
    assert rec["transcriptFieldExists"] is True
    assert rec["sessionTranscription"] == "<p>hi</p>"


@pytest.mark.asyncio
async def test_field_spec_live_gates_the_transcript_field():
    # Serving the transcript editor box while the CRM lacks the column would
    # make every save fail — the spec includes it only once the field exists.
    fake = Fake()
    names = [f["name"] for f in await service.field_spec_live(fake)]
    assert "sessionTranscription" not in names
    assert "sessionNotes" in names

    fake = Fake(meta_fields={"sessionTranscription": {"type": "wysiwyg"}})
    names = [f["name"] for f in await service.field_spec_live(fake)]
    assert "sessionTranscription" in names


@pytest.mark.asyncio
async def test_cbm_contacts_resolve_manager_and_comentors():
    # The default-invitee set: the engagement's assigned mentor leads
    # (resolved via contactRecordId), a co-mentor without a contact link
    # resolves through the cbmEmail fallback (the live-data shape that made
    # invitees come up empty), an unresolvable profile is skipped, and a
    # duplicate collapses to one row.
    fake = Fake(
        records={
            ("CEngagement", "E1"): {"name": "Eng", "mentorProfileId": "m1"},
            ("CMentorProfile", "m1"): {"name": "Doug Bower", "contactRecordId": "cDoug"},
        },
        related={
            "engagementContacts": [],
            "engagementSessions": [],
            "additionalMentors": [
                {"id": "m2", "name": "Jane Doe",
                 "cbmEmail": "jane@cbmentors.org", "contactRecordId": None},
                {"id": "m3", "name": "No Contact",
                 "cbmEmail": None, "contactRecordId": None},
                {"id": "m4", "name": "Doug Bower", "contactRecordId": "cDoug"},
            ],
        },
        contacts=[{"id": "cJane", "name": "Jane Doe"}],
    )
    d = await service.get_detail(MENTOR, fake, "E1")
    assert d["cbmContacts"] == [
        {"contactId": "cDoug", "name": "Doug Bower"},
        {"contactId": "cJane", "name": "Jane Doe"},
    ]


@pytest.mark.asyncio
async def test_cbm_contacts_empty_without_manager_or_comentors():
    # A domain with no manager link and no co-mentor support answers an empty
    # set — the frontend then simply pre-checks nobody.
    fake = Fake(records={("CPartnerProfile", "P1"): {"name": "Acme"}})
    d = await service.get_detail(PARTNER, fake, "P1")
    assert d["cbmContacts"] == []


@pytest.mark.asyncio
async def test_build_details_restricted_org_card_does_not_fail_the_tab():
    """A card entity the user's role can't read (live 2026-07-16: whole
    Details tab died with a permission error) renders as a restricted
    section; everything else still loads."""
    from core.espo import EspoError

    class Forbidding(Fake):
        async def get(self, entity, record_id, select=None):
            if entity == "Account":
                raise EspoError(f"get {entity}/{record_id} failed: HTTP 403 Forbidden")
            return await super().get(entity, record_id, select)

    fake = Forbidding(
        records={
            ("CPartnerProfile", "P1"): {"name": "Acme", "partnerCompanyId": "acct1"},
        },
        related={"contacts": [{"id": "c1", "name": "Pat"}]},
        meta_fields={"title": {"type": "varchar"}},
    )
    d = await details.build_details(PARTNER, fake, "P1")
    by_entity = {s["entity"]: s for s in d["sections"]}
    assert by_entity["CPartnerProfile"].get("restricted") is None  # parent loaded
    assert by_entity["Account"]["restricted"] is True
    assert by_entity["Account"]["editable"] is False
    assert [c["name"] for c in d["contacts"]] == ["Pat"]  # rest of the tab intact


@pytest.mark.asyncio
async def test_build_details_restricted_contacts_list_does_not_fail_the_tab():
    from core.espo import EspoError

    class Forbidding(Fake):
        async def list_related(self, entity, record_id, link, **kw):
            if link == "contacts":
                raise EspoError(
                    f"list_related {entity}/{record_id}/{link} failed: HTTP 403 "
                )
            return await super().list_related(entity, record_id, link, **kw)

    fake = Forbidding(
        records={
            ("CPartnerProfile", "P1"): {"name": "Acme"},
        },
        meta_fields={"title": {"type": "varchar"}},
    )
    d = await details.build_details(PARTNER, fake, "P1")
    assert d["contacts"] == []
    assert d["contactsRestricted"] is True


@pytest.mark.asyncio
async def test_build_details_non_403_errors_still_raise():
    from core.espo import EspoError

    class Broken(Fake):
        async def get(self, entity, record_id, select=None):
            if entity == "Account":
                raise EspoError(f"get {entity}/{record_id} failed: HTTP 500 boom")
            return await super().get(entity, record_id, select)

    fake = Broken(
        records={("CPartnerProfile", "P1"): {"name": "Acme", "partnerCompanyId": "acct1"}},
        meta_fields={"title": {"type": "varchar"}},
    )
    with pytest.raises(EspoError):
        await details.build_details(PARTNER, fake, "P1")


# --- duplicate-save protection (three identical sessions, 2026-07-17) -------

@pytest.fixture
def _no_create_tokens():
    """Isolate the module-level idempotency cache between tests."""
    from sessions import router as sessions_router
    sessions_router._recent_creates.clear()
    sessions_router._create_locks.clear()
    yield
    sessions_router._recent_creates.clear()
    sessions_router._create_locks.clear()


def _stub_create(monkeypatch, calls):
    async def fake_create(cfg, client, parent_id, changes, attendees,
                          owner_user_id=None, settings=None, skip_calendar=False,
                          skip_follow_up_invite=False, **kwargs):
        calls.append(parent_id)
        return {"id": "s%d" % len(calls), "parent": parent_id, **changes}

    async def fake_get(client, session_id):
        return {"id": session_id, "name": "Re-read"}

    monkeypatch.setattr("sessions.service.create_session", fake_create)
    monkeypatch.setattr("sessions.service.get_session", fake_get)


def test_repeat_create_with_same_token_creates_one_session(monkeypatch, _no_create_tokens):
    """The 2026-07-17 defect: an editor saved three times made three sessions."""
    _as(monkeypatch, _USER)
    calls = []
    _stub_create(monkeypatch, calls)
    body = {"changes": {"name": "Session"}, "submissionToken": "tok-A"}
    with TestClient(_app(monkeypatch)) as c:
        first = c.post("/mentorsessions/api/records/E1/sessions", json=body)
        second = c.post("/mentorsessions/api/records/E1/sessions", json=body)
        third = c.post("/mentorsessions/api/records/E1/sessions", json=body)
    assert first.status_code == second.status_code == third.status_code == 200
    assert calls == ["E1"]  # created ONCE, not three times
    assert first.json()["id"] == "s1"
    # The repeats report the session that already exists, not a failure.
    assert second.json()["id"] == "s1" and second.json()["idempotent"] is True
    assert third.json()["idempotent"] is True


def test_distinct_tokens_create_distinct_sessions(monkeypatch, _no_create_tokens):
    """Two genuinely separate sessions on one record must both be created."""
    _as(monkeypatch, _USER)
    calls = []
    _stub_create(monkeypatch, calls)
    with TestClient(_app(monkeypatch)) as c:
        a = c.post("/mentorsessions/api/records/E1/sessions",
                   json={"changes": {"name": "One"}, "submissionToken": "tok-1"})
        b = c.post("/mentorsessions/api/records/E1/sessions",
                   json={"changes": {"name": "Two"}, "submissionToken": "tok-2"})
    assert len(calls) == 2
    assert a.json()["id"] == "s1" and b.json()["id"] == "s2"
    assert "idempotent" not in b.json()


def test_create_without_token_is_unchanged(monkeypatch, _no_create_tokens):
    """A cached older frontend sends no token — it must still be able to save."""
    _as(monkeypatch, _USER)
    calls = []
    _stub_create(monkeypatch, calls)
    with TestClient(_app(monkeypatch)) as c:
        for _ in range(2):
            r = c.post("/mentorsessions/api/records/E1/sessions",
                       json={"changes": {"name": "Session"}})
            assert r.status_code == 200
    assert len(calls) == 2  # no token => no dedup, previous behavior


def test_same_token_on_different_records_is_not_deduped(monkeypatch, _no_create_tokens):
    _as(monkeypatch, _USER)
    calls = []
    _stub_create(monkeypatch, calls)
    body = {"changes": {"name": "Session"}, "submissionToken": "tok-A"}
    with TestClient(_app(monkeypatch)) as c:
        c.post("/mentorsessions/api/records/E1/sessions", json=body)
        c.post("/mentorsessions/api/records/E2/sessions", json=body)
    assert calls == ["E1", "E2"]


@pytest.mark.anyio
async def test_create_survives_a_failed_post_create_read(monkeypatch):
    """The session EXISTS once created: a failed re-read must not surface as
    "Could not create session" (that invites the duplicating retry)."""
    fake = Fake()

    async def boom(client, session_id):
        raise EspoError("read failed")

    monkeypatch.setattr("sessions.service.get_session", boom)
    result = await service.create_session(
        MENTOR, fake, "E1", {"name": "Session", "status": "Scheduled"},
    )
    assert result["id"]  # the created record is returned, not an exception
    assert "could not be re-read" in result["warning"]
    assert "Do not create it again" in result["warning"]


@pytest.mark.asyncio
async def test_update_session_attendee_failure_is_warning_not_error():
    """2026-07-20 (Anthony Sacco): re-saving attendees was the create-path
    warning's own recovery advice, yet a relate 403 failed the WHOLE update.
    The field edits are already saved by then — the save must succeed with a
    warning naming the permission problem."""
    from core.espo import EspoError

    class FlakyRelate(Fake):
        async def relate(self, entity, record_id, link, related_id):
            raise EspoError(
                'relate CSession/s1/sessionAttendees failed: HTTP 403 '
                '{"messageTranslation":{"label":"noAccessToForeignRecord"}}'
            )

    fake = FlakyRelate(records={("CSession", "s1"): {"name": "Kickoff"}})
    session = await service.update_session(
        MENTOR, fake, "s1", {"sessionNotes": "<p>updated</p>"}, attendees=["c1"]
    )
    # The field update went through and the response reads as a saved session…
    assert ("CSession", "s1") in {(e, r) for e, r, _ in fake.updates}
    # …with the attendee problem surfaced as a warning, not an exception.
    assert "1 attendee change(s)" in session["warning"]
    assert "permission" in session["warning"]


@pytest.mark.asyncio
async def test_update_session_attendee_unrelate_failure_also_warns():
    from core.espo import EspoError

    class FlakyUnrelate(Fake):
        async def unrelate(self, entity, record_id, link, related_id):
            raise EspoError("unrelate CSession/s1/sessionAttendees (c9) failed: HTTP 403 ")

    fake = FlakyUnrelate(
        records={("CSession", "s1"): {"name": "Kickoff"}},
        related={"sessionAttendees": [{"id": "c9", "name": "Old Attendee"}]},
    )
    session = await service.update_session(MENTOR, fake, "s1", {}, attendees=[])
    assert "1 attendee change(s)" in session["warning"]


@pytest.mark.asyncio
async def test_update_session_clean_attendee_sync_has_no_warning():
    fake = Fake(records={("CSession", "s1"): {"name": "Kickoff"}})
    session = await service.update_session(MENTOR, fake, "s1", {}, attendees=["c1"])
    assert "warning" not in session
    assert ("CSession", "s1", "sessionAttendees", "c1") in fake.relates


@pytest.mark.asyncio
async def test_update_session_attendee_relate_escalates_to_admin_on_foreign_403():
    """Greg Malkin's live incident (2026-10-15): a mentor (edit: own) adding an
    attendee assigned to someone else 403'd (noAccessToForeignRecord). The relate
    now escalates to the provisioning admin — same path co-mentor linking uses —
    so a reachable admin clears it and the save carries no attendee warning."""
    _ATT_403 = EspoError(
        "relate CSession/s1/sessionAttendees failed: HTTP 403 "
        '[No foreign record access for link operation (CSession:sessionAttendees).] '
        '{"messageTranslation":{"label":"noAccessToForeignRecord","scope":null,'
        '"data":{"action":"edit"}}}'
    )

    class AttendeeForeignDenied(Fake):
        async def relate(self, entity, record_id, link, related_id):
            raise _ATT_403

    denied = AttendeeForeignDenied(records={("CSession", "s1"): {"name": "Kickoff"}})
    admin = Fake()

    async def factory():
        return admin

    session = await service.update_session(
        MENTOR, denied, "s1", {"sessionNotes": "<p>x</p>"},
        attendees=["c1"], admin_factory=factory,
    )
    # The admin made the attendee link; the save is clean (no warning).
    assert admin.relates == [("CSession", "s1", "sessionAttendees", "c1")]
    assert "warning" not in session


@pytest.mark.asyncio
async def test_update_session_attendee_relate_warns_when_no_admin_configured():
    """With no admin factory the foreign-record 403 still surfaces as the
    success-with-warning the recovery advice depends on — unchanged behaviour."""
    _ATT_403 = EspoError(
        "relate CSession/s1/sessionAttendees failed: HTTP 403 "
        '{"messageTranslation":{"label":"noAccessToForeignRecord"}}'
    )

    class AttendeeForeignDenied(Fake):
        async def relate(self, entity, record_id, link, related_id):
            raise _ATT_403

    denied = AttendeeForeignDenied(records={("CSession", "s1"): {"name": "Kickoff"}})
    session = await service.update_session(
        MENTOR, denied, "s1", {"sessionNotes": "<p>x</p>"}, attendees=["c1"],
    )
    assert "1 attendee change(s)" in session["warning"]


# --- mentor-team stamp on contact link/create (stamp-drift layer 2) -----------


def _assigned_world(**extra_records):
    """An ASSIGNED engagement (mentor uM via MP1, co-mentor uC) to link onto."""
    return Fake(
        records=dict({
            ("CEngagement", "E1"): {"clientOrganizationId": "acct1", "mentorProfileId": "MP1"},
            ("CMentorProfile", "MP1"): {"assignedUserId": "uM"},
            ("Contact", "c9"): {"accountId": "other-co", "assignedUsersIds": ["uExisting"]},
        }, **extra_records),
        related={"additionalMentors": [{"id": "MP2", "assignedUsersIds": ["uC"]}]},
    )


@pytest.mark.asyncio
async def test_link_contact_stamps_mentor_team():
    """Layer 2 (2026-07-20): a contact added AFTER assignment was born
    unstamped — the mentor then 403'd attaching them to sessions. The link now
    merges the mentor team into the contact's assignedUsers (merge-only)."""
    fake = _assigned_world()
    await details.link_contact(MENTOR, fake, "E1", "c9")
    stamp = [u for u in fake.updates if u[0] == "Contact" and "assignedUsersIds" in u[2]]
    assert stamp == [("Contact", "c9", {"assignedUsersIds": ["uExisting", "uM", "uC"]})]


@pytest.mark.asyncio
async def test_link_contact_no_stamp_when_unassigned():
    fake = Fake(records={
        ("CEngagement", "E1"): {"clientOrganizationId": "acct1"},
        ("Contact", "c9"): {"accountId": "other-co"},
    })
    await details.link_contact(MENTOR, fake, "E1", "c9")
    assert not [u for u in fake.updates if "assignedUsersIds" in u[2]]


@pytest.mark.asyncio
async def test_link_contact_no_stamp_on_partner_domain():
    fake = Fake(records={("CPartnerProfile", "P1"): {}, ("Contact", "c9"): {}})
    await details.link_contact(PARTNER, fake, "P1", "c9")
    assert not [u for u in fake.updates if "assignedUsersIds" in u[2]]


@pytest.mark.asyncio
async def test_link_contact_stamp_failure_never_fails_the_link():
    from core.espo import EspoError

    class StampRejecting(Fake):
        async def update(self, entity, record_id, payload):
            if "assignedUsersIds" in payload:
                raise EspoError("update Contact/c9 failed: HTTP 403 denied")
            return await super().update(entity, record_id, payload)

    fake = _assigned_world()
    fake.__class__ = StampRejecting
    await details.link_contact(MENTOR, fake, "E1", "c9")  # must not raise
    assert fake.relates == [("CEngagement", "E1", "engagementContacts", "c9")]


@pytest.mark.asyncio
async def test_create_contact_stamps_mentor_team():
    fake = _assigned_world()
    fake.records[("Contact", "contact-1")] = {"assignedUsersIds": []}
    fake.meta_fields = {"firstName": {"type": "varchar"}, "lastName": {"type": "varchar"}}
    created = await details.create_contact(MENTOR, fake, "E1", {"lastName": "New"})
    cid = created["id"]
    stamp = [u for u in fake.updates if u[1] == cid and "assignedUsersIds" in u[2]]
    assert stamp and set(stamp[0][2]["assignedUsersIds"]) == {"uM", "uC"}


# --- action-history logging (plan §5.1: Session Recorded + activation) ------

class _FakeActionLogClient:
    def __init__(self):
        self.created = []

    async def metadata(self, key):
        return {"CActionLog": {}} if key == "scopes" else {}

    async def create(self, entity, payload):
        self.created.append((entity, payload))
        return {"id": "log1"}


def test_create_session_writes_action_log_rows(monkeypatch):
    """The create endpoint logs Session Recorded, and Engagement Activated when
    the save activated the engagement (the reporting half of the plan)."""
    _as(monkeypatch, _USER)

    async def fake_create(cfg, client, parent_id, changes, attendees,
                          owner_user_id=None, settings=None, skip_calendar=False,
                          skip_follow_up_invite=False, **kwargs):
        return {"id": "s1", "name": "2026-07-20 - Acme", "status": "Completed",
                "sessionType": "Client Session",
                "engagement": {"activated": True, "from": "Assigned", "to": "Active"}}

    monkeypatch.setattr("sessions.service.create_session", fake_create)
    from core import action_log
    action_log._exists_cache.clear()
    fake = _FakeActionLogClient()
    monkeypatch.setattr(action_log, "_actionlog_client", lambda: fake)

    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/mentorsessions/api/records/E1/sessions",
                   json={"changes": {"name": "X"}})
    assert r.status_code == 200
    logged = {p["actionType"]: p for e, p in fake.created if e == "CActionLog"}
    assert "Session Recorded" in logged and "Engagement Activated" in logged
    assert logged["Session Recorded"]["parentId"] == "E1"
    assert logged["Session Recorded"]["app"] == "Client Management"
    assert logged["Engagement Activated"]["category"] == "Status Change"
    assert logged["Session Recorded"]["actorName"] == _USER["name"]


def test_next_session_counts_only_scheduled_sessions():
    # #140 fault 6: a Cancelled session was the Overview's "Next session"
    # while the Session notes said no upcoming sessions. One rule now: the
    # Session notes' — status Scheduled (or Planned), any case — and a start
    # still ahead.
    sessions = [
        {"id": "cx", "name": "Called off", "status": "Cancelled", "dateStart": "2099-01-01 09:00:00"},
        {"id": "ns", "name": "Missed", "status": "No Show", "dateStart": "2099-01-02 09:00:00"},
        {"id": "dn", "name": "Done early", "status": "Completed", "dateStart": "2099-01-03 09:00:00"},
        {"id": "sc", "name": "Real one", "status": "Scheduled", "dateStart": "2099-01-05 09:00:00"},
        {"id": "old", "name": "Past", "status": "Scheduled", "dateStart": "2000-01-01 09:00:00"},
    ]
    nxt = service._next_session(sessions)
    assert nxt is not None and nxt["id"] == "sc"
    assert service._next_session([s for s in sessions if s["id"] != "sc"]) is None
    assert service._next_session(
        [{"id": "p", "status": "planned", "dateStart": "2099-02-01 09:00:00"}])["id"] == "p"
    assert service._next_session(
        [{"id": "b", "status": None, "dateStart": "2099-02-01 09:00:00"}]) is None
