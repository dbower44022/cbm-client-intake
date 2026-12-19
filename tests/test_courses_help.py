"""Training help, phase 5 (prds/training-app-plan.md TR11, TR12, decisions 13
to 15): the gate and the budget, no secret in what Claude is sent or in what
comes back, no person in the stored row, tools that cannot write, and the
questions on the report by step."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from courses import helpagent
from courses.catalog import discover, load_course
from tests.test_courses import AS, KITTY, _client, _write_course, store  # noqa: F401

API_KEY = "trainhelpkey123456"
ANTHROPIC = "sk-ant-test-key-999"


def _help_env(monkeypatch, *, on=True, budget="25.0", crm="https://crm.train.example"):
    monkeypatch.setenv("TRAINING_HELP", "true" if on else "false")
    monkeypatch.setenv("TRAINING_HELP_MONTHLY_BUDGET", budget)
    monkeypatch.setenv("TRAINING_SYSTEM_CRM_URL", crm)
    monkeypatch.setenv("TRAINING_SYSTEM_API_KEY", API_KEY)
    monkeypatch.setenv("ANTHROPIC_API_KEY", ANTHROPIC)


class FakeEspo:
    """The training CRM as the read-only key sees it. Any write fails the test."""

    def __init__(self, rows=None):
        self.rows = rows or [{"id": "e1", "name": "Riverside Candle Co. KC", "status": "Pending Acceptance",
                              "description": "Call kitty.t on 216-555-0142 or write to real.person@example.com; pw1",
                              "mentorProfileId": "m1", "mentorProfileName": "Joe Mentor"}]
        self.calls = []

    async def metadata(self, key):
        return {"name": {"type": "varchar"}, "status": {"type": "enum"},
                "description": {"type": "text"}, "mentorProfile": {"type": "link"},
                "emailAddress": {"type": "email"}, "phoneNumber": {"type": "phone"},
                "billingAddress": {"type": "address"}}

    async def list(self, entity, **kw):
        self.calls.append(("list", entity, kw))
        return {"total": len(self.rows), "list": self.rows}

    async def get(self, entity, rid, select=None):
        self.calls.append(("get", entity, rid))
        return self.rows[0]

    async def create(self, *a, **k):
        raise AssertionError("help tried to write")

    update = delete = relate = unrelate = create


def _resp(content, stop="end_turn"):
    usage = SimpleNamespace(input_tokens=1000, output_tokens=100, cache_creation_input_tokens=0,
                            cache_read_input_tokens=0, server_tool_use=None)
    return SimpleNamespace(model="claude-opus-5-5", usage=usage, stop_reason=stop, content=content)


def _text(t):
    return SimpleNamespace(type="text", text=t)


def _use(name, args, uid="tu1"):
    return SimpleNamespace(type="tool_use", id=uid, name=name, input=args)


@pytest.fixture
def claude(monkeypatch):
    """A scripted Claude: each reply in turn; every request kept."""
    state = {"replies": [], "sent": []}

    async def fake_stream(client, kwargs):
        state["sent"].append(json.dumps(kwargs, default=str))
        return state["replies"].pop(0)

    monkeypatch.setattr(helpagent, "_stream", fake_stream)
    espo = FakeEspo()
    monkeypatch.setattr(helpagent, "records_client",
                        lambda settings: helpagent.ReadOnlyRecords(espo))
    state["espo"] = espo
    return state


def _ask(c, step="1.1", question="Why is it still Pending Acceptance?"):
    return c.post("/api/courses/small/help", json={"step": step, "question": question, **AS})


# --- the gate and the budget --------------------------------------------------------------

def test_switched_off_the_button_says_unavailable(monkeypatch, tmp_path, store, claude):
    _help_env(monkeypatch, on=False)
    c = _client(monkeypatch, tmp_path, user=KITTY)
    page = c.get("/api/courses/small").json()
    assert page["help"]["available"] is False and "Ask your trainer" in page["help"]["words"]
    r = _ask(c)
    assert r.status_code == 200 and r.json() == {"answered": False, "words": helpagent.UNAVAILABLE}
    assert claude["sent"] == [] and store.help == []


def test_no_crm_address_is_unavailable(monkeypatch, tmp_path, store, claude):
    _help_env(monkeypatch, crm="")
    c = _client(monkeypatch, tmp_path, user=KITTY)
    assert _ask(c).json()["answered"] is False and claude["sent"] == []


def test_a_spent_budget_stops_the_next_question(monkeypatch, tmp_path, store, claude):
    _help_env(monkeypatch, budget="1.0")
    store.help.append({"id": "x", "course_id": "other", "revision": "1.0", "step": "1.1",
                       "question": "q", "answer": "a", "status": "answered", "cost": 1.0,
                       "asked_at": datetime.now(timezone.utc)})
    c = _client(monkeypatch, tmp_path, user=KITTY)
    assert c.get("/api/courses/small").json()["help"]["words"] == helpagent.SPENT
    assert _ask(c).json() == {"answered": False, "words": helpagent.SPENT}
    assert claude["sent"] == []


def test_last_months_spend_does_not_count(monkeypatch, tmp_path, store):
    old = datetime.now(timezone.utc).replace(day=1) - timedelta(days=2)
    store.help.append({"id": "x", "course_id": "c", "revision": "1.0", "step": "1.1", "question": "q",
                       "answer": "a", "status": "answered", "cost": 99.0, "asked_at": old})
    assert asyncio.run(store.help_spent_this_month()) == 0.0


# --- one question ----------------------------------------------------------------------------

def test_a_question_is_answered_and_kept_without_the_person(monkeypatch, tmp_path, store, claude):
    _help_env(monkeypatch)
    claude["replies"] = [
        _resp([_use("search_records", {"record_type": "CEngagement", "text": "Riverside Candle Co. KC",
                                       "link_field": "", "link_id": ""})], stop="tool_use"),
        _resp([_text("Your engagement is still Pending Acceptance, so the analysis has not run.")]),
    ]
    c = _client(monkeypatch, tmp_path, user=KITTY)
    r = _ask(c)
    assert r.json() == {"answered": True,
                        "answer": "Your engagement is still Pending Acceptance, so the analysis has not run."}
    (row,) = store.help
    assert (row["course_id"], row["step"], row["status"]) == ("small", "1.1", "answered")
    assert row["cost"] > 0
    assert not {"user_id", "user_name", "asked_by"} & set(row)
    assert "Kitty" not in json.dumps(row, default=str) and "u-kitty" not in json.dumps(row, default=str)
    # The trainee's initials reach Claude, so it looks for their records first.
    assert "The trainee's initials: KC" in claude["sent"][0]


def test_no_secret_reaches_claude_or_the_trainee(monkeypatch, tmp_path, store, claude):
    _help_env(monkeypatch)
    claude["replies"] = [
        _resp([_use("read_record", {"record_type": "CEngagement", "record_id": "e1"})], stop="tool_use"),
        _resp([_text(f"Sign in with pw1 and key {API_KEY}; call 216-555-0142.")]),
    ]
    c = _client(monkeypatch, tmp_path, user=KITTY)
    answer = _ask(c).json()["answer"]
    sent = "\n".join(claude["sent"])
    for secret in ("pw1", API_KEY, ANTHROPIC, "real.person@example.com", "216-555-0142"):
        assert secret not in sent, secret
        assert secret not in answer, secret
    assert "the Client Administration sign-in, shown on the course page" in claude["sent"][0]
    assert "[email address]" in sent and "[telephone number]" in sent
    assert "emailAddress" not in sent and "billingAddress" not in sent
    assert "pw1" not in json.dumps(store.help, default=str)


def test_a_failed_answer_is_kept_and_told(monkeypatch, tmp_path, store, claude):
    _help_env(monkeypatch)

    async def boom(client, kwargs):
        raise RuntimeError("down")

    monkeypatch.setattr(helpagent, "_stream", boom)
    c = _client(monkeypatch, tmp_path, user=KITTY)
    body = _ask(c).json()
    assert body["answered"] is False and "ask your trainer" in body["words"]
    assert store.help[0]["status"] == "failed"


def test_an_unknown_step_and_another_person_are_refused(monkeypatch, tmp_path, store, claude):
    _help_env(monkeypatch)
    c = _client(monkeypatch, tmp_path, user=KITTY)
    assert _ask(c, step="cp-1").status_code == 404
    assert _ask(c, step="9.9").status_code == 404
    r = c.post("/api/courses/small/help", json={"step": "1.1", "question": "q",
                                                "asUser": "u-other", "asName": "Someone"})
    assert r.status_code == 409 and claude["sent"] == []


# --- the tools cannot write ----------------------------------------------------------------

def test_the_records_door_only_reads():
    public = {n for n in dir(helpagent.ReadOnlyRecords) if not n.startswith("_")}
    assert public == {"fields", "search", "read", "links_to", "find_linked"}
    espo = FakeEspo()
    door = helpagent.ReadOnlyRecords(espo)
    asyncio.run(door.search("CEngagement", "x"))
    asyncio.run(door.read("CEngagement", "e1"))
    assert {c[0] for c in espo.calls} == {"list", "get"}


def test_only_the_granted_record_types_and_listed_guides(tmp_path):
    m = helpagent.Material("small", "t", "1.1", "", "", ("business-evaluation-guide.md",), "KC",
                           helpagent.ReadOnlyRecords(FakeEspo()), [])
    text, err = asyncio.run(helpagent.run_tool("read_record", {"record_type": "User", "record_id": "u1"}, m))
    assert err and "not a record type" in text
    text, err = asyncio.run(helpagent.run_tool("read_guide", {"name": "../.env"}, m))
    assert err
    assert set(helpagent.RECORD_TYPES) == set(
        __import__("scripts.migrate_training_help_user", fromlist=["SCOPES"]).SCOPES)
    assert [t["name"] for t in helpagent.TOOLS] == ["read_guide", "search_records", "read_record",
                                                    "find_linked"]


def test_the_application_key_is_never_the_agents(monkeypatch):
    from core.config import get_settings

    _help_env(monkeypatch)
    monkeypatch.setenv("ESPO_API_KEY", "the-org-wide-key")
    get_settings.cache_clear()
    door = helpagent.records_client(get_settings())
    assert door._client._headers == {"X-Api-Key": API_KEY}
    get_settings.cache_clear()


# --- the material ----------------------------------------------------------------------------

def test_the_step_text_and_initials(tmp_path):
    from core.config import get_settings

    md = helpagent.course_text(load_course(_write_course(tmp_path)), get_settings())
    assert helpagent.step_text(md, "1.2").startswith("### 1.2 Press the button")
    assert "2.1" not in helpagent.step_text(md, "1.2")
    assert helpagent.initials("Doug Bower") == "DB"


def test_the_step_text_is_found_by_the_steps_key():
    """A step with a ``{#key}`` marker is asked about by its key, which is
    what the course page sends (prds/145-course-editor-plan.md D1)."""
    md = ("## 1. S\n\n### 1.1 Open\n\n- **Action:** open.\n\n"
          "### 1.2 Press the button {#k-press}\n\n- **Action:** press it.\n\n"
          "## 2. T\n\n### 2.1 Close\n\n- **Action:** close.\n")
    assert helpagent.step_text(md, "k-press").startswith("### 1.2 Press the button {#k-press}")
    assert "2.1" not in helpagent.step_text(md, "k-press")
    assert helpagent.step_text(md, "1.2") == ""
    assert helpagent.step_text(md, "1.1").startswith("### 1.1 Open")


def test_guides_are_read_from_course_yaml():
    courses = discover()
    assert courses["evaluation-demo"].guides == ("business-evaluation-guide.md",)
    assert helpagent.guides_of(courses["ambassador-demo"]) == (
        "ambassador-program.md", "ambassador-program-overview.md")


# --- the report (TR12) ---------------------------------------------------------------------

def test_the_report_shows_questions_by_step_with_no_name(monkeypatch, tmp_path, store, claude):
    _help_env(monkeypatch)
    now = datetime.now(timezone.utc)
    for i, step in enumerate(["2.1", "1.1", "1.1"]):
        store.help.append({"id": str(i), "course_id": "small", "revision": "1.0", "step": step,
                           "question": f"q{i}", "answer": f"a{i}", "status": "answered",
                           "cost": 0.1, "asked_at": now + timedelta(minutes=i)})
    c = _client(monkeypatch, tmp_path, user={**KITTY, "isAdmin": True})
    body = c.get("/api/courses/report/help?course=small").json()
    assert [s["key"] for s in body["steps"]] == ["1.1", "2.1"]
    assert [q["question"] for q in body["steps"][0]["questions"]] == ["q2", "q1"]
    assert body["steps"][0]["label"] == "1.1 Open the page"
    assert "Kitty" not in json.dumps(body)


def test_the_report_help_is_gated(monkeypatch, tmp_path, store):
    _help_env(monkeypatch)
    c = _client(monkeypatch, tmp_path, user=KITTY)
    assert c.get("/api/courses/report/help?course=small").status_code == 403


def test_the_page_carries_the_panel():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    html = (root / "courses/frontend/course.html").read_text(encoding="utf-8")
    js = (root / "courses/frontend/assets/course.js").read_text(encoding="utf-8")
    assert 'id="helpPanel"' in html and "I need help" in js
    assert ".disabled" not in js
    # An answer's marks are drawn by one shared function, and only after the text is escaped.
    marks = (root / "courses/frontend/assets/marks.js").read_text(encoding="utf-8")
    assert marks.index("&lt;") < marks.index("<strong>") < marks.index("<em>")
    report = (root / "courses/frontend/assets/report.js").read_text(encoding="utf-8")
    assert "CBMCourseMarks.html(text)" in js and "CBMCourseMarks.html(q.answer)" in report
    for page in ("course.html", "report.html"):
        assert "/courses/assets/marks.js" in (root / "courses/frontend" / page).read_text(encoding="utf-8")


class LinkedEspo(FakeEspo):
    """An engagement named after its contact, linked to the company."""

    async def metadata(self, key):
        if key.endswith(".links"):
            if key == "entityDefs.CEngagement.links":
                return {"clientOrganization": {"type": "belongsTo", "entity": "Account"},
                        "mentorProfile": {"type": "belongsTo", "entity": "CMentorProfile"}}
            return {}
        return {"name": {"type": "varchar"}, "engagementStatus": {"type": "enum"},
                "clientOrganization": {"type": "link"}}

    async def list(self, entity, **kw):
        self.calls.append(("list", entity, kw))
        where = kw.get("where") or []
        if entity == "CEngagement" and any(w.get("attribute") == "clientOrganizationId"
                                          and w.get("value") == "a1" for w in where):
            return {"total": 1, "list": [{"id": "e1", "name": "Morgan Reyes — Intake 2026-11-21",
                                          "engagementStatus": "Pending Acceptance",
                                          "clientOrganizationId": "a1"}]}
        return {"total": 0, "list": []}


def test_find_linked_follows_the_link_from_the_company():
    espo = LinkedEspo()
    got = asyncio.run(helpagent.ReadOnlyRecords(espo).find_linked("Account", "a1"))
    (key, page), = got["found"].items()
    assert key == "CEngagement by clientOrganization"
    assert page["records"][0]["engagementStatus"] == "Pending Acceptance"
    assert {c[0] for c in espo.calls} == {"list"}


def test_the_instructions_name_the_links_and_forbid_a_false_absence():
    assert "clientOrganization" in helpagent.SYSTEM and "find_linked" in helpagent.SYSTEM
    assert "Never say a record does not exist" in helpagent.SYSTEM
