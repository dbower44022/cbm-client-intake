"""A client's link to the resources (#158, task 8; RS2, RS13, RS14, RS19, RS21,
RD8): the mentor's side in Client Management, the client's page and a member's
own list, asked through the application's own addresses with the central system
beside it."""

from __future__ import annotations

import base64
import importlib.util
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from email import message_from_bytes, policy
from pathlib import Path

import pytest

from comms import service as comms_service
from comms.store import MemoryCommsStore
from comms.template_editor import named_templates
from core.config import Settings, get_settings
from core.espo import EspoError
from reporting import store as link_store_mod
from resources import client as page
from resources import client_link
from resources import service as members_service
from tests.central_fakes import MemoryLinkStore
from tests.test_central_resources import UNKNOWN, _clear, run  # noqa: F401 — a fixture
from tests.test_resources_app import CARL, MIA, Chapter

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("people_preview", ROOT / "scripts/dev/feedback_send_preview.py")
people = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(people)

JOE, SAM = people.JOE, people.SAM
MGMT = "/mentorsessions/api/records/E1/resourcelinks"
CLIENT = "/resources/api/client"
#: Everything that names the client of E1.
NAMES = ("Maria", "Lopez", "maria@riversidebakery.example", "Riverside Bakery", "555-0123", "2165550123")


class Crm(people.Crm):
    """The made-up CRM with the email template. ``down``: every read fails."""

    def __init__(self):
        super().__init__()
        self.down, self.wrote, self.kept = False, [], {}
        self.data["EmailTemplate"] = {"t1": {"id": "t1", "name": client_link.TEMPLATE,
                                             "subject": client_link.SUBJECT, "body": client_link.BODY}}

    async def get(self, entity, record_id, select=None, **kw):
        if self.down:
            raise EspoError("GET failed: HTTP 503")
        return await super().get(entity, record_id, select=select, **kw)

    async def create(self, entity, payload):
        self.wrote.append((entity, json.dumps(payload, default=str)))
        return await super().create(entity, payload)

    async def update(self, entity, record_id, payload, **kw):
        self.wrote.append((entity, json.dumps(payload, default=str)))
        return await super().update(entity, record_id, payload, **kw)

    async def find_one(self, entity, *a, **kw):
        return None

    async def email_template_prepare(self, template_id, **kw):
        t = self.data["EmailTemplate"][template_id]
        return {"subject": t["subject"], "body": t["body"], "isHtml": True}


class Mailbox:
    """The mentor's mailbox: keeps what was sent and gives it back as Gmail does."""

    mailbox = "joe.mentor@samplementors.example"

    def __init__(self):
        self.sent, self.fails = [], None

    async def send(self, mime, thread_id=None):
        if self.fails:
            raise self.fails
        self.sent.append(message_from_bytes(mime.as_bytes(), policy=policy.default))
        return {"id": f"g{len(self.sent)}", "threadId": "th1"}

    async def get_message(self, message_id):
        m = self.sent[-1]
        text = m.get_body(("html",)).get_content().encode()
        return {"id": message_id, "threadId": "th1", "labelIds": ["SENT"], "internalDate": "1790000000000", "payload": {
            "mimeType": "text/html", "headers": [{"name": k, "value": str(v)} for k, v in m.items()] + [
                {"name": "Message-ID", "value": "<sent-1@example.org>"}],
            "body": {"data": base64.urlsafe_b64encode(text).decode(), "size": len(text)}}}

    async def aclose(self):
        pass


class Link(Chapter):
    def __init__(self, monkeypatch, **env):
        super().__init__(monkeypatch, **{
            "RESOURCES_CLIENT_LINKS": "true", "GMAIL_SYNC": "true", "MENTOR_EMAIL_DOMAIN": "samplementors.example",
            "SANDBOX_ADDRESS_DOMAIN": "training.test", "APP_BASE_URL": "https://apps.example.org",
            "CHAPTER_EMAIL": "hello@example.org", "CHAPTER_PHONE": "216-555-0100", **env})
        self.crm, self.mail, self.person = Crm(), Mailbox(), JOE
        store = MemoryCommsStore()

        async def mailbox(settings, client, user):
            return self.mail

        async def names(settings, ids):
            return {}

        monkeypatch.setattr(comms_service, "get_store", lambda s: store)
        monkeypatch.setattr(comms_service, "gmail_for_user", mailbox)
        monkeypatch.setattr(page, "crm", lambda s: self.crm)
        monkeypatch.setattr(members_service, "member_names", names)
        for app in ("sessions", "mentoradmin"):
            monkeypatch.setattr(f"{app}.router.current_user", lambda r, key=None: self.person)
            monkeypatch.setattr(f"{app}.router.client_for", lambda s, u: self.crm)
        page._tried.clear()
        page._names.clear()
        client_link._pressed.clear()
        self.logged = []

        async def log(client, **kw):
            self.logged.append(kw)
        monkeypatch.setattr("sessions.router.action_log.record_action", log)
        self.sent.clear()

    def send(self, contact="c-maria", press="p1", mark=None):
        if mark is None:
            mark = self.http.get(MGMT + "/preview", params={"contact": contact}).json()["mark"]
        return self.http.post(MGMT + "/send", json={"contactId": contact, "mark": mark, "press": press})

    def secret(self, n=-1):
        """The secret as the client receives it: from the email alone."""
        html = self.mail.sent[n].get_body(("html",)).get_content()
        found = set(re.findall(r"https://apps\.example\.org/resources/c/([\w-]+)", html))
        assert len(found) == 1
        return found.pop()

    def given(self, **kw):
        r = self.send(**kw)
        assert r.status_code == 200, r.text
        return self.secret()

    def client(self, path, secret, **body):
        return self.http.post(CLIENT + path, json={**body, "secretLink": secret})

    def titles(self, secret):
        d = self.client("/open", secret).json()
        return {r["title"] for r in d["resources"]} if d["state"] == "open" else d["title"]


@pytest.fixture
def ch(monkeypatch):
    yield Link(monkeypatch)
    link_store_mod.use(None)


def every(i=UNKNOWN):
    """Every address of the client's page, with a body that would work."""
    return [("/open", {}), ("/search", {"words": "plan"}), (f"/items/{i}", {}), (f"/items/{i}/open", {}),
            (f"/items/{i}/rate", {"stars": 5}), (f"/items/{i}/flag", {"note": "Page 2 is blank"})]


# --- the switches, and whose it is ------------------------------------------------------------------


@pytest.mark.parametrize("off", ["RESOURCES", "RESOURCES_CLIENT_LINKS"])
def test_off_there_is_no_tab_and_every_address_answers_404(ch, off):
    secret = ch.given()
    tabs = lambda: [t["key"] for t in ch.http.get("/mentorsessions/api/session").json()["detailTabs"]]  # noqa: E731
    assert "resources" in tabs() and ch.http.get("/resources/c/" + secret).status_code == 200
    assert ch.http.get("/mentoradmin/api/session").status_code == 403   # Joe is no staff
    ch.switch(off, "false")
    ch.sent.clear()
    assert "resources" not in tabs()
    for method, path in (("GET", MGMT), ("GET", MGMT + "/preview"), ("POST", MGMT + "/send"), ("POST", f"{MGMT}/x/off"),
                         ("GET", "/resources/c/" + secret), ("GET", "/resources/c/"),
                         ("GET", "/mentoradmin/api/mentors/mp-joe/resources")):
        assert ch.http.request(method, path, json={} if method == "POST" else None).status_code == 404, path
    for path, body in every():
        assert ch.client(path, secret, **body).status_code == 404, path
    assert ch.sent == []


def test_it_is_client_managements_alone(ch):
    for slug in ("partnersessions", "sponsorsessions"):
        ch.person = {**JOE, "isAdmin": True}
        assert "resources" not in [t["key"] for t in ch.http.get(f"/{slug}/api/session").json()["detailTabs"]]
        assert ch.http.get(f"/{slug}/api/records/E1/resourcelinks").status_code == 404


def test_only_who_may_open_the_engagement(ch):
    ch.person = None
    assert ch.http.get(MGMT).status_code == 401
    ch.person = {**JOE, "teams": ["Partner Management Team"]}
    assert ch.http.get(MGMT).status_code == 403
    ch.person = JOE
    del ch.crm.data["CEngagement"]["E1"]
    ch.sent.clear()
    for method, path in (("GET", ""), ("GET", "/preview"), ("POST", "/send"), ("POST", f"/{UNKNOWN}/off")):
        assert ch.http.request(method, MGMT + path, json={} if method == "POST" else None).status_code >= 400, path
    assert ch.sent == [] and ch.mail.sent == []


# --- sending -------------------------------------------------------------------------------------------


def test_the_message_is_shown_before_and_goes_as_the_mentor(ch):
    seen = ch.http.get(MGMT + "/preview").json()
    assert ch.mail.sent == [] and not [p for p, _ in ch.sent if p.endswith("/links/new")], "a preview makes nothing"
    assert seen["chosen"] == "c-maria" and "Hello Maria" in seen["message"]["bodyHtml"] and "[[" not in json.dumps(seen)
    assert "Volunteer mentor" in seen["message"]["bodyHtml"], "the mentor's signature"
    secret = ch.given(mark=seen["mark"])
    m = ch.mail.sent[0]
    assert "joe.mentor@samplementors.example" in m["From"] and m["To"] == "maria@riversidebakery.example"
    assert m["Subject"] == seen["message"]["subject"]
    went = m.get_body(("html",)).get_content().strip()
    assert re.sub(r"\s", "", went) == re.sub(r"\s", "", seen["message"]["bodyHtml"].replace("…", secret))


def test_what_changed_since_it_was_shown_is_refused(ch):
    mark = ch.http.get(MGMT + "/preview").json()["mark"]
    ch.crm.data["EmailTemplate"]["t1"]["body"] += "<p>New words</p>"
    r = ch.send(mark=mark)
    assert r.status_code == 409 and "Something changed" in r.json()["detail"] and ch.mail.sent == []
    # A co-mentor's link, sent while this window was open, would stop unsaid.
    mark = ch.http.get(MGMT + "/preview").json()["mark"]
    ch.given(press="theirs")
    assert ch.send(mark=mark, press="mine").status_code == 409 and len(ch.mail.sent) == 1


def test_a_new_link_stops_the_earlier_one_and_says_so_before(ch):
    assert ch.http.get(MGMT + "/preview").json()["stops"] == []
    first = ch.given()
    seen = ch.http.get(MGMT + "/preview").json()
    assert len(seen["stops"]) == 1 and seen["stops"][0]["sentAt"]
    second = ch.given(press="p2")
    assert ch.titles(first) == page.CLOSED["replaced"][0] and ch.titles(second) == set()
    assert [x["state"] for x in ch.http.get(MGMT).json()["links"]] == ["on", "replaced"]


def test_a_second_press_is_the_same_send(ch):
    mark = ch.http.get(MGMT + "/preview").json()["mark"]
    assert ch.send(mark=mark).status_code == ch.send(mark=mark).status_code == 200
    assert len(ch.mail.sent) == 1 and len(ch.logged) == 1


def test_who_cannot_be_sent_one_is_refused_by_the_server_too(ch):
    url = MGMT.replace("E1", "E2")
    seen = ch.http.get(url + "/preview").json()
    reasons = {c["id"]: c["reason"] for c in seen["contacts"]}
    assert [c for c, why in reasons.items() if not why] == ["c-dev", "c-lin"]
    for contact in ("c-priya", "c-tom", "c-ann", "c-pat", "c-maria"):
        r = ch.http.post(url + "/send", json={"contactId": contact, "mark": seen["mark"], "press": contact})
        assert r.status_code in (400, 409), contact
    # Someone who opts out of email while the window is open.
    mark = ch.http.get(MGMT + "/preview").json()["mark"]
    ch.crm.data["Contact"]["c-maria"]["emailAddressIsOptedOut"] = True
    assert "Opted out" in ch.send(mark=mark).json()["detail"]
    assert ch.mail.sent == [] and not [p for p, _ in ch.sent if p.endswith("/links/new")]


def test_an_email_that_does_not_go_leaves_no_link_on(ch):
    ch.mail.fails = RuntimeError("the mailbox said no")
    r = ch.send()
    assert r.status_code == 502 and "was not sent" in r.json()["detail"]
    assert [x["state"] for x in ch.http.get(MGMT).json()["links"]] == ["off"] and ch.logged == []


@pytest.mark.parametrize("body, words", [("<p>No link here</p>", "must hold"), ("[[resourcesLink]] [[company]]", "[[company]]"),
                                         (None, "is not in the CRM")])
def test_a_template_that_cannot_work_is_refused_in_words(ch, body, words):
    if body is None:
        ch.crm.data["EmailTemplate"].clear()
    else:
        ch.crm.data["EmailTemplate"]["t1"]["body"] = body
    r = ch.http.get(MGMT + "/preview")
    assert r.status_code == 409 and words in r.json()["detail"]


# --- the secret ----------------------------------------------------------------------------------------


def test_the_secret_is_in_the_email_and_nowhere_else(ch, caplog):
    caplog.set_level(logging.DEBUG)
    answers = [ch.http.get(MGMT + "/preview").text]
    r = ch.send()
    secret = ch.secret()
    answers += [r.text, ch.http.get(MGMT).text]
    assert "Email" in {e for e, _ in ch.crm.wrote} and "CCommunication" in {e for e, _ in ch.crm.wrote}, \
        "the CRM keeps its copies"
    kept = json.dumps(ch.store.rows, default=str) + json.dumps(ch.crm.wrote) + json.dumps(ch.logged, default=str) \
        + json.dumps(ch.sent) + "".join(answers)
    ch.client("/open", secret)
    assert secret not in kept and secret not in caplog.text and secret not in json.dumps(ch.sent)
    assert page.digest(secret) in json.dumps(ch.store.rows, default=str)


def test_the_web_log_leaves_the_secret_out(caplog):
    log = logging.getLogger("uvicorn.access")
    log.addHandler(caplog.handler)
    try:
        with caplog.at_level(logging.INFO, "uvicorn.access"):
            log.info('%s - "%s %s HTTP/%s" %d', "1.2.3.4:5", "GET", "/resources/c/abc-SECRET_1?x=1", "1.1", 200)
    finally:
        log.removeHandler(caplog.handler)
    assert "SECRET" not in caplog.text and "/resources/c/(hidden)?x=1" in caplog.text


def test_the_page_moves_the_secret_first_and_names_it_as_one(ch):
    html = ch.http.get("/resources/c/some-secret-of-a-client").text
    assert "some-secret" not in html
    scripts = re.findall(r'<script src="([^"]+)"', html)
    assert scripts[0] == "/resources/client/secret.js" and scripts.index("/shared/busy.js") > 0
    js = (ROOT / "resources/frontend/client/app.js").read_text()
    assert "secretLink: location.hash.slice(1)" in js and "/api/client" in js
    assert "localStorage" not in js and "sessionStorage" not in js and ".disabled" not in js


# --- the client's name ---------------------------------------------------------------------------------


def test_the_clients_name_never_reaches_the_central_system(ch):
    i = ch.resource("Plan", owner="central", audience="clients")
    secret = ch.given()
    for path, body in every(i):
        assert ch.client(path, secret, **body, name="Maria Lopez").status_code == 200, path
    note = ("Maria Lopez here, of RIVERSIDE BAKERY. Write to Maria@riversidebakery.example or call (216) 555-0123. "
            "MARIA thinks a lopez-shaped hole is on page 2.")
    kept = ch.client(f"/items/{i}/flag", secret, note=note).json()["flag"]["note"]
    assert "page 2" in kept and "(name removed)" in kept
    ch.client("/search", secret, words="Maria Lopez plan")
    ch.http.post(f"{MGMT}/{ch.http.get(MGMT).json()['links'][0]['id']}/off")
    central = json.dumps(ch.sent) + json.dumps(ch.store.rows, default=str) + json.dumps(ch.people.__dict__, default=str)
    for name in NAMES:
        assert name not in central, name
    assert ch.sent[-3][1].get("words") != "Maria Lopez plan"


def test_a_note_goes_nowhere_when_the_client_cannot_be_named_here(ch, monkeypatch):
    i = ch.resource("Plan", owner="central", audience="clients")
    secret = ch.given()
    page._names.clear()
    real = ch.crm.get

    async def no_contacts(entity, record_id, **kw):
        if entity == "Contact":
            raise EspoError("HTTP 403")
        return await real(entity, record_id, **kw)
    monkeypatch.setattr(ch.crm, "get", no_contacts)
    ch.sent.clear()
    assert ch.client(f"/items/{i}/flag", secret, note="Maria says hi").status_code == 503
    assert not [p for p, _ in ch.sent if p.endswith("/flag")]


# --- what a client sees (RD8) ----------------------------------------------------------------------------


def test_a_members_resource_reaches_a_client_by_no_address(ch):
    ids = {a: ch.resource(f"For {a}", owner="central", audience=a, listed=True) for a in ("members", "clients", "public")}
    theirs = ch.resource("Another chapter's", owner="there", audience="public")
    secret = ch.given()
    assert ch.titles(secret) == {"For clients", "For public"}
    assert set(ch.client("/search", secret, words="For").json()["ids"]) == {ids["clients"], ids["public"]}
    for hidden in (ids["members"], theirs):
        for path, body in every(hidden)[2:]:
            r = ch.client(path, secret, **body)
            assert r.status_code == 404 and r.json()["detail"] == members_service.NOT_FOUND, path
    assert "For members" not in ch.client("/open", secret).text
    assert not ch.store.rows["rating"] and not ch.store.rows["flag"]


def test_a_client_cannot_say_they_are_someone_else(ch):
    i = ch.resource("Ours", owner="central", audience="members")
    secret = ch.given()
    ch.sent.clear()
    for path, body in every(i):
        ch.client(path, secret, **body, person={"kind": "member", "userId": "u-carl", "committee": True}, versionId="x",
                  scope="all", version=1)
    asked = [b["person"] for _, b in ch.sent if "person" in b]
    assert asked and all(p == {"kind": "client", "linkHash": page.digest(secret)} for p in asked)
    assert "versionId" not in json.dumps(ch.sent)


def test_a_client_opens_rates_and_reports_and_the_record_shows_it(ch):
    i = ch.resource("Plan", owner="central", audience="clients", versions=2)
    secret = ch.given()
    r = ch.client(f"/items/{i}", secret).json()["resource"]
    assert r["title"] == "Plan" and "owner" not in r and "listed" not in r
    opened = ch.client(f"/items/{i}/open", secret)
    assert ch.get(opened.json()["link"]["secretUrl"]).status_code == 200 and opened.headers["cache-control"] == "no-store"
    assert ch.client(f"/items/{i}/rate", secret, stars=4).json()["yourStars"] == 4
    rows = ch.http.get(MGMT).json()["opened"]
    assert [(x["action"], x["title"], x["version"], x["who"]) for x in rows] == [
        ("download", "Plan", 2, "Maria Lopez"), ("view", "Plan", 2, "Maria Lopez")]
    assert all(datetime.now(timezone.utc) - datetime.fromisoformat(x["at"]) < timedelta(minutes=1) for x in rows)


# --- when a link stops --------------------------------------------------------------------------------------


def _day(ago):
    return str((datetime.now(timezone.utc) - timedelta(days=ago)).date())


def close(ch, **values):
    ch.crm.data["CEngagement"]["E1"].update({"engagementStatus": "Completed", "closeDate": None, **values})


@pytest.mark.parametrize("values, opens", [
    ({"closeDate": _day(90)}, True), ({"closeDate": _day(91)}, False),
    ({"modifiedAt": _day(90) + " 10:00:00"}, True), ({"modifiedAt": _day(91) + " 10:00:00"}, False),
    ({"closeDate": _day(400), "engagementStatus": "Active"}, True)])
def test_a_link_works_through_its_grace_period(ch, values, opens):
    i = ch.resource("Plan", owner="central", audience="clients")
    secret = ch.given()
    close(ch, **values)
    if opens:
        assert ch.titles(secret) == {"Plan"}
        return
    # Every address refuses, also before the page was opened again.
    for path, body in every(i)[1:]:
        assert ch.client(path, secret, **body).status_code == 403, path
    assert ch.titles(secret) == page.CLOSED["expired"][0]
    assert ch.http.get(MGMT).json()["links"][0]["state"] == "expired"
    assert ch.http.get(MGMT + "/preview").status_code == 409, "a new one would not open either"
    # Opened again, the engagement's link works again.
    close(ch, engagementStatus="Active")
    assert ch.titles(secret) == {"Plan"}


def test_the_grace_period_is_the_chapters_setting(ch):
    secret = ch.given()
    close(ch, closeDate=_day(5))
    assert ch.titles(secret) == set()
    ch.switch("RESOURCES_CLIENT_GRACE_DAYS", "4")
    assert ch.titles(secret) == page.CLOSED["expired"][0]


def test_switched_off_it_stops_at_once_and_for_good(ch):
    i = ch.resource("Plan", owner="central", audience="clients")
    secret = ch.given()
    link = ch.http.get(MGMT).json()["links"][0]["id"]
    elsewhere = MGMT.replace("E1", "E2")
    assert ch.http.post(f"{elsewhere}/{link}/off").status_code == 404, "another engagement's link"
    assert ch.titles(secret) == {"Plan"}
    assert ch.http.post(f"{MGMT}/{link}/off").status_code == 200
    for path, body in every(i)[1:]:
        assert ch.client(path, secret, **body).status_code == 403, path
    assert ch.titles(secret) == page.CLOSED["off"][0]
    before = len(ch.logged)
    assert ch.http.post(f"{MGMT}/{link}/off").status_code == 200 and len(ch.logged) == before


def test_an_unknown_link_learns_nothing(ch):
    ch.given()
    for wrong in ("never-given-to-anyone-1234", "x", "", None, 5, {"a": 1}, "../../etc/passwd-and-more-of-it"):
        d = ch.http.post(CLIENT + "/open", json={"secretLink": wrong}).json()
        assert d == {"state": "closed", "title": page.CLOSED["unknown"][0], "words": page.CLOSED["unknown"][1]}
    html = ch.http.get("/resources/c/never-given-to-anyone-1234").text
    assert 'data-email="hello@example.org"' in html and 'data-phone="216-555-0100"' in html


def test_trying_links_is_slowed(ch):
    secret = ch.given()
    codes = [ch.client("/open", f"never-given-to-anyone-{n:04}").status_code for n in range(page.TRIES + 1)]
    assert codes == [200] * page.TRIES + [429] and ch.client("/open", secret).status_code == 429


def test_when_the_crm_or_the_central_system_is_down_nothing_opens(ch):
    secret = ch.given()
    ch.crm.down = True
    r = ch.client("/open", secret)
    assert r.status_code == 503 and r.json()["detail"] == page.DOWN
    ch.crm.down = False
    run(ch.chapters.update(ch.ids["here"], {"status": "suspended"}))
    r = ch.client("/open", secret)
    assert r.status_code == 503 and r.json()["detail"] == page.DOWN, "a chapter's standing is not the client's business"


# --- the history, and a member's own list -------------------------------------------------------------------


def test_every_staff_action_is_recorded_with_old_and_new_values(ch):
    ch.given()
    ch.given(press="p2")
    ch.http.post(f"{MGMT}/{ch.http.get(MGMT).json()['links'][0]['id']}/off")
    sent, again, off = ch.logged
    today = datetime.now(timezone.utc).date().isoformat()
    assert (sent["action"], sent["parent_id"], sent["actor_id"]) == (client_link.ACT_SENT, "E1", "u-joe")
    assert sent["details"]["fields"]["resourcesLink"] == {"from": None, "to": "On"}
    assert sent["details"]["fields"]["resourcesLinkSentTo"]["to"] == "Maria Lopez <maria@riversidebakery.example>"
    assert again["details"]["fields"]["resourcesLink"] == {"from": f"On, sent {today}", "to": "On"}
    assert off["action"] == client_link.ACT_OFF
    assert off["details"]["fields"]["resourcesLink"] == {"from": f"On, sent {today}", "to": "Switched off"}


def test_a_members_record_shows_what_they_opened(ch):
    i = ch.resource("Ethics", owner="central", versions=2)
    ch.good("GET", f"/items/{i}", {**MIA, "userId": "u-joe"})
    ch.good("GET", f"/items/{i}", CARL)
    url = "/mentoradmin/api/mentors/mp-joe/resources"
    assert ch.http.get(url).status_code == 403
    ch.person = SAM
    d = ch.http.get(url).json()
    assert d["signIn"] is True and [(x["title"], x["version"], x["action"]) for x in d["opened"]] == [("Ethics", 2, "view")]
    ch.crm.data["CMentorProfile"]["mp-joe"].update(assignedUserId=None, assignedUsersIds=[], assignedUsersNames={})
    assert ch.http.get(url).json() == {"signIn": False, "opened": []}


# --- the template --------------------------------------------------------------------------------------------


def test_the_template_is_a_named_one_and_the_script_makes_it_once():
    from scripts.seed_resources_link_template import seed

    assert client_link.TEMPLATE in named_templates(Settings())
    assert "{{" not in client_link.SUBJECT + client_link.BODY, "EspoCRM 10 erases these"
    crm = Crm()
    crm.data["EmailTemplate"].clear()
    assert "would create" in run(seed(crm, apply=False)) and crm.wrote == []
    assert "created" in run(seed(crm, apply=True))
    assert "untouched" in run(seed(crm, apply=True)) and len(crm.wrote) == 1
    next(iter(crm.data["EmailTemplate"].values()))["body"] = "Ours"
    assert "WARNING" in run(seed(crm, apply=True))
