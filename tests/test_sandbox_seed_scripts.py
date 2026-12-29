"""The sandbox seeders' event showcase and team-stamp stages, against a fake CRM.

These scripts only ever run against crm-test, so what a test can prove is the
shape: feature detection skips rather than fails, every write is idempotent,
and nothing is ever removed. The live result is the re-baseline runbook's job.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load(name: str):
    path = ROOT / "scripts" / "sandbox" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


class FakeCrm:
    """Just enough of EspoClient for the two stages under test."""

    def __init__(self, *, presenters: bool = True, topics: bool = True) -> None:
        self.rows: dict[str, dict[str, dict]] = {
            "CEvent": {}, "Contact": {}, "CPartnerProfile": {}, "CSponsorProfile": {},
            "CEventPresenter": {}, "Team": {}, "CMentorProfile": {},
        }
        self.links: dict[tuple[str, str, str], set[str]] = {}
        self.writes: list[tuple] = []
        self._n = 0
        self.presenters = presenters
        self.topics = topics

    def add(self, entity: str, **row) -> dict:
        self._n += 1
        row.setdefault("id", f"{entity.lower()}-{self._n}")
        self.rows[entity][row["id"]] = row
        return row

    async def list(self, entity, select="", where=None, max_size=200, offset=0, **_):
        rows = list(self.rows.get(entity, {}).values())
        for clause in where or []:
            rows = [r for r in rows if r.get(clause["attribute"]) == clause["value"]]
        return {"list": rows[offset:offset + max_size], "total": len(rows)}

    async def find_one(self, entity, attribute, value, select="id"):
        data = await self.list(entity, where=[{"type": "equals", "attribute": attribute,
                                               "value": value}], max_size=1)
        return (data["list"] or [None])[0]

    async def get(self, entity, record_id, select=""):
        return dict(self.rows[entity].get(record_id) or {})

    async def create(self, entity, payload):
        self.writes.append(("create", entity, dict(payload)))
        return dict(self.add(entity, **payload))

    async def update(self, entity, record_id, payload):
        self.writes.append(("update", entity, record_id, dict(payload)))
        self.rows[entity][record_id].update(payload)
        return {}

    async def relate(self, entity, record_id, link, related_id):
        self.writes.append(("relate", entity, record_id, link, related_id))
        self.links.setdefault((entity, record_id, link), set()).add(related_id)

    async def list_related(self, entity, record_id, link, select="id", max_size=200, **_):
        ids = self.links.get((entity, record_id, link), set())
        return {"list": [{"id": i} for i in sorted(ids)]}

    async def metadata(self, key):
        if key == "entityDefs.CEventPresenter":
            return {"fields": {"name": {}}} if self.presenters else None
        if key == "entityDefs.CEvent.links":
            links = {"partnerProfiles": {"entity": "CPartnerProfile"},
                     "sponsorProfiles": {"entity": "CSponsorProfile"}}
            if self.presenters:
                links["eventPresenters"] = {"entity": "CEventPresenter"}
            return links
        if key == "entityDefs.CEvent.fields":
            fields = {"name": {}, "showPresenterBios": {}}
            if self.topics:
                fields["topics"] = {"type": "multiEnum"}
            return fields
        return None

    async def metadata_enum_options(self, entity, field):
        if (entity, field) == ("CEvent", "topics") and self.topics:
            return ["Business Fundamentals", "Marketing & Sales", "Finance & Accounting",
                    "Leadership & People", "Operations", "Technology & Digital"]
        return None

    async def download_attachment(self, attachment_id):
        return b"png", "image/png"

    async def upload_attachment(self, **kwargs):
        self.writes.append(("upload", kwargs["filename"]))
        return "att-copy"


def _seeded(crm: FakeCrm, enrich) -> None:
    for _offset, name, *_rest in enrich.EVENTS:
        crm.add("CEvent", name=name)
    for who in ("Joe Mentor", "Matt Mentor", "Terrence Boyd"):
        crm.add("Contact", name=who, emailAddress=who.lower().replace(" ", ".") + "@x")
    for p in ("Cuyahoga Small Business Alliance", "Northgate Chamber of Commerce"):
        crm.add("CPartnerProfile", name=p)
    for f in ("Harrowgate Family Trust", "Blue Heron Foundation"):
        crm.add("CSponsorProfile", name=f)


@pytest.mark.asyncio
async def test_event_showcase_adds_everything_once_and_removes_nothing():
    enrich = _load("enrich_training_data")
    crm = FakeCrm()
    _seeded(crm, enrich)
    pricing = next(r for r in crm.rows["CEvent"].values() if r["name"] == "Pricing for Profit")
    # The deepen script already related the funder — the stage must keep it
    # and must not relate it twice.
    harrowgate = next(r for r in crm.rows["CSponsorProfile"].values()
                      if r["name"] == "Harrowgate Family Trust")
    crm.links[("CEvent", pricing["id"], "sponsorProfiles")] = {harrowgate["id"]}

    e = enrich.Enricher(crm, apply=True, admin=crm)
    await enrich.add_event_showcase(e)

    presenters = list(crm.rows["CEventPresenter"].values())
    assert len(presenters) == 4
    hiring = next(r for r in crm.rows["CEvent"].values() if r["name"] == "Hiring Your First Employee")
    assert {r["name"] for r in presenters if r["eventId"] == hiring["id"]} == {"Joe Mentor", "Terrence Boyd"}
    guest = next(r for r in crm.rows["Contact"].values() if r.get("lastName") == "Okafor")
    assert guest["cContactType"] == ["Presenter"]
    assert hiring["showPresenterBios"] is True
    assert hiring["topics"] == ["Leadership & People", "Operations"]
    assert crm.links[("CEvent", hiring["id"], "partnerProfiles")]
    assert crm.links[("CEvent", pricing["id"], "sponsorProfiles")] == {harrowgate["id"]}
    relates = [w for w in crm.writes if w[0] == "relate"]
    assert len(relates) == 5  # 3 partner links + 2 new funder links; Harrowgate kept
    first_pass = len(crm.writes)

    e2 = enrich.Enricher(crm, apply=True, admin=crm)
    await enrich.add_event_showcase(e2)
    assert len(crm.writes) == first_pass, "a second run must write nothing"
    assert len(crm.rows["CEventPresenter"]) == 4


@pytest.mark.asyncio
async def test_event_showcase_skips_what_the_crm_lacks():
    enrich = _load("enrich_training_data")
    crm = FakeCrm(presenters=False, topics=False)
    _seeded(crm, enrich)
    e = enrich.Enricher(crm, apply=True)
    await enrich.add_event_showcase(e)
    assert not crm.rows["CEventPresenter"]
    assert any("no presenters" in n for n in e.did)
    assert not any(w[0] == "update" for w in crm.writes), "no switch without presenters"
    assert any(w[0] == "relate" for w in crm.writes), "links still seeded"


@pytest.mark.asyncio
async def test_stamp_management_teams_is_merge_only(monkeypatch):
    seed = _load("seed_training_data")
    crm = FakeCrm()
    partner_team = crm.add("Team", name="Partner Management Team")
    sponsor_team = crm.add("Team", name="Sponsor Management Team")
    other = crm.add("Team", name="Something Else")
    crm.add("CPartnerProfile", name="A", teamsIds=[other["id"]])
    crm.add("CPartnerProfile", name="B", teamsIds=[partner_team["id"]])
    crm.add("CSponsorProfile", name="F", teamsIds=[])

    s = seed.Seeder(crm, domain="sandbox.cbmentors.org", apply=True)
    await seed.stamp_management_teams(s)

    a = next(r for r in crm.rows["CPartnerProfile"].values() if r["name"] == "A")
    assert set(a["teamsIds"]) == {other["id"], partner_team["id"]}
    f = next(r for r in crm.rows["CSponsorProfile"].values() if r["name"] == "F")
    assert f["teamsIds"] == [sponsor_team["id"]]
    updates = [w for w in crm.writes if w[0] == "update"]
    assert len(updates) == 2, "B already carried the team and is untouched"


# --- which CRM a seeder may write to (targets.py, Association ruling 77) -----


def _targets():
    sys.path.insert(0, str(ROOT / "scripts" / "sandbox"))
    return _load("targets")


@pytest.mark.parametrize("url", [
    "https://crm-test.clevelandbusinessmentors.org",
    "https://crm-test.clevelandbusinessmentors.org/",
    "https://crm.businessmentorsassociation.org",
])
def test_the_two_training_systems_are_accepted(url):
    assert _targets().resolve(url) is not None


@pytest.mark.parametrize("url", [
    "https://crm.clevelandbusinessmentors.org",      # Cleveland's production
    "https://crm.bbmentors.org",                     # Boston
    "https://crm-test.clevelandbusinessmentors.org.evil.com",
    "https://crm-test.example.org",                  # the old substring test passed this
    "",
])
def test_every_other_crm_is_refused(url):
    t = _targets()
    assert t.resolve(url) is None
    assert t.refusal(url).startswith("REFUSING")


def test_crm_test_is_written_exactly_as_before_and_the_association_gets_its_own_terms():
    t = _targets()
    crm_test, bma = t.TARGETS
    record = {"email": "dana@sandbox.cbmentors.org",
              "text": ("Cleveland Business Mentors: see "
                       "https://cbm-client-intake-svxs3.ondigitalocean.app/c/x"),
              "nested": ("rosa@sandbox.cbmentors.org", ["Cleveland Orchestra"])}
    assert t.localise(record, crm_test) == record
    out = t.localise(record, bma)
    assert out["email"] == "dana@bma.test"
    assert out["text"] == ("Business Mentors Association: see "
                           "https://apps.businessmentorsassociation.org/c/x")
    assert out["nested"] == ("rosa@bma.test", ["Cleveland Orchestra"])
    # Invented content stays: ruling 77 wants the same records on both systems.
    # Association ruling 79: the Association's is the reserved .test name.
    assert [x.email_domain for x in t.TARGETS] == ["sandbox.cbmentors.org", "bma.test"]


def test_the_seeder_finds_sign_ins_by_the_target_login_domain():
    _targets()
    seed = _load("seed_training_data")

    class Users:
        async def list(self, entity, **_):
            return {"list": [
                {"id": "u1", "userName": "joe.mentor@bma.test"},
                {"id": "u4", "userName": "tommy.tranell@bma.test"},
                {"id": "u5", "userName": "tt@cbmentors.org"},
                {"id": "u2", "userName": "joe.mentor@cbmentors.org"},
                {"id": "u3", "userName": "admin"},
            ]}

    import asyncio

    target = _targets().TARGETS[1]
    bma = seed.Seeder(Users(), domain="bma.test", apply=False,
                      login_domain=target.login_domain, login_renames=target.login_renames)
    # tommy.tranell on the Association is the scripts' "tt".
    assert asyncio.run(bma.user_ids()) == {"joe.mentor": "u1", "tt": "u4"}
    cle = seed.Seeder(Users(), domain="sandbox.cbmentors.org", apply=False)
    assert asyncio.run(cle.user_ids()) == {"joe.mentor": "u2", "tt": "u5"}
    assert all("@" not in login for _, login, _ in seed.MENTORS_WITH_LOGINS)


def test_each_target_names_its_sign_ins():
    t = _targets()
    crm_test, bma = t.TARGETS
    assert crm_test.login("tt") == "tt@cbmentors.org"
    assert crm_test.login("mentoradmin") == "mentoradmin@cbmentors.org"
    assert bma.login("tt") == "tommy.tranell@bma.test"
    assert bma.login("mentoradmin") == "mentor.admin@bma.test"
    assert bma.login("joe.mentor") == "joe.mentor@bma.test"


def test_the_domain_move_rewrites_addresses_and_renamed_sign_ins():
    _targets()
    move = _load("move_sandbox_domain")
    renames = {"tt": "tommy.tranell", "mentoradmin": "mentor.admin"}
    old = "sandbox.mentorsassociation.org"
    assert move.move_text(f"joe.mentor@{old}", "bma.test", renames) == "joe.mentor@bma.test"
    assert move.move_text(f"tt@{old}", "bma.test", renames) == "tommy.tranell@bma.test"
    assert move.move_text(f"mentoradmin@{old}", "bma.test", renames) == "mentor.admin@bma.test"
    # Only the whole local part is renamed: matt@ is not tt@.
    assert move.move_text(f"matt@{old}", "bma.test", renames) == "matt@bma.test"
    assert move.move_text(f"https://brightline.{old}", "bma.test", renames) == \
        "https://brightline.bma.test"
    assert move.move_text("nothing here", "bma.test", renames) == "nothing here"


def test_the_domain_move_refuses_every_crm_but_the_associations():
    _targets()
    move = _load("move_sandbox_domain")
    assert move.ASSOCIATION == "crm.businessmentorsassociation.org"


# --- the client records carry their mentor's login (12-09-26) ---------------


@pytest.mark.asyncio
async def test_seeded_client_records_carry_the_mentors_login(monkeypatch):
    """Company, contact and client profile are stamped like the engagement.

    The Mentor Role reads them at "own"; an unstamped client profile showed
    Joe Mentor "Your CRM role can't view this" on Verdigris Ceramics, a
    Completed engagement the nightly stamp check never repairs."""
    seed = _load("seed_training_data")

    class Recorder:
        def __init__(self):
            self.created: list[tuple[str, dict]] = []

        async def list(self, entity, **_):
            return {"list": []}

        async def create(self, entity, payload):
            self.created.append((entity, payload))
            return {"id": f"{entity}-{len(self.created)}"}

        async def relate(self, *_):
            return None

    async def no_sessions(*_, **__):
        return None

    monkeypatch.setattr(seed, "seed_sessions", no_sessions)
    crm = Recorder()
    users = {login: f"user-{login}" for _, login, _ in seed.MENTORS_WITH_LOGINS}
    profiles = {name: f"profile-{name}" for name, _, _ in seed.MENTORS_WITH_LOGINS}
    s = seed.Seeder(crm, domain="bma.test", apply=True)
    await seed.seed_clients(s, profiles, users)

    by_name = {(e, p["name"]): p for e, p in crm.created}
    verdigris = [by_name[("Account", "Verdigris Ceramics")],
                 by_name[("Contact", "Nora Ashworth")],
                 by_name[("CClientProfile", "Verdigris Ceramics — Client Profile")],
                 by_name[("CEngagement", "Verdigris Ceramics — Mentoring")]]
    owners = {p["assignedUserId"] for p in verdigris}
    assert len(owners) == 1 and owners <= set(users.values())
    assert all(p["assignedUsersIds"] == [p["assignedUserId"]] for p in verdigris)
    # A client waiting for Client Administration belongs to nobody yet.
    assert "assignedUserId" not in by_name[("CClientProfile", "Ember Lane Florists — Client Profile")]


# --- the two gaps in the Association's baseline (topic 142, Doug's go 142.12) ---
#
# Gap 1: every seeded Scheduled session was dated from the day of the first
# load (11-21-26), so after the capture of 12-18-26 no client showed a Next
# session. Gap 2: Halstead Print Works is Active in CLIENTS (Doug's choice,
# 12-09-26), but the seeder never writes a record it finds, so the CRM kept
# Assigned.

from datetime import datetime, timedelta, timezone  # noqa: E402

GAP_NOW = datetime(2026, 12, 21, 23, 30, 0, tzinfo=timezone.utc)


class GapCrm:
    """Engagements and sessions, with every clause of a list honoured."""

    def __init__(self) -> None:
        self.rows: dict[str, dict[str, dict]] = {"CEngagement": {}, "CSession": {}}
        self.writes: list[tuple] = []
        self._n = 0

    def add(self, entity: str, **row) -> dict:
        self._n += 1
        row.setdefault("id", f"{entity.lower()}-{self._n}")
        self.rows[entity][row["id"]] = row
        return row

    async def list(self, entity, select="", where=None, max_size=200, offset=0, **_):
        rows = list(self.rows.get(entity, {}).values())
        for clause in where or []:
            rows = [r for r in rows if r.get(clause["attribute"]) == clause["value"]]
        return {"list": [dict(r) for r in rows[offset:offset + max_size]], "total": len(rows)}

    async def get(self, entity, record_id, select=""):
        return dict(self.rows[entity].get(record_id) or {})

    async def update(self, entity, record_id, payload):
        self.writes.append(("update", entity, record_id, dict(payload)))
        self.rows[entity][record_id].update(payload)
        return {}


def _gap_crm(seed, *, halstead="Assigned") -> GapCrm:
    """Every seeded engagement at its listed status (Halstead at ``halstead``),
    each with sessions as the first load left them: Completed ones in the past
    and one Scheduled on 11-21-26."""
    crm = GapCrm()
    for company, _f, _l, _b, status, count in seed.CLIENTS:
        eng = crm.add("CEngagement", name=f"{company} — Mentoring",
                      engagementStatus=halstead if company == "Halstead Print Works" else status)
        for n in range(count):
            crm.add("CSession", name=f"2026-10-{10 + n:02d} - {company}", engagementId=eng["id"],
                    dateStart=f"2026-10-{10 + n:02d} 15:00:00", status="Completed",
                    sessionType="Client Session")
        if count:
            crm.add("CSession", name=f"2026-11-21 - {company}", engagementId=eng["id"],
                    dateStart="2026-11-21 15:00:00", dateEnd="2026-11-21 16:00:00",
                    status="Scheduled", sessionType="Client Session")
    return crm


def _scheduled(crm: GapCrm, company: str) -> list[dict]:
    eng = next(r for r in crm.rows["CEngagement"].values()
               if r["name"] == f"{company} — Mentoring")
    return [s for s in crm.rows["CSession"].values()
            if s["engagementId"] == eng["id"] and s["status"] == "Scheduled"]


def test_halstead_print_works_is_listed_active():
    seed = _load("seed_training_data")
    row = next(r for r in seed.CLIENTS if r[0] == "Halstead Print Works")
    assert row[4] == "Active"


@pytest.mark.asyncio
async def test_statuses_converge_to_the_list_and_the_dry_run_writes_nothing(capsys):
    seed = _load("seed_training_data")
    crm = _gap_crm(seed)

    await seed.converge_engagement_statuses(seed.Seeder(crm, domain="bma.test", apply=False))
    out = capsys.readouterr().out
    assert crm.writes == []
    assert "would set Halstead Print Works — Mentoring to Active (it reads Assigned)" in out
    assert out.count("would set") == 1
    assert f"{len(seed.CLIENTS) - 1} of {len(seed.CLIENTS)} as listed" in out

    await seed.converge_engagement_statuses(seed.Seeder(crm, domain="bma.test", apply=True))
    assert len(crm.writes) == 1
    _verb, entity, _id, payload = crm.writes[0]
    assert entity == "CEngagement" and payload == {"engagementStatus": "Active"}, \
        "only the status is written"

    crm.writes.clear()
    await seed.converge_engagement_statuses(seed.Seeder(crm, domain="bma.test", apply=True))
    assert crm.writes == [], "a second run changes nothing"


@pytest.mark.asyncio
async def test_each_next_session_moves_ahead_once_and_nothing_else_is_touched(capsys):
    seed = _load("seed_training_data")
    crm = _gap_crm(seed)
    # A finished client has none ahead (topic 152; OPEN-ITEMS #150, point 8).
    with_sessions = [c[0] for c in seed.CLIENTS if c[5] and c[4] != "Completed"]
    target = seed.upcoming_start(GAP_NOW)

    await seed.refresh_upcoming_sessions(seed.Seeder(crm, domain="bma.test", apply=False), GAP_NOW)
    out = capsys.readouterr().out
    assert crm.writes == []
    assert out.count("would move") == len(with_sessions)
    assert "would move Brightline Bakehouse's next session from 2026-11-21 15:00:00" in out

    await seed.refresh_upcoming_sessions(seed.Seeder(crm, domain="bma.test", apply=True), GAP_NOW)
    assert len(crm.writes) == len(with_sessions)
    for _verb, entity, _id, payload in crm.writes:
        assert entity == "CSession"
        assert set(payload) == {"name", "dateStart", "dateEnd"}, "status and the rest untouched"
        assert payload["dateStart"] == target.strftime("%Y-%m-%d %H:%M:%S")
    for company in with_sessions:
        (session,) = _scheduled(crm, company)
        assert session["name"] == f"{target:%Y-%m-%d} - {company}"
        assert session["dateEnd"] == (target + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
    completed = [s for s in crm.rows["CSession"].values() if s["status"] == "Completed"]
    assert all(s["dateStart"].startswith("2026-10-") for s in completed)

    crm.writes.clear()
    later_same_day = GAP_NOW + timedelta(minutes=20)
    await seed.refresh_upcoming_sessions(
        seed.Seeder(crm, domain="bma.test", apply=True), later_same_day)
    assert crm.writes == [], "a second run the same day changes nothing"
    assert "— current" in capsys.readouterr().out


@pytest.mark.asyncio
async def test_only_the_latest_scheduled_client_session_moves(capsys):
    seed = _load("seed_training_data")
    crm = _gap_crm(seed)
    eng = next(r for r in crm.rows["CEngagement"].values()
               if r["name"] == "Brightline Bakehouse — Mentoring")
    older = crm.add("CSession", name="2026-11-07 - Brightline Bakehouse", engagementId=eng["id"],
                    dateStart="2026-11-07 15:00:00", status="Scheduled",
                    sessionType="Client Session")
    other_kind = crm.add("CSession", name="Ambassador visit", engagementId=eng["id"],
                         dateStart="2026-12-01 15:00:00", status="Scheduled",
                         sessionType="Ambassador Contact")

    await seed.refresh_upcoming_sessions(seed.Seeder(crm, domain="bma.test", apply=True), GAP_NOW)
    moved = {w[2] for w in crm.writes}
    assert older["id"] not in moved and other_kind["id"] not in moved
    assert crm.rows["CSession"][older["id"]]["dateStart"] == "2026-11-07 15:00:00"
    assert "Brightline Bakehouse: 1 other Scheduled session(s) left as they are" in \
        capsys.readouterr().out


@pytest.mark.asyncio
async def test_an_engagement_without_a_scheduled_session_is_reported_not_given_one(capsys):
    seed = _load("seed_training_data")
    crm = _gap_crm(seed)
    for session in _scheduled(crm, "Copperkettle Brewing"):
        session["status"] = "Completed"
    before = len(crm.rows["CSession"])
    await seed.refresh_upcoming_sessions(seed.Seeder(crm, domain="bma.test", apply=True), GAP_NOW)
    assert len(crm.rows["CSession"]) == before
    assert "! Copperkettle Brewing: no Scheduled client session to move ahead" in \
        capsys.readouterr().out


def _reset_script():
    path = ROOT / "scripts" / "sandbox" / "reset_crm_sandbox.py"
    spec = importlib.util.spec_from_file_location("reset_crm_sandbox_gap", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


@pytest.mark.parametrize("capture_hour", [0, 4, 9, 15, 23])
def test_the_next_session_stays_ahead_under_the_nightly_date_shift(capture_hour):
    """A session made on the capture evening is ahead at every hour of the
    next twelve weeks, with the reset at 09:00 UTC each morning moving it by
    the whole weeks since the capture (the reset script's own count)."""
    seed = _load("seed_training_data")
    reset = _reset_script()
    capture = datetime(2026, 12, 21, capture_hour, 50, tzinfo=timezone.utc)
    session = seed.upcoming_start(capture)
    stamp = capture.replace(tzinfo=None).strftime(reset.CAPTURED_FORMAT)

    weeks = 0  # until the first reset after the capture, the capture's dates
    nearest = timedelta(days=365)
    hour = capture
    while hour < capture + timedelta(weeks=12):
        hour += timedelta(hours=1)
        if hour.hour == 9:  # the scheduled restore, 09:00 UTC
            weeks = reset.weeks_since(stamp, hour.replace(tzinfo=None))
        shifted = session + timedelta(weeks=weeks)
        assert shifted > hour, f"the next session fell behind at {hour}"
        nearest = min(nearest, shifted - hour)
    assert nearest >= timedelta(hours=24), "always at least a day ahead"


# --- co-mentors on the seeded sessions (#176) --------------------------------


@pytest.mark.asyncio
async def test_seeded_sessions_carry_the_mentor_and_every_comentor():
    seed = _load("seed_training_data")

    class Crm(FakeCrm):
        async def list_related(self, entity, record_id, link, select="id", max_size=200, **_):
            assert link == "additionalMentors"
            return {"list": [{"id": "p2", "name": "Joe Mentor", "assignedUsersIds": ["u-joe"]}]}

    crm = Crm()
    crm.rows["CSession"] = {}
    s = seed.Seeder(crm, domain="bma.test", apply=True)
    from datetime import datetime, timezone

    await seed.seed_sessions(s, "E1", "Ashgrove Cabinetry", 2, datetime(2026, 12, 29, tzinfo=timezone.utc),
                             {"matt.mentor": "u-matt"}, "matt.mentor")
    rows = list(crm.rows["CSession"].values())
    assert len(rows) == 3
    assert all(r["assignedUserId"] == "u-matt" and r["assignedUsersIds"] == ["u-matt", "u-joe"] for r in rows)


@pytest.mark.asyncio
async def test_the_showcase_script_gives_a_comentor_the_sessions_merge_only():
    deepen = _load("deepen_showcase_records")
    crm = FakeCrm()
    crm.rows.update({"CEngagement": {}, "CSession": {}})
    eng = crm.add("CEngagement", name="Ashgrove Cabinetry — Mentoring", assignedUsersIds=["u-matt"])
    crm.add("CMentorProfile", name="Joe Mentor", assignedUsersIds=["u-joe"])
    mine = crm.add("CSession", name="s1", engagementId=eng["id"], assignedUsersIds=["u-matt"])
    other = crm.add("CSession", name="s2", engagementId="another", assignedUsersIds=["u-matt"])

    await deepen.stamp_comentor(deepen.Deepener(crm, apply=False), eng["name"], "Joe Mentor")
    assert crm.writes == []
    await deepen.stamp_comentor(deepen.Deepener(crm, apply=True), eng["name"], "Joe Mentor")
    assert eng["assignedUsersIds"] == mine["assignedUsersIds"] == ["u-matt", "u-joe"]
    assert other["assignedUsersIds"] == ["u-matt"]


# --- the summary example is dated again at each capture (#152) -----------------


@pytest.mark.asyncio
async def test_the_summary_example_is_moved_back_to_three_days_ago():
    from datetime import datetime, timedelta, timezone

    from portal.needs import SUMMARY_DAYS

    home = _load("home_needs_examples")
    crm = FakeCrm()
    crm.rows.update({"CEngagement": {}, "CSession": {}})
    eng = crm.add("CEngagement", name=home.SUMMARY_ENGAGEMENT)
    held = crm.add("CSession", name=home.SUMMARY_SESSION, engagementId=eng["id"],
                   dateStart="2026-12-22 15:00:00", dateEnd="2026-12-22 16:00:00")
    now = datetime(2026, 12, 31, 3, 0, tzinfo=timezone.utc)

    assert (await home.summary_session(crm, False, now)).startswith("move the summary example")
    assert crm.writes == []
    await home.summary_session(crm, True, now)
    assert (held["dateStart"], held["dateEnd"]) == ("2026-12-28 15:00:00", "2026-12-28 16:00:00")
    writes = len(crm.writes)
    again = await home.summary_session(crm, True, now + timedelta(hours=2))
    assert again.startswith("summary example already on") and len(crm.writes) == writes
    # Oldest just before the next weekly shift takes hold at 09:00 UTC.
    assert home.DAYS_AGO + 1 + 7 + 1 <= SUMMARY_DAYS
