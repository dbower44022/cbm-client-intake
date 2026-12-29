"""A long search of the Workspace Directories gives the same answer by more
reads (#162).

Every word is matched against every searched column, about 165 characters a
pair in the web address, so three words over 20 columns passed the 8,192 a web
server takes and the search failed. Here the real ``EspoClient`` meets a
stand-in server with that limit, and each answer is compared with the one the
old single read gets from a server with no limit.
"""

from __future__ import annotations

import json
import math
import random
import re

import httpx
import pytest

from core import espo, long_lists
from directory import service
from directory.config import COMPANIES, CONTACTS, MENTORS, PARTNERS

LIMIT = 8192
WORDS = ["retail", "lakewood", "harbor", "bakery", "partner"]


def _filters(params) -> list[dict]:
    """The nested filters a request's ``where[0][value][1][type]=…`` spell."""
    tree: dict = {}
    for key, value in params.multi_items():
        if key.startswith("where["):
            *path, last = re.findall(r"\[([^\]]*)\]", key)
            at = tree
            for step in path:
                at = at.setdefault(step, {})
            at[last] = value

    def build(node):
        if not isinstance(node, dict):
            return node
        if node and all(k.isdigit() for k in node):
            return [build(node[k]) for k in sorted(node, key=int)]
        return {k: build(v) for k, v in node.items()}
    return build(tree) or []


def _meets(row: dict, c: dict) -> bool:
    kind, held = c["type"], row.get(c.get("attribute"))
    if kind == "or":
        return any(_meets(row, x) for x in c["value"])
    if kind == "contains":
        return c["value"].lower() in str(held or "").lower()
    if kind == "in":
        return held in c["value"]
    raise AssertionError(f"the stand-in server does not know {kind}")


class Server:
    def __init__(self, rows, limit):
        self.rows, self.limit, self.lengths, self.filters = rows, limit, [], []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        line = f"{request.method} {request.url.raw_path.decode()} HTTP/1.1\r\n"
        self.lengths.append(len(line))
        if len(line) > self.limit:
            return httpx.Response(414)
        p = request.url.params
        self.filters.append(_filters(p))
        rows = [r for r in self.rows if all(_meets(r, c) for c in self.filters[-1])]
        order = ([tuple(x.split(":")) for x in p["orderList"].split(",")] if "/SortedList/" in request.url.path
                 else [(p["orderBy"], p["order"])] if "orderBy" in p else [])
        for col, way in reversed([*order, ("id", "asc")]):
            rows.sort(key=lambda r: str(r.get(col) or ""), reverse=way == "desc")
        start, size = int(p.get("offset", 0)), int(p["maxSize"])
        assert size <= 200
        return httpx.Response(200, json={"total": len(rows), "list": rows[start:start + size]})


class Crm(espo.EspoClient):
    """The real client; the entity's fields and columns are given."""

    def __init__(self, fields, columns):
        super().__init__("https://crm.example.org", "key")
        self._fields, self._columns = fields, columns

    async def metadata(self, key):
        return self._fields

    async def layout(self, entity, name="list"):
        return [{"name": c} for c in self._columns]

    async def i18n(self, scope):
        return {}


def _setup(cfg, extra: int):
    """The grid's fields, with ``extra`` more text columns, and 640 records."""
    names = ["name"] + [f"cTextField{n:02d}" for n in range(extra)]
    fields = {n: {"type": "varchar"} for n in names}
    fields["status"] = {"type": "enum", "options": ["Active", "Closed"]}
    fields["clientPreferences"] = {"type": "text"}
    chance = random.Random(162)
    rows = []
    for n in range(640):
        row = {"id": f"r{n:016d}", "createdAt": f"2026-01-01 {n // 60:02d}:{n % 60:02d}:00",
               "status": chance.choice(["Active", "Closed"]), "clientPreferences": "quietly retail"}
        for f in names:
            row[f] = chance.choice(["alpha", "beta", "gamma"])
        for w in WORDS[:4]:                       # most records hold most words, somewhere
            if chance.random() < 0.85:
                row[chance.choice(names)] += " " + w.title()
        rows.append(row)
    cfg = cfg.__class__(**{**cfg.__dict__, "filters": ("status", "clientPreferences")})
    return cfg, Crm(fields, [*names, "status", "clientPreferences"]), rows


@pytest.fixture
def serve(monkeypatch):
    def start(rows, limit=LIMIT):
        server = Server(rows, limit)
        http = httpx.AsyncClient(transport=httpx.MockTransport(server))
        monkeypatch.setattr(espo, "shared_http", lambda: http)
        return server
    return start


async def _scroll(crm, cfg, **kw):
    """Every page the grid would load, as the member scrolls to the end."""
    pages = []
    while True:
        pages.append(await service.list_records(crm, cfg, words=True, page=len(pages) + 1, page_size=100, **kw))
        if not pages[-1]["hasMore"]:
            return pages


GRIDS = [COMPANIES, CONTACTS, MENTORS, PARTNERS]


@pytest.mark.parametrize("cfg", GRIDS, ids=lambda c: c.slug)
@pytest.mark.parametrize("sort", ["", "name:desc", "status:asc,name:desc"])
@pytest.mark.parametrize("applied", [{}, {"status": ["Active"]}])
async def test_a_long_search_is_the_same_list_in_the_same_order(serve, monkeypatch, cfg, sort, applied):
    cfg, crm, rows = _setup(cfg, 24)
    ask = dict(q=" ".join(WORDS[:3]), sort=sort, applied_filters=applied)
    # What the single read answers, on a server with no limit.
    with monkeypatch.context() as m:
        m.setattr(long_lists, "SAFE_LENGTH", math.inf)
        old = serve(rows, math.inf)
        expected = await _scroll(crm, cfg, **ask)
    assert max(old.lengths) > LIMIT and expected[0]["total"] > 100, "the case must be long, and more than one page"
    server = serve(rows)
    assert await _scroll(crm, cfg, **ask) == expected
    assert max(server.lengths) < LIMIT


async def test_the_search_that_was_refused(serve, monkeypatch):
    cfg, crm, rows = _setup(MENTORS, 24)
    serve(rows)
    with monkeypatch.context() as m:
        m.setattr(long_lists, "SAFE_LENGTH", math.inf)
        with pytest.raises(espo.EspoError, match="HTTP 414"):
            await service.list_records(crm, cfg, q="retail lakewood", words=True)
    assert (await service.list_records(crm, cfg, q="retail lakewood", words=True))["total"] > 0


async def test_a_short_search_is_still_one_read_and_a_count(serve):
    cfg, crm, rows = _setup(COMPANIES, 5)
    server = serve(rows)
    page = await service.list_records(crm, cfg, q="retail lakewood", words=True)
    assert len(server.filters) == 2 and page["message"] == ""


async def test_one_word_over_more_columns_than_one_address_holds(serve):
    cfg, crm, rows = _setup(MENTORS, 70)
    server = serve(rows)
    page = await service.list_records(crm, cfg, q="harbor", words=True)
    held = [r for r in rows if any("harbor" in str(v).lower() for k, v in r.items() if k != "clientPreferences")]
    assert page["total"] == len(held) and max(server.lengths) < LIMIT


async def test_a_word_no_record_holds_finds_nothing(serve):
    cfg, crm, rows = _setup(MENTORS, 24)
    serve(rows)
    page = await service.list_records(crm, cfg, q="retail lakewood zeppelin", words=True)
    assert (page["total"], page["rows"], page["hasMore"], page["message"]) == (0, [], False, "")


async def test_a_staff_only_field_and_an_undeclared_name_never_reach_the_crm(serve):
    cfg, crm, rows = _setup(MENTORS, 24)
    server = serve(rows)
    page = await service.list_records(crm, cfg, q="retail lakewood harbor", words=True,
                                      applied_filters={"clientPreferences": ["quietly"], "bogus": ["x"]})
    assert page["total"] > 0 and len(server.filters) > 3
    # "quietly" is held by every record, in the staff-only field alone.
    assert (await service.list_records(crm, cfg, q="quietly retail lakewood", words=True))["total"] == 0
    assert "clientPreferences" not in json.dumps(server.filters) and "bogus" not in json.dumps(server.filters)


async def test_a_part_that_fails_fails_the_search_never_a_shorter_list(serve):
    cfg, crm, rows = _setup(MENTORS, 24)
    server = serve(rows)
    answer = server.__call__

    def broken(request):
        return httpx.Response(500) if "harbor" in str(request.url) else answer(request)
    crm_http = httpx.AsyncClient(transport=httpx.MockTransport(broken))
    with pytest.MonkeyPatch.context() as m:
        m.setattr(espo, "shared_http", lambda: crm_http)
        with pytest.raises(espo.EspoError, match="HTTP 500"):
            await service.list_records(crm, cfg, q="retail lakewood harbor", words=True)


@pytest.mark.parametrize("q", ["x" * 6000, " ".join(f"word{n}" for n in range(300))])
async def test_a_search_too_long_to_run_says_so(serve, q):
    cfg, crm, rows = _setup(MENTORS, 24)
    server = serve(rows)
    page = await service.list_records(crm, cfg, q=q, words=True)
    assert page["message"] == service.TOO_LONG and page["rows"] == [] and page["allTotal"] == 640
    assert len(server.filters) == 1, "only the whole list's count is read"


def test_the_grid_shows_the_servers_sentence_in_its_place():
    from tests.test_grid_toolbar import ROOT, _page

    app = (ROOT / "directory/frontend/app.js").read_text(encoding="utf-8")
    assert 'state.message = data.message || "";' in app and "none: state.message" in app
    out = _page("""
      var said = "This search is too long to run.";
      var grid = CBMGrid.enhance(table, { key: "test.long", toolbar: {
        host: barHost, noun: "mentor|mentors", server: true, filters: [], search: { pause: 5 },
        onChange: function () { grid.bar.drawn({ shown: 0, total: 184, none: said }); } } });
      await grid.bar.ready;
      var s = byClass("cbm-bar__searchbox")[0]; s.value = "many words"; s.fire("input"); await wait(40);
      var none = byClass("cbm-bar__none")[0], first = [none.hidden, none.textContent];
      said = ""; s.value = "zzz"; s.fire("input"); await wait(40);
      out = { first: first, next: none.textContent };
    """)
    assert out["first"] == [False, "This search is too long to run.Clear search"]
    assert out["next"] == "No mentors match “zzz”.Clear search", "the sentence goes with the search it was about"
