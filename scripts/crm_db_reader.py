"""Give the application a read-only way into a chapter CRM's own database (#141).

Plan: ``prds/141-list-contact-fields-plan.md`` (rulings LF4 to LF6, "The chosen
design" sections 1 and 2). The live changes, one at a time, with what each go
covers and how each is undone: ``prds/141-crm-database-access-plan.md``.

Runs ON THE CRM SERVER, as root (standard library only, Python 3.10, no
virtual environment). From Doug's desktop computer the file is streamed over
SSH and nothing is copied to the server; the plan file gives each line.

    python3 crm_db_reader.py status                      # reads only
    python3 crm_db_reader.py user                        # dry run of change (a)
    python3 crm_db_reader.py user --apply
    python3 crm_db_reader.py firewall --private-address 10.0.0.5 --admit 10.0.0.0/20
    python3 crm_db_reader.py firewall --private-address 10.0.0.5 --admit 10.0.0.0/20 --apply
    python3 crm_db_reader.py port --private-address 10.0.0.5
    python3 crm_db_reader.py port --private-address 10.0.0.5 --apply
    python3 crm_db_reader.py undo-port | undo-firewall | undo-user   [--apply]

WHAT EACH PART DOES
===================
``status``    Reads and prints: whether the database's port is published
              anywhere today, whether the database accepts encrypted
              connections, the server's addresses, and what this script has
              already made. Changes nothing.
``user``      The database user ``cbm_reader``: reading, table by table, and
              nothing else. The tables come from the CRM's OWN description of
              its records (asked of the CRM's own code, which also turns each
              record's name into its table's name), never from a list kept
              here and never the whole database. A table the CRM does not
              describe is not granted. Never granted, whatever the CRM says:
              ``NEVER_TABLES`` and any table named for a secret
              (``SECRET_TABLE``). In every other table, a column whose name
              marks it as a password, key, secret or token is left out, the
              user table's ``password`` among them. The user must connect
              encrypted (REQUIRE SSL). A re-run adds what the CRM has gained
              and takes away what is no longer wanted.
``firewall``  A rule on this server that admits the application's private
              address to the database's port and drops everyone else, kept
              across a restart by a small service. Docker publishes ports
              around the server's own firewall (ufw), so the rule lives in
              Docker's own chain (DOCKER-USER). Run BEFORE ``port``.
``port``      Publishes the database's port on the server's PRIVATE address
              only, through a ``docker-compose.override.yml`` beside the
              CRM's ``docker-compose.yml``. Refuses a public address. The
              database container is made again, so the CRM is without its
              database for some seconds.

EVERY CHANGING PART IS A DRY RUN until ``--apply`` is given, and safe to run
again. NO PASSWORD IS EVER PRINTED: the new user's password is made here,
written to ``PASSWORD_FILE`` (root only) and reaches the database only as its
hash. When a statement fails, only the database's own message is printed,
never the statement or a command line.
"""

from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CRM_CONTAINER = os.environ.get("CBM_CRM_CONTAINER", "espocrm")
DB_CONTAINER = os.environ.get("CBM_CRM_DB_CONTAINER", "espocrm-db")
READER = "cbm_reader"
#: The reader as information_schema names a grantee, written as an SQL text.
GRANTEE = f"'''{READER}''@''%'''"
DB_PORT = 3306
PASSWORD_FILE = Path(os.environ.get("CBM_CRM_DB_PASSWORD_FILE", "/root/.cbm-crm-db-reader"))
OVERRIDE_NAME = "docker-compose.override.yml"
MARK = "written by scripts/crm_db_reader.py (#141)"
RULE_COMMENT = "cbm-crm-db"
FIREWALL_SCRIPT = Path("/usr/local/sbin/cbm-crm-db-firewall")
FIREWALL_UNIT = Path("/etc/systemd/system/cbm-crm-db-firewall.service")

#: Never granted, whatever the CRM describes (plan, "The chosen design" § 2):
#: sign-in tokens, password change requests, the mail accounts and
#: integrations that hold passwords, and the other tables that hold a secret
#: or a sign-in's trace.
NEVER_TABLES: dict[str, str] = {
    "auth_token": "sign-in tokens",
    "auth_log_record": "the trace of every sign-in",
    "password_change_request": "password change requests",
    "two_factor_code": "sign-in codes",
    "user_data": "each user's two-step sign-in secret",
    "email_account": "personal mail accounts, with their passwords",
    "inbound_email": "group mail accounts, with their passwords",
    "integration": "integrations, with their keys",
    "external_account": "members' accounts at outside services, with their tokens",
    "o_auth_account": "accounts at outside services, with their tokens",
    "o_auth_provider": "outside sign-in services, with their secrets",
    "authentication_provider": "outside sign-in services, with their secrets",
    "app_secret": "the CRM's stored secrets",
    "webhook": "webhooks, with their secret keys",
    "unique_id": "one-time link identifiers",
    "portal_user": "kept out with the portal's sign-ins",
}

#: A column whose name matches is left out of every grant.
SECRET_COLUMN = re.compile(
    r"(password|passwd|secret|token|api_key|private_key|salt|(^|_)hash($|_))", re.IGNORECASE)

#: A table whose NAME matches is never read, whatever it holds: the whole
#: family of tables behind signing in to the CRM through an outside service,
#: and any table the CRM gains later that is named for a secret.
SECRET_TABLE = re.compile(r"(^o_auth_|secret|token|password)", re.IGNORECASE)

_IDENT = re.compile(r"^[A-Za-z0-9_]+$")

#: Asked of the CRM's own code: every record type and every joining table,
#: each already turned into its table name by the CRM's own rule.
DESCRIBE_PHP = r'''
require "bootstrap.php";
$app = new \Espo\Core\Application();
$em = $app->getContainer()->getByClass(\Espo\ORM\EntityManager::class);
$defs = $em->getDefs();
$out = [];
foreach ($defs->getEntityList() as $entity) {
    $name = $entity->getName();
    $out[\Espo\Core\Utils\Util::toUnderScore($name)] = $name;
    foreach ($entity->getRelationList() as $relation) {
        if (!$relation->isManyToMany()) { continue; }
        try { $joining = $relation->getRelationshipName(); } catch (\Throwable $e) { continue; }
        $table = \Espo\Core\Utils\Util::toUnderScore($joining);
        if (!isset($out[$table])) { $out[$table] = "(joins) " . $joining; }
    }
}
echo "CBM-JSON:" . json_encode($out);
'''


class Stop(Exception):
    """The script cannot go on; the message is the whole of what is printed."""


def say(text: str = "") -> None:
    print(text, flush=True)


# --------------------------------------------------------------------------
# plumbing: every child process gets an empty standard input unless it is
# handed text, so nothing ever swallows the stream this script arrived on.
# --------------------------------------------------------------------------

def run(argv: list[str], *, text_in: str | None = None, cwd: Path | None = None,
        timeout: int = 120) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            argv, input=text_in, stdin=None if text_in is not None else subprocess.DEVNULL,
            capture_output=True, text=True, timeout=timeout, cwd=cwd,
        )
    except FileNotFoundError:
        return 127, "", f"{argv[0]}: not installed on this server"
    except subprocess.TimeoutExpired:
        return 124, "", f"{argv[0]}: no answer within {timeout} seconds"
    return proc.returncode, proc.stdout, proc.stderr


_scrub: list[str] = []


def scrubbed(text: str) -> str:
    """``text`` without any secret this run knows (a password, its hash)."""
    for secret in _scrub:
        if secret:
            text = text.replace(secret, "(hidden)")
    return text


def database_message(stderr: str) -> str:
    """Only the database's own message: its ERROR lines, nothing else."""
    lines = [line.strip() for line in stderr.splitlines() if line.strip().startswith("ERROR")]
    words = " ".join(lines) if lines else "the database client stopped without a message"
    # The database quotes the nearby statement text in a syntax error; cut it.
    words = re.sub(r"\s+near\s+'.*$", " (statement text left out)", words, flags=re.DOTALL)
    return scrubbed(words)


_DB_SHELL = ('export MYSQL_PWD="${MARIADB_ROOT_PASSWORD:-$MYSQL_ROOT_PASSWORD}"; '
             'exec mariadb -uroot -N -B "$@"')


def sql(statement: str, *, database: str | None = None) -> str:
    """Run SQL as the database's root, inside its container. The root password
    is read there, from the container's own settings, and never here. The
    statement travels on standard input, never on a command line."""
    argv = ["docker", "exec", "-i", DB_CONTAINER, "sh", "-c", _DB_SHELL, "sh"]
    if database:
        argv.append(database)
    code, out, err = run(argv, text_in=statement)
    if code != 0:
        raise Stop(f"The database refused a statement: {database_message(err)}")
    return out


def rows(statement: str, *, database: str | None = None) -> list[list[str]]:
    return [line.split("\t") for line in sql(statement, database=database).splitlines() if line]


def database_name() -> str:
    code, out, _ = run(["docker", "exec", DB_CONTAINER, "sh", "-c",
                        'printf %s "${MARIADB_DATABASE:-$MYSQL_DATABASE}"'])
    name = out.strip()
    if code != 0 or not _IDENT.match(name):
        raise Stop(f"Could not read the database's name from the container {DB_CONTAINER}.")
    return name


def ident(name: str) -> str:
    if not _IDENT.match(name):
        raise Stop(f"A name the database gave is not one this script will write: {name!r}")
    return f"`{name}`"


# --------------------------------------------------------------------------
# what to grant
# --------------------------------------------------------------------------

def crm_description() -> dict[str, str]:
    """table name -> the record type (or joining table) the CRM describes."""
    code, out, err = run(["docker", "exec", "-u", "www-data", "-w", "/var/www/html",
                          CRM_CONTAINER, "php", "-r", DESCRIBE_PHP], timeout=180)
    marker = out.rfind("CBM-JSON:")
    if code != 0 or marker < 0:
        tail = (err or out).strip().splitlines()[-1:] or ["no answer"]
        raise Stop("The CRM did not describe its records, so nothing is granted: " + tail[0][:300])
    try:
        described = json.loads(out[marker + len("CBM-JSON:"):])
    except ValueError:
        raise Stop("The CRM's description of its records could not be read, so nothing is granted.")
    if not isinstance(described, dict) or len(described) < 20:
        raise Stop("The CRM described fewer than 20 tables, which cannot be right; nothing is granted.")
    return {str(k): str(v) for k, v in described.items()}


def live_columns(database: str) -> dict[str, list[str]]:
    """table -> its columns, for the real tables (not views) of the database."""
    out: dict[str, list[str]] = {}
    for table, column in rows(
        "SELECT c.table_name, c.column_name FROM information_schema.columns c "
        "JOIN information_schema.tables t ON t.table_schema = c.table_schema "
        "AND t.table_name = c.table_name "
        f"WHERE c.table_schema = '{database}' AND t.table_type = 'BASE TABLE' "
        "ORDER BY c.table_name, c.ordinal_position;"
    ):
        out.setdefault(table, []).append(column)
    return out


def make_plan(described: dict[str, str], columns: dict[str, list[str]]) -> dict:
    """What to grant. Pure: the same inputs give the same plan, sorted."""
    whole: list[str] = []
    partial: dict[str, dict[str, list[str]]] = {}
    never: dict[str, str] = {}
    no_table: list[str] = []
    for table in sorted(described):
        if table in NEVER_TABLES or SECRET_TABLE.search(table):
            if table in columns:
                never[table] = NEVER_TABLES.get(table, "named for a sign-in or a secret")
            continue
        if table not in columns:
            no_table.append(table)
            continue
        if not _IDENT.match(table) or any(not _IDENT.match(c) for c in columns[table]):
            never[table] = "a name this script will not write"
            continue
        hidden = [c for c in columns[table] if SECRET_COLUMN.search(c)]
        if hidden:
            shown = [c for c in columns[table] if c not in hidden]
            if shown:
                partial[table] = {"read": shown, "left_out": hidden}
            else:
                never[table] = "every column is a secret"
        else:
            whole.append(table)
    undescribed = sorted(t for t in columns if t not in described)
    return {"whole": whole, "partial": partial, "never": never,
            "no_table": no_table, "undescribed": undescribed}


def native_hash(password: str) -> str:
    """The database's own hash of a password (mysql_native_password), so the
    password itself is never put in a statement."""
    return "*" + hashlib.sha1(hashlib.sha1(password.encode()).digest()).hexdigest().upper()


def reader_exists() -> bool:
    return bool(rows(f"SELECT 1 FROM mysql.user WHERE user = '{READER}' AND host = '%';"))


def current_grants(database: str) -> tuple[set[str], dict[str, set[str]]]:
    """What the reader holds today: whole tables, and columns per table."""
    whole = {r[0] for r in rows(
        "SELECT table_name FROM information_schema.table_privileges "
        f"WHERE grantee = {GRANTEE} AND table_schema = '{database}';")}
    partial: dict[str, set[str]] = {}
    for table, column in rows(
        "SELECT table_name, column_name FROM information_schema.column_privileges "
        f"WHERE grantee = {GRANTEE} AND table_schema = '{database}';"):
        partial.setdefault(table, set()).add(column)
    return whole, partial


def grant_statements(database: str, plan: dict, have_whole: set[str],
                     have_partial: dict[str, set[str]]) -> list[str]:
    """The statements that take the reader from what it holds to the plan."""
    db = ident(database)
    who = f"'{READER}'@'%'"
    out: list[str] = []
    want_whole = set(plan["whole"])
    want_partial = {t: set(v["read"]) for t, v in plan["partial"].items()}
    # Take away first: a table no longer wanted, or one whose columns changed.
    for table in sorted(have_whole - want_whole):
        out.append(f"REVOKE ALL PRIVILEGES ON {db}.{ident(table)} FROM {who};")
    for table in sorted(have_partial):
        if have_partial[table] != want_partial.get(table) and table not in (have_whole - want_whole):
            out.append(f"REVOKE ALL PRIVILEGES ON {db}.{ident(table)} FROM {who};")
    for table in sorted(want_whole - have_whole):
        out.append(f"GRANT SELECT ON {db}.{ident(table)} TO {who};")
    for table in sorted(want_partial):
        if have_partial.get(table) != want_partial[table] or table in have_whole:
            cols = ", ".join(ident(c) for c in plan["partial"][table]["read"])
            out.append(f"GRANT SELECT ({cols}) ON {db}.{ident(table)} TO {who};")
    return out


def cmd_user(args: argparse.Namespace) -> None:
    database = database_name()
    described = crm_description()
    plan = make_plan(described, live_columns(database))
    exists = reader_exists()
    have_whole, have_partial = current_grants(database) if exists else (set(), {})
    statements = grant_statements(database, plan, have_whole, have_partial)

    say(f"Database {database}; database user {READER}: {'exists' if exists else 'does not exist yet'}.")
    say(f"The CRM describes {len(described)} tables. Of them:")
    say(f"  {len(plan['whole'])} are read whole;")
    say(f"  {len(plan['partial'])} are read with secret columns left out:")
    for table, v in plan["partial"].items():
        say(f"      {table}: left out {', '.join(v['left_out'])}")
    say(f"  {len(plan['never'])} are never read:")
    for table, why in plan["never"].items():
        say(f"      {table}: {why}")
    say(f"  {len(plan['no_table'])} have no table of their own in the database (nothing to grant).")
    say(f"{len(plan['undescribed'])} tables in the database are not described by the CRM and are not granted:")
    for table in plan["undescribed"]:
        say(f"      {table}")
    if args.list:
        say("Read whole:")
        for table in plan["whole"]:
            say(f"      {table}")
    say(f"Statements to run: {len(statements)}"
        + ("" if exists else ", after creating the user (it must connect encrypted)."))

    new_password = (not exists) or args.new_password
    if not args.apply:
        if exists and not PASSWORD_FILE.exists() and not args.new_password:
            say(f"NOTE: {PASSWORD_FILE} is missing. Add --new-password to give the user a new one.")
        say("DRY RUN: nothing was changed. Run again with --apply.")
        return

    if new_password:
        password = secrets.token_urlsafe(32)
        hashed = native_hash(password)
        _scrub.extend([password, hashed])
        PASSWORD_FILE.parent.mkdir(parents=True, exist_ok=True)
        handle = os.open(str(PASSWORD_FILE), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            f.write(password + "\n")
        os.chmod(PASSWORD_FILE, 0o600)
        verb = "ALTER USER" if exists else "CREATE USER"
        sql(f"{verb} '{READER}'@'%' IDENTIFIED BY PASSWORD '{hashed}' REQUIRE SSL;")
        say(f"The user's password was made and written to {PASSWORD_FILE} (root only). It is not shown.")
    else:
        sql(f"ALTER USER '{READER}'@'%' REQUIRE SSL;")
    done = 0
    for statement in statements:
        sql(statement)
        done += 1
    sql("FLUSH PRIVILEGES;")
    say(f"Done: {done} statements run.")

    # Read back, and prove the grants hold nothing but reading.
    whole, partial = current_grants(database)
    kinds = {r[0] for r in rows(
        "SELECT privilege_type FROM information_schema.table_privileges "
        f"WHERE grantee = {GRANTEE} UNION "
        "SELECT privilege_type FROM information_schema.column_privileges "
        f"WHERE grantee = {GRANTEE} UNION "
        "SELECT privilege_type FROM information_schema.schema_privileges "
        f"WHERE grantee = {GRANTEE} UNION "
        "SELECT privilege_type FROM information_schema.user_privileges "
        f"WHERE grantee = {GRANTEE};")}
    say(f"Read back: {len(whole)} whole tables, {len(partial)} tables by column; "
        f"kinds of privilege held: {', '.join(sorted(kinds)) or 'none'}.")
    if kinds - {"SELECT", "USAGE"}:
        raise Stop("STOP: the user holds more than reading. Tell the coordinator exactly this line.")
    if set(plan["never"]) & (whole | set(partial)):
        raise Stop("STOP: a never-read table is granted. Tell the coordinator exactly this line.")
    say("The user can read and nothing else.")


def cmd_undo_user(args: argparse.Namespace) -> None:
    exists = reader_exists()
    say(f"Database user {READER}: {'exists' if exists else 'does not exist'}. "
        f"Password file {PASSWORD_FILE}: {'present' if PASSWORD_FILE.exists() else 'absent'}.")
    if not args.apply:
        say("DRY RUN: would drop the user and delete the password file. Run again with --apply.")
        return
    sql(f"DROP USER IF EXISTS '{READER}'@'%';")
    sql("FLUSH PRIVILEGES;")
    if PASSWORD_FILE.exists():
        PASSWORD_FILE.unlink()
    say("Done: the user is dropped and the password file deleted.")


# --------------------------------------------------------------------------
# the server's addresses
# --------------------------------------------------------------------------

def server_addresses() -> list[tuple[str, str]]:
    """(interface, IPv4 address) for every address this server holds."""
    code, out, _ = run(["ip", "-4", "-o", "addr", "show"])
    found = []
    for line in out.splitlines() if code == 0 else []:
        parts = line.split()
        if len(parts) >= 4 and parts[2] == "inet":
            found.append((parts[1], parts[3].split("/")[0]))
    return found


def private_address(value: str) -> str:
    """``value`` if it is a private address this server holds; else Stop."""
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        raise Stop(f"{value} is not an address.")
    if address.version != 4 or not address.is_private or address.is_loopback:
        raise Stop(f"REFUSING: {value} is not a private address. The database's port is "
                   "never published on a public address.")
    held = server_addresses()
    docker_side = [a for name, a in held if name.startswith(("docker", "br-", "veth"))]
    if value in docker_side:
        raise Stop(f"REFUSING: {value} is one of Docker's own addresses, not the server's private address.")
    if value not in [a for _, a in held]:
        raise Stop(f"REFUSING: this server does not hold the address {value}. "
                   "Run 'status' to see its addresses.")
    return value


def admitted(value: str) -> str:
    try:
        network = ipaddress.ip_network(value, strict=False)
    except ValueError:
        raise Stop(f"{value} is not an address or a range of addresses.")
    if network.version != 4 or not network.is_private:
        raise Stop(f"REFUSING: {value} is not private. Only the application's private "
                   "address is ever admitted.")
    return str(network)


# --------------------------------------------------------------------------
# the firewall rule
# --------------------------------------------------------------------------

def firewall_script(address: str, admit: str) -> str:
    match = (f"-p tcp -m conntrack --ctorigdst {address} --ctorigdstport {DB_PORT} "
             f"--ctdir ORIGINAL -m comment --comment {RULE_COMMENT}")
    return f"""#!/bin/sh
# {MARK}
# Admits {admit} to the CRM database's port on {address} and drops everyone
# else. Matches only connections first addressed to {address}:{DB_PORT}, so
# the CRM's own connection to its database is never touched.
set -eu
iptables -S DOCKER-USER | grep -- '--comment {RULE_COMMENT}' | sed 's/^-A/-D/' | while read -r rule; do
  iptables $rule
done
iptables -I DOCKER-USER 1 {match} -j DROP
iptables -I DOCKER-USER 1 -s {admit} {match} -j RETURN
"""


def firewall_unit() -> str:
    return f"""# {MARK}
[Unit]
Description=Admit only the application to the CRM database's port (#141)
After=docker.service
Requires=docker.service
PartOf=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart={FIREWALL_SCRIPT}

[Install]
WantedBy=multi-user.target docker.service
"""


def firewall_rules() -> list[str]:
    code, out, _ = run(["iptables", "-S", "DOCKER-USER"])
    return [line for line in out.splitlines() if RULE_COMMENT in line] if code == 0 else []


def cmd_firewall(args: argparse.Namespace) -> None:
    address = private_address(args.private_address)
    admit = admitted(args.admit)
    script = firewall_script(address, admit)
    say(f"Rule: admit {admit} to {address}:{DB_PORT}; drop everyone else for that address and port.")
    say(f"Kept across a restart by {FIREWALL_UNIT} running {FIREWALL_SCRIPT}.")
    say("Rules in force now:")
    for line in firewall_rules() or ["  (none)"]:
        say(f"  {line.strip()}")
    if not args.apply:
        say("DRY RUN: nothing was changed. Run again with --apply.")
        return
    code, _, err = run(["iptables", "-S", "DOCKER-USER"])
    if code != 0:
        raise Stop("Docker's rule chain (DOCKER-USER) is not there, so no rule was made: "
                   + err.strip()[:200])
    FIREWALL_SCRIPT.write_text(script, encoding="utf-8")
    os.chmod(FIREWALL_SCRIPT, 0o750)
    FIREWALL_UNIT.write_text(firewall_unit(), encoding="utf-8")
    for argv in (["systemctl", "daemon-reload"],
                 ["systemctl", "enable", FIREWALL_UNIT.name],
                 ["systemctl", "restart", FIREWALL_UNIT.name]):
        code, _, err = run(argv)
        if code != 0:
            raise Stop(f"{' '.join(argv)} failed: {err.strip()[:300]}")
    now = firewall_rules()
    say("Rules in force now:")
    for line in now:
        say(f"  {line.strip()}")
    if len(now) != 2:
        raise Stop("STOP: expected exactly two rules. Tell the coordinator exactly what is shown above.")
    say("Done.")


def cmd_undo_firewall(args: argparse.Namespace) -> None:
    say("Rules in force now:")
    for line in firewall_rules() or ["  (none)"]:
        say(f"  {line.strip()}")
    if not args.apply:
        say("DRY RUN: would remove the rules, the service and its script. Run again with --apply.")
        return
    run(["systemctl", "disable", "--now", FIREWALL_UNIT.name])
    for line in firewall_rules():
        run(["iptables", *("-D" + line.strip()[2:]).split()])
    for path in (FIREWALL_UNIT, FIREWALL_SCRIPT):
        if path.exists():
            path.unlink()
    run(["systemctl", "daemon-reload"])
    left = firewall_rules()
    if left:
        raise Stop("STOP: rules remain: " + "; ".join(left))
    say("Done: no rule, no service.")


# --------------------------------------------------------------------------
# the port
# --------------------------------------------------------------------------

def compose_place() -> tuple[Path, str]:
    """(the folder of the CRM's docker-compose.yml, the database's service name)."""
    fmt = ('{{index .Config.Labels "com.docker.compose.project.working_dir"}}|'
           '{{index .Config.Labels "com.docker.compose.service"}}')
    code, out, _ = run(["docker", "inspect", "--format", fmt, DB_CONTAINER])
    folder, _, service = out.strip().partition("|")
    if code != 0 or not folder or not service or "<no value>" in out:
        raise Stop(f"Could not read where {DB_CONTAINER} was started from.")
    if not _IDENT.match(service.replace("-", "_")):
        raise Stop(f"The database's service name is not one this script will write: {service!r}")
    return Path(folder), service


def published() -> list[str]:
    """Where the database container's ports are published today, as host:port."""
    code, out, _ = run(["docker", "port", DB_CONTAINER])
    return [line.split("->", 1)[1].strip() for line in out.splitlines() if "->" in line] if code == 0 else []


def override_text(service: str, address: str) -> str:
    return (f"# {MARK}\n"
            f"# Publishes the CRM database's port on the server's private address only.\n"
            f"# Undo: python3 crm_db_reader.py undo-port --apply\n"
            f"services:\n"
            f"  {service}:\n"
            f"    ports:\n"
            f"      - \"{address}:{DB_PORT}:{DB_PORT}\"\n")


def wait_for_database(seconds: int = 90) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            if sql("SELECT 1;").strip() == "1":
                return True
        except Stop:
            pass
        time.sleep(3)
    return False


def recreate(folder: Path, service: str) -> None:
    code, _, err = run(["docker", "compose", "up", "-d", service], timeout=300, cwd=folder)
    if code != 0:
        raise Stop("docker compose could not start the database again: " + err.strip()[-400:])


def cmd_port(args: argparse.Namespace) -> None:
    address = private_address(args.private_address)
    folder, service = compose_place()
    override = folder / OVERRIDE_NAME
    text = override_text(service, address)
    say(f"The CRM's compose folder: {folder}; the database's service: {service}.")
    say(f"Published today: {', '.join(published()) or 'nowhere'}.")
    if override.exists():
        existing = override.read_text(encoding="utf-8")
        if MARK not in existing:
            raise Stop(f"STOP: {override} exists and this script did not write it. Nothing was changed.")
        if existing == text and f"{address}:{DB_PORT}" in published():
            say("Already published on that address; nothing to do.")
            return
    if not firewall_rules() and not args.without_firewall:
        raise Stop("STOP: the firewall rule is not in force. Run the 'firewall' part first, "
                   "so the port is never open to the whole private network.")
    # Prove the file is one docker compose accepts, before it is placed.
    with tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False, encoding="utf-8") as f:
        f.write(text)
        trial = f.name
    try:
        code, _, err = run(["docker", "compose", "-f", "docker-compose.yml", "-f", trial,
                            "config", "-q"], cwd=folder)
    finally:
        os.unlink(trial)
    if code != 0:
        raise Stop("docker compose does not accept the new file; nothing was changed: "
                   + err.strip()[-300:])
    say(f"Would write {override}:")
    for line in text.splitlines():
        say(f"    {line}")
    say(f"Then make the database container again (docker compose up -d {service}): "
        "the CRM is without its database for some seconds.")
    if not args.apply:
        say("DRY RUN: nothing was changed. Run again with --apply.")
        return
    override.write_text(text, encoding="utf-8")
    recreate(folder, service)
    if not wait_for_database():
        raise Stop("STOP: the database did not answer within 90 seconds. Undo with: "
                   "python3 crm_db_reader.py undo-port --apply")
    now = published()
    say(f"Published now: {', '.join(now) or 'nowhere'}.")
    if now != [f"{address}:{DB_PORT}"]:
        raise Stop("STOP: the port is not published as intended. Tell the coordinator exactly the line above.")
    say("Done. The database answers, and its port is on the private address only.")


def cmd_undo_port(args: argparse.Namespace) -> None:
    folder, service = compose_place()
    override = folder / OVERRIDE_NAME
    say(f"Published today: {', '.join(published()) or 'nowhere'}.")
    if not override.exists():
        say(f"{override} does not exist; nothing to undo.")
        return
    if MARK not in override.read_text(encoding="utf-8"):
        raise Stop(f"STOP: {override} was not written by this script. Nothing was changed.")
    if not args.apply:
        say(f"DRY RUN: would delete {override} and make the database container again "
            "(the CRM is without its database for some seconds). Run again with --apply.")
        return
    override.unlink()
    recreate(folder, service)
    if not wait_for_database():
        raise Stop("STOP: the database did not answer within 90 seconds. Tell the coordinator.")
    say(f"Done. Published now: {', '.join(published()) or 'nowhere'}.")


# --------------------------------------------------------------------------
# status: reads only
# --------------------------------------------------------------------------

def cmd_status(_args: argparse.Namespace) -> None:
    say("== Fact 1: is the database's port published anywhere today?")
    say(f"   Docker publishes it at: {', '.join(published()) or 'nowhere'}")
    code, out, _ = run(["ss", "-ltnH"])
    listening = [line.split()[3] for line in out.splitlines()
                 if code == 0 and len(line.split()) > 3 and line.split()[3].endswith(f":{DB_PORT}")]
    say(f"   This server listens for it at: {', '.join(listening) or 'nowhere'}")

    say("== Fact 2: does the database accept encrypted connections?")
    variables = dict((r[0], r[1] if len(r) > 1 else "") for r in rows(
        "SHOW GLOBAL VARIABLES WHERE Variable_name IN "
        "('have_ssl','version','require_secure_transport','tls_version');"))
    for name in ("version", "have_ssl", "tls_version", "require_secure_transport"):
        say(f"   {name}: {variables.get(name, '(not reported)')}")
    say("   Encrypted connections are accepted when have_ssl reads YES.")

    say("== This server's addresses (the private one is the 10.x address that is not Docker's)")
    for name, address in server_addresses():
        kind = "private" if ipaddress.ip_address(address).is_private else "PUBLIC"
        say(f"   {name}: {address} ({kind})")

    say("== What this script has made")
    exists = reader_exists()
    say(f"   database user {READER}: {'exists' if exists else 'does not exist'}")
    if exists:
        database = database_name()
        whole, partial = current_grants(database)
        ssl = rows(f"SELECT ssl_type FROM mysql.user WHERE user = '{READER}' AND host = '%';")
        say(f"   it reads {len(whole)} whole tables and {len(partial)} tables by column; "
            f"must connect encrypted: {'yes' if ssl and ssl[0] and ssl[0][0] else 'NO'}")
    say(f"   password file {PASSWORD_FILE}: {'present' if PASSWORD_FILE.exists() else 'absent'}")
    try:
        folder, _service = compose_place()
        override = folder / OVERRIDE_NAME
        mine = override.exists() and MARK in override.read_text(encoding="utf-8")
        say(f"   {override}: " + ("written by this script" if mine else
                                  "EXISTS, not written by this script" if override.exists() else "absent"))
    except Stop as exc:
        say(f"   compose folder: {exc}")
    rules = firewall_rules()
    say(f"   firewall rules: {len(rules)}")
    for line in rules:
        say(f"      {line.strip()}")

    say("== Does anything on this server start the CRM while naming docker-compose.yml alone?")
    say("   (such a command would leave the override file out and unpublish the port)")
    code, out, _ = run(["sh", "-c",
                        "grep -rIl -E 'compose.*(-f|--file)[ =]' /etc/cron* /var/spool/cron "
                        "/usr/local/bin /usr/local/sbin /root/*.sh /opt 2>/dev/null | head -20"])
    for line in out.splitlines() or ["   none found"]:
        say(f"   {line.strip()}")
    say("Nothing was changed.")


# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="part", required=True)
    sub.add_parser("status").set_defaults(run=cmd_status)
    p = sub.add_parser("user")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--new-password", action="store_true",
                   help="give an existing user a new password (the old one stops working)")
    p.add_argument("--list", action="store_true", help="name every table read whole")
    p.set_defaults(run=cmd_user)
    p = sub.add_parser("firewall")
    p.add_argument("--private-address", required=True)
    p.add_argument("--admit", required=True, help="the application's private address or range")
    p.add_argument("--apply", action="store_true")
    p.set_defaults(run=cmd_firewall)
    p = sub.add_parser("port")
    p.add_argument("--private-address", required=True)
    p.add_argument("--without-firewall", action="store_true",
                   help="publish although this script's firewall rule is absent")
    p.add_argument("--apply", action="store_true")
    p.set_defaults(run=cmd_port)
    for name, fn in (("undo-user", cmd_undo_user), ("undo-firewall", cmd_undo_firewall),
                     ("undo-port", cmd_undo_port)):
        p = sub.add_parser(name)
        p.add_argument("--apply", action="store_true")
        p.set_defaults(run=fn)
    args = parser.parse_args(argv)
    try:
        args.run(args)
    except Stop as exc:
        say(scrubbed(str(exc)))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
