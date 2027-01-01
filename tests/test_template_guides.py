"""The guides of email template review and shared templates
(prds/179-review-email-templates-plan.md, task 6). The help assistant answers
from its guides, so it may read these only where the feature is switched on,
and the guides everyone reads say nothing of it."""

from __future__ import annotations

from pathlib import Path

import pytest

from core.config import Settings
from courses import render
from helpdesk import agent

ROOT = Path(__file__).resolve().parent.parent
REVIEW, SHARED = "email-template-review.md", "shared-email-templates.md"


@pytest.mark.parametrize("on, here", [
    ({}, set()),
    ({"template_review": True}, set()),                  # the page itself is off
    ({"email_template_editor": True}, set()),
    ({"email_template_editor": True, "template_review": True}, {REVIEW}),
    ({"email_template_editor": True, "templates_from_central": True}, {SHARED}),
])
async def test_the_assistant_reads_them_only_where_they_are_true(on, here):
    settings = Settings(_env_file=None, **{"email_template_editor": False, **on})
    got = await agent.guides_here(settings)
    assert got & {REVIEW, SHARED} == here
    assert set(agent.guides_for("/shared/template-editor.html", got)) == {"email-management.md", *here}


def test_the_guides_everyone_reads_do_not_describe_it():
    for name in agent.EVERYWHERE:
        text = (ROOT / name).read_text(encoding="utf-8")
        for words in ("Send for review", "Take back from review", "local version", "shared template"):
            assert words.lower() not in text.lower(), f"{name} says {words!r}"
    course = (ROOT / "training/email-templates/email-templates.md").read_text(encoding="utf-8")
    assert "Save draft" not in course and "[[orgAbbr]]" in course


def test_every_button_the_guides_name_is_on_the_page():
    page = (ROOT / "frontend/shared/template-editor.html").read_text() + (ROOT / "frontend/shared/template-editor.js").read_text()
    for words in ("Send for review", "Take back from review", "Return with comments", "Show the wording in use", "Discard the draft",
                  "Make a local version", "Compare with the shared wording", "Keep ours", "Use the shared one", "Retire", "Save draft"):
        assert words in page, words
        assert any(f"**{words}" in (ROOT / g).read_text() or f"*{words}*" in (ROOT / g).read_text()
                   for g in (REVIEW, SHARED, "shared-templates-marketing-guide.md")), words


def test_the_next_revision_of_the_course_can_be_read():
    """It waits under ``prds/`` until the review is on at the training system,
    and is then entered in the course editor."""
    text = (ROOT / "prds/179-writing-email-templates-3.0.md").read_text(encoding="utf-8")
    doc = render.parse(text)
    assert doc["revision"].endswith("Revision 3.0")
    steps = [str(s) for sec in doc["sections"] for s in sec["steps"]]
    assert len([sec for sec in doc["sections"] if sec["steps"]]) == 7 and len(steps) == len(set(steps)) > 40
    assert all("**" + part in text for part in ("Checkpoint:", "You should see:"))
