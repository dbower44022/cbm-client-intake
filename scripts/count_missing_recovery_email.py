"""Count the Google Workspace accounts with no recovery email (read only).

Topic 149, task 1 (``prds/149-temp-password-email-plan.md``, ruling TP5 and
fact 11). "Send a new temporary password" emails the password only to the
recovery email Google holds, and refuses an account that has none. Before
that is built, Doug learns how many active accounts that are not
administrators have no recovery email on each Workspace.

The same run proves the read half of fact 11: that the permission mailbox
creation already uses (``admin.directory.user``) reads a user's recovery
email and administrator flag. Every call here is made with a token for that
one permission, and every call is a read (``users.list`` and ``users.get``).

It writes nothing, and never prints a password (Google does not return one).

The Google connection is found as Mentor Administration finds it: the stored
Email Setup first (Postgres, decrypted with ``APP_ENCRYPTION_KEY``), else the
``GOOGLE_SERVICE_ACCOUNT_JSON`` and ``GOOGLE_DELEGATED_ADMIN`` environment
settings. It therefore runs inside a deployed web container::

    PYTHONPATH=/app .venv/bin/python scripts/count_missing_recovery_email.py
    PYTHONPATH=/app .venv/bin/python scripts/count_missing_recovery_email.py --user jane.smith@example.org

``--user`` names the account whose recovery email and administrator flag are
read for the fact 11 check; without it, the first active account that is not
an administrator is read. Exit codes: 0 counted; 2 no Google connection; 3 the
token was refused (the permission is not granted); 4 Google refused a read.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.google_directory import DIRECTORY_WRITE_SCOPE  # noqa: E402

_USERS_URL = "https://admin.googleapis.com/admin/directory/v1/users"
_USER_URL = _USERS_URL + "/{email}"
PAGE = 500
SHOW = 10

# (info, scopes, subject) -> access token. Synchronous, as google-auth is.
Mint = Callable[[dict, list[str], str], str]
# (url, token, params) -> (HTTP status, decoded body or None).
Get = Callable[[str, str, Optional[dict]], Awaitable[tuple[int, Any]]]


def _default_mint(info: dict, scopes: list[str], subject: str) -> str:
    from google.auth.transport.requests import Request
    from google.oauth2 import service_account

    creds = service_account.Credentials.from_service_account_info(
        info, scopes=scopes, subject=subject
    )
    creds.refresh(Request())
    return creds.token


async def _default_get(url: str, token: str, params: Optional[dict] = None) -> tuple[int, Any]:
    import httpx

    async with httpx.AsyncClient(timeout=30) as http:
        resp = await http.get(url, params=params, headers={"Authorization": f"Bearer {token}"})
    try:
        body = resp.json()
    except ValueError:
        body = None
    return resp.status_code, body


@dataclass
class Connection:
    """The service account key and the administrator it acts as."""

    info: Optional[dict[str, Any]]
    admin: str
    source: str
    problem: str = ""


def connection_from(stored: Optional[dict[str, Any]], settings: Any) -> Connection:
    """The stored Email Setup wins as a whole, as in
    ``core.google_directory.resolve_google_directory``; else the settings.
    Unlike that resolver, the directory-check and mailbox-create switches are
    not required: this script only reads."""
    if stored and stored.get("service_account_json") and stored.get("delegated_admin"):
        raw, admin, source = (stored["service_account_json"], stored["delegated_admin"],
                              "the stored Email Setup")
    else:
        raw = getattr(settings, "google_service_account_json", "") or ""
        admin = getattr(settings, "google_delegated_admin", "") or ""
        source = "the GOOGLE_* settings"
        if not (raw and admin):
            missing = []
            if not raw:
                missing.append("no service account key")
            if not admin:
                missing.append("no delegated administrator")
            return Connection(None, admin, source,
                              "No Google connection: the Email Setup is not stored, and the "
                              "settings have " + " and ".join(missing) + ".")
    try:
        info = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return Connection(None, admin, source,
                          f"No Google connection: the service account key in {source} is not valid JSON.")
    return Connection(info, admin.strip(), source)


def is_admin(user: dict[str, Any]) -> bool:
    return bool(user.get("isAdmin") or user.get("isDelegatedAdmin"))


def is_active(user: dict[str, Any]) -> bool:
    return not (user.get("suspended") or user.get("archived"))


def recovery_of(user: dict[str, Any]) -> str:
    return str(user.get("recoveryEmail") or "").strip()


@dataclass
class Counts:
    total: int = 0
    suspended_or_archived: int = 0
    administrators: int = 0
    active_members: int = 0
    missing: list[str] = field(default_factory=list)


def count(users: list[dict[str, Any]]) -> Counts:
    """Administrators are counted whether active or not; the missing list is
    active accounts that are not administrators, as the action would serve."""
    c = Counts(total=len(users))
    for u in users:
        if not is_active(u):
            c.suspended_or_archived += 1
            continue
        if is_admin(u):
            c.administrators += 1
            continue
        c.active_members += 1
        if not recovery_of(u):
            c.missing.append(str(u.get("primaryEmail") or "?"))
    c.missing.sort(key=str.lower)
    return c


def _refusal(status: int, body: Any) -> str:
    msg = ""
    if isinstance(body, dict):
        msg = str((body.get("error") or {}).get("message") or "")
    return f"HTTP {status}" + (f": {msg}" if msg else "")


class ReadRefused(Exception):
    pass


async def list_users(get: Get, token: str) -> list[dict[str, Any]]:
    users: list[dict[str, Any]] = []
    page_token: Optional[str] = None
    while True:
        params: dict[str, Any] = {"customer": "my_customer", "maxResults": PAGE,
                                  "projection": "full", "orderBy": "email"}
        if page_token:
            params["pageToken"] = page_token
        status, body = await get(_USERS_URL, token, params)
        if status != 200 or not isinstance(body, dict):
            raise ReadRefused("Google refused the list of users (" + _refusal(status, body) + ").")
        users.extend(body.get("users") or [])
        page_token = body.get("nextPageToken")
        if not page_token:
            return users


def _pick_user(users: list[dict[str, Any]]) -> str:
    for u in users:
        if is_active(u) and not is_admin(u):
            return str(u.get("primaryEmail") or "")
    return str(users[0].get("primaryEmail") or "") if users else ""


async def run(conn: Connection, *, mint: Mint, get: Get, user: str = "",
              out: Callable[[str], None] = print) -> int:
    if conn.problem or conn.info is None:
        out(conn.problem or "No Google connection.")
        return 2
    out(f"Google connection: {conn.source}, acting as {conn.admin}.")
    out(f"Permission asked for: {DIRECTORY_WRITE_SCOPE.rsplit('/', 1)[-1]} (the one mailbox creation uses).")
    try:
        token = await asyncio.to_thread(mint, conn.info, [DIRECTORY_WRITE_SCOPE], conn.admin)
    except Exception as exc:  # noqa: BLE001 — google-auth raises its own types
        text = str(exc)
        if "unauthorized_client" in text:
            out("Token refused: unauthorized_client. The domain-wide delegation grant for this "
                "service account does not include admin.directory.user, so nothing could be "
                "read or counted.")
        else:
            short = text.split("{", 1)[0].strip().rstrip(",(").strip() or type(exc).__name__
            out(f"Token refused: {short}. Nothing could be read or counted.")
        return 3
    try:
        users = await list_users(get, token)
    except ReadRefused as exc:
        out(str(exc))
        return 4
    c = count(users)
    out("")
    out(f"Accounts in the Workspace: {c.total}")
    out(f"  suspended or archived (left out): {c.suspended_or_archived}")
    out(f"  active administrators (left out): {c.administrators}")
    out(f"  active, not administrators: {c.active_members}")
    out(f"  of those, with no recovery email: {len(c.missing)}")
    if c.missing:
        out(f"First {min(SHOW, len(c.missing))} with no recovery email:")
        for addr in c.missing[:SHOW]:
            out(f"  {addr}")

    target = (user or "").strip() or _pick_user(users)
    out("")
    if not target:
        out("Fact 11 read check: not made, the Workspace has no account to read.")
        return 0
    status, body = await get(_USER_URL.format(email=target), token, None)
    if status != 200 or not isinstance(body, dict):
        out(f"Fact 11 read check for {target}: refused ({_refusal(status, body)}).")
        return 4
    present = "recoveryEmail" in body
    out(f"Fact 11 read check for {target}, with admin.directory.user:")
    out(f"  recovery email: {recovery_of(body) or '(none set)'}"
        + ("" if present else " (field absent from Google's answer)"))
    out(f"  super administrator: {'yes' if body.get('isAdmin') else 'no'}")
    out(f"  delegated administrator: {'yes' if body.get('isDelegatedAdmin') else 'no'}")
    out(f"  suspended: {'yes' if body.get('suspended') else 'no'}")
    return 0


async def _stored_config(settings: Any) -> Optional[dict[str, Any]]:
    from core.app_config import make_app_config_store

    store = make_app_config_store(settings)
    if store is None:
        return None
    try:
        return await store.get_google_config()
    except Exception:  # noqa: BLE001 — a database hiccup falls back to the settings
        return None
    finally:
        await store.dispose()


async def _main(user: str) -> int:
    from core.config import get_settings

    settings = get_settings()
    conn = connection_from(await _stored_config(settings), settings)
    return await run(conn, mint=_default_mint, get=_default_get, user=user)


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--user", default="", help="the account read for the fact 11 check")
    args = ap.parse_args(argv)
    return asyncio.run(_main(args.user))


if __name__ == "__main__":
    sys.exit(main())
