"""A local copy of Mentor Administration's Send a new temporary password
(topic 149, task 4).

The real record page (``mentoradmin/frontend``) over the in-memory mentor of
``scripts/dev/mentoradmin_after_save_preview.py``, with ``TEMP_PASSWORD_EMAIL``
on: Other Actions ▾ beside Save changes, and the pop-up. The two new endpoints
answer through the real ``mentoradmin.service`` functions, with a fake Google
and a fake shared-mailbox send, so every sentence on screen is the server's
own. Nothing here touches a live system: no CRM, no Google, no email, no
database, no sign-in.

Start it (from the repository root)::

    uv run python scripts/dev/send_new_password_preview.py [port] [case]

``case`` is one of ``match`` (the record's Email is the address Google holds),
``mismatch`` (they differ; the default), ``admin`` (refused), ``norecovery``
(refused), ``mailfails`` (the password is set, the email fails). Then open
http://127.0.0.1:8996/mentoradmin/?mentor=m1 and choose Other Actions ▾,
Send a new temporary password.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/dev"))
PORT = 8996
CASES = ("match", "mismatch", "admin", "norecovery", "mailfails")


class _Client:
    """The mentor and their Contact, as the record page's mentor shows them."""

    def __init__(self, record_email: str) -> None:
        self.profile = {"id": "m1", "name": "Pat Trainee", "cbmEmail": "pat.trainee@cbmentors.org",
                        "contactRecordId": "c1", "mentorType": "Mentor"}
        self.contact = {"id": "c1", "firstName": "Pat", "lastName": "Trainee",
                        "emailAddress": record_email}

    async def get(self, entity, record_id, select=None):
        return dict(self.contact if entity == "Contact" else self.profile)


class _Google:
    def __init__(self, case: str) -> None:
        from core.google_directory import DirectoryUser

        self.user = DirectoryUser(found=True, is_admin=case == "admin",
                                  recovery_email=None if case == "norecovery" else "pat@gmail.com")

    async def get_user(self, email):
        return self.user

    async def set_password(self, email, password):
        print(f"  Google: new password set for {email} (not shown)", flush=True)


def build(case: str):
    import mentoradmin_after_save_preview as base

    from core.config import get_settings
    from mentoradmin import service

    app = base.build()
    before = len(app.router.routes)
    record_email = "pat@gmail.com" if case == "match" else "pat.trainee@outlook.com"
    settings = get_settings().model_copy(update={"ops_mailbox": "info@example.org",
                                                 "temp_password_email": True})

    async def sender(_settings, to, subject, body):
        if case == "mailfails":
            raise RuntimeError("Gmail refused the message (HTTP 429, rate limited)")
        print(f"  email to {to}: {subject}", flush=True)

    @app.get("/mentoradmin/api/session")
    def session() -> dict:
        return {"userName": "mara.admin", "name": "Mara Mentoradmin", "isAdmin": False,
                "docsEnabled": False, "analyticsEnabled": False, "historyEnabled": True,
                "feedbackEnabled": False, "ambassadorEnabled": False, "integrityFaults": False,
                "tempPasswordEmail": True}

    @app.get("/mentoradmin/api/mentors/m1/new-password")
    async def check() -> dict:
        chk = await service.check_new_temp_password(
            _Client(record_email), "m1", directory=_Google(case), settings=settings)
        return {"title": "Send a new temporary password", "canSend": chk.ok,
                "paragraphs": chk.paragraphs(), "email": chk.address,
                "recoveryEmail": chk.recovery_email, "mismatch": chk.mismatch}

    @app.post("/mentoradmin/api/mentors/m1/new-password")
    async def send() -> dict:
        import asyncio

        await asyncio.sleep(0.6)
        out = await service.send_new_temp_password(
            _Client(record_email), "m1", directory=_Google(case), settings=settings, sender=sender)
        out.pop("logLine", None)
        return out

    ours = app.router.routes[before:]
    del app.router.routes[before:]
    app.router.routes[0:0] = ours
    return app


def main() -> None:
    import uvicorn

    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    case = sys.argv[2] if len(sys.argv) > 2 else "mismatch"
    if case not in CASES:
        raise SystemExit(f"case must be one of {', '.join(CASES)}")
    print(f"Send a new temporary password ({case}): http://127.0.0.1:{port}/mentoradmin/?mentor=m1")
    uvicorn.run(build(case), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
