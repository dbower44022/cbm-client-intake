"""A local copy of Mentor Administration's provisioning window, for review (#133).

Serves the real ``mentoradmin/frontend/styles.css``, the shared stylesheets
and the real ``buildProvisionModal`` cut from ``mentoradmin/frontend/app.js``
at each request, on a page that opens the window with a run still working.
Nothing here touches a live system: no CRM, no database, no sign-in.

Start it (from the repository root)::

    uv run python scripts/dev/provision_close_preview.py

Links:

- ``/`` opens the window in its running state (two steps done, one working).
  Press **Close** (or Escape): the window stays open and says why.
- ``/?press=1`` the same, with Close already pressed once.
- ``/?finish=1`` ends the run after three seconds; Close then closes it.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PORT = 8991

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Provisioning window — local copy</title>
<link rel="stylesheet" href="/shared/tokens.css">
<link rel="stylesheet" href="/mentoradmin/styles.css">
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
  var m = buildProvisionModal("login", "member");
  m.onEvent({ step: "mailbox", status: "done", message: "The chapter mailbox mia.membertest@mentorsassociation.org exists." });
  m.onEvent({ step: "group", status: "done", message: "Added to the All Members group." });
  m.onEvent({ step: "login", status: "running", message: "Creating the CRM sign-in…" });
  // ?press=1 presses Close (as a click on the button) for a screenshot.
  if (/press=1/.test(location.search)) document.querySelector("#provModal .cbm-button").click();
  if (/finish=1/.test(location.search)) setTimeout(function () {
    m.onEvent({ step: "login", status: "done", message: "CRM sign-in created." });
    m.onEvent({ step: "done", status: "done", result: {} });
  }, 3000);
})();
</script></body></html>
"""


def _code() -> str:
    js = (ROOT / "mentoradmin/frontend/app.js").read_text()
    return js[js.index("  function buildProvisionModal("):js.index("  function escapeHtml(s)")]


def build():
    from fastapi import FastAPI
    from fastapi.responses import HTMLResponse
    from fastapi.staticfiles import StaticFiles

    app = FastAPI()

    @app.get("/", response_class=HTMLResponse)
    def page() -> str:
        return PAGE.replace("__CODE__", _code())

    app.mount("/shared", StaticFiles(directory=ROOT / "frontend/shared"), name="shared")
    app.mount("/mentoradmin", StaticFiles(directory=ROOT / "mentoradmin/frontend"), name="ma")
    return app


def main() -> None:
    import uvicorn

    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    print(f"Running window: http://127.0.0.1:{port}/")
    print(f"Run that ends:  http://127.0.0.1:{port}/?finish=1")
    uvicorn.run(build(), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
