"""Member application -> Contact (Member) + a linked CMentorProfile typed Member.

Decision D5 of ``prds/130-member-registration-plan.md``:

* A new Contact is typed ``Member``. A known email reuses its Contact: empty
  fields are filled, the three consent boxes are true-wins (Doug's ruling
  10-22-26), and ``Member`` is appended through ``merge_contact_type``, which
  removes ``Prospect`` (fact F21) and nothing else.
* One mentor profile: ``mentorType`` ``Member``, ``mentorStatus``
  ``Candidate``, ``termsAccepted``, ``mentorCodeAccepted`` and
  ``ethicsAgreementAccepted`` true, and ``mentoringWhyInterested`` holding
  the help answer as its first line, then the person's own words (MR9). The
  form's Code of Conduct is the mentor code of ethics, for every member
  (ruling TS3 of topic 177, which changes MR3).
* The Contact's date of acceptance, where the CRM has the field (TS4).
* The optional "How did you hear" goes to ``howDidYouHearAboutCBM`` and
  ``Contact.cHowDidYouHear``, each through the enum sanitizer.
* A lead is recorded Converted, its Lead Source ``Member application``
  (ruling 48).

A person whose email already has a mentor profile is held before any write,
by the volunteer form's check and under its switch, ``VOLUNTEER_PROFILE_HOLD``
(D4). Submission Admin offers only Discard for it.
"""

from __future__ import annotations

import html
import logging

from campaigns import attribution as attrib
from campaigns import config as campaign_cfg
from core import terms
from core.config import get_settings
from core.crm_upsert import (
    MentorProfileConflict,
    existing_mentor_profile,
    find_create_or_fill,
    merge_contact_type,
)
from core.enum_filter import EnumSanitizer
from core.espo import EspoApi
from core.phone import e164_or_none

from .schemas import MemberApplication

log = logging.getLogger("cbm_intake.member")

CONTACT = "Contact"
MENTOR_PROFILE = "CMentorProfile"

# --- Contact attributes (the volunteer form's names) ---
C_CONTACT_TYPE = "cContactType"
C_PREFERRED_NAME = "cPreferredName"
C_CONTACT_METHOD = "cPreferredContactMethod"
C_HOW_HEARD = "cHowDidYouHear"
C_TERMS_ACCEPTED = "cTermsOfUseAccepted"
C_PRIVACY_ACCEPTED = "cPrivacyPolicyAccepted"
C_CODE_OF_CONDUCT = "cCodeOfConductAccepted"
C_SMS_OPT_IN = "cSmsOptIn"

# Null-fill on a known email: never the match key, never the type (the type
# changes only through merge_contact_type).
_CONTACT_FILL_KEYS = (
    C_SMS_OPT_IN,
    "firstName", "lastName", "middleName", C_PREFERRED_NAME, "addressStreet",
    "addressPostalCode", "phoneNumber", C_CONTACT_METHOD, C_HOW_HEARD,
    C_TERMS_ACCEPTED, C_PRIVACY_ACCEPTED, C_CODE_OF_CONDUCT,
)
#: Consent and opt-in boxes: a tick sets True over a stored False, never the
#: reverse; an unticked box is not sent.
_TRUE_WINS = (C_SMS_OPT_IN, C_TERMS_ACCEPTED, C_PRIVACY_ACCEPTED, C_CODE_OF_CONDUCT)
#: The date of acceptance: a later one replaces an earlier one (TS4, #177).
_LATER_WINS = (terms.FIELD,)

# --- CMentorProfile attributes ---
P_CONTACT_LINK = "contactRecordId"
P_STATUS = "mentorStatus"
P_TYPE = "mentorType"
P_WHY = "mentoringWhyInterested"      # wysiwyg: the MR9 text
P_HOW_HEARD = "howDidYouHearAboutCBM"
P_TERMS = "termsAccepted"
P_MENTOR_CODE = "mentorCodeAccepted"
P_ETHICS = "ethicsAgreementAccepted"
P_DESCRIPTION = "description"         # a note of any value the CRM refused

CONTACT_TYPE_MEMBER = "Member"
MENTOR_TYPE_MEMBER = "Member"
MENTOR_STATUS_NEW = "Candidate"

#: D4's words, shown in Submission Admin on a held member registration.
HELD_ADVICE = ("This person already has a member record. "
               "Give them a team in Mentor Administration instead.")

#: MR9: the first line of the "Tell us about yourself" text.
HELP_PREFIX = "Would like to help with: "


class MemberProfileConflict(MentorProfileConflict):
    """A member registration from a person who already has a mentor profile
    (D4). Held as ``held_mentor``, like the volunteer form's; its text names
    the profile (``CMentorProfile/<id>``, which Submission Admin links) and
    ends with D4's advice. Nobody registers twice: a mentor who takes on a
    staff job is given the team in Mentor Administration."""

    def __init__(self, found: MentorProfileConflict) -> None:
        super().__init__(found.profile_id, found.profile_name, found.profile_status,
                         found.matched_by, by_contact=found.by_contact)
        status = f" ({found.profile_status})" if found.profile_status else ""
        self.args = (
            f"This person already has a member record: {found.profile_name or 'unnamed'}"
            f"{status}, CMentorProfile/{found.profile_id}. Matched by {found.matched_by}. "
            "Give them a team in Mentor Administration instead.",
        )


def about_text(help_with: str, about_yourself: str) -> str:
    """The MR9 text for ``mentoringWhyInterested``, a rich text field:
    "Would like to help with: <answer>", a blank line, then the person's own
    words. Written as two paragraphs, the rich text form of a blank line; the
    visitor's text is escaped and its line breaks kept."""
    first = html.escape(HELP_PREFIX + help_with.strip())
    words = "<br>".join(html.escape(line) for line in about_yourself.strip().splitlines())
    return f"<p>{first}</p><p>{words}</p>"


async def _find_or_create_member_contact(
    sub: MemberApplication, client: EspoApi, san: EnumSanitizer
) -> str:
    """Find-or-create the person's Contact by email and return its id."""
    payload: dict = {
        "firstName": sub.first_name,
        "lastName": sub.last_name,
        "emailAddress": str(sub.email),
        "addressPostalCode": sub.zip_code,
        C_CONTACT_TYPE: [CONTACT_TYPE_MEMBER],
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
    if sub.contact_preference:
        method = await san.enum(CONTACT, C_CONTACT_METHOD, sub.contact_preference)
        if method:
            payload[C_CONTACT_METHOD] = method
    if sub.how_did_you_hear:
        how_heard = await san.enum(CONTACT, C_HOW_HEARD, sub.how_did_you_hear)
        if how_heard:
            payload[C_HOW_HEARD] = how_heard
    if sub.sms_consent:
        payload[C_SMS_OPT_IN] = True
    payload.update(await terms.submission_date(client, get_settings(), sub))

    async def _relabel(existing: dict) -> None:
        await merge_contact_type(client, existing, CONTACT_TYPE_MEMBER)

    contact_id, action = await find_create_or_fill(
        client, CONTACT,
        match_attr="emailAddress", match_value=str(sub.email),
        create_payload=payload, fill_keys=_CONTACT_FILL_KEYS, true_wins=_TRUE_WINS,
        later_wins=_LATER_WINS,
        select_extra=(C_CONTACT_TYPE,), on_match=_relabel,
    )
    log.info("Contact %s (%s) for a member registration", contact_id, action)
    return contact_id


async def _create_member_profile(
    sub: MemberApplication, client: EspoApi, contact_id: str, san: EnumSanitizer
) -> str:
    """Create the one mentor profile, typed Member, status Candidate."""
    payload: dict = {
        "name": f"{sub.first_name} {sub.last_name}",
        P_CONTACT_LINK: contact_id,
        P_STATUS: MENTOR_STATUS_NEW,
        P_TYPE: MENTOR_TYPE_MEMBER,
        P_WHY: about_text(sub.help_with, sub.about_yourself),
        P_TERMS: bool(sub.terms_accepted),
        P_MENTOR_CODE: bool(sub.terms_accepted),
        P_ETHICS: bool(sub.terms_accepted),
    }
    if sub.how_did_you_hear:
        how_heard = await san.enum(MENTOR_PROFILE, P_HOW_HEARD, sub.how_did_you_hear)
        if how_heard:
            payload[P_HOW_HEARD] = how_heard
    note = san.note()
    if note:
        payload[P_DESCRIPTION] = note
    created = await client.create(MENTOR_PROFILE, payload)
    return created["id"]


async def submit_member_application(sub: MemberApplication, client: EspoApi) -> dict[str, str]:
    """Hold a person who already has a profile (D4), else make or reuse the
    Contact, make the Member profile and record the lead (D5)."""
    if get_settings().volunteer_profile_hold:
        found = await existing_mentor_profile(client, str(sub.email))
        if found is not None:
            raise MemberProfileConflict(found)
    san = EnumSanitizer(client)
    contact_id = await _find_or_create_member_contact(sub, client, san)
    profile_id = await _create_member_profile(sub, client, contact_id, san)
    # Ruling 48: a new Contact has a lead behind it, Converted at once, its
    # Lead Source this form; a lead the form named is Converted. Like the
    # volunteer form, the member form honours no campaign. Best-effort: a CRM
    # without the Member application source refuses the lead, which is logged
    # and reported (leadWarning), never the registration.
    lead, lead_contact = await attrib.valid_lead(client, sub)
    attr = attrib.Attribution(prospect=lead, contact_id=lead_contact)
    await attrib.record_lead(client, attr, source=campaign_cfg.SOURCE_MEMBER,
                             contact_id=contact_id, values=attrib.lead_values(sub))
    return {"contactId": contact_id, "mentorProfileId": profile_id, **attr.result()}
