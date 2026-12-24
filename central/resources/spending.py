"""What Claude may cost a chapter in a month (#158; RD6, RD7): the assistant's
questions and the draft summaries, against one limit.

**The limit holds for calls made at the same moment.** Before Claude is asked,
the most that the call can cost is written down as spent (:func:`reserve`);
afterwards the true cost takes its place (:func:`settle`). Every call that is
paid for goes through both.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Mapping, Optional

from enrichment.research import prices

from .store import now_utc

if TYPE_CHECKING:
    from .service import Person

log = logging.getLogger("cbm_intake.central.resources")

#: Of the month's limit: from here the chapter is warned (RD7).
WARN_AT = 0.8
#: Of text in bytes, reckoned high: a token is about four of them.
BYTES_PER_TOKEN = 2.0
#: Why a call is not made (:func:`reserve`).
OFF, QUESTIONS, MONEY = "off", "questions", "money"

#: One call of a chapter at a time reads the limits and writes its own cost.
#: This holds within one process; :func:`reserve` looks again for the others.
locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)


def text_tokens(text: str) -> float:
    return len(text.encode()) / BYTES_PER_TOKEN


def most_cost(sent: Mapping[str, Any], file_tokens: float = 0) -> float:
    """The most this request can cost, reckoned high. ``file_tokens`` is for a
    file that goes with it and is not in ``sent``."""
    tokens = text_tokens(json.dumps(sent, ensure_ascii=False)) + 1_000 + file_tokens
    read, write, _ = prices(sent["model"], tokens)
    return (tokens * read + sent["max_tokens"] * write) / 1_000_000


async def month(store: Any, settings: Any, chapter_id: str, now: datetime) -> tuple[datetime, float, float]:
    """The month, the chapter's limit and what it has spent, questions and
    summaries together."""
    start = now.astimezone(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    own = await store.get("chapter", chapter_id)
    limit = own["monthly_limit"] if own and own["monthly_limit"] is not None \
        else settings.resources_assistant_default_budget
    return start, float(limit), await store.spent(chapter_id, start)


async def usage(store: Any, settings: Any, chapter_id: str,
                now: Optional[datetime] = None) -> dict[str, Any]:
    """What Claude cost this chapter this month, against its limit (RD7)."""
    start, limit, spent = await month(store, settings, chapter_id, now or now_utc())
    return {"month": f"{start:%Y-%m}", "limit": round(limit, 2), "spent": round(spent, 2),
            "warning": limit > 0 and spent >= WARN_AT * limit}


async def reserve(store: Any, settings: Any, person: Person, values: Mapping[str, Any], most: float,
                  when: datetime, *, asks: Optional[int] = None) -> tuple[str, str]:
    """Write a call down with the most it can cost. ``values`` say what it is:
    its kind, its model and what it is about. ``asks`` is how many questions a
    client may ask in a month. Answers the row's id, or "" and why not."""
    async def used() -> tuple[float, int]:
        spent = await store.spent(person.chapter_id, start)
        return spent, 0 if asks is None else await store.questions(person.chapter_id, person.engagement_id, start)

    start, limit, _ = await month(store, settings, person.chapter_id, when)
    if limit <= 0 or asks is not None and asks <= 0:
        return "", OFF
    async with locks[person.chapter_id]:
        spent, asked = await used()
        if asks is not None and asked >= asks:
            return "", QUESTIONS
        if spent + most > limit:
            return "", MONEY
        row = await store.add("ai_use", {"at": when, **person.columns, **values,
                                         "model": values["model"][:64], "cost": most})
        spent, asked = await used()
        if spent > limit + 1e-9 or asks is not None and asked > asks:   # another process was as quick
            await store.change("ai_use", row["id"], {"kind": "refused", "cost": 0.0})
            return "", QUESTIONS if asks is not None and asked > asks else MONEY
        return row["id"], ""


async def settle(store: Any, row_id: str, model: str, cost: Optional[float], *, answered: bool = True) -> None:
    """The true cost in place of the most it could be. When the cost is not
    known (None), or this fails, the higher figure stands."""
    values: dict[str, Any] = {"model": model[:64]}
    if cost is not None:
        values["cost"] = cost
    if not answered:
        values["kind"] = "unanswered"
    try:
        await store.change("ai_use", row_id, values)
    except Exception as exc:  # noqa: BLE001 — the answer is still the person's
        log.error("resources: the cost of a call was not written (%s)", type(exc).__name__)


async def warning(store: Any, settings: Any, chapter_id: str, when: datetime) -> Optional[dict[str, Any]]:
    """What to tell the chapter's administrators, the first time in a month that
    80 percent of its limit is spent (RD7); None every other time. **Only for an
    answer that goes to the chapter**: once told, it is not told again."""
    try:
        async with locks[chapter_id]:
            now = await usage(store, settings, chapter_id, when)
            own = await store.get("chapter", chapter_id)
            if not now["warning"] or own and own["warned_month"] == now["month"]:
                return None
            await store.set_chapter(chapter_id, {"warned_month": now["month"]})
        return {k: now[k] for k in ("month", "limit", "spent")}
    except Exception as exc:  # noqa: BLE001 — the next call tries again
        log.error("resources: the 80 percent warning could not be settled (%s)", type(exc).__name__)
        return None
