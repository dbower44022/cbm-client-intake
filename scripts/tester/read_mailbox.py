#!/usr/bin/env python3
"""Read what reached the test member's mailbox and calendar (#144, ruling TR5).

``prds/144-tester-role-plan.md``, "The test member". The tester never signs in
to Google. This script reads ONE mailbox, the test member's
(``tess.tester@mentorsassociation.org``), through the Association's Google
domain-wide delegation, the way the application reads a member's mailbox
(``core/gmail.py``, ``core/gcalendar.py``), with read-only scopes only:

    uv run python scripts/tester/read_mailbox.py --since 15m
    uv run python scripts/tester/read_mailbox.py --since 2h --mail-only
    uv run python scripts/tester/read_mailbox.py --check

It first reports whether the delegation grants the two read-only scopes
(:data:`MAIL_SCOPE`, :data:`CALENDAR_SCOPE`); if either is missing it stops,
names the missing scope and says where Doug adds it, and reads nothing. Then
it lists the mail received in the period (from, to, subject, time, the first
lines) and the calendar events created or changed in it (time, title,
organizer, her answer). ``--check`` stops after the scope report.

    --key-file ~/.config/cbm-bma/google-key.json   the Association's Google key (the default)
    --mailbox  tess.tester@mentorsassociation.org  accepted only as that address

Guards:

- **one mailbox**: every address but the test member's is refused, so this can
  never read a real person's mail;
- **read-only**: only the read-only mail and calendar scopes are ever asked
  for; nothing is sent, changed or deleted;
- **the key is never printed**: it is read from the key file (which must be
  the runner's own, mode 600 or 400) and passed to the Google clients only.
  The scope report names the key's client ID, which Google Admin shows
  beside the delegation it grants; it is not a secret;
- **no password through the screen**: a message whose subject or first lines
  mention a password has its first lines withheld.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import stat
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable, Optional

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from core.gcalendar import CalendarClient, CalendarError  # noqa: E402
from core.gmail import GMAIL_READONLY_SCOPE, GmailClient, GmailError  # noqa: E402
from scripts.tester.set_member_password import TEST_MEMBER, TEST_MEMBER_NAME  # noqa: E402

#: The test member's mailbox: her CRM sign-in is the same address.
TEST_MAILBOX = TEST_MEMBER
MAIL_SCOPE = GMAIL_READONLY_SCOPE
CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.events.readonly"
DEFAULT_KEY_FILE = "~/.config/cbm-bma/google-key.json"
#: The longest period one run may read.
MAX_PERIOD = timedelta(days=30)
#: The most messages one run lists.
DEFAULT_LIMIT = 50

_PASSWORD_WORDS = re.compile(r"pass\s*word|passcode|temporary code", re.I)
_SNIPPET_CHARS = 200


class Refused(Exception):
    """The run is refused; the message says why."""


# --- the guards and the arguments ---------------------------------------------

def check_mailbox(address: str) -> str:
    """The test member's address, or :class:`Refused`."""
    given = (address or "").strip().lower()
    if given != TEST_MAILBOX:
        raise Refused(
            f"Refused: {address or '(no mailbox)'!r}. This script reads only the test "
            f"member's mailbox, {TEST_MAILBOX}.")
    return TEST_MAILBOX


def parse_since(text: str) -> timedelta:
    """``15m``, ``2h`` or ``3d`` as a period; :class:`Refused` for anything else or
    for more than :data:`MAX_PERIOD`."""
    match = re.fullmatch(r"\s*(\d+)\s*([mhd])\s*", text or "")
    if not match:
        raise Refused(f"--since takes a number and m, h or d, such as 15m, 2h or 3d; "
                      f"not {text!r}.")
    amount, unit = int(match.group(1)), match.group(2)
    period = {"m": timedelta(minutes=amount), "h": timedelta(hours=amount),
              "d": timedelta(days=amount)}[unit]
    if period <= timedelta(0):
        raise Refused("--since must be more than nothing.")
    if period > MAX_PERIOD:
        raise Refused("--since is at most 30d.")
    return period


def load_key(path_text: str) -> dict[str, Any]:
    """The service-account key from ``path_text``, checked as the credential file
    is (a plain file of the runner's own, mode 600 or 400). No message carries
    a value from the file."""
    path = Path(path_text).expanduser()
    try:
        st = path.lstat()
    except FileNotFoundError:
        raise Refused(f"No Google key at {path}. Name the Association's key with "
                      f"--key-file.") from None
    if not stat.S_ISREG(st.st_mode):
        raise Refused(f"{path} is not a plain file (a link or a folder).")
    if st.st_uid != os.getuid():
        raise Refused(f"{path} belongs to another user.")
    mode = stat.S_IMODE(st.st_mode)
    if mode & 0o077:
        raise Refused(f"{path} can be read or changed by others (mode {mode:03o}). "
                      f"Fix it with: chmod 600 {path}")
    try:
        info = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise Refused(f"{path} could not be read as a Google service-account key.") from None
    if not isinstance(info, dict) or info.get("type") != "service_account" \
            or not info.get("client_email") or not info.get("private_key"):
        raise Refused(f"{path} is not a Google service-account key.")
    return info


# --- the clients, read-only ------------------------------------------------------

class ReadOnlyCalendar(CalendarClient):
    """The application's calendar client, asking only for the read-only scope.

    :meth:`CalendarClient._request` takes its token from ``self._token()``
    with no scope named, so the default here is the only scope it ever asks
    for. This class adds one read and no write."""

    async def _token(self, scope: str = CALENDAR_SCOPE) -> str:
        return await super()._token(scope)

    async def changed_since(self, since_rfc3339: str, limit: int = 250) -> list[dict[str, Any]]:
        """Events on her primary calendar created or changed since the time given,
        cancelled ones included, oldest change first."""
        data = await self._request("GET", "/calendars/primary/events", params={
            "updatedMin": since_rfc3339,
            "showDeleted": "true",
            "singleEvents": "true",
            "orderBy": "updated",
            "maxResults": min(max(limit, 1), 250),
            "fields": ("items(id,status,summary,start,end,updated,created,"
                       "organizer(email,displayName),"
                       "attendees(email,responseStatus,self))"),
        })
        return list(data.get("items") or [])


@dataclass
class ScopeResult:
    scope: str
    what: str
    granted: Optional[bool]   # None: not checked (Google not reached, or another fault)
    detail: str = ""


def _why(exc: BaseException) -> tuple[Optional[bool], str]:
    text = str(exc)
    if "unauthorized_client" in text:
        return False, "the delegation does not grant it"
    if "invalid_grant" in text:
        return None, ("Google refused the key or the mailbox (invalid_grant): a deleted "
                      "or disabled key, or no such mailbox")
    cause = exc.__cause__ or exc
    return None, f"not checked: {type(cause).__name__}"


async def check_scopes(info: dict[str, Any], mailbox: str, *,
                       mail_factory: Callable[..., Any] = GmailClient,
                       calendar_factory: Callable[..., Any] = ReadOnlyCalendar) -> list[ScopeResult]:
    """Mint one delegated token per read-only scope, as the mailbox. Minting a
    token reads and sends nothing."""
    results: list[ScopeResult] = []
    mail = mail_factory(info, mailbox)
    try:
        await mail._token(MAIL_SCOPE)
        results.append(ScopeResult(MAIL_SCOPE, "mail, read-only", True))
    except GmailError as exc:
        granted, detail = _why(exc)
        results.append(ScopeResult(MAIL_SCOPE, "mail, read-only", granted, detail))
    finally:
        close = getattr(mail, "aclose", None)
        if close:
            await close()
    calendar = calendar_factory(info, mailbox)
    try:
        await calendar._token()
        results.append(ScopeResult(CALENDAR_SCOPE, "calendar, read-only", True))
    except CalendarError as exc:
        granted, detail = _why(exc)
        results.append(ScopeResult(CALENDAR_SCOPE, "calendar, read-only", granted, detail))
    return results


# --- reading -------------------------------------------------------------------

def _headers(message: dict[str, Any]) -> dict[str, str]:
    return {(h.get("name") or "").lower(): h.get("value") or ""
            for h in ((message.get("payload") or {}).get("headers") or [])}


def _when(message: dict[str, Any], headers: dict[str, str]) -> str:
    ms = message.get("internalDate")
    try:
        stamp = datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc)
    except (TypeError, ValueError):
        try:
            stamp = parsedate_to_datetime(headers.get("date", ""))
        except (TypeError, ValueError):
            return "(no time)"
    return stamp.astimezone().strftime("%m-%d-%y %H:%M")


def mail_lines(message: dict[str, Any]) -> list[str]:
    """One message as a few lines; the first lines withheld when it mentions a password."""
    headers = _headers(message)
    subject = headers.get("subject", "") or "(no subject)"
    snippet = " ".join((message.get("snippet") or "").split())[:_SNIPPET_CHARS]
    if _PASSWORD_WORDS.search(subject) or _PASSWORD_WORDS.search(snippet):
        snippet = "(first lines withheld: the message mentions a password)"
    labels = [lab for lab in (message.get("labelIds") or []) if lab in ("INBOX", "SPAM", "TRASH")]
    lines = [
        f"{_when(message, headers)}  {subject}",
        f"    From: {headers.get('from', '')}",
        f"    To: {headers.get('to', '')}" + (f"   Cc: {headers['cc']}" if headers.get("cc") else ""),
    ]
    if labels:
        lines.append(f"    In: {', '.join(labels)}")
    if snippet:
        lines.append(f"    {snippet}")
    return lines


def _event_time(part: dict[str, Any]) -> str:
    if not part:
        return ""
    if part.get("date"):
        return f"{part['date']} (all day)"
    try:
        stamp = datetime.fromisoformat(part.get("dateTime", "").replace("Z", "+00:00"))
    except ValueError:
        return part.get("dateTime", "")
    return stamp.astimezone().strftime("%m-%d-%y %H:%M")


def event_lines(event: dict[str, Any], mailbox: str) -> list[str]:
    organizer = event.get("organizer") or {}
    mine = next((a for a in event.get("attendees") or []
                 if a.get("self") or (a.get("email") or "").lower() == mailbox), {})
    status = event.get("status") or ""
    lines = [
        f"{_event_time(event.get('start') or {})}  {event.get('summary') or '(no title)'}"
        + ("  [cancelled]" if status == "cancelled" else ""),
        f"    Organizer: {organizer.get('displayName') or ''} <{organizer.get('email') or ''}>",
    ]
    if mine:
        lines.append(f"    Her answer: {mine.get('responseStatus') or '(none)'}")
    lines.append(f"    Changed: {_event_time({'dateTime': event.get('updated') or ''})}")
    return lines


async def read_mail(client: Any, since: datetime, limit: int) -> list[dict[str, Any]]:
    """Messages received since ``since``, newest first, at most ``limit``."""
    query = f"in:anywhere after:{int(since.timestamp())}"
    listing = await client.list_messages(query, max_results=min(max(limit, 1), 100))
    messages = []
    for ref in (listing.get("messages") or [])[:limit]:
        messages.append(await client.get_message_headers(ref["id"]))
    return messages


# --- the command -----------------------------------------------------------------

async def run(argv: Optional[list[str]] = None, *,
              key_loader: Callable[[str], dict[str, Any]] = load_key,
              mail_factory: Callable[..., Any] = GmailClient,
              calendar_factory: Callable[..., Any] = ReadOnlyCalendar,
              now: Optional[datetime] = None,
              out=None) -> int:
    out = out or sys.stdout
    parser = argparse.ArgumentParser(
        description="Read what reached the test member's mailbox and calendar (#144).")
    parser.add_argument("--since", default="1h", help="the period to read: 15m, 2h, 3d (default 1h)")
    parser.add_argument("--mailbox", default=TEST_MAILBOX,
                        help=f"accepted only as {TEST_MAILBOX}")
    parser.add_argument("--key-file", default=DEFAULT_KEY_FILE,
                        help=f"the Association's Google key (default {DEFAULT_KEY_FILE})")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT,
                        help=f"the most messages to list (default {DEFAULT_LIMIT})")
    parser.add_argument("--check", action="store_true", help="report the scopes and stop")
    which = parser.add_mutually_exclusive_group()
    which.add_argument("--mail-only", action="store_true", help="read the mail, not the calendar")
    which.add_argument("--calendar-only", action="store_true", help="read the calendar, not the mail")
    args = parser.parse_args(argv)

    try:
        mailbox = check_mailbox(args.mailbox)
        period = parse_since(args.since)
        info = key_loader(args.key_file)
    except Refused as exc:
        print(exc, file=out)
        return 2

    print(f"{TEST_MEMBER_NAME}'s mailbox: {mailbox}", file=out)
    print("Read-only scopes granted by the domain-wide delegation:", file=out)
    results = await check_scopes(info, mailbox, mail_factory=mail_factory,
                                 calendar_factory=calendar_factory)
    for r in results:
        state = {True: "granted", False: "NOT granted", None: "not checked"}[r.granted]
        print(f"  {r.what} ({r.scope}): {state}" + (f" — {r.detail}" if r.detail else ""),
              file=out)
    missing = [r for r in results if r.granted is False]
    unknown = [r for r in results if r.granted is None]
    if missing:
        print(f"\nStopped: nothing was read. Doug adds the missing scope(s) in Google Admin "
              f"(admin.google.com) → Security → Access and data control → API controls → "
              f"Manage Domain Wide Delegation, on the row for client ID "
              f"{info.get('client_id') or '(the key has none)'}: edit it and add "
              + ", ".join(r.scope for r in missing) + " to its scopes, keeping every one "
              f"already there.", file=out)
        return 3
    if unknown:
        print("\nStopped: the scopes could not be checked, so nothing was read.", file=out)
        return 3
    if args.check:
        return 0

    current = now or datetime.now(timezone.utc)
    since = current - period
    print(f"\nSince {since.astimezone().strftime('%m-%d-%y %H:%M')} ({args.since}):", file=out)
    failed = False
    if not args.calendar_only:
        mail = mail_factory(info, mailbox)
        try:
            messages = await read_mail(mail, since, args.limit)
        except GmailError as exc:
            print(f"\nMail: could not be read ({type(exc).__name__}: {exc}).", file=out)
            failed = True
        else:
            print(f"\nMail received: {len(messages)}"
                  + (f" (the first {args.limit})" if len(messages) >= args.limit else ""),
                  file=out)
            for message in messages:
                for line in mail_lines(message):
                    print(line, file=out)
        finally:
            close = getattr(mail, "aclose", None)
            if close:
                await close()
    if not args.mail_only:
        calendar = calendar_factory(info, mailbox)
        try:
            events = await calendar.changed_since(
                since.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        except CalendarError as exc:
            print(f"\nCalendar: could not be read ({type(exc).__name__}: {exc}).", file=out)
            failed = True
        else:
            print(f"\nCalendar events created or changed: {len(events)}", file=out)
            for event in events:
                for line in event_lines(event, mailbox):
                    print(line, file=out)
    return 1 if failed else 0


def main(argv: Optional[list[str]] = None) -> int:
    return asyncio.run(run(argv))


if __name__ == "__main__":
    sys.exit(main())
