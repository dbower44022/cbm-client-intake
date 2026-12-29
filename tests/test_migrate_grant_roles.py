"""#153: the access script for the grant record types. It gives one role the
levels of the handoff, never lowers or removes one, and does nothing until the
three record types exist. No CRM is reached. The dry run, the save of an old
role and the second run are in ``tests/test_role_scripts.py``."""
from __future__ import annotations

import asyncio
import re
from pathlib import Path

from scripts import migrate_grant_roles as mod
from scripts.migrate_grant_schema import NEW_ENTITIES
from sessions import service
from tests.test_role_scripts import StrictCRM, _sign_in

ROOT = Path(__file__).resolve().parents[1]
WANT = {"create": "yes", "read": "all", "edit": "all", "delete": "no", "stream": "no"}


def _run(monkeypatch, crm, *argv):
    _sign_in(monkeypatch, mod, crm, *argv)
    return asyncio.run(mod.main())


def _role(crm, name="Sponsor Manager Role"):
    return next(r for r in crm.rows["Role"].values() if r["name"] == name)


def test_it_covers_the_record_types_the_schema_script_makes_and_the_application_uses():
    assert set(mod.ENTITIES) == {"C" + e["name"] for e in NEW_ENTITIES}
    assert {service.GRANT, service.DELIVERABLE} <= set(mod.ENTITIES)


def test_the_levels_are_the_handoffs():
    text = (ROOT / "cgrant-entities-crm-handoff.md").read_text()
    for entity in mod.ENTITIES:
        assert re.search(rf"\| `{entity}` \| ✔ \| \*\*All\*\* \| ✔ \| ✘ \| — \|", text)
    assert mod.LEVELS == {"create": "yes", "read": "all", "edit": "all"}


def test_one_save_gives_the_one_role_all_three_and_touches_nothing_else(monkeypatch, capsys):
    crm = StrictCRM(any_role=False)
    held = {"CContribution": {"create": "yes", "read": "all", "edit": "all", "delete": "no"}}
    crm.add_role("Sponsor Manager Role", held)
    crm.add_role("CustomAppAPIRole", held)
    assert _run(monkeypatch, crm) == 0 and crm.saves == []
    assert "WOULD set Sponsor Manager Role: CGrantReport {create: (not set) -> yes" in capsys.readouterr().out
    assert _run(monkeypatch, crm, "--apply") == 0
    assert len(crm.saves) == 1 and set(crm.saves[0]) == {"data", "fieldData"}
    assert _role(crm)["data"] == {**held, **{e: WANT for e in mod.ENTITIES}}
    assert _role(crm, "CustomAppAPIRole")["data"] == held


def test_a_higher_level_is_kept_and_a_delete_is_named(monkeypatch, capsys):
    crm = StrictCRM(any_role=False)
    crm.add_role("Sponsor Manager Role", {"CGrant": {
        "create": "yes", "read": "own", "edit": "all", "delete": "all", "stream": "all"}})
    assert _run(monkeypatch, crm, "--apply") == 0
    assert _role(crm)["data"]["CGrant"] == {
        "create": "yes", "read": "all", "edit": "all", "delete": "all", "stream": "all"}
    assert "may delete CGrant ('all')" in capsys.readouterr().out


def test_nothing_is_done_until_all_three_record_types_exist(monkeypatch, capsys):
    crm = StrictCRM(any_role=False)
    crm.add_role("Sponsor Manager Role", {})
    real = crm.metadata

    async def without_reports(key):
        return None if key == "entityDefs.CGrantReport" else await real(key)

    crm.metadata = without_reports
    assert _run(monkeypatch, crm, "--apply") == 2 and crm.saves == []
    assert "CGrantReport: not on this CRM" in capsys.readouterr().err


def test_a_missing_role_is_reported_and_not_made(monkeypatch, capsys):
    crm = StrictCRM(any_role=False)
    assert _run(monkeypatch, crm, "--apply") == 1
    assert crm.saves == [] and crm.rows["Role"] == {}
    assert "role 'Sponsor Manager Role' does not exist" in capsys.readouterr().out
