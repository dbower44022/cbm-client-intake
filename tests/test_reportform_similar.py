"""The report form's similar-report suggestions (central services phase 5,
CS19): titles are matched on the words that describe the trouble, never on
words that only say something is a report (stop 5, 12-13-26: "Test problem
from Doug Bower" was offered "Test problem: the campaigns list")."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _similar(title: str, summary: str) -> bool:
    js = (ROOT / "frontend/shared/reportform.js").read_text()
    code = js[js.index("    var STOP ="):js.index("    var CLOSED =")]
    script = ("var f = (function () {" + code + "; return {tokens: tokens, score: score}; })();"
              f"var w = f.tokens({json.dumps(title)});"
              f"console.log(JSON.stringify(f.score(w, {json.dumps(summary)}) >= Math.min(2, w.length) && w.length > 0));")
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.parametrize("title, summary, similar", [
    ("Test problem from Doug Bower", "Test problem: the campaigns list during stop 3", False),
    ("A bug: the idea is broken", "Problem: an idea does not work", False),
    ("A weekly digest of new reports", "Test idea: a weekly digest of new reports", True),
    ("Session notes lost when I save", "Saving a session can lose its notes", True),
])
def test_suggestions_match_on_the_words_that_describe_the_trouble(title, summary, similar):
    assert _similar(title, summary) is similar
