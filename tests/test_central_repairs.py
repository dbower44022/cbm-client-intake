"""A defect verified and repaired by a program, with two approvals by a person
(#170, prds/170-defect-resolution-plan.md, tasks 1 and 2): the switch, the
role, the program's key, the cleaned and the full report, the plan, the repair
and the spending, through the addresses themselves."""

from __future__ import annotations

import asyncio
import io
import json
import re
from datetime import timedelta
from pathlib import Path

import pytest

from central import access, bootstrap, contract
from central.repairs import service
from central.repairs import store as repair_store
from central import store as central_store
from core.config import Settings, get_settings
from core.enrollment import digest
from tests.repairs_world import API, DEV, FOUND, PLAN, PNG, SUE, Shop, at, repair
from tests.test_central_signin import DOUG, MARK, _clear, run  # noqa: F401 — _clear is a fixture

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def shop(monkeypatch):
    yield Shop(monkeypatch)
    repair_store.use(None)
    central_store.use_reports(None)


@pytest.fixture
def repairs(shop, monkeypatch):
    """With repairs given out (DEFECT_REPAIRS)."""
    _set(monkeypatch, DEFECT_REPAIRS="true")
    return shop


def _set(monkeypatch, **values):
    for k, v in values.items():
        monkeypatch.setenv(k, str(v))
    get_settings.cache_clear()


PROGRAM_PATHS = ("/work", "/runs/x/progress", "/runs/x/others", "/runs/x/screenshot", "/runs/x/findings", "/runs/x/repair",
                 "/runs/x/stopped")


# --- the switch --------------------------------------------------------------------------------


def test_switched_off_the_addresses_answer_404_the_role_is_not_offered_and_nothing_else_changes(shop, monkeypatch):
    row = shop.planned()
    roles = [r["key"] for r in shop.seats["u-doug"].get("/central/api/people").json()["roles"]]
    assert roles[-1] == "developer" and shop.seats["u-dev"].get("/central/api/session").json()["repairsOn"] is True
    monkeypatch.delenv("DEFECT_VERIFICATION")
    get_settings.cache_clear()
    for path in PROGRAM_PATHS:
        assert shop.ask(path, status=404) == service.OFF
    for path in ("/overview", f"/reports/{row['id']}", f"/reports/{row['id']}/cleaned", f"/reports/{row['id']}/patch"):
        assert shop.call(SUE, "GET", path, status=404) == service.OFF
    for path in ("/one-more", f"/reports/{row['id']}/plan", f"/reports/{row['id']}/verify"):
        assert shop.call(DEV, "POST", path, {}, status=404) == service.OFF
    me = shop.seats["u-dev"].get("/central/api/session").json()
    assert me["roles"] == ["committee"] and me["repairsOn"] is False
    admin = shop.seats["u-doug"]
    assert "developer" not in [r["key"] for r in admin.get("/central/api/people").json()["roles"]]
    r = admin.post(f"/central/api/people/{shop.chapter_id}/u-sue/grant", json={"role": "developer"})
    assert r.status_code == 409 and "Developer" not in r.json()["detail"]
    assert all("repairWork" not in r for r in shop.seats["u-sue"].get("/central/api/reports").json()["reports"])
    shop.file(title="Another")                           # arrives as before, and waits for nothing
    assert len(shop.defects.data["run"]) == 1


def test_off_by_default_with_the_limits_the_plan_names():
    s = Settings(_env_file=None)
    assert s.defect_repairs is False
    assert (s.defect_verification, s.defect_monthly_budget, s.defect_verify_ceiling, s.defect_repair_ceiling) == (False, 50, 10, 20)
    assert access.offered(False) == access.SERVICE_ROLES and access.offered(False, False, True)[-1] == "developer"


# --- the program's key ----------------------------------------------------------------------------


def test_the_key_is_kept_as_a_hash_printed_once_and_opens_these_addresses_only(shop):
    assert shop.defects.key_row["key_hash"] == digest(shop.key)
    assert shop.key not in json.dumps([shop.defects.data, shop.defects.key_row, shop.people.history], default=str)
    old, shop.key = shop.key, run(service.issue_key(shop.defects, shop.people))
    for path in PROGRAM_PATHS:
        assert "newer one" in shop.ask(path, status=401, key=old)
    bearer = {"Authorization": f"Bearer {shop.key}"}
    for path in ("/session", "/reports", "/people", "/history", "/chapters", "/review", "/repairs/overview"):
        assert shop.program.get("/central/api" + path, headers=bearer).status_code == 401, path
    row = shop.file()
    for path in (f"/repairs/reports/{row['id']}/plan", "/repairs/one-more", f"/reports/{row['id']}/status", "/release-notes"):
        assert shop.program.post("/central/api" + path, json={}, headers=bearer).status_code in (401, 404), path
    for e in contract.ENDPOINTS.values():
        r = shop.program.request(e["method"], re.sub(r"\{\w+\}", "x", e["path"]), json={"userId": "u-mark"}, headers=bearer)
        assert r.status_code in (400, 401, 404), e["path"]


def test_no_persons_session_and_no_chapters_token_is_the_program(shop):
    from core.crypto import SecretCipher
    from tests.test_central_signin import KEY

    for who in (SUE, DEV, DOUG):
        r = shop.seats[who["userId"]].post(API + "/work", json={})
        assert r.status_code == 401
    shop.ask("/work", status=401, key=SecretCipher(KEY).decrypt(shop.link.row["token"]))


def test_the_console_prints_the_key_and_refuses_while_switched_off(shop, monkeypatch):
    def console():
        out = io.StringIO()
        return run(bootstrap._run(bootstrap.parser().parse_args(["repair-key"]), out=out)), out.getvalue()

    code, text = console()
    key = re.search(r"Repair program key: (\S+)", text).group(1)
    assert code == 0 and digest(key) == shop.defects.key_row["key_hash"]
    assert shop.ask("/work", key=key) == {"work": None, "why": "nothing", "words": "Nothing is waiting."}
    monkeypatch.delenv("DEFECT_VERIFICATION")
    get_settings.cache_clear()
    code, text = console()
    assert code == 2 and "switched off" in text


# --- what is offered (DR5) ------------------------------------------------------------------------------


def test_every_new_problem_waits_once_and_an_idea_never(shop):
    first = shop.file(title="First")
    shop.file(kind="idea", title="An idea")
    second = shop.file(title="Second")
    assert len(shop.defects.data["run"]) == 2
    # Delivered again by the chapter: still one.
    run(service.arrived(shop.defects, shop.people, first))
    assert len(shop.defects.data["run"]) == 2
    a, b = shop.take(), shop.take()
    assert [a["report"]["reference"], b["report"]["reference"]] == [first["reference"], second["reference"]]
    assert (a["kind"], a["attempt"], a["ceiling"]) == ("verify", 1, 10) and shop.take() is None


def test_a_problem_that_became_an_idea_or_was_closed_is_not_offered(shop):
    idea, closed = shop.file(), shop.file()
    shop.reports.rows[idea["id"]].update(kind="idea", status="under_review")
    shop.status(closed, "duplicate")
    assert shop.take() is None
    assert "only problems" in shop.act(SUE, idea, "verify", 409)
    assert "Reopen it first" in shop.act(SUE, closed, "verify", 409)
    shop.status(closed, "confirmed")
    assert shop.take()["report"]["reference"] == closed["reference"]


def test_the_chapters_answer_is_the_same_with_and_without_the_switch(shop, monkeypatch):
    shop.file()
    on = set(shop.answer)
    monkeypatch.delenv("DEFECT_VERIFICATION")
    get_settings.cache_clear()
    shop.file()
    assert on == set(shop.answer) == {"apiVersion", "majors", "reportId", "reference", "receivedAt", "stored"}
    assert contract.API_VERSION == "1.8" and not [n for n in contract.ENDPOINTS if "repair" in n or "defect" in n]


def test_a_report_is_kept_when_it_cannot_be_queued(shop, monkeypatch):
    async def broken(*a, **kw):
        raise RuntimeError("the database is down")

    monkeypatch.setattr(service, "arrived", broken)
    assert shop.file()["reference"]


# --- the cleaned copy and the full report (DR6) ---------------------------------------------------------------


def test_the_program_is_given_the_cleaned_copy_without_the_screenshot(shop):
    shop.file()
    work = shop.take()
    text = json.dumps(work["report"])
    assert work["report"]["full"] is False and "Jane" not in text and "mark" not in text.lower() and "image" not in text
    assert {"The screenshot"} <= {x["what"] for x in work["report"]["withheld"]}
    assert "withheld" in shop.tell(work, "screenshot", {}, 403)


def test_the_full_report_is_for_the_support_team_to_release_for_one_verification(shop):
    row = shop.file()
    assert "has not asked" in shop.act(SUE, row, "full", 409) or "already has" in shop.act(SUE, row, "full", 409)
    shop.tell(shop.take(), "findings", {**FOUND, "result": "needs_full", "plan": None, "missing": "the page's picture"})
    v = shop.view(row)
    assert (v["stage"], v["group"], v["found"]["findings"]["missing"]) == ("needs_full", "support", "the page's picture")
    assert "for the support team" in shop.act(DEV, row, "full", 403)
    assert shop.take() is None
    shop.act(SUE, row, "full")
    work = shop.take()
    assert work["report"]["full"] is True and "Jane Doe" in work["report"]["happened"]
    shot = shop.ask(f"/runs/{work['runId']}/screenshot", {"lease": work["lease"]}, raw=True)
    assert shot.content == PNG and shot.headers["cache-control"] == "private, no-store"
    assert "was given the full report" in shop.tell(work, "findings", {**FOUND, "result": "needs_full", "plan": None, "missing": "x"}, 400)
    shop.tell(work, "findings", {**FOUND, "result": "not_reproduced", "plan": None})
    # The next one is cleaned again.
    shop.act(SUE, row, "verify")
    work = shop.take()
    assert work["report"]["full"] is False and "Jane" not in json.dumps(work["report"])
    shop.tell(work, "screenshot", {}, 403)


def test_the_other_problems_are_always_cleaned_and_never_an_idea(shop):
    shop.file(title="Jane Doe's list is empty")
    shop.file(kind="idea", title="An idea")
    shop.file(title="Mine")
    work = shop.take()
    (other,) = shop.tell(work, "others", {})["reports"]
    assert "Jane" not in json.dumps(other) and other["status"] == "new" and len(other["reference"]) == 8


def test_a_report_that_cannot_be_cleaned_is_not_handed_out(shop, monkeypatch):
    row = shop.file()

    def broken(*a, **kw):
        raise ValueError("unexpected")

    monkeypatch.setattr(service.cleaning, "cleaned", broken)
    assert shop.take() is None
    v = shop.view(row)
    assert v["stage"] == "stopped" and "nothing was given to Claude" in v["runs"][0]["stoppedWhy"] and v["runs"][0]["cost"] == 0


# --- who may read and approve (DR3, CS11) -----------------------------------------------------------------------


def test_a_developer_without_another_role_can_neither_read_nor_approve(shop):
    row = shop.planned()
    for who in (MARK, DOUG):                                # Mark filed it; Doug is an administrator
        for path in ("/overview", f"/reports/{row['id']}", f"/reports/{row['id']}/cleaned", f"/reports/{row['id']}/patch"):
            assert "does not exist" in shop.call(who, "GET", path, status=404)
        for what in ("plan", "repair", "verify", "full"):
            assert "does not exist" in shop.act(who, row, what, 404, decision="approve", version=1)
        assert "does not exist" in shop.call(who, "POST", "/one-more", {}, status=404)
    assert "for a Developer" in shop.act(SUE, row, "plan", 403, decision="approve", version=1)
    shop.role(DEV, ["developer"])                           # the other role taken away: refused at once
    shop.act(DEV, row, "plan", 404, decision="approve", version=1)
    shop.role(DEV, ["support", "developer"])
    shop.act(DEV, row, "plan", decision="approve", version=1)


def test_a_reporter_and_every_chapter_answer_see_none_of_it(shop):
    from core.crypto import SecretCipher
    from tests.test_central_signin import KEY

    row = shop.planned()
    run(shop.reports.update(row["id"], {"summary": "The list is empty"}, []))
    marks = ("repair", "plan", "Reproduced", "asks for too many", "Opened the list", "verif", "defect")
    for path in ("/reports", f"/reports/{row['id']}", "/session"):
        r = shop.seats["u-mark"].get("/central/api" + path)
        body = r.text.replace('"repairsOn":true', "")       # the page's own switch
        assert r.status_code == 200 and not [m for m in marks if m in body], path
    head = {"Authorization": f"Bearer {SecretCipher(KEY).decrypt(shop.link.row['token'])}"}
    for path in ("/reports/mine", "/reports/summaries", f"/reports/{row['id']}/seen", "/reports/following", "/handshake"):
        r = shop.program.post("/central/api/v1" + path, json={"userId": "u-mark"}, headers=head)
        assert r.status_code == 200 and not [m for m in marks if m in r.text], path


# --- the plan (DR1) ------------------------------------------------------------------------------------------------


def test_a_plan_is_approved_by_its_version_once_the_report_is_confirmed(shop):
    row = shop.planned(status="new")
    v = shop.view(row, DEV)
    assert (v["stage"], v["group"], v["plan"]["version"]) == ("plan_early", "support", 1)
    assert "confirms it first" in v["whyNot"]["approve"] and v["whyNot"]["plan"] == ""
    assert "confirms it first" in shop.act(DEV, row, "plan", 409, decision="approve", version=1)
    shop.status(row, "confirmed")
    assert shop.view(row)["group"] == "developer"
    for wrong in (2, 0, None, "1"):
        assert "version 1 is the newest" in shop.act(DEV, row, "plan", 409, decision="approve", version=wrong)
    v = shop.act(DEV, row, "plan", decision="approve", version=1)
    assert v["stage"] == "queued" and v["plan"]["decidedBy"].startswith("Devon Eloper")
    assert "already approved by Devon" in shop.act(DEV, row, "plan", 409, decision="approve", version=1)
    assert shop.take() is None                              # DEFECT_REPAIRS is off: the plan waits
    assert shop.reports.rows[row["id"]]["status"] == "confirmed" and shop.reports.events_by.get(row["id"], []) == []


def test_an_approval_of_an_older_plan_is_refused(shop):
    row = shop.planned()
    v = shop.act(DEV, row, "plan", decision="return", version=1, comment="Ask for pages instead. Write to jane@example.org today.")
    assert v["stage"] == "waiting" and v["plan"]["state"] == "returned"
    work = shop.take()
    assert work["comment"] == "Ask for pages instead. Write to [email address] today."
    assert work["before"]["plan"]["version"] == 1 and work["before"]["result"] == "reproduced"
    assert "already returned" in shop.act(DEV, row, "plan", 409, decision="approve", version=1)
    shop.tell(work, "findings", {**FOUND, "plan": {**PLAN, "cause": "Another cause"}})
    assert "version 2 is the newest" in shop.act(DEV, row, "plan", 409, decision="approve", version=1)
    assert shop.act(DEV, row, "plan", decision="approve", version=2)["plan"]["cause"] == "Another cause"


def test_a_return_and_a_rejection_need_a_comment(shop):
    row = shop.planned()
    for what in ("return", "reject"):
        assert "Write a comment" in shop.act(DEV, row, "plan", 400, decision=what, version=1, comment="  ")
    shop.act(DEV, row, "plan", 400, decision="publish", version=1)
    assert shop.act(DEV, row, "plan", decision="reject", version=1, comment="Not worth it")["stage"] == "plan_rejected"
    assert shop.take() is None


def test_a_plan_cannot_be_approved_while_the_report_is_verified_again(shop):
    row = shop.planned()
    shop.act(SUE, row, "verify")
    assert "may change this plan" in shop.act(DEV, row, "plan", 409, decision="approve", version=1)
    shop.tell(shop.take(), "findings", {**FOUND, "result": "not_reproduced", "plan": None})
    v = shop.view(row, DEV)
    assert v["stage"] == "found" and v["plan"]["state"] == "replaced" and "replaced" in v["whyNot"]["plan"]


@pytest.mark.parametrize("change, words", [
    ({"result": "fine"}, "result must be one of"), ({"did": ""}, "what you did"), ({"plan": None}, "why there is no plan"),
    ({"plan": {**PLAN, "files": []}}, "Name the files"), ({"plan": {**PLAN, "cause": 5}}, "must be text"),
    ({"plan": {**PLAN, "cost": "6"}}, "should cost"), ({"result": "duplicate", "plan": None}, "duplicateOf"),
    ({"result": "not_reproduced"}, "Only a defect that was reproduced"), ({"suggestedStatus": "deleted"}, "suggestedStatus"),
    ({"saw": "x" * 20_001}, "longer than"), ({"testRecords": "one"}, "must be a list"), ({"cost": "free"}, "cost must be a number"),
], ids=lambda v: v if isinstance(v, str) else "")
def test_findings_that_lack_something_are_refused_in_words_and_can_be_sent_again(shop, change, words):
    shop.file()
    work = shop.take()
    assert words in shop.tell(work, "findings", {**FOUND, **change}, 400)
    assert shop.tell(work, "findings", FOUND) == {"recorded": "new", "planVersion": 1}
    assert shop.tell(work, "findings", FOUND) == {"recorded": "already"}
    assert len(shop.defects.data["plan"]) == 1


# --- the repair (DR4) ------------------------------------------------------------------------------------------------


def _offered(shop, commit="a" * 40):
    row = shop.planned()
    shop.act(DEV, row, "plan", decision="approve", version=1)
    work = shop.take()
    assert (work["kind"], work["ceiling"], work["plan"]["version"], work["plan"]["cause"]) == ("repair", 20, 1, PLAN["cause"])
    assert work["report"]["full"] is False
    shop.tell(work, "repair", repair(commit))
    return row


def test_a_repair_is_approved_by_its_one_commit_and_nothing_is_released(repairs):
    row = _offered(repairs)
    v = repairs.view(row, DEV)
    assert (v["stage"], v["repair"]["commit"], v["repair"]["outside"]) == ("repair_waits", "a" * 40, ["tests/test_x.py"])
    assert repairs.call(SUE, "GET", f"/reports/{row['id']}/patch")["patch"].startswith("diff --git")
    shot = repairs.call(SUE, "GET", f"/reports/{row['id']}/pictures/{v['repair']['pictures'][0]['id']}", raw=True)
    assert shot.content == PNG and [p["moment"] for p in v["repair"]["pictures"]] == ["before", "after"]
    for wrong in ("b" * 40, "a" * 12, "", None):
        assert "has changed" in repairs.act(DEV, row, "repair", 409, decision="approve", commit=wrong)
    assert "for a Developer" in repairs.act(SUE, row, "repair", 403, decision="approve", commit="a" * 40)
    assert "waits for a Developer" in repairs.act(SUE, row, "verify", 409)
    v = repairs.act(DEV, row, "repair", decision="approve", commit="a" * 40)
    assert v["stage"] == "release" and repairs.take() is None
    assert repairs.reports.rows[row["id"]]["status"] == "confirmed"


def test_an_approval_of_an_older_commit_is_refused(repairs):
    row = _offered(repairs)
    repairs.act(DEV, row, "repair", decision="return", commit="a" * 40, comment="Keep the order")
    work = repairs.take()
    assert work["comment"] == "Keep the order" and work["before"]["commit"] == "a" * 40
    assert "already returned" in repairs.act(DEV, row, "repair", 409, decision="approve", commit="a" * 40)
    assert "offered before" in repairs.tell(work, "repair", repair("a" * 40), 409)
    repairs.tell(work, "repair", repair("c" * 40))
    assert "has changed" in repairs.act(DEV, row, "repair", 409, decision="approve", commit="a" * 40)
    assert repairs.act(DEV, row, "repair", decision="approve", commit="c" * 40)["repair"]["version"] == 2


def test_an_unconfirmed_report_holds_its_repair(repairs):
    row = repairs.planned()
    repairs.act(DEV, row, "plan", decision="approve", version=1)
    repairs.status(row, "needs_info")
    assert repairs.take() is None
    repairs.status(row, "scheduled")
    repairs.tell(repairs.take(), "repair", repair())
    repairs.status(row, "new")
    assert "confirms it first" in repairs.act(DEV, row, "repair", 409, decision="approve", commit="a" * 40)


@pytest.mark.parametrize("change, words", [
    ({"commit": "abc"}, "40 characters"), ({"patch": ""}, "patch"), ({"suite": {"passed": 1}}, "suite.failed"),
    ({"test": {"name": "t"}}, "before the repair"), ({"pictures": [{"moment": "before", "label": "x", "data": "text"}]}, "Picture 1"),
], ids=["commit", "patch", "suite", "test", "picture"])
def test_a_repair_that_lacks_something_is_refused_in_words(repairs, change, words):
    row = repairs.planned()
    repairs.act(DEV, row, "plan", decision="approve", version=1)
    assert words in repairs.tell(repairs.take(), "repair", repair(**change), 400)


# --- the comparison with the report, and the hand-over (task 5) --------------------------------------------------------


def _line(text):
    return repair()["patch"] + f"diff --git a/tests/test_x.py b/tests/test_x.py\n@@ -0,0 +1 @@\n+{text}\n"


@pytest.mark.parametrize("change", [
    {"patch": _line('name = "Jane Doe"')}, {"patch": _line("# jane  doe")}, {"patch": _line('"jane.doe@bakery.example"')},
    {"patch": _line('phone = "(216) 555 0123"')}, {"patch": _line("65a1b2c3d4e5f6a7b")}, {"patch": _line("Maple Street Bakery")},
    {"patch": _line("zephyrine")}, {"commits": ["fix(x): the list for Jane Doe"]}, {"branch": "fix/maple-street-bakery-2165550123"},
], ids=["name", "name in small letters", "email", "number", "id", "company", "value", "commit", "branch"])
def test_a_detail_of_the_report_in_the_repair_stops_it_and_is_not_repeated(repairs, change):
    row = repairs.file(status="confirmed", happened="It was empty for Jane Doe, jane.doe@bakery.example, 216-555-0123.", context={
        "state": {"fields": [{"label": "Company", "value": "Maple Street Bakery"}, {"label": "Nickname", "value": "Zephyrine"}]},
        "bodies": [{"url": "/api/x", "received": '{"id":"65a1b2c3d4e5f6a7b"}'}]})
    repairs.tell(repairs.take(), "findings", FOUND)
    repairs.act(DEV, row, "plan", decision="approve", version=1)
    work = repairs.take()
    said = repairs.tell(work, "repair", repair(**change))
    assert said["recorded"] == "stopped" and "the repository is public" in said["why"]
    kept = json.dumps([said, repairs.defects.data["run"], repairs.defects.data["repair"], repairs.people.history], default=str).lower()
    assert not [w for w in ("jane", "doe", "maple", "zephyrine", "5550123", "65a1") if w in kept]
    v = repairs.view(row, DEV)
    assert v["repair"] is None and v["stage"] == "plan_waits" and repairs.take() is None


def test_what_is_public_already_and_ordinary_words_do_not_stop_a_repair(repairs):
    row = repairs.file(status="confirmed", happened="The Partner list is empty for Session Notes. Mark saw it too, on 0.525.1.", context={
        "state": {"fields": [{"label": "Status", "value": "Active"}, {"label": "City", "value": "Lakewood"}]}})
    repairs.tell(repairs.take(), "findings", FOUND)
    repairs.act(DEV, row, "plan", decision="approve", version=1)
    patch = ("diff --git a/a.py b/a.py\n@@ -1,2 +1,2 @@ def f():\n CITY = 'lakewood'\n-old\n+Active = mark(city='lakewood')  # the Partner list\n"
             f"+# report {row['reference']}, version 0.525.1\n")
    assert repairs.tell(repairs.take(), "repair", repair(patch=patch))["recorded"] == "new"


def test_a_change_to_a_file_that_is_not_text_is_refused(repairs):
    row = repairs.planned()
    repairs.act(DEV, row, "plan", decision="approve", version=1)
    assert "not text" in repairs.tell(repairs.take(), "repair", repair(patch="diff --git a/x b/x\nGIT binary patch\nliteral 3\n"), 400)


def test_the_coordinator_reads_the_approved_commits_and_nothing_else(repairs):
    from central import release_notes
    from tests.test_central_release_notes import MemoryReleaseNoteStore

    notes = MemoryReleaseNoteStore()
    central_store.use_release_notes(notes)
    try:
        key = run(release_notes.issue_key(notes, repairs.people))

        def approved(key, status=200):
            r = repairs.program.get(API + "/approved", headers={"Authorization": f"Bearer {key}"})
            assert r.status_code == status
            return r.json()

        row = _offered(repairs)
        assert approved(key) == {"approved": []}                       # finished is not approved
        repairs.act(DEV, row, "repair", decision="approve", commit="a" * 40)
        (one,) = approved(key)["approved"]
        assert (one["reference"], one["commit"], one["branch"]) == (row["reference"], "a" * 40, "fix/list")
        assert one["approvedBy"].startswith("Devon Eloper") and one["outsideThePlan"] == ["tests/test_x.py"]
        assert "Jane" not in json.dumps(one) and row["title"] not in json.dumps(one)
        approved(repairs.key, 401)                                     # the program does not read it
        repairs.ask("/work", status=401, key=key)                      # and this key is not the program's
        repairs.status(row, "fixed")
        assert approved(key) == {"approved": []}
    finally:
        central_store.use_release_notes(None)


def test_a_repair_that_stopped_needs_a_new_approval(repairs):
    row = repairs.planned()
    repairs.act(DEV, row, "plan", decision="approve", version=1)
    work = repairs.take()
    assert "This run is a repair" in repairs.tell(work, "findings", FOUND, 400)
    repairs.tell(work, "stopped", {"why": "No test fails before the repair", "soFar": "I tried twice"})
    v = repairs.view(row, DEV)
    assert v["stage"] == "plan_waits" and v["runs"][0]["stoppedWhy"].startswith("No test") and repairs.take() is None
    repairs.act(DEV, row, "plan", decision="approve", version=1)
    assert repairs.take()["kind"] == "repair"


# --- the money (DR8) -----------------------------------------------------------------------------------------------------


def _money(shop):
    return shop.call(DEV, "GET", "/overview")


def test_the_month_has_one_limit_and_a_run_gets_what_is_left(shop, monkeypatch):
    _set(monkeypatch, DEFECT_MONTHLY_BUDGET=25)
    for _ in range(4):
        shop.file()
    a, b, c = shop.take(), shop.take(), shop.take()
    assert [x["ceiling"] for x in (a, b, c)] == [10, 10, 5]                  # set aside, not yet spent
    m = _money(shop)
    assert (m["spent"], m["aside"], m["left"], m["warning"], m["blocked"]) == (25, 25, 0, True, 1)
    assert shop.ask("/work")["why"] == "limit"
    shop.tell(a, "findings", FOUND, cost=4)
    assert shop.take()["ceiling"] == 6
    assert _money(shop)["spent"] == 25


def test_a_run_is_told_to_stop_at_its_ceiling_and_its_cost_never_falls(shop):
    shop.file()
    work = shop.take()
    assert shop.tell(work, "progress", {}, cost=9.5)["stop"] is False
    assert shop.tell(work, "progress", {}, cost=10.2)["stop"] is True
    shop.tell(work, "progress", {}, cost=3)
    shop.tell(work, "stopped", {"why": "The ceiling is reached", "soFar": "The list is empty"}, cost=10.2)
    assert _money(shop)["spent"] == 10.2
    for wrong in (-1, True, None, 1e9):
        assert "cost must be a number" in shop.tell(work, "progress", {}, 400, cost=wrong)


def test_a_repair_waits_for_its_whole_ceiling_and_a_verification_goes_ahead(repairs, monkeypatch):
    _set(monkeypatch, DEFECT_MONTHLY_BUDGET=22)
    row = repairs.planned()                                                  # cost 1
    repairs.act(DEV, row, "plan", decision="approve", version=1)
    repairs.file()
    _set(monkeypatch, DEFECT_MONTHLY_BUDGET=20.5)
    v = repairs.view(row)
    assert v["waitsForMoney"] is True and v["stage"] == "queued"
    assert repairs.take()["kind"] == "verify"
    _set(monkeypatch, DEFECT_MONTHLY_BUDGET=100)
    assert repairs.take()["kind"] == "repair"


def test_at_the_limit_only_a_developer_allows_one_more_run(shop, monkeypatch):
    _set(monkeypatch, DEFECT_MONTHLY_BUDGET=10)
    assert "no permission is needed" in shop.call(DEV, "POST", "/one-more", {}, status=409)
    for _ in range(3):
        shop.file()
    first = shop.take()
    shop.tell(first, "findings", FOUND, cost=9.9)
    assert shop.take() is None                                               # ten cents are left
    assert "for a Developer" in shop.call(SUE, "POST", "/one-more", {}, status=403)
    assert shop.call(DEV, "POST", "/one-more", {})["oneMore"].startswith("Devon")
    assert "already allowed one more run" in shop.call(DEV, "POST", "/one-more", {}, status=409)
    extra = shop.take()
    assert extra["ceiling"] == 10 and shop.take() is None                     # one, and no second
    shop.tell(extra, "findings", FOUND, cost=8)
    assert _money(shop)["spent"] == 17.9 and shop.take() is None


def test_a_limit_or_a_ceiling_of_nothing_stops_the_work(shop, monkeypatch):
    shop.file()
    _set(monkeypatch, DEFECT_MONTHLY_BUDGET=0)
    assert shop.take() is None and "set to $0" in shop.call(DEV, "POST", "/one-more", {}, status=409)
    _set(monkeypatch, DEFECT_MONTHLY_BUDGET=50, DEFECT_VERIFY_CEILING=0)
    assert shop.take() is None


def _settings(**kw):
    return Settings(_env_file=None, defect_verification=True, **kw)


def _take(shop, now, **kw):
    return run(service.take(shop.defects, shop.people, shop.reports, {}, _settings(**kw), now=now))


def test_a_new_month_starts_afresh_and_an_unused_permission_does_not_carry_over(shop):
    for _ in range(3):
        shop.file()
    first = _take(shop, at(31), defect_monthly_budget=10)["work"]
    run(service.allow_one_more(shop.defects, shop.people, shop.reports.rows.values(), _settings(defect_monthly_budget=10),
                               {"chapterId": "c", "userId": "u", "name": "D", "roles": ["support", "developer"]}, now=at(31, 13)))
    later = at(1, month=2)
    run(service.progress(shop.defects, first["runId"], {"lease": first["lease"], "cost": 9}, now=later))
    # January's run still counts in January.
    assert _take(shop, later, defect_monthly_budget=10)["work"]["ceiling"] == 10
    assert _take(shop, later, defect_monthly_budget=10)["why"] == "limit"


def test_two_requests_at_once_never_pass_the_limit(shop):
    for _ in range(8):
        shop.file()

    async def race():
        s = _settings(defect_monthly_budget=25)
        return await asyncio.gather(*(service.take(shop.defects, shop.people, shop.reports, {}, s) for _ in range(8)))

    got = [r["work"] for r in run(race()) if r["work"]]
    assert sorted(w["ceiling"] for w in got) == [5, 10, 10] and len({w["runId"] for w in got}) == 3


# --- a run cut short (DR2) ---------------------------------------------------------------------------------------------------


def test_a_run_cut_short_is_offered_again_what_it_spent_counts_and_the_third_time_it_stops(shop):
    row = shop.file()
    now = at(5)
    first = _take(shop, now)["work"]
    run(service.progress(shop.defects, first["runId"], {"lease": first["lease"], "cost": 2.5}, now=now))
    assert _take(shop, now + timedelta(minutes=29))["work"] is None
    now += timedelta(minutes=31)
    second = _take(shop, now)["work"]
    assert second["runId"] == first["runId"] and second["attempt"] == 2 and second["lease"] != first["lease"]
    m = run(service.money(shop.defects, _settings(), now))
    assert (m.spent, m.aside) == (12.5, 10)
    # The first attempt comes back late: its cost is written down, its result is not used.
    with pytest.raises(service.Refused, match="lease ran out"):
        run(service.findings(shop.defects, shop.people, shop.reports, first["runId"],
                             {**FOUND, "lease": first["lease"], "cost": 3}, now=now))
    now += timedelta(hours=1)
    assert _take(shop, now)["work"]["attempt"] == 3
    now += timedelta(hours=1)
    assert _take(shop, now)["work"] is None
    # The second and the third never told a cost, so all that was set aside for them counts.
    assert run(service.money(shop.defects, _settings(), now)).spent == 23
    v = shop.view(row)
    assert v["stage"] == "stopped" and "3 times" in v["runs"][0]["stoppedWhy"] and v["runs"][0]["costKnown"] is False
    shop.act(SUE, row, "verify")


def test_a_lease_opens_its_own_run_and_no_other(shop):
    shop.file()
    shop.file()
    a, b = shop.take(), shop.take()
    for what in ("progress", "others", "findings", "stopped", "screenshot"):
        body = {**FOUND, "why": "x"}
        assert "does not carry the lease" in shop.ask(f"/runs/{a['runId']}/{what}", {**body, "lease": b["lease"], "cost": 1}, 403)
        shop.ask(f"/runs/{a['runId']}/{what}", {**body, "cost": 1}, 403)
    stored = json.dumps(shop.defects.data, default=str)
    assert a["lease"] not in stored and b["lease"] not in stored


def test_the_page_warns_after_a_day_of_silence_while_work_waits(shop):
    rows = list(shop.reports.rows.values())

    def silent(now):
        rows[:] = shop.reports.rows.values()
        who = {"chapterId": "c", "userId": "u", "roles": ["support"]}
        return run(service.overview(shop.defects, rows, _settings(), who, now=now))["program"]["silent"]

    run(shop.defects.heard(at(5), "1.0"))
    assert silent(at(9)) is False                               # nothing waits
    shop.file()
    assert silent(at(6, 11)) is False and silent(at(6, 13)) is True
    shop.ask("/work", {"programVersion": "1.1"})
    assert shop.defects.key_row["program_version"] == "1.1"


# --- the history, and nothing but the history -----------------------------------------------------------------------------------


def test_every_step_is_in_the_central_history_by_reference_only(repairs):
    """Administrators read the history and may see no report (CS11)."""
    row = repairs.file(title="SECRETTITLE")
    repairs.tell(repairs.take(), "findings", {**FOUND, "result": "needs_full", "plan": None, "missing": "SECRETMISSING"})
    repairs.act(SUE, row, "full")
    repairs.tell(repairs.take(), "findings", {**FOUND, "did": "SECRETDID"})
    repairs.status(row, "confirmed")
    repairs.act(DEV, row, "plan", decision="approve", version=1, comment="SECRETCOMMENT")
    repairs.tell(repairs.take(), "repair", repair(changed="SECRETCHANGE"))
    repairs.act(DEV, row, "repair", decision="approve", commit="a" * 40)
    mine = [h for h in repairs.people.history if h["category"] == service.CATEGORY and h["details"].get("report")]
    assert [h["action"] for h in mine] == [
        "Ask for a verification", "Start a run", "Report findings", "Release the full report", "Start a run", "Report findings",
        "Approve a repair plan", "Start a run", "Finish a repair", "Approve a finished repair"]
    assert all(h["details"]["report"] == row["reference"] and row["reference"] in h["summary"] for h in mine)
    assert "SECRET" not in json.dumps(mine, default=str) and "Devon Eloper" in mine[-1]["actor_name"] and "a" * 40 in mine[-1]["summary"]


def test_nothing_in_this_code_pushes_releases_or_changes_a_report():
    for path in (ROOT / "central/repairs").glob("*.py"):
        text = path.read_text()
        for never in ("subprocess", "os.system", "git push", "change_status(", "set_field(", "httpx", "triage.write("):
            assert never not in text, (path.name, never)


def test_the_word_lists_hold_no_name_among_the_words():
    from central.repairs.cleaning import NAMES, WORDS

    assert not NAMES & WORDS and len(WORDS) > 3000 and not {"mark", "grant", "will", "baker", "green"} & WORDS
