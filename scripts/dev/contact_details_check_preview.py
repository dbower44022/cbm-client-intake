"""A local copy of System Settings with *Check contact details now* (#136, task 3).

Serves the real System Settings page (through
``scripts/dev/grid_ops_setup_preview.py``) and answers its Operations tab with
the **real** job code — ``setup.jobs.run_dry_run`` and ``run_apply``, the real
``core/contact_details_check.py`` — over the in-memory CRM of
``scripts/dev/contact_details_crm.py`` and a job store kept in memory. No CRM,
no database, no sign-in: nothing here touches a live system.

The in-memory CRM starts converted (every contact has its entries), and then
holds three edits "made in the CRM directly" that the check has not seen:

- Claire Dorsett's sending address was replaced by a new one;
- Sam Lee's company was marked inactive and a new company added;
- Dana Ruiz was unlinked from the partner think[box].

Start it (from the repository root)::

    uv run python scripts/dev/contact_details_check_preview.py

Open the link it prints, choose the **Operations** tab, and under *Check
contact details now* press **Dry run**: the list says what it would start and
end. Type a reason and press **Apply the plan**: the list says what it did. A
second Dry run then says nothing differs. ``--off`` starts it with
``CONTACT_DETAILS`` off: the Dry run then answers that it is switched off.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import grid_ops_setup_preview as base  # noqa: E402
import uvicorn  # noqa: E402
from contact_details_crm import Crm, contact  # noqa: E402
from fastapi import HTTPException, Request  # noqa: E402
from fastapi.routing import APIRoute  # noqa: E402

from core import contact_details as cd  # noqa: E402
from core import contact_details_check as check  # noqa: E402
from setup import jobs as jobs_mod  # noqa: E402

PORT = 8973
KEY = "contact_details_check"


class Cfg:
    """The settings the job reads."""
    contact_details = True
    espo_dry_run = False
    espo_api_key = "local"


class MemoryJobs:
    """``setup.jobs.JobStore`` without a database."""

    def __init__(self) -> None:
        self.rows: dict[str, dict[str, Any]] = {}
        self.n = 0

    async def get(self, job_id: str):
        return self.rows.get(job_id)

    async def recent(self, limit: int = 25):
        return sorted(self.rows.values(), key=lambda r: r["started_at"], reverse=True)[:limit]

    async def start(self, spec, mode, *, actor, reason, plan_of=""):
        self.n += 1
        job_id = f"run{self.n:03d}"
        self.rows[job_id] = {"id": job_id, "job_key": spec.key, "mode": mode, "status": jobs_mod.STATUS_RUNNING,
                             "plan_fingerprint": None, "plan_of": plan_of or None, "output": None, "error": None,
                             "reason": reason or None, "actor": actor or None,
                             "started_at": jobs_mod._now(), "finished_at": None}
        return job_id

    async def finish(self, job_id, spec, mode, *, status, output="", error="", plan_fingerprint="",
                     actor="", reason="", plan_of=""):
        self.rows[job_id].update({"status": status, "output": output or None, "error": error or None,
                                  "plan_fingerprint": plan_fingerprint or None, "finished_at": jobs_mod._now()})


def seed() -> Crm:
    crm = Crm()
    for cid, name in (("case", "Case University"), ("acme", "Acme Tools"), ("bake", "Riverside Bakery")):
        crm.put("Account", {"id": cid, "name": name})
    crm.put("Contact", contact(
        "Claire Dorsett", id="claire", emails=("claire.dorsett@case.example", "ced109@case.example"),
        phones=(("+12165550100", "Office"),), companies=(("case", "Director", False),),
        address={"Street": "1 Main St", "City": "Cleveland", "State": "OH", "PostalCode": "44106"}))
    crm.put("Contact", contact("Sam Lee", id="sam", emails=("sam@acme.example",),
                               phones=(("+12165550144", "Mobile"),), companies=(("acme", "Buyer", False),)))
    crm.put("Contact", contact("Dana Ruiz", id="dana", emails=("dana@case.example",)))
    crm.put("Contact", contact("Rosa Rivera", id="rosa", emails=("rosa@riversidebakery.example",),
                               companies=(("bake", "Owner", False),)))
    crm.put("CPartnerProfile", {"id": "p1", "name": "think[box]"})
    crm.link("CPartnerProfile", "p1", "contacts", "claire", "dana")
    crm.put("CEngagement", {"id": "e1", "name": "Riverside Bakery"})
    crm.link("CEngagement", "e1", "engagementContacts", "rosa")
    asyncio.run(check.run(crm, mode=check.MODE_CONVERT, apply=True))
    # Three edits made in the CRM directly, after the conversion.
    crm.records["Contact"]["claire"]["emailAddressData"][1]["emailAddress"] = "claire@thinkbox.example"
    sam = crm.records["Contact"]["sam"]
    sam["accountsIds"] = ["acme", "bake"]
    sam["accountsColumns"] = {"acme": {"role": "Buyer", "isInactive": True},
                              "bake": {"role": "Manager", "isInactive": False}}
    sam["accountId"] = "bake"
    crm.links[("CPartnerProfile", "p1", "contacts")] = ["claire"]
    return crm


def build(on: bool = True) -> Any:
    crm, store = seed(), MemoryJobs()
    Cfg.contact_details = on
    cd.system_client = lambda settings=None: crm
    app = base.build()

    async def jobs():
        rows = [jobs_mod.job_row(r) for r in await store.recent()]
        mine = [j for j in jobs_mod.catalogue() if j["key"] == KEY]
        rest = [j for j in jobs_mod.catalogue() if j["key"] != KEY]
        return {"jobs": mine + rest, "recent": rows, "available": True}

    async def run_job(key: str, request: Request, apply: bool):
        spec = jobs_mod.BY_KEY.get(key)
        if spec is None or key != KEY:
            raise HTTPException(status_code=409, detail="Only Check contact details now runs in this local copy.")
        body = await request.json()
        reason = str(body.get("reason") or "")
        if apply and not reason.strip():        # the real router's own rule and words
            raise HTTPException(status_code=422,
                                detail="Applying a change needs a reason — it is recorded with the run.")
        if apply:
            return await jobs_mod.run_apply(store, spec, Cfg(), plan_id=str(body.get("planId") or ""),
                                            actor=base.ME["name"], reason=reason)
        return await jobs_mod.run_dry_run(store, spec, Cfg(), actor=base.ME["name"], reason=reason)

    async def dry(key: str, request: Request):
        return await run_job(key, request, False)

    async def apply_(key: str, request: Request):
        return await run_job(key, request, True)

    # Ahead of the canned routes and the static mount of the base copy.
    app.router.routes[0:0] = [
        APIRoute("/setup/api/jobs", jobs, methods=["GET"]),
        APIRoute("/setup/api/jobs/{key}/dry-run", dry, methods=["POST"]),
        APIRoute("/setup/api/jobs/{key}/apply", apply_, methods=["POST"]),
    ]
    app.state.crm = crm
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--off", action="store_true", help="start with CONTACT_DETAILS off")
    args = parser.parse_args()
    print("System Settings, Operations tab: Check contact details now"
          + (" (switch off):" if args.off else ":"))
    print(f"  http://localhost:{args.port}/setup/")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(on=not args.off), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
