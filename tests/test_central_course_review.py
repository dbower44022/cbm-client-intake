"""Review this draft (prds/145-course-editor-plan.md CE7, D11; task 6), with a
fake Claude client: the notes land beside their step, the budget and the
cost ceiling refuse in words before anything is sent, no sign-in password
or other secret is in what is sent, and the approval screen says whether
the version waiting was reviewed."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from central.courses import review
from core.config import get_settings
from tests.test_central_course_editor import API, _first_step, net, run  # noqa: F401 — the fixture

PASSWORD = "Hunter2-training-pw"
KEY = "sk-ant-api03-not-a-real-key-123456"


class FakeClaude:
    """Answers every review with ``answer`` (a dict, sent back as the JSON
    text) and keeps what each call sent."""

    def __init__(self, answer=None, cost_tokens=(1000, 500)):
        self.calls: list[dict] = []
        self.answer = answer or {"summary": "Clear.", "notes": []}
        self.tokens = cost_tokens
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self._stream))

    def _stream(self, **kwargs):
        self.calls.append(kwargs)
        fake = self

        class _Ctx:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *exc):
                return False

            async def get_final_message(self):
                return SimpleNamespace(
                    model=kwargs["model"], stop_reason="end_turn",
                    usage=SimpleNamespace(input_tokens=fake.tokens[0], output_tokens=fake.tokens[1],
                                          cache_read_input_tokens=0, cache_creation_input_tokens=0,
                                          server_tool_use=None),
                    content=[SimpleNamespace(type="text", text=json.dumps(fake.answer))])

        return _Ctx()


def _on(monkeypatch, net, claude=None, budget="10", ceiling="1.0"):
    monkeypatch.setenv("COURSE_REVIEW_MONTHLY_BUDGET", budget)
    monkeypatch.setenv("COURSE_REVIEW_COST_CEILING", ceiling)
    get_settings.cache_clear()
    if claude is not None:
        net.w.app.state.anthropic_client = lambda: claude
    return claude


def _press(net, version, client=None):
    return (client or net.mark).post(f"{API}/ambassador-demo/review", json={"version": version})


# --- the notes' placement ---------------------------------------------------------------------


def test_each_note_lands_beside_the_place_it_names(net, monkeypatch):
    page = net.open()
    sec, step = _first_step(page["model"])
    second = sec["steps"][1]
    claude = _on(monkeypatch, net, FakeClaude())
    claude.answer = {"summary": "Two steps need work.", "notes": [
        {"place": f"step:{step['key']}", "note": "Where names no tab."},
        {"place": f"step:{second['key']}", "note": "Two actions in one step."},
        {"place": "intro", "note": "Say who the course is for."},
        {"place": "nowhere", "note": "A place it was not given."}]}
    r = _press(net, page["version"])
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["reviewed"] is True and out["review"]["summary"] == "Two steps need work."
    by_place = {n["place"]: n for n in out["review"]["notes"]}
    assert by_place[f"step:{step['key']}"]["note"] == "Where names no tab."
    assert by_place[f"step:{step['key']}"]["label"].startswith("Step 1.1, ")
    assert by_place[f"step:{second['key']}"]["label"].startswith("Step 1.2, ")
    assert by_place["intro"]["label"] == "The introduction"
    # A place Claude was not given falls to the course, never lost.
    assert by_place["course"]["note"] == "A place it was not given."
    # The places were offered as the only answers, so a note cannot miss its step.
    sent = claude.calls[0]
    enum = sent["output_config"]["format"]["schema"]["properties"]["notes"]["items"]["properties"]["place"]["enum"]
    assert f"step:{step['key']}" in enum and "course" in enum and "intro" in enum
    assert f"<place id=\"step:{step['key']}\">" in sent["messages"][0]["content"]
    assert sent["model"] == "claude-opus-5-5" and sent["fallbacks"] == "default"
    # The editor opens with the review, kept in the central history with its cost.
    opened = net.open()
    assert opened["review"]["version"] == page["version"] and len(opened["review"]["notes"]) == 4
    rows = [h for h in run(net.w.people.list_history()) if h["action"] == review.ACTION]
    assert rows and rows[0]["category"] == "Courses" and rows[0]["details"]["cost"] > 0
    assert rows[0]["details"]["courseId"] == "ambassador-demo"


def test_every_step_and_checkpoint_of_the_course_is_a_place():
    from central.courses import editor
    from pathlib import Path

    folder = Path(__file__).resolve().parent.parent / "training" / "ambassador-course"
    md = next(folder.glob("*.md")).read_text()
    model = editor.to_model((folder / "course.yaml").read_text(), md)
    ids = [p["place"] for p in review.places(model)]
    for sec in model["sections"]:
        for st in sec.get("steps") or []:
            assert f"step:{st['key']}" in ids
        if sec.get("checkpoint"):
            assert f"checkpoint:{sec['checkpoint']['key']}" in ids
    assert len(ids) == len(set(ids))


# --- the budget, the key and the ceiling -------------------------------------------------------


def test_a_budget_of_0_turns_it_off_and_the_press_says_so(net, monkeypatch):
    claude = _on(monkeypatch, net, FakeClaude(), budget="0")
    r = _press(net, net.open()["version"])
    assert r.status_code == 200 and r.json() == {"reviewed": False, "words": review.OFF}
    assert claude.calls == []


def test_with_no_key_the_press_says_so(net, monkeypatch):
    _on(monkeypatch, net)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    get_settings.cache_clear()
    r = _press(net, net.open()["version"])
    assert r.json() == {"reviewed": False, "words": review.NO_KEY}


def test_a_spent_budget_refuses_before_anything_is_sent(net, monkeypatch):
    claude = _on(monkeypatch, net, FakeClaude(), budget="0.50")
    now = datetime.now(timezone.utc)
    # Last month's review does not count; this month's do.
    run(net.w.people.add_history({"category": "Courses", "action": review.ACTION,
                                  "at": now - timedelta(days=40), "details": {"cost": 5.0}}))
    run(net.w.people.add_history({"category": "Courses", "action": review.ACTION,
                                  "at": now, "details": {"cost": 0.30}}))
    version = net.open()["version"]
    r = _press(net, version)
    assert r.json()["reviewed"] is True and len(claude.calls) == 1
    run(net.w.people.add_history({"category": "Courses", "action": review.ACTION,
                                  "at": now, "details": {"cost": 0.25}}))
    r = _press(net, version)
    assert r.json() == {"reviewed": False, "words": review.SPENT.format(budget=0.5)}
    assert len(claude.calls) == 1


def test_the_month_starts_on_the_first_in_utc():
    now = datetime(2026, 12, 19, 7, 0, tzinfo=timezone.utc)
    rows = [{"category": "Courses", "action": review.ACTION, "at": datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc),
             "details": {"cost": 1.25}},
            {"category": "Courses", "action": review.ACTION, "at": datetime(2026, 11, 30, 23, 59, tzinfo=timezone.utc),
             "details": {"cost": 9}},
            {"category": "Courses", "action": "Publish minor revision", "at": now, "details": {"cost": 9}},
            {"category": "Courses", "action": review.ACTION, "at": now.isoformat(), "details": {"cost": "0.5"}}]
    assert review.spent_this_month(rows, "Courses", now) == pytest.approx(1.75)


def test_a_course_too_long_for_the_ceiling_is_refused_before_it_is_sent(net, monkeypatch):
    claude = _on(monkeypatch, net, FakeClaude(), ceiling="0.01")
    r = _press(net, net.open()["version"])
    assert r.json() == {"reviewed": False, "words": review.TOO_LONG.format(ceiling=0.01)}
    assert claude.calls == []


def test_the_ceiling_bounds_the_output_it_asks_for():
    # About 30,000 characters reckoned at $4 a million input tokens is $0.04;
    # the rest of a $1 ceiling at $20 a million output tokens is 48,000 tokens,
    # held to the most one review asks for.
    assert review.output_room(30_000, "claude-opus-5-5", 1.0) == review.MAX_OUTPUT
    assert review.output_room(30_000, "claude-opus-5-5", 0.10) == 3_000
    assert review.output_room(30_000, "claude-opus-5-5", 0.05) == 0


# --- no password or secret in what is sent -----------------------------------------------------


def test_no_sign_in_password_or_secret_is_sent(net, monkeypatch):
    monkeypatch.setenv("TRAINING_SIGNINS", f"Mentor | trainee.mentor | {PASSWORD}")
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    claude = _on(monkeypatch, net, FakeClaude())
    claude.answer = {"summary": f"Do not print {PASSWORD}.", "notes": [{"place": "intro", "note": f"Remove {KEY}."}]}
    page = net.open()
    _, step = _first_step(page["model"])
    # A trainer types the password and the key into the course by mistake,
    # beside the token that stands for the sign-in.
    step["action"] = f"Sign in as {{{{signin:Mentor}}}}, password {PASSWORD}."
    page["model"]["intro"] += f" The key is {KEY}."
    saved = net.save(page["model"], page["version"]).json()
    r = _press(net, saved["version"])
    assert r.json()["reviewed"] is True
    sent = json.dumps(claude.calls[0])
    assert PASSWORD not in sent and KEY not in sent
    assert "[the Mentor sign-in]" in sent and "{{signin" not in sent
    # Nor does it come back to the page or the history.
    assert PASSWORD not in json.dumps(r.json()) and KEY not in json.dumps(r.json())
    assert PASSWORD not in json.dumps(run(net.w.people.list_history()), default=str)


# --- who may press, and which version ---------------------------------------------------------


def test_only_a_trainer_asks_for_a_review_and_only_of_the_latest_version(net, monkeypatch):
    claude = _on(monkeypatch, net, FakeClaude())
    page = net.open()
    r = _press(net, page["version"], client=net.ann)
    assert r.status_code == 403 and "Only a Trainer" in r.json()["detail"]
    page["model"]["intro"] += " Changed."
    saved = net.save(page["model"], page["version"]).json()
    r = _press(net, saved["version"] - 1)
    assert r.status_code == 409 and "saved this draft" in r.json()["detail"]
    assert claude.calls == []


def test_a_failed_call_says_so_and_is_no_review(net, monkeypatch):
    class Broken(FakeClaude):
        def _stream(self, **kwargs):
            raise RuntimeError("connection reset")

    claude = Broken()
    claude.beta = SimpleNamespace(messages=SimpleNamespace(stream=claude._stream))
    _on(monkeypatch, net, claude)
    r = _press(net, net.open()["version"])
    assert r.json()["reviewed"] is False and "could not be reached" in r.json()["words"]
    assert net.open()["review"] is None


# --- the approval screen ----------------------------------------------------------------------


def _ask_approval(net, page):
    r = net.mark.post(f"{API}/ambassador-demo/publish",
                      json={"version": page["version"], "kind": "significant", "change": "New screens."})
    assert r.status_code == 200 and r.json()["result"] == "waiting", r.text


def test_the_approval_screen_says_the_version_waiting_was_reviewed(net, monkeypatch):
    claude = _on(monkeypatch, net, FakeClaude())
    claude.answer = {"summary": "Fine.", "notes": [{"place": "intro", "note": "Shorter."}]}
    page = net.open()
    page["model"]["intro"] += " Updated."
    saved = net.save(page["model"], page["version"]).json()
    assert _press(net, saved["version"]).json()["reviewed"] is True
    _ask_approval(net, net.open())
    rq = net.open(net.ann)["request"]
    assert rq["reviewed"] is True and rq["review"]["version"] == saved["version"]
    assert rq["review"]["notes"][0]["note"] == "Shorter."


def test_the_approval_screen_says_no_when_the_draft_changed_after_the_review(net, monkeypatch):
    _on(monkeypatch, net, FakeClaude())
    page = net.open()
    page["model"]["intro"] += " Updated."
    saved = net.save(page["model"], page["version"]).json()
    assert _press(net, saved["version"]).json()["reviewed"] is True
    page = net.open()
    page["model"]["intro"] += " And again, after the review."
    net.save(page["model"], page["version"])
    _ask_approval(net, net.open())
    rq = net.open(net.ann)["request"]
    assert rq["reviewed"] is False and rq["review"] is None


def test_covers_is_the_waiting_version_or_the_text_it_was_stamped_from():
    assert review.covers(4, 5) and review.covers(5, 5)
    assert not review.covers(3, 5) and not review.covers(0, 1)


# --- the settings -------------------------------------------------------------------------------


def test_the_three_settings_default_off_and_are_on_the_settings_page():
    from core.config import Settings
    from core.settings_areas import AREAS  # noqa: F401 — placed, or test_settings_areas fails
    from core.settings_registry import BY_KEY

    s = Settings()
    assert s.course_review_monthly_budget == 0 and s.course_review_cost_ceiling == 1.0
    assert s.course_review_model == "claude-opus-5-5"
    for key in ("course_review_monthly_budget", "course_review_cost_ceiling", "course_review_model"):
        assert key in BY_KEY
    from pathlib import Path

    fixture = (Path(__file__).parent / "fixtures" / "setup_payload_before_integrations.json").read_text()
    assert '"key": "course_review_monthly_budget"' in fixture
