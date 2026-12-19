"""A local copy of the shared date-and-time control with a date and no time
(#133, fault S3b), for looking at the refusal before it is released.

It draws the control as the session editor does (a "Next session" label over
it, the real ``frontend/shared/tokens.css``, ``datetime.css`` and
``datetime.js``), types a date, leaves the time empty, asks the control to
check itself as a Save does, and takes a screenshot at a wide and a narrow
width; then it opens the time grid by keyboard and takes a third.

No server, no CRM, no sign-in: nothing here touches a live system.

Run it (from the repository root)::

    uv run python scripts/dev/datetime_half_filled_preview.py --out /some/folder

It prints the screenshots' full paths.
"""
from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = ROOT / "frontend" / "shared"

PAGE = """<!doctype html><html><head><style>{tokens}</style><style>{css}</style>
<style>body {{ font: 14px system-ui, sans-serif; padding: 24px; background: #f4f6f8; }}
.box {{ background: #fff; border: 1px solid #dfe3e8; border-radius: 8px; padding: 16px; }}
.cbm-field {{ display: flex; flex-direction: column; gap: 4px; max-width: 420px; }}
.cbm-field label {{ font-weight: 600; }}
input {{ font: inherit; padding: 6px 8px; border: 1px solid #c9d0d8; border-radius: 4px; }}</style>
</head><body><div class="box"><div class="cbm-field"><label>Next session</label><div id="host"></div></div>
<p>Status: Completed</p></div>
<script>{js}</script>
<script>window.ctl = CBMDateTime.create({{}}); document.getElementById("host").appendChild(ctl);</script>
</body></html>"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, help="folder for the screenshots")
    args = ap.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    html = PAGE.format(tokens=(SHARED / "tokens.css").read_text(), css=(SHARED / "datetime.css").read_text(),
                       js=(SHARED / "datetime.js").read_text())
    from playwright.sync_api import sync_playwright
    shots = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in (1440, 600):
            page = browser.new_page(viewport={"width": width, "height": 420})
            page.set_content(html)
            page.fill(".cbm-dt__date", "2026-12-25")
            page.evaluate("() => CBMDateTime.check(document.body)")
            path = out / f"datetime-half-filled-{width}.png"
            page.screenshot(path=str(path))
            shots.append(path)
            if width == 1440:
                page.focus(".cbm-dt__time")
                page.keyboard.press("Enter")
                path = out / "datetime-grid-by-keyboard-1440.png"
                page.screenshot(path=str(path))
                shots.append(path)
            page.close()
        browser.close()
    for s in shots:
        print(s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
