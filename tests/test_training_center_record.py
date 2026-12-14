"""The Training center, phase 3 (prds/training-center-plan.md, decisions 10 and
11): my training record and its CSV, the rule for a course no longer offered,
the record page and its print rules, the Training center's way in, and the
Reminders panel's Training center link."""
from __future__ import annotations

import csv
import io
import pathlib
from datetime import datetime, timezone

from courses import service
from courses.catalog import discover
from tests.test_courses import AS, KITTY, _client, _write_course, store  # noqa: F401
from tests.test_training_center_retake import ITEMS

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _on(monkeypatch, tmp_path, on=True, **kw):
    monkeypatch.setenv("TRAINING_CENTER", "true" if on else "false")
    return _client(monkeypatch, tmp_path, user=KITTY, **kw)


def _done(store, cid, rev, at, attempt=1, user="u-kitty"):
    store.done.append({"id": f"{cid}-{rev}-{attempt}-{user}", "user_id": user, "user_name": "Kitty Cat",
                       "course_id": cid, "revision": rev, "attempt": attempt, "answers": {},
                       "restarted_at": None, "completed_at": at})


T1 = datetime(2026, 11, 21, 15, 0, tzinfo=timezone.utc)
T2 = datetime(2026, 12, 8, 17, 22, tzinfo=timezone.utc)
T3 = datetime(2026, 12, 8, 17, 26, tzinfo=timezone.utc)


def _three(store):
    """Kitty Cat's record on the Association, 12-08-26, in miniature."""
    _done(store, "mentors", "0.4", T1)
    _done(store, "small", "1.0", T2, attempt=1)
    _done(store, "small", "1.0", T3, attempt=2)


# --- the gate ------------------------------------------------------------------------------

def test_the_record_is_behind_both_switches(monkeypatch, tmp_path, store):
    c = _on(monkeypatch, tmp_path, on=False)
    for path in ("/api/courses/record", "/api/courses/record.csv", "/courses/record"):
        assert c.get(path).status_code == 404, path
    c = _client(monkeypatch, tmp_path, on=False, user=KITTY)        # TRAINING_COURSES off
    for path in ("/api/courses/record", "/api/courses/record.csv", "/courses/record"):
        assert c.get(path).status_code == 404, path


def test_the_record_needs_a_sign_in(monkeypatch, tmp_path, store):
    monkeypatch.setenv("TRAINING_CENTER", "true")
    c = _client(monkeypatch, tmp_path)
    monkeypatch.setattr("courses.router.current_user", lambda r: None)
    assert c.get("/api/courses/record").status_code == 401
    assert c.get("/api/courses/record.csv").status_code == 401


def test_record_is_never_read_as_a_course_id(monkeypatch, tmp_path, store):
    c = _on(monkeypatch, tmp_path)
    page = c.get("/courses/record")
    assert page.status_code == 200 and "/courses/assets/record.js" in page.text
    assert "{{org}}" not in page.text
    assert c.get("/api/courses/record").json()["rows"] == []


# --- the rows ------------------------------------------------------------------------------

def test_every_completion_newest_first_with_its_attempt(monkeypatch, tmp_path, store):
    c = _on(monkeypatch, tmp_path)
    _three(store)
    _done(store, "small", "1.0", T3, user="u-joe")                  # someone else's
    got = c.get("/api/courses/record").json()
    assert got["user"] == {"id": "u-kitty", "name": "Kitty Cat"}
    assert [(r["courseId"], r["revision"], r["attempt"]) for r in got["rows"]] == [
        ("small", "1.0", 2), ("small", "1.0", 1), ("mentors", "0.4", 1)]
    first = got["rows"][0]
    assert first["title"] == "A small course" and first["date"] == "12-08-26"
    assert first["completedAt"] == T3.isoformat()
    assert first["offered"] is True and first["note"] == ""


def test_the_record_takes_no_user_id(monkeypatch, tmp_path, store):
    c = _on(monkeypatch, tmp_path)
    _done(store, "small", "1.0", T2, user="u-joe")
    assert c.get("/api/courses/record", params={"user": "u-joe"}).json()["rows"] == []
    assert c.get("/api/courses/record.csv", params={"user": "u-joe"}).text.count("\n") == 1


def test_a_course_the_member_can_no_longer_take_stays_on_the_record(monkeypatch, tmp_path, store):
    # Kitty Cat cannot open Client Management (mentorsessions): her completion stays.
    c = _on(monkeypatch, tmp_path)
    _three(store)
    rows = c.get("/api/courses/record").json()["rows"]
    assert rows[-1]["courseId"] == "mentors" and rows[-1]["note"] == ""


def test_a_hidden_course_keeps_its_title_and_is_marked(monkeypatch, tmp_path, store):
    c = _on(monkeypatch, tmp_path, hidden="small")
    _three(store)
    rows = c.get("/api/courses/record").json()["rows"]
    assert [r["title"] for r in rows[:2]] == ["A small course", "A small course"]
    assert all(r["offered"] is False and r["note"] == "No longer offered" for r in rows[:2])
    assert rows[2]["note"] == ""


def test_a_removed_course_shows_its_id_and_is_marked(monkeypatch, tmp_path, store):
    _write_course(tmp_path, cid="mentors", apps="mentorsessions")
    c = _on(monkeypatch, tmp_path, courses=discover(tmp_path))     # "small" is gone
    _three(store)
    rows = c.get("/api/courses/record").json()["rows"]
    assert [(r["title"], r["note"]) for r in rows] == [
        ("small", "No longer offered"), ("small", "No longer offered"), ("A small course", "")]


def test_a_retake_in_progress_keeps_its_completion_on_the_record(monkeypatch, tmp_path, store):
    c = _on(monkeypatch, tmp_path)
    for key in ITEMS:
        c.put(f"/api/courses/small/items/{key}", json={**AS, "done": True})
    c.put("/api/courses/small/items/cp-1", json={**AS, "answer": "x"})
    c.put("/api/courses/small/items/cp-2", json={**AS, "answer": "y"})
    assert c.post("/api/courses/small/complete", json=AS).json()["completed"]
    assert c.post("/api/courses/small/restart", json=AS).status_code == 200
    rows = c.get("/api/courses/record").json()["rows"]
    assert len(rows) == 1 and rows[0]["attempt"] == 1


def test_service_record_is_one_rule(monkeypatch, tmp_path):
    from core.config import Settings

    _write_course(tmp_path, cid="small")
    monkeypatch.setattr(service, "catalog", lambda: discover(tmp_path))
    rows = service.record([{"course_id": "gone", "revision": "2.0", "completed_at": T1}],
                          Settings(training_hidden_courses=""))
    assert rows == [{"courseId": "gone", "title": "gone", "revision": "2.0", "attempt": 1,
                     "date": "11-21-26", "completedAt": T1.isoformat(), "offered": False,
                     "note": "No longer offered"}]


# --- the CSV -------------------------------------------------------------------------------

def _csv(resp):
    return list(csv.reader(io.StringIO(resp.text)))


def test_the_csv_has_the_same_rows_in_the_members_time(monkeypatch, tmp_path, store):
    c = _on(monkeypatch, tmp_path)
    _three(store)
    r = c.get("/api/courses/record.csv", params={"tz": "America/New_York"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert r.headers["cache-control"] == "no-store"
    disp = r.headers["content-disposition"]
    assert disp.startswith('attachment; filename="training-record-kitty-cat-') and disp.endswith('.csv"')
    assert _csv(r) == [
        ["Course", "Revision", "Attempt", "Completed (America/New_York)", "Note"],
        ["A small course", "1.0", "2", "12-08-26 12:26", ""],
        ["A small course", "1.0", "1", "12-08-26 12:22", ""],
        ["A small course", "0.4", "1", "11-21-26 10:00", ""],
    ]


def test_the_csv_falls_back_to_utc(monkeypatch, tmp_path, store):
    c = _on(monkeypatch, tmp_path)
    _three(store)
    for tz in ("", "Not/AZone", "../../etc/passwd"):
        rows = _csv(c.get("/api/courses/record.csv", params={"tz": tz}))
        assert rows[0][3] == "Completed (UTC)" and rows[1][3] == "12-08-26 17:26", tz


def test_the_csv_never_writes_a_formula(monkeypatch, tmp_path, store):
    c = _on(monkeypatch, tmp_path, hidden="")
    _done(store, "=cmd", "1.0", T1)
    rows = _csv(c.get("/api/courses/record.csv"))
    assert rows[1][0] == "'=cmd"


def test_the_file_name_is_safe(monkeypatch, tmp_path, store):
    from courses.router import _file_part

    assert _file_part("Kitty Cat") == "kitty-cat"
    assert _file_part('a"b/../c') == "a-b-c"
    assert _file_part("") == "member"


# --- the pages ------------------------------------------------------------------------------

def test_the_record_page_follows_the_conventions():
    html = (ROOT / "courses/frontend/record.html").read_text()
    assert html.index("/shared/busy.js") < html.index("/shared/textsize.js") < html.index("record.js")
    assert '<meta name="cbm-org" content="{{org}}" />' in html
    assert "/shared/grid.js" in html and "/shared/grid.css" in html
    for words in ("My training record", 'id="printBtn">Print<', 'id="downloadBtn">Download CSV<',
                  'id="homeBtn">Home<', 'id="centerBtn">Training center<', 'id="logoutBtn">Sign out<',
                  "Signed in as"):
        assert words in html, words
    js = (ROOT / "courses/frontend/assets/record.js").read_text()
    assert "CBMGrid.enhance" in js and "window.print()" in js and '"/record.csv?tz="' in js
    assert "function when(" in js and "Training record of " in js
    assert "confirm(" not in js and "alert(" not in js and ".disabled" not in js
    assert ".innerHTML" not in js


def test_printing_drops_the_buttons_and_keeps_the_name_and_date():
    css = (ROOT / "courses/frontend/assets/styles.css").read_text()
    block = css[css.index("@media print"):]
    assert ".trc__noprint" in block and ".trc__printed { display: block; }" in block
    assert ".trc__printed { display: none;" in css
    html = (ROOT / "courses/frontend/record.html").read_text()
    assert 'class="tc__user trc__noprint"' in html and '<div id="recordBar" class="trc__noprint"></div>' in html
    assert "vh)" not in css.replace("var(--cbm-vh, 1vh)", "").replace("var(--cbm-vw, 1vw)", "")


def test_the_training_center_has_a_way_in():
    html = (ROOT / "courses/frontend/center.html").read_text()
    assert 'id="recordBtn">My training record</button>' in html
    js = (ROOT / "courses/frontend/assets/center.js").read_text()
    assert 'location.href = "/courses/record"' in js


def test_the_reminders_panel_links_the_training_center_in_its_heading():
    js = (ROOT / "portal/frontend/home.js").read_text()
    fn = js[js.index("function needsLink("):js.index("function frame(f)")]
    assert 'f.key !== "needs" || !home.trainingCenter' in fn
    assert 'title: "Training center", url: "/courses/", target: "cbm-courses"' in fn
    assert "frame(needsLink(f, home))" in js
