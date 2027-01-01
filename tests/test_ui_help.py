"""Help completed, phase 8 (UI_HELP; UI-STANDARDS.md UI-30).

The help agent reads only the members' guides, the application's first;
answers within the monthly budget; Report a defect and Request an
enhancement reach the alert address with the page and the member; and
everything is off with the switch.
"""

from __future__ import annotations

import types

import pytest
from fastapi.testclient import TestClient

from core.config import get_settings
from helpdesk import agent
from tests.test_home_v2 import _app, _login


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_the_guides_follow_the_application():
    assert agent.guides_for("/analytics/") == ("analytics-guide.md",)
    assert "mentor-administration.md" in agent.guides_for("/mentoradmin/record/1")
    assert agent.guides_for("/nowhere/") == agent.guides_for("/")


def test_help_in_client_management_says_where_a_phone_number_is():
    """Neither model could answer "What is the phone number of my client?" (item 174)."""
    asked = agent.opening("/mentorsessions/record/E1", "Client Management", "What is the phone number of my client?")
    assert '<guide name="client-record.md">' in asked and "## The client's phone number" in asked


def test_only_listed_guides_can_be_read():
    assert agent.read_guide("../.env") == "That guide is not in the list."
    assert agent.read_guide("CLAUDE.md") == "That guide is not in the list."
    assert agent.read_guide("analytics-guide.md").strip()


# --- a guide only some chapters may read (#175) ----------------------------------

RESOURCES_GUIDE = "resources-guide.md"


async def _asked(monkeypatch, offered: bool, page: str) -> tuple[dict, str]:
    """One question on ``page``, the agent asking for the Resources guide:
    what the first call was given, and what reading the guide returned."""
    calls = []

    async def fake_offered(settings):
        return offered

    async def send(client, kwargs):
        calls.append(kwargs)
        return await client.create(**kwargs)

    class Asks(FakeClient):
        async def create(self, **kw):
            out = await super().create(**kw)
            if self.calls == 1:
                out.content[0].input = {"name": RESOURCES_GUIDE}
            return out

    monkeypatch.setattr("resources.service.offered", fake_offered)
    here = await agent.guides_here(get_settings())
    out = await agent.answer(Asks(), page, "", "Where are the templates?", model="m", send=send, here=here)
    assert out.answer
    return calls[0], calls[1]["messages"][2]["content"][0]["content"]


@pytest.mark.parametrize("page", ["/", "/resources/"])
async def test_a_chapter_without_resources_never_hears_of_its_guide(monkeypatch, page):
    first, read = await _asked(monkeypatch, False, page)
    assert RESOURCES_GUIDE not in str(first)
    assert read == "That guide is not in the list."


async def test_a_chapter_with_resources_has_its_guide(monkeypatch):
    first, read = await _asked(monkeypatch, True, "/")
    assert f"- {RESOURCES_GUIDE}: " in first["messages"][0]["content"]
    assert RESOURCES_GUIDE in first["tools"][0]["input_schema"]["properties"]["name"]["enum"]
    assert read.startswith("# Resources")
    first, _ = await _asked(monkeypatch, True, "/resources/")
    assert f'<guide name="{RESOURCES_GUIDE}">' in first["messages"][0]["content"]


def test_the_page_asks_with_this_chapters_guides(monkeypatch):
    seen = []

    async def fake_answer(*a, here, **kw):
        seen.append(RESOURCES_GUIDE in here)
        return agent.Outcome("Yes.")

    async def fake_offered(settings):
        return settings.resources

    monkeypatch.setattr(agent, "answer", fake_answer)
    monkeypatch.setattr("resources.service.offered", fake_offered)
    for on in ("false", "true"):
        get_settings.cache_clear()
        app = _app(monkeypatch, UI_HELP="true", RESOURCES=on)
        with TestClient(app) as c:
            app.state.anthropic_client = FakeClient
            _login(monkeypatch, c)
            assert c.post("/api/help/ask", json={"question": "Where?", "page": "/"}).json()["answered"] is True
    assert seen == [False, True]


class _Block(types.SimpleNamespace):
    pass


class FakeClient:
    """A guide read, then an answer."""

    def __init__(self):
        self.calls = 0
        self.messages = self

    async def create(self, **kw):
        self.calls += 1
        usage = types.SimpleNamespace(input_tokens=10, output_tokens=10,
                                      cache_read_input_tokens=0, cache_creation_input_tokens=0)
        if self.calls == 1:
            blk = _Block(type="tool_use", id="t1", name="read_guide", input={"name": "my-settings.md"})
            return types.SimpleNamespace(content=[blk], usage=usage, model="claude-opus-5-5", stop_reason="tool_use")
        return types.SimpleNamespace(content=[_Block(type="text", text="Open **My Settings** from the menu under your name.")],
                                     usage=usage, model="claude-opus-5-5", stop_reason="end_turn")


async def test_the_agent_reads_a_guide_then_answers():
    out = await agent.answer(FakeClient(), "/", "Home", "Where is the text size?", model="claude-opus-5-5")
    assert out.answer.startswith("Open **My Settings**") and not out.error


def test_help_is_off_with_the_switch(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        _login(monkeypatch, c)
        assert c.get("/api/help/state").status_code == 404
        assert c.post("/api/help/report", json={"kind": "defect", "text": "x"}).status_code == 404


def test_without_a_key_the_assistant_says_so(monkeypatch):
    with TestClient(_app(monkeypatch, UI_HELP="true", ANTHROPIC_API_KEY="")) as c:
        _login(monkeypatch, c)
        st = c.get("/api/help/state").json()
        assert st["available"] is False and "not set up" in st["words"]


def test_a_question_is_answered_with_a_client(monkeypatch):
    app = _app(monkeypatch, UI_HELP="true")
    with TestClient(app) as c:
        app.state.anthropic_client = FakeClient
        _login(monkeypatch, c)
        d = c.post("/api/help/ask", json={"question": "Where is the text size?", "page": "/"}).json()
        assert d["answered"] is True and "My Settings" in d["answer"]
        assert c.post("/api/help/ask", json={"question": "  ", "page": "/"}).status_code == 422


def test_a_report_reaches_the_alert_address_with_the_page_and_the_member(monkeypatch):
    sent = []

    async def fake_alert(settings, text):
        sent.append(text)

    monkeypatch.setattr("core.monitoring.send_alert", fake_alert)
    with TestClient(_app(monkeypatch, UI_HELP="true")) as c:
        _login(monkeypatch, c)
        r = c.post("/api/help/report", json={"kind": "defect", "text": "The Save button did nothing.",
                                              "page": "/mentoradmin/", "version": "0.432.0"})
        assert r.status_code == 200
        assert sent and "Defect report from Jane Doe (jdoe)" in sent[0]
        assert "Page: /mentoradmin/" in sent[0] and "The Save button did nothing." in sent[0]
        assert c.post("/api/help/report", json={"kind": "other", "text": "x"}).status_code == 422
