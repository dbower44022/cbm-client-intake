"""The Referred Clients tab shows every client a partner referred (Doug's
ruling 150.2, 12-29-26): the person's own read of the partner is the gate, the
list is then read under the organisation-wide key, only the tab's own columns
leave the server, and a client the person may not open says so when pressed."""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.request

import pytest
from fastapi.testclient import TestClient

from core import long_lists
from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from core.session_kinds import AMBASSADOR_SESSION_TYPE, where_mentoring
from forms import info_request
from sessions import service
from sessions.config import MENTOR, PARTNER, SPONSOR
from tests.browser_pages import close, local_only, two_ports
from tests.test_cleveland_reports_browser import ROOT, _browser_installed, browser  # noqa: F401

URL = "/partnersessions/api/records/P1/referredclients"
MANAGER = {"userId": "u1", "userName": "pam", "name": "Pam Partner", "isAdmin": False,
           "teams": ["Partner Management Team", "Mentor Team"], "token": "tok"}
#: What a row may carry. A field added here is shown to people who may not
#: read the client: change it only on a ruling.
ALLOWED = {"id", "name", "status", "startDate", "lastContact", "mentorName", "mentorId",
           "contactName", "contactId", "totalSessions", "canOpen"}


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _engagement(n: int) -> dict:
    return {"id": f"E{n}", "name": f"Client {n}", "engagementStatus": "Active",
            "engagementStartDate": "2026-01-05", "lastContactDate": "2026-07-01 09:00:00",
            "mentorProfileName": "Joe Mentor", "mentorProfileId": "M9",
            "primaryEngagementContactName": "Ann Client", "primaryEngagementContactId": "C1",
            "createdAt": f"2026-01-01 10:{n // 60:02d}:{n % 60:02d}",
            # What the CRM might also send and the page must never get.
            "engagementNotes": "private", "description": "private", "totalSessions": 99}


class Crm:
    """A CRM holding one partner's engagements on its two links, as one
    sign-in sees them. ``reads`` is the partner; ``engagements`` None is a
    role with no access to client records."""

    def __init__(self, single=(), many=(), *, sessions=(), reads=True, engagements=(), fail=None):
        self.links = {"engagements": list(single), "referredEngagements": list(many)}
        self.sessions, self.reads, self.engagements = list(sessions), reads, engagements
        self.fail = fail or {}
        self.calls: list[tuple] = []

    async def get(self, entity, record_id, select=None):
        self.calls.append(("get", entity, record_id))
        if self.reads is None:
            return None
        if not self.reads:
            raise EspoError(f"get {entity}/{record_id} failed: HTTP 403 forbidden")
        return {"id": record_id}

    async def list_related(self, entity, record_id, link, *, select=None, max_size=200, offset=0):
        self.calls.append(("related", link, offset))
        assert max_size <= 200, "a larger page is a 403"
        if link in self.fail:
            raise EspoError(self.fail[link])
        return {"list": self.links[link][offset:offset + max_size]}

    async def list(self, entity, *, where, select=None, max_size=50, offset=0, **kw):
        self.calls.append(("list", entity, offset))
        assert max_size <= 200
        if entity in self.fail:
            raise EspoError(self.fail[entity])
        ids = set(where[0]["value"])
        if entity == "CSession":
            assert {"type": "equals", "attribute": "status", "value": "Completed"} in where
            assert where_mentoring() in where, "an ambassador contact is never counted"
            rows = [s for s in self.sessions if s["engagementId"] in ids and s["status"] == "Completed"
                    and s.get("sessionType") != AMBASSADOR_SESSION_TYPE]
        else:
            assert entity == "CEngagement" and select == "id"
            if self.engagements is None:
                raise EspoError("list CEngagement failed: HTTP 403 forbidden")
            rows = [{"id": i} for i in self.engagements if i in ids]
        return {"list": rows[offset:offset + max_size]}


def _app(monkeypatch, own, system, user=MANAGER):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    get_settings.cache_clear()
    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: user)
    monkeypatch.setattr("sessions.router.client_for", lambda settings, u: own)
    monkeypatch.setattr("sessions.router._system_client", lambda settings: system)
    return create_app([info_request.SPEC])


def _rows(monkeypatch, own, system, user=MANAGER) -> dict:
    with TestClient(_app(monkeypatch, own, system, user)) as c:
        r = c.get(URL)
    assert r.status_code == 200, r.text
    return {row["id"]: row for row in r.json()["records"]}


def test_every_referred_client_shows_from_both_links_whatever_the_person_may_read(monkeypatch):
    own = Crm(engagements=["E4"])
    system = Crm([_engagement(1), _engagement(2), _engagement(3)], [_engagement(3), _engagement(4)])
    with TestClient(_app(monkeypatch, own, system)) as c:
        body = c.get(URL).json()
    assert [r["id"] for r in body["records"]] == ["E4", "E3", "E2", "E1"], "each once, newest first"
    assert [r["canOpen"] for r in body["records"]] == [True, False, False, False]
    assert not [c for c in own.calls if c[0] == "related"], "the list itself is the application's read"


def test_only_the_tabs_own_columns_leave_the_server(monkeypatch):
    row = _rows(monkeypatch, Crm(), Crm([_engagement(1)]))["E1"]
    assert set(row) == ALLOWED
    assert "private" not in str(row)


@pytest.mark.parametrize("reads, status", [(False, 403), (None, 404)])
def test_a_partner_the_person_may_not_read_is_refused_every_time_and_nothing_is_read(monkeypatch, reads, status):
    own, system = Crm(reads=True), Crm([_engagement(1)])
    with TestClient(_app(monkeypatch, own, system)) as c:
        assert c.get(URL).status_code == 200
        own.reads, system.calls = reads, []
        r = c.get(URL)
        assert r.status_code == status and "Client 1" not in r.text
    assert system.calls == [], "the application's own access is not used before the gate passes"


def test_a_person_outside_the_team_is_refused(monkeypatch):
    system = Crm([_engagement(1)])
    with TestClient(_app(monkeypatch, Crm(), system, {**MANAGER, "teams": ["Mentor Team"]})) as c:
        assert c.get(URL).status_code == 403
    assert system.calls == []


def test_a_role_with_no_access_to_client_records_sees_the_list_and_opens_none(monkeypatch):
    rows = _rows(monkeypatch, Crm(engagements=None), Crm([_engagement(1), _engagement(2)]))
    assert [r["canOpen"] for r in rows.values()] == [False, False]


def test_a_person_who_may_not_use_client_management_opens_none(monkeypatch):
    own = Crm(engagements=["E1"])
    rows = _rows(monkeypatch, own, Crm([_engagement(1)]), {**MANAGER, "teams": ["Partner Management Team"]})
    assert rows["E1"]["canOpen"] is False
    assert not [c for c in own.calls if c[0] == "list"]


def test_an_unanswered_question_is_not_a_refusal(monkeypatch):
    own = Crm(fail={"CEngagement": "list CEngagement failed: HTTP 502"})
    assert _rows(monkeypatch, own, Crm([_engagement(1)]))["E1"]["canOpen"] is None


def test_the_count_is_sessions_held_without_ambassador_contacts(monkeypatch):
    held = [{"id": f"s{i}", "engagementId": "E1", "status": "Completed"} for i in range(3)]
    other = [{"id": "a", "engagementId": "E1", "status": "Completed", "sessionType": AMBASSADOR_SESSION_TYPE},
             {"id": "b", "engagementId": "E1", "status": "Scheduled"}]
    rows = _rows(monkeypatch, Crm(), Crm([_engagement(1), _engagement(2)], sessions=held + other))
    assert (rows["E1"]["totalSessions"], rows["E2"]["totalSessions"]) == (3, 0)


def test_sessions_that_cannot_be_counted_are_never_a_zero(monkeypatch):
    system = Crm([_engagement(1)], fail={"CSession": "list CSession failed: HTTP 403 forbidden"})
    assert _rows(monkeypatch, Crm(), system)["E1"]["totalSessions"] is None


def test_more_than_one_page_of_clients_is_read_whole(monkeypatch):
    system = Crm([_engagement(n) for n in range(450)])
    assert len(_rows(monkeypatch, Crm(), system)) == 450
    assert [c[2] for c in system.calls if c[:2] == ("related", "engagements")] == [0, 200, 400]
    assert len([c for c in system.calls if c[1] == "CSession"]) >= 450 / long_lists.MOST_VALUES


def test_a_crm_without_the_second_link_shows_the_first_and_any_other_failure_is_said(monkeypatch):
    gone = Crm([_engagement(1)], fail={"referredEngagements": "list_related failed: HTTP 404 Not Found"})
    assert list(_rows(monkeypatch, Crm(), gone)) == ["E1"]
    broken = Crm([_engagement(1)], fail={"referredEngagements": "list_related failed: HTTP 500"})
    with TestClient(_app(monkeypatch, Crm(), broken)) as c:
        assert c.get(URL).status_code == 502, "a list cut short would pass for the whole one"


@pytest.mark.asyncio
async def test_the_tab_is_the_partners_alone():
    """No funder is named on an engagement as its referrer, so Funder
    Management has no such tab to keep the same as Partner Management's."""
    assert PARTNER.referred_clients_link and not SPONSOR.referred_clients_link and not MENTOR.referred_clients_link
    system = Crm([_engagement(1)])
    for cfg in (SPONSOR, MENTOR):
        assert await service.list_referred_clients(cfg, Crm(), "X1", system=system) == {"records": []}
    assert system.calls == []


# --- the page --------------------------------------------------------------

@pytest.fixture(scope="module")
def base():
    port = two_ports()
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/grid_sessions_preview.py"), "--port", str(port)],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://localhost:{port}"
    try:
        for _ in range(240):
            try:
                urllib.request.urlopen(url + "/healthz", timeout=2).read()
                break
            except OSError:
                assert proc.poll() is None, "the local copy stopped"
                time.sleep(0.25)
        else:
            raise AssertionError("the local copy did not start")
        yield url
    finally:
        proc.terminate()
        proc.wait(10)


@pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
@pytest.mark.parametrize("width", [1600, 600])
def test_a_client_that_will_not_open_says_so_and_the_others_are_links(browser, base, width):  # noqa: F811
    page = browser.new_page(viewport={"width": width, "height": 900})
    local_only(page, base)
    try:
        page.goto(f"{base}/partnersessions/record/E1?tab=referredClients")
        page.wait_for_selector("#rclBody tr")
        assert page.locator("#rclBody tr").count() == 14
        assert page.locator("#rclBody td:first-child a").count() == 5
        page.locator("#rclBody td:first-child button").first.click()
        box = page.locator("dialog.cbm-dlg[open]")
        box.wait_for()
        words = box.inner_text()
        assert "You cannot open this client" in words and "You do not have access to this client's record." in words
        assert "CEngagement" not in words and "role" not in words
        assert len(page.context.pages) == 1, "nothing opened"
    finally:
        close(page)
