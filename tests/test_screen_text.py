"""Screen text is clear, plain and direct (UI-STANDARDS.md UI-27).

Every served page and script is scanned for the words and marks UI-27 bans in
screen text: filler, cheerleading, apologies, marketing words and exclamation
marks. Only text in quotes or between tags is read, never code or comments. A
line holding data someone else wrote (a sample email, say) is marked
``ui-27-data`` and skipped.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

BANNED = [
    r"\bjust\b", r"\bsimply\b", r"please note", r"it looks like", r"in order to",
    r"\bseamless(ly)?\b", r"\bleverage\b", r"\brobust\b", r"\bempower", r"\bstreamline",
    r"\bunlock", r"\bdelve", r"\bensure\b", r"\boops\b", r"you'?re all set", r"we'?re sorry",
]
TEXT = re.compile(r'"([^"\n]{3,})"|\'([^\'\n]{3,})\'|>([^<>\n]{3,})<')


def _served_files():
    for path in ROOT.rglob("*"):
        if path.suffix not in (".html", ".js"):
            continue
        parts = path.relative_to(ROOT).parts
        if any(p in ("vendor", "tests", ".venv", "node_modules", ".git") for p in parts):
            continue
        if not any("frontend" in p for p in parts):
            continue
        yield path


def test_no_banned_words_or_exclamation_marks_in_screen_text():
    found = []
    for path in _served_files():
        for n, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if "ui-27-data" in line or line.strip().startswith(("//", "*", "/*")):
                continue
            for m in TEXT.finditer(line):
                s = m.group(1) or m.group(2) or m.group(3)
                if any(re.search(w, s, re.I) for w in BANNED) or re.search(r"[a-z]!(\s|$)", s):
                    found.append(f"{path.relative_to(ROOT)}:{n}: {s[:80]}")
    assert not found, "\n".join(found)
