"""The program's side of the central system's repair addresses
(``central/repairs/router.py``). Every request carries the program's key; the
words of a refusal are the central system's own."""

from __future__ import annotations

import time
from typing import Any, Callable, Optional

import httpx

from scripts.tester.credentials import Secret

from . import reach

VERSION = "1.0"
_WAITS = (2, 10, 30)


class CentralError(Exception):
    """The central system refused, or could not be reached."""

    def __init__(self, status: int, words: str) -> None:
        super().__init__(words)
        self.status = status


class LeaseLost(CentralError):
    """This run is no longer the program's: nothing more may be spent on it."""


class Central:
    def __init__(self, base: str, key: Secret, client: httpx.Client, sleep: Callable[[float], None] = time.sleep) -> None:
        if base not in reach.CENTRALS:
            raise reach.Refused(f"{base} is not a central system the program knows.")
        self._base, self._key, self._client, self._sleep = base + "/central/api/repairs", key, client, sleep

    def _post(self, path: str, body: dict[str, Any], tries: int = 4) -> httpx.Response:
        """Asks again after a lost connection or a 5xx. Asking twice is safe:
        the central system answers ``already`` to a result it has."""
        for i in range(tries):
            try:
                r = self._client.post(self._base + path, json=body, timeout=120, headers={"Authorization": f"Bearer {self._key.reveal()}"})
                if r.status_code < 500:
                    return r
                why = f"The central system answered {r.status_code}."
            except httpx.HTTPError as exc:
                why = f"The central system was not reached ({type(exc).__name__})."
            if i < tries - 1:
                self._sleep(_WAITS[min(i, len(_WAITS) - 1)])
        raise CentralError(0, why)

    def _said(self, r: httpx.Response) -> dict[str, Any]:
        try:
            body = r.json()
        except ValueError:
            body = {}
        if r.status_code == 200:
            return body
        words = body.get("detail") if isinstance(body, dict) and isinstance(body.get("detail"), str) else f"Answered {r.status_code}."
        raise (LeaseLost if r.status_code in (403, 409) else CentralError)(r.status_code, words)

    def work(self) -> tuple[Optional[dict[str, Any]], str]:
        """The next run, or None and why. Switched off is no work, not an error."""
        r = self._post("/work", {"programVersion": VERSION}, tries=1)
        if r.status_code == 404:
            return None, "The verification of defects is switched off at the central system."
        said = self._said(r)
        return said.get("work"), said.get("words") or ""

    def run(self, work: dict[str, Any], what: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._said(self._post(f"/runs/{work['runId']}/{what}", {"lease": work["lease"], **body}))

    def screenshot(self, work: dict[str, Any]) -> tuple[str, bytes]:
        r = self._post(f"/runs/{work['runId']}/screenshot", {"lease": work["lease"]})
        if r.status_code != 200:
            self._said(r)
        return r.headers.get("content-type", "image/png").split(";")[0], r.content
