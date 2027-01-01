"""Volunteer application -> Contact (Mentor) + linked CMentorProfile.

Reconciled against the deployed crm-test instance (2026-05-28). The mentor
model mirrors the client side: a native Contact carries identity plus
``cContactType = ["Mentor"]``, and the mentor-specific data lives on a
CMentorProfile record linked back to the Contact via ``contactRecord``
(FK ``contactRecordId``). The earlier flat-Contact mapping (per MR-Contact.yaml)
did not match the instance — only ``cContactType`` existed there.

Mapping decisions (confirmed with the product owner):
  * mentorStatus  -> "Candidate" (new applicant; enum has no "Submitted")
  * mentorType    -> "Mentor"
  * industry_experience (multi-select) -> ``industryExperience`` (multiEnum) — all
    selections stored (the field was made a multiEnum with the canonical 28-value
    list on both CRMs 2026-06-30).
  * terms_accepted -> CMentorProfile.termsAccepted (a dedicated bool field).

Resume upload is stored on ``CMentorProfile.resumeUpload`` (a file field): the
file is created as an EspoCRM Attachment bound to that field, and its id is set
on the profile at create time.

NOT YET DEPLOYED / deferred:
  * currently_employed / contact_preference / phone_type have no target field.
"""

from __future__ import annotations

import html
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from campaigns import attribution as attrib
from campaigns import config as campaign_cfg
from core import terms
from core.branding import abbr, render_text
from core.config import get_settings
from core.crm_upsert import (
    HoldForReview,
    MentorProfileConflict,
    existing_mentor_profile,
    find_create_or_fill,
)
from core.enum_filter import EnumSanitizer
from core.espo import EspoApi, EspoError, EspoTransportError
from core.member_kinds import is_member
from core.phone import e164_or_none
from core.receipts import HELD_MEMBER_NOTE

from .schemas import VolunteerApplication

log = logging.getLogger("cbm_intake.volunteer")

CONTACT = "Contact"  # native
MENTOR_PROFILE = "CMentorProfile"

# --- Contact attributes (reconciled against the deployed instance) ---
C_CONTACT_TYPE = "cContactType"       # multiEnum
C_LINKEDIN = "cLinkedInProfile"       # url
C_PREFERRED_NAME = "cPreferredName"   # varchar
C_CONTACT_METHOD = "cPreferredContactMethod"  # enum
C_EMPLOYMENT = "cEmploymentStatus"    # enum
C_HOW_HEARD = "cHowDidYouHear"        # enum on Contact (same as the other forms)
# The single consent checkbox sets all three Contact bools.
C_TERMS_ACCEPTED = "cTermsOfUseAccepted"       # bool on Contact
C_SMS_OPT_IN = "cSmsOptIn"                     # bool on Contact — texts (ruling 9), true-only
C_PRIVACY_ACCEPTED = "cPrivacyPolicyAccepted"  # bool on Contact
C_CODE_OF_CONDUCT = "cCodeOfConductAccepted"   # bool on Contact

# Contact fields eligible for null-fill on a repeat submission (the match key,
# any FK, and the cContactType discriminator are excluded so they are never
# back-written over a curated record).
_CONTACT_FILL_KEYS = (
    C_SMS_OPT_IN,
    "firstName", "lastName", "middleName", C_PREFERRED_NAME, "addressStreet",
    "addressPostalCode", "phoneNumber", C_LINKEDIN, C_CONTACT_METHOD, C_EMPLOYMENT,
    C_HOW_HEARD, C_TERMS_ACCEPTED, C_PRIVACY_ACCEPTED, C_CODE_OF_CONDUCT,
)
#: Consent and opt-in boxes: a tick sets True over a stored False, never the
#: reverse (Doug's ruling 10-22-26); an unticked box is simply not sent.
_TRUE_WINS = (C_SMS_OPT_IN, C_TERMS_ACCEPTED, C_PRIVACY_ACCEPTED, C_CODE_OF_CONDUCT)
#: The date of acceptance: a later one replaces an earlier one (TS4, #177).
_LATER_WINS = (terms.FIELD,)

# --- CMentorProfile attributes ---
P_CBM_EMAIL = "cbmEmail"              # varchar — the member's chapter address
P_CONTACT_LINK = "contactRecordId"    # belongsTo Contact (link FK)
P_STATUS = "mentorStatus"             # enum
P_TYPE = "mentorType"                 # enum
P_WHY = "mentoringWhyInterested"      # wysiwyg
P_BIO = "mentorProfessionalBio"       # wysiwyg
P_AREA_OF_EXPERTISE = "areaOfExpertise"  # multiEnum (the mentor's skill areas)
P_LANGUAGES = "fluentLanguages"       # multiEnum
P_INDUSTRY_EXP = "industryExperience"  # multiEnum (all selections)
P_HOW_HEARD = "howDidYouHearAboutCBM"  # enum (sanitized via san.enum)
P_FELONY = "felonyConfiction"         # bool (note: CRM field name is misspelled)
P_TERMS = "termsAccepted"             # bool
P_MENTOR_CODE = "mentorCodeAccepted"  # bool — the mentor-specific code-of-conduct
P_ETHICS = "ethicsAgreementAccepted"  # bool — the form's Code of Conduct IS the
                                      # mentor code of ethics; /mentoradmin's
                                      # completeness rule requires this flag
P_DESCRIPTION = "description"          # text — used to note any dropped values
P_RESUME_ID = "resumeUploadId"        # file field FK (-> Attachment)
RESUME_FIELD = "resumeUpload"         # the file field the attachment binds to

# --- System-set values ---
CONTACT_TYPE_MENTOR = "Mentor"
MENTOR_STATUS_NEW = "Candidate"
MENTOR_TYPE_DEFAULT = "Mentor"


async def _contact_payload(sub: VolunteerApplication, client: EspoApi, san: EnumSanitizer) -> dict:
    """The Contact this application describes."""
    payload: dict = {
        "firstName": sub.first_name,
        "lastName": sub.last_name,
        "emailAddress": str(sub.email),
        "addressPostalCode": sub.zip_code,
        C_CONTACT_TYPE: [CONTACT_TYPE_MENTOR],
        C_TERMS_ACCEPTED: bool(sub.terms_accepted),
        C_PRIVACY_ACCEPTED: bool(sub.terms_accepted),
        C_CODE_OF_CONDUCT: bool(sub.terms_accepted),
    }
    phone = e164_or_none(sub.phone)  # omit an implausible phone rather than 400
    if phone:
        payload["phoneNumber"] = phone
    if sub.middle_initial:
        payload["middleName"] = sub.middle_initial
    if sub.preferred_name:
        payload[C_PREFERRED_NAME] = sub.preferred_name
    if sub.street:
        payload["addressStreet"] = sub.street
    if sub.linkedin_profile:
        payload[C_LINKEDIN] = sub.linkedin_profile
    if sub.contact_preference:
        method = await san.enum(CONTACT, C_CONTACT_METHOD, sub.contact_preference)
        if method:
            payload[C_CONTACT_METHOD] = method
    if sub.currently_employed:
        employment = await san.enum(CONTACT, C_EMPLOYMENT, sub.currently_employed)
        if employment:
            payload[C_EMPLOYMENT] = employment
    if sub.how_did_you_hear:
        # Also record how-heard on the Contact (like the other forms) so it shows
        # on the person/"client" record, not only on the linked CMentorProfile.
        how_heard = await san.enum(CONTACT, C_HOW_HEARD, sub.how_did_you_hear)
        if how_heard:
            payload[C_HOW_HEARD] = how_heard

    if sub.sms_consent:
        # True-only: an unticked box never flips a prior opt-in (the EV-12 rule).
        payload[C_SMS_OPT_IN] = True
    payload.update(await terms.submission_date(client, get_settings(), sub))
    return payload


async def _find_or_create_mentor_contact(
    sub: VolunteerApplication, client: EspoApi, san: EnumSanitizer
) -> str:
    """Find-or-create the mentor's Contact by email and return its id.

    On a repeat email the matched Contact is reused and any *empty* field is
    backfilled — never overwriting curated data (see ``find_create_or_fill``).
    """
    payload = await _contact_payload(sub, client, san)
    contact_id, action = await find_create_or_fill(
        client, CONTACT,
        match_attr="emailAddress", match_value=str(sub.email),
        create_payload=payload, fill_keys=_CONTACT_FILL_KEYS, true_wins=_TRUE_WINS,
        later_wins=_LATER_WINS,
    )
    log.info("Contact %s (%s) for %s", contact_id, action, sub.email)
    return contact_id


async def _upload_resume(sub: VolunteerApplication, client: EspoApi) -> str:
    """Upload the file as an Attachment bound to CMentorProfile.resumeUpload;
    its id, set on the profile, links it."""
    return await client.upload_attachment(
        filename=sub.resume.filename,
        content_type=sub.resume.content_type,
        data_base64=sub.resume.data_base64,
        related_type=MENTOR_PROFILE,
        field=RESUME_FIELD,
    )


async def _create_mentor_profile(
    sub: VolunteerApplication, client: EspoApi, contact_id: str, san: EnumSanitizer
) -> str:
    """Create the CMentorProfile holding the mentor-specific data.

    Enum-backed fields are sanitized against the live CRM options first: an
    unrecognized value (e.g. a drifted industry/language option) is dropped rather
    than failing the whole create, so the mentor record — and the applicant's
    contact details — are always captured. Anything dropped is noted on the record
    (``description``) for staff follow-up. The shared ``san`` spans the whole
    delivery (Contact + profile) so all dropped values aggregate into one note.
    """
    expertise = await san.multi(MENTOR_PROFILE, P_AREA_OF_EXPERTISE, sub.areas_of_expertise)

    payload: dict = {
        "name": f"{sub.first_name} {sub.last_name}",
        P_CONTACT_LINK: contact_id,
        P_STATUS: MENTOR_STATUS_NEW,
        P_TYPE: MENTOR_TYPE_DEFAULT,
        P_WHY: sub.why_volunteer,
        P_AREA_OF_EXPERTISE: expertise,
        P_FELONY: sub.felony_conviction,
        P_TERMS: sub.terms_accepted,
        P_MENTOR_CODE: bool(sub.terms_accepted),
        P_ETHICS: bool(sub.terms_accepted),
    }
    if sub.work_experience:
        payload[P_BIO] = sub.work_experience
    if sub.fluent_languages:
        languages = await san.multi(MENTOR_PROFILE, P_LANGUAGES, sub.fluent_languages)
        if languages:
            payload[P_LANGUAGES] = languages
    if sub.industry_experience:
        industries = await san.multi(MENTOR_PROFILE, P_INDUSTRY_EXP, sub.industry_experience)
        if industries:
            payload[P_INDUSTRY_EXP] = industries
    if sub.how_did_you_hear:
        # Sanitized: the form list tracks Contact.cHowDidYouHear, whose options may
        # differ from this profile enum — drop a mismatch rather than 400 the create.
        how_heard = await san.enum(MENTOR_PROFILE, P_HOW_HEARD, sub.how_did_you_hear)
        if how_heard:
            payload[P_HOW_HEARD] = how_heard
    note = san.note()
    if note:
        payload[P_DESCRIPTION] = note
    if sub.resume is not None:
        payload[P_RESUME_ID] = await _upload_resume(sub, client)

    created = await client.create(MENTOR_PROFILE, payload)
    return created["id"]


# The repeat-profile check lives in core/crm_upsert (moved there 12-09-26, #102).
_existing_mentor_profile = existing_mentor_profile


# --- Add mentoring to an existing profile (#130, MR7 and D2) -------------------------
#
# A member who does not mentor sent the volunteer form; staff chose *Add
# mentoring to the existing profile* in Submission Admin. Their answers go onto
# their own profile and Contact, into empty fields only, with one exception
# (``_PROFILE_TRUE_WINS``).

#: The profile answers the action adds, with the form's own label for each.
_PROFILE_LABELS = {
    P_WHY: "Why would you like to volunteer?",
    P_BIO: "Describe your work experience",
    P_RESUME_ID: "Upload Resume",
    P_INDUSTRY_EXP: "Industry Experience",
    P_AREA_OF_EXPERTISE: "Areas of Expertise",
    P_LANGUAGES: "Fluent Languages",
    P_HOW_HEARD: "How did you hear about {{org}}?",
    P_FELONY: "Have you ever been convicted of a felony?",
}
#: The Contact answers: the public forms' repeat-submitter rule.
_CONTACT_LABELS = {
    "firstName": "First Name",
    "middleName": "Middle Initial",
    "lastName": "Last Name",
    C_PREFERRED_NAME: "Preferred Name",
    "addressStreet": "Street",
    "addressPostalCode": "Zip Code",
    "phoneNumber": "Phone",
    C_CONTACT_METHOD: "How should we contact you?",
    C_EMPLOYMENT: "Are you currently employed?",
    C_LINKEDIN: "LinkedIn Profile",
    C_HOW_HEARD: "How did you hear about {{org}}?",
}
#: The terms: the applicant's own tick sets True over a stored False.
_PROFILE_TERMS = (P_TERMS, P_MENTOR_CODE, P_ETHICS)
#: The one answer written over a stored one: a Yes replaces a No, never the
#: reverse (Doug's ruling 130.10, 12-31-26). The CRM's yes/no field starts at
#: No, so a stored No may be an answer nobody gave.
_PROFILE_TRUE_WINS = (P_FELONY,)


class ProfileNotFound(HoldForReview):
    """Staff chose to add mentoring to a profile that delivery cannot find.
    Held again, before any write: this action never makes a profile."""

    status = MentorProfileConflict.status

    def __init__(self) -> None:
        super().__init__(
            "Nothing was added: this person's existing profile was not found when the "
            "application was delivered. It may have been deleted. Check the person in "
            "Mentor Administration, then choose again.")


@dataclass
class MentoringPlan:
    """What the action writes, and what it leaves out."""

    profile: dict[str, Any]
    profile_fill: dict[str, Any] = field(default_factory=dict)
    add_resume: bool = False
    contact_id: Optional[str] = None
    contact_payload: dict[str, Any] = field(default_factory=dict)
    #: Answers left out, in the words of the form's labels.
    not_added: list[str] = field(default_factory=list)
    #: The profile fields where a Yes goes over a stored No (``_PROFILE_TRUE_WINS``).
    replaced_fields: list[str] = field(default_factory=list)

    @property
    def replaced(self) -> list[str]:
        """Those answers, in the words of the form's labels."""
        return [render_text(_PROFILE_LABELS[name]) for name in self.replaced_fields]


def _blank(value: Any) -> bool:
    # A stored False is an answer (core/crm_upsert._is_empty, the same rule).
    return value is None or value == "" or value == []


def _same_answer(stored: Any, given: Any, name: str) -> bool:
    """Whether the stored value already says what the applicant answered."""
    if name == "phoneNumber":
        return (e164_or_none(str(stored)) or stored) == given
    if isinstance(stored, list) or isinstance(given, list):
        return set(given or []) <= set(stored or [])

    def plain(v: Any) -> str:
        text = html.unescape(re.sub(r"<[^>]+>", " ", str(v)))
        return " ".join(text.split()).casefold()
    return plain(stored) == plain(given)


async def mentoring_plan(
    sub: VolunteerApplication, client: EspoApi, profile_id: str
) -> MentoringPlan:
    """Compare the application with the member's profile and Contact. Reads
    only: Submission Admin shows it before the press, delivery carries it out."""
    san = EnumSanitizer(client)
    profile = await client.get(MENTOR_PROFILE, profile_id, select=",".join(
        ["id", "name", P_TYPE, P_CONTACT_LINK, *_PROFILE_LABELS, *_PROFILE_TERMS]))
    plan = MentoringPlan(profile=profile)
    answers = {
        P_WHY: sub.why_volunteer,
        P_BIO: sub.work_experience,
        P_INDUSTRY_EXP: await san.multi(MENTOR_PROFILE, P_INDUSTRY_EXP, sub.industry_experience),
        P_AREA_OF_EXPERTISE: await san.multi(
            MENTOR_PROFILE, P_AREA_OF_EXPERTISE, sub.areas_of_expertise),
        P_LANGUAGES: await san.multi(MENTOR_PROFILE, P_LANGUAGES, sub.fluent_languages),
        P_HOW_HEARD: await san.enum(MENTOR_PROFILE, P_HOW_HEARD, sub.how_did_you_hear),
        P_FELONY: sub.felony_conviction,
    }
    added: set[str] = set()
    kept: list[str] = []

    def compare(stored: dict[str, Any], given: dict[str, Any], labels: dict[str, str],
                true_wins: tuple[str, ...] = ()) -> dict:
        fill = {}
        for name, label in labels.items():
            value = given.get(name)
            if _blank(value):
                continue
            if _blank(stored.get(name)):
                fill[name] = value
                added.add(label)
            elif name in true_wins and value is True and stored[name] is False:
                fill[name] = True
                plan.replaced_fields.append(name)
            elif not _same_answer(stored[name], value, name):
                kept.append(label)
        return fill

    plan.profile_fill = compare(profile, answers, _PROFILE_LABELS, _PROFILE_TRUE_WINS)
    if sub.resume is not None:
        plan.add_resume = _blank(profile.get(P_RESUME_ID))
        if not plan.add_resume:
            kept.append(_PROFILE_LABELS[P_RESUME_ID])
    plan.profile_fill.update({k: True for k in _PROFILE_TERMS if profile.get(k) is not True})

    plan.contact_payload = await _contact_payload(sub, client, san)
    contact = None
    if profile.get(P_CONTACT_LINK):
        # By the profile's own link, never by the email: an application sent
        # from the member's chapter address must not make a second Contact.
        contact = await client.find_one(CONTACT, "id", profile[P_CONTACT_LINK],
                                        select=",".join(["id", *_CONTACT_LABELS]))
    if contact is not None:
        plan.contact_id = contact["id"]
        compare(contact, plan.contact_payload, _CONTACT_LABELS)
    else:
        kept.extend(label for name, label in _CONTACT_LABELS.items()
                    if not _blank(plan.contact_payload.get(name)))

    left = [label for label in kept if label not in added]
    labels = {**_CONTACT_LABELS, **_PROFILE_LABELS}
    for name, values in san.dropped.items():
        if labels[name] not in added or isinstance(answers.get(name), list):
            left.append(f"{labels[name]}: {', '.join(map(str, values))} "
                        "(not one of the CRM's choices)")
    plan.not_added = [render_text(label) for label in dict.fromkeys(left)]
    return plan


async def _add_mentoring(sub: VolunteerApplication, client: EspoApi) -> dict[str, Any]:
    """Deliver the application onto the member's own profile (MR7).

    No profile and no Contact is created; ``mentorType`` and ``mentorStatus``
    are never written (D2: the reviewer changes the type). The profile update
    comes last, so a retry of a failed delivery finds the same empty fields and
    says the same answers were left out.
    """
    from mentoradmin import registration_store

    found = await _existing_mentor_profile(client, str(sub.email))
    if found is None:
        raise ProfileNotFound()
    store = registration_store.for_request(get_settings())
    if store is None:       # switched off since staff chose: held, as without it
        raise found
    plan = await mentoring_plan(sub, client, found.profile_id)
    if not is_member(plan.profile):     # the reviewer changed the type meanwhile
        raise found
    lead, lead_contact = await attrib.valid_lead(client, sub)
    if plan.contact_id:
        await find_create_or_fill(
            client, CONTACT, match_attr="id", match_value=plan.contact_id,
            create_payload=plan.contact_payload, fill_keys=_CONTACT_FILL_KEYS,
            true_wins=_TRUE_WINS, later_wins=_LATER_WINS)
    await store.save_application(found.profile_id, str(sub.add_mentoring_to_profile))
    # Ruling 48: nothing was created here, so only a lead the form named is Converted.
    attr = attrib.Attribution(prospect=lead, contact_id=lead_contact)
    if plan.contact_id:
        await attrib.record_lead(client, attr, source=campaign_cfg.SOURCE_VOLUNTEER,
                                 contact_id=plan.contact_id, values=attrib.lead_values(sub))
    fill = dict(plan.profile_fill)
    if plan.add_resume:
        fill[P_RESUME_ID] = await _upload_resume(sub, client)
    if fill:
        await client.update(MENTOR_PROFILE, found.profile_id, fill)
    # A count only: the labels would say which question a person's answers differ on.
    log.info("mentoring added to %s/%s; answers left out: %d", MENTOR_PROFILE,
             found.profile_id, len(plan.not_added))
    return {"contactId": plan.contact_id or "", "mentorProfileId": found.profile_id,
            "notAdded": plan.not_added, "replaced": plan.replaced, **attr.result()}


async def _note_member(client: EspoApi, held: MentorProfileConflict) -> None:
    """Say in the hold's reason that the existing profile is a Member's, so the
    receipt names *Add mentoring* (#130). Only while member registration is on;
    a failed read leaves the reason as it was, never the hold."""
    if not get_settings().member_registration:
        return
    try:
        profile = await client.get(MENTOR_PROFILE, held.profile_id, select=f"id,{P_TYPE}")
    except EspoError as exc:
        log.warning("type of the held profile %s not read: %s", held.profile_id, exc)
        return
    if is_member(profile):
        held.args = (f"{held} {HELD_MEMBER_NOTE}",)


async def submit_application(sub: VolunteerApplication, client: EspoApi) -> dict[str, str]:
    """Create/reuse the mentor Contact, then create the linked CMentorProfile.

    A resume, if provided, is uploaded as an Attachment and linked on the
    profile's ``resumeUpload`` file field (see ``_create_mentor_profile``).

    With ``VOLUNTEER_PROFILE_HOLD`` on, a sender who already has a mentor
    profile raises :class:`~core.crm_upsert.MentorProfileConflict` before any
    record is written. Submission Admin's *Make a second profile anyway*
    (``allow_second_mentor_profile``) lets a BMA-email match through, never a
    Contact match: the second profile would reuse that Contact and take its
    link from the first (Doug, 12-07-26, option B). *Add mentoring to the
    existing profile* (``add_mentoring_to_profile``, #130) makes no profile at
    all, whatever the hold's switch says: see :func:`_add_mentoring`.
    """
    if sub.add_mentoring_to_profile:
        return await _add_mentoring(sub, client)
    if get_settings().volunteer_profile_hold:
        held = await _existing_mentor_profile(
            client, str(sub.email), by_cbm_email=not sub.allow_second_mentor_profile)
        if held is not None:
            await _note_member(client, held)
            raise held
    san = EnumSanitizer(client)
    contact_id = await _find_or_create_mentor_contact(sub, client, san)
    profile_id = await _create_mentor_profile(sub, client, contact_id, san)
    # Ruling 48: a new Contact has a lead behind it, Converted at once, its Lead
    # Source this form; a lead the form named is Converted. The volunteer form
    # honours no campaign (prospect marketing § 5 names five public forms).
    lead, lead_contact = await attrib.valid_lead(client, sub)
    attr = attrib.Attribution(prospect=lead, contact_id=lead_contact)
    await attrib.record_lead(client, attr, source=campaign_cfg.SOURCE_VOLUNTEER,
                             contact_id=contact_id, values=attrib.lead_values(sub))
    return {"contactId": contact_id, "mentorProfileId": profile_id, **attr.result()}
