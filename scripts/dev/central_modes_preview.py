"""A local copy of System Settings with two central connections (#169,
prds/169-central-modes-plan.md, task 1), for looking at the settings and the
Feature readiness card on screen.

It runs the real application against a throwaway Postgres, migrated here, with
no CRM and no sign-in. The two central systems are stubs inside this program
(``https://test.example.org`` and ``https://production.example.org``): no
request leaves this computer. Any enrollment code is accepted.

Start it (from the repository root), naming an EMPTY throwaway database::

    TEST_DATABASE_URL=postgresql://… uv run python scripts/dev/central_modes_preview.py

It prints its links. ``/preview/down/production`` and ``/preview/down/test``
stop a stub answering, ``/preview/up`` brings both back, and
``/preview/report/production`` saves a report for production.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

PORT = 9169
TEST, PRODUCTION_URL = "https://test.example.org", "https://production.example.org"
ADMIN = {"userId": "u-ada", "userName": "ada.admin", "name": "Ada Admin", "isAdmin": True, "token": "t",
         "teams": [], "roles": [], "email": "ada.admin@example.org"}


def build(database_url: str):
    from core.crypto import SecretCipher

    os.environ.update(DATABASE_URL=database_url, SESSION_SECRET="local-preview-only", SETUP_ENABLED="true",
                      APP_ENCRYPTION_KEY=SecretCipher.generate_key(), ESPO_DRY_RUN="true",
                      SETTINGS_AREAS="true", CENTRAL_SERVICES="true", CENTRAL_REPORTING="true",
                      CENTRAL_SERVICES_URL=TEST, UI_LOOK="true", UI_POPUPS="true", UI_HEADER="true",
                      UI_GRIDS="true", SESSION_COOKIE_SECURE="false")
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, check=True)

    import httpx
    from fastapi.responses import RedirectResponse

    from central import contract
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request
    from reporting import delivery, service
    from reporting.store import CONNECTIONS, queue_store

    get_settings.cache_clear()
    down: set[str] = set()

    def answer(request: httpx.Request) -> httpx.Response:
        host = f"https://{request.url.host}"
        if host in down or host not in (TEST, PRODUCTION_URL):
            raise httpx.ConnectError("no such system in this preview", request=request)
        body = json.loads(request.content or b"{}")
        out = {"apiVersion": contract.API_VERSION, "reference": "PREVIEW1", "reportId": body.get("reportId", ""),
               "chapter": {"name": "Business Mentors Association", "status": "active"}, "reports": []}
        if request.url.path.endswith("/enroll"):
            out["token"] = f"preview-token-{request.url.host}"
        return httpx.Response(200, json=out)

    transport, post, send = httpx.MockTransport(answer), service._post, delivery._send

    async def _post(url, settings, token="", body=None, transport_=None, **_):
        return await post(url, settings, token=token, body=body, transport=transport)

    async def _send(settings, url, token, row, _transport):
        return await send(settings, url, token, row, transport)

    service._post, delivery._send = _post, _send
    import setup.router as setup_router

    setup_router.current_user = lambda request, key=None: ADMIN
    app = create_app([info_request.SPEC])

    @app.get("/preview/up")
    async def up():
        down.clear()
        return RedirectResponse("/setup/#readiness", status_code=303)

    @app.get("/preview/down/{which}")
    async def stop(which: str):
        down.add(PRODUCTION_URL if which == "production" else TEST)
        return RedirectResponse("/setup/#readiness", status_code=303)

    @app.get("/preview/report/{which}")
    async def report(which: str):
        saved = await delivery.capture(
            get_settings(), queue_store(get_settings()), ADMIN,
            {"kind": "problem", "title": "A preview report", "happened": "Nothing.", "urgency": "slows"},
            destination=CONNECTIONS[1] if which == "production" else CONNECTIONS[0])
        return saved

    # Ahead of the static mount at /, which would answer first.
    for _ in range(3):
        app.router.routes.insert(0, app.router.routes.pop())
    return app


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        raise SystemExit("Set TEST_DATABASE_URL to an empty throwaway database first.")
    app = build(url)
    base = f"http://127.0.0.1:{args.port}"
    print(f"Settings:  {base}/setup/\nReadiness: {base}/setup/#readiness", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
