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
              "var out = {json: bodyText(JSON.stringify({user: 'a', password: 'p', nested: {apiKey: 'k', key: 'z9$Qw8#Lm2@Xc5'}})),"
              " long: bodyText('x'.repeat(9000)), pdf: bodyText('%PDF', 'application/pdf'), none: bodyText(null)};"
              "console.log(JSON.stringify(out));")
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    # "z9$Q…" is no name, so a field called key stays hidden.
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


# --- a field that only names something is shown; a secret is not (12-13-26, #121) --------------

NAMES = ["REPORT_DETAIL", "ESPO_BASE_URL", "S3_BUCKET", "grid.setup.settings", "ui.textSize",
         "event_hosting", "google", "setup.usedBy", "ORGANIZATION_ABBREVIATION"]
SECRETS = ["9f8a7b6c5d4e3f2a1b0c9d8e7f6a5b4c", "JBSWY3DPEHPK3PXP", "sk-live-51Hq8ZtL2eXampleKeyValue",
           "dop_v1_4f6e8a0c2b4d6f8a", "AbCdEfGhIjKlMnOpQrStUvWx", "p@ss w0rd!", "a1b2c3d4e5f6",
           "x" * 65]


def test_central_shows_a_name_under_key_and_hides_a_real_key():
    for name in NAMES:
        text = json.dumps({"key": name, "pref_key": name, "label": "More detail"}, separators=(",", ":"))
        assert reports.mask_secrets(text) == text, name
    for secret in SECRETS:
        text = json.dumps({"key": secret, "privateKey": secret, "label": "x"}, separators=(",", ":"))
        masked = reports.mask_secrets(text)
        assert secret not in masked and masked.count('"(hidden)"') == 2, secret
    # A name cut short by the 8,000-character limit cannot be told from a
    # secret cut short: hidden.
    assert reports.mask_secrets('{"key":"REPORT_DET') == '{"key":"(hidden)"'
    # The named secrets are hidden whatever their value looks like.
    for field in ("password", "apiKey", "api_key", "accessToken", "clientSecret", "Authorization"):
        assert reports.mask_secrets('{"%s":"REPORT_DETAIL"}' % field) == '{"%s":"(hidden)"}' % field


def test_central_hides_a_settings_value_where_it_was_sent():
    sent = '{"value":"hunter2-service-key","reason":"rotated"}'
    [b] = reports.clean_bodies([{"url": "/setup/api/settings/ESPO_API_KEY", "method": "PUT",
                                 "sent": sent, "received": '{"key":"ESPO_API_KEY","value":"\u2022\u2022\u2022"}'}])
    assert "hunter2" not in b["sent"] and '"value":"(hidden)"' in b["sent"] and "rotated" in b["sent"]
    assert '"key":"ESPO_API_KEY"' in b["received"]
    [w] = reports.clean_bodies([{"url": "/setup/api/integrations/zoom/wizard/answer",
                                 "sent": '{"screen":"secret","answer":"hunter2","value":"hunter3"}'}])
    assert "hunter" not in w["sent"]
    [p] = reports.clean_bodies([{"url": "/api/passwords/abc", "sent": '{"password":"hunter2","confirm":"hunter2"}'}])
    assert "hunter2" not in p["sent"]
    # Anywhere else a field called value is ordinary data.
    [o] = reports.clean_bodies([{"url": "/api/portal/preferences/ui.textSize", "sent": '{"value":"large"}'}])
    assert o["sent"] == '{"value":"large"}'


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_shows_a_name_under_key_and_hides_a_real_key():
    js = (ROOT / "frontend/shared/busy.js").read_text()
    code = js[js.index("  var BODY_MAX ="):js.index("  function keepBody(")]
    script = ("var window = {};" + code + ";"
              "var NAMES = %s, SECRETS = %s;"
              "var out = {"
              " names: NAMES.map(function (n) { return JSON.parse(bodyText(JSON.stringify({key: n, pref_key: n}))); }),"
              " secrets: SECRETS.map(function (x) { return JSON.parse(bodyText(JSON.stringify({key: x, privateKey: x}))); }),"
              " other: JSON.parse(bodyText(JSON.stringify({key: 12345, monkey: 'banana', apiKey: 'REPORT_DETAIL'}))),"
              " setting: bodyText(JSON.stringify({value: 'hunter2', reason: 'rotated'}), '', '/setup/api/settings/ESPO_API_KEY'),"
              " wizard: bodyText(JSON.stringify({answer: 'hunter2', value: 'hunter3'}), '', '/setup/api/integrations/zoom/wizard/answer'),"
              " confirm: bodyText(JSON.stringify({password: 'hunter2', confirm: 'hunter2'}), '', '/api/passwords/abc'),"
              " pref: bodyText(JSON.stringify({value: 'large'}), '', '/api/portal/preferences/ui.textSize'),"
              " answer: bodyText(JSON.stringify({key: 'REPORT_DETAIL', value: 'true'}), 'application/json')};"
              "console.log(JSON.stringify(out));") % (json.dumps(NAMES), json.dumps(SECRETS))
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out["names"] == [{"key": n, "pref_key": n} for n in NAMES]
    assert out["secrets"] == [{"key": "(hidden)", "privateKey": "(hidden)"}] * len(SECRETS)
    assert out["other"] == {"key": "(hidden)", "monkey": "banana", "apiKey": "(hidden)"}
    assert json.loads(out["setting"]) == {"value": "(hidden)", "reason": "rotated"}
    assert json.loads(out["wizard"]) == {"answer": "(hidden)", "value": "(hidden)"}
    assert json.loads(out["confirm"]) == {"password": "(hidden)", "confirm": "(hidden)"}
    assert json.loads(out["pref"]) == {"value": "large"}
    # What a setting's save RECEIVED keeps the setting's name and its value
    # (the server never sends a secret's value back).
    assert json.loads(out["answer"]) == {"key": "REPORT_DETAIL", "value": "true"}


def test_the_page_and_central_judge_a_name_alike():
    for name in NAMES:
        assert reports.looks_like_name(name), name
    for secret in SECRETS:
        assert not reports.looks_like_name(secret), secret


# --- Help and the report form are not the member's form (12-13-26, #121) ------------------------


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_box_in_help_or_the_report_form_is_never_the_field_last_used():
    js = (ROOT / "frontend/shared/busy.js").read_text()
    code = js[js.index("  var OWN_UI ="):js.index('  document.addEventListener("focusin"')]
    script = ("""
      function node(cls, parent, noshot) {
        return { nodeType: 1, className: cls, parentNode: parent || null,
                 hasAttribute: function (a) { return !!noshot && a === "data-cbm-noshot"; } };
      }
    """ + code + """
      var body = node("cbm-ui-help", null);
      var helpBox = node("cbm-hdr__chatq", node("cbm-hdr__chatform", node("cbm-hdr__help", node("cbm-dlg__body", body))));
      var reportBox = node("cbm-rpt__input", node("cbm-rpt", node("cbm-dlg__body", node("cbm-dlg", body, true))));
      var headerBox = node("", node("cbm-hdr", body));
      var noshotBox = node("x", node("panel", body, true));
      var pageBox = node("su__filter", node("su__toolbar", body));
      var dialogBox = node("cbm-input", node("cbm-dlg__body", node("cbm-dlg", body)));
      var lookalike = node("cbm-hdrx cbm-rptile", body);
      var svg = { nodeType: 1, className: { baseVal: "cbm-hdr__icon" }, parentNode: pageBox, hasAttribute: function () { return false; } };
      console.log(JSON.stringify([helpBox, reportBox, headerBox, noshotBox, pageBox, dialogBox, lookalike, svg].map(ownUi)));
    """)
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out == [True, True, True, True, False, False, False, False]
    watch = js[js.index('  document.addEventListener("focusin"'):js.index('  window.addEventListener("offline"')]
    assert "if (ownUi(t)) return;" in watch


def test_the_report_never_names_help_or_itself_as_the_form():
    form = (ROOT / "frontend/shared/reportform.js").read_text()
    page_form = form[form.index("  function pageForm()"):form.index("    var msgs = [];")]
    assert '!d.querySelector(".cbm-hdr__help, .cbm-hdr__about, .cbm-hdr__chatq, .cbm-hdr__signin-lead, .cbm-rpt")' in page_form
    assert "|| own(c)) return;" in page_form
    # The names that rule relies on are the ones Help and the report form use.
    header = (ROOT / "frontend/shared/header.js").read_text()
    for cls in ("cbm-hdr__help", "cbm-hdr__about", "cbm-hdr__chatq", "cbm-hdr__signin-lead"):
        assert '"%s"' % cls in header, cls
    assert '"cbm-rpt"' in form


# --- typing: one line per box, by its label only (Doug's ruling 12-17-26, #122 b) ---------------


def _typing_run(cases_js: str) -> list:
    js = (ROOT / "frontend/shared/busy.js").read_text()
    secret = js[js.index("  var SECRET_KEY ="):js.index("  // A field called \"key\"")]
    own = js[js.index("  var OWN_UI ="):js.index('  document.addEventListener("focusin", function (e)')]
    typing = js[js.index("  var TYPED_TYPES ="):js.index('  document.addEventListener("focusin", function () { typedIn')]
    script = """
      var trail = [];
      function noteAction(what, detail) { trail.push([what, detail]); }
      var labels = {};
      var document = {
        getElementById: function (id) { return labels["#" + id] || null; },
        querySelector: function (sel) { var m = /for="([^"]+)"/.exec(sel); return m ? labels[m[1]] || null : null; }
      };
      var window = {};
      function text(v) { return { nodeType: 3, nodeValue: v, nextSibling: null }; }
      function kids(n, list) {
        n.firstChild = list[0] || null;
        for (var i = 0; i < list.length; i++) { list[i].nextSibling = list[i + 1] || null; list[i].parentNode = n; }
        return n;
      }
      function el(tag, attrs, parent) {
        var a = attrs || {};
        return { nodeType: 1, tagName: tag, type: a.type, name: a.name || "", id: a.id || "", value: a.value,
                 isContentEditable: !!a.editable, parentNode: parent || null, firstChild: null, nextSibling: null,
                 className: a.cls || "",
                 getAttribute: function (k) { return a[k] == null ? null : a[k]; },
                 hasAttribute: function (k) { return k === "data-cbm-noshot" && !!a.noshot; },
                 closest: function (sel) { for (var n = this.parentNode; n; n = n.parentNode) if (n.tagName === "LABEL") return n; return null; } };
      }
      function type(t, trusted) { noteTyping({ target: t, isTrusted: trusted !== false }); }
      function focus() { typedIn = null; }
    """ + secret + own + typing + cases_js + "console.log(JSON.stringify(trail));"
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_typing_adds_one_line_per_box_named_by_its_label_never_its_value():
    trail = _typing_run("""
      var body = el("BODY");
      labels["notes"] = kids(el("LABEL"), [text("Next   steps")]);
      var notes = el("TEXTAREA", { id: "notes", value: "Call the bank about the loan" }, body);
      type(notes); type(notes); type(notes);          // one line for the whole spell of typing
      focus(); type(notes);                           // back in the box later: a new line
      var wrap = el("LABEL", {}, body);
      var city = el("INPUT", { type: "text", value: "Lakewood" }, wrap);
      kids(wrap, [text("City "), city]);
      type(city);
      labels["#h1"] = kids(el("SPAN"), [text("Client")]);
      labels["#h2"] = kids(el("SPAN"), [text("email")]);
      var mail = el("INPUT", { type: "email", "aria-labelledby": "h1 h2", value: "jane@example.com" }, body);
      type(mail);
      type(el("INPUT", { type: "search", "aria-label": "Search mentors", value: "smith" }, body));
      type(el("INPUT", { placeholder: "ZIP code", value: "44107" }, body));   // no type: a text box
      type(el("INPUT", { type: "text", name: "companyName", id: "co", value: "Acme" }, body));
      var editor = el("DIV", { editable: true, "aria-label": "Session notes" }, body);
      type(el("P", { editable: true }, editor));
    """)
    assert trail == [
        ["Typed in", "Next steps"], ["Typed in", "Next steps"], ["Typed in", "City"],
        ["Typed in", "Client email"], ["Typed in", "Search mentors"], ["Typed in", "ZIP code"],
        ["Typed in", "a box with no label"],              # never its name or id
        ["Typed in", "Session notes"]]
    for value in ("Call the bank", "Lakewood", "jane@example.com", "smith", "44107", "Acme", "companyName"):
        assert value not in json.dumps(trail)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_password_or_secret_box_is_never_named_and_other_input_is_left_out():
    trail = _typing_run("""
      var body = el("BODY");
      type(el("INPUT", { type: "password", "aria-label": "Your sign-in", value: "hunter2" }, body));
      type(el("INPUT", { type: "text", autocomplete: "current-password", "aria-label": "Shown", value: "hunter2" }, body));
      type(el("INPUT", { type: "text", name: "new_password", "aria-label": "Shown", value: "hunter2" }, body));
      type(el("INPUT", { type: "text", id: "apiKey", "aria-label": "Key", value: "hunter2" }, body));
      type(el("INPUT", { type: "text", "aria-label": "Confirm password", value: "hunter2" }, body));
      type(el("INPUT", { type: "text", "aria-label": "Access key", value: "hunter2" }, body));
      type(el("INPUT", { type: "text", "aria-label": "Client secret", value: "hunter2" }, body));
      type(el("INPUT", { type: "checkbox", "aria-label": "Ticked" }, body));
      type(el("INPUT", { type: "file", "aria-label": "Upload" }, body));
      type(el("SELECT", { "aria-label": "Status" }, body));
      type(el("INPUT", { type: "text", "aria-label": "City" }, body), false);     // filled by a script
      var help = el("DIV", { cls: "cbm-hdr__help" }, body);
      type(el("TEXTAREA", { "aria-label": "Your question" }, help));              // Help's own box
      var report = el("DIV", { noshot: true }, body);
      type(el("TEXTAREA", { "aria-label": "What happened?" }, report));           // the report form
    """)
    assert trail == []


def test_typing_is_recorded_from_the_input_event_and_reads_no_value():
    js = (ROOT / "frontend/shared/busy.js").read_text()
    typing = js[js.index("  var TYPED_TYPES ="):js.index('  window.addEventListener("offline"')]
    assert 'document.addEventListener("input", noteTyping, true);' in typing
    # Nothing in the recorder reads what is in a box.
    for reads in (".value", "textContent", "innerText", "innerHTML"):
        assert reads not in typing, reads


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_summary_counts_a_search_box_and_never_names_its_words():
    """#122 (b), sitting of 12-19-26: a Search box holding "copper" read "What
    is filled in on the page: None". Its words travel as state.searches; the
    member's summary counts them with the other values, never naming them."""
    src = (ROOT / "frontend" / "shared" / "reportform.js").read_text()
    script = "var window = {}; var document = {};\n" + src + """
      var f = window.CBMReport.filledLine;
      console.log(JSON.stringify([
        f({}), f({ searches: ["copper"] }), f({ fields: [{ label: "Name", value: "x" }] }),
        f({ fields: [{}, {}], searches: ["a", "b"] })]));
    """
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out == ["None", "1 search, as shown on the page", "1 value, as shown on the page",
                   "2 values and 2 searches, as shown on the page"]
    assert "copper" not in "".join(out)
