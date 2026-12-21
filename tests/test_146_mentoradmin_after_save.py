"""Mentor Administration after a save (#146, the course walk's steps 6.8, 7.6
and 7.12, seen on the Association 12-21-26).

1. The record's View screen showed the values from before the save until a
   second read of the record arrived, about four seconds later there. The
   save's own answer now carries the View screen.
2. The View screen's cells carry ``data-field`` and are drawn inside
   ``#editForm``, so the form counted them as its fields: a save stamped each
   with a baseline it never matches, and the next Back to list asked about 31
   "unsaved" fields, many by their CRM names. Only the form's own boxes count
   now, and a field is never named by its CRM name.
3. That pop-up was taller than the window and did not scroll, so its buttons
   could not be reached. A pop-up on this page is never taller than the
   window now; its list scrolls between the title and the buttons.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from forms.info_request import SPEC as INFO_SPEC

ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "mentoradmin/frontend/app.js").read_text()
STYLES = (ROOT / "mentoradmin/frontend/styles.css").read_text()
VIEW_JS = (ROOT / "frontend/shared/viewscreen.js").read_text()
_USER = {"userName": "staff", "name": "Staff", "isAdmin": False, "token": "t",
         "teams": ["Mentor Administration Team"]}


def _js_function(src: str, name: str) -> str:
    start = src.index("function " + name + "(")
    if src[start - 6:start] == "async ":
        start -= 6
    depth = 0
    for j in range(src.index("{", start), len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[start:j + 1]
    raise AssertionError("unbalanced " + name)


def _node(tmp_path: Path, code: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("no node runtime")
    script = tmp_path / "run.js"
    script.write_text(code)
    out = subprocess.run([node, str(script)], capture_output=True, text=True, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


# --- 1. the save answers with the View screen -----------------------------------------

def _app(monkeypatch, pilot: bool):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("UI_PILOT", "true" if pilot else "false")
    get_settings.cache_clear()
    monkeypatch.setattr("mentoradmin.router.current_user", lambda request, key=None: _USER)
    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: object())

    async def fake_get(client, mentor_id, **kwargs):
        return {"id": mentor_id, "name": "Pat Trainee TW", "mentorStatus": "Paused"}

    async def fake_update(client, mentor_id, changes, **kwargs):
        return {"id": mentor_id, "name": "Pat Trainee TW", "mentorStatus": "Paused", **changes}

    monkeypatch.setattr("mentoradmin.router.service.get_mentor", fake_get)
    monkeypatch.setattr("mentoradmin.router.service.update_mentor", fake_update)
    return create_app([INFO_SPEC])


def test_a_save_answers_with_the_view_screen_as_saved(monkeypatch):
    seen = {}

    async def fake_view(client, mentor_id, rec):
        seen["rec"] = dict(rec)
        return {"name": rec["name"], "status": rec["mentorStatus"]}

    monkeypatch.setattr("mentoradmin.router._mentor_view", fake_view)
    with TestClient(_app(monkeypatch, pilot=True)) as c:
        r = c.put("/mentoradmin/api/mentors/m1", json={"changes": {"mentorStatus": "Active"}})
    get_settings.cache_clear()
    assert r.status_code == 200
    assert r.json()["view"] == {"name": "Pat Trainee TW", "status": "Active"}
    assert seen["rec"]["mentorStatus"] == "Active"     # built from the saved record


def test_a_save_stands_when_its_view_screen_cannot_be_built(monkeypatch):
    async def broken_view(client, mentor_id, rec):
        raise RuntimeError("the CRM went away")

    monkeypatch.setattr("mentoradmin.router._mentor_view", broken_view)
    with TestClient(_app(monkeypatch, pilot=True)) as c:
        r = c.put("/mentoradmin/api/mentors/m1", json={"changes": {"mentorStatus": "Active"}})
    get_settings.cache_clear()
    assert r.status_code == 200
    assert r.json()["mentorStatus"] == "Active" and "view" not in r.json()


def test_without_the_view_screen_a_save_answers_as_before(monkeypatch):
    async def fake_view(client, mentor_id, rec):
        raise AssertionError("not asked for with UI_PILOT off")

    monkeypatch.setattr("mentoradmin.router._mentor_view", fake_view)
    with TestClient(_app(monkeypatch, pilot=False)) as c:
        r = c.put("/mentoradmin/api/mentors/m1", json={"changes": {"mentorStatus": "Active"}})
    get_settings.cache_clear()
    assert r.status_code == 200 and "view" not in r.json()


def test_the_page_draws_the_saved_view_screen_without_reading_again(tmp_path):
    code = """
var calls = 0, drawn = [], pilotPop = {hidden: false}, current = {id: "m1", view: "old"};
function pilotClose() {}
function pilotDraw(h) { drawn.push([current.view, h]); }
async function api(path) { calls += 1; return {view: "reread", completeness: {}}; }
""" + _js_function(APP_JS, "pilotAfterSave") + """
(async function () {
  var saved = {id: "m1", view: "as saved"};
  current = saved;
  await pilotAfterSave(["description"], saved);
  var first = [calls, drawn[0][0]];
  current = {id: "m1"};                      // an answer without the View screen
  await pilotAfterSave(["description"], current);
  console.log(JSON.stringify([first, [calls, drawn[1][0]]]));
})();
"""
    assert _node(tmp_path, code) == [[0, "as saved"], [1, "reread"]]


# --- 2. only the form's own boxes are its fields ---------------------------------------

def test_the_form_reads_only_its_own_boxes():
    assert '$("editForm").querySelectorAll("[data-field]")' not in APP_JS
    assert 'querySelectorAll("[data-field][data-type]")' in _js_function(APP_JS, "formFields")
    for name in ("currentFormValues", "unsavedFieldLabels", "rebaseline"):
        assert "formFields()" in _js_function(APP_JS, name), name
    # Every box of the form carries its type; no View screen cell does.
    assert "input.dataset.field = f.name; input.dataset.type = f.type" in _js_function(APP_JS, "buildField")
    assert "data-type" not in VIEW_JS and "dataset.type" not in VIEW_JS


def _labels_harness() -> str:
    return """
function El(field, type, value, original, id) {
  this.dataset = {field: field}; if (type) this.dataset.type = type;
  if (original !== undefined) this.dataset.original = original;
  this.value = value; this.id = id || "";
}
var els = [], labels = {};
var form = {
  querySelectorAll: function (sel) {
    if (sel === "[data-field][data-type]") return els.filter(function (e) { return e.dataset.type; });
    if (sel === "[data-field]") return els;
    throw new Error(sel);
  },
  querySelector: function (sel) {
    var m = /label\\[for="(.*)"\\]/.exec(sel);
    return m && labels[m[1]] ? {textContent: labels[m[1]]} : null;
  },
};
function $(id) { return form; }
function readField(el) { return el.dataset.type ? el.value : el.value; }
function teamsDirty() { return false; }
var fieldSpec = [{name: "description", label: "Description / notes"},
                 {name: "mentorStatus", label: "Status"}];
"""


def test_a_save_leaves_nothing_unsaved_though_the_view_screen_is_in_the_form(tmp_path):
    code = _labels_harness() + _js_function(APP_JS, "formFields") + _js_function(APP_JS, "rebaseline") + \
        _js_function(APP_JS, "unsavedFieldLabels") + """
// The View screen's cells (no type, no value) beside two boxes of the form.
["mentorBusinessStagePref", "recordStatus", "createdAt", "mentorStatus"].forEach(function (n) {
  els.push(new El(n));
});
els.push(new El("description", "text", "Sailing", JSON.stringify("")));
els.push(new El("mentorStatus", "enum", "Active", JSON.stringify("Paused")));
var before = unsavedFieldLabels();
rebaseline();                                   // what a save does
var after = unsavedFieldLabels();
var stamped = els.filter(function (e) { return !e.dataset.type && e.dataset.original !== undefined; }).length;
console.log(JSON.stringify([before, after, stamped]));
"""
    before, after, stamped = _node(tmp_path, code)
    assert before == ["Description / notes", "Status"]
    assert after == []
    assert stamped == 0       # a View screen cell is never given a baseline


def test_an_unsaved_field_is_named_as_the_form_shows_it_never_by_its_crm_name(tmp_path):
    code = _labels_harness() + _js_function(APP_JS, "formFields") + _js_function(APP_JS, "unsavedFieldLabels") + """
labels["f_description"] = "Personal interests";  // the Edit pop-up renames it
els.push(new El("description", "text", "Sailing", JSON.stringify(""), "f_description"));
els.push(new El("mentorStatus", "enum", "Active", JSON.stringify("Paused"), "f_mentorStatus"));
els.push(new El("industrySector", "varchar", "Retail", JSON.stringify(""), "f_industrySector"));
console.log(JSON.stringify(unsavedFieldLabels()));
"""
    names = _node(tmp_path, code)
    assert names == ["Personal interests", "Status", "A field without a label"]
    assert not any(re.fullmatch(r"[a-z]+[A-Z]\w*", n) for n in names)


# --- 3. a pop-up never taller than the window -------------------------------------------

def _rule(selector: str) -> str:
    m = re.search(r"(?m)^" + re.escape(selector) + r"\s*\{([^}]*)\}", STYLES)
    assert m, selector
    return m.group(1)


def test_a_pop_up_on_the_page_is_never_taller_than_the_window():
    card = _rule(".modal-card")
    assert "max-height: calc(90 * var(--cbm-vh, 1vh))" in card     # UI-2: no bare vh
    assert "display: flex" in card and "flex-direction: column" in card
    lst = _rule(".modal-card > ul")
    assert "overflow-y: auto" in lst and "min-height: 0" in lst
