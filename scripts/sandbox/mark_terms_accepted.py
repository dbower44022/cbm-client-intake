"""Record that the training people accepted the terms, and leave one sign-in without it.

Topic 177 (``prds/177-terms-at-first-sign-in-plan.md``, rulings TS1 to TS7).
With ``TERMS_AT_SIGN_IN`` on, a person whose acceptance is not recorded meets
the terms page at sign-in, in front of every application. The Association's
training system is restored from its clean copy every night, so the
acceptances must be IN that copy; otherwise every exercise starts with the
page. This script puts them there, before a capture. The application has no
exception for training sign-ins.

**What it writes, and for whom**

* Each training sign-in (``@bma.test``): the sign-in's own date,
  ``User.cTermsAcceptedOn``. Tester Admin, an invented administrator, is one.
* Each invented member the seeders make, with or without a sign-in: the
  Contact's date, the Contact's three consents, and the profile's three ticks.
  This is what accepting on the page writes (the plan's D7).
* Tess Tester, by her exact sign-in name and no other on her domain. Her
  mailbox is real, but she is the testers' invented member, so no real person
  is spoken for, and a tester's email check must not start with the page.

**Whom it never touches**

* Every other sign-in. A real person accepts for themselves (D8). Each is
  named, with what the CRM holds for it, so the list shows who must still sign
  in and accept before the capture.
* A training profile that is also assigned to a real person's sign-in, or
  whose Contact is on a real address: an acceptance written there could count
  as that person's.
* The members whose missing acceptance is the lesson (:data:`HELD_OUT`):
  Mentor Administration's exercises read "terms not confirmed" or "ethics
  agreement not confirmed" on them. None has a sign-in, so none meets the page.

**The one left without an acceptance** is :data:`UNACCEPTED`. Its two dates and
three consents are emptied if they hold anything, so its state never depends on
what a tester did before. Its profile's ticks stay: the page does not read them
(D2), and Mentor Administration's figures do not move.

**The date** is the same for everyone: the latest date a training person holds
already, else yesterday (UTC). So a later run, after the nightly restore has
moved every date by whole weeks, finds nothing to do, and a person added later
gets the date the others have. Yesterday, because a date must never be ahead of
any clock that reads it.

Needs the CRM administrator's sign-in, because only an administrator may write
a User. Refuses crm-test and every CRM that is not a training system, and
stops when the CRM has no ``cTermsAcceptedOn``
(``crm-plans/terms-accepted.json`` makes it)::

    PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env \\
      scripts/sandbox/mark_terms_accepted.py --env-file ~/.config/cbm-bma/bma.env
    ... --apply

A dry run unless ``--apply``. Exit codes: 0 done, or a dry run with no fault;
1 a line begins with ``!``; 2 refused, nothing written.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import targets  # noqa: E402  (puts the repository and scripts/ on the path)

from core.espo import EspoError  # noqa: E402
from espo_admin import connect, credentials  # noqa: E402
from seed_course_records import MENTORS as COURSE_MENTORS  # noqa: E402
from seed_training_data import (  # noqa: E402
    INCOMPLETE_BY_DESIGN, MENTORS_WITH_LOGINS, SUPPORTING_MENTORS,
)
from training_logins import LOGINS  # noqa: E402

TERMS_DATE = "cTermsAcceptedOn"
CONSENTS = ("cTermsOfUseAccepted", "cPrivacyPolicyAccepted", "cCodeOfConductAccepted")
TICKS = ("termsAccepted", "mentorCodeAccepted", "ethicsAgreementAccepted")

#: The sign-in that meets the terms page every day (ruling TS7): the user name
#: before the @, as ``training_logins.py`` lists it. Chosen because no course,
#: demonstration or tester check signs in as Tom Gold.
UNACCEPTED = "tom.gold"

#: The testers' member (``coordination/tester.md``), matched by this exact name.
TEST_MEMBER = "tess.tester@mentorsassociation.org"
#: The testers' administrator: the one Admin account on the training domain
#: that is nobody's own. Any other is left alone.
TESTER_ADMIN = "tester.admin"

#: Members an exercise opens to show a missing acceptance: the general roster's
#: three, and any course mentor written with one of the ticks off (Nora Quinn).
HELD_OUT = INCOMPLETE_BY_DESIGN | {
    m.name for m in COURSE_MENTORS if any(m.profile.get(t) is False for t in TICKS)}

#: Every member the seeders make, for a profile that has no chapter address.
SEEDED = ({name for name, *_ in MENTORS_WITH_LOGINS} | {name for name, _ in SUPPORTING_MENTORS}
          | {m.name for m in COURSE_MENTORS})

#: EspoCRM's ``recordListMaxSizeLimit``: a larger page is refused, not cut.
PAGE = 200


@dataclass
class Change:
    entity: str
    record_id: str
    who: str
    payload: dict[str, Any]


@dataclass
class Plan:
    """What one reading of the CRM calls for."""

    on: str = ""                    # the date everyone carries
    on_why: str = ""
    marks: list[Change] = field(default_factory=list)
    clears: list[Change] = field(default_factory=list)
    training: int = 0               # sign-ins that count as accepted
    members: int = 0
    held_out: list[str] = field(default_factory=list)
    others: list[str] = field(default_factory=list)      # sign-ins never touched
    other_members: list[str] = field(default_factory=list)
    faults: list[str] = field(default_factory=list)

    @property
    def changes(self) -> list[Change]:
        return self.marks + self.clears


async def every(client: Any, entity: str, select: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    while True:
        page = (await client.list(entity, select=select, max_size=PAGE,
                                  offset=len(rows))).get("list", []) or []
        rows += page
        if len(page) < PAGE:
            return rows


async def missing_fields(client: Any) -> list[str]:
    """Why this CRM cannot hold an acceptance; empty when it can."""
    out = []
    for entity, names in (("User", (TERMS_DATE,)), ("Contact", (TERMS_DATE, *CONSENTS)),
                          ("CMentorProfile", TICKS)):
        defs = await client.metadata(f"entityDefs.{entity}.fields") or {}
        for name in names:
            spec = defs.get(name)
            if not isinstance(spec, dict):
                out.append(f"{entity} has no field {name}")
            elif name == TERMS_DATE and spec.get("type") != "date":
                out.append(f"{entity}.{name} is of type {spec.get('type')}, not date")
            elif spec.get("readOnly"):
                out.append(f"{entity}.{name} is Read-only, so the CRM would drop every write to it")
    return out


def day(value: Any) -> Optional[str]:
    return str(value)[:10] if value else None


def holders(profile: dict[str, Any]) -> set[str]:
    """The sign-ins a profile belongs to, over both fields, as
    ``sessions.service.resolve_manager_profiles`` matches them."""
    return {u for u in (profile.get("assignedUserId"), *(profile.get("assignedUsersIds") or []))
            if u}


def standing(user: dict[str, Any], contacts: list[dict[str, Any]]) -> str:
    """What the page would make of a sign-in this script does not touch (D2,
    with "Terms last changed on" empty)."""
    if user.get("type") in ("api", "system"):
        return "never signs in to the applications"
    dates = [d for d in (day(user.get(TERMS_DATE)), *(day(c.get(TERMS_DATE)) for c in contacts)) if d]
    if dates:
        return f"accepted {max(dates)}"
    if any(all(c.get(f) for f in CONSENTS) for c in contacts):
        return "accepted: the three consents are ticked, with no date"
    return "NOT ACCEPTED: meets the terms page at the next sign-in"


async def read_plan(client: Any, target: targets.Target, leave_out: str, today: date) -> Plan:
    """Read the CRM and work out every write. Writes nothing."""
    plan = Plan()
    domain = "@" + target.email_domain
    tester_admin = f"{TESTER_ADMIN}{domain}"

    users = await every(client, "User", f"id,name,userName,type,isActive,{TERMS_DATE}")
    login = {u["id"]: (u.get("userName") or "").lower() for u in users}
    chosen = next((u for u in users if login[u["id"]] == leave_out), None)
    if chosen is None:
        plan.faults.append(f"{leave_out}, the sign-in to leave without an acceptance, does not "
                           "exist here")

    def is_training(user: dict[str, Any]) -> bool:
        name = login[user["id"]]
        if name in (TEST_MEMBER, tester_admin):
            return True
        return name.endswith(domain) and user.get("type") == "regular"

    training = [u for u in users if u is not chosen and is_training(u)]
    others = [u for u in users if u is not chosen and not is_training(u)]
    other_ids = {u["id"] for u in others}
    tess = next((u["id"] for u in training if login[u["id"]] == TEST_MEMBER), None)
    if tess is None:
        plan.faults.append(f"{TEST_MEMBER}, the testers' member, does not exist here")

    # Each profile is the chosen one's, held out, a training member's, or not ours.
    profiles = await every(
        client, "CMentorProfile",
        "id,name,cbmEmail,contactRecordId,assignedUserId,assignedUsersIds," + ",".join(TICKS))
    contacts: dict[str, dict[str, Any]] = {}

    async def contact_of(profile: dict[str, Any]) -> Optional[dict[str, Any]]:
        contact_id = profile.get("contactRecordId")
        if not contact_id:
            return None
        if contact_id not in contacts:
            contacts[contact_id] = await client.get(
                "Contact", contact_id,
                select=f"id,name,emailAddress,{TERMS_DATE},{','.join(CONSENTS)}")
        return contacts[contact_id]

    members: list[tuple[dict[str, Any], Optional[dict[str, Any]]]] = []
    chosen_profiles = []
    for p in sorted(profiles, key=lambda r: r.get("name") or ""):
        name, held_by = p.get("name") or "(no name)", holders(p)
        address = (p.get("cbmEmail") or "").strip().lower()
        if chosen is not None and chosen["id"] in held_by:
            chosen_profiles.append(p)
            continue
        is_tess = tess is not None and tess in held_by
        if not (is_tess or address.endswith(domain) or (not address and name in SEEDED)):
            plan.other_members.append(name)
            continue
        if name in HELD_OUT:
            plan.held_out.append(name)
            continue
        real = sorted(login[u] for u in held_by & other_ids)
        if real:
            plan.faults.append(f"{name}: the profile is also assigned to {', '.join(real)}, a sign-in "
                               "that accepts for itself — left alone")
            continue
        contact = await contact_of(p)
        email = ((contact or {}).get("emailAddress") or "").strip().lower()
        if email and not email.endswith(domain) and not is_tess:
            plan.faults.append(f"{name}: the Contact's address is not on {domain} — left alone")
            continue
        members.append((p, contact))

    # One date for everyone.
    held = [d for d in (*(day(u.get(TERMS_DATE)) for u in training),
                        *(day((c or {}).get(TERMS_DATE)) for _p, c in members))
            if d and d <= today.isoformat()]
    plan.on = max(held) if held else (today - timedelta(days=1)).isoformat()
    plan.on_why = ("the date the training people hold already" if held
                   else "yesterday, UTC; no training person holds a date yet")

    for u in sorted(training, key=lambda r: login[r["id"]]):
        plan.training += 1
        if day(u.get(TERMS_DATE)) != plan.on:
            plan.marks.append(Change("User", u["id"], login[u["id"]], {TERMS_DATE: plan.on}))
    for p, contact in members:
        plan.members += 1
        if contact is not None:
            payload: dict[str, Any] = {f: True for f in CONSENTS if not contact.get(f)}
            if day(contact.get(TERMS_DATE)) != plan.on:
                payload[TERMS_DATE] = plan.on
            if payload:
                plan.marks.append(Change("Contact", contact["id"], p["name"], payload))
        ticks = {f: True for f in TICKS if not p.get(f)}
        if ticks:
            plan.marks.append(Change("CMentorProfile", p["id"], p["name"], ticks))

    if chosen is not None:
        if chosen.get(TERMS_DATE):
            plan.clears.append(Change("User", chosen["id"], leave_out, {TERMS_DATE: None}))
        contact = await contact_of(chosen_profiles[0]) if len(chosen_profiles) == 1 else None
        if contact is None:
            plan.faults.append(f"{leave_out} has {len(chosen_profiles)} member profiles, or one without a "
                               "Contact; the example needs exactly one of each")
        else:
            payload = {f: False for f in CONSENTS if contact.get(f)}
            if contact.get(TERMS_DATE):
                payload[TERMS_DATE] = None
            if payload:
                plan.clears.append(Change("Contact", contact["id"], leave_out, payload))

    for u in sorted(others, key=lambda r: login[r["id"]]):
        own = [c for c in [await contact_of(p) for p in profiles if u["id"] in holders(p)] if c]
        plan.others.append(f"{login[u['id']]} ({u.get('type')}{'' if u.get('isActive') else ', inactive'}): "
                           f"{standing(u, own)}")
    return plan


def show(plan: Plan, leave_out: str, apply: bool) -> None:
    print(f"Date of acceptance: {plan.on} ({plan.on_why})\n")
    print(f"Training people: {plan.training} sign-in(s), {plan.members} member(s)")
    for c in plan.marks:
        print(f"  {'mark' if apply else 'would mark'} {c.who} — {c.entity}: {', '.join(c.payload)}")
    print(f"\nLeft without an acceptance, on purpose: {leave_out}")
    for c in plan.clears:
        print(f"  {'empty' if apply else 'would empty'} {c.who} — {c.entity}: {', '.join(c.payload)}")
    print("\nLeft as they are, because an exercise shows what they lack: "
          f"{', '.join(plan.held_out) or 'nobody'}")
    print("\nNot touched: each of these accepts for itself, by signing in")
    for line in plan.others or ["none"]:
        print(f"  {line}")
    if plan.other_members:
        print(f"Not touched: members who are not training people: {', '.join(plan.other_members)}")
    print()
    for line in plan.faults:
        print(f"  ! {line}")


async def run(client: Any, target: targets.Target, *, leave_out: str, apply: bool,
              today: date) -> int:
    lacking = await missing_fields(client)
    if lacking:
        for line in lacking:
            print(f"  ! {line}")
        print("\nSTOPPED: this CRM cannot hold an acceptance. Apply crm-plans/terms-accepted.json "
              "first. Nothing was written.")
        return 2

    plan = await read_plan(client, target, leave_out, today)
    show(plan, leave_out, apply)
    if not apply:
        print(f"{len(plan.changes)} change(s).\n\nRe-run with --apply.")
        return 1 if plan.faults else 0
    if plan.faults:
        print("\nSTOPPED before the first write: put the lines above right first.")
        return 1

    for c in plan.changes:
        await client.update(c.entity, c.record_id, c.payload)
    print(f"{len(plan.changes)} change(s).")
    # A write the CRM drops still answers 200, so read everything again.
    left = (await read_plan(client, target, leave_out, today)).changes
    for c in left:
        print(f"  ! not stored: {c.who} — {c.entity}: {', '.join(c.payload)}")
    if not left:
        print("Read back: nothing left to do.")
    return 1 if left else 0


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="actually write")
    parser.add_argument("--leave-out", default=UNACCEPTED, metavar="NAME",
                        help="the training sign-in left without an acceptance, its name before "
                             f"the @ (default: {UNACCEPTED})")
    targets.add_env_file_argument(parser)
    args = parser.parse_args()

    env = targets.load_env_file(args.env_file)
    base = credentials(env)[0]
    target = targets.resolve(base)
    if target is None or target is targets.TARGETS[0]:
        print(targets.refusal(base) if target is None else
              "REFUSING: crm-test. The training people are on the Business Mentors Association's system.")
        return 2
    local = args.leave_out.strip().lower().removesuffix("@" + target.login_domain)
    allowed = {target.login(name) for name, *_ in LOGINS}
    leave_out = target.login(local)
    if leave_out not in allowed:
        print(f"REFUSING: {args.leave_out!r} is not one of the training sign-ins of training_logins.py.")
        return 2

    client, me = await connect(env)
    if me.get("type") != "admin":
        print("Writing a sign-in's date needs an Admin-type account.")
        return 2
    print(f"\nThe training people's acceptance of the terms on {target.label}: {base}")
    print("APPLY\n" if args.apply else "DRY RUN — nothing will be written\n")
    try:
        return await run(client, target, leave_out=leave_out, apply=args.apply,
                         today=datetime.now(timezone.utc).date())
    except EspoError as exc:
        print(f"\nSTOPPED: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
