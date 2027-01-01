"""Delegated Google Calendar access for the Session Management tools.

One :class:`CalendarClient` per organizer: the shared Google service account
(the same key Gmail/Directory use) mints a short-lived access token with
domain-wide delegation, impersonating exactly ONE ``@cbmentors.org`` user
(``subject``) — the signed-in manager, resolved from their own CRM identity
(``CMentorProfile.cbmEmail``), never from request input. Events are created on
that user's OWN primary calendar, so the manager is the meeting organizer.

Plain REST via httpx (like :mod:`core.gmail`) — no google-api-python-client
dependency. Every impersonated access is logged.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx

log = logging.getLogger("cbm_intake.gcalendar")

CALENDAR_EVENTS_SCOPE = "https://www.googleapis.com/auth/calendar.events"

_BASE = "https://www.googleapis.com/calendar/v3"

# Every write carries these: sendUpdates emails the attendees their invitation /
# update / cancellation; conferenceDataVersion=1 is required for Google to act
# on (and return) conferenceData — without it the Meet request is ignored.
_WRITE_PARAMS = {"sendUpdates": "all", "conferenceDataVersion": 1}


# --- retry (prds/140-session-invitations-plan.md, "Retry") --------------------
#
# Google documents ``rateLimitExceeded`` (HTTP 403 or 429) as "wait and
# repeat" with exponential backoff. The create-then-invite sequence writes
# to one calendar twice about a second apart, which is exactly when Google says
# the limit can trip, so one attempt used to turn a passing limit into a
# failure the member saw (#140, issue 1).

#: The first wait; each later wait doubles (0.5 s, 1 s, 2 s for four attempts).
_BACKOFF_SECONDS = 0.5
#: All the retry waits of ONE client together never exceed this. A client is
#: built per save (``sessions.gcal._client_for_user``), so this is the most a
#: save is held by retry waits, whatever the number of calendar requests.
RETRY_BUDGET_SECONDS = 8.0
#: ``GCAL_RETRY_ATTEMPTS`` is clamped to this range; 1 means no retry.
_MIN_ATTEMPTS, _MAX_ATTEMPTS = 1, 10
_DEFAULT_ATTEMPTS = 4
_RATE_LIMIT_REASONS = frozenset({"ratelimitexceeded", "userratelimitexceeded"})

#: What kind of failure a :class:`CalendarError` is (``CalendarError.kind``).
KIND_BUSY = "busy"                # a rate limit: 429, or 403 rateLimitExceeded
KIND_FAULT = "fault"              # Google answered 5xx
KIND_UNREACHABLE = "unreachable"  # no answer at all (timeout, network)
KIND_AUTH = "auth"                # the delegated sign-in was refused
KIND_NOT_FOUND = "not_found"      # 404 / 410
KIND_REFUSED = "refused"          # any other 4xx
KIND_OTHER = "other"


class CalendarError(Exception):
    """Any Calendar API / auth failure.

    ``str()`` stays the technical line for the log. :func:`failure_in_words`
    turns the same failure into a sentence a member can read. ``kind`` is one
    of the ``KIND_*`` values; ``status`` the HTTP status (None when Google
    never answered); ``reason`` Google's own reason code, lower-cased;
    ``detail`` Google's own message; ``attempts`` how many requests were made.
    """

    def __init__(
        self,
        message: str,
        *,
        kind: str = KIND_OTHER,
        status: Optional[int] = None,
        reason: str = "",
        detail: str = "",
        attempts: int = 1,
        mailbox: str = "",
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.status = status
        self.reason = reason
        self.detail = detail
        self.attempts = attempts
        self.mailbox = mailbox


def failure_in_words(exc: BaseException) -> str:
    """One sentence, for a member, saying why a calendar request failed.

    No status code, no address of Google's interface, no internal word. A
    failure that is not a :class:`CalendarError` gets the last sentence."""
    if not isinstance(exc, CalendarError):
        return "The request failed for a reason the application did not expect."
    several = exc.attempts > 1
    whose = f"the calendar of {exc.mailbox}" if exc.mailbox else "the calendar"
    if exc.kind == KIND_BUSY:
        return ("Google was busy and refused the request after several tries."
                if several else "Google was busy and refused the request.")
    if exc.kind == KIND_FAULT:
        return ("Google Calendar was not working, and several tries did not get through."
                if several else "Google Calendar was not working.")
    if exc.kind == KIND_UNREACHABLE:
        return "Google Calendar did not answer."
    if exc.kind == KIND_AUTH:
        return f"Google did not let the application open {whose}."
    if exc.kind == KIND_NOT_FOUND:
        return f"Google could not find the event on {whose}."
    if exc.kind == KIND_REFUSED:
        said = " ".join((exc.detail or "").split()).rstrip(".")
        if said:
            return f"Google refused the request and gave this reason: {said}."
        return "Google refused the request."
    return "The request failed for a reason the application did not expect."


def is_passing(exc: BaseException) -> bool:
    """True for a failure that waiting may cure (busy, a fault at Google, no
    answer), so the member is told to wait and repeat; False for one that
    repeating unchanged will meet again."""
    return isinstance(exc, CalendarError) and exc.kind in (
        KIND_BUSY, KIND_FAULT, KIND_UNREACHABLE)


def _google_error(resp: httpx.Response) -> tuple[str, str]:
    """``(reason, message)`` from Google's error body: the first entry's reason
    code, lower-cased, and the top-level message. Empty strings when the body
    is not Google's JSON error shape."""
    try:
        err = (resp.json() or {}).get("error") or {}
    except ValueError:
        return "", ""
    if not isinstance(err, dict):
        return "", ""
    first = next((e for e in err.get("errors") or [] if isinstance(e, dict)), {})
    reason = str(first.get("reason") or err.get("status") or "").strip().lower()
    return reason, str(err.get("message") or first.get("message") or "").strip()


def _kind(status: int, reason: str) -> str:
    if status == 429 or (status == 403 and reason in _RATE_LIMIT_REASONS):
        return KIND_BUSY
    if status >= 500:
        return KIND_FAULT
    if status in (404, 410):
        return KIND_NOT_FOUND
    return KIND_REFUSED


def _repeatable(method: str, kind: str) -> bool:
    """Whether a refused request may be sent again.

    A rate-limit refusal is Google declining to act at all: nothing was
    created or changed, so every method, the create (POST) included, is safe to
    repeat. A 5xx does not say whether Google acted before it failed. PATCH,
    GET and DELETE give the same end state when repeated, so they are retried;
    a POST would risk a second event, so a create that meets a 5xx is NOT
    repeated."""
    if kind == KIND_BUSY:
        return True
    if kind == KIND_FAULT:
        return method.upper() != "POST"
    return False


def _retry_after(resp: httpx.Response) -> Optional[float]:
    """The ``Retry-After`` header as seconds from now (it may be a number of
    seconds or an HTTP date), or None when absent or unreadable."""
    raw = (resp.headers.get("Retry-After") or "").strip()
    if not raw:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        pass
    try:
        from email.utils import parsedate_to_datetime

        when = parsedate_to_datetime(raw)
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError):
        return None


def _jitter() -> float:
    """A little randomness on each wait, as Google's backoff guidance asks, so
    several saves refused together do not all return together."""
    return random.uniform(0.0, 0.25)


async def _sleep(seconds: float) -> None:
    await asyncio.sleep(seconds)


def _retry_attempts() -> int:
    """``GCAL_RETRY_ATTEMPTS``, read on every request so a change at System
    Settings applies with no restart. Unreadable settings give the default."""
    try:
        from core.config import get_settings

        value = int(getattr(get_settings(), "gcal_retry_attempts", _DEFAULT_ATTEMPTS))
    except Exception:  # noqa: BLE001 — a settings fault must not stop a calendar call
        value = _DEFAULT_ATTEMPTS
    return max(_MIN_ATTEMPTS, min(_MAX_ATTEMPTS, value))


class CalendarClient:
    """Calendar REST for ONE organizer, authenticated by delegated impersonation."""

    def __init__(
        self, service_account_info: dict[str, Any], mailbox: str, timeout: int = 20
    ) -> None:
        self.mailbox = mailbox
        self._info = service_account_info
        self._timeout = timeout
        self._tokens: dict[str, tuple[str, float]] = {}  # scope -> (token, expiry)
        self._retry_waited = 0.0  # seconds this client has spent waiting to retry

    # --- auth -----------------------------------------------------------

    async def _token(self, scope: str = CALENDAR_EVENTS_SCOPE) -> str:
        cached = self._tokens.get(scope)
        if cached and cached[1] > time.time() + 60:
            return cached[0]
        try:
            from google.auth.transport.requests import Request
            from google.oauth2 import service_account

            def mint() -> tuple[str, float]:
                creds = service_account.Credentials.from_service_account_info(
                    self._info, scopes=[scope], subject=self.mailbox
                )
                creds.refresh(Request())
                expiry = creds.expiry.timestamp() if creds.expiry else time.time() + 1800
                return creds.token, expiry

            token, expiry = await asyncio.to_thread(mint)
        except Exception as exc:  # bad key, delegation not authorized, network, …
            raise CalendarError(
                f"Calendar auth failed for {self.mailbox}: {exc}",
                kind=KIND_AUTH, mailbox=self.mailbox,
            ) from exc
        self._tokens[scope] = (token, expiry)
        log.info("calendar access as %s", self.mailbox)
        return token

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[dict[str, Any]] = None,
        json_body: Optional[dict[str, Any]] = None,
        ok_statuses: tuple[int, ...] = (),
    ) -> dict[str, Any]:
        """One Calendar request, repeated when Google says to wait and repeat.

        Retried: HTTP 429, and HTTP 403 whose reason is ``rateLimitExceeded``
        or ``userRateLimitExceeded``, for every method; HTTP 5xx for every
        method but POST (see :func:`_repeatable`). Never retried: any other
        403, 404 and every other 4xx, a status in ``ok_statuses``, and a
        request Google never answered (it may have acted). Up to
        ``GCAL_RETRY_ATTEMPTS`` requests, waiting 0.5 s then doubling, or
        ``Retry-After`` when that is longer; the waits of this client together
        stay within ``RETRY_BUDGET_SECONDS``, and a wait that would pass it
        ends the retries at once."""
        token = await self._token()
        attempts = _retry_attempts()
        attempt = 0
        while True:
            attempt += 1
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.request(
                        method,
                        f"{_BASE}{path}",
                        params=params,
                        json=json_body,
                        headers={"Authorization": f"Bearer {token}"},
                    )
            except httpx.HTTPError as exc:
                raise CalendarError(
                    f"Calendar request failed ({path}): {exc}",
                    kind=KIND_UNREACHABLE, attempts=attempt, mailbox=self.mailbox,
                ) from exc
            if resp.status_code < 400 or resp.status_code in ok_statuses:
                return resp.json() if resp.content and resp.status_code < 400 else {}
            reason, detail = _google_error(resp)
            kind = _kind(resp.status_code, reason)
            if attempt < attempts and _repeatable(method, kind):
                wait = _BACKOFF_SECONDS * (2 ** (attempt - 1)) + _jitter()
                told = _retry_after(resp)
                if told is not None:
                    wait = max(wait, told)
                if self._retry_waited + wait <= RETRY_BUDGET_SECONDS:
                    log.warning(
                        "calendar %s %s for %s: HTTP %s %s; attempt %d of %d, "
                        "trying again in %.2fs",
                        method, path, self.mailbox, resp.status_code,
                        reason or "(no reason given)", attempt, attempts, wait,
                    )
                    self._retry_waited += wait
                    await _sleep(wait)
                    continue
                log.warning(
                    "calendar %s %s for %s: HTTP %s %s; a wait of %.2fs would pass "
                    "the %.0fs retry limit, so no further attempt is made",
                    method, path, self.mailbox, resp.status_code,
                    reason or "(no reason given)", wait, RETRY_BUDGET_SECONDS,
                )
            tried = f" (after {attempt} attempts)" if attempt > 1 else ""
            raise CalendarError(
                f"Calendar {method} {path} for {self.mailbox}: HTTP {resp.status_code} "
                f"{resp.text[:300]}{tried}",
                kind=kind, status=resp.status_code, reason=reason, detail=detail,
                attempts=attempt, mailbox=self.mailbox,
            )

    # --- events (all on the impersonated user's own primary calendar) ------

    async def create_event(
        self, body: dict[str, Any], *, send_updates: str = "all"
    ) -> dict[str, Any]:
        """``send_updates="none"`` creates without emailing anyone — the
        id-before-invite pattern (create quietly, persist the id, then patch
        with ``"all"`` so a failed persist can't leave an invited orphan)."""
        event = await self._request(
            "POST",
            "/calendars/primary/events",
            params={**_WRITE_PARAMS, "sendUpdates": send_updates},
            json_body=body,
        )
        log.info("calendar event created as %s -> %s", self.mailbox, event.get("id"))
        return event

    async def get_event(self, event_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/calendars/primary/events/{event_id}")

    async def get_replies(self, event_id: str) -> dict[str, str]:
        """Each invitee's answer on one event, address (lower-cased) to one of
        :data:`REPLY_WORDS`' values (#140, ruling SI5). Read-only; only the
        attendee list is asked for."""
        event = await self._request(
            "GET",
            f"/calendars/primary/events/{event_id}",
            params={"fields": "id,status,attendees(email,responseStatus,organizer,self)"},
        )
        return attendee_replies(event)

    async def patch_event(
        self, event_id: str, body: dict[str, Any], *, send_updates: str = "all"
    ) -> dict[str, Any]:
        """Change an event. ``send_updates`` is Google's ``sendUpdates``:
        ``"all"`` emails every invitee the change, ``"none"`` emails nobody
        (the event still changes on the calendar of an invitee who uses
        Google Calendar)."""
        event = await self._request(
            "PATCH",
            f"/calendars/primary/events/{event_id}",
            params={**_WRITE_PARAMS, "sendUpdates": send_updates},
            json_body=body,
        )
        log.info("calendar event updated as %s -> %s", self.mailbox, event_id)
        return event

    async def list_events(self, time_min: str, time_max: str) -> list[dict[str, Any]]:
        """Every event on the impersonated user's primary calendar overlapping
        ``[time_min, time_max)`` (RFC3339 ``Z`` stamps), recurrences expanded.
        Feeds the time picker's conflict shading — read-only, and the
        ``calendar.events`` scope the sync hook already uses covers it (no new
        delegation grant)."""
        items: list[dict[str, Any]] = []
        page: Optional[str] = None
        for _ in range(4):  # one day is one page; hard cap regardless
            params: dict[str, Any] = {
                "singleEvents": "true",
                "orderBy": "startTime",
                "timeMin": time_min,
                "timeMax": time_max,
                "maxResults": 250,
                "fields": (
                    "items(id,status,transparency,summary,start,end,"
                    "attendees(self,responseStatus)),nextPageToken"
                ),
            }
            if page:
                params["pageToken"] = page
            data = await self._request("GET", "/calendars/primary/events", params=params)
            items.extend(data.get("items") or [])
            page = data.get("nextPageToken")
            if not page:
                break
        return items

    async def get_meeting(self, event_id: str) -> dict[str, Any]:
        """One entry of the member's own primary calendar as :func:`meeting`
        puts it (#178). Read-only."""
        return meeting(await self._request(
            "GET", f"/calendars/primary/events/{event_id}",
            params={"fields": _MEETING_FIELDS},
        ))

    async def list_meetings(self, time_min: str, time_max: str) -> list[dict[str, Any]]:
        """Every entry of the member's own primary calendar overlapping
        ``[time_min, time_max)`` (RFC3339 ``Z`` stamps), recurrences expanded,
        each as :func:`meeting` puts it: guests' addresses, organizer, place,
        link and series id included (#178). :meth:`list_events` stays the time
        picker's read and asks for none of those. Nothing is left out here;
        the caller decides which entries count. Never log what this returns."""
        items: list[dict[str, Any]] = []
        page: Optional[str] = None
        for _ in range(4):
            params: dict[str, Any] = {
                "singleEvents": "true",
                "orderBy": "startTime",
                "timeMin": time_min,
                "timeMax": time_max,
                "maxResults": 250,
                "fields": f"items({_MEETING_FIELDS}),nextPageToken",
            }
            if page:
                params["pageToken"] = page
            data = await self._request("GET", "/calendars/primary/events", params=params)
            items.extend(meeting(e) for e in data.get("items") or [])
            page = data.get("nextPageToken")
            if not page:
                break
        return items

    async def delete_event(self, event_id: str, *, send_updates: str = "all") -> None:
        """Cancel an event (attendees get the cancellation email unless
        ``send_updates="none"`` — used when rolling back a never-invited
        event). An event that is already gone (404) or already cancelled (410)
        counts as done."""
        await self._request(
            "DELETE",
            f"/calendars/primary/events/{event_id}",
            params={"sendUpdates": send_updates},
            ok_statuses=(404, 410),
        )
        log.info("calendar event cancelled as %s -> %s", self.mailbox, event_id)


# --- pure helpers (no HTTP) ---------------------------------------------------


def event_times(date_start: str, date_end: Optional[str]) -> tuple[dict, dict]:
    """CRM ``"YYYY-MM-DD HH:MM:SS"`` UTC stamps -> Calendar start/end objects.

    A missing/blank ``dateEnd`` defaults to start + 60 minutes (the CRM
    duration field's default)."""

    def parse(stamp: str) -> datetime:
        return datetime.strptime(stamp.strip(), "%Y-%m-%d %H:%M:%S")

    try:
        start = parse(date_start)
    except (ValueError, AttributeError, TypeError) as exc:
        raise CalendarError(f"session has no usable start time: {date_start!r}") from exc
    try:
        end = parse(date_end) if date_end and str(date_end).strip() else None
    except (ValueError, TypeError):
        end = None
    if end is None or end <= start:
        end = start + timedelta(minutes=60)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    return {"dateTime": start.strftime(fmt)}, {"dateTime": end.strftime(fmt)}


def build_event_body(
    *,
    summary: str,
    description: str,
    date_start: str,
    date_end: Optional[str],
    attendee_emails: list[str],
    request_id: Optional[str] = None,
    external_link: Optional[str] = None,
) -> dict[str, Any]:
    """Assemble a Calendar event resource.

    ``request_id`` set => ask Google to create a Meet conference on the event.
    ``external_link`` set (a hand-typed non-Meet meeting link) => no conference;
    the link goes into ``location`` and the description instead.
    """
    start, end = event_times(date_start, date_end)
    body: dict[str, Any] = {
        "summary": summary,
        "description": description,
        "start": start,
        "end": end,
        "attendees": [{"email": e} for e in attendee_emails],
    }
    if request_id:
        body["conferenceData"] = {
            "createRequest": {
                "requestId": request_id,
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        }
    elif external_link:
        body["location"] = external_link
        body["description"] = f"{description}\nJoin: {external_link}".strip()
    return body


def _utc_stamp(rfc3339: str) -> str:
    """RFC3339 (any offset) -> the CRM-style UTC ``"YYYY-MM-DD HH:MM:SS"``."""
    dt = datetime.fromisoformat(rfc3339.replace("Z", "+00:00"))
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def busy_intervals(
    events: list[dict[str, Any]], *, exclude_event_id: Optional[str] = None
) -> list[dict[str, str]]:
    """Calendar events -> the blocks that actually claim the user's time, as
    UTC stamps (``start``/``end``) plus the event ``summary`` for the tooltip.

    Skipped: cancelled events, "free" (transparent) events, all-day events
    (date-only — they don't block a meeting slot), events the user declined,
    and ``exclude_event_id`` (the session being edited — its own event isn't a
    conflict with itself). A malformed event is dropped, never fatal."""
    out: list[dict[str, str]] = []
    for ev in events or []:
        if exclude_event_id and ev.get("id") == exclude_event_id:
            continue
        if ev.get("status") == "cancelled" or ev.get("transparency") == "transparent":
            continue
        start = (ev.get("start") or {}).get("dateTime")
        end = (ev.get("end") or {}).get("dateTime")
        if not start or not end:  # all-day events carry date-only start/end
            continue
        if any(
            a.get("self") and a.get("responseStatus") == "declined"
            for a in ev.get("attendees") or []
        ):
            continue
        try:
            out.append({
                "start": _utc_stamp(start),
                "end": _utc_stamp(end),
                "summary": ev.get("summary") or "(busy)",
            })
        except ValueError:
            log.warning("unparseable event time on %s — skipped", ev.get("id"))
    return out


#: Google's ``responseStatus`` in the words a member reads (#140, SI5). Google
#: reports ``needsAction`` both for a guest who has not answered and for one
#: whose calendar (Outlook, for one) never tells Google, so the two cannot be
#: told apart here.
REPLY_ACCEPTED = "Accepted"
REPLY_DECLINED = "Declined"
REPLY_MAYBE = "Maybe"
REPLY_NONE = "No answer yet"
REPLY_WORDS = {
    "accepted": REPLY_ACCEPTED,
    "declined": REPLY_DECLINED,
    "tentative": REPLY_MAYBE,
    "needsAction": REPLY_NONE,
}


def attendee_replies(event: dict[str, Any]) -> dict[str, str]:
    """An event's invitees and their answers: address (lower-cased) to
    Accepted, Declined, Maybe or No answer yet. The organizer's own entry is
    left out; an answer Google reports in a word not known here reads as No
    answer yet; an entry with no address is dropped."""
    out: dict[str, str] = {}
    for a in (event or {}).get("attendees") or []:
        if not isinstance(a, dict) or a.get("organizer"):
            continue
        email = str(a.get("email") or "").strip().lower()
        if email:
            out[email] = REPLY_WORDS.get(str(a.get("responseStatus") or ""), REPLY_NONE)
    return out


#: What :meth:`CalendarClient.get_meeting` and ``list_meetings`` ask for.
_MEETING_FIELDS = (
    "id,status,transparency,summary,location,start,end,recurrence,recurringEventId,"
    "hangoutLink,conferenceData(entryPoints(entryPointType,uri)),"
    "organizer(email,displayName,self),"
    "attendees(email,displayName,self,organizer,resource,responseStatus)"
)


def meeting(event: dict[str, Any]) -> dict[str, Any]:
    """One Google event in the application's words (#178). Pure.

    ``start`` and ``end`` are the CRM's UTC stamps, None for an all-day entry
    or a time that cannot be read; ``startLocal`` is Google's own start, with
    its offset, and ``timeZone`` the entry's zone. ``organizer`` is
    ``{email, name, self}``; ``self`` is true only when Google says the entry
    is the member's own, so a missing organizer reads as somebody else's.
    ``guests`` are the invited people other than the member, the organizer
    included where Google lists one, rooms left out: ``{email, name}``."""
    event = event or {}
    start, end = event.get("start") or {}, event.get("end") or {}

    def stamp(when: dict[str, Any]) -> Optional[str]:
        try:
            return _utc_stamp(when["dateTime"])
        except (KeyError, TypeError, ValueError, AttributeError):
            return None

    people = [a for a in event.get("attendees") or [] if isinstance(a, dict)]

    def person(a: dict[str, Any]) -> dict[str, str]:
        return {"email": str(a.get("email") or "").strip().lower(),
                "name": str(a.get("displayName") or "").strip()}

    guests: list[dict[str, str]] = []
    for a in people:
        p = person(a)
        if (p["email"] and not a.get("self") and not a.get("resource")
                and p["email"] not in {g["email"] for g in guests}):
            guests.append(p)
    organizer = event.get("organizer") or {}
    who = person(organizer)
    if not who["name"]:
        who["name"] = next((g["name"] for g in guests if g["email"] == who["email"]), "")
    place = str(event.get("location") or "").strip()
    return {
        "id": str(event.get("id") or ""),
        "seriesId": str(event.get("recurringEventId") or ""),
        "repeats": bool(event.get("recurrence")),   # the series itself, not one date
        "title": str(event.get("summary") or "").strip(),
        "start": stamp(start),
        "end": stamp(end),
        "startLocal": start.get("dateTime") or None,
        "timeZone": str(start.get("timeZone") or ""),
        "allDay": bool(start.get("date")) and not start.get("dateTime"),
        "cancelled": event.get("status") == "cancelled",
        "free": event.get("transparency") == "transparent",
        "declined": any(a.get("self") and a.get("responseStatus") == "declined" for a in people),
        "location": place,
        "link": meet_link(event) or _first_link(place),
        "organizer": {**who, "self": bool(organizer.get("self"))},
        "guests": guests,
    }


def _first_link(text: str) -> str:
    """The first web address in an entry's place, where many people put the
    link of their meeting; "" when there is none."""
    return next((w.strip("<>(),;") for w in text.split()
                 if w.strip("<>(),;").lower().startswith("https://")), "")


def meet_link(event: dict[str, Any]) -> str:
    """The event's Meet URL: ``hangoutLink``, else the video entry point."""
    if event.get("hangoutLink"):
        return event["hangoutLink"]
    for ep in (event.get("conferenceData") or {}).get("entryPoints") or []:
        if ep.get("entryPointType") == "video" and ep.get("uri"):
            return ep["uri"]
    return ""
