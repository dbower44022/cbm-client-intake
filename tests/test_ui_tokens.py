"""UI-6 (round B1a, 12-12-26): every colour the shared styles use is a token
in frontend/shared/tokens.css. A colour written directly into another shared
stylesheet fails, except as the fallback inside var(--token, value)."""

from __future__ import annotations

import re
from pathlib import Path

SHARED = Path(__file__).resolve().parents[1] / "frontend" / "shared"
COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^()]*\)|hsla?\([^()]*\)")


def _strip(css: str) -> str:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    prev = None
    while prev != css:   # var() bodies, innermost first: their fallbacks may be literal
        prev = css
        css = re.sub(r"var\([^()]*(\([^()]*\))?[^()]*\)", "VAR", css)
    return css


def test_no_colour_written_into_a_shared_stylesheet():
    bad = []
    for p in sorted(SHARED.glob("*.css")):
        if p.name == "tokens.css":
            continue
        bad += [f"{p.name}: {m.group(0)}" for m in COLOR.finditer(_strip(p.read_text()))]
    assert not bad, "colours written directly (use a token in tokens.css): " + ", ".join(bad[:20])


def test_every_token_used_is_defined():
    tokens = set(re.findall(r"(--cbm-[\w-]+)\s*:", (SHARED / "tokens.css").read_text()))
    used = set()
    for p in SHARED.glob("*.css"):
        used |= set(re.findall(r"var\((--cbm-c-[\w-]+)", p.read_text()))
    assert used <= tokens, sorted(used - tokens)[:10]
