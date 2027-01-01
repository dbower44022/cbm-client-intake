"""The member form (#130, task 1; prds/130-member-registration-plan.md).

Rulings MR1, MR2, MR3 and MR9; decisions D4 to D7. A person who will not
mentor registers at /member/, accepts the three terms, and arrives in Mentor
Administration as a Member candidate. A person who already has a profile is
held, and Submission Admin offers only Discard.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from campaigns import config as campaign_cfg
from core.app import create_app
from core.config import apply_overrides, get_settings
from core.espo import EspoError
from core.receipts import _FORM_VALUES
from core.settings_areas import AREAS
from core.settings_registry import SETTINGS
from forms import ALL_SPECS, SPECS_BY_SLUG, info_request
from forms.member.orchestrator import (
    HELD_ADVICE,
    MemberProfileConflict,
    about_text,
    submit_member_application,
)
from forms.member.schemas import MemberApplication
from setup.readiness import FEATURES
from tests.test_campaign_attribution import Crm, _resumable

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "forms" / "member" / "frontend"

_BASE = dict(
    first_name="Pat", last_name="Office", email="pat.office@example.com",
    confirm_email="pat.office@example.com", zip_code="44113", phone="216-555-0144",
    contact_preference="Email", help_with="Office and administration",
    about_yourself="I ran an office for twenty years.\nI spoke with Dana at the chapter.",
    terms_accepted=True, submission_token="tok-member-form-1",
)


def _sub(**overrides) -> MemberApplication:
    return MemberApplication(**{**_BASE, **overrides})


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


# --- the schema (MR3) -------------------------------------------------------------------

@pytest.mark.parametrize("missing", ["first_name", "last_name", "email", "confirm_email",
                                     "zip_code", "phone", "help_with", "about_yourself",
                                     "terms_accepted"])
def test_each_required_answer_is_required(missing):
    data = dict(_BASE)
    data.pop(missing)
    with pytest.raises(ValidationError):
        MemberApplication(**data)


@pytest.mark.parametrize("field", ["help_with", "about_yourself"])
def test_a_blank_answer_is_refused(field):
    with pytest.raises(ValidationError):
        _sub(**{field: "   "})


def test_the_consent_box_must_be_ticked():
    with pytest.raises(ValidationError):
        _sub(terms_accepted=False)


def test_the_two_emails_must_match():
    with pytest.raises(ValidationError):
        _sub(confirm_email="someone.else@example.com")


def test_how_did_you_hear_is_optional():
    assert _sub().how_did_you_hear is None


def test_the_form_asks_no_mentoring_question():
    """MR3: one consent box, and none of the volunteer form's mentoring answers."""
    fields = set(MemberApplication.model_fields)
    for mentoring in ("why_volunteer", "work_experience", "resume", "areas_of_expertise",
                      "industry_experience", "fluent_languages", "linkedin_profile",
                      "currently_employed", "felony_conviction", "mentor_code_accepted",
                      "ethics_accepted", "allow_second_mentor_profile"):
        assert mentoring not in fields
    page = (FRONTEND / "index.html").read_text(encoding="utf-8")
    assert "Areas of Expertise" not in page and "Resume" not in page


def test_a_test_domain_address_is_refused():
    """With TRAINING_MENTORS off (the default), the form refuses a .test address."""
    with pytest.raises(ValidationError):
        _sub(email="pat@bma.test", confirm_email="pat@bma.test")


@pytest.fixture
def training(monkeypatch):
    def _set(switch: bool, domain: str) -> None:
        monkeypatch.setenv("TRAINING_MENTORS", "true" if switch else "false")
        monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", domain)
        get_settings.cache_clear()
    yield _set
    monkeypatch.delenv("TRAINING_MENTORS", raising=False)
    monkeypatch.delenv("SANDBOX_ADDRESS_DOMAIN", raising=False)
    get_settings.cache_clear()


def test_a_training_address_is_accepted_with_the_switch_on_and_the_domain_set(training):
    """Topic 146, TM6: a trainee registers with an address on the training domain."""
    training(True, "bma.test")
    sub = _sub(email="pat.trainee@bma.test", confirm_email="pat.trainee@bma.test")
    assert sub.email == "pat.trainee@bma.test"


@pytest.mark.parametrize("switch,domain", [(False, "bma.test"), (True, "")])
def test_a_training_address_is_refused_with_the_switch_off_or_the_domain_empty(training, switch, domain):
    training(switch, domain)
    with pytest.raises(ValidationError):
        _sub(email="pat.trainee@bma.test", confirm_email="pat.trainee@bma.test")


def test_another_test_address_is_refused_with_the_switch_on(training):
    training(True, "bma.test")
    with pytest.raises(ValidationError):
        _sub(email="someone@other.test", confirm_email="someone@other.test")


# --- the records (D5, MR9) --------------------------------------------------------------

@pytest.mark.asyncio
async def test_a_new_person_becomes_a_member_contact_and_a_member_candidate(hold_off):
    crm = Crm()
    client, _ = _resumable(crm)
    ids = await submit_member_application(_sub(), client)

    contact, = crm.created("Contact")
    assert contact["cContactType"] == ["Member"]
    assert contact["cTermsOfUseAccepted"] is True
    assert contact["cPrivacyPolicyAccepted"] is True
    assert contact["cCodeOfConductAccepted"] is True
    assert contact["emailAddress"] == "pat.office@example.com"

    profile, = crm.created("CMentorProfile")
    assert profile["mentorType"] == "Member" and profile["mentorStatus"] == "Candidate"
    assert profile["termsAccepted"] is True
    assert profile["contactRecordId"] == ids["contactId"]
    assert profile["name"] == "Pat Office"
    # Ruling TS3 (#177), which changes MR3: a member's code of conduct is the mentor code.
    assert profile["mentorCodeAccepted"] is True and profile["ethicsAgreementAccepted"] is True
    assert ids["mentorProfileId"]


@pytest.mark.asyncio
async def test_the_help_answer_is_the_first_line_of_the_about_text(hold_off):
    crm = Crm()
    client, _ = _resumable(crm)
    await submit_member_application(_sub(), client)
    profile, = crm.created("CMentorProfile")
    assert profile["mentoringWhyInterested"] == (
        "<p>Would like to help with: Office and administration</p>"
        "<p>I ran an office for twenty years.<br>I spoke with Dana at the chapter.</p>")


def test_the_about_text_escapes_what_the_visitor_typed():
    text = about_text("Other", "<script>x</script> & more")
    assert "<script>" not in text and "&lt;script&gt;" in text and "&amp; more" in text


@pytest.mark.asyncio
async def test_how_did_you_hear_goes_to_the_profile_and_the_contact(hold_off):
    crm = Crm()
    client, _ = _resumable(crm)
    await submit_member_application(_sub(how_did_you_hear="Personal Referral"), client)
    assert crm.created("Contact")[0]["cHowDidYouHear"] == "Personal Referral"
    assert crm.created("CMentorProfile")[0]["howDidYouHearAboutCBM"] == "Personal Referral"


@pytest.mark.asyncio
async def test_a_known_prospect_is_reused_relabelled_and_its_consent_set(hold_off):
    """D5: a known email reuses its Contact; Member is appended and Prospect
    removed; the three consent boxes are true-wins; curated details stay."""
    crm = Crm()
    crm.add("Contact", {"id": "c-7", "emailAddress": "pat.office@example.com",
                        "firstName": "Patricia", "lastName": "Office",
                        "cContactType": ["Prospect"], "cTermsOfUseAccepted": False,
                        "cPrivacyPolicyAccepted": False, "cCodeOfConductAccepted": None})
    client, _ = _resumable(crm)
    ids = await submit_member_application(_sub(), client)

    assert ids["contactId"] == "c-7"
    assert not crm.created("Contact")
    row = crm.rows["Contact"]["c-7"]
    assert row["cContactType"] == ["Member"]
    assert row["cTermsOfUseAccepted"] is True
    assert row["cPrivacyPolicyAccepted"] is True
    assert row["cCodeOfConductAccepted"] is True
    assert row["firstName"] == "Patricia"            # never overwritten
    profile, = crm.created("CMentorProfile")
    assert profile["contactRecordId"] == "c-7"
    # A repeat submitter whose Contact already existed gets no new lead.
    assert not crm.created("CProspect")


@pytest.mark.asyncio
async def test_a_known_client_keeps_its_type_and_gains_member(hold_off):
    crm = Crm()
    crm.add("Contact", {"id": "c-8", "emailAddress": "pat.office@example.com",
                        "firstName": "Pat", "lastName": "Office", "cContactType": ["Client"]})
    client, _ = _resumable(crm)
    await submit_member_application(_sub(), client)
    assert crm.rows["Contact"]["c-8"]["cContactType"] == ["Client", "Member"]


@pytest.mark.asyncio
async def test_an_unticked_text_box_never_takes_back_a_text_opt_in(hold_off):
    crm = Crm()
    crm.add("Contact", {"id": "c-9", "emailAddress": "pat.office@example.com",
                        "firstName": "Pat", "lastName": "Office", "cSmsOptIn": True})
    client, _ = _resumable(crm)
    await submit_member_application(_sub(sms_consent=False), client)
    assert crm.rows["Contact"]["c-9"]["cSmsOptIn"] is True
    assert not any("cSmsOptIn" in p for _, p in crm.updated("Contact"))


# --- the lead and the receipt (D5) ------------------------------------------------------

@pytest.mark.asyncio
async def test_a_new_member_gets_a_lead_converted_at_once_from_the_member_form(hold_off):
    crm = Crm()
    client, _ = _resumable(crm)
    ids = await submit_member_application(_sub(), client)
    lead, = crm.created("CProspect")
    assert lead["leadSource"] == "Member application" == campaign_cfg.SOURCE_MEMBER
    assert lead["leadStatus"] == "Converted"
    assert lead["promotedContactId"] == ids["contactId"]
    assert ids["leadId"]


@pytest.mark.asyncio
async def test_a_crm_without_the_member_source_costs_the_lead_never_the_registration(hold_off):
    """Fact F20: before scripts/plans/member-application-options.json is
    applied, the CRM refuses the lead's unknown source. record_lead is
    best-effort: the refusal is logged and reported, and the Contact and the
    profile are still made. No change to campaigns/attribution.py was needed."""

    class NoMemberSource(Crm):
        async def create(self, entity, payload):
            if entity == "CProspect" and payload.get("leadSource") == "Member application":
                raise EspoError("create CProspect failed: 400 validationFailure leadSource")
            return await super().create(entity, payload)

    crm = NoMemberSource()
    client, _ = _resumable(crm)
    ids = await submit_member_application(_sub(), client)
    assert crm.created("Contact") and crm.created("CMentorProfile")
    assert not crm.created("CProspect")
    assert "lead was not recorded" in ids["leadWarning"]


def test_the_receipt_names_the_member_form():
    assert _FORM_VALUES["member"] == "Member Application"
    assert SPECS_BY_SLUG["member"].title == "Member"


def test_the_crm_plan_adds_both_values():
    plan = json.loads((ROOT / "scripts/plans/member-application-options.json").read_text())
    adds = {(o["entity"], o["field"]): o["add"] for o in plan["enumOptions"]}
    assert adds == {("CProspect", "leadSource"): ["Member application"],
                    ("CIntakeSubmission", "form"): ["Member Application"]}


# --- the hold (D4) ----------------------------------------------------------------------

_PROFILE = {"id": "P-A", "name": "Pat Office", "mentorStatus": "Active"}


@pytest.mark.asyncio
async def test_a_person_with_a_profile_is_held_before_any_write(hold_on):
    crm = Crm()
    crm.add("Contact", {"id": "c-1", "emailAddress": "pat.office@example.com"})
    crm.add("CMentorProfile", {**_PROFILE, "contactRecordId": "c-1"})
    crm.creates.clear()
    with pytest.raises(MemberProfileConflict) as held:
        await submit_member_application(_sub(), crm)
    assert held.value.status == "held_mentor"
    text = str(held.value)
    assert "CMentorProfile/P-A" in text                       # Submission Admin links it
    assert text.startswith("This person already has a member record")
    assert text.endswith("Give them a team in Mentor Administration instead.")
    assert crm.creates == [] and crm.updates == []


@pytest.mark.asyncio
async def test_a_profile_whose_chapter_email_is_the_address_holds(hold_on):
    crm = Crm()
    crm.add("CMentorProfile", {**_PROFILE, "cbmEmail": "pat.office@example.com"})
    crm.creates.clear()
    with pytest.raises(MemberProfileConflict):
        await submit_member_application(_sub(), crm)
    assert crm.creates == []


@pytest.mark.asyncio
async def test_the_hold_follows_the_volunteer_switch(hold_off):
    crm = Crm()
    crm.add("Contact", {"id": "c-1", "emailAddress": "pat.office@example.com"})
    crm.add("CMentorProfile", {**_PROFILE, "contactRecordId": "c-1"})
    client, _ = _resumable(crm)
    await submit_member_application(_sub(), client)          # switch off: delivered
    assert len(crm.created("CMentorProfile")) == 1
    assert len(crm.rows["CMentorProfile"]) == 2


class _OpsStore:
    def __init__(self, form_slug="member"):
        self.rows = {"held1": {"id": "held1", "form_slug": form_slug, "status": "held_mentor",
                               "payload": dict(_BASE),
                               "last_error": "This person already has a member record: Pat Office "
                                             "(Active), CMentorProfile/P-A. Matched by its BMA "
                                             "email, pat.office@example.com. Give them a team in "
                                             "Mentor Administration instead."}}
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


def test_submission_admin_never_makes_a_second_profile_for_a_member(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    get_settings.cache_clear()
    monkeypatch.setattr("ops.router.current_user",
                        lambda request: {"userName": "staffer", "name": "Staff Er", "teams": [],
                                         "isAdmin": True})
    monkeypatch.setattr("ops.router._api_client", lambda: None)
    app = create_app([info_request.SPEC])
    store = _OpsStore()
    app.state.submission_store = store
    with TestClient(app) as c:
        r = c.post("/ops/api/submissions/held1/second-profile", json={})
    assert r.status_code == 409
    assert r.json()["detail"] == HELD_ADVICE
    assert store.overrides == [] and store.redriven == []
    get_settings.cache_clear()


def test_submission_admin_offers_only_discard_with_d4_s_words():
    js = (ROOT / "ops/frontend/app.js").read_text(encoding="utf-8")
    assert HELD_ADVICE in js
    assert 'r.status === "held_mentor" && r.form_slug === "member"' in js
    # The Profile ▾ control (Make a second profile anyway) skips a member row,
    # in the queue and on the record; Discard is unchanged.
    assert "MENTOR_HELD[r.status] && !memberHeld(r)" in js
    assert "MENTOR_HELD[current.status] && !memberHeld(current)" in js


# --- the switch (D6, D7) ----------------------------------------------------------------

def _app(**overrides) -> TestClient:
    get_settings.cache_clear()
    client = TestClient(create_app(ALL_SPECS))
    apply_overrides(overrides)
    return client


def test_the_member_form_is_absent_until_switched_on():
    client = _app()
    try:
        assert client.get("/member/").status_code == 404
        assert client.head("/member/").status_code == 404
        assert client.post("/api/member/intake", json={}).status_code == 404
        apply_overrides({"member_registration": "true"})
        page = client.get("/member/")
        assert page.status_code == 200
        assert client.head("/member/").status_code == 200   # what the volunteer page asks
        assert "Become a Member" in page.text
        assert "Join the chapter as a member who helps without mentoring clients. " \
               "It takes about five minutes." in page.text
        assert "Submit Application" in page.text
        assert "{{org}}" not in page.text                      # branded as served
    finally:
        apply_overrides({})
        get_settings.cache_clear()


def test_the_switch_is_off_by_default_and_registered():
    get_settings.cache_clear()
    assert get_settings().member_registration is False
    spec = next(s for s in SETTINGS if s.key == "member_registration")
    assert spec.kind == "bool" and spec.component == "both"   # the worker delivers add mentoring
    assert any("member_registration" in h.keys for a in AREAS for h in a.headings)
    assert any(f.flag == "member_registration" for f in FEATURES)
    fixture = json.loads((ROOT / "tests/fixtures/setup_payload_before_integrations.json").read_text())
    rows = [s for g in fixture["groups"] for s in g["settings"] if s["key"] == "member_registration"]
    assert len(rows) == 1 and rows[0]["label"] == "Member registration form"


def test_the_page_follows_the_public_pages_rules():
    page = (FRONTEND / "index.html").read_text(encoding="utf-8")
    assert "<title>Join {{org}} as a Member</title>" in page
    assert '<meta name="cbm-org" content="{{org}}" />' in page
    # "Required" in words, never an asterisk alone; no disabled button.
    assert '<span class="cbm-required">*</span>' not in page
    assert page.count('<span class="cbm-required">Required</span>') >= 8
    assert "disabled" not in page
    assert page.index("/shared/busy.js") < page.index("app.js")
    for choice in ("Office and administration", "Partner or sponsor relations",
                   "Ambassador", "Other"):
        assert f'"{choice}"' in (FRONTEND / "options.js").read_text(encoding="utf-8")


def test_the_volunteer_page_links_to_the_member_form_only_while_it_is_on():
    page = (ROOT / "forms/volunteer/frontend/index.html").read_text(encoding="utf-8")
    assert ('<p class="intake__sub" id="member_link" hidden>Not planning to mentor? '
            '<a href="/member/">Join as a member instead.</a></p>') in page
    js = (ROOT / "forms/volunteer/frontend/app.js").read_text(encoding="utf-8")
    assert 'fetch("/member/", { method: "HEAD"' in js and "line.hidden = false" in js
