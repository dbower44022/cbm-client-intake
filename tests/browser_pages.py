"""What the browser tests share: a page fed by its local copy alone.

Playwright fetches, not Chromium: Chromium drops its open requests
(net::ERR_NETWORK_CHANGED) when a network interface comes or goes, and the
database tests start and stop containers beside these (#167). Nothing outside
the local copy is fetched at all."""

from __future__ import annotations


def local_only(page, base: str) -> None:
    page.route("**/*", lambda route: route.fulfill(response=route.fetch())
               if route.request.url.startswith(base) else route.abort())


def close(page) -> None:
    """Close a page whose own script may still be asking for something: a
    request cut off by the closing is no failure (a full run met one, #158)."""
    page.unroute_all(behavior="ignoreErrors")
    page.close()
