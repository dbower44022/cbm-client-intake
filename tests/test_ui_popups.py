"""The shared pop-up, phase 2 (UI_POPUPS; prds/ui-standards-build-plan.md).

With the switch off every page is served as before. With it on, every page
loads /shared/dialog.css and /shared/dialog.js and carries the body class
`cbm-ui-popups`. The component keeps UI-18's rules, and no page uses the
browser's own dialogs except as a fallback while the switch is off.
"""

from __future__ import annotations

import re
from pathlib import Path

from core import branding
from core.config import Settings

from tests.test_shared_branding import _public_app

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "frontend" / "shared" / "dialog.js").read_text()
CSS = (ROOT / "frontend" / "shared" / "dialog.css").read_text()

PAGE = ('<html><head><script src="/shared/textsize.js"></script><link rel="stylesheet" href="/shared/tokens.css" /></head>'
        '<body class="x"><p>{{org}}</p></body></html>')


def test_off_nothing_is_injected():
    out = branding.render_page(PAGE, Settings())
    assert "dialog.js" not in out and "cbm-ui-popups" not in out


def test_on_the_component_is_loaded_and_the_body_marked():
    out = branding.render_page(PAGE, Settings(ui_popups=True))
    head = out[: out.index("</head>")]
    assert '<link rel="stylesheet" href="/shared/dialog.css" />' in head
    assert '<script src="/shared/dialog.js"></script>' in head
    assert '<body class="x cbm-ui-popups">' in out


def test_look_and_popups_together_keep_both_classes():
    out = branding.render_page(PAGE, Settings(ui_look=True, ui_popups=True))
    assert re.search(r'<body class="x (cbm-ui-look cbm-ui-popups|cbm-ui-popups cbm-ui-look)">', out)


def test_the_switch_changes_the_brand_key():
    assert branding.brand_key(Settings()) != branding.brand_key(Settings(ui_popups=True))


def test_a_served_page_carries_the_component_only_with_the_switch(monkeypatch):
    assert "dialog.js" not in _public_app(monkeypatch).get("/volunteer/").text
    # A public form takes no UI switch (UI-STANDARDS.md 0.26, Public pages).
    on = _public_app(monkeypatch, UI_POPUPS="true").get("/volunteer/").text
    assert "dialog.js" not in on and "cbm-ui-popups" not in on


# --- The component keeps UI-18 -------------------------------------------------

def test_no_corner_x():
    assert "×" not in JS and "&times;" not in JS and "✕" not in JS


def test_escape_runs_cancel_and_an_outside_click_never_closes():
    cancel = JS[JS.index('dlg.addEventListener("cancel"'):]
    cancel = cancel[:cancel.index("});")]
    assert "ev.preventDefault();" in cancel and "tryClose();" in cancel
    # Escape that closes a list inside the pop-up closes only that list.
    assert "innerEscapeAt" in cancel
    # The shared pop-up has no click handler on its backdrop; the only
    # mention of a backdrop is the guard that stops an application's own
    # pop-up closing on one (v0.435.1).
    body = JS[JS.index("function open(opts)"):JS.index("function message(opts)")]
    assert "backdrop" not in body
    assert "/backdrop/i.test" in JS and "ev.stopPropagation(); ev.preventDefault();" in JS


def test_cancel_or_close_is_the_last_button_and_grey():
    draw = JS[JS.index("function drawButtons"):JS.index("function run(")]
    assert draw.rindex('"close"') > draw.rindex("forEach")
    assert ".cbm-dlg__btn--close { background: var(--cbm-c-blue-100-e5e7eb, #e5e7eb)" in CSS


def test_head_and_foot_stay_while_the_body_scrolls():
    assert re.search(r"\.cbm-dlg__head \{[^}]*flex: none", CSS)
    assert re.search(r"\.cbm-dlg__foot \{[^}]*flex: none", CSS)
    assert re.search(r"\.cbm-dlg__body \{[^}]*overflow: auto", CSS)


def test_large_pop_ups_fill_about_ninety_percent():
    block = CSS[CSS.index(".cbm-dlg--large {"):]
    block = block[: block.index("}")]
    assert "width: 90%" in block and "calc(90 * var(--cbm-vh, 1vh))" in block


def test_text_is_never_parsed_as_html():
    assert "innerHTML" not in JS


def test_no_bare_window_units():
    assert not re.search(r"\d\s*v[hw]\b", re.sub(r"var\(--cbm-v[hw], 1v[hw]\)", "", CSS))


# --- No browser dialogs ---------------------------------------------------------

def test_no_page_uses_the_browser_dialogs():
    offenders = []
    for path in ROOT.rglob("*.js"):
        rel = path.relative_to(ROOT).as_posix()
        if "vendor/" in rel or rel.startswith(("tests/", ".venv/", "node_modules/")):
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            code = line.split("//")[0] if "ui-10-fallback" not in line else ""
            if re.search(r"(^|[^.\w])(window\.)?(alert|confirm|prompt)\(", code):
                offenders.append(f"{rel}:{n}")
    assert not offenders, offenders
