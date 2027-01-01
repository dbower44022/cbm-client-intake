"""A local copy of the terms page at sign-in (#177), for reviewing it.

The real application, every middleware included, over an invented CRM
(``scripts/dev/terms_crm.py``). No live system, no database and no Google:
nothing here touches anything outside this process, and everything done here
is forgotten when it stops.

Start it (from the repository root)::

    uv run python scripts/dev/terms_at_sign_in_preview.py

then open http://127.0.0.1:9177/ and sign in with any password as:

- ``maya.owes``      a mentor who never accepted: meets the page
- ``ravi.again``     a mentor who accepted on Mar 15, 2026, before the terms
                     changed on Dec 15, 2026: asked once more, with the date
- ``ines.accepted``  a member who accepted on Dec 20, 2026: goes straight in
- ``otto.admin``     an administrator with no member profile: meets the page
- ``tess.form``      accepted on a registration form (the Contact's date alone)
- ``gil.ticked``     the three consents ticked and no date

**Who has accepted, for staff:** sign in as ``otto.admin`` and accept, then
open Mentor Administration (``/mentoradmin/``) and User Administration
(``/users/``): each list has the filter *Terms accepted*, and each record the
day, *Terms accepted on*.

``/preview/`` lists them, puts everyone back as they were, and turns the page
or a CRM fault on and off.
"""
from __future__ import annotations

import argparse
import html
import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

PORT = 9177
ON = ("ASSIGNMENTS_ENABLED", "UI_LOOK", "UI_POPUPS", "UI_HEADER", "UI_GRIDS", "UI_SESSIONS", "UI_PILOT", "HOME_V2",
      "MEMBER_SETTINGS", "SIGNIN_GUARD", "USER_ADMIN", "MEMBER_REGISTRATION", "TERMS_AT_SIGN_IN")
DOCUMENTS = {"conduct": "Mentor code of ethics", "client": "Client code of conduct",
             "terms": "Terms of use", "privacy": "Privacy policy"}


def environment(port: int) -> dict[str, str]:
    here = f"http://127.0.0.1:{port}"
    return {
        **dict.fromkeys(ON, "true"),
        "SESSION_SECRET": "local-copy-only", "SESSION_COOKIE_SECURE": "false", "DATABASE_URL": "",
        "ESPO_DRY_RUN": "false", "ESPO_BASE_URL": f"http://127.0.0.1:{port + 1}", "ESPO_API_KEY": "preview",
        "ESPO_PROVISION_USERNAME": "service.account", "ESPO_PROVISION_PASSWORD": "preview",
        "ORGANIZATION_NAME": "Rivertown Business Mentors", "ORGANIZATION_ABBREVIATION": "RBM",
        "CHAPTER_EMAIL": "office@example.com", "TERMS_CHANGED_ON": "2026-12-15", "ENV_LABEL": "Local copy",
        "POLICY_MENTOR_ETHICS_URL": f"{here}/preview/document/conduct",
        "POLICY_CLIENT_CONDUCT_URL": f"{here}/preview/document/client",
        "POLICY_TERMS_URL": f"{here}/preview/document/terms",
        "POLICY_PRIVACY_URL": f"{here}/preview/document/privacy",
        # Never the working folder's own settings: this copy has no systems behind it.
        "GMAIL_SYNC": "false", "GCAL_EVENTS": "false", "GDRIVE_DOCS": "false", "ANALYTICS_ENABLED": "false",
        "EVENTS_ENABLED": "false", "CAMPAIGNS_ENABLED": "false", "MENTOR_PROVISION_USERS": "false",
        "GOOGLE_SERVICE_ACCOUNT_JSON": "", "ANTHROPIC_API_KEY": "", "ASYNC_DELIVERY": "false",
    }


def build(port: int):
    """The application, with the preview's own pages added."""
    os.environ.update(environment(port))
    from fastapi.responses import HTMLResponse, RedirectResponse
    from fastapi.routing import APIRoute

    from core.app import create_app
    from core.config import get_settings
    from forms import ALL_SPECS
    from scripts.dev import terms_crm as crm

    get_settings.cache_clear()
    app = create_app(ALL_SPECS)

    async def document(name: str):
        title = DOCUMENTS.get(name, "Document")
        return HTMLResponse(f"<!doctype html><title>{title}</title><h1>{title}</h1>"
                            "<p>An invented document, standing in for the chapter's own.</p>")

    async def panel():
        live = get_settings()
        people = "".join(
            f"<li><b>{html.escape(u['userName'])}</b>: {html.escape(u['name'])}, "
            f"accepted at sign-in: {u[crm.FIELD] or 'no'}</li>"
            for u in crm.DB["User"].values() if u["id"] != "u-service")
        faults = "".join(
            f"<li><a href='/preview/fault/{f}'>{'Stop' if f in crm.FAULTS else 'Start'}</a> {words}</li>"
            for f, words in (("down", "the CRM not answering"), ("user-write", "the CRM refusing the acceptance"),
                             ("contact-write", "the CRM refusing the person's Contact")))
        log = "".join(f"<li>{html.escape(r.get('actorName') or '')}: {html.escape(r.get('details') or '')}</li>"
                      for r in crm.DB["CActionLog"].values())
        return HTMLResponse(
            "<!doctype html><title>Local copy</title><body style='font:16px/1.5 sans-serif;margin:2rem'>"
            f"<h1>The terms at sign-in: local copy</h1><p>The page is {'on' if live.terms_at_sign_in else 'off'}. "
            f"<a href='/preview/switch'>Turn it {'off' if live.terms_at_sign_in else 'on'}</a>. "
            "<a href='/preview/reset'>Put everyone back as they were</a>. <a href='/'>Home page</a>.</p>"
            "<p>The staff filters, once signed in as otto.admin: <a href='/mentoradmin/'>Mentor Administration</a>, "
            "<a href='/users/'>User Administration</a>.</p>"
            f"<ul>{people}</ul><h2>Faults</h2><ul>{faults}</ul><h2>Action log</h2><ul>{log or '<li>Empty</li>'}</ul>")

    async def reset():
        from core import terms

        crm.reset()
        terms._ask_again.clear()       # the pause that "the CRM not answering" left behind
        get_settings().terms_at_sign_in = True
        return RedirectResponse("/preview/", 303)

    async def switch():
        live = get_settings()
        live.terms_at_sign_in = not live.terms_at_sign_in
        return RedirectResponse("/preview/", 303)

    async def fault(name: str):
        crm.FAULTS.symmetric_difference_update({name})
        return RedirectResponse("/preview/", 303)

    for path, run in (("/preview/document/{name}", document), ("/preview/", panel), ("/preview/reset", reset),
                      ("/preview/switch", switch), ("/preview/fault/{name}", fault)):
        app.router.routes.insert(0, APIRoute(path, run, methods=["GET"], include_in_schema=False))
    return app


def serve(port: int = PORT):
    """Both servers in threads of this process; returns when they answer."""
    import uvicorn

    app = build(port)
    from scripts.dev import terms_crm as crm

    servers = [uvicorn.Server(uvicorn.Config(a, host="127.0.0.1", port=p, log_level="warning"))
               for a, p in ((crm.app, port + 1), (app, port))]
    for s in servers:
        threading.Thread(target=s.run, daemon=True).start()
    for _ in range(200):
        if all(s.started for s in servers):
            return servers
        time.sleep(0.05)
    raise RuntimeError("the local copy did not start")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    args.add_argument("--port", type=int, default=PORT)
    port = args.parse_args().port
    running = serve(port)
    print(f"Open http://127.0.0.1:{port}/ (choices: http://127.0.0.1:{port}/preview/)", flush=True)
    while all(not s.should_exit for s in running):
        time.sleep(1)
