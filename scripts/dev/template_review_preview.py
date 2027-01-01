"""A local copy of the email template editor with review before release
(prds/179-review-email-templates-plan.md, tasks 1 and 2), for Doug's stops.

The real page, the real routes (``comms/template_editor_router.py``) and the
real rules (``comms/template_review.py``) over an invented CRM and drafts kept
in memory. No CRM, no database, no sign-in: nothing here touches a live
system. The templates stand in every state: a draft, in review, returned,
approved, released, and one whose wording was changed in the CRM meanwhile.
The Discussion has comments, open and dealt with, on the drafts in review and
returned, and on the released template; mark up any draft yourself.

Start it (from the repository root)::

    uv run python scripts/dev/template_review_preview.py

then open http://localhost:9917/ (``--port`` chooses another). The bar at the top of the editor says who
you are and changes it: Ana Author and Rey Reviewer are on the Marketing Admin
Team, Sam Staff is not. ``/`` also has:

- *Start again*: every template back as it was;
- *What an email window offers*: the wording emails use now, read by the
  application's own code (``comms/templates.list_templates``);
- *Approval not required*: the setting TEMPLATE_APPROVAL_REQUIRED, on and off;
- the action log.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import copy
import html as html_lib
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse, RedirectResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

import comms.template_editor_router as routes  # noqa: E402
import core.action_log  # noqa: E402
from comms import template_comments, template_drafts, template_review as review, templates  # noqa: E402
from core.branding import render_page  # noqa: E402
from core.config import get_settings  # noqa: E402
from core.espo import EspoError  # noqa: E402

PORT = 9917
CATEGORIES = [{"id": "c-client", "name": "Client Services"}, {"id": "c-events", "name": "Events"}]
PEOPLE = {
    "ana": {"userId": "u-ana", "userName": "ana.author", "name": "Ana Author", "teams": ["Marketing Admin Team"]},
    "rey": {"userId": "u-rey", "userName": "rey.reviewer", "name": "Rey Reviewer", "teams": ["Marketing Admin Team"]},
    "sam": {"userId": "u-sam", "userName": "sam.staff", "name": "Sam Staff", "teams": ["Client Administration Team"]},
}
# What the invented CRM keeps as "First meeting checklist.pdf": one empty page.
PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
       b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 400 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
       b"4 0 obj<</Length 62>>stream\nBT /F1 18 Tf 40 120 Td (First meeting checklist, invented) Tj ET\nendstream endobj\n"
       b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n")
ROLES = {"ana": "Ana Author, who wrote the drafts", "rey": "Rey Reviewer, who approves or returns",
         "sam": "Sam Staff, who may write but not approve"}


def _stamp(days: float = 0) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")


class Crm:
    """The slice of EspoClient the editor calls, in memory."""

    def __init__(self) -> None:
        self.files: dict[str, str] = {"a1": "First meeting checklist.pdf"}
        self.data: dict[str, bytes] = {"a1": PDF}
        self.n = 0
        self.records: dict[str, dict[str, Any]] = {}
        for rid, name, subject, body, cat, atts in (
                ("t1", "Client welcome", "Welcome to Riverside Business Mentors",
                 "<p>Dear {Person.firstName},</p><p>Thank you for asking for a mentor. We will write to you within a week.</p>", "c-client", ["a1"]),
                ("t2", "Session follow-up", "Thank you for meeting with me",
                 "<p>Hello {Person.firstName},</p><p>Thank you for your time today.</p>", "c-client", []),
                ("t3", "Intake reminder", "Your request for a mentor",
                 "<p>Hello {Person.firstName},</p><p>We still need a few details about {Person.accountName}.</p>", "c-client", []),
                ("t4", "EventReminder", "Reminder: [[eventName]]",
                 "<p>Hello {Person.firstName},</p><p>[[eventName]] starts at [[eventStart]].</p>", "c-events", []),
                ("t5", "Client survey invitation", "How are we doing?",
                 "<p>Hello {Person.firstName},</p><p>Would you answer five questions about your mentor?</p>", "c-client", []),
                ("t6", "Mentor introduction", "Meet your mentor",
                 "<p>Hello {Person.firstName},</p><p>I am {User.name}, your mentor.</p>", "c-client", []),
                ("t7", "Year-end thank you", "Thank you", "<p>Thank you for a good year.</p>", "", [])):
            self.records[rid] = {"id": rid, "name": name, "subject": subject, "body": body, "categoryId": cat,
                                 "attachmentsIds": atts, "modifiedAt": _stamp(-20), "modifiedByName": "Ana Author"}

    def _full(self, r: dict[str, Any]) -> dict[str, Any]:
        cat = next((c["name"] for c in CATEGORIES if c["id"] == r.get("categoryId")), "")
        return {**copy.deepcopy(r), "categoryName": cat,
                "attachmentsNames": {a: self.files[a] for a in r["attachmentsIds"]}}

    async def metadata(self, key: str) -> Any:
        return {"category": {}, "attachments": {}, "assignedUser": {}}

    async def list(self, entity: str, *, where: Any = None, select: Any = None, max_size: int = 50, offset: int = 0,
                   order_by: Any = None, order: Any = None) -> dict[str, Any]:
        if entity == "EmailTemplateCategory":
            return {"total": 2, "list": CATEGORIES}
        if entity == "Contact":
            return {"total": 1, "list": [{"id": "k1", "name": "Dana Whitcomb", "emailAddress": "dana@example.com"}]}
        if entity != "EmailTemplate":
            return {"total": 0, "list": []}

        def fits(r: dict[str, Any], w: dict[str, Any]) -> bool:
            have = r.get(w.get("attribute")) or ""
            return {"or": lambda: any(fits(r, x) for x in w["value"]), "equals": lambda: have == w["value"],
                    "contains": lambda: w["value"].lower() in have.lower(), "in": lambda: have in w["value"],
                    "isNull": lambda: not have}[w["type"]]()
        rows = [self._full(r) for r in self.records.values() if all(fits(r, w) for w in where or [])]
        rows.sort(key=lambda r: str(r.get(order_by or "name")).lower(), reverse=order == "desc")
        return {"total": len(rows), "list": rows[offset:offset + max_size]}

    async def get(self, entity: str, rid: str, select: Any = None) -> dict[str, Any]:
        if entity == "Contact":
            return {"id": rid, "name": "Dana Whitcomb", "firstName": "Dana", "lastName": "Whitcomb",
                    "emailAddress": "dana@example.com", "accountName": "Whitcomb Cycles"}
        if rid not in self.records:
            raise EspoError(f"get {entity}/{rid} failed: HTTP 404 Not Found")
        return self._full(self.records[rid])

    async def create(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.n += 1
        rid = f"new{self.n}"
        self.records[rid] = {"id": rid, "categoryId": "", "attachmentsIds": [], "modifiedAt": _stamp(),
                             "modifiedByName": "", **payload}
        return {"id": rid}

    async def update(self, entity: str, rid: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.records[rid].update({**payload, "modifiedAt": _stamp()})
        return self.records[rid]

    async def delete(self, entity: str, rid: str) -> None:
        del self.records[rid]

    async def upload_attachment(self, *, filename: str, **kw: Any) -> str:
        self.n += 1
        self.files[f"up{self.n}"] = filename
        self.data[f"up{self.n}"] = base64.b64decode(kw["data_base64"])
        return f"up{self.n}"

    async def download_attachment(self, attachment_id: str) -> tuple[bytes, str]:
        return self.data[attachment_id], "application/octet-stream"

    async def email_template_prepare(self, template_id: str, **kw: Any) -> dict[str, Any]:
        r = self.records[template_id]
        subject, body = review.fill(r["subject"], r["body"], await self.get("Contact", "k1"))
        return {"subject": subject, "body": body.replace("{User.name}", "Ana Author"), "isHtml": True}


class Copy:
    """The invented chapter: its CRM, its drafts and its action log."""

    def __init__(self) -> None:
        self.prefs: dict[str, Any] = {}
        self.crm = Crm()

    async def start(self) -> None:
        self.crm, self.log = Crm(), []
        self.store = template_drafts.MemoryDraftStore()
        template_drafts.use(self.store)
        self.talk = template_comments.MemoryCommentStore(self.store)
        template_comments.use(self.talk)
        s = get_settings()
        ana, rey = review.person(PEOPLE["ana"], s), review.person(PEOPLE["rey"], s)

        async def draft(template_id: str, **fields: Any) -> str:
            mark = (await review.page(self.crm, self.store, ana, s, template_id=template_id))["mark"] if template_id else ""
            done = await review.start(self.crm, self.store, ana, s, template_id=template_id, shown_mark=mark, fields=fields)
            return done.draft["id"]

        async def say(d: str, who: review.Person, text: str, dealt: bool = False) -> None:
            await review.comment(self.store, self.talk, who, d, version=1, text=text)
            if dealt:
                last = (await self.talk.list(d, ""))[-1]
                await review.deal(self.store, self.talk, ana, last["id"], dealt=True)

        async def approved(template_id: str, **fields: Any) -> str:
            d = await draft(template_id, **fields)
            await review.send(self.store, ana, s, d, version=1)
            await review.approve(self.store, self.talk, rey, s, d, version=1)
            return d

        await draft("t1", subject="Welcome, {Person.firstName}")
        d = await draft("t2", body="<p>Hello {Person.firstName},</p><p>Thank you for your time today. Here is what we agreed.</p>")
        await review.send(self.store, ana, s, d, version=1)
        await say(d, rey, "Please name the next step, so the client knows who writes first.")
        await say(d, rey, "“Thank you for your time today” is right for a first meeting too.", dealt=True)
        d = await draft("t3", subject="We need a few details to find your mentor")
        await review.send(self.store, ana, s, d, version=1)
        await review.give_back(self.store, rey, s, d, version=1,
                               comment="The subject is good.\nPlease say which details we need, and by when.")
        await say(d, rey, "Which details? A short list would help.")
        await approved("t4", subject="Starting soon: [[eventName]]")
        d = await approved("t5", subject="Five questions about your mentor")
        await say(d, rey, "Could we say how long it takes?")
        await review.release(self.crm, self.store, ana, s, d, version=1)
        await approved("t6", body="<p>Hello {Person.firstName},</p><p>I am {User.name}. I look forward to working with {Person.accountName}.</p>")
        self.crm.records["t6"].update(subject="Meet your new business mentor", modifiedAt=_stamp(), modifiedByName="Ada Admin")
        await draft("", name="Workshop invitation", subject="Join our next workshop",
                    body="<p>Hello {Person.firstName},</p><p>Our next workshop is about pricing.</p>", categoryId="c-events")


def build() -> FastAPI:
    # Here, not at the import: tests and other local copies take the CRM above.
    os.environ.update({"EMAIL_TEMPLATE_EDITOR": "true", "TEMPLATE_REVIEW": "true", "ESPO_DRY_RUN": "true",
                       "DATABASE_URL": "", "ORGANIZATION_NAME": "Riverside Business Mentors",
                       "ORGANIZATION_ABBREVIATION": "RBM"})
    get_settings.cache_clear()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    here = Copy()
    asyncio.run(here.start())

    def who(request: Request) -> str:
        key = request.cookies.get("review_who") or "ana"
        return key if key in PEOPLE else "ana"

    routes.current_user = lambda request, key=None: {**PEOPLE[who(request)], "isAdmin": False, "token": "t"}
    routes.client_for = lambda settings, user: here.crm

    async def log_action(**kw: Any) -> bool:
        here.log.insert(0, {"at": datetime.now().strftime("%H:%M:%S"), **kw})
        return True
    core.action_log.log_action = log_action

    def plain(title: str, body: str) -> HTMLResponse:
        return HTMLResponse(
            f"<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>{title}</title>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#111827}li{margin:.4rem 0}"
            "td,th{border-bottom:1px solid #d7dce2;padding:.4rem .8rem;text-align:left;vertical-align:top}</style></head>"
            f"<body><h1>{title}</h1>{body}</body></html>")

    @app.get("/")
    def home():
        required = get_settings().template_approval_required
        links = [(f"/as/{k}", f"Open the email templates as {v}") for k, v in ROLES.items()]
        links += [("/email-window", "What an email window offers now"), ("/log", "The action log"),
                  ("/approval", "Approval is required: switch it off" if required else "Approval is not required: switch it on"),
                  ("/again", "Start again, with every template as it was")]
        return plain("Review of email templates: local copy",
                     "<ul>" + "".join(f"<li><a href='{u}'>{t}</a></li>" for u, t in links) + "</ul>"
                     "<p>Everything here is invented and kept in memory. Nothing reaches a live system.</p>")

    @app.get("/as/{key}")
    def become(key: str, back: str = ""):
        # Only ever back to the editor: the address is this copy's own.
        page = "/shared/template-editor.html"
        resp = RedirectResponse(page + ("?" + back if back else ""))
        resp.set_cookie("review_who", key, path="/")
        return resp

    @app.get("/again")
    async def again():
        await here.start()
        return RedirectResponse("/")

    @app.get("/approval")
    def approval():
        s = get_settings()
        s.template_approval_required = not s.template_approval_required
        return RedirectResponse("/")

    @app.get("/email-window")
    async def email_window():
        rows = ""
        for t in (await templates.list_templates(here.crm))["templates"]:
            r = here.crm.records[t["id"]]
            rows += f"<tr><td>{html_lib.escape(r['name'])}</td><td>{html_lib.escape(r['subject'])}</td><td>{html_lib.escape(r['body'])}</td></tr>"
        return plain("What an email window offers now", f"<p><a href='/'>Back</a></p><table><tr><th>Name</th><th>Subject</th><th>Body</th></tr>{rows}</table>")

    @app.get("/log")
    def log():
        rows = "".join(f"<tr><td>{e['at']}</td><td>{html_lib.escape(e['actor_name'])}</td><td>{html_lib.escape(e['summary'])}</td>"
                       f"<td><code>{html_lib.escape(json.dumps(e['details'].get('fields', {}), ensure_ascii=False))}</code></td></tr>" for e in here.log)
        return plain("The action log", f"<p><a href='/'>Back</a></p><table><tr><th>At</th><th>Who</th><th>What</th><th>Old and new values</th></tr>{rows}</table>")

    @app.get("/shared/template-editor.html")
    def editor_page(request: Request):
        s = get_settings().model_copy(update={"ui_look": True, "ui_popups": True, "ui_header": True, "ui_grids": True})
        page = render_page((ROOT / "frontend/shared/template-editor.html").read_text(encoding="utf-8"), s)
        me = who(request)
        links = " · ".join(f"<strong>{html_lib.escape(PEOPLE[k]['name'])}</strong>" if k == me else
                           f"<a href='#' onclick=\"location.href='/as/{k}?back='+encodeURIComponent(location.search.slice(1));return false\">{html_lib.escape(PEOPLE[k]['name'])}</a>"
                           for k in PEOPLE)
        bar = f"<div style='padding:.4rem 1.6rem;background:#fff;border-bottom:1px solid #d7dce2;font:14px system-ui'>Local copy. You are: {links} · <a href='/'>Start page</a></div>"
        return HTMLResponse(page.replace('<main class="cbm-container te">', bar + '<main class="cbm-container te">', 1))

    # --- what every page asks ------------------------------------------------
    @app.get("/healthz")
    def healthz():
        return {"version": "preview", "environment": "dev", "releaseTag": None}

    @app.get("/api/portal/me")
    def me(request: Request):
        p = PEOPLE[who(request)]
        return {"name": p["name"], "userName": p["userName"], "email": p["userName"] + "@example.com", "isAdmin": False,
                "teams": p["teams"], "training": False, "chapter": "Riverside Business Mentors", "links": {}}

    @app.get("/api/portal/preferences/{key}")
    def get_pref(key: str):
        return {"key": key, "value": here.prefs.get(key), "stored": True}

    @app.put("/api/portal/preferences/{key}")
    async def put_pref(key: str, request: Request):
        here.prefs[key] = (await request.json()).get("value")
        return {"key": key, "value": here.prefs[key], "stored": True}

    @app.get("/api/portal/drafts")
    def other_drafts():
        return {"drafts": []}

    @app.get("/api/courses/mine")
    def courses():
        return {"courses": []}

    @app.get("/reporting/api/state")
    def reporting():
        return {"reports": False, "detail": False, "myReports": False}

    @app.get("/api/help/state")
    def help_state():
        return {"available": False}

    @app.post("/api/client-errors")
    async def client_errors(request: Request):
        print("client error:", (await request.body())[:500], flush=True)
        return {"ok": True}

    app.include_router(routes.router)
    app.mount("/shared", StaticFiles(directory=str(ROOT / "frontend/shared")), name="shared")
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    print(f"Open http://localhost:{args.port}/ (Ctrl+C stops it)", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
