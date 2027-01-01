"""The CRM change of topic 177, task 1: one date on Contact and one on User
(``crm-plans/terms-accepted.json``; ``terms-accepted-crm-handoff.md``)."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAN = json.loads((ROOT / "crm-plans/terms-accepted.json").read_text())


def _applier():
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "apply_crm_plan_terms", ROOT / "scripts/apply_crm_plan.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Resp:
    def __init__(self, status, body=None):
        self.status_code = status
        self.content = b"" if body is None else json.dumps(body).encode()
        self.text = self.content.decode()

    def json(self):
        return json.loads(self.content)


class _Crm:
    """Contact and User are the CRM's own record types, so never custom."""

    _base = "https://crm.example/api/v1"

    def __init__(self):
        self.writes = []

    async def _request(self, method, url, op="", params=None, json_body=None):
        if method != "GET":
            self.writes.append((method, url))
            return _Resp(200, {})
        if (params or {}).get("key", "").startswith("scopes."):
            return _Resp(200, {"entity": True, "customizable": True})
        return _Resp(404) if "/Admin/fieldManager/" in url else _Resp(200)


def test_the_plan_is_two_dates_and_nothing_else():
    assert set(PLAN) == {"name", "description", "fields"}
    assert [(f["entity"], f["name"], f["type"]) for f in PLAN["fields"]] == [
        ("Contact", "termsAcceptedOn", "date"), ("User", "termsAcceptedOn", "date")]
    # Read-only drops every write the application makes; required refuses
    # every save of a person who has not accepted.
    assert not [f for f in PLAN["fields"] if f.get("readOnly") or f.get("required")]


def test_the_dry_run_names_two_new_fields_and_writes_nothing():
    crm = _Crm()
    app = _applier().Applier(crm, PLAN, apply=False)
    asyncio.run(app.run())
    assert app.failed == [] and crm.writes == []
    assert app.actions == [
        "create field Contact.cTermsAcceptedOn (date)  [typed 'termsAcceptedOn']",
        "create field User.cTermsAcceptedOn (date)  [typed 'termsAcceptedOn']"]
    handoff = (ROOT / "terms-accepted-crm-handoff.md").read_text()
    assert app.fingerprint() in handoff
