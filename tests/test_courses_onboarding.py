"""Training courses, phase 4 (prds/training-app-plan.md § 5.5, TR10): the
mentor onboarding tick on the mentor profile's Training completed box."""

from __future__ import annotations

import pathlib
from datetime import datetime, timedelta, timezone

import pytest

from core import action_log
from core.config import get_settings
from core.espo import EspoError
from courses import onboarding, service
from courses import store as store_mod
from courses.catalog import discover
from tests.courses_fakes import MemoryCourseStore
from tests.test_courses import JOE, _client, _write_course, store  # noqa: F401 — the fixture

ROOT = pathlib.Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 2, 3, 30, tzinfo=timezone.utc)   # 12-01-26 22:30 in Cleveland


class FakeCRM:
    """The org-wide key's view of the CRM: CMentorProfile's fields and records."""

    def __init__(self, *, profiles=None, fields=None, fail_get=None, fail_update=None,
                 strip=False):
        self.fields = fields if fields is not None else {
            "trainingCompleted": {"type": "bool"},
            "trainingCompletionDate": {"type": "date"}}
        self.profiles = profiles if profiles is not None else {
            "p-joe": {"id": "p-joe", "name": "Joe Mentor", "assignedUsersIds": ["u-joe"],
                      "mentorStatus": "Active", "trainingCompleted": False,
                      "trainingCompletionDate": None}}
        self.fail_get, self.fail_update, self.strip = fail_get, fail_update, strip
        self.updates: list[tuple[str, dict]] = []
        self.lists: list[dict] = []

    async def metadata(self, key):
        assert key == "entityDefs.CMentorProfile.fields"
        return self.fields

    async def list(self, entity, **kw):
        assert entity == "CMentorProfile" and "where" not in kw   # matched in Python
        self.lists.append(kw)
        return {"list": [dict(p) for p in self.profiles.values()]}

    async def get(self, entity, record_id, select=None):
        if self.fail_get:
            raise self.fail_get
        if record_id not in self.profiles:
            raise EspoError(f"get {entity}/{record_id} failed: HTTP 404")
        return dict(self.profiles[record_id])

    async def update(self, entity, record_id, payload):
        if self.fail_update:
            raise self.fail_update
        self.updates.append((record_id, dict(payload)))
        if not self.strip:
            self.profiles[record_id].update(payload)
        return {"id": record_id}


@pytest.fixture
def logged(monkeypatch):
    rows = []

    async def fake_log(**kw):
        rows.append(kw)
        return True

    monkeypatch.setattr(action_log, "log_action", fake_log)
    return rows


def _courses(tmp_path, *specs):
    """Courses in tmp_path: (id, onboarding?) pairs."""
    for cid, onb in specs:
        d = _write_course(tmp_path, cid=cid, apps="mentorsessions")
        if onb:
            with (d / "course.yaml").open("a", encoding="utf-8") as fh:
                fh.write("onboarding: mentor\n")
    return discover(tmp_path)


async def _complete(store, courses, cid, user=JOE, rev=None, when=NOW):
    course = courses[cid]
    await store.complete(user["userId"], user["name"], cid, rev or course.revision, {}, now=when)
    return course


def _settings(monkeypatch, courses, hidden=""):
    monkeypatch.setenv("TRAINING_HIDDEN_COURSES", hidden)
    get_settings.cache_clear()
    monkeypatch.setattr(service, "catalog", lambda: courses)
    return get_settings()


async def _tick(course, settings, store, crm, now=NOW):
    return await onboarding.after_completion(JOE, course, settings, store, client=crm, now=now)


# --- the rule ---------------------------------------------------------------------------

async def test_the_last_onboarding_course_ticks_the_box(monkeypatch, tmp_path, logged):
    courses = _courses(tmp_path, ("one", True), ("two", True), ("other", False))
    settings = _settings(monkeypatch, courses)
    store, crm = MemoryCourseStore(), FakeCRM()
    first = await _complete(store, courses, "one")
    got = await _tick(first, settings, store, crm)
    assert got["state"] == "incomplete" and "A small course" in got["words"]
    assert crm.updates == [] and store.writes == []
    second = await _complete(store, courses, "two")
    got = await _tick(second, settings, store, crm)
    assert got["state"] == "written" and "dated 12-01-26" in got["words"]
    # Chapter time: 03:30 UTC on 12-02 is still 12-01 in Cleveland.
    assert crm.updates == [("p-joe", {"trainingCompleted": True,
                                      "trainingCompletionDate": "2026-12-01"})]
    assert [w["outcome"] for w in store.writes] == ["written"]
    assert store.writes[0]["mentor_profile_id"] == "p-joe"
    (row,) = logged
    assert row["parent_type"] == "CMentorProfile" and row["parent_id"] == "p-joe"
    assert row["app"] == action_log.APP_TRAINING
    assert row["action"] == action_log.ACT_TRAINING_COMPLETED
    assert row["actor_name"].startswith(action_log.SYSTEM_ACTOR_PREFIX)
    assert row["details"]["fields"] == {
        "trainingCompleted": {"from": False, "to": True},
        "trainingCompletionDate": {"from": None, "to": "2026-12-01"}}


async def test_a_course_that_is_not_onboarding_does_nothing(monkeypatch, tmp_path, logged):
    courses = _courses(tmp_path, ("one", True), ("other", False))
    settings = _settings(monkeypatch, courses)
    store, crm = MemoryCourseStore(), FakeCRM()
    await _complete(store, courses, "one")
    other = await _complete(store, courses, "other")
    assert await _tick(other, settings, store, crm) is None
    assert crm.updates == [] and crm.lists == []


async def test_a_hidden_onboarding_course_does_not_count(monkeypatch, tmp_path, logged):
    courses = _courses(tmp_path, ("one", True), ("hidden", True))
    settings = _settings(monkeypatch, courses, hidden="hidden")
    store, crm = MemoryCourseStore(), FakeCRM()
    one = await _complete(store, courses, "one")
    assert (await _tick(one, settings, store, crm))["state"] == "written"


async def test_a_completion_at_an_earlier_significant_revision_does_not_count(
        monkeypatch, tmp_path, logged):
    courses = _courses(tmp_path, ("one", True), ("two", True))
    settings = _settings(monkeypatch, courses)
    store, crm = MemoryCourseStore(), FakeCRM()
    await _complete(store, courses, "one", rev="0.9")    # N=0, the course is at 1.0
    two = await _complete(store, courses, "two")
    got = await _tick(two, settings, store, crm)
    assert got["state"] == "incomplete" and crm.updates == []


async def test_no_mentor_profile_says_nothing(monkeypatch, tmp_path, logged):
    courses = _courses(tmp_path, ("one", True))
    settings = _settings(monkeypatch, courses)
    store, crm = MemoryCourseStore(), FakeCRM(profiles={
        "p-sue": {"id": "p-sue", "name": "Sue", "assignedUsersIds": ["u-sue"]}})
    one = await _complete(store, courses, "one")
    assert await _tick(one, settings, store, crm) is None
    assert crm.updates == [] and store.writes == [] and logged == []


async def test_an_already_ticked_box_is_left_alone(monkeypatch, tmp_path, logged):
    courses = _courses(tmp_path, ("one", True))
    settings = _settings(monkeypatch, courses)
    crm = FakeCRM()
    crm.profiles["p-joe"].update(trainingCompleted=True, trainingCompletionDate="2025-01-01")
    store = MemoryCourseStore()
    one = await _complete(store, courses, "one")
    got = await _tick(one, settings, store, crm)
    assert got["state"] == "already" and crm.updates == [] and logged == []
    assert crm.profiles["p-joe"]["trainingCompletionDate"] == "2025-01-01"


async def test_it_never_clears_the_box(monkeypatch, tmp_path, logged):
    """A later significant revision makes a course due again but never
    unticks: with the box ticked and a course now outstanding, nothing is
    written."""
    courses = _courses(tmp_path, ("one", True), ("two", True))
    settings = _settings(monkeypatch, courses)
    crm = FakeCRM()
    crm.profiles["p-joe"]["trainingCompleted"] = True
    store = MemoryCourseStore()
    one = await _complete(store, courses, "one")
    got = await _tick(one, settings, store, crm)
    assert got["state"] == "incomplete" and crm.updates == []
    assert crm.profiles["p-joe"]["trainingCompleted"] is True


# --- feature detection -------------------------------------------------------------------

@pytest.mark.parametrize("fields", [
    {"trainingCompleted": {"type": "bool"}},
    {"trainingCompletionDate": {"type": "date"}},
    {"trainingCompleted": {"type": "bool", "readOnly": True},
     "trainingCompletionDate": {"type": "date"}},
    None,
])
async def test_dark_where_a_field_is_missing_or_read_only(monkeypatch, tmp_path, logged, fields):
    courses = _courses(tmp_path, ("one", True))
    settings = _settings(monkeypatch, courses)
    crm = FakeCRM(fields=fields if fields is not None else {})
    if fields is None:
        crm.fields = None   # the metadata key is absent: the CRM answers an empty body
    store = MemoryCourseStore()
    one = await _complete(store, courses, "one")
    assert await _tick(one, settings, store, crm) is None
    assert crm.updates == [] and crm.lists == []


async def test_dark_without_a_crm(monkeypatch, tmp_path, logged):
    courses = _courses(tmp_path, ("one", True))
    settings = _settings(monkeypatch, courses)
    assert settings.espo_dry_run is True
    store = MemoryCourseStore()
    one = await _complete(store, courses, "one")
    assert await onboarding.after_completion(JOE, one, settings, store) is None


# --- best effort and the retry ----------------------------------------------------------

async def test_a_refused_write_is_kept_said_and_retried(monkeypatch, tmp_path, logged):
    courses = _courses(tmp_path, ("one", True), ("other", False))
    settings = _settings(monkeypatch, courses)
    store = MemoryCourseStore()
    crm = FakeCRM(fail_update=EspoError("update CMentorProfile/p-joe failed: HTTP 403 {}"))
    one = await _complete(store, courses, "one")
    got = await _tick(one, settings, store, crm)
    assert got["state"] == "failed" and "tried again" in got["words"]
    assert store.writes[0]["outcome"].startswith("refused")
    assert logged == []
    # The grant is restored; the next completion of ANY course retries.
    crm.fail_update = None
    other = await _complete(store, courses, "other")
    got = await _tick(other, settings, store, crm, now=NOW + timedelta(days=1))
    assert got["state"] == "written" and len(crm.updates) == 1
    assert [w["outcome"].split(":")[0] for w in await store.onboarding_writes("u-joe")] == [
        "written", "refused"]
    # Nothing owed now: the next unrelated completion does not touch the CRM.
    crm.lists.clear()
    assert await _tick(other, settings, store, crm, now=NOW + timedelta(days=2)) is None
    assert crm.lists == []


async def test_a_write_the_crm_did_not_store_is_a_failure(monkeypatch, tmp_path, logged):
    courses = _courses(tmp_path, ("one", True))
    settings = _settings(monkeypatch, courses)
    store, crm = MemoryCourseStore(), FakeCRM(strip=True)
    one = await _complete(store, courses, "one")
    got = await _tick(one, settings, store, crm)
    assert got["state"] == "failed" and store.writes[0]["outcome"].startswith("failed")
    assert logged == []


async def test_a_profile_gone_is_a_fact_and_never_retried(monkeypatch, tmp_path, logged):
    courses = _courses(tmp_path, ("one", True), ("other", False))
    settings = _settings(monkeypatch, courses)
    store = MemoryCourseStore()
    crm = FakeCRM(fail_get=EspoError("get CMentorProfile/p-joe failed: HTTP 404"))
    one = await _complete(store, courses, "one")
    got = await _tick(one, settings, store, crm)
    assert got["state"] == "gone" and "no longer in the CRM" in got["words"]
    assert "tried again" not in got["words"]
    assert store.writes[0]["outcome"] == "gone"
    other = await _complete(store, courses, "other")
    assert await _tick(other, settings, store, crm) is None


def test_a_crm_outage_never_fails_the_completion(monkeypatch, tmp_path, store):
    courses = _courses(tmp_path, ("one", True))

    async def boom(*a, **kw):
        raise RuntimeError("the CRM fell over")

    monkeypatch.setattr(onboarding, "after_completion", boom)
    c = _client(monkeypatch, tmp_path, user=JOE, courses=courses)
    for key in ("1.1", "1.2", "2.1"):
        c.put(f"/api/courses/one/items/{key}", json={**AS_JOE, "done": True})
    for key in ("cp-1", "cp-2"):
        c.put(f"/api/courses/one/items/{key}", json={**AS_JOE, "answer": "x"})
    r = c.post("/api/courses/one/complete", json=AS_JOE)
    assert r.status_code == 200
    body = r.json()
    assert body["completed"] is True and body["onboarding"]["state"] == "failed"
    assert len(store.done) == 1


AS_JOE = {"asUser": "u-joe", "asName": "Joe Mentor"}


def test_the_completion_answer_carries_the_tick(monkeypatch, tmp_path, store, logged):
    courses = _courses(tmp_path, ("one", True))
    crm = FakeCRM()
    monkeypatch.setattr(onboarding, "key_client", lambda s: crm)
    c = _client(monkeypatch, tmp_path, user=JOE, courses=courses)
    for key in ("1.1", "1.2", "2.1"):
        c.put(f"/api/courses/one/items/{key}", json={**AS_JOE, "done": True})
    for key in ("cp-1", "cp-2"):
        c.put(f"/api/courses/one/items/{key}", json={**AS_JOE, "answer": "x"})
    body = c.post("/api/courses/one/complete", json=AS_JOE).json()
    assert body["onboarding"]["state"] == "written"
    assert crm.profiles["p-joe"]["trainingCompleted"] is True


# --- the test course and the page --------------------------------------------------------

def test_the_onboarding_test_course():
    course = discover()["onboarding-test"]
    assert course.onboarding == "mentor" and not course.draft
    assert [i["kind"] for i in course.items] == ["step", "step", "checkpoint"]
    assert course.changes.get(course.revision)


def test_only_test_courses_are_onboarding_for_now():
    """A real onboarding course ticks real mentors' boxes on every chapter
    where it is not hidden: adding one is a decision, not a side effect."""
    assert {c.id for c in discover().values() if c.onboarding} == {"onboarding-test"}


def test_the_course_page_shows_the_tick():
    html = (ROOT / "courses" / "frontend" / "course.html").read_text()
    js = (ROOT / "courses" / "frontend" / "assets" / "course.js").read_text()
    assert 'id="onboarding"' in html and "showOnboarding(d.onboarding)" in js


def test_the_store_twin_keeps_the_writes():
    assert hasattr(store_mod.CourseStore, "onboarding_writes")
    assert hasattr(store_mod.CourseStore, "record_onboarding_write")
