"""Central services — the chapter record and enrollment
(prds/central-services-plan.md CS5, CS6; phase 1).

A chapter is added by the central system's administrator, given a one-time
enrollment code, and its application trades the code for a token once
(:func:`enroll`). Every later request carries the token and the handshake
headers (:func:`authenticate`), which record the chapter's version, release
tag, API version and the time. Codes and tokens are never stored, only their
hashes (``core.enrollment``), and :func:`public_chapter` never carries a hash.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from urllib.parse import urlparse

from core.enrollment import clean_code, digest, new_code, new_token

from . import contract

log = logging.getLogger("cbm_intake.central")

APP = "Central services"
#: How long an enrollment code works. Server Administration's is 30 minutes,
#: because the administrator runs the install command at once; a chapter's
#: administrator receives the code by message and may enter it days later.
#: Decided in phase 1 (plan, details 2): three days, which covers a weekend.
CODE_HOURS = 72

STATUSES = ("enrolling", "active", "suspended", "left")
STATUS_WORDS = {"enrolling": "Enrolling", "active": "Active", "suspended": "Suspended",
                "left": "Left the network"}
MAX_CONTACTS = 10
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Refused(Exception):
    """A request the central system does not accept: ``status`` is the HTTP
    answer, ``detail`` the words shown to the person."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _date(stamp: Optional[datetime]) -> str:
    return stamp.strftime("%b %-d, %Y") if stamp else "an unknown date"


# --- what an administrator types ---------------------------------------------------------


def _text(body: dict, key: str, label: str, limit: int) -> str:
    value = re.sub(r"\s+", " ", str(body.get(key) or "").strip())
    if len(value) > limit:
        raise ValueError(f"The {label} can be at most {limit} characters.")
    return value


def _url(body: dict, key: str, label: str) -> str:
    value = str(body.get(key) or "").strip().rstrip("/")
    if not value:
        return ""
    parts = urlparse(value)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError(f"The {label} must be a full web address, such as https://apps.example.org.")
    return value


def _contacts(raw: Any) -> list[dict[str, str]]:
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise ValueError("The support contacts are a list.")
    out = []
    for i, c in enumerate(raw, start=1):
        if not isinstance(c, dict):
            raise ValueError("Each support contact is a name with an email address or a phone number.")
        item = {k: re.sub(r"\s+", " ", str(c.get(k) or "").strip())[:120]
                for k in ("name", "role", "email", "phone")}
        if not any(item.values()):
            continue
        if not item["name"]:
            raise ValueError(f"Support contact {i} needs a name.")
        if not (item["email"] or item["phone"]):
            raise ValueError(f"Give {item['name']} an email address or a phone number.")
        if item["email"]:
            item["email"] = item["email"].lower()
            if not _EMAIL.match(item["email"]):
                raise ValueError(f"{item['email']} is not an email address.")
        out.append(item)
    if len(out) > MAX_CONTACTS:
        raise ValueError(f"A chapter can have at most {MAX_CONTACTS} support contacts.")
    return out


#: The page's names for the stored columns, and back.
FIELD_NAMES = {"name": "name", "abbreviation": "abbreviation", "shortName": "short_name",
               "appUrl": "app_url", "crmUrl": "crm_url", "supportContacts": "support_contacts"}
FIELD_LABELS = {"name": "Name", "abbreviation": "Abbreviation", "short_name": "Short name",
                "app_url": "Application address", "crm_url": "CRM address",
                "support_contacts": "Support contacts"}


def clean(body: dict, partial: bool = False) -> dict[str, Any]:
    """The stored values from the page's fields; only those sent when ``partial``."""
    out: dict[str, Any] = {}

    def wanted(name: str) -> bool:
        return not partial or name in body

    if wanted("name"):
        out["name"] = _text(body, "name", "name", 120)
        if not out["name"]:
            raise ValueError("Give the chapter a name, such as Cleveland Business Mentors.")
    if wanted("abbreviation"):
        out["abbreviation"] = _text(body, "abbreviation", "abbreviation", 16).upper()
        if out["abbreviation"] and not re.fullmatch(r"[A-Z0-9&.\-]+", out["abbreviation"]):
            raise ValueError("The abbreviation is letters and digits only, such as CBM.")
    if wanted("shortName"):
        out["short_name"] = _text(body, "shortName", "short name", 60)
    if wanted("appUrl"):
        out["app_url"] = _url(body, "appUrl", "application address")
    if wanted("crmUrl"):
        out["crm_url"] = _url(body, "crmUrl", "CRM address")
    if wanted("supportContacts"):
        out["support_contacts"] = _contacts(body.get("supportContacts"))
    return out


async def _unique(store: Any, values: dict[str, Any], but: str = "") -> None:
    name = values.get("name")
    abbr = values.get("abbreviation", "")
    if name is None and not abbr:
        return
    if name is None:
        current = await store.get(but)
        name = current["name"] if current else ""
    clash = await store.name_taken(name, abbr, but=but)
    if clash == "name":
        raise ValueError(f"A chapter named {name} is already listed.")
    if clash == "abbreviation":
        raise ValueError(f"Another chapter already uses the abbreviation {abbr}.")


async def add_chapter(store: Any, body: dict, actor: str,
                      now: Optional[datetime] = None) -> dict[str, Any]:
    values = clean(body)
    await _unique(store, values)
    return await store.create(values, created_by=actor, now=now)


async def _get(store: Any, chapter_id: str) -> dict[str, Any]:
    chapter = await store.get(chapter_id)
    if not chapter:
        raise LookupError("That chapter is not listed.")
    return chapter


async def edit_chapter(store: Any, chapter_id: str, body: dict,
                       now: Optional[datetime] = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Save only the changed fields; the changes as ``{column: {"from", "to"}}``."""
    chapter = await _get(store, chapter_id)
    values = clean(body, partial=True)
    changes = {k: {"from": chapter.get(k), "to": v} for k, v in values.items() if chapter.get(k) != v}
    if not changes:
        return chapter, {}
    await _unique(store, {k: v["to"] for k, v in changes.items()}, but=chapter_id)
    await store.update(chapter_id, {**{k: v["to"] for k, v in changes.items()},
                                    "updated_at": now or _now()})
    return await _get(store, chapter_id), changes


# --- the administrator's actions ---------------------------------------------------------


async def issue_code(store: Any, chapter_id: str, actor: str,
                     now: Optional[datetime] = None) -> tuple[dict[str, Any], str, datetime]:
    """A one-time code for a chapter that holds no token. A new code replaces
    any earlier one that was not used."""
    when = now or _now()
    chapter = await _get(store, chapter_id)
    name = chapter["name"]
    if chapter["status"] == "suspended":
        raise ValueError(f"{name} is suspended. Restore it before issuing an enrollment code.")
    if chapter["status"] == "left":
        raise ValueError(f"{name} has left the network. Restore it before issuing an enrollment code.")
    if chapter.get("token_hash"):
        raise ValueError(f"{name} is already enrolled. Revoke its token first if its "
                         "application must enroll again.")
    code = new_code()
    expires = when + timedelta(hours=CODE_HOURS)
    await store.update(chapter_id, {"enroll_code_hash": digest(code), "enroll_expires_at": expires,
                                    "enroll_issued_at": when, "enroll_issued_by": actor,
                                    "updated_at": when})
    return chapter, code, expires


async def revoke(store: Any, chapter_id: str, actor: str,
                 now: Optional[datetime] = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Stop the chapter's token working. Its application is refused, in words,
    until it enrolls again with a new code."""
    when = now or _now()
    chapter = await _get(store, chapter_id)
    if not chapter.get("token_hash"):
        raise ValueError(f"{chapter['name']} holds no token to revoke.")
    status = "enrolling" if chapter["status"] == "active" else chapter["status"]
    await store.update(chapter_id, {"revoked_token_hash": chapter["token_hash"], "token_hash": None,
                                    "revoked_at": when, "revoked_by": actor, "status": status,
                                    "updated_at": when})
    return await _get(store, chapter_id), {"status": {"from": chapter["status"], "to": status}}


async def set_status(store: Any, chapter_id: str, to: str, actor: str,
                     now: Optional[datetime] = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Suspend, restore or mark as left. Leaving revokes the token too."""
    when = now or _now()
    chapter = await _get(store, chapter_id)
    name, was = chapter["name"], chapter["status"]
    values: dict[str, Any] = {"updated_at": when}
    if to == "suspended":
        if was == "suspended":
            raise ValueError(f"{name} is already suspended.")
        if was == "left":
            raise ValueError(f"{name} has left the network; there is nothing to suspend.")
    elif to == "left":
        if was == "left":
            raise ValueError(f"{name} is already marked as having left the network.")
        values.update(enroll_code_hash=None, enroll_expires_at=None)
        if chapter.get("token_hash"):
            values.update(revoked_token_hash=chapter["token_hash"], token_hash=None,
                          revoked_at=when, revoked_by=actor)
    elif to == "restore":
        if was not in ("suspended", "left"):
            raise ValueError(f"{name} is {STATUS_WORDS[was].lower()}; only a suspended chapter, "
                             "or one that has left, can be restored.")
        to = "active" if chapter.get("token_hash") else "enrolling"
    else:
        raise ValueError("That is not a status a chapter can be given.")
    values["status"] = to
    await store.update(chapter_id, values)
    return await _get(store, chapter_id), {"status": {"from": was, "to": to}}


# --- what chapters send ------------------------------------------------------------------


def _answer(chapter: dict[str, Any], heard: datetime) -> dict[str, Any]:
    """The fields every answer to a chapter carries (contract.ENDPOINTS)."""
    return {"apiVersion": contract.API_VERSION, "majors": list(contract.MAJORS),
            "chapter": {"name": chapter["name"], "abbreviation": chapter.get("abbreviation") or "",
                        "shortName": chapter.get("short_name") or "", "status": chapter["status"]},
            "heardAt": heard.isoformat()}


def _handshake(headers: Any) -> tuple[str, str, str]:
    get = (lambda k: (headers.get(k) or "").strip()) if headers is not None else (lambda k: "")
    return (get(contract.HEADER_VERSION), get(contract.HEADER_RELEASE),
            get(contract.HEADER_API) or "1.0")


async def enroll(store: Any, body: dict, headers: Any = None,
                 now: Optional[datetime] = None) -> dict[str, Any]:
    """Trade a one-time code for the chapter's token."""
    when = now or _now()
    code = clean_code(body.get("code") or "")
    if not code:
        raise Refused(400, "The request carries no enrollment code.")
    h = digest(code)
    chapter = await store.find("enroll_code_hash", h)
    if not chapter:
        used = await store.find("used_code_hash", h)
        if used:
            raise Refused(401, "This enrollment code has already been used. Ask the central "
                               "system's administrator for a new one.")
        raise Refused(401, "The central system does not know this enrollment code. Check it was "
                           "typed as issued, or ask the central system's administrator for a new one.")
    expires = chapter.get("enroll_expires_at")
    if expires is None or expires <= when:
        raise Refused(401, f"This enrollment code expired on {_date(expires)}. Ask the central "
                           "system's administrator for a new one.")
    token = new_token()
    if not await store.enroll(chapter["id"], h, digest(token), now=when):
        raise Refused(401, "This enrollment code has already been used. Ask the central "
                           "system's administrator for a new one.")
    version, release, api = _handshake(headers)
    await store.heard(chapter["id"], version, release, api, now=when)
    chapter = await store.get(chapter["id"])
    log.info("central services: %s enrolled (version %s)", chapter["name"], version or "unknown")
    return {**_answer(chapter, when), "token": token}


async def authenticate(store: Any, authorization: str, headers: Any = None,
                       now: Optional[datetime] = None) -> dict[str, Any]:
    """The chapter a request comes from, with its handshake recorded. Refused
    with 401 for a token that is not live and 403 for a suspended chapter, each
    in words that name the chapter's status."""
    when = now or _now()
    token = authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    if not token:
        raise Refused(401, "The request carries no chapter token. Enroll this application with "
                           "an enrollment code first.")
    h = digest(token)
    chapter = await store.find("token_hash", h)
    if not chapter:
        revoked = await store.find("revoked_token_hash", h)
        if revoked:
            raise Refused(401, f"The central system revoked this chapter's token on "
                               f"{_date(revoked.get('revoked_at'))}. {revoked['name']} is now "
                               f"listed as {STATUS_WORDS[revoked['status']]}. Ask the central "
                               "system's administrator for a new enrollment code.")
        raise Refused(401, "The central system does not know this chapter's token. Ask the "
                           "central system's administrator for a new enrollment code.")
    version, release, api = _handshake(headers)
    await store.heard(chapter["id"], version, release, api, now=when)
    if chapter["status"] == "suspended":
        raise Refused(403, f"{chapter['name']} is suspended at the central system, so its "
                           "requests are refused. Ask the central system's administrator.")
    return chapter


async def handshake(store: Any, chapter: dict[str, Any],
                    now: Optional[datetime] = None) -> dict[str, Any]:
    fresh = await store.get(chapter["id"]) or chapter
    return _answer(fresh, fresh.get("last_heard_at") or now or _now())


# --- what the page receives --------------------------------------------------------------


def enrollment_words(chapter: dict[str, Any], now: Optional[datetime] = None) -> str:
    """The enrollment state in words. No dates: the page shows each one in the
    reader's own time beside these words."""
    when = now or _now()
    if chapter.get("token_hash"):
        return "Enrolled."
    expires = chapter.get("enroll_expires_at")
    if chapter.get("enroll_code_hash") and expires and expires > when:
        return "An enrollment code is waiting to be used."
    if chapter.get("enroll_code_hash"):
        return "The enrollment code expired. Issue a new one."
    if chapter.get("revoked_at"):
        return "The token was revoked. Issue a new enrollment code."
    return "Not enrolled yet. Issue an enrollment code."


def public_chapter(chapter: dict[str, Any], now: Optional[datetime] = None) -> dict[str, Any]:
    """What the page receives: never a hash."""
    when = now or _now()
    expires = chapter.get("enroll_expires_at")
    return {
        "id": chapter["id"], "name": chapter["name"],
        "abbreviation": chapter.get("abbreviation") or "",
        "shortName": chapter.get("short_name") or "",
        "status": chapter["status"], "statusWords": STATUS_WORDS.get(chapter["status"], chapter["status"]),
        "appUrl": chapter.get("app_url") or "", "crmUrl": chapter.get("crm_url") or "",
        "supportContacts": chapter.get("support_contacts") or [],
        "createdAt": chapter.get("created_at"), "createdBy": chapter.get("created_by") or "",
        "updatedAt": chapter.get("updated_at"),
        "enrolled": bool(chapter.get("token_hash")), "enrolledAt": chapter.get("enrolled_at"),
        "codeWaiting": bool(chapter.get("enroll_code_hash") and expires and expires > when),
        "codeExpiresAt": expires if chapter.get("enroll_code_hash") else None,
        "revokedAt": chapter.get("revoked_at"), "revokedBy": chapter.get("revoked_by") or "",
        "enrollmentWords": enrollment_words(chapter, when),
        "lastVersion": chapter.get("last_version") or "",
        "lastReleaseTag": chapter.get("last_release_tag") or "",
        "lastApiVersion": chapter.get("last_api_version") or "",
        "apiRelation": (contract.relation(chapter["last_api_version"])
                        if chapter.get("last_api_version") else ""),
        "lastHeardAt": chapter.get("last_heard_at"),
    }
