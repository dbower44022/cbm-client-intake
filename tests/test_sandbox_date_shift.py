"""The date shift of the nightly sandbox reset (topic 142, task 3, ruling AB7).

``reset --shift-dates`` moves the restored records' dates forward by the whole
weeks passed since the baseline was captured.  It rewrites a chapter's
records, so what it may and may not do is tested here rather than trusted:

* without the option the script issues exactly the statements it issued
  before (:func:`test_without_the_option_the_statements_are_what_they_were`);
* zero weeks changes nothing, one week adds seven days to a date and to a
  date-and-time, a listed column is untouched;
* a held or skipped night shifts nothing, the same restore is never shifted
  twice, and a failure moves no date at all;
* :func:`test_the_whole_reset_against_a_throwaway_database` runs the real
  script against a real MariaDB in a throwaway container made of invented
  rows.  It runs only when asked (``CBM_SHIFT_DB_TEST=1``), on a computer that
  already holds the image; it never pulls one and never touches a chapter.
"""

from __future__ import annotations

import datetime as dt
import gzip
import importlib.util
import json
import os
import secrets
import shutil
import subprocess
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "sandbox" / "reset_crm_sandbox.py"

_spec = importlib.util.spec_from_file_location("reset_crm_sandbox_shift", SCRIPT)
assert _spec and _spec.loader
sandbox = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sandbox)

CRM_TEST = "https://crm-test.clevelandbusinessmentors.org"
ASSOCIATION = "https://crm.businessmentorsassociation.org"
CAPTURED = "2026-12-08_024617"
CAPTURE = dt.datetime(2026, 12, 8, 2, 46, 17)

#: What the database says of its date columns: (table, column, type, extra, engine).
COLUMNS = [
    ("account", "created_at", "datetime", "", "InnoDB"),
    ("c_client_profile", "formation_date", "date", "", "InnoDB"),
    ("c_client_profile", "go_to_market_date", "date", "", "InnoDB"),
    ("c_network_standard", "applied_at", "datetime", "", "InnoDB"),
    ("c_network_standard", "created_at", "datetime", "", "InnoDB"),
    ("c_newer", "due_date", "date", "", "InnoDB"),            # newer than the baseline
    ("c_session", "date_start", "datetime", "", "InnoDB"),
    ("c_session", "date_end", "datetime", "", "InnoDB"),
    ("contact", "c_birthday", "date", "", "InnoDB"),
    ("contact", "created_at", "datetime", "", "InnoDB"),
    ("email_template", "created_at", "datetime", "", "InnoDB"),   # a kept table
    ("job", "execute_time", "datetime", "", "InnoDB"),            # a runtime table
]
RESTORED = {"account", "contact", "c_session", "c_client_profile", "c_network_standard"}


def _rows(columns) -> str:
    return "".join("\t".join(row) + "\n" for row in columns)


# ---------------------------------------------------------------------------
# the number of weeks
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("after, weeks", [
    (dt.timedelta(0), 0),
    (dt.timedelta(hours=6, minutes=14), 0),            # 09:00 UTC on the capture day
    (dt.timedelta(days=6, hours=23, minutes=59, seconds=59), 0),
    (dt.timedelta(days=7), 1),
    (dt.timedelta(days=7, hours=6, minutes=14), 1),    # 09:00 UTC a week later
    (dt.timedelta(days=13, hours=23), 1),
    (dt.timedelta(days=14), 2),
    (dt.timedelta(days=365), 52),
])
def test_whole_weeks_of_elapsed_time(after, weeks):
    assert sandbox.weeks_since(CAPTURED, CAPTURE + after) == weeks


@pytest.mark.parametrize("hours", range(0, 24 * 30, 7))
def test_a_date_in_the_past_at_the_capture_is_never_in_the_future_after_the_shift(hours):
    """The shift never exceeds the time that has passed, so the newest date a
    baseline can hold (the capture's own moment) never passes the clock."""
    now = CAPTURE + dt.timedelta(hours=hours)
    shift = dt.timedelta(weeks=sandbox.weeks_since(CAPTURED, now))
    assert CAPTURE + shift <= now < CAPTURE + shift + dt.timedelta(weeks=1)


def test_the_weekday_never_changes():
    for days in range(0, 60):
        weeks = sandbox.weeks_since(CAPTURED, CAPTURE + dt.timedelta(days=days))
        session = dt.datetime(2026, 12, 17, 15, 0)     # a Thursday
        assert (session + dt.timedelta(weeks=weeks)).weekday() == session.weekday()


@pytest.mark.parametrize("captured", ["", None, "12-08-26 02:46", "2026-12-08", "yesterday", 20261208])
def test_a_capture_time_that_cannot_be_read_is_refused(captured):
    with pytest.raises(ValueError) as excinfo:
        sandbox.weeks_since(captured, CAPTURE)
    assert "cannot be read" in str(excinfo.value)


def test_a_capture_time_later_than_the_clock_is_refused():
    with pytest.raises(ValueError) as excinfo:
        sandbox.weeks_since(CAPTURED, CAPTURE - dt.timedelta(seconds=1))
    assert "later than this server's clock" in str(excinfo.value)


# ---------------------------------------------------------------------------
# which columns
# ---------------------------------------------------------------------------

def test_every_date_column_of_a_restored_table_is_shifted_but_the_listed_ones():
    plan = sandbox.shift_plan(COLUMNS, RESTORED)
    assert plan["shift"] == {
        "account": ["created_at"],
        "c_client_profile": ["go_to_market_date"],
        "c_session": ["date_start", "date_end"],
        "contact": ["created_at"],
    }
    left = {(t, c) for t, c, _why in plan["left"]}
    assert left == {("c_client_profile", "formation_date"), ("contact", "c_birthday"),
                    ("c_network_standard", "applied_at"), ("c_network_standard", "created_at")}
    assert all(why for _t, _c, why in plan["left"])
    assert plan["refused"] == [] and plan["hold"] == {}


def test_tables_the_reset_does_not_restore_are_never_in_the_plan():
    """Kept tables, runtime tables and tables newer than the baseline."""
    plan = sandbox.shift_plan(COLUMNS, RESTORED)
    named = set(plan["shift"]) | {t for t, _c, _w in plan["left"]}
    assert not named & {"email_template", "job", "c_newer"}
    assert sandbox.shift_plan(COLUMNS, set())["shift"] == {}


def test_the_leave_alone_lists_hold_the_dates_that_are_facts():
    assert "contact.c_birthday" in sandbox.SHIFT_LEAVE_COLUMNS
    assert "c_client_profile.formation_date" in sandbox.SHIFT_LEAVE_COLUMNS
    assert "c_network_standard" in sandbox.SHIFT_LEAVE_TABLES
    # Kept tables need no entry: the plan never reaches them.
    assert not {c.split(".")[0] for c in sandbox.SHIFT_LEAVE_COLUMNS} & sandbox.KEEP_TABLES
    assert not sandbox.SHIFT_LEAVE_TABLES & sandbox.KEEP_TABLES


def test_a_column_the_crm_gains_later_is_shifted_unless_it_is_a_date_of_birth():
    later = [("contact", "c_next_review_date", "date", "", "InnoDB"),
             ("c_mentor_profile", "date_of_birth", "date", "", "InnoDB"),
             ("c_mentor_profile", "c_birth_date", "date", "", "InnoDB")]
    plan = sandbox.shift_plan(later, {"contact", "c_mentor_profile"})
    assert plan["shift"] == {"contact": ["c_next_review_date"]}
    assert {c for _t, c, _w in plan["left"]} == {"date_of_birth", "c_birth_date"}


def test_a_computed_column_and_an_odd_name_are_left_alone():
    odd = [("contact", "age_on", "date", "VIRTUAL GENERATED", "InnoDB"),
           ("contact", "kept_on", "date", "STORED GENERATED", "InnoDB"),
           ("contact", "bad`name", "date", "", "InnoDB"),
           ("bad table", "created_at", "datetime", "", "InnoDB"),
           ("contact", "created_at", "datetime", "", "InnoDB")]
    plan = sandbox.shift_plan(odd, {"contact", "bad table"})
    assert plan["shift"] == {"contact": ["created_at"]}
    assert len(plan["left"]) == 4
    statement = sandbox.shift_statement(plan, 1)
    assert "age_on" not in statement and "bad" not in statement


def test_a_table_that_is_not_transactional_refuses_the_whole_shift():
    mixed = [("contact", "created_at", "datetime", "", "InnoDB"),
             ("c_old", "created_at", "datetime", "", "MyISAM"),
             ("c_none", "created_at", "datetime", "", "")]
    plan = sandbox.shift_plan(mixed, {"contact", "c_old", "c_none"})
    assert sorted(plan["refused"]) == ["c_none", "c_old"]
    # A left-alone table's engine does not matter: it is not written.
    alone = [("c_network_standard", "applied_at", "datetime", "", "MyISAM")]
    assert sandbox.shift_plan(alone, {"c_network_standard"})["refused"] == []


def test_a_listed_column_the_database_re_stamps_is_written_back_unchanged():
    stamped = [("contact", "c_birth_seen", "timestamp", "on update current_timestamp()", "InnoDB"),
               ("contact", "created_at", "datetime", "", "InnoDB"),
               ("c_network_standard", "applied_at", "timestamp",
                "on update current_timestamp()", "InnoDB")]
    plan = sandbox.shift_plan(stamped, {"contact", "c_network_standard"})
    assert plan["hold"] == {"contact": ["c_birth_seen"]}       # only where a table is updated
    statement = sandbox.shift_statement(plan, 1)
    assert "`c_birth_seen` = `c_birth_seen`" in statement
    assert "c_network_standard" not in statement


# ---------------------------------------------------------------------------
# the statement
# ---------------------------------------------------------------------------

def test_zero_weeks_changes_nothing():
    plan = sandbox.shift_plan(COLUMNS, RESTORED)
    assert sandbox.shift_statement(plan, 0) == ""
    assert sandbox.shift_statement(plan, -1) == ""
    assert sandbox.shift_statement(sandbox.shift_plan([], RESTORED), 3) == ""


def test_one_week_adds_seven_days_to_a_date_and_to_a_date_and_time():
    statement = sandbox.shift_statement(sandbox.shift_plan(COLUMNS, RESTORED), 1)
    # a date
    assert ("`go_to_market_date` = case when `go_to_market_date` >= '1000-01-01' and "
            "`go_to_market_date` < '9999-12-25' then `go_to_market_date` + interval 7 day "
            "else `go_to_market_date` end") in statement
    # a date-and-time
    assert ("`date_start` = case when `date_start` >= '1000-01-01' and "
            "`date_start` < '9999-12-25' then `date_start` + interval 7 day "
            "else `date_start` end") in statement
    assert statement.count("interval 7 day") == 5 and "interval 14" not in statement
    three = sandbox.shift_statement(sandbox.shift_plan(COLUMNS, RESTORED), 3)
    assert three.count("interval 21 day") == 5 and "interval 7 day" not in three


def test_a_date_the_addition_cannot_hold_is_left_as_it_is():
    """The database refuses an addition past the year 9999 outright, which
    would fail the whole shift.  The last date that still fits is shifted; the
    next day is not."""
    plan = sandbox.shift_plan(COLUMNS, RESTORED)
    for weeks in (1, 3, sandbox.SHIFT_MAX_WEEKS):
        limit = sandbox.shift_statement(plan, weeks).split("< '")[1].split("'")[0]
        first_kept = dt.date.fromisoformat(limit)
        last_shifted = first_kept - dt.timedelta(days=1)
        assert last_shifted + dt.timedelta(weeks=weeks) == dt.date.max
        with pytest.raises(OverflowError):
            first_kept + dt.timedelta(weeks=weeks)


def test_a_listed_column_is_untouched():
    statement = sandbox.shift_statement(sandbox.shift_plan(COLUMNS, RESTORED), 1)
    for name in ("c_birthday", "formation_date", "c_network_standard", "applied_at",
                 "email_template", "job", "execute_time", "c_newer", "due_date"):
        assert name not in statement


def test_the_statement_is_one_transaction_one_update_a_table():
    statement = sandbox.shift_statement(sandbox.shift_plan(COLUMNS, RESTORED), 1)
    lines = statement.splitlines()
    assert lines[:2] == ["set autocommit = 0;", "start transaction;"] and lines[-1] == "commit;"
    updates = lines[2:-1]
    assert [u.split("`")[1] for u in updates] == ["account", "c_client_profile", "c_session",
                                                  "contact"]
    assert all(u.startswith("update `") and " where " not in u for u in updates)
    # Nothing but updates of date columns: no delete, no table change, no time-zone maths.
    lowered = statement.lower()
    for word in ("delete", "drop", "truncate", "alter", "insert", "convert_tz", "now()"):
        assert word not in lowered


def test_a_date_and_time_is_moved_in_utc_and_the_eastern_clock_time_follows_the_season():
    """What a trainer sees: a 10:00 AM Eastern session captured in winter reads
    11:00 AM Eastern on summer time, and 10:00 AM again in winter.  The script
    does not correct it (see the note beside ``SHIFT_LEAVE_COLUMNS``)."""
    from zoneinfo import ZoneInfo

    eastern, utc = ZoneInfo("America/New_York"), dt.timezone.utc
    stored = dt.datetime(2026, 12, 17, 15, 0, tzinfo=utc)          # 10:00 AM EST, a Thursday
    assert stored.astimezone(eastern).hour == 10
    summer = stored + dt.timedelta(weeks=20)                        # May 2027, daylight time
    winter = stored + dt.timedelta(weeks=52)                        # December 2027
    assert (summer.astimezone(eastern).hour, summer.astimezone(eastern).weekday()) == (11, 3)
    assert (winter.astimezone(eastern).hour, winter.astimezone(eastern).weekday()) == (10, 3)


def test_the_dump_s_own_tables_are_read_from_the_dump(tmp_path):
    dump = tmp_path / "records.sql.gz"
    with gzip.open(dump, "wb") as handle:
        handle.write(b"-- MariaDB dump\n"
                     b"DROP TABLE IF EXISTS `account`;\nCREATE TABLE `account` (id int);\n"
                     b"INSERT INTO `account` VALUES ('DROP TABLE IF EXISTS `trick`;');\n"
                     b"DROP TABLE IF EXISTS `c_session`;\n")
    assert sandbox.dump_tables(dump) == {"account", "c_session"}
    (tmp_path / "empty.gz").write_bytes(b"")
    assert sandbox.dump_tables(tmp_path / "empty.gz") == set()


# ---------------------------------------------------------------------------
# the reset, against fakes
# ---------------------------------------------------------------------------

class _Server:
    """A CRM server made of fakes: no docker, no database, no network."""

    def __init__(self, tmp_path, monkeypatch, *, site_url=CRM_TEST, captured=CAPTURED,
                 now=CAPTURE + dt.timedelta(days=8), columns=COLUMNS, answer=None,
                 dumped=("contact", "account", "c_session", "c_client_profile",
                         "c_network_standard"), fail_script=""):
        self.events: list[tuple[str, object]] = []
        self.asked: list[str] = []
        self.log = tmp_path / "reset.log"
        golden = tmp_path / "golden"
        golden.mkdir()
        (golden / "manifest.json").write_text(json.dumps(
            {"captured": captured,
             "record_tables": ["contact", "account", "c_session", "c_client_profile",
                               "c_network_standard"]}))
        with gzip.open(golden / "records.sql.gz", "wb") as handle:
            for name in dumped:
                handle.write(f"DROP TABLE IF EXISTS `{name}`;\n".encode())
        (tmp_path / "docker-compose.yml").write_text(
            "services:\n  espocrm-db:\n    environment:\n"
            "      MARIADB_ROOT_PASSWORD: not-a-real-password\n"
            f'  espocrm:\n    environment:\n      ESPOCRM_CONFIG_SITE_URL: "{site_url}"\n')
        monkeypatch.setattr(sandbox, "HOME", tmp_path)
        monkeypatch.setattr(sandbox, "GOLDEN", golden)
        monkeypatch.setattr(sandbox, "HOLD", tmp_path / ".sandbox-hold")
        monkeypatch.setattr(sandbox, "LOG", self.log)
        monkeypatch.setattr(sandbox, "_now", lambda: now)
        monkeypatch.setattr(sandbox, "live_tables", lambda: {
            "contact", "account", "c_session", "c_client_profile", "c_network_standard",
            "c_newer", "job", "role", "email_template"})

        def _sql(statement, *, script=False):
            self.events.append(("script" if script else "sql", statement))
            if script and fail_script:
                raise SystemExit(f"ERROR: the database refused a statement: {fail_script}")
            return _rows(columns) if "information_schema.columns" in statement else ""

        monkeypatch.setattr(sandbox, "sql", _sql)
        monkeypatch.setattr(sandbox, "_import", lambda dump: self.events.append(("step", "import")))
        monkeypatch.setattr(sandbox, "_restore_uploads",
                            lambda: self.events.append(("step", "uploads")))
        monkeypatch.setattr(sandbox.subprocess, "run",
                            lambda args, **kw: self.events.append(("run", list(args))))
        monkeypatch.setattr(sandbox.time, "sleep", lambda seconds: None)

        def _fetch(url):
            self.asked.append(url)
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(sandbox, "_fetch_health", _fetch)

    @property
    def scripts(self) -> list[str]:
        return [what for kind, what in self.events if kind == "script"]

    @property
    def statements(self) -> list[str]:
        return [what for kind, what in self.events if kind == "sql"]

    @property
    def lines(self) -> str:
        return self.log.read_text(encoding="utf-8") if self.log.exists() else ""

    @property
    def said(self) -> list[str]:
        return [line.split("  ", 1)[1] for line in self.lines.splitlines()]


TRUNCATE = ("set foreign_key_checks=0; truncate table `c_newer`; truncate table `job`; "
            "set foreign_key_checks=1;")
RESTORE = [
    ("run", ["docker", "stop", "espocrm-daemon"]),
    ("sql", TRUNCATE),
    ("step", "import"),
    ("step", "uploads"),
    ("run", ["docker", "exec", "-u", "www-data", "espocrm", "php", "command.php", "rebuild"]),
    ("run", ["docker", "exec", "-u", "www-data", "espocrm", "php", "command.php", "clear-cache"]),
    ("run", ["docker", "start", "espocrm-daemon"]),
]


def test_without_the_option_the_statements_are_what_they_were(tmp_path, monkeypatch):
    """Exactly the commands and statements the script issued before this task,
    in the same order, and the same lines in the log: nothing about a shift."""
    (tmp_path / "plain").mkdir()
    server = _Server(tmp_path / "plain", monkeypatch)
    assert sandbox.cmd_reset(True) == 0
    assert server.events == RESTORE
    assert server.said == [
        "reset: baseline of 2026-12-08_024617, 5 record tables",
        "reset: 1 table(s) newer than the baseline will be truncated: c_newer",
        "reset: pausing the EspoCRM daemon",
        "reset: truncated 1 post-baseline and 1 runtime table(s)",
        "reset: importing the golden record tables",
        "reset: restoring attachment files",
        "reset: rebuilding (schema re-derives from the live custom metadata)",
        "reset: daemon resumed",
        "reset: complete",
    ]
    # The dry run: no statement at all.
    (tmp_path / "dry").mkdir()
    dry = _Server(tmp_path / "dry", monkeypatch)
    assert sandbox.cmd_reset(False) == 0
    assert dry.events == [] and "shift" not in dry.lines


def test_the_shift_runs_once_after_the_restore(tmp_path, monkeypatch):
    server = _Server(tmp_path, monkeypatch)                 # eight days on: one week
    assert sandbox.cmd_reset(True, True) == 0
    kinds = [kind for kind, _what in server.events]
    # Everything the plain restore does, in the same order, then the shift,
    # then the daemon is started again.
    assert server.events[:6] == RESTORE[:6] and server.events[-1] == RESTORE[-1]
    assert kinds[6:-1] == ["sql", "script"]
    assert "information_schema.columns" in server.events[6][1]
    assert len(server.scripts) == 1
    assert server.scripts[0] == sandbox.shift_statement(sandbox.shift_plan(COLUMNS, RESTORED), 1)
    assert "date shift: 1 whole week(s) since the capture of 2026-12-08_024617, 7 day(s)" \
        in server.lines
    assert "date shift: c_session: date_start, date_end" in server.lines
    assert "date shift: left contact.c_birthday alone: on the leave-alone list" in server.lines
    assert "moved 5 column(s) in 4 table(s) forward by 7 day(s)" in server.lines
    assert server.said[-1] == "reset: complete"


def test_a_second_run_restores_before_it_shifts_again(tmp_path, monkeypatch):
    """Each run imports the baseline first, so two runs leave the dates one
    week on, never two."""
    server = _Server(tmp_path, monkeypatch)
    assert sandbox.cmd_reset(True, True) == 0 and sandbox.cmd_reset(True, True) == 0
    order = [what if kind == "step" else kind for kind, what in server.events
             if kind == "script" or what == "import"]
    assert order == ["import", "script", "import", "script"]
    assert server.scripts[0] == server.scripts[1] and "interval 14" not in server.scripts[1]


def test_in_the_first_week_no_date_changes_and_no_statement_is_added(tmp_path, monkeypatch):
    server = _Server(tmp_path, monkeypatch, now=CAPTURE + dt.timedelta(days=6, hours=23))
    assert sandbox.cmd_reset(True, True) == 0
    assert server.events == RESTORE
    assert "date shift: 0 weeks: no date changed" in server.lines
    assert server.said[-1] == "reset: complete"


def test_a_forced_number_of_weeks(tmp_path, monkeypatch):
    server = _Server(tmp_path, monkeypatch, now=CAPTURE)    # the clock says zero
    assert sandbox.cmd_reset(True, True, 3) == 0
    assert server.scripts[0].count("interval 21 day") == 5
    assert "FORCED to 3 week(s), 21 day(s)" in server.lines


@pytest.mark.parametrize("weeks", [-1, 521, 5200])
def test_a_forced_number_out_of_range_shifts_nothing(tmp_path, monkeypatch, weeks):
    server = _Server(tmp_path, monkeypatch)
    assert sandbox.cmd_reset(True, True, weeks) == 1
    assert server.events == RESTORE                         # restored, not shifted
    assert "date shift: NOT POSSIBLE" in server.lines
    assert "the dates were NOT shifted" in server.said[-1]


@pytest.mark.parametrize("captured, now", [
    ("not-a-time", CAPTURE),
    (CAPTURED, CAPTURE - dt.timedelta(days=1)),             # the clock is behind the capture
    (CAPTURED, CAPTURE + dt.timedelta(weeks=600)),          # more than ten years on
])
def test_weeks_that_cannot_be_settled_restore_and_shift_nothing(tmp_path, monkeypatch,
                                                                captured, now):
    server = _Server(tmp_path, monkeypatch, captured=captured, now=now)
    assert sandbox.cmd_reset(True, True) == 1
    assert server.events == RESTORE
    # Said before anything changed.
    said = server.said
    assert said.index(next(s for s in said if "NOT POSSIBLE" in s)) < \
        said.index("reset: pausing the EspoCRM daemon")
    assert "the dates were NOT shifted" in said[-1]


def _hold(in_force, through=None) -> bytes:
    return json.dumps({"status": "ok", "resetHold": {"inForce": in_force,
                                                     "through": through}}).encode()


@pytest.mark.parametrize("answer, code", [
    (_hold(True, "2999-01-01"), 0),                         # held
    (OSError("connection refused"), 1),                     # no answer
    (b"<html>502</html>", 1),                               # an answer that cannot be read
])
def test_a_held_or_skipped_night_shifts_nothing(tmp_path, monkeypatch, answer, code):
    server = _Server(tmp_path, monkeypatch, site_url=ASSOCIATION, answer=answer)
    assert sandbox.cmd_reset(True, True, 2) == code
    assert server.events == [] and server.asked
    assert "date shift" not in server.lines and "Nothing done." in server.lines


def test_the_file_on_the_server_holds_the_shift_too(tmp_path, monkeypatch):
    server = _Server(tmp_path, monkeypatch)
    (tmp_path / ".sandbox-hold").write_text("")
    assert sandbox.cmd_reset(True, True, 2) == 0
    assert server.events == [] and "date shift" not in server.lines


def test_the_association_is_restored_and_shifted_when_no_hold_is_in_force(tmp_path, monkeypatch):
    server = _Server(tmp_path, monkeypatch, site_url=ASSOCIATION, answer=_hold(False))
    assert sandbox.cmd_reset(True, True) == 0
    assert len(server.scripts) == 1 and server.said[-1] == "reset: complete"


def test_a_failure_in_the_shift_is_logged_and_ends_with_status_1(tmp_path, monkeypatch):
    message = "ERROR 1205 (HY000) at line 5: Lock wait timeout exceeded"
    server = _Server(tmp_path, monkeypatch, fail_script=message)
    assert sandbox.cmd_reset(True, True) == 1
    # The restore finished and the daemon was started again.
    assert server.events[:6] == RESTORE[:6] and server.events[-1] == RESTORE[-1]
    assert f"date shift: FAILED — ERROR: the database refused a statement: {message}" \
        in server.lines
    assert "one transaction, so no date was shifted" in server.lines
    said = server.said
    assert said[-2] == "reset: daemon resumed"
    assert said[-1].startswith("reset: complete, but the dates were NOT shifted")
    assert "moved" not in server.lines


def test_a_table_that_is_not_transactional_stops_the_shift_at_the_reset(tmp_path, monkeypatch):
    columns = [c for c in COLUMNS if c[0] != "account"] + [
        ("account", "created_at", "datetime", "", "MyISAM")]
    server = _Server(tmp_path, monkeypatch, columns=columns)
    assert sandbox.cmd_reset(True, True) == 1
    assert server.scripts == []
    assert "REFUSED" in server.lines and "account" in server.lines


def test_a_table_named_in_the_manifest_but_not_in_the_dump_is_not_shifted(tmp_path, monkeypatch):
    """Such a table is not re-made by the import, so a shift would move it
    further every night."""
    server = _Server(tmp_path, monkeypatch, dumped=("contact", "c_session"))
    assert sandbox.cmd_reset(True, True) == 0
    assert "update `account`" not in server.scripts[0]
    assert "update `contact`" in server.scripts[0]
    assert "not in the dump and are not shifted: account, c_client_profile, c_network_standard" \
        in server.lines


def test_the_dry_run_prints_the_weeks_and_each_column_and_changes_nothing(tmp_path, monkeypatch):
    server = _Server(tmp_path, monkeypatch, now=CAPTURE + dt.timedelta(days=15))
    assert sandbox.cmd_reset(False, True) == 0
    # One statement, a select of the database's description of its columns.
    assert [kind for kind, _what in server.events] == ["sql"]
    assert server.statements[0].lstrip().lower().startswith("select ")
    assert "date shift: 2 whole week(s) since the capture of 2026-12-08_024617, 14 day(s)" \
        in server.lines
    for column in ("account.created_at", "c_client_profile.go_to_market_date",
                   "c_session.date_start", "c_session.date_end", "contact.created_at"):
        assert f"date shift: would shift {column}" in server.lines
    assert "would leave contact.c_birthday alone: on the leave-alone list" in server.lines
    assert "would leave c_network_standard.applied_at alone" in server.lines
    assert "would move 5 column(s) in 4 table(s) by 14 day(s); 4 column(s) left alone" \
        in server.lines
    assert server.said[-1] == "reset: DRY RUN — nothing changed. Re-run with --apply."


def test_the_dry_run_says_when_the_weeks_cannot_be_settled(tmp_path, monkeypatch):
    server = _Server(tmp_path, monkeypatch, captured="soon")
    assert sandbox.cmd_reset(False, True) == 0
    assert server.events == [] and "date shift: NOT POSSIBLE" in server.lines


def test_the_dry_run_of_a_forced_shift_and_of_the_first_week(tmp_path, monkeypatch):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    forced = _Server(tmp_path / "a", monkeypatch)
    assert sandbox.cmd_reset(False, True, 1) == 0
    assert "FORCED to 1 week(s), 7 day(s)" in forced.lines and forced.scripts == []
    first = _Server(tmp_path / "b", monkeypatch, now=CAPTURE + dt.timedelta(days=2))
    assert sandbox.cmd_reset(False, True) == 0
    assert "0 weeks: with --apply no date would change" in first.lines


# ---------------------------------------------------------------------------
# the command line
# ---------------------------------------------------------------------------

def _main(monkeypatch, *argv):
    calls = []
    monkeypatch.setattr(sandbox, "cmd_reset", lambda *a: calls.append(("reset", a)) or 0)
    monkeypatch.setitem(sandbox.COMMANDS, "status", lambda *a: calls.append(("status", a)) or 0)
    monkeypatch.setattr(sandbox.sys, "argv", ["reset_crm_sandbox.py", *argv])
    return sandbox.main(), calls


def test_the_command_line_passes_the_options_to_reset_only(monkeypatch):
    assert _main(monkeypatch, "reset") == (0, [("reset", (False, False, None))])
    assert _main(monkeypatch, "reset", "--apply") == (0, [("reset", (True, False, None))])
    assert _main(monkeypatch, "reset", "--apply", "--shift-dates") == \
        (0, [("reset", (True, True, None))])
    assert _main(monkeypatch, "reset", "--shift-dates", "--shift-weeks", "1") == \
        (0, [("reset", (False, True, 1))])
    assert _main(monkeypatch, "status") == (0, [("status", (False,))])


@pytest.mark.parametrize("argv", [
    ("reset", "--shift-weeks", "1"),                        # the number without the option
    ("reset", "--shift-dates", "--shift-weeks", "-1"),
    ("reset", "--shift-dates", "--shift-weeks", "521"),
    ("reset", "--shift-dates", "--shift-weeks", "two"),
    ("status", "--shift-dates"),
    ("baseline", "--apply", "--shift-dates"),
    ("purge-deleted", "--shift-dates", "--shift-weeks", "1"),
])
def test_the_command_line_refuses_a_misplaced_option(monkeypatch, argv):
    with pytest.raises(SystemExit) as excinfo:
        _main(monkeypatch, *argv)
    assert excinfo.value.code == 2


def test_the_script_is_valid_python_3_10_and_closes_standard_input():
    import ast

    source = SCRIPT.read_text(encoding="utf-8")
    ast.parse(source, feature_version=(3, 10))
    # The one statement sent through standard input gets a pipe of its own.
    assert source.count("input=statement") == 1 and source.count("stdin=subprocess.DEVNULL") == 1


# ---------------------------------------------------------------------------
# the whole reset against a throwaway database (asked for by name)
# ---------------------------------------------------------------------------

IMAGE = "mariadb:11.4"


def _docker(*args, **kw):
    return subprocess.run(["docker", *args], capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, check=False, **kw)


def _throwaway_database_reason() -> str:
    if os.environ.get("CBM_SHIFT_DB_TEST") != "1":
        return "runs only when asked: set CBM_SHIFT_DB_TEST=1"
    if not shutil.which("docker"):
        return "docker is not on this computer"
    if _docker("image", "inspect", IMAGE).returncode != 0:
        return f"the image {IMAGE} is not on this computer, and this test never pulls one"
    return ""


@pytest.fixture
def database(tmp_path, monkeypatch):
    """A MariaDB of invented rows in a container with no network, removed after."""
    reason = _throwaway_database_reason()
    if reason:
        pytest.skip(reason)
    name = f"cbm142-shift-test-{os.getpid()}-{secrets.token_hex(3)}"
    password = secrets.token_hex(12)
    started = _docker("run", "-d", "--rm", "--network", "none", "--name", name,
                      "-e", f"MARIADB_ROOT_PASSWORD={password}",
                      "-e", f"MARIADB_DATABASE={sandbox.DB_NAME}", IMAGE)
    assert started.returncode == 0, started.stderr
    try:
        deadline = time.monotonic() + 120
        while True:
            logs = _docker("logs", name)
            ready = "Ready for start up" in (logs.stdout + logs.stderr)
            probe = _docker("exec", "-e", f"MYSQL_PWD={password}", name, "mariadb", "-uroot",
                            "-N", "-B", sandbox.DB_NAME, "-e", "select 1;")
            if ready and probe.returncode == 0:
                break
            assert time.monotonic() < deadline, "the throwaway database did not start"
            time.sleep(1)
        (tmp_path / "docker-compose.yml").write_text(
            "services:\n  espocrm-db:\n    environment:\n"
            "      MARIADB_ROOT_PASSWORD: not-read-by-the-test\n"
            f'  espocrm:\n    environment:\n      ESPOCRM_CONFIG_SITE_URL: "{CRM_TEST}"\n')
        upload = tmp_path / "data" / "espocrm" / "data" / "upload"
        upload.mkdir(parents=True)
        (upload / "invented-attachment").write_text("invented")
        monkeypatch.setattr(sandbox, "HOME", tmp_path)
        monkeypatch.setattr(sandbox, "GOLDEN", tmp_path / "golden")
        monkeypatch.setattr(sandbox, "HOLD", tmp_path / ".sandbox-hold")
        monkeypatch.setattr(sandbox, "LOG", tmp_path / "reset.log")
        monkeypatch.setattr(sandbox, "DB_CONTAINER", name)
        monkeypatch.setattr(sandbox, "DB_PASSWORD", password, raising=False)
        # No CRM here: the rebuild and the daemon name containers that do not exist.
        monkeypatch.setattr(sandbox, "APP_CONTAINER", f"{name}-no-app")
        monkeypatch.setattr(sandbox, "DAEMON_CONTAINER", f"{name}-no-daemon")
        yield tmp_path
    finally:
        _docker("rm", "-f", name)


def _read(statement: str) -> list[list[str]]:
    return [line.split("\t") for line in sandbox.sql(statement).splitlines()]


SNAPSHOT = (
    "select 'contact', id, c_birthday, c_birth_seen, created_at, modified_at from contact "
    "union all select 'session', id, date_start, date_end, created_at, null from c_session "
    "union all select 'engagement', id, engagement_start_date, hold_end_date, close_date, null "
    "from c_engagement "
    "union all select 'profile', id, formation_date, go_to_market_date, null, null "
    "from c_client_profile "
    "union all select 'standard', id, applied_at, created_at, null, null from c_network_standard "
    "union all select 'guard', id, d, null, null, null from zz_guard "
    "union all select 'template', id, created_at, null, null, null from email_template "
    "order by 1, 2;"
)


def test_the_whole_reset_against_a_throwaway_database(database, monkeypatch):
    """Baseline, restore and shift by the real script on a real MariaDB."""
    today = dt.date.today()
    limit = today + dt.timedelta(days=10)       # one week fits under it, two do not
    sandbox.sql(f"""
        create table contact (id int primary key, name varchar(60), c_birthday date,
            c_birth_seen timestamp not null default current_timestamp
                on update current_timestamp,
            created_at datetime, modified_at datetime null);
        create table c_session (id int primary key, date_start datetime, date_end datetime,
            created_at datetime);
        create table c_engagement (id int primary key, engagement_start_date date null,
            hold_end_date date null, close_date date null);
        create table c_client_profile (id int primary key, formation_date date,
            go_to_market_date date null);
        create table c_network_standard (id int primary key, applied_at datetime,
            created_at datetime);
        create table zz_guard (id int primary key, d date,
            constraint not_far check (d < '{limit.isoformat()}'));
        create table email_template (id int primary key, created_at datetime);
        create table job (id int primary key, execute_time datetime);
        insert into contact values
            (1, 'Invented One', '1962-04-17', '2020-01-01 00:00:00',
             '2026-11-02 14:30:00', '2026-12-01 09:15:00'),
            (2, 'Invented Two', null, '2020-01-01 00:00:00', '2026-11-03 10:00:00', null);
        insert into c_session values
            (1, '2026-12-17 15:00:00', '2026-12-17 16:00:00', '2026-11-20 12:00:00'),
            (2, '2026-11-08 05:30:00', '2026-11-08 06:30:00', '2026-11-01 12:00:00');
        insert into c_engagement values
            (1, '2026-11-29', null, null), (2, '2024-02-29', '9999-12-28', '2026-12-31'),
            (3, '9999-12-24', '9999-12-25', null);
        insert into c_client_profile values (1, '2019-03-11', '2027-03-01');
        insert into c_network_standard values (1, '2026-10-01 12:00:00', '2026-10-01 12:00:00');
        insert into zz_guard values (1, '{today.isoformat()}');
        insert into email_template values (1, '2026-09-09 09:09:09');
        insert into job values (1, '2026-12-01 00:00:00');
    """, script=True)
    captured = _read(SNAPSHOT)
    assert sandbox.cmd_baseline(True) == 0

    def spoil():
        sandbox.sql("""
            update contact set name = 'Changed by a trainee', created_at = '2001-01-01 00:00:00';
            insert into c_session values (3, '2027-01-05 15:00:00', '2027-01-05 16:00:00',
                '2026-12-16 12:00:00');
            delete from c_engagement where id = 1;
            create table if not exists c_newer (id int primary key, due_date date);
            insert into c_newer values (1, '2026-12-25') on duplicate key update id = id;
            insert into job values (2, '2026-12-16 00:00:00') on duplicate key update id = id;
        """, script=True)

    def moved(value: str, days: int) -> str:
        if " " in value:
            stamp = dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S") + dt.timedelta(days=days)
            return stamp.strftime("%Y-%m-%d %H:%M:%S")
        return (dt.date.fromisoformat(value) + dt.timedelta(days=days)).isoformat()

    def expected(days: int) -> list[list[str]]:
        """The capture's rows with every shifted column moved by ``days``."""
        shifted = {"contact": [4, 5], "session": [2, 3, 4], "engagement": [2, 3, 4],
                   "profile": [3], "guard": [2]}
        rows = []
        for row in captured:
            row = list(row)
            for index in shifted.get(row[0], []):
                # Null stays null; a date too late for the addition stays as it is.
                if row[index] != "NULL" and row[index] < "9999-12-25":
                    row[index] = moved(row[index], days)
            rows.append(row)
        return rows

    # 1. Without the option: the capture's rows, to the second.
    spoil()
    assert sandbox.cmd_reset(True) == 0
    assert _read(SNAPSHOT) == captured
    assert _read("select count(*) from c_newer;") == [["0"]]
    assert _read("select count(*) from job;") == [["0"]]

    # 2. The clock says zero weeks (captured a moment ago): nothing moves.
    spoil()
    assert sandbox.cmd_reset(True, True) == 0
    assert _read(SNAPSHOT) == captured

    # 3. One week, forced: seven days on every date and date-and-time, the
    #    listed columns and the kept table untouched, nulls still null, the
    #    date past the year 9999 kept, the re-stamped column not re-stamped.
    spoil()
    assert sandbox.cmd_reset(True, True, 1) == 0
    week = _read(SNAPSHOT)
    assert week == expected(7) and week != captured
    # (The snapshot is one union, so the database shows a date as midnight.)
    by_kind = {(row[0], row[1]): [v.replace(" 00:00:00", "") for v in row] for row in week}
    assert by_kind[("contact", "1")][2:4] == ["1962-04-17", "2020-01-01"]
    assert by_kind[("contact", "1")][4] == "2026-11-09 14:30:00"
    assert by_kind[("contact", "2")][5] == "NULL"
    assert by_kind[("session", "1")][2:4] == ["2026-12-24 15:00:00", "2026-12-24 16:00:00"]
    assert by_kind[("engagement", "2")][2:5] == ["2024-03-07", "9999-12-28", "2027-01-07"]
    assert by_kind[("engagement", "3")][2:5] == ["9999-12-31", "9999-12-25", "NULL"]
    assert by_kind[("profile", "1")][2:4] == ["2019-03-11", "2027-03-08"]
    assert by_kind[("standard", "1")][2:4] == ["2026-10-01 12:00:00", "2026-10-01 12:00:00"]
    assert by_kind[("template", "1")][2] == "2026-09-09 09:09:09"

    # 4. The same run again: still one week on, never two.
    assert sandbox.cmd_reset(True, True, 1) == 0
    assert _read(SNAPSHOT) == expected(7)

    # 5. The clock, eight days after the capture, says one week by itself.
    real_now = sandbox._now
    monkeypatch.setattr(sandbox, "_now", lambda: real_now() + dt.timedelta(days=8))
    assert sandbox.cmd_reset(True, True) == 0
    assert _read(SNAPSHOT) == expected(7)
    monkeypatch.setattr(sandbox, "_now", real_now)

    # 6. A failure half-way: two weeks break the guard table's rule, the last
    #    table updated.  No date moved in ANY table; status 1; the log says so.
    assert sandbox.cmd_reset(True, True, 2) == 1
    assert _read(SNAPSHOT) == captured
    log = (database / "reset.log").read_text(encoding="utf-8")
    assert "date shift: FAILED" in log and "no date was shifted" in log
    assert "update `" not in log                 # the database's ERROR line only
    assert "the dates were NOT shifted" in log.splitlines()[-1]
    assert sandbox.DB_PASSWORD not in log and "MYSQL_PWD" not in log

    # 7. The dry run with the option reads and changes nothing.
    before = _read(SNAPSHOT)
    assert sandbox.cmd_reset(False, True, 1) == 0
    assert _read(SNAPSHOT) == before
    log = (database / "reset.log").read_text(encoding="utf-8")
    assert "would shift c_session.date_start" in log
    assert "would leave contact.c_birthday alone" in log
    assert "would leave contact.c_birth_seen alone: its name says it is a date of birth" in log

    # 8. Back to the plain reset: the capture's rows again.
    assert sandbox.cmd_reset(True) == 0
    assert _read(SNAPSHOT) == captured
