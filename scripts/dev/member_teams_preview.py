"""A local copy of Mentor Administration's teams before approval (#130, the
member registration plan's task 2).

The real page and the real ``mentoradmin`` router and service, over an
in-memory CRM with three people and no sign-in: Morgan Reyes, a Member
candidate; Alex Kim, a Member at Provisional who applied to mentor; and Jamie
Fox, a mentor at Provisional. Teams are kept in the in-memory registration
store. Google Workspace is a stand-in that says every mailbox exists.

Nothing here touches a live system: no CRM, no Google, no database, no
sign-in. ``MEMBER_REGISTRATION`` is on in this process only.

Start it (from the repository root)::

    uv run python scripts/dev/member_teams_preview.py            # switch on
    uv run python scripts/dev/member_teams_preview.py --off      # switch off
    uv run python scripts/dev/member_teams_preview.py --tabs     # without the View screen

then open http://127.0.0.1:8996/mentoradmin/?mentor=m1 (m2, m3).
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/dev"))
PORT = 8996
OFF, TABS = "--off" in sys.argv, "--tabs" in sys.argv

os.environ.update({
    "MEMBER_REGISTRATION": "false" if OFF else "true", "UI_PILOT": "false" if TABS else "true",
    "MENTOR_PROVISION_USERS": "true", "RECORD_HISTORY_TAB": "true", "SESSION_SECRET": "local-copy-only",
    # Never the working folder's own settings: this copy has no systems behind it.
    "DATABASE_URL": "", "ESPO_DRY_RUN": "true", "TRAINING_MENTORS": "false",
    "TEMP_PASSWORD_EMAIL": "true", "CONTACT_DETAILS": "false",
})

TEAMS = [{"id": f"t{i}", "name": n} for i, n in enumerate((
    "Analytics Admin Team", "Client Administration Team", "Marketing Admin Team",
    "Mentor Administration Team", "Mentor Team", "Partner Management Team", "Sponsor Management Team"))]
OPTIONS = {
    "mentorStatus": ["Submitted", "Candidate", "Accepted-Provisional", "Provisional", "Approved", "Active",
                     "Paused", "Inactive", "Departed"],
    "mentorType": ["Mentor", "Co-Mentor", "Member"],
    "areaOfExpertise": ["Business Strategy & Planning", "Marketing", "Finance"],
    "industryExperience": ["Retail", "Manufacturing"], "fluentLanguages": ["English", "Spanish"],
    "duesStatus": ["Paid", "Unpaid"], "howDidYouHearAboutCBM": ["Other", "A friend"],
    "departureReason": ["Retired", "Moved"],
}


def _person(pid: str, first: str, last: str, status: str, kind: str, why: str) -> tuple[dict, dict]:
    profile = {"id": pid, "name": f"{first} {last}", "mentorStatus": status, "mentorType": kind,
               "contactRecordId": f"c-{pid}", "contactRecordName": f"{first} {last}", "cbmEmail": "",
               "assignedUserId": None, "assignedUsersIds": [], "assignedUsersNames": {},
               "ethicsAgreementAccepted": kind != "Member", "termsAccepted": True, "trainingCompleted": True,
               "acceptingNewClients": False, "mentoringWhyInterested": why, "recordStatus": "Incomplete",
               "personalEmail": f"{first}.{last}@example.com".lower(),
               "createdAt": "2026-12-20 14:00:00", "modifiedAt": "2026-12-21 15:00:00"}
    contact = {"id": f"c-{pid}", "firstName": first, "lastName": last,
               "emailAddress": f"{first}.{last}@example.com".lower(), "phoneNumber": "+12165550142",
               "addressPostalCode": "44113", "cContactType": [kind]}
    return profile, contact


class CRM:
    """Enough of a CRM for the page's own requests."""

    def __init__(self) -> None:
        self.rows: dict[str, dict[str, dict]] = {"CMentorProfile": {}, "Contact": {}, "User": {}}
        for args in (
            ("m1", "Morgan", "Reyes", "Candidate", "Member",
             "<p>Would like to help with: Office and administration</p><p></p>"
             "<p>I ran the front office of a dental practice for twenty years and have two free days "
             "a week. I have spoken to Dana Whitfield about the office.</p>"),
            ("m2", "Alex", "Kim", "Provisional", "Member",
             "<p>Would like to help with: Partner or funder relations</p><p></p><p>I know most of "
             "the lenders on the west side.</p>"),
            ("m3", "Jamie", "Fox", "Provisional", "Mentor", "<p>I want to give back.</p>"),
        ):
            profile, contact = _person(*args)
            self.rows["CMentorProfile"][profile["id"]] = profile
            self.rows["Contact"][contact["id"]] = contact
        self.log: list[dict] = []

    async def get(self, entity: str, record_id: str, select: Any = None) -> dict:
        return dict(self.rows.get(entity, {}).get(record_id) or {"id": record_id})

    async def update(self, entity: str, record_id: str, payload: dict) -> dict:
        row = self.rows.setdefault(entity, {}).setdefault(record_id, {"id": record_id})
        row.update(payload)
        print(f"  CRM update {entity}/{record_id}: {payload}", flush=True)
        return dict(row)

    async def create(self, entity: str, payload: dict) -> dict:
        rid = f"new-{len(self.rows.setdefault(entity, {})) + 1}"
        self.rows[entity][rid] = {"id": rid, **payload}
        print(f"  CRM create {entity}: {payload}", flush=True)
        return {"id": rid}

    async def find_one(self, entity: str, attribute: str, value: Any, select: str = "id") -> Any:
        rows = TEAMS if entity == "Team" else self.rows.get(entity, {}).values()
        return next((dict(r) for r in rows if r.get(attribute) == value), None)

    async def list(self, entity: str, **kwargs: Any) -> dict:
        rows = TEAMS if entity == "Team" else list(self.rows.get(entity, {}).values())
        return {"list": [dict(r) for r in rows], "total": len(rows)}

    async def metadata(self, key: str) -> Any:
        from mentoradmin import service, views
        if key == "entityDefs.CMentorProfile.fields":
            out = {f["name"]: {"type": f["type"], "options": OPTIONS.get(f["name"])}
                   for f in service.EDITABLE_FIELDS if not f.get("entity")}
            for g in views.MENTOR_VIEW.groups:
                for f in g.fields:
                    out.setdefault(f.name, {"type": "varchar"})
            return out
        if key == "entityDefs.Contact.fields":
            return {"cEmploymentStatus": {"type": "enum", "options": ["Employed", "Retired"]}}
        return None


class Google:
    async def mailbox_status(self, email: str) -> Any:
        from core.google_directory import MailboxStatus
        return MailboxStatus.EXISTS


def build():
    import grid_history_preview as ghp

    from core.config import get_settings
    from core.google_directory import ResolvedGoogle
    from mentoradmin import registration_store, router as ma

    get_settings.cache_clear()
    crm, store = CRM(), registration_store.MemoryRegistrationStore()
    store.applications["m2"] = {"submission_id": "5f3a9c1e-0000-4000-8000-000000000000",
                                "applied_at": datetime(2026, 12, 18, 15, 0, tzinfo=timezone.utc)}
    registration_store.use(store)
    user = {"userId": "u-staff", "userName": "staff", "name": "Staff Member", "isAdmin": False,
            "token": "none", "teams": ["Mentor Administration Team"]}

    async def admin() -> CRM:
        return crm

    async def google(settings: Any) -> Any:
        return ResolvedGoogle(Google(), True, False, "")

    async def record(client: Any, **kw: Any) -> None:
        print(f"  history: {kw.get('summary')} {kw.get('details')}", flush=True)

    ma.current_user = lambda request, key=None: user
    ma.client_for = lambda settings, u: crm
    ma._provision_factory = lambda settings: admin
    ma._resolve_google = google
    ma.action_log.record_action = record

    plain = ghp._settings
    ghp._settings = lambda ui: plain(ui).model_copy(update={"ui_pilot": ui and not TABS})
    ghp.MENTORS[:0] = [{**ghp.MENTORS[0], "id": p["id"], "name": p["name"], "status": p["mentorStatus"],
                        "mentorType": p["mentorType"], "recordStatus": "Incomplete", "cbmEmail": ""}
                       for p in crm.rows["CMentorProfile"].values()]
    app = ghp.build()
    before = len(app.router.routes)
    app.include_router(ma.router)
    real = app.router.routes[before:]
    del app.router.routes[before:]
    # The real record, save, teams, provision and session; the roster and the
    # other lists stay the canned ones.
    keep = [r for r in real if "{mentor_id}" in getattr(r, "path", "")
            and "/history" not in r.path or getattr(r, "path", "").endswith(("/session", "/fields"))]
    app.router.routes[0:0] = keep
    return app


def main() -> None:
    import uvicorn

    port = next((int(a) for a in sys.argv[1:] if a.isdigit()), PORT)
    for who in ("m1 (Morgan Reyes, Member)", "m2 (Alex Kim, Member)", "m3 (Jamie Fox, mentor)"):
        print(f"http://127.0.0.1:{port}/mentoradmin/?mentor={who}")
    uvicorn.run(build(), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
