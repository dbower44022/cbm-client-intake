"""A local copy of Edit list with the builder: any field, "all of" and "any of" (#141, task 4).

Serves the real Marketing Management page and answers the Lists tab with the
REAL list code (``campaigns/lists_router.py``, ``campaigns/audience.py``,
``campaigns/list_fields.py``, ``campaigns/audience_sql.py``), over an invented
CRM description and invented records. The queries the engine writes run on an
in-memory SQLite database laid out as the CRM's, the one the engine's tests
use (``tests/test_campaign_list_engine.py``). So the counts, the sentences,
the refusals and what is saved are the application's own. No CRM, no sign-in,
no saved file: nothing here touches a live system, and everything is
forgotten when it stops.

Start it (from the repository root)::

    uv run python scripts/dev/list_builder_preview.py

It prints its links; ``/lists-preview`` lists them too. On any link:

- ``?query=off``  the switch "Campaign list query" off: today's panel
- ``?query=on``   on again (the default)
- ``?ui=off`` / ``?ui=on``  the shared look and pop-ups off or on

Reading the CRM's description is made as slow as it is on a real system: each
first read takes 120 thousandths of a second and is remembered for a minute.
So the first count after a pause takes several seconds, as the tester saw,
and the next ones are quick. ``--fast`` leaves that out. Each request the
Lists tab makes is printed with its time and its number of reads.
"""
from __future__ import annotations

import argparse
import asyncio
import copy
import importlib.util
import random
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse  # noqa: E402

import campaigns.lists_router as lists_mod  # noqa: E402
import tests.test_campaign_list_engine as engine_tests  # noqa: E402
from core import crm_db  # noqa: E402
from core.espo import arm_metadata_cache  # noqa: E402
from tests.test_campaign_lists import FakeListStore, ListCrm  # noqa: E402

_spec = importlib.util.spec_from_file_location("grid_marketing_preview", Path(__file__).with_name("grid_marketing_preview.py"))
mk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mk)

PORT = 9053
API = "/campaigns/api"
FLAGS = {"query": True, "slow": True}
READ_SECONDS, REMEMBERED_SECONDS = 0.12, 60

# --- the invented CRM's description ----------------------------------------------
INDUSTRY = ["", "Construction", "Food and drink", "Health care", "Home services", "Manufacturing", "Personal care",
            "Professional services", "Real estate", "Retail", "Technology", "Transport", "Arts and recreation",
            "Education", "Other"]
CITIES = [("Cleveland", "44113"), ("Lakewood", "44107"), ("Parma", "44129"), ("Euclid", "44123"),
          ("Rocky River", "44116"), ("Shaker Heights", "44120")]
ENTITIES: dict[str, dict] = {}
WORDS: dict[str, dict] = {"Global": {"scopeNames": {}}}


def record(entity: str, label: str, fields: list[tuple], links: list[tuple]) -> None:
    """``fields``: (name, label, type[, options]). ``links``: (name, label, type, record, foreign[, joining table]).
    A link to one record is also a field, as in the CRM."""
    # "Created by", "Modified by" and "Assigned user" are on every record of the CRM.
    fields = [*fields, ("createdAt", "Created At", "datetime"), ("modifiedAt", "Modified At", "datetime")]
    links = [*links, ("createdBy", "Created By", "belongsTo", "User", None), ("assignedUser", "Assigned User", "belongsTo", "User", None)]
    f, l, fw, lw = {"name": {"type": "varchar"}}, {}, {"name": "Name"}, {}
    for name, words, kind, *options in fields:
        f[name] = {"type": kind, **({"options": options[0]} if options else {})}
        fw[name] = words
    for name, words, kind, target, foreign, *relation in links:
        l[name] = {"type": kind, "entity": target, **({"foreign": foreign} if foreign else {}),
                   **({"relationName": relation[0]} if relation else {})}
        lw[name] = words
        if kind == "belongsTo":
            f.setdefault(name, {"type": "link"})
            fw.setdefault(name, words)
    ENTITIES[entity] = {"fields": f, "links": l}
    WORDS[entity] = {"fields": fw, "links": lw}
    WORDS["Global"]["scopeNames"][entity] = label


record("CProspect", "Lead", [
    ("businessName", "Business Name", "varchar"), ("firstName", "First Name", "varchar"), ("lastName", "Last Name", "varchar"),
    ("leadStatus", "Lead Status", "enum", ["", "Unqualified", "Qualified", "Disqualified", "Converted"]),
    ("leadSource", "Lead Source", "enum", ["", "State filing", "List", "Partner file", "Website"]),
    ("industry", "Industry", "enum", INDUSTRY), ("qualificationLevel", "Qualification Level", "enum", ["", "Identified", "Contactable", "Referred"]),
    ("email", "Email", "email"), ("phone", "Phone", "phone"), ("website", "Website", "url"),
    ("mailingAddressStreet", "Mailing Address Street", "varchar"), ("mailingAddressCity", "Mailing Address City", "varchar"),
    ("mailingAddressPostalCode", "Mailing Address Postal Code", "varchar"), ("importBatch", "Import Batch", "varchar"),
    ("qualifiedAt", "Qualified At", "datetime"), ("sideExit", "Side Exit", "enum", ["", "Duplicate", "Stale", "Already known"]),
    ("fitScore", "Fit Score", "int"), ("isHomeBased", "Home Based", "bool"), ("notes", "Notes", "text"),
    ("addressStatus", "Address Status", "enum", ["", "Usable", "Dead"]),
], [("promotedCompany", "Promoted Company", "belongsTo", "Account", "cProspects"),
    ("promotedContact", "Promoted Contact", "belongsTo", "Contact", "cProspects"),
    ("touches", "Outreach Touches", "hasMany", "COutreachTouch", "prospect")])
record("Contact", "Contact", [
    ("firstName", "First Name", "varchar"), ("lastName", "Last Name", "varchar"), ("emailAddress", "Email", "email"),
    ("phoneNumber", "Phone", "phone"), ("description", "Description", "text"),
    ("cContactType", "Contact Type", "multiEnum", ["Client", "Mentor", "Member", "Partner", "Sponsor", "Prospect", "Presenter"]),
    ("cFunnelStage", "Funnel Stage", "enum", ["", "Prospect", "Engaged", "Opportunity"]), ("cMarketingOptIn", "Marketing Opt-In", "bool"),
    ("cSmsOptIn", "SMS Opt-In", "bool"), ("cHowDidYouHear", "How Did You Hear", "enum", ["", "Friend", "Library", "Web search", "Event"]),
    ("addressCity", "Address City", "varchar"), ("addressPostalCode", "Address Postal Code", "varchar"),
], [("account", "Company", "belongsTo", "Account", "contacts"),
    ("cEngagements", "Engagements", "hasMany", "CEngagement", "engagementContacts", "cEngagementContact"),
    ("cSessions", "Sessions Attended", "hasMany", "CSession", "sessionAttendees", "cSessionContact"),
    ("cEventRegistrations", "Event Registrations", "hasMany", "CEventRegistration", "contact"),
    ("cProspects", "Leads", "hasMany", "CProspect", "promotedContact")])
record("Account", "Company", [
    ("website", "Website", "url"), ("cCompanyType", "Company Type", "multiEnum", ["Client", "Sponsor", "Partner", "Other", "Prospect"]),
    ("cIndustrySector", "Industry Sector", "enum", INDUSTRY), ("cSponsorshipLevel", "Sponsorship Level", "enum", ["", "Gold", "Silver", "Bronze"]),
    ("cSponsorshipRenewalDate", "Sponsorship Renewal Date", "date"), ("billingAddressCity", "Billing Address City", "varchar"),
    ("billingAddressPostalCode", "Billing Address Postal Code", "varchar"), ("cYearFounded", "Year Founded", "int"),
], [("contacts", "Contacts", "hasMany", "Contact", "account"),
    ("cClientProfile", "Client Profile", "belongsTo", "CClientProfile", "linkedCompany"),
    ("cProspects", "Leads", "hasMany", "CProspect", "promotedCompany"),
    ("cPartnerProfiles", "Partner Profiles", "hasMany", "CPartnerProfile", "partnerCompany"),
    ("cSponsorProfiles", "Funder Profiles", "hasMany", "CSponsorProfile", "sponsorCompany"),
    # As the CRM answers a label typed with an apostrophe (#168).
    ("cContactCompanies", "People&#039;s company entries", "hasMany", "CContactCompany", "company")])
record("CContactCompany", "Person&#039;s Company", [("role", "Role", "varchar")],
       [("company", "Company", "belongsTo", "Account", "cContactCompanies")])
record("CEngagement", "Engagement", [
    ("engagementStatus", "Engagement Status", "enum", ["", "Submitted", "Pending Acceptance", "Assigned", "Active", "On-Hold", "Completed", "Abandoned"]),
    ("engagementStartDate", "Engagement Start Date", "date"), ("closeDate", "Close Date", "date"),
    ("closeReason", "Close Reason", "enum", ["", "Goals met", "No response", "Moved away"]),
    ("mentoringFocusAreas", "Mentoring Focus Areas", "multiEnum", ["Business plan", "Cash flow", "Hiring", "Marketing", "Pricing", "Legal"]),
], [("engagementClient", "Client Profile", "belongsTo", "CClientProfile", "engagements"),
    ("mentorProfile", "Mentor", "belongsTo", "CMentorProfile", "engagements"),
    ("referringPartner", "Referring Partner", "belongsTo", "CPartnerProfile", "referredEngagements"),
    ("outreachCampaign", "Outreach Campaign", "belongsTo", "COutreachCampaign", "engagements"),
    ("primaryEngagementContact", "Primary Contact", "belongsTo", "Contact", None),
    ("engagementContacts", "Client Contacts", "hasMany", "Contact", "cEngagements", "cEngagementContact"),
    ("sessions", "Sessions", "hasMany", "CSession", "engagement")])
record("CClientProfile", "Client Profile", [
    ("industrySector", "Industry Sector", "enum", INDUSTRY),
    ("annualRevenueRange", "Annual Revenue Range", "enum", ["", "Not started", "Under $50,000", "$50,000 to $250,000", "Over $250,000"]),
    ("numberOfEmployees", "Number of Employees", "int"), ("isHomeBased", "Home Based", "bool"), ("businessStartDate", "Business Start Date", "date"),
], [("linkedCompany", "Company", "hasOne", "Account", "cClientProfile"), ("engagements", "Engagements", "hasMany", "CEngagement", "engagementClient")])
record("CPartnerProfile", "Partner Profile", [
    ("partnershipStatus", "Partnership Status", "enum", ["", "Candidate", "Active", "Lapsed"]),
    ("partnershipType", "Partnership Type", "enum", ["", "Library", "Chamber", "Bank", "School"]),
    ("partnershipStartDate", "Partnership Start Date", "date"), ("lastContacted", "Last Contacted", "date"),
], [("partnerCompany", "Company", "belongsTo", "Account", "cPartnerProfiles"), ("partnerManager", "Partner Manager", "belongsTo", "CMentorProfile", None),
    ("referredEngagements", "Referred Engagements", "hasMany", "CEngagement", "referringPartner")])
record("CSponsorProfile", "Funder Profile", [
    ("funderStatus", "Funder Status", "enum", ["", "Prospect", "Active", "Lapsed"]), ("totalContribution", "Total Contribution", "currency"),
    ("lastContribution", "Last Contribution", "date"), ("lastContacted", "Last Contacted", "date"),
], [("sponsorCompany", "Company", "belongsTo", "Account", "cSponsorProfiles"), ("cBMSponsorManager", "Funder Manager", "belongsTo", "CMentorProfile", None),
    ("contributions", "Contributions", "hasMany", "CContribution", "funder")])
record("CContribution", "Contribution", [("amount", "Amount", "currency"), ("receivedDate", "Received Date", "date"),
       ("contributionType", "Contribution Type", "enum", ["", "Cash", "In-Kind"])], [("funder", "Funder Profile", "belongsTo", "CSponsorProfile", "contributions")])
record("CSession", "Session", [
    ("status", "Status", "enum", ["", "Scheduled", "Completed", "Cancelled"]), ("dateStart", "Date Start", "datetime"),
    ("sessionType", "Session Type", "enum", ["", "In person", "Video", "Phone"]), ("topicsCovered", "Topics Covered", "multiEnum", ["Business plan", "Cash flow", "Hiring", "Marketing", "Pricing"]),
], [("engagement", "Engagement", "belongsTo", "CEngagement", "sessions"),
    ("sessionAttendees", "Attendees", "hasMany", "Contact", "cSessions", "cSessionContact")])
record("CEvent", "Event", [("status", "Status", "enum", ["", "Planned", "Held", "Cancelled"]), ("dateStart", "Date Start", "datetime"),
       ("topic", "Topic", "enum", ["", "Finance", "Marketing", "Hiring", "Starting up"]), ("city", "City", "varchar")],
       [("registrations", "Registrations", "hasMany", "CEventRegistration", "event")])
record("CEventRegistration", "Event Registration", [("attendanceStatus", "Attendance Status", "enum", ["", "Registered", "Attended", "Did not attend"])],
       [("event", "Event", "belongsTo", "CEvent", "registrations"), ("contact", "Contact", "belongsTo", "Contact", "cEventRegistrations")])
record("CMentorProfile", "Mentor Profile", [("mentorStatus", "Mentor Status", "enum", ["", "Provisional", "Approved", "Active", "Inactive"]),
       ("areasOfExpertise", "Areas of Expertise", "multiEnum", ["Finance", "Hiring", "Marketing", "Operations", "Technology"]),
       ("maximumClientCapacity", "Maximum Client Capacity", "int")], [("engagements", "Engagements", "hasMany", "CEngagement", "mentorProfile")])
record("COutreachCampaign", "Outreach Campaign", [("campaignStatus", "Campaign Status", "enum", ["", "Draft", "Running", "Complete"]),
       ("startDate", "Start Date", "date")], [("engagements", "Engagements", "hasMany", "CEngagement", "outreachCampaign"),
       ("touches", "Outreach Touches", "hasMany", "COutreachTouch", "campaign")])
record("COutreachTouch", "Outreach Touch", [("touchStatus", "Touch Status", "enum", ["", "Planned", "Sent", "Delivered", "Returned"]),
       ("outcome", "Outcome", "enum", ["", "Scanned", "Interested", "Declined", "No answer"]), ("sentAt", "Sent At", "datetime")],
       [("prospect", "Lead", "belongsTo", "CProspect", "touches"), ("campaign", "Outreach Campaign", "belongsTo", "COutreachCampaign", "touches")])
record("User", "User", [("userName", "User Name", "varchar"), ("title", "Title", "varchar"), ("isActive", "Is Active", "bool")], [])

JOINS = {"c_engagement_contact": ("c_engagement_id", "contact_id"), "c_session_contact": ("c_session_id", "contact_id")}


class PreviewCrm(ListCrm):
    """The invented CRM: its description, read as slowly as a real one, and its records."""

    def __init__(self):
        super().__init__()
        self.defs, self.reads, self._read_at = ENTITIES, 0, {}
        # As the application's own client under the organisation-wide key, so
        # that the fields' descriptions are kept between requests as they are there.
        self._base, self._headers = "https://crm.example/api/v1", {"X-Api-Key": "not-a-real-key"}

    async def _slow(self, key: str) -> None:
        now = time.monotonic()
        if now - self._read_at.get(key, -1e9) > REMEMBERED_SECONDS:
            self.reads += 1
            if FLAGS["slow"]:
                await asyncio.sleep(READ_SECONDS)
            self._read_at[key] = time.monotonic()

    async def metadata(self, key: str):
        await self._slow(key)
        node = {"entityDefs": self.defs}
        for part in key.split("."):
            if not isinstance(node, dict) or part not in node:
                return None
            node = node[part]
        return copy.deepcopy(node)

    async def i18n(self, scope: str):
        await self._slow("i18n:" + scope)
        # The CRM answers one scope's words at the top for that scope, every scope's by name.
        return {**copy.deepcopy(WORDS), **copy.deepcopy(WORDS.get(scope, {}))}

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0, order_by=None, order=None):
        self.reads += 1
        page = await super().list(entity, where=where, select=select, max_size=10 ** 6)
        rows = sorted(page["list"], key=lambda r: str(r.get("name") or "").lower()) if order_by == "name" else page["list"]
        return {"total": len(rows), "list": rows[offset:offset + max_size]}


# --- the invented records -----------------------------------------------------------

def world() -> SimpleNamespace:
    engine_tests.JOINS.clear()
    engine_tests.JOINS.update(JOINS)
    crm, db, rnd = PreviewCrm(), engine_tests.Db(ENTITIES), random.Random(141)
    now = datetime.now(timezone.utc)
    stamp = lambda days: (now + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")  # noqa: E731
    day = lambda days: stamp(days)[:10]  # noqa: E731
    count: dict[str, int] = {}

    def put(entity: str, name: str, **f) -> str:
        count[entity] = count.get(entity, 0) + 1
        rid = f"{entity.lower()[:8]}{count[entity]:05d}"
        f.setdefault("createdAt", stamp(-rnd.randint(1, 700)))
        crm.add(entity, {"id": rid, "name": name, **{k + "Id" if ENTITIES[entity]["fields"].get(k, {}).get("type") == "link" else k: v for k, v in f.items()}})
        email, phone = f.pop("emailAddress", None) or f.pop("email", None), f.pop("phoneNumber", None) or f.pop("phone", None)
        db.record(entity, rid, name=name, **{k: v for k, v in f.items() if k in ENTITIES[entity]["fields"]})
        if email:
            db.email(entity, rid, email)
        if phone:
            db.row("phone_number", id="pn-" + rid, name=phone)
            db.row("entity_phone_number", entity_id=rid, entity_type=entity, phone_number_id="pn-" + rid, primary=1)
        return rid

    first = ["Ana", "Ben", "Carla", "Dev", "Ella", "Farid", "Grace", "Hugo", "Ines", "Jonah", "Kira", "Luis", "Mona", "Noah", "Olga", "Priya", "Quinn", "Rosa", "Sam", "Tara"]
    last = ["Abbott", "Bianchi", "Castillo", "Dvorak", "Edwards", "Fischer", "Garcia", "Huang", "Ivanov", "Jensen", "Kowalski", "Lopez", "Murphy", "Novak", "Okafor", "Patel", "Reyes", "Schmidt", "Turner", "Walker"]
    where = ["Lakeside", "Riverbend", "Harbor", "Old Stone", "Maple", "Erie", "Westgate", "Summit", "Cedar", "Bluebird", "North Coast", "Union"]
    what = ["Bakery", "Cabinetry", "Dental", "Fitness", "Landscaping", "Books", "Catering", "Plumbing", "Florists", "Robotics", "Tutoring", "Freight"]
    person = lambda: (rnd.choice(first), rnd.choice(last))  # noqa: E731
    business = lambda: f"{rnd.choice(where)} {rnd.choice(what)}"  # noqa: E731
    phone = lambda: f"+1216555{rnd.randint(100, 9999):04d}"  # noqa: E731

    mentors = [put("CMentorProfile", f"{a} {b}", mentorStatus=rnd.choice(["Active", "Active", "Approved", "Inactive"]),
                   areasOfExpertise=rnd.sample(["Finance", "Hiring", "Marketing", "Operations", "Technology"], 2), maximumClientCapacity=rnd.randint(1, 6))
               for a, b in zip(first, reversed(last))] + [put("CMentorProfile", f"{a} {b}", mentorStatus="Active") for a, b in zip(first, last[7:] + last[:7])]
    campaigns = [put("COutreachCampaign", n, campaignStatus=s, startDate=day(-d)) for n, s, d in
                 [("Spring postcard: new filings", "Complete", 240), ("Lakewood calls", "Running", 30), ("Autumn newsletter", "Complete", 90)]]

    def company(name: str, *types: str, **f) -> str:
        city, code = rnd.choice(CITIES)
        return put("Account", name, cCompanyType=list(types), cIndustrySector=rnd.choice(INDUSTRY[1:]), billingAddressCity=city,
                   billingAddressPostalCode=code, billingAddressStreet=f"{rnd.randint(10, 999)} Main St", billingAddressState="OH", cYearFounded=rnd.randint(1970, 2026), **f)

    partners = []
    for n, kind in [("Lakewood Library", "Library"), ("Heights Library", "Library"), ("Parma Chamber", "Chamber"), ("North Coast Credit Union", "Bank"),
                    ("Euclid Chamber", "Chamber"), ("West Side Trade School", "School"), ("First Lake Bank", "Bank"), ("County Small Business Office", "Chamber")]:
        partners.append(put("CPartnerProfile", n, partnershipStatus=rnd.choice(["Active", "Active", "Lapsed", "Candidate"]), partnershipType=kind,
                            partnershipStartDate=day(-rnd.randint(100, 2000)), lastContacted=day(-rnd.randint(2, 300)), partnerCompany=company(n, "Partner"), partnerManager=rnd.choice(mentors[:4])))
    for n in ["Erie Community Foundation", "Gordon Family Fund", "Lakeshore Trust", "Harbor Savings"]:
        fid = put("CSponsorProfile", n, funderStatus=rnd.choice(["Active", "Lapsed"]), totalContribution=rnd.randint(1, 60) * 1000, lastContribution=day(-rnd.randint(20, 700)),
                  sponsorCompany=company(n, "Sponsor", cSponsorshipLevel=rnd.choice(["Gold", "Silver", "Bronze"])), cBMSponsorManager=rnd.choice(mentors))
        for _ in range(rnd.randint(1, 4)):
            put("CContribution", f"Gift from {n}", amount=rnd.randint(1, 20) * 500, receivedDate=day(-rnd.randint(20, 900)), contributionType=rnd.choice(["Cash", "Cash", "In-Kind"]), funder=fid)

    contacts = []
    for i in range(70):
        name, sector = business(), rnd.choice(INDUSTRY[1:])
        profile = put("CClientProfile", name, industrySector=sector, annualRevenueRange=rnd.choice(["Not started", "Under $50,000", "$50,000 to $250,000", "Over $250,000"]),
                      numberOfEmployees=rnd.randint(0, 25), isHomeBased=rnd.random() < .4, businessStartDate=day(-rnd.randint(30, 5000)))
        acct = company(name, "Client", cClientProfile=profile)
        people = []
        for _ in range(rnd.choice([1, 1, 2])):
            a, b = person()
            city, code = rnd.choice(CITIES)
            people.append(put("Contact", f"{a} {b}", firstName=a, lastName=b, emailAddress=f"{a}.{b}{len(contacts)}@example.com".lower(), phoneNumber=phone(), account=acct,
                              cContactType=["Client"], cFunnelStage=rnd.choice(["Engaged", "Opportunity"]), cMarketingOptIn=rnd.random() < .7, cSmsOptIn=rnd.random() < .3,
                              cHowDidYouHear=rnd.choice(["Friend", "Library", "Web search", "Event"]), addressCity=city, addressPostalCode=code))
            contacts.append(people[-1])
        status = rnd.choice(["Submitted", "Assigned", "Active", "Active", "Active", "On-Hold", "Completed", "Completed", "Abandoned"])
        eng = put("CEngagement", name, engagementStatus=status, engagementStartDate=day(-rnd.randint(20, 900)), engagementClient=profile, mentorProfile=rnd.choice(mentors[:20]),
                  mentoringFocusAreas=rnd.sample(["Business plan", "Cash flow", "Hiring", "Marketing", "Pricing", "Legal"], 2), primaryEngagementContact=people[0],
                  **({"referringPartner": rnd.choice(partners)} if rnd.random() < .5 else {}), **({"outreachCampaign": rnd.choice(campaigns)} if rnd.random() < .3 else {}),
                  **({"closeDate": day(-rnd.randint(1, 400)), "closeReason": rnd.choice(["Goals met", "No response"])} if status in ("Completed", "Abandoned") else {}))
        for p in people:
            db.row("c_engagement_contact", c_engagement_id=eng, contact_id=p)
        for _ in range(rnd.randint(0, 5)):
            d = -rnd.randint(1, 500)
            ses = put("CSession", f"Session with {name}", status=rnd.choice(["Completed", "Completed", "Cancelled"]), dateStart=stamp(d), sessionType=rnd.choice(["In person", "Video", "Phone"]),
                      topicsCovered=rnd.sample(["Business plan", "Cash flow", "Hiring", "Marketing", "Pricing"], 2), engagement=eng)
            for p in people:
                if rnd.random() < .8:
                    db.row("c_session_contact", c_session_id=ses, contact_id=p)
    for i in range(120):
        a, b = person()
        city, code = rnd.choice(CITIES)
        contacts.append(put("Contact", f"{a} {b}", firstName=a, lastName=b, emailAddress=f"{a}.{b}{i}@example.org".lower(), cContactType=rnd.choice([["Prospect"], ["Mentor"], ["Presenter"], []]),
                            cFunnelStage="Prospect", cMarketingOptIn=rnd.random() < .6, cSmsOptIn=False, addressCity=city, addressPostalCode=code))
    for n, topic, d in [("Reading a balance sheet", "Finance", -200), ("Hiring your first employee", "Hiring", -120), ("Marketing on a small budget", "Marketing", -45), ("Pricing your work", "Finance", -12)]:
        ev = put("CEvent", n, status="Held", topic=topic, dateStart=stamp(d), city=rnd.choice(CITIES)[0])
        for c in rnd.sample(contacts, 40):
            put("CEventRegistration", n, attendanceStatus=rnd.choice(["Attended", "Attended", "Did not attend"]), event=ev, contact=c)
    for i in range(420):
        name, (a, b), (city, code) = business(), person(), rnd.choice(CITIES)
        status = rnd.choice(["Unqualified", "Unqualified", "Qualified", "Qualified", "Disqualified"])
        lead = put("CProspect", name, businessName=name, firstName=a, lastName=b, leadStatus=status, leadSource=rnd.choice(["State filing", "State filing", "List", "Partner file"]),
                   industry=rnd.choice(INDUSTRY[1:]), qualificationLevel=rnd.choice(["Identified", "Contactable", "Referred"]) if status == "Qualified" else "",
                   mailingAddressStreet=f"{rnd.randint(10, 9999)} Lake Rd", mailingAddressCity=city, mailingAddressState="OH", mailingAddressPostalCode=code, addressStatus="Usable",
                   fitScore=rnd.randint(0, 100), isHomeBased=rnd.random() < .3, createdAt=stamp(-rnd.randint(1, 500)), website="https://example.com" if rnd.random() < .5 else "",
                   importBatch=rnd.choice(["October filings", "November filings", "Chamber list"]), **({"phone": phone()} if rnd.random() < .5 else {}))
        if rnd.random() < .4:
            put("COutreachTouch", f"Card to {name}", touchStatus=rnd.choice(["Delivered", "Sent", "Returned"]), outcome=rnd.choice(["", "", "Scanned", "Declined"]),
                sentAt=stamp(-rnd.randint(1, 300)), prospect=lead, campaign=rnd.choice(campaigns))
    return SimpleNamespace(crm=crm, db=db, store=FakeListStore(), mentors=mentors)


def c(field: str, op: str, value=None) -> dict:
    return {"field": field, "op": op, "value": value}


async def saved_lists(w: SimpleNamespace) -> dict[str, str]:
    """Lists as staff would find them: made in today's panel, made with sets, and one with a field that has gone."""
    match = lambda kind, *conds, tree=None: {"kind": "match", "type": kind, "conditions": list(conds), **({"tree": tree} if tree else {})}  # noqa: E731
    out = {}
    for key, name, notes, include in [
        ("flat", "Qualified leads in Lakewood and Rocky River", "Made in today's panel.",
         [match("lead", c("leadStatus", "in", ["Qualified"]), c("mailingAddressPostalCode", "in", "44107, 44116"))]),
        ("nested", "Food or retail leads, in Lakewood or new this quarter", "Made with a set inside a set.",
         [match("lead", tree={"all": [c("leadStatus", "in", ["Qualified", "Unqualified"]), {"any": [c("industry", "in", ["Food and drink", "Retail"]), c("fitScore", "atLeast", 80)]},
                                      {"any": [c("mailingAddressCity", "equals", "Lakewood"), c("createdAt", "lastDays", 90)]}]})]),
        ("manager", "Partners looked after by two managers", "A condition that names records.", [match("partner", c("partnerManager", "in", w.mentors[1:3]))]),
        ("clients", "Clients who met by video this year", "A condition through many records.",
         [match("client", c("engagementStatus", "in", ["Active", "Assigned"]), c("sessions.sessionType", "in", ["Video"]))]),
        ("gone", "Leads by county", "One of its fields is no longer offered.", [match("lead", c("cCountyName", "contains", "Cuyahoga"), c("leadStatus", "in", ["Qualified"]))]),
    ]:
        row = await w.store.create_list(name=name, notes=notes, kind="dynamic", recipe=lists_mod.audience.normalise_recipe({"include": include, "exclude": []}), actor="Pat Rivera")
        out[key] = row["id"]
    row = await w.store.create_list(name="Do not invite", notes="People who asked to be left alone.", kind="static", recipe=lists_mod.audience.empty_recipe(), actor="Pat Rivera")
    out["static"] = row["id"]
    return out


def build() -> tuple[FastAPI, dict[str, str]]:
    w = world()
    ids = asyncio.run(saved_lists(w))
    crm_db.query = w.db.query
    arm_metadata_cache()
    lists_mod._actor = lambda request: ({"name": "Pat Rivera", "userName": "pat.rivera"}, w.crm)
    lists_mod._api_client = lambda settings, request: w.crm
    lists_mod._store = lambda request: w.store
    lists_mod.get_settings = lambda: engine_tests.on().model_copy(update={"campaign_list_query": FLAGS["query"]})

    async def no_log(*a, **kw):
        return None
    lists_mod.record_action = no_log

    inner = mk.build()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.campaign_store = w.store
    links = [
        (f"/campaigns/#lists?list={ids['flat']}&edit=1", "1. A list made in today's panel"),
        (f"/campaigns/#lists?list={ids['nested']}&edit=1", "2. A list with sets inside sets"),
        (f"/campaigns/#lists?list={ids['clients']}&edit=1", "3. Clients, with a condition through many records"),
        (f"/campaigns/#lists?list={ids['manager']}&edit=1", "4. Partners, with a condition that names two managers"),
        (f"/campaigns/#lists?list={ids['gone']}&edit=1", "5. A list with a field that is no longer offered"),
        (f"/campaigns/#lists?list={ids['static']}&edit=1", "6. A static list: Add people uses the same builder"),
        ("/campaigns/#lists", "The list of lists, with + New list"),
        (f"/campaigns/?query=off#lists?list={ids['flat']}&edit=1", "The switch off: today's panel (stays off until the last link here is opened)"),
        (f"/campaigns/?query=off#lists?list={ids['nested']}&edit=1", "The switch off: the list with sets, read only"),
        (f"/campaigns/?query=on#lists?list={ids['flat']}&edit=1", "The switch on again"),
    ]

    @app.get("/lists-preview")
    def index():
        rows = "".join(f'<li><a href="{u}">{t}</a></li>' for u, t in links)
        return HTMLResponse("<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>Edit list, the builder</title>"
                            "<style>body{font:16px/1.6 system-ui,sans-serif;margin:2rem}</style></head><body><h1>Edit list, the builder</h1>"
                            f"<ul>{rows}</ul><p>Invented records only. Everything is forgotten when this copy stops.</p></body></html>")

    @app.get(API + "/session")
    def session():
        for route in inner.router.routes:
            if getattr(route, "path", "") == API + "/session":
                return {**route.endpoint(), "listSyncOn": False}
        return {}

    @app.middleware("http")
    async def timed(request: Request, call_next):
        asked = request.query_params.get("query")
        if request.url.path == "/campaigns/" and asked:
            FLAGS["query"] = asked != "off"
        started, reads = time.monotonic(), w.crm.reads
        resp = await call_next(request)
        if request.url.path.startswith(API + "/lists"):
            print(f"  {request.method} {request.url.path} {resp.status_code} {time.monotonic() - started:.1f}s, {w.crm.reads - reads} CRM reads", flush=True)
        return resp

    app.include_router(lists_mod.lists_router)
    app.mount("/", inner)
    return app, dict(links)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--fast", action="store_true", help="answer at once, without the CRM's own delay")
    args = parser.parse_args()
    FLAGS["slow"] = not args.fast
    app, links = build()
    base = f"http://localhost:{args.port}"
    print(f"Edit list, the builder:\n  {base}/lists-preview")
    for url, text in links.items():
        print(f"  {base}{url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
