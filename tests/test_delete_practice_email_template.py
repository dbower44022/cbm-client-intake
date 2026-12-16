"""The script that deletes the email template "XX Practice" (topic 142, repair R1).

It deletes a record on a chapter's CRM, so what is proven here against a fake
CRM is what stops it deleting the wrong thing: which CRMs it refuses, that a
dry run writes nothing, that only the one record of that exact name goes, and
that a second run finds nothing to do.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "sandbox"))
sys.path.insert(0, str(ROOT / "scripts"))


def _load():
    path = ROOT / "scripts" / "sandbox" / "delete_practice_email_template.py"
    spec = importlib.util.spec_from_file_location("delete_practice_email_template", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["delete_practice_email_template"] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


class FakeCrm:
    def __init__(self, names: list[str]) -> None:
        self.rows = [{"id": f"t{i}", "name": n, "createdAt": "2026-12-09 06:27:00",
                      "createdByName": "Somebody"} for i, n in enumerate(names)]
        self.calls: list[tuple] = []

    async def list(self, entity, *, where=None, select=None, max_size=50, **_):
        self.calls.append(("list", entity, where))
        value = where[0]["value"]
        # As a CRM database may: the comparison ignores case.
        return {"list": [dict(r) for r in self.rows if r["name"].lower() == value.lower()]}

    async def delete(self, entity, record_id):
        self.calls.append(("delete", entity, record_id))
        self.rows = [r for r in self.rows if r["id"] != record_id]


@pytest.mark.parametrize("url", [
    "https://crm.clevelandbusinessmentors.org",          # Cleveland's production
    "https://crm.bbmentors.org",                         # Boston's production
    "https://crm-test.example.org",                      # holds "crm-test", not a training system
    "https://crm.businessmentorsassociation.org.evil.example",
    "",
])
def test_every_crm_but_a_training_system_is_refused(url):
    assert _load().refusal(url).startswith("REFUSING")


@pytest.mark.parametrize("url", [
    "https://crm.businessmentorsassociation.org",
    "https://crm-test.clevelandbusinessmentors.org",
])
def test_the_two_training_systems_are_accepted(url):
    assert _load().refusal(url) is None


@pytest.mark.parametrize("url", ["https://crm.clevelandbusinessmentors.org",
                                 "https://crm.bbmentors.org"])
async def test_a_production_crm_is_refused_before_any_sign_in(url, monkeypatch, capsys):
    script = _load()
    import espo_admin

    async def no_sign_in(_env):
        raise AssertionError("a sign-in was attempted on a refused CRM")

    monkeypatch.setattr(espo_admin, "connect", no_sign_in)
    monkeypatch.setattr(script.targets, "load_env_file",
                        lambda _path: {"ESPO_ADMIN_BASE": url, "ESPO_ADMIN_USER": "x",
                                       "ESPO_ADMIN_PASS": "y"})
    assert await script.main(["--apply"]) == 2
    assert "REFUSING" in capsys.readouterr().out


async def test_a_dry_run_names_the_record_and_deletes_nothing(capsys):
    script = _load()
    crm = FakeCrm(["EventCancelled", "XX Practice", "Welcome"])
    assert await script.run(crm, apply=False) == 0
    out = capsys.readouterr().out
    assert 'found: "XX Practice", id t1, made 2026-12-09 06:27:00 UTC' in out
    assert "DRY RUN: would delete" in out
    assert not [c for c in crm.calls if c[0] == "delete"]
    assert len(crm.rows) == 3


async def test_apply_deletes_that_one_record_and_a_second_run_does_nothing(capsys):
    script = _load()
    crm = FakeCrm(["EventCancelled", "XX Practice", "Welcome"])
    assert await script.run(crm, apply=True) == 0
    assert [c for c in crm.calls if c[0] == "delete"] == [("delete", "EmailTemplate", "t1")]
    assert [r["name"] for r in crm.rows] == ["EventCancelled", "Welcome"]

    crm.calls.clear()
    assert await script.run(crm, apply=True) == 0
    assert not [c for c in crm.calls if c[0] == "delete"]
    assert "Nothing to do" in capsys.readouterr().out


async def test_a_name_that_differs_only_in_case_is_left_alone():
    script = _load()
    crm = FakeCrm(["xx practice", "XX Practice 2"])
    assert await script.run(crm, apply=True) == 0
    assert not [c for c in crm.calls if c[0] == "delete"]
    assert len(crm.rows) == 2


async def test_two_templates_of_that_name_are_refused(capsys):
    script = _load()
    crm = FakeCrm(["XX Practice", "XX Practice"])
    assert await script.run(crm, apply=True) == 1
    assert not [c for c in crm.calls if c[0] == "delete"]
    assert "REFUSING: 2 email templates" in capsys.readouterr().out


def test_the_name_is_fixed_and_no_option_changes_it():
    script = _load()
    assert script.TEMPLATE_NAME == "XX Practice"
    source = (ROOT / "scripts" / "sandbox" / "delete_practice_email_template.py").read_text()
    assert source.count("add_argument(") == 1      # --apply; --env-file comes from targets
    assert source.count(".delete(") == 1
