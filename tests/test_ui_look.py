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
    assert head.rstrip().endswith('<link rel="stylesheet" href="/shared/look.css" />')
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
        for sel in group.split(","):
            assert sel.strip().startswith("body.cbm-ui-look"), sel.strip()


def test_the_band_is_the_colour_doug_chose():
    assert "#D6E1EE" in LOOK.read_text()


def test_compact_buttons_are_never_below_32_pixels():
    heights = [int(h) for h in re.findall(r"min-height:\s*(\d+)px", LOOK.read_text())]
    assert heights and min(heights) >= 32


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
