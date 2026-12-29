/* CBMReport — the central report form (prds/central-services-plan.md CS8,
 * CS10, CS20; phase 3). Opened by Help's Report a defect (Problem) and
 * Request an enhancement (Idea) where this chapter is enrolled at the central
 * system and the central system takes reports (header.js loads this file the
 * first time). Needs dialog.js.
 *
 *   CBMReport.open({ kind: "problem" | "idea", app: "Client Management", onClose: fn });
 *
 * The member chooses Problem or Idea, gives a short title, answers the three
 * questions and says how urgent it is. The application adds the rest on the
 * server: the chapter, the page address and the record id, the version and
 * release tag, the member, the browser and the time; the page sends the
 * browser's recent failures (CBMBusy.recentFailures) and the screenshot,
 * which the member sees before sending and may remove.
 *
 * UI-28: labels above their fields, "Required" in words, a field checked when
 * the member leaves it and every field again on Send, a problem under its
 * field and the count in the foot. Typing is kept in this tab while the form
 * is open, and offered back if the form is closed and opened again; closing
 * with typing asks first (UI-18). Send saves the report in the chapter's own
 * database and says so on the button; the chapter sends it on (CS20).
 *
 * Production or Testing (prds/169-central-modes-plan.md, CM3 to CM7), only
 * with `destinations: true`, which Help passes where the server says there
 * are two central systems. The first question is then where the report goes.
 * Nothing is chosen when the form opens, and a restored draft never brings
 * the choice back. A choice puts a band and a border on the pop-up and names
 * the system on the send button; it may change until the report is sent.
 */
(function () {
  "use strict";
  if (window.CBMReport) return;

  var DRAFT_KEY = "cbm-report-draft";
  var URGENCY = [["stops", "It stops my work"], ["slows", "It slows me down"], ["can_wait", "It can wait"]];
  var QUESTIONS = [
    ["trying", "What were you trying to do?"],
    ["happened", "What happened?"],
    ["expected", "What did you expect?"],
  ];

  /* Each central system's choice, band and send button, by the destination
     the server knows it by. */
  var SYSTEMS = {
    production: { word: "PRODUCTION", what: "A real defect or idea. Goes to the support list for all chapters.",
      band: "PRODUCTION: this goes to the real support list for all chapters.", send: "Send to PRODUCTION" },
    central: { word: "TESTING", what: "Practice only. No one will act on it.",
      band: "TESTING: this is practice. No one will act on it.", send: "Send to the test system" },
  };
  var LOOKS = { production: "production", central: "testing" };
  var CHOOSE = "Choose Production or Testing first.";

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function readDraft() {
    try { return JSON.parse(sessionStorage.getItem(DRAFT_KEY) || "null"); } catch (_) { return null; }
  }
  function writeDraft(v) {
    try {
      if (v) sessionStorage.setItem(DRAFT_KEY, JSON.stringify(v)); else sessionStorage.removeItem(DRAFT_KEY);
    } catch (_) { /* storage blocked: the typing stays in the open form only */ }
  }
  function timeOf(ms) {
    var d = new Date(ms);
    return window.CBMFormat && window.CBMFormat.dateTime ? window.CBMFormat.dateTime(d.toISOString())
      : d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  }

  /* The screenshot (stop 3a, Doug 12-12-26: automatic, option C). The page
   * draws itself into a picture with the vendored modern-screenshot, so no
   * browser prompt appears; embedded frames come out blank. The report form
   * itself is left out (data-cbm-noshot). A JPEG scaled to fit the central
   * system's 1.5 MB limit; after 8 seconds the report goes without it.
   * Returns a Promise of a data address, or null. */
  var SHOT_MAX = 1500000;
  var SHOT_MS = 8000;
  var shotLib = null;
  function loadShotLib() {
    if (window.modernScreenshot) return Promise.resolve();
    if (shotLib) return shotLib;
    shotLib = new Promise(function (resolve, reject) {
      var sc = document.createElement("script");
      sc.src = "/shared/vendor/modern-screenshot/modern-screenshot.js";
      sc.onload = function () { resolve(); };
      sc.onerror = function () { shotLib = null; reject(new Error("load")); };
      document.head.appendChild(sc);
    });
    return shotLib;
  }
  function bytesOf(dataUrl) { return Math.floor((dataUrl.length - dataUrl.indexOf(",") - 1) * 3 / 4); }
  /* The page's own web fonts, as rules the picture can carry. Their
   * stylesheet is another site's, which the tool may not read from the page,
   * so it drew every report in a wider font inside boxes measured for ours:
   * words wrapped over the line below, and a report showed an overlap the
   * member never had (#172). Only the faces in use, so it stays small. A
   * failure costs the fonts, never the picture. */
  var FONT_MS = 2500;
  // Written alike: the browser says U+0-FF where the stylesheet says U+0000-00FF.
  function clean(s) { return String(s || "").replace(/["'\s]/g, "").toLowerCase().replace(/(u\+|-)0+(?=[0-9a-f])/g, "$1"); }
  function dataUrlOf(blob) {
    return new Promise(function (resolve, reject) {
      var rd = new FileReader();
      rd.onload = function () { resolve(String(rd.result)); };
      rd.onerror = reject;
      rd.readAsDataURL(blob);
    });
  }
  function pageFonts() {
    var used = {};
    if (document.fonts) document.fonts.forEach(function (f) {
      if (f.status === "loaded") used[[clean(f.family), clean(f.weight), clean(f.style), clean(f.unicodeRange)].join("|")] = true;
    });
    var links = [].slice.call(document.querySelectorAll('link[rel="stylesheet"][href*="//fonts.googleapis.com/"]'));
    var read = Promise.all(links.map(function (l) {
      return fetch(l.href, { credentials: "omit" }).then(function (r) { return r.ok ? r.text() : ""; });
    })).then(function (texts) {
      return (texts.join("\n").match(/@font-face\s*{[^}]*}/g) || []).filter(function (face) {
        function of(name) { var m = new RegExp("(?:^|[;{\\s])" + name + "\\s*:\\s*([^;}]+)").exec(face); return clean(m && m[1]); }
        return used[[of("font-family"), of("font-weight"), of("font-style"), of("unicode-range")].join("|")];
      });
    }).then(function (faces) {
      // The tool takes the rules as they are, and a picture may load nothing:
      // each file goes into its rule. One file often serves several weights.
      var files = {};
      return Promise.all(faces.map(function (face) {
        var m = /url\(\s*["']?(https:[^"')]+)["']?\s*\)/.exec(face);
        if (!m) return face;
        files[m[1]] = files[m[1]] || fetch(m[1], { credentials: "omit" }).then(function (r) {
          if (!r.ok) throw new Error("font");
          return r.blob();
        }).then(dataUrlOf);
        return files[m[1]].then(function (data) { return face.replace(m[0], function () { return "url(" + data + ")"; }); });
      }));
    }).then(function (faces) { return faces.join("\n"); }).catch(function () { return ""; });
    var late = new Promise(function (resolve) { setTimeout(function () { resolve(""); }, FONT_MS); });
    return Promise.race([read, late]);
  }
  function capture() {
    var fonts = "";
    var root = document.documentElement;
    var width = Math.max(root.scrollWidth, window.innerWidth || 0) || 1600;
    function draw(scale, quality) {
      return window.modernScreenshot.domToJpeg(root, {
        scale: scale, quality: quality, backgroundColor: "#ffffff",
        width: window.innerWidth, height: window.innerHeight,
        font: fonts ? { cssText: fonts } : undefined,
        style: { transform: "translateY(-" + (window.scrollY || 0) + "px)" },
        filter: function (node) {
          return !(node && node.nodeType === 1 && node.hasAttribute && node.hasAttribute("data-cbm-noshot"));
        },
      });
    }
    var work = loadShotLib().then(pageFonts).then(function (css) {
      fonts = css;
      var scale = Math.min(1, 1600 / width);
      return draw(scale, 0.8).then(function (url) {
        return bytesOf(url) <= SHOT_MAX ? url : draw(scale * 0.6, 0.6).then(function (u2) {
          return bytesOf(u2) <= SHOT_MAX ? u2 : null;
        });
      });
    });
    var late = new Promise(function (resolve) { setTimeout(function () { resolve("late"); }, SHOT_MS); });
    return Promise.race([work, late]).then(function (r) {
      if (r === "late") throw new Error("late");
      return r;
    });
  }

  /* What was on the screen (Doug, 12-12-26: "the more information the
   * better"): the open tab, an open pop-up, the selected row, the sort, the
   * searches, the text size, the window and every value on the page,
   * passwords never. Read before the report form opens. */
  var FIELD_MAX = 60;
  function textOf(n, max) { return (n && n.textContent || "").replace(/\s+/g, " ").trim().slice(0, max || 200); }
  function visible(n) { return !!(n.offsetParent || n.closest("dialog[open]")); }
  function labelOf(c) {
    var l = c.id && document.querySelector('label[for="' + (window.CSS && CSS.escape ? CSS.escape(c.id) : c.id) + '"]');
    var lab = (l && textOf(l, 120)) || c.getAttribute("aria-label") || "";
    if (!lab && c.getAttribute("aria-labelledby")) lab = textOf(document.getElementById(c.getAttribute("aria-labelledby")), 120);
    if (!lab && c.closest("label")) lab = textOf(c.closest("label"), 120);
    return lab || c.getAttribute("placeholder") || c.name || c.id || c.tagName.toLowerCase();
  }
  function pageState() {
    var st = {};
    var tabs = Array.prototype.map.call(document.querySelectorAll('[role="tab"][aria-selected="true"]'), function (t) { return textOf(t, 60); })
      .filter(Boolean);
    if (tabs.length) st.tab = tabs.join(" > ");
    var dlgs = Array.prototype.map.call(document.querySelectorAll("dialog[open]"), function (d) {
      return textOf(d.querySelector("h1, h2, h3, .cbm-dlg__title"), 200);
    }).filter(Boolean);
    if (dlgs.length) st.dialog = dlgs.join(" > ");
    var sel = document.querySelector("tr.is-selected, tbody tr[aria-selected='true']");
    if (sel) st.selected = (sel.cells && sel.cells.length
      ? Array.prototype.map.call(sel.cells, function (c) { return textOf(c, 80); }).filter(Boolean).join(" | ")
      : textOf(sel, 200)).slice(0, 200);
    var sorts = Array.prototype.map.call(document.querySelectorAll("th[aria-sort]"), function (th) {
      var a = th.getAttribute("aria-sort");
      return a && a !== "none" ? textOf(th, 60).replace(/[▲▼]\d*/g, "").trim() + " " + a : "";
    }).filter(Boolean);
    if (sorts.length) st.sort = sorts.join(", ");
    var searches = [];
    var fieldsOut = [];
    document.querySelectorAll("input, textarea, select, [contenteditable='true']").forEach(function (c) {
      if (fieldsOut.length >= FIELD_MAX || !visible(c) || c.closest("[data-cbm-noshot], .cbm-hdr__help")) return;
      var type = (c.type || "").toLowerCase();
      if (/^(password|hidden|file|submit|button|reset|image)$/.test(type)) return;
      if (/password|secret|token/i.test((c.name || "") + " " + (c.id || "") + " " + (c.autocomplete || ""))) return;
      var value;
      if (c.isContentEditable && c.tagName !== "INPUT" && c.tagName !== "TEXTAREA") value = textOf(c, 500);
      else if (c.tagName === "SELECT") value = Array.prototype.filter.call(c.options, function (o) { return o.selected; })
        .map(function (o) { return o.text; }).join(", ");
      else if (type === "checkbox" || type === "radio") { if (!c.checked) return; value = "Ticked"; }
      else value = String(c.value || "");
      value = value.trim().slice(0, 500);
      if (!value) return;
      var label = labelOf(c);
      if (type === "search" || /search/i.test(label)) searches.push(value.slice(0, 200));
      else fieldsOut.push({ label: label.slice(0, 120), value: value });
    });
    if (searches.length) st.searches = searches.slice(0, 10);
    if (fieldsOut.length) st.fields = fieldsOut;
    var zoom = parseFloat(getComputedStyle(document.documentElement).zoom || getComputedStyle(document.body).zoom || "1");
    if (zoom && zoom !== 1) st.textSize = Math.round(zoom * 100) + "%";
    st.window = (window.innerWidth || 0) + " x " + (window.innerHeight || 0);
    if (window.scrollY) st.scroll = Math.round(window.scrollY) + " px down";
    return st;
  }

  /* The member's own summary of what is sent (#122, sitting of 12-19-26: a
   * Search box holding "copper" read "None"). A search box's words travel
   * as state.searches, apart from the other values, so they are counted
   * here too; the summary names how many, never the words. */
  function filledLine(state) {
    var n = (state.fields || []).length, s = (state.searches || []).length;
    var parts = [];
    if (n) parts.push(n + (n === 1 ? " value" : " values"));
    if (s) parts.push(s + (s === 1 ? " search" : " searches"));
    return parts.length ? parts.join(" and ") + ", as shown on the page" : "None";
  }

  /* Which form, exactly (#121, CS10 widened 12-13-26): the form or pop-up
   * open, the fields changed since the page drew them (by label only; their
   * values are already in pageState), the field that last had the cursor,
   * and every message showing on the page: an error under a field, a notice
   * line, a message in a pop-up's foot. Read before the report form opens. */
  function pageForm() {
    var out = {};
    // Help, About and the report form are the application's own pop-ups,
    // never the member's form (12-13-26, #121).
    var own = window.CBMBusy && window.CBMBusy.ownUi ? window.CBMBusy.ownUi : function () { return false; };
    var dlg = Array.prototype.filter.call(document.querySelectorAll("dialog[open]"), function (d) {
      return !d.hasAttribute("data-cbm-noshot") && !d.querySelector(".cbm-hdr__help, .cbm-hdr__about, .cbm-hdr__chatq, .cbm-hdr__signin-lead, .cbm-rpt");
    }).pop();
    var scope = dlg || document;
    var f = scope.querySelector("form[aria-label], form[name], form[id], form");
    var name = dlg ? textOf(dlg.querySelector("h1, h2, h3, .cbm-dlg__title"), 200) : "";
    if (!name && f) name = f.getAttribute("aria-label") || f.getAttribute("name") || f.id || "";
    if (!name && f) { var h = f.querySelector("h1, h2, h3, legend"); if (h) name = textOf(h, 200); }
    if (name) out.name = name;
    var changed = [];
    scope.querySelectorAll("input, textarea, select").forEach(function (c) {
      if (changed.length >= 30 || !visible(c) || c.closest("[data-cbm-noshot], .cbm-hdr") || own(c)) return;
      var type = (c.type || "").toLowerCase();
      if (/^(hidden|submit|button|reset|image|search)$/.test(type)) return;
      var moved = false;
      if (type === "checkbox" || type === "radio") moved = c.checked !== c.defaultChecked;
      else if (c.tagName === "SELECT") moved = Array.prototype.some.call(c.options, function (o) { return o.selected !== o.defaultSelected; });
      else if (type !== "file") moved = String(c.value || "") !== String(c.defaultValue || "");
      if (moved) changed.push(labelOf(c).slice(0, 120));
    });
    if (changed.length) out.changed = changed;
    var last = window.CBMBusy && window.CBMBusy.lastField ? window.CBMBusy.lastField() : "";
    if (last) out.field = last;
    var msgs = [];
    document.querySelectorAll("[role='alert'], [role='status'], [aria-live], [data-cbm-inline], .cbm-dlg__msg, .error, .notice, .cbm-notice")
      .forEach(function (m) {
        if (msgs.length >= 10 || !visible(m) || m.hidden || m.closest("[data-cbm-noshot]")) return;
        var t = textOf(m, 300);
        if (t && msgs.indexOf(t) < 0) msgs.push(t);
      });
    if (msgs.length) out.messages = msgs;
    return out;
  }

  function open(opts) {
    if (!window.CBMDialog) return null;
    opts = opts || {};
    var state = {};
    try { state = pageState(); } catch (e) { state = {}; }
    var requests = window.CBMBusy && window.CBMBusy.recentRequests ? window.CBMBusy.recentRequests() : [];
    // More for support, sent only where the chapter's REPORT_DETAIL switch is
    // on (Help passes it as opts.detail).
    var B = window.CBMBusy || {};
    var detail = !!opts.detail;
    var formInfo = {}, actions = [], consoleLines = [], bodies = [], pageAge = null;
    if (detail) {
      try { formInfo = pageForm(); } catch (e) { formInfo = {}; }
      actions = B.recentActions ? B.recentActions() : [];
      consoleLines = B.recentConsole ? B.recentConsole() : [];
      bodies = B.recentBodies ? B.recentBodies() : [];
      pageAge = B.pageAgeMs ? B.pageAgeMs() : null;
    }
    var bodiesOut = false;
    var form = el("form", "cbm-rpt");
    form.noValidate = true;
    form.addEventListener("submit", function (e) { e.preventDefault(); });
    var grid = el("div", "cbm-rpt__grid");
    form.appendChild(grid);
    var fields = {};

    function field(name, label, control, o) {
      o = o || {};
      var wrap = el("div", "cbm-rpt__field" + (o.wide ? " cbm-rpt__field--wide" : ""));
      var lab = el(o.group ? "span" : "label", "cbm-rpt__label", label);
      lab.id = "cbm-rpt-l-" + name;
      if (!o.group) { control.id = "cbm-rpt-" + name; lab.htmlFor = control.id; }
      else control.setAttribute("aria-labelledby", lab.id);
      if (o.required) lab.appendChild(el("span", "cbm-rpt__req", " Required"));
      wrap.appendChild(lab);
      wrap.appendChild(control);
      if (o.help) wrap.appendChild(el("p", o.warn ? "cbm-rpt__warn" : "cbm-rpt__help", o.help));
      var err = el("p", "cbm-rpt__err" + (o.steady ? " cbm-rpt__err--steady" : ""));
      err.setAttribute("data-cbm-inline", "");
      err.hidden = true;
      wrap.appendChild(err);
      (o.into || grid).appendChild(wrap);
      fields[name] = { c: control, err: err, check: o.check };
      control.addEventListener("blur", function (e) {
        // Moving between a group's own choices does not leave the field.
        if (o.steady && e.relatedTarget && control.contains(e.relatedTarget)) return;
        check(name);
      }, true);
      return control;
    }
    function check(name) {
      var f = fields[name];
      var why = f.check ? f.check() : "";
      f.err.textContent = why;
      f.err.hidden = !why;
      if (f.c.classList) f.c.classList.toggle("cbm-rpt--bad", !!why);
      return !why;
    }

    // Where the report goes. The message under it keeps its place while it is
    // empty: the keyboard starts here, so the first click elsewhere leaves
    // the field, and nothing may move under that click.
    var systems = null, destination = "", band = null;
    var send = { label: "Send report" };
    if (opts.destinations) {
      systems = el("div", "cbm-rpt__systems");
      systems.setAttribute("role", "radiogroup");
      Object.keys(SYSTEMS).forEach(function (k) {
        var lab = el("label", "cbm-rpt__system");
        var r = el("input"); r.type = "radio"; r.name = "cbm-rpt-destination"; r.value = k;
        r.addEventListener("change", function () { if (r.checked) chooseSystem(k); });
        var words = el("span");
        words.appendChild(el("strong", "cbm-rpt__sysword", SYSTEMS[k].word));
        words.appendChild(el("span", "cbm-rpt__syswhat", SYSTEMS[k].what));
        lab.appendChild(r); lab.appendChild(words);
        systems.appendChild(lab);
      });
      field("destination", "Where should this report go?", systems, { group: true, required: true, wide: true,
        steady: true, check: function () { return destination ? "" : CHOOSE; } });
      band = el("div", "cbm-band cbm-rpt__band");
      band.setAttribute("role", "status");
    }
    // How many other fields a refused Send named, while the choice was missing.
    var refused = null;
    function needWords(unchosen, more) {
      return [unchosen ? CHOOSE : "", !more ? "" : more + (unchosen ? " other" : "") + (more === 1 ? " field needs" : " fields need")
        + " attention."].filter(Boolean).join(" ");
    }
    function chooseSystem(k) {
      if (sending || doneWords) {
        drawSystem();
        dlg.say(sending ? "The report is being sent, so where it goes can no longer change."
          : "This report is already " + (doneWords.indexOf("Sent") === 0 ? "sent" : "saved") + ", so where it goes can no longer change.");
        return;
      }
      destination = k;
      drawSystem();
      // The foot no longer asks for what was just chosen.
      if (refused !== null) { dlg.say(needWords(false, refused)); refused = null; }
      check("destination");
      drawSimilar();
    }
    // The radio buttons, the band, the border and the send button follow
    // `destination`; "" is no choice.
    function drawSystem() {
      systems.querySelectorAll("input").forEach(function (r) { r.checked = r.value === destination; });
      band.textContent = "";
      band.className = "cbm-band cbm-rpt__band" + (destination ? " cbm-band--" + LOOKS[destination] : "");
      if (destination) band.appendChild(el("span", "cbm-band__words", SYSTEMS[destination].band));
      Object.keys(LOOKS).forEach(function (k) {
        dlg.el.classList.toggle("cbm-rpt-dlg--" + LOOKS[k], k === destination);
      });
      var was = send.label;
      send.label = destination ? SYSTEMS[destination].send : "Send report";
      dlg.el.querySelectorAll(".cbm-dlg__btn--main").forEach(function (b) {
        if (b.textContent === was) b.textContent = send.label;
      });
    }

    // Problem or Idea: Report a defect chose Problem, Request an enhancement
    // chose Idea; the member may change it.
    var kinds = el("div", "cbm-rpt__kinds");
    kinds.setAttribute("role", "radiogroup");
    [["problem", "Problem: something is broken"], ["idea", "Idea: something to add or change"]].forEach(function (k) {
      var lab = el("label", "cbm-rpt__kind");
      var r = el("input"); r.type = "radio"; r.name = "cbm-rpt-kind"; r.value = k[0];
      r.checked = (opts.kind || "problem") === k[0];
      lab.appendChild(r); lab.appendChild(document.createTextNode(k[1]));
      kinds.appendChild(lab);
    });
    field("kind", "What is it?", kinds, { group: true, required: true, wide: true });
    function kind() { var r = kinds.querySelector("input:checked"); return r ? r.value : ""; }

    var title = el("input", "cbm-rpt__input"); title.type = "text"; title.maxLength = 200;
    field("title", "Title", title, { required: true, wide: true,
      help: "Do not type a client's name or other personal details. Describe the page and what happened instead.",
      warn: true,
      check: function () { return title.value.trim() ? "" : "Give the report a short title."; } });

    // Similar reports (central services, phase 5, CS19): as the member types
    // a title, triaged reports across the network whose summaries share its
    // words appear, each with This is my problem too, which makes the member
    // a follower and adds their support instead of filing a new report.
    // Shown only once the central system offers following (API 1.4).
    var similar = el("div", "cbm-rpt__similar");
    similar.setAttribute("aria-live", "polite");
    similar.hidden = true;
    grid.appendChild(similar);
    // With two central systems these are production's reports, and supporting
    // one acts there, so they are offered only once Production is chosen.
    var summaries = null, simTimer = null, supported = {}, from = "";
    function loadSummaries() {
      if (summaries) return summaries;
      summaries = window.fetch("/reporting/api/network", { credentials: "same-origin", headers: { Accept: "application/json" } })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) {
          from = d && d.system ? "?system=" + encodeURIComponent(d.system) : "";
          return d && d.features && d.features.follow ? (d.reports || []) : [];
        })
        .catch(function () { return []; });
      return summaries;
    }
    // Words that say only that something is a report (problem, idea, bug,
    // broken, test...) never make two reports similar: "Test problem from
    // Doug Bower" matched "Test problem: the campaigns list" on them alone
    // (stop 5, 12-13-26).
    var STOP = " the and for with that this from into when what then than have has was were are not but you your our its can cannot does did doesnt dont page button "
      + "problem problems issue issues idea ideas bug bugs error errors broken wrong work works working worked fix fixed please test testing ";
    function tokens(text) {
      return (text || "").toLowerCase().replace(/[^a-z0-9 ]+/g, " ").split(/\s+/)
        .filter(function (w) { return w.length >= 3 && STOP.indexOf(" " + w + " ") < 0; });
    }
    function score(words, summary) {
      var have = tokens(summary);
      return words.filter(function (w) {
        var stem = w.slice(0, Math.max(4, Math.min(w.length, 6)));
        return have.some(function (h) { return h.indexOf(stem) === 0 || w.indexOf(h.slice(0, 6)) === 0 && h.length >= 4; });
      }).length;
    }
    var CLOSED = ["fixed", "built", "cant_reproduce", "as_designed", "duplicate", "declined"];
    function drawSimilar() {
      var words = tokens(title.value);
      function offered() { return !systems || destination === "production"; }
      if (!words.length || !offered()) { similar.hidden = true; return; }
      loadSummaries().then(function (list) {
        if (!offered()) return;   // the choice changed while they loaded
        var need = Math.min(2, words.length);
        var hits = list.filter(function (r) { return !r.yours && CLOSED.indexOf(r.status) < 0; })
          .map(function (r) { return { r: r, n: score(words, r.summary) }; })
          .filter(function (x) { return x.n >= need; })
          .sort(function (a, b) { return b.n - a.n; }).slice(0, 3);
        similar.textContent = "";
        similar.hidden = !hits.length;
        if (!hits.length) return;
        similar.appendChild(el("p", "cbm-rpt__label", "Already reported? These look similar"));
        hits.forEach(function (x) {
          var r = x.r;
          var row = el("div", "cbm-rpt__simrow");
          var what = el("div", "cbm-rpt__simwhat");
          what.appendChild(el("div", "cbm-rpt__simsum", r.summary));
          what.appendChild(el("div", "cbm-rpt__help", [r.kindWords, r.statusWords, r.targetWords].filter(Boolean).join(" · ")));
          row.appendChild(what);
          if (r.supporting || supported[r.id]) {
            row.appendChild(el("span", "cbm-rpt__simdone", "You support this"));
          } else {
            var b = el("button", "cbm-dlg__btn cbm-dlg__btn--second", "This is my problem too");
            b.type = "button";
            b.addEventListener("click", function () { supportIt(r, b); });
            row.appendChild(b);
          }
          similar.appendChild(row);
        });
      });
    }
    function supportIt(r, b) {
      window.fetch("/reporting/api/reports/" + encodeURIComponent(r.id) + "/follow" + from, { method: "POST",
        credentials: "same-origin", headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ following: true, supporting: true }) })
        .then(function (resp) { return resp.json().catch(function () { return {}; }).then(function (j) { return { ok: resp.ok, j: j }; }); })
        .then(function (res) {
          if (!res.ok) {
            dlg.say((res.j && typeof res.j.detail === "string" && res.j.detail)
              || "Your support was not added. Try again in a minute.");
            return;
          }
          supported[r.id] = true;
          window.CBMDialog.done(b, "Added");
          setTimeout(drawSimilar, 2000);
          var added = "You now follow " + r.reference + " and support it. ";
          if (sending || done) { dlg.say(added + "Follow it under My reports."); return; }
          covered = true;
          writeDraft(null);
          dlg.say(added + "There is no need to send this report. "
            + "Close the form, or send it if your problem is a different one. Follow it under My reports.");
        }, function () { dlg.say("Your support was not added: the connection failed. Try again in a minute."); });
    }
    title.addEventListener("input", function () {
      clearTimeout(simTimer);
      simTimer = setTimeout(drawSimilar, 350);
    });

    QUESTIONS.forEach(function (q) {
      var t = el("textarea", "cbm-rpt__input"); t.rows = 4; t.maxLength = 4000;
      field(q[0], q[1], t, { wide: true, check: function () {
        var any = QUESTIONS.some(function (x) { return fields[x[0]] && fields[x[0]].c.value.trim(); });
        return any || q[0] !== "happened" ? "" : "Answer at least one of the three questions.";
      } });
    });

    var urgency = el("select", "cbm-rpt__input");
    urgency.appendChild(el("option", null, "Choose one")).value = "";
    URGENCY.forEach(function (u) { var o = el("option", null, u[1]); o.value = u[0]; urgency.appendChild(o); });
    field("urgency", "How urgent is it?", urgency, { required: true,
      check: function () { return urgency.value ? "" : "Choose how urgent it is."; } });

    // The screenshot, shown before sending, with a button to remove it.
    var shot = null;
    var shotBox = el("div", "cbm-rpt__shot");
    field("screenshot", "Screenshot of the page", shotBox, { group: true, wide: true,
      help: "It may show client details. Only you, the support team and the committee can see it." });
    function drawShot(text) {
      shotBox.textContent = "";
      if (!shot) { shotBox.appendChild(el("p", "cbm-rpt__shotnone", text || "No screenshot is attached.")); return; }
      var img = el("img", "cbm-rpt__shotimg");
      img.src = shot; img.alt = "The screenshot sent with this report";
      shotBox.appendChild(img);
      var rm = el("button", "cbm-dlg__btn cbm-dlg__btn--second", "Remove screenshot");
      rm.type = "button";
      rm.addEventListener("click", function () { shot = null; drawShot("You removed the screenshot. The report is sent without it."); });
      shotBox.appendChild(rm);
    }
    drawShot("Taking the screenshot…");

    // What is sent with it, folded away.
    var failures = window.CBMBusy && window.CBMBusy.recentFailures ? window.CBMBusy.recentFailures() : [];
    var sent = el("details", "cbm-rpt__sent");
    sent.appendChild(el("summary", null, "Sent with your report"));
    var facts = el("dl", "cbm-rpt__facts");
    [["Page", location.pathname + location.search], ["Application", opts.app || document.title],
     ["Also sent", "Your name, email, teams and access, the version, the time and your browser"],
     ["The screen", [state.tab ? "Tab: " + state.tab : "", state.dialog ? "Pop-up: " + state.dialog : "",
       state.selected ? "Selected row" : "", state.sort ? "Sorted by " + state.sort : "", "Window " + state.window]
       .filter(Boolean).join("; ")],
     ["What is filled in on the page", filledLine(state)],
     ["Recent requests in this tab", requests.length ? String(requests.length) : "None"],
     ["Recent problems in this tab", failures.length ? failures.length + (failures.length === 1 ? " problem" : " problems") : "None"]]
      .concat(detail ? [
        ["The form", [formInfo.name || "", (formInfo.changed || []).length ? formInfo.changed.length + " changed " + ((formInfo.changed.length === 1) ? "field" : "fields") : "",
          (formInfo.messages || []).length ? formInfo.messages.length + " " + (formInfo.messages.length === 1 ? "message" : "messages") + " showing" : ""]
          .filter(Boolean).join("; ") || "No form open"],
        ["What you did in this tab", actions.length ? actions.length + (actions.length === 1 ? " step" : " steps") : "None"],
        ["Console messages", consoleLines.length ? String(consoleLines.length) : "None"]] : [])
      .forEach(function (p) { facts.appendChild(el("dt", null, p[0])); facts.appendChild(el("dd", null, p[1])); });
    sent.appendChild(facts);
    // What the page sent and got back: the riskiest part, so the member may
    // leave it out, as with the screenshot.
    if (detail && bodies.length) {
      var bodyRow = el("div", "cbm-rpt__bodies");
      var bodyText = el("p", "cbm-rpt__help", "");
      bodyRow.appendChild(bodyText);
      var leave = el("button", "cbm-dlg__btn cbm-dlg__btn--second", "Leave out what the page sent and received");
      leave.type = "button";
      function drawBodies() {
        bodyText.textContent = bodiesOut
          ? "You left out what the page sent and received. The report is sent without it."
          : "What the page sent and received in its last " + bodies.length + (bodies.length === 1 ? " request" : " requests")
            + " is sent too. It may hold client details. Only you, the support team and the committee can see it.";
        leave.textContent = bodiesOut ? "Include what the page sent and received" : "Leave out what the page sent and received";
      }
      leave.addEventListener("click", function () { bodiesOut = !bodiesOut; drawBodies(); });
      bodyRow.appendChild(leave);
      drawBodies();
      sent.appendChild(bodyRow);
    }
    if (failures.length) {
      var ul = el("ul", "cbm-rpt__fails");
      failures.forEach(function (f) {
        ul.appendChild(el("li", null, [f.method, f.url, f.status ? "(" + f.status + ")" : "", f.message]
          .filter(Boolean).join(" ")));
      });
      sent.appendChild(ul);
    }
    form.appendChild(sent);

    function values() {
      var v = { kind: kind(), title: title.value, urgency: urgency.value };
      QUESTIONS.forEach(function (q) { v[q[0]] = fields[q[0]].c.value; });
      return v;
    }
    function typed() {
      var v = values();
      return !!(v.title.trim() || v.trying.trim() || v.happened.trim() || v.expected.trim());
    }
    function restore(v) {
      if (systems) { destination = ""; drawSystem(); check("destination"); drawSimilar(); }
      kinds.querySelectorAll("input").forEach(function (r) { r.checked = r.value === v.kind; });
      title.value = v.title || ""; urgency.value = v.urgency || "";
      QUESTIONS.forEach(function (q) { fields[q[0]].c.value = v[q[0]] || ""; });
    }
    // `done` is saved or sent, and never sent again. `covered` is a report the
    // member supported instead: this one closes without a question, and still
    // sends (#171). Going on with it makes it the member's own again.
    var sending = false, done = false, covered = false, doneWords = "";
    function keep(e) {
      // Where the report goes is no part of the draft, and choosing it must
      // not throw away an earlier draft still on offer.
      if (systems && e && systems.contains(e.target)) return;
      covered = false;
      if (!done) writeDraft(typed() ? { at: Date.now(), values: values() } : null);
    }
    form.addEventListener("input", keep);
    form.addEventListener("change", keep);

    var dlg = window.CBMDialog.open({
      title: "Report a problem or idea", body: form, size: "large",
      dirty: function () { return !done && !covered && !sending && typed(); },
      onClose: function () {
        // Closing after "Discard changes" throws the typing away; closing
        // after sending has nothing left to keep.
        if (!typed() || done || covered) writeDraft(null);
        if (opts.onClose) opts.onClose();
      },
      actions: [Object.assign(send, { main: true, keepOpen: true, run: function (d, b) {
        if (sending) return false;
        if (done) {
          // Never sent twice; the press says why (UI-8).
          d.say(doneWords.indexOf("Sent") === 0
            ? "This report is sent, " + doneWords.slice(6) + ". Follow it under My reports. Close the form to go back to Help."
            : "This report is saved. It is sent as soon as the central system answers, and My reports shows its reference. Close the form to go back to Help.");
          return false;
        }
        var bad = Object.keys(fields).filter(function (n) { return !check(n); });
        if (bad.length) {
          var unchosen = bad[0] === "destination", more = bad.length - (unchosen ? 1 : 0);
          refused = unchosen ? more : null;
          d.say(needWords(unchosen, more));
          var first = fields[bad[0]].c;
          if (unchosen) first = first.querySelector("input");
          if (first.scrollIntoView) first.scrollIntoView({ block: "center" });
          if (first.focus) first.focus();
          return false;
        }
        sending = true;
        d.say("");
        var v = values();
        var body = { kind: v.kind, title: v.title.trim(), trying: v.trying.trim(), happened: v.happened.trim(),
          expected: v.expected.trim(), urgency: v.urgency, app: opts.app || document.title,
          page: location.pathname + location.search, failures: failures, requests: requests, state: state,
          screenshot: shot || "" };
        if (systems) body.destination = destination;
        if (detail) {
          body.form = formInfo; body.actions = actions; body.console = consoleLines;
          if (pageAge != null) body.pageAgeMs = pageAge;
          if (!bodiesOut) body.bodies = bodies;
          // The central system reads at most 2.4 MB: what was sent and
          // received goes first, then the screenshot, never the words.
          if (JSON.stringify(body).length > 2300000 && body.bodies) { delete body.bodies; body.bodiesNote = "too large"; }
          if (JSON.stringify(body).length > 2300000 && body.screenshot) body.screenshot = "";
        }
        // A client's resources link on the page or in the words goes without its secret (#158).
        var text = JSON.stringify(body);
        if (B.hideLinks) text = B.hideLinks(text);
        return window.fetch("/reporting/api/reports", { method: "POST", credentials: "same-origin",
          headers: { "Content-Type": "application/json", Accept: "application/json" }, body: text })
          .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { r: r, j: j }; }); })
          .then(function (res) {
            sending = false;
            if (!res.r.ok) {
              d.say((res.j && typeof res.j.detail === "string" && res.j.detail)
                || "The report was not saved. Your typing is kept. Try again in a minute.");
              return false;
            }
            // A success with nothing to decide shows on the pressed button
            // (UI-18). Sent, it carries the reference My reports lists (#122,
            // Doug 12-19-26); saved and waiting, the reference comes once the
            // central system accepts it (CS20). The button keeps its words and
            // the form stays open until Close, so the reference can be noted.
            done = true;
            writeDraft(null);
            var ref = res.j && res.j.sent && res.j.reference ? String(res.j.reference) : "";
            doneWords = ref ? "Sent, reference " + ref : "Saved, waiting to send";
            b.textContent = doneWords + " \u2713";
            b.classList.add("cbm-dlg-done");
            var closeBtn = d.el.querySelector(".cbm-dlg__btn--close");
            if (closeBtn) closeBtn.textContent = "Close";
            return false;
          }, function () {
            sending = false;
            d.say("The report was not saved: the connection failed. Your typing is kept. Try again in a minute.");
            return false;
          });
      } })],
    });
    // Between the title and the fields, so it never scrolls away.
    if (band) dlg.el.insertBefore(band, dlg.body);

    // The screenshot leaves this form out of the picture.
    dlg.el.setAttribute("data-cbm-noshot", "");
    capture().then(function (data) { shot = data || null; drawShot(shot ? "" : "The screenshot could not be taken. The report is sent without it."); },
                   function () { shot = null; drawShot("The screenshot could not be taken. The report is sent without it."); });

    // Typing from a form closed earlier in this tab: offer it back (UI-28).
    var earlier = readDraft();
    if (earlier && earlier.values) {
      dlg.ask("You have a report you did not send, from " + timeOf(earlier.at) + ".", [
        { label: "Restore", main: true, run: function () {
          restore(earlier.values); dlg.el.querySelector(".cbm-dlg__btn--close").click(); return false; } },
        { label: "Discard", danger: true, run: function () {
          writeDraft(null); dlg.el.querySelector(".cbm-dlg__btn--close").click(); return false; } },
      ], "Not now");
    }
    return dlg;
  }

  window.CBMReport = { open: open, setCapture: function (fn) { capture = fn; }, filledLine: filledLine };
})();
