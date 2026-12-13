"""The central API's versioning rule (central/CLAUDE.md, "How the API is
versioned"; prds/central-services-plan.md CS2, CS4).

``tests/fixtures/central_api_v1.json`` is the contract as major 1 first
shipped (API 1.0). It is never edited to make a test pass: inside major 1, a
request may never need a field the record did not require, and an answer may
never lose a field the record promised, except through ``contract.RETIRED``.
A new endpoint or field is added to ``central/contract.py`` and the minor
version goes up; the record stays as it is.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from central import contract, service
from central import store as central_store
from central.router import chapter_router
from core.app import create_app
from core.config import get_settings
from forms import info_request
from tests.central_fakes import MemoryChapterStore

RECORD = json.loads((Path(__file__).parent / "fixtures" / "central_api_v1.json").read_text())


def test_the_newest_version_is_a_served_major_and_not_older_than_the_record():
    major, minor = contract.parse(contract.API_VERSION)
    assert major in contract.MAJORS
    assert contract.parse(contract.API_VERSION) >= contract.parse(RECORD["apiVersion"])
    assert set(RECORD["majors"]) <= set(contract.MAJORS), "a major is retired only by a new record"
    assert contract.PREFIX == f"/central/api/v{major}"


def test_no_endpoint_of_the_record_is_removed_or_moved():
    for name, rec in RECORD["endpoints"].items():
        assert name in contract.ENDPOINTS, f"{name} was removed inside major 1"
        now = contract.ENDPOINTS[name]
        assert (now["method"], now["path"]) == (rec["method"], rec["path"]), f"{name} moved"


def test_a_request_never_needs_more_than_the_record_required():
    for name, rec in RECORD["endpoints"].items():
        extra = set(contract.ENDPOINTS[name]["requires"]) - set(rec["requires"])
        assert not extra, f"{name} now requires {extra}: an older chapter would be refused"


def test_an_answer_never_loses_a_field_except_through_retired():
    for name, rec in RECORD["endpoints"].items():
        missing = set(rec["answers"]) - set(contract.ENDPOINTS[name]["answers"])
        for field in missing:
            assert contract.RETIRED.get(field, ("",))[0] == name, (
                f"{name} no longer answers {field}; retire it through contract.RETIRED")


def test_the_handshake_headers_are_kept():
    assert set(RECORD["headers"]) <= set(contract.HEADERS)


def test_every_route_chapters_call_is_in_the_contract_and_versioned():
    routes = {(m, r.path) for r in chapter_router.routes for m in r.methods}
    declared = {(e["method"], e["path"]) for e in contract.ENDPOINTS.values()}
    assert routes == declared
    for _, path in routes:
        assert path.startswith(contract.PREFIX + "/")


def test_relation_of_a_chapter_behind_or_ahead():
    assert contract.relation("") == ("same" if contract.API_VERSION == "1.0" else "behind")
    assert contract.relation("1.0") in ("same", "behind")
    assert contract.relation("1.99") == "ahead"
    assert contract.relation("7.0") == "unserved"
    assert contract.parse("garbage") == (1, 0)


# --- the rule in behaviour: older and newer chapters are both served -------------------


@pytest.fixture
def central(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("CENTRAL_SERVICES", "true")
    get_settings.cache_clear()
    store = MemoryChapterStore()
    central_store.use(store)
    yield TestClient(create_app([info_request.SPEC])), store
    central_store.use(None)
    get_settings.cache_clear()


def _has(answer: dict, dotted: str) -> bool:
    node = answer
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return True


async def _code(store):
    c = await service.add_chapter(store, {"name": "BMA"}, "Ada")
    _, code, _ = await service.issue_code(store, c["id"], "Ada")
    return code


@pytest.mark.parametrize("headers, extra", [
    ({}, {}),                                                     # a chapter behind: no headers at all
    ({contract.HEADER_API: "1.9", contract.HEADER_VERSION: "9.0.0"},
     {"aFieldFromTheFuture": True, "another": [1, 2]}),           # a chapter ahead
])
def test_older_and_newer_chapters_are_served_with_every_promised_field(central, headers, extra):
    import asyncio

    client, store = central
    code = asyncio.run(_code(store))
    r = client.post(contract.ENDPOINTS["enroll"]["path"], json={"code": code, **extra}, headers=headers)
    assert r.status_code == 200, r.text
    for field in contract.ENDPOINTS["enroll"]["answers"]:
        assert _has(r.json(), field), field
    token = r.json()["token"]
    r = client.post(contract.ENDPOINTS["handshake"]["path"], json=extra,
                    headers={**headers, "Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    for field in contract.ENDPOINTS["handshake"]["answers"]:
        assert _has(r.json(), field), field
    assert r.json()["apiVersion"] == contract.API_VERSION
