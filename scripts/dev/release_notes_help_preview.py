"""A local copy of Help with its Release notes section
(prds/132-release-notes-plan.md, task 3), for checking it on screen.

Serves the real ``frontend/shared`` files and a plain staff page rendered by
``core.branding.render_page`` with the header and pop-up switches on. The
release notes are the repository's own drafts in ``release-notes/``, drawn by
the real ``reporting.notes`` and ``core.note_render``; who reads which note
is the real rule (``reporting.notes.weeks`` and ``find``). No CRM, no
database, no central system: nothing here touches a live system.

Start it (from the repository root)::

    uv run python scripts/dev/release_notes_help_preview.py

Then open a link it prints and press F1 (or the menu's Help). Choices:

- ``?as=member``   an ordinary member: executive notes only (the default)
- ``?as=system``   a System Management Team member: both notes
- ``?state=unconnected`` / ``older`` / ``failed`` / ``off`` / ``empty``
- ``?open=1``      open Help as the page loads (for screenshots)
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.responses import HTMLResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from core.branding import render_page  # noqa: E402
from core.config import Settings  # noqa: E402
from reporting import notes  # noqa: E402

PORT = 9903
NAME = re.compile(r"^(\d{4})-(\d{2})-(\d{2})-to-(\d{2})-(\d{2})-(executive|technical)\.md$")
PEOPLE = {
    "member": {"name": "Pat Member", "userName": "pat.member", "isAdmin": False, "teams": ["Mentor Team"]},
    "system": {"name": "Sam System", "userName": "sam.system", "isAdmin": False,
               "teams": ["Mentor Team", "System Management Team"]},
}
PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="cbm-org" content="{{org}}" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Release notes preview · {{org}}</title>
  <link rel="stylesheet" href="/shared/tokens.css" />
</head>
<body>
  <main class="cbm-container">
    <header><h1>Client Management</h1></header>
    <p>A page behind Help. Press F1, or open the menu under the name and choose Help.</p>
  </main>
  <script src="/shared/busy.js"></script>
  <script src="/shared/textsize.js"></script>
  <script>
    if (/[?&]open=1/.test(location.search)) {
      var tries = 0, t = setInterval(function () {
        if (window.CBMHeader && window.CBMDialog) {
          clearInterval(t); window.CBMHeader.load().then(function () { window.CBMHeader.help(); });
        } else if (++tries > 100) clearInterval(t);
      }, 50);
    }
  </script>
</body>
</html>"""


def _drafts() -> list[dict]:
    """The drafted notes, as the central system would answer them."""
    out = []
    for path in sorted((ROOT / "release-notes").glob("*.md")):
        m = NAME.match(path.name)
        if not m:
            continue
        year, mon, day, emon, eday, kind = m.groups()
        start = f"{year}-{mon}-{day}"
        end_year = year if (emon, eday) >= (mon, day) else str(int(year) + 1)
        text = path.read_text(encoding="utf-8")
        title = next((ln[2:].strip() for ln in text.splitlines() if ln.startswith("# ")), path.stem)
        rev = re.search(r"Revision (\d+(?:\.\d+)*)", text)
        out.append({"id": path.stem, "weekStart": start, "weekEnd": f"{end_year}-{emon}-{eday}", "kind": kind,
                    "title": title, "revision": rev.group(1) if rev else "", "markdown": text,
                    "publishedAt": "", "updatedAt": ""})
    return sorted(out, key=lambda n: (n["weekStart"], n["kind"] == "executive"), reverse=True)


def _who(request: Request) -> tuple[str, dict]:
    who = request.query_params.get("as") or request.cookies.get("as") or "member"
    return who, PEOPLE.get(who, PEOPLE["member"])


def _state(request: Request) -> str:
    return request.query_params.get("state") or request.cookies.get("state") or ""


def build() -> FastAPI:
    app = FastAPI()
    settings = Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM",
                        ui_look=True, ui_popups=True, ui_header=True, ui_grids=True)

    @app.get("/", response_class=HTMLResponse)
    def page(request: Request):
        resp = HTMLResponse(render_page(PAGE, settings))
        # The page's own requests carry no query, so the choice rides a cookie.
        resp.set_cookie("as", request.query_params.get("as") or "member")
        resp.set_cookie("state", request.query_params.get("state") or "")
        return resp

    @app.get("/healthz")
    def healthz():
        return {"version": "preview", "environment": "dev", "releaseTag": None}

    @app.get("/api/portal/me")
    def me(request: Request):
        _, p = _who(request)
        return {**p, "email": p["userName"] + "@example.com", "training": False,
                "chapter": "Riverside Business Mentors",
                "links": {"docs": "https://docs.example.com/", "trainingCenter": "/courses/", "mySettings": None}}

    @app.get("/api/portal/preferences/{key}")
    def pref(key: str):
        return {"key": key, "value": None, "stored": True}

    @app.get("/api/help/state")
    def help_state():
        return {"available": False, "words": "The help assistant is not part of this local copy."}

    @app.get("/reporting/api/state")
    def report_state():
        return {"reports": True, "myReports": True, "detail": False}

    @app.get("/reporting/api/release-notes")
    def listing(request: Request):
        who, p = _who(request)
        technical = notes.may_read_technical(Settings(), p)
        state = _state(request)
        if state == "off":
            raise HTTPException(404, "Not found.")
        if state == "failed":
            raise HTTPException(503, notes.FAILED)
        if state in ("unconnected", "older"):
            words = notes.UNCONNECTED if state == "unconnected" else notes.OLDER
            return {"state": state, "words": words, "weeks": [], "technical": technical}
        listed = [] if state == "empty" else _drafts()
        return {"state": "ready", "words": "", "weeks": notes.weeks(listed, technical), "technical": technical}

    @app.get("/reporting/api/release-notes/{note_id}")
    def one(note_id: str, request: Request):
        _, p = _who(request)
        found = notes.find(_drafts(), note_id, notes.may_read_technical(Settings(), p))
        if found is None:
            raise HTTPException(404, notes.NOT_FOUND)
        return {"note": notes.page(found)}

    app.mount("/shared", StaticFiles(directory=str(ROOT / "frontend/shared")), name="shared")
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("Help with Release notes (local copy):")
    for q, text in (("?as=member&open=1", "an ordinary member"), ("?as=system&open=1", "a System Management Team member"),
                    ("?state=unconnected&open=1", "a chapter not connected"), ("?state=failed&open=1", "a failed read")):
        print(f"  {base}/{q}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
