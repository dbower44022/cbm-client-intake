"""A local copy of a course page with a step picture, for reviewing (#145, task 2).

Serves the real ``courses/frontend/course.html`` and its assets, rendered by
``core.branding.render_page``, and answers the course page's calls for one
small demo course written to a folder of its own. No CRM, no database, no
sign-in: nothing here touches a live system.

The demo course (``prds/145-course-editor-plan.md``, CE8, D8):

- Step 1.1 has a picture, a small PNG drawn by this script: a mock page with
  a navy header, three list rows and a green button at the foot (no text in
  the picture, UI-34).
- Step 1.2 names a picture whose file is missing, so the course page keeps
  its description in place.

The picture route follows ``courses/router.course_picture``: only a picture
the course names is served, and a missing file answers 404.

Start it (from the repository root)::

    uv run python scripts/dev/course_picture_preview.py --folder /tmp/course-picture-demo

It prints its links; ``/preview`` lists them too. Add ``?ui=off`` to a link
for the page with every UI switch off, as Cleveland's production has them.
Ticks are kept in memory until the server stops.
"""
from __future__ import annotations

import argparse
import struct
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from core.branding import render_page  # noqa: E402
from core.config import Settings  # noqa: E402
from courses import render, service  # noqa: E402
from courses.catalog import load_course  # noqa: E402

PORT = 9145
CID = "picture-demo"
ME = {"id": "u0000000000000001", "name": "Pat Rivera"}
PROGRESS: dict[str, dict] = {}

PICTURE_ALT = ("The Client Administration page: a navy header across the top, three rows of "
               "engagements, and the green Save button at the foot")
MISSING_ALT = ("The engagement after saving: its Status reads *Assigned* and the mentor's name "
               "shows beside it")

COURSE_MD = f"""# A course with pictures

Last Updated: 12-19-26 02:00 · Revision 0.1 — see change log at the end.

A demo course for reviewing a step's picture on the course page.

## 1. Assign a client

### 1.1 Open Client Administration

- **Where:** Chrome, the Client Administration page.
- **Action:** open the first engagement in the list.
- **You should see:** the engagement list, with Save at the foot of the page.
- **Picture:** ![{PICTURE_ALT}](pictures/client-administration.png)
- **If not:** stop and tell your trainer exactly what you see.
- **What it does:** opens the engagement you will assign.

### 1.2 Save the assignment

- **Where:** Chrome, the engagement's page.
- **Action:** choose a mentor in Mentor. Press Save.
- **You should see:** the Status reads Assigned.
- **Picture:** ![{MISSING_ALT}](pictures/after-saving.png)
- **If not:** stop and tell your trainer exactly what you see.
- **What it does:** gives the client to the mentor.

**Checkpoint:** type the mentor's name shown on the engagement.

## Change log

| Rev | Date | Author | Change |
|---|---|---|---|
| 0.1 | 12-19-26 02:00 | Claude | Demo course for the picture preview. |
"""

COURSE_YAML = f"""id: {CID}
title: A course with pictures
minutes: 5
markdown: picture-demo.md
applications: [assignments]
teams: [Client Administration Team]
summary: A demo course for reviewing a step's picture.
"""


def _png(width: int, height: int, pixel) -> bytes:
    """A PNG from ``pixel(x, y) -> (r, g, b)``, written with zlib alone."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            raw.extend(pixel(x, y))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    head = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def _mock_page(x: int, y: int) -> tuple[int, int, int]:
    """A mock application page, 640 by 360: a navy header, three list rows
    with grey text bars, and a green button at the foot. No text (UI-34)."""
    navy, white, line, bar, green = (0x1F, 0x3A, 0x5F), (255, 255, 255), (0xE3, 0xE8, 0xEF), \
        (0xC9, 0xD1, 0xDB), (0x2E, 0x7D, 0x32)
    if y < 56:
        return (0xF2, 0xB7, 0x05) if 24 <= x < 60 and 18 <= y < 38 else navy
    for top in (88, 148, 208):
        if top <= y < top + 48 and 24 <= x < 616:
            if y in (top, top + 47) or x in (24, 615):
                return line
            if top + 16 <= y < top + 32 and (48 <= x < 260 or 300 <= x < 420 or 460 <= x < 560):
                return bar
            return white
    if 290 <= y < 326 and 496 <= x < 616:
        return green
    return (0xF7, 0xF9, 0xFC)


def write_course(folder: Path) -> None:
    """The demo course, written afresh: step 1.1's picture exists, step 1.2's
    does not."""
    (folder / "pictures").mkdir(parents=True, exist_ok=True)
    (folder / "picture-demo.md").write_text(COURSE_MD, encoding="utf-8")
    (folder / "course.yaml").write_text(COURSE_YAML, encoding="utf-8")
    (folder / "pictures" / "client-administration.png").write_bytes(_png(640, 360, _mock_page))
    (folder / "pictures" / "after-saving.png").unlink(missing_ok=True)


def _settings(ui: bool) -> Settings:
    extra = dict(ui_look=True, ui_popups=True, ui_header=True, ui_courses=True) if ui else {}
    return Settings(_env_file=None, organization_name="Riverside Business Mentors",
                    organization_abbreviation="RBM", training_system_url="https://training.example.org/",
                    **extra)


def build(folder: Path) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    course = load_course(folder)
    if course is None:
        raise SystemExit(f"The demo course in {folder} could not be read.")

    @app.get("/")
    def root():
        return RedirectResponse("/preview")

    @app.get("/preview")
    def preview():
        rows = "".join(f'<li><a href="{url}">{text}</a></li>' for url, text in _links(""))
        return HTMLResponse(
            "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>A course page with a picture</title>"
            "<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#111827}</style></head><body>"
            f"<h1>A course page with a picture</h1><ul>{rows}</ul>"
            f"<p>The demo course is in <code>{folder}</code>. Nothing here reaches a live system.</p>"
            "</body></html>")

    @app.get("/healthz")
    def healthz():
        return {"version": "preview", "environment": "dev", "releaseTag": None}

    @app.get("/api/portal/me")
    def me():
        return {"name": ME["name"], "userName": "pat.rivera", "email": "pat.rivera@example.com",
                "isAdmin": False, "teams": ["Client Administration Team"], "training": False,
                "chapter": "Riverside Business Mentors",
                "links": {"docs": "https://docs.example.com/", "trainingCenter": "/courses/", "mySettings": None}}

    @app.get("/api/portal/preferences/{key}")
    def get_pref(key: str):
        return {"key": key, "value": None, "stored": True}

    @app.put("/api/portal/preferences/{key}")
    def put_pref(key: str):
        return {"key": key, "value": None, "stored": True}

    @app.post("/api/client-errors")
    def client_errors():
        return {"ok": True}

    @app.get("/courses/{course_id}")
    def course_page(course_id: str, request: Request):
        ui = request.query_params.get("ui", "on") != "off"
        html = render_page((ROOT / "courses/frontend/course.html").read_text(encoding="utf-8"), _settings(ui))
        return HTMLResponse(html)

    @app.get("/api/courses/{course_id}")
    def course_api(course_id: str, request: Request):
        if course_id != CID:
            raise HTTPException(status_code=404, detail="That course is not in this preview.")
        return {**service.page(course, _settings(True)), "user": ME, "progress": PROGRESS,
                "completion": None, "notice": "",
                "help": {"available": False, "words": "Help is not offered on this local copy."}}

    @app.get("/api/courses/{course_id}/pictures/{name}")
    def course_picture(course_id: str, name: str):
        # As courses/router.course_picture: only a picture the course names.
        if course_id != CID or name not in render.pictures(course.doc):
            raise HTTPException(status_code=404, detail="That picture is not in this course.")
        pics = (folder / "pictures").resolve()
        path = (pics / name).resolve()
        if path.parent != pics or not path.is_file():
            raise HTTPException(status_code=404, detail="That picture is not in this course.")
        return FileResponse(path, media_type="image/png" if path.suffix.lower() == ".png" else "image/jpeg")

    @app.put("/api/courses/{course_id}/items/{key}")
    async def item(course_id: str, key: str, request: Request):
        body = await request.json()
        if body.get("done", True):
            PROGRESS[key] = {"answer": body.get("answer"), "at": "2026-12-19T07:00:00+00:00"}
        else:
            PROGRESS.pop(key, None)
        return {"saved": True}

    @app.post("/api/courses/{course_id}/help")
    def help_(course_id: str):
        return {"answered": False, "words": "Help is not offered on this local copy."}

    app.mount("/shared", StaticFiles(directory=str(ROOT / "frontend/shared")), name="shared")
    app.mount("/courses/assets", StaticFiles(directory=str(ROOT / "courses/frontend/assets")), name="assets")

    @app.middleware("http")
    async def fresh(request: Request, call_next):
        resp = await call_next(request)
        resp.headers["Cache-Control"] = "no-store"
        return resp

    return app


def _links(base: str) -> list[tuple[str, str]]:
    return [(f"{base}/courses/{CID}", "The course page: step 1.1 with its picture, step 1.2 with a missing one"),
            (f"{base}/courses/{CID}?ui=off", "The same page with every UI switch off, as production has them")]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--folder", default=str(Path(tempfile.gettempdir()) / "course-picture-demo"),
                        help="where the demo course is written")
    args = parser.parse_args()
    folder = Path(args.folder).resolve()
    write_course(folder)
    base = f"http://localhost:{args.port}"
    print("A course page with a picture:")
    print(f"  {base}/preview")
    for url, text in _links(base):
        print(f"  {url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(folder), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
