"""``scripts/sandbox/purge_crm_records.py`` (topic 142, repair R2).

The script deletes every record of a type, so three things are proven here
against a fake CRM:

* **On crm-test it does exactly what it did before the repair.** The requests
  it issues, the connection it opens, what it prints and its exit code are
  compared with ``tests/fixtures/purge_crm_records_crm_test_before_142.json``,
  recorded from the script as it stood at commit ``a653cf94`` (before the
  repair) with this same fake. Do not regenerate that file from the current
  script: it is the "before".
* **On the Business Mentors Association's CRM it deletes intake receipts and
  nothing else**, and never runs without ``--only``.
* **A chapter's production CRM is refused** before any request.
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib.util
import io
import json
import pathlib
import sys
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "tests" / "fixtures" / "purge_crm_records_crm_test_before_142.json"

CRM_TEST = "https://crm-test.clevelandbusinessmentors.org"
ASSOCIATION = "https://crm.businessmentorsassociation.org"
CLEVELAND = "https://crm.clevelandbusinessmentors.org"
BOSTON = "https://crm.bbmentors.org"

#: The command lines recorded in the fixture, as typed after the script's name.
SCENARIOS: tuple[tuple[str, ...], ...] = (
    (),
    ("--apply",),
    ("--apply", "--only", "CIntakeSubmission"),
    ("--mentors", "--events"),
    ("--only", "Bogus"),
    ("--apply", "--mentors"),
)


def _load():
    path = ROOT / "scripts" / "sandbox" / "purge_crm_records.py"
    spec = importlib.util.spec_from_file_location("purge_crm_records", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["purge_crm_records"] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def drive(module, argv, base=CRM_TEST, monkeypatch=None) -> dict:
    """Run the script's ``main`` against a fake CRM. Returns its exit code,
    every request in order (the connection it opened first) and what it
    printed. The fake: one record type that cannot be listed, one record that
    cannot be deleted beside one that can, and a type whose only record
    cannot be deleted."""
    espo_error = module.EspoError
    log: list[list] = []

    class Fake:
        def __init__(self, *args):
            log.append(["client", *args])
            self.rows = {"CIntakeSubmission": ["s1", "s2", "s3"], "Contact": ["c1", "c2"],
                         "Account": ["a1"], "CMentorProfile": ["m1"]}

        async def list(self, entity, **kw):
            log.append(["list", entity, [list(i) for i in sorted(kw.items())]])
            if entity == "CSession":
                raise espo_error("list CSession failed: 403")
            ids = self.rows.get(entity, [])
            return {"total": len(ids), "list": [{"id": i} for i in ids[:kw.get("max_size", 50)]]}

        async def delete(self, entity, rid):
            log.append(["delete", entity, rid])
            if rid in ("c1", "a1"):
                raise espo_error(f"delete {entity}/{rid} failed: 403")
            self.rows[entity].remove(rid)

    patch = monkeypatch or pytest.MonkeyPatch()
    try:
        patch.setattr(module, "EspoClient", Fake)
        patch.setattr(module, "get_settings", lambda: SimpleNamespace(
            espo_base_url=base, espo_api_key="KEY", request_timeout_seconds=17))
        patch.setattr(sys, "argv", ["purge_crm_records.py", *argv])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = asyncio.run(module.main())
    finally:
        if monkeypatch is None:
            patch.undo()
    return {"code": code, "requests": log, "out": out.getvalue()}


def _with_env_file(module, monkeypatch, base):
    """``--env-file`` answers with ``base`` and a key, reading no file."""
    monkeypatch.setattr(module.sandbox_targets, "api_connection",
                        lambda path: (base, "FILE-KEY", 30))


# --- crm-test: exactly as before ---------------------------------------------


def test_the_fixture_covers_every_scenario():
    golden = json.loads(GOLDEN.read_text())
    assert set(golden) == {" ".join(s) for s in SCENARIOS}
    # The "before" really did delete on crm-test: the comparison is not empty.
    assert any(r[0] == "delete" for r in golden["--apply"]["requests"])


@pytest.mark.parametrize("argv", SCENARIOS, ids=lambda a: " ".join(a) or "(no option)")
def test_on_crm_test_the_requests_and_output_are_what_they_were(argv):
    before = json.loads(GOLDEN.read_text())[" ".join(argv)]
    now = drive(_load(), list(argv))
    assert now["requests"] == before["requests"]
    assert now["out"] == before["out"]
    assert now["code"] == before["code"]


# --- the Association: intake receipts only, never without --only --------------


def test_the_association_is_refused_without_only(monkeypatch):
    module = _load()
    _with_env_file(module, monkeypatch, ASSOCIATION)
    for argv in (["--env-file", "x"], ["--env-file", "x", "--apply"],
                 ["--env-file", "x", "--apply", "--mentors", "--events"]):
        result = drive(module, argv, monkeypatch=monkeypatch)
        assert result["code"] == 2
        assert result["requests"] == [], "no connection, no request"
        assert "REFUSING" in result["out"] and "only with --only" in result["out"]


@pytest.mark.parametrize("only", [["Contact"], ["CIntakeSubmission", "Contact"], ["CMentorProfile"],
                                  ["Account"], ["CEngagement"], ["CEvent"]])
def test_the_association_is_refused_for_any_record_type_but_receipts(monkeypatch, only):
    module = _load()
    _with_env_file(module, monkeypatch, ASSOCIATION)
    argv = ["--env-file", "x", "--apply"] + [x for e in only for x in ("--only", e)]
    result = drive(module, argv, monkeypatch=monkeypatch)
    assert result["code"] == 2 and result["requests"] == []
    assert "REFUSING" in result["out"]


def test_the_association_is_refused_with_only_and_a_wider_flag(monkeypatch):
    module = _load()
    _with_env_file(module, monkeypatch, ASSOCIATION)
    for flag in ("--mentors", "--events"):
        result = drive(module, ["--env-file", "x", "--only", "CIntakeSubmission", flag],
                       monkeypatch=monkeypatch)
        assert result["code"] == 2 and result["requests"] == []


def test_the_association_s_dry_run_counts_receipts_and_deletes_nothing(monkeypatch):
    module = _load()
    _with_env_file(module, monkeypatch, ASSOCIATION)
    result = drive(module, ["--env-file", "x", "--only", "CIntakeSubmission"],
                   monkeypatch=monkeypatch)
    assert result["code"] == 0
    assert result["requests"] == [
        ["client", ASSOCIATION, "FILE-KEY", 30],
        ["list", "CIntakeSubmission", [["max_size", 1], ["select", "id"]]],
    ]
    assert "DRY RUN" in result["out"] and "CIntakeSubmission      3" in result["out"]
    assert "104.131.45.208" not in result["out"], "crm-test's server is not named here"


def test_the_association_s_apply_deletes_receipts_and_nothing_else(monkeypatch):
    module = _load()
    _with_env_file(module, monkeypatch, ASSOCIATION)
    result = drive(module, ["--env-file", "x", "--only", "CIntakeSubmission", "--apply"],
                   monkeypatch=monkeypatch)
    assert result["code"] == 0
    assert {r[1] for r in result["requests"] if r[0] in ("list", "delete")} == {"CIntakeSubmission"}
    assert [r[2] for r in result["requests"] if r[0] == "delete"] == ["s1", "s2", "s3"]
    assert "3 record(s) found, 3 deleted." in result["out"]
    assert "104.131.45.208" not in result["out"]


def test_only_receipts_are_allowed_off_crm_test():
    assert _load().ONLY_ALLOWED_OFF_CRM_TEST == frozenset({"CIntakeSubmission"})


# --- a chapter's production CRM ----------------------------------------------


@pytest.mark.parametrize("base", [CLEVELAND, BOSTON, "https://crm.businessmentorsassociation.org.evil.example", ""])
@pytest.mark.parametrize("argv", [[], ["--apply"], ["--apply", "--only", "CIntakeSubmission"]])
def test_a_production_crm_is_refused_from_the_settings(base, argv):
    result = drive(_load(), argv, base=base)
    assert result["code"] == 2
    assert result["requests"] == [], "no connection, no request"
    assert result["out"].startswith("REFUSING")


@pytest.mark.parametrize("base", [CLEVELAND, BOSTON])
def test_a_production_crm_is_refused_from_a_credential_file(monkeypatch, base):
    module = _load()
    _with_env_file(module, monkeypatch, base)
    result = drive(module, ["--env-file", "x", "--apply", "--only", "CIntakeSubmission"],
                   monkeypatch=monkeypatch)
    assert result["code"] == 2 and result["requests"] == []
    assert result["out"].startswith("REFUSING")
