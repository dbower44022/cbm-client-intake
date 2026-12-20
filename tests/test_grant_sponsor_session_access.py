"""#115: the script that gives the Sponsor Manager Role the Partner Manager
Role's session (CSession) access. It ships in the image so Cleveland's
production can run it from the web console. These tests pin what a person
running it relies on: it changes one key of one role, copies the source
role's own entry, refuses rather than overwrites, prints the undo copy, and
holds the production guard and the fingerprint. No CRM is reached."""
from __future__ import annotations

import asyncio
import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(rel: str, name: str):
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


g = _load("scripts/grant_sponsor_session_access.py", "grant_sponsor_session_access_under_test")

PARTNER = {"create": "yes", "read": "all", "edit": "team", "delete": "no", "stream": "all"}
FIELD_DATA = {"CSponsorProfile": {"notes": {"read": "yes", "edit": "no"}}}


class _Resp:
    def __init__(self, status: int):
        self.status_code = status


class _FakeCRM:
    """Two roles, the way the CRM answers list/get/update for Role."""

    _base = "https://crm.example/api/v1"

    def __init__(self, partner_entry=PARTNER, sponsor_data=None, extra_roles=(),
                 sponsor_field_data=None):
        self.roles = {
            "r-partner": {"id": "r-partner", "name": g.SOURCE_ROLE,
                          "data": {"CSession": copy.deepcopy(partner_entry),
                                   "CPartnerProfile": {"read": "team"}},
                          "fieldData": {}},
            "r-sponsor": {"id": "r-sponsor", "name": g.TARGET_ROLE,
                          "data": copy.deepcopy(sponsor_data if sponsor_data is not None
                                                else {"CSponsorProfile": {"read": "team"}}),
                          "fieldData": copy.deepcopy(FIELD_DATA if sponsor_field_data is None
                                                     else sponsor_field_data)},
        }
        for i, name in enumerate(extra_roles):
            self.roles[f"r-x{i}"] = {"id": f"r-x{i}", "name": name, "data": {}, "fieldData": {}}
        self.updates: list[tuple[str, dict]] = []
        self.rebuilds = 0

    async def list(self, entity, *, where=None, select=None, max_size=50, **_):
        assert entity == "Role"
        name = where[0]["value"]
        return {"list": [{"id": r["id"], "name": r["name"]}
                         for r in self.roles.values() if r["name"] == name]}

    async def get(self, entity, record_id, select=None):
        return copy.deepcopy(self.roles[record_id])

    async def update(self, entity, record_id, payload):
        # EspoCRM 10 validates the role's field rules as they will be saved
        # (the stored ones when the payload sends none) and refuses a list.
        fd = payload.get("fieldData", self.roles[record_id]["fieldData"])
        if not isinstance(fd, dict) or any(not isinstance(v, dict) for v in fd.values()):
            raise g.EspoError(f"update Role/{record_id} failed: HTTP 400 "
                              "[Bad field-level data. Should be object.]")
        self.updates.append((record_id, copy.deepcopy(payload)))
        self.roles[record_id]["data"] = copy.deepcopy(payload["data"])
        if "fieldData" in payload:
            self.roles[record_id]["fieldData"] = copy.deepcopy(payload["fieldData"])
        return {}

    async def _request(self, method, url, op="", params=None, json_body=None):
        assert url.endswith("/Admin/rebuild")
        self.rebuilds += 1
        return _Resp(200)


def _args(*argv):
    return g.parse_args(list(argv))


def _run(crm, *argv):
    lines: list[str] = []
    code = asyncio.run(g.run(crm, _args(*argv), out=lines.append))
    return code, "\n".join(lines)


def _fingerprint(text: str) -> str:
    return text.split("Fingerprint: ")[1].split()[0]


def test_dry_run_writes_nothing_and_prints_the_undo_copy():
    crm = _FakeCRM()
    code, text = _run(crm)
    assert code == 0 and crm.updates == [] and crm.rebuilds == 0
    assert "WOULD set Sponsor Manager Role CSession" in text
    assert "BEGIN UNDO COPY: Sponsor Manager Role" in text and "END UNDO COPY" in text
    block = text.split("before this run -----\n")[1].split("\n----- END")[0]
    saved = json.loads(block)
    assert saved["data"] == {"CSponsorProfile": {"read": "team"}}
    assert saved["fieldData"] == FIELD_DATA and saved["id"] == "r-sponsor"
    assert "--undo absent" in text
    assert "--apply --production --expect" in text
    assert "--accept-different-source" not in text


def test_apply_changes_only_the_csession_entry_and_reads_it_back():
    crm = _FakeCRM()
    _, dry = _run(crm)
    code, text = _run(crm, "--apply", "--production", "--expect", _fingerprint(dry))
    assert code == 0, text
    assert [rid for rid, _ in crm.updates] == ["r-sponsor"]
    assert crm.roles["r-sponsor"]["data"] == {"CSponsorProfile": {"read": "team"},
                                              "CSession": PARTNER}
    assert crm.roles["r-sponsor"]["fieldData"] == FIELD_DATA
    assert crm.roles["r-partner"]["data"]["CSession"] == PARTNER
    assert crm.rebuilds == 1
    assert "Written and read back" in text
    # Run again: nothing to do, nothing written.
    code, text = _run(crm, "--apply", "--production")
    assert code == 0 and len(crm.updates) == 1 and "Nothing to do" in text


def test_a_false_entry_is_a_gap_and_its_undo_puts_false_back():
    crm = _FakeCRM(sponsor_data={"CSession": False})
    code, text = _run(crm)
    assert code == 0 and "--undo 'false'" in text


def test_expect_refuses_when_the_role_moved_after_the_dry_run():
    crm = _FakeCRM()
    _, dry = _run(crm)
    crm.roles["r-sponsor"]["data"]["Contact"] = {"read": "own"}   # someone edits the role
    with pytest.raises(g.Refused) as exc:
        _run(crm, "--apply", "--production", "--expect", _fingerprint(dry))
    assert exc.value.code == 2 and crm.updates == []


def test_a_different_existing_entry_is_never_overwritten():
    crm = _FakeCRM(sponsor_data={"CSession": {"create": "no", "read": "own", "edit": "no",
                                              "delete": "no", "stream": "no"}})
    with pytest.raises(g.Refused) as exc:
        _run(crm, "--apply", "--production")
    assert exc.value.code == 1 and crm.updates == []


def test_a_source_that_differs_from_the_association_needs_a_person():
    other = dict(PARTNER, edit="all")
    crm = _FakeCRM(partner_entry=other)
    code, text = _run(crm)
    assert code == 0 and "NOTE:" in text and "--accept-different-source" in text
    with pytest.raises(g.Refused):
        _run(crm, "--apply", "--production")
    assert crm.updates == []
    code, _ = _run(crm, "--apply", "--production", "--accept-different-source")
    assert code == 0 and crm.roles["r-sponsor"]["data"]["CSession"] == other


@pytest.mark.parametrize("partner_entry", [None, False, {}])
def test_no_source_entry_refuses(partner_entry):
    crm = _FakeCRM(partner_entry=partner_entry)
    with pytest.raises(g.Refused) as exc:
        _run(crm)
    assert exc.value.code == 2


def test_a_missing_or_doubled_role_refuses():
    crm = _FakeCRM()
    del crm.roles["r-partner"]
    with pytest.raises(g.Refused):
        _run(crm)
    crm = _FakeCRM(extra_roles=[g.TARGET_ROLE])
    with pytest.raises(g.Refused):
        _run(crm)


def test_undo_restores_only_csession():
    crm = _FakeCRM()
    _run(crm, "--apply", "--production")
    code, text = _run(crm, "--undo", "absent")
    assert code == 0 and len(crm.updates) == 1 and "Fingerprint:" in text
    code, _ = _run(crm, "--undo", "absent", "--apply", "--production")
    assert code == 0
    assert crm.roles["r-sponsor"]["data"] == {"CSponsorProfile": {"read": "team"}}
    assert crm.roles["r-sponsor"]["fieldData"] == FIELD_DATA


def test_undo_values():
    assert g.parse_undo("absent") == g.ABSENT
    assert g.parse_undo("false") is False
    assert g.parse_undo('{"read":"no"}') == {"read": "no"}
    for bad in ("true", "[1]", "nonsense"):
        with pytest.raises(g.Refused):
            g.parse_undo(bad)


def test_read_back_that_disagrees_fails():
    crm = _FakeCRM()

    async def stripping_update(entity, record_id, payload):
        crm.updates.append((record_id, payload))
        data = dict(payload["data"])
        data.pop("CSession", None)
        crm.roles[record_id]["data"] = data
        return {}

    crm.update = stripping_update
    code, text = _run(crm, "--apply", "--production")
    assert code == 1 and "READ-BACK DISAGREES" in text and crm.rebuilds == 0


def test_production_guard():
    live = "https://crm.clevelandbusinessmentors.org"
    assert g.production_guard(live, _args()) is None                       # dry run
    assert "--production" in g.production_guard(live, _args("--apply"))
    assert g.production_guard(live, _args("--apply", "--production")) is None
    assert g.production_guard("https://crm-test.example.org", _args("--apply")) is None
    assert "--production" in g.production_guard(live, _args("--undo", "absent", "--apply"))


def test_it_ships_in_the_image():
    ignore = (ROOT / ".dockerignore").read_text()
    assert "scripts" not in [line.strip().rstrip("/") for line in ignore.splitlines()]


# Cleveland's production, 12-19-26: every entity with no field rules stored as
# an empty list, which EspoCRM 10 refuses on any save of the role.
CLEVELAND_FIELD_DATA = {"Account": [], "CSession": [], "CSponsorProfile": [], "Contact": []}


def test_list_shaped_empty_field_rules_are_sent_as_objects():
    crm = _FakeCRM(sponsor_field_data=CLEVELAND_FIELD_DATA)
    _, dry = _run(crm)
    code, text = _run(crm, "--apply", "--production", "--expect", _fingerprint(dry))
    assert code == 0, text
    (rid, payload), = crm.updates
    assert rid == "r-sponsor"
    assert payload["data"]["CSession"] == PARTNER
    assert payload["fieldData"] == {k: {} for k in CLEVELAND_FIELD_DATA}
    assert "Written and read back" in text and crm.rebuilds == 1


def test_the_fingerprint_does_not_depend_on_the_fix():
    """The fingerprint hashes the role as read, so a dry run before the fix and
    an apply after it agree (Cleveland's 5c135164990b stays valid)."""
    crm = _FakeCRM(sponsor_field_data=CLEVELAND_FIELD_DATA)
    target = asyncio.run(crm.get("Role", "r-sponsor"))
    source = asyncio.run(crm.get("Role", "r-partner"))
    want = g.fingerprint("grant", source, target, g.granted_data(target["data"], PARTNER))
    _, dry = _run(crm)
    assert _fingerprint(dry) == want


def test_rule_content_is_never_changed_and_whole_list_becomes_object():
    assert g.object_field_data(None) is None
    assert g.object_field_data([]) == {}
    assert g.object_field_data(FIELD_DATA) == FIELD_DATA
    assert g.object_field_data({"A": [], **FIELD_DATA}) == {"A": {}, **FIELD_DATA}
    for bad in ([1], {"A": [{"read": "no"}]}, "x"):
        with pytest.raises(g.Refused):
            g.object_field_data(bad)


def test_empty_field_rules_compare_equal_however_stored():
    assert g.same_field_data({"A": [], "B": {}}, {"A": {}})
    assert g.same_field_data([], {}) and g.same_field_data(None, {"A": []})
    assert not g.same_field_data(FIELD_DATA, {"CSponsorProfile": []})


def test_undo_also_sends_list_shaped_rules_as_objects():
    crm = _FakeCRM(sponsor_field_data=CLEVELAND_FIELD_DATA,
                   sponsor_data={"CSponsorProfile": {"read": "team"}, "CSession": PARTNER})
    code, text = _run(crm, "--undo", "absent", "--apply", "--production")
    assert code == 0, text
    assert crm.roles["r-sponsor"]["data"] == {"CSponsorProfile": {"read": "team"}}
