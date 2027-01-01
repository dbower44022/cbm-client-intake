"""What a chapter keeps of the shared templates: one set of checks over the
store in memory and, when TEST_DATABASE_URL is set, the real one, whose tables
the migration makes."""

from __future__ import annotations

import pytest

from comms import shared_templates as st
from comms.template_drafts import now
from tests.template_tables import URL, has_column, tables


@pytest.fixture(params=["memory", pytest.param("postgres", marks=pytest.mark.skipif(
    not URL, reason="set TEST_DATABASE_URL to run"))])
async def store(request):
    if request.param == "memory":
        yield st.MemorySharedStore()
        return
    async with tables():
        yield st.SharedStore(URL)


def test_the_migration_matches_the_model():
    for table in (st.shared_template, st.shared_template_file, st.shared_template_state):
        assert [c.name for c in table.columns if not has_column(table.name, c.name)] == []


async def test_a_template_is_kept_changed_and_read_back(store):
    row = {"id": "s1", "name": "Welcome", "revision": 1, "wording": {"subject": "Hi", "attachments": []}, "crm": None,
           "local": None, "received_at": now(), "problem": ""}
    await store.put(row)
    await store.put({**row, "id": "s2", "name": "A first"})
    await store.put({**row, "revision": 2, "crm": {"id": "t1"}, "local": {"since": "x", "by": "", "kept": 1}})
    first, second = await store.rows()
    assert (first["name"], second["revision"], second["crm"], second["local"]["kept"]) == ("A first", 2, {"id": "t1"}, 1)
    assert second["retired_at"] is None and first["crm"] is None
    # A row read is written back as it is, which is how every change is made.
    await store.put({**second, "local": None})
    assert (await store.rows())[1]["local"] is None


async def test_files_are_kept_once_and_dropped_when_no_wording_carries_them(store):
    for i in ("f1", "f2", "f1"):
        await store.put_file(i, name="a.pdf", content_type="application/pdf", digest="d" * 64, data=b"\x00A")
    assert await store.file_ids() == {"f1", "f2"} and bytes((await store.file("f1"))["data"]) == b"\x00A"
    await store.keep_files(["f2"])
    assert await store.file("f1") is None and await store.file_ids() == {"f2"}
    await store.keep_files([])
    assert await store.file_ids() == set()


async def test_the_state_is_one_row(store):
    assert await store.state() == {}
    await store.save_state(version="v1", reviews=[{"userId": "u"}])
    await store.save_state(result="ok", emailed=["k"])
    got = await store.state()
    assert (got["version"], got["result"], got["reviews"], got["emailed"]) == ("v1", "ok", [{"userId": "u"}], ["k"])


async def test_production_has_a_state_row_of_its_own(store):
    await store.save_state(version="v1", reviews=[{"userId": "u"}])
    await store.save_state(st.PRODUCTION_ID, reviews=[], emailed=["p"])
    assert (await store.state())["reviews"] == [{"userId": "u"}] and not (await store.state()).get("emailed")
    got = await store.state(st.PRODUCTION_ID)
    assert (got["reviews"], got["emailed"]) == ([], ["p"])
