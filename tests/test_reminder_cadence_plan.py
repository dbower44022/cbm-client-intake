"""The cadence choices (#164, task 2): ``crm-plans/reminder-cadence.json``.

The plan writes two present lists whole, to keep them in a sensible order, so
these tests hold it to adding only: every choice the Association's CRM held on
12-22-26 stays, and no list offers one interval twice.
"""
from __future__ import annotations

import asyncio
import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from sessions import details

ROOT = Path(__file__).resolve().parents[1]
PLAN = json.loads((ROOT / "crm-plans/reminder-cadence.json").read_text(encoding="utf-8"))

#: The live lists, read on the Association's CRM 12-22-26.
LIVE = {
    ("CEngagement", "meetingCadence"): ["Weekly", "Bi-Weekly", "Monthly", "As Needed"],
    ("CPartnerProfile", "partnerContactCadence"):
        ["Monthly", "Quarterly", "Semi-Annually", "Annually", "As-Needed"],
}
#: Ruling DR17's eight choices, in its order.
RULED = ["Weekly", "Every 2 weeks", "Monthly", "Every 2 months", "Every 3 months",
         "Every 6 months", "Yearly", "As needed"]
#: Present choices that mean one of the eight in other words.
SAME = {"Bi-Weekly": "Every 2 weeks", "Quarterly": "Every 3 months",
        "Semi-Annually": "Every 6 months", "Annually": "Yearly",
        "As Needed": "As needed", "As-Needed": "As needed"}
FUNDER = ("CSponsorProfile", "funderContactCadence")
FINGERPRINT = "7d90965d21f3"  # the Association's dry run, 12-23-26


def _applier():
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "apply_crm_plan_for_cadence", ROOT / "scripts/apply_crm_plan.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


applier = _applier()


def _planned() -> dict[tuple[str, str], list[str]]:
    lists = {(s["entity"], s["name"]): s["params"]["options"] for s in PLAN["fieldParams"]}
    lists.update({(s["entity"], s["name"]): s["options"] for s in PLAN["fields"]})
    return lists


class _Resp:
    def __init__(self, status, body=None):
        self.status_code = status
        self.content = b"" if body is None else json.dumps(body).encode()
        self.text = ""

    def json(self):
        return json.loads(self.content)


class _Crm:
    """The three record types as the Association held them, with writes kept."""

    _base = "https://crm.example/api/v1"

    def __init__(self):
        self.fields = {e: {} for e in ("CEngagement", "CPartnerProfile", "CSponsorProfile")}
        for (entity, name), options in LIVE.items():
            self.fields[entity][name] = {"type": "enum", "options": list(options),
                                         "maxLength": 100, "isCustom": True}
        self.writes: list[tuple[str, str]] = []

    async def _request(self, method, url, op="", params=None, json_body=None):
        path = url[len(self._base) + 1:]
        if method != "GET":
            self.writes.append((method, path))
            body = {k: v for k, v in copy.deepcopy(json_body or {}).items()
                    if k not in ("name", "label", "tooltipText")}
            if method == "PUT":
                _, _, entity, name = path.split("/")
                self.fields[entity][name] = {**body, "isCustom": True}
            elif path.startswith("Admin/fieldManager/"):
                self.fields[path.split("/")[2]][json_body["name"]] = {**body, "isCustom": True}
            return _Resp(200, {})
        if path.startswith("Admin/fieldManager/"):
            _, _, entity, name = path.split("/")
            have = self.fields[entity].get(name)
            return _Resp(200, {**have, "label": name}) if have else _Resp(500)
        node = {"scopes": {e: {"isCustom": True} for e in self.fields},
                "entityDefs": {e: {"fields": f} for e, f in self.fields.items()}}
        for part in (params or {}).get("key", "").split("."):
            node = node.get(part) if isinstance(node, dict) else None
        return _Resp(200, node) if node else _Resp(200)


def _run(crm, apply=False, plan=PLAN):
    app = applier.Applier(crm, plan, apply=apply)
    asyncio.run(app.run())
    return app


def test_the_plan_touches_three_fields_and_only_their_choices():
    assert set(PLAN) == {"name", "description", "fields", "fieldParams"}
    assert set(_planned()) == {*LIVE, FUNDER}
    assert all(set(s["params"]) == {"options"} for s in PLAN["fieldParams"])
    funder, = PLAN["fields"]
    assert funder["type"] == "enum" and funder["options"][0] == ""
    assert not {"readOnly", "required", "default"} & set(funder)


@pytest.mark.parametrize("field", LIVE, ids=lambda f: f[1])
def test_every_present_choice_stays_in_its_present_order(field):
    kept = [o for o in _planned()[field] if o in LIVE[field]]
    assert kept == LIVE[field]


@pytest.mark.parametrize("field", [*LIVE, FUNDER], ids=lambda f: f[1])
def test_each_ruled_cadence_is_offered_once_shortest_first(field):
    assert [SAME.get(o, o) for o in _planned()[field] if o] == RULED


@pytest.mark.parametrize("field", LIVE, ids=lambda f: f[1])
def test_an_added_choice_uses_the_rulings_own_words(field):
    assert {o for o in _planned()[field] if o not in LIVE[field]} <= set(RULED)


def test_the_dry_run_writes_nothing_and_prints_the_associations_fingerprint():
    crm = _Crm()
    app = _run(crm)
    assert not app.failed and crm.writes == [] and len(app.actions) == 3
    assert app.fingerprint() == FINGERPRINT


def test_the_apply_reads_back_and_a_second_run_plans_nothing():
    crm = _Crm()
    app = _run(crm, apply=True)
    assert not app.failed, app.failed
    for (entity, name), options in _planned().items():
        assert crm.fields[entity][name]["options"] == options
        assert not crm.fields[entity][name].get("readOnly")
    assert crm.fields["CEngagement"]["meetingCadence"]["maxLength"] == 100
    again = _run(crm)
    assert again.actions == [] and not again.failed and len(again.skipped) == 3


def test_a_crm_with_a_choice_of_its_own_gives_another_fingerprint():
    """The plan writes the whole list, so it would remove that choice: the
    fingerprint is what stops an apply there."""
    crm = _Crm()
    crm.fields["CEngagement"]["meetingCadence"]["options"].insert(1, "Twice a week")
    app = _run(crm)
    assert app.fingerprint() != FINGERPRINT
    assert any("Twice a week" in a for a in app.actions)


@pytest.mark.parametrize("field", [*LIVE, FUNDER], ids=lambda f: f[1])
def test_a_details_save_keeps_every_choice(field):
    options = _planned()[field]
    spec = {f["name"]: f for f in details._field_spec(
        {field[1]: {"type": "enum", "options": options}}, field[0])}
    for choice in filter(None, options):
        assert details._clean_changes(spec, {field[1]: choice}) == {field[1]: choice}
