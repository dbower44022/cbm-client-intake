/* My reports (prds/central-services-plan.md CS18 to CS20; phase 5).
 *
 * Two tabs over the shared grid, each with the one shared toolbar and filter
 * panel (UI-5, UI-22, UI-31, /shared/gridbar.js): this file declares the
 * filters and writes no filter control, count, Clear or drop-down of its own.
 *   My reports: the member's own reports in full, those saved here and not
 *     yet sent shown as "Waiting to send" (CS20). A double-click, the title
 *     or View report opens one: what they wrote, where it stands, and the
 *     conversation, where they answer the support team (CS18). Opening it
 *     tells the central system they have seen it, which starts a question's
 *     30-day clock (CS13).
 *   Across the network: every triaged report, by its one-line summary only
 *     (CS19). A report opens in a pop-up with Follow, This is my problem too,
 *     Withdraw my support and Stop following. A member sees only their own
 *     support, never a count (stop 5a, decision 1).
 *
 * With two central systems (Production and Testing, #169, CM7) My reports
 * holds the member's reports from both, with the Sent to column and filter,
 * and every request and link names the report's own system. Across the
 * network is production's alone. The server says so with `systems`; a
 * chapter has one system and sees none of this.
 *
 * The central system decides what a member may see; this page shows its
 * answer. When it cannot be reached, the page says so in words (CS20).
 * Buttons are never disabled or hidden (UI-8); every action opens a pop-up
 * (UI-10, UI-18). */
(function () {
  "use strict";

  var API = "/reporting/api";
  var STATUS_TONE = {
    waiting: "amber", refused: "red", needs_info: "amber", "new": "navy",
    confirmed: "navy", under_review: "navy", approved: "navy", scheduled: "navy", planned: "navy",
    fixed: "green", built: "green",
    cant_reproduce: "grey", as_designed: "grey", duplicate: "grey", declined: "grey",
  };
  var CLOSED = ["fixed", "built", "cant_reproduce", "as_designed", "duplicate", "declined"];

  var mine = null;       // {waiting, reports, unavailable, features}
  var net = null;        // {reports, unavailable, features}
  var view = "mine";
  var current = null;    // the open report
  var selected = { mine: null, network: null };
  var grids = {};

  function twoSystems() { return !!(mine && mine.systems); }
  /* A row is known by its system and its id. A link without a system is an
     older one and means the first connection, `central`. */
  function keyOf(r) { return twoSystems() ? (r.destination || "central") + ":" + r.id : r.id; }
  function inSystem(system) { return system ? "?system=" + encodeURIComponent(system) : ""; }
  function reportLink(r) {
    return "?report=" + encodeURIComponent(r.id) + (r.destination && twoSystems() ? "&system=" + encodeURIComponent(r.destination) : "");
  }

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function api(path, opts) {
    opts = opts || {};
    opts.credentials = "same-origin";
    opts.headers = { Accept: "application/json" };
    if (opts.body && typeof opts.body !== "string") {
      opts.body = JSON.stringify(opts.body);
      opts.headers["Content-Type"] = "application/json";
    }
    return fetch(API + path, opts).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) {
        if (r.status === 401) { location.href = "/?next=" + encodeURIComponent(location.pathname + location.search); throw new Error("Sign in again."); }
        if (!r.ok) {
          var e = new Error((d && d.detail) || ("The application answered " + r.status + ". Try again in a few minutes."));
          e.status = r.status;
          throw e;
        }
        return d;
      });
    });
  }

  /* --- pop-ups (UI-18): the shared one where the page has it -------------------------------- */
  function popup(opts) {
    if (window.CBMDialog && CBMDialog.open) return CBMDialog.open(opts);
    var dlg = el("dialog", "rr__dlg");
    dlg.appendChild(el("h2", "rr__dlgtitle", opts.title));
    var body = el("div", "rr__dlgbody");
    if (typeof opts.body === "string") body.appendChild(el("p", null, opts.body)); else if (opts.body) body.appendChild(opts.body);
    dlg.appendChild(body);
    var say = el("p", "rr__dlgsay"); say.hidden = true; dlg.appendChild(say);
    var foot = el("div", "rr__dlgfoot");
    var handle = {
      say: function (t) { say.textContent = t || ""; say.hidden = !t; },
      close: function () { dlg.close(); dlg.remove(); if (opts.onClose) opts.onClose(); },
    };
    (opts.actions || []).forEach(function (a) {
      var b = el("button", "cbm-button" + (a.main ? "" : " cbm-button--secondary"), a.label); b.type = "button";
      b.addEventListener("click", function () {
        handle.say("");
        Promise.resolve(a.run(handle)).then(function (keep) { if (keep !== false) handle.close(); },
          function (err) { handle.say(err && err.message ? err.message : String(err)); });
      });
      foot.appendChild(b);
    });
    var c = el("button", "cbm-button cbm-button--secondary rr__close", opts.close || "Cancel"); c.type = "button";
    c.addEventListener("click", handle.close);
    foot.appendChild(c);
    dlg.appendChild(foot);
    dlg.addEventListener("cancel", function (ev) { ev.preventDefault(); handle.close(); });
    document.body.appendChild(dlg);
    dlg.showModal();
    return handle;
  }
  function message(title, text) {
    if (window.CBMDialog && CBMDialog.message) return CBMDialog.message({ title: title, text: text });
    popup({ title: title, body: text, close: "Close" });
  }

  /* --- words --------------------------------------------------------------------------------- */
  function statusWord(r) {
    return el("span", "rr__status rr__status--" + (STATUS_TONE[r.status] || "navy"), r.statusWords || r.status);
  }
  function when(stamp) {
    if (!stamp) return "";
    if (window.CBMFormat && CBMFormat.dateTime) return CBMFormat.dateTime(stamp);
    var d = new Date(stamp);
    return isNaN(d) ? String(stamp) : d.toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
  }
  function release(r) {
    if (r.shippedVersion) return (r.status === "built" ? "Built" : "Fixed") + " in " + r.shippedVersion
      + (r.liveWords ? ". " + r.liveWords : "");
    return r.targetWords || "";
  }
  function closed(r) { return CLOSED.indexOf(r.status) >= 0; }

  /* --- loading ------------------------------------------------------------------------------- */
  function showMessage(text) {
    $("listView").hidden = true; $("reportView").hidden = true;
    $("msgText").textContent = text; $("msgView").hidden = false;
  }
  function note(text) {
    $("unavailable").textContent = text || "";
    $("unavailable").hidden = !text;
  }
  function loadMine() {
    var p = api("/mine").then(function (d) { mine = d; });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("mineView"), p);
    return p;
  }
  function loadNetwork() {
    var p = api("/network").then(function (d) { net = d; });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("networkView"), p);
    return p;
  }
  function boot() {
    $("msgView").hidden = true;
    Promise.all([loadMine(), loadNetwork()]).then(function () {
      $("listView").hidden = false;
      var q = new URLSearchParams(location.search);
      if (q.get("report")) openReport(q.get("report"), true, q.get("system"));
      else show(q.get("view") === "network" ? "network" : "mine", true);
    }).catch(function (e) {
      showMessage(e.status === 404 ? "My reports is not switched on for this chapter. Ask your chapter's administrator."
        : "My reports could not load: " + e.message);
    });
  }

  function show(which, noPush) {
    view = which;
    $("reportView").hidden = true; $("listView").hidden = false;
    ["mine", "network"].forEach(function (k) {
      var tab = $(k === "mine" ? "tabMine" : "tabNetwork");
      tab.setAttribute("aria-selected", k === which ? "true" : "false");
      tab.classList.toggle("is-active", k === which);
      $(k + "View").hidden = k !== which;
    });
    if (!noPush) history.pushState({}, "", location.pathname + (which === "network" ? "?view=network" : ""));
    if (which === "mine") { note(mine && mine.unavailable); drawMine(); }
    else { note(net && net.unavailable); drawNetwork(); }
  }

  /* --- the grids' toolbars and filters (UI-5, UI-22, UI-31: declared here, drawn by gridbar.js) --- */
  function mineRows() { return mine ? (mine.waiting || []).concat(mine.reports || []) : []; }
  function netRows() { return (net && net.reports) || []; }
  function canFollow() { return !!(net && net.features && net.features.follow); }

  var KIND_OPTIONS = [{ value: "problem", label: "Problem" }, { value: "idea", label: "Idea" }];
  /* Open and Closed, then each status the list holds, in the central system's words. */
  function statusOptions(list) {
    var seen = {};
    list.forEach(function (r) { seen[r.status] = r.statusWords || r.status; });
    return [{ value: "open", label: "Open" }, { value: "closed", label: "Closed" }]
      .concat(Object.keys(seen).sort().map(function (k) { return { value: k, label: seen[k] }; }));
  }
  /* Each filter takes several values (#139; one value while the setting
     FILTER_SEVERAL is off): a report passes when it fits ANY ticked choice,
     a group and a value together included, such as Open with Fixed. A test
     is handed one text (the setting off) or the whole list of ticked values
     (on), so each reads its value through CBMGridBar.listOf. */
  function statusPasses(r, value) {
    return CBMGridBar.listOf(value).some(function (v) {
      return v === "open" ? !closed(r) : v === "closed" ? closed(r) : r.status === v;
    });
  }
  function followPasses(r, value) {
    return CBMGridBar.listOf(value).some(function (v) {
      return v === "following" ? !!r.following : v === "supporting" ? !!r.supporting : v === "mine" ? !!r.yours : false;
    });
  }
  var FOLLOW_VIEWS = [{ value: "following", label: "Reports I follow" }, { value: "supporting", label: "Reports I support" },
    { value: "mine", label: "My own reports" }];
  function followKnown(v) { return FOLLOW_VIEWS.some(function (o) { return o.value === v; }); }
  /* Offered only with two central systems. */
  var SENT_TO = { key: "destination", label: "Sent to", kind: "several", field: "destination",
    options: [{ value: "production", label: "Production" }, { value: "central", label: "Testing" }],
    when: function () { return !!(mine && mine.systems); } };
  var MINE_FILTERS = [
    { key: "kind", label: "Kind", kind: "several", was: "one", field: "kind", options: KIND_OPTIONS },
    { key: "status", label: "Status", kind: "several", was: "one", test: statusPasses,
      options: function () { return statusOptions(mineRows()); } },
  ];
  var NETWORK_FILTERS = [
    { key: "kind", label: "Kind", kind: "several", was: "one", field: "kind", options: KIND_OPTIONS },
    { key: "status", label: "Status", kind: "several", was: "one", test: statusPasses,
      options: function () { return statusOptions(netRows()); } },
    // Offered only where the central system offers following (API 1.4).
    // Its choices are views that do not cover every report, so with all
    // three boxes ticked it still filters: only the reports the member
    // follows, supports or wrote show, and the grid says "Filtered by:
    // Following" (Doug's ruling FM5, 12-16-26; UI-31). The shared toolbar
    // reads every box of a fixed list as no filter, so the choices are given
    // by a function, on purpose; `views: true` is read by no script, it marks
    // the exception for tests/test_filter_several_views.py.
    { key: "follow", label: "Following", kind: "several", was: "one", when: canFollow, test: followPasses, views: true,
      options: function () { return FOLLOW_VIEWS; } },
  ];
  /* What the shared toolbar does for a fixed list and not for a list given
     by a function is done here (FM5): a value outside the list, in the page's
     address or in the member's memory, is dropped. In the address an unknown
     value becomes a blank in its place, so the address still names the filter
     for the visit and the first value still decides while the setting is off. */
  function knownAddress(key, known) {
    var a = CBMGridBar.addressValues(window.location ? window.location.search : "");
    if (a[key] != null && a[key] !== "") {
      a[key] = [].concat(a[key]).map(function (v) { return known(String(v)) ? String(v) : ""; });
    }
    return a;
  }
  function dropUnknown(bar, key, known) {
    var had = CBMGridBar.listOf(bar.get(key)), ok = had.filter(known);
    if (ok.length !== had.length) bar.set(key, ok, true);
  }
  MINE_FILTERS.unshift(SENT_TO);
  var specs = {};
  function sentToColumn() {
    var th = el("th", null, "Sent to");
    th.dataset.col = "sentto"; th.dataset.kind = "name";
    $("mineGrid").tHead.rows[0].insertBefore(th, $("mineGrid").tHead.rows[0].cells[1]);
  }
  function gridOf(which) {
    if (!grids[which]) {
      if (which === "mine" && twoSystems()) sentToColumn();
      specs[which] = { host: $(which + "Bar"), noun: "report|reports", actions: $(which + "Actions"),
        filters: which === "mine" ? MINE_FILTERS : NETWORK_FILTERS,
        onChange: function () { which === "mine" ? drawMine() : drawNetwork(); } };
      if (which === "network") specs[which].address = function () { return knownAddress("follow", followKnown); };
      grids[which] = CBMGrid.enhance($(which + "Grid"), { key: "reporting." + which, toolbar: specs[which] });
      // Registered first, so it runs before any drawing waits on `ready`.
      if (which === "network") grids[which].bar.ready.then(function (bar) { dropUnknown(bar, "follow", followKnown); });
    }
    return grids[which];
  }
  /* After a grid's rows are drawn: the search reads what the grid shows, and
     the toolbar says the count and, where nothing is left, why (UI-29). */
  function drawn(which, body, total, emptyText) {
    var g = grids[which];
    specs[which].empty = emptyText;
    var shown = g.bar.prune(body);
    g.refresh();
    g.bar.drawn({ shown: shown, total: total, tbody: body });
  }
  function cell(tr, content, sortValue) {
    var td = el("td");
    if (content instanceof Node) td.appendChild(content); else td.textContent = content == null ? "" : content;
    if (sortValue != null) td.dataset.sort = String(sortValue);
    tr.appendChild(td);
    return td;
  }
  function choose(which, id) {   // My reports by keyOf, Across the network by id
    selected[which] = id;
    $(which + "Rows").querySelectorAll("tr").forEach(function (tr) { tr.classList.toggle("is-selected", tr.dataset.id === id); });
  }

  /* The member's remembered filters are in place before the rows are drawn. */
  function drawMine() { gridOf("mine").bar.ready.then(paintMine); }
  function paintMine() {
    var list = mineRows(), g = grids.mine, body = $("mineRows");
    body.innerHTML = "";
    list.forEach(function (r) {
      if (!g.bar.test(r)) return;
      var tr = el("tr"); tr.dataset.id = keyOf(r);
      if (keyOf(r) === selected.mine) tr.classList.add("is-selected");
      var a = el("a", "rr__name", r.title || r.reference); a.href = reportLink(r);
      a.addEventListener("click", function (ev) { ev.preventDefault(); openReport(r.id, false, r.destination); });
      cell(tr, a, (r.title || "").toLowerCase());
      if (twoSystems()) cell(tr, r.sentTo);
      cell(tr, r.kindWords, r.kind);
      var st = el("span"); st.appendChild(statusWord(r));
      if (r.waitingOnYou) { st.appendChild(document.createTextNode(" ")); st.appendChild(el("span", "rr__status rr__status--amber", "Waiting for your answer")); }
      cell(tr, st, r.statusWords);
      cell(tr, release(r), r.targetDate || r.shippedVersion || "");
      cell(tr, when(r.filedAt || r.receivedAt), r.filedAt || r.receivedAt || "");
      cell(tr, r.reference);
      cell(tr, r.summary || (r.waiting ? "" : r.status === "new" ? "Not triaged yet" : ""));
      tr.addEventListener("click", function () { choose("mine", keyOf(r)); });
      tr.addEventListener("dblclick", function () { openReport(r.id, false, r.destination); });
      body.appendChild(tr);
    });
    drawn("mine", body, list.length, mine && mine.unavailable && !(mine.waiting || []).length
      ? "Your reports cannot be shown while central services are unavailable."
      : "You have not sent a report yet. To send one, open Help on any page, or press F1, and click Report a defect or Request an enhancement.");
  }

  function drawNetwork() { gridOf("network").bar.ready.then(paintNetwork); }
  function paintNetwork() {
    var list = netRows(), g = grids.network, body = $("networkRows");
    body.innerHTML = "";
    list.forEach(function (r) {
      if (!g.bar.test(r)) return;
      var tr = el("tr"); tr.dataset.id = r.id;
      if (r.id === selected.network) tr.classList.add("is-selected");
      var a = el("a", "rr__name", r.summary); a.href = "#";
      a.addEventListener("click", function (ev) { ev.preventDefault(); openSummary(r.id); });
      cell(tr, a, (r.summary || "").toLowerCase());
      cell(tr, r.kindWords, r.kind);
      cell(tr, statusWord(r), r.statusWords);
      cell(tr, release(r), r.targetDate || r.shippedVersion || "");
      cell(tr, r.yours ? "Your report" : r.supporting ? "You support this" : r.following ? "Following" : "");
      cell(tr, r.reference);
      tr.addEventListener("click", function () { choose("network", r.id); });
      tr.addEventListener("dblclick", function () { openSummary(r.id); });
      body.appendChild(tr);
    });
    drawn("network", body, list.length, net && net.unavailable
      ? "The network's reports cannot be shown while central services are unavailable."
      : "No report has been triaged yet. A report appears here once the support team has written its summary.");
  }

  /* --- one of the member's own reports (CS18) ------------------------------------------------ */
  function findMine(id, system) {
    return mineRows().filter(function (r) {
      return r.id === id && (!twoSystems() || r.destination === (system || "central"));
    })[0] || null;
  }
  function openReport(id, noPush, system) {
    var r = findMine(id, system);
    if (!r) {
      // A Reminder may name a report the member follows, not one of theirs.
      var s = netRows().filter(function (x) { return x.id === id && (!net.system || net.system === (system || "central")); })[0];
      show(s ? "network" : "mine", true);
      if (s) openSummary(id);
      else message("Report not found", mine && mine.unavailable ? mine.unavailable
        : "This report does not exist or you do not have access to it.");
      return;
    }
    current = r;
    if (!noPush) history.pushState({}, "", location.pathname + reportLink(r));
    drawReport();
    if (!r.waiting) {
      api("/reports/" + encodeURIComponent(id) + "/seen" + inSystem(r.destination), { method: "POST" })
        .then(function (d) { if (d && d.report) { var now = replaceMine(d.report, r); if (current && keyOf(current) === keyOf(r)) { current = now; drawReport(); } } })
        .catch(function () { /* seen is best-effort; the report is shown either way */ });
    }
  }
  /* The central system's newer answer in place of `old`, still marked with
     where it was sent. Returns it. */
  function replaceMine(rep, old) {
    if (old.destination) rep = Object.assign({}, rep, { destination: old.destination, sentTo: old.sentTo });
    mine.reports = (mine.reports || []).map(function (x) { return keyOf(x) === keyOf(old) ? rep : x; });
    return rep;
  }
  function drawReport() {
    var r = current;
    $("listView").hidden = true; $("msgView").hidden = true; $("reportView").hidden = false;
    $("rTitle").textContent = r.title || r.reference;
    var facts = $("rFacts"); facts.innerHTML = "";
    facts.appendChild(statusWord(r));
    [r.kindWords, r.reference, twoSystems() ? "Sent to " + r.sentTo : "", release(r), r.filedAt ? "Sent " + when(r.filedAt) : ""].filter(Boolean)
      .forEach(function (t) { facts.appendChild(document.createTextNode(" · " + t)); });
    var wait = $("rWaiting");
    wait.textContent = r.waiting ? r.waitingWords
      : r.waitingOnYou ? "The support team asked you a question. The report waits for your answer: use Reply."
      : r.status === "new" ? "The support team has not looked at this report yet." : "";
    wait.hidden = !wait.textContent;
    var dl = $("rAnswers"); dl.innerHTML = "";
    [["Summary, as other members see it", r.summary], ["What were you trying to do?", r.trying],
     ["What happened?", r.happened], ["What did you expect?", r.expected]].forEach(function (q) {
      if (q[0].indexOf("Summary") === 0 && !q[1]) return;
      dl.appendChild(el("dt", null, q[0]));
      dl.appendChild(el("dd", q[1] ? null : "rr__none", q[1] || "Not answered"));
    });
    var talk = $("rTalk"); talk.innerHTML = "";
    var conv = r.conversation || [];
    if (!conv.length) talk.appendChild(el("li", "rr__none", r.waiting ? "The conversation opens once the report is sent." : "No messages yet."));
    conv.forEach(function (m) {
      var li = el("li", "rr__msg rr__msg--" + (m.from === "you" ? "you" : "support"));
      li.appendChild(el("div", "rr__msgwho", (m.from === "you" ? "You" : "The support team") + (m.question ? ", a question" : "") + " · " + when(m.at)));
      li.appendChild(el("div", "rr__msgtext", m.text));
      talk.appendChild(li);
    });
  }
  function reply() {
    var r = current;
    if (!r) return;
    if (r.waiting) { message("Reply", "This report has not reached the central system yet, so it has no conversation. It is sent as soon as the central system answers; you can reply then."); return; }
    var box = el("div");
    box.appendChild(el("label", "rr__label", "Your reply to the support team"));
    var ta = el("textarea", "rr__textarea"); ta.rows = 8; ta.maxLength = 4000;
    box.appendChild(ta);
    popup({
      title: "Reply about " + (r.title || r.reference), body: box,
      dirty: function () { return !!ta.value.trim(); },
      actions: [{ label: "Send reply", main: true, run: function (d) {
        if (!ta.value.trim()) { d.say("Write your reply first."); return false; }
        return api("/reports/" + encodeURIComponent(r.id) + "/reply" + inSystem(r.destination), { method: "POST", body: { text: ta.value } })
          .then(function (res) { current = replaceMine(res.report, r); drawReport(); });
      } }],
    });
    setTimeout(function () { ta.focus(); }, 50);
  }

  /* --- a triaged report across the network (CS19) ------------------------------------------- */
  function findNet(id) { return netRows().filter(function (r) { return r.id === id; })[0] || null; }
  function replaceNet(rep) {
    if (!net) return;
    net.reports = (net.reports || []).map(function (x) {
      return x.id === rep.id ? Object.assign({}, x, rep) : x;
    });
  }
  function follow(id, following, supporting) {
    return api("/reports/" + encodeURIComponent(id) + "/follow" + inSystem(net && net.system), { method: "POST",
      body: { following: following, supporting: supporting } }).then(function (res) {
      replaceNet(res.report); drawNetwork();
      return res.report;
    });
  }
  function openSummary(id) {
    var r = findNet(id);
    if (!r) { message("Report not found", "This report does not exist or you do not have access to it."); return; }
    choose("network", id);
    var box = el("div", "rr__summary");
    box.appendChild(el("p", "rr__summarytext", r.summary));
    var facts = el("p", "rr__facts");
    facts.appendChild(statusWord(r));
    [r.kindWords, r.reference, release(r)].filter(Boolean).forEach(function (t) { facts.appendChild(document.createTextNode(" · " + t)); });
    box.appendChild(facts);
    var state = r.yours ? "This is your own report. Open it under My reports to read it in full."
      : r.supporting ? "You support this report, so you also follow it."
      : r.following ? "You follow this report." : "";
    if (state) box.appendChild(el("p", "rr__state", state));
    var actions = [];
    if (r.yours) {
      actions.push({ label: "Open my report", main: true, run: function () { show("mine", true); openReport(id, false, net.system); } });
    } else if (!canFollow()) {
      box.appendChild(el("p", "rr__state", "Following reports arrives when the central system is updated."));
    } else if (r.supporting) {
      actions.push({ label: "Withdraw my support", run: function () { return follow(id, true, false); } });
      actions.push({ label: "Stop following", run: function () { return follow(id, false, false); } });
    } else if (r.following) {
      actions.push({ label: "This is my problem too", main: true, run: function () { return follow(id, true, true); } });
      actions.push({ label: "Stop following", run: function () { return follow(id, false, false); } });
    } else {
      actions.push({ label: "This is my problem too", main: true, run: function () { return follow(id, true, true); } });
      actions.push({ label: "Follow", run: function () { return follow(id, true, false); } });
    }
    popup({ title: r.kindWords + " " + r.reference, body: box, actions: actions, close: "Close" });
  }

  /* --- wiring -------------------------------------------------------------------------------- */
  function init() {
    $("tabMine").addEventListener("click", function () { show("mine"); });
    $("tabNetwork").addEventListener("click", function () { show("network"); });
    $("backBtn").addEventListener("click", function () { current = null; show("mine"); drawMine(); });
    $("replyBtn").addEventListener("click", reply);
    $("retryBtn").addEventListener("click", boot);
    $("viewMineBtn").addEventListener("click", function () {
      if (!selected.mine) message("View report", "Choose a report in the list first.");
      else {
        var r = mineRows().filter(function (x) { return keyOf(x) === selected.mine; })[0];
        openReport(r.id, false, r.destination);
      }
    });
    $("viewNetworkBtn").addEventListener("click", function () {
      if (!selected.network) message("View report", "Choose a report in the list first.");
      else openSummary(selected.network);
    });
    window.addEventListener("popstate", function () {
      var q = new URLSearchParams(location.search);
      if (q.get("report")) openReport(q.get("report"), true, q.get("system"));
      else show(q.get("view") === "network" ? "network" : "mine", true);
    });
    boot();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
