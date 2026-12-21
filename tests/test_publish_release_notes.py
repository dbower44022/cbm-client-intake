"""scripts/publish_release_notes.py (prds/132-release-notes-plan.md, task 2):
the week from the file name, the key from its file and never printed, the dry
run's new / changed / same, and publishing, against the real central endpoints
(FastAPI test client) and against a fake central system over real HTTP."""

from __future__ import annotations

import io
import json
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from central import store as central_store
from scripts import publish_release_notes as prn
from tests.test_central_release_notes import Central

REPO = Path(__file__).resolve().parent.parent

EXEC = """# Executive release note: week of 12-07-26 to 12-13-26

Last Updated: 12-18-26 23:41 · Revision 0.3

Everything **better**.
"""
TECH = """# Technical release note: week of 12-07-26 to 12-13-26

Last Updated: 12-18-26 23:41 · Revision 0.2

| a | b |
|---|---|
"""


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


@pytest.fixture
def folder(tmp_path):
    d = tmp_path / "release-notes"
    d.mkdir()
    (d / "README.md").write_text("# Release notes\n")
    (d / "2026-12-07-to-12-13-executive.md").write_text(EXEC)
    (d / "2026-12-07-to-12-13-technical.md").write_text(TECH)
    return d


def keyfile(tmp_path, **keys) -> Path:
    p = tmp_path / "publish.env"
    p.write_text("".join(f"{k}={v}\n" for k, v in keys.items()))
    return p


def client_send(client):
    """``send`` through the FastAPI test client."""
    def send(method, url, headers, body):
        r = client.request(method, url, headers=headers, content=body)
        try:
            return r.status_code, r.json()
        except ValueError:
            return r.status_code, None
    return send


def go(argv, **kw):
    out = io.StringIO()
    code = prn.run(argv, out=out, environ={}, **kw)
    return code, out.getvalue()


# --- the week from the file name -------------------------------------------------------------


def test_the_week_and_kind_come_from_the_file_name():
    assert prn.week_of("2026-12-07-to-12-13-executive.md") == (
        date(2026, 12, 7), date(2026, 12, 13), "executive")
    assert prn.week_of("README.md") is None
    assert prn.week_of("2026-12-07-to-12-13-summary.md") is None


def test_a_week_across_new_year_ends_in_the_next_year():
    assert prn.week_of("2026-12-28-to-01-03-technical.md") == (
        date(2026, 12, 28), date(2027, 1, 3), "technical")


def test_a_name_that_is_not_a_monday_to_sunday_week_is_refused():
    with pytest.raises(prn.Problem, match="not a Monday"):
        prn.week_of("2026-12-08-to-12-14-executive.md")
    with pytest.raises(prn.Problem, match="-to-12-13-executive.md"):
        prn.week_of("2026-12-07-to-12-14-executive.md")
    with pytest.raises(prn.Problem, match="not a date"):
        prn.week_of("2026-02-30-to-03-07-executive.md")


def test_title_revision_and_markdown_come_from_the_text(folder):
    notes = prn.read_folder(folder)
    assert [n.kind for n in notes] == ["executive", "technical"]
    e = notes[0]
    assert e.title == "Executive release note: week of 12-07-26 to 12-13-26"
    assert e.revision == "0.3" and e.markdown == EXEC
    assert e.body() == {"weekStart": "2026-12-07", "weekEnd": "2026-12-13", "kind": "executive",
                        "title": e.title, "revision": "0.3", "markdown": EXEC}


def test_every_note_in_the_repository_reads():
    notes = prn.read_folder(REPO / "release-notes")
    assert notes and all(n.title and n.revision for n in notes)
    assert {n.kind for n in notes} == {"executive", "technical"}


# --- the key ---------------------------------------------------------------------------------


def test_each_central_system_has_its_own_variable_in_one_file(tmp_path):
    p = keyfile(tmp_path, CENTRAL_PUBLISH_KEY_ASSOCIATION="aaa",
                CENTRAL_PUBLISH_KEY_BMA_CENTRAL='"bbb"')
    assert prn.load_key(prn.TARGETS["association"], p, {}) == "aaa"
    assert prn.load_key(prn.TARGETS["bma-central"], p, {}) == "bbb"
    env = {"CENTRAL_PUBLISH_KEY_ASSOCIATION": "from-env"}
    assert prn.load_key(prn.TARGETS["association"], p, env) == "from-env"
    assert prn.KEY_FILE == Path("~/.config/cbm-central/publish.env")


def test_a_missing_file_or_line_says_what_to_add(tmp_path):
    with pytest.raises(prn.Problem, match="CENTRAL_PUBLISH_KEY_ASSOCIATION=<key>"):
        prn.load_key(prn.TARGETS["association"], tmp_path / "none.env", {})
    p = keyfile(tmp_path, CENTRAL_PUBLISH_KEY_ASSOCIATION="aaa")
    with pytest.raises(prn.Problem, match="no CENTRAL_PUBLISH_KEY_BMA_CENTRAL line"):
        prn.load_key(prn.TARGETS["bma-central"], p, {})


# --- against the real central endpoints ------------------------------------------------------


def test_dry_run_apply_and_a_correction_against_the_central_system(monkeypatch, tmp_path, folder):
    c = Central(monkeypatch)
    key = c.key()
    kf = keyfile(tmp_path, CENTRAL_PUBLISH_KEY_ASSOCIATION=key)
    kw = dict(send=client_send(c.client), key_file=kf, folder=folder)
    argv = ["--target", "association", "--url", "https://central.example.org"]

    code, text = go(argv, **kw)
    assert code == 1 and text.count("  new      ") == 2 and "nothing was published" in text
    assert c.notes.notes == {}

    code, text = go(argv + ["--apply"], **kw)
    assert code == 0 and text.count(": new") == 2
    stored = {k[1]: v for k, v in c.notes.notes.items()}
    assert stored["executive"]["markdown"] == EXEC and stored["executive"]["revision"] == "0.3"
    assert stored["technical"]["week_end"] == date(2026, 12, 13)

    code, text = go(argv, **kw)
    assert code == 0 and text.count("  same     ") == 2

    (folder / "2026-12-07-to-12-13-executive.md").write_text(EXEC.replace("0.3", "0.4"))
    code, text = go(argv, **kw)
    assert code == 1 and "changed  2026-12-07-to-12-13-executive.md (rev 0.4)" in text
    assert "same     2026-12-07-to-12-13-technical.md" in text
    code, text = go(argv + ["--apply"], **kw)
    assert code == 0 and "executive.md: changed" in text and "technical.md" not in text.split("published")[-1]
    assert stored["executive"]["first_published_at"] == c.notes.notes[
        (date(2026, 12, 7), "executive")]["first_published_at"]
    assert key not in text


def test_publish_sends_one_note_and_reports_notes_only_on_the_central_system(monkeypatch, tmp_path, folder):
    c = Central(monkeypatch)
    key = c.key()
    c.publish(key, {"weekStart": "2026-11-30", "kind": "executive", "title": "Old", "markdown": "x"})
    kf = keyfile(tmp_path, CENTRAL_PUBLISH_KEY_BMA_CENTRAL=key)
    code, text = go(["--target", "bma-central", "--url", "https://central.example.org",
                     "--publish", "release-notes/2026-12-07-to-12-13-technical.md"],
                    send=client_send(c.client), key_file=kf, folder=folder)
    assert code == 0, text
    assert "only on bma-central: week of 2026-11-30, executive" in text
    assert "published 2026-12-07-to-12-13-technical.md: new" in text
    assert {k[1] for k in c.notes.notes if k[0] == date(2026, 12, 7)} == {"technical"}


def test_a_wrong_key_and_switched_off_notes_stop_in_words_without_the_key(monkeypatch, tmp_path, folder):
    c = Central(monkeypatch)
    c.key()
    kf = keyfile(tmp_path, CENTRAL_PUBLISH_KEY_ASSOCIATION="not-the-key-123")
    argv = ["--target", "association", "--url", "https://central.example.org"]
    code, text = go(argv, send=client_send(c.client), key_file=kf, folder=folder)
    assert code == 2 and "answered 401" in text and "not this central system's current key" in text
    assert "not-the-key-123" not in text

    monkeypatch.delenv("CENTRAL_RELEASE_NOTES")
    from core.config import get_settings
    get_settings.cache_clear()
    code, text = go(argv, send=client_send(c.client), key_file=kf, folder=folder)
    assert code == 2 and "answered 404: Release notes are not switched on" in text


def test_publish_refuses_a_file_that_is_not_a_note(tmp_path, folder):
    kf = keyfile(tmp_path, CENTRAL_PUBLISH_KEY_ASSOCIATION="k")
    code, text = go(["--target", "association", "--publish", "release-notes/README.md"],
                    send=lambda *a: pytest.fail("no request"), key_file=kf, folder=folder)
    assert code == 2 and "Not a release note" in text


# --- against a fake central system over real HTTP --------------------------------------------


class FakeCentral(BaseHTTPRequestHandler):
    seen: list = []
    notes: dict = {}

    def log_message(self, *a):
        pass

    def _answer(self, status, body):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _ok(self):
        self.seen.append((self.command, self.path, self.headers.get("Authorization")))
        if self.headers.get("Authorization") != "Bearer sekrit-key":
            self._answer(401, {"detail": "wrong key"})
            return False
        return True

    def do_GET(self):
        if self._ok():
            self._answer(200, {"notes": list(self.notes.values())})

    def do_POST(self):
        if self._ok():
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.seen.append(body)
            self.notes[(body["weekStart"], body["kind"])] = body
            self._answer(200, {"result": "new", "note": body})


def test_the_urllib_path_sends_the_key_and_the_note(tmp_path, folder):
    FakeCentral.seen, FakeCentral.notes = [], {}
    server = HTTPServer(("127.0.0.1", 0), FakeCentral)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_port}"
        kf = keyfile(tmp_path, CENTRAL_PUBLISH_KEY_ASSOCIATION="sekrit-key")
        code, text = go(["--target", "association", "--url", url, "--apply"], key_file=kf, folder=folder)
        assert code == 0, text
        assert FakeCentral.seen[0] == ("GET", "/central/api/release-notes", "Bearer sekrit-key")
        posted = [s for s in FakeCentral.seen if isinstance(s, dict)]
        assert [(p["weekStart"], p["weekEnd"], p["kind"], p["revision"]) for p in posted] == [
            ("2026-12-07", "2026-12-13", "executive", "0.3"),
            ("2026-12-07", "2026-12-13", "technical", "0.2")]
        assert posted[1]["markdown"] == TECH and posted[0]["title"].startswith("Executive release note")
        assert "sekrit-key" not in text
        code, text = go(["--target", "association", "--url", url], key_file=kf, folder=folder)
        assert code == 0 and text.count("  same     ") == 2
    finally:
        server.shutdown()
