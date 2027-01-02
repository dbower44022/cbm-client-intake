"""Events & Webinars — the CRM read/derive layer.

Everything the website and (later) the staff app need from ``CEvent`` /
``CEventRegistration``, plus the derived numbers.

Two rules this module exists to enforce:

**1. Nothing is served publicly unless the visibility rule allows it.**
``CEvent`` is also the organisation's calendar entity — it holds internal team
meetings and mentoring-session mirrors. Whether an event may be shown, where
and from when is decided in ONE place, :mod:`events.visibility` ("Show this
event" ticked, audience Public, display time passed, not cancelled). Every
public read goes through :func:`_public_where` AND re-checks each row with
``visibility.is_shown``. Do not hand-roll a public query elsewhere.

**2. Counts are computed, never stored.** Registered/attended/show-rate/seats
remaining are derived from the registration rows on every read
(:func:`event_summary`). No denormalised totals exist, so none can drift — the
same ruling applied to funder contributions.

Times: the CRM speaks UTC over the API; the public payload carries both the UTC
instant and pre-formatted Cleveland-local display strings so the website does no
timezone maths (EV-85).
"""

from __future__ import annotations

import base64
import logging
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Optional
from zoneinfo import ZoneInfo

from core.crm_upsert import find_create_or_fill
from core import contact_details, photo_metadata
from core.espo import EspoApi, EspoError, is_forbidden, is_not_found
from core.youtube import thumbnail_url, video_id_from_url

from . import config as cfg
from . import visibility

log = logging.getLogger("cbm_intake.events")

_PAGE = 200
#: How many event ids to put in one `in` filter.
_ID_CHUNK = 100
_LOCAL = ZoneInfo(cfg.PUBLIC_TIMEZONE)

#: CRM datetime wire format.
_FMT = "%Y-%m-%d %H:%M:%S"

#: Enum fields on CEvent, from the one spec that also drives the form.
_ENUM_FIELD_NAMES = frozenset(f.name for f in cfg.EVENT_FIELDS if f.type == "enum")
#: Multiple-choice fields (F2/F3: the reach's chapters, the team limit).
_MULTI_FIELD_NAMES = frozenset(f.name for f in cfg.EVENT_FIELDS if f.type == "multiEnum")
#: Every field whose options the editor reads live.
# ``duration`` rides along: EspoCRM's duration field carries its own option
# list (seconds), and the shared Duration control offers the CRM's list when it
# is given one — without it the control falls back to its built-in presets, and
# a choice added in the CRM (75 minutes, 10-18-26) never reaches the editor.
_OPTION_FIELD_NAMES = ("status", *(
    f.name for f in cfg.EVENT_FIELDS if f.type in ("enum", "multiEnum", "duration")
))


class EventError(RuntimeError):
    """A problem the caller should surface, not a CRM transport failure."""


class PresenterNotFound(EventError):
    """No such presenter entry on THIS event — a 404, worded like an unknown id."""


class DuplicatePresenter(EventError):
    """The person is already a presenter on this event — a 409."""


# --- time helpers ----------------------------------------------------------


def parse_crm_datetime(value: Optional[str]) -> Optional[datetime]:
    """Parse an EspoCRM datetime, which is always UTC despite carrying no
    offset (the v0.39.2 lesson: treating these as local silently shifts every
    event by 4-5 hours)."""
    if not value:
        return None
    text = str(value).strip().replace("T", " ").removesuffix("Z")
    for fmt in (_FMT, "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def to_crm_datetime(value: datetime) -> str:
    """Render a datetime for the CRM wire format (UTC, no offset)."""
    return value.astimezone(timezone.utc).strftime(_FMT)


def to_local(value: datetime) -> datetime:
    return value.astimezone(_LOCAL)


def _fmt_time_range(start: datetime, end: Optional[datetime], label: str) -> str:
    """The website's time band, e.g. ``2:00 PM - 3:30 PM | WEBINAR``."""
    def clock(moment: datetime) -> str:
        return moment.strftime("%-I:%M %p")

    local_start = to_local(start)
    span = clock(local_start)
    if end:
        span = f"{span} - {clock(to_local(end))}"
    return f"{span} | {label.upper()}" if label else span


# --- slugs -----------------------------------------------------------------


def slugify(name: str) -> str:
    """A URL segment for the per-event page (EV-06)."""
    normalised = unicodedata.normalize("NFKD", name or "")
    ascii_only = normalised.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_only).strip("-").lower()
    return slug[:90] or "event"


def unique_slug(name: str, taken: Iterable[str]) -> str:
    """``slugify`` with a numeric suffix when the slug is already in use.

    Mirrors the userName-collision handling in mentor provisioning: never fail,
    never overwrite someone else's URL.
    """
    used = {s for s in taken if s}
    base = slugify(name)
    if base not in used:
        return base
    for suffix in range(2, 1000):
        candidate = f"{base}-{suffix}"
        if candidate not in used:
            return candidate
    raise EventError(f"Could not find a free slug for {name!r}.")


async def existing_slugs(client: EspoApi) -> set[str]:
    rows = await _all_events(client, select="id,slug", where=None)
    return {r.get("slug") for r in rows if r.get("slug")}


# --- CRM reads -------------------------------------------------------------


async def _all_events(
    client: EspoApi,
    *,
    select: str,
    where: Optional[list[dict[str, Any]]],
    order_by: str = "dateStart",
    order: str = "asc",
    limit: int = 1000,
) -> list[dict[str, Any]]:
    """Paginated list, so a growing archive never silently truncates."""
    rows: list[dict[str, Any]] = []
    offset = 0
    while len(rows) < limit:
        data = await client.list(
            cfg.EVENT,
            select=select,
            where=where,
            max_size=min(_PAGE, limit - len(rows)),
            offset=offset,
            order_by=order_by,
            order=order,
        )
        page = data.get("list", [])
        rows.extend(page)
        offset += len(page)
        if len(page) < _PAGE or offset >= int(data.get("total") or 0):
            break
    return rows


async def live_event_fields(client: EspoApi) -> frozenset[str]:
    """Which of the F2/F3 fields the live CRM has (CRM = truth).

    A client with no metadata reader (the dry-run client, simple test fakes) has
    none of them, which is exactly the behaviour before those fields existed.
    A metadata read that FAILS raises: the visibility filter depends on this
    answer, and guessing "absent" during an outage would drop the audience
    filter and put Internal events on the public pages.
    """
    reader = getattr(client, "metadata", None)
    if reader is None:
        return frozenset()
    fields = await reader(f"entityDefs.{cfg.EVENT}.fields") or {}
    return frozenset(name for name in cfg.DETECTED_FIELDS if name in fields)


def _public_where(
    extra: Optional[list[dict[str, Any]]] = None,
    *,
    fields: Iterable[str] = (),
    now: Optional[datetime] = None,
) -> list[dict[str, Any]]:
    """The non-negotiable public filter — :mod:`events.visibility`'s rule as CRM
    ``where`` clauses, for the fields the live CRM has. Every public read starts
    here, and then re-checks each row with ``visibility.is_shown``.
    """
    where = visibility.public_where_clauses(fields, now)
    if extra:
        where.extend(extra)
    return where


def _shown_publicly(
    rows: list[dict[str, Any]], now: Optional[datetime] = None
) -> list[dict[str, Any]]:
    return [r for r in rows if visibility.is_shown(r, visibility.SURFACE_PUBLIC, now=now)]


async def list_upcoming(
    client: EspoApi, *, now: Optional[datetime] = None
) -> list[dict[str, Any]]:
    """Published, non-cancelled events starting from now, soonest first."""
    moment = now or datetime.now(timezone.utc)
    # A little slack so an event that has just started still shows while it runs.
    horizon = moment - timedelta(hours=2)
    fields = await live_event_fields(client)
    rows = await _all_events(
        client,
        select=cfg.PUBLIC_SELECT,
        where=_public_where(
            [{"type": "after", "attribute": "dateStart", "value": to_crm_datetime(horizon)}],
            fields=fields, now=moment,
        ),
        order_by="dateStart",
        order="asc",
    )
    return _shown_publicly(rows, moment)


async def published_recordings(client: EspoApi) -> list[dict[str, Any]]:
    """Every past published event that has a recording, newest first.

    One read. The filtering below is pure, so the topic list and the filtered
    results come from the same fetch rather than one query each.
    """
    fields = await live_event_fields(client)
    now = datetime.now(timezone.utc)
    rows = await _all_events(
        client,
        select=cfg.PUBLIC_SELECT,
        where=_public_where(fields=fields, now=now),
        order_by="dateStart",
        order="desc",
        limit=1000,
    )
    return [r for r in _shown_publicly(rows, now) if (r.get("recordingUrl") or "").strip()]


def event_topics(event: dict[str, Any]) -> list[str]:
    """The topics an event carries, whichever field this CRM holds them in (F1).

    A row read from a CRM that HAS ``topics`` carries the key (a list, or null
    for an event never given one), and that list is the whole answer — even
    when it is empty, because the single ``topic`` is retired on such a CRM
    (design § 3) and reading it as a fallback would resurrect a value staff
    had deliberately cleared. A row WITHOUT the key comes from a CRM before
    the change (selecting an attribute the CRM lacks is silently ignored,
    verified 09-29-26), where the single topic is the only one there is.
    """
    if cfg.TOPICS_FIELD in event:
        values = event.get(cfg.TOPICS_FIELD) or []
        if isinstance(values, str):
            values = [values]
        return list(dict.fromkeys(
            v.strip() for v in values if isinstance(v, str) and v.strip()
        ))
    single = (event.get(cfg.TOPIC_FIELD) or "").strip()
    return [single] if single else []


async def live_topic_order(client: EspoApi) -> Optional[list[str]]:
    """The topic list in the CRM's own order, or None when it cannot be read.

    F1-1 makes the list a thing the CRM administrator changes, so the public
    filter should sort a value they add where the CRM puts it, not last. Read
    from the field the live CRM holds topics in; ``cfg.TOPIC_ORDER`` is the
    fallback the caller applies when this answers None.
    """
    reader = getattr(client, "metadata_enum_options", None)
    if reader is None:
        return None
    try:
        fields = await live_event_fields(client)
        name = cfg.TOPICS_FIELD if cfg.TOPICS_FIELD in fields else cfg.TOPIC_FIELD
        options = await reader(cfg.EVENT, name)
    except (EspoError, ValueError):
        return None
    return [o for o in (options or []) if isinstance(o, str) and o] or None


def recording_topics(
    rows: list[dict[str, Any]], *, order: Optional[Iterable[str]] = None
) -> list[str]:
    """The topics that actually have a recording, in the CRM's own order.

    Derived from the recordings rather than from the CRM's ten curated options,
    because a filter offering a topic with nothing behind it is a dead end — the
    visitor picks it and the panel empties. Deliberately NOT narrowed by the
    current search, so the list does not shift under the reader between one
    search and the next. A recording with several topics (F1-2) counts under
    each of them. ``order`` is the live option order; ``cfg.TOPIC_ORDER`` when
    it could not be read.
    """
    present = {t for r in rows for t in event_topics(r)}
    sequence = list(order) if order else list(cfg.TOPIC_ORDER)
    ordered = [t for t in sequence if t in present]
    # Anything the CRM has since added to the enum, or a stored value that has
    # drifted out of it, still appears rather than vanishing from the filter.
    return ordered + sorted(present - set(ordered))


def filter_recordings(
    rows: list[dict[str, Any]], *, query: str = "", topic: str = "", limit: int = 50
) -> list[dict[str, Any]]:
    """Search and topic filter, both server-side (EV-04), so the browser never
    receives the whole archive to sift. Pure — testable without a CRM. A chosen
    topic matches a recording carrying it among others (F1-2)."""
    hits = rows
    wanted = (topic or "").strip().lower()
    if wanted:
        hits = [r for r in hits if wanted in [t.lower() for t in event_topics(r)]]
    needle = (query or "").strip().lower()
    if needle:
        hits = [
            r for r in hits
            if needle in " ".join(
                [str(r.get("name") or ""), str(r.get("description") or ""),
                 *event_topics(r)]
            ).lower()
        ]
    return hits[: max(1, limit)]


async def list_recordings(
    client: EspoApi, *, query: str = "", limit: int = 50, topic: str = ""
) -> list[dict[str, Any]]:
    """Past published events that have a recording, newest first, filtered."""
    return filter_recordings(
        await published_recordings(client), query=query, topic=topic, limit=limit
    )


async def get_by_slug(client: EspoApi, slug: str) -> Optional[dict[str, Any]]:
    """One published event by its URL slug (EV-06), or None.

    Deliberately goes through the public filter: an unpublished event's page
    must 404 rather than leak an internal calendar entry to anyone who guesses
    the URL.
    """
    if not slug:
        return None
    fields = await live_event_fields(client)
    now = datetime.now(timezone.utc)
    rows = await _all_events(
        client,
        select=cfg.PUBLIC_SELECT,
        where=_public_where([{"type": "equals", "attribute": "slug", "value": slug}],
                            fields=fields, now=now),
        limit=2,
    )
    rows = _shown_publicly(rows, now)
    return rows[0] if rows else None


async def list_registrations(client: EspoApi, event_id: str) -> list[dict[str, Any]]:
    """Every registration row for one event."""
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        data = await client.list(
            cfg.REGISTRATION,
            select=cfg.REGISTRATION_SELECT,
            where=[{"type": "equals", "attribute": "eventId", "value": event_id}],
            max_size=_PAGE,
            offset=offset,
        )
        page = data.get("list", [])
        rows.extend(page)
        offset += len(page)
        if len(page) < _PAGE or offset >= int(data.get("total") or 0):
            break
    return rows


# --- derived numbers -------------------------------------------------------


def summarise(
    registrations: list[dict[str, Any]], capacity: Optional[int] = None
) -> dict[str, Any]:
    """Counts for one event, computed from its registration rows.

    Never stored (EV-35). ``showRate`` is attended / (attended + no-show) — it
    deliberately excludes cancellations and waitlisted people, who were never
    expected in the room.
    """
    counts = {
        "registered": 0, "waitlisted": 0, "cancelled": 0,
        "attended": 0, "noShow": 0,
    }
    minutes: list[int] = []
    for row in registrations:
        status = row.get("attendanceStatus")
        if status == cfg.REG_WAITLISTED:
            counts["waitlisted"] += 1
        elif status == cfg.REG_CANCELLED:
            counts["cancelled"] += 1
        elif status == cfg.REG_ATTENDED:
            counts["attended"] += 1
            counts["registered"] += 1
        elif status == cfg.REG_NO_SHOW:
            counts["noShow"] += 1
            counts["registered"] += 1
        elif status == cfg.REG_REGISTERED:
            counts["registered"] += 1
        if status == cfg.REG_ATTENDED and isinstance(row.get("minutesAttended"), int):
            minutes.append(row["minutesAttended"])

    resolved = counts["attended"] + counts["noShow"]
    counts["showRate"] = (
        round(counts["attended"] / resolved, 3) if resolved else None
    )
    counts["averageMinutes"] = (
        round(sum(minutes) / len(minutes)) if minutes else None
    )
    counts["seatsRemaining"] = seats_remaining(capacity, counts["registered"])
    return counts


def seats_remaining(capacity: Optional[int], taken: int) -> Optional[int]:
    """None means unlimited — an empty or zero capacity is not a full event."""
    if not capacity or capacity <= 0:
        return None
    return max(0, capacity - taken)


async def event_summary(
    client: EspoApi, event: dict[str, Any]
) -> dict[str, Any]:
    """:func:`summarise` for a single event record, reading its registrations."""
    registrations = await list_registrations(client, event["id"])
    return summarise(registrations, event.get("venueCapacity"))


async def summaries_for(
    client: EspoApi, events: list[dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Counts for MANY events in a couple of queries, not one per event.

    The obvious loop (``event_summary`` per row) is an N+1: the staff grid
    lists every event, so on a real CRM that was ~100 sequential round-trips
    and several seconds of blank page. Here the registrations are fetched in
    batches with an ``in`` filter and grouped in Python.
    """
    ids = [e["id"] for e in events if e.get("id")]
    by_event: dict[str, list[dict[str, Any]]] = {i: [] for i in ids}
    for chunk_start in range(0, len(ids), _ID_CHUNK):
        chunk = ids[chunk_start: chunk_start + _ID_CHUNK]
        offset = 0
        while True:
            data = await client.list(
                cfg.REGISTRATION,
                select=cfg.REGISTRATION_SELECT,
                where=[{"type": "in", "attribute": "eventId", "value": chunk}],
                max_size=_PAGE,
                offset=offset,
            )
            rows = data.get("list", [])
            for row in rows:
                by_event.setdefault(row.get("eventId"), []).append(row)
            offset += len(rows)
            if len(rows) < _PAGE or offset >= int(data.get("total") or 0):
                break
    return {
        e["id"]: summarise(by_event.get(e["id"], []), e.get("venueCapacity"))
        for e in events if e.get("id")
    }


# --- public payload --------------------------------------------------------


def registration_open(
    event: dict[str, Any], *, now: Optional[datetime] = None,
    seats_left: Optional[int] = None,
) -> bool:
    """Is registration still open? (EV-14, EV-15)

    Closes at ``registrationCloses`` when set, otherwise at ``dateStart``.

    **A full event is NOT closed** (EV-15): beyond the cap a registrant is
    recorded as Waitlisted and promoted when a seat frees. Until 12-07-26 a
    full event read as closed here, so the public page hid its form and no
    visitor could ever reach the waiting list (found in the Association's
    events check; Doug, option A). ``seats_left`` is accepted and ignored so
    callers need not change; "full" is its own field in the public payload.
    """
    moment = now or datetime.now(timezone.utc)
    if event.get("status") == cfg.STATUS_CANCELLED:
        return False
    if visibility.shown_for_recording(event, moment):
        # Held, and shown for its recording only (#160): D3-1 still takes no
        # registration without a join link, whatever closing date was left.
        return False
    closes = parse_crm_datetime(event.get("registrationCloses")) or parse_crm_datetime(
        event.get("dateStart")
    )
    return bool(closes and moment < closes)


def _type_label(event: dict[str, Any]) -> str:
    """The word in the time band. The live page shows ``WEBINAR``."""
    fmt = event.get("format")
    if fmt == cfg.FORMAT_IN_PERSON:
        return "In Person"
    if fmt == cfg.FORMAT_HYBRID:
        return "Hybrid"
    return "Webinar"


def public_image_url(event: dict[str, Any], *, base_url: str = "") -> str:
    """Absolute URL of this event's uploaded graphic, or "" when it has none.

    Points at THIS app's public image proxy, not at EspoCRM — the browser can't
    reach the CRM. The attachment id rides as ``?v=`` so the response can be
    cached hard while still changing the URL when the picture is replaced.

    ``base_url`` is the app's own public root (``APP_BASE_URL``). With it unset
    the URL is site-relative, which still works for a same-origin caller and is
    what the WordPress proxy will rewrite anyway.
    """
    attachment_id = event.get("eventGraphicId") or ""
    slug = event.get("slug") or ""
    if not attachment_id or not slug:
        return ""
    path = f"/api/events/{slug}/image?v={attachment_id[:12]}"
    return f"{base_url.rstrip('/')}{path}" if base_url else path


def public_event(
    event: dict[str, Any],
    *,
    base_url: str = "",
    api_base_url: str = "",
    default_image: str = "",
    seats_left: Optional[int] = None,
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    """Shape one event for the public API.

    **The key names are a compatibility contract, not a design.** They match
    what the Apps Script returns today so the website's existing rendering code
    ports across with near-zero change — including ``topic`` meaning the event
    *title* (Zoom's vocabulary). The CRM's subject category is exposed
    separately as ``category``. See the note in ``events/config.py``.
    """
    start = parse_crm_datetime(event.get("dateStart"))
    end = parse_crm_datetime(event.get("dateEnd"))
    local = to_local(start) if start else None
    duration_seconds = event.get("duration")
    if not duration_seconds and start and end:
        duration_seconds = int((end - start).total_seconds())

    video_id = video_id_from_url(event.get("recordingUrl") or "")
    slug = event.get("slug") or ""
    topics = event_topics(event)

    payload: dict[str, Any] = {
        # --- the existing contract (do not rename) ---
        "topic": event.get("name") or "",          # the TITLE (Zoom vocabulary)
        "summary": (event.get("description") or "").strip(),
        "date": local.strftime("%Y-%m-%d") if local else None,
        "month": local.strftime("%B %Y") if local else None,
        "monthShort": local.strftime("%b") if local else None,
        "day": local.strftime("%-d") if local else None,
        "time": _fmt_time_range(start, end, _type_label(event)) if start else "",
        "durationHrs": round(duration_seconds / 3600, 2) if duration_seconds else None,
        "webinarId": event.get("zoomWebinarId") or "",
        # --- additive ---
        "id": event.get("id"),
        "slug": slug,
        "url": f"{base_url.rstrip('/')}/{slug}" if base_url and slug else "",
        "startsAtUtc": start.isoformat() if start else None,
        "endsAtUtc": end.isoformat() if end else None,
        "eventType": event.get("eventType") or "",
        "format": event.get("format") or "",
        # The CRM subject categories (F1-2). ``category`` keeps the contract's
        # shape — one string, the first topic — and ``categories`` carries all.
        "category": (topics[0] if topics else ""),
        "categories": topics,
        "location": (event.get("location") or "").strip(),
        "status": event.get("status") or "",
        "seatsRemaining": seats_left,
        "registrationOpen": registration_open(event, now=now, seats_left=seats_left),
        # Full but open: a registration now joins the waiting list (EV-15).
        "full": seats_left is not None and seats_left <= 0,
        # D3-4: an Outside host's link. When set, the Register button sends the
        # visitor there and our own sign-up is not offered. "" otherwise.
        "hostUrl": visibility.host_url(event),
        "recordingUrl": event.get("recordingUrl") or "",
        "videoId": video_id or "",
        "thumbnailUrl": thumbnail_url(video_id) if video_id else "",
        # An uploaded graphic WINS over the derived YouTube thumbnail: if
        # someone took the trouble to make a card image, use it. Blank when
        # there is none, so the renderer falls back to thumbnailUrl.
        "imageUrl": public_image_url(event, base_url=api_base_url),
    }
    # LAST fallback, after the event's own graphic and after a recording's video
    # thumbnail: the configured house image. Ordering matters — a recorded
    # webinar's own still frame says more about it than a generic card, so the
    # default only fills a hole neither of the other two could.
    if not payload["imageUrl"] and not payload["thumbnailUrl"] and default_image:
        payload["imageUrl"] = default_image
    return payload


def public_event_detail(event: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
    """:func:`public_event` plus the long-form content for the per-event page."""
    payload = public_event(event, **kwargs)
    payload["overview"] = event.get("eventOverview") or ""
    payload["syllabus"] = event.get("eventSyllabus") or ""
    # EH13: an Other platform's shared link never reaches a public page, and a
    # Zoom Meeting's general link would register people behind our back.
    from . import hosting

    payload["joinUrl"] = hosting.public_join_url(event)
    return payload


def public_recording(
    event: dict[str, Any], *, base_url: str = "", api_base_url: str = "",
    default_image: str = "",
) -> dict[str, Any]:
    """One row of the recorded-webinar library."""
    start = parse_crm_datetime(event.get("dateStart"))
    local = to_local(start) if start else None
    video_id = video_id_from_url(event.get("recordingUrl") or "")
    slug = event.get("slug") or ""
    topics = event_topics(event)
    return {
        "id": event.get("id"),
        "title": event.get("name") or "",
        "summary": (event.get("description") or "").strip(),
        "date": local.strftime("%Y-%m-%d") if local else None,
        "dateLabel": local.strftime("%b %-d, %Y").upper() if local else "",
        "category": (topics[0] if topics else ""),
        "categories": topics,
        "recordingUrl": event.get("recordingUrl") or "",
        "videoId": video_id or "",
        "thumbnailUrl": thumbnail_url(video_id) if video_id else "",
        "slug": slug,
        "url": f"{base_url.rstrip('/')}/{slug}" if base_url and slug else "",
        # A recording always has a video thumbnail to fall back on, so the
        # default is reached only when the video id could not be read.
        "imageUrl": (
            public_image_url(event, base_url=api_base_url)
            or ("" if video_id else default_image)
        ),
    }


async def upcoming_payload(
    client: EspoApi,
    *,
    base_url: str = "",
    api_base_url: str = "",
    default_image: str = "",
    now: Optional[datetime] = None,
) -> list[dict[str, Any]]:
    """The public calendar, with seat counts.

    Seat counts need one registration query per event, which is fine at this
    volume (a handful of upcoming events) and is skipped entirely for events
    with no capacity set.
    """
    events = await list_upcoming(client, now=now)
    payload: list[dict[str, Any]] = []
    for event in events:
        seats_left = None
        if event.get("venueCapacity"):
            try:
                seats_left = (await event_summary(client, event))["seatsRemaining"]
            except EspoError as exc:  # counts are a nicety; never fail the page
                log.warning("event %s: could not count registrations: %s",
                            event.get("id"), exc)
        payload.append(
            public_event(
                event,
                base_url=base_url,
                api_base_url=api_base_url,
                default_image=default_image,
                seats_left=seats_left,
                now=now,
            )
        )
    return payload


# --- cancellation + waitlist promotion (Phase 3) ---------------------------


async def cancel_registration(
    client: EspoApi, registration_id: str, *, settings: Any = None
) -> dict[str, Any]:
    """Cancel one registration from its self-service link (EV-16).

    Frees the seat, removes the person from Zoom, and promotes the
    longest-waiting person off the waitlist. Every downstream step is
    best-effort: the cancellation itself must succeed even if Zoom is down,
    because the registrant has been told it worked.
    """
    try:
        registration = await client.get(cfg.REGISTRATION, registration_id)
    except EspoError:
        return {"ok": False, "reason": "not found"}
    if not registration:
        return {"ok": False, "reason": "not found"}

    if registration.get("attendanceStatus") == cfg.REG_CANCELLED:
        # Clicking the link twice is not an error.
        return {"ok": True, "alreadyCancelled": True,
                "message": "Your registration was already cancelled."}

    await client.update(cfg.REGISTRATION, registration_id, {
        "attendanceStatus": cfg.REG_CANCELLED,
        "cancellationDate": to_crm_datetime(datetime.now(timezone.utc)),
        "cancellationReason": "Cancelled by the registrant",
    })

    await _remove_from_zoom(client, registration, settings)

    promoted = None
    event_id = registration.get("eventId")
    if event_id:
        promoted = await _promote_from_waitlist(client, event_id, settings)

    return {
        "ok": True,
        "message": "Your registration has been cancelled.",
        "promoted": bool(promoted),
    }


def registrant_zoom(settings: Any, event: dict[str, Any]) -> tuple[Any, str, str]:
    """``(api, product, reason)`` for registering people on the event's Zoom
    event. ``api`` is None with the reason when there is nothing to register
    on: no Zoom id, a method that keeps no Zoom registrations, or that Zoom
    integration off. The product is the one the stored id belongs to
    (``hosting.stored_product``), so a registration always lands where the id
    points."""
    from . import hosting

    webinar_id = (event.get("zoomWebinarId") or "").strip()
    product = hosting.stored_product(event)
    if not webinar_id:
        return None, product, "the event has no Zoom webinar or meeting"
    if hosting.zoom_product(event) and not hosting.zoom_registration(event):
        return None, product, "the event's Zoom meeting takes no registrations"
    if settings is None:
        return None, product, "no settings"
    api = hosting.zoom_client(settings, product)
    if api is None:
        return None, product, hosting.not_ready_reason(product)
    return api, product, ""


async def _remove_from_zoom(
    client: EspoApi, registration: dict[str, Any], settings: Any
) -> None:
    """Free the Zoom seat too. Best-effort — a stale Zoom registrant is far
    less harmful than a failed cancellation the user was told had worked."""
    registrant_id = (registration.get("zoomRegistrantId") or "").strip()
    if not registrant_id or settings is None:
        return
    try:
        # The webinar id lives on the EVENT — a registration only knows its own
        # id, so it has to be fetched (reading it off the registration returns
        # nothing and the Zoom seat would silently never be freed).
        event = await client.get(cfg.EVENT, registration.get("eventId") or "")
        api, product, _ = registrant_zoom(settings, event or {})
        if api is None:
            return
        await api.cancel_registrant(
            event["zoomWebinarId"].strip(), registrant_id=registrant_id,
            email=registration.get("email") or "", product=product,
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("registration %s: could not cancel the Zoom registrant: %s",
                    registration.get("id"), exc)


async def push_registration_to_zoom(
    settings: Any, client: EspoApi, event: dict[str, Any], registration: dict[str, Any],
) -> dict[str, Any]:
    """Register one existing CRM registration with the event's Zoom webinar or
    meeting and store the person's own join link on the row. Best-effort: a
    failure leaves the registration as it was and is reported, never raised.
    The public door's orchestrator does the same at delivery from the
    submission; this is for a row that already exists (a waitlist promotion,
    a member's portal registration)."""
    if (registration.get("zoomJoinUrl") or "").strip():
        return {"ok": True, "reason": "already registered with Zoom"}
    api, product, reason = registrant_zoom(settings, event)
    if api is None:
        return {"ok": False, "reason": reason}
    try:
        result = await api.add_registrant(
            event["zoomWebinarId"].strip(),
            email=registration.get("email") or "",
            first_name=registration.get("firstName") or "",
            last_name=registration.get("lastName") or "",
            product=product,
        )
        updates = {
            "zoomRegistrantId": str(result.get("registrant_id") or ""),
            "zoomJoinUrl": result.get("join_url") or "",
        }
        await client.update(cfg.REGISTRATION, registration["id"], updates)
        registration.update(updates)
        return {"ok": True, **updates}
    except Exception as exc:  # noqa: BLE001
        log.warning("registration %s: Zoom push failed: %s", registration.get("id"), exc)
        return {"ok": False, "error": str(exc)}


async def _promote_from_waitlist(
    client: EspoApi, event_id: str, settings: Any
) -> Optional[dict[str, Any]]:
    """Move the longest-waiting person into the freed seat (EV-15).

    Returns the promoted row, or None when there is no waitlist or no room.
    Best-effort: a failure leaves the waitlist intact for the next attempt
    rather than half-promoting someone.
    """
    try:
        event = await client.get(cfg.EVENT, event_id)
        capacity = (event or {}).get("venueCapacity")
        if not capacity or capacity <= 0:
            return None  # unlimited: nobody is ever waitlisted
        rows = await list_registrations(client, event_id)
        taken = sum(1 for r in rows if r.get("attendanceStatus") in cfg.SEAT_TAKING)
        if taken >= capacity:
            return None
        waiting = sorted(
            (r for r in rows if r.get("attendanceStatus") == cfg.REG_WAITLISTED),
            key=lambda r: r.get("registrationDate") or r.get("createdAt") or "",
        )
        if not waiting:
            return None
        winner = waiting[0]
        await client.update(cfg.REGISTRATION, winner["id"],
                            {"attendanceStatus": cfg.REG_REGISTERED})
        winner["attendanceStatus"] = cfg.REG_REGISTERED
        log.info("event %s: promoted registration %s off the waitlist",
                 event_id, winner["id"])
        # D3: the seat is theirs now — give them their own join link, then the
        # Seat Offered email (which waits for the link on a public online event).
        if settings is not None:
            await push_registration_to_zoom(settings, client, event, winner)
            from . import confirm
            winner["seatOfferedEmail"] = await confirm.after_promotion(
                settings, client, event, winner)
        return winner
    except Exception as exc:  # noqa: BLE001
        log.warning("event %s: waitlist promotion failed: %s", event_id, exc)
        return None


# --- staff writes (Phase 5) ------------------------------------------------


async def list_events(
    client: EspoApi, *, status: Optional[str] = None, limit: int = 500
) -> list[dict[str, Any]]:
    """The staff grid: EVERY event the user can read, newest first.

    Deliberately NOT filtered by ``publishToWebsite`` — staff need to see the
    internal calendar entries too, if only to notice one wrongly published.
    The frontend defaults its filter to published so the grid opens on the
    workshop programme rather than on 92 team meetings.
    """
    where = None
    if status:
        where = [{"type": "equals", "attribute": "status", "value": status}]
    return await _all_events(
        client, select=cfg.PUBLIC_SELECT, where=where,
        order_by="dateStart", order="desc", limit=limit,
    )


async def field_options(client: EspoApi) -> dict[str, list[str]]:
    """Live enum options for the editor, straight from CRM metadata.

    Read live rather than hard-coded so the CRM stays the source of truth — the
    same reason the mentor and session editors do it. A missing field yields an
    empty list rather than failing the form.
    """
    options: dict[str, list[str]] = {}
    for name in _OPTION_FIELD_NAMES:
        try:
            values = await client.metadata_enum_options(cfg.EVENT, name)
        except (EspoError, ValueError):
            # ValueError: a body that is not JSON. The client now answers None
            # for an empty body, but a field the CRM lacks must never take the
            # whole editor down whatever the transport hands back.
            values = None
        options[name] = [v for v in (values or []) if v]
    return options


async def required_fields(client: EspoApi) -> frozenset[str]:
    """The editor's fields this CRM requires, so that the form says so before
    the CRM refuses the save. Best-effort: none when it cannot be read."""
    reader = getattr(client, "metadata", None)
    if reader is None:
        return frozenset()
    try:
        fields = await reader(f"entityDefs.{cfg.EVENT}.fields") or {}
    except (EspoError, ValueError):
        return frozenset()
    return frozenset(f.name for f in cfg.EVENT_FIELDS
                     if isinstance(fields.get(f.name), dict) and fields[f.name].get("required"))


async def option_labels(client: EspoApi) -> dict[str, dict[str, str]]:
    """The CRM's own display labels for option values, where it has them.

    The chapter list stores each chapter's short label (``boston``) and shows
    its full name, which lives in the CRM's translations, not its metadata.
    Best-effort: without labels the editor shows the stored values.
    """
    reader = getattr(client, "i18n", None)
    if reader is None:
        return {}
    try:
        data = await reader(cfg.EVENT)
    except EspoError:
        return {}
    options = ((data or {}).get(cfg.EVENT) or {}).get("options") or {}
    return {
        name: labels for name, labels in options.items()
        if name in _OPTION_FIELD_NAMES and isinstance(labels, dict)
    }


def editor_fields(available: Iterable[str]) -> list[cfg.EventField]:
    """The field spec, less the feature-detected fields the live CRM does not
    have, and less any field a present one retires (``topic`` once the CRM has
    ``topics``, F1)."""
    present = set(available)
    return [
        f for f in cfg.EVENT_FIELDS
        if (f.name not in cfg.DETECTED_FIELDS or f.name in present)
        and not (f.retired_by and f.retired_by in present)
    ]


def _writable(
    changes: dict[str, Any],
    *,
    allow_managed: bool = False,
    available: Iterable[str] = (),
    current: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Drop anything not in the field spec, and any F2/F3 field the live CRM
    does not have.

    The spec is the whitelist (the SESSION_FIELDS convention): a smuggled
    ``zoomWebinarId`` or an invented attribute never reaches the CRM.

    A conditionally editable app-managed field (``EVENT_CONDITIONAL_EDITS``)
    is accepted only when the record AS SAVED meets its condition — the value
    in this very change set if it carries the deciding field, else the stored
    one in ``current``. The Join URL is the case: typed for an Internal event
    or an Outside host (D3-3), Zoom's for a CBM Zoom webinar, whose posted-back
    value is dropped here rather than overwriting what Zoom wrote. Any one of a
    field's rules unlocks it; a rule whose deciding field the CRM lacks
    unlocks nothing.
    """
    allowed = set(cfg.EVENT_WRITABLE_NAMES if allow_managed else cfg.EVENT_EDIT_NAMES)
    allowed -= set(cfg.DETECTED_FIELDS) - set(available)
    # A retired field is never written once its successor exists (F1): a
    # posted-back ``topic`` on a CRM with ``topics`` is dropped here.
    allowed -= {name for name, by in cfg.RETIRED_BY.items() if by in set(available)}
    if not allow_managed:
        present = set(available)
        stored = current or {}
        from . import hosting

        after = {**stored, **changes}
        for name, rules in cfg.EVENT_CONDITIONAL_EDITS.items():
            for decider, values in rules:
                if decider in cfg.DETECTED_FIELDS and decider not in present:
                    continue
                value = changes[decider] if decider in changes else stored.get(decider)
                # EH3: Other platform's link is typed only while its switch is
                # on; off, the event stays without a link and so unshown.
                if value == cfg.HOSTED_OTHER and not hosting.other_platform_on():
                    continue
                if value in values:
                    allowed.add(name)
                    break
        # An event on Zoom Meetings — members-only included, where the
        # audience rule above would otherwise unlock it — has Zoom's link.
        if "virtualMeetingUrl" in allowed and hosting.zoom_owns_link(after):
            allowed.discard("virtualMeetingUrl")
    return {k: v for k, v in changes.items() if k in allowed}


async def _clean_multi_enums(client: EspoApi, payload: dict[str, Any]) -> None:
    """A multi-choice value is a de-duplicated list of live options.

    EspoCRM refuses the whole save when one value is not an option, so a value
    that has drifted out of the list (a renamed team) is dropped here rather
    than failing the save. Fails open when the options cannot be read.
    """
    for name in _MULTI_FIELD_NAMES & payload.keys():
        value = payload[name]
        if value in (None, ""):
            payload[name] = []
            continue
        if isinstance(value, str):
            value = [value]
        values = [v for v in value if isinstance(v, str) and v.strip()]
        try:
            options = await client.metadata_enum_options(cfg.EVENT, name)
        except EspoError:
            options = None
        if options is not None:
            values = [v for v in values if v in options]
        payload[name] = list(dict.fromkeys(values))


async def _include_own_chapter(
    client: EspoApi,
    payload: dict[str, Any],
    current: dict[str, Any],
    *,
    available: Iterable[str],
    chapter_key: str,
) -> None:
    """The creating chapter is always in an event's reach (Doug's F3 ruling 6).

    Enforced here, on every save, rather than only in the browser, so no
    caller can leave it out. Skipped — with a warning in the log — when this
    chapter's key is not one of the CRM's chapter options, because writing an
    unknown value would fail the whole save.
    """
    key = (chapter_key or "").strip()
    if not key or cfg.REACH_CHAPTERS_FIELD not in set(available):
        return
    chapters = payload.get(cfg.REACH_CHAPTERS_FIELD)
    if chapters is None:
        chapters = list(current.get(cfg.REACH_CHAPTERS_FIELD) or [])
    if key in chapters:
        return
    try:
        options = await client.metadata_enum_options(cfg.EVENT, cfg.REACH_CHAPTERS_FIELD)
    except EspoError:
        options = None
    if not options or key not in options:
        log.warning(
            "chapter key %r is not an option of CEvent.%s; the reach was left alone",
            key, cfg.REACH_CHAPTERS_FIELD,
        )
        return
    payload[cfg.REACH_CHAPTERS_FIELD] = [*chapters, key]


async def create_event(
    client: EspoApi, changes: dict[str, Any], *, chapter_key: str = ""
) -> dict[str, Any]:
    """Create an event, giving it a unique URL slug.

    A new event is Public, reach this chapter, unless the editor says
    otherwise: Event Administration is the public programme's tool, and the
    "Show this event" tick still decides whether it appears at all.
    """
    available = await live_event_fields(client)
    payload = _blank_enums_to_null(_writable(changes, available=available))
    name = (payload.get("name") or "").strip()
    if not name:
        raise EventError("An event needs a title.")
    payload["name"] = name
    payload["slug"] = unique_slug(name, await existing_slugs(client))
    payload.setdefault("status", cfg.STATUS_PLANNED)
    payload.setdefault(cfg.SHOW_FIELD, False)
    _check_host_link(payload, {})
    if cfg.AUDIENCE_FIELD in available and not payload.get(cfg.AUDIENCE_FIELD):
        payload[cfg.AUDIENCE_FIELD] = cfg.AUDIENCE_PUBLIC
    # EH5: a new event without a chosen method starts on its audience's
    # default. The form sends one; this covers any other caller.
    if cfg.HOSTED_BY_FIELD in available and not payload.get(cfg.HOSTED_BY_FIELD):
        from . import hosting

        audience = payload.get(cfg.AUDIENCE_FIELD) or cfg.AUDIENCE_PUBLIC
        payload[cfg.HOSTED_BY_FIELD] = hosting.default_for(audience)
    _check_capacity(payload, {})
    if cfg.REACH_FIELD in available and not payload.get(cfg.REACH_FIELD):
        payload[cfg.REACH_FIELD] = cfg.REACH_THIS
    await _clean_multi_enums(client, payload)
    await _include_own_chapter(client, payload, {}, available=available,
                               chapter_key=chapter_key)
    created = await client.create(cfg.EVENT, payload)
    return await client.get(cfg.EVENT, created["id"], select=cfg.PUBLIC_SELECT)




def _blank_enums_to_null(payload: dict[str, Any]) -> dict[str, Any]:
    """An unset enum is ``null``, never ``""``.

    The editor posts every field rather than only the changed ones, so an event
    with no topic sends ``topic: ""``. EspoCRM's ``topic`` enum has no empty
    option, and it answers ``400 Field validation failure`` — which the router
    used to report as a 502 "the CRM is unavailable".

    Found live on 2026-09-14: publishing an imported recording failed every
    time, and only succeeded once a topic was chosen as well, because that
    replaced the empty string with a real option. Nothing about publishing was
    at fault; the empty enum riding along with it was.

    ``null`` is what EspoCRM means by "no value": accepted for an optional enum,
    and correctly refused for a required one — where the user now gets a message
    naming the field instead of a gateway error.
    """
    return {
        key: (None if key in _ENUM_FIELD_NAMES and value == "" else value)
        for key, value in payload.items()
    }


def _check_host_link(payload: dict[str, Any], current: dict[str, Any]) -> None:
    """D3-3 and EH13: an Outside host's link, or an Other platform's shared
    link, must be a web address a browser can open safely. Checked only for an
    event that is, as saved, on one of those methods; an Internal event's
    typed link keeps its old rules."""
    from . import hosting

    after = {**current, **payload}
    if hosting.method(after) not in (hosting.OUTSIDE, hosting.OTHER):
        return
    link = (payload.get("virtualMeetingUrl") or "").strip()
    if link and not link.lower().startswith("https://"):
        whose = "host's" if hosting.method(after) == hosting.OUTSIDE else "join"
        raise EventError(
            f"The {whose} link must start with https:// — paste the full address "
            "of the join or registration page."
        )


def _check_capacity(payload: dict[str, Any], current: dict[str, Any]) -> None:
    """EH6: a fully online event on Zoom Meetings above the plan's capacity is
    refused, with the reason. A hybrid one is warned after the save (EH14)."""
    from . import hosting

    kind, message = hosting.capacity_check({**current, **payload})
    if kind == "refuse":
        raise EventError(message)


async def overlap_warnings(
    client: EspoApi, event: dict[str, Any], settings: Any = None
) -> list[str]:
    """EH6 and plan § 6 point 5: the other Zoom events under the same event
    host user whose times meet this one's. A warning, never a refusal; a failed
    read warns of nothing rather than failing the save."""
    from datetime import timedelta

    from . import hosting

    window = hosting.busy_window(event)
    if window is None or not hosting.host_of(event, settings):
        return []
    lead = timedelta(minutes=hosting.OVERLAP_LEAD_MINUTES)
    try:
        rows = await _all_events(
            client, select=cfg.PUBLIC_SELECT,
            where=[
                {"type": "before", "attribute": "dateStart",
                 "value": to_crm_datetime(window[1] + lead)},
                {"type": "after", "attribute": "dateEnd",
                 "value": to_crm_datetime(window[0])},
                {"type": "in", "attribute": "format", "value": list(cfg.ONLINE_FORMATS)},
                {"type": "notEquals", "attribute": "status", "value": cfg.STATUS_CANCELLED},
            ],
            limit=200,
        )
    except EspoError as exc:
        log.warning("event %s: the overlap check could not read events: %s",
                    event.get("id"), exc)
        return []
    message = hosting.overlap_warning(event, hosting.overlaps(event, rows, settings), settings)
    return [message] if message else []


async def check_event(
    client: EspoApi, event_id: Optional[str], changes: dict[str, Any],
    *, settings: Any = None, force: bool = False,
) -> dict[str, Any]:
    """The check before a save (the event form's step 5): what the save would
    do in Zoom, named in words (EH6), the refusal it would meet, and its
    warnings. Writes nothing.

    ``{"zoom": {"action", "product", "words"}, "refusal": str, "confirm": [...]}``
    """
    from . import hosting, zoom_sync

    available = await live_event_fields(client)
    current: dict[str, Any] = {}
    if event_id:
        current = dict(await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT) or {})
    payload = _blank_enums_to_null(_writable(changes, available=available, current=current))
    if not event_id and cfg.HOSTED_BY_FIELD in available and not payload.get(cfg.HOSTED_BY_FIELD):
        payload[cfg.HOSTED_BY_FIELD] = hosting.default_for(
            payload.get(cfg.AUDIENCE_FIELD) or cfg.AUDIENCE_PUBLIC, settings)
    after = {**current, **payload}
    if not event_id and cfg.AUDIENCE_FIELD in available and not after.get(cfg.AUDIENCE_FIELD):
        after[cfg.AUDIENCE_FIELD] = cfg.AUDIENCE_PUBLIC

    refusal = ""
    try:
        _check_host_link(payload, current)
        _check_capacity(payload, current)
        if event_id:
            await _refuse_method_change_with_registrants(client, event_id, payload, current)
    except EventError as exc:
        refusal = str(exc)

    action, _ = zoom_sync.decide(after, previous=current if event_id else None,
                                 force=force)
    had = zoom_sync.existing_product(after, current if event_id else None)
    product = hosting.zoom_product(after)
    # Creating an event never calls Zoom (the create endpoint does not sync),
    # so a new event's check names nothing; its first save as shown does.
    words = hosting.publish_words(action, product, had) if event_id else ""
    if words and action in ("create", "replace") and not hosting.ready(
            hosting.method(after), settings):
        words = (f"{hosting.label(hosting.method(after))} is not set up in System "
                 "Settings, so no Zoom event is created yet.")

    # What staff confirm before the save goes ahead: the platform in words
    # and the hosting warnings. Visibility's warnings keep arriving after the
    # save, as they always have.
    confirm = ([words] if words else []) + hosting.warnings(after, settings)
    confirm += await overlap_warnings(client, after, settings)
    return {
        "zoom": {"action": action, "product": product, "words": words},
        "refusal": refusal,
        "confirm": confirm,
    }


async def _refuse_method_change_with_registrants(
    client: EspoApi, event_id: str, payload: dict[str, Any], current: dict[str, Any]
) -> None:
    """EH4: the hosting method is fixed once anyone has registered.

    Changing it would cancel the Zoom event their personal links point at, or
    leave them holding a link for a platform the event no longer uses. Refused
    while anyone is Registered or Waitlisted, naming how many. Only a change
    of the stored method counts, and only when the method as it COUNTS
    (``hosting.method``) changes with it — an audience or format edit is not
    this rule's business. The D3-3 refusal for Outside host is the first case of
    this rule (approved 11-12-26)."""
    from . import hosting

    if cfg.HOSTED_BY_FIELD not in payload or hosting.stored(payload) == hosting.stored(current):
        return  # only a change of the method itself is refused
    before = hosting.method(current)
    after = hosting.method({**current, **payload})
    if before == after or not before or not after:
        return
    rows = await list_registrations(client, event_id)
    live = [r for r in rows
            if r.get("attendanceStatus") in (cfg.REG_REGISTERED, cfg.REG_WAITLISTED)]
    if not live:
        return
    count = len(live)
    people = "1 person is" if count == 1 else f"{count} people are"
    def name(m: str) -> str:
        return "members' link" if m == hosting.MEMBERS_LINK else hosting.label(m)
    if after == hosting.OUTSIDE:
        consequence = ("would cancel our webinar and leave them with a link that no "
                       "longer works")
    else:
        consequence = "would leave them with join links that no longer work"
    raise EventError(
        f"{people} registered for this event with us. Switching it from "
        f"{name(before)} to {name(after)} {consequence}. Cancel their "
        f"registrations on the Registrants tab first, or keep {name(before)}."
    )


#: The D3-3 name, kept for the callers and tests that know it.
_refuse_outside_host_with_registrants = _refuse_method_change_with_registrants


async def update_event(
    client: EspoApi, event_id: str, changes: dict[str, Any], *, chapter_key: str = ""
) -> dict[str, Any]:
    """Apply whitelisted changes; give the event a slug if it never had one."""
    available = await live_event_fields(client)
    current = await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT)
    payload = _blank_enums_to_null(
        _writable(changes, available=available, current=current)
    )
    if "name" in payload and not (payload["name"] or "").strip():
        raise EventError("An event needs a title.")
    _check_host_link(payload, current)
    _check_capacity(payload, current)
    await _refuse_method_change_with_registrants(client, event_id, payload, current)
    await _clean_multi_enums(client, payload)
    await _include_own_chapter(client, payload, current, available=available,
                               chapter_key=chapter_key)
    if not current.get("slug"):
        source = payload.get("name") or current.get("name") or ""
        if source:
            taken = await existing_slugs(client)
            payload["slug"] = unique_slug(source, taken)
    if payload:
        await client.update(cfg.EVENT, event_id, payload)
    return await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT)


def _without_hidden_details(data_base64: str) -> str:
    """An uploaded picture as it is stored (``core/photo_metadata.py``)."""
    try:
        return photo_metadata.clean_base64(data_base64)
    except photo_metadata.UnreadablePicture as exc:
        raise EventError(str(exc)) from exc


async def set_event_graphic(
    client: EspoApi,
    event_id: str,
    *,
    filename: str,
    content_type: str,
    data_base64: str,
) -> dict[str, Any]:
    """Upload the website card image and point the event at it.

    An EspoCRM file field: the Attachment is created bound to
    ``CEvent.eventGraphic`` and its id stored in ``eventGraphicId``.
    """
    if content_type not in cfg.ALLOWED_IMAGE_TYPES:
        raise EventError(
            "Please choose a JPEG, PNG, WebP or GIF image for the event graphic."
        )
    if len(data_base64) > cfg.MAX_IMAGE_B64_CHARS:
        raise EventError("That image is too large — please use one under 5 MB.")
    data_base64 = _without_hidden_details(data_base64)
    attachment_id = await client.upload_attachment(
        filename=filename or "event-graphic",
        content_type=content_type,
        data_base64=data_base64,
        related_type=cfg.EVENT,
        field=cfg.GRAPHIC_FIELD,
    )
    await client.update(
        cfg.EVENT, event_id, {f"{cfg.GRAPHIC_FIELD}Id": attachment_id}
    )
    return await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT)


async def clear_event_graphic(client: EspoApi, event_id: str) -> dict[str, Any]:
    """Remove the graphic (clears the link; the Attachment itself stays, like
    any detached upload)."""
    await client.update(cfg.EVENT, event_id, {f"{cfg.GRAPHIC_FIELD}Id": None})
    return await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT)


async def get_event_graphic(
    client: EspoApi, event_id: str
) -> Optional[tuple[bytes, str]]:
    """The graphic's bytes + content type, or None when the event has none."""
    record = await client.get(
        cfg.EVENT, event_id, select=f"id,{cfg.GRAPHIC_FIELD}Id"
    )
    attachment_id = (record or {}).get(f"{cfg.GRAPHIC_FIELD}Id")
    if not attachment_id:
        return None
    return await photo_metadata.download(client, attachment_id)


async def get_published_graphic(
    client: EspoApi, slug: str
) -> Optional[tuple[bytes, str]]:
    """The graphic for a PUBLISHED event, by slug — the public path.

    Goes through :func:`get_by_slug`, so the ``publishToWebsite`` gate applies:
    an internal calendar entry's image is no more reachable than its page. This
    is why the public route is keyed on the slug and not on an attachment id —
    an id-keyed endpoint would happily serve any attachment in the CRM,
    resumes included.
    """
    event = await get_by_slug(client, slug)
    if not event:
        return None
    attachment_id = event.get(f"{cfg.GRAPHIC_FIELD}Id")
    if not attachment_id:
        return None
    return await photo_metadata.download(client, attachment_id)


async def set_recording(
    client: EspoApi, event_id: str, url: str
) -> dict[str, Any]:
    """Attach the published recording (D-07 — staff upload to YouTube, then
    paste the link). Blank clears it."""
    url = (url or "").strip()
    if url and not video_id_from_url(url):
        raise EventError(
            "That does not look like a YouTube link. Paste the watch URL, "
            "e.g. https://www.youtube.com/watch?v=…"
        )
    await client.update(cfg.EVENT, event_id, {"recordingUrl": url})
    return await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT)


async def set_attendance(
    client: EspoApi, registration_id: str, status: str,
    *, minutes: Optional[int] = None,
) -> dict[str, Any]:
    """Mark someone attended / no-show / registered by hand.

    Stamps ``attendanceSource='Manual'`` so the automatic Zoom pull (Phase 6)
    never overwrites a human's correction (EV-34).
    """
    allowed = (cfg.REG_REGISTERED, cfg.REG_ATTENDED, cfg.REG_NO_SHOW,
               cfg.REG_WAITLISTED, cfg.REG_CANCELLED)
    if status not in allowed:
        raise EventError(f"{status!r} is not a registration status.")
    payload: dict[str, Any] = {
        "attendanceStatus": status,
        "attendanceSource": "Manual",
    }
    if status == cfg.REG_ATTENDED and minutes is not None:
        payload["minutesAttended"] = int(minutes)
    await client.update(cfg.REGISTRATION, registration_id, payload)
    return await client.get(cfg.REGISTRATION, registration_id)


async def check_in(client: EspoApi, registration_id: str) -> dict[str, Any]:
    """Door check-in for an in-person event (EV-33): attended, stamped now."""
    now = to_crm_datetime(datetime.now(timezone.utc))
    await client.update(cfg.REGISTRATION, registration_id, {
        "attendanceStatus": cfg.REG_ATTENDED,
        "attendanceSource": "Check-in",
        "joinTime": now,
    })
    return await client.get(cfg.REGISTRATION, registration_id)


async def add_registrant(
    client: EspoApi, event_id: str, *, first_name: str, last_name: str = "",
    email: str = "", phone: str = "", source: str = cfg.SOURCE_STAFF,
    status: str = cfg.REG_REGISTERED,
) -> dict[str, Any]:
    """Register someone by hand — a phone booking, or a walk-in at the door.

    Reuses the public path's Contact rules so a walk-in is a first-class lead
    rather than a name on a list: find-or-create by email, never relabel an
    existing Contact.
    """
    from core.crm_upsert import find_create_or_fill
    from core.phone import e164_or_none
    from forms.event_registration.orchestrator import (
        C_CONTACT_TYPE, CONTACT, PROSPECT, _CONTACT_FILL_KEYS,
    )

    first_name = (first_name or "").strip()
    if not first_name:
        raise EventError("A name is required.")
    event = await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT)
    if not event:
        raise EventError("That event could not be found.")

    contact_id = None
    email = (email or "").strip()
    if email:
        # The shared lookup (#136): off, the find_one on emailAddress it always was.
        existing = await contact_details.find_person(client, email=email, select="id")
        payload: dict[str, Any] = {
            "firstName": first_name, "lastName": last_name or "",
            "emailAddress": email,
        }
        if existing is None:
            payload[C_CONTACT_TYPE] = [PROSPECT]
        normalised = e164_or_none(phone)
        if normalised:
            payload["phoneNumber"] = normalised
        contact_id, _ = await find_create_or_fill(
            client, CONTACT, match_attr="emailAddress", match_value=email,
            create_payload=payload, fill_keys=_CONTACT_FILL_KEYS,
        )

    registration = {
        "name": f"{event.get('name') or 'Event'} — {first_name} {last_name}".strip()[:255],
        "eventId": event_id,
        "email": email,
        "firstName": first_name,
        "lastName": last_name or "",
        "attendanceStatus": status,
        "registrationSource": source,
        "registrationDate": to_crm_datetime(datetime.now(timezone.utc)),
    }
    if contact_id:
        registration["contactId"] = contact_id
    created = await client.create(cfg.REGISTRATION, registration)
    # The company the person was with when they registered (partner
    # associations, decision 3). Best-effort.
    from core.partner_links import stamp_registration_company
    await stamp_registration_company(client, created["id"], contact_id)
    return await client.get(cfg.REGISTRATION, created["id"])


# --- the portal calendar (F3 supplies it; F5 builds the surface) -------------


async def portal_calendar(
    client: EspoApi, user: dict[str, Any], *, now: Optional[datetime] = None
) -> list[dict[str, Any]]:
    """Upcoming events a signed-in member may see on the portal, soonest first.

    Internal events (to the member's teams, if limited) and this chapter's
    Public events (F3-8), all ticked, not cancelled and past their display time.
    ``client`` is the ORGANISATION-WIDE API key: a Standard User role reads
    events at "own" and would see an empty calendar, and the team limit is the
    application's to apply (design § 6).
    """
    moment = now or datetime.now(timezone.utc)
    fields = await live_event_fields(client)
    horizon = moment - timedelta(hours=2)
    where = visibility.public_where_clauses(fields, moment, surface=visibility.SURFACE_PORTAL)
    where.append({"type": "after", "attribute": "dateStart", "value": to_crm_datetime(horizon)})
    rows = await _all_events(
        client, select=cfg.PUBLIC_SELECT, where=where, order_by="dateStart", order="asc",
    )
    return [
        r for r in rows
        if visibility.is_shown(r, visibility.SURFACE_PORTAL, now=moment, user=user)
    ]


# --- Sponsorship: an event's partners and funders (Phase B) --------------------
# prds/mailing-list-and-event-sponsorship-plan.md § 5. Both links are
# relationships, so a ``*Ids`` write would be silently ignored — everything here
# goes through list_related / relate / unrelate (CLAUDE.md § Gotchas).


async def live_sponsor_links(client: EspoApi) -> tuple[cfg.EventLink, ...]:
    """Which sponsorship links the live CRM has, pointing where the spec says.

    Fails CLOSED: a client with no metadata reader, or a metadata read that
    fails, yields no links and the editor shows no pickers. Offering a picker
    whose save the CRM must refuse is worse than a missing one, and unlike the
    audience fields nothing public depends on this answer.
    """
    reader = getattr(client, "metadata", None)
    if reader is None:
        return ()
    try:
        links = await reader(f"entityDefs.{cfg.EVENT}.links") or {}
    except EspoError as exc:
        log.warning("event links not detectable (%s); sponsorship pickers stay dark", exc)
        return ()
    return tuple(
        link for link in cfg.SPONSOR_LINKS
        if isinstance(links.get(link.name), dict)
        and links[link.name].get("entity") == link.entity
    )


async def sponsor_options(
    client: EspoApi, link: cfg.EventLink
) -> Optional[list[dict[str, Any]]]:
    """The far entity's records for the picker — id and name, name order.

    Paged at 200 (an oversized page is a 403, not a truncation — the lesson of
    v0.198.0). A FORBIDDEN list degrades the picker to read-only, which is what
    ``None`` means to the caller: the role can edit events but cannot see
    partners, and the editor says so instead of offering an empty list.
    """
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        try:
            page = await client.list(
                link.entity, select="id,name", max_size=200, offset=offset,
            )
        except EspoError as exc:
            if is_forbidden(exc):
                log.info("%s list forbidden for the picker: %s", link.entity, exc)
                return None
            raise
        batch = page.get("list", [])
        rows.extend(
            {"id": r["id"], "name": r.get("name") or "(unnamed)"}
            for r in batch if r.get("id")
        )
        if len(batch) < 200 or offset >= 2000:
            break
        offset += 200
    rows.sort(key=lambda r: r["name"].lower())
    return rows


async def event_sponsors(
    client: EspoApi, event_id: str, links: Iterable[cfg.EventLink]
) -> dict[str, Optional[list[dict[str, Any]]]]:
    """The records on each live sponsorship link of one event.

    Best-effort per link: an unreadable link is ``None`` (rendered "—"), never
    an empty list — an empty slot reads as "no partners", which may be false.
    """
    out: dict[str, Optional[list[dict[str, Any]]]] = {}
    for link in links:
        try:
            data = await client.list_related(
                cfg.EVENT, event_id, link.name, select="id,name", max_size=200,
            )
            out[link.name] = [
                {"id": r["id"], "name": r.get("name") or "(unnamed)"}
                for r in data.get("list", []) if r.get("id")
            ]
        except EspoError as exc:
            log.warning("could not read %s of event %s: %s", link.name, event_id, exc)
            out[link.name] = None
    return out


async def _relate_or_escalate(
    client: EspoApi, admin_factory, op: str, event_id: str, link: str, related_id: str
) -> None:
    """relate/unrelate as the signed-in user, retrying ONLY a foreign-record
    denial as the provisioning admin.

    EspoCRM checks edit on BOTH sides of a link, and the Marketing Admin Role
    reads partner and funder profiles without editing them (Doug's ruling
    2026-10-07: ``read: all``, nothing more). The user's own edit access to
    the EVENT is the real gate and must pass on its own; only
    ``noAccessToForeignRecord`` — which by definition means the event half
    passed — is retried as the admin. The same shape as
    ``sessions.service._link_or_escalate``; duplicated because that one is
    bound to CEngagement.
    """
    try:
        await getattr(client, op)(cfg.EVENT, event_id, link, related_id)
        return
    except EspoError as exc:
        escalatable = is_forbidden(exc) and "noAccessToForeignRecord" in str(exc)
        if not escalatable or admin_factory is None:
            raise
        log.info(
            "%s %s/%s/%s denied on the linked record — retrying as the "
            "provisioning admin", op, cfg.EVENT, event_id, link,
        )
        try:
            admin = await admin_factory()
            await getattr(admin, op)(cfg.EVENT, event_id, link, related_id)
        except Exception as admin_exc:  # noqa: BLE001
            log.warning("admin fallback for %s also failed: %s", op, admin_exc)
            raise exc from None


async def set_event_sponsors(
    client: EspoApi,
    event_id: str,
    wanted: dict[str, list[str]],
    *,
    links: Iterable[cfg.EventLink],
    admin_factory=None,
) -> dict[str, dict[str, int]]:
    """Make each named live link hold exactly the ids given.

    The spec is the whitelist: a name that is not a live sponsorship link is
    ignored, never written. Missing ids are related, surplus ones unrelated;
    the rest are left alone, so re-saving an unchanged picker writes nothing.
    A refused write raises — the router turns it into the 403 that names the
    missing grant.
    """
    live = {link.name: link for link in links}
    result: dict[str, dict[str, int]] = {}
    for name, ids in wanted.items():
        if name not in live:
            continue
        current = await client.list_related(
            cfg.EVENT, event_id, name, select="id", max_size=200,
        )
        have = {r["id"] for r in current.get("list", []) if r.get("id")}
        want = {str(i) for i in (ids or []) if i}
        added = removed = 0
        for rid in sorted(want - have):
            await _relate_or_escalate(client, admin_factory, "relate", event_id, name, rid)
            added += 1
        for rid in sorted(have - want):
            await _relate_or_escalate(client, admin_factory, "unrelate", event_id, name, rid)
            removed += 1
        result[name] = {"added": added, "removed": removed}
    return result


# --- Presenters (Track F, F4) -----------------------------------------------
# Design: prds/events/CBM_Events_Presenters_Design.md. One CEventPresenter per
# presenter per event; biography, title, company and photo are copies made when
# the presenter is added and never refreshed (F4-1, F4-2, F4-6). Every staff
# read and write here runs AS THE SIGNED-IN USER (design D1 — the Marketing
# Admin Role carries the Contact and mentor-profile grants); the public and
# portal page reads run under the org-wide key like every other public read.


async def presenters_available(client: EspoApi) -> bool:
    """Whether the live CRM has the presenter record type, pointing where the
    plan says. Fails CLOSED: no metadata reader, or a failed read, means no —
    offering an editor whose save the CRM must refuse is worse than none."""
    reader = getattr(client, "metadata", None)
    if reader is None:
        return False
    try:
        entity = await reader(f"entityDefs.{cfg.PRESENTER_ENTITY}")
        links = await reader(f"entityDefs.{cfg.EVENT}.links") or {}
    except EspoError as exc:
        log.warning("presenters not detectable (%s); the feature stays dark", exc)
        return False
    link = links.get(cfg.PRESENTERS_LINK)
    return (
        isinstance(entity, dict) and bool(entity.get("fields"))
        and isinstance(link, dict) and link.get("entity") == cfg.PRESENTER_ENTITY
    )


_TAG_STRIP = re.compile(
    r"<(script|style|iframe|object|embed|form)\b.*?</\1\s*>|<(script|style|iframe|object|embed|form)\b[^>]*/?>",
    re.I | re.S,
)
_IMG_STRIP = re.compile(r"<img\b[^>]*>", re.I)
_ON_ATTR = re.compile(r"\s+on[a-z]+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", re.I)
_JS_URL = re.compile(r"\s+(href|src)\s*=\s*([\"'])\s*javascript:[^\"']*\2", re.I)


def clean_biography(html: Optional[str]) -> str:
    """A presenter biography is public text whose readers cannot reach the
    attachment proxy (the same constraint as the mentor's public biography), so
    inline images are stripped on save, along with anything that executes. The
    page renderer sanitises again on display; this is the copy at rest."""
    text = html or ""
    text = _TAG_STRIP.sub("", text)
    text = _IMG_STRIP.sub("", text)
    text = _ON_ATTR.sub("", text)
    text = _JS_URL.sub("", text)
    return text.strip()


def _order_key(row: dict[str, Any]) -> tuple[int, str]:
    order = row.get("displayOrder")
    return (order if isinstance(order, int) and order > 0 else 10**6,
            (row.get("name") or "").lower())


async def list_presenters(client: EspoApi, event_id: str) -> list[dict[str, Any]]:
    """Every presenter entry of one event, in display order."""
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        data = await client.list(
            cfg.PRESENTER_ENTITY, select=cfg.PRESENTER_SELECT,
            where=[{"type": "equals", "attribute": "eventId", "value": event_id}],
            max_size=_PAGE, offset=offset,
        )
        page = data.get("list", [])
        rows.extend(page)
        if len(page) < _PAGE:
            break
        offset += _PAGE
    rows.sort(key=_order_key)
    return rows


async def _presenter_on_event(
    client: EspoApi, event_id: str, entry_id: str
) -> dict[str, Any]:
    """The entry, or :class:`PresenterNotFound` — including an entry that
    exists on a DIFFERENT event, so an id can never be used across events."""
    try:
        row = await client.get(cfg.PRESENTER_ENTITY, entry_id, select=cfg.PRESENTER_SELECT)
    except EspoError as exc:
        if is_not_found(exc):
            row = None
        else:
            raise
    if not row or row.get("eventId") != event_id:
        raise PresenterNotFound("That presenter could not be found on this event.")
    return row


def presenter_payload(
    row: dict[str, Any], *, photo_url: str, include_bio: bool
) -> dict[str, Any]:
    """One presenter card. ``biography`` is OMITTED (empty), not hidden, when
    the event's switch is off, so a page can never leak it (F4-4)."""
    return {
        "id": row.get("id"),
        "name": row.get("name") or "",
        "title": row.get("presenterTitle") or "",
        "company": row.get("presenterCompany") or "",
        "photoUrl": photo_url if row.get("photoId") else "",
        "biography": clean_biography(row.get("biography")) if include_bio else "",
    }


def public_presenters(
    rows: Iterable[dict[str, Any]], event: dict[str, Any], *,
    photo_url_for,
) -> list[dict[str, Any]]:
    """The cards for an event page, in order. ``photo_url_for(row)`` builds the
    route for the surface (public by slug, portal by id)."""
    show = bool(event.get(cfg.SHOW_BIOS_FIELD))
    return [
        presenter_payload(r, photo_url=photo_url_for(r), include_bio=show)
        for r in rows
    ]


def staff_photo_url(event_id: str, row: dict[str, Any]) -> str:
    pid = row.get("photoId") or ""
    return (f"/events/api/events/{event_id}/presenters/{row.get('id')}/photo?v={pid[:12]}"
            if pid else "")


def public_photo_url(slug: str, row: dict[str, Any], *, base_url: str = "") -> str:
    pid = row.get("photoId") or ""
    if not pid or not slug:
        return ""
    path = f"/api/events/{slug}/presenters/{row.get('id')}/photo?v={pid[:12]}"
    return f"{base_url.rstrip('/')}{path}" if base_url else path


def portal_photo_url(event_id: str, row: dict[str, Any]) -> str:
    pid = row.get("photoId") or ""
    return (f"/api/portal/events/{event_id}/presenters/{row.get('id')}/photo?v={pid[:12]}"
            if pid else "")


_CONTACT_SELECT = "id,name,firstName,lastName,emailAddress,title,accountName,cMentorProfileId"


async def search_presenter_contacts(client: EspoApi, query: str) -> list[dict[str, Any]]:
    """Contacts matching a name or email, for the add-presenter search box.
    At most 20, name order; a mentor is marked so the editor can say so."""
    q = (query or "").strip()
    if len(q) < 2:
        return []
    data = await client.list(
        "Contact", select=_CONTACT_SELECT,
        where=[{"type": "or", "value": [
            {"type": "contains", "attribute": "name", "value": q},
            {"type": "contains", "attribute": "emailAddress", "value": q},
        ]}],
        max_size=20, order_by="name", order="asc",
    )
    out = []
    for r in data.get("list", []):
        if not r.get("id"):
            continue
        out.append({
            "id": r["id"], "name": r.get("name") or "(unnamed)",
            "email": r.get("emailAddress") or "", "company": r.get("accountName") or "",
            "title": r.get("title") or "",
            "isMentor": bool(r.get("cMentorProfileId")),
        })
    out.sort(key=lambda r: r["name"].lower())
    return out


async def _copy_photo(
    client: EspoApi, attachment_id: str, *, tag: str
) -> Optional[str]:
    """Download an attachment and upload it again bound to a presenter entry's
    photo field — a COPY, never a shared id, so the mentor replacing their own
    photo later changes nothing here (F4-6). Best-effort: None on failure."""
    try:
        picture = await photo_metadata.download(client, attachment_id)
        if picture is None:
            return None
        data, content_type = picture
        ext = {
            "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif",
        }.get((content_type or "").split(";")[0].strip().lower(), "jpg")
        return await client.upload_attachment(
            filename=f"presenter-{tag}.{ext}",
            content_type=content_type or "image/jpeg",
            data_base64=base64.b64encode(data).decode("ascii"),
            related_type=cfg.PRESENTER_ENTITY, field=cfg.PRESENTER_PHOTO_FIELD,
        )
    except EspoError as exc:
        log.warning("presenter photo copy from attachment %s failed: %s", attachment_id, exc)
        return None


async def add_presenter(
    client: EspoApi,
    event_id: str,
    *,
    contact_id: str = "",
    new: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Add a presenter to an event (F4-3): an existing Contact by id, or a new
    person — found by email and reused, else created typed ``Presenter``. A
    mentor's biography, title and photo are copied in once (F4-5, F4-6); a
    guest's title and company come from the Contact. Nothing on the Contact is
    changed by adding them."""
    if contact_id:
        try:
            contact = await client.get("Contact", contact_id, select=_CONTACT_SELECT)
        except EspoError as exc:
            if is_not_found(exc):
                contact = None
            else:
                raise
        if not contact:
            raise EventError("That contact could not be found.")
    else:
        new = new or {}
        first = (new.get("firstName") or "").strip()
        last = (new.get("lastName") or "").strip()
        email = (new.get("email") or "").strip().lower()
        if not (first and last):
            raise EventError("A new presenter needs a first and last name.")
        if not email or "@" not in email:
            raise EventError("A new presenter needs an email address.")
        payload: dict[str, Any] = {
            "firstName": first, "lastName": last, "emailAddress": email,
            "cContactType": [cfg.PRESENTER_CONTACT_TYPE],
        }
        # NOT ``title``: on EspoCRM's Contact it is a read-only MIRROR of the
        # person's role at their primary Company (``notStorable``, selected from
        # ``accountContactPrimary.role`` — read on crm-test 10-08-26), so a
        # Contact with no Company has no title and a typed one is discarded.
        # The typed title goes onto the presenter entry below instead (D2).
        # fill_keys=() — a matched Contact is reused exactly as it is: no
        # null-fill, because adding someone as a presenter is not a reason to
        # change what is stored about them (and the role has no Contact edit).
        cid, _action = await find_create_or_fill(
            client, "Contact", match_attr="emailAddress", match_value=email,
            create_payload=payload, fill_keys=(),
        )
        contact = await client.get("Contact", cid, select=_CONTACT_SELECT) or {"id": cid, **payload}
        if not contact.get("name"):
            contact["name"] = f"{first} {last}"
        if not contact.get("accountName") and (new.get("company") or "").strip():
            contact["accountName"] = new["company"].strip()
        if not contact.get("title") and (new.get("title") or "").strip():
            contact["title"] = new["title"].strip()

    existing = await list_presenters(client, event_id)
    if any(r.get("contactId") == contact["id"] for r in existing):
        raise DuplicatePresenter(
            f"{contact.get('name') or 'This person'} is already a presenter on this event."
        )

    entry: dict[str, Any] = {
        "name": contact.get("name") or "",
        "eventId": event_id,
        "contactId": contact["id"],
        "presenterTitle": contact.get("title") or "",
        "presenterCompany": contact.get("accountName") or "",
        "biography": "",
        "displayOrder": len(existing) + 1,
    }
    mentor_id = contact.get("cMentorProfileId")
    if mentor_id:
        try:
            profile = await client.get(
                "CMentorProfile", mentor_id, select="id,aboutMentor,mentorTitle,profilePhotoId",
            ) or {}
        except EspoError as exc:
            # The add still succeeds; the copy is the starting point, not the record.
            log.warning("mentor profile %s unreadable for presenter copy: %s", mentor_id, exc)
            profile = {}
        if profile.get("aboutMentor"):
            entry["biography"] = clean_biography(profile["aboutMentor"])
        if profile.get("mentorTitle"):
            entry["presenterTitle"] = profile["mentorTitle"]
        if profile.get("profilePhotoId"):
            photo_id = await _copy_photo(client, profile["profilePhotoId"], tag=contact["id"])
            if photo_id:
                entry["photoId"] = photo_id

    created = await client.create(cfg.PRESENTER_ENTITY, entry)
    return {**entry, **(created or {})}


async def update_presenter(
    client: EspoApi, event_id: str, entry_id: str, changes: dict[str, Any]
) -> dict[str, Any]:
    """Change the text of one entry. The spec is the whitelist: a smuggled
    ``contactId`` or ``eventId`` never reaches the CRM."""
    await _presenter_on_event(client, event_id, entry_id)
    payload = {k: v for k, v in changes.items() if k in cfg.PRESENTER_EDIT_FIELDS}
    if "biography" in payload:
        payload["biography"] = clean_biography(payload["biography"])
    for key in ("presenterTitle", "presenterCompany"):
        if key in payload:
            payload[key] = (payload[key] or "").strip()
    if payload:
        await client.update(cfg.PRESENTER_ENTITY, entry_id, payload)
    return await _presenter_on_event(client, event_id, entry_id)


async def _renumber(client: EspoApi, rows: list[dict[str, Any]]) -> None:
    """Make ``displayOrder`` 1..n in list order, writing only what moved."""
    for position, row in enumerate(rows, start=1):
        if row.get("displayOrder") != position:
            await client.update(cfg.PRESENTER_ENTITY, row["id"], {"displayOrder": position})
            row["displayOrder"] = position


async def remove_presenter(client: EspoApi, event_id: str, entry_id: str) -> None:
    """Delete the entry (the Contact is untouched) and close the gap in the order."""
    await _presenter_on_event(client, event_id, entry_id)
    await client.delete(cfg.PRESENTER_ENTITY, entry_id)
    remaining = [r for r in await list_presenters(client, event_id) if r.get("id") != entry_id]
    await _renumber(client, remaining)


async def reorder_presenters(
    client: EspoApi, event_id: str, ids: list[str]
) -> list[dict[str, Any]]:
    """Set the order to exactly ``ids`` (F4-7). Refuses a set that is not the
    event's entries, so a stale editor cannot drop or invent one."""
    rows = await list_presenters(client, event_id)
    by_id = {r["id"]: r for r in rows if r.get("id")}
    if sorted(ids) != sorted(by_id) or len(ids) != len(set(ids)):
        raise EventError("The presenter list has changed — reload the event and try again.")
    ordered = [by_id[i] for i in ids]
    await _renumber(client, ordered)
    return ordered


async def set_presenter_photo(
    client: EspoApi, event_id: str, entry_id: str, *,
    filename: str, content_type: str, data_base64: str,
) -> dict[str, Any]:
    """Upload a photo for this entry (F4-6: this event only). Same rules as
    the event graphic."""
    await _presenter_on_event(client, event_id, entry_id)
    if content_type not in cfg.ALLOWED_IMAGE_TYPES:
        raise EventError("Please choose a JPEG, PNG, WebP or GIF image for the photo.")
    if len(data_base64) > cfg.MAX_IMAGE_B64_CHARS:
        raise EventError("That image is too large — please use one under 5 MB.")
    data_base64 = _without_hidden_details(data_base64)
    attachment_id = await client.upload_attachment(
        filename=filename or "presenter-photo", content_type=content_type,
        data_base64=data_base64, related_type=cfg.PRESENTER_ENTITY,
        field=cfg.PRESENTER_PHOTO_FIELD,
    )
    await client.update(cfg.PRESENTER_ENTITY, entry_id, {"photoId": attachment_id})
    return await _presenter_on_event(client, event_id, entry_id)


async def clear_presenter_photo(
    client: EspoApi, event_id: str, entry_id: str
) -> dict[str, Any]:
    await _presenter_on_event(client, event_id, entry_id)
    await client.update(cfg.PRESENTER_ENTITY, entry_id, {"photoId": None})
    return await _presenter_on_event(client, event_id, entry_id)


async def get_presenter_photo(
    client: EspoApi, event_id: str, entry_id: str
) -> Optional[tuple[bytes, str]]:
    """The photo's bytes + type, or None. Raises PresenterNotFound for an
    entry on another event — the route is keyed on the event for that reason."""
    row = await _presenter_on_event(client, event_id, entry_id)
    photo_id = row.get("photoId")
    if not photo_id:
        return None
    return await photo_metadata.download(client, photo_id)
