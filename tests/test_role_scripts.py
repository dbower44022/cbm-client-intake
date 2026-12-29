"""#159: every script that updates a Role saves it through one function.

EspoCRM 10 refuses to save a role whose stored field rules hold an empty list
("Bad field-level data. Should be object.", HTTP 400), even when only the
role's ``data`` is sent. ``scripts/espo_admin.save_role`` is the one repair.
These tests fail when a script updates a Role any other way, and run each
script, whole, against a stand-in CRM that refuses as EspoCRM 10 does. No CRM
is reached."""
from __future__ import annotations

import ast
import asyncio
import copy
import importlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.espo import EspoError

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
BASE = "https://crm-test.example.org"
SHARED = "scripts/espo_admin.py"


# --- No script updates a Role on its own ------------------------------------------

def _constants(tree: ast.AST) -> dict[str, str]:
    return {t.id: n.value.value for n in ast.walk(tree)
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
            and isinstance(n.value.value, str) for t in n.targets if isinstance(t, ast.Name)}


def _text(node: ast.AST, names: dict[str, str]) -> str:
    """The text of a string, an f-string or a named constant, as far as it is known."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return names.get(node.id, "")
    if isinstance(node, ast.JoinedStr):
        return "".join(_text(v.value, names) or "{}" if isinstance(v, ast.FormattedValue)
                       else _text(v, names) for v in node.values)
    if isinstance(node, ast.BinOp):
        return _text(node.left, names) + _text(node.right, names)
    return ""


def role_updates(source: str) -> list[int]:
    """The lines of a Python script that update a Role: ``x.update("Role", …)``,
    or any call given PUT or PATCH and a ``Role/<id>`` address."""
    tree = ast.parse(source)
    names = _constants(tree)
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        texts = [_text(a, names) for a in [*node.args, *(k.value for k in node.keywords)]]
        name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
        by_client = name == "update" and "Role" in texts
        by_address = (name.lower() in ("put", "patch", "_put") or {"PUT", "PATCH"} & set(texts)) \
            and any(re.search(r"(^|/)Role/", t) for t in texts)
        if by_client or by_address:
            found.append(node.lineno)
    return found


@pytest.mark.parametrize("line", [
    'client.update("Role", rid, {"data": d})',
    'client.update(entity="Role", record_id=rid, payload=p)',
    'ENTITY = "Role"\nclient.update(ENTITY, rid, p)',
    'self._write("PUT", f"Role/{rid}", {"data": d}, "x")',
    'client._request("PUT", f"{client._base}/Role/{rid}", json_body=b)',
    '_put(client, f"Role/{rid}", b)',
    'http.patch(base + "/api/v1/Role/" + rid, json=b)',
])
def test_the_guard_sees_every_way_of_updating_a_role(line):
    assert role_updates(line)


@pytest.mark.parametrize("line", [
    'client.get("Role", rid)', 'client.create("Role", want)', 'client.update("User", uid, p)',
    'save_role(client, role, {"data": d})', '_get(client, f"Role/{rid}/teams", p)',
])
def test_the_guard_leaves_other_calls_alone(line):
    assert not role_updates(line)


def test_no_script_updates_a_role_except_through_save_role():
    outside = [f"{p.relative_to(ROOT)}:{n}" for p in sorted(SCRIPTS.rglob("*.py"))
               for n in role_updates(p.read_text(encoding="utf-8"))
               if str(p.relative_to(ROOT)) != SHARED]
    assert outside == [], ("save a Role with espo_admin.save_role, never directly; "
                           "EspoCRM 10 refuses the save (#159)")
    assert len(role_updates((ROOT / SHARED).read_text())) == 1


def test_no_shell_script_updates_a_role_over_http():
    for path in sorted(SCRIPTS.rglob("*.sh")):
        assert not re.search(r"\b(PUT|PATCH)\b[^\n]*\bRole/", path.read_text(encoding="utf-8")), path


def test_the_google_removal_never_turns_empty_rules_into_lists():
    """It runs inside the CRM's own container and cannot use save_role."""
    text = (SCRIPTS / "remove_google_integration.sh").read_text()
    assert not re.search(r"json_decode\([^;]*,\s*true\)", text)
    assert '$attr === "fieldData" && $v->{$scope} === []' in text


def test_every_script_that_saves_a_role_is_run_below():
    users = {p.stem for p in SCRIPTS.rglob("*.py")
             if re.search(r"await save_role\(", p.read_text(encoding="utf-8"))}
    covered = set(MIGRATIONS) | {
        "align_crmtest_roles", "migrate_api_role_newer_entities", "migrate_training_help_user",
        "build_networkstandard", "apply_api_half", "migrate_chapter_news_schema",
        "grant_sponsor_session_access",     # tests/test_grant_sponsor_session_access.py
        "grant_role_rights",                # tests/test_grant_role_rights.py
    }
    assert users == covered


# --- A CRM that refuses as EspoCRM 10 does ----------------------------------------

REAL_RULE = {"title": {"read": "yes", "edit": "no"}}
OLD_FIELD_DATA = {"Account": [], "Contact": REAL_RULE, "CSession": []}
OLD_DATA = {"Account": {"create": "no", "read": "all", "edit": "no", "delete": "no", "stream": "no"}}


class _Resp:
    def __init__(self, body=None, status=200):
        self.status_code, self._body = status, body
        self.text = json.dumps(body) if body is not None else ""
        self.content = self.text.encode()

    def json(self):
        return copy.deepcopy(self._body)


class _Fields(dict):
    """A record type that has whatever field it is asked about."""

    def __contains__(self, key):
        return True


class StrictCRM:
    """Holds records; a role saved with a list in its field rules is refused,
    whether the list was sent or was already stored."""

    _base = f"{BASE}/api/v1"

    def __init__(self, scopes=(), any_role=True, field_data=None):
        self.rows: dict[str, dict[str, dict]] = {"Role": {}, "User": {}, "Team": {}}
        self.scopes, self.any_role = list(scopes), any_role
        self.field_data = OLD_FIELD_DATA if field_data is None else field_data
        self.before: dict[str, dict] = {}
        self.saves: list[dict] = []
        self.settings: dict = {}

    def add_role(self, name, data=None):
        role = {"id": f"r{len(self.rows['Role'])}", "name": name,
                "data": copy.deepcopy(OLD_DATA if data is None else data),
                "fieldData": copy.deepcopy(self.field_data)}
        self.rows["Role"][role["id"]] = role
        self.before[role["id"]] = copy.deepcopy(role)
        return role

    async def app_user(self):
        return {"user": {"userName": "admin", "type": "admin"}}

    async def metadata(self, key):
        if key == "scopes":
            return {s: {"acl": True} for s in self.scopes}
        if key == "entityDefs":
            return {}
        if key.endswith(".fields"):
            return _Fields(name={})
        return {"fields": _Fields(name={})}

    async def list(self, entity, *, where=None, select=None, max_size=50, **_):
        rows = self.rows.setdefault(entity, {})
        if where:
            attr, value = where[0]["attribute"], where[0]["value"]
            if entity == "Role" and self.any_role and not any(r["name"] == value for r in rows.values()):
                self.add_role(value)
            found = [r for r in rows.values() if r.get(attr) == value]
        else:
            found = list(rows.values())
        # As the CRM does, a list never carries the field rules.
        return {"list": [{k: v for k, v in r.items() if k not in ("data", "fieldData")} for r in found]}

    async def get(self, entity, record_id, select=None):
        return copy.deepcopy(self.rows[entity][record_id])

    def _check(self, rules):
        if isinstance(rules, list) or any(isinstance(v, list) for v in (rules or {}).values()):
            raise EspoError("update Role failed: HTTP 400 [Bad field-level data. Should be object.]")

    async def update(self, entity, record_id, payload):
        row = self.rows[entity][record_id]
        if entity == "Role":
            self._check(payload.get("fieldData", row.get("fieldData")))
            self.saves.append(copy.deepcopy(payload))
        row.update(copy.deepcopy(payload))
        return copy.deepcopy(row)

    async def create(self, entity, payload):
        if entity == "Role":
            self._check(payload.get("fieldData"))
        rows = self.rows.setdefault(entity, {})
        row = {"id": f"{entity}-{len(rows)}", "apiKey": "k", **copy.deepcopy(payload)}
        rows[row["id"]] = row
        return copy.deepcopy(row)

    async def relate(self, *_, **__):
        return None

    async def _request(self, method, url, op="", params=None, json_body=None, **_):
        path = url.removeprefix(self._base + "/")
        if path == "Settings":
            if method == "PUT":
                self.settings.update(json_body)
            return _Resp(self.settings)
        if path.startswith("Admin/") or path.count("/") == 2:
            return _Resp({"list": []})
        entity, _, rid = path.partition("/")
        if method == "GET":
            return _Resp(await self.get(entity, rid) if rid else await self.list(entity))
        assert method == "PUT", (method, path)
        return _Resp(await self.update(entity, rid, json_body))


def _assert_saved(crm: StrictCRM):
    assert crm.saves, "no role was saved"
    for payload in crm.saves:
        assert isinstance(payload["fieldData"], dict)
        assert all(isinstance(v, dict) for v in payload["fieldData"].values())
    # Nothing a role already granted or restricted was lost.
    for rid, old in crm.before.items():
        now = crm.rows["Role"][rid]
        if isinstance(crm.field_data, dict):
            assert now["fieldData"]["Contact"]["title"] == REAL_RULE["title"], old["name"]
        for action, level in OLD_DATA["Account"].items():
            if level != "no" and "Account" in old["data"]:
                assert now["data"]["Account"][action] == level


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sign_in(monkeypatch, mod, crm, *argv):
    async def login(*_a, **_k):
        return "admin", "token"

    monkeypatch.setattr(mod, "login_token", login)
    monkeypatch.setattr(mod, "EspoClient", SimpleNamespace(for_user_token=lambda *a, **k: crm))
    monkeypatch.setattr(sys, "argv", [mod.__file__, *argv])
    for key in ("BASE", "USER", "PASS"):
        monkeypatch.setenv(f"ESPO_ADMIN_{key}", BASE if key == "BASE" else "x")


MIGRATIONS = [
    "migrate_ambassador_roles", "migrate_assignment_decline_roles",
    "migrate_client_assignment_role", "migrate_contact_detail_roles",
    "migrate_enrichment_roles", "migrate_evaluation_roles", "migrate_feedback_roles",
    "migrate_grant_roles",
    "migrate_outreach_roles", "migrate_partner_association_roles", "migrate_presenter_roles",
    "migrate_template_delete_role",
]


@pytest.mark.parametrize("field_data", [OLD_FIELD_DATA, []], ids=["entity-lists", "whole-list"])
@pytest.mark.parametrize("name", MIGRATIONS)
def test_a_grant_script_saves_an_old_role(name, field_data, monkeypatch, capsys):
    mod, crm = importlib.import_module(f"scripts.{name}"), StrictCRM(field_data=field_data)
    _sign_in(monkeypatch, mod, crm)
    assert asyncio.run(mod.main()) == 0
    assert crm.saves == [], "the dry run wrote"
    _sign_in(monkeypatch, mod, crm, "--apply")
    code = asyncio.run(mod.main())
    out = capsys.readouterr().out
    assert code == 0 and "FAILED" not in out, out
    _assert_saved(crm)
    saved = len(crm.saves)
    assert asyncio.run(mod.main()) == 0 and len(crm.saves) == saved   # nothing left to do


def test_the_template_category_script_uses_the_repaired_engine(monkeypatch):
    category = importlib.import_module("scripts.migrate_template_category_role")
    crm = StrictCRM()
    monkeypatch.setattr(category.engine, "ROLE_SCOPE_GRANTS", category.ROLE_SCOPE_GRANTS)
    monkeypatch.setattr(category.engine, "ROLE_PERMISSIONS", [])
    _sign_in(monkeypatch, category.engine, crm, "--apply")
    assert asyncio.run(category.engine.main()) == 0
    _assert_saved(crm)


def test_the_newer_entities_script_saves_an_old_role(monkeypatch):
    mod = importlib.import_module("scripts.migrate_api_role_newer_entities")
    crm = StrictCRM(scopes=[scope for scope, _ in mod.GRANTS])
    _sign_in(monkeypatch, mod, crm, "--apply")
    assert asyncio.run(mod.main()) == 0
    _assert_saved(crm)


def test_the_crm_test_alignment_saves_an_old_role(monkeypatch, capsys):
    mod = importlib.import_module("scripts.align_crmtest_roles")
    crm = StrictCRM()
    for role in dict.fromkeys(c[0] for c in mod.CHANGES):
        crm.add_role(role, {**OLD_DATA, **{c[2]: {"read": "own"} for c in mod.CHANGES
                                           if c[0] == role and c[1] == "scope-remove"}})
    _sign_in(monkeypatch, mod, crm, "--apply")
    assert asyncio.run(mod.main()) == 0, capsys.readouterr().out
    _assert_saved(crm)


def test_the_training_help_script_corrects_an_old_role(monkeypatch, tmp_path):
    mod = importlib.import_module("scripts.migrate_training_help_user")
    crm = StrictCRM(scopes=mod.SCOPES, field_data=[])
    _sign_in(monkeypatch, mod, crm, "--apply")
    monkeypatch.setattr(mod, "_env_path", lambda: tmp_path / "keys.env")
    monkeypatch.setattr(mod, "_read_env", lambda _p: {mod.KEY_NAME: "x"})
    # Scopes the role should not hold are this script's to remove: start it bare.
    crm.add_role(mod.ROLE, {})
    assert asyncio.run(mod.apply(True)) == 0
    assert crm.saves and crm.saves[0]["fieldData"] == {}


def test_the_network_standard_grant_saves_an_old_role():
    mod = _load("scripts/build_networkstandard.py", "networkstandard_role_test")
    crm = StrictCRM()
    crm.add_role("CustomAppAPIRole")
    dry = mod.Builder(crm, {}, apply=False)
    asyncio.run(dry.role_grant("CustomAppAPIRole"))
    assert dry.actions and not crm.saves
    live = mod.Builder(crm, {}, apply=True)
    asyncio.run(live.role_grant("CustomAppAPIRole"))
    assert live.failed == [] and len(live.actions) == 1
    _assert_saved(crm)
    assert crm.rows["Role"]["r0"]["data"][mod.ENTITY] == mod.GRANT


def test_the_network_standard_grant_reports_a_refusal():
    mod = _load("scripts/build_networkstandard.py", "networkstandard_refusal_test")
    crm = StrictCRM(field_data={"Contact": [{"title": "no"}]})
    crm.add_role("CustomAppAPIRole")
    live = mod.Builder(crm, {}, apply=True)
    asyncio.run(live.role_grant("CustomAppAPIRole"))
    assert live.actions == [] and "non-empty list" in live.failed[0] and not crm.saves


def test_the_chapter_build_updates_old_roles(monkeypatch, tmp_path):
    mod = _load("scripts/rehearsal/apply_api_half.py", "apply_api_half_role_test")
    captured = json.loads((mod.CAP / "roles.json").read_text())
    scopes = {s for r in captured for col in ("data", "fieldData") for s in json.loads(r[col] or "{}")}
    crm = StrictCRM(scopes=scopes, any_role=False, field_data={"Account": []})
    for r in captured[:-1]:             # the last one is created, not updated
        crm.add_role(r["name"], {})
    env, form = tmp_path / "chapter.env", tmp_path / "form.yaml"
    env.write_text(f"ESPO_ADMIN_BASE={BASE}\nESPO_ADMIN_USER=x\nESPO_ADMIN_PASS=x\n")
    form.write_text("chapter:\n  name: Akron\n  slug: akron\n")
    _sign_in(monkeypatch, mod, crm)
    monkeypatch.setattr(mod, "HERE", tmp_path)     # the result file
    asyncio.run(mod.run(SimpleNamespace(env=str(env), values=str(form), apply=True)))
    result = json.loads((tmp_path / "api-half-result.json").read_text())
    roles = {d["target"]: d for d in result["directives"] if d["category"] == "role"}
    assert {d["outcome"] for d in roles.values()} == {"applied"}, roles
    assert len(roles) == len(captured) and len(crm.saves) == len(captured) - 1
    assert all(isinstance(v, dict) for s in crm.saves for v in s["fieldData"].values())


# --- save_role itself -------------------------------------------------------------

def _shared():
    return importlib.import_module("scripts.espo_admin")


def test_a_save_sends_the_roles_own_rules_and_returns_the_read_back():
    crm = StrictCRM()
    role = asyncio.run(crm.get("Role", crm.add_role("R")["id"]))
    after = asyncio.run(_shared().save_role(crm, role, {"exportPermission": "yes"}))
    assert crm.saves == [{"exportPermission": "yes",
                          "fieldData": {"Account": {}, "Contact": REAL_RULE, "CSession": {}}}]
    assert after["exportPermission"] == "yes"
    assert role["fieldData"] == OLD_FIELD_DATA       # the caller's copy is untouched


def test_a_save_refuses_what_it_cannot_send_and_writes_nothing():
    shared, crm = _shared(), StrictCRM()
    for role in ({"id": "r", "name": "R"},                                   # rules never read
                 {"id": "r", "name": "R", "fieldData": [1]},
                 {"id": "r", "name": "R", "fieldData": {"Contact": [{"a": 1}]}}):
        with pytest.raises(shared.Refused):
            asyncio.run(shared.save_role(crm, role, {"data": {}}))
    assert crm.saves == []


def test_rules_that_read_back_changed_are_reported():
    shared, crm = _shared(), StrictCRM()
    role = asyncio.run(crm.get("Role", crm.add_role("R")["id"]))
    real = crm.update

    async def losing_a_rule(entity, rid, payload):
        await real(entity, rid, {**payload, "fieldData": {}})

    crm.update = losing_a_rule
    with pytest.raises(shared.RoleRulesChanged) as exc:
        asyncio.run(shared.save_role(crm, role, {"data": {}}))
    assert exc.value.after["fieldData"] == {}


def test_the_old_import_still_works():
    from scripts import grant_sponsor_session_access as grant
    assert grant.object_field_data({"A": []}) == {"A": {}}
    assert grant.same_field_data([], {})


def test_a_password_shaped_like_a_placeholder_is_never_printed(capsys):
    env = {"ESPO_ADMIN_BASE": BASE, "ESPO_ADMIN_USER": "admin", "ESPO_ADMIN_PASS": "<s3cret>"}
    with pytest.raises(SystemExit):
        asyncio.run(_shared().connect(env))
    printed = capsys.readouterr()
    assert "s3cret" not in printed.err + printed.out and "ESPO_ADMIN_PASS" in printed.err
