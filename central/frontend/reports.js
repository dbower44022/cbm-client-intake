/* Central services, phase 4 (prds/central-services-plan.md CS11, CS13 to
 * CS19): the report grid, a report's page and the committee's review.
 *
 * The grid: filters by kind, status, chapter, priority, owner and target
 * release, then one search over every column, then View report (UI-5,
 * UI-31); the member's filters, sort and widths come back on the next visit
 * through the shared grid. A report's page (UI-25, UI-36): its header with
 * the status as a coloured word and its key facts, Change status and Other
 * Actions ▾ on the right, and the tabs Overview, Details, Conversation,
 * Internal notes and History. Every action opens a pop-up; the server
 * decides who may do what (central/triage.py) and a refusal is shown in the
 * pop-up's foot in its words. Buttons are never disabled or hidden (UI-8). */
(function () {
  "use strict";

  var CS = window.CS;
  var el = CS.el;
  function $(id) { return document.getElementById(id); }

  var data = null;          // {reports, seesAll, me}
  var grid = null;
  var selected = null;
  var page = null;          // one report's payload
  var tab = "overview";
  var from = "reports";     // where Back returns
  var filters = { kind: "", status: "", chapter: "", priority: "", owner: "", target: "" };
  var query = "";

  var STATUS_TONE = { new: "navy", needs_info: "amber", confirmed: "navy", under_review: "navy",
    approved: "navy", scheduled: "navy", planned: "navy", fixed: "green", built: "green",
    cant_reproduce: "grey", as_designed: "grey", duplicate: "grey", declined: "grey" };
  var TABS = [["overview", "Overview"], ["details", "Details"], ["conversation", "Conversation"],
    ["notes", "Internal notes"], ["history", "History"]];
  var FIELD_WORDS = { status: "Status", summary: "Summary", priority: "Priority", owner_name: "Owner",
    target_date: "Target release", target_out_of_turn: "Out-of-turn release", shipped_version: "Shipped in",
    duplicate_of: "Duplicate of", kind: "Kind" };
  var STATUS_WORDS = { new: "New", confirmed: "Confirmed", scheduled: "Scheduled", fixed: "Fixed",
    cant_reproduce: "Can't reproduce", as_designed: "As designed", duplicate: "Duplicate",
    under_review: "Under review", approved: "Approved", planned: "Planned", built: "Built",
    declined: "Declined", needs_info: "Needs information" };
  var PRIORITY_WORDS = { critical: "Critical", high: "High", normal: "Normal", low: "Low" };

  function statusWord(status, words) {
    return el("span", "cs__status cs__status--" + (STATUS_TONE[status] || "navy"), words || STATUS_WORDS[status] || status);
  }
  /* A date with no time ("2026-12-20") is that day wherever the member is. */
  function dayWords(iso) {
    if (!iso) return "";
    var p = String(iso).slice(0, 10).split("-");
    var d = new Date(+p[0], +p[1] - 1, +p[2]);
    return window.CBMFormat ? CBMFormat.date(d) : d.toDateString();
  }
  function when(stamp) {
    if (!stamp) return "";
    return window.CBMFormat ? CBMFormat.dateTime(stamp) : CS.localTime(stamp);
  }
  function roles() { return (page && page.myRoles) || []; }
  function has(role) { return roles().indexOf(role) >= 0; }
  function refuse(title, text) { CS.message(title, text); }
  function needRole(role, title) {
    if (has(role)) return true;
    refuse(title, title + " is for " + (role === "support" ? "the support team" : "the committee")
      + ". Ask a central services administrator if you need that role.");
    return false;
  }

  // --- the grid ---------------------------------------------------------------------

  function rows() { return (data && data.reports) || []; }
  function find(id) { return rows().filter(function (r) { return r.id === id; })[0] || null; }

  function load() {
    return CS.api("/reports").then(function (d) { data = d; drawGrid(); });
  }
  function reload() {
    var me = CS.me();
    $("reportsNoRole").hidden = !!me.seesReports;
    $("reportsBody").hidden = !me.seesReports;
    if (!me.seesReports) return Promise.resolve();
    var loading = load();
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("reportsView"), loading);
    return loading.catch(function (e) {
      if (e.status === 401) return CS.showLogin(e.message);
      CS.message("The reports could not load", e.message);
    });
  }

  function uniq(list) { return list.filter(function (x, i) { return x && list.indexOf(x) === i; }); }
  function fillSelect(sel, label, options, value) {
    sel.innerHTML = "";
    var all = el("option", null, label + ": All"); all.value = ""; sel.appendChild(all);
    options.forEach(function (o) { var opt = el("option", null, label + ": " + o[1]); opt.value = o[0]; sel.appendChild(opt); });
    sel.value = options.some(function (o) { return o[0] === value; }) ? value : "";
    filters[sel.dataset.key] = sel.value;
  }
  function fillFilters() {
    var list = rows();
    fillSelect($("fKind"), "Kind", [["problem", "Problem"], ["idea", "Idea"]], filters.kind);
    var statuses = [["open", "Open"], ["closed", "Closed"]].concat(Object.keys(STATUS_WORDS).map(function (k) { return [k, STATUS_WORDS[k]]; }));
    fillSelect($("fStatus"), "Status", statuses, filters.status);
    fillSelect($("fChapter"), "Chapter", uniq(list.map(function (r) { return r.chapterName; })).sort()
      .map(function (n) { return [n, n]; }), filters.chapter);
    fillSelect($("fPriority"), "Priority", Object.keys(PRIORITY_WORDS).map(function (k) { return [k, PRIORITY_WORDS[k]]; })
      .concat([["none", "No priority"]]), filters.priority);
    var owners = uniq(list.map(function (r) { return r.owner ? r.owner + "|" + r.ownerName : ""; }))
      .map(function (x) { var p = x.split("|"); return [p[0], p[1] || "Not named"]; })
      .sort(function (a, b) { return a[1].localeCompare(b[1]); });
    fillSelect($("fOwner"), "Owner", [["me", "Me"], ["none", "No owner"]].concat(owners), filters.owner);
    var targets = uniq(list.map(function (r) { return r.targetDate; })).sort()
      .map(function (d) { return [d, dayWords(d)]; });
    fillSelect($("fTarget"), "Target release", [["missed", "Missed its target"], ["outofturn", "Out of turn"],
      ["none", "No target"]].concat(targets), filters.target);
  }
  function passes(r) {
    if (filters.kind && r.kind !== filters.kind) return false;
    if (filters.status === "open" ? r.closed : filters.status === "closed" ? !r.closed
      : filters.status && r.status !== filters.status) return false;
    if (filters.chapter && r.chapterName !== filters.chapter) return false;
    if (filters.priority && (filters.priority === "none" ? r.priority : r.priority !== filters.priority)) return false;
    if (filters.owner === "me" ? r.owner !== data.me : filters.owner === "none" ? r.owner
      : filters.owner && r.owner !== filters.owner) return false;
    if (filters.target === "missed" ? !r.missedTarget : filters.target === "outofturn" ? !r.outOfTurn
      : filters.target === "none" ? r.targetDate : filters.target && r.targetDate !== filters.target) return false;
    return true;
  }
  function activeFilters() {
    var ids = { kind: "fKind", status: "fStatus", chapter: "fChapter", priority: "fPriority", owner: "fOwner", target: "fTarget" };
    return Object.keys(ids).filter(function (k) { return filters[k]; }).map(function (k) {
      var sel = $(ids[k]);
      return { key: k, label: sel.options[sel.selectedIndex].text, el: sel };
    });
  }
  function clearFilters() {
    Object.keys(filters).forEach(function (k) { filters[k] = ""; });
    save(); drawGrid();
  }
  function save() { if (grid && grid.saveFilters) grid.saveFilters(Object.assign({}, filters)); }

  function targetCell(r) {
    if (!r.targetDate) return r.closed ? "" : "Not set";
    var box = el("span");
    box.appendChild(document.createTextNode(dayWords(r.targetDate) + (r.outOfTurn ? " (out of turn)" : "")));
    if (r.missedTarget) { box.appendChild(document.createTextNode(" ")); box.appendChild(el("span", "cs__status cs__status--red", "Missed")); }
    return box;
  }

  /* The owner's alerts (CS17, phase 5): comments not yet answered and missed
     targets, on the open reports this person owns. Each clears itself when
     the owner writes or the report moves on. */
  function drawAlerts() {
    var box = $("reportsAlerts");
    if (!box) return;
    var list = (data && data.alerts) || [];
    box.innerHTML = "";
    box.hidden = !list.length;
    if (!list.length) return;
    var head = el("div", "cbm-panel__head");
    head.appendChild(el("h2", "cbm-panel__title", "For you as owner"));
    box.appendChild(head);
    var ul = el("ul", "cbm-rows cs__alerts");
    list.forEach(function (a) {
      var li = el("li", "cbm-row");
      li.appendChild(el("span", "cs__status cs__status--" + (a.kind === "missed" ? "red" : "amber"),
        a.kind === "missed" ? "Missed" : "Comment"));
      var b = el("button", "cbm-button cbm-button--secondary", a.reference + ": " + a.title);
      b.type = "button";
      b.addEventListener("click", function () { open(a.id, "reports"); });
      li.appendChild(b);
      li.appendChild(el("span", null, a.words));
      ul.appendChild(li);
    });
    box.appendChild(ul);
  }

  function drawGrid() {
    drawAlerts();
    fillFilters();
    var list = rows(), body = $("reportsRows");
    body.innerHTML = "";
    var words = window.CBMGrid && CBMGrid.queryWords ? CBMGrid.queryWords(query) : query.toLowerCase().split(/\s+/).filter(Boolean);
    var seen = 0;
    list.forEach(function (r) {
      if (!passes(r)) return;
      var tr = el("tr"); tr.dataset.id = r.id;
      if (r.id === selected) tr.classList.add("is-selected");
      var a = el("a", "cs__name", r.title); a.href = "?report=" + encodeURIComponent(r.id);
      a.addEventListener("click", function (ev) { ev.preventDefault(); open(r.id, "reports"); });
      CS.cell(tr, a, r.title.toLowerCase());
      CS.cell(tr, r.kindWords, r.kind);
      CS.cell(tr, statusWord(r.status, r.statusWords), r.statusWords);
      CS.cell(tr, r.supportCount != null ? String(r.supportCount) : "", r.supportCount || 0);
      CS.cell(tr, r.kind === "problem" ? (r.priorityWords || "Not set") : "", ["critical", "high", "normal", "low"].indexOf(r.priority));
      CS.cell(tr, r.chapterName || "Not listed");
      CS.cell(tr, r.ownerName || "No owner");
      CS.cell(tr, targetCell(r), r.targetDate || "");
      CS.cell(tr, r.urgencyWords || "Not given");
      CS.cell(tr, when(r.receivedAt), r.receivedAt || "");
      CS.cell(tr, r.reference);
      CS.cell(tr, r.summary || (r.status === "new" ? "Not written yet" : ""));
      if (words.length) {
        var hit = window.CBMGrid && CBMGrid.rowMatches ? CBMGrid.rowMatches(tr, words)
          : words.every(function (w) { return tr.textContent.toLowerCase().indexOf(w) >= 0; });
        if (!hit) return;
        if (window.CBMGrid && CBMGrid.highlightRow) CBMGrid.highlightRow(tr, words);
      }
      tr.addEventListener("click", function () { choose(r.id); });
      tr.addEventListener("dblclick", function () { open(r.id, "reports"); });
      body.appendChild(tr);
      seen++;
    });
    var total = list.length;
    var act = activeFilters();
    if (window.CBMGrid && CBMGrid.filterChips) CBMGrid.filterChips($("reportsClear"), act, function () {}, clearFilters);
    else drawClearButton(act);
    drawEmpty(seen, total, act);
    if (window.CBMGrid) {
      if (!grid) {
        // The footer's count names the whole list: "2 of 4 reports" (UI-31).
        grid = CBMGrid.enhance($("reportsGrid"), { key: "central.reports", noun: "report|reports",
          total: function () { return rows().length; }, onFilters: function (f) {
          if (!f || typeof f !== "object") return;
          Object.keys(filters).forEach(function (k) { filters[k] = f[k] || ""; });
          drawGrid();
        } });
      } else if (grid.refresh) grid.refresh();
    }
  }
  function drawClearButton(act) {
    var host = $("reportsClear");
    if (!host.firstChild) {
      var b = el("button", "cbm-button cbm-button--secondary", "Clear filters"); b.type = "button";
      host.appendChild(b);
    }
    host.firstChild.onclick = function () {
      if (activeFilters().length) clearFilters();
      else CS.message("Clear filters", "Nothing is filtered: the list already shows every report.");
    };
  }
  /* UI-29: what would be here, or what was searched with the ways out. */
  function drawEmpty(seen, total, act) {
    var box = $("reportsEmpty");
    box.innerHTML = "";
    box.hidden = seen > 0;
    $("reportsGrid").hidden = seen === 0;
    if (seen) return;
    if (!total) {
      box.appendChild(el("p", null, "No report has arrived yet. A report appears here once a member sends one from Help in their chapter's application."));
      return;
    }
    var p = el("p", null, "No reports match" + (query ? " “" + query + "”" : "")
      + (act.length ? (query ? " with " : " ") + act.map(function (f) { return f.label; }).join(" and ") : "") + ".");
    box.appendChild(p);
    if (query) {
      var cs = el("button", "cbm-button cbm-button--secondary", "Clear search"); cs.type = "button";
      cs.addEventListener("click", function () { query = ""; $("reportsSearch").value = ""; drawGrid(); });
      box.appendChild(cs);
    }
    if (act.length) {
      var cf = el("button", "cbm-button cbm-button--secondary", "Clear filters"); cf.type = "button";
      cf.addEventListener("click", clearFilters);
      box.appendChild(cf);
    }
  }
  function choose(id) {
    selected = id;
    $("reportsRows").querySelectorAll("tr").forEach(function (tr) { tr.classList.toggle("is-selected", tr.dataset.id === id); });
  }

  // --- one report --------------------------------------------------------------------

  function open(id, origin, noPush, tabName) {
    from = origin || from;
    selected = id;
    tab = tabName || "overview";
    if (!noPush) history.pushState({}, "", location.pathname + "?report=" + encodeURIComponent(id) + (tab !== "overview" ? "&tab=" + tab : ""));
    $("reportsView").hidden = true; $("reviewView").hidden = true; $("reportView").hidden = false;
    $("reportBackBtn").textContent = from === "review" ? "← Back to Review" : "← Back to Reports";
    $("rpTitle").textContent = ""; $("rpFacts").textContent = ""; $("rpTabs").innerHTML = ""; $("rpBody").innerHTML = "";
    return fetchPage(id);
  }
  function fetchPage(id) {
    var loading = CS.api("/reports/" + encodeURIComponent(id)).then(function (d) {
      page = d; drawPage(); window.scrollTo(0, 0);
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("reportView"), loading);
    return loading.catch(function (e) {
      if (e.status === 401) return CS.showLogin(e.message);
      $("rpBody").innerHTML = "";
      $("rpBody").appendChild(el("p", "cs__pagemsg", e.message));
      var b = el("button", "cbm-button cbm-button--secondary", from === "review" ? "Back to Review" : "Back to Reports");
      b.type = "button"; b.addEventListener("click", back); $("rpBody").appendChild(b);
    });
  }
  function back() {
    page = null;
    history.pushState({}, "", location.pathname + "?view=" + from);
    CS.setView(from);
    show(from, true);
  }

  function count(kind) {
    return ((page && page.events) || []).filter(function (e) { return e.kind === kind; }).length;
  }
  function drawPage() {
    var r = page.report;
    document.title = r.title + " · Central services";
    var t = $("rpTitle"); t.innerHTML = "";
    t.appendChild(document.createTextNode(r.kindWords + ": " + r.title + " "));
    t.appendChild(statusWord(r.status, r.statusWords));
    var facts = [r.reference, r.chapterName || "", r.kind === "problem" ? "Priority: " + (r.priorityWords || "not set") : "",
      "Owner: " + (r.ownerName || "none"), r.targetWords ? "Target: " + r.targetWords : "",
      // CS19: the committee sees the support count (members never do, stop 5a).
      r.supportCount != null ? "Support: " + r.supportCount + (r.supportCount === 1 ? " member" : " members")
        + " (" + (r.followerCount || 0) + " following)" : ""].filter(Boolean);
    $("rpFacts").textContent = facts.join(" · ");
    if (r.missedTarget) { $("rpFacts").appendChild(document.createTextNode(" ")); $("rpFacts").appendChild(el("span", "cs__status cs__status--red", "Missed its target")); }
    var tabs = $("rpTabs"); tabs.innerHTML = "";
    TABS.forEach(function (tb) {
      var n = tb[0] === "conversation" ? count("message") : tb[0] === "notes" ? count("note")
        : tb[0] === "history" ? count("status") + count("field") : null;
      var b = el("button", "cs__tab", tb[1] + (n ? " " + n : "")); b.type = "button"; b.setAttribute("role", "tab");
      b.setAttribute("aria-selected", tab === tb[0] ? "true" : "false");
      b.addEventListener("click", function () {
        tab = tb[0];
        history.replaceState({}, "", location.pathname + "?report=" + encodeURIComponent(r.id) + (tab !== "overview" ? "&tab=" + tab : ""));
        drawPage();
      });
      tabs.appendChild(b);
    });
    var body = $("rpBody"); body.innerHTML = "";
    ({ overview: drawOverview, details: drawDetails, conversation: drawConversation, notes: drawNotes, history: drawHistory }[tab] || drawOverview)(body, r);
  }

  function panel(parent, title, wide) {
    var p = el("section", "cbm-panel cs__panel" + (wide ? " cs__panel--wide" : ""));
    var head = el("div", "cbm-panel__head"); head.appendChild(el("h3", "cbm-panel__title", title));
    p.appendChild(head);
    parent.appendChild(p);
    return p;
  }
  function facts(p) { var dl = el("dl", "cs__facts"); p.appendChild(dl); return dl; }
  function fact(dl, label, value, missing) {
    dl.appendChild(el("dt", null, label));
    var dd = el("dd");
    if (value instanceof Node) dd.appendChild(value);
    else if (value) dd.textContent = value;
    else { dd.textContent = missing || "Not set"; dd.className = missing && missing.indexOf("Missing") === 0 ? "cs__missing" : "cs__notset"; }
    dl.appendChild(dd);
  }

  function drawOverview(box, r) {
    var grid2 = el("div", "cs__panels"); box.appendChild(grid2);
    var tri = facts(panel(grid2, "Triage"));
    var st = el("span"); st.appendChild(statusWord(r.status, r.statusWords));
    if (r.status === "needs_info") {
      st.appendChild(document.createTextNode(" since " + when(r.infoAskedAt) + ". "
        + (r.closesAt ? "The reporter saw the question on " + when(r.infoSeenAt) + "; it closes on " + when(r.closesAt) + " if they do not answer."
          : "The reporter has not seen the question yet, so the 30 days have not started.")));
    }
    fact(tri, "Status", st);
    fact(tri, "Summary", r.summary, r.status === "new" ? "Not written yet" : "Missing: the summary members read");
    if (r.kind === "problem") fact(tri, "Priority", r.priorityWords, r.status === "new" ? "Not set" : "Missing: the priority");
    fact(tri, "Owner", r.ownerName, "No owner: in the support team's queue");
    if (r.targetWords || ["scheduled", "planned"].indexOf(r.status) >= 0) {
      var tg = el("span", null, r.targetWords || "");
      if (r.missedTarget) { tg.appendChild(document.createTextNode(" ")); tg.appendChild(el("span", "cs__status cs__status--red", "Missed")); }
      if (r.outOfTurn && r.priority !== "critical") { tg.appendChild(document.createTextNode(" ")); tg.appendChild(el("span", "cs__status cs__status--amber", "No longer Critical")); }
      fact(tri, "Target release", tg);
    }
    if (r.shippedVersion) fact(tri, "Shipped in", "Version " + r.shippedVersion);
    if (r.duplicateOf) fact(tri, "Duplicate of", openLink(r.duplicateOf, (r.duplicateOfReference || "") + " " + (r.duplicateOfTitle || "")));
    if ((r.duplicates || []).length) {
      var dl = el("div");
      r.duplicates.forEach(function (d) { var x = el("div"); x.appendChild(openLink(d.id, d.reference + " " + d.title)); dl.appendChild(x); });
      fact(tri, "Repeated by", dl);
    }

    if ((r.liveAt || []).length) {
      var live = facts(panel(grid2, "Where it is live"));
      r.liveAt.forEach(function (c) {
        fact(live, c.chapterName, el("span", "cs__status cs__status--" + (c.live === "live" ? "green" : c.live === "next" ? "amber" : "grey"),
          (c.live === "live" ? "Live" : c.live === "next" ? "With its next update" : "Not known yet") + (c.version ? " (runs " + c.version + ")" : "")));
      });
    }

    var rep = facts(panel(grid2, "The reporter"));
    fact(rep, "Name", r.reporter.name || r.reporter.userName);
    fact(rep, "Email", r.reporter.email);
    fact(rep, "Chapter", r.chapterName);
    fact(rep, "How urgent for them", r.urgencyWords, "Not given");
    fact(rep, "Filed", when(r.filedAt));
    fact(rep, "Received", when(r.receivedAt));

    var qs = panel(box, "What they wrote", true);
    var qbox = el("div", "cs__qabox"); qs.appendChild(qbox);
    [["What were you trying to do?", r.trying], ["What happened?", r.happened], ["What did you expect?", r.expected]].forEach(function (q) {
      var d = el("div", "cs__qa");
      d.appendChild(el("p", "cs__q", q[0]));
      d.appendChild(el("p", "cs__a" + (q[1] ? "" : " cs__notset"), q[1] || "Not answered"));
      qbox.appendChild(d);
    });

    var ss = panel(box, "Screenshot", true);
    var sbox = el("div", "cs__qabox"); ss.appendChild(sbox);
    if (r.hasScreenshot) {
      var img = el("img", "cs__shot");
      img.alt = "The page as the reporter saw it";
      img.src = "/central/api/reports/" + encodeURIComponent(r.id) + "/screenshot";
      img.addEventListener("error", function () { img.replaceWith(el("p", null, "The screenshot could not load.")); });
      sbox.appendChild(img);
    } else sbox.appendChild(el("p", null, r.context.screenshotNote || "No screenshot was sent with this report."));
  }
  function openLink(id, text) {
    var a = el("a", null, text); a.href = "?report=" + encodeURIComponent(id);
    a.addEventListener("click", function (ev) { ev.preventDefault(); open(id, from); });
    return a;
  }

  function vals(parent, title, pairs) {
    var sec = el("section", "cs__rsec");
    sec.appendChild(el("h3", null, title));
    var dl = el("dl", "cs__vals");
    pairs.forEach(function (p) {
      var d = el("div");
      d.appendChild(el("dt", null, p[0]));
      d.appendChild(el("dd", p[1] ? null : "cs__notset", p[1] || "Not set"));
      dl.appendChild(d);
    });
    sec.appendChild(dl);
    parent.appendChild(sec);
  }
  function drawDetails(box, rep) {
    var wrap = el("div", "cs__details"); box.appendChild(wrap);
    vals(wrap, "Where it happened", [["Application", rep.context.app], ["Page address", rep.context.page],
      ["Record id", rep.context.recordId], ["Version", rep.context.version],
      ["Release", rep.context.releaseTag], ["Browser", rep.context.browser], ["Reference", rep.reference]]
      .concat(rep.pageAgeMs != null ? [["Page open for", ageWords(rep.pageAgeMs)]] : []));
    // Which form (#121): sent only where the chapter's REPORT_DETAIL switch is on.
    var fm = rep.form || {};
    if (fm.name || (fm.changed || []).length || fm.field || (fm.messages || []).length) {
      vals(wrap, "The form", [["Form or pop-up", fm.name], ["Field last used", fm.field]]);
      listSection(wrap, "Fields changed and not yet saved", fm.changed || [], "None.", function (x) { return x; });
      listSection(wrap, "Messages showing on the page", fm.messages || [], "None.", function (x) { return x; });
    }
    var acc = rep.access || {}, st = rep.state || {};
    vals(wrap, "Their access", [["Teams", (acc.teams || []).join(", ")],
      ["CRM administrator", acc.isAdmin ? "Yes" : "No"], ["Training sign-in", acc.training ? "Yes" : "No"]]);
    vals(wrap, "The screen", [["Tab", st.tab], ["Pop-up open", st.dialog], ["Selected row", st.selected],
      ["Sorted by", st.sort], ["Searched for", (st.searches || []).join(", ")], ["Text size", st.textSize || "Standard"],
      ["Window", st.window], ["Scrolled", st.scroll || "At the top"]]);
    var fv = el("section", "cs__rsec");
    fv.appendChild(el("h3", null, "What was filled in on the page"));
    if ((st.fields || []).length) {
      var fdl = el("dl", "cs__vals");
      st.fields.forEach(function (f) {
        var d = el("div"); d.appendChild(el("dt", null, f.label || "Unlabelled")); d.appendChild(el("dd", null, f.value)); fdl.appendChild(d);
      });
      fv.appendChild(fdl);
    } else fv.appendChild(el("p", null, "Nothing."));
    wrap.appendChild(fv);
    var rq = el("section", "cs__rsec");
    rq.appendChild(el("h3", null, "The last requests the page made"));
    if ((rep.requests || []).length) {
      var rl = el("ul", "cs__fails");
      rep.requests.forEach(function (q) {
        rl.appendChild(el("li", null, [when(q.at), q.method, q.url, "answered " + (q.status || "nothing"),
          q.ms != null ? "in " + q.ms + " ms" : "", q.page ? "on " + q.page : "",
          q.message ? "saying \u201c" + q.message + "\u201d" : "", q.id ? "(log id " + q.id + ")" : ""].filter(Boolean).join(" ")));
      });
      rq.appendChild(rl);
    } else rq.appendChild(el("p", null, "None recorded."));
    wrap.appendChild(rq);
    var fs = el("section", "cs__rsec");
    fs.appendChild(el("h3", null, "Recent problems in the reporter's browser"));
    if ((rep.failures || []).length) {
      var ul = el("ul", "cs__fails");
      rep.failures.forEach(function (f) {
        ul.appendChild(el("li", null, [when(f.at), f.kind, f.method, f.url, f.status ? "(" + f.status + ")" : "",
          f.message, f.page ? "on " + f.page : ""].filter(Boolean).join(" ")));
      });
      fs.appendChild(ul);
    } else fs.appendChild(el("p", null, "None."));
    wrap.appendChild(fs);
    if ((rep.actions || []).length || (rep.console || []).length || (rep.bodies || []).length || rep.bodiesNote) drawMore(wrap, rep);
  }
  /* What the member did, the console, and what the page sent and received
   * (#121). The log id is the id= at the end of the server's timing line. */
  function drawMore(wrap, rep) {
    listSection(wrap, "What the reporter did, oldest first", rep.actions || [], "None recorded.", function (a) {
      return [when(a.at), a.what, a.detail ? "\u201c" + a.detail + "\u201d" : "", a.page ? "on " + a.page : ""].filter(Boolean).join(" ");
    });
    listSection(wrap, "Console messages", rep.console || [], "None.", function (c) {
      return [when(c.at), c.level === "warn" ? "Warning:" : "Error:", c.message, c.page ? "on " + c.page : ""].filter(Boolean).join(" ");
    });
    var sec = el("section", "cs__rsec");
    sec.appendChild(el("h3", null, "What the page sent and received"));
    if (rep.bodiesNote) sec.appendChild(el("p", null, rep.bodiesNote));
    if ((rep.bodies || []).length) {
      rep.bodies.forEach(function (b) {
        var d = el("details", "cs__body");
        d.appendChild(el("summary", null, [when(b.at), b.method, b.url, "answered " + (b.status || "nothing"),
          b.ms != null ? "in " + b.ms + " ms" : "", b.id ? "(log id " + b.id + ")" : ""].filter(Boolean).join(" ")));
        [["Sent", b.sent], ["Received", b.received]].forEach(function (p) {
          d.appendChild(el("p", "cs__bodylabel", p[0]));
          d.appendChild(el("pre", "cs__bodytext" + (p[1] ? "" : " cs__notset"), p[1] ? pretty(p[1]) : "Nothing."));
        });
        sec.appendChild(d);
      });
    } else if (!rep.bodiesNote) sec.appendChild(el("p", null, "None recorded."));
    wrap.appendChild(sec);
  }
  function listSection(wrap, title, list, empty, line) {
    var sec = el("section", "cs__rsec");
    sec.appendChild(el("h3", null, title));
    if (list.length) {
      var ul = el("ul", "cs__fails");
      list.forEach(function (x) { ul.appendChild(el("li", null, line(x))); });
      sec.appendChild(ul);
    } else sec.appendChild(el("p", null, empty));
    wrap.appendChild(sec);
  }
  function pretty(text) {
    try { return JSON.stringify(JSON.parse(text), null, 2); } catch (_) { return text; }
  }
  function ageWords(ms) {
    var min = Math.round(ms / 60000);
    if (min < 1) return "Under a minute";
    if (min < 60) return min + (min === 1 ? " minute" : " minutes");
    var h = Math.floor(min / 60), m = min % 60;
    return h + (h === 1 ? " hour" : " hours") + (m ? " " + m + " min" : "");
  }

  function entries(box, kind, empty, buttonLabel, onButton) {
    var bar = el("div", "cs__bar");
    bar.appendChild(el("span", "cs__spacer"));
    var b = el("button", "cbm-button cbm-button--secondary", buttonLabel); b.type = "button";
    b.addEventListener("click", onButton); bar.appendChild(b);
    box.appendChild(bar);
    var list = (page.events || []).filter(function (e) { return e.kind === kind; });
    if (!list.length) { box.appendChild(el("p", "cs__empty", empty)); return; }
    var ul = el("ul", "cs__msgs");
    list.forEach(function (e) {
      var li = el("li", "cs__msg" + (e.side === "reporter" ? " cs__msg--reporter" : ""));
      var head = el("p", "cs__msghead");
      head.appendChild(el("strong", null, e.side === "reporter" ? "The reporter" : e.actor));
      head.appendChild(document.createTextNode(" · " + when(e.at)));
      if (e.details && e.details.question) { head.appendChild(document.createTextNode(" ")); head.appendChild(el("span", "cs__status cs__status--amber", "Question")); }
      li.appendChild(head);
      li.appendChild(el("p", "cs__msgtext", e.text));
      ul.appendChild(li);
    });
    box.appendChild(ul);
  }
  function drawConversation(box) {
    entries(box, "message", "No messages yet. The reporter reads what you write here in their chapter's application.",
      "Write to the reporter", function () { askWrite("message"); });
  }
  function drawNotes(box) {
    entries(box, "note", "No internal notes yet. The reporter never sees these.",
      "Add an internal note", function () { askWrite("note"); });
  }
  function change(field, f) {
    var name = FIELD_WORDS[field] || field;
    function v(x) {
      if (x == null || x === "") return "nothing";
      if (field === "status") return STATUS_WORDS[x] || x;
      if (field === "priority") return PRIORITY_WORDS[x] || x;
      if (field === "target_date") return dayWords(x);
      if (field === "target_out_of_turn") return x ? "yes" : "no";
      if (field === "kind") return x === "idea" ? "Idea" : "Problem";
      return String(x);
    }
    return name + ": " + v(f.from) + " → " + v(f.to);
  }
  function drawHistory(box) {
    var list = (page.events || []).filter(function (e) { return e.kind === "status" || e.kind === "field"; }).slice().reverse();
    if (!list.length) { box.appendChild(el("p", "cs__empty", "Nothing has changed since the report arrived on " + when(page.report.receivedAt) + ".")); return; }
    var wrap = el("div", "cs__gridwrap");
    var t = el("table", "cs__grid cs__history");
    t.innerHTML = "<thead><tr><th>When</th><th>Who</th><th>What changed</th></tr></thead>";
    var tb = el("tbody");
    list.forEach(function (e) {
      var tr = el("tr");
      CS.cell(tr, when(e.at), e.at);
      CS.cell(tr, e.side === "system" ? "The central system" : e.side === "reporter" ? "The reporter" : e.actor);
      var what = el("div");
      var fields = (e.details && e.details.fields) || {};
      Object.keys(fields).forEach(function (k) { what.appendChild(el("div", null, change(k, fields[k]))); });
      if (e.text) what.appendChild(el("div", "cs__muted", e.text));
      CS.cell(tr, what);
      tb.appendChild(tr);
    });
    t.appendChild(tb); wrap.appendChild(t); box.appendChild(wrap);
    box.appendChild(el("p", "cs__book", "The report arrived on " + when(page.report.receivedAt) + "."));
  }

  // --- the actions -------------------------------------------------------------------

  /* Send one change; on success the page redraws from the server's answer. */
  async function send(m, path, body) {
    m.say("");
    try {
      var r = await CS.api("/reports/" + encodeURIComponent(page.report.id) + "/" + path, { method: "POST", body: body });
      m.close();
      await fetchPage(r.report.id);
      if (data) load().catch(function () {});
    } catch (e) { CS.failed(e, m); }
  }
  function select(options, value) {
    var s = el("select");
    options.forEach(function (o) { var opt = el("option", null, o[1]); opt.value = o[0]; s.appendChild(opt); });
    if (value != null) s.value = value;
    return s;
  }
  function textarea(value, rows) {
    var t = el("textarea", "cs__ta"); t.rows = rows || 4; t.value = value || ""; return t;
  }
  function row(m) { var r = el("div", "cs__frow"); m.body.appendChild(r); return r; }

  function summaryField(m, r) {
    var i = CS.input(r.summary, 80); i.maxLength = 300;
    CS.field(row(m), "Summary", i, "One line. Members of every chapter read it, so leave out names and anything sensitive.", true);
    return i;
  }
  function priorityField(m, r) {
    return CS.field(row(m), "Priority", select([["", "Choose"]].concat(page.priorities.map(function (p) { return [p.key, p.label]; })), r.priority || ""),
      "Critical: work has stopped, or data is lost or exposed. High: a main task is impaired with no workaround. Normal: a workaround exists. Low: cosmetic.", true);
  }
  function peopleOptions(none) {
    return (none ? [["", none]] : []).concat(page.people.map(function (p) {
      return [p.key, p.name + (p.chapterName ? ", " + p.chapterName : "") + " (" + p.roleWords.join(", ") + ")"];
    }));
  }
  /* The release: a Sunday release, or for a Critical problem an out-of-turn
   * release on a date in the next two weeks (stop 4a, decision 3). */
  function targetFields(m, r, withDeveloper) {
    var rr = row(m);
    var sundays = select(page.sundays.map(function (d, i) { return [d, (i === 0 ? "The next release: " : "") + dayWords(d)]; }),
      r.targetDate && !r.outOfTurn ? r.targetDate : null);
    CS.field(rr, "Sunday release", sundays, "", true);
    var oot = null, days = null;
    if (r.kind === "problem") {
      var lab = el("label", "cs__check");
      oot = el("input"); oot.type = "checkbox"; oot.checked = !!r.outOfTurn;
      lab.appendChild(oot); lab.appendChild(document.createTextNode(" An out-of-turn release (Critical problems only)"));
      rr.appendChild(lab);
      var opts = [], d0 = new Date();
      for (var i = 0; i < 14; i++) {
        var d = new Date(d0.getFullYear(), d0.getMonth(), d0.getDate() + i);
        var iso = d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2);
        opts.push([iso, (i === 0 ? "Today, " : "") + dayWords(iso)]);
      }
      days = select(opts, r.outOfTurn ? r.targetDate : null);
      var dayField = el("div"); CS.field(dayField, "Expected on", days, "The developer cuts the release; the committee sees it in the review.");
      rr.appendChild(dayField);
      function paint() { dayField.hidden = !oot.checked; sundays.closest(".cs__f").hidden = oot.checked; }
      oot.addEventListener("change", paint); paint();
    }
    var dev = null;
    if (withDeveloper) {
      dev = CS.field(row(m), "Who will build it", select(peopleOptions("Keep the current owner"), r.owner || ""),
        "Ownership passes to them.");
    }
    return function () {
      var out = oot && oot.checked;
      var v = { targetDate: out ? days.value : sundays.value, outOfTurn: !!out };
      if (dev && dev.value) v.developer = dev.value;
      return v;
    };
  }

  function askStatus() {
    var r = page.report, moves = page.moves || [];
    if (!moves.length) { refuse("Change status", "This report has no status to move to from " + r.statusWords + "."); return; }
    var m = CS.modal("Change the status of " + r.reference);
    m.body.appendChild(el("p", null, "It is " + r.statusWords + " now. Choose what happens next."));
    var list = el("div", "cs__moves"); m.body.appendChild(list);
    var extra = el("div", "cs__moveextra"); m.body.appendChild(extra);
    var chosen = null, read = function () { return {}; };
    moves.forEach(function (mv, i) {
      var lab = el("label", "cs__move");
      var radio = el("input"); radio.type = "radio"; radio.name = "move"; radio.value = mv.to;
      lab.appendChild(radio);
      lab.appendChild(document.createTextNode(" " + mv.label));
      if (!mv.allowed) lab.appendChild(el("span", "cs__muted", " (" + (mv.role === "committee" ? "the committee" : "the support team") + ")"));
      radio.addEventListener("change", function () { chosen = mv; read = fieldsFor(mv); m.say(""); });
      list.appendChild(lab);
      if (i === 0 && moves.length === 1) { radio.checked = true; chosen = mv; }
    });
    function fieldsFor(mv) {
      extra.innerHTML = "";
      var host = { body: extra };
      var parts = {};
      var to = mv.to;
      if (r.status === "new" && to !== "needs_info" && to !== "duplicate") parts.summary = summaryField(host, r);
      if (r.kind === "problem" && r.status === "new" && to === "confirmed") parts.priority = priorityField(host, r);
      if (to === "needs_info") {
        parts.question = CS.field(row(host), "Your question", textarea("", 5),
          "The reporter reads it in their chapter's application. The report waits until they answer.", true);
      }
      if (to === "duplicate") {
        parts.duplicateOf = CS.field(row(host), "The report it repeats", select([["", "Choose a report"]].concat(page.originals.map(function (o) {
          return [o.id, o.reference + " · " + o.kindWords + " · " + o.statusWords + " · " + o.title];
        }))), "", true);
      }
      var target = null;
      if (to === "scheduled" || to === "planned") target = targetFields(host, r, true);
      if (to === "fixed" || to === "built") {
        var vi = CS.input("", 12); vi.setAttribute("list", "cs-versions");
        var dl = el("datalist"); dl.id = "cs-versions";
        page.versions.forEach(function (v) { var o = el("option"); o.value = v; dl.appendChild(o); });
        extra.appendChild(dl);
        parts.version = CS.field(row(host), "Shipped in version", vi, "Such as " + (page.versions[0] || "0.460.0") + ". Each chapter's page then says whether it runs it.", true);
      }
      return function () {
        var body = {};
        Object.keys(parts).forEach(function (k) { body[k] = parts[k].value.trim ? parts[k].value.trim() : parts[k].value; });
        if (target) Object.assign(body, target());
        return body;
      };
    }
    if (chosen) read = fieldsFor(chosen);
    m.button("Change status", "main", function () {
      if (!chosen) { m.say("Choose what happens next."); return; }
      if (!chosen.allowed) { m.say(chosen.why + " Ask a central services administrator if you need that role."); return; }
      var body = read();
      body.to = chosen.to; body.from = r.status;
      if ("summary" in body && !body.summary && !r.summary) { m.say("Write the one-line summary first."); return; }
      if ("question" in body && !body.question) { m.say("Write the question for the reporter."); return; }
      if ("duplicateOf" in body && !body.duplicateOf) { m.say("Choose the report this one repeats."); return; }
      if ("version" in body && !body.version) { m.say("Give the version it shipped in."); return; }
      return send(m, "status", body);
    });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  function askSummary() {
    if (!needRole("support", "Writing the summary")) return;
    var r = page.report, m = CS.modal("Write the summary of " + r.reference, true);
    var i = summaryField(m, r);
    m.button("Save summary", "main", function () { return send(m, "summary", { summary: i.value.trim() }); });
    m.button("Cancel", "close", m.close);
    m.show();
  }
  function askPriority() {
    var r = page.report;
    if (r.kind !== "problem") { refuse("Set the priority", "Only problems carry a priority. An idea's urgency is the release the committee plans it for."); return; }
    if (!has("support") && !has("committee")) { refuse("Set the priority", "Setting the priority is for the support team and the committee."); return; }
    var m = CS.modal("Set the priority of " + r.reference, true);
    var s = priorityField(m, r);
    m.button("Save priority", "main", function () {
      if (!s.value) { m.say("Choose a priority."); return; }
      return send(m, "priority", { priority: s.value });
    });
    m.button("Cancel", "close", m.close);
    m.show();
  }
  function askOwner() {
    var r = page.report, m = CS.modal("Change the owner of " + r.reference, true);
    m.body.appendChild(el("p", null, "The owner follows the report through: comments and missed targets are theirs to act on. With no owner, the report waits in the support team's queue."));
    var s = CS.field(row(m), "Owner", select(peopleOptions("No owner"), r.owner || ""), "", true);
    m.button("Save owner", "main", function () { return send(m, "owner", { owner: s.value }); });
    m.button("Cancel", "close", m.close);
    m.show();
  }
  function askTarget() {
    var r = page.report;
    if (["scheduled", "planned"].indexOf(r.status) < 0) {
      refuse("Move the target release", "Only a scheduled problem or a planned idea has a target release. Use Change status to schedule or plan it.");
      return;
    }
    if (!needRole("committee", "Moving the target release")) return;
    var m = CS.modal("Move the target release of " + r.reference);
    if (r.targetWords) m.body.appendChild(el("p", null, "Now: " + r.targetWords + "."));
    var read = targetFields(m, r, false);
    m.button("Move target", "main", function () { return send(m, "target", read()); });
    m.button("Cancel", "close", m.close);
    m.show();
  }
  function askWrite(kind) {
    if (!has("support") && !has("committee")) { refuse(kind === "message" ? "Write to the reporter" : "Add an internal note", "This is for the support team and the committee."); return; }
    var r = page.report;
    var m = CS.modal(kind === "message" ? "Write to the reporter of " + r.reference : "Add an internal note to " + r.reference);
    var t = CS.field(row(m), kind === "message" ? "Your message" : "Note", textarea("", 8),
      kind === "message" ? "The reporter reads it in their chapter's application. To ask a question that the report waits on, use Ask the reporter a question instead."
        : "Only the support team and the committee see notes. The reporter never does.", true);
    m.button(kind === "message" ? "Send message" : "Add note", "main", function () {
      if (!t.value.trim()) { m.say("Write something first."); return; }
      return send(m, kind, { text: t.value });
    });
    var cancel = m.button("Cancel", "close", function () {
      if (!t.value.trim() || cancel.dataset.armed) { m.close(); return; }
      cancel.dataset.armed = "1";
      m.say("Discard what you wrote? Click Cancel again to discard it.");
    });
    m.show();
  }
  function askMove(to, title) {
    var mv = (page.moves || []).filter(function (x) { return x.to === to; })[0];
    if (!mv) { refuse(title, "A " + page.report.kindWords.toLowerCase() + " that is " + page.report.statusWords + " cannot do this now."); return; }
    if (!mv.allowed) { refuse(title, mv.why + " Ask a central services administrator if you need that role."); return; }
    askStatus();
    var radio = document.querySelector(".cs__dlg input[name=move][value='" + to + "']");
    if (radio) { radio.checked = true; radio.dispatchEvent(new Event("change")); }
  }
  function askKind() {
    var r = page.report, to = r.kind === "problem" ? "idea" : "problem";
    if (!needRole("support", "Changing a report between a problem and an idea")) return;
    var m = CS.modal("Change " + r.reference + " to " + (to === "idea" ? "an idea" : "a problem"), true);
    m.body.appendChild(el("p", null, to === "idea"
      ? "It becomes an idea under review, and its priority and target release are cleared. Use this when the system works as designed and the reporter wants it changed."
      : "It becomes a confirmed problem, and its target release is cleared. Set its priority next."));
    m.button(to === "idea" ? "Change to an idea" : "Change to a problem", "main", function () { return send(m, "kind", { kind: to }); });
    m.button("Cancel", "close", m.close);
    m.show();
  }
  function menuItems() {
    var r = page && page.report;
    if (!r) return [];
    return [
      { label: "Write the summary", run: askSummary },
      { label: "Set the priority", run: askPriority },
      { label: "Change the owner", run: askOwner },
      { label: "Move the target release", run: askTarget },
      { label: "Ask the reporter a question", run: function () { askMove("needs_info", "Ask the reporter a question"); } },
      { label: "Write to the reporter", run: function () { askWrite("message"); } },
      { label: "Add an internal note", run: function () { askWrite("note"); } },
      { label: "Mark as a duplicate", run: function () { askMove("duplicate", "Mark as a duplicate"); } },
      { label: r.kind === "problem" ? "Change to an idea" : "Change to a problem", run: askKind },
    ];
  }

  // --- the committee's review ---------------------------------------------------------

  var REVIEW = [["new", "New"], ["underReview", "Under review"], ["waiting", "Waiting on the reporter"],
    ["missed", "Missed its target"], ["outOfTurn", "Out-of-turn releases"]];
  function reloadReview() {
    var me = CS.me();
    var box = $("reviewBody");
    if (!me.seesReports) {
      box.innerHTML = "";
      box.appendChild(el("p", "cs__note", "The review is for the support team and the committee. To see it, grant yourself one of those roles on the People tab."));
      return Promise.resolve();
    }
    var loading = CS.api("/review").then(drawReview);
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("reviewView"), loading);
    return loading.catch(function (e) {
      if (e.status === 401) return CS.showLogin(e.message);
      box.innerHTML = "";
      box.appendChild(el("p", "cs__pagemsg", "The review could not load. " + e.message));
      var b = el("button", "cbm-button cbm-button--secondary", "Try again"); b.type = "button";
      b.addEventListener("click", reloadReview); box.appendChild(b);
    });
  }
  function drawReview(d) {
    var box = $("reviewBody"); box.innerHTML = "";
    REVIEW.forEach(function (sec) {
      var list = d[sec[0]] || [];
      var p = el("section", "cbm-panel cs__panel");
      var head = el("div", "cbm-panel__head");
      var h = el("h3", "cbm-panel__title", sec[1] + " ");
      h.appendChild(el("span", "cs__status cs__status--" + (list.length ? (sec[0] === "missed" ? "red" : sec[0] === "waiting" ? "amber" : "navy") : "grey"), String(list.length)));
      head.appendChild(h); p.appendChild(head);
      if (!list.length) p.appendChild(el("p", "cs__panelempty", "None."));
      else {
        var ul = el("ul", "cs__revlist");
        list.forEach(function (r) {
          var li = el("li");
          var a = el("a", "cs__name", r.title); a.href = "?report=" + encodeURIComponent(r.id);
          a.addEventListener("click", function (ev) { ev.preventDefault(); open(r.id, "review"); });
          li.appendChild(a);
          var bits = [r.kindWords, r.chapterName, r.ownerName ? "Owner: " + r.ownerName : "No owner"];
          if (sec[0] === "new") bits.push("Received " + when(r.receivedAt));
          if (sec[0] === "underReview" && r.summary) bits.push(r.summary);
          if (sec[0] === "waiting") bits.push(r.closesAt ? "Closes " + when(r.closesAt) : "Question not seen yet");
          if (sec[0] === "missed" || sec[0] === "outOfTurn") bits.push(r.targetWords);
          var line = el("div", "cs__revline", bits.filter(Boolean).join(" · "));
          if (sec[0] === "outOfTurn" && r.priority !== "critical") { line.appendChild(document.createTextNode(" ")); line.appendChild(el("span", "cs__status cs__status--amber", "No longer Critical")); }
          li.appendChild(line);
          ul.appendChild(li);
        });
        p.appendChild(ul);
      }
      box.appendChild(p);
    });
  }

  // --- the page's entry points (app.js) ----------------------------------------------

  function show(name, noPush) {
    $("reportView").hidden = true;
    if (name === "review") {
      $("reportsView").hidden = true; $("reviewView").hidden = false;
      if (!noPush) history.pushState({}, "", location.pathname + "?view=review");
      document.title = "Review · Central services";
      return reloadReview();
    }
    var q = new URLSearchParams(location.search);
    // A report's own address opens it (a reload, a link, the browser's Back).
    if (noPush && q.get("report")) return open(q.get("report"), from, true, q.get("tab") || "overview");
    $("reviewView").hidden = true; $("reportsView").hidden = false;
    if (!noPush) history.pushState({}, "", location.pathname + "?view=reports");
    document.title = "Reports · Central services";
    return reload();
  }
  function fromAddress() {
    var q = new URLSearchParams(location.search);
    ["tabReports", "tabReview", "tabChapters", "tabPeople"].forEach(function (id) { $(id).setAttribute("aria-selected", "false"); });
    $(q.get("view") === "review" ? "tabReview" : "tabReports").setAttribute("aria-selected", "true");
    $("peopleView").hidden = true; $("listView").hidden = true; $("chapterView").hidden = true;
    if (q.get("report")) return open(q.get("report"), from, true, q.get("tab") || "overview");
    return show(q.get("view") === "review" ? "review" : "reports", true);
  }
  function refresh() {
    if (!$("reportView").hidden) return page ? fetchPage(page.report.id) : null;
    if (!$("reviewView").hidden) return reloadReview();
    return reload();
  }
  function wire() {
    [["fKind", "kind"], ["fStatus", "status"], ["fChapter", "chapter"], ["fPriority", "priority"], ["fOwner", "owner"], ["fTarget", "target"]]
      .forEach(function (f) {
        var s = $(f[0]); s.dataset.key = f[1];
        s.addEventListener("change", function () { filters[f[1]] = s.value; save(); drawGrid(); });
      });
    var t = null;
    $("reportsSearch").value = "";
    $("reportsSearch").addEventListener("input", function () {
      clearTimeout(t);
      t = setTimeout(function () { query = $("reportsSearch").value.trim(); drawGrid(); }, 200);
    });
    $("reportsSearchClear").addEventListener("click", function () { $("reportsSearch").value = ""; query = ""; drawGrid(); $("reportsSearch").focus(); });
    $("viewReportBtn").addEventListener("click", function () {
      var r = selected && find(selected);
      if (!r) { CS.message("Choose a report", "Choose a report in the list first: click its row."); return; }
      open(r.id, "reports");
    });
    $("reportBackBtn").addEventListener("click", back);
    $("rpStatusBtn").addEventListener("click", function () { if (page) askStatus(); });
    CS.wireMenu($("rpMenuBtn"), $("rpMenu"), menuItems);
  }

  CS.reports = { show: show, wire: wire, refresh: refresh, fromAddress: fromAddress };
})();
