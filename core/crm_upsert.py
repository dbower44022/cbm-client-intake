"""Find-or-create with null-fill on repeat submissions.

Intake Contacts/Accounts are matched by a natural key (email / name). On a
*repeat* submission we must not clobber data the CRM already holds — a staffer
may have curated it — but we should backfill any field the earlier record left
empty. ``find_create_or_fill`` encodes that rule:

* no match           -> create with the full payload;
* match, some empties -> update only the fields that are currently null/empty;
* match, nothing empty -> leave it untouched.

Returns ``(record_id, action)`` with ``action`` in ``{"created", "updated",
"matched"}`` so callers can log what happened.
"""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable, Iterable, Optional

from . import contact_details
from .espo import EspoApi, EspoError, EspoTransportError, validation_field

log = logging.getLogger("cbm_intake.crm_upsert")

# Fields a create may sacrifice to save the submission (see
# :func:`create_dropping_invalid`). Free-text values the public forms collect
# but which are NOT the record's identity: losing one costs a detail, keeping
# it costs the whole lead.
DROPPABLE_CONTACT_FIELDS = frozenset({"phoneNumber", "phone"})


def _is_empty(value: Any) -> bool:
    """True for the CRM's notion of an unset field: None / "" / [] / {}.

    Deliberately does NOT treat ``False`` or ``0`` as empty — a stored boolean
    ``False`` or integer ``0`` is a real value and must not be overwritten.
    """
    return value is None or value == "" or value == [] or value == {}


async def create_dropping_invalid(
    client: EspoApi,
    entity: str,
    payload: dict[str, Any],
    *,
    droppable: Iterable[str] = DROPPABLE_CONTACT_FIELDS,
) -> dict[str, Any]:
    """Create ``entity``; if the CRM rejects ONE droppable field's value, drop
    it and retry rather than losing the whole submission.

    EspoCRM validates some values more strictly than the app can predict — a
    junk phone like ``123123213332`` passes :func:`core.phone.e164_or_none`
    (10–15 digits) but is rejected with ``validationFailure``
    ``{"field": "phoneNumber", "type": "valid"}``, which used to 400 the
    Contact create and strand the entire intake in ``needs_attention``
    (prod, sponsor submission 2026-06-30 — a month of hourly alerts for one
    spam phone number). Email is the contact channel that matters and the raw
    value survives in the ``CIntakeSubmission`` audit log, so a bad value in a
    *droppable* field is worth sacrificing.

    Only a ``valid``/``pattern`` rejection of a field in ``droppable`` is
    retried — a ``required`` failure, an unlisted field (identity, links,
    discriminators), or any other error re-raises unchanged. At most two
    fields are dropped before giving up.
    """
    attempt = dict(payload)
    droppable = set(droppable)
    for _ in range(2):
        try:
            return await client.create(entity, attempt)
        except EspoError as exc:
            parsed = validation_field(exc)
            if parsed is None:
                raise
            field, rule = parsed
            if rule not in ("valid", "pattern") or field not in droppable:
                raise
            if field not in attempt:
                raise
            log.warning(
                "%s create: CRM rejected %s=%r (%s) — dropping it and retrying "
                "so the submission is not lost; the raw value is in the "
                "submission audit log",
                entity, field, attempt[field], rule,
            )
            attempt.pop(field)
    return await client.create(entity, attempt)


# The Company (Account) type discriminator — a multiEnum every management grid
# and report filters on. One company may hold several values.
COMPANY_TYPE_FIELD = "cCompanyType"
COMPANY_SELECT = "id,cCompanyType,website"   # what a company find must select
# The Contact type discriminator, the same shape.
CONTACT_TYPE_FIELD = "cContactType"

# The Prospect relabel (prds/prospect-marketing/build-plan.md § 1.9, ruling 21):
# ``Prospect`` is the type a promoted business or person carries BEFORE any
# relationship exists. Appending a RELATIONSHIP type replaces it — the one
# sanctioned type rewrite. ``Member`` joined the set by ruling 137 (12-09-26,
# #102): a member is one of the chapter's own people, like a mentor, for this
# rule and for ruling 37's. ``Presenter``, ``Donor`` and ``Administrator`` are
# not relationship types for these rules and leave it.
PROSPECT_TYPE = "Prospect"
RELATIONSHIP_TYPES = frozenset({"Client", "Partner", "Sponsor", "Mentor", "Member"})


def merged_types(types: Any, new_type: str) -> Optional[list[str]]:
    """The stored type list after this door appends ``new_type``, or None when
    nothing changes.

    * a value already present is left alone — nothing ELSE is ever removed;
    * a missing value is appended;
    * a relationship type (:data:`RELATIONSHIP_TYPES`) removes ``Prospect``
      (§ 1.9 — the relabel at conversion), any other type leaves it.
    """
    current = [t for t in (types or []) if t]
    out = list(current)
    if new_type not in out:
        out.append(new_type)
    if new_type in RELATIONSHIP_TYPES and PROSPECT_TYPE in out and new_type != PROSPECT_TYPE:
        out = [t for t in out if t != PROSPECT_TYPE]
    return None if out == current else out


def website_key(value: Any) -> str:
    """One comparable form of a website address, or "" for none.

    ``acme.com``, ``https://www.acme.com/`` and ``HTTP://Acme.com`` are one
    site to a person, so they are one key here: scheme dropped, a leading
    ``www.`` dropped, lower-cased, trailing slash dropped. The path is kept —
    ``example.org/program-a`` and ``example.org/program-b`` are different
    addresses, and a programme inside an organisation is exactly what a second
    partner record often is. Query strings and fragments are dropped.
    """
    raw = (value or "").strip() if isinstance(value, str) else ""
    if not raw:
        return ""
    if "://" in raw:
        raw = raw.split("://", 1)[1]
    raw = raw.split("#", 1)[0].split("?", 1)[0]
    host, _, path = raw.partition("/")
    host = host.lower()
    if host.startswith("www."):
        host = host[4:]
    path = path.rstrip("/")
    return f"{host}/{path}" if path else host


class HoldForReview(Exception):
    """Delivery stopped, before any record was written, for a staff decision.

    Raised by a public-form orchestrator. The worker and the immediate
    delivery catch it alike and store the row under ``status`` (a
    ``core.store`` status value), never as a failure: the visitor is told
    "received" and Submission Admin decides.
    """

    status = ""


class CompanyConflict(HoldForReview):
    """A same-named company exists at a DIFFERENT web address.

    Raised by the public-form orchestrators before any record is written, so
    the submission can be HELD for staff (never refused — the submitter is an
    anonymous visitor — and never merged, which would attach one business to
    another's record). Carries what the reviewer needs to decide.
    """

    status = "held_company"

    def __init__(self, name: str, existing_id: str, existing_website: str,
                 submitted_website: str) -> None:
        self.name = name
        self.existing_id = existing_id
        self.existing_website = existing_website
        self.submitted_website = submitted_website
        super().__init__(
            f"A company named {name} already exists (Account/{existing_id}) with "
            f"the website {existing_website}; this submission gave {submitted_website}."
        )


class MentorProfileConflict(HoldForReview):
    """The person sending the volunteer form already has a mentor profile.

    Raised before any record is written (``VOLUNTEER_PROFILE_HOLD``; Doug,
    12-05-26): a second profile would take the first one's Contact link (a
    one-to-one link) and split the person in two. Submission Admin decides:
    *Make a second profile anyway*, or Discard.
    """

    status = "held_mentor"

    #: In the message when the sender's Contact is the one the profile links:
    #: a second profile would reuse that Contact and take its link, so
    #: Submission Admin may not make one (Doug, 12-07-26, option B).
    CONTACT_MATCH = "Matched by the contact"

    def __init__(self, profile_id: str, profile_name: str, profile_status: str,
                 matched_by: str, *, by_contact: bool = False) -> None:
        self.profile_id = profile_id
        self.profile_name = profile_name
        self.profile_status = profile_status
        self.matched_by = matched_by
        self.by_contact = by_contact
        status = f" ({profile_status})" if profile_status else ""
        super().__init__(
            f"This person already has a mentor profile: {profile_name or 'unnamed'}"
            f"{status}, CMentorProfile/{profile_id}. Matched by {matched_by}."
        )


_PROFILE_SELECT = "id,name,mentorStatus"


async def existing_mentor_profile(
    client: EspoApi, email: str, *, by_cbm_email: bool = True,
) -> Optional[MentorProfileConflict]:
    """The mentor profile this address already has, as the hold to raise, or None.

    Two questions (Doug, 12-05-26): does the Contact with this email already
    link a mentor profile, and is any profile's CBM email this address? A
    lookup the CRM refuses (a grant, a field it lacks) is logged and answers
    None — the caller goes on as before rather than losing the work. A CRM
    that cannot be reached raises, so a delivery is retried.

    ``by_cbm_email=False`` asks only the first question: Submission Admin's
    *Make a second profile anyway* answers the second, never the first.
    Used by the volunteer form (Mentor Administration's *Add a member*, which
    shared it, was removed 12-14-26).
    """
    from .branding import abbr

    try:
        # The shared lookup (#136): with CONTACT_DETAILS on, a contact who holds
        # this address as a second or an ended value is still the same person.
        contact = await contact_details.find_person(client, email=email, select="id")
        if contact:
            prof = await client.find_one("CMentorProfile", "contactRecordId", contact["id"],
                                         select=_PROFILE_SELECT)
            if prof:
                return MentorProfileConflict(
                    prof["id"], prof.get("name") or "", prof.get("mentorStatus") or "",
                    f"the contact with the email {email}", by_contact=True)
        if not by_cbm_email:
            return None
        prof = await client.find_one("CMentorProfile", "cbmEmail", email, select=_PROFILE_SELECT)
        if prof:
            return MentorProfileConflict(
                prof["id"], prof.get("name") or "", prof.get("mentorStatus") or "",
                f"its {abbr()} email, {email}")
    except EspoTransportError:
        raise
    except EspoError as exc:
        log.warning("mentor profile check skipped for %s: %s", email, exc)
    return None


def conflicting_website(existing: dict[str, Any], website: Any) -> Optional[str]:
    """The matched company's stored website when it DISAGREES with ``website``.

    None when no website was given, none is stored, or the two are one site
    under :func:`website_key`. ``existing`` must have been read with
    :data:`COMPANY_SELECT`.
    """
    given = website_key(website)
    stored = existing.get("website") or ""
    if not given or not stored:
        return None
    return stored if website_key(stored) != given else None


async def fill_company_website(client: EspoApi, existing: dict[str, Any], website: Any) -> bool:
    """Null-fill a matched company's website, best-effort. True when written."""
    if not website or existing.get("website"):
        return False
    try:
        await client.update("Account", existing["id"], {"website": website})
    except EspoError as exc:
        log.warning("could not fill website on Account/%s: %s", existing.get("id"), exc)
        return False
    return True


async def merge_company_type(client: EspoApi, existing: dict[str, Any], company_type: str) -> bool:
    """Give a REUSED company this door's role, merge-only and best-effort.

    A company the CRM already knows in one role (a funder, say) that comes back
    through another door (the partner form, the partner quick-add) must gain the
    new ``cCompanyType`` value, or every screen keyed on that type misses it.
    The rule, shared by the public forms and the staff quick-add:

    * a value already present is left alone — nothing is ever removed, with
      ONE exception: a relationship type replaces ``Prospect``
      (:func:`merged_types`, § 1.9 of the prospect marketing build plan);
    * a missing value is appended with one update;
    * a refused update is logged and swallowed — the type is a classification,
      never a reason to lose the submission.

    ``existing`` is the matched company as ``find_one`` returned it; select
    :data:`COMPANY_SELECT` on that read or the stored list reads as empty and
    the merge would overwrite it. Returns True when a write was made.
    """
    types = merged_types(existing.get(COMPANY_TYPE_FIELD), company_type)
    if types is None:
        return False
    try:
        await client.update("Account", existing["id"], {COMPANY_TYPE_FIELD: types})
    except EspoError as exc:
        log.warning(
            "could not add %s to Account/%s %s: %s",
            company_type, existing.get("id"), COMPANY_TYPE_FIELD, exc,
        )
        return False
    return True


async def merge_contact_type(client: EspoApi, existing: dict[str, Any], contact_type: str) -> bool:
    """The Contact sibling of :func:`merge_company_type`, and the ONE reason a
    door ever touches a matched contact's type (§ 1.9, ruling 21).

    A person's ``cContactType`` is curated data: it is never null-filled and
    never merged for a door's convenience — an existing Client who asks a
    question is not a Prospect, a Mentor who registers for a webinar stays a
    Mentor. The exception is conversion: when a relationship door (client
    intake, partner, sponsor) matches a Contact typed ``Prospect``, the
    relationship type is appended and ``Prospect`` removed. Any other stored
    type is left in place and only the missing value is appended. Merge-only
    on everything but ``Prospect``, best-effort, returns True when written.

    ``existing`` must have been read with ``cContactType`` selected, or the
    stored list reads as empty and the merge would overwrite it.
    """
    types = merged_types(existing.get(CONTACT_TYPE_FIELD), contact_type)
    if types is None:
        return False
    try:
        await client.update("Contact", existing["id"], {CONTACT_TYPE_FIELD: types})
    except EspoError as exc:
        log.warning(
            "could not add %s to Contact/%s %s: %s",
            contact_type, existing.get("id"), CONTACT_TYPE_FIELD, exc,
        )
        return False
    return True


async def find_create_or_fill(
    client: EspoApi,
    entity: str,
    *,
    match_attr: str,
    match_value: str,
    create_payload: dict[str, Any],
    fill_keys: Optional[Iterable[str]] = None,
    droppable: Iterable[str] = DROPPABLE_CONTACT_FIELDS,
    select_extra: Iterable[str] = (),
    on_match: Optional[Callable[[dict[str, Any]], Awaitable[Any]]] = None,
    true_wins: Iterable[str] = (),
    later_wins: Iterable[str] = (),
) -> tuple[str, str]:
    """Find ``entity`` by ``match_attr == match_value``; create or null-fill.

    ``true_wins`` names boolean keys where a desired ``True`` is written over a
    stored ``False`` as well as over an empty value — never the reverse. It is
    for consent and opt-in boxes (Doug's ruling 10-22-26): a person's own
    later tick is dated evidence and overrides their earlier opt-out, whereas
    an unticked box writes nothing at all (the caller omits the key).

    ``later_wins`` names date keys (``YYYY-MM-DD``) where a later desired date
    replaces an earlier stored one, never the reverse: the date a person
    accepted the terms (ruling TS4, #177). They need not be in ``fill_keys``,
    and one the payload does not carry is not read either.

    ``fill_keys`` limits which fields participate in the null-fill on a match
    (defaults to every key in ``create_payload``). Pass it to exclude the match
    key, link FKs, and discriminators that must never be back-written. A field
    is updated only when the desired value is non-empty AND the stored value is
    empty.

    ``on_match`` is called with the matched record (as read, with ``id``,
    the fill keys and ``select_extra``) before the null-fill — the hook the
    relationship doors use for the Prospect relabel (:func:`merge_contact_type`)
    without a second read. It never changes the fill.

    The create goes through :func:`create_dropping_invalid`, so one CRM-rejected
    value in a ``droppable`` field costs that field, not the submission.
    """
    keys = list(fill_keys) if fill_keys is not None else list(create_payload.keys())
    later = [k for k in later_wins if create_payload.get(k)]
    select = ",".join(dict.fromkeys(["id", *keys, *later, *select_extra]))
    by_detail = entity == "Contact" and match_attr in ("emailAddress", "phoneNumber")
    if by_detail:
        # The shared lookup (#136). Off, it is the find_one below, unchanged.
        existing = await contact_details.find_person(
            client, select=select,
            **{"email" if match_attr == "emailAddress" else "phone": match_value})
    else:
        existing = await client.find_one(entity, match_attr, match_value, select=select)
    if existing is None:
        created = await create_dropping_invalid(
            client, entity, create_payload, droppable=droppable
        )
        return created["id"], "created"

    if on_match is not None:
        await on_match(existing)
    fill = {
        k: create_payload[k]
        for k in keys
        if k in create_payload
        and not _is_empty(create_payload[k])
        and _is_empty(existing.get(k))
    }
    for k in true_wins:
        if create_payload.get(k) is True and existing.get(k) is False:
            fill[k] = True
    for k in later:
        if str(create_payload[k]) > str(existing.get(k) or ""):
            fill[k] = create_payload[k]
    if fill:
        rest = await _fill_details(client, existing["id"], fill) if entity == "Contact" else fill
        if rest:
            await client.update(entity, existing["id"], rest)
        return existing["id"], "updated"
    return existing["id"], "matched"


_ADDRESS_KEYS = tuple("address" + part for part in contact_details.ADDRESS_PARTS)


async def _fill_details(client: EspoApi, contact_id: str, fill: dict[str, Any]) -> dict[str, Any]:
    """Null-fill a matched contact's phone and postal address through the
    contact details engine (#136), so the value gets its dated entry in the
    same write. Returns what is still to be written the plain way.

    ``fill`` itself, untouched, when it holds neither, when ``CONTACT_DETAILS``
    is off, or where the engine is not active: the update then goes exactly as
    it always did. Best-effort per value: anything the engine refuses or fails
    on stays in the plain update, and the nightly check adopts it."""
    keys = [k for k in fill if k == "phoneNumber" or k in _ADDRESS_KEYS]
    if not keys or not contact_details.on():
        return fill
    try:
        system = contact_details.system_client()
        if system is None or not await contact_details.active(system):
            return fill
    except Exception as exc:  # noqa: BLE001 — the plain update still goes
        log.warning("contact details not asked for the null-fill of Contact/%s: %s", contact_id, exc)
        return fill
    rest = dict(fill)
    if "phoneNumber" in rest:
        try:
            await contact_details.add(client, system, contact_id, contact_details.KIND_PHONE,
                                      value=rest["phoneNumber"])
            rest.pop("phoneNumber")
        except Exception as exc:  # noqa: BLE001
            log.warning("phone of Contact/%s not filled through contact details (%s); "
                        "filling it as before", contact_id, exc)
    parts = {k: rest[k] for k in _ADDRESS_KEYS if k in rest}
    if parts:
        try:
            details = await contact_details.read(client, system, contact_id)
            stored = contact_details.address_of(details["contact"], "address")
            merged = {p: stored[p] or str(parts.get("address" + p) or "").strip()
                      for p in contact_details.ADDRESS_PARTS}
            current = [e for e in details["entries"]
                       if e["kind"] == contact_details.KIND_ADDRESS and e["current"] and e["primary"]]
            if not current:
                await contact_details.add(client, system, contact_id, contact_details.KIND_ADDRESS,
                                          address=merged, primary=True)
            elif contact_details.address_key(current[0]["address"]) == contact_details.address_key(stored):
                # The same address with a part it lacked: a correction in place, no history.
                await contact_details.correct(client, system, contact_id, current[0]["id"], address=merged)
            else:
                raise contact_details.ContactDetailError(
                    "the contact's built-in address and its current entry differ")
            for k in parts:
                rest.pop(k)
        except Exception as exc:  # noqa: BLE001
            log.warning("address of Contact/%s not filled through contact details (%s); "
                        "filling it as before", contact_id, exc)
    return rest
