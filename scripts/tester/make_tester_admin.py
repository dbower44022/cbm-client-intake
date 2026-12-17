#!/usr/bin/env python3
"""Make the tester's own administrator on the Association's CRM (#144, ruling TR4).

``prds/144-tester-role-plan.md``, "The tester's administrator". One Admin-type
user, ``tester.admin@bma.test`` ("Tester Admin"), on the Business Mentors
Association's CRM and no other. Its password is generated here, set on the
user, and written straight into the test credential file through
``scripts/tester/credentials.py``. It is never printed, logged or shown.

This is an account that is not a person, so it is made by a script in the
repository, dry run first (root ``CLAUDE.md``, "No account is ever created by
hand"; the pattern of ``scripts/rehearsal/apply_api_half.py`` and
``scripts/migrate_training_help_user.py``).

Run from the repository folder::

    uv run python scripts/tester/make_tester_admin.py                    # dry run
    uv run python scripts/tester/make_tester_admin.py --apply            # create it
    uv run python scripts/tester/make_tester_admin.py --new-password --apply

``--env-file`` (default ``~/.config/cbm-bma/bma.env``) names the CRM
administrator's credential file. The script reads it itself, with a parser,
and never prints a value from it. Every CRM but
``https://crm.businessmentorsassociation.org`` is refused before any sign-in.

Run again, it changes nothing: an existing account is reported, never
altered, and its password is replaced only when ``--new-password`` is given.
An existing account that differs from the wanted one (not Admin, inactive, a
different name) is reported and left as it is; deactivating it in User
Administration is how the account is switched off.

Exit codes: 0 nothing to do or done; 1 the dry run found work, or the account
differs; 2 refused or failed; 3 the CRM could not be reached.
"""
from __future__ import annotations

import argparse
import asyncio
import secrets
import string
import sys
from pathlib import Path
from typing import Any, Awaitable, Callable
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parents[2]
for _p in (REPO, REPO / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import httpx  # noqa: E402

from core.espo import EspoError, EspoTransportError  # noqa: E402
from scripts.tester import credentials as creds  # noqa: E402

#: The one CRM this script may change.
ASSOCIATION_CRM_HOST = "crm.businessmentorsassociation.org"
DEFAULT_ENV_FILE = "~/.config/cbm-bma/bma.env"

USER_NAME = "tester.admin@bma.test"
FIRST_NAME = "Tester"
LAST_NAME = "Admin"
#: What the account must be. ``emailAddress`` is a ``bma.test`` address, which
#: can never hold a mailbox and which the application's guard never mails.
WANTED: dict[str, Any] = {
    "userName": USER_NAME,
    "type": "admin",
    "isActive": True,
    "firstName": FIRST_NAME,
    "lastName": LAST_NAME,
    "emailAddress": USER_NAME,
}
#: The fields compared on an existing account (the e-mail is shown, not judged).
_COMPARED = ("type", "isActive", "firstName", "lastName")

EXIT_OK, EXIT_WORK, EXIT_REFUSED, EXIT_UNREACHABLE = 0, 1, 2, 3


class Refused(Exception):
    """The run stops here; the message says why and never carries a secret."""


# --- the boundary ------------------------------------------------------------

def check_crm(base_url: str) -> str:
    """Return the Association's CRM address, or raise :class:`Refused`.

    Only ``https://crm.businessmentorsassociation.org`` (port 443, no path, no
    user name in the address) passes."""
    text = (base_url or "").strip()
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        raise Refused(f"REFUSING: {text!r} is not an address.") from None
    host = (parts.hostname or "").lower()
    if (parts.scheme != "https" or host != ASSOCIATION_CRM_HOST or port not in (None, 443)
            or "@" in parts.netloc or parts.path not in ("", "/")
            or parts.query or parts.fragment):
        raise Refused(
            f"REFUSING: {text or '(no CRM address)'!r} is not the Association's CRM. "
            f"This script changes only https://{ASSOCIATION_CRM_HOST}.")
    return f"https://{ASSOCIATION_CRM_HOST}"


def generate_password(length: int = 32) -> creds.Secret:
    """A random password holding upper and lower case letters, digits and
    punctuation (two of each at least), so any CRM strength rule is met."""
    rng = secrets.SystemRandom()
    punct = "-_.!#%+="
    pools = (string.ascii_uppercase, string.ascii_lowercase, string.digits, punct)
    chars = [rng.choice(pool) for pool in pools for _ in range(2)]
    everything = "".join(pools)
    chars += [rng.choice(everything) for _ in range(length - len(chars))]
    rng.shuffle(chars)
    return creds.Secret("".join(chars))


def _hide(text: str, secret: creds.Secret | None) -> str:
    """``text`` with the password, if it appears, replaced by the placeholder."""
    if secret is not None:
        text = text.replace(secret.reveal(), creds.Secret.PLACEHOLDER)
    return text


# --- the CRM (replaced by fakes in the tests) ---------------------------------

async def admin_client(base: str, user: str, password: str) -> Any:
    """Sign in as the CRM administrator and return a client acting as it."""
    from assignments.auth import AuthError, login_token
    from core.espo import EspoClient

    try:
        name, token = await login_token(base, user, password, 30)
    except AuthError as exc:
        raise Refused(f"The CRM refused the administrator's sign-in ({exc}).") from None
    return EspoClient.for_user_token(base, name, token)


async def sign_in_works(base: str, user: str, password: creds.Secret) -> bool:
    """True when ``user`` signs in to the CRM with ``password``."""
    from assignments.auth import AuthError, login_token

    try:
        await login_token(base, user, password.reveal(), 30)
    except AuthError:
        return False
    return True


AdminFactory = Callable[[str, str, str], Awaitable[Any]]
SignInCheck = Callable[[str, str, creds.Secret], Awaitable[bool]]


async def _find_user(client: Any) -> dict[str, Any] | None:
    page = await client.list(
        "User", where=[{"type": "equals", "attribute": "userName", "value": USER_NAME}],
        select="id,userName", max_size=5)
    for row in page.get("list", []):
        if (row.get("userName") or "").lower() == USER_NAME:
            return await client.get("User", row["id"])
    return None


def _differences(user: dict[str, Any]) -> list[str]:
    return [f"{k} is {user.get(k)!r}, wanted {WANTED[k]!r}"
            for k in _COMPARED if user.get(k) != WANTED[k]]


def _held_in_file(out) -> bool | None:
    """Whether the credential file already holds a password for the account:
    True or False, or None when the file exists but cannot be used (the
    reason is printed)."""
    path = creds.credential_path()
    if not (path.exists() or path.is_symlink()):
        print(f"Credential file {path}: does not exist yet.", file=out)
        return False
    try:
        held = USER_NAME in creds.signins(path)
    except creds.CredentialError as exc:
        print(f"Credential file: {exc}", file=out)
        return None
    print(f"Credential file {path}: "
          f"{'holds' if held else 'holds no'} password for {USER_NAME}.", file=out)
    return held


# --- the run -----------------------------------------------------------------

async def run(args: argparse.Namespace, *, out,
              connect: AdminFactory = admin_client,
              check_sign_in: SignInCheck = sign_in_works) -> int:
    from espo_admin import credentials as admin_credentials, load_env

    env_file = Path(args.env_file).expanduser()
    if not env_file.is_file():
        raise Refused(f"No credential file at {env_file}.")
    base, admin_user, admin_password = admin_credentials(load_env(env_file, prefer_file=True))
    base = check_crm(base)  # before any sign-in
    if not (admin_user and admin_password):
        raise Refused(f"{env_file} names no CRM administrator "
                      f"(ESPO_ADMIN_USER and ESPO_ADMIN_PASS).")

    mode = "apply" if args.apply else "dry run"
    print(f"CRM: {base} (the Association's) — {mode}", file=out)
    client = await connect(base, admin_user, admin_password)
    me = (await client.app_user()).get("user") or {}
    if me.get("type") != "admin":
        raise Refused("The credential file's CRM sign-in is not an Admin-type user.")

    held = _held_in_file(out)
    if held is None:
        raise Refused("Fix the credential file first; nothing was changed.")

    user = await _find_user(client)
    if user is None:
        print(f"User {USER_NAME}: not found — "
              f"{'creating' if args.apply else 'would create'} it: "
              f"\"{FIRST_NAME} {LAST_NAME}\", type Admin, active, "
              f"email {USER_NAME}, no team, no role.", file=out)
        print(f"Password: {'generated' if args.apply else 'would be generated'}, set on the "
              f"user and written to {creds.credential_path()}; never printed.", file=out)
        if not args.apply:
            print("Dry run: nothing changed. Run again with --apply to make this change.",
                  file=out)
            return EXIT_WORK
        password = generate_password()
        # The file first, so a password set on the CRM is never one nobody holds.
        creds.store({USER_NAME: password})
        try:
            await client.create("User", dict(
                WANTED, password=password.reveal(), passwordConfirm=password.reveal()))
        except Exception as exc:  # noqa: BLE001 — reported without the password
            raise Refused("Creating the user failed: "
                          + _hide(str(exc), password)
                          + " The credential file's entry for it will be replaced "
                            "by the next --apply.") from None
        return await _prove(base, password, check_sign_in, out, "created")

    print(f"User {USER_NAME}: exists (id {user.get('id')}, type {user.get('type')}, "
          f"active {user.get('isActive')}, email {user.get('emailAddress')}).", file=out)
    diffs = _differences(user)
    for d in diffs:
        print(f"  differs: {d} — left as it is; this script never alters an "
              f"existing account.", file=out)

    if not args.new_password:
        if not held:
            print(f"The credential file holds no password for it. Run again with "
                  f"--new-password{'' if args.apply else ' --apply'} to set one.", file=out)
            return EXIT_WORK
        print("Nothing to do." if not diffs else "Nothing changed.", file=out)
        return EXIT_WORK if diffs else EXIT_OK

    print(f"Password: {'replacing' if args.apply else 'would replace'} it with a new "
          f"generated one, written to {creds.credential_path()}; never printed.", file=out)
    if not args.apply:
        print("Dry run: nothing changed. Run again with --new-password --apply.", file=out)
        return EXIT_WORK
    password = generate_password()
    try:
        await client.update("User", user["id"],
                            {"password": password.reveal(), "passwordConfirm": password.reveal()})
    except Exception as exc:  # noqa: BLE001 — reported without the password
        raise Refused("Setting the password failed: " + _hide(str(exc), password)
                      + " The credential file was not changed.") from None
    creds.store({USER_NAME: password})
    code = await _prove(base, password, check_sign_in, out, "password replaced")
    return code if not diffs else max(code, EXIT_WORK)


async def _prove(base: str, password: creds.Secret, check_sign_in: SignInCheck,
                 out, done: str) -> int:
    """Sign in as the new account with the stored password; say only whether it worked."""
    if await check_sign_in(base, USER_NAME, password):
        print(f"User {USER_NAME}: {done}; the password is in {creds.credential_path()} "
              f"and a CRM sign-in with it succeeded.", file=out)
        return EXIT_OK
    print(f"User {USER_NAME}: {done}, but a CRM sign-in with the stored password was "
          f"refused. Run again with --new-password --apply.", file=out)
    return EXIT_REFUSED


def main(argv: list[str] | None = None, *, out=None,
         connect: AdminFactory = admin_client,
         check_sign_in: SignInCheck = sign_in_works) -> int:
    out = out or sys.stdout
    parser = argparse.ArgumentParser(
        description="Make the tester's own administrator on the Association's CRM (#144).")
    parser.add_argument("--env-file", default=DEFAULT_ENV_FILE,
                        help="the CRM administrator's credential file (read, never printed)")
    parser.add_argument("--apply", action="store_true", help="make the change (dry run without)")
    parser.add_argument("--new-password", action="store_true",
                        help="replace the existing account's password with a new generated one")
    args = parser.parse_args(argv)
    try:
        return asyncio.run(run(args, out=out, connect=connect, check_sign_in=check_sign_in))
    except Refused as exc:
        print(exc, file=out)
        return EXIT_REFUSED
    except creds.CredentialError as exc:
        print(exc, file=out)
        return EXIT_REFUSED
    except (EspoTransportError, httpx.HTTPError) as exc:
        print(f"Could not reach the CRM: {type(exc).__name__}: {exc}", file=out)
        return EXIT_UNREACHABLE
    except EspoError as exc:
        print(f"The CRM refused a read: {exc}", file=out)
        return EXIT_REFUSED


if __name__ == "__main__":
    sys.exit(main())
