"""User-facing Communications operations (the session tools' endpoints).

CRM reads run **as the signed-in user** (their token, ACL-enforced) — like
every other sessions read. Gmail operations (search, send) impersonate ONLY
the signed-in user's own CBM mailbox, resolved from their CRM identity
(:func:`user_mailbox`) — never from request input. CRM *writes* that need
create/edit grants (storing an included/sent message, unlinking) go through
the intake API client, the same identity the sync worker uses.
"""

from __future__ import annotations
from core.branding import abbr

import asyncio
import logging
from typing import Any, Optional

from core import contact_details, long_lists
from core.config import Settings, get_settings
from core.espo import EspoError
from core.member_kinds import is_member_contact
from core.email_clean import hide_client_links
from core.gmail import GmailClient, SandboxAddressRefused, build_mime, parse_message

from . import crm
from .store import ACTION_EXCLUDE, ACTION_INCLUDE, CommsStore, make_comms_store
from .sync import ingest_message

log = logging.getLogger("cbm_intake.comms.service")

# Reverse link on each parent entity listing its conversations (spec §4.1).
PARENT_CONVERSATIONS_LINK = "conversations"

_PAGE = 200


class CommsError(Exception):
    """A user-visible failure (message is safe to show)."""


class OriginalGoneError(CommsError):
    """The message no longer exists in the source mailbox (View original)."""


# --- lazy singletons ---------------------------------------------------------

_store: Optional[CommsStore] = None
_sa_info: Optional[dict[str, Any]] = None

def _is_internal_address(address: str) -> bool:
    """Whether ``address`` belongs to one of this chapter's own mail domains
    (``COMMS_INTERNAL_DOMAINS``, default ``cbmentors.org``). Replaces three
    literal ``endswith("@cbmentors.org")`` checks that a chapter with its own
    Workspace would silently fail — found on the Lakeside rehearsal."""
    domain = (address or "").rsplit("@", 1)[-1].strip().lower()
    return bool(domain) and domain in {
        d.lower() for d in get_settings().comms_internal_domains_list
    }



def get_store(settings: Settings) -> Optional[CommsStore]:
    global _store
    if _store is None:
        _store = make_comms_store(settings)
    return _store


async def get_service_account(settings: Settings) -> Optional[dict[str, Any]]:
    """The Google service-account key (Email-Setup config first, env fallback),
    cached for the process lifetime."""
    global _sa_info
    if _sa_info is not None:
        return _sa_info
    from core.app_config import make_app_config_store
    from core.gmail import resolve_gmail_service_account

    google_cfg = None
    cfg_store = make_app_config_store(settings)
    if cfg_store is not None:
        try:
            google_cfg = await cfg_store.get_google_config()
        except Exception as exc:  # noqa: BLE001 — fall back to env
            log.warning("could not read Email-Setup config: %s", exc)
        finally:
            await cfg_store.dispose()
    _sa_info = resolve_gmail_service_account(settings, google_cfg)
    return _sa_info


async def gmail_for_user(
    settings: Settings, user_client: Any, user: dict[str, Any]
) -> GmailClient:
    """A Gmail client for the SIGNED-IN user's own mailbox — the subject rule.

    The mailbox comes from their linked ``CMentorProfile.cbmEmail`` (resolved
    through their own token, so it's their profile by ACL + assignment).
    """
    from sessions.service import resolve_manager_profile

    profile_id = await resolve_manager_profile(user_client, user["userId"])
    if not profile_id:
        raise CommsError(f"Your login isn't linked to a {abbr()} profile.")
    profile = await user_client.get(crm.MENTOR_PROFILE, profile_id, select="cbmEmail")
    mailbox = (profile.get("cbmEmail") or "").strip().lower()
    if not mailbox:
        raise CommsError(
            f"Your profile has no {abbr()} email address, so your mailbox can't be read."
        )
    sa_info = await get_service_account(settings)
    if sa_info is None:
        raise CommsError("The Gmail integration isn't configured.")
    return GmailClient(sa_info, mailbox, settings.request_timeout_seconds)


async def gmail_for_shared_mailbox(settings: Settings, mailbox: str) -> GmailClient:
    """A Gmail client for a SHARED mailbox (the /ops info@ channel) — same
    delegated stack, fixed subject from config instead of the user's profile.
    The mailbox must be a real Workspace user mailbox (not a group/alias)."""
    mailbox = (mailbox or "").strip().lower()
    if not mailbox:
        raise CommsError("No shared mailbox is configured.")
    sa_info = await get_service_account(settings)
    if sa_info is None:
        raise CommsError("The Gmail integration isn't configured.")
    return GmailClient(sa_info, mailbox, settings.request_timeout_seconds)


async def sender_mailbox(user_client: Any, user: dict[str, Any], settings: Settings) -> str:
    """The signed-in user's own chapter mailbox for personal outreach
    (prospect marketing ruling 120): their mentor profile's ``cbmEmail``,
    else their own User ``emailAddress`` when it is on ``MENTOR_EMAIL_DOMAIN``.
    The rule itself is :func:`comms.crm.user_mailbox`; this reads the two
    inputs through the user's own token. Raises :class:`CommsError` naming
    what is missing when neither applies — a Marketing Admin Team member
    usually has no mentor profile, which is why the user's address counts.
    The address must still be a real licensed mailbox for the Gmail
    delegation; the send reports a refusal there in its own words."""
    from sessions.service import resolve_user_mailbox

    user_id = user.get("userId") or ""
    profile_email = await resolve_user_mailbox(user_client, user_id)
    own = ""
    if not profile_email:
        try:
            me = await user_client.get("User", user_id, select="emailAddress")
            own = (me or {}).get("emailAddress") or ""
        except EspoError as exc:
            log.debug("own-user read for %s failed: %s", user_id, exc)
    mailbox = crm.user_mailbox(profile_email, own, settings.mentor_email_domain)
    if not mailbox:
        raise CommsError(
            f"There is no chapter mailbox on your profile or your user: your login has no {abbr()} "
            f"profile with a {abbr()} email address, and your own address is not on "
            f"{settings.mentor_email_domain}. Ask {abbr()} staff to add one."
        )
    return mailbox


# --- reads (as the user) -------------------------------------------------------

_CONV_SELECT = (
    "name,conversationStatus,summary,actionItems,keyTopics,"
    "firstMessageAt,lastMessageAt,messageCount,participants"
)


def _conversation_rows(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Map a CConversation list envelope to the API row shape, newest first."""
    rows = [
        {
            "id": c["id"],
            "subject": c.get("name"),
            "status": c.get("conversationStatus"),
            "summary": c.get("summary"),
            "actionItems": [
                a for a in (c.get("actionItems") or "").split("\n") if a.strip()
            ],
            "keyTopics": [
                t.strip() for t in (c.get("keyTopics") or "").split(",") if t.strip()
            ],
            "participants": c.get("participants"),
            "messageCount": c.get("messageCount"),
            "firstMessageAt": c.get("firstMessageAt"),
            "lastMessageAt": c.get("lastMessageAt"),
        }
        for c in data.get("list", [])
    ]
    rows.sort(key=lambda r: r.get("lastMessageAt") or "", reverse=True)
    return rows


async def list_conversations(
    user_client: Any, parent_entity: str, parent_id: str
) -> list[dict[str, Any]]:
    data = await user_client.list_related(
        parent_entity, parent_id, PARENT_CONVERSATIONS_LINK,
        select=_CONV_SELECT, max_size=_PAGE,
    )
    return _conversation_rows(data)


# The Contact side of the CConversation.contacts many-to-many — EspoCRM
# auto-prefixed the custom link on the built-in Contact entity (see
# cconversation-entity.md). Probe-verified live on crm-test 2026-07-23.
CONTACT_CONVERSATIONS_LINK = "cConversations"


async def list_contact_conversations(
    user_client: Any, contact_id: str
) -> list[dict[str, Any]]:
    """Every conversation linked to ONE Contact (the View Contact page read).
    Callers apply their own visibility filter (e.g. only-my-conversations)."""
    data = await user_client.list_related(
        "Contact", contact_id, CONTACT_CONVERSATIONS_LINK,
        select=_CONV_SELECT, max_size=_PAGE,
    )
    return _conversation_rows(data)


# A conversation the user has NEVER opened counts as unread only when its last
# message is this recent — without the window, day one would bold a year of
# history. Opening a thread (or "Mark all read") stamps it read permanently.
_NEVER_SEEN_UNREAD_DAYS = 30


def _parse_crm_stamp(value: Any) -> Optional[Any]:
    """EspoCRM datetime string ("YYYY-MM-DD HH:MM:SS", UTC) -> aware datetime."""
    from datetime import datetime, timezone

    try:
        return datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S").replace(
            tzinfo=timezone.utc
        )
    except (ValueError, TypeError):
        return None


async def enrich_conversation_rows(
    user_client: Any, store: Any, username: str, rows: list[dict[str, Any]]
) -> None:
    """Stamp each conversation row with ``unread`` + ``awaitingReply`` +
    ``bounced``.

    - ``awaitingReply``: the conversation's LAST message is inbound — the ball
      is in the manager's court. CCommunication is read in batches of
      conversations (newest-first, capped), never one query per row.
    - ``bounced``: that last inbound message is a delivery-status bounce — the
      manager's send did NOT arrive (rendered as "delivery failed", §3.4).
    - ``unread``: the last message is newer than this user's read stamp
      (conversation_seen); a never-opened conversation counts as unread only
      inside the recent window above.

    Pure decoration: a batch that fails leaves its own rows unstamped (the
    keys default False), and nothing here ever breaks the listing."""
    if not rows:
        return
    from datetime import datetime, timedelta, timezone

    from core.gmail import looks_like_bounce

    for r in rows:
        r.setdefault("unread", False)
        r.setdefault("awaitingReply", False)
        r.setdefault("bounced", False)
    ids = [r["id"] for r in rows]

    async def newest_messages(part: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        # Newest-first, paged at EspoCRM's hard 200-per-page cap (a larger
        # maxSize is a 403 that silently killed this whole enrichment — found
        # live 2026-07-22); stop as soon as every listed conversation has its
        # newest message, bounded so a page of long threads can't spin.
        wanted = len(part[0]["value"])
        last_message: dict[str, dict[str, Any]] = {}
        offset = 0
        for _ in range(3):
            data = await user_client.list(
                crm.COMMUNICATION,
                where=part,
                select=f"{crm.CONVERSATION_FK},direction,sentAt,fromAddress,name",
                order_by="sentAt",
                order="desc",
                max_size=200,
                offset=offset,
            )
            batch = data.get("list", [])
            for m in batch:
                cid = m.get(crm.CONVERSATION_FK)
                if cid and cid not in last_message:
                    last_message[cid] = m
            if len(last_message) >= wanted or len(batch) < 200:
                break
            offset += 200
        return last_message

    try:
        # A grid's conversations can number hundreds, too many for one web
        # address (#162: HTTP 414 took every mark off the grid). The most
        # recent go together, so a busy thread never crowds out a quiet one.
        recent = sorted(rows, key=lambda r: r.get("lastMessageAt") or "", reverse=True)
        last_message: dict[str, dict[str, Any]] = {}
        for found in await long_lists.over_parts(
            [{"type": "in", "attribute": crm.CONVERSATION_FK, "value": [r["id"] for r in recent]}],
            newest_messages, keep_going="awaiting-reply enrichment",
        ):
            last_message.update(found)
        for r in rows:
            m = last_message.get(r["id"])
            if not m or (m.get("direction") or "") != "Inbound":
                continue
            # A bounce as the newest message = the manager's send did NOT
            # arrive — "delivery failed", never "reply owed" (§3.4).
            if looks_like_bounce(m.get("fromAddress") or "", m.get("name") or ""):
                r["bounced"] = True
            else:
                r["awaitingReply"] = True
    except Exception as exc:  # noqa: BLE001 — decoration only
        log.warning("awaiting-reply enrichment failed: %s", exc)
    try:
        seen = await store.seen_map(username, ids) if store else {}
        window_start = datetime.now(timezone.utc) - timedelta(
            days=_NEVER_SEEN_UNREAD_DAYS
        )
        for r in rows:
            last_at = _parse_crm_stamp(r.get("lastMessageAt"))
            if last_at is None:
                continue
            seen_at = seen.get(r["id"])
            r["unread"] = (
                last_at > window_start if seen_at is None else last_at > seen_at
            )
    except Exception as exc:  # noqa: BLE001 — decoration only
        log.warning("unread enrichment failed: %s", exc)


async def record_unread_map(
    user_client: Any,
    store: Any,
    username: str,
    pairs: list[tuple[str, str]],
) -> dict[str, dict[str, Any]]:
    """Per-record unread/awaiting counts for a set of records (§4.2 — the grid
    chips, the portal badge, the daily digest).

    ``pairs`` = ``[(parent_entity, record_id), ...]``. Returns
    ``{record_id: {"unread": N, "awaiting": bool, "conversations": M}}``. Each
    record's conversations are read concurrently, then the WHOLE set is enriched
    in one pass (the batched last-direction + seen-map read) and aggregated
    back per record. Pure decoration: a record whose read fails contributes
    zeroes; an enrichment failure leaves everything at zero. Never raises."""
    import asyncio

    if not pairs:
        return {}

    async def _one(entity: str, rid: str) -> tuple[str, list[dict[str, Any]]]:
        try:
            rows = await list_conversations(user_client, entity, rid)
        except Exception as exc:  # noqa: BLE001 — one record never sinks the map
            log.warning("record_unread_map: %s/%s read failed: %s", entity, rid, exc)
            return rid, []
        return rid, rows

    results = await asyncio.gather(*(_one(e, r) for e, r in pairs))
    conv_by_id: dict[str, dict[str, Any]] = {}
    rec_conv_ids: dict[str, set[str]] = {}
    for rid, rows in results:
        ids = rec_conv_ids.setdefault(rid, set())
        for row in rows:
            conv_by_id.setdefault(row["id"], row)
            ids.add(row["id"])
    await enrich_conversation_rows(user_client, store, username, list(conv_by_id.values()))
    out: dict[str, dict[str, Any]] = {}
    for rid, cids in rec_conv_ids.items():
        unread = sum(1 for cid in cids if conv_by_id.get(cid, {}).get("unread"))
        awaiting = any(conv_by_id.get(cid, {}).get("awaitingReply") for cid in cids)
        out[rid] = {"unread": unread, "awaiting": awaiting, "conversations": len(cids)}
    return out


_MSG_SELECT = (
    "name,direction,sentAt,fromAddress,fromName,toAddresses,ccAddresses,"
    "snippet,bodyCleaned,gmailThreadId,gmailMessageId,sourceMailbox,rfcMessageId"
)


async def get_conversation(
    user_client: Any,
    conversation_id: str,
    *,
    store: Any = None,
    parent_entity: Optional[str] = None,
    parent_id: Optional[str] = None,
) -> dict[str, Any]:
    """The thread payload. With a record context (``parent_entity`` +
    ``parent_id`` + ``store``), each message also carries its ``attachments``
    ledger rows for THAT record — the thread view's chips (§3.1)."""
    from core.gmail import looks_like_bounce

    conv = await user_client.get(crm.CONVERSATION, conversation_id, select=_CONV_SELECT)
    msgs = await user_client.list(
        crm.COMMUNICATION,
        where=[{"type": "equals", "attribute": crm.CONVERSATION_FK, "value": conversation_id}],
        select=_MSG_SELECT,
        max_size=_PAGE,
        order_by="sentAt",
    )
    messages = [
        {
            "id": m["id"],
            "direction": m.get("direction"),
            "sentAt": m.get("sentAt"),
            "from": m.get("fromName") or m.get("fromAddress"),
            "fromAddress": m.get("fromAddress"),
            "to": m.get("toAddresses"),
            "cc": m.get("ccAddresses"),
            "subject": m.get("name"),
            "bodyHtml": hide_client_links(m.get("bodyCleaned")),
            "gmailMessageId": m.get("gmailMessageId"),
            "sourceMailbox": m.get("sourceMailbox"),
            "rfcMessageId": m.get("rfcMessageId"),
            # A delivery-status bounce renders as a red "Delivery failed"
            # card instead of an ordinary received message (§3.4).
            "bounce": (
                m.get("direction") == "Inbound"
                and looks_like_bounce(m.get("fromAddress") or "", m.get("name") or "")
            ),
        }
        for m in msgs.get("list", [])
    ]
    if store is not None and parent_entity and parent_id:
        try:
            by_rfc = await store.attachments_for_record(
                parent_entity, parent_id,
                [m["rfcMessageId"] for m in messages if m.get("rfcMessageId")],
            )
            for m in messages:
                rows = by_rfc.get(m.get("rfcMessageId") or "") or []
                if rows:
                    m["attachments"] = [
                        {
                            "filename": a.get("filename"),
                            "status": a.get("status"),
                            "documentId": a.get("documentId"),
                            "size": a.get("size"),
                            "mimeType": a.get("mimeType"),
                        }
                        for a in rows
                    ]
        except Exception as exc:  # noqa: BLE001 — chips are decoration
            log.warning("attachment chip lookup failed: %s", exc)
    return {
        "id": conversation_id,
        "subject": conv.get("name"),
        "status": conv.get("conversationStatus"),
        "summary": conv.get("summary"),
        "actionItems": [a for a in (conv.get("actionItems") or "").split("\n") if a.strip()],
        "keyTopics": [t.strip() for t in (conv.get("keyTopics") or "").split(",") if t.strip()],
        "messages": messages,
    }


# --- View original (§3.2) ----------------------------------------------------

_ORIGINAL_SELECT = (
    "name,direction,sentAt,fromAddress,fromName,toAddresses,ccAddresses,"
    "gmailThreadId,gmailMessageId,sourceMailbox,rfcMessageId"
)


async def _original_comm(
    settings: Settings, user_client: Any, communication_id: str
) -> tuple[dict[str, Any], GmailClient]:
    """The stored message row (read AS THE USER — the same ACL gate as the
    thread read) and a Gmail client for its SOURCE mailbox. The source-mailbox
    fetch runs under the service delegation regardless of the viewer (Doug's
    ruling: any viewer entitled to the record sees the full original —
    consistent with the conversation already being shared on the record)."""
    comm = await user_client.get(
        crm.COMMUNICATION, communication_id, select=_ORIGINAL_SELECT
    )
    mailbox = (comm.get("sourceMailbox") or "").strip().lower()
    gmail_id = comm.get("gmailMessageId") or ""
    if not mailbox or not gmail_id:
        raise CommsError(
            "This message's Gmail original isn't tracked, so it can't be shown."
        )
    return comm, await gmail_for_shared_mailbox(settings, mailbox)


async def get_original(
    settings: Settings,
    user_client: Any,
    communication_id: str,
    *,
    cid_base: str,
    acting_user: str = "",
) -> dict[str, Any]:
    """The complete original message, formatting intact, for the in-app
    viewer: sanitized original HTML (``cid:`` inline images rewritten to the
    companion endpoint at ``cid_base``), headers, and the attachment parts.
    Every access is provenance-logged (§3.4 trust note)."""
    from core.email_clean import _text_to_html, sanitize_original_html
    from core.gmail import MessageGoneError, parse_message

    comm, gmail = await _original_comm(settings, user_client, communication_id)
    log.info(
        "original view: %s/%s fetched for %s (communication %s)",
        gmail.mailbox, comm.get("gmailMessageId"), acting_user or "?",
        communication_id,
    )
    try:
        raw = await gmail.get_message(comm["gmailMessageId"])
    except MessageGoneError:
        raise OriginalGoneError(
            "The original message no longer exists in the source mailbox."
        )
    finally:
        await gmail.aclose()
    parsed = parse_message(raw)
    html = parsed.body_html or _text_to_html(parsed.body_text or "")
    return {
        "id": communication_id,
        "subject": parsed.subject or comm.get("name"),
        "from": parsed.from_name or parsed.from_address,
        "fromAddress": parsed.from_address,
        "to": ", ".join(parsed.to_addresses),
        "cc": ", ".join(parsed.cc_addresses),
        "sentAt": parsed.sent_at or comm.get("sentAt"),
        "bodyHtml": sanitize_original_html(html, cid_base=cid_base),
        "attachments": [
            {
                "filename": a.filename,
                "mimeType": a.mime_type,
                "size": a.size,
                "inline": not a.is_attachment,
            }
            for a in parsed.attachments
        ],
    }


async def get_original_part(
    settings: Settings,
    user_client: Any,
    communication_id: str,
    content_id: str,
    *,
    acting_user: str = "",
) -> dict[str, Any]:
    """One inline part's bytes by Content-ID — the ``cid:`` subresource behind
    the View original render. Same ACL gate + provenance logging as the
    original itself."""
    from core.gmail import MessageGoneError, parse_message

    comm, gmail = await _original_comm(settings, user_client, communication_id)
    wanted = (content_id or "").strip().strip("<>").strip()
    try:
        try:
            raw = await gmail.get_message(comm["gmailMessageId"])
        except MessageGoneError:
            raise OriginalGoneError(
                "The original message no longer exists in the source mailbox."
            )
        parsed = parse_message(raw)
        part = next(
            (a for a in parsed.attachments if a.content_id == wanted), None
        )
        if part is None:
            raise CommsError("That inline image isn't part of this message.")
        log.info(
            "original cid fetch: %s/%s part %s for %s",
            gmail.mailbox, comm.get("gmailMessageId"), wanted, acting_user or "?",
        )
        data = await gmail.get_attachment(parsed.gmail_id, part.attachment_id)
    finally:
        await gmail.aclose()
    return {"data": data, "mime_type": part.mime_type or "application/octet-stream"}


# --- Forward with attachments (§4.1) -----------------------------------------


async def list_forward_attachments(
    settings: Settings, user_client: Any, communication_id: str, *, acting_user: str = "",
) -> list[dict[str, Any]]:
    """The REAL (non-inline) attachments of a stored message — the chips the
    forward compose pre-fills. Each: ``{filename, mimeType, size, partIndex}``.
    ``partIndex`` is the durable per-attachment key (stable for a stored
    message, unlike Gmail's regenerable attachmentId). Same ACL gate +
    provenance logging as View original."""
    from core.gmail import MessageGoneError, parse_message

    comm, gmail = await _original_comm(settings, user_client, communication_id)
    try:
        try:
            raw = await gmail.get_message(comm["gmailMessageId"])
        except MessageGoneError:
            raise OriginalGoneError(
                "The message being forwarded no longer exists in the source mailbox."
            )
        parsed = parse_message(raw)
    finally:
        await gmail.aclose()
    log.info(
        "forward attachments listed: %s/%s for %s (communication %s)",
        gmail.mailbox, comm.get("gmailMessageId"), acting_user or "?", communication_id,
    )
    return [
        {
            "filename": a.filename or "attachment",
            "mimeType": a.mime_type,
            "size": a.size,
            "partIndex": a.part_index,
        }
        for a in parsed.real_attachments
    ]


async def fetch_forward_attachment(
    settings: Settings,
    user_client: Any,
    communication_id: str,
    part_index: int,
    *,
    acting_user: str = "",
) -> tuple[str, str, bytes]:
    """One forwarded attachment's ``(filename, content_type, bytes)`` fetched
    live from the source mailbox at send time (service delegation). Keyed by
    ``part_index`` so a regenerated Gmail attachmentId can't misresolve. Raises
    :class:`CommsError`/:class:`OriginalGoneError` so the send BLOCKS rather
    than dropping an attachment (ET-131)."""
    from core.gmail import MessageGoneError, parse_message

    comm, gmail = await _original_comm(settings, user_client, communication_id)
    try:
        try:
            raw = await gmail.get_message(comm["gmailMessageId"])
        except MessageGoneError:
            raise OriginalGoneError(
                "The message being forwarded no longer exists in the source mailbox."
            )
        parsed = parse_message(raw)
        part = next(
            (a for a in parsed.real_attachments if a.part_index == part_index), None
        )
        if part is None:
            raise CommsError("That attachment is no longer part of the forwarded message.")
        data = await gmail.get_attachment(parsed.gmail_id, part.attachment_id)
    finally:
        await gmail.aclose()
    log.info(
        "forward attachment fetched: %s/%s part %s for %s",
        gmail.mailbox, comm.get("gmailMessageId"), part_index, acting_user or "?",
    )
    return (
        part.filename or "attachment",
        part.mime_type or "application/octet-stream",
        data,
    )


# --- curation ---------------------------------------------------------------


async def exclude_conversation(
    user_client: Any,
    store: CommsStore,
    parent_entity: str,
    parent_id: str,
    conversation_id: str,
    username: str,
) -> None:
    """Hide a conversation from this record (record-level, shared): unlink in
    the CRM, then persist the exclusion so the sync never re-links it.

    Contract (P2, reliability review 2026-07-17 + decision D5): the unlink runs
    FIRST, **as the signed-in user** (their ACL applies and Espo history
    records them — like every other staff write), and only a successful unlink
    records the durable override. A failed unlink raises :class:`EspoError`
    (the router maps it to a readable 403/502) with NOTHING recorded, so the
    conversation stays visible — the old order recorded the override even when
    the unlink failed, leaving "hidden in the app, still linked in the CRM"
    with nothing retrying. A store failure AFTER the unlink raises
    :class:`CommsError`; until the user retries, the sync may re-link the
    conversation (it stays visible), which converges on retry.
    """
    if parent_entity == "Contact":
        # A View Contact page "Remove": detach the conversation from the one
        # contact (the contacts many-to-many), not from any parent record.
        link = crm.CONTACTS_LINK
    else:
        link = crm.PARENT_LINKS.get(parent_entity)
    if link:
        await user_client.unrelate(crm.CONVERSATION, conversation_id, link, parent_id)
    try:
        await store.set_override(
            parent_entity, parent_id, conversation_id, ACTION_EXCLUDE, username
        )
    except Exception as exc:
        log.warning(
            "exclude override write failed for %s on %s/%s: %s",
            conversation_id, parent_entity, parent_id, exc,
        )
        raise CommsError(
            "The conversation was unlinked in the CRM, but the hide could not "
            "be recorded — it may reappear after the next sync. Hide it again "
            "to finish."
        )


async def search_mailbox(gmail: GmailClient, query: str) -> list[dict[str, Any]]:
    """Live search of the signed-in user's own mailbox (thread-level rows)."""
    page = await gmail.list_messages(query, max_results=25)
    threads: dict[str, dict[str, Any]] = {}
    for ref in page.get("messages", []) or []:
        if len(threads) >= 10:
            break
        raw = await gmail.get_message(ref["id"])
        parsed = parse_message(raw)
        row = threads.setdefault(
            parsed.thread_id,
            {
                "gmailThreadId": parsed.thread_id,
                "subject": parsed.subject,
                "from": parsed.from_name or parsed.from_address,
                "date": parsed.sent_at,
                "snippet": parsed.snippet,
                "messageCount": 0,
            },
        )
        row["messageCount"] += 1
        if parsed.sent_at > (row["date"] or ""):
            row["date"] = parsed.sent_at
    return sorted(threads.values(), key=lambda r: r["date"] or "", reverse=True)


async def _record_ref(
    client: Any, cfg: Any, parent_id: str, parent_name: str = ""
) -> crm.RecordRef:
    """A RecordRef for ONE record (contacts + addresses), for targeted ingest."""
    ref = crm.RecordRef(entity=cfg.parent_entity, id=parent_id, name=parent_name)
    contacts = await client.list_related(
        cfg.parent_entity, parent_id, cfg.parent_contacts_link,
        select="name,emailAddress", max_size=_PAGE,
    )
    rows = contacts.get("list", []) or []
    base: dict[str, set[str]] = {}
    for c in rows:
        ref.contact_ids.add(c["id"])
        base[c["id"]] = set(crm._contact_addresses(c))
        for addr in crm._contact_addresses(c):
            ref.addresses.add(addr)
            ref.contact_by_address.setdefault(addr, c["id"])
    if rows and contact_details.enabled():
        # CONTACT_ALL_ADDRESSES (#136): a list read returns each contact's
        # primary address only, so every further address takes one single
        # read per contact. Added after the primaries, so a primary keeps its
        # own contact where two contacts hold one address. Best-effort: a
        # contact that cannot be read keeps its primary.
        fulls = await asyncio.gather(
            *(contact_details.read_lists(client, c["id"]) for c in rows),
            return_exceptions=True,
        )
        for c, full in zip(rows, fulls):
            if isinstance(full, BaseException):
                log.warning("record ref: contact %s addresses unreadable: %s", c["id"], full)
                continue
            for addr in crm._contact_addresses(full):
                base[c["id"]].add(addr)
                ref.addresses.add(addr)
                ref.contact_by_address.setdefault(addr, c["id"])
    if rows:
        await _apply_details(ref, {c["id"]: c.get("name") or "" for c in rows}, base)
    return ref


def _detail_system(settings: Optional[Settings] = None) -> Any:
    """The organisation-wide key's client, which reads Contact Detail (None
    in dry-run mode). Through the engine's own function, so a test and a
    local copy put one CRM kept in memory in its place."""
    return contact_details.system_client(settings)


async def _details_active(system: Any) -> bool:
    """``CONTACT_DETAILS`` is on and this CRM has the record type. Never
    raises: where it cannot tell, the caller does what it did before."""
    try:
        return await contact_details.active(system)
    except Exception as exc:  # noqa: BLE001
        log.warning("contact details unavailable: %s", exc)
        return False


async def _apply_details(ref: crm.RecordRef, names: dict[str, str],
                         base: dict[str, set[str]]) -> None:
    """CONTACT_DETAILS (#136, task 7) on a single-record reference: only the
    record's ACTIVE contacts stay on it; their current addresses may be
    written to (``sendable``); their ended ones are matched and never
    written to; a former contact's addresses move to ``former``.

    ``ref`` arrives holding every linked contact (``names``: id -> name)
    with the addresses the built-in fields gave (``base``: task 1's, or the
    primary alone). Best-effort: where no history is kept, or the entries
    cannot be read (logged), it is left exactly so."""
    if not contact_details.on():
        return
    try:
        system = _detail_system()
        if system is None or not await contact_details.available(system):
            return
        entries = await crm.mail_entries(system, names)
    except Exception as exc:  # noqa: BLE001 — the send and the ingest still run
        log.warning("record ref %s/%s: contact details unreadable (%s); every linked "
                    "contact is treated as active", ref.entity, ref.id, exc)
        return
    contacts: set[str] = set()
    sendable: set[str] = set()
    matched: set[str] = set()
    by_address: dict[str, str] = {}
    former: dict[str, tuple[str, str]] = {}
    ended: dict[str, str] = {}
    for cid in names:
        # On a Contact's own reference no entry names the "record", so the
        # contact is active and only its addresses are sorted.
        mail = crm.contact_mail(ref.entity, ref.id, cid, base.get(cid, ()), entries.get(cid, []))
        for address in mail.refused:
            ended.setdefault(address, names[cid])
        if not mail.active:
            for address in mail.current | mail.ended:
                former[address] = (mail.until, cid)
            continue
        contacts.add(cid)
        sendable |= mail.current
        matched |= mail.current | mail.ended
        # A current holder is the address's contact before an ended one.
        for address in sorted(mail.current):
            by_address[address] = cid
        for address in sorted(mail.ended):
            by_address.setdefault(address, cid)
    ref.contact_ids, ref.addresses, ref.sendable = contacts, matched, sendable
    ref.contact_by_address = {a: by_address[a] for a in matched}
    ref.former = {a: v for a, v in former.items() if a not in matched}
    ref.ended_addresses = {a: n for a, n in ended.items() if a not in sendable}


async def contact_ref(client: Any, contact_id: str) -> crm.RecordRef:
    """A RecordRef for ONE Contact (the View Contact page scope): the ingest
    links the conversation to the contact via the ``contacts`` many-to-many
    and to NO parent record, and the contact's own addresses are the
    known-recipient allowlist. Where a history of contact details is kept
    (#136) the allowlist is the contact's CURRENT addresses; an ended one
    still matches incoming mail and is never written to."""
    contact = await client.get(
        "Contact", contact_id, select="name,emailAddress,emailAddressData"
    )
    ref = crm.RecordRef(
        entity="Contact", id=contact_id, name=contact.get("name") or ""
    )
    ref.contact_ids.add(contact_id)
    for addr in crm._contact_addresses(contact):
        ref.addresses.add(addr)
        ref.contact_by_address.setdefault(addr, contact_id)
    await _apply_details(ref, {contact_id: contact.get("name") or ""},
                         {contact_id: set(ref.addresses)})
    return ref


# --- an ended address is never written to (#136, CD4) --------------------------

def ended_address_words(ended: dict[str, str]) -> str:
    """The refusal, in words, for the composer's own message place. One
    sentence per address, so each names its person."""
    lines = []
    for address, name in ended.items():
        who = f" of {name}" if name else ""
        lines.append(f"{address} is an ended email address{who}.")
    many = len(lines) > 1
    return (" ".join(lines) + " Nothing is sent to an ended address. Choose a current address "
            + ("for each person, or remove these addresses." if many
               else "for this person, or remove this address."))


async def ended_recipients(ref: Optional[crm.RecordRef], addresses: list[str]) -> dict[str, str]:
    """Which of ``addresses`` are ENDED: address -> the name of the contact
    who held it ("" where not known). By CD4 an address is ended only where
    no contact holds it as current; the engine's lookup says so for the
    whole CRM in one list read. Where that read fails (logged) or no
    history is kept, the answer is what the record's own contacts say
    (``ref.ended_addresses``), which is empty where nothing was read."""
    known = dict(ref.ended_addresses) if ref is not None else {}
    fallback = {a: known[a] for a in addresses if a in known}
    if not addresses or not contact_details.on():
        return fallback
    try:
        system = _detail_system()
        if system is None:
            return fallback
        held = await contact_details.lookup_many(system, emails=addresses)
    except Exception as exc:  # noqa: BLE001 — the record's own answer stands
        log.warning("ended-address check failed (%s); using the record's own contacts", exc)
        return fallback
    out: dict[str, str] = {}
    for address in addresses:
        entries = held.get(contact_details.email_key(address)) or []
        if entries and not any(e["current"] for e in entries):
            out[address] = entries[0].get("contactName") or known.get(address, "")
    return out


async def offer_addresses(system: Any, rows: list[dict[str, Any]]) -> None:
    """The addresses the composer offers for each contact row (#136, task 7,
    CD1): where a contact holds more than one CURRENT address, the row gains
    ``emails``, a list of ``{"address", "label", "primary"}``, the primary
    first. An ended address is never in it. A person picks; nothing here
    picks by label.

    ``rows`` are a record's contacts, as read (``id``, ``emailAddress``) or
    as a page receives them (``id``, ``email``), and are changed in place. One list read for all of them. Best-effort: with
    the switch off, no history kept, or a failed read (logged), no row is
    changed and the composer offers the primary address alone, as before."""
    ids = [r["id"] for r in rows if r.get("id")]
    if not ids or system is None or not await _details_active(system):
        return
    try:
        entries = await crm.mail_entries(system, ids)
    except Exception as exc:  # noqa: BLE001 — the composer still opens
        log.warning("composer addresses: contact details unreadable (%s); offering "
                    "each contact's primary address only", exc)
        return
    for row in rows:
        primary = contact_details.email_key(row.get("emailAddress") or row.get("email"))
        current = sorted(
            (e for e in entries.get(row.get("id"), [])
             if e["kind"] == contact_details.KIND_EMAIL and e["current"] and e["value"]),
            key=lambda e: (e["startDate"] or "", e["createdAt"]))
        offered: dict[str, dict[str, Any]] = {}
        # CD13: a primary whose planned end has come is not offered, though
        # the built-in field holds it until the nightly check has run.
        arrived = {contact_details.email_key(e["value"]) for e in entries.get(row.get("id"), [])
                   if e["kind"] == contact_details.KIND_EMAIL and contact_details.awaiting_check(e)}
        gone = primary in arrived
        if gone:
            primary = ""
        if primary:
            offered[primary] = {"address": primary, "label": "", "primary": True}
        for entry in current:
            address = contact_details.email_key(entry["value"])
            item = offered.setdefault(address, {"address": address, "label": "", "primary": False})
            item["label"] = item["label"] or entry["label"]
            if not primary and entry["primary"]:
                item["primary"] = True
        if len(offered) > 1 or (gone and offered):
            row["emails"] = sorted(offered.values(), key=lambda i: not i["primary"])


async def include_thread(
    *,
    settings: Settings,
    api_client: Any,
    store: CommsStore,
    gmail: GmailClient,
    cfg: Any = None,
    parent_id: str = "",
    gmail_thread_id: str,
    user: dict[str, Any],
    ref: Optional[crm.RecordRef] = None,
) -> Optional[str]:
    """Attach a mailbox thread to this record: ingest its messages (targeted —
    the record's contacts are force-matched) + persist the inclusion. Pass a
    pre-built ``ref`` (e.g. :func:`contact_ref`) to scope to something other
    than a ``cfg`` parent record; overrides key off ``(ref.entity, ref.id)``."""
    ref = ref or await _record_ref(api_client, cfg, parent_id)
    scope = crm.MailboxScope(
        mailbox=gmail.mailbox,
        manager_name=user.get("name") or "",
        owner_user_id=user.get("userId"),
        records=[ref],
    )
    thread = await gmail.get_thread(gmail_thread_id)
    conv_id: Optional[str] = None
    for raw in thread.get("messages", []) or []:
        parsed = parse_message(raw)
        # Force the match: an included thread belongs to this record even when
        # no known contact address appears on it.
        ref.addresses |= parsed.all_addresses
        result = await ingest_message(
            api_client, store, scope, parsed, settings=settings, gmail=gmail
        )
        conv_id = result or conv_id
    if conv_id:
        await store.set_override(
            ref.entity, ref.id, conv_id, ACTION_INCLUDE, user.get("userName", "")
        )
    return conv_id


# --- send ---------------------------------------------------------------------


async def user_signature(user_client: Any, user_id: str) -> str:
    """The signed-in user's email signature — ``Preferences.signature`` in
    EspoCRM (authored under Preferences → Email Signature, or via the
    /mentorprofile editor), sanitized for the compose editor. Gmail never
    appends its own signature to API-sent raw MIME, so the compose dialogs
    seed this into the body instead. Best-effort: any failure = "" — a
    signature must never break composing."""
    try:
        prefs = await user_client.get("Preferences", user_id)
    except Exception as exc:  # noqa: BLE001
        log.debug("signature read failed for %s: %s", user_id, exc)
        return ""
    sig = str(prefs.get("signature") or "")
    if not sig.strip():
        return ""
    from .templates import sanitize_template_html

    return sanitize_template_html(sig)


# One Gmail message tops out at 25 MB encoded; stay under it with headroom.
MAX_ATTACHMENT_TOTAL_BYTES = 20 * 1024 * 1024


async def resolve_attachments(
    user_client: Any, items: Optional[list[dict[str, Any]]]
) -> list[tuple[str, str, bytes]]:
    """Materialize compose attachments as ``(filename, content_type, bytes)``.

    Two shapes per item: ``{"espoId": …}`` — a template-attachment chip whose
    bytes live in EspoCRM and are downloaded NOW, at send time, as the acting
    user (ET-B3/ET-131); or ``{"filename", "contentType", "dataBase64"}`` — a
    file the user attached locally. ANY failure raises :class:`CommsError` so
    the send is blocked rather than going out without the attachment (ET-131).
    """
    import base64 as b64

    out: list[tuple[str, str, bytes]] = []
    total = 0
    for item in items or []:
        espo_id = (item.get("espoId") or "").strip()
        if espo_id:
            name = item.get("filename") or "attachment"
            try:
                meta = await user_client.get("Attachment", espo_id, select="name,type")
                name = meta.get("name") or name
                data, content_type = await user_client.download_attachment(espo_id)
                content_type = meta.get("type") or content_type
            except EspoError as exc:
                log.warning("template attachment %s download failed: %s", espo_id, exc)
                raise CommsError(
                    f"Couldn't fetch the template attachment \"{name}\" from the "
                    "CRM — the message was NOT sent. Remove the attachment or try again."
                )
        else:
            name = (item.get("filename") or "").strip() or "attachment"
            try:
                data = b64.b64decode(item.get("dataBase64") or "", validate=True)
            except Exception:
                raise CommsError(f"The attachment \"{name}\" didn't upload cleanly — re-attach it.")
            if not data:
                raise CommsError(f"The attachment \"{name}\" is empty — re-attach it.")
            content_type = item.get("contentType") or "application/octet-stream"
        total += len(data)
        if total > MAX_ATTACHMENT_TOTAL_BYTES:
            raise CommsError(
                "Attachments are too large — keep the total under "
                f"{MAX_ATTACHMENT_TOTAL_BYTES // (1024 * 1024)} MB per message."
            )
        out.append((name, content_type, data))
    return out


async def write_back_email(
    user_client: Any,
    *,
    subject: str,
    body_html: str,
    sender: str,
    to: list[str],
    cc: Optional[list[str]] = None,
    bcc: Optional[list[str]] = None,
    parent_type: Optional[str] = None,
    parent_id: Optional[str] = None,
    message_id: str = "",
) -> str:
    """Record the sent message as a native EspoCRM **Email** (status Sent) so
    it shows in the parent's History/Activities panel — created AS the acting
    user (ET-140/143). Raises on failure; callers surface a retry (ET-142)."""
    from datetime import datetime, timezone

    payload: dict[str, Any] = {
        "name": hide_client_links(subject) or "(no subject)",
        "status": "Sent",
        "from": sender,
        "to": ";".join(to),
        "body": hide_client_links(body_html),
        "isHtml": True,
        "dateSent": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        # sender attribution = createdBy — the record is created as the acting user
    }
    if cc:
        payload["cc"] = ";".join(cc)
    if bcc:
        payload["bcc"] = ";".join(bcc)
    if message_id:
        payload["messageId"] = f"<{message_id}>" if not message_id.startswith("<") else message_id
    if parent_type and parent_id:
        payload["parentType"] = parent_type
        payload["parentId"] = parent_id
    created = await user_client.create("Email", payload)
    return created.get("id") or ""


def _write_back_result(
    ok: bool, *, email_id: str = "", error: str = "",
    retry_payload: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """The ``writeBack`` block on a send response. On failure it carries the
    exact payload the retry endpoint replays — never silent (ET-142)."""
    if ok:
        return {"ok": True, "emailId": email_id}
    return {"ok": False, "error": error, "retryPayload": retry_payload or {}}


async def _reference_chain(
    api_client: Any, conversation_id: str, *, exclude: str = ""
) -> str:
    """The ``References`` header value for a reply: the conversation's message
    RFC ids in chronological order, angle-bracketed and space-joined, minus
    ``exclude`` (the immediate parent, which build_mime appends). Best-effort —
    any failure yields ``""`` (the pre-Phase-2 behavior)."""
    if not conversation_id:
        return ""
    try:
        rows = await api_client.list(
            crm.COMMUNICATION,
            where=[{"type": "equals", "attribute": crm.CONVERSATION_FK, "value": conversation_id}],
            select="rfcMessageId,sentAt",
            order_by="sentAt",
            max_size=_PAGE,
        )
    except Exception as exc:  # noqa: BLE001 — threading hint only
        log.warning("reference-chain lookup failed: %s", exc)
        return ""
    excl = (exclude or "").strip().strip("<>")
    seen: set[str] = set()
    ids: list[str] = []
    for m in rows.get("list", []):
        rid = (m.get("rfcMessageId") or "").strip().strip("<>")
        if not rid or rid == excl or rid in seen:
            continue
        seen.add(rid)
        ids.append(f"<{rid}>")
    return " ".join(ids)


async def send_message(
    *,
    settings: Settings,
    api_client: Any,
    store: CommsStore,
    gmail: GmailClient,
    cfg: Any = None,
    parent_id: str = "",
    user: dict[str, Any],
    to: list[str],
    subject: str,
    body_html: str,
    cc: Optional[list[str]] = None,
    bcc: Optional[list[str]] = None,
    reply_to_communication_id: Optional[str] = None,
    allow_unknown_recipients: bool = False,
    user_client: Optional[Any] = None,
    attachments: Optional[list[dict[str, Any]]] = None,
    ref: Optional[crm.RecordRef] = None,
) -> dict[str, Any]:
    """Send as the signed-in manager's own mailbox; the sent message is
    ingested immediately (write-through) so the tab shows it without waiting
    for the next sync — Message-ID dedup makes the sync's copy a no-op.

    Pass a pre-built ``ref`` (e.g. :func:`contact_ref`) instead of
    ``cfg``/``parent_id`` to scope the send to something other than a parent
    record; the include overrides then key off ``(ref.entity, ref.id)``."""
    to = [a.strip().lower() for a in to if a and a.strip()]
    cc = [a.strip().lower() for a in (cc or []) if a and a.strip()]
    bcc = [a.strip().lower() for a in (bcc or []) if a and a.strip()]
    # An address in To wins over a duplicate in Cc/Bcc (one copy per person).
    cc = [a for a in cc if a not in to]
    bcc = [a for a in bcc if a not in to and a not in cc]
    if not to and cc:
        # Headers need at least one To: promote the Cc list.
        to, cc = cc, []
    if not to:
        raise CommsError("Add at least one recipient.")

    ref = ref or await _record_ref(api_client, cfg, parent_id)
    # CBM-internal recipients are never "unknown" — emailing a co-mentor or
    # staff about the record shouldn't trip the guard (their copy dedups via
    # Message-ID when their own mailbox syncs). Cc/Bcc count: they receive
    # the email just the same.
    everyone = to + cc + bcc
    # Where the record's contact details were read (#136) only a CURRENT
    # address of an ACTIVE contact is a known recipient; else every address
    # on the record is, as before.
    sendable = ref.addresses if ref.sendable is None else ref.sendable
    unknown = [
        a for a in everyone
        if a not in sendable and not _is_internal_address(a)
    ]
    # An ended address is refused in words, whatever was confirmed: nothing
    # is ever sent to one (CD4). Never a silent drop.
    ended = await ended_recipients(ref, unknown)
    if ended:
        raise CommsError(ended_address_words(ended))
    if unknown and not allow_unknown_recipients:
        raise CommsError(
            "These recipients aren't contacts on this record: "
            + ", ".join(unknown)
            + ". Confirm sending to them, or add them as contacts first."
        )

    in_reply_to, references, thread_id = "", "", None
    if reply_to_communication_id:
        try:
            prev = await api_client.get(
                crm.COMMUNICATION, reply_to_communication_id,
                select="rfcMessageId,gmailThreadId,sourceMailbox,name,conversationId",
            )
            in_reply_to = prev.get("rfcMessageId") or ""
            if prev.get("sourceMailbox") == gmail.mailbox:
                thread_id = prev.get("gmailThreadId")
            if not subject:
                base = prev.get("name") or ""
                subject = base if base.lower().startswith("re:") else f"Re: {base}"
            # References chain (Phase 2 hardening): the prior thread messages'
            # RFC ids, oldest first, so non-Gmail clients thread the reply
            # (Gmail itself relies on thread_id). build_mime appends
            # in_reply_to, so exclude it here to avoid a duplicate tail.
            references = await _reference_chain(
                api_client, prev.get("conversationId") or "", exclude=in_reply_to
            )
        except EspoError as exc:
            log.warning("reply lookup failed: %s", exc)

    from core.email_clean import _text_to_html  # body may arrive as plain text

    if "<" not in body_html:
        body_html = _text_to_html(body_html)
    # Attachment bytes materialize now, at send time — a failure here BLOCKS
    # the send (ET-131); nothing has gone out yet.
    mime_attachments = await resolve_attachments(user_client or api_client, attachments)
    mime = build_mime(
        sender=gmail.mailbox,
        sender_name=user.get("name") or "",
        to=to,
        cc=cc,
        bcc=bcc,
        subject=subject or "(no subject)",
        body_text="",
        body_html=body_html,
        in_reply_to=in_reply_to,
        references=references,
        attachments=mime_attachments,
    )
    try:
        sent = await gmail.send(mime, thread_id=thread_id)
    except SandboxAddressRefused as exc:
        # Not a mailbox fault: say why, never "try again".
        raise CommsError(str(exc)) from exc

    # A confirmed send to non-contacts established this conversation manually.
    # Persist the include override BEFORE the best-effort write-through (P1-5
    # F6): the send already happened, and the override is what guarantees the
    # thread ingests later — the sync alone never matches unknown recipients,
    # so an override recorded only after a successful write-through orphaned
    # the thread from the CRM on one Espo blip. The conversation is resolved
    # or created as a shell here; the write-through (and the sync) fill it via
    # the thread map.
    conv_id = None
    ingest_warning = ""
    sent_thread = sent.get("threadId") or thread_id or ""
    if unknown and sent_thread:
        try:
            conv_id = await crm.find_conversation_for_thread(
                api_client, gmail.mailbox, sent_thread
            ) or await store.get_thread_conversation(gmail.mailbox, sent_thread)
            if not conv_id:
                conv_id = await crm.create_conversation(
                    api_client, subject=subject or "(no subject)", sent_at=""
                )
                await store.set_thread_conversation(
                    gmail.mailbox, sent_thread, conv_id
                )
            await store.set_override(
                ref.entity, ref.id, conv_id, ACTION_INCLUDE,
                user.get("userName", ""),
            )
        except Exception as exc:  # noqa: BLE001 — the send is out; keep going
            log.warning("include-override persist failed for sent message: %s", exc)
            ingest_warning = (
                "The message was sent, but attaching its conversation to this "
                "record failed — it may not appear here. Use “Add emails” to "
                "attach the thread."
            )

    # Write-through: ingest the sent message now (best-effort — the next sync
    # cycle picks it up regardless, now that the override is durable).
    sent_rfc_id = ""
    try:
        raw = await gmail.get_message(sent["id"])
        parsed = parse_message(raw)
        sent_rfc_id = parsed.rfc_message_id
        scope = crm.MailboxScope(
            mailbox=gmail.mailbox,
            manager_name=user.get("name") or "",
            owner_user_id=user.get("userId"),
            records=[ref],
        )
        ref.addresses |= set(everyone)
        ingested = await ingest_message(api_client, store, scope, parsed)
        if ingested and unknown and ingested != conv_id:
            # The ingest resolved a different conversation than the pre-created
            # shell (no/mismatched thread id) — the override must follow the
            # conversation the messages actually live in.
            await store.set_override(
                ref.entity, ref.id, ingested, ACTION_INCLUDE,
                user.get("userName", ""),
            )
        conv_id = ingested or conv_id
    except Exception as exc:  # noqa: BLE001
        log.warning("write-through ingest of sent message failed: %s", exc)
        if not ingest_warning:
            ingest_warning = (
                "The message was sent, but it couldn't be shown here yet — "
                "it will appear after the next sync."
            )

    # Native Email write-back (ET-140..143): parent it to the first recipient
    # who is a record contact so it shows in that Contact's History panel.
    # The message is already sent — a failure here is surfaced with a retry
    # payload (ET-142), never silently swallowed.
    write_back: dict[str, Any] = {"ok": True, "emailId": ""}
    if user_client is not None:
        parent_contact_id = next(
            (ref.contact_by_address[a] for a in everyone if a in ref.contact_by_address),
            None,
        )
        wb_payload = {
            "subject": subject or "(no subject)",
            "bodyHtml": hide_client_links(body_html),
            "to": to,
            "cc": cc,
            "bcc": bcc,
            "parentType": "Contact" if parent_contact_id else None,
            "parentId": parent_contact_id,
            "messageId": sent_rfc_id,
        }
        try:
            email_id = await write_back_email(
                user_client,
                subject=wb_payload["subject"],
                body_html=body_html,
                sender=gmail.mailbox,
                to=to,
                cc=cc,
                bcc=bcc,
                parent_type=wb_payload["parentType"],
                parent_id=wb_payload["parentId"],
                message_id=sent_rfc_id,
            )
            write_back = _write_back_result(True, email_id=email_id)
        except Exception as exc:  # noqa: BLE001 — the message is already out;
            # nothing here may fail the response (ET-142: surface + retry).
            log.warning("Email write-back failed: %s", exc)
            write_back = _write_back_result(
                False,
                error="The message WAS sent, but recording it in the CRM failed.",
                retry_payload=wb_payload,
            )
    return {
        "gmailMessageId": sent.get("id"),
        "conversationId": conv_id,
        "writeBack": write_back,
        # Non-empty = the send succeeded but the tab may not show the message
        # yet (write-through/override failure) — shown as a notice, not silence.
        "ingestWarning": ingest_warning,
    }


async def send_quick_message(
    *, gmail: GmailClient, to: list[str], subject: str, body_html: str,
    cc: Optional[list[str]] = None,
    bcc: Optional[list[str]] = None,
    sender_name: str = "",
    user_client: Optional[Any] = None,
    attachments: Optional[list[dict[str, Any]]] = None,
    thread_id: Optional[str] = None,
    in_reply_to: str = "",
    references: str = "",
) -> dict[str, Any]:
    """A record-less "quick email" — behind the email-address links shown in
    the staff tools outside a record context (Client/Mentor Administration).

    Sends as the signed-in user's own mailbox: no record link, no
    unknown-recipient guard (the user clicked a specific address). The regular
    sync ingests the sent copy when it matches a record the sender manages;
    with ``user_client`` the send is ALSO written back as a native EspoCRM
    Email, parented to the recipient's Contact when one matches (ET-140..143).
    """
    to = [a.strip().lower() for a in to if a and a.strip()]
    cc = [a.strip().lower() for a in (cc or []) if a and a.strip()]
    bcc = [a.strip().lower() for a in (bcc or []) if a and a.strip()]
    cc = [a for a in cc if a not in to]
    bcc = [a for a in bcc if a not in to and a not in cc]
    if not to and cc:
        to, cc = cc, []
    if not to:
        raise CommsError("Add at least one recipient.")

    from core.email_clean import _text_to_html  # body may arrive as plain text

    if "<" not in body_html:
        body_html = _text_to_html(body_html)
    mime_attachments = await resolve_attachments(user_client, attachments) \
        if user_client is not None else []
    mime = build_mime(
        sender=gmail.mailbox,
        sender_name=sender_name,
        to=to,
        cc=cc,
        bcc=bcc,
        subject=subject or "(no subject)",
        body_text="",
        body_html=body_html,
        attachments=mime_attachments,
        in_reply_to=in_reply_to,
        references=references,
    )
    try:
        sent = await gmail.send(mime, thread_id=thread_id)
    except SandboxAddressRefused as exc:
        # Not a mailbox fault: say why, never "try again".
        raise CommsError(str(exc)) from exc

    write_back: dict[str, Any] = {"ok": True, "emailId": ""}
    if user_client is not None:
        parent_contact_id = None
        for addr in to + cc + bcc:
            try:
                hit = await lookup_contact_by_email(user_client, addr)
            except Exception:  # noqa: BLE001 — parenting is best-effort
                hit = {"found": False}
            if hit.get("found") and hit.get("contact"):
                parent_contact_id = hit["contact"].get("id")
                break
        wb_payload = {
            "subject": subject or "(no subject)",
            "bodyHtml": hide_client_links(body_html),
            "to": to,
            "cc": cc,
            "bcc": bcc,
            "parentType": "Contact" if parent_contact_id else None,
            "parentId": parent_contact_id,
            "messageId": "",
        }
        try:
            email_id = await write_back_email(
                user_client,
                subject=wb_payload["subject"],
                body_html=body_html,
                sender=gmail.mailbox,
                to=to,
                cc=cc,
                bcc=bcc,
                parent_type=wb_payload["parentType"],
                parent_id=wb_payload["parentId"],
            )
            write_back = _write_back_result(True, email_id=email_id)
        except Exception as exc:  # noqa: BLE001 — the message is already out;
            # nothing here may fail the response (ET-142: surface + retry).
            log.warning("quick-send Email write-back failed: %s", exc)
            write_back = _write_back_result(
                False,
                error="The message WAS sent, but recording it in the CRM failed.",
                retry_payload=wb_payload,
            )
    return {
        "gmailMessageId": sent.get("id"),
        # The Gmail thread the sent message landed on — /ops anchors it to the
        # submission so the conversation view can show exactly this thread.
        "gmailThreadId": sent.get("threadId"),
        "writeBack": write_back,
    }


# --- compose-dialog lookups -----------------------------------------------------


async def lookup_contact_by_email(user_client: Any, address: str) -> dict[str, Any]:
    """CRM-wide lookup of an email address, for the compose dialog's router.

    Returns ``{"found": False}`` or ``{"found": True, "contact": {...}}`` with
    ``isCbmMember`` set when the contact is CBM-side (a member-typed contact or
    a @cbmentors.org address) — those aren't client contacts, so the dialog
    offers only a plain send for them.
    """
    address = (address or "").strip().lower()
    if "@" not in address:
        return {"found": False}

    # A CBM member can be reached two ways: their work address lives on their
    # MENTOR PROFILE (cbmEmail, usually not on their Contact record), or a
    # personal address on their Mentor-typed Contact. Either way the dialog
    # must get the mentorProfileId so "add" means co-mentor — never a client
    # contact link. Profiles are scanned in Python (small set; never a where
    # on restricted attributes).
    async def _profiles() -> list[dict[str, Any]]:
        data = await user_client.list(
            crm.MENTOR_PROFILE, select="name,cbmEmail,contactRecordId", max_size=200
        )
        return data.get("list", [])

    profile_hit = None
    profiles_cache: Optional[list[dict[str, Any]]] = None
    if _is_internal_address(address):
        profiles_cache = await _profiles()
        for pr in profiles_cache:
            if (pr.get("cbmEmail") or "").strip().lower() == address:
                profile_hit = pr
                break

    # #136, task 7: where a history of contact details is kept, the engine's
    # lookup is asked first, so a second or an ENDED address names the
    # contact it belongs to (current before ended, CD4). ``ended`` says the
    # address is current for nobody: the composer refuses it in the words
    # given. Best-effort: any failure there leaves the read below, as before.
    rows: list[dict[str, Any]] = []
    ended_for = None
    holders = await _address_holders(address)
    if holders and not any(e["current"] for e in holders):
        ended_for = holders[0].get("contactName") or ""
    for entry in holders:
        try:
            row = await user_client.get(
                "Contact", entry["contactId"],
                select="name,accountName,cContactType,emailAddress")
        except EspoError:
            continue        # gone, or not this member's to read: the next holder
        if row and not row.get("deleted"):
            rows = [{**row, "id": row.get("id") or entry["contactId"]}]
            break
    if not rows:
        data = await user_client.list(
            "Contact",
            where=[{"type": "equals", "attribute": "emailAddress", "value": address}],
            select="name,accountName,cContactType,emailAddress",
            max_size=1,
        )
        rows = data.get("list", [])

    if ended_for is not None and not profile_hit:
        found = bool(rows)
        return {
            "found": found, "ended": True,
            "message": ended_address_words({address: ended_for}),
            **({"contact": {"id": rows[0]["id"], "name": rows[0].get("name")}} if found else {}),
        }

    if not rows and not profile_hit:
        return {"found": False}

    if profile_hit:
        return {
            "found": True,
            "contact": {
                "id": profile_hit.get("contactRecordId"),
                "name": profile_hit.get("name"),
                "company": get_settings().organization_name,
                "types": ["Mentor"],
                "isCbmMember": True,
                "mentorProfileId": profile_hit["id"],
            },
        }

    c = rows[0]
    types = c.get("cContactType") or []
    if isinstance(types, str):
        types = [types]
    is_cbm = is_member_contact(types) or _is_internal_address(address)
    mentor_profile_id = None
    if is_cbm:
        # Personal-address path: find their profile through its Contact link
        # (this was the "added as Other Contacts" bug — without the profile id
        # the frontend fell back to a client-contact link).
        if profiles_cache is None:
            profiles_cache = await _profiles()
        for pr in profiles_cache:
            if pr.get("contactRecordId") == c["id"]:
                mentor_profile_id = pr["id"]
                break
    return {
        "found": True,
        "contact": {
            "id": c["id"],
            "name": c.get("name"),
            "company": c.get("accountName"),
            "types": types,
            "isCbmMember": is_cbm,
            "mentorProfileId": mentor_profile_id,
        },
    }


async def _address_holders(address: str) -> list[dict[str, Any]]:
    """The email entries that hold ``address``, best first (the engine's
    :func:`core.contact_details.lookup`). Empty with the switch off, where
    no history is kept, and on any failure (logged)."""
    if not contact_details.on():
        return []
    try:
        system = _detail_system()
        if system is None:
            return []
        return await contact_details.lookup(system, email=address)
    except Exception as exc:  # noqa: BLE001 — the plain lookup still runs
        log.warning("address lookup through contact details failed (%s); looking up as before", exc)
        return []


async def search_companies(user_client: Any, query: str = "") -> list[dict[str, Any]]:
    """Accounts for the compose dialog's company picker, read as the user.

    No query: EVERY company the user can read, paged at 200 up to
    ``_COMPANY_LIST_MAX`` — the same reach as the Add a partner dialog's
    list (v0.302.2; it was the first 50 only, so a company late in the
    alphabet never appeared as you typed). A query: up to 50 names
    containing it, which is how Add & Send checks a typed name."""
    q = (query or "").strip()
    if q:
        data = await user_client.list(
            "Account", where=[{"type": "contains", "attribute": "name", "value": q}],
            select="name,website", max_size=50, order_by="name",
        )
        rows = data.get("list", [])
    else:
        rows = []
        offset = 0
        while offset < _COMPANY_LIST_MAX:
            data = await user_client.list(
                "Account", select="name,website", max_size=_COMPANY_PAGE,
                offset=offset, order_by="name",
            )
            page = data.get("list", [])
            rows.extend(page)
            if len(page) < _COMPANY_PAGE:
                break
            offset += _COMPANY_PAGE
    # The website tells two same-named companies apart (v0.302.0).
    return [{"id": a["id"], "name": a.get("name"), "website": a.get("website") or ""}
            for a in rows]


# A list page above 200 is refused by the CRM, not truncated ([[espo-list-maxsize-limit]]).
_COMPANY_PAGE = 200
_COMPANY_LIST_MAX = 1000


async def resolve_company(
    user_client: Any, api_client: Any, name: str
) -> Optional[str]:
    """An Account id for ``name`` — reuse an existing same-named Account
    (case-insensitive read as the user), else create it via the intake API
    client (gate roles don't hold Account create; the API user does — its
    original job). Mirrors the intake orchestrators' find-or-create policy."""
    name = (name or "").strip()
    if not name:
        return None
    data = await user_client.list(
        "Account",
        where=[{"type": "equals", "attribute": "name", "value": name}],
        select="name", max_size=1,
    )
    rows = data.get("list", [])
    if rows:
        return rows[0]["id"]
    created = await api_client.create("Account", {"name": name})
    return created["id"]


# --- contact address fix ---------------------------------------------------------


async def add_contact_address(user_client: Any, contact_id: str, address: str) -> dict[str, Any]:
    """Add a secondary email address to a Contact (as the user) — the durable
    fix that makes future mail from that address auto-match everywhere.

    Returns ``{"fields": {...}}``, the old and new values for the History
    tab, where the engine made the change (#136, task 7); else ``{}``."""
    address = (address or "").strip().lower()
    if "@" not in address:
        raise CommsError("That doesn't look like an email address.")
    if contact_details.on():
        # CONTACT_DETAILS (#136, task 7): through the engine, which writes
        # the built-in list and the dated entry in one action. Where no
        # history is kept here the older paths below run.
        system = _detail_system()
        if system is not None and await _details_active(system):
            held = (await contact_details.entries_for(system, [contact_id])).get(contact_id, [])
            if any(e["kind"] == contact_details.KIND_EMAIL and e["current"]
                   and contact_details.email_key(e["value"]) == address for e in held):
                return {}  # already there
            try:
                result = await contact_details.add(
                    user_client, system, contact_id, contact_details.KIND_EMAIL, value=address)
            except contact_details.ContactDetailError as exc:
                raise CommsError(str(exc)) from exc
            return {"fields": result.get("fields") or {}}
    if contact_details.enabled():
        # CONTACT_ALL_ADDRESSES (#136): the write keeps every address the
        # contact holds with its opt-out and invalid marks; the code below
        # rebuilds a primary without them when the list comes back empty.
        await contact_details.add_email(user_client, contact_id, address)
        return {}
    contact = await user_client.get(
        "Contact", contact_id, select="emailAddress,emailAddressData"
    )
    data = list(contact.get("emailAddressData") or [])
    if not data and contact.get("emailAddress"):
        data = [{"emailAddress": contact["emailAddress"], "primary": True}]
    if any((e.get("emailAddress") or "").lower() == address for e in data):
        return {}  # already there
    data.append({"emailAddress": address, "primary": False, "optOut": False, "invalid": False})
    await user_client.update("Contact", contact_id, {"emailAddressData": data})
    return {}
