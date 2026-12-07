"""Public, unauthenticated read API for the website (Phase 1).

Three endpoints, consumed by the CBM WordPress plugin (which proxies and caches
server-side, so visitors' browsers never call us directly):

    GET /api/events/upcoming              the calendar
    GET /api/events/recordings?q=&limit=  the recorded library
    GET /api/events/{slug}                one event, for its own page

Design notes:

* **Read-only.** Registration arrives in Phase 3 as a durable-capture form kind.
* **No PII, ever** (EV-82). These responses carry event facts and a
  seats-remaining number — never a registrant name, address, or headcount of
  who registered.
* **Cached** in-process for ``events_cache_seconds`` and marked cacheable
  downstream, so a burst of traffic costs the CRM one query (EV-81).
* Reads run through the **API-key client** — there is no session here.
* The router is only mounted when the feature is switched on, so an unconfigured
  deploy exposes nothing at all.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from html import escape

from fastapi import APIRouter, HTTPException, Request, Response

from core.config import get_settings
from core.espo import EspoApi, EspoError, is_not_found
from forms.event_registration import orchestrator as registration_orchestrator

from . import config as cfg
from . import pages, service
from .tokens import TokenError, read_cancel_token

log = logging.getLogger("cbm_intake.events")

api_router = APIRouter(prefix="/api/events", tags=["events"])


class _TTLCache:
    """Tiny in-process cache.

    The app runs a single web instance (the same assumption the idempotency
    cache and folder caches already make), so this needs no coordination. Values
    are whole response bodies keyed by endpoint + arguments.
    """

    def __init__(self) -> None:
        self._entries: dict[str, tuple[float, Any]] = {}

    def get(self, key: str, ttl: int) -> Optional[Any]:
        entry = self._entries.get(key)
        if not entry:
            return None
        stamped, value = entry
        if ttl <= 0 or (time.monotonic() - stamped) > ttl:
            return None
        return value

    def put(self, key: str, value: Any) -> None:
        self._entries[key] = (time.monotonic(), value)

    def clear(self) -> None:
        self._entries.clear()


_cache = _TTLCache()


def _client(request: Request) -> EspoApi:
    """The API-key CRM client. Set on app.state by the factory so tests can
    substitute a fake without patching module internals."""
    factory = getattr(request.app.state, "events_client_factory", None)
    if factory is None:  # pragma: no cover - misconfiguration
        raise HTTPException(status_code=503, detail="Events are not configured.")
    return factory()


def _cacheable(response: Response, seconds: int) -> None:
    if seconds > 0:
        response.headers["Cache-Control"] = f"public, max-age={seconds}"


def _crm_failure(exc: EspoError, what: str) -> HTTPException:
    """Never leak CRM internals to the public. Log the detail, return a plain
    502 — the WordPress plugin serves its cached copy when we fail (EV-07)."""
    log.warning("public events %s failed: %s", what, exc)
    return HTTPException(
        status_code=502, detail="Event information is temporarily unavailable."
    )


@api_router.get("/upcoming")
async def upcoming(request: Request, response: Response) -> dict[str, Any]:
    settings = get_settings()
    ttl = settings.events_cache_seconds
    cached = _cache.get("upcoming", ttl)
    if cached is None:
        try:
            cached = await service.upcoming_payload(
                _client(request),
                base_url=settings.events_public_base,
                api_base_url=settings.app_base_url,
                default_image=settings.events_default_graphic_url,
            )
        except EspoError as exc:
            raise _crm_failure(exc, "upcoming") from exc
        _cache.put("upcoming", cached)
    _cacheable(response, ttl)
    # `success` + `webinars` mirror the shape the page already consumes.
    return {"success": True, "webinars": cached}


@api_router.get("/recordings")
async def recordings(
    request: Request, response: Response, q: str = "", limit: int = 50,
    topic: str = "",
) -> dict[str, Any]:
    """The recorded library, optionally searched and filtered by topic.

    ``topics`` comes back on every response and lists only the subjects that
    actually have a recording, so the page's filter can never offer a dead end.
    It is computed from the whole library rather than from the current results,
    so it does not shift under the reader as they search.
    """
    settings = get_settings()
    ttl = settings.events_cache_seconds
    limit = max(1, min(limit, 200))
    key = f"recordings:{q.strip().lower()}:{topic.strip().lower()}:{limit}"
    cached = _cache.get(key, ttl)
    if cached is None:
        try:
            # ONE read; the search, the topic filter and the topic list are all
            # derived from it.
            rows = await service.published_recordings(_client(request))
            # F1: the filter follows the CRM's own option order (None ⇒ the
            # code's fallback order), read once per cache miss.
            order = await service.live_topic_order(_client(request))
        except EspoError as exc:
            raise _crm_failure(exc, "recordings") from exc
        hits = service.filter_recordings(rows, query=q, topic=topic, limit=limit)
        cached = {
            "topics": service.recording_topics(rows, order=order),
            "recordings": [
                service.public_recording(
                    r,
                    base_url=settings.events_public_base,
                    api_base_url=settings.app_base_url,
                    default_image=settings.events_default_graphic_url,
                )
                for r in hits
            ],
        }
        _cache.put(key, cached)
    _cacheable(response, ttl)
    return {
        "success": True, "query": q, "topic": topic,
        "topics": cached["topics"], "recordings": cached["recordings"],
    }


@api_router.get("/{slug}")
async def event_detail(slug: str, request: Request, response: Response) -> dict[str, Any]:
    settings = get_settings()
    ttl = settings.events_cache_seconds
    key = f"event:{slug}"
    cached = _cache.get(key, ttl)
    if cached is None:
        client = _client(request)
        try:
            event = await service.get_by_slug(client, slug)
            if event is None:
                # Unpublished and unknown look identical from outside - an
                # internal calendar entry must not be discoverable by URL.
                raise HTTPException(status_code=404, detail="Event not found.")
            seats_left = None
            if event.get("venueCapacity"):
                seats_left = (await service.event_summary(client, event))["seatsRemaining"]
            cached = service.public_event_detail(
                event,
                base_url=settings.events_public_base,
                api_base_url=settings.app_base_url,
                default_image=settings.events_default_graphic_url,
                seats_left=seats_left,
            )
            cached["presenters"] = await _public_presenters(client, event, settings)
        except EspoError as exc:
            raise _crm_failure(exc, f"event {slug}") from exc
        _cache.put(key, cached)
    _cacheable(response, ttl)
    return {"success": True, "event": cached}


async def _public_presenters(client, event: dict[str, Any], settings) -> list[dict[str, Any]]:
    """F4: the presenter cards, biography omitted when the event's switch is
    off. An empty list when the feature is off or the CRM lacks the record
    type — the page then shows no section."""
    if not settings.event_presenters_active or not await service.presenters_available(client):
        return []
    rows = await service.list_presenters(client, event["id"])
    slug = event.get("slug") or ""
    base = settings.app_base_url
    return service.public_presenters(
        rows, event,
        photo_url_for=lambda r: service.public_photo_url(slug, r, base_url=base),
    )


@api_router.get("/{slug}/presenters/{entry_id}/photo")
async def presenter_photo(
    slug: str, entry_id: str, request: Request, response: Response
) -> Response:
    """A presenter's photo, keyed on the EVENT's slug and the entry — so the
    read inherits the publish gate (the image route's reasoning) and an entry
    id can never fetch a photo through another event. Same short, revocable
    cache as the graphic."""
    settings = get_settings()
    if not settings.event_presenters_active:
        raise HTTPException(status_code=404, detail="Not found.")
    client = _client(request)
    try:
        event = await service.get_by_slug(client, slug)
        if event is None:
            raise HTTPException(status_code=404, detail="Not found.")
        result = await service.get_presenter_photo(client, event["id"], entry_id)
    except service.PresenterNotFound as exc:
        raise HTTPException(status_code=404, detail="Not found.") from exc
    except EspoError as exc:
        raise _crm_failure(exc, f"presenter photo {slug}") from exc
    if result is None:
        raise HTTPException(status_code=404, detail="Not found.")
    data, content_type = result
    ttl = max(0, settings.events_cache_seconds)
    return Response(
        content=data, media_type=content_type or "application/octet-stream",
        headers={"Cache-Control": f"public, max-age={ttl}, must-revalidate"},
    )


@api_router.get("/{slug}/image")
async def event_image(slug: str, request: Request, response: Response) -> Response:
    """The event's graphic, for the public website.

    Keyed on the **slug**, not an attachment id, so the read goes through
    ``get_by_slug`` and inherits the ``publishToWebsite`` gate: an internal
    calendar entry's image is exactly as unreachable as its page. An id-keyed
    endpoint would have served any attachment in the CRM — mentor resumes
    included.

    **Cached only briefly, and never ``immutable``.** The obvious optimisation —
    the payload supplies ``?v=<attachment id>``, so the URL changes whenever the
    picture does, therefore cache it for a week — is wrong here, and shipped
    wrong in v0.191.0. The URL tracks the *content*, but this resource's
    *availability* is revocable: unpublishing an event must take its image
    offline, and an ``immutable`` response cannot be revoked. Staff unticked
    "Publish to website" and the browser kept serving the picture for a week
    without ever asking again.

    So the TTL matches the rest of the public API (``EVENTS_CACHE_SECONDS``),
    which bounds how long an unpublished event can linger anywhere — the
    calendar payload itself is cached the same way.
    """
    client = _client(request)
    try:
        result = await service.get_published_graphic(client, slug)
    except EspoError as exc:
        raise _crm_failure(exc, f"event image {slug}") from exc
    if result is None:
        raise HTTPException(status_code=404, detail="Not found.")
    data, content_type = result
    ttl = max(0, get_settings().events_cache_seconds)
    return Response(
        content=data,
        media_type=content_type or "application/octet-stream",
        headers={
            # must-revalidate so a cache cannot serve this past its TTL while
            # the origin is answering 404 — the whole point of the gate.
            "Cache-Control": f"public, max-age={ttl}, must-revalidate"
        },
    )


def _invalid_page(settings: Any) -> Response:
    """One answer for every bad link, so the page cannot be used to probe
    which registrations exist."""
    return pages.cancel_page(
        settings, heading="This link is not valid",
        event_line="This cancellation link is not valid. If you copied it from "
                   "an email, check that the whole link was copied.",
        status_code=404)


def _unavailable_page(settings: Any) -> Response:
    return pages.cancel_page(
        settings, heading="Please try again shortly",
        event_line="We could not reach our records just now. Nothing has "
                   "changed. Please open the link again in a few minutes.",
        status_code=503)


# --- registration (Phase 3) ------------------------------------------------


def make_registration_routes(process) -> APIRouter:
    """Register + self-service cancel.

    ``process`` is the core pipeline entry point, injected by the app factory so
    this module never reaches back into ``core.app``. Registration therefore
    rides the SAME machinery as the five intake forms — durable capture before
    any external call, idempotency by submission token, retries, resumable
    delivery, and Submission Admin visibility — with the event slug taken from
    the URL.
    """
    router = APIRouter(prefix="/api/events", tags=["events"])

    @router.post("/{slug}/register")
    async def register(slug: str, request: Request) -> Any:
        try:
            body = await request.json()
        except Exception:  # noqa: BLE001 — caller data
            raise HTTPException(
                status_code=422, detail="The request body is not valid JSON."
            )
        if not isinstance(body, dict):
            raise HTTPException(
                status_code=422, detail="The request body must be a JSON object."
            )

        # Pre-flight BEFORE capture. With async delivery on, the HTTP response
        # is sent long before the orchestrator runs, so a refusal raised at
        # delivery time would never reach the visitor (EV-14).
        try:
            await registration_orchestrator.check_open(_client(request), slug)
        except registration_orchestrator.RegistrationRefused as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except EspoError as exc:
            raise _crm_failure(exc, f"register {slug}") from exc

        body["event_slug"] = slug
        return await process(body)

    # The link in every event email is a plain link, so a click is a GET. It
    # only ASKS: mail scanners open each link in a message before its reader
    # does, and a GET that cancelled would give real seats away unseen (Doug,
    # 12-06-26, option A). The button on the page posts back to the same
    # address. Before this page the click answered 405 (found 12-06-26).
    @router.get("/registrations/{token}/cancel", include_in_schema=False)
    async def cancel_question(token: str, request: Request) -> Response:
        settings = get_settings()
        try:
            registration_id = read_cancel_token(token, settings.session_secret)
        except TokenError:
            return _invalid_page(settings)
        client = _client(request)
        try:
            registration = await client.get(cfg.REGISTRATION, registration_id)
        except EspoError as exc:
            if is_not_found(exc):
                return _invalid_page(settings)
            log.warning("cancel page: registration unreadable: %s", exc)
            return _unavailable_page(settings)
        if not registration:
            return _invalid_page(settings)

        event = None
        if registration.get("eventId"):
            try:
                event = await client.get(cfg.EVENT, registration["eventId"])
            except EspoError as exc:  # the question still stands without it
                log.info("cancel page: event unreadable: %s", exc)
        line = pages.event_line(event, settings)

        status = registration.get("attendanceStatus")
        if status == cfg.REG_CANCELLED:
            return pages.cancel_page(
                settings, heading="Your registration is already cancelled",
                event_line=line,
                body_html="<p>There is nothing more to do.</p>")
        if status in (cfg.REG_ATTENDED, cfg.REG_NO_SHOW):
            return pages.cancel_page(
                settings, heading="This event has already taken place",
                event_line=line,
                body_html="<p>A registration cannot be cancelled after the event.</p>")

        waiting = status == cfg.REG_WAITLISTED
        heading = "Leave the waiting list?" if waiting else "Cancel your registration?"
        button = "Yes, leave the waiting list" if waiting else "Yes, cancel it"
        effect = ("We will not offer you a place if one opens up."
                  if waiting else "Your place will go to the next person waiting.")
        body = (
            f"<p>{escape(effect)} If you still plan to come, close this page: "
            "nothing has changed.</p>"
            '<form method="post" action="">'
            f'<button type="submit" class="cbm-button">{escape(button)}</button>'
            "</form>"
        )
        return pages.cancel_page(settings, heading=heading, event_line=line,
                                 body_html=body)

    @router.post("/registrations/{token}/cancel")
    async def cancel(token: str, request: Request) -> Any:
        settings = get_settings()
        # The page's button posts a form; the JSON contract stays for any other
        # caller. One cancel, two ways to answer.
        as_page = (request.headers.get("content-type") or "").split(";")[0] \
            .strip().lower() == "application/x-www-form-urlencoded"
        try:
            registration_id = read_cancel_token(token, settings.session_secret)
        except TokenError as exc:
            if as_page:
                return _invalid_page(settings)
            # Every failure mode returns the SAME message, so the endpoint
            # cannot be used to probe which registration ids exist.
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        try:
            result = await service.cancel_registration(
                _client(request), registration_id, settings=settings
            )
        except EspoError as exc:
            if as_page:
                log.warning("cancel page: cancel failed: %s", exc)
                return _unavailable_page(settings)
            raise _crm_failure(exc, "cancel registration") from exc
        if not result.get("ok"):
            if as_page:
                return _invalid_page(settings)
            raise HTTPException(status_code=404,
                                detail="This cancellation link is not valid.")
        if as_page:
            if result.get("alreadyCancelled"):
                return pages.cancel_page(
                    settings, heading="Your registration is already cancelled",
                    body_html="<p>There is nothing more to do.</p>")
            return pages.cancel_page(
                settings, heading="Your registration is cancelled",
                body_html="<p>Thank you for letting us know. "
                          "We hope to see you at another session.</p>")
        return result

    return router
