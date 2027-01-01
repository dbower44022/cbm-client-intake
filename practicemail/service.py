"""Reading and sending the practice mail (prds/156-practice-mailbox-plan.md).

Nothing is stored: the Google mailbox is the record. :func:`open_mailbox` is
the one place a Gmail client is made, always for the address in the setting.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections import OrderedDict
from typing import Any, Optional

from core.config import Settings
from core.email_clean import _text_to_html, sanitize_original_html
from core.espo import EspoApi, EspoClient, EspoError
from core.gmail import (
    GmailClient,
    GmailError,
    MessageGoneError,
    ParsedGmailMessage,
    build_mime,
    parse_message,
)

from . import rules
from .rules import Refused

log = logging.getLogger("cbm_intake.practicemail")

#: The newest messages of the seven days that are read; the page says so when there are more.
MAX_MESSAGES = 500
_AT_ONCE = 5
SUBJECT_MAX = 200
BODY_MAX = 10_000

_QUERY = f"newer_than:{rules.DAYS_SHOWN}d -in:trash -in:drafts"
#: A message's headers never change, so each is read from Google once.
_HEADERS: "OrderedDict[tuple[str, str], ParsedGmailMessage]" = OrderedDict()
_HEADERS_KEPT = 2000
#: {address: when it passed}. A refusal or a failed check is never kept.
_CHECKED: dict[str, float] = {}
#: {(mailbox, training domain, thread, its messages in the list): whether all of it
#: is practice mail}. A new message changes the key, so the answer never goes stale.
_WHOLE: "OrderedDict[tuple[str, str, str, tuple[str, ...]], bool]" = OrderedDict()
_CHECK_SECONDS = 300


def reset_caches() -> None:
    _HEADERS.clear()
    _CHECKED.clear()
    _WHOLE.clear()


def _crm(settings: Settings) -> Optional[EspoApi]:
    if settings.espo_dry_run:
        return None  # no CRM, so no members
    return EspoClient(settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds)


async def _check_not_a_members(settings: Settings, address: str) -> None:
    crm = _crm(settings)
    if crm is None:
        return
    try:
        found = await crm.find_one("CMentorProfile", "cbmEmail", address, select="id")
    except EspoError as exc:
        log.warning("practice mailbox: the members' mailboxes could not be checked: %s", exc)
        raise Refused("The application could not check that the practice mailbox is not a member's, "
                      "so it did not open it. Try again in a few minutes.") from exc
    if found:
        raise Refused(f"{address} is a member's chapter mailbox, so this page does not open it.")


async def open_mailbox(settings: Settings) -> GmailClient:
    """The client for the ONE practice mailbox, or :class:`Refused`.

    Refused: an address the rules refuse, a member's chapter mailbox (but the
    standing test member's, :func:`rules.is_test_members`), and an address Google opens as another mailbox (an alias of someone's)."""
    from comms.service import CommsError, gmail_for_shared_mailbox

    address = rules.mailbox(settings)
    problem = rules.mailbox_problem(settings)
    if problem:
        raise Refused(problem)
    try:
        gmail = await gmail_for_shared_mailbox(settings, address)
    except CommsError as exc:
        raise Refused(str(exc)) from exc
    if _CHECKED.get(address, 0) > time.monotonic() - _CHECK_SECONDS:
        return gmail
    try:
        if not rules.is_test_members(settings):
            await _check_not_a_members(settings, address)
        opened = ((await gmail.profile()).get("emailAddress") or "").lower()
        if opened != address:
            raise Refused(f"Google opened another mailbox than {address}, so this page does not read it. "
                          "The setting must hold the mailbox's own address.")
    except BaseException:
        await gmail.aclose()
        raise
    _CHECKED[address] = time.monotonic()
    return gmail


async def _headers(gmail: GmailClient, ids: list[str]) -> list[ParsedGmailMessage]:
    gate = asyncio.Semaphore(_AT_ONCE)

    async def one(mid: str) -> Optional[ParsedGmailMessage]:
        key = (gmail.mailbox, mid)
        if key not in _HEADERS:
            async with gate:
                try:
                    _HEADERS[key] = parse_message(await gmail.get_message_headers(mid))
                except MessageGoneError:
                    return None
            while len(_HEADERS) > _HEADERS_KEPT:
                _HEADERS.popitem(last=False)
        return _HEADERS.get(key)

    return [p for p in await asyncio.gather(*(one(i) for i in ids)) if p is not None]


def _all_practice(thread: dict[str, Any], settings: Settings) -> bool:
    """Whether no message of the thread is the mailbox owner's own, whatever
    its age and wherever it lies. One that is hides the whole conversation."""
    return not any(rules.is_private(parse_message(m), settings) for m in thread.get("messages") or [])


async def _whole(gmail: GmailClient, settings: Settings, seen: dict[str, list[str]],
                 wanted: set[str]) -> set[str]:
    """The ``wanted`` threads that are practice mail from end to end."""
    if not rules.borrowed(settings):
        return wanted
    gate = asyncio.Semaphore(_AT_ONCE)

    async def one(tid: str) -> bool:
        key = (gmail.mailbox, rules.domain(settings), tid, tuple(sorted(seen[tid])))
        if key not in _WHOLE:
            async with gate:
                whole = _all_practice(await gmail.get_thread(tid, headers_only=True), settings)
            _WHOLE[key] = whole
            while len(_WHOLE) > _HEADERS_KEPT:
                _WHOLE.popitem(last=False)
            return whole
        return _WHOLE[key]

    order = sorted(wanted)
    return {tid for tid, ok in zip(order, await asyncio.gather(*(one(t) for t in order))) if ok}


def _too_old(parsed: ParsedGmailMessage) -> bool:
    oldest = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() - rules.DAYS_SHOWN * 86400))
    return parsed.sent_at < oldest


def _shown(parsed: ParsedGmailMessage, settings: Settings) -> dict[str, str]:
    """The practice people the page shows this message under; empty hides it."""
    if {"DRAFT", "TRASH"} & set(parsed.label_ids) or _too_old(parsed):
        return {}
    return rules.parties(parsed, settings)


def _writer(parsed: ParsedGmailMessage, settings: Settings) -> tuple[str, str]:
    who = rules.author(parsed, settings)
    return (who.address, who.name) if who else (parsed.from_address, parsed.from_name or parsed.from_address)


async def conversations(settings: Settings) -> dict[str, Any]:
    """Every conversation of the last seven days, one row for each practice
    person in it. Google puts one email to several practice addresses in one
    thread, since one mailbox receives them all; the rows take it apart."""
    gmail = await open_mailbox(settings)
    try:
        ids: list[str] = []
        token: Optional[str] = None
        while True:
            page = await gmail.list_messages(_QUERY, page_token=token, include_spam=True)
            ids.extend(m["id"] for m in page.get("messages") or [])
            token = page.get("nextPageToken")
            if not token or len(ids) >= MAX_MESSAGES:
                break
        more = bool(token) or len(ids) > MAX_MESSAGES
        messages = await _headers(gmail, ids[:MAX_MESSAGES])
        seen: dict[str, list[str]] = {}
        for p in messages:
            seen.setdefault(p.thread_id, []).append(p.gmail_id)
        whole = await _whole(gmail, settings, seen, {p.thread_id for p in messages if _shown(p, settings)})
    finally:
        await gmail.aclose()
    rows: dict[tuple[str, str], dict[str, Any]] = {}
    for p in sorted((m for m in messages if m.thread_id in whole), key=lambda m: m.sent_at):
        address, writer = _writer(p, settings)
        for person, name in _shown(p, settings).items():
            row = rows.setdefault((p.thread_id, person), {
                "threadId": p.thread_id, "person": person, "personName": name, "count": 0, "spam": False,
                "subject": p.subject or "(no subject)"})
            sent = address == person
            row.update(count=row["count"] + 1, lastAt=p.sent_at, snippet=p.snippet,
                       spam=row["spam"] or "SPAM" in p.label_ids,
                       last=f"To {', '.join(p.to_addresses)}" if sent else f"From {writer}")
    return {"conversations": sorted(rows.values(), key=lambda r: r["lastAt"], reverse=True), "more": more}


def _body(parsed: ParsedGmailMessage) -> str:
    """The email as its reader sees it, made safe the way View original is:
    no script, form or handler. Every web link opens in a new tab; any other
    kind of link is text."""
    from bs4 import BeautifulSoup

    if parsed.body_html.strip():
        html = sanitize_original_html(parsed.body_html)
    else:
        html = re.sub(r"(https?://[^\s<]+[^\s<.,;:!?)\]])", r'<a href="\1">\1</a>',
                      _text_to_html(parsed.body_text))
    soup = BeautifulSoup(html, "html.parser")
    for link in soup.find_all(["a", "area"]):
        href = str(link.attrs.get("href") or "").strip()
        if href.lower().startswith(("http://", "https://")):
            link.attrs.update(href=href, target="_blank", rel="noopener noreferrer")
        else:
            link.attrs.pop("href", None)
    for image in soup.find_all("img"):
        if not str(image.attrs.get("src") or "").strip().lower().startswith(("https://", "http://")):
            image.decompose()
    return str(soup)


async def conversation(settings: Settings, thread_id: str, person: str) -> dict[str, Any]:
    """One conversation as one practice person has it, oldest first."""
    person = person.strip().lower()
    if not rules.is_practice_address(person, settings):
        raise Refused(f"{person[:120] or 'This'} is not a practice address.")
    gmail = await open_mailbox(settings)
    try:
        thread = await gmail.get_thread(thread_id)
    finally:
        await gmail.aclose()
    if not _all_practice(thread, settings):
        thread = {}  # said in the same words as a conversation that is gone
    out = []
    answer = None
    for p in sorted((parse_message(m) for m in thread.get("messages") or []), key=lambda m: m.sent_at):
        if person not in _shown(p, settings):
            continue
        address, writer = _writer(p, settings)
        sent = address == person
        if not sent:
            answer = p.gmail_id
        out.append({"id": p.gmail_id, "direction": "sent" if sent else "received", "from": writer,
                    "fromAddress": address, "to": ", ".join(p.to_addresses), "sentAt": p.sent_at,
                    "subject": p.subject or "(no subject)", "bodyHtml": _body(p),
                    "attachments": [a.filename for a in p.real_attachments]})
    if not out:
        raise Refused("This conversation is no longer here. Mail is shown for "
                      f"{rules.DAYS_SHOWN} days.")
    return {"threadId": thread_id, "person": person, "messages": out, "subject": out[-1]["subject"],
            # The message Reply answers: the last one someone else wrote.
            "answer": answer}


_NOT_THEIRS = "This email was not sent to that practice person, so it cannot be answered as them."


def _clean_text(subject: str, body: str) -> tuple[str, str]:
    subject = " ".join((subject or "").split())
    if not (body or "").strip():
        raise Refused("Type a message first.")
    if len(body) > BODY_MAX:
        raise Refused(f"The message is too long. The limit is {BODY_MAX:,} characters.")
    if len(subject) > SUBJECT_MAX:
        raise Refused(f"The subject is too long. The limit is {SUBJECT_MAX} characters.")
    return subject, body.strip()


async def _send(gmail: GmailClient, who: rules.Person, to: str, subject: str, body: str,
                answered: Optional[ParsedGmailMessage] = None) -> dict[str, Any]:
    from email.utils import formataddr

    mime = build_mime(sender=gmail.mailbox, sender_name=who.name, to=[to], subject=subject, body_text=body,
                      in_reply_to=answered.rfc_message_id if answered else "",
                      references=answered.references if answered else "")
    mime["Reply-To"] = formataddr((who.name, who.address))
    sent = await gmail.send(mime, answered.thread_id if answered else None)
    log.info("practice mail sent as %s", who.address)
    return {"threadId": sent.get("threadId") or "", "person": who.address, "to": to}


async def write(settings: Settings, person: str, initials: str, to: str, subject: str, body: str) -> dict[str, Any]:
    """A new message from one of the fixed practice people."""
    who = rules.practice_person(person, initials, settings)
    recipient = rules.check_recipient(to, settings)
    subject, body = _clean_text(subject, body)
    if not subject:
        raise Refused("Type a subject first.")
    gmail = await open_mailbox(settings)
    try:
        return await _send(gmail, who, recipient, subject, body)
    finally:
        await gmail.aclose()


async def reply(settings: Settings, message_id: str, person: str, body: str) -> dict[str, Any]:
    """An answer to one email, as the practice person it was sent to. The
    recipient and the subject are read from that email, never taken from the page."""
    person = person.strip().lower()
    _, body = _clean_text("", body)
    gmail = await open_mailbox(settings)
    try:
        answered = parse_message(await gmail.get_message(message_id))
        people = _shown(answered, settings)
        if person not in people or _writer(answered, settings)[0] == person:
            raise Refused(_NOT_THEIRS)
        if rules.borrowed(settings) and not _all_practice(
                await gmail.get_thread(answered.thread_id, headers_only=True), settings):
            raise Refused(_NOT_THEIRS)
        target = rules.reply_target(answered, settings)
        subject = answered.subject or "(no subject)"
        if not subject.lower().startswith("re:"):
            subject = f"Re: {subject}"
        return await _send(gmail, rules.Person(person, people[person]), target, subject, body, answered)
    finally:
        await gmail.aclose()


__all__ = ["GmailError", "MessageGoneError", "Refused", "conversation", "conversations", "open_mailbox",
           "reply", "reset_caches", "write"]
