"""Central services, phase 6 (prds/central-services-plan.md; OPEN-ITEMS #116):
the central system alone, with no CRM, and its first administrator.

Each of #116's six items: the environment label; no portal sign-in or CRM call
on the central pages; the public forms and the newsletter form off; the
administrator history of its own; the worker's CRM jobs quiet; the grid's
filter memory without the chapter's portal preferences. Then stop 6a's ruling
1: the console command and the one-time administrator code.
"""

from __future__ import annotations

import ast
import io
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from central import bootstrap
from core import central_only
from core.config import Settings, get_settings
from tests.central_fakes import MemoryChapterStore, MemoryPeopleStore
from tests.test_central_signin import BASE, DOUG, MARK, World, run, _clear  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent


def central_world(monkeypatch):
    monkeypatch.setenv("CENTRAL_ONLY", "true")
    get_settings.cache_clear()
    return World(monkeypatch)


# --- item 1: the label --------------------------------------------------------------------


def test_the_central_system_alone_is_labelled_central_not_dev():
    s = Settings(central_only=True, central_services=True, espo_dry_run=True)
    assert s.central_only_active and s.environment == "central"


@pytest.mark.parametrize("kw", [
    dict(central_only=True, central_services=False, espo_dry_run=True),
    dict(central_only=True, central_services=True, espo_dry_run=False,
         espo_base_url="https://crm.example.org"),
    dict(central_only=False, central_services=True, espo_dry_run=True),
])
def test_a_chapter_is_never_shut_into_the_central_role(kw):
    """A chapter with a CRM, or with central services off, ignores the switch."""
    assert not Settings(**kw).central_only_active


def test_env_label_still_wins():
    s = Settings(central_only=True, central_services=True, espo_dry_run=True, env_label="Central services")
    assert s.environment == "Central services"


def test_the_footer_names_the_central_label():
    assert 'central: "Central"' in (ROOT / "frontend/shared/footer.js").read_text()


# --- items 2 and 3: only the central screens are served --------------------------------------


def test_the_rule_allows_only_the_central_screens():
    for path in ("/central/", "/central/api/session", "/central/handoff", "/central/api/v1/handshake",
                 "/shared/tokens.css", "/healthz", "/api/portal/me", "/api/portal/logout",
                 "/api/client-errors", "/api/portal/preferences/grid.central.people"):
        assert central_only.allowed(path), path
    for path in ("/client-intake/", "/api/client-intake/intake", "/volunteer/", "/newsletter/",
                 "/api/portal/login", "/assignments/", "/setup/", "/api/courses/mine",
                 "/reporting/api/state", "/webinars/"):
        assert not central_only.allowed(path), path


def test_the_central_system_alone_serves_no_chapter_page(monkeypatch):
    w = central_world(monkeypatch)
    client = TestClient(w.app, base_url=BASE)
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"] == "/central/"
    for path in ("/info-request/", "/api/portal/login", "/assignments/"):
        r = client.get(path) if not path.endswith("login") else client.post(path, json={})
        assert r.status_code == 404, path
        assert "central services system" in r.json()["detail"]
    assert client.get("/healthz").json()["environment"] == "central"
    assert client.get("/central/").status_code == 200


def test_a_public_form_submission_is_refused(monkeypatch):
    w = central_world(monkeypatch)
    r = TestClient(w.app, base_url=BASE).post("/api/info-request/intake", json={"email": "a@example.org"})
    assert r.status_code == 404


def test_a_chapter_still_serves_its_forms(monkeypatch):
    """CENTRAL_ONLY without dry run (a chapter with a CRM) changes nothing."""
    w = World(monkeypatch)
    client = TestClient(w.app, base_url=BASE)
    assert client.get("/info-request/").status_code == 200
    assert client.get("/healthz").json()["environment"] != "central"


def test_the_header_names_the_person_from_the_central_session(monkeypatch):
    w = central_world(monkeypatch)
    anon = TestClient(w.app, base_url=BASE)
    assert anon.get("/api/portal/me").status_code == 401
    b = w.browser(DOUG)
    me = b.get("/api/portal/me").json()
    assert me["centralOnly"] is True and me["name"] == "Doug Bower"
    assert me["chapter"] == "Business Mentors Association" and me["isAdmin"] is False


def test_the_header_never_offers_the_crm_sign_in_on_the_central_system():
    js = (ROOT / "frontend/shared/header.js").read_text()
    assert "me.centralOnly) return resp;" in js
    assert "if (!(me && me.centralOnly)) window.fetch(\"/reporting/api/state\"" in js


# --- item 6: the grid's filter memory -------------------------------------------------------


class _Prefs:
    def __init__(self):
        self.rows = {}

    async def get_user_preference(self, user_id, key):
        return self.rows.get((user_id, key))

    async def set_user_preference(self, user_id, key, value):
        self.rows[(user_id, key)] = value


def test_preferences_are_kept_for_the_central_session(monkeypatch):
    w = central_world(monkeypatch)
    prefs = _Prefs()
    w.app.state.submission_store = prefs
    b = w.browser(DOUG)
    r = b.put("/api/portal/preferences/grid.central.people", json={"value": {"sort": ["name"]}})
    assert r.status_code == 200, r.text
    assert b.get("/api/portal/preferences/grid.central.people").json()["value"] == {"sort": ["name"]}
    (owner, _), = prefs.rows.keys()
    assert owner.startswith("central:") and len(owner) <= 64
    # Another person of the same chapter has their own.
    assert w.browser(MARK).get("/api/portal/preferences/grid.central.people").json()["value"] is None


# --- item 4: the central system's own history -----------------------------------------------


def test_administrator_actions_go_to_the_central_history_and_not_the_crm(monkeypatch):
    w = central_world(monkeypatch)
    b = w.browser(DOUG)
    w.bootstrap_grant(DOUG)  # an administrator, the phase 2 way, for the test
    r = b.post("/central/api/chapters", json={"name": "Boston Business Mentors", "abbreviation": "BBM"})
    assert r.status_code == 200, r.text
    rows = b.get("/central/api/history").json()["history"]
    assert rows[0]["action"] == "Add chapter" and rows[0]["who"] == "Doug Bower (Business Mentors Association)"
    assert not [x for x in w.logged if x.get("action") == "Add chapter"], "no CRM action log on the central system"


def test_a_chapter_with_a_crm_keeps_both_histories(monkeypatch):
    w = World(monkeypatch)
    b = w.browser(DOUG)
    w.bootstrap_grant(DOUG)
    b.post("/central/api/chapters", json={"name": "Boston Business Mentors", "abbreviation": "BBM"})
    assert [x for x in w.logged if x.get("action") == "Add chapter"]
    assert w.people.history[-1]["action"] == "Add chapter"


def test_only_an_administrator_reads_the_history(monkeypatch):
    w = central_world(monkeypatch)
    w.bootstrap_grant(DOUG)  # someone is administrator, so MARK is not offered the bootstrap
    r = w.browser(MARK).get("/central/api/history")
    assert r.status_code == 403


# --- item 5: the worker -----------------------------------------------------------------------


def test_the_worker_runs_only_the_central_jobs_on_the_central_system():
    tree = ast.parse((ROOT / "worker.py").read_text())
    main = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "main")
    loop = next(n for n in ast.walk(main) if isinstance(n, ast.While))
    src = ast.get_source_segment((ROOT / "worker.py").read_text(), loop)
    gate = src.index("if settings.central_only_active:")
    assert "continue" in src[gate:src.index("attendance_on = (", gate)]
    # Every chapter job comes after the gate.
    for job in ("run_alert_check", "run_gmail_cycle", "schema_check_seconds", "run_nightly"):
        assert src.index(job) > gate, job


# --- stop 6a, ruling 1: the console command and the administrator code -----------------------


def _who(person, chapter_id, chapter="Business Mentors Association"):
    return {"via": "chapter", "chapterId": chapter_id, "chapterName": chapter,
            "userId": person["userId"], "userName": person["userName"], "name": person["name"]}


def test_a_code_from_the_console_makes_the_claimer_administrator():
    people = MemoryPeopleStore()
    run(people.seen("ch1", "u-doug", "doug.bower", "Doug Bower", ""))
    assert run(bootstrap.claim_offered(people)) is True
    code, _ = run(bootstrap.issue_admin_code(people))
    person, fields = run(bootstrap.claim(people, _who(DOUG, "ch1"), code.lower().replace("-", " - ")))
    assert person["roles"] == ["administrator"]
    assert fields == {"roles": {"from": [], "to": ["administrator"]}}
    assert run(bootstrap.claim_offered(people)) is False
    assert people.history[0]["action"] == "Issue administrator code"
    assert code not in str(people.codes) and code not in str(people.history)


def test_a_code_works_once():
    people = MemoryPeopleStore()
    run(people.seen("ch1", "u-doug", "doug.bower", "Doug Bower", ""))
    run(people.seen("ch1", "u-mark", "mark", "Mark", ""))
    code, _ = run(bootstrap.issue_admin_code(people))
    run(bootstrap.claim(people, _who(DOUG, "ch1"), code))
    with pytest.raises(ValueError, match="already been used"):
        run(bootstrap.claim(people, _who(MARK, "ch1"), code))


def test_an_expired_code_and_an_unknown_code_are_refused_in_words():
    people = MemoryPeopleStore()
    run(people.seen("ch1", "u-doug", "doug.bower", "Doug Bower", ""))
    then = datetime.now(timezone.utc) - timedelta(hours=bootstrap.ADMIN_CODE_HOURS + 1)
    old, _ = run(bootstrap.issue_admin_code(people, now=then))
    with pytest.raises(ValueError, match="expired"):
        run(bootstrap.claim(people, _who(DOUG, "ch1"), old))
    with pytest.raises(ValueError, match="does not know"):
        run(bootstrap.claim(people, _who(DOUG, "ch1"), "AAAA-BBBB-CCCC"))


def test_a_newer_code_replaces_an_unused_one():
    people = MemoryPeopleStore()
    run(people.seen("ch1", "u-doug", "doug.bower", "Doug Bower", ""))
    first, _ = run(bootstrap.issue_admin_code(people))
    second, _ = run(bootstrap.issue_admin_code(people))
    with pytest.raises(ValueError, match="does not know"):
        run(bootstrap.claim(people, _who(DOUG, "ch1"), first))
    run(bootstrap.claim(people, _who(DOUG, "ch1"), second))


def test_the_way_back_in_while_an_administrator_is_listed():
    """The only administrator's chapter account is gone: a new code is offered
    to everyone until it is claimed, and the claimer becomes administrator."""
    people = MemoryPeopleStore()
    run(people.seen("ch1", "u-gone", "gone", "Gone", ""))
    run(people.set_roles("ch1", "u-gone", ["administrator"], by="x"))
    run(people.seen("ch1", "u-doug", "doug.bower", "Doug Bower", ""))
    assert run(bootstrap.claim_offered(people)) is False
    code, _ = run(bootstrap.issue_admin_code(people))
    assert run(bootstrap.claim_offered(people)) is True
    run(bootstrap.claim(people, _who(DOUG, "ch1"), code))
    assert run(bootstrap.claim_offered(people)) is False


def test_the_claim_needs_a_chapter_sign_in():
    people = MemoryPeopleStore()
    code, _ = run(bootstrap.issue_admin_code(people))
    with pytest.raises(ValueError, match="from your chapter"):
        run(bootstrap.claim(people, {"via": "own", "chapterId": ""}, code))


def test_the_claim_through_the_page(monkeypatch):
    w = central_world(monkeypatch)
    b = w.browser(DOUG)
    assert b.get("/central/api/session").json()["claimOffered"] is True
    code, _ = run(bootstrap.issue_admin_code(w.people))
    r = b.post("/central/api/claim", json={"code": "WRONG-CODE-0000"})
    assert r.status_code == 400 and "does not know" in r.json()["detail"]
    r = b.post("/central/api/claim", json={"code": code})
    assert r.status_code == 200, r.text
    s = b.get("/central/api/session").json()
    assert s["isAdministrator"] is True and s["claimOffered"] is False
    assert b.get("/central/api/history").json()["history"][0]["action"] == "Claim administrator role"


def test_the_console_command(monkeypatch):
    monkeypatch.setenv("CENTRAL_SERVICES", "true")
    monkeypatch.setenv("DATABASE_URL", "postgresql://x/y")
    monkeypatch.setenv("APP_BASE_URL", "https://central.example.org")
    get_settings.cache_clear()
    from central import store as central_store

    chapters, people = MemoryChapterStore(), MemoryPeopleStore()
    central_store.use(chapters)
    central_store.use_people(people)
    out = io.StringIO()
    args = bootstrap.parser().parse_args(["add-chapter", "--name", "Cleveland Business Mentors",
                                          "--abbreviation", "cbm"])
    assert run(bootstrap._run(args, out=out)) == 0
    text = out.getvalue()
    assert "Enrollment code: " in text and "https://central.example.org" in text
    (row,) = run(chapters.list())
    assert row["abbreviation"] == "CBM" and row["enroll_code_hash"]
    out = io.StringIO()
    assert run(bootstrap._run(bootstrap.parser().parse_args(["admin-code"]), out=out)) == 0
    assert "Administrator code: " in out.getvalue() and run(people.live_admin_code())
    assert [h["action"] for h in people.history] == ["Add chapter", "Issue enrollment code",
                                                     "Issue administrator code"]


def test_the_console_command_refuses_with_central_services_off(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://x/y")
    get_settings.cache_clear()
    from central import store as central_store

    central_store.use(MemoryChapterStore())
    central_store.use_people(MemoryPeopleStore())
    out = io.StringIO()
    assert run(bootstrap._run(bootstrap.parser().parse_args(["admin-code"]), out=out)) == 2
    assert "switched off" in out.getvalue()
