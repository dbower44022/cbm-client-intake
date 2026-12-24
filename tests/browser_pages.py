"""What the browser tests share: a page fed by its local copy alone.

Playwright fetches, not Chromium: Chromium drops its open requests
(net::ERR_NETWORK_CHANGED) when a network interface comes or goes, and the
database tests start and stop containers beside these (#167). Nothing outside
the local copy is fetched at all."""

from __future__ import annotations

import random
import socket


def two_ports() -> int:
    """A free port whose next one is free too, for a local copy that serves
    its storage beside itself. Below the range the system hands out by itself
    (32768 and up): a copy takes seconds to start, and in a full parallel run
    another program was once given one of the two meanwhile (#158)."""
    while True:
        port = random.SystemRandom().randrange(20000, 32000, 2)
        with socket.socket() as a, socket.socket() as b:
            try:
                a.bind(("127.0.0.1", port))
                b.bind(("127.0.0.1", port + 1))
                return port
            except OSError:
                continue


def local_only(page, base: str) -> None:
    page.route("**/*", lambda route: route.fulfill(response=route.fetch())
               if route.request.url.startswith(base) else route.abort())


def close(page) -> None:
    """Close a page whose own script may still be asking for something: a
    request cut off by the closing is no failure (a full run met one, #158)."""
    page.unroute_all(behavior="ignoreErrors")
    page.close()
