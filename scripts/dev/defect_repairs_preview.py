"""A local copy of the central system's Reports tab with the verification and
repair of defects (prds/170-defect-resolution-plan.md, task 2), for reading and
trying on screen.

It runs the real application with ``CENTRAL_SERVICES`` and
``DEFECT_VERIFICATION`` on, as the central system alone, with everything in
memory: no database, no CRM, no sign-in, no email, and no call to Claude. The
chapters, the people, the reports and every finding are invented. Everything is
forgotten when it stops.

The bar at the top changes who you are and plays the program: *Let the program
work* takes the next waiting run through the program's own addresses' rules and
answers it with an invented result. Repairs are given out here, although on a
real system they wait for task 5's switch. Start it from the repository root::

    uv run python scripts/dev/defect_repairs_preview.py [--port 9170]
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import os
import re
import struct
import sys
import time
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from fastapi import Request  # noqa: E402  (module level: the routes' annotations are read from here)

PORT = 9170
#: key: (chapter, user id, user name, name, roles)
PEOPLE = {"dana": ("riverside", "u-dana", "dana.developer", "Dana Developer", ["support", "developer"]),
          "sam": ("riverside", "u-sam", "sam.support", "Sam Support", ["support"]),
          "ada": ("riverside", "u-ada", "ada.morgan", "Ada Morgan", ["administrator"]),
          "mia": ("lakeside", "u-mia", "mia.member", "Mia Member", [])}
WORDS = {"dana": "Dana Developer, who is on the support team and approves plans and repairs",
         "sam": "Sam Support, on the support team, who confirms reports and releases the full report",
         "ada": "Ada Morgan, an administrator, who sees no report",
         "mia": "Mia Member, who reported some of these and sees none of the work on them"}
CHAPTERS = (("riverside", "Riverside Business Mentors", "RBM"), ("lakeside", "Lakeside Mentors", "LSM"))


def picture(rows: int) -> str:
    """A plain drawing of a list with ``rows`` rows, as a data address."""
    w, h = 640, 240
    lines = []
    for y in range(h):
        row = bytearray([245, 247, 250] * w)
        if y < 34:
            row = bytearray([23, 59, 96] * w)
        elif (y - 44) % 32 < 18 and (y - 44) // 32 < rows and y >= 44:
            for x in range(24 * 3, (300 + 40 * ((y - 44) // 32 % 3)) * 3):
                row[x] = 190
        lines.append(b"\x00" + bytes(row))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(b"".join(lines))) + chunk(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(png).decode()


PLAN = {
    "first": ["It changes nothing about who can see or do what."],
    "cause": "Verified, by reading the code and by seeing the refusal: the list of partners asks the CRM for 500 rows at once. "
             "The CRM refuses more than 200 in one request, and the page shows the refusal as an empty list.",
    "files": [{"path": "sessions/service.py", "why": "link_options asks for 500 rows; it will ask for 200 at a time until it has them all"},
              {"path": "tests/test_sessions_service.py", "why": "the test below"}],
    "notice": "The list of partners on a client's Details tab shows its choices again.",
    "test": "A test whose stand-in for the CRM refuses more than 200 rows, as the real one does. It fails today because the list comes back empty.",
    "risks": "Every list of choices on the Details tab uses this code, in Client, Partner and Funder Management.", "cost": 7.5}
FOUND = {
    "result": "reproduced", "confidence": "verified", "confidenceWhy": "The same refusal was seen twice, as a training mentor.",
    "did": "Read the report and the code at version 0.525.1 and now.\nOpened a client as a training member in the Mentor Team, in a local copy of the application.\nOpened the Details tab and pressed Edit.",
    "saw": "The list of partners was empty. The request behind it was answered 403: \"Max size should not exceed 200. Use offset and limit.\"",
    "testedVersion": "0.525.1", "suggestedStatus": "confirmed", "testRecords": ["Test 170 A, a client engagement with no sessions"],
    "notVerified": "The local copy has no email or calendar, so their part of the page was not looked at.", "plan": PLAN}
PATCH = '''diff --git a/sessions/service.py b/sessions/service.py
--- a/sessions/service.py
+++ b/sessions/service.py
@@ -410,7 +410,10 @@ async def link_options(client, entity):
-    found = await client.list(entity, max_size=500)
-    return [{"id": r["id"], "name": r["name"]} for r in found]
+    found, page = [], None
+    while page is None or len(page) == PAGE:
+        page = await client.list(entity, max_size=PAGE, offset=len(found))
+        found += page
+    return [{"id": r["id"], "name": r["name"]} for r in found]
'''


def repaired(n: int) -> dict:
    return {
        "branch": "fix/170-partner-list", "commit": f"{n:x}".rjust(2, "0") * 20, "patch": PATCH,
        "changed": "The list asks for 200 rows at a time until it has them all.",
        "files": [{"path": "sessions/service.py", "why": "the repair"}, {"path": "tests/test_sessions_service.py", "why": "the new test"},
                  {"path": "tests/fakes.py", "why": "the stand-in for the CRM now refuses what the CRM refuses"}],
        "commits": ["fix(sessions): the lists of choices load 200 rows at a time"], "notice": PLAN["notice"],
        "test": {"name": "tests/test_sessions_service.py::test_link_options_reads_every_page",
                 "before": "E   AssertionError: assert [] == ['P001', 'P002', 'P003', ...]\n1 failed in 0.41s", "after": "1 passed in 0.38s"},
        "suite": {"passed": 9412, "failed": 0, "skipped": 31}, "reproduction": "The same steps now show all 214 partners.",
        "confidence": "verified", "confidenceWhy": "Seen in the local copy, wide and narrow.",
        "pictures": [{"moment": "before", "label": "The list of partners is empty", "data": picture(0)},
                     {"moment": "after", "label": "The list of partners shows its rows", "data": picture(6)}]}


REPORTS = (     # title, status, days ago, happened
    ("The list of partners is empty", "confirmed", 2, "I opened the Details tab for Hazel Ortega of Maple Street Bakery and the list of partners had nothing in it. I called her on 216.555.0123 to check."),
    ("Saving a session loses the notes", "confirmed", 3, "I typed the notes for Hazel Ortega, pressed Save and they were gone.\nName\tPhone\nHazel Ortega\t216 555 0123"),
    ("The page stays blank after signing in", "new", 1, "Nothing shows, only the blue bar."),
    ("The calendar shows the wrong day", "new", 1, "A session of Friday stands on Thursday. My name is ravindra and I am in the Pacific time zone."),
    ("The export has the wrong columns", "confirmed", 5, "The file has the columns of another list."),
    ("An email was sent twice", "new", 4, "hazel.ortega@example.com got the same email two times."),
    ("The search finds nothing", "new", 6, "I searched for Maple Street Bakery and got no rows."),
    ("The <b>title</b> of a report with <img src=x onerror=alert(1)> in it", "confirmed", 2, "<script>document.title = 'broken'</script> This text only looks like code."),
    ("Filters forget their choices", "fixed", 20, "They were empty the next day."),
    ("The menu covers the Save button", "new", 0, "On a small screen I cannot press Save."),
)


async def seed(chapters, people, held, defects) -> dict[str, dict]:
    from central import reports
    from central import service as chapters_service
    from central.repairs import service
    from core.config import get_settings

    listed = {}
    for short, name, abbreviation in CHAPTERS:
        c = await chapters_service.add_chapter(chapters, {"name": name, "abbreviation": abbreviation}, "Ada Morgan")
        _, code, _ = await chapters_service.issue_code(chapters, c["id"], "Ada Morgan")
        await chapters_service.enroll(chapters, {"code": code}, {"x-cbm-version": "0.525.1"})
        listed[short] = c
    who = {}
    for k, (chapter, uid, user, name, roles) in PEOPLE.items():
        c = listed[chapter]
        await people.seen(c["id"], uid, user, name, f"{user}@example.org")
        await people.set_roles(c["id"], uid, roles, by="Ada Morgan")
        who[k] = {"chapterId": c["id"], "userId": uid, "name": name, "chapterName": c["name"], "roles": roles}
    now = datetime.now(timezone.utc)
    rows = []
    for i, (title, status, days, happened) in enumerate(REPORTS):
        answer = await reports.receive(held, listed["lakeside"], {
            "reportId": f"r{i}", "kind": "problem", "title": title, "trying": "My usual work.", "happened": happened,
            "expected": "It works.", "urgency": "slows", "screenshot": picture(3),
            "reporter": {"userId": "u-mia", "userName": "mia.member", "name": "Mia Member", "email": "mia.member@example.org"},
            "context": {"app": "Client Management", "page": "/mentorsessions/?record=65a1b2c3d4e5f6a7b&tab=details", "version": "0.525.1",
                        "state": {"tab": "Details", "selected": "Maple Street Bakery", "fields": [{"label": "Client", "value": "Maple Street Bakery"},
                                                                                                   {"label": "Session notes", "value": "Hazel wants to hire"}]},
                        "failures": [{"kind": "http", "method": "GET", "url": "/api/mentorsessions/options/65a1b2c3d4e5f6a7b", "status": 403,
                                      "message": "Max size should not exceed 200. Use offset and limit."}],
                        "bodies": [{"url": "/api/mentorsessions/records/65a1b2c3d4e5f6a7b", "method": "GET", "status": 200,
                                    "received": '{"name":"Maple Street Bakery","contact":"Hazel Ortega","phone":"2165550123","sessions":12}'}]},
        }, now=now - timedelta(days=days))
        row = next(r for r in held.rows.values() if r["reference"] == answer["reference"])
        row.update(status=status, summary="" if status == "new" else title if "<" not in title else "A title with code in it")
        rows.append(row)
    await reports.receive(held, listed["riverside"], {
        "reportId": "idea", "kind": "idea", "title": "Show the chapter's logo on the home page",
        "reporter": {"userId": "u-sam", "name": "Sam Support"}, "context": {"app": "Home"}}, now=now - timedelta(days=2))

    await service.issue_key(defects, people)
    clock = [now.replace(day=1, hour=0, minute=5) if now.day < 3 else now - timedelta(days=1)]

    def tick() -> datetime:
        clock[0] += timedelta(minutes=1)
        return clock[0]

    async def verified(i: int, cost: float, **change) -> None:
        await service.arrived(defects, people, rows[i], tick())
        await answered(cost, **change)

    async def answered(cost: float, **change) -> None:
        work = (await service.take(defects, people, held, {}, get_settings(), tick()))["work"]
        body = {**FOUND, **change, "lease": work["lease"], "cost": cost}
        await service.findings(defects, people, held, work["runId"], body, tick())

    async def repair(n: int, cost: float) -> None:
        work = (await service.take(defects, people, held, {}, get_settings(), tick()))["work"]
        await service.repaired(defects, people, held, work["runId"], {**repaired(n), "lease": work["lease"], "cost": cost}, tick())

    none = {"plan": None}
    # A plan that waits: the second version, after a return.
    await verified(0, 3.1, plan={**PLAN, "cause": "Inferred: the list asks for too many rows."})
    await service.decide_plan(defects, people, rows[0], who["dana"],
                              {"decision": "return", "version": 1, "comment": "Please see the refusal itself before you name the cause."}, tick())
    await answered(2.4)
    # A finished repair that waits.
    await verified(1, 3.6)
    await service.decide_plan(defects, people, rows[1], who["dana"], {"decision": "approve", "version": 1}, tick())
    await repair(0xA1, 5.6)
    # A plan whose report nobody has confirmed yet; the full report asked for; and the other results.
    await verified(2, 2.9)
    await verified(3, 1.2, result="needs_full", **none, missing="The screenshot: the words name a day, and the day shown is only in the picture.",
                   saw="The report does not say which page it was.", suggestedStatus="", testRecords=[])
    await verified(4, 2.3, result="not_reproduced", **none, saw="The file had the right columns each time.", suggestedStatus="needs_info",
                   confidence="partly", question="Which list did you have open when you pressed Download?")
    await verified(5, 0.9, result="duplicate", **none, duplicateOf=rows[1]["reference"], suggestedStatus="duplicate", confidence="uncertain")
    await verified(6, 0.7, result="already_fixed", **none, fixedIn="0.527.0", suggestedStatus="fixed")
    await verified(7, 2.2, did="<b>Opened</b> the page.", plan={**PLAN, "cause": "<img src=x onerror=alert(2)> is shown as text."})
    for i in (9,):
        await service.arrived(defects, people, rows[i], now)
    await defects.heard(now, "1.0")
    return listed


def build():
    os.environ.update(SESSION_SECRET="local-preview-only", CENTRAL_SERVICES="true", DEFECT_VERIFICATION="true",
                      ORGANIZATION_NAME="Riverside Business Mentors", ORGANIZATION_ABBREVIATION="RBM",
                      UI_LOOK="true", UI_POPUPS="true", UI_HEADER="true", UI_GRIDS="true", FILTER_SEVERAL="true",
                      CENTRAL_ONLY="true", ESPO_DRY_RUN="true", DATABASE_URL="")
    from fastapi.responses import HTMLResponse, RedirectResponse, Response

    from central import access
    from central import store as central_store
    from central.repairs import service
    from central.repairs import store as repair_store
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request
    from tests.central_fakes import MemoryChapterStore, MemoryPeopleStore, MemoryReportStore

    get_settings.cache_clear()
    service.repairs_on = lambda settings: True
    here: dict = {}

    async def again() -> None:
        made = MemoryChapterStore(), MemoryPeopleStore(), MemoryReportStore(), repair_store.MemoryDefectStore()
        central_store.use(made[0])
        central_store.use_people(made[1])
        central_store.use_reports(made[2])
        repair_store.use(made[3])
        here.update(await seed(*made), people=made[1], reports=made[2], defects=made[3], n=0xB0)

    asyncio.run(again())
    app = create_app([info_request.SPEC])

    @app.get("/central/dev/as/{who}")
    async def dev_as(who: str, request: Request):
        chapter, uid, user, name, _ = PEOPLE[who]
        now = time.time()
        request.session[access.SESSION_KEY] = {
            "chapterId": here[chapter]["id"], "userId": uid, "userName": user, "name": name,
            "email": f"{user}@example.org", "chapterName": here[chapter]["name"], "signedInAt": now, "endsAt": now + 8 * 3600}
        return RedirectResponse("/central/?" + (request.url.query or "view=reports"), status_code=303)

    @app.get("/central/dev/work")
    async def dev_work(request: Request):
        """The program's next run, answered with an invented result."""
        d, p, r = here["defects"], here["people"], here["reports"]
        await d.heard(service._now(), "1.0")
        work = (await service.take(d, p, r, {}, get_settings()))["work"]
        if work and work["kind"] == "repair":
            here["n"] += 1
            await service.repaired(d, p, r, work["runId"], {**repaired(here["n"]), "lease": work["lease"], "cost": 8.4})
        elif work:
            await service.findings(d, p, r, work["runId"], {**FOUND, "lease": work["lease"], "cost": 2.6})
        return RedirectResponse("/central/?" + (request.url.query or "view=reports"), status_code=303)

    @app.get("/central/dev/again")
    async def dev_again():
        await again()
        return RedirectResponse("/central/dev/", status_code=303)

    @app.get("/central/dev/")
    async def dev_start():
        rows = "".join(f"<li><a href='/central/dev/as/{k}'>Open the reports as {v}</a></li>" for k, v in WORDS.items())
        return HTMLResponse("<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>Verification and repair: local copy</title>"
                            "<meta name='viewport' content='width=device-width, initial-scale=1'></head>"
                            "<body style='font:16px/1.6 system-ui;margin:2rem'><h1>Verification and repair of defects: local copy</h1>"
                            f"<ul>{rows}<li><a href='/central/dev/again'>Start again, with every report as it was</a></li></ul>"
                            "<p>Everything here is invented and kept in memory. Nothing reaches a live system, and Claude is not called.</p>"
                            "</body></html>")

    for _ in range(4):       # ahead of the static mount at /central, which would answer first
        app.router.routes.insert(0, app.router.routes.pop())

    @app.middleware("http")
    async def bar(request: Request, call_next):
        """Who you are, and the program's part, over the real page."""
        answer = await call_next(request)
        if request.url.path != "/central/" or answer.status_code != 200:
            return answer
        page = b"".join([part async for part in answer.body_iterator]).decode()

        def link(to: str, words: str) -> str:
            return f"<a href='#' onclick=\"location.href='/central/dev/{to}'+location.search;return false\">{words}</a>"
        strip = ("<div style='padding:.4rem 1.6rem;background:#fff;border-bottom:1px solid #d7dce2;font:14px system-ui'>Local copy. Become: "
                 + " · ".join(link("as/" + k, PEOPLE[k][3]) for k in PEOPLE) + " · " + link("work", "Let the program work")
                 + " · <a href='/central/dev/'>Start page</a></div>")
        return Response(re.sub(r"<body[^>]*>", lambda m: m.group(0) + strip, page, count=1), media_type="text/html")
    return app


if __name__ == "__main__":
    import uvicorn

    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=PORT)
    port = ap.parse_args().port
    print(f"Verification and repair: http://localhost:{port}/central/dev/", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=port, log_level="warning")
