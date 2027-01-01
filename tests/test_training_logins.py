"""``training_logins.py`` tops up a training sign-in's teams (topic 142, repair R6).

Proven against a fake CRM, never a live one:

* a listed sign-in that exists gains the listed teams it lacks, and nothing
  else: no team is removed, and only ``teamsIds`` is written;
* the dry run names each addition on its own line and writes nothing;
* a sign-in that is not in the script's list is never read for change;
* a second apply does nothing, and the dry run then says nothing is left;
* creating a missing sign-in is as it was;
* Cleveland's and Boston's CRMs are refused before any sign-in.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSOCIATION = "https://crm.businessmentorsassociation.org"
CLEVELAND = "https://crm.clevelandbusinessmentors.org"
BOSTON = "https://crm.bbmentors.org"

TEAM_NAMES = ("Mentor Team", "Client Administration Team", "Partner Management Team",
              "Sponsor Management Team", "Mentor Administration Team",
              "Marketing Admin Team", "Analytics Admin Team",
              "Partner Manager Team", "Sponsor Manager Team")


def _load():
    sys.path.insert(0, str(ROOT / "scripts" / "sandbox"))
    path = ROOT / "scripts" / "sandbox" / "training_logins.py"
    spec = importlib.util.spec_from_file_location("training_logins", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["training_logins"] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


class FakeCrm:
    """Teams and sign-ins. The list leaves ``teamsIds`` out, as a real list
    may; the record read holds them."""

    def __init__(self) -> None:
        self.teams = {name: f"team-{i}" for i, name in enumerate(TEAM_NAMES)}
        self.users: dict[str, dict] = {}
        self.writes: list[tuple] = []
        self.gets: list[str] = []

    def user(self, user_name: str, *teams: str, **extra) -> dict:
        row = {"id": f"user-{len(self.users)}", "userName": user_name, "type": "regular",
               "isActive": True, "teamsIds": [self.teams[t] for t in teams],
               "password": "kept", "firstName": "Kept", "rolesIds": ["role-kept"], **extra}
        self.users[row["id"]] = row
        return row

    async def list(self, entity, select="", max_size=200, **_):
        if entity == "Team":
            return {"list": [{"id": i, "name": n} for n, i in self.teams.items()]}
        assert entity == "User"
        return {"list": [{k: v for k, v in u.items() if k in ("id", "userName", "type", "isActive")}
                         for u in self.users.values()]}

    async def get(self, entity, record_id, select=None):
        assert entity == "User"
        self.gets.append(record_id)
        return dict(self.users[record_id])

    async def update(self, entity, record_id, payload):
        self.writes.append(("update", entity, record_id, dict(payload)))
        self.users[record_id].update(payload)
        return {}

    async def create(self, entity, payload):
        self.writes.append(("create", entity, dict(payload)))
        row = {"id": f"user-{len(self.users)}", **payload}
        self.users[row["id"]] = row
        return row


def association(module) -> FakeCrm:
    """Every listed sign-in, as the restore of the 12-08-26 baseline leaves
    them: Mark Marketing without Analytics Admin Team. Joe Mentor holds a team
    the script does not list (Partner Manager Team), and two sign-ins outside
    the list exist."""
    crm = FakeCrm()
    target = module.targets.TARGETS[1]
    for local, _first, _last, teams in module.LOGINS:
        if local == "mark.marketing":
            teams = ("Marketing Admin Team",)
        if local == "joe.mentor":
            teams = (*teams, "Partner Manager Team")
        crm.user(target.login(local), *teams)
    crm.user("doug.own@bma.test", "Mentor Team")
    crm.user("crm.config", type="admin")
    return crm


async def run(module, crm: FakeCrm, monkeypatch, *flags: str, base: str = ASSOCIATION) -> int:
    monkeypatch.setattr(module.targets, "load_env_file",
                        lambda path: {"ESPO_ADMIN_BASE": base, "ESPO_ADMIN_USER": "u",
                                      "ESPO_ADMIN_PASS": "p"})

    async def connect(env):
        return crm, {"type": "admin"}

    monkeypatch.setattr(module, "connect", connect)
    monkeypatch.setattr(sys, "argv", ["training_logins.py", "--env-file", "x.env", *flags])
    return await module.main()


def test_mark_marketing_is_listed_with_analytics_admin_team():
    module = _load()
    teams = dict((local, ts) for local, _f, _l, ts in module.LOGINS)
    assert teams["mark.marketing"] == ("Marketing Admin Team", "Analytics Admin Team")


async def test_the_dry_run_names_each_addition_and_writes_nothing(monkeypatch, capsys):
    module = _load()
    crm = association(module)
    assert await run(module, crm, monkeypatch) == 0
    out = capsys.readouterr().out
    assert crm.writes == []
    assert [line.strip() for line in out.splitlines() if "would add" in line] == [
        "would add mark.marketing@bma.test to Analytics Admin Team"]
    assert "Nothing left" not in out


async def test_an_apply_adds_the_missing_team_and_removes_nothing(monkeypatch, capsys):
    module = _load()
    crm = association(module)
    mark = next(u for u in crm.users.values() if u["userName"] == "mark.marketing@bma.test")
    before = {k: v for k, v in mark.items() if k != "teamsIds"}

    assert await run(module, crm, monkeypatch, "--apply") == 0
    out = capsys.readouterr().out
    assert "add mark.marketing@bma.test to Analytics Admin Team" in out
    assert crm.writes == [("update", "User", mark["id"], {
        "teamsIds": [crm.teams["Marketing Admin Team"], crm.teams["Analytics Admin Team"]]})]
    # Only teamsIds is written: password, name and roles are as they were.
    assert {k: v for k, v in mark.items() if k != "teamsIds"} == before
    # Joe Mentor's unlisted team is kept: the script never removes one.
    joe = next(u for u in crm.users.values() if u["userName"] == "joe.mentor@bma.test")
    assert crm.teams["Partner Manager Team"] in joe["teamsIds"]


async def test_every_write_only_adds(monkeypatch):
    """Whatever the starting teams, each written list holds every team the
    sign-in held before."""
    module = _load()
    crm = association(module)
    for u in crm.users.values():
        if u["userName"].endswith("@bma.test") and u["userName"] != "doug.own@bma.test":
            u["teamsIds"] = [crm.teams["Sponsor Manager Team"]]
    before = {i: list(u["teamsIds"]) for i, u in crm.users.items()}
    assert await run(module, crm, monkeypatch, "--apply") == 0
    assert crm.writes, "every listed sign-in lacked its teams"
    for _kind, _entity, record_id, payload in crm.writes:
        assert set(payload) == {"teamsIds"}
        assert set(before[record_id]) <= set(payload["teamsIds"])


async def test_a_sign_in_outside_the_list_is_never_read_for_change(monkeypatch):
    module = _load()
    crm = association(module)
    outside = {u["id"] for u in crm.users.values()
               if u["userName"] in ("doug.own@bma.test", "crm.config")}
    assert await run(module, crm, monkeypatch, "--apply") == 0
    assert not outside & set(crm.gets)
    assert not outside & {w[2] for w in crm.writes if w[0] == "update"}


async def test_a_second_apply_does_nothing_and_the_dry_run_says_nothing_is_left(monkeypatch, capsys):
    module = _load()
    crm = association(module)
    assert await run(module, crm, monkeypatch, "--apply") == 0
    crm.writes.clear()
    capsys.readouterr()

    assert await run(module, crm, monkeypatch, "--apply") == 0
    assert crm.writes == []
    assert await run(module, crm, monkeypatch) == 0
    out = capsys.readouterr().out
    assert "would" not in out
    assert "Nothing left: every listed sign-in exists and holds every listed team." in out


async def test_a_sign_in_whose_teams_cannot_be_read_is_left_alone(monkeypatch, capsys):
    """Writing a guessed list could remove a team, so nothing is written."""
    module = _load()
    crm = association(module)
    mark = next(u for u in crm.users.values() if u["userName"] == "mark.marketing@bma.test")
    del mark["teamsIds"]
    assert await run(module, crm, monkeypatch, "--apply") == 1
    assert crm.writes == []
    assert "mark.marketing@bma.test: its teams could not be read — left alone" in capsys.readouterr().out


async def test_a_missing_sign_in_is_created_as_before(monkeypatch, capsys):
    module = _load()
    crm = association(module)
    kitty = next(i for i, u in crm.users.items() if u["userName"] == "kitty.cat@bma.test")
    del crm.users[kitty]
    assert await run(module, crm, monkeypatch, "--apply") == 0
    creates = [w for w in crm.writes if w[0] == "create"]
    assert creates == [("create", "User", {
        "userName": "kitty.cat@bma.test", "type": "regular", "isActive": True,
        "firstName": "Kitty", "lastName": "Cat", "emailAddress": "kitty.cat@bma.test",
        "teamsIds": [crm.teams["Client Administration Team"], crm.teams["Mentor Team"]],
        "defaultTeamId": crm.teams["Client Administration Team"]})]


@pytest.mark.parametrize("base", [CLEVELAND, BOSTON])
async def test_a_crm_that_is_not_a_training_system_is_refused_before_any_sign_in(
        base, monkeypatch, capsys):
    module = _load()
    monkeypatch.setattr(module.targets, "load_env_file",
                        lambda path: {"ESPO_ADMIN_BASE": base, "ESPO_ADMIN_USER": "u",
                                      "ESPO_ADMIN_PASS": "p"})

    async def no_sign_in(env):
        raise AssertionError("signed in to a refused CRM")

    monkeypatch.setattr(module, "connect", no_sign_in)
    monkeypatch.setattr(sys, "argv", ["training_logins.py", "--env-file", "x.env", "--apply"])
    assert await module.main() == 2
    assert capsys.readouterr().out.startswith("REFUSING")


async def test_only_asks_for_the_one_password(monkeypatch, capsys):
    """Topic 177: Tom Gold's password is set without walking all seventeen."""
    module = _load()
    crm = association(module)
    asked: list[str] = []
    monkeypatch.setattr(module.getpass, "getpass",
                        lambda prompt: asked.append(prompt) or "a-made-up-password")
    assert await run(module, crm, monkeypatch, "--set-passwords", "--only", "tom.gold") == 0
    tom = next(u for u in crm.users.values() if u["userName"] == "tom.gold@bma.test")
    assert [w[2] for w in crm.writes] == [tom["id"]]
    assert len(asked) == 2 and "tom.gold@bma.test" in asked[0]
    assert "a-made-up-password" not in capsys.readouterr().out


async def test_only_refuses_a_name_outside_the_list(monkeypatch, capsys):
    module = _load()
    assert await run(module, association(module), monkeypatch, "--only", "doug.own") == 2
    assert capsys.readouterr().out.startswith("REFUSING")
