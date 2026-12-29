"""A local copy of the three figures pages as a person opens them (#168).

The Feedback and Ambassador Program pages drawn inside Mentor Administration,
Submission Admin and Ambassador Review, on one server, with every UI switch on
as the Association's system has them. Each panel opens on a **stored** figure,
so its stamp is long ("as of Dec 23, 5:46 AM"); **Refresh** makes every figure
live, so its stamp reads "live". The other hosted previews keep no store and
so only ever show "live".

The pages and figures are those of ``hosted_mentoradmin_preview.py``,
``hosted_ops_preview.py`` and ``hosted_ambassador_preview.py``. No CRM, no
database: nothing here touches a live system.

Start it (from the repository root)::

    uv run python scripts/dev/figures_stamps_preview.py

It prints its three links.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "dev")]

PORT = 9168
PAGES = ("/mentoradmin/figures.html", "/ops/figures.html", "/ambassador/review/figures.html")
STORED_AT = "2026-12-23T10:46:00+00:00"
USER = {"userName": "fay.figures", "name": "Fay Figures", "isAdmin": False, "userId": "u-ff", "token": "t",
        "teams": ["Mentor Administration Team", "Marketing Admin Team", "Ambassador Program Team"], "roles": [],
        "teamsNames": {"t1": "Mentor Administration Team", "t2": "Marketing Admin Team",
                       "t3": "Ambassador Program Team"}}


def build():
    os.environ.update({"UI_LOOK": "true", "UI_POPUPS": "true", "UI_HEADER": "true", "UI_GRIDS": "true"})
    import hosted_ambassador_preview
    import hosted_mentoradmin_preview
    import hosted_ops_preview

    # Each build adds its own switches and canned figures; the last app
    # serves all three pages.
    for module in (hosted_mentoradmin_preview, hosted_ops_preview, hosted_ambassador_preview):
        app = module.build(False)

    import analytics.router as ar
    import mentoradmin.router as mr
    import ops.router as orr
    for router in (ar, mr, orr):
        router.current_user = lambda r, *a, **k: USER

    render = ar.render_page

    async def stamped(*args, force=False, **kw):
        body = await render(*args, force=force, **kw)
        if not force:
            for panel in body.get("panels") or []:
                panel["result"].update(cached=True, computedAt=STORED_AT)
        return body
    ar.render_page = stamped
    return app


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=PORT)
    args = ap.parse_args()
    import uvicorn
    app = build()
    for path in PAGES:
        print(f"http://127.0.0.1:{args.port}{path}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
