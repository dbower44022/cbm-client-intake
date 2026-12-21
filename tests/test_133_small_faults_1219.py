"""Two small faults seen on the Association 12-19-26 (#133).

1. Mentor Administration offered to set up a login for an Approved mentor who
   already had one: on a CRM with Multiple Assigned Users the profile's
   ``assignedUserId`` reads null and the login is in ``assignedUsersIds``, so
   the page's ``needsLogin`` must read both, as the server's
   ``assigned_user_id`` does.
2. A View screen said "Nov 24, 2026, this month" on Dec 19, and Funder
   Management's contributions line did the same: under one whole month the
   date is "this month" only while it is in the current calendar month, and
   "less than a month ago" otherwise.

The page's own functions are taken out of the scripts and run under node, as
the other page-script tests do.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MENTORADMIN_JS = (ROOT / "mentoradmin" / "frontend" / "app.js").read_text()
VIEWSCREEN_JS = (ROOT / "frontend" / "shared" / "viewscreen.js").read_text()


def _js_function(src: str, name: str) -> str:
    start = src.index("function " + name + "(")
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
    return json.loads(out.stdout)


def test_a_login_in_the_collaborators_list_needs_no_provisioning(tmp_path):
    code = _js_function(MENTORADMIN_JS, "needsLogin") + """
var cases = [
  {mentorStatus: "Approved", assignedUserId: null, assignedUsersIds: ["u1"]},
  {mentorStatus: "Active", assignedUserId: "u1"},
  {mentorStatus: "Approved", assignedUserId: null, assignedUsersIds: []},
  {mentorStatus: "Active"},
  {mentorStatus: "Provisional", assignedUserId: null, assignedUsersIds: []},
];
console.log(JSON.stringify(cases.map(needsLogin)));
"""
    assert _node(tmp_path, code) == [False, False, True, True, False]


def test_this_month_only_within_the_calendar_month(tmp_path):
    code = _js_function(VIEWSCREEN_JS, "since") + """
var RealDate = Date;
function at(today, day) {
  Date = function (a) { return a === undefined ? new RealDate(today + "T09:00:00") : new RealDate(a); };
  try { return since(day); } finally { Date = RealDate; }
}
console.log(JSON.stringify([
  at("2026-12-19", "2026-11-24"),
  at("2026-12-19", "2026-12-02"),
  at("2026-12-19", "2026-11-19"),
  at("2026-12-19", "2024-10-01"),
]));
"""
    assert _node(tmp_path, code) == [
        "less than a month ago", "this month", "1 month ago", "2 years ago"]


SESSIONS_JS = (ROOT / "sessions" / "frontend" / "app.js").read_text()


def test_contributions_line_says_this_month_only_within_the_calendar_month(tmp_path):
    code = _js_function(SESSIONS_JS, "paintCtbRecency") + """
var RealDate = Date;
function run(today, lr) {
  var box = {textContent: "", hidden: true, classList: {add: function () {}, remove: function () {}}};
  global.$ = function () { return box; };
  global.hide = function (e) { e.hidden = true; };
  global.show = function (e) { e.hidden = false; };
  global.ctbMoney = function (v) { return "$" + v; };
  global.ctbDate = function (v) { return v; };
  global.ctb = {summary: {lastReceived: lr}};
  Date = function (a) { return a === undefined ? new RealDate(today + "T09:00:00") : new RealDate(a); };
  try { paintCtbRecency(); } finally { Date = RealDate; }
  return box.textContent.split(" \u2014 ")[1];
}
console.log(JSON.stringify([
  run("2026-12-19", {amount: 100, date: "2026-11-24", monthsAgo: 0}),
  run("2026-12-19", {amount: 100, date: "2026-12-02", monthsAgo: 0}),
  run("2026-12-19", {amount: 100, date: "2026-11-19", monthsAgo: 1}),
  run("2026-12-19", {amount: 100, date: "2026-03-01", monthsAgo: 9}),
]));
"""
    assert _node(tmp_path, code) == [
        "less than a month ago.", "this month.", "1 month ago.", "9 months ago."]


def test_the_nightly_sandbox_wipe_on_one_part_only_is_named():
    """SANDBOX_NIGHTLY_RESET runs in the worker; System Settings reads the web
    part's value, so a difference between the two must show on readiness."""
    from core import worker_switches
    from core.config import Settings

    assert ("sandbox_nightly_reset", "Nightly sandbox wipe") in worker_switches.SWITCHES
    web = Settings(sandbox_nightly_reset=False)
    worker = {**worker_switches.snapshot(web), "sandbox_nightly_reset": True}
    [row] = worker_switches.mismatches(web, worker)
    # Only the worker reads the switch, so this difference is expected (#133,
    # 12-21-26: the wording follows tests/test_133_readiness_mismatch.py).
    assert row["expected"] is True
    assert worker_switches.words(row) == (
        "Nightly sandbox wipe is on for the worker, which runs it. Only the worker "
        "reads this switch, so off for the web part is expected; System Settings "
        "shows the web part's value.")


def test_every_panel_grid_packs_with_no_hole():
    """charts.css packs every panel grid as a wrapping row (topic 124's hosted
    fix, moved there by #133); the hosted sheet no longer repeats it, and the
    home page steps by its panel's own width with the same packing."""
    charts = (ROOT / "frontend" / "shared" / "charts.css").read_text()
    hosted = (ROOT / "frontend" / "shared" / "hosted-page.css").read_text()
    home = (ROOT / "portal" / "frontend" / "home.css").read_text()
    assert ".an__grid { display: flex; flex-wrap: wrap; gap: 1rem; align-items: flex-start; }" in charts
    assert "repeat(12, 1fr)" not in charts
    assert ".an__grid > :not(.an-panel) { flex: 0 0 100%;" in charts
    assert "flex-basis" not in hosted
    assert "grid-template-columns" not in home.split(".home2__chapter { container-type")[1].split(".home2__again")[0]
    assert ".home2__chapter .an__grid > .an-panel { flex-basis: clamp(34%" in home
    assert ".home2__chapter .an__grid > .an-panel { flex-basis: 100%; }" in home
