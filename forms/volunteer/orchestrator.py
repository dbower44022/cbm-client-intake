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

import logging
from typing import Optional

from campaigns import attribution as attrib
from campaigns import config as campaign_cfg
from core.branding import abbr
from core.config import get_settings
from core.crm_upsert import MentorProfileConflict, find_create_or_fill
from core.enum_filter import EnumSanitizer
from core.espo import EspoApi, EspoError, EspoTransportError
from core.phone import e164_or_none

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


async def _find_or_create_mentor_contact(
    sub: VolunteerApplication, client: EspoApi, san: EnumSanitizer
) -> str:
    """Find-or-create the mentor's Contact by email and return its id.

    On a repeat email the matched Contact is reused and any *empty* field is
    backfilled — never overwriting curated data (see ``find_create_or_fill``).
    """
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
    contact_id, action = await find_create_or_fill(
        client, CONTACT,
        match_attr="emailAddress", match_value=str(sub.email),
        create_payload=payload, fill_keys=_CONTACT_FILL_KEYS, true_wins=_TRUE_WINS,
    )
    log.info("Contact %s (%s) for %s", contact_id, action, sub.email)
    return contact_id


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
        # Upload the file as an Attachment bound to CMentorProfile.resumeUpload,
        # then set its id so it links when the profile is created.
        attachment_id = await client.upload_attachment(
            filename=sub.resume.filename,
            content_type=sub.resume.content_type,
            data_base64=sub.resume.data_base64,
            related_type=MENTOR_PROFILE,
            field=RESUME_FIELD,
        )
        payload[P_RESUME_ID] = attachment_id

    created = await client.create(MENTOR_PROFILE, payload)
    return created["id"]


_PROFILE_SELECT = "id,name,mentorStatus"


async def _existing_mentor_profile(
    client: EspoApi, email: str, *, by_cbm_email: bool = True,
) -> Optional[MentorProfileConflict]:
    """The mentor profile this sender already has, as the hold to raise, or None.

    Two questions (Doug, 12-05-26): does the Contact with this email already
    link a mentor profile, and is any profile's CBM email this address? A
    lookup the CRM refuses (a grant, a field it lacks) is logged and answers
    None — the application is delivered as before rather than lost. A CRM
    that cannot be reached raises, so the delivery is retried.

    ``by_cbm_email=False`` asks only the first question: Submission Admin's
    *Make a second profile anyway* answers the second, never the first.
    """
    try:
        contact = await client.find_one(CONTACT, "emailAddress", email, select="id")
        if contact:
            prof = await client.find_one(MENTOR_PROFILE, P_CONTACT_LINK, contact["id"],
                                         select=_PROFILE_SELECT)
            if prof:
                return MentorProfileConflict(
                    prof["id"], prof.get("name") or "", prof.get("mentorStatus") or "",
                    f"the contact with the email {email}", by_contact=True)
        if not by_cbm_email:
            return None
        prof = await client.find_one(MENTOR_PROFILE, P_CBM_EMAIL, email, select=_PROFILE_SELECT)
        if prof:
            return MentorProfileConflict(
                prof["id"], prof.get("name") or "", prof.get("mentorStatus") or "",
                f"its {abbr()} email, {email}")
    except EspoTransportError:
        raise
    except EspoError as exc:
        log.warning("volunteer profile check skipped for %s: %s", email, exc)
    return None


async def submit_application(sub: VolunteerApplication, client: EspoApi) -> dict[str, str]:
    """Create/reuse the mentor Contact, then create the linked CMentorProfile.

    A resume, if provided, is uploaded as an Attachment and linked on the
    profile's ``resumeUpload`` file field (see ``_create_mentor_profile``).

    With ``VOLUNTEER_PROFILE_HOLD`` on, a sender who already has a mentor
    profile raises :class:`~core.crm_upsert.MentorProfileConflict` before any
    record is written. Submission Admin's *Make a second profile anyway*
    (``allow_second_mentor_profile``) lets a BMA-email match through, never a
    Contact match: the second profile would reuse that Contact and take its
    link from the first (Doug, 12-07-26, option B).
    """
    if get_settings().volunteer_profile_hold:
        held = await _existing_mentor_profile(
            client, str(sub.email), by_cbm_email=not sub.allow_second_mentor_profile)
        if held is not None:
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
