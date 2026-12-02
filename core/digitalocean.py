"""DigitalOcean API client for Server Administration
(prds/server-admin-plan.md § 4.2, SA9). Reads only.

The token is a deployment secret (``DO_API_TOKEN``, and ``DO_APP_API_TOKEN``
when the application's hosting account differs). A custom-scoped read-only
token is enough: ``droplet:read``, ``image:read``, ``snapshot:read``,
``firewall:read``, ``billing:read``, ``app:read`` (§ 9). A call refused for a
missing scope raises ``DOForbidden``, so the page can say which permission is
missing rather than that the data is absent.

Taking a snapshot is the one write (SA12): a separate token,
``DO_SNAPSHOT_TOKEN``, with ``droplet:update`` and ``image:create`` (DigitalOcean's
API reference: a snapshot action needs both; ``droplet:update`` alone answers
403, found at stop 3 on 12-02-26), used only by
``snapshot_droplet`` and ``action``.
"""

from __future__ import annotations

from typing import Any, Optional

import httpx

API = "https://api.digitalocean.com/v2"
TIMEOUT = 20.0


class DOError(Exception):
    """Any failure reading the DigitalOcean API."""


class DOForbidden(DOError):
    """The token lacks the permission for this read (HTTP 401 or 403)."""


class DigitalOceanClient:
    def __init__(self, token: str, transport: Optional[httpx.AsyncBaseTransport] = None) -> None:
        self._headers = {"Authorization": f"Bearer {token.strip()}",
                         "Content-Type": "application/json"}
        self._transport = transport

    async def get(self, path: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT, transport=self._transport) as client:
                resp = await client.get(API + path, headers=self._headers, params=params)
        except httpx.HTTPError as exc:
            raise DOError(f"DigitalOcean could not be reached: {exc}") from exc
        if resp.status_code in (401, 403):
            raise DOForbidden(f"DigitalOcean refused {path} ({resp.status_code}): the token "
                              "lacks the permission or has expired.")
        if resp.status_code >= 400:
            raise DOError(f"DigitalOcean answered {resp.status_code} for {path}.")
        try:
            return resp.json()
        except ValueError as exc:
            raise DOError(f"DigitalOcean sent a non-JSON answer for {path}.") from exc

    async def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT, transport=self._transport) as client:
                resp = await client.post(API + path, headers=self._headers, json=body)
        except httpx.HTTPError as exc:
            raise DOError(f"DigitalOcean could not be reached: {exc}") from exc
        if resp.status_code in (401, 403):
            raise DOForbidden(f"DigitalOcean refused {path} ({resp.status_code}): the token "
                              "lacks the permission or has expired.")
        if resp.status_code >= 400:
            detail = ""
            try:
                detail = (resp.json() or {}).get("message", "")
            except ValueError:
                pass
            raise DOError(f"DigitalOcean answered {resp.status_code} for {path}. {detail}".strip())
        try:
            return resp.json()
        except ValueError as exc:
            raise DOError(f"DigitalOcean sent a non-JSON answer for {path}.") from exc

    async def snapshot_droplet(self, droplet_id: str, name: str) -> dict[str, Any]:
        """Start a snapshot of a running droplet (SA10, SA12; needs
        ``droplet:update`` and ``image:create``). Returns the droplet action."""
        return (await self.post(f"/droplets/{droplet_id}/actions",
                                {"type": "snapshot", "name": name})).get("action") or {}

    async def action(self, action_id: str) -> dict[str, Any]:
        """A droplet action's state: in-progress, completed or errored."""
        return (await self.get(f"/actions/{action_id}")).get("action") or {}

    async def _all(self, path: str, key: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        page = 1
        while page <= 20:
            data = await self.get(path, {"per_page": 200, "page": page})
            items = data.get(key) or []
            out.extend(items)
            if not (data.get("links") or {}).get("pages", {}).get("next"):
                break
            page += 1
        return out

    async def droplets(self) -> list[dict[str, Any]]:
        return await self._all("/droplets", "droplets")

    async def droplet(self, droplet_id: str) -> dict[str, Any]:
        return (await self.get(f"/droplets/{droplet_id}")).get("droplet") or {}

    async def backups(self, droplet_id: str) -> list[dict[str, Any]]:
        return await self._all(f"/droplets/{droplet_id}/backups", "backups")

    async def snapshots(self, droplet_id: str) -> list[dict[str, Any]]:
        return await self._all(f"/droplets/{droplet_id}/snapshots", "snapshots")

    async def firewalls(self) -> list[dict[str, Any]]:
        return await self._all("/firewalls", "firewalls")

    async def balance(self) -> dict[str, Any]:
        return await self.get("/customers/my/balance")

    async def apps(self) -> list[dict[str, Any]]:
        return await self._all("/apps", "apps")


def public_ipv4(droplet: dict[str, Any]) -> list[str]:
    return [n.get("ip_address", "") for n in ((droplet.get("networks") or {}).get("v4") or [])
            if n.get("type") == "public" and n.get("ip_address")]
