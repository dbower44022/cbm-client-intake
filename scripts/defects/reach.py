"""The addresses the program may open, and the only way it opens one.

Four, and no fifth: the central system's repair addresses, the Association's
CRM, the Claude API, and the code on GitHub. Everything the program itself
opens goes through :func:`client`, whose transport refuses any other address
before a connection is made, follows no redirect and reads no proxy from the
environment. Git is a program of its own and is held in ``repo.py``.

What the program starts (the local copy, the browser, the tests) has no network
at all: ``sandbox.py``.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

import httpx

CRM = "https://crm.businessmentorsassociation.org"
CLAUDE = "https://api.anthropic.com"
CODE = "https://github.com/dbower44022/cbm-client-intake.git"
#: The production central system, and the Association's test copy for the trial
#: (task 6). On either, the repair addresses alone: the Association's live
#: application has the same host as the test copy, and is not reached.
CENTRALS = ("https://central.businessmentorsassociation.org", "https://apps.businessmentorsassociation.org")
_PATHS = {**{c: ("/central/api/repairs/work", "/central/api/repairs/runs/") for c in CENTRALS},
          CRM: ("/api/v1/",), CLAUDE: ("/v1/messages",)}


class Refused(Exception):
    """An address the program may not open."""


def check(url: str) -> str:
    """``url`` when the program may open it; raises :class:`Refused`."""
    parts = urlsplit(str(url))
    refusal = Refused(f"Refused: {parts.scheme}://{parts.hostname}{parts.path[:80]} is not one of the program's addresses.")
    try:
        port = parts.port
    except ValueError:
        raise refusal from None
    if parts.scheme != "https" or port not in (None, 443) or "@" in parts.netloc:
        raise refusal
    prefixes = _PATHS.get(f"https://{(parts.hostname or '').lower()}")
    path = parts.path
    if not prefixes or not path.startswith(prefixes) or ".." in path or "%2e" in path.lower() or "//" in path or "\\" in path:
        raise refusal
    return str(url)


class Guard(httpx.BaseTransport):
    """Checks every request, then hands it to the real transport."""

    def __init__(self, inner: httpx.BaseTransport | None = None) -> None:
        self._inner = inner or httpx.HTTPTransport(retries=0)

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        check(str(request.url))
        return self._inner.handle_request(request)

    def close(self) -> None:
        self._inner.close()


def client(inner: httpx.BaseTransport | None = None, **kw: Any) -> httpx.Client:
    """The one kind of client the program uses. ``inner``: a stand-in, in tests."""
    return httpx.Client(transport=Guard(inner), follow_redirects=False, trust_env=False, **kw)
