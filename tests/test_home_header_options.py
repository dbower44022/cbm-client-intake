"""The home page's header bar and each panel's Options menu (Doug's rulings
of 12-13-26; UI-STANDARDS.md UI-30 and UI-38).

The page's own script, ``portal/frontend/home.js``, is run under node against
a small stand-in for the browser's document, so these tests press the real
menus and read what they offer."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from forms import info_request

ROOT = Path(__file__).resolve().parent.parent
HOME_JS = ROOT / "portal/frontend/home.js"
HOME_CSS = ROOT / "portal/frontend/home.css"
#: The drop-down every menu on the page is built by (shared with a grid's Options).
DROPMENU_JS = ROOT / "frontend/shared/dropmenu.js"

#: A stand-in for the document: enough for home.js to build its page.
DOM = r"""
function Node(tag) {
  this.tagName = String(tag).toUpperCase(); this.children = []; this.attrs = {}; this.dataset = {};
  this.style = {}; this.listeners = {}; this.hidden = false; this.className = ""; this.parentNode = null;
  this._text = "";
  var self = this;
  this.classList = {
    contains: function (c) { return self.className.split(/\s+/).indexOf(c) >= 0; },
    add: function (c) { if (!this.contains(c)) self.className = (self.className + " " + c).trim(); },
    remove: function (c) { self.className = self.className.split(/\s+/).filter(function (x) { return x !== c; }).join(" "); },
    toggle: function (c, on) { if (on === undefined) on = !this.contains(c); if (on) this.add(c); else this.remove(c); },
  };
}
Node.prototype.appendChild = function (c) {
  if (c.parentNode) c.parentNode.removeChild(c);
  c.parentNode = this; this.children.push(c); return c;
};
Node.prototype.removeChild = function (c) {
  this.children = this.children.filter(function (x) { return x !== c; }); c.parentNode = null; return c;
};
Node.prototype.insertBefore = function (c, ref) {
  if (c.parentNode) c.parentNode.removeChild(c);
  var at = this.children.indexOf(ref);
  c.parentNode = this;
  if (at < 0) this.children.push(c); else this.children.splice(at, 0, c);
  return c;
};
Node.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); if (k === "id") this.id = String(v); };
Node.prototype.getAttribute = function (k) { return k in this.attrs ? this.attrs[k] : null; };
Node.prototype.addEventListener = function (t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); };
Node.prototype.fire = function (t, ev) {
  ev = ev || {}; ev.target = ev.target || this;
  ev.preventDefault = function () {}; ev.stopPropagation = function () {};
  for (var n = this; n; n = n.parentNode) (n.listeners[t] || []).slice().forEach(function (f) { f(ev); });
};
Node.prototype.click = function () { this.fire("click", { detail: 1 }); };
Node.prototype.focus = function () { document.activeElement = this; };
Node.prototype.contains = function (n) { for (; n; n = n.parentNode) if (n === this) return true; return false; };
Node.prototype.closest = function (sel) { for (var n = this; n; n = n.parentNode) if (n.matches && n.matches(sel)) return n; return null; };
Node.prototype.matches = function (sel) {
  var self = this;
  return sel.split(",").some(function (one) {
    one = one.trim().split(/\s+/).pop();           // the last simple selector is enough here
    var m = one.match(/^([a-z0-9]*)((?:\.[\w-]+)*)(?:\[([\w-]+)="([^"]*)"\])?$/i);
    if (!m) return false;
    if (m[1] && m[1].toUpperCase() !== self.tagName) return false;
    if (m[2] && !m[2].split(".").filter(Boolean).every(function (c) { return self.classList.contains(c); })) return false;
    if (m[3]) {
      var v = m[3].indexOf("data-") === 0 ? self.dataset[m[3].slice(5)] : self.attrs[m[3]];
      if (v !== m[4]) return false;
    }
    return true;
  });
};
Node.prototype.querySelectorAll = function (sel) {
  var out = [];
  (function walk(n) { n.children.forEach(function (c) { if (c.matches(sel)) out.push(c); walk(c); }); })(this);
  return out;
};
Node.prototype.querySelector = function (sel) { return this.querySelectorAll(sel)[0] || null; };
Node.prototype.cloneNode = function () { var n = new Node(this.tagName); n.className = this.className; n._text = this.textContent; return n; };
Object.defineProperty(Node.prototype, "textContent", {
  get: function () { return this._text + this.children.map(function (c) { return c.textContent; }).join(""); },
  set: function (v) { this.children.forEach(function (c) { c.parentNode = null; }); this.children = []; this._text = String(v); },
});
Object.defineProperty(Node.prototype, "innerHTML", { set: function () { this.textContent = ""; } });
Object.defineProperty(Node.prototype, "firstChild", { get: function () { return this.children[0] || null; } });
Object.defineProperty(Node.prototype, "nextSibling", { get: function () {
  var s = this.parentNode ? this.parentNode.children : []; return s[s.indexOf(this) + 1] || null; } });

var document = new Node("#document");
document.body = document.appendChild(new Node("body"));
var host = document.body.appendChild(new Node("main")); host.className = "cbm-container portal";
document.createElement = function (t) { return new Node(t); };
document.createTextNode = function (t) { var n = new Node("#text"); n._text = String(t); return n; };
document.getElementById = function (id) { return document.querySelectorAll("*").length, (function find(n) {
  for (var i = 0; i < n.children.length; i++) { if (n.children[i].id === id) return n.children[i];
    var f = find(n.children[i]); if (f) return f; } return null; })(document); };
document.visibilityState = "visible";
var window = globalThis; window.document = document;
window.BroadcastChannel = undefined;      // node has one, and it would keep the run alive

// Canned answers, by address; every PUT is kept.
var ANSWERS = {}, PUTS = [], TOLD = [], OPENED = [];
window.fetch = function (url, opts) {
  if (opts && opts.method === "PUT") PUTS.push({ url: url, body: JSON.parse(opts.body) });
  var a = ANSWERS[url];
  var ok = !(a && a.__fail);
  return Promise.resolve({ ok: ok, status: ok ? 200 : 500,
    json: function () { return Promise.resolve(ok ? (a === undefined ? {} : a) : { detail: "the store is down" }); } });
};
window.CBMDialog = { message: function (o) { TOLD.push(o); } };
window.CBMNews = { item: function (it) { var li = new Node("li"); li._text = it.title; return li; } };
var HOOKS = { openWindow: function (url, target) { OPENED.push([url, target]); }, signOut: function () {} };
function settle() { return new Promise(function (r) { setTimeout(r, 15); }); }
function frame(key) { return document.querySelector('.home2__frame[data-section="' + key + '"]'); }
function words(menu) { return menu.querySelectorAll("a, button, span.home2__morehead").map(function (n) {
  return (n.getAttribute("aria-checked") === "true" ? "[x] " : "") + n.textContent.replace("✓", ""); }); }
function options(key) {             // open the panel's Options and read it
  var btn = frame(key).querySelector(".home2__options").children[0];
  var menu = frame(key).querySelector(".home2__options").children[1];
  if (menu.hidden) btn.click();
  return { menu: menu, words: words(menu),
           pick: function (word) { menu.querySelectorAll("button").filter(function (b) {
             return b.textContent.replace("✓", "") === word; })[0].click(); } };
}
"""


def _node(script: str):
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr[-3000:]
    return json.loads(res.stdout.strip().splitlines()[-1])


def _bar_items(apps):
    """Run home.js's own barItems: what the bar shows, in order."""
    js = HOME_JS.read_text()
    code = js[js.index("  var MARKETING_URLS"):js.index("  function dropMenu(")]
    return _node(code + "\nconsole.log(JSON.stringify(barItems(" + json.dumps(apps) + ").map(function (i) {"
                 " return i.group ? [i.group].concat(i.entries.map(function (e) { return e.title; }))"
                 " : i.entries[0].title; })));")


def _app(title, url):
    return {"title": title, "url": url, "target": "t"}


SERVERS = _app("Server Administration", "/servers/")
SETUP = _app("System Settings", "/setup/")
USERS = _app("User Administration", "/users/")
CENTRAL = _app("Central services", "/central/")
HANDOFF = _app("Central services", "/reporting/open")
REPORTS = _app("My reports", "/reporting/reports/")
ANALYTICS = _app("Analytics", "/analytics/")
EVENTS = _app("Event Administration", "/events/")
OPS = _app("Submission Admin", "/ops/")
AMBASSADOR = _app("Ambassador Activity", "/ambassador/")
REVIEW = _app("Ambassador Review", "/ambassador/review/")
CM = _app("Client Management", "/mentorsessions/")
EMAIL = _app("My Email", "/myemail/")


# --- A2, A3, G: the groups and the two-or-more rule ---------------------------------

def test_system_admin_is_a_menu_only_with_two_or_more_and_sits_last():
    # Two or more: one menu, sorted by title, after every other application.
    assert _bar_items([SERVERS, EMAIL, SETUP, USERS, CENTRAL, REPORTS]) == [
        "My Email", "My reports",
        ["System Admin", "Central services", "Server Administration", "System Settings",
         "User Administration"]]
    # One: a plain link, where the server put it. My reports is never part of it.
    assert _bar_items([EMAIL, HANDOFF, REPORTS]) == ["My Email", "Central services", "My reports"]
    # The hand-off address of Central services counts as the same application.
    assert _bar_items([SETUP, EMAIL, HANDOFF]) == [
        "My Email", ["System Admin", "Central services", "System Settings"]]


def test_analytics_joins_marketing_under_the_same_rule():
    # Marketing stands where the first of its applications stood.
    assert _bar_items([EMAIL, OPS, CM, ANALYTICS, EVENTS]) == [
        "Client Management", "My Email",
        ["Marketing", "Analytics", "Event Administration", "Submission Admin"]]
    assert _bar_items([ANALYTICS, EVENTS]) == [["Marketing", "Analytics", "Event Administration"]]
    # Analytics alone keeps a plain link.
    assert _bar_items([EMAIL, ANALYTICS]) == ["My Email", "Analytics"]


def test_the_ambassador_activity_page_is_never_a_link_in_the_bar():
    """Doug, 12-13-26: Log an activity in the member's menu is the one way in.
    The page is in no menu of the bar and never counts toward Marketing's two."""
    assert _bar_items([EMAIL, AMBASSADOR]) == ["My Email"]
    assert _bar_items([AMBASSADOR, ANALYTICS]) == ["Analytics"]
    assert _bar_items([AMBASSADOR, REVIEW, ANALYTICS]) == [["Marketing", "Ambassador Review", "Analytics"]]


# --- A1: no Applications button; one drop-down on a narrow window -------------------

def test_there_is_no_applications_button_at_any_width():
    js, css = HOME_JS.read_text(), HOME_CSS.read_text()
    assert "home2__menu" not in js and "home2__menu" not in css
    assert "home2__bar--open" not in js and "home2__bar--open" not in css
    assert 'dropShell("Applications", "home2Apps"' in js
    # Shown only below 720 px, where the row of applications is not.
    assert ".home2__dirs.home2__allapps { display: none; }" in css
    narrow = css[css.index("@media (max-width: 719px) {"):]
    narrow = narrow[:narrow.index("\n}\n")]
    assert ".home2__nav { display: none; }" in narrow
    assert ".home2__dirs.home2__allapps { display: flex;" in narrow


def _page(data, steps, body_class="", answers=None, setup=""):
    """Draw the home page for ``data`` and run ``steps`` (JavaScript whose last
    statement sets ``out``). ``setup`` runs before the page's script loads."""
    script = (DOM + "ANSWERS = " + json.dumps(answers or {}) + ";\n"
              + ("document.body.className = " + json.dumps(body_class) + ";\n") + setup + "\n"
              + DROPMENU_JS.read_text() + "\n" + HOME_JS.read_text()
              + "\n(async function () { var out = null; CBMHome.render(" + json.dumps(data)
              + ", HOOKS); await settle();\n" + steps + "\nconsole.log(JSON.stringify(out)); })();")
    return _node(script)


def _data(apps, sections, **home):
    return {"user": {"name": "Joe Mentor", "userName": "joe"}, "apps": apps,
            "directories": [_app("Mentors", "/directory/mentors/")],
            "forms": [{"title": "Workshops and Webinars", "url": "/webinars/"},
                      {"title": "Request a Mentor", "url": "/client-intake/"}],
            "home": {"firstName": "Joe", "sections": sections, "memberSettings": True, **home}}


def test_the_narrow_drop_down_lists_every_application_and_names_each_group():
    out = _page(_data([CM, EMAIL, OPS, EVENTS, SERVERS, SETUP, AMBASSADOR], ["chapter"]), """
      var all = document.querySelector(".home2__allapps");
      all.children[0].click();
      out = { button: all.children[0].tagName + " " + all.children[0].className, words: words(all.children[1]),
              named: document.querySelectorAll("button").filter(function (b) {
                return b.textContent.trim() === "Applications" && b.className.indexOf("cbm-action") >= 0; }).length };
    """)
    assert out["words"] == ["Client Management", "My Email", "Marketing", "Event Administration",
                            "Submission Admin", "System Admin", "Server Administration",
                            "System Settings", "Public pages", "Workshops and Webinars",
                            "Request a Mentor", "Directories", "Mentors"]
    # A text drop-down, in the look of Marketing and Directories: never a filled button.
    assert out["button"] == "BUTTON home2__app home2__dirbtn" and out["named"] == 0


# --- A4, G: Log an activity is in the member's menu ----------------------------------

@pytest.mark.parametrize("apps, has", [([CM, AMBASSADOR], True), ([CM, REVIEW], False)])
def test_log_an_activity_is_first_in_the_members_menu_only_with_the_activity_page(apps, has):
    out = _page(_data(apps, ["chapter"]), """
      var acct = document.querySelector(".home2__account");
      acct.children[0].click();
      var first = acct.children[1].children[0];
      out = { words: words(acct.children[1]), href: first.href || null, target: first.target || null,
              greeting: document.querySelector(".home2__greet").querySelectorAll("a, button").length };
    """)
    assert out["greeting"] == 0                    # nothing left in the greeting row
    assert ("Log an activity" in out["words"]) is has
    if has:
        assert out["words"][0] == "Log an activity"
        assert (out["href"], out["target"]) == ("/ambassador/", "t")


def test_with_the_shared_header_log_an_activity_is_the_menus_own_item():
    """UI_HEADER on: the shared menu draws it, before Help, My Settings and
    Sign Out (UI-30: the application's own items)."""
    out = _page(_data([CM, AMBASSADOR], ["chapter"]), """
      var acct = document.querySelector(".home2__account");
      GIVEN[0].run();
      out = { items: GIVEN.map(function (a) { return a.label; }), opened: OPENED,
              avatar: acct.children[0].children[0].className, name: acct.children[0].children[1].className,
              training: acct.children[0].classList.contains("cbm-hdr__me--training") };
    """, body_class="cbm-ui-header",
        setup="var GIVEN = []; window.CBMHeader = { initials: function () { return 'JM'; },"
              " fillMenu: function (menu, o) { GIVEN = o.appItems; },"
              " load: function () { return Promise.resolve({ training: true }); } };")
    assert out["items"] == ["Log an activity"]
    assert out["opened"] == [["/ambassador/", "t"]]
    # A5: the avatar and the name are separate boxes of one flex row, apart by its gap.
    assert out["avatar"] == "cbm-hdr__avatar" and out["name"] == "home2__droptitle"
    assert out["training"] is True


def test_the_avatar_and_the_name_are_apart_by_a_real_gap():
    css = HOME_CSS.read_text()
    assert ".home2__account .home2__dirbtn { gap: 10px; }" in css
    assert ".home2__account .home2__dirbtn .cbm-hdr__avatar { flex: none; }" in css
    assert ".home2__droptitle { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }" in css
    shared = (ROOT / "frontend/shared/header.css").read_text()
    assert re.search(r"\.cbm-hdr__me \{[^}]*gap: 8px;", shared)
    assert ".cbm-hdr__me .cbm-hdr__avatar, .cbm-hdr__me .cbm-hdr__caret { flex: none; }" in shared
    assert ".cbm-hdr__name { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }" in shared
    # The name is never set apart from the arrow or the avatar by a typed space.
    assert 'createTextNode(title + " ")' not in HOME_JS.read_text()


# --- B: one Options menu per panel ---------------------------------------------------

ALL = ["news", "today", "needs", "clients", "mine", "chapter", "events", "pages", "analytics"]
CHAPTER = {"/api/portal/home/chapter": {"year": 2026, "chapter": {"clients": 1, "sessions": 2, "hours": 3}}}
NEWS = {"/api/portal/home/news": {"available": True, "items": [{"id": "n1", "title": "One"}],
                                  "blocksHiding": False},
        "/api/portal/home/news/past": {"items": []}}


def test_every_panel_has_one_options_menu_and_no_loose_control():
    out = _page(_data([CM], ALL, newsDigest=True, trainingCenter=True), """
      out = { menus: {}, loose: [] };
      document.querySelectorAll(".home2__frame").forEach(function (sec) {
        var key = sec.dataset.section, head = sec.children[0];
        out.menus[key] = options(key).words;
        out.loose = out.loose.concat(head.children.filter(function (c) {
          return c.tagName === "BUTTON" || c.tagName === "A"; }).map(function (c) { return key; }));
        out[key] = head.children.map(function (c) { return c.className; });
      });
      out.newsBody = frame("news")._body.querySelectorAll("button, input").length;
      out.titles = CBMHome.panels().map(function (p) { return p.title; });
      // The Chapter Analytics read says this member can open the application.
      CBMHome.dashboard({ available: true, canOpen: true });
      out.opener = options("analytics").words;
    """, answers=NEWS)
    # Ruling K: the panel titles, defined once. My Analytics where Analytics
    # is on, At the chapter where it is off: the server sends one of the two.
    assert out["titles"] == ["Chapter News", "My Events", "Reminders", "My clients", "My Analytics",
                             "At the chapter", "Chapter Events", "Chapter Analytics"]
    assert out["menus"] == {
        "news": ["Past news", "[x] Email me a weekly digest of unread news", "Collapse", "Hide"],
        "today": ["Collapse", "Hide"],
        "needs": ["Training center", "Collapse", "Hide"],
        "clients": ["Open Client Management", "Collapse", "Hide"],
        "mine": ["Collapse", "Hide"],
        "chapter": ["Collapse", "Hide"],
        "events": ["Collapse", "Hide"],
        # Open Analytics only for a member who can open the application.
        "analytics": ["Collapse", "Hide"],
    }
    assert out["opener"] == ["Open Analytics", "Collapse", "Hide"]
    assert out["loose"] == [] and out["newsBody"] == 0
    # The title, the one-line sentence, then Options at the right end.
    assert out["clients"] == ["cbm-panel__title", "home2__emptyline", "home2__dirs home2__options"]


def test_the_options_follow_the_panels_state_and_open_its_application():
    out = _page(_data([CM], ["clients"]), """
      options("clients").pick("Open Client Management");
      options("clients").pick("Collapse");
      out = { opened: OPENED, collapsed: frame("clients").classList.contains("cbm-panel--collapsed"),
              words: options("clients").words, put: PUTS[PUTS.length - 1] };
      options("clients").pick("Expand");
      out.after = frame("clients").classList.contains("cbm-panel--collapsed");
    """)
    assert out["opened"] == [["/mentorsessions/", "cbm-mentorsessions"]]
    assert out["collapsed"] is True and out["after"] is False
    # A collapsed panel keeps its Options, now offering Expand.
    assert out["words"] == ["Open Client Management", "Expand", "Hide"]
    assert out["put"] == {"url": "/api/portal/preferences/home.sections",
                          "body": {"value": {"collapsed": ["clients"], "hidden": []}}}


def test_the_digest_item_shows_its_tick_and_saves_the_same_preference():
    answers = dict(NEWS, **{"/api/portal/preferences/news.digest": {"value": {"weekly": False}}})
    out = _page(_data([CM], ["news"], newsDigest=True), """
      out = { before: options("news").words[1] };
      options("news").pick("Email me a weekly digest of unread news");
      await settle();
      out.put = PUTS[PUTS.length - 1];
      out.after = options("news").words[1];
      out.role = options("news").menu.children[1].getAttribute("role");
    """, answers=answers)
    assert out["before"] == "Email me a weekly digest of unread news"          # off: no tick
    assert out["put"] == {"url": "/api/portal/preferences/news.digest", "body": {"value": {"weekly": True}}}
    assert out["after"] == "[x] Email me a weekly digest of unread news"
    assert out["role"] == "menuitemcheckbox"
    # Offered only where the tick box was: while the weekly digest is on.
    off = _page(_data([CM], ["news"]), 'out = options("news").words;', answers=NEWS)
    assert off == ["Past news", "Collapse", "Hide"]


def test_a_digest_save_that_fails_keeps_the_choice_and_says_so():
    answers = dict(NEWS, **{"/api/portal/preferences/news.digest": {"__fail": True}})
    out = _page(_data([CM], ["news"], newsDigest=True), """
      options("news").pick("Email me a weekly digest of unread news");
      await settle();
      out = { said: document.querySelector(".home2__msg").textContent, word: options("news").words[1] };
    """, answers=answers)
    assert out["said"] == "Your digest choice was not saved: the store is down."
    assert out["word"] == "[x] Email me a weekly digest of unread news"        # still on


def test_past_news_opens_from_the_options_and_its_word_follows():
    out = _page(_data([CM], ["news"]), """
      var past = frame("news").querySelector(".home2__past");
      out = { before: past.hidden };
      options("news").pick("Past news");
      out.open = !past.hidden; out.word = options("news").words[0];
      options("news").pick("Hide past news");
      out.closed = past.hidden;
    """, answers=NEWS)
    assert out == {"before": True, "open": True, "word": "Hide past news", "closed": True}


def test_hide_says_where_the_panel_is_shown_again():
    out = _page(_data([CM], ["chapter"]), """
      options("chapter").pick("Hide");
      out = { told: TOLD, hidden: frame("chapter").hidden, put: PUTS[PUTS.length - 1].body,
              bottom: document.querySelector(".home2__hidden").hidden };
    """)
    assert out["hidden"] is True and out["put"] == {"value": {"collapsed": [], "hidden": ["chapter"]}}
    assert out["told"] == [{"title": "At the chapter is hidden",
                            "text": "You can show it again in My Settings, under Home page."}]
    assert out["bottom"] is True                   # no row at the bottom of the page


def test_hide_stays_in_the_menu_and_explains_when_the_panel_must_stay():
    """Chapter News with an item to confirm (plan § 4.3; UI-8): the item is
    never greyed or left out; choosing it says why in a pop-up."""
    answers = {"/api/portal/home/news": {"available": True, "blocksHiding": True,
                                         "items": [{"id": "n1", "title": "Read me"}]}}
    out = _page(_data([CM], ["news"]), """
      out = { words: options("news").words };
      options("news").pick("Hide"); options("news").pick("Collapse");
      out.told = TOLD.map(function (t) { return t.text; });
      out.hidden = frame("news").hidden; out.puts = PUTS.length;
      out.collapsed = frame("news").classList.contains("cbm-panel--collapsed");
    """, answers=answers)
    assert out["words"] == ["Past news", "Collapse", "Hide"]
    assert out["told"] == [
        "Chapter News can't be hidden while an item asks you to confirm you have read it.",
        "Chapter News can't be collapsed while an item asks you to confirm you have read it."]
    assert out["hidden"] is False and out["collapsed"] is False and out["puts"] == 0


def test_no_panel_title_is_written_outside_the_panel_definitions():
    """The titles change in one place: the FRAMES list. (Chapter News's own
    item-level words name its content, not the panel.)"""
    js = HOME_JS.read_text()
    frames = js[js.index("var FRAMES = ["):js.index("];", js.index("var FRAMES = ["))]
    rest = js.replace(frames, "")
    rest = re.sub(r"/\*.*?\*/|//[^\n]*", "", rest, flags=re.S)
    for title in re.findall(r'title: "([^"]+)", col:', frames):
        assert f'"{title}' not in rest and f"{title} " not in rest.replace("Analytics dashboard", ""), title


# --- F: a panel with nothing to show is one line --------------------------------------

def test_a_panel_with_nothing_to_show_takes_one_line_and_grows_back():
    answers = {"/api/portal/home/needs": {"items": []},
               "/api/portal/home/mentoring": {"profile": "found", "sessions": [], "clients": []}}
    out = _page(_data([CM], ["needs", "clients", "chapter"]), """
      function state(key) { var s = frame(key); return { empty: s.classList.contains("home2__frame--empty"),
        line: s._line.hidden ? null : s._line.textContent,
        collapsed: s.classList.contains("cbm-panel--collapsed") }; }
      out = { needs: state("needs"), clients: state("clients"), chapter: state("chapter"),
              words: options("needs").words };
      options("needs").pick("Collapse"); out.collapsed = state("needs");
      options("needs").pick("Expand");
      // Content arrives: the panel is whole again.
      var row = document.createElement("ul"); frame("needs")._body.appendChild(row);
      options("needs").pick("Collapse"); options("needs").pick("Expand");
      out.grown = state("needs");
    """, answers=dict(answers, **CHAPTER))
    assert out["needs"] == {"empty": True, "line": "No reminders right now.", "collapsed": False}
    assert out["clients"] == {"empty": True, "line": "You have no active clients.", "collapsed": False}
    assert out["chapter"]["empty"] is False and out["chapter"]["line"] is None
    # Not a collapsed panel: Collapse is still the member's own choice, and a
    # collapsed panel shows its title alone.
    assert out["words"] == ["Collapse", "Hide"]
    assert out["collapsed"] == {"empty": True, "line": None, "collapsed": True}
    assert out["grown"] == {"empty": False, "line": None, "collapsed": False}
    css = HOME_CSS.read_text()
    assert ".home2__frame--empty .cbm-panel__body { display: none; }" in css
    assert ".home2__emptyline[hidden] { display: none; }" in css


def test_a_read_that_fails_keeps_its_full_panel():
    """UI-29: a failure is never folded into the title line."""
    out = _page(_data([CM], ["needs"]), """
      var s = frame("needs");
      out = { empty: s.classList.contains("home2__frame--empty"), text: s._body.textContent };
    """, answers={"/api/portal/home/needs": {"__fail": True}})
    assert out["empty"] is False
    assert out["text"] == "Your reminders could not be read: the store is down. Reload the page to try again."


def test_my_clients_is_read_again_when_the_member_comes_back():
    """Report 17B69304 (#169): declined in another tab, still Pending here."""
    first = {"profile": "found", "sessions": [], "clients": [
        {"id": "e1", "name": "Lori Test 2", "status": "Pending Acceptance", "sessions": []},
        {"id": "e2", "name": "Riverside Bakery", "status": "Active", "sessions": []}]}
    out = _page(_data([CM], ["clients"]), """
      var URL2 = "/api/portal/home/mentoring", FRESH = URL2 + "?fresh=1";
      function text() { return frame("clients")._body.textContent; }
      function table() { return frame("clients")._body.querySelector("table"); }
      out = { before: text(), had: !!table() };
      var was = table();
      ANSWERS[FRESH] = JSON.parse(JSON.stringify(ANSWERS[URL2]));
      document.fire("visibilitychange"); await settle();
      out.untouched = table() === was;                 // the same list: nothing is drawn again
      ANSWERS[FRESH] = { __fail: true };
      document.fire("visibilitychange"); await settle();
      out.keptOnFailure = table() === was;
      ANSWERS[FRESH] = { profile: "found", sessions: [], clients: [ANSWERS[URL2].clients[1]] };
      document.visibilityState = "hidden"; document.fire("visibilitychange"); await settle();
      out.keptWhileHidden = table() === was;
      document.visibilityState = "visible"; document.fire("visibilitychange"); await settle();
      out.after = text(); out.count = frame("clients")._count.textContent;
    """, answers={"/api/portal/home/mentoring": first})
    assert "Lori Test 2" in out["before"] and "Pending Acceptance" in out["before"] and out["had"]
    assert out["untouched"] and out["keptOnFailure"] and out["keptWhileHidden"]
    assert "Lori Test 2" not in out["after"] and "Riverside Bakery" in out["after"]
    assert out["count"] == "1 client"


# --- H: the public pages are a drop-down in the header ------------------------------

def test_public_pages_are_a_header_drop_down_beside_directories_and_no_panel():
    out = _page(_data([CM, EMAIL, SERVERS, SETUP], ALL), """
      var nav = document.getElementById("home2Nav");
      var pages = document.getElementById("home2Pages");
      out = { order: nav.children.map(function (c) { return c.children.length ? c.children[0].textContent : c.textContent; }),
              words: words(pages),
              links: pages.children.map(function (a) { return [a.href, a.target, a.rel]; }),
              panel: !!frame("pages"), titles: CBMHome.panels().map(function (p) { return p.key; }) };
    """)
    # … System Admin ▾ · More ▾ · Public pages ▾ · Directories ▾, Directories last.
    assert out["order"] == ["Client Management", "My Email", "System Admin▾", "More▾",
                            "Public pages▾", "Directories▾"]
    assert out["words"] == ["Workshops and Webinars", "Request a Mentor"]
    # Each opens its page in a new tab, as the panel's links did.
    assert out["links"] == [["/webinars/", "_blank", "noopener"], ["/client-intake/", "_blank", "noopener"]]
    # No panel, nothing to hide, and not in My Settings' list.
    assert out["panel"] is False and "pages" not in out["titles"]
    js = HOME_JS.read_text()
    # Like Directories it is added after the row is measured, so it never moves under More.
    fit = js.index("state.fitNav = items.length ? priorityNav(nav, items, all.wrap)")
    assert fit < js.index("nav.appendChild(pagesMenu(pages))") < js.index("nav.appendChild(directoriesMenu(dirs))")


def test_an_old_choice_naming_public_pages_does_no_harm():
    out = _page(_data([CM], ["chapter", "pages"]), """
      options("chapter").pick("Collapse");
      out = PUTS[PUTS.length - 1].body;
    """, answers={"/api/portal/preferences/home.sections": {"value": {"collapsed": [], "hidden": ["pages"]}}})
    assert out == {"value": {"collapsed": ["chapter"], "hidden": []}}


# --- I: My Events ---------------------------------------------------------------------

def _my_events(sessions, events, unavailable=(), extra=""):
    """Draw My Events at a fixed moment, 12-13-26 09:00 in the runner's own
    time zone, and read what it shows."""
    answers = {"MYEVENTS": {"sessions": sessions, "events": events, "unavailable": list(unavailable)}}
    setup = """
      var RealDate = Date, FIXED = new RealDate(2026, 11, 13, 9, 0, 0).getTime();
      Date = function (a, b, c, d, e, f) {
        if (arguments.length === 0) return new RealDate(FIXED);
        if (arguments.length === 1) return new RealDate(a);
        return new RealDate(a, b, c || 1, d || 0, e || 0, f || 0);
      };
      Date.now = function () { return FIXED; }; Date.prototype = RealDate.prototype; Date.UTC = RealDate.UTC;
      var realFetch = window.fetch, ASKED = null;
      window.fetch = function (url, opts) {
        if (url.indexOf("/api/portal/home/myevents") === 0) { ASKED = url; url = "MYEVENTS"; }
        return realFetch(url, opts);
      };
      function local(days, h, m) { return new RealDate(2026, 11, 13 + days, h, m || 0, 0); }
      function crm(d) { return d.toISOString().slice(0, 19).replace("T", " "); }
    """
    steps = """
      var sec = frame("today");
      out = { title: sec.querySelector(".cbm-panel__title").textContent,
              asked: decodeURIComponent(ASKED), expect: [crm(local(0, 0)), crm(local(7, 0))],
              days: [], line: sec._line.hidden ? null : sec._line.textContent,
              greet: document.querySelector(".home2__greet").children[1].textContent,
              notes: sec._body.querySelectorAll("p.home2__partial").map(function (p) { return p.textContent; }) };
      sec._body.children.forEach(function (c) {
        if (c.classList.contains("home2__day")) out.days.push([c.textContent]);
        else if (c.tagName === "UL") c.children.forEach(function (li) {
          out.days[out.days.length - 1].push(li.children[0].textContent + " " + li.children[1].textContent
            + li.children[2].children.map(function (b) { return " [" + b.textContent + (b.target ? " " + b.target : "") + "]"; }).join(""));
        });
      });
    """ + extra
    script_data = _data([CM], ["today"])
    # The stamps are written in the script, from the runner's own local days.
    return _page(script_data, "await settle();" + steps, answers=answers,
                 setup=setup + "ANSWERS.MYEVENTS.sessions = " + sessions + "; ANSWERS.MYEVENTS.events = " + events + ";")


def test_my_events_groups_the_members_next_seven_days_by_day():
    out = _my_events("""[
        { kind: "client", with: "Riverside Bakery", name: "Check-in", sessionType: "Video", dateStart: crm(local(0, 15)),
          videoMeetingLink: "https://meet.example.com/a", url: "/mentorsessions/record/e1?tab=sessions", target: "cbm-rec-mentorsessions-e1" },
        { kind: "partner", with: "County Library", name: "", sessionType: "", dateStart: crm(local(1, 9)),
          videoMeetingLink: "", url: "/partnersessions/record/p1?tab=sessions", target: "cbm-rec-partnersessions-p1" },
        { kind: "funder", with: "First Harbor Bank", name: "Report", sessionType: "", dateStart: crm(local(6, 23, 59)),
          videoMeetingLink: "", url: "/sponsorsessions/record/f1?tab=sessions", target: "t" },
        { kind: "client", with: "Late", name: "", sessionType: "", dateStart: crm(local(7, 0)), videoMeetingLink: "", url: "/x", target: "t" },
        { kind: "client", with: "Yesterday", name: "", sessionType: "", dateStart: crm(local(-1, 23, 59)), videoMeetingLink: "", url: "/x", target: "t" }
      ]""", """[
        { id: "ev1", title: "Mentor round table", startsAtUtc: local(0, 12).toISOString(), status: "Registered",
          url: "/portal/events/ev1", target: "cbm-event-ev1" },
        { id: "ev2", title: "Annual meeting", startsAtUtc: local(1, 17).toISOString(), status: "Waitlisted",
          url: "/portal/events/ev2", target: "cbm-event-ev2" }
      ]""")
    assert out["title"] == "My Events"
    # The page asks for its own window: local midnight today to seven days on, as UTC stamps.
    assert out["asked"] == f"/api/portal/home/myevents?start={out['expect'][0]}&end={out['expect'][1]}"
    # A heading only for a day with something on it; rows in time order; the
    # last minute of the seventh day is in, the next midnight and yesterday are out.
    assert out["days"] == [
        ["Today", "12:00 PM Mentor round tableChapter event",
         "3:00 PM Riverside BakeryClient session · Check-in · Video [Join _blank] [Open]"],
        ["Tomorrow", "9:00 AM County LibraryPartner meeting [Open]",
         "5:00 PM Annual meetingChapter event · Waiting list"],
        ["Sat, Dec 19, 2026", "11:59 PM First Harbor BankFunder meeting · Report [Open]"],
    ]
    assert out["line"] is None
    # The greeting counts what is on today, sessions and events alike.
    assert "2 events today" in out["greet"]


def test_an_empty_week_takes_one_line_and_a_failed_part_says_so():
    out = _my_events("[]", "[]")
    assert out["line"] == "Nothing scheduled in the next 7 days." and out["days"] == []
    assert "0 events today" in out["greet"]
    one = _my_events("""[{ kind: "client", with: "A", name: "", sessionType: "", dateStart: crm(local(0, 10)),
                          videoMeetingLink: "", url: "/x", target: "t" }]""", "[]", unavailable=["events"])
    assert one["notes"] == ["The events you are registered for could not be read. Reload the page to try again."]
    assert one["days"] == [["Today", "10:00 AM AClient session [Open]"]] and "1 event today" in one["greet"]


def test_my_events_is_every_members_and_keeps_its_place():
    # The server says so, with every other panel (one rule, one place): a
    # member on no team at all still has the panel.
    from portal.router import _home_sections

    get_settings.cache_clear()
    assert "today" in _home_sections({"teams": [], "isAdmin": False}, get_settings())
    js = HOME_JS.read_text()
    assert '{ key: "today", title: "My Events", col: "today", note: "" }' in js
    assert "everyone" not in js and "everyone" not in (ROOT / "mysettings/frontend/app.js").read_text()
    # Join is real navigation, a link drawn as a button, and never gold.
    row = js[js.index("function eventRowOf("):js.index("function fillMyEvents(")]
    assert 'el("a", "cbm-action--second home2__rowact", "Join")' in row and '"cbm-action"' not in row


def test_a_day_heading_reads_as_a_heading():
    """Doug, 12-13-26: the day headings were lost among the rows. Sentence
    case in the heading face, bold navy on a full-width band, more room above
    a new day than between rows, Today the strongest; never the small grey
    capitals of a field label (UI-24), and only colours from the tokens."""
    js, css = HOME_JS.read_text(), HOME_CSS.read_text()
    assert 'el("h3", "home2__day" + (key === dayKey(now) ? " home2__day--today" : "")' in js
    assert "cbm-label home2__sublabel home2__day" not in js
    rule = re.search(r"\n\.home2__day \{([^}]*)\}", css).group(1)
    for want in ("margin: 12px 0 0;", "background: var(--cbm-page);", "font-family: var(--cbm-font-heading);",
                 "font-size: 15px;", "font-weight: 700;", "color: var(--cbm-navy);",
                 "border-top: 1px solid var(--cbm-panel-border);",
                 "border-bottom: 1px solid var(--cbm-panel-border);"):
        assert want in rule, want
    assert "text-transform" not in rule and "#" not in rule
    assert ".home2__day--today { font-size: 16px; box-shadow: inset 4px 0 0 var(--cbm-navy); }" in css


def test_a_rows_own_action_is_quiet():
    """UI-20's exception (Doug, 12-13-26): no fill, no border, the size of the
    row's second line; always shown, with the focus ring, and a full touch
    target on a narrow window. An action the member must take keeps its
    button."""
    js, css = HOME_JS.read_text(), HOME_CSS.read_text()
    for made in ('"cbm-action--second home2__rowact", "Join"', '"cbm-action--second home2__rowact", "Open"',
                 '"cbm-action--second home2__rowact home2__again", "Try again"'):
        assert made in js, made
    start = css.index("body.home2-on .home2 .home2__rowact,")
    block = css[start:css.index("}", start)]
    # Register and Cancel, and the events list's own fold. Dismiss and Show
    # more have looks of their own (Doug, 12-23-26, #166).
    assert 'el("button", "home2__dismiss")' in js and 'el("button", "home2__morebtn")' in js
    assert ".home2__chapter .portal__event-act" in block and ".home2__chapter .portal__fold" in block
    for want in ("min-height: 28px", "border: 0", "background: transparent", "color: var(--cbm-navy)",
                 "font-size: 13px", "font-weight: 600"):
        assert want in block, want
    quiet = css[start:css.index("/* Chapter Events' two filters")]
    assert ":focus-visible { outline: 2px solid var(--cbm-navy); outline-offset: 2px; }" in quiet
    assert "min-height: 40px !important; }" in quiet[quiet.index("@media (max-width: 719px)"):]
    # Never shown only on hover (UI-8).
    assert "opacity" not in quiet and "visibility" not in quiet


RAIL = """
  function box(id) { var b = new Node("input"); b.id = id; b.checked = true;
    b.click = function () { b.checked = !b.checked; draw(); if (MO.cb) MO.cb(); }; return b; }
  var rail = host.appendChild(new Node("aside")); rail.id = "eventsRail";
  var fi = rail.appendChild(box("filterInternal")), fp = rail.appendChild(box("filterPublic"));
  var msg = rail.appendChild(new Node("p")); msg.id = "eventsMsg";
  var list = rail.appendChild(new Node("ul"));
  var EVENTS = %s;
  // The list's own code (app.js), in little: it filters, and says when nothing is left.
  function draw() {
    list.textContent = "";
    EVENTS.forEach(function (kind) {
      if (kind === "internal" ? !fi.checked : !fp.checked) return;
      var li = new Node("li"); li.className = "portal__event"; list.appendChild(li);
    });
    msg.textContent = (!fi.checked && !fp.checked) ? "You have hidden all events."
      : list.children.length ? "" : "No upcoming events";
  }
  draw();
  function MO(cb) { MO.cb = cb; }
  MO.prototype.observe = function () {}; MO.prototype.disconnect = function () {};
  window.MutationObserver = MO;
  function events() { var s = frame("events"); return {
    rows: list.children.length, words: s._filterLine.hidden ? null : s._filterLine.textContent,
    marked: s._options.btn.classList.contains("home2__dirbtn--filtered"),
    line: s._line.hidden ? null : s._line.textContent, empty: s.classList.contains("home2__frame--empty") }; }
"""


def test_chapter_events_filters_are_tick_items_of_its_options():
    """Doug, 12-13-26: the two tick boxes left the panel for its Options. The
    boxes stay in the page for the list's own code; an item presses its box.
    While one is off the panel says so in words and Options is marked (UI-31)."""
    out = _page(_data([CM], ["events"]), """
      CBMHome.chapterSettled();
      out = { menu: options("events").words, start: events() };
      options("events").pick("Internal events");
      out.internalOff = events(); out.menu2 = options("events").words;
      out.roles = options("events").menu.children.slice(0, 2).map(function (b) { return b.getAttribute("role"); });
      options("events").pick("Public webinars");
      out.bothOff = events();
      options("events").pick("Internal events"); options("events").pick("Public webinars");
      out.back = events();
    """, setup=RAIL % '["internal", "internal", "public"]')
    assert out["menu"] == ["[x] Internal events", "[x] Public webinars", "Collapse", "Hide"]
    assert out["roles"] == ["menuitemcheckbox", "menuitemcheckbox"]
    assert out["start"] == {"rows": 3, "words": None, "marked": False, "line": None, "empty": False}
    # The same filtering of the list, by the list's own code.
    assert out["internalOff"] == {"rows": 1, "words": "Filtered: internal events are hidden.",
                                  "marked": True, "line": None, "empty": False}
    assert out["menu2"][:2] == ["Internal events", "[x] Public webinars"]
    # Nothing left: one line, which still says why.
    assert out["bothOff"] == {
        "rows": 0, "words": None, "marked": True, "empty": True,
        "line": "No upcoming events. Filtered: internal events are hidden and public webinars are hidden."}
    assert out["back"] == out["start"]
    css = HOME_CSS.read_text()
    assert ".home2__chapter .portal__switches > label { display: none; }" in css
    assert ".home2__options .home2__dirbtn.home2__dirbtn--filtered { border: 1px solid var(--cbm-navy); font-weight: 700; }" in css
    # The control moved, not the logic: the boxes and their code are app.js's.
    html = (ROOT / "portal/frontend/index.html").read_text()
    assert 'id="filterInternal"' in html and 'id="filterPublic"' in html
    assert "box.click()" in HOME_JS.read_text()


def test_an_empty_chapter_events_takes_one_line_and_a_failed_list_keeps_its_box():
    empty = _page(_data([CM], ["events"]), "CBMHome.chapterSettled(); out = events();", setup=RAIL % "[]")
    assert empty["empty"] is True and empty["line"] == "There are no upcoming events to show."
    failed = _page(_data([CM], ["events"]), """
      msg.textContent = "The events calendar is unavailable right now."; MO.cb();
      out = events();
    """, setup=RAIL % "[]")
    assert failed["empty"] is False and failed["line"] is None


# --- J: Chapter Events ----------------------------------------------------------------

def test_chapter_events_marks_the_members_registration_as_a_status_word():
    app = (ROOT / "portal/frontend/app.js").read_text()
    assert 'mark("You\'re registered", "registered")' in app and 'mark("Waiting list", "waitlisted")' in app
    css = HOME_CSS.read_text()
    rule = css[css.index(".home2__chapter .portal__mark--registered,"):]
    rule = rule[:rule.index("}")]
    # A coloured word, never a filled shape (UI-6, UI-20).
    assert "background: transparent" in rule and "border: 0" in rule
    js = HOME_JS.read_text()
    assert '{ key: "events", title: "Chapter Events", col: "rail"' in js
    # What the list selects stays the events package's: the page never filters it.
    assert "portal_calendar" not in js and 'moveIn(frames.events._body, "eventsRail"' in js


# --- C: a hidden panel is shown again in My Settings ---------------------------------

def test_hidden_panels_drop_down_only_where_my_settings_is_off():
    steps = """
      var bar = document.querySelector(".home2__hidden");
      out = { before: bar.hidden };
      options("chapter").pick("Hide");
      out.after = bar.hidden; out.told = TOLD[0].text;
      var d = bar.children[0];
      d.children[0].click();
      out.label = d.children[0].textContent; out.words = words(d.children[1]);
      d.children[1].children[0].click();
      out.shown = !frame("chapter").hidden; out.gone = bar.hidden;
      out.put = PUTS[PUTS.length - 1].body;
    """
    off = _page(_data([CM], ["chapter"], memberSettings=False), steps)
    assert off["before"] is True and off["after"] is False      # only while something is hidden
    assert off["label"] == "Hidden panels▾" and off["words"] == ["Show At the chapter"]
    assert off["told"] == "You can show it again with Hidden panels, at the bottom of this page."
    assert off["shown"] is True and off["gone"] is True
    assert off["put"] == {"value": {"collapsed": [], "hidden": []}}
    on = _page(_data([CM], ["chapter"]), """
      options("chapter").pick("Hide");
      out = document.querySelector(".home2__hidden").hidden;
    """)
    assert on is True
    assert "Hidden panels:" not in HOME_JS.read_text()


JOE = {"userId": "u-joe", "userName": "joe", "name": "Joe Mentor", "isAdmin": False,
       "teams": ["Mentor Team"], "token": "t"}


def test_my_settings_is_told_the_members_own_panels(monkeypatch):
    """The keys come from the rule the home page itself is drawn from."""
    from portal.router import _home_sections

    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    for k, v in dict(MEMBER_SETTINGS="true", HOME_V2="true", CHAPTER_NEWS="true").items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("mysettings.router.current_user", lambda request, key=None: JOE)

    async def same(settings, u):
        return u

    monkeypatch.setattr("mysettings.router.refresh_membership", same)
    try:
        with TestClient(create_app([info_request.SPEC])) as c:
            body = c.get("/mysettings/api/me").json()
        assert body["homePanels"] == _home_sections(JOE, get_settings())
        assert body["homePanels"][:4] == ["news", "today", "needs", "clients"]
        get_settings.cache_clear()
        monkeypatch.setenv("HOME_V2", "false")
        with TestClient(create_app([info_request.SPEC])) as c:
            assert c.get("/mysettings/api/me").json()["homePanels"] == []
    finally:
        get_settings.cache_clear()


def _settings_panel(keys, answers, steps):
    """Run My Settings' own drawHomePanels and wireHomeReset against the
    stand-in document, with the home page's list of panels loaded as the
    page loads it."""
    app = (ROOT / "mysettings/frontend/app.js").read_text()
    code = app[app.index("  function homeChoice(v) {"):app.index("  // --- my access ---")]
    script = (DOM + "ANSWERS = " + json.dumps(answers) + ";\n" + HOME_JS.read_text() + r"""
var PREFS = "/api/portal/preferences/";
var IDS = {};
function $(id) { return IDS[id] || (IDS[id] = new Node(id === "homePanels" ? "ul" : "p")); }
function el(tag, cls, text) { var e = new Node(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
Node.prototype.replaceChildren = function () { this.textContent = ""; };
function say(node, text, bad) { node.textContent = text || ""; node.bad = !!bad; }
function request(url, opts) {
  opts = opts || {};
  if (opts.method === "PUT") { PUTS.push({ url: url, body: opts.body }); ANSWERS[url] = { value: opts.body.value }; return Promise.resolve({}); }
  var a = ANSWERS[url];
  if (a && a.__fail) return Promise.reject(new Error("the store is down"));
  return Promise.resolve(a === undefined ? {} : a);
}
function rows() { return $("homePanels").children.map(function (li) { var lab = li.children[0];
  return (lab.children[0].checked ? "[x] " : "[ ] ") + lab.textContent; }); }
function tick(n, on) { var cb = $("homePanels").children[n].children[0].children[0]; cb.checked = on; cb.fire("change"); }
""" + code + "\n(async function () { var out = null; var boxes = drawHomePanels(" + json.dumps(keys)
              + "); wireHomeReset(boxes); await settle();\n" + steps + "\nconsole.log(JSON.stringify(out)); })();")
    return _node(script)


def test_my_settings_lists_the_panels_and_writes_the_home_pages_own_preference():
    answers = {"/api/portal/preferences/home.sections": {"value": {"collapsed": ["today"],
                                                                   "hidden": ["chapter", "pages"]}},
               "/api/portal/home/news": {"available": True, "blocksHiding": False},
               "/analytics/api/portal": {"available": False, "panels": []}}
    out = _settings_panel(["news", "today", "needs", "chapter", "pages", "analytics"], answers, """
      out = { rows: rows() };
      tick(1, false); await settle();
      out.hide = PUTS[PUTS.length - 1]; out.said = $("homePanelsMsg").textContent;
      tick(3, true); await settle();
      out.show = PUTS[PUTS.length - 1].body;
      $("resetHomeBtn").fire("click"); await settle();
      out.reset = PUTS[PUTS.length - 1].body; out.after = rows();
    """)
    # By the home page's titles, in its order. My Events is every member's.
    # Analytics does not come up for this member on the home page, so it is
    # not listed; the public pages are no longer a panel, and an old stored
    # choice naming them does no harm.
    assert out["rows"] == ["[x] Chapter News", "[x] My Events", "[x] Reminders", "[ ] At the chapter"]
    # The same preference and endpoint; a collapse made on the home page is kept.
    assert out["hide"] == {"url": "/api/portal/preferences/home.sections",
                           "body": {"value": {"collapsed": ["today"],
                                              "hidden": ["chapter", "pages", "today"]}}}
    assert out["said"] == "Saved. My Events is hidden on your home page."
    assert out["show"] == {"value": {"collapsed": ["today"], "hidden": ["pages", "today"]}}
    assert out["reset"] == {"value": {"collapsed": [], "hidden": []}}
    assert all(r.startswith("[x] ") for r in out["after"])


def test_my_settings_keeps_chapter_news_ticked_while_an_item_waits():
    answers = {"/api/portal/home/news": {"available": True, "blocksHiding": True}}
    out = _settings_panel(["news", "today"], answers, """
      tick(0, false); await settle();
      out = { rows: rows(), puts: PUTS.length, told: TOLD.map(function (t) { return t.text; }) };
    """)
    assert out["rows"] == ["[x] Chapter News", "[x] My Events"] and out["puts"] == 0
    assert out["told"] == ["Chapter News can't be hidden while an item asks you to confirm you have read it."]


def test_my_settings_leaves_out_chapter_news_where_the_crm_has_none():
    out = _settings_panel(["news", "today", "chapter"], {"/api/portal/home/news": {"available": False}}, "out = rows();")
    assert out == ["[x] My Events", "[x] At the chapter"]


def test_my_settings_loads_the_home_pages_own_list_of_panels():
    html = (ROOT / "mysettings/frontend/index.html").read_text()
    assert html.index('src="/portal/home.js"') < html.index('src="app.js"')
    assert 'id="homePanels"' in html and 'id="resetHomeBtn"' in html
    js = HOME_JS.read_text()
    assert "panels: panels" in js[js.index("window.CBMHome = "):]
    # No second list of titles on the server.
    assert "At the chapter" not in (ROOT / "portal/router.py").read_text().split("def _home_sections")[0][-600:]


# --- the local copy for review --------------------------------------------------------

def test_the_preview_serves_the_three_members_and_my_settings():
    import importlib.util

    spec = importlib.util.spec_from_file_location("home_page_preview", ROOT / "scripts/dev/home_page_preview.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert set(mod.MEMBERS) == {"admin", "mentor", "marketing", "member"} and mod.PORT > 8900
    with TestClient(mod.build()) as c:
        for who in mod.MEMBERS:
            page = c.get(f"/?as={who}")
            assert page.status_code == 200 and "cbm-ui-header" in page.text and "{{org}}" not in page.text
            assert c.get("/api/portal/session").json()["user"]["name"] == mod.MEMBERS[who]["name"]
        assert c.get("/mysettings/?as=mentor").status_code == 200
        assert c.get("/mysettings/api/me").json()["homePanels"] == mod.MEMBERS["mentor"]["sections"]
        assert c.get("/portal/home.js").status_code == 200 and c.get("/shared/busy.js").status_code == 200


def test_resources_is_locked_at_the_end_of_the_row_and_in_the_narrow_drop_down():
    """Doug, 12-24-26 (#158): every member looks things up in Resources, so
    it never moves under More; it stands before Public pages and Directories."""
    resources = _app("Resources", "/resources/")
    assert _bar_items([CM, resources, EMAIL]) == ["Client Management", "My Email"]   # not one of the row's own
    draw = """
      var nav = document.getElementById("home2Nav"), all = document.querySelector(".home2__allapps");
      all.children[0].click();
      out = { order: nav.children.map(function (c) { return c.children.length ? c.children[0].textContent : c.textContent; }),
              narrow: words(all.children[1]) };
    """
    out = _page(_data([CM, EMAIL, SERVERS, SETUP, resources, REPORTS], ALL), draw)
    assert out["order"] == ["Client Management", "My Email", "My reports", "System Admin▾", "More▾",
                            "Resources", "Public pages▾", "Directories▾"]
    assert out["narrow"][-6:] == ["Resources", "Public pages", "Workshops and Webinars", "Request a Mentor",
                                  "Directories", "Mentors"]
    # Where the chapter has no Resources, nothing stands there.
    assert "Resources" not in _page(_data([CM, EMAIL], ALL), draw)["order"]
