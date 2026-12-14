"""Every served page ends with the standard footer.

The standard (CLAUDE.md § Environment indicator): a footer naming the year, the
organisation, and the version with the environment — ``v0.395.0 (Production)``
— filled in by ``/shared/footer.js`` from ``/healthz``. System Settings and two
User Administration pages loaded ``footer.js`` but had no footer for it to fill,
so they showed nothing. This test fails on a page that repeats that.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Pages that are not a screen a person works on, so carry no footer.
EXEMPT = {
    # Redirect stubs to Marketing Management's tabs.
    "campaigns/frontend/calls.html",
    "campaigns/frontend/lists.html",
    # Event Administration's previews of the public event page.
    "events/frontend/preview.html",
    "events/frontend/preview-event.html",
    # Framed inside a chapter's own website, which has its own footer.
    "scripts/chapter_form/page_template.html",
}

# Folders that hold no served application page.
SKIP_PREFIXES = ("prompts/", "prds/", "wp-plugin/", "training/", "tests/", "frontend/shared/vendor/")


def _pages() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z", "*.html"], cwd=ROOT, capture_output=True, check=True
    ).stdout.decode()
    return sorted(
        p for p in out.split("\0")
        if p and "/" in p and not p.startswith(SKIP_PREFIXES) and p not in EXEMPT
    )


def test_every_page_has_the_standard_footer():
    missing = []
    for rel in _pages():
        html = (ROOT / rel).read_text(encoding="utf-8")
        if "<html" not in html:
            continue  # a fragment, not a page
        if "data-cbm-version" not in html or "/shared/footer.js" not in html:
            missing.append(rel)
    assert not missing, (
        "These pages lack the standard footer (a <footer> holding "
        "data-cbm-year and data-cbm-version, plus /shared/footer.js), "
        f"or belong in EXEMPT: {missing}"
    )


def test_exempt_pages_still_exist():
    gone = [p for p in EXEMPT if not (ROOT / p).exists()]
    assert not gone, f"Remove these from EXEMPT: {gone}"


def test_the_footer_separator_is_written_once_by_the_shared_script():
    """The footer read "All rights reserved.v0.468.0" on every page whose own
    stylesheet lacked a ``::before`` separator (seen 12-13-26 on Central
    services). ``footer.js`` writes the separator; a stylesheet adding its own
    would show it twice."""
    js = (ROOT / "frontend/shared/footer.js").read_text(encoding="utf-8")
    assert '" \u00b7 v" + d.version' in js
    out = subprocess.run(
        ["git", "ls-files", "-z", "*.css"], cwd=ROOT, capture_output=True, check=True
    ).stdout.decode()
    doubled = []
    for p in out.split("\0"):
        if not p or p.startswith(SKIP_PREFIXES):
            continue
        for line in (ROOT / p).read_text(encoding="utf-8").splitlines():
            if "cbm-footer__version" in line and "::before" in line:
                doubled.append(p)
    assert not doubled, f"These stylesheets add a second footer separator: {doubled}"
