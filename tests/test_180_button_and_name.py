"""Two small faults seen on the Association's system (#180)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_an_area_with_no_match_is_not_drawn_pale():
    """System Settings' areas are buttons, and a button is never greyed out."""
    css = (ROOT / "setup/frontend/styles.css").read_text()
    rules = re.findall(r"([^{}]*su__subtab[^{}]*)\{([^}]*)\}", css)
    assert rules and not [r for r in rules if "opacity" in r[1]]
    assert "is-empty" not in (ROOT / "setup/frontend/app.js").read_text()


def test_the_mentor_list_in_each_row_has_a_name():
    """Client Administration's drop-down names its engagement to a screen reader."""
    js = (ROOT / "assignments/frontend/app.js").read_text()
    cell = js[js.index('cell.className = "assign-cell";'):]
    cell = cell[:cell.index("cell.appendChild(select)")]
    assert 'select.setAttribute("aria-label", "Mentor for " + (eng.name || "this engagement"));' in cell
