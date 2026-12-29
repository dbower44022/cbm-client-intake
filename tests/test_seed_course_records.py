"""The prepared records of three training courses (topic 152), against a fake
CRM. What is proven:

* an apply gives each record the state its course reads, and the application's
  own code (client counts, completeness, Reminders) agrees;
* every date stays true at every hour of twelve weeks of nightly whole-week
  shifts, counted by the reset script's own function;
* a dry run writes nothing, and a second run finds nothing to do;
* nothing is written on the wrong CRM, without the sign-ins, with another
  mentor listing Franchising, or over a contact on a real address;
* no email leaves: every address is on the sandbox domain, and the script
  writes only through the CRM.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
from datetime import date, datetime, timedelta, timezone

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
NOW = datetime(2027, 1, 13, 1, 30, tzinfo=timezone.utc)
DOMAIN = "bma.test"
FMT = "%Y-%m-%d %H:%M:%S"


def _load(name: str):
    sys.path.insert(0, str(ROOT / "scripts" / "sandbox"))
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "sandbox" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


course = _load("seed_course_records")
USERS = {"joe.mentor": "u-joe", **{m.login: f"u-{m.login}" for m in course.MENTORS if m.login}}

#: The live choices these records use, read from the Association 12-22-26.
OPTIONS = {
    "CMentorProfile": {
        "mentorStatus": ["Candidate", "Active", "Paused", "Inactive", "Resigned"],
        "mentorType": ["Mentor", "Member"],
        "departureReason": ["Career Change", "Personal", "Relocated", "Time Constraints", "Other"],
        "areaOfExpertise": sorted({a for m in course.MENTORS for a in m.profile["areaOfExpertise"]}),
        "industryExperience": sorted({a for m in course.MENTORS for a in m.profile["industryExperience"]}),
        "fluentLanguages": ["English", "Spanish"]},
    "Account": {
        "cIndustrySector": sorted({c.sector for c in course.CLIENTS}),
        "industry": ["Service", "Food & Beverage"], "cBusinessStage": ["Early Stage"],
        "cOrganizationType": ["For-Profit"]},
    "CClientProfile": {
        "industrySector": sorted({c.sector for c in course.CLIENTS}),
        "legalEntityType": ["Limited Liability Company (LLC)", "Sole Proprietorship"],
        "annualRevenueRange": ["$50,000 to $100,000", "$100,000 to $250,000"]},
    "CEngagement": {
        "engagementStatus": ["Pending Acceptance", "Assigned", "Active", "Completed"],
        "closeReason": ["Goals Achieved"], "meetingCadence": ["Monthly"],
        "mentoringFocusAreas": ["Finance & Cash Flow Management", "Human Resources & Talent Management"]},
    "CSession": {"status": ["Scheduled", "Completed"], "sessionType": ["Client Session"],
                 "meetingType": ["Virtual Video", "In Person"]},
}


class FakeCrm:
    """EspoClient's own signatures, so a call the real one refuses fails here."""

    def __init__(self) -> None:
        self.rows: dict[str, dict[str, dict]] = {}
        self.links: dict[tuple[str, str, str], set[str]] = {}
        self.writes: list[tuple] = []
        self._n = 0
        joe = self.add("Contact", name="Joe Mentor", emailAddress="j.mentor@bma.test")
        self.joe = self.add("CMentorProfile", name="Joe Mentor", mentorStatus="Active",
                            contactRecordId=joe["id"], maximumClientCapacity=7)
        self.add("CPartnerProfile", name=course.REFERRING_PARTNER)
        for n in range(7):     # his seven: five in an active status, two finished
            self.add("CEngagement", name=f"His {n}", mentorProfileId=self.joe["id"],
                     engagementStatus="Active" if n < 5 else "Completed",
                     engagementAssignedDate="2026-02-06 06:20:37")

    def add(self, entity: str, **row) -> dict:
        self._n += 1
        row["id"] = f"{entity.lower()}-{self._n}"
        self.rows.setdefault(entity, {})[row["id"]] = row
        return row

    def named(self, entity: str, name: str) -> dict:
        (row,) = [r for r in self.rows[entity].values() if r["name"] == name]
        return row

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0,
                   order_by=None, order=None):
        assert max_size <= 200
        rows = list(self.rows.get(entity, {}).values())
        for c in where or []:
            rows = [r for r in rows if (r.get(c["attribute"]) is None if c["type"] == "isNull"
                                        else r.get(c["attribute"]) == c["value"])]
        return {"list": [dict(r) for r in rows[offset:offset + max_size]], "total": len(rows)}

    async def get(self, entity, record_id, select=None):
        return dict(self.rows[entity][record_id])

    async def create(self, entity, payload):
        self.writes.append(("create", entity, dict(payload)))
        return dict(self.add(entity, **json.loads(json.dumps(payload))))

    async def update(self, entity, record_id, payload):
        self.writes.append(("update", entity, record_id, dict(payload)))
        self.rows[entity][record_id].update(json.loads(json.dumps(payload)))
        return {}

    async def relate(self, entity, record_id, link, related_id):
        assert record_id and related_id
        self.writes.append(("relate", entity, record_id, link, related_id))
        self.links.setdefault((entity, record_id, link), set()).add(related_id)

    async def list_related(self, entity, record_id, link, *, select=None, max_size=200):
        return {"list": [{"id": i} for i in sorted(self.links.get((entity, record_id, link), set()))]}

    async def metadata(self, key):
        entity = key.split(".")[1]
        if entity == "CPartnerAssociation":
            return {"reason": {}}
        records = {"CMentorProfile": [m.profile for m in course.MENTORS],
                   "Account": [c.company_fields for c in course.CLIENTS],
                   "CClientProfile": [c.client_fields for c in course.CLIENTS],
                   "CEngagement": [c.engagement_fields for c in course.CLIENTS]}.get(entity, [])
        fields = {name: {"type": "varchar"} for r in records for name in r}
        fields.update({n: {"type": "enum", "options": o} for n, o in OPTIONS.get(entity, {}).items()})
        return fields


async def run(crm: FakeCrm, *, apply: bool, now: datetime = NOW, users=USERS):
    return await course.seed(crm, users, domain=DOMAIN, apply=apply, now=now)


@pytest.fixture
async def seeded(capsys) -> FakeCrm:
    crm = FakeCrm()
    assert (await run(crm, apply=True))[0] == 0
    capsys.readouterr()
    return crm


# --- the records -------------------------------------------------------------


async def test_the_counts_are_what_the_course_reads(seeded):
    from assignments.service import client_counts_for, mentor_engagement_metrics

    metrics = await mentor_engagement_metrics(seeded)
    # The metrics use the real clock for "last 30 days"; that figure is proven
    # over the shifted weeks below.
    for name, (active, cap, available, _recent, lifetime) in course.EXPECTED_COUNTS.items():
        row = seeded.named("CMentorProfile", name)
        c = client_counts_for(metrics, row["id"], row["maximumClientCapacity"])
        assert (c["activeClients"], c["maxCapacity"], c["availableCapacity"],
                c["lifetimeClients"]) == (active, cap, available, lifetime), name
    joe = client_counts_for(metrics, seeded.joe["id"], 7)
    assert (joe["activeClients"], joe["availableCapacity"], joe["lifetimeClients"]) == (7, 0, 9)


async def test_each_mentor_is_as_doug_described(seeded):
    from mentoradmin.service import check_completeness

    nora = seeded.named("CMentorProfile", "Nora Quinn")
    result = await check_completeness(seeded, nora)
    assert nora["mentorStatus"] == "Candidate" and nora["recordStatus"] == "Incomplete"
    assert len(result["issues"]) == 2, "the ethics agreement and training, nothing else"
    assert nora["termsAccepted"] is True and not nora.get("assignedUsersIds")
    for name, status in (("Tara Bell", "Active"), ("Victor Lane", "Active"), ("Wendy Cho", "Active"),
                         ("Yusuf Adams", "Paused"), ("Zoe Grant", "Resigned")):
        row = seeded.named("CMentorProfile", name)
        assert (row["mentorStatus"], row["recordStatus"]) == (status, "Complete"), name
        login = name.lower().replace(" ", ".")
        assert row["assignedUsersIds"] == [f"u-{login}"]
        contact = seeded.rows["Contact"][row["contactRecordId"]]
        assert contact["assignedUsersIds"] == [f"u-{login}"]
        assert contact["emailAddress"].endswith("@bma.test")
    assert not seeded.named("CMentorProfile", "Victor Lane").get("mentorStatusNotes")
    assert seeded.named("CMentorProfile", "Tara Bell")["clientPreferences"]
    assert seeded.named("CMentorProfile", "Zoe Grant")["departureReason"] == "Relocated"


def test_only_tara_and_wendy_list_franchising_and_no_other_text_says_it():
    """The directory's search reads every text field of a mentor's record."""
    says = {m.name for m in course.MENTORS if "franchis" in repr(m.profile).lower()}
    assert says == {"Tara Bell", "Wendy Cho"}
    for name in ("seed_training_data.py", "seed_mentor_directory.py", "deepen_showcase_records.py"):
        assert "franchis" not in (ROOT / "scripts" / "sandbox" / name).read_text().lower(), name


async def test_the_two_clients_are_joe_mentors(seeded):
    maria = seeded.named("CEngagement", "Lopez Landscaping — Mentoring")
    ben = seeded.named("CEngagement", "Carter's Coffee Cart — Mentoring")
    for row in (maria, ben):
        assert row["mentorProfileId"] == seeded.joe["id"] and row["assignedUsersIds"] == ["u-joe"]
    assert maria["engagementStatus"] == "Pending Acceptance"
    for words in ("second year", "pricing", "hiring my first employee"):
        assert words in maria["mentoringNeedsDescription"]
    assert ben["engagementStatus"] == "Active" and ben["engagementNotes"]
    partner = seeded.named("CPartnerProfile", course.REFERRING_PARTNER)
    assert ben["referringPartnerId"] == partner["id"]
    (tie,) = seeded.rows["CPartnerAssociation"].values()
    assert (tie["partnerProfileId"], tie["companyId"]) == (partner["id"], ben["clientOrganizationId"])
    sessions = [s for s in seeded.rows["CSession"].values() if s["engagementId"] == ben["id"]]
    assert sorted(s["status"] for s in sessions) == ["Completed"] * 3 + ["Scheduled"]
    assert all(s.get("sessionNotes") for s in sessions if s["status"] == "Completed")
    messages = list(seeded.rows["CCommunication"].values())
    assert len(messages) >= 3
    assert max(messages, key=lambda m: m["sentAt"])["direction"] == "Outbound"


async def test_no_email_can_leave(seeded):
    from core.sandbox_addresses import is_sandbox_address

    for entity, names in (("Contact", ("emailAddress",)), ("CMentorProfile", ("cbmEmail",)),
                          ("CCommunication", ("fromAddress", "toAddresses", "sourceMailbox"))):
        for row in seeded.rows[entity].values():
            for name in names:
                if row.get(name):
                    assert is_sandbox_address(row[name], DOMAIN), row[name]
    assert not any(k.startswith("gmail") or k == "rfcMessageId"
                   for m in seeded.rows["CCommunication"].values() for k in m)
    source = (ROOT / "scripts" / "sandbox" / "seed_course_records.py").read_text()
    for word in ("core.gmail", "core.gcalendar", "smtplib", "send_message"):
        assert word not in source


# --- running it --------------------------------------------------------------


async def test_a_dry_run_writes_nothing_and_a_second_run_finds_nothing(capsys):
    crm = FakeCrm()
    status, dry = await run(crm, apply=False)
    assert (status, crm.writes) == (0, []) and dry > 100
    _status, applied = await run(crm, apply=True)
    assert applied >= dry
    crm.writes.clear()
    capsys.readouterr()
    for when in (NOW, NOW + timedelta(hours=3)):
        for apply in (False, True):
            assert await run(crm, apply=apply, now=when) == (0, 0)
    assert crm.writes == [] and "would" not in capsys.readouterr().out


async def test_a_later_capture_dates_everything_again_and_makes_nothing(seeded):
    seeded.writes.clear()
    later = NOW + timedelta(days=45)
    assert (await run(seeded, apply=True, now=later))[0] == 0
    assert seeded.writes and {w[0] for w in seeded.writes} == {"update"}
    scheduled = seeded.named("CSession", "Second cart forecast")
    assert scheduled["dateStart"][:10] == (later + timedelta(days=course.BEN_NEXT_DAYS)).date().isoformat()
    seeded.writes.clear()
    assert await run(seeded, apply=True, now=later) == (0, 0)


async def test_a_co_mentor_added_to_a_record_keeps_their_access(seeded):
    ben = seeded.named("CEngagement", "Carter's Coffee Cart — Mentoring")
    ben["assignedUsersIds"] = ["u-tara.bell"]
    await run(seeded, apply=True)
    assert ben["assignedUsersIds"] == ["u-tara.bell", "u-joe"]


@pytest.mark.parametrize("spoil", ["login", "franchising", "partner", "choice"])
async def test_an_apply_stops_before_its_first_write(spoil, capsys, monkeypatch):
    crm, users = FakeCrm(), dict(USERS)
    if spoil == "login":
        del users["zoe.grant"]
    elif spoil == "franchising":
        crm.add("CMentorProfile", name="Priya Raman", areaOfExpertise=["Franchising"])
    elif spoil == "partner":
        crm.rows["CPartnerProfile"].clear()
    else:
        monkeypatch.setitem(OPTIONS["CMentorProfile"], "mentorStatus", ["Candidate", "Active", "Paused"])
    status, _ = await run(crm, apply=True, users=users)
    out = capsys.readouterr().out
    assert status == 1 and crm.writes == [] and "STOPPED before the first write" in out
    assert {"login": "zoe.grant", "franchising": "Priya Raman", "partner": course.REFERRING_PARTNER,
            "choice": "'Resigned'"}[spoil] in out


async def test_a_real_person_of_the_same_name_is_never_written_over():
    crm = FakeCrm()
    crm.add("Contact", name="Ben Carter", emailAddress="ben@example.com")
    with pytest.raises(course.Stop):
        await run(crm, apply=True)
    assert crm.named("Contact", "Ben Carter")["emailAddress"] == "ben@example.com"


@pytest.mark.parametrize("base", [
    "https://crm.clevelandbusinessmentors.org", "https://crm.bbmentors.org",
    "https://crm-test.clevelandbusinessmentors.org", ""])
async def test_every_other_crm_is_refused_before_any_request(base, monkeypatch, capsys):
    monkeypatch.setattr(course.targets, "api_connection", lambda path: (base, "key", 5))
    monkeypatch.setattr(course, "EspoClient", lambda *a: pytest.fail("connected to a refused CRM"))
    monkeypatch.setattr(sys, "argv", ["seed_course_records.py", "--apply"])
    assert await course.main() == 2
    assert capsys.readouterr().out.startswith("REFUSING")


def test_the_sign_ins_are_the_login_scripts():
    logins = _load("training_logins")
    teams = {local: ts for local, _f, _l, ts in logins.LOGINS}
    for m in course.MENTORS:
        if m.login:
            assert teams[m.login] == ("Mentor Team",), m.name
    assert not next(m for m in course.MENTORS if m.name == "Nora Quinn").login


# --- every morning -----------------------------------------------------------


def _reset():
    spec = importlib.util.spec_from_file_location(
        "reset_for_courses", ROOT / "scripts" / "sandbox" / "reset_crm_sandbox.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _hours(capture: datetime):
    """Every hour of the twelve weeks after ``capture``, each with the shift
    in force then: the restore runs at 09:00 UTC."""
    reset = _reset()
    stamp = capture.strftime(reset.CAPTURED_FORMAT)
    weeks, hour = 0, capture
    while hour < capture + timedelta(weeks=12):
        yield hour, timedelta(weeks=weeks)
        hour += timedelta(hours=1)
        if hour.hour == 9:
            weeks = reset.weeks_since(stamp, hour.replace(tzinfo=None))


@pytest.mark.parametrize("capture_hour", [0, 4, 9, 15, 23])
def test_every_date_stays_true_on_any_morning(capture_hour):
    capture = datetime(2027, 1, 13, capture_hour, 50, tzinfo=timezone.utc)
    clients = {c.company: c for c in course.CLIENTS}
    mentors = {m.name: m.profile for m in course.MENTORS}

    def ago(when: "course.Ago", hour: datetime, shift: timedelta) -> float:
        at = when.at(capture)
        if not isinstance(at, datetime):
            at = datetime(at.year, at.month, at.day, tzinfo=timezone.utc)
        return (hour - at - shift).total_seconds() / 86400

    def last(company: str):
        return min((s.start for s in clients[company].sessions if s.status == "Completed"),
                   key=lambda a: a.days)

    ben, maria = clients["Carter's Coffee Cart"], clients["Lopez Landscaping"]
    for hour, shift in _hours(capture):
        def days(when):
            return ago(when, hour, shift)
        # Tara Bell: a session in the last two weeks, one client in the last 30 days.
        assert 0 < days(last("Cobblestone Cookies")) < 14
        recent = {c.company for c in course.CLIENTS if c.mentor in course.EXPECTED_COUNTS
                  and days(c.assigned) <= 30}
        assert recent == {"Bluebird Party Rentals"}
        # Victor Lane: about five months.
        assert 145 < min(days(last(c)) for c in ("Anchor Bay Marine Repair", "Tremont Tailoring")) < 165
        # Yusuf Adams and Zoe Grant.
        assert 27 < days(mentors["Yusuf Adams"]["mentorPauseStartDate"]) < 38
        assert 54 < -days(mentors["Yusuf Adams"]["mentorPauseEndDate"]) < 65
        assert 27 < days(mentors["Zoe Grant"]["departureDate"]) < 38
        # Ben Carter: always a next session, before a trainee's own follow-up.
        ahead = -days(ben.sessions[-1].start)
        assert 1 < ahead < 14
        # No "No contact" or "Email" Reminder joins what course 3 describes.
        assert days(course.Ago(*course.EMAILS[-1][:2])) < 21
        assert 0 < days(maria.assigned) < 21
        # Everything meant to be past is past.
        assert all(days(s.start) > 0 for c in course.CLIENTS for s in c.sessions if s.status == "Completed")


def test_the_second_year_is_true_for_eleven_months_after_a_capture():
    """The formation date is a fact the shift never moves."""
    reset = _reset()
    assert "c_client_profile.formation_date" in reset.SHIFT_LEAVE_COLUMNS
    formed = course.COURSE_CLIENTS[0].client_fields["formationDate"].at(NOW)
    assert isinstance(formed, date)
    for days in (0, 335):
        assert 365 <= ((NOW + timedelta(days=days)).date() - formed).days < 730


def test_no_name_or_text_holds_a_date():
    """The shift never moves one."""
    import re
    said = repr([(c.request, c.sessions, c.company_fields, c.engagement_fields) for c in course.CLIENTS]) \
        + repr(course.EMAILS) + repr([m.profile for m in course.MENTORS])
    assert not re.search(r"\b20\d\d\b|\b(January|February|March|April|June|July|August|"
                         r"September|October|November|December)\b", said)


# --- the event the Marketing courses register for ------------------------------


async def test_the_event_moves_ahead_once_and_keeps_its_length(capsys):
    enrich = _load("enrich_training_data")
    crm = FakeCrm()
    event = crm.add("CEvent", name="Hiring Your First Employee", status="Planned",
                    dateStart="2026-12-17 17:00:00", dateEnd="2026-12-17 18:30:00")
    other = crm.add("CEvent", name="AI Tools for Small Business", dateStart="2027-01-07 17:00:00")
    await enrich.refresh_upcoming_event(enrich.Enricher(crm, apply=False), NOW)
    assert crm.writes == [] and "would move Hiring Your First Employee" in capsys.readouterr().out
    await enrich.refresh_upcoming_event(enrich.Enricher(crm, apply=True), NOW)
    assert (event["dateStart"], event["dateEnd"]) == ("2027-02-10 17:00:00", "2027-02-10 18:30:00")
    assert other["dateStart"] == "2027-01-07 17:00:00"
    crm.writes.clear()
    e = enrich.Enricher(crm, apply=True)
    await enrich.refresh_upcoming_event(e, NOW + timedelta(hours=2))
    assert crm.writes == [] and e.did == []


@pytest.mark.parametrize("capture_hour", [0, 9, 23])
def test_registration_for_the_event_is_open_every_morning(capture_hour):
    from events.service import registration_open

    enrich = _load("enrich_training_data")
    capture = datetime(2027, 1, 13, capture_hour, 50, tzinfo=timezone.utc)
    start = enrich.upcoming_event_start(capture)
    nearest = min(start + shift - hour for hour, shift in _hours(capture))
    assert nearest >= timedelta(days=19)
    for hour, shift in _hours(capture):
        assert registration_open({"dateStart": (start + shift).strftime(FMT), "status": "Planned"}, now=hour)


# --- finished clients have no session ahead (OPEN-ITEMS #150, point 8) ---------


class SessionCrm(FakeCrm):
    async def delete(self, entity, record_id):
        self.writes.append(("delete", entity, record_id))
        del self.rows[entity][record_id]


@pytest.mark.parametrize("finished, ahead", [(True, 0), (False, 1)])
async def test_a_finished_client_is_seeded_with_its_history_only(finished, ahead):
    seed = _load("seed_training_data")
    crm = SessionCrm()
    s = seed.Seeder(crm, domain=DOMAIN, apply=True)
    for _ in range(2):      # a second run adds nothing
        await seed.seed_sessions(s, "eng-1", "Marlow Pet Supply", 11, NOW, {}, None, finished=finished)
        statuses = [r["status"] for r in crm.rows["CSession"].values()]
        assert (statuses.count("Completed"), statuses.count("Scheduled")) == (11, ahead)


@pytest.mark.parametrize("ahead", ["2026-12-31 15:00:00", "2027-01-07 15:00:00"],
                         ids=["as captured", "after a one-week shift"])
async def test_the_two_sessions_are_named_then_deleted_only_when_asked(ahead, capsys):
    seed = _load("seed_training_data")
    crm = SessionCrm()
    ids = {}
    for company in ("Marlow Pet Supply", "Verdigris Ceramics", "Brightline Bakehouse"):
        eng = crm.add("CEngagement", name=f"{company} — Mentoring")
        ids[company] = crm.add("CSession", name=f"2026-12-31 - {company}", engagementId=eng["id"],
                               dateStart=ahead, status="Scheduled",
                               sessionType="Client Session")["id"]
        if company == "Marlow Pet Supply":
            crm.add("CSession", name="Made by a trainee", engagementId=eng["id"],
                    dateStart="2027-02-01 15:00:00", status="Scheduled", sessionType="Client Session")
    apply = seed.Seeder(crm, domain=DOMAIN, apply=True)
    # An ordinary apply names them, deletes nothing and never moves them.
    await seed.clear_finished_sessions(apply, remove=False)
    await seed.refresh_upcoming_sessions(apply, NOW)
    assert {w[2] for w in crm.writes} == {ids["Brightline Bakehouse"]}
    assert "--remove-finished-sessions deletes it" in capsys.readouterr().out
    crm.writes.clear()
    await seed.clear_finished_sessions(seed.Seeder(crm, domain=DOMAIN, apply=False), remove=True)
    assert crm.writes == [] and capsys.readouterr().out.count("would delete") == 2
    await seed.clear_finished_sessions(apply, remove=True)
    assert crm.writes == [("delete", "CSession", ids["Marlow Pet Supply"]),
                          ("delete", "CSession", ids["Verdigris Ceramics"])]
    assert "Made by a trainee — left" in capsys.readouterr().out
