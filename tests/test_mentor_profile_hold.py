"""A repeat volunteer application is held, not delivered (VOLUNTEER_PROFILE_HOLD;
Doug, 12-05-26, after Sharon Rose's three profiles on the Association's CRM).

The volunteer form used to make a new mentor profile on every application, and
a second profile took the first one's Contact link. With the switch on, a
sender who already has a mentor profile is held in Submission Admin, where
staff make a second profile anyway or discard it.
"""
from __future__ import annotations

import dataclasses

import pytest
from fastapi.testclient import TestClient

import worker
from core import receipts, store as store_mod
from core.app import create_app
from core.config import Settings, get_settings
from core.crm_upsert import CompanyConflict, HoldForReview, MentorProfileConflict
from core.espo import EspoError, EspoTransportError
from core.store import Claimed
from forms import info_request, volunteer
from forms.volunteer.orchestrator import CONTACT, MENTOR_PROFILE, submit_application
from forms.volunteer.schemas import VolunteerApplication


class _Crm:
    """A CRM holding one person: a Contact and the mentor profile linked to it."""

    def __init__(self, *, contact=None, linked=None, by_cbm=None, refuse=None):
        self.contact, self.linked, self.by_cbm, self.refuse = contact, linked, by_cbm, refuse
        self.creates, self.updates, self.lookups = [], [], []
        self._n = 0

    async def find_one(self, entity, attribute, value, select="id"):
        self.lookups.append((entity, attribute, value))
        if self.refuse is not None and entity == MENTOR_PROFILE:
            raise self.refuse
        if entity == CONTACT and attribute == "emailAddress":
            return {"id": self.contact} if self.contact else None
        if entity == MENTOR_PROFILE and attribute == "contactRecordId":
            return self.linked if self.linked and value == self.contact else None
        if entity == MENTOR_PROFILE and attribute == "cbmEmail":
            return self.by_cbm
        return None

    async def get(self, entity, record_id, select=None):
        return {"id": record_id}

    async def list(self, *a, **k):
        return {"list": [], "total": 0}

    async def metadata_enum_options(self, entity, field):
        return None

    async def metadata(self, *a, **k):
        return None

    async def create(self, entity, payload):
        self._n += 1
        self.creates.append((entity, payload))
        return {"id": f"{entity}-{self._n}", **payload}

    async def update(self, entity, record_id, payload):
        self.updates.append((entity, record_id, payload))
        return {"id": record_id, **payload}

    async def relate(self, *a, **k):
        return None

    async def upload_attachment(self, **k):
        return "att-1"


_SHARON = {"id": "P-A", "name": "Sharon Test", "mentorStatus": "Active"}

_BASE = dict(
    first_name="Sharon", last_name="Test", email="sharon.test@example.com",
    confirm_email="sharon.test@example.com", zip_code="44122", phone="216-555-0144",
    why_volunteer="because", areas_of_expertise=["Marketing & Branding"],
    industry_experience=["Technology & Software"], fluent_languages=["English"],
    terms_accepted=True, submission_token="tok-volunteer-hold",
)


def _app_sub(**overrides) -> VolunteerApplication:
    return VolunteerApplication(**{**_BASE, **overrides})


@pytest.fixture
def hold_on(monkeypatch):
    monkeypatch.setenv("VOLUNTEER_PROFILE_HOLD", "true")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def hold_off(monkeypatch):
    monkeypatch.delenv("VOLUNTEER_PROFILE_HOLD", raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


# --- the check, in the volunteer form ------------------------------------------

@pytest.mark.asyncio
async def test_switch_off_makes_a_profile_as_before(hold_off):
    crm = _Crm(contact="C-1", linked=_SHARON)
    ids = await submit_application(_app_sub(), crm)
    assert ids["mentorProfileId"] and MENTOR_PROFILE in [e for e, _ in crm.creates]
    assert crm.lookups == [(CONTACT, "emailAddress", "sharon.test@example.com")]


@pytest.mark.asyncio
async def test_a_contact_that_links_a_profile_holds_before_any_write(hold_on):
    crm = _Crm(contact="C-1", linked=_SHARON)
    with pytest.raises(MentorProfileConflict) as excinfo:
        await submit_application(_app_sub(), crm)
    assert crm.creates == [] and crm.updates == []
    exc = excinfo.value
    assert exc.status == "held_mentor" and exc.profile_id == "P-A"
    assert "Sharon Test (Active), CMentorProfile/P-A" in str(exc)
    assert "the contact with the email sharon.test@example.com" in str(exc)


@pytest.mark.asyncio
async def test_a_profile_whose_cbm_email_is_the_address_holds(hold_on):
    crm = _Crm(contact=None, by_cbm=_SHARON)
    with pytest.raises(MentorProfileConflict) as excinfo:
        await submit_application(_app_sub(), crm)
    assert crm.creates == []
    assert "email, sharon.test@example.com" in str(excinfo.value)


@pytest.mark.asyncio
async def test_a_known_contact_without_a_profile_is_delivered(hold_on):
    """Sharon's third application matched her client Contact, which had no
    mentor profile: that is not a repeat, so it delivers."""
    crm = _Crm(contact="C-client")
    ids = await submit_application(_app_sub(), crm)
    assert ids["mentorProfileId"]


@pytest.mark.asyncio
async def test_make_a_second_profile_anyway_delivers_a_bma_email_match(hold_on):
    crm = _Crm(contact=None, by_cbm=_SHARON)
    ids = await submit_application(_app_sub(allow_second_mentor_profile=True), crm)
    assert ids["mentorProfileId"]
    assert (MENTOR_PROFILE, "cbmEmail", "sharon.test@example.com") not in crm.lookups


@pytest.mark.asyncio
async def test_a_contact_match_holds_even_with_the_staff_override(hold_on):
    """Doug, 12-07-26, option B (found at stop 3): a second profile on the
    same Contact takes the Contact's link from the first profile."""
    crm = _Crm(contact="C-1", linked=_SHARON)
    with pytest.raises(MentorProfileConflict) as excinfo:
        await submit_application(_app_sub(allow_second_mentor_profile=True), crm)
    assert excinfo.value.by_contact and crm.creates == []
    assert MentorProfileConflict.CONTACT_MATCH in str(excinfo.value)


@pytest.mark.asyncio
async def test_a_refused_lookup_delivers_rather_than_losing_the_application(hold_on):
    crm = _Crm(contact="C-1", linked=_SHARON, refuse=EspoError("HTTP 403 forbidden"))
    ids = await submit_application(_app_sub(), crm)
    assert ids["mentorProfileId"]


@pytest.mark.asyncio
async def test_an_unreachable_crm_raises_so_the_delivery_retries(hold_on):
    crm = _Crm(contact="C-1", refuse=EspoTransportError("timeout"))
    with pytest.raises(EspoTransportError):
        await submit_application(_app_sub(), crm)


# --- statuses, receipt -----------------------------------------------------------

def test_the_hold_statuses_are_the_store_s():
    assert MentorProfileConflict.status == store_mod.STATUS_HELD_MENTOR
    assert CompanyConflict.status == store_mod.STATUS_HELD_COMPANY
    assert issubclass(CompanyConflict, HoldForReview)
    assert store_mod.STATUS_HELD_MENTOR in store_mod.OPEN_REVIEW_STATUSES


def test_the_receipt_reads_held_duplicate_and_names_the_profile():
    assert receipts.receipt_status("held_mentor") == "Held-Duplicate"
    msg = receipts.intake_message({
        "status": "held_mentor", "form_slug": "volunteer",
        "last_error": "This person already has a mentor profile: Sharon Test (Active), "
                      "CMentorProfile/P-A. Matched by the contact with the email x@y.z.",
    })
    assert "Existing mentor profile" in msg and "Sharon Test" in msg
    assert "Make a second profile anyway" in msg and "Discard" in msg


# --- the worker ------------------------------------------------------------------

class _Store:
    def __init__(self):
        self.failed, self.completed, self.retried = [], [], []

    async def save_progress(self, sid, progress):
        pass

    async def mark_completed(self, sid, result, *, auto_close_reason=None):
        self.completed.append((sid, result))

    async def mark_retry(self, sid, **kw):
        self.retried.append(sid)

    async def mark_failed(self, sid, *, status, error):
        self.failed.append((sid, status, error))


def _claimed(overrides=None):
    payload = {k: v for k, v in _BASE.items()}
    return Claimed(id="sub-v", form_slug="volunteer", submission_token="tok-volunteer-hold",
                   payload=payload, progress=None, attempt_count=0, overrides=overrides)


@pytest.mark.asyncio
async def test_worker_holds_a_repeat_volunteer(monkeypatch, hold_on):
    monkeypatch.setattr(worker, "_client", lambda s: _Crm(contact="C-1", linked=_SHARON))
    store = _Store()
    await worker.process_one(store, Settings(espo_dry_run=True), _claimed())
    assert store.completed == [] and store.retried == []
    [(sid, status, why)] = store.failed
    assert (sid, status) == ("sub-v", "held_mentor") and "Sharon Test" in why


@pytest.mark.asyncio
async def test_worker_delivers_with_the_staff_override(monkeypatch, hold_on):
    monkeypatch.setattr(worker, "_client", lambda s: _Crm(contact=None, by_cbm=_SHARON))
    store = _Store()
    await worker.process_one(store, Settings(espo_dry_run=True),
                             _claimed({"allow_second_mentor_profile": True}))
    assert store.failed == [] and len(store.completed) == 1


# --- the public form cannot skip the hold ---------------------------------------

def test_a_public_post_cannot_set_the_staff_only_field(monkeypatch, hold_off):
    seen = []

    async def capture(sub, client):
        seen.append(sub.allow_second_mentor_profile)
        return {"contactId": "C", "mentorProfileId": "P"}

    spec = dataclasses.replace(volunteer.SPEC, orchestrator=capture)
    with TestClient(create_app([spec])) as c:
        r = c.post("/api/volunteer/intake",
                   json={**_BASE, "submission_token": "tok-public-1",
                         "allow_second_mentor_profile": True})
    assert r.status_code == 200, r.text
    assert seen == [False]


# --- Submission Admin ------------------------------------------------------------

_USER = {"userName": "staffer", "name": "Staff Person", "isAdmin": True,
         "teams": ["Marketing Admin Team"], "roles": [], "token": "t", "userId": "u1"}


_BY_CBM = ("This person already has a mentor profile: Sharon Test (Active), "
           "CMentorProfile/P-A. Matched by its BMA email, sharon.test@example.com.")
_BY_CONTACT = ("This person already has a mentor profile: Sharon Test (Active), "
               "CMentorProfile/P-A. Matched by the contact with the email sharon.test@example.com.")


class _OpsStore:
    def __init__(self, status="held_mentor", why=_BY_CBM):
        self.rows = {"held1": {"id": "held1", "form_slug": "volunteer", "status": status,
                               "payload": dict(_BASE), "last_error": why}}
        self.overrides, self.redriven, self.activity = [], [], []

    async def get_submission(self, sid):
        return self.rows.get(sid)

    async def set_delivery_overrides(self, sid, overrides, *, acted_by=None):
        self.overrides.append((sid, overrides, acted_by))
        return True

    async def redrive(self, sid, *, acted_by=None):
        self.redriven.append((sid, acted_by))
        return True

    async def add_activity(self, sid, **kw):
        self.activity.append((sid, kw))


def _post(monkeypatch, store):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    get_settings.cache_clear()
    monkeypatch.setattr("ops.router.current_user", lambda request: _USER)
    monkeypatch.setattr("ops.router._api_client", lambda: None)
    app = create_app([info_request.SPEC])
    app.state.submission_store = store
    with TestClient(app) as c:
        return c.post("/ops/api/submissions/held1/second-profile", json={})


def test_make_a_second_profile_sets_the_override_and_requeues(monkeypatch):
    store = _OpsStore()
    r = _post(monkeypatch, store)
    assert r.status_code == 200 and r.json()["status"] == "requeued"
    assert store.overrides == [("held1", {"allow_second_mentor_profile": True}, "staffer")]
    assert store.redriven == [("held1", "staffer")]
    assert "second profile" in store.activity[0][1]["summary"]


def test_make_a_second_profile_refuses_a_row_not_held_for_one(monkeypatch):
    store = _OpsStore(status="held_company")
    r = _post(monkeypatch, store)
    assert r.status_code == 409 and store.overrides == [] and store.redriven == []


def test_make_a_second_profile_refuses_a_contact_match(monkeypatch):
    store = _OpsStore(why=_BY_CONTACT)
    r = _post(monkeypatch, store)
    assert r.status_code == 409 and "existing contact" in r.json()["detail"]
    assert store.overrides == [] and store.redriven == []
