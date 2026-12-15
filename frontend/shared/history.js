/* The History panel — one record's changes, newest first (mentor login
 * integrity plan § 4.5; the server half is core/history.py).
 *
 *   var h = CBMHistory.mount(panelEl, { key: "mentoradmin.history" });
 *   h.load("/mentoradmin/api/mentors/" + id + "/history");   // on tab open
 *
 * One line per change: when (this browser's local time), who (a person, or
 * "System" and the job), where (which application, or "In the CRM
 * directly") and what, in one sentence. A line that carries values opens to
 * show each field's old and new value.
 *
 * The toolbar, the filter panel, the count, the search and nothing-found are
 * the shared ones (/shared/gridbar.js; UI-31, prds/grid-standard-plan.md):
 * this file DECLARES its filters and writes no control of its own. A record's
 * History filters in the browser, over what the server sent: When (steps),
 * Person, Kind of change. The member's filters, sort and widths are
 * remembered per host (opts.key). The page must load /shared/gridbar.css,
 * /shared/dropmenu.js and /shared/gridbar.js before /shared/grid.js.
 *
 * The activity page uses the same panel with a Record column
 * (opts.withRecord), its own button in the toolbar (opts.actions) and
 * opts.server: its Person and Period filters are answered by the server, so
 * they take the place of this panel's own When and Person:
 *
 *   server: { filters: [ …specs with `param`… ],
 *             url: function (params) { return "/…?" + …; },  // null: nothing to ask
 *             idle: "Choose a person or a period.",           // said when url is null
 *             idleAction: { label: "Show the last 7 days", run: fn } }
 *
 * The server never sends a record id, raw data or a secret; this file only
 * draws what it is given. */
(function (root) {
  "use strict";

  // --- pure helpers (no DOM; tested under node) -------------------------------

  /* The steps of the When filter (UI-31: steps, never two typed dates). The
   * first four are the shared date steps; "Last year" is this panel's own,
   * because a record's history is read back further than most lists. */
  var WHEN_STEPS = [
    { value: "7", label: "Last 7 days" }, { value: "30", label: "Last 30 days" },
    { value: "90", label: "Last 90 days" }, { value: "year", label: "This year" },
    { value: "lastyear", label: "Last year" },
  ];

  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function dayOf(d) { return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); }

  /* A step as a range of local days, both ends included: {from, to} as
   * YYYY-MM-DD, or null for no step. "30" is the last 30 days up to today. */
  function stepRange(step, today) {
    var now = today ? new Date(today.getTime()) : new Date();
    if (step === "year") return { from: now.getFullYear() + "-01-01", to: now.getFullYear() + "-12-31" };
    if (step === "lastyear") return { from: (now.getFullYear() - 1) + "-01-01", to: (now.getFullYear() - 1) + "-12-31" };
    var n = parseInt(step, 10);
    if (!n || n < 0) return null;
    return { from: dayOf(new Date(now.getFullYear(), now.getMonth(), now.getDate() - n)), to: dayOf(now) };
  }

  /* Whether a line's moment falls inside a step, by this browser's local day. */
  function inStep(ln, step, today) {
    var r = stepRange(step, today);
    if (!r) return true;
    var d = new Date(ln.at);
    if (isNaN(d.getTime())) return false;
    var day = dayOf(d);
    return day >= r.from && day <= r.to;
  }

  /* A local day as the CRM's UTC stamp: the start of `ymd`, or the start of
   * the day after it (`end`). */
  function utcStamp(ymd, end) {
    var p = String(ymd).split("-").map(Number);
    var d = new Date(p[0], p[1] - 1, p[2] + (end ? 1 : 0));
    return d.toISOString().slice(0, 19).replace("T", " ");
  }

  /* "Jane Doe", or "System — nightly clean-up". */
  function personOf(ln) {
    return ln.job ? (ln.who + " — " + ln.job) : (ln.who || "");
  }

  function distinct(lines, fn) {
    var seen = {}, out = [];
    (lines || []).forEach(function (ln) {
      var v = fn(ln);
      if (v && !seen[v]) { seen[v] = true; out.push(v); }
    });
    return out.sort(function (a, b) { return a.localeCompare(b); });
  }

  function whenText(iso) {
    var d = new Date(iso);
    if (isNaN(d.getTime())) return "";
    return d.toLocaleString(undefined, { month: "short", day: "numeric", year: "numeric",
                                         hour: "numeric", minute: "2-digit" });
  }

  function csvCell(v) {
    var s = v == null ? "" : String(v);
    // A leading = + - @ would run as a formula in a spreadsheet.
    if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
    return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }

  /* The lines as CSV text, one row per field change (a line with no
   * changes is one row). Columns: When (UTC), Who, Where, Record, What,
   * Kind, Field, Old value, New value. */
  function toCsv(lines) {
    var head = ["When (UTC)", "Who", "Where", "Record", "What", "Kind", "Field", "Old value", "New value"];
    var rows = [head.map(csvCell).join(",")];
    (lines || []).forEach(function (ln) {
      var base = [ln.at, personOf(ln), ln.where, ln.record || "", ln.what, ln.kind];
      var ch = ln.changes && ln.changes.length ? ln.changes : [null];
      ch.forEach(function (c) {
        var cells = base.concat(c ? [c.field, c.from == null ? "" : c.from, c.to == null ? "" : c.to] : ["", "", ""]);
        rows.push(cells.map(csvCell).join(","));
      });
    });
    return rows.join("\r\n") + "\r\n";
  }

  // --- the panel ----------------------------------------------------------------

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function changesTable(ln) {
    var wrap = el("div", "cbm-hist__changes");
    if (!ln.valuesRecorded) {
      wrap.appendChild(el("p", "cbm-hist__note",
        "Old and new values were not recorded for this change — only which fields changed."));
    }
    // Not a nested <table>: the shared grid would take its headings and
    // rows for its own (review 5a). A three-column CSS grid of cells.
    var t = el("div", "cbm-hist__vals"); t.setAttribute("role", "table");
    function row(cells, head) {
      var r = el("div", "cbm-hist__vrow"); r.setAttribute("role", "row");
      cells.forEach(function (c) {
        var d = el("div", (head ? "cbm-hist__vhead" : "") + (c[1] ? " " + c[1] : ""), c[0]);
        d.setAttribute("role", head ? "columnheader" : "cell");
        r.appendChild(d);
      });
      t.appendChild(r);
    }
    row([["Field"], ["Old value"], ["New value"]], true);
    ln.changes.forEach(function (c) {
      var known = "to" in c;
      row([
        [c.field],
        [!known || !c.hasFrom ? "—" : (c.from === "" ? "blank" : c.from), known && c.hasFrom && c.from === "" ? "cbm-hist__blank" : ""],
        [!known ? "—" : (c.to === "" ? "blank" : c.to), known && c.to === "" ? "cbm-hist__blank" : ""],
      ], false);
    });
    wrap.appendChild(t);
    return wrap;
  }

  function whatCell(ln) {
    var td = el("td", "cbm-hist__what");
    if (ln.outcome && ln.outcome !== "Success") {
      td.appendChild(el("span", "cbm-hist__outcome", ln.outcome === "Failed" ? "Did not complete" : "Partly done"));
    }
    if (ln.changes && ln.changes.length) {
      var det = el("details");
      det.appendChild(el("summary", null, ln.what));
      det.appendChild(changesTable(ln));
      td.appendChild(det);
    } else {
      td.appendChild(document.createTextNode(ln.what));
    }
    return td;
  }

  /* What the search reads of a line: every column, and the fields and
   * values a line opens to show. */
  function lineText(ln) {
    var out = [whenText(ln.at), personOf(ln), ln.where, ln.record || "", ln.what, ln.kind || ""];
    (ln.changes || []).forEach(function (c) { out.push(c.field, c.from == null ? "" : c.from, c.to == null ? "" : c.to); });
    return out.join(" ");
  }

  function mount(panel, opts) {
    opts = opts || {};
    var withRecord = !!opts.withRecord;
    var server = opts.server || null;
    panel.classList.add("cbm-hist");
    panel.innerHTML = "";
    var barHost = el("div", "cbm-hist__bar");
    var msg = el("p", "cbm-hist__msg", "");
    var notes = el("div", "cbm-hist__notices");
    var table = el("table", "cbm-hist__table");
    var cols = [["when", "When"], ["who", "Who"], ["where", "Where"]];
    if (withRecord) cols.push(["record", "Record"]);
    cols.push(["what", "What"], ["kind", "Kind"]);
    var htr = el("tr");
    cols.forEach(function (c) {
      var th = el("th", null, c[1]); th.scope = "col"; th.dataset.col = c[0]; htr.appendChild(th);
    });
    var thead = el("thead"); thead.appendChild(htr); table.appendChild(thead);
    var tbody = el("tbody"); table.appendChild(tbody);
    table.hidden = true;
    panel.appendChild(barHost); panel.appendChild(notes); panel.appendChild(msg);
    panel.appendChild(table);

    var state = { lines: [], url: null, loaded: false };

    // --- the declared filters (UI-31) ---
    // A record's History holds every line, so its filters test each line in
    // the browser. Where the server answers per person and period (the
    // activity page), its filters stand in for When and Person here.
    var specs = (server ? (server.filters || []).slice() : [
      { key: "when", label: "When", kind: "steps", dates: true, options: WHEN_STEPS,
        test: function (ln, step) { return inStep(ln, step); } },
      // Person takes several values (#139; one while the setting
      // FILTER_SEVERAL is off): a line by any ticked person passes. The test
      // is handed one text or the whole list of ticked names.
      { key: "who", label: "Person", kind: "several", was: "one",
        options: function () { return distinct(state.lines, personOf); },
        test: function (ln, who) { return root.CBMGridBar.listOf(who).indexOf(personOf(ln)) >= 0; } },
    ]).concat([
      { key: "kind", label: "Kind of change", kind: "several",
        options: function () { return distinct(state.lines, function (l) { return l.kind; }); }, field: "kind" },
    ]);
    var idle = !!server;      // server: nothing has been asked yet
    var grid = root.CBMGrid.enhance(table, { key: opts.key || "history", sort: [{ col: "when", dir: "desc" }],
      toolbar: {
        host: barHost, noun: "change|changes", server: !!server, filters: specs, text: lineText,
        actions: opts.actions,
        // A record page's address belongs to the page; only the activity
        // page may be opened with this list's filters in its address.
        address: server ? undefined : false,
        empty: server && server.idle ? server.idle : (opts.emptyText || "No changes recorded yet."),
        emptyAction: server ? server.idleAction : undefined,
        // A filter the server answers asks it again; every other change is
        // drawn from the lines already here.
        onChange: function (view, info) { if (server && info.why !== "search") ask(false); else render(); },
      } });
    var bar = grid.bar;

    function shownLines() { return state.lines.filter(function (ln) { return bar.test(ln); }); }

    function render() {
      if (!state.loaded) return;
      var shown = shownLines();
      tbody.innerHTML = "";
      shown.forEach(function (ln) {
        var tr = el("tr");
        var w = el("td", "cbm-hist__when", whenText(ln.at)); w.dataset.sort = ln.at; tr.appendChild(w);
        tr.appendChild(el("td", null, personOf(ln)));
        tr.appendChild(el("td", ln.where === "In the CRM directly" ? "cbm-hist__crm" : null, ln.where));
        if (withRecord) tr.appendChild(el("td", null, ln.record || ""));
        tr.appendChild(whatCell(ln));
        tr.appendChild(el("td", null, ln.kind || ""));
        tbody.appendChild(tr);
      });
      msg.textContent = "";
      grid.refresh();
      // The server's answer is the whole list only for a record: across
      // records (the activity page) the whole is never known.
      bar.drawn({ shown: shown.length, total: server ? (idle ? 0 : null) : state.lines.length, tbody: tbody });
      if (opts.onRender) opts.onRender(shown);
    }

    function notice(text) { notes.appendChild(el("p", "cbm-hist__notice", text)); }
    function blank(text) {
      notes.innerHTML = ""; msg.textContent = text || ""; tbody.innerHTML = ""; table.hidden = true;
      var none = panel.querySelector(".cbm-bar__none"); if (none) none.hidden = true;
      var label = barHost.querySelector(".cbm-bar__label"); if (label) label.textContent = "";
    }

    var ticket = 0;  // only the latest load may draw (two quick clicks)
    async function load(url, force) {
      if (!force && url === state.url && state.loaded) { render(); return; }
      var mine = ++ticket;
      state.url = url; state.loaded = false; state.lines = [];
      blank("Loading…");
      try {
        var p = (root.CBMBusy ? root.CBMBusy.fetch(url) : fetch(url));
        if (root.CBMBusy && root.CBMBusy.loading) root.CBMBusy.loading(panel, p);
        var r = await p;
        var body = await r.json().catch(function () { return {}; });
        if (mine !== ticket) return;
        if (r.status === 401) {  // the portal signs in and comes back
          root.location.href = "/?next=" + encodeURIComponent(root.location.pathname + root.location.search);
          return;
        }
        if (!r.ok) throw new Error((body && body.detail) || ("Could not load the history (" + r.status + ")."));
        state.lines = body.lines || [];
        state.loaded = true; idle = false;
        if (body.actionHistory === false) notice("The applications' own history could not be read, so only the CRM's own record changes are listed.");
        if (body.crmNotes === false && !body.notice) notice("The CRM's own record changes could not be read, so only the applications' history is listed.");
        if (body.tracked === false && !withRecord) notice("Changes made in the CRM's own screens are listed only for fields the CRM tracks, and this record type has none yet.");
        if (body.truncated) notice(server ? "Only the most recent changes are listed. Choose a shorter period to see older ones."
          : "Only the most recent changes are listed.");
        if (body.notice) notice(body.notice);
        await bar.ready;
        if (mine !== ticket) return;
        bar.refresh();          // the Person and Kind choices follow the lines
        render();
      } catch (e) {
        if (mine !== ticket) return;
        state.loaded = false; state.url = null;
        blank(e.message);
      }
    }

    /* The activity page: ask the server for what its filters name. Nothing
     * to ask (no person and no period) is said in the grid's place. */
    function ask(force) {
      var url = server.url(bar.params());
      if (!url) {
        ticket++;
        state.url = null; state.lines = []; state.loaded = true; idle = true;
        blank("");
        render();
        return;
      }
      load(url, force);
    }
    if (server) bar.ready.then(function () { ask(true); });

    return { load: load, render: render, lines: function () { return state.lines; },
             filtered: shownLines, bar: bar };
  }

  root.CBMHistory = { mount: mount, personOf: personOf, toCsv: toCsv, whenText: whenText,
                      stepRange: stepRange, inStep: inStep, utcStamp: utcStamp, lineText: lineText,
                      WHEN_STEPS: WHEN_STEPS };
})(typeof window !== "undefined" ? window : globalThis);
