"""Add mentoring to an existing profile (#130, task 3; ruling MR7, decision D2).

A member who does not mentor sends the volunteer form. The hold catches it, and
Submission Admin's *Add mentoring to the existing profile* puts their answers
onto their own profile and Contact: empty fields only (but a Yes to the felony
question goes over a stored No, ruling 130.10), no second record, the type and
the status untouched, and the application recorded once.
"""

from __future__ import annotations

import dataclasses
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql

import worker
from core import receipts
from core.app import create_app
from core.config import Settings, get_settings
from core.crm_upsert import HoldForReview, MentorProfileConflict
from core.espo import EspoError, EspoTransportError
from core.store import Claimed
from forms import info_request, volunteer
from forms.volunteer.orchestrator import (
    _CONTACT_LABELS,
    _PROFILE_LABELS,
    ProfileNotFound,
    submit_application,
)
from forms.volunteer.schemas import VolunteerApplication
from mentoradmin import registration_store
from tests.test_campaign_attribution import Crm, _resumable
from tests.test_mentor_profile_hold import _Store

ROOT = Path(__file__).resolve().parent.parent
SID = "5f3a9c1e-0000-4000-8000-000000000000"
MR9 = "<p>Would like to help with: Office and administration</p><p>I ran an office.</p>"
WHY = "Why would you like to volunteer?"
FELONY = "Have you ever been convicted of a felony?"

_BASE = dict(
    first_name="Pat", last_name="Office", email="pat.office@example.com",
    confirm_email="pat.office@example.com", zip_code="44113", phone="216-555-0144",
    contact_preference="Email", why_volunteer="I want to help new owners.",
    work_experience="Twenty years in print.", currently_employed="Retired",
    linkedin_profile="https://www.linkedin.com/in/pat", industry_experience=["Manufacturing"],
    areas_of_expertise=["Marketing & Branding"], fluent_languages=["English"],
    how_did_you_hear="Friend", terms_accepted=True, submission_token="tok-add-mentoring",
    resume={"filename": "cv.pdf", "content_type": "application/pdf", "data_base64": "QUJD"},
)


def _sub(**over) -> VolunteerApplication:
    return VolunteerApplication(**{**_BASE, "add_mentoring_to_profile": SID, **over})


class MemberCrm(Crm):
    """One member: a Contact and the Member profile linked to it."""

    def __init__(self, contact=None, **profile):
        super().__init__()
        self.uploads, self.fail_updates = [], {}
        self.add("Contact", {"id": "C1", "firstName": "Pat", "lastName": "Office",
                             "emailAddress": "pat.office@example.com", "cContactType": ["Member"],
                             "cTermsOfUseAccepted": True, **(contact or {})})
        self.add("CMentorProfile", {
            "id": "P1", "name": "Pat Office", "mentorType": "Member", "mentorStatus": "Active",
            "contactRecordId": "C1", "termsAccepted": True, "mentorCodeAccepted": False,
            "ethicsAgreementAccepted": False, "felonyConfiction": False, **profile})

    async def list(self, entity, *, where=None, **kw):
        got = await super().list(entity, where=where, **kw)
        for c in where or []:
            if c["type"] == "in":
                got["list"] = [r for r in got["list"] if r[c["attribute"]] in c["value"]]
        return got

    async def upload_attachment(self, **kw):
        self.uploads.append(kw)
        return f"att-{len(self.uploads)}"

    async def update(self, entity, record_id, payload):
        if self.fail_updates.get(entity):
            self.fail_updates[entity] -= 1
            raise EspoTransportError("timeout")
        return await super().update(entity, record_id, payload)

    @property
    def profile(self):
        return self.rows["CMentorProfile"]["P1"]

    @property
    def contact(self):
        return self.rows["Contact"]["C1"]


@pytest.fixture
def applied(monkeypatch):
    """The switch and the hold on, with the in-memory record of applications."""
    monkeypatch.setenv("MEMBER_REGISTRATION", "true")
    monkeypatch.setenv("VOLUNTEER_PROFILE_HOLD", "true")
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    get_settings.cache_clear()
    store = registration_store.MemoryRegistrationStore()
    monkeypatch.setattr(registration_store, "_STORE", store)
    yield store
    get_settings.cache_clear()


# --- the delivery ------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_the_answers_and_the_two_terms_go_onto_the_member_s_own_records(applied):
    crm = MemberCrm()
    out = await submit_application(_sub(), crm)
    assert out["mentorProfileId"] == "P1" and out["contactId"] == "C1" and out["notAdded"] == []
    p, c = crm.profile, crm.contact
    assert p["mentoringWhyInterested"] == _BASE["why_volunteer"]
    assert p["mentorProfessionalBio"] == _BASE["work_experience"]
    assert p["areaOfExpertise"] == ["Marketing & Branding"]
    assert p["industryExperience"] == ["Manufacturing"] and p["fluentLanguages"] == ["English"]
    assert p["resumeUploadId"] == "att-1" and crm.uploads[0]["field"] == "resumeUpload"
    assert p["mentorCodeAccepted"] is True and p["ethicsAgreementAccepted"] is True
    assert c["cLinkedInProfile"] == _BASE["linkedin_profile"] and c["cEmploymentStatus"] == "Retired"


@pytest.mark.asyncio
async def test_no_record_is_created_and_type_and_status_are_never_written(applied):
    crm = MemberCrm()
    await submit_application(_sub(), crm)
    assert crm.creates == []
    written = {k for _, _, payload in crm.updates for k in payload}
    assert not written & {"mentorType", "mentorStatus", "cContactType", "contactRecordId", "name"}
    assert crm.profile["mentorType"] == "Member" and crm.contact["cContactType"] == ["Member"]


@pytest.mark.asyncio
async def test_an_answer_on_file_is_kept_and_named_in_the_form_s_words(applied):
    crm = MemberCrm(contact={"addressPostalCode": "44120", "phoneNumber": "+12165550144"},
                    mentoringWhyInterested=MR9, resumeUploadId="old", fluentLanguages=["French"])
    out = await submit_application(_sub(), crm)
    assert crm.profile["mentoringWhyInterested"] == MR9
    assert crm.profile["resumeUploadId"] == "old" and crm.uploads == []
    assert crm.profile["fluentLanguages"] == ["French"]
    assert crm.contact["addressPostalCode"] == "44120"
    # The phone on file is the one given, so it is not named.
    assert sorted(out["notAdded"]) == sorted([
        WHY, "Upload Resume", "Fluent Languages", "Zip Code"])
    assert out["replaced"] == []


@pytest.mark.asyncio
@pytest.mark.parametrize("stored, answer, after, replaced, not_added", [
    (False, True, True, [FELONY], []),      # a Yes replaces a No, and staff are told
    (None, True, True, [], []),             # empty: an ordinary fill
    (True, True, True, [], []),
    (False, False, False, [], []),
    (True, False, True, [], [FELONY]),      # never the other way round
])
async def test_a_yes_to_the_felony_question_replaces_a_no_never_the_reverse(
        applied, caplog, stored, answer, after, replaced, not_added):
    caplog.set_level("INFO")
    crm = MemberCrm(felonyConfiction=stored)
    out = await submit_application(_sub(felony_conviction=answer), crm)
    assert crm.profile["felonyConfiction"] is after
    assert out["replaced"] == replaced and out["notAdded"] == not_added
    wrote = any("felonyConfiction" in p for _, _, p in crm.updates)
    assert wrote is (answer and stored is not True)
    assert "felony" not in caplog.text.lower()


@pytest.mark.asyncio
async def test_an_unanswered_felony_question_changes_nothing(applied):
    crm = MemberCrm(felonyConfiction=True)
    await submit_application(_sub(), crm)       # _BASE has no answer
    assert crm.profile["felonyConfiction"] is True


@pytest.mark.asyncio
async def test_no_other_answer_on_file_gets_the_exception(applied):
    crm = MemberCrm(mentoringWhyInterested=MR9, fluentLanguages=["French"])
    out = await submit_application(_sub(felony_conviction=True), crm)
    assert crm.profile["mentoringWhyInterested"] == MR9
    assert crm.profile["fluentLanguages"] == ["French"]
    assert out["replaced"] == [FELONY]
    assert sorted(out["notAdded"]) == ["Fluent Languages", WHY]


@pytest.mark.asyncio
async def test_a_choice_the_crm_does_not_have_is_named(applied):
    class Choosy(MemberCrm):
        async def metadata_enum_options(self, entity, field):
            return ["English"] if field == "fluentLanguages" else None
    crm = Choosy()
    out = await submit_application(_sub(fluent_languages=["English", "Welsh"]), crm)
    assert crm.profile["fluentLanguages"] == ["English"]
    assert out["notAdded"] == ["Fluent Languages: Welsh (not one of the CRM's choices)"]


@pytest.mark.asyncio
async def test_a_ticked_box_sets_true_over_a_stored_false_never_the_reverse(applied):
    crm = MemberCrm(contact={"cSmsOptIn": False})
    await submit_application(_sub(sms_consent=True), crm)
    assert crm.contact["cSmsOptIn"] is True
    crm = MemberCrm(contact={"cSmsOptIn": True})
    await submit_application(_sub(sms_consent=False), crm)
    assert crm.contact["cSmsOptIn"] is True


@pytest.mark.asyncio
async def test_a_match_by_the_chapter_address_uses_the_profile_s_contact(applied):
    crm = MemberCrm(cbmEmail="pat@chapter.example.com")
    out = await submit_application(
        _sub(email="pat@chapter.example.com", confirm_email="pat@chapter.example.com"), crm)
    assert out["contactId"] == "C1" and crm.creates == []
    assert crm.contact["emailAddress"] == "pat.office@example.com"


@pytest.mark.asyncio
async def test_the_application_is_recorded_with_its_submission(applied):
    await submit_application(_sub(), MemberCrm())
    assert (await applied.applied("P1"))["submission_id"] == SID


@pytest.mark.asyncio
async def test_a_retry_resumes_and_repeats_nothing(applied):
    crm = MemberCrm(mentoringWhyInterested=MR9)
    crm.fail_updates = {"CMentorProfile": 1}
    client, saved = _resumable(crm)
    with pytest.raises(EspoTransportError):
        await submit_application(_sub(), client)
    first = dict(await applied.applied("P1"))
    again, _ = _resumable(crm, dict(saved))
    out = await submit_application(_sub(), again)
    assert len(crm.uploads) == 1 and crm.profile["resumeUploadId"] == "att-1"
    assert crm.creates == [] and len(crm.updated("Contact")) == 1
    assert len(crm.updated("CMentorProfile")) == 1
    assert await applied.applied("P1") == first and len(applied.applications) == 1
    assert out["notAdded"] == [WHY]


@pytest.mark.asyncio
async def test_a_profile_made_a_mentor_meanwhile_is_held_again(applied):
    crm = MemberCrm(mentorType="Mentor")
    with pytest.raises(MentorProfileConflict):
        await submit_application(_sub(), crm)
    assert crm.updates == [] and crm.creates == [] and applied.applications == {}


@pytest.mark.asyncio
@pytest.mark.parametrize("hold", ["true", "false"])
async def test_a_profile_gone_meanwhile_is_held_never_made(applied, monkeypatch, hold):
    monkeypatch.setenv("VOLUNTEER_PROFILE_HOLD", hold)
    get_settings.cache_clear()
    crm = MemberCrm()
    crm.rows["CMentorProfile"].clear()
    with pytest.raises(ProfileNotFound) as held:
        await submit_application(_sub(), crm)
    assert held.value.status == "held_mentor" and isinstance(held.value, HoldForReview)
    assert crm.updates == [] and crm.creates == []


@pytest.mark.asyncio
async def test_switched_off_the_choice_is_ignored_and_the_row_held(applied, monkeypatch):
    monkeypatch.setenv("MEMBER_REGISTRATION", "false")
    get_settings.cache_clear()
    crm = MemberCrm()
    with pytest.raises(MentorProfileConflict):
        await submit_application(_sub(), crm)
    assert crm.updates == [] and crm.creates == []


@pytest.mark.asyncio
async def test_the_worker_delivers_the_staff_choice(applied, monkeypatch):
    crm = MemberCrm()
    monkeypatch.setattr(worker, "_client", lambda s: crm)
    store = _Store()
    await worker.process_one(store, Settings(espo_dry_run=True), Claimed(
        id=SID, form_slug="volunteer", submission_token="t", payload=dict(_BASE), progress=None,
        attempt_count=0, overrides={"add_mentoring_to_profile": SID}))
    assert store.failed == [] and store.retried == []
    [(sid, result)] = store.completed
    assert sid == SID and result["mentorProfileId"] == "P1" and crm.creates == []


# --- the public form ---------------------------------------------------------------------

def test_a_public_post_cannot_set_the_override(monkeypatch):
    get_settings.cache_clear()
    seen = []

    async def capture(sub, client):
        seen.append(sub.add_mentoring_to_profile)
        # What is captured must still validate when the worker reads it back.
        VolunteerApplication.model_validate(sub.model_dump(mode="json"))
        return {"contactId": "C", "mentorProfileId": "P"}

    spec = dataclasses.replace(volunteer.SPEC, orchestrator=capture)
    with TestClient(create_app([spec])) as c:
        r = c.post("/api/volunteer/intake", json={**_BASE, "add_mentoring_to_profile": SID})
    assert r.status_code == 200, r.text
    assert seen == [False]


def test_every_label_is_the_form_s_own():
    page = (ROOT / "forms/volunteer/frontend/index.html").read_text(encoding="utf-8")
    for label in {**_CONTACT_LABELS, **_PROFILE_LABELS}.values():
        assert f">{label}" in page, label


# --- the record of the application ---------------------------------------------------------

@pytest.mark.asyncio
async def test_the_row_is_one_per_member_and_dated_by_the_submission():
    ran = []

    class Conn:
        async def execute(self, stmt):
            ran.append(str(stmt.compile(dialect=postgresql.dialect())))

            class R:
                def scalar(self):
                    return None
            return R()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    store = registration_store.RegistrationStore.__new__(registration_store.RegistrationStore)
    store._engine = type("E", (), {"begin": lambda self: Conn()})()
    await store.save_application("P1", SID)
    assert "received_at" in ran[0]
    assert "ON CONFLICT (mentor_profile_id) DO UPDATE" in ran[1]
    assert "member_applied_to_mentor.submission_id != " in ran[1]


@pytest.mark.asyncio
@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="set TEST_DATABASE_URL to run")
async def test_the_row_on_postgres():
    """Two writes for one submission leave one row, dated when it arrived; a
    later submission replaces it. Needs a migrated throwaway database."""
    from sqlalchemy import func, insert, select

    from core.store import submission

    store = registration_store.RegistrationStore(os.environ["TEST_DATABASE_URL"])
    mid, sids = uuid.uuid4().hex[:17], [str(uuid.uuid4()), str(uuid.uuid4())]
    days = [datetime(2026, 12, d, 15, tzinfo=timezone.utc) for d in (18, 20)]
    async with store._engine.begin() as conn:
        for sid, day in zip(sids, days):
            await conn.execute(insert(submission).values(
                id=sid, form_slug="volunteer", submission_token=sid, payload={},
                status="held_mentor", attempt_count=0, received_at=day, updated_at=day))
    await store.save_application(mid, sids[0])
    await store.save_application(mid, sids[0])
    assert await store.applied(mid) == {"submission_id": sids[0], "applied_at": days[0]}
    await store.save_application(mid, sids[1])
    assert await store.applied(mid) == {"submission_id": sids[1], "applied_at": days[1]}
    table = registration_store.applied_to_mentor
    async with store._engine.begin() as conn:
        rows = (await conn.execute(select(func.count()).select_from(table).where(
            table.c.mentor_profile_id == mid))).scalar()
    assert rows == 1


# --- the hold's reason and the receipt ------------------------------------------------------

async def _held_reason(crm) -> str:
    with pytest.raises(MentorProfileConflict) as held:
        await submit_application(_sub(add_mentoring_to_profile=False), crm)
    assert crm.updates == [] and crm.creates == []
    return str(held.value)


def _receipt(why: str) -> str:
    return receipts.intake_message(
        {"status": "held_mentor", "form_slug": "volunteer", "last_error": why})


@pytest.mark.asyncio
async def test_the_receipt_names_the_action_only_where_it_is_offered(applied, monkeypatch):
    member, mentor = await _held_reason(MemberCrm()), await _held_reason(MemberCrm(mentorType="Mentor"))
    assert receipts.HELD_MEMBER_NOTE in member and receipts.HELD_MEMBER_NOTE not in mentor
    assert "Add mentoring to the existing profile" in _receipt(member)
    assert "Copy anything new" not in _receipt(member)
    todays = _receipt(mentor)
    assert "Add mentoring" not in todays and "if it is the same person. Copy anything new" in todays

    monkeypatch.setenv("MEMBER_REGISTRATION", "false")
    get_settings.cache_clear()
    assert await _held_reason(MemberCrm()) == mentor        # word for word as today
    assert _receipt(mentor) == todays
    assert "Add mentoring" not in _receipt(member)          # held while it was on


@pytest.mark.asyncio
async def test_a_type_that_cannot_be_read_still_holds(applied):
    class Refusing(MemberCrm):
        async def get(self, *a, **k):
            raise EspoError("HTTP 403 forbidden")
    assert receipts.HELD_MEMBER_NOTE not in await _held_reason(Refusing())


# --- the setting ----------------------------------------------------------------------------

def test_the_switch_cannot_be_set_for_one_team_or_person(monkeypatch):
    """The worker delivers the action and has no signed-in user."""
    from core.settings_registry import spec_for
    from setup.readiness import FEATURES

    assert spec_for("member_registration").component == "both"
    assert next(f for f in FEATURES if f.flag == "member_registration").component == "both"
    from tests.test_integrations_tab import _app
    try:
        c = TestClient(_app(monkeypatch, {}))
        for scope in ({"scopeTeams": ["Mentor Team"]}, {"scopeUsers": ["pat"]}):
            r = c.put("/setup/api/settings/member_registration", json={"value": "true", **scope})
            assert r.status_code == 400 and "Set it for the whole environment" in r.json()["detail"]
    finally:
        get_settings.cache_clear()


# --- Submission Admin ----------------------------------------------------------------------

_USER = {"userName": "staffer", "name": "Staff Person", "isAdmin": False, "userId": "u1",
         "teams": ["Marketing Admin Team"], "roles": [], "token": "t"}


class _OpsStore:
    def __init__(self, form="volunteer", status="held_mentor", profile="P1"):
        self.row = {"id": SID, "form_slug": form, "status": status, "payload": dict(_BASE),
                    "last_error": f"This person already has a mentor profile: Pat Office (Active), "
                                  f"CMentorProfile/{profile}. Matched by the contact with the "
                                  "email pat.office@example.com."}
        self.overrides, self.redriven, self.activity = [], [], []

    async def get_submission(self, sid):
        return dict(self.row) if sid == SID else None

    async def list_submissions(self, **kw):
        return [dict(self.row)]

    async def counts_by_status(self):
        return {}

    async def set_delivery_overrides(self, sid, overrides, *, acted_by=None):
        self.overrides.append((sid, overrides, acted_by))
        return True

    async def redrive(self, sid, *, acted_by=None):
        self.redriven.append((sid, acted_by))
        return True

    async def add_activity(self, sid, **kw):
        self.activity.append((sid, kw))


@pytest.fixture
def ops(applied, monkeypatch):
    from core import action_log, receipts

    logged = []

    async def record(client, **kw):
        logged.append(kw)

    async def quiet(*a, **k):
        return None

    monkeypatch.setattr(action_log, "record_action", record)
    monkeypatch.setattr(receipts, "touch_safe", quiet)
    monkeypatch.setattr("ops.router.current_user", lambda request: _USER)

    def call(method, path, store, crm):
        monkeypatch.setattr("ops.router._api_client", lambda: crm)
        app = create_app([info_request.SPEC])
        app.state.submission_store = store
        with TestClient(app) as c:
            return c.request(method, "/ops/api/submissions" + path)
    call.logged = logged
    return call


@pytest.mark.parametrize("store, kind, offered", [
    (_OpsStore(), "Member", True),
    (_OpsStore(), "Mentor", False),
    (_OpsStore(), None, False),                         # a blank type is a mentor
    (_OpsStore(form="member"), "Member", False),        # D4: Discard only
    (_OpsStore(status="held_duplicate"), "Member", False),
])
def test_offered_only_on_a_held_volunteer_row_whose_profile_is_a_member(ops, store, kind, offered):
    crm = MemberCrm(mentorType=kind)
    [row] = ops("GET", "", store, crm).json()["submissions"]
    detail = ops("GET", f"/{SID}", store, crm).json()
    assert row.get("canAddMentoring", False) is offered
    assert detail.get("canAddMentoring", False) is offered
    r = ops("POST", f"/{SID}/add-mentoring", store, crm)
    assert r.status_code == (200 if offered else 409), r.text
    assert bool(store.overrides) is offered


def test_a_failed_read_leaves_the_queue_working(ops):
    class Refusing(MemberCrm):
        async def list(self, *a, **k):
            raise EspoError("HTTP 403 forbidden")
    r = ops("GET", "", _OpsStore(), Refusing())
    assert r.status_code == 200 and "canAddMentoring" not in r.json()["submissions"][0]


def test_the_preview_names_what_is_left_out_and_writes_nothing(ops):
    store, crm = _OpsStore(), MemberCrm(mentoringWhyInterested=MR9)
    r = ops("GET", f"/{SID}/add-mentoring", store, crm)
    assert r.json() == {"profileName": "Pat Office", "notAdded": [WHY], "replaced": []}
    assert crm.updates == [] and crm.creates == [] and crm.uploads == [] and store.overrides == []


def test_the_press_sets_the_override_requeues_and_is_recorded(ops):
    store, crm = _OpsStore(), MemberCrm()
    assert ops("POST", f"/{SID}/add-mentoring", store, crm).status_code == 200
    assert store.overrides == [(SID, {"add_mentoring_to_profile": SID}, "staffer")]
    assert store.redriven == [(SID, "staffer")]
    assert "fields" not in ops.logged[0]["details"]     # nothing on file is replaced
    assert "existing profile" in store.activity[0][1]["summary"]
    [log] = ops.logged
    assert log["parent_type"] == "CMentorProfile" and log["parent_id"] == "P1"
    assert log["app"] == "Submission Admin" and log["actor_name"] == "Staff Person"
    assert log["details"]["submissionId"] == SID
    assert crm.updates == []        # the worker writes, never the press


def test_a_yes_over_a_no_is_named_and_recorded_with_old_and_new(ops):
    store, crm = _OpsStore(), MemberCrm()
    store.row["payload"]["felony_conviction"] = True
    r = ops("GET", f"/{SID}/add-mentoring", store, crm)
    assert r.json()["replaced"] == [FELONY] and r.json()["notAdded"] == []
    assert ops("POST", f"/{SID}/add-mentoring", store, crm).json()["replaced"] == [FELONY]
    [log] = ops.logged
    assert log["details"]["fields"] == {"felonyConfiction": {"from": False, "to": True}}
    assert "felony" not in log["summary"].lower()       # the summary is also the stream note
    assert "felony" not in store.activity[0][1]["summary"].lower()


def test_switched_off_nothing_is_read_or_offered(ops, monkeypatch):
    monkeypatch.setenv("MEMBER_REGISTRATION", "false")
    get_settings.cache_clear()

    class Untouched(MemberCrm):
        async def list(self, *a, **k):
            raise AssertionError("the CRM is not read while the switch is off")
    store = _OpsStore()
    [row] = ops("GET", "", store, Untouched()).json()["submissions"]
    assert "canAddMentoring" not in row
    r = ops("POST", f"/{SID}/add-mentoring", store, Untouched())
    assert r.status_code == 409 and "switched off" in r.json()["detail"]
    assert store.overrides == []


def test_the_page_offers_it_only_where_the_server_marked_the_row():
    js = (ROOT / "ops/frontend/app.js").read_text(encoding="utf-8")
    assert "if (r.canAddMentoring) {" in js
    assert 'add.textContent = "Add mentoring to the existing profile";' in js
    assert "list(plan.notAdded)" in js and "list(plan.replaced)" in js
    assert "current.result.replaced" in js
