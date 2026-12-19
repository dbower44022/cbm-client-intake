"""The sitting of 12-19-26 (#133, #136), run under node, lifted from
sessions/frontend/app.js, never as a Python twin.

#133: the session form's labels had no ``for``, so a screen reader and the
tester's browser tool could not find the Status box by its name (UI-34).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_APP_JS = (_ROOT / "sessions" / "frontend" / "app.js").read_text()


def _function(src: str, name: str) -> str:
    """The full text of ``function name(...) {...}``, by brace matching."""
    start = src.index("function " + name + "(")
    i = src.index("{", start)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[start:j + 1]
    raise AssertionError("unbalanced " + name)


# A small stand-in for the page: elements with a tag, a class, attributes and
# children, and querySelector for the few selectors tieLabel and makeInput use.
_DOM = r"""
function El(tag) {
  this.tagName = tag.toUpperCase(); this.children = []; this.attrs = {}; this.id = ""; this.htmlFor = "";
  this.className = ""; this.dataset = {}; this.textContent = "";
  var self = this;
  this.classList = { contains: function (c) { return (" " + self.className + " ").indexOf(" " + c + " ") >= 0; },
                     toggle: function () {} };
}
El.prototype.appendChild = function (c) { this.children.push(c); return c; };
El.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
El.prototype.getAttribute = function (k) { return k in this.attrs ? this.attrs[k] : null; };
El.prototype.addEventListener = function () {};
El.prototype.all = function () { var out = []; this.children.forEach(function (c) { out.push(c); out = out.concat(c.all()); }); return out; };
El.prototype.querySelector = function (sel) {
  var hit = this.all().filter(function (e) {
    if (sel[0] === ".") return e.classList.contains(sel.slice(1));
    if (sel === "[contenteditable='true']") return e.attrs.contenteditable === "true";
    return e.tagName === sel.toUpperCase();
  });
  return hit[0] || null;
};
var document = { createElement: function (t) { return new El(t); } };
"""


def _run(body: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("no node runtime")
    script = _DOM + "var fieldLabelSeq = 0;\n" + _function(_APP_JS, "tieLabel") + "\n" + body
    return json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout)


def test_a_box_is_tied_to_its_label_by_for():
    out = _run("""
      var lab = document.createElement("label"), sel = document.createElement("select");
      tieLabel(lab, sel, "Status");
      var lab2 = document.createElement("label"), inp = document.createElement("input"); inp.id = "kept";
      tieLabel(lab2, inp, "Preferred");
      console.log(JSON.stringify([lab.htmlFor, sel.id, lab2.htmlFor, inp.id]));
    """)
    assert out[0] and out[0] == out[1]
    assert out[2:] == ["kept", "kept"]


def test_a_date_and_time_pair_is_named_by_the_label():
    out = _run("""
      var lab = document.createElement("label"), w = document.createElement("div"); w.className = "cbm-dt";
      var d = w.appendChild(document.createElement("input")); d.className = "cbm-dt__date";
      var tw = w.appendChild(document.createElement("div"));
      var t = tw.appendChild(document.createElement("input")); t.className = "cbm-dt__time";
      tieLabel(lab, w, "Start");
      console.log(JSON.stringify([lab.htmlFor === d.id && !!d.id, d.attrs["aria-label"], t.attrs["aria-label"]]));
    """)
    assert out == [True, "Start date", "Start time"]


def test_a_company_picker_ties_its_select():
    out = _run("""
      var lab = document.createElement("label"), w = document.createElement("div"); w.className = "sxf__lcreate";
      var top = w.appendChild(document.createElement("div")); var s = top.appendChild(document.createElement("select"));
      tieLabel(lab, w, "Company");
      console.log(JSON.stringify([lab.htmlFor === s.id && !!s.id]));
    """)
    assert out == [True]


def test_chips_and_an_editor_are_named_by_the_label():
    out = _run("""
      var lab = document.createElement("label"), chips = document.createElement("div"); chips.className = "sx__chipsel";
      chips.appendChild(document.createElement("button"));
      tieLabel(lab, chips, "Contact type");
      var lab2 = document.createElement("label"), ed = document.createElement("div");
      var area = ed.appendChild(document.createElement("div")); area.setAttribute("contenteditable", "true");
      tieLabel(lab2, ed, "Notes");
      console.log(JSON.stringify([lab.htmlFor, chips.attrs.role, chips.attrs["aria-labelledby"] === lab.id && !!lab.id,
                                  area.attrs["aria-labelledby"] === lab2.id && !!lab2.id, ed.attrs.role || null]));
    """)
    assert out == ["", "group", True, True, None]


def test_every_field_builder_ties_its_label():
    for name in ("buildField", "detailsEditField"):
        assert "tieLabel(label, input, f.label)" in _function(_APP_JS, name), name
    assert "tieLabel(l, input, label)" in _function(_APP_JS, "labeled")


# --- #136: an empty, unlabelled Contact type chip -----------------------------------------------

def test_a_blank_stored_choice_is_never_a_chip():
    """#136, sitting of 12-19-26: the Contact type field on a contact's Edit
    pop-up showed an empty chip with no name after Sponsor. A stored blank
    value was put back among the choices; it is no choice and is left out,
    while a real stored value that left the CRM's list is still shown."""
    node = shutil.which("node")
    if not node:
        pytest.skip("no node runtime")
    script = _DOM + "var fieldOptions = {};\n" + _function(_APP_JS, "makeInput") + """
      var el = makeInput({ type: "multiEnum", name: "cContactType", options: ["Client", "Sponsor", ""] },
                         ["Sponsor", "", " ", null, "Retired value"]);
      console.log(JSON.stringify(el.children.map(function (c) { return [c.textContent, / on$/.test(c.className)]; })));
    """
    out = json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out == [["Client", False], ["Sponsor", True], ["Retired value", True]]


def test_the_read_view_draws_no_blank_chip():
    body = _function(_APP_JS, "detailsReadField")
    assert 'if (t === "multiEnum" && Array.isArray(val)) val = val.filter(' in body


# --- #133 S3b-2: Send invites on a test system said nothing ---------------------------------------

def test_no_calendar_event_on_a_test_system_is_said_in_a_pop_up():
    """Sitting of 12-19-26: Send invites on the agreed next session, on the
    Association, where every mailbox is an invented training address, showed
    no message: notice() turns a success into a word on the button (UI-18),
    so "No calendar event was made: … invented training address …" was cut
    to "Done". That outcome is a warning now, shown in a pop-up."""
    body = _function(_APP_JS, "saveSession")
    assert "var noEvent = !!(cal && cal.sandbox) || !!(fu && fu.created && fu.calendar && fu.calendar.sandbox);" in body
    assert 'var msg, style = warnExtra ? "error" : noEvent ? "warn" : "success";' in body
    notice = _function(_APP_JS, "notice")
    assert 'kind === "error" || kind === "warn"' in notice and "CBMDialog.message" in notice
