"""The terms a person accepted, and when (topic 177, ``prds/177-terms-at-first-sign-in-plan.md``).

The date of acceptance is kept in the CRM, in ``cTermsAcceptedOn`` on the
Contact and on the User (ruling TS4, decision D1). The registration forms
write the Contact's; the terms page writes both. Everything here
feature-detects the field, so a CRM without it behaves as before.

**The terms at sign-in** (``TERMS_AT_SIGN_IN``, off by default, read per
request). A person with a sign-in and no acceptance meets one page in front of
every application and goes no further until they accept (TS1, TS5, TS6):

* :func:`at_sign_in` asks the CRM once, at sign-in, and the answer is kept in
  the signed session (D3). A session with no answer, one opened before the
  switch went on, is left alone until its next sign-in.
* The central check in ``core/app.py`` refuses every staff request of a
  session that owes them, 409 ``terms_required``, before any work is done.
  :data:`LET_THROUGH` is the one list of what is never refused, and
  ``tests/test_terms_at_sign_in.py`` holds it against every route there is.
* ``frontend/shared/terms.js`` draws the page over whichever application was
  opened; :func:`accept` records the acceptance (D7).

**Nobody is locked out by a fault.** The CRM failing or slow, the field
missing or Read-only, no provisioning account to record the answer with, the
chapter's own documents not set: in every case the person is let in
(:data:`UNKNOWN`) and asked again when their membership is next re-read (D4),
``MEMBERSHIP_REFRESH_SECONDS`` after the failed check at the soonest.
The check reads with the same account that will write the answer, so an
account that cannot sign in stops nobody. An administrator whose acceptance
the CRM would not store may open System Settings, and nothing else, so that
the switch can always be reached (:data:`SETTINGS_ONLY`).

**Left out on purpose:** everything under ``/central/`` passes, so a sign-in
that owes the terms can open the Central services screens by their own address
on the one system that is both a chapter and the central system; everyone else
reaches them through their chapter's hand-over, which is guarded.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from . import signin_guard

log = logging.getLogger("cbm_intake.terms")

#: The date field, stored under the same name on Contact and on User.
FIELD = "cTermsAcceptedOn"


def day_of(settings: Any, at: Optional[datetime] = None) -> str:
    """The calendar day of ``at`` (now, when None) where the chapter is, as
    ``YYYY-MM-DD``. The chapter's own day, not the UTC one: an evening
    acceptance must not carry the next day's date, which could put it after a
    change in the terms that the person never saw."""
    at = at or datetime.now(timezone.utc)
    name = getattr(settings, "sms_timezone", "") or "America/New_York"
    try:
        zone = ZoneInfo(name)
    except Exception:  # noqa: BLE001 — a mistyped zone never fails a submission
        zone = ZoneInfo("America/New_York")
    return at.astimezone(zone).date().isoformat()


async def field_ready(client: Any, entity: str) -> bool:
    """Whether the CRM has the date on ``entity`` and will store a write to it.
    A Read-only field drops every write with HTTP 200, so it counts as absent.
    Raises what the metadata read raises."""
    fields = await client.metadata(f"entityDefs.{entity}.fields")
    have = fields.get(FIELD) if isinstance(fields, dict) else None
    return isinstance(have, dict) and have.get("type") == "date" and not have.get("readOnly")


async def submission_date(client: Any, settings: Any, submission: Any) -> dict[str, str]:
    """``{cTermsAcceptedOn: day}`` for a registration form's Contact, or nothing.

    The day is the day the person submitted the form, not the day a later
    retry delivered it. Nothing when the box was not ticked, when the CRM has
    no such field, and when its fields cannot be read: the three consents are
    written either way, and a date is never worth a lost registration."""
    if not getattr(submission, "terms_accepted", False):
        return {}
    try:
        if not await field_ready(client, "Contact"):
            return {}
    except Exception as exc:  # noqa: BLE001 — best-effort, the registration goes on
        log.warning("terms: Contact's fields could not be read, no date written: %s", exc)
        return {}
    return {FIELD: day_of(settings, getattr(submission, "_received_at", None))}


# --- who counts as accepted (D2), the one rule -----------------------------------------

#: The three consents on the Contact. Together, with no date, they count as an
#: acceptance, unless the terms have changed since (TS1: existing ticks are trusted).
CONTACT_CONSENTS = ("cTermsOfUseAccepted", "cPrivacyPolicyAccepted", "cCodeOfConductAccepted")
#: The profile's own ticks: written on acceptance, never read by the rule.
PROFILE_TICKS = ("termsAccepted", "mentorCodeAccepted", "ethicsAgreementAccepted")


@dataclass(frozen=True)
class Standing:
    """Whether a person has accepted, and when."""

    accepted: bool
    #: The later of the User's and the Contact's date, or "" when neither has one.
    on: str = ""
    #: They accepted once, and the terms have changed since (TS4).
    again: bool = False


def _day(value: Any) -> str:
    return str(value or "")[:10]


def standing(user: Optional[dict[str, Any]], contact: Optional[dict[str, Any]],
             changed_on: str = "") -> Standing:
    """D2. ``user`` and ``contact`` are CRM records, or None when there is none;
    ``changed_on`` comes from :func:`changed_on`, never from the setting."""
    on = max(_day((user or {}).get(FIELD)), _day((contact or {}).get(FIELD)))
    if on:
        accepted = on >= changed_on     # the same day counts as accepted
        return Standing(accepted, on, not accepted)
    ticked = all((contact or {}).get(name) is True for name in CONTACT_CONSENTS)
    return Standing(ticked and not changed_on, "", ticked and bool(changed_on))


def changed_on(settings: Any) -> str:
    """"Terms last changed on", while it is in force. A day still to come asks
    nobody: an acceptance made before it would only be asked for again."""
    day = _day(getattr(settings, "terms_changed_on", ""))
    return day if day and day <= day_of(settings) else ""


# --- whether the page can be shown at all ----------------------------------------------

#: The chapter's documents (D9), each a setting whose default is Cleveland's.
DOCUMENTS = (
    ("policy_mentor_ethics_url", "Mentor code of ethics URL"),
    ("policy_client_conduct_url", "Client code of conduct URL"),
    ("policy_terms_url", "Terms of use URL"),
    ("policy_privacy_url", "Privacy policy URL"),
)


def documents_to_set(settings: Any) -> list[str]:
    """The labels of the document addresses this chapter has not set: empty,
    or still Cleveland's at a chapter that is not Cleveland."""
    from .config import Settings

    def default(key: str) -> Any:
        return Settings.model_fields[key].default

    own = settings.organization_name == default("organization_name")

    def missing(key: str) -> bool:
        try:
            site = urlsplit((getattr(settings, key, "") or "").strip()).netloc.lower()
        except ValueError:                  # not an address at all
            return True
        return not site or (not own and site == urlsplit(default(key)).netloc)

    return [label for key, label in DOCUMENTS if missing(key)]


def switch_refusal(key: str, value: Any, settings: Any) -> Optional[str]:
    """Why System Settings may not switch the page on (D9), or None."""
    if key != "terms_at_sign_in" or str(value or "").strip().lower() in ("", "0", "false", "no", "off"):
        return None
    missing = documents_to_set(settings)
    if not missing:
        return None
    return ("Accept the terms at sign-in cannot be switched on yet. Members would be asked to accept "
            "another chapter's documents. Set this chapter's own addresses first, under Policies: "
            + "; ".join(missing) + ".")


def _admin(settings: Any):
    from .admin_client import admin_client_factory

    return admin_client_factory(settings)


def active(settings: Any, user: Optional[dict[str, Any]] = None) -> bool:
    """Whether the page is in force for ``user``: the switch, read per request,
    and the two things without which nobody could get past the page. Asked on
    every staff request, so a fault in it, such as an address that is no
    address, is the page off and never a request that fails."""
    from .settings_store import feature_enabled_for

    try:
        return bool(feature_enabled_for("terms_at_sign_in", user, settings)
                    and not documents_to_set(settings) and _admin(settings) is not None)
    except Exception as exc:  # noqa: BLE001
        log.error("terms: the page is off, its settings could not be read: %s", exc)
        return False


# --- the session (D3) ------------------------------------------------------------------

#: The session key, kept in the signed cookie (``assignments/auth.py``).
KEY = "terms"
OK, OWED, UNKNOWN = "ok", "owed", "unknown"
#: Beside ``owed``: an administrator whose acceptance could not be recorded.
SETTINGS_ONLY = "settingsOnly"
#: How long a sign-in waits for the CRM's answer before the person is let in.
CHECK_SECONDS = 4

# Who accepted in this process. Every answer re-sends the signed cookie, so a
# request already on its way when the person accepted can put the old "owed"
# back after it; this remembers better than the cookie does.
_accepted_here: set[str] = set()


def state_of(user: Optional[dict[str, Any]]) -> str:
    return ((user or {}).get(KEY) or {}).get("state", "")


def owes(settings: Any, user: Optional[dict[str, Any]]) -> bool:
    """Whether this session is stopped at the page now."""
    return (state_of(user) == OWED and (user or {}).get("userId") not in _accepted_here
            and active(settings, user))


@dataclass
class Record:
    """One person as the CRM holds them."""

    user: dict[str, Any]
    contact: Optional[dict[str, Any]] = None
    profile: Optional[dict[str, Any]] = None


def own_profile(profiles: list[dict[str, Any]], user_name: Any) -> Optional[str]:
    """The id of the person's OWN profile among those their sign-in is on, or
    None. Staff may sit in the Assigned Users of somebody else's profile, and
    one person's acceptance is never another's: only a profile whose chapter
    address is the sign-in's user name is theirs. Somebody whose two addresses
    differ has no profile here, so the date on their sign-in decides."""
    from sessions.service import choose_manager_profile

    from .login_guard import same_address

    return choose_manager_profile([p for p in profiles if same_address(p.get("cbmEmail"), user_name)])


async def _contact_side(admin: Any, user: dict[str, Any]) -> tuple[Optional[dict], Optional[dict]]:
    """(the person's Contact, their mentor profile), each None when there is
    none. ``user`` is their User record, its ``userName`` read."""
    from sessions.service import resolve_manager_profiles

    from .espo import EspoError, is_not_found

    profile_id = own_profile(await resolve_manager_profiles(admin, user["id"]), user.get("userName"))
    if not profile_id:
        return None, None
    profile = await admin.get("CMentorProfile", profile_id,
                              select=",".join(("id", "contactRecordId", *PROFILE_TICKS)))
    if not profile.get("contactRecordId"):
        return None, profile
    try:
        contact = await admin.get("Contact", profile["contactRecordId"],
                                  select=",".join(("id", FIELD, *CONTACT_CONSENTS)))
    except EspoError as exc:
        if not is_not_found(exc):
            raise
        contact = None                      # deleted: a person with no Contact (D2)
    return contact, profile


#: What is read of a User.
_USER = f"id,userName,{FIELD}"


class CannotSay(Exception):
    """The CRM cannot say whether the person accepted (D4)."""


# After a check that could not be made, when it may be made again in this
# process: by person, and by the provisioning account for a sign-in of its own
# that failed. Every page opened asks again for a person the CRM could not
# answer for; with a wrong password each one was a failed sign-in, and the CRM
# blocks an address that fails too often: the application's own.
_ask_again: dict[Any, float] = {}


def _paused(key: Any) -> bool:
    return time.monotonic() < _ask_again.get(key, 0)


def _pause(settings: Any, key: Any) -> None:
    _ask_again[key] = time.monotonic() + settings.membership_refresh_seconds


async def _signed_in_admin(settings: Any) -> Any:
    """The provisioning administrator's client. Raises :class:`CannotSay`
    without trying again soon after a failure; a corrected password is tried
    at once, because the account is remembered with it."""
    factory = _admin(settings)
    if factory is None:
        raise CannotSay("no provisioning account is set")
    account = hash((settings.espo_base_url, settings.espo_provision_username, settings.espo_provision_password))
    if _paused(account):
        raise CannotSay("the provisioning account could not sign in a short while ago")
    try:
        return await factory()
    except BaseException:                   # a check cut off at its time limit is a failure too
        _pause(settings, account)
        raise


async def _ask(settings: Any, user_id: str) -> Standing:
    admin = await _signed_in_admin(settings)
    # Only an administrator may change another person's User record. An account
    # that reads and cannot write would stop everyone at a page that can never
    # record their answer.
    if ((await admin.app_user()).get("user") or {}).get("type") not in ("admin", "super-admin"):
        raise CannotSay("the provisioning account is not an administrator, so it could not record the answer")
    for entity in ("User", "Contact"):      # as Feature readiness promises: both, or nobody is asked
        if not await field_ready(admin, entity):
            raise CannotSay(f"{entity}.{FIELD} is missing or Read-only")
    user = await admin.get("User", user_id, select=_USER)
    since = changed_on(settings)
    found = standing(user, None, since)
    if found.accepted:
        return found
    contact, _ = await _contact_side(admin, user)
    return standing(user, contact, since)


async def check(settings: Any, user: dict[str, Any]) -> dict[str, Any]:
    """The session's answer from the CRM, never raising and never slow."""
    _accepted_here.discard(user["userId"])
    if _paused(user["userId"]):
        return {"state": UNKNOWN}
    try:
        found = await asyncio.wait_for(_ask(settings, user["userId"]), CHECK_SECONDS)
    except Exception as exc:  # noqa: BLE001 — D4: the person is let in, and asked again later
        log.warning("terms: not checked for %s, let in: %s", user.get("userName"),
                    str(exc) or type(exc).__name__)
        _pause(settings, user["userId"])
        return {"state": UNKNOWN}
    if found.accepted:
        return {"state": OK}
    log.info("terms: %s has to accept them%s", user.get("userName"),
             f" again, last accepted {found.on or 'on no known date'}" if found.again else "")
    return {"state": OWED, **({"changedOn": changed_on(settings)} if found.again else {})}


async def at_sign_in(settings: Any, user: dict[str, Any]) -> dict[str, Any]:
    """The session dict of a person who has just signed in, with the answer in
    it. Unchanged while the page is off."""
    return {**user, KEY: await check(settings, user)} if active(settings, user) else user


async def at_refresh(settings: Any, user: dict[str, Any]) -> dict[str, Any]:
    """The session dict when membership is re-read: asked again only where the
    CRM could not say before (D4). Any other open session is left alone (D3)."""
    return await at_sign_in(settings, user) if state_of(user) == UNKNOWN else user


# --- what is never refused (D5) --------------------------------------------------------

#: Every request that passes for a person who owes the terms, and why. A path
#: holding ``/api/`` that matches none of these is a staff request and is
#: refused. A new public address is added HERE, or the test fails.
LET_THROUGH: tuple[tuple[str, str], ...] = (
    (r"^/api/portal/(login|logout|forgot-password)$", "sign-in, sign-out and password recovery"),
    (r"^/api/portal/(session|me)$", "the session read: who is signed in"),
    (r"^/([a-z-]+/){1,2}api/session$", "an application's own session read"),
    (r"^/api/portal/terms(/accept)?$", "the terms page's own two requests"),
    (r"^/api/portal/preferences/ui\.textSize$", "the member's text size, which the page is shown at"),
    (r"^/api/client-errors$", "the browser's failure reports"),
    (r"^/api/passwords/", "the set-password page"),
    (r"^/api/[a-z-]+/intake$", "every public form's submission"),
    (r"^/api/client-intake/", "the client form's mentor list and partner name"),
    (r"^/api/survey/", "surveys and evaluations"),
    (r"^/api/events/", "public events, webinars, recordings and registrations"),
    (r"^/api/campaigns/", "campaign links, the postcard page and the vendors' callbacks"),
    (r"^/api/website/", "the chapter website's connection"),
    (r"^/resources/api/client/", "a client's resources link"),
    (r"^/central/", "the central services, used by every chapter"),
    (r"^/servers/api/agent/", "the server agents' reports and files"),
    (r"^/api/setup/snapshot$", "the peer deployment's settings read"),
    (r"^/reporting/api/test-copy$", "whether this is the test copy, asked without a sign-in"),
    (r"^/email-templates/api/door$", "whether the template editor is on, asked without a sign-in"),
)
_LET_THROUGH = tuple(re.compile(pattern) for pattern, _ in LET_THROUGH)

#: Staff addresses outside ``/api/`` that act for the person, not only show a page.
STAFF_PAGES = frozenset({"/reporting/open"})

#: The refusal's machine reason, read by busy.js.
REASON = "terms_required"
#: On staff answers while the page is on: "required", "clear", or "settings"
#: for a person who owes the terms and may still open System Settings.
HEADER = "X-CBM-Terms"


def lets_through(path: str) -> bool:
    bare = path.rstrip("/")                 # with a slash at the end, an address is the same address
    if bare in STAFF_PAGES:
        return False
    return ("/api/" not in path or signin_guard.changes_signin(path)
            or any(p.search(path) or p.search(bare) for p in _LET_THROUGH))


def may_change_settings(user: Optional[dict[str, Any]], path: str = "/setup/api/") -> bool:
    """System Settings alone, for an administrator who tried to accept and could
    not be recorded. The page's own administrator gate still applies."""
    return bool(path.startswith("/setup/api/") and (user or {}).get("isAdmin")
                and ((user or {}).get(KEY) or {}).get(SETTINGS_ONLY))


def says(settings: Any, user: Optional[dict[str, Any]]) -> str:
    """The :data:`HEADER` value for this session."""
    if not owes(settings, user):
        return "clear"
    return "settings" if may_change_settings(user) else "required"


def names_itself(path: str) -> bool:
    """Whether the answer carries :data:`HEADER`: every one a page asks for,
    those that pass included, so that the page never takes one of them for a
    sign that the person may go on. Only a staff page acts on it. The page's
    own two requests say what they mean in their bodies."""
    return "/api/" in path and not path.startswith("/api/portal/terms")


def refusal() -> dict[str, Any]:
    """The 409 body. ``detail`` is the sentence an application shows for a
    failed request, behind the page."""
    return {"detail": "Accept the terms of use, the privacy policy and the code of conduct to carry on. "
                      "Nothing was done.", "reason": REASON}


# --- accepting (D7) --------------------------------------------------------------------


class NotRecorded(Exception):
    """The User's date was not stored, so the person stays on the page."""


@dataclass
class Outcome:
    on: str
    #: ``{field: {"from", "to"}}`` of everything written, for the action log.
    fields: dict[str, Any] = field(default_factory=dict)
    contact_date: dict[str, Any] = field(default_factory=dict)
    #: The records that could not be written. The User's date is enough, so the
    #: person goes on.
    failed: list[str] = field(default_factory=list)
    parent: tuple[str, str] = ("", "")


def _records_client(settings: Any):
    """The application's own key, as the registration forms use."""
    from .espo import EspoClient

    return EspoClient(settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds)


async def accept(settings: Any, user: dict[str, Any]) -> Outcome:
    """Record the signed-in person's own acceptance. Called only from their own
    press of the page's button: nothing else ever accepts for anyone (D8)."""
    from .history import value_changes

    user_id, today = user["userId"], day_of(settings)
    try:
        admin = await _signed_in_admin(settings)
        before = await admin.get("User", user_id, select=_USER)
        await admin.update("User", user_id, {FIELD: today})
        after = await admin.get("User", user_id, select=f"id,{FIELD}")
        if _day(after.get(FIELD)) != today:
            raise CannotSay("the CRM answered as if it had stored the date, and had not")
    except Exception as exc:  # noqa: BLE001 — said on the page, in words
        log.error("terms: the acceptance of %s was NOT recorded: %s", user.get("userName"), exc)
        raise NotRecorded(str(exc)) from exc
    _accepted_here.add(user_id)
    out = Outcome(today, value_changes(before, {FIELD: today}, [FIELD]))
    # Their own records follow. From here on nothing may stop the person.
    try:
        contact, profile = await _contact_side(admin, before)
    except Exception as exc:  # noqa: BLE001
        log.warning("terms: %s accepted; their Contact and profile were not read: %s",
                    user.get("userName"), exc)
        out.failed.append("Contact and profile")
        return out
    if profile:
        out.parent = ("CMentorProfile", profile["id"])
        await _write(settings, out, user, "CMentorProfile", profile, dict.fromkeys(PROFILE_TICKS, True))
    if contact:
        wanted: dict[str, Any] = dict.fromkeys(CONTACT_CONSENTS, True)
        try:
            if await field_ready(admin, "Contact"):
                wanted[FIELD] = today
        except Exception as exc:  # noqa: BLE001 — the consents are still written
            log.warning("terms: Contact's fields could not be read, no date written: %s", exc)
        await _write(settings, out, user, "Contact", contact, wanted)
    return out


async def _write(settings: Any, out: Outcome, user: dict[str, Any], entity: str,
                 before: dict[str, Any], wanted: dict[str, Any]) -> None:
    from .history import value_changes

    changes = {k: v for k, v in wanted.items() if before.get(k) != v}
    if not changes:
        return
    try:
        await _records_client(settings).update(entity, before["id"], changes)
    except Exception as exc:  # noqa: BLE001 — the User's date is enough (D7)
        log.warning("terms: %s accepted; %s/%s was not updated: %s",
                    user.get("userName"), entity, before["id"], exc)
        out.failed.append(entity)
        return
    moved = value_changes(before, {**before, **changes}, list(changes))
    out.contact_date = moved.pop(FIELD, {})
    out.fields.update(moved)


# --- who has accepted, for staff (task 4) ----------------------------------------------

#: How long a staff screen waits before it goes on without the answer.
STAFF_SECONDS = 15
#: The record's own accounts: the types that sign in to the applications.
_PEOPLE = ("regular", "admin")


@dataclass
class Everyone:
    """Each person's standing, by sign-in and by mentor profile."""

    users: dict[str, Standing] = field(default_factory=dict)
    profiles: dict[str, Standing] = field(default_factory=dict)


async def _all(client: Any, entity: str, fields: tuple[str, ...], where: Any = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    while True:
        page = (await client.list(entity, select=",".join(("id", *fields)), where=where,
                                  max_size=200, offset=len(rows))).get("list", [])
        rows += page
        if len(page) < 200:
            return rows


async def _staff_client(settings: Any, client: Any) -> Any:
    """``client``, or the provisioning administrator: no staff role reads the
    User records. Raises :class:`CannotSay`."""
    if client is None:
        client = await _signed_in_admin(settings)
    if not await field_ready(client, "User"):
        raise CannotSay(f"User.{FIELD} is missing or Read-only")
    return client


async def everyone(settings: Any, client: Any = None) -> Everyone:
    """Everybody's standing by the page's own rule (D2), for a list's filter.
    A person is matched to their profile as the page matches them. A profile
    that is no sign-in's own stands by its Contact alone."""
    from assignments.service import is_assigned_to

    client = await _staff_client(settings, client)
    users, profiles = await asyncio.gather(
        _all(client, "User", ("userName", "type", FIELD)),
        _all(client, "CMentorProfile", ("name", "mentorStatus", "cbmEmail", "contactRecordId",
                                        "assignedUserId", "assignedUsersIds")))
    ids = list(dict.fromkeys(p["contactRecordId"] for p in profiles if p.get("contactRecordId")))
    found = await asyncio.gather(*(
        _all(client, "Contact", (FIELD, *CONTACT_CONSENTS),
             [{"type": "in", "attribute": "id", "value": ids[i:i + 50]}]) for i in range(0, len(ids), 50)))
    contacts = {c["id"]: c for page in found for c in page}
    since, out = changed_on(settings), Everyone()
    by_id = {p["id"]: p for p in profiles}
    owner: dict[str, str] = {}
    for user in users:
        if user.get("type") not in _PEOPLE:
            continue
        own = own_profile([p for p in profiles if is_assigned_to(p, user["id"])], user.get("userName"))
        if own:
            owner[own] = user["id"]
        out.users[user["id"]] = standing(user, contacts.get(by_id.get(own or "", {}).get("contactRecordId")), since)
    for p in profiles:
        out.profiles[p["id"]] = (out.users.get(owner.get(p["id"], ""))
                                 or standing(None, contacts.get(p.get("contactRecordId")), since))
    return out


async def of_user(settings: Any, client: Any, user_id: str) -> Standing:
    """One sign-in's standing, both dates read."""
    client = await _staff_client(settings, client)
    user = await client.get("User", user_id, select=_USER)
    contact, _ = await _contact_side(client, user)
    return standing(user, contact, changed_on(settings))


async def of_profile(settings: Any, profile: dict[str, Any]) -> Standing:
    """One member's standing, from their mentor profile record."""
    from .espo import EspoError, is_not_found
    from .login_guard import login_ids, same_address

    client = await _staff_client(settings, None)
    user = None
    for user_id in login_ids(profile):
        try:
            one = await client.get("User", user_id, select=_USER)
        except EspoError as exc:
            if not is_not_found(exc):       # a deleted sign-in is nobody's
                raise
            continue
        if same_address(profile.get("cbmEmail"), one.get("userName")):
            user = one
            break
    contact = None
    if profile.get("contactRecordId"):
        contact = await client.get("Contact", profile["contactRecordId"],
                                   select=",".join(("id", FIELD, *CONTACT_CONSENTS)))
    return standing(user, contact, changed_on(settings))


async def for_staff(work: Any) -> Any:
    """What ``work`` finds, or None, logged, when it cannot be read: a staff
    screen opens without it."""
    try:
        return await asyncio.wait_for(work, STAFF_SECONDS)
    except Exception as exc:  # noqa: BLE001
        log.warning("terms: who has accepted could not be read: %s", str(exc) or type(exc).__name__)
        return None


def words(found: Optional[Standing]) -> dict[str, Any]:
    """A standing as a screen shows it: ``{"parts": [...], "tone"}``, a part a
    string or ``{"date": day}``."""
    if found is None:
        return {"parts": ["Could not be read"], "tone": "amber"}
    if found.accepted:
        return {"parts": [{"date": found.on}] if found.on else ["Yes, on no recorded day"], "tone": None}
    if found.again:
        last = [". Last accepted ", {"date": found.on}] if found.on else []
        return {"parts": ["Not since the terms changed", *last], "tone": "amber"}
    return {"parts": ["No"], "tone": "amber"}
