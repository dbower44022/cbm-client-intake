"""``[[orgName]]`` and ``[[orgAbbr]]`` are filled in every email that can carry
a template (prds/179-review-email-templates-plan.md, task 5): one test for each
way an email takes its template, and one that finds a new way."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from comms import templates
from core.config import get_settings

ROOT = Path(__file__).resolve().parent.parent
USER = {"userId": "u1", "userName": "ann", "name": "Ann", "token": "t", "isAdmin": True, "teams": []}


class Crm:
    """A CRM that hands every template back as EspoCRM 10 does: its own
    placeholders filled, ``{{…}}`` erased, ``[[…]]`` as written."""

    subject = "From [[orgName]] ([[orgAbbr]])"
    body = "<p>Hello {Person.firstName}, [[orgName]] &amp; [[ orgAbbr ]].{{orgName}}</p>"

    async def email_template_prepare(self, template_id, **kw):
        body = re.sub(r"\{\{.*?\}\}", "", self.body).replace("{Person.firstName}", "Dana")
        return {"subject": self.subject, "body": body, "isHtml": True, "attachmentsIds": [], "attachmentsNames": {}}

    async def get(self, entity, rid, select=None):
        return {"id": rid, "name": "X", "subject": self.subject, "body": self.body, "emailAddress": "dana@example.com"}

    async def list(self, entity, **kw):
        return {"total": 1, "list": [{"id": "t1", "name": "Any"}]}

    async def list_related(self, *a, **kw):
        return {"total": 0, "list": []}

    async def metadata(self, key):
        return {}


@pytest.fixture(autouse=True)
def chapter(monkeypatch):
    for k, v in {"ORGANIZATION_NAME": "Lakeside & Sons Mentors", "ORGANIZATION_ABBREVIATION": "LSM", "GMAIL_SYNC": "true",
                 "GOOGLE_SERVICE_ACCOUNT_JSON": "{}", "SESSION_SECRET": "x", "OPS_MAILBOX": "info@chapter.org",
                 "EMAIL_TEMPLATE_EDITOR": "true", "CAMPAIGNS_ENABLED": "true"}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _filled(got):
    assert got["subject"] == "From Lakeside & Sons Mentors (LSM)", got["subject"]
    assert got["bodyHtml"] == "<p>Hello Dana, Lakeside &amp; Sons Mentors &amp; LSM.</p>", got["bodyHtml"]


async def test_the_one_way_a_template_becomes_an_email_fills_them():
    _filled(await templates.parse_template(Crm(), "t1"))


def test_every_email_takes_its_template_that_one_way():
    """A module that asked the CRM to fill a template by itself, or sent a
    template's text as it is stored, would send [[orgName]] to a client."""
    asks = {str(p.relative_to(ROOT)) for p in ROOT.rglob("*.py") if ".venv" not in p.parts
            and p.relative_to(ROOT).parts[0] not in ("tests", "scripts") and "email_template_prepare(" in p.read_text()}
    assert asks == {"comms/templates.py", "core/espo.py", "core/resumable.py"}
    takes = {str(p.relative_to(ROOT)) for p in ROOT.rglob("*.py") if ".venv" not in p.parts
             and p.relative_to(ROOT).parts[0] not in ("tests", "scripts") and re.search(r"\bparse_template\(", p.read_text())}
    assert takes == set(PATHS) | {"comms/templates.py"}, "a new way to send a template needs its own test below"


PATHS = {
    "comms/quicksend.py": "the email windows of Client, Mentor and Submission administration, the assignment notice among them",
    "sessions/router.py": "the email window of a client, partner or funder record",
    "directory/comms_router.py": "the email window of a contact",
    "campaigns/outreach_router.py": "a personal email to a lead",
    "events/confirm.py": "registration emails",
    "events/notify.py": "an event's follow-ups and reminder",
    "resources/client_link.py": "a client's resources link",
    "comms/template_editor.py": "the editor's preview",
}


@pytest.fixture
def staff(monkeypatch):
    """The applications, with a member signed in and the CRM above."""
    from core.app import create_app
    from core.espo import EspoClient
    from forms import info_request

    async def none(*a, **k):
        return None
    monkeypatch.setattr("comms.templates.related_manager_profile", none)
    for name in ("sessions.router", "directory.router", "assignments.auth", "campaigns.router", "comms.template_editor_router"):
        monkeypatch.setattr(f"{name}.current_user", lambda request, key=None: dict(USER))
    monkeypatch.setattr("comms.service.get_store", lambda settings: object())
    monkeypatch.setattr(EspoClient, "for_user_token", classmethod(lambda cls, *a, **k: Crm()))
    return TestClient(create_app([info_request.SPEC]))


@pytest.mark.parametrize("path", [
    "/assignments/api/emailtemplates/t1/parse",                 # Client Administration, the assignment notice among them
    "/mentoradmin/api/emailtemplates/t1/parse",
    "/ops/api/emailtemplates/t1/parse",
    "/mentorsessions/api/records/E1/emailtemplates/t1/parse",
    "/partnersessions/api/records/E1/emailtemplates/t1/parse",
    "/sponsorsessions/api/records/E1/emailtemplates/t1/parse",
    "/directory/contacts/api/records/c1/emailtemplates/t1/parse",
])
def test_every_email_window(staff, path):
    r = staff.post(path, json={"emailAddress": "dana@example.com"})
    assert r.status_code == 200, r.text
    _filled(r.json())


async def test_a_personal_email_to_a_lead(monkeypatch):
    from campaigns import outreach_router as module

    async def lead(*a, **k):
        return {"id": "p1", "email": "dana@example.com"}

    async def none(*a, **k):
        return None
    monkeypatch.setattr(module, "_actor", lambda request: (USER, Crm()))
    monkeypatch.setattr(module, "_require_outreach", lambda settings: None)
    monkeypatch.setattr(module, "_lead_or_404", lead)
    monkeypatch.setattr("comms.templates.related_manager_profile", none)
    _filled(await module.outreach_template_parse("p1", "t1", module.TemplateParseIn(), None))


def test_the_editors_preview(staff):
    r = staff.post("/email-templates/api/templates/t1/preview", json={"contactId": "c1"})
    assert r.status_code == 200, r.text
    _filled(r.json())


@pytest.mark.parametrize("kind", ["confirmation", "follow-up"])
async def test_the_event_emails(monkeypatch, kind):
    from events import confirm, notify

    sent = []

    class Gmail:
        async def aclose(self):
            pass

    async def mailbox(*a):
        return Gmail()

    async def send(**kw):
        sent.append({"subject": kw["subject"], "bodyHtml": kw["body_html"]})

    async def recorded(*a, **k):
        return True
    monkeypatch.setattr("comms.service.gmail_for_shared_mailbox", mailbox)
    monkeypatch.setattr("comms.service.send_quick_message", send)
    monkeypatch.setattr(notify, "record_sent", recorded)
    monkeypatch.setattr(notify, "notify_active", lambda settings: True)
    event = {"id": "e1", "name": "Pricing", "dateStart": "2027-02-01 15:00:00", "status": "Planned"}
    person = {"id": "r1", "email": "dana@example.com", "firstName": "Dana", "lastName": "Lee"}
    if kind == "confirmation":
        rendered = await confirm._render(Crm(), "t1", event, person["email"])
        tokens = confirm.app_tokens(get_settings(), event, person, kind=confirm.KIND_WAITLISTED)
        sent.append({"subject": confirm.apply_app_tokens(rendered["subject"], tokens, as_html=False),
                     "bodyHtml": confirm.apply_app_tokens(rendered["bodyHtml"], tokens, as_html=True)})
    else:
        f = notify.FOLLOW_UPS[0]
        monkeypatch.setattr(notify, "plan_sends", lambda *a: ([person], []))
        monkeypatch.setattr(notify, "attendance_warning", lambda *a: "")

        async def listed(client, name=""):
            return {"templates": [{"id": "t1", "name": f.template}]}
        monkeypatch.setattr("comms.templates.list_templates", listed)
        got = await notify.send_follow_up(get_settings(), Crm(), event, f, registrations=[person])
        assert got["errors"] == [] and got["sent"] == 1
    _filled(sent[0])


async def test_a_clients_resources_link(monkeypatch):
    from resources import client_link

    class Link(Crm):
        body = Crm.body + "<p>[[resourcesLink]]</p>"

    async def sign(*a):
        return "<p>--</p>"
    monkeypatch.setattr("comms.service.user_signature", sign)

    async def found(client, settings):
        return client, "t1"
    monkeypatch.setattr(client_link, "_template", found)
    got = await client_link._words(get_settings(), Link(), USER, "E1", {"email": "dana@example.com", "firstName": "Dana"})
    assert got["subject"] == "From Lakeside & Sons Mentors (LSM)"
    assert got["bodyHtml"].startswith("<p>Hello Dana, Lakeside &amp; Sons Mentors &amp; LSM.</p>")
