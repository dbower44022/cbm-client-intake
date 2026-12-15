"""Central services, phase 5 (prds/central-services-plan.md CS18 to CS20,
stop 5a's rulings): My reports, the network's reports by their summaries,
following and support, the report form's suggestions' endpoint, the home
page's report Reminders and their dismissal, the owner's alerts, a central
system at API 1.3, and the central system down."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from central import contract, reports, triage
from central.service import Refused
from portal import needs
from reporting import members
from reporting import service as reporting
from reporting import store as link_store_mod
from tests.central_fakes import MemoryDismissals, MemoryReportStore
from tests.test_central_reports import SAM, Reports, _clear, _grant  # noqa: F401  (fixture)
from tests.test_central_signin import DOUG, MARK
from tests.test_central_triage import CORA

NOW = datetime(2026, 12, 15, 15, 0, tzinfo=timezone.utc)


def run(coro):
    return asyncio.run(coro)


# --- the rules alone ---------------------------------------------------------------------------

MEMBER = {"chapterId": "c1", "userId": "u-m", "name": "Mark", "chapterName": "BMA", "roles": []}
OTHER = {"chapterId": "c2", "userId": "u-o", "name": "Olive", "chapterName": "Boston", "roles": []}


def _store(status="confirmed", **extra):
    store = MemoryReportStore()
    row = {"id": "r1", "chapter_id": "c1", "chapter_report_id": "x1", "reference": "R1", "kind": "problem",
           "title": "Riverside Bakery's notes vanished", "reporter_user_id": "u-m", "status": status,
           "summary": "Saving a session can lose its notes" if status != "new" else "",
           "received_at": NOW - timedelta(days=3), "context": {}}
    row.update(extra)
    run(store.add(row))
    return store


def test_a_member_follows_and_supports_only_a_triaged_report_of_someone_else():
    store = _store("new")
    with pytest.raises(Refused) as exc:  # another's New report: the same 404 as none (CS19)
        run(triage.follow(store, run(store.get("r1")), OTHER, following=True, supporting=False))
    assert exc.value.status == 404 and exc.value.detail == reports.NOT_FOUND
    store = _store("confirmed")
    with pytest.raises(Refused, match="your own report"):
        run(triage.follow(store, run(store.get("r1")), MEMBER, following=True, supporting=True))
    run(triage.follow(store, run(store.get("r1")), OTHER, following=True, supporting=False, now=NOW))
    f = run(store.follower("r1", "c2", "u-o"))
    assert f["followed_at"] == NOW and not f["supports"]
    # This is my problem too: support implies following, and the first
    # following time is kept.
    run(triage.follow(store, run(store.get("r1")), OTHER, following=True, supporting=True,
                      now=NOW + timedelta(hours=1)))
    f = run(store.follower("r1", "c2", "u-o"))
    assert f["supports"] and f["followed_at"] == NOW
    assert run(store.follow_counts()) == {"r1": {"followers": 1, "supporters": 1}}
    # Withdraw support, then stop following.
    run(triage.follow(store, run(store.get("r1")), OTHER, following=True, supporting=False))
    assert run(store.follow_counts())["r1"]["supporters"] == 0
    run(triage.follow(store, run(store.get("r1")), OTHER, following=False, supporting=False))
    assert run(store.follow_counts()) == {}


def test_a_closed_report_cannot_be_newly_followed_but_a_follower_may_leave():
    store = _store("fixed", shipped_version="0.460.0", closed_at=NOW)
    with pytest.raises(Refused, match="closed"):
        run(triage.follow(store, run(store.get("r1")), OTHER, following=True, supporting=False))
    run(store.set_follower("r1", "c2", "u-o", {"followed_at": NOW, "supports": True, "supported_at": NOW}))
    run(triage.follow(store, run(store.get("r1")), OTHER, following=False, supporting=False))
    assert run(store.follower("r1", "c2", "u-o")) is None


def test_the_committee_sees_the_count_and_a_member_only_their_own_support():
    store = _store("confirmed")
    run(store.set_follower("r1", "c2", "u-o", {"followed_at": NOW, "supports": True, "supported_at": NOW}))
    run(store.set_follower("r1", "c3", "u-p", {"followed_at": NOW, "supports": False, "supported_at": None}))
    r = run(store.get("r1"))
    staff = triage.triage_view(r, NOW.date(), {}, run(store.follow_counts()))
    assert staff["supportCount"] == 2 and staff["followerCount"] == 2  # the reporter counts as one
    member = triage.summary_view(r, None)
    member.update(triage.follow_fields(run(store.follower("r1", "c2", "u-o"))))
    assert member["supporting"] and member["following"]
    assert not any("count" in k.lower() for k in member)  # stop 5a, decision 1


@pytest.mark.parametrize("status, extra, words", [
    ("scheduled", {"target_date": datetime(2026, 12, 20).date()}, "Scheduled for the 12-20 release"),
    ("planned", {"kind": "idea", "target_date": datetime(2026, 12, 20).date()}, "Planned for the 12-20 release"),
    ("fixed", {"shipped_version": "0.460.0", "closed_at": NOW}, "Fixed in 0.460.0"),
    ("declined", {"kind": "idea", "closed_at": NOW}, "Closed: Declined"),
    ("cant_reproduce", {"closed_at": NOW}, "Closed: Can't reproduce"),
])
def test_a_milestone_is_each_change_that_answers_when_do_i_get_it(status, extra, words):
    r = {**run(_store(status, **extra).get("r1"))}
    stone = triage.milestone(r, {"last_version": "0.461.0"}, [])
    assert stone and stone["words"].startswith(words)
    if status == "fixed":
        assert "Live at your chapter" in stone["words"]
        later = triage.milestone(r, {"last_version": "0.459.0"}, [])
        assert later["key"] != stone["key"] and "next update" in later["words"]


@pytest.mark.parametrize("status", ["new", "confirmed", "under_review", "approved", "needs_info"])
def test_the_early_triage_steps_raise_no_milestone(status):
    assert triage.milestone(run(_store(status).get("r1")), None, []) is None


def test_a_moved_target_is_its_own_milestone():
    r = run(_store("scheduled", target_date=datetime(2026, 12, 27).date()).get("r1"))
    events = [{"kind": "status", "at": NOW, "details": {"to": "scheduled", "fields": {}}},
              {"kind": "field", "at": NOW + timedelta(days=2),
               "details": {"fields": {"target_date": {"from": "2026-12-20", "to": "2026-12-27"}}}}]
    stone = triage.milestone(r, None, events)
    assert stone["words"].startswith("Moved to the 12-27 release") and stone["at"] == NOW + timedelta(days=2)


def test_a_duplicate_names_its_original_by_summary_only_when_triaged():
    r = run(_store("duplicate", closed_at=NOW, duplicate_of="r0").get("r1"))
    original = {"id": "r0", "reference": "R0", "status": "confirmed", "summary": "Notes can vanish on save"}
    assert triage.milestone(r, None, [], original)["words"] == "Closed as a duplicate of R0: Notes can vanish on save"
    assert triage.milestone(r, None, [], {**original, "status": "new", "summary": ""})["words"] == \
        "Closed as a duplicate of R0"


def test_the_owner_is_alerted_to_a_comment_until_they_answer_and_to_a_missed_target():
    me = {"chapterId": "c1", "userId": "u-s", "roles": ["support"]}
    r = {"id": "r1", "reference": "R1", "title": "T", "status": "scheduled", "owner_chapter_id": "c1",
         "owner_user_id": "u-s", "target_date": (NOW - timedelta(days=7)).date()}
    reply = {"kind": "message", "side": "reporter", "at": NOW, "actor_chapter_id": "c1", "actor_user_id": "u-m"}
    alerts = triage.owner_alerts([r], {"r1": [reply]}, me, NOW.date())
    assert {a["kind"] for a in alerts} == {"comment", "missed"}
    answered = {"kind": "message", "side": "staff", "at": NOW + timedelta(hours=1),
                "actor_chapter_id": "c1", "actor_user_id": "u-s"}
    alerts = triage.owner_alerts([r], {"r1": [reply, answered]}, me, NOW.date())
    assert [a["kind"] for a in alerts] == ["missed"]
    assert triage.owner_alerts([r], {"r1": [reply]}, {**me, "userId": "u-other"}, NOW.date()) == []


# --- the Reminders' rules ------------------------------------------------------------------------


def test_own_report_reminders_name_a_question_a_new_message_and_a_milestone():
    asked = {"id": "r1", "title": "Mine", "waitingOnYou": True, "updatedAt": "x",
             "conversation": [{"id": "e1", "from": "support", "question": True, "at": NOW.isoformat()}],
             "milestone": None}
    [row] = members.own_rows([asked], NOW)
    assert row["kind"] == "reportq" and row["key"] == "q:r1:e1" and row["url"].endswith("?report=r1")
    answered = {**asked, "waitingOnYou": False,
                "conversation": asked["conversation"] + [{"id": "e2", "from": "you", "at": NOW.isoformat()}]}
    assert members.own_rows([answered], NOW) == []
    told = {**answered, "conversation": answered["conversation"] + [{"id": "e3", "from": "support"}],
            "milestone": {"key": "scheduled:2026-12-20:0", "words": "Scheduled for …", "at": NOW.isoformat()}}
    assert [r["key"] for r in members.own_rows([told], NOW)] == ["m:r1:e3", "s:r1:scheduled:2026-12-20:0"]


def test_a_follower_hears_only_of_changes_after_they_began_to_follow():
    stone = {"key": "scheduled:2026-12-20:0", "words": "Scheduled for the 12-20 release", "at": NOW.isoformat()}
    before = {"id": "r1", "summary": "S", "followedAt": (NOW + timedelta(hours=1)).isoformat(), "milestone": stone}
    after = {**before, "followedAt": (NOW - timedelta(hours=1)).isoformat()}
    assert members.followed_rows([before], NOW) == []
    [row] = members.followed_rows([after], NOW)
    assert row["key"] == "f:r1:scheduled:2026-12-20:0" and row["name"] == "S"
    items = needs.report_items([row])
    assert items[0]["dismiss"] == row["key"] and items[0]["chip"] == "Report" and items[0]["tone"] == "navy"
    assert needs.report_items(members.own_rows([{"id": "r2", "title": "Q", "waitingOnYou": True,
                                                 "conversation": []}], NOW))[0]["tone"] == "amber"
    assert [i["kind"] for i in needs.ordered(needs.report_items([row]) + [
        {"kind": "email", "tone": "navy", "age": 1, "name": "x"}])] == ["email", "report"]


# --- the whole way, chapter to central ----------------------------------------------------------


def _world(monkeypatch):
    w = Reports(monkeypatch)
    w.file(MARK, title="Mark's problem")
    w.file(DOUG, kind="idea", title="Doug's idea", urgency="can_wait")
    w.file(DOUG, title="Doug's problem")
    w.deliver()
    assert _grant(w, SAM, "support").status_code == 200
    assert _grant(w, CORA, "committee").status_code == 200
    run(reporting.run_once(w.settings(), w.link, None, force=True, transport=w.transport))
    assert w.link.row["central_api_version"] == contract.API_VERSION
    w.dismissals = MemoryDismissals()
    ids = {r["title"]: r["id"] for r in run(w.reports.list())}
    return w, ids


def _sam(w, rid, **body):
    r = w.browser(SAM).post(f"/central/api/reports/{rid}/status", json=body)
    assert r.status_code == 200, r.text


def _reminders(w, user):
    return run(members.reminders(w.settings(), w.link, w.dismissals, user, transport=w.transport))


def test_stop_5_the_whole_way(monkeypatch):
    w, ids = _world(monkeypatch)
    prob, idea, dprob = ids["Mark's problem"], ids["Doug's idea"], ids["Doug's problem"]
    # Step 1: the support team asks Mark a question; it reaches his Reminders.
    _sam(w, prob, to="confirmed", **{"from": "new"}, summary="Saving a session can lose its notes", priority="high")
    _sam(w, prob, to="needs_info", **{"from": "confirmed"}, question="Which session was it?")
    [q] = _reminders(w, MARK)
    assert q["kind"] == "reportq" and q["name"] == "Mark's problem"
    mine = run(members.my_reports(w.settings(), w.link, w.queue, MARK, transport=w.transport))
    assert not mine["unavailable"] and mine["features"]["follow"]
    got = next(r for r in mine["reports"] if r["id"] == prob)
    assert got["waitingOnYou"] and got["conversation"][0]["text"] == "Which session was it?"
    run(members.act(w.settings(), w.link, MARK, "report_seen", prob, transport=w.transport))
    assert run(w.reports.get(prob))["info_seen_at"]  # the 30-day clock started
    back = run(members.act(w.settings(), w.link, MARK, "report_reply", prob, {"text": "The Riverside one."},
                           transport=w.transport))
    assert back["status"] == "confirmed" and _reminders(w, MARK) == []
    # Sam's alert as owner: the reporter wrote.
    alerts = w.browser(SAM).get("/central/api/reports").json()["alerts"]
    assert [(a["id"], a["kind"]) for a in alerts] == [(prob, "comment")]

    # Step 2: Doug follows Mark's report; a status change reaches his Reminders.
    net = run(members.network(w.settings(), w.link, DOUG, transport=w.transport))
    assert [r["id"] for r in net["reports"]] == [prob] and not net["reports"][0]["following"]
    run(members.act(w.settings(), w.link, DOUG, "report_follow", prob, {"following": True},
                    transport=w.transport))
    assert _reminders(w, DOUG) == []  # following says nothing until a change
    cora = w.browser(CORA)
    sunday = cora.get(f"/central/api/reports/{prob}").json()["sundays"][0]
    assert cora.post(f"/central/api/reports/{prob}/status",
                     json={"to": "scheduled", "from": "confirmed", "targetDate": sunday}).status_code == 200
    [row] = _reminders(w, DOUG)
    assert row["key"].startswith(f"f:{prob}:scheduled:") and row["reason"].startswith("Scheduled for the ")
    assert row["name"] == "Saving a session can lose its notes"  # the summary, never Mark's title
    # Dismissed: gone on every computer until the next such change.
    run(w.dismissals.add("u-doug", row["key"], NOW))
    assert _reminders(w, DOUG) == []

    # Step 3: Mark types a title like Doug's problem's summary and supports it.
    _sam(w, dprob, to="confirmed", **{"from": "new"}, summary="The sessions grid forgets its filter", priority="normal")
    sums = run(members.network(w.settings(), w.link, MARK, transport=w.transport))["reports"]
    hit = next(r for r in sums if r["id"] == dprob)
    assert not hit["yours"] and "supportCount" not in hit
    done = run(members.act(w.settings(), w.link, MARK, "report_follow", dprob,
                           {"following": True, "supporting": True}, transport=w.transport))
    assert done["supporting"] and done["following"]
    seen = w.browser(SAM).get(f"/central/api/reports/{dprob}").json()["report"]
    assert seen["supportCount"] == 2 and seen["followerCount"] == 1

    # Step 4: Doug's New idea is shown to no one else, even as a summary.
    sums = run(members.network(w.settings(), w.link, MARK, transport=w.transport))["reports"]
    assert idea not in {r["id"] for r in sums}
    assert "Doug's problem" not in repr(sums) and "Riverside" not in repr(sums)
    for endpoint, body in (("report_follow", {"following": True}), ("report_seen", {}), ("report_reply", {"text": "x"})):
        with pytest.raises(reporting.Unavailable) as exc:
            run(members.act(w.settings(), w.link, MARK, endpoint, idea, body, transport=w.transport))
        assert exc.value.status == 404 and str(exc.value) == reports.NOT_FOUND


def test_a_report_waiting_to_send_shows_and_the_central_system_down_is_said_in_words(monkeypatch):
    w, _ = _world(monkeypatch)
    w.file(MARK, title="Sent while the central system was down")
    w.link.row["central_url"] = "https://central.example.org"

    import httpx

    class Down(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            raise httpx.ConnectError("down")

    mine = run(members.my_reports(w.settings(), w.link, w.queue, MARK, transport=Down()))
    assert [r["title"] for r in mine["waiting"]] == ["Sent while the central system was down"]
    assert mine["waiting"][0]["statusWords"] == "Waiting to send" and mine["reports"] == []
    assert mine["unavailable"].startswith("Central services are unavailable")
    net = run(members.network(w.settings(), w.link, MARK, transport=Down()))
    assert net["unavailable"].startswith("Central services are unavailable")
    with pytest.raises(reporting.Unavailable):
        run(members.reminders(w.settings(), w.link, w.dismissals, MARK, transport=Down()))


def test_a_central_system_at_api_1_3_keeps_following_dark(monkeypatch):
    w, ids = _world(monkeypatch)
    w.link.row["central_api_version"] = "1.3"
    _sam(w, ids["Mark's problem"], to="confirmed", **{"from": "new"}, summary="S", priority="high")
    mine = run(members.my_reports(w.settings(), w.link, w.queue, MARK, transport=w.transport))
    assert mine["features"] == {"mine": True, "network": True, "follow": False, "following": False}
    assert run(members.network(w.settings(), w.link, DOUG, transport=w.transport))["reports"]
    with pytest.raises(reporting.Unavailable, match="older version"):
        run(members.act(w.settings(), w.link, DOUG, "report_follow", ids["Mark's problem"], {"following": True},
                        transport=w.transport))
    # Reminders still read the reporter's own reports, and ask nothing newer.
    assert _reminders(w, MARK) == []
    w.link.row["central_api_version"] = "1.2"
    assert not members.connected(w.settings(), run(w.link.get()))
    assert _reminders(w, MARK) == []


def test_the_new_endpoints_are_additions_in_api_1_4():
    assert contract.parse(contract.API_VERSION) >= (1, 4)
    for name in ("report_follow", "reports_following"):
        assert contract.ENDPOINTS[name]["since"] == "1.4"
        assert contract.offers("1.4", name) and not contract.offers("1.3", name)


# --- the chapter's own routes --------------------------------------------------------------------


def _chapter_client(w, monkeypatch, user):
    """The chapter's application as ``user``, speaking to the central system in the test."""
    from core.config import get_settings

    for k, v in {"CENTRAL_REPORTING": "true", "CENTRAL_SERVICES_URL": "https://central.example.org",
                 "APP_ENCRYPTION_KEY": w.settings().app_encryption_key}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("reporting.router.current_user", lambda request, key=None: user)
    real = reporting._post

    async def _post(url, settings, token="", body=None, transport=None):
        return await real(url, settings, token=token, body=body, transport=transport or w.transport)

    monkeypatch.setattr("reporting.service._post", _post)
    link_store_mod.use_dismissals(w.dismissals)
    return TestClient(w.app, base_url="https://testserver")


def test_my_reports_routes_and_dismissing_a_reminder(monkeypatch):
    w, ids = _world(monkeypatch)
    prob = ids["Mark's problem"]
    _sam(w, prob, to="confirmed", **{"from": "new"}, summary="Saving a session can lose its notes", priority="high")
    try:
        mark = _chapter_client(w, monkeypatch, MARK)
        r = mark.get("/reporting/api/mine")
        assert r.status_code == 200 and {x["title"] for x in r.json()["reports"]} == {"Mark's problem"}
        assert mark.get("/reporting/api/network").json()["reports"][0]["yours"] is True
        assert mark.post(f"/reporting/api/reports/{prob}/reply", json={"text": " "}).status_code == 400
        assert mark.post(f"/reporting/api/reports/{prob}/reply", json={"text": "More detail."}).status_code == 200
        r = mark.post(f"/reporting/api/reports/{prob}/follow", json={"following": True, "supporting": True})
        assert r.status_code == 400 and "own report" in r.json()["detail"]
        r = mark.post(f"/reporting/api/reports/{ids['Doug\'s idea']}/follow", json={"following": True})
        assert r.status_code == 404 and r.json()["detail"] == reports.NOT_FOUND
        assert mark.post("/reporting/api/reminders/dismiss", json={"key": "nonsense"}).status_code == 400
        assert mark.post("/reporting/api/reminders/dismiss", json={"key": f"m:{prob}:e1"}).status_code == 200
        assert run(w.dismissals.keys("u-mark")) == {f"m:{prob}:e1"}
        state = mark.get("/reporting/api/state").json()
        assert state == {"reports": True, "myReports": True, "detail": False}
        page = mark.get("/reporting/reports/")
        assert page.status_code == 200 and "My reports" in page.text and "/shared/busy.js" in page.text
        monkeypatch.setenv("CENTRAL_REPORTING", "false")
        from core.config import get_settings

        get_settings.cache_clear()
        assert mark.get("/reporting/reports/").status_code == 404
        assert mark.get("/reporting/api/mine").status_code == 404
    finally:
        link_store_mod.use_dismissals(None)


def test_every_new_answer_keeps_the_reporters_words_from_others(monkeypatch):
    w, ids = _world(monkeypatch)
    prob = ids["Mark's problem"]
    _sam(w, prob, to="confirmed", **{"from": "new"}, summary="Saving a session can lose its notes", priority="high")
    run(members.act(w.settings(), w.link, DOUG, "report_follow", prob, {"following": True, "supporting": True},
                    transport=w.transport))
    following = run(reporting.ask_central(w.settings(), w.link, "reports_following", {"userId": "u-doug"},
                                          transport=w.transport))["reports"]
    text = repr(following)
    assert [r["id"] for r in following] == [prob]
    # The reporter's words, name and page, and the error line's own words. The
    # error's status, 502, is checked as a value below: as bare characters it
    # also turns up by chance inside a random id or a time stamp (#133).
    for secret in ("Mark's problem", "The button spun", "Mark Marketing", "0123456789abcdef0", "Bad Gateway", "/api/x"):
        assert secret not in text
    keys, values = set(), []

    def walk(x):
        if isinstance(x, dict):
            keys.update(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v)
        else:
            values.append(x)

    walk(following)
    # No answer carries the error lines, under any name the report keeps them
    # by, and no field of any answer is the error's status.
    assert not keys & {"failures", "context", "requests", "page", "happened", "trying", "expected", "title", "reporter"}
    assert 502 not in values and "502" not in values
    # The dates and ids the old check tripped over are still there to trip it.
    assert any(isinstance(v, str) and v == prob for v in values)
