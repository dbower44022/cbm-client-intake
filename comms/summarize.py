"""Optional AI layer: per-conversation summaries via the Claude API.

Gated by ``COMMS_AI_SUMMARY`` (default off) — with the flag off this module is
never invoked, no ``ANTHROPIC_API_KEY`` is needed, and no email content leaves
Google/the CRM (plan §5.6). When on, the worker runs a pass after each sync:
every conversation whose ``summarizedAt`` is null (new, or re-opened by a new
message) gets a 2–4 sentence summary, an Open/Closed/Uncertain status, action
items, and topic tags — written back onto the ``CConversation`` record.

Structured outputs via ``client.messages.parse`` (schema-validated — no
JSON-in-prompt parsing).

**Only a real answer stamps ``summarizedAt``** (#163). A failure leaves the
conversation as it was and is handled by who it would hit:

* **everyone, until somebody acts** (no credit, a spending limit, a refused
  key, an unknown model): the pass stops at once and the next try waits an
  hour, then two, up to six. A changed key or model is tried at once.
* **everyone, for now** (a rate limit, an overload, no connection): the pass
  stops, and waits five minutes, doubling up to an hour.
* **perhaps one conversation** (a timeout, a refused request, an answer cut
  off or unreadable, a refused CRM write): the conversation is set aside and
  the pass goes on, for ``MAX_TRIES`` tries in all, until a new message arrives
  on it. Two different conversations failing with no real answer between them
  is taken as a failure for everyone.

What is waiting is kept in ``app_config`` under ``STATE_KEY``, so a restart
does not begin again; without a database the process remembers it.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, ValidationError

from core.espo import EspoError

from .crm import COMMUNICATION, CONVERSATION, CONVERSATION_FK

from core.branding import MODE_TEXT, render as render_branding
from core.config import get_settings

log = logging.getLogger("cbm_intake.comms.summarize")

_BATCH = 20            # conversations per pass
_MAX_CHARS = 6000      # transcript cap sent to the model
_HEAD, _TAIL = 2, 3    # long threads: first 2 + last 3 messages
_TIMEOUT = 60.0        # one answer, seconds; the pass shares the worker's loop
_PAGE = 200            # the CRM refuses a larger page (403)

STATE_KEY = "comms_summary_state"
MAX_TRIES = 3          # for one conversation, until a new message arrives on it
_ASIDE = (timedelta(hours=1), timedelta(hours=24))   # after the first and second failure

EVERYONE, BUSY, ONE = "everyone", "busy", "one"
#: kind -> (first wait, longest wait); each stop in a row doubles the wait.
_WAITS = {EVERYONE: (timedelta(hours=1), timedelta(hours=6)),
          BUSY: (timedelta(minutes=5), timedelta(hours=1))}

_SYSTEM_TEMPLATE = """You are an analyst for {{org}}, a nonprofit
whose mentors advise small-business clients. You are given one email
conversation between a manager and their client/partner/sponsor contacts.

Summarize it for the manager's record view:
- status: "Open" if anything appears unresolved or awaiting a reply, "Closed"
  only when the thread clearly concluded, "Uncertain" if you cannot tell.
  When in doubt, prefer "Open".
- summary: 2-4 plain sentences. What the conversation is about and where it
  stands. No preamble.
- action_items: concrete next steps mentioned or clearly implied (empty list
  if none). Each a short imperative phrase.
- key_topics: 1-4 short tags (e.g. "financing", "hiring", "session scheduling")."""


class ConversationSummary(BaseModel):
    status: Literal["Open", "Closed", "Uncertain"]
    summary: str
    action_items: list[str]
    key_topics: list[str]


def _now_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _transcript(messages: list[dict[str, Any]]) -> str:
    """A compact plain-text transcript (oldest first, head+tail on long threads)."""
    msgs = sorted(messages, key=lambda m: m.get("sentAt") or "")
    if len(msgs) > _HEAD + _TAIL:
        kept = msgs[:_HEAD] + [{"_gap": len(msgs) - _HEAD - _TAIL}] + msgs[-_TAIL:]
    else:
        kept = msgs
    lines: list[str] = []
    for m in kept:
        if "_gap" in m:
            lines.append(f"[... {m['_gap']} earlier messages omitted ...]")
            continue
        who = m.get("fromName") or m.get("fromAddress") or "?"
        body = _strip_html(m.get("bodyCleaned") or m.get("snippet") or "")
        lines.append(f"--- {m.get('sentAt') or ''} | {who} ({m.get('direction')}) ---\n{body}")
    text = "\n\n".join(lines)
    return text[:_MAX_CHARS]


def _strip_html(html: str) -> str:
    import re

    text = re.sub(r"<br\s*/?>", "\n", html)
    text = re.sub(r"</p\s*>", "\n\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    import html as html_mod

    return html_mod.unescape(text).strip()


class Unreadable(Exception):
    """Anthropic answered, and the answer is not a summary."""


async def summarize_conversation(
    anthropic_client: Any, model: str, messages: list[dict[str, Any]]
) -> ConversationSummary:
    try:
        response = await anthropic_client.messages.parse(
            model=model,
            max_tokens=1024,
            system=render_branding(_SYSTEM_TEMPLATE, get_settings(), MODE_TEXT),
            messages=[{"role": "user", "content": _transcript(messages)}],
            output_format=ConversationSummary,
        )
    except ValidationError:
        # Not the error's own text: it quotes the answer, which is mail content.
        raise Unreadable("the answer was cut off or could not be read") from None
    if response.stop_reason not in ("end_turn", "stop_sequence"):
        raise Unreadable(f"the answer stopped early ({response.stop_reason})")
    result = response.parsed_output
    if result is None or not result.summary.strip():
        raise Unreadable("the answer held no summary")
    return result


def classify(exc: Exception) -> tuple[str, str]:
    """Who a failure would hit (``EVERYONE``, ``BUSY`` or ``ONE``), and what
    happened in plain words."""
    import anthropic

    if isinstance(exc, anthropic.APIStatusError):
        code, message = _error_code(exc), str(exc).lower()
        # A credit balance or a spending limit is a plain 400 with no code of
        # its own, so its documented words are read. If they ever change, the
        # two-in-a-row rule still stops the pass, a call later.
        if (code == "enforced_spend_limit_reached" or exc.status_code == 402
                or exc.type == "billing_error"
                or "credit balance is too low" in message or "api usage limits" in message):
            return EVERYONE, "the Anthropic account has no credit left or has reached a spending limit"
        if isinstance(exc, anthropic.AuthenticationError):
            return EVERYONE, "Anthropic refused the API key (HTTP 401)"
        if isinstance(exc, anthropic.PermissionDeniedError):
            return EVERYONE, "the Anthropic API key is not allowed to do this (HTTP 403)"
        if isinstance(exc, anthropic.NotFoundError):
            return EVERYONE, "Anthropic does not know the summary model (HTTP 404)"
        if isinstance(exc, anthropic.RateLimitError):
            return BUSY, "Anthropic's rate limit was reached (HTTP 429)"
        if exc.status_code in (503, 529) or exc.type == "overloaded_error":
            return BUSY, f"Anthropic is overloaded (HTTP {exc.status_code})"
        return ONE, f"Anthropic answered HTTP {exc.status_code}: {str(exc)[:200]}"
    if isinstance(exc, anthropic.APITimeoutError):
        return ONE, "Anthropic did not answer in time"
    if isinstance(exc, anthropic.APIConnectionError):
        return BUSY, "Anthropic could not be reached"
    if isinstance(exc, Unreadable):
        return ONE, str(exc)
    if isinstance(exc, EspoError):
        return ONE, f"the CRM refused: {exc}"
    return ONE, f"{type(exc).__name__}: {str(exc)[:200]}"


def _error_code(exc: Any) -> Optional[str]:
    body = exc.body if isinstance(exc.body, dict) else {}
    err = body.get("error")
    details = err.get("details") if isinstance(err, dict) else None
    return details.get("error_code") if isinstance(details, dict) else None


def _unbilled(exc: Exception) -> bool:
    """Refused before the model ran, so trying again costs nothing."""
    return 400 <= (getattr(exc, "status_code", None) or 0) < 500


#: The waiting state of a process with no database (and a copy of the last one).
_MEMORY: dict[str, Any] = {}


class _State:
    """What is waiting. ``pause``: no call before ``until``. ``aside``: each
    conversation that failed, with its tries and its message count then.
    ``streak``: conversations that failed since the last real answer."""

    def __init__(self, store: Any, using: str) -> None:
        self._store = store
        self._using = using
        self.pause: dict[str, Any] = {}
        self.aside: dict[str, dict[str, Any]] = {}
        self.streak: dict[str, bool] = {}      # id -> was the try free

    async def load(self) -> None:
        data: Optional[dict[str, Any]] = None
        if self._store is not None:
            try:
                data = await self._store.get_json(STATE_KEY)
            except Exception as exc:  # noqa: BLE001 — the process's own copy serves
                log.warning("summaries: the waiting state could not be read: %s", exc)
        data = data if data is not None else dict(_MEMORY)
        # Another key or model: what failed before says nothing about it.
        if data.get("using") == self._using:
            self.pause = dict(data.get("pause") or {})
            self.aside = {k: dict(v) for k, v in (data.get("aside") or {}).items()}
            self.streak = dict(data.get("streak") or {})

    async def save(self) -> None:
        data = {"using": self._using, "pause": self.pause, "aside": self.aside, "streak": self.streak}
        _MEMORY.clear()
        _MEMORY.update(data)
        if self._store is not None:
            try:
                await self._store.set_json(STATE_KEY, data)
            except Exception as exc:  # noqa: BLE001
                log.warning("summaries: the waiting state could not be kept: %s", exc)

    def waiting(self, now: datetime) -> bool:
        return bool(self.pause) and now < datetime.fromisoformat(self.pause["until"])

    def stop(self, kind: str, reason: str, now: datetime) -> None:
        times = self.pause.get("times", 0) + 1 if self.pause.get("kind") == kind else 1
        first, longest = _WAITS[kind]
        until = now + min(longest, first * 2 ** min(times - 1, 10))
        self.pause = {"kind": kind, "reason": reason, "times": times, "until": until.isoformat()}

    def usable(self, conv: dict[str, Any], now: datetime) -> bool:
        count = int(conv.get("messageCount") or 0)
        entry = self.aside.get(conv["id"])
        if not count or entry is None:
            return bool(count)
        if entry["messages"] != count:          # a new message: begin again
            del self.aside[conv["id"]]
            return True
        return entry["tries"] < MAX_TRIES and now >= datetime.fromisoformat(entry["until"])

    def failed(self, conv: dict[str, Any], free: bool, now: datetime) -> int:
        tries = self.aside.get(conv["id"], {}).get("tries", 0) + 1
        wait = _ASIDE[min(tries, len(_ASIDE)) - 1]
        self.aside[conv["id"]] = {"tries": tries, "messages": int(conv.get("messageCount") or 0),
                                  "until": (now + wait).isoformat()}
        self.streak[conv["id"]] = free
        return tries

    def forgive(self, now: datetime) -> None:
        """The free refusals in the streak were probably not their
        conversations' fault: they begin again in a day, and others go first."""
        for cid, free in self.streak.items():
            if free and cid in self.aside:
                self.aside[cid]["tries"] = 0
                self.aside[cid]["until"] = (now + _ASIDE[-1]).isoformat()
        self.streak = dict(list(self.streak.items())[-1:])

    def answered(self, conv_id: str) -> bool:
        """A real answer. True when there was something to clear."""
        had = bool(self.pause or self.streak or conv_id in self.aside)
        self.pause, self.streak = {}, {}
        self.aside.pop(conv_id, None)
        return had


async def _next_batch(espo: Any, state: _State, now: datetime) -> list[dict[str, Any]]:
    """The newest conversations to try now. Reads on past the ones set aside
    and the empty ones, which would otherwise fill every pass."""
    batch: list[dict[str, Any]] = []
    size = min(_PAGE, _BATCH + len(state.aside))
    offset = 0
    while True:
        data = await espo.list(
            CONVERSATION,
            where=[{"type": "isNull", "attribute": "summarizedAt"}],
            select="name,messageCount",
            max_size=size,
            offset=offset,
            order_by="lastMessageAt",
            order="desc",
        )
        rows = data.get("list", [])
        batch += [r for r in rows if state.usable(r, now)]
        if len(batch) >= _BATCH or len(rows) < size:
            return batch[:_BATCH]
        offset += size
        size = _PAGE


async def _summarize_one(client: Any, model: str, espo: Any, conv_id: str) -> None:
    msgs = await espo.list(
        COMMUNICATION,
        where=[{"type": "equals", "attribute": CONVERSATION_FK, "value": conv_id}],
        select="sentAt,direction,fromName,fromAddress,snippet,bodyCleaned",
        max_size=50,
        order_by="sentAt",
    )
    result = await summarize_conversation(client, model, msgs.get("list", []))
    await espo.update(
        CONVERSATION,
        conv_id,
        {
            "conversationStatus": result.status,
            "summary": result.summary,
            "actionItems": "\n".join(result.action_items),
            "keyTopics": ", ".join(result.key_topics)[:100],
            "summarizedAt": _now_stamp(),
        },
    )


async def run_summary_pass(
    settings: Any, espo: Any, store: Any = None, *, now: Optional[datetime] = None
) -> int:
    """Summarize the next conversations with ``summarizedAt`` null. Returns the
    count. ``store`` is the ``core.app_config`` store, or None."""
    if not (settings.comms_ai_summary and settings.anthropic_api_key):
        return 0
    import anthropic

    now = now or datetime.now(timezone.utc)
    model = settings.summary_model
    using = hashlib.sha256(f"{settings.anthropic_api_key}|{model}".encode()).hexdigest()[:16]
    state = _State(store, using)
    await state.load()
    if state.waiting(now):
        return 0
    batch = await _next_batch(espo, state, now)
    if not batch:
        return 0

    done = 0
    stopped = ""
    async with anthropic.AsyncAnthropic(
        api_key=settings.anthropic_api_key, timeout=_TIMEOUT, max_retries=1
    ) as client:
        for conv in batch:
            try:
                await _summarize_one(client, model, espo, conv["id"])
            except Exception as exc:  # noqa: BLE001 — sorted by classify; never marks
                kind, reason = classify(exc)
                if kind == ONE:
                    tries = state.failed(conv, _unbilled(exc), now)
                    log.warning(
                        "summary of %s failed, try %d of %d: %s%s", conv["id"], tries, MAX_TRIES,
                        reason, "" if tries < MAX_TRIES else ". Left until a new message arrives on it.")
                    if len(state.streak) > 1:
                        kind = EVERYONE if all(state.streak.values()) else BUSY
                        state.forgive(now)
                        reason = "two conversations in a row failed; the last: " + reason
                if kind != ONE:
                    state.stop(kind, reason, now)
                    stopped = reason
                await state.save()
                if stopped:
                    break
            else:
                done += 1
                if state.answered(conv["id"]):
                    await state.save()
    if stopped:
        log.warning("AI summaries stopped: %s. No conversation was marked by it. Next try after %s UTC.",
                    stopped, state.pause["until"][:16].replace("T", " "))
    if done:
        log.info("summarized %d conversations", done)
    return done
