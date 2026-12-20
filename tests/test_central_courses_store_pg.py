"""The central course store against real Postgres (prds/145-course-editor-plan.md,
task 3). Skipped unless TEST_DATABASE_URL is set (same Postgres as
test_store_pg.py). The same checks as the in-memory twin, through
``tests.test_central_courses._store_body``, plus the import's round trip."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from central.courses import service as courses
from central.courses.store import (CourseStore, central_course, central_course_draft,
                                   central_course_picture, central_course_revision)
from core.store import make_async_engine
from tests.test_central_courses import _store_body

_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not _URL, reason="set TEST_DATABASE_URL to run")
TABLES = (central_course, central_course_revision, central_course_draft, central_course_picture)
TRAINING = Path(__file__).resolve().parent.parent / "training"


async def _fresh() -> CourseStore:
    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in TABLES:
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
            await conn.run_sync(lambda c, t=t: t.create(c))
    await engine.dispose()
    return CourseStore(_URL)


async def _drop() -> None:
    # Leave the shared test database as it was: a table left behind would
    # make a later `alembic upgrade` there fail on "already exists".
    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in TABLES:
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
    await engine.dispose()


async def test_the_course_store_against_postgres():
    store = await _fresh()
    try:
        await _store_body(store)
    finally:
        await _drop()


async def test_the_import_round_trips_through_postgres():
    store = await _fresh()
    try:
        await courses.import_courses(store, TRAINING, apply=True)
        published = await store.published()
        assert len(published) >= 9
        for course, rev in published:
            folder = TRAINING / course["folder"]
            files = courses.files_of(rev, {})
            assert files["course.yaml"] == (folder / "course.yaml").read_bytes()
            assert files[rev["markdown_name"]] == (folder / rev["markdown_name"]).read_bytes()
        again = await courses.import_courses(store, TRAINING, apply=True)
        assert not [x for x in again if x["result"] == "imported"]
    finally:
        await _drop()
