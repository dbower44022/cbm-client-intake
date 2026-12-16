"""Restore a training CRM (crm-test, or the Association's) to its golden baseline.

crm-test doubles as CBM's training sandbox, so it has to come back pristine
every morning WITHOUT throwing away the two other jobs that instance does:
the CRM team edits its schema under the live app, and it is the only
pre-production review gate this project has.

Both survive because of where EspoCRM keeps things:

* **Entity Manager output is FILES**, under
  ``data/espocrm/custom/Espo/Custom/Resources/`` (entityDefs, layouts,
  aclDefs, scopes, formula...).  This script never touches them.  It restores
  the record tables and then runs ``rebuild``, so the schema re-derives from
  whatever metadata is live at that moment — a field the CRM team adds at 3pm
  still exists at 00:05, with its data cleared, which is what a sandbox wants.
* **Config and identity are DB ROWS.**  Those are the ``KEEP_TABLES`` below:
  roles, teams, email templates, scheduled jobs, portals, reports, workflow
  definitions and — critically — the Google/mailbox credentials
  (``integration``, ``external_account``, ``o_auth_*``, ``app_secret``,
  ``inbound_email``).  Everything else resets.

The list is deliberately KEEP-by-exception: a new custom entity from the CRM
team is not in ``KEEP_TABLES``, so it is correctly treated as records with no
one having to remember to update anything.

Every reset table is restored from ONE atomic dump, so cross-table consistency
(``user`` ↔ ``entity_email_address`` ↔ ``email_address`` ...) always holds.

This covers the CRM half only.  The app's own Postgres — the /ops queue,
record comments, the Drive index — resets in step on the worker side, which
keeps that logic in the repo where migrations can evolve it.  See
``SANDBOX-RESET.md``.

Runs ON THE DROPLET (stdlib only, Python 3.10, no venv).  Refuses to run
against anything whose site URL is not crm-test or the Business Mentors
Association's CRM (Association rulings 15 and 77; ``ALLOWED_SITE_HOSTS``).
The attachment folder is read from the server's own ``docker-compose.yml``,
because the two servers mount it differently (``data_dir``).

    python3 reset_crm_sandbox.py status
    python3 reset_crm_sandbox.py baseline --apply    # capture the golden state
    python3 reset_crm_sandbox.py reset               # dry run — says what it would do
    python3 reset_crm_sandbox.py reset --apply       # what cron runs
    python3 reset_crm_sandbox.py reset --shift-dates           # dry run, with the shift
    python3 reset_crm_sandbox.py reset --apply --shift-dates   # the Association's cron line

A ``.sandbox-hold`` file in the EspoCRM home directory skips that night's
reset, for when someone is mid-review and wants their state to survive.

Where the CRM has an application health address in ``HEALTH_URLS`` (the
Association's only), ``reset --apply`` first asks the application whether a
hold is set in System Settings ("Hold the nightly reset through", topic 142,
ruling AB4).  It restores only when the application answers that no hold is
in force.  A hold, no answer, or an answer that cannot be read: it logs that
and does nothing.  A CRM with no entry there (crm-test) is never asked.

``reset --shift-dates`` (topic 142, ruling AB7) moves the restored records'
dates forward, after the restore, by the WHOLE WEEKS passed since the
baseline was captured, so the training data stays as far from today as it was
from the capture day and no weekday ever changes.  Without the option nothing
is shifted and no extra statement is issued.  The rules are beside
``SHIFT_LEAVE_COLUMNS`` below; the list Doug reviewed is
``prds/142-association-baseline/date-shift-columns.md``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

HOME = Path("/var/www/espocrm")
GOLDEN = Path("/var/lib/cbm-sandbox/golden")
LOG = Path("/var/log/cbm-sandbox-reset.log")
HOLD = HOME / ".sandbox-hold"

DB_CONTAINER = "espocrm-db"
APP_CONTAINER = "espocrm"
DAEMON_CONTAINER = "espocrm-daemon"
DB_NAME = "espocrm"

# Guard: this script must never be pointed at production.
REQUIRED_SITE_URL_MARKER = "crm-test"
#: The other training CRM, matched by exact host name (Association ruling 77:
#: it holds invented training data; 11-12-26).
ALLOWED_SITE_HOSTS = frozenset({"crm.businessmentorsassociation.org"})

#: CRM host -> the health address of the application that serves that CRM.
#: A fixed map in the code, on purpose: nothing on the server and no argument
#: can point the question somewhere else. A CRM listed here is restored only
#: after its application has answered that no hold is in force (topic 142,
#: ruling AB4). crm-test is deliberately absent: its reset is as it always was.
HEALTH_URLS = {
    "crm.businessmentorsassociation.org":
        "https://apps.businessmentorsassociation.org/healthz",
}
#: Each try waits this long for the application; a reset tries this many times,
#: this far apart, so one dropped connection does not cost a night's restore.
HEALTH_TIMEOUT_SECONDS = 20
HEALTH_ATTEMPTS = 3
HEALTH_PAUSE_SECONDS = 20

#: What asking the application can come to.
HOLD_NOT_ASKED = "not-asked"   # no health address for this CRM
HOLD_CLEAR = "clear"           # the application answered: no hold in force
HOLD_HELD = "held"             # the application answered: a hold is in force
HOLD_UNKNOWN = "unknown"       # no answer, or an answer that cannot be read

#: Runtime noise: never captured into the baseline, TRUNCATED on every reset.
#: Distinct from KEEP_TABLES, which is left untouched — these are emptied.
#:
#: Found the hard way (2026-08-22): the first baseline was 62 MB compressed and
#: 660 MB raw, of which `job` was 314 MB, `auth_log_record` 190 MB and
#: `scheduled_job_log_record` 159 MB. Beyond the waste, restoring `job` nightly
#: re-inserts old queued jobs for the EspoCRM daemon to pick up — a reset that
#: makes the CRM *do* things is not a reset. `auth_log_record` also carries the
#: login history of real people from before the sandbox was purged.
#:
#: The native `email` tables are here too: the app stores correspondence in
#: CConversation/CCommunication and never reads these, and their contents
#: predate the purge and cannot be inspected with the app's API key.
RUNTIME_TABLES: frozenset[str] = frozenset(
    {
        "job", "scheduled_job_log_record", "auth_log_record", "app_log_record",
        "action_history_record", "notification", "email_queue_item",
        "webhook_queue_item", "webhook_event_queue_item", "workflow_log_record",
        "bpmn_process", "bpmn_flow_node", "bpmn_user_task",
        "import", "import_entity", "import_error", "export", "mass_action",
        "auth_token", "two_factor_code", "password_change_request",
        "email", "email_user", "email_email_address", "email_email_account",
        "email_inbound_email",
    }
)

#: Tables that survive a reset — config, identity definitions and credentials.
#: Everything NOT listed here is record data and is restored from the golden
#: dump.  Grouped by why, because the "why" is what a future reader needs when
#: deciding where a new table belongs.
KEEP_TABLES = frozenset(
    {
        # --- access-control definitions (memberships reset with the users) ---
        "team", "role", "role_team", "portal", "portal_role", "portal_report",
        # --- authored artefacts staff/the CRM team build up over time ---
        "email_template", "email_template_category", "email_template_category_path",
        "template", "dashboard_template", "layout_record", "layout_set",
        "knowledge_base_article", "knowledge_base_article_knowledge_base_category",
        "knowledge_base_article_portal", "knowledge_base_category",
        "knowledge_base_category_path",
        "report", "report_category", "report_category_path", "report_filter",
        "report_panel", "report_target_list", "report_user",
        "workflow", "workflow_category", "workflow_category_path",
        "workflow_round_robin", "team_workflow",
        "bpmn_flowchart", "bpmn_flowchart_category", "bpmn_flowchart_category_path",
        "bpmn_signal_listener",
        "document_folder", "document_folder_path",
        "target_list_category", "target_list_category_path",
        # --- credentials and integration wiring: losing these breaks the app ---
        "authentication_provider", "integration", "external_account",
        "o_auth_provider", "o_auth_account", "app_secret", "extension",
        "inbound_email", "inbound_email_team", "email_account", "email_filter",
        "email_folder", "group_email_folder", "group_email_folder_team",
        "webhook",
        # --- instance-level reference data and bookkeeping ---
        "system_data", "next_number", "unique_id",
        "currency", "currency_record", "currency_record_rate", "address_country",
        "scheduled_job", "working_time_calendar",
        "working_time_calendar_working_time_range", "working_time_range",
    }
)

# --------------------------------------------------------------------------
# the date shift (``reset --shift-dates``; topic 142, ruling AB7)
# --------------------------------------------------------------------------
#
# WHAT IS SHIFTED.  Every column whose type, in the database's own description
# (``information_schema.columns``), is one of ``SHIFT_TYPES``, in every table
# that this run has just restored from the golden dump: a table named in the
# manifest AND found in the dump with its own ``DROP TABLE``.  System columns
# (``created_at``, ``modified_at``, ``stream_updated_at``) are shifted too: a
# uniform shift keeps every order between two dates of the restored records
# (a note is never written before its record, a session never ends before it
# starts), and leaving any column behind breaks one.
#
# WHAT IS NEVER SHIFTED.
#   * The columns and tables on the three lists below: dates that are facts
#     about the world, not parts of the training scenario.
#   * Tables the reset does not restore: the kept tables (roles, teams, email
#     templates, credentials), the runtime tables and the tables newer than the
#     baseline, which are empty after a restore anyway.
#   * A date held as text: inside a record's name, a note's body or a JSON
#     value.  Only real date columns move.
#   * A column the database computes (a generated column).
#
# A COLUMN THE CRM GAINS LATER is shifted, unless it is added to a list here
# (ruling AB7's accepted cost).  That is the safe default because the restore
# drops and re-makes each table from the baseline, so a newer column is EMPTY
# after every restore and shifting it changes nothing.  It holds a value only
# after a new baseline is captured, which is a deliberate step taken with the
# dry run in hand, and the dry run names every column it would shift.  The
# other default (shift only listed columns) would leave each new scenario date
# to age silently, the very fault the shift exists to cure.
#
# WHOLE WEEKS, COUNTED IN ELAPSED TIME: zero for the first seven days after
# the capture, then seven days, and so on.  So a date that was in the past at
# the capture is never in the future after the shift.  Date-and-time columns
# hold UTC and are moved by whole days in UTC, with no daylight-saving
# correction: a 10:00 AM Eastern session captured in winter shows as 11:00 AM
# Eastern while the clocks are on summer time, and returns to 10:00 AM in
# winter.  Correcting it would need one time zone for a CRM whose users have
# several, and would change the order of timestamps on the night of a change.
#
# ONE TRANSACTION.  All the updates are sent as one transaction, so a failure
# moves no date at all; the shift therefore refuses to start when a table it
# would change is not InnoDB.  It runs once per run, after the import, so the
# same restore is never shifted twice; a second run restores first.

#: Column types, as ``information_schema.columns.data_type`` names them.
SHIFT_TYPES = ("date", "datetime", "timestamp")

#: ``table.column`` never shifted: dates that are facts, not the scenario.
#: Reviewed by Doug in ``prds/142-association-baseline/date-shift-columns.md``.
SHIFT_LEAVE_COLUMNS = frozenset(
    {
        "contact.c_birthday",                # a person's date of birth
        "c_client_profile.formation_date",   # the day a business was formed
    }
)

#: Tables whose every date is left alone.
SHIFT_LEAVE_TABLES = frozenset(
    {
        # What configuration this CRM holds and when it was applied: a fact
        # about the server, read by the application's health address.
        "c_network_standard",
    }
)

#: A column whose name holds one of these is left alone in every table, so a
#: date of birth added to another record type later is safe without an edit.
SHIFT_LEAVE_NAME_PARTS = ("birth",)

#: The shift refuses a number of weeks above this (ten years): a typing slip,
#: or a server clock that is wrong.
SHIFT_MAX_WEEKS = 520

#: The manifest's ``captured`` stamp, written by ``cmd_baseline``.
CAPTURED_FORMAT = "%Y-%m-%d_%H%M%S"


# --------------------------------------------------------------------------
# plumbing
# --------------------------------------------------------------------------

def log(message: str) -> None:
    """Write to stdout and to the persistent reset log (cron's only witness)."""
    line = f"{dt.datetime.now().isoformat(timespec='seconds')}  {message}"
    print(line, flush=True)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass  # never let logging be the thing that fails a reset


def compose_value(key: str) -> str:
    """Read one value out of docker-compose.yml.

    The MariaDB root password lives there; this is how the script gets it
    without a second copy of the secret on disk.  It is passed to the client
    through ``MYSQL_PWD`` and never appears in a command line or the log.
    """
    for raw in (HOME / "docker-compose.yml").read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if stripped.startswith(f"{key}:"):
            return stripped.split(":", 1)[1].strip().strip('"').strip("'")
    raise SystemExit(f"ERROR: {key} not found in docker-compose.yml")


def sql(statement: str, *, script: bool = False) -> str:
    """Run one statement as root and return raw tab-separated output.

    ``script=True`` sends the text through standard input in place of the
    command line, for a text too long for one argument (the date shift's one
    transaction).  The client stops at the first statement the database
    refuses, and the closed connection rolls an open transaction back.

    A statement the database refuses ends the script with the DATABASE'S OWN
    message and nothing else. The command line is never printed: it carries
    the root password (``MYSQL_PWD=...``), and the exception ``check=True``
    used to raise printed all of it (12-16-26; topic 142, ruling AB8).
    """
    if script:
        # ``input`` gives the client a pipe that is closed after the text, so
        # it never reads the caller's own standard input.
        proc = subprocess.run(
            ["docker", "exec", "-i", "-e", f"MYSQL_PWD={DB_PASSWORD}", DB_CONTAINER,
             "mariadb", "-uroot", "-N", "-B", DB_NAME],
            capture_output=True, text=True, check=False, input=statement,
        )
    else:
        proc = subprocess.run(
            ["docker", "exec", "-e", f"MYSQL_PWD={DB_PASSWORD}", DB_CONTAINER,
             "mariadb", "-uroot", "-N", "-B", DB_NAME, "-e", statement],
            capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL,
        )
    if proc.returncode != 0:
        message = (proc.stderr or "").strip() or f"exit status {proc.returncode}, no message"
        if DB_PASSWORD:
            message = message.replace(DB_PASSWORD, "***")
        # ``from None``: no chained traceback, so nothing else is printed.
        raise SystemExit(f"ERROR: the database refused a statement: {message}") from None
    return proc.stdout


def live_tables() -> set[str]:
    out = sql(
        "select table_name from information_schema.tables "
        f"where table_schema='{DB_NAME}';"
    )
    return {line.strip() for line in out.splitlines() if line.strip()}


def guard_not_production() -> None:
    """Refuse to run anywhere the site URL is not a training CRM."""
    site_url = compose_value("ESPOCRM_CONFIG_SITE_URL")
    host = (urlparse(site_url).hostname or "").lower()
    if REQUIRED_SITE_URL_MARKER not in site_url and host not in ALLOWED_SITE_HOSTS:
        raise SystemExit(
            f"REFUSING: site URL {site_url!r} is not a training CRM (crm-test or "
            f"{', '.join(sorted(ALLOWED_SITE_HOSTS))}). This script only resets those."
        )


def _fetch_health(url: str) -> bytes:
    """One GET of the application's health address. Raises on any failure,
    an answer that is not HTTP 200 included."""
    request = urllib.request.Request(url, headers={"User-Agent": "cbm-sandbox-reset"})
    with urllib.request.urlopen(request, timeout=HEALTH_TIMEOUT_SECONDS) as response:
        if response.status != 200:
            raise OSError(f"HTTP {response.status}")
        if urlparse(response.geturl()).hostname != urlparse(url).hostname:
            raise OSError("the answer came from another host")
        return response.read(1_000_000)


def _read_hold(raw: bytes, today: dt.date) -> tuple[str, str]:
    """Read the application's answer. Anything but a plain "no hold" holds.

    The answer must be JSON with ``resetHold: {"inForce": false, ...}`` to
    count as clear. An application too old to report the hold, or one that
    does not count this CRM as a sandbox, sends no ``resetHold``: unknown.
    """
    try:
        body = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return HOLD_UNKNOWN, "the application's answer is not JSON"
    hold = body.get("resetHold") if isinstance(body, dict) else None
    if not isinstance(hold, dict):
        return HOLD_UNKNOWN, "the application's answer says nothing about a hold"
    in_force, through = hold.get("inForce"), hold.get("through")
    if in_force is True:
        return HOLD_HELD, f"hold in force through {through or 'a date that cannot be read'}"
    if in_force is not False:
        return HOLD_UNKNOWN, "the application's answer about the hold cannot be read"
    if through is not None:
        # "Not in force" with a date: believe it only if this server's own
        # clock (UTC) agrees the date has passed.
        try:
            passed = dt.date.fromisoformat(str(through)) < today
        except ValueError:
            passed = False
        if not passed:
            return HOLD_UNKNOWN, (f"the application says no hold is in force, but names "
                                  f"{through}, which has not passed on this server's clock")
        return HOLD_CLEAR, f"no hold in force (the last one ended {through})"
    return HOLD_CLEAR, "no hold in force"


def application_hold(attempts: int = HEALTH_ATTEMPTS) -> tuple[str, str]:
    """Ask the application whether the nightly reset is on hold.

    Returns ``(state, words)``. Only ``HOLD_CLEAR`` and ``HOLD_NOT_ASKED``
    let a reset go on. No answer is tried again, up to ``attempts`` times; an
    answer that was received is final, whatever it says.
    """
    site_url = compose_value("ESPOCRM_CONFIG_SITE_URL")
    host = (urlparse(site_url).hostname or "").lower()
    url = HEALTH_URLS.get(host)
    if url is None:
        return HOLD_NOT_ASKED, "no application health address for this CRM; not asked"
    problem = "no try was made"
    for attempt in range(max(1, attempts)):
        if attempt:
            time.sleep(HEALTH_PAUSE_SECONDS)
        try:
            raw = _fetch_health(url)
        except Exception as exc:  # noqa: BLE001 - any failure is "no answer"
            problem = f"no answer from {url} ({type(exc).__name__}: {exc})"
            continue
        return _read_hold(raw, dt.datetime.now(dt.timezone.utc).date())
    return HOLD_UNKNOWN, problem


def data_dir() -> Path:
    """The host folder EspoCRM's ``data`` lives in, read from the compose file.

    crm-test mounts ``./data/espocrm`` on ``/var/www/html``; the Association's
    server (built by CRMBuilder, EspoCRM 10) mounts
    ``./data/espocrm/persistent/data`` on ``/var/www/html/data``. A hard-coded
    path would archive an empty folder there and restore no attachments.
    """
    html = None
    for raw in (HOME / "docker-compose.yml").read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line.startswith("- ./"):
            continue
        host_side, _, container_side = line[2:].partition(":")
        container_side = container_side.split(":")[0].rstrip("/")
        if container_side == "/var/www/html/data":
            return HOME / host_side[2:]
        if container_side == "/var/www/html" and html is None:
            html = HOME / host_side[2:] / "data"
    return html or HOME / "data" / "espocrm" / "data"


# --------------------------------------------------------------------------
# baseline
# --------------------------------------------------------------------------

def cmd_baseline(apply: bool) -> int:
    """Capture the golden state: the record tables, the config tables and the
    attachment files, plus a manifest describing what was taken.

    Deliberately manual.  Nothing re-baselines on a schedule, so a day's
    training mess can never be silently promoted into the pristine state.
    """
    guard_not_production()
    tables = live_tables()
    records = sorted(tables - KEEP_TABLES - RUNTIME_TABLES)
    config = sorted(tables & KEEP_TABLES)
    runtime = sorted(tables & RUNTIME_TABLES)
    upload = data_dir() / "upload"

    log(f"baseline: {len(records)} record tables, {len(config)} config tables, "
        f"{len(runtime)} runtime tables excluded")
    log(f"baseline: attachments from {upload}")
    if not apply:
        log("baseline: DRY RUN — nothing written. Re-run with --apply.")
        return 0

    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    GOLDEN.mkdir(parents=True, exist_ok=True)

    _dump(records, GOLDEN / "records.sql.gz", single_transaction=True)
    # Config is captured for disaster recovery only — a reset never restores it.
    _dump(config, GOLDEN / "config-reference.sql.gz", single_transaction=True)

    archive = GOLDEN / "upload.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        if upload.is_dir():
            tar.add(upload, arcname="upload")
    log(f"baseline: wrote {archive} ({archive.stat().st_size // 1024} KiB)")

    manifest = {
        "captured": stamp,
        "record_tables": records,
        "config_tables_excluded": config,
        "runtime_tables_excluded": runtime,
        "site_url": compose_value("ESPOCRM_CONFIG_SITE_URL"),
    }
    (GOLDEN / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log(f"baseline: captured at {stamp} -> {GOLDEN}")
    return 0


def _dump(tables: list[str], target: Path, *, single_transaction: bool) -> None:
    """mariadb-dump the named tables into a gzip file, atomically."""
    if not tables:
        log(f"dump: no tables for {target.name} — skipped")
        return
    args = ["docker", "exec", "-e", f"MYSQL_PWD={DB_PASSWORD}", DB_CONTAINER,
            "mariadb-dump", "-uroot", "--add-drop-table"]
    if single_transaction:
        args.append("--single-transaction")
    args += [DB_NAME, *tables]
    tmp = target.with_suffix(".part")
    with tmp.open("wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb") as gz:
        proc = subprocess.Popen(args, stdout=subprocess.PIPE)
        assert proc.stdout is not None
        shutil.copyfileobj(proc.stdout, gz)
        if proc.wait() != 0:
            tmp.unlink(missing_ok=True)
            raise SystemExit(f"ERROR: mariadb-dump failed for {target.name}")
    tmp.replace(target)
    log(f"dump: wrote {target.name} ({target.stat().st_size // 1024} KiB, {len(tables)} tables)")


# --------------------------------------------------------------------------
# reset
# --------------------------------------------------------------------------

def cmd_reset(apply: bool, shift_dates: bool = False, force_weeks: "int | None" = None) -> int:
    guard_not_production()

    if HOLD.exists():
        log(f"reset: HELD — {HOLD} exists. Nothing done.")
        return 0

    manifest_path = GOLDEN / "manifest.json"
    records_dump = GOLDEN / "records.sql.gz"
    if not manifest_path.exists() or not records_dump.exists():
        log(f"reset: no golden baseline in {GOLDEN}. Run 'baseline --apply' first.")
        return 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    golden_tables = set(manifest["record_tables"])
    tables = live_tables()

    # Entities the CRM team added since the baseline: not in the dump, so the
    # import cannot clear them. Truncate them instead — they hold records.
    newer = sorted((tables - KEEP_TABLES - RUNTIME_TABLES) - golden_tables)
    # Runtime tables are never in the dump, so the import cannot clear them.
    runtime = sorted(tables & RUNTIME_TABLES)
    # Entities removed since the baseline: the import recreates them. Harmless,
    # and a rebuild leaves them inert, but say so rather than doing it silently.
    stale = sorted(golden_tables - tables)

    log(f"reset: baseline of {manifest['captured']}, {len(golden_tables)} record tables")
    if newer:
        log(f"reset: {len(newer)} table(s) newer than the baseline will be truncated: {', '.join(newer)}")
    if stale:
        log(f"reset: {len(stale)} table(s) in the baseline no longer live: {', '.join(stale)}")

    # Ask the application for the hold set in System Settings, as the last
    # thing before anything changes. A dry run asks once and reports; an
    # applied reset goes on ONLY when the application said no hold is in
    # force, or this CRM has no application to ask (crm-test).
    state, words = application_hold(HEALTH_ATTEMPTS if apply else 1)
    if state != HOLD_NOT_ASKED:
        log(f"reset: the application's hold: {words}")

    if not apply:
        if state in (HOLD_HELD, HOLD_UNKNOWN):
            log("reset: with --apply this run would do NOTHING, because of the hold line above.")
        if shift_dates:
            _shift_dry_run(manifest, records_dump, force_weeks)
        log("reset: DRY RUN — nothing changed. Re-run with --apply.")
        return 0

    if state == HOLD_HELD:
        log("reset: HELD by the application. Nothing done.")
        return 0
    if state == HOLD_UNKNOWN:
        log("reset: SKIPPED — the application's hold could not be read, and a hold "
            "that cannot be read may be a hold. Nothing done.")
        return 1

    # The weeks are settled BEFORE anything changes, from the manifest and the
    # clock alone.  If they cannot be settled the restore still runs (the
    # application's half empties its tables an hour later whatever happens
    # here), nothing is shifted, and the run ends with exit status 1.
    weeks, shift_ok = 0, True
    if shift_dates:
        try:
            weeks = _shift_weeks(manifest, force_weeks)
        except ValueError as exc:
            shift_ok = False
            log(f"reset: date shift: NOT POSSIBLE — {exc}. The restore goes on; "
                "no date will be shifted.")

    log("reset: pausing the EspoCRM daemon")
    subprocess.run(["docker", "stop", DAEMON_CONTAINER], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wipe = newer + runtime
        if wipe:
            statements = "set foreign_key_checks=0; " + " ".join(
                f"truncate table `{name}`;" for name in wipe
            ) + " set foreign_key_checks=1;"
            sql(statements)
            log(f"reset: truncated {len(newer)} post-baseline and "
                f"{len(runtime)} runtime table(s)")

        log("reset: importing the golden record tables")
        _import(records_dump)

        log("reset: restoring attachment files")
        _restore_uploads()

        log("reset: rebuilding (schema re-derives from the live custom metadata)")
        subprocess.run(
            ["docker", "exec", "-u", "www-data", APP_CONTAINER, "php", "command.php", "rebuild"],
            check=False,
        )
        subprocess.run(
            ["docker", "exec", "-u", "www-data", APP_CONTAINER, "php", "command.php", "clear-cache"],
            check=False,
        )

        # Once, after the import above, and only on a run that restored: the
        # same restore cannot be shifted twice, and a held night never gets here.
        if shift_dates and shift_ok:
            shift_ok = _shift_after_restore(golden_tables, records_dump, weeks)
    finally:
        subprocess.run(["docker", "start", DAEMON_CONTAINER], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        log("reset: daemon resumed")

    if shift_dates and not shift_ok:
        log("reset: complete, but the dates were NOT shifted: every date is as it "
            "was at the capture. See the date shift line above.")
        return 1
    log("reset: complete")
    return 0


# --------------------------------------------------------------------------
# the date shift
# --------------------------------------------------------------------------

def _now() -> dt.datetime:
    """This server's clock, as ``cmd_baseline`` read it for the manifest."""
    return dt.datetime.now()


def weeks_since(captured: str, now: dt.datetime) -> int:
    """Whole weeks of elapsed time from the manifest's capture stamp to ``now``.

    Raises ``ValueError``, in words fit for the log, on a stamp that cannot be
    read or that is later than ``now``.
    """
    try:
        then = dt.datetime.strptime(str(captured), CAPTURED_FORMAT)
    except ValueError:
        raise ValueError(f"the baseline's capture time {captured!r} cannot be read") from None
    if then > now:
        raise ValueError(f"the baseline's capture time {captured} is later than this "
                         "server's clock")
    return (now - then) // dt.timedelta(weeks=1)


def _shift_weeks(manifest: dict, force_weeks: "int | None") -> int:
    """The number of weeks this run shifts by, logged.  Raises ``ValueError``."""
    captured = manifest.get("captured")
    if force_weeks is not None:
        if not 0 <= force_weeks <= SHIFT_MAX_WEEKS:
            raise ValueError(f"a forced shift must be from 0 to {SHIFT_MAX_WEEKS} weeks, "
                             f"not {force_weeks}")
        log(f"reset: date shift: FORCED to {force_weeks} week(s), {force_weeks * 7} day(s); "
            f"the baseline's capture time ({captured}) is not used")
        return force_weeks
    weeks = weeks_since(captured, _now())
    if weeks > SHIFT_MAX_WEEKS:
        raise ValueError(f"{weeks} weeks have passed since the capture of {captured}, "
                         f"more than the {SHIFT_MAX_WEEKS} the shift allows")
    log(f"reset: date shift: {weeks} whole week(s) since the capture of {captured}, "
        f"{weeks * 7} day(s)")
    return weeks


def dump_tables(dump: Path) -> "set[str]":
    """The tables the golden dump drops and re-makes, read from the dump itself.

    A table restored by the import starts every run at the capture's dates.
    Only such a table may be shifted: a table merely NAMED in the manifest
    would be shifted again by every run, further each night.
    """
    marker = b"DROP TABLE IF EXISTS `"
    names: "set[str]" = set()
    with gzip.open(dump, "rb") as handle:
        for line in handle:
            if line.startswith(marker):
                name = line[len(marker):].split(b"`", 1)[0]
                names.add(name.decode("utf-8", "replace"))
    return names


def _plain_name(name: str) -> bool:
    """A name safe to write between backticks: ASCII letters, digits, ``_``."""
    return bool(name) and name.isascii() and name.replace("_", "").isalnum()


def date_columns() -> "list[tuple[str, str, str, str, str]]":
    """``(table, column, type, extra, engine)`` for every date and
    date-and-time column of every base table, from the database's own
    description.  A select; it changes nothing."""
    types = ", ".join(f"'{name}'" for name in SHIFT_TYPES)
    out = sql(
        "select c.table_name, c.column_name, c.data_type, c.extra, t.engine "
        "from information_schema.columns c join information_schema.tables t "
        "on t.table_schema = c.table_schema and t.table_name = c.table_name "
        f"where c.table_schema = '{DB_NAME}' and t.table_type = 'BASE TABLE' "
        f"and c.data_type in ({types}) "
        "order by c.table_name, c.ordinal_position;"
    )
    rows = []
    for line in out.splitlines():
        parts = line.rstrip("\r\n").split("\t")
        if len(parts) == 5 and parts[0]:
            rows.append((parts[0], parts[1], parts[2].lower(), parts[3], parts[4]))
    return rows


def shift_plan(columns, restored: "set[str]") -> dict:
    """Sort the database's date columns into what the shift does with each.

    ``columns`` is ``date_columns()``'s answer; ``restored`` the tables this
    run restored.  Returns ``shift`` (table -> columns to move), ``hold``
    (table -> columns to write back unchanged, see below), ``left`` (one
    ``(table, column, why)`` per column of a restored table that is not
    moved) and ``refused`` (tables that stop the whole shift).  Columns of a
    table that was not restored are in none of them: the reset never touched
    that table.

    ``hold``: a left-alone column that the database itself re-stamps on every
    update (``on update current_timestamp``) is set to its own value in the
    same statement, which is what keeps the database from re-stamping it.
    """
    plan = {"shift": {}, "hold": {}, "left": [], "refused": []}
    for table, column, _type, extra, engine in columns:
        if table not in restored:
            continue
        extra = (extra or "").lower()
        why = ""
        if not (_plain_name(table) and _plain_name(column)):
            why = "its name is not plain letters, digits and underscores"
        elif table in SHIFT_LEAVE_TABLES:
            why = "its table is on the leave-alone list"
        elif f"{table}.{column}" in SHIFT_LEAVE_COLUMNS:
            why = "on the leave-alone list"
        elif any(part in column.lower() for part in SHIFT_LEAVE_NAME_PARTS):
            why = "its name says it is a date of birth"
        elif "generated" in extra or "virtual" in extra or "stored" in extra:
            why = "the database computes it"
        if why:
            plan["left"].append((table, column, why))
            if "on update" in extra and "generated" not in extra and _plain_name(table) \
                    and _plain_name(column):
                plan["hold"].setdefault(table, []).append(column)
            continue
        plan["shift"].setdefault(table, []).append(column)
        if (engine or "").lower() != "innodb" and table not in plan["refused"]:
            plan["refused"].append(table)
    # A column is written back unchanged only where its table is updated at all.
    plan["hold"] = {t: cols for t, cols in plan["hold"].items() if t in plan["shift"]}
    return plan


def shift_statement(plan: dict, weeks: int) -> str:
    """The one transaction that moves every planned column by ``weeks`` weeks.

    Empty when there is nothing to do: zero weeks, or no column.  A null date
    stays null.  A date the addition cannot hold is left exactly as it is: a
    date so late that the shift would pass the year 9999 (the database refuses
    that addition outright, which would fail the whole shift; found on a real
    MariaDB 12-16-26), and a zero or other date before the year 1000.
    """
    if weeks <= 0 or not plan["shift"]:
        return ""
    days = weeks * 7
    # The first day too late to shift: the day after (the last date - days).
    limit = (dt.date.max - dt.timedelta(days=days - 1)).isoformat()
    lines = ["set autocommit = 0;", "start transaction;"]
    for table in sorted(plan["shift"]):
        sets = [f"`{c}` = case when `{c}` >= '1000-01-01' and `{c}` < '{limit}' "
                f"then `{c}` + interval {days} day else `{c}` end"
                for c in plan["shift"][table]]
        sets += [f"`{c}` = `{c}`" for c in plan["hold"].get(table, [])]
        lines.append(f"update `{table}` set {', '.join(sets)};")
    lines.append("commit;")
    return "\n".join(lines) + "\n"


def _log_left(plan: dict, would: bool) -> None:
    words = "would leave" if would else "left"
    for table, column, why in plan["left"]:
        log(f"reset: date shift: {words} {table}.{column} alone: {why}")


def _shift_dry_run(manifest: dict, dump: Path, force_weeks: "int | None") -> None:
    """Say what ``--apply --shift-dates`` would do.  Selects only."""
    try:
        weeks = _shift_weeks(manifest, force_weeks)
    except ValueError as exc:
        log(f"reset: date shift: NOT POSSIBLE — {exc}. With --apply the restore would "
            "run, no date would be shifted, and the run would end with exit status 1.")
        return
    restored = set(manifest["record_tables"]) & dump_tables(dump)
    missing = sorted(set(manifest["record_tables"]) - restored)
    if missing:
        log(f"reset: date shift: {len(missing)} table(s) in the manifest are not in the "
            f"dump and would not be shifted: {', '.join(missing)}")
    plan = shift_plan(date_columns(), restored)
    count = sum(len(cols) for cols in plan["shift"].values())
    for table in sorted(plan["shift"]):
        for column in plan["shift"][table]:
            log(f"reset: date shift: would shift {table}.{column}")
    _log_left(plan, True)
    if plan["refused"]:
        log("reset: date shift: with --apply NOTHING would be shifted, because the shift "
            "is one transaction and these table(s) are not InnoDB: "
            + ", ".join(sorted(plan["refused"])))
    log(f"reset: date shift: would move {count} column(s) in {len(plan['shift'])} table(s) "
        f"by {weeks * 7} day(s); {len(plan['left'])} column(s) left alone. The columns are "
        "read from the tables as they are now; a column newer than the baseline is empty "
        "after a restore.")
    if weeks == 0:
        log("reset: date shift: 0 weeks: with --apply no date would change.")


def _shift_after_restore(golden_tables: "set[str]", dump: Path, weeks: int) -> bool:
    """Shift the restored tables' dates.  True when the dates are as intended
    (shifted, or zero weeks); False when the shift was refused or failed, in
    which case no date was moved."""
    if weeks == 0:
        log("reset: date shift: 0 weeks: no date changed")
        return True
    try:
        restored = golden_tables & dump_tables(dump)
        missing = sorted(golden_tables - restored)
        if missing:
            log(f"reset: date shift: {len(missing)} table(s) in the manifest are not in "
                f"the dump and are not shifted: {', '.join(missing)}")
        plan = shift_plan(date_columns(), restored)
        _log_left(plan, False)
        if plan["refused"]:
            log("reset: date shift: REFUSED — the shift is one transaction and these "
                "table(s) are not InnoDB: " + ", ".join(sorted(plan["refused"]))
                + ". No date was shifted.")
            return False
        statement = shift_statement(plan, weeks)
        if not statement:
            log("reset: date shift: no date column to shift")
            return True
        for table in sorted(plan["shift"]):
            log(f"reset: date shift: {table}: {', '.join(plan['shift'][table])}")
        sql(statement, script=True)
    except (SystemExit, OSError, EOFError) as exc:
        # ``sql`` has already reduced a refusal to the database's own message.
        # For a script the client also echoes the statement it stopped at;
        # the log keeps the database's ERROR line(s) only.
        words = str(exc)
        errors = [line.strip() for line in words.splitlines() if line.strip().startswith("ERROR ")]
        if errors:
            words = "ERROR: the database refused a statement: " + " ".join(errors)
        log(f"reset: date shift: FAILED — {words}. The shift is one transaction, so no "
            "date was shifted.")
        return False
    count = sum(len(cols) for cols in plan["shift"].values())
    log(f"reset: date shift: moved {count} column(s) in {len(plan['shift'])} table(s) "
        f"forward by {weeks * 7} day(s)")
    return True


def _import(dump: Path) -> None:
    args = ["docker", "exec", "-i", "-e", f"MYSQL_PWD={DB_PASSWORD}", DB_CONTAINER,
            "mariadb", "-uroot", DB_NAME]
    with gzip.open(dump, "rb") as gz:
        proc = subprocess.Popen(args, stdin=subprocess.PIPE)
        assert proc.stdin is not None
        shutil.copyfileobj(gz, proc.stdin)
        proc.stdin.close()
        if proc.wait() != 0:
            raise SystemExit("ERROR: importing the golden dump failed")


def _restore_uploads() -> None:
    """Replace data/upload with the golden copy.

    Attachments are rows AND files; restoring the table without the files
    leaves every golden record pointing at a missing document.
    """
    archive = GOLDEN / "upload.tar.gz"
    if not archive.exists():
        log("reset: no golden upload archive — attachment files left as they are")
        return
    folder = data_dir()
    live = folder / "upload"
    with tarfile.open(archive, "r:gz") as tar:
        tar.extractall(folder)            # writes data/upload
    # tar wrote straight over the live dir; make ownership match the container.
    # The owner is whoever owns the parent data directory — www-data (33) in
    # the official image — NEVER a hard-coded id. This line used to say
    # 1000:1000, which is the host user, so from the day the nightly reset
    # went live (2026-08-22) EspoCRM could read every attachment and write
    # none: every upload on crm-test failed with "Permission denied for
    # data/upload/<id>" (found through the event graphic, 2026-09-16).
    owner = upload_owner(folder)
    subprocess.run(["chown", "-R", owner, str(live)], check=False)


def upload_owner(data_dir: Path) -> str:
    """``uid:gid`` the restored upload directory must carry: the parent data
    directory's own, because that is what the container runs as."""
    st = data_dir.stat()
    return f"{st.st_uid}:{st.st_gid}"


# --------------------------------------------------------------------------
# status
# --------------------------------------------------------------------------

def cmd_status(_apply: bool) -> int:
    guard_not_production()
    tables = live_tables()
    manifest_path = GOLDEN / "manifest.json"
    log(f"status: site {compose_value('ESPOCRM_CONFIG_SITE_URL')}")
    log(f"status: {len(tables)} tables live — "
        f"{len(tables - KEEP_TABLES - RUNTIME_TABLES)} record, "
        f"{len(tables & KEEP_TABLES)} config (kept), "
        f"{len(tables & RUNTIME_TABLES)} runtime (truncated)")
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        log(f"status: golden baseline captured {manifest['captured']}")
    else:
        log(f"status: NO golden baseline in {GOLDEN}")
    log(f"status: hold sentinel {'PRESENT — resets are paused' if HOLD.exists() else 'absent'}")
    state, words = application_hold(1)
    paused = " — resets are paused" if state in (HOLD_HELD, HOLD_UNKNOWN) else ""
    log(f"status: the application's hold: {words}{paused}")
    return 0


def cmd_deleted(_apply: bool) -> int:
    """Report rows still sitting in the database as soft-deleted.

    EspoCRM never hard-deletes on the spot: a delete sets ``deleted=1`` and the
    Cleanup job removes the row only once it is older than
    ``cleanupDeletedRecordsPeriod`` (three months by default).  That matters
    here because a golden baseline captured straight after a purge would carry
    every purged record's data forward indefinitely.
    """
    guard_not_production()
    out = sql(
        "select table_name from information_schema.columns "
        f"where table_schema='{DB_NAME}' and column_name='deleted' order by table_name;"
    )
    tables = [line.strip() for line in out.splitlines() if line.strip()]
    if not tables:
        log("deleted: no table has a `deleted` column")
        return 0
    # One statement per table: a single UNION over ~180 tables exceeds
    # MariaDB's limit on tables per query and fails outright.
    counts: list[tuple[str, int]] = []
    for name in tables:
        out = sql(f"select count(*) from `{name}` where deleted=1;")
        value = int((out.strip() or "0").splitlines()[0])
        if value:
            counts.append((name, value))
    for name, value in sorted(counts, key=lambda pair: -pair[1]):
        log(f"deleted: {name:32} {value}")
    log(f"deleted: {sum(v for _, v in counts)} soft-deleted row(s) "
        f"across {len(tables)} tables")
    return 0


def cmd_purge_deleted(apply: bool) -> int:
    """Hard-delete every soft-deleted row, so the baseline does not carry them.

    EspoCRM's own Cleanup job only removes rows older than
    ``cleanupDeletedRecordsPeriod`` (three months by default), which is no use
    immediately after a purge — and a golden baseline captured with them still
    present would restore the deleted data every night, forever. These rows are
    already invisible to every user; this just stops them being immortalised.

    Run before ``baseline``, never on a whim: it also discards anything sitting
    in the CRM's own trash awaiting restore.
    """
    guard_not_production()
    out = sql(
        "select table_name from information_schema.columns "
        f"where table_schema='{DB_NAME}' and column_name='deleted' order by table_name;"
    )
    tables = [line.strip() for line in out.splitlines() if line.strip()]
    total = 0
    plan: list[tuple[str, int]] = []
    for name in tables:
        count = int((sql(f"select count(*) from `{name}` where deleted=1;").strip()
                     or "0").splitlines()[0])
        if count:
            plan.append((name, count))
            total += count
    for name, count in sorted(plan, key=lambda pair: -pair[1]):
        log(f"purge-deleted: {name:32} {count}")
    log(f"purge-deleted: {total} soft-deleted row(s) across {len(plan)} table(s)")
    if not apply:
        log("purge-deleted: DRY RUN — nothing removed. Re-run with --apply.")
        return 0
    for name, _count in plan:
        sql(f"delete from `{name}` where deleted=1;")
    log(f"purge-deleted: removed {total} row(s)")
    return 0


COMMANDS = {
    "baseline": cmd_baseline,
    "reset": cmd_reset,
    "status": cmd_status,
    "deleted": cmd_deleted,
    "purge-deleted": cmd_purge_deleted,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=sorted(COMMANDS))
    parser.add_argument(
        "--apply", action="store_true",
        help="actually make the change (everything is a dry run without it)",
    )
    parser.add_argument(
        "--shift-dates", action="store_true",
        help="reset only: after the restore, move the restored records' dates forward "
             "by the whole weeks passed since the baseline was captured",
    )
    parser.add_argument(
        "--shift-weeks", type=int, default=None, metavar="N",
        help="reset --shift-dates only: shift by exactly N weeks, whatever the "
             "baseline's capture time (for a proof run; never on the scheduled line)",
    )
    args = parser.parse_args()
    if args.command != "reset" and (args.shift_dates or args.shift_weeks is not None):
        parser.error("--shift-dates and --shift-weeks belong to 'reset' only")
    if args.shift_weeks is not None and not args.shift_dates:
        parser.error("--shift-weeks needs --shift-dates")
    if args.shift_weeks is not None and not 0 <= args.shift_weeks <= SHIFT_MAX_WEEKS:
        parser.error(f"--shift-weeks must be from 0 to {SHIFT_MAX_WEEKS}")
    if args.command == "reset":
        return cmd_reset(args.apply, args.shift_dates, args.shift_weeks)
    return COMMANDS[args.command](args.apply)


if __name__ == "__main__":
    DB_PASSWORD = compose_value("MARIADB_ROOT_PASSWORD")
    sys.exit(main())
