"""Events Phase 1 — the public read API.

The website is the consumer, so these tests are about the contract and the
blast radius of getting it wrong: the router must not exist when the feature is
off, unpublished events must be invisible, and a CRM outage must degrade
politely rather than leak internals.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from events import config as cfg
from forms import info_request

from tests.test_events_service import make_event


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class FakeEspo:
    def __init__(self, events=None, registrations=None, fail=False):
        self.events = events or []
        self.registrations = registrations or []
        self.fail = fail

    async def list(self, entity, *, where=None, select=None, max_size=50,
                   offset=0, order_by=None, order=None):
        if self.fail:
            raise EspoError("CRM is down")
        rows = self.events if entity == cfg.EVENT else self.registrations
        # Honour the publish gate the way the CRM would, so "unpublished is
        # invisible" is genuinely exercised rather than assumed.
        if entity == cfg.EVENT and where:
            for clause in where:
                if clause.get("attribute") == "publishToWebsite":
                    rows = [r for r in rows if r.get("publishToWebsite")]
                if clause.get("type") == "notEquals" and clause.get("attribute") == "status":
                    rows = [r for r in rows if r.get("status") != clause["value"]]
                if clause.get("attribute") == "slug" and clause.get("type") == "equals":
                    rows = [r for r in rows if r.get("slug") == clause["value"]]
        return {"total": len(rows), "list": rows[offset: offset + max_size]}


def build(monkeypatch, *, events=None, registrations=None, fail=False,
          public_api=True, enabled=True, cache_seconds=0):
    monkeypatch.setenv("EVENTS_ENABLED", "true" if enabled else "false")
    monkeypatch.setenv("EVENTS_PUBLIC_API", "true" if public_api else "false")
    monkeypatch.setenv("ESPO_DRY_RUN", "false")
    monkeypatch.setenv("ESPO_BASE_URL", "https://crm.example.test")
    monkeypatch.setenv("ESPO_API_KEY", "k")
    # No caching by default: each test gets a clean read of its own fixture.
    monkeypatch.setenv("EVENTS_CACHE_SECONDS", str(cache_seconds))
    get_settings.cache_clear()
    app = create_app([info_request.SPEC])
    fake = FakeEspo(events=events, registrations=registrations, fail=fail)
    app.state.events_client_factory = lambda: fake
    return TestClient(app), fake


# --- mounting --------------------------------------------------------------


def test_endpoints_absent_when_the_public_api_is_off(monkeypatch):
    """An unconfigured deploy must expose nothing at all."""
    client, _ = build(monkeypatch, events=[make_event()], public_api=False)
    assert client.get("/api/events/upcoming").status_code == 404


def test_endpoints_absent_when_the_feature_is_off(monkeypatch):
    client, _ = build(monkeypatch, events=[make_event()], enabled=False)
    assert client.get("/api/events/upcoming").status_code == 404


# --- upcoming --------------------------------------------------------------


def test_upcoming_returns_the_existing_envelope(monkeypatch):
    client, _ = build(monkeypatch, events=[make_event()])
    body = client.get("/api/events/upcoming").json()
    assert body["success"] is True
    assert isinstance(body["webinars"], list)
    row = body["webinars"][0]
    assert row["topic"] == "Grant Writing Basics"   # title, per the contract
    assert row["webinarId"] == "89002896927"


def test_unpublished_events_never_appear(monkeypatch):
    """The 92 internal calendar rows must not reach the website."""
    client, _ = build(monkeypatch, events=[
        make_event(id="pub", name="Public Workshop", publishToWebsite=True),
        make_event(id="int", name="Operations/Team Meeting", publishToWebsite=False),
    ])
    titles = [r["topic"] for r in client.get("/api/events/upcoming").json()["webinars"]]
    assert titles == ["Public Workshop"]


def test_cancelled_events_never_appear(monkeypatch):
    client, _ = build(monkeypatch, events=[
        make_event(id="ok", name="Live One"),
        make_event(id="x", name="Called Off", status=cfg.STATUS_CANCELLED),
    ])
    titles = [r["topic"] for r in client.get("/api/events/upcoming").json()["webinars"]]
    assert titles == ["Live One"]


def test_seats_remaining_reflects_registrations(monkeypatch):
    client, _ = build(
        monkeypatch,
        events=[make_event(venueCapacity=10)],
        registrations=[{"attendanceStatus": "Registered"}] * 4,
    )
    row = client.get("/api/events/upcoming").json()["webinars"][0]
    assert row["seatsRemaining"] == 6


def test_a_full_event_is_open_for_the_waiting_list(monkeypatch):
    """EV-15 (12-07-26): full is not closed. The feed says full, and still
    open, so the page offers the waiting list instead of turning people away."""
    client, _ = build(
        monkeypatch,
        # A future session: registration closes at the start, read from the clock.
        events=[make_event(venueCapacity=1, dateStart="2099-07-28 18:00:00",
                           dateEnd="2099-07-28 19:30:00")],
        registrations=[{"attendanceStatus": "Registered"}],
    )
    row = client.get("/api/events/upcoming").json()["webinars"][0]
    assert row["seatsRemaining"] == 0
    assert row["full"] is True
    assert row["registrationOpen"] is True


def test_the_event_page_offers_the_waiting_list_when_full():
    """The page's own script: a full session keeps its form, says so, and
    answers a registration with the waiting-list line."""
    from pathlib import Path as _P
    js = (_P(__file__).resolve().parents[1] / "events/public_frontend/event.js").read_text()
    assert "This session is full. Register to join the waiting list." in js
    assert "event.full" in js and "sessionFull" in js


def test_no_capacity_means_unlimited_seats(monkeypatch):
    client, _ = build(monkeypatch, events=[make_event(venueCapacity=None)])
    row = client.get("/api/events/upcoming").json()["webinars"][0]
    assert row["seatsRemaining"] is None


def test_responses_are_marked_cacheable(monkeypatch):
    client, _ = build(monkeypatch, events=[make_event()], cache_seconds=60)
    resp = client.get("/api/events/upcoming")
    assert resp.headers.get("cache-control") == "public, max-age=60"


def test_repeat_requests_hit_the_cache_not_the_crm(monkeypatch):
    """A traffic burst must cost the CRM one query, not one per visitor."""
    from events.public import _cache
    _cache.clear()

    class Counting(FakeEspo):
        calls = 0

        async def list(self, *a, **kw):
            Counting.calls += 1
            return await super().list(*a, **kw)

    client, _ = build(monkeypatch, events=[make_event()], cache_seconds=60)
    client.app.state.events_client_factory = lambda: Counting(events=[make_event()])
    client.get("/api/events/upcoming")
    first = Counting.calls
    client.get("/api/events/upcoming")
    assert Counting.calls == first, "second request should have been served from cache"
    _cache.clear()


# --- recordings ------------------------------------------------------------


def test_recordings_list_and_search(monkeypatch):
    client, _ = build(monkeypatch, events=[
        make_event(id="a", name="Grant Writing Basics",
                   recordingUrl="https://youtu.be/dQw4w9WgXcQ"),
        make_event(id="b", name="Marketing 101",
                   recordingUrl="https://youtu.be/aaaaaaaaaaa"),
        make_event(id="c", name="No Recording Yet", recordingUrl=""),
    ])
    body = client.get("/api/events/recordings").json()
    assert [r["title"] for r in body["recordings"]] == [
        "Grant Writing Basics", "Marketing 101"]

    found = client.get("/api/events/recordings", params={"q": "grant"}).json()
    assert [r["title"] for r in found["recordings"]] == ["Grant Writing Basics"]
    assert found["query"] == "grant"


def test_recordings_limit_is_bounded(monkeypatch):
    client, _ = build(monkeypatch, events=[
        make_event(id=str(i), recordingUrl="https://youtu.be/dQw4w9WgXcQ")
        for i in range(5)
    ])
    body = client.get("/api/events/recordings", params={"limit": 2}).json()
    assert len(body["recordings"]) == 2
    # A silly limit must not blow up or return the world.
    assert client.get("/api/events/recordings", params={"limit": 99999}).status_code == 200
    assert client.get("/api/events/recordings", params={"limit": -3}).status_code == 200


# --- per-event page --------------------------------------------------------


def test_event_detail_by_slug(monkeypatch):
    client, _ = build(monkeypatch, events=[
        make_event(eventOverview="<p>Full description</p>")
    ])
    body = client.get("/api/events/grant-writing-basics").json()
    assert body["event"]["topic"] == "Grant Writing Basics"
    assert body["event"]["overview"] == "<p>Full description</p>"


def test_unknown_slug_is_404(monkeypatch):
    client, _ = build(monkeypatch, events=[make_event()])
    assert client.get("/api/events/nope").status_code == 404


def test_unpublished_event_page_is_404_not_a_leak(monkeypatch):
    """Guessing an internal meeting's URL must not reveal it."""
    client, _ = build(monkeypatch, events=[
        make_event(slug="ops-team-meeting", name="Operations/Team Meeting",
                   publishToWebsite=False)
    ])
    resp = client.get("/api/events/ops-team-meeting")
    assert resp.status_code == 404
    assert "Operations" not in resp.text


# --- failure behaviour -----------------------------------------------------


def test_crm_outage_returns_a_plain_502_without_leaking_details(monkeypatch):
    """The WordPress plugin serves its cached copy on failure (EV-07); our job
    is to fail plainly and not expose CRM internals to the public."""
    client, _ = build(monkeypatch, events=[make_event()], fail=True)
    resp = client.get("/api/events/upcoming")
    assert resp.status_code == 502
    assert "CRM is down" not in resp.text
    assert "temporarily unavailable" in resp.json()["detail"]


# --- the recorded library's topic filter -------------------------------------


def _recorded(topic, name, vid, slug):
    return make_event(
        id=vid, name=name, slug=slug, topic=topic,
        recordingUrl=f"https://www.youtube.com/watch?v={vid}",
        dateStart="2026-07-01 12:00:00", dateEnd="2026-07-01 13:00:00",
    )


def _library():
    return [
        _recorded("Technology & Digital", "Tech for Nonprofits", "vid0000001", "a"),
        _recorded("Business Fundamentals", "Business Basics", "vid0000002", "b"),
        _recorded("Technology & Digital", "AI Tools", "vid0000003", "c"),
        # No topic at all — must not become a blank option in the dropdown.
        _recorded("", "Untagged Session", "vid0000004", "d"),
    ]


def test_the_library_offers_only_topics_that_have_a_recording(monkeypatch):
    """A filter offering a topic with nothing behind it is a dead end: the
    visitor picks it and the panel empties."""
    client, _ = build(monkeypatch, events=_library())
    body = client.get("/api/events/recordings").json()
    assert body["topics"] == ["Business Fundamentals", "Technology & Digital"]
    assert "" not in body["topics"]


def test_choosing_a_topic_filters_the_list(monkeypatch):
    client, _ = build(monkeypatch, events=_library())
    body = client.get("/api/events/recordings?topic=Technology%20%26%20Digital").json()
    titles = sorted(r["title"] for r in body["recordings"])
    assert titles == ["AI Tools", "Tech for Nonprofits"]
    assert body["topic"] == "Technology & Digital"


def test_the_topic_list_does_not_shift_when_a_search_narrows_the_results(monkeypatch):
    """Computed from the whole library, not from the current results — a filter
    whose options move about as you type is unusable."""
    client, _ = build(monkeypatch, events=_library())
    searched = client.get("/api/events/recordings?q=AI").json()
    assert len(searched["recordings"]) == 1
    assert searched["topics"] == ["Business Fundamentals", "Technology & Digital"]


def test_search_and_topic_compose(monkeypatch):
    client, _ = build(monkeypatch, events=_library())
    body = client.get(
        "/api/events/recordings?topic=Technology%20%26%20Digital&q=AI"
    ).json()
    assert [r["title"] for r in body["recordings"]] == ["AI Tools"]


def test_an_unknown_topic_returns_nothing_rather_than_everything(monkeypatch):
    """Failing open here would quietly show the whole library under a label
    saying otherwise."""
    client, _ = build(monkeypatch, events=_library())
    body = client.get("/api/events/recordings?topic=Nonsense").json()
    assert body["recordings"] == []


def test_no_topic_returns_the_whole_library(monkeypatch):
    client, _ = build(monkeypatch, events=_library())
    assert len(client.get("/api/events/recordings").json()["recordings"]) == 4


def test_the_topic_order_follows_the_crm_not_the_alphabet():
    """It should read the way the dropdown in Event Administration does."""
    from events import service

    rows = [
        {"topic": "Other", "recordingUrl": "x"},
        {"topic": "Business Fundamentals", "recordingUrl": "x"},
        {"topic": "Operations", "recordingUrl": "x"},
    ]
    assert service.recording_topics(rows) == [
        "Business Fundamentals", "Operations", "Other",
    ]


def test_a_topic_that_has_drifted_out_of_the_enum_still_appears():
    """The CRM is the source of truth; the curated order is only an order. A
    stored value the enum no longer lists must not vanish from the filter."""
    from events import service

    rows = [
        {"topic": "Operations", "recordingUrl": "x"},
        {"topic": "Retired Category", "recordingUrl": "x"},
    ]
    assert service.recording_topics(rows) == ["Operations", "Retired Category"]
