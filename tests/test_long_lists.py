"""A long list of ids never makes a web address the CRM refuses (#162).

Cleveland's web log, 12-22-26: "awaiting-reply enrichment failed: list
CCommunication failed: HTTP 414". Every conversation id of a grid rode in one
GET. The CRM here is the real ``EspoClient`` over a stand-in server that, as
nginx does by default, answers 414 to a request line over 8,192 characters.
"""

from __future__ import annotations

import logging
import re
from collections import defaultdict

import httpx
import pytest

from campaigns import audience
from comms import service as comms_service
from comms.store import MemoryCommsStore
from core import espo, long_lists

LIMIT = 8192
_KEY = re.compile(r"\[([^\]]*)\]")


def _where(params) -> list[dict]:
    """The top-level filters of a request: type, attribute and value."""
    found: dict[str, dict] = defaultdict(lambda: {"value": []})
    for key, value in params.multi_items():
        if not key.startswith("where"):
            continue
        at, name, *rest = _KEY.findall(key)
        if name == "value" and rest:
            found[at]["value"].append(value)
        elif not rest:
            found[at][name] = value
    return list(found.values())


class Server:
    """``rows`` per record type; filters on "in" and "equals"."""

    def __init__(self, rows, refuse=lambda clauses: False):
        self.rows, self.refuse, self.asked, self.lengths = rows, refuse, [], []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        line = f"{request.method} {request.url.raw_path.decode()} HTTP/1.1"
        self.lengths.append(len(line))
        if len(line) > LIMIT:
            return httpx.Response(414)
        clauses = _where(request.url.params)
        self.asked.append(clauses)
        if self.refuse(clauses):
            return httpx.Response(500)
        rows = self.rows[request.url.path.rsplit("/", 1)[1]]
        for c in clauses:
            if c["type"] == "in":
                rows = [r for r in rows if r.get(c["attribute"]) in c["value"]]
            elif c["type"] == "equals":
                rows = [r for r in rows if r.get(c["attribute"]) == c["value"]]
        order = request.url.params.get("orderBy")
        if order:
            rows = sorted(rows, key=lambda r: r[order], reverse=request.url.params.get("order") == "desc")
        start, size = int(request.url.params.get("offset", 0)), int(request.url.params["maxSize"])
        assert size <= 200
        return httpx.Response(200, json={"total": len(rows), "list": rows[start:start + size]})


@pytest.fixture
def crm(monkeypatch):
    def start(rows, **kw):
        server = Server(rows, **kw)
        http = httpx.AsyncClient(transport=httpx.MockTransport(server))
        monkeypatch.setattr(espo, "shared_http", lambda: http)
        return espo.EspoClient("https://crm.example.org", "key"), server
    return start


def _id(n: int, letter: str = "c") -> str:
    return f"{letter}{n:016d}"          # as long as a CRM id, 17 characters


def _conversations(count: int):
    rows = [{"id": _id(n), "lastMessageAt": f"2026-12-{1 + n % 20:02d} 10:00:00"} for n in range(count)]
    # Two messages each: ours, then theirs on every even conversation.
    messages = []
    for n in range(count):
        messages.append({"id": _id(n, "a"), "conversationId": _id(n), "direction": "Outbound",
                         "sentAt": "2026-11-01 09:00:00", "fromAddress": "m@example.org", "name": "Hello"})
        messages.append({"id": _id(n, "b"), "conversationId": _id(n),
                         "direction": "Outbound" if n % 2 else "Inbound",
                         "sentAt": "2026-12-01 09:00:00", "fromAddress": "c@example.com", "name": "Re: Hello"})
    return rows, messages


async def test_one_filter_with_every_id_is_what_the_crm_refused(crm):
    client, _ = crm({"CCommunication": []})
    with pytest.raises(espo.EspoError, match="HTTP 414"):
        await client.list("CCommunication", where=[
            {"type": "in", "attribute": "conversationId", "value": [_id(n) for n in range(170)]}])


async def test_every_conversation_of_a_long_list_gets_its_mark(crm, caplog):
    rows, messages = _conversations(430)
    client, server = crm({"CCommunication": messages})
    await comms_service.enrich_conversation_rows(client, MemoryCommsStore(), "joe", rows)
    assert [r["awaitingReply"] for r in rows] == [n % 2 == 0 for n in range(430)]
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert max(server.lengths) < LIMIT - 1500       # room to spare
    assert len(server.asked) <= 10                  # five batches, a page or two each


async def test_a_short_list_is_still_one_read(crm):
    rows, messages = _conversations(60)
    client, server = crm({"CCommunication": messages})
    await comms_service.enrich_conversation_rows(client, MemoryCommsStore(), "joe", rows)
    assert len(server.asked) == 1


async def test_a_failed_batch_loses_only_its_own_marks(crm, caplog):
    rows, messages = _conversations(300)
    client, _ = crm({"CCommunication": messages}, refuse=lambda clauses: _id(0) in clauses[0]["value"])
    await comms_service.enrich_conversation_rows(client, MemoryCommsStore(), "joe", rows)
    marked = sum(r["awaitingReply"] for r in rows)
    assert 90 <= marked < 150 and rows[0]["awaitingReply"] is False
    assert "awaiting-reply enrichment: part 3 of 3 not read" in caplog.text
    assert any("unread" in r for r in rows)


async def test_every_batch_failing_never_fails_the_list(crm):
    rows, _ = _conversations(300)
    client, _ = crm({"CCommunication": []}, refuse=lambda clauses: True)
    await comms_service.enrich_conversation_rows(client, MemoryCommsStore(), "joe", rows)
    assert not any(r["awaitingReply"] or r["bounced"] for r in rows)


# --- the shared piece -----------------------------------------------------------------

def _values(parts, at=0):
    return [v for p in parts for v in p[at]["value"]]


def test_a_short_filter_is_left_alone():
    where = [{"type": "in", "attribute": "id", "value": ["a", "b"]}, {"type": "isTrue", "attribute": "x"}]
    assert long_lists.split_where(where) == [where]
    assert long_lists.split_where(None) == [[]]
    assert long_lists.batches([]) == []


def test_a_long_filter_is_cut_and_the_others_ride_with_every_part():
    ids = [_id(n) for n in range(2000)]
    other = {"type": "equals", "attribute": "status", "value": "Completed"}
    parts = long_lists.split_where([other, {"type": "in", "attribute": "engagementId", "value": ids}])
    assert _values(parts, 1) == ids and all(p[0] == other for p in parts)
    assert all(long_lists.where_length(p) <= long_lists.SAFE_LENGTH for p in parts)
    assert len(parts) <= 22


def test_two_long_filters_are_asked_in_every_combination():
    a, b = [_id(n, "a") for n in range(150)], [_id(n, "b") for n in range(150)]
    parts = long_lists.split_where([{"type": "in", "attribute": "x", "value": a},
                                    {"type": "in", "attribute": "y", "value": b}])
    assert all(long_lists.where_length(p) <= long_lists.SAFE_LENGTH for p in parts)
    assert {(x, y) for p in parts for x in p[0]["value"] for y in p[1]["value"]} == {(x, y) for x in a for y in b}


def test_an_or_is_cut_between_and_inside_its_alternatives():
    names = [f"Person Number {n}" for n in range(300)]
    system = {"type": "startsWith", "attribute": "actorName", "value": "System"}
    parts = long_lists.split_where([{"type": "or", "value": [
        system, {"type": "in", "attribute": "actorName", "value": names}]}])
    assert all(long_lists.where_length(p) <= long_lists.SAFE_LENGTH for p in parts)
    assert parts[0] == [system] and _values(parts[1:]) == names


def test_what_cannot_be_cut_is_sent_as_it_is():
    where = [{"type": "notIn", "attribute": "id", "value": [_id(n) for n in range(400)]}]
    assert long_lists.split_where(where) == [where]


def test_addresses_are_batched_by_their_length_not_their_number():
    addresses = [f"{'long.name' * 6}+{n}@{'mail' * 8}.example.org" for n in range(250)]
    parts = long_lists.batches(addresses)
    assert [a for p in parts for a in p] == addresses
    assert all(long_lists.where_length([{"type": "in", "attribute": "emailAddress", "value": p}])
               <= long_lists.SAFE_LENGTH for p in parts)
    assert all(len(p) < 100 for p in parts)


# --- the other lists that grow --------------------------------------------------------

async def test_analytics_reads_a_mentors_sessions_however_many_engagements(crm):
    from analytics import crm as analytics_crm

    ids = [_id(n) for n in range(400)]
    client, server = crm({"CSession": [{"id": _id(n, "s"), "engagementId": i} for n, i in enumerate(ids)]})
    rows = await analytics_crm.sweep(client, "CSession", "dateStart", where=[
        {"type": "in", "attribute": "engagementId", "value": ids}])
    assert len(rows) == 400 and max(server.lengths) < LIMIT


async def test_a_campaign_list_condition_through_a_link_reads_in_parts(crm):
    leads = [{"id": _id(n), "accountId": _id(n, "a"), "createdAt": f"2026-01-01 {n // 60:02d}:{n % 60:02d}:00"}
             for n in range(500)]
    client, server = crm({"CProspect": leads})
    # Named out of order, so the oldest-first order is the function's own.
    where = [{"type": "in", "attribute": "accountId", "value": [r["accountId"] for r in reversed(leads)]}]
    assert await audience._ids_matching(client, "CProspect", where) == [r["id"] for r in leads]
    with pytest.raises(audience.AudienceError):
        await audience._ids_matching(client, "CProspect", where, cap=450)
    server.asked.clear()
    some = [r["id"] for r in leads[::3]] + ["not-there"]
    assert await audience._ids_matching_within(client, "CProspect", where, some) == set(some[:-1])
    assert len(server.asked) <= 10 and max(server.lengths) < LIMIT


async def test_the_activity_page_takes_every_member_ticked(crm):
    from activity import service as activity

    names = [n for i in range(120) for n in (f"Member Number{i}", f"member.number{i}", f"member{i}@example.org")]
    rows = [{"id": _id(n), "actorName": name, "createdAt": f"2026-12-01 {n // 60:02d}:{n % 60:02d}:00"}
            for n, name in enumerate(names)]
    client, server = crm({"CActionLog": rows})
    got, cut = await activity._action_rows(client, [_id(n, "u") for n in range(120)], names, "", "")
    assert [r["id"] for r in got] == [r["id"] for r in reversed(rows)] and cut is False
    assert max(server.lengths) < LIMIT
