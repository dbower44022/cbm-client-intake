"""``scripts/compare_list_engines.py``: every saved list run through the CRM
as today and through the CRM's database, and the members that differ (#141,
task 2). Fakes only: nothing here reaches a CRM or a database.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from campaigns import audience, audience_sql
from scripts import compare_list_engines as script
from tests.list_query_fakes import DEFS, FakeCrm, settings

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc)

#: What each engine "finds" for a group, keyed by the lead status the group names.
THROUGH_CRM = {"Qualified": ["l1", "l2", "l3"], "Disqualified": ["l3"], "Unqualified": ["l4", "l5"]}


class Crm(FakeCrm):
    """Today's engine asks for records page by page; this answers by the
    status the filter names. It has ``list`` and nothing that writes."""

    def __init__(self):
        defs = {k: v for k, v in DEFS.items()}
        super().__init__(defs)
        self.lists = 0

    async def list(self, entity, *, select="id", where=None, max_size=200, offset=0, **_):
        self.lists += 1
        status, within = None, None
        for clause in where or []:
            if clause.get("attribute") == "leadStatus":
                status = clause["value"][0]
            if clause.get("attribute") == "id":
                within = set(clause["value"])
        ids = THROUGH_CRM.get(status, []) if offset == 0 else []
        return {"list": [{"id": i} for i in ids if within is None or i in within]}


class Store:
    def __init__(self, rows):
        self.rows = rows

    async def all_lists(self):
        return list(self.rows)

    async def get_list(self, list_id):
        return next((r for r in self.rows if r["id"] == list_id), None)

    async def member_rows(self, list_id):
        return []


def _group(status):
    return {"kind": "match", "type": "lead", "conditions": [{"field": "leadStatus", "op": "in", "value": [status]}]}


def _row(list_id, name, include, exclude=(), kind="dynamic"):
    return {"id": list_id, "name": name, "kind": kind, "status": "active", "version": 2,
            "recipe": {"include": list(include), "exclude": list(exclude)}}


@pytest.fixture
def through_db(monkeypatch):
    """The database's answer for each status; starts equal to the CRM's."""
    answers = {k: list(v) for k, v in THROUGH_CRM.items()}
    calls = []

    async def group_ids(cat, group, *, settings=None, now=None, cap=audience.STEP_CAP, within=None):
        await audience_sql.compile_group(cat, group, now=now)     # the real compiler must accept the group
        calls.append((group["conditions"][0]["value"][0], None if within is None else list(within)))
        ids = answers[group["conditions"][0]["value"][0]]
        return [i for i in ids if within is None or i in set(within)]

    monkeypatch.setattr(audience_sql, "group_ids", group_ids)
    answers["calls"] = calls
    return answers


async def _run(rows, **kw):
    out: list[str] = []
    code = await script.compare_all(Crm(), Store(rows), settings(), now=NOW, say=lambda text="": out.append(text), **kw)
    return code, "\n".join(out)


async def test_lists_that_agree_report_no_difference(through_db):
    rows = [_row("a1", "Qualified leads", [_group("Qualified"), _group("Unqualified")], [_group("Disqualified")]),
            _row("s1", "Do not invite", [], kind="static")]
    code, text = await _run(rows)
    assert code == 0
    assert "Include group 1: the same 3 records both ways." in text
    assert "Leave out group 1: the same 1 records both ways." in text
    assert "The list as a whole: the same 4 members both ways." in text        # five included, one left out
    assert "A static list: people added by hand, never run. Skipped." in text
    assert "2 lists: 1 the same both ways, 0 differ or could not be compared, 1 static and skipped." in text
    # the Leave out group was tested within the included records, through the database
    assert ("Disqualified", ["l1", "l2", "l3", "l4", "l5"]) in through_db["calls"]


async def test_a_difference_is_reported_list_by_list_with_the_records(through_db):
    through_db["Qualified"] = ["l1", "l2", "l9"]           # the database: l9 and not l3
    rows = [_row("a1", "Qualified leads", [_group("Qualified")]), _row("b1", "Unqualified leads", [_group("Unqualified")])]
    code, text = await _run(rows)
    assert code == 1
    assert "Include group 1: DIFFERS — 3 through the CRM, 3 through the database." in text
    assert "only through the CRM (1): lead:l3" in text and "only through the database (1): lead:l9" in text
    assert "Leads where Lead status is one of Qualified." in text
    assert "The list as a whole: DIFFERS — 3 members through the CRM, 3 through the database." in text
    assert "\"Unqualified leads\" (b1, dynamic, active, version 2)\n  Include group 1: the same 2 records both ways." in text
    assert "2 lists: 1 the same both ways, 1 differ or could not be compared, 0 static and skipped." in text


async def test_many_differing_records_are_counted_and_a_few_shown(through_db):
    through_db["Qualified"] = [f"x{n:03d}" for n in range(50)]
    code, text = await _run([_row("a1", "Qualified leads", [_group("Qualified")])], show=5)
    assert code == 1 and "only through the database (50): lead:x000, lead:x001, lead:x002, lead:x003, lead:x004 … and 45 more" in text


async def test_an_engine_that_cannot_answer_is_a_difference_not_a_pass(monkeypatch, through_db):
    from core import crm_db

    async def group_ids(*a, **k):
        raise crm_db.Unreachable("Could not connect to the CRM's database at 10.0.0.5, port 3306: refused")

    monkeypatch.setattr(audience_sql, "group_ids", group_ids)
    code, text = await _run([_row("a1", "Qualified leads", [_group("Qualified")])])
    assert code == 1
    assert "Include group 1: could not be run through the database: Could not connect" in text
    assert "The list as a whole could not be compared" in text


async def test_one_list_by_its_id(through_db):
    rows = [_row("a1", "A", [_group("Qualified")]), _row("b1", "B", [_group("Unqualified")])]
    code, text = await _run(rows, only="b1")
    assert code == 0 and '"B"' in text and '"A"' not in text and text.strip().endswith("1 lists: 1 the same both ways, "
                                                                                    "0 differ or could not be compared, 0 static and skipped.")
    code, text = await _run(rows, only="zz")
    assert code == 1 and "No list has the id zz." in text


async def test_todays_engine_is_put_back_exactly(through_db):
    kept = (audience.match_keys, audience.group_where, audience._ids_matching_within)
    await _run([_row("a1", "A", [_group("Qualified")], [_group("Disqualified")])])
    assert (audience.match_keys, audience.group_where, audience._ids_matching_within) == kept
    with pytest.raises(RuntimeError):
        with script.match_groups_from_database(None, settings(), NOW):
            assert audience.match_keys is not kept[0]
            raise RuntimeError("stopped part way")
    assert (audience.match_keys, audience.group_where, audience._ids_matching_within) == kept


def test_the_script_only_reads():
    text = (ROOT / "scripts/compare_list_engines.py").read_text()
    for write in ("client.create", "client.update", "client.delete", ".relate(", ".unrelate(", "client.post",
                  "client.put", "save_list", "replace_recipe_members", "record_counts", "hand_", "set_list_status",
                  "delete_list", "create_list", "copy_list", "INSERT", "UPDATE ", "DELETE "):
        assert write not in text, write
    assert "campaign_list_" + "query" not in text          # it does not read the switch (tests/test_crm_db.py)
    assert "crm_db.missing(settings)" in text and "refresh_into_config" in text


async def test_it_stops_before_anything_when_a_setting_is_missing(monkeypatch, capsys):
    from core import config, settings_store

    class S:
        database_url = ""
        settings_overrides = True
        espo_dry_run = True
        espo_api_key = ""
        espo_base_url = ""

    monkeypatch.setattr(config, "get_settings", lambda: S)
    monkeypatch.setattr(settings_store, "make_settings_store", lambda s: None)
    assert await script.main([]) == 2
    assert "DATABASE_URL is not set" in capsys.readouterr().out
    S.database_url = "postgresql://x"
    assert await script.main([]) == 2
    assert "no CRM" in capsys.readouterr().out
    S.espo_dry_run, S.espo_api_key, S.espo_base_url = False, "k", "https://crm.example"
    S.crm_db_host = S.crm_db_name = S.crm_db_user = S.crm_db_password = ""
    assert await script.main([]) == 2
    out = capsys.readouterr().out
    assert "The CRM database connection is not set up at System Settings." in out and "CRM database address" in out
