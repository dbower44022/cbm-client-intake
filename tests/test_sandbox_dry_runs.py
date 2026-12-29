"""The dry runs of two training scripts say "nothing left" (topic 142, repair R8).

``enrich_training_data.py`` and ``deepen_showcase_records.py`` printed a line
for work already done, so a complete system read 17 and 30 changes. Their dry
runs now compare with the CRM before they report.

Two things are proven against a fake CRM:

* **An apply writes exactly what it wrote before the repair.** Every write of
  an apply on an incomplete system, and of a second apply on the then complete
  system, is compared with ``tests/fixtures/*_apply_before_142.json``,
  recorded from the scripts as they stood at commit ``a653cf94`` (before the
  repair) with this same fake and the same fixed time. Do not regenerate
  those files from the current scripts: they are the "before".
* **A dry run reports only what is left**: everything on an incomplete system,
  nothing on a complete one, and it writes nothing.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
from datetime import datetime, timezone

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
NOW = datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc)

CLEVELAND = "https://crm.clevelandbusinessmentors.org"
BOSTON = "https://crm.bbmentors.org"


def _load(name: str):
    sys.path.insert(0, str(ROOT / "scripts" / "sandbox"))
    path = ROOT / "scripts" / "sandbox" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


class FakeCrm:
    """Enough of EspoClient for both scripts. Records every write in order."""

    #: What ``Deepener.pick`` chooses from: a few fields with options.
    DEFS = {
        "Contact": {"fields": {"salutationName": {"options": ["", "Mr.", "Ms."]},
                               "cMeetingPreference": {"options": ["Video", "In Person"]}}},
        "CClientProfile": {"fields": {"salesChannels": {"options": [
            "Retail Storefront", "Wholesale to Other Businesses", "Online"]}}},
        "CEngagement": {"fields": {"meetingCadence": {"options": ["Weekly", "Monthly"]}}},
        "CMentorProfile": {"fields": {"fluentLanguages": {"options": ["English", "Spanish"]}}},
        "CPartnerProfile": {"fields": {"partnershipType": {"options": ["Referral Partner"]}}},
        "CEventRegistration": {"fields": {"attendanceStatus": {"options": ["Registered", "Attended"]}}},
    }

    def __init__(self) -> None:
        self.rows: dict[str, dict[str, dict]] = {}
        self.links: dict[tuple[str, str, str], set[str]] = {}
        self.writes: list[list] = []
        self.reads = 0
        self._n = 0

    def add(self, entity: str, **row) -> dict:
        self._n += 1
        row.setdefault("id", f"{entity.lower()}-{self._n}")
        self.rows.setdefault(entity, {})[row["id"]] = row
        return row

    def named(self, entity: str, name: str) -> dict:
        return next(r for r in self.rows[entity].values() if r.get("name") == name)

    # The signatures below are EspoClient's own, so a call the real client
    # would refuse fails here too.
    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0,
                   order_by=None, order=None):
        self.reads += 1
        rows = list(self.rows.get(entity, {}).values())
        for clause in where or []:
            rows = [r for r in rows if r.get(clause["attribute"]) == clause["value"]]
        return {"list": [dict(r) for r in rows[offset:offset + max_size]], "total": len(rows)}

    async def find_one(self, entity, attribute, value, select="id"):
        data = await self.list(entity, where=[{"type": "equals", "attribute": attribute,
                                               "value": value}], max_size=1)
        return (data["list"] or [None])[0]

    async def get(self, entity, record_id, select=None):
        self.reads += 1
        return dict(self.rows.get(entity, {}).get(record_id) or {})

    async def create(self, entity, payload):
        self.writes.append(["create", entity, dict(payload)])
        row = dict(payload)
        if entity == "Contact" and "name" not in row:
            row["name"] = f"{row.get('firstName', '')} {row.get('lastName', '')}".strip()
        return dict(self.add(entity, **row))

    async def update(self, entity, record_id, payload):
        self.writes.append(["update", entity, record_id, dict(payload)])
        self.rows[entity][record_id].update(payload)
        return {}

    async def relate(self, entity, record_id, link, related_id):
        self.writes.append(["relate", entity, record_id, link, related_id])
        self.links.setdefault((entity, record_id, link), set()).add(related_id)

    async def list_related(self, entity, record_id, link, *, select=None, max_size=200):
        self.reads += 1
        ids = self.links.get((entity, record_id, link), set())
        return {"list": [{"id": i} for i in sorted(ids)]}

    async def metadata(self, key):
        if key == "entityDefs":
            return self.DEFS
        if key == "entityDefs.CEventPresenter":
            return {"fields": {"name": {}}}
        if key == "entityDefs.CEvent.links":
            return {"partnerProfiles": {"entity": "CPartnerProfile"},
                    "sponsorProfiles": {"entity": "CSponsorProfile"},
                    "eventPresenters": {"entity": "CEventPresenter"}}
        if key == "entityDefs.CEvent.fields":
            return {"name": {}, "showPresenterBios": {}, "topics": {"type": "multiEnum"}}
        if key == "entityDefs.CAmbassadorActivity.fields":
            return {"name": {}, "submissionReference": {}}
        return None

    async def metadata_enum_options(self, entity, field):
        if (entity, field) == ("CEvent", "topics"):
            return ["Business Fundamentals", "Marketing & Sales", "Finance & Accounting",
                    "Leadership & People", "Operations", "Technology & Digital"]
        return None

    async def download_attachment(self, attachment_id):
        return b"png", "image/png"

    async def upload_attachment(self, **kwargs):
        self.writes.append(["upload", kwargs["filename"]])
        return "att-copy"


def seeded() -> FakeCrm:
    """The CRM as ``seed_training_data.py`` leaves it: the records, and none
    of what the two scripts under test add."""
    crm = FakeCrm()
    for who in ("Joe Mentor", "Matt Mentor", "Terrence Boyd", "Dana Whitcomb", "Eleanor Harrowgate"):
        crm.add("Contact", name=who, emailAddress=who.lower().replace(" ", ".") + "@x.test")
    for company in ("Brightline Bakehouse", "Cuyahoga Small Business Alliance"):
        crm.add("Account", name=company)
    crm.add("CClientProfile", name="Brightline Bakehouse — Client Profile")
    for mentor in ("Joe Mentor", "Matt Mentor", "Sally Sponsor"):
        crm.add("CMentorProfile", name=mentor, assignedUsersIds=[f"user-{mentor.split()[0].lower()}"])
    terrence = crm.named("Contact", "Terrence Boyd")
    crm.add("CPartnerProfile", name="Cuyahoga Small Business Alliance",
            primaryPartnercontactId=terrence["id"], assignedUsersIds=["user-pm"], teamsIds=["team-p"])
    for partner in ("Northgate Chamber of Commerce", "Maple Ridge Enterprise Center"):
        crm.add("CPartnerProfile", name=partner)
    for funder in ("Harrowgate Family Trust", "Blue Heron Foundation", "Cedarcrest Charitable Fund"):
        crm.add("CSponsorProfile", name=funder)
    for business in ("Brightline Bakehouse", "Copperkettle Brewing", "Halstead Print Works",
                     "Nightjar Studios", "Whitmore Automotive", "Ashgrove Cabinetry",
                     "Riverbend Cycles", "Salt & Sable Catering"):
        crm.add("CEngagement", name=f"{business} — Mentoring")
    brightline = crm.named("CEngagement", "Brightline Bakehouse — Mentoring")
    for n in range(3):
        crm.add("CSession", name=f"2026-0{n + 1}-10 - Brightline Bakehouse", engagementId=brightline["id"])
    return crm


async def run_enrich(module, crm: FakeCrm, *, apply: bool, admin="same"):
    """``admin`` is the administrator's client for the presenter part (repair
    R7). By default the same fake serves as both, as one CRM does; ``None``
    is a run without the administrator sign-in."""
    e = module.Enricher(crm, apply=apply, admin=crm if admin == "same" else admin)
    await module.add_threads(e, NOW)
    await module.add_domain_sessions(e, NOW)
    await module.add_contributions(e, NOW)
    await module.add_events(e, NOW)
    await module.add_event_showcase(e)
    await module.add_notes_and_referrals(e)
    await module.add_ambassador_activity(e, NOW)
    return e


async def run_deepen(module, crm: FakeCrm, *, apply: bool):
    d = module.Deepener(crm, apply=apply)
    await d.load()
    await module.fill_contacts(d, NOW)
    await module.fill_company(d)
    await module.fill_client_profile(d)
    await module.fill_engagement(d, NOW)
    await module.fill_mentor(d, NOW)
    await module.fill_partner_and_funder(d, NOW)
    await module.fill_contact_relationships(d)
    await module.fill_photo_and_registrations(d, NOW)
    return d


async def both_applies(name: str) -> dict:
    """The writes of an apply on the seeded CRM, then of a second apply."""
    module = _load(name)
    run = run_enrich if name == "enrich_training_data" else run_deepen
    crm = seeded()
    if name == "deepen_showcase_records":
        await run_enrich(_load("enrich_training_data"), crm, apply=True)   # its events and threads
        crm.writes.clear()
    await run(module, crm, apply=True)
    first = json.loads(json.dumps(crm.writes))
    crm.writes.clear()
    await run(module, crm, apply=True)
    return {"incomplete": first, "complete": json.loads(json.dumps(crm.writes))}


# --- an apply writes what it wrote before ------------------------------------


@pytest.mark.parametrize("name", ["enrich_training_data", "deepen_showcase_records"])
async def test_an_apply_issues_the_writes_it_issued_before_the_repair(name):
    before = json.loads((FIXTURES / f"{name}_apply_before_142.json").read_text())
    assert len(before["incomplete"]) > 25, "the 'before' is a real run, not an empty one"
    now = await both_applies(name)
    if name == "deepen_showcase_records":
        # #176 added one thing: the co-mentors' access, merged on the first
        # apply and never written again. Everything else is as it was.
        given = [w for w in now["incomplete"] if w[0] == "update" and set(w[3]) == {"assignedUsersIds"}]
        assert [w[1] for w in given] == ["CEngagement"] + ["CSession"] * 3 + ["CEngagement"]
        now["incomplete"] = [w for w in now["incomplete"] if w not in given]
    # Repair R7 changed one thing in the enrichment's recording of an apply on
    # an incomplete system: the biographies tick is now its own update, by the
    # administrator, after the topics update. That comparison is made, write
    # for write, in ``tests/test_enrich_presenters_as_admin.py``.
    if name != "enrich_training_data":
        assert now["incomplete"] == before["incomplete"]
    assert now["complete"] == before["complete"]


# --- a dry run reports only what is left -------------------------------------


async def test_enrich_dry_run_reports_everything_on_an_incomplete_system(capsys):
    enrich = _load("enrich_training_data")
    crm = seeded()
    e = await run_enrich(enrich, crm, apply=False)
    assert crm.writes == [], "a dry run writes nothing"
    assert len(e.did) >= 20
    assert all(line.startswith("  would ") for line in capsys.readouterr().out.splitlines() if line.strip())
    for wanted in ("add thread", "add partner session", "add contribution", "add event",
                   "note on Brightline Bakehouse — Mentoring",
                   "credit Ashgrove Cabinetry — Mentoring to Cuyahoga Small Business Alliance",
                   "add ambassador report AMB-SEED0001"):
        assert any(wanted in line for line in e.did), wanted


async def test_enrich_dry_run_reports_nothing_on_a_complete_system(capsys):
    enrich = _load("enrich_training_data")
    crm = seeded()
    await run_enrich(enrich, crm, apply=True)
    crm.writes.clear()
    capsys.readouterr()

    e = await run_enrich(enrich, crm, apply=False)
    out = capsys.readouterr().out
    assert e.did == [], f"nothing left to do, but: {e.did}"
    assert crm.writes == []
    assert "would" not in out
    # What is already there is still said, as information, and not counted.
    assert "thread on Brightline Bakehouse — Mentoring already complete (5 messages)" in out
    assert "partner already has 5 sessions" in out      # four, and the Ambassador Contact
    assert "funder already has 4 sessions" in out
    assert out.count("already there") == 4


async def test_enrich_dry_run_names_only_the_note_and_credit_that_differ():
    enrich = _load("enrich_training_data")
    crm = seeded()
    await run_enrich(enrich, crm, apply=True)
    crm.named("CEngagement", "Nightjar Studios — Mentoring")["description"] = "Changed by a test."
    crm.named("CEngagement", "Riverbend Cycles — Mentoring")["referringPartnerId"] = None
    crm.writes.clear()

    e = await run_enrich(enrich, crm, apply=False)
    assert e.did == ["note on Nightjar Studios — Mentoring",
                     "credit Riverbend Cycles — Mentoring to Cuyahoga Small Business Alliance"]
    assert crm.writes == []


async def test_enrich_reads_a_note_as_a_reader_would():
    """The CRM hands text back with its line endings and trailing space
    changed, and an empty value as null; neither is a difference."""
    enrich = _load("enrich_training_data")
    assert enrich.same_text("Check in before Q4.\r\n", "Check in before Q4.")
    assert enrich.same_text(None, "")
    assert not enrich.same_text("Check in before Q4", "Check in before Q4.")


async def test_deepen_dry_run_reports_everything_on_an_incomplete_system(capsys):
    deepen = _load("deepen_showcase_records")
    crm = seeded()
    await run_enrich(_load("enrich_training_data"), crm, apply=True)
    crm.writes.clear()
    capsys.readouterr()

    d = await run_deepen(deepen, crm, apply=False)
    out = capsys.readouterr().out
    assert crm.writes == [], "a dry run writes nothing"
    assert out.count("would fill ") == 14
    assert out.count("would relate ") == 16
    # Matt on Brightline and its three sessions, Joe on Ashgrove (#176).
    assert out.count("would give ") == 5
    assert d.changes == 14 + 16 + 5 + 1 + 3  # and the photo and three registrations
    # A dry run names the fields that differ.
    assert "would fill Account/Brightline Bakehouse (" in out and "fields differ: " in out


async def test_deepen_dry_run_reports_nothing_on_a_complete_system(capsys):
    deepen = _load("deepen_showcase_records")
    crm = seeded()
    await run_enrich(_load("enrich_training_data"), crm, apply=True)
    await run_deepen(deepen, crm, apply=True)
    crm.writes.clear()
    capsys.readouterr()

    d = await run_deepen(deepen, crm, apply=False)
    out = capsys.readouterr().out
    assert d.changes == 0, out
    assert crm.writes == []
    assert "would" not in out


async def test_deepen_dry_run_names_the_one_field_and_the_one_link_that_differ(capsys):
    deepen = _load("deepen_showcase_records")
    crm = seeded()
    await run_enrich(_load("enrich_training_data"), crm, apply=True)
    await run_deepen(deepen, crm, apply=True)
    company = crm.named("Account", "Brightline Bakehouse")
    company["sicCode"] = "0000"
    engagement = crm.named("CEngagement", "Brightline Bakehouse — Mentoring")
    crm.links[("CEngagement", engagement["id"], "additionalMentors")].clear()
    crm.writes.clear()
    capsys.readouterr()

    d = await run_deepen(deepen, crm, apply=False)
    lines = [line.strip() for line in capsys.readouterr().out.splitlines() if "would" in line]
    assert lines == [
        "would fill Account/Brightline Bakehouse (1 of 22 fields differ: sicCode)",
        "would relate CEngagement/Brightline Bakehouse — Mentoring .additionalMentors -> Matt Mentor",
    ]
    assert d.changes == 2 and crm.writes == []


@pytest.mark.parametrize("have,want,same", [
    (None, "", True), ("", None, True), ([], None, True),
    ("a\r\nb  ", "a\nb", True), ("a", "b", False),
    (640000.0, 640000, True), ("6", 6, True), (7, 6, False),
    (["B", "A"], ["A", "B"], True), (["A"], ["A", "B"], False), (None, ["A"], False),
    (True, True, True), (None, True, False), (False, True, False), (1, True, True),
])
def test_deepen_compares_a_value_as_a_reader_would(have, want, same):
    assert _load("deepen_showcase_records").same_value(have, want) is same


async def test_a_record_that_cannot_be_read_is_reported_not_passed_over(capsys):
    """When in doubt the dry run says there is work, never "nothing left"."""
    deepen = _load("deepen_showcase_records")
    from core.espo import EspoError

    crm = seeded()
    await run_enrich(_load("enrich_training_data"), crm, apply=True)
    await run_deepen(deepen, crm, apply=True)

    async def refused(entity, record_id, select=None):
        raise EspoError("get refused: 403")

    crm.get = refused
    capsys.readouterr()
    d = deepen.Deepener(crm, apply=False)
    await d.load()
    await deepen.fill_company(d)
    assert d.changes == 1
    assert "could not be read" in capsys.readouterr().out


# --- which CRM either script may write to ------------------------------------


@pytest.mark.parametrize("name", ["enrich_training_data", "deepen_showcase_records"])
@pytest.mark.parametrize("base", [CLEVELAND, BOSTON])
async def test_a_production_crm_is_refused_before_any_request(name, base, monkeypatch, capsys):
    module = _load(name)
    targets = module.sandbox_targets if name == "enrich_training_data" else module.targets
    monkeypatch.setattr(targets, "api_connection", lambda path: (base, "KEY", 30))

    def no_client(*_args, **_kwargs):
        raise AssertionError("a connection was opened to a refused CRM")

    monkeypatch.setattr(module, "EspoClient", no_client)
    monkeypatch.setattr(sys, "argv", [f"{name}.py", "--apply"])
    assert await module.main() == 2
    assert capsys.readouterr().out.startswith("REFUSING")
