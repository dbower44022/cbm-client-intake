"""A local copy of a chapter that receives the network's shared email templates
(prds/179-review-email-templates-plan.md, tasks 3 and 5): the Reminders, a
received template, *Make a local version*, and the two wordings side by side.

It runs the real application as the Association's does, a chapter that is its
own central system, so the whole path is there: the central system's Email
templates tab, the chapter API, the check-in (every few seconds here), the
chapter's CRM, drafts and home page. All of it is in memory and invented: no
database, no CRM, no sign-in, and no email leaves (``/dev/mail`` lists what
would have been sent). Start it from the repository root::

    uv run python scripts/dev/shared_templates_preview.py [--port 9180]
"""
from __future__ import annotations

import argparse
import asyncio
import html
import os
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from fastapi import Request  # noqa: E402  (module level: the routes' annotations are read from here)

PORT = 9180
TEAM = "Marketing Admin Team"
PEOPLE = {"ana": {"userId": "u-ana", "userName": "ana.author", "name": "Ana Author"},
          "rey": {"userId": "u-rey", "userName": "rey.reviewer", "name": "Rey Reviewer"}}
HELLO = "<p>Hello {Person.firstName},</p>"


def build(port: int) -> Any:
    os.environ.update({
        "SESSION_SECRET": "local-preview-only", "ORGANIZATION_NAME": "Riverside Business Mentors", "ORGANIZATION_ABBREVIATION": "RBM",
        "HOME_V2": "true", "HOME_REMINDER_RULES": "true", "UI_LOOK": "true", "UI_POPUPS": "true", "UI_HEADER": "true",
        "UI_GRIDS": "true", "FILTER_SEVERAL": "true", "EMAIL_TEMPLATE_EDITOR": "true", "TEMPLATE_REVIEW": "true",
        "TEMPLATES_FROM_CENTRAL": "true", "CENTRAL_SERVICES": "true", "CENTRAL_TEMPLATES": "true", "CENTRAL_REPORTING": "true",
        "CENTRAL_SERVICES_URL": f"http://localhost:{port}", "APP_BASE_URL": f"http://localhost:{port}", "OPS_MAILBOX": "info@riverside.example",
        "MENTOR_EMAIL_DOMAIN": "riverside.example", "ESPO_DRY_RUN": "true", "DATABASE_URL": "", "GMAIL_SYNC": "false"})
    import httpx
    from cryptography.fernet import Fernet
    from fastapi.responses import HTMLResponse, RedirectResponse

    os.environ["APP_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
    import passwords.mail
    import portal.router
    from assignments import auth
    from central import service as chapters_service
    from central import store as central_store
    from central.templates import service as shared_service
    from central.templates import store as template_store
    from central.templates.library import Library
    from comms import shared_templates, template_comments, template_drafts, template_sync
    from comms import template_editor_router as editor_routes
    from comms import template_review as review
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request
    from portal import reminder_store
    from reporting import service as reporting
    from reporting import store as link_store
    from scripts.dev.template_review_preview import Crm
    from tests.central_fakes import MemoryChapterStore, MemoryLinkStore, MemoryPeopleStore

    get_settings.cache_clear()
    settings = get_settings()

    class ChapterCrm(Crm):
        """The chapter's CRM: its own templates, its team, and a clock that
        moves at every change."""
        tick = 0

        def __init__(self) -> None:
            super().__init__()
            for rid in ("t1", "t3", "t4", "t6", "t7"):
                del self.records[rid]

        def moved(self, rid: str) -> None:
            self.tick += 1
            stamp = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
            self.records[rid].update(modifiedAt=f"{stamp}:{self.tick % 60:02}", modifiedByName="")

        async def create(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]:
            got = await super().create(entity, payload)
            self.moved(got["id"])
            return got

        async def update(self, entity: str, rid: str, payload: dict[str, Any]) -> dict[str, Any]:
            await super().update(entity, rid, payload)
            self.moved(rid)
            return self.records[rid]

        async def list(self, entity: str, **kw: Any) -> dict[str, Any]:
            if entity == "Team":
                return {"total": 1, "list": [{"id": "team", "name": TEAM}]}
            return await super().list(entity, **kw)

        async def list_related(self, entity: str, rid: str, link: str, **kw: Any) -> dict[str, Any]:
            return {"total": 2, "list": [{"id": p["userId"], "name": p["name"], "isActive": True} for p in PEOPLE.values()]
                    if entity == "Team" else []}

        async def get(self, entity: str, rid: str, select: Any = None) -> dict[str, Any]:
            if entity == "User":
                return {"id": rid, "emailAddress": next((f"{p['userName']}@riverside.example" for p in PEOPLE.values()
                                                         if p["userId"] == rid), "")}
            return await super().get(entity, rid, select)

    class Dismissed:
        def __init__(self) -> None:
            self.rows: dict[tuple[str, str], Any] = {}

        async def dismissed(self, user_id: str) -> dict[str, Any]:
            return {k: v for (u, k), v in self.rows.items() if u == user_id}

        async def dismiss(self, user_id: str, key: str, detail: Any = None) -> None:
            self.rows[user_id, key] = detail

    class Here:
        crm: Any
        mail: list[tuple[str, str, str]]

    here = Here()
    app = create_app([info_request.SPEC])
    transport = httpx.ASGITransport(app=app)

    async def same(settings: Any, user: dict[str, Any], *a: Any, **kw: Any) -> dict[str, Any]:
        return user

    async def send(settings: Any, to: list[str], subject: str, body: str) -> None:
        here.mail.insert(0, (", ".join(to), subject, body))

    async def none(*a: Any, **kw: Any) -> list[Any]:
        return []
    from reporting import members

    members.reminders = none

    async def no_mailbox(client: Any, user_id: str) -> None:
        return None

    import sessions.service
    from reporting import router as reporting_routes

    sessions.service.resolve_user_mailbox = no_mailbox
    passwords.mail.send_shared = send
    for module in (auth, portal.router, reporting_routes):
        module.refresh_membership = same
    portal.router._org_client = lambda s: here.crm
    editor_routes.client_for = lambda s, user: here.crm
    template_sync.own_client = lambda s: here.crm

    async def check() -> None:
        await reporting.run_once(settings, here.link, None, force=True, transport=transport)

    async def released(name: str, subject: str, body: str, category: str = "Engagement", template_id: str = "") -> str:
        """Written by one central person and approved and released by another."""
        lee, kim, rules, s = here.lee, here.kim, shared_service.SharedRules(), here.stores
        mark = (await review.page(Library(s.library, lee.name), s.drafts, lee, rules, template_id=template_id))["mark"] if template_id else ""
        fields = {"subject": subject, "body": body} | ({} if template_id else {"name": name, "categoryId": category})
        d = (await review.start(Library(s.library, lee.name), s.drafts, lee, rules, template_id=template_id, shown_mark=mark, fields=fields)).draft
        await review.send(s.drafts, lee, rules, d["id"], version=1)
        await review.approve(s.drafts, s.talk, kim, rules, d["id"], version=1)
        return (await review.release(Library(s.library, kim.name), s.drafts, kim, rules, d["id"], version=1)).draft["template_id"]

    async def start() -> None:
        chapters, people = MemoryChapterStore(), MemoryPeopleStore()
        central_store.use(chapters)
        central_store.use_people(people)
        here.stores, here.link, here.crm, here.mail = template_store.memory_stores(), MemoryLinkStore(), ChapterCrm(), []
        template_store.use(here.stores)
        link_store.use(here.link)
        shared_templates.use(shared_templates.MemorySharedStore())
        drafts = template_drafts.MemoryDraftStore()
        template_drafts.use(drafts)
        template_comments.use(template_comments.MemoryCommentStore(drafts))
        reminder_store.use(Dismissed())
        ours = await chapters_service.add_chapter(chapters, {"name": "Riverside Business Mentors", "abbreviation": "RBM"}, "Ada")
        other = await chapters_service.add_chapter(chapters, {"name": "Lakeside Mentors", "abbreviation": "LSM"}, "Ada")
        for p in PEOPLE.values():
            await people.seen(ours["id"], p["userId"], p["userName"], p["name"], "")
            await people.set_roles(ours["id"], p["userId"], ["marketing"], by="Ada")
        here.lee, here.kim = (shared_service.person({"chapterId": other["id"], "userId": u}, f"{n} (Lakeside Mentors)")
                              for u, n in (("u-lee", "Lee Writer"), ("u-kim", "Kim Third")))
        _, code, _ = await chapters_service.issue_code(chapters, ours["id"], "Ada")
        settings.central_enrollment_code = code
        here.welcome = await released("Client welcome", "Welcome to [[orgName]]",
                                      HELLO + "<p>Thank you for asking [[orgName]] for a mentor. We will write to you within a week.</p>")
        await released("Session follow-up", "Thank you for your time today",
                       HELLO + "<p>Thank you for your time today. Here is what we agreed:</p><ul><li>…</li></ul><p>I will write to you before our next meeting.</p>")
        rules, s = shared_service.SharedRules(), here.stores
        d = (await review.start(Library(s.library, here.lee.name), s.drafts, here.lee, rules, template_id="", shown_mark="", fields={
            "name": "Workshop invitation", "subject": "Join our next workshop", "categoryId": "Marketing",
            "body": HELLO + "<p>The next workshop of [[orgName]] is about pricing.</p>"})).draft
        await review.send(s.drafts, here.lee, rules, d["id"], version=1)
        await check()
        # The chapter's own: one that waits for Ana, one of hers that was returned.
        mine = {k: review.person({**PEOPLE[k], "teams": [TEAM], "isAdmin": False}, settings) for k in PEOPLE}

        async def own(by: str, tid: str, **fields: Any) -> str:
            mark = (await review.page(here.crm, drafts, mine[by], settings, template_id=tid))["mark"]
            got = await review.start(here.crm, drafts, mine[by], settings, template_id=tid, shown_mark=mark, fields=fields)
            await review.send(drafts, mine[by], settings, got.draft["id"], version=1)
            return got.draft["id"]
        await own("rey", "t5", subject="Five questions about your mentor")
        here.crm.records["t8"] = {"id": "t8", "name": "Year-end thank you", "subject": "Thank you", "body": "<p>Thank you for a good year.</p>",
                                  "categoryId": "", "attachmentsIds": []}
        here.crm.moved("t8")
        d2 = await own("ana", "t8", subject="Thank you for a good year")
        await review.give_back(drafts, mine["rey"], settings, d2, version=1, comment="Please name what the client did this year.")

    async def keep_checking() -> None:
        while True:
            await asyncio.sleep(4)
            try:
                await check()
            except Exception as exc:  # noqa: BLE001 — a preview goes on
                print("check-in failed:", exc, flush=True)

    @app.middleware("http")
    async def running(request: Request, call_next: Any) -> Any:
        if not getattr(app.state, "checking", None):
            app.state.checking = asyncio.create_task(keep_checking())
        return await call_next(request)

    def plain(title: str, body: str) -> HTMLResponse:
        return HTMLResponse("<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, "
                            f"initial-scale=1'><title>{title}</title></head><body style='font:16px/1.6 system-ui;margin:2rem'><h1>{title}</h1>{body}</body></html>")

    @app.get("/dev/")
    async def dev_start() -> Any:
        links = (("/dev/as/ana", "The home page as Ana Author"), ("/dev/as/rey", "The home page as Rey Reviewer"),
                 ("/dev/as/ana?to=/shared/template-editor.html", "This chapter's email templates, as Ana Author"),
                 ("/dev/next", "Let the network release new wording of Client welcome"),
                 ("/dev/mail", "The emails that would have been sent"), ("/dev/again", "Start again"))
        return plain("Shared email templates in a chapter: local copy",
                     "<ul>" + "".join(f"<li><a href='{u}'>{t}</a></li>" for u, t in links) + "</ul>"
                     "<p>Everything here is invented and kept in memory. Nothing reaches a live system.</p>")

    @app.get("/dev/as/{who}")
    async def dev_as(who: str, request: Request, to: str = "/") -> Any:
        request.session.clear()
        request.session[auth.SESSION_KEY] = {**PEOPLE[who], "email": f"{PEOPLE[who]['userName']}@riverside.example", "isAdmin": False,
                                             "teams": [TEAM], "roles": [], "token": "t", "checkedAt": time.time()}
        return RedirectResponse(to if to.startswith("/") and not to.startswith("//") else "/", status_code=303)

    @app.get("/dev/next")
    async def dev_next() -> Any:
        row = await here.stores.library.get(here.welcome)
        if await here.stores.drafts.open_for(here.welcome):
            return plain("Not released", "<p>That shared template has a draft. <a href='/dev/'>Back</a></p>")
        n = row["revision"] + 1
        await released("", "Welcome to [[orgName]], {Person.firstName}",
                       HELLO + f"<p>Thank you for asking [[orgName]] for a mentor. Your mentor will write to you within {max(1, 8 - n)} days, "
                       "and you will find our guides on our website.</p>", template_id=here.welcome)
        await check()
        return plain("Released", f"<p>Revision {n} of Client welcome is released, and this chapter has checked in. <a href='/dev/'>Back</a></p>")

    @app.get("/dev/mail")
    async def dev_mail() -> Any:
        rows = "".join(f"<hr><p><strong>To:</strong> {html.escape(t)}<br><strong>Subject:</strong> {html.escape(s)}</p>{b}" for t, s, b in here.mail)
        return plain("Emails that would have been sent", "<p><a href='/dev/'>Back</a></p>" + (rows or "<p>None yet.</p>"))

    @app.get("/dev/again")
    async def dev_again() -> Any:
        await start()
        return RedirectResponse("/dev/", status_code=303)

    for _ in range(5):       # ahead of the static mounts, which would answer first
        app.router.routes.insert(0, app.router.routes.pop())
    asyncio.run(start())
    return app


if __name__ == "__main__":
    import uvicorn

    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=PORT)
    port = ap.parse_args().port
    print(f"Shared email templates in a chapter: http://localhost:{port}/dev/", flush=True)
    uvicorn.run(build(port), host="127.0.0.1", port=port, log_level="warning")
