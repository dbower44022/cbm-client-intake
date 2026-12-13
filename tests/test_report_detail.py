"""More in a defect report (OPEN-ITEMS #121; prds/central-services-plan.md
CS10, widened 12-13-26, Doug's option B): what the member did, which form,
the console, the request ids in the server's timing line, and what the last
10 requests sent and got back, secrets masked, behind REPORT_DETAIL."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from central import reports
from core.app import create_app
from forms import info_request
from reporting import delivery
from tests.test_central_reports import SHOT, Reports, _chapter_env, run  # noqa: F401 — fixtures
from tests.test_central_reports import _clear  # noqa: F401 — the autouse clean-up
from tests.test_central_signin import BASE, MARK

ROOT = Path(__file__).resolve().parent.parent

DETAIL = {
    "actions": [{"what": "Clicked", "detail": "Save session", "page": "/mentorsessions/", "at": "2026-12-13T18:00:00Z"}],
    "console": [{"level": "error", "message": "TypeError: x is undefined", "page": "/mentorsessions/"},
                {"level": "nonsense", "message": "kept as an error"}],
    "form": {"name": "Edit session", "changed": ["Next steps"], "field": "Next steps",
             "messages": ["Saved"], "junk": "dropped"},
    "pageAgeMs": 125000,
    "bodies": [{"id": "a1b2c3", "method": "PUT", "url": "/mentorsessions/api/sessions/1", "status": 200,
                "ms": 640, "sent": '{"nextSteps":"Call the bank","password":"hunter2"}',
                "received": '{"id":"1","nextSteps":null,"accessToken":"abc'}],
}


def _file(w, on=True, **body):
    values = {"kind": "problem", "title": "Next steps vanish", "happened": "Saved, then gone.",
              "urgency": "slows", "page": "/mentorsessions/", "app": "Client Management", "screenshot": SHOT}
    values.update(DETAIL)
    values.update(body)
    return run(delivery.capture(w.settings(report_detail=on), w.queue, MARK, values, browser="Firefox"))


def _context(w, saved):
    return json.loads(run(w.queue.get(saved["id"]))["payload"])["context"]


# --- the chapter keeps them only with the switch on ------------------------------------------


def test_switch_off_keeps_a_report_as_it_always_was(monkeypatch):
    w = Reports(monkeypatch)
    ctx = _context(w, _file(w, on=False))
    for k in ("actions", "console", "bodies", "form", "pageAgeMs", "bodiesNote"):
        assert k not in ctx


def test_switch_on_keeps_each_piece_cleaned_and_secrets_masked(monkeypatch):
    w = Reports(monkeypatch)
    ctx = _context(w, _file(w))
    assert ctx["actions"][0]["what"] == "Clicked" and ctx["actions"][0]["detail"] == "Save session"
    assert [c["level"] for c in ctx["console"]] == ["error", "error"]
    assert ctx["form"] == {"name": "Edit session", "field": "Next steps", "changed": ["Next steps"],
                           "messages": ["Saved"]}
    assert ctx["pageAgeMs"] == 125000
    [b] = ctx["bodies"]
    assert b["id"] == "a1b2c3" and b["status"] == 200 and b["ms"] == 640
    assert "hunter2" not in b["sent"] and '"password":"(hidden)"' in b["sent"] and "Call the bank" in b["sent"]
    # A value cut short is masked too.
    assert '"accessToken":"(hidden)"' in b["received"] and "abc" not in b["received"].split("accessToken")[1]


def test_left_out_bodies_are_named_as_left_out(monkeypatch):
    w = Reports(monkeypatch)
    values = dict(DETAIL)
    values.pop("bodies")
    saved = run(delivery.capture(w.settings(report_detail=True), w.queue, MARK,
                                 {"kind": "problem", "title": "T", "happened": "H", "urgency": "slows",
                                  "page": "/p", **values}))
    ctx = _context(w, saved)
    assert ctx["bodies"] == [] and "left out" in ctx["bodiesNote"]


def test_too_large_drops_the_bodies_first_and_keeps_the_words(monkeypatch):
    w = Reports(monkeypatch)
    monkeypatch.setattr(reports, "MAX_REPORT_BODY_BYTES", 2000)
    ctx = _context(w, _file(w))
    assert ctx["bodies"] == [] and "too large" in ctx["bodiesNote"]
    assert ctx["actions"] and ctx["form"]


def test_the_central_system_stores_and_shows_them(monkeypatch):
    w = Reports(monkeypatch)
    _file(w)
    assert w.deliver()["delivered"] == 1
    [stored] = run(w.reports.list())
    shown = reports.public_report(stored, {})
    assert shown["actions"] and shown["console"] and shown["form"]["name"] == "Edit session"
    assert shown["bodies"][0]["url"] == "/mentorsessions/api/sessions/1" and shown["pageAgeMs"] == 125000
    assert "hunter2" not in json.dumps(shown, default=str)


def test_cleaning_caps_every_list():
    many = [{"what": "Clicked", "detail": "x" * 500}] * 50
    assert len(reports.clean_actions(many)) == reports.MAX_ACTIONS
    assert len(reports.clean_actions(many)[0]["detail"]) == 120
    assert len(reports.clean_console([{"message": "m"}] * 50)) == reports.MAX_CONSOLE
    bodies = reports.clean_bodies([{"url": "/a", "sent": "s" * 20000}] * 30)
    assert len(bodies) == reports.MAX_BODIES and len(bodies[0]["sent"]) == reports.BODY_TEXT_MAX
    assert reports.clean_bodies("not a list") == [] and reports.clean_form(None) == {}
    assert reports.mask_secrets('{"monkey":"banana"}') == '{"monkey":"banana"}'


# --- Help is told the switch's state ----------------------------------------------------------


def test_state_names_the_switch(monkeypatch):
    w = Reports(monkeypatch)
    _chapter_env(monkeypatch)
    monkeypatch.setattr("reporting.router.current_user", lambda request, key=None: MARK)
    client = TestClient(w.app, base_url=BASE)
    assert client.get("/reporting/api/state").json()["detail"] is False
    monkeypatch.setenv("REPORT_DETAIL", "true")
    from core.config import get_settings

    get_settings.cache_clear()
    assert client.get("/reporting/api/state").json()["detail"] is True
    js = (ROOT / "frontend/shared/header.js").read_text()
    assert "reportDetail = !!st.detail" in js and "detail: reportDetail" in js


# --- the request id in the server's timing line -----------------------------------------------


def test_the_timing_line_carries_the_browsers_request_id(caplog):
    with TestClient(create_app([info_request.SPEC])) as c:
        with caplog.at_level(logging.INFO, logger="cbm_intake"):
            c.post("/api/info-request/intake", json={}, headers={"X-CBM-Request-Id": "a1b2c3d4e5f6"})
            c.post("/api/info-request/intake", json={}, headers={"X-CBM-Request-Id": "bad id; drop table"})
            c.post("/api/info-request/intake", json={})
    lines = [m for m in caplog.messages if m.startswith("timing POST /api/info-request/intake")]
    assert lines[0].endswith(" id=a1b2c3d4e5f6")
    assert lines[1].endswith(" id=badiddroptable")
    assert " id=" not in lines[2]


# --- the browser's side -------------------------------------------------------------------------


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_masks_secrets_and_cuts_long_bodies():
    js = (ROOT / "frontend/shared/busy.js").read_text()
    code = js[js.index("  var BODY_MAX ="):js.index("  function keepBody(")]
    script = ("var window = {};" + code + ";"
              "var out = {json: bodyText(JSON.stringify({user: 'a', password: 'p', nested: {apiKey: 'k', key: 'z'}})),"
              " long: bodyText('x'.repeat(9000)), pdf: bodyText('%PDF', 'application/pdf'), none: bodyText(null)};"
              "console.log(JSON.stringify(out));")
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert json.loads(out["json"]) == {"user": "a", "password": "(hidden)", "nested": {"apiKey": "(hidden)", "key": "(hidden)"}}
    assert out["long"].startswith("x" * 8000) and "cut at 8000 characters of 9000" in out["long"]
    assert out["pdf"] == "(application/pdf answer, not kept)" and out["none"] == ""


def test_bodies_stay_in_memory_never_in_browser_storage():
    js = (ROOT / "frontend/shared/busy.js").read_text()
    keep = js[js.index("  function keepBody("):js.index("  function recentBodies(")]
    assert "sessionStorage" not in keep and "localStorage" not in keep
    for name in ("recentBodies", "recentActions", "recentConsole", "lastField", "pageAgeMs"):
        assert f"window.CBMBusy.{name} = {name};" in js
    form = (ROOT / "frontend/shared/reportform.js").read_text()
    assert "Leave out what the page sent and received" in form and "if (!bodiesOut) body.bodies = bodies;" in form
