"""Two small faults seen on the Association 12-19-26 (#133).

1. Mentor Administration offered to set up a login for an Approved mentor who
   already had one: on a CRM with Multiple Assigned Users the profile's
   ``assignedUserId`` reads null and the login is in ``assignedUsersIds``, so
   the page's ``needsLogin`` must read both, as the server's
   ``assigned_user_id`` does.
2. A View screen said "Nov 24, 2026, this month" on Dec 19: under one whole
   month the date is not necessarily in this calendar month.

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


def test_under_a_month_is_never_called_this_month(tmp_path):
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
        "less than a month ago", "less than a month ago", "1 month ago", "2 years ago"]
