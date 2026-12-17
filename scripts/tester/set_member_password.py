#!/usr/bin/env python3
"""Give the test member, Tess Tester, a password only the tester's tools know (#144, TR5).

``prds/144-tester-role-plan.md``, "The test member". Tess Tester joins through
the Association's registration form and is approved by Doug in Mentor
Administration; provisioning then shows Doug a temporary password. This script
replaces that password: it generates a new one, sets it on her CRM sign-in, and
writes it straight into the test credential file
(``~/.config/cbm-bma/tester-credentials.json``, through ``credentials.py``).
The temporary password Doug saw is then dead, and nobody ever sees the new one.

Doug runs it from the repository folder, dry run first:

    uv run python scripts/tester/set_member_password.py
    uv run python scripts/tester/set_member_password.py --apply

    --env-file ~/.config/cbm-bma/bma.env   the CRM administrator's sign-in (the default)

Guards:

- **the Association's CRM only**: the administrator's CRM address must be
  ``crm.businessmentorsassociation.org``, or nothing is read or written;
- **the test member's sign-in only**: :data:`TEST_MEMBER` and nothing else; the
  sign-in found on the CRM must be that exact user name, a regular user (never
  an administrator, an API user or a portal user) and active;
- **a dry run unless** ``--apply``: the dry run reads the CRM and says what it
  would do, and writes nothing anywhere;
- **no password is printed, logged or returned**: the new one exists only in
  this process, the CRM and the credential file. After setting it, the script
  signs in to the CRM with it once and reports only "accepted" or "refused".
"""
from __future__ import annotations

import argparse
import asyncio
import secrets
import string
import sys
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parents[2]
for _p in (REPO, REPO / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from scripts.tester import credentials as creds  # noqa: E402

#: The test member's sign-in: her chapter mailbox, which provisioning makes her
#: CRM user name. The name "Tess Tester" is a placeholder Doug may change
#: (the plan's TR5); change it here and nowhere else.
TEST_MEMBER = "tess.tester@mentorsassociation.org"
#: Her name as the CRM shows it, for the messages.
TEST_MEMBER_NAME = "Tess Tester"

#: The one CRM this script may touch: the Association's.
ASSOCIATION_CRM_HOST = "crm.businessmentorsassociation.org"
DEFAULT_ENV_FILE = "~/.config/cbm-bma/bma.env"

_LOWER, _UPPER, _DIGITS = string.ascii_lowercase, string.ascii_uppercase, string.digits
#: Punctuation that needs no quoting in JSON, a shell or a form.
_MARKS = "-_.!@#%+="


class Refused(Exception):
    """The run is refused; the message says why and never carries a password."""


def check_signin(name: str) -> str:
    """``name`` when it is the test member's sign-in; :class:`Refused` otherwise."""
    given = (name or "").strip().lower()
    if given != TEST_MEMBER:
        raise Refused(
            f"Refused: {name or '(no sign-in)'!r}. This script changes only the test "
            f"member's password ({TEST_MEMBER}); a training sign-in's password is "
            f"never changed (ruling TR3).")
    return TEST_MEMBER


def check_crm(base_url: str) -> str:
    """``base_url`` without a trailing slash when it is the Association's CRM over
    https; :class:`Refused` otherwise."""
    text = (base_url or "").strip()
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        port = -1
        parts = urlsplit("")
    host = (parts.hostname or "").lower()
    if (parts.scheme != "https" or host != ASSOCIATION_CRM_HOST or port not in (None, 443)
            or parts.username is not None or parts.password is not None):
        shown = f"{parts.scheme}://{host}" + (f":{port}" if port else "") if host else "(not set)"
        raise Refused(
            # Only the host is named: an address may carry a user name and password.
            f"Refused: the administrator's CRM is {shown!r}. This script "
            f"changes only the Association's CRM, https://{ASSOCIATION_CRM_HOST}.")
    return text.rstrip("/")


def new_password(length: int = 28) -> creds.Secret:
    """A random password with a lower-case letter, a capital, a digit and a mark,
    so any password rule the CRM sets is met."""
    alphabet = _LOWER + _UPPER + _DIGITS + _MARKS
    while True:
        value = "".join(secrets.choice(alphabet) for _ in range(length))
        if (any(c in _LOWER for c in value) and any(c in _UPPER for c in value)
                and any(c in _DIGITS for c in value) and any(c in _MARKS for c in value)):
            return creds.Secret(value)


def _check_user(user: Optional[dict[str, Any]]) -> dict[str, Any]:
    if not user:
        raise Refused(
            f"No CRM sign-in {TEST_MEMBER} on the Association's CRM yet. {TEST_MEMBER_NAME} "
            f"gets one when Doug approves her in Mentor Administration; run this after that.")
    found = (user.get("userName") or "").strip().lower()
    if found != TEST_MEMBER:  # a CRM that matched loosely must not widen the guard
        raise Refused(f"The CRM answered with the sign-in {found!r}, not {TEST_MEMBER}; nothing done.")
    kind = (user.get("type") or "").strip().lower()
    if kind != "regular":
        raise Refused(
            f"{TEST_MEMBER} is a {kind or 'blank'}-type user on the CRM, not a regular one. "
            f"The test member must be an ordinary member; nothing done.")
    if not user.get("isActive"):
        raise Refused(
            f"{TEST_MEMBER} is inactive on the CRM. Make it active in User Administration "
            f"first (Doug's go); nothing done.")
    return user


async def _default_connect(env: dict[str, str]):
    from espo_admin import connect

    return await connect(env)


async def _default_try_signin(base: str, name: str, password: creds.Secret) -> str:
    """"accepted", "refused" or "not checked" — one CRM sign-in with the new password."""
    from assignments.auth import AuthError, login_token
    from core.espo import EspoError

    try:
        await login_token(base, name, password.reveal(), 30)
    except AuthError:
        return "refused"
    except EspoError:
        return "not checked"
    return "accepted"


def _load_env(path: str) -> dict[str, str]:
    from espo_admin import load_env

    file = Path(path).expanduser()
    if not file.is_file():
        raise Refused(f"No such credential file: {file}. Name the CRM administrator's "
                      f"file with --env-file (the default is {DEFAULT_ENV_FILE}).")
    return load_env(file, prefer_file=True)


async def run(argv: Optional[list[str]] = None, *,
              connect: Optional[Callable[[dict[str, str]], Awaitable[Any]]] = None,
              try_signin: Optional[Callable[[str, str, creds.Secret], Awaitable[str]]] = None,
              load_env: Optional[Callable[[str], dict[str, str]]] = None,
              out=None) -> int:
    out = out or sys.stdout
    parser = argparse.ArgumentParser(
        description="Give the test member a password only the tester's tools know (#144).")
    parser.add_argument("--apply", action="store_true",
                        help="set the new password and store it (without it: a dry run)")
    parser.add_argument("--env-file", default=DEFAULT_ENV_FILE,
                        help=f"the CRM administrator's credential file (default {DEFAULT_ENV_FILE})")
    parser.add_argument("--signin", default=TEST_MEMBER,
                        help=f"the sign-in to change; only {TEST_MEMBER} is accepted")
    args = parser.parse_args(argv)

    try:
        name = check_signin(args.signin)
        env = (load_env or _load_env)(args.env_file)
        from espo_admin import credentials as admin_credentials

        base = check_crm(admin_credentials(env)[0])
    except Refused as exc:
        print(exc, file=out)
        return 2

    from core.espo import EspoError

    client, me = await (connect or _default_connect)(env)
    try:
        if (me or {}).get("type") != "admin":
            print("The credential file's CRM sign-in is not an administrator; a password "
                  "is set only by one. Nothing done.", file=out)
            return 2
        user = await client.find_one("User", "userName", name,
                                     select="id,userName,type,isActive,name")
        _check_user(user)
    except Refused as exc:
        print(exc, file=out)
        return 2
    except EspoError as exc:
        print(f"The CRM's users could not be read: {exc}. Nothing done.", file=out)
        return 3

    path = creds.credential_path()
    print(f"The Association's CRM: {base}", file=out)
    print(f"The sign-in: {name} ({user.get('name') or TEST_MEMBER_NAME}), regular, active.",
          file=out)
    if not args.apply:
        print(f"Dry run: would set a new random password on {name} and store it in {path} "
              f"(mode 600). Nothing was changed. Run again with --apply to do it.", file=out)
        return 0

    password = new_password()
    try:
        await client.update("User", user["id"],
                            {"password": password.reveal(), "passwordConfirm": password.reveal()})
    except EspoError as exc:
        # The CRM's answer never echoes the request body; it is safe to show.
        print(f"The CRM refused the new password; nothing was stored and her password "
              f"is unchanged. The CRM said: {exc}", file=out)
        return 1
    print(f"Set a new password on {name} at the CRM.", file=out)
    try:
        creds.store({name: password}, path)
    except creds.CredentialError as exc:
        print(f"The new password could NOT be stored: {exc} Her CRM password has changed "
              f"and is now known to nobody; run again with --apply once the file is "
              f"fixed, which sets another.", file=out)
        return 1
    print(f"Stored it in {path}.", file=out)
    outcome = await (try_signin or _default_try_signin)(base, name, password)
    print(f"A CRM sign-in as {name} with it: {outcome}.", file=out)
    return 0 if outcome == "accepted" else 1


def main(argv: Optional[list[str]] = None) -> int:
    return asyncio.run(run(argv))


if __name__ == "__main__":
    sys.exit(main())
