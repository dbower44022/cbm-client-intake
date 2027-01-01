"""The training sign-ins a training system needs, created by an administrator.

``seed_training_data.py`` attaches mentor profiles to sign-ins that already
exist; EspoCRM lets only an administrator create one (deployment guide step
14.2). crm-test's were made by hand. This creates the same twelve on another
training system (Association ruling 77), and five more there for the courses'
prepared mentors (topic 152), each a Regular user on the teams the
training guide's walkthroughs need, with its user name and email on the
target's mailbox-less sandbox domain (``targets.py``).

Two halves, so a password never passes through anyone but the person who
keeps it:

* ``--apply`` creates each missing sign-in **with no password** — it cannot
  be signed in to yet. For a listed sign-in that already exists it adds any
  listed team the sign-in lacks (topic 142, repair R6), and nothing else: it
  never removes a team, never changes the password, the name or the roles,
  and never reads for change a sign-in that is not in its own list. The dry
  run names each addition, one per line.
* ``--set-passwords`` asks for each sign-in's password at the keyboard
  (nothing echoed, nothing written down) and sets it. Run it yourself, in your
  own terminal, and keep the passwords in the password vault.

Needs the CRM administrator's sign-in (``ESPO_ADMIN_*``) from ``--env-file``::

    uv run python scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env
    uv run python scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env --apply
    uv run python scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env --set-passwords
    ... --set-passwords --only tom.gold      # asks for that one sign-in's password

Refuses crm-test (its sign-ins exist and use their own domain) and every CRM
that is not a training system.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import targets  # noqa: E402  (puts the repository and scripts/ on the path)

from espo_admin import connect, credentials  # noqa: E402

MENTOR = "Mentor Team"

#: (user name before the @, first name, last name, teams — the first is the default)
LOGINS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("joe.mentor", "Joe", "Mentor", (MENTOR,)),
    ("matt.mentor", "Matt", "Mentor", (MENTOR,)),
    ("tony.tiger", "Tony", "Tiger", (MENTOR,)),
    ("wally.walrus", "Wally", "Walrus", (MENTOR,)),
    ("tom.gold", "Tom", "Gold", (MENTOR,)),
    ("jim.beem", "Jim", "Beem", (MENTOR,)),
    ("tt", "Tommy", "Tranell", (MENTOR,)),
    ("kitty.cat", "Kitty", "Cat", ("Client Administration Team", MENTOR)),
    ("partner.manager", "Partner", "Manager", ("Partner Management Team", MENTOR)),
    ("sally.sponsor", "Sally", "Sponsor", ("Sponsor Management Team",)),
    # crm-test's Mentor Admin is an Admin-type user; guide step 14.2 says never.
    ("mentoradmin", "Mentor", "Admin", ("Mentor Administration Team", MENTOR)),
    # Analytics Admin Team: training/CLAUDE.md names him its Association member.
    ("mark.marketing", "Mark", "Marketing", ("Marketing Admin Team", "Analytics Admin Team")),
    # The prepared mentors of the Mentor Administration course (topic 152,
    # ``seed_course_records.py``). Zoe Grant has resigned and her sign-in is
    # active on purpose: Mentor Administration never closes one, and the course
    # shows her under User Administration's "Active accounts of members who
    # have left". Nobody signs in as these five, so none needs a password.
    ("tara.bell", "Tara", "Bell", (MENTOR,)),
    ("victor.lane", "Victor", "Lane", (MENTOR,)),
    ("wendy.cho", "Wendy", "Cho", (MENTOR,)),
    ("yusuf.adams", "Yusuf", "Adams", (MENTOR,)),
    ("zoe.grant", "Zoe", "Grant", (MENTOR,)),
)


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="create the missing sign-ins")
    parser.add_argument("--set-passwords", action="store_true",
                        help="ask for and set each sign-in's password")
    parser.add_argument("--only", metavar="NAME", default=None,
                        help="this one listed sign-in, its name before the @")
    targets.add_env_file_argument(parser)
    args = parser.parse_args()

    logins = [row for row in LOGINS if args.only in (None, row[0])]
    if not logins:
        print(f"REFUSING: {args.only!r} is not one of this script's sign-ins.")
        return 2

    env = targets.load_env_file(args.env_file)
    base = credentials(env)[0]
    target = targets.resolve(base)
    if target is None or target is targets.TARGETS[0]:
        print(targets.refusal(base) if target is None else
              "REFUSING: crm-test's training sign-ins already exist; this is for another training system.")
        return 2
    client, me = await connect(env)
    if me.get("type") != "admin":
        print("Creating a sign-in needs an Admin-type account.")
        return 2

    teams = {t["name"]: t["id"] for t in
             (await client.list("Team", select="id,name", max_size=200)).get("list", [])}
    users = {(u.get("userName") or "").lower(): u for u in
             (await client.list("User", select="id,userName,type,teamsIds,isActive",
                                max_size=200)).get("list", [])}
    print(f"{target.label}: {base}\n")

    missing_team = sorted({t for *_, ts in LOGINS for t in ts} - set(teams))
    if missing_team:
        print(f"! teams missing on this CRM: {', '.join(missing_team)} — nothing done")
        return 1

    changes = 0
    unread = 0
    for local, first, last, team_names in logins:
        user_name = target.login(local)
        existing = users.get(user_name)
        team_ids = [teams[t] for t in team_names]
        if args.set_passwords:
            if not existing:
                print(f"  {user_name}: does not exist yet — run --apply first")
                continue
            while True:
                pw = getpass.getpass(f"  password for {user_name} (blank skips): ")
                if not pw:
                    break
                if pw == getpass.getpass("  again: "):
                    await client.update("User", existing["id"],
                                        {"password": pw, "passwordConfirm": pw})
                    print("    set")
                    break
                print("    the two did not match — try again")
            continue
        if existing:
            print(f"  {user_name}: exists ({existing.get('type')})")
            topped = await top_up_teams(client, existing, user_name, team_names, teams,
                                        apply=args.apply)
            if topped is None:
                unread += 1
            else:
                changes += topped
            continue
        changes += 1
        print(f"  {'create' if args.apply else 'would create'} {user_name} — "
              f"{first} {last}, Regular, teams {', '.join(team_names)}")
        if args.apply:
            await client.create("User", {
                "userName": user_name, "type": "regular", "isActive": True,
                "firstName": first, "lastName": last, "emailAddress": user_name,
                "teamsIds": team_ids, "defaultTeamId": team_ids[0],
            })
    if args.set_passwords:
        return 0
    if unread:
        print(f"\n! {unread} sign-in(s) whose teams could not be read were left alone.")
    if not changes and not unread:
        print("\nNothing left: every listed sign-in exists and holds every listed team.")
    if not args.apply:
        print("\nDry run. Re-run with --apply to create the sign-ins and add the teams.")
    return 1 if unread else 0


async def top_up_teams(client, existing: dict, user_name: str, team_names, teams: dict,
                       *, apply: bool) -> int | None:
    """Add to an existing training sign-in every listed team it lacks.

    Only ``teamsIds`` is written, and it is the sign-in's current teams with
    the missing ones appended, so no team is ever removed and nothing else
    about the sign-in (password, name, roles, default team) is touched. The
    current teams are read from the sign-in's own record, never from the
    list, because a list may leave a link-multiple field out; a sign-in whose
    teams cannot be read is left alone (None), since writing a guessed list
    could remove a team. Returns the number of teams added (or that a dry run
    would add)."""
    record = await client.get("User", existing["id"], select="id,teamsIds")
    current = (record or {}).get("teamsIds")
    if not isinstance(current, list):
        print(f"  ! {user_name}: its teams could not be read — left alone")
        return None
    missing = [t for t in team_names if teams[t] not in current]
    for team in missing:
        print(f"  {'add' if apply else 'would add'} {user_name} to {team}")
    if missing and apply:
        await client.update("User", existing["id"],
                            {"teamsIds": list(current) + [teams[t] for t in missing]})
    return len(missing)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
