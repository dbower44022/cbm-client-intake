"""assignments.stamps — the shared assignment-stamp engine (audit CLI + the
worker's nightly merge-only reconciliation; stamp-drift layer 3)."""

from __future__ import annotations

from core.config import Settings
from core.espo import EspoError
from assignments import stamps


class FakeEspo:
    def __init__(self, engagements=None, records=None, related=None, profiles=None,
                 partners=None, sponsors=None, teams=None, sessions=None):
        self.sessions = sessions or []           # CSession rows (#176)
        self.lists: list[str] = []               # one entry per list request
        self.engagements = engagements or []
        self.profiles = profiles or []           # CMentorProfile roster (phase A)
        self.partners = partners or []           # CPartnerProfile rows (phase C)
        self.sponsors = sponsors or []           # CSponsorProfile rows (phase C)
        self.teams = dict(teams or {})           # team name -> id (phase C)
        self.records = dict(records or {})       # (entity, id) -> dict
        self.related = dict(related or {})       # (entity, id, link) -> [rows]
        self.updates: list[tuple[str, str, dict]] = []

    async def list(self, entity, *, select=None, max_size=200, offset=0, **kw):
        self.lists.append(entity)
        rows = {"CEngagement": self.engagements, "CMentorProfile": self.profiles,
                "CSession": self.sessions,
                "CPartnerProfile": self.partners, "CSponsorProfile": self.sponsors}[entity]
        return {"list": rows[offset:offset + max_size]}

    async def find_one(self, entity, attribute, value, select="id"):
        if entity == "Team" and value in self.teams:
            return {"id": self.teams[value]}
        return None

    async def list_related(self, entity, record_id, link, *, select=None, max_size=50):
        return {"list": self.related.get((entity, record_id, link), [])}

    async def get(self, entity, record_id, select=None):
        return dict(self.records.get((entity, record_id), {}), id=record_id)

    async def update(self, entity, record_id, payload):
        self.updates.append((entity, record_id, dict(payload)))
        self.records.setdefault((entity, record_id), {}).update(payload)
        # A list row or a related row is the same record: keep them in step so
        # a second pass sees what the first wrote (the idempotency tests).
        for rows in (self.engagements, self.profiles, self.partners, self.sponsors, self.sessions,
                     *self.related.values()):
            for row in rows:
                if row.get("id") == record_id:
                    row.update(payload)
        return {"id": record_id}


def _eng(**over):
    base = {
        "id": "E1", "name": "Agape", "engagementStatus": "Active",
        "mentorProfileId": "MP1", "mentorProfileName": "Matt Mentor",
        "primaryEngagementContactId": "C1", "engagementClientId": "CP1",
        "clientOrganizationId": "A1", "assignedUsersIds": ["uM"],
    }
    base.update(over)
    return base


def _fake(**over):
    """A world with one Active engagement: mentor uM, co-mentor uC; the
    engagement carries uM only; C1 empty, CP1 has uM, A1 has a stranger."""
    values = dict(
        engagements=[_eng()],
        records={
            ("CMentorProfile", "MP1"): {"name": "Matt Mentor", "assignedUserId": "uM"},
            ("Contact", "C1"): {"assignedUsersIds": []},
            ("CClientProfile", "CP1"): {"assignedUsersIds": ["uM"]},
            ("Account", "A1"): {"assignedUsersIds": ["uStranger"]},
            ("CEngagement", "E1"): {"assignedUsersIds": ["uM"]},
        },
        related={
            ("CEngagement", "E1", "additionalMentors"): [
                {"name": "Cici Caver", "assignedUsersIds": ["uC"]},
            ],
            ("CEngagement", "E1", "engagementContacts"): [{"id": "C1"}],
        },
    )
    values.update(over)
    return FakeEspo(**values)


def _settings(**over):
    base = dict(espo_dry_run=False, espo_api_key="k")
    base.update(over)
    return Settings(**base)


async def test_entitled_users_mentor_plus_comentors():
    espo = _fake()
    entitled = await stamps.entitled_user_ids(espo, _eng())
    assert entitled == {"uM": "Matt Mentor", "uC": "Cici Caver"}


async def test_related_records_cover_all_client_records():
    espo = _fake()
    recs = await stamps.related_records(espo, _eng())
    assert recs == [
        ("CEngagement", "E1", "engagement"),
        ("Contact", "C1", "contact"),
        ("CClientProfile", "CP1", "client profile"),
        ("Account", "A1", "company"),
    ]


async def test_related_records_linked_company_fallback():
    espo = _fake(records={
        ("CClientProfile", "CP1"): {"linkedCompanyId": "A9", "assignedUsersIds": []},
    })
    recs = await stamps.related_records(espo, _eng(clientOrganizationId=None))
    assert ("Account", "A9", "company") in recs


async def test_reconciliation_merges_only_missing_and_keeps_strangers():
    espo = _fake()
    summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert summary["audited"] == 1 and summary["engagementsHealed"] == 1
    writes = {(e, r): p["assignedUsersIds"] for e, r, p in espo.updates}
    # Engagement + contact + profile get the missing users merged in…
    assert writes[("CEngagement", "E1")] == ["uM", "uC"]
    assert writes[("Contact", "C1")] == ["uM", "uC"]
    assert writes[("CClientProfile", "CP1")] == ["uM", "uC"]
    # …and MERGE-ONLY: the stranger on the Account is kept, never removed.
    assert writes[("Account", "A1")] == ["uStranger", "uM", "uC"]


async def test_reconciliation_is_idempotent():
    espo = _fake()
    await stamps.run_stamp_reconciliation(_settings(), client=espo)
    first_writes = len(espo.updates)
    summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert len(espo.updates) == first_writes  # nothing left to merge
    assert summary["recordsHealed"] == 0


async def test_reconciliation_skips_unassigned_and_terminal():
    espo = _fake(engagements=[
        _eng(id="E1"),
        _eng(id="E2", mentorProfileId=None),
        _eng(id="E3", engagementStatus="Completed"),
    ])
    summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert summary["audited"] == 1


async def test_reconciliation_counts_profiles_without_user(caplog):
    espo = _fake(records={
        ("CMentorProfile", "MP1"): {"name": "Fred Flinstone"},  # no linked User
    }, related={})
    with caplog.at_level("WARNING", logger="cbm_intake.assignments.stamps"):
        summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert summary["profilesWithoutUser"] == 1
    assert summary["recordsHealed"] == 0
    assert any("no linked login User" in r.getMessage() for r in caplog.records)


async def test_reconciliation_one_engagement_failure_never_stops_the_pass():
    class Flaky(FakeEspo):
        async def get(self, entity, record_id, select=None):
            if record_id == "MP-broken":
                from core.espo import EspoError

                raise EspoError("get CMentorProfile/MP-broken failed: HTTP 404 ")
            return await super().get(entity, record_id, select)

    espo = _fake()
    espo.__class__ = Flaky
    espo.engagements = [_eng(id="E0", mentorProfileId="MP-broken"), _eng()]
    summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert summary["errors"] == 1
    assert summary["engagementsHealed"] == 1  # E1 still healed


async def test_reconciliation_inert_without_a_real_crm():
    assert await stamps.run_stamp_reconciliation(Settings(espo_dry_run=True)) is None
    assert await stamps.run_stamp_reconciliation(
        Settings(espo_dry_run=False, espo_api_key="")
    ) is None


# --- mentor own-Contact phase (the SECOND drift class, 2026-07-20) ------------


async def test_reconciliation_heals_mentor_own_contacts():
    """/mentorprofile 403 class: a profile's linked Contact missing the
    profile's own User is merged; already-stamped and unlinked profiles are
    left alone."""
    espo = FakeEspo(
        profiles=[
            {"id": "MP1", "name": "Jane", "assignedUserId": "uJ", "contactRecordId": "cJ"},
            {"id": "MP2", "name": "Ok", "assignedUserId": "uO", "contactRecordId": "cO"},
            {"id": "MP3", "name": "NoUser", "contactRecordId": "cN"},
            {"id": "MP4", "name": "NoContact", "assignedUserId": "uX"},
        ],
        engagements=[],
        records={
            ("Contact", "cJ"): {"assignedUsersIds": ["uStranger"]},
            ("Contact", "cO"): {"assignedUsersIds": ["uO"]},
        },
    )
    summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert summary["mentorProfiles"] == 2  # MP3/MP4 aren't stampable pairs
    assert summary["mentorContactsHealed"] == 1
    writes = {(e, r): p["assignedUsersIds"] for e, r, p in espo.updates}
    assert writes == {("Contact", "cJ"): ["uStranger", "uJ"]}  # merge-only


async def test_ensure_user_on_record_is_noop_when_present():
    espo = FakeEspo(records={("Contact", "c1"): {"assignedUsersIds": ["u1"]}})
    assert await stamps.ensure_user_on_record(espo, "Contact", "c1", "u1") is False
    assert espo.updates == []
    assert await stamps.ensure_user_on_record(espo, "Contact", "c1", "u2") is True
    assert espo.updates == [("Contact", "c1", {"assignedUsersIds": ["u1", "u2"]})]


# --- phase C: the domain team on partner / funder records (#40) ----------------

def _team_fake(**over):
    """One funder record out of its team, its company half in, two contacts:
    one in, one out. One partner already fully in."""
    values = dict(
        teams={"Sponsor Management Team": "T-S", "Partner Management Team": "T-P"},
        sponsors=[{"id": "S1", "name": "Harrowgate", "teamsIds": [], "sponsorCompanyId": "A-S"}],
        partners=[{"id": "P1", "name": "Key Bank", "teamsIds": ["T-P"], "partnerCompanyId": "A-P"}],
        records={
            ("Account", "A-S"): {"teamsIds": ["T-Other"]},
            ("Account", "A-P"): {"teamsIds": ["T-P"]},
        },
        related={
            ("CSponsorProfile", "S1", "sponsorContacts"): [
                {"id": "C-in", "teamsIds": ["T-S"]}, {"id": "C-out", "teamsIds": []},
            ],
            ("CPartnerProfile", "P1", "contacts"): [{"id": "C-P", "teamsIds": ["T-P"]}],
        },
    )
    values.update(over)
    return FakeEspo(**values)


async def test_team_reconciliation_stamps_record_company_and_contacts_merge_only():
    espo = _team_fake()
    summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert summary["teamRecords"] == 2 and summary["teamHealed"] == 1
    writes = {(e, r): p["teamsIds"] for e, r, p in espo.updates if "teamsIds" in p}
    assert writes[("CSponsorProfile", "S1")] == ["T-S"]
    assert writes[("Account", "A-S")] == ["T-Other", "T-S"]     # merge-only: the other team stays
    assert writes[("Contact", "C-out")] == ["T-S"]
    assert ("Contact", "C-in") not in writes                    # already in: no write
    assert not any(e == "CPartnerProfile" for e, _, _ in espo.updates)  # fully in: untouched


async def test_team_reconciliation_is_idempotent():
    espo = _team_fake()
    await stamps.run_stamp_reconciliation(_settings(), client=espo)
    first = len(espo.updates)
    summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert len(espo.updates) == first and summary["teamHealed"] == 0


async def test_team_reconciliation_skips_a_domain_whose_team_is_missing(caplog):
    espo = _team_fake(teams={"Partner Management Team": "T-P"})   # no sponsor team on this CRM
    with caplog.at_level("WARNING"):
        summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert "Sponsor Management Team" in caplog.text and "not found" in caplog.text
    assert summary["teamRecords"] == 1          # the partner domain still ran
    assert not any(e == "CSponsorProfile" for e, _, _ in espo.updates)


async def test_team_reconciliation_one_record_failure_never_stops_the_pass():
    class Flaky(FakeEspo):
        async def list_related(self, entity, record_id, link, *, select=None, max_size=50):
            if record_id == "S1":
                raise EspoError("list_related CSponsorProfile/S1/sponsorContacts failed: HTTP 500")
            return await super().list_related(entity, record_id, link, select=select, max_size=max_size)
    espo = _team_fake()
    espo.__class__ = Flaky
    summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert summary["errors"] == 1
    # the record and its company were stamped before the contacts read failed…
    assert any(e == "CSponsorProfile" for e, _, _ in espo.updates)
    # …and the partner domain still ran
    assert summary["teamRecords"] == 2



# --- action history for the background jobs (mentor login integrity § 4.1) ---

def _capture_jobs(monkeypatch):
    rows: list[dict] = []

    async def fake_log_action(**kw):
        rows.append(kw)
        return True

    monkeypatch.setattr(stamps.action_log, "log_action", fake_log_action)
    return rows


async def test_phase_a_records_each_contact_it_stamps(monkeypatch):
    rows = _capture_jobs(monkeypatch)
    espo = FakeEspo(
        profiles=[
            {"id": "MP1", "name": "Jane", "assignedUserId": "uJ", "contactRecordId": "cJ",
             "contactRecordName": "Jane Doe", "assignedUsersNames": {"uJ": "jane.doe@cbmentors.org"}},
            {"id": "MP2", "name": "Ok", "assignedUserId": "uO", "contactRecordId": "cO"},
        ],
        engagements=[],
        records={("Contact", "cJ"): {"assignedUsersIds": []},
                 ("Contact", "cO"): {"assignedUsersIds": ["uO"]}},
    )
    await stamps.run_stamp_reconciliation(_settings(), client=espo)
    phase_a = [r for r in rows if r["actor_name"] == stamps.JOB_PHASE_A]
    assert len(phase_a) == 1                       # only the profile it changed
    row = phase_a[0]
    assert (row["parent_type"], row["parent_id"]) == ("CMentorProfile", "MP1")
    assert row["app"] == "System"
    assert row["summary"] == "Login jane.doe@cbmentors.org added to the mentor's Contact Jane Doe."
    assert row["details"] == {"contactId": "cJ", "userId": "uJ", "login": "jane.doe@cbmentors.org"}


async def test_team_reconciliation_records_one_entry_per_healed_record(monkeypatch):
    rows = _capture_jobs(monkeypatch)
    await stamps.run_stamp_reconciliation(_settings(), client=_team_fake())
    teams = [r for r in rows if r["actor_name"] == stamps.JOB_TEAMS]
    assert len(teams) == 1                          # the partner was already in
    row = teams[0]
    assert (row["parent_type"], row["parent_id"]) == ("CSponsorProfile", "S1")
    assert row["summary"] == "Sponsor Management Team added to the record, its company, 1 contact."


async def test_a_failed_history_write_never_stops_the_job(monkeypatch):
    async def broken(**kw):
        raise RuntimeError("CRM down")
    monkeypatch.setattr(stamps.action_log, "log_action", broken)
    summary = await stamps.run_stamp_reconciliation(_settings(), client=_team_fake())
    assert summary["teamHealed"] == 1 and summary["errors"] == 0


# --- Business Evaluation records (build orchestrator rule, 11-13-26) ---------

class _EvalEspo(FakeEspo):
    """A CRM that holds the Business Evaluation entity's engagement link."""

    async def metadata(self, key):
        return {"businessEvaluations": {"type": "hasMany"}} if key == "entityDefs.CEngagement.links" else None


async def test_business_evaluation_records_gain_the_engagement_stamps():
    base = _fake()
    espo = _EvalEspo(engagements=base.engagements, records={
        **base.records, ("CBusinessEvaluation", "BE1"): {"assignedUsersIds": ["uM"]}},
        related={**base.related,
                 ("CEngagement", "E1", "businessEvaluations"): [{"id": "BE1"}]})
    await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert set(espo.records[("CBusinessEvaluation", "BE1")]["assignedUsersIds"]) == {"uM", "uC"}


async def test_a_crm_without_the_entity_reads_no_evaluations():
    espo = _fake()   # no metadata read at all, as on a CRM before the change
    assert await stamps.evaluations_linked(espo) is False
    await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert not [u for u in espo.updates if u[0] == "CBusinessEvaluation"]


# --- the engagement's sessions (#176, Doug's ruling 12-29-26) -----------------

def _session(sid, users, eng="E1", **over):
    return {"id": sid, "name": sid, "engagementId": eng, "assignedUsersIds": list(users), **over}


def _session_fake(rows, **over):
    """:func:`_fake` with sessions; each is a record as well as a list row."""
    espo = _fake(sessions=rows, **over)
    for row in rows:
        espo.records[("CSession", row["id"])] = dict(row)
    return espo


def _session_writes(espo):
    return {r: p["assignedUsersIds"] for e, r, p in espo.updates if e == "CSession"}


async def test_a_comentor_gains_the_sessions_they_are_missing_and_nobody_is_removed():
    espo = _session_fake([
        _session("S1", ["uM"]),                  # the co-mentor is missing
        _session("S2", ["uM", "uC"]),            # complete: no write
        _session("S3", ["uOld", "uC"]),          # someone else stays; the mentor joins
    ])
    summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert _session_writes(espo) == {"S1": ["uM", "uC"], "S3": ["uOld", "uC", "uM"]}
    assert (summary["sessionsAudited"], summary["sessionsHealed"]) == (3, 2)
    # Only the assigned users are sent, so no other field of the session moves.
    assert all(set(p) == {"assignedUsersIds"} for e, _, p in espo.updates if e == "CSession")
    again = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert again["sessionsHealed"] == 0


async def test_an_ambassador_contact_on_the_client_is_shared_like_any_session():
    from core.session_kinds import AMBASSADOR_SESSION_TYPE

    espo = _session_fake([_session("S1", ["uM"], sessionType=AMBASSADOR_SESSION_TYPE)])
    await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert _session_writes(espo) == {"S1": ["uM", "uC"]}


async def test_sessions_nobody_may_gain_are_left_alone():
    espo = _session_fake(
        [
            _session("S-other", ["uX"], eng="E2"),       # another client's
            _session("S-closed", ["uM"], eng="E3"),      # a completed engagement's
            _session("S-unassigned", [], eng="E4"),      # no mentor yet
            _session("S-partner", ["uP"], eng=None, partnerSessionId="P1"),
            _session("S-both", ["uM"], partnerSessionId="P1"),   # given two parents by hand
            _session("S-both2", ["uM"], sponsorProfileId="F1"),
        ],
        engagements=[_eng(), _eng(id="E2", mentorProfileId="MP2"),
                     _eng(id="E3", engagementStatus="Completed"),
                     _eng(id="E4", mentorProfileId=None)],
    )
    espo.records[("CMentorProfile", "MP2")] = {"name": "Xena", "assignedUserId": "uX"}
    summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert _session_writes(espo) == {}
    assert summary["sessionsSkipped"] == 2


async def test_a_replaced_mentor_and_a_removed_comentor_are_not_added_back():
    """Reassign and Remove take the link away; the repair follows the links."""
    espo = _session_fake([_session("S1", ["uNew"])])
    espo.records[("CMentorProfile", "MP1")] = {"name": "New Mentor", "assignedUserId": "uNew"}
    espo.related[("CEngagement", "E1", "additionalMentors")] = []
    await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert _session_writes(espo) == {}


async def test_a_partial_list_row_never_costs_anyone_their_session():
    """The merge starts from the record itself, not from the swept row."""
    espo = _session_fake([_session("S1", ["uOld", "uM"])])
    del espo.sessions[0]["assignedUsersIds"]
    await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert _session_writes(espo) == {"S1": ["uOld", "uM", "uC"]}


async def test_the_session_sweep_costs_one_request_per_200_sessions():
    rows = [_session(f"S{i}", ["uM", "uC"]) for i in range(450)]
    espo = _session_fake(rows, engagements=[_eng(id=f"E{i}") for i in range(1, 40)])
    gets: list[str] = []
    real_get = espo.get

    async def counting_get(entity, record_id, select=None):
        gets.append(entity)
        return await real_get(entity, record_id, select)

    espo.get = counting_get
    summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert espo.lists.count("CSession") == 3
    assert "CSession" not in gets                # complete sessions cost no read
    assert summary["sessionsAudited"] == 450


async def test_one_refused_session_or_client_record_does_not_stop_the_sessions():
    class Flaky(FakeEspo):
        async def update(self, entity, record_id, payload):
            if record_id in ("S1", "C1"):
                raise EspoError(f"update {entity}/{record_id} failed: HTTP 403")
            return await super().update(entity, record_id, payload)

    espo = _session_fake([_session("S1", ["uM"]), _session("S2", ["uM"])])
    espo.__class__ = Flaky
    summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert _session_writes(espo) == {"S2": ["uM", "uC"]}
    assert summary["errors"] == 2 and summary["sessionsHealed"] == 1


async def test_an_unreadable_session_list_leaves_the_rest_of_the_pass_running():
    class NoSessions(FakeEspo):
        async def list(self, entity, **kw):
            if entity == "CSession":
                raise EspoError("list CSession failed: HTTP 403")
            return await super().list(entity, **kw)

    espo = _session_fake([_session("S1", ["uM"])])
    espo.__class__ = NoSessions
    summary = await stamps.run_stamp_reconciliation(_settings(), client=espo)
    assert summary["errors"] == 1 and summary["engagementsHealed"] == 1


async def test_the_repair_and_a_new_session_name_the_same_people():
    """One rule: whoever create_session stamps is whoever the repair stamps."""
    from sessions import service
    from sessions.config import MENTOR, PARTNER, SPONSOR

    espo = _fake()
    espo.records[("CEngagement", "E1")]["mentorProfileId"] = "MP1"
    on_create = await service._engagement_mentor_user_ids(MENTOR, espo, "E1")
    assert on_create == list(await stamps.entitled_user_ids(espo, _eng()))
    # and the other parents named here are the ones the session tools write.
    assert stamps.SESSION_OTHER_PARENTS == (PARTNER.session_parent_fk, SPONSOR.session_parent_fk)
    assert MENTOR.session_parent_fk == "engagementId"


# --- the audit's count (read only without --heal) -----------------------------

async def _audit(monkeypatch, espo, *, heal=False, all_statuses=False):
    from scripts import audit_assignment_stamps as audit

    monkeypatch.setattr(audit, "get_settings", lambda: _settings(espo_base_url="https://crm.example"))
    monkeypatch.setattr(audit, "EspoClient", lambda *a, **k: espo)
    return await audit.run(heal=heal, all_statuses=all_statuses)


def _audit_rows():
    return [
        _session("S1", ["uM"]), _session("S2", ["uM"]), _session("S3", ["uC"]),
        _session("S4", ["uM", "uC"]), _session("S5", ["uM"], partnerSessionId="P1"),
        _session("S6", ["uM"], eng="E3"),
    ]


async def test_the_audit_counts_sessions_missing_a_comentor_and_writes_nothing(monkeypatch, capsys):
    espo = _session_fake(_audit_rows(), engagements=[_eng(), _eng(id="E3", engagementStatus="Completed")])
    assert await _audit(monkeypatch, espo) == 1
    out = capsys.readouterr().out
    assert ("Sessions: 4 checked, 2 missing a co-mentor, 1 missing the assigned mentor "
            "(3 session(s) in all); 1 left alone") in out
    assert "3 of 5 session(s) missing Cici Caver, Matt Mentor (S1, S2, S3)" in out
    assert espo.updates == []


async def test_the_audit_with_all_statuses_reaches_a_closed_engagement(monkeypatch, capsys):
    espo = _session_fake(_audit_rows(), engagements=[_eng(id="E3", engagementStatus="Completed")])
    espo.related[("CEngagement", "E3", "additionalMentors")] = [{"name": "Cici Caver", "assignedUsersIds": ["uC"]}]
    await _audit(monkeypatch, espo, all_statuses=True)
    assert "Sessions: 1 checked, 1 missing a co-mentor" in capsys.readouterr().out


async def test_the_audit_heals_sessions_merge_only(monkeypatch, capsys):
    espo = _session_fake(_audit_rows())
    await _audit(monkeypatch, espo, heal=True)
    assert _session_writes(espo) == {"S1": ["uM", "uC"], "S2": ["uM", "uC"], "S3": ["uC", "uM"]}
    assert "3 session(s)" in capsys.readouterr().out
