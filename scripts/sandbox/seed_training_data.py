"""Seed a training system (crm-test or the Association's) with fictional training data.

Run once against an empty sandbox (see ``purge_crm_records.py``), then capture
the golden baseline the nightly reset restores.  Everything here is invented:
no real client, mentor or company appears, because the audience for this
instance is every training group CBM runs.

**Shape of the training set** (Doug, 2026-08-21: one mentor at a time,
demo-led, no session creation during training — so the requirement is
read-rich, not write-heavy):

* One **primary training mentor** — ``TRAINING_MENTOR`` — with a full book of
  clients spread across the engagement lifecycle, each with session history,
  so every screen a mentor is shown has something on it.
* A **supporting roster** so the directory, the Client Administration mentor
  dropdown and the analytics panels are not bare.
* **Unassigned engagements** so Client Administration has something to assign.
* **Two clients assigned within the last month** (``RECENT_ASSIGNMENTS``), so
  the Assigned-30-days column and the near end of the Last Assigned sort are
  not empty while every other assignment is months old.
* **One Scheduled session ahead for every client with sessions whose
  engagement has not ended** (``UPCOMING_DAYS``), moved ahead again on each run by
  ``refresh_upcoming_sessions``, so the Next session callout shows; and every
  engagement at the status ``CLIENTS`` names (``converge_engagement_statuses``).
* **Partners and funders** for those two management tools.

**Containment.**  Every seeded ``cbmEmail`` goes on ``--email-domain``
(default: the training system's own, from ``targets.py`` — ``sandbox.cbmentors.org``
on crm-test, ``bma.test`` on the Association's system (ruling 79)), a
domain with no Workspace mailboxes.
Outbound mail and calendar invites both impersonate that address by delegation,
so an accidental Save fails harmlessly instead of reaching a real person.  It
also makes the sandbox visually obvious on every screen that shows an address.
Do NOT change this to ``cbmentors.org``: the addresses would look real, and one
of them becoming real later would break containment silently.

**Logins are not created here.**  EspoCRM makes user creation admin-only, so
this attaches profiles to the fictional logins that already exist on the
training system (``joe.mentor@``, ``matt.mentor@`` ...).  ``--check`` lists what it found.

**Which system.**  crm-test, or with ``--env-file ~/.config/cbm-bma/bma.env``
the Business Mentors Association's (Association ruling 77). Any other CRM is
refused (``targets.py``).

Idempotent: every record is matched by name first, so a re-run tops up rather
than duplicating.  Read-only unless ``--apply``.

    uv run python scripts/sandbox/seed_training_data.py --check
    uv run python scripts/sandbox/seed_training_data.py
    uv run python scripts/sandbox/seed_training_data.py --apply
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from assignments import stamps  # noqa: E402
from core.espo import EspoClient, EspoError  # noqa: E402
from core.config import get_settings  # noqa: E402
from core.engagement_close import CLOSED_STATUSES  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import targets  # noqa: E402

CRM_FMT = "%Y-%m-%d %H:%M:%S"

#: The mentor a trainee is shown the system as. Its login must already exist.
TRAINING_MENTOR = "Joe Mentor"

#: Profiles wired to a real login, so someone can actually sign in as them.
#: (display name, the sign-in's user name before the @, mentorStatus). The part
#: after the @ is the training system's login domain (``targets.py``):
#: ``joe.mentor@cbmentors.org`` on crm-test, ``joe.mentor@bma.test``
#: on the Association's system.
MENTORS_WITH_LOGINS: tuple[tuple[str, str, str], ...] = (
    ("Joe Mentor", "joe.mentor", "Active"),
    ("Matt Mentor", "matt.mentor", "Active"),
    ("Tony Tiger", "tony.tiger", "Active"),
    ("Wally Walrus", "wally.walrus", "Active"),
    ("Kitty Cat", "kitty.cat", "Active"),
    ("Tom Gold", "tom.gold", "Active"),
    ("Jim Beem", "jim.beem", "Approved"),
    ("Tommy Tranell", "tt", "Active"),
    ("Partner Manager", "partner.manager", "Active"),
    ("Sally Sponsor", "sally.sponsor", "Active"),
)

#: Roster volume — no login needed. These fill the directory, the assignment
#: dropdown and the analytics breakdowns.
SUPPORTING_MENTORS: tuple[tuple[str, str], ...] = (
    ("Marta Delgado", "Active"), ("Ray Okonkwo", "Active"),
    ("Priya Raman", "Active"), ("Gordon Whitfield", "Active"),
    ("Nina Barsotti", "Active"), ("Curtis Boyle", "Active"),
    ("Helena Vance", "Active"), ("Dmitri Sokolov", "Active"),
    ("Angela Fournier", "Active"), ("Marcus Ellery", "Approved"),
    ("Beatrice Nolan", "Approved"), ("Yusuf Karim", "Provisional"),
    ("Claudia Reinhart", "Candidate"), ("Owen Pryce", "Candidate"),
    ("Simone Achebe", "Paused"), ("Walter Kemp", "Inactive"),
)

#: (company, contact first, last, industry blurb, engagement status, sessions)
#: ``sessions`` is how many past sessions to write; the lifecycle spread is
#: deliberate so every grid filter and every status badge has an example.
CLIENTS: tuple[tuple[str, str, str, str, str, int], ...] = (
    # --- the training mentor's book -------------------------------------
    ("Brightline Bakehouse", "Dana", "Whitcomb", "Retail bakery, 6 staff", "Active", 7),
    ("Copperkettle Brewing", "Marcus", "Elwell", "Craft brewery and taproom", "Active", 5),
    ("Fernwood Landscaping", "Rosa", "Ibarra", "Commercial grounds maintenance", "Active", 4),
    # Active, not Assigned: it has a Completed session, and the application
    # moves an engagement to Active on its first one (12-09-26).
    ("Halstead Print Works", "Ted", "Grunwald", "Short-run commercial printing", "Active", 1),
    ("Marlow Pet Supply", "Alice", "Fenner", "Independent pet retailer", "Completed", 11),
    ("Nightjar Studios", "Devon", "Marsh", "Freelance design collective", "On-Hold", 3),
    # --- other mentors' books -------------------------------------------
    ("Ashgrove Cabinetry", "Peter", "Nyquist", "Custom millwork", "Active", 6),
    ("Riverbend Cycles", "Yolanda", "Trask", "Bicycle sales and repair", "Active", 5),
    ("Salt & Sable Catering", "Imani", "Boateng", "Event catering", "Active", 4),
    ("Tidewater Bookkeeping", "Frank", "Delacroix", "Small-business bookkeeping", "Active", 8),
    ("Verdigris Ceramics", "Nora", "Ashworth", "Studio pottery and classes", "Completed", 9),
    ("Whitmore Automotive", "Sam", "Kowalczyk", "Independent repair shop", "Dormant", 2),
    # --- assigned within the last month (see RECENT_ASSIGNMENTS) ---------
    ("Larkspur Provisions", "Nadia", "Whitlock", "Neighbourhood grocer and deli",
     "Pending Acceptance", 0),
    ("Bellweather Signage", "Gideon", "Castellano", "Storefront and vehicle signage",
     "Assigned", 0),
    # --- waiting for Client Administration to assign ---------------------
    ("Ember Lane Florists", "Grace", "Odom", "Retail florist", "Submitted", 0),
    ("Kestrel Fabrication", "Luis", "Berganza", "Small-batch metal fabrication", "Submitted", 0),
    ("Pinehurst Tutoring", "Adaeze", "Nwosu", "In-home academic tutoring", "Submitted", 0),
    ("Quarry Street Coffee", "Miles", "Hartigan", "Coffee roaster and cafe", "Submitted", 0),
)

#: Clients belonging to the training mentor — the first six above.
TRAINING_BOOK = 6

#: Clients assigned to a NAMED mentor within the last month, rather than by the
#: spread formula in :func:`seed_clients`. Every other seeded assignment is
#: months old by design, which left Client Administration's **Assigned (30d)**
#: column reading 0 for the whole roster and the Last Assigned sort with no near
#: end to compare the far end against.
#:
#: They are new, thin records on purpose: a client assigned three weeks ago has
#: no session history, so this shape needs no invented past. Moving one of the
#: established books forward instead would have put months of sessions *before*
#: the date the mentor was given the client.
#:
#: ``company -> (mentor display name, days ago)``
RECENT_ASSIGNMENTS: dict[str, tuple[str, int]] = {
    "Larkspur Provisions": ("Tony Tiger", 9),
    "Bellweather Signage": ("Wally Walrus", 24),
}

#: Mentors built out to look like ordinary, fully-established members: the two
#: identities a mentor demo is actually given. Mentor Administration's
#: completeness badge (``mentoradmin.service.check_completeness``) reads
#: Complete only with a linked Contact, all three sign-off flags, and — because
#: these are Active — a cbmEmail plus the SAME login User on both the profile
#: and its Contact. The rest of the roster is left with a realistic spread of
#: gaps, because a Mentor Administration demo needs Incomplete rows to look at.
COMPLETE_MENTORS: dict[str, dict] = {
    "Joe Mentor": {
        "mentorType": "Mentor",
        "yearsOfExperience": 22,
        # Seven, not five: two of topic 152's course clients are his, so he
        # holds seven and still reads as full (prds/152, decision 1).
        "maximumClientCapacity": 7,
        "industrySector": "Manufacturing",
        "areaOfExpertise": ["Business Strategy & Planning", "Finance & Cash Flow Management"],
        "mentoringFocusAreas": ["Business Consulting & Coaching", "Construction"],
        "description": "Thirty years in operations before joining CBM. Enjoys "
                       "sailing, bad puns and the Cleveland Orchestra.",
    },
    "Matt Mentor": {
        "mentorType": "Mentor",
        "yearsOfExperience": 14,
        "maximumClientCapacity": 4,
        "industrySector": "Retail Trade",
        "areaOfExpertise": ["Digital Marketing & Social Media", "E-Commerce"],
        "mentoringFocusAreas": ["Advertising, Design, & Marketing", "Accounting & Tax Services"],
        "description": "Built and sold two retail businesses. Coaches youth "
                       "soccer and roasts his own coffee.",
    },
}

PARTNERS: tuple[tuple[str, str, str], ...] = (
    ("Cuyahoga Small Business Alliance", "Terrence", "Boyd"),
    ("Lakeshore Community Foundation", "Meredith", "Vance"),
    ("Ironwood Credit Union", "Alan", "Petrosian"),
    ("Northgate Chamber of Commerce", "Bev", "Ahmadi"),
    ("Steelyard Workforce Partners", "Carl", "Mbeki"),
    ("Harborview Legal Clinic", "Denise", "Ferraro"),
    ("Maple Ridge Enterprise Center", "Ivan", "Petrov"),
    ("Sable Point Economic Council", "Trish", "Callahan"),
)

FUNDERS: tuple[tuple[str, str, str], ...] = (
    ("Harrowgate Family Trust", "Eleanor", "Harrowgate"),
    ("Blue Heron Foundation", "Nathan", "Kirkbride"),
    ("Sterling Mutual Bank", "Joyce", "Ambrose"),
    ("Rivermark Insurance Group", "Hal", "Sturgess"),
    ("Cedarcrest Charitable Fund", "Bianca", "Lorde"),
    ("Pilgrim Manufacturing Co.", "Roy", "Tanaka"),
)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

class Seeder:
    def __init__(self, client: EspoClient, *, domain: str, apply: bool,
                 login_domain: str = "cbmentors.org",
                 login_renames: tuple[tuple[str, str], ...] = ()) -> None:
        self.client = client
        self.domain = domain
        self.login_domain = login_domain.lower()
        #: this system's sign-in name -> the scripts' own (``targets.Target.login_renames``)
        self.login_back = {theirs: ours for ours, theirs in login_renames}
        self.apply = apply
        self.created: dict[str, int] = {}
        self.reused: dict[str, int] = {}

    def _tally(self, entity: str, *, new: bool) -> None:
        target = self.created if new else self.reused
        target[entity] = target.get(entity, 0) + 1

    async def find_by_name(self, entity: str, name: str) -> dict | None:
        data = await self.client.list(
            entity, select="id,name", max_size=1,
            where=[{"type": "equals", "attribute": "name", "value": name}],
        )
        rows = data.get("list", [])
        return rows[0] if rows else None

    async def upsert(self, entity: str, name: str, payload: dict) -> str | None:
        """Find by name or create. Returns the id, or None in a dry run."""
        existing = await self.find_by_name(entity, name)
        if existing:
            self._tally(entity, new=False)
            return existing["id"]
        self._tally(entity, new=True)
        if not self.apply:
            return None
        created = await self.client.create(entity, {"name": name, **payload})
        return created.get("id")

    def cbm_email(self, display_name: str) -> str:
        slug = display_name.strip().lower().replace(" ", ".")
        return f"{slug}@{self.domain}"

    def contact_email(self, first: str, last: str) -> str:
        return f"{first.strip().lower()}.{last.strip().lower()}@{self.domain}"

    async def user_ids(self) -> dict[str, str]:
        """Sign-ins on the training system's login domain, keyed by the part
        before the @ — the form ``MENTORS_WITH_LOGINS`` names them in."""
        data = await self.client.list("User", select="userName", max_size=200)
        suffix = "@" + self.login_domain
        return {
            self.login_back.get(r["userName"][: -len(suffix)].lower(),
                                r["userName"][: -len(suffix)]): r["id"]
            for r in data.get("list", [])
            if (r.get("userName") or "").lower().endswith(suffix)
        }


# --------------------------------------------------------------------------
# stages
# --------------------------------------------------------------------------

async def seed_mentors(s: Seeder, users: dict[str, str]) -> dict[str, str]:
    """Mentor profiles, each with a linked Contact. Returns name -> profile id."""
    profiles: dict[str, str] = {}
    missing: list[str] = []

    entries: list[tuple[str, str | None, str]] = [
        (name, username, status) for name, username, status in MENTORS_WITH_LOGINS
    ] + [(name, None, status) for name, status in SUPPORTING_MENTORS]

    for name, username, status in entries:
        first, _, last = name.partition(" ")
        contact_id = await s.upsert("Contact", name, {
            "firstName": first, "lastName": last or first,
            "emailAddress": s.contact_email(first, last or first),
            "cContactType": ["Mentor"],
        })
        payload: dict = {
            "mentorStatus": status,
            "acceptingNewClients": status in {"Active", "Approved"},
            "cbmEmail": s.cbm_email(name),
            "mentorCodeAccepted": True,
            "ethicsAgreementAccepted": True,
            "description": "Fictional sandbox mentor — training data only.",
        }
        if contact_id:
            payload["contactRecordId"] = contact_id
        if username:
            user_id = users.get(username)
            if not user_id:
                missing.append(username)
            else:
                # Dual-write: these entities use Multiple Assigned Users, and
                # resolve_manager_profile matches membership over BOTH fields.
                payload["assignedUserId"] = user_id
                payload["assignedUsersIds"] = [user_id]
        profile_id = await s.upsert("CMentorProfile", name, payload)
        if profile_id:
            profiles[name] = profile_id

    if missing:
        print(f"  ! no login found for: {', '.join(missing)} — profile left unassigned")
    return profiles


async def seed_clients(s: Seeder, profiles: dict[str, str], users: dict[str, str]) -> None:
    """Company -> Contact -> CClientProfile -> CEngagement, plus sessions."""
    mentor_names = [name for name, _, _ in MENTORS_WITH_LOGINS]
    now = datetime.now(timezone.utc)

    for index, (company, first, last, blurb, status, session_count) in enumerate(CLIENTS):
        # Who owns it: the training mentor takes the first TRAINING_BOOK, the
        # rest spread across the other logins, and RECENT_ASSIGNMENTS names its
        # own. Submitted ones stay free.
        recent = RECENT_ASSIGNMENTS.get(company)
        mentor_name: str | None = None
        if recent:
            mentor_name = recent[0]
        elif status != "Submitted":
            mentor_name = (
                TRAINING_MENTOR if index < TRAINING_BOOK
                else mentor_names[index % len(mentor_names)]
            )
        mentor_profile_id = profiles.get(mentor_name) if mentor_name else None
        login = next((u for n, u, _ in MENTORS_WITH_LOGINS if n == mentor_name), None)

        # The mentor's login must hold the company, contact and client profile
        # as well as the engagement, exactly as Assign stamps them
        # (assignments/service.assign_engagement): the Mentor Role reads them
        # at "own", so an unstamped client profile shows as "Your CRM role
        # can't view this" on the Details tab. The nightly stamp check repairs
        # open engagements but skips Completed ones, which is how Verdigris
        # Ceramics and Marlow Pet Supply stayed unreadable (12-09-26).
        owner: dict = {}
        if login and users.get(login):
            owner = {"assignedUserId": users[login], "assignedUsersIds": [users[login]]}

        account_id = await s.upsert("Account", company, {
            "cCompanyType": ["Client"],
            "description": blurb,
            "emailAddress": f"info@{company.split()[0].lower()}.{s.domain}",
            **owner,
        })
        contact_name = f"{first} {last}"
        contact_id = await s.upsert("Contact", contact_name, {
            "firstName": first, "lastName": last,
            "emailAddress": s.contact_email(first, last),
            "cContactType": ["Client"],
            **({"accountId": account_id} if account_id else {}),
            **owner,
        })
        profile_name = f"{company} — Client Profile"
        client_profile_id = await s.upsert("CClientProfile", profile_name, {
            **({"linkedCompanyId": account_id} if account_id else {}),
            **({"clientcontactId": contact_id} if contact_id else {}),
            **owner,
        })

        engagement_name = f"{company} — Mentoring"
        payload: dict = {
            "engagementStatus": status,
            "mentoringNeedsDescription": (
                f"{blurb}. Looking for help with growth planning, pricing and "
                "cash-flow forecasting."
            ),
            **({"clientOrganizationId": account_id} if account_id else {}),
            **({"engagementClientId": client_profile_id} if client_profile_id else {}),
            **({"primaryEngagementContactId": contact_id} if contact_id else {}),
        }
        if mentor_profile_id:
            assigned = now - timedelta(days=recent[1] if recent else 300 - index * 7)
            payload["mentorProfileId"] = mentor_profile_id
            # engagementAssignedDate is a DATETIME (not a date) — a bare
            # YYYY-MM-DD is rejected as a validation failure, not coerced.
            payload["engagementAssignedDate"] = assigned.strftime(CRM_FMT)
            payload["engagementStartDate"] = assigned.strftime("%Y-%m-%d")
            if session_count:
                payload["lastContactDate"] = (
                    now - timedelta(days=30)
                ).replace(minute=0, second=0, microsecond=0).strftime(CRM_FMT)
        # The mentor's login must hold the record, or their own-scope role
        # cannot read it — the assignedUsers stamp is what grants that.
        payload.update(owner)
        engagement_id = await s.upsert("CEngagement", engagement_name, payload)

        # engagementContacts is a RELATIONSHIP, and it is what the session
        # tools' Contacts table reads — primaryEngagementContact alone leaves
        # that tab empty. Relate on every run, not just on create: EspoCRM
        # treats relating an already-related record as a no-op.
        if engagement_id and contact_id and s.apply:
            await s.client.relate(
                "CEngagement", engagement_id, "engagementContacts", contact_id
            )

        if session_count and engagement_id:
            await seed_sessions(s, engagement_id, company, session_count, now, users, login,
                                finished=status in CLOSED_STATUSES)


async def seed_sessions(
    s: Seeder, engagement_id: str, company: str, count: int,
    now: datetime, users: dict[str, str], login: str | None,
    *, finished: bool = False,
) -> None:
    """Session history walking backwards from a month ago, monthly-ish.

    Idempotency here CANNOT be by name. Session names embed the session date,
    which is derived from "now", so re-running the seed on a later day produces
    a different set of names and duplicates the entire history (162 sessions
    instead of 77, 2026-08-22). Gate on the engagement's existing session count
    instead.

    ``finished``: the engagement has ended, so it gets its history and no
    session ahead (``OPEN-ITEMS.md`` #150, point 8).
    """
    already = int((await s.client.list(
        "CSession", max_size=1, select="id",
        where=[{"type": "equals", "attribute": "engagementId", "value": engagement_id}],
    )).get("total") or 0)
    if already >= count + (0 if finished else 1):  # + the one upcoming session
        for _ in range(already):
            s._tally("CSession", new=False)
        return

    # Every session carries the engagement's whole mentor team, as the
    # application's own create does: the mentor, then any co-mentor
    # ``deepen_showcase_records.py`` has linked (none on a first load; that
    # script then stamps the sessions made here).
    owner: dict = {}
    if login and users.get(login):
        team = [users[login]]
        team += [u for u in await stamps.entitled_user_ids(s.client, {"id": engagement_id})
                 if u not in team]
        owner = {"assignedUserId": users[login], "assignedUsersIds": team}

    for n in range(count):
        # Business hours in Eastern, not whatever time the seed happened to run:
        # 13/15/17/19 UTC is 9am/11am/1pm/3pm EDT. A demo where every meeting
        # sits at 1am is a distraction on every screen that shows a time.
        start = (now - timedelta(days=30 * (n + 1))).replace(
            hour=13 + 2 * (n % 4), minute=0, second=0, microsecond=0
        )
        name = f"{start:%Y-%m-%d} - {company}"
        payload: dict = {
            "dateStart": start.strftime(CRM_FMT),
            "dateEnd": (start + timedelta(hours=1)).strftime(CRM_FMT),
            "status": "Completed",
            "sessionType": "Client Session",
            "engagementId": engagement_id,
            "sessionNotes": (
                "Reviewed the month's numbers and agreed next steps. "
                "Sandbox training content — not a real meeting."
            ),
            "nextSteps": "Draft a 90-day cash-flow forecast before the next session.",
            **owner,
        }
        await s.upsert("CSession", name, payload)

    if finished:
        return

    # One upcoming session so the Next-session callout on Overview is alive.
    upcoming = upcoming_start(now)
    payload = {
        "dateStart": upcoming.strftime(CRM_FMT),
        "dateEnd": (upcoming + timedelta(hours=1)).strftime(CRM_FMT),
        "status": "Scheduled",
        "sessionType": "Client Session",
        "engagementId": engagement_id,
        **owner,
    }
    await s.upsert("CSession", f"{upcoming:%Y-%m-%d} - {company}", payload)


#: How many days ahead each seeded client's one Scheduled session sits on the
#: day the seeder runs. The Association's nightly reset (09:00 UTC) moves every
#: date forward by the whole weeks passed since the capture
#: (``reset_crm_sandbox.py reset --shift-dates``, ruling AB7 of topic 142), so
#: the session's distance from today shrinks through each week and grows by
#: seven days at the first reset after each whole week. Nine keeps it more than
#: a day ahead at every hour, whatever the capture's hour (proven in
#: ``tests/test_sandbox_seed_scripts.py``); seven or fewer would let it slip
#: into the past for part of each week, where it shows as a Reminder "still
#: marked Scheduled" instead of the Next session callout.
UPCOMING_DAYS = 9


def upcoming_start(now: datetime) -> datetime:
    """The start of a client's upcoming session: :data:`UPCOMING_DAYS` ahead,
    15:00 UTC (10 or 11 in the morning in Cleveland)."""
    return (now + timedelta(days=UPCOMING_DAYS)).replace(
        hour=15, minute=0, second=0, microsecond=0
    )


async def converge_engagement_statuses(s: Seeder) -> None:
    """Give each seeded engagement the status :data:`CLIENTS` names.

    :meth:`Seeder.upsert` never writes a record it finds, so a status changed
    in the list after the record was made never reached the CRM. Halstead
    Print Works was changed to Active in the list on 12-09-26 (Doug's choice),
    set by hand on the Association's CRM that day, and lost again when the
    CRM was restored to the baseline of 12-08-26; the baseline of 12-18-26
    holds it at Assigned (topic 142, gap 2). This stage writes the listed
    status over any other, and the dry run names each one it would change.
    It writes nothing else on the engagement.
    """
    as_listed = 0
    for company, _first, _last, _blurb, status, _sessions in CLIENTS:
        name = f"{company} — Mentoring"
        found = await s.find_by_name("CEngagement", name)
        if not found:
            print(f"  ! {name}: not created yet — run with --apply first")
            continue
        record = await s.client.get("CEngagement", found["id"], select="engagementStatus")
        stored = record.get("engagementStatus")
        if stored == status:
            as_listed += 1
            continue
        if not s.apply:
            print(f"  would set {name} to {status} (it reads {stored or 'nothing'})")
            continue
        await s.client.update("CEngagement", found["id"], {"engagementStatus": status})
        print(f"  {name}: set to {status} (it read {stored or 'nothing'})")
    print(f"  engagement status: {as_listed} of {len(CLIENTS)} as listed")


async def refresh_upcoming_sessions(s: Seeder, now: datetime | None = None) -> None:
    """Keep each seeded client's Scheduled session :data:`UPCOMING_DAYS` ahead.

    :func:`seed_sessions` dates the upcoming session from the day it first
    runs and never again (it stops at the engagement's session count). The
    Association was loaded on 11-12-26, so every one of those sessions is
    dated 11-21-26, four weeks before the baseline of 12-18-26: no client shows
    a Next session, and each shows on its mentor's home page as a session
    "still marked Scheduled" (topic 142, gap 1). The nightly date shift keeps a
    date's distance from the capture, so the fix is a session ahead on the
    capture day.

    For each seeded engagement with sessions, the latest Scheduled client
    session is moved to :func:`upcoming_start` and renamed to its new date, as
    :func:`seed_sessions` names one. One within half a day of that target is
    left alone, so a second run the same day writes nothing. Any other
    Scheduled session is left as it is and named. Nothing is created: an
    engagement with no Scheduled session is reported. An engagement that has
    ended is passed over: it should have none (:func:`clear_finished_sessions`).
    """
    now = now or datetime.now(timezone.utc)
    target = upcoming_start(now)
    for company, _first, _last, _blurb, status, session_count in CLIENTS:
        if not session_count or status in CLOSED_STATUSES:
            continue
        name = f"{company} — Mentoring"
        found = await s.find_by_name("CEngagement", name)
        if not found:
            print(f"  ! {name}: not created yet — run with --apply first")
            continue
        rows = (await s.client.list(
            "CSession", select="id,name,dateStart,status,sessionType", max_size=200,
            where=[{"type": "equals", "attribute": "engagementId", "value": found["id"]},
                   {"type": "equals", "attribute": "status", "value": "Scheduled"}],
        )).get("list", [])
        rows = [r for r in rows if r.get("sessionType") == "Client Session"]
        if not rows:
            print(f"  ! {company}: no Scheduled client session to move ahead")
            continue
        rows.sort(key=lambda r: r.get("dateStart") or "")
        session, others = rows[-1], rows[:-1]
        if others:
            print(f"  {company}: {len(others)} other Scheduled session(s) left as they are")
        stored = session.get("dateStart")
        current = (datetime.strptime(stored, CRM_FMT).replace(tzinfo=timezone.utc)
                   if stored else None)
        if current and abs(current - target) <= _RECENT_TOLERANCE:
            print(f"  {company}: next session {stored} — current")
            continue
        if not s.apply:
            print(f"  would move {company}'s next session from {stored or 'no date'} "
                  f"to {target:{CRM_FMT}} ({UPCOMING_DAYS} days ahead)")
            continue
        await s.client.update("CSession", session["id"], {
            "name": f"{target:%Y-%m-%d} - {company}",
            "dateStart": target.strftime(CRM_FMT),
            "dateEnd": (target + timedelta(hours=1)).strftime(CRM_FMT),
        })
        print(f"  {company}: next session moved from {stored or 'no date'} "
              f"to {target:{CRM_FMT}} ({UPCOMING_DAYS} days ahead)")


async def clear_finished_sessions(s: Seeder, *, remove: bool) -> None:
    """Name, and with ``remove`` delete, a finished client's session ahead.

    Until topic 152 the seeder gave every client with sessions one Scheduled
    session, finished clients too, so Marlow Pet Supply and Verdigris Ceramics
    each show a meeting to come (``OPEN-ITEMS.md`` #150, point 8). Only a
    session this seeder made is touched: Scheduled, a Client Session, on an
    engagement :data:`CLIENTS` lists as ended, and still carrying the name
    :func:`seed_sessions` gives one. Any other is named and left.

    A delete happens only with ``--remove-finished-sessions`` beside
    ``--apply``, so an ordinary run never removes a record.
    """
    for company, _first, _last, _blurb, status, session_count in CLIENTS:
        if not session_count or status not in CLOSED_STATUSES:
            continue
        found = await s.find_by_name("CEngagement", f"{company} — Mentoring")
        if not found:
            continue
        rows = (await s.client.list(
            "CSession", select="id,name,dateStart,status,sessionType", max_size=200,
            where=[{"type": "equals", "attribute": "engagementId", "value": found["id"]},
                   {"type": "equals", "attribute": "status", "value": "Scheduled"}],
        )).get("list", [])
        for row in rows:
            # Any date in the name: the weekly shift moves ``dateStart`` and
            # never a name, so after a restore the two differ by whole weeks.
            made_here = (row.get("sessionType") == "Client Session"
                         and re.fullmatch(rf"\d{{4}}-\d{{2}}-\d{{2}} - {re.escape(company)}",
                                          row.get("name") or "") is not None)
            if not made_here:
                print(f"  ! {company} has ended and has a Scheduled session this script did not "
                      f"make: {row.get('name')} — left")
            elif not remove:
                print(f"  ! {company} has ended and has a session ahead: {row['name']} "
                      "(--remove-finished-sessions deletes it)")
            else:
                print(f"  {'delete' if s.apply else 'would delete'} {company}'s session ahead: {row['name']}")
                if s.apply:
                    await s.client.delete("CSession", row["id"])


#: One CEngagement page. EspoCRM refuses a maxSize above recordListMaxSizeLimit
#: (200) outright rather than truncating ([[espo-list-maxsize-403]]).
_ENGAGEMENT_PAGE = 200

#: How far the stored date may sit from its target before the refresh rewrites
#: it. Half a day, so a re-run on the same day is a no-op rather than a write.
_RECENT_TOLERANCE = timedelta(hours=12)


async def refresh_recent_assignments(s: Seeder) -> None:
    """Keep :data:`RECENT_ASSIGNMENTS` genuinely recent, not merely once-recent.

    The nightly restore puts back a **fixed** baseline, so every date in the
    sandbox ages: two clients assigned "9 and 24 days ago" the day the baseline
    was captured are 40 and 55 days old six weeks later, and Client
    Administration's Assigned (30d) column is back to zero across the roster
    with nothing to say why.

    This is the one stage that deliberately re-dates a record it did not just
    create, and it is what makes the fix maintainable: re-running the seeder and
    recapturing the baseline is all that keeping the sandbox current takes.
    ``seed_clients`` sets the same dates on first create, so a fresh seed and a
    refreshed one land in the same place.
    """
    now = datetime.now(timezone.utc)
    for company, (mentor_name, days) in sorted(RECENT_ASSIGNMENTS.items()):
        name = f"{company} — Mentoring"
        found = await s.find_by_name("CEngagement", name)
        if not found:
            print(f"  ! {name}: not created yet — run with --apply first")
            continue
        target = now - timedelta(days=days)
        record = await s.client.get("CEngagement", found["id"], select="engagementAssignedDate")
        stored = record.get("engagementAssignedDate")
        current = datetime.strptime(stored, CRM_FMT).replace(tzinfo=timezone.utc) if stored else None
        if current and abs(current - target) <= _RECENT_TOLERANCE:
            print(f"  {company}: assigned {days}d ago ({stored}) — current")
            continue
        if not s.apply:
            print(f"  would re-date {company} to {days} days ago ({target:{CRM_FMT}})")
            continue
        await s.client.update("CEngagement", found["id"], {
            "engagementAssignedDate": target.strftime(CRM_FMT),
            "engagementStartDate": target.strftime("%Y-%m-%d"),
        })
        print(f"  {company}: re-dated to {days} days ago ({target:{CRM_FMT}}), {mentor_name}")


async def stamp_last_assigned(s: Seeder) -> None:
    """Give every mentor holding a client the date they were last given one.

    Client Administration's Available Mentors picker carries a **Last Assigned**
    column, and the app is what writes the value behind it — on Assign and on
    Reassign. Seeded engagements were never assigned through the app, so without
    this the sandbox shows mentors with a book of clients and a "—" beside it,
    which teaches a trainee that the feature is broken.

    Derived from the **engagements themselves** (the latest
    ``engagementAssignedDate`` the mentor holds), never from the seeding clock:
    a re-run reuses the engagements it already created, so a recomputed "now"
    would drift the profile away from the records it is describing.

    Feature-detected through the app's own helpers, which is also why they are
    imported rather than re-implemented — the stamp the sandbox shows and the
    stamp Client Administration writes cannot then disagree. The field is built
    on both CRMs; on any other instance this stage says so and does nothing.
    """
    from assignments.service import (  # local: keeps the CLI light
        LAST_ASSIGNED_FIELD,
        last_assigned_field_exists,
        stamp_mentor_last_assigned,
    )

    if not await last_assigned_field_exists(s.client):
        print(f"  ! CMentorProfile.{LAST_ASSIGNED_FIELD} is not built on this CRM — "
              "every mentor will read '—' under Last Assigned "
              "(cmentorprofile-last-client-assigned-field.md)")
        return

    latest: dict[str, str] = {}
    offset = 0
    while True:
        data = await s.client.list(
            "CEngagement", select="mentorProfileId,engagementAssignedDate",
            max_size=_ENGAGEMENT_PAGE, offset=offset, order_by="createdAt", order="asc",
        )
        rows = data.get("list", [])
        for row in rows:
            mentor_id, when = row.get("mentorProfileId"), row.get("engagementAssignedDate")
            # CRM datetimes are "YYYY-MM-DD HH:MM:SS", so the string order IS
            # the chronological order — no parsing needed to find the latest.
            if mentor_id and when and when > latest.get(mentor_id, ""):
                latest[mentor_id] = when
        if len(rows) < _ENGAGEMENT_PAGE:
            break
        offset += _ENGAGEMENT_PAGE

    if not s.apply:
        print(f"  would stamp {len(latest)} mentor profile(s) with their last assignment date")
        return

    written = 0
    for mentor_id, when in latest.items():
        written += bool(await stamp_mentor_last_assigned(s.client, mentor_id, when))
    print(f"  last assigned: {written} stamped, {len(latest) - written} already current "
          f"({len(latest)} mentor(s) hold a client)")


#: Left with real gaps on purpose, so Mentor Administration's completeness
#: badge has something to show and the "what's missing" list is not empty.
#: These are pre-sign-off statuses, so missing flags is the honest state.
INCOMPLETE_BY_DESIGN = frozenset({"Claudia Reinhart", "Owen Pryce", "Yusuf Karim"})


async def complete_roster(s: Seeder, profiles: dict[str, str], users: dict[str, str]) -> None:
    """Give the rest of the roster its sign-off flags and Contact stamps.

    A roster that is 24/26 Incomplete makes Mentor Administration look like a
    system nobody ever finished setting up. This brings everyone up except the
    handful held back deliberately.

    There is a ceiling: an **Active** mentor also needs a login User on both the
    profile and its Contact, and EspoCRM makes user creation admin-only, so the
    16 roster-only mentors can never read Complete while they are Active. That
    is the badge doing its job, not a seeding gap.
    """
    logins = {name: user for name, user, _ in MENTORS_WITH_LOGINS}
    for name, profile_id in sorted(profiles.items()):
        if name in COMPLETE_MENTORS or name in INCOMPLETE_BY_DESIGN:
            continue
        if not s.apply:
            continue
        await s.client.update("CMentorProfile", profile_id, {
            "ethicsAgreementAccepted": True,
            "trainingCompleted": True,
            "termsAccepted": True,
            "backgroundCheckCompleted": True,
            "mentorCodeAccepted": True,
        })
        user_id = users.get(logins.get(name, ""))
        if user_id:
            record = await s.client.get(
                "CMentorProfile", profile_id, select="contactRecordId"
            )
            if record.get("contactRecordId"):
                await s.client.update("Contact", record["contactRecordId"], {
                    "assignedUserId": user_id, "assignedUsersIds": [user_id],
                })
    if s.apply:
        await _persist_badges(s)
    else:
        held = len(COMPLETE_MENTORS) + len(INCOMPLETE_BY_DESIGN)
        print(f"  would top up {max(0, len(profiles) - held)} more mentor profile(s)")


async def _persist_badges(s: Seeder) -> None:
    """Recompute every mentor's completeness with the APP's own rule and store it.

    The grid renders the persisted ``recordStatus``, and the app only self-heals
    it when a human opens or saves the record. Calling
    :func:`mentoradmin.service.check_completeness` here rather than
    re-implementing the predicate means this cannot drift from the badge the
    application will show.
    """
    from mentoradmin.service import check_completeness  # local: keeps the CLI light

    select = ("name,contactRecordId,cbmEmail,mentorStatus,assignedUserId,"
              "assignedUsersIds,ethicsAgreementAccepted,trainingCompleted,"
              "termsAccepted,recordStatus")
    rows = (await s.client.list("CMentorProfile", select=select, max_size=200)).get("list", [])
    complete = 0
    for row in rows:
        result = await check_completeness(s.client, row)
        status = result["status"]
        complete += status == "Complete"
        if row.get("recordStatus") != status and row.get("recordStatus") != "Duplicate":
            await s.client.update("CMentorProfile", row["id"], {"recordStatus": status})
    print(f"  completeness: {complete}/{len(rows)} Complete")


async def complete_mentors(s: Seeder, profiles: dict[str, str], users: dict[str, str]) -> None:
    """Bring the demo mentors up to a fully-established, Complete member.

    This UPDATES rather than creating, so it is the one stage that fixes a
    profile the seed already made. Two halves, and the second is the one that
    is easy to miss: the completeness check requires the mentor's login User on
    the **Contact** as well as the profile, and Contact uses Multiple Assigned
    Users, so the id goes in ``assignedUsersIds`` (the single ``assignedUser``
    is disabled and always reads back null).
    """
    logins = {name: user for name, user, _ in MENTORS_WITH_LOGINS}
    for name, detail in COMPLETE_MENTORS.items():
        profile_id = profiles.get(name)
        if not profile_id:
            print(f"  ! {name}: no profile — skipped")
            continue
        user_id = users.get(logins.get(name, ""))
        payload = {
            **detail,
            # The three sign-off flags completeness insists on. Background
            # check is optional to the badge, but an established member has one.
            "ethicsAgreementAccepted": True,
            "trainingCompleted": True,
            "termsAccepted": True,
            "backgroundCheckCompleted": True,
            "mentorCodeAccepted": True,
            "acceptingNewClients": True,
            "mentorStatus": "Active",
            "publicProfile": True,
        }
        if not s.apply:
            print(f"  would complete {name} ({len(payload)} fields, Contact stamp)")
            continue
        await s.client.update("CMentorProfile", profile_id, payload)

        record = await s.client.get(
            "CMentorProfile", profile_id, select="contactRecordId,cbmEmail"
        )
        contact_id = record.get("contactRecordId")
        if contact_id and user_id:
            await s.client.update("Contact", contact_id, {
                "assignedUserId": user_id, "assignedUsersIds": [user_id],
            })
        print(f"  completed {name}"
              f"{'' if contact_id else ' (no Contact to stamp!)'}")


async def seed_partners(s: Seeder, profiles: dict[str, str]) -> None:
    manager = profiles.get("Partner Manager")
    for company, first, last in PARTNERS:
        account_id = await s.upsert("Account", company, {
            "cCompanyType": ["Partner"],
            "description": "Fictional sandbox partner — training data only.",
        })
        contact_id = await s.upsert("Contact", f"{first} {last}", {
            "firstName": first, "lastName": last,
            "emailAddress": s.contact_email(first, last),
            **({"accountId": account_id} if account_id else {}),
        })
        profile_id = await s.upsert("CPartnerProfile", company, {
            **({"partnerCompanyId": account_id} if account_id else {}),
            **({"primaryPartnercontactId": contact_id} if contact_id else {}),
            **({"partnerManagerId": manager} if manager else {}),
        })
        if profile_id and contact_id and s.apply:
            await s.client.relate("CPartnerProfile", profile_id, "contacts", contact_id)


async def seed_funders(s: Seeder, profiles: dict[str, str]) -> None:
    manager = profiles.get("Sally Sponsor")
    for company, first, last in FUNDERS:
        account_id = await s.upsert("Account", company, {
            "cCompanyType": ["Sponsor"],
            "description": "Fictional sandbox funder — training data only.",
        })
        contact_id = await s.upsert("Contact", f"{first} {last}", {
            "firstName": first, "lastName": last,
            "emailAddress": s.contact_email(first, last),
            **({"accountId": account_id} if account_id else {}),
        })
        profile_id = await s.upsert("CSponsorProfile", company, {
            **({"sponsorCompanyId": account_id} if account_id else {}),
            **({"sponsorContactId": contact_id} if contact_id else {}),
            **({"sponsorManagerId": manager} if manager else {}),
        })
        if profile_id and contact_id and s.apply:
            await s.client.relate(
                "CSponsorProfile", profile_id, "sponsorContacts", contact_id
            )


#: Which team owns the records each management tool lists, by entity. The
#: names are the settings the quick-add stamps on a new record (v0.249.0).
MANAGEMENT_TEAMS: tuple[tuple[str, str], ...] = (
    ("CPartnerProfile", "partner_team_name"),
    ("CSponsorProfile", "sponsor_team_name"),
)


async def stamp_management_teams(s: Seeder) -> None:
    """Put every partner and funder profile in its management team.

    The Sponsor Manager Role (the roles standard, crm-test since 2026-09-13)
    reads ``CSponsorProfile`` at *team*, so a funder carrying no team is
    invisible to Sally Sponsor while an administrator sees all six — found
    2026-10-07, worked around by hand, and reset away that night
    (``OPEN-ITEMS.md`` #40). Stamping here, then re-baselining, is what makes
    the fix survive the restore. Merge-only: a team the record already holds
    is kept, exactly as the application's own owner stamps behave.
    """
    settings = get_settings()
    for entity, attr in MANAGEMENT_TEAMS:
        team_name = (getattr(settings, attr, "") or "").strip()
        team = await s.client.find_one("Team", "name", team_name) if team_name else None
        if not team:
            print(f"  ! team {team_name!r} not found — {entity} left as is")
            continue
        rows = (await s.client.list(entity, select="id,name,teamsIds", max_size=200)).get("list", [])
        missing = [r for r in rows if team["id"] not in (r.get("teamsIds") or [])]
        print(f"  {entity}: {len(rows)} records, {len(missing)} missing {team_name}")
        for row in missing:
            print(f"    {'' if s.apply else 'would '}add {team_name} to {row.get('name')}")
            if s.apply:
                await s.client.update(entity, row["id"], {
                    "teamsIds": sorted(set(row.get("teamsIds") or []) | {team["id"]}),
                })


# --------------------------------------------------------------------------

async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="actually create records")
    parser.add_argument("--check", action="store_true",
                        help="report the logins available and exit")
    parser.add_argument("--remove-finished-sessions", action="store_true",
                        help="delete the session ahead of each client whose engagement has "
                             "ended (named by every run, deleted only with --apply)")
    parser.add_argument("--email-domain", default=None,
                        help="domain for every seeded address (must have NO mailboxes); "
                             "default: the training system's own")
    targets.add_env_file_argument(parser)
    args = parser.parse_args()

    base, api_key, timeout = targets.api_connection(args.env_file)
    target = targets.resolve(base)
    if target is None:
        print(targets.refusal(base))
        return 2
    email_domain = (args.email_domain or target.email_domain).strip().lower()
    if email_domain not in {t.email_domain for t in targets.TARGETS}:
        print(f"REFUSING: {email_domain!r} is not a mailbox-less training domain; "
              "real-looking addresses would break containment.")
        return 2

    client = EspoClient(base, api_key, timeout)
    seeder = Seeder(client, domain=email_domain, apply=args.apply,
                    login_domain=target.login_domain, login_renames=target.login_renames)
    users = await seeder.user_ids()

    if args.check:
        print(f"\n{len(users)} training logins on {base}\n")
        for name, username, _ in MENTORS_WITH_LOGINS:
            mark = "ok  " if username in users else "MISSING"
            print(f"  [{mark}] {name:20} {target.login(username)}")
        return 0

    print(f"\nSeeding {base}")
    print(f"addresses on @{email_domain}")
    print("APPLY — records will be created\n" if args.apply
          else "DRY RUN — nothing will be created\n")

    try:
        profiles = await seed_mentors(seeder, users)
        await complete_mentors(seeder, profiles, users)
        await complete_roster(seeder, profiles, users)
        await seed_clients(seeder, profiles, users)
        await converge_engagement_statuses(seeder)
        await refresh_upcoming_sessions(seeder)
        await clear_finished_sessions(seeder, remove=args.remove_finished_sessions)
        await refresh_recent_assignments(seeder)
        await stamp_last_assigned(seeder)
        await seed_partners(seeder, profiles)
        await seed_funders(seeder, profiles)
        await stamp_management_teams(seeder)
    except EspoError as exc:
        print(f"\nSTOPPED: {exc}")
        return 1

    print("  created:", dict(sorted(seeder.created.items())) or "nothing")
    print("  reused: ", dict(sorted(seeder.reused.items())) or "nothing")
    if not args.apply:
        print("\nRe-run with --apply to create.")
    else:
        print(f"\nDone. Sign in as the training mentor's login to check "
              f"({TRAINING_MENTOR}), then capture the golden baseline.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
