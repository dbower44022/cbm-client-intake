"""The session view's ‹ and › arrows are never disabled (#133, Doug 12-17-26).

At the end of the list a press says why it cannot move: "This is the first
session." / "This is the last session." (UI-8). The page's own functions are
taken out of sessions/frontend/app.js and run under node, as the other
page-script tests do.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "sessions" / "frontend" / "app.js").read_text()
PAGE = (ROOT / "sessions" / "frontend" / "index.html").read_text()
CSS = "\n".join(p.read_text() for p in (ROOT / "sessions" / "frontend").glob("*.css"))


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


def _code(js: str) -> str:
    js = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    return "\n".join(line.split("//")[0] if "://" not in line else line for line in js.splitlines())


def test_arrows_are_never_disabled():
    code = _code(APP_JS)
    for btn in ("viewPrevBtn", "viewNextBtn"):
        assert not re.search(r'\$\("' + btn + r'"\)\.disabled\s*=', code), btn
        assert re.search(r'id="' + btn + r'"[^>]*>', PAGE)
        assert "disabled" not in re.search(r'<button[^>]*id="' + btn + r'"[^>]*>', PAGE).group(0)
    assert ".sx__navbtn:disabled" not in CSS
    assert ".sx__navbtn[disabled]" not in CSS


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    node = shutil.which("node")
    if not node:
        pytest.skip("no node runtime")
    folder = tmp_path_factory.mktemp("arrowjs")
    fns = "\n".join(_js_function(APP_JS, n) for n in ("viewStepWords", "sayViewStep", "stepSessionView"))
    stubs = (
        "var said = [], loads = 0, currentViewIndex = 0, currentViewSessions = [];\n"
        "var window = { CBMDialog: { message: function (o) { said.push(o.text); } } };\n"
        "function notice() { throw new Error('no fallback expected'); }\n"
        "function loadSessionView() { loads++; }\n"
        "function press(index, count, delta) { said = []; loads = 0; currentViewIndex = index;\n"
        "  currentViewSessions = new Array(count).fill({}); stepSessionView(delta);\n"
        "  return { said: said, loads: loads, index: currentViewIndex }; }\n")
    (folder / "fns.js").write_text(stubs + fns)
    (folder / "harness.js").write_text(
        'const fs = require("fs"), vm = require("vm"); const s = {}; vm.createContext(s);\n'
        'vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), s);\n'
        'const exprs = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));\n'
        "console.log(JSON.stringify(exprs.map((e) => vm.runInContext(e, s))));\n")

    def _run(expr: str):
        (folder / "exprs.json").write_text(json.dumps([expr]))
        out = subprocess.run([node, str(folder / "harness.js"), str(folder / "fns.js"), str(folder / "exprs.json")],
                             capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout)[0]
    return _run


def test_previous_on_the_first_session_says_so(run):
    assert run("press(0, 3, -1)") == {"said": ["This is the first session."], "loads": 0, "index": 0}


def test_next_on_the_last_session_says_so(run):
    assert run("press(2, 3, 1)") == {"said": ["This is the last session."], "loads": 0, "index": 2}


def test_a_single_session_answers_both_ways(run):
    assert run("press(0, 1, -1)")["said"] == ["This is the first session."]
    assert run("press(0, 1, 1)")["said"] == ["This is the last session."]


def test_arrows_move_inside_the_list(run):
    assert run("press(1, 3, -1)") == {"said": [], "loads": 1, "index": 0}
    assert run("press(1, 3, 1)") == {"said": [], "loads": 1, "index": 2}
