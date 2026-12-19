"""The chapter's fetched course copies against real Postgres
(prds/145-course-editor-plan.md, task 4). Skipped unless TEST_DATABASE_URL is
set (same Postgres as test_store_pg.py). The same calls the in-memory twin
``tests.courses_fakes.MemoryCopyStore`` answers in test_courses_from_central.py."""

from __future__ import annotations

import asyncio
import os

import pytest

from core.store import make_async_engine
from courses.store import CourseCopyStore, course_copy, course_copy_picture, course_copy_state

_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not _URL, reason="set TEST_DATABASE_URL to run")
TABLES = (course_copy, course_copy_picture, course_copy_state)
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


async def _tables(create: bool) -> None:
    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in TABLES:
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
            if create:
                await conn.run_sync(lambda c, t=t: t.create(c))
    await engine.dispose()


def _course(cid, pictures=None):
    return {"id": cid, "folder": cid, "revision": "1.0", "revisionId": "r-" + cid,
            "courseYaml": f"id: {cid}\n", "markdownName": f"{cid}.md", "markdown": "# T\n",
            "pictures": pictures or {}}


def test_the_copy_store_round_trip():
    async def body():
        await _tables(True)
        try:
            store = CourseCopyStore(_URL)
            assert await store.state() is None and await store.copies() == []
            await store.save_state(offered=False, result="off", message="Off there.")
            assert (await store.state())["result"] == "off"
            await store.put_picture("a" * 64, "image/png", PNG)
            await store.put_picture("a" * 64, "image/png", PNG)          # once
            await store.put_picture("b" * 64, "image/png", PNG)
            await store.replace("v1", [_course("one", {"s.png": "a" * 64}), _course("two")])
            state = await store.state()
            assert (state["version"], state["count"], state["offered"], state["result"]) == \
                   ("v1", 2, True, "ok")
            rows = await store.copies()
            assert [r["course_id"] for r in rows] == ["one", "two"]
            assert rows[0]["pictures"] == {"s.png": "a" * 64}
            # A picture no course shows is dropped with the set it belonged to.
            assert await store.picture_digests() == {"a" * 64}
            pics = await store.pictures({"a" * 64, "c" * 64})
            assert bytes(pics["a" * 64]["data"]) == PNG and set(pics) == {"a" * 64}
            await store.replace("v2", [_course("two")])
            assert [r["course_id"] for r in await store.copies()] == ["two"]
            assert await store.picture_digests() == set()
            assert (await store.state())["version"] == "v2"
        finally:
            from core.store import dispose_shared_engines

            await dispose_shared_engines()
            await _tables(False)

    asyncio.run(body())
