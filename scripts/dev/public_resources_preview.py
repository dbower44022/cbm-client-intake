"""A local copy of the public Resources page (#158, task 9), for looking at it
and trying it before it goes anywhere.

It is the real application and the real central system in one program, as
``resources_preview.py`` runs them, with a few more made-up public resources
and the public webinars page beside it, to compare the two. Nothing here
touches a live system: no CRM, no database, no bucket, no AI.

Start it (from the repository root)::

    uv run python scripts/dev/public_resources_preview.py

and open the address it prints. That first page lists what to open.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import shutil
import socket
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]

import resources_preview as library  # noqa: E402 — the resources, the file storage, the central system

from fastapi.responses import HTMLResponse, RedirectResponse, Response  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

PORT = 9191
COLOURS = ":root{--cbm-navy:#14532d;--cbm-gold:#9a3412;--cbm-gold-light:#ea580c;--cbm-btn-bg-hover:#7c2d12;--cbm-blue-dark:#166534}"
START, MONEY, MARKET, RUN = "Starting a business", "Money and funding", "Marketing and sales", "Running a business"
#: title, category, type, stars, versions, days ago, description, what is inside
MORE = [
    ("Is my idea a business? A one-hour worksheet", START, "docx", (5, 4, 5, 5, 4, 5), ("First version", "Shorter, and the last page is new"), 210,
     "Six questions to answer before you spend any money. Bring the finished sheet to your first meeting with a mentor.",
     "Who would pay, what they do today instead, what it costs to serve one customer, and three people to ask this week."),
    ("Registering a business in Ohio", START, "pdf", (4, 5, 4), ("First version", "New fees for this year"), 140,
     "The steps in order, from choosing a name to the first tax number, with the fee for each and the office that takes it.",
     "Eight steps with their fees and addresses. Choosing between a sole owner and a limited liability company has a page of its own."),
    ("Break-even worksheet", MONEY, "docx", (5, 5, 4, 5), ("First version",), 95,
     "Enter your price, your costs for each sale and your monthly bills. The worksheet shows how many sales you need before you earn anything.",
     "One sheet to fill in and one worked example, a mobile dog groomer who needs 61 appointments a month."),
    ("Reading a profit and loss statement", MONEY, "mp4", (4, 4, 5, 3), ("First version",), 60,
     "A short film that walks through one page of figures, line by line, with a coffee shop as the example.",
     "What each line means, which two to look at first, and what a falling gross margin is telling you."),
    ("A simple marketing plan on one page", MARKET, "docx", (3, 4, 4, 4, 5), ("First version", "An example added"), 75,
     "One page to say who you want to reach, what you will say to them, where, and what you can spend this quarter.", ""),
    ("Getting found on online maps", MARKET, "pdf", (), ("First version",), 9,
     "How to claim your free listing, choose the right category and ask customers for reviews without breaking the rules.",
     "Twelve steps with a picture of each screen."),
    ("Insurance a small business usually needs", RUN, "pdf", (4,), ("First version",), 33,
     "What each kind of cover pays for, who usually asks to see it, and what to have ready when you call a broker.",
     "General liability, professional liability, workers' compensation and property cover, with three questions for a broker."),
]

INDEX = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Local copy: the public Resources page</title><link rel="stylesheet" href="/shared/tokens.css"><style>body{padding:24px;font-size:16px}
h1{font-size:30px}h3{margin-top:26px}li{margin:6px 0}b{color:#173b60}</style></head><body><h1>Local copy: the public Resources page</h1>
<p>Everything here is made up. The central system is <b>%(central)s</b>, and the colours are <b>%(colours)s</b>.</p>
<h3>The page</h3><ul>
<li><a href="/resources/public/">The public Resources page</a></li>
<li><a href="/resources/public/?q=groomer">A search for "groomer"</a>, a word that no title or description holds</li>
<li><a href="/resources/public/?category=Money+and+funding">One category</a></li>
<li><a href="/resources/public/%(document)s">A document, with its versions</a></li>
<li><a href="/resources/public/%(film)s">A video that plays in the page</a></li>
<li><a href="/resources/public/%(site)s">A video on another website</a></li>
<li><a href="/webinars/">The webinars page that is live today</a>, to compare the menu and the heading</li></ul>
<h3>What must not open</h3><ul>
<li><a href="/resources/public/%(members)s">The address of a resource for members only</a></li>
<li><a href="/resources/public/%(clients)s">The address of a resource for clients</a>, although the chapter lists it</li>
<li><a href="/resources/public/11111111-2222-3333-4444-555555555555">An address nobody was given</a>: the same words as the two above</li></ul>
<h3>For trying it</h3><ul>
<li>The central system: <a href="/set/central/up">answers</a>, <a href="/set/central/down">is down</a></li>
<li>The colours: <a href="/set/colours/standard">the standard ones</a>, <a href="/set/colours/chapter">another chapter's</a></li>
<li><a href="/preview/counted">What was counted of your visits</a>, whole</li></ul></body></html>"""


async def seed(store: Any, folder: Any, here: str) -> None:
    from central.resources import files
    from central.resources.store import CENTRAL

    now = datetime.now(timezone.utc).replace(microsecond=0)
    cats = {c["name"]: c["id"] for c in await store.find("category")}
    for title, category, kind, stars, notes, days, about, inside in MORE:
        r = await store.add("resource", {
            "owner": CENTRAL, "from_chapter_id": here, "title": title, "description": about, "audience": "public",
            "category_id": cats[category], "status": "draft", "created_at": now - timedelta(days=days)})
        for n, note in enumerate(notes):
            when = now - timedelta(days=days - n * days // 2)
            v = await store.add("version", {"resource_id": r["id"], "change_note": note, "video_url": "", "summary": inside, "created_at": when})
            lines = [about, "", inside, "", "Made up for a local copy; not real advice."]
            bodies = [("main", kind, library.FILM.read_bytes() if kind == "mp4"
                       else library.pdf(title, lines) if kind == "pdf" else library.docx(title, lines))]
            if kind == "mp4":
                bodies.append(("transcript", "vtt", library.TRANSCRIPT.encode()))
            for role, k, body in bodies:
                key = files.file_key(r["id"], v["id"])
                folder.put(key, body, files.TYPES[k])
                await store.add_file({"resource_id": r["id"], "version_id": v["id"], "role": role, "state": "passed", "storage_key": key,
                                      "content_type": files.TYPES[k], "created_at": now,
                                      "size": len(body) if k == "vtt" else 40_000 + len(about) * 1_700 * (30 if kind == "mp4" else 1)})
            await store.publish(r["id"], v["id"], {"user_id": "u-carl", "name": "Carl Committee"}, now=when)
        for n, s in enumerate(stars):
            await store.rate(r["id"], {"chapter_id": here if n % 2 else "elsewhere", "person_kind": "member",
                                       "person_id": f"u-{n}", "engagement_id": ""}, s)
        await store.set_listed(here, r["id"], True, {"user_id": "u-carl", "name": "Carl Committee"})
    for r in await store.catalogue(here):
        if r["title"] == "What a small business loan needs":
            await store.set_listed(here, r["id"], True, {"user_id": "u-carl", "name": "Carl Committee"})


def build(port: int):
    os.environ.update({"RESOURCES_PUBLIC_PAGE": "true",
                       "ORGANIZATION_WEBSITE_URL": "https://www.riversidementors.example", "SESSION_COOKIE_SECURE": "false",
                       "CHAPTER_EMAIL": "hello@riversidementors.example", "CHAPTER_PHONE": "(216) 555-0100"})
    app, files_app, sweep, folder = library.build(port)

    from central import store as central_store
    from central.resources import store as resource_store
    from core.config import get_settings
    from resources import public

    store = resource_store._override
    here = next(iter(central_store._override.rows))   # the one chapter
    asyncio.run(seed(store, folder, here))
    ids = {r["title"]: r["id"] for r in asyncio.run(store.catalogue(here))}

    async def index() -> HTMLResponse:
        return HTMLResponse(INDEX % {
            "central": "answering" if library.STATE["central"] == "up" else "down",
            "colours": "another chapter's" if get_settings().chapter_tokens_url else "the standard ones",
            "document": ids["Is my idea a business? A one-hour worksheet"], "film": ids["Reading a profit and loss statement"],
            "site": ids["What a small business loan needs"], "members": ids["Ethics for mentors"], "clients": ids["Business plan template"]})

    async def switch(what: str, value: str) -> RedirectResponse:
        if what == "central" and value in ("up", "down"):
            library.STATE["central"] = value
        if what == "colours":
            os.environ["CHAPTER_TOKENS_URL"] = "/preview/colours.css" if value == "chapter" else ""
            get_settings.cache_clear()
        public.LIBRARY.forget()   # so that it shows at once; live, within the refresh setting
        return RedirectResponse("/", status_code=303)

    async def colours() -> Response:
        return Response(COLOURS, media_type="text/css")

    async def counted() -> HTMLResponse:
        import html

        rows = [a for a in await store.find("access") if a["person_kind"] == "public"]
        names = {i: t for t, i in ids.items()}
        parts = [f"<h2>{html.escape(names[a['resource_id']])}</h2><ul>" + "".join(
            f"<li>{html.escape(k)}: {html.escape(str(v)) or '<i>empty</i>'}</li>" for k, v in a.items()) + "</ul>" for a in reversed(rows)]
        return HTMLResponse("<!DOCTYPE html><meta charset='utf-8'><title>Counted</title><body style='font:16px/1.5 sans-serif;margin:24px'>"
                            f"<h1>Everything kept of {len(rows)} public visits</h1>" + ("".join(parts) or "<p>Nothing yet.</p>"))

    # The webinars page as it is, over an empty programme.
    from events import pages as webinars

    for name, folder_of in (("webinars-assets", webinars.PUBLIC_FRONTEND_DIR), ("events-plugin", HERE.parents[1] / "wp-plugin/cbm-events/assets")):
        app.mount(f"/{name}", StaticFiles(directory=folder_of))
        app.router.routes.insert(0, app.router.routes.pop())

    async def programme() -> dict[str, list]:
        return {"webinars": [], "recordings": [], "videos": [], "topics": []}

    for path, fn in (("/webinars/", webinars.programme), ("/api/events/{what}", programme), ("/", index), ("/set/{what}/{value}", switch), ("/preview/colours.css", colours), ("/preview/counted", counted)):
        app.add_api_route(path, fn, methods=["GET"])
        app.router.routes.insert(0, app.router.routes.pop())
    return app, files_app, sweep, folder


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=PORT, help="the storage takes the next one")
    ap.add_argument("--log", action="store_true", help="show the web log, to see what it says of a visitor")
    args = ap.parse_args()
    import uvicorn

    app, files_app, _, folder = build(args.port)

    async def run() -> None:
        level = "info" if args.log else "warning"
        first = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=args.port, log_level=level))
        second = uvicorn.Server(uvicorn.Config(files_app, host="127.0.0.1", port=args.port + 1, log_level=level))
        storage = asyncio.create_task(second.serve(sockets=[socket.create_server(("127.0.0.1", args.port + 1))]))
        print(f"Local copy of the public Resources page: http://127.0.0.1:{args.port}/", flush=True)
        await first.serve()
        second.should_exit = True
        await storage
    try:
        asyncio.run(run())
    finally:
        shutil.rmtree(folder.dir, ignore_errors=True)


if __name__ == "__main__":
    main()
