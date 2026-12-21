"""Release notes in Help, the chapter's side (prds/132-release-notes-plan.md,
task 3; rulings RN1 to RN3, RN6): who reads which note, the sentences when
the notes cannot be read here, the ten-minute list, the Markdown renderer,
the week's name in the member's date format (UI-32), and the switch."""

from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from central import contract, release_notes
from central import store as central_store
from core.config import get_settings
from core.note_render import TAGS, nodes, render, strip_change_log
from reporting import notes
from reporting import service as reporting
from reporting import store as link_store_mod
from tests.test_central_release_notes import MemoryReleaseNoteStore
from tests.test_central_reports import _clear  # noqa: F401  (fixture)
from tests.test_central_signin import World

ROOT = Path(__file__).resolve().parents[1]
HEADER_JS = ROOT / "frontend" / "shared" / "header.js"
FORMAT_JS = ROOT / "frontend" / "shared" / "format.js"

MEMBER = {"userId": "u-pat", "userName": "pat", "name": "Pat Member", "isAdmin": False,
          "teams": ["Mentor Team"], "roles": [], "token": "t"}
SYSTEM = {"userId": "u-sam", "userName": "sam", "name": "Sam System", "isAdmin": False,
          "teams": ["Mentor Team", "System Management Team"], "roles": [], "token": "t"}
ADMIN = {"userId": "u-ada", "userName": "ada", "name": "Ada Admin", "isAdmin": True,
         "teams": [], "roles": [], "token": "t"}

NOTE_MD = """# Executive release note: week of 12-07-26 to 12-13-26

Last Updated: 12-18-26 23:41 · Revision 0.3

## What your chapter needs to do

- Staff: read **this**.

| Version | What |
|---|---|
| v0.400.0 | A <b>table</b> |

## Change log

| Rev | Date | Change |
|---|---|---|
| 0.3 | 12-18-26 | SECRET-CHANGE-LOG |
"""


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def _fresh():
    notes.clear_cache()
    yield
    notes.clear_cache()
    central_store.use_release_notes(None)
    link_store_mod.use(None)


class Chapter(World):
    """One central system holding release notes, one enrolled chapter."""

    def __init__(self, monkeypatch, central_on=True):
        monkeypatch.setenv("CENTRAL_RELEASE_NOTES", "true" if central_on else "false")
        self.monkeypatch = monkeypatch
        self.store = MemoryReleaseNoteStore()
        central_store.use_release_notes(self.store)
        super().__init__(monkeypatch)
        link_store_mod.use(self.link)
        self.user = MEMBER
        for k, v in {"CENTRAL_REPORTING": "true", "CENTRAL_SERVICES_URL": "https://central.example.org",
                     "APP_ENCRYPTION_KEY": self.settings().app_encryption_key,
                     "RELEASE_NOTES": "true"}.items():
            monkeypatch.setenv(k, v)
        get_settings.cache_clear()
        monkeypatch.setattr("reporting.router.current_user", lambda request, key=None: self.user)
        real = reporting._post
        self.calls = 0

        async def _post(url, settings, token="", body=None, transport=None):
            if url.endswith("/release-notes"):
                self.calls += 1
            return await real(url, settings, token=token, body=body, transport=transport or self.transport)

        monkeypatch.setattr("reporting.service._post", _post)
        self.client = TestClient(self.app, base_url="https://testserver")

    def publish(self, start, kind, markdown=NOTE_MD, title=None):
        end = (datetime.fromisoformat(start) + timedelta(days=6)).date().isoformat()
        out = run(release_notes.publish(self.store, self.people, {
            "weekStart": start, "weekEnd": end, "kind": kind, "revision": "0.3",
            "title": title or f"{kind.title()} release note, {start}", "markdown": markdown}))
        return out["note"]["id"]

    def as_(self, user):
        self.user = user
        return self.client

    def switch(self, key, value):
        self.monkeypatch.setenv(key, value)
        get_settings.cache_clear()


def _two_weeks(c):
    return {(s, k): c.publish(s, k) for s in ("2026-11-30", "2026-12-07") for k in ("executive", "technical")}


# --- who reads which note (RN2, RN3) -------------------------------------------------------------


def test_a_member_reads_only_the_executive_notes_and_a_technical_id_is_missing(monkeypatch):
    c = Chapter(monkeypatch)
    ids = _two_weeks(c)
    r = c.as_(MEMBER).get("/reporting/api/release-notes")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["state"] == "ready" and body["technical"] is False
    assert [w["weekStart"] for w in body["weeks"]] == ["2026-12-07", "2026-11-30"]
    for w in body["weeks"]:
        assert w["executive"]["id"] == ids[(w["weekStart"], "executive")]
        assert w["technical"] is None
    assert "SECRET" not in r.text and "markdown" not in r.text
    # A technical note's id answers in the same words as an unknown id.
    tech = c.client.get(f"/reporting/api/release-notes/{ids[('2026-12-07', 'technical')]}")
    gone = c.client.get("/reporting/api/release-notes/no-such-note")
    assert tech.status_code == gone.status_code == 404
    assert tech.json() == gone.json() == {"detail": notes.NOT_FOUND}
    ok = c.client.get(f"/reporting/api/release-notes/{ids[('2026-12-07', 'executive')]}")
    assert ok.status_code == 200 and ok.json()["note"]["kind"] == "executive"


@pytest.mark.parametrize("user", [SYSTEM, ADMIN], ids=["system-management-team", "crm-administrator"])
def test_the_system_management_team_and_an_administrator_read_both(monkeypatch, user):
    c = Chapter(monkeypatch)
    ids = _two_weeks(c)
    body = c.as_(user).get("/reporting/api/release-notes").json()
    assert body["technical"] is True
    for w in body["weeks"]:
        assert w["executive"]["id"] == ids[(w["weekStart"], "executive")]
        assert w["technical"]["id"] == ids[(w["weekStart"], "technical")]
    r = c.client.get(f"/reporting/api/release-notes/{ids[('2026-12-07', 'technical')]}")
    assert r.status_code == 200 and r.json()["note"]["kind"] == "technical"


def test_the_gate_is_the_system_management_setting(monkeypatch):
    c = Chapter(monkeypatch)
    _two_weeks(c)
    c.switch("SYSTEM_MANAGEMENT_ALLOWED_TEAMS", "Mentor Team")
    assert c.as_(MEMBER).get("/reporting/api/release-notes").json()["technical"] is True


def test_a_week_with_only_a_technical_note_is_not_listed_for_a_member(monkeypatch):
    c = Chapter(monkeypatch)
    c.publish("2026-12-14", "technical")
    assert c.as_(MEMBER).get("/reporting/api/release-notes").json()["weeks"] == []
    [w] = c.as_(SYSTEM).get("/reporting/api/release-notes").json()["weeks"]
    assert w["executive"] is None and w["technical"]


def test_a_note_is_drawn_without_its_title_and_change_log(monkeypatch):
    c = Chapter(monkeypatch)
    nid = c.publish("2026-12-07", "executive")
    note = c.as_(MEMBER).get(f"/reporting/api/release-notes/{nid}").json()["note"]
    assert note["title"] == "Executive release note, 2026-12-07" and note["revision"] == "0.3"
    assert note["weekStart"] == "2026-12-07" and note["weekEnd"] == "2026-12-13"
    assert "html" not in note  # a tree, built node by node on the page
    html = _html(note["body"])
    assert html.startswith("<p>Last Updated: 12-18-26 23:41 · Revision 0.3</p>")  # the revision line on top
    assert "Executive release note: week of" not in html  # the pop-up's title carries it
    assert "Change log" not in html and "SECRET-CHANGE-LOG" not in html
    assert "<table>" in html and "A &lt;b&gt;table&lt;/b&gt;" in html and "<strong>this</strong>" in html


def _html(items) -> str:
    """The tree back as markup, for reading in a test."""
    from html import escape

    out = []
    for n in items:
        if isinstance(n, str):
            out.append(escape(n, quote=False))
        else:
            assert n[0] in TAGS, n[0]
            out.append(f"<{n[0]}>{_html(n[1])}</{n[0]}>")
    return "".join(out)


def test_the_tree_holds_only_the_renderers_tags_and_matches_its_html():
    md = "# T\n\nLast Updated · Revision 0.1\n\n## A <i>b</i>\n\n- `x<y>`\n\n| a |\n|---|\n| **b** |\n\n```\nline 1\n  line 2\n```\n"
    tree = nodes(md)
    assert _html(tree).startswith("<p>Last Updated · Revision 0.1</p><h4>A &lt;i&gt;b&lt;/i&gt;</h4>")
    assert ["ul", [["li", [["code", ["x<y>"]]]]]] in tree
    assert ["h4", ["A <i>b</i>"]] in tree  # the text, never an element
    assert ["pre", [["code", ["line 1\n  line 2"]]]] in tree


# --- when the notes cannot be read here (UI-29) ----------------------------------------------------


def test_a_chapter_not_connected_gets_the_sentence(monkeypatch):
    c = Chapter(monkeypatch)
    c.link.row["token"] = ""
    body = c.as_(MEMBER).get("/reporting/api/release-notes").json()
    assert body == {"state": "unconnected", "words": notes.UNCONNECTED, "weeks": [], "technical": False}
    assert notes.UNCONNECTED == ("Release notes come from the network's central services, which this chapter "
                                 "is not connected to. Ask your chapter's administrator.")
    c.switch("CENTRAL_REPORTING", "false")
    assert c.client.get("/reporting/api/release-notes").json()["state"] == "unconnected"


def test_an_older_central_system_gets_the_sentence_and_is_never_asked(monkeypatch):
    c = Chapter(monkeypatch)
    c.publish("2026-12-07", "executive")
    c.link.row["central_api_version"] = "1.5"
    body = c.as_(MEMBER).get("/reporting/api/release-notes").json()
    assert body["state"] == "older" and body["words"] == notes.OLDER and c.calls == 0
    r = c.client.get("/reporting/api/release-notes/anything")
    assert r.status_code == 409 and r.json()["detail"] == notes.OLDER


def test_a_central_system_with_release_notes_off_reads_as_older(monkeypatch):
    c = Chapter(monkeypatch, central_on=False)
    body = c.as_(MEMBER).get("/reporting/api/release-notes").json()
    assert body["state"] == "older" and c.calls == 1


def test_a_failed_read_is_503_in_words_and_never_kept(monkeypatch):
    c = Chapter(monkeypatch)
    c.publish("2026-12-07", "executive")

    class Down(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            raise httpx.ConnectError("down")

    up = c.transport
    c.transport = Down()
    r = c.as_(MEMBER).get("/reporting/api/release-notes")
    assert r.status_code == 503 and r.json()["detail"] == "Release notes could not load."
    c.transport = up
    assert c.client.get("/reporting/api/release-notes").json()["state"] == "ready"


# --- the ten-minute list (build choice 5) -------------------------------------------------------


def test_the_list_is_kept_ten_minutes(monkeypatch):
    c = Chapter(monkeypatch)
    c.publish("2026-12-07", "executive")
    s = c.settings(release_notes=True)
    first = run(notes.fetch(s, c.link, transport=c.transport, now=1000.0))
    c.publish("2026-12-14", "executive")
    assert run(notes.fetch(s, c.link, transport=c.transport, now=1000.0 + 599)) == first
    assert c.calls == 1
    later = run(notes.fetch(s, c.link, transport=c.transport, now=1000.0 + 600))
    assert len(later) == 2 and c.calls == 2


# --- the switch ----------------------------------------------------------------------------------


def test_off_both_endpoints_answer_404_and_the_setting_is_registered(monkeypatch):
    c = Chapter(monkeypatch)
    nid = c.publish("2026-12-07", "executive")
    c.switch("RELEASE_NOTES", "false")
    assert c.as_(ADMIN).get("/reporting/api/release-notes").status_code == 404
    assert c.client.get(f"/reporting/api/release-notes/{nid}").status_code == 404
    c.user = None
    c.switch("RELEASE_NOTES", "true")
    assert c.client.get("/reporting/api/release-notes").status_code == 401

    from core.config import Settings
    from core.settings_areas import AREAS
    from core.settings_registry import BY_KEY

    assert Settings.model_fields["release_notes"].default is False
    assert BY_KEY["release_notes"].kind == "bool" and not BY_KEY["release_notes"].restart
    assert [h.title for a in AREAS for h in a.headings if "release_notes" in h.keys] == ["Central services"]
    fixture = (ROOT / "tests" / "fixtures" / "setup_payload_before_integrations.json").read_text()
    assert '"key": "release_notes"' in fixture


def test_the_endpoint_used_is_the_contracts_release_notes_at_1_6():
    assert contract.ENDPOINTS["release_notes"]["since"] == "1.6"
    assert notes.state(get_settings(), None) == "unconnected"


# --- the renderer (build choice 2) ---------------------------------------------------------------


def test_the_renderer_escapes_everything_outside_its_marks():
    html = render("# Title\n\nA <script>alert(1)</script> [link](javascript:x) ![i](y.png) "
                  "**bold** *italic* `<code>` snake_case_name & more\n", drop_title=True)
    assert "<script>" not in html and "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<a " not in html and "<img" not in html and "[link](javascript:x)" in html
    assert "<strong>bold</strong>" in html and "<em>italic</em>" in html
    assert "<code>&lt;code&gt;</code>" in html and "snake_case_name" in html and "&amp; more" in html
    assert "Title" not in html


def test_the_renderer_draws_tables_lists_and_headings():
    html = render("## Versions\n\n| A | B \\| C |\n|---|:---:|\n| `x` | **y** |\n| z |\n\n"
                  "- one\n  - nested\n  continued\n- two\n\n1. first\n2. second\n\n### Monday\n\nText\nwraps.",
                  drop_title=False)
    assert "<h4>Versions</h4>" in html and "<h5>Monday</h5>" in html
    assert ("<table><thead><tr><th>A</th><th>B | C</th></tr></thead><tbody><tr><td><code>x</code></td>"
            "<td><strong>y</strong></td></tr><tr><td>z</td><td></td></tr></tbody></table>") in html
    assert "<ul><li>one<ul><li>nested continued</li></ul></li><li>two</li></ul>" in html
    assert "<ol><li>first</li><li>second</li></ol>" in html
    assert "<p>Text wraps.</p>" in html


def test_the_change_log_is_left_off_down_to_the_next_heading_of_its_level():
    md = "# T\n\n## A\n\nkept\n\n## Change log\n\n| r |\n|---|\n| gone |\n\n### Inside\n\ngone too\n\n## After\n\nkept too\n"
    out = strip_change_log(md)
    assert "gone" not in out and "kept" in out and "kept too" in out and "Change log" not in out
    assert "gone" in render(md, drop_change_log=False)


def test_every_drafted_note_renders_without_its_change_log():
    for path in sorted((ROOT / "release-notes").glob("2026-*.md")):
        html = render(path.read_text())
        assert html.startswith("<p>Last Updated:"), path.name
        assert "Change log" not in html and "<script" not in html, path.name


# --- Help (header.js, UI-30, UI-32) ----------------------------------------------------------------


def _week_words(choice: str, start: str, end: str) -> str:
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    js = HEADER_JS.read_text()
    begin = js.index("  function weekWords(")
    stop = js.index("\n  }\n", begin) + 4
    script = (f"require({json.dumps(str(FORMAT_JS))});\n"
              f"globalThis.window = globalThis;\nwindow.CBMFormat.setChoice({json.dumps(choice)});\n"
              f"{js[begin:stop]}\nconsole.log(JSON.stringify(weekWords({json.dumps(start)}, {json.dumps(end)})));")
    res = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr[-2000:]
    return json.loads(res.stdout.strip().splitlines()[-1])


def test_a_week_is_named_by_its_dates_in_the_members_format():
    assert _week_words("short", "2026-12-07", "2026-12-13") == "Week of Dec 7 to Dec 13, 2026"
    assert _week_words("short", "2026-12-28", "2027-01-03") == "Week of Dec 28, 2026 to Jan 3, 2027"
    assert _week_words("numeric", "2026-12-07", "2026-12-13") == "Week of 12/07/2026 to 12/13/2026"
    assert _week_words("iso", "2026-12-07", "2026-12-13") == "Week of 2026-12-07 to 2026-12-13"


def test_help_draws_release_notes_below_whats_new_and_leaves_it_out_on_404():
    js = HEADER_JS.read_text()
    assert js.index('section("What\'s new")') < js.index("releaseNotes(body)")
    assert 'section("Release notes")' in js and '"/reporting/api/release-notes"' in js
    fn = js[js.index("  function releaseNotes("):js.index("  function openNote(")]
    assert "r.status === 404" in fn and "sec.remove()" in fn
    assert '"Release notes could not load."' in fn and '"Try again"' in fn
    assert '"Technical note"' in fn and '"Executive note"' in fn
    note = js[js.index("  function openNote("):js.index("  // --- Help completed")]
    assert '"Back to Help"' in note and 'close: "Close"' in note and "fromHelp" in fn
    # What's new is unchanged (RN6): the same file, the same first eight.
    assert 'realFetch("/shared/whats-new.json"' in js and ".slice(0, 8)" in js
