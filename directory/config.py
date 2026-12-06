"""Per-kind configuration for the Workspace Directory engine.

Each :class:`DirectoryConfig` describes ONE browsable directory (companies /
contacts / mentors). The engine (:mod:`directory.service`) and router are
otherwise identical across kinds — everything that differs is data here: which
EspoCRM entity it lists, whether records are edited inline (Contacts/Companies)
or by handing off to another tool (Mentors → My Mentor Profile), and which
fields are offered as grid filters.

Columns and the detail arrangement are NOT configured here — they are read LIVE
from the CRM's own list/detail layouts (``EspoClient.layout``), so the grids
match the CRM and stay in sync when someone edits a layout. See the plan in
``prds/workspace-directories-plan.md``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class DirectoryConfig:
    slug: str  # route segment under /directory/, e.g. "companies"
    title: str
    entity: str  # the EspoCRM entity listed
    search_attr: str = "name"  # attribute the top-center search box filters (contains)
    # When True, the top-center search box matches ANY stored text-ish field on
    # the entity (varchar/text/enum/multiEnum/email/phone/url), not just
    # ``search_attr`` — a free-text search across the whole record. Resolved from
    # live metadata (non-stored computed/foreign fields are excluded).
    search_all_fields: bool = False
    default_order: str = "name"
    # Inline edit (in the detail pop-up) is offered for records the user owns.
    # Mentors edit through My Mentor Profile instead (edit_handoff), so their
    # directory is inline-read-only.
    editable: bool = True
    # When set, the Edit button opens this tool (named-tab) instead of an inline
    # editor — used for Mentors (their own CMentorProfile is edited in
    # /mentorprofile/). Only offered on the user's OWN row.
    edit_handoff: Optional[str] = None
    # Field names offered as grid filters (top-left). Their kind (enum / multiEnum
    # / bool) and options are resolved live from CRM metadata; a field that turns
    # out not to be filterable is silently dropped.
    filters: tuple[str, ...] = field(default_factory=tuple)
    # Each filter is a drop-down list (Doug, 12-06-26, option A) whose first
    # entry shows every record; these pairs give that entry's words, e.g.
    # ("mentorType", "All types"). A filter not named here reads "All: <label>".
    filter_all_labels: tuple[tuple[str, str], ...] = field(default_factory=tuple)
    # A hasMany link to the record's contacts (e.g. Account -> "contacts"). When
    # set, the detail pop-up lists them (name/phone/email) at the bottom.
    contacts_link: Optional[str] = None
    # An enum/multiEnum field naming the record's TYPE (e.g. Account ->
    # "cCompanyType"). When set, detail panels titled "<Type> Profile" are shown
    # only when the record's type includes that type — so a Client company hides
    # the Partner Profile panel, etc. Non-"… Profile" panels are never filtered.
    type_field: Optional[str] = None
    # This kind's records open the full View Contact page (its own browser
    # tab: Overview + Communications) and its router carries the
    # contact-scoped comms endpoints (directory.comms_router).
    contact_page: bool = False
    # This kind's records open the full Company record page (Overview +
    # Analytics, no Communications — Communications lives on Contact). Shares
    # record.html with the View Contact page; the frontend hides the
    # Communications tab when contactPage is off.
    company_page: bool = False
    # The grid and its count leave members out (core/member_kinds, #102). No
    # grid sets it since Doug's 12-06-26 ruling: the Mentors grid lists members
    # too, under All types and Member.
    mentoring_only: bool = False
    # This kind's records open the rich, read-only MENTOR PROFILE page (its own
    # browser tab): a warm "get to know this colleague" view built from the
    # CMentorProfile + its linked Contact — NOT the CRM-layout pop-up and NOT
    # the external public-website look. Its router carries /profile/{id} +
    # /photo/{id}. Mentors only.
    mentor_page: bool = False
    # A belongsTo id attribute on this kind's rows naming the record's linked
    # Contact (e.g. CMentorProfile -> "contactRecordId"). When set, grid rows
    # carry it as ``contactId`` so a row can open the View Contact page for
    # its underlying contact.
    contact_ref_attr: Optional[str] = None


COMPANIES = DirectoryConfig(
    slug="companies",
    title="Companies",
    entity="Account",
    filters=("cCompanyType",),
    filter_all_labels=(("cCompanyType", "All company types"),),
    contacts_link="contacts",
    type_field="cCompanyType",
    company_page=True,
)

CONTACTS = DirectoryConfig(
    slug="contacts",
    title="Contacts",
    entity="Contact",
    filters=("cContactType",),
    filter_all_labels=(("cContactType", "All contact types"),),
    contact_page=True,
)

MENTORS = DirectoryConfig(
    slug="mentors",
    title="Mentors",
    entity="CMentorProfile",
    editable=False,
    edit_handoff="/mentorprofile/",
    search_all_fields=True,  # search the whole mentor record, not just the name
    filters=("mentorStatus", "mentorType", "industryExperience", "areaOfExpertise",
             "acceptingNewClients"),
    filter_all_labels=(
        ("mentorStatus", "All statuses"), ("mentorType", "All types"),
        ("industryExperience", "All industry experience"),
        ("areaOfExpertise", "All areas of expertise"),
        ("acceptingNewClients", "Accepting new clients or not"),
    ),
    contact_ref_attr="contactRecordId",
    mentor_page=True,
)

PARTNERS = DirectoryConfig(
    slug="partners",
    title="Partners",
    entity="CPartnerProfile",
    filters=("partnershipStatus", "partnershipType"),
    filter_all_labels=(("partnershipStatus", "All partnership statuses"),
                       ("partnershipType", "All partnership types")),
)

DIRECTORIES: dict[str, DirectoryConfig] = {
    d.slug: d for d in (COMPANIES, CONTACTS, MENTORS, PARTNERS)
}
