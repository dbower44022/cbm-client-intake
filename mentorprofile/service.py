"""My Profile — every signed-in member reads and edits their OWN record
(prds/my-profile-plan.md, rulings MP1 to MP7; the page was My Mentor Profile).

Who sees what follows the member's own record, resolved on the server:

* a **mentor** (a mentor profile whose type is not Member; a blank type
  counts as Mentor, through ``core/member_kinds.py`` and no second rule)
  gets every field and the website preview;
* a **member** (a mentor profile typed Member) gets the fields about the
  person and none of the mentoring groups (``MENTORING_GROUPS``);
* a **sign-in with no member record** gets the fields stored on its own
  Contact (the Contact its User record links, ``cLinkedContact``), or, with
  no linked Contact, the name and phone of the sign-in itself.

The update whitelist follows the same rule (:func:`fields_for`), so a field
the member is not shown is dropped from a save.

The editable-field set is declared here (the single source for the form layout
and the update whitelist). Everything is scoped to the signed-in user: the
profile is resolved from their login (``sessions.service.resolve_manager_profile``
— a Python-side ``assignedUser`` match, never a ``where`` on ``assignedUserId``,
which prod's field ACL forbids), so no record id is ever taken from the client.
Enum/multi-enum *options* are pulled live from EspoCRM metadata so the CRM stays
the source of truth.

The field set is deliberately **non-administrative**: status, compliance, dues,
capacity, departure etc. are absent from ``PROFILE_FIELDS``, so the whitelist
drops them even if a request smuggles them in. Staff edit those in
``/mentoradmin``.
"""

from __future__ import annotations
from core.branding import abbr

import logging
from typing import Any, Optional, Protocol

from core import contact_detail_lists as detail_lists, contact_details, inline_images, login_guard, member_kinds, photo_metadata
from core.espo import EspoError, is_forbidden, is_not_found
from core.phone import e164_or_none, to_e164
from sessions.service import (
    MEETING_LINK_FIELD,
    MEETING_PROVIDER_FIELD,
    resolve_manager_profile_detail,
)

log = logging.getLogger("cbm_intake.mentorprofile.service")

MENTOR_PROFILE = "CMentorProfile"
CONTACT_ENTITY = "Contact"

# The photo is an EspoCRM ``image`` field: the value is an Attachment id in
# ``profilePhotoId``. It is uploaded/cleared through the dedicated photo
# endpoints (never part of a field save), so it is excluded from the PUT
# whitelist below.
PHOTO_FIELD = "profilePhoto"

# Feature-gated fields — NOT necessarily built in the CRM yet; the app
# feature-detects each from metadata (editor field + reads/writes activate on
# their own once the CRM team builds it, no deploy needed):
# - mentorSummary: the website's short summary paragraph
#   (spec: cmentorprofile-summary-field.md);
# - preferredMeetingProvider + zoomPersonalLink: the mentor's meeting-service
#   preference — "Zoom Personal Meeting" + a stored PMI link makes new sessions
#   pre-fill that link instead of minting a Google Meet
#   (spec: cmentorprofile-meeting-fields.md; consumed by
#   sessions.service.default_meeting_link).
SUMMARY_FIELD = "mentorSummary"
# - clientPreferences: what kinds of clients the mentor prefers, written for
#   the Client Administration team alone (Doug's ruling 12-13-26, F3; spec:
#   field-additions-crm-handoff.md). Plain text. Never on the website, in its
#   preview or feed, or on the directory's member profile page.
CLIENT_PREFERENCES_FIELD = "clientPreferences"
FEATURE_GATED_FIELDS = {SUMMARY_FIELD, MEETING_PROVIDER_FIELD, MEETING_LINK_FIELD,
                        CLIENT_PREFERENCES_FIELD}

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
# ~5 MB of raw image, as base64 (volunteer-resume cap style).
MAX_PHOTO_B64_CHARS = 7_000_000


class MentorProfileError(Exception):
    """A profile operation could not be completed — a 400-level, user-facing
    condition (e.g. no linked Contact, or an unusable photo)."""


class ProfileClient(Protocol):
    """The slice of ``EspoClient`` this module needs (eases test mocking)."""

    async def get(self, entity: str, record_id: str, select: str | None = ...) -> dict[str, Any]: ...
    async def list(self, entity: str, **kwargs: Any) -> dict[str, Any]: ...
    async def update(self, entity: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any]: ...
    async def metadata(self, key: str) -> Any: ...
    async def action(self, method: str, path: str, payload: Any = ...) -> Any: ...
    async def upload_attachment(
        self, *, filename: str, content_type: str, data_base64: str,
        related_type: str, field: str,
    ) -> str: ...
    async def download_attachment(self, attachment_id: str) -> tuple[bytes, str]: ...


class OwnProfileClient:
    """The member's own client, for My Profile (#125, option A): every call
    runs as the member, but a ``CMentorProfile`` call the member's role
    refuses (HTTP 403) is made again under the organization-wide key.

    My Profile has no team gate (MP7), so a member whose teams' roles have no
    ``CMentorProfile`` grant (a funder manager on the Sponsor Management Team
    alone) must still find, read and save their own profile. Safe because
    this module is the only caller and asks for nothing but the member's own
    record: the profile is found from the session's user id (the list is
    matched in Python, never on an id from the page), ``PROFILE_FIELDS`` stays
    the save's whitelist, and Contact, User and attachment reads stay the
    member's own. A member whose role has the grant is never escalated, so the
    CRM still records them as the modifier."""

    def __init__(self, member: Any, settings: Any = None, key: Any = None) -> None:
        self._member, self._settings, self._key = member, settings, key
        self.used_key = False  # a write went under the key (the router logs it)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._member, name)

    def _key_client(self) -> Any:
        if self._key is None:
            s = self._settings
            if s is None or s.espo_dry_run or not s.espo_api_key:
                return None
            from assignments import stamps  # lazy — keeps import graphs simple
            self._key = stamps.system_client(s)
        return self._key

    async def _either(self, entity: Optional[str], call: Any, *, write: bool = False) -> Any:
        try:
            return await call(self._member)
        except EspoError as exc:
            key = self._key_client() if entity == MENTOR_PROFILE and is_forbidden(exc) else None
            if key is None:
                raise
            log.info("own %s %s refused to the member; using the organization key: %s",
                     MENTOR_PROFILE, "write" if write else "read", exc)
            result = await call(key)
            self.used_key = self.used_key or write
            return result

    async def list(self, entity: str, **kwargs: Any) -> dict[str, Any]:
        return await self._either(entity, lambda c: c.list(entity, **kwargs))

    async def get(self, entity: str, record_id: str, select: str | None = None) -> dict[str, Any]:
        return await self._either(entity, lambda c: c.get(entity, record_id, select=select))

    async def update(self, entity: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._either(entity, lambda c: c.update(entity, record_id, payload), write=True)

    async def metadata(self, key: str) -> Any:
        """A role with no ``CMentorProfile`` access may be sent no field
        definitions for it; the page's options then come under the key."""
        found = await self._member.metadata(key)
        if found or not key.startswith(f"entityDefs.{MENTOR_PROFILE}."):
            return found
        other = self._key_client()
        return await other.metadata(key) if other is not None else found

    async def upload_attachment(self, **kwargs: Any) -> str:
        related = kwargs.get("related_type")
        return await self._either(related, lambda c: c.upload_attachment(**kwargs), write=True)

    async def download_own(self, attachment_id: str) -> tuple[bytes, str]:
        """The member's own profile photo, whose id was read from their own
        record. Never used for an attachment id the page sends."""
        return await self._either(MENTOR_PROFILE, lambda c: c.download_attachment(attachment_id))


def own_client(member: Any, settings: Any = None) -> OwnProfileClient:
    """My Profile's client for this request (see :class:`OwnProfileClient`)."""
    return member if isinstance(member, OwnProfileClient) else OwnProfileClient(member, settings)


# What a field's ``seen`` line says (ruling MP6): the field is shown to fellow
# members on the directory's member profile page (``directory.service.
# mentor_profile``). The page puts the line under the field, never under a
# panel title (UI-7, UI-28). A test compares the marked fields with what that
# page reads.
SEEN = "Fellow members can see this."
# A field read by one team only says so the same way, in ``note``: one line
# under the field. ``seen`` is kept for what the directory's member page
# shows, which a test compares; a ``note`` field is never on that page.
CLIENT_ADMIN_ONLY = ("Only the Client Administration team reads this, when they choose a "
                     "mentor for a client. It is never shown on the website or to other members.")

# Editable fields, grouped for the form (stacked sections, not tabs). ``type``
# drives the input + how the value is sent; ``row`` (optional) packs fields on
# one line; ``entity: "Contact"`` marks a field living on the mentor's linked
# Contact record (merged into the read, routed to the Contact on save).
# ``preview: True`` marks the fields the public-website preview renders from —
# the CRM feed to the website uses exactly these, so the pane is faithful.
PROFILE_FIELDS: list[dict[str, Any]] = [
    # --- Top bar: the photo with the two PROMINENT status toggles opposite it
    #     (``toggle: True`` fields render in the top-right status panel).
    {"name": PHOTO_FIELD, "label": "Profile photo", "type": "image", "group": "Public profile", "preview": True, "seen": SEEN},
    {"name": "publicProfile", "label": "Show my profile on the website", "type": "bool", "group": "Public profile", "preview": True, "toggle": True},
    {"name": "acceptingNewClients", "label": "Accepting new clients", "type": "bool", "group": "Public profile", "toggle": True, "seen": SEEN},
    # --- Public profile (what the website shows) ---
    {"name": "mentorTitle", "label": "Headline (shown under your name)", "type": "varchar", "group": "Public profile", "preview": True, "seen": SEEN},
    # Feature-gated: the website's short summary paragraph (left column, under
    # the gold ABOUT label). Served/read/saved only once the CRM field exists
    # (the sessionTranscription precedent) — see cmentorprofile-summary-field.md.
    {"name": SUMMARY_FIELD, "label": "Short summary (shown on the website)", "type": "text", "group": "Public profile", "preview": True},
    {"name": "areaOfExpertise", "label": "Areas of expertise", "type": "multiEnum", "group": "Public profile", "preview": True, "seen": SEEN},
    {"name": "industryExperience", "label": "Industries served", "type": "multiEnum", "group": "Public profile", "preview": True, "seen": SEEN},
    {"name": "aboutMentor", "label": "About you (shown on the website)", "type": "wysiwyg", "group": "Public profile", "preview": True, "seen": SEEN},
    {"name": "cLinkedInProfile", "label": "LinkedIn profile URL", "type": "url", "group": "Public profile", "preview": True, "entity": CONTACT_ENTITY, "seen": SEEN},
    # --- Contact information (lives on the linked Contact record; renders
    #     side by side with the Personal details panel) ---
    {"name": "firstName", "label": "First name", "type": "varchar", "group": "Contact information", "row": "personname", "entity": CONTACT_ENTITY, "preview": True},
    {"name": "lastName", "label": "Last name", "type": "varchar", "group": "Contact information", "row": "personname", "entity": CONTACT_ENTITY, "preview": True},
    {"name": "emailAddress", "label": "Email", "type": "varchar", "group": "Contact information", "row": "reach", "entity": CONTACT_ENTITY, "seen": SEEN},
    {"name": "phoneNumber", "label": "Phone", "type": "varchar", "group": "Contact information", "row": "reach", "entity": CONTACT_ENTITY, "seen": SEEN},
    {"name": "addressStreet", "label": "Street address", "type": "text", "group": "Contact information", "entity": CONTACT_ENTITY},
    {"name": "addressCity", "label": "City", "type": "varchar", "group": "Contact information", "row": "citystate", "entity": CONTACT_ENTITY, "seen": "Fellow members can see your city, and nothing else of your address."},
    {"name": "addressState", "label": "State", "type": "varchar", "group": "Contact information", "row": "citystate", "entity": CONTACT_ENTITY},
    {"name": "addressPostalCode", "label": "ZIP code", "type": "varchar", "group": "Contact information", "row": "citystate", "entity": CONTACT_ENTITY},
    # --- Personal details (the panel to the right of Contact information) ---
    {"name": "cBirthday", "label": "Birthday", "type": "date", "group": "Personal details", "entity": CONTACT_ENTITY, "seen": "Fellow members can see the month and day, never the year."},
    {"name": "cSpouseName", "label": "Spouse name", "type": "varchar", "group": "Personal details", "entity": CONTACT_ENTITY, "seen": SEEN},
    {"name": "yearsOfExperience", "label": "Years of experience", "type": "int", "group": "Personal details", "seen": SEEN},
    # --- Mentoring preferences ---
    {"name": "maximumClientCapacity", "label": "Max client capacity", "type": "int", "group": "Mentoring preferences", "row": "pause", "seen": SEEN},
    {"name": "mentorPauseStartDate", "label": "Pause start", "type": "date", "group": "Mentoring preferences", "row": "pause"},
    {"name": "mentorPauseEndDate", "label": "Pause end", "type": "date", "group": "Mentoring preferences", "row": "pause"},
    {"name": "mentorBusinessStagePref", "label": "Preferred business stages", "type": "multiEnum", "group": "Mentoring preferences", "seen": SEEN},
    {"name": "fluentLanguages", "label": "Fluent languages", "type": "multiEnum", "group": "Mentoring preferences", "seen": SEEN},
    # Feature-gated (see FEATURE_GATED_FIELDS): what kinds of clients the
    # mentor prefers, for the Client Administration team alone. Plain text.
    {"name": CLIENT_PREFERENCES_FIELD, "label": "Client Preferences", "type": "text", "group": "Mentoring preferences", "rows": 5,
     "note": CLIENT_ADMIN_ONLY},
    # Feature-gated meeting-service preference (see FEATURE_GATED_FIELDS above):
    # choosing "Zoom Personal Meeting" + a link makes new sessions use the
    # mentor's own Zoom room instead of a generated Google Meet.
    {"name": MEETING_PROVIDER_FIELD, "label": "Preferred meeting service", "type": "enum", "group": "Mentoring preferences", "row": "meeting"},
    {"name": MEETING_LINK_FIELD, "label": "Zoom personal meeting link", "type": "url", "group": "Mentoring preferences", "row": "meeting", "placeholder": "https://us05web.zoom.us/j/…"},
    # --- More about you (internal, not on the website) ---
    {"name": "mentorProfessionalBio", "label": "Professional bio", "type": "wysiwyg", "group": "More about you", "seen": SEEN},
    {"name": "mentoringWhyInterested", "label": "Why you mentor", "type": "wysiwyg", "group": "More about you"},
    # --- Personal interests (the CMentorProfile.description field, repurposed
    #     per Doug's ruling 2026-07-26 as the home for a mentor's personal
    #     interests — hobbies, family, what they enjoy outside work — shown to
    #     fellow CBM members on the rich Mentor Directory profile page). Plain
    #     text in the CRM, so it renders as a large text box. ---
    {"name": "description", "label": "Personal interests", "type": "text", "group": "Personal interests", "rows": 6,
     "seen": "Fellow members can see this. Write about your hobbies, your family and what you enjoy outside work."},
]

# Read-only context served with the record (never in the update whitelist):
# the "Mentoring since" date shown in the page header.
READ_ONLY_FIELDS = ["mentorStartDate"]

# The update whitelist, split by target entity. The image field is read-only in
# a PUT — its writes go through set_own_photo/clear_own_photo.
PROFILE_EDIT_NAMES = {
    f["name"] for f in PROFILE_FIELDS if not f.get("entity") and f["type"] != "image"
}
CONTACT_NAMES = {f["name"] for f in PROFILE_FIELDS if f.get("entity") == CONTACT_ENTITY}
EDIT_NAMES = PROFILE_EDIT_NAMES | CONTACT_NAMES
_ENUM_FIELDS = [f["name"] for f in PROFILE_FIELDS
                if f["type"] in ("enum", "multiEnum") and not f.get("entity")]
_FIELD_LABELS = {f["name"]: f["label"] for f in PROFILE_FIELDS}

_DETAIL_SELECT = ",".join(
    ["id", "name", "contactRecordId", "contactRecordName", f"{PHOTO_FIELD}Id", f"{PHOTO_FIELD}Name"]
    + READ_ONLY_FIELDS
    + sorted(PROFILE_EDIT_NAMES - FEATURE_GATED_FIELDS)
)
_CONTACT_SELECT = ",".join(sorted(CONTACT_NAMES))


# --- who the page is for (rulings MP2 and MP5) --------------------------------

KIND_MENTOR = "mentor"
KIND_MEMBER = "member"
#: A sign-in with no member record at all (no mentor profile), such as a
#: staff account.
KIND_SIGNIN = "signin"

#: The groups only a mentor sees and saves (MP2). The photo sits in Public
#: profile for the layout's sake and is every member's.
MENTORING_GROUPS = frozenset({"Public profile", "Mentoring preferences", "More about you"})

#: Where a sign-in with no member record keeps its details: on its own
#: Contact, or, with none linked, on the sign-in itself.
SOURCE_CONTACT = "contact"
SOURCE_USER = "user"
USER_ENTITY = "User"
#: The sign-in's own fields this page writes when there is no Contact, and
#: nothing else (the whitelist My Settings held until ruling MP4).
USER_NAMES = ("firstName", "lastName", "phoneNumber")
#: A sign-in's picture: the User record's own avatar. A mentor profile's
#: photo (``profilePhoto``) cannot be stored without a mentor profile.
AVATAR_FIELD = "avatar"
#: The login's link to its own Contact (``users/contact_link.py``).
CONTACT_LINK = "cLinkedContact"

NOT_EDITABLE = ("The CRM does not let your sign-in change its own details. Ask a "
                "{abbr} administrator if your name, phone or picture needs changing.")
AMBIGUOUS = ("Your sign-in is on more than one mentor profile, so nothing was changed. "
             "Staff have been told.")


def kind_of(profile: Optional[dict[str, Any]]) -> str:
    """Mentor or member, by the one rule (``core/member_kinds.py``): a profile
    typed Member is a member, and a blank type counts as Mentor."""
    return KIND_MEMBER if member_kinds.is_member(profile) else KIND_MENTOR


def fields_for(kind: str, source: str = SOURCE_CONTACT) -> list[dict[str, Any]]:
    """The field spec for one kind of member: both what the page shows and
    what a save may write. A mentor gets every field; a member none of the
    mentoring groups; a sign-in with no member record the Contact's own
    fields, or its own name and phone when it has no Contact."""
    if kind == KIND_MENTOR:
        return list(PROFILE_FIELDS)
    if kind == KIND_MEMBER:
        return [f for f in PROFILE_FIELDS
                if f["group"] not in MENTORING_GROUPS or f["type"] == "image"]
    out = []
    for f in PROFILE_FIELDS:
        if f["type"] == "image":
            out.append({k: v for k, v in f.items() if k != "seen"})
        elif f["group"] in MENTORING_GROUPS or f.get("entity") != CONTACT_ENTITY:
            continue
        elif source == SOURCE_USER and f["name"] not in USER_NAMES:
            continue
        else:
            # No directory page shows a sign-in without a member record, so
            # no field says fellow members see it.
            g = {k: v for k, v in f.items() if k != "seen"}
            if source == SOURCE_USER:
                g["entity"] = USER_ENTITY
            out.append(g)
    return out


def _names(fields: list[dict[str, Any]]) -> set[str]:
    return {f["name"] for f in fields if f["type"] != "image"}


async def gated_fields_present(client: ProfileClient) -> set[str]:
    """Which feature-gated fields the live CRM actually has (from metadata).
    Absent-until-proven-present: an unreachable metadata read gates them OFF, so
    the app never selects/saves a column the CRM may not have."""
    if not FEATURE_GATED_FIELDS:
        return set()
    try:
        fields = await client.metadata(f"entityDefs.{MENTOR_PROFILE}.fields")
        return {n for n in FEATURE_GATED_FIELDS if isinstance(fields.get(n), dict)}
    except Exception as exc:  # noqa: BLE001
        log.warning("could not feature-detect gated fields: %s", exc)
        return set()


async def field_spec_live(
    client: ProfileClient, fields: Optional[list[dict[str, Any]]] = None
) -> list[dict[str, Any]]:
    """The editor field spec as the live CRM can honor it: feature-gated fields
    (the website-summary field) appear only once they really exist — serving an
    editor box the CRM must reject would strand the user's text. ``fields`` is
    the member's own spec (:func:`fields_for`); every field without it."""
    fields = PROFILE_FIELDS if fields is None else fields
    if not any(f["name"] in FEATURE_GATED_FIELDS for f in fields):
        return list(fields)
    present = await gated_fields_present(client)
    return [
        f for f in fields
        if f["name"] not in FEATURE_GATED_FIELDS or f["name"] in present
    ]


async def heal_own_contact_stamp(
    settings: Any, contact_id: str, user_id: str, profile_id: Optional[str] = None
) -> None:
    """Merge the signed-in mentor's own User onto their linked Contact when it
    is missing (heal-on-access, 2026-07-20: an unstamped own-Contact 403s the
    mentor's contact-field saves — the Mentor Role edits Contacts at own
    scope). Runs under the app's API-key identity because the mentor
    themselves CAN'T fix it (that's the whole problem); tightly scoped — only
    the caller's own server-resolved contact, only their own user id, merge-
    only. Best-effort: any failure just logs (the nightly reconciliation is
    the backstop).

    Under ``LOGIN_REPAIR_GUARDS`` (mentor login integrity plan § 4.3) this is
    a fourth repair path and follows the same rule as the nightly clean-up:
    the login is copied only when it is on this one profile and matches its
    CBM email. A refusal, or a check that cannot run, leaves the Contact."""
    if settings is None or settings.espo_dry_run or not settings.espo_api_key:
        return
    from assignments import stamps  # lazy — keeps import graphs simple

    try:
        system = stamps.system_client(settings)
        if login_guard.enabled():
            contact = await system.get(CONTACT_ENTITY, contact_id,
                                       select="assignedUserId,assignedUsersIds")
            if user_id in login_guard.login_ids(contact):
                return  # nothing to heal
            why = "no profile to check against"
            if profile_id:
                profile = await system.get(MENTOR_PROFILE, profile_id, select="id,cbmEmail")
                why = await login_guard.refuse_profile_to_contact(
                    system, {**profile, "id": profile_id}, user_id)
            if why:
                login_guard.fault("own-contact heal refused", profile=profile_id,
                                  contact=contact_id, user=user_id, reason=why)
                return
        if await stamps.ensure_user_on_record(
            system, CONTACT_ENTITY, contact_id, user_id
        ):
            log.info(
                "healed own-contact stamp: merged User/%s onto Contact/%s",
                user_id, contact_id,
            )
    except Exception as exc:  # noqa: BLE001 — never blocks the profile flow
        log.warning(
            "own-contact stamp heal failed (Contact/%s, User/%s): %s",
            contact_id, user_id, exc,
        )


async def _own(client: ProfileClient, user_id: str) -> Optional[str]:
    """The caller's own mentor profile id, or None when no profile carries
    the login. A login on several profiles that ``MANAGER_PROFILE_STRICT``
    would not choose between is refused: it is never treated as a sign-in
    with no member record."""
    profile_id, candidates = await resolve_manager_profile_detail(client, user_id)
    if not profile_id and len(candidates) > 1:
        raise MentorProfileError(AMBIGUOUS)
    return profile_id


async def _own_user(client: ProfileClient, user_id: str) -> dict[str, Any]:
    """The caller's own User record, as the CRM shows it to the caller. A
    role that may not read its own User record still gets it from the CRM's
    own "who am I" answer (``App/user``)."""
    select = ",".join(USER_NAMES) + f",{AVATAR_FIELD}Id,{CONTACT_LINK}Id"
    try:
        rec = await client.get(USER_ENTITY, user_id, select=select)
        if isinstance(rec, dict) and rec:
            return rec
    except EspoError as exc:
        if not (is_forbidden(exc) or is_not_found(exc)):
            raise  # an ended sign-in or a CRM that is down is not "no User"
        log.info("own User read refused for %s: %s", user_id, exc)
    data = await client.action("GET", "App/user")  # type: ignore[attr-defined]
    return dict(((data or {}).get("user") or {}))


async def may_edit_own_user(client: ProfileClient, user: Optional[dict[str, Any]]) -> bool:
    """The CRM's own answer: may this sign-in edit its own User record?
    (``App/user``'s acl, read each time; never recomputed from roles.)"""
    if (user or {}).get("isAdmin"):
        return True
    data = await client.action("GET", "App/user")  # type: ignore[attr-defined]
    table = ((data or {}).get("acl") or {}).get("table") or {}
    level = (table.get(USER_ENTITY) or {}).get("edit") if isinstance(table.get(USER_ENTITY), dict) else None
    return level in ("own", "team", "all", "yes")


async def _own_signin(client: ProfileClient, user_id: str) -> tuple[str, Optional[str], dict[str, Any]]:
    """(source, contact id, the page's record) for a sign-in with no member
    record (MP5). The Contact is the one the sign-in's own User record links;
    it is never looked for by name or email. A linked Contact the sign-in may
    not read is an error naming the grant, never read as "no Contact": the
    sign-in's own name would then be a second edit place."""
    me = await _own_user(client, user_id)
    rec: dict[str, Any] = {"id": None, f"{PHOTO_FIELD}Id": me.get(f"{AVATAR_FIELD}Id")}
    contact_id = me.get(f"{CONTACT_LINK}Id")
    if contact_id:
        names = sorted(_names(fields_for(KIND_SIGNIN, SOURCE_CONTACT)))
        contact = await client.get(CONTACT_ENTITY, contact_id, select=",".join(names))
        rec.update({n: contact.get(n) for n in names})
        rec["contactRecordId"] = contact_id
        return SOURCE_CONTACT, contact_id, rec
    rec.update({n: me.get(n) for n in USER_NAMES})
    return SOURCE_USER, None, rec


#: What a member reads when their record has no Contact to hold the lists.
NO_OWN_CONTACT = ("Your record has no linked Contact, so there are no emails, phones or postal "
                  "addresses to keep. Please contact {abbr} staff.")


async def own_contact(client: ProfileClient, user_id: str) -> tuple[Optional[str], Optional[str]]:
    """(the caller's own Contact, their mentor profile), resolved on the
    server from the sign-in and from nothing else (#136, task 8): the
    Contact linked to the member's own mentor profile, or, for a sign-in
    with no member record, the Contact its own User record links. Either may
    be None. No contact id sent by the page is ever read."""
    profile_id = await _own(client, user_id)
    if profile_id:
        prof = await client.get(MENTOR_PROFILE, profile_id, select="contactRecordId")
        return (prof or {}).get("contactRecordId") or None, profile_id
    me = await _own_user(client, user_id)
    return me.get(f"{CONTACT_LINK}Id") or None, None


async def own_contact_id(client: ProfileClient, user_id: str, settings: Any = None,
                         *, writing: bool = False) -> str:
    """The contact whose lists My Profile shows: always the member's own.
    Raises :class:`MentorProfileError` in words when the member has none.
    Before a write, a Contact missing the member's stamp is healed, as
    every other own-Contact save does."""
    contact_id, profile_id = await own_contact(client, user_id)
    if not contact_id:
        raise MentorProfileError(NO_OWN_CONTACT.format(abbr=abbr()))
    if writing and profile_id:
        await heal_own_contact_stamp(settings, contact_id, user_id, profile_id)
    return contact_id


async def own_lists_on(contact_id: Optional[str]) -> bool:
    """Whether the page shows the member's emails, phones and postal
    addresses as lists: they have a Contact, ``CONTACT_DETAILS`` is on and
    this CRM has the Contact Detail record type."""
    return bool(contact_id) and await detail_lists.lists_on()


async def own_fields(client: ProfileClient, user_id: str) -> list[dict[str, Any]]:
    """The caller's own field spec, resolved from their record on the server
    (never from anything the page sends). Where the member's emails, phones
    and postal addresses are kept as lists (#136), the page is not sent
    their single boxes; the save's own whitelist (:func:`fields_for`) keeps
    them, and takes them through the engine."""
    profile_id = await _own(client, user_id)
    if not profile_id:
        source, contact_id, _rec = await _own_signin(client, user_id)
        spec = fields_for(KIND_SIGNIN, source)
    else:
        prof = await client.get(MENTOR_PROFILE, profile_id,
                                select=f"{member_kinds.FIELD},contactRecordId")
        contact_id = prof.get("contactRecordId")
        spec = await field_spec_live(client, fields_for(kind_of(prof)))
    if await own_lists_on(contact_id):
        spec = [f for f in spec if f["name"] not in detail_lists.REPLACED_FIELDS]
    return spec


async def get_own_profile(
    client: ProfileClient, user_id: str, settings: Any = None
) -> dict[str, Any]:
    """The signed-in user's own record: every field their kind of member is
    shown + the linked Contact's fields merged in (best-effort — a profile
    with no Contact still opens; those fields just render blank). ``kind``
    says which member this is (mentor, member, or a sign-in with no member
    record, whose ``profileFound`` is False and whose ``source`` says where
    its details are kept). With ``settings``, an own-Contact missing the
    user's stamp is healed on the way (see :func:`heal_own_contact_stamp`),
    so the later save just works."""
    profile_id, candidates = await resolve_manager_profile_detail(client, user_id)
    if not profile_id:
        if len(candidates) > 1:
            # ambiguous: MANAGER_PROFILE_STRICT found several profiles and would
            # not guess (mentor login integrity plan § 4.3) — the page says so.
            return {"profileFound": False, "ambiguous": True}
        source, _cid, rec = await _own_signin(client, user_id)
        return {"profileFound": False, "kind": KIND_SIGNIN, "source": source, "record": rec,
                "contactLists": await own_lists_on(_cid)}
    select = ",".join([_DETAIL_SELECT, member_kinds.FIELD])
    gated = await gated_fields_present(client)
    if gated:
        select = ",".join([select] + sorted(gated))
    rec = await client.get(MENTOR_PROFILE, profile_id, select=select)
    kind = kind_of(rec)
    contact_id = rec.get("contactRecordId")
    if contact_id:
        await heal_own_contact_stamp(settings, contact_id, user_id, profile_id)
        try:
            contact = await client.get(CONTACT_ENTITY, contact_id, select=_CONTACT_SELECT)
            for name in CONTACT_NAMES:
                rec[name] = contact.get(name)
        except Exception as exc:  # noqa: BLE001 — best-effort merge
            log.warning("contact info unavailable for profile %s: %s", profile_id, exc)
    if kind == KIND_MEMBER:
        # A member is sent none of the mentoring fields (MP2).
        hidden = (EDIT_NAMES | set(READ_ONLY_FIELDS)) - _names(fields_for(kind))
        rec = {k: v for k, v in rec.items() if k not in hidden}
    # The member's own emails, phones and postal addresses are kept as lists
    # here (#136): the page draws them in place of the single boxes.
    return {"profileFound": True, "kind": kind, "record": rec,
            "contactLists": await own_lists_on(contact_id)}


async def _sanitize_enum_changes(
    client: ProfileClient, payload: dict[str, Any]
) -> list[str]:
    """Drop enum/multi-enum values the live CRM no longer accepts, in place.

    One drifted option must never 400 the whole save (Doug's policy): a single
    enum is omitted (preserving the stored value), a multi-enum keeps its valid
    members, and a plain-language warning per drop is returned for the UI.
    **Fails open** — if the live options can't be fetched, nothing is dropped.
    """
    keys = [k for k in payload if k in _ENUM_FIELDS]
    if not keys:
        return []
    try:
        options = await field_options(client)
    except Exception as exc:  # noqa: BLE001 — fail open, never block the save
        log.warning("could not fetch enum options (%s); keeping values as-is", exc)
        return []
    warnings: list[str] = []

    def note(name: str, values: list[Any]) -> None:
        log.warning(
            "%s.%s: dropping unrecognized %s (not in the live enum)",
            MENTOR_PROFILE, name, values,
        )
        vals = ", ".join(f"“{v}”" for v in values)
        warnings.append(
            f"{_FIELD_LABELS.get(name, name)}: {vals} is no longer a valid "
            "option in the CRM, so that value was not saved."
        )

    for key in keys:
        opts = options.get(key)
        if opts is None:  # field not in the live options map — unverifiable, keep
            continue
        value = payload[key]
        if isinstance(value, list):  # multiEnum
            dropped = [v for v in value if v not in opts]
            if dropped:
                payload[key] = [v for v in value if v in opts]
                note(key, dropped)
        elif value not in (None, "") and value not in opts:
            del payload[key]
            note(key, [value])
    return warnings


async def update_own_profile(
    client: ProfileClient, user_id: str, changes: dict[str, Any],
    settings: Any = None, user: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Update whitelisted editable fields on the caller's OWN record; ignore
    anything else. The whitelist is the member's own field spec
    (:func:`fields_for`), so a member's save of a mentoring field is dropped
    (MP2). Profile fields write to CMentorProfile; Contact fields to the
    linked Contact (raising :class:`MentorProfileError` before any write when no
    Contact is linked). Phone is normalized to E.164 at the CRM boundary. A
    sign-in with no member record saves to its own Contact, or to itself
    (:func:`_update_own_signin`)."""
    profile_id = await _own(client, user_id)
    if not profile_id:
        return await _update_own_signin(client, user_id, changes, user)
    prof = await client.get(MENTOR_PROFILE, profile_id,
                            select=f"{member_kinds.FIELD},contactRecordId,cbmEmail")
    allowed = _names(fields_for(kind_of(prof)))
    payload = {k: v for k, v in changes.items() if k in PROFILE_EDIT_NAMES and k in allowed}
    contact_payload = {k: v for k, v in changes.items() if k in CONTACT_NAMES and k in allowed}
    # A feature-gated field the CRM doesn't have yet is dropped, not written
    # (EspoCRM would silently ignore it — dropping keeps the response honest).
    if any(k in FEATURE_GATED_FIELDS for k in payload):
        present = await gated_fields_present(client)
        payload = {k: v for k, v in payload.items()
                   if k not in FEATURE_GATED_FIELDS or k in present}
    warnings = await _sanitize_enum_changes(client, payload)

    contact_id = None
    if contact_payload:
        contact_id = prof.get("contactRecordId")
        if not contact_id:
            raise MentorProfileError(
                "Your profile has no linked Contact record, so contact "
                f"information can't be saved. Please contact {abbr()} staff."
            )
        phone = contact_payload.get("phoneNumber")
        if isinstance(phone, str) and phone.strip():
            contact_payload["phoneNumber"] = to_e164(phone)
        # Heal-on-save: an own-Contact missing this user's stamp would 403 the
        # write below under the Mentor Role's own-scope Contact edit.
        await heal_own_contact_stamp(settings, contact_id, user_id, profile_id)

    # Topic 149 (TP4): the personal email as it stood, so a change can be
    # passed to Google as the chapter mailbox's recovery email after the save.
    old_email: Optional[str] = None
    if contact_payload.get("emailAddress"):
        try:
            old_email = (await client.get(CONTACT_ENTITY, contact_id, select="emailAddress")
                         ).get("emailAddress")
        except EspoError as exc:  # unknown: treated as changed (a rewrite is harmless)
            log.info("could not read the personal email before the save: %s", exc)

    if payload:
        await client.update(MENTOR_PROFILE, profile_id, payload)
    if contact_payload:
        rest = await _through_engine(client, contact_id, contact_payload)
        if rest:
            # CONTACT_ALL_ADDRESSES (#136): a changed email or phone keeps the old value.
            await client.update(CONTACT_ENTITY, contact_id, await contact_details.with_kept_values(
                client, contact_id, rest))
        warnings += await _copy_owned(contact_id, contact_payload)

    result = await get_own_profile(client, user_id)
    if warnings:
        result["warnings"] = warnings
    new_email = (contact_payload.get("emailAddress") or "").strip()
    if new_email and new_email.lower() != (old_email or "").strip().lower():
        # Read by the router, which pops it (TP4); never sent to the page.
        result["recoveryEmailChange"] = {
            "profileId": profile_id, "cbmEmail": (prof.get("cbmEmail") or "").strip().lower(),
            "to": new_email,
        }
    return result


# --- Google's recovery email follows the member's own change (topic 149, TP4) --

#: The warning when Google could not be updated (plan § My Profile keeps
#: Google's recovery email in step; the words are Doug's answer 149.4,
#: 12-21-26: a save made again cannot reach Google, so the member is sent to
#: the administrator). Shown after the Email box's save and after a change of
#: the primary email in the contact-details email list.
RECOVERY_EMAIL_WARNING = (
    "Your email is saved here, but Google still has your old address for password "
    "emails. Ask your chapter's administrator to update it in Google."
)


async def sync_recovery_email(
    settings: Any, change: dict[str, Any], *, directory: Optional[Any],
) -> tuple[str, str]:
    """Set the member's new personal email as their chapter mailbox's recovery
    email in Google, after a My Profile save that changed it (TP4).

    Best-effort and never raises: returns ``(outcome, words)``. ``updated``
    (``words`` is the action log's line), ``skipped`` (silently: no chapter
    email, a training mentor, an address on the Sandbox address domain, no
    Google connection, no Google account, or the address already held) or
    ``failed`` (``words`` is :data:`RECOVERY_EMAIL_WARNING`). An account Google
    marks as an administrator is never changed from here (TP2's rule), and
    the member is warned as for a failure. Staff saves in Mentor
    Administration never call this."""
    from core.google_directory import GoogleDirectoryError
    from core.sandbox_addresses import is_sandbox_address, sandbox_domain

    cbm = (change.get("cbmEmail") or "").strip().lower()
    new = (change.get("to") or "").strip()
    if not cbm or not new:
        return "skipped", ""
    domain = sandbox_domain(settings)
    if is_sandbox_address(cbm, domain) or is_sandbox_address(new, domain):
        return "skipped", ""
    if directory is None:
        log.info("recovery email for %s not updated: Google Workspace is not connected", cbm)
        return "skipped", ""
    try:
        guser = await directory.get_user(cbm)
        if not guser.found:
            return "skipped", ""
        if guser.is_admin:
            log.warning("recovery email for %s not updated: a Google administrator account", cbm)
            return "failed", RECOVERY_EMAIL_WARNING
        if (guser.recovery_email or "").strip().lower() == new.lower():
            return "skipped", ""
        await directory.set_recovery_email(cbm, new)
    except GoogleDirectoryError as exc:
        log.warning("recovery email for %s not updated in Google: %s", cbm, exc)
        return "failed", RECOVERY_EMAIL_WARNING
    except Exception as exc:  # noqa: BLE001 — never fails the save
        log.warning("recovery email for %s not updated in Google: %s", cbm, exc)
        return "failed", RECOVERY_EMAIL_WARNING
    return "updated", f"Recovery email for {cbm} updated in Google"


async def recovery_change_after_detail(
    client: ProfileClient, user_id: str, result: dict[str, Any],
) -> Optional[dict[str, Any]]:
    """The change of the member's primary personal email made by one action
    of My Profile's contact-details email list (Replace, Primary, Correct of
    the primary, or an Add or End that moves the primary), in the shape
    :func:`sync_recovery_email` takes; None when the action did not change
    the primary email, or the sign-in has no member record (Doug's answer
    149.5, 12-21-26: the list's actions keep Google in step as the Email
    box's save does). ``result`` is the action's answer: its ``fields`` say
    whether the primary changed, its ``lists`` hold the new primary."""
    if result.get("kind") != contact_details.KIND_EMAIL:
        return None
    if f"Primary {contact_details.KIND_EMAIL.lower()}" not in (result.get("fields") or {}):
        return None
    emails = next((x for x in result.get("lists") or []
                   if x.get("kind") == contact_details.KIND_EMAIL), {})
    new = next(((r.get("value") or "").strip() for r in emails.get("current") or []
                if r.get("primary")), "")
    if not new:
        return None
    profile_id = await _own(client, user_id)
    if not profile_id:
        return None
    prof = await client.get(MENTOR_PROFILE, profile_id, select="cbmEmail")
    return {"profileId": profile_id, "cbmEmail": (prof.get("cbmEmail") or "").strip().lower(),
            "to": new}


async def _through_engine(client: ProfileClient, contact_id: str,
                          contact_payload: dict[str, Any]) -> dict[str, Any]:
    """CONTACT_DETAILS (#136, task 8): the email, the phone and the postal
    address of the member's own Contact are changed through the engine,
    which keeps the old value as ended. Returns what is left to save the
    ordinary way; where no history is kept, everything."""
    try:
        rest, _moved = await detail_lists.save_single_values(
            client, detail_lists.detail_system(), contact_id, contact_payload)
    except contact_details.ContactDetailError as exc:
        raise MentorProfileError(str(exc))
    return rest


async def _copy_owned(contact_id: str, contact_payload: dict[str, Any]) -> list[str]:
    """User Administration U6: the Contact owns the login's name and phone."""
    from users.contact_link import FIELDS as _OWNED, copy_on_save

    if any(f in contact_payload for f, _ in _OWNED):
        return list(await copy_on_save(contact_id))
    return []


async def _update_own_signin(
    client: ProfileClient, user_id: str, changes: dict[str, Any],
    user: Optional[dict[str, Any]],
) -> dict[str, Any]:
    """A save by a sign-in with no member record (MP5). Every write runs as
    the member, so the CRM's own access rules decide; nothing is stamped or
    escalated here, because the only proof of "own Contact" is a link on the
    sign-in's own User record."""
    source, contact_id, before = await _own_signin(client, user_id)
    allowed = _names(fields_for(KIND_SIGNIN, source))
    asked = {k: v for k, v in changes.items() if k in allowed}
    warnings: list[str] = []
    if source == SOURCE_CONTACT:
        phone = asked.get("phoneNumber")
        if isinstance(phone, str) and phone.strip():
            asked["phoneNumber"] = to_e164(phone)
        if asked:
            rest = await _through_engine(client, contact_id, asked)
            if rest:
                await client.update(CONTACT_ENTITY, contact_id, await contact_details.with_kept_values(
                    client, contact_id, rest))
            warnings += await _copy_owned(contact_id, asked)
        result = await get_own_profile(client, user_id)
    else:
        result = await _update_own_user(client, user_id, asked, before, user, warnings)
    if warnings:
        result["warnings"] = warnings
    return result


async def _update_own_user(
    client: ProfileClient, user_id: str, asked: dict[str, Any], before: dict[str, Any],
    user: Optional[dict[str, Any]], warnings: list[str],
) -> dict[str, Any]:
    """Save the sign-in's own name and phone (the save My Settings made until
    ruling MP4): only what changed, read back, a field the CRM dropped named.
    ``userChanges`` carries the old and new values for the action log."""
    asked = {k: ("" if v is None else str(v)).strip() for k, v in asked.items()}
    merged = {**{k: before.get(k) or "" for k in USER_NAMES}, **asked}
    if asked and not merged["firstName"] and not merged["lastName"]:
        raise MentorProfileError("Type at least a first or a last name.")
    if asked.get("phoneNumber"):
        phone = e164_or_none(asked["phoneNumber"])
        if not phone:
            raise MentorProfileError(
                "That phone number does not look complete. Type it with its area code.")
        asked["phoneNumber"] = phone
    changed = {k: v for k, v in asked.items() if (before.get(k) or "") != v}
    fields: dict[str, dict[str, str]] = {}
    if changed:
        if not await may_edit_own_user(client, user):
            raise MentorProfileError(NOT_EDITABLE.format(abbr=abbr()))
        await client.update(USER_ENTITY, user_id, {k: (v or None) for k, v in changed.items()})
        after = await _own_user(client, user_id)
        # A field rule can drop a write with HTTP 200: read back and say so.
        dropped = [k for k, v in changed.items() if (after.get(k) or "") != v]
        fields = {k: {"from": before.get(k) or "", "to": after.get(k) or ""}
                  for k in changed if k not in dropped}
        if dropped:
            words = {"firstName": "first name", "lastName": "last name", "phoneNumber": "phone"}
            warnings.append(
                "The CRM did not keep your " + " and ".join(words[k] for k in dropped)
                + f". Ask a {abbr()} administrator to check your sign-in's field rules.")
    result = await get_own_profile(client, user_id)
    if fields:
        result["userChanges"] = fields
    return result


async def field_options(
    client: ProfileClient, fields: Optional[list[dict[str, Any]]] = None
) -> dict[str, list[str]]:
    """Live option lists for the editable enum/multi-enum fields (CRM = truth).
    With ``fields`` (the member's own spec), only for the lists it holds; a
    spec with none reads nothing."""
    names = _ENUM_FIELDS if fields is None else [
        f["name"] for f in fields if f["name"] in _ENUM_FIELDS]
    if not names:
        return {}
    md = await client.metadata(f"entityDefs.{MENTOR_PROFILE}.fields")
    options: dict[str, list[str]] = {}
    for name in names:
        opts = (md.get(name) or {}).get("options")
        if isinstance(opts, list):
            options[name] = [o for o in opts if o != ""]
    return options


async def field_required(
    client: ProfileClient, fields: Optional[list[dict[str, Any]]] = None
) -> list[str]:
    """Names of editable fields the CRM marks **required**, read live from
    metadata over each field's own entity so the form requires exactly what
    the CRM does (e.g. Contact.lastName) instead of hard-coding it and
    drifting. With ``fields`` (the member's own spec), only those: nothing a
    member is not shown is ever required of them (MP2)."""
    fields = PROFILE_FIELDS if fields is None else fields
    by_entity: dict[str, list[str]] = {}
    for f in fields:
        if f["type"] != "image":
            by_entity.setdefault(f.get("entity") or MENTOR_PROFILE, []).append(f["name"])
    required: list[str] = []
    for entity in (MENTOR_PROFILE, CONTACT_ENTITY, USER_ENTITY):
        if entity not in by_entity:
            continue
        md = await client.metadata(f"entityDefs.{entity}.fields")
        for name in sorted(by_entity[entity]):
            if isinstance(md.get(name), dict) and md[name].get("required"):
                required.append(name)
    return required


def _check_image(content_type: str, data_base64: str) -> str:
    """The picture to store: checked, and without its hidden details."""
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise MentorProfileError(
            "Please choose a JPEG, PNG, WebP, or GIF image for your photo."
        )
    if len(data_base64) > MAX_PHOTO_B64_CHARS:
        raise MentorProfileError("That image is too large — please use one under 5 MB.")
    try:
        return photo_metadata.clean_base64(data_base64)
    except photo_metadata.UnreadablePicture as exc:
        raise MentorProfileError(str(exc)) from exc


async def set_own_photo(
    client: ProfileClient,
    user_id: str,
    *,
    filename: str,
    content_type: str,
    data_base64: str,
    user: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Upload a new profile photo (an Attachment bound to
    ``CMentorProfile.profilePhoto``) and point the caller's own profile at it.
    A sign-in with no member record has no mentor profile to hold a photo:
    its picture is the sign-in's own (``User.avatar``), when the CRM lets the
    sign-in edit itself. ``signin`` in the answer says which was written."""
    data_base64 = _check_image(content_type, data_base64)
    profile_id = await _own(client, user_id)
    if not profile_id:
        if not await may_edit_own_user(client, user):
            raise MentorProfileError(NOT_EDITABLE.format(abbr=abbr()))
        attachment_id = await client.upload_attachment(
            filename=filename or "picture", content_type=content_type,
            data_base64=data_base64, related_type=USER_ENTITY, field=AVATAR_FIELD)
        await client.update(USER_ENTITY, user_id, {f"{AVATAR_FIELD}Id": attachment_id})
        return {f"{PHOTO_FIELD}Id": attachment_id, "signin": True}
    attachment_id = await client.upload_attachment(
        filename=filename or "profile-photo",
        content_type=content_type,
        data_base64=data_base64,
        related_type=MENTOR_PROFILE,
        field=PHOTO_FIELD,
    )
    await client.update(MENTOR_PROFILE, profile_id, {f"{PHOTO_FIELD}Id": attachment_id})
    return {f"{PHOTO_FIELD}Id": attachment_id}


async def clear_own_photo(
    client: ProfileClient, user_id: str, user: Optional[dict[str, Any]] = None
) -> bool:
    """Remove the caller's profile photo (clears the link; the Attachment stays
    in the CRM, like any detached upload). True when it was the picture of a
    sign-in with no member record."""
    profile_id = await _own(client, user_id)
    if not profile_id:
        if not await may_edit_own_user(client, user):
            raise MentorProfileError(NOT_EDITABLE.format(abbr=abbr()))
        await client.update(USER_ENTITY, user_id, {f"{AVATAR_FIELD}Id": None})
        return True
    await client.update(MENTOR_PROFILE, profile_id, {f"{PHOTO_FIELD}Id": None})
    return False


async def get_own_photo(client: ProfileClient, user_id: str) -> Optional[tuple[bytes, str]]:
    """The caller's photo bytes + content type, or None when there is none.
    A sign-in with no member record gets its own picture."""
    profile_id = await _own(client, user_id)
    if not profile_id:
        attachment_id = (await _own_user(client, user_id)).get(f"{AVATAR_FIELD}Id")
    else:
        rec = await client.get(MENTOR_PROFILE, profile_id, select=f"{PHOTO_FIELD}Id")
        attachment_id = rec.get(f"{PHOTO_FIELD}Id")
    if not attachment_id:
        return None
    if profile_id and isinstance(client, OwnProfileClient):
        return photo_metadata.for_serving(await client.download_own(attachment_id), attachment_id)
    return await photo_metadata.download(client, attachment_id)


# --- inline images (the internal bio editors) --------------------------------
#
# Mechanics in ``core/inline_images.py``. Only the two INTERNAL wysiwyg fields
# accept images — the ones read solely inside the app (the directory's mentor
# page). The other two rich editors on this page are DELIBERATELY excluded:
#
#   * ``aboutMentor`` feeds the PUBLIC WEBSITE mentor page, and a website
#     visitor cannot reach the app's attachment proxy (or the CRM), so an
#     embedded image would render broken on the live site.
#   * The email signature is appended to outbound mail, and a recipient can
#     reach neither the proxy nor the CRM either.
#
# Both keep the paste-strips-with-a-notice behaviour, with messages saying why
# (the frontend's imageBlockedMessage). Do not "fix" either by adding it here.
INLINE_IMAGE_FIELDS = frozenset({"mentorProfessionalBio", "mentoringWhyInterested"})


async def upload_inline_image(
    client: ProfileClient,
    user_id: str,
    *,
    filename: str,
    content_type: str,
    data_base64: str,
    field: str,
) -> dict[str, str]:
    """Store an image pasted/picked into an internal bio editor as an EspoCRM
    Inline Attachment on ``CMentorProfile``. Requires the caller's own mentor
    profile, and a field that member is shown; validation refusals are
    :class:`MentorProfileError` (readable 400)."""
    profile_id = await _own(client, user_id)
    prof = (await client.get(MENTOR_PROFILE, profile_id, select=member_kinds.FIELD)
            if profile_id else None)
    if not prof or field not in _names(fields_for(kind_of(prof))):
        # The image fields are mentoring fields: a member, or a sign-in with
        # no member record, has none of them (MP2).
        raise MentorProfileError("Images can't be stored in this field.")
    try:
        return await inline_images.upload_inline_image(
            client,
            filename=filename,
            content_type=content_type,
            data_base64=data_base64,
            related_type=MENTOR_PROFILE,
            field=field,
            allowed_fields=INLINE_IMAGE_FIELDS,
            field_error="Images can't be stored in this field.",
        )
    except inline_images.InlineImageError as exc:
        raise MentorProfileError(str(exc)) from exc


async def fetch_inline_image(
    client: ProfileClient, attachment_id: str
) -> tuple[bytes, str]:
    """The attachment's bytes + content type, read AS THE USER."""
    return await inline_images.fetch_inline_image(client, attachment_id)
