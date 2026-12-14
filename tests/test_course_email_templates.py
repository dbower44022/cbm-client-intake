"""The *Writing email templates* course stays inside the application
(prds/email-template-editor-plan.md phase 3; Doug's rule 12-08-26: users
never sign in to the CRM). A step that sends the trainee to the CRM fails here."""

import re

from courses import catalog

FOLDER = catalog.TRAINING_DIR / "email-templates"

# What a CRM step looks like in a course: the CRM address token, a CRM screen
# path (EspoCRM's addresses are /#Entity), or the CRM's own buttons.
CRM_MARKS = (
    "training_crm_url",
    re.compile(r"/#[A-Z][A-Za-z]+"),
    "Create Email Template",
    "Log in",
)


def _texts():
    for path in sorted(FOLDER.iterdir()):
        if path.is_file():
            yield path, path.read_text(encoding="utf-8")


def test_no_crm_sign_in_or_crm_screen_anywhere_in_the_course():
    for path, text in _texts():
        for mark in CRM_MARKS:
            if isinstance(mark, str):
                assert mark not in text, f"{path.name} sends the trainee to the CRM: {mark!r}"
            else:
                found = mark.search(text)
                assert not found, f"{path.name} names a CRM screen: {found.group(0)!r}"


def test_the_course_is_released_behind_event_administration_and_submission_admin():
    course = catalog.load_course(FOLDER)
    # Where the course is offered is Doug's decision (phase 3 prompt; Submission Admin
    # added at stop 1 of the grid plan, 12-09-26).
    assert not course.draft and course.major >= 1
    # Changing where the course is offered is Doug's decision (phase 3 prompt).
    assert course.applications == ("events", "ops")
    # The returning reminder's words for the current revision exist.
    assert course.changes.get(course.revision)


def test_the_guides_it_lists_exist_and_none_sends_staff_to_the_crm_for_templates():
    course = catalog.load_course(FOLDER)
    root = catalog.TRAINING_DIR.parent
    for guide in course.guides:
        assert (root / guide).is_file(), guide
        text = (root / guide).read_text(encoding="utf-8")
        assert "training_crm_url" not in text
        assert "/#EmailTemplate" not in text, f"{guide} points staff at the CRM's template screen"


def test_the_course_names_every_event_template_the_code_sends():
    """Seen 12-13-26 (#110): the course said eight event templates after
    EventCancelled made nine, and its own step told the trainee to stop."""
    from events.email_templates import NAMES

    text = (FOLDER / "email-templates.md").read_text(encoding="utf-8")
    for name in NAMES:
        assert name in text, f"the course never names {name}"
    words = {8: "eight", 9: "nine", 10: "ten"}
    # The grid's count, as the shared toolbar words it (UI-31).
    assert f"*Filtered by: Template set · {len(NAMES)} of*" in text
    assert f"the {words[len(NAMES)]} event emails" in text
    for n, word in words.items():
        if n != len(NAMES):
            assert f"{word} event" not in text and f"{word} templates" not in text


def test_section_5_never_tells_the_trainee_to_open_any_submission_and_warns_about_send():
    text = (FOLDER / "email-templates.md").read_text(encoding="utf-8")
    assert "Click any submission" not in text
    assert "never click Send" in text
