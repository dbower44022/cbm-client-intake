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

from comms import template_comments as tc
from comms import template_drafts as td
from core.store import make_async_engine

_URL = os.environ.get("TEST_DATABASE_URL")
VERSIONS = Path(__file__).resolve().parent.parent / "alembic/versions"
MIGRATION = VERSIONS / "0080_email_template_drafts.py"
COMMENTS = VERSIONS / "0081_template_comments.py"


def _migration(path=MIGRATION):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


async def _migrate(step: str) -> None:
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    def run(conn):
        with Operations.context(MigrationContext.configure(conn)):
            for path in (MIGRATION, COMMENTS) if step == "upgrade" else (COMMENTS, MIGRATION):
                getattr(_migration(path), step)()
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


# --- the comments beside a draft (task 2) -------------------------------------


@pytest.fixture
def talk(store):
    return tc.MemoryCommentStore(store) if isinstance(store, td.MemoryDraftStore) else tc.CommentStore(_URL)


def _said(body="Hi", **more):
    return {"version": 1, "body": body, "author_id": "u", "author_name": "U", **more}


def test_the_comments_migration_follows_the_drafts_and_matches_the_model():
    mod = _migration(COMMENTS)
    assert mod.down_revision == _migration().revision and len(mod.revision) <= 32
    text = COMMENTS.read_text()
    assert all(f'"{c.name}"' in text for c in tc.email_template_comment.columns)


async def test_comments_are_listed_without_their_pictures(store, talk):
    d = await store.insert(_row())
    first = await talk.add(d["id"], _said("One", picture=b"\x89P\x00", picture_type="image/png", picture_text="A box"))
    await talk.add(d["id"], _said("Two"))
    got = await talk.list(d["id"], "")
    assert [c["body"] for c in got] == ["One", "Two"] and all("picture" not in c for c in got + [first])
    assert (got[0]["picture_type"], got[1]["picture_type"]) == ("image/png", None)
    assert await talk.picture(first["id"]) == ("image/png", b"\x89P\x00")
    assert await talk.picture(got[1]["id"]) is None and await talk.picture("none") is None and await talk.get("none") is None
    await talk.delete_all(d["id"])
    assert await talk.list(d["id"], "t1") == []


async def test_a_comment_is_dealt_with_once_and_opened_again(store, talk):
    d = await store.insert(_row())
    c = await talk.add(d["id"], _said())
    assert sorted(await asyncio.gather(*(talk.set_dealt(c["id"], (n, n.upper())) for n in "ab"))) == [False, True]
    assert (await talk.get(c["id"]))["dealt_at"] is not None
    assert await talk.set_dealt(c["id"], None) is True and await talk.set_dealt(c["id"], None) is False
    assert (await talk.get(c["id"]))["dealt_by_name"] is None and await talk.set_dealt("none", ("a", "A")) is False


async def test_a_closed_draft_takes_no_comment_and_a_released_one_keeps_its_own(store, talk):
    released, dropped = await store.insert(_row()), await store.insert(_row(template_id="t2"))
    await talk.add(released["id"], _said("Kept"))
    await talk.add(dropped["id"], _said("Not shown"))
    await store.change(released["id"], version=1, state="draft", values={"state": "released", "closed_at": td.now(), "released_at": td.now()})
    await store.change(dropped["id"], version=1, state="draft", values={"state": "discarded", "closed_at": td.now()})
    assert await talk.add(released["id"], _said()) is None and await talk.add("none", _said()) is None
    now = await store.insert(_row())
    await talk.add(now["id"], _said("New"))
    got = await talk.list(now["id"], "t1")
    assert [(c["body"], bool(c["released_at"])) for c in got] == [("Kept", True), ("New", False)]
    assert await talk.list("", "t2") == [] and await talk.list("", "") == []
