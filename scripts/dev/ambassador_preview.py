"""A local copy of the Ambassador activity page and its review page, for
reviewing looks and behaviour.

Serves the real ``ambassador/frontend`` and ``frontend/shared`` files and the
**real** ``ambassador/router.py`` — its checks, its delivery and its lists —
over an in-memory CRM and report store (``tests/ambassador_fakes``). No CRM,
no database, no sign-in, no email: nothing here touches a live system, and
everything saved is gone when the server stops.

Start it (from the repository root)::

    uv run python scripts/dev/ambassador_preview.py

It prints its links. The page link takes one choice, which says which of the
new fields the pretend CRM holds (Doug's rulings AP1 to AP8, 12-13-26):

- ``?fields=all``        every field: an event and a success story have a form
  of their own (topic 172 item 3), with the platforms and the ZIP code (default)
- ``?fields=both``       the platforms and the ZIP code only: a CRM without the
  five event and story fields
- ``?fields=none``       neither: the page as it was before the fields
- ``?fields=platforms``  the platforms only
- ``?fields=zip``        the ZIP code only

The choice is kept until another link changes it. The signed-in member is
Joe Mentor, who is also on the program team, so the review page opens too.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ["AMBASSADOR_PROGRAM"] = "true"
os.environ.setdefault("SESSION_SECRET", "preview-only")

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

import ambassador.router as am_router  # noqa: E402
from ambassador import config as cfg  # noqa: E402
from ambassador import service  # noqa: E402
from core.branding import render_page  # noqa: E402
from core.config import Settings  # noqa: E402
from tests.ambassador_fakes import FORM_DEFS, FakeCrm, MemoryReportStore  # noqa: E402

PORT = 8951
SIX = ["Facebook", "LinkedIn", "Instagram", "TikTok", "YouTube", "Other"]
USER = {"userId": "u-joe", "userName": "joe.mentor", "name": "Joe Mentor", "token": "preview",
        "teams": ["Mentor Team", "Marketing Admin Team"]}
FRONT = ROOT / "ambassador" / "frontend"


def _stamp(days: int = 0) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")


def _day(days: int = 0) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")


class PreviewCrm(FakeCrm):
    """The test CRM, answering as a real one does when a field is absent:
    a row never carries a field the CRM does not have."""

    def _seen(self, row: dict) -> dict:
        gone = (() if self.platforms is not None else ("socialPlatforms", "socialPlatformOther")) \
            + (() if self.zip_field else ("zipCode",)) \
            + (() if self.form_fields else tuple(FORM_DEFS))
        return {k: v for k, v in row.items() if k not in gone}

    async def list(self, entity, **kw):
        page = await super().list(entity, **kw)
        return {**page, "list": [self._seen(r) for r in page["list"]]}

    async def get(self, entity, rid, select=None):
        return self._seen(await super().get(entity, rid, select))


def _crm() -> FakeCrm:
    crm = PreviewCrm(platforms=list(SIX), zip_field=True, form_fields=dict(FORM_DEFS))
    crm.add(cfg.MENTOR, id="mp-joe", name="Joe Mentor", assignedUserId="u-joe")
    crm.add(cfg.ACCOUNT, id="co-1", name="Lakeshore Credit Union", cCompanyType=["Partner"])
    crm.add(cfg.CONTACT, id="c-1", name="Trish Callahan", firstName="Trish", lastName="Callahan",
            emailAddress="trish.callahan@example.com", accountId="co-1",
            accountName="Lakeshore Credit Union", cContactType=["Partner"])
    mine = dict(mentorProfileId="mp-joe", mentorProfileName="Joe Mentor")
    crm.add(cfg.ACTIVITY, **mine, activityDate=_day(1), activityType=cfg.LIKED,
            socialPlatforms=["Facebook", "LinkedIn", "Other"], socialPlatformOther="Nextdoor",
            receivedAt=_stamp(1), submissionReference="AMB-POST0001", followUpRequested=True,
            followUpDone=False, note="Please tell me which posts to share next.",
            matchStatus=cfg.M_NO_CONTACT)
    crm.add(cfg.ACTIVITY, **mine, activityDate=_day(2), activityType=cfg.REPRESENTED,
            zipCode="44113", receivedAt=_stamp(2), submissionReference="AMB-EVNT0002",
            eventName="Spring Small Business Fair", eventHost="Lakeshore Chamber", peopleReached=40,
            followUpRequested=True, followUpDone=False, note="The chamber wants a speaker.",
            matchStatus=cfg.M_NO_CONTACT)
    crm.add(cfg.ACTIVITY, **mine, activityDate=_day(3), activityType=cfg.REFERRED,
            enteredName="Sam Baker", enteredEmail="sam@harborbakery.example.com",
            enteredOrganization="Harbor Bakery", personKind=cfg.POTENTIAL_CLIENT,
            zipCode="44107-2210", referralOutcome=cfg.O_NOT_YET, receivedAt=_stamp(3),
            submissionReference="AMB-REFR0003", matchStatus=cfg.M_CREATED)
    for n, (consent, who, org, text) in enumerate((
            ("Yes", "", "Harbor Bakery", "The bakery opened its second shop in June and hired four people."),
            ("No", "Dana Reed", "Reed Framing", "A framing shop doubled its orders after a new website."),
            ("Not asked", "", "Corner Print Studio", "The studio won its first contract with the city."),
            (None, "Ana Ruiz", "", ""))):
        crm.add(cfg.ACTIVITY, **mine, activityDate=_day(4 + n), activityType=cfg.SUCCESS_STORY,
                enteredName=who, enteredOrganization=org, storyText=text, storyConsent=consent,
                receivedAt=_stamp(4 + n), submissionReference=f"AMB-STRY000{n}",
                note="" if text else "A caterer I met has just taken on her first employee.",
                matchStatus=cfg.M_NOT_MATCHED if who else cfg.M_NO_CONTACT)
    crm.add(cfg.ACTIVITY, **mine, activityDate=_day(40), activityType=cfg.LIKED,
            receivedAt=_stamp(40), submissionReference="AMB-OLDP0004",
            matchStatus=cfg.M_NO_CONTACT)
    return crm


def build() -> FastAPI:
    crm, store = _crm(), MemoryReportStore()
    settings = Settings(organization_name="Riverside Business Mentors",
                        organization_abbreviation="RBM", ambassador_program=True)

    # The real router, over the in-memory CRM and store.
    am_router.current_user = lambda request: USER
    am_router.client_for = lambda s, user: crm
    am_router.report_store = lambda s: store
    service.key_client = lambda s: crm

    async def _profile(s, user):
        return "mp-joe"

    async def _nothing(*args, **kwargs):
        return None

    am_router._profile_id = _profile
    am_router._log = _nothing
    import ambassador.notify as notify
    import campaigns.attribution as attribution

    notify.send_shared = _nothing
    attribution.record_lead = _nothing

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.include_router(am_router.router)

    def page(path: Path, request: Request) -> HTMLResponse:
        choice = request.query_params.get("fields")
        if choice in ("all", "both", "none", "platforms", "zip"):
            crm.platforms = list(SIX) if choice in ("all", "both", "platforms") else None
            crm.zip_field = choice in ("all", "both", "zip")
            crm.form_fields = dict(FORM_DEFS) if choice == "all" else None
        return HTMLResponse(render_page(path.read_text(encoding="utf-8"), settings),
                            headers={"Cache-Control": "no-store"})

    @app.get("/ambassador/")
    async def activity_page(request: Request) -> HTMLResponse:
        return page(FRONT / "index.html", request)

    @app.get("/ambassador/review/")
    async def review_page(request: Request) -> HTMLResponse:
        return page(FRONT / "review" / "index.html", request)

    @app.get("/healthz")
    async def healthz() -> dict:
        return {"version": "preview", "environment": "dev"}

    @app.get("/api/courses/mine")
    async def courses() -> dict:
        return {"courses": []}

    @app.post("/api/client-errors")
    async def client_errors() -> dict:
        return {}

    app.mount("/shared", StaticFiles(directory=str(ROOT / "frontend/shared")), name="shared")
    app.mount("/ambassador", StaticFiles(directory=str(FRONT)), name="ambassador")

    @app.middleware("http")
    async def fresh(request: Request, call_next):
        resp = await call_next(request)
        resp.headers["Cache-Control"] = "no-store"
        return resp

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("The Ambassador activity page, on a CRM with every field:")
    print(f"  {base}/ambassador/?fields=all")
    print("On a CRM without the five event and story fields:")
    print(f"  {base}/ambassador/?fields=both")
    print("On a CRM without any of the later fields:")
    print(f"  {base}/ambassador/?fields=none")
    print("One field only:")
    print(f"  {base}/ambassador/?fields=platforms")
    print(f"  {base}/ambassador/?fields=zip")
    print("The review page:")
    print(f"  {base}/ambassador/review/?fields=all")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
