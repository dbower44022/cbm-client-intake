"""Client Administration's assign and confirm pop-ups keep UI-18 (#147): no
click outside closes one, and Cancel is the rightmost button."""

from __future__ import annotations

import pytest

from tests.test_busy_press_browser import (  # noqa: F401 (fixtures)
    ROOT, _open, admin, browser, close, pytestmark)

BUTTONS = "id => [...document.querySelectorAll('#' + id + ' .modal-actions button')].map(b => [b.textContent, b.getBoundingClientRect().left])"


def _stays_and_ends_with_cancel(page, pop_up):
    page.wait_for_selector(f"#{pop_up}", state="visible")
    buttons = page.evaluate(BUTTONS, pop_up)
    assert len(buttons) == 2 and buttons[-1][0] == "Cancel" and buttons[1][1] > buttons[0][1]
    page.mouse.click(5, 890)                            # outside the box
    assert page.is_visible(f"#{pop_up}")


@pytest.mark.parametrize("width", [1440, 400])
def test_the_assign_and_confirm_pop_ups(admin, browser, width):  # noqa: F811
    page = _open(browser, admin, "/assignments/", width)
    page.locator("#engBody tr").first.click(button="right")
    page.get_by_role("menuitem", name="ssign mentor…").click()
    _stays_and_ends_with_cancel(page, "mentorPickModal")
    page.locator("#mentorPickModal button", has_text="Cancel").click()
    assert not page.locator("#mentorPickModal").count()
    # A row with a mentor offers Repair, which asks first.
    for row in page.locator("#engBody tr").all():
        row.click(button="right")
        repair = page.get_by_role("menuitem", name="Repair assignment…")
        if repair.count():
            break
    repair.click()
    _stays_and_ends_with_cancel(page, "confirmModal")
    page.keyboard.press("Escape")
    assert not page.locator("#confirmModal").count()
    close(page)


def test_every_pop_up_is_written_that_way():
    source = (ROOT / "assignments/frontend/app.js").read_text()
    assert "e.target === overlay" not in source
    assert "appendChild(cancel); actions.appendChild(ok)" not in source
