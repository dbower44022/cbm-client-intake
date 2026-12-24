"""A local copy of an application with two central systems, Production and
Testing (#169, prds/169-central-modes-plan.md).

**The report form, My reports, the menu and the Reminders** (task 2)::

    uv run python scripts/dev/central_modes_preview.py

and open the first page it prints. Two real central systems run, each with
made-up reports in memory: the test copy, which is the application itself, and
production, a second program on the next port, stopped with this one. Only the
sign-in and the CRM are stand-ins. That first page switches the person, stops
either central system answering, and switches ``CENTRAL_MODES`` off, which is
what every chapter sees. No database, and no live system is touched.

**System Settings and the Feature readiness card** (task 1), with the same
command and an EMPTY throwaway Postgres, which is migrated here::

    TEST_DATABASE_URL=postgresql://… uv run python scripts/dev/central_modes_preview.py

There the two central systems are stubs inside this program
(``https://test.example.org`` and ``https://production.example.org``) that
accept any enrollment code. ``/preview/down/production`` and
``/preview/down/test`` stop a stub answering, ``/preview/up`` brings both
back, and ``/preview/report/production`` saves a report for production.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse, RedirectResponse  # noqa: E402

PORT = 9169
TEST, PRODUCTION_URL = "https://test.example.org", "https://production.example.org"
ADMIN = {"userId": "u-ada", "userName": "ada.admin", "name": "Ada Admin", "isAdmin": True, "token": "t",
         "teams": [], "roles": [], "email": "ada.admin@example.org"}


def build_settings(database_url: str):
    from core.crypto import SecretCipher

    os.environ.update(DATABASE_URL=database_url, SESSION_SECRET="local-preview-only", SETUP_ENABLED="true",
                      APP_ENCRYPTION_KEY=SecretCipher.generate_key(), ESPO_DRY_RUN="true",
                      SETTINGS_AREAS="true", CENTRAL_SERVICES="true", CENTRAL_REPORTING="true",
                      CENTRAL_SERVICES_URL=TEST, UI_LOOK="true", UI_POPUPS="true", UI_HEADER="true",
                      UI_GRIDS="true", SESSION_COOKIE_SECURE="false")
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, check=True)

    import httpx

    from central import contract
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request
    from reporting import delivery, service
    from reporting.store import CONNECTIONS, queue_store

    get_settings.cache_clear()
    down: set[str] = set()

    def answer(request: httpx.Request) -> httpx.Response:
        host = f"https://{request.url.host}"
        if host in down or host not in (TEST, PRODUCTION_URL):
            raise httpx.ConnectError("no such system in this preview", request=request)
        body = json.loads(request.content or b"{}")
        out = {"apiVersion": contract.API_VERSION, "reference": "PREVIEW1", "reportId": body.get("reportId", ""),
               "chapter": {"name": "Business Mentors Association", "status": "active"}, "reports": []}
        if request.url.path.endswith("/enroll"):
            out["token"] = f"preview-token-{request.url.host}"
        return httpx.Response(200, json=out)

    transport, post, send = httpx.MockTransport(answer), service._post, delivery._send

    async def _post(url, settings, token="", body=None, transport_=None, **_):
        return await post(url, settings, token=token, body=body, transport=transport)

    async def _send(settings, url, token, row, _transport):
        return await send(settings, url, token, row, transport)

    service._post, delivery._send = _post, _send
    import setup.router as setup_router

    setup_router.current_user = lambda request, key=None: ADMIN
    app = create_app([info_request.SPEC])

    @app.get("/preview/up")
    async def up():
        down.clear()
        return RedirectResponse("/setup/#readiness", status_code=303)

    @app.get("/preview/down/{which}")
    async def stop(which: str):
        down.add(PRODUCTION_URL if which == "production" else TEST)
        return RedirectResponse("/setup/#readiness", status_code=303)

    @app.get("/preview/report/{which}")
    async def report(which: str):
        saved = await delivery.capture(
            get_settings(), queue_store(get_settings()), ADMIN,
            {"kind": "problem", "title": "A preview report", "happened": "Nothing.", "urgency": "slows"},
            destination=CONNECTIONS[1] if which == "production" else CONNECTIONS[0])
        return saved

    # Ahead of the static mount at /, which would answer first.
    for _ in range(3):
        app.router.routes.insert(0, app.router.routes.pop())
    return app


# --- the report form and My reports, with two central systems in memory --------------------------

CHAPTER = {"name": "Business Mentors Association", "abbreviation": "BMA"}
PEOPLE = {
    "tess": {"userId": "u-tess", "userName": "tess.tester", "name": "Tess Tester", "isAdmin": False, "token": "t",
             "teams": ["Preview Team"], "roles": [], "email": "tess.tester@example.org"},
    "ada": ADMIN,
}
LOOK = dict(SESSION_SECRET="local-preview-only", SESSION_COOKIE_SECURE="false", DATABASE_URL="",
            SETTINGS_OVERRIDES="false", UI_LOOK="true", UI_POPUPS="true", UI_HEADER="true", UI_GRIDS="true",
            FILTER_SEVERAL="true", ANTHROPIC_API_KEY="")
#: Each system's made-up reports: whose, kind, title, summary, status, days ago, what support wrote.
MINE, OTHERS = "u-tess", "u-olive"
SEEDS = {
    "production": [
        (MINE, "problem", "The session form lost my notes", "Saving a session can lose its notes", "needs_info", 3,
         ("Which browser do you use?", True)),
        (MINE, "idea", "A map of our partners", "A map of a chapter's partners", "under_review", 12, None),
        (OTHERS, "problem", "Export stops", "The partner list export stops at 200 rows", "confirmed", 6, None),
        (OTHERS, "problem", "Calendar", "The events calendar shows the wrong week", "scheduled", 9, None),
        (OTHERS, "idea", "Bulk", "Send one email to several partners", "approved", 20, None)],
    "testing": [
        (MINE, "problem", "Practice: exercise 4 of the course", "Practice: the calendar in exercise 4", "confirmed", 1,
         ("Thank you, this practice report arrived.", False)),
        (MINE, "idea", "Practice: my first idea", "", "new", 5, None),
        (OTHERS, "problem", "Practice", "Practice: the partner list export stops", "confirmed", 2, None)],
}


async def _central(kind: str):
    """A central system's stores with its reports, and an enrollment code for
    the one chapter that uses both."""
    from central import service
    from central import store as central_store
    from tests.central_fakes import MemoryChapterStore, MemoryPeopleStore, MemoryReportStore

    chapters, people, reports = MemoryChapterStore(), MemoryPeopleStore(), MemoryReportStore()
    central_store.use(chapters)
    central_store.use_people(people)
    central_store.use_reports(reports)
    chapter = await service.add_chapter(chapters, CHAPTER, "Preview")
    other = await service.add_chapter(chapters, {"name": "Riverside Business Mentors", "abbreviation": "RBM"}, "Preview")
    now = datetime.now(timezone.utc).replace(microsecond=0)
    for n, (who, sort, title, summary, status, days, wrote) in enumerate(SEEDS[kind], 1):
        at = now - timedelta(days=days)
        rid = f"{kind}-{n}"
        await reports.add({
            "id": rid, "chapter_id": (chapter if who == MINE else other)["id"], "chapter_report_id": f"c-{rid}",
            "reference": f"{'9A' if kind == 'production' else '7E'}{n}C40B2", "kind": sort, "title": title,
            "trying": "Finish my notes after a meeting.", "happened": "The page went back to the list.",
            "expected": "My notes to be there.", "urgency": "slows", "reporter_user_id": who,
            "reporter_name": "Tess Tester" if who == MINE else "Olive Other", "status": status, "summary": summary,
            "target_date": (now + timedelta(days=11)).date() if status == "scheduled" else None,
            "filed_at": at, "received_at": at, "updated_at": at, "context": {}})
        if wrote:
            await reports.update(rid, {}, [{"id": f"m-{rid}", "report_id": rid, "kind": "message", "side": "support",
                                            "at": at + timedelta(hours=5), "text": wrote[0], "actor_name": "Support",
                                            "details": {"question": wrote[1]}}])
    for who in PEOPLE.values():
        await people.seen(chapter["id"], who["userId"], who["userName"], who["name"], who["email"])
    await people.set_roles(chapter["id"], ADMIN["userId"], ["administrator", "support"], "Preview")
    _, code, _ = await service.issue_code(chapters, chapter["id"], "Preview")
    return code


def build_production(port: int):
    """Production: the central system alone, as the real one runs."""
    os.environ.update(LOOK, ESPO_DRY_RUN="true", CENTRAL_SERVICES="true", CENTRAL_ONLY="true",
                      APP_BASE_URL=f"http://localhost:{port}", ORGANIZATION_NAME="Central services")
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request

    get_settings.cache_clear()
    code, app = asyncio.run(_central("production")), FastAPI()

    @app.get("/preview/code")
    async def its_code():
        return {"code": code}

    app.mount("/", create_app([info_request.SPEC]))
    return app


INDEX = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Local copy: Production and Testing</title><link rel="stylesheet" href="/shared/tokens.css"><style>body{padding:24px;font-size:16px}
li{margin:6px 0}b{color:#173b60}h1{font-size:32px}</style></head><body><h1>Local copy: Production and Testing</h1>
<p>You are <b>%(who)s</b>. The switch is <b>%(switch)s</b>. Not answering: <b>%(down)s</b>.</p>
<h3>Look at</h3><ul><li><a href="/">The home page</a>: the two entries under System Admin, and the Reminders</li>
<li><a href="/reporting/reports/">My reports</a>: press F1 there for Help, then Report a defect</li>
<li><a href="/reporting/open?system=production">Central services (Production)</a></li>
<li><a href="/reporting/open">Central services (Testing)</a>: the striped band</li></ul>
<h3>Be</h3><ul><li><a href="/as/tess">Tess Tester, a member</a></li><li><a href="/as/ada">Ada Admin, an administrator who is also in the support team</a></li></ul>
<h3>The central systems</h3><ul><li><a href="/preview/down/production">Production does not answer</a></li>
<li><a href="/preview/down/testing">Testing does not answer</a></li><li><a href="/preview/down/none">Both answer</a></li></ul>
<h3>The switch, CENTRAL_MODES</h3><ul><li><a href="/preview/switch/on">on</a></li><li><a href="/preview/switch/off">off, as in every chapter</a></li></ul>
</body></html>"""


def build(port: int):
    """The Association's application: a chapter, and its own test copy."""
    from core.crypto import SecretCipher

    test, production = f"http://127.0.0.1:{port}", f"http://localhost:{port + 1}"
    os.environ.update(LOOK, ESPO_DRY_RUN="false", ESPO_BASE_URL="http://127.0.0.1:9", ESPO_API_KEY="none",
                      APP_BASE_URL=test,
                      APP_ENCRYPTION_KEY=SecretCipher.generate_key(), HOME_V2="true", HOME_REMINDER_RULES="true",
                      CENTRAL_SERVICES="true", CENTRAL_REPORTING="true", CENTRAL_MODES="true",
                      CENTRAL_SERVICES_URL=test, CENTRAL_PRODUCTION_URL=production,
                      ORGANIZATION_NAME=CHAPTER["name"], ORGANIZATION_ABBREVIATION=CHAPTER["abbreviation"])

    import httpx

    import portal.router as portal
    import reporting.router as reporting
    from assignments import auth
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request
    from reporting import delivery, service
    from reporting import store as stores
    from tests.central_fakes import MemoryDismissals, MemoryLinkStore, MemoryQueue

    get_settings.cache_clear()
    settings, down = get_settings(), set()
    queue, links = MemoryQueue(), {c: MemoryLinkStore(c) for c in stores.CONNECTIONS}
    for c, link in links.items():
        stores.use(link, c)
    stores.use_queue(queue)
    stores.use_dismissals(MemoryDismissals())
    test_code = asyncio.run(_central("testing"))
    real = create_app([info_request.SPEC])

    # Either central system can be stopped from the first page.
    post, send = service._post, delivery._send

    def answering(url: str) -> None:
        if any(url.startswith(d) for d in down):
            raise httpx.ConnectError("stopped in this preview")

    async def _post(url, *a, **kw):
        answering(url)
        return await post(url, *a, **kw)

    async def _send(settings, url, *a):
        answering(url)
        return await send(settings, url, *a)

    service._post, delivery._send = _post, _send

    # The CRM's part: the sign-in stands, and a member has no clients.
    async def refresh(settings, user):
        return user

    async def none(*a, **kw):
        return []

    async def records(*a, **kw):
        return {"records": []}

    portal.refresh_membership = reporting.refresh_membership = auth.refresh_membership = refresh
    portal._attention_items, portal._member_records = none, records
    portal._home_sections = lambda user, settings: ["needs"]

    @real.get("/as/{person}")
    async def sign_in(person: str, request: Request):
        request.session.clear()
        auth.set_session(request, PEOPLE.get(person, PEOPLE["tess"]))
        return RedirectResponse("/preview", status_code=303)

    @real.get("/preview")
    async def index(request: Request):
        user = auth.current_user(request)
        names = {test: "Testing", production: "Production"}
        return HTMLResponse(INDEX % {"who": user["name"] if user else "nobody: choose a person below",
                                     "switch": "on" if settings.central_modes else "off",
                                     "down": ", ".join(names[d] for d in down) or "none"})

    @real.get("/preview/down/{which}")
    async def stop(which: str):
        down.clear()
        down.update({"production": {production}, "testing": {test}}.get(which, ()))
        return RedirectResponse("/preview", status_code=303)

    @real.get("/preview/switch/{state}")
    async def switch(state: str):
        settings.central_modes = state == "on"
        return RedirectResponse("/preview", status_code=303)

    # Ahead of the static mount at /, which would answer first.
    for _ in range(4):
        real.router.routes.insert(0, real.router.routes.pop())

    app, prefs = FastAPI(), {}

    @app.get("/api/portal/preferences/{key}")
    async def read(key: str):
        return {"key": key, "value": prefs.get(key)}

    @app.put("/api/portal/preferences/{key}")
    async def keep(key: str, request: Request):
        prefs[key] = (await request.json()).get("value")
        return {"key": key}

    app.mount("/", real)

    class Worker:
        """The worker's two parts: enroll at both, then send what waits."""

        async def enroll(self, production_code: str) -> None:
            await service.run_all(settings.model_copy(update={
                "central_enrollment_code": test_code, "central_production_enrollment_code": production_code}))

        async def send(self) -> None:
            while True:
                await asyncio.sleep(5)
                await delivery.deliver_all(settings, queue, every=True)

    return app, Worker()


def run_form(port: int) -> None:
    import uvicorn

    # Production stops with this program, whatever stops it.
    second = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--port", str(port + 1), "--production"],
                              cwd=ROOT, stdin=subprocess.PIPE)
    end = time.monotonic() + 60
    while True:
        if second.poll() is not None or time.monotonic() > end:
            raise SystemExit("The production central system of this preview did not start.")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port + 1}/preview/code", timeout=2) as answer:
                code = json.load(answer)["code"]
            break
        except OSError:
            time.sleep(0.2)
    app, worker = build(port)

    async def run() -> None:
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
        serving = asyncio.create_task(server.serve())
        while not server.started and not serving.done():
            await asyncio.sleep(0.05)
        await worker.enroll(code)
        print(f"Start here: http://127.0.0.1:{port}/as/tess", flush=True)
        sending = asyncio.create_task(worker.send())
        await serving
        sending.cancel()

    asyncio.run(run())


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=PORT, help="production takes the next one")
    parser.add_argument("--production", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.production:
        # The pipe from the first program closes however that program ends.
        threading.Thread(target=lambda: (sys.stdin.read(), os._exit(0)), daemon=True).start()
        uvicorn.run(build_production(args.port), host="127.0.0.1", port=args.port, log_level="warning")
        return
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        run_form(args.port)
        return
    app = build_settings(url)
    base = f"http://127.0.0.1:{args.port}"
    print(f"Settings:  {base}/setup/\nReadiness: {base}/setup/#readiness", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
