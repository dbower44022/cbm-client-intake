"""The Resources store against real Postgres (#158, task 3). Skipped unless
TEST_DATABASE_URL is set. It makes a scratch database beside that one, by the
migrations, so the tables tested are the ones a deployment gets."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import pytest

from central.resources.store import CENTRAL, TABLES, Conflict, ResourceStore
from core.store import make_async_engine, metadata
from tests.test_central_resources import _store_body

asyncpg = pytest.importorskip("asyncpg")

_URL = os.environ.get("TEST_DATABASE_URL")
ROOT = Path(__file__).resolve().parents[1]
# A name of its own for each worker, so the tests may run side by side.
SCRATCH = f"cbm_central_resources_test_{os.getpid()}"
T0 = datetime(2026, 12, 1, tzinfo=timezone.utc)

pytestmark = pytest.mark.skipif(not _URL, reason="set TEST_DATABASE_URL to run")


def _plain(database: str = "") -> str:
    parts = urlsplit(_URL.replace("postgresql+asyncpg://", "postgresql://"))
    return urlunsplit((parts.scheme, parts.netloc, f"/{database}" if database else parts.path, "", ""))


def _alembic(*args: str) -> None:
    done = subprocess.run([sys.executable, "-m", "alembic", *args], cwd=ROOT, capture_output=True,
                          text=True, env={**os.environ, "DATABASE_URL": _plain(SCRATCH)})
    assert done.returncode == 0, done.stderr[-2000:]


@pytest.fixture
async def store():
    from core.store import dispose_shared_engines

    admin = await asyncpg.connect(_plain())
    await admin.execute(f"DROP DATABASE IF EXISTS {SCRATCH} WITH (FORCE)")
    await admin.execute(f"CREATE DATABASE {SCRATCH}")
    try:
        _alembic("upgrade", "head")
        yield ResourceStore(_plain(SCRATCH))
    finally:
        await dispose_shared_engines()
        await admin.execute(f"DROP DATABASE IF EXISTS {SCRATCH} WITH (FORCE)")
        await admin.close()


async def test_the_resource_store_against_postgres(store):
    await _store_body(store)


async def test_the_migration_is_what_the_code_declares_and_goes_back(store):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    names = {t.name for t, _ in TABLES.values()}

    def mine(obj, name, kind, reflected, compare_to):
        return (name if kind == "table" else obj.table.name) in names

    engine = make_async_engine(_plain(SCRATCH))
    async with engine.connect() as conn:
        diff = await conn.run_sync(lambda c: compare_metadata(MigrationContext.configure(
            c, opts={"include_object": mine, "compare_type": True}), metadata))
    await engine.dispose()
    assert diff == []
    _alembic("downgrade", "0076_home_reminder_dismissal")
    conn = await asyncpg.connect(_plain(SCRATCH))
    left = await conn.fetch("select tablename from pg_tables where tablename like 'central_resource%'")
    await conn.close()
    assert not left


async def test_the_search(store):
    category = (await store.add("category", {"name": "Marketing", "created_at": T0}))["id"]

    async def add(title, **more):
        return (await store.add("resource", {"owner": CENTRAL, "title": title, "audience": "public",
                                             "created_at": T0, **more}))["id"]

    title = await add("Business plans")
    summary = await add("A workbook", summary="Helps you write your business plan.")
    text = await add("Notes", description="Planning a business.", category_id=category)
    better = await add("More notes", description="Planning a business.")
    await add("Payroll")

    async def found(words):
        return [r["id"] for r in await store.catalogue("c", words=words)]

    assert await found("business plan") == [title, better, text, summary]
    await store.rate(text, {"chapter_id": "c", "person_kind": "member", "person_id": "u",
                            "engagement_id": ""}, 5)
    assert await found("business plan") == [title, text, better, summary], "equal fit: best rated first"
    assert await found("marketing") == [text], "the category's name is searched"
    # By one word a description and a summary fit about equally: the rating decides.
    one = await found("plan")
    assert one[:2] == [title, text] and set(one[2:]) == {better, summary}
    assert set(await found("plan -workbook")) == {title, text, better}
    for odd in ("the", "'", '"unclosed', "a & | ! ( :*", "100%", "\\", "--"):
        await found(odd)


async def test_two_people_at_once(store):
    """Two numbers, two submissions or two entries never come of one moment."""
    rid = (await store.add("resource", {"owner": "c", "title": "x", "audience": "members",
                                        "created_at": T0}))["id"]
    versions = []
    for _ in range(4):
        v = await store.add("version", {"resource_id": rid, "created_at": T0})
        await store.add_file({"resource_id": rid, "version_id": v["id"], "role": "main", "state": "passed",
                              "content_type": "application/pdf", "size": 1, "created_at": T0})
        versions.append(v["id"])
    await asyncio.gather(*(store.publish(rid, v, {}) for v in versions))
    assert sorted([(await store.get("version", v))["number"] for v in versions]) == [1, 2, 3, 4]
    assert sum(await asyncio.gather(*(store.set_listed("c", rid, True, {}) for _ in range(4)))) == 1
    sent = {"resource_id": rid, "version_id": versions[0], "chapter_id": "c", "submitted_at": T0}
    done = await asyncio.gather(*(store.submit(sent) for _ in range(3)), return_exceptions=True)
    assert sorted(isinstance(d, Conflict) for d in done) == [False, True, True]
    draft = (await store.add("resource", {"owner": "c", "title": "y", "audience": "members",
                                          "created_at": T0}))["id"]
    v = (await store.add("version", {"resource_id": draft, "created_at": T0}))["id"]
    sent = {"resource_id": draft, "version_id": v, "role": "main", "state": "waiting", "size": 1,
            "content_type": "application/pdf"}
    await asyncio.gather(*(store.add_file({**sent, "created_at": T0 + timedelta(seconds=n)}) for n in range(3)))
    assert len(await store.find("file", version_id=v, state="waiting")) == 1
    claims = await asyncio.gather(*(store.claim_files(T0, T0 + timedelta(minutes=1)) for _ in range(3)))
    assert sum(len(c) for c in claims) == 1


async def test_a_file_is_taken_off_a_draft_and_never_off_a_published_version(store):
    rid = (await store.add("resource", {"owner": CENTRAL, "title": "z", "audience": "members", "created_at": T0}))["id"]
    v = (await store.add("version", {"resource_id": rid, "created_at": T0}))["id"]
    sent = {"resource_id": rid, "version_id": v, "content_type": "text/vtt", "size": 1, "created_at": T0}
    await store.add_file({**sent, "role": "main", "state": "passed"})
    bad = (await store.add_file({**sent, "role": "transcript", "state": "refused"}))["id"]
    with pytest.raises(Conflict):
        await store.publish(rid, v, {})
    assert await store.remove_file(rid, v, bad) is True and await store.remove_file(rid, v, bad) is False
    assert (await store.get("file", bad))["state"] == "replaced"
    await store.publish(rid, v, {})
    (main,) = await store.find("file", version_id=v, role="main")
    with pytest.raises(Conflict):
        await store.remove_file(rid, v, main["id"])


async def test_questions_asked_at_once_by_several_programs_do_not_pass_a_limit_together(store, monkeypatch):
    """Task 10: the reservation, with no lock shared, against the real database."""
    import asyncio
    from collections import defaultdict

    from central.resources import assistant, spending
    from central.resources.service import Person
    from core.config import Settings

    class Apart(defaultdict):
        def __getitem__(self, key):
            return asyncio.Lock()
    monkeypatch.setattr(spending, "locks", Apart())
    now = datetime.now(timezone.utc)
    await store.set_chapter("ch-ask", {"monthly_limit": 1.0})

    async def ask(person):
        return await assistant._reserve(store, Settings(_env_file=None), person, 3, "claude-sonnet-5-6", 0.3, now, key=True)
    member = Person("member", "ch-ask", id="u-1")
    got = await asyncio.gather(*(ask(member) for _ in range(8)))
    assert sum(1 for i, _ in got if i) <= 3 and await store.spent("ch-ask", now - timedelta(days=1)) <= 1.0
    await store.set_chapter("ch-ask", {"monthly_limit": 100.0})
    client = Person("client", "ch-ask", id="c-1", engagement_id="e-1")
    got = await asyncio.gather(*(ask(client) for _ in range(8)))
    assert sum(1 for i, _ in got if i) <= 3 and await store.questions("ch-ask", "e-1", now - timedelta(days=1)) <= 3
