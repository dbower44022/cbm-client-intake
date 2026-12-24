"""A local copy of Ambassador Review's Program figures (topic 124, task 6).

Runs the real application (``create_app``) in dry run with ``HOSTED_FIGURES``,
the Ambassador Program and the analytics upgrade on, signed in as a member of
the program's review team (``AMBASSADOR_REVIEW_TEAMS``) who is not in the
Analytics team and not an administrator. The Ambassador Program page's eleven
figures are replaced by canned results, and the review list's two calls
(``/ambassador/api/session``, ``/ambassador/api/review``) answer with canned
rows. No CRM, no database: nothing here touches a live system.

A drill-down here answers as a live system does for these eleven figures:
each is calculated in code (no builder definition), so the pop-up says it
cannot list the records behind it (``analytics/drill.py``, ``CANNOT_NAME``).
In plain dry run it would instead say there is no CRM connection.

Start it (from the repository root)::

    uv run python scripts/dev/hosted_ambassador_preview.py

Links: http://127.0.0.1:9043/ambassador/review/ (the review list, with
Program figures on its toolbar) and
http://127.0.0.1:9043/ambassador/review/figures.html.
``--off`` starts it with ``HOSTED_FIGURES`` off (the button is left out).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

PORT = 9043
TEAM = "Ambassador Program Team"
USER = {"userName": "rae.review", "name": "Rae Reviewer", "isAdmin": False, "userId": "u-rr",
        "token": "t", "teams": [TEAM, "Mentor Team"], "roles": [],
        "teamsNames": {"t1": TEAM, "t2": "Mentor Team"}}

MONTHS = [("2026-01", "Jan 2026"), ("2026-02", "Feb 2026"), ("2026-03", "Mar 2026"), ("2026-04", "Apr 2026"),
          ("2026-05", "May 2026"), ("2026-06", "Jun 2026"), ("2026-07", "Jul 2026"), ("2026-08", "Aug 2026"),
          ("2026-09", "Sep 2026"), ("2026-10", "Oct 2026"), ("2026-11", "Nov 2026"), ("2026-12", "Dec 2026")]


def _canned(key):
    from analytics.registry import breakdown, rows, scalar, series

    if key == "ambassador_active":
        return scalar(23, unit="ambassadors")
    if key == "ambassador_activities":
        return scalar(187, unit="activities")
    if key == "ambassador_events":
        return scalar(14, unit="reports")
    if key == "ambassador_people_reached":
        return scalar(420, unit="people")
    if key == "ambassador_stories":
        return scalar(9, unit="stories")
    if key == "ambassador_open_follow_ups":
        return scalar(6, unit="open")
    if key == "ambassador_to_review":
        return scalar(4, unit="contacts")
    if key == "ambassador_active_by_month":
        return series([{"bucket": b, "label": lab, "value": 6 + (n * 5) % 9}
                       for n, (b, lab) in enumerate(MONTHS)], unit="ambassadors")
    if key == "ambassador_by_type":
        return breakdown([{"label": "Posted on social media", "value": 64},
                          {"label": "Referred someone", "value": 41},
                          {"label": "Talked with someone", "value": 38},
                          {"label": "Represented us at an event", "value": 22},
                          {"label": "Spoke to a group", "value": 14},
                          {"label": "Something else", "value": 8}])
    if key == "ambassador_referrals":
        return rows([{"key": "kind", "label": "Referred"},
                     {"key": "made", "label": "Referrals made", "align": "right"},
                     {"key": "applied", "label": "Applied", "align": "right"}],
                    [{"kind": "Clients", "made": 27, "applied": 11},
                     {"kind": "Partners", "made": 9, "applied": 3},
                     {"kind": "Funders", "made": 5, "applied": 1}])
    if key == "ambassador_contacts":
        return rows([{"key": "with", "label": "Recorded on"},
                     {"key": "count", "label": "Contacts", "align": "right"}],
                    [{"with": "Partners", "count": 12}, {"with": "Funders", "count": 4},
                     {"with": "Clients", "count": 19}])
    return scalar(0)


def _review_rows():
    people = [("Priya Desai", "Referred someone", ["follow-up"], "Ann Baker", "Riverside Bakery"),
              ("Luis Ortega", "Talked with someone", ["contact"], "Tom Reyes", "Reyes Hardware"),
              ("Joe Mentor", "Posted on social media", ["correction"], "", ""),
              ("Dana Whitlock", "Represented us at an event", ["follow-up", "contact"], "Mei Tanaka", "Café Éclair"),
              ("Sam Okafor", "Referred someone", ["contact"], "Lee Park", "Park Printing")]
    return [{"id": f"a{i}", "reference": f"AMB-PREV000{i}", "receivedAt": f"2026-12-0{i + 1} 15:00:00",
             "activityDate": f"2026-12-0{i + 1}", "kinds": k, "ambassador": a, "activityType": t,
             "name": n, "contactName": n, "organization": o}
            for i, (a, t, k, n, o) in enumerate(people)]


def build(off: bool):
    os.environ.update({
        "SESSION_SECRET": "preview", "ESPO_DRY_RUN": "true", "ANALYTICS_ENABLED": "true",
        "ANALYTICS_UPGRADE": "true", "AMBASSADOR_PROGRAM": "true", "AMBASSADOR_REVIEW_TEAMS": TEAM,
        "HOSTED_FIGURES": "false" if off else "true",
        "ORGANIZATION_NAME": "Riverside Business Mentors", "ORGANIZATION_ABBREVIATION": "RBM",
    })
    from core.config import get_settings
    get_settings.cache_clear()

    import analytics  # noqa: F401 — registers the page and its metrics
    from analytics.registry import METRIC_REGISTRY, get_metric, get_page
    for panel in get_page("ambassador").panels:
        spec = get_metric(panel.metric_key)

        async def compute(ctx, _k=panel.metric_key):
            return _canned(_k)
        METRIC_REGISTRY[panel.metric_key] = replace(spec, compute=compute)

    from core.app import create_app
    from forms import info_request
    app = create_app([info_request.SPEC])
    app.state.analytics_store = None

    from tests.test_analytics_record import FakeEspo
    fake = FakeEspo()
    import analytics.router as ar
    ar.current_user = lambda r, *a, **k: USER
    ar._system_client = lambda s: fake
    ar.client_for = lambda s, u: fake

    from starlette.responses import JSONResponse

    from analytics import drill

    @app.middleware("http")
    async def canned(request, call_next):
        p = request.url.path
        if p == "/ambassador/api/session":
            return JSONResponse({"user": {"name": USER["name"], "userName": USER["userName"]},
                                 "canLog": True, "isReviewer": True, "built": True, "editDays": 14,
                                 "activities": [], "personKinds": [], "referralKinds": [],
                                 "platforms": None, "zip": None, "today": date.today().isoformat(),
                                 "hostedFigures": get_settings().hosted_figures})
        if p == "/ambassador/api/review":
            return JSONResponse({"rows": _review_rows()})
        if p == "/analytics/api/drill" and request.method == "POST":
            body = await request.json()
            if body.get("host") == "ambassador-review" and body.get("page") == "ambassador":
                panel = next((x for x in get_page("ambassador").panels if x.key == body.get("panel")), None)
                return JSONResponse({"available": False, "reason": drill.CANNOT_NAME,
                                     "title": panel.title if panel else ""})
        return await call_next(request)

    return app


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--off", action="store_true", help="HOSTED_FIGURES off")
    ap.add_argument("--port", type=int, default=PORT)
    args = ap.parse_args()
    import uvicorn
    app = build(args.off)
    print(json.dumps({"review": f"http://127.0.0.1:{args.port}/ambassador/review/",
                      "figures": f"http://127.0.0.1:{args.port}/ambassador/review/figures.html"}))
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
