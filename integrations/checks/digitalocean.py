"""The DigitalOcean integration test (prds/server-admin-plan.md phase 5a).

Server Administration reads the CRM server's hosting account with a
read-only token and takes the snapshot before an action with a second,
separate token (rulings SA9, SA12). A custom token's permissions cannot be
read back from DigitalOcean, so each check makes the one read that needs one
permission, and a refusal names the permission missing. Checks, in order:

1. **Settings present** — the read-only token.
2. **Droplets** (``droplet:read``) — the account's droplets; facts: how many
   and their names.
3. **Backups and images** (``image:read``) — one page of the account's own
   images, which is where server backups live.
4. **Snapshots** (``snapshot:read``) — one page of droplet snapshots.
5. **Firewalls** (``firewall:read``).
6. **Spend** (``billing:read``) — this month's spend, a fact. Optional: a
   token without it reads *skipped* — DigitalOcean's token form did not offer
   billing to the Association's team member on 12-02-26 — and the page then
   shows no spend.
7. **This application's hosting** (``app:read``) — the App Platform app
   serving ``APP_BASE_URL``, read with the application's own token when set.
8. **Snapshot token** — skipped when not set (actions needing a snapshot are
   then refused). Set, it asks for a snapshot of a droplet that does not
   exist: refused for permission (401 or 403) means the token cannot take
   snapshots — it needs ``droplet:update`` and ``image:create``, the lesson of
   stop 3; any other refusal (404, 422) means the permission was accepted and
   nothing was made. That reading of 404 is inferred from DigitalOcean's API
   reference, not yet proved against a token without the permission — to be
   checked at stop 5.

Every call is a read except check 8's request, which names droplet 1, a
droplet no chapter owns, so nothing is ever created.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

from integrations.testing import FAILED, OK, SKIPPED, UNKNOWN, Blocked, Check, Context, run_checks

NAMES_SHOWN = 6
PROBE_DROPLET = "1"


def _default_client(token: str) -> Any:
    from core.digitalocean import DigitalOceanClient

    return DigitalOceanClient(token)


@dataclass
class Deps:
    client: Callable[[str], Any] = _default_client


def _read_token(ctx: Context) -> str:
    return (ctx.settings.do_api_token or "").strip()


def _client(ctx: Context) -> Any:
    if not ctx.state.get("settings_ok"):
        raise Blocked("Not checked: the read-only token is not set (check 1).")
    if "client" not in ctx.state:
        ctx.state["client"] = ctx.deps.client(_read_token(ctx))
    return ctx.state["client"]


def _refused(exc: Exception, scope: str) -> tuple[str, str]:
    from core.digitalocean import DOForbidden

    if isinstance(exc, DOForbidden):
        return FAILED, (f"DigitalOcean refused: the read-only token lacks {scope}, or has "
                        "expired. A custom token cannot be changed: make a new one with "
                        "every permission the DigitalOcean sub-tab lists.")
    return UNKNOWN, f"Could not read DigitalOcean: {exc}"


async def _settings(ctx: Context) -> tuple[str, str]:
    if not _read_token(ctx):
        return FAILED, "Not set: the read-only DigitalOcean token."
    ctx.state["settings_ok"] = True
    return OK, "The read-only DigitalOcean token is set."


async def _droplets(ctx: Context) -> tuple[str, str]:
    try:
        found = await _client(ctx).droplets()
    except Blocked:
        raise
    except Exception as exc:  # noqa: BLE001
        return _refused(exc, "droplet:read")
    names = [str(d.get("name", "")) for d in found]
    ctx.fact("Droplets", f"{len(found)}: " + ", ".join(names[:NAMES_SHOWN])
             + (f" and {len(names) - NAMES_SHOWN} more" if len(names) > NAMES_SHOWN else ""))
    return OK, f"DigitalOcean listed {len(found)} droplet(s) in this account."


async def _images(ctx: Context) -> tuple[str, str]:
    try:
        await _client(ctx).get("/images", {"private": "true", "per_page": 1})
    except Blocked:
        raise
    except Exception as exc:  # noqa: BLE001
        return _refused(exc, "image:read")
    return OK, "DigitalOcean let the token read the account's backups and images."


async def _snapshots(ctx: Context) -> tuple[str, str]:
    try:
        await _client(ctx).get("/snapshots", {"resource_type": "droplet", "per_page": 1})
    except Blocked:
        raise
    except Exception as exc:  # noqa: BLE001
        return _refused(exc, "snapshot:read")
    return OK, "DigitalOcean let the token read the droplet snapshots."


async def _firewalls(ctx: Context) -> tuple[str, str]:
    try:
        found = await _client(ctx).firewalls()
    except Blocked:
        raise
    except Exception as exc:  # noqa: BLE001
        return _refused(exc, "firewall:read")
    return OK, f"DigitalOcean listed {len(found)} firewall(s)."


async def _billing(ctx: Context) -> tuple[str, str]:
    from core.digitalocean import DOForbidden

    try:
        b = await _client(ctx).balance()
    except Blocked:
        raise
    except DOForbidden:
        return SKIPPED, ("Spend not shown: the token has no billing permission, which DigitalOcean "
                         "does not offer to every team member. Nothing else needs it.")
    except Exception as exc:  # noqa: BLE001
        return _refused(exc, "billing:read")
    if b.get("month_to_date_usage") is not None:
        ctx.fact("Spend this month", f"${b['month_to_date_usage']}")
    return OK, "DigitalOcean let the token read this month's spend."


async def _hosting(ctx: Context) -> tuple[str, str]:
    from servers.cloud import match_app

    _client(ctx)
    app_token = (ctx.settings.do_app_api_token or "").strip()
    client = ctx.deps.client(app_token) if app_token else ctx.state["client"]
    try:
        apps = await client.apps()
    except Exception as exc:  # noqa: BLE001
        return _refused(exc, "app:read")
    base = (ctx.settings.app_base_url or "").strip()
    if not base:
        return UNKNOWN, "APP_BASE_URL is not set, so this application's own app cannot be found."
    app = match_app(apps, base)
    if app is None:
        return FAILED, (f"No App Platform app in this account serves {base}. If the application "
                        "is hosted in another DigitalOcean account, set the application's "
                        "DigitalOcean token for that account.")
    ctx.fact("This application", (app.get("spec") or {}).get("name", ""))
    return OK, f"Found this application's own app, {(app.get('spec') or {}).get('name', '')}."


async def _snapshot_token(ctx: Context) -> tuple[str, str]:
    from core.digitalocean import DOError, DOForbidden

    token = (ctx.settings.do_snapshot_token or "").strip()
    if not token:
        return SKIPPED, ("Not set: the snapshot token. Server Administration refuses every action "
                         "that needs a snapshot until it is set.")
    client = ctx.deps.client(token)
    try:
        await client.snapshot_droplet(PROBE_DROPLET, "server-admin-permission-probe")
    except DOForbidden:
        return FAILED, ("DigitalOcean refused the snapshot token for a snapshot: it needs both "
                        "droplet:update and image:create, or it has expired. Make a new one.")
    except DOError as exc:
        text = str(exc)
        if " 404 " in text or " 422 " in text:
            return OK, ("DigitalOcean accepted the snapshot token for a snapshot request "
                        "(asked of a droplet that does not exist, so nothing was made).")
        return UNKNOWN, f"Could not check the snapshot token: {exc}"
    return UNKNOWN, ("DigitalOcean accepted a snapshot request for droplet 1, which this "
                     "account should not own; check the account's snapshots.")


CHECKS: list[Check] = [
    Check("settings", "Settings present", _settings),
    Check("droplets", "Droplets", _droplets),
    Check("images", "Backups and images", _images),
    Check("snapshots", "Snapshots", _snapshots),
    Check("firewalls", "Firewalls", _firewalls),
    Check("billing", "Spend", _billing),
    Check("hosting", "This application's hosting", _hosting),
    Check("snapshot_token", "Snapshot token", _snapshot_token),
]


async def run(settings: Any, deps: Optional[Deps] = None) -> dict[str, Any]:
    ctx = Context(settings=settings, deps=deps or Deps())
    return await run_checks("digitalocean", CHECKS, ctx)
