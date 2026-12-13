/* The Training center as one grid (prds/training-center-grid-plan.md § 5.1
   to 5.3, rulings TCG1 to TCG5; phase 3).

   One row per course the member may take, from GET /api/courses/center.
   The four filters (Status, Reminder, Application, Team) and the search
   (every column the grid shows, UI-31; Doug, 12-12-26, after the line naming
   three columns under the box confused him and pushed it out of line) work
   in the browser. The
   shared grid (frontend/shared/grid.js) remembers each member's filters,
   sort and column widths between visits (UI-31, § 5.1 as revised
   12-12-26); every visit starts with an empty search. The address
   overrides the remembered filters for one visit: ?app=<route> sets the
   Application filter alone (TCG1, decision 4), and the remembered filters
   return on the next visit without it. On a first visit nothing is
   remembered, so every course shows, Status on All (TCG5, decision 3).
   The starting sort is Team, then Status, then Course (§ 5.2). A filter
   the member changes is remembered, on any visit; the address's own
   value is not.

   Clicking a row (not its buttons) fills the preview pane (§ 5.3): About,
   the applications and teams, the outline and change log
   (GET /api/courses/{id}/outline, read once per course), the member's
   history and the Start, Continue or Open button.

   Other Actions ▾ always holds Restart, History and Remind me again
   (UI-8: never hidden); one that cannot act says why in a pop-up. Every
   pop-up is the shared one (CBMDialog) where UI_POPUPS is on, else the
   page's own, which keeps the same rules (UI-18). Built with DOM calls,
   never innerHTML from data. Buttons are never disabled. */
(function () {
  "use strict";

  var API = "/api/courses";
  var data = null;
  var grid = null;
  var selectedId = "";
  var outlines = {};
  function $(id) { return document.getElementById(id); }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }

  function api(path, opts) {
    var o = opts || {};
    o.credentials = "same-origin";
    return fetch(API + path, o).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) {
        if (!r.ok) {
          var e = new Error((d && d.detail) || "The server did not answer as expected.");
          e.status = r.status;
          throw e;
        }
        return d;
      });
    });
  }

  function uiGrids() { return document.body.classList.contains("cbm-ui-grids"); }

  // --- dates and lengths (UI-32 through CBMFormat where it is loaded) -------
  function fmtDate(iso, fallback) {
    if (window.CBMFormat && iso) return CBMFormat.date(iso);
    return fallback || "";
  }
  function fmtDateTime(h) {
    if (window.CBMFormat && h.completedAt) return CBMFormat.dateTime(h.completedAt);
    var d = new Date(h.completedAt);
    if (isNaN(d.getTime())) return h.date;
    function two(n) { return (n < 10 ? "0" : "") + n; }
    return two(d.getMonth() + 1) + "-" + two(d.getDate()) + "-" + two(d.getFullYear() % 100) +
      " " + two(d.getHours()) + ":" + two(d.getMinutes());
  }
  function fmtLength(min) {
    if (!min) return "";
    if (window.CBMFormat) return CBMFormat.duration(min);
    return min + " min";
  }

  // --- pop-ups ----------------------------------------------------------------
  // popup({title, body: [nodes], actions: [{label, main, run(ctx)}], close})
  // returns {say(text), close()}. ctx is the same object.
  var own = null;
  function popup(o) {
    var body = el("div");
    (o.body || []).forEach(function (n) { body.appendChild(n); });
    var closeWord = o.close || ((o.actions && o.actions.length) ? "Cancel" : "Close");
    if (window.CBMDialog && document.body.classList.contains("cbm-ui-popups")) {
      var d = CBMDialog.open({
        title: o.title, body: body, close: closeWord,
        size: o.size || ((o.actions && o.actions.length) ? "compact" : "large"),
        actions: (o.actions || []).map(function (a) {
          return { label: a.label, main: !!a.main, run: function () { a.run(ctx); } };
        }),
      });
      var ctx = { say: function (t) { d.say(t); }, close: function () { d.close(); } };
      return ctx;
    }
    return ownPopup(o.title, body, o.actions || [], closeWord);
  }

  function ownPopup(title, body, actions, closeWord) {
    var last = document.activeElement;
    $("popupTitle").textContent = title;
    var b = $("popupBody");
    b.textContent = "";
    b.appendChild(body);
    $("popupMsg").textContent = "";
    $("popupMsg").hidden = true;
    var act = $("popupActions");
    act.textContent = "";
    var ctx = {
      say: function (t) { $("popupMsg").textContent = t || ""; $("popupMsg").hidden = !t; },
      close: function () {
        $("popup").hidden = true;
        own = null;
        if (last && last.focus) last.focus();
      },
    };
    actions.forEach(function (a) {
      var btn = el("button", a.main ? "cbm-action" : "cbm-action--second", a.label);
      btn.type = "button";
      btn.addEventListener("click", function () { a.run(ctx); });
      act.appendChild(btn);
    });
    var cancel = el("button", "cbm-action--quiet", closeWord);
    cancel.type = "button";
    cancel.addEventListener("click", ctx.close);
    act.appendChild(cancel);
    $("popup").hidden = false;
    own = ctx;
    (act.firstChild || cancel).focus();
    return ctx;
  }

  function message(title, text) {
    return popup({ title: title, body: [el("p", "", text)], close: "Close", size: "compact" });
  }

  // A success with nothing to decide shows on the pressed button (UI-18).
  function done(btn, text) {
    if (!btn) return;
    if (window.CBMDialog && CBMDialog.done) { CBMDialog.done(btn, text); return; }
    var was = btn.textContent;
    btn.textContent = text + " ✓";
    setTimeout(function () { btn.textContent = was; }, 2000);
  }

  // --- Other Actions ▾ ------------------------------------------------------------
  function closeMenus() {
    Array.prototype.forEach.call(document.querySelectorAll(".tcc__menu"), function (m) {
      m.hidden = true;
      // Back from the top of the page to its own row (see place).
      if (m._home && m.parentNode !== m._home) m._home.appendChild(m);
    });
    Array.prototype.forEach.call(document.querySelectorAll(".tcc__menuwrap > button"), function (b) {
      b.setAttribute("aria-expanded", "false");
    });
  }
  document.addEventListener("click", closeMenus);
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Escape") return;
    closeMenus();
    if (own) own.close();
  });

  // A menu opened from a grid row is placed over the page (position fixed),
  // so the grid's sideways-scrolling box never cuts it off (UI-37). The page
  // may be zoomed to the member's text size (UI-2), so the button's place is
  // read in the page's own pixels.
  function place(btn, menu) {
    // Out of the grid while open: each pinned buttons cell is its own layer,
    // and the rows below would cover a menu left inside one.
    menu._home = menu._home || menu.parentNode;
    document.body.appendChild(menu);
    menu.style.zIndex = "1000";
    var z = parseFloat(getComputedStyle(document.documentElement).zoom) || 1;
    var r = btn.getBoundingClientRect();
    var top = r.bottom / z + 4, right = window.innerWidth / z - r.right / z;
    menu.style.position = "fixed";
    menu.style.left = "auto";
    menu.style.right = Math.max(4, right) + "px";
    menu.style.top = top + "px";
    // Not enough room below: open upwards.
    if (top + menu.offsetHeight > window.innerHeight / z - 4) menu.style.top = Math.max(4, r.top / z - menu.offsetHeight - 4) + "px";
  }
  // Scrolling moves the button away from a fixed menu: close it.
  window.addEventListener("scroll", function () { closeMenus(); }, true);

  function otherActions(c) {
    var wrap = el("span", "tcc__menuwrap");
    var more = el("button", "cbm-action--second", "Other Actions ▾");
    more.type = "button";
    more.setAttribute("aria-haspopup", "menu");
    more.setAttribute("aria-expanded", "false");
    more.setAttribute("aria-label", "Other Actions for " + c.title);
    var ul = el("ul", "tcc__menu");
    ul.setAttribute("role", "menu");
    ul.hidden = true;
    [
      { label: "Restart", run: function () { restartPopup(c); } },
      { label: "History", run: function () { historyPopup(c); } },
      { label: "Remind me again", run: function () { remind(c, more); } },
    ].forEach(function (it) {
      var li = el("li");
      li.setAttribute("role", "none");
      var b = el("button", "", it.label);
      b.type = "button";
      b.setAttribute("role", "menuitem");
      b.addEventListener("click", function (ev) { ev.stopPropagation(); closeMenus(); it.run(); });
      li.appendChild(b);
      ul.appendChild(li);
    });
    more.addEventListener("click", function (ev) {
      ev.stopPropagation();
      var open = ul.hidden;
      closeMenus();
      if (open) {
        ul.hidden = false;
        place(more, ul);
        more.setAttribute("aria-expanded", "true");
        var first = ul.querySelector("button");
        if (first) first.focus({ preventScroll: true });
      }
    });
    ul.addEventListener("keydown", function (ev) {
      var items = Array.prototype.slice.call(ul.querySelectorAll("button"));
      var at = items.indexOf(document.activeElement);
      if (ev.key === "ArrowDown") { ev.preventDefault(); items[(at + 1) % items.length].focus(); }
      if (ev.key === "ArrowUp") { ev.preventDefault(); items[(at - 1 + items.length) % items.length].focus(); }
    });
    wrap.appendChild(more);
    wrap.appendChild(ul);
    return wrap;
  }

  // Restart (training center decision 6): what it clears, what it keeps.
  function restartPopup(c) {
    if (c.status.retake) {
      message("Restart " + c.title, "You have already restarted this course. Press Continue to work through it again.");
      return;
    }
    if (c.status.state !== "completed") {
      message("Restart " + c.title, "You have not completed this course, so there is nothing to restart. Press " +
        startLabel(c) + " to take it.");
      return;
    }
    popup({
      title: "Restart " + c.title,
      body: [
        el("p", "", "Restart clears your ticks and your checkpoint answers in this course at revision " + c.revision + ", so you can work it again from the first step."),
        el("p", "", "It keeps every completion and its date. They stay in History, and finishing the course again records another completion beside them."),
      ],
      actions: [{
        label: "Restart this course", main: true, run: function (ctx) {
          api("/" + encodeURIComponent(c.id) + "/restart", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ asUser: data.user.id, asName: data.user.name })
          }).then(function () {
            ctx.close();
            reload();
          }).catch(function (e) { ctx.say(e.message); });
        }
      }],
    });
  }

  function historyList(c) {
    var ul = el("ul", "tcc-history");
    c.history.forEach(function (h) {
      var li = el("li");
      li.appendChild(el("span", "tcc-history__rev", "Revision " + h.revision + ", attempt " + h.attempt));
      li.appendChild(el("span", "tcc-history__date", "Completed " + fmtDateTime(h)));
      ul.appendChild(li);
    });
    return ul;
  }

  // History: every completion of the course, newest first.
  function historyPopup(c) {
    if (!c.history || !c.history.length) {
      message("History of " + c.title, "You have not completed this course yet, so it has no history.");
      return;
    }
    var n = c.history.length;
    popup({
      title: "History of " + c.title, close: "Close",
      body: [el("p", "", n === 1 ? "You have completed this course once." : "You have completed this course " + n + " times, newest first."),
             historyList(c)],
    });
  }

  function remind(c, btn) {
    if (!c.dismissed) {
      message("Remind me again", "The reminder for " + c.title + " is not turned off, so there is nothing to turn back on.");
      return;
    }
    api("/" + encodeURIComponent(c.id) + "/remind", { method: "POST" }).then(function () {
      return reload().then(function () {
        var row = document.querySelector('#rows tr[data-course="' + cssId(c.id) + '"] .tcc__menuwrap > button');
        done(row || btn, "Reminder on");
      });
    }).catch(function (e) {
      message("Remind me again", "The reminder could not be turned back on. " + e.message);
    });
  }

  function cssId(id) { return String(id).replace(/["\\]/g, "\\$&"); }

  function startLabel(c) {
    return c.status.state === "in_progress" ? "Continue" : (c.status.state === "completed" ? "Open" : "Start");
  }
  function startButton(c, cls) {
    var label = startLabel(c);
    var go = el("button", cls, label);
    go.type = "button";
    go.setAttribute("aria-label", label + " " + c.title);
    go.addEventListener("click", function (ev) { ev.stopPropagation(); window.location.href = c.url; });
    return go;
  }

  function statusWords(c) { return c.status.state === "completed" ? "Completed" : c.status.words; }

  function pill(tone, text) { return el("span", "cbm-pill cbm-tone--" + tone, text); }

  // --- the filters ------------------------------------------------------------
  var STATUS_RANK = { not_started: 1, in_progress: 2, completed: 3 };
  var FILTERS = [
    { id: "fStatus", label: "Status" },
    { id: "fReminder", label: "Reminder" },
    { id: "fApp", label: "Application" },
    { id: "fTeam", label: "Team" },
  ];

  function words() { return CBMGrid.queryWords($("search").value || ""); }

  function keeps(c, w) {
    var st = $("fStatus").value, rem = $("fReminder").value, app = $("fApp").value, team = $("fTeam").value;
    if (st && c.status.state !== st) return false;
    if (rem === "none" && c.reminder.key) return false;
    if (rem && rem !== "none" && c.reminder.key !== rem) return false;
    if (app && (c.applicationNames || []).indexOf(app) < 0) return false;
    if (team && (c.teams || []).indexOf(team) < 0) return false;
    if (!w.length) return true;
    var last = c.history && c.history[0];
    var text = CBMGrid.queryWords([c.title, statusWords(c), c.reminder.words, (c.applicationNames || []).join(" "),
      (c.teams || []).join(" "), fmtLength(c.minutes), c.revision, c.draft ? "Draft" : "",
      last ? fmtDate(last.completedAt, last.date) : "", c["new"] ? "New" : "", c.updated ? "Updated" : "",
      c.summary].join(" ")).join(" ");
    return w.every(function (x) { return text.indexOf(x) >= 0; });
  }

  function options(sel, values) {
    var keep = sel.value;
    sel.textContent = "";
    var all = el("option", "", "All");
    all.value = "";
    sel.appendChild(all);
    values.forEach(function (v) {
      var o = el("option", "", v);
      o.value = v;
      sel.appendChild(o);
    });
    sel.value = values.indexOf(keep) >= 0 ? keep : "";
  }

  function union(key) {
    var seen = {};
    data.courses.forEach(function (c) { (c[key] || []).forEach(function (v) { seen[v] = true; }); });
    return Object.keys(seen).sort(function (a, b) { return a.localeCompare(b); });
  }

  function activeFilters() {
    return FILTERS.filter(function (f) { return $(f.id).value; }).map(function (f) {
      var s = $(f.id);
      // el: the drop-down itself, marked in place while it filters (UI-31).
      return { key: f.id, label: f.label + ": " + s.options[s.selectedIndex].textContent, el: s };
    });
  }

  // The four filters as the grid remembers them (UI-31), by their ids.
  function current() {
    var out = {};
    FILTERS.forEach(function (f) { out[f.id] = $(f.id).value || ""; });
    return out;
  }
  // A change the member made: remembered for their next visit.
  var touched = false;
  function remember() {
    touched = true;
    if (grid) grid.saveFilters(current());
  }
  // The remembered filters, applied on a visit with no filter in its address.
  function recall(saved) {
    if (touched || appParam() || !saved || !data) return;
    FILTERS.forEach(function (f) {
      var sel = $(f.id), v = saved[f.id] || "";
      sel.value = v;
      if (sel.value !== v) sel.value = "";
    });
    draw();
  }

  function clearFilters() {
    FILTERS.forEach(function (f) { $(f.id).value = ""; });
    remember();
    draw();
  }
  function clearSearch() {
    $("search").value = "";
    draw();
  }

  // --- the grid -------------------------------------------------------------------
  function cell(text, sort, cls) {
    var td = el("td", cls || "", text);
    if (sort !== undefined && sort !== null) td.setAttribute("data-sort", String(sort));
    return td;
  }

  function revSort(rev) {
    var p = String(rev).split(".");
    return (parseInt(p[0], 10) || 0) * 1000 + (parseInt(p[1], 10) || 0);
  }

  function row(c) {
    var tr = el("tr", "tcg__row");
    tr.dataset.course = c.id;
    tr.tabIndex = 0;
    tr.setAttribute("aria-selected", c.id === selectedId ? "true" : "false");
    if (c.id === selectedId) tr.classList.add("is-open");

    var name = el("td", "tcg__name");
    name.appendChild(el("span", "cbm-row__name", c.title));
    tr.appendChild(name);
    // § 5.2: Not started, In progress, 7 of 12, or Completed; the date of a
    // completion is the Last completed column's.
    tr.appendChild(cell(statusWords(c), STATUS_RANK[c.status.state] || 9, "tcg__status tc__state--" + c.status.state));

    var rem = cell("", c.reminder.words || "");
    if (c.reminder.key === "due") rem.appendChild(pill("navy", "Due"));
    else if (c.reminder.key === "again") rem.appendChild(pill("amber", "Due again"));
    else if (c.reminder.key === "off") rem.appendChild(el("span", "tcg__muted", "Off"));
    tr.appendChild(rem);

    tr.appendChild(cell((c.applicationNames || []).join(", ")));
    tr.appendChild(cell((c.teams || []).join(", ")));
    tr.appendChild(cell(fmtLength(c.minutes), c.minutes || "", "tcg__num"));

    var rev = cell(c.revision + " ", revSort(c.revision));
    if (c.draft) rev.appendChild(pill("navy", "Draft"));
    tr.appendChild(rev);

    var last = c.history && c.history[0];
    tr.appendChild(cell(last ? fmtDate(last.completedAt, last.date) + " (" + last.revision + ")" : "",
      last ? last.completedAt : ""));

    var mk = cell("", c["new"] ? "New" : (c.updated ? "Updated" : ""));
    if (c["new"]) mk.appendChild(pill("navy", "New"));
    if (c.updated) mk.appendChild(pill("amber", "Updated"));
    tr.appendChild(mk);

    tr.appendChild(cell(c.summary || "", null, "tcg__about"));

    var acts = el("td", "tcg__acts");
    acts.appendChild(startButton(c, "cbm-action--second"));
    acts.appendChild(otherActions(c));
    tr.appendChild(acts);

    tr.addEventListener("click", function (ev) {
      if (ev.target.closest("button, a, .tcc__menu")) return;
      select(c.id);
    });
    tr.addEventListener("keydown", function (ev) {
      if (ev.target !== tr) return;
      if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); select(c.id); }
      if (ev.key === "ArrowDown" && tr.nextElementSibling) { ev.preventDefault(); tr.nextElementSibling.focus(); }
      if (ev.key === "ArrowUp" && tr.previousElementSibling) { ev.preventDefault(); tr.previousElementSibling.focus(); }
    });
    return tr;
  }

  function draw() {
    var w = words();
    var tb = $("rows");
    tb.textContent = "";
    var keep = data.courses.filter(function (c) { return keeps(c, w); });
    keep.forEach(function (c) {
      var tr = row(c);
      tb.appendChild(tr);
      if (w.length) CBMGrid.highlightRow(tr, w);
    });
    if (grid) grid.refresh();

    var total = data.courses.length;
    // The shared grid's footer counts the rows while UI_GRIDS is on.
    $("shownText").textContent = uiGrids() ? "" :
      (CBMGrid.countText ? CBMGrid.countText(keep.length, total, "course|courses")
        : (keep.length < total ? keep.length + " of " + total + " courses" : total + (total === 1 ? " course" : " courses")));
    $("shownText").hidden = uiGrids();

    var chips = activeFilters();
    CBMGrid.filterChips($("chips"), chips, function (key) { $(key).value = ""; remember(); draw(); }, clearFilters);

    var none = $("noneBox");
    none.hidden = keep.length > 0;
    $("grid").hidden = !keep.length;
    if (!total) {
      $("noneText").textContent = "There is no training for the applications you use yet.";
      $("noneClearSearch").hidden = true;
      $("noneClearFilters").hidden = true;
    } else if (!keep.length) {
      var what = [];
      if ($("search").value.trim()) what.push("\u201c" + $("search").value.trim() + "\u201d");
      chips.forEach(function (ch) { what.push(ch.label); });
      $("noneText").textContent = "No course matches " + what.join(" with ") + ".";
      $("noneClearSearch").hidden = false;
      $("noneClearFilters").hidden = false;
    }
  }

  // --- the preview pane -----------------------------------------------------------
  function find(id) {
    for (var i = 0; i < data.courses.length; i++) if (data.courses[i].id === id) return data.courses[i];
    return null;
  }

  function select(id) {
    selectedId = id;
    Array.prototype.forEach.call(document.querySelectorAll("#rows tr"), function (tr) {
      var on = tr.dataset.course === id;
      tr.classList.toggle("is-open", on);
      tr.setAttribute("aria-selected", on ? "true" : "false");
    });
    paintPane();
  }

  function fact(label, value) {
    var d = el("div", "tcg__fact");
    d.appendChild(el("span", "tcg__label", label));
    if (value instanceof Node) d.appendChild(value);
    else d.appendChild(el("span", "tcg__value", value));
    return d;
  }
  function list(items) {
    var ul = el("ul", "tcg__list");
    items.forEach(function (t) { ul.appendChild(el("li", "", t)); });
    return ul;
  }
  function heading(text) { return el("h3", "tcg__h", text); }

  function paintPane() {
    var c = selectedId && find(selectedId);
    $("paneEmpty").hidden = !!c;
    var box = $("paneBody");
    box.hidden = !c;
    box.textContent = "";
    if (!c) return;

    var head = el("div", "tcg__panehead");
    var h = el("h2", "tcg__panetitle", c.title);
    h.id = "paneTitle";
    head.appendChild(h);
    var marks = el("div", "tcg__marks");
    if (c.draft) marks.appendChild(pill("navy", "Draft"));
    if (c["new"]) marks.appendChild(pill("navy", "New"));
    if (c.updated) marks.appendChild(pill("amber", "Updated"));
    if (marks.firstChild) head.appendChild(marks);
    var acts = el("div", "tcg__paneacts");
    acts.appendChild(startButton(c, "cbm-action"));
    acts.appendChild(otherActions(c));
    head.appendChild(acts);
    box.appendChild(head);

    if (c.summary) box.appendChild(el("p", "tcg__about", c.summary));
    if (c.updated && c.change) box.appendChild(fact("What changed", c.change));

    var facts = el("div", "tcg__facts");
    facts.appendChild(fact("Status", statusWords(c)));
    facts.appendChild(fact("Reminder", c.reminder.words || "None"));
    facts.appendChild(fact("Length", fmtLength(c.minutes) || "Not set"));
    facts.appendChild(fact("Revision", c.revision + (c.draft ? ", a draft" : "")));
    facts.appendChild(fact("Applications", list(c.applicationNames || [])));
    facts.appendChild(fact("Teams", list(c.teams || [])));
    box.appendChild(facts);

    box.appendChild(heading("Your history"));
    if (c.history && c.history.length) box.appendChild(historyList(c));
    else box.appendChild(el("p", "tcg__muted", "You have not completed this course yet."));

    var outlineBox = el("div", "tcg__outline");
    box.appendChild(outlineBox);
    paintOutline(c, outlineBox);
  }

  function paintOutline(c, host) {
    var got = outlines[c.id];
    if (got) { drawOutline(got, host); return; }
    var p = api("/" + encodeURIComponent(c.id) + "/outline").then(function (o) {
      outlines[c.id] = o;
      if (selectedId === c.id) drawOutline(o, host);
    }).catch(function () {
      host.textContent = "";
      host.appendChild(el("p", "", "The outline of this course could not load."));
      var again = el("button", "cbm-action--second", "Try again");
      again.type = "button";
      again.addEventListener("click", function () { paintOutline(c, host); });
      host.appendChild(again);
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(host, p);
  }

  function drawOutline(o, host) {
    host.textContent = "";
    host.appendChild(heading("What it covers"));
    // The section and step titles carry their own numbers (1., 1.1).
    var ol = el("ul", "tcg__sections");
    (o.sections || []).forEach(function (s) {
      var li = el("li");
      li.appendChild(el("span", "tcg__section", s.title));
      if (s.steps && s.steps.length) li.appendChild(list(s.steps));
      ol.appendChild(li);
    });
    host.appendChild(ol);
    host.appendChild(heading("Changes"));
    if (!o.changes || !o.changes.length) {
      host.appendChild(el("p", "tcg__muted", "This course has no change log."));
      return;
    }
    var ul = el("ul", "tcg__changes");
    o.changes.forEach(function (ch) {
      var li = el("li");
      li.appendChild(el("span", "tcg__changehead", "Revision " + ch.revision + (ch.date ? ", " + fmtDate(dayIso(ch.date), ch.date) : "")));
      li.appendChild(el("span", "", ch.change));
      ul.appendChild(li);
    });
    host.appendChild(ul);
  }

  // The change log's day is MM-DD-YY; CBMFormat reads YYYY-MM-DD.
  function dayIso(d) {
    var m = /^(\d{2})-(\d{2})-(\d{2})$/.exec(d || "");
    return m ? "20" + m[3] + "-" + m[1] + "-" + m[2] : "";
  }

  // --- loading ------------------------------------------------------------------------
  function appParam() {
    try { return new URLSearchParams(window.location.search).get("app") || ""; } catch (_) { return ""; }
  }

  function fill() {
    options($("fApp"), union("applicationNames").concat(
      data.appName && union("applicationNames").indexOf(data.appName) < 0 ? [data.appName] : []));
    options($("fTeam"), union("teams"));
  }

  // After a restart or a reminder: read the list again and keep the
  // filters, the search and the selected row.
  function reload() {
    var p = api("/center?app=" + encodeURIComponent(appParam())).then(function (d) {
      data = d;
      fill();
      draw();
      if (selectedId && !find(selectedId)) selectedId = "";
      paintPane();
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("gridBox"), p);
    return p.catch(function () {
      message("Training center", "The list could not be read again. Reload the page to see your courses as they are now.");
    });
  }

  function fail(text) {
    $("msgText").textContent = text;
    $("msgView").hidden = false;
    $("listView").hidden = true;
    $("signin").hidden = true;
  }

  function start() {
    $("msgView").hidden = true;
    var p = api("/center?app=" + encodeURIComponent(appParam())).then(function (d) {
      data = d;
      $("signin").hidden = true;
      $("userBar").hidden = false;
      $("whoName").textContent = d.user.name;
      // The report team's way in (TC2): shown only to them.
      $("reportLink").hidden = !d.reportAllowed;
      $("listView").hidden = false;
      // The starting filter (TCG1, TCG5): the Application named by the
      // address, nothing else; the remembered filters arrive from the grid
      // (onFilters) on a visit without one.
      FILTERS.forEach(function (f) { $(f.id).value = ""; });
      $("search").value = "";
      fill();
      $("fApp").value = d.appName || "";
      if (!grid) {
        grid = CBMGrid.enhance($("grid"), {
          key: "courses.center",
          // The sort line under the table, inside the grid's box, never
          // between the grid and the preview pane.
          statusAfter: $("grid"),
          // UI-37: two-line rows, minimum widths by each heading's data-kind,
          // sideways scrolling with Course and the buttons pinned, widths per
          // kind of screen.
          fit: true,
          sort: [{ col: "teams", dir: "asc" }, { col: "status", dir: "asc" }, { col: "course", dir: "asc" }],
          total: function () { return data ? data.courses.length : 0; },
          onFilters: recall,
        });
        // The preview toggle (UI-37): the pane stays while the grid can show
        // its Course column, then closes until the member opens it again.
        if (window.CBMSplit) CBMSplit.attach($("gridBox"), $("pane"), {
          key: "courses.center", initial: 420, min: 300, max: 900, label: "Resize the course preview",
          toggle: $("paneToggle"),
          minLeft: function () {
            var th = $("grid").tHead && $("grid").tHead.rows[0].cells[0];
            return (th ? th.offsetWidth : 200) + 24;
          },
        });
      }
      draw();
      paintPane();
    }).catch(function (e) {
      if (e.status === 401) {
        $("userBar").hidden = true;
        $("signin").hidden = false;
        CBMSignIn.mount($("signin"), { title: "Sign in to see your training", onSignedIn: start });
        return;
      }
      if (e.status === 404) { fail("Training is not available on this system yet."); return; }
      fail("Your training could not load. " + (e.status ? "Try again in a minute." : "Check your connection, then try again."));
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(document.querySelector(".tc"), p);
  }

  // Sign out, as in every other application: the portal ends the session.
  $("logoutBtn").addEventListener("click", function () {
    fetch("/api/portal/logout", { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" }, body: "{}" })
      .catch(function () {})
      .then(function () { location.href = "/"; });
  });
  // My training record (training center decision 10): every completion, printable.
  $("recordBtn").addEventListener("click", function () { location.href = "/courses/record"; });
  // Show all my training (decision 5): every filter and the search cleared.
  $("showAllBtn").addEventListener("click", function () {
    FILTERS.forEach(function (f) { $(f.id).value = ""; });
    remember();
    $("search").value = "";
    if (data) draw();
  });
  FILTERS.forEach(function (f) { $(f.id).addEventListener("change", function () { remember(); if (data) draw(); }); });
  var typing = null;
  $("search").addEventListener("input", function () {
    clearTimeout(typing);
    typing = setTimeout(function () { if (data) draw(); }, 200);
  });
  $("searchClear").addEventListener("click", function () { clearSearch(); $("search").focus(); });
  $("noneClearSearch").addEventListener("click", clearSearch);
  $("noneClearFilters").addEventListener("click", clearFilters);
  $("retryBtn").addEventListener("click", start);
  start();
})();
