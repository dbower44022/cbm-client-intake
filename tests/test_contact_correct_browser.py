"""Save correction on a contact's email (#147, point 4): its window closes, the
contact's Edit window opens again only after the record is read again, and that
takes seconds on a real CRM. In between the table said nothing and showed the
old address; a read that failed was never told. In a browser, over the local
copy of a contact's form."""

from __future__ import annotations

import pytest

from tests.browser_pages import close, local_only
from tests.test_window_messages import _browser_installed, _serve_until_ready, browser  # noqa: F401

pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
TABLE = '[data-dkey="clientContacts"]'


@pytest.fixture(scope="module")
def base():
    yield from _serve_until_ready("contact_details_form_preview.py", "/preview/actionlog")


def _correct(page, base, address):  # noqa: F811
    local_only(page, base)
    page.goto(base + "/mentorsessions/record/E1?tab=details&as=member")
    page.locator(f"{TABLE} button", has_text="Edit").first.click()
    menu = page.locator(".cbm-cd__list button", has_text="Other Actions").first
    menu.scroll_into_view_if_needed()
    page.wait_for_timeout(400)          # a scroll closes the menu
    menu.click()
    page.get_by_text("Correct", exact=True).locator("visible=true").last.click()
    page.locator("dialog input:visible").first.fill(address)


@pytest.mark.parametrize("width", [1440, 400])
def test_the_table_shows_it_is_working_until_the_new_address_is_there(base, browser, width):  # noqa: F811
    page = browser.new_page(viewport={"width": width, "height": 900})
    _correct(page, base, f"rosa.slow{width}@example.com")
    held: list = []
    page.route("**/details/E1", held.append)
    page.get_by_role("button", name="Save correction").click()
    page.wait_for_selector(f"{TABLE}.cbm-loading", state="attached")
    assert page.locator("dialog").count() == 0 and held
    held[0].fulfill(response=held[0].fetch())
    page.wait_for_selector("dialog", state="visible")           # the Edit window is back
    assert f"rosa.slow{width}@example.com" in page.inner_text(TABLE)
    assert page.locator(".cbm-loading").count() == 0
    close(page)


def test_a_page_that_could_not_be_read_again_says_the_change_is_saved(base, browser):  # noqa: F811
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    _correct(page, base, "rosa.fail@example.com")
    page.route("**/details/E1", lambda r: r.fulfill(status=503, json={"detail": "No answer."}))
    page.get_by_role("button", name="Save correction").click()
    page.get_by_text("Your change is saved.").wait_for()
    assert page.locator("dialog").count() == 1                  # one pop-up at a time (UI-18)
    page.locator("dialog button", has_text="Close").click()
    page.get_by_text("Edit contact: Rosa Rivera").wait_for()
    close(page)
