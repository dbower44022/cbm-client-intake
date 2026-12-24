"""A local copy of the Resources application (#158, task 7), for looking at it
and trying it before it goes anywhere.

It is the real application, asked as a chapter's member asks it, and the real
central system beside it, in one program: ``core.app``, ``resources/``,
``central/resources/`` with its rules and the real check of every upload. Only
three things are stand-ins: the records (in memory, made up, gone when it
stops), the file storage (a folder of its own on a second port, so the browser
meets another site exactly as it will meet the real one, with the same rules
about who may send), and the sign-in. No CRM, no database, no bucket, no AI:
nothing here touches a live system.

Start it (from the repository root)::

    uv run python scripts/dev/resources_preview.py

and open the address it prints. That first page switches between an ordinary
member and a committee member, and between the central system answering, down,
and too old to offer Resources, and between a fast and a slow line.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import io
import os
import re
import secrets
import shutil
import socket
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response  # noqa: E402

PORT = 9158
FILM = Path(__file__).with_name("resources_preview_film.mp4")
PEOPLE = {
    "member": {"userId": "u-mia", "userName": "mia.member", "name": "Mia Member", "isAdmin": False,
               "teams": ["Mentor Team"], "roles": [], "token": "t"},
    "committee": {"userId": "u-carl", "userName": "carl.committee", "name": "Carl Committee", "isAdmin": False,
                  "teams": ["Mentor Team", "Marketing Admin Team"], "roles": [], "token": "t"},
}
STATE = {"central": "up", "line": "fast"}


# --- the file storage, on a port of its own ---------------------------------------------------


class Folder:
    """The parts of ``central.resources.files.Storage`` the application calls,
    over a folder. A link works for its time and for its one purpose."""

    def __init__(self, base: str) -> None:
        self.base, self.dir = base, Path(tempfile.mkdtemp(prefix="resources-preview-"))
        self.kinds: dict[str, str] = {}
        self.links: dict[str, dict] = {}

    def path(self, key: str) -> Path:
        return self.dir / hashlib.sha256(key.encode()).hexdigest()

    def _link(self, seconds: int, **what):
        from central.resources import files

        token = secrets.token_urlsafe(24)
        self.links[token] = {**what, "until": time.time() + seconds}
        headers = {"content-type": what["kind"], "x-amz-acl": "private"} if what["method"] == "PUT" else {}
        return files.Link(url=f"{self.base}/{token}", seconds=seconds, headers=headers)

    async def upload_link(self, key, *, size, content_type, limit, seconds):
        return self._link(seconds, method="PUT", key=key, kind=content_type, size=size)

    async def reading_link(self, key, *, name, content_type, seconds, play=False):
        from central.resources import files

        return self._link(seconds, method="GET", key=key, kind=content_type,
                          name=files.disposition(name, play=play))

    def put(self, key: str, body: bytes, kind: str) -> None:
        self.path(key).write_bytes(body)
        self.kinds[key] = kind

    async def stat(self, key):
        from central.resources import files

        if key not in self.kinds:
            raise files.StorageNotFound("There is no such file.")
        p = self.path(key)
        with open(p, "rb") as f:
            etag = hashlib.file_digest(f, "md5").hexdigest()
        return files.StoredFile(key=key, size=p.stat().st_size, content_type=self.kinds[key], etag=etag)

    async def stream(self, key, chunk=1 << 20):
        await self.stat(key)
        with open(self.path(key), "rb") as f:
            while piece := f.read(chunk):
                yield piece

    async def move(self, source, target, *, etag):
        from central.resources import files

        if source not in self.kinds:
            there = await self.stat(target)
            if there.etag == etag:
                return there
        if (await self.stat(source)).etag != etag:
            raise files.StorageChanged("The file was replaced after it was checked.")
        self.path(source).rename(self.path(target))
        self.kinds[target] = self.kinds.pop(source)
        return await self.stat(target)

    async def delete(self, key):
        if self.kinds.pop(key, None):
            self.path(key).unlink(missing_ok=True)
        return False


def storage_app(folder: Folder, origin: str):
    """The second site. As the bucket will be: only an upload may come from the
    application's pages, with two headers and no more; reading needs no permission."""
    app = FastAPI()
    cors = {"Access-Control-Allow-Origin": origin, "Access-Control-Allow-Methods": "PUT",
            "Access-Control-Allow-Headers": "content-type, x-amz-acl"}

    def found(token: str, method: str):
        what = folder.links.get(token)
        return what if what and what["method"] == method and what["until"] > time.time() else None

    @app.options("/{token}")
    async def ask(request: Request):
        asked = {h.strip().lower() for h in request.headers.get("access-control-request-headers", "").split(",") if h.strip()}
        good = request.headers.get("origin") == origin and asked <= {"content-type", "x-amz-acl"}
        return Response(status_code=200 if good else 403, headers=cors if good else {})

    @app.put("/{token}")
    async def put(token: str, request: Request):
        what = found(token, "PUT")
        if not what or request.headers.get("content-type") != what["kind"] \
                or request.headers.get("x-amz-acl") != "private" \
                or request.headers.get("content-length") != str(what["size"]):
            return Response("<Error><Code>AccessDenied</Code></Error>", status_code=403, headers=cors)
        part = folder.dir / f"part-{secrets.token_hex(8)}"
        with open(part, "wb") as f:
            async for piece in request.stream():
                f.write(piece)
                if STATE["line"] == "slow":
                    await asyncio.sleep(len(piece) / 150_000)
        part.rename(folder.path(what["key"]))
        folder.kinds[what["key"]] = what["kind"]
        return Response(status_code=200, headers=cors)

    @app.get("/{token}")
    async def get(token: str):
        what = found(token, "GET")
        if not what or what["key"] not in folder.kinds:
            return Response("<Error><Code>AccessDenied</Code></Error>", status_code=403, media_type="application/xml")
        return FileResponse(folder.path(what["key"]), media_type=what["kind"],
                            headers={"Content-Disposition": what["name"]})

    return app


# --- made-up files ------------------------------------------------------------------------------


def pdf(title: str, lines: list[str]) -> bytes:
    def safe(s: str) -> str:
        return re.sub(r"([\\()])", r"\\\1", s.encode("latin-1", "replace").decode("latin-1"))

    text = f"BT /F1 22 Tf 60 760 Td ({safe(title)}) Tj /F1 12 Tf 0 -34 Td 18 TL " + " ".join(
        f"({safe(s)}) Tj T*" for s in lines) + " ET"
    stream = text.encode("latin-1")
    objects = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
               b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
               b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream),
               b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, at = bytearray(b"%PDF-1.4\n"), []
    for n, o in enumerate(objects, 1):
        at.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (n, o)
    start = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % a for a in at)
    return bytes(out + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % start)


def docx(title: str, lines: list[str]) -> bytes:
    from html import escape

    types = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
    paragraphs = "".join(f"<w:p><w:r><w:t>{escape(s)}</w:t></w:r></w:p>" for s in [title, *lines])
    parts = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        f'<Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="{types}"/></Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/document.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{paragraphs}</w:body></w:document>"}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in parts.items():
            z.writestr(name, body)
    return out.getvalue()


TRANSCRIPT = """WEBVTT

00:00.000 --> 00:03.000
Your first meeting.

00:03.000 --> 00:06.000
Listen before you advise.

00:06.000 --> 00:09.000
Agree one goal.

00:09.000 --> 00:12.000
Set the next date.
"""

CATEGORIES = [("Starting a business", "From an idea to the first customer"), ("Money and funding", "Budgets, loans and grants"),
              ("Marketing and sales", "Finding customers and keeping them"), ("Running a business", "People, premises and paperwork"),
              ("For mentors", "How we work with a client")]


async def seed(store, folder: Folder, here: str) -> None:
    """The library: the network's resources, our chapter's own, and work that waits."""
    from central.resources import files
    from central.resources.store import CENTRAL

    now = datetime.now(timezone.utc).replace(microsecond=0)
    cats = {}
    for n, (name, about) in enumerate(CATEGORIES):
        cats[name] = (await store.add("category", {"name": name, "description": about, "position": n, "created_at": now}))["id"]
    carl = {"chapter_id": here, "user_id": "u-carl", "name": "Carl Committee"}
    mia = {"chapter_id": here, "user_id": "u-mia", "name": "Mia Member"}

    async def file(r, v, kind, body, role="main", **more):
        key = files.file_key(r["id"], v["id"])
        if more.get("state", "passed") != "refused":
            folder.put(key, body, files.TYPES[kind])
        await store.add_file({"resource_id": r["id"], "version_id": v["id"], "role": role, "state": "passed",
                              "storage_key": key, "content_type": files.TYPES[kind], "size": len(body), "created_at": now, **more})

    async def make(title, category, audience, about, *, owner=here, kind="pdf", notes=("First version",), inside="",
                   days=60, listed=False, stars=(), url="", draft=False, by=carl, **more):
        r = await store.add("resource", {
            "owner": owner, "from_chapter_id": here, "title": title, "description": about, "audience": audience,
            "category_id": cats.get(category, ""), "status": "draft", "created_at": now - timedelta(days=days),
            "created_by_user_id": by["user_id"], "created_by_name": by["name"], **more})
        for n, note in enumerate(notes, 1):
            when = now - timedelta(days=days - (n - 1) * days // (len(notes) + 1))
            v = await store.add("version", {"resource_id": r["id"], "change_note": note, "video_url": url, "summary": inside,
                                            "created_at": when, "created_by_user_id": by["user_id"], "created_by_name": by["name"]})
            lines = [about, "", inside, "", f"Version {n}. {note}.", "Made up for a local copy; not real advice."]
            if kind == "mp4" and not url:
                await file(r, v, "mp4", FILM.read_bytes())
                await file(r, v, "vtt", TRANSCRIPT.encode(), role="transcript")
            elif not url and kind:
                await file(r, v, kind, (docx if kind == "docx" else pdf)(title, lines))
            if not draft:
                await store.publish(r["id"], v["id"], carl, now=when)
        for n, s in enumerate(stars):
            await store.rate(r["id"], {"chapter_id": here if n % 3 else "elsewhere", "person_kind": "member",
                                       "person_id": f"u-{n}", "engagement_id": ""}, s)
        if listed:
            await store.set_listed(here, r["id"], True, carl)
        return r, v

    c = {"owner": CENTRAL}
    await make("Business plan template", "Starting a business", "clients", "A plan in eight short sections, with a question to answer in each. For a client who has an idea and needs it on paper.",
               kind="docx", listed=True, stars=(5, 5, 4, 5, 4, 5, 5), days=200, inside="Eight sections: the idea, the customer, the competition, the price, the costs, the first year, the people, and what could go wrong. Each has two or three questions and an example from a bakery.",
               notes=("First version", "Added the section on what could go wrong", "Shorter questions, and the bakery example in every section"), **c)
    await make("Cash flow forecast, twelve months", "Money and funding", "clients", "Shows month by month when money comes in and goes out, so a client sees a shortfall before it happens.",
               stars=(5, 4, 4, 3), days=150, notes=("First version", "Corrected the total for December"), inside="A worked example for a seasonal shop, an empty twelve month table, and a page on what to do when a month ends below zero.", **c)
    await make("Your first meeting with a client", "For mentors", "members", "A short film on the first hour with a new client: listen, agree one goal, set the next date.",
               kind="mp4", stars=(5, 5, 5, 4), days=90, inside="Three habits for a first meeting. Listen before you advise. Agree one goal. Set the next date before you leave.", **c)
    await make("Finding your first ten customers", "Marketing and sales", "public", "Ten ways to reach the first people who will pay, none of which needs an advertising budget.",
               stars=(4, 4, 5), days=120, listed=True, inside="Ten methods with the time each one takes. Asking past colleagues comes first; paid advertising is not among them.", **c)
    await make("What a small business loan needs", "Money and funding", "public", "A public television interview with a loan officer about what a bank reads first.",
               url="https://example.org/films/small-business-loans", days=40, inside="A loan officer explains the five papers a bank asks for and why the cash flow forecast is read first.", **c)
    await make("Hiring the first employee", "Running a business", "clients", "A checklist from the advertisement to the first payday.", stars=(4,), days=75, inside="Fourteen steps in order, with the forms each one needs.", **c)
    await make("Ethics for mentors", "For mentors", "members", "What we never do: sell, invest in or take work from a client.", stars=(5, 5), days=300, listed=True,
               notes=("First version", "Clearer words on gifts"), inside="The five rules, a case for each, and whom to ask when unsure.", **c)
    await make("Pricing a service", "Marketing and sales", "clients", "How to work out an hourly price that pays for the hours nobody bills.", stars=(2, 3), days=30, inside="A worked example for a bookkeeper, from yearly costs to an hourly price.", **c)
    # Our chapter's own.
    r, v = await make("Local grants and lenders", "Money and funding", "public", "Every grant and small lender in our county, with who to call.", listed=True, stars=(5, 4), days=80,
                      notes=("First version", "Two new lenders, one closed"), inside="Eleven funders with their limits, deadlines and contacts.")
    await store.add("flag", {"resource_id": r["id"], "version_id": v["id"], "chapter_id": here, "person_kind": "member", "person_id": "u-mia",
                             "engagement_id": "", "note": "The telephone number for the county loan fund is out of date.", "created_at": now - timedelta(days=2), "status": "open"})
    await store.add("flag", {"resource_id": r["id"], "version_id": v["id"], "chapter_id": here, "person_kind": "member", "person_id": "u-mia",
                             "engagement_id": "", "note": "Page one still names last year's deadline.", "created_at": now - timedelta(days=30), "status": "fixed",
                             "reply": "Thank you. Version 2 has the new deadline.", "decided_at": now - timedelta(days=28), "decided_by_name": "Carl Committee"})
    await make("How our chapter matches mentors", "For mentors", "members", "Who decides, how long it takes and what a mentor may ask for.", days=50, inside="The matching steps, with the usual number of days for each.")
    r, v = await make("Market research in one afternoon", "Marketing and sales", "clients", "Five free sources and one afternoon's plan for using them.", days=25, stars=(5,), inside="Census tables, the library's business databases, and three more, with an hour set for each.")
    await store.submit({"resource_id": r["id"], "version_id": v["id"], "chapter_id": here, "note": "Our clients use this every week.", "status": "waiting",
                        "submitted_at": now - timedelta(days=3), "submitted_by_user_id": "u-carl", "submitted_by_name": "Carl Committee"})
    r, v = await make("Shop lease checklist", "Running a business", "clients", "Twenty questions to ask before signing a lease.", days=60, inside="Twenty questions, grouped by rent, repairs and leaving early.")
    await store.add("submission", {"resource_id": r["id"], "version_id": v["id"], "chapter_id": here, "note": "", "status": "returned",
                                   "submitted_at": now - timedelta(days=40), "submitted_by_user_id": "u-carl", "submitted_by_name": "Carl Committee",
                                   "decided_at": now - timedelta(days=35), "decision_note": "Useful. Please take out the county rules, so that it fits every chapter, and send it again."})
    await make("Workshop slides: writing a pitch", "Marketing and sales", "members", "The slides from our autumn workshop.", days=6, draft=True)
    # Two from members: one waits, one whose file was refused.
    await make("One-page budget for a food truck", "Money and funding", "members", "The page I give to every food truck client.", days=1, draft=True, by=mia,
               suggestion="waiting", suggestion_note="Three of my clients asked for something this short. The figures are invented.")
    r, v = await make("Inventory workbook", "Running a business", "members", "Counts stock and warns when to order.", days=4, draft=True, by=mia, kind=None,
                      suggestion="waiting", suggestion_note="It works well for shops.")
    await file(r, v, "xlsx", b"x" * 48_200, state="refused", message="The file carries macros, which are not accepted. Save a copy without macros and send that.")
    await make("My favorite apps", "", "members", "A list of phone apps.", days=20, draft=True, by=mia, suggestion="declined",
               suggestion_note="", suggestion_reply="Thank you. Apps change too quickly for us to keep the list right, so we will not publish this one.")


# --- the program ------------------------------------------------------------------------------------

INDEX = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Local copy: Resources</title><link rel="stylesheet" href="/shared/tokens.css"><style>body{padding:24px;font-size:16px}
li{margin:6px 0}b{color:#173b60}</style></head><body><h1>Local copy: Resources</h1>
<p>You are <b>%(who)s</b>. The central system is <b>%(central)s</b>. The line is <b>%(line)s</b>.</p>
<h3>Open Resources</h3><ul><li><a href="/as/member">as an ordinary member (Mia Member)</a></li>
<li><a href="/as/committee">as a committee member (Carl Committee)</a></li></ul>
<h3>The central system</h3><ul><li><a href="/set/central/up">answers</a></li><li><a href="/set/central/down">is down</a></li>
<li><a href="/set/central/old">is too old to offer Resources</a> (the page is then not there at all)</li></ul>
<h3>The line, for sending a file</h3><ul><li><a href="/set/line/fast">fast</a></li><li><a href="/set/line/slow">slow, 150 KB a second</a></li></ul>
<h3>Files to send</h3><ul><li><a href="/sample/good.docx">a Word document that is accepted</a></li>
<li><a href="/sample/program-inside.docx">a Word document with a file inside it, which is refused</a></li></ul></body></html>"""


def build(port: int):
    os.environ.update({
        "SESSION_SECRET": "local", "APP_BASE_URL": f"http://127.0.0.1:{port}", "DATABASE_URL": "", "ESPO_DRY_RUN": "true",
        "CENTRAL_SERVICES": "true", "CENTRAL_RESOURCES": "true", "CENTRAL_REPORTING": "true", "RESOURCES": "true",
        "CENTRAL_SERVICES_URL": "http://central.local", "SETTINGS_OVERRIDES": "false", "ANTHROPIC_API_KEY": "",
        "UI_LOOK": "true", "UI_POPUPS": "true", "UI_HEADER": "true", "UI_GRIDS": "true", "FILTER_SEVERAL": "true",
        "ORGANIZATION_NAME": "Riverside Business Mentors", "ORGANIZATION_ABBREVIATION": "RBM"})
    from core.crypto import SecretCipher

    os.environ["APP_ENCRYPTION_KEY"] = SecretCipher.generate_key()

    import httpx
    from central import contract
    from central import service as central_service
    from central import store as central_store
    from central.resources import router as central_resources
    from central.resources import service as rules
    from central.resources import store as resource_store
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request
    from reporting import service as reporting
    from reporting import store as link_store_mod
    from resources import router as members
    from resources import service as members_service
    from tests.central_fakes import MemoryChapterStore, MemoryLinkStore, MemoryPeopleStore, MemoryResourceStore

    get_settings.cache_clear()
    settings = get_settings()

    class Library(MemoryResourceStore):
        """The records in memory, with a search nearer to the database's own:
        a word of the text, whatever stands beside it."""

        async def catalogue(self, chapter_id, *, words="", resource_id=""):
            rows = await super().catalogue(chapter_id, resource_id=resource_id)
            wanted = re.findall(r"\w+", words.lower())
            texts = {r["id"]: re.findall(r"\w+", " ".join(
                r[k] or "" for k in ("title", "category_name", "description", "summary")).lower()) for r in rows}
            return [r for r in rows if all(w in texts[r["id"]] for w in wanted)]

    chapters, link, store = MemoryChapterStore(), MemoryLinkStore(), Library()
    folder = Folder(f"http://127.0.0.1:{port + 1}")
    central_store.use(chapters)
    central_store.use_people(MemoryPeopleStore())
    link_store_mod.use(link)
    resource_store.use(store)
    central_resources.use_storage(folder)
    real = create_app([info_request.SPEC])

    async def answer(request: httpx.Request) -> httpx.Response:
        if STATE["central"] == "down":
            raise httpx.ConnectError("down", request=request)
        return await inside.handle_async_request(request)

    inside, post = httpx.ASGITransport(app=real), reporting._post
    transport = httpx.MockTransport(answer)

    async def _post(url, settings, token="", body=None, transport=None):
        return await post(url, settings, token=token, body=body, transport=transport or transport_)
    transport_ = transport
    reporting._post = _post

    async def prepare() -> None:
        chapter = await central_service.add_chapter(chapters, {"name": "Riverside Business Mentors", "abbreviation": "RBM"}, "Local")
        _, code, _ = await central_service.issue_code(chapters, chapter["id"], "Local")
        token = (await central_service.enroll(chapters, {"code": code}, {}))["token"]
        await link.save(central_url="http://central.local", token=SecretCipher(settings.app_encryption_key).encrypt(token),
                        chapter_name=chapter["name"], chapter_status="active", central_api_version=contract.API_VERSION, result="ok")
        await seed(store, folder, chapter["id"])
    asyncio.run(prepare())

    def who(request: Request, key=None):
        return PEOPLE.get(request.cookies.get("as") or "member")
    members.current_user = who

    async def names(settings, ids):
        return {p["userId"]: p["name"] for p in PEOPLE.values() if p["userId"] in set(ids)}
    members_service.member_names = names

    app, prefs = FastAPI(), {}

    @app.get("/")
    async def index(request: Request):
        words = {"up": "answering", "down": "down", "old": "too old to offer Resources"}
        return HTMLResponse(INDEX % {"who": who(request)["name"], "central": words[STATE["central"]], "line": STATE["line"]})

    @app.get("/as/{person}")
    async def sign_in(person: str):
        r = RedirectResponse("/resources/", status_code=303)
        r.set_cookie("as", person if person in PEOPLE else "member")
        return r

    @app.get("/set/{what}/{value}")
    async def switch(what: str, value: str):
        if value in {"central": ("up", "down", "old"), "line": ("fast", "slow")}.get(what, ()):
            STATE[what] = value
            await link.save(central_api_version="1.6" if STATE["central"] == "old" else contract.API_VERSION)
        return RedirectResponse("/", status_code=303)

    @app.get("/sample/{name}")
    async def sample(name: str):
        body = docx("A sample", ["Made up for the local copy."])
        if name != "good.docx":
            out = io.BytesIO(body)
            with zipfile.ZipFile(out, "a") as z:
                z.writestr("word/embeddings/oleObject1.bin", b"MZ a program")
            body = out.getvalue()
        return Response(body, headers={"Content-Disposition": f'attachment; filename="{quote(name)}"'},
                        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

    @app.get("/api/portal/me")
    async def me(request: Request):
        p = who(request)
        return {**{k: p[k] for k in ("name", "userName", "isAdmin", "teams")}, "email": p["userName"] + "@example.org",
                "training": False, "chapter": "Riverside Business Mentors", "apps": [], "directories": [], "pages": [],
                "links": {"docs": "", "trainingCenter": "", "mySettings": None}}

    @app.get("/api/portal/preferences/{key}")
    async def read(key: str, request: Request):
        return {"key": key, "value": prefs.get((who(request)["userId"], key))}

    @app.put("/api/portal/preferences/{key}")
    async def keep(key: str, request: Request):
        prefs[(who(request)["userId"], key)] = (await request.json()).get("value")
        return {"key": key}

    app.mount("/", real)

    async def sweep() -> None:
        """The worker's part: every upload is held to the real rules."""
        while True:
            await asyncio.sleep(2)
            try:
                await rules.check_uploads(store, folder, settings)
            except Exception as exc:  # noqa: BLE001
                print("the check of uploads failed:", exc, flush=True)
    return app, storage_app(folder, f"http://127.0.0.1:{port}"), sweep, folder


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=PORT, help="the storage takes the next one")
    port = ap.parse_args().port
    import uvicorn

    app, files_app, sweep, folder = build(port)

    async def run() -> None:
        def server(a, p):
            return uvicorn.Server(uvicorn.Config(a, host="127.0.0.1", port=p, log_level="warning"))
        first, second = server(app, port), server(files_app, port + 1)
        checking = asyncio.create_task(sweep())
        # A small buffer, so that the bar shows a slow line as it is.
        listen = socket.create_server(("127.0.0.1", port + 1))
        listen.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
        storage = asyncio.create_task(second.serve(sockets=[listen]))
        print(f"Local copy of Resources: http://127.0.0.1:{port}/", flush=True)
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
