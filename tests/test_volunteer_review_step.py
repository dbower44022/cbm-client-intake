"""The volunteer form's Review & Submit follows the two answers given on that
step, and shows the felony answer (#180). The real form, in headless Chromium,
fed by the application itself; skipped when Playwright's browser is not installed."""

from __future__ import annotations

from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from forms import volunteer
from tests.test_figures_panel_heads import _browser_installed

pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
SITE = "http://forms.local"


@pytest.fixture(params=[1440, 400])
def page(request):
    from playwright.sync_api import sync_playwright
    web = TestClient(create_app([volunteer.SPEC]))

    def serve(route):
        got = web.request(route.request.method, urlsplit(route.request.url).path)
        route.fulfill(status=got.status_code, body=got.content, content_type=got.headers.get("content-type", ""))

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": request.param, "height": 900})
        pg.route("**/*", serve)
        pg.goto(SITE + "/volunteer/")
        yield pg
        pg.unroute_all(behavior="ignoreErrors")
        b.close()


def _review(page) -> dict[str, str]:
    return page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#review dt')]
        .map(t => [t.textContent, t.nextElementSibling.textContent]))""")


def test_the_summary_follows_the_answers_given_under_it(page):
    for box, text in (("first_name", "Vera"), ("last_name", "Volunteer"), ("email", "vera@example.com"),
                      ("confirm_email", "vera@example.com"), ("phone", "2165550123"), ("zip_code", "44113")):
        page.fill("#" + box, text)
    for _ in range(3):   # each step's required answers, whatever they are
        for box in page.locator(".step:visible select[required]").all():
            box.select_option(index=1)
        for box in page.locator(".step:visible textarea[required]").all():
            box.fill("To help.")
        if page.is_visible("#areas_of_expertise"):
            page.locator("#areas_of_expertise input").first.check()
        page.click("#nextBtn")
    page.wait_for_selector("#review dl")
    seen = _review(page)
    assert seen["Name"] == "Vera Volunteer" and seen["How heard"] == seen["Felony conviction"] == "—"
    page.select_option("#how_did_you_hear", index=1)
    page.select_option("#felony_conviction", "No")
    heard = page.input_value("#how_did_you_hear")
    assert heard and _review(page) == {**seen, "How heard": heard, "Felony conviction": "No"}
    page.select_option("#felony_conviction", "Yes")
    assert _review(page)["Felony conviction"] == "Yes"
