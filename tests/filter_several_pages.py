"""Helpers for the page tests of filters that take several values (#139, task 2
of ``prds/139-filter-multi-select-plan.md``).

A page's own filter declarations are cut from its script and run under node
on the shared toolbar's model (``CBMGridBar.model``), once with the setting
FILTER_SEVERAL off and once with it on. Each run is its own process, so the
specs are fresh for each state: the model pins the setting on the spec.

Not a test file: ``tests/test_grid_*.py`` and
``tests/test_filter_several_browser.py`` import it."""

from __future__ import annotations

import re
from pathlib import Path

from tests.test_grid_toolbar import SEVERAL_ON, _pure

ROOT = Path(__file__).resolve().parent.parent

#: What every run has: `MANY` (the setting), and three readers of a model.
#:   pick(filters, key, value)  -> a model with that one filter set
#:   shown(m, rows, id)         -> the ids of the rows the model passes
#:   each(filters, key, values, rows, id) -> {value: ids} for one value at a time
#: With the setting on a single value is set as a list of one, as a tick is.
PRELUDE = r"""
const MANY = %s;
function one(v) { return MANY ? [v] : v; }
function pick(filters, key, value) { const m = B.model(filters); m.set(key, value); return m; }
function shown(m, rows, id) { return rows.filter(r => m.passes(r)).map(r => r[id || "id"]); }
function each(filters, key, values, rows, id) {
  const out = {};
  for (const v of values) out[v] = shown(pick(filters, key, one(v)), rows, id);
  return out;
}
"""


def cut(path: str, start: str, end: str) -> str:
    """The text of ``path`` from ``start`` up to ``end`` (both found by their words)."""
    text = (ROOT / path).read_text()
    a = text.index(start)
    return text[a:text.index(end, a)]


def run(code: str, steps: str, on: bool):
    """Run ``steps`` (JavaScript that sets ``out``) after ``code``, the page's
    own declarations, with the setting on or off."""
    return _pure((SEVERAL_ON if on else "") + PRELUDE % ("true" if on else "false") + code
                 + "\nlet out = null;\n" + steps + "\nconsole.log(JSON.stringify(out));")


def both(code: str, steps: str):
    """``(off, on)``: the same steps with the setting off, then on."""
    return run(code, steps, on=False), run(code, steps, on=True)


#: A declaration's key, label, kind, and its mark or its reason.
SPEC = re.compile(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)"(?:, was: "(\w+)")?(?:, why: "([\w-]+)")?')


def marks(text: str):
    """``[(key, kind, was, why)]`` for every declaration in ``text``."""
    return [(k, kind, was, why) for k, _label, kind, was, why in SPEC.findall(text)]
