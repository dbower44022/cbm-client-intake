"""The Reminders each member has dismissed (``HOME_REMINDER_RULES``;
prds/164-dismiss-reminders-plan.md, rulings DR6, DR14, DR15 and DR20).

One row per member per Reminder key, kept for good. ``detail`` is null, but
for a staff queue it is ``{"ids": [...]}``: what was waiting when the member
dismissed the row, so it returns when something else joins the queue.

Feedback answers, report news and courses keep their own stores
(``feedback/store.py``, ``reporting/store.py``, ``courses/store.py``).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, Column, DateTime, String, Table, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from core.config import Settings
from core.store import metadata, shared_engine

home_reminder_dismissal = Table(
    "home_reminder_dismissal",
    metadata,
    Column("user_id", String(64), primary_key=True),
    Column("key", String(200), primary_key=True),
    Column("detail", JSON(none_as_null=True)),
    Column("at", DateTime(timezone=True), nullable=False),
)


class ReminderStore:
    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def dismissed(self, user_id: str) -> dict[str, Any]:
        """Key → detail, for everything this member dismissed."""
        t = home_reminder_dismissal
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(t.c.key, t.c.detail).where(t.c.user_id == user_id))).all()
        return {r[0]: r[1] for r in rows}

    async def dismiss(self, user_id: str, key: str, detail: Optional[dict[str, Any]] = None) -> None:
        """Dismissing again replaces the detail: a queue's newer items."""
        row = {"detail": detail, "at": datetime.now(timezone.utc)}
        stmt = pg_insert(home_reminder_dismissal).values(user_id=user_id, key=key, **row)
        async with self._engine.begin() as conn:
            await conn.execute(stmt.on_conflict_do_update(index_elements=["user_id", "key"], set_=row))


_stores: dict[str, ReminderStore] = {}
_override: Optional[Any] = None


def reminder_store(settings: Settings):
    """One store per process when a database is configured, else None."""
    if _override is not None:
        return _override
    if not settings.store_enabled:
        return None
    store = _stores.get(settings.database_url)
    if store is None:
        store = _stores[settings.database_url] = ReminderStore(settings.database_url)
    return store


def use(store: Optional[Any]) -> None:
    """Tests: serve ``store`` in place of the Postgres one (None restores)."""
    global _override
    _override = store
