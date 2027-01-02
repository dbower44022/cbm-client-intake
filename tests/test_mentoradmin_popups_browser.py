"""Mentor Administration's pop-ups keep UI-18 (#147, point 8): no click outside
closes one, Cancel is the rightmost button, and a question asked from the Edit
pop-up is in that pop-up's foot, never in a second one over it."""

from __future__ import annotations

from tests.test_busy_press_browser import (  # noqa: F401 (fixtures)
    ROOT, WIDTHS, _edit, _open, _shot, admin, browser, close, pytestmark)


@WIDTHS
def test_the_edit_pop_up_asks_in_its_own_foot(admin, browser, width):  # noqa: F811
    page = _edit(browser, admin, width)
    right = "() => [...document.querySelectorAll('.ma__editfoot button')].filter(b => b.offsetParent).map(b => b.textContent)"
    assert page.evaluate(right)[-1] == "Cancel"
    page.click(".ma__editfoot >> text=Cancel")
    assert page.locator("#confirmModal").count() == 0
    assert page.evaluate(right) == ["Discard changes", "Keep editing"]
    assert "You have unsaved changes" in page.inner_text(".ma__editask")
    _shot(page, "discard")
    page.keyboard.press("Escape")                       # the way back, as Keep editing
    assert page.is_visible("#saveBtn") and page.input_value("#f_firstName") == "Patricia"
    page.click(".ma__editfoot >> text=Cancel")
    page.get_by_role("button", name="Keep editing").click()
    assert page.is_visible("#saveBtn") and not page.locator(".ma__editask").count()
    page.click(".ma__editfoot >> text=Cancel")
    page.get_by_role("button", name="Discard changes").click()
    page.wait_for_selector(".ma__editpop", state="hidden")
    close(page)


def test_a_click_outside_closes_no_pop_up(admin, browser):  # noqa: F811
    source = (ROOT / "mentoradmin/frontend/app.js").read_text()
    assert "e.target === overlay" not in source
    page = _edit(browser, admin, 1440)
    page.mouse.click(5, 890)
    assert page.is_visible(".ma__editpop")
    close(page)


def test_a_failed_archive_says_why_and_the_reload_does_not_clear_it(admin, browser):  # noqa: F811
    page = _open(browser, admin, "/mentoradmin/?mentor=m1")
    page.route("**/documents/*/archive", lambda r: r.fulfill(
        status=502, json={"detail": "Google Drive did not answer. Nothing was moved."}))
    page.locator("button", has_text="Documents").first.click()
    row = page.locator("#mdocBody button", has_text="Archive").first
    row.click()
    with page.expect_response(lambda r: r.url.endswith("/documents/refresh")):
        page.get_by_role("button", name="Really archive?").click()
    said = page.get_by_text("Google Drive did not answer. Nothing was moved.").first
    said.wait_for()
    page.wait_for_timeout(300)
    assert said.is_visible()
    page.locator("#mdocBody button", has_text="Archive").first.wait_for()
    close(page)
