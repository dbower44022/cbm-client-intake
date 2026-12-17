"""``enrich_training_data.py`` writes the presenters as the administrator (topic 142, repair R7).

The applications' role may not create an event presenter, so the script makes
the presenters, and sets the three biography ticks, with the administrator
sign-in that ``scripts/run_with_admin.py`` places in the environment. Every
other write stays under the applications' key. Proven against a fake CRM:

* with the administrator, an apply writes what the recording of
  ``tests/fixtures/enrich_training_data_apply_before_142.json`` holds, with
  one named change: each biographies tick is its own update, by the
  administrator, after the topics update (the recording made them one update);
* the administrator issues the presenter writes and the ticks, and nothing
  else; the applications' key issues none of them;
* without the administrator, the dry run says so in words and lists the
  presenters as work still to do; an apply skips them with the same words,
  writes everything else exactly as recorded, and exits 3;
* on a complete system the dry run still reads ``0 change(s).`` (repair R8);
* the administrator sign-in must be for the same CRM, and Cleveland's and
  Boston's CRMs are refused before any sign-in; no credential is printed.

The recording is not regenerated: it is the "before".
"""

from __future__ import annotations

import json
import re
import sys

import pytest

from tests.test_sandbox_dry_runs import (
    BOSTON, CLEVELAND, FIXTURES, FakeCrm, _load, run_enrich, seeded,
)

ASSOCIATION = "https://crm.businessmentorsassociation.org"
ADMIN_VARS = ("ESPO_ADMIN_BASE", "ESPO_ADMIN_USER", "ESPO_ADMIN_PASS",
              "ADMIN_BASE", "ADMIN_USER", "ADMIN_PASS")


class AdminView:
    """The administrator's client on the same fake CRM: the same records,
    with its own list of the writes it issued."""

    def __init__(self, crm: FakeCrm) -> None:
        self.crm = crm
        self.writes: list = []

    def __getattr__(self, name):
        return getattr(self.crm, name)

    async def _write(self, method, *args, **kwargs):
        result = await getattr(self.crm, method)(*args, **kwargs)
        self.writes.append(json.loads(json.dumps(self.crm.writes[-1])))
        return result

    async def create(self, *args, **kwargs):
        return await self._write("create", *args, **kwargs)

    async def update(self, *args, **kwargs):
        return await self._write("update", *args, **kwargs)

    async def relate(self, *args, **kwargs):
        return await self._write("relate", *args, **kwargs)

    async def upload_attachment(self, **kwargs):
        return await self._write("upload_attachment", **kwargs)


def recording() -> dict:
    return json.loads((FIXTURES / "enrich_training_data_apply_before_142.json").read_text())


def split_bios_tick(writes: list) -> list:
    """The recording, with each update that carried the biographies tick and
    the topics split into the topics update and then the tick's own update."""
    out = []
    for w in writes:
        if w[0] == "update" and w[1] == "CEvent" and "showPresenterBios" in w[3]:
            rest = {k: v for k, v in w[3].items() if k != "showPresenterBios"}
            if rest:
                out.append([*w[:3], rest])
            out.append([*w[:3], {"showPresenterBios": w[3]["showPresenterBios"]}])
        else:
            out.append(w)
    return out


def is_presenter_work(w: list) -> bool:
    return ((w[0] == "create" and w[1] == "CEventPresenter")
            or (w[0] == "create" and w[1] == "Contact" and "Presenter" in (w[2].get("cContactType") or []))
            or (w[0] == "update" and w[1] == "CEvent" and "showPresenterBios" in w[3]))


def without_presenter_work(writes: list) -> list:
    """The recording as an apply without the administrator writes it."""
    out = []
    for w in writes:
        if w[0] == "update" and w[1] == "CEvent" and "showPresenterBios" in w[3]:
            rest = {k: v for k, v in w[3].items() if k != "showPresenterBios"}
            if rest:
                out.append([*w[:3], rest])
        elif not is_presenter_work(w):
            out.append(w)
    return out


def renumbered(writes: list) -> str:
    """Record ids renamed in order of first appearance, so two runs that made
    a different number of records before a write can be compared."""
    text = json.dumps(writes, ensure_ascii=False)
    names: dict[str, str] = {}
    return re.sub(r"\b[a-z]+-\d+\b", lambda m: names.setdefault(m.group(0), f"id#{len(names)}"), text)


# --- with the administrator --------------------------------------------------


async def test_an_apply_writes_the_recording_with_the_tick_as_its_own_update():
    enrich = _load("enrich_training_data")
    crm = seeded()
    await run_enrich(enrich, crm, apply=True)
    first = json.loads(json.dumps(crm.writes))
    crm.writes.clear()
    await run_enrich(enrich, crm, apply=True)
    before = recording()
    assert first == split_bios_tick(before["incomplete"])
    assert json.loads(json.dumps(crm.writes)) == before["complete"]


async def test_the_administrator_writes_the_presenters_and_ticks_and_nothing_else():
    enrich = _load("enrich_training_data")
    crm = seeded()
    admin = AdminView(crm)
    await run_enrich(enrich, crm, apply=True, admin=admin)
    every = json.loads(json.dumps(crm.writes))
    by_key = [w for w in every if w not in admin.writes]

    assert admin.writes and all(is_presenter_work(w) for w in admin.writes)
    assert sum(w[1] == "CEventPresenter" for w in admin.writes) == 4
    assert sum(w[0] == "update" for w in admin.writes) == 3       # the three ticks
    assert sum(w[1] == "Contact" for w in admin.writes) == 1      # the guest presenter
    assert not any(is_presenter_work(w) for w in by_key)
    assert len(every) == len(admin.writes) + len(by_key)


# --- without the administrator -----------------------------------------------


async def test_the_dry_run_says_the_presenters_need_the_administrator(capsys):
    """The Association's state: everything there but the presenters and ticks."""
    enrich = _load("enrich_training_data")
    crm = seeded()
    await run_enrich(enrich, crm, apply=True, admin=None)
    crm.writes.clear()
    capsys.readouterr()
    e = await run_enrich(enrich, crm, apply=False, admin=None)
    out = capsys.readouterr().out
    assert crm.writes == []
    assert out.count(enrich.NEEDS_ADMIN) == 1
    assert "run this script through scripts/run_with_admin.py" in out
    assert sum(line.startswith("add presenter ") for line in e.did) == 4
    assert sum(line.startswith("set showPresenterBios on ") for line in e.did) == 3
    assert len(e.did) == 7, e.did
    assert e.skipped == []


async def test_an_apply_skips_the_presenters_and_writes_everything_else_as_recorded(capsys):
    enrich = _load("enrich_training_data")
    crm = seeded()
    e = await run_enrich(enrich, crm, apply=True, admin=None)
    out = capsys.readouterr().out
    writes = json.loads(json.dumps(crm.writes))
    assert not any(is_presenter_work(w) for w in writes)
    assert renumbered(writes) == renumbered(without_presenter_work(recording()["incomplete"]))
    assert len(e.skipped) == 7
    assert out.count(enrich.NEEDS_ADMIN) == 1
    assert out.count("  skipped: ") == 7


async def test_main_without_the_administrator_exits_3_with_the_words(monkeypatch, capsys):
    enrich = _load("enrich_training_data")
    crm = seeded()
    for name in ADMIN_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(enrich.sandbox_targets, "api_connection", lambda path: (ASSOCIATION, "KEY", 30))
    monkeypatch.setattr(enrich, "EspoClient", lambda *a, **k: crm)

    async def no_sign_in(env):
        raise AssertionError("no administrator sign-in was given")

    monkeypatch.setattr(enrich, "connect", no_sign_in)
    monkeypatch.setattr(sys, "argv", ["enrich_training_data.py", "--apply"])
    assert await enrich.main() == 3
    out = capsys.readouterr().out
    assert "NOT DONE: 7 piece(s) of presenter work were skipped." in out
    assert "run this script through scripts/run_with_admin.py" in out.split("NOT DONE")[1]
    assert not crm.rows.get("CEventPresenter")


async def test_a_complete_system_reads_nothing_left_without_the_administrator(monkeypatch, capsys):
    enrich = _load("enrich_training_data")
    crm = seeded()
    await run_enrich(enrich, crm, apply=True)
    crm.writes.clear()
    capsys.readouterr()
    e = await run_enrich(enrich, crm, apply=False, admin=None)
    out = capsys.readouterr().out
    assert e.did == [] and crm.writes == []
    assert enrich.NEEDS_ADMIN not in out


# --- which sign-in, and which CRM ---------------------------------------------


def _admin_env(monkeypatch, base: str) -> None:
    monkeypatch.setenv("ESPO_ADMIN_BASE", base)
    monkeypatch.setenv("ESPO_ADMIN_USER", "crm.config")
    monkeypatch.setenv("ESPO_ADMIN_PASS", "s3cret-never-printed")


async def test_main_with_the_administrator_adds_the_presenters(monkeypatch, capsys):
    enrich = _load("enrich_training_data")
    crm = seeded()
    _admin_env(monkeypatch, ASSOCIATION)
    monkeypatch.setattr(enrich.sandbox_targets, "api_connection", lambda path: (ASSOCIATION, "KEY", 30))
    monkeypatch.setattr(enrich, "EspoClient", lambda *a, **k: crm)
    admin = AdminView(crm)
    seen = {}

    async def connect(env):
        seen["user"] = env["ESPO_ADMIN_USER"]
        return admin, {"type": "admin", "userName": "crm.config"}

    monkeypatch.setattr(enrich, "connect", connect)
    monkeypatch.setattr(sys, "argv", ["enrich_training_data.py", "--apply"])
    assert await enrich.main() == 0
    assert seen["user"] == "crm.config"
    assert len(crm.rows["CEventPresenter"]) == 4
    assert all(is_presenter_work(w) for w in admin.writes)
    assert "s3cret" not in capsys.readouterr().out


async def test_an_administrator_sign_in_for_another_crm_is_refused_before_signing_in(monkeypatch, capsys):
    enrich = _load("enrich_training_data")
    _admin_env(monkeypatch, CLEVELAND)
    monkeypatch.setattr(enrich.sandbox_targets, "api_connection", lambda path: (ASSOCIATION, "KEY", 30))

    async def no_sign_in(env):
        raise AssertionError("signed in for another CRM")

    def no_client(*_a, **_k):
        raise AssertionError("a connection was opened")

    monkeypatch.setattr(enrich, "connect", no_sign_in)
    monkeypatch.setattr(enrich, "EspoClient", no_client)
    monkeypatch.setattr(sys, "argv", ["enrich_training_data.py", "--apply"])
    assert await enrich.main() == 2
    out = capsys.readouterr().out
    assert out.startswith("REFUSING: the administrator sign-in in the environment is for")
    assert "s3cret" not in out


async def test_a_sign_in_that_is_not_an_administrator_is_refused(monkeypatch, capsys):
    enrich = _load("enrich_training_data")
    _admin_env(monkeypatch, ASSOCIATION)
    monkeypatch.setattr(enrich.sandbox_targets, "api_connection", lambda path: (ASSOCIATION, "KEY", 30))

    async def connect(env):
        return FakeCrm(), {"type": "regular"}

    def no_client(*_a, **_k):
        raise AssertionError("a connection was opened")

    monkeypatch.setattr(enrich, "connect", connect)
    monkeypatch.setattr(enrich, "EspoClient", no_client)
    monkeypatch.setattr(sys, "argv", ["enrich_training_data.py"])
    assert await enrich.main() == 2
    assert "not an Admin-type account" in capsys.readouterr().out


@pytest.mark.parametrize("base", [CLEVELAND, BOSTON])
async def test_a_production_crm_is_refused_before_any_sign_in(base, monkeypatch, capsys):
    enrich = _load("enrich_training_data")
    _admin_env(monkeypatch, base)
    monkeypatch.setattr(enrich.sandbox_targets, "api_connection", lambda path: (base, "KEY", 30))

    async def no_sign_in(env):
        raise AssertionError("signed in to a refused CRM")

    def no_client(*_a, **_k):
        raise AssertionError("a connection was opened to a refused CRM")

    monkeypatch.setattr(enrich, "connect", no_sign_in)
    monkeypatch.setattr(enrich, "EspoClient", no_client)
    monkeypatch.setattr(sys, "argv", ["enrich_training_data.py", "--apply"])
    assert await enrich.main() == 2
    out = capsys.readouterr().out
    assert out.startswith("REFUSING")
    assert "s3cret" not in out
