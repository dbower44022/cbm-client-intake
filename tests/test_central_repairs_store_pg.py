"""The store of a defect's verification and repair (#170): the same path and
the same race over the store in memory and, when TEST_DATABASE_URL is set (the
same Postgres as test_store_pg.py), the real one, in a scratch database of its
own that the migrations themselves make."""

from __future__ import annotations

import asyncio
import os
import re
import uuid
from contextlib import asynccontextmanager
from datetime import timedelta

import pytest

from central.repairs import service
from central.repairs.store import TABLES, DefectStore, MemoryDefectStore, central_defect_key
from core.config import Settings
from core.store import dispose_shared_engines
from tests.central_fakes import MemoryPeopleStore, MemoryReportStore
from tests.repairs_world import FOUND, PNG, at, repair
from tests.test_survey_migration_pg import ROOT, _alembic, _one, _plain

_URL = os.environ.get("TEST_DATABASE_URL")
SCRATCH = "cbm_defects_test_" + os.environ.get("PYTEST_XDIST_WORKER", "main")
_MIGRATION = (ROOT / "alembic/versions/0090_defect_verification.py").read_text()
#: Read from the migration, whose parent the coordinator may renumber.
BEFORE = re.search(r'^down_revision = "(\w+)"', _MIGRATION, re.M).group(1)
real = pytest.mark.skipif(not _URL, reason="set TEST_DATABASE_URL to run")
WHO = {"chapterId": "c1", "userId": "u1", "name": "Devon Eloper", "chapterName": "Lakeside", "roles": ["support", "developer"]}


@asynccontextmanager
async def _database():
    asyncpg = pytest.importorskip("asyncpg")
    admin = await asyncpg.connect(_plain(_URL))
    await admin.execute(f"DROP DATABASE IF EXISTS {SCRATCH} WITH (FORCE)")
    await admin.execute(f"CREATE DATABASE {SCRATCH}")
    try:
        yield _plain(_URL, SCRATCH)
    finally:
        await dispose_shared_engines()
        await admin.execute(f"DROP DATABASE IF EXISTS {SCRATCH} WITH (FORCE)")
        await admin.close()


@pytest.fixture(params=["memory", pytest.param("postgres", marks=real)])
async def store(request):
    if request.param == "memory":
        yield MemoryDefectStore()
        return
    async with _database() as url:
        _alembic(url, "upgrade", "head")
        yield DefectStore(url)


@pytest.fixture
async def scratch():
    async with _database() as url:
        yield url


def _settings(budget: float = 50) -> Settings:
    return Settings(_env_file=None, defect_verification=True, defect_monthly_budget=budget)


async def _reports(n: int) -> MemoryReportStore:
    held = MemoryReportStore()
    for i in range(n):
        await held.add({"id": str(uuid.uuid4()), "chapter_id": "c1", "chapter_report_id": str(i), "reference": f"REF{i:05d}",
                        "kind": "problem", "title": "Empty list", "status": "confirmed", "context": {}, "received_at": at(1),
                        "reporter_user_id": "u9"}, ("image/png", PNG))
    return held


async def test_the_whole_path_of_one_defect(store, monkeypatch):
    monkeypatch.setattr(service, "repairs_on", lambda s: True)
    people, held = MemoryPeopleStore(), await _reports(1)
    (row,) = await held.list()
    s, now = _settings(), at(5)
    key = await service.issue_key(store, people, now)
    await service.check_key(store, f"Bearer {key}")
    await store.heard(now, "1.0")
    assert (await store.key())["last_heard_at"] == now
    assert await service.arrived(store, people, row, now) is True and await service.arrived(store, people, row, now) is False
    work = (await service.take(store, people, held, {}, s, now))["work"]
    await service.progress(store, work["runId"], {"lease": work["lease"], "cost": 1.23456}, now)
    await service.findings(store, people, held, work["runId"], {**FOUND, "lease": work["lease"], "cost": 2.5}, now)
    now += timedelta(minutes=1)
    await service.decide_plan(store, people, row, WHO, {"decision": "approve", "version": 1}, now)
    work = (await service.take(store, people, held, {}, s, now))["work"]
    assert work["kind"] == "repair" and work["plan"]["cost"] == 6.5
    sent = {**repair(), "lease": work["lease"], "cost": 5}
    await service.repaired(store, people, held, work["runId"], sent, now)
    assert await service.repaired(store, people, held, work["runId"], sent, now) == {"recorded": "already"}
    await service.decide_repair(store, people, row, WHO, {"decision": "approve", "commit": "a" * 40}, now)
    v = await service.view(store, row, WHO, s, now)
    assert v["stage"] == "release" and [r["cost"] for r in v["runs"]] == [5, 2.5] and len(v["repair"]["pictures"]) == 2
    whole = await store.whole("repair", v["repair"]["id"])
    assert whole["patch"] == sent["patch"] and "patch" not in (await store.rows("repair"))[0]
    assert bytes((await store.whole("picture", v["repair"]["pictures"][0]["id"]))["data"]) == PNG
    m = await service.money(store, s, now)
    assert (m.spent, m.aside) == (7.5, 0) and (await service.badges(store, [row]))[row["id"]]["stage"] == "release"


async def test_ten_requests_at_once_never_pass_the_limit_and_never_take_a_run_twice(store):
    people, held, now = MemoryPeopleStore(), await _reports(10), at(5)
    for r in await held.list():
        await service.arrived(store, people, r, now)
    got = await asyncio.gather(*(service.take(store, people, held, {}, _settings(35), now) for _ in range(10)))
    work = [g["work"] for g in got if g["work"]]
    assert sorted(w["ceiling"] for w in work) == [5, 10, 10, 10] and len({w["runId"] for w in work}) == 4
    assert (await service.money(store, _settings(35), now)).spent == 35


async def test_one_permission_starts_one_run_and_two_people_give_one(store):
    people, held, now = MemoryPeopleStore(), await _reports(4), at(5)
    rows = await held.list()
    for r in rows:
        await service.arrived(store, people, r, now)
    s = _settings(10)
    await service.take(store, people, held, {}, s, now)
    given = await asyncio.gather(*(service.allow_one_more(store, people, rows, s, WHO, now) for _ in range(3)),
                                 return_exceptions=True)
    assert len([g for g in given if g is None]) == 1
    got = await asyncio.gather(*(service.take(store, people, held, {}, s, now) for _ in range(5)))
    assert len([g for g in got if g["work"]]) == 1


async def test_two_approvals_at_once_make_one_repair(store):
    people, held, now = MemoryPeopleStore(), await _reports(1), at(5)
    (row,) = await held.list()
    await service.arrived(store, people, row, now)
    work = (await service.take(store, people, held, {}, _settings(), now))["work"]
    await service.findings(store, people, held, work["runId"], {**FOUND, "lease": work["lease"], "cost": 1}, now)
    body = {"decision": "approve", "version": 1}
    got = await asyncio.gather(*(service.decide_plan(store, people, row, WHO, body, now) for _ in range(4)), return_exceptions=True)
    assert len([g for g in got if g is None]) == 1 and len(await store.rows("run", kind="repair")) == 1


async def test_a_refused_change_leaves_nothing_behind(store):
    people, held, now = MemoryPeopleStore(), await _reports(1), at(5)
    (row,) = await held.list()
    with pytest.raises(RuntimeError):
        async with store.unit() as u:
            await service._ask(u, row["id"], "verify", "new", now)
            raise RuntimeError("no")
    assert await store.rows("run") == []


@real
async def test_0090_up_down_and_up_again_makes_exactly_the_tables_the_store_reads(scratch):
    sql = ("SELECT table_name, column_name, data_type, is_nullable, character_maximum_length FROM information_schema.columns "
           "WHERE table_name LIKE 'central_defect_%' ORDER BY 1, ordinal_position")
    _alembic(scratch, "upgrade", "head")
    first = await _one(scratch, sql)
    _alembic(scratch, "downgrade", BEFORE)
    assert await _one(scratch, sql) == []
    _alembic(scratch, "upgrade", "head")
    assert await _one(scratch, sql) == first
    for t in [*TABLES.values(), central_defect_key]:
        made = {r["column_name"]: r for r in first if r["table_name"] == t.name}
        assert list(made) == [c.name for c in t.columns], t.name
        for c in t.columns:
            assert (made[c.name]["is_nullable"] == "YES") == c.nullable, (t.name, c.name)
            assert made[c.name]["character_maximum_length"] == getattr(c.type, "length", None), (t.name, c.name)
    indexes = {r["indexname"] for r in await _one(scratch, "SELECT indexname FROM pg_indexes WHERE tablename LIKE 'central_defect_%'")}
    assert {i.name for t in TABLES.values() for i in t.indexes} <= indexes
