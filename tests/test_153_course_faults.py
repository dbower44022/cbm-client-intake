"""Four faults seen on the Association's system on 12-22-26 (#153).

1. The contribution form's labels were not tied to their boxes, nor were the
   grant, deliverable and add-a-funder forms' (UI-34).
2. A contact's Other Actions menu opened past the bottom of the window. Every
   menu is now placed by the shared ``frontend/shared/dropmenu.js``.
3. No contribution, grant or deliverable save was in the action history, so a
   funder's History tab never showed one (ruling Q5.4).

The browser tests drive the real scripts in headless Chromium and skip when
Playwright's browser is not installed (``uv run playwright install chromium``).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core import action_log, history
from core.app import create_app
from core.config import get_settings
from forms import info_request
from tests.test_datetime_half_filled import _chromium_ready

ROOT = Path(__file__).resolve().parent.parent
APP_JS = (ROOT / "sessions/frontend/app.js").read_text()
DROP_JS = (ROOT / "frontend/shared/dropmenu.js").read_text()


def _js_function(src: str, name: str) -> str:
    start = src.index(f"function {name}(")
    depth = 0
    for i in range(src.index("{", start), len(src)):
        depth += {"{": 1, "}": -1}.get(src[i], 0)
        if not depth:
            return src[start:i + 1]
    raise AssertionError(name)


# --- 1. labels ----------------------------------------------------------------

@pytest.mark.parametrize("builder", ["ctbField", "grtField", "qaddField", "buildField", "detailsEditField"])
def test_every_field_builder_ties_its_label(builder):
    assert "tieLabel(label," in _js_function(APP_JS, builder)


@pytest.fixture(scope="module")
def browser():
    if not _chromium_ready():
        pytest.skip("Playwright's Chromium is not installed")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def test_a_contribution_field_is_found_by_its_label(browser):
    page = browser.new_page()
    page.set_content("<form id='f'></form>")
    code = "\n".join(_js_function(APP_JS, n) for n in ("tieLabel", "ctbCheckWrap", "ctbField", "grtField"))
    page.evaluate("""(code) => {
      const run = new Function("var fieldLabelSeq = 0;"
        + "var ctb = {required:['status'], options:{status:['Received']}, fieldEls:{}};"
        + code + ";return {ctbField, grtField, ctb};")();
      const f = document.getElementById("f");
      [["name","Contribution","varchar"],["status","Status","enum"],["amount","Amount","currency"],
       ["receivedDate","Received date","date"],["description","Description","text"],
       ["notes","Notes","wysiwyg"],["acknowledgmentSent","Acknowledgment sent","bool"]].forEach(
        ([name, label, type]) => f.appendChild(run.ctbField({name, label, type}, null)));
      f.appendChild(run.grtField({fieldEls:{}, required:[], options:{}},
                                 {name:"periodStart", label:"Period start", type:"date"}, null));
    }""", code)
    for label in ("Contribution", "Status", "Amount", "Received date", "Description", "Notes",
                  "Acknowledgment sent", "Period start"):
        assert page.get_by_label(label).count() == 1, label
    page.close()


# --- 2. menus -------------------------------------------------------------------

PAGE = """<!doctype html><html><body style="margin:0;height:3000px">
<div class="cbm-hdr" style="position:sticky;top:0;height:50px;background:#eee;z-index:50"></div>
<style>.m{position:absolute;top:100%;left:0;width:200px;background:#fff;z-index:20}
.m button{display:block;width:100%;height:40px}[hidden]{display:none!important}</style>
<div id="box" style="position:absolute"><div id="wrap" style="position:relative;display:inline-block">
<button id="b" aria-haspopup="menu" style="width:100px;height:36px">Other Actions</button>
<div id="m" class="m" role="menu" hidden><button>One</button><button>Two</button><button>Three</button></div>
</div></div></body></html>"""

STATE = """() => { const r = m.getBoundingClientRect(), b = document.getElementById("b").getBoundingClientRect();
  return {top: r.top, bottom: r.bottom, left: r.left, right: r.right, over: r.bottom <= b.top, under: r.top >= b.bottom,
    seen: [...m.children].map(x => { const q = x.getBoundingClientRect();
      return document.elementFromPoint((q.left + q.right) / 2, (q.top + q.bottom) / 2) === x; })}; }"""


def _open(browser, *, top, left, width=1440, height=900, zoom=1, box=""):
    """A page's own menu, opened by the page's own listener, which stops the event."""
    page = browser.new_page(viewport={"width": width, "height": height})
    page.set_content(PAGE)
    page.evaluate(DROP_JS)
    page.evaluate("""([top, left, zoom, box]) => {
      document.documentElement.style.zoom = zoom;
      const e = document.getElementById("box");
      e.style.cssText += ";top:" + top / zoom + "px;left:" + left / zoom + "px;" + box;
      document.getElementById("b").addEventListener("click", ev => { ev.stopPropagation(); m.hidden = !m.hidden; });
    }""", [top, left, zoom, box])
    page.click("#b")
    page.wait_for_timeout(80)
    return page, page.evaluate(STATE)


@pytest.mark.parametrize("width,height", [(1440, 900), (420, 700)])
@pytest.mark.parametrize("zoom", [1, 1.25])
def test_a_menu_at_the_bottom_right_corner_is_all_in_the_window(browser, width, height, zoom):
    page, s = _open(browser, top=height - 60, left=width - 130, width=width, height=height, zoom=zoom)
    assert s["over"] and s["top"] >= 50 and s["left"] >= 0 and s["right"] <= width
    assert s["seen"] == [True, True, True]
    page.close()


def test_a_menu_with_room_stays_under_its_button(browser):
    page, s = _open(browser, top=200, left=300)
    assert s["under"] and s["left"] == 300 and page.evaluate("m.style.transform") == ""
    page.close()


def test_a_box_that_scrolls_does_not_cut_the_menu_off(browser):
    page, s = _open(browser, top=820, left=300, box="overflow:auto;width:400px;height:60px")
    assert s["seen"] == [True, True, True]
    page.close()


def test_a_menu_taller_than_the_window_scrolls_inside_itself(browser):
    page, s = _open(browser, top=70, left=20, height=150)
    assert s["top"] >= 50 and s["bottom"] <= 150 and page.evaluate("m.style.overflowY") == "auto"
    page.evaluate("m.lastElementChild.focus()")           # the keyboard reaches the last item
    page.keyboard.press("ArrowDown")
    page.wait_for_timeout(80)
    assert page.evaluate("m.scrollTop") > 0 and page.evaluate(STATE)["seen"][2]
    page.close()


def test_the_shared_drop_down_opens_upward_and_moves_by_keyboard(browser):
    page = browser.new_page(viewport={"width": 800, "height": 500})
    page.set_content("<body style='margin:0;height:2000px'><div id='h' style='position:absolute;top:450px;right:0'></div>")
    page.evaluate(DROP_JS)
    page.evaluate("""() => { const d = CBMDropMenu.shell("Options", "o"); d.wrap.style.position = "relative";
      d.menu.style.cssText = "position:absolute;top:100%;left:0;width:200px";
      ["A", "B", "C"].forEach(x => CBMDropMenu.item(d, x, () => {}));
      document.getElementById("h").appendChild(d.wrap); }""")
    page.focus("button")
    page.keyboard.press("Enter")
    r = page.evaluate("(() => { const r = o.getBoundingClientRect(); return [r.bottom, r.right, scrollY]; })()")
    assert r[0] <= 500 and r[1] <= 800 and r[2] == 0       # in the window, and the page did not jump
    page.keyboard.press("ArrowDown")
    assert page.evaluate("document.activeElement.textContent") == "B"
    page.keyboard.press("Escape")
    assert page.evaluate("o.hidden && document.activeElement.getAttribute('aria-controls') === 'o'")
    page.close()


def test_row_menus_are_placed_by_the_shared_script():
    assert "window.CBMDropMenu.under(btn, list)" in _js_function(APP_JS, "uiMenuButton")
    assert "root.CBMDropMenu.under(b, list)" in (ROOT / "frontend/shared/contact-details.js").read_text()


def test_every_page_with_a_menu_loads_the_shared_script():
    """A page that draws a menu, or loads the contact lists that draw one."""
    missing = []
    for html in ROOT.glob("*/frontend/**/*.html"):
        text = html.read_text()
        scripts = [html.parent / s for s in re.findall(r'<script src="([\w./-]+\.js)"', text) if not s.startswith("/")]
        own = text + "".join(s.read_text() for s in scripts if s.exists())
        if re.search(r'role="menu"|"role", "menu"|role: "menu"|data-cbm-menu|contact-details\.js', own):
            if "/shared/dropmenu.js" not in text:
                missing.append(str(html.relative_to(ROOT)))
    assert not missing


# --- 3. the money saves in the action history ---------------------------------------

USER = {"userId": "u1", "userName": "sally.sponsor", "name": "Sally Sponsor", "isAdmin": False,
        "teams": ["Sponsor Management Team"], "roles": []}


class Crm:
    def __init__(self):
        fields = lambda *names: {n: {"type": "varchar"} for n in names}  # noqa: E731
        self.meta = {"entityDefs.CGrant.fields": fields("name", "awardAmount", "grantStatus"),
                     "entityDefs.CGrantDeliverable.fields": fields("name", "currentValue")}
        self.records = {
            ("CSponsorProfile", "S1"): {"name": "Harrowgate Family Trust"},
            ("CContribution", "c1"): {"name": "Spring gift", "amount": 100, "status": "Pledged",
                                      "sponsorProfileId": "S1"},
            ("CGrant", "g1"): {"name": "2026 grant", "awardAmount": 5000, "sponsorProfileId": "S1"},
            ("CGrantDeliverable", "d1"): {"name": "10 seminars", "currentValue": 1, "grantId": "g1"},
        }

    async def get(self, entity, record_id, select=None):
        return dict(self.records[(entity, record_id)], id=record_id)

    async def list_related(self, *a, **kw):
        return {"list": []}

    async def create(self, entity, payload):
        self.records[(entity, "new")] = dict(payload)
        return {"id": "new"}

    async def update(self, entity, record_id, payload):
        self.records[(entity, record_id)].update(payload)
        return {"id": record_id}

    async def metadata(self, key):
        return self.meta.get(key) or {}


@pytest.fixture
def funder(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("GRANTS_ENABLED", "true")
    get_settings.cache_clear()
    crm, rows = Crm(), []

    async def log_action(**kw):
        rows.append(kw)
        return True

    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: USER)
    monkeypatch.setattr("sessions.router.client_for", lambda settings, user: crm)
    monkeypatch.setattr(action_log, "log_action", log_action)
    with TestClient(create_app([info_request.SPEC])) as c:
        yield c, rows, crm
    get_settings.cache_clear()


API = "/sponsorsessions/api"


def _saved(res):
    assert res.status_code == 200, res.text


def test_a_contribution_edit_is_recorded_on_the_funder_with_old_and_new_values(funder):
    c, rows, _ = funder
    _saved(c.put(f"{API}/contributions/c1", json={"changes": {"amount": 250, "status": "Pledged"}}))
    (row,) = rows
    assert (row["parent_type"], row["parent_id"]) == ("CSponsorProfile", "S1")
    assert row["action"] == action_log.ACT_CONTRIBUTION_EDITED and row["actor_name"] == "Sally Sponsor"
    assert row["app"] == "Funder Management" and row["category"] == action_log.CAT_CONTRIBUTION
    assert row["details"]["fields"] == {"amount": {"from": 100, "to": 250}}
    assert row["summary"] == "Contribution changed: Spring gift (Amount)."
    # And the History tab shows it, with both values.
    line = history._app_line({"actorName": row["actor_name"], "summary": row["summary"],
                              "details": row["details"]}, {})
    assert line["changes"][0]["from"] == "100" and line["changes"][0]["to"] == "250"


def test_cancelling_a_contribution_says_so(funder):
    c, rows, _ = funder
    _saved(c.put(f"{API}/contributions/c1", json={"changes": {"status": "Cancelled"}}))
    assert rows[0]["action"] == action_log.ACT_CONTRIBUTION_CANCELLED
    assert rows[0]["summary"] == "Contribution cancelled: Spring gift."
    assert rows[0]["details"]["fields"] == {"status": {"from": "Pledged", "to": "Cancelled"}}


def test_a_new_contribution_is_recorded_and_an_unchanged_save_is_not(funder):
    c, rows, _ = funder
    _saved(c.post(f"{API}/records/S1/contributions",
                  json={"changes": {"name": "Autumn gift", "amount": 75, "designation": ""}}))
    assert rows[0]["action"] == action_log.ACT_CONTRIBUTION_RECORDED and rows[0]["parent_id"] == "S1"
    assert rows[0]["details"]["fields"] == {"name": {"to": "Autumn gift"}, "amount": {"to": 75}}
    _saved(c.put(f"{API}/contributions/c1", json={"changes": {"amount": 100}}))
    assert len(rows) == 1


def test_grants_and_deliverables_are_recorded_on_the_funder_too(funder):
    c, rows, _ = funder
    _saved(c.post(f"{API}/records/S1/grants", json={"changes": {"name": "2027 grant"}}))
    _saved(c.put(f"{API}/grants/g1", json={"changes": {"awardAmount": 6000}}))
    _saved(c.post(f"{API}/grants/g1/deliverables", json={"changes": {"name": "3 clinics"}}))
    _saved(c.put(f"{API}/deliverables/d1", json={"changes": {"currentValue": 4}}))
    assert [r["summary"] for r in rows] == [
        "Grant added: 2027 grant.", "Grant changed: 2026 grant (Award amount).",
        "Deliverable added: 3 clinics.", "Deliverable changed: 10 seminars (Progress to date)."]
    assert {(r["parent_type"], r["parent_id"]) for r in rows} == {("CSponsorProfile", "S1")}
    assert rows[3]["details"]["fields"] == {"currentValue": {"from": 1, "to": 4}}


def test_a_refused_save_records_nothing(funder, monkeypatch):
    c, rows, crm = funder

    async def refuse(*a):
        from core.espo import EspoError
        raise EspoError("update failed: HTTP 403 forbidden")

    monkeypatch.setattr(crm, "update", refuse)
    assert c.put(f"{API}/contributions/c1", json={"changes": {"amount": 1}}).status_code >= 400
    assert rows == []
