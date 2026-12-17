#!/usr/bin/env python3
"""Store the training sign-ins' passwords for the tester (#144, ruling TR3).

Doug runs this ONCE, in his own terminal, from the repository folder:

    uv run python scripts/tester/set_credentials.py

It asks for each of the six training sign-ins' passwords in turn and echoes
nothing. Each one is tried against the Association's sign-in
(``POST /api/portal/login``) and reported only as "accepted" or "refused". The
accepted ones are written to the test credential file
(``~/.config/cbm-bma/tester-credentials.json``, mode 600); a refused one is not
written. Press Enter at a prompt to skip that sign-in.

    --only joe.mentor@bma.test     ask for one sign-in only (repeatable)
    --base-url http://localhost:8000   try the passwords against a local copy

No password is printed, logged or kept anywhere but that file. A session never
runs this script against the real file: it is Doug's.
"""
from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path
from typing import Callable

import httpx

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts.tester import credentials as creds  # noqa: E402


def _try(client: httpx.Client, base: str, name: str, password: creds.Secret) -> tuple[str, str]:
    """("accepted" | "refused" | "not checked", a reason without the password)."""
    try:
        resp = client.post(f"{base}/api/portal/login",
                           json={"username": name, "password": password.reveal()})
    except httpx.HTTPError as exc:
        # The exception names the address, never the request body.
        return "not checked", f"the sign-in could not be reached ({type(exc).__name__})"
    try:
        if resp.status_code == 200:
            return "accepted", ""
        if resp.status_code == 401:
            return "refused", "the sign-in refused the user name and password"
        return "not checked", f"the sign-in answered HTTP {resp.status_code}"
    finally:
        try:
            client.post(f"{base}/api/portal/logout")  # ends the application session
        except httpx.HTTPError:
            pass
        client.cookies.clear()


def main(argv: list[str] | None = None, *,
         ask: Callable[[str], str] | None = None,
         transport: httpx.BaseTransport | None = None,
         out=None) -> int:
    out = out or sys.stdout
    parser = argparse.ArgumentParser(
        description="Store the training sign-ins' passwords for the tester (#144).")
    parser.add_argument("--only", action="append", default=[], metavar="SIGN-IN",
                        help="ask for this training sign-in only (repeatable)")
    parser.add_argument("--base-url", default=creds.ASSOCIATION_APPS,
                        help="where to try the passwords (the Association or http://localhost)")
    args = parser.parse_args(argv)

    try:
        base = creds.check_address(args.base_url)
    except creds.AddressError as exc:
        print(exc, file=out)
        return 2
    names = [n.strip() for n in args.only] or list(creds.TRAINING_SIGNINS)
    unknown = [n for n in names if n not in creds.TRAINING_SIGNINS]
    if unknown:
        print("Not a training sign-in: " + ", ".join(unknown) + ". The six are: "
              + ", ".join(creds.TRAINING_SIGNINS) + ".", file=out)
        return 2
    if ask is None:
        if not sys.stdin.isatty():
            print("Run this in your own terminal: it asks for each password and "
                  "shows nothing as you type.", file=out)
            return 2
        ask = getpass.getpass

    path = creds.credential_path()
    print(f"Passwords are tried at {base} and kept in {path} (mode 600).", file=out)
    print("Type each password and press Enter; nothing shows as you type. "
          "Press Enter alone to skip one.", file=out)
    accepted: dict[str, creds.Secret] = {}
    results: list[tuple[str, str, str]] = []
    with httpx.Client(timeout=30.0, transport=transport, follow_redirects=False) as client:
        for name in names:
            typed = ask(f"Password for {name}: ")
            if not typed:
                results.append((name, "skipped", ""))
                print(f"  {name}: skipped", file=out)
                continue
            secret = creds.Secret(typed)
            del typed
            outcome, why = _try(client, base, name, secret)
            results.append((name, outcome, why))
            print(f"  {name}: {outcome}" + (f" ({why})" if why and outcome != "accepted" else ""),
                  file=out)
            if outcome == "accepted":
                accepted[name] = secret

    if accepted:
        try:
            creds.store(accepted, path)
        except creds.CredentialError as exc:
            print(f"Nothing was stored: {exc}", file=out)
            return 1
        print(f"Stored {len(accepted)} password(s) in {path}.", file=out)
    else:
        print("Nothing was stored.", file=out)
    missed = [n for n, outcome, _ in results if outcome in ("refused", "not checked")]
    if missed:
        print("Not stored: " + ", ".join(missed) + ". Run again for each with --only <sign-in>.",
              file=out)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
