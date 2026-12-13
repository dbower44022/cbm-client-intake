"""Central services, phase 4 (prds/central-services-plan.md CS13 to CS19,
stop 4a's rulings): triage, the two status sets and who changes them, the
Needs information clock, owner and hand-over, target releases, the review
view, and what the chapter API carries for phase 5."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta, timezone

import pytest

from central import contract, reports, triage
from central.service import Refused
from reporting import service as reporting
from tests.central_fakes import MemoryPeopleStore, MemoryReportStore
from tests.test_central_reports import SAM, Reports, _clear, _grant  # noqa: F401  (fixture)
from tests.test_central_signin import DOUG, MARK

CORA = {"userId": "u-cora", "userName": "cora.committee", "name": "Cora Committee",
        "email": "cora@example.org"}
NOW = datetime(2026, 12, 15, 15, 0, tzinfo=timezone.utc)  # a Tuesday
SUNDAY = date(2026, 12, 20)


def run(coro):
    return asyncio.run(coro)


# --- the rules alone, over the in-memory store ---------------------------------------------


SUPPORT = {"chapterId": "c1", "userId": "u-s", "name": "Sam", "chapterName": "BMA", "roles": ["support"]}
COMMITTEE = {"chapterId": "c1", "userId": "u-c", "name": "Cora", "chapterName": "BMA", "roles": ["committee"]}
BOTH = {**SUPPORT, "roles": ["support", "committee"]}
MEMBER = {"chapterId": "c1", "userId": "u-m", "name": "Mark", "chapterName": "BMA", "roles": []}
ROLE = {"support": SUPPORT, "committee": COMMITTEE}
OTHER = {"support": COMMITTEE, "committee": SUPPORT}


def _store_with(kind="problem", status="new", **extra):
    store = MemoryReportStore()
    base = {"id": "r1", "chapter_id": "c1", "chapter_report_id": "x1", "reference": "R1", "kind": kind,
            "title": "Save did nothing", "reporter_user_id": "u-m", "status": status,
            "received_at": NOW - timedelta(days=1), "context": {}}
    if status != "new":
        base["summary"] = "Saving a session can lose its notes"
    if status == "needs_info":
        base["prior_status"] = "confirmed" if kind == "problem" else "under_review"
    if status in triage.TARGETED:
        base.update(target_date=SUNDAY, priority="high")
    base.update(extra)
    run(store.add(base))
    run(store.add({**base, "id": "r0", "chapter_report_id": "x0", "reference": "R0", "status": "confirmed"}))
    return store


def _needs(kind: str, to: str) -> dict:
    """What a move needs, so each move can be made."""
    body = {"summary": "Saving a session can lose its notes", "priority": "high" if kind == "problem" else ""}
    if to == "needs_info":
        body["question"] = "Which session was it?"
    if to == "duplicate":
        body["duplicateOf"] = "r0"
    if to in triage.TARGETED:
        body["targetDate"] = SUNDAY.isoformat()
    if to in triage.SHIPPED:
        body["version"] = "0.460.0"
    return body


EVERY_MOVE = [(kind, frm, to, role) for kind, table in triage.MOVES.items()
              for frm, moves in table.items() for to, role in moves]
EVERY_MOVE += [(kind, closed, triage.TRIAGED_START[kind], "support") for kind in triage.STATUSES
               for closed in triage.STATUSES[kind] if closed in triage.CLOSED]


@pytest.mark.parametrize("kind, frm, to, role", EVERY_MOVE)
def test_every_status_change_by_its_role_is_allowed_and_by_every_other_refused(kind, frm, to, role):
    for who, allowed in ((ROLE[role], True), (OTHER[role], False), (MEMBER, False)):
        store = _store_with(kind, frm, shipped_version="0.459.0" if frm in triage.SHIPPED else "")
        report = run(store.get("r1"))
        body = {"to": to, "from": frm, **{k: v for k, v in _needs(kind, to).items() if v}}
        if allowed:
            run(triage.change_status(store, report, who, body, now=NOW))
            after = run(store.get("r1"))
            want = report["prior_status"] if to == triage.PRIOR else to
            assert after["status"] == want
            [ev] = [e for e in run(store.events("r1")) if e["kind"] == "status"]
            assert ev["details"]["fields"]["status"] == {"from": frm, "to": want}  # every change logged
        else:
            with pytest.raises(Refused) as exc:
                run(triage.change_status(store, report, who, body, now=NOW))
            assert exc.value.status == 403
            assert run(store.get("r1"))["status"] == frm and not run(store.events("r1"))


def test_a_move_that_is_not_in_the_set_is_refused():
    store = _store_with("idea", "new")
    with pytest.raises(Refused) as exc:
        run(triage.change_status(store, run(store.get("r1")), BOTH, {"to": "fixed", "from": "new"}, now=NOW))
    assert exc.value.status == 400
    store = _store_with("problem", "new")
    with pytest.raises(Refused):  # As designed and Can't reproduce are problems' only
        run(triage.change_status(_store_with("idea", "new"), run(_store_with("idea", "new").get("r1")),
                                 BOTH, {"to": "as_designed", "from": "new"}, now=NOW))


def test_a_report_someone_changed_meanwhile_is_refused():
    store = _store_with("problem", "new")
    with pytest.raises(Refused) as exc:
        run(triage.change_status(store, run(store.get("r1")), SUPPORT,
                                 {"to": "confirmed", "from": "confirmed", **_needs("problem", "confirmed")}, now=NOW))
    assert exc.value.status == 409


def test_triage_needs_a_summary_and_a_problem_needs_a_priority():
    store = _store_with("problem", "new")
    r = run(store.get("r1"))
    with pytest.raises(Refused, match="summary"):
        run(triage.change_status(store, r, SUPPORT, {"to": "confirmed", "from": "new", "priority": "high"}, now=NOW))
    with pytest.raises(Refused, match="priority"):
        run(triage.change_status(store, r, SUPPORT, {"to": "confirmed", "from": "new", "summary": "S"}, now=NOW))
    # Asking first, or closing as a duplicate, needs no summary.
    run(triage.change_status(store, r, SUPPORT, {"to": "needs_info", "from": "new", "question": "Which page?"}, now=NOW))
    idea = _store_with("idea", "new")
    with pytest.raises(Refused, match="Only problems"):
        run(triage.change_status(idea, run(idea.get("r1")), SUPPORT,
                                 {"to": "under_review", "from": "new", "summary": "S", "priority": "high"}, now=NOW))


def test_the_first_triage_makes_the_support_member_owner_and_scheduling_hands_it_to_the_developer():
    people = MemoryPeopleStore()
    run(people.seen("c1", "u-dev", "dev", "Dee Developer", "dee@example.org"))
    run(people.set_roles("c1", "u-dev", ["committee"], by="x"))
    run(people.seen("c1", "u-m", "mark", "Mark", "m@example.org"))
    store = _store_with("problem", "new")
    run(triage.change_status(store, run(store.get("r1")), SUPPORT,
                             {"to": "confirmed", "from": "new", **_needs("problem", "confirmed")}, now=NOW))
    r = run(store.get("r1"))
    assert (r["owner_user_id"], r["owner_name"], r["triaged_at"]) == ("u-s", "Sam", NOW)
    with pytest.raises(Refused, match="holds no central services role"):
        run(triage.change_status(store, r, COMMITTEE, {"to": "scheduled", "from": "confirmed",
                                 "targetDate": SUNDAY.isoformat(), "developer": "c1/u-m"}, people=people, now=NOW))
    run(triage.change_status(store, r, COMMITTEE, {"to": "scheduled", "from": "confirmed",
                             "targetDate": SUNDAY.isoformat(), "developer": "c1/u-dev"}, people=people, now=NOW))
    r = run(store.get("r1"))
    assert (r["owner_user_id"], r["owner_name"], r["target_date"]) == ("u-dev", "Dee Developer", SUNDAY)
    assert triage.target_words(r) == "The 12-20 release (Dec 20, 2026)"


def test_a_target_is_a_sunday_and_out_of_turn_only_for_a_critical_problem():
    store = _store_with("problem", "confirmed", priority="high")
    r = run(store.get("r1"))
    body = {"to": "scheduled", "from": "confirmed"}
    with pytest.raises(Refused, match="Sundays"):
        run(triage.change_status(store, r, COMMITTEE, {**body, "targetDate": "2026-12-16"}, now=NOW))
    with pytest.raises(Refused, match="passed"):
        run(triage.change_status(store, r, COMMITTEE, {**body, "targetDate": "2026-12-13"}, now=NOW))
    with pytest.raises(Refused, match="Critical"):
        run(triage.change_status(store, r, COMMITTEE, {**body, "targetDate": "2026-12-16", "outOfTurn": True}, now=NOW))
    run(triage.set_field(store, r, COMMITTEE, "priority", {"priority": "critical"}, now=NOW))  # committee may
    r = run(store.get("r1"))
    run(triage.change_status(store, r, COMMITTEE, {**body, "targetDate": "2026-12-16", "outOfTurn": True}, now=NOW))
    r = run(store.get("r1"))
    assert r["target_out_of_turn"] and triage.target_words(r).startswith("An out-of-turn release, expected Dec 16")
    idea = _store_with("idea", "approved")
    with pytest.raises(Refused, match="Only a problem"):
        run(triage.change_status(idea, run(idea.get("r1")), COMMITTEE,
                                 {"to": "planned", "from": "approved", "targetDate": "2026-12-16", "outOfTurn": True}, now=NOW))


def test_moving_a_target_is_the_committees_and_a_missed_target_shows_in_the_review():
    store = _store_with("problem", "scheduled", target_date=date(2026, 12, 13))
    r = run(store.get("r1"))
    assert triage.missed_target(r, NOW.date())
    view = triage.review(run(store.list()), NOW.date())
    assert [x["id"] for x in view["missed"]] == ["r1"]
    with pytest.raises(Refused) as exc:
        run(triage.set_field(store, r, SUPPORT, "target", {"targetDate": SUNDAY.isoformat()}, now=NOW))
    assert exc.value.status == 403
    run(triage.set_field(store, r, COMMITTEE, "target", {"targetDate": SUNDAY.isoformat()}, now=NOW))
    assert not triage.review(run(store.list()), NOW.date())["missed"]


def test_fixed_needs_its_version_and_shows_where_it_is_live():
    store = _store_with("problem", "scheduled")
    r = run(store.get("r1"))
    with pytest.raises(Refused, match="version"):
        run(triage.change_status(store, r, SUPPORT, {"to": "fixed", "from": "scheduled", "version": "soon"}, now=NOW))
    run(triage.change_status(store, r, SUPPORT, {"to": "fixed", "from": "scheduled", "version": "v0.460.0"}, now=NOW))
    r = run(store.get("r1"))
    assert r["shipped_version"] == "0.460.0" and r["closed_at"] == NOW and r["target_date"] == SUNDAY
    assert triage.live_at(r, {"last_version": "0.460.0"}) == "live"
    assert triage.live_at(r, {"last_version": "0.461.2"}) == "live"
    assert triage.live_at(r, {"last_version": "0.46.9"}) == "next"  # numbers, not letters
    assert triage.live_at(r, {"last_version": ""}) == "unknown"
    assert triage.live_at({"status": "scheduled"}, {"last_version": "1.0.0"}) == ""
    assert triage.offered_versions([{"last_version": "0.46.9"}, {"last_version": "0.460.0"}, {}], "0.455.0") \
        == ["0.460.0", "0.455.0", "0.46.9"]


def test_a_duplicate_points_at_the_original_never_at_another_duplicate():
    store = _store_with("problem", "new")
    run(store.add({"id": "r2", "chapter_id": "c1", "chapter_report_id": "x2", "reference": "R2", "kind": "problem",
                   "title": "Same again", "reporter_user_id": "u-m", "status": "duplicate", "duplicate_of": "r0",
                   "received_at": NOW, "context": {}}))
    run(triage.change_status(store, run(store.get("r1")), SUPPORT,
                             {"to": "duplicate", "from": "new", "duplicateOf": "r2"}, now=NOW))
    assert run(store.get("r1"))["duplicate_of"] == "r0"
    with pytest.raises(Refused, match="itself"):
        s2 = _store_with("problem", "new")
        run(triage.change_status(s2, run(s2.get("r1")), SUPPORT, {"to": "duplicate", "from": "new", "duplicateOf": "r1"}, now=NOW))


def test_as_designed_then_converted_to_an_idea():
    store = _store_with("problem", "confirmed", priority="low")
    run(triage.change_status(store, run(store.get("r1")), SUPPORT, {"to": "as_designed", "from": "confirmed"}, now=NOW))
    r = run(store.get("r1"))
    with pytest.raises(Refused) as exc:
        run(triage.set_field(store, r, COMMITTEE, "kind", {"kind": "idea"}, now=NOW))
    assert exc.value.status == 403
    run(triage.set_field(store, r, SUPPORT, "kind", {"kind": "idea"}, now=NOW))
    r = run(store.get("r1"))
    assert (r["kind"], r["status"], r["priority"], r["closed_at"]) == ("idea", "under_review", "", None)
    with pytest.raises(Refused, match="Only problems"):
        run(triage.set_field(store, r, SUPPORT, "priority", {"priority": "high"}, now=NOW))


# --- Needs information and its clock (CS13) -------------------------------------------------


def test_a_question_waits_and_the_reply_returns_the_report_to_where_it_was():
    store = _store_with("problem", "scheduled")
    r = run(store.get("r1"))
    with pytest.raises(Refused, match="question"):
        run(triage.change_status(store, r, SUPPORT, {"to": "needs_info", "from": "scheduled"}, now=NOW))
    run(triage.change_status(store, r, SUPPORT, {"to": "needs_info", "from": "scheduled",
                                                 "question": "Which session?"}, now=NOW))
    r = run(store.get("r1"))
    assert (r["status"], r["prior_status"], r["target_date"]) == ("needs_info", "scheduled", SUNDAY)
    run(triage.reporter_reply(store, r, MEMBER, "The 12-10 session with Riverside.", now=NOW))
    r = run(store.get("r1"))
    assert (r["status"], r["prior_status"]) == ("scheduled", "")
    msgs = [e for e in run(store.events("r1")) if e["kind"] == "message"]
    assert [m["side"] for m in msgs] == ["staff", "reporter"] and msgs[0]["details"]["question"]


@pytest.mark.parametrize("kind, closes_as", [("problem", "cant_reproduce"), ("idea", "declined")])
def test_an_unanswered_question_closes_30_days_after_the_reporter_first_saw_it(kind, closes_as):
    store = _store_with(kind, "needs_info", info_asked_at=NOW - timedelta(days=90))
    # Never seen: never closes, however long ago it was asked.
    assert run(triage.sweep(store, now=NOW))["closed"] == 0
    r = run(store.get("r1"))
    assert run(triage.reporter_saw(store, r, now=NOW)) is True
    assert run(triage.reporter_saw(store, run(store.get("r1")), now=NOW + timedelta(days=5))) is False  # first time only
    assert run(triage.sweep(store, now=NOW + timedelta(days=29, hours=23)))["closed"] == 0
    assert run(triage.sweep(store, now=NOW + timedelta(days=30)))["closed"] == 1
    r = run(store.get("r1"))
    assert r["status"] == closes_as and r["closed_at"]
    ev = [e for e in run(store.events("r1")) if e["kind"] == "status"][-1]
    assert ev["side"] == "system" and "30 days" in ev["text"]


def test_a_closed_reports_screenshot_goes_90_days_after_closing():
    store = _store_with("problem", "fixed", closed_at=NOW - timedelta(days=89), shipped_version="0.4.0")
    store.shots["r1"] = ("image/png", b"x")
    store.rows["r1"]["has_screenshot"] = True
    assert run(triage.sweep(store, now=NOW))["screenshotsDropped"] == 0
    assert run(triage.sweep(store, now=NOW + timedelta(days=1)))["screenshotsDropped"] == 1
    r = run(store.get("r1"))
    assert not r["has_screenshot"] and "90 days" in r["context"]["screenshotNote"] and r["status"] == "fixed"


# --- what members see (CS11, CS19) ------------------------------------------------------------


def test_the_summary_shows_only_once_triaged_and_carries_nothing_of_the_reporter():
    r = {"id": "r", "reference": "R", "kind": "problem", "status": "new", "summary": "", "title": "Riverside lost notes",
         "trying": "Client Riverside", "reporter_name": "Mark", "context": {"page": "/x?id=1"}}
    assert not triage.summarised(r)
    assert not triage.summarised({**r, "status": "confirmed"})  # no summary written
    assert not triage.summarised({**r, "status": "needs_info", "prior_status": "new", "summary": "S"})
    assert not triage.summarised({**r, "status": "duplicate", "summary": "S"})
    ok = {**r, "status": "confirmed", "summary": "Saving a session can lose its notes"}
    assert triage.summarised(ok)
    view = triage.summary_view(ok, None)
    flat = repr(view)
    for secret in ("Riverside", "Mark", "/x?id=1", "reporter", "title", "trying", "conversation"):
        assert secret not in flat, secret


def test_the_reporter_reads_the_conversation_but_never_a_note_or_the_owner():
    store = _store_with("problem", "confirmed", owner_name="Sam Support")
    r = run(store.get("r1"))
    run(triage.write(store, r, SUPPORT, "message", "Thanks, we can see it.", now=NOW))
    run(triage.write(store, r, SUPPORT, "note", "Looks like the 502 from Tuesday.", now=NOW))
    with pytest.raises(Refused):
        run(triage.write(store, r, MEMBER, "note", "x", now=NOW))
    view = triage.reporter_view(run(store.get("r1")), None, run(store.events("r1")))
    assert [m["text"] for m in view["conversation"]] == ["Thanks, we can see it."]
    assert "Sam Support" not in repr(view) and "502" not in repr(view)


# --- through the application: the screens and the chapter API ---------------------------------


def _world(monkeypatch):
    w = Reports(monkeypatch)
    w.file(MARK, title="Mark's problem")
    w.file(DOUG, kind="idea", title="Doug's idea", urgency="can_wait")
    w.file(MARK, title="Mark's test report")
    w.deliver()
    assert _grant(w, SAM, "support").status_code == 200
    assert _grant(w, CORA, "committee").status_code == 200
    assert _grant(w, DOUG, "administrator").status_code == 200
    ids = {r["title"]: r["id"] for r in run(w.reports.list())}
    return w, ids


def test_stop_4_as_the_screens_do_it(monkeypatch):
    w, ids = _world(monkeypatch)
    sam, cora, mark = w.browser(SAM), w.browser(CORA), w.browser(MARK)
    prob, idea, test = ids["Mark's problem"], ids["Doug's idea"], ids["Mark's test report"]
    page = sam.get(f"/central/api/reports/{prob}").json()
    assert {m["to"] for m in page["moves"] if m["allowed"]} == {"confirmed", "cant_reproduce", "as_designed",
                                                                "duplicate", "needs_info"}
    assert page["sundays"][0] == triage.next_sundays(datetime.now(timezone.utc).date())[0].isoformat()
    # Step 1: triage.
    r = sam.post(f"/central/api/reports/{prob}/status", json={"to": "confirmed", "from": "new",
                 "summary": "Saving a session can lose its notes", "priority": "high"})
    assert r.status_code == 200, r.text
    assert r.json()["report"]["ownerName"] == "Sam Support" and r.json()["report"]["statusWords"] == "Confirmed"
    assert sam.post(f"/central/api/reports/{idea}/status", json={"to": "under_review", "from": "new",
                    "summary": "Show a client's last session on the home page"}).status_code == 200
    assert sam.post(f"/central/api/reports/{test}/status", json={"to": "duplicate", "from": "new",
                    "duplicateOf": prob}).status_code == 200
    detail = sam.get(f"/central/api/reports/{prob}").json()
    assert [d["reference"] for d in detail["report"]["duplicates"]] == [run(w.reports.get(test))["reference"]]
    # The support team cannot approve; the committee can (step 2).
    r = sam.post(f"/central/api/reports/{idea}/status", json={"to": "approved", "from": "under_review"})
    assert r.status_code == 403 and "committee" in r.json()["detail"]
    sunday = page["sundays"][0]
    assert cora.post(f"/central/api/reports/{idea}/status", json={"to": "approved", "from": "under_review"}).status_code == 200
    assert cora.post(f"/central/api/reports/{idea}/status", json={"to": "planned", "from": "approved",
                     "targetDate": sunday, "developer": f"{w.chapter_id}/u-cora"}).status_code == 200
    assert cora.post(f"/central/api/reports/{prob}/status", json={"to": "scheduled", "from": "confirmed",
                     "targetDate": sunday}).status_code == 200
    # Step 3: a question; the report waits on its reporter in the review.
    assert sam.post(f"/central/api/reports/{prob}/status", json={"to": "needs_info", "from": "scheduled",
                    "question": "Which session was it?"}).status_code == 200
    rev = cora.get("/central/api/review").json()
    assert [r["id"] for r in rev["waiting"]] == [prob] and not rev["new"]
    assert sam.post(f"/central/api/reports/{prob}/note", json={"text": "Probably the 502."}).status_code == 200
    events = sam.get(f"/central/api/reports/{prob}").json()["events"]
    assert {e["kind"] for e in events} == {"status", "message", "note"}
    # Step 4: Mark sees his own report but cannot change it, and the review is refused.
    assert mark.get(f"/central/api/reports/{prob}").status_code == 200
    own = mark.get(f"/central/api/reports/{prob}").json()
    assert "events" not in own and "Probably the 502" not in repr(own)  # no notes, no history
    assert "ownerName" not in own["report"] and "Sam Support" not in repr(own)  # never the owner
    assert own["report"]["waitingOnYou"] and "Sam Support" not in repr(mark.get("/central/api/reports").json())
    r = mark.post(f"/central/api/reports/{prob}/status", json={"to": "confirmed", "from": "needs_info"})
    assert r.status_code == 403
    for path in (f"/central/api/reports/{idea}", f"/central/api/reports/{idea}/note"):
        r = mark.post(path + "/status" if path.endswith(idea) else path, json={"text": "x"})
        assert r.status_code == 404 and r.json()["detail"] == reports.NOT_FOUND
    assert mark.get(f"/central/api/reports/{idea}").status_code == 404
    assert mark.get("/central/api/review").status_code == 403


def test_the_administrator_role_alone_changes_no_report_and_hands_over_by_count(monkeypatch):
    w, ids = _world(monkeypatch)
    doug, sam, _ = w.browser(DOUG), w.browser(SAM), w.browser(MARK)
    prob = ids["Mark's problem"]
    assert doug.post(f"/central/api/reports/{prob}/status", json={"to": "confirmed", "from": "new"}).status_code == 404
    assert doug.get("/central/api/review").status_code == 403
    sam.post(f"/central/api/reports/{prob}/status", json={"to": "confirmed", "from": "new",
             "summary": "S", "priority": "normal"})
    r = sam.post(f"/central/api/people/{w.chapter_id}/u-sam/handover", json={"to": f"{w.chapter_id}/u-cora"})
    assert r.status_code == 403
    r = doug.post(f"/central/api/people/{w.chapter_id}/u-sam/handover", json={"to": f"{w.chapter_id}/u-mark"})
    assert r.status_code == 400 and "not on the support team" in r.json()["detail"]
    r = doug.post(f"/central/api/people/{w.chapter_id}/u-sam/handover", json={"to": f"{w.chapter_id}/u-cora"})
    assert r.json() == {"moved": 1} and run(w.reports.get(prob))["owner_user_id"] == "u-cora"
    # Cora leaves the committee: her open report goes back to the queue.
    r = doug.post(f"/central/api/people/{w.chapter_id}/u-cora/remove", json={"role": "committee"})
    assert r.json()["reportsReleased"] == 1 and run(w.reports.get(prob))["owner_user_id"] == ""


def _ask(w, user, endpoint, body=None, **path):
    return run(reporting.ask_central(w.settings(), w.link, endpoint, {"userId": user["userId"], **(body or {})},
                                     transport=w.transport, **path))


def test_the_chapter_api_carries_own_reports_in_full_and_others_only_as_summaries(monkeypatch):
    w, ids = _world(monkeypatch)
    sam = w.browser(SAM)
    prob, idea = ids["Mark's problem"], ids["Doug's idea"]
    run(reporting.run_once(w.settings(), w.link, None, force=True, transport=w.transport))  # hears 1.3
    assert w.link.row["central_api_version"] == contract.API_VERSION
    sam.post(f"/central/api/reports/{prob}/status", json={"to": "confirmed", "from": "new",
             "summary": "Saving a session can lose its notes", "priority": "high"})
    sam.post(f"/central/api/reports/{prob}/note", json={"text": "internal: the 502"})
    sam.post(f"/central/api/reports/{prob}/status", json={"to": "needs_info", "from": "confirmed",
             "question": "Which session?"})
    mine = _ask(w, MARK, "reports_mine")["reports"]
    assert {r["title"] for r in mine} == {"Mark's problem", "Mark's test report"}
    got = next(r for r in mine if r["id"] == prob)
    assert got["waitingOnYou"] and [m["text"] for m in got["conversation"]] == ["Which session?"]
    assert "internal" not in repr(mine) and "Sam" not in repr(mine)
    # Doug's idea is New: no one else sees it, not even as a summary.
    summaries = _ask(w, DOUG, "report_summaries")["reports"]
    assert [s["id"] for s in summaries] == [prob] and summaries[0]["summary"].startswith("Saving")
    assert "Mark" not in repr(summaries) and "title" not in summaries[0]
    # Another's report: the same 404 as none.
    for endpoint in ("report_seen", "report_reply"):
        with pytest.raises(reporting.Unavailable) as exc:
            _ask(w, DOUG, endpoint, {"text": "me too"}, report_id=prob)
        assert exc.value.status == 404 and str(exc.value) == reports.NOT_FOUND
    # Mark sees the question, then answers it: the report goes back to Confirmed.
    seen = _ask(w, MARK, "report_seen", report_id=prob)["report"]
    assert seen["status"] == "needs_info" and run(w.reports.get(prob))["info_seen_at"]
    back = _ask(w, MARK, "report_reply", {"text": "The Riverside one."}, report_id=prob)["report"]
    assert back["status"] == "confirmed" and [m["from"] for m in back["conversation"]] == ["support", "you"]
    assert idea  # untouched


def test_a_chapter_behind_the_central_system_still_delivers_and_asks_for_nothing_new(monkeypatch):
    w = Reports(monkeypatch)
    # The chapter last heard the central system at 1.2 (phase 3).
    w.link.row["central_api_version"] = "1.2"
    w.file(MARK)
    assert w.deliver()["delivered"] == 1
    with pytest.raises(reporting.Unavailable, match="older version"):
        run(reporting.ask_central(w.settings(), w.link, "reports_mine", {"userId": "u-mark"}, transport=w.transport))
    # A chapter sending the 1.2 handshake is served the report endpoint as before.
    from fastapi.testclient import TestClient

    token = run(w.link.get())["token"]
    from core.crypto import SecretCipher
    from tests.test_central_signin import KEY

    plain = SecretCipher(KEY).decrypt(token)
    client = TestClient(w.app)
    r = client.post(contract.ENDPOINTS["report"]["path"], headers={
        "Authorization": f"Bearer {plain}", contract.HEADER_API: "1.2", contract.HEADER_VERSION: "0.454.0"},
        json={"reportId": "old-1", "kind": "idea", "title": "From an older chapter",
              "reporter": {"userId": "u-mark"}})
    assert r.status_code == 200 and r.json()["stored"] == "new"


def test_the_phase_4_endpoints_are_additions_in_api_1_3():
    assert contract.parse(contract.API_VERSION) >= (1, 3)
    for name in ("reports_mine", "report_summaries", "report_reply", "report_seen"):
        assert contract.ENDPOINTS[name]["since"] == "1.3"
        assert contract.offers("1.3", name) and not contract.offers("1.2", name)
