"""Declining an assignment, with a reason — one rule, every reader.

Doug's rulings D1 to D9 (12-13-26). A mentor who is offered a client
(``CEngagement`` at *Pending Acceptance*) may decline it and must say why, in
their own words. Each decline is **one record** of ``CAssignmentDecline``: the
engagement, the mentor profile that declined, when, the reason and who pressed
the button. An engagement can be declined more than once, by different
mentors; every decline is kept. The application never edits and never deletes
one.

Every write goes through :func:`decline`:

1. the caller and the state are proved (the caller's own mentor profile is the
   engagement's mentor; the status is *Pending Acceptance*);
2. the decline record is written under the org-wide API key, so the Mentor Role
   needs no grant on the record type and the CRM cannot refuse the create as
   an unassigned record (root ``CLAUDE.md``, Assignment Permission);
3. the engagement's status is written **as the mentor**, the way Accept writes
   its status.

The mentor and the assigned users are never touched: an engagement's mentor
changes only through Assign and Reassign in Client Administration.

**One record per press.** A press that finds this mentor's decline of the
*current* assignment (:func:`current`) resumes instead of writing a second
record: a retry after a failed status write, a second click, a press from
another tab. A lock per engagement covers two requests arriving together in
one process.

Nothing here runs until the CRM has the record type (:func:`available`), so a
CRM without the change behaves exactly as before.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Iterable, Optional

from core.config import Settings, get_settings
from core.espo import EspoError

log = logging.getLogger("cbm_intake.assignment_declines")

ENTITY = "CAssignmentDecline"
ENGAGEMENT = "CEngagement"
STATUS_PENDING = "Pending Acceptance"
STATUS_DECLINED = "Assignment Declined"
#: The longest reason, in characters. Long enough for a full paragraph in the
#: mentor's own words, short enough to read in a list and to be recorded whole
#: in the action history (``core.history`` clips a recorded value at 2,000).
REASON_MAX = 2000
REASON_REQUIRED = ("Give your reason for declining. Staff read it when they "
                   "choose another mentor for this client.")
REASON_TOO_LONG = (f"Your reason is longer than {REASON_MAX:,} characters. "
                   "Shorten it, then decline again.")
NOT_AVAILABLE = "Declining an assignment is not set up on this system yet."
NOT_THE_MENTOR = ("Only the mentor this client was assigned to can decline the "
                  "assignment. Ask staff if the assignment needs to change.")
SELECT = ("id,name,reason,declinedAt,engagementId,engagementName,"
          "mentorProfileId,mentorProfileName,declinedById,declinedByName")
PAGE = 200          # the CRM refuses a larger page (root CLAUDE.md, maxSize)
MAX_ROWS = 4000     # the grid's marks; far past any chapter's count
_ID_BATCH = 80


class DeclineError(Exception):
    """A refusal the person can act on, in the page's own words."""


def now_crm() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def key_client(settings: Optional[Settings] = None) -> Any:
    """The org-wide key's CRM client, or None where there is none (a dry run
    has no CRM to hold a record type)."""
    from core.espo import EspoClient

    settings = settings or get_settings()
    if settings.espo_dry_run or not settings.espo_api_key:
        return None
    return EspoClient(settings.espo_base_url, settings.espo_api_key,
                      settings.request_timeout_seconds)


async def available(client: Any) -> bool:
    """Whether this CRM has the decline record type. Fails closed."""
    if client is None:
        return False
    try:
        fields = await client.metadata(f"entityDefs.{ENTITY}.fields")
    except Exception:  # noqa: BLE001 — unreadable is "not here"
        return False
    return isinstance(fields, dict) and "reason" in fields and "declinedAt" in fields


def clean_reason(text: Any) -> str:
    """The reason as it is stored: trimmed. Empty, or white space only, is
    refused in the words the page uses; so is one past the limit (never cut
    short, which would record words the mentor did not choose)."""
    reason = str(text or "").replace("\r\n", "\n").strip()
    if not reason:
        raise DeclineError(REASON_REQUIRED)
    if len(reason) > REASON_MAX:
        raise DeclineError(REASON_TOO_LONG)
    return reason


def _row(r: dict[str, Any], *, reason: bool = True) -> dict[str, Any]:
    out = {
        "id": r.get("id"),
        "engagementId": r.get("engagementId"),
        "mentorId": r.get("mentorProfileId"),
        "mentorName": r.get("mentorProfileName") or "",
        "declinedAt": r.get("declinedAt") or "",
        "declinedByName": r.get("declinedByName") or "",
    }
    if reason:
        out["reason"] = r.get("reason") or ""
    return out


def _newest_first(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(rows, key=lambda r: (r.get("declinedAt") or "", r.get("id") or ""), reverse=True)


async def _list(client: Any, where: list[dict[str, Any]], *, limit: int = MAX_ROWS) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while len(rows) < limit:
        page = (await client.list(ENTITY, where=where, select=SELECT, max_size=PAGE,
                                  offset=offset, order_by="declinedAt", order="desc")).get("list") or []
        rows.extend(page)
        if len(page) < PAGE:
            break
        offset += PAGE
    return rows


async def for_engagement(client: Any, engagement_id: str) -> list[dict[str, Any]]:
    """Every decline of one engagement, newest first, with the reason."""
    rows = await _list(client, [{"type": "equals", "attribute": "engagementId", "value": engagement_id}])
    return [_row(r) for r in _newest_first(rows)]


async def for_engagements(client: Any, engagement_ids: Iterable[str]) -> dict[str, list[dict[str, Any]]]:
    """Engagement id → its declines, newest first, without the reasons."""
    ids = [i for i in dict.fromkeys(engagement_ids) if i]
    out: dict[str, list[dict[str, Any]]] = {}
    for at in range(0, len(ids), _ID_BATCH):
        rows = await _list(client, [{"type": "in", "attribute": "engagementId",
                                     "value": ids[at:at + _ID_BATCH]}])
        for r in _newest_first(rows):
            out.setdefault(r.get("engagementId") or "", []).append(_row(r, reason=False))
    return out


async def for_mentor(client: Any, mentor_profile_id: str) -> list[dict[str, Any]]:
    rows = await _list(client, [{"type": "equals", "attribute": "mentorProfileId",
                                 "value": mentor_profile_id}])
    return [_row(r, reason=False) for r in _newest_first(rows)]


def current(declines: Iterable[dict[str, Any]], *, mentor_id: Optional[str],
            assigned_at: Any) -> Optional[dict[str, Any]]:
    """The decline of the engagement's CURRENT assignment, or None: the newest
    one by the engagement's present mentor, made at or after the assignment's
    stamp (Assign and Reassign both write ``engagementAssignedDate``, so an
    older decline by the same mentor belongs to an earlier assignment). An
    engagement with no stamp (assigned by hand in the CRM) counts any decline
    by its present mentor."""
    if not mentor_id:
        return None
    since = str(assigned_at or "").replace("T", " ")[:19]
    for d in _newest_first(declines):
        if d.get("mentorId") != mentor_id:
            continue
        if not since or (d.get("declinedAt") or "") >= since:
            return d
    return None


def decline_name(client_name: str, mentor_name: str, when: datetime) -> str:
    """The record's name as the CRM lists it."""
    day = f"{when:%b} {when.day}, {when.year}"
    return f"{client_name or 'Client'} — declined by {mentor_name or 'mentor'} — {day}"[:255]


_locks: dict[str, asyncio.Lock] = {}


async def decline(
    user_client: Any,
    key: Any,
    *,
    engagement_id: str,
    profile_id: Optional[str],
    user_id: str,
    reason: Any,
) -> dict[str, Any]:
    """Decline ``engagement_id`` for the signed-in mentor. See the module's
    words for the order and the one-record rule.

    Returns ``{"status": "ok", "from", "to", "declineId", "resumed", "already"}``
    when the decline stands, or ``{"status": "partial", "declineId", "message"}``
    when the record was written and the status write was refused: the next
    press resumes. Raises :class:`DeclineError` for a refusal (nothing
    written) and lets a CRM failure before the record is written through."""
    text = clean_reason(reason)
    if not await available(key):
        raise DeclineError(NOT_AVAILABLE)
    lock = _locks.setdefault(engagement_id, asyncio.Lock())
    try:
        async with lock:
            return await _decline(user_client, key, engagement_id, profile_id, user_id, text)
    finally:
        if not lock.locked():
            _locks.pop(engagement_id, None)


async def _decline(user_client: Any, key: Any, engagement_id: str, profile_id: Optional[str],
                   user_id: str, text: str) -> dict[str, Any]:
    # 1. The caller and the state, read as the mentor: their own CRM access is
    # the first proof, their mentor profile on the engagement the second.
    eng = await user_client.get(
        ENGAGEMENT, engagement_id,
        select="name,engagementStatus,mentorProfileId,mentorProfileName,engagementAssignedDate")
    if not profile_id or eng.get("mentorProfileId") != profile_id:
        raise DeclineError(NOT_THE_MENTOR)
    status = eng.get("engagementStatus")
    mine = current(await for_engagement(key, engagement_id), mentor_id=profile_id,
                   assigned_at=eng.get("engagementAssignedDate"))
    if status == STATUS_DECLINED and mine:
        # A second click, or a press from a page that had not caught up.
        return {"status": "ok", "from": STATUS_PENDING, "to": STATUS_DECLINED,
                "declineId": mine["id"], "resumed": False, "already": True}
    if status != STATUS_PENDING:
        raise DeclineError(
            f'This engagement is no longer "{STATUS_PENDING}"'
            f'{f" (it is now {status!r})" if status else ""} — refresh the list.')
    # 2. The record, once. A decline of this assignment already written (its
    # status write failed, or a second request) is the one this press means.
    resumed = mine is not None
    if mine:
        decline_id = mine["id"]
        text = mine.get("reason") or text   # the reason first given stands; never edited
    else:
        created = await key.create(ENTITY, {
            "name": decline_name(eng.get("name") or "", eng.get("mentorProfileName") or "",
                                 datetime.now(timezone.utc)),
            "reason": text,
            "declinedAt": now_crm(),
            "engagementId": engagement_id,
            "mentorProfileId": profile_id,
            "declinedById": user_id,
        })
        decline_id = created.get("id")
        log.info("engagement %s declined by profile %s: record %s", engagement_id, profile_id, decline_id)
    # 3. The status, as the mentor (the way Accept writes its status). The
    # mentor and the assigned users stay as they are.
    try:
        await user_client.update(ENGAGEMENT, engagement_id, {"engagementStatus": STATUS_DECLINED})
    except EspoError as exc:
        log.warning("engagement %s: decline %s written, status write failed: %s",
                    engagement_id, decline_id, exc)
        return {"status": "partial", "declineId": decline_id, "resumed": resumed,
                "message": ("Your reason was saved, but the engagement's status could not be "
                            f'changed to "{STATUS_DECLINED}". Press Decline the assignment again '
                            "to finish. Your reason will not be recorded twice.")}
    return {"status": "ok", "from": STATUS_PENDING, "to": STATUS_DECLINED,
            "declineId": decline_id, "resumed": resumed, "already": False, "reason": text}


# --- Client Management: what the declining mentor still sees ------------------


async def hide_declined(rows: list[dict[str, Any]], profile_id: Optional[str],
                        settings: Optional[Settings] = None) -> list[dict[str, Any]]:
    """Client Management's list without the engagements this mentor has
    declined and staff have not yet reassigned: no longer their client to act
    on. ``rows`` are raw engagement rows. One extra read, and only when a row
    is at *Assignment Declined* under this mentor; any failure leaves the list
    as it was."""
    held = [r for r in rows if r.get("engagementStatus") == STATUS_DECLINED
            and profile_id and r.get("mentorProfileId") == profile_id]
    if not held:
        return rows
    try:
        key = key_client(settings)
        if not await available(key):
            return rows
        by_eng: dict[str, list[dict[str, Any]]] = {}
        for d in await for_mentor(key, profile_id):
            by_eng.setdefault(d.get("engagementId") or "", []).append(d)
        gone = {r["id"] for r in held
                if current(by_eng.get(r["id"], []), mentor_id=profile_id,
                           assigned_at=r.get("engagementAssignedDate"))}
    except Exception as exc:  # noqa: BLE001 — the list never fails on this
        log.warning("declined engagements not hidden for profile %s: %s", profile_id, exc)
        return rows
    return [r for r in rows if r["id"] not in gone]


# --- Client Administration and Reminders --------------------------------------


async def mark_rows(key: Any, rows: list[dict[str, Any]]) -> bool:
    """Client Administration's grid rows each gain ``declinedBy``: who has
    declined THAT engagement and when, newest first (no reasons). Returns
    whether the record type is there. Best-effort: a failed read marks nothing."""
    if not await available(key):
        return False
    try:
        found = await for_engagements(key, [r.get("id") for r in rows])
    except EspoError as exc:
        log.warning("decline marks not read: %s", exc)
        return True
    for r in rows:
        r["declinedBy"] = found.get(r.get("id") or "", [])
    return True


async def detail_block(key: Any, engagement_id: str) -> dict[str, Any]:
    """The engagement pop-up's Declines section: ``{"available", "list"}``,
    newest first with the reason in full; ``"unreadable": True`` when the
    record type is there and the read failed, so the page can say so."""
    if not await available(key):
        return {"available": False, "list": []}
    try:
        return {"available": True, "list": await for_engagement(key, engagement_id)}
    except EspoError as exc:
        log.warning("declines of engagement %s not read: %s", engagement_id, exc)
        return {"available": True, "list": [], "unreadable": True}


async def waiting(user_client: Any, key: Any) -> list[dict[str, Any]]:
    """The engagements a mentor declined that staff have not yet reassigned,
    oldest decline first: at *Assignment Declined* (read as the staff member,
    so their own CRM access decides which), with a decline of the current
    assignment. ``[{"id", "name", "mentorName", "declinedAt", "declineId"}]``."""
    if not await available(key):
        return []
    engs: list[dict[str, Any]] = []
    offset = 0
    while True:
        page = (await user_client.list(
            ENGAGEMENT,
            where=[{"type": "equals", "attribute": "engagementStatus", "value": STATUS_DECLINED}],
            select="id,name,mentorProfileId,mentorProfileName,engagementAssignedDate",
            max_size=PAGE, offset=offset)).get("list") or []
        engs.extend(page)
        if len(page) < PAGE:
            break
        offset += PAGE
    if not engs:
        return []
    found = await for_engagements(key, [e["id"] for e in engs])
    out = []
    for e in engs:
        d = current(found.get(e["id"], []), mentor_id=e.get("mentorProfileId"),
                    assigned_at=e.get("engagementAssignedDate"))
        if d:
            out.append({"id": e["id"], "name": e.get("name") or "(unnamed engagement)",
                        "mentorName": d.get("mentorName") or e.get("mentorProfileName") or "",
                        "declinedAt": d.get("declinedAt") or "",
                        "declineId": d.get("id") or ""})
    out.sort(key=lambda r: r["declinedAt"])
    return out
