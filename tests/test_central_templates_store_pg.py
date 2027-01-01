"""The shared templates' stores: one set of checks over the ones in memory and,
when TEST_DATABASE_URL is set (the same Postgres as test_store_pg.py), the real
ones, whose tables are made by the migration itself."""

from __future__ import annotations

import asyncio
import importlib.util
import os
from datetime import timedelta
from pathlib import Path

import pytest

from central.templates import store as ts
from comms.template_comments import CommentStore
from comms.template_drafts import DraftStore, OpenDraftExists, now
from core.store import make_async_engine

_URL = os.environ.get("TEST_DATABASE_URL")
MIGRATION = Path(__file__).resolve().parent.parent / "alembic/versions/0083_central_templates.py"
TABLES = (ts.central_template, ts.central_template_file, ts.central_template_local, ts.central_template_draft,
          ts.central_template_draft_file, ts.central_template_comment)


def _migration():
    spec = importlib.util.spec_from_file_location(MIGRATION.stem, MIGRATION)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


async def _migrate(step: str) -> None:
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    def go(conn):
        with Operations.context(MigrationContext.configure(conn)):
            getattr(_migration(), step)()
    engine = make_async_engine(_URL)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(go)
    finally:
        await engine.dispose()


@pytest.fixture(params=["memory", pytest.param("postgres", marks=pytest.mark.skipif(
    not _URL, reason="set TEST_DATABASE_URL to run"))])
async def stores(request):
    if request.param == "memory":
        yield ts.memory_stores()
        return
    await _migrate("upgrade")
    try:
        yield ts.Stores(ts.LibraryStore(_URL), DraftStore(_URL, (ts.central_template_draft, ts.central_template_draft_file)),
                        CommentStore(_URL, ts.central_template_comment, ts.central_template_draft))
    finally:
        await _migrate("downgrade")


def _tpl(name="Welcome", **more):
    return {"name": name, "subject": "Hi", "body": "<p>Hello</p>", "category": "", "attachments": [], "created_at": now(),
            "created_by_name": "Ann", "released_at": now(), "released_by_name": "Ann", **more}


def test_the_migration_follows_the_head_and_matches_the_model():
    mod = _migration()
    assert mod.down_revision == "0082_template_comments" and len(mod.revision) <= 32
    text = MIGRATION.read_text()
    for table in TABLES:
        assert f'"{table.name}"' in text, table.name
        for c in table.columns:
            step = c.name.rsplit("_by_id", 1)[0].rsplit("_by_name", 1)[0].rsplit("_at", 1)[0]
            assert f'"{c.name}"' in text or f'_by("{step}")' in text, c.name


async def test_a_release_is_one_revision_on_and_a_retired_template_takes_none(stores):
    lib = stores.library
    tid = await lib.insert(_tpl())
    assert await lib.update(tid, {"subject": "Two", "released_at": now(), "released_by_name": "Rey"})
    row = await lib.get(tid)
    assert (row["revision"], row["subject"], row["released_by_name"]) == (2, "Two", "Rey")
    await lib.set_local("c1", {tid: now()})
    assert await lib.retire(tid, "Rey") and not await lib.retire(tid, "Rey")
    assert not await lib.update(tid, {"subject": "Three"}) and await lib.local() == []
    # The name is free again, and the old row is kept.
    again = await lib.insert(_tpl())
    assert sorted((r["id"] == again, r["retired_at"] is None) for r in await lib.every()) == [(False, False), (True, True)]


async def test_files_are_listed_without_their_bytes(stores):
    lib = stores.library
    fid = await lib.add_file(name="a.pdf", content_type="application/pdf", digest="d" * 64, data=b"\x00AB")
    about = await lib.about_files([fid, "none"])
    assert list(about) == [fid] and about[fid]["size"] == 3 and "data" not in about[fid]
    assert bytes((await lib.file(fid))["data"]) == b"\x00AB" and await lib.file("none") is None


async def test_a_chapters_list_of_local_versions_replaces_the_one_before(stores):
    lib, old = stores.library, now() - timedelta(days=5)
    await lib.set_local("c1", {"t1": old, "t2": now()})
    await lib.set_local("c2", {"t1": now()})
    await lib.set_local("c1", {"t1": old})
    assert [(r["chapter_id"], r["template_id"]) for r in await lib.local()] == [("c1", "t1"), ("c2", "t1")]
    await lib.set_local("c1", {})
    assert [r["chapter_id"] for r in await lib.local()] == ["c2"]


async def test_the_drafts_and_comments_hold_a_person_of_another_chapter(stores):
    who = f"{'c' * 36}/{'u' * 64}"
    at = now()
    values = {"template_id": "t1", "state": "review", "version": 1, "name": "A", "subject": "", "body": "", "category_id": "",
              "category_name": "", "attachments": [], "base": None, "authors": [{"id": who, "name": "U"}], "created_at": at,
              "updated_at": at, "updated_by_id": who, "updated_by_name": "U"}
    got = await asyncio.gather(*(stores.drafts.insert(values) for _ in range(2)), return_exceptions=True)
    assert sum(isinstance(g, OpenDraftExists) for g in got) == 1
    (d,) = await stores.drafts.open_all()
    assert d["updated_by_id"] == who
    await stores.talk.add(d["id"], {"version": 1, "body": "Hi", "author_id": who, "author_name": "U"})
    assert [c["author_id"] for c in await stores.talk.list(d["id"], "")] == [who]
    # A chosen id is taken once, which is how a second load finds the first.
    with pytest.raises(OpenDraftExists):
        await stores.drafts.insert({**values, "id": d["id"], "template_id": None})
