"""A local copy of Leads, Review and a campaign's Recipients with filters that
take several values (#139, task 4; ``prds/139-filter-multi-select-plan.md``).

Serves the real ``campaigns/frontend`` and ``frontend/shared`` files and
canned data, as ``scripts/dev/grid_marketing_preview.py`` does, with two
differences. The setting ``FILTER_SEVERAL`` is on (``?several=0`` turns it
off for this copy, ``?several=1`` on again). And the three grids are answered
by the application's OWN server code, never by a copy of it: Leads, Review,
the export and *select all matching* go through ``campaigns.leads``
(``LeadQuery.from_params``, ``build_where``, ``search``, ``resolve``,
``export_rows``) over a stand-in for the CRM that holds the canned leads, and
Recipients through ``campaigns.router``'s own match and sort. No CRM, no
database, no sign-in: nothing here touches a live system.

One batch is named "Chamber, Spring 2026", so a name that holds a comma can be
ticked beside another. *In a campaign* takes several values too (task 5): the
stand-in answers a campaign's touches for one campaign or several.

Start it (from the repository root)::

    uv run python scripts/dev/filter_several_leads_preview.py

It prints its links. Choices on any page link:

- ``?several=0|1``  the setting off or on (on when the copy starts)
- ``?fresh=1``      forget the remembered filters, sort and widths first
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import JSONResponse, StreamingResponse  # noqa: E402

from campaigns import config as cfg  # noqa: E402
from campaigns import ladder, leads  # noqa: E402
from campaigns import router as campaigns_router  # noqa: E402
from campaigns.service import CampaignError  # noqa: E402

_spec = importlib.util.spec_from_file_location("grid_marketing_preview", Path(__file__).with_name("grid_marketing_preview.py"))
mk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mk)
pilot = mk.pilot

PORT = 9881
STATE = {"several": True}
COMMA_BATCH = "Chamber, Spring 2026"

# A batch whose name holds a comma, on every ninth lead.
for _n, _lead in enumerate(pilot.LEADS):
    if _n % 9 == 0:
        _lead["importBatch"] = COMMA_BATCH
mk.BATCHES.insert(0, dict(mk.BATCHES[0], id="b900", name=COMMA_BATCH, fileName="chamber-spring-2026.csv",
                          rowCount=sum(1 for p in pilot.LEADS if p["importBatch"] == COMMA_BATCH)))

_plain_settings = pilot._settings


def _settings(ui: bool):
    """The copy's settings, with FILTER_SEVERAL as this copy has it now."""
    return _plain_settings(ui).model_copy(update={"filter_several": STATE["several"]})


pilot._settings = _settings


# --- a stand-in for the CRM: the canned leads, asked with the real conditions ---------------------

def _fits(row: dict, clause: dict) -> bool:
    kind, attr, value = clause["type"], clause.get("attribute"), clause.get("value")
    have = row.get(attr) if attr else None
    if kind == "or":
        return any(_fits(row, c) for c in value)
    if kind == "equals":
        return (have or "") == (value or "")
    if kind == "notEquals":
        return (have or "") != (value or "")
    if kind == "in":
        return (have or "") in value
    if kind == "isNull":
        return have in (None, "")
    if kind == "isNotNull":
        return have not in (None, "")
    if kind == "isTrue":
        return bool(have)
    if kind == "contains":
        return pilot._fold(value) in pilot._fold(have)
    if kind == "startsWith":
        return str(have or "").startswith(value)
    if kind == "greaterThanOrEquals":
        return have is not None and (have >= value if isinstance(value, int) else str(have) >= value)
    if kind == "lessThanOrEquals":
        return have is not None and str(have) <= value
    if kind == "isLinked":
        return bool(row.get("campaignIds"))
    if kind == "isNotLinked":
        return not row.get("campaignIds")
    raise ValueError(f"this copy has no answer for the condition {kind}")


class CannedCrm:
    """Enough of the CRM client for ``campaigns.leads``."""

    async def metadata(self, key: str) -> dict:
        names = list(ladder.LINKS) if key.endswith(".links") else list(ladder.FIELDS) + leads.FIT_SELECT.split(",")
        return {n: {} for n in names}

    async def list(self, entity, select="", where=None, max_size=50, offset=0, order_by=None, order=None, **_):
        if max_size > 200:
            raise ValueError("the CRM refuses a list read above 200")
        if entity == cfg.TOUCH:
            # One campaign is asked for by "equals", several by "in" (task 5).
            wanted = next(c["value"] for c in where if c.get("attribute") == "outreachCampaignId")
            wanted = wanted if isinstance(wanted, list) else [wanted]
            rows = [{"id": "t" + p["id"] + c, "prospectId": p["id"], "touchStatus": "Sent"}
                    for p in pilot.LEADS for c in p["campaignIds"] if c in wanted]
        else:
            rows = [p for p in pilot.LEADS if all(_fits(p, c) for c in (where or []))]
            if order_by:
                rows = leads.sort_rows(rows, [(order_by, order or "asc")])
        return {"list": [dict(r) for r in rows[offset:offset + max_size]], "total": len(rows)}


CRM = CannedCrm()


def _refused(exc: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=400)


def build() -> FastAPI:
    app: FastAPI = mk.build()
    api = "/campaigns/api"
    first = len(app.router.routes)

    @app.get(api + "/prospects")
    async def lead_list(request: Request):
        params = campaigns_router._lead_params(request)
        lq = leads.LeadQuery.from_params(params, review_queue=campaigns_router._one(params.get("review")) in ("1", "true"),
                                         me=pilot.ME["userId"], mode=campaigns_router._one(params.get("mode")))
        try:
            return await leads.search(CRM, lq)
        except CampaignError as exc:
            return _refused(exc)

    @app.post(api + "/prospects/bulk/resolve")
    async def lead_resolve(request: Request):
        body = await request.json()
        query = dict(body.get("query") or {})
        lq = leads.LeadQuery.from_params(query, review_queue=bool(body.get("review")), me=pilot.ME["userId"],
                                         mode=campaigns_router._one(query.get("mode")))
        try:
            items = await leads.resolve(CRM, lq)
        except CampaignError as exc:
            return _refused(exc)
        return {"items": items, "count": len(items), "batch": leads.BULK_BATCH}

    @app.get(api + "/prospects/export")
    async def lead_export(request: Request):
        lq = leads.LeadQuery.from_params(campaigns_router._lead_params(request), me=pilot.ME["userId"])
        try:
            rows = await leads.export_rows(CRM, lq)
        except CampaignError as exc:
            return _refused(exc)
        return StreamingResponse(rows, media_type="text/csv; charset=utf-8",
                                 headers={"Content-Disposition": 'attachment; filename="leads.csv"'})

    def _recipient_rows(request: Request) -> list[dict]:
        q = request.query_params
        return [r for r in mk.RECIPIENTS if campaigns_router._match(r, (q.get("q") or "").strip().lower(), q.getlist("status"))]

    @app.get(api + "/campaigns/{campaign_id}/recipients")
    def recipients(campaign_id: str, request: Request):
        q = request.query_params
        found = campaigns_router._sort_recipients(_recipient_rows(request), q.get("sort") or "")
        counts: dict[str, int] = {}
        for r in mk.RECIPIENTS:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        offset, limit = max(0, int(q.get("offset") or 0)), min(200, max(1, int(q.get("limit") or 50)))
        return {"recipients": found[offset:offset + limit], "total": len(found), "all": len(mk.RECIPIENTS),
                "statusCounts": counts, "opensRecorded": True, "offset": offset, "limit": limit, "capped": False}

    @app.get(api + "/campaigns/{campaign_id}/recipients.csv")
    def recipients_csv(campaign_id: str, request: Request):
        text = "Recipient,Reached at,Status\n" + "".join(
            f'"{r["who"]}",{r["reachedAt"]},{r["status"]}\n' for r in _recipient_rows(request))
        return StreamingResponse(iter([text]), media_type="text/csv; charset=utf-8",
                                 headers={"Content-Disposition": 'attachment; filename="recipients.csv"'})

    # These answers come before the canned ones of the copy this one is built on.
    mine = app.router.routes[first:]
    del app.router.routes[first:]
    app.router.routes[0:0] = mine

    @app.middleware("http")
    async def several(request: Request, call_next):
        choice = request.query_params.get("several")
        if choice in ("0", "1"):
            STATE["several"] = choice == "1"
        return await call_next(request)

    return app


def _links(base: str) -> list[tuple[str, str]]:
    rec = mk.CAMPAIGNS[0]["id"]
    return [
        (f"{base}/campaigns/?several=1&fresh=1#prospects", "Leads, the setting on: tick several values in a filter"),
        (f"{base}/campaigns/?several=1#review", "Review, the setting on"),
        (f"{base}/campaigns/record/{rec}?lo=1&several=1", "A campaign's page, the setting on: the Recipients tab's Status"),
        (f"{base}/campaigns/?several=1#prospects?status=Qualified&status=Disqualified&batch=Chamber%2C+Spring+2026",
         "Leads opened by an address that names two statuses and a batch whose name holds a comma"),
        (f"{base}/campaigns/?several=1#prospects?inCampaign={mk.CAMPAIGNS[0]['id']}&inCampaign={mk.CAMPAIGNS[1]['id']}",
         "Leads opened on two campaigns ticked in In a campaign (task 5)"),
        (f"{base}/campaigns/?several=1#prospects?inCampaign={mk.CAMPAIGNS[0]['id']}&inCampaign=no",
         "Leads opened on a campaign ticked beside No campaign yet (task 5)"),
        (f"{base}/campaigns/?several=0&fresh=1#prospects", "Leads, the setting off: every filter takes one value, as before"),
        (f"{base}/campaigns/?several=0#review", "Review, the setting off"),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("Leads, Review and Recipients with filters that take several values:")
    for url, text in _links(base):
        print(f"  {url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
