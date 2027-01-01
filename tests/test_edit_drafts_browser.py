"""The shared Edit pop-up keeps a draft until the server has it (UI-28): one
that is refused or gets no answer goes again. Used by every Edit pop-up, so it
is checked with the terms page (#177) on and off."""

from __future__ import annotations

import json
import urllib.request

import pytest

from tests.test_terms_browser import chrome, copy, sign_in, tab  # noqa: F401 — fixtures

HALF_MINUTE = 30_500


@pytest.fixture(params=["terms on", "terms off"])
def form(request, tab, copy):  # noqa: F811
    """An open Edit pop-up on a staff page; ``sent`` is every draft request,
    ``answers`` what the server says next (200 once it is empty)."""
    if request.param == "terms off":
        urllib.request.urlopen(copy + "/preview/switch").read()
    tab.sent, tab.answers = [], []

    def serve(route):
        r = route.request
        if r.method != "GET":
            tab.sent.append((r.method, json.loads(r.post_data)["fields"]["name"] if r.post_data else None))
        answer = tab.answers.pop(0) if tab.answers and r.method == "PUT" else 200
        if answer is None:
            route.abort()
        else:
            route.fulfill(status=answer, content_type="application/json", body="{}")
    tab.route("**/api/portal/drafts/**", serve)
    tab.clock.install()
    sign_in(tab, "ines.accepted")
    tab.goto("/mentoradmin/")
    tab.add_script_tag(url="/shared/dialog.js")
    tab.add_script_tag(url="/shared/editform.js")
    tab.evaluate("""() => { window.dlg = CBMEdit.open({ title: 'Edit', values: { name: 'Before' },
        groups: [{ title: '', fields: [{ name: 'name', label: 'Name', type: 'varchar' }] }],
        save: () => Promise.resolve(), draft: { kind: 'companies', id: 'x1', name: 'X' } }); }""")
    return tab


def _type(page, text):
    page.fill("dialog .cbm-edit__input", text)


def _turn(page):
    page.clock.run_for(HALF_MINUTE)
    page.wait_for_timeout(150)


@pytest.mark.parametrize("refusal", [409, 401, 503, None])
def test_a_draft_that_was_not_kept_goes_again(form, refusal):
    form.answers[:] = [refusal]
    _type(form, "Typed")
    _turn(form)
    _turn(form)
    assert form.sent == [("PUT", "Typed")] * 2
    _turn(form)                                  # kept now: not sent a third time
    assert len(form.sent) == 2


def test_a_kept_draft_is_sent_once_and_each_change_once(form):
    for text in ("One", "Two"):
        _type(form, text)
        _turn(form)
        _turn(form)
    assert form.sent == [("PUT", "One"), ("PUT", "Two")]


def test_nothing_left_to_keep_takes_the_draft_away(form):
    form.answers[:] = [503]                      # no answer that it was kept: it may have been
    _type(form, "Typed")
    _turn(form)
    _type(form, "Before")
    _turn(form)
    _turn(form)
    assert form.sent == [("PUT", "Typed"), ("DELETE", None)]
    _type(form, "Typed")                         # and the same words again are kept again
    _turn(form)
    assert form.sent[-1] == ("PUT", "Typed")


def test_a_page_with_nothing_typed_sends_nothing(form):
    _turn(form)
    assert form.sent == []
