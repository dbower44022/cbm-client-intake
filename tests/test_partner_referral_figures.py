"""*Clients referred* and *Referrals per month* on a partner's Analytics tab
count every client the partner referred (Doug's ruling 150.4, 12-29-26): the
one named exception to the rule that a record's figures run as the viewer. The
viewer's own read of the partner is the gate, only the count is read under the
organisation-wide key, and every other figure still runs as the viewer."""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from forms import info_request

ANALYTICS = "/analytics/api/record/CPartnerProfile/P1"
TAB = "/partnersessions/api/records/P1/referredclients"
MANAGER = {"userId": "u1", "userName": "pam", "name": "Pam Partner", "isAdmin": False,
           "teams": ["Partner Management Team"], "token": "tok"}
#: Two on the partner's own link, two by a campaign, one of them on both.
SINGLE = ["E1", "E2", "E3"]
MANY = ["E3", "E4"]
CREATED = {"E1": "2026-01-05 10:00:00", "E2": "2026-02-05 10:00:00",
           "E3": "2026-02-20 10:00:00", "E4": "2026-03-05 10:00:00"}


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class Crm:
    """One partner as one sign-in sees it: ``engagements`` and ``sessions``
    are the ids this sign-in may read."""

    def __init__(self, engagements=(), sessions=(), *, reads=True, fail=None):
        self.engagements, self.sessions = set(engagements), list(sessions)
        self.reads, self.fail = reads, fail or {}
        self.calls: list[tuple] = []

    async def get(self, entity, record_id, select=None):
        self.calls.append(("get", entity, record_id))
        if not self.reads:
            raise EspoError(f"get {entity}/{record_id} failed: HTTP 403 forbidden")
        return {"id": record_id, "name": "Cuyahoga"}

    async def list_related(self, entity, record_id, link, *, select=None, max_size=200, offset=0):
        self.calls.append(("related", link, select))
        if link in self.fail:
            raise EspoError(self.fail[link])
        ids = [i for i in {"engagements": SINGLE, "referredEngagements": MANY}[link]
               if i in self.engagements]
        rows = [{"id": i, "name": f"Secret client {i}", "createdAt": CREATED[i]} for i in ids]
        return {"total": len(rows), "list": rows[offset:offset + max_size]}

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0, **kw):
        self.calls.append(("list", entity, select))
        if entity == "CSession" and any(c.get("attribute") == "partnerSessionId" for c in where or []):
            rows = [{"id": s, "name": s, "dateStart": "2026-03-01 15:00:00", "status": "Completed",
                     "partnerSessionId": "P1"} for s in self.sessions]
        elif entity == "CEngagement":
            rows = [{"id": i} for i in sorted(self.engagements)]
        else:
            rows = []
        return {"total": len(rows), "list": rows[offset:offset + max_size]}

    async def metadata(self, key):
        return {}


def _client(monkeypatch, own, system, **env):
    for k, v in {"SESSION_SECRET": "s", "ANALYTICS_ENABLED": "true", **env}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    app = create_app([info_request.SPEC])
    from analytics.store import MemoryAnalyticsStore
    app.state.analytics_store = MemoryAnalyticsStore()
    for where in ("analytics.router", "sessions.router"):
        monkeypatch.setattr(f"{where}.current_user", lambda request, key=None: MANAGER)
        monkeypatch.setattr(f"{where}.client_for", lambda settings, user: own["who"])
        monkeypatch.setattr(f"{where}._system_client", lambda settings: system)
    return TestClient(app)


def _figures(client) -> dict:
    r = client.get(ANALYTICS, params={"range": "all"})
    assert r.status_code == 200, r.text
    return {p["key"]: p["result"] for p in r.json()["panels"]}


def _month_total(figures) -> int:
    return sum(p["value"] for p in figures["referrals_month"]["data"]["points"])


def test_a_manager_who_reads_one_of_four_clients_sees_four_in_both_figures_as_the_list_does(monkeypatch):
    own = {"who": Crm(["E1"])}
    with _client(monkeypatch, own, Crm(CREATED)) as c:
        figures = _figures(c)
        listed = c.get(TAB).json()["records"]
    assert figures["referred"]["data"]["value"] == 4 == _month_total(figures) == len(listed)
    months = {p["bucket"]: p["value"] for p in figures["referrals_month"]["data"]["points"] if p["value"]}
    assert months == {"2026-01": 1, "2026-02": 2, "2026-03": 1}


def test_the_viewers_own_read_of_the_partner_is_the_gate_and_nothing_is_kept(monkeypatch):
    own, system = {"who": Crm(["E1"])}, Crm(CREATED)
    with _client(monkeypatch, own, system) as c:
        assert _figures(c)["referred"]["data"]["value"] == 4
        # The next person may not read the partner: no figure from the last.
        own["who"], system.calls = Crm(reads=False), []
        r = c.get(ANALYTICS)
    assert r.status_code == 403 and "panels" not in r.json()
    assert not [x for x in system.calls if x[0] == "related"]


@pytest.mark.asyncio
@pytest.mark.parametrize("key", ["partner_referred_clients", "partner_referrals_per_month"])
async def test_the_figure_makes_the_gate_itself_whoever_calls_it(monkeypatch, key):
    from analytics.registry import MetricContext, RecordRef, get_metric
    from analytics.service import resolve_metric

    system = Crm(CREATED)
    monkeypatch.setattr("analytics.router._system_client", lambda settings: system)
    ctx = MetricContext(settings=get_settings(), espo=Crm(reads=False),
                        record=RecordRef("CPartnerProfile", "P1", "P1"))
    result = await resolve_metric(get_metric(key), ctx)
    assert result["data"] is None and result["error"]
    assert system.calls == []


def test_only_the_count_leaves_and_only_dates_are_asked_for(monkeypatch):
    system = Crm(CREATED)
    with _client(monkeypatch, {"who": Crm()}, system) as c:
        body = c.get(ANALYTICS, params={"range": "all"}).text
    assert "Secret client" not in body
    assert not [i for i in CREATED if f'"{i}"' in body]
    related = [x for x in system.calls if x[0] == "related"]
    assert {x[2] for x in related} == {"id,createdAt"}
    assert len(related) == 2, "one read of each link serves both figures"


def test_every_other_figure_on_the_partner_still_runs_as_the_viewer(monkeypatch):
    own, system = {"who": Crm(["E1"], ["mine"])}, Crm(CREATED, ["mine", "theirs"])
    with _client(monkeypatch, own, system) as c:
        figures = _figures(c)
    assert figures["meetings"]["data"]["value"] == 1
    assert [r["name"] for r in figures["recent"]["data"]["rows"]] == ["mine"]
    assert not [x for x in system.calls if x[:2] == ("list", "CSession")]


def test_a_list_cut_short_is_said_and_never_a_lower_number(monkeypatch):
    broken = Crm(CREATED, fail={"referredEngagements": "list_related failed: HTTP 500"})
    with _client(monkeypatch, {"who": Crm()}, broken) as c:
        figures = _figures(c)
    assert figures["referred"]["data"] is None and figures["referred"]["error"]
    gone = Crm(CREATED, fail={"referredEngagements": "list_related failed: HTTP 404 Not Found"})
    with _client(monkeypatch, {"who": Crm()}, gone) as c:
        assert _figures(c)["referred"]["data"]["value"] == 3


def test_a_deployment_with_no_key_counts_what_the_viewer_reaches(monkeypatch):
    with _client(monkeypatch, {"who": Crm(["E1"])}, None) as c:
        assert _figures(c)["referred"]["data"]["value"] == 1


def test_the_download_holds_the_same_count_and_names_no_client(monkeypatch):
    from openpyxl import load_workbook

    with _client(monkeypatch, {"who": Crm(["E1"])}, Crm(CREATED), ANALYTICS_UPGRADE="true") as c:
        r = c.post("/analytics/api/export/panel", json={
            "page": "record-partner", "panel": "referred", "range": "all",
            "record": {"entity": "CPartnerProfile", "id": "P1"}})
    assert r.status_code == 200, r.text
    cells = [v for ws in load_workbook(io.BytesIO(r.content)) for row in ws.iter_rows(values_only=True)
             for v in row if v is not None]
    assert 4 in cells and "Secret client" not in str(cells)


def test_no_other_figure_uses_the_exception():
    """The function that reads past the viewer's access has two callers."""
    import inspect

    from analytics import records

    assert inspect.getsource(records).count("await _referred_dates(") == 2
