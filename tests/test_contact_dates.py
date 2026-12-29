"""What moves the last contact date (#164, ruling DR18): the session saves,
the mail sync, and the operation that catches up on email already stored."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from comms import contact_dates as cd, crm, sync
from comms.store import ACTION_EXCLUDE, MemoryCommsStore
from core.config import Settings, get_settings
from core.espo import EspoError
from sessions import service
from sessions.config import MENTOR, PARTNER, SPONSOR
from setup import jobs

from tests.test_comms_sync import Cfg, FakeEspo, FakeGmail, raw_message
from tests.test_sessions import Fake

BOB, CO = "bob.mentor@cbmentors.org", "co.mentor@cbmentors.org"
CLIENT = "james@acme.test"
SENT = "2026-05-28 20:26:40"   # raw_message's internalDate
ENG = ("CEngagement", "E1")


def stamp(days: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")


@pytest.fixture
def rules(monkeypatch):
    monkeypatch.setenv("CONTACT_DATE_RULES", "true")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
    cd._planned = None


# --- sessions -------------------------------------------------------------------

DOMAIN = [(MENTOR, "E1"), (PARTNER, "P1"), (SPONSOR, "S1")]


async def _create(cfg, rid, fake=None, **changes):
    fake = fake or Fake()
    await service.create_session(cfg, fake, rid, {"name": "Call", **changes})
    return fake.records.get((cfg.parent_entity, rid), {}).get(cfg.last_contact_attr)


async def _update(cfg, rid, before, stored=None, **changes):
    fake = Fake(records={
        ("CSession", "s1"): {cfg.session_parent_fk: rid, **before},
        (cfg.parent_entity, rid): {cfg.last_contact_attr: stored}})
    await service.update_session(cfg, fake, "s1", changes)
    return fake.records[(cfg.parent_entity, rid)][cfg.last_contact_attr]


def today(cfg) -> str:
    return service._fmt_last_contact(cfg, datetime.now(timezone.utc), rules=True)[:10]


@pytest.mark.parametrize("cfg,rid", DOMAIN)
async def test_a_session_created_for_next_month_moves_the_date_to_today(rules, cfg, rid):
    got = await _create(cfg, rid, status="Scheduled", dateStart=stamp(30))
    assert got[:10] == today(cfg)


async def test_a_past_session_recorded_today_is_a_contact_today(rules):
    assert (await _create(MENTOR, "E1", status="Completed", dateStart=stamp(-9)))[:10] == today(MENTOR)


@pytest.mark.parametrize("status", ["Cancelled", "No Show", "Something new"])
@pytest.mark.parametrize("cfg,rid", DOMAIN)
async def test_a_session_that_did_not_take_place_moves_nothing(rules, cfg, rid, status):
    assert await _create(cfg, rid, status=status, dateStart=stamp(-1)) is None
    assert await _update(cfg, rid, {"status": status, "dateStart": stamp(-1)}, status=status) is None


@pytest.mark.parametrize("cfg,rid", DOMAIN)
async def test_completing_moves_the_date_to_the_day_it_was_held(rules, cfg, rid):
    held = stamp(-3)
    got = await _update(cfg, rid, {"status": "Scheduled", "dateStart": held}, status="Completed")
    assert got == service._fmt_last_contact(cfg, service._parse_stamp(held), rules=True)


async def test_a_save_that_leaves_a_session_scheduled_moves_nothing(rules):
    assert await _update(MENTOR, "E1", {"status": "Scheduled", "dateStart": stamp(-3)},
                         sessionNotes="x") is None


async def test_an_older_meeting_never_replaces_a_newer_date(rules):
    newer = stamp(-1)
    assert await _update(MENTOR, "E1", {"status": "Scheduled", "dateStart": stamp(-5)},
                         stored=newer, status="Completed") == newer


async def test_a_completed_session_dated_ahead_never_moves_the_date_ahead(rules):
    assert await _update(MENTOR, "E1", {"status": "Scheduled", "dateStart": stamp(5)},
                         status="Completed") is None


async def test_an_ambassador_contact_moves_nothing(rules):
    kind = {"sessionType": "Ambassador Contact"}
    assert await _create(PARTNER, "P1", status="Completed", dateStart=stamp(-1), **kind) is None
    assert await _update(MENTOR, "E1", {"status": "Scheduled", "dateStart": stamp(-1), **kind},
                         status="Completed") is None


async def test_a_refused_date_never_fails_the_save(rules):
    class Refuses(Fake):
        async def update(self, entity, record_id, payload):
            if "lastContactDate" in payload:
                raise EspoError("HTTP 403")
            return await super().update(entity, record_id, payload)

    fake = Refuses()
    session = await service.create_session(MENTOR, fake, "E1", {"name": "Call", "status": "Scheduled"})
    assert session["id"]


async def test_switch_off_is_the_behaviour_before_it():
    assert await _create(MENTOR, "E1", status="Scheduled", dateStart=stamp(30)) is None
    held = stamp(-2)
    assert await _create(MENTOR, "E1", status="Cancelled", dateStart=held) == held
    assert await _update(MENTOR, "E1", {"status": "Scheduled", "dateStart": held}, sessionNotes="x") == held


def test_a_day_field_holds_the_chapters_day_not_tomorrow():
    evening = datetime(2026, 12, 23, 2, 0, tzinfo=timezone.utc)   # 9 pm on the 22nd
    assert service._fmt_last_contact(PARTNER, evening, rules=True) == "2026-12-22"
    assert service._fmt_last_contact(PARTNER, evening) == "2026-12-23"


# --- the mail sync --------------------------------------------------------------

class On(Cfg):
    contact_date_rules = True


class Counting(FakeEspo):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.date_calls = []

    async def get(self, entity, record_id, select=None):
        if select in ("lastContactDate", "lastContacted"):
            self.date_calls.append(("get", record_id))
        return await super().get(entity, record_id, select)

    async def update(self, entity, record_id, payload):
        if set(payload) & {"lastContactDate", "lastContacted"}:
            self.date_calls.append(("update", record_id))
        return await super().update(entity, record_id, payload)


def scope(mailbox=BOB, entity="CEngagement", rid="E1", **kw):
    return crm.MailboxScope(
        mailbox=mailbox, manager_name="M", owner_user_id="u1", internal_domains={"cbmentors.org"},
        records=[crm.RecordRef(entity=entity, id=rid, name="Acme", contact_ids={"c1"},
                               addresses={CLIENT}, **kw)])


async def _sync(espo, sc, *messages, store=None, cfg=On):
    gmail = FakeGmail(sc.mailbox, {m["id"]: m for m in messages})
    return await sync.sync_mailbox(gmail, espo, store or MemoryCommsStore(), sc, cfg)


@pytest.mark.parametrize("entity,rid,field,want", [
    ("CEngagement", "E1", "lastContactDate", SENT),
    ("CPartnerProfile", "P1", "lastContacted", SENT[:10]),
    ("CSponsorProfile", "S1", "lastContacted", SENT[:10])])
async def test_an_email_sent_from_gmail_moves_the_date(entity, rid, field, want):
    espo = Counting()
    await _sync(espo, scope(entity=entity, rid=rid), raw_message(frm=BOB, to=CLIENT))
    assert espo.records[(entity, rid)][field] == want


async def test_an_email_the_client_sent_does_not():
    espo = Counting()
    await _sync(espo, scope(), raw_message())
    assert espo.date_calls == []


async def test_a_reply_on_the_thread_to_someone_else_does_not():
    espo = Counting()
    await _sync(espo, scope(), raw_message(),
                raw_message(mid="m2", frm=BOB, to="stranger@else.test", refs="<m1@mail>"))
    assert len([1 for e, _ in espo.records if e == crm.COMMUNICATION]) == 2
    assert espo.date_calls == []


async def test_a_co_mentors_copy_read_first_still_counts_from_the_senders_mailbox():
    espo, store = Counting(), MemoryCommsStore()
    mail = raw_message(frm=BOB, to=f"{CLIENT}, {CO}")
    await _sync(espo, scope(CO), mail, store=store)
    row = next(r for (e, _), r in espo.records.items() if e == crm.COMMUNICATION)
    assert row["direction"] == "Inbound" and espo.date_calls == []
    await _sync(espo, scope(BOB), mail, store=store)
    assert espo.records[ENG]["lastContactDate"] == SENT


async def test_an_older_email_never_replaces_a_newer_date():
    espo = Counting()
    espo.records[ENG] = {"lastContactDate": "2026-06-30 10:00:00"}
    await _sync(espo, scope(), raw_message(frm=BOB, to=CLIENT))
    assert espo.records[ENG]["lastContactDate"] == "2026-06-30 10:00:00"


async def test_many_messages_cost_one_read_and_one_write_a_record():
    espo = Counting()
    await _sync(espo, scope(), *(raw_message(mid=f"m{n}", frm=BOB, to=CLIENT) for n in range(5)))
    assert espo.date_calls == [("get", "E1"), ("update", "E1")]


async def test_a_conversation_removed_from_the_record_does_not_count():
    espo, store = Counting(), MemoryCommsStore()
    await _sync(espo, scope(), raw_message(), store=store)
    conv = next(i for e, i in espo.records if e == crm.CONVERSATION)
    await store.set_override("CEngagement", "E1", conv, ACTION_EXCLUDE, "bob")
    await sync.ingest_message(espo, store, scope(), sync.parse_message(
        raw_message(mid="m2", frm=BOB, to=CLIENT)), contact_dates=(dates := {}))
    assert dates == {}


async def test_a_former_contact_counts_only_while_they_were_one():
    sc = scope()
    sc.records[0].addresses, sc.records[0].former = set(), {CLIENT: ("2026-05-01", "c1")}
    assert cd.written_to(sc, BOB, [CLIENT], "2026-04-30 10:00:00")
    assert not cd.written_to(sc, BOB, [CLIENT], "2026-05-02 10:00:00")


async def test_a_refused_date_never_fails_the_sync():
    class Refuses(FakeEspo):
        async def update(self, entity, record_id, payload):
            if "lastContactDate" in payload:
                raise EspoError("HTTP 403")
            return await super().update(entity, record_id, payload)

    stats = await _sync(Refuses(), scope(), raw_message(frm=BOB, to=CLIENT))
    assert stats["stored"] == 1 and stats["failed"] == 0


async def test_switch_off_the_sync_writes_no_date():
    espo = Counting()
    await _sync(espo, scope(), raw_message(frm=BOB, to=CLIENT), cfg=Cfg)
    assert espo.date_calls == []


# --- Bring last contact dates up to date ---------------------------------------------

class Crm(Counting):
    """Two managers: Bob with a client and a partner, Co on the same client."""

    def __init__(self):
        contact = [{"id": "c1", "name": "James Koran", "emailAddress": CLIENT}]
        super().__init__({
            crm.MENTOR_PROFILE: [
                {"id": "mp1", "name": "Bob Mentor", "cbmEmail": BOB, "assignedUserId": "u1"},
                {"id": "mp2", "name": "Co Mentor", "cbmEmail": CO, "assignedUserId": "u2"}],
            ("CMentorProfile", "mp1", "engagements1"): [
                {"id": "E1", "name": "Acme", "engagementStatus": "Active"}],
            ("CMentorProfile", "mp2", "engagements"): [
                {"id": "E1", "name": "Acme", "engagementStatus": "Active"}],
            ("CMentorProfile", "mp1", "managedPartners"): [
                {"id": "P1", "name": "Bank", "partnershipStatus": "Active"}],
            ("CEngagement", "E1", "engagementContacts"): contact,
            ("CPartnerProfile", "P1", "contacts"): contact,
        })
        self.reads = []
        self.records.update({
            ENG: {"engagementStatus": "Active", "lastContactDate": stamp(-70)},
            ("CPartnerProfile", "P1"): {"partnershipStatus": "Active",
                                        "partnershipStartDate": "2025-01-01"}})
        self.mail(BOB, CLIENT, -40)
        self.mail(CLIENT, BOB, -1)                               # the client wrote: not contact
        self.mail(CO, f"other@x.test, {CLIENT}", -5, "Inbound")  # stored from another's mailbox

    def mail(self, frm, to, days, direction="Outbound"):
        n = len(self.records)
        self.records[(crm.COMMUNICATION, f"m{n}")] = {
            "fromAddress": frm, "toAddresses": to, "ccAddresses": "", "direction": direction,
            "sentAt": stamp(days), crm.CONVERSATION_FK: f"v{n}"}

    async def list(self, entity, *, where=None, **kw):
        ids = next((c["value"] for c in where or [] if c["type"] == "in"), None)
        got = await super().list(entity, where=[c for c in where or [] if c["type"] == "equals"], **kw)
        if ids is not None:
            got["list"] = [r for r in got["list"] if r["id"] in ids]
        return got

    async def app_user(self):
        edit = {"edit": "all"}
        return {"acl": {"table": {e: edit for e in cd._ENTITIES}, "fieldTable": {}}}


@pytest.fixture
def job(monkeypatch):
    fake = Crm()
    monkeypatch.setattr(cd, "_job_client", lambda settings: fake)
    return fake, Settings(_env_file=None)


async def test_the_dry_run_counts_and_writes_nothing(job, caplog):
    fake, settings = job
    with caplog.at_level("INFO"):
        text = await cd.job_dry_run(settings)
    assert fake.date_calls == []
    assert text.startswith("2 record(s) would move")
    assert "Clients: 1" in text and "Partners: 1" in text and "Funders: 0" in text
    assert "would move 31 to 90 days: 1" in text      # 70 days ago to 5
    assert "had no last contact date: 1" in text
    assert "No contact reminders cleared, at today's 21 days: 1" in text
    assert "past 31 days without contact: 1; past 60 days: 1" in text   # the client
    assert "past 31 days without contact: 0; past 60 days: 1" in text   # the partner, 40 days
    assert "may change funders: yes" in text
    for name in ("Acme", "Bank", "James", "Bob", CLIENT):
        assert name not in text and name not in caplog.text


async def test_the_apply_writes_the_plan_once_and_records_old_and_new(job):
    fake, settings = job
    old = fake.records[ENG]["lastContactDate"]
    plan = await cd.job_dry_run(settings)
    assert f"CEngagement/E1: {old} -> " in plan
    done = await cd.job_apply(settings)
    new = fake.records[ENG]["lastContactDate"]
    assert new[:10] == stamp(-5)[:10] and f"CEngagement/E1: {old} -> {new}" in done
    assert "CPartnerProfile/P1: (empty) -> " in done
    fake.date_calls.clear()
    assert (await cd.job_dry_run(settings)).startswith("0 record(s)")
    assert (await cd.job_apply(settings)).startswith("0 record(s) moved")
    assert fake.date_calls == []


async def test_the_apply_leaves_a_record_that_moved_on_since(job):
    fake, settings = job
    await cd.job_dry_run(settings)
    fake.records[ENG]["lastContactDate"] = newer = stamp(-1)
    assert "1 already on a later date and left" in await cd.job_apply(settings)
    assert fake.records[ENG]["lastContactDate"] == newer


async def test_a_run_that_fails_part_way_says_so_and_can_be_run_again(job, monkeypatch):
    fake, settings = job
    real = fake.update

    async def refuse(entity, record_id, payload):
        if entity == "CPartnerProfile":
            raise EspoError("HTTP 403")
        return await real(entity, record_id, payload)

    monkeypatch.setattr(fake, "update", refuse)
    await cd.job_dry_run(settings)
    text = await cd.job_apply(settings)
    assert text.startswith("1 record(s) moved") and "CPartnerProfile/P1: HTTP 403" in text
    monkeypatch.setattr(fake, "update", real)
    assert (await cd.job_dry_run(settings)).startswith("1 record(s) would move")
    assert (await cd.job_apply(settings)).startswith("1 record(s) moved")


async def test_a_change_the_crm_accepts_and_drops_is_reported(job, monkeypatch):
    fake, settings = job

    async def drop(entity, record_id, payload):
        return {"id": record_id}

    monkeypatch.setattr(fake, "update", drop)
    await cd.job_dry_run(settings)
    text = await cd.job_apply(settings)
    assert text.startswith("0 record(s) moved") and "did not store it" in text


async def test_an_incomplete_read_is_refused_not_reviewed(job, monkeypatch):
    fake, settings = job

    async def down(*a, **kw):
        raise EspoError("HTTP 500")

    monkeypatch.setattr(fake, "list_related", down)
    with pytest.raises(RuntimeError, match="incomplete"):
        await cd.job_dry_run(settings)


def test_a_reminder_is_cleared_only_when_the_new_date_is_inside_the_days():
    def move(old, new, reminded=True):
        return cd.Move("CEngagement", "x", "", "", date(2026, 12, new), None, date(2026, 11, old), reminded)

    day = date(2026, 12, 22)
    assert cd.cleared([move(1, 20)], 21, day) == 1
    assert cd.cleared([move(1, 20, False)], 21, day) == 0      # On-Hold: never listed
    assert cd.cleared([move(1, 1)], 21, day) == 1              # exactly 21 days: not listed
    assert cd.cleared([move(1, 1)], 20, day) == 0


def test_the_job_and_the_switch_are_registered():
    spec = jobs.BY_KEY["contact_dates"]
    assert spec.name == "Bring last contact dates up to date" and spec.mutating and spec.runnable
    assert Settings(_env_file=None).contact_date_rules is False
