"""Add (or replace) one role in *Training sign-ins*, keeping every other role.

*Training sign-ins* (``TRAINING_SIGNINS``) is a secret: System Settings never
shows it, and saving it there replaces the whole value, so adding one role
meant retyping every role's username and password by hand, where one slip
silently drops a role from every course that uses it (Doug, 12-07-26, option
B). This reads the stored value, changes one entry, writes it back through the
settings store (so it is recorded in System Settings' History like a change
made on the page), and reads it back to prove no other role was lost.

The password is asked for at the prompt and never echoed, printed or logged.
Only role names are printed.

Run inside the deployed web container (it needs the database and
``APP_ENCRYPTION_KEY``), from a terminal on your own computer::

    doctl --context bma apps console <app id> web
    PYTHONPATH=/app .venv/bin/python scripts/add_training_signin.py \\
        --role "Marketing Admin" --username mark.marketing@bma.test           # dry run
    ... --apply                                                               # write it

Exit codes: 0 done (or the dry run), 1 refused or the read-back failed,
2 no database or no encryption key here.
"""
from __future__ import annotations

import argparse
import asyncio
import getpass
import sys

sys.path.insert(0, ".")

from core.config import get_settings  # noqa: E402
from core.settings_store import make_settings_store  # noqa: E402
from courses.render import _norm_role, parse_signins  # noqa: E402

KEY = "training_signins"


def _entries(value: str) -> list[tuple[str, str, str]]:
    """The stored entries, in order, as (role, username, password)."""
    out = []
    for entry in (value or "").split(";"):
        parts = [p.strip() for p in entry.split("|", 2)]
        if len(parts) == 3 and all(parts):
            out.append((parts[0], parts[1], parts[2]))
    return out


def _join(entries: list[tuple[str, str, str]]) -> str:
    return "; ".join(f"{r} | {u} | {p}" for r, u, p in entries)


def changed_value(current: str, role: str, username: str, password: str) -> tuple[str, str]:
    """The new value and what happened to ``role`` ("added" or "replaced")."""
    if ";" in password or "|" in password:
        raise ValueError("A password in Training sign-ins may not hold ; or |.")
    entries = _entries(current)
    norm = _norm_role(role)
    kept = [e for e in entries if _norm_role(e[0]) != norm]
    action = "replaced" if len(kept) != len(entries) else "added"
    kept.append((role.strip(), username.strip(), password))
    return _join(kept), action


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--role", required=True, help="the role's name, as courses write it")
    parser.add_argument("--username", required=True, help="the training sign-in's username")
    parser.add_argument("--apply", action="store_true", help="write the change")
    args = parser.parse_args()

    settings = get_settings()
    store = make_settings_store(settings)
    if store is None or not settings.app_encryption_key:
        print("No database or no APP_ENCRYPTION_KEY here: run this in the web container.")
        return 2
    try:
        rows = await store.load()
        current = rows[KEY].value if KEY in rows else (settings.training_signins or "")
        source = "System Settings" if KEY in rows else "the deployment's own value"
        before = [r for r, _, _ in _entries(current)]
        print(f"Training sign-ins now ({source}): {', '.join(before) or 'none'}")
        password = getpass.getpass(f"Password for {args.role} (not shown): ")
        if not password:
            print("No password given; nothing changed.")
            return 1
        new_value, action = changed_value(current, args.role, args.username, password)
        after = [r for r, _, _ in _entries(new_value)]
        print(f"{args.role}: would be {action}. Roles after: {', '.join(after)}")
        if not args.apply:
            print("Dry run only. Re-run with --apply to write it.")
            return 0
        await store.set(KEY, new_value, actor="scripts/add_training_signin.py",
                        reason=f"Training sign-in for {args.role} {action}")
        back = (await store.load()).get(KEY)
        got = parse_signins(back.value if back else "")
        missing = [r for r in after if _norm_role(r) not in got]
        if missing:
            print(f"! Read back is missing: {', '.join(missing)}")
            return 1
        print(f"Written and read back: {', '.join(after)}.")
        return 0
    finally:
        await store.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
