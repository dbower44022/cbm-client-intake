/* View (build plan § 7e.14): one list's members, in a browser tab of its own.

   Served at /campaigns/lists/{id}/members. The reach summary comes from the
   list's stored counts; the grid pages the members with their reach per
   channel and the extra columns (read as the signed-in user, so the CRM's
   own field rules decide what shows). Its toolbar and filter panel are the
   shared ones (UI-31): Reachable by, and on a dynamic list Brought in by,
   the Include group that brought each person in. The grid loads further
   members as the page is scrolled (UI-22), and every column is always shown.
   With Campaign list query on (#141) the columns are the list's own, chosen
   in Edit list, and each of them sorts, filters and is searched. *Leave
   out…* puts a person on a static exclusion list the dynamic list leaves out
   — the list itself stays a search. Buttons are never disabled. */
(function () {
  "use strict";
  var API = "/campaigns/api";
  var segs = location.pathname.split("/");
  var LIST_ID = decodeURIComponent(segs[3] || "");
  var TYPE_ONE = { lead: "Lead", contact: "Contact", client: "Client", partner: "Partner", funder: "Funder" };
  // sort: true — the server can sort the column (the members route's sort
  // list); the others are read a page at a time and cannot be sorted.
  var COLUMNS = [
    { key: "name", label: "Name", fixed: true, sort: true },
    { key: "company", label: "Company" },
    { key: "type", label: "Type", sort: true },
    { key: "status", label: "Status" },
    { key: "email", label: "Email address" },
    { key: "phone", label: "Phone" },
    { key: "city", label: "City" },
    { key: "reachEmail", label: "Email", sort: true },
    { key: "reachText", label: "Text", sort: true },
    { key: "reachPostcard", label: "Post", sort: true },
    { key: "broughtInBy", label: "Brought in by", dynamicOnly: true, sort: true },
    { key: "activity", label: "Last changed" }
  ];
  var NOSORT = "Can't be sorted: this column is read a batch at a time.";
  var headSig = "";
  var st = { list: null, detail: null, limit: 100, total: 0, all: 0, rows: [], seq: 0, lists: [], choices: {} };

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, content) { var e = document.createElement(tag); if (cls) e.className = cls; if (content != null) e.textContent = content; return e; }
  function num(n) { return n == null ? "—" : Number(n).toLocaleString(); }
  function plural(n, one, many) { return num(n) + " " + (n === 1 ? one : (many || one + "s")); }
  function fmtDate(v) {
    if (!v) return "—";
    var d = new Date(v.length === 19 ? v.replace(" ", "T") + "Z" : v);
    return isNaN(d.getTime()) ? v : d.toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
  }
  function fmtDay(v) {
    if (!v) return "—";
    var d = new Date(v.length === 19 ? v.replace(" ", "T") + "Z" : v);
    return isNaN(d.getTime()) ? v : d.toLocaleDateString([], { dateStyle: "medium" });
  }
  var noticeTimer = null;
  function notice(msg, kind) {
    var n = $("lm_notice");
    n.textContent = msg; n.className = "lm__notice lm__notice--" + (kind || "ok"); n.hidden = false;
    clearTimeout(noticeTimer);
    if (kind !== "error") noticeTimer = setTimeout(function () { n.hidden = true; }, 9000);
  }

  async function api(path, opts) {
    opts = opts || {};
    var ctrl = new AbortController(), waitMs = opts.timeoutMs || 120000;
    var timer = setTimeout(function () { ctrl.abort(); }, waitMs);
    var init = { method: opts.method || "GET", headers: { Accept: "application/json" }, signal: ctrl.signal, credentials: "same-origin" };
    if (opts.body !== undefined) { init.headers["Content-Type"] = "application/json"; init.body = JSON.stringify(opts.body); }
    var res;
    try { res = await fetch(API + path, init); }
    catch (e) {
      if (e && e.name === "AbortError") throw new Error("The server did not answer within " + Math.round(waitMs / 1000) + " seconds. It may still be working: wait a minute, then press Refresh.");
      throw new Error("The server could not be reached — check the connection, then try again.");
    }
    finally { clearTimeout(timer); }
    if (res.status === 401) { location.assign("/?next=" + encodeURIComponent(location.pathname)); throw new Error("Signed out"); }
    var data = null;
    try { data = await res.json(); } catch (_) { data = null; }
    if (!res.ok) { var err = new Error((data && data.detail) || ("Request failed (" + res.status + ")")); err.status = res.status; throw err; }
    return data;
  }
  function listPath(suffix) { return "/lists/" + encodeURIComponent(LIST_ID) + (suffix || ""); }
  function isDynamic() { return st.list && st.list.kind === "dynamic"; }

  // --- the list ------------------------------------------------------------------------

  async function loadList() {
    st.detail = await api(listPath());
    st.list = st.detail.list;
    document.title = st.list.name + " — members";
    $("lm_title").textContent = st.list.name;
    var k = $("lm_kind"); k.textContent = isDynamic() ? "Dynamic" : "Static"; k.className = "lm__kind lm__kind--" + st.list.kind;
    $("lm_editLink").href = "/campaigns/#lists?list=" + encodeURIComponent(LIST_ID) + "&edit=1";
    renderSummary();
    // Brought in by is offered once the list's groups are known.
    if (grid) grid.bar.refresh();
  }

  function renderSummary() {
    var box = $("lm_sum"), l = st.list, c = l.counts;
    box.textContent = "";
    [[c && c.people, "people"], [c && c.email, "by email"], [c && c.text, "by text"], [c && c.postcard, "by postcard"], [c && c.notReachable, "by none of these"]].forEach(function (f) {
      var s = el("span", "lm__fig"); s.appendChild(el("b", null, num(f[0]))); s.appendChild(document.createTextNode(" " + f[1])); box.appendChild(s);
    });
    box.appendChild(el("span", "lm__grow"));
    box.appendChild(el("span", "lm__small", (l.countedAt ? "Counted " + fmtDate(l.countedAt) + "." : "Not counted yet — press Refresh.") +
      (isDynamic() ? " The list is a search, so it is run again before every send." : " Exactly the people added by hand.")));
  }

  // --- the members' toolbar and filters (UI-31; prds/grid-standard-plan.md) ------------------
  // The toolbar, the one filter panel, the label, the count, the search and
  // nothing-found are the shared ones (/shared/gridbar.js). This script
  // declares the filters and writes no filter control of its own. The server
  // searches (by name), filters, sorts and counts: each filter names the
  // query parameter the members route already reads. Both filters take
  // several values while the setting FILTER_SEVERAL is on (#139, rulings FM1
  // and FM2): the members any ticked choice fits, "None of these" among them.
  // Each value reaches the server as a repeated name (CBMGridBar.query).
  function includeGroups() { return (st.detail && st.detail.sentences && st.detail.sentences.include) || []; }
  var MEMBER_FILTERS = [
    { key: "channel", label: "Reachable by", kind: "several", was: "one", param: "channel",
      options: [{ value: "email", label: "Email" }, { value: "text", label: "Text" }, { value: "postcard", label: "Postcard" },
                { value: "none", label: "None of these" }] },
    // Which Include group brought each person in: a dynamic list with two or more.
    { key: "group", label: "Brought in by", kind: "several", was: "one", param: "group",
      when: function () { return isDynamic() && includeGroups().length > 1; },
      options: function () { return includeGroups().map(function (t, i) { return { value: String(i + 1), label: "Group " + (i + 1) + ": " + t }; }); } },
  ];
  var EMPTY_WORDS = { never: "Not run yet. Press Refresh to see who it holds today.", none: "Nobody is on this list." };
  var barSpec = {
    host: $("lm_bar"), noun: "member|members", server: true, filters: MEMBER_FILTERS,
    search: { placeholder: "Search by name" }, empty: EMPTY_WORDS.none,
    onChange: function () { loadMembers(); },
  };

  // The list's own columns (#141, task 5): only while Campaign list query is
  // on does the server name them, and then it sorts, filters and searches
  // every one. A filter's kind follows from what its column holds; its
  // parameter is the column's, and the server refuses any other.
  function own() { return (st.detail && st.detail.columns) || null; }
  function choicesFor(id) { return st.choices[id] || {}; }
  function columnFilters(c) {
    var name = "f." + c.id, f = { key: c.id, label: c.label, param: name };
    function more(x) { Object.keys(x).forEach(function (k) { f[k] = x[k]; }); return [f]; }
    function sent(value) { var out = {}; out[name] = value; return out; }
    if (c.key === "type") return more({ kind: "several", when: function () { return (choicesFor("type").options || []).length > 1; }, options: function () { return choicesFor("type").options || []; } });
    if (c.family === "choice" || c.family === "multi") return more({ kind: "several", options: c.options });
    if (c.family === "bool") return more({ kind: "one", why: "yes-no", options: [{ value: "yes", label: "Yes" }, { value: "no", label: "No" }] });
    if (c.family === "date") return more({ kind: "steps", why: "steps", dates: true, param: function (_, days) { return days ? sent(days.from + "~" + days.to) : {}; } });
    if (c.family === "number") return more({ kind: "steps", why: "steps", options: function () { return choicesFor(c.id).options || []; },
      notSet: function () { return !!choicesFor(c.id).blank; }, keep: function (v) { return v.replace("~", " to under "); } });
    if (c.family === "link") {
      // The linked records as tick boxes; a typed box where the list holds too many.
      return more({ kind: "several", when: function () { return !choicesFor(c.id).many; }, options: function () { return choicesFor(c.id).options || []; } })
        .concat([{ key: c.id + "-t", label: c.label, kind: "typed", when: function () { return !!choicesFor(c.id).many; }, param: function (v) { return sent("~" + v); } }]);
    }
    return c.family === "text" ? more({ kind: "typed" }) : [];
  }
  // What the panel cannot know from the columns: the ranges of a number, the
  // records of a link, and which columns have a blank. Read after the rows.
  async function loadChoices() {
    if (!own()) return;
    try { st.choices = (await api(listPath("/members/choices"))).choices || {}; } catch (_) { return; }
    own().shown.forEach(function (c) { grid.bar.setNotSet(c.id, c.family !== "number" && !!choicesFor(c.id).blank); });
    grid.bar.refresh();
  }

  // The shared grid (frontend/shared/grid.js): widths, the stripe, and a
  // multi-column sort the server does. Made once the list is read, because
  // its columns are the list's. A list with columns of its own remembers its
  // widths, sort and filters by itself, and fits the window (UI-37).
  var grid = null, scroll = null, ready = null, fitting = false;
  function makeGrid() {
    var mine = own(), key = "lists.members", spec = { onSort: function () { loadMembers(); }, toolbar: barSpec };
    if (mine) {
      barSpec.search = true;
      barSpec.filters = MEMBER_FILTERS.concat(mine.shown.reduce(function (all, c) { return all.concat(columnFilters(c)); }, []));
      // Never the key used while the switch is off: a remembered sort by any
      // column would be refused there.
      key += "." + (mine.own ? LIST_ID : "standard");
      if (mine.own) spec.fit = true;
    }
    spec.key = key;
    grid = CBMGrid.enhance($("lm_grid"), spec);
    fitting = $("lm_grid").classList.contains("cbm-grid--fit");
    scroll = CBMGridBar.scrollLoad($("lm_grid"), loadMoreMembers);
    // Reachable by is the member's own choice on any list, so it is
    // remembered. Brought in by names a group of this one list, so every visit
    // starts without it unless the address names it. The filter's value is one
    // text or a list (#139), and an empty list is not "no value" to a truth
    // test, so it is read through listOf.
    ready = grid.bar.ready.then(function () {
      if (CBMGridBar.listOf(grid.bar.get("group")).length && !CBMGridBar.addressValues(location.search).group) grid.bar.set("group", "", true);
      // A remembered sort on a column the list no longer has is dropped.
      var kept = grid.keys().filter(function (k) { return visibleColumns().some(function (c) { return c.key === k.col; }); });
      if (mine && kept.length !== grid.keys().length) grid.setSort(kept, true);
    });
  }
  // The columns: every one, always (UI-37 withdrew hiding columns).
  try { localStorage.removeItem("cbm.listMembers.columns"); } catch (_) {}
  function visibleColumns() {
    // A column's name in the grid and in a request is its id.
    if (own()) return own().shown.map(function (c) { return { key: c.id, label: c.label, sort: true, own: c.standard ? null : c }; });
    return COLUMNS.filter(function (c) { return !c.dynamicOnly || isDynamic(); });
  }

  // --- members ---------------------------------------------------------------------------

  function membersPath(offset) {
    // The same names in the same order as before #139; a filter with several
    // values ticked repeats its name once for each.
    return listPath("/members") + "?" + CBMGridBar.query(
      { detail: "true", offset: offset, limit: st.limit, q: grid.bar.view().search, sort: grid.sortParam() },
      grid.bar.params(), own() ? { tz: new Date().getTimezoneOffset() } : {}).toString();
  }
  // Edit list changed the columns while this page was open.
  function columnsChanged(res) {
    if (!own() || res.columns.join() === own().shown.map(function (c) { return c.id; }).join()) return false;
    notice("The columns of this list have changed. Reload the page to see them.", "warn");
    return true;
  }
  // The server reads a batch at a time; a name search or a sort by name reads
  // every member's name first.
  async function loadMembers() {
    await ready;
    var seq = ++st.seq, path = membersPath(0);
    try {
      var res = await (window.CBMBusy && CBMBusy.loading ? CBMBusy.loading($("lm_gridbox"), api(path)) : api(path));
      if (seq !== st.seq) return;   // a later read has replaced this one
      if (columnsChanged(res)) return;
      st.total = res.total; st.all = res.all == null ? res.total : res.all; st.rows = res.members || [];
      barSpec.empty = res.neverRun ? EMPTY_WORDS.never : EMPTY_WORDS.none;
      renderMembers(res);
      scroll.reset();
    } catch (e) { notice(e.message, "error"); }
  }
  // Further members as the page nears the end of the list (UI-22).
  async function loadMoreMembers() {
    if (!st.rows.length || st.rows.length >= st.total) return false;
    var seq = st.seq;
    try {
      var res = await api(membersPath(st.rows.length));
      if (seq !== st.seq) return false;   // the list was searched again meanwhile
      var more = res.members || [], tb = $("lm_rows");
      st.rows = st.rows.concat(more);
      more.forEach(function (m) { tb.appendChild(memberRow(m)); });
      grid.refresh();
      grid.bar.drawn({ shown: st.total, total: st.all, tbody: tb });
      return more.length > 0 && st.rows.length < st.total;
    } catch (e) { notice(e.message, "error"); return false; }
  }

  function recordLink(m) {
    if (m.missing) return null;
    if (m.type === "lead") return { href: "/campaigns/lead/" + encodeURIComponent(m.id), target: "cbm-lead-" + m.id };
    if (m.type === "contact") return { href: "/directory/contacts/record/" + encodeURIComponent(m.id), target: "cbm-contact-" + m.id };
    return null;
  }

  function reachCell(reach, letter) {
    if (reach == null) return el("td", "lm__muted", "?");
    return reach.indexOf(letter) >= 0 ? el("td", "lm__yes", "✓") : el("td", "lm__no", "—");
  }

  // A value of an added column, in words (UI-32).
  function shownAs(c, v) {
    if (v == null || v === "") return "—";
    if (Array.isArray(v)) return v.join(", ");
    if (typeof v === "boolean") return v ? "Yes" : "No";
    if (c.format === "date") { var p = String(v).split("-"); return new Date(+p[0], +p[1] - 1, +p[2]).toLocaleDateString([], { dateStyle: "medium" }); }
    if (c.format === "datetime") return fmtDay(String(v));
    if (c.format === "number") return num(v);
    if (c.format === "money") return (v < 0 ? "-$" : "$") + Math.abs(v).toLocaleString([], v % 1 ? { minimumFractionDigits: 2, maximumFractionDigits: 2 } : {});
    return String(v);
  }
  function isFigure(c) { return c.format === "number" || c.format === "money" || c.format === "plain"; }

  function memberRow(m) {
    var cols = visibleColumns(), dynamic = isDynamic(), system = st.list && st.list.system;
    var d = m.details || m.cells || {}, tr = el("tr");
    cols.forEach(function (c) {
      if (c.own) tr.appendChild(el("td", isFigure(c.own) ? "lm__num" : fitting ? null : "lm__cut", shownAs(c.own, d[c.key])));
      else if (c.key === "name") {
        var td = el("td", m.missing ? "lm__missing" : null), link = recordLink(m);
        if (link) { var a = el("a", null, m.name); a.href = link.href; a.target = link.target; a.rel = "noopener"; td.appendChild(a); }
        else td.textContent = m.name;
        tr.appendChild(td);
      }
      else if (c.key === "type") tr.appendChild(el("td", "lm__muted", TYPE_ONE[m.type] || m.type));
      else if (c.key === "reachEmail") tr.appendChild(reachCell(m.reach, "e"));
      else if (c.key === "reachText") tr.appendChild(reachCell(m.reach, "t"));
      else if (c.key === "reachPostcard") tr.appendChild(reachCell(m.reach, "p"));
      else if (c.key === "broughtInBy") { var bt = el("td"); if (m.broughtInBy) bt.appendChild(el("span", "lm__src", m.broughtInBy)); else bt.textContent = "—"; tr.appendChild(bt); }
      else if (c.key === "activity") tr.appendChild(el("td", "lm__muted", d.activity ? fmtDay(d.activity) : "—"));
      else { var v = d[c.key]; tr.appendChild(el("td", c.key === "company" ? null : "lm__muted", v == null || v === "" ? "—" : String(v))); }
    });
    if (dynamic && !system) {
      var act = el("td", "lm__act");
      var b = el("button", "lm__rowbtn", "Leave out…"); b.type = "button";
      b.addEventListener("click", function () { openExclude(m); });
      act.appendChild(b); tr.appendChild(act);
    }
    return tr;
  }

  function renderMembers(res) {
    var cols = visibleColumns(), dynamic = isDynamic(), system = st.list && st.list.system;
    // The headings are drawn again only when the columns change, so the
    // shared grid keeps their widths and handles.
    var sig = cols.map(function (c) { return c.key; }).join(",") + (dynamic && !system ? ",act" : "");
    if (sig !== headSig) {
      headSig = sig;
      var head = $("lm_head");
      head.textContent = "";
      cols.forEach(function (c) {
        var th = el("th", null, c.label);
        th.setAttribute("data-col", c.key);
        if (c.own && isFigure(c.own)) th.className = "lm__num";
        // A heading wider than its figures is still read in full.
        if (c.own) th.setAttribute("data-kind", c.own.format === "long" || c.own.format === "html" ? "long" : (isFigure(c.own) || c.own.family === "bool") && c.label.length < 12 ? "code" : "name");
        else if (fitting && c.key.indexOf("reach") === 0) th.setAttribute("data-kind", "code");
        if (c.own) th.title = c.label;
        if (!c.sort) { th.setAttribute("data-sortable", "false"); th.title = NOSORT; }
        head.appendChild(th);
      });
      if (dynamic && !system) {
        var th = el("th"); th.setAttribute("data-col", "actions"); th.setAttribute("data-sortable", "false");
        if (fitting) th.setAttribute("data-kind", "actions");
        th.appendChild(el("span", "lm__sr", "Actions")); head.appendChild(th);
      }
    }
    var tb = $("lm_rows");
    tb.textContent = "";
    st.rows.forEach(function (m) { tb.appendChild(memberRow(m)); });
    grid.refresh();
    grid.bar.drawn({ shown: st.total, total: st.all, tbody: tb });
    var un = $("lm_uncounted"), channel = CBMGridBar.listOf(grid.bar.params().channel).length > 0;
    un.hidden = !(res.uncounted && channel);
    un.textContent = res.uncounted ? plural(res.uncounted, "member has", "members have") + " not been counted since joining, so the Reachable by filter leaves them out. Press Refresh to count them." : "";
  }

  // --- Refresh and Export ---------------------------------------------------------------

  async function refresh() {
    if (st.list.status === "retired") { notice("A retired list is not counted — reactivate it first.", "warn"); return; }
    notice("Counting — a large list takes a minute.", "ok");
    try {
      var res = await api(listPath("/refresh"), { method: "POST", timeoutMs: 300000 });
      var c = res.counts || {};
      st.list.counts = res.counts; st.list.countedAt = res.countedAt;
      renderSummary();   // at once, not after the list is read again (#180)
      notice("Counted: " + plural(c.people, "person", "people") + " — email " + num(c.email) + ", text " + num(c.text) + ", postcard " + num(c.postcard) + ".", "ok");
      await loadList();
      await loadMembers();
      loadChoices();
    } catch (e) { notice(e.message, "error"); }
  }

  function exportCsv() {
    if (!st.all) { notice("Nobody is on this list to export.", "warn"); return; }
    var a = document.createElement("a"); a.href = API + listPath("/export") + (own() ? "?tz=" + new Date().getTimezoneOffset() : ""); a.rel = "noopener";
    document.body.appendChild(a); a.click(); a.remove();
    notice("Exporting every member as a CSV file — your browser saves it. The filters on this page do not apply to the file.", "ok");
  }

  // --- Leave out… -------------------------------------------------------------------------

  var excluding = null;

  async function openExclude(m) {
    if (st.list.status === "retired") { notice("A retired list cannot be changed — reactivate it first.", "warn"); return; }
    excluding = m;
    try { st.lists = (await api("/lists")).lists || []; } catch (e) { notice(e.message, "error"); return; }
    $("lm_exText").textContent = "Keep " + (m.name || "this person") + " off \"" + st.list.name + "\" by adding them to a static exclusion list this list leaves out. The list itself stays a search.";
    var already = ((st.list.recipe && st.list.recipe.exclude) || []).filter(function (g) { return g.kind === "list"; }).map(function (g) { return g.listId; });
    var opts = st.lists.filter(function (l) { return l.kind === "static" && l.status !== "retired" && l.id !== LIST_ID; })
      .sort(function (a, b) { return (already.indexOf(b.id) >= 0) - (already.indexOf(a.id) >= 0); });
    var sel = $("lm_exTarget");
    sel.textContent = "";
    opts.forEach(function (l) { var o = el("option", null, l.name); o.value = l.id; sel.appendChild(o); });
    var n = el("option", null, "+ New list"); n.value = "__new"; sel.appendChild(n);
    sel.value = opts.length ? opts[0].id : "__new";
    $("lm_exNew").value = st.list.name + " — do not include";
    $("lm_exNewWrap").hidden = sel.value !== "__new";
    $("lm_exMsg").textContent = "";
    $("lm_excludeDlg").showModal();
  }

  async function confirmExclude() {
    var sel = $("lm_exTarget"), payload = { key: excluding.key };
    if (sel.value === "__new") {
      var name = $("lm_exNew").value.trim();
      if (!name) { $("lm_exMsg").textContent = "Name the new exclusion list."; return; }
      payload.newName = name;
    } else payload.targetListId = sel.value;
    try {
      var res = await api(listPath("/exclude"), { method: "POST", body: payload });
      $("lm_excludeDlg").close();
      notice((excluding.name || "The person") + " is on \"" + res.exclusionList.name + "\"" + (res.linked ? ", which this list now leaves out." : " and stays off this list."), "ok");
      await loadList();
      await loadMembers();
      recountQuietly();
    } catch (e) { $("lm_exMsg").textContent = e.message; }
  }

  // The stored counts after a Leave out, without holding the page.
  function recountQuietly() {
    api(listPath("/refresh"), { method: "POST", timeoutMs: 300000 })
      .then(function () { return loadList(); })
      .catch(function () { /* the next count catches up */ });
  }

  // --- wiring -------------------------------------------------------------------------

  $("lm_refreshBtn").addEventListener("click", refresh);
  $("lm_exportBtn").addEventListener("click", exportCsv);
  $("lm_exTarget").addEventListener("change", function () { $("lm_exNewWrap").hidden = $("lm_exTarget").value !== "__new"; });
  $("lm_exCancel").addEventListener("click", function () { $("lm_excludeDlg").close(); });
  $("lm_exOk").addEventListener("click", confirmExclude);

  (async function init() {
    if (!LIST_ID) { notice("This address names no list.", "error"); return; }
    try { await loadList(); } catch (e) { $("lm_title").textContent = "This list could not be opened"; notice(e.message, "error"); return; }
    makeGrid();
    await loadMembers();
    loadChoices();
  })();
})();
