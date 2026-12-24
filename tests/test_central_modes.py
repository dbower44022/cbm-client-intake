"""A second connection, to the production central system, beside the present
one (prds/169-central-modes-plan.md, task 1): each token to its own address,
each report to its stored destination, one failing never stopping the other,
and release notes and shared courses on the first only."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from central import contract
from core.config import Settings, get_settings
from core.crypto import SecretCipher
from reporting import delivery, members, notes, service
from reporting import store as stores
from reporting.store import FIRST, PRODUCTION
from tests.central_fakes import MemoryLinkStore, MemoryQueue, MemorySettingsStore
from tests.test_central_signin import DOUG, KEY, MARK

ROOT = Path(__file__).resolve().parent.parent
TEST_URL, PROD_URL = "https://test.example.org", "https://prod.example.org"
OTHER_URL = "https://elsewhere.example.org"
CODES = {FIRST: "AAAA-BBBB-CCCC", PRODUCTION: "DDDD-EEEE-FFFF"}
TOKENS = {TEST_URL: "token-of-the-test-copy", PROD_URL: "token-of-production"}
HOST_OF = {FIRST: TEST_URL, PRODUCTION: PROD_URL}


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def _clear(monkeypatch):
    get_settings.cache_clear()
    notes.clear_cache()

    async def _no_refresh(store, settings):
        return False

    # First, or setup.router keeps the stand-in for every later test in this process.
    import setup.router  # noqa: F401

    monkeypatch.setattr("core.settings_store.refresh_into_config", _no_refresh)
    yield
    get_settings.cache_clear()
    notes.clear_cache()
    for c in stores.CONNECTIONS:
        stores.use(None, c)
    stores.use_queue(None)


class Two:
    """An application enrolled at two central systems. Every request either
    one receives is kept: its address, its token and its body."""

    def __init__(self, enroll=True):
        self.links = {c: MemoryLinkStore(c) for c in stores.CONNECTIONS}
        self.queue = MemoryQueue()
        for c, s in self.links.items():
            stores.use(s, c)
        stores.use_queue(self.queue)
        self.calls: list[tuple[str, str, str, dict]] = []
        self.down: set[str] = set()
        self.codes = MemorySettingsStore({service.CODE_KEYS[c]: v for c, v in CODES.items()})
        self.transport = httpx.MockTransport(self.answer)
        if enroll:
            run(service.run_all(self.settings(coded=True), self.codes, transport=self.transport))
            assert all(self.links[c].row["token"] for c in stores.CONNECTIONS)
            self.calls.clear()

    def settings(self, coded=False, **kw):
        base = dict(central_reporting=True, central_services=True, central_modes=True,
                    central_services_url=TEST_URL, central_production_url=PROD_URL,
                    app_encryption_key=KEY, database_url="postgresql://x/y", espo_dry_run=True)
        if coded:
            base.update({service.CODE_KEYS[c]: v for c, v in CODES.items()})
        return Settings(**{**base, **kw})

    def answer(self, request: httpx.Request) -> httpx.Response:
        host = f"{request.url.scheme}://{request.url.host}"
        body = json.loads(request.content or b"{}")
        self.calls.append((host, request.url.path, request.headers.get("Authorization", ""), body))
        if host in self.down:
            raise httpx.ConnectError("refused", request=request)
        path = request.url.path.removeprefix("/central/api/v1")
        out = {"apiVersion": contract.API_VERSION, "chapter": {"name": f"BMA at {host}", "status": "active"}}
        if path == "/enroll":
            out["token"] = TOKENS.get(host, "token-of-a-stranger")
        elif path == "/reports":
            out.update(reference="REF" + ("P" if host == PROD_URL else "T"), reportId=body["reportId"])
        elif path == "/handoff":
            out["url"] = "/central/handoff?ticket=t"
        elif path.startswith("/reports/"):
            out.update(reports=[{"id": "r", "title": host}], report={"id": "r", "title": host})
        elif path == "/release-notes":
            out["notes"] = [{"id": "n", "kind": "executive", "weekStart": "2026-12-14"}]
        return httpx.Response(200, json=out)

    def file(self, destination, user=MARK, **kw):
        body = {"kind": "problem", "title": f"For {destination}", "happened": "It broke.", "urgency": "slows"}
        return run(delivery.capture(self.settings(**kw), self.queue, user, body, destination=destination))

    def deliver(self, settings=None, **kw):
        return run(delivery.deliver_all(settings or self.settings(), self.queue, transport=self.transport, **kw))

    def hosts(self):
        return {c[0] for c in self.calls}

    def assert_each_token_only_went_home(self):
        for host, path, auth, _ in self.calls:
            for home, token in TOKENS.items():
                assert token not in auth or host == home, (host, path)


# --- enrolling, and each token's address -----------------------------------------------------


def test_each_connection_enrolls_at_its_own_address_with_its_own_code():
    w = Two(enroll=False)
    run(service.run_all(w.settings(coded=True), w.codes, transport=w.transport))
    enrolled = [(h, b) for h, p, _, b in w.calls if p.endswith("/enroll")]
    assert sorted(enrolled, key=str) == sorted(
        [(TEST_URL, {"code": CODES[FIRST]}), (PROD_URL, {"code": CODES[PRODUCTION]})], key=str)
    for c, url in HOST_OF.items():
        row = w.links[c].row
        assert row["central_url"] == url and TOKENS[url] not in row["token"]
        assert SecretCipher(KEY).decrypt(row["token"]) == TOKENS[url]
        assert url in row["chapter_name"]
    assert {k for k, _ in w.codes.cleared} == set(service.CODE_KEYS.values()) and not w.codes.values
    w.assert_each_token_only_went_home()


@pytest.mark.parametrize("changed", [
    {}, {"central_production_url": OTHER_URL}, {"central_services_url": OTHER_URL},
    {"central_services_url": PROD_URL, "central_production_url": TEST_URL},
    {"central_production_url": TEST_URL}, {"central_services_url": PROD_URL},
    {"central_production_url": ""}])
def test_a_token_only_ever_goes_to_the_address_it_came_from(changed):
    """Every kind of call by both connections, also after an address is
    changed, exchanged with the other's, or made the same as it."""
    w = Two()
    for c in stores.CONNECTIONS:
        w.file(c)
    s = w.settings(**changed)
    run(service.run_all(s, None, force=True, transport=w.transport))
    w.deliver(s, every=True)
    for store in w.links.values():
        for endpoint in sorted(service.PRODUCTION_ENDPOINTS - {"report", "handoff"}):
            try:
                run(service.ask_central(s, store, endpoint, {}, transport=w.transport, report_id="r"))
            except service.Unavailable:
                pass
        try:
            run(service.open_central(s, store, DOUG, transport=w.transport))
        except service.NotOpened:
            pass
    w.assert_each_token_only_went_home()
    assert OTHER_URL not in w.hosts()  # nothing at all goes to an address not enrolled at
    if not changed:
        assert w.hosts() == {TEST_URL, PROD_URL}
    if service.same_address(s):
        assert not [1 for h, _, a, _ in w.calls if TOKENS[PROD_URL] in a]


def test_an_address_changed_back_or_a_new_code_works_again():
    w = Two()
    moved = w.settings(central_production_url=OTHER_URL)
    state = run(service.run_once(moved, w.links[PRODUCTION], None, force=True, transport=w.transport))
    assert w.calls == [] and "not at the address now set" in state["summary"]
    run(service.run_once(moved.model_copy(update={"central_production_enrollment_code": "GGGG-HHHH-JJJJ"}),
                         w.links[PRODUCTION], None, transport=w.transport))
    assert w.links[PRODUCTION].row["central_url"] == OTHER_URL
    assert SecretCipher(KEY).decrypt(w.links[PRODUCTION].row["token"]) == "token-of-a-stranger"
    assert w.links[FIRST].row["central_url"] == TEST_URL
    w.assert_each_token_only_went_home()


def test_the_same_address_twice_sends_no_code():
    w = Two(enroll=False)
    s = w.settings(coded=True, central_production_url=TEST_URL.upper().replace("HTTPS", "https") + "/")
    states = run(service.run_all(s, None, transport=w.transport))
    assert [b for _, p, _, b in w.calls if p.endswith("/enroll")] == [{"code": CODES[FIRST]}]
    assert states[PRODUCTION]["ok"] is False and "is the same as" in states[PRODUCTION]["summary"]


def test_no_token_or_code_is_logged_shown_or_returned(caplog):
    from setup import readiness

    caplog.set_level(logging.DEBUG)
    w = Two(enroll=False)
    s = w.settings(coded=True)
    shown = [run(service.run_all(s, w.codes, transport=w.transport))]
    w.file(PRODUCTION)
    w.down = {PROD_URL}
    shown += [w.deliver(), run(readiness.central_block(s))]
    w.down = set()
    for store in w.links.values():
        shown.append(run(members.my_reports(s, store, w.queue, MARK, transport=w.transport)))
    text = caplog.text + json.dumps(shown, default=str)
    secrets = [*TOKENS.values(), *CODES.values(), *(w.links[c].row["token"] for c in w.links)]
    assert not [x for x in secrets if x in text]


# --- a report goes to its stored destination only -----------------------------------------------


def test_each_report_arrives_at_its_own_destination_only():
    w = Two()
    ids = {c: w.file(c)["id"] for c in stores.CONNECTIONS}
    out = w.deliver()
    assert out == {c: {"delivered": 1, "waiting": 0, "refused": 0} for c in stores.CONNECTIONS}
    got = {(h, b["reportId"]) for h, p, _, b in w.calls if p.endswith("/reports")}
    assert got == {(TEST_URL, ids[FIRST]), (PROD_URL, ids[PRODUCTION])}
    assert run(w.queue.get(ids[PRODUCTION]))["central_reference"] == "REFP"
    assert PROD_URL in json.dumps([b for h, _, _, b in w.calls if h == PROD_URL])  # named as production lists it
    w.assert_each_token_only_went_home()


@pytest.mark.parametrize("why", ["down", "off", "moved", "not central", "not enrolled"])
def test_a_report_for_production_waits_and_never_falls_back(why):
    w = Two()
    rid = w.file(PRODUCTION)["id"]
    s = w.settings(**{"off": {"central_modes": False}, "moved": {"central_production_url": OTHER_URL},
                      "not central": {"central_services": False}}.get(why, {}))
    if why == "down":
        w.down = {PROD_URL}
    if why == "not enrolled":
        kept, w.links[PRODUCTION].row = w.links[PRODUCTION].row, None
    for _ in range(3):
        w.deliver(s, every=True)
        w.deliver(s, report_id=rid, every=True)
        run(delivery.deliver_due(s, w.links[FIRST], w.queue, transport=w.transport, report_id=rid, every=True))
    assert not [1 for h, p, _, _ in w.calls if h != PROD_URL and p.endswith("/reports")]
    row = run(w.queue.get(rid))
    assert (row["status"], row["destination"]) == ("waiting", PRODUCTION)
    # And it goes once production can be reached again.
    w.down = set()
    if why == "not enrolled":
        w.links[PRODUCTION].row = kept
    assert w.deliver(every=True)[PRODUCTION]["delivered"] == 1


def test_a_report_for_testing_never_goes_to_production():
    w = Two()
    rid = w.file(FIRST)["id"]
    w.down = {TEST_URL}
    w.deliver(every=True)
    run(delivery.deliver_due(w.settings(), w.links[PRODUCTION], w.queue, transport=w.transport, every=True))
    assert PROD_URL not in w.hosts() and run(w.queue.get(rid))["status"] == "waiting"


def test_production_is_refused_as_a_destination_unless_it_is_in_effect():
    w = Two()
    for off in ({"central_modes": False}, {"central_services": False}, {"central_reporting": False},
                {"central_production_url": OTHER_URL}):
        with pytest.raises(delivery.NotSaved, match="cannot go to the production"):
            w.file(PRODUCTION, **off)
    with pytest.raises(delivery.NotSaved, match="Choose where"):
        w.file("somewhere")
    assert not w.queue.rows
    w.file(FIRST, central_modes=False)
    assert [r["destination"] for r in w.queue.rows.values()] == [FIRST]


def test_the_stuck_alert_names_production():
    w = Two()
    w.file(PRODUCTION), w.file(FIRST)
    sent = []

    async def _send(settings, text):
        sent.append(text)

    later = datetime.now(timezone.utc) + timedelta(hours=delivery.STUCK_HOURS + 1)
    assert run(delivery.alert_stuck(w.settings(), w.queue, now=later, send=_send)) == 2
    assert sent[0].count("for the production central system") == 1


# --- one failing never stops the other ----------------------------------------------------------


@pytest.mark.parametrize("bad", stores.CONNECTIONS)
@pytest.mark.parametrize("how", ["unreachable", "its row cannot be read", "never answers first"])
def test_one_connection_failing_never_stops_the_other(bad, how):
    good = next(c for c in stores.CONNECTIONS if c != bad)
    w = Two()
    for c in stores.CONNECTIONS:
        w.file(c)
    transport = w.transport
    if how == "unreachable":
        w.down = {HOST_OF[bad]}
    elif how == "its row cannot be read":
        async def _broken():
            raise RuntimeError("the row could not be read")

        w.links[bad].get = _broken
    else:
        # The bad one answers only after the good one has: run one after the
        # other in the wrong order, the good one would never be asked.
        done = asyncio.Event()

        async def _handler(request):
            if HOST_OF[bad].endswith(request.url.host):
                await asyncio.wait_for(done.wait(), 5)
            else:
                done.set()
            return w.answer(request)

        transport = httpx.MockTransport(_handler)

    async def _both():
        states = await service.run_all(w.settings(), None, force=True, transport=transport)
        return states, await delivery.deliver_all(w.settings(), w.queue, transport=transport)

    states, sent = run(_both())
    assert states[good]["ok"] is True and sent[good]["delivered"] == 1
    if how == "unreachable":
        assert states[bad]["result"] == "unreachable" and sent[bad]["waiting"] == 1
    if how == "its row cannot be read":
        assert bad not in states and bad not in sent


# --- what the second connection carries -----------------------------------------------------------


def test_release_notes_and_courses_use_the_first_connection_only(monkeypatch):
    w = Two()
    s = w.settings(courses_from_central=True)
    assert stores.link_store(s) is w.links[FIRST]
    assert run(notes.fetch(s, stores.link_store(s), transport=w.transport))
    assert w.hosts() == {TEST_URL}
    asked = []

    async def _check_in(settings, store, **kw):
        asked.append(store.connection)

    monkeypatch.setattr("courses.sync.check_in", _check_in)
    run(service.run_all(s, None, force=True, transport=w.transport))
    assert asked == [FIRST]
    w.calls.clear()
    others = set(contract.ENDPOINTS) - service.PRODUCTION_ENDPOINTS
    assert {"release_notes", "courses", "courses_version", "course_picture"} <= others
    for endpoint in others:
        with pytest.raises(ValueError, match="never asked of the production"):
            run(service.ask_central(s, w.links[PRODUCTION], endpoint, {}, transport=w.transport))
    assert w.calls == []


def test_my_reports_and_the_way_in_follow_the_store_given():
    w = Two()
    w.file(PRODUCTION), w.file(FIRST)
    s = w.settings()
    first = run(members.my_reports(s, w.links[FIRST], w.queue, MARK, transport=w.transport))
    second = run(members.my_reports(s, w.links[PRODUCTION], w.queue, MARK, transport=w.transport,
                                    waiting_too=False))
    assert (first["reports"][0]["title"], second["reports"][0]["title"]) == (TEST_URL, PROD_URL)
    assert {r["destination"] for r in first["waiting"]} == {FIRST, PRODUCTION} and second["waiting"] == []
    for c, url in HOST_OF.items():
        assert run(service.open_central(s, w.links[c], DOUG, transport=w.transport)).startswith(url + "/central/")
        assert service.can_open(s, w.links[c].row, c) and members.connected(s, w.links[c].row, c)
    # The first one down leaves the second's answer, and the other way round.
    w.down = {TEST_URL}
    first = run(members.my_reports(s, w.links[FIRST], w.queue, MARK, transport=w.transport))
    assert first["unavailable"] and len(first["waiting"]) == 2 and first["reports"] == []
    assert run(members.network(s, w.links[PRODUCTION], MARK, transport=w.transport))["reports"]


# --- the switch ------------------------------------------------------------------------------------


@pytest.mark.parametrize("off", [{"central_modes": False}, {"central_services": False}, {"central_reporting": False}])
def test_nothing_reaches_production_unless_every_switch_is_on(off):
    w = Two(enroll=False)
    s = w.settings(coded=True, **off)
    run(service.run_all(s, w.codes, force=True, transport=w.transport))
    w.deliver(s, every=True)
    assert PROD_URL not in w.hosts() and w.links[PRODUCTION].row is None
    assert service.CODE_KEYS[PRODUCTION] in w.codes.values  # the code is kept
    assert not service.modes_in_effect(s, {"token": "x", "central_url": PROD_URL})


def test_the_switch_is_off_by_default_and_needs_the_enrollment():
    assert Settings().central_modes is False
    w = Two(enroll=False)
    assert not service.modes_in_effect(w.settings(), None)
    w = Two()
    assert service.modes_in_effect(w.settings(), w.links[PRODUCTION].row)
    assert not service.modes_in_effect(w.settings(), w.links[FIRST].row)


def test_the_settings_the_table_and_the_revision_are_registered():
    from core.sandbox_reset import KEEP_TABLES, RESET_TABLES
    from core.settings_registry import BY_KEY, is_secret

    for key in ("central_modes", "central_production_url", "central_production_enrollment_code"):
        assert BY_KEY[key].component == "both"
    assert is_secret("central_production_enrollment_code")
    assert {"central_link", "reporting_report"} <= set(KEEP_TABLES)
    assert not {"central_link", "reporting_report"} & set(RESET_TABLES)
    # A report saved before the revision goes by the first connection.
    assert stores.reporting_report.c.destination.server_default.arg == FIRST == "central"
    revision = (ROOT / "alembic/versions/0078_central_modes.py").read_text()
    assert 'server_default="central"' in revision and "nullable=False" in revision


def test_the_worker_runs_both_connections():
    text = (ROOT / "worker.py").read_text()
    assert "await _reporting.run_all(settings, settings_store)" in text
    assert "await _report_delivery.deliver_all(settings, _queue_store(settings))" in text
    assert "_reporting.run_once(" not in text and "deliver_due(" not in text


# --- System Settings --------------------------------------------------------------------------------


def test_the_readiness_card_shows_both_only_while_the_second_is_on():
    from setup import readiness

    w = Two()
    w.file(PRODUCTION), w.file(PRODUCTION), w.file(FIRST)
    both = run(readiness.central_block(w.settings()))
    assert TEST_URL in both["summary"] and PROD_URL in both["production"]["summary"]
    assert (both["reportsWaiting"], both["production"]["reportsWaiting"]) == (1, 2)
    assert both["production"]["check"]["label"] == "production central system"
    # Off with reports still waiting for it: said, not hidden.
    off = run(readiness.central_block(w.settings(central_modes=False)))
    assert off["production"]["on"] is False and off["production"]["reportsWaiting"] == 2
    w.deliver()
    assert "production" not in run(readiness.central_block(w.settings(central_modes=False)))
    assert "production" not in run(readiness.central_block(w.settings(central_services=False)))


def test_check_now_checks_both_and_answers_when_one_is_down(monkeypatch):
    from fastapi.testclient import TestClient

    from core.app import create_app
    from forms import info_request

    w = Two()
    for k, v in {"SESSION_SECRET": "t", "CENTRAL_REPORTING": "true", "CENTRAL_SERVICES": "true",
                 "CENTRAL_MODES": "true", "CENTRAL_SERVICES_URL": TEST_URL, "CENTRAL_PRODUCTION_URL": PROD_URL,
                 "APP_ENCRYPTION_KEY": KEY, "SETUP_ENABLED": "true"}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    admin = {"userName": "adm", "name": "Ada", "isAdmin": True, "userId": "u1", "token": "t", "teams": []}
    monkeypatch.setattr("setup.router._require_admin", lambda request: admin)
    logged = []

    async def _log(user, action, summary, detail):
        logged.append((summary, detail))

    monkeypatch.setattr("setup.router._log", _log)
    real = httpx.AsyncClient
    monkeypatch.setattr("reporting.service.httpx.AsyncClient",
                        lambda **kw: real(**{**kw, "transport": w.transport}))
    from setup.router import router as setup_router

    app = create_app([info_request.SPEC])
    app.include_router(setup_router)  # not mounted by itself: this test has no database
    client = TestClient(app, base_url="https://testserver")
    w.file(PRODUCTION), w.file(FIRST)
    w.down = {TEST_URL}
    monkeypatch.setattr(Settings, "store_enabled", property(lambda self: True))
    r = client.post("/setup/api/central/check", json={})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["ok"] is False and j["reportsWaiting"] == 1
    assert j["production"]["ok"] is True and j["production"]["reportsWaiting"] == 0
    assert "Production: Enrolled as" in logged[0][0] and logged[0][1]["production"]["enrolled"] is True
