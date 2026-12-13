"""The central system alone, with no CRM (prds/central-services-plan.md
phase 6; OPEN-ITEMS #116 items 2 and 3).

A deployment that is only the central system (``Settings.central_only_active``:
``CENTRAL_ONLY`` and ``CENTRAL_SERVICES`` on, the CRM in dry run) serves the
central screens and nothing a chapter serves. Everything a chapter offers
either needs a CRM sign-in it does not have (the portal crashed, 500, on a
sign-in with no CRM address) or takes in records it would send nowhere (the
five public intake forms and the newsletter form accept submissions in dry
run). So one rule, read per request by ``create_app``'s middleware: a path
this list allows is served; the home address opens Central services; every
other path answers 404 in words.
"""

from __future__ import annotations

#: Served as they are: the central screens and the chapter API under
#: ``/central``; the shared styles and scripts; the deploy marker.
PREFIXES: tuple[str, ...] = ("/central/", "/shared/")
#: Single addresses the central screens' shared scripts call. The header's
#: identity and the member's preferences (text size, a grid's filters) answer
#: from the central session (``portal/router.py``); sign-out clears it; the
#: browser's failures still reach the web log.
PATHS: frozenset[str] = frozenset({
    "/central", "/healthz", "/favicon.ico", "/robots.txt",
    "/api/portal/me", "/api/portal/logout", "/api/client-errors",
})
PREFERENCES = "/api/portal/preferences/"

HOME = "/central/"
REFUSED = ("This is the central services system, which serves only Central services. "
           "Open Central services from your own chapter's application.")


def allowed(path: str) -> bool:
    """Whether the central system alone serves ``path``."""
    return path in PATHS or path.startswith(PREFIXES) or path.startswith(PREFERENCES)
