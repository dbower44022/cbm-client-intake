#!/usr/bin/env python3
"""Make a chapter's agreed administrator accounts on its CRM (#130, task 3).

``prds/130-no-hand-made-accounts-scripts.md``, task 3 "admins"; deployment
guide step 14.3. No account is ever made by hand (root ``CLAUDE.md``), so the
administrators a chapter agrees to (its own technical person, and the
Association's support administrator) are made by this script.

**The agreed list is a private file, never the repository** (Doug's ruling
130.8, 12-20-26). The repository is public, so the administrators' names and
email addresses are kept off GitHub, in a file on the computer the script runs
on, mode 600, one per chapter. The script reads it and never copies a name or
an address anywhere but the terminal. The file's shape, with invented values::

    # ~/.config/cbm-admins/administrators-demo.yaml  (mode 600; never committed)
    demo:                          # a section per chapter, named by its short label
      technical_person:            # a role: one person, or a list of people
        name: Pat Example
        email: pat.example@demo-chapter.example.com
      support_administrator:
        name: Sam Sample
        email: sam.sample@association.example.com

A file holding one chapter may leave out the section and start at the roles.
A file holding several chapters names the section with ``--section`` when the
section is not named by the chapter's short label (``--section association``
for the Association, whose short label is ``bma``). Keys other than ``name``,
``email``, ``first_name`` and ``last_name`` are ignored. The file holds no
passwords.

What a run does:

- **Each agreed administrator** is looked for by user name and by email
  address. One the CRM already holds is reported, and nothing is made for
  them; one whose account is not an active Admin is reported as differing and
  left as it is. One the CRM does not hold is made: Admin, active, the chapter
  email address as user name and email, the name from the file, no team, no
  role and **no password**. The person sets their own password through
  "Forgot your password?" on the applications' sign-in page.
- **Every other Admin account** on the CRM is listed and flagged, except the
  CRM's installer ``admin``, the configuration administrator ``crm.config``
  and the provisioning administrator (``ESPO_PROVISION_USERNAME`` in the
  credential file, else ``SHORT-LABEL.provision``). A flagged account is never
  changed or demoted: step 14.3 asks the chapter about it.

Run from the repository folder::

    uv run python scripts/accounts/make_admins.py \\
        --values prds/chapter-network/chapters/SHORT-LABEL-values.yaml \\
        --admins ~/.config/cbm-admins/administrators-SHORT-LABEL.yaml   # dry run
    ... --apply                                                         # makes them

``--admins`` defaults to ``~/.config/cbm-admins/administrators-SHORT-LABEL.yaml``;
``--env-file`` to ``~/.config/cbm-SHORT-LABEL/SHORT-LABEL.env``, the
credential file whose administrator (``ESPO_ADMIN_*``) the script signs in as.

Undone by deactivating the account in User Administration.

Exit codes: 0 nothing to do or done; 1 the dry run found work, or an account
differs or is flagged; 2 refused or failed; 3 the CRM could not be reached.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

REPO = Path(__file__).resolve().parents[2]
for _p in (REPO, REPO / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from scripts.accounts import common as c  # noqa: E402

CONFIG_USER = "crm.config"
INSTALLER_USER = "admin"
PROVISION_KEY = "ESPO_PROVISION_USERNAME"
ADMIN_TYPES = ("admin", "super-admin")

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PAGE = 200  # a larger list page is a 403 (root CLAUDE.md)


def default_admins_file(chapter: c.Chapter) -> Path:
    """``~/.config/cbm-admins/administrators-SHORT-LABEL.yaml``."""
    return Path.home() / ".config" / "cbm-admins" / f"administrators-{chapter.slug}.yaml"


# --- the private list ---------------------------------------------------------

@dataclass(frozen=True)
class Agreed:
    role: str
    email: str
    first_name: str
    last_name: str

    @property
    def name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


def _is_person(value: Any) -> bool:
    return isinstance(value, dict) and "email" in value


def _is_roles(section: Any) -> bool:
    return isinstance(section, dict) and bool(section) and any(
        _is_person(v) or isinstance(v, list) for v in section.values())


def _person(role: str, raw: Any, where: str) -> Agreed:
    if not _is_person(raw):
        raise c.Refused(f"{where}: role {role!r} needs a name and an email.")
    email = str(raw.get("email") or "").strip().lower()
    if not _EMAIL_RE.match(email):
        raise c.Refused(f"{where}: role {role!r} has no valid email address.")
    first = str(raw.get("first_name") or "").strip()
    last = str(raw.get("last_name") or "").strip()
    if not (first or last):
        words = str(raw.get("name") or "").split()
        if not words:
            raise c.Refused(f"{where}: role {role!r} has no name.")
        first, last = " ".join(words[:-1]), words[-1]
    return Agreed(role=role.replace("_", " "), email=email, first_name=first, last_name=last)


def read_agreed(path: Path, chapter: c.Chapter, section: str | None = None) -> list[Agreed]:
    """The agreed administrators for ``chapter`` from the private file.

    The file must be the runner's own plain file, mode 600 or 400. Error text
    names keys and sections only, never a name or an address."""
    import yaml

    path = Path(path).expanduser()
    c._check_own_private_file(path)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise c.Refused(f"{path} could not be read as YAML ({type(exc).__name__}).") from None
    if not isinstance(data, dict) or not data:
        raise c.Refused(f"{path} lists no administrators.")
    if section:
        if section not in data:
            raise c.Refused(f"{path} has no section {section!r} "
                            f"(sections: {', '.join(map(str, data))}).")
        roles = data[section]
    elif _is_roles(data):
        roles = data
    elif chapter.slug in data:
        roles = data[chapter.slug]
    elif len(data) == 1:
        roles = next(iter(data.values()))
    else:
        raise c.Refused(f"{path} holds several chapters ({', '.join(map(str, data))}) and "
                        f"none is named {chapter.slug!r}; name one with --section.")
    if not _is_roles(roles):
        raise c.Refused(f"{path}: the chosen section lists no administrators.")
    agreed: list[Agreed] = []
    for role, raw in roles.items():
        for item in (raw if isinstance(raw, list) else [raw]):
            agreed.append(_person(str(role), item, str(path)))
    seen: set[str] = set()
    for a in agreed:
        if a.email in seen:
            raise c.Refused(f"{path}: one email address is listed twice ({a.role}).")
        seen.add(a.email)
    return agreed


# --- the CRM ------------------------------------------------------------------

async def _all_admins(client: Any) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        page = await client.list(
            "User", where=[{"type": "in", "attribute": "type", "value": list(ADMIN_TYPES)}],
            select="id,userName,type,isActive,emailAddress,firstName,lastName",
            max_size=_PAGE, offset=offset, order_by="userName")
        batch = page.get("list", [])
        rows += batch
        offset += len(batch)
        if len(batch) < _PAGE or offset >= int(page.get("total") or 0):
            return rows


async def _find_by_email(client: Any, email: str) -> dict[str, Any] | None:
    page = await client.list(
        "User", where=[{"type": "equals", "attribute": "emailAddress", "value": email}],
        select="id,userName", max_size=5)
    for row in page.get("list", []):
        return await client.get("User", row["id"])
    return None


async def find_existing(client: Any, email: str) -> dict[str, Any] | None:
    """The account a person already holds: by user name, then by email."""
    return await c.find_user(client, email) or await _find_by_email(client, email)


def _judge(user: dict[str, Any]) -> list[str]:
    diffs = []
    if user.get("type") not in ADMIN_TYPES:
        diffs.append(f"type is {user.get('type')!r}, wanted 'admin'")
    if user.get("isActive") is not True:
        diffs.append(f"isActive is {user.get('isActive')!r}, wanted True")
    return diffs


def wanted_user(person: Agreed) -> dict[str, Any]:
    """The account as it is made: no password, no team, no role."""
    return {"userName": person.email, "emailAddress": person.email,
            "firstName": person.first_name, "lastName": person.last_name,
            "type": "admin", "isActive": True}


# --- the run --------------------------------------------------------------------

async def run(args: argparse.Namespace, *, out: TextIO,
              sign_in: c.SignIn = c.sign_in_admin) -> int:
    chapter = c.load_chapter(args.values)
    admins_path = (Path(args.admins).expanduser() if args.admins
                   else default_admins_file(chapter))
    agreed = read_agreed(admins_path, chapter, args.section)   # before any sign-in
    env_path = c.credential_file_for(args, chapter)
    provision_user = (c.read_credential_file(env_path).get(PROVISION_KEY, "").strip()
                      or f"{chapter.slug}.provision")
    client, admin = await c.connect_admin(chapter, env_path, sign_in=sign_in)

    plan = c.Plan(apply=args.apply, out=out)
    plan.guard(admin.password)
    plan.say(f"CRM: {admin.base} ({chapter.name}) — {'apply' if args.apply else 'dry run'}")
    plan.say(f"Agreed administrators: {admins_path} ({len(agreed)} listed)")

    accounted: set[str] = set()
    for person in agreed:
        target = f"Admin {person.email} ({person.role}, {person.name})"
        user = await find_existing(client, person.email)
        if user is not None:
            accounted.add(str(user.get("id")))
            diffs = _judge(user)
            for d in diffs:
                plan.differs(target, d)
            if not diffs:
                plan.present(target, f"exists as {user.get('userName')} "
                                     f"(id {user.get('id')}); nothing made")
            continue
        plan.change("create", target, "type Admin, active, no team, no role, no password; "
                                      "the person sets their own through "
                                      "\"Forgot your password?\"")
        if args.apply:
            try:
                made = await client.create("User", wanted_user(person))
                accounted.add(str((made or {}).get("id")))
            except Exception as exc:  # noqa: BLE001 — carries no password: none is sent
                plan.failed(target, f"the create failed ({c.hide(str(exc), admin.password)})")

    known = {CONFIG_USER, INSTALLER_USER, provision_user.lower()}
    agreed_emails = {a.email for a in agreed}
    for user in await _all_admins(client):
        name = (user.get("userName") or "").strip()
        email = (user.get("emailAddress") or "").strip().lower()
        if (str(user.get("id")) in accounted or name.lower() in known
                or name.lower() in agreed_emails or email in agreed_emails):
            continue
        state = "active" if user.get("isActive") else "inactive"
        plan.differs(f"Admin {name}",
                     f"{state}, not on the agreed list; ask the chapter (step 14.3); "
                     f"never changed by this script")
    return plan.finish()


def main(argv: list[str] | None = None, *, out: TextIO | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    c.add_common_arguments(parser)
    parser.add_argument("--admins", default=None,
                        help="the private list of agreed administrators (ruling 130.8; "
                             "never in the repository); default "
                             "~/.config/cbm-admins/administrators-SHORT-LABEL.yaml")
    parser.add_argument("--section", default=None,
                        help="the chapter's section in a file that holds several "
                             "(default: the chapter's short label)")
    args = parser.parse_args(argv)
    out = out or sys.stdout
    return c.run_script(lambda: run(args, out=out), out=out)


if __name__ == "__main__":
    sys.exit(main())
