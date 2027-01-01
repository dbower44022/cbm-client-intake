"""A local copy of the central system's Email templates tab
(prds/179-review-email-templates-plan.md, task 4), for reading and trying on
screen.

It runs the real application with ``CENTRAL_SERVICES`` and
``CENTRAL_TEMPLATES`` on, as the central system alone, with everything in
memory: no database, no CRM, no sign-in, no email. The chapters, the people and
their words are invented; the starting templates are the real ones, loaded as
``scripts/import_templates_to_central.py`` loads them. Everything is forgotten
when it stops.

The bar at the top changes who you are: Ana Author and Rey Reviewer hold the
Marketing role and come from two chapters, Ada Morgan is an administrator
without it. Start it from the repository root::

    uv run python scripts/dev/central_templates_preview.py [--port 9179]
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from fastapi import Request  # noqa: E402  (module level: the routes' annotations are read from here)

PORT = 9179
#: key: (chapter, user id, user name, name, roles)
PEOPLE = {"ana": ("riverside", "u-ana", "ana.author", "Ana Author", ["marketing"]),
          "rey": ("lakeside", "u-rey", "rey.reviewer", "Rey Reviewer", ["marketing"]),
          "ada": ("riverside", "u-ada", "ada.morgan", "Ada Morgan", ["administrator"])}
WORDS = {"ana": "Ana Author, who wrote the drafts", "rey": "Rey Reviewer, who approves or returns",
         "ada": "Ada Morgan, an administrator without the Marketing role"}
CHAPTERS = (("riverside", "Riverside Business Mentors", "RBM"), ("lakeside", "Lakeside Mentors", "LSM"),
            ("summit", "Summit Valley Business Mentors", "SVBM"), ("harbor", "Harbor City Mentors", "HCM"))
PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
       b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 400 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
       b"4 0 obj<</Length 62>>stream\nBT /F1 18 Tf 40 120 Td (First meeting checklist, invented) Tj ET\nendstream endobj\n"
       b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n")


async def seed(chapters, people, stores) -> dict[str, dict]:
    """The chapters, the people, and a template in each state."""
    import base64

    from central import service as chapters_service
    from central.bootstrap import CONSOLE
    from central.templates import service, starting
    from central.templates.library import Library
    from comms import template_review as review

    listed = {}
    for short, name, abbreviation in CHAPTERS:
        c = await chapters_service.add_chapter(chapters, {"name": name, "abbreviation": abbreviation}, "Ada Morgan")
        _, code, _ = await chapters_service.issue_code(chapters, c["id"], "Ada Morgan")
        await chapters_service.enroll(chapters, {"code": code}, {})
        listed[short] = c
    for chapter, uid, user, name, roles in PEOPLE.values():
        await people.seen(listed[chapter]["id"], uid, user, name, f"{user}@example.org")
        await people.set_roles(listed[chapter]["id"], uid, roles, by="Ada Morgan")
    who = {}
    for k in ("ana", "rey"):
        chapter, uid, _, name, _ = PEOPLE[k]
        c = listed[chapter]
        who[k] = service.person({"chapterId": c["id"], "userId": uid}, f"{name} ({c['name']})")
    ana, rey, s = who["ana"], who["rey"], service.SharedRules("InfoRequestReply")
    every = await chapters.list()

    async def start(name="", subject="", body="", category="Engagement", template_id="") -> str:
        lib = Library(stores.library, ana.name)
        mark = ""
        if template_id:
            mark = (await review.page(lib, stores.drafts, ana, s, template_id=template_id))["mark"]
        sent = {k: v for k, v in (("name", name), ("subject", subject), ("body", body)) if v}
        if not template_id:
            sent["categoryId"] = category
        return (await review.start(lib, stores.drafts, ana, s, template_id=template_id, shown_mark=mark, fields=sent)).draft["id"]

    async def sent(draft_id: str) -> int:
        d = await stores.drafts.get(draft_id)
        await review.send(stores.drafts, ana, s, draft_id, version=d["version"])
        return d["version"]

    async def approved(draft_id: str) -> int:
        v = await sent(draft_id)
        await review.approve(stores.drafts, stores.talk, rey, s, draft_id, version=v)
        return v

    async def released(draft_id: str) -> str:
        v = await approved(draft_id)
        done = await service.release(Library(stores.library, rey.name), stores, rey, s, every, draft_id, version=v)
        return done.draft["template_id"]

    hello = "<p>Hello {Person.firstName},</p>"
    d = await start("Client welcome", "Welcome to [[orgName]]",
                    hello + "<p>Thank you for asking [[orgName]] for a mentor. We will write to you within a week.</p>")
    await review.add_file(Library(stores.library, ana.name), stores.drafts, ana, d, version=1,
                          filename="First meeting checklist.pdf", content_type="application/pdf",
                          data_base64=base64.b64encode(PDF).decode())
    welcome = await released(d)
    await released(await start(template_id=welcome, subject="Welcome to [[orgName]], {Person.firstName}"))
    follow = await released(await start("Session follow-up", "Thank you for meeting with me",
                                        hello + "<p>Thank you for your time today.</p>"))
    intro = await released(await start("Partner introduction", "Working with [[orgAbbr]]",
                                       hello + "<p>[[orgName]] would like to work with {Person.accountName}.</p>", "Partner"))
    now = datetime.now(timezone.utc)
    await service.set_local(stores.library, listed["lakeside"]["id"],
                            [{"id": welcome, "madeAt": (now - timedelta(days=12)).isoformat()}])
    await service.set_local(stores.library, listed["harbor"]["id"], [
        {"id": welcome, "madeAt": (now - timedelta(days=3)).isoformat()},
        {"id": intro, "madeAt": (now - timedelta(days=40)).isoformat()}])
    # In review, with a Discussion.
    d = await start(template_id=follow, body=hello + "<p>Thank you for your time today. Here is what we agreed.</p>")
    await sent(d)
    for text, dealt in (("Please name the next step, so the client knows who writes first.", False),
                        ("“Thank you for your time today” is right for a first meeting too.", True)):
        await review.comment(stores.drafts, stores.talk, rey, d, version=1, text=text)
        if dealt:
            last = (await stores.talk.list(d, ""))[-1]
            await review.deal(stores.drafts, stores.talk, ana, last["id"], dealt=True)
    # Approved, and naming a chapter in plain words: its release is stopped.
    await approved(await start("Workshop invitation", "Join the next workshop of Riverside Business Mentors",
                               hello + "<p>Our next workshop is about pricing.</p>", "Marketing"))
    # Returned, and a draft.
    d = await start("Year-end thank you", "Thank you", hello + "<p>Thank you for a good year.</p>", "Sponsor")
    await sent(d)
    await review.give_back(stores.drafts, rey, s, d, version=1, comment="Please say what their support made possible.")
    await start(template_id=intro, subject="Working with [[orgName]]")
    await service.load_starting(stores, starting.templates(), s, CONSOLE, apply=True)
    return listed


def build():
    os.environ.update(SESSION_SECRET="local-preview-only", CENTRAL_SERVICES="true", CENTRAL_TEMPLATES="true",
                      ORGANIZATION_NAME="Riverside Business Mentors", ORGANIZATION_ABBREVIATION="RBM",
                      UI_LOOK="true", UI_POPUPS="true", UI_HEADER="true", UI_GRIDS="true", FILTER_SEVERAL="true",
                      CENTRAL_ONLY="true", ESPO_DRY_RUN="true", DATABASE_URL="")
    from fastapi.responses import HTMLResponse, RedirectResponse, Response

    from central import access
    from central import store as central_store
    from central.templates import store as template_store
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request
    from tests.central_fakes import MemoryChapterStore, MemoryPeopleStore

    get_settings.cache_clear()
    here: dict[str, dict] = {}

    async def again() -> None:
        chapters, people, stores = MemoryChapterStore(), MemoryPeopleStore(), template_store.memory_stores()
        central_store.use(chapters)
        central_store.use_people(people)
        template_store.use(stores)
        here.update(await seed(chapters, people, stores))

    asyncio.run(again())
    app = create_app([info_request.SPEC])

    @app.get("/central/dev/as/{who}")
    async def dev_as(who: str, request: Request):
        chapter, uid, user, name, _ = PEOPLE[who]
        now = time.time()
        request.session[access.SESSION_KEY] = {
            "chapterId": here[chapter]["id"], "userId": uid, "userName": user, "name": name,
            "email": f"{user}@example.org", "chapterName": here[chapter]["name"], "signedInAt": now, "endsAt": now + 8 * 3600}
        request.session["dev_who"] = who
        return RedirectResponse("/central/?" + (request.url.query or "view=templates"), status_code=303)

    @app.get("/central/dev/")
    async def dev_start():
        rows = "".join(f"<li><a href='/central/dev/as/{k}'>Open Email templates as {v}</a></li>" for k, v in WORDS.items())
        return HTMLResponse("<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>Shared email templates: local copy</title>"
                            "<meta name='viewport' content='width=device-width, initial-scale=1'></head>"
                            "<body style='font:16px/1.6 system-ui;margin:2rem'><h1>Shared email templates: local copy</h1>"
                            f"<ul>{rows}<li><a href='/central/dev/again'>Start again, with every template as it was</a></li></ul>"
                            "<p>Everything here is invented and kept in memory. Nothing reaches a live system.</p></body></html>")

    @app.get("/central/dev/again")
    async def dev_again():
        await again()
        return RedirectResponse("/central/dev/", status_code=303)

    for _ in range(3):       # ahead of the static mount at /central, which would answer first
        app.router.routes.insert(0, app.router.routes.pop())

    @app.middleware("http")
    async def bar(request: Request, call_next):
        """Who you are, and a way to be someone else, over the real page."""
        answer = await call_next(request)
        if request.url.path != "/central/" or answer.status_code != 200:
            return answer
        page = b"".join([part async for part in answer.body_iterator]).decode()
        links = " · ".join(
            f"<a href='#' onclick=\"location.href='/central/dev/as/{k}'+location.search;return false\">{PEOPLE[k][3]}</a>" for k in PEOPLE)
        strip = (f"<div style='padding:.4rem 1.6rem;background:#fff;border-bottom:1px solid #d7dce2;font:14px system-ui'>"
                 f"Local copy. Become: {links} · <a href='/central/dev/'>Start page</a></div>")
        return Response(page.replace("<body>", "<body>" + strip, 1) if "<body>" in page else
                        page.replace("<main", strip + "<main", 1), media_type="text/html")
    return app


if __name__ == "__main__":
    import uvicorn

    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=PORT)
    port = ap.parse_args().port
    print(f"Email templates: http://localhost:{port}/central/dev/", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=port, log_level="warning")
