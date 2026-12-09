"""Cancelling an event from Event Administration (prds/events/
event-cancellation-plan.md, rulings C1 and C2; OPEN-ITEMS #110 (6))."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from events import cancel
from events import config as cfg
from events import confirm, notify
from events.email_templates import NAMES
from tests.test_events_admin import MARKETING, build
from tests.test_events_registration import FakeCrm
from tests.test_events_service import make_event

BEFORE = datetime(2026, 7, 1, tzinfo=timezone.utc)   # before make_event's start
AFTER = datetime(2026, 8, 1, tzinfo=timezone.utc)


class Settings:
    event_cancel = True
    events_enabled = True
    gmail_sync = True
    ops_mailbox = "info@example.org"
    espo_dry_run = False
    organization_name = "Test Chapter"
    organization_abbreviation = "TC"
    app_base_url = "https://apps.example.org"
    events_public_base_url = ""
    sender_display_name = "Test Chapter"


class Zoom:
    def __init__(self):
        self.deleted = []

    async def delete_webinar(self, webinar_id, notify_registrants=True):
        self.deleted.append((webinar_id, notify_registrants))

    async def delete_meeting(self, meeting_id, notify_registrants=True):
        self.deleted.append((meeting_id, notify_registrants))


class Crm(FakeCrm):
    def __init__(self, *, ledger=True, **kw):
        super().__init__(**kw)
        self.ledger = ledger

    async def metadata_enum_options(self, entity, field):
        base = ["Reminder", "Seat Offered"]
        return base + ([cancel.KIND] if self.ledger else [])


def _regs():
    return [
        {"id": "r1", "eventId": "ev1", "email": "a@example.org", "firstName": "Ann",
         "attendanceStatus": cfg.REG_REGISTERED},
        {"id": "r2", "eventId": "ev1", "email": "b@example.org", "firstName": "Bo",
         "attendanceStatus": cfg.REG_WAITLISTED},
        {"id": "r3", "eventId": "ev1", "email": "c@example.org", "firstName": "Cy",
         "attendanceStatus": cfg.REG_CANCELLED},
        {"id": "r4", "eventId": "ev1", "email": "", "firstName": "Di",
         "attendanceStatus": cfg.REG_REGISTERED},
    ]


@pytest.fixture
def sent(monkeypatch):
    out = []

    async def find(client, name):
        return {"id": "tpl1", "name": name}

    async def render(client, template_id, event, email):
        return {"subject": "Cancelled: [[eventName]]",
                "bodyHtml": "<p>[[firstName]]: [[cancelReason]]</p>"}

    async def send(settings, *, to, subject, body_html, attachments):
        out.append((to, subject, body_html))

    monkeypatch.setattr(confirm, "_find_template", find)
    monkeypatch.setattr(confirm, "_render", render)
    monkeypatch.setattr(confirm, "_send", send)
    return out


async def test_cancel_sets_status_deletes_zoom_quietly_and_tells_each_registrant(sent):
    crm, zoom = Crm(registrations=_regs()), Zoom()
    out = await cancel.cancel_event(Settings(), crm, "ev1", reason="The speaker is ill.",
                                    now=BEFORE, zoom=zoom)
    assert crm.events[0]["status"] == cfg.STATUS_CANCELLED
    # C1: Zoom's own email is off; ours is the only one.
    assert zoom.deleted == [("89002896927", False)]
    assert [s[0] for s in sent] == ["a@example.org", "b@example.org"]
    assert sent[0][1] == "Cancelled: Grant Writing Basics"
    assert "The speaker is ill." in sent[0][2]
    assert out["emails"]["sent"] == 2 and out["emails"]["skipped"] == 1   # no address
    assert out["counts"] == {"registered": 2, "waitlisted": 1}
    # Each send is on the ledger, so a retry never sends twice.
    assert cancel.KIND in crm.registrations[0]["followUpsSent"]
    assert cancel.KIND in crm.registrations[1]["followUpsSent"]


async def test_a_retry_never_sends_twice(sent):
    regs = _regs()
    regs[0]["followUpsSent"] = [cancel.KIND]
    out = [await cancel.send_one(Settings(), Crm(registrations=regs), make_event(), r,
                                 {"id": "tpl1"}, "") for r in regs[:1]]
    assert out[0]["skipped"] == "already sent" and not sent


async def test_without_the_ledger_option_the_email_still_goes_and_says_so(sent):
    crm = Crm(registrations=_regs(), ledger=False)
    out = await cancel.cancel_event(Settings(), crm, "ev1", now=BEFORE, zoom=Zoom())
    assert out["emails"]["sent"] == 2
    assert any("not recorded" in w for w in out["warnings"])


async def test_refusals_write_nothing():
    crm = Crm(registrations=_regs())
    with pytest.raises(cancel.CancelRefused, match="already started"):
        await cancel.cancel_event(Settings(), crm, "ev1", now=AFTER)
    crm.events[0]["status"] = cfg.STATUS_CANCELLED
    with pytest.raises(cancel.CancelRefused, match="already cancelled"):
        await cancel.cancel_event(Settings(), crm, "ev1", now=BEFORE)
    with pytest.raises(cancel.CancelRefused, match="not found"):
        await cancel.cancel_event(Settings(), crm, "nope", now=BEFORE)
    assert crm.updated == []


async def test_no_email_stack_still_cancels_and_warns(sent):
    s = Settings()
    s.gmail_sync = False
    crm = Crm(registrations=_regs())
    out = await cancel.cancel_event(s, crm, "ev1", now=BEFORE, zoom=Zoom())
    assert crm.events[0]["status"] == cfg.STATUS_CANCELLED and not sent
    assert any("nobody was told" in w for w in out["warnings"])


def test_the_template_is_seeded_protected_and_its_placeholder_known():
    assert cancel.TEMPLATE in NAMES
    assert "cancelReason" in confirm.TOKEN_NAMES
    from comms.template_editor import named_templates
    assert cancel.TEMPLATE in named_templates()


def test_the_reminder_sweep_skips_a_cancelled_event():
    # Decision 4's premise: notify filters cancelled events out of the sweep.
    import inspect
    src = inspect.getsource(notify)
    assert "STATUS_CANCELLED" in src


def test_switch_off_hides_the_action(monkeypatch):
    client = build(monkeypatch, user=MARKETING, crm=Crm())
    assert client.get("/events/api/session").json()["cancelEnabled"] is False
    assert client.get("/events/api/events/ev1/cancel").status_code == 404
    assert client.post("/events/api/events/ev1/cancel", json={}).status_code == 404


def test_switch_on_preview_and_refusal(monkeypatch):
    monkeypatch.setenv("EVENT_CANCEL", "true")
    crm = Crm(events=[make_event(dateStart="2020-01-01 10:00:00")], registrations=_regs())
    client = build(monkeypatch, user=MARKETING, crm=crm)
    body = client.get("/events/api/events/ev1/cancel").json()
    assert "already started" in body["refusal"]
    assert body["counts"] == {"registered": 2, "waitlisted": 1}
    resp = client.post("/events/api/events/ev1/cancel", json={"reason": "x"})
    assert resp.status_code == 409 and "Held or Not Held" in resp.json()["detail"]
