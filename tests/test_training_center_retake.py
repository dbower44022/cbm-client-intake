"""The Training center, phase 2 (prds/training-center-plan.md, decisions 6 and 7):
the attempt number, the restart endpoint, the attempt rule that keeps the
double-press guard, the status while retaking, History, the course page, and
what reads a completion (due again, the markers, onboarding, the report)."""
from __future__ import annotations

import pathlib
from datetime import date, datetime, timedelta, timezone

import pytest

from courses import service
from courses.catalog import discover
from tests.test_courses import (AS, KITTY, MEMBERS, _client, _write_course,  # noqa: F401
                                store)
from tests.test_courses_onboarding import logged  # noqa: F401
from tests.test_training_center import _course

ROOT = pathlib.Path(__file__).resolve().parent.parent
ITEMS = ("1.1", "1.2", "2.1")
T0 = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)


def _center(monkeypatch, tmp_path, user=KITTY, on=True, courses=None):
    monkeypatch.setenv("TRAINING_CENTER", "true" if on else "false")
    return _client(monkeypatch, tmp_path, user=user, courses=courses)


def _finish(c, cid="small"):
    for key in ITEMS:
        assert c.put(f"/api/courses/{cid}/items/{key}", json={**AS, "done": True}).status_code == 200
    c.put(f"/api/courses/{cid}/items/cp-1", json={**AS, "answer": "REF-1"})
    c.put(f"/api/courses/{cid}/items/cp-2", json={**AS, "answer": "4"})
    got = c.post(f"/api/courses/{cid}/complete", json=AS).json()
    assert got["completed"] is True
    return got


def _row(c, cid="small"):
    for g in c.get("/api/courses/center").json()["groups"]:
        for r in g["courses"]:
            if r["id"] == cid:
                return r
    raise AssertionError(cid)


# --- the store's attempt rule (the in-memory twin; the Postgres store in its own file) ------

async def test_a_second_press_returns_the_first_row_and_a_restart_opens_the_next_attempt(store):
    first, created = await store.complete("u", "K", "c", "1.0", {}, now=T0)
    assert created and first["attempt"] == 1
    again, created = await store.complete("u", "K", "c", "1.0", {}, now=T0 + timedelta(days=1))
    assert not created and again["id"] == first["id"]
    assert await store.restart("u", "c", first["id"]) == 1
    assert await store.restart("u", "c", first["id"]) == 0          # already restarted
    second, created = await store.complete("u", "K", "c", "1.0", {}, now=T0 + timedelta(days=2))
    assert created and second["attempt"] == 2
    same, created = await store.complete("u", "K", "c", "1.0", {}, now=T0 + timedelta(days=3))
    assert not created and same["id"] == second["id"]
    assert len(store.done) == 2


# --- the restart endpoint -----------------------------------------------------------------

def test_restart_is_behind_both_switches(monkeypatch, tmp_path, store):
    c = _center(monkeypatch, tmp_path, on=False)
    assert c.post("/api/courses/small/restart", json=AS).status_code == 404
    monkeypatch.setenv("TRAINING_CENTER", "true")
    c = _client(monkeypatch, tmp_path, on=False, user=KITTY)
    assert c.post("/api/courses/small/restart", json=AS).status_code == 404


def test_restart_is_gated_like_the_course(monkeypatch, tmp_path, store):
    c = _center(monkeypatch, tmp_path)
    assert c.post("/api/courses/mentors/restart", json=AS).status_code == 404
    assert c.post("/api/courses/nope/restart", json=AS).status_code == 404
    other = c.post("/api/courses/small/restart", json={"asUser": "u-joe", "asName": "Joe"})
    assert other.status_code == 409 and "Nothing was saved" in other.json()["detail"]


def test_restart_is_refused_unless_completed_at_this_revision(monkeypatch, tmp_path, store):
    c = _center(monkeypatch, tmp_path)
    c.put("/api/courses/small/items/1.1", json={**AS, "done": True})
    r = c.post("/api/courses/small/restart", json=AS)
    assert r.status_code == 409
    assert r.json()["detail"] == ("A small course can be restarted only once you have completed "
                                  "it at its current revision (1.0). You have not completed it "
                                  "at this revision yet.")
    assert len(store.rows) == 1                                      # nothing cleared


def test_restart_clears_ticks_and_answers_and_keeps_the_completion(monkeypatch, tmp_path, store):
    c = _center(monkeypatch, tmp_path)
    _finish(c)
    assert len(store.rows) == 5
    r = c.post("/api/courses/small/restart", json=AS)
    assert r.status_code == 200 and r.json() == {"restarted": True, "course": "small",
                                                 "revision": "1.0"}
    assert store.rows == [] and len(store.done) == 1 and store.done[0]["restarted_at"]
    again = c.post("/api/courses/small/restart", json=AS)
    assert again.status_code == 409 and "already restarted" in again.json()["detail"]


# --- the second completion and the double-press guard -------------------------------------

def test_finishing_a_restarted_course_records_the_next_attempt(monkeypatch, tmp_path, store):
    c = _center(monkeypatch, tmp_path)
    first = _finish(c)["completion"]
    assert first["attempt"] == 1
    # The double-press guard: Finish again with no restart is the first row.
    assert c.post("/api/courses/small/complete", json=AS).json()["completion"] == first
    c.post("/api/courses/small/restart", json=AS)
    second = _finish(c)["completion"]
    assert second["attempt"] == 2 and second["revision"] == "1.0"
    assert second["completedAt"] != first["completedAt"]
    # ... and still holds after the second completion.
    assert c.post("/api/courses/small/complete", json=AS).json()["completion"] == second
    assert [d["attempt"] for d in store.done] == [1, 2]


# --- the status while retaking, History, the center row -----------------------------------

def test_a_restarted_course_reads_in_progress_and_keeps_its_history(monkeypatch, tmp_path, store):
    c = _center(monkeypatch, tmp_path)
    _finish(c)
    row = _row(c)
    assert row["status"]["state"] == "completed" and row["status"]["retake"] is False
    assert [(h["revision"], h["attempt"]) for h in row["history"]] == [("1.0", 1)]
    c.post("/api/courses/small/restart", json=AS)
    row = _row(c)
    assert row["status"] == {"state": "in_progress", "words": "In progress, 0 of 5",
                             "done": 0, "total": 5, "retake": True}
    assert len(row["history"]) == 1 and row["dismissed"] is False
    c.put("/api/courses/small/items/1.1", json={**AS, "done": True})
    assert _row(c)["status"]["words"] == "In progress, 1 of 5"
    # The Training button's list says the same.
    mine = {r["id"]: r for r in c.get("/api/courses/mine").json()["courses"]}
    assert mine["small"]["status"]["state"] == "in_progress"
    c.post("/api/courses/small/complete", json=AS)                   # early: nothing recorded
    assert len(store.done) == 1


def test_history_lists_every_completion_newest_first(tmp_path):
    _write_course(tmp_path, cid="small", rev="2.1")
    course = discover(tmp_path)["small"]
    done = [{"course_id": "small", "revision": "1.0", "attempt": 1, "completed_at": T0},
            {"course_id": "small", "revision": "2.0", "attempt": 1,
             "completed_at": T0 + timedelta(days=2), "restarted_at": T0 + timedelta(days=3)},
            {"course_id": "small", "revision": "2.1", "attempt": 1,
             "completed_at": T0 + timedelta(days=4)},
            {"course_id": "other", "revision": "1.0", "attempt": 1, "completed_at": T0}]
    assert [(h["revision"], h["attempt"], h["date"]) for h in service.history(course, done)] == [
        ("2.1", 1, "12-05-26"), ("2.0", 1, "12-03-26"), ("1.0", 1, "12-01-26")]
    # A restart at 2.0 finished at 2.1 is completed again.
    assert service.status(course, [], done)["state"] == "completed"
    assert service.retaking(course, done) is False
    assert service.retaking(course, done[:2]) is True


# --- the course page ----------------------------------------------------------------------

def test_the_course_page_works_a_restarted_course_from_the_first_step(monkeypatch, tmp_path, store):
    c = _center(monkeypatch, tmp_path)
    _finish(c)
    assert c.get("/api/courses/small").json()["completion"]["revision"] == "1.0"
    c.post("/api/courses/small/restart", json=AS)
    page = c.get("/api/courses/small").json()
    assert page["completion"] is None and page["progress"] == {}
    assert page["notice"].startswith("You are taking this course again. Your completion of "
                                     "revision 1.0 on ")
    _finish(c)
    page = c.get("/api/courses/small").json()
    assert page["completion"]["attempt"] == 2 and page["notice"] == ""


# --- what reads a completion --------------------------------------------------------------

def test_a_retake_is_never_due_and_never_marked_updated_or_new(monkeypatch, tmp_path, store):
    c = _center(monkeypatch, tmp_path)
    _finish(c)
    c.post("/api/courses/small/restart", json=AS)
    mine = {r["id"]: r for r in c.get("/api/courses/mine").json()["courses"]}
    assert mine["small"]["reminder"]["due"] is False
    row = _row(c)
    assert row["updated"] is False and row["new"] is False


def test_due_again_still_follows_a_significant_revision(monkeypatch, tmp_path, store):
    _course(tmp_path, cid="small", rev="2.1")
    course = discover(tmp_path)["small"]
    done = [{"course_id": "small", "revision": "1.0", "attempt": 2, "completed_at": T0,
             "restarted_at": None},
            {"course_id": "small", "revision": "1.0", "attempt": 1,
             "completed_at": T0 - timedelta(days=9), "restarted_at": T0 - timedelta(days=1)}]
    assert service.due(course, done, []) == {"due": True, "again": True, "change": "Wording."}
    st = service.status(course, [], done)
    assert service.markers(course, st, done, 30, date(2026, 12, 8))["updated"] is True


def test_the_report_counts_a_person_once_by_their_newest_completion(monkeypatch, tmp_path, store):
    c = _center(monkeypatch, tmp_path)
    _finish(c)
    c.post("/api/courses/small/restart", json=AS)
    second = _finish(c)["completion"]

    async def fake_members(settings):
        return [dict(m) for m in MEMBERS]

    monkeypatch.setattr("courses.router._members", fake_members)
    monkeypatch.setattr("courses.router.current_user",
                        lambda r: {**KITTY, "teams": ["Mentor Administration Team"]})
    body = c.get("/api/courses/report/people?course=small").json()
    kitty = [p for p in body["people"] if p["userId"] == "u-kitty"]
    assert len(kitty) == 1 and kitty[0]["state"] == "completed"
    assert kitty[0]["completedOn"] == second["date"]
    assert body["counts"]["completed"] == 1
    answers = c.get("/api/courses/report/answers?course=small&user=u-kitty").json()
    assert [a["attempt"] for a in answers["completions"]] == [2, 1]


def test_the_report_still_counts_a_person_retaking_as_completed(monkeypatch, tmp_path, store):
    _write_course(tmp_path, cid="small")
    course = discover(tmp_path)["small"]
    done = [{"course_id": "small", "user_id": "u-kitty", "revision": "1.0", "attempt": 1,
             "completed_at": T0, "restarted_at": T0 + timedelta(days=1), "answers": {}}]
    st = service.person_status(course, [], done, [])
    assert st["state"] == "completed" and st["revision"] == "1.0"


async def test_onboarding_says_already_on_a_second_completion(monkeypatch, tmp_path, store, logged):
    from tests.test_courses_onboarding import FakeCRM, _complete, _courses, _settings, _tick

    courses = _courses(tmp_path, ("onb", "mentor"))
    settings = _settings(monkeypatch, courses)
    crm = FakeCRM()
    await _complete(store, courses, "onb")
    first = await _tick(courses["onb"], settings, store, crm)
    assert first["state"] == "written"
    row = store.done[0]
    assert await store.restart(row["user_id"], "onb", row["id"]) == 1
    await _complete(store, courses, "onb")
    assert len(store.done) == 2
    second = await _tick(courses["onb"], settings, store, crm)
    assert second["state"] == "already" and len(crm.updates) == 1


# --- the migration and the page -----------------------------------------------------------

def test_the_migration_adds_the_attempt_to_the_key():
    text = (ROOT / "alembic/versions/0060_training_attempt.py").read_text()
    assert 'revision = "0060_training_attempt"' in text
    assert 'down_revision = "0059_password_link"' in text
    assert '["user_id", "course_id", "revision", "attempt"]' in text
    assert "def downgrade" in text and '["user_id", "course_id", "revision"]' in text


def test_the_center_page_carries_restart_and_history_in_pop_ups():
    html = (ROOT / "courses/frontend/center.html").read_text()
    assert 'id="popup"' in html and 'role="dialog"' in html
    js = (ROOT / "courses/frontend/assets/center.js").read_text()
    assert "Other actions ▾" in js and '"Restart"' in js and '"History"' in js
    assert '"/restart"' in js and "asUser: data.user.id" in js
    assert "Restart clears your ticks and your checkpoint answers" in js
    assert "It keeps every completion and its date." in js
    assert "confirm(" not in js and "alert(" not in js and ".disabled" not in js
    css = (ROOT / "courses/frontend/assets/styles.css").read_text()
    assert "vh)" not in css.replace("var(--cbm-vh, 1vh)", "").replace("var(--cbm-vw, 1vw)", "")
