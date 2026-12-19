"""Course steps are compact and easy to follow, phase 7 (UI_COURSES; UI-26).

The renderer gives every step a do column, a check column and a muted What it
does line, and its Action both as written and as one action per line; the
switch marks the body; the course page keeps its old look with it off.
"""

from __future__ import annotations

from pathlib import Path

from core import branding
from core.config import Settings
from courses.render import split_actions, step_html

ROOT = Path(__file__).resolve().parents[1]


def test_an_action_line_becomes_one_action_per_line():
    assert split_actions("click the list and read it, then press Escape.") == [
        "Click the list and read it.", "Press Escape."]
    assert split_actions("Open the page. Click Save.") == ["Open the page.", "Click Save."]
    assert split_actions("choose <strong>Last quarter</strong>") == ["Choose <strong>Last quarter</strong>."]


def test_a_step_has_its_columns_and_its_list():
    step = {"blocks": [
        ("li", "**Where:** the private window."),
        ("li", "**Action:** click the list, then press Escape."),
        ("li", "**You should see:** three groups."),
        ("li", "**If not:** stop."),
        ("li", "**What it does:** shows the periods."),
    ]}
    html, _ = step_html(step)
    assert html.index('class="step-do"') < html.index('class="step-check"') < html.index("row--why")
    assert '<ul class="act-list"><li>Click the list.</li><li>Press Escape.</li></ul>' in html
    assert 'class="act-text"' in html


def test_the_switch_marks_the_body_and_the_old_look_hides_the_list():
    assert "cbm-ui-courses" in branding.render_page("<html><head><script src='/shared/textsize.js'></script></head><body></body></html>",
                                                    Settings(ui_courses=True))
    css = (ROOT / "courses" / "frontend" / "assets" / "styles.css").read_text()
    assert ".course .act-list { display: none; }" in css
    assert "body.cbm-ui-courses .course .act-list { display: block;" in css


def test_one_step_at_a_time_with_done_and_a_splitter():
    """Doug's 12-10-26 review: all seven suggestions and a splitter."""
    js = (ROOT / "courses" / "frontend" / "assets" / "course.js").read_text()
    for piece in ("function focusSteps", "Done \\u2014 next step", "Save \\u2014 next step",
                  "function wireSplitter", "tc__railbar", "is-current"):
        assert piece in js, piece
    css = (ROOT / "courses" / "frontend" / "assets" / "styles.css").read_text()
    assert ".course .step.tc-later .step-body { display: none; }" in css
    assert "column-width: 38rem" in css


def test_the_check_column_rows_carry_their_kind():
    html, _ = step_html({"blocks": [("li", "**You should see:** a box."), ("li", "**If not:** stop.")]})
    assert 'row row--see' in html and 'row row--fail' in html


def test_a_ticked_step_opens_to_be_read_again_without_unticking():
    """A finished course can be read again (#122, 12-13-26): a click on a
    ticked step's title opens it, and only the tick box or Done changes the
    training record."""
    js = (ROOT / "courses/frontend/assets/course.js").read_text(encoding="utf-8")
    css = (ROOT / "courses/frontend/assets/styles.css").read_text(encoding="utf-8")
    wire = js[js.index("function wireFocus"):js.index("function wireCheckpointSave")]
    head = wire[:wire.index("var foot")]
    assert 'e.target.classList.contains("step-tick")) return;' in head
    assert "e.preventDefault();" in head and 'card.classList.toggle("tc-peek")' in head
    assert "checked" not in head   # opening never ticks or unticks
    assert "body.cbm-ui-courses .course .step.done.tc-peek .step-body { display: grid; }" in css


def test_a_step_picture_enlarges_in_a_pop_up():
    """#145, Doug 12-19-26: a click on a step's picture opens it large. The
    picture is a button (Enter and Space open it), the pop-up is named by the
    description, closes by Close or Escape only (UI-18), keeps the focus
    inside and returns it to the picture, and a double click opens it once."""
    js = (ROOT / "courses/frontend/assets/course.js").read_text(encoding="utf-8")
    css = (ROOT / "courses/frontend/assets/styles.css").read_text(encoding="utf-8")
    pics = js[js.index("function showPictures"):js.index("function start()")]
    assert 'open.className = "step-picture-open"' in pics and 'document.createElement("button")' in pics
    assert "Click the picture to enlarge it" in pics
    assert "if (zoom) return;" in pics                       # a double click opens it once
    assert 'setAttribute("aria-modal", "true")' in pics and 'aria-labelledby", "tcZoomTitle"' in pics
    assert 'e.key === "Escape"' in pics and 'e.key === "Tab"' in pics
    assert "opener.focus();" in pics and "close.focus();" in pics
    assert 'close.textContent = "Close"' in pics
    assert "back.addEventListener" not in pics               # a click outside never closes it
    assert "cursor: zoom-in" in css and "object-fit: contain" in css
    zoom_css = css[css.index(".tc-zoom {"):css.index("@media (max-width: 700px) {\n  .tc-zoom__card")]
    assert "vh)" not in zoom_css.replace("var(--cbm-vh, 1vh)", "")   # UI-2: no bare vh
    assert "vw)" not in zoom_css.replace("var(--cbm-vw, 1vw)", "")
