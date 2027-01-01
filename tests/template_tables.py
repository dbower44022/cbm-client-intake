"""The migrations of the email template reviews (#179), for the tests that make
the tables in Postgres by the migrations themselves, in order."""

from __future__ import annotations

import fcntl
import importlib.util
import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from core.store import make_async_engine

URL = os.environ.get("TEST_DATABASE_URL")
VERSIONS = Path(__file__).resolve().parent.parent / "alembic/versions"
NAMES = ("0081_email_template_drafts", "0082_template_comments", "0083_central_templates", "0084_template_notify",
         "0085_shared_templates")
TEXT = "\n".join((VERSIONS / f"{n}.py").read_text() for n in NAMES)


def migration(name: str):
    spec = importlib.util.spec_from_file_location(name, VERSIONS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


async def migrate(step: str) -> None:
    """``upgrade`` or ``downgrade``, through every one of :data:`NAMES`."""
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    def run(conn):
        with Operations.context(MigrationContext.configure(conn)):
            for name in NAMES if step == "upgrade" else reversed(NAMES):
                getattr(migration(name), step)()
    engine = make_async_engine(URL)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(run)
    finally:
        await engine.dispose()


@asynccontextmanager
async def tables():
    """The tables, made and taken away again. One test file at a time: a run
    in parallel shares the one database."""
    with open(Path(tempfile.gettempdir()) / "cbm-template-tables.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        await migrate("upgrade")
        try:
            yield
        finally:
            await migrate("downgrade")


def has_column(table: str, column: str) -> bool:
    """Whether a migration makes it: by name, or with its step's helper."""
    step = column.rsplit("_by_id", 1)[0].rsplit("_by_name", 1)[0].rsplit("_at", 1)[0]
    return f'"{table}"' in TEXT and (f'"{column}"' in TEXT or f'_by("{step}")' in TEXT)


def test_order() -> None:
    before = None
    for name in NAMES:
        mod = migration(name)
        assert len(mod.revision) <= 32 and mod.revision == name and before in (None, mod.down_revision)
        before = name
