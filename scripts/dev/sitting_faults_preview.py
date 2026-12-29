"""A local copy for checking the repairs of #150 on screen.

The pages and canned data of ``grid_history_preview.py`` (Client
Administration and Mentor Administration), with two things added:

- Joe Mentor, at 5 of 5 clients, and Una Limitless, who has no limit. Their
  counts come from the application's own ``client_counts_for``.
- Assign works, in memory: the engagement leaves the queue, and the mentor
  gains a client and today's Last Assigned. Give Joe a sixth client, then open
  Review Mentors: Available reads 0 and Last Assigned reads today.

No CRM, no database, no sign-in: nothing here touches a live system. The
campaign page's List label is on ``grid_marketing_preview.py``.

Start it (from the repository root)::

    uv run python scripts/dev/sitting_faults_preview.py
"""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "grid_history_preview", Path(__file__).with_name("grid_history_preview.py"))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

import uvicorn  # noqa: E402
from fastapi import FastAPI  # noqa: E402

PORT = 9150


def _count(m: dict, active: int, cap: int) -> None:
    counted = {m["id"]: {"activeClients": active, "assignedLast30": 1, "lifetimeClients": active + 1}}
    m.update(base.assign_service.client_counts_for(counted, m["id"], cap))


def _mentor(mentor_id: str, name: str, active: int, cap: int) -> dict:
    m = dict(base.MENTORS[0], id=mentor_id, name=name, status="Active", mentorType="Mentor",
             acceptingNewClients=True, cbmEmail=name.lower().replace(" ", ".") + "@example.org",
             lastClientAssigned=base._day(-16))
    _count(m, active, cap)
    return m


def build() -> FastAPI:
    joe, una = _mentor("joe", "Joe Mentor", 5, 5), _mentor("una", "Una Limitless", 3, -1)
    base.MENTORS[:0] = [joe, una]
    base.ACTIVE_FOR_ASSIGN[:0] = [joe, una]
    app = base.build()

    @app.post("/assignments/api/engagements/{engagement_id}/assign")
    async def assign(engagement_id: str, body: dict):
        m = next(x for x in base.MENTORS if x["id"] == body["mentorProfileId"])
        e = next(x for x in base.ENGAGEMENTS if x["id"] == engagement_id)
        e.update(status="Pending Acceptance", mentorId=m["id"], mentorName=m["name"], assignedDate=base._stamp())
        _count(m, (m["activeClients"] or 0) + 1, m["maxCapacity"])
        m["lastClientAssigned"] = base._stamp()
        return {"mentorName": m["name"], "engagementStatus": e["status"], "contactsUpdated": 1,
                "contactsTotal": 1, "reassignmentErrors": []}

    # Ahead of the page files' mount, which would answer first.
    app.router.routes.insert(0, app.router.routes.pop())
    return app


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--port", type=int, default=PORT)
    args = p.parse_args()
    print(f"http://localhost:{args.port}/assignments/  Client Administration\n"
          f"http://localhost:{args.port}/mentoradmin/  Mentor Administration", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
