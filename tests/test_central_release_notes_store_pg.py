"""The central release note store against real Postgres
(prds/132-release-notes-plan.md, task 1). Skipped unless TEST_DATABASE_URL is
set (same Postgres as test_store_pg.py)."""

from __future__ import annotations

import os
from datetime import date, datetime, timezone

import pytest

from central.store import ReleaseNoteStore, central_publish_key, central_release_note
from core.store import make_async_engine

_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not _URL, reason="set TEST_DATABASE_URL to run")
TABLES = (central_release_note, central_publish_key)


async def _fresh() -> ReleaseNoteStore:
    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in TABLES:
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
            await conn.run_sync(lambda c, t=t: t.create(c))
    await engine.dispose()
    return ReleaseNoteStore(_URL)


async def _drop() -> None:
    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in TABLES:
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
    await engine.dispose()


async def test_the_release_note_store_against_postgres():
    store = await _fresh()
    try:
        first = datetime(2026, 12, 14, 9, tzinfo=timezone.utc)
        later = datetime(2026, 12, 15, 9, tzinfo=timezone.utc)
        values = {"week_start": date(2026, 12, 7), "week_end": date(2026, 12, 13), "kind": "executive",
                  "title": "Week", "revision": "0.2", "markdown": "# A\n"}
        row, result = await store.put(values, now=first)
        assert result == "new"
        same, result = await store.put(values, now=later)
        assert result == "same" and same["published_at"] == first
        changed, result = await store.put({**values, "revision": "0.3"}, now=later)
        assert result == "changed" and changed["id"] == row["id"]
        (only,) = await store.list()
        assert only["first_published_at"] == first and only["published_at"] == later
        assert only["revision"] == "0.3"
        assert await store.key_hash() is None
        await store.set_key_hash("a" * 64)
        await store.set_key_hash("b" * 64)
        assert await store.key_hash() == "b" * 64
    finally:
        await _drop()
