"""Release notes held on the central system (prds/132-release-notes-plan.md,
task 1, RN4): the store, the publishing key, the publishing endpoint, the
chapter API's ``release_notes`` at 1.6, and the console command, all behind
CENTRAL_RELEASE_NOTES."""

from __future__ import annotations

import asyncio
import copy
import io
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from central import bootstrap, contract, release_notes, service
from central import store as central_store
from core.enrollment import digest
from tests.central_fakes import MemoryChapterStore, MemoryPeopleStore

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://central.example.org"
WEEK = {"weekStart": "2026-12-07", "weekEnd": "2026-12-13", "kind": "executive",
        "title": "Release notes, Dec 7 to Dec 13, 2026", "revision": "0.2",
        "markdown": "# What changed\n\nEverything **better**.\n"}


def run(coro):
    return asyncio.run(coro)


class MemoryReleaseNoteStore:
    """In-memory twin of ``central.store.ReleaseNoteStore``."""

    def __init__(self) -> None:
        self.notes: dict[tuple, dict] = {}
        self.hash: str | None = None

    async def list(self):
        return [copy.deepcopy(r) for r in self.notes.values()]

    async def put(self, values, now=None):
        when = now or datetime.now(timezone.utc)
        key = (values["week_start"], values["kind"])
        r = self.notes.get(key)
        if r is None:
            row = {"id": str(uuid.uuid4()), "week_start": values["week_start"], "kind": values["kind"],
                   "first_published_at": when, "published_at": when,
                   **{k: values[k] for k in central_store.NOTE_TEXT}}
            self.notes[key] = row
            return copy.deepcopy(row), "new"
        if all(r[k] == values[k] for k in central_store.NOTE_TEXT):
            return copy.deepcopy(r), "same"
        r.update({k: values[k] for k in central_store.NOTE_TEXT}, published_at=when)
        return copy.deepcopy(r), "changed"

    async def key_hash(self):
        return self.hash

    async def set_key_hash(self, key_hash, now=None):
        self.hash = key_hash


@pytest.fixture(autouse=True)
def _clear(monkeypatch):
    from core.config import get_settings

    get_settings.cache_clear()

    async def _no_refresh(store, settings):
        return False

    monkeypatch.setattr("core.settings_store.refresh_into_config", _no_refresh)
    yield
    get_settings.cache_clear()
    central_store.use(None)
    central_store.use_people(None)
    central_store.use_release_notes(None)


class Central:
    def __init__(self, monkeypatch, notes_on=True):
        from core.app import create_app
        from core.config import get_settings
        from forms import info_request

        monkeypatch.setenv("SESSION_SECRET", "test-secret")
        monkeypatch.setenv("CENTRAL_SERVICES", "true")
        monkeypatch.setenv("DATABASE_URL", "postgresql://x/y")
        if notes_on:
            monkeypatch.setenv("CENTRAL_RELEASE_NOTES", "true")
        get_settings.cache_clear()
        self.chapters, self.people, self.notes = (MemoryChapterStore(), MemoryPeopleStore(),
                                                  MemoryReleaseNoteStore())
        central_store.use(self.chapters)
        central_store.use_people(self.people)
        central_store.use_release_notes(self.notes)
        c = run(service.add_chapter(self.chapters, {"name": "Cleveland", "abbreviation": "CBM"}, "Ada"))
        self.chapter_id = c["id"]
        _, code, _ = run(service.issue_code(self.chapters, c["id"], "Ada"))
        self.token = run(service.enroll(self.chapters, {"code": code}, {}))["token"]
        self.client = TestClient(create_app([info_request.SPEC]), base_url=BASE)

    def key(self) -> str:
        return run(release_notes.issue_key(self.notes, self.people))

    def publish(self, key, body=None):
        return self.client.post("/central/api/release-notes", json=body or WEEK,
                                headers={"Authorization": f"Bearer {key}"})

    def chapter_list(self, token=None, **headers):
        return self.client.post(contract.ENDPOINTS["release_notes"]["path"], json={},
                                headers={"Authorization": f"Bearer {token or self.token}", **headers})


# --- the contract (API 1.6) ------------------------------------------------------------------


def test_the_api_is_at_1_6_and_release_notes_are_added_there():
    assert contract.parse(contract.API_VERSION) >= (1, 6)
    e = contract.ENDPOINTS["release_notes"]
    assert e["since"] == "1.6" and e["requires"] == () and e["method"] == "POST"
    assert e["path"] == "/central/api/v1/release-notes"
    assert set(e["answers"]) >= {"apiVersion", "majors", "notes"}
    assert contract.offers("1.6", "release_notes") and not contract.offers("1.5", "release_notes")


# --- the switch ------------------------------------------------------------------------------


def test_both_endpoints_answer_404_while_release_notes_are_off(monkeypatch):
    c = Central(monkeypatch, notes_on=False)
    key = c.key()
    r = c.chapter_list()
    assert r.status_code == 404 and r.json()["detail"] == "Release notes are not switched on at the central system."
    assert c.publish(key).status_code == 404
    r = c.client.get("/central/api/release-notes", headers={"Authorization": f"Bearer {key}"})
    assert r.status_code == 404
    assert c.notes.notes == {}


def test_the_console_command_refuses_while_release_notes_are_off(monkeypatch):
    c = Central(monkeypatch, notes_on=False)
    out = io.StringIO()
    assert run(bootstrap._run(bootstrap.parser().parse_args(["publish-key"]), out=out)) == 2
    assert "CENTRAL_RELEASE_NOTES" in out.getvalue() and c.notes.hash is None


def test_the_console_command_prints_a_key_once_and_keeps_only_its_hash(monkeypatch):
    c = Central(monkeypatch)
    out = io.StringIO()
    assert run(bootstrap._run(bootstrap.parser().parse_args(["publish-key"]), out=out)) == 0
    text = out.getvalue()
    key = text.split("Publishing key: ", 1)[1].split()[0]
    assert c.notes.hash == digest(key) and key not in c.notes.hash
    assert "~/.config/cbm-central/publish.env" in text
    assert c.people.history[-1]["action"] == "Issue publishing key"
    assert key not in repr(c.people.history)
    assert c.publish(key).status_code == 200



# --- the console reads System Settings (#132, 12-21-26) ---------------------------------------


class _StoredSettings:
    """A settings store holding System Settings overrides, or failing to read."""

    def __init__(self, rows=None, fail=False):
        self.rows, self.fail = rows or {}, fail

    async def load(self):
        if self.fail:
            raise OSError("the database refused the connection")
        return self.rows

    async def dispose(self):
        pass


def _console(monkeypatch, stored, env=()):
    """The console as a deployment holds it: a database, the switches set only
    where ``env`` names them, the System Settings rows ``stored`` reads.
    Returns the memory stores and ``main``'s output for ``publish-key``."""
    from core import boot_overrides, settings_store
    from core.config import get_settings

    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://nobody@nowhere/none")
    for name in ("CENTRAL_SERVICES", "CENTRAL_RELEASE_NOTES"):
        if name in env:
            monkeypatch.setenv(name, "true")
        else:
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(settings_store, "make_settings_store", lambda settings: stored)
    get_settings.cache_clear()
    boot_overrides.reset()
    people, notes = MemoryPeopleStore(), MemoryReleaseNoteStore()
    central_store.use(MemoryChapterStore())
    central_store.use_people(people)
    central_store.use_release_notes(notes)
    out = io.StringIO()
    try:
        code = bootstrap.main(["publish-key"], out=out)
    finally:
        boot_overrides.reset()
        central_store.use(None)
        central_store.use_people(None)
        central_store.use_release_notes(None)
    return code, out.getvalue(), notes


def test_publish_key_runs_when_the_switches_are_on_only_at_system_settings(monkeypatch):
    """The fault seen at the Association: both switches on only as overrides,
    and the console read the environment alone."""
    from core.settings_store import Override

    code, text, notes = _console(monkeypatch, _StoredSettings({
        "central_services": Override("central_services", "true"),
        "central_release_notes": Override("central_release_notes", "true")}))
    assert code == 0, text
    assert "2 System Settings override(s)" in text
    key = text.split("Publishing key: ", 1)[1].split()[0]
    assert notes.hash == digest(key)


def test_publish_key_refuses_when_system_settings_switches_release_notes_off(monkeypatch):
    from core.settings_store import Override

    code, text, notes = _console(
        monkeypatch,
        _StoredSettings({"central_release_notes": Override("central_release_notes", "false")}),
        env=("CENTRAL_SERVICES", "CENTRAL_RELEASE_NOTES"))
    assert code == 2 and "CENTRAL_RELEASE_NOTES" in text and "Publishing key" not in text
    assert notes.hash is None


def test_an_unreadable_settings_database_falls_back_to_the_environment(monkeypatch):
    code, text, notes = _console(monkeypatch, _StoredSettings(fail=True),
                                 env=("CENTRAL_SERVICES", "CENTRAL_RELEASE_NOTES"))
    assert "could not be read" in text and "environment's values only" in text
    assert code == 0 and notes.hash is not None


def test_an_unreadable_settings_database_never_counts_an_override_on(monkeypatch):
    code, text, notes = _console(monkeypatch, _StoredSettings(fail=True))
    assert "could not be read" in text
    assert code == 2 and "CENTRAL_SERVICES" in text and notes.hash is None


# --- the publishing key ----------------------------------------------------------------------


def test_no_key_a_wrong_key_and_a_replaced_key_are_refused(monkeypatch):
    c = Central(monkeypatch)
    r = c.publish("anything")
    assert r.status_code == 401 and r.json()["detail"] == release_notes.NO_KEY
    old = c.key()
    assert c.notes.hash == digest(old)
    r = c.publish("not-the-key")
    assert r.status_code == 401 and r.json()["detail"] == release_notes.WRONG_KEY
    r = c.client.post("/central/api/release-notes", json=WEEK)
    assert r.status_code == 401 and r.json()["detail"] == release_notes.WRONG_KEY
    new = c.key()
    assert new != old and c.notes.hash == digest(new)
    r = c.publish(old)
    assert r.status_code == 401 and r.json()["detail"] == release_notes.WRONG_KEY
    r = c.client.get("/central/api/release-notes", headers={"Authorization": f"Bearer {old}"})
    assert r.status_code == 401
    assert c.notes.notes == {}
    assert c.publish(new).status_code == 200
    # A chapter's token is not the publishing key.
    assert c.publish(c.token).status_code == 401


# --- publishing ------------------------------------------------------------------------------


def test_publishing_again_replaces_the_note_and_keeps_its_first_publication(monkeypatch):
    c = Central(monkeypatch)
    key = c.key()
    first = c.publish(key)
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["result"] == "new" and body["apiVersion"] == contract.API_VERSION
    note = body["note"]
    assert (note["weekStart"], note["weekEnd"], note["kind"], note["revision"]) == (
        "2026-12-07", "2026-12-13", "executive", "0.2")
    assert note["markdown"] == WEEK["markdown"]
    # The same text again changes nothing.
    again = c.publish(key).json()
    assert again["result"] == "same" and again["note"] == note
    # Make the first publication visibly older, then correct the note.
    (row,) = c.notes.notes.values()
    row["first_published_at"] = row["published_at"] = datetime(2026, 12, 14, 9, tzinfo=timezone.utc)
    fixed = c.publish(key, {**WEEK, "revision": "0.3", "markdown": "# What changed\n\nCorrected.\n"}).json()
    assert fixed["result"] == "changed"
    assert fixed["note"]["id"] == note["id"]
    assert fixed["note"]["publishedAt"] == "2026-12-14T09:00:00+00:00"
    assert fixed["note"]["updatedAt"] > fixed["note"]["publishedAt"]
    assert fixed["note"]["revision"] == "0.3" and "Corrected." in fixed["note"]["markdown"]
    assert len(c.notes.notes) == 1
    # The technical note of the same week is a second note.
    tech = c.publish(key, {**WEEK, "kind": "technical", "title": "Technical"}).json()
    assert tech["result"] == "new" and tech["note"]["id"] != note["id"]
    actions = [h["action"] for h in c.people.history if h["category"] == "Release notes"]
    assert actions == ["Issue publishing key", "Publish release note", "Correct release note",
                       "Publish release note"]
    assert all(h["actor_name"] == release_notes.PUBLISHER for h in c.people.history[1:])


@pytest.mark.parametrize("change, words", [
    ({"weekStart": "2026-12-08"}, "is not a Monday"),
    ({"weekStart": "12/07/2026"}, "YYYY-MM-DD"),
    ({"weekEnd": "2026-12-12"}, "the Sunday of the week, 2026-12-13"),
    ({"kind": "summary"}, "executive or technical"),
    ({"title": "  "}, "no title"),
    ({"markdown": "\n"}, "no text"),
    ({"revision": "draft"}, "revision must be"),
])
def test_a_note_that_does_not_fit_is_refused_in_words(monkeypatch, change, words):
    c = Central(monkeypatch)
    r = c.publish(c.key(), {**WEEK, **change})
    assert r.status_code == 400 and words in r.json()["detail"], r.text
    assert c.notes.notes == {}


def test_unknown_fields_are_ignored_and_week_end_may_be_left_out(monkeypatch):
    c = Central(monkeypatch)
    body = {k: v for k, v in WEEK.items() if k != "weekEnd"}
    r = c.publish(c.key(), {**body, "aFieldFromTheFuture": [1]})
    assert r.status_code == 200 and r.json()["note"]["weekEnd"] == "2026-12-13"


# --- the chapter endpoint --------------------------------------------------------------------


def test_the_chapter_endpoint_lists_every_note_newest_week_first(monkeypatch):
    c = Central(monkeypatch)
    key = c.key()
    assert c.chapter_list().json()["notes"] == []
    for start, kind in (("2026-11-30", "technical"), ("2026-11-30", "executive"),
                        ("2026-12-07", "technical"), ("2026-12-07", "executive")):
        end = (datetime.fromisoformat(start) + timedelta(days=6)).date().isoformat()
        assert c.publish(key, {**WEEK, "weekStart": start, "weekEnd": end, "kind": kind}).status_code == 200
    r = c.chapter_list(**{contract.HEADER_API: "1.9"})
    assert r.status_code == 200
    body = r.json()
    for field in contract.ENDPOINTS["release_notes"]["answers"]:
        assert field in body, field
    assert [(n["weekStart"], n["kind"]) for n in body["notes"]] == [
        ("2026-12-07", "executive"), ("2026-12-07", "technical"),
        ("2026-11-30", "executive"), ("2026-11-30", "technical")]
    for n in body["notes"]:
        assert set(n) == {"id", "weekStart", "weekEnd", "kind", "title", "revision", "markdown",
                          "publishedAt", "updatedAt"}
    # The publishing script's own read gives the same list.
    mine = c.client.get("/central/api/release-notes", headers={"Authorization": f"Bearer {key}"})
    assert mine.status_code == 200 and mine.json()["notes"] == body["notes"]


def test_the_chapter_endpoint_needs_a_chapter_token_and_refuses_a_suspended_chapter(monkeypatch):
    c = Central(monkeypatch)
    c.publish(c.key())
    r = c.client.post(contract.ENDPOINTS["release_notes"]["path"], json={})
    assert r.status_code == 401 and "no chapter token" in r.json()["detail"]
    r = c.chapter_list(token="not-a-token")
    assert r.status_code == 401
    # The publishing key is not a chapter token.
    assert c.chapter_list(token=c.notes.hash).status_code == 401
    run(service.set_status(c.chapters, c.chapter_id, "suspended", "Ada"))
    r = c.chapter_list()
    assert r.status_code == 403 and "suspended" in r.json()["detail"]
    assert "notes" not in r.json()


# --- the build -------------------------------------------------------------------------------


def test_the_tables_are_kept_by_the_sandbox_reset_and_the_setting_is_registered():
    from core.config import Settings
    from core.sandbox_reset import KEEP_TABLES
    from core.settings_areas import AREAS
    from core.settings_registry import BY_KEY

    assert {"central_release_note", "central_publish_key"} <= KEEP_TABLES
    assert "central_release_notes" in BY_KEY and BY_KEY["central_release_notes"].kind == "bool"
    assert Settings().central_release_notes is False
    assert "central_release_notes" in repr(AREAS)


def test_the_migration_id_fits_and_follows_the_last():
    path = ROOT / "alembic" / "versions" / "0073_central_release_notes.py"
    text = path.read_text()
    assert 'revision = "0073_central_release_notes"' in text
    assert len("0073_central_release_notes") <= 32
    assert 'down_revision = "0072_course_copies"' in text
    for table in ("central_release_note", "central_publish_key"):
        assert f'"{table}"' in text
