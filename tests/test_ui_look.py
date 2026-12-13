"""The UI standards' look, phase 1 (UI_LOOK; prds/ui-standards-build-plan.md).

With the switch off every page is served exactly as before. With it on, every
page links /shared/look.css at the end of its head and carries the body class
`cbm-ui-look`, and every rule in look.css is scoped under that class.
"""

from __future__ import annotations

import re
from pathlib import Path

from core import branding
from core.config import Settings

from tests.test_shared_branding import _public_app

ROOT = Path(__file__).resolve().parents[1]
LOOK = ROOT / "frontend" / "shared" / "look.css"

PAGE = """<!DOCTYPE html>
<html><head><script src="/shared/textsize.js"></script><link rel="stylesheet" href="/shared/tokens.css" /></head>
<body class="sx">
<p>{{org}}</p>
</body></html>"""


def test_off_the_page_is_unchanged_but_for_the_tokens():
    out = branding.render_page(PAGE, Settings())
    assert "look.css" not in out
    assert "cbm-ui-look" not in out


def test_on_the_stylesheet_is_linked_last_in_the_head():
    out = branding.render_page(PAGE, Settings(ui_look=True))
    head = out[: out.index("</head>")]
    # The stylesheet is the last one in the head; look.js follows it (B1b).
    assert head.rstrip().endswith('<link rel="stylesheet" href="/shared/look.css" />\n  <script src="/shared/look.js"></script>')
    assert head.index("/shared/tokens.css") < head.index("/shared/look.css")


def test_on_the_body_class_joins_the_page_own():
    out = branding.render_page(PAGE, Settings(ui_look=True))
    assert '<body class="sx cbm-ui-look">' in out


def test_on_a_body_without_a_class_gains_one():
    page = "<html><head><script src='/shared/textsize.js'></script></head><body data-x=\"1\"><p>x</p></body></html>"
    out = branding.render_page(page, Settings(ui_look=True))
    assert '<body data-x="1" class="cbm-ui-look">' in out


def test_a_tag_named_in_a_comment_is_never_the_one_changed():
    """The home page's head carries a comment naming <body class="...">
    above the real tag; v0.426.0 changed the comment and left the body bare."""
    page = ('<html><head><script src="/shared/textsize.js"></script><!-- marks <body class="home2-on"> and </head> here -->'
            '<link rel="stylesheet" href="/shared/panel.css" /></head>'
            '<body><p>x</p></body></html>')
    out = branding.render_page(page, Settings(ui_look=True))
    assert '<!-- marks <body class="home2-on"> and </head> here -->' in out
    assert '<body class="cbm-ui-look">' in out
    assert out.index("/shared/panel.css") < out.index("/shared/look.css")


def test_every_served_page_gets_the_class_on_its_real_body():
    import re
    for path in ROOT.glob("*/frontend/**/*.html"):
        html = path.read_text(encoding="utf-8")
        if "</head>" not in html or "<body" not in html:
            continue
        out = branding.render_page(html, Settings(ui_look=True))
        if not branding.is_staff_page(html):
            assert "cbm-ui-look" not in out, path   # public pages take no switch (ruling 41)
            continue
        stripped = re.sub(r"<!--.*?-->", "", out, flags=re.S)
        body = re.search(r"<body\b[^>]*>", stripped)
        assert body and "cbm-ui-look" in body.group(0), path


def test_a_fragment_with_no_head_is_left_alone():
    frag = "<p>{{org}}</p>"
    assert "look.css" not in branding.render_page(frag, Settings(ui_look=True))


def test_the_switch_changes_the_brand_key_so_cached_pages_are_redrawn():
    assert branding.brand_key(Settings()) != branding.brand_key(Settings(ui_look=True))


def test_a_served_page_carries_the_look_only_with_the_switch(monkeypatch):
    off = _public_app(monkeypatch).get("/volunteer/").text
    assert "look.css" not in off
    # A public form takes no UI switch (UI-STANDARDS.md 0.26, Public pages).
    on = _public_app(monkeypatch, UI_LOOK="true").get("/volunteer/").text
    assert "look.css" not in on and "cbm-ui-look" not in on


def test_every_rule_in_look_css_is_scoped_to_the_switch():
    css = re.sub(r"/\*.*?\*/", "", LOOK.read_text(), flags=re.S)
    selectors = re.findall(r"([^{}]+)\{", css)
    assert selectors
    for group in selectors:
        # Split on the commas between selectors, not those inside :is( … ).
        depth, parts, cur = 0, [], ""
        for ch in group:
            depth += ch == "("
            depth -= ch == ")"
            if ch == "," and depth == 0:
                parts.append(cur); cur = ""
            else:
                cur += ch
        parts.append(cur)
        for sel in parts:
            assert sel.strip().startswith("body.cbm-ui-look"), sel.strip()


def test_the_band_is_the_colour_doug_chose():
    assert "#D6E1EE" in LOOK.read_text()


def test_every_button_is_one_size():
    # UI-20 (round B1b, 12-12-26): one size, 36 pixels, from the token.
    tokens = (ROOT / "frontend" / "shared" / "tokens.css").read_text()
    assert "--cbm-button-height: 36px;" in tokens and "--cbm-button-font: 14px;" in tokens
    look = LOOK.read_text()
    assert "min-height: var(--cbm-button-height);" in look
    assert not re.findall(r"min-height:\s*(\d+)px", look)


def test_the_reminder_button_reads_dismiss_with_the_look():
    js = (ROOT / "frontend" / "shared" / "training.js").read_text()
    assert 'look ? "Dismiss"' in js
    assert 'classList.contains("cbm-ui-look")' in js


def test_a_hidden_element_stays_hidden_under_every_switch():
    """v0.426.0's compact buttons showed Client Management's hidden + Add."""
    for name, cls in (("look.css", "cbm-ui-look"), ("dialog.css", "cbm-ui-popups"),
                      ("header.css", "cbm-ui-header"), ("viewscreen.css", "cbm-ui-pilot")):
        css = (ROOT / "frontend" / "shared" / name).read_text()
        assert f"body.{cls} [hidden] {{ display: none !important; }}" in css, name


def test_the_shared_container_never_caps_the_page():
    """UI-4: 31 pages sat in a 1200-pixel container (Doug's review, E1)."""
    assert "body.cbm-ui-look .cbm-container { max-width: none; }" in LOOK.read_text()


def test_gold_is_only_the_shared_main_action():
    # UI-20 (round B1b, 12-12-26): gold, the main action, comes only from the
    # shared button style. A page's own stylesheet never paints a button gold.
    # Allowed, each with its reason: the birthday greeting (a celebration,
    # outside UI-18 and UI-20 by ruling), the course page's Done (courses/ is
    # the Training center session's; owed to it), the mentor page's divider (a
    # drag handle, not a button), and the panel styles' own
    # main action (.cbm-action), which the shared style governs.
    allowed = {"portal/frontend/styles.css:.bday__go", "courses/frontend/assets/styles.css:body.cbm-ui-courses .tc-donebtn",
               "directory/frontend/mentor.css:.mp2__split:hover,\n.mp2__split:focus-visible,\nbody.mp2--resizing .mp2__split"}
    bad = []
    for p in ROOT.rglob("*.css"):
        rel = str(p.relative_to(ROOT))
        if ".venv" in rel or "node_modules" in rel or rel.startswith("frontend/shared/") or "/vendor/" in rel:
            continue
        css = re.sub(r"/\*.*?\*/", "", p.read_text(), flags=re.S)
        for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            if re.search(r"background(-color)?:\s*(var\(--cbm-(gold|btn-bg|button-main-bg)\)|#8[fF]6420)", body):
                key = rel + ":" + sel.strip()
                if key not in allowed:
                    bad.append(key)
    assert not bad, bad


def test_every_delete_asks_first():
    # Doug, 12-12-26: red buttons go only because every delete of data asks
    # first in a pop-up. The six that acted at once now ask.
    for rel, text in (("mysettings/frontend/app.js", "Remove your picture?"),
                      ("mentorprofile/frontend/app.js", "Remove your photo?"),
                      ("events/frontend/app.js", "Remove the event's graphic?"),
                      ("events/frontend/app.js", "Remove this presenter's photo?"),
                      ("setup/frontend/app.js", "Remove this website image?"),
                      ("ops/frontend/app.js", "It leaves the queue and is never delivered.")):
        src = (ROOT / rel).read_text()
        assert text in src and "function askFirst(" in src, (rel, text)
    look = LOOK.read_text()
    assert ".cbm-dlg__btn--danger" in look and "--cbm-button-other-bg" in look


def test_every_filled_marker_is_a_coloured_word():
    # UI-6, UI-20 (round B2, 12-12-26): a page's pill, badge, chip, tag or
    # count with a fill is listed in look.css, which takes its box away (or,
    # for a clickable chip, makes it a button). Left out on purpose: the
    # grid's filter chips (round B3 removes them), the status drop-down in
    # Client Administration, the mentor page's own look (UI-25 exception),
    # the status menu, and the public pages.
    look = LOOK.read_text()
    skip = re.compile(r"statusfilter|cbm-grid__chip|sx__statusmenu|state-dot|mp2__|:hover")
    missing = []
    for p in ROOT.rglob("*.css"):
        rel = str(p.relative_to(ROOT))
        if any(x in rel for x in (".venv", "vendor", "node_modules", "wp-plugin", "prds/", "website/", "courses/")) or rel == "frontend/shared/look.css":
            continue
        css = re.sub(r"/\*.*?\*/", "", p.read_text(), flags=re.S)
        for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            if not re.search(r"(pill|badge|chip|count|tag\b|tag-|__tag|status|state-|flag|ledger|tone)", sel, re.I):
                continue
            m = re.search(r"background(?:-color)?\s*:\s*([^;]+)", body)
            if not m or re.match(r"\s*(none|transparent|inherit)", m.group(1)) or re.search(r"button|btn|::before|::after", sel, re.I):
                continue
            for part in sel.split(","):
                part = re.sub(r"^body\.cbm-ui-\w+\s+", "", re.sub(r"\s+", " ", part.strip()))
                cls = re.findall(r"\.[\w-]+", part)
                if skip.search(part) or not cls:
                    continue
                if not any(c in look for c in cls[-1:]):
                    missing.append(rel + ": " + part)
    assert not missing, missing[:15]
