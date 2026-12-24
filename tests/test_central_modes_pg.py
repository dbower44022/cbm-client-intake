"""Two central connections against real Postgres (#169, task 1): the two rows,
a report's destination, revision 0078 on a table with rows, the key rotation
and the nightly reset. Skipped unless TEST_DATABASE_URL is set; it works in a
scratch database of its own beside that one."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pytest

from core.config import Settings
from core.crypto import SecretCipher
from core.store import dispose_shared_engines, make_async_engine
from reporting.store import FIRST, PRODUCTION, LinkStore, QueueStore
from tests.test_survey_migration_pg import ROOT, _alembic, _one, _plain

asyncpg = pytest.importorskip("asyncpg")

_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not _URL, reason="set TEST_DATABASE_URL to run")
SCRATCH = "cbm_central_modes_test_" + os.environ.get("PYTEST_XDIST_WORKER", "main")
T0 = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
BEFORE = "0077_central_resources"


@pytest.fixture
async def scratch():
    admin = await asyncpg.connect(_plain(_URL))
    await admin.execute(f"DROP DATABASE IF EXISTS {SCRATCH}")
    await admin.execute(f"CREATE DATABASE {SCRATCH}")
    try:
        yield _plain(_URL, SCRATCH)
    finally:
        await dispose_shared_engines()
        await admin.execute(f"DROP DATABASE IF EXISTS {SCRATCH} WITH (FORCE)")
        await admin.close()


def _row(rid, **kw):
    return {"id": rid, "created_at": T0, "user_id": "u1", "user_name": "mark", "payload": "{}",
            "status": "waiting", "attempts": 0, "next_attempt_at": T0, "last_error": "", **kw}


async def test_0078_leaves_every_report_already_there_with_the_first_connection(scratch):
    _alembic(scratch, "upgrade", BEFORE)
    conn = await asyncpg.connect(scratch)
    insert = ("INSERT INTO reporting_report (id, created_at, user_id, payload, status, next_attempt_at) "
              "VALUES ($1, $2, 'u1', '{}', $3, $2)")
    await conn.execute(insert, "old-waiting", T0, "waiting")
    await conn.execute(insert, "old-sent", T0, "delivered")
    await conn.execute("INSERT INTO central_link (id, central_url, token) VALUES ('central', 'https://t', 'c')")
    _alembic(scratch, "upgrade", "head")
    # The release before this one still runs while the new one starts.
    await conn.execute(insert, "saved-by-the-old-release", T0, "waiting")
    await conn.close()
    assert {r["destination"] for r in await _one(scratch, "SELECT destination FROM reporting_report")} == {FIRST}
    assert (await LinkStore(scratch).get())["token"] == "c"
    assert await LinkStore(scratch, PRODUCTION).get() is None
    queue = QueueStore(scratch)
    assert await queue.claim_due(T0, T0, every=True, destination=PRODUCTION) == []
    assert {r["id"] for r in await queue.claim_due(T0, T0, every=True)} == {"old-waiting", "saved-by-the-old-release"}
    _alembic(scratch, "downgrade", BEFORE)
    [n] = await _one(scratch, "SELECT count(*) AS n FROM reporting_report")
    assert n["n"] == 3
    _alembic(scratch, "upgrade", "head")


async def test_the_two_rows_and_the_two_queues_are_apart(scratch):
    _alembic(scratch, "upgrade", "head")
    first, second = LinkStore(scratch), LinkStore(scratch, PRODUCTION)
    await first.save(central_url="https://t", token="a", result="ok")
    await second.save(central_url="https://p", token="b")
    await second.save(result="refused", message="no")
    assert ((await first.get())["token"], (await first.get())["result"]) == ("a", "ok")
    row = await second.get()
    assert (row["id"], row["central_url"], row["token"], row["result"]) == (PRODUCTION, "https://p", "b", "refused")
    with pytest.raises(ValueError):
        LinkStore(scratch, "elsewhere")

    queue = QueueStore(scratch)
    await queue.add(_row("t1", destination=FIRST))
    await queue.add(_row("p1", destination=PRODUCTION))
    assert (await queue.waiting(), await queue.waiting(FIRST), await queue.waiting(PRODUCTION)) == (2, 1, 1)
    assert await queue.claim_due(T0, T0, report_id="p1", every=True) == []
    assert [r["id"] for r in await queue.claim_due(T0, T0, every=True, destination=PRODUCTION)] == ["p1"]
    assert {r["id"]: r["destination"] for r in await queue.waiting_for("u1")} == {"t1": FIRST, "p1": PRODUCTION}
    assert {r["destination"] for r in await queue.stuck(T0 + timedelta(hours=1))} == {FIRST, PRODUCTION}
    with pytest.raises(ValueError):
        await queue.update("p1", destination=FIRST)


async def test_the_rotation_script_relocks_both_tokens(scratch):
    _alembic(scratch, "upgrade", "head")
    old, new = SecretCipher.generate_key(), SecretCipher.generate_key()
    for c in (FIRST, PRODUCTION):
        await LinkStore(scratch, c).save(central_url=f"https://{c}", token=SecretCipher(old).encrypt(f"token {c}"))
    done = subprocess.run([sys.executable, "scripts/rotate_encryption_key.py", "--apply"], cwd=ROOT,
                          env={**os.environ, "DATABASE_URL": scratch, "APP_ENCRYPTION_KEY": f"{new},{old}"},
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "central_link: 2 row(s)" in done.stdout and "2 to re-encrypt" in done.stdout
    for c in (FIRST, PRODUCTION):
        assert SecretCipher(new).decrypt((await LinkStore(scratch, c).get())["token"]) == f"token {c}"
        assert f"token {c}" not in done.stdout + done.stderr


async def test_the_nightly_reset_keeps_both_connections_and_every_report(scratch):
    from core.sandbox_reset import reset_app_tables

    _alembic(scratch, "upgrade", "head")
    for c in (FIRST, PRODUCTION):
        await LinkStore(scratch, c).save(central_url=f"https://{c}", token=c)
        await QueueStore(scratch).add(_row(f"r-{c}", destination=c))
    engine = make_async_engine(scratch)
    try:
        out = await reset_app_tables(engine, Settings(espo_base_url="https://crm-test.example.org",
                                                      sandbox_nightly_reset=True), apply=True)
    finally:
        await engine.dispose()
    assert out["applied"] is True
    for c in (FIRST, PRODUCTION):
        assert (await LinkStore(scratch, c).get())["token"] == c
        assert await QueueStore(scratch).waiting(c) == 1
