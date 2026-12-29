"""#153 and #150: ``scripts/grant_role_rights.py`` raises only the approved
levels of one role, on the CRM it is told, and its printed undo puts the role
back exactly. No CRM is reached."""
from __future__ import annotations

import asyncio
import copy
import shlex
from types import SimpleNamespace

import pytest

from scripts import grant_role_rights as g
from scripts import migrate_actionlog_record_entities as actionlog

HOST = "crm.example.org"
FUNDER = {"create": "yes", "read": "team", "edit": "team", "delete": "no", "stream": "no"}
OTHER = {"create": "no", "read": "own", "edit": "no", "delete": "no", "stream": "no"}
START = {
    "Sponsor Manager Role": {"CSponsorProfile": FUNDER, "Contact": OTHER},
    "Client Assignment Role": {"Contact": OTHER},
}


class FakeCRM:
    _base = f"https://{HOST}/api/v1"

    def __init__(self, data=None):
        self.roles = {n: {"id": n, "name": n, "data": copy.deepcopy(d),
                          "fieldData": {"Contact": {"title": {"edit": "no"}}, "Account": []}}
                      for n, d in (data or START).items()}
        self.saves, self.rebuilds, self.drop = [], 0, None

    async def metadata(self, key):
        assert key == "scopes"
        return {"CSponsorProfile": {"stream": True}, "CMentorProfile": {"stream": True},
                "EmailTemplate": {}}

    async def list(self, entity, *, where, **_):
        return {"list": [{"id": r["id"], "name": r["name"]} for r in self.roles.values()
                         if r["name"] == where[0]["value"]]}

    async def get(self, entity, rid, select=None):
        return copy.deepcopy(self.roles[rid])

    async def update(self, entity, rid, payload):
        self.saves.append(copy.deepcopy(payload))
        self.roles[rid].update(copy.deepcopy(payload))
        if self.drop:
            self.roles[rid]["data"].pop(self.drop, None)

    async def _request(self, method, url, **_):
        assert (method, url) == ("POST", f"{self._base}/Admin/rebuild")
        self.rebuilds += 1
        return SimpleNamespace(status_code=200)


def run(crm, change, *argv):
    lines: list[str] = []
    args = g.parse_args(["--change", change, "--target", HOST, *argv])
    return asyncio.run(g.run(crm, args, out=lines.append)), "\n".join(lines)


WANT = {
    "funder-manager-reads": ("Sponsor Manager Role", {
        "Contact": OTHER, "CSponsorProfile": {**FUNDER, "stream": "all"},
        "CMentorProfile": {"create": "no", "read": "all", "edit": "no", "delete": "no",
                           "stream": "no"}}),
    # EmailTemplate has no stream, so none is written.
    "assignment-templates": ("Client Assignment Role", {
        "Contact": OTHER,
        "EmailTemplate": {"create": "no", "read": "all", "edit": "no", "delete": "no"}}),
}


@pytest.mark.parametrize("change", sorted(WANT))
def test_the_change_its_repeat_and_its_printed_undo(change):
    role, want = WANT[change]
    crm = FakeCRM()
    code, text = run(crm, change)
    assert code == 0 and "WOULD set" in text and not crm.saves and not crm.rebuilds

    code, text = run(crm, change, "--apply")
    assert code == 0 and crm.roles[role]["data"] == want and crm.rebuilds == 1
    assert crm.roles[role]["fieldData"]["Contact"] == {"title": {"edit": "no"}}
    untouched = [n for n in START if n != role]
    assert all(crm.roles[n]["data"] == START[n] for n in untouched)

    assert "Nothing to do" in run(crm, change, "--apply")[1] and len(crm.saves) == 1

    printed = shlex.split(next(li for li in text.splitlines() if li.startswith("To undo:"))[8:])
    assert g.parse_args(printed).apply
    code, _ = run(crm, change, "--apply", "--undo", printed[printed.index("--undo") + 1])
    assert code == 0 and crm.roles[role]["data"] == START[role]


def test_a_higher_level_is_never_lowered():
    held = {"EmailTemplate": {"create": "yes", "read": "all", "edit": "all", "delete": "own"}}
    crm = FakeCRM({"Client Assignment Role": held})
    assert "Nothing to do" in run(crm, "assignment-templates", "--apply")[1] and not crm.saves


def test_a_partly_held_entry_keeps_its_other_actions():
    held = {"EmailTemplate": {"create": "yes", "read": "team", "edit": "team"}}
    crm = FakeCRM({"Client Assignment Role": held})
    run(crm, "assignment-templates", "--apply")
    assert crm.roles["Client Assignment Role"]["data"]["EmailTemplate"] == {
        "create": "yes", "read": "all", "edit": "team"}


def test_a_read_back_that_disagrees_fails():
    crm = FakeCRM()
    crm.drop = "Contact"
    code, text = run(crm, "assignment-templates", "--apply")
    assert code == 1 and "READ-BACK DISAGREES" in text and "Contact" in text


def test_refusals_write_nothing():
    crm = FakeCRM({"Sponsor Manager Role": {"CMentorProfile": True}})
    for change, argv in (("funder-manager-reads", ()), ("assignment-templates", ()),
                         ("funder-manager-reads", ("--undo", "x")),
                         ("funder-manager-reads", ("--undo", '{"Contact":null}'))):
        with pytest.raises(g.Refused) as exc:
            run(crm, change, "--apply", *argv)
        assert exc.value.code == 2
    assert not crm.saves


def test_another_crm_is_refused_before_signing_in(monkeypatch, capsys):
    async def connect(_env):
        raise AssertionError("signed in")

    monkeypatch.setattr(g, "connect", connect)
    monkeypatch.setattr(g, "load_env", lambda: {"ESPO_ADMIN_BASE": "https://crm.other.org",
                                                "ESPO_ADMIN_USER": "x", "ESPO_ADMIN_PASS": "x"})
    argv = ["--change", "assignment-templates", "--target", HOST, "--apply"]
    assert asyncio.run(g.main(argv)) == 2
    assert "crm.other.org, not crm.example.org" in capsys.readouterr().err


def test_the_target_and_the_change_must_be_named():
    for argv in ([], ["--change", "assignment-templates"], ["--target", HOST]):
        with pytest.raises(SystemExit):
            g.parse_args(argv)


def test_the_action_log_accepts_an_information_request():
    assert "CInformationRequest" in actionlog.ADD
