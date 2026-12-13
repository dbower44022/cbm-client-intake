/* My reports (prds/central-services-plan.md CS18 to CS20; phase 5).
 *
 * Two tabs over the shared grid (UI-5, UI-22, UI-31):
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
  var query = { mine: "", network: "" };
  var filters = { mine: { kind: "", status: "" }, network: { kind: "", status: "", follow: "" } };
  var grids = {};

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
      if (q.get("report")) openReport(q.get("report"), true);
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

  /* --- the grids (UI-5, UI-22, UI-31) -------------------------------------------------------- */
  function fillSelect(sel, label, options, value) {
    sel.innerHTML = "";
    var all = el("option", null, label + ": All"); all.value = ""; sel.appendChild(all);
    options.forEach(function (o) { var opt = el("option", null, label + ": " + o[1]); opt.value = o[0]; sel.appendChild(opt); });
    sel.value = options.some(function (o) { return o[0] === value; }) ? value : "";
    sel.classList.toggle("is-filtered", !!sel.value);
  }
  function statusOptions(list) {
    var seen = {};
    list.forEach(function (r) { seen[r.status] = r.statusWords || r.status; });
    return [["open", "Open"], ["closed", "Closed"]].concat(Object.keys(seen).sort().map(function (k) { return [k, seen[k]]; }));
  }
  function statusPasses(r, f) {
    if (!f) return true;
    if (f === "open") return !closed(r);
    if (f === "closed") return closed(r);
    return r.status === f;
  }
  function cell(tr, content, sortValue) {
    var td = el("td");
    if (content instanceof Node) td.appendChild(content); else td.textContent = content == null ? "" : content;
    if (sortValue != null) td.dataset.sort = String(sortValue);
    tr.appendChild(td);
    return td;
  }
  function matches(tr, words) {
    if (!words.length) return true;
    var hit = window.CBMGrid && CBMGrid.rowMatches ? CBMGrid.rowMatches(tr, words)
      : words.every(function (w) { return tr.textContent.toLowerCase().indexOf(w) >= 0; });
    if (hit && window.CBMGrid && CBMGrid.highlightRow) CBMGrid.highlightRow(tr, words);
    return hit;
  }
  function words(which) {
    return window.CBMGrid && CBMGrid.queryWords ? CBMGrid.queryWords(query[which])
      : query[which].toLowerCase().split(/\s+/).filter(Boolean);
  }
  function active(which) {
    var f = filters[which], labels = { kind: "Kind", status: "Status", follow: "Following" };
    return Object.keys(f).filter(function (k) { return f[k]; }).map(function (k) {
      var sel = $((which === "mine" ? "m" : "n") + k.charAt(0).toUpperCase() + k.slice(1));
      return { key: k, label: sel && sel.selectedIndex > 0 ? sel.options[sel.selectedIndex].text : labels[k] };
    });
  }
  function clearFilters(which) {
    Object.keys(filters[which]).forEach(function (k) { filters[which][k] = ""; });
    saveFilters(which);
    which === "mine" ? drawMine() : drawNetwork();
  }
  function saveFilters(which) {
    var g = grids[which];
    if (g && g.saveFilters) g.saveFilters(Object.assign({}, filters[which]));
  }
  function clearButton(which) {
    var host = $(which + "Clear");
    var act = active(which);
    if (window.CBMGrid && CBMGrid.filterChips) { CBMGrid.filterChips(host, act, function () {}, function () { clearFilters(which); }); return; }
    if (!host.firstChild) { var b = el("button", "cbm-button cbm-button--secondary", "Clear filters"); b.type = "button"; host.appendChild(b); }
    host.firstChild.onclick = function () {
      if (active(which).length) clearFilters(which);
      else message("Clear filters", "Nothing is filtered: the list already shows every report.");
    };
  }
  function empty(which, seen, total, emptyText) {
    var box = $(which + "Empty");
    box.innerHTML = ""; box.hidden = seen > 0;
    $(which + "Grid").hidden = seen === 0;
    if (seen) return;
    if (!total) { box.appendChild(el("p", null, emptyText)); return; }
    var act = active(which);
    box.appendChild(el("p", null, "No reports match" + (query[which] ? " “" + query[which] + "”" : "")
      + (act.length ? (query[which] ? " with " : " ") + act.map(function (f) { return f.label; }).join(" and ") : "") + "."));
    if (query[which]) {
      var cs = el("button", "cbm-button cbm-button--secondary", "Clear search"); cs.type = "button";
      cs.addEventListener("click", function () { query[which] = ""; $(which + "Search").value = ""; which === "mine" ? drawMine() : drawNetwork(); });
      box.appendChild(cs);
    }
    if (act.length) {
      var cf = el("button", "cbm-button cbm-button--secondary", "Clear filters"); cf.type = "button";
      cf.addEventListener("click", function () { clearFilters(which); });
      box.appendChild(cf);
    }
  }
  function enhance(which, key, total) {
    if (!window.CBMGrid) return;
    if (!grids[which]) {
      grids[which] = CBMGrid.enhance($(which + "Grid"), { key: key, noun: "report|reports", total: total,
        onFilters: function (f) {
          if (!f || typeof f !== "object") return;
          Object.keys(filters[which]).forEach(function (k) { filters[which][k] = f[k] || ""; });
          which === "mine" ? drawMine() : drawNetwork();
        } });
    } else if (grids[which].refresh) grids[which].refresh();
  }
  function choose(which, id) {
    selected[which] = id;
    $(which + "Rows").querySelectorAll("tr").forEach(function (tr) { tr.classList.toggle("is-selected", tr.dataset.id === id); });
  }

  function mineRows() { return mine ? (mine.waiting || []).concat(mine.reports || []) : []; }
  function drawMine() {
    var list = mineRows(), f = filters.mine;
    fillSelect($("mKind"), "Kind", [["problem", "Problem"], ["idea", "Idea"]], f.kind);
    fillSelect($("mStatus"), "Status", statusOptions(list), f.status);
    var body = $("mineRows"), w = words("mine"), seen = 0;
    body.innerHTML = "";
    list.forEach(function (r) {
      if (f.kind && r.kind !== f.kind) return;
      if (!statusPasses(r, f.status)) return;
      var tr = el("tr"); tr.dataset.id = r.id;
      if (r.id === selected.mine) tr.classList.add("is-selected");
      var a = el("a", "rr__name", r.title || r.reference); a.href = "?report=" + encodeURIComponent(r.id);
      a.addEventListener("click", function (ev) { ev.preventDefault(); openReport(r.id); });
      cell(tr, a, (r.title || "").toLowerCase());
      cell(tr, r.kindWords, r.kind);
      var st = el("span"); st.appendChild(statusWord(r));
      if (r.waitingOnYou) { st.appendChild(document.createTextNode(" ")); st.appendChild(el("span", "rr__status rr__status--amber", "Waiting for your answer")); }
      cell(tr, st, r.statusWords);
      cell(tr, release(r), r.targetDate || r.shippedVersion || "");
      cell(tr, when(r.filedAt || r.receivedAt), r.filedAt || r.receivedAt || "");
      cell(tr, r.reference);
      cell(tr, r.summary || (r.waiting ? "" : r.status === "new" ? "Not triaged yet" : ""));
      if (!matches(tr, w)) return;
      tr.addEventListener("click", function () { choose("mine", r.id); });
      tr.addEventListener("dblclick", function () { openReport(r.id); });
      body.appendChild(tr);
      seen++;
    });
    clearButton("mine");
    empty("mine", seen, list.length, mine && mine.unavailable && !(mine.waiting || []).length
      ? "Your reports cannot be shown while central services are unavailable."
      : "You have not sent a report yet. To send one, open Help on any page, or press F1, and click Report a defect or Request an enhancement.");
    enhance("mine", "reporting.mine", function () { return mineRows().length; });
  }

  function netRows() { return (net && net.reports) || []; }
  function drawNetwork() {
    var list = netRows(), f = filters.network, canFollow = !!(net && net.features && net.features.follow);
    fillSelect($("nKind"), "Kind", [["problem", "Problem"], ["idea", "Idea"]], f.kind);
    fillSelect($("nStatus"), "Status", statusOptions(list), f.status);
    $("nFollow").hidden = !canFollow;
    fillSelect($("nFollow"), "Following", [["following", "Reports I follow"], ["supporting", "Reports I support"], ["mine", "My own reports"]], f.follow);
    var body = $("networkRows"), w = words("network"), seen = 0;
    body.innerHTML = "";
    list.forEach(function (r) {
      if (f.kind && r.kind !== f.kind) return;
      if (!statusPasses(r, f.status)) return;
      if (f.follow === "following" && !r.following) return;
      if (f.follow === "supporting" && !r.supporting) return;
      if (f.follow === "mine" && !r.yours) return;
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
      if (!matches(tr, w)) return;
      tr.addEventListener("click", function () { choose("network", r.id); });
      tr.addEventListener("dblclick", function () { openSummary(r.id); });
      body.appendChild(tr);
      seen++;
    });
    clearButton("network");
    empty("network", seen, list.length, net && net.unavailable
      ? "The network's reports cannot be shown while central services are unavailable."
      : "No report has been triaged yet. A report appears here once the support team has written its summary.");
    enhance("network", "reporting.network", function () { return netRows().length; });
  }

  /* --- one of the member's own reports (CS18) ------------------------------------------------ */
  function findMine(id) { return mineRows().filter(function (r) { return r.id === id; })[0] || null; }
  function openReport(id, noPush) {
    var r = findMine(id);
    if (!r) {
      // A Reminder may name a report the member follows, not one of theirs.
      var s = netRows().filter(function (x) { return x.id === id; })[0];
      show(s ? "network" : "mine", true);
      if (s) openSummary(id);
      else message("Report not found", mine && mine.unavailable ? mine.unavailable
        : "This report does not exist or you do not have access to it.");
      return;
    }
    current = r;
    if (!noPush) history.pushState({}, "", location.pathname + "?report=" + encodeURIComponent(id));
    drawReport();
    if (!r.waiting) {
      api("/reports/" + encodeURIComponent(id) + "/seen", { method: "POST" })
        .then(function (d) { if (d && d.report) { replaceMine(d.report); if (current && current.id === id) { current = d.report; drawReport(); } } })
        .catch(function () { /* seen is best-effort; the report is shown either way */ });
    }
  }
  function replaceMine(rep) {
    if (!mine) return;
    mine.reports = (mine.reports || []).map(function (x) { return x.id === rep.id ? rep : x; });
  }
  function drawReport() {
    var r = current;
    $("listView").hidden = true; $("msgView").hidden = true; $("reportView").hidden = false;
    $("rTitle").textContent = r.title || r.reference;
    var facts = $("rFacts"); facts.innerHTML = "";
    facts.appendChild(statusWord(r));
    [r.kindWords, r.reference, release(r), r.filedAt ? "Sent " + when(r.filedAt) : ""].filter(Boolean)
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
        return api("/reports/" + encodeURIComponent(r.id) + "/reply", { method: "POST", body: { text: ta.value } })
          .then(function (res) { replaceMine(res.report); current = res.report; drawReport(); });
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
    return api("/reports/" + encodeURIComponent(id) + "/follow", { method: "POST",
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
    var canFollow = !!(net && net.features && net.features.follow);
    var actions = [];
    if (r.yours) {
      actions.push({ label: "Open my report", main: true, run: function () { show("mine", true); openReport(id); } });
    } else if (!canFollow) {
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
  function wireBar(which, prefix) {
    $(which + "Search").addEventListener("input", function () {
      query[which] = this.value; clearTimeout(this._t);
      var self = this;
      this._t = setTimeout(function () { which === "mine" ? drawMine() : drawNetwork(); self._t = null; }, 200);
    });
    $(which + "SearchClear").addEventListener("click", function () {
      query[which] = ""; $(which + "Search").value = ""; which === "mine" ? drawMine() : drawNetwork();
    });
    Object.keys(filters[which]).forEach(function (k) {
      var sel = $(prefix + k.charAt(0).toUpperCase() + k.slice(1));
      sel.addEventListener("change", function () {
        filters[which][k] = sel.value; saveFilters(which);
        which === "mine" ? drawMine() : drawNetwork();
      });
    });
  }
  function init() {
    $("tabMine").addEventListener("click", function () { show("mine"); });
    $("tabNetwork").addEventListener("click", function () { show("network"); });
    $("backBtn").addEventListener("click", function () { current = null; show("mine"); drawMine(); });
    $("replyBtn").addEventListener("click", reply);
    $("retryBtn").addEventListener("click", boot);
    $("viewMineBtn").addEventListener("click", function () {
      if (!selected.mine) message("View report", "Choose a report in the list first.");
      else openReport(selected.mine);
    });
    $("viewNetworkBtn").addEventListener("click", function () {
      if (!selected.network) message("View report", "Choose a report in the list first.");
      else openSummary(selected.network);
    });
    wireBar("mine", "m");
    wireBar("network", "n");
    window.addEventListener("popstate", function () {
      var q = new URLSearchParams(location.search);
      if (q.get("report")) openReport(q.get("report"), true);
      else show(q.get("view") === "network" ? "network" : "mine", true);
    });
    boot();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
