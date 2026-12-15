"""The activity page — mentor login integrity step 6 (plan § 4.5)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from activity import service
from core import action_log, history
from core.app import create_app
from core.config import Settings, get_settings
from core.espo import EspoError
from core.settings_registry import SETTINGS
from forms import info_request

KEY = "6a186482490b9f3f2"
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    history._key_user_cache.clear()
    yield
    get_settings.cache_clear()
    history._key_user_cache.clear()


class Key:
    def __init__(self, rows=(), notes=(), slow=False, key_user=KEY):
        self.rows, self.notes, self.slow, self.key_user = list(rows), list(notes), slow, key_user
        self.wheres = {}

    async def get(self, entity, rid, select=None):
        self.gets = getattr(self, "gets", []) + [rid]
        people = {"6a2b8368418e43c77": {"id": "6a2b8368418e43c77", "name": "Jane Staff", "userName": "jane.staff@x.org"},
                  "6a2b8368418e43c79": {"id": "6a2b8368418e43c79", "name": "Marcus Bell", "userName": "marcus.bell@x.org"}}
        if rid not in people:
            raise EspoError("get User failed: HTTP 404")
        return people[rid]

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0,
                   order_by=None, order=None):
        assert max_size <= 200
        self.wheres[entity] = where
        if entity == "Note":
            if self.slow:
                await asyncio.sleep(5)
            data = self.notes
        elif entity == action_log.ACTION_LOG_ENTITY:
            data = self.rows
        elif entity == "User":
            data = [{"id": "6a2b8368418e43c77", "name": "Jane Staff", "isActive": True},
                    {"id": "6a2b8368418e43c78", "name": "Gone Person", "isActive": False}]
        else:  # a record-name read
            ids = next(c["value"] for c in where if c["attribute"] == "id")
            data = [{"id": i, "name": f"Record {i[-3:]}"} for i in ids]
        return {"total": len(data), "list": data[offset:offset + max_size]}

    async def app_user(self):
        if not self.key_user:
            raise EspoError("App/user failed: HTTP 500")
        return {"user": {"id": self.key_user}}

    async def i18n(self, scope):
        if scope == "Global":
            return {"Global": {"scopeNames": {"CMentorProfile": "Mentor"}}}
        return {scope: {"fields": {"mentorStatus": "Mentor Status"}}}

    async def metadata(self, key):
        return {"stream": True, "statusField": "mentorStatus"}


def _row(**kw):
    base = {"createdAt": "2026-11-06 12:00:00", "app": "Mentor Administration",
            "category": action_log.CAT_RECORD_EDIT, "actionType": action_log.ACT_RECORD_EDITED,
            "actorName": "Jane Staff", "summary": "Saved Mentor Status.",
            "recordType": "CMentorProfile", "recordId": "6a87e7247d5448281",
            "details": json.dumps({"fields": ["mentorStatus"]})}
    base.update(kw)
    return base


def _note(**kw):
    base = {"type": "Update", "createdAt": "2026-11-06 12:00:20", "createdById": "6a2b8368418e43c77",
            "createdByName": "Jane Staff", "parentType": "CMentorProfile",
            "parentId": "6a87e7247d5448281",
            "data": {"fields": [], "attributes": {"was": {}, "became": {}}, "value": "Active"}}
    base.update(kw)
    return base


async def test_one_person_across_records_with_the_record_named_never_its_id():
    key = Key(rows=[_row()], notes=[
        _note(),
        _note(parentId="6a87e7247d5448299", createdAt="2026-11-05 09:00:00"),
        _note(parentType=action_log.ACTION_LOG_ENTITY, parentId="6a87e7247d5448277"),
    ])
    out = await service.activity(person_id="6a2b8368418e43c77", since="", until="", viewer={},
                                 settings=Settings(), key=key)
    lines = out["lines"]
    assert len(lines) == 2, "the app save folds its note; the CActionLog note is skipped"
    assert lines[0]["where"] == "Mentor Administration"
    assert lines[0]["record"] == "Mentor: Record 281"
    assert lines[1]["where"] == "In the CRM directly"
    assert "6a87e7247d5448299" not in lines[1]["record"]
    assert key.wheres[action_log.ACTION_LOG_ENTITY] == [
        {"type": "in", "attribute": "actorName", "value": ["Jane Staff", "jane.staff@x.org"]}]


async def test_system_is_the_jobs_and_the_key_based_account():
    key = Key()
    await service.activity(person_id=service.SYSTEM_PERSON, since="", until="", viewer={},
                           settings=Settings(), key=key)
    assert {"type": "startsWith", "attribute": "actorName",
            "value": action_log.SYSTEM_ACTOR_PREFIX} in key.wheres[action_log.ACTION_LOG_ENTITY]
    assert {"type": "equals", "attribute": "createdById", "value": KEY} in key.wheres["Note"]


async def test_a_person_or_both_dates_is_required_and_dates_are_checked():
    with pytest.raises(service.ActivityError):
        await service.activity(person_id="", since="2026-11-01 04:00:00", until="",
                               viewer={}, key=Key())
    with pytest.raises(service.ActivityError):
        await service.activity(person_id="6a2b8368418e43c77", since="yesterday", until="", viewer={}, key=Key())
    out = await service.activity(person_id="", since="2026-11-01 04:00:00",
                                 until="2026-11-07 05:00:00", viewer={}, key=Key())
    assert out["lines"] == []


async def test_a_slow_crm_notes_read_lists_the_application_history_and_says_so(monkeypatch):
    monkeypatch.setattr(service, "NOTE_READ_SECONDS", 0.05)
    out = await service.activity(person_id="6a2b8368418e43c77", since="", until="", viewer={},
                                 key=Key(rows=[_row()], slow=True))
    assert len(out["lines"]) == 1 and out["truncated"] is True
    assert "took too long" in out["notice"]


async def test_people_lists_system_first_and_former_logins():
    got = await service.people(Key())
    assert got[0]["id"] == service.SYSTEM_PERSON
    assert {p["name"]: p["active"] for p in got[1:]} == {"Gone Person": False, "Jane Staff": True}


# --- the gate ------------------------------------------------------------------------


def _app(monkeypatch, user, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("activity.router.current_user", lambda request, key=None: user)
    monkeypatch.setattr("activity.router.service.key_client", lambda settings: Key())
    return create_app([info_request.SPEC])


_STAFF = {"userId": "u9", "userName": "s", "name": "S", "isAdmin": False,
          "teams": ["Mentor Administration Team"], "token": "t"}
_MEMBER = {**_STAFF, "teams": ["System Management Team"]}


def test_off_until_the_switch(monkeypatch):
    with TestClient(_app(monkeypatch, _MEMBER)) as c:
        assert c.get("/activity/api/session").status_code == 404


def test_the_team_gate(monkeypatch):
    with TestClient(_app(monkeypatch, _STAFF, ACTIVITY_PAGE="true")) as c:
        r = c.get("/activity/api/session")
        assert r.status_code == 403 and "System Management Team" in r.json()["detail"]
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, _MEMBER, ACTIVITY_PAGE="true")) as c:
        assert c.get("/activity/api/session").status_code == 200
        assert c.get("/activity/api/changes").status_code == 400
        assert c.get("/activity/api/changes?person=6a2b8368418e43c77").json()["lines"] == []
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, {**_STAFF, "isAdmin": True}, ACTIVITY_PAGE="true")) as c:
        assert c.get("/activity/api/session").status_code == 200


def test_the_settings_are_on_the_setup_page_and_off_by_default():
    s = Settings()
    assert s.activity_page is False
    assert s.system_management_allowed_teams_list == ["System Management Team"]
    keys = {getattr(x, "key", None) for x in SETTINGS}
    assert {"activity_page", "system_management_allowed_teams"} <= keys


def test_the_page_follows_the_conventions():
    html = (ROOT / "activity" / "frontend" / "index.html").read_text()
    assert html.index("/shared/busy.js") < html.index("/shared/grid.js") < html.index("app.js")
    assert '<meta name="cbm-org" content="{{org}}" />' in html
    assert "/shared/history.js" in html



# --- the step 6 review's findings ---------------------------------------------------


async def test_an_assign_credits_its_linked_records_to_the_application():
    rows = [_row(category=action_log.CAT_ASSIGNMENT, actionType=action_log.ACT_MENTOR_ASSIGNED,
                 app="Client Administration", recordType="CEngagement",
                 recordId="6a87e7247d5448100", details=None, summary="Mentor assigned.")]
    contact = {"type": "Assign", "createdAt": "2026-11-06 12:00:04", "createdById": "6a2b8368418e43c77",
               "createdByName": "Jane Staff", "parentType": "Contact",
               "parentId": "6a87e7247d5448101",
               "data": {"addedAssignedUsers": [{"id": "x", "name": "Matt Mentor"}]}}
    out = await service.activity(person_id="6a2b8368418e43c77", since="", until="", viewer={},
                                 settings=Settings(), key=Key(rows=rows, notes=[contact]))
    assert sorted(ln["where"] for ln in out["lines"]) == ["Client Administration"] * 2


async def test_system_without_the_accounts_id_lists_no_crm_notes():
    key = Key(key_user="")
    out = await service.activity(person_id=service.SYSTEM_PERSON, since="", until="",
                                 viewer={}, settings=Settings(), key=key)
    assert "Note" not in key.wheres and out["crmNotes"] is False and out["notice"]


async def test_a_person_must_be_a_login():
    for bad in ("../Contact/x", "6a2b8368418e43c78"):
        with pytest.raises(service.ActivityError):
            await service.activity(person_id=bad, since="", until="", viewer={}, key=Key())


def test_the_two_sources_keep_the_span_both_cover():
    rows = [{"createdAt": "2026-11-06 12:00:00"}, {"createdAt": "2026-11-05 12:00:00"}]
    notes = [{"createdAt": "2026-11-06 11:00:00"}, {"createdAt": "2026-11-01 12:00:00"}]
    r, n = service._same_window(rows, True, notes, False)
    # the cut falls a minute and a half after the oldest row the cap kept
    assert r == [rows[0]] and n == [notes[0]]
    assert service._same_window(rows, False, notes, False) == (rows, notes)


async def test_the_notes_read_keeps_the_pages_it_had_when_time_runs_out():
    class Paged(Key):
        async def list(self, entity, **kw):
            if entity == "Note":
                if kw.get("offset"):
                    await asyncio.sleep(5)
                return {"total": 400, "list": [_note()] * 200}
            return await super().list(entity, **kw)
    got, trunc, slow = await service._note_rows(Paged(), "6a2b8368418e43c77", KEY, "", "", budget=0.2)
    assert len(got) == 200 and trunc and slow


# --- several people at once (#139, ruling FM4; FILTER_SEVERAL) ------------------------

JANE, MARCUS = "6a2b8368418e43c77", "6a2b8368418e43c79"
JANE_NAMES = ["Jane Staff", "jane.staff@x.org"]
BOTH_NAMES = ["Jane Staff", "Marcus Bell", "jane.staff@x.org", "marcus.bell@x.org"]


class Filtering(Key):
    """A CRM that applies the where it is sent, so a test sees which rows a
    request returns, not only what was asked."""

    @staticmethod
    def _fits(row, clause):
        kind, attr, value = clause["type"], clause.get("attribute"), clause.get("value")
        if kind == "or":
            return any(Filtering._fits(row, c) for c in value)
        got = row.get(attr)
        if kind == "in":
            return got in value
        if kind == "notIn":
            return got not in value
        if kind == "equals":
            return got == value
        if kind == "startsWith":
            return str(got or "").startswith(value)
        if kind == "isNotNull":
            return got is not None
        if kind == "after":
            return str(got) > value
        if kind == "before":
            return str(got) < value
        raise AssertionError(f"a where this stand-in does not know: {clause}")

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0,
                   order_by=None, order=None):
        if entity not in ("Note", action_log.ACTION_LOG_ENTITY):
            return await super().list(entity, where=where, select=select, max_size=max_size,
                                      offset=offset, order_by=order_by, order=order)
        assert max_size <= 200
        self.wheres[entity] = where
        data = [r for r in (self.notes if entity == "Note" else self.rows)
                if all(self._fits(r, c) for c in where or [])]
        data.sort(key=lambda r: r["createdAt"], reverse=True)
        return {"total": len(data), "list": data[offset:offset + max_size]}


def _three_peoples_changes():
    """One application save and one CRM edit each by Jane, by Marcus and by
    the application's own jobs, on six records, and a change by a fourth
    person nobody asks about."""
    rows = [
        _row(recordId="6a87e7247d5448201"),
        _row(recordId="6a87e7247d5448202", actorName="marcus.bell@x.org", createdAt="2026-11-06 13:00:00"),
        _row(recordId="6a87e7247d5448203", actorName=action_log.SYSTEM_ACTOR_PREFIX + "nightly clean-up",
             createdAt="2026-11-06 14:00:00"),
        _row(recordId="6a87e7247d5448204", actorName="Someone Else", createdAt="2026-11-06 15:00:00"),
    ]
    notes = [
        _note(parentId="6a87e7247d5448211", createdAt="2026-11-05 09:00:00"),
        _note(parentId="6a87e7247d5448212", createdAt="2026-11-05 10:00:00", createdById=MARCUS, createdByName="Marcus Bell"),
        _note(parentId="6a87e7247d5448213", createdAt="2026-11-05 11:00:00", createdById=KEY, createdByName="API"),
        _note(parentId="6a87e7247d5448214", createdAt="2026-11-05 12:00:00", createdById="6a2b8368418e43c70",
              createdByName="Someone Else"),
    ]
    return rows, notes


def _records(out):
    return sorted(ln["record"][-3:] for ln in out["lines"])


async def _ask(people, since="", until="", **kw):
    rows, notes = _three_peoples_changes()
    key = Filtering(rows=rows, notes=notes, **kw)
    out = await service.activity(person_id=people, since=since, until=until, viewer={},
                                 settings=Settings(), key=key)
    return out, key


async def test_two_people_show_what_either_changed_and_one_shows_what_it_did():
    one, key1 = await _ask(JANE)
    as_list, key1b = await _ask([JANE])
    other, _ = await _ask(MARCUS)
    both, key2 = await _ask([JANE, MARCUS])
    assert _records(one) == ["201", "211"] and _records(other) == ["202", "212"]
    assert _records(both) == sorted(_records(one) + _records(other)), "any of these: the two lists together, nothing else"
    assert [ln["at"] for ln in both["lines"]] == sorted((ln["at"] for ln in both["lines"]), reverse=True)
    # One person, given as a text or as a list of one, asks the CRM exactly what it always did.
    for key in (key1, key1b):
        assert key.wheres[action_log.ACTION_LOG_ENTITY] == [
            {"type": "in", "attribute": "actorName", "value": JANE_NAMES}]
        assert {"type": "equals", "attribute": "createdById", "value": JANE} in key.wheres["Note"]
        assert not [c for c in key.wheres["Note"] if c["type"] == "in" and c["attribute"] == "createdById"]
    assert as_list == one
    # Two people: one request to each source, never one for each person.
    assert key2.wheres[action_log.ACTION_LOG_ENTITY] == [
        {"type": "in", "attribute": "actorName", "value": BOTH_NAMES}]
    assert {"type": "in", "attribute": "createdById", "value": [JANE, MARCUS]} in key2.wheres["Note"]
    assert sorted(key2.gets) == [JANE, MARCUS]
    # The same person twice is that person once.
    twice, key3 = await _ask([JANE, JANE, ""])
    assert twice == one and key3.gets == [JANE]


async def test_a_person_with_the_system_sign_in_shows_both():
    system, key1 = await _ask(service.SYSTEM_PERSON)
    jane, _ = await _ask(JANE)
    both, key2 = await _ask([service.SYSTEM_PERSON, JANE])
    assert _records(system) == ["203", "213"]
    assert _records(both) == sorted(_records(system) + _records(jane))
    # System alone asks what it always did.
    assert key1.wheres[action_log.ACTION_LOG_ENTITY] == [
        {"type": "startsWith", "attribute": "actorName", "value": action_log.SYSTEM_ACTOR_PREFIX}]
    assert {"type": "equals", "attribute": "createdById", "value": KEY} in key1.wheres["Note"]
    # With a person: the jobs OR the person's names; the person's notes and the application's own account's.
    assert key2.wheres[action_log.ACTION_LOG_ENTITY] == [{"type": "or", "value": [
        {"type": "startsWith", "attribute": "actorName", "value": action_log.SYSTEM_ACTOR_PREFIX},
        {"type": "in", "attribute": "actorName", "value": JANE_NAMES}]}]
    assert {"type": "in", "attribute": "createdById", "value": [KEY, JANE]} in key2.wheres["Note"]
    lines = {ln["record"][-3:]: ln for ln in both["lines"]}
    assert lines["203"]["who"] == "System" and lines["201"]["who"] == "Jane Staff"
    # All three ticked, in any order, with the dates.
    three, _ = await _ask([MARCUS, service.SYSTEM_PERSON, JANE], since="2026-11-05 09:30:00", until="2026-11-06 13:30:00")
    assert _records(three) == ["201", "202", "212", "213"]


async def test_system_with_a_person_and_no_account_id_lists_the_persons_notes_and_says_so():
    both, key = await _ask([service.SYSTEM_PERSON, JANE], key_user="")
    # The application's own notes cannot be asked for; Jane's still are, and nobody else's.
    assert {"type": "equals", "attribute": "createdById", "value": JANE} in key.wheres["Note"]
    assert _records(both) == ["201", "203", "211"]
    assert both["notice"] == service._NO_KEY_NOTICE and both["crmNotes"] is True
    # Never the whole CRM's notes when no author can be named.
    alone = Filtering(notes=_three_peoples_changes()[1])
    assert await service._note_rows(alone, [service.SYSTEM_PERSON], "", "", "") == ([], False, False)
    assert "Note" not in alone.wheres


async def test_a_person_or_both_dates_is_met_by_any_ticked_person():
    for nobody in ("", [], [""], ["", " "], None):
        with pytest.raises(service.ActivityError, match="Choose a person, or both"):
            await service.activity(person_id=nobody, since="2026-11-01 04:00:00", until="", viewer={}, key=Key())
        out = await service.activity(person_id=nobody, since="2026-11-01 04:00:00",
                                     until="2026-11-07 05:00:00", viewer={}, key=Key())
        assert out["lines"] == []
    # Any ticked person is enough, with no date, one date or both.
    for since, until in (("", ""), ("2026-11-01 04:00:00", ""), ("2026-11-01 04:00:00", "2026-11-07 05:00:00")):
        out, _ = await _ask([JANE, MARCUS], since=since, until=until)
        assert _records(out) == ["201", "202", "211", "212"]
        out, _ = await _ask(["", service.SYSTEM_PERSON], since=since, until=until)
        assert _records(out) == ["203", "213"]


async def test_one_unknown_person_among_several_refuses_the_request_as_it_does_alone():
    for bad in ("../Contact/x", "6a2b8368418e43c78", "__SYSTEM__", "6a2b8368418e43c77,6a2b8368418e43c79"):
        for asked in (bad, [JANE, bad], [bad, service.SYSTEM_PERSON]):
            with pytest.raises(service.ActivityError, match="That person was not found."):
                await service.activity(person_id=asked, since="", until="", viewer={}, key=Key())


async def test_the_limit_of_lines_is_still_reported_for_several_people(monkeypatch):
    monkeypatch.setattr(history, "MAX_ROWS", 400)
    rows = [_row(recordId=f"6a87e7247d54{n:05d}", createdAt=f"2026-11-{1 + n // 60:02d} 12:{n % 60:02d}:00",
                 actorName="Jane Staff" if n % 2 else "Marcus Bell") for n in range(600)]
    key = Filtering(rows=rows)
    out = await service.activity(person_id=[JANE, MARCUS], since="", until="", viewer={},
                                 settings=Settings(), key=key)
    assert out["truncated"] is True, "the page says in words that only the most recent are listed"
    assert 0 < len(out["lines"]) <= 400, "the limit is for the ticked people together, not for each"
    whos = {ln["who"] for ln in out["lines"]}
    assert whos == {"Jane Staff", "Marcus Bell"}
    newest = max(r["createdAt"] for r in rows).replace(" ", "T")
    assert out["lines"][0]["at"].startswith(newest), "the most recent of them, whoever made them"
    # Under the limit, nothing is said.
    out = await service.activity(person_id=[JANE, MARCUS], since="", until="", viewer={},
                                 settings=Settings(), key=Filtering(rows=rows[:50]))
    assert out["truncated"] is False and len(out["lines"]) == 50


def test_the_route_takes_one_person_or_several(monkeypatch):
    seen = []

    async def fake(**kw):
        seen.append((kw["person_id"], kw["since"], kw["until"]))
        if not service._asked(kw["person_id"]) and not (kw["since"] and kw["until"]):
            raise service.ActivityError("Choose a person, or both a From and a To date.")
        return {"lines": []}

    with TestClient(_app(monkeypatch, _MEMBER, ACTIVITY_PAGE="true")) as c:
        monkeypatch.setattr("activity.router.service.activity", fake)
        base = "/activity/api/changes"
        assert c.get(f"{base}?person={JANE}").status_code == 200
        assert c.get(f"{base}?person={JANE}&person=__system__&since=2026-11-01%2004:00:00").status_code == 200
        assert c.get(f"{base}?person=").status_code == 400
        assert c.get(base).status_code == 400
        assert c.get(f"{base}?since=2026-11-01%2004:00:00&until=2026-11-07%2005:00:00").status_code == 200
    assert seen == [([JANE], "", ""), ([JANE, "__system__"], "2026-11-01 04:00:00", ""), ([""], "", ""),
                    ([], "", ""), ([], "2026-11-01 04:00:00", "2026-11-07 05:00:00")]


def test_the_route_refuses_what_it_refused_and_only_the_team_asks(monkeypatch):
    with TestClient(_app(monkeypatch, _MEMBER, ACTIVITY_PAGE="true")) as c:
        base = "/activity/api/changes"
        # A value that is no login is refused alone and among others; a comma never splits one value.
        for q in ("person=nobody", f"person={JANE}&person=nobody", f"person={JANE},{MARCUS}"):
            r = c.get(f"{base}?{q}")
            assert r.status_code == 400 and r.json()["detail"] == "That person was not found.", q
        assert c.get(f"{base}?person={JANE}&person={MARCUS}").json()["lines"] == []
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, _STAFF, ACTIVITY_PAGE="true")) as c:
        assert c.get(f"/activity/api/changes?person={JANE}&person={MARCUS}").status_code == 403
    monkeypatch.delenv("ACTIVITY_PAGE")
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, _MEMBER)) as c:
        assert c.get(f"/activity/api/changes?person={JANE}&person={MARCUS}").status_code == 404
