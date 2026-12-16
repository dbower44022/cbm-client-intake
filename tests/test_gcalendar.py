"""core.gcalendar — pure helpers + request shapes (no real Google calls)."""

from __future__ import annotations

import pytest

from core.gcalendar import (
    CalendarClient,
    CalendarError,
    build_event_body,
    busy_intervals,
    event_times,
    meet_link,
)


# --- event_times -------------------------------------------------------------

def test_event_times_utc_rfc3339():
    start, end = event_times("2026-07-15 19:30:00", "2026-07-15 20:30:00")
    assert start == {"dateTime": "2026-07-15T19:30:00Z"}
    assert end == {"dateTime": "2026-07-15T20:30:00Z"}


def test_event_times_missing_end_defaults_to_one_hour():
    start, end = event_times("2026-07-15 19:30:00", None)
    assert end == {"dateTime": "2026-07-15T20:30:00Z"}
    _, end = event_times("2026-07-15 23:30:00", "  ")
    assert end == {"dateTime": "2026-07-16T00:30:00Z"}  # rolls the day


def test_event_times_end_before_start_defaults_to_one_hour():
    _, end = event_times("2026-07-15 19:30:00", "2026-07-15 19:00:00")
    assert end == {"dateTime": "2026-07-15T20:30:00Z"}


def test_event_times_bad_start_raises():
    with pytest.raises(CalendarError):
        event_times("not a date", None)
    with pytest.raises(CalendarError):
        event_times("", None)


# --- build_event_body ---------------------------------------------------------

def test_build_event_body_with_meet():
    body = build_event_body(
        summary="Session",
        description="Engagement: Agape",
        date_start="2026-07-15 19:30:00",
        date_end="2026-07-15 20:30:00",
        attendee_emails=["a@x.com", "b@y.com"],
        request_id="cbm-s1-abc",
    )
    assert body["summary"] == "Session"
    assert body["attendees"] == [{"email": "a@x.com"}, {"email": "b@y.com"}]
    cr = body["conferenceData"]["createRequest"]
    assert cr["requestId"] == "cbm-s1-abc"
    assert cr["conferenceSolutionKey"] == {"type": "hangoutsMeet"}
    assert "location" not in body


def test_build_event_body_external_link_no_conference():
    body = build_event_body(
        summary="Session",
        description="Engagement: Agape",
        date_start="2026-07-15 19:30:00",
        date_end=None,
        attendee_emails=[],
        external_link="https://zoom.us/j/123",
    )
    assert "conferenceData" not in body
    assert body["location"] == "https://zoom.us/j/123"
    assert "Join: https://zoom.us/j/123" in body["description"]


# --- meet_link ----------------------------------------------------------------

def test_meet_link_prefers_hangout_link():
    assert meet_link({"hangoutLink": "https://meet.google.com/abc"}) == "https://meet.google.com/abc"


def test_meet_link_entrypoints_fallback():
    event = {
        "conferenceData": {
            "entryPoints": [
                {"entryPointType": "phone", "uri": "tel:+1"},
                {"entryPointType": "video", "uri": "https://meet.google.com/xyz"},
            ]
        }
    }
    assert meet_link(event) == "https://meet.google.com/xyz"


def test_meet_link_missing():
    assert meet_link({}) == ""
    assert meet_link({"conferenceData": {"entryPoints": []}}) == ""


# --- busy_intervals -------------------------------------------------------------

def _ev(**kw):
    base = {
        "id": "e1",
        "summary": "Standup",
        "start": {"dateTime": "2026-07-23T13:00:00Z"},
        "end": {"dateTime": "2026-07-23T13:30:00Z"},
    }
    base.update(kw)
    return base


def test_busy_intervals_utc_stamps_and_summary():
    out = busy_intervals([_ev()])
    assert out == [{"start": "2026-07-23 13:00:00", "end": "2026-07-23 13:30:00",
                    "summary": "Standup"}]


def test_busy_intervals_converts_offsets_to_utc():
    out = busy_intervals([_ev(
        start={"dateTime": "2026-07-23T09:00:00-04:00"},
        end={"dateTime": "2026-07-23T10:00:00-04:00"},
    )])
    assert out[0]["start"] == "2026-07-23 13:00:00"
    assert out[0]["end"] == "2026-07-23 14:00:00"


def test_busy_intervals_skips_non_blocking_events():
    events = [
        _ev(id="cancelled", status="cancelled"),
        _ev(id="free", transparency="transparent"),
        _ev(id="allday", start={"date": "2026-07-23"}, end={"date": "2026-07-24"}),
        _ev(id="declined", attendees=[{"self": True, "responseStatus": "declined"}]),
        _ev(id="other-declined", attendees=[{"responseStatus": "declined"}]),  # not me
        _ev(id="kept"),
    ]
    out = busy_intervals(events)
    assert [o["summary"] for o in out] == ["Standup", "Standup"]
    assert len(out) == 2  # other-declined + kept


def test_busy_intervals_excludes_own_event_and_defaults_summary():
    events = [_ev(id="mine", summary=None), _ev(id="other")]
    out = busy_intervals(events, exclude_event_id="mine")
    assert len(out) == 1
    assert busy_intervals(events)[0]["summary"] == "(busy)"


def test_busy_intervals_drops_malformed_never_raises():
    out = busy_intervals([
        _ev(start={"dateTime": "not a time"}, end={"dateTime": "also bad"}),
        _ev(id="ok"),
    ])
    assert len(out) == 1


# --- CalendarClient request shapes ---------------------------------------------

class _Recorder:
    def __init__(self, responses=None):
        self.calls = []
        self.responses = responses or [{}]

    async def __call__(self, method, path, *, params=None, json_body=None, ok_statuses=()):
        self.calls.append({
            "method": method, "path": path, "params": params,
            "json_body": json_body, "ok_statuses": ok_statuses,
        })
        return self.responses[min(len(self.calls) - 1, len(self.responses) - 1)]


def _client(monkeypatch, recorder):
    client = CalendarClient({"client_email": "sa@x"}, "mgr@cbmentors.org")
    monkeypatch.setattr(client, "_request", recorder)
    return client


async def test_create_event_params(monkeypatch):
    rec = _Recorder([{"id": "ev1", "hangoutLink": "https://meet.google.com/a"}])
    client = _client(monkeypatch, rec)
    event = await client.create_event({"summary": "s"})
    assert event["id"] == "ev1"
    call = rec.calls[0]
    assert call["method"] == "POST"
    assert call["path"] == "/calendars/primary/events"
    assert call["params"] == {"sendUpdates": "all", "conferenceDataVersion": 1}


async def test_patch_event_params(monkeypatch):
    rec = _Recorder()
    client = _client(monkeypatch, rec)
    await client.patch_event("ev1", {"summary": "s2"})
    call = rec.calls[0]
    assert call["method"] == "PATCH"
    assert call["path"] == "/calendars/primary/events/ev1"
    assert call["params"] == {"sendUpdates": "all", "conferenceDataVersion": 1}


async def test_delete_event_tolerates_gone(monkeypatch):
    rec = _Recorder()
    client = _client(monkeypatch, rec)
    await client.delete_event("ev1")
    call = rec.calls[0]
    assert call["method"] == "DELETE"
    assert call["params"] == {"sendUpdates": "all"}
    assert set(call["ok_statuses"]) == {404, 410}


async def test_list_events_params_and_paging(monkeypatch):
    rec = _Recorder([
        {"items": [{"id": "a"}], "nextPageToken": "p2"},
        {"items": [{"id": "b"}]},
    ])
    client = _client(monkeypatch, rec)
    items = await client.list_events("2026-07-23T04:00:00Z", "2026-07-24T04:00:00Z")
    assert [i["id"] for i in items] == ["a", "b"]
    first = rec.calls[0]
    assert first["method"] == "GET"
    assert first["path"] == "/calendars/primary/events"
    assert first["params"]["singleEvents"] == "true"
    assert first["params"]["orderBy"] == "startTime"
    assert first["params"]["timeMin"] == "2026-07-23T04:00:00Z"
    assert first["params"]["timeMax"] == "2026-07-24T04:00:00Z"
    assert "pageToken" not in first["params"]
    assert rec.calls[1]["params"]["pageToken"] == "p2"


# --- retry when Google says "wait and repeat" (#140, task 1) -------------------
#
# The real ``_request`` against an in-memory transport: nothing leaves the
# process, the token is canned and the waits are recorded, not slept.

import httpx

from core import gcalendar
from core.config import get_settings
from core.gcalendar import RETRY_BUDGET_SECONDS, failure_in_words, is_passing

_REAL_ASYNC_CLIENT = httpx.AsyncClient   # read before any test replaces it


def _google_error_body(status, reason, message):
    return {"error": {"code": status, "message": message,
                      "errors": [{"domain": "usageLimits", "reason": reason,
                                  "message": message}]}}


RATE_LIMIT = _google_error_body(403, "rateLimitExceeded", "Rate Limit Exceeded")
USER_RATE_LIMIT = _google_error_body(403, "userRateLimitExceeded", "User Rate Limit Exceeded")
FORBIDDEN = _google_error_body(403, "forbiddenForNonOrganizer", "Forbidden")
NOT_FOUND = _google_error_body(404, "notFound", "Not Found")


class _Google:
    """Answers each request with the next queued ``(status, body, headers)``;
    when the queue is empty, HTTP 200 ``{"id": "ev1"}``."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.seen = []

    def __call__(self, request):
        self.seen.append((request.method, request.url.path))
        if not self.answers:
            return httpx.Response(200, json={"id": "ev1"})
        status, body, headers = self.answers.pop(0)
        if isinstance(body, Exception):
            raise body
        return httpx.Response(status, json=body, headers=headers or {})


@pytest.fixture
def real(monkeypatch):
    """``real(google, attempts=None)`` -> ``(client, waits)``."""
    get_settings.cache_clear()

    def make(google, attempts=None):
        actual = _REAL_ASYNC_CLIENT

        def client(**kw):
            return actual(transport=httpx.MockTransport(google), **kw)

        async def token(self, scope=None):
            return "tok"

        waits = []

        async def sleep(seconds):
            waits.append(seconds)

        monkeypatch.setattr(gcalendar.httpx, "AsyncClient", client)
        monkeypatch.setattr(CalendarClient, "_token", token)
        monkeypatch.setattr(gcalendar, "_sleep", sleep)
        monkeypatch.setattr(gcalendar, "_jitter", lambda: 0.0)
        if attempts is not None:
            monkeypatch.setenv("GCAL_RETRY_ATTEMPTS", str(attempts))
            get_settings.cache_clear()
        return CalendarClient({"client_email": "sa@x"}, "mgr@cbmentors.org"), waits

    yield make
    get_settings.cache_clear()


def test_the_setting_defaults_to_four_and_is_registered():
    import json
    from pathlib import Path

    from core.settings_registry import INTEGRATION_TAGS, SETTINGS

    get_settings.cache_clear()
    assert get_settings().gcal_retry_attempts == 4
    spec = next(s for s in SETTINGS if s.key == "gcal_retry_attempts")
    assert spec.kind == "int" and spec.component == "web" and not spec.restart
    assert INTEGRATION_TAGS["gcal_retry_attempts"] == ("google_workspace", "calendar")
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/setup_payload_before_integrations.json").read_text())
    rows = [s for g in fixture["groups"] for s in g["settings"]
            if s["key"] == "gcal_retry_attempts"]
    assert len(rows) == 1 and rows[0]["kind"] == "int"


async def test_rate_limit_then_success(real):
    google = _Google((403, RATE_LIMIT, None))
    client, waits = real(google)
    event = await client.patch_event("ev1", {"attendees": [{"email": "a@x.com"}]})
    assert event == {"id": "ev1"}
    assert len(google.seen) == 2 and waits == [0.5]


async def test_user_rate_limit_and_429_are_retried_too(real):
    google = _Google((403, USER_RATE_LIMIT, None), (429, RATE_LIMIT, None))
    client, waits = real(google)
    assert await client.get_event("ev1") == {"id": "ev1"}
    assert len(google.seen) == 3 and waits == [0.5, 1.0]


async def test_four_refusals_raise_with_the_reason_in_words(real):
    google = _Google(*[(403, RATE_LIMIT, None)] * 6)
    client, waits = real(google)
    with pytest.raises(CalendarError) as caught:
        await client.patch_event("ev1", {})
    exc = caught.value
    assert len(google.seen) == 4                      # the default: four attempts
    assert waits == [0.5, 1.0, 2.0]                   # half a second, doubling
    assert (exc.kind, exc.status, exc.reason, exc.attempts) == (
        "busy", 403, "ratelimitexceeded", 4)
    assert "HTTP 403" in str(exc) and "after 4 attempts" in str(exc)   # the log line
    assert failure_in_words(exc) == (
        "Google was busy and refused the request after several tries.")
    assert is_passing(exc)


async def test_a_403_for_another_reason_is_not_retried(real):
    google = _Google((403, FORBIDDEN, None))
    client, waits = real(google)
    with pytest.raises(CalendarError) as caught:
        await client.patch_event("ev1", {})
    assert len(google.seen) == 1 and waits == []
    assert caught.value.kind == "refused" and not is_passing(caught.value)
    assert failure_in_words(caught.value) == (
        "Google refused the request and gave this reason: Forbidden.")


async def test_a_404_is_not_retried(real):
    google = _Google((404, NOT_FOUND, None))
    client, waits = real(google)
    with pytest.raises(CalendarError) as caught:
        await client.patch_event("gone", {})
    assert len(google.seen) == 1 and waits == []
    assert caught.value.kind == "not_found"
    assert failure_in_words(caught.value) == (
        "Google could not find the event on the calendar of mgr@cbmentors.org.")


async def test_a_404_on_delete_still_counts_as_done_with_one_request(real):
    google = _Google((404, NOT_FOUND, None))
    client, waits = real(google)
    await client.delete_event("gone")
    assert len(google.seen) == 1 and waits == []


async def test_retry_after_is_honoured(real):
    google = _Google((429, RATE_LIMIT, {"Retry-After": "3"}))
    client, waits = real(google)
    await client.patch_event("ev1", {})
    assert waits == [3.0]                              # longer than the 0.5 s backoff


async def test_a_short_retry_after_never_shortens_the_backoff(real):
    google = _Google((429, RATE_LIMIT, {"Retry-After": "0"}))
    client, waits = real(google)
    await client.patch_event("ev1", {})
    assert waits == [0.5]


async def test_a_retry_after_beyond_the_limit_ends_the_tries_at_once(real):
    """Google asks for a minute: waiting less would only be refused again, and
    waiting a minute would hold the save, so the request fails now."""
    google = _Google((429, RATE_LIMIT, {"Retry-After": "60"}))
    client, waits = real(google)
    with pytest.raises(CalendarError) as caught:
        await client.patch_event("ev1", {})
    assert len(google.seen) == 1 and waits == []
    assert caught.value.kind == "busy" and caught.value.attempts == 1


async def test_the_total_wait_is_bounded_for_one_client(real):
    """However many attempts are allowed and however many requests one save
    makes, one client never waits more than RETRY_BUDGET_SECONDS in all."""
    google = _Google(*[(403, RATE_LIMIT, None)] * 40)
    client, waits = real(google, attempts=10)
    for _ in range(3):                                 # three requests of one save
        with pytest.raises(CalendarError):
            await client.patch_event("ev1", {})
    assert RETRY_BUDGET_SECONDS == 8.0
    assert sum(waits) <= RETRY_BUDGET_SECONDS
    assert waits == [0.5, 1.0, 2.0, 4.0, 0.5]         # 8 s; nothing fits after that
    assert len(google.seen) == 4 + 1 + 2 + 1


async def test_the_default_waits_stay_under_the_limit_with_jitter(real, monkeypatch):
    google = _Google(*[(403, RATE_LIMIT, None)] * 4)
    client, waits = real(google)
    monkeypatch.setattr(gcalendar, "_jitter", lambda: 0.25)   # the most it can be
    with pytest.raises(CalendarError):
        await client.patch_event("ev1", {})
    assert waits == [0.75, 1.25, 2.25] and sum(waits) == 4.25


async def test_one_attempt_setting_makes_one_attempt(real):
    google = _Google((403, RATE_LIMIT, None))
    client, waits = real(google, attempts=1)
    with pytest.raises(CalendarError) as caught:
        await client.patch_event("ev1", {})
    assert len(google.seen) == 1 and waits == []
    assert failure_in_words(caught.value) == "Google was busy and refused the request."


async def test_a_setting_out_of_range_is_clamped(real):
    google = _Google((403, RATE_LIMIT, None))
    client, waits = real(google, attempts=0)           # below one: one attempt
    with pytest.raises(CalendarError):
        await client.patch_event("ev1", {})
    assert len(google.seen) == 1


async def test_a_fault_at_google_is_retried_for_a_patch_but_never_for_a_create(real):
    fault = _google_error_body(503, "backendError", "Backend Error")
    google = _Google((503, fault, None))
    client, waits = real(google)
    await client.patch_event("ev1", {})
    assert len(google.seen) == 2 and waits == [0.5]

    google = _Google((503, fault, None))
    client, waits = real(google)
    with pytest.raises(CalendarError) as caught:
        await client.create_event({"summary": "s"})
    assert google.seen == [("POST", "/calendar/v3/calendars/primary/events")]
    assert waits == [] and caught.value.kind == "fault"
    assert failure_in_words(caught.value) == "Google Calendar was not working."


async def test_a_create_refused_for_rate_is_repeated(real):
    google = _Google((403, RATE_LIMIT, None))
    client, waits = real(google)
    assert (await client.create_event({"summary": "s"}))["id"] == "ev1"
    assert [m for m, _ in google.seen] == ["POST", "POST"] and waits == [0.5]


async def test_no_answer_is_not_retried(real):
    google = _Google((0, httpx.ConnectTimeout("timed out"), None))
    client, waits = real(google)
    with pytest.raises(CalendarError) as caught:
        await client.patch_event("ev1", {})
    assert len(google.seen) == 1 and waits == []
    assert failure_in_words(caught.value) == "Google Calendar did not answer."


def test_failure_in_words_never_shows_technical_text():
    exc = CalendarError(
        "Calendar PATCH /calendars/primary/events/ev1 for m@x: HTTP 400 {...}",
        kind="refused", status=400, reason="invalid", detail=" Invalid attendee email. ")
    assert failure_in_words(exc) == (
        "Google refused the request and gave this reason: Invalid attendee email.")
    assert failure_in_words(CalendarError("x", kind="refused")) == "Google refused the request."
    assert failure_in_words(CalendarError("x", kind="auth", mailbox="m@x.org")) == (
        "Google did not let the application open the calendar of m@x.org.")
    assert failure_in_words(RuntimeError("boom")) == (
        "The request failed for a reason the application did not expect.")
