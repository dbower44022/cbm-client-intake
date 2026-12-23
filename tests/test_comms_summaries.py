"""AI conversation summaries: what a failure at Anthropic does (#163).

The real SDK client runs against a fake transport, so each failure is the
exception the SDK really raises; nothing leaves the machine.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import anthropic
import httpx
import pytest

from comms import summarize
from comms.crm import COMMUNICATION, CONVERSATION, CONVERSATION_FK
from comms.summarize import run_summary_pass
from core.espo import EspoError

NOW = datetime(2026, 12, 22, 23, 0, tzinfo=timezone.utc)


class Espo:
    """Conversations c0 (newest) to cN, one message each."""

    def __init__(self, n: int = 3, counts: dict[str, int] | None = None):
        self.convs = {
            f"c{i}": {"name": f"Thread {i}", "messageCount": 1, "summarizedAt": None,
                      "conversationStatus": "Open", "summary": None}
            for i in range(n)
        }
        for cid, count in (counts or {}).items():
            self.convs[cid]["messageCount"] = count
        self.refuse_writes: set[str] = set()
        self.reads = 0

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0, **kw):
        assert max_size <= 200
        self.reads += 1
        if entity == CONVERSATION:
            rows = [{"id": k, **v} for k, v in self.convs.items() if v["summarizedAt"] is None]
            return {"total": len(rows), "list": rows[offset:offset + max_size]}
        assert entity == COMMUNICATION and where[0]["attribute"] == CONVERSATION_FK
        cid = where[0]["value"]
        return {"list": [{"sentAt": "2026-12-01 10:00:00", "direction": "Inbound",
                          "fromName": "James", "bodyCleaned": f"about {cid}."}]}

    async def update(self, entity, record_id, payload):
        if record_id in self.refuse_writes:
            raise EspoError("HTTP 500")
        self.convs[record_id].update(payload)

    def marked(self):
        return [k for k, v in self.convs.items() if v["summarizedAt"]]


class Store:
    """The encrypted key-value store, in memory."""

    def __init__(self):
        self.rows = {}

    async def get_json(self, key):
        return json.loads(self.rows[key]) if key in self.rows else None

    async def set_json(self, key, value):
        self.rows[key] = json.dumps(value)


def answer(status="Open", summary="They are arranging a meeting.", stop="end_turn", text=None):
    text = text if text is not None else json.dumps(
        {"status": status, "summary": summary, "action_items": ["Reply"], "key_topics": ["financing"]})
    return httpx.Response(200, json={
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-4-8",
        "content": [{"type": "text", "text": text}] if text else [],
        "stop_reason": stop, "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 10}})


def error(status, kind, message="refused", code=None):
    err = {"type": kind, "message": message}
    if code:
        err["details"] = {"error_code": code}
    return httpx.Response(status, json={"type": "error", "error": err})


def timeout():
    raise httpx.ReadTimeout("slow")


def unreachable():
    raise httpx.ConnectError("no route")


@pytest.fixture
def api(monkeypatch):
    """``api.reply`` is a function of the conversation id; ``api.calls`` lists
    the ids sent."""
    real = anthropic.AsyncAnthropic
    ctl = SimpleNamespace(calls=[], reply=lambda cid: answer())

    def handler(request):
        text = json.loads(request.content)["messages"][0]["content"]
        cid = text.rsplit("about ", 1)[1].rstrip(".")
        ctl.calls.append(cid)
        return ctl.reply(cid)

    def client(**kw):
        kw["max_retries"] = 0
        return real(**kw, http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))

    monkeypatch.setattr(anthropic, "AsyncAnthropic", client)
    summarize._MEMORY.clear() if hasattr(summarize, "_MEMORY") else None
    return ctl


def cfg(**kw):
    return SimpleNamespace(**{"comms_ai_summary": True, "anthropic_api_key": "test",
                              "summary_model": "claude-opus-4-8", **kw})


#: Failures every conversation would meet: one call, then the pass stops.
EVERY = {
    "no credit (400)": lambda: error(400, "invalid_request_error",
                                     "Your credit balance is too low to access the Anthropic API."),
    "own spending limit (400)": lambda: error(400, "invalid_request_error",
                                              "You have reached your specified API usage limits."),
    "billing (402)": lambda: error(402, "billing_error"),
    "monthly spend cap (429)": lambda: error(429, "rate_limit_error", "You have reached your API usage limits",
                                             "enforced_spend_limit_reached"),
    "wrong key": lambda: error(401, "authentication_error", "invalid x-api-key"),
    "key not permitted": lambda: error(403, "permission_error"),
    "unknown model": lambda: error(404, "not_found_error", "model: opus"),
}
BUSY = {
    "rate limit": lambda: error(429, "rate_limit_error"),
    "overloaded": lambda: error(529, "overloaded_error"),
    "unreachable": unreachable,
}
#: Failures that may belong to one conversation.
ONE = {
    "timeout": timeout,
    "server error": lambda: error(500, "api_error"),
    "request refused": lambda: error(400, "invalid_request_error", "messages: bad"),
    "cut off": lambda: answer(text='{"status": "Open", "summ', stop="max_tokens"),
    "not readable": lambda: answer(text="I think it is open."),
    "no answer": lambda: answer(text="", stop="refusal"),
    "blank summary": lambda: answer(status="Uncertain", summary=" "),
}


@pytest.mark.parametrize("name", [*EVERY, *BUSY, *ONE])
async def test_a_failure_never_marks_a_conversation(api, name):
    api.reply = lambda cid: {**EVERY, **BUSY, **ONE}[name]()
    espo = Espo()
    assert await run_summary_pass(cfg(), espo) == 0
    assert espo.marked() == []
    assert {v["conversationStatus"] for v in espo.convs.values()} == {"Open"}


async def test_a_real_uncertain_is_kept(api):
    api.reply = lambda cid: answer(status="Uncertain")
    espo = Espo(1)
    assert await run_summary_pass(cfg(), espo) == 1
    assert espo.convs["c0"]["conversationStatus"] == "Uncertain"
    assert espo.convs["c0"]["summary"] and espo.convs["c0"]["summarizedAt"]


@pytest.mark.parametrize("name", EVERY)
async def test_a_failure_for_everyone_stops_at_once_and_waits_longer(api, name, caplog):
    api.reply = lambda cid: EVERY[name]()
    espo, store = Espo(5), Store()
    with caplog.at_level("INFO"):
        await run_summary_pass(cfg(), espo, store, now=NOW)
    assert api.calls == ["c0"]
    assert len([r for r in caplog.records if r.levelname == "WARNING"]) == 1
    # Nothing is asked for an hour; then one call, and two hours' wait.
    await run_summary_pass(cfg(), espo, store, now=NOW + timedelta(minutes=59))
    assert len(api.calls) == 1
    await run_summary_pass(cfg(), espo, store, now=NOW + timedelta(minutes=61))
    assert len(api.calls) == 2
    await run_summary_pass(cfg(), espo, store, now=NOW + timedelta(minutes=170))
    assert len(api.calls) == 2
    # Credit is back: everything is summarised, the first conversation too.
    api.reply = lambda cid: answer()
    assert await run_summary_pass(cfg(), espo, store, now=NOW + timedelta(minutes=182)) == 5


@pytest.mark.parametrize("name", BUSY)
async def test_a_passing_failure_is_tried_again_soon(api, name):
    api.reply = lambda cid: BUSY[name]()
    espo, store = Espo(5), Store()
    await run_summary_pass(cfg(), espo, store, now=NOW)
    assert len(api.calls) == 1
    api.reply = lambda cid: answer()
    assert await run_summary_pass(cfg(), espo, store, now=NOW + timedelta(minutes=6)) == 5


async def test_a_changed_key_or_model_is_tried_at_once(api):
    api.reply = lambda cid: EVERY["unknown model"]()
    espo, store = Espo(2), Store()
    await run_summary_pass(cfg(summary_model="opus"), espo, store, now=NOW)
    api.reply = lambda cid: answer()
    assert await run_summary_pass(cfg(), espo, store, now=NOW + timedelta(minutes=5)) == 2


@pytest.mark.parametrize("name", ONE)
async def test_one_bad_conversation_does_not_block_the_rest_nor_cost_for_ever(api, name):
    api.reply = lambda cid: ONE[name]() if cid == "c1" else answer()
    espo, store = Espo(4), Store()
    assert await run_summary_pass(cfg(), espo, store, now=NOW) == 3
    for hour in range(1, 400):
        await run_summary_pass(cfg(), espo, store, now=NOW + timedelta(hours=hour))
    assert api.calls.count("c1") == summarize.MAX_TRIES == 3
    assert espo.marked() == ["c0", "c2", "c3"]
    # A new message gives it another chance.
    espo.convs["c1"]["messageCount"] = 2
    api.reply = lambda cid: answer()
    assert await run_summary_pass(cfg(), espo, store, now=NOW + timedelta(hours=401)) == 1


@pytest.mark.parametrize("name", ONE)
async def test_two_in_a_row_stop_the_pass(api, name):
    """An unrecognised failure met by every conversation costs two calls."""
    api.reply = lambda cid: ONE[name]()
    espo, store = Espo(10), Store()
    await run_summary_pass(cfg(), espo, store, now=NOW)
    assert api.calls == ["c0", "c1"]


async def test_a_long_unrecognised_refusal_gives_no_conversation_up(api):
    api.reply = lambda cid: ONE["request refused"]()
    espo, store = Espo(3), Store()
    for hour in range(0, 24 * 40):
        await run_summary_pass(cfg(), espo, store, now=NOW + timedelta(hours=hour))
    api.reply = lambda cid: answer()
    for hour in range(24 * 40, 24 * 43):
        await run_summary_pass(cfg(), espo, store, now=NOW + timedelta(hours=hour))
    assert len(espo.marked()) == 3


async def test_a_refused_crm_write_is_not_paid_for_for_ever(api):
    espo, store = Espo(3), Store()
    espo.refuse_writes = {"c0"}
    for hour in range(0, 200):
        await run_summary_pass(cfg(), espo, store, now=NOW + timedelta(hours=hour))
    assert api.calls.count("c0") == 3
    assert espo.marked() == ["c1", "c2"]


async def test_empty_and_given_up_conversations_do_not_fill_the_batch(api):
    n = 260
    espo = Espo(n, counts={f"c{i}": 0 for i in range(250)})
    assert await run_summary_pass(cfg(), espo, Store(), now=NOW) == 10


async def test_without_a_database_the_process_remembers(api):
    api.reply = lambda cid: EVERY["wrong key"]()
    espo = Espo(3)
    await run_summary_pass(cfg(), espo, now=NOW)
    await run_summary_pass(cfg(), espo, now=NOW + timedelta(minutes=5))
    assert len(api.calls) == 1


async def test_a_state_that_cannot_be_kept_does_not_stop_the_pass(api):
    class Broken(Store):
        async def get_json(self, key):
            raise RuntimeError("database down")

        async def set_json(self, key, value):
            raise RuntimeError("database down")

    api.reply = lambda cid: ONE["timeout"]() if cid == "c0" else answer()
    espo = Espo(3)
    assert await run_summary_pass(cfg(), espo, Broken(), now=NOW) == 2


async def test_off_or_without_a_key_nothing_is_read(api):
    espo = Espo(1)
    assert await run_summary_pass(cfg(comms_ai_summary=False), espo) == 0
    assert await run_summary_pass(cfg(anthropic_api_key=""), espo) == 0
    assert espo.reads == 0


# --- scripts/reset_failed_summaries.py ---------------------------------------

class Marked:
    def __init__(self, rows):
        self.rows = {r["id"]: r for r in rows}

    async def list(self, entity, *, max_size, offset, **kw):
        rows = [r for r in self.rows.values() if r["summarizedAt"]]
        return {"list": [dict(r) for r in rows[offset:offset + max_size]]}

    async def get(self, entity, record_id, select=None):
        return dict(self.rows[record_id])

    async def update(self, entity, record_id, payload):
        self.rows[record_id].update(payload)


def _row(cid, status, summary):
    return {"id": cid, "conversationStatus": status, "summary": summary, "actionItems": None,
            "keyTopics": None, "summarizedAt": "2026-12-22 23:00:00"}


async def test_reset_puts_back_only_the_failures_and_only_when_told():
    from scripts.reset_failed_summaries import run

    crm = Marked([_row("real", "Uncertain", "It is unclear."), _row("open", "Open", "They talk."),
                  *[_row(f"f{i}", "Uncertain", None) for i in range(250)]])
    lines: list[str] = []
    assert await run(crm, apply=False, out=lines.append) == 0
    assert all(r["summarizedAt"] for r in crm.rows.values())
    assert await run(crm, apply=True, out=lines.append) == 0
    assert [k for k, r in crm.rows.items() if r["summarizedAt"]] == ["real", "open"]
    assert crm.rows["f0"]["conversationStatus"] == "Open"


async def test_reset_stops_where_the_crm_drops_summaries():
    from scripts.reset_failed_summaries import run

    crm = Marked([_row("open", "Open", None), _row("f", "Uncertain", None)])
    assert await run(crm, apply=True, out=lambda *_: None) == 2
    assert crm.rows["f"]["summarizedAt"]
