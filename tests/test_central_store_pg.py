"""The central services stores against real Postgres. Skipped unless
TEST_DATABASE_URL is set (same Postgres as test_store_pg.py)."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest

from central import service
from central.store import ChapterStore, central_chapter
from core.enrollment import digest
from core.store import make_async_engine
from reporting.store import LinkStore, central_link

_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not _URL, reason="set TEST_DATABASE_URL to run")
T0 = datetime(2026, 12, 12, 17, 0, tzinfo=timezone.utc)


async def _fresh():
    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in (central_chapter, central_link):
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
            await conn.run_sync(lambda c, t=t: t.create(c))
    await engine.dispose()
    return ChapterStore(_URL), LinkStore(_URL)


async def _drop():
    # Leave the shared test database as it was: a table left behind would
    # make a later `alembic upgrade` there fail on "already exists".
    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in (central_chapter, central_link):
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
    await engine.dispose()


async def test_chapter_enrollment_handshake_revoke_and_link_row():
    store, links = await _fresh()
    try:
        await _body(store, links)
    finally:
        await _drop()


async def _body(store, links):
    c = await service.add_chapter(store, {"name": "BMA", "abbreviation": "bma",
                                          "supportContacts": [{"name": "Al", "phone": "216"}]}, "Ada", now=T0)
    assert c["support_contacts"] == [{"name": "Al", "role": "", "email": "", "phone": "216"}]
    assert await store.name_taken("bma", "") == "name"
    assert await store.name_taken("Other", "BMA") == "abbreviation"
    assert await store.name_taken("BMA", "", but=c["id"]) is None
    _, code, _ = await service.issue_code(store, c["id"], "Ada", now=T0)
    answer = await service.enroll(store, {"code": code}, {"X-CBM-Version": "0.449.0"}, now=T0)
    assert not await store.enroll(c["id"], digest(code), "x" * 64)  # the code is spent
    row = await store.find("token_hash", digest(answer["token"]))
    assert row["status"] == "active" and row["last_version"] == "0.449.0"
    await service.authenticate(store, "Bearer " + answer["token"], {}, now=T0 + timedelta(minutes=1))
    assert (await store.get(c["id"]))["last_heard_at"] == T0 + timedelta(minutes=1)
    await service.revoke(store, c["id"], "Ada")
    assert (await store.find("revoked_token_hash", digest(answer["token"])))["id"] == c["id"]
    assert [r["name"] for r in await store.list()] == ["BMA"]

    assert await links.get() is None
    await links.save(central_url="https://c.example", token="cipher", result="ok")
    await links.save(message="hello")
    row = await links.get()
    assert (row["central_url"], row["token"], row["message"]) == ("https://c.example", "cipher", "hello")
    with pytest.raises(ValueError):
        await links.save(nope=1)
