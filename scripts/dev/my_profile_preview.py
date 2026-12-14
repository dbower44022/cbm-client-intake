"""A local copy of My Profile, for reviewing looks (prds/my-profile-plan.md).

Serves the real ``mentorprofile/frontend`` files beside the home page and My
Settings of ``scripts/dev/home_page_preview.py``, rendered with every UI
switch on. The page's API calls are answered by the application's own
``mentorprofile.service`` running against a small CRM kept in memory, so the
sections a member is shown and the fields a save may write are decided by the
real code. No CRM, no database, no sign-in: nothing here touches a live
system.

Start it (from the repository root)::

    uv run python scripts/dev/my_profile_preview.py

It prints its links. The sample members, chosen by ``?as=``:

- ``mentor``     Joe Mentor, a mentor: every section and the website preview
- ``member``     Morgan Member, a member typed Member: the sections about the
                 person, no mentoring section and no preview
- ``marketing``  Mark Marketing-Longername, a sign-in with no member record
                 whose User record links a Contact: the Contact's sections
- ``admin``      Avery Administrator, a sign-in with no member record and no
                 Contact: the sign-in's own name, phone and picture

``&header=off`` on a link switches the shared header off (the older menu on
the home page, the page's own header here). What is saved is kept in memory
until the server stops.
"""
from __future__ import annotations

import argparse
import base64
import importlib.util
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, HTTPException, Request, Response  # noqa: E402
from fastapi.responses import HTMLResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from core.branding import render_page, render_text  # noqa: E402
from core.espo import EspoError  # noqa: E402
from mentorprofile import service  # noqa: E402

PORT = 8941

#: What each sample member is, in the page's own words.
KINDS = {"mentor": "a mentor", "member": "a member typed Member",
         "marketing": "a sign-in with no member record (its Contact)",
         "admin": "a sign-in with no member record and no Contact"}

_OPTIONS = {
    "areaOfExpertise": ["Marketing", "Finance", "Operations", "Strategy", "Sales", "Technology"],
    "industryExperience": ["Retail", "Food service", "Manufacturing", "Professional services"],
    "mentorBusinessStagePref": ["Idea", "Start-up", "Growing", "Established"],
    "fluentLanguages": ["English", "Spanish", "French"],
    "preferredMeetingProvider": ["Google Meet", "Zoom Personal Meeting"],
}


def _home():
    spec = importlib.util.spec_from_file_location("home_page_preview", Path(__file__).with_name("home_page_preview.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Crm:
    """The slice of the CRM My Profile reads and writes, in memory."""

    def __init__(self) -> None:
        self.profiles: dict[str, dict[str, Any]] = {
            "mp-joe": {
                "id": "mp-joe", "name": "Joe Mentor", "assignedUserId": "joe", "mentorType": "Mentor",
                "mentorStatus": "Active", "cbmEmail": "joe@example.com", "contactRecordId": "c-joe",
                "profilePhotoId": None, "mentorStartDate": "2021-03-15", "publicProfile": True,
                "acceptingNewClients": True, "mentorTitle": "Retail and marketing mentor",
                "mentorSummary": "Thirty years of running and growing neighbourhood shops.",
                "areaOfExpertise": ["Marketing", "Sales"], "industryExperience": ["Retail"],
                "aboutMentor": "<p>Joe ran three bakeries before he joined us.</p>",
                "yearsOfExperience": 30, "maximumClientCapacity": 4, "mentorPauseStartDate": None,
                "mentorPauseEndDate": None, "mentorBusinessStagePref": ["Start-up", "Growing"],
                "fluentLanguages": ["English"], "preferredMeetingProvider": "Google Meet",
                "zoomPersonalLink": "", "mentorProfessionalBio": "<p>Founder, then area manager.</p>",
                "mentoringWhyInterested": "<p>Someone did it for me.</p>",
                "description": "Sailing on the lake, two grandchildren, slow bread.",
            },
            "mp-morgan": {
                "id": "mp-morgan", "name": "Morgan Member", "assignedUserId": "morgan",
                "mentorType": "Member", "mentorStatus": "Active", "cbmEmail": "morgan@example.com",
                "contactRecordId": "c-morgan", "profilePhotoId": None, "yearsOfExperience": 12,
                "description": "Community theatre and a very old dog.",
                # Left over from before the type changed: never shown to a member.
                "mentorTitle": "A headline from an earlier life", "publicProfile": False,
            },
        }
        self.contacts: dict[str, dict[str, Any]] = {
            "c-joe": {"id": "c-joe", "firstName": "Joe", "lastName": "Mentor",
                      "emailAddress": "joe.personal@example.com", "phoneNumber": "+12165550123",
                      "addressStreet": "1234 Main St", "addressCity": "Lakewood", "addressState": "OH",
                      "addressPostalCode": "44107", "cBirthday": "1958-06-14", "cSpouseName": "Pat",
                      "cLinkedInProfile": "https://www.linkedin.com/in/joe-mentor"},
            "c-morgan": {"id": "c-morgan", "firstName": "Morgan", "lastName": "Member",
                         "emailAddress": "morgan.personal@example.com", "phoneNumber": "+12165550145",
                         "addressStreet": "", "addressCity": "Shaker Heights", "addressState": "OH",
                         "addressPostalCode": "", "cBirthday": "1975-11-02", "cSpouseName": ""},
            "c-mark": {"id": "c-mark", "firstName": "Mark", "lastName": "Marketing-Longername",
                       "emailAddress": "mark.personal@example.com", "phoneNumber": "+12165550167",
                       "addressStreet": "", "addressCity": "", "addressState": "", "addressPostalCode": "",
                       "cBirthday": None, "cSpouseName": ""},
        }
        self.users: dict[str, dict[str, Any]] = {
            "joe": {"id": "joe", "firstName": "Joe", "lastName": "Mentor", "cLinkedContactId": "c-joe"},
            "morgan": {"id": "morgan", "firstName": "Morgan", "lastName": "Member",
                       "cLinkedContactId": "c-morgan"},
            "mark": {"id": "mark", "firstName": "Mark", "lastName": "Marketing-Longername",
                     "phoneNumber": "+12165550167", "avatarId": None, "cLinkedContactId": "c-mark"},
            "avery": {"id": "avery", "firstName": "Avery", "lastName": "Administrator",
                      "phoneNumber": "+12165550189", "avatarId": None, "cLinkedContactId": None},
        }
        self.files: dict[str, tuple[bytes, str]] = {}
        self.signatures: dict[str, str] = {}

    def _table(self, entity: str) -> dict[str, dict[str, Any]]:
        return {"CMentorProfile": self.profiles, "Contact": self.contacts, "User": self.users}[entity]

    async def list(self, entity: str, **kw: Any) -> dict[str, Any]:
        rows = list(self._table(entity).values())[kw.get("offset", 0):]
        return {"list": rows, "total": len(rows)}

    async def get(self, entity: str, record_id: str, select: str | None = None) -> dict[str, Any]:
        rec = self._table(entity).get(record_id)
        if rec is None:
            raise EspoError(f"GET {entity}/{record_id} failed: HTTP 404")
        return dict(rec)

    async def update(self, entity: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        self._table(entity)[record_id].update(payload)
        return dict(self._table(entity)[record_id])

    async def metadata(self, key: str) -> Any:
        if key == "entityDefs.CMentorProfile.fields":
            fields: dict[str, Any] = {n: {"type": "multiEnum", "options": o} for n, o in _OPTIONS.items()}
            for gated in service.FEATURE_GATED_FIELDS:
                fields.setdefault(gated, {"type": "varchar"})
            return fields
        return {"lastName": {"type": "varchar", "required": True}}

    async def action(self, method: str, path: str, payload: Any = None) -> Any:
        return {"user": {}, "acl": {"table": {"User": {"read": "own", "edit": "own"}}}}

    async def upload_attachment(self, *, filename: str, content_type: str, data_base64: str,
                                related_type: str, field: str, role: str = "Attachment") -> str:
        aid = f"att{len(self.files) + 1}"
        self.files[aid] = (base64.b64decode(data_base64), content_type)
        return aid

    async def download_attachment(self, attachment_id: str) -> tuple[bytes, str]:
        return self.files[attachment_id]


def build() -> FastAPI:
    home = _home()
    app: FastAPI = home.build()
    crm = Crm()

    def who(request: Request) -> dict[str, Any]:
        m = home._choice(request)["member"]
        return {"userId": m["userName"], "userName": m["userName"], "name": m["name"],
                "isAdmin": m["isAdmin"]}

    def refused(exc: Exception) -> HTTPException:
        return HTTPException(status_code=400, detail=str(exc))

    @app.get("/mentorprofile/")
    def my_profile(request: Request) -> HTMLResponse:
        q = request.query_params
        c = home._choice(request)
        name = q.get("as") if q.get("as") in home.MEMBERS else c["as"]
        flags = set(c["flags"]) if "as" not in q else set()
        if q.get("header") == "off":
            flags.add("header-off")
        text = (ROOT / "mentorprofile/frontend/index.html").read_text(encoding="utf-8")
        resp = HTMLResponse(render_page(text, home._settings(flags)), headers={"Cache-Control": "no-store"})
        resp.set_cookie("preview", "|".join([name] + sorted(flags)), path="/")
        return resp

    @app.get("/mentorprofile/api/session")
    def session(request: Request) -> dict:
        u = who(request)
        return {"userName": u["userName"], "name": u["name"], "isAdmin": u["isAdmin"],
                "sharedPreview": True}

    @app.get("/mentorprofile/api/fields")
    async def fields(request: Request) -> dict:
        spec = await service.own_fields(crm, who(request)["userId"])
        return {"fields": spec, "options": await service.field_options(crm, spec),
                "required": await service.field_required(crm, spec)}

    @app.get("/mentorprofile/api/profile")
    async def profile(request: Request) -> dict:
        return await service.get_own_profile(crm, who(request)["userId"])

    @app.put("/mentorprofile/api/profile")
    async def profile_update(request: Request) -> dict:
        u = who(request)
        body = await request.json()
        try:
            result = await service.update_own_profile(crm, u["userId"], body.get("changes") or {}, user=u)
        except service.MentorProfileError as exc:
            raise refused(exc)
        result.pop("userChanges", None)
        return result

    @app.post("/mentorprofile/api/photo")
    async def photo_upload(request: Request) -> dict:
        u = who(request)
        body = await request.json()
        try:
            result = await service.set_own_photo(
                crm, u["userId"], filename=body.get("filename") or "", user=u,
                content_type=body.get("contentType") or "", data_base64=body.get("dataBase64") or "")
        except service.MentorProfileError as exc:
            raise refused(exc)
        result.pop("signin", None)
        return result

    @app.get("/mentorprofile/api/photo")
    async def photo(request: Request) -> Response:
        found = await service.get_own_photo(crm, who(request)["userId"])
        if found is None:
            raise HTTPException(status_code=404, detail="No profile photo.")
        return Response(content=found[0], media_type=found[1], headers={"Cache-Control": "no-store"})

    @app.delete("/mentorprofile/api/photo")
    async def photo_delete(request: Request) -> dict:
        u = who(request)
        await service.clear_own_photo(crm, u["userId"], user=u)
        return {"status": "ok"}

    @app.get("/mentorprofile/api/signature")
    def signature(request: Request) -> dict:
        return {"signature": crm.signatures.get(who(request)["userId"], ""), "logoUrl": "", "logoAlt": "logo"}

    @app.put("/mentorprofile/api/signature")
    async def signature_update(request: Request) -> dict:
        body = await request.json()
        crm.signatures[who(request)["userId"]] = body.get("signature") or ""
        return {"status": "ok", "signature": crm.signatures[who(request)["userId"]]}

    @app.post("/mentorprofile/api/preview")
    async def preview(request: Request) -> dict:
        # The website's own drawing of a mentor profile, as the application
        # answers it with the shared preview on (mentorprofile/router.py).
        from website import content

        values = (await request.json()).get("values") or {}
        contact = {k: values.get(k) for k in ("firstName", "lastName", "cLinkedInProfile")}
        mentor = content.mentor_record(values, contact, has_summary=True) or content.mentor_record(
            values, {"firstName": "Your", "lastName": "Name"}, has_summary=True)
        pid = values.get("profilePhotoId") or ""
        return {"html": content.profile_html(mentor, f"/mentorprofile/api/photo?v={pid}" if pid else ""),
                "colors": {}}

    @app.get("/mentorprofile/api/preview.css")
    def preview_css() -> Response:
        return Response((ROOT / "website/static/website.css").read_text(encoding="utf-8"),
                        media_type="text/css", headers={"Cache-Control": "no-store"})

    @app.post("/mentorprofile/api/logout")
    def logout() -> dict:
        return {"status": "ok"}

    @app.get("/mentorprofile/app.js")
    def page_script(request: Request) -> Response:
        # The application fills the chapter's name into a page's script as it
        # serves it (core.branding.BrandedStaticFiles); so does this copy.
        text = (ROOT / "mentorprofile/frontend/app.js").read_text(encoding="utf-8")
        return Response(render_text(text, home._settings(set())), media_type="text/javascript",
                        headers={"Cache-Control": "no-store"})

    app.mount("/mentorprofile", StaticFiles(directory=str(ROOT / "mentorprofile/frontend")),
              name="mentorprofile")
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("My Profile, as each sample member:")
    for name, words in KINDS.items():
        print(f"  {base}/mentorprofile/?as={name}   {words}")
    print("The home page (My Profile is in the menu under the name), as the mentor:")
    print(f"  {base}/?as=mentor")
    print("My Settings (its My details panel links to My Profile), as the mentor:")
    print(f"  {base}/mysettings/?as=mentor")
    print("Add &header=off to a link for the shared header switched off.")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
