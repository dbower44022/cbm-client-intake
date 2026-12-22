"""The prepared people and clients of three training courses (topic 152).

``seed_training_data.py`` builds the training system's general book. Three
courses need named records in an exact state, so each has its place here and
nowhere else: *Mentor Administration, onboarding a new mentor* (Nora Quinn),
*Mentor Administration, looking after active mentors* (Tara Bell, Victor Lane,
Wendy Cho, Yusuf Adams, Zoe Grant) and *Client Management, working with your
clients* (Maria Lopez and Ben Carter, both with Joe Mentor). The plan, with
every field and the course step that needs it, is
``prds/152-training-records-plan.md``.

**The counts need more clients than the courses name.** The application works
out a mentor's client figures from the engagements (``assignments.service``),
so "2 active, 6 lifetime" is six engagements. The eleven supporting businesses
in :data:`SUPPORTING_CLIENTS` exist only for that.

**Every date is relative to the day this runs**, which must be the day of the
capture. The nightly reset then moves dates by whole weeks, so a date drifts up
to about eight days from its distance at the capture and comes back. Each
distance below is chosen so its course stays true through all of that
(``tests/test_seed_course_records.py`` proves it hour by hour). No date is
written into a name or a text, because those are never moved.

**It converges**, unlike the general seeder: a record found by its name is
brought to the values below, so the next capture re-dates everything by itself.
A run on a complete system changes nothing and reads ``0 change(s).``

**It creates no sign-in and sends nothing.** The five sign-ins are made by
``training_logins.py``, which must run first; without them an apply stops
before its first write. The emails are records in the CRM, never messages: this
script calls the CRM and nothing else.

The Business Mentors Association's CRM only. Read-only unless ``--apply``::

    uv run python scripts/sandbox/seed_course_records.py --env-file ~/.config/cbm-bma/bma.env
    uv run python scripts/sandbox/seed_course_records.py --env-file ~/.config/cbm-bma/bma.env --apply
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from core.espo import EspoClient, EspoError  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import targets  # noqa: E402
from deepen_showcase_records import same_value  # noqa: E402
from seed_training_data import CRM_FMT, TRAINING_MENTOR, Seeder  # noqa: E402

FRANCHISING = "Franchising"

#: How far a stored date may sit from its target before it is written again:
#: a second run on the same evening, even across midnight UTC, writes nothing.
TOLERANCE = timedelta(days=1)

#: Ben Carter's partner. A partner whose counts no guide or course quotes.
REFERRING_PARTNER = "Steelyard Workforce Partners"


@dataclass(frozen=True)
class Ago:
    """A date this many days before the run (negative: ahead of it)."""

    days: int
    hour: Optional[int] = None   # None: a plain date; else a UTC date and time

    def at(self, now: datetime) -> date | datetime:
        moment = now - timedelta(days=self.days)
        if self.hour is None:
            return moment.date()
        return moment.replace(hour=self.hour, minute=0, second=0, microsecond=0)


@dataclass(frozen=True)
class Mentor:
    first: str
    last: str
    status: str
    #: Fields of the mentor profile. None means "must be empty".
    profile: dict[str, Any]
    #: The sign-in's user name before the @, made by ``training_logins.py``.
    login: Optional[str] = None
    phone: str = ""

    @property
    def name(self) -> str:
        return f"{self.first} {self.last}"


@dataclass(frozen=True)
class Session:
    name: str
    start: Ago
    status: str = "Completed"
    notes: Optional[str] = None
    next_steps: Optional[str] = None
    meeting: str = "Virtual Video"


@dataclass(frozen=True)
class Client:
    company: str
    first: str
    last: str
    mentor: str
    status: str
    request: str
    sector: str
    assigned: Ago
    sessions: tuple[Session, ...] = ()
    closed: Optional[Ago] = None
    company_fields: dict[str, Any] = field(default_factory=dict)
    client_fields: dict[str, Any] = field(default_factory=dict)
    contact_fields: dict[str, Any] = field(default_factory=dict)
    engagement_fields: dict[str, Any] = field(default_factory=dict)
    partner: Optional[str] = None

    @property
    def contact(self) -> str:
        return f"{self.first} {self.last}"

    @property
    def engagement(self) -> str:
        return f"{self.company} — Mentoring"


#: What a signed-off mentor carries. Completeness needs the first three.
SIGNED_OFF = {
    "ethicsAgreementAccepted": True, "trainingCompleted": True, "termsAccepted": True,
    "mentorCodeAccepted": True, "backgroundCheckCompleted": True,
}

MENTORS: tuple[Mentor, ...] = (
    Mentor("Nora", "Quinn", "Candidate", phone="+14405550101", profile={
        "mentorType": "Mentor",
        # Course 1, step 2.3: the badge lists exactly these two.
        "ethicsAgreementAccepted": False, "trainingCompleted": False,
        "termsAccepted": True, "mentorCodeAccepted": True,
        "acceptingNewClients": False, "publicProfile": False,
        "yearsOfExperience": 9,
        "areaOfExpertise": ["Customer Experience & Service Excellence", "Sales & Business Development"],
        "industryExperience": ["Retail & Consumer Products"],
        "fluentLanguages": ["English"],
    }),
    Mentor("Tara", "Bell", "Active", login="tara.bell", phone="+14405550102", profile={
        **SIGNED_OFF, "mentorType": "Mentor", "acceptingNewClients": True, "publicProfile": False,
        "maximumClientCapacity": 4, "yearsOfExperience": 18,
        "mentorTitle": "Former regional director, a sandwich shop group",
        "areaOfExpertise": [FRANCHISING, "Operations & Process Improvement", "Marketing & Branding"],
        "industryExperience": ["Hospitality, Restaurants & Food Service", "Retail & Consumer Products"],
        "fluentLanguages": ["English", "Spanish"],
        "clientPreferences": "Food and retail businesses with up to ten staff. Happy to meet in "
                             "the evening. Prefers owners who already have their first customers.",
        "aboutMentor": "<p>Opened and supported more than thirty shops over eighteen years, and "
                       "now helps owners decide when a second location makes sense.</p>",
        "mentorStartDate": Ago(900), "trainingCompletionDate": Ago(910),
        "backgroundCheckDate": Ago(915), "mentorStatusNotes": None,
    }),
    Mentor("Victor", "Lane", "Active", login="victor.lane", phone="+14405550103", profile={
        **SIGNED_OFF, "mentorType": "Mentor", "acceptingNewClients": True, "publicProfile": False,
        "maximumClientCapacity": 4, "yearsOfExperience": 25,
        "mentorTitle": "Retired purchasing manager",
        "areaOfExpertise": ["Strategic Planning", "Transportation and Logistics"],
        "industryExperience": ["Transportation and Logistics", "Manufacturing & Industrial"],
        "fluentLanguages": ["English"],
        "mentorStartDate": Ago(1100), "trainingCompletionDate": Ago(1110),
        "backgroundCheckDate": Ago(1115),
        # Course 2, step 3.2: Status notes are empty.
        "mentorStatusNotes": None,
    }),
    Mentor("Wendy", "Cho", "Active", login="wendy.cho", phone="+14405550104", profile={
        **SIGNED_OFF, "mentorType": "Mentor", "acceptingNewClients": True, "publicProfile": False,
        "maximumClientCapacity": 3, "yearsOfExperience": 15,
        "mentorTitle": "Owner of three print and copy shops",
        "areaOfExpertise": [FRANCHISING, "Finance & Cash Flow Management"],
        "industryExperience": ["Professional Services", "Retail & Consumer Products"],
        "fluentLanguages": ["English"],
        "mentorStartDate": Ago(700), "trainingCompletionDate": Ago(710),
        "backgroundCheckDate": Ago(715), "mentorStatusNotes": None,
    }),
    Mentor("Yusuf", "Adams", "Paused", login="yusuf.adams", phone="+14405550105", profile={
        **SIGNED_OFF, "mentorType": "Mentor", "acceptingNewClients": False, "publicProfile": False,
        "maximumClientCapacity": 3, "yearsOfExperience": 12,
        "areaOfExpertise": ["Technology & Digital Transformation", "Websites"],
        "industryExperience": ["Technology & Software"],
        "fluentLanguages": ["English"],
        # Course 2, step 5.1: from about a month ago to about two months ahead.
        "mentorPauseStartDate": Ago(28), "mentorPauseEndDate": Ago(-64),
        "mentorStartDate": Ago(800), "trainingCompletionDate": Ago(810),
        "backgroundCheckDate": Ago(815),
    }),
    Mentor("Zoe", "Grant", "Resigned", login="zoe.grant", phone="+14405550106", profile={
        **SIGNED_OFF, "mentorType": "Mentor", "acceptingNewClients": False, "publicProfile": False,
        "maximumClientCapacity": 3, "yearsOfExperience": 20,
        "areaOfExpertise": ["Human Resources & Talent Management"],
        "industryExperience": ["Healthcare & Medical"],
        "fluentLanguages": ["English"],
        "departureDate": Ago(28), "departureReason": "Relocated",
        "mentorStartDate": Ago(1300), "trainingCompletionDate": Ago(1310),
        "backgroundCheckDate": Ago(1315),
    }),
)

#: Ben Carter's Scheduled session. Eleven days ahead at the capture, so the
#: weekly shift keeps it between three and eleven days ahead ("about a week"),
#: always before the follow-up a trainee books two weeks out (course 3, 5.1).
BEN_NEXT_DAYS = 11

COURSE_CLIENTS: tuple[Client, ...] = (
    Client(
        "Lopez Landscaping", "Maria", "Lopez", TRAINING_MENTOR, "Pending Acceptance",
        "<p>Lopez Landscaping is in its second year. I need help with pricing: I quote by "
        "feel and some jobs lose money. I also need help with hiring my first employee, "
        "because I am turning work away and have never had anyone on a payroll.</p>",
        "Administrative and Support and Waste Management",
        # Under 21 days for a whole shift, or a No contact Reminder joins the New one.
        assigned=Ago(3, 15),
        company_fields={
            "industry": "Service", "cBusinessStage": "Early Stage", "cOrganizationType": "For-Profit",
            "description": "Garden design, planting and lawn care for homes. In its second year; "
                           "the owner works alone.",
            "billingAddressCity": "Lakewood", "billingAddressState": "OH",
            "billingAddressPostalCode": "44107", "phoneNumber": "+14405550111",
        },
        client_fields={
            "legalEntityType": "Limited Liability Company (LLC)", "stateOfFormation": "OH",
            # Never shifted (a fact, ``SHIFT_LEAVE_COLUMNS``): "second year" is
            # true from here for about eleven months after the capture.
            "formationDate": Ago(380),
            "numberOfEmployees": 0, "annualRevenueRange": "$50,000 to $100,000",
            "description": "Wants to price jobs properly and hire a first employee.",
        },
        contact_fields={"phoneNumber": "+14405550112", "cPreferredName": "Maria"},
        engagement_fields={
            "mentoringFocusAreas": ["Finance & Cash Flow Management",
                                    "Human Resources & Talent Management"],
        },
    ),
    Client(
        "Carter's Coffee Cart", "Ben", "Carter", TRAINING_MENTOR, "Active",
        "<p>I run one coffee cart and want to know whether my prices cover my costs before "
        "I buy a second cart.</p>",
        "Accommodation and Food Services",
        assigned=Ago(75, 15),
        sessions=(
            Session("First meeting", Ago(62, 14), meeting="In Person",
                    notes="<p>Met at the cart. Ben sells about 120 drinks a day and has never worked "
                          "out what one costs him. He wants a second cart within a year.</p>",
                    next_steps="<p>Ben lists every cost for one ordinary week.</p>"),
            Session("What a cup costs", Ago(34, 18),
                    notes="<p>Went through the week's costs. A large latte earns far less than Ben "
                          "thought, because milk was left out of his figures.</p>",
                    next_steps="<p>Ben tries new prices on the three largest drinks.</p>"),
            Session("New prices, first results", Ago(6, 18),
                    notes="<p>The new prices held: no complaints, and takings are up a little. We "
                          "agreed the second cart waits until three good months are behind him.</p>",
                    next_steps="<p>Ben brings a simple forecast for the second cart.</p>"),
            Session("Second cart forecast", Ago(-BEN_NEXT_DAYS, 15), status="Scheduled"),
        ),
        company_fields={
            "industry": "Food & Beverage", "cBusinessStage": "Early Stage",
            "cOrganizationType": "For-Profit",
            "description": "One coffee cart at an office park on weekdays and at markets on Saturdays.",
            "billingAddressCity": "Cleveland", "billingAddressState": "OH",
            "billingAddressPostalCode": "44114", "phoneNumber": "+14405550113",
        },
        client_fields={
            "legalEntityType": "Sole Proprietorship", "stateOfFormation": "OH",
            "formationDate": Ago(1000), "numberOfEmployees": 1,
            "annualRevenueRange": "$100,000 to $250,000",
            "description": "Coffee cart deciding on prices and a second cart.",
        },
        contact_fields={"phoneNumber": "+14405550114", "cPreferredName": "Ben"},
        engagement_fields={
            "meetingCadence": "Monthly",
            "mentoringFocusAreas": ["Finance & Cash Flow Management"],
            "engagementNotes": "<p>Ben is careful with money and quick to act. Mornings are busy at "
                               "the cart, so meet after two in the afternoon. The second cart is the "
                               "question behind everything: keep bringing it back to the figures.</p>",
        },
        partner=REFERRING_PARTNER,
    ),
)


def _sessions(*days: int) -> tuple[Session, ...]:
    """Plain Completed sessions, oldest first, so a number keeps its session."""
    return tuple(
        Session(f"Mentoring session {n}", Ago(d, 15 + n % 3),
                notes="<p>Reviewed progress since the last meeting and agreed next steps. "
                      "Training data, not a real meeting.</p>",
                next_steps="<p>Bring the figures to the next meeting.</p>")
        for n, d in enumerate(sorted(days, reverse=True), 1))


def _support(company: str, first: str, last: str, mentor: str, status: str, need: str,
             sector: str, assigned: int, *sessions: int, closed: Optional[int] = None) -> Client:
    return Client(company, first, last, mentor, status, f"<p>{need}</p>", sector,
                  assigned=Ago(assigned, 15), sessions=_sessions(*sessions),
                  closed=Ago(closed) if closed is not None else None)


SUPPORTING_CLIENTS: tuple[Client, ...] = (
    # Tara Bell: 2 active, 1 of them assigned in the last 30 days, 6 in all.
    _support("Cobblestone Cookies", "Ruth", "Keller", "Tara Bell", "Active",
             "Sells at markets and wants a first shop.", "Retail Trade", 130, 64, 33, 3),
    _support("Bluebird Party Rentals", "Carla", "Mendes", "Tara Bell", "Assigned",
             "Needs a booking and deposit policy.", "Real Estate and Rental and Leasing", 10),
    _support("Old Mill Picture Framing", "Walt", "Jensen", "Tara Bell", "Completed",
             "Wanted steadier trade between holidays.", "Retail Trade", 620, 600, 560, closed=530),
    _support("Sunrise Dog Walking", "Paula", "Tan", "Tara Bell", "Completed",
             "Wanted to move from cash to monthly billing.",
             "Other Services (except Public Administration)", 540, 520, 480, closed=450),
    _support("Elmwood Bicycle Tours", "Greg", "Novak", "Tara Bell", "Completed",
             "Wanted a first marketing plan.", "Arts, Entertainment, and Recreation",
             460, 440, 400, closed=370),
    _support("Redbrick Yoga", "Anita", "Rao", "Tara Bell", "Completed",
             "Wanted to fill weekday classes.", "Arts, Entertainment, and Recreation",
             380, 360, 320, closed=290),
    # Victor Lane: 2 active, and no session for about five months.
    _support("Anchor Bay Marine Repair", "Dale", "Hutchins", "Victor Lane", "Active",
             "Needs to plan for the slow winter months.",
             "Other Services (except Public Administration)", 270, 215, 182, 150),
    _support("Tremont Tailoring", "Sofia", "Marchetti", "Victor Lane", "Active",
             "Wants to take on alterations for two bridal shops.",
             "Other Services (except Public Administration)", 240, 205, 168),
    # Wendy Cho: full, 3 active of 3.
    _support("Juniper Street Daycare", "Monique", "Harris", "Wendy Cho", "Active",
             "Wants to add an infant room.", "Health Care and Social Assistance", 160, 75, 42, 12),
    _support("Canal Road Catering", "Pete", "Lindqvist", "Wendy Cho", "Active",
             "Needs to price large events.", "Accommodation and Food Services", 140, 80, 48, 16),
    _support("Two Rivers Printing", "Hana", "Osei", "Wendy Cho", "Active",
             "Wants to win repeat office customers.", "Manufacturing", 120, 60, 9),
)

CLIENTS = COURSE_CLIENTS + SUPPORTING_CLIENTS

#: What Mentor Administration must read: Active, Max, Available, Assigned
#: (30d), Lifetime (course 2, steps 1.3, 3.1 and 4.1).
EXPECTED_COUNTS = {
    "Tara Bell": (2, 4, 2, 1, 6),
    "Victor Lane": (2, 4, 2, 0, 2),
    "Wendy Cho": (3, 3, 0, 0, 3),
}

#: Ben Carter's conversation: (days ago, UTC hour, who writes, text). It ends
#: with the mentor's own message, or Joe Mentor's home page would gain an
#: "awaiting your reply" Reminder the course does not mention.
EMAIL_SUBJECT = "Prices for the larger drinks"
EMAILS: tuple[tuple[int, int, str, str], ...] = (
    (30, 14, "mentor", "Ben, good work on the cost list. Before we meet again, try the new prices "
                       "on the three largest drinks only, and write down what customers say."),
    (28, 21, "client", "Will do. I changed the board this morning. One regular noticed, and still "
                       "bought his usual."),
    (12, 20, "client", "Two weeks in and takings are up a little. Nobody has complained. Can we look "
                       "at the second cart when we meet?"),
    (5, 15, "mentor", "Good to see the figures the other day. Bring a simple forecast for the second "
                      "cart next time: what it costs, what it sells on a slow day, and who runs it."),
)
EMAIL_SUMMARY = ("Ben tried higher prices on his three largest drinks and takings rose a little with no "
                 "complaints. Joe asked for a simple forecast for the second cart.")


class Stop(Exception):
    """Something this script must not write over. Nothing more is written."""


class CourseSeeder:
    """Finds each record by name, reports what differs, and writes only that."""

    def __init__(self, client: EspoClient, *, domain: str, apply: bool, now: datetime) -> None:
        self.client, self.domain, self.apply, self.now = client, domain, apply, now
        self.changes = 0

    def note(self, message: str) -> None:
        self.changes += 1
        print(f"  {'' if self.apply else 'would '}{message}")

    # -- values ---------------------------------------------------------------

    def value(self, want: Any) -> Any:
        """``want`` as the CRM takes it."""
        if isinstance(want, Ago):
            want = want.at(self.now)
        if isinstance(want, datetime):
            return want.strftime(CRM_FMT)
        if isinstance(want, date):
            return want.isoformat()
        return want

    def holds(self, have: Any, want: Any) -> bool:
        if isinstance(want, Ago):
            if not have:
                return False
            target = want.at(self.now)
            if isinstance(target, datetime):
                stored = datetime.strptime(str(have)[:19], CRM_FMT).replace(tzinfo=timezone.utc)
            else:
                stored = date.fromisoformat(str(have)[:10])
            return abs(stored - target) <= TOLERANCE
        if want is False:
            return not have
        return same_value(have, want)

    # -- records --------------------------------------------------------------

    async def find(self, entity: str, name: str, **where: Any) -> Optional[dict]:
        if any(v is None for v in where.values()):
            return None    # its parent is not made yet, so neither is it
        clauses = [{"type": "equals", "attribute": k, "value": v} for k, v in
                   {"name": name, **where}.items()]
        rows = (await self.client.list(entity, select="id,name", max_size=2, where=clauses)).get("list", [])
        if len(rows) > 1:
            raise Stop(f"{entity} {name!r} exists more than once; which one is the course's cannot be told")
        return rows[0] if rows else None

    async def ensure(self, entity: str, name: str, values: dict[str, Any], *,
                     owners: tuple[Optional[str], ...] = (), within: Optional[dict[str, Any]] = None,
                     of: str = "") -> Optional[str]:
        """The record's id, made or brought to ``values``; None in a dry run
        when it does not exist. ``owners`` are added to the assigned users and
        never remove one."""
        within, label = within or {}, f"{entity} {name}" + (f" ({of})" if of else "")
        users = [u for u in owners if u]
        found = await self.find(entity, name, **within)
        if not found:
            self.note(f"create {label}")
            if not self.apply:
                return None
            payload = {"name": name, **within,
                       **{k: self.value(v) for k, v in values.items() if v is not None}}
            if users:
                payload["assignedUserId"], payload["assignedUsersIds"] = users[0], users
            return (await self.client.create(entity, payload)).get("id")
        current = await self.client.get(entity, found["id"])
        if entity == "Contact":
            address = (current.get("emailAddress") or "").lower()
            if address and not address.endswith("@" + self.domain):
                raise Stop(f"a contact named {name} exists and is not on @{self.domain}: not touched")
        differ = {k: self.value(v) for k, v in values.items() if not self.holds(current.get(k), v)}
        held = list(current.get("assignedUsersIds") or [])
        if set(users) - set(held):
            differ["assignedUsersIds"] = held + [u for u in users if u not in held]
        if differ:
            self.note(f"set {label}: {', '.join(sorted(differ))}")
            if self.apply:
                await self.client.update(entity, found["id"], differ)
        return found["id"]

    async def tie(self, entity: str, record_id: Optional[str], link: str,
                  other_id: Optional[str], words: str) -> None:
        if record_id and other_id:
            rows = (await self.client.list_related(
                entity, record_id, link, select="id", max_size=200)).get("list", [])
            if any(r.get("id") == other_id for r in rows):
                return
        self.note(f"relate {words}")
        if self.apply:
            await self.client.relate(entity, record_id, link, other_id)


# --- before anything is written ----------------------------------------------


async def problems(s: CourseSeeder, users: dict[str, str]) -> list[str]:
    """Everything that must be true before an apply, read from the live CRM."""
    out: list[str] = []
    for m in MENTORS:
        if m.login and m.login not in users:
            out.append(f"no sign-in {m.login}: run training_logins.py --apply first")
    for entity, name in (("CMentorProfile", TRAINING_MENTOR), ("Contact", TRAINING_MENTOR),
                         ("CPartnerProfile", REFERRING_PARTNER)):
        if not await s.find(entity, name):
            out.append(f"no {entity} {name}: the general training data is not here")
    if "joe.mentor" not in users:
        out.append("no sign-in joe.mentor")

    # Every choice below, against the CRM's live lists. A value outside its
    # list would refuse the whole record.
    chosen: dict[str, list[dict[str, Any]]] = {
        "CMentorProfile": [{"mentorStatus": m.status, **m.profile} for m in MENTORS],
        "Account": [{"cIndustrySector": c.sector, **c.company_fields} for c in CLIENTS],
        "CClientProfile": [{"industrySector": c.sector, **c.client_fields} for c in CLIENTS],
        "CEngagement": [{"engagementStatus": c.status, "closeReason": "Goals Achieved" if c.closed else None,
                         **c.engagement_fields} for c in CLIENTS],
        "CSession": [{"status": x.status, "sessionType": "Client Session", "meetingType": [x.meeting]}
                     for c in CLIENTS for x in c.sessions],
    }
    for entity, records in chosen.items():
        fields = await s.client.metadata(f"entityDefs.{entity}.fields") or {}
        wanted: dict[str, set[str]] = {}
        for record in records:
            for name, value in record.items():
                if (fields.get(name) or {}).get("type") in ("enum", "multiEnum") and value is not None:
                    wanted.setdefault(name, set()).update(value if isinstance(value, list) else [value])
                elif name not in fields and value is not None:
                    wanted.setdefault(name, set())
        for name, values in sorted(wanted.items()):
            if name not in fields:
                out.append(f"{entity} has no field {name}")
                continue
            for value in sorted(values - set(fields[name].get("options") or [])):
                out.append(f"{entity}.{name} has no choice {value!r}")

    # Course 2, section 2: the word must find Tara Bell and Wendy Cho alone.
    ours = {m.name for m in MENTORS if FRANCHISING in m.profile["areaOfExpertise"]}
    rows = (await s.client.list("CMentorProfile", max_size=200,
                                select="name,areaOfExpertise,mentoringFocusAreas")).get("list", [])
    for row in rows:
        listed = [*(row.get("areaOfExpertise") or []), *(row.get("mentoringFocusAreas") or [])]
        if FRANCHISING in listed and row.get("name") not in ours:
            out.append(f"{row.get('name')} lists {FRANCHISING}; only {' and '.join(sorted(ours))} may")
    return out


# --- the records ---------------------------------------------------------------


async def seed_mentors(s: CourseSeeder, users: dict[str, str]) -> dict[str, Optional[str]]:
    profiles: dict[str, Optional[str]] = {}
    for m in MENTORS:
        user = users.get(m.login) if m.login else None
        contact = await s.ensure("Contact", m.name, {
            "firstName": m.first, "lastName": m.last, "cContactType": ["Mentor"],
            # Not the chapter address: the two show as two lines on the card.
            "emailAddress": f"{m.first[0].lower()}.{m.last.lower()}@{s.domain}",
            "phoneNumber": m.phone,
        }, owners=(user,))
        latest = min((c.assigned for c in CLIENTS if c.mentor == m.name),
                     key=lambda a: a.days, default=None)
        profiles[m.name] = await s.ensure("CMentorProfile", m.name, {
            "mentorStatus": m.status, "contactRecordId": contact,
            # A Candidate has no chapter address until they are accepted.
            "cbmEmail": f"{m.login}@{s.domain}" if m.login else None,
            "lastClientAssignedDate": latest, **m.profile,
        }, owners=(user,))
    return profiles


async def seed_client(s: CourseSeeder, c: Client, mentor_id: Optional[str], user: Optional[str],
                      mentor_contact: Optional[str]) -> None:
    company = await s.ensure("Account", c.company, {
        "cCompanyType": ["Client"], "cIndustrySector": c.sector, **c.company_fields}, owners=(user,))
    contact = await s.ensure("Contact", c.contact, {
        "firstName": c.first, "lastName": c.last, "cContactType": ["Client"], "accountId": company,
        "emailAddress": f"{c.first.lower()}.{c.last.lower()}@{s.domain}", **c.contact_fields,
    }, owners=(user,))
    client_profile = await s.ensure("CClientProfile", f"{c.company} — Client Profile", {
        "linkedCompanyId": company, "clientcontactId": contact, "industrySector": c.sector,
        **c.client_fields}, owners=(user,))
    partner = (await s.find("CPartnerProfile", c.partner) or {}).get("id") if c.partner else None
    past = [x.start for x in c.sessions if x.status == "Completed"]
    contacts = past + ([Ago(EMAILS[-1][0], EMAILS[-1][1])] if c.contact == "Ben Carter" else [])
    engagement = await s.ensure("CEngagement", c.engagement, {
        "engagementStatus": c.status, "mentoringNeedsDescription": c.request,
        "clientOrganizationId": company, "engagementClientId": client_profile,
        "primaryEngagementContactId": contact, "mentorProfileId": mentor_id,
        "engagementAssignedDate": c.assigned,
        # Mentoring starts when the mentor accepts, so a waiting client has none.
        "engagementStartDate": None if c.status == "Pending Acceptance" else Ago(c.assigned.days),
        "lastContactDate": min(contacts, key=lambda a: a.days) if contacts else None,
        "closeDate": c.closed, "closeReason": "Goals Achieved" if c.closed else None,
        **({"referringPartnerId": partner} if c.partner else {}), **c.engagement_fields,
    }, owners=(user,))
    await s.tie("CEngagement", engagement, "engagementContacts", contact,
                f"{c.contact} to {c.engagement}")
    for x in c.sessions:
        session = await s.ensure("CSession", x.name, {
            "dateStart": x.start, "dateEnd": Ago(x.start.days, x.start.hour + 1), "status": x.status,
            "sessionType": "Client Session", "meetingType": [x.meeting],
            "sessionNotes": x.notes, "nextSteps": x.next_steps,
        }, owners=(user,), within={"engagementId": engagement}, of=c.company)
        for who, person in ((c.contact, contact), (c.mentor, mentor_contact)):
            await s.tie("CSession", session, "sessionAttendees", person,
                        f"{who} to {x.name} ({c.company})")
    if c.partner:
        await associate_partner(s, partner, company, contact, engagement, c)
    if c.contact == "Ben Carter":
        await seed_emails(s, engagement, contact, mentor_contact)


async def associate_partner(s: CourseSeeder, partner: Optional[str], company: Optional[str],
                            contact: Optional[str], engagement: Optional[str], c: Client) -> None:
    """The tie the application keeps for a referral, through its one rule
    (``core.partner_links``). The nightly job would write it on the first night
    otherwise, and again after every reset."""
    from core import partner_links

    if not await partner_links.available(s.client):
        print("  ! this CRM has no partner association record: that part is skipped")
        return
    if partner and company:
        rows = (await s.client.list(partner_links.ENTITY, select="id", max_size=1, where=[
            {"type": "equals", "attribute": "partnerProfileId", "value": partner},
            {"type": "equals", "attribute": "companyId", "value": company},
            {"type": "equals", "attribute": "reason", "value": partner_links.REASON_REFERRED_TO},
        ])).get("list", [])
        if rows:
            return
    s.note(f"associate {c.partner} with {c.company}")
    if s.apply and not await partner_links.on_intake(
            s.client, partner_ids=[partner], company_id=company, contact_id=contact,
            engagement_id=engagement):
        raise Stop(f"the association of {c.partner} with {c.company} was refused")


async def seed_emails(s: CourseSeeder, engagement: Optional[str], contact: Optional[str],
                      mentor_contact: Optional[str]) -> None:
    """Four emails on Ben Carter's Communications, made as CRM records. No mail
    program is called, and no mailbox identifier is written."""
    first, last = Ago(*EMAILS[0][:2]), Ago(*EMAILS[-1][:2])
    conversation = await s.ensure("CConversation", EMAIL_SUBJECT, {
        "conversationStatus": "Open", "messageCount": len(EMAILS),
        "firstMessageAt": first, "lastMessageAt": last,
        # Written here so the worker does not send the text to be summarised.
        "summary": EMAIL_SUMMARY, "summarizedAt": last,
    })
    await s.tie("CConversation", conversation, "engagements", engagement, f"{EMAIL_SUBJECT!r} to Ben Carter's record")
    for who, person in (("Ben Carter", contact), (TRAINING_MENTOR, mentor_contact)):
        await s.tie("CConversation", conversation, "contacts", person, f"{EMAIL_SUBJECT!r} to {who}")
    mentor, client = f"joe.mentor@{s.domain}", f"ben.carter@{s.domain}"
    for days, hour, who, text in EMAILS:
        out = who == "mentor"
        await s.ensure("CCommunication", EMAIL_SUBJECT, {
            "direction": "Outbound" if out else "Inbound", "sentAt": Ago(days, hour),
            "fromName": TRAINING_MENTOR if out else "Ben Carter",
            "fromAddress": mentor if out else client, "toAddresses": client if out else mentor,
            "bodyCleaned": f"<p>{text}</p>", "sourceMailbox": mentor,
        }, within={"conversationId": conversation, "snippet": text[:100]},
            of=f"{days} days ago, {'to' if out else 'from'} Ben Carter")


async def settle_badges(s: CourseSeeder, profiles: dict[str, Optional[str]]) -> None:
    """Store each prepared mentor's Record value, by the application's own rule."""
    from mentoradmin.service import check_completeness

    for m in MENTORS:
        if not profiles.get(m.name):
            continue
        record = await s.client.get("CMentorProfile", profiles[m.name])
        result = await check_completeness(s.client, record)
        if record.get("recordStatus") != result["status"]:
            s.note(f"set the Record value of {m.name} to {result['status']}")
            if s.apply:
                await s.client.update("CMentorProfile", profiles[m.name],
                                      {"recordStatus": result["status"]})
        wanted = "Incomplete" if m.name == "Nora Quinn" else "Complete"
        if result["status"] != wanted:
            print(f"  ! {m.name} reads {result['status']}, the course needs {wanted}: "
                  f"{'; '.join(result['issues'])}")


async def check_counts(s: CourseSeeder, profiles: dict[str, Optional[str]], joe: Optional[str]) -> int:
    """Read the client figures back as Mentor Administration works them out.
    Returns how many differ from what the course says."""
    from assignments.service import client_counts_for, mentor_engagement_metrics

    metrics = await mentor_engagement_metrics(s.client)
    wrong = 0
    for name, record_id in (*profiles.items(), (TRAINING_MENTOR, joe)):
        if not record_id or name not in (*EXPECTED_COUNTS, TRAINING_MENTOR):
            continue
        cap = (await s.client.get("CMentorProfile", record_id)).get("maximumClientCapacity")
        c = client_counts_for(metrics, record_id, cap)
        read = tuple(c[k] for k in ("activeClients", "maxCapacity", "availableCapacity",
                                    "assignedLast30", "lifetimeClients"))
        bad = name in EXPECTED_COUNTS and read != EXPECTED_COUNTS[name]
        wrong += bad
        print(f"  {'! ' if bad else ''}{name}: Active {read[0]}, Max {read[1]}, Available {read[2]}, "
              f"Assigned (30d) {read[3]}, Lifetime {read[4]}"
              + (f"; the course needs {EXPECTED_COUNTS[name]}" if bad else ""))
    return wrong


async def seed(client: EspoClient, users: dict[str, str], *, domain: str, apply: bool,
               now: datetime) -> tuple[int, int]:
    """Everything. Returns (exit status, changes made or still to make)."""
    s = CourseSeeder(client, domain=domain, apply=apply, now=now)
    found = await problems(s, users)
    for line in found:
        print(f"  ! {line}")
    if found and apply:
        print("\nSTOPPED before the first write: put the lines above right first.")
        return 1, 0

    profiles = await seed_mentors(s, users)
    joe = (await s.find("CMentorProfile", TRAINING_MENTOR) or {}).get("id")
    if joe:
        await s.ensure("CMentorProfile", TRAINING_MENTOR, {"lastClientAssignedDate": min(
            (c.assigned for c in COURSE_CLIENTS), key=lambda a: a.days)})
    logins = {m.name: m.login for m in MENTORS} | {TRAINING_MENTOR: "joe.mentor"}
    for c in CLIENTS:
        mentor_contact = (await s.find("Contact", c.mentor) or {}).get("id")
        await seed_client(s, c, joe if c.mentor == TRAINING_MENTOR else profiles.get(c.mentor),
                          users.get(logins[c.mentor] or ""), mentor_contact)
    await settle_badges(s, profiles)
    print()
    wrong = await check_counts(s, profiles, joe)
    print(f"\n{s.changes} change(s).")
    return (1 if apply and wrong else 0), s.changes


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="actually write")
    targets.add_env_file_argument(parser)
    args = parser.parse_args()

    base, api_key, timeout = targets.api_connection(args.env_file)
    target = targets.resolve(base)
    if target is None or target is targets.TARGETS[0]:
        print(targets.refusal(base) if target is None else
              "REFUSING: crm-test. The courses run on the Business Mentors Association's system.")
        return 2

    client = EspoClient(base, api_key, timeout)
    users = await Seeder(client, domain=target.email_domain, apply=False,
                         login_domain=target.login_domain, login_renames=target.login_renames).user_ids()
    print(f"\nThe courses' prepared records on {base}")
    print("APPLY\n" if args.apply else "DRY RUN — nothing will be written\n")
    try:
        status, _changes = await seed(client, users, domain=target.email_domain, apply=args.apply,
                                      now=datetime.now(timezone.utc))
    except (EspoError, Stop) as exc:
        print(f"\nSTOPPED: {exc}")
        return 1
    if not args.apply:
        print("Re-run with --apply.")
    return status


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
