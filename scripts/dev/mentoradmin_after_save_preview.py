"""A local copy of one mentor's record in Mentor Administration, to check what
the page shows after a save (#146, the course walk's steps 6.8, 7.6 and 7.12).

The real page (``mentoradmin/frontend``) with the designed View screen, over
an in-memory mentor, Pat Trainee TW. ``GET /mentoradmin/api/mentors/m1``
answers as the real router does with ``UI_PILOT`` on: the record plus its
View screen, built by the real ``mentoradmin.views.build_view``.
``PUT /mentoradmin/api/mentors/m1`` stores the changes and answers as the
real router does since #146's repair: the record with its View screen as
saved. The rest of the page's requests are
``scripts/dev/grid_history_preview.py``'s canned answers.

To see the page as it was before the repair (the save's answer without the
View screen, the page's files from another checkout, and the record read
again slowly, as on the Association, where it arrived about four seconds
after the save)::

    PREVIEW_OLD=1 PREVIEW_FILES=<old checkout> PREVIEW_READ_DELAY=3 \
        uv run python scripts/dev/mentoradmin_after_save_preview.py 8995

Nothing here touches a live system: no CRM, no database, no sign-in.

Start it (from the repository root)::

    uv run python scripts/dev/mentoradmin_after_save_preview.py

then open http://127.0.0.1:8994/mentoradmin/?mentor=m1
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Any

from fastapi import Request

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/dev"))
PORT = 8994
# Seconds a save and a read of the mentor wait, as a live CRM does (about 1).
SAVE_DELAY = float(os.environ.get("PREVIEW_SAVE_DELAY", "0.8"))
READ_DELAY = float(os.environ.get("PREVIEW_READ_DELAY", "0.8"))
OLD = os.environ.get("PREVIEW_OLD") == "1"          # the save answers without the View screen
FILES = os.environ.get("PREVIEW_FILES", "")         # the page files from another checkout

OPTIONS = {
    "mentorStatus": ["Submitted", "Candidate", "Accepted-Provisional", "Provisional", "Approved", "Active",
                     "Paused", "Inactive", "Departed"],
    "mentorType": ["Mentor", "Member"],
    "areaOfExpertise": ["Business Strategy & Planning", "Marketing", "Finance"],
    "industryExperience": ["Accommodation and Food Services", "Retail", "Manufacturing"],
    "duesStatus": ["Paid", "Unpaid"],
    "cEmploymentStatus": ["Employed", "Retired"],
    "howDidYouHearAboutCBM": ["Other", "A friend"],
}

RECORD: dict[str, Any] = {
    "id": "m1", "name": "Pat Trainee TW", "firstName": "Pat", "lastName": "Trainee TW",
    "emailAddress": "pat.trainee.tw@bma.test", "phoneNumber": "+12165550142",
    "addressPostalCode": "44101", "cbmEmail": "pat.traineetw@bma.test",
    "mentorStatus": "Active", "mentorType": "Mentor", "acceptingNewClients": False,
    "maximumClientCapacity": None, "mentorStatusNotes": "", "description": "", "yearsOfExperience": None,
    "areaOfExpertise": ["Business Strategy & Planning"], "industryExperience": [],
    "industrySector": "Accommodation and Food Services", "mentorBusinessStagePref": ["All"],
    "preferredMeetingProvider": "Google Meet", "ethicsAgreementAccepted": True, "termsAccepted": True,
    "trainingCompleted": False, "publicProfile": False, "cEmploymentStatus": "No",
    "howDidYouHearAboutCBM": "Other", "mentoringWhyInterested": "I ran a small manufacturing business.",
    "mentorStartDate": "2026-12-21", "recordStatus": "Incomplete",
    "contactRecordId": "c1", "contactRecordName": "Pat Trainee TW",
    "assignedUserId": "u1", "assignedUserName": "Pat Trainee TW",
    "createdAt": "2026-12-21 06:52:00", "modifiedAt": "2026-12-21 06:56:00",
    "createdById": "u0", "createdByName": "customapps", "modifiedById": "u9", "modifiedByName": "Mentor Admin",
}


def _record() -> dict[str, Any]:
    out = dict(RECORD)
    out["completeness"] = {"status": "Incomplete", "issues": ["training completed not confirmed"]}
    out["activeClients"] = 0
    return out


def _view() -> dict[str, Any]:
    from mentoradmin import service, views

    fdefs = {f["name"]: {"type": f["type"]} for f in service.EDITABLE_FIELDS}
    for g in views.MENTOR_VIEW.groups:
        for f in g.fields:
            fdefs.setdefault(f.name, {"type": "varchar"})
    return views.build_view(_record(), fdefs, "m1")


def build():
    import grid_history_preview as ghp

    from mentoradmin import service

    plain_settings = ghp._settings

    def settings(ui: bool):
        s = plain_settings(ui)
        return s.model_copy(update={"ui_pilot": True}) if ui else s

    ghp._settings = settings     # the designed View screen and its Edit pop-up (UI_PILOT)
    if not any(m["id"] == "m1" for m in ghp.MENTORS):   # on the roster, to open it from there
        ghp.MENTORS.insert(0, {**ghp.MENTORS[0], "id": "m1", "name": RECORD["name"], "status": "Active",
                               "recordStatus": "Incomplete", "mentorType": "Mentor", "cbmEmail": RECORD["cbmEmail"]})
    if FILES:
        ghp.FILES = Path(FILES).resolve()
    app = ghp.build()
    before = len(app.router.routes)

    @app.get("/mentoradmin/api/fields")
    def fields() -> dict:
        from core.branding import render_text
        return {"fields": [{**f, "label": render_text(f["label"])} for f in service.EDITABLE_FIELDS],
                "options": OPTIONS}

    @app.get("/mentoradmin/api/mentors/m1")
    async def mentor() -> dict:
        await asyncio.sleep(READ_DELAY)
        out = _record()
        out["view"] = _view()
        return out

    @app.put("/mentoradmin/api/mentors/m1")
    async def save(request: Request) -> dict:
        body = await request.json()
        await asyncio.sleep(SAVE_DELAY)
        RECORD.update(body.get("changes") or {})
        print(f"  saved {sorted(body.get('changes') or {})}", flush=True)
        out = _record()
        if not OLD:
            out["view"] = _view()   # as the router answers a save (#146)
        return out

    # Ours first, ahead of the canned answers of the same paths.
    ours = app.router.routes[before:]
    del app.router.routes[before:]
    app.router.routes[0:0] = ours
    return app


def main() -> None:
    import uvicorn

    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    print(f"One mentor's record: http://127.0.0.1:{port}/mentoradmin/?mentor=m1")
    uvicorn.run(build(), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
