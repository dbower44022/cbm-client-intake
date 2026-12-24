"""A local copy of a client's link to the resources (#158, task 8), for looking
at it and trying it before it goes anywhere: the Resources tab in Client
Management, *Send resources link*, *Switch off link*, the client's own page,
and what a member opened, in Mentor Administration.

It is the real application and the real central system in one program, as
``resources_preview.py`` runs them, over the small made-up CRM of
``feedback_send_preview.py``. Nothing here touches a live system: no CRM, no
database, no bucket, no AI, and **no email is ever sent**. What would be sent
is shown at ``/preview/outbox``, exactly as it would go.

Start it (from the repository root)::

    uv run python scripts/dev/client_link_preview.py

and open the address it prints. That first page lists every case.
"""
from __future__ import annotations

import argparse
import asyncio
import html
import os
import shutil
import socket
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]

import feedback_send_preview as people  # noqa: E402 — the made-up CRM
import resources_preview as library  # noqa: E402 — the resources, the file storage, the central system

from fastapi import Request  # noqa: E402
from fastapi.responses import HTMLResponse  # noqa: E402

PORT = 9181
OUTBOX: list[dict[str, Any]] = []
#: A link's secret for each case, so that this page can point to it.
SECRETS = {"on": "local-copy-link-in-use", "off": "local-copy-switched-off", "expired": "local-copy-past-its-time",
           "closing": "local-copy-closed-lately", "unknown": "local-copy-never-given"}

CASES = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Local copy: a client's link</title><link rel="stylesheet" href="/shared/tokens.css"><style>body{padding:24px;font-size:16px}
h1{font-size:30px}h3{margin-top:26px}li{margin:6px 0}b{color:#173b60}</style></head><body><h1>Local copy: a client's link to the resources</h1>
<p>Everything here is made up. No email is ever sent. The central system is <b>%(central)s</b>.</p>
<h3>Client Management, as Joe Mentor: the Resources tab</h3><ul>
<li><a href="/mentorsessions/record/E1?tab=resources">Riverside Bakery</a>: a link in use, and a client who opened several things. Sending again says that the link they have stops.</li>
<li><a href="/mentorsessions/record/E2?tab=resources">Lakewood Cycles</a>: no link yet, several contacts, some of whom cannot be sent one.</li>
<li><a href="/mentorsessions/record/E3?tab=resources">Harbor Street Coffee</a>: a link that Joe switched off.</li>
<li><a href="/mentorsessions/record/E4?tab=resources">Northside Print Shop</a>: closed lately, so its link works for a time yet.</li>
<li><a href="/mentorsessions/record/E6?tab=resources">Cedar Lane Books</a>: closed long ago, a link past its time. A new one is refused.</li></ul>
<h3>The client's page</h3><ul>
<li><a href="/resources/c/%(on)s">Maria Lopez's link, which works</a></li>
<li><a href="/resources/c/%(closing)s">Sam Reed's link, which ends soon</a></li>
<li><a href="/resources/c/%(off)s">a link that was switched off</a></li>
<li><a href="/resources/c/%(expired)s">a link past its time</a></li>
<li><a href="/resources/c/%(unknown)s">a link nobody was given</a></li></ul>
<h3>Mentor Administration, as Sam Staff</h3><ul>
<li><a href="/mentoradmin/?mentor=mp-joe&amp;tab=resources">Joe Mentor</a>: press the Resources tab to see what he opened.</li></ul>
<h3>For trying it</h3><ul>
<li><a href="/preview/outbox">Every email that would have been sent</a>, with its working link</li>
<li>The central system: <a href="/set/central/up">answers</a>, <a href="/set/central/down">is down</a></li></ul></body></html>"""


class Crm(people.Crm):
    """The made-up CRM, with the email template and a render of it."""

    def __init__(self) -> None:
        super().__init__()
        from resources.client_link import BODY, SUBJECT, TEMPLATE

        self.data["EmailTemplate"] = {"t1": {"id": "t1", "name": TEMPLATE, "subject": SUBJECT, "body": BODY}}
        day = (datetime.now(timezone.utc) - timedelta(days=1)).date()
        self.data["CEngagement"]["E4"].update(engagementStatus="Completed", closeDate=str(day - timedelta(days=60)))
        self.data["CEngagement"]["E6"].update(engagementStatus="Completed", closeDate=str(day - timedelta(days=150)))

    async def email_template_prepare(self, template_id: str, **kw: Any) -> dict[str, Any]:
        t = self.data["EmailTemplate"][template_id]
        return {"subject": t["subject"], "body": t["body"], "isHtml": True}


async def seed(store: Any, here: str) -> None:
    """The links, and what the client and the mentor opened."""
    from resources.client import digest

    now = datetime.now(timezone.utc).replace(microsecond=0)
    joe = {"sent_by_user_id": "u-joe", "sent_by_name": "Joe Mentor"}
    links = {}
    for case, engagement, contact, days in (("on", "E1", "c-maria", 24), ("off", "E3", "c-nora", 30),
                                            ("closing", "E4", "c-sam", 80), ("expired", "E6", "c-ruth", 200)):
        links[case] = await store.add_link({
            "chapter_id": here, "engagement_id": engagement, "contact_id": contact, "token_hash": digest(SECRETS[case]),
            "status": "active", "sent_at": now - timedelta(days=days), **joe})
    await store.change("link", links["on"]["id"], {"last_opened_at": now - timedelta(hours=5)})
    await store.change("link", links["off"]["id"], {
        "status": "off", "off_reason": "switched_off", "off_at": now - timedelta(days=9),
        "off_by_user_id": "u-joe", "off_by_name": "Joe Mentor", "last_opened_at": now - timedelta(days=12)})
    rows = {r["title"]: r for r in await store.catalogue(here)}
    maria = {"person_kind": "client", "person_id": "c-maria", "engagement_id": "E1", "link_id": links["on"]["id"]}
    nora = {"person_kind": "client", "person_id": "c-nora", "engagement_id": "E3", "link_id": links["off"]["id"]}
    member = {"person_kind": "member", "person_id": "u-joe", "engagement_id": "", "link_id": ""}
    for who, title, action, hours in (
            (maria, "Business plan template", "view", 500), (maria, "Business plan template", "download", 499.9),
            (maria, "What a small business loan needs", "view", 260), (maria, "What a small business loan needs", "play", 259.9),
            (maria, "Cash flow forecast, twelve months", "view", 52), (maria, "Cash flow forecast, twelve months", "download", 51.8),
            (maria, "Pricing a service", "view", 5), (nora, "Finding your first ten customers", "view", 290),
            (member, "Your first meeting with a client", "view", 700), (member, "Your first meeting with a client", "play", 699.9),
            (member, "Ethics for mentors", "view", 190), (member, "Ethics for mentors", "download", 189.9),
            (member, "Business plan template", "view", 26)):
        r = rows[title]
        await store.add("access", {"at": now - timedelta(hours=hours), "chapter_id": here, "resource_id": r["id"],
                                   "version_id": r["current_version_id"], "action": action, **who})


def build(port: int):
    os.environ.update({"RESOURCES_CLIENT_LINKS": "true", "UI_SESSIONS": "true", "GMAIL_SYNC": "true",
                       "MENTOR_EMAIL_DOMAIN": "samplementors.example", "SANDBOX_ADDRESS_DOMAIN": "training.test",
                       "CHAPTER_EMAIL": "hello@samplementors.example", "CHAPTER_PHONE": "(216) 555-0100",
                       "SESSION_COOKIE_SECURE": "false"})
    app, files_app, sweep, folder = library.build(port)

    from assignments import auth, espo_user
    from central import store as central_store
    from central.resources import store as resource_store
    from comms import service as comms_service
    from core.config import get_settings
    from resources import client as page
    from resources import client_link
    from resources import service as members_service

    crm = Crm()
    here = next(iter(central_store._override.rows))   # the one chapter
    asyncio.run(seed(resource_store._override, here))

    def who(request: Any, key: Any = None) -> dict[str, Any]:
        path = request.url.path + " " + request.headers.get("referer", "")
        return dict(people.SAM if "/mentoradmin" in path else people.JOE, refreshedAt=time.time())

    for real, fake in ((auth.current_user, who), (espo_user.client_for, lambda settings, user: crm)):
        for module in list(sys.modules.values()):
            if getattr(module, real.__name__, None) is real:
                setattr(module, real.__name__, fake)
    page.crm = lambda settings: crm

    async def names(settings: Any, ids: Any) -> dict[str, str]:
        return {p["userId"]: p["name"] for p in (people.JOE, people.SAM) if p["userId"] in set(ids)}
    members_service.member_names = names

    class Mailbox:
        async def aclose(self) -> None:
            pass

    async def mailbox(*a: Any) -> Mailbox:
        return Mailbox()

    async def email(settings: Any, client: Any, user: Any, cfg: Any, engagement_id: str, gmail: Any, to: str,
                    message: Any, secret: str) -> str:
        OUTBOX.append({"at": datetime.now(timezone.utc), "to": to, "subject": message["subject"],
                       "body": client_link._with_link(message["bodyHtml"], client_link.page_address(settings, secret))})
        return ""
    comms_service.get_store = lambda settings: object()
    comms_service.gmail_for_user = mailbox
    client_link._email = email

    async def index() -> HTMLResponse:
        return HTMLResponse(CASES % {"central": "answering" if library.STATE["central"] == "up" else "down", **SECRETS})

    async def outbox() -> HTMLResponse:
        parts = [f"<h2>To {html.escape(m['to'])}: {html.escape(m['subject'])}</h2><div style='border:1px solid #ccc;padding:16px'>"
                 f"{m['body']}</div>" for m in reversed(OUTBOX)] or ["<p>Nothing has been sent in this copy yet.</p>"]
        return HTMLResponse("<!DOCTYPE html><meta charset='utf-8'><title>Outbox</title><body style='font:16px/1.5 sans-serif;"
                            "margin:24px'><h1>What would have been sent</h1>" + "".join(parts))

    async def me(request: Request) -> dict[str, Any]:
        p = who(request)
        return {**{k: p[k] for k in ("name", "userName", "isAdmin", "teams")}, "email": p["userName"] + "@samplementors.example",
                "training": False, "chapter": get_settings().organization_name, "apps": [], "directories": [], "pages": [],
                "links": {"docs": "", "trainingCenter": "", "mySettings": None}}

    for path, fn in (("/", index), ("/preview/outbox", outbox), ("/api/portal/me", me)):
        app.add_api_route(path, fn, methods=["GET"])
        app.router.routes.insert(0, app.router.routes.pop())
    return app, files_app, sweep, folder


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=PORT, help="the storage takes the next one")
    ap.add_argument("--log", action="store_true", help="show the web log, to see what it says of a link")
    args = ap.parse_args()
    import uvicorn

    app, files_app, sweep, folder = build(args.port)

    async def run() -> None:
        level = "info" if args.log else "warning"
        first = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=args.port, log_level=level))
        second = uvicorn.Server(uvicorn.Config(files_app, host="127.0.0.1", port=args.port + 1, log_level=level))
        checking = asyncio.create_task(sweep())
        storage = asyncio.create_task(second.serve(sockets=[socket.create_server(("127.0.0.1", args.port + 1))]))
        print(f"Local copy of a client's link: http://127.0.0.1:{args.port}/", flush=True)
        await first.serve()
        checking.cancel()
        second.should_exit = True
        await storage
    try:
        asyncio.run(run())
    finally:
        shutil.rmtree(folder.dir, ignore_errors=True)


if __name__ == "__main__":
    main()
