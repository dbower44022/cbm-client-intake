"""The read-only connection to the chapter CRM's own database (#141, task 1).

Plan: ``prds/141-list-contact-fields-plan.md``; ``core/crm_db.py``,
``setup/verify.py``, ``scripts/crm_db_reader.py``.

What these hold: the settings and their place on the page; that nothing
connects while a setting is empty; the probe's answers; the time limit every
query carries; that the pool is one per process; that the password never
appears in a message, a ``repr`` or a log line; and the server script's plan
of grants, which never names a table of secrets and is a dry run by default.

No test here connects to a database. The module and the script were run by
hand against a throwaway local MariaDB and EspoCRM (the report of task 1).
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import logging
import subprocess
import sys
from pathlib import Path

import pytest

from core import crm_db
from core.config import Settings, get_settings
from setup import verify

ROOT = Path(__file__).resolve().parent.parent
PASSWORD = "s3cret-Zq9!-never-shown"
KEYS = ("crm_db_host", "crm_db_port", "crm_db_name", "crm_db_user", "crm_db_password",
        "crm_db_query_seconds", "campaign_list_query")


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    for key in KEYS:
        monkeypatch.delenv(key.upper(), raising=False)
    get_settings.cache_clear()
    crm_db._engine = crm_db._engine_for = crm_db._engine_loop = None
    yield
    crm_db._engine = crm_db._engine_for = crm_db._engine_loop = None
    get_settings.cache_clear()


def _conn(**kw) -> crm_db.Connection:
    base = dict(host="10.0.0.5", port=3306, name="espocrm", user="cbm_reader", password=PASSWORD)
    return crm_db.Connection(**{**base, **kw})


class _S:
    crm_db_host = "10.0.0.5"
    crm_db_port = 3306
    crm_db_name = "espocrm"
    crm_db_user = "cbm_reader"
    crm_db_password = PASSWORD
    crm_db_query_seconds = 10


# --- a stand-in for the engine -------------------------------------------

class _Result:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return list(self._rows)

    def mappings(self):
        return self


class FakeEngine:
    """Answers each statement from ``answers`` (a text it contains -> rows, an
    exception to raise, or a number of seconds to hang)."""

    def __init__(self, answers=None, fail_connect=None):
        self.answers = answers or {}
        self.fail_connect = fail_connect
        self.statements: list[tuple[str, dict]] = []
        self.disposed = 0

    def connect(self):
        engine = self

        class _Ctx:
            async def __aenter__(self_inner):
                if engine.fail_connect is not None:
                    raise engine.fail_connect
                return self_inner

            async def __aexit__(self_inner, *exc):
                return False

            async def execute(self_inner, statement, params=None):
                sql = str(statement)
                engine.statements.append((sql, dict(params or {})))
                for needle, answer in engine.answers.items():
                    if needle in sql:
                        if isinstance(answer, BaseException):
                            raise answer
                        if isinstance(answer, (int, float)):
                            await asyncio.sleep(answer)
                            return _Result([])
                        return _Result(answer)
                return _Result([])

        return _Ctx()

    async def dispose(self):
        self.disposed += 1


class DbError(Exception):
    """Shaped as the driver's errors are: (number, message)."""


# --- the settings ----------------------------------------------------------

def test_the_settings_default_to_nothing_connecting():
    s = get_settings()
    assert (s.crm_db_host, s.crm_db_name, s.crm_db_user, s.crm_db_password) == ("", "", "", "")
    assert s.crm_db_port == 3306 and s.crm_db_query_seconds == 10
    assert s.campaign_list_query is False
    assert crm_db.connection(s) is None and not crm_db.configured(s)
    assert len(crm_db.missing(s)) == 4


def test_the_settings_are_registered_placed_and_in_the_fixture():
    from core.settings_areas import PLACEMENT
    from core.settings_registry import BY_KEY, GROUP_CONNECTION, SECRET_KEYS, is_editable, is_secret

    for key in KEYS:
        assert key in Settings.model_fields and key in BY_KEY and is_editable(key), key
        assert BY_KEY[key].component == "both", key     # the worker reads lists too
        assert not BY_KEY[key].restart, key
    assert is_secret("crm_db_password") and "crm_db_password" in SECRET_KEYS
    assert not any(is_secret(k) for k in KEYS if k != "crm_db_password")
    assert BY_KEY["campaign_list_query"].kind == "bool"
    assert PLACEMENT["campaign_list_query"] == ("Marketing Management", "Campaign lists")
    for key in KEYS[:6]:
        assert BY_KEY[key].group == GROUP_CONNECTION
        assert PLACEMENT[key] == ("Platform", "CRM database")
        assert BY_KEY[key].integration == "espocrm"       # the EspoCRM sub-tab
    fixture = json.loads((ROOT / "tests/fixtures/setup_payload_before_integrations.json").read_text())
    rows = {s["key"]: s for g in fixture["groups"] for s in g["settings"]}
    for key in KEYS:
        assert key in rows, key
    assert rows["crm_db_password"]["secret"] is True


def test_the_switch_is_read_only_by_the_list_engine():
    """Task 1 declares CAMPAIGN_LIST_QUERY; the list engine (task 3) reads it."""
    hits = []
    for path in ROOT.rglob("*.py"):
        rel = path.relative_to(ROOT).as_posix()
        # scripts/dev/: the local copies set the switch; no application code.
        if rel.startswith((".venv/", "tests/", "scripts/dev/")) or rel in (
                "core/config.py", "core/settings_registry.py", "core/settings_areas.py"):
            continue
        if "campaign_list_query" in path.read_text(encoding="utf-8", errors="ignore"):
            hits.append(rel)
    assert hits == ["campaigns/audience.py"]


async def test_with_a_setting_empty_nothing_connects(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("an engine was built with no connection set")

    monkeypatch.setattr(crm_db, "make_engine", boom)
    for empty in ("crm_db_host", "crm_db_name", "crm_db_user", "crm_db_password"):
        s = type("S", (_S,), {empty: ""})
        assert crm_db.connection(s) is None
        with pytest.raises(crm_db.NotConfigured):
            await crm_db.query("SELECT 1", settings=s)


def test_the_connection_is_encrypted_and_opens_read_only():
    engine = crm_db.make_engine(_conn())
    assert engine.url.drivername == "mysql+aiomysql"
    assert PASSWORD not in repr(engine.url) and PASSWORD not in str(engine.url)
    import ssl

    assert isinstance(crm_db._tls(), ssl.SSLContext)
    source = (ROOT / "core/crm_db.py").read_text()
    assert '"ssl": _tls()' in source
    assert '"init_command": "SET SESSION TRANSACTION READ ONLY"' in source
    assert "hide_parameters=True" in source


# --- the query time limit ----------------------------------------------------

def test_every_query_carries_the_databases_own_time_limit():
    assert crm_db._limited("SELECT id FROM contact", 10) == (
        "SET STATEMENT max_statement_time=10 FOR SELECT id FROM contact")
    assert crm_db._limited("  with x as (select 1) select * from x; ", 3).startswith(
        "SET STATEMENT max_statement_time=3 FOR with x")


@pytest.mark.parametrize("sql", [
    "UPDATE contact SET first_name = 'x'", "DELETE FROM contact", "INSERT INTO contact VALUES (1)",
    "DROP TABLE contact", "SET GLOBAL read_only = 0", "SELECT 1; DELETE FROM contact",
    "SHOW GRANTS", "CALL something()",
])
async def test_a_statement_that_is_not_one_read_is_refused_before_connecting(monkeypatch, sql):
    monkeypatch.setattr(crm_db, "make_engine", lambda *a, **k: pytest.fail("connected"))
    with pytest.raises(ValueError):
        await crm_db.query(sql, settings=_S)


async def test_the_limit_is_the_setting_read_on_every_query(monkeypatch):
    engine = FakeEngine({"FROM contact": [{"id": "a"}]})
    monkeypatch.setattr(crm_db, "make_engine", lambda *a, **k: engine)
    assert await crm_db.query("SELECT id FROM contact WHERE id = :i", {"i": "a"}, settings=_S) == [{"id": "a"}]
    assert engine.statements[-1] == (
        "SET STATEMENT max_statement_time=10 FOR SELECT id FROM contact WHERE id = :i", {"i": "a"})
    seven = type("S", (_S,), {"crm_db_query_seconds": 7})
    await crm_db.query("SELECT id FROM contact", settings=seven)
    assert "max_statement_time=7 " in engine.statements[-1][0]
    # held to a sane range, whatever is stored
    assert crm_db.query_seconds(type("S", (_S,), {"crm_db_query_seconds": 0})) == 1
    assert crm_db.query_seconds(type("S", (_S,), {"crm_db_query_seconds": 99999})) == 120
    assert crm_db.query_seconds(type("S", (_S,), {"crm_db_query_seconds": "x"})) == 10


async def test_the_databases_own_stop_is_reported_as_a_time_limit(monkeypatch):
    engine = FakeEngine({"FROM contact": DbError(1969, "Query execution was interrupted (max_statement_time exceeded)")})
    monkeypatch.setattr(crm_db, "make_engine", lambda *a, **k: engine)
    with pytest.raises(crm_db.TimedOut) as caught:
        await crm_db.query("SELECT id FROM contact", settings=_S, seconds=5)
    assert "5 seconds" in str(caught.value)


async def test_a_database_that_never_answers_is_given_up_on(monkeypatch):
    engine = FakeEngine({"FROM contact": 30})
    monkeypatch.setattr(crm_db, "make_engine", lambda *a, **k: engine)
    monkeypatch.setattr(crm_db, "CLIENT_GRACE_SECONDS", 0.05)
    started = asyncio.get_running_loop().time()
    with pytest.raises(crm_db.TimedOut):
        await crm_db.query("SELECT id FROM contact", settings=_S, seconds=1)
    assert asyncio.get_running_loop().time() - started < 3


# --- one pool per process ------------------------------------------------

async def test_the_pool_is_one_per_process(monkeypatch):
    built = []

    def make(conn, **kw):
        built.append((conn, kw))
        return FakeEngine()

    monkeypatch.setattr(crm_db, "make_engine", make)
    for _ in range(5):
        await crm_db.query("SELECT 1", settings=_S)
    assert len(built) == 1
    assert built[0][1]["pool_size"] == crm_db.POOL_SIZE
    first = crm_db._engine
    assert await crm_db._shared(crm_db.connection(_S)) is first

    # a changed setting closes the old pool and builds one new one
    changed = type("S", (_S,), {"crm_db_password": PASSWORD + "2"})
    await crm_db.query("SELECT 1", settings=changed)
    assert len(built) == 2 and first.disposed == 1

    second = crm_db._engine
    await crm_db.dispose()
    assert second.disposed == 1 and crm_db._engine is None
    await crm_db.dispose()      # safe when there is none


def test_both_processes_close_the_pool_on_the_way_out():
    assert "await crm_db.dispose()" in (ROOT / "core/app.py").read_text()
    assert "await crm_db.dispose()" in (ROOT / "worker.py").read_text()


# --- the password never appears ------------------------------------------

def test_the_connection_never_shows_its_password():
    conn = _conn()
    assert PASSWORD not in repr(conn) and PASSWORD not in str(conn)
    assert conn.scrub(f"near '{PASSWORD}'") == "near '(the password)'"


async def test_no_message_and_no_log_line_holds_the_password(monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    leaky = [
        DbError(1045, f"Access denied for user 'cbm_reader' (tried {PASSWORD})"),
        DbError(2003, f"Can't connect using {PASSWORD}"),
        RuntimeError(f"mysql+aiomysql://cbm_reader:{PASSWORD}@10.0.0.5/espocrm exploded"),
    ]
    for exc in leaky:
        crm_db._engine = None
        monkeypatch.setattr(crm_db, "make_engine", lambda *a, e=exc, **k: FakeEngine(fail_connect=e))
        with pytest.raises(crm_db.CrmDbError) as caught:
            await crm_db.query("SELECT 1", settings=_S)
        assert PASSWORD not in str(caught.value)
        assert caught.value.__cause__ is None      # the driver's error does not travel with it
        found = await crm_db.probe(crm_db.connection(_S))
        assert PASSWORD not in found.detail
    assert caplog.records, "a failed query is logged"
    assert PASSWORD not in caplog.text


# --- reading the grants ----------------------------------------------------

USAGE = "GRANT USAGE ON *.* TO `cbm_reader`@`%` IDENTIFIED BY PASSWORD '*ABCDEF0123' REQUIRE SSL"


@pytest.mark.parametrize("grants, extra", [
    ([USAGE, "GRANT SELECT ON `espocrm`.`contact` TO `cbm_reader`@`%`"], []),
    ([USAGE, "GRANT SELECT (`id`, `user_name`) ON `espocrm`.`user` TO `cbm_reader`@`%`"], []),
    ([USAGE, "GRANT SELECT, INSERT ON `espocrm`.`contact` TO `cbm_reader`@`%`"], ["INSERT"]),
    ([USAGE, "GRANT SELECT, UPDATE (`name`) ON `espocrm`.`contact` TO `cbm_reader`@`%`"], ["UPDATE"]),
    (["GRANT ALL PRIVILEGES ON *.* TO `root`@`%` WITH GRANT OPTION"], ["ALL PRIVILEGES", "GRANT OPTION"]),
    ([USAGE, "GRANT SELECT ON `espocrm`.* TO `cbm_reader`@`%` WITH GRANT OPTION"], ["GRANT OPTION"]),
    ([USAGE, "GRANT `editors` TO `cbm_reader`@`%`"], ["a role"]),
    ([USAGE, "GRANT SELECT, CREATE TEMPORARY TABLES ON `espocrm`.* TO `x`@`%`"], ["CREATE TEMPORARY TABLES"]),
    ([USAGE, "something else entirely"], ["a privilege that could not be read"]),
    ([USAGE, "SET DEFAULT ROLE NONE FOR `cbm_reader`@`%`"], []),
])
def test_more_than_reading(grants, extra):
    found = crm_db.more_than_reading(grants)
    assert found == extra
    assert "ABCDEF0123" not in " ".join(found)      # never a grant line, which holds the hash


# --- the probe's answers ---------------------------------------------------

def _probe_engine(grants, cipher="TLS_AES_256_GCM_SHA384", tables=127, public=None):
    return FakeEngine({
        "Ssl_cipher": [("Ssl_cipher", cipher)],
        "information_schema.tables": [(tables,)],
        "SHOW GRANTS FOR PUBLIC": public if public is not None else DbError(1141, "no such grant"),
        "SHOW GRANTS": [(g,) for g in grants],
    })


async def test_probe_connected_and_read_only(monkeypatch):
    engine = _probe_engine([USAGE, "GRANT SELECT ON `espocrm`.`contact` TO `cbm_reader`@`%`"])
    monkeypatch.setattr(crm_db, "make_engine", lambda *a, **k: engine)
    found = await crm_db.probe(_conn())
    assert found.answer == crm_db.READ_ONLY
    assert "read-only" in found.detail and "127 tables" in found.detail and "encrypted" in found.detail
    assert "ABCDEF0123" not in found.detail
    assert engine.disposed == 1
    # the probe reads and never writes
    for sql, _ in engine.statements:
        assert sql.lstrip().upper().startswith(("SHOW", "SELECT"))


async def test_probe_can_write_names_what_and_never_a_grant_line(monkeypatch):
    engine = _probe_engine([USAGE, "GRANT SELECT, INSERT, DELETE ON `espocrm`.* TO `cbm_reader`@`%`"])
    monkeypatch.setattr(crm_db, "make_engine", lambda *a, **k: engine)
    found = await crm_db.probe(_conn())
    assert found.answer == crm_db.CAN_WRITE
    assert "INSERT" in found.detail and "DELETE" in found.detail and "ABCDEF0123" not in found.detail


async def test_probe_counts_what_is_granted_to_every_user(monkeypatch):
    engine = _probe_engine([USAGE], public=[("GRANT UPDATE ON `espocrm`.* TO PUBLIC",)])
    monkeypatch.setattr(crm_db, "make_engine", lambda *a, **k: engine)
    found = await crm_db.probe(_conn())
    assert found.answer == crm_db.CAN_WRITE and "UPDATE (granted to every user)" in found.detail


async def test_probe_refuses_a_connection_that_is_not_encrypted(monkeypatch):
    monkeypatch.setattr(crm_db, "make_engine", lambda *a, **k: _probe_engine([USAGE], cipher=""))
    assert (await crm_db.probe(_conn())).answer == crm_db.NOT_ENCRYPTED


async def test_probe_cannot_connect_and_sign_in_refused(monkeypatch):
    monkeypatch.setattr(crm_db, "make_engine", lambda *a, **k: FakeEngine(
        fail_connect=DbError(2003, "Can't connect to MySQL server on '10.0.0.5'")))
    found = await crm_db.probe(_conn())
    assert found.answer == crm_db.CANNOT_CONNECT
    assert "10.0.0.5" in found.detail and "3306" in found.detail and PASSWORD not in found.detail

    monkeypatch.setattr(crm_db, "make_engine", lambda *a, **k: FakeEngine(
        fail_connect=DbError(1045, "Access denied for user 'cbm_reader'@'10.0.0.9' (using password: YES)")))
    found = await crm_db.probe(_conn())
    assert found.answer == crm_db.SIGN_IN_REFUSED and "Access denied" in found.detail


async def test_probe_against_a_closed_port_answers_and_does_not_raise():
    """The real driver, a port on this computer that nothing listens on."""
    found = await crm_db.probe(_conn(host="127.0.0.1", port=1), seconds=3)
    assert found.answer == crm_db.CANNOT_CONNECT
    assert PASSWORD not in found.detail


# --- System Settings: what Save says ---------------------------------------

def _live(monkeypatch, **values):
    for key, value in values.items():
        monkeypatch.setenv(key.upper(), str(value))
    get_settings.cache_clear()


_FULL = dict(crm_db_host="10.0.0.5", crm_db_name="espocrm", crm_db_user="cbm_reader",
             crm_db_password=PASSWORD)


def _answer(monkeypatch, answer, detail, seen=None):
    async def fake(conn, seconds=10):
        if seen is not None:
            seen.append(conn)
        return crm_db.Probe(answer, detail)

    monkeypatch.setattr(crm_db, "probe", fake)


async def test_save_says_nothing_connects_until_all_four_are_set(monkeypatch):
    async def never(*a, **k):
        raise AssertionError("connected with a setting empty")

    monkeypatch.setattr(crm_db, "probe", never)
    result = await verify.probe("crm_db_host", "10.0.0.5")
    assert result.outcome == verify.OK and not result.blocks_save
    for word in ("CRM database name", "CRM database user", "CRM database password"):
        assert word in result.detail
    _live(monkeypatch, **_FULL)
    cleared = await verify.probe("crm_db_user", "")
    assert cleared.outcome == verify.OK and "Nothing connects" in cleared.detail


async def test_save_connected_and_read_only_is_ok(monkeypatch):
    _live(monkeypatch, **{k: v for k, v in _FULL.items() if k != "crm_db_password"})
    seen = []
    _answer(monkeypatch, crm_db.READ_ONLY, "Connected, encrypted and read-only. This user can read 127 tables.", seen)
    result = await verify.probe("crm_db_password", PASSWORD)
    assert result.outcome == verify.OK and "read-only" in result.detail
    # the candidate is the stored settings with the one new value
    assert seen[0] == crm_db.Connection("10.0.0.5", 3306, "espocrm", "cbm_reader", PASSWORD)


async def test_save_refuses_a_user_that_can_write(monkeypatch):
    _live(monkeypatch, **_FULL)
    _answer(monkeypatch, crm_db.CAN_WRITE, "Connected, but this database user may do more than read (INSERT).")
    result = await verify.probe("crm_db_user", "root")
    assert result.outcome == verify.FAILED and result.blocks_save and "INSERT" in result.detail


async def test_save_refuses_an_unencrypted_connection(monkeypatch):
    _live(monkeypatch, **_FULL)
    _answer(monkeypatch, crm_db.NOT_ENCRYPTED, "Connected, but the connection is not encrypted, so it is not used.")
    assert (await verify.probe("crm_db_host", "10.0.0.6")).blocks_save


@pytest.mark.parametrize("answer", [crm_db.CANNOT_CONNECT, crm_db.SIGN_IN_REFUSED, crm_db.CANNOT_TELL])
async def test_save_reports_cannot_connect_in_words_and_does_not_block(monkeypatch, answer):
    """The settings are saved one at a time, so one wrong value must not
    stop another being put right."""
    _live(monkeypatch, **_FULL)
    _answer(monkeypatch, answer, f"Could not connect to the CRM's database at 10.0.0.5, port 3307 ({PASSWORD}).")
    result = await verify.probe("crm_db_port", "3307")
    assert result.outcome == verify.UNKNOWN and not result.blocks_save
    assert "Could not connect" in result.detail and "saved" in result.detail
    assert PASSWORD not in result.detail


async def test_save_logs_the_probes_verdict_without_the_password(monkeypatch, caplog):
    """A save's verdict is in the web log, whatever the page showed (#141)."""
    caplog.set_level(logging.INFO, logger="cbm_intake.setup.verify")
    _live(monkeypatch, **_FULL)
    _answer(monkeypatch, crm_db.CANNOT_CONNECT,
            f"Could not connect to the CRM's database at 10.0.0.5, port 3306 ({PASSWORD}).")
    await verify.probe("crm_db_user", "cbm_reader")
    lines = [r.getMessage() for r in caplog.records if "crm-db probe" in r.getMessage()]
    assert len(lines) == 1
    assert "setting=crm_db_user" in lines[0] and "host=10.0.0.5" in lines[0]
    assert f"answer={crm_db.CANNOT_CONNECT}" in lines[0] and "Could not connect" in lines[0]
    assert PASSWORD not in caplog.text


async def test_save_checks_the_port_and_the_time_limit(monkeypatch):
    assert (await verify.probe("crm_db_port", "the usual")).blocks_save
    assert (await verify.probe("crm_db_port", "70000")).blocks_save
    assert (await verify.probe("crm_db_query_seconds", "0")).blocks_save
    assert (await verify.probe("crm_db_query_seconds", "121")).blocks_save
    assert (await verify.probe("crm_db_query_seconds", "ten")).blocks_save
    assert (await verify.probe("crm_db_query_seconds", "15")).outcome == verify.OK


# --- the server script ---------------------------------------------------

def _script():
    spec = importlib.util.spec_from_file_location("crm_db_reader", ROOT / "scripts/crm_db_reader.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["crm_db_reader"] = module
    spec.loader.exec_module(module)
    return module


DESCRIBED = {"contact": "Contact", "user": "User", "auth_token": "AuthToken",
             "email_account": "EmailAccount", "integration": "Integration",
             "password_change_request": "PasswordChangeRequest", "o_auth_client_secret": "OAuthClientSecret",
             "contact_team": "(joins) contactTeam", "reminder": "Reminder",
             "c_engagement": "CEngagement"}
COLUMNS = {"contact": ["id", "first_name", "deleted"], "user": ["id", "user_name", "password", "api_key"],
           "auth_token": ["id", "token"], "email_account": ["id", "password"], "integration": ["id", "data"],
           "password_change_request": ["id", "request_id"], "o_auth_client_secret": ["id", "hash"],
           "contact_team": ["id", "contact_id", "team_id"], "c_engagement": ["id", "name"],
           "left_behind_by_someone": ["id"]}


def test_the_grants_are_table_by_table_and_never_a_table_of_secrets():
    m = _script()
    plan = m.make_plan(DESCRIBED, COLUMNS)
    assert plan["whole"] == ["c_engagement", "contact", "contact_team"]
    assert plan["partial"] == {"user": {"read": ["id", "user_name"], "left_out": ["password", "api_key"]}}
    assert set(plan["never"]) == {"auth_token", "email_account", "integration",
                                  "password_change_request", "o_auth_client_secret"}
    assert plan["no_table"] == ["reminder"]
    assert plan["undescribed"] == ["left_behind_by_someone"]      # never granted
    for required in ("auth_token", "password_change_request", "email_account", "inbound_email",
                     "integration", "external_account"):
        assert required in m.NEVER_TABLES

    statements = m.grant_statements("espocrm", plan, set(), {})
    text = "\n".join(statements)
    assert "GRANT SELECT (`id`, `user_name`) ON `espocrm`.`user` TO 'cbm_reader'@'%';" in statements
    assert "`password`" not in text and "api_key" not in text
    for table in plan["never"]:
        assert f"`{table}`" not in text
    assert "left_behind_by_someone" not in text
    assert "*.*" not in text and "`espocrm`.*" not in text         # never the whole database
    assert all(s.startswith(("GRANT SELECT", "REVOKE ALL PRIVILEGES")) for s in statements)


MACHINERY = ("preferences", "job", "email", "note", "notification", "webhook_queue_item",
             "webhook_event_queue_item", "workflow", "workflow_log_record", "extension", "c_intake_submission",
             "c_action_log", "bpmn_flowchart", "app_log_record", "import_error", "lead_capture_log_record")


def test_the_crms_machinery_and_message_stores_are_never_read():
    """Read whole at Cleveland's dry run of 12-29-26; no list needs them."""
    m = _script()
    plan = m.make_plan({**DESCRIBED, **{t: t for t in MACHINERY}},
                       {**COLUMNS, **{t: ["id", "data"] for t in MACHINERY}})
    assert set(MACHINERY) <= set(plan["never"])
    assert not set(MACHINERY) & (set(plan["whole"]) | set(plan["partial"]))
    # what a list does need stays readable
    needed = ("email_address", "entity_email_address", "phone_number", "entity_phone_number", "user", "team",
              "c_communication", "c_session", "campaign", "target_list")
    assert not set(needed) & set(m.NEVER_TABLES)


def test_a_table_read_until_now_is_taken_away_and_named(monkeypatch, capsys, tmp_path):
    """The Association's user, at its next run."""
    m = _script()
    ran: list[str] = []
    monkeypatch.setattr(m, "PASSWORD_FILE", tmp_path / "pw")
    monkeypatch.setattr(m, "database_name", lambda: "espocrm")
    monkeypatch.setattr(m, "crm_description", lambda: {**DESCRIBED, "note": "Note"})
    monkeypatch.setattr(m, "live_columns", lambda db: {**COLUMNS, "note": ["id", "post"]})
    monkeypatch.setattr(m, "reader_exists", lambda: True)
    monkeypatch.setattr(m, "current_grants", lambda db: (
        {"c_engagement", "contact", "contact_team", "note"}, {"user": {"id", "user_name"}}))
    monkeypatch.setattr(m, "sql", lambda statement, **k: ran.append(statement) or "")
    assert m.main(["user"]) == 0
    out = capsys.readouterr().out
    assert "Read today and taken away by this run (1): note" in out
    assert "Statements to run: 1" in out and ran == []


def test_a_second_run_changes_nothing_and_a_later_run_follows_the_crm():
    m = _script()
    plan = m.make_plan(DESCRIBED, COLUMNS)
    whole, partial = set(plan["whole"]), {"user": {"id", "user_name"}}
    assert m.grant_statements("espocrm", plan, whole, partial) == []
    # the CRM gains a record type and a column, and one table becomes a secret
    described = {**DESCRIBED, "c_grant": "CGrant"}
    columns = {**COLUMNS, "c_grant": ["id"], "user": COLUMNS["user"] + ["title"],
               "contact": COLUMNS["contact"] + ["portal_token"]}
    later = m.grant_statements("espocrm", m.make_plan(described, columns), whole, partial)
    assert "GRANT SELECT ON `espocrm`.`c_grant` TO 'cbm_reader'@'%';" in later
    assert "REVOKE ALL PRIVILEGES ON `espocrm`.`contact` FROM 'cbm_reader'@'%';" in later
    assert "GRANT SELECT (`id`, `first_name`, `deleted`) ON `espocrm`.`contact` TO 'cbm_reader'@'%';" in later
    assert "GRANT SELECT (`id`, `user_name`, `title`) ON `espocrm`.`user` TO 'cbm_reader'@'%';" in later
    assert later.index("REVOKE ALL PRIVILEGES ON `espocrm`.`contact` FROM 'cbm_reader'@'%';") < \
        later.index("GRANT SELECT (`id`, `first_name`, `deleted`) ON `espocrm`.`contact` TO 'cbm_reader'@'%';")


def test_a_name_that_is_not_plain_is_never_written_into_a_statement():
    m = _script()
    plan = m.make_plan({"contact`; DROP": "X", "ok": "Ok"}, {"contact`; DROP": ["id"], "ok": ["id`x"]})
    assert plan["whole"] == [] and set(plan["never"]) == {"contact`; DROP", "ok"}
    with pytest.raises(m.Stop):
        m.ident("a`b")


def test_the_user_part_is_a_dry_run_by_default_and_prints_no_password(monkeypatch, capsys, tmp_path):
    m = _script()
    ran: list[str] = []
    monkeypatch.setattr(m, "PASSWORD_FILE", tmp_path / "pw")
    monkeypatch.setattr(m, "database_name", lambda: "espocrm")
    monkeypatch.setattr(m, "crm_description", lambda: DESCRIBED)
    monkeypatch.setattr(m, "live_columns", lambda db: COLUMNS)
    monkeypatch.setattr(m, "reader_exists", lambda: False)
    monkeypatch.setattr(m, "current_grants", lambda db: (set(), {}))
    monkeypatch.setattr(m, "rows", lambda statement, **k: [["SELECT"], ["USAGE"]])
    monkeypatch.setattr(m, "sql", lambda statement, **k: ran.append(statement) or "")

    assert m.main(["user"]) == 0
    assert ran == [] and not (tmp_path / "pw").exists()
    assert "DRY RUN: nothing was changed" in capsys.readouterr().out

    assert m.main(["user", "--apply"]) == 0
    out = capsys.readouterr().out
    password = (tmp_path / "pw").read_text().strip()
    assert len(password) >= 32 and oct((tmp_path / "pw").stat().st_mode)[-3:] == "600"
    assert password not in out and m.native_hash(password) not in out
    assert password not in "\n".join(ran)                 # only its hash reaches the database
    assert ran[0].startswith("CREATE USER 'cbm_reader'@'%' IDENTIFIED BY PASSWORD '*")
    assert ran[0].endswith("REQUIRE SSL;")


def test_the_password_hash_is_the_databases_own():
    assert _script().native_hash("password") == "*2470C0C06DEE42FD1618BB99005ADCA2EC9D1E19"


def test_a_failed_statement_prints_only_the_databases_message(monkeypatch, capsys):
    m = _script()
    secret = "hunter2-hash"
    m._scrub.append(secret)
    err = ("mariadb: [Warning] something about the command line\n"
           f"ERROR 1064 (42000) at line 1: You have an error in your SQL syntax near 'IDENTIFIED BY {secret}' at line 1\n")
    monkeypatch.setattr(m, "run", lambda argv, **k: (1, "", err))
    with pytest.raises(m.Stop) as caught:
        m.sql("CREATE USER x IDENTIFIED BY PASSWORD 'hunter2-hash';")
    words = str(caught.value)
    assert "ERROR 1064" in words and secret not in words and "CREATE USER" not in words
    assert "docker" not in words and "Warning" not in words
    m._scrub.remove(secret)


def test_the_port_is_only_ever_published_on_a_private_address_of_the_server(monkeypatch):
    m = _script()
    monkeypatch.setattr(m, "server_addresses", lambda: [
        ("lo", "127.0.0.1"), ("eth0", "104.131.180.52"), ("eth1", "10.132.0.3"), ("docker0", "172.17.0.1")])
    assert m.private_address("10.132.0.3") == "10.132.0.3"
    for refused in ("104.131.180.52", "0.0.0.0", "127.0.0.1", "172.17.0.1", "10.132.0.99", "not-an-address"):
        with pytest.raises(m.Stop):
            m.private_address(refused)
    assert m.admitted("10.132.0.0/20") == "10.132.0.0/20"
    for refused in ("0.0.0.0/0", "8.8.8.8", "anything"):
        with pytest.raises(m.Stop):
            m.admitted(refused)
    for refused in ("0.0.0.0", "169.254.1.1"):
        with pytest.raises(m.Stop):
            m.private_address(refused)
    text = m.with_port("services:\n  espocrm-db:\n    image: mariadb\n", "espocrm-db", "10.132.0.3")
    assert '- "10.132.0.3:3306:3306"' in text and "0.0.0.0" not in text and m.MARK in text


def test_the_firewall_rule_touches_only_connections_to_the_private_address(tmp_path):
    m = _script()
    script = m.firewall_script("10.132.0.3", "10.132.0.0/20")
    lines = [line for line in script.splitlines() if line.startswith("iptables -I")]
    assert len(lines) == 2
    for line in lines:
        # never the CRM's own connection to its database: only what was first
        # addressed to the private address and the database's port
        assert "--ctorigdst 10.132.0.3 --ctorigdstport 3306 --ctdir ORIGINAL" in line
        assert "--comment cbm-crm-db" in line
    assert lines[0].endswith("-j DROP") and "-s " not in lines[0]
    assert "-s 10.132.0.0/20" in lines[1] and lines[1].endswith("-j RETURN")
    path = tmp_path / "rule.sh"
    path.write_text(script)
    assert subprocess.run(["sh", "-n", str(path)], capture_output=True).returncode == 0


def test_the_firewall_script_ends_with_the_route_only_when_asked(tmp_path):
    m = _script()
    plain = m.firewall_script("10.108.0.2", "10.116.0.0/20")
    assert "ip route" not in plain
    routed = m.firewall_script("10.108.0.2", "10.116.0.0/20", "10.108.0.1", "eth1")
    assert routed.startswith(plain)
    assert routed.rstrip().splitlines()[-1] == "ip route replace 10.116.0.0/20 via 10.108.0.1 dev eth1"
    path = tmp_path / "rule.sh"
    path.write_text(routed)
    assert subprocess.run(["sh", "-n", str(path)], capture_output=True).returncode == 0
    for bad in ("8.8.8.8", "nope"):
        with pytest.raises(m.Stop):
            m.route_gateway(bad)
    with pytest.raises(m.Stop):
        m.route_device("eth1; reboot")
    import argparse
    args = argparse.Namespace(private_address="10.108.0.2", admit="10.116.0.0/20",
                              route_via="10.108.0.1", route_dev=None, apply=False)
    with pytest.raises(m.Stop):
        m.cmd_firewall(args)


ASSOCIATION = [("lo", "127.0.0.1"), ("eth0", "104.131.180.52"), ("eth0", "10.17.0.5"), ("eth1", "10.108.0.2")]
#: Invented: the shape expected at Cleveland, where the application joins the
#: CRM server's own network.
ONE_NETWORK = [("lo", "127.0.0.1"), ("eth0", "147.182.135.50"), ("eth0", "10.10.0.5"), ("eth1", "10.120.0.3")]


def _firewall(m, monkeypatch, held, answer, *, admit, via=None, dev=None, chain=0):
    import argparse
    monkeypatch.setattr(m, "server_addresses", lambda: held)
    asked = []

    def run(argv, **_):
        asked.append(argv)
        if argv[:4] == ["ip", "-4", "route", "get"]:
            return 0, answer, ""
        return chain, "", ""

    monkeypatch.setattr(m, "run", run)
    m.cmd_firewall(argparse.Namespace(private_address=held[-1][1], admit=admit, route_via=via,
                                      route_dev=dev, apply=False))
    return asked


def test_a_missing_route_back_stops_the_firewall_part(monkeypatch, capsys):
    """The fault of 12-19-26: answers left by the public gateway."""
    m = _script()
    lost = "10.116.0.1 from 10.108.0.2 via 104.131.176.1 dev eth0 uid 0"
    with pytest.raises(m.Stop) as caught:
        _firewall(m, monkeypatch, ASSOCIATION, lost, admit="10.116.0.0/20")
    assert "--route-via" in str(caught.value) and "eth0" in str(caught.value)
    # With the route asked for, and again once it is in force, it goes on.
    _firewall(m, monkeypatch, ASSOCIATION, lost, admit="10.116.0.0/20", via="10.108.0.1", dev="eth1")
    _firewall(m, monkeypatch, ASSOCIATION, "10.116.0.1 from 10.108.0.2 via 10.108.0.1 dev eth1 uid 0",
              admit="10.116.0.0/20", via="10.108.0.1", dev="eth1")
    assert "DRY RUN" in capsys.readouterr().out
    # A later run without the arguments would forget the route: refused.
    with pytest.raises(m.Stop) as caught:
        _firewall(m, monkeypatch, ASSOCIATION, "10.116.0.1 from 10.108.0.2 via 10.108.0.1 dev eth1 uid 0",
                  admit="10.116.0.0/20")
    assert "--route-via 10.108.0.1 --route-dev eth1" in str(caught.value)


def test_a_route_over_the_servers_own_network_is_refused(monkeypatch, capsys):
    m = _script()
    direct = "10.120.0.1 from 10.120.0.3 dev eth1 uid 0"
    with pytest.raises(m.Stop) as caught:
        _firewall(m, monkeypatch, ONE_NETWORK, direct, admit="10.120.0.0/20", via="10.120.0.1", dev="eth1")
    assert "own private network" in str(caught.value)
    asked = _firewall(m, monkeypatch, ONE_NETWORK, direct, admit="10.120.0.0/20")
    out = capsys.readouterr().out
    assert "directly on eth1" in out and "DRY RUN" in out
    # it only read
    assert all(a[:4] == ["ip", "-4", "route", "get"] or a[:2] == ["iptables", "-S"] for a in asked)


def test_the_dry_run_says_when_dockers_chain_is_missing(monkeypatch, capsys):
    m = _script()
    _firewall(m, monkeypatch, ONE_NETWORK, "10.120.0.1 from 10.120.0.3 dev eth1", admit="10.120.0.0/20", chain=1)
    assert "WARNING: Docker's rule chain" in capsys.readouterr().out


def test_the_private_looking_address_of_the_public_card_is_refused(monkeypatch):
    m = _script()
    for held, anchor in ((ASSOCIATION, "10.17.0.5"), (ONE_NETWORK, "10.10.0.5")):
        monkeypatch.setattr(m, "server_addresses", lambda held=held: held)
        assert m.private_address(held[-1][1]) == held[-1][1]
        with pytest.raises(m.Stop) as caught:
            m.private_address(anchor)
        assert "public network card" in str(caught.value)


def test_every_changing_part_needs_apply_and_children_get_no_standard_input():
    source = (ROOT / "scripts/crm_db_reader.py").read_text()
    m = _script()
    for part in (m.cmd_user, m.cmd_undo_user, m.cmd_firewall, m.cmd_undo_firewall,
                 m._change_port):
        import inspect

        assert "if not args.apply:" in inspect.getsource(part), part.__name__
    assert "if not args.apply" not in __import__("inspect").getsource(m.cmd_status)
    assert "stdin=None if text_in is not None else subprocess.DEVNULL" in source
    assert source.count("subprocess.run(") == 1          # every child goes through run()
    assert "print(" not in source.replace("print(text, flush=True)", "")
