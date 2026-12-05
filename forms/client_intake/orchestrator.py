"""The four-record create-and-link sequence (Technical Design §3.3).

A submission yields, in dependency order:

  1. Account          — the client organization
  2. Contact          — the applicant (find-or-create by email), linked to Account
  3. CClientProfile   — the client-relationship hub, linked to Account + Contact
  4. CEngagement      — the mentoring request, linked to CClientProfile + Contact

INSTANCE MAPPING — reconciled against crm-test.clevelandbusinessmentors.org
(2026-05-28) by reading the deployed EspoCRM metadata:

  * The deployed model has a CClientProfile hub; CEngagement.engagementClient is
    a belongsTo CClientProfile (NOT Account). This differs from the original
    three-record assumption — see Requirements Specification §3.
  * Discriminators are multiEnums taking ["Client"]: Account.cCompanyType and
    Contact.cContactType. (The Account entity is presented as "Company" in the
    CRM; its type field is cCompanyType. The former cAccountType was removed
    from BOTH instances — verified 2026-07-28 — so writing it stored nothing.)
  * Link FKs: Contact.accountId (belongsTo Account); CClientProfile.clientcontactId
    (belongsTo Contact) + linkedCompanyId (hasOne Account); CEngagement
    .engagementClientId (belongsTo CClientProfile) + primaryEngagementContactId
    + clientOrganizationId (belongsTo Account — the company link the session
    tools display; engagements created before v0.38.1 lack it, the tools fall
    back through the client profile's linkedCompany).
    The applicant is additionally added to CEngagement.engagementContacts, a
    hasMany Contact link, via a relationship POST after the engagement create.
  * Engagement status field is `engagementStatus` (value "Submitted").

Field coverage (updated 2026-06-30, v0.13.0–0.21.0). Most of the fields that were
deferred under Requirements Specification §11.1 are now written to their intended
CRM field:
  - CClientProfile: year formed -> formationDate, number of employees ->
    numberOfEmployees
  - Contact: marketing consent -> cMarketingOptIn, how-did-you-hear ->
    cHowDidYouHear, meeting preference -> cMeetingPreference, notification
    preference -> cNotificationPreference, and the single consent checkbox ->
    cTermsOfUseAccepted + cPrivacyPolicyAccepted + cCodeOfConductAccepted
STILL not written (no target field yet): the Account industry subsector
(placeholder options only) and a Contact "applicant-since" timestamp. The form
collects these; they are simply not written until the fields land.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from campaigns import attribution as attrib
from campaigns import config as campaign_cfg
from campaigns.attribution import Attribution
from core import member_kinds
from core.crm_upsert import (
    COMPANY_SELECT, CompanyConflict, conflicting_website, fill_company_website,
    find_create_or_fill, merge_company_type, merge_contact_type,
)
from core.enum_filter import EnumSanitizer
from core.espo import EspoApi
from core.phone import e164_or_none

from .schemas import IntakeSubmission

log = logging.getLogger("cbm_intake.orchestrator")

# --- Entity names ---
ACCOUNT = "Account"
CONTACT = "Contact"
CLIENT_PROFILE = "CClientProfile"
ENGAGEMENT = "CEngagement"
MENTOR_PROFILE = "CMentorProfile"

# --- Attribute names (reconciled against the deployed instance) ---
A_COMPANY_TYPE = "cCompanyType"      # multiEnum on Account/Company — the type discriminator
A_BUSINESS_STAGE = "cBusinessStage"  # enum
A_INDUSTRY_SECTOR = "cIndustrySector"  # enum
C_CONTACT_TYPE = "cContactType"      # multiEnum on Contact
C_HOW_HEARD = "cHowDidYouHear"       # enum on Contact
C_MEETING_PREF = "cMeetingPreference"  # enum on Contact
C_NOTIFICATION_PREF = "cNotificationPreference"  # enum on Contact
C_MARKETING_OPT_IN = "cMarketingOptIn"     # bool on Contact
C_SMS_OPT_IN = "cSmsOptIn"                 # bool on Contact — texts (ruling 9), true-only
# The single consent checkbox ("...agree to the Code of Conduct, Terms of Use, and
# Privacy Policy") sets all three Contact bools.
C_TERMS_ACCEPTED = "cTermsOfUseAccepted"      # bool on Contact
C_PRIVACY_ACCEPTED = "cPrivacyPolicyAccepted"  # bool on Contact
C_CODE_OF_CONDUCT = "cCodeOfConductAccepted"   # bool on Contact
ENGAGEMENT_STATUS = "engagementStatus"

# Contact fields eligible for null-fill on a repeat submission (the match key
# emailAddress, the accountId FK, and the cContactType discriminator are excluded
# so they are never back-written over a curated record).
_CONTACT_FILL_KEYS = (
    "firstName", "lastName", "addressPostalCode", "phoneNumber",
    C_HOW_HEARD, C_MEETING_PREF, C_NOTIFICATION_PREF, C_MARKETING_OPT_IN, C_SMS_OPT_IN,
    C_TERMS_ACCEPTED, C_PRIVACY_ACCEPTED, C_CODE_OF_CONDUCT,
)
#: Consent and opt-in boxes: a tick sets True over a stored False, never the
#: reverse (Doug's ruling 10-22-26); an unticked box is simply not sent.
_TRUE_WINS = (C_MARKETING_OPT_IN, C_SMS_OPT_IN, C_TERMS_ACCEPTED,
              C_PRIVACY_ACCEPTED, C_CODE_OF_CONDUCT)

# --- Link names ---
ENGAGEMENT_CONTACTS = "engagementContacts"  # CEngagement hasMany Contact
PARTNER_PROFILE = "CPartnerProfile"
REFERRING_PARTNER_ID = "referringPartnerId"  # CEngagement belongsTo CPartnerProfile
# The engagement-notes line that records the attribution came from the link.
REFERRAL_NOTE = "Referred through {name}'s client intake link."

# --- System-set values (Requirements Specification §5.4) ---
CLIENT = "Client"
STATUS_SUBMITTED = "Submitted"


async def _find_or_create_account(
    sub: IntakeSubmission, client: EspoApi, san: EnumSanitizer,
    attr: Optional[Attribution] = None,
) -> str:
    """Find-or-create the client Account by name and return its id.

    A lead's CONVERTED company is used by id before any name match
    (prospect marketing § 5 step 3): the landing page already created the
    business the person named, so matching the name again could hand the
    client a same-named stranger's company. The promoted company is typed
    Prospect, and ``merge_company_type`` turns that into Client (§ 1.9).

    Reusing a same-named Account dedupes repeat submitters and avoids EspoCRM's
    duplicate-detection 409, which would otherwise fail the whole submission.
    Name matching is deliberately simple (exact, case-insensitive via the DB
    collation), aligning with EspoCRM's own name-based duplicate check; distinct
    businesses sharing a name collapse to one Account — acceptable for intake
    capture, split by admins downstream if ever needed.

    Pre-Startup submissions collect no business profile; the Account is created
    with a placeholder name (Account creation precedence ladder — OPEN, TD §7).
    """
    if sub.business_stage == "Pre-Startup":
        name = f"{sub.first_name} {sub.last_name} (Pre-Startup)"
    else:
        name = sub.business_name or f"{sub.first_name} {sub.last_name}"

    attr = attr or Attribution()
    website = sub.business_website if sub.business_stage != "Pre-Startup" else None
    promoted = await attrib.promoted_company(client, attr, select=COMPANY_SELECT)
    if promoted is not None:
        log.info("using converted Account %s from lead %s", promoted["id"],
                 (attr.prospect or {}).get("id"))
        await fill_company_website(client, promoted, website)
        await merge_company_type(client, promoted, CLIENT)   # Prospect -> Client
        return promoted["id"]

    existing = await client.find_one(ACCOUNT, "name", name, select=COMPANY_SELECT)
    if existing:
        log.info("matched existing Account %s for %r", existing["id"], name)
        # A pre-startup submission collects no website, so only a business
        # profile can conflict. Same name at a DIFFERENT web address is a
        # different company: hold for staff before anything is written —
        # here a wrong match would also hand the client another business's
        # client profile and engagement (company-website-hold-plan.md).
        stored = conflicting_website(existing, website)
        if stored:
            raise CompanyConflict(name, existing["id"], stored, website or "")
        await fill_company_website(client, existing, website)
        # A company CBM knows in another role gains this one (merge-only; a
        # company typed Prospect becomes a Client — the § 1.9 relabel).
        await merge_company_type(client, existing, CLIENT)
        return existing["id"]

    payload: dict = {
        "name": name,
        A_COMPANY_TYPE: [CLIENT],   # type discriminator — never sanitized
    }
    # This submission creates the company, so it carries the campaign (ruling 27).
    attrib.stamp_new(payload, attr)
    # User-supplied enums: drop a drifted value rather than 400 the create.
    business_stage = await san.enum(ACCOUNT, A_BUSINESS_STAGE, sub.business_stage)
    if business_stage:
        payload[A_BUSINESS_STAGE] = business_stage
    if sub.business_stage != "Pre-Startup":
        if sub.business_website:
            payload["website"] = sub.business_website
        if sub.industry_sector:
            industry = await san.enum(ACCOUNT, A_INDUSTRY_SECTOR, sub.industry_sector)
            if industry:
                payload[A_INDUSTRY_SECTOR] = industry
    created = await client.create(ACCOUNT, payload)
    return created["id"]


async def _find_or_create_contact(
    sub: IntakeSubmission, client: EspoApi, account_id: str, san: EnumSanitizer,
    attr: Optional[Attribution] = None,
) -> str:
    """Find-or-create the Contact by email (Technical Design §4.2).

    On a repeat email the matched Contact is reused and any *empty* field is
    backfilled — never overwriting curated data (see ``find_create_or_fill``).
    The one exception is the type: a matched Contact typed Prospect gains
    Client and loses Prospect (``merge_contact_type``, the § 1.9 relabel);
    any other stored type is kept and Client appended. A NEW contact carries
    the campaign it arrived through (ruling 27).
    """
    attr = attr or Attribution()
    payload = {
        "firstName": sub.first_name,
        "lastName": sub.last_name,
        "emailAddress": str(sub.email),
        "addressPostalCode": sub.zip_code,
        "accountId": account_id,
        C_CONTACT_TYPE: [CLIENT],
        C_MARKETING_OPT_IN: bool(sub.marketing_consent),
        C_TERMS_ACCEPTED: bool(sub.terms_accepted),
        C_PRIVACY_ACCEPTED: bool(sub.terms_accepted),
        C_CODE_OF_CONDUCT: bool(sub.terms_accepted),
    }
    if sub.sms_consent:
        # True-only: an unticked box never flips a prior opt-in (the EV-12 rule).
        payload[C_SMS_OPT_IN] = True
    phone = e164_or_none(sub.phone)  # omit an implausible phone rather than 400
    if phone:
        payload["phoneNumber"] = phone
    if sub.how_did_you_hear:
        how_heard = await san.enum(CONTACT, C_HOW_HEARD, sub.how_did_you_hear)
        if how_heard:
            payload[C_HOW_HEARD] = how_heard
    if sub.meeting_preference:
        meeting = await san.enum(CONTACT, C_MEETING_PREF, sub.meeting_preference)
        if meeting:
            payload[C_MEETING_PREF] = meeting
    if sub.notification_preference:
        notif = await san.enum(CONTACT, C_NOTIFICATION_PREF, sub.notification_preference)
        if notif:
            payload[C_NOTIFICATION_PREF] = notif
    attrib.stamp_new(payload, attr)

    async def _relabel(existing: dict) -> None:
        await merge_contact_type(client, existing, CLIENT)

    contact_id, action = await find_create_or_fill(
        client, CONTACT,
        match_attr="emailAddress", match_value=str(sub.email),
        create_payload=payload, fill_keys=_CONTACT_FILL_KEYS, true_wins=_TRUE_WINS,
        select_extra=(C_CONTACT_TYPE,), on_match=_relabel,
    )
    log.info("Contact %s (%s) for %s", contact_id, action, sub.email)
    return contact_id


async def _find_or_create_client_profile(
    sub: IntakeSubmission, client: EspoApi, account_id: str, contact_id: str
) -> str:
    """Find-or-create the CClientProfile hub linked to the Account and Contact.

    ONE client = one profile hub, so an existing profile for this Account is
    reused (and its empty fields backfilled) rather than duplicated. A second
    profile is not merely redundant: ``linkedCompany`` is a **hasOne** link, so
    creating one silently MOVES the Account (and contact) off the existing
    profile, orphaning it. That happened twice in production — 2026-07-17 and
    2026-07-27 — each time leaving a live engagement pointing at a hub with no
    company and no contact.

    Matching is by ``linkedCompanyId``: the Account is itself find-or-create by
    name, so it is the stable identity for "this client". A returning client
    correctly gets a NEW engagement on their EXISTING profile.
    """
    name = sub.business_name or f"{sub.first_name} {sub.last_name}"
    payload = {
        "name": name,
        "clientcontactId": contact_id,   # belongsTo Contact
        "linkedCompanyId": account_id,   # hasOne Account — see docstring
    }
    if sub.number_of_employees is not None:
        payload["numberOfEmployees"] = sub.number_of_employees
    if sub.year_formed is not None:
        # formationDate is a date; the form collects a year -> Jan 1 of that year.
        payload["formationDate"] = f"{sub.year_formed:04d}-01-01"
    profile_id, action = await find_create_or_fill(
        client, CLIENT_PROFILE,
        match_attr="linkedCompanyId", match_value=account_id,
        create_payload=payload,
        # Backfill only what an earlier submission may have left empty; never
        # rewrite the name or re-point the links of a curated profile.
        fill_keys=("numberOfEmployees", "formationDate", "clientcontactId"),
    )
    log.info("CClientProfile %s (%s) for Account %s", profile_id, action, account_id)
    return profile_id


async def _create_engagement(
    sub: IntakeSubmission, client: EspoApi, client_profile_id: str, contact_id: str,
    account_id: str, san: EnumSanitizer, attr: Optional[Attribution] = None,
) -> str:
    """Create the Engagement linked to the CClientProfile, Contact, and Account.

    Drops any drifted ``mentoringFocusAreas`` value and records everything dropped
    across the whole chain (Account + Engagement) on ``description`` for follow-up,
    so a stale enum option never blocks capturing the request + contact info.

    The campaign (prospect marketing § 5) rides the create as ``outreachCampaign``
    with its own notes line, and the referring partners are related AFTER the
    create (step 6a, ruling 30): ``referringPartners`` holds EVERY referring
    partner — the partner link's partner when one arrived, plus every partner
    the campaign names — while the single ``referringPartner`` stays the partner
    link's own claim and is never written by a campaign.
    """
    attr = attr or Attribution()
    focus_areas = await san.multi(ENGAGEMENT, "mentoringFocusAreas", sub.mentoring_focus_areas)
    payload = {
        "name": f"{sub.first_name} {sub.last_name} — Intake {datetime.now(timezone.utc):%Y-%m-%d}",
        ENGAGEMENT_STATUS: STATUS_SUBMITTED,
        "mentoringFocusAreas": focus_areas,
        "mentoringNeedsDescription": sub.mentoring_needs_description,
        "engagementClientId": client_profile_id,      # belongsTo CClientProfile
        "primaryEngagementContactId": contact_id,     # belongsTo Contact
        "clientOrganizationId": account_id,           # belongsTo Account — the
        # session tools' grid/Overview/Details read the company off this link
    }
    # The applicant's optional mentor request (2026-07-27). Verified against the
    # live roster before writing: the id arrives from a public form, and an
    # unknown/stale one would make EspoCRM reject the WHOLE engagement create
    # ("Can't relate with non-existing record"). A failed check drops the
    # request rather than the submission — the same never-block-on-an-optional-
    # field rule the enum sanitizer follows.
    requested = await _valid_requested_mentor(client, sub.requested_mentor_id)
    if requested:
        payload["requestedMentorId"] = requested

    # The referring partner, when the form was opened through a partner's
    # intake link (2026-10-12). Same validate-or-drop rule as the mentor
    # request: the id arrives from a public URL, and a stale one would 400 the
    # whole create. The notes line is deliberate — an app write and a staff
    # hand-edit of the same field are indistinguishable in the CRM history, so
    # this is the only record that the LINK made the attribution.
    notes: list[str] = []
    partner = await _valid_referring_partner(client, sub.referring_partner_id)
    if partner:
        payload[REFERRING_PARTNER_ID] = partner["id"]
        notes.append(REFERRAL_NOTE.format(name=partner.get("name") or partner["id"]))

    # The campaign and the partners it names (read before the create so the
    # notes line rides the same write; related after it).
    campaign_partners = await attrib.campaign_partners(client, attr)
    if attr.campaign:
        payload[attrib.CAMPAIGN_FK] = attr.campaign["id"]
        notes.append(attr.note())
        partners_line = attrib.partners_note(attr, campaign_partners)
        if partners_line:
            notes.append(partners_line)

    note = san.note()
    if note:
        notes.append(note)
    if notes:
        payload["description"] = "\n".join(notes)
    created = await client.create(ENGAGEMENT, payload)

    referring = ([partner["id"]] if partner else []) + [p["id"] for p in campaign_partners]
    related = await attrib.relate_referring_partners(client, created["id"], referring)
    if related:
        attr.written["referringPartnerIds"] = related
    # Each referring partner is associated with the company for good
    # (prds/partner-association-plan.md, decisions 1–2). Best-effort.
    if referring:
        try:
            from core.partner_links import on_intake
            await on_intake(client, partner_ids=referring, company_id=account_id, contact_id=contact_id,
                            engagement_id=created["id"])
        except Exception as exc:  # noqa: BLE001 — never fails the intake
            log.warning("intake partner associations not written: %s", exc)
    return created["id"]


async def _valid_referring_partner(client: EspoApi, partner_id: Optional[str]) -> Optional[dict]:
    """The partner record (id + name) if ``partner_id`` names a real
    CPartnerProfile, else None. Never raises: an optional attribution never
    blocks the submission."""
    if not partner_id:
        return None
    try:
        found = await client.get(PARTNER_PROFILE, partner_id, select="id,name")
    except Exception as exc:  # noqa: BLE001 — an optional attribution never blocks
        log.warning("referring partner %r not usable (%s) — dropped", partner_id, exc)
        return None
    return found if found and found.get("id") else None


async def _valid_requested_mentor(client: EspoApi, mentor_id: Optional[str]) -> Optional[str]:
    """Return ``mentor_id`` if it names a real CMentorProfile that is a
    mentor, else None. A member's id is dropped like an unknown one; the
    submission still goes through (core/member_kinds, #102)."""
    if not mentor_id:
        return None
    try:
        found = await client.get(MENTOR_PROFILE, mentor_id, select="id,mentorType")
    except Exception as exc:  # noqa: BLE001 — an optional request never blocks
        log.warning("requested mentor %r not usable (%s) — dropped", mentor_id, exc)
        return None
    if found and member_kinds.is_member(found):
        log.warning("requested mentor %r is a member, not a mentor — dropped", mentor_id)
        return None
    return found.get("id") if found else None


async def submit_intake(sub: IntakeSubmission, client: EspoApi) -> dict[str, str]:
    """Run the full Account -> Contact -> CClientProfile -> CEngagement sequence.

    Each id is captured as its step succeeds. On a later-step failure the caller
    routes to the failed-submission store (Technical Design §4.3); already-created
    records are valid canonical data and are not deleted.
    """
    san = EnumSanitizer(client)
    # The campaign id and the prospect id the form carried, validated or
    # dropped (prospect marketing § 5 step 1) — never a reason to lose the lead.
    attr = await attrib.resolve(client, sub, entity=ENGAGEMENT)
    account_id = await _find_or_create_account(sub, client, san, attr)
    contact_id = await _find_or_create_contact(sub, client, account_id, san, attr)
    client_profile_id = await _find_or_create_client_profile(
        sub, client, account_id, contact_id
    )
    engagement_id = await _create_engagement(
        sub, client, client_profile_id, contact_id, account_id, san, attr
    )
    # Also add the applicant to the Engagement Contacts (hasMany) link, alongside
    # the primaryEngagementContact set on the engagement itself.
    await client.relate(ENGAGEMENT, engagement_id, ENGAGEMENT_CONTACTS, contact_id)
    # The Ambassador Program (PRD § 4.4 item 5): a person an ambassador
    # referred carries Referred by on their Contact; the new engagement gains
    # it and the ambassador is told. Feature-detected and best-effort.
    from ambassador import referrals as amb_referrals
    from core.config import get_settings as _settings
    from core.resumable import run_step_once

    async def _credit() -> None:
        await amb_referrals.credit_engagement(
            client, _settings(), contact_id=contact_id, engagement_id=engagement_id,
            person=f"{sub.first_name} {sub.last_name}".strip())

    await run_step_once(client, "ambassador-credit", _credit)
    # Ruling 48: the lead the form named is Converted, or a new record gets a
    # lead behind it, Converted at once, its Lead Source this form.
    await attrib.record_lead(client, attr, source=campaign_cfg.SOURCE_MENTOR_REQUEST,
                             company_id=account_id, contact_id=contact_id, values=attrib.lead_values(sub))
    return {
        "accountId": account_id,
        "contactId": contact_id,
        "clientProfileId": client_profile_id,
        "engagementId": engagement_id,
        **attr.result(),
    }
