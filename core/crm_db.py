"""A read-only connection to the chapter CRM's own database (#141).

Plan: ``prds/141-list-contact-fields-plan.md`` (rulings LF4, LF5, LF6; "The
chosen design" section 1). Server side: ``prds/141-crm-database-access-plan.md``
and ``scripts/crm_db_reader.py``.

The chapter's CRM keeps its records in a MariaDB database on the CRM server.
This module is the one way the application reads that database directly. It is
written to be shared and, at task 1, **nothing calls it but the probe at
System Settings**.

THE RULES IT KEEPS
==================
* **One pool per process** (per event loop, in the manner of
  ``core/store.shared_engine``). ``dispose`` closes it, from the web
  lifespan's end and the worker's exit.
* **Nothing connects while a connection setting is empty.** ``connection``
  answers ``None`` and ``query`` raises ``NotConfigured``.
* **Reading only, three times over.** The database user is granted reading
  and nothing else (the server script); every connection opens with
  ``SET SESSION TRANSACTION READ ONLY``; and ``query`` refuses a statement
  that does not start with SELECT or WITH.
* **Encrypted.** The connection is made with TLS or not at all. The server's
  certificate is NOT checked against an authority: MariaDB makes its own
  certificate, which no authority signed. The path is DigitalOcean's private
  network (LF6), and the database user is created with REQUIRE SSL, so the
  database itself refuses an unencrypted sign-in.
* **Every query carries a time limit** (``CRM_DB_QUERY_SECONDS``, ten by
  default), enforced by the database (``SET STATEMENT max_statement_time``),
  with a slightly longer limit in this process in case the database does not
  answer at all.
* **The password never leaves this module in words.** No message, log line or
  ``repr`` holds it; every message taken from the driver is scrubbed of it.
"""

from __future__ import annotations

import asyncio
import logging
import re
import ssl
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence

log = logging.getLogger("cbm_intake.crm_db")

DEFAULT_PORT = 3306
DEFAULT_QUERY_SECONDS = 10
#: ``CRM_DB_QUERY_SECONDS`` is held to this range.
MIN_QUERY_SECONDS, MAX_QUERY_SECONDS = 1, 120
#: How long this process waits beyond the database's own limit.
CLIENT_GRACE_SECONDS = 2.0
CONNECT_TIMEOUT_SECONDS = 5
POOL_SIZE = 3
POOL_MAX_OVERFLOW = 2
#: A pooled connection is replaced after this long, so a changed grant or a
#: restarted database is picked up without a restart of the application.
POOL_RECYCLE_SECONDS = 300

#: The settings a connection needs, with the words System Settings uses.
CONNECTION_KEYS: tuple[tuple[str, str], ...] = (
    ("crm_db_host", "CRM database address"),
    ("crm_db_name", "CRM database name"),
    ("crm_db_user", "CRM database user"),
    ("crm_db_password", "CRM database password"),
)

_MASK = "(the password)"
_READS = re.compile(r"\s*(select|with)\b", re.IGNORECASE)


# --- errors ------------------------------------------------------------------
# Every message here is safe to show to a member and to write to the log.

class CrmDbError(Exception):
    """The CRM's database could not answer."""


class NotConfigured(CrmDbError):
    """A connection setting is empty, so nothing connects."""


class Unreachable(CrmDbError):
    """No connection could be made (network, address, port, encryption)."""


class Refused(CrmDbError):
    """The database answered and refused the sign-in or the statement."""


class TimedOut(CrmDbError):
    """The query ran past its time limit and was stopped."""


# --- the connection's settings --------------------------------------------

@dataclass(frozen=True)
class Connection:
    host: str
    port: int
    name: str
    user: str
    password: str = field(repr=False)

    def scrub(self, text: Any) -> str:
        """``text`` with the password taken out, whatever put it there."""
        out = str(text)
        if self.password:
            out = out.replace(self.password, _MASK)
        return out


def missing(settings: Any) -> list[str]:
    """The labels of the connection settings that are still empty."""
    return [label for key, label in CONNECTION_KEYS
            if not str(getattr(settings, key, "") or "").strip()]


def connection(settings: Any = None) -> Optional[Connection]:
    """The connection these settings describe, or None while any is empty."""
    if settings is None:
        from core.config import get_settings

        settings = get_settings()
    if missing(settings):
        return None
    try:
        port = int(getattr(settings, "crm_db_port", DEFAULT_PORT) or DEFAULT_PORT)
    except (TypeError, ValueError):
        port = DEFAULT_PORT
    return Connection(
        host=str(settings.crm_db_host).strip(),
        port=port,
        name=str(settings.crm_db_name).strip(),
        user=str(settings.crm_db_user).strip(),
        password=str(settings.crm_db_password),
    )


def configured(settings: Any = None) -> bool:
    return connection(settings) is not None


def query_seconds(settings: Any = None) -> int:
    """``CRM_DB_QUERY_SECONDS``, read on every query, held to a sane range."""
    if settings is None:
        from core.config import get_settings

        settings = get_settings()
    try:
        value = int(getattr(settings, "crm_db_query_seconds", DEFAULT_QUERY_SECONDS))
    except (TypeError, ValueError):
        value = DEFAULT_QUERY_SECONDS
    return max(MIN_QUERY_SECONDS, min(MAX_QUERY_SECONDS, value))


# --- the engine --------------------------------------------------------------

def _tls() -> ssl.SSLContext:
    """Encryption required; the certificate is not checked (module docstring)."""
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def make_engine(conn: Connection, **kwargs: Any):
    """An engine for ``conn``. The password travels inside a URL object whose
    text form masks it; statement values are kept out of every error."""
    from sqlalchemy.engine import URL
    from sqlalchemy.ext.asyncio import create_async_engine

    url = URL.create(
        "mysql+aiomysql", username=conn.user, password=conn.password,
        host=conn.host, port=conn.port, database=conn.name,
    )
    return create_async_engine(
        url,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={
            "ssl": _tls(),
            "connect_timeout": CONNECT_TIMEOUT_SECONDS,
            "charset": "utf8mb4",
            "init_command": "SET SESSION TRANSACTION READ ONLY",
        },
        **kwargs,
    )


_engine: Any = None
_engine_for: Optional[Connection] = None
_engine_loop: Any = None


async def _shared(conn: Connection):
    """THE pool of this process: one, for the running loop and ``conn``."""
    global _engine, _engine_for, _engine_loop
    loop = asyncio.get_running_loop()
    if _engine is not None and _engine_loop is not loop:
        # An earlier loop's pool is dropped, not closed: its connections
        # belong to that loop (only tests ever change loops).
        _engine = None
    if _engine is not None and _engine_for != conn:
        # A setting changed at System Settings: the old pool is closed.
        old, _engine = _engine, None
        await old.dispose()
    if _engine is None:
        _engine = make_engine(
            conn, pool_size=POOL_SIZE, max_overflow=POOL_MAX_OVERFLOW,
            pool_recycle=POOL_RECYCLE_SECONDS,
        )
        _engine_for, _engine_loop = conn, loop
    return _engine


async def dispose() -> None:
    """Close the pool of the running loop. Safe when there is none."""
    global _engine, _engine_for, _engine_loop
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    engine = _engine if _engine_loop is loop else None
    _engine, _engine_for, _engine_loop = None, None, None
    if engine is not None:
        await engine.dispose()


# --- errors from the driver, in plain words ------------------------------

#: The database's own numbers for "your sign-in or statement is refused".
_REFUSED_CODES = frozenset({1044, 1045, 1130, 1142, 1143, 1227, 1370, 1698, 1792, 4151})
#: ... and for "the statement ran past max_statement_time".
_TIMEOUT_CODES = frozenset({1969, 3024})


def _code(exc: BaseException) -> Optional[int]:
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        args = getattr(exc, "args", ())
        if args and isinstance(args[0], int):
            return args[0]
        exc = getattr(exc, "orig", None) or exc.__cause__ or exc.__context__
    return None


def _database_words(exc: BaseException) -> str:
    """The database's own message, without the statement SQLAlchemy appends."""
    orig = getattr(exc, "orig", None) or exc
    args = getattr(orig, "args", ())
    if len(args) >= 2 and isinstance(args[0], int):
        return f"{args[1]} (database message {args[0]})"
    text = str(orig).strip() or type(orig).__name__
    return text.splitlines()[0]


def _translate(exc: BaseException, conn: Connection, seconds: int) -> CrmDbError:
    """``exc`` as one of this module's errors, the password scrubbed out."""
    if isinstance(exc, CrmDbError):
        return exc
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)):
        return TimedOut(
            f"The CRM's database did not answer within {seconds} seconds, so the "
            "query was stopped.")
    code = _code(exc)
    words = conn.scrub(_database_words(exc))
    if code in _TIMEOUT_CODES:
        return TimedOut(
            f"The query ran longer than {seconds} seconds, so the CRM's database "
            "stopped it.")
    if code in _REFUSED_CODES:
        return Refused(f"The CRM's database refused: {words}")
    return Unreachable(
        f"Could not connect to the CRM's database at {conn.host}, port {conn.port}: {words}")


# --- reading -------------------------------------------------------------

def _limited(sql: str, seconds: int) -> str:
    """``sql`` as the database will run it: with its own time limit."""
    if not _READS.match(sql):
        raise ValueError("core.crm_db reads only: a statement must start with SELECT or WITH")
    if ";" in sql.rstrip().rstrip(";"):
        raise ValueError("core.crm_db runs one statement at a time")
    return f"SET STATEMENT max_statement_time={int(seconds)} FOR {sql.strip().rstrip(';')}"


async def _run(engine: Any, sql: str, params: Optional[Mapping[str, Any]],
               seconds: int) -> list[dict[str, Any]]:
    from sqlalchemy import text

    async def go() -> list[dict[str, Any]]:
        async with engine.connect() as db:
            result = await db.execute(text(_limited(sql, seconds)), dict(params or {}))
            return [dict(row) for row in result.mappings().all()]

    return await asyncio.wait_for(go(), seconds + CLIENT_GRACE_SECONDS)


async def query(sql: str, params: Optional[Mapping[str, Any]] = None, *,
                settings: Any = None, seconds: Optional[int] = None) -> list[dict[str, Any]]:
    """Run one SELECT against the CRM's database and return its rows.

    ``sql`` is written by the application, never taken from a request; every
    value goes in ``params`` (named, as ``:name``). Raises ``NotConfigured``,
    ``Unreachable``, ``Refused`` or ``TimedOut``, each with words fit to show.
    """
    conn = connection(settings)
    if conn is None:
        raise NotConfigured("The CRM database connection is not set up at System Settings.")
    limit = seconds if seconds is not None else query_seconds(settings)
    limit = max(MIN_QUERY_SECONDS, min(MAX_QUERY_SECONDS, int(limit)))
    _limited(sql, limit)  # refuse a write before anything connects
    try:
        return await _run(await _shared(conn), sql, params, limit)
    except Exception as exc:  # noqa: BLE001 — every failure leaves in plain words
        error = _translate(exc, conn, limit)
        log.warning("crm database query failed: %s", error)
        raise error from None


# --- the probe System Settings runs on Save -------------------------------

READ_ONLY = "read_only"
CANNOT_CONNECT = "cannot_connect"
SIGN_IN_REFUSED = "sign_in_refused"
CAN_WRITE = "can_write"
NOT_ENCRYPTED = "not_encrypted"
CANNOT_TELL = "cannot_tell"

#: The only privileges a read-only user may hold.
_READING_PRIVILEGES = frozenset({"USAGE", "SELECT"})
_GRANT = re.compile(r"^\s*GRANT\s+(?P<what>.+?)\s+ON\s+(?P<on>.+?)\s+TO\s+(?P<rest>.*)$",
                    re.IGNORECASE | re.DOTALL)


@dataclass(frozen=True)
class Probe:
    answer: str
    detail: str


def _privileges(what: str) -> list[str]:
    """``SELECT (`a`, `b`), INSERT`` -> ``["SELECT", "INSERT"]``."""
    flat = re.sub(r"\([^)]*\)", "", what)
    return [" ".join(p.split()).upper() for p in flat.split(",") if p.strip()]


def more_than_reading(grants: Sequence[str]) -> list[str]:
    """What the grant lines allow beyond reading, as short words; empty when
    the user is read-only. Never returns a grant line itself: the first line
    carries the user's password hash.

    Anything this cannot read as "reading only" counts as more than reading:
    a role, WITH GRANT OPTION, a line of an unknown shape.
    """
    found: list[str] = []

    def add(word: str) -> None:
        if word not in found:
            found.append(word)

    for line in grants:
        text = str(line).strip()
        if not text or text.upper().startswith("SET DEFAULT ROLE"):
            continue
        m = _GRANT.match(text)
        if m is None:
            add("a role" if text.upper().startswith("GRANT") else "a privilege that could not be read")
            continue
        for privilege in _privileges(m.group("what")):
            if privilege not in _READING_PRIVILEGES:
                add(privilege)
        if re.search(r"\bWITH\s+GRANT\s+OPTION\b", m.group("rest"), re.IGNORECASE):
            add("GRANT OPTION")
    return found


async def _rows(db: Any, sql: str) -> list[tuple]:
    from sqlalchemy import text

    return [tuple(row) for row in (await db.execute(text(sql))).all()]


async def probe(conn: Connection, seconds: int = DEFAULT_QUERY_SECONDS) -> Probe:
    """Try ``conn`` and say what it is. Never raises, never writes.

    Read-only is proven by READING the user's own grants (``SHOW GRANTS``), not
    by attempting a write: a probe must never change the database it is
    judging. Its limits are in ``prds/141-crm-database-access-plan.md``.
    """
    from sqlalchemy.pool import NullPool

    engine = make_engine(conn, poolclass=NullPool)
    try:
        async def go() -> Probe:
            async with engine.connect() as db:
                cipher = await _rows(db, "SHOW SESSION STATUS LIKE 'Ssl_cipher'")
                if not (cipher and str(cipher[0][1] or "").strip()):
                    return Probe(NOT_ENCRYPTED,
                                 "Connected, but the connection is not encrypted, so it is not used.")
                tables = await _rows(
                    db, "SELECT COUNT(*) FROM information_schema.tables "
                        "WHERE table_schema = DATABASE()")
                count = int(tables[0][0]) if tables else 0
                grants = [str(row[0]) for row in await _rows(db, "SHOW GRANTS")]
                extra = more_than_reading(grants)
                everyone = ""
                try:
                    extra += [f"{p} (granted to every user)" for p in more_than_reading(
                        [str(row[0]) for row in await _rows(db, "SHOW GRANTS FOR PUBLIC")])]
                except Exception:  # noqa: BLE001 — older MariaDB, or nothing granted to PUBLIC
                    everyone = " What is granted to every user of the database could not be read."
                if extra:
                    return Probe(
                        CAN_WRITE,
                        "Connected, but this database user may do more than read "
                        f"({', '.join(extra)}). The application only accepts a user "
                        "that can read and nothing else.")
                if not grants:
                    return Probe(CANNOT_TELL,
                                 "Connected, but the database did not say what this user may do.")
                if count == 0:
                    return Probe(
                        READ_ONLY,
                        "Connected, encrypted and read-only, but this user can read no "
                        "table yet." + everyone)
                return Probe(
                    READ_ONLY,
                    f"Connected, encrypted and read-only. This user can read {count} "
                    "tables." + everyone)

        return await asyncio.wait_for(go(), seconds + CLIENT_GRACE_SECONDS)
    except Exception as exc:  # noqa: BLE001 — a probe answers, it never raises
        error = _translate(exc, conn, seconds)
        if isinstance(error, Refused):
            return Probe(SIGN_IN_REFUSED, str(error))
        return Probe(CANNOT_CONNECT, str(error))
    finally:
        try:
            await engine.dispose()
        except Exception:  # noqa: BLE001
            pass
