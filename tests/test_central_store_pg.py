"""The central services stores against real Postgres. Skipped unless
TEST_DATABASE_URL is set (same Postgres as test_store_pg.py)."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest

from central import service
from central import access
from central.store import ChapterStore, PeopleStore, central_chapter, central_handoff, central_person
from core.enrollment import digest
from core.store import make_async_engine
from reporting.store import LinkStore, central_link

_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not _URL, reason="set TEST_DATABASE_URL to run")
T0 = datetime(2026, 12, 12, 17, 0, tzinfo=timezone.utc)


async def _fresh():
    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in (central_chapter, central_link, central_person, central_handoff):
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
            await conn.run_sync(lambda c, t=t: t.create(c))
    await engine.dispose()
    return ChapterStore(_URL), LinkStore(_URL)


async def _drop():
    # Leave the shared test database as it was: a table left behind would
    # make a later `alembic upgrade` there fail on "already exists".
    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in (central_chapter, central_link, central_person, central_handoff):
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
    await engine.dispose()


async def test_chapter_enrollment_handshake_revoke_and_link_row():
    store, links = await _fresh()
    try:
        await _body(store, links)
    finally:
        await _drop()


async def _body(store, links):
    c = await service.add_chapter(store, {"name": "BMA", "abbreviation": "bma",
                                          "supportContacts": [{"name": "Al", "phone": "216"}]}, "Ada", now=T0)
    assert c["support_contacts"] == [{"name": "Al", "role": "", "email": "", "phone": "216"}]
    assert await store.name_taken("bma", "") == "name"
    assert await store.name_taken("Other", "BMA") == "abbreviation"
    assert await store.name_taken("BMA", "", but=c["id"]) is None
    _, code, _ = await service.issue_code(store, c["id"], "Ada", now=T0)
    answer = await service.enroll(store, {"code": code}, {"X-CBM-Version": "0.449.0"}, now=T0)
    assert not await store.enroll(c["id"], digest(code), "x" * 64)  # the code is spent
    row = await store.find("token_hash", digest(answer["token"]))
    assert row["status"] == "active" and row["last_version"] == "0.449.0"
    await service.authenticate(store, "Bearer " + answer["token"], {}, now=T0 + timedelta(minutes=1))
    assert (await store.get(c["id"]))["last_heard_at"] == T0 + timedelta(minutes=1)
    await service.revoke(store, c["id"], "Ada")
    assert (await store.find("revoked_token_hash", digest(answer["token"])))["id"] == c["id"]
    assert [r["name"] for r in await store.list()] == ["BMA"]

    assert await links.get() is None
    await links.save(central_url="https://c.example", token="cipher", result="ok")
    await links.save(message="hello")
    row = await links.get()
    assert (row["central_url"], row["token"], row["message"]) == ("https://c.example", "cipher", "hello")
    with pytest.raises(ValueError):
        await links.save(nope=1)


async def test_people_list_and_tickets_used_once():
    store, _ = await _fresh()
    try:
        people = PeopleStore(_URL)
        c = await service.add_chapter(store, {"name": "BMA"}, "Ada", now=T0)
        chapter = await store.get(c["id"])
        p = await people.seen(c["id"], "u1", "mark", "Mark", "m@example.org", now=T0)
        assert p["roles"] == [] and p["first_seen_at"] == T0
        await people.set_roles(c["id"], "u1", ["administrator", "committee"], by="Ada", now=T0)
        p = await people.seen(c["id"], "u1", "mark", "Mark M", "m@example.org",
                              now=T0 + timedelta(hours=1))
        assert p["roles"] == ["administrator", "committee"] and p["name"] == "Mark M"
        assert p["first_seen_at"] == T0 and p["last_seen_at"] == T0 + timedelta(hours=1)
        await people.seen(c["id"], "u2", "mark", "Mark again", "", now=T0)
        assert len(await people.list()) == 2  # keyed by internal id, never the user name
        now = datetime.now(timezone.utc)
        answer = await access.issue_ticket(people, chapter, {"userId": "u1"}, now=now)
        row, took = await people.take_ticket(digest(answer["ticket"]), now=now)
        assert took and row["user_id"] == "u1"
        _, again = await people.take_ticket(digest(answer["ticket"]), now=now)
        assert not again
        assert await people.take_ticket("0" * 64) == (None, False)
    finally:
        await _drop()


# --- phase 3: reports at the central system and the chapter's queue -------------------------


async def test_reports_are_stored_once_and_the_queue_claims_and_releases():
    from central.store import ReportStore, central_report, central_report_screenshot
    from reporting.store import QueueStore, reporting_report

    tables = (central_report, central_report_screenshot, reporting_report)
    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in tables:
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
            await conn.run_sync(lambda c, t=t: t.create(c))
    await engine.dispose()
    try:
        reports, queue = ReportStore(_URL), QueueStore(_URL)
        values = {"id": "r1", "chapter_id": "c1", "chapter_report_id": "q1", "reference": "R1",
                  "kind": "problem", "title": "T", "context": {"failures": [{"status": 502}]},
                  "reporter_user_id": "u1", "received_at": T0}
        row, added = await reports.add(values, ("image/png", b"png"))
        assert added and row["context"]["failures"][0]["status"] == 502 and row["has_screenshot"]
        again, added = await reports.add({**values, "id": "r2"}, ("image/png", b"other"))
        assert not added and again["id"] == "r1"
        assert await reports.screenshot("r1") == ("image/png", b"png")
        assert [r["id"] for r in await reports.list("c1", "u1")] == ["r1"]
        assert await reports.list("c1", "u2") == [] and len(await reports.list()) == 1

        await queue.add({"id": "q1", "created_at": T0, "user_id": "u1", "user_name": "mark",
                         "payload": "{}", "screenshot": b"png", "screenshot_type": "image/png",
                         "status": "waiting", "attempts": 0, "next_attempt_at": T0, "last_error": ""})
        lease = T0 + timedelta(minutes=2)
        [claimed] = await queue.claim_due(T0, lease)
        assert claimed["id"] == "q1" and claimed["next_attempt_at"] == lease
        assert await queue.claim_due(T0, lease) == []          # leased
        assert len(await queue.claim_due(T0, lease, every=True)) == 1
        assert await queue.waiting() == 1
        assert [r["id"] for r in await queue.stuck(T0 + timedelta(hours=1))] == ["q1"]
        await queue.update("q1", status="delivered", screenshot=None, alerted_at=T0)
        assert (await queue.get("q1"))["screenshot"] is None and await queue.waiting() == 0
        assert await queue.stuck(T0 + timedelta(hours=1)) == []
    finally:
        engine = make_async_engine(_URL)
        async with engine.begin() as conn:
            for t in tables:
                await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
        await engine.dispose()


# --- phase 4: triage, the events and the screenshot sweep ------------------------------------


async def test_a_report_changes_only_from_the_status_seen_and_keeps_its_events():
    from datetime import date

    from central.store import ReportStore, central_report, central_report_event, central_report_screenshot

    tables = (central_report, central_report_screenshot, central_report_event)
    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in tables:
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
            await conn.run_sync(lambda c, t=t: t.create(c))
    await engine.dispose()
    try:
        reports = ReportStore(_URL)
        await reports.add({"id": "r1", "chapter_id": "c1", "chapter_report_id": "q1", "reference": "R1",
                           "kind": "problem", "title": "T", "context": {}, "reporter_user_id": "u1",
                           "received_at": T0}, ("image/png", b"png"))
        ev = {"id": "e1", "report_id": "r1", "at": T0, "kind": "status", "side": "staff",
              "actor_name": "Sam", "text": "", "details": {"fields": {"status": {"from": "new", "to": "confirmed"}}}}
        assert await reports.update("r1", {"status": "confirmed", "summary": "S", "target_date": date(2026, 12, 20)},
                                    [ev], expect_status="new")
        # Someone else changed it first: nothing written, no event.
        assert not await reports.update("r1", {"status": "fixed"}, [{**ev, "id": "e2"}], expect_status="new")
        row = await reports.get("r1")
        assert (row["status"], row["summary"], row["target_date"]) == ("confirmed", "S", date(2026, 12, 20))
        [got] = await reports.events("r1")
        assert got["details"]["fields"]["status"]["to"] == "confirmed"
        await reports.drop_screenshot("r1", "gone")
        row = await reports.get("r1")
        assert not row["has_screenshot"] and row["context"]["screenshotNote"] == "gone"
        assert await reports.screenshot("r1") is None
    finally:
        engine = make_async_engine(_URL)
        async with engine.begin() as conn:
            for t in tables:
                await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
        await engine.dispose()


async def test_followers_and_dismissals_phase_5():
    """central_report_follower and reporting_dismissal (phase 5): the upsert,
    the counts, one person's rows, and a dismissal stored once."""
    from central.store import ReportStore, central_report_follower
    from reporting.store import DismissalStore, reporting_dismissal

    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in (central_report_follower, reporting_dismissal):
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
            await conn.run_sync(lambda c, t=t: t.create(c))
    try:
        store, gone = ReportStore(_URL), DismissalStore(_URL)
        await store.set_follower("r1", "c1", "u1", {"followed_at": T0, "supports": False, "supported_at": None})
        await store.set_follower("r1", "c1", "u1", {"followed_at": T0, "supports": True, "supported_at": T0})
        await store.set_follower("r1", "c2", "u2", {"followed_at": T0, "supports": False, "supported_at": None})
        assert await store.follow_counts() == {"r1": {"followers": 2, "supporters": 1}}
        assert [f["report_id"] for f in await store.followed_by("c1", "u1")] == ["r1"]
        assert (await store.follower("r1", "c1", "u1"))["supports"] is True
        await store.set_follower("r1", "c1", "u1", None)
        assert await store.follower("r1", "c1", "u1") is None
        await gone.add("u1", "m:r1:e1", T0)
        await gone.add("u1", "m:r1:e1", T0)
        assert await gone.keys("u1") == {"m:r1:e1"} and await gone.keys("u2") == set()
    finally:
        async with engine.begin() as conn:
            for t in (central_report_follower, reporting_dismissal):
                await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
        await engine.dispose()
