#!/usr/bin/env python3
"""The seven per-team test users of deployment guide step 17.1, made by script
(#130, task 4 "test-users"; ``prds/130-no-hand-made-accounts-scripts.md``).

Doug's ruling of 12-14-26: no account is ever made by hand. This script makes,
on one chapter's CRM:

- six Regular users, ``SHORT-LABEL.test.clientadmin``, ``.mentoradmin``,
  ``.partner``, ``.funder``, ``.marketing`` and ``.analytics``, each on exactly
  one team, active, with no email address;
- the seventh, ``SHORT-LABEL.test.mentor``, on the Mentor Team, with the
  Contact (typed Mentor) and the mentor profile (``Test Mentor SHORT-LABEL``:
  Active, accepting new clients, typed Mentor, assigned to the user) that
  Client Administration's Assign list needs. The profile has no chapter email
  address, so no Google mailbox is made and no licence is taken.

Each user's password is minted and written to a credential file BEFORE the
user is made, and never printed: at the Association (short label ``bma``) to
the test credential file through ``scripts/tester/credentials.py``, under the
user name, so the tester signs in as each one; at any other chapter to the
chapter's credential file under ``TEST_<ROLE>_PASS`` (for example
``TEST_CLIENTADMIN_PASS``). A run that stops between the two finds the
password already held and makes the user with it.

Modes (each a dry run without ``--apply``):

- no flag: make whatever is missing. An existing user or profile that differs
  (another type, another team or a second one, inactive) is reported and left
  as it is.
- ``--deactivate``: step 17.9. All seven users set inactive and the test
  mentor's profile set to Inactive.
- ``--reactivate``: the reverse, for a later release's check.

Exit codes as ``common``: 0 nothing to do or done; 1 the dry run found work,
or something differs; 2 refused or failed; 3 the CRM could not be reached.

    uv run python scripts/accounts/make_test_users.py \\
        --values prds/chapter-network/chapters/bma-values.yaml [--apply]
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
for _p in (REPO, REPO / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from scripts.accounts import common  # noqa: E402
from scripts.accounts.common import Plan, Refused, Secret  # noqa: E402

#: The Association's short label: its test passwords go to the tester's file.
ASSOCIATION_SLUG = "bma"


@dataclass(frozen=True)
class TestUser:
    role: str          # the user name's last part, and the credential key's middle
    team: str          # the one team, by its name in the CRM
    first: str
    last: str

    def user_name(self, slug: str) -> str:
        return f"{slug}.test.{self.role}"

    @property
    def env_key(self) -> str:
        return f"TEST_{self.role.upper()}_PASS"


#: Step 17.1's list, in its order, with the Mentor Team user last.
TEST_USERS: tuple[TestUser, ...] = (
    TestUser("clientadmin", "Client Administration Team", "Test", "Client Admin"),
    TestUser("mentoradmin", "Mentor Administration Team", "Test", "Mentor Admin"),
    TestUser("partner", "Partner Management Team", "Test", "Partner Manager"),
    TestUser("funder", "Sponsor Management Team", "Test", "Funder Manager"),
    TestUser("marketing", "Marketing Admin Team", "Test", "Marketing"),
    TestUser("analytics", "Analytics Admin Team", "Test", "Analytics"),
    TestUser("mentor", "Mentor Team", "Test", "Mentor"),
)
MENTOR_ROLE = "mentor"


def mentor_profile_name(slug: str) -> str:
    return f"Test Mentor {slug}"


# --- where the passwords go ---------------------------------------------------

class PasswordStore:
    """The chapter's credential file, or at the Association the tester's.
    Holds names only until :meth:`get` or :meth:`put`; never prints a value."""

    def __init__(self, chapter: common.Chapter, env_file: Path) -> None:
        self.tester = chapter.slug == ASSOCIATION_SLUG
        self.env_file = env_file

    def where(self) -> str:
        if self.tester:
            from scripts.tester import credentials
            return f"the test credential file {credentials.credential_path()}"
        return f"the credential file {self.env_file}"

    def key(self, user: TestUser, slug: str) -> str:
        return user.user_name(slug) if self.tester else user.env_key

    def held(self) -> set[str]:
        if self.tester:
            from scripts.tester import credentials
            try:
                return set(credentials.signins())
            except credentials.CredentialError:
                if credentials.credential_path().exists():
                    raise
                return set()
        return common.credential_keys(self.env_file)

    def get(self, key: str) -> Secret:
        if self.tester:
            from scripts.tester import credentials
            return credentials.password_for(key)
        value = common.read_credential_file(self.env_file).get(key, "")
        if not value:
            raise Refused(f"{self.env_file} holds {key} with no value.")
        return Secret(value)

    def put(self, key: str, password: Secret) -> None:
        if self.tester:
            from scripts.tester import credentials
            if key in self.held():
                raise Refused(f"{self.where()} already holds {key}. Nothing was written.")
            credentials.store({key: password})
        else:
            common.append_secrets(self.env_file, {key: password})


# --- reading the CRM -----------------------------------------------------------

async def team_ids(client: Any) -> dict[str, str]:
    page = await client.list("Team", select="id,name", max_size=200)
    return {row["name"]: row["id"] for row in page.get("list", []) if row.get("name")}


def _user_differences(user: dict[str, Any], team_id: str, team: str,
                      active: bool) -> list[str]:
    found: list[str] = []
    if user.get("type") != "regular":
        found.append(f"type is {user.get('type')!r}, wanted 'regular'")
    teams = list(user.get("teamsIds") or [])
    if teams != [team_id]:
        names = user.get("teamsNames") or {}
        shown = ", ".join(names.get(t, t) for t in teams) or "none"
        found.append(f"teams are {shown}, wanted only {team}")
    if bool(user.get("isActive")) != active:
        found.append("inactive" if active else "active")
    return found


async def find_mentor_profile(client: Any, slug: str) -> dict[str, Any] | None:
    page = await client.list(
        "CMentorProfile",
        where=[{"type": "equals", "attribute": "name", "value": mentor_profile_name(slug)}],
        select="id,name,assignedUserId,mentorStatus,acceptingNewClients,mentorType,"
               "contactRecordId", max_size=5)
    rows = page.get("list", [])
    if len(rows) > 1:
        raise Refused(f"The CRM holds {len(rows)} mentor profiles named "
                      f"{mentor_profile_name(slug)!r}; expected at most one. Nothing was changed.")
    return rows[0] if rows else None


async def find_mentor_contact(client: Any, user: TestUser, slug: str) -> str | None:
    page = await client.list(
        "Contact",
        where=[{"type": "equals", "attribute": "firstName", "value": user.first},
               {"type": "equals", "attribute": "lastName", "value": f"{user.last} {slug}"}],
        select="id", max_size=5)
    rows = page.get("list", [])
    return rows[0]["id"] if len(rows) == 1 else None


# --- making ---------------------------------------------------------------------

async def _make_user(client: Any, plan: Plan, store: PasswordStore, slug: str,
                     user: TestUser, team_id: str, held: set[str]) -> str | None:
    name = user.user_name(slug)
    key = store.key(user, slug)
    reuse = key in held
    detail = (f"Regular, active, team {user.team}; password "
              f"{'already held' if reuse else 'minted'} in {store.where()} under {key}")
    plan.change("create", f"User {name}", detail)
    if not plan.apply:
        return None
    if reuse:
        password = store.get(key)
    else:
        password = common.generate_password()
    plan.guard(password)
    if not reuse:
        store.put(key, password)
    body = {"userName": name, "firstName": user.first, "lastName": f"{user.last} {slug}",
            "type": "regular", "isActive": True,
            "password": password.reveal(), "passwordConfirm": password.reveal(),
            "teamsIds": [team_id], "defaultTeamId": team_id}
    from core.espo import EspoError
    try:
        made = await client.create("User", body)
    except EspoError as exc:
        plan.failed(f"User {name}", common.hide(str(exc), password)
                    + f" (the password stays in {store.where()} and is used on the next run)")
        return None
    return made.get("id")


async def _make_mentor_records(client: Any, plan: Plan, slug: str, user: TestUser,
                               user_id: str | None) -> None:
    profile_name = mentor_profile_name(slug)
    profile = await find_mentor_profile(client, slug)
    if profile is not None:
        found = []
        if user_id and profile.get("assignedUserId") != user_id:
            found.append("assigned to another user")
        if profile.get("mentorStatus") != "Active":
            found.append(f"status is {profile.get('mentorStatus')!r}, wanted 'Active'")
        if profile.get("acceptingNewClients") is not True:
            found.append("not accepting new clients")
        if profile.get("mentorType") not in (None, "", "Mentor"):
            found.append(f"type is {profile.get('mentorType')!r}, wanted 'Mentor'")
        if found:
            plan.differs(f"CMentorProfile {profile_name}", "; ".join(found))
        else:
            plan.present(f"CMentorProfile {profile_name}")
        return
    contact_id = await find_mentor_contact(client, user, slug) if user_id or not plan.apply else None
    if contact_id:
        plan.present(f"Contact {user.first} {user.last} {slug}", "present; reused")
    else:
        plan.change("create", f"Contact {user.first} {user.last} {slug}",
                    "typed Mentor, assigned to the test mentor")
    plan.change("create", f"CMentorProfile {profile_name}",
                "Active, accepting new clients, typed Mentor, no chapter email address, "
                "assigned to the test mentor")
    if not plan.apply or not user_id:
        return
    from core.espo import EspoError
    try:
        if not contact_id:
            contact = await client.create("Contact", {
                "firstName": user.first, "lastName": f"{user.last} {slug}",
                "cContactType": ["Mentor"], "assignedUsersIds": [user_id]})
            contact_id = contact["id"]
        await client.create("CMentorProfile", {
            "name": profile_name, "contactRecordId": contact_id,
            "mentorStatus": "Active", "acceptingNewClients": True, "mentorType": "Mentor",
            "assignedUserId": user_id, "assignedUsersIds": [user_id],
            "termsAccepted": True, "ethicsAgreementAccepted": True,
            "mentorCodeAccepted": True})
    except EspoError as exc:
        plan.failed(f"CMentorProfile {profile_name}", str(exc))


async def make(client: Any, plan: Plan, store: PasswordStore, slug: str) -> None:
    teams = await team_ids(client)
    held = store.held()
    for user in TEST_USERS:
        name = user.user_name(slug)
        team_id = teams.get(user.team)
        if not team_id:
            plan.failed(f"User {name}", f"the CRM has no team named {user.team!r}")
            continue
        existing = await common.find_user(client, name)
        if existing is None:
            user_id = await _make_user(client, plan, store, slug, user, team_id, held)
        else:
            user_id = existing["id"]
            found = _user_differences(existing, team_id, user.team, active=True)
            if found and found[-1] == "inactive":
                found[-1] = "inactive (run with --reactivate)"
            if store.key(user, slug) not in held:
                found.append(f"no password for it in {store.where()}")
            if found:
                plan.differs(f"User {name}", "; ".join(found))
            else:
                plan.present(f"User {name}")
        if user.role == MENTOR_ROLE and (user_id or not plan.apply):
            await _make_mentor_records(client, plan, slug, user, user_id)


async def set_active(client: Any, plan: Plan, slug: str, active: bool) -> None:
    """``--deactivate`` (active False) or ``--reactivate`` (active True)."""
    from core.espo import EspoError
    state = "active" if active else "inactive"
    for user in TEST_USERS:
        name = user.user_name(slug)
        existing = await common.find_user(client, name)
        if existing is None:
            plan.differs(f"User {name}", "not on the CRM; run without --deactivate "
                                         "or --reactivate to make it")
            continue
        if bool(existing.get("isActive")) == active:
            plan.present(f"User {name}", state)
            continue
        plan.change("set", f"User {name}", state)
        if plan.apply:
            try:
                await client.update("User", existing["id"], {"isActive": active})
            except EspoError as exc:
                plan.failed(f"User {name}", str(exc))
    profile = await find_mentor_profile(client, slug)
    wanted = "Active" if active else "Inactive"
    target = f"CMentorProfile {mentor_profile_name(slug)}"
    if profile is None:
        plan.differs(target, "not on the CRM")
    elif profile.get("mentorStatus") == wanted:
        plan.present(target, f"status {wanted}")
    else:
        plan.change("set", target, f"status {wanted}")
        if plan.apply:
            try:
                await client.update("CMentorProfile", profile["id"], {"mentorStatus": wanted})
            except EspoError as exc:
                plan.failed(target, str(exc))


# --- the command line -------------------------------------------------------------

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    common.add_common_arguments(parser)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--deactivate", action="store_true",
                      help="set the seven inactive and the test mentor's profile Inactive "
                           "(step 17.9)")
    mode.add_argument("--reactivate", action="store_true",
                      help="set the seven active and the test mentor's profile Active")
    return parser.parse_args(argv)


async def run(args: argparse.Namespace, *, sign_in: common.SignIn = common.sign_in_admin,
              out=None) -> int:
    chapter = common.load_chapter(args.values)
    env_file = common.credential_file_for(args, chapter)
    client, _admin = await common.connect_admin(chapter, env_file, sign_in=sign_in)
    plan = Plan(apply=args.apply, out=out)
    mode = ("--deactivate" if args.deactivate else "--reactivate" if args.reactivate
            else "make missing")
    plan.say(f"{chapter.name} ({chapter.crm_base}): test users, {mode}, "
             f"{'APPLY' if args.apply else 'dry run'}")
    if args.deactivate or args.reactivate:
        await set_active(client, plan, chapter.slug, active=bool(args.reactivate))
    else:
        await make(client, plan, PasswordStore(chapter, env_file), chapter.slug)
    return plan.finish()


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    return common.run_script(lambda: run(args))


if __name__ == "__main__":
    sys.exit(main())
