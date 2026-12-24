"""A local copy of the central system's Resources tab
(prds/158-resources-design-plan.md, task 6), for reading and trying on screen.

It runs the real application with ``CENTRAL_SERVICES`` and ``CENTRAL_RESOURCES``
on, its records and its files in memory, four made-up chapters and made-up
resources in every state. No database, no CRM, no sign-in, no file storage, no
paid call to Claude: a draft summary is a fixed text. Everything is forgotten
when it stops. A file you send is really checked by the application's rules,
within a few seconds.

Three people, each opened by a link that sets the central session directly:

- ``/central/dev/as/both``: Dana Whitfield, Committee and Administrator.
- ``/central/dev/as/committee``: Carla Reyes, Committee.
- ``/central/dev/as/admin``: Ada Morgan, Administrator.

All three come from Riverside, so its submission is theirs to read and not to
decide. Start it from the repository root::

    uv run python scripts/dev/central_resources_preview.py

It prints its links.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import os
import secrets
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from fastapi import Request  # noqa: E402  (module level: the route's annotation is read from here)

PORT = 9069
PEOPLE = {"both": ("u-dana", "dana.whitfield", "Dana Whitfield", ["administrator", "committee"]),
          "committee": ("u-carla", "carla.reyes", "Carla Reyes", ["committee"]),
          "admin": ("u-ada", "ada.morgan", "Ada Morgan", ["administrator"])}
#: Whose history the page may find and remove.
MEMBER_ID, CLIENT_ID = "66f1c0a94d2b7e831", "6712d9be05fa3c447"

#: Five seconds of a plain blue picture, recorded for this script.
FILM = base64.b64decode("""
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
AAAAEG1mcm8AAAAAAAAATA==
""")
DRAFT = ("A short guide for owners who have never written a plan. It explains what a lender looks for on each "
         "line, gives a worked example for a small bakery, and ends with a one-page form to fill in. It suits a "
         "new business and a first meeting with a mentor. (Written by the local copy, not by Claude.)")


class LocalStore:
    """The file storage, in memory. Its links are this program's own, and expire."""

    def __init__(self, base: str) -> None:
        self.base, self.files, self.links = base, {}, {}

    def _link(self, method, key, seconds, **more):
        from central.resources.files import Link

        token = secrets.token_urlsafe(16)
        self.links[token] = {"method": method, "key": key, "until": time.time() + seconds, **more}
        return Link(url=f"{self.base}/central/dev/store/{token}", seconds=seconds, headers=more.get("headers", {}))

    async def upload_link(self, key, *, size, content_type, limit, seconds):
        return self._link("PUT", key, seconds, size=size, headers={"content-type": content_type})

    async def reading_link(self, key, *, name, content_type, seconds, play=False):
        from central.resources.files import disposition

        return self._link("GET", key, seconds, type=content_type, name=disposition(name, play=play))

    async def stat(self, key):
        from central.resources.files import StorageNotFound, StoredFile

        if key not in self.files:
            raise StorageNotFound("There is no such file in the store.")
        data, kind = self.files[key]
        return StoredFile(key=key, size=len(data), content_type=kind, etag=hashlib.md5(data).hexdigest())

    async def move(self, key, to, *, etag=""):
        await self.stat(key)
        self.files[to] = self.files.pop(key)
        return await self.stat(to)

    async def delete(self, key):
        self.files.pop(key, None)

    async def stream(self, key, chunk=1 << 20):
        await self.stat(key)
        data = self.files[key][0]
        for i in range(0, len(data), chunk):
            yield data[i:i + chunk]


class LocalClaude:
    """Answers a draft summary with a fixed text after a moment. Nothing is sent anywhere."""

    def __init__(self) -> None:
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self._stream))

    def _stream(self, **kwargs):
        class Answer:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *exc):
                return False

            async def get_final_message(self):
                await asyncio.sleep(1.2)
                return SimpleNamespace(
                    model=kwargs["model"], stop_reason="end_turn",
                    usage=SimpleNamespace(input_tokens=9_000, output_tokens=300, cache_creation_input_tokens=0,
                                          cache_read_input_tokens=0),
                    content=[SimpleNamespace(type="text", text=DRAFT)])
        return Answer()


def build(base: str):
    # The UI switches on, as the Association's system has them, and the central
    # system alone, as bma-central runs: the header reads the central session.
    os.environ.update(SESSION_SECRET="local-preview-only", CENTRAL_SERVICES="true", CENTRAL_RESOURCES="true",
                      ORGANIZATION_NAME="Riverside Business Mentors", ORGANIZATION_ABBREVIATION="RBM",
                      UI_LOOK="true", UI_POPUPS="true", UI_HEADER="true", UI_GRIDS="true", FILTER_SEVERAL="true",
                      CENTRAL_ONLY="true", ESPO_DRY_RUN="true", RESOURCES_ASSISTANT_DEFAULT_BUDGET="25",
                      ANTHROPIC_API_KEY="", DATABASE_URL="")
    from fastapi.responses import JSONResponse, RedirectResponse, Response

    from central import access, service as chapters_service
    from central import store as central_store
    from central.resources import router as resources_router
    from central.resources import service as resources
    from central.resources import store as resource_store
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request
    from tests.central_fakes import MemoryChapterStore, MemoryPeopleStore, MemoryResourceStore

    get_settings.cache_clear()
    chapters, people, store, files_ = MemoryChapterStore(), MemoryPeopleStore(), MemoryResourceStore(), LocalStore(base)
    central_store.use(chapters)
    central_store.use_people(people)
    resource_store.use(store)
    resources_router.use_storage(files_)
    resources_router.use_claude(LocalClaude())
    riverside = asyncio.run(seed(chapters, people, store, files_, chapters_service))
    app = create_app([info_request.SPEC])

    @app.get("/central/dev/as/{who}")
    async def dev_as(who: str, request: Request):
        uid, user, name, _ = PEOPLE[who]
        now = time.time()
        request.session[access.SESSION_KEY] = {
            "chapterId": riverside["id"], "userId": uid, "userName": user, "name": name,
            "email": f"{user}@example.org", "chapterName": riverside["name"], "signedInAt": now,
            "endsAt": now + 8 * 3600}
        more = "&" + request.url.query if request.url.query else ""
        return RedirectResponse(f"/central/?view=resources{more}", status_code=303)

    @app.api_route("/central/dev/store/{token}", methods=["GET", "PUT"])
    async def dev_store(token: str, request: Request):
        link = files_.links.get(token)
        if not link or link["method"] != request.method or link["until"] < time.time():
            return Response("This link has expired.", status_code=403)
        if request.method == "GET":
            data, _ = files_.files[link["key"]]
            return Response(data, media_type=link["type"], headers={"Content-Disposition": link["name"]})
        data = await request.body()
        if len(data) != link["size"]:
            return Response("Not the size that was announced.", status_code=403)
        files_.files[link["key"]] = (data, request.headers.get("content-type", ""))
        return Response(status_code=200)

    sweeping = asyncio.Lock()

    @app.middleware("http")
    async def check_what_was_sent(request: Request, call_next):
        """The worker's part: a file just sent is checked a few seconds later."""
        answer = await call_next(request)
        if request.url.path.endswith("/uploaded"):
            async def later():
                await asyncio.sleep(4)
                async with sweeping:
                    await resources.check_uploads(store, files_, get_settings())
            app.state.check = asyncio.create_task(later())
        return answer

    @app.get("/central/dev/records")
    async def dev_records():
        """For the browser tests: how many records of each kind."""
        return JSONResponse({k: len(v) for k, v in store.rows.items()})

    # Ahead of the static mount at /central, which would answer first.
    for _ in range(3):
        app.router.routes.insert(0, app.router.routes.pop())
    return app


async def seed(chapters, people, store, files_, chapters_service):
    from central.resources import checks, files
    from central.resources.store import CENTRAL
    from tests.test_central_resources_checks import GOOD

    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)

    def ago(days, hours=0):
        return now - timedelta(days=days, hours=hours)

    ids = {}
    for short, name in (("riverside", "Riverside Business Mentors"), ("lakeside", "Lakeside Mentors"),
                        ("summit", "Summit Valley Business Mentors"), ("harbor", "Harbor City Mentors")):
        c = await chapters_service.add_chapter(chapters, {"name": name}, "Ada Morgan")
        _, code, _ = await chapters_service.issue_code(chapters, c["id"], "Ada Morgan")
        await chapters_service.enroll(chapters, {"code": code}, {})
        ids[short] = c["id"]
    for uid, user, name, roles in PEOPLE.values():
        await people.seen(ids["riverside"], uid, user, name, f"{user}@example.org")
        await people.set_roles(ids["riverside"], uid, roles, by="Ada Morgan")
    await people.seen(ids["lakeside"], MEMBER_ID, "mark.hale", "Mark Hale", "mark.hale@example.org")
    by_name = {"riverside": ("u-rosa", "Rosa Diaz"), "lakeside": (MEMBER_ID, "Mark Hale"),
               "summit": ("u-priya", "Priya Nair"), "harbor": ("u-tom", "Tom Becker")}

    cats = {}
    for i, (name, what) in enumerate((
            ("Starting a business", "Choosing a form, registering, first steps"),
            ("Business planning", "Plans, goals and the numbers behind them"),
            ("Money and accounting", "Cash flow, bookkeeping, taxes and loans"),
            ("Marketing and sales", "Finding customers and keeping them"),
            ("People and hiring", "Employees, contractors and payroll"),
            ("Mentoring", "How members work with clients")), 1):
        cats[name] = (await store.add("category", {"name": name, "description": what, "position": i,
                                                   "created_at": ago(60)}))["id"]
    await store.add("category", {"name": "Pandemic relief", "description": "Programs that have ended",
                                 "position": 9, "created_at": ago(60), "retired_at": ago(20)})

    async def file(r, v, kind, *, role="main", state="passed", size=0, message="", at=None):
        key = files.file_key(r["id"], v["id"])
        data = FILM if kind == "mp4" else GOOD[kind]
        files_.files[key] = (data, files.TYPES[kind])
        await store.add_file({
            "resource_id": r["id"], "version_id": v["id"], "role": role, "state": state, "message": message,
            "storage_key": key if state == "passed" else "", "held_key": key if state == "waiting" else "",
            "content_type": files.TYPES[kind], "size": size or len(data), "created_at": at or ago(3),
            # Held by a worker that is not there, so it goes on being checked.
            "lease_until": now + timedelta(days=30) if state == "waiting" else None})

    async def resource(chapter, title, description, category, audience, *, at=30, owner=None):
        uid, who = by_name[chapter]
        return await store.add("resource", {
            "owner": owner or ids[chapter], "from_chapter_id": ids[chapter], "title": title,
            "description": description, "category_id": cats[category], "audience": audience, "status": "draft",
            "created_by_user_id": uid, "created_by_name": who, "created_at": ago(at)})

    async def version(r, note, *, at, kind="", url="", size=0, summary="", source="person", transcript="",
                      publish=False, who=("u-carla", "Carla Reyes", "riverside"), message=""):
        v = await store.add("version", {
            "resource_id": r["id"], "change_note": note, "video_url": url, "summary": summary,
            "summary_source": source if summary else "", "created_at": ago(at), "created_by_name": who[1],
            "created_by_user_id": who[0], "created_by_chapter_id": ids[who[2]]})
        if kind:
            await file(r, v, kind, size=size, at=ago(at))
        if transcript:
            await file(r, v, "vtt", role="transcript", state=transcript, size=9_400, message=message, at=ago(at))
        if publish:
            await store.publish(r["id"], v["id"], {"chapter_id": ids[who[2]], "user_id": who[0], "name": who[1]},
                                now=ago(at))
        return v

    async def submit(r, v, chapter, note, at, hours=0):
        uid, who = by_name[chapter]
        return await store.submit({"resource_id": r["id"], "version_id": v["id"], "chapter_id": ids[chapter],
                                   "note": note, "status": "waiting", "submitted_at": ago(at, hours),
                                   "submitted_by_user_id": uid, "submitted_by_name": who})

    def of(chapter):
        return (*by_name[chapter], chapter)

    decider = {"chapter_id": ids["summit"], "user_id": "u-omar", "name": "Omar Haddad"}
    carla = {"chapter_id": ids["riverside"], "user_id": "u-carla", "name": "Carla Reyes"}

    # --- submissions ---
    r = await resource("lakeside", "Twelve-month cash flow workbook",
                       "A workbook for planning a year of money in and money out.\n\nThe owner fills in the first month, and "
                       "the workbook carries the balance forward. A second sheet shows the months in which cash runs short.",
                       "Money and accounting", "clients", at=70)
    v = await version(r, "First version", at=69, kind="xlsx", size=48_300, summary="A cash flow workbook.", publish=True,
                      who=of("lakeside"))
    s = await submit(r, v, "lakeside", "Our clients use this every week.", 60)
    await store.decide(s["id"], "returned", decider, "Please lock the total cells: a client who types over one loses the "
                       "formula and does not notice.", now=ago(57))
    v = await version(r, "The totals are locked. A sheet for seasonal businesses is added.", at=2, kind="xlsx", size=61_700,
                      summary="An Excel workbook for planning twelve months of cash. It has a sheet for monthly income and costs, "
                      "a sheet that shows the months in which cash runs short, and one for seasonal businesses. It suits an "
                      "owner who has opening figures and wants to know how much to keep in reserve.", who=of("lakeside"))
    for i, stars in enumerate((5, 4, 5, 5, 3)):
        await store.rate(r["id"], {"chapter_id": ids["lakeside"], "person_kind": "client", "person_id": f"con-{i}",
                                   "engagement_id": f"eng-{i}"}, stars, now=ago(20))
    await submit(r, v, "lakeside", "The totals are locked now, as you asked.", 1, 4)

    r = await resource("harbor", "Reading a profit and loss statement",
                       "A mentor walks through a real statement line by line, and stops at the four lines a lender looks at first.",
                       "Money and accounting", "clients", at=9)
    v = await version(r, "First version", at=8, kind="mp4", size=214_000_000, who=of("harbor"))
    await submit(r, v, "harbor", "Recorded at our March workshop. We have no transcript yet.", 3)

    r = await resource("summit", "How to write a one-page business plan",
                       "Twelve minutes on the questions a one-page plan must answer, with a bakery as the example.",
                       "Business planning", "public", at=12)
    v = await version(r, "First version", at=11, kind="mp4", size=168_000_000, transcript="passed", source="assistant",
                      summary="A twelve-minute video that builds a one-page business plan for a bakery, question by question: the "
                      "customer, the offer, the price, the costs and the first three months. It suits someone with an idea and "
                      "no plan yet.", who=of("summit"))
    await submit(r, v, "summit", "", 5)

    r = await resource("riverside", "First meeting checklist",
                       "What to ask, what to leave alone and what to send afterwards, on one page.", "Mentoring", "members", at=15)
    v = await version(r, "First version", at=14, kind="docx", size=31_200, publish=True, who=of("riverside"),
                      summary="A one-page checklist for a mentor's first meeting with a client.")
    await submit(r, v, "riverside", "Every new mentor here asks for something like this.", 2)

    r = await resource("summit", "Loan application template", "A template that follows the order in which a bank asks.",
                       "Money and accounting", "clients", at=40)
    v = await version(r, "First version", at=39, kind="docx", size=52_000, summary="A loan application template.",
                      who=of("summit"))
    s = await submit(r, v, "summit", "", 30)
    await store.decide(s["id"], "returned", carla, "Page 3 names one bank and its officer. Please take the names out and send "
                       "it again.", now=ago(28))

    r = await resource("harbor", "Holiday party flyer", "The flyer for our own party in December.", "Marketing and sales",
                       "members", at=26)
    v = await version(r, "First version", at=25, kind="png", size=880_000, summary="A flyer.", who=of("harbor"))
    s = await submit(r, v, "harbor", "", 24)
    await store.decide(s["id"], "declined", decider,
                       "This is for one chapter's event, so it stays with that chapter.", now=ago(23))

    # --- the network's resources ---
    async def flagged(r, v, chapter, kind, note, at, person="x"):
        return await store.add("flag", {"resource_id": r["id"], "version_id": v["id"], "chapter_id": ids[chapter],
                                        "person_kind": kind, "person_id": person, "note": note, "created_at": ago(at),
                                        "status": "open"})

    async def stars(r, *given):
        for i, n in enumerate(given):
            await store.rate(r["id"], {"chapter_id": ids["summit"], "person_kind": "member", "person_id": f"u-{i}",
                                       "engagement_id": ""}, n, now=ago(10))

    r = await resource("lakeside", "Business plan template",
                       "A Word template with every part a lender expects, and a line of advice under each heading.",
                       "Business planning", "public", at=120)
    plan = r
    await version(r, "First version", at=118, kind="docx", size=74_000, summary="A plan template.", publish=True, who=of("lakeside"))
    v2 = await version(r, "The advice under each heading is shorter.", at=90, kind="docx", size=71_000,
                       summary="A business plan template.", publish=True, who=of("lakeside"))
    s = await submit(r, v2, "lakeside", "Our most used file.", 85)
    await store.decide(s["id"], "approved", carla, "Thank you. This will save everyone work.", now=ago(82))
    v = await version(r, "A page for the first year's figures is added.", at=35, kind="docx", size=79_500, publish=True,
                      summary="A Word template for a full business plan: summary, market, offer, operations, people and the first "
                      "year's figures. Each heading has a line of advice. It suits an owner preparing for a loan.")
    await stars(r, 5, 5, 4, 5, 4, 5)
    await flagged(r, v, "harbor", "client", "The table on page 6 does not print. The right column is cut off.", 1, "con-77")
    f = await flagged(r, v, "summit", "member", "Page 2 says 2024.", 20)
    await store.change("flag", f["id"], {"status": "fixed", "reply": "Corrected in version 3. Thank you.", "decided_at": ago(18),
                                         "decided_by_name": "Carla Reyes"})

    r = await resource("summit", "Pitch presentation outline", "Ten slides for a five-minute pitch, with notes on what to say.",
                       "Marketing and sales", "clients", at=100, owner=CENTRAL)
    await version(r, "First version", at=80, kind="pptx", size=2_300_000, publish=True,
                  summary="A ten-slide outline for a five-minute pitch.")
    v = await version(r, "The slide on competitors is clearer, and the notes are shorter.", at=0,
                      summary="A ten-slide outline for a five-minute pitch, with notes for the speaker on each slide.")
    await file(r, v, "pptx", state="waiting", size=2_450_000, at=ago(0))
    await stars(r, 4, 3, 4)

    r = await resource("harbor", "Ethics for mentors", "What our code of ethics means in the three situations that come up most.",
                       "Mentoring", "members", at=95, owner=CENTRAL)
    await version(r, "First version", at=75, kind="mp4", size=310_000_000, transcript="passed", publish=True,
                  summary="A video on conflicts of interest, confidentiality and referrals.")
    await version(r, "Recorded again with the new wording on referrals.", at=1, kind="mp4", size=296_000_000,
                  transcript="refused", message=checks.NOT_TEXT, source="assistant",
                  summary="A video on conflicts of interest, confidentiality and referrals, each shown in a short scene.")
    await stars(r, 5, 4)

    r = await resource("riverside", "Marketing plan in five questions", "A short guide with a form to fill in.",
                       "Marketing and sales", "public", at=88, owner=CENTRAL)
    first = await version(r, "First version", at=66, kind="pdf", size=410_000, publish=True,
                          summary="A five-question guide to a first marketing plan.")
    v = await version(r, "The form can be filled in on screen.", at=1, summary="A five-question guide to a first marketing plan, "
                      "with a form.")
    await file(r, v, "pdf", state="refused", size=455_000, message=checks.PDF_CODE, at=ago(1))
    await flagged(r, first, "lakeside", "member",
                  "The link to the state's register on page 3 goes to a page that is gone.", 4, MEMBER_ID)

    r = await resource("lakeside", "Registering a business in ten steps", "A public video from the state's small business office.",
                       "Starting a business", "public", at=77, owner=CENTRAL)
    await version(r, "First version", at=70, url="https://www.example.org/videos/registering-a-business", publish=True,
                  summary="A public video on registering a business.")

    r = await resource("summit", "2023 tax calendar", "The filing dates of 2023.", "Money and accounting", "public", at=300,
                       owner=CENTRAL)
    await version(r, "First version", at=290, kind="pdf", size=120_000, publish=True, summary="Tax dates of 2023.")
    await store.change("resource", r["id"], {"status": "retired", "retired_at": ago(45), "retired_by_name": "Carla Reyes"})

    # --- what people opened, and what the assistant cost ---
    link = await store.add_link({"chapter_id": ids["lakeside"], "engagement_id": "eng-441", "contact_id": CLIENT_ID,
                                 "token_hash": "a" * 64, "status": "active", "sent_by_name": "Mark Hale",
                                 "sent_at": ago(15)})
    for i in range(9):
        await store.add("access", {"at": ago(14 - i), "chapter_id": ids["lakeside"], "person_kind": "client",
                                   "person_id": CLIENT_ID, "engagement_id": "eng-441", "link_id": link["id"],
                                   "resource_id": plan["id"], "action": "download" if i % 3 else "view"})
    await store.rate(plan["id"], {"chapter_id": ids["lakeside"], "person_kind": "client", "person_id": CLIENT_ID,
                                  "engagement_id": "eng-441"}, 5, now=ago(12))
    for i in range(23):
        await store.add("access", {"at": ago(23 - i), "chapter_id": ids["lakeside"], "person_kind": "member",
                                   "person_id": MEMBER_ID, "resource_id": plan["id"], "action": "view"})
    for chapter, limit, spent in (("lakeside", 50, 41.2), ("summit", None, 25.4), ("harbor", 0, 0), ("riverside", None, 3.1)):
        if limit is not None:
            await store.set_chapter(ids[chapter], {"monthly_limit": limit, "updated_at": ago(8), "updated_by": "Ada Morgan"})
        await store.add("ai_use", {"at": now, "chapter_id": ids[chapter], "person_kind": "member", "person_id": "u-1",
                                   "kind": "question", "cost": spent})
    return await chapters.get(ids["riverside"])


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://127.0.0.1:{args.port}"
    app = build(base)
    print(f"Committee and Administrator: {base}/central/dev/as/both")
    print(f"Committee alone:             {base}/central/dev/as/committee")
    print(f"Administrator alone:         {base}/central/dev/as/admin")
    print(f"To remove a history:         Lakeside Mentors, a member {MEMBER_ID} or a client {CLIENT_ID}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
