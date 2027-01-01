"""The Session Management engine — domain-agnostic CRM reads/writes.

Every function takes a :class:`sessions.config.DomainConfig` so one code path
serves all three domains. All calls run as the logged-in user (their token), so
EspoCRM enforces their ACL on every entity touched.

Resolving "records I own": the manager (mentor / partner manager / sponsor
manager) is a ``CMentorProfile`` whose ``assignedUser`` is their login. We find
that profile, then read the parents through the reverse link the domain config
names (``engagements1`` / ``managedPartners`` / ``managedSponsors``). This avoids
filtering by a link attribute in a ``where`` clause, which prod's field ACL
forbids (see the assignedUserId lesson in assignments.service).
"""

from __future__ import annotations

from core.session_kinds import is_ambassador, where_mentoring
from core import member_kinds

from core import engagement_close as ENGAGEMENT_CLOSE
from core.branding import abbr, render_text

import asyncio
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional, Protocol
from zoneinfo import ZoneInfo

from assignments.service import (
    ACCOUNT,
    CLIENT_PROFILE,
    ENGAGEMENT_CONTACTS,
    assigned_user_id,
    is_assigned_to,
)
from assignments import stamps
from core import assignment_declines, inline_images, login_guard, long_lists
from core.config import get_settings
from core.crm_upsert import (
    COMPANY_SELECT, conflicting_website, create_dropping_invalid, fill_company_website,
    merge_company_type, _is_empty,
)
from core.espo import EspoError, is_forbidden, is_not_found
from core.phone import e164_or_none, format_us
from core.stream import post_stream_note
from . import manager_access

from .config import (
    CONTACT,
    CREATE_COMPANY_FIELDS,
    CREATE_CONTACT_FIELDS,
    CREATE_MANAGER_FIELD,
    CONTRIBUTION_EDIT_NAMES,
    CONTRIBUTION_ENUM_FIELDS,
    CONTRIBUTION_FIELDS,
    CONTRIBUTION_LIST_SELECT,
    DELIVERABLE_EDIT_NAMES,
    DELIVERABLE_ENUM_FIELDS,
    DELIVERABLE_FIELDS,
    DELIVERABLE_LIST_SELECT,
    DETAIL_SESSION_SELECT,
    GRANT_EDIT_NAMES,
    GRANT_ENUM_FIELDS,
    GRANT_FIELDS,
    GRANT_LIST_SELECT,
    ENGAGEMENT,
    MENTOR_PROFILE,
    SESSION,
    SESSION_EDIT_NAMES,
    SESSION_ENUM_FIELDS,
    SESSION_OPTION_FIELDS,
    SESSION_FIELDS,
    AI_SUMMARY_FIELD,
    TRANSCRIPT_DOC_URL_FIELD,
    TRANSCRIPT_FIELD,
    DomainConfig,
)

log = logging.getLogger("cbm_intake.sessions.service")

_PAGE = 200
_COMENTOR_LINK = "additionalMentors"


async def live_notes_type(cfg: DomainConfig, client: SessionClient) -> str:
    """The Overview notes panel's editor kind — ``html`` (the shared rich
    editor) or ``longtext`` (a plain textarea) — decided by the field's LIVE
    CRM type, the ``live_wysiwyg_fields`` pattern. Doug asked for rich funder
    notes (2026-10-11); ``CSponsorProfile.description`` is a plain ``text``
    field until each CRM converts it (csponsorprofile-description-wysiwyg-
    crm-handoff.md), and only a real wysiwyg field may hold an inline image
    (the Wysiwyg saver binds the attachment). So: wysiwyg on the live CRM ⇒
    ``html``; anything else, or a failed read ⇒ the configured default."""
    if not cfg.overall_notes_attr:
        return cfg.overall_notes_type
    # Read the FIELD's defs (a dict), never the ``.type`` key itself: EspoCRM
    # answers a scalar metadata key as a bare unquoted string (``wysiwyg``,
    # not ``"wysiwyg"``), which is not JSON and so reads as None through
    # ``_json_or_none`` — found live on crm-test 2026-10-11, when the field
    # had been converted and the panel still opened the plain box.
    try:
        defs = await client.metadata(
            f"entityDefs.{cfg.parent_entity}.fields.{cfg.overall_notes_attr}"
        )
    except Exception as exc:  # noqa: BLE001 — never block the Overview
        log.info("%s.%s type not readable (%s)", cfg.parent_entity, cfg.overall_notes_attr, exc)
        return cfg.overall_notes_type
    ftype = defs.get("type") if isinstance(defs, dict) else None
    if ftype == "wysiwyg":
        return "html"
    if ftype in ("text", "varchar"):
        return "longtext"
    return cfg.overall_notes_type


async def comanager_link_available(cfg: DomainConfig, client: SessionClient) -> bool:
    """Whether this domain's additional-manager link exists on the live CRM.
    The engagement's ``additionalMentors`` is long-standing and taken as read;
    a partner / funder ``additionalManagers`` is a 2026-10-11 build that lands
    one CRM at a time, so the feature stays dark where it is missing (the
    metadata read is cached a minute). Fails closed on any error."""
    if not cfg.supports_comentor:
        return False
    if cfg.parent_entity == ENGAGEMENT:
        return True
    try:
        defs = await client.metadata(f"entityDefs.{cfg.parent_entity}.links.{cfg.comanager_link}")
    except Exception as exc:  # noqa: BLE001 — a probe never raises
        log.info("%s.%s not detectable (%s)", cfg.parent_entity, cfg.comanager_link, exc)
        return False
    return isinstance(defs, dict) and bool(defs)
_ATTENDEE_LINK = "sessionAttendees"

# Preferred meeting service (mentor-supplied Zoom, 2026-07-24): a mentor whose
# profile prefers their own Zoom Personal Meeting room gets its link pre-filled
# into NEW sessions' videoMeetingLink, and the calendar hook already treats a
# present link as external (no Meet is minted). Both fields are feature-detected
# from CRM metadata (the mentorSummary precedent; build spec:
# cmentorprofile-meeting-fields.md), so this is inert until the CRM builds them.
# The provider value must match the CRM enum option verbatim.
MEETING_PROVIDER_FIELD = "preferredMeetingProvider"
MEETING_LINK_FIELD = "zoomPersonalLink"
ZOOM_PMI_PROVIDER = "Zoom Personal Meeting"

# Pop-up "peek" detail: the record types a contact/company/client link can open,
# with the curated field set each shows. An allowlist so the endpoint can't be
# used to read arbitrary entities (reads still run as the user, ACL-enforced).
PEEK_FIELDS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "Contact": (
        ("title", "Title", "text"),
        ("emailAddress", "Email", "email"),
        ("phoneNumber", "Phone", "phone"),
        ("accountName", "Company", "text"),
        ("cLinkedInProfile", "LinkedIn", "url"),
        ("description", "Notes", "longtext"),
    ),
    "Account": (
        ("website", "Website", "url"),
        ("emailAddress", "Email", "email"),
        ("phoneNumber", "Phone", "phone"),
        ("cIndustrySector", "Industry", "text"),
        ("cOrganizationType", "Organization type", "text"),
        ("billingAddressCity", "City", "text"),
        ("billingAddressState", "State", "text"),
        ("description", "Notes", "longtext"),
    ),
    "CMentorProfile": (
        ("mentorType", "Mentor type", "text"),
        ("mentorStatus", "Status", "text"),
        ("cbmEmail", "{{abbr}} email", "email"),
        ("areaOfExpertise", "Areas of expertise", "multiEnum"),
        ("industryExperience", "Industry experience", "multiEnum"),
    ),
    "CClientProfile": (
        ("industrySector", "Industry", "text"),
        ("legalEntityType", "Entity type", "text"),
        ("formationDate", "Formed", "date"),
        ("numberOfEmployees", "Employees", "int"),
        ("annualRevenueRange", "Revenue range", "text"),
        ("revenueTrend", "Revenue trend", "text"),
        ("profitabilityStatus", "Profitability", "text"),
        ("geographicMarketReach", "Market reach", "text"),
        ("primaryCustomerType", "Customer type", "multiEnum"),
        ("description", "Notes", "longtext"),
    ),
    "CPartnerProfile": (
        ("partnershipStatus", "Status", "text"),
        ("partnershipType", "Type", "text"),
        ("partnershipStartDate", "Started", "date"),
        ("partnershipAgreementDate", "Agreement", "date"),
        ("partnerContactCadence", "Contact cadence", "text"),
        ("lastContacted", "Last contacted", "date"),
        ("partnershipValue", "Value", "multiEnum"),
        ("cBMValueProvided", "{{abbr}} value provided", "multiEnum"),
    ),
    "CSponsorProfile": (
        ("funderContactCadence", "Contact cadence", "text"),
        ("totalContribution", "Total contribution", "currency"),
        ("lastContribution", "Last contribution", "date"),
        ("lastContacted", "Last contacted", "date"),
    ),
}


class SessionClient(Protocol):
    """The slice of ``EspoClient`` this module needs (eases test mocking)."""

    async def get(self, entity: str, record_id: str, select: str | None = ...) -> dict[str, Any]: ...
    async def list(self, entity: str, **kwargs: Any) -> dict[str, Any]: ...
    async def list_related(self, entity: str, record_id: str, link: str, **kwargs: Any) -> dict[str, Any]: ...
    async def create(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]: ...
    async def update(self, entity: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any]: ...
    async def relate(self, entity: str, record_id: str, link: str, related_id: str) -> None: ...
    async def unrelate(self, entity: str, record_id: str, link: str, related_id: str) -> None: ...
    async def metadata(self, key: str) -> Any: ...
    async def app_user(self) -> dict[str, Any]: ...
    async def upload_attachment(
        self, *, filename: str, content_type: str, data_base64: str,
        related_type: str, field: str, role: str = "Attachment",
    ) -> str: ...
    async def download_attachment(self, attachment_id: str) -> tuple[bytes, str]: ...


class SessionError(Exception):
    """A user-facing, non-CRM error (e.g. the user has no linked profile)."""


_HTTP_STATUS_RE = re.compile(r"HTTP (\d{3})")


def _is_forbidden(exc: EspoError) -> bool:
    """True when a CRM read failed with 403 — the user simply lacks the ACL to
    read this record (e.g. a mentor with no read grant on ``CClientProfile``).
    Matches the *first* ``HTTP <code>`` in the message (``EspoError`` puts the
    real status ahead of the echoed body), so it's not fooled by a 403 that only
    appears in a response body."""
    m = _HTTP_STATUS_RE.search(str(exc))
    return bool(m) and m.group(1) == "403"


def _is_crm_server_error(exc: EspoError) -> bool:
    """True when the CRM itself failed with a 5xx — its own server-side error
    (e.g. a database rejection), not the caller's data or ACL. Same first-status
    matching rule as :func:`_is_forbidden`."""
    m = _HTTP_STATUS_RE.search(str(exc))
    return bool(m) and m.group(1).startswith("5")


#: The ``CMentorProfile.mentorStatus`` value that wins when one login is
#: linked to several profiles (see :func:`choose_manager_profile`).
ACTIVE_MENTOR_STATUS = "Active"


async def resolve_manager_profiles(client: SessionClient, user_id: str) -> list[dict[str, Any]]:
    """EVERY ``CMentorProfile`` whose assigned login User is ``user_id``, in
    the CRM's own list order, each as ``{id, name, mentorStatus}``.

    Scans the profiles readable by this user and matches in Python — never a
    ``where`` on ``assignedUserId`` (prod forbids it). A regular user whose ACL
    scopes ``CMentorProfile`` to "own" simply gets a one-row list. Matching is
    MEMBERSHIP over the whole collaborators list (``is_assigned_to``), not
    equality against the first entry — a profile listing another user first
    must still resolve.

    One login, one profile is the model; more than one match is a data fault
    (a mass "Assigned Users" edit in the CRM put Jordan Mentor's login on three
    profiles on the Lakeside rehearsal CRM, 2026-09-15, and the grid read the
    first — an empty Under Review profile — as the mentor). The callers choose
    with :func:`choose_manager_profile`, which prefers an Active profile, and
    ``list_records`` names every candidate so staff can repair the data.
    """
    found: list[dict[str, Any]] = []
    offset = 0
    while True:
        data = await client.list(
            MENTOR_PROFILE,
            select="id,name,mentorStatus,cbmEmail,assignedUserId,assignedUsersIds",
            max_size=_PAGE,
            offset=offset,
        )
        rows = data.get("list", [])
        for r in rows:
            if is_assigned_to(r, user_id):
                found.append({"id": r["id"], "name": r.get("name") or "",
                              "mentorStatus": r.get("mentorStatus") or "",
                              "cbmEmail": r.get("cbmEmail") or ""})
        if len(rows) < _PAGE:
            return found
        offset += _PAGE


def choose_manager_profile(
    candidates: list[dict[str, Any]], *, strict: bool = False,
    user_name: Optional[str] = None,
) -> Optional[str]:
    """The one profile id to act as, out of the login's matching profiles.

    One candidate is the answer. Several: the first whose ``mentorStatus`` is
    Active, else the first in CRM order (today's behaviour, kept so a CRM
    whose profiles carry no status still resolves). None when there are none.

    ``strict`` (``MANAGER_PROFILE_STRICT``, mentor login integrity plan
    § 4.3): several candidates resolve only when exactly one is Active AND
    its CBM email matches the login's ``user_name`` (ignoring case);
    otherwise None — the page shows no records rather than someone else's.
    """
    if not candidates:
        return None
    if strict and len(candidates) > 1:
        active = [c for c in candidates if c.get("mentorStatus") == ACTIVE_MENTOR_STATUS]
        if len(active) == 1 and login_guard.same_address(active[0].get("cbmEmail"), user_name):
            return active[0]["id"]
        return None
    for c in candidates:
        if c.get("mentorStatus") == ACTIVE_MENTOR_STATUS:
            return c["id"]
    return candidates[0]["id"]


async def resolve_manager_profile_detail(
    client: SessionClient, user_id: str
) -> tuple[Optional[str], list[dict[str, Any]]]:
    """(chosen profile id or None, every candidate). Under
    ``MANAGER_PROFILE_STRICT`` a login on several profiles reads its own
    user name (a user may read their own User record) and resolves only by
    :func:`choose_manager_profile`'s strict rule; a refusal is a logged fault."""
    candidates = await resolve_manager_profiles(client, user_id)
    strict = bool(get_settings().manager_profile_strict) and len(candidates) > 1
    user_name = None
    if strict:
        # The key-based account reads every login (check C1); a person's own
        # token may not be allowed to read their User record.
        try:
            reader = login_guard.reader() or client
            user_name = (await reader.get("User", user_id, select="userName")).get("userName")
        except Exception as exc:  # noqa: BLE001 — no name, no match: refuse
            log.warning("manager profile: could not read user %s's login: %s", user_id, exc)
    chosen = choose_manager_profile(candidates, strict=strict, user_name=user_name)
    if strict and chosen is None:
        login_guard.fault(
            "ambiguous login, no profile chosen", once=f"ambiguous:{user_id}",
            user=user_id, login=user_name,
            candidates=[(c["id"], c["name"], c["mentorStatus"]) for c in candidates],
        )
    return chosen, candidates


async def resolve_manager_profile(client: SessionClient, user_id: str) -> Optional[str]:
    """The ``CMentorProfile`` id whose assigned login User is ``user_id``, or
    None when no profile is linked to the user.

    A login linked to several profiles resolves to the Active one (see
    :func:`choose_manager_profile`) with a WARNING naming the others; the
    grid route reports them to the person too (``list_records``).
    """
    chosen, candidates = await resolve_manager_profile_detail(client, user_id)
    if len(candidates) > 1:
        log.warning(
            "manager profile ambiguous: user=%s chosen=%s candidates=%s",
            user_id, chosen,
            [(c["id"], c["name"], c["mentorStatus"]) for c in candidates],
        )
    return chosen


async def resolve_user_mailbox(client: SessionClient, user_id: str) -> Optional[str]:
    """The signed-in user's own CBM mailbox (``CMentorProfile.cbmEmail``),
    lowercased — the delegation ``subject`` for Google operations performed on
    their behalf (calendar events). None when no linked profile / no cbmEmail.
    """
    profile_id = await resolve_manager_profile(client, user_id)
    if not profile_id:
        return None
    profile = await client.get(MENTOR_PROFILE, profile_id, select="cbmEmail")
    return (profile.get("cbmEmail") or "").strip().lower() or None


async def default_meeting_link(client: SessionClient, user_id: str) -> Optional[str]:
    """The acting user's preferred meeting link for NEW sessions, or None for
    the default (a blank link makes the calendar hook create a Google Meet).

    Reads the signed-in user's own ``CMentorProfile``: when the feature-detected
    ``preferredMeetingProvider`` is "Zoom Personal Meeting" AND a
    ``zoomPersonalLink`` is stored, that link is returned so the session editor
    pre-fills it — the user sees exactly what will be used and can clear it to
    get a Meet instead. Entirely best-effort: fields not built in the CRM, no
    linked profile, or any read failure just means None, never an error.
    """
    try:
        fields = await client.metadata(f"entityDefs.{MENTOR_PROFILE}.fields") or {}
        if not (
            isinstance(fields.get(MEETING_PROVIDER_FIELD), dict)
            and isinstance(fields.get(MEETING_LINK_FIELD), dict)
        ):
            return None
        profile_id = await resolve_manager_profile(client, user_id)
        if not profile_id:
            return None
        profile = await client.get(
            MENTOR_PROFILE, profile_id,
            select=f"{MEETING_PROVIDER_FIELD},{MEETING_LINK_FIELD}",
        )
        if (profile.get(MEETING_PROVIDER_FIELD) or "") != ZOOM_PMI_PROVIDER:
            return None
        return (profile.get(MEETING_LINK_FIELD) or "").strip() or None
    except Exception as exc:  # noqa: BLE001 — a preference must never block the editor
        log.warning("meeting preference unavailable for user %s: %s", user_id, exc)
        return None


async def _optional_present(cfg: DomainConfig, client: SessionClient,
                           attrs: tuple[str, ...]) -> list[str]:
    """Which of these optional attributes the live CRM has. A failed metadata
    read answers none — the slot shows "—" or is left out, the page loads."""
    if not attrs:
        return []
    try:
        defs = await client.metadata(f"entityDefs.{cfg.parent_entity}.fields") or {}
    except Exception:  # noqa: BLE001
        defs = {}
    return [a for a in attrs if isinstance(defs, dict) and a in defs]


async def _list_select(cfg: DomainConfig, client: SessionClient) -> str:
    """The grid's select, plus each optional attribute the live CRM has
    (``DomainConfig.list_optional_select``)."""
    extra = await _optional_present(cfg, client, cfg.list_optional_select)
    extra = [*extra, *cfg.list_passthrough]
    return ",".join([cfg.list_select, *extra]) if extra else cfg.list_select


def _grid_row(cfg: DomainConfig, r: dict[str, Any]) -> dict[str, Any]:
    row = {"id": r["id"], "createdAt": r.get("createdAt")}
    for col in cfg.list_columns:
        row[col.key] = r.get(col.attr)
    for attr in cfg.list_passthrough:
        row[attr] = r.get(attr)
    if cfg.list_date_column:  # optional trailing date column (Start Date / Created)
        dkey, _, dattr = cfg.list_date_column
        row[dkey] = r.get(dattr)
    if cfg.list_contact_id_attr:
        row["contactId"] = r.get(cfg.list_contact_id_attr)  # for the contact pop-up link
    # Assigned manager (mentor / partner manager) pop-up link — the pop-up's
    # email rows are compose links, so the grid is two clicks from an email.
    if cfg.list_manager_id_attr and r.get(cfg.list_manager_id_attr):
        row["mentorId"] = r.get(cfg.list_manager_id_attr)
    if cfg.list_company_aggregate:
        pairs = [
            {"entity": entity, "id": r["id"] if attr == "id" else r.get(attr)}
            for entity, attr in cfg.list_company_aggregate
        ]
        pairs = [p for p in pairs if p["id"]]
        if pairs:
            row["companyPeek"] = pairs  # the standard company/client pop-up
    return row


async def fill_company_fallback(
    cfg: DomainConfig, client: SessionClient, records: list[dict[str, Any]]
) -> None:
    """Resolve the company link through the client profile when the parent's own
    link is empty (``DomainConfig.company_fallback``).

    Intake-created engagements carry the Account on ``CClientProfile.linkedCompany``
    only — ``CEngagement.clientOrganization`` is null — so the grid / Overview /
    Details would show no company at all. Injects the resolved id + name into the
    raw record in place. Best-effort: a profile the user can't read just leaves
    the company blank.
    """
    if not cfg.company_fallback:
        return
    own_id, own_name, via_id, via_entity, comp_id, comp_name = cfg.company_fallback
    need = {r[via_id] for r in records if not r.get(own_id) and r.get(via_id)}
    if not need:
        return

    async def _resolve(pid: str):
        try:
            return pid, await client.get(via_entity, pid, select=f"{comp_id},{comp_name}")
        except EspoError:
            return pid, None

    resolved = dict(await asyncio.gather(*(_resolve(p) for p in need)))
    for r in records:
        via = resolved.get(r.get(via_id))
        if via and not r.get(own_id) and via.get(comp_id):
            r[own_id] = via[comp_id]
            r[own_name] = via.get(comp_name)


def company_id_attr(cfg: DomainConfig) -> Optional[str]:
    """The parent attribute holding the org's company Account id, from the
    domain's details entities (``clientOrganizationId`` / ``partnerCompanyId`` /
    ``sponsorCompanyId``). None when the domain has no company card."""
    for _, entity, id_attr in cfg.details_entities:
        if entity == ACCOUNT and id_attr != "id":
            return id_attr
    return None


# Account attributes that together describe "what business is this" — shown as
# one composed Overview fact (the Details Company card renders the same trio).
_INDUSTRY_ATTRS = ("industry", "cIndustrySector", "cIndustrySubsector")


async def _fill_company_industry(
    cfg: DomainConfig, client: SessionClient, parent: dict[str, Any]
) -> None:
    """Merge an ``_companyIndustry`` display value into the parent record, read
    from its company Account (Doug's ruling 2026-07-24: a partner's/funder's
    industry belongs to the company, so the rail reads it from there rather than
    the CRM growing a duplicate field on the profile).

    Best-effort in every direction — no company link, an Account the user's ACL
    can't read, or a failed call all leave the fact empty (rendered "—").
    """
    if not cfg.company_industry_fact:
        return
    attr = company_id_attr(cfg)
    company_id = parent.get(attr) if attr else None
    if not company_id:
        return
    try:
        acct = await client.get(ACCOUNT, company_id, select=",".join(_INDUSTRY_ATTRS))
    except EspoError as exc:
        log.warning("company industry unavailable for %s: %s", company_id, exc)
        return
    # Deduped so a company whose general industry equals its sector reads once.
    parts = dict.fromkeys(v for v in (acct.get(a) for a in _INDUSTRY_ATTRS) if v)
    if parts:
        parent["_companyIndustry"] = " / ".join(parts)


async def list_records(
    cfg: DomainConfig, client: SessionClient, user: dict[str, Any]
) -> dict[str, Any]:
    """The parents the signed-in user owns, as grid rows.

    ``{"records": [...], "profileFound": bool}`` — ``profileFound=False`` means
    the user has no linked ``CMentorProfile`` (so nothing can be scoped to them).

    A ``list_all`` domain (partner, sponsor) skips the manager-profile scoping
    entirely and lists every parent record the user's CRM ACL can read — the
    CRM's team permissions are the visibility gate, so ``profileFound`` is
    always True (a team member without a linked profile still sees the shared
    list). This also keeps CMentorProfile out of the list read path, so a
    team whose role has no CMentorProfile grant can still load the grid.
    """
    rows: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    select = await _list_select(cfg, client)
    if cfg.list_all:
        offset = 0
        while True:
            data = await client.list(
                cfg.parent_entity,
                select=select,
                max_size=_PAGE,
                offset=offset,
            )
            page = data.get("list", [])
            rows.extend(page)
            if len(page) < _PAGE:
                break
            offset += _PAGE
    else:
        profile_id, candidates = await resolve_manager_profile_detail(client, user["userId"])
        if not profile_id and len(candidates) > 1:
            # MANAGER_PROFILE_STRICT refused to guess: no records, and say why.
            return {"records": [], "profileFound": True, "profileChoice": {
                "chosenId": None, "blocked": True,
                "candidates": [{"id": c["id"], "name": c["name"], "status": c["mentorStatus"]}
                               for c in candidates],
            }}
        if not profile_id:
            return {"records": [], "profileFound": False}
        links = [cfg.manager_owned_link]
        if cfg.manager_comentor_link:  # engagements where the user is a CO-mentor
            links.append(cfg.manager_comentor_link)
        seen: set[str] = set()
        for link in links:
            data = await client.list_related(
                MENTOR_PROFILE,
                profile_id,
                link,
                select=select,
                max_size=_PAGE,
            )
            for r in data.get("list", []):
                if r["id"] not in seen:
                    seen.add(r["id"])
                    rows.append(r)
    if cfg.status_attr and cfg.status_values:
        rows = [r for r in rows if r.get(cfg.status_attr) in cfg.status_values]
    if not cfg.list_all and cfg.parent_entity == ENGAGEMENT:
        # An assignment this mentor declined is no longer theirs to act on.
        rows = await assignment_declines.hide_declined(rows, profile_id)
    await fill_company_fallback(cfg, client, rows)
    records = [_grid_row(cfg, r) for r in rows]
    records.sort(key=lambda x: (x.get("createdAt") or ""), reverse=True)
    await _attach_sessions_near_now(cfg, client, records)
    result: dict[str, Any] = {"records": records, "profileFound": True}
    if not cfg.list_all:
        # The profile this list was read as: the home page marks a row whose
        # manager is someone else as co-mentored.
        result["profileId"] = profile_id
    if not cfg.list_all and len(candidates) > 1:
        # A login linked to SEVERAL profiles is a data fault the person can
        # see but not fix: name the profiles and the one this page acts as,
        # so an administrator knows exactly which Assigned Users to clear.
        result["profileChoice"] = {
            "chosenId": profile_id,
            "candidates": [
                {"id": c["id"], "name": c["name"], "status": c["mentorStatus"]}
                for c in candidates
            ],
        }
    return result


#: How long the list waits for :func:`managed_by_me`. Past it the list opens
#: without the marks, and the choice says that the CRM did not answer.
MINE_WAIT_SECONDS = 6.0

MINE_OK = "ok"
MINE_NO_PROFILE = "noProfile"      # no member profile is linked to the sign-in
MINE_SEVERAL = "several"           # MANAGER_PROFILE_STRICT would not choose one
MINE_UNAVAILABLE = "unavailable"   # the CRM did not answer: never "none"


@dataclass(frozen=True)
class Mine:
    """What the signed-in person manages in one domain (#154)."""

    state: str
    profile_id: Optional[str] = None
    co_managed: frozenset[str] = frozenset()


async def _read_managed(cfg: DomainConfig, system: SessionClient, user_id: str) -> Mine:
    profile_id, candidates = await resolve_manager_profile_detail(system, user_id)
    if not profile_id:
        return Mine(MINE_SEVERAL if len(candidates) > 1 else MINE_NO_PROFILE)
    rows: list[dict[str, Any]] = []
    if cfg.manager_comentor_link:
        try:
            data = await system.list_related(
                MENTOR_PROFILE, profile_id, cfg.manager_comentor_link,
                select="id", max_size=_PAGE)
            rows = data.get("list") or []
        except EspoError as exc:
            if not is_not_found(exc):
                raise  # a CRM without additional managers answers 404
        if len(rows) >= _PAGE:
            log.warning("%s: %s helps manage %d or more records; only the first %d are marked",
                        cfg.slug, profile_id, _PAGE, _PAGE)
    return Mine(MINE_OK, profile_id, frozenset(r["id"] for r in rows if r.get("id")))


async def managed_by_me(
    cfg: DomainConfig, system: Optional[SessionClient], user: dict[str, Any]
) -> Optional[Mine]:
    """Who "me" is on a partner or funder list, for its Manager filter (#154),
    or None where the domain has no such filter (nothing is read).

    The profile comes from the one rule that matches a manager to a sign-in,
    :func:`resolve_manager_profile_detail`. The record's own manager is
    already on each row, so the only other read is the profile's
    additional-manager link: a fixed number of calls, never one per row.

    Read under the organisation-wide key, because a funder role may hold no
    grant on ``CMentorProfile`` at all. That shows nobody anything new: the
    answer only marks rows the person's own read already returned
    (:func:`mark_mine`). Never raises, and never holds the list longer than
    ``MINE_WAIT_SECONDS``."""
    if not cfg.list_mine_label:
        return None
    if system is None:
        return Mine(MINE_UNAVAILABLE)
    try:
        return await asyncio.wait_for(
            _read_managed(cfg, system, user["userId"]), MINE_WAIT_SECONDS)
    except Exception as exc:  # noqa: BLE001 — a filter's mark never fails the list
        log.warning("could not read what user %s manages for the %s list: %s",
                    user.get("userId"), cfg.slug, exc or type(exc).__name__)
        return Mine(MINE_UNAVAILABLE)


def mark_mine(result: dict[str, Any], mine: Mine) -> None:
    """Mark the rows the person manages, as the manager or as an additional
    one (``mine: true``), and say how the question was answered."""
    result["mineState"] = mine.state
    if mine.state != MINE_OK:
        return
    for row in result.get("records") or []:
        if row.get("mentorId") == mine.profile_id or row.get("id") in mine.co_managed:
            row["mine"] = True


def intake_referral_link(base_url: str, form_slug: str, record_id: str) -> str:
    """The public intake link that credits ``record_id`` as the referring
    partner: ``<base>/<form>/?partner=<id>``. ``base_url`` is the deployment's
    own address (``APP_BASE_URL``, else the request's origin), so every
    chapter hands out links to its own form with nothing to configure."""
    base = (base_url or "").strip().rstrip("/")
    return f"{base}/{form_slug.strip('/')}/?partner={record_id}"


# The client engagements referred by a partner (the Referred Clients tab). One
# read of CPartnerProfile.engagements; "Last Contact" reads the dedicated
# ``lastContactDate`` field, advanced whenever an outbound email is sent or a
# session is recorded on the engagement (see ``touch_last_contact``).
REFERRED_CLIENT_SELECT = (
    "name,engagementStatus,engagementStartDate,lastContactDate,"
    "mentorProfileName,mentorProfileId,"
    "primaryEngagementContactName,primaryEngagementContactId,"
    "createdAt"
)


def _referred_row(r: dict[str, Any]) -> dict[str, Any]:
    """What the tab shows of a client and nothing else: the rows are read under
    the organisation-wide key, so a field added here is shown to people who may
    not read the client."""
    return {
        "id": r["id"],
        "name": r.get("name") or "(unnamed)",
        "status": r.get("engagementStatus"),
        "startDate": r.get("engagementStartDate"),
        "lastContact": r.get("lastContactDate"),
        "mentorName": r.get("mentorProfileName"),
        "mentorId": r.get("mentorProfileId"),
        "contactName": r.get("primaryEngagementContactName"),
        "contactId": r.get("primaryEngagementContactId"),
    }


async def _all_related(
    client: SessionClient, entity: str, record_id: str, link: str, select: str
) -> list[dict[str, Any]]:
    """Every record on a link, read a page at a time (a page over 200 is
    refused by the CRM)."""
    rows: list[dict[str, Any]] = []
    while True:
        data = await client.list_related(
            entity, record_id, link, select=select, max_size=_PAGE,
            **({"offset": len(rows)} if rows else {}))
        page = data.get("list") or []
        rows.extend(page)
        if len(page) < _PAGE:
            return rows


async def _held_session_counts(
    client: SessionClient, engagement_ids: list[str]
) -> Optional[dict[str, int]]:
    """Sessions held for each engagement: Completed, ambassador contacts left
    out (``core/session_kinds.py``). None when they cannot be read, so the
    page shows "—" and never a 0 that is not true."""
    if not engagement_ids:
        return {}
    try:
        rows = await long_lists.list_all(
            client, SESSION, select="id,engagementId",
            where=[{"type": "in", "attribute": "engagementId", "value": engagement_ids},
                   {"type": "equals", "attribute": "status", "value": _SESSION_COMPLETED},
                   where_mentoring()])
    except EspoError as exc:
        log.warning("could not count the sessions of %d referred clients: %s",
                    len(engagement_ids), exc)
        return None
    counts = dict.fromkeys(engagement_ids, 0)
    for r in rows:
        if r.get("engagementId") in counts:
            counts[r["engagementId"]] += 1
    return counts


async def _readable_engagements(
    client: SessionClient, engagement_ids: list[str]
) -> Optional[set[str]]:
    """Which of these engagements the person's own access reaches. None when
    the question could not be answered (never "none of them")."""
    if not engagement_ids:
        return set()
    try:
        rows = await long_lists.list_all(
            client, ENGAGEMENT, select="id",
            where=[{"type": "in", "attribute": "id", "value": engagement_ids}])
    except EspoError as exc:
        if _is_forbidden(exc):
            return set()  # a role with no access to client records at all
        log.warning("could not read which referred clients may be opened: %s", exc)
        return None
    return {r["id"] for r in rows if r.get("id")}


async def referred_engagements(
    cfg: DomainConfig, reader: SessionClient, parent_id: str, select: str
) -> list[dict[str, Any]]:
    """Every client engagement that names this partner as a referring partner,
    on either link, each once, newest first, as ``reader`` sees them.

    The one way of finding them: the Referred Clients tab and the partner's two
    figures in Analytics (``analytics/records.py``) both call it, so they agree.
    **No gate of its own**: a caller whose ``reader`` is the organisation-wide
    key first passes the person's own read of the partner. ``select`` holds
    ``createdAt``, which orders the rows."""
    found = await _all_related(
        reader, cfg.parent_entity, parent_id, cfg.referred_clients_link, select)
    # The UNION with the many-to-many (prospect marketing ruling 30): a client
    # a campaign credited to this partner. A CRM without the link answers 404
    # and the single link is the whole answer; any other failure is raised,
    # because a list cut short would pass for the whole one.
    if cfg.referred_clients_many_link:
        try:
            found += await _all_related(
                reader, cfg.parent_entity, parent_id, cfg.referred_clients_many_link, select)
        except EspoError as exc:
            if not is_not_found(exc):
                raise
            log.debug("%s of %s not readable: %s", cfg.referred_clients_many_link, parent_id, exc)
    rows: dict[str, dict[str, Any]] = {}
    for r in found:
        if r.get("id"):
            rows.setdefault(r["id"], r)
    return sorted(rows.values(), key=lambda r: r.get("createdAt") or "", reverse=True)


async def list_referred_clients(
    cfg: DomainConfig, client: SessionClient, parent_id: str,
    *, system: Optional[SessionClient] = None, opens_clients: bool = True,
) -> Optional[dict[str, Any]]:
    """Every client engagement that names this partner as a referring partner:
    the single ``CEngagement.referringPartner`` AND the many-to-many
    ``referringPartners`` (ruling 30), each once, newest first. None when the
    CRM has no such partner.

    **The person's own read of the partner is the gate, on every call.** Only
    then is the list read with ``system``, the organisation-wide key (Doug's
    ruling 150.2, 12-29-26): a partner's manager sees every client the partner
    referred, with the tab's own columns and nothing else
    (:func:`_referred_row`). Without ``system`` (a keyless deploy) the list is
    what the person's own access reaches.

    Seeing a client here opens nothing. Each row's ``canOpen`` says whether the
    client's record would open for this person: ``opens_clients`` (they may use
    Client Management) and their own read of the engagement. It is None when
    that could not be read; the record page then decides.

    Only the partner domain sets ``referred_clients_link``; the endpoint isn't
    registered elsewhere, but guard anyway so a misconfig can't read the wrong
    link."""
    if not cfg.referred_clients_link:
        return {"records": []}
    if not await client.get(cfg.parent_entity, parent_id, select="id"):
        return None
    reader = system or client
    ordered = await referred_engagements(cfg, reader, parent_id, REFERRED_CLIENT_SELECT)
    ids = [r["id"] for r in ordered]

    async def openable() -> Optional[set[str]]:
        return await _readable_engagements(client, ids) if opens_clients else set()

    counts, mine = await asyncio.gather(_held_session_counts(reader, ids), openable())
    return {"records": [{
        **_referred_row(r),
        "totalSessions": None if counts is None else counts[r["id"]],
        "canOpen": None if mine is None else r["id"] in mine,
    } for r in ordered]}


async def _attach_sessions_near_now(
    cfg: DomainConfig, client: SessionClient, records: list[dict[str, Any]]
) -> None:
    """Stamp each grid row with its sessions from now−36h onward
    (``upcomingSessions``: ``[{id, dateStart, status, name, sessionType,
    videoMeetingLink}, ...]``, UTC stamps, soonest first).

    Two grid features read this: the "session scheduled TODAY" flag and the
    Next Session column (the stored ``CEngagement.nextSessionDateTime`` is
    never populated, so the column derives from real sessions). The frontend
    resolves "today"/"upcoming" in the VIEWER's local timezone (the server
    can't know it) — the 36-hour lower margin covers every real-world UTC
    offset. One CSession query for the whole grid, ACL-scoped to the user
    like every other read; best-effort — on any failure the grid simply
    shows no flags and falls back to the stored column value."""
    if not records:
        return
    now = datetime.now(timezone.utc)
    horizon = (now - timedelta(hours=36)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        data = await client.list(
            SESSION,
            select=f"name,sessionType,dateStart,status,videoMeetingLink,{cfg.session_parent_fk}",
            where=[{"type": "after", "attribute": "dateStart", "value": horizon}],
            order_by="dateStart",
            order="asc",
            max_size=_PAGE,
        )
    except Exception as exc:  # noqa: BLE001 — decoration, never breaks the grid
        log.warning("could not read upcoming sessions for the %s grid: %s", cfg.slug, exc)
        return
    by_parent: dict[str, list[dict[str, Any]]] = {}
    for s in data.get("list", []):
        pid = s.get(cfg.session_parent_fk)
        if pid:
            # name, type and the video meeting link serve the home page's
            # Today section (HOME_V2, phase 2); the grid reads only the two.
            by_parent.setdefault(pid, []).append(
                {"id": s.get("id"), "dateStart": s.get("dateStart"), "status": s.get("status"),
                 "name": s.get("name"), "sessionType": s.get("sessionType"),
                 "videoMeetingLink": s.get("videoMeetingLink") or ""}
            )
    for r in records:
        near = by_parent.get(r["id"])
        if near:
            r["upcomingSessions"] = near


def contacts_system() -> Any:
    """The organisation-wide key's client, which reads Contact Detail (None
    in dry-run mode). It is ``details.detail_system``, so a test and a local
    copy put one CRM kept in memory in its place for the whole package."""
    from . import details

    return details.detail_system()


async def record_contacts(
    cfg: DomainConfig, client: SessionClient, parent_id: str, *,
    select: str = "name", include_former: bool = False,
) -> list[dict[str, Any]]:
    """The contacts of one partner, funder or client engagement, through the
    engine (#136, task 5; rulings CD10, CD11): the ACTIVE contacts, and the
    former ones too when asked for. Each row gains ``active``, ``startDate``
    and ``endDate``. Every reader of a record's contacts in this package
    calls this; none reads the record's own link itself.

    The read of the link is the member's own, as it always was, and what it
    raises is raised. Where ``CONTACT_DETAILS`` is off or the CRM has no
    Contact Detail record type, every linked contact is active: exactly the
    list each reader had before. The same holds when the entries cannot be
    read (logged): a page still opens."""
    from core import contact_details

    system = contacts_system()
    try:
        return await contact_details.record_contacts(
            client, system, cfg.parent_entity, parent_id,
            include_former=include_former, select=select)
    except EspoError as exc:
        if system is None:
            raise
        log.warning("record contacts: %s/%s not read through the engine (%s); "
                    "reading the record's own contacts", cfg.parent_entity, parent_id, exc)
        # With no client for the entries the engine reads the link alone; a
        # link the member may not read raises here, as before.
        return await contact_details.record_contacts(
            client, None, cfg.parent_entity, parent_id,
            include_former=include_former, select=select)


def _contact_row(c: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": c["id"],
        "name": c.get("name"),
        "email": c.get("emailAddress"),
        "phone": c.get("phoneNumber"),
        "title": c.get("title"),
    }


def _session_row(s: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": s["id"],
        "name": s.get("name"),
        "status": s.get("status"),
        "sessionType": s.get("sessionType"),
        "dateStart": s.get("dateStart") or s.get("dateStartDate"),
        "dateEnd": s.get("dateEnd"),
    }


# What the session view's attendee grid shows about each contact; company via
# the Contact→Account link fields so the cell can peek the Account record.
_ATTENDEE_SELECT = "name,emailAddress,phoneNumber,accountName,accountId,cContactType"


def _attendee_row(c: dict[str, Any]) -> dict[str, Any]:
    """One attendee as the session view's grid reads it. ``memberContact`` is
    present (and true) only where :func:`chapter_address_for_every_member`
    holds, and only for a Contact typed as one of the chapter's own
    people (``core.member_kinds.is_member_contact``): the mark the invitation
    rule reads to invite a chapter member at the chapter email address
    whether the member is on the record or not (#140, ruling SI3)."""
    row = {
        "id": c["id"],
        "name": c.get("name"),
        "email": c.get("emailAddress"),
        "phone": c.get("phoneNumber"),
        "companyName": c.get("accountName"),
        "companyId": c.get("accountId"),
    }
    # Only where the chapter-address rule is in force: with it held behind
    # the switch, a row with the switch off is exactly the row of v0.493.0.
    if chapter_address_for_every_member() and member_kinds.is_member_contact(
            c.get("cContactType")):
        row["memberContact"] = True
    return row


async def _attendees(client: SessionClient, session_id: str) -> list[dict[str, Any]]:
    """A session's attendee contacts (id + grid detail). ``sessionAttendees`` is a
    RELATIONSHIP, not a select-field, so it must be read through the link
    (``list_related``) — reading ``sessionAttendeesIds`` off the record returns
    nothing (which is why attendees looked empty). Same pattern as co-mentors."""
    try:
        data = await client.list_related(
            SESSION, session_id, _ATTENDEE_LINK, select=_ATTENDEE_SELECT, max_size=_PAGE
        )
    except EspoError:
        return []
    return data.get("list", [])


def _note_entry(s: dict[str, Any]) -> dict[str, Any]:
    """A session's contribution to the Overview note feed: notes + next steps
    stamped with when it happened (attendees are attached by the caller)."""
    return {
        "id": s["id"],
        "name": s.get("name"),
        "sessionType": s.get("sessionType"),
        "status": s.get("status"),
        "dateStart": s.get("dateStart") or s.get("dateStartDate"),
        "dateEnd": s.get("dateEnd"),
        "attendees": [],
        "notes": s.get("sessionNotes") or "",
        "nextSteps": s.get("nextSteps") or "",
    }


async def _note_attendees(client: SessionClient, s: dict[str, Any]) -> list[str]:
    """Attendee display names for a session's note-feed entry."""
    return [c.get("name") for c in await _attendees(client, s["id"]) if c.get("name")]


def _is_scheduled_status(status: Any) -> bool:
    """True for a session still to happen: the Session notes' rule
    (``statusClass`` in ``sessions/frontend/app.js``: letters only, any case,
    "scheduled" or "planned"). Cancelled, Completed and No Show never are."""
    key = re.sub(r"[^a-z]", "", str(status or "").lower())
    return key in ("scheduled", "planned")


def _next_session(sessions: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """The soonest upcoming session: the earliest start still in the future
    among sessions whose status is Scheduled (#140 fault 6 — a Cancelled
    session used to show as next while the Session notes said none was
    upcoming; both now use one rule, :func:`_is_scheduled_status`). Derived
    from the actual session records so it's accurate for every domain. Compares
    the CRM's ``YYYY-MM-DD HH:MM:SS`` UTC stamps as strings (same format => sorts
    chronologically). Returns None when nothing is scheduled ahead."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    upcoming = [
        s for s in sessions
        if _is_scheduled_status(s.get("status"))
        and (s.get("dateStart") or s.get("dateStartDate") or "") > now
    ]
    if not upcoming:
        return None
    nxt = min(upcoming, key=lambda s: s.get("dateStart") or s.get("dateStartDate") or "")
    return {
        "id": nxt["id"],
        "name": nxt.get("name"),
        "sessionType": nxt.get("sessionType"),
        "dateStart": nxt.get("dateStart") or nxt.get("dateStartDate"),
        "videoMeetingLink": nxt.get("videoMeetingLink") or "",
    }


def _company_item(it: Any, parent: dict[str, Any]) -> Optional[dict[str, Any]]:
    """The single aggregated "Company" fact: one link labelled with the company
    name whose pop-up merges the org's 1:1 records (Account + profile). Drops any
    pair whose id is absent; returns None if nothing links."""
    display = parent.get(it.attr) or (
        parent.get(it.name_fallback_attr) if it.name_fallback_attr else None
    )
    pairs = [
        {"entity": entity, "id": parent.get(id_attr)}
        for entity, id_attr in it.aggregate
        if parent.get(id_attr)
    ]
    if not display:
        # No company NAME. Drop the self-pair first — a pop-up of the record you
        # are already looking at tells you nothing — and if that leaves nothing
        # linkable, this is simply an empty fact. It used to render "(details)"
        # over a link to itself, which is what a partner whose company had been
        # silently unlinked looked like: a value, not a gap (Doug, 2026-08-13).
        pairs = [p for p in pairs if p["id"] != parent.get("id")]
        if not pairs:
            if not it.always:
                return None
            return {
                "label": render_text(it.label), "value": None, "type": "text",
                "block": it.block, "section": it.section,
            }
    if not display and not pairs:
        return None
    return {
        "label": render_text(it.label), "value": display or "(details)", "type": "text",
        "block": it.block, "section": it.section, "link": {"aggregate": pairs},
    }


def _overview_items(cfg: DomainConfig, parent: dict[str, Any], *,
                    absent: frozenset[str] | set[str] = frozenset()) -> list[dict[str, Any]]:
    """The curated Overview facts, in config order, dropping empties. A linkable
    value carries a ``link`` so the UI opens its pop-up detail panel — either a
    single {entity,id} or an {aggregate:[…]} of 1:1 org records; currency carries
    its ``currency`` code for formatting."""
    items: list[dict[str, Any]] = []
    for it in cfg.overview_items:
        if it.attr in absent:  # a field the CRM does not have yet
            continue
        if it.aggregate:
            entry = _company_item(it, parent)
            if entry:
                items.append(entry)
            continue
        value = parent.get(it.attr)
        if value in (None, "", []):
            if not it.always:
                continue
            value = None  # rendered as "—" — the slot stays discoverable
        entry = {
            "label": render_text(it.label), "value": value, "type": it.type,
            "block": it.block, "section": it.section,
        }
        if it.link_entity and it.id_attr and parent.get(it.id_attr):
            entry["link"] = {"entity": it.link_entity, "id": parent[it.id_attr]}
        if it.type == "currency":
            entry["currency"] = parent.get(it.attr + "Currency")
        # The status fact becomes a clickable picker when the domain enables it.
        if cfg.status_edit_attr and it.attr == cfg.status_edit_attr:
            entry["statusEdit"] = True
        items.append(entry)
    return items


async def get_detail(
    cfg: DomainConfig, client: SessionClient, parent_id: str
) -> dict[str, Any]:
    """The parent detail view: curated Overview facts + an aggregated feed of
    every session's notes, plus related contacts and the sessions list (+
    co-mentors, mentor domain). All reads are as the user."""
    present = await _optional_present(cfg, client, cfg.detail_optional_select)
    select = ",".join([cfg.detail_select, *present]) if present else cfg.detail_select
    parent = await client.get(cfg.parent_entity, parent_id, select=select)
    await fill_company_fallback(cfg, client, [parent])
    await _fill_company_industry(cfg, client, parent)
    absent = set(cfg.detail_optional_select) - set(present)
    overview = _overview_items(cfg, parent, absent=absent)

    # Active contacts only (#136, CD10): this list feeds the Overview, the
    # composer's To list and a session's attendee choices, and a former
    # contact is offered by none of them.
    contacts = [_contact_row(c) for c in await record_contacts(
        cfg, client, parent_id, select="name,emailAddress,phoneNumber,title")]
    # #136, task 7: a contact with more than one CURRENT email address gains
    # ``emails`` (address, label, primary), which the composer offers as a
    # choice; an ended address is never among them. Best-effort, and nothing
    # is added where no history of contact details is kept.
    from comms import service as comms_service  # lazy: comms reaches this package's peers

    await comms_service.offer_addresses(contacts_system(), contacts)

    sessions_data = await client.list_related(
        cfg.parent_entity, parent_id, cfg.parent_sessions_link,
        select=DETAIL_SESSION_SELECT, max_size=_PAGE,
    )
    raw_sessions = sorted(
        sessions_data.get("list", []),
        key=lambda x: (x.get("dateStart") or x.get("dateStartDate") or ""),
        reverse=True,  # most recent first — the review order for the note feed
    )
    sessions = [_session_row(s) for s in raw_sessions]
    note_feed = [_note_entry(s) for s in raw_sessions]
    # Fill in attendees (custom link-multiple, absent from the list query) with a
    # concurrent per-session get where the list row didn't carry them.
    attendee_lists = await asyncio.gather(
        *(_note_attendees(client, s) for s in raw_sessions)
    )
    # Same names feed the note feed's attendee stamps AND the Sessions grid's
    # Participants column (sessions/note_feed are parallel over raw_sessions).
    for entry, row, names in zip(note_feed, sessions, attendee_lists):
        entry["attendees"] = names
        row["participants"] = names

    # Overall notes about the whole engagement/partner/sponsor (not a session).
    # The panel is ALWAYS present when the domain has a notes field (Doug's
    # ruling 2026-07-18: Partner Notes shows at the top of the Overview even
    # when empty — the frontend renders a muted placeholder then), so managers
    # always see where the record-level notes live.
    overall_notes = None
    if cfg.overall_notes_attr:
        val = parent.get(cfg.overall_notes_attr)
        overall_notes = {
            "label": cfg.overall_notes_label,
            "value": "" if val in (None, []) else val,
            "type": await live_notes_type(cfg, client),
            # Inline editing on the Overview (Doug's ruling 2026-07-18: notes
            # are the most important item on partners/sponsors — no extra
            # clicks): the frontend PUTs /details/{entity}/{parent id} with
            # {attr: value}, the same whitelisted path the Details tab uses.
            "entity": cfg.parent_entity,
            "attr": cfg.overall_notes_attr,
        }

    detail: dict[str, Any] = {
        "id": parent_id,
        "name": parent.get("name"),
        "parentLabel": cfg.parent_label,
        "overview": overview,
        "overallNotes": overall_notes,
        "nextSession": _next_session(raw_sessions),
        "noteFeed": note_feed,
        "contacts": contacts,
        # the primary contact is shown in the key facts; the frontend lists the
        # rest under "Other contacts" on the Overview rail.
        "primaryContactId": parent.get(cfg.primary_contact_id_attr),
        # The engagement's linked CClientProfile — the Analytics tab uses it to
        # render the client dashboard section alongside the engagement dashboard
        # (Doug's §17.5 ruling 2). None on other domains and on engagements
        # whose profile link is empty; the frontend guards on truthiness.
        "clientProfileId": parent.get("engagementClientId"),
        "sessions": sessions,
        "supportsComentor": await comanager_link_available(cfg, client),
    }
    co_mentors: list[dict[str, Any]] = []
    if detail["supportsComentor"]:
        co_data = await client.list_related(
            cfg.parent_entity, parent_id, cfg.comanager_link,
            select="name,cbmEmail,contactRecordId", max_size=_PAGE,
        )
        co_mentors = co_data.get("list", [])
        # ``contactId`` = the co-mentor's linked Contact, so the Overview can link
        # each CBM contact to its contact-info pop-up (email/phone). None when the
        # mentor profile has no linked Contact — the frontend shows plain text then.
        detail["coMentors"] = [
            {"id": m["id"], "name": m.get("name"), "contactId": m.get("contactRecordId")}
            for m in co_mentors
        ]
    # The default-invitee set for a NEW session (Doug's ruling: every CBM
    # person on the record starts invited): assigned manager + co-mentors,
    # each resolved to a Contact — live data showed most engagements carry NO
    # co-mentors and some profiles no contact link, which is exactly why this
    # resolves through the manager link and the cbmEmail fallback.
    detail["cbmContacts"] = await _cbm_contacts(client, cfg, parent, co_mentors)
    return detail


async def _resolve_member_contact(
    client: SessionClient, profile: dict[str, Any]
) -> Optional[str]:
    """A CBM member's Contact id, or ``None`` when nothing resolves.

    The profile's linked ``contactRecord`` when set; otherwise a Contact
    matched by the profile's ``cbmEmail`` (the comms precedent — many live
    profiles carry the mailbox but no contact link). No resolution is not an
    error: there is simply no Contact to relate as an attendee.
    """
    contact_id = profile.get("contactRecordId")
    if contact_id:
        return str(contact_id)
    mailbox = (profile.get("cbmEmail") or "").strip()
    if not mailbox:
        return None
    try:
        data = await client.list(
            CONTACT,
            where=[{"type": "equals", "attribute": "emailAddress", "value": mailbox}],
            select="name",
            max_size=1,
        )
    except EspoError:
        return None
    rows = data.get("list", [])
    return str(rows[0]["id"]) if rows else None


async def _cbm_contacts(
    client: SessionClient,
    cfg: DomainConfig,
    parent: dict[str, Any],
    co_mentors: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Every CBM person on the record as an invitable contact, deduped.

    The parent's assigned manager (``parent_manager_link``) leads, then the
    co-mentors; each resolves via :func:`_resolve_member_contact`. Profiles
    that resolve to no Contact are skipped — the fix for those is linking the
    profile's contactRecord (or cbmEmail) in the CRM, not a broken invite.
    """
    profiles: list[dict[str, Any]] = []
    manager_id = (
        parent.get(f"{cfg.parent_manager_link}Id") if cfg.parent_manager_link else None
    )
    if manager_id:
        try:
            profiles.append(
                await client.get(
                    MENTOR_PROFILE, manager_id, select="name,cbmEmail,contactRecordId"
                )
            )
        except EspoError:
            log.warning("cbm-contacts: manager profile %s unreadable", manager_id)
    profiles.extend(co_mentors)
    resolved: list[dict[str, Any]] = []
    seen: set[str] = set()
    for profile in profiles:
        contact_id = await _resolve_member_contact(client, profile)
        if not contact_id or contact_id in seen:
            continue
        seen.add(contact_id)
        resolved.append({"contactId": contact_id, "name": profile.get("name")})
    return resolved


_MEMBER_PROFILE_SELECT = "name,cbmEmail,contactRecordId"
#: Mentor profiles read for the chapter-address rule, at most (pages of 200).
_MEMBER_PROFILES_MAX = 2000


def chapter_address_for_every_member() -> bool:
    """Whether a chapter member who is NOT on the record (not its manager,
    not a co-mentor or co-manager, not the member saving) is also invited at
    the chapter email address only (#140, ruling SI3, which applies the
    ruling of 07-20-26 to every attendee).

    **This is the one condition to move.** It is held behind
    ``SESSION_INVITATIONS`` pending Doug's ruling (the coordinator, 12-16-26):
    with the switch off a system invites exactly whom it invited at v0.493.0,
    at the same addresses, and reads no mentor profile for this purpose.
    Applied with the switch off, the rule would change who receives an
    invitation today, and a Contact typed Mentor with no chapter email
    address (a volunteer applicant who is a contact of a client record)
    would stop being invited with nothing on screen saying so.

    Returning ``True`` here applies the rule on every system, switch on or
    off; nothing else changes."""
    # Held behind the switch pending Doug's ruling, 12-16-26. ``return True``
    # applies the rule on every system.
    return invitations_switch_on()


def _internal_address(address: str) -> bool:
    """Whether ``address`` is on one of the chapter's own mail domains
    (``COMMS_INTERNAL_DOMAINS``)."""
    domain = (address or "").rsplit("@", 1)[-1].strip().lower()
    try:
        return bool(domain) and domain in {
            d.lower() for d in get_settings().comms_internal_domains_list}
    except Exception:  # noqa: BLE001 — an unreadable setting classifies nobody
        return False


async def member_profiles(client: Any) -> list[dict[str, Any]]:
    """Every mentor profile's name, chapter email address and Contact, read
    with ``client`` and matched in Python (never a ``where`` on a restricted
    attribute). Raises what the read raises."""
    out: list[dict[str, Any]] = []
    offset = 0
    while offset < _MEMBER_PROFILES_MAX:
        data = await client.list(
            MENTOR_PROFILE, select=_MEMBER_PROFILE_SELECT, max_size=_PAGE, offset=offset)
        rows = data.get("list", [])
        out.extend(rows)
        if len(rows) < _PAGE:
            break
        offset += _PAGE
    return out


async def chapter_member_emails(
    client: Any, attendees: list[dict[str, Any]], known: Optional[dict[str, str]] = None,
) -> dict[str, str]:
    """Contact id -> chapter email address for each of ``attendees`` (rows
    shaped like ``attendeeDetails``) who is a chapter member and is not
    already in ``known``; ``""`` for a member with no chapter email address,
    who is never invited at a personal one.

    A chapter member here is a Contact typed as one of the chapter's own
    people (``memberContact``), or a Contact whose address is on the
    chapter's own mail domain and is a mentor profile's chapter email
    address. The address is the ``cbmEmail`` of the mentor profile that names
    the Contact (``contactRecord``), else of the profile whose ``cbmEmail`` is
    the Contact's own address (the rule of :func:`_resolve_member_contact`,
    read the other way).

    The profiles are read once, and only when an attendee needs them: with
    ``client``, then under the organization-wide key when that read fails or
    returns nothing. Best-effort: when no profile can be read nobody is
    added (logged), which is the treatment before this rule."""
    known = known or {}
    rows = []
    for d in attendees or []:
        cid = str(d.get("id") or "")
        email = (d.get("email") or "").strip().lower()
        if cid and cid not in known and (d.get("memberContact") or _internal_address(email)):
            rows.append((cid, email, bool(d.get("memberContact"))))
    if not rows:
        return {}
    profiles: Optional[list[dict[str, Any]]] = None
    for reader in (client, contacts_system()):
        if reader is None:
            continue
        try:
            profiles = await member_profiles(reader)
        except Exception as exc:  # noqa: BLE001 — the next reader, then nobody
            log.warning("member-email map: mentor profiles not read: %s", exc)
            continue
        if profiles:
            break
    if not profiles:
        log.warning("member-email map: no mentor profile readable; %d chapter "
                    "member(s) off the record not classified", len(rows))
        return {}
    by_contact: dict[str, dict[str, Any]] = {}
    by_mailbox: dict[str, dict[str, Any]] = {}
    for prof in profiles:
        if prof.get("contactRecordId"):
            by_contact.setdefault(str(prof["contactRecordId"]), prof)
        mailbox = (prof.get("cbmEmail") or "").strip().lower()
        if mailbox:
            by_mailbox.setdefault(mailbox, prof)
    out: dict[str, str] = {}
    for cid, email, typed in rows:
        prof = by_contact.get(cid) or (by_mailbox.get(email) if email else None)
        if prof is not None:
            out[cid] = (prof.get("cbmEmail") or "").strip().lower()
        elif typed:
            out[cid] = ""       # a member with no profile: no chapter address
    return out


async def cbm_member_email_map(
    client: SessionClient,
    cfg: DomainConfig,
    parent_id: Optional[str],
    acting_user_id: Optional[str] = None,
    attendees: Optional[list[dict[str, Any]]] = None,
) -> dict[str, str]:
    """Contact id -> CBM mailbox (lowercased) for every CBM member on the record.

    Doug's ruling (2026-07-20): a CBM member is contacted ONLY at their
    ``cbmEmail`` — never the personal address on their Contact record. The
    calendar hook uses this map to substitute each member's CBM mailbox for
    their Contact's primary email when building event invitations; a member
    whose profile has no cbmEmail maps to ``""`` (skip — never invite
    personally). Members = the parent's assigned manager + (mentor domain)
    co-mentors, the same set as the default-invitee list — plus the ACTING
    user's own profile (``acting_user_id``), so the organizer is classified
    even when they aren't the record's manager/co-mentor (e.g. their Contact
    linked to the record as a plain client contact — the self-invite could
    otherwise recur through that side door). Best-effort per read: an
    unreadable profile just isn't in the map (logged), degrading that one
    person to client-contact treatment rather than failing the caller.

    ``attendees`` (the session's ``attendeeDetails`` rows) widens the map to
    EVERY attendee who is a chapter member, on the record or not (#140,
    ruling SI3): see :func:`chapter_member_emails`, and
    :func:`chapter_address_for_every_member` for the one condition that
    holds it behind ``SESSION_INVITATIONS``. Someone already in the map keeps
    the address found above.
    """
    profiles: list[dict[str, Any]] = []
    if acting_user_id:
        try:
            profile_id = await resolve_manager_profile(client, acting_user_id)
            if profile_id:
                profiles.append(
                    await client.get(
                        MENTOR_PROFILE, profile_id,
                        select="name,cbmEmail,contactRecordId",
                    )
                )
        except EspoError as exc:
            log.warning(
                "member-email map: acting user %s profile unreadable: %s",
                acting_user_id, exc,
            )
    if parent_id and cfg.parent_manager_link:
        try:
            parent = await client.get(
                cfg.parent_entity, parent_id, select=f"{cfg.parent_manager_link}Id"
            )
            manager_id = parent.get(f"{cfg.parent_manager_link}Id")
            if manager_id:
                profiles.append(
                    await client.get(
                        MENTOR_PROFILE, manager_id,
                        select="name,cbmEmail,contactRecordId",
                    )
                )
        except EspoError as exc:
            log.warning(
                "member-email map: manager profile unreadable for %s %s: %s",
                cfg.parent_entity, parent_id, exc,
            )
    if parent_id and await comanager_link_available(cfg, client):
        try:
            co_data = await client.list_related(
                cfg.parent_entity, parent_id, cfg.comanager_link,
                select="name,cbmEmail,contactRecordId", max_size=_PAGE,
            )
            profiles.extend(co_data.get("list", []))
        except EspoError as exc:
            log.warning(
                "member-email map: co-mentors unreadable for %s %s: %s",
                cfg.parent_entity, parent_id, exc,
            )
    mapping: dict[str, str] = {}
    for profile in profiles:
        contact_id = await _resolve_member_contact(client, profile)
        if contact_id:
            mapping[contact_id] = (profile.get("cbmEmail") or "").strip().lower()
    if attendees and chapter_address_for_every_member():
        try:
            mapping = {**await chapter_member_emails(client, attendees, mapping), **mapping}
        except Exception as exc:  # noqa: BLE001 — never break the caller
            log.warning("member-email map: attendees not classified: %s", exc)
    return mapping


# Address parts read for a Contact peek (shown as one combined "Address" field
# and used to build the copy-to-clipboard contact card).
_CONTACT_ADDRESS_ATTRS = (
    "addressStreet", "addressCity", "addressState", "addressPostalCode", "addressCountry",
)


def _address_lines(rec: dict[str, Any]) -> list[str]:
    """A postal address as display lines: street / "City, ST 12345" / country."""
    lines: list[str] = []
    if rec.get("addressStreet"):
        lines.append(str(rec["addressStreet"]))
    region = " ".join(
        str(rec[k]) for k in ("addressState", "addressPostalCode") if rec.get(k)
    )
    city_line = ", ".join(p for p in [rec.get("addressCity"), region] if p)
    if city_line:
        lines.append(city_line)
    if rec.get("addressCountry"):
        lines.append(str(rec["addressCountry"]))
    return lines


def _contact_card(rec: dict[str, Any], address_lines: list[str]) -> str:
    """A paste-ready contact block: name, full address, email, phone (phone in
    the US display format — this text is for reading, not for the CRM)."""
    parts = [rec.get("name") or "", *address_lines]
    if rec.get("emailAddress"):
        parts.append(str(rec["emailAddress"]))
    if rec.get("phoneNumber"):
        parts.append(format_us(str(rec["phoneNumber"])))
    return "\n".join(p for p in parts if p)


async def peek(client: SessionClient, entity: str, record_id: str) -> dict[str, Any]:
    """A pop-up detail read for a linked contact / company / client.

    ``entity`` must be in :data:`PEEK_FIELDS` (allowlist). Returns the record's
    name + its curated non-empty fields for the modal. For a Contact it also adds a
    combined "Address" field and a ``copyText`` contact card (name/address/email/
    phone) for the copy-to-clipboard button. Runs as the user (ACL enforced).
    """
    spec = PEEK_FIELDS.get(entity)
    if spec is None:
        raise SessionError(f"Cannot look up {entity} records.")
    extra: tuple[str, ...] = ()
    if entity == CONTACT:
        extra = _CONTACT_ADDRESS_ATTRS
    elif entity == MENTOR_PROFILE:
        extra = ("contactRecordId",)  # → the linked Contact's personal email
    select = ",".join(dict.fromkeys(["name", *(attr for attr, _, _ in spec), *extra]))
    try:
        rec = await client.get(entity, record_id, select=select)
    except EspoError as exc:
        # A forbidden read is an expected ACL outcome, not a server failure — a
        # manager may not be granted read on a linked record (e.g. the client's
        # CClientProfile). Degrade to a "restricted" marker so the pop-up shows a
        # friendly note (and, for the aggregated Company link, the sections the
        # user CAN read still render) instead of a 502.
        if _is_forbidden(exc):
            return {"entity": entity, "name": None, "fields": [], "restricted": True}
        raise
    fields = [
        {"label": render_text(label), "value": rec.get(attr), "type": ftype}
        for attr, label, ftype in spec
        if rec.get(attr) not in (None, "", [])
    ]
    result: dict[str, Any] = {"entity": entity, "name": rec.get("name"), "fields": fields}
    if entity == CONTACT:
        address = _address_lines(rec)
        if address:
            fields.append({"label": "Address", "value": "\n".join(address), "type": "longtext"})
        result["copyText"] = _contact_card(rec, address)
    elif entity == MENTOR_PROFILE:
        # The mentor's personal (home) email lives on the linked Contact — shown
        # next to the CBM address so a colleague can also reach them personally.
        email = await _mentor_personal_email(client, rec.get("contactRecordId"))
        if email:
            pos = next(
                (i + 1 for i, f in enumerate(fields) if f["label"] == render_text("{{abbr}} email")),
                sum(1 for f in fields if f["label"] in ("Mentor type", "Status")),
            )
            fields.insert(pos, {"label": "Personal email", "value": email, "type": "email"})
    return result


async def _mentor_personal_email(client: SessionClient, contact_id: Any) -> Optional[str]:
    """The mentor's linked Contact's email address — best-effort (a missing
    link, a forbidden read, or any CRM failure just means no row is shown)."""
    if not contact_id:
        return None
    try:
        contact = await client.get(CONTACT, str(contact_id), select="emailAddress")
    except EspoError as exc:
        log.debug("mentor personal email unavailable (contact %s): %s", contact_id, exc)
        return None
    return contact.get("emailAddress") or None


# The transcript column stays out of the base select: it is feature-detected
# per read (§12.5 — the CRM field is a planned build), and once present it is
# the record's longest text, so it must never ride reads that don't render it.
_SESSION_SELECT = ",".join(["id", *sorted(SESSION_EDIT_NAMES - {TRANSCRIPT_FIELD})])


async def transcript_field_exists(client: SessionClient) -> bool:
    """Whether the live CRM has the §12.5 transcript field (CRM = truth)."""
    fields = await client.metadata(f"entityDefs.{SESSION}.fields") or {}
    return TRANSCRIPT_FIELD in fields


# The Google Calendar event id (csession-calendar-field.md): app-managed, never
# user-editable (not in SESSION_FIELDS), feature-detected like the transcript so
# the calendar hook stays inert until the CRM field is built.
CAL_FIELD = "googleCalendarEventId"


# --- session invitations (#140, prds/140-session-invitations-plan.md) ---------
#
# Seven fields on CSession hold the state of a session's calendar invitation
# (csession-invitation-fields-crm-handoff.md). Application-managed, never in
# SESSION_FIELDS. The feature is present only when the switch
# ``SESSION_INVITATIONS`` is on AND all seven fields exist; otherwise nothing
# here is read or written and the calendar hook behaves as before.
ORGANIZER_FIELD = "calendarOrganizerId"
INV_STATUS_FIELD = "invitationStatus"
INV_SENT_AT_FIELD = "invitationSentAt"
INV_SENT_BY_FIELD = "invitationSentBy"
INV_NOTE_FIELD = "invitationNote"
INV_MESSAGE_FIELD = "invitationMessage"
TRANSCRIBED_FIELD = "meetingTranscribed"
INVITATION_FIELDS = (
    ORGANIZER_FIELD, INV_STATUS_FIELD, INV_SENT_AT_FIELD, INV_SENT_BY_FIELD,
    INV_NOTE_FIELD, INV_MESSAGE_FIELD, TRANSCRIBED_FIELD,
)
#: ``invitationStatus`` values (the CRM enum's options; blank = no state).
INV_SENT = "Sent"
INV_NOT_INVITED = "Not invited"
INV_NOT_SENT = "Not sent"
INV_NOT_NOTIFIED = "Not notified"
#: The member's choice sent with a save (``invitation`` in the request).
#: None = the page sent none: the behaviour before this feature.
INVITE_SEND = "send"
INVITE_WITHOUT_NOTIFYING = "withoutNotifying"
INVITE_WITHOUT_INVITING = "withoutInviting"
INVITE_CHOICES = (INVITE_SEND, INVITE_WITHOUT_NOTIFYING, INVITE_WITHOUT_INVITING)


def invitations_switch_on() -> bool:
    """``SESSION_INVITATIONS``, read on every call (no restart needed)."""
    return bool(getattr(get_settings(), "session_invitations", False))


# --- a session tied to an entry already in Google Calendar (#178) -------------
#
# prds/178-calendar-meetings-without-a-session-plan.md, rulings CW1 to CW5. The
# entry's id goes in CAL_FIELD and ORGANIZER_FIELD says whose calendar holds
# it, with INV_STATUS_FIELD blank until a first update is sent. An entry that
# ANOTHER person organizes is marked in ORGANIZER_FIELD: OTHERS_ENTRY_MARK and
# then the user id of the member who tied it, on whose calendar it can be read.
# The mark fits the field (varchar 24), needs no new field, and is what keeps
# the application from ever changing that entry, whatever the switches say.
OTHERS_ENTRY_MARK = "other:"

#: What CALENDAR_REMINDERS cannot work without (the plan's "Where it is on").
CALENDAR_TIE_NEEDS = (
    "gcal_events", "session_invitations", "home_v2", "home_reminder_rules", "member_settings")


def calendar_tie_on() -> bool:
    """``CALENDAR_REMINDERS`` and every setting it needs, read on every call."""
    settings = get_settings()
    return all(getattr(settings, key, False)
               for key in ("calendar_reminders", *CALENDAR_TIE_NEEDS))


def is_others_entry(session: dict[str, Any]) -> bool:
    """Whether the session's calendar entry is organized by another person."""
    return str(session.get(ORGANIZER_FIELD) or "").startswith(OTHERS_ENTRY_MARK)


def calendar_owner(session: dict[str, Any]) -> str:
    """The user id of the member on whose calendar the session's entry is
    read, without the mark; "" when none is stored."""
    return str(session.get(ORGANIZER_FIELD) or "").strip().removeprefix(OTHERS_ENTRY_MARK)


class CalendarEntryRefused(Exception):
    """A calendar entry a session cannot be saved from, in words. ``code`` is
    ``gone``, ``tied``, ``allDay``, ``repeating`` or ``unreadable``. Nothing
    has been written when it is raised."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def invitation_fields_present(fields: Any) -> bool:
    """Whether the CRM's ``entityDefs.CSession.fields`` holds all seven
    invitation fields. Fewer than seven is the same as none."""
    return isinstance(fields, dict) and all(f in fields for f in INVITATION_FIELDS)


def invitation_summary(rec: dict[str, Any]) -> dict[str, Any]:
    """The invitation's stored state as the page reads it. The CRM returns
    null for a field never written and may return "" for one emptied: both
    read as None, which is "no state"."""
    def val(name: str) -> Any:
        v = rec.get(name)
        return v if v not in ("", None) else None

    summary = {
        "status": val(INV_STATUS_FIELD),
        "sentAt": val(INV_SENT_AT_FIELD),
        "sentBy": val(INV_SENT_BY_FIELD),
        "note": val(INV_NOTE_FIELD),
        "message": val(INV_MESSAGE_FIELD),
        "organizerId": calendar_owner(rec) or None,
        "transcribed": val(TRANSCRIBED_FIELD),
        "hasEvent": bool(rec.get(CAL_FIELD)),
    }
    if is_others_entry(rec):  # only then, so any other session reads as before (#178)
        summary["othersEntry"] = True
    return summary


def check_invitation_choice(choice: Optional[str]) -> Optional[str]:
    """The save's ``invitation`` value, or :class:`SessionError` (a readable
    400) for a word that is not one of the three choices."""
    if choice in (None, ""):
        return None
    if choice not in INVITE_CHOICES:
        raise SessionError(
            "The invitation choice was not understood. It is one of: "
            + ", ".join(INVITE_CHOICES) + ".")
    return choice


async def get_session(client: SessionClient, session_id: str) -> dict[str, Any]:
    """An existing session's editable values + its attendees (read via the
    sessionAttendees relationship — see :func:`_attendees`). ``attendees`` = contact
    ids (for the editor's picker); ``attendeeNames`` = names (kept for the note
    feed); ``attendeeDetails`` = the session view's grid rows (email/phone/
    company). ``transcriptFieldExists`` gates the §12.5 transcript zone — the
    transcript column itself is selected only when the CRM has it."""
    fields = await client.metadata(f"entityDefs.{SESSION}.fields") or {}
    has_transcript = TRANSCRIPT_FIELD in fields
    has_doc_url = TRANSCRIPT_DOC_URL_FIELD in fields
    has_ai_summary = AI_SUMMARY_FIELD in fields
    has_cal = CAL_FIELD in fields
    select = _SESSION_SELECT
    if has_transcript:
        select += "," + TRANSCRIPT_FIELD
    if has_doc_url:
        select += "," + TRANSCRIPT_DOC_URL_FIELD
    if has_ai_summary:
        select += "," + AI_SUMMARY_FIELD
    if has_cal:
        select += "," + CAL_FIELD
    # Session invitations (#140): switch on AND all seven fields. Off or
    # absent, nothing below is selected or added and the record reads as before.
    has_invitations = invitations_switch_on() and invitation_fields_present(fields)
    if has_invitations:
        select += "," + ",".join(INVITATION_FIELDS) + ",assignedUserId"
    rec = await client.get(SESSION, session_id, select=select)
    atts = await _attendees(client, session_id)
    rec["attendees"] = [c["id"] for c in atts]
    rec["attendeeNames"] = [c.get("name") for c in atts if c.get("name")]
    rec["attendeeDetails"] = [_attendee_row(c) for c in atts]
    rec["transcriptFieldExists"] = has_transcript
    rec["aiSummaryFieldExists"] = has_ai_summary
    rec["googleCalendarEventIdFieldExists"] = has_cal
    if has_invitations:
        rec["invitationsEnabled"] = True
        rec["invitation"] = invitation_summary(rec)
    return rec


# --- outside invitees (#140, task 4; rulings SI2, SI3) --------------------------
# An outside invitee is an attendee who is neither a contact of the record nor
# one of its members. "Outside" is worked out on each read, never stored. The
# find-or-make is ``sessions/outside_invitees.py``; the three functions here
# are what a read and a save of a session need.

ATTENDEE_CONTACT = "contact"     # a contact of the record, active or former
ATTENDEE_MEMBER = "member"       # the record's manager, a co-mentor or co-manager
ATTENDEE_OUTSIDE = "outside"     # neither


async def record_people(
    cfg: DomainConfig, client: SessionClient, parent_id: str,
) -> dict[str, set[str]]:
    """Whose Contact belongs to the record: ``contacts`` (its active
    contacts), ``former`` (its former ones) and ``members`` (the Contacts of
    its manager and co-mentors or co-managers). Read as ``client``; raises
    what the read of the record's contacts raises."""
    rows = await record_contacts(cfg, client, parent_id, include_former=True)
    members = await cbm_member_email_map(client, cfg, parent_id)
    return {
        "contacts": {str(c["id"]) for c in rows if c.get("active", True)},
        "former": {str(c["id"]) for c in rows if not c.get("active", True)},
        "members": set(members),
    }


def attendee_kind(contact_id: str, people: dict[str, set[str]]) -> str:
    """One of the three ``ATTENDEE_*`` words for a Contact, given
    :func:`record_people`. A member whose Contact is also a contact of the
    record is a member."""
    if contact_id in people["members"]:
        return ATTENDEE_MEMBER
    if contact_id in people["contacts"] or contact_id in people["former"]:
        return ATTENDEE_CONTACT
    return ATTENDEE_OUTSIDE


async def mark_attendees(
    cfg: DomainConfig, client: SessionClient, session: dict[str, Any], *,
    parent_id: Optional[str] = None, user_id: Optional[str] = None,
) -> dict[str, Any]:
    """Mark each row of ``session["attendeeDetails"]``, in place, for the
    session form (#140, task 4): ``kind`` (contact of the record, member of
    the record, or outside), ``former`` (true for a former contact of the
    record), ``chapterMember`` (true or false) and, for a chapter member,
    ``chapterEmail`` (the address an invitation uses; "" when the member has
    none and so cannot be invited). The session gains ``outsideInvitees``,
    the ids of its outside attendees.

    Only where session invitations are present on the session
    (``invitationsEnabled``): otherwise nothing is read and the rows are as
    before. Best-effort: when the record's people cannot be read the rows
    are left unmarked (logged), and the session still opens."""
    rows = session.get("attendeeDetails") or []
    if not session.get("invitationsEnabled"):
        return session
    try:
        pid = parent_id
        if not pid:
            pid = (await client.get(SESSION, session["id"], select=cfg.session_parent_fk)
                   ).get(cfg.session_parent_fk)
        if not pid:
            return session
        people = await record_people(cfg, client, pid)
        members = await cbm_member_email_map(
            client, cfg, pid, acting_user_id=user_id, attendees=rows)
    except Exception as exc:  # noqa: BLE001 — the session still opens
        log.warning("attendees of session %s not marked: %s", session.get("id"), exc)
        return session
    for d in rows:
        cid = str(d.get("id") or "")
        d["kind"] = attendee_kind(cid, people)
        d["former"] = cid in people["former"] and cid not in people["members"]
        d["chapterMember"] = cid in members
        if cid in members:
            d["chapterEmail"] = members[cid]
    session["outsideInvitees"] = [
        str(d["id"]) for d in rows if d.get("kind") == ATTENDEE_OUTSIDE]
    return session


async def reveal_attendees(
    cfg: DomainConfig, client: SessionClient, session_id: str,
) -> Optional[dict[str, Any]]:
    """Let the record's partner or funder managers read every attendee of
    one of its sessions (#140, task 4). The Partner Manager and Funder
    Manager roles read only their own Contacts, so an attendee nobody put a
    manager on is missing from the manager's read of the session, and a save
    made from that read would drop the person from the invitation.

    The attendees are read once as the member and once under the
    organization-wide key. For each one the member cannot see, the record's
    current managers are merged into the Contact's assigned users
    (:func:`manager_access.grant_outside_invitees`: merge-only, under the
    organization-wide key). Nothing is written when nothing is hidden, which
    is every read but the first. The gate is the member's own read of the
    session: a member who cannot read it changes nothing.

    Only with ``SESSION_INVITATIONS`` on and only for partners and funders (a
    mentor reads every Contact). Never raises; returns the grant's result, or
    None when nothing was hidden."""
    if not invitations_switch_on() or manager_access.domain_for(cfg.parent_entity) is None:
        return None
    system = contacts_system()
    if system is None:
        return None
    try:
        seen = {str(c["id"]) for c in await _attendees(client, session_id)}
        data = await system.list_related(
            SESSION, session_id, _ATTENDEE_LINK, select="name", max_size=_PAGE)
        hidden = [str(c["id"]) for c in data.get("list", []) if str(c["id"]) not in seen]
        if not hidden:
            return None
        # The member's own read of the session is the gate.
        rec = await client.get(SESSION, session_id, select=cfg.session_parent_fk)
        parent_id = rec.get(cfg.session_parent_fk)
        if not parent_id:
            return None
        result = await manager_access.grant_outside_invitees(
            cfg, parent_id, hidden, client=system)
        log.info("session %s: %d attendee(s) the member could not read; managers merged "
                 "onto %d", session_id, len(hidden), len((result or {}).get("granted") or []))
        return result
    except Exception as exc:  # noqa: BLE001 — never fails a read or a save
        log.warning("attendees of session %s not made readable: %s", session_id, exc)
        return None


def _session_payload(changes: dict[str, Any]) -> dict[str, Any]:
    """Whitelisted scalar-field payload for a session write (attendees are synced
    separately via the relationship endpoints, not here)."""
    return {k: v for k, v in changes.items() if k in SESSION_EDIT_NAMES}


# A pasted image lands in the rich-text HTML as a base64 ``data:`` URI — one
# screenshot can exceed the CRM column (MEDIUMTEXT, 16 MB), which MySQL rejects
# with "Data too long" and EspoCRM surfaces as a bare HTTP 500 (live failure
# 2026-07-24, CSession.sessionNotes). Images belong on the Documents tab, so
# they are stripped here (and blocked at paste time in the shared editor).
_EMBEDDED_IMG_RE = re.compile(
    r"<img\b[^>]*\bsrc\s*=\s*[\"']data:[^\"']*[\"'][^>]*/?>", re.IGNORECASE
)
# Generous ceiling well under the column's worst-case byte capacity — typed or
# pasted TEXT never approaches this; only binary blobs smuggled as text can.
_MAX_TEXT_FIELD_CHARS = 4_000_000

_FIELD_LABELS = {f["name"]: f["label"] for f in SESSION_FIELDS}


def _strip_embedded_images(payload: dict[str, Any]) -> list[str]:
    """Remove base64 ``data:`` images from string fields, in place; returns the
    labels of the fields that had any. After stripping, a field still larger
    than the CRM column can hold raises :class:`SessionError` (readable 400)
    instead of letting the CRM 500 on it."""
    stripped: list[str] = []
    for key, value in payload.items():
        if not isinstance(value, str) or "data:" not in value:
            continue
        cleaned, count = _EMBEDDED_IMG_RE.subn("", value)
        if count:
            payload[key] = cleaned
            stripped.append(_FIELD_LABELS.get(key, key))
    for key, value in payload.items():
        if isinstance(value, str) and len(value) > _MAX_TEXT_FIELD_CHARS:
            label = _FIELD_LABELS.get(key, key)
            raise SessionError(
                f"The {label} content is too large to store "
                f"(over {_MAX_TEXT_FIELD_CHARS // 1_000_000} million characters). "
                "Nothing you typed has been lost — it is still in the editor. "
                "Remove pasted files or very large pasted content and save again."
            )
    return stripped


def _embedded_image_warning(stripped: list[str]) -> str:
    fields = " and ".join(stripped)
    return (
        f"The pasted image(s) in {fields} could not be stored and were removed "
        "— images can't be saved inside notes. Everything else was saved. To "
        "keep the image, upload it on the Documents tab instead."
    )


# --- inline images (pasted or picked into the notes editors) -----------------
#
# The mechanics live in ``core/inline_images.py`` (this package established
# the pattern; the other staff tools share it now). This wrapper holds what is
# session-specific: the field whitelist, the CSession binding, and the
# SessionError vocabulary the router maps to a readable 400. An optional
# ``entity`` targets a Details-tab record's own wysiwyg field instead — the
# caller must have validated the entity/field pair against live metadata
# (see the router: ``details.py`` owns that check).
INLINE_IMAGE_MAX_MB = inline_images.INLINE_IMAGE_MAX_MB
_INLINE_IMAGE_FIELDS = {
    f["name"] for f in SESSION_FIELDS if f.get("type") == "wysiwyg"
}


async def upload_inline_image(
    client: SessionClient,
    *,
    filename: str,
    content_type: str,
    data_base64: str,
    field: str,
    entity: str = "",
) -> dict[str, str]:
    """Store a pasted/picked image as an EspoCRM Inline Attachment on
    ``CSession`` (or ``entity``, pre-validated by the router) and return its
    id. Validation errors are :class:`SessionError` (readable 400)."""
    try:
        return await inline_images.upload_inline_image(
            client,
            filename=filename,
            content_type=content_type,
            data_base64=data_base64,
            related_type=entity or SESSION,
            field=field,
            allowed_fields=(
                {field} if entity else _INLINE_IMAGE_FIELDS
            ),
            field_error="Images can only be pasted into the notes fields.",
            too_large_hint="Upload it on the Documents tab instead.",
        )
    except inline_images.InlineImageError as exc:
        raise SessionError(str(exc)) from exc


async def fetch_inline_image(
    client: SessionClient, attachment_id: str
) -> tuple[bytes, str]:
    """The attachment's bytes + content type, read AS THE USER — EspoCRM checks
    access against the related session, so a viewer sees an image iff they can
    read the session it belongs to."""
    return await inline_images.fetch_inline_image(client, attachment_id)


async def _sync_attendees(
    client: SessionClient, session_id: str, attendees: list[str],
    admin_factory=None, current: Optional[set[str]] = None,
) -> int:
    """Make the session's attendee set exactly ``attendees``, via the relationship
    link endpoints. Setting ``sessionAttendeesIds`` on a record update does NOT
    reliably sync this custom many-to-many (same reason co-mentors use ``relate``),
    so we relate the added contacts and unrelate the removed ones.

    Each link goes through :func:`_link_or_escalate`: EspoCRM checks edit on BOTH
    sides of a relate, so attaching an attendee needs edit on the foreign Contact,
    which a Mentor Role scoped ``edit: own`` does not grant for a contact assigned
    to someone else (Greg Malkin's live incident, 2026-10-15 — the exact wall
    co-mentor linking hit on 2026-07-26). Only a ``noAccessToForeignRecord``
    denial is retried under the provisioning admin; a denial on the SESSION half
    still raises, so the user's own read/edit of the session remains the gate.

    Per-contact best-effort, returning the failure count (2026-07-20, Anthony
    Sacco's live incident): the FIELD edits are already saved when this runs, so
    a relate/unrelate rejection that even the admin fallback cannot clear must
    surface as a warning on a successful save — raising made the whole save read
    as failed."""
    # ``current`` = the attendee ids the caller already read (the session
    # invitations path reads the session before the save), saving a re-read.
    if current is None:
        current = set((await get_session(client, session_id)).get("attendees") or [])
    target = set(attendees or [])
    add, remove = target - current, current - target
    if add or remove:
        log.info("session %s attendees: +%d -%d", session_id, len(add), len(remove))
    failed = 0
    for cid in add:
        try:
            await _link_or_escalate(
                client, admin_factory, "relate", session_id, _ATTENDEE_LINK, cid,
                entity=SESSION,
            )
        except EspoError as exc:
            failed += 1
            log.warning(
                "attendee relate failed on session %s (contact %s): %s",
                session_id, cid, exc,
            )
    for cid in remove:
        try:
            await _link_or_escalate(
                client, admin_factory, "unrelate", session_id, _ATTENDEE_LINK, cid,
                entity=SESSION,
            )
        except EspoError as exc:
            failed += 1
            log.warning(
                "attendee unrelate failed on session %s (contact %s): %s",
                session_id, cid, exc,
            )
    return failed


async def _sanitize_enum_payload(client: SessionClient, payload: dict[str, Any]) -> None:
    """Drop enum/multiEnum values the live ``CSession`` no longer accepts, in place.

    So one drifted option can't 400 the whole create/update
    (``validationFailure``) — a non-required enum must never block a save (Doug's
    policy). Mirrors ``core.enum_filter.EnumSanitizer`` for the intake
    orchestrators, using the same live-options fetch this module already does for
    the editor (:func:`field_options`).

    - **single enum:** an unrecognized value is *omitted* (the key removed) — on an
      update that preserves the record's existing value rather than clearing it; on
      a create the field is left unset (server default / null).
    - **multiEnum:** only the unrecognized members are dropped; valid selections
      are kept.

    **Fails open:** if options can't be fetched (metadata error, dry-run) the
    payload is left untouched, so it never drops data it couldn't verify.
    """
    enum_keys = [k for k in payload if k in SESSION_ENUM_FIELDS]
    if not enum_keys:
        return
    try:
        options = await field_options(client)
    except Exception as exc:  # noqa: BLE001 — fail open, never block the save
        log.warning("could not fetch CSession enum options (%s); keeping values as-is", exc)
        return
    for key in enum_keys:
        opts = options.get(key)
        if opts is None:  # field not in the live options map — unverifiable, keep
            continue
        value = payload[key]
        if isinstance(value, list):  # multiEnum
            kept = [v for v in value if v in opts]
            dropped = [v for v in value if v not in opts]
            if dropped:
                log.warning("CSession.%s: dropping unrecognized %s (not in live enum)", key, dropped)
            payload[key] = kept
        elif value not in (None, "") and value not in opts:
            log.warning("CSession.%s: dropping unrecognized value %r (not in live enum)", key, value)
            del payload[key]


# Engagement statuses a completed session upgrades to Active: the engagement was
# assigned (or went dormant before any activity happened) and a completed session
# IS the activity that makes it live. Once Active the guard no longer matches, so
# only the first completed session flips it — later ones are no-ops, and a status
# a staffer set deliberately (On-Hold, Dormant, Completed, …) is never touched.
_ACTIVATE_ON_COMPLETED = ("Assigned", "Assignment Dormant")
_ENGAGEMENT_ACTIVE = "Active"
_SESSION_COMPLETED = "Completed"
_SESSION_SCHEDULED = "Scheduled"


def _parse_stamp(value: Any) -> Optional[datetime]:
    """A stored CRM datetime ("YYYY-MM-DD HH:MM:SS", UTC) — or a bare date —
    as an aware UTC datetime; ``None`` when empty/unparseable."""
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value), fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def contact_date_rules_on() -> bool:
    """``CONTACT_DATE_RULES`` (#164, ruling DR18), read on every call."""
    return bool(getattr(get_settings(), "contact_date_rules", False))


#: The chapter's own calendar day, for a last-contact field that holds a day
#: and no time (partners and funders). In UTC an evening contact would be
#: stored as tomorrow.
_CHAPTER_TZ = ZoneInfo("America/New_York")


def _fmt_last_contact(cfg: DomainConfig, when: datetime, *, rules: bool = False) -> str:
    """The last-contact value formatted for the domain's field type. With
    ``rules`` (``CONTACT_DATE_RULES``) a day is the chapter's day; without,
    the UTC day, as before."""
    if cfg.last_contact_type == "datetime":
        return when.strftime("%Y-%m-%d %H:%M:%S")
    return (when.astimezone(_CHAPTER_TZ) if rules else when).strftime("%Y-%m-%d")


def session_contact_date(
    session: dict[str, Any], *, created: bool, now: Optional[datetime] = None,
) -> Optional[datetime]:
    """The moment of contact a session save records (ruling DR18), or None.

    A session created counts now, whatever day it is for. A session saved as
    Completed counts on the day it was held. Any other status (Cancelled, No
    Show, or one the application does not know) counts for nothing, and an
    Ambassador Contact never does (``core/session_kinds.py``)."""
    if is_ambassador(session):
        return None
    status = session.get("status") or _SESSION_SCHEDULED
    if created:
        if status in (_SESSION_SCHEDULED, _SESSION_COMPLETED):
            return now or datetime.now(timezone.utc)
        return None
    return _parse_stamp(session.get("dateStart")) if status == _SESSION_COMPLETED else None


async def advance_last_contact(
    cfg: DomainConfig,
    client: SessionClient,
    parent_id: str,
    when: datetime,
    *,
    rules: Optional[bool] = None,
) -> Optional[tuple[Optional[str], str]]:
    """:func:`touch_last_contact` for a caller that must know the outcome:
    ``(old value, new value)`` when it wrote, None when there was nothing to
    move. A CRM failure is raised. ``rules`` None reads the switch."""
    attr = cfg.last_contact_attr
    if not attr or when > datetime.now(timezone.utc):
        return None  # a future date is not a contact
    new_val = _fmt_last_contact(
        cfg, when, rules=contact_date_rules_on() if rules is None else rules)
    rec = await client.get(cfg.parent_entity, parent_id, select=attr)
    current = rec.get(attr)
    # Advance-only: ISO date/datetime strings sort lexicographically. Compare
    # on the shorter granularity so a stored date ("2026-07-25") vs a new
    # datetime ("2026-07-25 14:00:00") is a same-day no-op, never a regress.
    if current:
        cur_s = str(current)
        n = min(len(cur_s), len(new_val))
        if cur_s[:n] >= new_val[:n]:
            return None
    await client.update(cfg.parent_entity, parent_id, {attr: new_val})
    log.info("advanced last contact on %s/%s from %s to %s",
             cfg.parent_entity, parent_id, current or "(empty)", new_val)
    return (str(current) if current else None), new_val


async def touch_last_contact(
    cfg: DomainConfig,
    client: SessionClient,
    parent_id: Optional[str],
    when: Optional[datetime],
    *,
    rules: Optional[bool] = None,
) -> None:
    """Advance the parent record's last-contact field to ``when`` — written only
    when it is more recent than the stored value and NOT in the future (a
    future-scheduled session is not a contact yet). Called when an outbound email
    is sent from the record or a session is recorded on it (Doug's request
    2026-07-25; ``DomainConfig.last_contact_attr``), and by the mail sync for an
    email sent from Gmail (#164).

    Best-effort by contract: any failure (no field configured, the caller's ACL
    can't edit the parent, a CRM error, the field absent on this CRM) is logged
    and swallowed — it never fails the email/session it rode in on. Runs as the
    passed client (normally the signed-in user, so their ACL applies)."""
    if not parent_id or when is None:
        return
    try:
        await advance_last_contact(cfg, client, parent_id, when, rules=rules)
    except Exception as exc:  # noqa: BLE001 — best-effort decoration, never fatal
        log.warning(
            "could not advance last contact on %s/%s: %s",
            cfg.parent_entity, parent_id, exc,
        )


async def _activate_engagement_on_completed(
    cfg: DomainConfig,
    client: SessionClient,
    parent_id: Optional[str],
    session_status: Optional[str],
) -> Optional[dict[str, Any]]:
    """Move an Assigned / Assignment Dormant engagement to Active when a session
    on it is saved as Completed. Mentor domain only (the other domains' parents
    have no engagement lifecycle). Best-effort — a CRM failure (e.g. the user's
    role can't edit the engagement) never fails the session save; the result dict
    tells the UI what happened (``None`` = the rule didn't apply)."""
    if cfg.parent_entity != ENGAGEMENT or not parent_id or session_status != _SESSION_COMPLETED:
        return None
    try:
        eng = await client.get(ENGAGEMENT, parent_id, select="engagementStatus")
        current = eng.get("engagementStatus")
        if current not in _ACTIVATE_ON_COMPLETED:
            return None
        await client.update(ENGAGEMENT, parent_id, {"engagementStatus": _ENGAGEMENT_ACTIVE})
        log.info("engagement %s: %s -> %s (completed session saved)",
                 parent_id, current, _ENGAGEMENT_ACTIVE)
        return {"activated": True, "from": current, "to": _ENGAGEMENT_ACTIVE}
    except EspoError as exc:
        log.warning("could not activate engagement %s after a completed session: %s",
                    parent_id, exc)
        return {"activated": False, "error": str(exc)}


async def _maybe_create_follow_up(
    cfg: DomainConfig,
    client: SessionClient,
    parent_id: str,
    session: dict[str, Any],
    *,
    owner_user_id: str,
    settings: Optional[Any],
    skip_invite: bool,
    actor_name: str = "",
) -> Optional[dict[str, Any]]:
    """Auto-create the agreed next session when one is closed (Doug's design,
    2026-07-22): a session saved as **Completed** with a future "Next session"
    date books a new **Scheduled** session on the record at that date/time,
    invited to every client contact + every CBM contact — the same default-
    invitee set a hand-created session starts with. The closed session's
    ``nextSessionDateTime`` stays untouched as the record of what was agreed;
    rescheduling happens by editing the created session, never this field.

    Guards (all quiet no-ops, ``None`` returned):
    - status not Completed, no next date, or the date is past/unparseable —
      a past "next date" is reference data, never a booking;
    - a session already exists at exactly that date/time (the re-save case);
    - ANY future Scheduled session already exists on the record — the next
      meeting is already on the books, and re-firing here would resurrect an
      old agreed date after a reschedule.

    Best-effort like the engagement-activation hook: a CRM failure never fails
    the closing save — the result dict carries ``created:false`` + the error
    for the UI. ``skip_invite`` = the user declined calendar invitations in
    the save-time prompt (the session is still created). With session
    invitations on (#140) that choice is stored on the new session as
    ``invitationStatus = Not invited``, the same state a hand-made session
    saved without inviting gets, so no later save invites anyone unasked;
    the result then carries the new session's ``invitation`` state."""
    if session.get("status") != _SESSION_COMPLETED:
        return None
    raw = session.get("nextSessionDateTime")
    next_dt = _parse_stamp(raw)
    if next_dt is None:
        return None
    if next_dt <= datetime.now(timezone.utc):
        log.info(
            "follow-up: next-session date %r on CSession/%s is in the past — "
            "kept as reference, nothing scheduled", raw, session.get("id"),
        )
        return None
    try:
        existing = await client.list_related(
            cfg.parent_entity, parent_id, cfg.parent_sessions_link,
            select="dateStart,status", max_size=_PAGE,
        )
        now = datetime.now(timezone.utc)
        for s in existing.get("list", []):
            ds = s.get("dateStart")
            if ds == raw:
                log.info(
                    "follow-up: %s/%s already has a session at %s — skipping",
                    cfg.parent_entity, parent_id, raw,
                )
                return None
            d = _parse_stamp(ds)
            if d and d > now and s.get("status") == _SESSION_SCHEDULED:
                log.info(
                    "follow-up: %s/%s already has an upcoming scheduled session "
                    "(%s) — skipping", cfg.parent_entity, parent_id, ds,
                )
                return None
        select = "name"
        if cfg.parent_manager_link:
            select += f",{cfg.parent_manager_link}Id"
        parent = await client.get(cfg.parent_entity, parent_id, select=select)
        # The record's active contacts are invited; a former contact never is.
        attendee_ids = [str(c["id"]) for c in await record_contacts(cfg, client, parent_id)]
        co_mentors: list[dict[str, Any]] = []
        if await comanager_link_available(cfg, client):
            co_data = await client.list_related(
                cfg.parent_entity, parent_id, cfg.comanager_link,
                select="name,cbmEmail,contactRecordId", max_size=_PAGE,
            )
            co_mentors = co_data.get("list", [])
        for member in await _cbm_contacts(client, cfg, parent, co_mentors):
            if member["contactId"] not in attendee_ids:
                attendee_ids.append(member["contactId"])
        changes = {
            "name": f"{next_dt:%Y-%m-%d} - " + (parent.get("name") or "").strip(),
            "status": _SESSION_SCHEDULED,
            "dateStart": str(raw),
            # Default one-hour slot, the editor's own duration default.
            "dateEnd": (next_dt + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S"),
        }
        # Reuse the normal create path: owner/team stamping, enum sanitizing,
        # attendee relates, and the calendar hook all apply. No recursion — the
        # created session is Scheduled, so its own follow-up check no-ops.
        created = await create_session(
            cfg, client, parent_id, changes, attendee_ids,
            owner_user_id=owner_user_id, settings=settings,
            skip_calendar=skip_invite, actor_name=actor_name,
        )
    except EspoError as exc:
        log.warning(
            "follow-up session create failed on %s/%s: %s",
            cfg.parent_entity, parent_id, exc,
        )
        return {"created": False, "error": str(exc)}
    log.info(
        "follow-up session %s created on %s/%s for %s (%d attendee(s), invites %s)",
        created.get("id"), cfg.parent_entity, parent_id, raw,
        len(attendee_ids), "skipped" if skip_invite else "requested",
    )
    result: dict[str, Any] = {
        "created": True,
        "id": created.get("id"),
        "name": created.get("name"),
        "dateStart": str(raw),
        "parentId": parent_id,
    }
    if created.get("calendar") is not None:
        result["calendar"] = created["calendar"]
    if created.get("invitation") is not None:  # session invitations on (#140)
        result["invitation"] = created["invitation"]
    if created.get("warning"):
        result["warning"] = created["warning"]
    return result


async def accept_engagement(
    cfg: DomainConfig,
    client: SessionClient,
    parent_id: str,
    actor: Optional[str] = None,
) -> dict[str, Any]:
    """The mentor accepts a newly-assigned engagement from the grid: the domain's
    ``list_status_accept`` transition (Pending Acceptance → Assigned), written as
    the signed-in user so EspoCRM enforces their ACL.

    The status is re-read first and the call rejected (:class:`SessionError` →
    a 400, nothing written) when the record has moved on — the stale-grid guard,
    same shape as Client Administration's assign (v0.72.1). A best-effort stream
    note stamps the acceptance into the engagement's history naming the actor
    (the v0.74.0 audit-trail convention)."""
    if not cfg.list_status_accept or cfg.parent_entity != ENGAGEMENT:
        raise SessionError("This record's status cannot be changed here.")
    from_status, to_status = cfg.list_status_accept
    eng = await client.get(ENGAGEMENT, parent_id, select="engagementStatus")
    current = eng.get("engagementStatus")
    if current != from_status:
        raise SessionError(
            f'This engagement is no longer "{from_status}"'
            f'{f" (it is now {current!r})" if current else ""} — refresh the list.'
        )
    await client.update(ENGAGEMENT, parent_id, {"engagementStatus": to_status})
    log.info("engagement %s accepted: %s -> %s", parent_id, from_status, to_status)
    await post_stream_note(
        client, ENGAGEMENT, parent_id,
        f"Engagement accepted via the session tools{_by(actor)} — "
        f"status {from_status} → {to_status}.",
    )
    return {"status": "ok", "from": from_status, "to": to_status}


async def status_edit_options(cfg: DomainConfig, client: SessionClient) -> list[str]:
    """Live enum options for the domain's editable status field (CRM = truth),
    for the Overview status picker. Empty when the domain doesn't enable it."""
    if not cfg.status_edit_attr:
        return []
    fields = await client.metadata(f"entityDefs.{cfg.parent_entity}.fields") or {}
    opts = (fields.get(cfg.status_edit_attr) or {}).get("options")
    return [o for o in opts if o] if isinstance(opts, list) else []


async def set_status(
    cfg: DomainConfig,
    client: SessionClient,
    parent_id: str,
    new_status: str,
    actor: Optional[str] = None,
) -> dict[str, Any]:
    """Change the parent record's status to any live enum value from the Overview
    picker, written as the signed-in user so EspoCRM enforces their ACL.

    The value is validated against the live options (a stale/invalid pick raises
    :class:`SessionError` → 400, nothing written); an unchanged pick is a no-op.
    A best-effort stream note stamps the change into history naming the actor
    (the v0.74.0 audit-trail convention)."""
    if not cfg.status_edit_attr:
        raise SessionError("This record's status cannot be changed here.")
    options = await status_edit_options(cfg, client)
    if options and new_status not in options:
        raise SessionError(f'"{new_status}" is not a valid status.')
    rec = await client.get(cfg.parent_entity, parent_id, select=cfg.status_edit_attr)
    current = rec.get(cfg.status_edit_attr)
    if current == new_status:
        return {"status": "ok", "from": current, "to": new_status, "changed": False}
    await client.update(cfg.parent_entity, parent_id, {cfg.status_edit_attr: new_status})
    log.info("%s %s status %s -> %s", cfg.parent_entity, parent_id, current, new_status)
    closed_on = None
    if cfg.parent_entity == ENGAGEMENT_CLOSE.ENGAGEMENT:
        # Ruling 70: a closing engagement gains its close date.
        closed_on = await ENGAGEMENT_CLOSE.stamp_close_date(client, parent_id, new_status)
    await post_stream_note(
        client, cfg.parent_entity, parent_id,
        f"Status changed from {current or '—'} to {new_status} "
        f"via the session tools{_by(actor)}.",
    )
    return {"status": "ok", "from": current, "to": new_status, "changed": True,
            **({"closeDate": closed_on} if closed_on else {})}


async def set_primary_contact(
    cfg: DomainConfig,
    client: SessionClient,
    parent_id: str,
    contact_id: str,
    actor: Optional[str] = None,
) -> dict[str, Any]:
    """Designate one of the record's related contacts as its PRIMARY contact —
    the Details contacts table's "Make primary" action (Doug's ruling
    2026-07-24: there must be an easy way to change it).

    Writes the parent's primary-contact FK (``primaryPartnercontact`` /
    ``sponsorContact``) as the signed-in user, so EspoCRM enforces their ACL.
    The contact must already be linked to this record — the picker is the table
    of its own contacts, and setting a primary who isn't on the record would
    leave the Overview pointing at a stranger. An unchanged pick is a no-op.
    A best-effort stream note stamps the change (v0.74.0 audit convention).
    """
    if not cfg.primary_contact_settable:
        raise SessionError("This record's primary contact cannot be changed here.")
    attr = cfg.primary_contact_id_attr
    related = await record_contacts(cfg, client, parent_id, include_former=True)
    match = next((c for c in related if c.get("id") == contact_id), None)
    if match is None:
        raise SessionError(
            "That contact isn't on this record — add it to the contacts list first."
        )
    if not match.get("active", True):
        raise SessionError(
            f"{match.get('name') or 'This person'} is a former contact of this record. "
            "Make them an active contact again first."
        )
    rec = await client.get(cfg.parent_entity, parent_id, select=attr)
    current = rec.get(attr)
    name = match.get("name") or "the contact"
    if current == contact_id:
        return {"status": "ok", "contactId": contact_id, "contactName": name, "changed": False}
    await client.update(cfg.parent_entity, parent_id, {attr: contact_id})
    log.info(
        "%s %s primary contact %s -> %s", cfg.parent_entity, parent_id, current, contact_id
    )
    await post_stream_note(
        client, cfg.parent_entity, parent_id,
        f"{name} set as the primary contact via the session tools{_by(actor)}.",
    )
    return {"status": "ok", "contactId": contact_id, "contactName": name, "changed": True}


async def create_session(
    cfg: DomainConfig,
    client: SessionClient,
    parent_id: str,
    changes: dict[str, Any],
    attendees: Optional[list[str]] = None,
    owner_user_id: Optional[str] = None,
    *,
    settings: Optional[Any] = None,
    skip_calendar: bool = False,
    skip_follow_up_invite: bool = False,
    admin_factory=None,
    invitation: Optional[str] = None,
    invitation_message: Optional[str] = None,
    actor_name: str = "",
    meeting_transcribed: Optional[bool] = None,
    calendar_entry: Optional[str] = None,
) -> dict[str, Any]:
    """Create a ``CSession`` linked to ``parent_id`` and return it (with id).

    ``calendar_entry`` is the id of an entry already in the member's own
    Google Calendar (#178, ruling CW3). The entry is read again as the member
    and :class:`CalendarEntryRefused` is raised, before anything is written,
    when it cannot be used. The session is then created with the entry's id
    and organizer in place, and Google is asked to change nothing and to send
    nothing, whatever ``invitation`` says. Ignored where
    :func:`calendar_tie_on` is false.

    ``invitation`` / ``invitation_message`` / ``actor_name`` belong to session
    invitations (#140) and are used only when that feature is present on the
    session (``invitationsEnabled``): the member's choice (one of
    ``INVITE_CHOICES``; None = the page sent none, which is the behaviour
    before the feature, with ``skip_calendar`` read as "without inviting"),
    the message for the invitees, and the member's name for the stored state.
    ``meeting_transcribed`` is the member's transcript choice (ruling SI7;
    None = none made), likewise only where invitations are present.

    ``skip_calendar=True`` = the user declined the automatic Google Calendar
    invite in the pre-save prompt (they'll schedule it manually), so the
    calendar hook is not called; the response says so via
    ``calendar={ok, skipped, declined}``.

    Stamps the creating user as the session's assigned user so it is theirs to
    read/edit — required because these tools run under a role whose ``CSession``
    read/edit scope is ``own``: an unassigned session would be invisible to its
    own author right after creation. Written to BOTH ``assignedUser`` and
    ``assignedUsers`` (CSession has both, like CEngagement) so it sticks whichever
    the instance uses.

    Mentor domain: the engagement's WHOLE mentor team (assigned mentor +
    co-mentors) is stamped into ``assignedUsers``, not just the creator —
    every mentor on the engagement must see every session on it (read=own).
    """
    invitation = check_invitation_choice(invitation)  # before anything is written
    payload = _session_payload(changes)
    stripped_images = _strip_embedded_images(payload)
    payload[cfg.session_parent_fk] = parent_id
    payload.setdefault("sessionType", cfg.default_session_type)
    payload.setdefault("status", "Scheduled")  # CRM status vocabulary: Scheduled/Completed/Cancelled/No Show
    tie: Optional[dict[str, str]] = None
    if calendar_entry and owner_user_id and settings is not None and calendar_tie_on():
        from sessions import gcal  # lazy — gcal imports this module

        tie = await gcal.tie_values(settings, client, owner_user_id, calendar_entry)
    if owner_user_id:
        payload.setdefault("assignedUserId", owner_user_id)
        team = await _engagement_mentor_user_ids(cfg, client, parent_id)
        payload.setdefault(
            "assignedUsersIds",
            [owner_user_id] + [u for u in team if u != owner_user_id],
        )
    await _sanitize_enum_payload(client, payload)
    if tie:
        payload.update(tie)
    created = await client.create(SESSION, payload)
    # A new partner or funder session carries every manager of its parent
    # (#111, MANAGER_OWN_ACCESS; best-effort, under the org-wide key — the
    # create itself stays as the user, with the creator, as before).
    access = None
    if manager_access.domain_for(cfg.parent_entity) is not None and created.get("id"):
        access = manager_access.public(
            await manager_access.stamp_new_session(cfg, parent_id, created["id"]))
    # The session EXISTS from here on — a failure on any follow-up write must
    # surface as success-with-warning naming the session, never as "Could not
    # create session" (which invites a retry that duplicates it). P2,
    # reliability review 2026-07-17; the create_contact pattern.
    attendee_warning = None
    if stripped_images:
        attendee_warning = _embedded_image_warning(stripped_images)
    if attendees:  # new record => relate all chosen attendees
        failed: list[str] = []
        for cid in attendees:
            try:
                await _link_or_escalate(
                    client, admin_factory, "relate", created["id"],
                    _ATTENDEE_LINK, cid, entity=SESSION,
                )
            except EspoError as exc:
                failed.append(cid)
                log.warning(
                    "attendee relate failed on new session %s (contact %s): %s",
                    created.get("id"), cid, exc,
                )
        if failed:
            attendee_warning = ((attendee_warning + " ") if attendee_warning else "") + (
                f"The session was created, but {len(failed)} of "
                f"{len(attendees)} attendee(s) could not be attached — open the "
                "session and re-save its attendees. Do not create it again."
            )
    log.info(
        "created session %s on %s/%s type=%s attendees=%d",
        created.get("id"), cfg.parent_entity, parent_id, payload.get("sessionType"),
        len(attendees or []),
    )
    if attendees:
        # An attendee linked for the member under the administrator (a Contact
        # the member cannot read) is made readable to the record's managers.
        await reveal_attendees(cfg, client, created["id"])
    # Same rule as the attendee relate above: the session EXISTS, so a failure
    # re-reading it must not surface as "Could not create session" — that reads
    # as "nothing was saved" and invites the retry that duplicates it (three
    # identical sessions on one engagement, 2026-07-17). Fall back to the record
    # the create returned; the UI re-fetches the record right after a save.
    try:
        session = await get_session(client, created["id"])
    except EspoError as exc:
        log.warning("could not re-read new session %s: %s", created.get("id"), exc)
        session = dict(created)
        attendee_warning = (attendee_warning or "") + (
            " The session was created, but its details could not be re-read — "
            "refresh the record to see it. Do not create it again."
        ).strip()
    if attendee_warning:
        session["warning"] = attendee_warning
    if access is not None:
        session["managerAccess"] = access
    engagement = None
    if not is_ambassador(payload):  # an ambassador contact is not mentoring
        engagement = await _activate_engagement_on_completed(
            cfg, client, parent_id, payload.get("status")
        )
    if engagement is not None:
        session["engagement"] = engagement
    inv_on = (bool(session.get("invitationsEnabled")) and settings is not None
              and bool(owner_user_id))
    # No event is wanted: the old page's "Save without invite", or the new
    # choice. (A new session has no event to change, so "without notifying"
    # means the same here.)
    no_event = skip_calendar or invitation in (
        INVITE_WITHOUT_INVITING, INVITE_WITHOUT_NOTIFYING)
    declined = {"ok": True, "skipped": True, "declined": True}
    if tie:
        from sessions import gcal  # lazy — gcal imports this module

        session["calendar"] = gcal.tied_result(session, tie)
    elif no_event and not inv_on:
        session["calendar"] = declined
    elif settings is not None and owner_user_id:
        from sessions import gcal  # lazy — gcal imports this module

        extra: dict[str, Any] = {}
        if inv_on:
            extra = {
                "invitation": INVITE_WITHOUT_INVITING if no_event else invitation,
                "message": invitation_message, "actor_name": actor_name,
                "transcribe": meeting_transcribed,
            }
        cal = await gcal.sync_session_calendar(
            settings, cfg, client, owner_user_id, session, changes,
            attendees_changed=bool(attendees), is_new=True, parent_id=parent_id,
            **extra,
        )
        if no_event and cal.get("disabled"):  # the calendar is off: as before
            cal = declined
        session["calendar"] = cal
    # A session created straight in the Completed state with an agreed next
    # date books the follow-up too (the mentor recorded a held meeting and its
    # agreed next one in a single save).
    if owner_user_id:
        follow_up = await _maybe_create_follow_up(
            cfg, client, parent_id, session,
            owner_user_id=owner_user_id, settings=settings,
            skip_invite=skip_follow_up_invite, actor_name=actor_name,
        )
        if follow_up is not None:
            session["followUp"] = follow_up
    # Recording a session is a contact: advance the parent's last-contact date to
    # the meeting date (advance-only; a future scheduled session is skipped).
    # CONTACT_DATE_RULES (#164, DR18): to today instead, whatever day the
    # session is for, and never for a session that did not take place.
    if contact_date_rules_on():
        contact_at = session_contact_date(
            {**payload, **{k: v for k, v in session.items() if v}}, created=True)
    else:
        contact_at = _parse_stamp(session.get("dateStart") or changes.get("dateStart"))
    await touch_last_contact(cfg, client, parent_id, contact_at)
    return session


async def update_session(
    cfg: DomainConfig,
    client: SessionClient,
    session_id: str,
    changes: dict[str, Any],
    attendees: Optional[list[str]] = None,
    *,
    user_id: Optional[str] = None,
    settings: Optional[Any] = None,
    skip_follow_up_invite: bool = False,
    admin_factory=None,
    invitation: Optional[str] = None,
    invitation_message: Optional[str] = None,
    actor_name: str = "",
    meeting_transcribed: Optional[bool] = None,
) -> dict[str, Any]:
    """Update whitelisted fields on a session; sync attendees separately.

    ``attendees=None`` leaves the attendee set untouched; a list (incl. ``[]``)
    replaces it via the relationship endpoints (see :func:`_sync_attendees`).
    ``admin_factory`` is threaded to the attendee sync for the foreign-record
    escalation — see :func:`_sync_attendees`.

    Session invitations (#140), only where the feature is present: the
    session is read BEFORE the save, so the calendar hook is told what really
    changed. A field sent with the value it already had, and an attendee list
    equal to the stored one, are not changes: such a save makes no calendar
    request. ``invitation`` is the member's choice (``INVITE_CHOICES``; None =
    the page sent none), ``invitation_message`` the message for the invitees
    (None = not sent), ``actor_name`` the member's name for the stored state,
    ``meeting_transcribed`` the transcript choice (ruling SI7; None = none
    made)."""
    invitation = check_invitation_choice(invitation)
    payload = _session_payload(changes)
    stripped_images = _strip_embedded_images(payload)
    await _sanitize_enum_payload(client, payload)
    inv_before: Optional[dict[str, Any]] = None
    # Outside invitees (#140): every attendee is made readable to the record's
    # managers before the session is read, so a save by a co-manager never
    # drops a person that co-manager could not see. No-op with the switch off.
    await reveal_attendees(cfg, client, session_id)
    if settings is not None and user_id and invitations_switch_on():
        try:
            # The metadata read is cached; the session itself is read only
            # where the CRM has the fields, so a CRM without them is asked
            # nothing it was not asked before.
            if invitation_fields_present(
                    await client.metadata(f"entityDefs.{SESSION}.fields")):
                inv_before = await get_session(client, session_id)
        except EspoError as exc:
            log.warning("session %s not read before its save (invitations): %s",
                        session_id, exc)
        if inv_before is not None and not inv_before.get("invitationsEnabled"):
            inv_before = None
    if payload:
        await client.update(SESSION, session_id, payload)
    attendee_failures = 0
    if attendees is not None:
        attendee_failures = await _sync_attendees(
            client, session_id, attendees, admin_factory=admin_factory,
            current=(set(inv_before.get("attendees") or [])
                     if inv_before is not None else None),
        )
        await reveal_attendees(cfg, client, session_id)
    session = await get_session(client, session_id)
    warnings: list[str] = []
    if stripped_images:
        warnings.append(_embedded_image_warning(stripped_images))
    if attendee_failures:
        warnings.append(
            f"The session was saved, but {attendee_failures} attendee "
            f"change(s) could not be applied — you may not have permission to "
            f"those contact records. Ask {abbr()} staff to check the contact's "
            f"assigned users, then re-save the attendees."
        )
    if warnings:
        session["warning"] = " ".join(warnings)
    # The status / next-date payload triggers below are diff-driven (the
    # frontend sends only changed fields), so a notes-only edit to an
    # already-completed session can neither re-activate a parked engagement
    # nor re-book a follow-up whose date has since been rescheduled.
    follow_up_trigger = (
        "status" in payload or "nextSessionDateTime" in payload
    ) and user_id
    parent_id: Optional[str] = None
    if follow_up_trigger or (
        cfg.parent_entity == ENGAGEMENT and payload.get("status") == _SESSION_COMPLETED
    ):
        parent = await client.get(SESSION, session_id, select=cfg.session_parent_fk)
        parent_id = parent.get(cfg.session_parent_fk)
    # Only a save that CHANGES the status to Completed triggers the engagement
    # activation.
    if cfg.parent_entity == ENGAGEMENT and payload.get("status") == _SESSION_COMPLETED \
            and not is_ambassador(session) and not is_ambassador(payload):
        engagement = await _activate_engagement_on_completed(
            cfg, client, parent_id, payload.get("status")
        )
        if engagement is not None:
            session["engagement"] = engagement
    if settings is not None and user_id:
        from sessions import gcal  # lazy — gcal imports this module

        if inv_before is not None and session.get("invitationsEnabled"):
            def _unchanged(old: Any, new: Any) -> bool:
                return (old in ("", None) and new in ("", None)) or old == new

            session["calendar"] = await gcal.sync_session_calendar(
                settings, cfg, client, user_id, session,
                {k: v for k, v in changes.items()
                 if not _unchanged(inv_before.get(k), v)},
                attendees_changed=(set(session.get("attendees") or [])
                                   != set(inv_before.get("attendees") or [])),
                is_new=False, invitation=invitation, message=invitation_message,
                before=inv_before, actor_name=actor_name, transcribe=meeting_transcribed,
            )
        else:
            session["calendar"] = await gcal.sync_session_calendar(
                settings, cfg, client, user_id, session, changes,
                attendees_changed=(attendees is not None), is_new=False,
            )
    # A save that leaves the session Completed with an agreed next date books
    # the follow-up session (see _maybe_create_follow_up). Payload-gated: only
    # a save that touched status or the next date can fire.
    if follow_up_trigger and parent_id:
        follow_up = await _maybe_create_follow_up(
            cfg, client, parent_id, session,
            owner_user_id=user_id, settings=settings,
            skip_invite=skip_follow_up_invite, actor_name=actor_name,
        )
        if follow_up is not None:
            session["followUp"] = follow_up
    # Recording/updating a session is a contact: advance the parent's last-contact
    # date (advance-only; a future-dated session is skipped inside the helper).
    # Resolve the parent only if a trigger above didn't already.
    # CONTACT_DATE_RULES (#164, DR18): only a session that is Completed counts,
    # on the day it was held; for any other save nothing is read or written.
    if contact_date_rules_on():
        contact_at = session_contact_date(session, created=False)
    else:
        contact_at = _parse_stamp(session.get("dateStart") or changes.get("dateStart"))
    if cfg.last_contact_attr and contact_at is not None:
        if parent_id is None:
            try:
                parent = await client.get(
                    SESSION, session_id, select=cfg.session_parent_fk
                )
                parent_id = parent.get(cfg.session_parent_fk)
            except EspoError as exc:
                log.warning(
                    "could not resolve parent for last-contact on session %s: %s",
                    session_id, exc,
                )
        await touch_last_contact(cfg, client, parent_id, contact_at)
    return session


async def send_invitation(
    cfg: DomainConfig,
    client: SessionClient,
    session_id: str,
    *,
    user_id: str,
    settings: Any,
    message: Optional[str] = None,
    actor_name: str = "",
    meeting_transcribed: Optional[bool] = None,
) -> dict[str, Any]:
    """Send a session's invitation now (#140): **Send invitation**, **Send
    again** and **Send update**. With no calendar event one is made and the
    invitees are emailed; with one, it is brought up to date and every
    invitee is emailed, whatever changed. Returns the session as a save does,
    with ``calendar`` and ``invitation``. Never raises over Google: a failure
    is ``calendar.ok = False`` with the reason in words, and is stored.

    :class:`SessionError` when session invitations are not present here."""
    await reveal_attendees(cfg, client, session_id)
    session = await get_session(client, session_id)
    if not session.get("invitationsEnabled"):
        raise SessionError(
            "Session invitations are not available on this system yet, so "
            "nothing was sent.")
    from sessions import gcal  # lazy — gcal imports this module

    cal = await gcal.sync_session_calendar(
        settings, cfg, client, user_id, session, {},
        attendees_changed=False, is_new=False, invitation=INVITE_SEND,
        message=message, before=dict(session), actor_name=actor_name, force=True,
        transcribe=meeting_transcribed,
    )
    if cal.get("disabled") and not cal.get("error") and not cal.get("sandbox"):
        cal = dict(cal, error="Google Calendar events are switched off on this "
                              "system, so no invitation was sent.")
    session["calendar"] = cal
    return session


async def _profile_user_id(client: SessionClient, mentor_profile_id: str) -> Optional[str]:
    """The login User linked to a CMentorProfile (either assignment shape)."""
    profile = await client.get(
        MENTOR_PROFILE, mentor_profile_id, select="assignedUserId,assignedUsersIds"
    )
    return assigned_user_id(profile)


# CEngagement's hasMany link to its sessions (the mentor domain's
# parent_sessions_link) — used by the co-mentor add/remove session stamping.
_ENGAGEMENT_SESSIONS_LINK = "engagementSessions"


async def _engagement_mentor_user_ids(
    cfg: DomainConfig, client: SessionClient, parent_id: str
) -> list[str]:
    """Login Users of the engagement's whole mentor team — the assigned mentor
    (``mentorProfile``) plus every co-mentor (``additionalMentors``). Mentor
    domain only (other domains have no co-mentors); best-effort — an unreadable
    link just yields fewer users, never an error.
    """
    if not cfg.supports_comentor or cfg.parent_entity != ENGAGEMENT:
        return []  # the stamping machinery is the engagement's (read-own roles)
    ids: list[str] = []
    try:
        eng = await client.get(ENGAGEMENT, parent_id, select="mentorProfileId")
        if eng.get("mentorProfileId"):
            uid = await _profile_user_id(client, eng["mentorProfileId"])
            if uid:
                ids.append(uid)
        co = await client.list_related(
            ENGAGEMENT, parent_id, _COMENTOR_LINK,
            select="assignedUserId,assignedUsersIds", max_size=_PAGE,
        )
        for r in co.get("list", []):
            uid = assigned_user_id(r)
            if uid and uid not in ids:
                ids.append(uid)
    except EspoError as exc:
        log.warning("could not resolve mentor-team users for engagement %s: %s",
                    parent_id, exc)
    return ids


async def _profile_display_name(client: SessionClient, mentor_profile_id: str) -> str:
    """The mentor profile's name, for stream notes — 'CBM contact' when unreadable."""
    try:
        rec = await client.get(MENTOR_PROFILE, mentor_profile_id, select="name")
        return rec.get("name") or f"{abbr()} contact"
    except EspoError:
        return f"{abbr()} contact"


async def _engagement_client_records(
    client: SessionClient, engagement_id: str
) -> list[tuple[str, str]]:
    """(entity, id) pairs for the engagement's client-side records — the same set
    Client Administration re-homes on an assignment: every related contact, the
    client profile, and the company (``clientOrganization``, falling back to the
    client profile's ``linkedCompany`` — intake-created engagements carry the
    Account only there).
    """
    eng = await client.get(
        ENGAGEMENT,
        engagement_id,
        select="primaryEngagementContactId,engagementClientId,clientOrganizationId",
    )
    contact_ids: list[str] = []
    if eng.get("primaryEngagementContactId"):
        contact_ids.append(eng["primaryEngagementContactId"])
    related = await client.list_related(
        ENGAGEMENT, engagement_id, ENGAGEMENT_CONTACTS, select="id", max_size=_PAGE
    )
    for r in related.get("list", []):
        if r["id"] not in contact_ids:
            contact_ids.append(r["id"])
    client_id = eng.get("engagementClientId")
    account_id = eng.get("clientOrganizationId")
    if client_id and not account_id:
        try:
            prof = await client.get(CLIENT_PROFILE, client_id, select="linkedCompanyId")
            account_id = prof.get("linkedCompanyId")
        except EspoError as exc:
            log.warning(
                "linkedCompany fallback read failed for CClientProfile/%s — "
                "the company stays blank: %s", client_id, exc,
            )
    pairs: list[tuple[str, str]] = [(CONTACT, cid) for cid in contact_ids]
    if client_id:
        pairs.append((CLIENT_PROFILE, client_id))
    if account_id:
        pairs.append((ACCOUNT, account_id))
    return pairs


async def _stamp_client_records(
    client: SessionClient, engagement_id: str, user_id: str, *, remove: bool = False
) -> tuple[int, int]:
    """Add (or remove) ``user_id`` in ``assignedUsers`` of the engagement's client
    records (contacts / client profile / company) so a co-mentor gets the same
    access to them as the assigned mentor — Doug's defect report 2026-07-16: the
    co-mentor add stamped only the engagement itself.

    Touches ONLY the multi-user ``assignedUsersIds``; the single ``assignedUser``
    (the primary owner, e.g. the assigned mentor on a Contact) is never changed.
    An entity without "Multiple Assigned Users" enabled silently ignores the
    write (Contact needed that checkbox — enabled on the prod CRM 2026-07-16).
    Per-record best-effort; returns ``(updated, total)``.
    """
    try:
        pairs = await _engagement_client_records(client, engagement_id)
    except EspoError as exc:
        log.warning(
            "co-mentor client-record stamp: engagement %s unreadable: %s",
            engagement_id, exc,
        )
        return 0, 0
    updated = 0
    for entity, rid in pairs:
        try:
            rec = await client.get(entity, rid, select="assignedUsersIds")
            current = list(rec.get("assignedUsersIds") or [])
            if remove:
                if user_id not in current:
                    continue
                await client.update(
                    entity, rid,
                    {"assignedUsersIds": [u for u in current if u != user_id]},
                )
            else:
                if user_id in current:
                    continue
                await client.update(
                    entity, rid, {"assignedUsersIds": current + [user_id]}
                )
            updated += 1
        except EspoError as exc:
            log.warning(
                "co-mentor client-record stamp skipped (%s %s): %s", entity, rid, exc
            )
    return updated, len(pairs)


def _by(actor: Optional[str]) -> str:
    """`` by <name>`` for the co-mentor stream notes. The Note is created as the
    acting user, so Espo's stream already shows them as the author — naming them
    in the text as well keeps the record self-contained when it's read via the
    API, an export, or a quoted copy where authorship isn't visible.
    """
    return f" by {actor}" if actor else ""


async def _link_or_escalate(
    client: SessionClient,
    admin_factory,
    op: str,
    engagement_id: str,
    link: str,
    related_id: str,
    entity: str = ENGAGEMENT,
) -> None:
    """relate/unrelate as the signed-in user, falling back to the provisioning
    admin ONLY for a foreign-record denial.

    EspoCRM checks edit on BOTH sides of a link. Attaching a co-mentor therefore
    needs edit on the OTHER mentor's ``CMentorProfile`` — which a Mentor Role
    scoped to ``edit: own`` does not grant, so the whole feature 403s for every
    non-admin mentor (live on prod 2026-07-26; crm-test had ``edit: all`` and
    prod did not — the two drifted apart on 2026-07-16). Granting every mentor
    edit on every mentor profile just to make the link possible is a poor trade,
    so the narrow escalation is:

    * the user's own token attempts the link FIRST — EspoCRM's check on the
      ENGAGEMENT is the real authorization gate and it must pass on its own;
    * only ``noAccessToForeignRecord`` (the foreign half, which by definition
      means the engagement half already passed) is retried as the admin.

    Anything else — including a denial on the engagement — raises unchanged. If
    no admin credentials are configured, so does the original error, so the user
    still gets the readable "missing grant" 403.
    """
    try:
        await getattr(client, op)(entity, engagement_id, link, related_id)
        return
    except EspoError as exc:
        escalatable = is_forbidden(exc) and "noAccessToForeignRecord" in str(exc)
        if not escalatable or admin_factory is None:
            raise
        log.info(
            "%s %s/%s/%s denied on the linked record — retrying as the "
            "provisioning admin (the user's edit access to the engagement "
            "already passed)", op, entity, engagement_id, link,
        )
        try:
            admin = await admin_factory()
            await getattr(admin, op)(entity, engagement_id, link, related_id)
        except Exception as admin_exc:  # noqa: BLE001
            # Surface the USER's error — it names the missing grant, which is
            # the actionable fact; the admin fallback failing is our problem.
            log.warning("admin fallback for %s also failed: %s", op, admin_exc)
            raise exc from None


async def _backfill_sessions(
    client: SessionClient, engagement_id: str, user_id: str
) -> tuple[int, int, bool]:
    """Stamp ``user_id`` on every existing session of the engagement, so a new
    co-mentor sees the whole session history (CSession read=own).

    Per session best-effort: under edit=own the acting mentor can stamp only
    sessions they own, and the rest are left for the nightly repair
    (``assignments.stamps``, #176). Returns ``(carrying, total, listed)``: how
    many sessions carry the user now, how many there are, and whether the
    sessions could be read at all."""
    try:
        data = await client.list_related(
            ENGAGEMENT, engagement_id, _ENGAGEMENT_SESSIONS_LINK,
            select="assignedUsersIds", max_size=_PAGE,
        )
    except EspoError as exc:
        log.warning("co-mentor session stamp: sessions of engagement %s unreadable: %s",
                    engagement_id, exc)
        return 0, 0, False
    rows = data.get("list", [])
    carrying = 0
    for s in rows:
        cur = list(s.get("assignedUsersIds") or [])
        if user_id not in cur:
            try:
                await client.update(SESSION, s["id"], {"assignedUsersIds": cur + [user_id]})
            except EspoError as exc:
                log.warning("co-mentor session stamp skipped (session %s): %s", s["id"], exc)
                continue
        carrying += 1
    return carrying, len(rows), True


def _missed_sessions_warning(
    name: str, carrying: int, total: int, listed: bool, eng: dict[str, Any]
) -> Optional[str]:
    """What the member is told when a new co-mentor did not get every existing
    session, or None. The nightly repair is promised only where it runs: an
    engagement with a mentor, in a status it does not leave out."""
    if listed and carrying == total:
        return None
    what = (
        f"{total - carrying} of the {total} sessions already on this engagement "
        "could not be shared with them" if listed
        else "the sessions already on this engagement could not be shared with them"
    )
    repaired = (eng.get("mentorProfileId")
                and (eng.get("engagementStatus") or "") not in stamps.TERMINAL_STATUSES)
    then = (
        "The nightly repair shares them, so look again tomorrow." if repaired
        else "The nightly repair leaves this engagement out, so ask a system "
             "administrator to share them."
    )
    return f"{name} was added, but {what}. {then}"


async def add_comentor(
    client: SessionClient, engagement_id: str, mentor_profile_id: str,
    actor: Optional[str] = None, admin_factory=None, cfg: Optional[DomainConfig] = None,
) -> dict[str, Any]:
    """Attach a co-mentor (CMentorProfile) to an engagement (additionalMentors).
    ``actor`` (the signed-in user's display name) is woven into the stream note
    so the history reads "who did this" even outside the stream UI.

    Also adds the co-mentor's login User to the engagement's ``assignedUsers``:
    the Mentor Role reads CEngagement at "own", and with ``assignedUser``
    disabled "own" means membership in ``assignedUsers`` — without this the
    engagement never appears in the co-mentor's own engagement list. The same
    User is also stamped onto the engagement's client records (contacts / client
    profile / company — :func:`_stamp_client_records`) so the co-mentor can work
    them like the assigned mentor. Best-effort (the relate is the source of
    truth); a failure returns a ``warning`` the UI shows instead of silently
    leaving the co-mentor blind, and so does an existing session that could not
    be stamped (:func:`_backfill_sessions`). A stream note on the engagement records what
    was done (and via which app).

    The link itself goes through :func:`_link_or_escalate` — see there for why a
    foreign-record denial is retried under the provisioning admin.
    """
    if cfg is not None and cfg.parent_entity != ENGAGEMENT:
        # Partner / funder (v0.251.0): the link and a history note. No
        # visibility stamps — those roles read at team level, and the record
        # types carry the single assignedUser only — and no session backfill.
        await _link_or_escalate(
            client, admin_factory, "relate", engagement_id, cfg.comanager_link,
            mentor_profile_id, entity=cfg.parent_entity,
        )
        name = await _profile_display_name(client, mentor_profile_id)
        await post_stream_note(
            client, cfg.parent_entity, engagement_id,
            f"Added {cfg.comanager_word} {name} via the session tools{_by(actor)}.",
        )
        return {"status": "ok"}
    # A member is never a co-mentor (core/member_kinds, #102); the picker
    # leaves them out, and this refuses an id sent past it.
    prof = await client.get(MENTOR_PROFILE, mentor_profile_id, select="name,mentorType")
    if member_kinds.is_member(prof):
        raise SessionError(member_kinds.refusal(prof.get("name")))
    await _link_or_escalate(
        client, admin_factory, "relate", engagement_id, _COMENTOR_LINK, mentor_profile_id
    )
    name = await _profile_display_name(client, mentor_profile_id)
    try:
        user_id = await _profile_user_id(client, mentor_profile_id)
        if not user_id:
            await post_stream_note(
                client, ENGAGEMENT, engagement_id,
                f"Added co-mentor {name} via the session tools{_by(actor)} — "
                "they have no linked login user, so no record access was granted "
                "(assign one in Mentor Administration).",
            )
            return {
                "status": "ok",
                "warning": (
                    f"Added — but this {abbr()} contact has no linked login user, so the "
                    "engagement will not appear in their engagement list until one "
                    "is assigned in Mentor Administration."
                ),
            }
        eng = await client.get(
            ENGAGEMENT, engagement_id,
            select="assignedUsersIds,engagementStatus,mentorProfileId",
        )
        current = list(eng.get("assignedUsersIds") or [])
        if user_id not in current:
            await client.update(
                ENGAGEMENT, engagement_id, {"assignedUsersIds": current + [user_id]}
            )
        # Backfill the engagement's EXISTING sessions so the co-mentor sees the
        # whole session history, not just sessions created from now on (CSession
        # read=own). A session that could not be stamped is said, below.
        carrying, sessions_total, listed = await _backfill_sessions(
            client, engagement_id, user_id)
        # The defect fix (2026-07-16): the co-mentor must also become an
        # assigned user on the engagement's client records, not just the
        # engagement — otherwise the client's contact/profile/company stay
        # invisible/read-only to them under read-own roles.
        stamped, total = await _stamp_client_records(client, engagement_id, user_id)
    except EspoError as exc:
        log.warning(
            "co-mentor visibility stamp failed (engagement %s, profile %s): %s",
            engagement_id, mentor_profile_id, exc,
        )
        await post_stream_note(
            client, ENGAGEMENT, engagement_id,
            f"Added co-mentor {name} via the session tools{_by(actor)} — but "
            "granting their user access to the engagement failed; they may not "
            "see it in their list.",
        )
        return {
            "status": "ok",
            "warning": (
                "Added — but they could not be given access to the engagement, so "
                "it may not appear in their engagement list. (Their user may be on "
                "a different team, or your role may not allow assigning users.)"
            ),
        }
    await post_stream_note(
        client, ENGAGEMENT, engagement_id,
        f"Added co-mentor {name} via the session tools{_by(actor)} — their user "
        f"was added to the assigned users on the engagement, "
        + (f"{carrying}/{sessions_total} of its session(s)" if listed
           else "none of its sessions (they could not be read)")
        + f", and {stamped}/{total} related client record(s) (contacts / client "
        "profile / company).",
    )
    warning = _missed_sessions_warning(name, carrying, sessions_total, listed, eng)
    return {"status": "ok", **({"warning": warning} if warning else {})}


async def promote_comanager(
    cfg: DomainConfig,
    client: SessionClient,
    parent_id: str,
    mentor_profile_id: str,
    actor: Optional[str] = None,
    admin_factory=None,
) -> dict[str, Any]:
    """Make one of a partner's / funder's additional managers THE manager —
    the CBM Contacts card's "Make primary" (Doug's request 2026-10-12: now
    that a record carries several CBM contacts, which one is primary must be
    settable in one click, as it is for the record's client contacts).

    Three writes, in an order that never strands anyone: the manager link
    (``partnerManager`` / ``cBMSponsorManager``) is written FIRST, as the
    signed-in user — the same write the Details picker makes, so EspoCRM's
    ACL is the gate; then the new manager leaves ``additionalManagers`` (they
    are the manager now, and the card dedupes anyway); then the FORMER
    manager joins ``additionalManagers`` — Doug's ruling 2026-10-12 (option
    1): the swap is non-destructive, so the former manager keeps the record
    in their grid, My Email and Drive grant, and one click on their row undoes
    it. The links go through :func:`_link_or_escalate` (a foreign-record
    denial on the mentor profile is retried as the provisioning admin, the
    co-mentor rule). A failed step 3 is reported as a ``warning``, never a
    failure — the promotion already happened. Engagements are excluded by
    ruling (their mentor is re-assigned in Client Administration).
    """
    if (
        not cfg.supports_comentor
        or cfg.parent_entity == ENGAGEMENT
        or not cfg.parent_manager_link
    ):
        raise SessionError("This record's manager cannot be changed here.")
    attr = f"{cfg.parent_manager_link}Id"
    related = await client.list_related(
        cfg.parent_entity, parent_id, cfg.comanager_link, select="name", max_size=_PAGE,
    )
    match = next((m for m in related.get("list", []) if m.get("id") == mentor_profile_id), None)
    if match is None:
        raise SessionError(
            f"That person isn't an {cfg.comanager_word} on this record — add them first."
        )
    rec = await client.get(cfg.parent_entity, parent_id, select=attr)
    current = rec.get(attr)
    name = match.get("name") or f"{abbr()} contact"
    role = cfg.manager_role_label.lower()
    if current == mentor_profile_id:
        return {"status": "ok", "changed": False, "profileId": mentor_profile_id, "name": name}
    # 1. the manager link, as the user (the Details picker's own write)
    await client.update(cfg.parent_entity, parent_id, {attr: mentor_profile_id})
    # 2. the new manager is no longer an "additional" one
    await _link_or_escalate(
        client, admin_factory, "unrelate", parent_id, cfg.comanager_link,
        mentor_profile_id, entity=cfg.parent_entity,
    )
    # 3. the former manager stays on the record as an additional manager
    former_name = None
    warning = None
    if current:
        former_name = await _profile_display_name(client, current)
        try:
            await _link_or_escalate(
                client, admin_factory, "relate", parent_id, cfg.comanager_link,
                current, entity=cfg.parent_entity,
            )
        except EspoError as exc:
            log.warning(
                "promote: former %s %s could not be kept on %s %s as %s: %s",
                role, current, cfg.parent_entity, parent_id, cfg.comanager_word, exc,
            )
            warning = (
                f"{name} is now the {role}, but {former_name} could not be kept as an "
                f"{cfg.comanager_word} — add them back from the {abbr()} Contacts card if "
                "they should keep this record."
            )
    log.info(
        "%s %s %s %s -> %s", cfg.parent_entity, parent_id, role, current, mentor_profile_id
    )
    kept = (
        f"; {former_name} kept as an {cfg.comanager_word}" if current and not warning
        else (f"; {former_name} could NOT be kept as an {cfg.comanager_word}" if current else "")
    )
    await post_stream_note(
        client, cfg.parent_entity, parent_id,
        f"{name} set as the {role} via the session tools{_by(actor)}{kept}.",
    )
    result: dict[str, Any] = {
        "status": "ok", "changed": True, "profileId": mentor_profile_id, "name": name,
        "formerProfileId": current, "formerName": former_name,
    }
    if warning:
        result["warning"] = warning
    return result


async def remove_comentor(
    client: SessionClient, engagement_id: str, mentor_profile_id: str,
    actor: Optional[str] = None, admin_factory=None, cfg: Optional[DomainConfig] = None,
) -> dict[str, Any]:
    """Detach a co-mentor from an engagement — the reverse of :func:`add_comentor`.
    ``actor`` names the signed-in user in the stream note, like the add.
    Only the ``additionalMentors`` relation: the assigned mentor
    (``CEngagement.mentorProfile``) is managed in Client Administration, not here.

    Also removes their login User from ``assignedUsers`` (undoing the add-time
    visibility stamp) and from the engagement's client records
    (:func:`_stamp_client_records` in reverse) — unless that User also belongs
    to the assigned mentor or to a co-mentor still on the engagement. Best-effort:
    a failure here leaves harmless extra visibility, never a broken remove. A
    stream note on the engagement records what was done.
    """
    if cfg is not None and cfg.parent_entity != ENGAGEMENT:
        await _link_or_escalate(
            client, admin_factory, "unrelate", engagement_id, cfg.comanager_link,
            mentor_profile_id, entity=cfg.parent_entity,
        )
        name = await _profile_display_name(client, mentor_profile_id)
        await post_stream_note(
            client, cfg.parent_entity, engagement_id,
            f"Removed {cfg.comanager_word} {name} via the session tools{_by(actor)}.",
        )
        return {"status": "ok"}
    await _link_or_escalate(
        client, admin_factory, "unrelate", engagement_id, _COMENTOR_LINK, mentor_profile_id
    )
    name = await _profile_display_name(client, mentor_profile_id)
    note = f"Removed co-mentor {name} via the session tools{_by(actor)}."
    try:
        user_id = await _profile_user_id(client, mentor_profile_id)
        if not user_id:
            await post_stream_note(client, ENGAGEMENT, engagement_id, note)
            return {"status": "ok"}
        eng = await client.get(
            ENGAGEMENT, engagement_id, select="mentorProfileId,assignedUsersIds"
        )
        current = list(eng.get("assignedUsersIds") or [])
        if user_id not in current:
            await post_stream_note(client, ENGAGEMENT, engagement_id, note)
            return {"status": "ok"}
        protected: set[str] = set()
        if eng.get("mentorProfileId"):
            assigned = await _profile_user_id(client, eng["mentorProfileId"])
            if assigned:
                protected.add(assigned)
        remaining = await client.list_related(
            ENGAGEMENT, engagement_id, _COMENTOR_LINK,
            select="assignedUserId,assignedUsersIds", max_size=_PAGE,
        )
        for r in remaining.get("list", []):
            uid = assigned_user_id(r)
            if uid:
                protected.add(uid)
        if user_id not in protected:
            await client.update(
                ENGAGEMENT, engagement_id,
                {"assignedUsersIds": [u for u in current if u != user_id]},
            )
            # Un-stamp the engagement's sessions too (the reverse of the
            # add-time backfill) — except sessions the removed co-mentor
            # personally owns (their assignedUser), which stay theirs.
            sessions_data = await client.list_related(
                ENGAGEMENT, engagement_id, _ENGAGEMENT_SESSIONS_LINK,
                select="assignedUserId,assignedUsersIds", max_size=_PAGE,
            )
            for s in sessions_data.get("list", []):
                cur = list(s.get("assignedUsersIds") or [])
                if user_id not in cur or s.get("assignedUserId") == user_id:
                    continue
                try:
                    await client.update(
                        SESSION, s["id"],
                        {"assignedUsersIds": [u for u in cur if u != user_id]},
                    )
                except EspoError as exc:
                    log.warning("co-mentor session un-stamp skipped (session %s): %s",
                                s["id"], exc)
            # Reverse of the add-time client-record stamp (contacts / client
            # profile / company).
            stamped, total = await _stamp_client_records(
                client, engagement_id, user_id, remove=True
            )
            note = (
                f"Removed co-mentor {name} via the session tools{_by(actor)} — "
                f"their user's access was removed from the engagement, its "
                f"sessions, and {stamped}/{total} related client record(s)."
            )
        else:
            note = (
                f"Removed co-mentor {name} via the session tools{_by(actor)} — "
                "assigned-user access kept (their user is shared with the "
                "assigned mentor or another co-mentor)."
            )
    except EspoError as exc:
        log.warning(
            "co-mentor visibility un-stamp failed (engagement %s, profile %s): %s",
            engagement_id, mentor_profile_id, exc,
        )
        note += " (Access cleanup failed — their user may retain visibility.)"
    await post_stream_note(client, ENGAGEMENT, engagement_id, note)
    return {"status": "ok"}


async def mentor_options(client: SessionClient, *, mentoring: bool = False) -> list[dict[str, Any]]:
    """id/name of mentor profiles, for the co-manager picker (every domain).
    ``mentoring`` (the engagement's Add Co-Mentors) leaves members out
    (core/member_kinds, #102); a partner's or funder's managers keep them."""
    data = await client.list(MENTOR_PROFILE, select="name,mentorType", max_size=_PAGE,
                             order_by="name")
    rows = data.get("list", [])
    if mentoring:
        rows = member_kinds.mentoring_only(rows)
    return [{"id": r["id"], "name": r.get("name")} for r in rows]


async def field_options(client: SessionClient) -> dict[str, list[Any]]:
    """Live option lists for the CSession enum/multi-enum/duration fields (CRM =
    truth). Duration options are seconds ints (the CRM's preset choices)."""
    fields = await client.metadata(f"entityDefs.{SESSION}.fields") or {}
    options: dict[str, list[Any]] = {}
    for name in SESSION_OPTION_FIELDS:
        opts = (fields.get(name) or {}).get("options")
        if isinstance(opts, list):
            options[name] = [o for o in opts if o != ""]
    return options


async def field_required(client: SessionClient) -> list[str]:
    """Names of editable ``CSession`` fields the CRM marks **required**.

    Read live from metadata (CRM = truth) so the form requires exactly what the
    CRM does — e.g. ``dateStart`` — instead of hard-coding it and drifting.
    """
    fields = await client.metadata(f"entityDefs.{SESSION}.fields") or {}
    return [
        name
        for name in SESSION_EDIT_NAMES
        if isinstance(fields.get(name), dict) and fields[name].get("required")
    ]


def field_spec() -> list[dict]:
    """The editor field spec served to the frontend."""
    return SESSION_FIELDS


async def field_spec_live(client: SessionClient) -> list[dict]:
    """The editor field spec as the live CRM can honor it.

    The transcript entry is the one feature-gated field (§12.5): serving it
    while the CRM lacks the column would render an editor box whose save the
    CRM must reject, so it appears only once the field really exists.
    """
    if await transcript_field_exists(client):
        return SESSION_FIELDS
    return [f for f in SESSION_FIELDS if f["name"] != TRANSCRIPT_FIELD]


# --- Contributions (the funder ledger — sponsor domain only) -----------------
# Plan: prds/funder-contributions-plan.md. Business rules (Doug, 2026-07-20):
# totals count status=Received ONLY; Cancelled = soft delete (excluded from
# every number, kept visible for audit; Unsuccessful excluded the same way);
# "future" = effective date on/after today; everything is computed on the fly,
# never stored; the period rollup anchors at the LAST received contribution
# and walks BACK in rolling windows so giving gaps show (the
# continuous-contributions principle).

CONTRIBUTION = "CContribution"
_CONTRIB_RECEIVED = "Received"
_CONTRIB_EXCLUDED = ("Cancelled", "Unsuccessful")
_CONTRIB_SCHEDULED = ("Pledged", "Committed")  # Applied deliberately excluded
# Effective date = first set wins (Doug's ruling): drives ordering, the
# future/past split, and every time window.
_CONTRIB_DATE_CHAIN = (
    "receivedDate", "expectedPaymentDate", "commitmentDate", "applicationDate"
)
_CONTRIB_PERIOD_CAP = 12  # rollup windows walked back from the anchor, max


def contribution_effective_date(row: dict[str, Any]) -> Optional[str]:
    """The row's effective date (``YYYY-MM-DD``) per the fallback chain."""
    for attr in _CONTRIB_DATE_CHAIN:
        if row.get(attr):
            return row[attr]
    return None


def _iso_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _add_months(d: date, months: int) -> date:
    """Calendar-month arithmetic (day clamped to the target month's length)."""
    m = d.month - 1 + months
    year, month = d.year + m // 12, m % 12 + 1
    day = min(d.day, [31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
                      31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1])
    return date(year, month, day)


def _months_between(earlier: date, later: date) -> int:
    """Whole calendar months from ``earlier`` to ``later`` (floor, >= 0)."""
    months = (later.year - earlier.year) * 12 + later.month - earlier.month
    if later.day < earlier.day:
        months -= 1
    return max(0, months)


def _amount(row: dict[str, Any]) -> float:
    try:
        return float(row.get("amount") or 0)
    except (TypeError, ValueError):
        return 0.0


def _contribution_row(r: dict[str, Any], today: date) -> dict[str, Any]:
    """A decorated grid row: raw scalars + the derived flags the tab renders."""
    eff = contribution_effective_date(r)
    eff_d = _iso_date(eff)
    status = r.get("status")
    excluded = status in _CONTRIB_EXCLUDED
    row = {k: r.get(k) for k in (
        "id", "name", "contributionType", "status", "amount", "amountCurrency",
        "applicationDate", "commitmentDate", "expectedPaymentDate",
        "receivedDate", "acknowledgmentDate", "acknowledgmentSent",
        "nextGrantDeadline", "giftType", "designation", "createdAt",
    )}
    row["effectiveDate"] = eff
    # Upcoming = scheduled money still in motion, dated today or later.
    row["upcoming"] = bool(
        eff_d and eff_d >= today and not excluded and status != _CONTRIB_RECEIVED
    )
    row["excluded"] = excluded  # soft-deleted / unsuccessful: visible, never counted
    return row


def _period_rollup(
    received: list[tuple[date, float]], anchor: date, earliest: Optional[date], months: int
) -> list[dict[str, Any]]:
    """Rolling windows of ``months`` walking BACK from ``anchor`` (inclusive).

    Every window renders even when empty — a funder who paused shows the gap.
    Windows stop once they cover ``earliest`` (or after one window when there
    is no data), capped at ``_CONTRIB_PERIOD_CAP``.
    """
    windows: list[dict[str, Any]] = []
    end = anchor
    while len(windows) < _CONTRIB_PERIOD_CAP:
        start = _add_months(end, -months) + timedelta(days=1)
        in_window = [amt for (d, amt) in received if start <= d <= end]
        windows.append({
            "start": start.isoformat(),
            "end": end.isoformat(),
            "count": len(in_window),
            "total": round(sum(in_window), 2),
        })
        if earliest is None or start <= earliest:
            break
        end = start - timedelta(days=1)
    return windows


def contribution_summary(rows: list[dict[str, Any]], today: date) -> dict[str, Any]:
    """The dashboard block: four tiles + recency callout + period rollups.

    Pure math over the decorated rows so every business rule lives (and is
    tested) in one place. Received-only totals; Cancelled/Unsuccessful never
    counted; rolling 12-month tile window; rollups anchored at the last
    received contribution (today when none).
    """
    received_amounts: list[float] = []   # every Received row (count/total tiles)
    received: list[tuple[date, float]] = []  # dated Received rows (time math)
    for r in rows:
        if r.get("status") == _CONTRIB_RECEIVED:
            received_amounts.append(_amount(r))
            d = _iso_date(r.get("effectiveDate"))
            if d:  # an undated Received row counts in totals, never in windows
                received.append((d, _amount(r)))
    year_ago = today - timedelta(days=365)
    scheduled = [
        r for r in rows
        if r.get("status") in _CONTRIB_SCHEDULED
        and (_iso_date(r.get("effectiveDate")) or today) >= today
    ]
    dated = sorted((d for d, _ in received))
    anchor = dated[-1] if dated else today
    counted_dates = [
        _iso_date(r.get("effectiveDate")) for r in rows
        if not r.get("excluded") and _iso_date(r.get("effectiveDate"))
    ]
    earliest = min(counted_dates) if counted_dates else None

    last_received = None
    if received:
        d, amt = max(received, key=lambda t: t[0])
        last_received = {
            "date": d.isoformat(), "amount": amt, "monthsAgo": _months_between(d, today),
        }
    next_expected = None
    upcoming = sorted(
        ((_iso_date(r.get("effectiveDate")) or today, _amount(r)) for r in scheduled),
        key=lambda t: t[0],
    )
    if upcoming:
        next_expected = {"date": upcoming[0][0].isoformat(), "amount": upcoming[0][1]}

    currencies = [r.get("amountCurrency") for r in rows if r.get("amountCurrency")]
    return {
        "totalCount": len(received_amounts),
        "totalAmount": round(sum(received_amounts), 2),
        "last12MonthsAmount": round(sum(a for d, a in received if d >= year_ago), 2),
        "scheduledAmount": round(sum(_amount(r) for r in scheduled), 2),
        "scheduledCount": len(scheduled),
        "lastReceived": last_received,
        "nextExpected": next_expected,
        "currency": currencies[0] if currencies else "USD",
        "periods": {
            "half": _period_rollup(received, anchor, earliest, 6),
            "year": _period_rollup(received, anchor, earliest, 12),
        },
    }


async def list_contributions(
    cfg: DomainConfig, client: SessionClient, parent_id: str
) -> dict[str, Any]:
    """All of a funder's contributions + the computed summary block.

    The parent record is read first AS THE USER — that's the ACL gate (a
    forbidden funder never leaks its ledger) and supplies the funder name for
    the editor's default title.
    """
    parent = await client.get(cfg.parent_entity, parent_id, select="name")
    data = await client.list_related(
        cfg.parent_entity, parent_id, cfg.contributions_link,
        select=CONTRIBUTION_LIST_SELECT, max_size=_PAGE,
    )
    today = datetime.now(timezone.utc).date()
    rows = [_contribution_row(r, today) for r in data.get("list", [])]
    rows.sort(key=lambda r: (r.get("effectiveDate") or "", r.get("createdAt") or ""),
              reverse=True)
    return {
        "records": rows,
        "summary": contribution_summary(rows, today),
        "parentName": parent.get("name"),
    }


async def get_contribution(
    cfg: DomainConfig, client: SessionClient, contribution_id: str
) -> dict[str, Any]:
    """One contribution's full editable values, record-scope checked.

    The row must be linked to a parent of THIS domain's type that the user can
    read (the documents-endpoint precedent) — a bare CContribution id never
    resolves outside the funder workspace.
    """
    rec = await client.get(
        CONTRIBUTION, contribution_id,
        select=CONTRIBUTION_LIST_SELECT + ",notes,description," + cfg.contributions_parent_fk,
    )
    parent_id = rec.get(cfg.contributions_parent_fk)
    if not parent_id:
        raise SessionError("That contribution isn't linked to a funder record.")
    await client.get(cfg.parent_entity, parent_id, select="id")  # ACL gate
    today = datetime.now(timezone.utc).date()
    row = _contribution_row(rec, today)
    row["notes"] = rec.get("notes")
    row["description"] = rec.get("description")
    row["parentId"] = parent_id
    return row


def _contribution_payload(changes: dict[str, Any]) -> dict[str, Any]:
    """Whitelisted payload for a contribution write — anything outside
    ``CONTRIBUTION_EDIT_NAMES`` (smuggled links, FK swaps) is dropped."""
    return {k: v for k, v in changes.items() if k in CONTRIBUTION_EDIT_NAMES}


async def contribution_field_options(client: SessionClient) -> dict[str, list[Any]]:
    """Live option lists for the CContribution enum fields (CRM = truth)."""
    fields = await client.metadata(f"entityDefs.{CONTRIBUTION}.fields") or {}
    options: dict[str, list[Any]] = {}
    for name in CONTRIBUTION_ENUM_FIELDS:
        opts = (fields.get(name) or {}).get("options")
        if isinstance(opts, list):
            options[name] = [o for o in opts if o != ""]
    return options


async def contribution_field_required(client: SessionClient) -> list[str]:
    """Editable CContribution fields the CRM marks required (read live)."""
    fields = await client.metadata(f"entityDefs.{CONTRIBUTION}.fields") or {}
    return [
        name for name in sorted(CONTRIBUTION_EDIT_NAMES)
        if isinstance(fields.get(name), dict) and fields[name].get("required")
    ]


async def _sanitize_contribution_enums(
    client: SessionClient, payload: dict[str, Any]
) -> None:
    """Drop enum values the live CContribution no longer accepts, in place
    (the CSession `_sanitize_enum_payload` contract: single enums omitted,
    fails open when options can't be fetched)."""
    enum_keys = [k for k in payload if k in CONTRIBUTION_ENUM_FIELDS]
    if not enum_keys:
        return
    try:
        options = await contribution_field_options(client)
    except Exception as exc:  # noqa: BLE001 — fail open, never block the save
        log.warning("could not fetch CContribution enum options (%s); keeping values", exc)
        return
    for key in enum_keys:
        opts = options.get(key)
        value = payload[key]
        if opts is None or value in (None, ""):
            continue
        if value not in opts:
            log.warning("CContribution.%s: dropping unrecognized value %r", key, value)
            del payload[key]


# The instance's currency; the editor collects a bare number, the app supplies
# the code. CBM operates in USD only.
_CONTRIB_DEFAULT_CURRENCY = "USD"


def _backfill_amount_currency(
    payload: dict[str, Any], existing_currency: Optional[str] = None
) -> None:
    """EspoCRM's currency type validates ``amount`` against ``amountCurrency``
    (``validCurrency``) — a bare amount on a record whose stored currency is
    null is REJECTED. The editor never collects a currency, so any save that
    sets an amount carries one: the record's existing currency, else USD.
    (Found live 2026-07-21: editing an amount onto a contribution created
    without one 400'd; creates passed only via the instance default.)"""
    if payload.get("amount") is not None and not payload.get("amountCurrency"):
        payload["amountCurrency"] = existing_currency or _CONTRIB_DEFAULT_CURRENCY


async def create_contribution(
    cfg: DomainConfig, client: SessionClient, parent_id: str, changes: dict[str, Any]
) -> dict[str, Any]:
    """Create a contribution on a funder record, as the signed-in user.

    The parent read doubles as the ACL gate and supplies the donor-link
    defaults (the funder's company Account + primary Contact) — ``setdefault``,
    so an explicit value in ``changes`` would win if the editor ever collects
    them. Returns the decorated row (the tab refreshes in place).
    """
    select = "name"
    for attr in (cfg.contributions_donor_account_attr, cfg.contributions_donor_contact_attr):
        if attr:
            select += "," + attr
    parent = await client.get(cfg.parent_entity, parent_id, select=select)
    payload = _contribution_payload(changes)
    await _sanitize_contribution_enums(client, payload)
    _backfill_amount_currency(payload)
    payload[cfg.contributions_parent_fk] = parent_id
    if cfg.contributions_donor_account_attr and parent.get(cfg.contributions_donor_account_attr):
        payload.setdefault("donorAccountId", parent[cfg.contributions_donor_account_attr])
    if cfg.contributions_donor_contact_attr and parent.get(cfg.contributions_donor_contact_attr):
        payload.setdefault("donorContactId", parent[cfg.contributions_donor_contact_attr])
    created = await client.create(CONTRIBUTION, payload)
    log.info("contribution created on %s/%s: CContribution/%s",
             cfg.parent_entity, parent_id, created.get("id"))
    return await get_contribution(cfg, client, created["id"])


async def update_contribution(
    cfg: DomainConfig, client: SessionClient, contribution_id: str, changes: dict[str, Any]
) -> dict[str, Any]:
    """Whitelisted, enum-sanitized update. Soft delete = status Cancelled
    through this same path; there is NO hard-delete surface anywhere."""
    current = await get_contribution(cfg, client, contribution_id)  # scope + ACL gate first
    payload = _contribution_payload(changes)
    await _sanitize_contribution_enums(client, payload)
    _backfill_amount_currency(payload, current.get("amountCurrency"))
    if payload:
        await client.update(CONTRIBUTION, contribution_id, payload)
        log.info("contribution %s updated (%s)", contribution_id, ", ".join(sorted(payload)))
    return await get_contribution(cfg, client, contribution_id)


# --- Grants + deliverables (the funder grant book — sponsor domain only) ----
# prds/grant-management-plan.md. Doug's rulings 2026-08-23:
#   * the GRANT is the hub — contributions are its payments, deliverables are
#     its obligations, and the two are SIBLINGS, never a chain;
#   * client attribution lives on the grant (``fundedEngagements``), so a
#     renewal starts clean;
#   * a reporting period's numbers freeze as a JSON snapshot on the report.
#
# Phase 2 (this code) is MANUAL measurement: ``currentValue`` is typed in.
# Phase 3 computes it from ``measureKey``; the progress math below is already
# the one place that decides what a number MEANS, so that change lands here and
# nowhere else.
#
# Everything is feature-detected — the CRM entities may not exist yet, and a
# funder workspace must not break because they don't.

GRANT = "CGrant"
DELIVERABLE = "CGrantDeliverable"

#: Grant statuses that count as live money in hand or in flight.
_GRANT_ACTIVE = ("Awarded", "Active", "Reporting")
#: Statuses excluded from every total (visible, never counted) — the
#: Contributions Cancelled/Unsuccessful precedent.
_GRANT_EXCLUDED = ("Declined", "Cancelled")

_DELIV_MILESTONE = "Milestone"
_DELIV_NARRATIVE = "Narrative"
_DELIV_MET = "Met"
_DELIV_BEHIND = "Behind"
_DELIV_ON_TRACK = "On track"

_GRANT_DEFAULT_CURRENCY = "USD"


async def grants_available(client: SessionClient) -> bool:
    """Whether the live CRM actually has the grant entities.

    The three entities are a pending CRM build, so every grant surface asks
    this first: flag ON + entities missing must read as "not built yet", not as
    an error. Fails CLOSED — an unreadable metadata call means we cannot prove
    the entities exist, and offering the tab on a guess would produce forms
    whose saves the CRM rejects.
    """
    try:
        fields = await client.metadata(f"entityDefs.{GRANT}.fields") or {}
        deliv = await client.metadata(f"entityDefs.{DELIVERABLE}.fields") or {}
    except Exception as exc:  # noqa: BLE001 — never raise out of a feature probe
        log.info("grant entities not detectable (%s); grants stay dark", exc)
        return False
    return bool(fields) and bool(deliv)


async def _present_fields(
    client: SessionClient, entity: str, spec: list[dict]
) -> list[dict]:
    """``spec`` filtered to the fields the live CRM really has.

    The standing convention (CLAUDE.md): a CRM-facing feature feature-detects
    its fields rather than requiring a coordinated deploy. Serving a field the
    CRM lacks renders a box whose save must fail; dropping it also drops it
    from the whitelist, because the whitelist IS this spec.
    """
    fields = await client.metadata(f"entityDefs.{entity}.fields") or {}
    return [f for f in spec if f["name"] in fields]


async def grant_fields(client: SessionClient) -> list[dict]:
    """The grant form layout + whitelist, feature-detected."""
    return await _present_fields(client, GRANT, GRANT_FIELDS)


async def deliverable_fields(client: SessionClient) -> list[dict]:
    """The deliverable form layout + whitelist, feature-detected."""
    return await _present_fields(client, DELIVERABLE, DELIVERABLE_FIELDS)


def _num(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def deliverable_progress(row: dict[str, Any], today: date) -> dict[str, Any]:
    """How far along one deliverable is — the single place that decides.

    Returns ``percent`` (None when the type has no number: a Narrative answer
    is not a quantity) and ``derivedStatus``, which is only ever a value from
    the CRM's own status vocabulary. A stored ``deliverableStatus`` always
    wins: staff overriding the arithmetic is the point of a manual phase.
    """
    dtype = row.get("deliverableType")
    target, current = _num(row.get("targetValue")), _num(row.get("currentValue"))
    if dtype == _DELIV_NARRATIVE:
        percent = None
    elif dtype == _DELIV_MILESTONE:
        percent = 100.0 if current else 0.0
    elif target > 0:
        percent = max(0.0, min(100.0, current / target * 100.0))
    else:
        percent = None  # no target set yet — a bar would be a lie

    derived = None
    if percent is not None:
        if percent >= 100.0:
            derived = _DELIV_MET
        else:
            due = _iso_date(row.get("dueBy"))
            derived = _DELIV_BEHIND if (due and due < today) else _DELIV_ON_TRACK
    return {
        "percent": None if percent is None else round(percent, 1),
        "derivedStatus": derived,
        "status": row.get("deliverableStatus") or derived,
        "met": (row.get("deliverableStatus") or derived) == _DELIV_MET,
    }


def _deliverable_row(r: dict[str, Any], today: date) -> dict[str, Any]:
    """A decorated deliverable: raw scalars + the derived progress block."""
    row = {k: r.get(k) for k in (
        "id", "name", "deliverableType", "targetValue", "unit", "ratingScaleMax",
        "currentValue", "currentNote", "dueBy", "deliverableStatus",
        "measurementSource", "measureKey", "measurementNotes", "sortOrder", "createdAt",
    )}
    row["grantId"] = r.get("grantId")
    row.update(deliverable_progress(row, today))
    return row


def _grant_row(r: dict[str, Any], today: date) -> dict[str, Any]:
    """A decorated grant row for the grid (deliverable rollups added later)."""
    status = r.get("grantStatus")
    row = {k: r.get(k) for k in (
        "id", "name", "awardNumber", "grantStatus", "awardAmount", "awardAmountCurrency",
        "programArea", "periodStart", "periodEnd", "reportingFrequency",
        "firstReportDue", "nextReportDue", "renewalDeadline", "createdAt",
    )}
    row["excluded"] = status in _GRANT_EXCLUDED
    row["active"] = status in _GRANT_ACTIVE
    # What the "next report due" column shows: the maintained date if there is
    # one, else the first one — until the report engine (phase 5) maintains it.
    row["reportDue"] = r.get("nextReportDue") or r.get("firstReportDue")
    due = _iso_date(row["reportDue"])
    row["reportOverdue"] = bool(due and due < today and not row["excluded"])
    end = _iso_date(r.get("periodEnd"))
    row["periodEnded"] = bool(end and end < today)
    row["deliverableCount"] = 0
    row["deliverablesMet"] = 0
    return row


def grant_summary(rows: list[dict[str, Any]], today: date) -> dict[str, Any]:
    """The tab's four tiles. Pure math over decorated rows, so the rules are
    tested in one place: Declined/Cancelled grants never count toward anything,
    and the award total is the money CBM is actually committed to delivering
    against (Awarded / Active / Reporting)."""
    live = [r for r in rows if r.get("active")]
    counted = [r for r in rows if not r.get("excluded")]
    awarded = round(sum(_num(r.get("awardAmount")) for r in live), 2)
    total_deliv = sum(r.get("deliverableCount") or 0 for r in counted)
    met_deliv = sum(r.get("deliverablesMet") or 0 for r in counted)
    upcoming = sorted(
        d for d in (_iso_date(r.get("reportDue")) for r in counted) if d and d >= today
    )
    overdue = [r for r in counted if r.get("reportOverdue")]
    currencies = [r.get("awardAmountCurrency") for r in rows if r.get("awardAmountCurrency")]
    return {
        "totalCount": len(rows),
        "activeCount": len(live),
        "awardedAmount": awarded,
        "deliverablesTotal": total_deliv,
        "deliverablesMet": met_deliv,
        "nextReportDue": upcoming[0].isoformat() if upcoming else None,
        "overdueReports": len(overdue),
        "currency": currencies[0] if currencies else _GRANT_DEFAULT_CURRENCY,
    }


async def _attach_deliverable_rollups(
    client: SessionClient, rows: list[dict[str, Any]], today: date
) -> None:
    """Fill each grant row's deliverable count / met count, in ONE list call.

    A per-grant read would be N+1; the ``in`` filter keeps it to one request.
    Best-effort: a funder whose role cannot read deliverables still gets their
    grants, with the rollup columns simply reading zero.
    """
    ids = [r["id"] for r in rows if r.get("id")]
    if not ids:
        return
    try:
        data = await client.list(
            DELIVERABLE,
            select=DELIVERABLE_LIST_SELECT + ",grantId",
            where=[{"type": "in", "attribute": "grantId", "value": ids}],
            max_size=_PAGE,
        )
    except Exception as exc:  # noqa: BLE001 — decoration, never breaks the grid
        log.warning("could not read deliverables for the grants grid: %s", exc)
        return
    by_grant: dict[str, list[dict[str, Any]]] = {}
    for raw in data.get("list", []):
        row = _deliverable_row(raw, today)
        if row.get("grantId"):
            by_grant.setdefault(row["grantId"], []).append(row)
    for r in rows:
        mine = by_grant.get(r["id"], [])
        r["deliverableCount"] = len(mine)
        r["deliverablesMet"] = sum(1 for d in mine if d.get("met"))


async def list_grants(
    cfg: DomainConfig, client: SessionClient, parent_id: str
) -> dict[str, Any]:
    """A funder's grants + the computed summary block.

    The parent read is the ACL gate (a forbidden funder never leaks its grant
    book) and supplies the funder name for the editor's default title — the
    contributions-endpoint contract exactly.
    """
    parent = await client.get(cfg.parent_entity, parent_id, select="name")
    if not await grants_available(client):
        return {
            "records": [], "summary": None, "parentName": parent.get("name"),
            "available": False,
        }
    data = await client.list_related(
        cfg.parent_entity, parent_id, cfg.grants_link,
        select=GRANT_LIST_SELECT, max_size=_PAGE,
    )
    today = datetime.now(timezone.utc).date()
    rows = [_grant_row(r, today) for r in data.get("list", [])]
    await _attach_deliverable_rollups(client, rows, today)
    rows.sort(key=lambda r: (r.get("periodStart") or "", r.get("createdAt") or ""), reverse=True)
    return {
        "records": rows,
        "summary": grant_summary(rows, today),
        "parentName": parent.get("name"),
        "available": True,
    }


async def get_grant(
    cfg: DomainConfig, client: SessionClient, grant_id: str
) -> dict[str, Any]:
    """One grant's full editable values + its deliverables, record-scope checked.

    The grant must belong to a funder of THIS domain that the user can read (the
    contributions/documents precedent) — a bare CGrant id never resolves from
    outside the funder workspace.
    """
    rec = await client.get(
        GRANT, grant_id,
        select=GRANT_LIST_SELECT + ",notes,description," + cfg.grants_parent_fk,
    )
    parent_id = rec.get(cfg.grants_parent_fk)
    if not parent_id:
        raise SessionError("That grant isn't linked to a funder record.")
    await client.get(cfg.parent_entity, parent_id, select="id")  # ACL gate
    today = datetime.now(timezone.utc).date()
    row = _grant_row(rec, today)
    row["notes"] = rec.get("notes")
    row["description"] = rec.get("description")
    row["parentId"] = parent_id
    row["deliverables"] = await list_deliverables(client, grant_id, today=today)
    row["deliverableCount"] = len(row["deliverables"])
    row["deliverablesMet"] = sum(1 for d in row["deliverables"] if d.get("met"))
    return row


async def list_deliverables(
    client: SessionClient, grant_id: str, *, today: Optional[date] = None
) -> list[dict[str, Any]]:
    """A grant's deliverables, in the funder's own order (``sortOrder``, then
    creation). Best-effort: a role that cannot read them shows a grant with no
    deliverables rather than a broken record."""
    today = today or datetime.now(timezone.utc).date()
    try:
        data = await client.list_related(
            GRANT, grant_id, "deliverables",
            select=DELIVERABLE_LIST_SELECT, max_size=_PAGE,
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("could not read deliverables for grant %s: %s", grant_id, exc)
        return []
    rows = [_deliverable_row(r, today) for r in data.get("list", [])]
    rows.sort(key=lambda r: (
        _num(r.get("sortOrder")) if r.get("sortOrder") is not None else 1e9,
        r.get("createdAt") or "",
    ))
    return rows


async def _entity_enum_options(
    client: SessionClient, entity: str, names: list[str]
) -> dict[str, list[Any]]:
    """Live option lists for an entity's enum fields (CRM = truth)."""
    fields = await client.metadata(f"entityDefs.{entity}.fields") or {}
    options: dict[str, list[Any]] = {}
    for name in names:
        opts = (fields.get(name) or {}).get("options")
        if isinstance(opts, list):
            options[name] = [o for o in opts if o != ""]
    return options


async def _entity_required(
    client: SessionClient, entity: str, names: set[str]
) -> list[str]:
    """Editable fields the CRM marks required (read live, never hard-coded)."""
    fields = await client.metadata(f"entityDefs.{entity}.fields") or {}
    return [
        name for name in sorted(names)
        if isinstance(fields.get(name), dict) and fields[name].get("required")
    ]


async def grant_field_options(client: SessionClient) -> dict[str, list[Any]]:
    return await _entity_enum_options(client, GRANT, GRANT_ENUM_FIELDS)


async def grant_field_required(client: SessionClient) -> list[str]:
    return await _entity_required(client, GRANT, GRANT_EDIT_NAMES)


async def deliverable_field_options(client: SessionClient) -> dict[str, list[Any]]:
    return await _entity_enum_options(client, DELIVERABLE, DELIVERABLE_ENUM_FIELDS)


async def deliverable_field_required(client: SessionClient) -> list[str]:
    return await _entity_required(client, DELIVERABLE, DELIVERABLE_EDIT_NAMES)


async def _sanitize_entity_enums(
    client: SessionClient, entity: str, enum_names: list[str], payload: dict[str, Any]
) -> None:
    """Drop enum values the live entity no longer accepts, in place.

    The `_sanitize_enum_payload` contract: single enums are OMITTED rather than
    blanked, and it FAILS OPEN — an options read that breaks must never block a
    staff member's save.
    """
    keys = [k for k in payload if k in enum_names]
    if not keys:
        return
    try:
        options = await _entity_enum_options(client, entity, enum_names)
    except Exception as exc:  # noqa: BLE001 — fail open
        log.warning("could not fetch %s enum options (%s); keeping values", entity, exc)
        return
    for key in keys:
        opts, value = options.get(key), payload[key]
        if opts is None or value in (None, ""):
            continue
        if value not in opts:
            log.warning("%s.%s: dropping unrecognized value %r", entity, key, value)
            del payload[key]


def _backfill_award_currency(
    payload: dict[str, Any], existing_currency: Optional[str] = None
) -> None:
    """EspoCRM validates a currency amount against its ``*Currency`` companion,
    so a bare ``awardAmount`` on a record whose stored currency is null is
    REJECTED outright. The editor never collects a currency (CBM is USD only),
    so any save that sets an amount carries one. This exact defect cost the
    contributions ledger a live 400 in v0.123.2 — do not remove it."""
    if payload.get("awardAmount") is not None and not payload.get("awardAmountCurrency"):
        payload["awardAmountCurrency"] = existing_currency or _GRANT_DEFAULT_CURRENCY


def _seed_next_report_due(payload: dict[str, Any], current: Optional[dict] = None) -> None:
    """Until the report engine (phase 5) maintains ``nextReportDue``, seed it
    from ``firstReportDue`` so the tile and the overdue flag have something
    truthful to read. Never overwrites a value that is already set — a date
    someone typed always wins over one we inferred."""
    first = payload.get("firstReportDue")
    if not first:
        return
    already = payload.get("nextReportDue") or (current or {}).get("nextReportDue")
    if not already:
        payload["nextReportDue"] = first


async def create_grant(
    cfg: DomainConfig, client: SessionClient, parent_id: str, changes: dict[str, Any]
) -> dict[str, Any]:
    """Create a grant on a funder record, as the signed-in user."""
    if not await grants_available(client):
        raise SessionError("Grants aren't built in this CRM yet.")
    await client.get(cfg.parent_entity, parent_id, select="id")  # ACL gate
    spec = await grant_fields(client)
    payload = _whitelist(changes, {f["name"] for f in spec} | {"awardAmountCurrency"})
    await _sanitize_entity_enums(client, GRANT, GRANT_ENUM_FIELDS, payload)
    _backfill_award_currency(payload)
    _seed_next_report_due(payload)
    payload[cfg.grants_parent_fk] = parent_id
    created = await client.create(GRANT, payload)
    log.info("grant created on %s/%s: CGrant/%s",
             cfg.parent_entity, parent_id, created.get("id"))
    return await get_grant(cfg, client, created["id"])


async def update_grant(
    cfg: DomainConfig, client: SessionClient, grant_id: str, changes: dict[str, Any]
) -> dict[str, Any]:
    """Whitelisted, enum-sanitized grant update. There is NO delete surface —
    a grant that falls through is Declined or Cancelled, the Contributions
    soft-delete ruling applied to the award."""
    current = await get_grant(cfg, client, grant_id)  # scope + ACL gate first
    spec = await grant_fields(client)
    payload = _whitelist(changes, {f["name"] for f in spec} | {"awardAmountCurrency"})
    await _sanitize_entity_enums(client, GRANT, GRANT_ENUM_FIELDS, payload)
    _backfill_award_currency(payload, current.get("awardAmountCurrency"))
    _seed_next_report_due(payload, current)
    if payload:
        await client.update(GRANT, grant_id, payload)
        log.info("grant %s updated (%s)", grant_id, ", ".join(sorted(payload)))
    return await get_grant(cfg, client, grant_id)


async def _grant_scope_gate(
    cfg: DomainConfig, client: SessionClient, grant_id: str
) -> str:
    """Confirm a grant belongs to a funder this user can read; return its id."""
    await get_grant(cfg, client, grant_id)
    return grant_id


async def create_deliverable(
    cfg: DomainConfig, client: SessionClient, grant_id: str, changes: dict[str, Any]
) -> dict[str, Any]:
    """Add a deliverable to a grant, as the signed-in user."""
    if not await grants_available(client):
        raise SessionError("Grants aren't built in this CRM yet.")
    await _grant_scope_gate(cfg, client, grant_id)
    spec = await deliverable_fields(client)
    payload = _whitelist(changes, {f["name"] for f in spec})
    await _sanitize_entity_enums(client, DELIVERABLE, DELIVERABLE_ENUM_FIELDS, payload)
    payload["grantId"] = grant_id
    created = await client.create(DELIVERABLE, payload)
    log.info("deliverable created on CGrant/%s: %s/%s", grant_id, DELIVERABLE, created.get("id"))
    return await get_deliverable(cfg, client, created["id"])


async def get_deliverable(
    cfg: DomainConfig, client: SessionClient, deliverable_id: str
) -> dict[str, Any]:
    """One deliverable, record-scope checked through its grant's funder."""
    rec = await client.get(
        DELIVERABLE, deliverable_id, select=DELIVERABLE_LIST_SELECT + ",grantId",
    )
    grant_id = rec.get("grantId")
    if not grant_id:
        raise SessionError("That deliverable isn't linked to a grant.")
    await _grant_scope_gate(cfg, client, grant_id)
    return _deliverable_row(rec, datetime.now(timezone.utc).date())


async def update_deliverable(
    cfg: DomainConfig, client: SessionClient, deliverable_id: str, changes: dict[str, Any]
) -> dict[str, Any]:
    """Whitelisted, enum-sanitized deliverable update. No delete surface."""
    await get_deliverable(cfg, client, deliverable_id)  # scope + ACL gate first
    spec = await deliverable_fields(client)
    payload = _whitelist(changes, {f["name"] for f in spec})
    await _sanitize_entity_enums(client, DELIVERABLE, DELIVERABLE_ENUM_FIELDS, payload)
    if payload:
        await client.update(DELIVERABLE, deliverable_id, payload)
        log.info("deliverable %s updated (%s)", deliverable_id, ", ".join(sorted(payload)))
    return await get_deliverable(cfg, client, deliverable_id)


def _whitelist(changes: dict[str, Any], allowed: set[str]) -> dict[str, Any]:
    """Keep only allowed keys — smuggled links and FK swaps are dropped."""
    return {k: v for k, v in changes.items() if k in allowed}


# --- Quick add: create a new partner / funder -------------------------------
# One screen runs the same three-record sequence the public intake forms do
# (Account → Contact → profile, then relate the contact), as the signed-in user
# so their EspoCRM ACL is the boundary and they are recorded as the creator.
#
# Deduping follows the intake policy exactly: a same-named Account and a
# same-email Contact are REUSED, never duplicated, and an existing record is
# only null-filled — never overwritten with what was typed here.


def manager_fk(cfg: DomainConfig) -> Optional[str]:
    """The FK attr naming this domain's assigned manager's ``CMentorProfile``
    (``partnerManagerId`` / ``cBMSponsorManagerId``), or None."""
    return f"{cfg.parent_manager_link}Id" if cfg.parent_manager_link else None


def create_field_spec(cfg: DomainConfig) -> list[dict[str, Any]]:
    """The Add form's fields: company, primary contact, then the domain's own
    profile fields with the manager picker appended.

    ONE spec, exactly like SESSION_FIELDS/CONTRIBUTION_FIELDS: the frontend
    lays the form out from it and the server writes nothing that isn't in it.
    """
    spec = cfg.create_spec
    if not spec:
        return []
    fields: list[dict[str, Any]] = [
        dict(f, group="Company") for f in CREATE_COMPANY_FIELDS
    ]
    fields += [dict(f, group="Primary contact") for f in CREATE_CONTACT_FIELDS]
    # Long-form fields (notes) go LAST, after the manager picker: a full-height
    # rich-text editor between them pushes the picker and the Create button off
    # the bottom of the modal, which is the opposite of quick entry.
    scalars = [f for f in spec.profile_fields if f["type"] not in ("wysiwyg", "text")]
    longform = [f for f in spec.profile_fields if f["type"] in ("wysiwyg", "text")]
    fields += [dict(f, group=spec.group_label) for f in scalars]
    if manager_fk(cfg):
        fields.append({
            "name": CREATE_MANAGER_FIELD, "label": spec.manager_label,
            "type": "managerselect", "section": "profile", "group": spec.group_label,
            "row": "class",  # shares the line with status / type
        })
    fields += [dict(f, group=spec.group_label) for f in longform]
    return fields


async def create_field_options(cfg: DomainConfig, client: SessionClient) -> dict[str, list[str]]:
    """Live option lists for the Add form's profile enums (CRM = truth), so a
    CRM enum change shows up here without a deploy."""
    names = [
        f["name"] for f in create_field_spec(cfg)
        if f["type"] in ("enum", "multiEnum") and f["section"] == "profile"
    ]
    if not names:
        return {}
    fields = await client.metadata(f"entityDefs.{cfg.parent_entity}.fields") or {}
    options: dict[str, list[str]] = {}
    for name in names:
        opts = (fields.get(name) or {}).get("options")
        if isinstance(opts, list):
            options[name] = [o for o in opts if o != ""]
    return options


async def manager_options(
    cfg: DomainConfig, client: SessionClient, user_id: str
) -> dict[str, Any]:
    """The manager picker: every ``CMentorProfile`` the caller can read, plus
    the id of their own (the default selection).

    Best-effort — a role that can't list CMentorProfile (the sponsor team's may
    not) gets an empty list and a blank picker, never a failed form. The
    manager is optional on the create, so that degrades to "assign it later on
    the Details tab" rather than blocking.
    """
    if not manager_fk(cfg):
        return {"managers": [], "defaultManagerId": None}
    try:
        data = await client.list(
            MENTOR_PROFILE,
            select="name,assignedUserId,assignedUsersIds",
            order_by="name", order="asc", max_size=_PAGE,
        )
    except EspoError as exc:
        log.warning("manager options unavailable (%s): %s", cfg.slug, exc)
        return {"managers": [], "defaultManagerId": None}
    rows = data.get("list", [])
    mine = next((r["id"] for r in rows if is_assigned_to(r, user_id)), None)
    return {
        "managers": [{"id": r["id"], "name": r.get("name") or r["id"]} for r in rows],
        "defaultManagerId": mine,
    }


def _owner_stamps(user_id: str, team_ids: Optional[list[str]]) -> dict[str, Any]:
    """The ownership a quick-added record carries: the creator as assigned user
    (both spellings, the new-session precedent) and the domain's team."""
    stamps: dict[str, Any] = {}
    if user_id:
        stamps["assignedUserId"] = user_id
        stamps["assignedUsersIds"] = [user_id]
    if team_ids:
        stamps["teamsIds"] = list(team_ids)
    return stamps


async def _merge_owner_stamps(
    api_client: Any, entity: str, record: dict[str, Any],
    user_id: str, team_ids: Optional[list[str]],
) -> bool:
    """Give a REUSED record the creator and the domain team it lacks, under the
    org-wide key: merge-only (nothing is ever removed) and best-effort (a
    refusal is logged, never fatal). Why: a role that reads at *team* cannot
    see — or link to — a record that belongs to nobody, and a quick-add that
    matches such a record would otherwise fail on the very next write (the
    contact's company link 403'd ``cannotRelateForbidden`` on crm-test,
    2026-10-09, after the company had been matched under the org key).
    ``record`` must have been read with ``teamsIds,assignedUsersIds``; a
    missing key reads as empty."""
    users = list(record.get("assignedUsersIds") or [])
    teams = list(record.get("teamsIds") or [])
    payload: dict[str, Any] = {}
    if user_id and user_id not in users:
        payload["assignedUsersIds"] = users + [user_id]
    for tid in team_ids or []:
        if tid not in teams:
            teams.append(tid)
            payload["teamsIds"] = teams
    if not payload:
        return False
    try:
        await api_client.update(entity, record["id"], payload)
        return True
    except EspoError as exc:
        log.warning("could not stamp %s/%s with its owner/team (%s)", entity, record["id"], exc)
        return False


#: What a quick-add company match must read: the website/type keys plus the
#: ownership the merge needs.
_COMPANY_MATCH_SELECT = COMPANY_SELECT + ",teamsIds,assignedUsersIds"

#: The quick-add's chosen-company field (v0.254.0): the picker posts the
#: Account id under this key, beside (or instead of) the typed ``company``
#: name. Not a spec field — it is never laid out or written as one.
CREATE_COMPANY_ID_FIELD = "companyId"


_COMPANY_OPTIONS_MAX = 1000


async def quick_add_company_options(api_client: Any) -> list[dict[str, Any]]:
    """Every company, for the quick-add's Company picker (v0.254.0, Doug's
    request 2026-10-12: "a way to select a company instead of hoping to match
    the company name / website").

    Read under the **intake API client**, like the match itself
    (:func:`_find_or_create_company`): a staff gate role may read Account at
    *team* and would see only the companies its team already owns — exactly
    the ones it does NOT need a picker for. Pages at 200 (an oversized page
    is a 403, not a truncation — [[espo-list-maxsize-limit]]) up to a
    CBM-scale cap. Name and website only; the website is what the picker
    shows beside a name so two same-named companies can be told apart.
    """
    out: list[dict[str, Any]] = []
    offset = 0
    while offset < _COMPANY_OPTIONS_MAX:
        data = await api_client.list(
            ACCOUNT, select="name,website", max_size=_PAGE, offset=offset, order_by="name",
        )
        rows = data.get("list", [])
        out.extend(
            {"id": a["id"], "name": a.get("name") or "", "website": a.get("website") or ""}
            for a in rows
        )
        if len(rows) < _PAGE:
            break
        offset += _PAGE
    return out


async def _use_chosen_company(
    cfg: DomainConfig, api_client: Any, account_id: str, website: str,
    *, user_id: str = "", team_ids: Optional[list[str]] = None,
) -> str:
    """The quick-add's "I picked this company" path (v0.254.0): no name match
    and no website check — the person chose the record, so the choice IS the
    answer. Same follow-through as a name match: the website null-fills,
    the domain's type merges in, the owner stamps merge. An id the CRM does
    not have (a stale list, a deleted company) is a readable refusal, never
    a create under the typed name."""
    try:
        existing = await api_client.get(ACCOUNT, account_id, select=_COMPANY_MATCH_SELECT + ",name")
    except EspoError as exc:
        if is_not_found(exc):
            raise SessionError(
                "That company is no longer in the CRM — pick again, or choose "
                "\"+ New company\" to create it."
            ) from None
        raise
    await fill_company_website(api_client, existing, website)
    if cfg.create_spec:
        await merge_company_type(api_client, existing, cfg.create_spec.company_type)
    await _merge_owner_stamps(api_client, ACCOUNT, existing, user_id, team_ids)
    return existing["id"]


#: The other door on the same company: a partner made from a funder's
#: company inherits the funder's primary contact, and the reverse.
_SIBLING_SLUG = {"partnersessions": "sponsorsessions", "sponsorsessions": "partnersessions"}


async def _inherit_primary_contact(
    cfg: DomainConfig, api_client: Any, account_id: str,
    *, user_id: str = "", team_ids: Optional[list[str]] = None,
) -> tuple[Optional[str], Optional[str]]:
    """The primary contact of the chosen company's OTHER-door record, for a
    quick-add that named no contact (Doug's request 2026-10-14: a partner
    made from a funder's company takes the funder's primary contact, and a
    funder made from a partner's company takes the partner's). Returns
    ``(contact id, the other door's record label)`` or ``(None, None)``.

    Read under the intake API client: a Sponsor Manager cannot read partner
    records (nor the reverse), so the lookup would otherwise see nothing.
    Several other-door records on one company (allowed since 2026-08-14):
    the newest one that HAS a primary contact wins. The contact then gains
    the creator and this door's team (:func:`_merge_owner_stamps`, merge-only,
    best-effort) so a team-read role can see the contact it just inherited.
    Best-effort throughout — a failed lookup means no contact, exactly as
    if the block had been left empty.
    """
    from .config import DOMAINS
    other = DOMAINS.get(_SIBLING_SLUG.get(cfg.slug, ""))
    if other is None:
        return None, None
    fk, attr = company_id_attr(other), other.primary_contact_id_attr
    if not fk or not attr:
        return None, None
    try:
        data = await api_client.list(
            other.parent_entity,
            where=[{"type": "equals", "attribute": fk, "value": account_id}],
            select=f"name,{attr}", max_size=_PAGE, order_by="createdAt", order="desc",
        )
    except EspoError as exc:
        log.warning("inherit-contact: %s lookup for Account/%s failed: %s",
                    other.parent_entity, account_id, exc)
        return None, None
    for row in data.get("list", []):
        contact_id = row.get(attr)
        if not contact_id:
            continue
        try:
            contact = await api_client.get(
                CONTACT, contact_id, select="name,teamsIds,assignedUsersIds"
            )
            await _merge_owner_stamps(api_client, CONTACT, contact, user_id, team_ids)
        except EspoError as exc:
            log.warning("inherit-contact: Contact/%s unreadable or unstampable: %s",
                        contact_id, exc)
        return contact_id, other.parent_label
    return None, None


async def _find_or_create_company(
    cfg: DomainConfig, client: SessionClient, api_client: Any,
    name: str, website: str, *, user_id: str = "", team_ids: Optional[list[str]] = None,
) -> tuple[str, bool]:
    """An Account id for ``name`` — reuse a same-named one, else create it.

    Returns ``(id, created)``. **Every step runs through the intake API
    client** (v0.249.1): its role reads Account at *all* and holds Account
    create and edit, where a staff gate role may read at *team* and hold
    neither. The match used to run as the user, and a team-read user could
    not see the unowned Account the previous attempt had created — so every
    retry made another same-named company (three on crm-test, 2026-10-09),
    exactly what the website rule below exists to prevent. The CREATE was
    always the API client's (the ``comms_service.resolve_company`` precedent).

    **The company is owned by its creator and the domain team**, new or
    reused (:func:`_owner_stamps` / :func:`_merge_owner_stamps`): the
    contact's ``accountId`` link needs the user to READ the company, and a
    team-read role cannot read one that belongs to nobody.

    On a REUSED Account the domain's company type is merged into
    ``cCompanyType`` when missing — ``core.crm_upsert.merge_company_type``,
    the same rule the four public forms apply, so a company gains a role
    whichever door it comes through. Merge-only and best-effort: an existing
    type is never removed and a failed merge never fails the create.

    **A website, when given, has to agree with the match** (Doug's ruling
    2026-10-07). Two businesses can share a name; a same-named Account whose
    stored website is a *different* address is a different company, and
    reusing it would merge two organisations into one record. The save is
    refused with a message naming the existing company and its website, and
    the user qualifies the name (or clears the website if it really is the same
    company) — never a second same-named Account, because every name-based
    match in the CRM would be ambiguous from then on. A same-named Account
    with NO website stored still matches and gains the website by null-fill;
    no website entered means the name match as before. Addresses are
    compared through :func:`core.crm_upsert.website_key`, so scheme, ``www.``,
    case and a trailing slash never count as a difference.
    """
    spec = cfg.create_spec
    existing = await api_client.find_one(ACCOUNT, "name", name, select=_COMPANY_MATCH_SELECT)
    if existing:
        stored = conflicting_website(existing, website)
        if stored:
            raise SessionError(
                f"A company named {name} already exists with the website {stored}. "
                f"If this is a different company, add something to the name that "
                f"tells them apart (for example a city). If it is the same company, "
                f"clear the website and save again."
            )
        await fill_company_website(api_client, existing, website)
        if spec:
            await merge_company_type(api_client, existing, spec.company_type)
        await _merge_owner_stamps(api_client, ACCOUNT, existing, user_id, team_ids)
        return existing["id"], False
    payload: dict[str, Any] = {"name": name}
    if spec:
        payload["cCompanyType"] = [spec.company_type]
    if website:
        payload["website"] = website
    payload.update(_owner_stamps(user_id, team_ids))
    created = await api_client.create(ACCOUNT, payload)
    return created["id"], True


#: The contact fields a quick-add may null-fill on a reused contact — never
#: the match key, the company FK, the discriminator or the owner stamps.
_CONTACT_FILL_KEYS = ("firstName", "lastName", "phoneNumber", "title")


async def _create_quick_contact(
    cfg: DomainConfig, client: SessionClient, api_client: Any,
    values: dict[str, Any], account_id: str,
    *, user_id: str = "", team_ids: Optional[list[str]] = None,
) -> tuple[Optional[str], bool]:
    """Find-or-create the primary contact from the form's contact block.

    Returns ``(id, created)``, or ``(None, False)`` when the block was left
    empty (a contact is optional). A same-email Contact is reused and only
    null-filled — the ``find_create_or_fill`` policy the intake forms use, so
    entering a partner whose contact CBM already knows never duplicates them or
    overwrites curated data.

    A NEW contact is owner-stamped like the profile: the creator as assigned
    user (both spellings, the new-session precedent) and the domain's team.
    EspoCRM refuses an unowned create outright for a role whose Assignment
    Permission is *not-set* ("Assignment failure: assigned user or team not
    allowed" — found live 2026-10-09, the Sponsor Manager Role on crm-test and
    production), and a role that reads Contact at *team* could never see an
    unowned contact it had just made. Doug's ruling 2026-10-09: the app owns
    the contact it creates, on both doors, rather than loosening the role.

    The email MATCH runs under the intake API client (v0.249.1) so a contact
    the CRM already knows is found whatever the user's read scope — a
    team-read user matching as themself would create a duplicate instead
    (the company's lesson). A REUSED contact gains the creator and the team
    it lacks (:func:`_merge_owner_stamps`, org key, merge-only, best-effort),
    so the user can see and null-fill it; the null-fill itself still runs
    **as the user**, and the CREATE runs as the user, so the CRM records
    them as creator.
    """
    first = (values.get("firstName") or "").strip()
    last = (values.get("lastName") or "").strip()
    email = (values.get("emailAddress") or "").strip()
    phone = (values.get("phoneNumber") or "").strip()
    title = (values.get("title") or "").strip()
    if not any((first, last, email, phone, title)):
        return None, False
    if not (first or last):
        raise SessionError(
            "A first or last name is required for the primary contact "
            "(or clear the contact fields to add the company on its own)."
        )
    payload: dict[str, Any] = {"firstName": first, "lastName": last, "accountId": account_id}
    if cfg.create_spec:
        payload["cContactType"] = [cfg.create_spec.contact_type]
    if email:
        payload["emailAddress"] = email
    if title:
        payload["title"] = title
    normalized = e164_or_none(phone)  # an implausible number is dropped, never fatal
    if normalized:
        payload["phoneNumber"] = normalized
    payload.update(_owner_stamps(user_id, team_ids))
    if not email:
        # No natural key to match on — create outright.
        created = await create_dropping_invalid(client, CONTACT, payload)
        return created["id"], True
    # The shared lookup (#136, CD4): a person known by a second or an ended
    # address is found, never made twice. Off, it is the read made before.
    from core import contact_details

    existing = await contact_details.find_person(
        api_client, email=email,
        select="id," + ",".join(_CONTACT_FILL_KEYS) + ",teamsIds,assignedUsersIds",
    )
    if existing is None:
        created = await create_dropping_invalid(client, CONTACT, payload)
        return created["id"], True
    await _merge_owner_stamps(api_client, CONTACT, existing, user_id, team_ids)
    # Null-fill only — never the match key, the company FK, the discriminator
    # or the stamps — as the user, the ``find_create_or_fill`` policy.
    fill = {
        k: payload[k] for k in _CONTACT_FILL_KEYS
        if k in payload and not _is_empty(payload[k]) and _is_empty(existing.get(k))
    }
    if fill:
        await client.update(CONTACT, existing["id"], fill)
    return existing["id"], False


async def _quick_add_team_ids(cfg: DomainConfig, client: Any) -> list[str]:
    """Team ids to stamp on the new records so team-scoped roles can see them.
    Best-effort — an unresolvable team logs and returns [] rather than
    blocking the create (the intake orchestrators' rule). Pass the **intake
    API client** (v0.249.1): its role reads Team; the Sponsor Manager Role
    does not, so looked up as the user the team silently never resolved and
    nothing the funder manager created carried it (crm-test, 2026-10-09)."""
    spec = cfg.create_spec
    if not spec:
        return []
    name = (getattr(get_settings(), spec.team_name_attr, "") or "").strip()
    if not name:
        return []
    try:
        team = await client.find_one("Team", "name", name)
    except EspoError as exc:
        log.warning("Team %r lookup failed (%s) — %s created without a team",
                    name, exc, cfg.parent_entity)
        return []
    if not team:
        log.warning("Team %r not found/readable — %s created without a team",
                    name, cfg.parent_entity)
        return []
    return [team["id"]]


async def create_record(
    cfg: DomainConfig, client: SessionClient, api_client: Any,
    changes: dict[str, Any], *, user_id: str,
) -> dict[str, Any]:
    """Create a new partner / funder: Account → Contact → profile → relate.

    Every id is captured as its step succeeds and reported back, so a
    later-step failure never leaves the user guessing what was written (the
    intake orchestrators' contract). Returns the new record's id plus what was
    created versus reused, which the frontend reports and the action log
    records.
    """
    spec = cfg.create_spec
    if not spec:
        raise SessionError("This app can't create records.")
    allowed = {f["name"]: f for f in create_field_spec(cfg)}
    values = {k: v for k, v in changes.items() if k in allowed}

    # A chosen company (the picker, v0.254.0) wins over a typed name; the
    # typed name is the "+ New company" path and the name-and-website rule.
    chosen_id = (str(changes.get(CREATE_COMPANY_ID_FIELD) or "")).strip()
    company = (values.get("company") or "").strip()
    if not company and not chosen_id:
        raise SessionError("A company name is required — pick a company, or type a new company's name.")
    website = (values.get("website") or "").strip()
    if website and "://" not in website:
        website = f"https://{website}"  # Account.website is a url field

    team_ids = await _quick_add_team_ids(cfg, api_client)
    if chosen_id:
        account_id = await _use_chosen_company(
            cfg, api_client, chosen_id, website, user_id=user_id, team_ids=team_ids,
        )
        account_created = False
        if not company:
            # The record name mirrors the company; read it when nothing was typed.
            try:
                company = (await api_client.get(ACCOUNT, account_id, select="name")).get("name") or ""
            except EspoError:
                company = ""
    else:
        account_id, account_created = await _find_or_create_company(
            cfg, client, api_client, company, website, user_id=user_id, team_ids=team_ids,
        )
    contact_id, contact_created = await _create_quick_contact(
        cfg, client, api_client, values, account_id, user_id=user_id, team_ids=team_ids,
    )
    contact_inherited_from = None
    if contact_id is None and chosen_id:
        # No contact entered and a company chosen: the other door's primary
        # contact on that company carries over (v0.257.0).
        contact_id, contact_inherited_from = await _inherit_primary_contact(
            cfg, api_client, account_id, user_id=user_id, team_ids=team_ids,
        )

    payload: dict[str, Any] = {"name": (values.get("name") or "").strip() or company}
    if not payload["name"]:
        raise SessionError("A name for the record is required.")
    for f in spec.profile_fields:
        if f["name"] == "name":
            continue
        value = values.get(f["name"])
        if value not in (None, "", []):
            payload[f["name"]] = value
        elif f.get("default"):
            payload[f["name"]] = f["default"]
    await _sanitize_create_enums(cfg, client, payload)

    company_attr = company_id_attr(cfg)
    if company_attr:
        payload[company_attr] = account_id
    if contact_id and cfg.primary_contact_id_attr:
        payload[cfg.primary_contact_id_attr] = contact_id
    mgr_attr = manager_fk(cfg)
    if mgr_attr:
        manager_id = (values.get(CREATE_MANAGER_FIELD) or "").strip()
        if manager_id:
            payload[mgr_attr] = manager_id
    if team_ids:
        payload["teamsIds"] = team_ids
    # Owner-stamp the creator, so a role scoped to "own" can read back what it
    # just made (the new-session precedent — without the stamp the CREATE
    # itself 403s, because EspoCRM ACL-checks the read-back). Both spellings:
    # CPartnerProfile / CSponsorProfile carry the SINGLE ``assignedUser`` on
    # crm-test (read 2026-10-11), so the multi-user id alone — all this wrote
    # since v0.195.0 — was silently ignored there, and the team was the only
    # thing making a new record visible to its creator.
    payload.update(_owner_stamps(user_id, None))

    created = await client.create(cfg.parent_entity, payload)
    record_id = created["id"]
    log.info("%s created %s/%s (account %s, contact %s) by %s",
             cfg.slug, cfg.parent_entity, record_id, account_id, contact_id, user_id)

    linked = False
    if contact_id:
        # The profile already names the contact as primary; this is the hasMany
        # the Contacts table lists. Best-effort: the record exists and is usable
        # without it, and the Details tab can re-link in one click.
        try:
            await client.relate(cfg.parent_entity, record_id, cfg.parent_contacts_link, contact_id)
            linked = True
        except EspoError as exc:
            if contact_inherited_from:
                # An inherited contact belongs to the other door's team; the
                # user's own relate may be refused on the contact side, and
                # the org key holds both edits.
                try:
                    await api_client.relate(
                        cfg.parent_entity, record_id, cfg.parent_contacts_link, contact_id
                    )
                    linked = True
                except EspoError as exc2:
                    log.warning("could not link inherited Contact/%s to %s/%s: %s",
                                contact_id, cfg.parent_entity, record_id, exc2)
            else:
                log.warning("could not link Contact/%s to %s/%s: %s",
                            contact_id, cfg.parent_entity, record_id, exc)
    return {
        "id": record_id,
        "name": payload["name"],
        "accountId": account_id,
        "accountCreated": account_created,
        "contactId": contact_id,
        "contactCreated": contact_created,
        "contactInheritedFrom": contact_inherited_from,
        "contactLinked": linked,
        "managerId": payload.get(mgr_attr) if mgr_attr else None,
    }


async def _sanitize_create_enums(
    cfg: DomainConfig, client: SessionClient, payload: dict[str, Any]
) -> None:
    """Drop profile enum values outside the live CRM options, in place — the
    ``_sanitize_enum_payload`` contract (single enums omitted, fails open), so
    one drifted option can't 400 a whole new partner."""
    try:
        options = await create_field_options(cfg, client)
    except Exception as exc:  # noqa: BLE001 — fail open, never block the create
        log.warning("could not fetch %s enum options (%s); keeping values as-is",
                    cfg.parent_entity, exc)
        return
    for key, opts in options.items():
        if key not in payload:
            continue
        value = payload[key]
        if isinstance(value, list):
            payload[key] = [v for v in value if v in opts]
        elif value not in opts:
            log.warning("%s.%s: dropping unrecognized %r (not in live enum)",
                        cfg.parent_entity, key, value)
            payload.pop(key)
