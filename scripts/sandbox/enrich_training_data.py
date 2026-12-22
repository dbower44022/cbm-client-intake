"""Give the sandbox's showcase records data for every feature, not just structure.

``seed_training_data.py`` builds the skeleton — mentors, companies, contacts,
engagements, sessions, partners, funders. That is enough for the grids, but it
leaves half the feature surface empty: a Communications tab with no threads, a
Contributions tab with no gifts, a partner with no sessions and no referred
clients. Doug's requirement (2026-08-22) is that **each user type has at least
one record rich enough to demonstrate every feature**, so this fills the gaps on
a nominated record per domain — the "showcase" records that
``training/demo-records.md`` documents.

Deliberately concentrated rather than spread: one obviously-rich record per
domain is what a demo needs, and the thinner records around it are what makes
the rich one look normal rather than staged.

What this does NOT cover, and why:

* **Documents** — Drive uploads run as the service account, and crm-test still
  points at the PRODUCTION shared drive. Seeding documents before a sandbox
  drive exists would write training files into CBM's real Drive.
* **The Submission Admin queue** — those rows live in the app's Postgres, not
  the CRM. The realistic way to create them is to POST the public intake forms,
  which runs the whole capture pipeline; that is its own script.
* **The partner/funder Discussion pane** — app-only ``record_comment`` rows,
  reachable through the app as a signed-in user, not over the CRM API.

Idempotent by name, like the seed. Read-only unless ``--apply``.

**The dry run reports only what is left to do** (topic 142, repair R8). A
line that begins ``would`` is a change an apply would make, and the count at
the end counts those lines only; on a complete system it reads
``0 change(s).`` What is already there is still said, without ``would`` and
uncounted. For the notes and the referral credits the dry run reads the
record and compares before it reports. An apply writes exactly what it wrote
before: it does not compare, and writes every note and credit again.

**The event presenters and their biography ticks are written as the CRM
administrator** (topic 142, repair R7): the applications' role may not create
a presenter. Every other write stays under the applications' key. The
administrator sign-in is the one ``scripts/run_with_admin.py`` places in the
environment (``ESPO_ADMIN_*``), and it must be for the same CRM. Without it the
dry run says so and lists the presenters as work still to do, and an apply
skips them with the same words and exits 3.

    PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env \
      scripts/sandbox/enrich_training_data.py --env-file ~/.config/cbm-bma/bma.env [--apply]
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from core.espo import EspoClient, EspoError, is_forbidden  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import targets as sandbox_targets  # noqa: E402

from espo_admin import connect, credentials  # noqa: E402

#: The training system this run writes to (set in :func:`main`). Records below
#: are written in crm-test's terms and localised to it (``sandbox_targets.localise``).
TARGET = sandbox_targets.TARGETS[0]

CRM_FMT = "%Y-%m-%d %H:%M:%S"

#: The record each user type is demonstrated on.
#: Keep in step with training/demo-records.md.
SHOWCASE = {
    "engagement": "Brightline Bakehouse — Mentoring",
    "partner": "Cuyahoga Small Business Alliance",
    "funder": "Harrowgate Family Trust",
    "mentor": "Joe Mentor",
}

#: An email thread reads as real when it alternates and refers to itself.
#: (days ago, direction, subject, body)
THREADS: dict[str, tuple[str, tuple[tuple[int, str, str], ...]]] = {
    "engagement": (
        "Cash-flow forecast for the new oven",
        (
            (34, "Outbound", "Dana — good to meet yesterday. Attaching the template we "
                             "talked about for the 90-day forecast. Take a run at the "
                             "first month and we can look at it together."),
            (33, "Inbound", "Thanks Joe. I filled in January and February. March is the "
                            "one I am unsure about — that is when the second oven would "
                            "land and I do not know how to phase the payment."),
            (30, "Outbound", "That is exactly the right thing to be unsure about. Two "
                             "options: finance it over 24 months and keep the cash, or "
                             "pay outright and take the discount. Let us model both."),
            (16, "Inbound", "Modelled both. Financing wins if we hold three months of "
                            "payroll in reserve, which we now do. Can we go through it "
                            "at the next session?"),
            (14, "Outbound", "Yes — I have put it at the top of the agenda. Nice work."),
        ),
    ),
    "partner": (
        "Spring referral cohort",
        (
            (26, "Inbound", "We have six businesses coming out of the spring programme "
                            "who would benefit from a mentor. Shall I send the list?"),
            (25, "Outbound", "Please do. If you can include the sector and roughly what "
                             "stage they are at, we can match them faster."),
            (24, "Inbound", "Sent. Two are pre-revenue, the rest are trading."),
            (11, "Outbound", "Four are matched and the other two are in the queue. "
                             "Thank you — this is the smoothest cohort yet."),
        ),
    ),
    "funder": (
        "Renewal of the 2027 grant",
        (
            (40, "Outbound", "Attaching the impact summary for the year — 62 businesses "
                             "supported, 41 still trading at 24 months."),
            (38, "Inbound", "The board reviewed this and were impressed. We would like "
                            "to discuss renewing at the same level, possibly higher."),
            (20, "Outbound", "That is wonderful news. I have some dates for a call."),
        ),
    ),
}

#: Gifts across the lifecycle, so the Contributions tab shows more than one state.
CONTRIBUTIONS = (
    ("2026 General Operating Grant", "Grant", "Received", 25000, 250, "Check"),
    ("2027 General Operating Grant", "Grant", "Committed", 30000, 40, "Check"),
    ("Annual Dinner Sponsorship", "Sponsorship", "Received", 5000, 180, "ACH"),
    ("Spring Appeal Gift", "Donation", "Pledged", 2500, 20, "Credit Card"),
    ("Mentor Training Materials", "Donation", "Received", 1200, 300, "In-Kind"),
)

#: Published workshops, so /events and the Events tabs have content.
EVENTS = (
    (-45, "Pricing for Profit", "Online Webinar", "Virtual", "Held", True),
    (-20, "Reading Your Own Financials", "Online Webinar", "Virtual", "Held", True),
    (14, "Marketing on a Shoestring", "Online Webinar", "Virtual", "Planned", True),
    (35, "Hiring Your First Employee", "In Person Event", "In-Person", "Planned", True),
    (56, "AI Tools for Small Business", "Online Webinar", "Virtual", "Planned", True),
)

#: The event the Marketing courses register for, and how many days ahead it
#: sits on the day of the capture. :func:`add_events` dates an event once, when
#: it is made, so by 12-18-26 this one had passed and its registration was
#: closed (registration closes at the start). The nightly reset moves dates by
#: whole weeks only, so 28 days at the capture reads 20 to 28 days ahead on
#: every morning after it, and registration never closes.
UPCOMING_EVENT = "Hiring Your First Employee"
UPCOMING_EVENT_DAYS = 28

#: Staff-internal notes, so Client Administration's Notes column is not blank.
ENGAGEMENT_NOTES = {
    "Brightline Bakehouse — Mentoring": "Owner is expanding to a second site. "
                                        "Mentor asked for a finance-side co-mentor.",
    "Copperkettle Brewing — Mentoring": "Seasonal cash-flow. Check in before Q4.",
    "Halstead Print Works — Mentoring": "Assigned but not yet started — chase.",
    "Nightjar Studios — Mentoring": "On hold at the client's request until the new year.",
    "Whitmore Automotive — Mentoring": "Unresponsive since spring. Consider closing.",
}

#: Engagements credited to a partner, which is what the Referred Clients tab reads.
REFERRALS = {
    "Ashgrove Cabinetry — Mentoring": "Cuyahoga Small Business Alliance",
    "Riverbend Cycles — Mentoring": "Cuyahoga Small Business Alliance",
    "Salt & Sable Catering — Mentoring": "Northgate Chamber of Commerce",
}

#: Presenters, partners, funders and topics on the seeded events (10-11-26), so
#: an event opened in a demo shows every relationship and the Events tab on the
#: partner and funder showcase records has rows with counts. Presenters are
#: added through the application's own ``events.service.add_presenter`` so a
#: mentor's biography, title and photo are the COPIES a real add makes
#: (``prds/events/CBM_Events_Presenters_Design.md``, F4-5/F4-6). A presenter
#: named as a string is an existing Contact; a dict is a guest the editor
#: would create — a ``Presenter``-typed Contact, reused on the next run.
#: Topics ride here too: the nightly reset empties ``CEvent.topics`` (the
#: column is rebuilt from files, the rows from the snapshot), so they have to
#: be seeded and re-baselined like everything else.
#: (event, presenters, partners, funders, topics)
GUEST_PRESENTER = {
    "firstName": "Lena", "lastName": "Okafor",
    "email": "lena.okafor@sandbox.cbmentors.org",
    "title": "Founder", "company": "Okafor Growth Studio",
}
EVENT_SHOWCASE: tuple[tuple[str, tuple, tuple[str, ...], tuple[str, ...], tuple[str, ...]], ...] = (
    ("Hiring Your First Employee",
     ("Joe Mentor", "Terrence Boyd"),
     ("Cuyahoga Small Business Alliance",),
     ("Harrowgate Family Trust",),
     ("Leadership & People", "Operations")),
    ("Pricing for Profit",
     ("Matt Mentor",),
     ("Northgate Chamber of Commerce",),
     ("Harrowgate Family Trust",),
     ("Finance & Accounting",)),
    ("Marketing on a Shoestring",
     (GUEST_PRESENTER,),
     ("Cuyahoga Small Business Alliance",),
     ("Blue Heron Foundation",),
     ("Marketing & Sales",)),
    ("Reading Your Own Financials", (), (), (),
     ("Finance & Accounting", "Business Fundamentals")),
    ("AI Tools for Small Business", (), (), (),
     ("Technology & Digital",)),
)


def same_text(current, expected) -> bool:
    """Whether the CRM's value says what we would write, compared as a reader
    would: an empty value reads back as null, and line endings and trailing
    space are changed by the CRM (the rule of ``core.receipts._same``)."""
    def key(value) -> str:
        return "" if value is None else str(value).replace("\r\n", "\n").replace("\r", "\n").rstrip()
    return key(current) == key(expected)


#: Said once, by a dry run and by an apply, when presenter work is left and the
#: administrator sign-in is not in the environment.
NEEDS_ADMIN = ("the event presenters and their biography ticks need the CRM "
               "administrator sign-in, because the applications' key may not create a "
               "presenter: run this script through scripts/run_with_admin.py")


class Enricher:
    def __init__(self, client: EspoClient, *, apply: bool, admin=None) -> None:
        self.client = client
        self.apply = apply
        #: The administrator's client, for the presenters and their ticks only.
        self.admin = admin
        self.did: list[str] = []
        #: Presenter work an apply skipped for want of the administrator sign-in.
        self.skipped: list[str] = []
        self._said_needs_admin = False

    def needs_admin(self) -> None:
        """Say once that the presenter part needs the administrator sign-in."""
        if not self._said_needs_admin:
            self._said_needs_admin = True
            print(f"  ! {NEEDS_ADMIN}")

    async def admin_part(self, message: str) -> bool:
        """Report one piece of presenter work; True when it is to be written now.
        Without the administrator a dry run lists it as work still to do and an
        apply skips it (listed, uncounted, and the run ends non-zero)."""
        if self.admin is None:
            self.needs_admin()
            if self.apply:
                self.skipped.append(message)
                print(f"  skipped: {message}")
                return False
        await self.note(message)
        return self.apply

    async def by_name(self, entity: str, name: str) -> dict | None:
        data = await self.client.list(
            entity, select="id,name", max_size=1,
            where=[{"type": "equals", "attribute": "name", "value": name}],
        )
        rows = data.get("list", [])
        return rows[0] if rows else None

    async def note(self, message: str) -> None:
        """A change: made by an apply, or that a dry run would make. Counted."""
        self.did.append(message)
        print(f"  {'' if self.apply else 'would '}{message}")

    def say(self, message: str) -> None:
        """Something already as it should be. Printed, never counted."""
        print(f"  {message}")

    async def holds(self, entity: str, record_id: str, values: dict) -> bool:
        """Whether the record already holds ``values``, read from the CRM.
        Only a dry run asks. A record that cannot be read does not hold them:
        when in doubt the dry run reports work, never "nothing left"."""
        try:
            current = await self.client.get(entity, record_id, select=",".join(values))
        except EspoError:
            return False
        return all(same_text(current.get(k), v) for k, v in values.items())


async def add_threads(e: Enricher, now: datetime) -> None:
    """Conversations + messages, related to the parent record and its contact.

    The parent link is a RELATIONSHIP on CConversation (``engagements`` /
    ``partnerProfiles`` / ``sponsorProfiles``), not a field — it has to be
    related after the create, the same way ``comms/crm.py`` does it.
    """
    targets = {
        "engagement": ("CEngagement", "engagements"),
        "partner": ("CPartnerProfile", "partnerProfiles"),
        "funder": ("CSponsorProfile", "sponsorProfiles"),
    }
    for key, (entity, link) in targets.items():
        parent = await e.by_name(entity, SHOWCASE[key])
        if not parent:
            await e.note(f"! no {key} record {SHOWCASE[key]!r} — skipped")
            continue
        subject, messages = THREADS[key]
        # Idempotency has to count MESSAGES, not just the conversation: a run
        # that died partway (the CRM rejects a snippet over 100 chars) leaves a
        # conversation with no messages, and a conversation-level skip would
        # leave the showcase record with an empty thread forever.
        existing = await e.by_name("CConversation", subject)
        have = 0
        if existing:
            have = int((await e.client.list(
                "CCommunication", max_size=1, select="id",
                where=[{"type": "equals", "attribute": "conversationId",
                        "value": existing["id"]}],
            )).get("total") or 0)
        if have >= len(messages):
            e.say(f"thread on {SHOWCASE[key]} already complete ({have} messages)")
            continue
        await e.note(
            f"add thread {subject!r} to {SHOWCASE[key]} "
            f"({len(messages) - have} of {len(messages)} messages missing)"
        )
        if not e.apply:
            continue
        first = now - timedelta(days=messages[0][0])
        last = now - timedelta(days=messages[-1][0])
        if existing:
            conv = existing
            await e.client.update("CConversation", conv["id"], {
                "messageCount": len(messages),
                "firstMessageAt": first.strftime(CRM_FMT),
                "lastMessageAt": last.strftime(CRM_FMT),
            })
        else:
            conv = await e.client.create("CConversation", {
                "name": subject[:250],
                "conversationStatus": "Open",
                "firstMessageAt": first.strftime(CRM_FMT),
                "lastMessageAt": last.strftime(CRM_FMT),
                "messageCount": len(messages),
            })
            await e.client.relate("CConversation", conv["id"], link, parent["id"])
        for days, direction, body in messages[have:]:
            sent = (now - timedelta(days=days)).replace(
                hour=14, minute=0, second=0, microsecond=0
            )
            outbound = direction == "Outbound"
            await e.client.create("CCommunication", sandbox_targets.localise({
                "name": subject[:250],
                "conversationId": conv["id"],
                "direction": direction,
                "sentAt": sent.strftime(CRM_FMT),
                "fromName": "Joe Mentor" if outbound else "Sandbox Contact",
                "fromAddress": ("joe.mentor@sandbox.cbmentors.org" if outbound
                                else "contact@sandbox.cbmentors.org"),
                "toAddresses": ("contact@sandbox.cbmentors.org" if outbound
                                else "joe.mentor@sandbox.cbmentors.org"),
                "bodyCleaned": f"<p>{body}</p>",
                "snippet": body[:100],
                "sourceMailbox": "joe.mentor@sandbox.cbmentors.org",
            }, TARGET))


async def add_domain_sessions(e: Enricher, now: datetime) -> None:
    """Partner and funder meetings — those two tools' Sessions tabs are empty
    because the seed only ever parented sessions to engagements."""
    for key, entity, link_field, session_type in (
        ("partner", "CPartnerProfile", "partnerSessionId", "Partner Session"),
        ("funder", "CSponsorProfile", "sponsorProfileId", "Sponsor Session"),
    ):
        parent = await e.by_name(entity, SHOWCASE[key])
        if not parent:
            await e.note(f"! no {key} record — sessions skipped")
            continue
        # Count, don't match by name: the name embeds a date derived from
        # "now", so a re-run on a later day would duplicate the whole set.
        already = int((await e.client.list(
            "CSession", max_size=1, select="id",
            where=[{"type": "equals", "attribute": link_field.removesuffix("Id") + "Id",
                    "value": parent["id"]}],
        )).get("total") or 0)
        if already >= 4:
            e.say(f"{key} already has {already} sessions")
            continue
        for n in range(4 - already):
            start = (now - timedelta(days=45 * (n + 1 + already))).replace(
                hour=15, minute=0, second=0, microsecond=0
            )
            name = f"{start:%Y-%m-%d} - {SHOWCASE[key]}"
            if await e.by_name("CSession", name):
                continue
            await e.note(f"add {key} session {name}")
            if not e.apply:
                continue
            await e.client.create("CSession", {
                "name": name,
                "dateStart": start.strftime(CRM_FMT),
                "dateEnd": (start + timedelta(hours=1)).strftime(CRM_FMT),
                "status": "Completed",
                "sessionType": session_type,
                link_field: parent["id"],
                "sessionNotes": "Quarterly review of the relationship and the "
                                "coming period. Sandbox training content.",
                "nextSteps": "Confirm dates for the next cohort.",
            })


async def add_contributions(e: Enricher, now: datetime) -> None:
    funder = await e.by_name("CSponsorProfile", SHOWCASE["funder"])
    if not funder:
        await e.note("! no funder record — contributions skipped")
        return
    for name, kind, status, amount, days_ago, gift in CONTRIBUTIONS:
        if await e.by_name("CContribution", name):
            continue
        await e.note(f"add contribution {name} ({status}, ${amount:,})")
        if not e.apply:
            continue
        when = (now - timedelta(days=days_ago)).strftime("%Y-%m-%d")
        payload = {
            "name": name,
            "contributionType": kind,
            "status": status,
            "giftType": gift,
            "amount": amount,
            # A currency amount without its companion currency 400s the create.
            "amountCurrency": "USD",
            "sponsorProfileId": funder["id"],
            "description": "Sandbox training data.",
        }
        if status == "Received":
            payload["receivedDate"] = when
        elif status in ("Committed", "Pledged"):
            payload["commitmentDate"] = when
        await e.client.create("CContribution", payload)


async def add_events(e: Enricher, now: datetime) -> None:
    for offset, name, kind, fmt, status, published in EVENTS:
        if await e.by_name("CEvent", name):
            continue
        await e.note(f"add event {name} ({status})")
        if not e.apply:
            continue
        start = (now + timedelta(days=offset)).replace(
            hour=17, minute=0, second=0, microsecond=0
        )
        await e.client.create("CEvent", {
            "name": name,
            "dateStart": start.strftime(CRM_FMT),
            "dateEnd": (start + timedelta(hours=1)).strftime(CRM_FMT),
            "format": fmt,
            "eventType": kind,
            "status": status,
            "publishToWebsite": published,
            "eventOverview": f"<p>A practical session on {name.lower()}. "
                             f"Sandbox training content.</p>",
            "description": "Sandbox training data.",
        })


def upcoming_event_start(now: datetime) -> datetime:
    """:data:`UPCOMING_EVENT_DAYS` ahead at 17:00 UTC, as :func:`add_events`."""
    return (now + timedelta(days=UPCOMING_EVENT_DAYS)).replace(
        hour=17, minute=0, second=0, microsecond=0)


async def refresh_upcoming_event(e: Enricher, now: datetime) -> None:
    """Move :data:`UPCOMING_EVENT` ahead again, as the general seeder's
    ``refresh_upcoming_sessions`` does for sessions. Only its start, its end
    (the same length as before) and a registration closing time that would shut
    it early are written. One within a day of its target is left alone. The
    other events keep their dates."""
    found = await e.by_name("CEvent", UPCOMING_EVENT)
    if not found:
        return      # add_events has just made it, or will, at its own date
    row = await e.client.get("CEvent", found["id"],
                             select="dateStart,dateEnd,registrationCloses")

    def stamp(value) -> datetime | None:
        return datetime.strptime(value, CRM_FMT).replace(tzinfo=timezone.utc) if value else None

    target, start, end = upcoming_event_start(now), stamp(row.get("dateStart")), stamp(row.get("dateEnd"))
    if start and abs(start - target) <= timedelta(days=1):
        e.say(f"{UPCOMING_EVENT} is {row['dateStart']}: still ahead")
        return
    length = end - start if start and end and end > start else timedelta(hours=1)
    values = {"dateStart": target.strftime(CRM_FMT), "dateEnd": (target + length).strftime(CRM_FMT)}
    if row.get("registrationCloses"):
        values["registrationCloses"] = None     # it then closes at the start
    await e.note(f"move {UPCOMING_EVENT} from {row.get('dateStart') or 'no date'} to "
                 f"{values['dateStart']} ({UPCOMING_EVENT_DAYS} days ahead)")
    if e.apply:
        await e.client.update("CEvent", found["id"], values)


async def add_event_showcase(e: Enricher) -> None:
    """Presenters, sponsorship links, the biographies switch and topics.

    Every part is feature-detected the way the application detects it, so on
    a CRM without the presenter entity, a sponsorship link or the topics field
    the part is reported and skipped rather than failed — this script must
    keep working on the day the sandbox is rebuilt from an older standard.
    Never removes anything: a link the record already holds is kept, which is
    what lets ``deepen_showcase_records.py`` relate the funder as well.
    """
    from events import config as ecfg
    from events import service as events_service

    # Presenters are read and written by the administrator when the run has
    # its sign-in; without it they are read under the applications' key, which
    # may read them, so a dry run can still say what is left.
    presenter_client = e.admin or e.client
    presenters_ok = await events_service.presenters_available(e.client)
    links = {l.name: l for l in await events_service.live_sponsor_links(e.client)}
    fields = await e.client.metadata(f"entityDefs.{ecfg.EVENT}.fields") or {}
    topics_ok = ecfg.TOPICS_FIELD in fields
    bios_ok = ecfg.SHOW_BIOS_FIELD in fields
    topic_options = (await e.client.metadata_enum_options(ecfg.EVENT, ecfg.TOPICS_FIELD)
                     or []) if topics_ok else []
    for what, ok in (("presenters", presenters_ok),
                     ("partner link", "partnerProfiles" in links),
                     ("funder link", "sponsorProfiles" in links),
                     ("topics", topics_ok), ("biographies switch", bios_ok)):
        if not ok:
            await e.note(f"! this CRM has no {what} — that part is skipped")

    for name, presenters, partners, funders, topics in EVENT_SHOWCASE:
        event = await e.by_name("CEvent", name)
        if not event:
            await e.note(f"! no event {name!r} — skipped")
            continue
        event_id = event["id"]

        if presenters_ok and presenters:
            have = {r.get("contactId") for r in await events_service.list_presenters(
                presenter_client, event_id)}
            for who in presenters:
                if isinstance(who, dict):
                    label = f"{who['firstName']} {who['lastName']} (guest)"
                    contact = await e.client.find_one(
                        "Contact", "emailAddress", who["email"])
                    kwargs = {"new": who} if not contact else {"contact_id": contact["id"]}
                else:
                    label = who
                    contact = await e.by_name("Contact", who)
                    if not contact:
                        await e.note(f"! no contact {who!r} for {name} — skipped")
                        continue
                    kwargs = {"contact_id": contact["id"]}
                if contact and contact["id"] in have:
                    continue
                if await e.admin_part(f"add presenter {label} to {name}"):
                    try:
                        await events_service.add_presenter(e.admin, event_id, **kwargs)
                    except events_service.DuplicatePresenter:
                        pass
                    except EspoError as exc:
                        # The applications' CRM key reads presenters but may not
                        # create one (the roles standard: Event Administration adds
                        # them as the signed-in user). Report it and go on, so the
                        # links, topics, notes and referrals after it still land.
                        if not is_forbidden(exc):
                            raise
                        await e.note(f"! presenters refused to the administrator sign-in "
                                     f"({exc}) — add them in Event Administration")
                        presenters_ok = False
                        break

        for link_name, wanted, entity in (("partnerProfiles", partners, "CPartnerProfile"),
                                          ("sponsorProfiles", funders, "CSponsorProfile")):
            if link_name not in links or not wanted:
                continue
            current = await e.client.list_related(
                "CEvent", event_id, link_name, select="id", max_size=200)
            have_ids = {r["id"] for r in current.get("list", []) if r.get("id")}
            for record_name in wanted:
                record = await e.by_name(entity, record_name)
                if not record:
                    await e.note(f"! no {entity} {record_name!r} — skipped")
                    continue
                if record["id"] in have_ids:
                    continue
                await e.note(f"relate {name} .{link_name} -> {record_name}")
                if e.apply:
                    await e.client.relate("CEvent", event_id, link_name, record["id"])

        changes: dict = {}
        row = await e.client.get(
            "CEvent", event_id,
            select=",".join(f for f, ok in ((ecfg.TOPICS_FIELD, topics_ok),
                                            (ecfg.SHOW_BIOS_FIELD, bios_ok)) if ok) or "id",
        ) or {}
        if topics_ok and topics:
            valid = [t for t in topics if t in topic_options]
            for t in topics:
                if t not in topic_options:
                    await e.note(f"! topic {t!r} is not a live option — dropped")
            if valid and set(row.get(ecfg.TOPICS_FIELD) or []) != set(valid):
                changes[ecfg.TOPICS_FIELD] = valid
        if changes:
            await e.note(f"set {', '.join(sorted(changes))} on {name}")
            if e.apply:
                await e.client.update("CEvent", event_id, changes)
        # The biographies tick is part of the presenter work, so it is written
        # by the administrator, in its own update after the topics.
        if bios_ok and presenters and presenters_ok and not row.get(ecfg.SHOW_BIOS_FIELD):
            if await e.admin_part(f"set {ecfg.SHOW_BIOS_FIELD} on {name}"):
                await e.admin.update("CEvent", event_id, {ecfg.SHOW_BIOS_FIELD: True})


async def add_notes_and_referrals(e: Enricher) -> None:
    for engagement_name, note in ENGAGEMENT_NOTES.items():
        record = await e.by_name("CEngagement", engagement_name)
        if not record:
            continue
        if not e.apply and await e.holds("CEngagement", record["id"], {"description": note}):
            continue
        await e.note(f"note on {engagement_name}")
        if e.apply:
            await e.client.update("CEngagement", record["id"], {"description": note})

    for engagement_name, partner_name in REFERRALS.items():
        engagement = await e.by_name("CEngagement", engagement_name)
        partner = await e.by_name("CPartnerProfile", partner_name)
        if not (engagement and partner):
            continue
        if not e.apply and await e.holds(
                "CEngagement", engagement["id"], {"referringPartnerId": partner["id"]}):
            continue
        await e.note(f"credit {engagement_name} to {partner_name}")
        if e.apply:
            await e.client.update(
                "CEngagement", engagement["id"], {"referringPartnerId": partner["id"]}
            )


#: The Ambassador Program on the showcase mentor (prds/Ambassador Program/
#: ambassador-program-prd.md): one of each thing the screens show. Keyed by
#: the reference each record carries, so a re-run never duplicates one.
AMBASSADOR_REFERRAL = ("Rita", "Referral", "rita.referral@sandbox.cbmentors.org", "Lakeview Florist")


async def add_ambassador_activity(e: Enricher, now: datetime) -> None:
    """Joe Mentor's ambassador reports: a shared post, a partner contact with
    its Ambassador Contact session, an event with an open follow-up (the review
    list's demo row) and a referred potential client, credited to him.
    Skipped on a CRM without the Ambassador Activity record type."""
    try:
        fields = await e.client.metadata("entityDefs.CAmbassadorActivity.fields")
    except EspoError:
        fields = None
    if not (isinstance(fields, dict) and fields):
        await e.note("! no Ambassador Activity record type — ambassador reports skipped")
        return
    mentor = await e.client.list("CMentorProfile", max_size=1, select="id,name,assignedUsersIds",
                                 where=[{"type": "equals", "attribute": "name",
                                         "value": SHOWCASE["mentor"]}])
    mentor = (mentor.get("list") or [None])[0]
    if not mentor:
        await e.note("! no showcase mentor — ambassador reports skipped")
        return
    users = list(mentor.get("assignedUsersIds") or [])
    partner = await e.client.list("CPartnerProfile", max_size=1,
                                  select="id,name,primaryPartnercontactId,assignedUsersIds,teamsIds",
                                  where=[{"type": "equals", "attribute": "name",
                                          "value": SHOWCASE["partner"]}])
    partner = (partner.get("list") or [None])[0]

    def day(n: int) -> str:
        return (now - timedelta(days=n)).strftime("%Y-%m-%d")

    async def exists(ref: str) -> bool:
        got = await e.client.list("CAmbassadorActivity", max_size=1, select="id",
                                  where=[{"type": "equals", "attribute": "submissionReference",
                                          "value": ref}])
        return bool(got.get("list"))

    async def report(ref: str, values: dict) -> str | None:
        if await exists(ref):
            e.say(f"ambassador report {ref} already there")
            return None
        await e.note(f"add ambassador report {ref}: {values['activityType']}")
        if not e.apply:
            return None
        body = {"name": f"{values['activityType']} — {mentor['name']} — {values['activityDate']}",
                "mentorProfileId": mentor["id"], "assignedUsersIds": users,
                "submissionReference": ref, "followUpDone": False,
                "receivedAt": f"{values['activityDate']} 15:00:00", **values}
        return (await e.client.create("CAmbassadorActivity", body))["id"]

    await report("AMB-SEED0001", {"activityDate": day(20), "activityType": "Liked or shared a post",
                                  "matchStatus": "No contact"})

    if partner and partner.get("primaryPartnercontactId"):
        contact = await e.client.get("Contact", partner["primaryPartnercontactId"], select="id,name")
        rid = await report("AMB-SEED0002", {
            "activityDate": day(12), "activityType": "Made a community introduction",
            "personKind": "Existing organization", "enteredName": contact.get("name"),
            "contactId": contact["id"], "matchStatus": "Matched",
            "note": "Introduced them to the county's new small-business grant officer.",
            "routedTo": f"Ambassador contact session on partner {partner['name']}"})
        if rid:
            await e.client.create("CSession", {
                "name": f"Ambassador contact by {mentor['name']}",
                "sessionType": "Ambassador Contact", "status": "Completed",
                "dateStart": f"{day(12)} 12:00:00", "dateEnd": f"{day(12)} 12:30:00",
                "sessionNotes": "<p>Made a community introduction — reported by "
                                f"{mentor['name']}, an ambassador.</p>",
                "partnerSessionId": partner["id"],
                "assignedUsersIds": list(partner.get("assignedUsersIds") or []),
                "teamsIds": list(partner.get("teamsIds") or [])})
    else:
        await e.note("! no showcase partner contact — the partner report skipped")

    await report("AMB-SEED0003", {
        "activityDate": day(5), "activityType": "Represented us at an event",
        "personKind": "Someone else", "enteredName": "Marcus Hale",
        "enteredOrganization": "Westside Makers Fair", "matchStatus": "Not matched",
        "followUpRequested": True,
        "note": "The fair's organiser would like a mentor to run a table at the spring fair."})

    first, last, email, org = (sandbox_targets.localise(v, TARGET) for v in AMBASSADOR_REFERRAL)
    if await exists("AMB-SEED0004"):
        e.say("ambassador report AMB-SEED0004 already there")
        return
    await e.note(f"add referred contact {first} {last} and report AMB-SEED0004")
    if not e.apply:
        return
    company = await e.by_name("Account", org)
    company_id = company["id"] if company else (await e.client.create(
        "Account", {"name": org, "assignedUsersIds": users}))["id"]
    found = await e.client.find_one("Contact", "emailAddress", email, select="id")
    contact_id = found["id"] if found else (await e.client.create("Contact", {
        "firstName": first, "lastName": last, "emailAddress": email, "accountId": company_id,
        "cContactType": ["Prospect"], "cReferredById": mentor["id"],
        "assignedUsersIds": users}))["id"]
    await report("AMB-SEED0004", {
        "activityDate": day(2), "activityType": "Referred someone",
        "personKind": "Potential client", "enteredName": f"{first} {last}",
        "enteredEmail": email, "enteredOrganization": org, "contactId": contact_id,
        "companyId": company_id, "matchStatus": "Created", "referralOutcome": "Not yet",
        "marketingAgreed": True,
        "note": "Opening a second shop next spring and wants help with the lease."})


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="actually write")
    sandbox_targets.add_env_file_argument(parser)
    args = parser.parse_args()

    global TARGET
    base, api_key, timeout = sandbox_targets.api_connection(args.env_file)
    target = sandbox_targets.resolve(base)
    if target is None:
        print(sandbox_targets.refusal(base))
        return 2
    TARGET = target
    sandbox_targets.localise_names(globals(), ("GUEST_PRESENTER", "EVENT_SHOWCASE"), target)

    admin = None
    admin_env = dict(os.environ)
    admin_base = credentials(admin_env)[0]
    if all(credentials(admin_env)):
        # Same CRM, or nothing: a stale export must never send the presenters
        # to another system. Checked before the sign-in.
        if sandbox_targets.resolve(admin_base) is not target:
            print(f"REFUSING: the administrator sign-in in the environment is for "
                  f"{admin_base!r}, not {base!r}.")
            return 2
        admin, me = await connect(admin_env)
        if me.get("type") != "admin":
            print("REFUSING: the administrator sign-in in the environment is not an "
                  "Admin-type account.")
            return 2

    client = EspoClient(base, api_key, timeout)
    e = Enricher(client, apply=args.apply, admin=admin)
    now = datetime.now(timezone.utc)

    print(f"\nEnriching {base}")
    print("APPLY\n" if args.apply else "DRY RUN — nothing will be written\n")
    try:
        await add_threads(e, now)
        await add_domain_sessions(e, now)
        await add_contributions(e, now)
        await add_events(e, now)
        await refresh_upcoming_event(e, now)
        await add_event_showcase(e)
        await add_notes_and_referrals(e)
        await add_ambassador_activity(e, now)
    except EspoError as exc:
        print(f"\nSTOPPED: {exc}")
        return 1

    print(f"\n{len(e.did)} change(s).")
    if e.skipped:
        print(f"NOT DONE: {len(e.skipped)} piece(s) of presenter work were skipped. "
              f"{NEEDS_ADMIN[0].upper()}{NEEDS_ADMIN[1:]}.")
        return 3
    if not args.apply:
        print("Re-run with --apply.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
