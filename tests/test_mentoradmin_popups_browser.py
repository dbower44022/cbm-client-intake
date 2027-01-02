"""Mentor Administration's pop-ups keep UI-18 (#147, point 8): no click outside
closes one, Cancel is the rightmost button, and a question asked from the Edit
pop-up is in that pop-up's foot, never in a second one over it."""

from __future__ import annotations

from tests.test_busy_press_browser import (  # noqa: F401 (fixtures)
    ROOT, WIDTHS, _edit, _shot, admin, browser, close, pytestmark)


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
