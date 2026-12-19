"""System Settings → Operations: the Reason box (#142, tester sitting 12-18-26).

A Dry run redraws every job card. The Reason box was emptied by that redraw,
so the first Apply was refused; the box had a placeholder for a label; and the
refusal was text on the page. These checks read the page script and markup.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = (ROOT / "setup" / "frontend" / "app.js").read_text()
HTML = (ROOT / "setup" / "frontend" / "index.html").read_text()


def _load_jobs() -> str:
    start = APP.index("async function loadJobs()")
    return APP[start:APP.index("// The run history", start)]


def _run_job() -> str:
    start = APP.index("async function runJob(")
    return APP[start:APP.index("// --- history", start)]


def test_a_redraw_keeps_what_was_typed_in_the_reason_box():
    body = _load_jobs()
    # Read before the cards are rebuilt, written back into the new box.
    assert body.index('querySelectorAll("[data-reason]")') < body.index('$("jobRows").innerHTML = data.jobs.map')
    assert 'value="\' + esc(typed[j.key] || "")' in body


def test_the_reason_box_has_a_real_label_and_no_placeholder():
    body = _load_jobs()
    assert "placeholder" not in body
    assert '<label for="jobReason-\' + esc(j.key)' in body
    assert 'id="jobReason-\' + esc(j.key)' in body
    assert "Required to apply" in body


def test_an_apply_without_a_reason_is_a_pop_up_not_page_text():
    body = _run_job()
    assert "apply && reasonEl && !reason.trim()" in body
    assert 'jobMessage("The plan was not applied"' in body
    # A failure of the request is a pop-up too, never a .form-error on the page.
    assert "form-error" not in body
    assert 'id="jobMsgOverlay"' in HTML
    assert 'id="jobMsgClose"' in HTML
    assert ">Close</button>" in HTML[HTML.index('id="jobMsgOverlay"'):]
