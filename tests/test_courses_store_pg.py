"""The training course store against real Postgres (prds/training-app-plan.md
§ 6). Skipped unless TEST_DATABASE_URL is set (same Postgres as
test_store_pg.py)."""

from __future__ import annotations

import os

import pytest

from core.store import make_async_engine
from courses.store import (CourseStore, training_completion, training_dismissal,
                           training_onboarding_write, training_progress)

_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not _URL, reason="set TEST_DATABASE_URL to run")
_TABLES = (training_progress, training_completion, training_dismissal, training_onboarding_write)


async def _fresh() -> CourseStore:
    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in _TABLES:
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
            await conn.run_sync(lambda c, t=t: t.create(c))
    await engine.dispose()
    return CourseStore(_URL)


async def test_progress_is_saved_replaced_and_cleared():
    store = await _fresh()
    await store.save_item("u1", "c", "1.0", "1.1")
    await store.save_item("u1", "c", "1.0", "cp-1", "first")
    await store.save_item("u1", "c", "1.1", "cp-1", "second")
    await store.save_item("u2", "c", "1.0", "1.1")
    rows = {r["item_key"]: r for r in await store.progress("u1", "c")}
    assert set(rows) == {"1.1", "cp-1"}
    assert rows["cp-1"]["answer"] == "second" and rows["cp-1"]["revision"] == "1.1"
    assert list(await store.progress_counts("u1")) == ["c"]
    await store.clear_item("u1", "c", "1.1")
    await store.clear_items("u1", "c", ["cp-1"])
    assert await store.progress("u1", "c") == []
    assert len(await store.progress("u2", "c")) == 1


async def test_a_completion_is_recorded_once_per_revision():
    store = await _fresh()
    row, created = await store.complete("u1", "Kitty", "c", "1.0", {"cp-1": {"answer": "R"}})
    assert created and row["answers"]["cp-1"]["answer"] == "R"
    again, created = await store.complete("u1", "Kitty", "c", "1.0", {})
    assert not created and again["id"] == row["id"]
    await store.complete("u1", "Kitty", "c", "2.0", {})
    assert [c["revision"] for c in await store.completions("u1")] == ["2.0", "1.0"]


async def test_a_retake_records_the_next_attempt_and_keeps_the_guard():
    """Training center phase 2: a second press returns the first row; a
    restart clears the course's ticks and opens the next attempt."""
    store = await _fresh()
    first, created = await store.complete("u1", "Kitty", "c", "1.0", {})
    assert created and first["attempt"] == 1 and first["restarted_at"] is None
    again, created = await store.complete("u1", "Kitty", "c", "1.0", {})
    assert not created and again["id"] == first["id"]
    await store.save_item("u1", "c", "1.0", "1.1")
    await store.save_item("u2", "c", "1.0", "1.1")
    assert await store.restart("u2", "c", first["id"]) == 0          # not theirs
    assert len(await store.progress("u2", "c")) == 1
    assert await store.restart("u1", "c", first["id"]) == 1
    assert await store.progress("u1", "c") == []
    assert len(await store.progress("u2", "c")) == 1
    assert await store.restart("u1", "c", first["id"]) == 0          # already restarted
    second, created = await store.complete("u1", "Kitty", "c", "1.0", {})
    assert created and second["attempt"] == 2
    same, created = await store.complete("u1", "Kitty", "c", "1.0", {})
    assert not created and same["id"] == second["id"]
    rows = await store.completions("u1")
    assert [(r["attempt"], bool(r["restarted_at"])) for r in rows] == [(2, False), (1, True)]


async def test_a_dismissal_is_recorded_once_per_significant_revision():
    store = await _fresh()
    first = await store.dismiss("u1", "c", 1)
    again = await store.dismiss("u1", "c", 1)
    assert again["id"] == first["id"]
    await store.dismiss("u1", "c", 2)
    await store.dismiss("u2", "c", 1)
    assert sorted(d["major"] for d in await store.dismissals("u1")) == [1, 2]


async def test_the_report_reads_one_course_for_everyone():
    store = await _fresh()
    await store.save_item("u1", "c", "1.0", "1.1")
    await store.save_item("u2", "other", "1.0", "1.1")
    await store.complete("u2", "Joe", "c", "1.0", {"cp-1": {"answer": "R"}})
    await store.dismiss("u3", "c", 1)
    got = await store.course_records("c")
    assert [r["user_id"] for r in got["progress"]] == ["u1"]
    assert got["completions"][0]["answers"]["cp-1"]["answer"] == "R"
    assert [d["user_id"] for d in got["dismissals"]] == ["u3"]


async def test_onboarding_writes_are_kept_newest_first():
    from datetime import datetime, timedelta, timezone

    store = await _fresh()
    t = datetime(2026, 12, 2, tzinfo=timezone.utc)
    await store.record_onboarding_write("u1", "p1", "refused: HTTP 403", now=t)
    await store.record_onboarding_write("u1", "p1", "written", now=t + timedelta(hours=1))
    await store.record_onboarding_write("u2", "", "no mentor profile", now=t)
    rows = await store.onboarding_writes("u1")
    assert [r["outcome"] for r in rows] == ["written", "refused: HTTP 403"]
    assert (await store.onboarding_writes("u2"))[0]["mentor_profile_id"] == ""
