"""The drafts' store: one set of checks over the one in memory and, when
TEST_DATABASE_URL is set (same Postgres as test_store_pg.py), the real one,
whose tables are made by the migration itself."""

from __future__ import annotations

import asyncio
import importlib.util
import os
from datetime import timedelta
from pathlib import Path

import pytest

from comms import template_drafts as td
from core.store import make_async_engine

_URL = os.environ.get("TEST_DATABASE_URL")
MIGRATION = Path(__file__).resolve().parent.parent / "alembic/versions/0080_email_template_drafts.py"


def _migration():
    spec = importlib.util.spec_from_file_location("m0080", MIGRATION)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


async def _migrate(step: str) -> None:
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    def run(conn):
        with Operations.context(MigrationContext.configure(conn)):
            getattr(_migration(), step)()
    engine = make_async_engine(_URL)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(run)
    finally:
        await engine.dispose()


@pytest.fixture(params=["memory", pytest.param("postgres", marks=pytest.mark.skipif(
    not _URL, reason="set TEST_DATABASE_URL to run"))])
async def store(request):
    if request.param == "memory":
        yield td.MemoryDraftStore()
        return
    await _migrate("upgrade")
    try:
        yield td.DraftStore(_URL)
    finally:
        await _migrate("downgrade")


def _row(**more):
    at = td.now()
    return {"template_id": "t1", "state": "draft", "version": 1, "name": "A", "subject": "", "body": "",
            "category_id": "", "category_name": "", "attachments": [], "base": {"name": "A"},
            "authors": [{"id": "u", "name": "U"}], "created_at": at, "updated_at": at, **more}


def test_the_migration_follows_the_head_and_matches_the_model():
    mod = _migration()
    assert mod.down_revision == "0079_list_columns" and len(mod.revision) <= 32
    text = MIGRATION.read_text()
    for table in (td.email_template_draft, td.email_template_draft_file):
        for c in table.columns:
            step = c.name.rsplit("_by_id", 1)[0].rsplit("_by_name", 1)[0].rsplit("_at", 1)[0]
            assert f'"{c.name}"' in text or f'_by("{step}")' in text, c.name


async def test_one_open_draft_for_each_template_even_at_the_same_moment(store):
    got = await asyncio.gather(*(store.insert(_row()) for _ in range(3)), return_exceptions=True)
    assert sum(isinstance(g, td.OpenDraftExists) for g in got) == 2
    (first,) = await store.open_all()
    # Several new templates may be drafted at once; a closed draft makes room.
    await store.insert(_row(template_id=None))
    await store.insert(_row(template_id=None))
    await store.change(first["id"], version=1, state="draft", values={"state": "released", "closed_at": td.now(),
                                                                      "released_at": td.now()})
    second = await store.insert(_row())
    assert (await store.open_for("t1"))["id"] == second["id"]
    assert (await store.last_released("t1"))["id"] == first["id"]
    assert await store.get("nothing") is None and await store.last_released("t2") is None


async def test_of_two_changes_at_the_same_moment_one_is_made(store):
    d = await store.insert(_row())
    got = await asyncio.gather(*(store.change(d["id"], version=1, state="draft", values={"version": 2, "name": n})
                                 for n in "BC"))
    assert sorted(g is None for g in got) == [False, True]
    assert await store.change(d["id"], version=2, state="review", values={"name": "D"}) is None


async def test_a_claim_holds_the_draft_until_it_ends_or_lapses(store):
    d = await store.insert(_row())
    got = await asyncio.gather(*(store.claim(d["id"], version=1, state="draft") for _ in range(2)))
    held = next(g for g in got if g)
    assert sorted(g is None for g in got) == [False, True]
    assert await store.change(d["id"], version=1, state="draft", values={"name": "B"}) is None
    assert await store.finish(d["id"], "another", {"state": "released"}) is None
    free = await store.finish(d["id"], held["claim"], {})
    assert free["claim"] is None and free["state"] == "draft"
    held = await store.claim(d["id"], version=1, state="draft")
    late = td.now() - timedelta(seconds=td.CLAIM_SECONDS + 1)
    await store.finish(d["id"], held["claim"], {})
    held = await store.claim(d["id"], version=1, state="draft")
    if isinstance(store, td.MemoryDraftStore):
        store.rows[d["id"]]["claimed_at"] = late
    else:
        async with store._engine.begin() as conn:
            await conn.execute(td.email_template_draft.update().values(claimed_at=late))
    # A save after the claim lapsed ends it, so the old release cannot finish.
    assert (await store.change(d["id"], version=1, state="draft", values={"version": 2}))["version"] == 2
    assert await store.finish(d["id"], held["claim"], {"state": "released"}) is None


async def test_files(store):
    d = await store.insert(_row())
    one = await store.add_file(d["id"], name="a.pdf", content_type="application/pdf", data=b"\x00A")
    two = await store.add_file(d["id"], name="b.pdf", content_type="application/pdf", data=b"B")
    assert (await store.files(d["id"]))[one]["data"] == b"\x00A"
    await store.delete_files(d["id"], one)
    assert list(await store.files(d["id"])) == [two]
    await store.delete_files(d["id"])
    assert await store.files(d["id"]) == {}
