"""Chapter News, phase 5 (prds/home-page-plan.md § 6; CHAPTER_NEWS).

The one visibility rule (audience, every status, the publish and expiry
times, a member who joins later), the order, dismiss and acknowledge (a second
click finds the existing receipt), the section that cannot be hidden,
withdraw, the publisher gate, the switches off, the CRM feature detection and
the image gate."""

from __future__ import annotations

import asyncio
import itertools
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from forms import info_request, volunteer
from news import rules, service
from tests import pictures

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)


def st(days=0.0):
    return rules.stamp(NOW + timedelta(days=days))


def item(i="N1", **kw):
    base = {"id": i, "name": f"Item {i}", "status": rules.PUBLISHED, "publishAt": st(-1),
            "expiresAt": None, "importance": rules.NORMAL, "audienceTeams": [], "body": ""}
    base.update(kw)
    return base


MENTOR = {"userId": "U1", "userName": "joe", "name": "Joe Mentor", "teams": ["Mentor Team"],
          "isAdmin": False}
STAFF = {"userId": "U2", "userName": "kitty", "name": "Kitty Cat",
         "teams": ["Client Administration Team"], "isAdmin": False}
ADMIN = {"userId": "U9", "userName": "doug", "name": "Doug", "teams": [], "isAdmin": True}


# --- the rule -------------------------------------------------------------------

def test_an_empty_audience_is_every_member():
    assert rules.may_see(item(), MENTOR, NOW) and rules.may_see(item(), STAFF, NOW)


def test_a_team_audience_reaches_only_its_teams_administrators_included():
    it = item(audienceTeams=["Mentor Team"])
    assert rules.may_see(it, MENTOR, NOW)
    assert not rules.may_see(it, STAFF, NOW)
    # Being an administrator does not widen an audience (§ 6.1).
    assert not rules.may_see(it, ADMIN, NOW)


@pytest.mark.parametrize("status, seen", [(rules.DRAFT, False), (rules.PUBLISHED, True),
                                          (rules.WITHDRAWN, False)])
def test_only_published_items_are_seen(status, seen):
    assert rules.may_see(item(status=status), MENTOR, NOW) is seen


def test_an_item_waits_for_its_publish_time():
    assert not rules.may_see(item(publishAt=st(1)), MENTOR, NOW)
    assert rules.may_see(item(publishAt=st(-0.01)), MENTOR, NOW)
    assert rules.may_see(item(publishAt=None), MENTOR, NOW)


def test_an_expired_item_leaves_the_section_and_stays_in_past_news():
    it = item(expiresAt=st(-0.5))
    assert rules.may_see(it, MENTOR, NOW) and not rules.is_live(it, MENTOR, NOW)
    assert rules.unread([it], {}, MENTOR, NOW) == []
    assert [i["id"] for i, _ in rules.past([it], {}, MENTOR, NOW)] == ["N1"]


def test_a_member_who_joins_later_sees_the_teams_live_items():
    it = item(audienceTeams=["Client Administration Team"], publishAt=st(-30))
    assert not rules.may_see(it, MENTOR, NOW)
    joined = {**MENTOR, "teams": ["Mentor Team", "Client Administration Team"]}
    assert rules.unread([it], {}, joined, NOW)[0]["id"] == "N1"
    # ...but not one that expired before they joined.
    old = item("N2", audienceTeams=["Client Administration Team"], expiresAt=st(-1))
    assert rules.unread([old], {}, joined, NOW) == []


def test_the_order_is_acknowledge_then_pinned_then_newest():
    items = [item("A", publishAt=st(-1)), item("B", publishAt=st(-3), importance=rules.PINNED),
             item("C", publishAt=st(-5), importance=rules.ACKNOWLEDGE),
             item("D", publishAt=st(-0.5)), item("E", publishAt=st(-2), importance=rules.PINNED)]
    assert [i["id"] for i in rules.unread(items, {}, MENTOR, NOW)] == ["C", "E", "B", "D", "A"]


def test_a_receipt_takes_an_item_off_the_section():
    items = [item("A"), item("B")]
    left = rules.unread(items, {"A": {"action": rules.DISMISSED}}, MENTOR, NOW)
    assert [i["id"] for i in left] == ["B"]


def test_past_news_says_how_each_item_stands():
    items = [item("A", publishAt=st(-1)), item("B", publishAt=st(-2)),
             item("C", publishAt=st(-3), importance=rules.ACKNOWLEDGE, expiresAt=st(-0.1)),
             item("D", publishAt=st(-4), expiresAt=st(-0.1)),
             item("E", publishAt=st(-5), importance=rules.ACKNOWLEDGE),
             item("W", status=rules.WITHDRAWN)]
    receipts = {"A": {"action": rules.DISMISSED}, "E": {"action": rules.ACKNOWLEDGED}}
    got = [(i["id"], s) for i, s in rules.past(items, receipts, MENTOR, NOW)]
    assert got == [("A", "Dismissed"), ("B", "Unread"), ("C", "Not acknowledged"),
                   ("D", "Expired"), ("E", "Acknowledged")]


def test_the_section_cannot_be_hidden_while_an_item_to_acknowledge_waits():
    ack = item("A", importance=rules.ACKNOWLEDGE)
    assert rules.blocks_hiding([ack], {}, MENTOR, NOW)
    assert not rules.blocks_hiding([ack], {"A": {"action": rules.ACKNOWLEDGED}}, MENTOR, NOW)
    # An expired item to acknowledge stops prompting (decision 7).
    assert not rules.blocks_hiding([item("A", importance=rules.ACKNOWLEDGE, expiresAt=st(-1))],
                                   {}, MENTOR, NOW)
    assert not rules.blocks_hiding([item("A", importance=rules.PINNED)], {}, MENTOR, NOW)


# --- the publisher's input ---------------------------------------------------------

TEAMS = ["Client Administration Team", "Mentor Team"]


def test_a_published_item_with_no_publish_time_goes_out_now():
    f = service.clean_item({"title": "T", "status": "Published"}, TEAMS)
    assert f["publishAt"] and f["status"] == "Published"
    assert service.clean_item({"title": "T"}, TEAMS)["publishAt"] is None


@pytest.mark.parametrize("data, words", [
    ({"title": ""}, "title"),
    ({"title": "T", "importance": "Urgent"}, "Normal, Pinned"),
    ({"title": "T", "status": "Withdrawn"}, "Withdraw"),
    ({"title": "T", "audienceTeams": ["Nobody Team"]}, "Nobody Team"),
    ({"title": "T", "ctaLabel": "Go"}, "both"),
    ({"title": "T", "ctaLabel": "Go", "ctaUrl": "javascript:alert(1)"}, "https://"),
    ({"title": "T", "publishAt": "2026-11-20 10:00:00", "expiresAt": "2026-11-20 09:00:00"}, "after"),
])
def test_bad_input_is_refused_in_words(data, words):
    with pytest.raises(service.NewsError) as exc:
        service.clean_item(data, TEAMS)
    assert words in str(exc.value)


def test_a_member_gets_a_safe_body_with_images_through_the_proxy():
    it = item(body='<p onclick="x()">Hi<script>alert(1)</script>'
                   '<img src="?entryPoint=attachment&amp;id=att1"></p>')
    html = service.member_body(it)
    assert "script" not in html and "onclick" not in html
    assert 'src="/api/portal/home/news/N1/images/att1"' in html
    assert service.image_ids(it["body"]) == {"att1"}


# --- a CRM in memory ------------------------------------------------------------------

class FakeCrm:
    def __init__(self, built=True, actions=("Dismissed", "Acknowledged", "Opened")):
        self.built = built
        self.actions = actions
        self.rows = {service.NEWS: {}, service.RECEIPT: {}, "User": {}}
        self.ids = itertools.count(1)
        self.creates = []

    async def metadata(self, key):
        if not self.built:
            return None
        if key == f"entityDefs.{service.NEWS}.fields":
            return {"audienceTeams": {"type": "multiEnum", "options": TEAMS}}
        if key == f"entityDefs.{service.RECEIPT}.fields":
            return {"action": {"type": "enum", "options": list(self.actions)}}
        return None

    async def list(self, entity, select=None, where=None, order_by=None, order="desc",
                   max_size=20, offset=0, **kw):
        assert max_size <= 200
        rows = list(self.rows[entity].values())
        for w in where or []:
            rows = [r for r in rows if r.get(w["attribute"]) == w["value"]]
        return {"list": [dict(r) for r in rows[offset:offset + max_size]], "total": len(rows)}

    async def get(self, entity, rid):
        return dict(self.rows[entity][rid])

    async def create(self, entity, payload):
        rid = f"R{next(self.ids)}"
        self.rows[entity][rid] = {"id": rid, **payload}
        self.creates.append((entity, payload))
        return dict(self.rows[entity][rid])

    async def update(self, entity, rid, payload):
        self.rows[entity][rid].update(payload)
        return dict(self.rows[entity][rid])

    async def download_attachment(self, aid):
        return pictures.PNG, "image/png"


@pytest.fixture(autouse=True)
def _fresh():
    get_settings.cache_clear()
    service.invalidate()
    service._available.update(ok=None, at=0.0)
    service._members.update(at=0.0, task=None)
    yield
    get_settings.cache_clear()
    service.invalidate()
    service._available.update(ok=None, at=0.0)


@pytest.mark.asyncio
async def test_a_second_click_finds_the_existing_receipt():
    crm = FakeCrm()
    it = item()
    first, made = await service.record_receipt(crm, it, MENTOR, rules.DISMISSED, NOW)
    again, made_again = await service.record_receipt(crm, it, MENTOR, rules.DISMISSED, NOW)
    assert made and not made_again and again["id"] == first["id"]
    assert len(crm.rows[service.RECEIPT]) == 1
    row = next(iter(crm.rows[service.RECEIPT].values()))
    assert row["memberId"] == "U1" and row["newsId"] == "N1" and row["action"] == "Dismissed"


@pytest.mark.asyncio
async def test_the_feature_stays_dark_until_both_record_types_exist():
    crm = FakeCrm(built=False)
    assert await service.available(crm) is False
    crm.built = True
    assert await service.available(crm) is False          # a no is believed a while
    service._available.update(at=0.0 - service.ABSENT_SECONDS - 1)
    assert await service.available(crm) is True


# --- the routes ---------------------------------------------------------------------

def _app(monkeypatch, crm, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    env = {"HOME_V2": "true", "CHAPTER_NEWS": "true", **env}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr(service, "key_client", lambda settings: crm)
    return create_app([info_request.SPEC, volunteer.SPEC])


def _login(monkeypatch, client, user):
    async def fake_auth(settings, username, password, *, gate=True, **kwargs):
        return {"token": "tok", "roles": [], **user}

    async def fake_refresh(settings, session_user):
        return dict(session_user)

    monkeypatch.setattr("portal.router.authenticate", fake_auth)
    monkeypatch.setattr("portal.router.refresh_membership", fake_refresh)
    return client.post("/api/portal/login", json={"username": "x", "password": "x"}).json()


def _seed(crm, *items):
    for it in items:
        crm.rows[service.NEWS][it["id"]] = {**it, "publishAt": rules.stamp(
            datetime.now(timezone.utc) - timedelta(days=1)) if it.get("publishAt") else None}


def test_the_switches_off_hide_every_member_route(monkeypatch):
    crm = FakeCrm()
    for env in ({"CHAPTER_NEWS": "false"}, {"HOME_V2": "false"}):
        with TestClient(_app(monkeypatch, crm, **env)) as c:
            data = _login(monkeypatch, c, MENTOR)
            assert "news" not in (data.get("home") or {}).get("sections", [])
            assert c.get("/api/portal/home/news").status_code == 404
            assert c.get("/api/portal/home/news/past").status_code == 404


def test_news_is_the_first_section_and_the_tile_is_for_publishers(monkeypatch):
    crm = FakeCrm()
    with TestClient(_app(monkeypatch, crm)) as c:
        data = _login(monkeypatch, c, MENTOR)
        assert data["home"]["sections"][0] == "news"
        assert "Chapter News" not in [a["title"] for a in data["apps"]]
        assert c.get("/news/api/session").status_code == 403
        pub = _login(monkeypatch, c, {**STAFF, "teams": ["Marketing Admin Team"]})
        assert "Chapter News" in [a["title"] for a in pub["apps"]]
        assert c.get("/news/api/session").json()["built"] is True
        _login(monkeypatch, c, ADMIN)
        assert c.get("/news/api/session").status_code == 200


def test_where_the_crm_has_no_chapter_news_the_section_says_so(monkeypatch):
    crm = FakeCrm(built=False)
    with TestClient(_app(monkeypatch, crm)) as c:
        _login(monkeypatch, c, MENTOR)
        assert c.get("/api/portal/home/news").json() == {
            "available": False, "items": [], "blocksHiding": False}
        _login(monkeypatch, c, ADMIN)
        assert c.get("/news/api/session").json()["built"] is False
        assert c.get("/news/api/items").status_code == 503


def test_a_member_dismisses_acknowledges_and_reads_past_news(monkeypatch):
    crm = FakeCrm()
    _seed(crm, item("A", publishAt=True, importance=rules.ACKNOWLEDGE),
          item("B", publishAt=True), item("S", publishAt=True, audienceTeams=["Client Administration Team"]),
          item("W", publishAt=True, status=rules.WITHDRAWN))
    with TestClient(_app(monkeypatch, crm)) as c:
        _login(monkeypatch, c, MENTOR)
        got = c.get("/api/portal/home/news").json()
        assert [i["id"] for i in got["items"]] == ["A", "B"] and got["blocksHiding"] is True
        # The item to acknowledge has no Dismiss, and the other no acknowledge.
        assert c.post("/api/portal/home/news/A/dismiss").status_code == 400
        assert c.post("/api/portal/home/news/B/acknowledge").status_code == 400
        assert c.post("/api/portal/home/news/A/acknowledge").json()["created"] is True
        assert c.post("/api/portal/home/news/A/acknowledge").json()["created"] is False
        assert c.post("/api/portal/home/news/B/dismiss").json()["action"] == "Dismissed"
        got = c.get("/api/portal/home/news").json()
        assert got["items"] == [] and got["blocksHiding"] is False
        past = c.get("/api/portal/home/news/past").json()["items"]
        assert {i["id"]: i["state"] for i in past} == {"A": "Acknowledged", "B": "Dismissed"}
        # Outside the audience, withdrawn and unknown read the same.
        for nid in ("S", "W", "nope"):
            r = c.post(f"/api/portal/home/news/{nid}/dismiss")
            assert r.status_code == 404 and r.json()["detail"] == "That news item was not found."


def test_an_image_is_served_only_from_an_item_the_member_may_see(monkeypatch):
    crm = FakeCrm()
    body = '<img src="?entryPoint=attachment&amp;id=att1">'
    _seed(crm, item("A", publishAt=True, body=body),
          item("S", publishAt=True, body=body, audienceTeams=["Client Administration Team"]))
    with TestClient(_app(monkeypatch, crm)) as c:
        _login(monkeypatch, c, MENTOR)
        assert c.get("/api/portal/home/news/A/images/att1").status_code == 200
        assert c.get("/api/portal/home/news/A/images/other").status_code == 404
        assert c.get("/api/portal/home/news/S/images/att1").status_code == 404


def test_a_publisher_publishes_and_withdraws_and_each_is_logged(monkeypatch):
    crm = FakeCrm()
    logged = []

    async def fake_log(**kw):
        logged.append(kw)
        return True

    monkeypatch.setattr("core.action_log.log_action", fake_log)
    with TestClient(_app(monkeypatch, crm)) as c:
        _login(monkeypatch, c, ADMIN)
        r = c.post("/news/api/items", json={"title": "Elections", "status": "Published",
                                            "summary": "Vote", "audienceTeams": ["Mentor Team"]})
        assert r.status_code == 200, r.text
        nid = r.json()["id"]
        assert c.post("/news/api/items", json={"title": ""}).status_code == 400
        _login(monkeypatch, c, MENTOR)
        assert [i["id"] for i in c.get("/api/portal/home/news").json()["items"]] == [nid]
        _login(monkeypatch, c, ADMIN)
        assert c.post(f"/news/api/items/{nid}/withdraw").json()["status"] == "Withdrawn"
        _login(monkeypatch, c, MENTOR)
        # Gone at once in this process: the section and past news alike.
        assert c.get("/api/portal/home/news").json()["items"] == []
        assert c.get("/api/portal/home/news/past").json()["items"] == []
    assert [k["action"] for k in logged] == ["Published", "Withdrew"]
    assert all(k["actor_name"] == "Doug" and k["details"]["newsId"] == nid for k in logged)
    # The CRM's action log refuses a record link to CChapterNews (11-20-26).
    assert all(k["parent_type"] == "" and k["parent_id"] == "" for k in logged)


def test_the_publisher_image_proxy_serves_only_news_images(monkeypatch):
    crm = FakeCrm()
    _seed(crm, item("A", publishAt=True, body='<img src="?entryPoint=attachment&amp;id=att1">'))
    with TestClient(_app(monkeypatch, crm)) as c:
        _login(monkeypatch, c, ADMIN)
        assert c.get("/news/api/attachments/att1").status_code == 200
        assert c.get("/news/api/attachments/someone-elses").status_code == 404


# --- the pages ------------------------------------------------------------------------

def test_the_pages_load_their_files_in_order():
    page = (ROOT / "news/frontend/index.html").read_text()
    assert page.index("/shared/busy.js") < page.index("/shared/textsize.js") < page.index("app.js")
    for need in ("/shared/richtext.js", "/shared/datetime.js", "/shared/news.js", "/shared/grid.js"):
        assert need in page
    home = (ROOT / "portal/frontend/index.html").read_text()
    assert home.index("/shared/news.js") < home.index("/portal/home.js")
    js = (ROOT / "portal/frontend/home.js").read_text()
    # Hide stays in the panel's Options and explains itself in a pop-up
    # while an item waits (§ 4.3; UI-8).
    assert "can't be hidden while an item asks you to confirm" in js


# --- phase 6: the read report ------------------------------------------------------------

USERS = [
    {"id": "U1", "userName": "joe", "name": "Joe Mentor", "type": "regular", "isActive": True,
     "teamsNames": {"t1": "Mentor Team"}, "emailAddress": "joe@x.test"},
    {"id": "U2", "userName": "kitty", "name": "Kitty Cat", "type": "regular", "isActive": True,
     "teamsNames": {"t2": "Client Administration Team"}, "emailAddress": "kitty@x.test"},
    {"id": "U3", "userName": "amy", "name": "Amy Mentor", "type": "regular", "isActive": True,
     "teamsNames": {"t1": "Mentor Team"}, "emailAddress": "amy@x.test"},
    # Service accounts and portal users are not members.
    {"id": "S1", "userName": "crm.config", "name": "Config", "type": "admin", "isActive": True,
     "teamsNames": {}},
    {"id": "P1", "userName": "client", "name": "Portal", "type": "portal", "isActive": True,
     "teamsNames": {"t1": "Mentor Team"}},
]


def test_a_member_is_a_login_in_a_team_or_a_regular_user():
    rows = [service._member_row(u) for u in USERS]
    assert [r["id"] for r in rows if r] == ["U1", "U2", "U3"]


def test_the_report_counts_the_audience_and_names_who_has_not_read():
    members = [service._member_row(u) for u in USERS[:3]]
    it = item("A", importance=rules.ACKNOWLEDGE, audienceTeams=["Mentor Team"])
    receipts = [{"newsId": "A", "memberId": "U1", "action": "Acknowledged", "actedAt": "2026-11-20 08:00:00"},
                # Kitty is outside the audience: her receipt is not counted.
                {"newsId": "A", "memberId": "U2", "action": "Acknowledged", "actedAt": "2026-11-20 08:01:00"},
                {"newsId": "B", "memberId": "U3", "action": "Dismissed"}]
    audience = rules.audience_members(it, members, NOW)
    rep = service.report(it, audience, receipts)
    assert (rep["read"], rep["of"]) == (1, 2)
    assert rep["acknowledged"] == [{"name": "Joe Mentor", "action": "Acknowledged",
                                    "at": "2026-11-20 08:00:00"}]
    assert rep["notRead"] == [{"name": "Amy Mentor"}] and rep["mustAcknowledge"] is True
    assert service.read_count(it, audience, receipts) == {"read": 1, "of": 2}


def test_the_list_and_the_report_routes(monkeypatch):
    crm = FakeCrm()
    crm.rows["User"] = {u["id"]: u for u in USERS}
    _seed(crm, item("A", publishAt=True), item("D", publishAt=True, status=rules.DRAFT))
    real_list = crm.list

    async def users_list(entity, **kw):
        if entity == "User":
            kw = {**kw, "where": []}
        return await real_list(entity, **kw)

    crm.list = users_list
    service._members.update(at=0.0, task=None)
    with TestClient(_app(monkeypatch, crm)) as c:
        _login(monkeypatch, c, MENTOR)
        c.post("/api/portal/home/news/A/dismiss")
        _login(monkeypatch, c, ADMIN)
        rows = {r["id"]: r for r in c.get("/news/api/items").json()["items"]}
        assert rows["A"]["readCount"] == {"read": 1, "of": 3}
        assert "readCount" not in rows["D"]             # a draft has gone to no one
        rep = c.get("/news/api/items/A/report").json()
        assert rep["dismissed"][0]["name"] == "Joe Mentor"
        assert [p["name"] for p in rep["notRead"]] == ["Amy Mentor", "Kitty Cat"]
        assert c.get("/news/api/items/nope/report").status_code == 404
        _login(monkeypatch, c, MENTOR)
        assert c.get("/news/api/items/A/report").status_code == 403
    service._members.update(at=0.0, task=None)


# --- phase 7: the weekly digest ----------------------------------------------------------

from news import digest  # noqa: E402


class FakeStore:
    def __init__(self):
        self.prefs = {}

    async def get_user_preference(self, uid, key):
        return self.prefs.get((uid, key))

    async def set_user_preference(self, uid, key, value):
        self.prefs[(uid, key)] = value


def _digest_settings(monkeypatch, **env):
    base = {"CHAPTER_NEWS": "true", "NEWS_DIGEST": "true", "OPS_MAILBOX": "info@x.test",
            "DATABASE_URL": "postgresql+asyncpg://x/y", "SANDBOX_ADDRESS_DOMAIN": "bma.test"}
    for k, v in {**base, **env}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    return get_settings()


def _digest_crm():
    crm = FakeCrm()
    crm.rows["User"] = {u["id"]: dict(u) for u in USERS}
    crm.rows["User"]["U3"]["emailAddress"] = "amy@bma.test"          # a training address
    crm.rows["User"]["U4"] = {"id": "U4", "userName": "nell", "name": "Nell", "type": "regular",
                              "isActive": True, "teamsNames": {"t1": "Mentor Team"},
                              "emailAddress": ""}
    real_list = crm.list

    async def users_list(entity, **kw):
        if entity == "User":
            kw = {**kw, "where": []}
        return await real_list(entity, **kw)

    crm.list = users_list
    return crm


@pytest.mark.asyncio
async def test_the_digest_goes_to_each_member_with_unread_news_once_a_week(monkeypatch):
    settings = _digest_settings(monkeypatch)
    crm = _digest_crm()
    now = datetime.now(timezone.utc)
    crm.rows[service.NEWS] = {
        "A": item("A", publishAt=rules.stamp(now - timedelta(days=1)), importance=rules.ACKNOWLEDGE,
                  summary="Read the code"),
        "M": item("M", publishAt=rules.stamp(now - timedelta(days=1)), audienceTeams=["Mentor Team"]),
        "X": item("X", publishAt=rules.stamp(now - timedelta(days=9)),
                  expiresAt=rules.stamp(now - timedelta(days=1)), importance=rules.ACKNOWLEDGE),
    }
    # Kitty has read the only item she may see.
    crm.rows[service.RECEIPT]["r1"] = {"id": "r1", "newsId": "A", "memberId": "U2",
                                       "action": "Acknowledged"}
    store, sent = FakeStore(), []

    async def fake_send(settings, to, subject, body):
        sent.append((to, subject, body))

    counts = await digest.run_weekly(settings, crm, store, now, send=fake_send)
    assert [s[0] for s in sent] == ["joe@x.test"]
    to, subject, body = sent[0]
    assert "2 unread items, 1 to confirm" in subject
    # Items to acknowledge first; the expired one has stopped prompting.
    assert body.index("Item A") < body.index("Item M") and "Item X" not in body
    assert "Please confirm you have read it" in body
    assert counts["nothingUnread"] == 1           # Kitty
    assert counts["trainingAddress"] == 1          # Amy, on bma.test: counted, never sent
    assert counts["noAddress"] == 1 and counts["failed"] == 0
    # A second run in the same week (a worker restart) sends nothing.
    again = await digest.run_weekly(settings, crm, store, now, send=fake_send)
    assert len(sent) == 1 and again["alreadySent"] == 1


@pytest.mark.asyncio
async def test_a_member_who_opted_out_gets_no_digest_and_the_switch_off_sends_none(monkeypatch):
    crm = _digest_crm()
    now = datetime.now(timezone.utc)
    crm.rows[service.NEWS] = {"A": item("A", publishAt=rules.stamp(now - timedelta(days=1)))}
    store, sent = FakeStore(), []

    async def fake_send(settings, to, subject, body):
        sent.append(to)

    store.prefs[("U1", digest.OPT_OUT_KEY)] = {"weekly": False}
    counts = await digest.run_weekly(_digest_settings(monkeypatch), crm, store, now, send=fake_send)
    assert counts["optedOut"] == 1 and "joe@x.test" not in sent
    service.invalidate()
    for off in ({"NEWS_DIGEST": "false"}, {"CHAPTER_NEWS": "false"}, {"OPS_MAILBOX": ""}):
        sent.clear()
        counts = await digest.run_weekly(_digest_settings(monkeypatch, **off), crm, FakeStore(),
                                         now, send=fake_send)
        assert sent == [] and counts["sent"] == 0


def test_the_weekly_hour_in_the_chapters_time_zone(monkeypatch):
    settings = _digest_settings(monkeypatch, NEWS_DIGEST_WEEKDAY="0", NEWS_DIGEST_HOUR="8")
    # Wed 18 Nov 2026 15:00 UTC -> Monday 23 Nov 08:00 New York = 13:00 UTC.
    assert digest.next_run(settings, datetime(2026, 11, 18, 15, tzinfo=timezone.utc)) == \
        datetime(2026, 11, 23, 13, tzinfo=timezone.utc)
    # A worker started two hours after this Monday's hour catches up at once...
    started = datetime(2026, 11, 23, 15, tzinfo=timezone.utc)
    assert digest.next_run(settings, started) == started
    # ...but not a day later.
    assert digest.next_run(settings, datetime(2026, 11, 24, 15, tzinfo=timezone.utc)) == \
        datetime(2026, 11, 30, 13, tzinfo=timezone.utc)
    assert digest.week_key(datetime(2026, 11, 23, 13, tzinfo=timezone.utc)) == "2026-W48"


def test_the_test_digest_goes_to_the_publisher_at_once(monkeypatch):
    crm = _digest_crm()
    crm.rows["User"]["U9"] = {"id": "U9", "userName": "doug", "name": "Doug", "type": "admin",
                              "isActive": True, "teamsNames": {"s": "Marketing Admin Team"},
                              "emailAddress": "doug@real.example"}
    _seed(crm, item("A", publishAt=True))
    sent = []

    async def fake_send(settings, to, subject, body):
        sent.append((to, subject))

    monkeypatch.setattr(digest, "_send", fake_send)
    with TestClient(_app(monkeypatch, crm, OPS_MAILBOX="info@x.test",
                         SANDBOX_ADDRESS_DOMAIN="bma.test")) as c:
        _login(monkeypatch, c, ADMIN)
        r = c.post("/news/api/digest/test")
        assert r.status_code == 200, r.text
        assert r.json() == {"to": "doug@real.example", "items": 1, "unread": 1}
        assert sent[0][1].startswith("[Test] ")
        _login(monkeypatch, c, {**MENTOR, "userId": "U3", "teams": ["Marketing Admin Team"]})
        r = c.post("/news/api/digest/test")
        assert r.status_code == 400 and "training address" in r.json()["detail"]


def test_the_digest_choice_is_a_preference_and_the_home_page_offers_it(monkeypatch):
    from portal.router import PREFERENCE_KEYS

    assert "news.digest" in PREFERENCE_KEYS
    crm = FakeCrm()
    with TestClient(_app(monkeypatch, crm, NEWS_DIGEST="true")) as c:
        assert _login(monkeypatch, c, MENTOR)["home"]["newsDigest"] is True
    with TestClient(_app(monkeypatch, crm, NEWS_DIGEST="false")) as c:
        assert _login(monkeypatch, c, MENTOR)["home"]["newsDigest"] is False
    js = (ROOT / "portal/frontend/home.js").read_text()
    assert "/api/portal/preferences/news.digest" in js and "weekly: want" in js


def test_the_worker_reports_the_digest_switch():
    from core.worker_switches import LABELS

    assert LABELS["news_digest"] == "Chapter News weekly digest"


def test_the_test_digest_reaches_an_administrator_in_no_team(monkeypatch):
    crm = _digest_crm()
    crm.rows["User"]["U9"] = {"id": "U9", "userName": "doug", "name": "Doug", "type": "admin",
                              "isActive": True, "teamsNames": {}, "emailAddress": "doug@real.example"}
    _seed(crm, item("A", publishAt=True))
    sent = []

    async def fake_send(settings, to, subject, body):
        sent.append(to)

    monkeypatch.setattr(digest, "_send", fake_send)
    with TestClient(_app(monkeypatch, crm, OPS_MAILBOX="info@x.test")) as c:
        _login(monkeypatch, c, ADMIN)
        r = c.post("/news/api/digest/test")
        assert r.status_code == 200, r.text
    assert sent == ["doug@real.example"]


# --- 11-20-26: Doug's two changes during the big test -------------------------------------

def test_a_click_anywhere_on_a_row_opens_the_item_and_a_double_click_keeps_it_open():
    js = (ROOT / "frontend/shared/news.js").read_text()
    assert 'li.addEventListener("click"' in js and "DOUBLE_MS" in js
    # Buttons, links and the opened body are left to themselves.
    assert 'closest(".news-item__body")' in js
    assert ".news-item { cursor: pointer; }" in (ROOT / "frontend/shared/news.css").read_text()


def test_the_home_page_gives_a_dismissible_item_its_x_and_the_preview_keeps_its_button():
    """#166: the page passes its own Dismiss; I have read this is unchanged."""
    js = (ROOT / "frontend/shared/news.js").read_text()
    assert "if (!ack && opts.dismissButton) {" in js and 'ack ? "I have read this" : "Dismiss"' in js
    assert "dismissButton: dismissButton," in (ROOT / "portal/frontend/home.js").read_text()
    assert "dismissButton" not in (ROOT / "news/frontend/app.js").read_text()


def test_a_large_picture_is_shrunk_before_upload():
    js = (ROOT / "news/frontend/app.js").read_text()
    assert "MAX_SIDE = 1600" in js and 'toDataURL("image/jpeg", 0.85)' in js
    assert "return shrink(dataUri).then(send);" in js


def test_a_button_address_on_this_application_is_stored_in_full():
    f = service.clean_item({"title": "T", "ctaLabel": "Go", "ctaUrl": "/mentorsessions/"}, TEAMS,
                           "https://apps.example.org/")
    assert f["ctaUrl"] == "https://apps.example.org/mentorsessions/"
    with pytest.raises(service.NewsError) as exc:
        service.clean_item({"title": "T", "ctaLabel": "Go", "ctaUrl": "/x/"}, TEAMS, "")
    assert "full address" in str(exc.value)


def test_a_value_the_crm_refuses_is_the_publishers_to_correct(monkeypatch):
    from core.espo import EspoError

    crm = FakeCrm()

    async def refuse(entity, payload):
        raise EspoError("create CChapterNews failed: HTTP 400 [Field validation failure; "
                        "entityType: CChapterNews, field: ctaUrl, type: valid.]")

    crm.create = refuse
    with TestClient(_app(monkeypatch, crm)) as c:
        _login(monkeypatch, c, ADMIN)
        r = c.post("/news/api/items", json={"title": "T", "ctaLabel": "Go",
                                            "ctaUrl": "https://x.example/"})
    assert r.status_code == 400
    assert r.json()["detail"] == "The CRM did not accept the button address. Correct it and save again."


# --- the publishers' grid (prds/news-publisher-redesign-plan.md, stop 1) -------------

def test_the_publishers_page_opens_on_the_standard_grid():
    page = (ROOT / "news/frontend/index.html").read_text()
    # The shared toolbar (UI-31: Filter, Clear, the label and count, the search,
    # then the page's own actions, then Options), drawn into newsBar; the page
    # supplies Create, Edit and Actions, in that order.
    order = [page.index(f'id="{i}"') for i in ("newsBar", "createBtn", "editBtn")]
    assert order == sorted(order)
    # Other Actions is declared to the toolbar (GS10), which draws the one
    # drop-down and adds the grid's own choices under a line.
    js = (ROOT / "news/frontend/app.js").read_text()
    assert 'menu: { label: "Other Actions", id: "actionsBtn", items: gridActions }' in js
    for act in ("view", "publish", "draft", "duplicate", "withdraw", "digest"):
        assert f'["{act}", "' in js
    js = (ROOT / "news/frontend/app.js").read_text()
    assert 'state.grid = CBMGrid.enhance(table, {' in js and 'key: "news.items"' in js
    assert 'actions: $("newsActions")' in js
    # Buttons are never switched off: a missing selection is answered in words.
    assert "Select a news item in the grid first" in js
    assert ".disabled = true" not in js


def test_the_listing_carries_the_summary_for_the_search():
    from news import router as news_router
    row = news_router._listing({"id": "n1", "name": "T", "summary": "S"})
    assert row["title"] == "T" and row["summary"] == "S"


# --- the create and edit pop-up (stop 2; ruling R1) -----------------------------------

def test_create_and_edit_share_one_popup_that_returns_to_the_grid():
    page = (ROOT / "news/frontend/index.html").read_text()
    # One form, in a pop-up that is not a <dialog> (the editor's own pop-ups
    # are added to <body> and would sit under the top layer).
    assert page.count('id="editor"') == 1 and "<dialog" not in page
    assert 'role="dialog" aria-modal="true"' in page
    for section in ("What it says", "Who and when", "Button"):
        assert f'<h3 class="nw__sectionhead">{section}' in page
    order = [page.index(f'id="{i}"') for i in ("cancelBtn", "draftBtn", "publishBtn")]
    assert order == sorted(order)
    assert 'id="withdrawBtn"' not in page  # Withdraw lives in Actions
    js = (ROOT / "news/frontend/app.js").read_text()
    # A save closes the pop-up and returns to the grid with the row selected.
    assert "closeEditor(true);\n      showGrid();" in js and "select(saved.id);" in js
    # Closing with changes asks inside the page, never with a browser dialog.
    assert "You have changes that are not saved" in page
    assert "window.confirm" not in js and " confirm(" not in js


# --- the View screen (stop 3) ----------------------------------------------------------

def test_view_is_a_reading_screen_not_a_form():
    page = (ROOT / "news/frontend/index.html").read_text()
    view = page[page.index('id="workView"'):page.index('id="editorOverlay"')]
    assert "<input" not in view and "<textarea" not in view and "<form" not in view
    for need in ('id="viewTitle"', 'id="viewFacts"', 'id="viewOpen"', 'id="reportBody"',
                 'id="viewEditBtn"', 'id="viewActionsBtn"', 'id="backBtn"'):
        assert need in view
    js = (ROOT / "news/frontend/app.js").read_text()
    assert 'fact(dl, "Created"' in js and 'fact(dl, "Last changed"' in js


def test_an_item_carries_who_created_and_last_changed_it():
    from news import router as news_router
    assert "createdByName" in service.ITEM_FIELDS and "modifiedByName" in service.ITEM_FIELDS
    full = news_router._full({"id": "n1", "name": "T", "createdByName": "Doug", "modifiedByName": "Pat"})
    assert full["createdByName"] == "Doug" and full["modifiedByName"] == "Pat"


# --- opening counts as reading (#172; Doug, 12-24-26, option B) ------------------------

OPEN = {"A": {"action": rules.OPENED}}


@pytest.mark.parametrize("importance", [rules.NORMAL, rules.PINNED])
def test_an_opened_item_is_read_and_stays_on_the_home_page(importance):
    it = item("A", importance=importance)
    assert rules.unread([it], OPEN, MENTOR, NOW) == []
    assert rules.on_home([it], OPEN, MENTOR, NOW) == [it]
    assert rules.state(it, OPEN["A"], NOW) == "Opened"
    assert rules.on_home([it], {"A": {"action": rules.DISMISSED}}, MENTOR, NOW) == []


def test_an_item_to_confirm_is_not_read_by_opening_it():
    """Also one opened while it was Normal and made Must acknowledge since."""
    it = item("A", importance=rules.ACKNOWLEDGE)
    assert rules.unread([it], OPEN, MENTOR, NOW) == [it]
    assert rules.blocks_hiding([it], OPEN, MENTOR, NOW)
    assert rules.state(it, OPEN["A"], NOW) == "Unread"
    assert rules.state({**it, "expiresAt": st(-0.1)}, OPEN["A"], NOW) == "Not acknowledged"
    audience = [{"id": "U1", "name": "Joe", "teams": []}]
    receipts = [{"newsId": "A", "memberId": "U1", "action": rules.OPENED}]
    assert service.read_count(it, audience, receipts) == {"read": 0, "of": 1}
    rep = service.report(it, audience, receipts)
    assert rep["notRead"] == [{"name": "Joe"}] and rep["opened"] == rep["acknowledged"] == []


def test_opening_takes_an_item_off_the_number_and_dismissing_takes_it_away(monkeypatch):
    crm = FakeCrm()
    _seed(crm, item("A", publishAt=True, importance=rules.ACKNOWLEDGE), item("B", publishAt=True),
          item("S", publishAt=True, audienceTeams=["Client Administration Team"]))

    def states(c):
        return {i["id"]: i["state"] for i in c.get("/api/portal/home/news").json()["items"]}

    with TestClient(_app(monkeypatch, crm)) as c:
        _login(monkeypatch, c, MENTOR)
        assert states(c) == {"A": "Unread", "B": "Unread"}      # being shown is not recorded
        assert crm.rows[service.RECEIPT] == {}
        assert c.post("/api/portal/home/news/B/open").json() == {
            "id": "B", "recorded": True, "action": "Opened"}
        # An item to confirm records nothing when opened.
        assert c.post("/api/portal/home/news/A/open").json()["recorded"] is False
        assert states(c) == {"A": "Unread", "B": "Opened"}
        past = c.get("/api/portal/home/news/past").json()["items"]
        assert {i["id"]: (i["state"], i["onHome"]) for i in past} == {
            "A": ("Unread", True), "B": ("Opened", True)}
        assert c.post("/api/portal/home/news/S/open").status_code == 404
        # The receipt is the member's own: another member still has it unread.
        _login(monkeypatch, c, STAFF)
        assert states(c)["B"] == "Unread"
        _login(monkeypatch, c, MENTOR)
        # Dismissing turns the same receipt into a dismissal, and a later
        # opening from Past news never turns it back.
        assert c.post("/api/portal/home/news/B/dismiss").json()["action"] == "Dismissed"
        assert states(c) == {"A": "Unread"}
        assert c.post("/api/portal/home/news/B/open").json()["action"] == "Dismissed"
        past = c.get("/api/portal/home/news/past").json()["items"]
        assert {i["id"]: (i["state"], i["onHome"]) for i in past}["B"] == ("Dismissed", False)
    row, = crm.rows[service.RECEIPT].values()
    assert (row["memberId"], row["newsId"], row["action"]) == ("U1", "B", "Dismissed")
    assert row["name"].startswith("Dismissed: ")


def test_before_the_crm_has_opened_everything_works_as_before(monkeypatch):
    crm = FakeCrm(actions=("Dismissed", "Acknowledged"))
    crm.rows["User"] = {u["id"]: u for u in USERS[:1]}
    _seed(crm, item("B", publishAt=True))
    with TestClient(_app(monkeypatch, crm)) as c:
        _login(monkeypatch, c, MENTOR)
        got = c.get("/api/portal/home/news").json()
        assert got["recordsOpening"] is False and got["items"][0]["state"] == "Unread"
        assert c.post("/api/portal/home/news/B/open").json() == {"id": "B", "recorded": False}
        assert crm.creates == []
        assert c.post("/api/portal/home/news/B/dismiss").json()["created"] is True
        # The choice appears in the CRM: recorded with no restart.
        crm.rows[service.RECEIPT].clear()
        crm.actions = ("Dismissed", "Acknowledged", "Opened")
        assert c.get("/api/portal/home/news").json()["recordsOpening"] is True
        assert c.post("/api/portal/home/news/B/open").json()["recorded"] is True


def test_an_opening_the_crm_refuses_never_fails_the_page(monkeypatch):
    crm = FakeCrm()
    _seed(crm, item("B", publishAt=True))

    async def refuse(entity, payload):
        raise RuntimeError("HTTP 403")

    crm.create = refuse
    with TestClient(_app(monkeypatch, crm)) as c:
        _login(monkeypatch, c, MENTOR)
        r = c.post("/api/portal/home/news/B/open")
        assert r.status_code == 200 and r.json()["recorded"] is False
        assert c.get("/api/portal/home/news").json()["items"][0]["state"] == "Unread"


@pytest.mark.asyncio
async def test_two_tabs_and_a_double_click_make_one_receipt():
    """Both requests would find no receipt if they ran together."""
    crm = FakeCrm()
    real = crm.list

    async def slow(*a, **kw):
        found = await real(*a, **kw)
        await asyncio.sleep(0.01)
        return found

    crm.list = slow
    acts = [rules.OPENED, rules.OPENED, rules.DISMISSED, rules.OPENED]
    await asyncio.gather(*(service.record_receipt(crm, item(), MENTOR, a, NOW) for a in acts))
    row, = crm.rows[service.RECEIPT].values()
    assert row["action"] == "Dismissed"


@pytest.mark.asyncio
async def test_of_two_receipts_from_two_servers_the_stronger_counts():
    crm = FakeCrm()
    for i, action in enumerate(["Opened", "Dismissed", "Opened"]):
        crm.rows[service.RECEIPT][f"r{i}"] = {"id": f"r{i}", "newsId": "N1", "memberId": "U1",
                                              "action": action}
    assert (await service.member_receipts(crm, "U1"))["N1"]["action"] == "Dismissed"
    rep = service.report(item(), [{"id": "U1", "name": "Joe", "teams": []}],
                         await service.item_receipts(crm, "N1"))
    assert rep["read"] == 1 and rep["opened"] == [] and rep["dismissed"][0]["name"] == "Joe"


def test_the_report_keeps_opened_dismissed_and_acknowledged_apart():
    audience = [{"id": f"U{n}", "name": n, "teams": []} for n in "ABC"]
    receipts = [{"newsId": "N1", "memberId": "UA", "action": "Opened", "actedAt": "2026-12-24 10:00:00"},
                {"newsId": "N1", "memberId": "UB", "action": "Dismissed"}]
    rep = service.report(item(), audience, receipts)
    assert rep["read"] == 2 and rep["acknowledged"] == []
    assert rep["opened"] == [{"name": "A", "action": "Opened", "at": "2026-12-24 10:00:00"}]
    assert [x["name"] for x in rep["dismissed"]] == ["B"]
    assert rep["notRead"] == [{"name": "C"}]


@pytest.mark.asyncio
async def test_the_digest_lists_what_the_number_counts_and_not_an_opened_item(monkeypatch):
    settings, crm, sent = _digest_settings(monkeypatch), _digest_crm(), []
    now = datetime.now(timezone.utc)
    crm.rows[service.NEWS] = {i: item(i, publishAt=rules.stamp(now - timedelta(days=1)))
                              for i in ("A", "B")}
    crm.rows[service.RECEIPT]["r"] = {"id": "r", "newsId": "A", "memberId": "U1", "action": "Opened"}

    async def fake_send(settings, to, subject, body):
        sent.append((to, subject, body))

    await digest.run_weekly(settings, crm, FakeStore(), now, send=fake_send)
    _, subject, body = next(s for s in sent if s[0] == "joe@x.test")
    assert "1 unread item" in subject and "Item B" in body and "Item A" not in body


def test_the_crm_plan_only_adds_opened():
    plan = json.loads((ROOT / "crm-plans/chapter-news-opened.json").read_text())
    assert set(plan) == {"name", "description", "enumOptions"}
    assert plan["enumOptions"] == [{"entity": service.RECEIPT, "field": "action", "add": [rules.OPENED]}]
    # A CRM built from now on has it from the start, in the same order.
    build = json.loads((ROOT / "crm-plans/chapter-news.json").read_text())
    field, = [f for f in build["fields"] if (f["entity"], f["name"]) == (service.RECEIPT, "action")]
    assert field["options"] == ["Dismissed", "Acknowledged", "Opened"]
