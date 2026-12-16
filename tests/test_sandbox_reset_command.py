"""``python -m core.sandbox_reset`` (topic 142, repair R4).

The command empties the applications' record tables, so what is proven here
is that it adds no way round :func:`core.sandbox_reset.guard`: a dry run is
the default, an apply needs a sandbox AND the arming switch, a chapter's
database is never opened, a hold refuses an apply, and the database's address
is never printed.
"""

from __future__ import annotations

import inspect
import io

import pytest

from core import sandbox_reset
from core.config import Settings

CRM_TEST = "https://crm-test.clevelandbusinessmentors.org"
ASSOCIATION = "https://crm.businessmentorsassociation.org"
CLEVELAND = "https://crm.clevelandbusinessmentors.org"
BOSTON = "https://crm.bbmentors.org"
SECRET_URL = "postgresql://appuser:not-a-real-password@db-host.example:25060/appdb?sslmode=require"


class _Result:
    def scalar_one(self):
        return 3


class _Engine:
    """Records every statement; any statement but a count is a change."""

    def __init__(self, fail: Exception | None = None):
        self.seen: list[str] = []
        self.opened = 0
        self.fail = fail

    def begin(self):
        engine = self

        class _Conn:
            async def execute(self, statement):
                if engine.fail:
                    raise engine.fail
                engine.seen.append(str(statement))
                return _Result()

        class _Ctx:
            async def __aenter__(self):
                engine.opened += 1
                return _Conn()

            async def __aexit__(self, *exc):
                return False

        return _Ctx()


async def _run(argv, settings, engine):
    out = io.StringIO()
    code = await sandbox_reset.run_command(argv, settings=settings, engine=engine, out=out)
    return code, out.getvalue()


@pytest.mark.parametrize("url", [CRM_TEST, ASSOCIATION])
async def test_the_default_is_a_dry_run_that_prints_each_table_s_count(url):
    engine = _Engine()
    code, out = await _run([], Settings(espo_base_url=url, database_url=SECRET_URL), engine)
    assert code == 0
    assert all(s.lower().startswith("select count(*) from ") for s in engine.seen)
    assert len(engine.seen) == len(sandbox_reset.RESET_TABLES)
    for table in sandbox_reset.RESET_TABLES:
        assert f"  {table:28} {3:>8}" in out
    assert f"{3 * len(sandbox_reset.RESET_TABLES):>8}  in {len(sandbox_reset.RESET_TABLES)} tables" in out
    assert "DRY RUN: nothing changed." in out


@pytest.mark.parametrize("url", [CRM_TEST, ASSOCIATION])
async def test_apply_without_the_arming_switch_is_refused_and_opens_nothing(url):
    engine = _Engine()
    code, out = await _run(["--apply"], Settings(espo_base_url=url, database_url=SECRET_URL), engine)
    assert code == 2
    assert out.startswith("REFUSED: sandbox_nightly_reset is off for this deployment")
    assert engine.opened == 0 and engine.seen == []


async def test_apply_on_an_armed_sandbox_empties_the_reset_tables_only():
    engine = _Engine()
    settings = Settings(espo_base_url=ASSOCIATION, sandbox_nightly_reset=True, database_url=SECRET_URL)
    code, out = await _run(["--apply"], settings, engine)
    assert code == 0 and "CLEARED" in out
    truncates = [s for s in engine.seen if s.lower().startswith("truncate")]
    assert len(truncates) == 1
    for table in sandbox_reset.KEEP_TABLES:
        assert f'"{table}"' not in truncates[0]


@pytest.mark.parametrize("url", [CLEVELAND, BOSTON, ""])
@pytest.mark.parametrize("argv", [[], ["--apply"]])
@pytest.mark.parametrize("armed", [False, True])
async def test_a_chapter_s_database_is_never_opened(url, argv, armed):
    engine = _Engine()
    settings = Settings(espo_base_url=url, sandbox_nightly_reset=armed, env_label="test",
                        database_url=SECRET_URL)
    code, out = await _run(argv, settings, engine)
    assert code == 2 and out.startswith("REFUSED")
    assert engine.opened == 0 and engine.seen == []


async def test_a_hold_refuses_an_apply_and_only_notes_a_dry_run():
    held = Settings(espo_base_url=ASSOCIATION, sandbox_nightly_reset=True,
                    sandbox_reset_hold_through="2999-01-01", database_url=SECRET_URL)
    engine = _Engine()
    code, out = await _run(["--apply"], held, engine)
    assert code == 2 and "Hold the nightly reset through" in out
    assert engine.opened == 0

    engine = _Engine()
    code, out = await _run([], held, engine)
    assert code == 0 and out.startswith("Note: 'Hold the nightly reset through' is 2999-01-01")
    assert not any("truncate" in s.lower() for s in engine.seen)


@pytest.mark.parametrize("argv", [[], ["--apply"]])
async def test_the_database_s_address_is_never_printed(argv):
    settings = Settings(espo_base_url=ASSOCIATION, sandbox_nightly_reset=True, database_url=SECRET_URL)
    code, out = await _run(argv, settings, _Engine())
    assert "db-host.example" not in out and "not-a-real-password" not in out and "appuser" not in out

    failing = _Engine(fail=RuntimeError(f"could not connect to {SECRET_URL}"))
    code, out = await _run(argv, settings, failing)
    assert code == 1
    assert out.startswith("FAILED: RuntimeError.")
    assert "db-host.example" not in out and "not-a-real-password" not in out and "appuser" not in out


def test_the_command_decides_nothing_itself():
    """It calls the reset's own function and never the guard's parts."""
    source = inspect.getsource(sandbox_reset.run_command)
    assert source.count("reset_app_tables(engine, settings, apply=args.apply)") == 1
    assert "sandbox_nightly_reset" not in source, "the arming switch is the guard's alone"
    assert "truncate" not in source.lower()
    guard = inspect.getsource(sandbox_reset.guard)
    assert "if apply and not settings.sandbox_nightly_reset" in guard
