"""Designed View screens (UI-STANDARDS.md UI-25; the pilot of
prds/ui-standards-build-plan.md phase 5, behind UI_PILOT).

A View screen is designed, never generated from a list of fields. Each record
type's arrangement is declared here: the header's key facts, the groups in
reading order, and every field marked ALWAYS (shown even when empty, so a
member sees what has not been entered) or FILLED (shown only when it has a
value). A field of the CRM entity that is neither shown nor deliberately left
out is reported by ``scripts/check_view_fields.py``.

The Company (Account) arrangement is Claude's draft for Doug's final review
(prds/ui-standards-build-choices.md).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

ALWAYS = "always"   # shown even when empty, as "Not set"
FILLED = "filled"   # shown only when it has a value

# How a value is drawn. "text" is the default.
KINDS = ("text", "url", "phone", "email", "enum", "multi", "address", "longtext",
         "date", "datetime", "bool", "user", "count",
         # link: a related record's name, as a link when ``href`` is set;
         # flag: a yes/no shown only when it is yes; birthday: month and day;
         # agreements: the consent boxes summed up in one line.
         "link", "flag", "birthday", "agreements",
         # money: an amount with its currency.
         "money")


@dataclass(frozen=True)
class ViewField:
    name: str                 # the CRM attribute (an address uses its prefix, e.g. "billingAddress")
    label: str
    mark: str = FILLED        # ALWAYS or FILLED
    kind: str = "text"
    attention: Optional[str] = None   # words shown in amber when an ALWAYS field is empty
    href: Optional[str] = None        # a link kind's address, with {id} for the record's id
    new_tab: bool = False             # an engagement record opens in its own tab (UI-30)
    parts: tuple[tuple[str, str], ...] = ()   # agreements: (attribute, name) for each box


@dataclass(frozen=True)
class ViewGroup:
    title: str
    fields: tuple[ViewField, ...]
    long: bool = False        # a full-width section for long text
    # Shown only on a record of this kind: (multi-enum field, value), e.g. the
    # partner group only on a company typed Partner.
    only_if: Optional[tuple[str, str]] = None


@dataclass(frozen=True)
class ViewArrangement:
    entity: str
    status_field: Optional[str]          # drawn as the header's status chip
    facts: tuple[str, ...]               # field names shown in the header
    groups: tuple[ViewGroup, ...]
    # Fields of the entity deliberately left off the View screen, with why.
    left_out: tuple[tuple[str, str], ...] = field(default_factory=tuple)
    # The header's title is a person's whole name, built from these parts.
    person: bool = False
    # A Company sums up its people in a group of their own.
    people: bool = False
    # A header fact's label, when the attribute is not a field (a link's name).
    fact_labels: tuple[tuple[str, str], ...] = field(default_factory=tuple)
    # The screen shows a contact's emails, phones, postal addresses and
    # companies from the engine (#136, core/contact_detail_lists.py): the
    # primary values, the other current ones beneath them with their labels,
    # and the ended ones under History.
    details: bool = False

    def fields(self) -> list[ViewField]:
        return [f for g in self.groups for f in g.fields]

    def names(self) -> set[str]:
        out = {f.name for f in self.fields()}
        for f in self.fields():
            out.update(a for a, _ in f.parts)
        return out


# The bookkeeping group, last and muted, on every View screen (UI-25).
BOOKKEEPING = ViewGroup("Record", (
    ViewField("createdAt", "Created", ALWAYS, "datetime"),
    ViewField("createdBy", "Created by", ALWAYS, "user"),
    ViewField("modifiedAt", "Last changed", ALWAYS, "datetime"),
    ViewField("modifiedBy", "Changed by", ALWAYS, "user"),
))

COMPANY_VIEW = ViewArrangement(
    entity="Account",
    people=True,
    status_field="cClientStatus",
    facts=("cCompanyType", "cIndustrySector", "cBusinessStage"),
    groups=(
        ViewGroup("How to reach them", (
            ViewField("phoneNumber", "Phone", ALWAYS, "phone", attention="Missing: phone number"),
            ViewField("emailAddress", "Email", FILLED, "email"),
            ViewField("website", "Website", ALWAYS, "url"),
            ViewField("billingAddress", "Address", ALWAYS, "address"),
            ViewField("cPrimaryContact", "Primary contact", FILLED, "link", href="/directory/contacts/record/{id}"),
            ViewField("cLinkedInPage", "LinkedIn page", FILLED, "url"),
        )),
        # Doug approved the rest of the Account fields 12-11-26.
        ViewGroup("Online", (
            ViewField("cFacebookLink", "Facebook", FILLED, "url"),
            ViewField("cInstagramLink", "Instagram", FILLED, "url"),
            ViewField("cTwitterLink", "X (Twitter)", FILLED, "url"),
            ViewField("cTikTokLink", "TikTok", FILLED, "url"),
            ViewField("cYoutubeLink", "YouTube", FILLED, "url"),
        )),
        ViewGroup("The company", (
            ViewField("cCompanyType", "Company type", ALWAYS, "multi", attention="Missing: company type"),
            ViewField("cClientStatus", "Client status", FILLED, "enum"),
            ViewField("cIndustrySector", "Industry sector", ALWAYS, "enum"),
            ViewField("cBusinessStage", "Business stage", FILLED, "enum"),
            ViewField("industry", "Industry", FILLED, "enum"),
            ViewField("cOrganizationType", "Organization type", FILLED, "enum"),
            ViewField("cParentAccount", "Parent company", FILLED, "link", href="/directory/companies/record/{id}"),
            ViewField("cTargetPopulation", "Target population", FILLED, "longtext"),
            ViewField("assignedUser", "Managed by", FILLED, "user"),
        )),
        # Each role's group shows only on a company of that type, so its
        # Always fields never appear on a company in another role.
        ViewGroup("As a client", (
            ViewField("cClientProfile", "Client profile", FILLED, "link"),
            ViewField("cApplicantSinceTimestamp", "Applicant since", FILLED, "date"),
            ViewField("cClientNotes", "Client notes", FILLED, "longtext"),
        ), only_if=("cCompanyType", "Client")),
        ViewGroup("As a partner", (
            ViewField("cPartnerOrganizationType", "Partner organization type", FILLED, "enum"),
            ViewField("cAssignedLiaison", "Liaison", FILLED, "link", href="/directory/contacts/record/{id}"),
            ViewField("cPublicAnnouncementAllowed", "Public announcements allowed", ALWAYS, "bool"),
            ViewField("cPartnerNotes", "Partner notes", FILLED, "longtext"),
        ), only_if=("cCompanyType", "Partner")),
        ViewGroup("As a funder", (
            ViewField("cSponsorshipLevel", "Sponsorship level", FILLED, "enum"),
            ViewField("cSponsorshipStartDate", "Sponsorship start date", FILLED, "date"),
            ViewField("cSponsorshipRenewalDate", "Renewal date", FILLED, "date"),
            ViewField("cAnnualPledgeAmount", "Annual pledge", FILLED, "money"),
            ViewField("cSponsorNotes", "Funder notes", FILLED, "longtext"),
        ), only_if=("cCompanyType", "Sponsor")),
        ViewGroup("Marketing", (
            ViewField("cFunnelStage", "Funnel stage", FILLED, "enum"),
            ViewField("cEntryStage", "Entry stage", FILLED, "enum"),
            ViewField("cOutreachCampaign", "Outreach campaign", FILLED, "link"),
            ViewField("campaign", "Campaign", FILLED, "link"),
        )),
        ViewGroup("About the company", (
            ViewField("description", "Notes", FILLED, "longtext"),
        ), long=True),
        BOOKKEEPING,
    ),
    left_out=(
        ("name", "the header's title"),
        ("shippingAddress", "the company's mailing address is the billing address"),
        ("type", "replaced by Company type (cCompanyType)"),
        ("sicCode", "not used by the chapter"),
        ("teams", "access, not information for the reader"),
        ("assignedUsers", "access, not information for the reader"),
        ("cIndustrySubsector", "its only choice on the CRM is the placeholder Option 1"),
        ("isLocked", "the CRM's own record lock"),
        ("originalLead", "CRM bookkeeping"), ("targetList", "CRM bookkeeping"),
        ("targetListIsOptedOut", "CRM bookkeeping"),
        ("contactRole", "computed by the CRM"), ("contactIsInactive", "computed by the CRM"),
    ),
)

# The Contact record, approved by Doug 12-11-26 (UI-25; compact facts, UI-24's
# Overview exception).
PERSON_NAME_PARTS = ("salutationName", "firstName", "middleName", "lastName", "cSuffix", "cPreferredName")

CONTACT_VIEW = ViewArrangement(
    entity="Contact",
    status_field="cFunnelStage",
    facts=("cContactType", "cPrimaryCompanyName", "title"),
    fact_labels=(("cPrimaryCompanyName", "Company"),),
    person=True,
    details=True,
    groups=(
        ViewGroup("How to reach them", (
            ViewField("emailAddress", "Email", ALWAYS, "email", attention="Missing: email"),
            ViewField("phoneNumber", "Phone", ALWAYS, "phone"),
            ViewField("cPreferredContactMethod", "Preferred contact method", FILLED, "enum"),
            ViewField("address", "Address", FILLED, "address"),
            ViewField("cLinkedInProfile", "LinkedIn", FILLED, "url"),
            ViewField("cMeetingPreference", "Meeting preference", FILLED, "enum"),
            ViewField("cNotificationPreference", "Notification preference", FILLED, "enum"),
            ViewField("doNotCall", "Do not call", FILLED, "flag"),
        )),
        ViewGroup("At the chapter", (
            ViewField("cContactType", "Contact type", ALWAYS, "multi", attention="Missing: contact type"),
            ViewField("cPrimaryCompany", "Company", ALWAYS, "link", href="/directory/companies/record/{id}"),
            ViewField("title", "Role at the company", FILLED),
            ViewField("cAssignedUser", "Looked after by", FILLED, "user"),
            ViewField("cMentorProfile", "Mentor profile", FILLED, "link", href="/directory/mentors/record/{id}"),
            ViewField("cPartnerProfile", "Partner profile", FILLED, "link", href="/partnersessions/record/{id}", new_tab=True),
            ViewField("cSponsorProfile", "Funder profile", FILLED, "link", href="/sponsorsessions/record/{id}", new_tab=True),
            ViewField("cClientContact", "Client", FILLED, "link"),
            ViewField("cReferredBy", "Referred by", FILLED, "link", href="/directory/mentors/record/{id}"),
            ViewField("cHowDidYouHear", "How they heard of us", FILLED, "enum"),
            ViewField("cEmploymentStatus", "Employment status", FILLED, "enum"),
        )),
        ViewGroup("Marketing", (
            ViewField("cFunnelStage", "Funnel stage", FILLED, "enum"),
            ViewField("cEntryStage", "Entry stage", FILLED, "enum"),
            ViewField("cLeadCode", "Lead code", FILLED),
            ViewField("cOutreachCampaign", "Outreach campaign", FILLED, "link"),
            ViewField("campaign", "Campaign", FILLED, "link"),
            ViewField("cMarketingOptIn", "Marketing opt-in", ALWAYS, "bool"),
            ViewField("cSmsOptIn", "SMS opt-in", ALWAYS, "bool"),
        )),
        ViewGroup("Agreements", (
            ViewField("agreements", "Agreements", ALWAYS, "agreements", parts=(
                ("cTermsOfUseAccepted", "Terms of use"),
                ("cPrivacyPolicyAccepted", "Privacy policy"),
                ("cCodeOfConductAccepted", "Code of conduct"),
            )),
        )),
        ViewGroup("Personal", (
            ViewField("cBirthday", "Birthday", FILLED, "birthday"),
            ViewField("cSpouseName", "Spouse", FILLED),
            ViewField("cPersonalProfile", "Personal profile", FILLED, "longtext"),
        ), long=True),
        ViewGroup("Notes", (
            ViewField("description", "Notes", FILLED, "longtext"),
        ), long=True),
        BOOKKEEPING,
    ),
    left_out=(
        ("name", "the header's title, built from the name parts"),
        ("salutationName", "part of the header's name"),
        ("firstName", "part of the header's name"),
        ("middleName", "part of the header's name"),
        ("lastName", "part of the header's name"),
        ("cSuffix", "part of the header's name"),
        ("cPreferredName", "shown as \"goes by\" in the header"),
        ("addressStreet", "part of Address"), ("addressCity", "part of Address"),
        ("addressState", "part of Address"), ("addressPostalCode", "part of Address"),
        ("addressCountry", "part of Address"), ("addressMap", "computed by the CRM"),
        ("account", "Company shows it: the primary current company of the contact's details, "
                    "where they are kept (cPrimaryCompany elsewhere)"),
        ("accounts", "the contact's companies, shown from the contact's details where they are kept"),
        ("accountType", "a mirror of the CRM's own Account link"),
        ("accountAnyId", "computed by the CRM"), ("accountIsInactive", "computed by the CRM"),
        ("accountRole", "Role at the company (title) shows it"),
        ("cPartnerProfiles", "related records, not a field"),
        ("originalLead", "CRM bookkeeping"), ("targetList", "CRM bookkeeping"),
        ("targetListIsOptedOut", "CRM bookkeeping"),
        ("acceptanceStatus", "computed by the CRM"), ("acceptanceStatusCalls", "computed by the CRM"),
        ("acceptanceStatusMeetings", "computed by the CRM"), ("opportunityRole", "computed by the CRM"),
        ("originalEmail", "computed by the CRM"), ("hasPortalUser", "computed by the CRM"),
        ("portalUser", "computed by the CRM"),
        ("teams", "access, not information for the reader"),
        ("assignedUsers", "access, not information for the reader"),
    ),
)

# One entry of a contact's details (the Contact Detail record type, #136), as
# the lists show it on every screen: the shared page script
# frontend/shared/contact-details.js for editing, core/contact_detail_lists.
# view_parts for reading. It has no page of its own and is not in VIEWS; it is
# declared here so scripts/check_view_fields.py notices a field added to the
# record type that no list shows.
CONTACT_DETAIL_VIEW = ViewArrangement(
    entity="CContactDetail",
    status_field=None,
    facts=(),
    groups=(
        ViewGroup("An entry", (
            ViewField("kind", "Which list it is in", ALWAYS, "enum"),
            ViewField("value", "Email address or phone number", ALWAYS),
            ViewField("postalAddress", "Postal address", ALWAYS, "address"),
            ViewField("company", "Company", ALWAYS, "link"),
            ViewField("title", "Job title", FILLED),
            ViewField("label", "Label", FILLED),
            ViewField("isPrimary", "Primary", FILLED, "flag"),
            ViewField("startDate", "Started", ALWAYS, "date"),
            ViewField("endDate", "Ended", FILLED, "date"),
            ViewField("note", "Note", FILLED),
        )),
    ),
    left_out=(
        ("name", "a readable name for the CRM's own screens; the lists show the value"),
        ("description", "the CRM's own text box on every record type; an entry's note is Note"),
        ("contact", "the contact whose lists these are"),
        ("partnerProfile", "a record's contacts, shown on the record's Contacts tab"),
        ("sponsorProfile", "a record's contacts, shown on the record's Contacts tab"),
        ("engagement", "a record's contacts, shown on the record's Contacts tab"),
        ("createdAt", "bookkeeping; the entry's own dates are Started and Ended"),
        ("modifiedAt", "bookkeeping"), ("createdBy", "bookkeeping"), ("modifiedBy", "bookkeeping"),
        ("assignedUser", "access, not information for the reader"),
        ("teams", "access, not information for the reader"),
    ),
)

VIEWS: dict[str, ViewArrangement] = {"companies": COMPANY_VIEW, "contacts": CONTACT_VIEW}
