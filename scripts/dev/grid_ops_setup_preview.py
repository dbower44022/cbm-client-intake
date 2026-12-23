"""A local copy of Submission Admin and System Settings on the grid standard.

Serves the real ``ops/frontend``, ``setup/frontend`` and ``frontend/shared``
files, rendered by ``core.branding.render_page``, and answers the pages' API
calls with canned data. No CRM, no database, no sign-in: nothing here touches
a live system.

The grids (``prds/grid-standard-plan.md``, rulings GS1 to GS11):

- Submission Admin's queue: about 140 submissions, filtered in the browser by
  three declared filters; it opens on every response status but Closed.
- Other correspondence: about 30 threads, search only.
- System Settings, the Settings tab: the real settings registry, read through
  the real ``setup.service.page_payload`` with a dozen canned overrides, as
  ONE table under one toolbar, with the sub-tabs as navigation.
- Show all settings, the environment difference and recent runs: no filter.
- Settings history: about 340 changes, filtered, searched and counted by this
  server from the page's own query parameters, a batch at a time.

A member's filters, sort and column widths are kept in memory until the
server stops, so they survive a reload, as the real preferences do.

Start it (from the repository root)::

    uv run python scripts/dev/grid_ops_setup_preview.py

It prints its links; ``/preview`` lists them too. Choices on any page link:

- ``?ui=off``     every UI switch off, as Cleveland's production has them
- ``?ui=on``      every UI switch on again (the default)
- ``?areas=off``  System Settings without its sub-tabs (``SETTINGS_AREAS`` off)
- ``?areas=on``   with them again (the default)
- ``?integrations=on``  with the Integrations tab (``INTEGRATIONS_TAB``); ``off`` without
- ``?rules=off``  the Reminders tab (``#reminders``) where ``HOME_REMINDER_RULES`` is off; ``on`` with it
- ``?fresh=1``    forget the remembered filters, sort and widths first

Only the grids are canned. Saving a setting is checked by the real
``validate_value`` and the real pre-flight check and kept in memory until the
server stops (#142); running a job and the other actions of these pages
answer with little or nothing.
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from core import config as config_module  # noqa: E402
from core.branding import render_page  # noqa: E402
from core.config import Settings  # noqa: E402
from core.settings_registry import SETTINGS, is_secret  # noqa: E402
from core.settings_store import Override  # noqa: E402
from setup import jobs as jobs_mod  # noqa: E402
from setup.service import page_payload  # noqa: E402

PORT = 9021
ME = {"userName": "pat.admin", "name": "Pat Rivera", "userId": "u0000000000000001"}
PREFS: dict[str, object] = {}
STATE = {"areas": True, "integrations": False, "rules": True}
SAVED: dict[str, str] = {}   # settings saved from the page, until the server stops
NOW = datetime.now(timezone.utc)


def _settings(ui: bool) -> Settings:
    if not ui:
        return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM")
    return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM",
                    ui_look=True, ui_popups=True, ui_header=True, ui_grids=True)


def _iso(days: float = 0.0, minutes: float = 0.0) -> str:
    return (NOW + timedelta(days=days, minutes=minutes)).isoformat()


# --- Submission Admin: about 140 submissions ---------------------------------------
FORMS = ["client-intake", "volunteer", "info-request", "partner", "sponsor", "info-email",
         "event-registration", "prospect-response", "newsletter"]
FIRST = ["Maria", "José", "Anika", "Devon", "Priya", "Tom", "Renée", "Marcus", "Lena", "Omar", "Grace", "Wei"]
LAST = ["Alvarez", "Brooks", "Chen", "Dubois", "Evans", "Fofanah", "García", "Hughes", "Ito", "Jensen", "Kowalski"]
COMPANIES = ["Lakewood Bakery", "Northside Cycles", "Harbor Print Shop", "Cedar Road Dental", "Old Brooklyn Brewing",
             "Tremont Florist", "Shaker Square Books", "West Park Auto", "Detroit Avenue Deli", "Clifton Yoga"]
CLOSE_REASONS = ["Process completed", "Answered by email", "Not actionable", "Duplicate", "Referred elsewhere"]
STAFF = ["Pat Rivera", "Sam Okafor", "Dana Whitfield"]


def _submissions() -> list[dict]:
    rnd = random.Random(471)
    out = []
    for i in range(140):
        form = rnd.choice(FORMS if i % 7 else ["info-request", "info-email"])
        roll = rnd.random()
        closed = None
        request_status = ""
        if form == "info-email" and roll < 0.35:
            status = "held_review"
        elif roll < 0.05:
            status = "needs_attention"
        elif roll < 0.09:
            status = "held_honeypot"
        elif roll < 0.13:
            status = "held_duplicate"
        elif roll < 0.16:
            status = "held_company" if form in ("client-intake", "partner", "sponsor") else "held_duplicate"
        elif roll < 0.18:
            status = "held_mentor" if form == "volunteer" else "pending"
        elif roll < 0.22:
            status = "discarded"
        elif roll < 0.25:
            status = "pending"
        else:
            status = "completed"
        if status == "completed":
            if form not in ("info-request", "info-email") or rnd.random() < 0.55:
                closed = _iso(-rnd.uniform(0, 60))
            else:
                request_status = rnd.choice(["", "", "In Progress", "Responded"])
        if status == "discarded" and rnd.random() < 0.7:
            closed = _iso(-rnd.uniform(0, 60))
        first, last = rnd.choice(FIRST), rnd.choice(LAST)
        acted = rnd.random() < 0.6
        out.append({
            "id": "%08x-0000-4000-8000-%012x" % (rnd.getrandbits(32), i),
            "form_slug": form, "status": status,
            "email": f"{first}.{last}@example.com".lower().replace("é", "e").replace("í", "i"),
            "first_name": first, "last_name": last, "company": rnd.choice(COMPANIES),
            "received_at": _iso(-rnd.uniform(0, 75)),
            "closed_at": closed, "close_reason": rnd.choice(CLOSE_REASONS) if closed else None,
            "request_status": request_status, "baseState": "in_progress" if request_status == "In Progress" else "",
            "last_error": "The CRM refused the Contact: emailAddress is not valid." if status == "needs_attention" else None,
            "last_activity_at": _iso(-rnd.uniform(0, 20)) if acted else None,
            "last_activity_by": rnd.choice(STAFF) if acted else None,
            "resolved_at": closed, "resolved_by": rnd.choice(STAFF) if closed else None,
            "payload": {"first_name": first, "last_name": last, "message": "Could someone call me about a mentor?"},
            "progress": {}, "attempts": 1,
        })
    out.sort(key=lambda r: r["received_at"], reverse=True)
    return out


SUBMISSIONS = _submissions()
REPLY_STATES = ["owed", "waiting", "bounced", "", "", "waiting", "owed"]


def _threads() -> list[dict]:
    rnd = random.Random(31)
    subjects = ["Re: Your workshop registration", "Re: Mentor request received", "Re: Sponsorship invoice",
                "Re: Volunteer orientation", "Question about the webinar link", "Re: Partner agreement",
                "Out of office", "Re: Thank you for meeting with us"]
    out = []
    for i in range(31):
        first, last = rnd.choice(FIRST), rnd.choice(LAST)
        out.append({"threadId": f"t{i:04d}", "withName": f"{first} {last}",
                    "withAddress": f"{first}.{last}@example.com".lower(), "subject": rnd.choice(subjects),
                    "snippet": "Thanks for getting back to me. I had one more question about the date.",
                    "lastAt": _iso(-rnd.uniform(0, 40)), "awaitingReply": rnd.random() < 0.4})
    out.sort(key=lambda t: t["lastAt"], reverse=True)
    return out


THREADS = _threads()


# --- System Settings ----------------------------------------------------------------
class _Store:
    """The canned overrides, in the shape ``page_payload`` reads."""

    async def load(self) -> dict[str, Override]:
        soon, past = NOW + timedelta(days=9), NOW - timedelta(days=3)
        picks = [s.key for s in SETTINGS if s.kind == "bool" and not is_secret(s.key)]
        rnd = random.Random(7)
        rnd.shuffle(picks)
        out = {}
        for n, key in enumerate(picks[:12]):
            out[key] = Override(
                key=key, value="true", reason="Switched on for the pilot", updated_at=NOW, updated_by=ME["userName"],
                temporary=n in (1, 5, 8), review_at=(past if n == 5 else soon) if n in (1, 5, 8) else None,
                scope_teams=("Marketing Admin Team",) if n in (2, 8) else ())
        for key, value in SAVED.items():
            out[key] = Override(key=key, value=value, reason="Saved in the local copy",
                                updated_at=NOW, updated_by=ME["userName"])
        return out


def _history() -> list[dict]:
    rnd = random.Random(99)
    keys = [s.key for s in SETTINGS]
    reasons = ["Switched on for the pilot", "Requested by the board", "Rolled back after the incident",
               "Trial for the Marketing team", "Matches the other environment", ""]
    out = []
    for i in range(340):
        key = rnd.choice(keys[:60]) if i % 3 else rnd.choice(keys)
        action = rnd.choice(["set", "set", "set", "clear", "revert"])
        secret = is_secret(key)
        old, new = rnd.choice(["true", "false", "30", "900", "info@example.com"]), rnd.choice(["true", "false", "45", "1800"])
        out.append({"key": key, "oldValue": "(secret set)" if secret else old,
                    "newValue": None if action == "clear" else ("(secret set)" if secret else new),
                    "action": action, "reason": rnd.choice(reasons), "actor": rnd.choice(["pat.admin", "sam.okafor", "dana.w"]),
                    "at": (NOW - timedelta(days=i * 1.1, minutes=rnd.uniform(0, 600))).isoformat()})
    return out


HISTORY = _history()


def _history_matches(h: dict, key: str, q: str, since: str) -> bool:
    if key and h["key"] != key:
        return False
    if since:
        try:
            if datetime.fromisoformat(h["at"]) < datetime.fromisoformat(since.replace("Z", "+00:00")):
                return False
        except ValueError:
            pass
    text = " ".join(str(h[k] or "") for k in ("key", "oldValue", "newValue", "reason", "actor", "action")).lower()
    return all(w in text for w in q.lower().split())


def _runs() -> list[dict]:
    rnd = random.Random(5)
    out = []
    for i in range(25):
        job = rnd.choice(jobs_mod.JOBS)
        out.append({"id": f"run{i:03d}", "key": job.key, "name": job.name, "mode": rnd.choice(["dry-run", "apply"]),
                    "status": rnd.choice(["done", "done", "done", "failed"]),
                    "output": "Checked 211 records.\n3 would change.\n" if i % 4 else "", "error": "",
                    "reason": rnd.choice(["", "Weekly sweep", "After the CRM change"]),
                    "actor": "pat.admin", "startedAt": _iso(-i * 0.8), "finishedAt": _iso(-i * 0.8, 1),
                    "fingerprint": "", "planOf": ""})
    return out


RUNS = _runs()


def _diff() -> dict:
    rnd = random.Random(3)
    specs = [s for s in SETTINGS if not is_secret(s.key)]
    rnd.shuffle(specs)
    rows = []
    for n, s in enumerate(specs[:28]):
        rows.append({"key": s.key, "label": s.label, "group": s.group,
                     "local": rnd.choice(["true", "900", "info@example.com", None]),
                     "peer": rnd.choice(["false", "1800", "hello@example.org"]),
                     "secret": False, "kind": "value", "localOverridden": n % 3 == 0, "peerOverridden": n % 5 == 0})
    return {"ok": True, "differences": rows, "sameCount": len(specs) - 28,
            "localEnvironment": "test", "peerEnvironment": "production"}


def build() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def page(path: Path, request: Request) -> HTMLResponse:
        q = request.query_params
        ui = (q.get("ui") or request.cookies.get("gridpreview_ui") or "on") != "off"
        if q.get("areas"):
            STATE["areas"] = q.get("areas") != "off"
        if q.get("integrations"):
            STATE["integrations"] = q.get("integrations") == "on"
        if "rules" in q:
            STATE["rules"] = q.get("rules") != "off"
        if q.get("fresh"):
            PREFS.clear()
        html = render_page(path.read_text(encoding="utf-8"), _settings(ui))
        resp = HTMLResponse(html, headers={"Cache-Control": "no-store"})
        resp.set_cookie("gridpreview_ui", "on" if ui else "off", path="/")
        return resp

    @app.get("/")
    def root():
        return RedirectResponse("/preview")

    @app.get("/preview")
    def preview(request: Request):
        base = str(request.base_url).rstrip("/")
        rows = "".join(f'<li><a href="{url}">{text}</a></li>' for url, text in _links(""))
        return HTMLResponse(
            "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>Grid standard: Submission Admin and "
            "System Settings</title><style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#111827}"
            "li{margin:.3rem 0}code{background:#eef3f9;padding:1px 4px;border-radius:4px}</style></head><body>"
            "<h1>The grid standard: Submission Admin and System Settings</h1>"
            f"<ul>{rows}</ul>"
            "<p>Add <code>?ui=off</code> to a link to see the page with every UI switch off, as production has "
            "them; <code>?ui=on</code> turns them on again. Add <code>?areas=off</code> to see System Settings "
            "without its sub-tabs. Add <code>?fresh=1</code> to forget the remembered filters, sort and column "
            "widths.</p>"
            f"<p>This copy is served from <code>{base}</code> with canned data. Nothing here reaches a live system.</p>"
            "</body></html>")

    @app.get("/healthz")
    def healthz():
        return {"version": "preview", "environment": "dev", "releaseTag": None}

    # --- what every page asks ----------------------------------------------------
    @app.get("/api/portal/me")
    def me():
        return {"name": ME["name"], "userName": ME["userName"], "email": "pat.rivera@example.com",
                "isAdmin": True, "teams": ["Marketing Admin Team"], "training": False,
                "chapter": "Riverside Business Mentors",
                "links": {"docs": "https://docs.example.com/", "trainingCenter": "/courses/", "mySettings": None}}

    @app.get("/api/portal/preferences/{key}")
    def get_pref(key: str):
        return {"key": key, "value": PREFS.get(key), "stored": True}

    @app.put("/api/portal/preferences/{key}")
    async def put_pref(key: str, request: Request):
        body = await request.json()
        PREFS[key] = body.get("value")
        return {"key": key, "value": body.get("value"), "stored": True}

    @app.get("/api/portal/drafts")
    def drafts():
        return {"drafts": []}

    @app.get("/reporting/api/state")
    def reporting_state():
        return {"reports": False, "detail": False, "myReports": False}

    @app.get("/api/help/state")
    def help_state():
        return {"available": False, "words": "The help assistant is not part of this local copy."}

    @app.get("/api/courses/mine")
    def courses_mine():
        return {"courses": []}

    @app.post("/api/client-errors")
    def client_errors():
        return {"ok": True}

    # --- Submission Admin ----------------------------------------------------------
    @app.get("/ops/")
    def ops_page(request: Request):
        return page(ROOT / "ops/frontend/index.html", request)

    @app.get("/ops/api/session")
    def ops_session():
        return {"name": ME["name"], "userName": ME["userName"], "commsEnabled": True, "opsMailbox": "info@example.org",
                "recordPages": {}, "closeReasons": CLOSE_REASONS}

    @app.get("/ops/api/submissions")
    def ops_submissions():
        counts: dict[str, int] = {}
        for r in SUBMISSIONS:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        return {"submissions": SUBMISSIONS, "counts": counts}

    @app.get("/ops/api/metrics")
    def ops_metrics():
        return {"backlog": 2, "needsAttention": 7, "needsAttentionOpen": 5, "oldestPendingAgeSeconds": 240,
                "avgLatencySeconds": 9}

    @app.post("/ops/api/replystates")
    async def ops_replystates(request: Request):
        ids = (await request.json()).get("ids") or []
        return {"states": {i: {"state": REPLY_STATES[n % len(REPLY_STATES)], "date": _iso(-n)}
                           for n, i in enumerate(ids) if REPLY_STATES[n % len(REPLY_STATES)]}}

    @app.get("/ops/api/submissions/{sid}/presence")
    def ops_presence(sid: str):
        return {"viewers": []}

    @app.get("/ops/api/submissions/{sid}/messages")
    def ops_messages(sid: str):
        return {"messages": [], "reason": "The conversation is not part of this local copy."}

    @app.get("/ops/api/submissions/{sid}")
    def ops_submission(sid: str):
        r = next((x for x in SUBMISSIONS if x["id"] == sid), None)
        if r is None:
            return JSONResponse({"detail": "This submission does not exist."}, status_code=404)
        return r | {"comments": [], "activity": [], "viewers": [], "result": {}}

    @app.get("/ops/api/correspondence")
    def ops_correspondence():
        return {"threads": THREADS}

    @app.get("/ops/api/correspondence/{thread_id}")
    def ops_thread(thread_id: str):
        return {"messages": []}

    # --- System Settings -------------------------------------------------------------
    @app.get("/setup/")
    def setup_page(request: Request):
        return page(ROOT / "setup/frontend/index.html", request)

    @app.get("/setup/api/settings")
    async def setup_settings():
        config_module.apply_overrides(({"settings_areas": "true"} if STATE["areas"] else {})
                                      | ({"integrations_tab": "true"} if STATE["integrations"] else {})
                                      | SAVED)
        payload = await page_payload(_Store())
        payload["user"] = {"name": ME["name"]}
        payload["writable"] = False
        if not payload["other"]:
            # Every setting is curated today, so the read-only list is empty:
            # a few canned rows, to see that grid.
            payload["other"] = [
                {"key": k, "label": k.replace("_", " ").capitalize(), "group": "Other", "kind": "text", "editable": False,
                 "secret": sec, "denylisted": deny, "value": "" if sec else val, "isSet": True if sec else None,
                 "overridden": False, "source": "overlay"}
                for k, val, sec, deny in [
                    ("database_url", "", True, True), ("app_encryption_key", "", True, True),
                    ("release_tag", "v0.471.0", False, True), ("database_pool_size", "5", False, False),
                    ("database_max_overflow", "2", False, False), ("request_timeout_seconds", "30", False, False),
                    ("legacy_form_index", "false", False, False), ("allowed_hosts", "*", False, False)]]
        return payload

    @app.put("/setup/api/settings/{key}")
    async def setup_save(key: str, request: Request):
        """A save, checked by the real ``validate_value`` and the real
        pre-flight check, and kept in memory only (#142)."""
        from core.settings_registry import spec_for
        from core.settings_store import SettingsError, plain_sentence, validate_value
        from setup import verify

        value = str((await request.json()).get("value") or "")
        try:
            validate_value(key, value)
        except SettingsError as exc:
            return JSONResponse({"detail": str(exc)}, status_code=400)
        checked = await verify.probe(key, value)
        if checked.blocks_save:
            return JSONResponse({"detail": plain_sentence(checked.detail)}, status_code=400)
        SAVED[key] = value
        spec = spec_for(key)
        return {"ok": True, "restart": bool(spec and spec.restart), "verification": checked.as_dict(),
                "reverted": None, "confirmBy": None, "page": await setup_settings()}

    @app.delete("/setup/api/settings/{key}")
    async def setup_reset(key: str):
        SAVED.pop(key, None)
        return {"ok": True, "page": await setup_settings()}

    # The Reminders tab (#164): the real rules and refusals, kept in memory.
    # ``?rules=off`` on the page's link shows it on a system without them.
    def reminders(change=None):
        from portal import reminder_rules as rr

        config_module.apply_overrides({**SAVED, "home_reminder_rules": "true" if STATE["rules"] else "false"})
        settings = config_module.get_settings()
        if change is not None:
            if not STATE["rules"]:
                return JSONResponse({"detail": "The reminder rules are not in use on this system."}, status_code=409)
            try:
                after, _ = change(settings.home_reminder_settings)
            except rr.RulesError as exc:
                return JSONResponse({"detail": str(exc)}, status_code=400)
            SAVED["home_reminder_settings"] = after
            config_module.apply_overrides({**SAVED, "home_reminder_rules": "true"})
        return rr.screen(config_module.get_settings())

    @app.get("/setup/api/reminders")
    def reminders_read():
        return reminders()

    @app.put("/setup/api/reminders/types/{key}")
    async def reminders_type(key: str, request: Request):
        from portal import reminder_rules as rr

        b = await request.json()
        return reminders(lambda t: rr.change_type(t, key, b.get("on"), b.get("days")))

    @app.api_route("/setup/api/reminders/contact/{kind}", methods=["POST"])
    @app.api_route("/setup/api/reminders/contact/{kind}/{rule}", methods=["PUT", "DELETE"])
    async def reminders_rule(kind: str, request: Request, rule: str | None = None):
        from portal import reminder_rules as rr

        if request.method == "DELETE":
            return reminders(lambda t: rr.remove_rule(t, kind, rule))
        b = await request.json()
        return reminders(lambda t: rr.change_rule(t, kind, rule, b.get("percent"), b.get("days")))

    @app.get("/setup/api/history")
    def setup_history(key: str = "", q: str = "", since: str = "", offset: int = 0, limit: int = 50):
        rows = [h for h in HISTORY if _history_matches(h, key, q, since)]
        limit = max(1, min(200, limit))
        return {"history": rows[offset:offset + limit], "total": len(rows), "allTotal": len(HISTORY), "offset": offset}

    @app.get("/setup/api/diff")
    def setup_diff():
        return _diff()

    @app.get("/setup/api/jobs")
    def setup_jobs():
        return {"jobs": jobs_mod.catalogue(), "recent": RUNS, "available": True}

    @app.get("/setup/api/readiness")
    def setup_readiness():
        # Two worker-switch rows, as the Association showed 12-21-26 (#133):
        # one expected (a switch only the worker reads), one a fault.
        return {"features": [], "worker": {}, "mailing": None, "central": None,
                "crm": "https://crm.example.org", "crmReachable": True,
                "workerHeartbeatAgeSeconds": 12, "workerStale": False,
                "workerSwitches": [
                    {"key": "sandbox_nightly_reset", "label": "Nightly sandbox wipe",
                     "expected": True, "cards": [],
                     "text": ("Nightly sandbox wipe is on for the worker, which runs it. "
                              "Only the worker reads this switch, so off for the web part "
                              "is expected; System Settings shows the web part's value.")},
                    {"key": "gmail_sync", "label": "Gmail conversation sync",
                     "expected": False, "cards": [],
                     "text": ("Gmail conversation sync is off for the web part and on "
                              "for the worker.")},
                ]}

    @app.get("/setup/api/website/images")
    def setup_images():
        return {"available": False, "images": []}

    # --- the real files ------------------------------------------------------------
    app.mount("/shared", StaticFiles(directory=str(ROOT / "frontend/shared")), name="shared")
    app.mount("/ops", StaticFiles(directory=str(ROOT / "ops/frontend")), name="ops")
    app.mount("/setup", StaticFiles(directory=str(ROOT / "setup/frontend")), name="setup")

    @app.middleware("http")
    async def fresh(request: Request, call_next):
        resp = await call_next(request)
        resp.headers["Cache-Control"] = "no-store"
        if resp.status_code == 404 and "/api/" in request.url.path:
            print(f"  (no canned answer for {request.method} {request.url.path})", flush=True)
        return resp

    return app


def _links(base: str) -> list[tuple[str, str]]:
    return [
        (f"{base}/ops/", "Submission Admin: the queue (opens on every response status but Closed)"),
        (f"{base}/ops/?intake=Error,Held-Email", "The queue, opened with a filter in its address"),
        (f"{base}/setup/", "System Settings: one toolbar over the whole Settings tab, with its sub-tabs"),
        (f"{base}/setup/?areas=off", "System Settings without sub-tabs (the older layout)"),
        (f"{base}/setup/?areas=on&overridden=yes", "System Settings, opened on the overridden settings"),
        (f"{base}/setup/?areas=on#history", "System Settings: choose the History tab (the server filters and counts)"),
        (f"{base}/setup/?integrations=on", "System Settings with the Integrations tab on (its tables are not converted)"),
        (f"{base}/setup/?integrations=off", "System Settings without the Integrations tab again"),
        (f"{base}/ops/?ui=off", "The queue with every UI switch off, as production has them"),
        (f"{base}/setup/?ui=off", "System Settings with every UI switch off"),
        (f"{base}/ops/?ui=on&fresh=1", "Switches on again, and everything remembered forgotten"),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("The grid standard: Submission Admin and System Settings:")
    print(f"  {base}/preview")
    for url, text in _links(base):
        print(f"  {url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
