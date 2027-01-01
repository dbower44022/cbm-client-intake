"""FastAPI routes for a Session Management domain (``/{slug}/api``).

:func:`make_router` builds one router per domain from a
:class:`sessions.config.DomainConfig`. All three share this code; only the
config differs. Uses the shared staff session (sign in once at the portal),
gated per request to the domain's team (admins always pass). All reads/writes
run as the logged-in user, so EspoCRM enforces their ACL.
"""

from __future__ import annotations
from core.branding import abbr

import asyncio
import logging
import time
from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from assignments.auth import clear_session, current_user, is_member, session_expired, team_requirement
from assignments.espo_user import client_for
from core import action_log, assignment_declines, contact_details, history
from core.stream import post_stream_note
from core.admin_client import admin_client_factory
from comms import service as comms_service
from comms import templates as comms_templates
from core.config import get_settings
from core.espo import EspoError, forbidden_hint, validation_message
from core.gdrive import DriveError
from core.gmail import GmailError
from docs import grants as doc_grants
from docs import service as docs_service

from . import details as details_svc
from . import manager_access
from . import outside_invitees
from . import service
from .config import CONTRIBUTION_FIELDS, DELIVERABLE_FIELDS, GRANT_FIELDS, DomainConfig

log = logging.getLogger("cbm_intake.sessions")


def _system_client(settings):
    """The org-wide API-key CRM client (None in dry-run / keyless deploys).

    Used for the partner / funder Events tab's COUNTS, and since v0.249.2
    for the engagement Events tab's rollup after the user's own read of the
    engagement's contacts (Doug's ruling 2026-10-11). The counts are
    non-sensitive aggregates (events are not confidential — ruling D4 — and
    a registration count names nobody). The Partner Manager and Sponsor
    Manager roles hold no access to events, registrations or engagements
    (read live on crm-test 2026-10-07), so computed as the user the tab
    would 403 or show "—" everywhere. The directory's availability aggregate
    and the analytics system metrics take the same route. The user's OWN
    read of the parent record still gates the tab.

    The partner's Referred Clients tab reads its rows with it too, after the
    same gate (Doug's ruling 150.2, 12-29-26): the clients' names, statuses,
    mentors, main contacts and numbers of sessions, never their records.
    """
    from core.espo import EspoClient

    if settings.espo_dry_run or not settings.espo_api_key:
        return None
    return EspoClient(
        settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds
    )


async def _resources_offered() -> bool:
    """Whether clients can be sent a link to the resources here (#158, task 8)."""
    from resources import client

    return await client.offered(get_settings())


# --- duplicate-save protection for session creates -------------------------
# The staff tools had no equivalent of the intake forms' ``submission_token``:
# a save that LOOKED like it failed (a slow request with no feedback, or a
# post-create read error reported as "Could not create session") could be saved
# again and silently create a second identical CSession. On 2026-07-17 that put
# three byte-identical Completed sessions on one engagement, 44s and 2s apart.
#
# The editor now also guards re-entry client-side, but that cannot cover a
# genuine retry (lost response, reload, impatient second tab), so the create is
# idempotent per (domain, user, parent, token): the frontend mints one token
# when it opens a NEW-session editor and sends it with every save attempt of
# that editor. The per-key lock makes a CONCURRENT second submit wait for the
# first and then take its result, rather than racing past the cache check.
#
# In-memory is sufficient: both deployed apps run a single web instance
# (``instance_count: 1``), and the window that matters is seconds. A redeploy
# clears it, which only re-opens the duplicate window for saves in flight at
# that moment. Mirrors the storeless idempotency path in ``core/app.py``.
_CREATE_TOKEN_TTL = 900.0  # seconds
_recent_creates: dict[str, tuple[float, str]] = {}  # key -> (stamped_at, session id)
_create_locks: dict[str, tuple[float, asyncio.Lock]] = {}
_locks_guard = asyncio.Lock()


def _prune_create_tokens(now: float) -> None:
    """Drop idempotency entries older than the TTL (keeps both maps bounded)."""
    for key, (stamped, _) in list(_recent_creates.items()):
        if now - stamped > _CREATE_TOKEN_TTL:
            _recent_creates.pop(key, None)
    for key, (stamped, _) in list(_create_locks.items()):
        if now - stamped > _CREATE_TOKEN_TTL:
            _create_locks.pop(key, None)


async def _create_token_lock(key: str) -> asyncio.Lock:
    """The lock for one idempotency key, created on first use."""
    async with _locks_guard:
        entry = _create_locks.get(key)
        if entry is None:
            entry = (time.monotonic(), asyncio.Lock())
            _create_locks[key] = entry
        return entry[1]


class FeedbackSendIn(BaseModel):
    """Send feedback survey (rulings FS1 to FS4): the client contact to ask,
    the mentor's optional personal note, and the pop-up's own token, which
    makes a second press or a retry the same send."""
    contactId: str = ""
    note: str = ""
    token: str = ""


class ResourcesLinkIn(BaseModel):
    """Send resources link (#158, task 8): the client contact, what the
    pop-up showed (``mark``), and the pop-up's own ``press``, which makes a
    second press the same send."""
    contactId: str = ""
    mark: str = ""
    press: str = ""


def _fb_to(result: dict) -> str:
    """Who a feedback survey went to, as one value for the action log."""
    name, address = result.get("toName") or "", result.get("toAddress") or ""
    return f"{name} <{address}>" if name and address else (name or address)


def _fb_answer(result: dict) -> dict:
    """What the page is told after a send or a reminder: never the link."""
    return {"status": "sent", "already": bool(result.get("already")),
            "toName": result.get("toName") or "", "toAddress": result.get("toAddress") or "",
            "until": result.get("until"), "warning": result.get("warning") or ""}


class EvaluationSendIn(BaseModel):
    """Send Evaluation (Business Evaluation phase 2): the chosen area keys."""
    areas: list[str] = []


class EvaluationReportIn(BaseModel):
    """Save the reviewed report (Business Evaluation phase 4): the new HTML,
    and the reviewed report as the reviewer opened it (``base``), so a save
    over someone else's newer one is refused."""
    html: str = ""
    base: Optional[str] = None


class EvaluationReviewSessionIn(BaseModel):
    """Link a session of the engagement as a round's review session."""
    sessionId: str = ""


class EvaluationReleaseIn(BaseModel):
    """Release one area (phase 5): the action items the client agreed to,
    each ``{title, reason, ownerId, due (YYYY-MM-DD), priority, timeHorizon}``."""
    items: list[dict] = []


class ActionItemStatusIn(BaseModel):
    """Mark an action item Open, Done or Dropped."""
    status: str = ""


class SessionIn(BaseModel):
    changes: dict = {}
    # Contact ids for the session's attendees. None => leave attendees unchanged
    # (on edit); [] => clear them. Sent by the frontend attendee picker.
    attendees: Optional[list[str]] = None
    # True = the user declined the automatic calendar invite in the pre-save
    # prompt (new Scheduled sessions only) — save the session, skip the event.
    skipCalendar: bool = False
    # True = the user declined calendar invitations for the AUTO-CREATED
    # follow-up session (a Completed save with a future "Next session" date
    # books the agreed next meeting — see service._maybe_create_follow_up).
    # The follow-up session is created either way.
    skipFollowUpInvite: bool = False
    # Idempotency key for a CREATE: one token per open new-session editor, sent
    # with every save attempt of that editor, so a retry returns the session
    # already created instead of making a second one. Ignored on update.
    submissionToken: Optional[str] = None
    # Session invitations (#140; read only where SESSION_INVITATIONS is on and
    # the CRM has the invitation fields). ``invitation`` is the member's
    # choice: "send", "withoutNotifying" or "withoutInviting"; None = the page
    # sent none, which keeps the behaviour before the feature.
    # ``invitationMessage`` is the "Message to invitees"; None = not sent.
    invitation: Optional[str] = None
    invitationMessage: Optional[str] = None
    # The id of an entry already in the member's own Google Calendar, on a
    # CREATE only (#178): the session is tied to it and nothing is sent.
    # Ignored while CALENDAR_REMINDERS is off, and on an update.
    calendarEntryId: Optional[str] = None
    # The transcript choice (#140, task 6; ruling SI7): true = Transcribe this
    # meeting, false = Do not transcribe this meeting, None = no choice made.
    meetingTranscribed: Optional[bool] = None


class InvitationPreviewIn(BaseModel):
    """What the session form holds now, for the Send invitation / Send update
    pop-up (#140). ``sessionId`` for a saved session, ``parentId`` for a new
    one; ``attendees`` None = as stored; ``timeZone`` an IANA name, so a
    changed time is put into words in the member's own time."""
    sessionId: Optional[str] = None
    parentId: Optional[str] = None
    changes: dict = {}
    attendees: Optional[list[str]] = None
    invitationMessage: Optional[str] = None
    timeZone: str = ""


class InvitationSendIn(BaseModel):
    """Send a session's invitation now (#140). ``invitationMessage`` None =
    the message as stored (or the standard message for a first invitation).
    ``meetingTranscribed`` the transcript choice (ruling SI7), as on a save."""
    invitationMessage: Optional[str] = None
    meetingTranscribed: Optional[bool] = None


class CoMentorIn(BaseModel):
    mentorProfileId: str


class InlineImageIn(BaseModel):
    """An image pasted into a notes editor, uploaded as an EspoCRM Inline
    Attachment (the base64-JSON photo-upload pattern — small images only, the
    service caps the size)."""
    filename: str = "pasted-image"
    contentType: str
    dataBase64: str
    field: str = "sessionNotes"
    # Empty = a CSession notes field (the original case). A Details-tab editor
    # names its own entity instead; the router validates the pair against the
    # domain's entity allowlist and live metadata before any upload.
    entity: str = ""


class ContributionIn(BaseModel):
    changes: dict = {}


class GrantIn(BaseModel):
    """A grant or deliverable editor's changed fields. The server whitelists
    against the feature-detected spec, so anything else is dropped."""

    changes: dict = {}


class RecordCreateIn(BaseModel):
    """The Add-partner / Add-funder form's values, keyed by the field names in
    ``service.create_field_spec`` (anything else is dropped server-side)."""

    changes: dict = {}


class DetailsSaveIn(BaseModel):
    changes: dict = {}


class CommentIn(BaseModel):
    body: str


class IncludeIn(BaseModel):
    gmailThreadId: str


class UnreadIn(BaseModel):
    # The record ids currently on the grid — the frontend posts exactly what's
    # visible, so the unread map matches the page (works for list_all domains
    # whose grid isn't profile-scoped). Capped server-side.
    recordIds: list[str] = []


class SendIn(BaseModel):
    to: list[str] = []
    cc: list[str] = []
    bcc: list[str] = []
    subject: str = ""
    body: str = ""
    replyToCommunicationId: Optional[str] = None
    # True after the user confirms sending to an address that isn't one of the
    # record's contacts (the server refuses otherwise).
    allowUnknownRecipients: bool = False
    # Each: {"espoId": …} (a template-attachment chip, bytes fetched from the
    # CRM at send time) or {"filename","contentType","dataBase64"} (a local
    # upload). See comms.service.resolve_attachments.
    attachments: list[dict] = []


class TemplateParseIn(BaseModel):
    # {Person.*} resolution hint — normally the compose dialog's first
    # recipient; the record itself is the {Parent.*} context (from the URL).
    emailAddress: str = ""




class AddressIn(BaseModel):
    address: str


# One action on a contact's details (#136, task 4). The model moved to
# core/contact_detail_lists.py in task 8, unchanged, so every application's
# endpoints take the same body.
from core.contact_detail_lists import ContactDetailIn  # noqa: E402


class RecordContactIn(BaseModel):
    """End on this record, or make a former contact active again (#136,
    task 5). The date the member set (ruling CD12) as YYYY-MM-DD; not sent,
    it is today. ``newPrimaryId`` names who becomes the record's primary
    contact when the primary contact is ended."""

    endDate: Optional[str] = None       # may be after today: a planned end (CD13); "" removes one
    startDate: Optional[str] = None
    newPrimaryId: str = ""


class ContactAddIn(BaseModel):
    """Add a contact to the record: link an existing one (``contactId``) OR
    create a new one from ``changes`` and link it — exactly one of the two.
    ``newCompanyName`` (create path only): find-or-create an Account by that
    name and set it as the new contact's company."""

    contactId: Optional[str] = None
    changes: Optional[dict] = None
    newCompanyName: Optional[str] = None


class OutsideInviteeIn(BaseModel):
    """Find, or make, the Contact of a person invited to one session who is
    not a contact of the record (#140, task 4; rulings SI2 to SI4).
    ``firstName``, ``lastName`` and ``emailAddress`` are all required.
    ``mode``: ``find`` (read only), ``add`` (use the Contact found; make
    nothing) or ``create`` (use the Contact found, else make one from these
    values). ``phoneNumber``, ``accountId`` (a company picked) and
    ``newCompanyName`` (a company confirmed by name) are optional and used
    only for a new Contact."""

    firstName: Optional[str] = None
    lastName: Optional[str] = None
    emailAddress: Optional[str] = None
    phoneNumber: Optional[str] = None
    accountId: Optional[str] = None
    newCompanyName: Optional[str] = None
    mode: str = "find"


class CompanyCreateIn(BaseModel):
    """Create (or reuse) the company Account for the Details tab's Company
    picker. Creating it does NOT link it — the panel's Save writes the link."""

    name: str
    website: Optional[str] = None


class PrimaryContactIn(BaseModel):
    """Designate an already-linked contact as the record's primary contact."""

    contactId: str


# Phase-one detail tabs, common to all three domains. Overview + Sessions +
# Details (full company/contact/profile fields, editable) are built. The
# Communications tab renders an email-inbox grid (UI only — no CRM email data is
# read yet; the CRM email structure is still being designed). Documents lists +
# uploads Google Drive files (DOC-MGMT Phase 1; a "coming soon" panel until
# GDRIVE_DOCS is enabled — config.docsEnabled).
COMMON_DETAIL_TABS = [
    {"key": "overview", "label": "Overview"},
    {"key": "details", "label": "Details"},
    {"key": "sessions", "label": "Sessions"},
    {"key": "communications", "label": "Communications"},
    {"key": "documents", "label": "Documents"},
]

# Shown instead of the domain's empty message when /records returns
# profileFound=false: the user passed the team gate but no CMentorProfile has
# them as its assigned User, so nothing can be scoped to them. Only an
# administrator can create that link (in the CRM), so this one names them.
NO_PROFILE_MESSAGE = (
    f"Your login isn't linked to a {abbr()} Mentor profile yet, so there are no "
    "records to show. Ask an administrator to set your user as the Assigned "
    "User on your profile in the CRM, then Refresh."
)


def _detail_tabs(
    cfg: DomainConfig, *, analytics: bool = False, grants: bool = False, resources: bool = False
) -> list[dict]:
    """The domain's tab bar: the common tabs, plus Contributions (sponsor) or
    Referred Clients (partner) inserted right after Sessions on a domain that
    enables them. The two are on different domains, so the ordering never
    collides.

    ``analytics`` appends the record's Analytics tab (Phase E) — the domain's
    parent entity (engagement / partner / funder) is a supported record scope on
    every domain, so this follows the app-level flag rather than a per-domain
    one. It goes last: it's a review surface, not part of the working flow."""
    tabs = list(COMMON_DETAIL_TABS)
    idx = next((i for i, t in enumerate(tabs) if t["key"] == "sessions"), len(tabs) - 1)
    if cfg.contributions_link:
        tabs.insert(idx + 1, {"key": "contributions", "label": "Contributions"})
    # Grants sit next to the money they are attached to. The flag is only half
    # the gate — the tab's own load asks the CRM whether the entities exist, so
    # switching the setting on before the CRM build lands shows an explanatory
    # panel rather than a broken tab.
    if grants and cfg.grants_link:
        tabs.insert(idx + 2 if cfg.contributions_link else idx + 1,
                    {"key": "grants", "label": "Grants"})
    if cfg.referred_clients_link:
        tabs.insert(idx + 1, {"key": "referredClients", "label": "Referred Clients"})
    if cfg.events_tab:
        tabs.insert(idx + 1, {"key": "events", "label": "Events"})
    # Resources (#158, task 8): the last of the engagement's own work tabs.
    if resources and cfg.resources_tab:
        tabs.insert(idx + 1, {"key": "resources", "label": "Resources"})
    # Feedback surveys (phases 8 and 9): after Evaluations (else after
    # Sessions), Client Management only, while FEEDBACK_SURVEYS is on. Inserted
    # first so Evaluations, inserted at the same place next, comes before it.
    if cfg.feedback_tab and get_settings().feedback_surveys:
        tabs.insert(idx + 1, {"key": "feedback", "label": "Feedback"})
    # Business Evaluation phase 2: right after Sessions, Client Management only,
    # and only while BUSINESS_EVALUATION is on (read per request).
    if cfg.evaluations_tab and get_settings().business_evaluation:
        tabs.insert(idx + 1, {"key": "evaluations", "label": "Evaluations"})
    # Phase B — a partner's / funder's events. Placed just before Communications
    # so it follows whatever money-and-referral tabs the domain carries.
    if cfg.sponsored_events_link:
        comms = next((i for i, t in enumerate(tabs) if t["key"] == "communications"),
                     len(tabs))
        tabs.insert(comms, {"key": "sponsoredEvents", "label": "Events"})
    # CM-5 — the campaigns a partner is named on, right after its events.
    if cfg.sponsored_campaigns_link and get_settings().campaigns_enabled:
        comms = next((i for i, t in enumerate(tabs) if t["key"] == "communications"),
                     len(tabs))
        tabs.insert(comms, {"key": "sponsoredCampaigns", "label": "Campaigns"})
    if analytics:
        tabs.append({"key": "analytics", "label": "Analytics"})
    # Last of all: a review surface for the domain's own team (plan § 4.5).
    if cfg.history_tab and history.history_on():
        tabs.append({"key": "history", "label": "History"})
    return tabs


def make_router(cfg: DomainConfig) -> APIRouter:
    router = APIRouter(prefix=f"/{cfg.slug}/api", tags=[cfg.slug])

    def _allowed_teams() -> list[str]:
        return getattr(get_settings(), cfg.allowed_teams_attr)

    def _require_user(request: Request) -> dict:
        """Shared staff session + this domain's team gate (401 = not signed in →
        the frontend sends the user to the portal; 403 = signed in but not on the
        domain's team; admins always pass)."""
        user = current_user(request)
        if not user:
            raise HTTPException(status_code=401, detail="Not authenticated.")
        teams = _allowed_teams()
        if not is_member(user, teams):
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Your account is not authorized to use {cfg.title} "
                    f"(requires {team_requirement(teams)})."
                ),
            )
        return user

    def _crm_failure(request: Request, exc: EspoError, message: str) -> HTTPException:
        if session_expired(exc):
            clear_session(request)
            return HTTPException(status_code=401, detail="Your session has expired — please sign in again.")
        actor = (current_user(request) or {}).get("userName", "?")
        log.warning("%s (%s, user=%s): %s", message, cfg.slug, actor, exc)
        # A CRM validation rejection is the caller's data, not a server fault —
        # answer with a readable 400 naming the field, never a raw 502/504.
        friendly = validation_message(exc)
        if friendly:
            return HTTPException(status_code=400, detail=friendly)
        # A CRM permission rejection is the user's ACL, not a server fault either
        # — surface it as a readable 403 (found live 2026-07-15: a mentor without
        # the Contact create grant got a blank 502→edge 504 from + Add).
        if service._is_forbidden(exc):
            hint = forbidden_hint(exc)
            return HTTPException(
                status_code=403,
                detail=(
                    f"{message}: your CRM role is missing {hint} — "
                    f"ask {abbr()} staff to grant it."
                    if hint else
                    f"{message}: your account doesn't have permission to do this "
                    f"in the CRM — ask {abbr()} staff if you need it."
                ),
            )
        # A CRM 5xx is EspoCRM's own server-side failure (e.g. a database
        # rejection — a bare "HTTP 500" reached users as an unexplained 504 on
        # 2026-07-24 when oversized notes tripped MySQL's column limit). Say
        # what is known, what is NOT lost, and where the detail lives.
        if service._is_crm_server_error(exc):
            return HTTPException(
                status_code=502,
                detail=(
                    f"{message}: the CRM reported an internal error while "
                    "processing this request. Nothing you typed has been lost — "
                    "it is still in this editor. Please try again; if it keeps "
                    f"failing, tell {abbr()} staff (the CRM server log has the detail)."
                ),
            )
        return HTTPException(status_code=502, detail=f"{message}: {exc}")

    @router.get("/session")
    async def session(request: Request) -> dict:
        user = _require_user(request)
        return {
            "userName": user["userName"],
            "name": user["name"],
            "isAdmin": user["isAdmin"],
            "domain": cfg.slug,
            "title": cfg.title,
            "subtitle": cfg.subtitle,
            "parentLabel": cfg.parent_label,
            # The record's CRM entity — the Analytics tab asks the analytics app
            # for this entity's dashboard scoped to the open record.
            "parentEntity": cfg.parent_entity,
            "columns": [{"key": c.key, "label": c.label, "type": c.type} for c in cfg.list_columns],
            "dateColumn": (
                {"key": cfg.list_date_column[0], "label": cfg.list_date_column[1]}
                if cfg.list_date_column
                else None
            ),
            "statusKey": cfg.list_status_key,
            # Grid one-click status transition (mentor: accept an assigned
            # engagement — Pending Acceptance → Assigned). None = no action.
            "statusAccept": (
                {"from": cfg.list_status_accept[0], "to": cfg.list_status_accept[1]}
                if cfg.list_status_accept
                else None
            ),
            # Decline, Accept's sibling (rulings D1, D8): offered only where
            # Accept is and only on a CRM that has the decline record type.
            "statusDecline": await _decline_offer(),
            # Overview status picker: click the Status badge to change it to any
            # value (mentor domain). None => the badge is read-only.
            "statusEdit": ({"attr": cfg.status_edit_attr} if cfg.status_edit_attr else None),
            # The list's Manager filter (#154): its one choice in words, and
            # the column that names the manager. None => not offered.
            "mine": (
                {"label": cfg.list_mine_label, "managerLabel": cfg.manager_role_label}
                if cfg.list_mine_label
                else None
            ),
            "contactKey": cfg.list_contact_key,
            "companyKey": cfg.list_company_key,
            # Details contacts card: its title and which columns/actions this
            # domain uses (partner/funder drop Role + Agreements and gain
            # "Make primary" — Doug's ruling 2026-07-24).
            "contacts": {
                "label": cfg.contacts_label,
                "showRole": cfg.contacts_show_role,
                "showAgreements": cfg.contacts_show_agreements,
                "primarySettable": cfg.primary_contact_settable,
            },
            "emptyMessage": cfg.empty_message,
            "noProfileMessage": NO_PROFILE_MESSAGE,
            "detailTabs": _detail_tabs(
                cfg,
                analytics=get_settings().analytics_active,
                grants=get_settings().grants_enabled,
                resources=cfg.resources_tab and await _resources_offered(),
            ),
            # True => the Grants tab is mounted (setting on + this domain has a
            # grants link). The tab itself still asks the CRM whether CGrant
            # exists before it renders anything.
            "grantsEnabled": bool(get_settings().grants_enabled and cfg.grants_link),
            "supportsComentor": await service.comanager_link_available(
                cfg, client_for(get_settings(), user)
            ),
            "defaultSessionType": cfg.default_session_type,
            # True => the Communications tab talks to the real endpoints below;
            # false => the frontend keeps its sample-data scaffold.
            "commsEnabled": get_settings().gmail_sync,
            # True => saving a NEW Scheduled session would create a Google
            # Calendar event, so the frontend asks first (create vs. manual).
            "gcalEnabled": get_settings().gcal_events,
            # True => the Documents tab talks to the real endpoints below;
            # false => it shows a "coming soon" placeholder.
            "docsEnabled": get_settings().gdrive_docs,
            # True => the Overview shows the staff-internal Discussion pane
            # (partner + sponsor). Also requires the durable store to be
            # configured; the frontend hides the pane if a comments read 503s.
            "discussionEnabled": cfg.discussion_enabled,
            # Quick add: the grid's "+ Add partner" / "+ Add funder" button.
            # Both the domain's create spec AND the runtime flag are required —
            # the button is absent (not disabled) when the feature is off, since
            # there is nothing the user could do to make it work.
            "createRecord": (
                {"label": cfg.create_spec.button_label, "title": cfg.create_spec.title}
                if cfg.create_spec and get_settings().record_quick_add
                else None
            ),
        }

    @router.post("/logout")
    async def logout(request: Request) -> dict:
        clear_session(request)
        return {"status": "ok"}

    @router.get("/calendar/busy")
    async def calendar_busy(
        request: Request, timeMin: str, timeMax: str, session: str = ""
    ) -> dict:
        """Busy blocks on the signed-in user's OWN Google calendar between two
        UTC stamps (``YYYY-MM-DD HH:MM:SS``) — the session editor's time picker
        shades conflicting slots light red. Purely advisory: a shaded time is
        still selectable (deconflicting is the user's responsibility), and any
        failure degrades to ``available: false`` with no shading — this
        endpoint never errors. ``session`` (optional) = the session being
        edited, so its own event doesn't read as a conflict."""
        user = _require_user(request)
        settings = get_settings()
        from sessions import gcal  # lazy — gcal imports sessions.service

        return await gcal.calendar_busy(
            settings, client_for(settings, user), user["userId"],
            timeMin, timeMax, exclude_session_id=session or None,
        )

    @router.get("/records")
    async def records(request: Request, background: BackgroundTasks) -> dict:
        user = _require_user(request)
        settings = get_settings()
        client = client_for(settings, user)
        try:
            # Which records are the person's own is read beside the list, not
            # after it, and never fails it (#154).
            result, mine = await asyncio.gather(
                service.list_records(cfg, client, user),
                service.managed_by_me(cfg, _system_client(settings), user),
            )
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load records")
        if mine is not None:
            service.mark_mine(result, mine)
        if cfg.slug == "mentorsessions" and result.get("profileFound") is False:
            # Condition 7 (mentor login integrity § 4.2): after the response.
            from integrity.signin import APP_CLIENT_MANAGEMENT, report_no_profile

            background.add_task(report_no_profile, dict(user), APP_CLIENT_MANAGEMENT)
        return result

    @router.get("/fields")
    async def fields(request: Request) -> dict:
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            return {
                "fields": await service.field_spec_live(client),
                "options": await service.field_options(client),
                "required": await service.field_required(client),
                # The acting user's preferred meeting link (Zoom PMI) for new
                # sessions, or None => blank link => the Meet default.
                "defaultMeetingLink": await service.default_meeting_link(
                    client, user["userId"]
                ),
            }
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load field options")

    def _discussion_store(request: Request):
        """The durable store when discussion is enabled AND a database is
        configured, else None. The comment endpoints 503 on None; the detail
        merge just omits ``comments`` (the frontend hides the pane)."""
        if not cfg.discussion_enabled:
            return None
        return getattr(request.app.state, "submission_store", None)

    @router.get("/records/{parent_id}")
    async def record_detail(parent_id: str, request: Request) -> dict:
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            detail = await service.get_detail(cfg, client, parent_id)
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load record")
        # The record read above is the ACL gate; the discussion is a best-effort
        # add-on keyed by (parent entity, id). Never fail the detail over it —
        # if the store is absent the frontend simply hides the pane.
        store = _discussion_store(request)
        if store is not None:
            try:
                detail["comments"] = await store.list_record_comments(
                    cfg.parent_entity, parent_id
                )
            except Exception as exc:  # noqa: BLE001 — discussion is non-load-bearing
                log.warning("discussion read failed (%s/%s): %s", cfg.slug, parent_id, exc)
        return detail

    @router.get("/details/{parent_id}")
    async def details(parent_id: str, request: Request) -> dict:
        """The Details tab: editable field sections for the company, profile, and
        related contacts behind this record."""
        user = _require_user(request)
        settings = get_settings()
        client = client_for(settings, user)
        try:
            result = await details_svc.build_details(cfg, client, parent_id, user.get("userId"))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load details")
        # The record's own public intake link (partner domain): derived here,
        # where the deployment's address is known, never stored on the record.
        if cfg.intake_link_form:
            base = (settings.app_base_url or "").strip() or str(request.base_url)
            result["intakeLink"] = {
                "url": service.intake_referral_link(base, cfg.intake_link_form, parent_id),
                "label": "Client intake link",
            }
        return result

    # Managers reach their own partners and funders (#111, MANAGER_OWN_ACCESS):
    # every place that changes who manages a record brings the managers'
    # stamps and team membership into line, best-effort, and says so in the
    # response. A domain the engine does not serve (Client Management) skips.
    _access_domain = manager_access.domain_for(cfg.parent_entity) is not None
    _manager_attr = service.manager_fk(cfg)

    async def _manager_access(record_id: str, user: dict, previous=()) -> Optional[dict]:
        if not _access_domain:
            return None
        return manager_access.public(await manager_access.sync_record(
            cfg, record_id, previous_profile_ids=[p for p in previous if p],
            actor_id=user["userId"], actor_name=user["name"], app=cfg.title))

    def _attach_access(result: dict, access: Optional[dict]) -> dict:
        if access is not None:
            result["managerAccess"] = access
            said = manager_access.warning(access)
            if said and not result.get("warning"):
                result["warning"] = said
        return result

    # The Details tab only ever edits this domain's configured entities plus
    # the related-contact rows. Without this allowlist the PUT below is a
    # generic write proxy bounded only by the caller's CRM ACL — e.g. a Mentor
    # Team member (whose role carries CMentorProfile edit=all for co-mentor
    # relates) could set mentorStatus on anyone's profile (P0-4, reliability
    # review 2026-07-17).
    _details_put_entities = {e for _, e, _ in cfg.details_entities} | {"Contact"}

    @router.put("/details/{entity}/{record_id}")
    async def save_details(entity: str, record_id: str, body: DetailsSaveIn, request: Request) -> dict:
        user = _require_user(request)
        if entity not in _details_put_entities:
            # 404 (not 403) so probing can't confirm which entity names exist.
            raise HTTPException(status_code=404, detail="Not found")
        client = client_for(get_settings(), user)
        # Partner and Funder Management record every Details save with its
        # old and new values (ruling Q5.4). Client Management does not: it
        # has no History tab, and its saves are a mentor's own (open item 66).
        recorded = cfg.history_tab
        attrs = history.link_attrs(body.changes) if recorded else []
        before = await history.snapshot(client, entity, record_id, attrs) if recorded else {}
        # A new manager picked on the Details tab (#111): who managed it before.
        manager_change = (_access_domain and entity == cfg.parent_entity
                          and bool(_manager_attr) and _manager_attr in body.changes)
        previous_manager = None
        if manager_change:
            try:
                previous_manager = (await client.get(
                    entity, record_id, select=_manager_attr)).get(_manager_attr)
            except EspoError as exc:
                log.warning("details: the previous manager of %s/%s unreadable: %s",
                            entity, record_id, exc)
        try:
            result = await details_svc.save_details(client, entity, record_id, body.changes)
        except service.SessionError as exc:  # a field's own rule, before any write
            raise HTTPException(status_code=400, detail=str(exc))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not save details")
        # Audit: which fields changed (never the values — they may be PII).
        log.info(
            "details saved %s/%s by %s (fields: %s)",
            entity, record_id, user["userName"], ", ".join(sorted(body.changes)) or "-",
        )
        saved = list(result.get("saved") or [])
        if recorded and saved:
            after = await history.snapshot(client, entity, record_id, history.link_attrs(saved))
            moved = history.field_details(before, after, saved)
            if moved:
                labels = await history.field_labels(client, entity)
                names = moved if isinstance(moved, list) else list(moved)
                # The action history only — no stream note: this save posted
                # none before, and a new note on a contact a mentor also reads
                # is a visible change no switch would gate (review 5b).
                await action_log.log_action(
                    app=cfg.title, category=action_log.CAT_RECORD_EDIT,
                    action=action_log.ACT_RECORD_EDITED,
                    parent_type=entity, parent_id=record_id,
                    summary="Saved " + ", ".join(
                        history._label(labels, n) for n in names) + ".",
                    actor_id=user["userId"], actor_name=user["name"],
                    details={"fields": moved},
                )
        if manager_change and _manager_attr in saved:
            _attach_access(result, await _manager_access(record_id, user, [previous_manager]))
            # The Drive grants follow the manager too, as on the CBM contacts
            # card's actions (DOC-09, best-effort; nightly backstop).
            await doc_grants.sync_record_grants_safe(get_settings(), cfg.parent_entity, record_id)
        return result

    @router.get("/records/{parent_id}/history")
    async def record_history(parent_id: str, request: Request) -> dict:
        """The record's History tab (plan § 4.5). Refused on the server for a
        domain without one — Client Management (mentors) never has it, even
        though this router factory serves it too."""
        user = _require_user(request)
        if not cfg.history_tab:
            raise HTTPException(status_code=404, detail="Not found")
        if not history.history_on():
            raise HTTPException(status_code=404, detail="The History tab is not switched on.")
        client = client_for(get_settings(), user)
        try:
            return await history.record_history(client, cfg.parent_entity, parent_id, viewer=user)
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the history")

    @router.get("/contacts")
    async def contacts_search(request: Request, q: str = "") -> dict:
        """Search existing contacts for the add-contact picker (as the user)."""
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            return {"contacts": await details_svc.search_contacts(client, q)}
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not search contacts")

    @router.post("/records/{parent_id}/contacts")
    async def add_contact(parent_id: str, body: ContactAddIn, request: Request) -> dict:
        """Link an existing contact to this record, or create-and-link a new one
        (see sessions.details.link_contact / create_contact for the CRM relations)."""
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            if body.contactId:
                await details_svc.link_contact(cfg, client, parent_id, body.contactId)
                return {"status": "ok"}
            changes = dict(body.changes or {})
            # The company the person chose — picked (accountId) or typed as
            # new (newCompanyName) — is passed apart from the field changes,
            # whose whitelist would drop it (v0.302.1).
            chosen_company = changes.pop("accountId", None) or None
            if body.newCompanyName:
                chosen_company = await comms_service.resolve_company(
                    client, _api_client(get_settings()), body.newCompanyName
                ) or chosen_company
            created = await details_svc.create_contact(
                cfg, client, parent_id, changes, match_client=_api_client(get_settings()),
                company_id=chosen_company,
            )
            return {"status": "ok", "id": created["id"],
                    "matched": bool(created.get("matched")), "name": created.get("name")}
        except service.SessionError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not add the contact")

    # --- A record's contacts have a history (#136, task 5; CD10 to CD12) ------
    # One set of routes for Client, Partner and Funder Management alike, keyed
    # by the domain's own record type and nothing else. Where CONTACT_DETAILS
    # is on and the CRM has the Contact Detail record type, no route here
    # unlinks a contact: Remove is End on this record.

    def _record_contact_failure(request: Request, exc: Exception, what: str) -> HTTPException:
        if isinstance(exc, details_svc.RecordContactRefused):
            return HTTPException(status_code=403, detail=str(exc))
        if isinstance(exc, contact_details.ContactDetailsUnavailable):
            return HTTPException(status_code=409, detail=str(exc))
        if isinstance(exc, (contact_details.ContactDetailError, service.SessionError)):
            return HTTPException(status_code=400, detail=str(exc))
        return _crm_failure(request, exc, what)

    async def _record_contact_action(
        request: Request, parent_id: str, contact_id: str, ended: bool, body: RecordContactIn,
    ) -> dict:
        user = _require_user(request)
        client = client_for(get_settings(), user)
        system = details_svc.detail_system()
        try:
            if not await contact_details.active(system):
                raise contact_details.ContactDetailsUnavailable(
                    "Contact details with a history are not switched on here.")
            if ended:
                result = await details_svc.end_record_contact(
                    cfg, client, system, parent_id, contact_id,
                    user_id=user["userId"], is_admin=bool(user.get("isAdmin")),
                    end_date=body.endDate or None, new_primary_id=body.newPrimaryId or "",
                    actor=user.get("name") or user.get("userName"),
                    cancel_planned=body.endDate == "")
            else:
                result = await details_svc.start_record_contact(
                    cfg, client, system, parent_id, contact_id,
                    user_id=user["userId"], is_admin=bool(user.get("isAdmin")),
                    start_date=body.startDate or None)
        except (contact_details.ContactDetailError, service.SessionError, EspoError) as exc:
            raise _record_contact_failure(
                request, exc, "Could not change this record's contacts")
        when = result.get("endDate") if ended else result.get("startDate")
        log.info("record contact %s: Contact/%s on %s/%s by %s", "ended" if ended else "started",
                 contact_id, cfg.parent_entity, parent_id, user["userName"])
        # The action history, on the record, with old and new values.
        await action_log.log_action(
            app=cfg.title, category=action_log.CAT_CONTACT,
            action=(details_svc.ACT_RECORD_CONTACT_ENDED if ended
                    else details_svc.ACT_RECORD_CONTACT_STARTED),
            parent_type=cfg.parent_entity, parent_id=parent_id,
            summary=details_svc.record_contact_summary(ended, result.get("contactName") or "", when or ""),
            actor_id=user["userId"], actor_name=user["name"],
            details={"contactId": contact_id, "fields": result.get("fields") or {}},
        )
        return result

    @router.post("/records/{parent_id}/contacts/{contact_id}/end")
    async def end_record_contact(
        parent_id: str, contact_id: str, body: RecordContactIn, request: Request
    ) -> dict:
        """End on this record: the contact becomes a former contact, with its
        end date. Nobody is unlinked."""
        return await _record_contact_action(request, parent_id, contact_id, True, body)

    @router.post("/records/{parent_id}/contacts/{contact_id}/start")
    async def start_record_contact(
        parent_id: str, contact_id: str, body: RecordContactIn, request: Request
    ) -> dict:
        """Make a former contact active again: a new entry starts."""
        return await _record_contact_action(request, parent_id, contact_id, False, body)

    @router.delete("/records/{parent_id}/contacts/{contact_id}")
    async def remove_contact(parent_id: str, contact_id: str, request: Request) -> dict:
        """With CONTACT_DETAILS off (or no Contact Detail record type): detach
        the contact from this record, as before (the link only; the contact
        record stays in the CRM). With it on: End on this record, dated
        today. Nothing unlinks a contact then."""
        user = _require_user(request)
        client = client_for(get_settings(), user)
        if await details_svc.contact_lists_on():
            return await _record_contact_action(request, parent_id, contact_id, True, RecordContactIn())
        try:
            await details_svc.unlink_contact(cfg, client, parent_id, contact_id)
            return {"status": "ok"}
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not remove the contact")

    # --- A contact's details: four lists and their actions (#136, task 4) -----
    # One set of routes for Client, Partner and Funder Management alike: none
    # of them reads the domain. Every action goes through the engine
    # (core/contact_details.py), whose first step is the member's own read of
    # the Contact, and is recorded here with its old and new values.

    def _detail_failure(exc: Exception) -> HTTPException:
        """A refusal in the engine's own words: 403 for Remove by a member
        who is not a staff administrator, 409 where the feature is not
        switched on or the CRM has no Contact Detail, else 400."""
        if str(exc) == details_svc.REMOVE_REFUSED:
            return HTTPException(status_code=403, detail=str(exc))
        if isinstance(exc, contact_details.ContactDetailsUnavailable):
            return HTTPException(status_code=409, detail=str(exc))
        return HTTPException(status_code=400, detail=str(exc))

    async def _detail_action(
        request: Request, contact_id: str, action: str, entry_id: str = "",
        body: Optional[ContactDetailIn] = None,
    ) -> dict:
        user = _require_user(request)
        settings = get_settings()
        client = client_for(settings, user)
        try:
            result = await details_svc.contact_list_action(
                client, details_svc.detail_system(), _api_client(settings), contact_id, action,
                entry_id=entry_id, body=body.model_dump() if body else {},
                is_admin=bool(user.get("isAdmin")), user_id=user["userId"],
            )
        except contact_details.ContactDetailError as exc:
            raise _detail_failure(exc)
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not change the contact's details")
        fields = result.get("fields") or {}
        # Audit: what was done and to which kind, never the value (PII).
        log.info("contact detail %s (%s) on Contact/%s by %s", action, result.get("kind"),
                 contact_id, user["userName"])
        if fields or action == "remove":
            # The action history only, on the Contact, as a Details save of a
            # contact is; no stream note (review 5b). Best-effort.
            await action_log.log_action(
                app=cfg.title, category=action_log.CAT_CONTACT,
                action=details_svc.DETAIL_ACTIONS[action][0],
                parent_type="Contact", parent_id=contact_id,
                summary=details_svc.detail_summary(action, result.get("kind") or "", result.get("name") or "",
                                                   result.get("planned") or "", result.get("plannedEnd") or ""),
                actor_id=user["userId"], actor_name=user["name"],
                details={"kind": result.get("kind"), "fields": fields},
            )
        # Ending a company may have ended the person on that company's
        # records too (task 5): each is recorded on its own record.
        for done in result.get("recordsEnded") or []:
            await action_log.log_action(
                app=cfg.title, category=action_log.CAT_CONTACT,
                action=details_svc.ACT_RECORD_CONTACT_ENDED,
                parent_type=done["recordType"], parent_id=done["recordId"],
                summary=details_svc.record_contact_summary(True, result.get("name") or "", done["endDate"]),
                actor_id=user["userId"], actor_name=user["name"],
                details={"contactId": contact_id, "fields": done["fields"]},
            )
        return result

    @router.get("/contacts/{contact_id}/details")
    async def contact_detail_lists(contact_id: str, request: Request) -> dict:
        """A contact's emails, phones, postal addresses and companies, each
        list with its current entries and, apart, its ended ones."""
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            return await details_svc.contact_lists(
                client, details_svc.detail_system(), contact_id, is_admin=bool(user.get("isAdmin")))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the contact's details")

    @router.get("/contactcompanies")
    async def contact_detail_companies(request: Request, q: str = "") -> dict:
        """The company picker of a company entry: the companies the member
        can read whose name contains ``q``."""
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            return {"companies": await details_svc.search_companies(client, q)}
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load companies")

    @router.get("/contacts/{contact_id}/details/{entry_id}/records")
    async def contact_detail_company_records(contact_id: str, entry_id: str, request: Request) -> dict:
        """What ending a company asks about: that company's records on which
        the person is an active contact, each with whether the member may
        change it. A record the member cannot read is counted, never named."""
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            return await details_svc.company_records_for_entry(
                client, details_svc.detail_system(), contact_id, entry_id,
                user_id=user["userId"], is_admin=bool(user.get("isAdmin")))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the company's records")

    @router.post("/contacts/{contact_id}/details")
    async def contact_detail_add(contact_id: str, body: ContactDetailIn, request: Request) -> dict:
        """Add: a new current entry, starting today."""
        return await _detail_action(request, contact_id, "add", body=body)

    @router.put("/contacts/{contact_id}/details/{entry_id}")
    async def contact_detail_correct(
        contact_id: str, entry_id: str, body: ContactDetailIn, request: Request
    ) -> dict:
        """Correct: fix a mistake in place; no history is kept."""
        return await _detail_action(request, contact_id, "correct", entry_id, body)

    @router.post("/contacts/{contact_id}/details/{entry_id}/replace")
    async def contact_detail_replace(
        contact_id: str, entry_id: str, body: ContactDetailIn, request: Request
    ) -> dict:
        """Replace: the old entry ends today and a new one starts today."""
        return await _detail_action(request, contact_id, "replace", entry_id, body)

    @router.post("/contacts/{contact_id}/details/{entry_id}/end")
    async def contact_detail_end(
        contact_id: str, entry_id: str, body: ContactDetailIn, request: Request
    ) -> dict:
        """End: the entry is no longer used; it stays, with its end date."""
        return await _detail_action(request, contact_id, "end", entry_id, body)

    @router.post("/contacts/{contact_id}/details/{entry_id}/primary")
    async def contact_detail_primary(contact_id: str, entry_id: str, request: Request) -> dict:
        """Make primary: this current entry becomes the one written to."""
        return await _detail_action(request, contact_id, "primary", entry_id)

    @router.delete("/contacts/{contact_id}/details/{entry_id}")
    async def contact_detail_remove(contact_id: str, entry_id: str, request: Request) -> dict:
        """Remove: an entry made by mistake is deleted. Staff administrators
        only; anyone else is told so, in words."""
        return await _detail_action(request, contact_id, "remove", entry_id)

    if cfg.company_link_editable:
        # Registered only where the domain owns its company link (partner +
        # funder) — the mentor domain resolves an engagement's company through
        # the client profile, so the route doesn't exist there at all (the
        # primary-contact / contributions precedent).

        @router.post("/records/{parent_id}/company")
        async def create_company(
            parent_id: str, body: CompanyCreateIn, request: Request
        ) -> dict:
            """Find-or-create a company Account for this record's Company picker.

            The link itself is written by the panel's Save, not here — see
            :func:`sessions.details.create_company`.
            """
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            try:
                result = await details_svc.create_company(
                    cfg, client, _api_client(settings), body.name, body.website or "",
                    user_id=user.get("userId") or "",
                )
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not create the company")
            if result["created"]:
                # Only a real create is worth a history entry; reusing a company
                # CBM already knows is not a staff action, it's a lookup.
                await action_log.record_action(
                    client, app=cfg.title, category=action_log.CAT_CONTACT,
                    action=action_log.ACT_COMPANY_CREATED,
                    parent_type=cfg.parent_entity, parent_id=parent_id,
                    summary=f"Company {result['name']} created.",
                    actor_id=user["userId"], actor_name=user["name"], details=result,
                )
            return result

    if cfg.parent_entity == "CEngagement":
        # A mentor refers the client to a partner (prds/partner-association-plan.md,
        # decision 5). The mentor's own read of the engagement is the gate; the
        # association is written under the org-wide key, as every one is.

        async def _engagement_for(request: Request, parent_id: str) -> tuple[dict, dict]:
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                eng = await client.get("CEngagement", parent_id,
                                       select="id,name,clientOrganizationId,primaryEngagementContactId")
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not read the engagement")
            if not eng or not eng.get("id"):
                raise HTTPException(status_code=404, detail="That engagement could not be found.")
            return user, eng

        @router.get("/records/{parent_id}/partnerties")
        async def partner_ties(parent_id: str, request: Request) -> dict:
            """The partners and funders associated with the client's company
            (else its primary contact), and the partners a mentor can refer to."""
            from core import partner_links

            _user, eng = await _engagement_for(request, parent_id)
            api = _api_client(get_settings())
            if api is None or not await partner_links.available(api):
                return {"available": False, "ties": [], "partners": []}
            holder = (("companyId", eng["clientOrganizationId"]) if eng.get("clientOrganizationId")
                      else ("contactId", eng.get("primaryEngagementContactId")))
            try:
                ties = [] if not holder[1] else (await api.list(
                    partner_links.ENTITY, where=[{"type": "equals", "attribute": holder[0], "value": holder[1]}],
                    select=partner_links.SELECT, max_size=200, order_by="associatedAt", order="desc")).get("list") or []
                partners = (await api.list(partner_links.PARTNER, select="id,name", max_size=200,
                                           order_by="name", order="asc")).get("list") or []
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not read the partner associations")
            return {"available": True, "partners": [{"id": p["id"], "name": p.get("name") or p["id"]} for p in partners],
                    "ties": [{"id": t["id"], "reason": t.get("reason"),
                              "why": partner_links.REASON_WORDS.get(t.get("reason") or "", t.get("reason") or ""),
                              "partner": t.get("partnerProfileName"), "funder": t.get("sponsorProfileName"),
                              "event": t.get("eventName"), "person": t.get("contactName"),
                              "at": t.get("associatedAt")} for t in ties]}

        @router.post("/records/{parent_id}/partnerreferral")
        async def partner_referral(parent_id: str, request: Request) -> dict:
            from core import partner_links

            user, eng = await _engagement_for(request, parent_id)
            body = await request.json()
            partner_id = str((body or {}).get("partnerId") or "").strip()
            if not partner_id:
                raise HTTPException(status_code=400, detail="Choose the partner the client was referred to.")
            api = _api_client(get_settings())
            if api is None or not await partner_links.available(api):
                raise HTTPException(status_code=400, detail=(
                    "This CRM does not record partner referrals yet (partner-association-crm-handoff.md)."))
            try:
                partner = await api.get(partner_links.PARTNER, partner_id, select="id,name")
            except EspoError:
                partner = None
            if not partner or not partner.get("id"):
                raise HTTPException(status_code=400, detail="That partner could not be found.")
            if not (eng.get("clientOrganizationId") or eng.get("primaryEngagementContactId")):
                raise HTTPException(status_code=400, detail=(
                    "This engagement names neither a company nor a primary contact to associate."))
            assoc_id = await partner_links.on_mentor_referral(api, partner_id=partner_id, engagement=eng)
            if not assoc_id:
                raise HTTPException(status_code=502, detail="The referral could not be recorded — try again.")
            await action_log.record_action(
                client_for(get_settings(), user), app=cfg.title, category=action_log.CAT_CONTACT,
                action=action_log.ACT_PARTNER_REFERRAL,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"Referred to the partner {partner.get('name')}.",
                actor_id=user["userId"], actor_name=user["name"],
                details={"partnerId": partner_id, "associationId": assoc_id},
            )
            return {"ok": True, "associationId": assoc_id, "partner": partner.get("name")}

    if cfg.primary_contact_settable:
        # Registered only where the domain owns its primary contact (partner +
        # funder) — the mentor domain's comes from intake, so the route doesn't
        # exist there at all (the contributions/accept precedent).

        @router.post("/records/{parent_id}/primarycontact")
        async def set_primary_contact(
            parent_id: str, body: PrimaryContactIn, request: Request
        ) -> dict:
            """Designate a related contact as this record's primary contact."""
            user = _require_user(request)
            client = client_for(get_settings(), user)
            pc_attrs = history.link_attrs([cfg.primary_contact_id_attr])
            before = await history.snapshot(client, cfg.parent_entity, parent_id, pc_attrs)
            try:
                result = await service.set_primary_contact(
                    cfg, client, parent_id, body.contactId,
                    actor=user.get("name") or user.get("userName"),
                )
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not set the primary contact")
            if result.get("changed"):
                await action_log.log_action(
                    app=cfg.title, category=action_log.CAT_CONTACT,
                    action=action_log.ACT_PRIMARY_CONTACT_SET,
                    parent_type=cfg.parent_entity, parent_id=parent_id,
                    summary=f"Primary contact set to {result.get('contactName')}.",
                    actor_id=user["userId"], actor_name=user["name"],
                    details={**result, "fields": history.field_details(
                        before, await history.snapshot(client, cfg.parent_entity, parent_id, pc_attrs),
                        [cfg.primary_contact_id_attr])},
                )
            return result

    if cfg.create_spec:
        # Quick add (Doug's request 2026-08-12) — registered ONLY on a domain
        # with a create spec (partner + funder), the contributions precedent, so
        # the mentor router never carries these routes at all. The runtime flag
        # is checked per request rather than at registration, so /setup can turn
        # the feature on and off without a redeploy (a boot-read flag can't).

        def _require_quick_add() -> None:
            if not get_settings().record_quick_add:
                raise HTTPException(
                    status_code=503,
                    detail=f"Adding a new {cfg.parent_label.lower()} isn't enabled yet.",
                )

        @router.get("/createfields")
        async def create_fields(request: Request) -> dict:
            """The Add form: its field spec, live enum options and the manager
            picker (defaulting to the caller's own mentor profile)."""
            user = _require_user(request)
            _require_quick_add()
            client = client_for(get_settings(), user)
            try:
                managers = await service.manager_options(cfg, client, user["userId"])
                return {
                    "title": cfg.create_spec.title,
                    "fields": service.create_field_spec(cfg),
                    "options": await service.create_field_options(cfg, client),
                    **managers,
                }
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the form")

        @router.get("/createcompanies")
        async def create_companies(request: Request) -> dict:
            """Every company, for the Add form's Company picker (v0.254.0) —
            read under the org-wide API client, as the company match is, so
            a team-read role sees the companies it does not yet own."""
            _require_user(request)
            _require_quick_add()
            try:
                return {
                    "companies": await service.quick_add_company_options(
                        _api_client(get_settings())
                    )
                }
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load companies")

        @router.post("/records")
        async def create_record(body: RecordCreateIn, request: Request) -> dict:
            """Create a new partner / funder — Account → Contact → profile."""
            user = _require_user(request)
            _require_quick_add()
            settings = get_settings()
            client = client_for(settings, user)
            try:
                result = await service.create_record(
                    cfg, client, _api_client(settings), body.changes,
                    user_id=user["userId"],
                )
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(
                    request, exc, f"Could not create the {cfg.parent_label.lower()}"
                )
            await action_log.record_action(
                client, app=cfg.title, category=action_log.CAT_RECORD_EDIT,
                action=action_log.ACT_RECORD_CREATED,
                parent_type=cfg.parent_entity, parent_id=result["id"],
                summary=f"{cfg.parent_label} {result['name']} created.",
                actor_id=user["userId"], actor_name=user["name"], details=result,
            )
            return _attach_access(result, await _manager_access(result["id"], user))

    @router.get("/peek/{entity}/{record_id}")
    async def peek(entity: str, record_id: str, request: Request) -> dict:
        """Pop-up detail for a linked contact / company / client on the Overview."""
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            return await service.peek(client, entity, record_id)
        except service.SessionError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load details")

    if cfg.list_status_accept:

        @router.post("/records/{parent_id}/accept")
        async def accept_record(parent_id: str, request: Request) -> dict:
            """The grid's accept action: Pending Acceptance → Assigned, written
            as the signed-in user. 400 (nothing written) when the engagement has
            already moved on — the frontend reloads the grid."""
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                result = await service.accept_engagement(
                    cfg, client, parent_id,
                    actor=user.get("name") or user.get("userName"),
                )
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not accept the engagement")
            await action_log.log_action(
                app=cfg.title, category=action_log.CAT_ASSIGNMENT,
                action=action_log.ACT_ENGAGEMENT_ACCEPTED,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"Engagement accepted: {result.get('from')} → {result.get('to')}.",
                actor_id=user["userId"], actor_name=user["name"], details=result,
            )
            return result

    async def _decline_offer() -> Optional[dict]:
        """What the page needs to offer Decline, or None: the mentor domain
        only (where Accept is), and only once the CRM has the record type."""
        if not cfg.list_status_accept or cfg.parent_entity != assignment_declines.ENGAGEMENT:
            return None
        if not await assignment_declines.available(_decline_key()):
            return None
        return {"from": assignment_declines.STATUS_PENDING,
                "to": assignment_declines.STATUS_DECLINED,
                "reasonMax": assignment_declines.REASON_MAX,
                "reasonRequired": assignment_declines.REASON_REQUIRED}

    def _decline_key():
        return assignment_declines.key_client(get_settings())

    if cfg.list_status_accept and cfg.parent_entity == assignment_declines.ENGAGEMENT:

        @router.post("/records/{parent_id}/decline")
        async def decline_record(parent_id: str, request: Request) -> dict:
            """Decline an assignment with a reason (rulings D1 to D4): the
            mentor it was assigned to, at Pending Acceptance. One decline
            record under the org-wide key, then the status as the mentor. 400
            (nothing written) for a refusal; 502 when the record was written
            and the status was not, and the next press resumes."""
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            try:
                body = await request.json()
            except Exception:  # noqa: BLE001 — no body is an empty reason
                body = {}
            reason = (body or {}).get("reason") if isinstance(body, dict) else None
            try:
                # Refused before any CRM read, in the page's own words.
                assignment_declines.clean_reason(reason)
                profile_id = await service.resolve_manager_profile(client, user["userId"])
                result = await assignment_declines.decline(
                    client, _decline_key(), engagement_id=parent_id,
                    profile_id=profile_id, user_id=user["userId"], reason=reason,
                )
            except assignment_declines.DeclineError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not decline the assignment")
            if result.get("status") == "partial":
                raise HTTPException(status_code=502, detail=result["message"])
            if result.get("already"):
                return {k: result[k] for k in ("status", "from", "to", "declineId", "already")}
            actor = user.get("name") or user.get("userName")
            # Value-free (ruling Q5.4): the reason is on the decline record
            # and in the action history, never in the stream a mentor reads.
            await post_stream_note(
                client, cfg.parent_entity, parent_id,
                f"Assignment declined via the session tools{service._by(actor)}. "
                "The reason is kept with the decline.",
            )
            await action_log.log_action(
                app=cfg.title, category=action_log.CAT_ASSIGNMENT,
                action=action_log.ACT_ASSIGNMENT_DECLINED,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"Assignment declined: {result['from']} → {result['to']}.",
                actor_id=user["userId"], actor_name=user["name"],
                details={
                    "from": result["from"], "to": result["to"],
                    "declineId": result.get("declineId"), "resumed": bool(result.get("resumed")),
                    "fields": {
                        "engagementStatus": {"from": result["from"], "to": result["to"]},
                        "declineReason": {"from": None, "to": result.get("reason")},
                    },
                },
            )
            return {k: result.get(k) for k in ("status", "from", "to", "declineId", "resumed")}

    if cfg.status_edit_attr:
        # The Overview status picker (mentor domain): the accept-endpoint
        # precedent — registered ONLY on a domain with an editable status.

        @router.get("/statusoptions")
        async def status_options(request: Request) -> dict:
            """Live status enum options for the Overview picker (CRM = truth)."""
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                options = await service.status_edit_options(cfg, client)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the status list")
            return {"attr": cfg.status_edit_attr, "options": options}

        @router.post("/records/{parent_id}/status")
        async def set_status(parent_id: str, request: Request) -> dict:
            """Change the record's status from the Overview picker, as the
            signed-in user. 400 on an invalid pick (nothing written)."""
            user = _require_user(request)
            client = client_for(get_settings(), user)
            body = await request.json()
            new_status = (body or {}).get("status")
            if not new_status:
                raise HTTPException(status_code=400, detail="No status was chosen.")
            if (new_status == assignment_declines.STATUS_DECLINED
                    and await _decline_offer() is not None):
                # A decline always carries its reason (ruling D2): the picker
                # would set the status with none.
                raise HTTPException(status_code=400, detail=(
                    "To decline an assignment, use Decline in the list of your "
                    "clients. It asks for your reason, which staff need."))
            try:
                result = await service.set_status(
                    cfg, client, parent_id, new_status,
                    actor=user.get("name") or user.get("userName"),
                )
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not change the status")
            if result.get("changed"):
                await action_log.log_action(
                    app=cfg.title, category=action_log.CAT_STATUS,
                    action=action_log.ACT_STATUS_CHANGED,
                    parent_type=cfg.parent_entity, parent_id=parent_id,
                    summary=f"Status changed: {result.get('from')} → {result.get('to')}.",
                    actor_id=user["userId"], actor_name=user["name"],
                    details={**result, "fields": {cfg.status_edit_attr: {
                        "from": result.get("from"), "to": result.get("to")}}},
                )
            return result

    if cfg.referred_clients_link:
        # The Referred Clients tab (partner domain) — registered ONLY on a
        # domain with a referred-clients link (the contributions-endpoint
        # precedent), so the mentor/sponsor routers never have it. Read-only:
        # every client engagement that names this partner as a referring
        # partner, read under the org-wide key once the person's own read of
        # the partner has passed (ruling 150.2; the gate is in the service).
        # The link on a row opens Client Management, so its team gate counts.
        from .config import MENTOR

        @router.get("/records/{parent_id}/referredclients")
        async def referred_clients(parent_id: str, request: Request) -> dict:
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            try:
                result = await service.list_referred_clients(
                    cfg, client, parent_id, system=_system_client(settings),
                    opens_clients=is_member(user, getattr(settings, MENTOR.allowed_teams_attr)))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load referred clients")
            if result is None:
                raise HTTPException(status_code=404, detail="Record not found.")
            return result

    if cfg.feedback_tab:
        # Feedback surveys (phases 8 and 9, decision 3; feedback/views.py and
        # feedback/sending.py). Client Management only; every route answers
        # 404 while FEEDBACK_SURVEYS is off. Reads run as the mentor, so the
        # CRM shows them only the responses stamped with them (read own).
        from feedback import channels as fb_channels
        from feedback import flow as fb_flow
        from feedback import runtime as fb_runtime
        from feedback import service as fb_service
        from feedback import views as fb_views
        from feedback.purpose import surveys as fb_surveys

        def _feedback_on() -> None:
            if not get_settings().feedback_surveys:
                raise HTTPException(status_code=404, detail="Not found.")

        def _fb_stores(request: Request, settings):
            return (fb_runtime.feedback_store(settings),
                    getattr(request.app.state, "survey_store", None)
                    or fb_runtime.survey_store(settings), fb_surveys())

        async def _fb_channel(request: Request, settings, client, user, parent_id: str):
            """The mentor's own mailbox for this engagement. The read as the
            mentor is the access rule: whoever may open the engagement, its
            mentor or a co-mentor, may ask its client for feedback."""
            from core.espo import DryRunEspoClient, EspoClient

            await client.get(cfg.parent_entity, parent_id, select="id")
            api = DryRunEspoClient() if settings.espo_dry_run else EspoClient(
                settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds)
            return await fb_channels.mentor_channel(settings, client, user, cfg=cfg,
                                                    parent_id=parent_id, api_client=api)

        def _fb_refused(exc: "fb_flow.FlowError") -> HTTPException:
            return HTTPException(status_code=exc.status, detail=str(exc),
                                 headers={"X-CBM-Refusal": exc.code or "refused"})

        async def _fb_log(client, user, parent_id: str, *, action: str, summary: str,
                          fields: dict) -> None:
            """Every feedback action is recorded with its values as from and
            to (ruling FS3; the History rule)."""
            await action_log.record_action(
                client, app=cfg.title, category=action_log.CAT_COMMUNICATION, action=action,
                parent_type=cfg.parent_entity, parent_id=parent_id, summary=summary,
                actor_id=user["userId"], actor_name=user["name"],
                details={"survey": fields.pop("_survey", ""), "fields": {
                    k: {"from": None, "to": v} for k, v in fields.items() if v not in ("", None)}})

        @router.get("/records/{parent_id}/feedback")
        async def record_feedback(parent_id: str, request: Request) -> dict:
            _feedback_on()
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            if not await fb_service.entity_available(client):
                return {"available": False, "reason": fb_views.UNAVAILABLE}
            try:
                await client.get(cfg.parent_entity, parent_id, select="id")
                responses = await fb_views.list_responses(client, "engagementId", parent_id)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the feedback")
            store, survey_store, _ = _fb_stores(request, settings)
            sent: list = []
            try:
                sent = await fb_flow.sent_list(settings, store=store, survey_store=survey_store,
                                               engagement_ids=[parent_id], viewer=user,
                                               responses=responses)
            except Exception as exc:  # noqa: BLE001 — the answers still show
                log.warning("feedback: surveys sent for %s not read: %s", parent_id, exc)
            return {"available": True, "responses": responses, "sent": sent,
                    "storeReady": store is not None}

        @router.get("/records/{parent_id}/feedback/send-preview")
        async def record_feedback_preview(parent_id: str, request: Request,
                                          link: str = "") -> dict:
            """Everything the Send feedback survey pop-up shows (ruling FS1).
            It creates nothing: no link, no send row, no action-log row."""
            _feedback_on()
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            store, survey_store, loaded = _fb_stores(request, settings)
            try:
                channel = await _fb_channel(request, settings, client, user, parent_id)
                return await fb_flow.preview(settings, client=client, store=store,
                                             survey_store=survey_store, surveys=loaded,
                                             channel=channel, engagement_id=parent_id,
                                             link_id=link)
            except fb_flow.FlowError as exc:
                raise _fb_refused(exc)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not prepare the feedback survey")

        @router.get("/records/{parent_id}/feedback/{response_id}")
        async def record_feedback_detail(parent_id: str, response_id: str,
                                         request: Request) -> dict:
            _feedback_on()
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            try:
                view = await fb_views.detail(client, response_id)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the response")
            if view["engagementId"] != parent_id:
                raise HTTPException(status_code=404, detail="That response is not on this engagement.")
            # Opening an answer takes "New feedback from …" off the mentor's
            # home page (ruling FS7). Best-effort.
            try:
                store = fb_runtime.feedback_store(settings)
                if store is not None:
                    await store.mark_seen(user["userId"], response_id, "opened")
            except Exception as exc:  # noqa: BLE001
                log.warning("feedback: response %s not marked opened: %s", response_id, exc)
            return view

        @router.post("/records/{parent_id}/feedback/send")
        async def record_feedback_send(parent_id: str, body: FeedbackSendIn,
                                       request: Request) -> dict:
            """Send: the link, the email from the mentor's own mailbox and the
            record of it, together (ruling FS3). The survey's address leaves
            the server only inside the email."""
            _feedback_on()
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            store, survey_store, loaded = _fb_stores(request, settings)
            try:
                channel = await _fb_channel(request, settings, client, user, parent_id)
                result = await fb_flow.send_now(
                    settings, client=client, store=store, survey_store=survey_store,
                    surveys=loaded, channel=channel, engagement_id=parent_id,
                    contact_id=body.contactId, note=body.note, token=body.token)
            except fb_flow.FlowError as exc:
                raise _fb_refused(exc)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not send the feedback survey")
            if not result.get("already"):
                await _fb_log(client, user, parent_id, action=action_log.ACT_FEEDBACK_SENT,
                              summary=f"Mentoring feedback survey sent to "
                                      f"{result['toName'] or result['toAddress']}.",
                              fields={"_survey": result["surveyKey"],
                                      "feedbackSurveySentTo": _fb_to(result),
                                      "personalNote": result["note"],
                                      "openUntil": (result["until"] or "")[:10]})
            return _fb_answer(result)

        @router.post("/records/{parent_id}/feedback/sends/{link_id}/remind")
        async def record_feedback_remind(parent_id: str, link_id: str, body: FeedbackSendIn,
                                         request: Request) -> dict:
            """Send a reminder: the same link again, from the mentor's own
            mailbox (ruling FS4). No link is made."""
            _feedback_on()
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            store, survey_store, loaded = _fb_stores(request, settings)
            try:
                channel = await _fb_channel(request, settings, client, user, parent_id)
                result = await fb_flow.remind(
                    settings, client=client, store=store, survey_store=survey_store,
                    surveys=loaded, channel=channel, engagement_id=parent_id, link_id=link_id,
                    note=body.note, token=body.token)
            except fb_flow.FlowError as exc:
                raise _fb_refused(exc)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not send the reminder")
            if not result.get("already"):
                await _fb_log(client, user, parent_id, action=action_log.ACT_FEEDBACK_REMINDED,
                              summary=f"Feedback survey reminder sent to "
                                      f"{result['toName'] or result['toAddress']}.",
                              fields={"_survey": result["surveyKey"],
                                      "feedbackReminderSentTo": _fb_to(result),
                                      "personalNote": result["note"]})
            return _fb_answer(result)

        @router.post("/records/{parent_id}/feedback/sends/{link_id}/cancel")
        async def record_feedback_cancel(parent_id: str, link_id: str, request: Request) -> dict:
            """Cancel the survey: its link stops working, and a new survey
            may be sent (ruling FS5)."""
            _feedback_on()
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            _, survey_store, _ = _fb_stores(request, settings)
            try:
                await client.get(cfg.parent_entity, parent_id, select="id")
                result = await fb_flow.cancel(settings, survey_store=survey_store,
                                              engagement_id=parent_id, link_id=link_id)
            except fb_flow.FlowError as exc:
                raise _fb_refused(exc)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not cancel the survey")
            who = result["toName"] or result["toAddress"]
            await action_log.record_action(
                client, app=cfg.title, category=action_log.CAT_COMMUNICATION,
                action=action_log.ACT_FEEDBACK_CANCELLED,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"Feedback survey to {who} cancelled.",
                actor_id=user["userId"], actor_name=user["name"],
                details={"survey": result["surveyKey"], "fields": {
                    "feedbackSurveyState": {"from": "Waiting", "to": "Cancelled"},
                    "feedbackSurveySentTo": {"from": _fb_to(result), "to": None}}})
            return {"cancelled": True, "toName": result["toName"]}

    if cfg.resources_tab:
        # The client's link to the resources (#158, task 8;
        # resources/client_link.py). Client Management only. Each route reads
        # the engagement as the mentor first: whoever may open it, its mentor
        # or a co-mentor, may send its client a link and switch one off.
        from resources import client_link as res_link
        from resources.service import Refused as ResourcesRefused

        async def _res(request: Request, parent_id: str, message: str, work) -> dict:
            if not await _resources_offered():
                raise HTTPException(status_code=404, detail="Not found.")
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            try:
                await client.get(cfg.parent_entity, parent_id, select="id")
                return await work(settings, client, user)
            except ResourcesRefused as exc:
                raise HTTPException(status_code=exc.status, detail=exc.detail)
            except EspoError as exc:
                raise _crm_failure(request, exc, message)

        async def _res_log(client, user, parent_id: str, action: str, summary: str, fields: dict) -> None:
            await action_log.record_action(
                client, app=cfg.title, category=action_log.CAT_COMMUNICATION, action=action,
                parent_type=cfg.parent_entity, parent_id=parent_id, summary=summary,
                actor_id=user["userId"], actor_name=user["name"], details={"fields": fields})

        @router.get("/records/{parent_id}/resourcelinks")
        async def record_resource_links(parent_id: str, request: Request) -> dict:
            """The links sent to this client and what they opened (RS21)."""
            async def work(settings, client, user):
                return await res_link.tab(settings, client, user, parent_id)
            return await _res(request, parent_id, "Could not load the client's resources", work)

        @router.get("/records/{parent_id}/resourcelinks/preview")
        async def record_resource_link_preview(parent_id: str, request: Request, contact: str = "") -> dict:
            """What Send resources link shows before it sends. It makes nothing."""
            async def work(settings, client, user):
                return await res_link.preview(settings, client, user, parent_id, contact)
            return await _res(request, parent_id, "Could not prepare the email", work)

        @router.post("/records/{parent_id}/resourcelinks/send")
        async def record_resource_link_send(parent_id: str, body: ResourcesLinkIn, request: Request) -> dict:
            """Send resources link (RS13): the link, and the email from the
            mentor's own mailbox. The link's address leaves the server only
            inside the email."""
            async def work(settings, client, user):
                result = await res_link.send(
                    settings, client, user, cfg, parent_id, contact_id=body.contactId, mark=body.mark, press=body.press)
                if not result.get("already"):
                    to = _fb_to(result)
                    stopped = result["stopped"]
                    await _res_log(client, user, parent_id, res_link.ACT_SENT,
                                   f"Resources link sent to {result['toName'] or result['toAddress']}."
                                   + (" The earlier link stopped." if stopped else ""),
                                   {"resourcesLink": {"from": f"On, sent {stopped[0][:10]}" if stopped else None,
                                                      "to": "On"},
                                    "resourcesLinkSentTo": {"from": None, "to": to},
                                    "resourcesLinkWorksUntil": {"from": None, "to": result["until"]}})
                return {k: result[k] for k in ("toName", "toAddress", "warning")}
            return await _res(request, parent_id, "Could not send the resources link", work)

        @router.post("/records/{parent_id}/resourcelinks/{link_id}/off")
        async def record_resource_link_off(parent_id: str, link_id: str, request: Request) -> dict:
            """Switch off link (RS19): it stops at once, for good."""
            async def work(settings, client, user):
                result = await res_link.switch_off(settings, client, user, parent_id, link_id)
                if not result.get("already"):
                    await _res_log(client, user, parent_id, res_link.ACT_OFF,
                                   f"Resources link to {result['toName']} switched off.",
                                   {"resourcesLink": {"from": f"On, sent {result['sentAt'][:10]}",
                                                      "to": "Switched off"}})
                return {"toName": result["toName"]}
            return await _res(request, parent_id, "Could not switch off the link", work)

    if cfg.evaluations_tab:
        # Business Evaluation phase 2 (prds/business-evaluation-plan.md § 3
        # steps 1–2; evaluation/sending.py). Registered only on Client
        # Management; every route answers 404 while BUSINESS_EVALUATION is off,
        # and the tab's read feature-detects CBusinessEvaluation on the CRM.
        from evaluation import sending as eval_sending
        from evaluation.purpose import surveys as eval_surveys

        def _evaluations_on() -> None:
            if not get_settings().business_evaluation:
                raise HTTPException(status_code=404, detail="Not found.")

        @router.get("/records/{parent_id}/evaluations")
        async def record_evaluations(parent_id: str, request: Request) -> dict:
            _evaluations_on()
            user = _require_user(request)
            client = client_for(get_settings(), user)
            loaded = eval_surveys() or {}
            if not await eval_sending.entity_available(client):
                return {"available": False, "reason": eval_sending.UNAVAILABLE_REASON}
            store = getattr(request.app.state, "survey_store", None)
            try:
                rounds = await eval_sending.rounds_view(client, store, parent_id)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the evaluations")
            return {
                "available": True,
                "rounds": rounds,
                "areas": eval_sending.area_choices(loaded),
                "advisedMax": eval_sending.ADVISED_MAX,
                "storeReady": store is not None,
            }

        @router.get("/records/{parent_id}/evaluations/{record_id}")
        async def record_evaluation_answers(parent_id: str, record_id: str, request: Request) -> dict:
            _evaluations_on()
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                view = await eval_sending.answers_view(client, parent_id, record_id, eval_surveys() or {})
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the client's answers")
            if view is None:
                raise HTTPException(status_code=404, detail="That evaluation is not on this engagement.")
            return view

        @router.post("/records/{parent_id}/evaluations/{record_id}/retry")
        async def record_evaluation_retry(parent_id: str, record_id: str, request: Request) -> dict:
            """Retry (ruling BE15): an Analysis Failed record goes back to
            Submitted, and the worker's next analysis pass writes the draft."""
            _evaluations_on()
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                result = await eval_sending.retry_analysis(client, parent_id, record_id)
            except eval_sending.SendError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not retry the draft report")
            await action_log.record_action(
                client, app=cfg.title, category=action_log.CAT_STATUS,
                action=action_log.ACT_EVALUATION_RETRIED,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"Business Evaluation {result['area']}: draft report retried.",
                actor_id=user["userId"], actor_name=user["name"],
                details={"record": record_id, "lastError": result["error"],
                         "fields": {"status": result["status"]}},
            )
            return {"id": record_id, "status": result["status"]["to"]}

        # --- Phase 4: review and approval (plan § 3 steps 5 and 6; BE17, BE18) ---
        from evaluation import review as eval_review

        def _review_failure(exc: Exception) -> HTTPException:
            if isinstance(exc, eval_review.NotTheMentor):
                return HTTPException(status_code=403, detail=str(exc))
            if isinstance(exc, eval_review.Conflict):
                return HTTPException(status_code=409, detail=str(exc))
            return HTTPException(status_code=400, detail=str(exc))

        @router.put("/records/{parent_id}/evaluations/{record_id}/report")
        async def record_evaluation_report(
            parent_id: str, record_id: str, body: EvaluationReportIn, request: Request
        ) -> dict:
            """Save the reviewed report as the user (every reviewer, BE18). A
            change to an Approved report withdraws the approval."""
            _evaluations_on()
            user = _require_user(request)
            client = client_for(get_settings(), user)
            if len(body.html.encode("utf-8")) > 1_000_000:
                raise HTTPException(status_code=413, detail=(
                    "The report is too long to save (over 1 MB). Shorten it and save again."))
            try:
                result = await eval_review.save_report(
                    client, parent_id, record_id, html=body.html, base=body.base)
            except eval_review.ReviewError as exc:
                raise _review_failure(exc)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not save the report")
            if result["changed"]:
                withdrawn = " The approval was withdrawn." if result["approvalWithdrawn"] else ""
                await action_log.record_action(
                    client, app=cfg.title, category=action_log.CAT_RECORD_EDIT,
                    action=action_log.ACT_EVALUATION_REPORT_SAVED,
                    parent_type=cfg.parent_entity, parent_id=parent_id,
                    summary=f"Business Evaluation {result['area']}: reviewed report edited.{withdrawn}",
                    actor_id=user["userId"], actor_name=user["name"],
                    details={"record": record_id, "round": result.get("round"),
                             "fields": result["fields"]},
                )
            return {"changed": result["changed"], "status": result["status"],
                    "approvalWithdrawn": result.get("approvalWithdrawn", False),
                    "warning": result["warning"],
                    # The text as the CRM stored it: the page's baseline for
                    # the next save's conflict check.
                    "stored": result["stored"]}

        @router.post("/records/{parent_id}/evaluations/{record_id}/approve")
        async def record_evaluation_approve(parent_id: str, record_id: str, request: Request) -> dict:
            """Approve (BE17): the engagement's mentor only; anyone else is
            told why, with the mentor named."""
            _evaluations_on()
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            try:
                result = await eval_review.approve(
                    client, parent_id, record_id, user_id=user["userId"],
                    escalate=lambda: _system_client(settings))
            except eval_review.ReviewError as exc:
                raise _review_failure(exc)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not approve the report")
            await action_log.record_action(
                client, app=cfg.title, category=action_log.CAT_STATUS,
                action=action_log.ACT_EVALUATION_APPROVED,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"Business Evaluation {result['area']}: report approved.",
                actor_id=user["userId"], actor_name=user["name"],
                details={"record": record_id, "round": result.get("round"),
                         "fields": result["fields"]},
            )
            return {"id": record_id, "status": eval_review.STATUS_APPROVED,
                    "approvedAt": result["approvedAt"], "approvedBy": user["name"]}

        @router.get("/records/{parent_id}/evaluations/rounds/{round_no}/review-session")
        async def record_evaluation_review_session(
            parent_id: str, round_no: int, request: Request
        ) -> dict:
            """Whether the round is ready for its review session, the session
            linked now, and the upcoming sessions to pick from."""
            _evaluations_on()
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                return await eval_review.review_session_view(client, parent_id, round_no)
            except eval_review.ReviewError as exc:
                raise _review_failure(exc)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the review session")

        @router.post("/records/{parent_id}/evaluations/rounds/{round_no}/review-session")
        async def record_evaluation_link_session(
            parent_id: str, round_no: int, body: EvaluationReviewSessionIn, request: Request
        ) -> dict:
            """Link a session of this engagement to every record of the round."""
            _evaluations_on()
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            if not body.sessionId.strip():
                raise HTTPException(status_code=400, detail="Choose a session first.")
            try:
                result = await eval_review.link_review_session(
                    client, parent_id, round_no, body.sessionId.strip(),
                    escalate=lambda: _system_client(settings))
            except eval_review.ReviewError as exc:
                raise _review_failure(exc)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not link the review session")
            await action_log.record_action(
                client, app=cfg.title, category=action_log.CAT_SESSION,
                action=action_log.ACT_EVALUATION_REVIEW_SESSION,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=(f"Business Evaluation round {round_no}: review session "
                         f"{result['session']['name'] or result['session']['id']}."),
                actor_id=user["userId"], actor_name=user["name"],
                details={"round": round_no, "session": result["session"]["id"],
                         "records": result["records"], "fields": result["fields"]},
            )
            return {"round": round_no, "session": result["session"]}

        # --- Phase 5: release and action items (plan § 3 step 7; BE19, BE20) ---
        from evaluation import email as eval_email
        from evaluation import release as eval_release

        @router.get("/records/{parent_id}/evaluations/{record_id}/release")
        async def record_evaluation_release_view(
            parent_id: str, record_id: str, request: Request
        ) -> dict:
            """What the Release dialog shows: whether the area can be released,
            the client version's text, the action items and their owners."""
            _evaluations_on()
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            try:
                return await eval_release.release_view(
                    client, parent_id, record_id, org=settings.organization_name,
                    reader=_system_client(settings), user_id=user["userId"])
            except eval_review.ReviewError as exc:
                raise _review_failure(exc)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the release")

        @router.post("/records/{parent_id}/evaluations/{record_id}/release")
        async def record_evaluation_release(
            parent_id: str, record_id: str, body: EvaluationReleaseIn, request: Request
        ) -> dict:
            """Release (BE19, BE20): the engagement's mentor only. Writes the
            agreed action items, files the client version as a PDF in the
            engagement's Documents, sets Reviewed with Client, and returns
            the email for the composer with the PDF attached."""
            _evaluations_on()
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            if not settings.gdrive_docs or docs_service.get_store(settings) is None:
                raise HTTPException(status_code=400, detail=(
                    "Release files the client's copy on the Documents tab, and the document "
                    "integration is not switched on here. Ask a system administrator to "
                    "switch on Google Drive documents."))
            dstore = docs_service.get_store(settings)

            async def file_document(html: str, filename: str) -> dict:
                own_id, own_name, via_id = cfg.company_fallback[:3]
                parent = await client.get(cfg.parent_entity, parent_id,
                                          select=f"name,{own_id},{own_name},{via_id}")
                await service.fill_company_fallback(cfg, client, [parent])
                drive = await docs_service.drive_for_user(settings, client, user)
                row = await docs_service.file_generated_pdf(
                    settings, dstore, drive, entity_type=cfg.parent_entity,
                    record_id=parent_id, record_name=parent.get("name") or "",
                    html=html, filename=filename,
                    doc_type=docs_service.EVALUATION_REPORT_DOC_TYPE,
                    client_id=parent.get(own_id) or None,
                    client_name=parent.get(own_name) or "")
                await docs_service.post_upload_hooks(
                    settings, drive, cfg.parent_entity, parent_id, row)
                return row

            try:
                result = await eval_release.release(
                    client, parent_id, record_id, user_id=user["userId"], items=body.items,
                    org=settings.organization_name, file_document=file_document,
                    escalate=lambda: _system_client(settings))
            except eval_review.ReviewError as exc:
                raise _review_failure(exc)
            except docs_service.DocsError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except DriveError as exc:
                log.warning("evaluation release: Drive failed (%s): %s", parent_id, exc)
                raise HTTPException(status_code=502, detail=(
                    "The client's copy could not be filed in Google Drive, so the report "
                    "was not released. Any action items already saved are kept. Press "
                    "Release again."))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not release the report")
            await action_log.record_action(
                client, app=cfg.title, category=action_log.CAT_STATUS,
                action=action_log.ACT_EVALUATION_RELEASED,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=(f"Business Evaluation {result['area']}: released to the client, "
                         f"{result['agreed']} action item"
                         f"{'' if result['agreed'] == 1 else 's'} agreed."),
                actor_id=user["userId"], actor_name=user["name"],
                details={"record": record_id, "round": result.get("round"),
                         "document": (result.get("document") or {}).get("id"),
                         "fields": result["fields"]},
            )
            for item in result["items"]:
                await action_log.log_action(
                    app=cfg.title, category=action_log.CAT_RECORD_EDIT,
                    action=action_log.ACT_ACTION_ITEM_CREATED,
                    parent_type=cfg.parent_entity, parent_id=parent_id,
                    summary=f"Action item agreed: {item['title']} ({item['owner']}, by {item['due']}).",
                    actor_id=user["userId"], actor_name=user["name"],
                    details={"actionItem": item["id"], "record": record_id,
                             "fields": {"action item": {"from": "", "to": item["title"]},
                                        "owner": {"from": "", "to": item["owner"]},
                                        "due date": {"from": "", "to": item["due"]}}},
                )
            # The email for the composer, from the mentor's own mailbox, the
            # client's copy attached by its Documents id.
            eng = await client.get(cfg.parent_entity, parent_id,
                                   select="primaryEngagementContactId")
            who = await eval_sending.recipient(client, eng.get("primaryEngagementContactId") or "")
            filled = eval_email.release(org=settings.organization_name,
                                        first_name=who["firstName"], area_title=result["area"])
            doc = result.get("document") or {}
            return {
                "id": record_id, "status": eval_release.STATUS_RELEASED,
                "releasedAt": result["releasedAt"], "items": result["items"],
                "document": {"id": doc.get("id"), "filename": doc.get("filename")},
                "email": {"to": who["email"], "toName": who["name"], **filled,
                          "documents": ([{"documentId": doc.get("id"),
                                          "filename": doc.get("filename")}]
                                        if doc.get("id") else [])},
            }

        @router.get("/records/{parent_id}/actionitems")
        async def record_action_items(parent_id: str, request: Request) -> dict:
            """The engagement's action items (BE20), soonest due first."""
            _evaluations_on()
            user = _require_user(request)
            client = client_for(get_settings(), user)
            if not await eval_release.items_available(client):
                return {"available": False, "reason": eval_release.ITEMS_UNAVAILABLE, "items": []}
            try:
                rows = await eval_release.items_for(client, parent_id)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the action items")
            return {"available": True, "items": [
                {"id": r.get("id"), "title": r.get("name") or "", "status": r.get("status") or "",
                 "dueDate": r.get("dueDate"), "owner": r.get("ownerName") or "",
                 "priority": r.get("priority") or "", "reason": r.get("reason") or "",
                 "evaluationId": r.get("businessEvaluationId") or "",
                 "evaluation": r.get("businessEvaluationName") or ""} for r in rows]}

        @router.put("/records/{parent_id}/actionitems/{item_id}")
        async def record_action_item_status(
            parent_id: str, item_id: str, body: ActionItemStatusIn, request: Request
        ) -> dict:
            """Mark an action item Open, Done or Dropped, as the user."""
            _evaluations_on()
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            try:
                result = await eval_release.set_item_status(
                    client, parent_id, item_id, body.status.strip(),
                    escalate=lambda: _system_client(settings))
            except eval_review.ReviewError as exc:
                raise _review_failure(exc)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not change the action item")
            if result["changed"]:
                await action_log.record_action(
                    client, app=cfg.title, category=action_log.CAT_STATUS,
                    action=action_log.ACT_ACTION_ITEM_STATUS,
                    parent_type=cfg.parent_entity, parent_id=parent_id,
                    summary=f"Action item {body.status.strip()}: {result['title']}.",
                    actor_id=user["userId"], actor_name=user["name"],
                    details={"actionItem": item_id, "fields": result["fields"]},
                )
            return {"id": item_id, "status": body.status.strip()}

        @router.post("/records/{parent_id}/evaluations/send")
        async def record_evaluation_send(
            parent_id: str, body: EvaluationSendIn, request: Request
        ) -> dict:
            """Send Evaluation: the records, the round and the link. The link's
            address is returned only inside the email the composer opens with
            (BE12); the mentor edits it there before it is sent."""
            _evaluations_on()
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            loaded = eval_surveys()
            if not loaded:
                raise HTTPException(status_code=503, detail=(
                    "The evaluation surveys could not be loaded on this server, so "
                    f"nothing was sent. Tell {abbr()} staff."))
            if not await eval_sending.entity_available(client):
                raise HTTPException(status_code=409, detail=eval_sending.UNAVAILABLE_REASON)
            try:
                result = await eval_sending.send(
                    client, getattr(request.app.state, "survey_store", None),
                    engagement_id=parent_id, area_keys=body.areas, surveys=loaded,
                    created_by=user.get("userName") or "", days=settings.evaluation_link_days,
                    escalate=lambda: _system_client(settings))
            except eval_sending.SendError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not send the evaluation")
            areas = [r["area"] for r in result["records"]]
            await action_log.record_action(
                client, app=cfg.title, category=action_log.CAT_RECORD_EDIT,
                action=action_log.ACT_EVALUATION_SENT,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"Business Evaluation round {result['round']} sent: {', '.join(areas)}.",
                actor_id=user["userId"], actor_name=user["name"],
                details={"round": result["round"], "areas": areas,
                         "records": [r["id"] for r in result["records"]],
                         "fields": {"status": {"to": eval_sending.STATUS_SENT}}},
            )
            return {
                "round": result["round"],
                "areas": areas,
                "warning": result["warning"],
                "expiresAt": result["link"]["expires_at"].isoformat(),
                "email": await _evaluation_email(request, client, result["link"],
                                                 result["contactId"], loaded),
            }

        async def _evaluation_email(request: Request, client, link: dict,
                                    contact_id: str, loaded: dict) -> dict:
            """The composer's opening subject and body, the link inside it
            (step 4): the only place the link's address leaves the server."""
            settings = get_settings()
            base = (settings.app_base_url or "").strip() or str(request.base_url)
            return await eval_sending.compose_email(
                client, org=settings.organization_name, base_url=base, link=link,
                contact_id=contact_id, surveys=loaded)

        async def _round_action(request: Request, parent_id: str, round_no: int, act: str):
            _evaluations_on()
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            store = getattr(request.app.state, "survey_store", None)
            try:
                if act == "resend":
                    result = await eval_sending.resend(
                        client, store, engagement_id=parent_id, round_no=round_no,
                        created_by=user.get("userName") or "", days=settings.evaluation_link_days)
                elif act == "expire":
                    result = await eval_sending.expire(
                        client, store, engagement_id=parent_id, round_no=round_no)
                else:
                    result = await eval_sending.decline(
                        client, store, engagement_id=parent_id, round_no=round_no)
            except eval_sending.SendError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, f"Could not {act} round {round_no}")
            return user, client, result

        @router.post("/records/{parent_id}/evaluations/rounds/{round_no}/resend")
        async def record_evaluation_resend(parent_id: str, round_no: int, request: Request) -> dict:
            """Resend: a new link that ends the old one (BE12), the client's
            saved answers and consent carried over, and the email again."""
            user, client, result = await _round_action(request, parent_id, round_no, "resend")
            new, old = result["link"], result["previousLink"]
            await action_log.record_action(
                client, app=cfg.title, category=action_log.CAT_RECORD_EDIT,
                action=action_log.ACT_EVALUATION_RESENT,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"Business Evaluation round {round_no} resent with a new link.",
                actor_id=user["userId"], actor_name=user["name"],
                details={"round": round_no, "records": result["changed"],
                         "fields": {"evaluation link": {
                             "from": f"expires {old['expires_at']:%Y-%m-%d}",
                             "to": f"expires {new['expires_at']:%Y-%m-%d}"},
                             **eval_sending.status_fields(result["changed"])}},
            )
            # The email goes to the engagement's primary contact as it is now,
            # which may have changed since the first send.
            try:
                ctx = await eval_sending.engagement_context(client, parent_id)
                contact_id = ctx["contactId"]
            except (EspoError, eval_sending.SendError):
                contact_id = ""
            return {
                "round": round_no,
                "expiresAt": new["expires_at"].isoformat(),
                "email": await _evaluation_email(request, client, new, contact_id,
                                                 eval_surveys() or {}),
            }

        @router.post("/records/{parent_id}/evaluations/rounds/{round_no}/expire")
        async def record_evaluation_expire(parent_id: str, round_no: int, request: Request) -> dict:
            """Expire: the link ends and the round's open records become Expired."""
            user, client, result = await _round_action(request, parent_id, round_no, "expire")
            await action_log.record_action(
                client, app=cfg.title, category=action_log.CAT_STATUS,
                action=action_log.ACT_EVALUATION_EXPIRED,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"Business Evaluation round {round_no} expired.",
                actor_id=user["userId"], actor_name=user["name"],
                details={"round": round_no, "linkEnded": result["linkEnded"],
                         "records": result["changed"],
                         "fields": eval_sending.status_fields(result["changed"])},
            )
            return {"round": round_no, "changed": len(result["changed"])}

        @router.post("/records/{parent_id}/evaluations/rounds/{round_no}/decline")
        async def record_evaluation_decline(parent_id: str, round_no: int, request: Request) -> dict:
            """Record a decline (BE14): Declined on what is not yet submitted."""
            user, client, result = await _round_action(request, parent_id, round_no, "decline")
            await action_log.record_action(
                client, app=cfg.title, category=action_log.CAT_STATUS,
                action=action_log.ACT_EVALUATION_DECLINED,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"Business Evaluation round {round_no}: the client declined.",
                actor_id=user["userId"], actor_name=user["name"],
                details={"round": round_no, "linkEnded": result["linkEnded"],
                         "records": result["changed"],
                         "fields": eval_sending.status_fields(result["changed"])},
            )
            return {"round": round_no, "changed": len(result["changed"])}

    if cfg.events_tab:
        # EV-72 — events attended across ALL of this engagement's contacts,
        # deduplicated by event. Registered ONLY on a domain that owns the
        # feature (the referred-clients precedent), so the partner and funder
        # routers never carry it. Read-only.

        @router.get("/records/{parent_id}/events")
        async def record_events(parent_id: str, request: Request) -> dict:
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            from events.reporting import engagement_rollup

            # The user's own read of the engagement's contacts gates the tab;
            # the rollup itself reads registrations under the org-wide key
            # (Doug's ruling 2026-10-11, option B, the same rule as the
            # contact's Events tab in the directory and the partner / funder
            # one below): the Mentor Role reads no CEventRegistration, so as
            # the user this tab 403'd for every mentor.
            # The record's own link on purpose (#136): the events its former
            # contacts attended while they were a contact are part of its
            # history, and the link holds active and former contacts alike.
            try:
                contacts = await client.list_related(
                    cfg.parent_entity, parent_id, cfg.parent_contacts_link,
                    select="id,name", max_size=200,
                )
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not read this record's contacts")
            reader = _system_client(settings) or client
            try:
                rows = await engagement_rollup(reader, contacts.get("list", []))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the events history")
            return {"events": rows}

    if cfg.sponsored_events_link:
        # Phase B (prds/mailing-list-and-event-sponsorship-plan.md § 4.3): the
        # events this partner / funder is linked to, with counts. Registered
        # only on a domain that owns the link; the mentor router never carries
        # it. Read-only. Feature-detects the link on the live CRM first so a
        # CRM that lacks the partner build shows an explanation, not a 502.

        @router.get("/records/{parent_id}/sponsoredevents")
        async def sponsored_events(parent_id: str, request: Request) -> dict:
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            from events.reporting import sponsor_rollup

            link = cfg.sponsored_events_link
            # The user's own ACL gates the tab: a parent they may not read is
            # the same 403 / 404 the rest of the record answers with.
            try:
                if not await client.get(cfg.parent_entity, parent_id, select="id"):
                    raise HTTPException(status_code=404, detail="Record not found.")
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not read this record")
            # The counts run under the org-wide key (see _system_client); a
            # keyless deploy reads as the user and degrades to "—" per layer.
            reader = _system_client(settings) or client
            try:
                defs = await reader.metadata(
                    f"entityDefs.{cfg.parent_entity}.links.{link}")
            except Exception as exc:  # noqa: BLE001 — a probe never raises
                log.info("%s.%s not detectable (%s)", cfg.parent_entity, link, exc)
                defs = None
            if not isinstance(defs, dict) or not defs:
                return {
                    "available": False, "events": [], "totals": None,
                    "reason": (
                        f"This CRM does not link events to {cfg.parent_label.lower()}s "
                        f"yet ({cfg.parent_entity}.{link} is missing). Once the CRM "
                        "build lands, this tab fills in by itself."
                    ),
                }
            try:
                return await sponsor_rollup(reader, cfg.parent_entity, parent_id, link)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load this record's events")

        @router.get("/records/{parent_id}/sponsoredevents/attendance")
        async def sponsored_events_attendance(
            parent_id: str, request: Request, event: Optional[str] = None,
        ) -> dict:
            """Who attended this partner's or funder's events, by company
            (prds/partner-attendance-report-plan.md). The Events tab's gate:
            the user's own read of the parent, then the org-wide key."""
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            from events.reporting import EventNotLinked, sponsor_attendance

            link = cfg.sponsored_events_link
            try:
                if not await client.get(cfg.parent_entity, parent_id, select="id"):
                    raise HTTPException(status_code=404, detail="Record not found.")
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not read this record")
            reader = _system_client(settings) or client
            try:
                defs = await reader.metadata(
                    f"entityDefs.{cfg.parent_entity}.links.{link}")
            except Exception as exc:  # noqa: BLE001 — a probe never raises
                log.info("%s.%s not detectable (%s)", cfg.parent_entity, link, exc)
                defs = None
            if not isinstance(defs, dict) or not defs:
                return {
                    "available": False, "events": [], "companies": 0, "people": 0,
                    "rows": [],
                    "reason": (
                        f"This CRM does not link events to {cfg.parent_label.lower()}s "
                        f"yet ({cfg.parent_entity}.{link} is missing)."
                    ),
                }
            try:
                return await sponsor_attendance(
                    reader, cfg.parent_entity, parent_id, link, event_id=event or None)
            except EventNotLinked:
                raise HTTPException(
                    status_code=404,
                    detail=f"That event is not one of this {cfg.parent_label.lower()}'s events.",
                )
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load who attended")

    if cfg.sponsored_campaigns_link:
        # CM-5 (prds/prospect-marketing/build-plan.md § 3.8) and ruling 57: the
        # campaigns this partner or funder is named on, with their link, visit and submission counts.
        # Registered only on the partner domain. Read-only. The user's own read
        # of the partner record gates the tab; the campaigns and their counts are
        # read under the org-wide key (the Partner Manager Role holds no campaign
        # access and the numbers are aggregates — the Events-tab precedent).

        @router.get("/records/{parent_id}/sponsoredcampaigns")
        async def sponsored_campaigns(parent_id: str, request: Request) -> dict:
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            link = cfg.sponsored_campaigns_link
            if not settings.campaigns_enabled:
                return {"available": False, "campaigns": [], "reason": "Marketing Management is switched off on this deployment."}
            try:
                if not await client.get(cfg.parent_entity, parent_id, select="id"):
                    raise HTTPException(status_code=404, detail="Record not found.")
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not read this record")
            reader = _system_client(settings) or client
            try:
                defs = await reader.metadata(f"entityDefs.{cfg.parent_entity}.links.{link}")
            except Exception as exc:  # noqa: BLE001 — a probe never raises
                log.info("%s.%s not detectable (%s)", cfg.parent_entity, link, exc)
                defs = None
            if not isinstance(defs, dict) or not defs:
                return {
                    "available": False, "campaigns": [],
                    "reason": (f"This CRM does not link campaigns to this record type yet "
                               f"({cfg.parent_entity}.{link} is missing). Once the CRM build "
                               "lands, this tab fills in by itself."),
                }
            try:
                page = await reader.list_related(
                    cfg.parent_entity, parent_id, link,
                    select="id,name,campaignKind,campaignStatus,startDate,endDate,assignedUserName",
                    max_size=200,
                )
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load this record's campaigns")
            rows = [r for r in page.get("list", []) if r.get("id")]
            store = getattr(request.app.state, "campaign_store", None)
            counts: dict[str, dict] = {}
            if store is not None and rows:
                for r in rows:
                    links = await store.list_links(r["id"])
                    visits = await store.visit_counts([l["id"] for l in links])
                    subs = await store.submissions_by_link([l["token"] for l in links])
                    counts[r["id"]] = {
                        "links": len(links),
                        "visits": sum(v.get("visits", 0) for v in visits.values()),
                        "submissions": sum(sum(s.values()) for s in subs.values()),
                    }
            can_open = is_member(user, settings.campaigns_allowed_teams_list)
            return {
                "available": True,
                "canOpen": can_open,
                "campaigns": [{
                    "id": r["id"], "name": r.get("name"), "kind": r.get("campaignKind"),
                    "status": r.get("campaignStatus"), "startDate": r.get("startDate"),
                    "endDate": r.get("endDate"), "owner": r.get("assignedUserName"),
                    **(counts.get(r["id"]) or {"links": None, "visits": None, "submissions": None}),
                } for r in rows],
            }

    async def _money_before(client: Any, entity: str, record_id: str, spec: list[dict],
                            changes: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
        """The form's own fields this save names, and their values before it."""
        fields = [f["name"] for f in spec if f["name"] in changes]
        return fields, (await history.snapshot(client, entity, record_id, fields) if fields else {})

    async def _log_money(client: Any, user: dict, *, noun: str, entity: str, record_id: str,
                         parent_id: str, name: str, spec: list[dict], fields: list[str],
                         before: Optional[dict[str, Any]]) -> None:
        """A contribution, grant or deliverable save in the action history, on
        the FUNDER's record, with its old and new values (ruling Q5.4, #153:
        none of these saves was recorded). ``before`` is None on a create. A
        save that moved nothing writes nothing. Best-effort: the save stands."""
        if not parent_id or not record_id:
            return
        after = await history.snapshot(client, entity, record_id, fields) if fields else {}
        if before is None:
            moved: Any = {k: v for k, v in history.value_changes({}, after, fields).items()
                          if v.get("to") not in (None, "", [], False)}
            verb = "added"
        else:
            moved = history.field_details(before, after, fields)
            verb = "changed"
            if not moved:
                return
        contribution = entity == service.CONTRIBUTION
        action = action_log.ACT_RECORD_CREATED if before is None else action_log.ACT_RECORD_EDITED
        if contribution:
            action = (action_log.ACT_CONTRIBUTION_RECORDED if before is None
                      else action_log.ACT_CONTRIBUTION_EDITED)
        summary = f"{noun} {verb}: {name or 'no name'}"
        if (before is not None and isinstance(moved, dict)
                and (moved.get("status") or {}).get("to") == "Cancelled"):
            summary = f"{noun} cancelled: {name or 'no name'}"
            if contribution:
                action = action_log.ACT_CONTRIBUTION_CANCELLED
        elif before is not None:
            labels = {f["name"]: f["label"] for f in spec}
            summary += " (" + ", ".join(labels.get(n, n) for n in moved) + ")"
        await action_log.log_action(
            app=cfg.title,
            category=action_log.CAT_CONTRIBUTION if contribution else action_log.CAT_RECORD_EDIT,
            action=action, parent_type=cfg.parent_entity, parent_id=parent_id,
            summary=summary + ".", actor_id=user["userId"], actor_name=user["name"],
            details={"fields": moved},
        )

    if cfg.contributions_link:
        # The funder ledger (prds/funder-contributions-plan.md) — registered
        # ONLY on a domain with a contributions link (sponsor), the
        # accept-endpoint precedent. No DELETE: soft delete = status Cancelled
        # through the normal update.

        @router.get("/contributionfields")
        async def contribution_fields(request: Request) -> dict:
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                return {
                    "fields": CONTRIBUTION_FIELDS,
                    "options": await service.contribution_field_options(client),
                    "required": await service.contribution_field_required(client),
                }
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load contribution field options")

        @router.get("/records/{parent_id}/contributions")
        async def list_contributions(parent_id: str, request: Request) -> dict:
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                return await service.list_contributions(cfg, client, parent_id)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load contributions")

        @router.post("/records/{parent_id}/contributions")
        async def create_contribution(
            parent_id: str, body: ContributionIn, request: Request
        ) -> dict:
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                result = await service.create_contribution(cfg, client, parent_id, body.changes)
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not save the contribution")
            await _log_money(
                client, user, noun="Contribution", entity=service.CONTRIBUTION,
                record_id=result["id"], parent_id=parent_id, name=result.get("name") or "",
                spec=CONTRIBUTION_FIELDS, before=None,
                fields=[f["name"] for f in CONTRIBUTION_FIELDS if f["name"] in body.changes])
            return result

        @router.get("/contributions/{contribution_id}")
        async def contribution_detail(contribution_id: str, request: Request) -> dict:
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                return await service.get_contribution(cfg, client, contribution_id)
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the contribution")

        @router.put("/contributions/{contribution_id}")
        async def update_contribution(
            contribution_id: str, body: ContributionIn, request: Request
        ) -> dict:
            user = _require_user(request)
            client = client_for(get_settings(), user)
            fields, before = await _money_before(
                client, service.CONTRIBUTION, contribution_id, CONTRIBUTION_FIELDS, body.changes)
            try:
                result = await service.update_contribution(
                    cfg, client, contribution_id, body.changes
                )
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not save the contribution")
            await _log_money(
                client, user, noun="Contribution", entity=service.CONTRIBUTION,
                record_id=contribution_id, parent_id=result.get("parentId") or "",
                name=result.get("name") or "", spec=CONTRIBUTION_FIELDS, fields=fields, before=before)
            return result

    if cfg.grants_link:
        # The funder grant book (prds/grant-management-plan.md) — registered
        # ONLY on a domain with a grants link (sponsor), the contributions
        # precedent. Two gates on top of that, both per REQUEST so /setup can
        # flip them without a deploy: the ``grants_enabled`` setting, and live
        # CRM feature detection inside the service. No DELETE anywhere — a
        # grant that falls through is Declined or Cancelled.

        def _require_grants() -> None:
            """404 when the feature is off, so a disabled tool is indistinguishable
            from one that was never built (the routes still exist because router
            mounting happens once at boot)."""
            if not get_settings().grants_enabled:
                raise HTTPException(status_code=404, detail="Grants are not enabled.")

        async def _log_deliverable(client: Any, user: dict, result: dict, changes: dict[str, Any],
                                   before: Optional[dict[str, Any]]) -> None:
            """A deliverable's save, on its grant's funder."""
            grant = await history.snapshot(
                client, service.GRANT, result.get("grantId") or "", [cfg.grants_parent_fk])
            await _log_money(
                client, user, noun="Deliverable", entity=service.DELIVERABLE, record_id=result["id"],
                parent_id=grant.get(cfg.grants_parent_fk) or "", name=result.get("name") or "",
                spec=DELIVERABLE_FIELDS, before=before,
                fields=[f["name"] for f in DELIVERABLE_FIELDS if f["name"] in changes])

        @router.get("/grantfields")
        async def grant_fields(request: Request) -> dict:
            _require_grants()
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                if not await service.grants_available(client):
                    return {"available": False, "fields": [], "options": {}, "required": []}
                return {
                    "available": True,
                    "fields": await service.grant_fields(client),
                    "options": await service.grant_field_options(client),
                    "required": await service.grant_field_required(client),
                    "deliverable": {
                        "fields": await service.deliverable_fields(client),
                        "options": await service.deliverable_field_options(client),
                        "required": await service.deliverable_field_required(client),
                    },
                }
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load grant field options")

        @router.get("/records/{parent_id}/grants")
        async def list_grants(parent_id: str, request: Request) -> dict:
            _require_grants()
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                return await service.list_grants(cfg, client, parent_id)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load grants")

        @router.post("/records/{parent_id}/grants")
        async def create_grant(parent_id: str, body: GrantIn, request: Request) -> dict:
            _require_grants()
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                result = await service.create_grant(cfg, client, parent_id, body.changes)
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not save the grant")
            await _log_money(
                client, user, noun="Grant", entity=service.GRANT, record_id=result["id"],
                parent_id=parent_id, name=result.get("name") or "", spec=GRANT_FIELDS, before=None,
                fields=[f["name"] for f in GRANT_FIELDS if f["name"] in body.changes])
            return result

        @router.get("/grants/{grant_id}")
        async def grant_detail(grant_id: str, request: Request) -> dict:
            _require_grants()
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                return await service.get_grant(cfg, client, grant_id)
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the grant")

        @router.put("/grants/{grant_id}")
        async def update_grant(grant_id: str, body: GrantIn, request: Request) -> dict:
            _require_grants()
            user = _require_user(request)
            client = client_for(get_settings(), user)
            fields, before = await _money_before(
                client, service.GRANT, grant_id, GRANT_FIELDS, body.changes)
            try:
                result = await service.update_grant(cfg, client, grant_id, body.changes)
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not save the grant")
            await _log_money(
                client, user, noun="Grant", entity=service.GRANT, record_id=grant_id,
                parent_id=result.get("parentId") or "", name=result.get("name") or "",
                spec=GRANT_FIELDS, fields=fields, before=before)
            return result

        @router.post("/grants/{grant_id}/deliverables")
        async def create_deliverable(grant_id: str, body: GrantIn, request: Request) -> dict:
            _require_grants()
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                result = await service.create_deliverable(cfg, client, grant_id, body.changes)
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not save the deliverable")
            await _log_deliverable(client, user, result, body.changes, None)
            return result

        @router.put("/deliverables/{deliverable_id}")
        async def update_deliverable(
            deliverable_id: str, body: GrantIn, request: Request
        ) -> dict:
            _require_grants()
            user = _require_user(request)
            client = client_for(get_settings(), user)
            _, before = await _money_before(
                client, service.DELIVERABLE, deliverable_id, DELIVERABLE_FIELDS, body.changes)
            try:
                result = await service.update_deliverable(
                    cfg, client, deliverable_id, body.changes
                )
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not save the deliverable")
            await _log_deliverable(client, user, result, body.changes, before)
            return result

    if cfg.discussion_enabled:
        # Staff-internal Discussion pane (partner + sponsor) — an attributed,
        # append-only comment stream keyed by (parent entity, record id) in the
        # durable store. App-only: NEVER written to the CRM or shown to the
        # partner/funder. Registered ONLY on a discussion-enabled domain (the
        # contributions-endpoint precedent), so the mentor router never has it.

        @router.get("/records/{parent_id}/comments")
        async def list_comments(parent_id: str, request: Request) -> dict:
            user = _require_user(request)
            client = client_for(get_settings(), user)
            # Read the parent AS THE USER first — that is the ACL gate (a user who
            # can't read the record can't read its discussion).
            try:
                await client.get(cfg.parent_entity, parent_id, select="id")
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load record")
            store = _discussion_store(request)
            if store is None:
                raise HTTPException(status_code=503, detail="Discussion is not available.")
            comments = await store.list_record_comments(cfg.parent_entity, parent_id)
            return {"comments": comments}

        @router.post("/records/{parent_id}/comments")
        async def add_comment(parent_id: str, body: CommentIn, request: Request) -> dict:
            user = _require_user(request)
            text = (body.body or "").strip()
            if not text:
                raise HTTPException(status_code=422, detail="A comment can't be empty.")
            client = client_for(get_settings(), user)
            # ACL gate: the caller must be able to read the record it's about.
            try:
                await client.get(cfg.parent_entity, parent_id, select="id")
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load record")
            store = _discussion_store(request)
            if store is None:
                raise HTTPException(status_code=503, detail="Discussion is not available.")
            comment = await store.add_record_comment(
                cfg.parent_entity, parent_id,
                author=user["userName"],
                author_name=user.get("name") or user["userName"],
                body=text,
            )
            log.info(
                "discussion comment on %s/%s by %s", cfg.slug, parent_id, user["userName"]
            )
            return {"status": "ok", "comment": comment}

    @router.get("/sessions/{session_id}")
    async def session_detail(session_id: str, request: Request) -> dict:
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            # Outside invitees (#140): both are no-ops with the switch off.
            await service.reveal_attendees(cfg, client, session_id)
            session = await service.get_session(client, session_id)
            return await service.mark_attendees(
                cfg, client, session, user_id=user["userId"])
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load session")

    @router.post("/inlineimages")
    async def upload_inline_image(body: InlineImageIn, request: Request) -> dict:
        """Store an image pasted or picked into a rich-text editor as an
        EspoCRM Inline Attachment; the editor swaps the base64 for a reference
        to it. Runs as the user (their CRM edit ACL is the gate). Targets a
        CSession notes field by default; a Details-tab editor names its entity,
        checked against the same allowlist as the details PUT plus live
        metadata (only an editable wysiwyg field may hold one — the Wysiwyg
        saver's binding is what keeps the attachment from cleanup)."""
        user = _require_user(request)
        client = client_for(get_settings(), user)
        if body.entity:
            if body.entity not in _details_put_entities:
                # 404 (not 403) so probing can't confirm which entity names exist.
                raise HTTPException(status_code=404, detail="Not found")
            try:
                ok = await details_svc.is_editable_wysiwyg(client, body.entity, body.field)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not store the image")
            if not ok:
                raise HTTPException(
                    status_code=400,
                    detail="Images can't be stored in this field.",
                )
        try:
            result = await service.upload_inline_image(
                client,
                filename=body.filename,
                content_type=body.contentType,
                data_base64=body.dataBase64,
                field=body.field,
                entity=body.entity,
            )
        except service.SessionError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not store the pasted image")
        log.info(
            "inline image uploaded by %s (%s, %s.%s, Attachment/%s)",
            user["userName"], body.contentType,
            body.entity or "CSession", body.field, result["id"],
        )
        return result

    @router.get("/attachments/{attachment_id}")
    async def inline_attachment(attachment_id: str, request: Request) -> Response:
        """Stream an inline-image attachment for display — read AS THE USER, so
        EspoCRM's ACL on the related session gates who sees it. Attachment
        content is immutable by id, so the browser may cache it forever."""
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            content, content_type = await service.fetch_inline_image(
                client, attachment_id
            )
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the image")
        return Response(
            content=content,
            media_type=content_type,
            headers={"Cache-Control": "private, max-age=31536000, immutable"},
        )

    def _entry_refused(exc: service.CalendarEntryRefused) -> HTTPException:
        """409 with a code beside the words, so the page can offer an
        ordinary session in place of a tied one (#178)."""
        return HTTPException(
            status_code=409, detail={"calendarEntry": exc.code, "message": str(exc)})

    @router.get("/records/{parent_id}/calendarentry/{entry_id}")
    async def calendar_entry(parent_id: str, entry_id: str, request: Request) -> dict:
        """One entry of the signed-in member's OWN Google Calendar, described
        for a new session on this record (#178): see ``gcal.describe_entry``.
        The mailbox is the sign-in's; nothing in the request can name one.
        Reads only; records nothing. 404 while CALENDAR_REMINDERS is off."""
        user = _require_user(request)
        if not service.calendar_tie_on():
            raise HTTPException(status_code=404, detail="Not found")
        settings = get_settings()
        from sessions import gcal  # lazy — gcal imports sessions.service

        try:
            return await gcal.describe_entry(
                settings, cfg, client_for(settings, user), user["userId"],
                parent_id, entry_id)
        except service.CalendarEntryRefused as exc:
            raise _entry_refused(exc)
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not read the calendar entry")

    @router.post("/records/{parent_id}/sessions")
    async def create_session(parent_id: str, body: SessionIn, request: Request) -> dict:
        user = _require_user(request)
        client = client_for(get_settings(), user)
        token = (body.submissionToken or "").strip()
        if not token:  # no token (older cached frontend) => no dedup, create as before
            return await _do_create_session(client, parent_id, body, user, request)
        key = f"{cfg.slug}:{user['userId']}:{parent_id}:{token}"
        lock = await _create_token_lock(key)
        # Held across the whole check-create-record section so a concurrent
        # duplicate submit waits here and then takes the first one's result.
        async with lock:
            now = time.monotonic()
            _prune_create_tokens(now)
            existing = _recent_creates.get(key)
            if existing is not None:
                session_id = existing[1]
                log.info(
                    "duplicate session create suppressed on %s/%s by %s "
                    "(token=%s, returning CSession/%s)",
                    cfg.parent_entity, parent_id, user["userName"], token, session_id,
                )
                try:
                    result = await service.get_session(client, session_id)
                except EspoError as exc:
                    raise _crm_failure(request, exc, "Could not load session")
                result["idempotent"] = True
                return result
            result = await _do_create_session(client, parent_id, body, user, request)
            if result.get("id"):
                _recent_creates[key] = (now, result["id"])
            return result

    async def _do_create_session(
        client, parent_id: str, body: SessionIn, user: dict, request: Request,
    ) -> dict:
        """The actual create (``cfg`` comes from the enclosing router)."""
        entry_id = (body.calendarEntryId or "").strip()
        try:
            result = await service.create_session(
                cfg, client, parent_id, body.changes, body.attendees,
                owner_user_id=user["userId"], settings=get_settings(),
                skip_calendar=body.skipCalendar,
                skip_follow_up_invite=body.skipFollowUpInvite,
                # Attaching an attendee the mentor cannot edit (edit: own)
                # is retried under the provisioning admin — same foreign-record
                # escalation co-mentor linking uses. See _link_or_escalate.
                admin_factory=admin_client_factory(get_settings()),
                invitation=body.invitation,
                invitation_message=body.invitationMessage,
                actor_name=user.get("name") or "",
                meeting_transcribed=body.meetingTranscribed,
                **({"calendar_entry": entry_id} if entry_id else {}),
            )
        except service.CalendarEntryRefused as exc:
            raise _entry_refused(exc)
        except service.SessionError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not create session")
        log.info(
            "session created on %s/%s by %s (fields: %s)",
            cfg.parent_entity, parent_id, user["userName"],
            ", ".join(sorted(body.changes)) or "-",
        )
        if result.get("id"):
            _label = (result.get("name") or "session").strip()
            _status = result.get("status")
            await action_log.log_action(
                app=cfg.title, category=action_log.CAT_SESSION,
                action=action_log.ACT_SESSION_RECORDED,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"Session recorded: {_label}"
                + (f" ({_status})." if _status else "."),
                actor_id=user["userId"], actor_name=user["name"],
                details={"sessionId": result.get("id"), "status": _status,
                         "sessionType": result.get("sessionType")},
            )
        _eng = result.get("engagement") or {}
        if _eng.get("activated"):
            await action_log.log_action(
                app=cfg.title, category=action_log.CAT_STATUS,
                action=action_log.ACT_ENGAGEMENT_ACTIVATED,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"Engagement activated: {_eng.get('from')} → {_eng.get('to')} "
                "(first completed session).",
                actor_id=user["userId"], actor_name=user["name"], details=_eng,
            )
        await _log_invitation(client, result, user, parent_id)
        await _log_follow_up(result, user)
        await _log_invitation(client, result.get("followUp"), user, parent_id)
        await service.mark_attendees(
            cfg, client, result, parent_id=parent_id, user_id=user["userId"])
        return result

    async def _log_follow_up(result: dict, user: dict) -> None:
        """Action-history entry for a follow-up session the save auto-created
        (the Completed-with-next-date rule)."""
        fu = result.get("followUp") or {}
        if not fu.get("created") or not fu.get("parentId"):
            return
        await action_log.log_action(
            app=cfg.title, category=action_log.CAT_SESSION,
            action=action_log.ACT_SESSION_RECORDED,
            parent_type=cfg.parent_entity, parent_id=fu["parentId"],
            summary="Next session scheduled automatically from the completed "
            f"session's agreed date: {fu.get('name') or fu.get('id')}.",
            actor_id=user["userId"], actor_name=user["name"],
            details={"sessionId": fu.get("id"), "dateStart": fu.get("dateStart"),
                     "autoCreated": True},
        )

    @router.put("/sessions/{session_id}")
    async def update_session(session_id: str, body: SessionIn, request: Request) -> dict:
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            result = await service.update_session(
                cfg, client, session_id, body.changes, body.attendees,
                user_id=user["userId"], settings=get_settings(),
                skip_follow_up_invite=body.skipFollowUpInvite,
                # Attaching/removing an attendee the mentor cannot edit
                # (edit: own) is retried under the provisioning admin — the
                # foreign-record escalation co-mentor linking uses.
                admin_factory=admin_client_factory(get_settings()),
                invitation=body.invitation,
                invitation_message=body.invitationMessage,
                actor_name=user.get("name") or "",
                meeting_transcribed=body.meetingTranscribed,
            )
        except service.SessionError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not save session")
        log.info(
            "session CSession/%s saved by %s (fields: %s)",
            session_id, user["userName"], ", ".join(sorted(body.changes)) or "-",
        )
        _eng = result.get("engagement") or {}
        _eng_id = result.get("engagementId") or result.get("parentId")
        if _eng.get("activated") and _eng_id:
            await action_log.log_action(
                app=cfg.title, category=action_log.CAT_STATUS,
                action=action_log.ACT_ENGAGEMENT_ACTIVATED,
                parent_type=cfg.parent_entity, parent_id=_eng_id,
                summary=f"Engagement activated: {_eng.get('from')} → {_eng.get('to')} "
                "(first completed session).",
                actor_id=user["userId"], actor_name=user["name"], details=_eng,
            )
        await _log_invitation(client, result, user)
        await _log_follow_up(result, user)
        await _log_invitation(client, result.get("followUp"), user)
        await service.mark_attendees(cfg, client, result, user_id=user["userId"])
        return result

    # --- session invitations (#140, prds/140-session-invitations-plan.md) ------

    async def _log_invitation(
        client, result: Optional[dict], user: dict, parent_id: Optional[str] = None,
    ) -> None:
        """One action-history entry for what a save or a send did to a
        session's invitation (sent, update sent, saved without notifying,
        saved without inviting, cancelled, not sent), with old and new values
        as ``{"from", "to"}``. The actor is the member who made the change,
        never the calendar's organizer. Nothing is recorded where the save
        left the invitation alone (``calendar.action`` absent), which is every
        save with session invitations off."""
        cal = (result or {}).get("calendar") or {}
        act = cal.get("action")
        pid = parent_id or cal.get("parentId")
        if not act or not pid:
            return
        from sessions import gcal  # lazy — gcal imports sessions.service

        action, lead = gcal.ACTION_WORDS.get(act, (act, "Session invitation"))
        label = ((result or {}).get("name") or "session").strip()
        state = cal.get("invitation") or {}
        await action_log.record_action(
            client,
            app=cfg.title, category=action_log.CAT_SESSION, action=action,
            parent_type=cfg.parent_entity, parent_id=pid,
            summary=f"{lead}: {label}.",
            actor_id=user["userId"], actor_name=user["name"],
            details={
                "sessionId": (result or {}).get("id"),
                "fields": cal.get("fields") or {},
                "organizerId": state.get("organizerId"),
                "invited": [p.get("email") for p in cal.get("invited") or []],
                **({"reason": cal.get("reason")} if cal.get("reason") else {}),
            },
            outcome="Failure" if act == gcal.ACTION_FAILED else "Success",
        )

    def _require_invitations() -> None:
        """404, in the words of an unknown address, while the switch is off."""
        if not service.invitations_switch_on():
            raise HTTPException(status_code=404, detail="Not found")

    @router.post("/sessions/invitation/preview")
    async def invitation_preview(body: InvitationPreviewIn, request: Request) -> dict:
        """What saving the session as the form stands would send: who is
        invited at which address, who is not and why, the title, time, link
        and message, and what changed in words. Reads only; records nothing."""
        user = _require_user(request)
        _require_invitations()
        settings = get_settings()
        from sessions import gcal  # lazy — gcal imports sessions.service

        try:
            return await gcal.invitation_preview(
                settings, cfg, client_for(settings, user), user["userId"],
                session_id=(body.sessionId or "").strip() or None,
                parent_id=(body.parentId or "").strip() or None,
                changes=body.changes, attendees=body.attendees,
                message=body.invitationMessage,
                actor_name=user.get("name") or "", time_zone=body.timeZone,
            )
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not prepare the invitation")

    @router.get("/sessions/{session_id}/invitation")
    async def invitation_state(session_id: str, request: Request) -> dict:
        """The saved session's Invitation section: its stored state and each
        invitee's answer read from Google now. A calendar that cannot be read
        gives no answers and no error. Reads only; records nothing."""
        user = _require_user(request)
        _require_invitations()
        settings = get_settings()
        from sessions import gcal  # lazy — gcal imports sessions.service

        try:
            return await gcal.invitation_state(
                settings, cfg, client_for(settings, user), user["userId"], session_id)
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the invitation")

    @router.post("/sessions/{session_id}/invitation/send")
    async def invitation_send(
        session_id: str, body: InvitationSendIn, request: Request,
    ) -> dict:
        """Send invitation / Send again / Send update: make the event if there
        is none and email the invitees, or bring the event up to date and
        email every invitee. Answers with the session as a save does
        (``calendar``, ``invitation``); a failure at Google is
        ``calendar.ok = false`` with the reason in words, never an error."""
        user = _require_user(request)
        _require_invitations()
        settings = get_settings()
        client = client_for(settings, user)
        try:
            result = await service.send_invitation(
                cfg, client, session_id, user_id=user["userId"], settings=settings,
                message=body.invitationMessage, actor_name=user.get("name") or "",
                meeting_transcribed=body.meetingTranscribed,
            )
        except service.SessionError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not send the invitation")
        log.info("session CSession/%s invitation send by %s -> %s",
                 session_id, user["userName"],
                 (result.get("calendar") or {}).get("action") or "nothing sent")
        await _log_invitation(client, result, user)
        await service.mark_attendees(cfg, client, result, user_id=user["userId"])
        return result

    # --- outside invitees (#140, task 4; rulings SI2, SI3, SI4) -----------------

    @router.post("/records/{parent_id}/outside-invitees")
    async def outside_invitee(
        parent_id: str, body: OutsideInviteeIn, request: Request,
    ) -> dict:
        """Find, or make, the Contact of a person to invite to ONE session of
        this record who is not one of its contacts
        (``sessions.outside_invitees.find_or_make``). The Contact is not
        linked to the record, and not to a session here: the page lists its id
        among the session's attendees and the session's save links it. 404
        while ``SESSION_INVITATIONS`` is off. ``find`` reads only and records
        nothing; an added invitee is recorded in the action history."""
        user = _require_user(request)
        _require_invitations()
        settings = get_settings()
        client = client_for(settings, user)
        # The organization-wide key: the same client the contacts engine
        # uses (a test puts one CRM in its place), the dry-run one on dev.
        system = service.contacts_system() or _api_client(settings)
        try:
            result = await outside_invitees.find_or_make(
                cfg, client, system, parent_id, body.model_dump(exclude={"mode"}),
                mode=(body.mode or "").strip() or outside_invitees.MODE_FIND,
                user_id=user["userId"],
            )
        except outside_invitees.NotInvitable as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        except service.SessionError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not add this person")
        if result.get("added") or result.get("created"):
            person = result.get("contact") or {}
            access = result.get("access") or {}
            log.info("outside invitee Contact/%s (%s) for %s/%s by %s",
                     person.get("id"), "created" if result.get("created") else "known",
                     cfg.parent_entity, parent_id, user["userName"])
            await action_log.record_action(
                client,
                app=cfg.title, category=action_log.CAT_SESSION,
                action=outside_invitees.ACT_OUTSIDE_INVITEE,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=outside_invitees.summary(result),
                actor_id=user["userId"], actor_name=user["name"],
                details={
                    "contactId": person.get("id"),
                    "created": bool(result.get("created")),
                    "invitedAt": person.get("inviteAt"),
                    "chapterMember": bool(person.get("chapterMember")),
                    "fields": access.get("fields") or {},
                    **({"errors": access["errors"]} if access.get("errors") else {}),
                },
            )
        result["access"] = manager_access.public(result.get("access"))
        return result

    if cfg.supports_comentor:

        @router.get("/mentors")
        async def mentors(request: Request) -> dict:
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                return {"mentors": await service.mentor_options(
                    client, mentoring=cfg.parent_entity == service.ENGAGEMENT)}
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load mentors")

        @router.post("/records/{parent_id}/comentors")
        async def add_comentor(parent_id: str, body: CoMentorIn, request: Request) -> dict:
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                result = await service.add_comentor(
                    client, parent_id, body.mentorProfileId,
                    actor=user.get("name") or user.get("userName"), cfg=cfg,
                    # A foreign-record denial (the OTHER mentor's profile) is
                    # retried under the provisioning admin — see
                    # service._link_or_escalate.
                    admin_factory=admin_client_factory(get_settings()),
                )
            except service.SessionError as exc:
                raise HTTPException(status_code=409, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, f"Could not add the {cfg.comanager_word}")
            await action_log.log_action(
                app=cfg.title, category=action_log.CAT_ASSIGNMENT,
                action=(action_log.ACT_COMENTOR_ADDED if cfg.parent_entity == "CEngagement"
                        else action_log.ACT_COMANAGER_ADDED),
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"{cfg.comanager_word.capitalize()} added.",
                actor_id=user["userId"], actor_name=user["name"],
                details={"mentorProfileId": body.mentorProfileId, **(result or {})},
            )
            # DOC-09: the co-mentor gains the engagement folder's Commenter
            # grant in the same action that grants the entitlement. Best-effort
            # — a failure never fails the add (nightly reconciliation backstop).
            await doc_grants.sync_record_grants_safe(
                get_settings(), cfg.parent_entity, parent_id
            )
            return _attach_access(result, await _manager_access(parent_id, user))

        @router.delete("/records/{parent_id}/comentors/{mentor_profile_id}")
        async def remove_comentor(
            parent_id: str, mentor_profile_id: str, request: Request
        ) -> dict:
            """Detach a co-mentor (the additionalMentors relation only — the
            assigned mentor is managed in Client Administration)."""
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                result = await service.remove_comentor(
                    client, parent_id, mentor_profile_id,
                    actor=user.get("name") or user.get("userName"), cfg=cfg,
                    admin_factory=admin_client_factory(get_settings()),
                )
            except EspoError as exc:
                raise _crm_failure(request, exc, f"Could not remove the {cfg.comanager_word}")
            await action_log.log_action(
                app=cfg.title, category=action_log.CAT_ASSIGNMENT,
                action=(action_log.ACT_COMENTOR_REMOVED if cfg.parent_entity == "CEngagement"
                        else action_log.ACT_COMANAGER_REMOVED),
                parent_type=cfg.parent_entity, parent_id=parent_id,
                summary=f"{cfg.comanager_word.capitalize()} removed.",
                actor_id=user["userId"], actor_name=user["name"],
                details={"mentorProfileId": mentor_profile_id, **(result or {})},
            )
            # DOC-09: revocation rides the same action that ends the
            # entitlement (best-effort, reconciliation backstop).
            await doc_grants.sync_record_grants_safe(
                get_settings(), cfg.parent_entity, parent_id
            )
            return _attach_access(
                result, await _manager_access(parent_id, user, [mentor_profile_id]))

    if cfg.supports_comentor and cfg.parent_manager_link and cfg.parent_entity != "CEngagement":
        # "Make primary" on a CBM contact (v0.253.0) — partner + funder only:
        # an engagement's mentor is re-assigned in Client Administration by
        # ruling, so the mentor router never carries this route.

        @router.post("/records/{parent_id}/comentors/{mentor_profile_id}/primary")
        async def promote_comanager(
            parent_id: str, mentor_profile_id: str, request: Request
        ) -> dict:
            """Make an additional manager the record's manager; the former
            manager becomes an additional manager."""
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                result = await service.promote_comanager(
                    cfg, client, parent_id, mentor_profile_id,
                    actor=user.get("name") or user.get("userName"),
                    admin_factory=admin_client_factory(get_settings()),
                )
            except service.SessionError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, f"Could not change the {cfg.manager_role_label.lower()}")
            if result.get("changed"):
                await action_log.log_action(
                    app=cfg.title, category=action_log.CAT_ASSIGNMENT,
                    action=action_log.ACT_MANAGER_SET,
                    parent_type=cfg.parent_entity, parent_id=parent_id,
                    summary=f"{cfg.manager_role_label} set to {result.get('name')}.",
                    actor_id=user["userId"], actor_name=user["name"], details=result,
                )
                # The reverse links moved, so the Drive grants follow (DOC-09,
                # best-effort — nightly reconciliation backstop).
                await doc_grants.sync_record_grants_safe(
                    get_settings(), cfg.parent_entity, parent_id
                )
                # Both stay managers (the former one as additional), so this
                # grants only; it repairs any stamp the two were missing.
                _attach_access(result, await _manager_access(parent_id, user))
            return result

    # --- Communications tab (Gmail conversation integration) -----------------
    # Everything below 503s unless GMAIL_SYNC is enabled; the frontend keeps
    # its sample-data scaffold in that case (config.commsEnabled).

    def _comms_ready():
        """(settings, comms_store) — or a 503 when the integration is off."""
        settings = get_settings()
        if not settings.gmail_sync:
            raise HTTPException(status_code=503, detail="The email integration isn't enabled.")
        store = comms_service.get_store(settings)
        if store is None:
            raise HTTPException(
                status_code=503, detail="The email integration needs the database."
            )
        return settings, store

    def _api_client(settings):
        from core.espo import DryRunEspoClient, EspoClient

        if settings.espo_dry_run:
            return DryRunEspoClient()
        return EspoClient(
            settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds
        )

    def _comms_error(exc: comms_service.CommsError) -> HTTPException:
        return HTTPException(status_code=400, detail=str(exc))

    @router.get("/records/{parent_id}/conversations")
    async def conversations(parent_id: str, request: Request) -> dict:
        user = _require_user(request)
        _, store = _comms_ready()
        client = client_for(get_settings(), user)
        try:
            rows = await comms_service.list_conversations(client, cfg.parent_entity, parent_id)
            # unread + awaiting-reply badges (best-effort decoration).
            await comms_service.enrich_conversation_rows(
                client, store, user["userName"], rows
            )
            return {"conversations": rows}
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load conversations")

    @router.post("/records/unread")
    async def records_unread(body: UnreadIn, request: Request) -> dict:
        """Per-record unread/awaiting counts for the grid's blue "● N" chips
        (§4.2). The frontend calls this AFTER the grid renders and posts the
        visible record ids, so it never blocks the grid and matches the page.
        Pure decoration — 503/empty when email is off; a read failure yields an
        empty map (no chips), never an error the grid must handle."""
        user = _require_user(request)
        _, store = _comms_ready()
        client = client_for(get_settings(), user)
        pairs = [(cfg.parent_entity, rid) for rid in body.recordIds[:200] if rid]
        records = await comms_service.record_unread_map(
            client, store, user["userName"], pairs
        )
        return {"records": records}

    @router.get("/conversations/{conversation_id}")
    async def conversation_detail(
        conversation_id: str, request: Request, parentId: str = ""
    ) -> dict:
        user = _require_user(request)
        _, store = _comms_ready()
        client = client_for(get_settings(), user)
        try:
            # parentId (the open record) scopes the per-message attachment
            # chips — filings are per record, so the chips must be too.
            thread = await comms_service.get_conversation(
                client, conversation_id,
                store=store,
                parent_entity=cfg.parent_entity if parentId else None,
                parent_id=parentId or None,
            )
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the conversation")
        # Opening the thread stamps it read for THIS user (unread badges).
        try:
            await store.mark_seen(user["userName"], conversation_id)
        except Exception as exc:  # noqa: BLE001 — a read stamp never blocks reading
            log.warning("mark_seen failed for %s: %s", user.get("userName"), exc)
        return thread

    @router.post("/records/{parent_id}/conversations/{conversation_id}/exclude")
    async def exclude_conversation(
        parent_id: str, conversation_id: str, request: Request
    ) -> dict:
        user = _require_user(request)
        settings, store = _comms_ready()
        try:
            # D5: the unlink runs as the signed-in user (their ACL, their name
            # in Espo history) — not the privileged API key.
            await comms_service.exclude_conversation(
                client_for(settings, user), store, cfg.parent_entity, parent_id,
                conversation_id, user.get("userName", ""),
            )
        except comms_service.CommsError as exc:
            raise HTTPException(status_code=502, detail=str(exc))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not hide the conversation")
        log.info(
            "conversation %s hidden from %s/%s by %s",
            conversation_id, cfg.parent_entity, parent_id, user.get("userName"),
        )
        return {"status": "ok"}

    @router.get("/communications/{communication_id}/original")
    async def communication_original(communication_id: str, request: Request) -> dict:
        """View original (§3.2): the complete message — real formatting,
        inline images — fetched on demand from the SOURCE mailbox under the
        service delegation. The stored CCommunication row is read first AS THE
        SIGNED-IN USER, so their CRM ACL is the gate (the same one that let
        them read the thread); every access is provenance-logged."""
        user = _require_user(request)
        settings, _ = _comms_ready()
        client = client_for(settings, user)
        try:
            return await comms_service.get_original(
                settings, client, communication_id,
                cid_base=(
                    f"/{cfg.slug}/api/communications/{communication_id}/original/cid"
                ),
                acting_user=user.get("userName", ""),
            )
        except comms_service.OriginalGoneError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except comms_service.CommsError as exc:
            raise _comms_error(exc)
        except GmailError as exc:
            log.warning("original fetch failed (%s): %s", cfg.slug, exc)
            raise HTTPException(
                status_code=502,
                detail="Couldn't fetch the original from the mailbox — try again.",
            )
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the original message")

    @router.get("/communications/{communication_id}/original/cid/{content_id}")
    async def communication_original_cid(
        communication_id: str, content_id: str, request: Request
    ) -> Response:
        """Inline-image subresource for the View original render (one ``cid:``
        part's bytes). Same ACL gate + provenance logging as the original."""
        user = _require_user(request)
        settings, _ = _comms_ready()
        client = client_for(settings, user)
        try:
            part = await comms_service.get_original_part(
                settings, client, communication_id, content_id,
                acting_user=user.get("userName", ""),
            )
        except comms_service.OriginalGoneError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except comms_service.CommsError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except GmailError as exc:
            log.warning("original cid fetch failed (%s): %s", cfg.slug, exc)
            raise HTTPException(
                status_code=502, detail="Couldn't fetch the image — try again."
            )
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the image")
        return Response(
            content=part["data"],
            media_type=part["mime_type"],
            headers={"Cache-Control": "private, max-age=86400"},
        )

    @router.get("/mailbox")
    async def mailbox(request: Request) -> dict:
        """The signed-in user's own CBM send-from address (their profile's
        ``cbmEmail`` — the same resolution the send path uses), shown as the
        compose dialog's From line. ``null`` when no linked profile / no CBM
        email; the send itself reports why."""
        user = _require_user(request)
        settings = get_settings()
        client = client_for(settings, user)
        try:
            box = await service.resolve_user_mailbox(client, user["userId"])
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not look up your mailbox")
        # sendEnabled feeds the shared quickmail widget (grid-page peeks —
        # no open record, so the record-scoped compose can't be used).
        # signature: the user's EspoCRM Preferences signature, seeded into the
        # compose body (best-effort — "" when unset/unreadable).
        return {
            "mailbox": box,
            "sendEnabled": bool(settings.gmail_sync and box),
            "signature": await comms_service.user_signature(client, user["userId"]),
        }

    @router.get("/mailsearch")
    async def mailsearch(q: str, request: Request) -> dict:
        user = _require_user(request)
        settings, _ = _comms_ready()
        client = client_for(settings, user)
        try:
            gmail = await comms_service.gmail_for_user(settings, client, user)
            return {"threads": await comms_service.search_mailbox(gmail, q)}
        except comms_service.CommsError as exc:
            raise _comms_error(exc)
        except GmailError as exc:
            log.warning("mailsearch failed (%s): %s", cfg.slug, exc)
            raise HTTPException(status_code=502, detail="Couldn't reach the mailbox — try again.")
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not search the mailbox")

    @router.post("/records/{parent_id}/conversations/include")
    async def include_thread(parent_id: str, body: IncludeIn, request: Request) -> dict:
        user = _require_user(request)
        settings, store = _comms_ready()
        client = client_for(settings, user)
        try:
            gmail = await comms_service.gmail_for_user(settings, client, user)
            conv_id = await comms_service.include_thread(
                settings=settings, api_client=_api_client(settings), store=store,
                gmail=gmail, cfg=cfg, parent_id=parent_id,
                gmail_thread_id=body.gmailThreadId, user=user,
            )
            return {"status": "ok", "conversationId": conv_id}
        except comms_service.CommsError as exc:
            raise _comms_error(exc)
        except GmailError as exc:
            log.warning("include failed (%s): %s", cfg.slug, exc)
            raise HTTPException(status_code=502, detail="Couldn't reach the mailbox — try again.")
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not add the conversation")

    @router.get("/records/{parent_id}/communications/{communication_id}/attachments")
    async def forward_attachments(
        parent_id: str, communication_id: str, request: Request
    ) -> dict:
        """The forwardable (real, non-inline) attachments of a stored message —
        the chips the forward compose pre-fills (§4.1). The CCommunication row
        is read AS THE USER (their CRM ACL is the gate, like View original);
        the bytes are fetched at SEND time, not here."""
        user = _require_user(request)
        settings, _ = _comms_ready()
        client = client_for(settings, user)
        try:
            items = await comms_service.list_forward_attachments(
                settings, client, communication_id,
                acting_user=user.get("userName", ""),
            )
            return {"attachments": items}
        except comms_service.OriginalGoneError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except comms_service.CommsError as exc:
            raise _comms_error(exc)
        except GmailError as exc:
            log.warning("forward attachment list failed (%s): %s", cfg.slug, exc)
            raise HTTPException(
                status_code=502,
                detail="Couldn't read the message's attachments — try again.",
            )
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not read the message's attachments")

    async def _resolve_forward_attachments(
        settings, client, user, attachments: list[dict]
    ) -> list[dict]:
        """Turn ``{"forwardCommunicationId", "partIndex"}`` chips into the
        local-upload shape at send time — the original's bytes fetched live
        from the source mailbox (service delegation, provenance-logged). Any
        failure BLOCKS the send (ET-131): a forward never silently drops the
        attachment that was the reason to forward."""
        if not any(a.get("forwardCommunicationId") for a in attachments):
            return attachments
        import base64 as b64

        out: list[dict] = []
        for a in attachments:
            comm_id = (a.get("forwardCommunicationId") or "").strip()
            if not comm_id:
                out.append(a)
                continue
            name = a.get("filename") or "attachment"
            try:
                fname, ctype, data = await comms_service.fetch_forward_attachment(
                    settings, client, comm_id, a.get("partIndex"),
                    acting_user=user.get("userName", ""),
                )
            except comms_service.OriginalGoneError:
                raise comms_service.CommsError(
                    f"The message being forwarded (with \"{name}\") no longer exists "
                    "in Gmail — remove the attachment and send again."
                )
            except comms_service.CommsError:
                raise
            except GmailError as exc:
                log.warning("forward attachment fetch failed (%s): %s", cfg.slug, exc)
                raise comms_service.CommsError(
                    f"Couldn't fetch the forwarded attachment \"{name}\" — the "
                    "message was NOT sent. Remove the attachment or try again."
                )
            out.append({
                "filename": fname, "contentType": ctype,
                "dataBase64": b64.b64encode(data).decode("ascii"),
            })
        return out

    async def _resolve_document_attachments(
        settings, client, user, parent_id: str, attachments: list[dict]
    ) -> list[dict]:
        """Turn ``{"documentId": …}`` chips (the record's Documents tab) into
        the local-upload shape at send time: the document's ORIGINAL bytes,
        fetched through the same record-scoped path as the Download action —
        a doc id never resolves through another record's route. Any failure
        raises CommsError so the send is BLOCKED, never sent incomplete
        (the ET-131 contract, extended to document attachments)."""
        if not any(a.get("documentId") for a in attachments):
            return attachments
        import base64 as b64

        if not settings.gdrive_docs:
            raise comms_service.CommsError(
                "Document attachments aren't available — the document "
                "integration isn't enabled."
            )
        dstore = docs_service.get_store(settings)
        if dstore is None:
            raise comms_service.CommsError(
                "Document attachments need the database — remove them and send."
            )
        drive = await docs_service.drive_for_user(settings, client, user)
        out: list[dict] = []
        for a in attachments:
            doc_id = (a.get("documentId") or "").strip()
            if not doc_id:
                out.append(a)
                continue
            name = a.get("filename") or "document"
            try:
                doc = await docs_service.fetch_document(
                    dstore, drive, cfg.parent_entity, parent_id, doc_id,
                    original=True,
                )
            except docs_service.DocsNotFound:
                raise comms_service.CommsError(
                    f"The attached document \"{name}\" isn't on this record "
                    "anymore — remove the attachment and send again."
                )
            except DriveError as exc:
                log.warning("document attachment fetch failed (%s): %s", cfg.slug, exc)
                raise comms_service.CommsError(
                    f"Couldn't fetch the document \"{name}\" from Google Drive — "
                    "the message was NOT sent. Remove the attachment or try again."
                )
            out.append({
                "filename": doc["filename"],
                "contentType": doc["mime_type"],
                "dataBase64": b64.b64encode(doc["data"]).decode("ascii"),
            })
        return out

    @router.post("/records/{parent_id}/messages")
    async def send_message(parent_id: str, body: SendIn, request: Request) -> dict:
        user = _require_user(request)
        settings, store = _comms_ready()
        client = client_for(settings, user)
        try:
            attachments = await _resolve_document_attachments(
                settings, client, user, parent_id, body.attachments
            )
            attachments = await _resolve_forward_attachments(
                settings, client, user, attachments
            )
            gmail = await comms_service.gmail_for_user(settings, client, user)
            result = await comms_service.send_message(
                settings=settings, api_client=_api_client(settings), store=store,
                gmail=gmail, cfg=cfg, parent_id=parent_id, user=user,
                to=body.to, cc=body.cc, bcc=body.bcc,
                subject=body.subject, body_html=body.body,
                reply_to_communication_id=body.replyToCommunicationId,
                allow_unknown_recipients=body.allowUnknownRecipients,
                user_client=client, attachments=attachments,
            )
            # An outbound email from this record is a contact — advance the
            # record's last-contact date (best-effort; the helper swallows any
            # failure, so it never affects the send that already succeeded).
            from datetime import datetime, timezone
            await service.touch_last_contact(
                cfg, client, parent_id, datetime.now(timezone.utc)
            )
            return {"status": "ok", **result}
        except comms_service.CommsError as exc:
            raise _comms_error(exc)
        except GmailError as exc:
            log.warning("send failed (%s): %s", cfg.slug, exc)
            raise HTTPException(status_code=502, detail="Couldn't send the message — try again.")
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not send the message")

    # --- Email templates (ET) — EspoCRM renders, the app sends -------------
    # The picker lists what the ACTING USER may see (ET-100/101); parse
    # returns the rendered, editable draft (ET-110..112). Both need the Gmail
    # integration on — templates are only useful where sending works.

    @router.get("/emailtemplates")
    async def email_templates(request: Request, q: str = "") -> dict:
        user = _require_user(request)
        _comms_ready()
        client = client_for(get_settings(), user)
        try:
            return await comms_templates.list_templates(
                client, q=q, context=comms_templates.CONTEXT_BY_PARENT.get(cfg.parent_entity),
            )
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load email templates")

    @router.post("/records/{parent_id}/emailtemplates/{template_id}/parse")
    async def email_template_parse(
        parent_id: str, template_id: str, body: TemplateParseIn, request: Request
    ) -> dict:
        user = _require_user(request)
        _comms_ready()
        client = client_for(get_settings(), user)
        try:
            # {CMentorProfile.*} — the most common template link — resolves
            # via prepare()'s related record: the record's own manager, else
            # the sender's linked profile.
            profile_id = await comms_templates.related_manager_profile(
                client, user_id=user["userId"],
                parent_entity=cfg.parent_entity, parent_id=parent_id,
                manager_link=cfg.parent_manager_link,
            )
            return await comms_templates.parse_template(
                client, template_id,
                parent_type=cfg.parent_entity, parent_id=parent_id,
                email_address=body.emailAddress or None,
                related_type="CMentorProfile" if profile_id else None,
                related_id=profile_id,
            )
        except EspoError as exc:
            # ET-114: non-destructive — the frontend leaves the draft untouched.
            raise _crm_failure(request, exc, "Could not apply the template")

    # (POST /emailwriteback — the ET-142 retry — registers via
    # register_quicksend below, shared with the record-less compose surface.)

    @router.get("/contactlookup")
    async def contact_lookup(email: str, request: Request) -> dict:
        """CRM-wide: does any contact already carry this email address?
        Drives the compose dialog's add-existing-vs-create branch."""
        user = _require_user(request)
        _comms_ready()
        client = client_for(get_settings(), user)
        try:
            return await comms_service.lookup_contact_by_email(client, email)
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not look up the address")

    @router.get("/companies")
    async def companies(request: Request, q: str = "") -> dict:
        user = _require_user(request)
        _comms_ready()
        client = client_for(get_settings(), user)
        try:
            return {"companies": await comms_service.search_companies(client, q)}
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load companies")

    @router.post("/contacts/{contact_id}/addresses")
    async def add_contact_address(contact_id: str, body: AddressIn, request: Request) -> dict:
        user = _require_user(request)
        _comms_ready()
        client = client_for(get_settings(), user)
        try:
            await comms_service.add_contact_address(client, contact_id, body.address)
            return {"status": "ok"}
        except comms_service.CommsError as exc:
            raise _comms_error(exc)
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not update the contact")

    # --- Documents tab (Google Drive document management — DOC-MGMT) ----------
    # Everything below 503s unless GDRIVE_DOCS is enabled; the frontend shows a
    # "coming soon" placeholder in that case (config.docsEnabled). The list
    # renders from the app_document metadata table only (no Drive call, DOC-02);
    # uploads go to the shared drive as the signed-in user (DOC-01). Phase 2:
    # in-app viewing streams through /content (DOC-03/04, browser-cached via
    # modifiedTime-versioned URLs — DOC-06) and /refresh lazily re-syncs
    # modifiedTimes on tab open (DOC-02 completion).

    def _docs_ready():
        """(settings, document_store) — or a 503 when the integration is off."""
        settings = get_settings()
        if not settings.gdrive_docs:
            raise HTTPException(
                status_code=503, detail="The document integration isn't enabled."
            )
        store = docs_service.get_store(settings)
        if store is None:
            raise HTTPException(
                status_code=503, detail="The document integration needs the database."
            )
        return settings, store

    @router.get("/records/{parent_id}/documents")
    async def documents(
        parent_id: str, request: Request, includeArchived: bool = False
    ) -> dict:
        user = _require_user(request)
        settings, store = _docs_ready()
        # Per-record ACL read AS THE USER (review docs-D6): upload/content/
        # refresh all gate on it — without it here, document METADATA
        # (filenames, uploaders, Drive links) was enumerable across ACL
        # boundaries by anyone past the team gate.
        client = client_for(settings, user)
        try:
            await client.get(cfg.parent_entity, parent_id, select="name")
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load documents")
        rows = await docs_service.list_documents(
            store, cfg.parent_entity, parent_id, include_archived=includeArchived
        )
        return {
            "documents": rows,
            "docTypes": settings.gdrive_doc_types_list,
            "maxFileMb": settings.gdrive_max_file_mb,
        }

    @router.post("/records/{parent_id}/documents")
    async def upload_document(
        parent_id: str, request: Request, filename: str = "", docType: str = ""
    ) -> dict:
        """Upload one file (raw request body; filename/docType as query params,
        MIME from the Content-Type header) to the record's Drive folder, then
        record it in the metadata table (rollback on failure — DOC-01)."""
        user = _require_user(request)
        settings, store = _docs_ready()
        client = client_for(settings, user)
        data = await request.body()
        # Receipt log BEFORE any processing: an upload that dies later is
        # diagnosable from the run logs (who, what, how big).
        log.info(
            "document upload received (%s %s): %r %d bytes as %s",
            cfg.slug, parent_id, filename, len(data), user.get("userName"),
        )
        try:
            # Read the parent as the user: their ACL must allow the record, and
            # its name feeds the human-readable folder. Engagement anchors also
            # resolve their parent CLIENT at upload time (PRD v1.2 D-07 — the
            # engagement folder nests inside the client's folder), reusing the
            # same company link + client-profile fallback the rest of the tools
            # use (fill_company_fallback). Unresolvable client => no nesting,
            # never a blocked upload (folders are for human browsing only).
            select, client_id, client_name = "name", None, None
            nested = cfg.parent_entity == "CEngagement" and cfg.company_fallback
            if nested:
                own_id, own_name, via_id = cfg.company_fallback[:3]
                select = f"name,{own_id},{own_name},{via_id}"
            parent = await client.get(cfg.parent_entity, parent_id, select=select)
            if nested:
                await service.fill_company_fallback(cfg, client, [parent])
                client_id = parent.get(own_id) or None
                client_name = parent.get(own_name) or ""
            drive = await docs_service.drive_for_user(settings, client, user)
            row = await docs_service.upload_document(
                settings, store, drive,
                entity_type=cfg.parent_entity,
                record_id=parent_id,
                record_name=parent.get("name") or "",
                filename=filename,
                mime_type=request.headers.get("content-type", ""),
                doc_type=docType,
                data=data,
                client_id=client_id,
                client_name=client_name,
            )
            # DOC-08 (CRM folder-link write-back, self-healing on every upload)
            # + DOC-09 (folder-creation grants). Best-effort by contract —
            # never fails the upload.
            await docs_service.post_upload_hooks(
                settings, drive, cfg.parent_entity, parent_id, row
            )
            return {"status": "ok", "document": row}
        except docs_service.DocsError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except DriveError as exc:
            log.warning("document upload failed (%s): %s", cfg.slug, exc)
            raise HTTPException(
                status_code=502, detail="Couldn't reach Google Drive — try again."
            )
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not upload the document")

    @router.get("/records/{parent_id}/documents/{doc_id}/content")
    async def document_content(
        parent_id: str, doc_id: str, request: Request, original: bool = False
    ) -> Response:
        """DOC-03: stream the document's bytes through the app. The parent
        record is read first AS THE USER (their CRM ACL gates viewing, exactly
        like the upload). Default = viewing: Google-native AND Office formats
        arrive as PDF (DOC-04 / convert-on-view). ``?original=true`` = the
        Download action: the stored file's exact bytes as an attachment, so
        the user opens it in their locally installed application. Served
        immutable — the frontend versions the URL by modifiedTime, so the
        browser is the cache (DOC-06)."""
        user = _require_user(request)
        settings, store = _docs_ready()
        client = client_for(settings, user)
        try:
            await client.get(cfg.parent_entity, parent_id, select="name")
            drive = await docs_service.drive_for_user(settings, client, user)
            if original:
                # Stream the raw bytes (P2): large originals no longer buffer
                # whole in memory. Google-native files (no native bytes) fall
                # through to the buffered export path below.
                streamed = await docs_service.stream_original(
                    store, drive, cfg.parent_entity, parent_id, doc_id
                )
                if streamed is not None:
                    return StreamingResponse(
                        streamed["stream"],
                        media_type=streamed["mime_type"],
                        headers=docs_service.content_headers(
                            streamed["filename"], attachment=True
                        ),
                    )
            doc = await docs_service.fetch_document(
                store, drive, cfg.parent_entity, parent_id, doc_id,
                original=original,
            )
        except docs_service.DocsNotFound as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except docs_service.DocsError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except DriveError as exc:
            log.warning("document fetch failed (%s): %s", cfg.slug, exc)
            raise HTTPException(
                status_code=502,
                detail=(
                    "Couldn't fetch the document from Google Drive — "
                    "try again, or use Open in Drive."
                ),
            )
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the document")
        return Response(
            content=doc["data"],
            media_type=doc["mime_type"],
            headers=docs_service.content_headers(doc["filename"], attachment=original),
        )

    @router.post("/records/{parent_id}/documents/refresh")
    async def refresh_documents(
        parent_id: str, request: Request, includeArchived: bool = False
    ) -> dict:
        """DOC-02 completion — lazy modifiedTime refresh: one files.list scoped
        to the record folder re-syncs each row's modifiedTime; changed rows come
        back flagged ``changedInDrive``. The frontend fires this AFTER rendering
        the list from metadata, so it never blocks the initial render."""
        user = _require_user(request)
        settings, store = _docs_ready()
        client = client_for(settings, user)
        try:
            await client.get(cfg.parent_entity, parent_id, select="name")
            drive = await docs_service.drive_for_user(settings, client, user)
            rows = await docs_service.refresh_documents(
                store, drive, cfg.parent_entity, parent_id,
                include_archived=includeArchived,
            )
            return {
                "documents": rows,
                "docTypes": settings.gdrive_doc_types_list,
                "maxFileMb": settings.gdrive_max_file_mb,
            }
        except docs_service.DocsError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except DriveError as exc:
            log.warning("document refresh failed (%s): %s", cfg.slug, exc)
            raise HTTPException(
                status_code=502, detail="Couldn't reach Google Drive — try again."
            )
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not refresh the documents")

    async def _document_lifecycle(
        parent_id: str, doc_id: str, request: Request, *, archive: bool
    ) -> dict:
        """DOC-07 shared handler: the parent record is read AS THE USER (their
        CRM ACL gates the action, like the upload); the Drive move + status
        flip run in docs.service (move first, flip after, rollback on a
        mid-failure — Doug's ruling 2026-07-17)."""
        user = _require_user(request)
        settings, store = _docs_ready()
        client = client_for(settings, user)
        try:
            await client.get(cfg.parent_entity, parent_id, select="name")
            drive = await docs_service.drive_for_user(settings, client, user)
            fn = (
                docs_service.archive_document if archive
                else docs_service.restore_document
            )
            row = await fn(store, drive, cfg.parent_entity, parent_id, doc_id)
            return {"status": "ok", "document": row}
        except docs_service.DocsNotFound as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except docs_service.DocsError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except DriveError as exc:
            log.warning(
                "document %s failed (%s): %s",
                "archive" if archive else "restore", cfg.slug, exc,
            )
            raise HTTPException(
                status_code=502, detail="Couldn't reach Google Drive — try again."
            )
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not update the document")

    @router.post("/records/{parent_id}/documents/{doc_id}/archive")
    async def archive_document(parent_id: str, doc_id: str, request: Request) -> dict:
        """DOC-07: soft-delete — the file moves to the record folder's
        /_Archived subfolder and the row leaves the default list."""
        return await _document_lifecycle(parent_id, doc_id, request, archive=True)

    @router.post("/records/{parent_id}/documents/{doc_id}/restore")
    async def restore_document(parent_id: str, doc_id: str, request: Request) -> dict:
        """DOC-07: reverse of archive — file back to the record folder,
        status back to active."""
        return await _document_lifecycle(parent_id, doc_id, request, archive=False)

    # POST /sendmail — the record-less quick send behind email links shown
    # OUTSIDE an open record (grid-page peeks). This router already serves its
    # own /mailbox above. See comms/quicksend.py.
    from comms.quicksend import register_quicksend

    register_quicksend(
        router, _require_user, client_for, _crm_failure, include_mailbox=False
    )

    return router
