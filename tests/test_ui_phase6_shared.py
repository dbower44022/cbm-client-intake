"""Phase 6's shared pieces (v0.434.0; prds/ui-standards-page-audit.md,
Shared pieces; UI-STANDARDS.md 0.26).

Guards for the faults the page audit found in the pieces every page shares:
the message bridge, Back, the header fold, Help, public pages, the Company
pilot, the phone format and the shared styles' small text.
"""

from __future__ import annotations

import re
from pathlib import Path

from core import branding
from core.config import Settings
from core.phone import format_us

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / "frontend" / "shared"
DIALOG = (SHARED / "dialog.js").read_text()
HEADER = (SHARED / "header.js").read_text()
HEADER_CSS = (SHARED / "header.css").read_text()
EDIT = (SHARED / "editform.js").read_text()
RECORD = (ROOT / "directory" / "frontend" / "record.js").read_text()

STAFF = ('<html><head><link rel="stylesheet" href="/shared/tokens.css" />'
         '<script src="/shared/busy.js"></script><script src="/shared/textsize.js"></script></head>'
         '<body class="x"><p>{{org}}</p></body></html>')
PUBLIC = ('<html><head><link rel="stylesheet" href="/shared/tokens.css" /></head>'
          '<body class="x"><p>{{org}}</p></body></html>')
ALL_ON = dict(ui_look=True, ui_popups=True, ui_header=True, ui_grids=True, ui_pilot=True,
              ui_courses=True, ui_help=True)


# --- Public pages take none of the switches (rulings 28, 38, 41) -------------

def test_a_public_page_takes_no_ui_switch():
    out = branding.render_page(PUBLIC, Settings(**ALL_ON))
    for part in ("dialog.js", "header.js", "look.css", "copy.js", "format.js", "viewscreen.js",
                 "cbm-ui-"):
        assert part not in out, part


def test_a_staff_page_takes_every_switch():
    out = branding.render_page(STAFF, Settings(**ALL_ON))
    for part in ("dialog.js", "header.js", "look.css", "copy.js", "viewscreen.js", "cbm-ui-popups"):
        assert part in out, part


def test_a_public_page_still_takes_the_chapter_colours():
    out = branding.render_page(PUBLIC, Settings(chapter_tokens_url="https://x.test/c.css", **ALL_ON))
    assert 'href="https://x.test/c.css"' in out


def test_every_public_form_is_seen_as_public():
    for form in ("client_intake", "info_request", "newsletter", "partner", "sponsor", "volunteer"):
        html = (ROOT / "forms" / form / "frontend" / "index.html").read_text()
        assert not branding.is_staff_page(html), form


# --- The message bridge (Shared pieces 1 to 5) -------------------------------

def test_the_bridge_catches_warnings_and_status_errors():
    regions = re.search(r'var REGIONS = ([^;]+);', DIALOG).group(1)
    for sel in (".is-error", ".is-warn", "[data-cbm-message]", "[class*='--warn']", "[class*='-error']"):
        assert sel in regions, sel


def test_the_bridge_moves_the_message_itself_so_its_buttons_work():
    assert "body: region" in DIALOG
    assert "insertBefore(region, home)" in DIALOG


def test_the_bridge_keeps_one_pop_up_per_message():
    assert "shown.get(region)" in DIALOG and "handle.close()" in DIALOG


def test_a_whole_page_failure_and_a_field_note_stay_on_the_page():
    assert "function isWholePage" in DIALOG and "function isFieldNote" in DIALOG


def test_the_keyboard_returns_to_the_button_pressed():
    assert "opts.opener ||" in DIALOG and "lastPressed" in DIALOG


# --- The header, Back and Help (Shared pieces 9 to 17a) ----------------------

def test_back_starts_a_new_trail_unless_reached_by_a_link():
    assert "function cameFrom" in HEADER
    assert "t = [{ url: here, name: name }]" in HEADER


def test_the_fold_keeps_an_action_in_the_sign_in_corner():
    assert "(acts ? n : corner)" in HEADER
    assert "Portal" in HEADER


def test_help_is_one_pop_up_and_f1_never_opens_a_second():
    assert "if (!helpOpen) help()" in HEADER
    assert "function fromHelp" in HEADER


def test_help_requests_go_through_the_sign_in_watch():
    for path in ("/api/help/state", "/api/help/ask", "/api/help/report"):
        assert f'window.fetch("{path}"' in HEADER, path
        assert f'realFetch("{path}"' not in HEADER, path


def test_a_sent_report_shows_on_its_button():
    assert 'CBMDialog.done(b, "Sent")' in HEADER
    assert "Your message has been sent" not in HEADER


def test_the_agent_markdown_is_drawn_without_html():
    assert "function markdown" in HEADER
    body = HEADER[HEADER.index("function markdown"):HEADER.index("function timeNow")]
    assert "innerHTML" not in body


def test_the_menu_keeps_its_focus_ring_and_small_text_reaches_13px():
    assert "outline: none" not in HEADER_CSS
    assert not re.search(r"font-size:\s*1[0-2]px", HEADER_CSS)


def test_my_settings_opens_its_own_tab_from_home():
    assert '"cbm-mysettings"' in HEADER


# --- The Company pilot (Shared pieces and the Company record) ----------------

def test_a_tab_keeps_the_record_in_the_address():
    assert 'location.pathname + location.search + "#"' in RECORD


def test_the_view_screen_fills_the_width():
    assert "cr__overview--view" in RECORD
    css = (ROOT / "directory" / "frontend" / "record.css").read_text()
    assert "#crOverviewBody.cr__overview--view { display: block; }" in css


def test_nothing_typed_is_not_a_change():
    assert "tidy(r.f, r.start)" in EDIT
    assert 'f.label + ": " + words[i]' not in EDIT


# --- Shared styles and formats ------------------------------------------------

def test_phones_read_with_a_space_after_the_area_code():
    assert format_us("+12165550142") == "(216) 555-0142"
    js = (SHARED / "phone-format.js").read_text()
    assert '") " + digits.slice(3, 6)' in js


def test_shared_labels_chips_and_pills_reach_13px():
    for name in ("panel.css", "viewscreen.css", "look.css"):
        css = (SHARED / name).read_text()
        assert not re.search(r"font-size:\s*1[0-2]px", css), name


def test_the_composer_puts_cancel_rightmost():
    js = (SHARED / "compose.js").read_text()
    assert "foot.appendChild(send); foot.appendChild(cancel);" in js


def test_record_pages_open_on_overview():
    # UI-36 revision 0.29 (Doug, 12-11-26): Overview is kept, never renamed Details.
    js = (ROOT / "directory" / "frontend" / "record.js").read_text()
    assert 'first.textContent = "Details"' not in js
    assert 'want !== "overview" && want !== "details"' in js


def test_every_overview_shows_compact_facts():
    # UI-24's exception (Doug, 12-11-26): label beside value on the View screen.
    css = (ROOT / "frontend" / "shared" / "viewscreen.css").read_text()
    assert "grid-template-columns: 9rem minmax(0, 1fr)" in css
