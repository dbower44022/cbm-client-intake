"""A local copy of Submission Admin's Feedback figures (topic 124, task 5).

Runs the real application (``create_app``) in dry run with ``HOSTED_FIGURES``,
feedback surveys and the analytics upgrade on, signed in as a member of the
Marketing Admin Team who is not in the Analytics team and not an
administrator. The Feedback page's eight figures are replaced by canned
results, and the queue's calls (``/submissions``, ``/metrics``,
``/replystates``) answer with a few canned submissions. No CRM, no database:
nothing here touches a live system.

Start it (from the repository root)::

    uv run python scripts/dev/hosted_ops_preview.py

Links: http://127.0.0.1:9042/ops/ (the queue, with Feedback figures on its
toolbar) and http://127.0.0.1:9042/ops/figures.html.
``--off`` starts it with ``HOSTED_FIGURES`` off (the button is left out).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

PORT = 9042
USER = {"userName": "mark.marketing", "name": "Mark Marketing", "isAdmin": False, "userId": "u-mm",
        "token": "t", "teams": ["Marketing Admin Team"], "roles": [],
        "teamsNames": {"t1": "Marketing Admin Team"}}

MONTHS = [("2026-01", "Jan 2026"), ("2026-02", "Feb 2026"), ("2026-03", "Mar 2026"), ("2026-04", "Apr 2026"),
          ("2026-05", "May 2026"), ("2026-06", "Jun 2026"), ("2026-07", "Jul 2026"), ("2026-08", "Aug 2026"),
          ("2026-09", "Sep 2026"), ("2026-10", "Oct 2026"), ("2026-11", "Nov 2026"), ("2026-12", "Dec 2026")]


def _canned(key):
    from analytics.registry import rows, scalar, series

    def line(base):
        return series([{"bucket": b, "label": lab, "value": round(base + ((n * 7) % 5) / 4, 1)}
                       for n, (b, lab) in enumerate(MONTHS)], unit="out of 10")

    if key == "feedback_responses":
        return scalar(148, unit="responses")
    if key == "feedback_nps":
        return scalar(46, unit="average 8.4 out of 10, 131 scores")
    if key == "feedback_by_month_mentoring":
        return line(8.0)
    if key == "feedback_by_month_event":
        return line(7.4)
    if key == "feedback_by_month_evaluation":
        return line(8.3)
    if key == "feedback_by_mentor":
        cols = [{"key": "name", "label": "Mentor", "link": True},
                {"key": "responses", "label": "Responses", "align": "right"},
                {"key": "average", "label": "Average", "align": "right"},
                {"key": "nps", "label": "Net promoter score", "align": "right"},
                {"key": "low", "label": "Low scores", "align": "right"}]
        names = ["Priya Desai", "Luis Ortega", "Joe Mentor", "Dana Whitlock", "Sam Okafor", "Renée Dubois"]
        return rows(cols, [{"name": n, "responses": 20 - i * 2, "average": round(9.1 - i * 0.3, 1),
                            "nps": f"{60 - i * 9}", "low": i % 3, "recordId": f"m{i}", "entity": "CMentorProfile"}
                           for i, n in enumerate(names)])
    if key == "feedback_by_event":
        return rows([{"key": "name", "label": "Event", "link": True}],
                    [{"name": "Pricing for small shops", "recordId": "e1", "entity": "CEvent"}])
    if key == "feedback_open_follow_ups":
        cols = [{"key": "received", "label": "Received"}, {"key": "survey", "label": "Survey"},
                {"key": "score", "label": "Score", "align": "right"}, {"key": "about", "label": "About"},
                {"key": "from", "label": "From"}]
        return rows(cols, [
            {"received": "Nov 30, 2026", "survey": "Mentoring feedback", "score": 4, "about": "Riverside Bakery",
             "from": "Ann Baker", "recordId": "r1", "entity": "CSurveyResponse"},
            {"received": "Dec 4, 2026", "survey": "Event feedback", "score": 5, "about": "Pricing for small shops",
             "from": "Tom Reyes", "recordId": "r2", "entity": "CSurveyResponse"},
            {"received": "Dec 11, 2026", "survey": "Evaluation feedback", "score": 3, "about": "Café Éclair",
             "from": "Mei Tanaka", "recordId": "r3", "entity": "CSurveyResponse"}])
    return scalar(0)


_PEOPLE = [("info-request", "completed", "Ann", "Baker", "Riverside Bakery", None),
           ("client-intake", "completed", "Tom", "Reyes", "Reyes Hardware", "2026-12-15 16:00:00"),
           ("info-request", "completed", "Mei", "Tanaka", "Café Éclair", None),
           ("volunteer", "held_duplicate", "Luis", "Ortega", "", None),
           ("info-email", "held_spam", "Dana", "Whitlock", "", None),
           ("partner", "needs_attention", "Sam", "Okafor", "Okafor Logistics", None),
           ("sponsor", "completed", "Renée", "Dubois", "Dubois & Fils", "2026-12-10 12:00:00"),
           ("info-request", "pending", "Priya", "Desai", "Desai Design", None)]
SUBMISSIONS = [
    {"id": f"{i:08x}-0000-4000-8000-000000000000", "form_slug": f, "status": s, "first_name": fn,
     "last_name": ln, "email": f"{fn.lower()}@riverside.example.com", "company": co,
     "received_at": f"2026-12-{10 + i:02d} 14:0{i}:00", "closed_at": closed,
     "close_reason": "Process completed" if closed else None, "attempts": 1, "last_error": None,
     "last_activity_at": f"2026-12-{10 + i:02d} 15:00:00", "last_activity_by": "Mark Marketing",
     "baseState": "closed" if closed else "new"}
    for i, (f, s, fn, ln, co, closed) in enumerate(_PEOPLE)]


def build(off: bool):
    os.environ.update({
        "SESSION_SECRET": "preview", "ESPO_DRY_RUN": "true", "ANALYTICS_ENABLED": "true",
        "ANALYTICS_UPGRADE": "true", "FEEDBACK_SURVEYS": "true",
        "HOSTED_FIGURES": "false" if off else "true",
        "ORGANIZATION_NAME": "Riverside Business Mentors", "ORGANIZATION_ABBREVIATION": "RBM",
    })
    from core.config import get_settings
    get_settings.cache_clear()

    import analytics  # noqa: F401 — registers the page and its metrics
    from analytics.registry import METRIC_REGISTRY, get_metric, get_page
    for panel in get_page("feedback").panels:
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
    import ops.router as orr
    ar.current_user = lambda r, *a, **k: USER
    ar._system_client = lambda s: fake
    ar.client_for = lambda s, u: fake
    orr.current_user = lambda r, *a, **k: USER

    from starlette.responses import JSONResponse

    @app.middleware("http")
    async def canned(request, call_next):
        p = request.url.path
        if p == "/ops/api/submissions":
            counts = {}
            for s in SUBMISSIONS:
                counts[s["status"]] = counts.get(s["status"], 0) + 1
            return JSONResponse({"submissions": SUBMISSIONS, "counts": counts})
        if p == "/ops/api/metrics":
            return JSONResponse({"backlog": 1, "needsAttentionOpen": 1})
        if p == "/ops/api/replystates":
            return JSONResponse({"states": {}})
        return await call_next(request)

    return app


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--off", action="store_true", help="HOSTED_FIGURES off")
    ap.add_argument("--port", type=int, default=PORT)
    args = ap.parse_args()
    import uvicorn
    app = build(args.off)
    print(json.dumps({"queue": f"http://127.0.0.1:{args.port}/ops/",
                      "figures": f"http://127.0.0.1:{args.port}/ops/figures.html"}))
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
