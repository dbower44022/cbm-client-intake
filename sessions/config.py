"""Per-domain configuration for the Session Management engine.

Each :class:`DomainConfig` describes ONE domain (mentor / partner / sponsor).
The engine (:mod:`sessions.service`) and router are otherwise identical across
domains — everything that differs is data here: which parent entity the user
owns, how "records I own" is resolved (a reverse link on the user's
``CMentorProfile``), which ``CSession`` link points back to the parent, and how
the list grid + parent detail summary are laid out.

Field/link names verified live against the production CRM (2026-07-08); see
CLAUDE.md and the plan. ``CSession`` is a single shared entity related to all
three parents; the ``sessionType`` discriminator + the parent link distinguish
the domains.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

# --- Entity names ---
SESSION = "CSession"
CONTACT = "Contact"
MENTOR_PROFILE = "CMentorProfile"
ENGAGEMENT = "CEngagement"
PARTNER_PROFILE = "CPartnerProfile"
SPONSOR_PROFILE = "CSponsorProfile"


@dataclass(frozen=True)
class Column:
    """A grid column / detail row: ``key`` in the API row, ``label`` for the UI,
    ``attr`` read from the raw EspoCRM record. ``type`` tells the grid how to
    render the cell: ``text`` (default), ``date`` (YYYY-MM-DD), or ``datetime``
    (friendly "Mon, Aug 4 — 3:30 PM" with abbreviated weekday)."""

    key: str
    label: str
    attr: str
    type: str = "text"


@dataclass(frozen=True)
class OverviewItem:
    """One fact on the Overview tab.

    ``attr`` is read (display value) from the parent record; ``type`` tells the
    frontend how to render it (badge / chips / date / currency / rich-text block).
    A linkable value (contact / company / client) sets ``link_entity`` +
    ``id_attr`` so the UI can open the pop-up detail panel for that record.
    ``block=True`` renders the item full-width below the fact grid (used for the
    long rich-text items — the mentoring need, partner notes, sponsor message).
    """

    label: str
    attr: str
    type: str = "text"  # text|badge|date|datetime|int|currency|multiEnum|html|longtext
    link_entity: Optional[str] = None  # peek target entity when this value is a link
    id_attr: Optional[str] = None  # attr on the parent holding the linked record id
    block: bool = False
    # An "organization" link that aggregates several 1:1 records (the company
    # Account + its profile) into ONE pop-up. Each pair is (entity, id_attr on the
    # parent — use "id" for the parent record itself). When set, this item is a
    # single link labelled with the company name; the peek merges every record.
    aggregate: tuple[tuple[str, str], ...] = ()
    name_fallback_attr: Optional[str] = None  # display name when ``attr`` is empty
    # Render this fact even when the value is empty (shown as "—"). For slots
    # that must stay discoverable — e.g. Referring partner, which otherwise
    # vanished on unlinked engagements and read as a missing feature (Doug's
    # 2026-07-22 report).
    always: bool = False
    # Which fact group on the Overview rail this belongs to (the frontend renders
    # one card per section, in first-seen order): "key" (identity) / "activity"
    # (session stats & tags). ``block`` items ignore this — they stack at the bottom.
    section: str = "key"


@dataclass(frozen=True)
class CreateSpec:
    """Quick-add: create a whole new partner / funder from the grid.

    The three-record create the public intake forms already run (Account →
    Contact → profile), driven from a staff screen instead of a wizard. Setting
    ``DomainConfig.create_spec`` enables BOTH the toolbar button and the
    ``/createfields`` + ``POST /records`` endpoints (the ``contributions_link``
    gating precedent), so a domain that doesn't own the feature never registers
    its routes. The runtime flag ``RECORD_QUICK_ADD`` gates it on top of that.

    The company + contact halves of the form are the same everywhere
    (:data:`CREATE_COMPANY_FIELDS` / :data:`CREATE_CONTACT_FIELDS`); only
    ``profile_fields`` — the fields on the domain's own profile entity — differ.
    Like SESSION_FIELDS and CONTRIBUTION_FIELDS, the spec is BOTH the form
    layout and the server-side write whitelist, and enum options come live from
    CRM metadata.
    """

    button_label: str  # grid toolbar, e.g. "+ Add partner"
    title: str  # modal heading, e.g. "Add a partner"
    group_label: str  # the profile fieldset's legend ("Partnership" / "Funding")
    # Type discriminators stamped on a NEWLY created Account / Contact — the
    # same values the public intake orchestrators write. An EXISTING record is
    # never retyped away from what it is; the value is merged in (multiEnum).
    company_type: str  # Account.cCompanyType value
    contact_type: str  # Contact.cContactType value
    # Settings attribute holding the Team name stamped on the new profile, so
    # team-scoped roles see it in the grid (partner_team_name / sponsor_team_name).
    team_name_attr: str
    # The manager picker's label. The field itself is derived from
    # ``DomainConfig.parent_manager_link`` and defaults to the creating user's
    # own CMentorProfile.
    manager_label: str
    profile_fields: tuple[dict, ...]


@dataclass(frozen=True)
class DomainConfig:
    slug: str  # route segment, e.g. "mentorsessions"
    title: str  # page heading
    subtitle: str
    # Settings attribute (a property returning list[str]) holding the allowed teams.
    allowed_teams_attr: str

    parent_entity: str
    parent_label: str  # "Engagement" / "Partner" / "Funder"

    # belongsTo link on CSession that points at this parent. The FK we write on a
    # new session is ``<session_parent_link>Id``.
    session_parent_link: str
    # hasMany reverse link on the manager's CMentorProfile listing the parents
    # they own (mentor's engagements / managed partners / managed sponsors).
    manager_owned_link: str
    # hasMany link on the parent to its sessions (existing sessions on the detail).
    parent_sessions_link: str
    # hasMany link on the parent to its related contacts (attendee options).
    parent_contacts_link: str
    # attr on the parent holding the PRIMARY contact's id, so the Overview can
    # separate "other contacts" from the primary shown in the key facts.
    primary_contact_id_attr: str

    default_session_type: str

    # List grid.
    list_select: str
    list_columns: tuple[Column, ...]

    # Parent detail summary card.
    detail_select: str
    detail_fields: tuple[Column, ...]

    # Friendly empty-grid message (shown whether the user has no linked profile or
    # simply owns no records yet — no action implied; a refresh picks up new ones).
    empty_message: str = "No records found."

    # Trailing "date" column on the grid: (key, label, attr). Defaults to Created;
    # None => no trailing date column (a domain that lays its date columns out
    # inline via ``list_columns`` sets this None).
    list_date_column: Optional[tuple[str, str, str]] = ("created", "Created", "createdAt")
    # Grid column key that is the primary contact + the parent attr holding its id
    # (so the cell links to the contact pop-up). None => not linkable.
    list_contact_key: Optional[str] = None
    list_contact_id_attr: Optional[str] = None
    # Grid column key that holds the record's status (enables the status filter).
    list_status_key: Optional[str] = None
    # List EVERY parent record the user's CRM ACL lets them read (a plain
    # entity list) instead of only the ones reverse-linked to their own
    # CMentorProfile. The partner domain uses this (Doug's ruling 2026-07-18:
    # the grid shows ALL partners; visibility is governed CRM-side by team
    # permissions — partner records carry the Partner Management Team and the
    # role reads CPartnerProfile at "team" scope), and the sponsor domain since
    # 2026-07-20 (all funders visible to every sponsor-team member; this also
    # drops the list's CMentorProfile read, which the sponsor team's role may
    # not have at all).
    list_all: bool = False
    # Attr on the raw record holding the assigned manager's CMentorProfile id
    # (mentorProfileId / partnerManagerId). Feeds the grid's manager column
    # link -> the mentor-profile pop-up, whose CBM/personal email rows are
    # compose links (the quick-email path).
    list_manager_id_attr: Optional[str] = None
    # The list's Manager filter (#154, Doug 12-22-26): the words of its one
    # choice, "My partners" / "My funders", which keeps the records whose
    # manager or additional manager is the signed-in person
    # (``service.managed_by_me``). None => no such filter and nothing read for
    # it: Client Management already lists only the mentor's own clients.
    list_mine_label: Optional[str] = None
    # Optional one-click status transition on the grid's status cell:
    # (from, to) — a row whose status equals ``from`` renders as a two-step
    # accept button that moves it to ``to`` (the mentor accepting an assigned
    # engagement). The server re-checks ``from`` before writing (stale guard).
    list_status_accept: Optional[tuple[str, str]] = None
    # Overview status picker: when set, the Overview "Status" fact becomes a
    # clickable picker that writes ``status_edit_attr`` (the parent's status enum)
    # to any live option, as the signed-in user (ACL enforced). The option list is
    # read live from CRM metadata; the write is validated against it. Every domain
    # since 10-21-26 (Doug: partners and funders "in exactly the same manner as
    # the client engagement page"): engagementStatus, partnershipStatus,
    # funderStatus. None => the status badge stays read-only.
    status_edit_attr: Optional[str] = None
    # Grid column key that is the COMPANY — rendered as a link opening the
    # standard aggregated company/client pop-up (same peek the Overview uses).
    # ``list_company_aggregate`` = (entity, id attr on the raw record; "id" =
    # the record itself). Sections the user's ACL can't read are omitted.
    list_company_key: Optional[str] = None
    list_company_aggregate: tuple = ()
    # Legacy-data fallback: when the parent's own company link is empty, resolve
    # it through a 1:1 related record instead — intake-created engagements carry
    # the Account on the CLIENT PROFILE (CClientProfile.linkedCompany), not on
    # the engagement itself. (own company id attr, own company name attr,
    # via-record id attr on the parent, via entity, company id attr on the via
    # record, company name attr on the via record.)
    company_fallback: tuple = ()

    # Details tab: the org records shown as editable sections — (title, entity,
    # id_attr on the parent). id_attr "id" means the parent record itself.
    # Related contacts are added as their own sections automatically.
    details_entities: tuple[tuple[str, str, str], ...] = ()

    # --- Details tab contacts card (Doug's ruling 2026-07-24) -----------------
    # The card title, and which columns that domain's contacts actually use.
    # "Role" is noise where every contact has the same relationship to CBM (a
    # partner's contacts are all partner contacts), and "Agreements" — the three
    # consent bools — is a client-intake concept CBM doesn't collect for
    # partners/funders.
    contacts_label: str = "Client Contacts"
    contacts_show_role: bool = True
    contacts_show_agreements: bool = True
    # Whether the contacts table offers a "Make primary" row action, writing
    # ``primary_contact_id_attr`` on the parent. The mentor domain leaves this
    # off — an engagement's primary contact comes from intake.
    primary_contact_settable: bool = False

    # Details tab: the record's company Account can be re-pointed — and created
    # when the CRM hasn't got it yet — from the curated Company link picker
    # (Doug, 2026-08-16). Gates the create endpoint; the picker itself rides in
    # ``details._ENTITY_LINK_FIELDS``, which is entity-keyed and so already
    # scoped to the partner/funder profiles. NOT set on mentor: an engagement's
    # company comes from intake via the client profile, and re-pointing it there
    # would fight ``company_fallback``.
    company_link_editable: bool = False

    # Compose an "Industry" Overview fact from the record's company Account
    # (industry / sector / subsector). The partner + funder profiles carry no
    # industry of their own — it belongs to the company (Doug's ruling
    # 2026-07-24) — so the rail reads it from there. Best-effort: an unreadable
    # or company-less record simply shows "—".
    company_industry_fact: bool = False

    # Overview tab: the curated "most important" facts (top of the detail view).
    overview_items: tuple[OverviewItem, ...] = ()

    # "Overall notes" about the whole engagement / partner / sponsor (NOT tied to
    # any one session) — shown above the per-session note feed, since they're
    # usually the most important. Empty attr => no panel.
    overall_notes_attr: Optional[str] = None
    overall_notes_label: str = "Notes"
    overall_notes_type: str = "html"  # html (wysiwyg) | longtext (plain text)

    # Attach additional CBM managers to the record (co-mentors on an
    # engagement; "additional managers" on a partner / funder — Doug's
    # requirement 2026-10-11, both doors alike). ``comanager_link`` is the
    # hasMany on the PARENT; for partner / funder it is feature-detected on
    # the live CRM (``service.comanager_link_available``) so a CRM without the
    # build shows and offers nothing.
    supports_comentor: bool = False
    comanager_link: str = "additionalMentors"
    # The word the UI and the history use for an additional person.
    comanager_word: str = "co-mentor"
    # Role labels on the Details tab's CBM Contacts card.
    manager_role_label: str = "Mentor"
    comanager_role_label: str = "Co-mentor"
    # Optional second reverse link on the manager's CMentorProfile: parents where
    # they are a CO-mentor (reverse of CEngagement.additionalMentors — the CRM
    # link is named ``engagements``, verified live on crm-test AND prod
    # 2026-07-15). Rows are merged into the owned list, deduped by id.
    manager_comentor_link: Optional[str] = None
    # belongsTo link on the parent naming the assigned CBM manager's
    # CMentorProfile (e.g. CEngagement.mentorProfile). Feeds the CBM-contacts
    # invitee resolution; None when the domain has no such link.
    parent_manager_link: Optional[str] = None
    # Mentor-only: restrict the owned list to these parent statuses (in Python;
    # empty => no status filter). ``status_attr`` is the record attribute.
    status_attr: Optional[str] = None
    status_values: tuple[str, ...] = ()

    # --- Contributions (the funder ledger — sponsor domain only; plan:
    # prds/funder-contributions-plan.md). Setting ``contributions_link`` (the
    # hasMany link on the parent to its CContribution rows) enables the whole
    # feature: the Contributions detail tab + the contribution endpoints.
    contributions_link: Optional[str] = None
    # FK attr written on a new CContribution to bind it to the parent.
    contributions_parent_fk: str = "sponsorProfileId"
    # Parent attrs the create defaults the contribution's donor links from
    # (the funder's company Account + primary Contact); blank parent values
    # simply leave the link unset.
    contributions_donor_account_attr: Optional[str] = None
    contributions_donor_contact_attr: Optional[str] = None

    # --- Grants (the funder grant book — sponsor domain only; plan:
    # prds/grant-management-plan.md, Doug's rulings 2026-08-23). Setting
    # ``grants_link`` (the hasMany link on the parent to its CGrant rows)
    # enables the Grants detail tab + the grant/deliverable endpoints — the
    # ``contributions_link`` gating precedent exactly.
    #
    # The grant is the HUB: contributions become its payments and deliverables
    # are its obligations, and the two are SIBLINGS under it, never a chain.
    # Everything here also stands behind the ``grants_enabled`` setting (checked
    # per request, the ``record_quick_add`` pattern) AND live CRM feature
    # detection, so it stays dark until the entities exist.
    grants_link: Optional[str] = None
    # FK attr written on a new CGrant to bind it to the parent funder.
    grants_parent_fk: str = "sponsorProfileId"

    # --- Referred Clients tab (partner domain only; Doug's request 2026-07-25).
    # The hasMany reverse link on the parent (CPartnerProfile) to the client
    # engagements that name it as their referring partner (reverse of
    # ``CEngagement.referringPartner`` — the CRM link is ``engagements``, verified
    # live 2026-07-25). Setting it enables BOTH the Referred Clients detail tab
    # and the ``/records/{id}/referredclients`` endpoint (the contributions_link
    # gating precedent). Each row is a referred engagement; clicking its name
    # opens the engagement in the mentor domain's own record page.
    referred_clients_link: Optional[str] = None
    # The reverse of the MANY-to-many ``CEngagement.referringPartners`` (prospect
    # marketing ruling 30, filled by a campaign at delivery). Read in union with
    # the single link above, deduplicated by engagement; a CRM without it
    # (production until its Sunday slot) is skipped at debug.
    referred_clients_many_link: Optional[str] = None
    # The public intake form whose launch URL takes ``?partner=<this record's
    # id>`` — a partner's own intake link (Doug's requirement 2026-10-12, the
    # link form ruled "the CRM id"). Setting it puts the link, with a Copy
    # button, on the record's Details tab; the form writes the engagement's
    # referring partner, which the Referred Clients tab above then shows.
    # Derived from the deployment's base address, never stored.
    intake_link_form: Optional[str] = None
    #: EV-72 — the Events tab: which CBM events this record's people have
    #: attended, rolled up across ALL of its contacts. Mentor domain only:
    #: a client is a company, so the question is whether the CLIENT engaged
    #: with the programme, not whether one named person did. Gating it here
    #: keeps the routes off the partner/funder routers entirely.
    events_tab: bool = False
    #: Phase B of prds/mailing-list-and-event-sponsorship-plan.md — the Events
    #: tab on a PARTNER or FUNDER record: every event linked to it through this
    #: reverse link (``sponsoredEvents`` on both profiles — the partner link is
    #: the 2026-10-07 CRM build, the funder one dates from the first events
    #: handoff), with registered / attended / became-a-client counts per event
    #: and totals. Gates BOTH the tab and ``/records/{id}/sponsoredevents``; the
    #: endpoint also feature-detects the link on the live CRM and answers
    #: ``available: false`` with a reason until the build lands there.
    sponsored_events_link: Optional[str] = None
    #: The campaigns this partner is named on (CM-5: the reverse of
    #: ``COutreachCampaign.partnerProfiles``, ``sponsoredCampaigns``). Gates BOTH
    #: the Campaigns tab and ``/records/{id}/sponsoredcampaigns``; the endpoint
    #: feature-detects the link on the live CRM and answers ``available: false``
    #: with a reason until the build lands there. Partner (CM-5) and, since
    #: ruling 57 (10-20-26), funder: COutreachCampaign.funderProfiles' reverse.
    sponsored_campaigns_link: Optional[str] = None
    #: Grid attributes asked of the CRM only when its live metadata has them —
    #: a field a CRM build adds later (the funder status, ruling 67). Until
    #: then the column renders "—" and the read never names the field.
    list_optional_select: tuple[str, ...] = ()
    #: The detail read's twin of ``list_optional_select``: attributes asked of
    #: the CRM only when its live metadata has them. An Overview fact on such
    #: an attribute is left out until the field exists.
    detail_optional_select: tuple[str, ...] = ()
    #: Attributes the list reads and passes through on each row as they are,
    #: under their own names, with no grid column: the home page's Needs you
    #: list reads ``engagementAssignedDate`` (HOME_V2, phase 3) and
    #: ``meetingCadence`` (HOME_REMINDER_RULES).
    list_passthrough: tuple[str, ...] = ()
    #: The home page's Partner contact and Funder contact Reminders
    #: (``portal/managed_contacts.py``, #164): the agreed cadence, and the date
    #: the relationship began, where the record type has them. Both are asked
    #: of the CRM only when its live metadata has them.
    contact_cadence_attr: Optional[str] = None
    contact_start_attr: Optional[str] = None

    # --- Last contact date (Doug's request 2026-07-25). The record field that is
    # advanced to the contact date whenever an outbound email is sent from the
    # record OR a session is recorded on it (advance-only — never moved backward,
    # never set to a future session date). CEngagement uses the NEW datetime
    # ``lastContactDate``; partners & funders REUSE their existing date
    # ``lastContacted``. None => no auto-update for this domain. The value is
    # formatted per ``last_contact_type`` ("date" => YYYY-MM-DD, "datetime" =>
    # YYYY-MM-DD HH:MM:SS).
    last_contact_attr: Optional[str] = None
    last_contact_type: str = "date"

    # --- Discussion pane (2026-07-23; prompts/record-discussion-pane-prompt.md).
    # Enables the Overview's staff-internal, attributed comment stream (the
    # Submission-Admin Discussion, ported). Set on partner + sponsor; a per-domain
    # flag so mentor can be switched on later. Backed by the durable store's
    # ``record_comment`` table keyed by (parent_entity, record id) — app-only,
    # NEVER written to the CRM. Gates BOTH the endpoint registration and the
    # frontend pane (like ``contributions_link`` gates the contributions routes).
    discussion_enabled: bool = False
    # The History tab (mentor login integrity step 5b, plan § 4.5): the
    # partner and funder domains only. Never Client Management — its
    # endpoint refuses the mentor domain on the server, not only by hiding
    # the tab, because the same router factory serves it.
    history_tab: bool = False
    #: The Evaluations tab (Business Evaluation phase 2,
    #: prds/business-evaluation-plan.md): Client Management only. Gates BOTH
    #: the tab and ``/records/{id}/evaluations…``; both also need the
    #: ``BUSINESS_EVALUATION`` switch, read per request, and the endpoint
    #: feature-detects ``CBusinessEvaluation`` on the live CRM.
    evaluations_tab: bool = False
    # Feedback surveys (phases 8 and 9, decision 3): the Feedback tab, the
    # responses about this engagement, the surveys sent, and Send feedback
    # survey from the mentor's own mailbox (rulings FS1 to FS7,
    # prds/feedback-send-plan.md). Client Management only; FEEDBACK_SURVEYS decides
    # per request, and every route answers 404 while it is off.
    feedback_tab: bool = False
    # The Resources tab (#158, task 8): the client's own link to the resources
    # and what they opened. Client Management only; offered while RESOURCES
    # and RESOURCES_CLIENT_LINKS are on and the central system offers
    # Resources (``resources.client.offered``), else every route answers 404.
    resources_tab: bool = False

    # --- Quick add (Doug's request 2026-08-12). See :class:`CreateSpec`. The
    # mentor domain deliberately has none: a client engagement arrives through
    # the intake form and is assigned in Client Administration, so there is no
    # "type a new one in" step to add here.
    create_spec: Optional[CreateSpec] = None

    # --- Managers reach their own records (#111, MANAGER_OWN_ACCESS). The
    # record's company link (its FK attribute) and the Settings attribute
    # naming the domain's manager team; None on the mentor domain, whose
    # stamps are Client Administration's (sessions/manager_access.py).
    company_fk: Optional[str] = None
    manager_team_attr: Optional[str] = None

    @property
    def session_parent_fk(self) -> str:
        return f"{self.session_parent_link}Id"


# --- CSession editable-field spec (shared across domains) --------------------
# Drives BOTH the editor form layout and the server-side update whitelist. Enum/
# multiEnum *options* are pulled live from CRM metadata (service.field_options),
# so the CRM stays the source of truth. ``sessionAttendees`` is handled
# separately (a picker over the parent's contacts), not as a generic field.
SESSION_FIELDS: list[dict] = [
    {"name": "name", "label": "Session title", "type": "varchar", "group": "Session"},
    # Status / Session type / Start / Duration on one line (no raw End date —
    # the CRM's ``duration`` is virtual: dateEnd − dateStart. The editor shows a
    # duration select and the frontend translates it to ``dateEnd`` on save).
    {"name": "status", "label": "Status", "type": "enum", "group": "Session", "row": "top"},
    {"name": "sessionType", "label": "Session type", "type": "enum", "group": "Session", "row": "top"},
    {"name": "dateStart", "label": "Start", "type": "datetime", "group": "Session", "row": "top"},
    {"name": "duration", "label": "Duration", "type": "duration", "group": "Session", "row": "top"},
    {"name": "meetingType", "label": "Meeting type", "type": "multiEnum", "group": "Session"},
    {"name": "meetingLocationType", "label": "Location type", "type": "enum", "group": "Session", "row": "loc"},
    {"name": "locationDetails", "label": "Location details", "type": "varchar", "group": "Session", "row": "loc"},
    {"name": "videoMeetingLink", "label": "Video meeting link", "type": "varchar", "group": "Session"},
    # The two most important fields — rendered large (see `big`) and side by side.
    {"name": "sessionNotes", "label": "Session notes", "type": "wysiwyg", "group": "Notes", "row": "content", "big": True},
    {"name": "nextSteps", "label": "Action items / next steps", "type": "wysiwyg", "group": "Notes", "row": "content", "big": True},
    {"name": "nextSessionDateTime", "label": "Next session", "type": "datetime", "group": "Notes", "row": "meta"},
    {"name": "topicsCovered", "label": "Topics covered", "type": "multiEnum", "group": "Notes", "row": "meta"},
    {"name": "description", "label": "Description", "type": "text", "group": "Notes"},
    # The meeting transcript (Display Standard §12.5). The CRM field is a
    # planned Phase-3 build (Meet transcription), so the editor/view show it
    # ONLY when the live CRM actually has it — field_spec_live / get_session
    # feature-detect via metadata; a save never sends what the form never
    # rendered. Until the field lands, nothing renders (no stub).
    {"name": "sessionTranscription", "label": "Transcript", "type": "wysiwyg", "group": "Notes", "row": "transcript", "big": True},
]

# The §12.5 feature-detected field: present in the spec above, gated at runtime.
TRANSCRIPT_FIELD = "sessionTranscription"

# The permanent transcript/recording link (csession-transcript-fields.md):
# app-managed (written by the worker retrieval job), never user-editable — NOT
# in SESSION_FIELDS; feature-detected like the transcript, shown read-only in
# the session view's facts grid. Carries the Google Doc export link (Meet
# source) or the Fathom share link (Fathom source).
TRANSCRIPT_DOC_URL_FIELD = "transcriptDocUrl"

# The Fathom AI summary — csession-ai-summary-field.md
# (prds/fathom-transcript-integration.md): app-managed (worker write-back),
# never user-editable — NOT in SESSION_FIELDS; feature-detected like the
# transcript, rendered read-only as the session view's AI Summary zone. Also
# carries the action-items overflow when the mentor already wrote nextSteps.
AI_SUMMARY_FIELD = "sessionAiSummary"

# ``duration`` is EspoCRM's virtual duration type (notStorable — computed as
# dateEnd − dateStart), so the writable/readable scalar is ``dateEnd``: the
# editor sends dateEnd (start + chosen duration) and reads compute the difference.
SESSION_EDIT_NAMES = ({f["name"] for f in SESSION_FIELDS} - {"duration"}) | {"dateEnd"}
SESSION_ENUM_FIELDS = [f["name"] for f in SESSION_FIELDS if f["type"] in ("enum", "multiEnum")]
# Fields whose live *options* the editor needs from CRM metadata (enums + the
# duration presets, which are seconds ints on the duration field's metadata).
SESSION_OPTION_FIELDS = SESSION_ENUM_FIELDS + [
    f["name"] for f in SESSION_FIELDS if f["type"] == "duration"
]

# --- CContribution editable-field spec (sponsor domain — the funder ledger) --
# Same contract as SESSION_FIELDS: ONE spec drives the editor form layout AND
# the server-side update whitelist; enum options + required flags are read live
# from CRM metadata. The entity was built CRM-side (verified live 2026-07-20);
# ``inKindOnly`` marks the pair the editor shows only when giftType = In-Kind
# (display-only — both stay whitelisted). Soft delete = status Cancelled; there
# is deliberately NO delete surface anywhere.
CONTRIBUTION_FIELDS: list[dict] = [
    {"name": "name", "label": "Contribution", "type": "varchar", "group": "Contribution"},
    {"name": "contributionType", "label": "Type", "type": "enum", "group": "Contribution", "row": "top"},
    {"name": "status", "label": "Status", "type": "enum", "group": "Contribution", "row": "top"},
    {"name": "amount", "label": "Amount", "type": "currency", "group": "Contribution", "row": "top"},
    {"name": "applicationDate", "label": "Application date", "type": "date", "group": "Contribution", "row": "dates"},
    {"name": "commitmentDate", "label": "Commitment date", "type": "date", "group": "Contribution", "row": "dates"},
    {"name": "expectedPaymentDate", "label": "Expected payment", "type": "date", "group": "Contribution", "row": "dates"},
    {"name": "receivedDate", "label": "Received date", "type": "date", "group": "Contribution", "row": "dates"},
    {"name": "nextGrantDeadline", "label": "Next grant deadline", "type": "date", "group": "Contribution", "row": "dates2"},
    {"name": "giftType", "label": "Gift type", "type": "enum", "group": "Payment", "row": "pay"},
    {"name": "designation", "label": "Designation", "type": "varchar", "group": "Payment", "row": "pay"},
    {"name": "inKindDescription", "label": "In-kind description", "type": "varchar", "group": "Payment", "row": "inkind", "inKindOnly": True},
    {"name": "inKindValuationBasis", "label": "In-kind valuation basis", "type": "varchar", "group": "Payment", "row": "inkind", "inKindOnly": True},
    {"name": "acknowledgmentSent", "label": "Acknowledgment sent", "type": "bool", "group": "Acknowledgment", "row": "ack"},
    {"name": "acknowledgmentDate", "label": "Acknowledgment date", "type": "date", "group": "Acknowledgment", "row": "ack"},
    {"name": "notes", "label": "Notes", "type": "wysiwyg", "group": "Notes", "big": True},
    {"name": "description", "label": "Description", "type": "text", "group": "Notes"},
]

# ``amountCurrency`` rides along with the currency amount (EspoCRM currency
# type); the editor doesn't collect it (server/instance default applies) but a
# supplied value must not be dropped by the whitelist.
CONTRIBUTION_EDIT_NAMES = {f["name"] for f in CONTRIBUTION_FIELDS} | {"amountCurrency"}
CONTRIBUTION_ENUM_FIELDS = [
    f["name"] for f in CONTRIBUTION_FIELDS if f["type"] in ("enum", "multiEnum")
]

# --- Grants + deliverables (sponsor domain only) -----------------------------
# prds/grant-management-plan.md. Same contract as SESSION_FIELDS and
# CONTRIBUTION_FIELDS: ONE spec is both the form layout and the server-side
# update whitelist, enum options and required flags come live from CRM metadata.
#
# Phase 2 is MANUAL measurement only: ``currentValue`` / ``currentNote`` are
# typed in and ``deliverableStatus`` is set by hand. Phase 3 computes the value
# from ``measureKey`` and derives the status; nothing about the spec changes.
#
# EVERY field here is feature-detected against live CRM metadata before it is
# served (``grant_fields`` / ``deliverable_fields``), so a CRM that is missing
# one — or that names it differently — drops that field from the form and the
# whitelist rather than rendering a box whose save the CRM must reject.

GRANT_FIELDS: list[dict] = [
    {"name": "name", "label": "Grant", "type": "varchar", "group": "Award", "big": True},
    {"name": "awardNumber", "label": "Award number", "type": "varchar", "group": "Award", "row": "top"},
    {"name": "grantStatus", "label": "Status", "type": "enum", "group": "Award", "row": "top"},
    {"name": "awardAmount", "label": "Award amount", "type": "currency", "group": "Award", "row": "top"},
    {"name": "programArea", "label": "Programme area", "type": "varchar", "group": "Award", "row": "prog"},
    {"name": "periodStart", "label": "Period start", "type": "date", "group": "Award", "row": "prog"},
    {"name": "periodEnd", "label": "Period end", "type": "date", "group": "Award", "row": "prog"},
    {"name": "reportingFrequency", "label": "Reporting frequency", "type": "enum",
     "group": "Reporting", "row": "rep"},
    {"name": "firstReportDue", "label": "First report due", "type": "date",
     "group": "Reporting", "row": "rep"},
    {"name": "nextReportDue", "label": "Next report due", "type": "date",
     "group": "Reporting", "row": "rep"},
    {"name": "renewalDeadline", "label": "Renewal deadline", "type": "date",
     "group": "Reporting", "row": "rep",
     "help": "When the next application is due — this is what keeps the funding continuous."},
    {"name": "notes", "label": "Notes", "type": "wysiwyg", "group": "Notes", "big": True},
    {"name": "description", "label": "Description", "type": "text", "group": "Notes", "big": True},
]

GRANT_EDIT_NAMES = {f["name"] for f in GRANT_FIELDS} | {"awardAmountCurrency"}
GRANT_ENUM_FIELDS = [f["name"] for f in GRANT_FIELDS if f["type"] in ("enum", "multiEnum")]

# The grid + summary read; notes/description load on the per-record GET.
GRANT_LIST_SELECT = (
    "name,awardNumber,grantStatus,awardAmount,awardAmountCurrency,programArea,"
    "periodStart,periodEnd,reportingFrequency,firstReportDue,nextReportDue,"
    "renewalDeadline,createdAt"
)

DELIVERABLE_FIELDS: list[dict] = [
    {"name": "name", "label": "Deliverable", "type": "varchar", "group": "Deliverable",
     "big": True, "help": "Word it the way the funder did — \u201c10 seminars\u201d."},
    {"name": "deliverableType", "label": "Type", "type": "enum", "group": "Deliverable", "row": "top"},
    {"name": "targetValue", "label": "Target", "type": "float", "group": "Deliverable", "row": "top"},
    {"name": "unit", "label": "Unit", "type": "varchar", "group": "Deliverable", "row": "top",
     "help": "seminars \u00b7 hours \u00b7 clients"},
    {"name": "ratingScaleMax", "label": "Rating scale max", "type": "float",
     "group": "Deliverable", "row": "top", "ratingOnly": True},
    {"name": "currentValue", "label": "Progress to date", "type": "float",
     "group": "Progress", "row": "prog"},
    {"name": "dueBy", "label": "Due by", "type": "date", "group": "Progress", "row": "prog"},
    {"name": "deliverableStatus", "label": "Status", "type": "enum", "group": "Progress", "row": "prog"},
    {"name": "currentNote", "label": "Progress note", "type": "text", "group": "Progress",
     "big": True,
     "help": "Where this figure came from. A typed-in number needs this to be defensible a year later."},
    {"name": "measurementSource", "label": "Measured", "type": "enum",
     "group": "Measurement", "row": "meas"},
    {"name": "measureKey", "label": "Measure", "type": "varchar", "group": "Measurement", "row": "meas"},
    {"name": "sortOrder", "label": "Order", "type": "int", "group": "Measurement", "row": "meas"},
    {"name": "measurementNotes", "label": "How it is measured", "type": "text",
     "group": "Measurement", "big": True},
]

DELIVERABLE_EDIT_NAMES = {f["name"] for f in DELIVERABLE_FIELDS}
DELIVERABLE_ENUM_FIELDS = [
    f["name"] for f in DELIVERABLE_FIELDS if f["type"] in ("enum", "multiEnum")
]
DELIVERABLE_LIST_SELECT = (
    "name,deliverableType,targetValue,unit,ratingScaleMax,currentValue,currentNote,"
    "dueBy,deliverableStatus,measurementSource,measureKey,measurementNotes,sortOrder,createdAt"
)


# Fields read for the tab's grid + summary math (notes/description load on the
# editor's per-record GET, not the list).
CONTRIBUTION_LIST_SELECT = (
    "name,contributionType,status,amount,amountCurrency,applicationDate,"
    "commitmentDate,expectedPaymentDate,receivedDate,acknowledgmentDate,"
    "acknowledgmentSent,nextGrantDeadline,giftType,designation,createdAt"
)


# --- Quick-add field specs ---------------------------------------------------
# The company + primary-contact halves of the Add form, identical across
# domains. Every entry carries ``section``, which is how the server routes the
# value to the right record — never by guessing from the field name (Account,
# Contact and the profiles all have a ``name`` and a ``description``).
#
# The set is deliberately LEAN (Doug's ruling 2026-08-12: "get them in the
# door"). Everything else is filled in afterwards on the record's Details tab,
# which already edits every field on all three records.
CREATE_COMPANY_FIELDS: tuple[dict, ...] = (
    {"name": "company", "label": "Company name", "type": "varchar",
     "section": "company", "required": True},
    {"name": "website", "label": "Website", "type": "varchar", "section": "company"},
)

# A contact is OPTIONAL — a partner CBM knows only as an organization is a real
# thing, and a required contact would turn "quickly enter a new partner" into a
# blocked screen. Leave the whole block empty and no Contact is created; fill
# any of it and a first or last name becomes required (a nameless contact is
# unusable in every grid that shows it).
CREATE_CONTACT_FIELDS: tuple[dict, ...] = (
    {"name": "firstName", "label": "First name", "type": "varchar",
     "section": "contact", "row": "who"},
    {"name": "lastName", "label": "Last name", "type": "varchar",
     "section": "contact", "row": "who"},
    {"name": "emailAddress", "label": "Email", "type": "varchar",
     "section": "contact", "row": "reach"},
    {"name": "phoneNumber", "label": "Phone", "type": "varchar",
     "section": "contact", "row": "reach"},
    {"name": "title", "label": "Job title", "type": "varchar", "section": "contact"},
)

# The field name the manager picker writes, derived per domain from
# ``DomainConfig.parent_manager_link`` (partnerManagerId / cBMSponsorManagerId).
CREATE_MANAGER_FIELD = "_manager"

PARTNER_CREATE_FIELDS: tuple[dict, ...] = (
    # Defaulted from the company name as it is typed, and overwritable — a
    # partnership is usually named for the organization, but not always.
    {"name": "name", "label": "Partner name", "type": "varchar",
     "section": "profile", "required": True},
    {"name": "partnershipStatus", "label": "Partnership status", "type": "enum",
     "section": "profile", "row": "class", "default": "Candidate"},
    {"name": "partnershipType", "label": "Partnership type", "type": "enum",
     "section": "profile", "row": "class"},
    {"name": "partnerNotes", "label": "Notes", "type": "wysiwyg", "section": "profile"},
)

SPONSOR_CREATE_FIELDS: tuple[dict, ...] = (
    {"name": "name", "label": "Funder name", "type": "varchar",
     "section": "profile", "required": True},
    # CSponsorProfile has no status/type enum of its own — the funder's standing
    # is its contribution ledger. ``description`` IS the funder notes field
    # (SPONSOR.overall_notes_attr): a plain text field until each CRM converts
    # it to wysiwyg (csponsorprofile-description-wysiwyg-crm-handoff.md, Doug
    # 2026-10-11); the Overview's editor follows the LIVE type
    # (``service.live_notes_type``). This quick-add box stays plain text.
    {"name": "description", "label": "Notes", "type": "text", "section": "profile"},
)


# Fields read for each session on the parent detail — feeds both the Sessions
# table and the Overview note feed (sessionNotes/nextSteps stamped with the time;
# attendees are read separately via the sessionAttendees relationship link).
DETAIL_SESSION_SELECT = (
    "name,status,sessionType,dateStart,dateStartDate,dateEnd,sessionNotes,"
    "nextSteps,videoMeetingLink"
)


MENTOR = DomainConfig(
    slug="mentorsessions",
    # Display name only (Doug's renames 2026-07-19) — the package/route stay
    # mentorsessions, like assignments/"Client Administration".
    title="Client Management",
    subtitle="Review your client engagements and record mentoring sessions.",
    allowed_teams_attr="session_mentor_allowed_teams_list",
    parent_entity=ENGAGEMENT,
    parent_label="Engagement",
    empty_message="No client engagements found.",
    session_parent_link="engagement",
    manager_owned_link="engagements1",  # reverse of CEngagement.mentorProfile
    parent_sessions_link="engagementSessions",
    parent_contacts_link="engagementContacts",
    # EV-72: the client-side events rollup (Doug's explicit requirement).
    events_tab=True,
    # Business Evaluation phase 2: the Evaluations tab and Send Evaluation.
    evaluations_tab=True,
    feedback_tab=True,
    resources_tab=True,
    primary_contact_id_attr="primaryEngagementContactId",
    default_session_type="Client Session",
    list_select=(
        "name,engagementStatus,engagementClientName,clientOrganizationName,"
        "clientOrganizationId,engagementClientId,"
        "primaryEngagementContactName,primaryEngagementContactId,"
        "nextSessionDateTime,engagementStartDate,lastContactDate,"
        "mentorProfileName,mentorProfileId,createdAt"
    ),
    list_passthrough=("engagementAssignedDate", "meetingCadence"),
    # Order: Engagement, Status, Primary contact, Next session, Start date,
    # Company, Client, Assigned Mentor (far right — so a co-mentor can see
    # who the primary mentor is, 2026-07-16). Both date columns are laid out
    # inline (so no trailing date column — list_date_column=None below).
    # Next Session's stored attr (nextSessionDateTime) is hand-editable in the
    # EspoCRM UI and can go stale (the Calvin Boss ghost date, 2026-07-22) —
    # the frontend DISCARDS it and fills the cell only from the row's
    # upcomingSessions (see service._attach_sessions_near_now).
    list_columns=(
        Column("name", "Engagement", "name"),
        Column("status", "Status", "engagementStatus"),
        Column("contact", "Primary contact", "primaryEngagementContactName"),
        Column("nextSession", "Next Session", "nextSessionDateTime", type="datetime"),
        Column("startDate", "Start Date", "engagementStartDate", type="date"),
        Column("lastContact", "Last Contact", "lastContactDate", type="date"),
        Column("company", "Company", "clientOrganizationName"),
        Column("client", "Client", "engagementClientName"),
        Column("mentor", "Assigned Mentor", "mentorProfileName"),
    ),
    list_date_column=None,
    list_contact_key="contact",
    list_contact_id_attr="primaryEngagementContactId",
    list_status_key="status",
    list_manager_id_attr="mentorProfileId",
    # A mentor accepts a newly-assigned engagement straight from the grid.
    list_status_accept=("Pending Acceptance", "Assigned"),
    # Click the Overview status badge to change engagementStatus to any value.
    status_edit_attr="engagementStatus",
    list_company_key="company",
    list_company_aggregate=(("Account", "clientOrganizationId"),
                            ("CClientProfile", "engagementClientId")),
    company_fallback=("clientOrganizationId", "clientOrganizationName",
                      "engagementClientId", "CClientProfile",
                      "linkedCompanyId", "linkedCompanyName"),
    detail_select=(
        "name,engagementStatus,meetingCadence,"
        "engagementClientName,engagementClientId,"
        "clientOrganizationName,clientOrganizationId,"
        "primaryEngagementContactName,primaryEngagementContactId,"
        "mentorProfileId,mentorProfileName,"
        "engagementStartDate,lastSessionDate,lastContactDate,nextSessionDateTime,"
        "totalSessions,totalSessionHours,totalSessionsLast30Days,"
        "referringPartnerName,referringPartnerId,"
        "mentoringFocusAreas,mentoringNeedsDescription,engagementNotes,createdAt"
    ),
    detail_fields=(
        Column("status", "Status", "engagementStatus"),
        Column("client", "Client", "engagementClientName"),
        Column("company", "Company", "clientOrganizationName"),
        Column("cadence", "Meeting cadence", "meetingCadence"),
        Column("primaryContact", "Primary contact", "primaryEngagementContactName"),
    ),
    overview_items=(
        # key identity — top of the rail (cadence closes the group)
        OverviewItem("Status", "engagementStatus", "badge", section="key"),
        # single "Company" link — the client's business profile + the company
        # Account are one org; the pop-up aggregates both.
        OverviewItem("Company", "clientOrganizationName", "text", section="key",
                     name_fallback_attr="engagementClientName",
                     aggregate=(("Account", "clientOrganizationId"),
                                ("CClientProfile", "engagementClientId"))),
        OverviewItem("Primary contact", "primaryEngagementContactName", "text", section="key",
                     link_entity="Contact", id_attr="primaryEngagementContactId"),
        OverviewItem("Assigned mentor", "mentorProfileName", "text", section="key",
                     link_entity="CMentorProfile", id_attr="mentorProfileId"),
        OverviewItem("Meeting cadence", "meetingCadence", section="key"),
        OverviewItem("Referring partner", "referringPartnerName", "text", section="key",
                     link_entity="CPartnerProfile", id_attr="referringPartnerId",
                     always=True),
        # session activity
        OverviewItem("Start date", "engagementStartDate", "date", section="activity"),
        OverviewItem("Last contact", "lastContactDate", "date", section="activity", always=True),
        OverviewItem("Total sessions", "totalSessions", "int", section="activity"),
        OverviewItem("Session hours", "totalSessionHours", "int", section="activity"),
        OverviewItem("Last session", "lastSessionDate", "date", section="activity"),
        OverviewItem("Last 30 days", "totalSessionsLast30Days", "int", section="activity"),
        OverviewItem("Focus areas", "mentoringFocusAreas", "multiEnum", section="activity"),
        # long-form, bottom of the rail
        OverviewItem("Mentoring need", "mentoringNeedsDescription", "html", block=True),
    ),
    overall_notes_attr="engagementNotes",
    overall_notes_label="Engagement Notes",
    overall_notes_type="html",
    details_entities=(
        ("Engagement", "CEngagement", "id"),  # the engagement record itself, first
        ("Company", "Account", "clientOrganizationId"),
        ("Client Business Profile", "CClientProfile", "engagementClientId"),
    ),
    # Advanced whenever an outbound email is sent from the engagement or a
    # session is recorded on it (the new datetime CEngagement field).
    last_contact_attr="lastContactDate",
    last_contact_type="datetime",
    supports_comentor=True,
    manager_comentor_link="engagements",  # reverse of CEngagement.additionalMentors
    parent_manager_link="mentorProfile",
    # No status pre-filter: load ALL of the mentor's engagements so the grid's
    # Status filter can offer every status (the user filters as they like).
    status_attr="engagementStatus",
)

PARTNER = DomainConfig(
    slug="partnersessions",
    title="Partner Management",  # display name only — route stays partnersessions
    subtitle="Review the partners you manage and record partner sessions.",
    allowed_teams_attr="session_partner_allowed_teams_list",
    parent_entity=PARTNER_PROFILE,
    parent_label="Partner",
    empty_message="No partners found.",
    session_parent_link="partnerSession",
    manager_owned_link="managedPartners",  # reverse of CPartnerProfile.partnerManager
    parent_manager_link="partnerManager",
    # Additional managers (v0.251.0): CPartnerProfile.additionalManagers <->
    # CMentorProfile.comanagedPartners, feature-detected per request.
    supports_comentor=True,
    comanager_link="additionalManagers",
    manager_comentor_link="comanagedPartners",
    comanager_word="additional manager",
    manager_role_label="Partner Manager",
    comanager_role_label="Additional manager",
    parent_sessions_link="sessions",
    parent_contacts_link="contacts",
    primary_contact_id_attr="primaryPartnercontactId",
    company_fk="partnerCompanyId",
    manager_team_attr="partner_manager_team_name",
    default_session_type="Partner Session",
    # The partner grid lists ALL partners the user's ACL can read (not just the
    # ones they manage) — visibility is team-governed CRM-side.
    list_all=True,
    list_select=(
        "name,partnershipStatus,partnerCompanyName,partnerCompanyId,"
        "primaryPartnercontactName,primaryPartnercontactId,"
        "partnerManagerName,partnerManagerId,"
        "lastContacted,partnershipStartDate,createdAt"
    ),
    list_columns=(
        Column("name", "Partner", "name"),
        Column("status", "Partnership status", "partnershipStatus"),
        # Last contact date sits between the status and company columns
        # (Doug's request 2026-07-25) so staff can see follow-up staleness
        # at a glance without opening the record.
        Column("lastContact", "Last Contacted", "lastContacted", type="date"),
        Column("company", "Company", "partnerCompanyName"),
        Column("contact", "Primary contact", "primaryPartnercontactName"),
        # Links to the manager's CMentorProfile pop-up (CBM/personal email
        # compose links there — the quick-email path).
        Column("mentor", "Partner Manager", "partnerManagerName"),
    ),
    list_date_column=("startDate", "Start Date", "partnershipStartDate"),
    list_contact_key="contact",
    list_contact_id_attr="primaryPartnercontactId",
    list_status_key="status",
    list_manager_id_attr="partnerManagerId",
    list_mine_label="My partners",
    list_company_key="company",
    list_company_aggregate=(("Account", "partnerCompanyId"),
                            ("CPartnerProfile", "id")),
    detail_select=(
        "name,partnershipStatus,partnershipType,"
        "partnerCompanyName,partnerCompanyId,"
        "primaryPartnercontactName,primaryPartnercontactId,"
        "partnerManagerName,partnerManagerId,"
        "partnerContactCadence,partnershipStartDate,partnershipAgreementDate,"
        "lastContacted,partnershipValue,cBMValueProvided,partnerNotes,createdAt"
    ),
    detail_fields=(
        Column("status", "Partnership status", "partnershipStatus"),
        Column("type", "Partnership type", "partnershipType"),
        Column("company", "Company", "partnerCompanyName"),
        Column("primaryContact", "Primary contact", "primaryPartnercontactName"),
    ),
    # Every scalar fact is ``always`` (Doug's 2026-07-24 report: the agreement
    # date and last-contacted slots were configured but empty on nearly every
    # partner, so they vanished and read as missing features). The rail is now a
    # stable shape — an empty fact renders "—".
    status_edit_attr="partnershipStatus",
    history_tab=True,
    overview_items=(
        OverviewItem("Partnership status", "partnershipStatus", "badge", section="key", always=True),
        OverviewItem("Partnership type", "partnershipType", section="key", always=True),
        # single "Company" link — the partner profile + the company Account are
        # one org; the pop-up aggregates both.
        # ``always``: a partner with no company must read "—", not vanish — the
        # gap is the thing staff need to see (it is fixed on the Details tab's
        # Company picker).
        OverviewItem("Company", "partnerCompanyName", "text", section="key",
                     aggregate=(("Account", "partnerCompanyId"),
                                ("CPartnerProfile", "id")), always=True),
        # Composed from the company Account (see ``company_industry_fact``) —
        # the partnership record carries no industry of its own.
        OverviewItem("Industry", "_companyIndustry", "text", section="key", always=True),
        OverviewItem("Primary contact", "primaryPartnercontactName", "text", section="key",
                     link_entity="Contact", id_attr="primaryPartnercontactId", always=True),
        # The assigned manager — on the grid since v0.89.0 but missing from the
        # rail until now (Doug's 2026-07-24 report). Links to the same
        # CMentorProfile pop-up, whose email rows are compose links.
        OverviewItem("Partner Manager", "partnerManagerName", "text", section="key",
                     link_entity="CMentorProfile", id_attr="partnerManagerId", always=True),
        OverviewItem("Contact cadence", "partnerContactCadence", section="activity", always=True),
        OverviewItem("Partnership start", "partnershipStartDate", "date", section="activity", always=True),
        OverviewItem("Agreement date", "partnershipAgreementDate", "date", section="activity", always=True),
        OverviewItem("Last contacted", "lastContacted", "date", section="activity", always=True),
        OverviewItem("Partnership value", "partnershipValue", "multiEnum", section="activity", always=True),
        OverviewItem("{{abbr}} value provided", "cBMValueProvided", "multiEnum", section="activity", always=True),
    ),
    overall_notes_attr="partnerNotes",
    overall_notes_label="Partner Notes",
    overall_notes_type="html",
    details_entities=(
        ("Partnership", "CPartnerProfile", "id"),  # the partnership record itself, first
        ("Company", "Account", "partnerCompanyId"),
    ),
    contacts_label="Partner Contacts",
    contacts_show_role=False,
    contacts_show_agreements=False,
    primary_contact_settable=True,
    company_link_editable=True,
    company_industry_fact=True,
    # Client engagements that name this partner as their referring partner
    # (reverse of CEngagement.referringPartner) — the Referred Clients tab.
    referred_clients_link="engagements",
    # …and the clients a campaign credited to this partner (ruling 30).
    referred_clients_many_link="referredEngagements",
    # This partner's own client intake link (?partner=<id>) on the Details tab.
    intake_link_form="client-intake",
    # Events this partner is associated with (reverse of CEvent.partnerProfiles).
    sponsored_events_link="sponsoredEvents",
    # Campaigns this partner is named on (reverse of COutreachCampaign.partnerProfiles) — CM-5.
    sponsored_campaigns_link="sponsoredCampaigns",
    # Reuse the existing date field — advanced on outbound email / recorded session.
    last_contact_attr="lastContacted",
    last_contact_type="date",
    contact_cadence_attr="partnerContactCadence",
    contact_start_attr="partnershipStartDate",
    discussion_enabled=True,
    create_spec=CreateSpec(
        button_label="+ Add partner",
        title="Add a partner",
        group_label="Partnership",
        company_type="Partner",
        contact_type="Partner",
        team_name_attr="partner_team_name",
        manager_label="Partner Manager",
        profile_fields=PARTNER_CREATE_FIELDS,
    ),
)

SPONSOR = DomainConfig(
    slug="sponsorsessions",
    # "Funder" is the user-facing word (Doug's rename 2026-07-19); the CRM
    # records and route keep the sponsor naming.
    title="Funder Management",
    subtitle="Review the funders you manage and record sessions.",
    allowed_teams_attr="session_sponsor_allowed_teams_list",
    parent_entity=SPONSOR_PROFILE,
    # "Funder" is the internal word CBM favours (Doug's ruling 2026-07-24 — the
    # terms are interchangeable, funder wins for internal communication). Every
    # label this app authors reads Funder; the CRM entities, the route, the
    # ``Sponsor Session`` type value, the public "Become a Sponsor" form, and
    # Submission Admin's ``sponsor`` form slug deliberately keep the old word.
    parent_label="Funder",
    empty_message="No funders found.",
    session_parent_link="sponsorProfile",
    manager_owned_link="managedSponsors",  # reverse of CSponsorProfile.cBMSponsorManager
    parent_manager_link="cBMSponsorManager",
    # Additional managers (v0.251.0): CSponsorProfile.additionalManagers <->
    # CMentorProfile.comanagedSponsors, feature-detected per request.
    supports_comentor=True,
    comanager_link="additionalManagers",
    manager_comentor_link="comanagedSponsors",
    comanager_word="additional manager",
    manager_role_label="Funder Manager",
    comanager_role_label="Additional manager",
    parent_sessions_link="sponsorSessions",
    parent_contacts_link="sponsorContacts",
    primary_contact_id_attr="sponsorContactId",
    company_fk="sponsorCompanyId",
    manager_team_attr="sponsor_manager_team_name",
    default_session_type="Sponsor Session",
    # The sponsor grid lists ALL sponsors the user's ACL can read (not just the
    # ones they manage) — every sponsor-team member works the shared list
    # (Doug's ruling 2026-07-20, the partner-domain precedent). This also means
    # the list never reads CMentorProfile, which the sponsor team's role may
    # not be granted.
    list_all=True,
    list_select=(
        "name,sponsorCompanyName,sponsorCompanyId,sponsorContactName,"
        "sponsorContactId,cBMSponsorManagerName,cBMSponsorManagerId,"
        "lastContacted,createdAt"
    ),
    list_columns=(
        Column("name", "Funder", "name"),
        # Last contact date sits just before the company column (Doug's request
        # 2026-07-25 — the funder grid has no status column, so this mirrors the
        # partner grid's status→lastContact→company position).
        # Ruling 67 (10-20-26): the funder status, the partner grid's status
        # column's twin; "—" until the CRM has the field.
        Column("status", "Funder status", "funderStatus"),
        Column("lastContact", "Last Contacted", "lastContacted", type="date"),
        Column("company", "Company", "sponsorCompanyName"),
        Column("contact", "Primary contact", "sponsorContactName"),
        # Links to the manager's CMentorProfile pop-up (CBM/personal email
        # compose links there — the quick-email path); "—" when unmanaged.
        Column("mentor", "Funder Manager", "cBMSponsorManagerName"),
    ),
    list_optional_select=("funderStatus",),
    list_contact_key="contact",
    list_contact_id_attr="sponsorContactId",
    # The Funder status column is the list's status (#137): without this the
    # page is told no status key, and the list's Status filter, with its
    # "Not set" choice for funders with no status, is never offered.
    list_status_key="status",
    list_manager_id_attr="cBMSponsorManagerId",
    list_mine_label="My funders",
    list_company_key="company",
    list_company_aggregate=(("Account", "sponsorCompanyId"),
                            ("CSponsorProfile", "id")),
    detail_select=(
        "name,sponsorCompanyName,sponsorCompanyId,"
        "sponsorContactName,sponsorContactId,"
        "cBMSponsorManagerName,cBMSponsorManagerId,"
        "totalContribution,totalContributionCurrency,"
        "lastContribution,lastContacted,description,createdAt"
    ),
    detail_fields=(
        Column("company", "Company", "sponsorCompanyName"),
        Column("primaryContact", "Primary contact", "sponsorContactName"),
    ),
    # Persistent facts, same ruling as the partner rail (an empty slot renders
    # "—" rather than vanishing).
    # Ruling 67: the funder status, a picker on the Overview like the
    # engagement's and the partner's; read and shown only once the CRM has it.
    status_edit_attr="funderStatus",
    history_tab=True,
    detail_optional_select=("funderStatus", "funderContactCadence"),
    overview_items=(
        OverviewItem("Funder status", "funderStatus", "badge", section="key", always=True),
        # single "Company" link — the funder profile + the company Account are
        # one org; the pop-up aggregates both.
        OverviewItem("Company", "sponsorCompanyName", "text", section="key",
                     aggregate=(("Account", "sponsorCompanyId"),
                                ("CSponsorProfile", "id")), always=True),
        OverviewItem("Industry", "_companyIndustry", "text", section="key", always=True),
        OverviewItem("Primary contact", "sponsorContactName", "text", section="key",
                     link_entity="Contact", id_attr="sponsorContactId", always=True),
        OverviewItem("Funder Manager", "cBMSponsorManagerName", "text", section="key",
                     link_entity="CMentorProfile", id_attr="cBMSponsorManagerId", always=True),
        # The partner rail's Contact cadence, its twin; left out until the CRM has it.
        OverviewItem("Contact cadence", "funderContactCadence", section="activity", always=True),
        OverviewItem("Total contribution", "totalContribution", "currency", section="activity", always=True),
        OverviewItem("Last contribution", "lastContribution", "date", section="activity", always=True),
        OverviewItem("Last contacted", "lastContacted", "date", section="activity", always=True),
    ),
    overall_notes_attr="description",
    overall_notes_label="Funder Notes",
    overall_notes_type="longtext",
    details_entities=(
        ("Funding", "CSponsorProfile", "id"),  # the funder record itself, first
        ("Company", "Account", "sponsorCompanyId"),
    ),
    contacts_label="Funder Contacts",
    contacts_show_role=False,
    contacts_show_agreements=False,
    primary_contact_settable=True,
    company_link_editable=True,
    company_industry_fact=True,
    # The funder ledger (prds/funder-contributions-plan.md): the Contributions
    # tab + endpoints, reading the CRM-built CContribution entity through the
    # parent's sponsorContributions link. Donor links on a new contribution
    # default from the funder's company + primary contact.
    contributions_link="sponsorContributions",
    contributions_parent_fk="sponsorProfileId",
    contributions_donor_account_attr="sponsorCompanyId",
    contributions_donor_contact_attr="sponsorContactId",
    # The grant book (prds/grant-management-plan.md): the Grants tab + endpoints,
    # reading CGrant through the funder's ``grants`` reverse link. Dark until
    # ``grants_enabled`` is on AND the CRM has the entities.
    grants_link="grants",
    grants_parent_fk="sponsorProfileId",
    # Events this funder sponsors (reverse of CEvent.sponsorProfiles).
    sponsored_events_link="sponsoredEvents",
    # Campaigns naming this funder (reverse of COutreachCampaign.funderProfiles) — ruling 57.
    sponsored_campaigns_link="sponsoredCampaigns",
    # Reuse the existing date field — advanced on outbound email / recorded session.
    last_contact_attr="lastContacted",
    last_contact_type="date",
    contact_cadence_attr="funderContactCadence",
    discussion_enabled=True,
    create_spec=CreateSpec(
        # "Funder" is this app's word; the CRM records stay CSponsorProfile and
        # the new Account is typed "Sponsor" — the live cCompanyType option.
        button_label="+ Add funder",
        title="Add a funder",
        group_label="Funding",
        company_type="Sponsor",
        contact_type="Sponsor",
        team_name_attr="sponsor_team_name",
        manager_label="Funder Manager",
        profile_fields=SPONSOR_CREATE_FIELDS,
    ),
)

DOMAINS: dict[str, DomainConfig] = {d.slug: d for d in (MENTOR, PARTNER, SPONSOR)}
