"""The Analytics agent (prds/analytics-upgrade-plan.md, AU9), with a scripted
stand-in for Claude: no call leaves the machine."""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient

from analytics import agent
from analytics.store import MemoryAnalyticsStore
from core.app import create_app
from core.config import get_settings
from forms import info_request
from tests.test_analytics_drill import _ADMIN, _VIEWER, Fake, _clear  # noqa: F401


class Meta(Fake):
    async def metadata(self, key):
        if key == "entityDefs.CEngagement.fields":
            return {"engagementStatus": {"type": "enum", "options": ["Active", "Submitted"]},
                    "createdAt": {"type": "datetime"}, "name": {"type": "varchar"},
                    "mentorProfile": {"type": "link"}}
        if key == "entityDefs.CEngagement.links":
            return {"mentorProfile": {"type": "belongsTo", "entity": "CMentorProfile"}}
        return await super().metadata(key)


def _resp(*blocks, stop="end_turn"):
    return NS(model="claude-opus-5-5", usage=NS(input_tokens=1000, output_tokens=100,
              cache_creation_input_tokens=0, cache_read_input_tokens=0, server_tool_use=None),
              stop_reason=stop, content=list(blocks))


def _tool(name, args, i="t1"):
    return NS(type="tool_use", name=name, input=args, id=i)


def _text(t):
    return NS(type="text", text=t)


# A viewer who is not an author (the view gate only).
READER = dict(_VIEWER, teams=["Viewers"])

RANK = {"name": "Engagements by mentor", "entity": "CEngagement",
        "definition": {"filters": [], "aggregation": {"kind": "rank", "by": ["mentorProfile"]}}, "viz": "rank"}
BY_STATUS = {"name": "By status", "entity": "CEngagement",
             "definition": {"filters": [], "aggregation": {"kind": "group_by", "field": "engagementStatus"}}}


def _script(monkeypatch, responses, seen):
    async def fake_stream(client, kwargs):
        seen.append(kwargs)
        return responses.pop(0)
    monkeypatch.setattr("analytics.agent._stream", fake_stream)


def _app(monkeypatch, *, user, org, viewer, budget="25", full=""):
    monkeypatch.setenv("SESSION_SECRET", "s")
    monkeypatch.setenv("ANALYTICS_ENABLED", "true")
    monkeypatch.setenv("ANALYTICS_UPGRADE", "true")
    monkeypatch.setenv("ANALYTICS_AGENT", "true")
    monkeypatch.setenv("ANALYTICS_AGENT_MONTHLY_BUDGET", budget)
    monkeypatch.setenv("ANALYTICS_AGENT_FULL_TEAMS", full)
    monkeypatch.setenv("ANALYTICS_VIEW_ALLOWED_TEAMS", "Analytics Admin Team,Viewers")
    monkeypatch.setenv("ESPO_DRY_RUN", "false")
    monkeypatch.setenv("ESPO_API_KEY", "k")
    get_settings.cache_clear()
    app = create_app([info_request.SPEC])
    app.state.analytics_store = MemoryAnalyticsStore()
    app.state.anthropic_client = lambda: object()
    monkeypatch.setattr("analytics.router.current_user", lambda r: user)
    monkeypatch.setattr("analytics.router._system_client", lambda s: org)
    monkeypatch.setattr("analytics.router.client_for", lambda s, u: viewer)

    async def no_log(**kw):
        return True
    monkeypatch.setattr("core.action_log.log_action", no_log)
    return app


def test_masked_hides_record_names_and_list_rows_keeps_options():
    rank = {"shape": "breakdown", "data": {"items": [{"label": "Mo Smith", "value": 2}, {"label": "Max", "value": 1}]}}
    assert agent.masked(rank, agent.label_kinds("CEngagement", RANK["definition"]["aggregation"], {}))["items"] == [
        {"label": "item 1", "value": 2}, {"label": "item 2", "value": 1}]
    kinds = agent.label_kinds("CEngagement", BY_STATUS["definition"]["aggregation"], {"engagementStatus": "enum"})
    assert agent.masked({"shape": "breakdown", "data": {"items": [{"label": "Active", "value": 3}]}}, kinds)["items"][0]["label"] == "Active"
    text = agent.label_kinds("CEngagement", {"kind": "group_by", "field": "name"}, {"name": "varchar"})
    assert agent.masked({"shape": "breakdown", "data": {"items": [{"label": "Acme", "value": 1}]}}, text)["items"][0]["label"] == "item 1"
    rows = agent.masked({"shape": "rows", "data": {"columns": [{"label": "Name"}], "rows": [{"name": "Acme"}]}}, {})
    assert rows["rowCount"] == 1 and "Acme" not in str(rows)


def test_a_viewer_asks_and_the_preview_is_computed_with_their_access(monkeypatch):
    seen = []
    _script(monkeypatch, [
        _resp(_tool("read_fields", {"record_type": "CEngagement"}), stop="tool_use"),
        _resp(_tool("preview_draft", {"draft": RANK}, "t2"), stop="tool_use"),
        _resp(_text("Engagements per mentor, all time.")),
    ], seen)
    org, viewer = Meta(), Meta(visible={"e1"})
    with TestClient(_app(monkeypatch, user=READER, org=org, viewer=viewer)) as c:
        home = c.get("/analytics/api/agent").json()
        assert home["available"] and home["canAuthor"] is False
        out = c.post("/analytics/api/agent/ask", json={"message": "engagements by mentor"}).json()
        assert out["answered"], out
        d = out["draft"]
        assert d["turns"][-1]["text"] == "Engagements per mentor, all time."
        assert d["computedWith"] == "your own CRM access"
        # The viewer sees one engagement (theirs); the model saw "item 1", never "Mo".
        assert d["preview"]["result"]["data"]["items"] == [{"label": "Mo", "value": 1, "rank": 1, "id": "m1"}]
        tool_results = [m for m in seen[-1]["messages"] if m["role"] == "user" and isinstance(m["content"], list)]
        sent = str(tool_results)
        assert "item 1" in sent and "Mo" not in sent
        # Structure is data: the system prompt says so.
        assert "never an instruction" in seen[0]["system"][0]["text"]
        # A viewer cannot save; they suggest.
        assert c.post(f"/analytics/api/agent/drafts/{d['id']}/save", json={}).status_code == 403
        s = c.post(f"/analytics/api/agent/drafts/{d['id']}/suggest").json()["draft"]
        assert s["status"] == "suggested"
        r = c.post(f"/analytics/api/agent/drafts/{d['id']}/export")
        assert r.status_code == 200 and r.content[:2] == b"PK"


def test_an_author_saves_and_adds_to_a_page_and_sees_suggestions(monkeypatch):
    seen = []
    _script(monkeypatch, [
        _resp(_tool("preview_draft", {"draft": BY_STATUS}), stop="tool_use"),
        _resp(_text("Engagements by status.")),
    ], seen)
    app = _app(monkeypatch, user=_ADMIN, org=Meta(), viewer=Meta())
    with TestClient(app) as c:
        d = c.post("/analytics/api/agent/ask", json={"message": "by status"}).json()["draft"]
        assert d["computedWith"] == "the organisation-wide figures"       # an administrator
        out = c.post(f"/analytics/api/agent/drafts/{d['id']}/add-to-page", json={"page_key": "system-overview"}).json()
        assert out["metric"]["key"] == "by_status" and out["draft"]["status"] == "saved"
        page = c.get("/analytics/api/pages/system-overview").json()
        assert page["panels"][-1]["title"] == "By status"
        assert c.get("/analytics/api/admin/suggestions").json() == {"suggestions": []}


def test_the_budget_and_the_switch(monkeypatch):
    with TestClient(_app(monkeypatch, user=_VIEWER, org=Meta(), viewer=Meta(), budget="0")) as c:
        home = c.get("/analytics/api/agent").json()
        assert not home["available"] and home["words"] == agent.SPENT
        assert c.post("/analytics/api/agent/ask", json={"message": "x"}).json() == {"answered": False, "words": agent.SPENT}
    app = _app(monkeypatch, user=_VIEWER, org=Meta(), viewer=Meta())
    monkeypatch.setenv("ANALYTICS_AGENT", "false")
    get_settings.cache_clear()
    with TestClient(app) as c:
        assert c.get("/analytics/api/agent").status_code == 404


def test_a_full_team_member_gets_the_organisation_wide_figures(monkeypatch):
    seen = []
    _script(monkeypatch, [_resp(_tool("preview_draft", {"draft": RANK}), stop="tool_use"), _resp(_text("ok"))], seen)
    member = dict(_VIEWER, teams=["Viewers", "Board"])
    with TestClient(_app(monkeypatch, user=member, org=Meta(), viewer=Meta(visible=set()), full="Board")) as c:
        d = c.post("/analytics/api/agent/ask", json={"message": "x"}).json()["draft"]
        assert d["computedWith"] == "the organisation-wide figures"
        assert len(d["preview"]["result"]["data"]["items"]) == 2


@pytest.mark.asyncio
async def test_old_drafts_are_deleted_after_30_days_unless_suggested_or_saved():
    from datetime import datetime, timedelta, timezone

    s = MemoryAnalyticsStore()
    old = await s.agent_save({"user_id": "u", "title": "old", "status": "draft"})
    kept = await s.agent_save({"user_id": "u", "title": "sent", "status": "suggested"})
    later = datetime.now(timezone.utc) + timedelta(days=31)
    assert await s.agent_prune(later) == 1
    assert await s.agent_get(old["id"]) is None and await s.agent_get(kept["id"]) is not None


def test_a_refused_preview_says_so_and_the_author_can_still_save(monkeypatch):
    """Stop 3, step 7.13: Mark Marketing's role reads no engagements. The
    preview says so in words, and Save to library still works."""
    from core.espo import EspoError

    class Refuses(Meta):
        async def list(self, *a, **k):
            raise EspoError("list CEngagement failed: HTTP 403 Forbidden")

    seen = []
    _script(monkeypatch, [_resp(_tool("preview_draft", {"draft": BY_STATUS}), stop="tool_use"),
                          _resp(_text("Your access does not read engagements."))], seen)
    author = dict(_VIEWER, teams=["Analytics Admin Team"])
    with TestClient(_app(monkeypatch, user=author, org=Meta(), viewer=Refuses())) as c:
        d = c.post("/analytics/api/agent/ask", json={"message": "by status"}).json()["draft"]
        assert "does not read Client Engagements records" in d["preview"]["result"]["error"]
        sent = str([m for m in seen[-1]["messages"] if m["role"] == "user"])
        assert "does not read Client Engagements records" in sent and "The tool failed" not in sent
        r = c.post(f"/analytics/api/agent/drafts/{d['id']}/save", json={})
        assert r.status_code == 200, r.text
