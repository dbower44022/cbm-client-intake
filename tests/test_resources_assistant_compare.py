"""The comparison of the three models (#158, task 10), without asking any."""

from __future__ import annotations

import io
from types import SimpleNamespace

from core.config import Settings
from scripts import resources_assistant_compare as compare
from tests.test_resources_assistant import Claude, need, shelf

KEY = "sk-ant-not-a-key"


async def go(client=None, **kw):
    out = io.StringIO()
    code = await compare.run(Settings(_env_file=None, anthropic_api_key=kw.pop("key", KEY)), out=out, client=client, **kw)
    assert KEY not in out.getvalue()
    return code, out.getvalue()


async def test_the_dry_run_says_the_cost_and_sends_nothing(monkeypatch):
    def never(*a, **kw):
        raise AssertionError("asked")
    monkeypatch.setattr("anthropic.AsyncAnthropic", never)
    monkeypatch.setattr(compare.assistant, "choose", never)
    code, text = await go(apply=False)
    assert code == 0 and "nothing was sent" in text and "Estimated cost of the whole run: $" in text
    assert all(m in text for m in compare.MODELS) and "60 paid calls" in text and "API key: set" in text


def test_the_samples_are_twenty_and_name_resources_the_person_may_see():
    assert len(compare.QUESTIONS) == 20 and compare.MODELS == ("claude-sonnet-5-6", "claude-opus-5-6", "claude-haiku-5-5")
    for q in compare.QUESTIONS:
        assert set(q.wanted) <= {r["title"] for r in compare.shelf(q.kind)}, q.text
    assert "Ethics for mentors" not in {r["title"] for r in compare.shelf("client")}


async def test_the_paid_run_says_the_estimate_first_and_shows_the_answers_side_by_side():
    c = Claude()

    def perfect(rows):
        wanted = next(q.wanted for q in compare.QUESTIONS if q.text == need(c.calls[-1]))
        return [{"number": r["number"], "reason": "It fits."} for r in rows if r["title"] in wanted]
    c.picks = perfect
    compare_at_once, compare.AT_ONCE = compare.AT_ONCE, 1
    try:
        code, text = await go(c, apply=True)
    finally:
        compare.AT_ONCE = compare_at_once
    assert code == 0 and len(c.calls) == 60
    assert text.index("Estimated cost") < text.index("Should find")
    assert text.count("20 of 20") == 3 and "$0.0300" in text
    for asked in c.calls:
        q = next(q for q in compare.QUESTIONS if q.text == need(asked))
        assert len(shelf(asked)) == len(compare.shelf(q.kind))


async def test_it_stops_before_the_cost_can_pass_the_most():
    c = Claude()
    c.usage = SimpleNamespace(input_tokens=50_000, output_tokens=6_000)
    code, text = await go(c, apply=True, most=0.50)
    assert code == 2 and "STOPPED" in text and 0 < len(c.calls) < 60


async def test_a_model_without_a_price_or_a_missing_key_is_said():
    assert (await go(apply=True, models=("claude-new",)))[0] == 2
    code, text = await go(apply=True, key="")
    assert code == 2 and "no Anthropic API key" in text


async def test_a_question_without_an_answer_is_shown_as_such():
    c = Claude()
    c.stop = "refusal"
    code, text = await go(c, apply=True)
    assert code == 1 and "no answer" in text
