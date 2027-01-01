"""Reviews of shared email templates at two central systems (Doug's ruling
179.5; #179 and #169): the second connection asks production's who a review
waits for and nothing else, each system's reviews are told here under its own
word, and one not answering changes nothing of the other's.

Production is the real central system of ``Chapter``, over the real chapter
API; the test copy, the first connection, is answered here."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta

import httpx
import pytest

from comms import shared_templates, template_sync as sync
from comms.template_drafts import now
from core.config import Settings, get_settings
from portal import needs
from reporting import service
from reporting import store as stores
from reporting.store import FIRST, PRODUCTION
from tests.central_fakes import MemoryLinkStore
from tests.test_central_signin import _clear, run  # noqa: F401 — _clear is a fixture
from tests.test_central_templates import ANN, MARK
from tests.test_template_sync import Chapter

TEST_URL, PROD_URL = "https://test.example.org", "https://central.example.org"
SENT = "2027-01-01T10:00:00+00:00"
REVIEWS = "/central/api/v1/email-templates/reviews"


class Two(Chapter):
    def __init__(self, monkeypatch):
        super().__init__(monkeypatch)
        self.calls, self.down, self.real = [], set(), self.transport
        self.links = {FIRST: MemoryLinkStore(FIRST), PRODUCTION: MemoryLinkStore(PRODUCTION)}
        self.links[PRODUCTION].row = dict(self.link.row)
        self.links[FIRST].row = {**self.link.row, "central_url": TEST_URL}
        for c, s in self.links.items():
            stores.use(s, c)
        self.testing = [{"userId": "u-mark", "decided": [], "waiting": [
            {"draftId": "d-test", "name": "Practice", "version": 1, "sentAt": SENT, "sentBy": "Tess", "named": True}]}]
        self.transport = httpx.MockTransport(self.route)
        monkeypatch.setattr(sync, "own_client", lambda settings: self.crm)

        async def own(client, uid):
            return f"{uid}@chapter.org"
        monkeypatch.setattr("sessions.service.resolve_user_mailbox", own)

    def both(self, **kw):
        return self.settings(**{**self.here, "central_services": True, "central_modes": True,
                                "central_services_url": TEST_URL, "central_production_url": PROD_URL, **kw})

    async def route(self, request):
        host, path = f"https://{request.url.host}", request.url.path
        self.calls.append((host, path, json.loads(request.content or b"{}")))
        if host in self.down:
            raise httpx.ConnectError("refused", request=request)
        if host == PROD_URL:
            r = await self.real.handle_async_request(request)
            return httpx.Response(r.status_code, content=await r.aread(), headers={"Content-Type": "application/json"})
        answer = {"version": "v1", "templates": [], "retired": [], "people": self.testing, "count": 0}
        return httpx.Response(200, json={"apiVersion": "1.8", **answer})

    def pass_(self, settings=None, force=True, **kw):
        """The worker's pass over both connections; what each was asked."""
        self.calls.clear()
        run(service.run_all(settings or self.both(), None, force=force, transport=self.transport, **kw))
        return {h: [p for host, p, _ in self.calls if host == h and "handshake" not in p] for h in (TEST_URL, PROD_URL)}

    def rows(self, who="u-mark", settings=None):
        got = run(sync.reminders(settings or self.both(), {"userId": who}, chooses=False))
        return {i["name"]: (i["reason"], r["url"], r["target"], i["key"])
                for r, i in zip(got, needs.template_items(got, now()))}

    def waits(self, name="Spring", **more):
        d = self.draft(name=name)
        self.call(ANN, "POST", f"/drafts/{d['id']}/send", {"version": 1, **more})
        return d


@pytest.fixture
def two(monkeypatch):
    yield Two(monkeypatch)
    from central.templates import store as template_store
    template_store.use(None)
    shared_templates.use(None)
    for c in stores.CONNECTIONS:
        stores.use(None, c)


def test_production_is_asked_who_a_review_waits_for_and_nothing_else(two):
    two.shared()                                   # released at production: never fetched from there
    two.crm.add("mine", "Welcome", "Ours", "<p>Ours</p>")
    two.waits()
    asked = two.pass_()
    assert asked[PROD_URL] == [REVIEWS]
    assert [b for h, p, b in two.calls if h == PROD_URL and p == REVIEWS] == [{}]
    assert len(asked[TEST_URL]) > 1 and two.kept.data == {} and two.crm.writes == []


def test_each_systems_reviews_are_told_under_its_own_word_and_open_there(two):
    d = two.waits()
    two.pass_()
    rows = two.rows()
    reason, url, target, _ = rows["Spring"]
    assert reason.startswith("Production: Shared email template to review, sent by Ann Author")
    assert (url, target) == (f"/reporting/open?system=production&draft={d['id']}", "cbm-central-production")
    assert rows["Practice"][:3] == ("Testing: Shared email template to review, sent by Tess",
                                    "/reporting/open?draft=d-test", "cbm-central")


def test_a_decision_at_production_is_told_to_its_author(two):
    d = two.waits()
    two.act(MARK, {**d, "version": 1}, "return", comment="Shorter")
    two.pass_()
    assert two.rows("u-ann")["Spring"][0].startswith("Production: Shared email template returned")
    assert "Spring" not in two.rows()


def test_one_draft_id_in_both_systems_is_two_reminders(two):
    """The starting templates' drafts have the same ids everywhere."""
    d = two.waits()
    two.pass_()
    at = two.kept.states["production"]["reviews"][0]["waiting"][0]["sentAt"]
    two.testing[0]["waiting"][0].update(draftId=d["id"], sentAt=at)
    two.pass_()
    assert len({r[3] for r in two.rows().values()}) == 2


def test_the_named_are_emailed_once_for_each_system_and_the_email_says_which(two):
    d = two.waits(notify=[f"{two.chapter_id}/u-mark"])
    two.pass_()
    two.pass_()
    assert sorted(subject for _, subject, _ in two.sent) == [
        "Production: Please review the shared email template “Spring”",
        "Testing: Please review the shared email template “Practice”"]
    (body,) = [b for _, s, b in two.sent if s.startswith("Production")]
    assert f"https://apps.chapter.org/reporting/open?system=production&amp;draft={d['id']}" in body


@pytest.mark.parametrize("bad, other", [(PROD_URL, TEST_URL), (TEST_URL, PROD_URL)])
def test_one_system_not_answering_changes_nothing_for_the_other(two, bad, other):
    two.waits()
    two.pass_()
    before = two.rows()
    assert set(before) == {"Spring", "Practice"}
    two.down = {bad}
    two.waits("Summer")
    two.testing[0]["waiting"].append({**two.testing[0]["waiting"][0], "draftId": "d2", "name": "Newer"})
    assert REVIEWS in two.pass_()[other]
    after = two.rows()
    assert {k: after[k] for k in before} == before
    assert set(after) - set(before) == {"Newer" if other == TEST_URL else "Summer"}


def test_production_with_its_templates_off_has_no_reviews_and_an_older_one_is_not_asked(two, monkeypatch):
    two.waits()
    two.pass_()
    monkeypatch.delenv("CENTRAL_TEMPLATES")
    get_settings.cache_clear()
    two.pass_()
    assert set(two.rows()) == {"Practice"}
    settings = two.both()
    two.links[PRODUCTION].row["central_api_version"] = "1.4"
    two.calls.clear()
    run(sync.check_production_reviews(settings, two.links[PRODUCTION], transport=two.transport, force=True))
    assert two.calls == [] and set(two.rows()) == {"Practice"}


def test_production_is_asked_every_five_minutes_at_most(two):
    when = now()
    two.pass_(now=when)
    assert two.pass_(force=False, now=when + timedelta(seconds=60))[PROD_URL] == []
    assert two.pass_(force=False, now=when + timedelta(seconds=sync.CHECK_SECONDS))[PROD_URL] == [REVIEWS]


@pytest.mark.parametrize("off", ["templates_from_central", "central_modes", "central_services", "central_reporting"])
def test_with_any_switch_off_production_is_not_asked_nor_told_of(two, off):
    two.waits()
    two.pass_()
    settings = two.both(**{off: False})
    assert two.pass_(settings)[PROD_URL] == []
    rows = two.rows(settings=settings)
    assert "Spring" not in rows
    # With one system there is no word, as in every chapter.
    assert all(r[0].startswith("Shared email template") for r in rows.values())
    assert Settings.model_fields[off].default is False


def test_without_the_second_connection_enrolled_nothing_is_asked(two):
    two.links[PRODUCTION].row = None
    assert two.pass_()[PROD_URL] == []
    assert two.rows()["Practice"][0].startswith("Shared email template")


def test_the_way_in_carries_the_draft_to_production(two, monkeypatch):
    from reporting import router

    d = "7b0b7c1e-3f5c-4c0a-9f3e-0a5f6a0c9d11"
    monkeypatch.setattr(router, "get_settings", two.both)
    monkeypatch.setattr(router, "current_user", lambda request: None)
    r = asyncio.run(router.open_central(None, system="production", draft=d))
    assert r.headers["location"] == f"/?next=/reporting/open%3Fsystem%3Dproduction%26draft%3D{d}"

    async def same(settings, user):
        return user

    async def opened(settings, store, user):
        return f"{service._url(settings, store.connection)}/central/handoff?ticket=t"
    monkeypatch.setattr(router, "current_user", lambda request: MARK)
    monkeypatch.setattr(router, "refresh_membership", same)
    monkeypatch.setattr(router, "set_session", lambda request, user: None)
    monkeypatch.setattr(router.service, "open_central", opened)
    for system, host in ((PRODUCTION, PROD_URL), (FIRST, TEST_URL)):
        r = asyncio.run(router.open_central(None, system=system, draft=d))
        assert r.headers["location"] == f"{host}/central/handoff?ticket=t&draft={d}"
