"""The self-service cancel link in every event email (found broken 12-06-26).

The emails carry a plain link, so a click is a GET, and the route only
accepted POST: every click answered 405. The fix (Doug, 12-06-26, option A):
the link opens a page that ASKS, and only its button cancels — mail scanners
open each link in a message before its reader does, so a GET must change
nothing.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from events import config as cfg
from events.tokens import make_cancel_token
from forms import info_request

SECRET = "test-secret-for-cancel-links"


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


EVENT = {
    "id": "ev1", "name": "QuickBooks for Beginners", "slug": "quickbooks-for-beginners",
    "dateStart": "2026-12-08 17:00:00", "dateEnd": "2026-12-08 18:00:00",
    "format": "Virtual", "status": "Planned", "publishToWebsite": True,
}


class FakeEspo:
    def __init__(self, status=cfg.REG_REGISTERED, missing=False, fail=False):
        self.reg = {"id": "reg1", "eventId": "ev1", "attendanceStatus": status,
                    "email": "a@example.com"}
        self.missing = missing
        self.fail = fail
        self.updates: list[tuple[str, str, dict]] = []

    async def get(self, entity, record_id, **_):
        if self.fail:
            raise EspoError("CRM is down")
        if entity == cfg.REGISTRATION:
            if self.missing:
                raise EspoError("get CEventRegistration failed: HTTP 404 [Not Found]")
            return dict(self.reg)
        if entity == cfg.EVENT:
            return dict(EVENT)
        return {}

    async def update(self, entity, record_id, data):
        self.updates.append((entity, record_id, data))
        if entity == cfg.REGISTRATION:
            self.reg.update(data)
        return {}

    async def list(self, entity, **_):
        return {"total": 0, "list": []}


def build(monkeypatch, **fake_kwargs):
    monkeypatch.setenv("EVENTS_ENABLED", "true")
    monkeypatch.setenv("EVENTS_PUBLIC_API", "true")
    monkeypatch.setenv("ESPO_DRY_RUN", "false")
    monkeypatch.setenv("ESPO_BASE_URL", "https://crm.example.test")
    monkeypatch.setenv("ESPO_API_KEY", "k")
    monkeypatch.setenv("SESSION_SECRET", SECRET)
    monkeypatch.setenv("ORGANIZATION_NAME", "Akron Business Mentors")
    get_settings.cache_clear()
    app = create_app([info_request.SPEC])
    fake = FakeEspo(**fake_kwargs)
    app.state.events_client_factory = lambda: fake
    return TestClient(app), fake


def url(registration_id: str = "reg1") -> str:
    return f"/api/events/registrations/{make_cancel_token(registration_id, SECRET)}/cancel"


FORM = {"content-type": "application/x-www-form-urlencoded"}


def test_the_link_opens_a_page_and_changes_nothing(monkeypatch):
    client, fake = build(monkeypatch)
    resp = client.get(url())
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/html")
    assert "Cancel your registration?" in resp.text
    assert "QuickBooks for Beginners" in resp.text
    assert "Yes, cancel it" in resp.text
    assert '<form method="post" action="">' in resp.text
    assert fake.updates == [], "opening the link must not cancel"
    assert resp.headers["cache-control"] == "no-store"


def test_the_page_carries_the_organisation_not_a_token(monkeypatch):
    client, _ = build(monkeypatch)
    resp = client.get(url())
    assert "Akron Business Mentors" in resp.text
    assert "{{" not in resp.text


def test_the_button_cancels_and_answers_with_a_page(monkeypatch):
    client, fake = build(monkeypatch)
    resp = client.post(url(), headers=FORM, content=b"")
    assert resp.status_code == 200
    assert "Your registration is cancelled" in resp.text
    assert fake.reg["attendanceStatus"] == cfg.REG_CANCELLED


def test_a_second_click_says_already_cancelled(monkeypatch):
    client, fake = build(monkeypatch, status=cfg.REG_CANCELLED)
    page = client.get(url())
    assert "already cancelled" in page.text
    assert "Yes, cancel it" not in page.text
    again = client.post(url(), headers=FORM, content=b"")
    assert "already cancelled" in again.text
    assert fake.updates == []


def test_a_waiting_list_place_is_worded_as_one(monkeypatch):
    client, _ = build(monkeypatch, status=cfg.REG_WAITLISTED)
    resp = client.get(url())
    assert "Leave the waiting list?" in resp.text
    assert "Yes, leave the waiting list" in resp.text


def test_a_past_event_offers_no_button(monkeypatch):
    client, fake = build(monkeypatch, status=cfg.REG_ATTENDED)
    resp = client.get(url())
    assert "already taken place" in resp.text
    assert "<form" not in resp.text


@pytest.mark.parametrize("token", ["nonsense", "reg1.badsignature"])
def test_a_bad_link_is_one_plain_answer(monkeypatch, token):
    client, _ = build(monkeypatch)
    resp = client.get(f"/api/events/registrations/{token}/cancel")
    assert resp.status_code == 404
    assert "This link is not valid" in resp.text
    assert "<form" not in resp.text


def test_a_deleted_registration_reads_as_a_bad_link(monkeypatch):
    client, _ = build(monkeypatch, missing=True)
    resp = client.get(url())
    assert resp.status_code == 404
    assert "This link is not valid" in resp.text


def test_a_crm_outage_says_nothing_changed(monkeypatch):
    client, _ = build(monkeypatch, fail=True)
    resp = client.get(url())
    assert resp.status_code == 503
    assert "Nothing has changed" in resp.text


def test_the_json_contract_is_unchanged(monkeypatch):
    """Any caller that posts without a form keeps the JSON answer."""
    client, fake = build(monkeypatch)
    resp = client.post(url())
    assert resp.status_code == 200
    assert resp.json()["ok"] is True
    bad = client.post("/api/events/registrations/nonsense/cancel")
    assert bad.status_code == 404
    assert bad.json()["detail"]
