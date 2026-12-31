"""A local copy of Submission Admin's "Add mentoring to the existing profile"
(#130, task 3).

The real application and the real delivery (``worker.process_one``) over a CRM
and a submission store kept in memory: nothing here touches a live system.
Four held submissions: a member who registered at /member/ (offered; some
answers left out, and a Yes over a stored No, ruling 130.10), a member matched by the chapter address (offered, beside a
second profile), a mentor's repeat application (not offered), and a held member
registration (Discard only).

Start it (from the repository root)::

    uv run python scripts/dev/add_mentoring_preview.py          # switch on
    uv run python scripts/dev/add_mentoring_preview.py --off    # MEMBER_REGISTRATION off

Link: http://127.0.0.1:9047/ops/ (``--port`` changes it). ``GET /preview/crm``
shows the profiles, the contacts and the applied-to-mentor records as they
stand; ``--no-popups`` shows the page with the UI switches off.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

PORT = 9047
USER = {"userName": "mark.marketing", "name": "Mark Marketing", "isAdmin": False, "userId": "u-mm",
        "token": "t", "teams": ["Marketing Admin Team"], "roles": []}
NOW = datetime.now(timezone.utc)


def _answers(first: str, last: str, email: str, **more) -> dict:
    return {"first_name": first, "last_name": last, "email": email, "confirm_email": email,
            "zip_code": "44113", "phone": "216-555-0144", "contact_preference": "Email",
            "why_volunteer": "I want to help new owners avoid my mistakes.",
            "work_experience": "Twenty years running a print shop.",
            "currently_employed": "Retired", "linkedin_profile": "https://www.linkedin.com/in/example",
            "industry_experience": ["Manufacturing"], "areas_of_expertise": ["Marketing & Branding"],
            "fluent_languages": ["English", "Spanish"], "how_did_you_hear": "Friend or Colleague",
            "terms_accepted": True, "submission_token": f"tok-{email}", **more}


def _held(profile_id: str, name: str, status: str, by: str) -> str:
    return (f"This person already has a mentor profile: {name} ({status}), "
            f"CMentorProfile/{profile_id}. Matched by {by}.")


class Store:
    """The submission store's calls that this page and the delivery make."""

    def __init__(self, crm) -> None:
        self.crm = crm
        contact = "the contact with the email "
        rows = [
            ("volunteer", _answers("Morgan", "Reyes", "morgan.reyes@example.com", preferred_name="Mo",
                                  felony_conviction=True),
             _held("P1", "Morgan Reyes", "Active", contact + "morgan.reyes@example.com")),
            ("volunteer", _answers("Alex", "Kim", "alex.kim@rbm.example.com"),
             _held("P2", "Alex Kim", "Active", "its RBM email, alex.kim@rbm.example.com")),
            ("volunteer", _answers("Jamie", "Fox", "jamie.fox@example.com"),
             _held("P3", "Jamie Fox", "Active", contact + "jamie.fox@example.com")),
            ("member", _answers("Pat", "Office", "pat.office@example.com"),
             "This person already has a member record: Pat Office (Active), CMentorProfile/P4. Matched by "
             "the contact with the email pat.office@example.com. Give them a team in Mentor Administration instead."),
        ]
        self.rows = {}
        for n, (form, payload, why) in enumerate(rows, 1):
            sid = f"{n}a2b3c4d-0000-4000-8000-000000000000"
            self.rows[sid] = {
                "id": sid, "form_slug": form, "status": "held_mentor", "payload": payload, "last_error": why,
                "submission_token": payload["submission_token"], "attempt_count": 1, "comment_count": 0,
                "email": payload["email"], "first_name": payload["first_name"], "last_name": payload["last_name"],
                "company": None, "received_at": NOW - timedelta(hours=n * 5), "closed_at": None,
                "close_reason": None, "last_activity_at": None, "last_activity_by": None, "activity": [],
                "progress": None, "result": None, "delivery_overrides": None, "request_status": None}

    async def list_submissions(self, **kw):
        return [{k: v for k, v in r.items() if k != "payload"} for r in self.rows.values()]

    async def get_submission(self, sid):
        return dict(self.rows[sid]) if sid in self.rows else None

    async def counts_by_status(self):
        return {}

    async def metrics(self):
        return {"backlog": 0, "needsAttentionOpen": 0}

    async def list_comments(self, sid):
        return []

    async def list_activity(self, sid):
        return self.rows[sid]["activity"]

    async def add_activity(self, sid, *, kind, actor, actor_name, summary, **kw):
        self.rows[sid]["activity"].insert(0, {
            "kind": kind, "actor": actor, "actor_name": actor_name, "summary": summary,
            "created_at": datetime.now(timezone.utc)})

    async def record_presence(self, *a, **k):
        return None

    async def recent_presence(self, *a, **k):
        return []

    async def set_delivery_overrides(self, sid, overrides, *, acted_by=None):
        if self.rows[sid]["status"] != "held_mentor":
            return False
        self.rows[sid]["delivery_overrides"] = overrides
        return True

    async def redrive(self, sid, *, acted_by=None):
        self.rows[sid]["status"] = "pending"
        asyncio.get_running_loop().call_later(1.0, lambda: asyncio.ensure_future(self._deliver(sid)))
        return True

    async def _deliver(self, sid):
        import worker
        from core.config import get_settings
        from core.store import Claimed
        r = self.rows[sid]
        await worker.process_one(self, get_settings(), Claimed(
            id=sid, form_slug=r["form_slug"], submission_token=r["submission_token"], payload=r["payload"],
            progress=r["progress"], attempt_count=0, overrides=r["delivery_overrides"]))

    async def save_progress(self, sid, progress):
        self.rows[sid]["progress"] = dict(progress)

    async def mark_completed(self, sid, result, *, auto_close_reason=None):
        self.rows[sid].update(status="completed", result=result, last_error=None,
                              closed_at=datetime.now(timezone.utc), close_reason=auto_close_reason)

    async def mark_failed(self, sid, *, status, error):
        self.rows[sid].update(status=status, last_error=error)

    async def mark_retry(self, sid, *, attempt_count, next_attempt_at, error):
        self.rows[sid].update(status="retry", last_error=error)


def build(on: bool, popups: bool):
    ui = "true" if popups else "false"
    os.environ.update({
        "SESSION_SECRET": "preview", "ESPO_DRY_RUN": "true", "VOLUNTEER_PROFILE_HOLD": "true",
        "MEMBER_REGISTRATION": "true" if on else "false",
        "UI_LOOK": ui, "UI_POPUPS": ui, "UI_HEADER": ui, "UI_GRIDS": ui,
        "ORGANIZATION_NAME": "Riverside Business Mentors", "ORGANIZATION_ABBREVIATION": "RBM"})
    from core.config import get_settings
    get_settings.cache_clear()
    from core import action_log, receipts
    from core.app import create_app
    from forms import ALL_SPECS
    from mentoradmin import registration_store
    from tests.test_campaign_attribution import Crm

    import ops.router as ops
    import worker

    crm = Crm()
    help_text = "<p>Would like to help with: Office and administration</p><p>I ran an office.</p>"
    for pid, cid, name, kind, extra in (
            ("P1", "C1", "Morgan Reyes", "Member", {"mentoringWhyInterested": help_text, "termsAccepted": True}),
            ("P2", "C2", "Alex Kim", "Member", {"cbmEmail": "alex.kim@rbm.example.com", "termsAccepted": True}),
            ("P3", "C3", "Jamie Fox", "Mentor", {}), ("P4", "C4", "Pat Office", "Member", {})):
        first, last = name.split()
        crm.add("Contact", {"id": cid, "firstName": first, "lastName": last, "cContactType": [kind],
                            "emailAddress": f"{first}.{last}@example.com".lower(),
                            "addressPostalCode": "44120" if pid == "P1" else None})
        crm.add("CMentorProfile", {"id": pid, "name": name, "mentorType": kind, "mentorStatus": "Active",
                                   "contactRecordId": cid, "felonyConfiction": False, **extra})
    applied = registration_store.MemoryRegistrationStore()
    registration_store.use(applied)

    async def quiet(*a, **k):
        return None

    receipts.touch_safe = quiet
    action_log.record_action = quiet
    worker._client = lambda settings: crm
    ops._api_client = lambda: crm
    ops.current_user = lambda request: USER

    app = create_app(ALL_SPECS)
    app.state.submission_store = Store(crm)

    @app.get("/preview/crm")
    async def show():
        return {"profiles": crm.rows["CMentorProfile"], "contacts": crm.rows["Contact"],
                "applied": applied.applications, "created": [e for e, _ in crm.creates]}

    # Ahead of the form routes' static mounts.
    app.router.routes.insert(0, app.router.routes.pop())
    return app


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--off", action="store_true", help="MEMBER_REGISTRATION off")
    ap.add_argument("--no-popups", action="store_true", help="the UI switches off")
    ap.add_argument("--port", type=int, default=PORT)
    args = ap.parse_args()
    import uvicorn
    app = build(not args.off, not args.no_popups)
    print(f"http://127.0.0.1:{args.port}/ops/", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
