"""Migration 0060 (Training center phase 2, the attempt number) up and down
on a table that holds rows. Runs only when TEST_DATABASE_URL is set: a
scratch database is migrated to 0059, given two completions in the old
layout, upgraded (both are attempt 1, and a second attempt at the same
revision is then allowed), downgraded (the newest attempt is kept and the
three-column key is back), and dropped."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tests.test_survey_migration_pg import _URL, _alembic, _plain  # noqa: F401

asyncpg = pytest.importorskip("asyncpg")

SCRATCH = "cbm_training_attempt_test"
T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)

pytestmark = pytest.mark.skipif(not _URL, reason="set TEST_DATABASE_URL to run")

INSERT_OLD = ("INSERT INTO training_completion (id, user_id, user_name, course_id, revision, "
              "completed_at, answers) VALUES ($1, $2, $3, $4, $5, $6, '{}')")


@pytest.fixture
async def scratch():
    admin = await asyncpg.connect(_plain(_URL))
    await admin.execute(f"DROP DATABASE IF EXISTS {SCRATCH}")
    await admin.execute(f"CREATE DATABASE {SCRATCH}")
    try:
        yield _plain(_URL, SCRATCH)
    finally:
        await admin.execute(f"DROP DATABASE IF EXISTS {SCRATCH} WITH (FORCE)")
        await admin.close()


async def test_0060_up_and_down_on_a_table_with_rows(scratch):
    _alembic(scratch, "upgrade", "0059_password_link")
    conn = await asyncpg.connect(scratch)
    try:
        await conn.execute(INSERT_OLD, "C1", "u1", "Kitty", "c", "1.0", T0)
        await conn.execute(INSERT_OLD, "C2", "u1", "Kitty", "c", "2.0", T0 + timedelta(days=1))
    finally:
        await conn.close()

    _alembic(scratch, "upgrade", "0060_training_attempt")
    conn = await asyncpg.connect(scratch)
    try:
        rows = await conn.fetch("SELECT id, attempt, restarted_at FROM training_completion ORDER BY id")
        assert [(r["id"], r["attempt"], r["restarted_at"]) for r in rows] == [
            ("C1", 1, None), ("C2", 1, None)]
        await conn.execute(
            "INSERT INTO training_completion (id, user_id, user_name, course_id, revision, "
            "completed_at, answers, attempt) VALUES ('C3', 'u1', 'Kitty', 'c', '1.0', $1, '{}', 2)",
            T0 + timedelta(days=2))
        with pytest.raises(asyncpg.UniqueViolationError):
            await conn.execute(
                "INSERT INTO training_completion (id, user_id, user_name, course_id, revision, "
                "completed_at, answers, attempt) VALUES ('C4', 'u1', 'K', 'c', '1.0', $1, '{}', 2)",
                T0)
    finally:
        await conn.close()

    _alembic(scratch, "downgrade", "0059_password_link")
    conn = await asyncpg.connect(scratch)
    try:
        rows = await conn.fetch("SELECT id, revision FROM training_completion ORDER BY id")
        assert [(r["id"], r["revision"]) for r in rows] == [("C2", "2.0"), ("C3", "1.0")]
        cols = {r["column_name"] for r in await conn.fetch(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = 'training_completion'")}
        assert "attempt" not in cols and "restarted_at" not in cols
        with pytest.raises(asyncpg.UniqueViolationError):
            await conn.execute(INSERT_OLD, "C5", "u1", "Kitty", "c", "1.0", T0)
    finally:
        await conn.close()

    _alembic(scratch, "upgrade", "head")
