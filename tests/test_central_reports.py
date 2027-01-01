"""Central services, phase 3 (prds/central-services-plan.md CS8, CS10, CS11,
CS20): a report saved at the chapter, delivered by the worker with retries,
stored once at the central system, and shown only to the reporter, the
support team and the committee."""

from __future__ import annotations

import asyncio
import base64
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from central import contract, reports, service
from central import store as central_store
from core.config import get_settings
from reporting import delivery
from reporting import store as link_store_mod
from tests.central_fakes import MemoryQueue, MemoryReportStore
from tests.test_central_signin import BASE, DOUG, KEY, MARK, World

ROOT = Path(__file__).resolve().parent.parent
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
SHOT = "data:image/png;base64," + base64.b64encode(PNG).decode()
SAM = {"userId": "u-sam", "userName": "sam.support", "name": "Sam Support", "email": "sam@example.org"}


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def _clear(monkeypatch):
    get_settings.cache_clear()

    async def _no_refresh(store, settings):
        return False

    # First, or setup.router keeps the stand-in for every later test in this process.
    import setup.router  # noqa: F401

    monkeypatch.setattr("core.settings_store.refresh_into_config", _no_refresh)
    yield
    get_settings.cache_clear()
    central_store.use(None)
    central_store.use_people(None)
    central_store.use_reports(None)
    link_store_mod.use(None)
    link_store_mod.use_queue(None)


class Reports(World):
    """The phase 2 world, plus the central system's reports and the chapter's queue."""

    def __init__(self, monkeypatch, own=None):
        self.reports, self.queue = MemoryReportStore(), MemoryQueue()
        central_store.use_reports(self.reports)
        super().__init__(monkeypatch, own)
        link_store_mod.use(self.link)
        link_store_mod.use_queue(self.queue)
        self.alerts = []

    def file(self, user=MARK, **body):
        values = {"kind": "problem", "title": "Save did nothing", "happened": "The button spun.",
                  "urgency": "slows", "page": "/mentorsessions/?id=0123456789abcdef0", "app": "Client Management",
                  "screenshot": SHOT, "failures": [{"kind": "http", "method": "PUT", "url": "/api/x",
                                                    "status": 502, "message": "Bad Gateway", "page": "/p"}]}
        values.update(body)
        return run(delivery.capture(self.settings(), self.queue, user, values, browser="Firefox"))

    def deliver(self, **kw):
        return run(delivery.deliver_due(self.settings(), self.link, self.queue,
                                        transport=self.transport, **kw))


def _grant(w, user, role):
    w.browser(user)  # listed on first sign-in
    return w.bootstrap_grant(user, role)


# --- the contract --------------------------------------------------------------------------


def test_reports_are_an_addition_in_api_1_2():
    assert contract.parse(contract.API_VERSION) >= (1, 2)
    assert contract.ENDPOINTS["report"]["since"] == "1.2"
    assert contract.offers("1.2", "report") and contract.offers("1.7", "report")
    assert not contract.offers("1.1", "report") and not contract.offers("", "report")


# --- the chapter keeps it, the worker sends it (CS20) ----------------------------------------


def test_a_report_is_saved_first_then_delivered_and_the_chapters_screenshot_deleted(monkeypatch):
    w = Reports(monkeypatch)
    saved = w.file()
    row = run(w.queue.get(saved["id"]))
    assert row["status"] == "waiting" and row["screenshot"] == PNG and saved["screenshotKept"]
    assert w.deliver() == {"delivered": 1, "waiting": 0, "refused": 0}
    row = run(w.queue.get(saved["id"]))
    assert row["status"] == "delivered" and row["screenshot"] is None and row["central_reference"]
    [stored] = run(w.reports.list())
    assert stored["chapter_report_id"] == saved["id"] and stored["reference"] == row["central_reference"]
    assert stored["kind"] == "problem" and stored["reporter_user_id"] == "u-mark"
    ctx = stored["context"]
    # What the application adds, never what the page claims (CS10).
    from core.version import __version__

    assert ctx["version"] == __version__ and ctx["recordId"] == "0123456789abcdef0"
    assert ctx["app"] == "Client Management" and ctx["browser"] == "Firefox"
    assert ctx["chapterName"] == "Business Mentors Association"
    assert ctx["failures"][0]["status"] == 502 and ctx["failures"][0]["page"] == "/p"
    assert run(w.reports.screenshot(stored["id"])) == ("image/png", PNG)


def test_a_report_delivered_twice_is_stored_once(monkeypatch):
    w = Reports(monkeypatch)
    saved = w.file()
    w.deliver()
    # The answer was lost on the way back: the chapter sends it again.
    row = run(w.queue.get(saved["id"]))
    run(w.queue.update(saved["id"], status="waiting", screenshot=PNG,
                       next_attempt_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    assert w.deliver()["delivered"] == 1
    assert len(run(w.reports.list())) == 1
    assert run(w.queue.get(saved["id"]))["central_reference"] == row["central_reference"]


def test_delivery_waits_while_the_central_system_is_switched_off_then_goes(monkeypatch):
    w = Reports(monkeypatch)
    monkeypatch.setenv("CENTRAL_SERVICES", "false")
    get_settings.cache_clear()
    saved = w.file()
    assert w.deliver() == {"delivered": 0, "waiting": 1, "refused": 0}
    row = run(w.queue.get(saved["id"]))
    assert row["status"] == "waiting" and row["attempts"] == 1 and "not switched on" in row["last_error"]
    assert row["screenshot"] == PNG  # nothing deleted until accepted
    assert w.deliver()["waiting"] == 0  # not due again for a minute
    monkeypatch.setenv("CENTRAL_SERVICES", "true")
    get_settings.cache_clear()
    later = datetime.now(timezone.utc) + timedelta(seconds=delivery.BACKOFF_SECONDS[0] + 1)
    assert w.deliver(now=later)["delivered"] == 1
    assert len(run(w.reports.list())) == 1


def test_check_now_sends_a_waiting_report_whatever_its_wait(monkeypatch):
    w = Reports(monkeypatch)
    monkeypatch.setenv("CENTRAL_SERVICES", "false")
    get_settings.cache_clear()
    w.file()
    w.deliver()
    monkeypatch.setenv("CENTRAL_SERVICES", "true")
    get_settings.cache_clear()
    assert w.deliver()["delivered"] == 0
    assert w.deliver(every=True)["delivered"] == 1


def test_the_back_off_grows_to_ten_minutes():
    assert [delivery._wait(n) for n in (1, 2, 3, 4, 5, 9)] == [60, 120, 300, 600, 600, 600]


def test_a_refused_report_stops_and_a_stuck_one_raises_the_alert_once(monkeypatch):
    w = Reports(monkeypatch)
    saved = w.file()
    bad = json.loads(run(w.queue.get(saved["id"]))["payload"])
    bad["title"] = ""
    run(w.queue.update(saved["id"], payload=json.dumps(bad)))
    assert w.deliver()["refused"] == 1
    assert run(w.queue.get(saved["id"]))["status"] == "refused"
    monkeypatch.setenv("CENTRAL_SERVICES", "false")
    get_settings.cache_clear()
    stuck = w.file(title="Stuck one")
    run(w.queue.update(stuck["id"], created_at=datetime.now(timezone.utc) - timedelta(hours=25)))
    w.deliver()
    sent = []

    async def _send(settings, text):
        sent.append(text)

    later = datetime.now(timezone.utc) + timedelta(hours=delivery.STUCK_HOURS + 1)
    assert run(delivery.alert_stuck(w.settings(), w.queue, now=later, send=_send)) == 2
    assert stuck["reference"] in sent[0] and "refused by the central system" in sent[0]
    assert run(delivery.alert_stuck(w.settings(), w.queue, now=later, send=_send)) == 0
    assert len(sent) == 1


def test_nothing_is_tried_while_the_chapter_cannot_send(monkeypatch):
    w = Reports(monkeypatch)
    w.file()
    old = {**w.link.row, "central_api_version": "1.1"}
    w.link.row = old
    assert w.deliver() == {"delivered": 0, "waiting": 0, "refused": 0}
    assert run(w.queue.waiting()) == 1


# --- what the form sends (CS10) -------------------------------------------------------------


def test_the_form_needs_a_kind_a_title_an_answer_and_the_urgency(monkeypatch):
    w = Reports(monkeypatch)
    for body, words in (({"kind": "complaint"}, "Problem or Idea"), ({"title": " "}, "short title"),
                        ({"happened": ""}, "at least one"), ({"urgency": "yesterday"}, "how urgent")):
        with pytest.raises(delivery.NotSaved, match=words):
            w.file(**body)
    assert not w.queue.rows


def test_a_screenshot_that_is_not_a_picture_or_too_large_is_dropped_and_the_report_kept(monkeypatch):
    w = Reports(monkeypatch)
    saved = w.file(screenshot="data:text/html;base64,PGI+")
    assert not saved["screenshotKept"] and "PNG or JPEG" in saved["screenshotNote"]
    big = "data:image/png;base64," + base64.b64encode(PNG + b"\x00" * reports.SCREENSHOT_MAX_BYTES).decode()
    saved = w.file(screenshot=big)
    assert not saved["screenshotKept"] and "larger than 1.5 MB" in saved["screenshotNote"]
    w.deliver()
    assert all(not r["has_screenshot"] and r["context"]["screenshotNote"] for r in run(w.reports.list()))


def test_the_record_id_is_read_from_the_page_address():
    assert delivery.record_id("/mentorsessions/?id=0123456789abcdef0&tab=sessions") == "0123456789abcdef0"
    assert delivery.record_id("/directory/contacts/record/0123456789abcdef0") == "0123456789abcdef0"
    assert delivery.record_id("/central/?chapter=6f1c2a3b-1d2e-4f50-9a8b-7c6d5e4f3a2b") \
        == "6f1c2a3b-1d2e-4f50-9a8b-7c6d5e4f3a2b"
    assert delivery.record_id("/analytics/?page=home") == ""


def test_failures_are_capped_and_cut_short():
    many = [{"kind": "network", "url": "/api/" + str(i), "message": "x" * 900, "secret": "kept?"}
            for i in range(25)]
    out = reports.clean_failures(many)
    assert len(out) == reports.MAX_FAILURES == 10 and out[-1]["url"] == "/api/24"
    assert len(out[0]["message"]) == 300 and "secret" not in out[0]


# --- who sees a report (CS11) ---------------------------------------------------------------


def test_the_support_team_and_the_committee_see_every_report_and_a_member_only_their_own(monkeypatch):
    w = Reports(monkeypatch)
    w.file(MARK, title="Mark's problem")
    w.file(DOUG, kind="idea", title="Doug's idea")
    w.deliver()
    mark_id = next(r["id"] for r in run(w.reports.list()) if r["reporter_user_id"] == "u-mark")
    doug_id = next(r["id"] for r in run(w.reports.list()) if r["reporter_user_id"] == "u-doug")

    assert _grant(w, SAM, "support").status_code == 200
    sam = w.browser(SAM)
    assert sam.get("/central/api/session").json()["seesReports"] is True
    got = sam.get("/central/api/reports").json()
    assert {r["title"] for r in got["reports"]} == {"Mark's problem", "Doug's idea"} and got["seesAll"]
    full = sam.get(f"/central/api/reports/{mark_id}").json()["report"]
    assert full["reporter"]["email"] == "mark.marketing@example.org" and full["failures"]
    assert full["context"]["recordId"] == "0123456789abcdef0" and full["hasScreenshot"]
    shot = sam.get(f"/central/api/reports/{mark_id}/screenshot")
    assert shot.status_code == 200 and shot.content == PNG and "no-store" in shot.headers["cache-control"]

    # A member sees their own, and another's answers 404 in the same words as none.
    mark = w.browser(MARK)
    assert mark.get("/central/api/session").json()["seesReports"] is False
    assert [r["title"] for r in mark.get("/central/api/reports").json()["reports"]] == ["Mark's problem"]
    assert mark.get(f"/central/api/reports/{mark_id}").status_code == 200
    for path in (f"/central/api/reports/{doug_id}", f"/central/api/reports/{doug_id}/screenshot",
                 "/central/api/reports/no-such-report"):
        r = mark.get(path)
        assert r.status_code == 404 and r.json()["detail"] == reports.NOT_FOUND, path


def test_an_administrator_without_a_reporting_role_sees_no_one_elses_report(monkeypatch):
    w = Reports(monkeypatch)
    w.file(MARK)
    w.deliver()
    assert _grant(w, DOUG, "administrator").status_code == 200
    doug = w.browser(DOUG)
    me = doug.get("/central/api/session").json()
    assert me["isAdministrator"] and not me["seesReports"]
    assert doug.get("/central/api/reports").json()["reports"] == []
    rid = run(w.reports.list())[0]["id"]
    assert doug.get(f"/central/api/reports/{rid}").status_code == 404
    # Granting himself the support team role shows them (stop 3, step 1).
    r = doug.post(f"/central/api/people/{w.chapter_id}/u-doug/grant", json={"role": "support"})
    assert r.status_code == 200
    assert len(doug.get("/central/api/reports").json()["reports"]) == 1
    sam = w.browser(SAM)
    assert sam.get("/central/api/reports").json()["reports"] == []
    r = doug.post(f"/central/api/people/{w.chapter_id}/u-sam/grant", json={"role": "committee"})
    assert r.status_code == 200
    assert len(sam.get("/central/api/reports").json()["reports"]) == 1


def test_no_one_signed_out_reads_a_report(monkeypatch):
    w = Reports(monkeypatch)
    w.file()
    w.deliver()
    rid = run(w.reports.list())[0]["id"]
    anon = TestClient(w.app, base_url=BASE)
    for path in ("/central/api/reports", f"/central/api/reports/{rid}", f"/central/api/reports/{rid}/screenshot"):
        assert anon.get(path).status_code == 401, path


# --- versions: a central system behind, a chapter ahead -------------------------------------


def test_a_chapter_whose_central_system_is_at_1_1_keeps_emailing(monkeypatch):
    w = Reports(monkeypatch)
    w.link.row["central_api_version"] = "1.1"
    assert not delivery.can_report(w.settings(), w.link.row)
    assert delivery.can_report(w.settings(), {**w.link.row, "central_api_version": "1.2"})
    assert delivery.can_report(w.settings(), {**w.link.row, "central_api_version": "1.5"})
    _chapter_env(monkeypatch)
    monkeypatch.setattr("reporting.router.current_user", lambda request, key=None: MARK)
    client = TestClient(w.app, base_url=BASE)
    assert client.get("/reporting/api/state").json()["reports"] is False
    r = client.post("/reporting/api/reports", json={"kind": "problem"})
    assert r.status_code == 409 and "by email" in r.json()["detail"]
    # Help keeps the email form for that case (build choice 44).
    js = (ROOT / "frontend" / "shared" / "header.js").read_text()
    assert "/reporting/api/state" in js and "reportForm(k[0], k[1], back)" in js


def test_a_chapter_ahead_of_the_central_system_is_served(monkeypatch):
    w = Reports(monkeypatch)
    saved = w.file()
    row = run(w.queue.get(saved["id"]))
    payload = json.loads(row["payload"])
    payload["aFieldFromTheFuture"] = {"x": 1}
    payload["context"]["somethingNew"] = "ignored"
    run(w.queue.update(saved["id"], payload=json.dumps(payload)))
    monkeypatch.setattr(delivery.service, "headers", lambda settings, token="": {
        contract.HEADER_API: "1.9", contract.HEADER_VERSION: "9.0.0", "Content-Type": "application/json",
        "Authorization": f"Bearer {token}"})
    assert w.deliver()["delivered"] == 1
    [stored] = run(w.reports.list())
    assert "somethingNew" not in stored["context"] and "aFieldFromTheFuture" not in stored
    assert run(w.chapters.get(w.chapter_id))["last_api_version"] == "1.9"


def test_every_promised_answer_field_is_sent(monkeypatch):
    w = Reports(monkeypatch)
    saved = w.file()
    row = run(w.queue.get(saved["id"]))
    answers = []
    real = delivery._send

    async def _spy(settings, url, token, r, transport):
        resp = await real(settings, url, token, r, transport)
        answers.append(resp.json())
        return resp

    monkeypatch.setattr(delivery, "_send", _spy)
    w.deliver()
    for field in contract.ENDPOINTS["report"]["answers"]:
        assert field in answers[0], field
    assert answers[0]["reportId"] == row["id"]


# --- the chapter's endpoints ----------------------------------------------------------------


def _chapter_env(monkeypatch):
    monkeypatch.setenv("CENTRAL_REPORTING", "true")
    monkeypatch.setenv("CENTRAL_SERVICES_URL", "https://central.example.org")
    monkeypatch.setenv("APP_ENCRYPTION_KEY", KEY)
    get_settings.cache_clear()


def test_the_form_endpoint_saves_then_sends_at_once(monkeypatch):
    w = Reports(monkeypatch)
    _chapter_env(monkeypatch)
    monkeypatch.setattr("reporting.router.current_user", lambda request, key=None: MARK)

    async def _now(report_id):
        await delivery.deliver_due(get_settings(), w.link, w.queue, transport=w.transport,
                                   report_id=report_id)

    monkeypatch.setattr("reporting.router._send_now", _now)
    client = TestClient(w.app, base_url=BASE, headers={"User-Agent": "Edge"})
    assert client.get("/reporting/api/state").json()["reports"] is True
    r = client.post("/reporting/api/reports", json={
        "kind": "idea", "title": "Export to a spreadsheet", "trying": "Share the list.",
        "urgency": "can_wait", "page": "/directory/", "app": "Workspace Directories",
        "version": "6.6.6", "screenshot": SHOT})
    assert r.status_code == 200 and r.json()["status"] == "saved", r.text
    row = run(w.queue.get(r.json()["id"]))
    assert row["status"] == "delivered"
    # #122: sent at once, the answer carries the central system's reference,
    # the one My reports lists, never the chapter's own.
    assert r.json()["sent"] is True and r.json()["reference"] == row["central_reference"]
    assert r.json()["reference"] != r.json()["id"][:8].upper()
    [stored] = run(w.reports.list())
    assert stored["kind"] == "idea" and stored["context"]["browser"] == "Edge"
    assert stored["context"]["version"] != "6.6.6"
    bad = client.post("/reporting/api/reports", json={"kind": "idea", "title": "", "urgency": "slows"})
    assert bad.status_code == 422 and "short title" in bad.json()["detail"]
    anon = TestClient(w.app, base_url=BASE)
    monkeypatch.setattr("reporting.router.current_user", lambda request, key=None: None)
    assert anon.post("/reporting/api/reports", json={}).status_code == 401
    assert anon.get("/reporting/api/state").status_code == 401


def test_a_slow_central_system_leaves_the_report_saved_and_waiting(monkeypatch):
    """#122: the Send waits only so long; the try goes on, and the member is
    told the report is saved, with no central reference yet."""
    import asyncio

    w = Reports(monkeypatch)
    _chapter_env(monkeypatch)
    monkeypatch.setattr("reporting.router.current_user", lambda request, key=None: MARK)
    monkeypatch.setattr("reporting.router.FIRST_SEND_WAIT_SECONDS", 0.05)

    async def _slow(report_id):
        await asyncio.sleep(1)

    monkeypatch.setattr("reporting.router._send_now", _slow)
    client = TestClient(w.app, base_url=BASE)
    r = client.post("/reporting/api/reports", json={
        "kind": "problem", "title": "Slow", "happened": "It hung.", "urgency": "can_wait"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["status"] == "saved" and j["sent"] is False and j["reference"] == j["id"][:8].upper()
    assert run(w.queue.get(j["id"]))["status"] == "waiting"


def test_the_form_shows_the_reference_on_the_button_and_never_sends_twice():
    """#122 (Doug, 12-19-26: "show the reference on the button")."""
    js = (ROOT / "frontend" / "shared" / "reportform.js").read_text()
    assert '"Sent, reference " + ref' in js and '"Saved, waiting to send"' in js
    assert "res.j.sent && res.j.reference" in js
    # The words stay until Close, which the form then names Close.
    assert 'closeBtn.textContent = "Close"' in js and "setTimeout(function () { d.close(); }" not in js
    assert "if (done) {" in js and "Follow it under My reports" in js


def test_the_readiness_card_counts_the_reports_waiting(monkeypatch):
    from setup import readiness

    w = Reports(monkeypatch)
    monkeypatch.setenv("CENTRAL_SERVICES", "false")
    get_settings.cache_clear()
    w.file()
    block = run(readiness.central_block(w.settings(), w.link.row))
    assert block["reportsOn"] is True and block["reportsWaiting"] == 1


def test_the_new_tables_survive_the_sandbox_reset():
    from core.sandbox_reset import KEEP_TABLES

    assert {"central_report", "central_report_screenshot", "reporting_report"} <= KEEP_TABLES


# --- the pages ------------------------------------------------------------------------------


def test_the_central_page_has_a_reports_tab_and_shows_the_role():
    html = (ROOT / "central" / "frontend" / "index.html").read_text()
    js = (ROOT / "central" / "frontend" / "app.js").read_text()
    assert 'id="tabReports"' in html and 'id="roleLine"' in html
    assert "Your central services " in js and "seesReports" in js
    # The role line must not be folded by the shared header, which folds "Signed in as".
    assert "Signed in as" not in js


def test_the_report_form_warns_offers_removal_and_never_disables_a_button():
    js = (ROOT / "frontend" / "shared" / "reportform.js").read_text()
    assert "Do not type a client's name" in js and "Remove screenshot" in js
    assert "recentFailures" in js and ".disabled" not in js and "alert(" not in js
    busy = (ROOT / "frontend" / "shared" / "busy.js").read_text()
    assert "window.CBMBusy.recentFailures = recentFailures;" in busy


# --- the fuller picture (Doug, 12-12-26: option C, "the more information the better") ------


def test_the_screen_the_values_the_requests_and_the_access_travel_with_the_report(monkeypatch):
    w = Reports(monkeypatch)
    state = {"tab": "Sessions", "dialog": "Edit session", "selected": "Riverside Bakery", "sort": "Date descending",
             "searches": ["river"], "textSize": "125%", "window": "1600 x 900", "scroll": "300 px down",
             "fields": [{"label": "Notes", "value": "Line one\nLine two"}] * 70, "unknown": "dropped"}
    requests = [{"method": "GET", "url": f"/api/{i}", "status": 200, "ms": 40, "body": "never"} for i in range(30)]
    user = {**MARK, "teams": ["Mentor Team"], "isAdmin": True}
    w.file(user, state=state, requests=requests)
    w.deliver()
    [stored] = run(w.reports.list())
    ctx = stored["context"]
    assert ctx["state"]["tab"] == "Sessions" and ctx["state"]["searches"] == ["river"]
    assert len(ctx["state"]["fields"]) == reports.MAX_FIELDS and ctx["state"]["fields"][0]["value"] == "Line one\nLine two"
    assert "unknown" not in ctx["state"]
    assert len(ctx["requests"]) == reports.MAX_REQUESTS and "body" not in ctx["requests"][0]
    assert ctx["access"] == {"teams": ["Mentor Team"], "isAdmin": True, "training": False}
    shown = reports.public_report(stored, {})
    assert shown["state"]["dialog"] == "Edit session" and shown["access"]["teams"] == ["Mentor Team"]


def test_the_access_comes_from_the_sign_in_never_from_the_page(monkeypatch):
    w = Reports(monkeypatch)
    w.file(MARK, access={"isAdmin": True, "teams": ["Everything"]})
    w.deliver()
    assert run(w.reports.list())[0]["context"]["access"] == {"teams": [], "isAdmin": False, "training": False}


def test_the_screenshot_is_drawn_by_the_vendored_library_without_the_form_or_passwords():
    js = (ROOT / "frontend" / "shared" / "reportform.js").read_text()
    picture = (ROOT / "frontend" / "shared" / "picture.js").read_text()
    assert "/shared/vendor/modern-screenshot/modern-screenshot.js" in picture and "domToJpeg" in picture
    assert "window.CBMPicture.capture()" in js and 'hasAttribute("data-cbm-noshot")' in picture
    assert 'setAttribute("data-cbm-noshot"' in js and "password|hidden|file" in js
    lib = ROOT / "frontend" / "shared" / "vendor" / "modern-screenshot"
    assert (lib / "modern-screenshot.js").exists() and "MIT" in (lib / "LICENSE.txt").read_text()
    assert "modern-screenshot" in (ROOT / "NOTICE").read_text()
    busy = (ROOT / "frontend" / "shared" / "busy.js").read_text()
    assert "window.CBMBusy.recentRequests = recentRequests;" in busy
