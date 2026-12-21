"""A local copy of Mentor Administration's training-mentor screens, for review (#146).

Two screens, both with ``TRAINING_MENTORS`` on and the Sandbox address domain
``bma.test`` set in this process only:

- ``/window?stage=provisional`` and ``/window?stage=approved``: the real
  provisioning window (``buildProvisionModal`` cut from
  ``mentoradmin/frontend/app.js`` at each request), fed the events the real
  ``mentoradmin.service`` generators yield for a training applicant, Pat
  Trainee, run against an in-memory CRM and a Google directory that refuses
  every call.
- ``/mentoradmin/``: the whole Mentor Administration page from
  ``scripts/dev/grid_history_preview.py``, whose **Update Mentor Status**
  results gain two training mentors, read by the real
  ``service.verify_mentor_status``.

Nothing here touches a live system: no CRM, no Google, no database, no sign-in.

Start it (from the repository root)::

    uv run python scripts/dev/training_mentors_preview.py
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/dev"))
PORT = 8993

os.environ["TRAINING_MENTORS"] = "true"
os.environ["SANDBOX_ADDRESS_DOMAIN"] = "bma.test"


class _CRM:
    """Just enough of a CRM for one training applicant."""

    def __init__(self, status: str, name: str, first: str, last: str, cbm: str = "") -> None:
        self.profile = {"id": "m1", "name": name, "mentorStatus": status, "assignedUserId": None,
                        "cbmEmail": cbm, "contactRecordId": "c1", "mentorType": "Mentor",
                        "recordStatus": "Incomplete"}
        self.contact = {"id": "c1", "firstName": first, "lastName": last,
                        "emailAddress": f"{first}.{last}@bma.test".lower()}

    async def get(self, entity: str, record_id: str, select: Any = None) -> dict:
        return dict(self.contact) if entity == "Contact" else dict(self.profile)

    async def update(self, entity: str, record_id: str, payload: dict) -> dict:
        if entity != "Contact":
            self.profile.update(payload)
        return dict(self.profile)

    async def create(self, entity: str, payload: dict) -> dict:
        return {"id": "user-new"}

    async def find_one(self, entity: str, attribute: str, value: Any, select: str = "id") -> Any:
        return {"id": "team1", "name": "Mentor Team"} if entity == "Team" else None

    async def list(self, entity: str, **kwargs: Any) -> dict:
        return {"list": []}

    async def metadata(self, key: str) -> Any:
        return None


class _NoGoogle:
    def __getattr__(self, name: str):
        async def refuse(*args: Any, **kwargs: Any) -> None:
            raise RuntimeError(f"Google Workspace was asked: {name}")
        return refuse


async def _events(stage: str) -> list[dict]:
    from mentoradmin import service

    async def nosleep(_s: float) -> None:
        return None

    if stage == "approved":
        crm = _CRM(service.STATUS_APPROVED, "Pat Trainee", "Pat", "Trainee", "pat.trainee@bma.test")
        gen = service.provision_mentor_user_steps(
            crm, crm, "m1", team_name="Mentor Team", directory=_NoGoogle(),
            create_mailbox=True, members_group="allmembers@example.org", sleep=nosleep)
    else:
        crm = _CRM(service.STATUS_ACCEPTED_PROVISIONAL, "Pat Trainee", "Pat", "Trainee")
        gen = service.provision_mentor_email_steps(
            crm, "m1", admin_client=crm, directory=_NoGoogle(), create_mailbox=True,
            members_group="allmembers@example.org", sleep=nosleep)
    return [e async for e in gen]


async def _training_rows() -> list[dict]:
    from mentoradmin import service

    rows = []
    for i, (status, name, first, last, cbm) in enumerate((
        ("Provisional", "Pat Trainee", "Pat", "Trainee", "pat.trainee@bma.test"),
        ("Accepted-Provisional", "Sam Learner", "Sam", "Learner", ""),
    )):
        crm = _CRM(status, name, first, last, cbm)
        row = await service.verify_mentor_status(
            crm, "m1", directory=_NoGoogle(), members_group="allmembers@example.org", metrics=None)
        row["id"] = f"t{i}"
        row["user"] = {"linked": False, "exists": False, "detail": "no login User linked"}
        rows.append(row)
    return rows


WINDOW = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Training mentor window — local copy</title>
<link rel="stylesheet" href="/shared/tokens.css">
<link rel="stylesheet" href="/mentoradmin-files/styles.css">
<link rel="stylesheet" href="/shared/look.css">
</head><body class="cbm-ui-look">
<p style="padding:1rem">Mentor Administration (local copy of the provisioning window only).</p>
<script>
(function () {
  var current = null;
  function openMentor() {}
  var PROV_ICON = { running: "⏳", done: "✓", error: "✗" };
  function escapeHtml(s) { return String(s); }
__CODE__
  var m = buildProvisionModal(__WHAT__, "mentor", __TRAINING__);
  __EVENTS__.forEach(function (ev) { m.onEvent(ev); });
  m.finish();
})();
</script></body></html>
"""


def _code() -> str:
    js = (ROOT / "mentoradmin/frontend/app.js").read_text()
    words = js[js.index("  function setupWords("):js.index("  function rebaseline(")]
    return words + js[js.index("  function buildProvisionModal("):js.index("  function escapeHtml(s)")]


def build():
    import json

    import grid_history_preview as ghp
    from fastapi.responses import HTMLResponse
    from fastapi.staticfiles import StaticFiles

    from core.config import get_settings

    get_settings.cache_clear()
    training = asyncio.run(_training_rows())
    plain_verify = ghp._verify

    def verify() -> dict:
        out = plain_verify()
        out["mentors"] = training + out["mentors"]
        return out

    ghp._verify = verify
    app = ghp.build()

    @app.get("/window", response_class=HTMLResponse)
    def window(stage: str = "provisional", training: int = 1) -> str:
        events = asyncio.run(_events(stage))
        what = "login" if stage == "approved" else "email account"
        return (WINDOW.replace("__CODE__", _code()).replace("__WHAT__", json.dumps(what))
                .replace("__TRAINING__", json.dumps(bool(training)))
                .replace("__EVENTS__", json.dumps(events)))

    app.mount("/mentoradmin-files", StaticFiles(directory=ROOT / "mentoradmin/frontend"), name="mafiles")
    return app


def main() -> None:
    import uvicorn

    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    print(f"Accepted-Provisional window: http://127.0.0.1:{port}/window?stage=provisional")
    print(f"Approved window:             http://127.0.0.1:{port}/window?stage=approved")
    print(f"Update Mentor Status:        http://127.0.0.1:{port}/mentoradmin/  (press Update Mentor Status)")
    uvicorn.run(build(), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
