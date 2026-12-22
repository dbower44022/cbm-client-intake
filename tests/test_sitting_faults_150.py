"""The page faults of open item 150, seen in the tester sitting of 12-22-26."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


@pytest.mark.parametrize("path", [
    "mentoradmin/frontend/app.js", "mentoradmin/frontend/index.html", "events/frontend/app.js"])
def test_the_page_names_no_cleveland_address(path):
    assert not re.search(r"cbmentors\.org|clevelandbusinessmentors", _read(path))


def test_the_campaign_pages_list_has_a_visible_label():
    assert '<label for="audList">List</label>' in _read("campaigns/frontend/index.html")


@pytest.mark.parametrize("function", ["performAssign", "performReassign"])
def test_available_mentors_is_read_again_after_an_assignment(function):
    js = _read("assignments/frontend/app.js")
    assert "function forgetReviewMentors() { reviewMentors = []; }" in js
    body = js[js.index(f"async function {function}("):]
    body = body[:body.index("\n  }\n")]
    saved, forgot = body.index("await api("), body.index("forgetReviewMentors();")
    assert saved < forgot < body.index("await reloadEngagements();"), "only once the save went through"
