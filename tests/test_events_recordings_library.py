"""The recorded library and the join-link rule (#160).

Ruling D3-1 (Doug, 10-22-26) keeps a public online event with no join link off
every page, so nobody is invited to a session they cannot join. From v0.277.0
to 0.512.1 it was applied to sessions already held as well, and emptied the
public library: a recording imported from YouTube never had a join link.
"""

from __future__ import annotations

import pytest

from events import config as cfg
from events import hosting, service, visibility
from forms.event_registration.orchestrator import RegistrationRefused, check_open

from tests.test_events_service import make_event
from tests.test_events_visibility import NOW, PORTAL, PUBLIC, MetaEspo, RegCrm

WATCH = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def held(**over):
    """A held public webinar as ``scripts/import_youtube_events.py`` makes one,
    then ticked by staff: online, recorded, never given a join link."""
    return make_event(**{
        "audience": "Public", "dateStart": "2026-03-10 16:00:00",
        "dateEnd": "2026-03-10 17:00:00", "virtualMeetingUrl": None,
        "zoomWebinarId": None, "recordingUrl": WATCH, **over,
    })


def upcoming(**over):
    return held(**{"dateStart": "2099-03-10 16:00:00",
                   "dateEnd": "2099-03-10 17:00:00", **over})


# --- the library ------------------------------------------------------------


@pytest.mark.parametrize("over", [
    {}, {"audience": None}, {"format": cfg.FORMAT_HYBRID},
    {"virtualMeetingUrl": ""}, {"dateEnd": None},
    {"hostedBy": cfg.HOSTED_OUTSIDE}, {"hostedBy": cfg.HOSTED_OTHER},
])
async def test_a_held_recorded_event_needs_no_join_link(over):
    rows = await service.published_recordings(MetaEspo([held(**over)]))
    assert [r["id"] for r in rows] == ["ev1"]


@pytest.mark.parametrize("over", [
    {"recordingUrl": ""},
    {"recordingUrl": "  "},
    {"recordingUrl": "", "virtualMeetingUrl": "https://zoom.us/j/1"},
    {"publishToWebsite": False},
    {"audience": "Internal"},
    {"audience": "Something new"},
    {"status": cfg.STATUS_CANCELLED},
    {"eventReleaseDate": "2099-01-01 00:00:00"},
])
async def test_what_the_library_never_holds(over):
    class Unfiltered(MetaEspo):
        """Answers every row, so the predicate alone is what is tested."""

        async def list(self, entity, **kwargs):
            return {"total": len(self.events), "list": self.events}

    assert await service.published_recordings(Unfiltered([held(**over)])) == []


# --- D3-1 still holds for anything not yet held -----------------------------


@pytest.mark.parametrize("over", [
    {"recordingUrl": ""},
    {},  # a recording link on a session still to come changes nothing
    {"dateStart": None, "dateEnd": None},  # no date: never read as held
])
async def test_an_upcoming_online_event_without_a_link_stays_hidden(over):
    event = upcoming(**over)
    for surface in (PUBLIC, PORTAL):
        assert not visibility.is_shown(event, surface, now=NOW)
    assert visibility.staff_state(event, NOW)["key"] == "awaiting_link"
    crm = MetaEspo([event])
    assert await service.published_recordings(crm) == []
    assert await service.list_upcoming(crm, now=NOW) == []
    assert await service.portal_calendar(crm, {}, now=NOW) == []
    assert await service.get_by_slug(crm, event["slug"]) is None


def test_a_session_still_running_is_not_held():
    event = held(dateStart="2026-07-01 11:30:00", dateEnd="2026-07-01 12:30:00")
    assert not visibility.is_shown(event, PUBLIC, now=NOW)


# --- its own page, and registration -----------------------------------------


async def test_a_held_recorded_event_has_its_own_page_and_takes_no_registration():
    # Even with a closing date someone left in the future.
    event = held(registrationCloses="2099-01-01 00:00:00")
    found = await service.get_by_slug(MetaEspo([event]), event["slug"])
    assert found["id"] == "ev1"
    page = service.public_event_detail(found)
    assert page["registrationOpen"] is False
    assert page["joinUrl"] == ""
    for row in (event, {**event, "hostedBy": cfg.HOSTED_OUTSIDE}):
        with pytest.raises(RegistrationRefused, match="has closed"):
            await check_open(RegCrm(row), "grant-writing-basics")


# --- the CRM filter agrees with the rule ------------------------------------


def test_the_where_clause_lets_a_recorded_event_through():
    fields = ["virtualMeetingUrl", "recordingUrl"]
    clause = visibility.public_where_clauses(fields, NOW)[-1]
    assert {"type": "isNotNull", "attribute": "recordingUrl"} in clause["value"]


# --- what staff read --------------------------------------------------------


def test_staff_read_public_for_a_held_recorded_event():
    assert visibility.staff_state(held(), NOW) == {"key": "public", "label": "Public"}
    assert visibility.save_warnings(held(), NOW) == []


@pytest.mark.parametrize("method", [None, cfg.HOSTED_OUTSIDE, hosting.OTHER])
def test_staff_are_told_a_held_event_waits_for_its_recording(method):
    event = held(recordingUrl="", hostedBy=method)
    assert not visibility.is_shown(event, PUBLIC, now=NOW)
    assert visibility.staff_state(event, NOW) == {
        "key": "awaiting_recording", "label": "Awaiting recording"}
    [warning] = visibility.save_warnings(event, NOW)
    assert "recording" in warning and "until its" not in warning
