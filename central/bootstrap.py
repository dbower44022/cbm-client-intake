"""The first administrator, and the way back in (prds/central-services-plan.md
phase 6; stop 6a, ruling 1, Doug 12-13-26).

A central deployment with no CRM has no sign-in of its own: people arrive only
through an enrolled chapter's *Central services* tile, and only an
administrator can issue the enrollment code a chapter needs. This command,
run in the deployment's console, breaks that circle:

    python -m central.bootstrap add-chapter --name "Cleveland Business Mentors" --abbreviation CBM
    python -m central.bootstrap issue-code --abbreviation CBM
    python -m central.bootstrap admin-code
    python -m central.bootstrap publish-key
    python -m central.bootstrap repair-key

``add-chapter`` lists a chapter and prints its enrollment code; ``issue-code``
prints a new code for a listed chapter; ``admin-code`` prints a one-time
administrator code. The person who should hold the role opens Central services
from their chapter's tile, and the member's page offers *Claim the
administrator role* while no administrator is listed or a code is waiting.
Typing the code there makes them Administrator.

``publish-key`` prints a new release notes publishing key
(prds/132-release-notes-plan.md, task 1): the coordinator's publishing script
sends it with every publish. Only its hash is stored; a new key replaces the
old. It refuses while ``CENTRAL_RELEASE_NOTES`` is off.

``repair-key`` prints a new key for the program that verifies and repairs
defects (prds/170-defect-resolution-plan.md, task 1), in the same way. It
refuses while ``DEFECT_VERIFICATION`` is off.

Every command reads the switches as the running application reads them: the
deployment's environment with the System Settings overrides installed over
it, by :func:`load_stored_settings` (``core.boot_overrides.load_at_boot``, the
function ``create_app`` calls). When the stored settings cannot be read, the
command says so and goes on with the environment's values (#132, 12-21-26:
``publish-key`` refused at the Association, where both switches were on only
at System Settings).

The same ``admin-code`` is the way back in when the only administrator's
chapter account is gone (decided in phase 6, announced at stop 6b). Holding
the console means holding the Association's DigitalOcean account, which can
already read the central database, so the command gives no one a power they
did not have. A code works once, for :data:`ADMIN_CODE_HOURS`; only its hash
is stored; a newer code replaces an unused one; every use is in the central
system's history.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from core.enrollment import clean_code, digest, new_code

from . import access, service

#: How long an administrator code works: the person may claim it days later.
ADMIN_CODE_HOURS = 72
#: The name the console's actions carry in the history.
CONSOLE = "The deployment's console"
CATEGORY = "People"


def load_stored_settings(out=sys.stdout) -> str:
    """Install the System Settings overrides over the environment, as the
    running application does at boot, and say which values are in force.

    Uses ``core.boot_overrides.load_at_boot``, the function ``create_app``
    calls, so a switch turned on at System Settings counts in a console
    command exactly as it does in the application. Every console command of
    the central system calls this one function (``main`` here and
    ``scripts/import_courses_to_central.py``). It never raises: an unreadable
    database leaves the environment's values in force (ruling 6), and the line
    printed says so. Must run outside an event loop. Returns the outcome."""
    from core import boot_overrides
    from core.config import get_settings

    loaded = boot_overrides.load_at_boot(get_settings())
    if loaded.outcome == boot_overrides.BOOT_APPLIED:
        print(f"Settings: the environment with {len(loaded.applied_keys)} System Settings "
              "override(s) over it, as the running application has them.", file=out)
    elif loaded.outcome == boot_overrides.BOOT_NONE:
        print("Settings: System Settings holds no override, so the environment's values are "
              "in force, as in the running application.", file=out)
    elif loaded.outcome == boot_overrides.BOOT_FAILED:
        print("Settings: the System Settings overrides could not be read "
              f"({loaded.detail}), so this uses the environment's values only. A switch "
              "turned on at System Settings is not seen.", file=out)
    else:
        print("Settings: the environment's values only (no database, or SETTINGS_OVERRIDES is "
              "off), as in the running application.", file=out)
    return loaded.outcome


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def issue_admin_code(people: Any, now: Optional[datetime] = None) -> tuple[str, datetime]:
    """A new one-time administrator code; an unused earlier one stops working."""
    when = now or _now()
    code = new_code()
    expires = when + timedelta(hours=ADMIN_CODE_HOURS)
    await people.add_admin_code({"code_hash": digest(code), "created_at": when, "expires_at": expires})
    await people.add_history({
        "actor_name": CONSOLE, "category": CATEGORY, "action": "Issue administrator code",
        "summary": "Issued a one-time administrator code in the deployment's console",
        "details": {"expiresAt": expires.isoformat()}})
    return code, expires


async def claim_offered(people: Any, now: Optional[datetime] = None) -> bool:
    """Whether the member's page offers *Claim the administrator role*: while
    no administrator is listed, or while a code from the console is waiting."""
    if not [p for p in await people.list() if "administrator" in p["roles"]]:
        return True
    return await people.live_admin_code(now=now)


async def claim(people: Any, who: dict[str, Any], code: str,
                now: Optional[datetime] = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Make the signed-in person an administrator with a code from the console.
    Returns the person and ``{"roles": {"from", "to"}}``. Raises ValueError
    with the words to show."""
    when = now or _now()
    if who.get("via") != "chapter" or not who.get("chapterId"):
        raise ValueError("Open Central services from your chapter's application first, then "
                         "claim the role there.")
    typed = clean_code(code)
    if not typed:
        raise ValueError("Type the administrator code from the deployment's console.")
    row, took = await people.take_admin_code(digest(typed), by=who.get("name") or who.get("userName") or "",
                                             now=when)
    if not row:
        raise ValueError("The central system does not know this code. Check it against the "
                         "console, or issue a new one there.")
    if not took:
        raise ValueError("This code has already been used, and each one works once. Issue a "
                         "new one in the deployment's console.")
    if row["expires_at"] <= when:
        raise ValueError(f"This code has expired: each one works for {ADMIN_CODE_HOURS} hours. "
                         "Issue a new one in the deployment's console.")
    person = await people.get(who["chapterId"], who["userId"])
    if not person:
        raise ValueError("You are not on the people list yet. " + access.AGAIN)
    was = [r for r in person["roles"] if r in access.ROLES]
    to = was if "administrator" in was else [r for r in access.ROLES if r in was or r == "administrator"]
    if to != was:
        await people.set_roles(who["chapterId"], who["userId"], to,
                               by=f"{CONSOLE} (administrator code)", now=when)
    return await people.get(who["chapterId"], who["userId"]), {"roles": {"from": was, "to": to}}


# --- the console command ---------------------------------------------------------------------


async def _chapter_by_abbreviation(store: Any, abbreviation: str) -> dict[str, Any]:
    abbr = abbreviation.strip().upper()
    for row in await store.list():
        if (row.get("abbreviation") or "").upper() == abbr:
            return row
    raise LookupError(f"No chapter with the abbreviation {abbr} is listed.")


async def _run(args: argparse.Namespace, out=sys.stdout) -> int:
    from core.config import get_settings

    from .store import chapter_store, people_store

    settings = get_settings()
    chapters, people = chapter_store(settings), people_store(settings)
    if chapters is None or people is None:
        print("This deployment has no database (DATABASE_URL is empty), so there is nothing to "
              "set up.", file=out)
        return 2
    if not settings.central_services:
        print("Central services is switched off on this deployment (CENTRAL_SERVICES). Switch it "
              "on first.", file=out)
        return 2
    base = (settings.app_base_url or "this deployment's address").rstrip("/")

    if args.command == "publish-key":
        return await _publish_key(settings, people, out)

    if args.command == "repair-key":
        return await _repair_key(settings, people, out)

    if args.command in ("add-chapter", "issue-code"):
        if args.command == "add-chapter":
            body = {"name": args.name, "abbreviation": args.abbreviation, "appUrl": args.app_url or ""}
            row = await service.add_chapter(chapters, body, CONSOLE)
            await people.add_history({
                "actor_name": CONSOLE, "category": "Chapters", "action": "Add chapter",
                "summary": f"Added chapter {row['name']} in the deployment's console",
                "details": {"chapterId": row["id"], "chapter": row["name"]}})
        else:
            row = await _chapter_by_abbreviation(chapters, args.abbreviation)
        row, code, expires = await service.issue_code(chapters, row["id"], CONSOLE)
        await people.add_history({
            "actor_name": CONSOLE, "category": "Chapters", "action": "Issue enrollment code",
            "summary": f"Issued an enrollment code for {row['name']} in the deployment's console",
            "details": {"chapterId": row["id"], "chapter": row["name"]}})
        print(f"Chapter: {row['name']} ({row.get('abbreviation') or 'no abbreviation'})", file=out)
        print(f"Enrollment code: {code}", file=out)
        print(f"It works once, until {expires:%Y-%m-%d %H:%M} UTC. At the chapter's System "
              f"Settings, enter it with the central system's address, {base}.", file=out)
        return 0

    code, expires = await issue_admin_code(people)
    print(f"Administrator code: {code}", file=out)
    print(f"It works once, until {expires:%Y-%m-%d %H:%M} UTC. Open Central services from your "
          "chapter's application and choose Claim the administrator role.", file=out)
    return 0


async def _publish_key(settings: Any, people: Any, out) -> int:
    """``publish-key`` (prds/132-release-notes-plan.md, task 1)."""
    from . import release_notes
    from .store import release_note_store

    if not settings.central_release_notes:
        print("Release notes are switched off on this deployment (CENTRAL_RELEASE_NOTES). Switch "
              "them on first.", file=out)
        return 2
    key = await release_notes.issue_key(release_note_store(settings), people)
    print(f"Publishing key: {key}", file=out)
    print("It is shown once and only its hash is kept here; the previous key no longer works. "
          "Keep it on the coordinator's computer in ~/.config/cbm-central/publish.env, never in "
          "the repository.", file=out)
    return 0


async def _repair_key(settings: Any, people: Any, out) -> int:
    """``repair-key`` (prds/170-defect-resolution-plan.md, task 1)."""
    from .repairs import service as repairs
    from .repairs.store import defect_store

    if not settings.defect_verification:
        print("The verification of defects is switched off on this deployment (DEFECT_VERIFICATION). "
              "Switch it on first.", file=out)
        return 2
    key = await repairs.issue_key(defect_store(settings), people)
    print(f"Repair program key: {key}", file=out)
    print("It is shown once and only its hash is kept here; the previous key no longer works. It opens "
          "the program's own addresses and nothing else. Keep it in the program's own account, never in "
          "the repository.", file=out)
    return 0


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m central.bootstrap",
                                description="Set up a central system that has no CRM sign-in.")
    sub = p.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add-chapter", help="List a chapter and print its enrollment code.")
    add.add_argument("--name", required=True)
    add.add_argument("--abbreviation", required=True)
    add.add_argument("--app-url", default="")
    again = sub.add_parser("issue-code", help="Print a new enrollment code for a listed chapter.")
    again.add_argument("--abbreviation", required=True)
    sub.add_parser("admin-code", help="Print a one-time administrator code.")
    sub.add_parser("publish-key", help="Print a new release notes publishing key.")
    sub.add_parser("repair-key", help="Print a new key for the program that verifies and repairs defects.")
    return p


def main(argv: Optional[list[str]] = None, out=None) -> int:
    out = out or sys.stdout
    args = parser().parse_args(argv)
    load_stored_settings(out)

    async def go() -> int:
        from core.store import dispose_shared_engines

        try:
            return await _run(args, out=out)
        except (LookupError, ValueError) as exc:
            print(str(exc), file=out)
            return 1
        finally:
            await dispose_shared_engines()

    return asyncio.run(go())


if __name__ == "__main__":
    raise SystemExit(main())
