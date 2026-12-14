/* Analytics app (Phase A viewer + Phase B authoring). Vanilla JS, no build.
 * Viewer: the code-seeded + authored system pages with the four CBMCharts
 * renderers, a time-range selector, and Refresh. Manage (admins/authors):
 * a metric builder + a page composer over /analytics/api/admin/*.
 */
(function () {
  "use strict";

  var API = "/analytics/api";
  var RANGE_LABELS = {
    last7d: "Last 7 days", last30d: "Last 30 days", last90d: "Last 90 days",
    quarter: "This quarter", ytd: "Year to date", last12mo: "Last 12 months",
    all: "All time",
  };
  // The upgrade's page defaults (AU2): periods relative to the viewing day.
  var UPGRADE_DEFAULTS = { fq: "This fiscal quarter", "fq-1": "Last fiscal quarter",
    fytd: "Fiscal year to date", "fy-1": "Last fiscal year", last7d: "Last 7 days",
    last30d: "Last 30 days", last90d: "Last 90 days", last12mo: "Last 12 months", all: "All time" };
  var LEGACY_TO_FISCAL = { quarter: "fq", ytd: "fytd" };
  var SHAPE_BY_KIND = { count: "scalar", sum: "scalar", avg: "scalar",
    group_by: "breakdown", bucket: "series", list: "rows", rank: "breakdown",
    ratio: "scalar", funnel: "breakdown" };
  // The richer builder (AU8), offered while the analytics upgrade is on.
  var UPGRADE_KIND_OPTS = [["ratio", "Ratio of two metrics"], ["funnel", "Funnel of metrics"]];
  var INTERVAL_OPTS = [["auto", "Follow the date range"], ["day", "Day"], ["week", "Week"],
    ["month", "Month"], ["quarter", "Fiscal quarter"], ["fiscal_year", "Fiscal year"]];
  var KIND_OPTS = [["count", "Count of records"], ["sum", "Sum of a field"],
    ["avg", "Average of a field"], ["group_by", "Group by a field"],
    ["bucket", "Over time (monthly)"], ["list", "List of records"],
    ["rank", "Ranking (highest first)"]];
  var VIZ_BY_SHAPE = { scalar: [["stat", "Number"]],
    series: [["line", "Line"], ["area", "Area"], ["bar", "Bars"]],
    breakdown: [["bar", "Bars"], ["pie", "Pie"], ["rank", "Ranked list"]], rows: [["table", "Table"]],
    matrix: [["stacked", "Stacked bars"], ["grouped", "Side-by-side bars"], ["table", "Table"]] };
  // A ranking offers its own two displays, the ranked list first; a funnel too.
  var VIZ_BY_KIND = { rank: [["rank", "Ranked list"], ["bar", "Bars"]],
    funnel: [["funnel", "Funnel"], ["bar", "Bars"]] };
  var RANK_TOP_DEFAULT = 10;
  var OPERATORS = [["equals", "="], ["notEquals", "≠"], ["in", "in (comma list)"],
    ["greaterThan", ">"], ["lessThan", "<"],
    ["relativeAfter", "in the last…"], ["relativeBefore", "older than…"],
    ["isNull", "is empty"], ["isNotNull", "is not empty"]];
  var REL_OPS = { relativeAfter: 1, relativeBefore: 1 };
  var DATE_UNITS = [["day", "days"], ["week", "weeks"], ["month", "months"]];
  // The metric library's shapes, in the words the page shows.
  var SHAPE_LABELS = { scalar: "Number", series: "Trend over time", breakdown: "Breakdown", rows: "List", ranking: "Ranking",
    matrix: "Breakdown by two fields", ratio: "Ratio", funnel: "Funnel" };
  var SOURCE_LABELS = { yours: "Yours", builtin: "Built-in", changed: "Built-in (changed)" };
  var NO_ENTITY = "_none";
  var NO_ENTITY_LABEL = "Built-in calculation";

  var $ = function (id) { return document.getElementById(id); };
  var state = { crmUrl: null, pages: [], pageKey: null, range: null,
    canAuthor: false, authoringAvailable: false, metricShapes: {}, allMetrics: [] };

  function show(node, on) { if (node) node.hidden = !on; }
  // The member's own home page is a location of its own (My Analytics): one
  // dashboard, drawn for each member from their own mentor profile.
  var HOME_SCOPE = "MyHomePage", HOME_SCOPE_LABEL = "Home page: My Analytics";
  var MENTOR_TYPE = "CMentorProfile";

  function h(tag, props) {
    var e = document.createElement(tag);
    props = props || {};
    for (var k in props) {
      if (!props.hasOwnProperty(k) || props[k] == null) continue;
      if (k === "class") e.className = props[k];
      else if (k === "html") e.innerHTML = props[k];
      else if (k === "text") e.textContent = props[k];
      else if (k.slice(0, 2) === "on") e[k.toLowerCase()] = props[k];
      else e.setAttribute(k, props[k]);
    }
    for (var i = 2; i < arguments.length; i++) {
      var kids = arguments[i];
      (Array.isArray(kids) ? kids : [kids]).forEach(function (c) {
        if (c == null) return;
        e.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
      });
    }
    return e;
  }
  // The shared grid (prds/shared-grid-plan.md § 12) on the two library
  // lists: resizable columns, shading and a sort in place (every row is
  // here; a row's buttons move with it). The actions column has no heading,
  // so it never sorts. The lists open in their own order until someone sorts.
  function fitGrid(table, key, onFilters) {
    return window.CBMGrid ? window.CBMGrid.enhance(table, { key: key, onFilters: onFilters }) : null;
  }
  function busyOver(el, promise) {
    return window.CBMBusy && window.CBMBusy.loading ? window.CBMBusy.loading(el, promise) : promise;
  }
  function opt(v, label, sel) { var o = h("option", { value: v }, label); if (sel) o.selected = true; return o; }

  function fail(msg) { show($("dashView"), false); show($("manageView"), false); show($("msgView"), true); $("msgText").textContent = msg; }
  // A message goes where the person is looking: the open pop-up, else the
  // Manage view, else the dashboards (the dashboard line is hidden in Manage).
  function notice(msg) {
    var n = !$("editorModal").hidden ? $("editorMsg") : (!$("manageView").hidden ? $("manageNotice") : $("notice"));
    ["notice", "manageNotice", "editorMsg"].forEach(function (id) { if ($(id) !== n) show($(id), false); });
    if (!msg) { show(n, false); return; }
    n.textContent = msg; show(n, true);
  }

  async function api(path, opts) {
    var r = await (window.CBMBusy ? CBMBusy.fetch(API + path, opts) : fetch(API + path, opts));
    if (r.status === 401) { location.href = "/?next=/analytics/"; throw new Error("unauth"); }
    var body = null;
    try { body = await r.json(); } catch (e) { /* non-JSON */ }
    if (!r.ok) throw new Error((body && body.detail) || ("Request failed (" + r.status + ")"));
    return body;
  }
  function jsonBody(obj) { return { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(obj) }; }

  function fmtWhen(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    return isNaN(d) ? "" : d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  }

  // ========================================================================
  // Viewer
  // ========================================================================
  function renderTabs() {
    var tabs = $("pageTabs"); tabs.innerHTML = "";
    if (state.pages.length < 2) { show(tabs, false); return; }
    show(tabs, true);
    state.pages.forEach(function (p) {
      tabs.appendChild(h("button", {
        class: "an__tab" + (p.key === state.pageKey ? " is-active" : ""),
        role: "tab", onClick: function () { state.pageKey = p.key; state.compare = null; state.filters = {}; state.filterKeys = []; loadPage(); },
      }, p.title));
    });
  }
  function renderRangeSelect(tr) {
    var sel = $("rangeSelect"); sel.innerHTML = "";
    var isCustom = String(tr.key || "").indexOf("custom") === 0;
    if (tr.options) {
      // The analytics upgrade (AU2): fiscal quarters and years, the rolling
      // ranges and a custom range, each with the server's own words.
      var groups = {};
      tr.options.forEach(function (o) {
        var g = groups[o.group];
        if (!g) { g = groups[o.group] = h("optgroup", { label: o.group }); sel.appendChild(g); }
        g.appendChild(opt(o.key, o.label, o.key === tr.key || (isCustom && o.key === "custom")));
      });
      if (!isCustom && !tr.options.some(function (o) { return o.key === tr.key; }))
        sel.appendChild(opt(tr.key, tr.label, true));   // a page default no longer listed
    } else {
      (tr.presets || []).forEach(function (key) { sel.appendChild(opt(key, RANGE_LABELS[key] || key, key === tr.key)); });
    }
    state.range = isCustom ? "custom" : tr.key;
    show($("customRange"), isCustom);
    if (isCustom) {
      if (tr.start) $("customFrom").value = tr.start.slice(0, 10);
      if (tr.end) $("customTo").value = tr.end.slice(0, 10);
    }
  }
  function renderCompareSelect(cmp) {
    var wrap = $("compareWrap");
    if (!cmp) { show(wrap, false); return; }
    var sel = $("compareSelect"); sel.innerHTML = "";
    cmp.options.forEach(function (o) {
      sel.appendChild(opt(o.key, o.label + (o.key === cmp.default ? " (page default)" : ""), o.key === cmp.mode));
    });
    state.compare = cmp.mode;
    sel.title = cmp.reason || cmp.label || "";
    show(wrap, true);
  }
  // --- dashboard filters (AU7) ----------------------------------------------
  // The author's drop-down lists; each narrows every panel at once. Their
  // values ride the page's address, so a filtered view can be bookmarked.
  function renderFilterBar(bar) {
    var host = $("filterBar"); host.innerHTML = "";
    if (!bar || !bar.length) { show(host, false); state.filterKeys = []; return; }
    state.filters = state.filters || {};
    state.filterKeys = bar.map(function (f) { return f.key; });
    bar.forEach(function (f) {
      var sel = h("select", { "aria-label": f.label });
      sel.appendChild(opt("", "All", !f.value));
      f.options.forEach(function (o) { sel.appendChild(opt(o.value, o.label, o.value === f.value)); });
      state.filters[f.key] = f.value || "";
      sel.onchange = function () { state.filters[f.key] = sel.value; loadPage(); };
      host.appendChild(h("label", { class: "an__fitem" }, h("span", {}, f.label), sel));
    });
    var clear = h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn",
      onClick: function () { (state.filterKeys || []).forEach(function (k) { state.filters[k] = ""; }); loadPage(); } }, "Clear filters");
    host.appendChild(clear);
    show(host, true);
  }
  function filterValues() {
    var out = {};
    (state.filterKeys || []).forEach(function (k) { out[k] = (state.filters || {})[k] || ""; });
    Object.keys(state.filters || {}).forEach(function (k) { if (!(k in out)) out[k] = state.filters[k]; });
    return out;
  }
  function filterQuery() {
    var f = filterValues();
    return Object.keys(f).map(function (k) { return "&f." + encodeURIComponent(k) + "=" + encodeURIComponent(f[k]); }).join("");
  }
  // The view in the address bar: page, range, comparison and filters.
  function syncAddress() {
    if (!state.upgrade || !window.history || !history.replaceState) return;
    var q = "?page=" + encodeURIComponent(state.pageKey || "") + "&" + rangeQuery();
    history.replaceState(null, "", location.pathname + q);
  }
  function rangeQuery() {
    var q = state.range ? "range=" + encodeURIComponent(state.range) : "";
    if (state.compare) q += "&compare=" + encodeURIComponent(state.compare);
    q += filterQuery();
    q = q.replace(/^&/, "");
    if (state.range === "custom") {
      q += "&from=" + encodeURIComponent($("customFrom").value || "") +
        "&to=" + encodeURIComponent($("customTo").value || "");
    }
    return q;
  }
  function applyCustomRange() {
    var f = $("customFrom").value, t = $("customTo").value;
    if (!f || !t) { notice("Choose both a From day and a To day, then click Apply."); return; }
    if (f > t) { notice("The From day is after the To day. Change one of them, then click Apply."); return; }
    state.range = "custom"; loadPage();
  }
  function panelCard(panel) {
    var span = Math.max(3, Math.min(12, panel.width || 4));
    var meta = "", res = panel.result || {};
    if (!res.error) meta = res.cached ? "as of " + fmtWhen(res.computedAt) : "live";
    var body = h("div", { class: "an-panel__body" });
    var art = h("article", { class: "an-panel" },
      h("header", { class: "an-panel__head" }, h("h3", {}, panel.title), h("span", { class: "an-panel__meta" }, meta)),
      body);
    art.style.setProperty("--span", span);
    if (state.upgrade && window.CBMDrill) CBMDrill.panelMenu(art.querySelector(".an-panel__head"), panel, { page: state.pageKey, query: viewQuery });
    try { CBMCharts.renderPanel(body, panel, { crmUrl: state.crmUrl, onDrill: drillHandler() }); }
    catch (e) { body.innerHTML = '<p class="anc-err">Could not render this panel.</p>'; }
    return art;
  }
  // Drill-down (AU5): every figure, bar, slice and point opens its records.
  function viewQuery() {
    var q = { range: state.range || null, compare: state.compare || null, filters: filterValues() };
    if (state.range === "custom") { q.from = $("customFrom").value || null; q.to = $("customTo").value || null; }
    return q;
  }
  function drillHandler() {
    if (!state.upgrade || !window.CBMDrill) return null;
    return CBMDrill.handler({ page: state.pageKey, query: viewQuery });
  }
  function renderPanels(body) {
    var grid = $("panelGrid"); grid.innerHTML = "";
    $("pageSubtitle").textContent = (body.page && body.page.subtitle) || "";
    (body.panels || []).forEach(function (p) { grid.appendChild(panelCard(p)); });
    if (!(body.panels || []).length) grid.innerHTML = '<p class="an__empty">No panels on this page yet.</p>';
  }
  async function loadPage(force) {
    if (!state.pageKey) return;
    show($("loadingState"), true); notice(""); renderTabs();
    try {
      var rq = rangeQuery();
      var qs = rq ? "?" + rq : "";
      var body = await busyOver($("panelGrid"), force
        ? api("/pages/" + state.pageKey + "/refresh" + qs, { method: "POST" })
        : api("/pages/" + state.pageKey + qs));
      renderRangeSelect(body.timeRange); renderCompareSelect(body.compare); renderFilterBar(body.filters);
      renderPanels(body); syncAddress();
      if (body.compare && body.compare.reason) notice(body.compare.reason);
    } catch (e) { if (e.message !== "unauth") notice(e.message); }
    finally { show($("loadingState"), false); }
  }
  async function reloadPageList() {
    try { state.pages = (await api("/pages")).pages || []; } catch (e) { /* keep */ }
    if (state.pages.length && !state.pages.some(function (p) { return p.key === state.pageKey; }))
      state.pageKey = state.pages[0].key;
  }

  // ========================================================================
  // Manage (Phase B authoring)
  // ========================================================================
  function showManage() {
    show($("dashView"), false); show($("manageView"), true);
    switchMTab("metrics");
  }
  function showViewer() {
    show($("manageView"), false); show($("dashView"), true);
    reloadPageList().then(function () { renderTabs(); loadPage(); });
  }
  function switchMTab(tab) {
    document.querySelectorAll(".an__mtab").forEach(function (b) { b.classList.toggle("is-active", b.dataset.mtab === tab); });
    show($("mPanelMetrics"), tab === "metrics"); show($("mPanelPages"), tab === "pages");
    show($("mPanelSuggestions"), tab === "suggestions");
    if (tab === "metrics") loadMetrics();
    else if (tab === "suggestions") { if (window.CBMAgent) CBMAgent.loadSuggestions(); }
    else loadPagesAdmin();
  }

  // --- metrics list ---
  async function loadMetrics() {
    var host = $("metricList"); host.innerHTML = "Loading…";
    var data;
    try { data = await busyOver(host, api("/admin/metrics")); } catch (e) { host.innerHTML = ""; host.appendChild(h("p", { class: "an__empty" }, e.message)); return; }
    state.metricShapes = {}; state.allMetrics = [];
    (data.builtins || []).forEach(function (m) { state.metricShapes[m.key] = m.result_shape; state.allMetrics.push({ key: m.key, name: m.name, builtin: true, applies_to: m.applies_to || ["system"] }); });
    state.metricKinds = state.metricKinds || {};
    (data.metrics || []).forEach(function (m) { state.metricShapes[m.key] = m.result_shape; state.metricKinds[m.key] = ((m.definition || {}).aggregation || {}).kind; state.allMetrics.push({ key: m.key, name: m.name, applies_to: m.applies_to || ["system"] }); });
    state.recordTypes = data.recordTypes || [];
    host.innerHTML = "";
    var typeLabel = {};
    state.recordTypes.forEach(function (rt) { typeLabel[rt.entity] = rt.label; });
    var table = h("table", { class: "an__mtable" }, h("thead", {}, h("tr", {},
      h("th", { "data-col": "name" }, "Name"), h("th", { "data-col": "key" }, "Key"),
      h("th", { "data-col": "entity" }, "Record type"), h("th", { "data-col": "shape" }, "Shape"),
      h("th", { "data-col": "usedBy" }, "Used by"), h("th", { "data-col": "actions" }, ""))));
    var tb = h("tbody");
    var rows = [];
    // One row of the library, carrying what the search and filters read.
    function libRow(m, source, nameCell, actions) {
      var entity = m.entity || NO_ENTITY;
      var entityText = m.entity ? (typeLabel[m.entity] || m.entity) : NO_ENTITY_LABEL;
      var used = m.usedBy || [];
      var mk = ((m.definition || {}).aggregation || {}).kind;
      var shapeKey = mk === "rank" ? "ranking" : (mk === "ratio" || mk === "funnel") ? mk : m.result_shape;
      var tr = h("tr", {},
        h("td", {}, nameCell), h("td", { class: "an__mono" }, m.key),
        h("td", {}, entityText),
        h("td", {}, SHAPE_LABELS[shapeKey] || shapeKey || "—"),
        h("td", {}, used.join(", ") || "—"),
        h("td", { class: "an__row-actions" }, actions));
      tr._mf = {
        text: [m.name, m.key, entityText].join(" ").toLowerCase(),
        entity: entity, applies: m.applies_to || ["system"], source: source,
        used: used.length ? "yes" : "no", shape: shapeKey || "",
      };
      rows.push(tr);
      return tr;
    }
    // Authored + customized-built-in metrics: Edit + Delete (a customized
    // built-in also offers "Reset to default").
    (data.metrics || []).forEach(function (m) {
      var name = m.overridesBuiltin ? h("span", {}, m.name, h("span", { class: "an__tag" }, "built-in")) : m.name;
      var actions = rowActions("Edit", function () { openMetricEditor(m); }, withUpgrade(m, m.overridesBuiltin
        ? [{ label: "Reset to default", run: function () { resetMetric(m); } },
           { label: "Delete", danger: true, run: function () { suppressBuiltin(m.key, m.name); } }]
        : [{ label: "Delete", danger: true, run: function () { deleteMetric(m); } }]));
      tb.appendChild(libRow(m, m.overridesBuiltin ? "changed" : "yours", name, actions));
    });
    // Built-in metrics behave like the rest: Edit (if it fits the builder) +
    // Delete. A built-in that reads the app's operational data can't be redefined
    // in the builder — it shows a note and can still be deleted.
    (data.builtins || []).forEach(function (m) {
      // Edit is always offered; a built-in that reads the app's own data
      // says why it cannot be redefined, in a pop-up (buttons never hidden).
      var actions = rowActions("Edit", function () { m.editable ? customizeMetric(m) : explainAppData(m); },
        withUpgrade(m, [{ label: "Delete", danger: true, run: function () { suppressBuiltin(m.key, m.name); } }]));
      tb.appendChild(libRow(m, "builtin",
        h("span", {}, m.name, h("span", { class: "an__tag" }, "built-in")), actions));
    });
    table.appendChild(tb); host.appendChild(table);
    state.metricRows = rows;
    state.metricTable = table;
    state.metricGrid = fitGrid(table, "analytics.metrics", uiRestorer(UI_LISTS.metrics));
    fillMetricFilter(rows, typeLabel);
    applyMetricFilter();
    // Restore deleted built-ins.
    var hidden = data.hiddenBuiltins || [];
    if (hidden.length) {
      var box = h("div", { class: "an__restore" }, h("span", { class: "an__hint" }, "Deleted built-ins:"));
      hidden.forEach(function (m) {
        box.appendChild(h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn",
          onClick: function () { restoreBuiltin(m.key, m.name); } }, "Restore " + m.name));
      });
      host.appendChild(box);
    }
  }

  // --- the library's search and filters ---------------------------------------
  // The whole library is read at once, so searching and filtering run in the
  // browser. The choices last until Clear or leaving the page, and survive the
  // list's reload after a save or a delete.
  var MF_SELECTS = ["mfEntity", "mfApplies", "mfSource", "mfUsed", "mfShape"];

  function fillSelect(id, anyLabel, pairs) {
    var sel = $(id); if (!sel) return;
    var cur = (state.metricFilter || {})[id] || "";
    sel.innerHTML = "";
    sel.appendChild(opt("", anyLabel, !cur));
    var found = false;
    pairs.forEach(function (p) { if (p[0] === cur) found = true; sel.appendChild(opt(p[0], p[1], p[0] === cur)); });
    // A choice that no longer matches any metric stays shown, so the empty
    // result explains itself rather than silently resetting.
    if (cur && !found) sel.appendChild(opt(cur, cur, true));
  }

  function fillMetricFilter(rows, typeLabel) {
    var ents = {}, applies = {}, shapes = {};
    rows.forEach(function (tr) {
      ents[tr._mf.entity] = 1; shapes[tr._mf.shape] = 1;
      tr._mf.applies.forEach(function (a) { applies[a] = 1; });
    });
    function scopeLabel(a) { return a === "system" ? "System (org-wide)" : a === HOME_SCOPE ? HOME_SCOPE_LABEL : (typeLabel[a] || a); }
    function byLabel(a, b) { return a[1].localeCompare(b[1]); }
    var entPairs = Object.keys(ents).filter(function (e) { return e !== NO_ENTITY; })
      .map(function (e) { return [e, typeLabel[e] || e]; }).sort(byLabel);
    if (ents[NO_ENTITY]) entPairs.push([NO_ENTITY, NO_ENTITY_LABEL]);
    var appliesPairs = Object.keys(applies).map(function (a) { return [a, scopeLabel(a)]; }).sort(function (a, b) {
      return a[0] === "system" ? -1 : b[0] === "system" ? 1 : byLabel(a, b);
    });
    fillSelect("mfEntity", "All record types", entPairs);
    fillSelect("mfApplies", "Anywhere", appliesPairs);
    fillSelect("mfSource", "All sources", [["yours", SOURCE_LABELS.yours], ["builtin", SOURCE_LABELS.builtin], ["changed", SOURCE_LABELS.changed]]);
    fillSelect("mfUsed", "Used or not", [["yes", "Used on a page"], ["no", "Not on any page"]]);
    fillSelect("mfShape", "All shapes", ["scalar", "series", "breakdown", "rows", "ranking", "matrix", "ratio", "funnel"].filter(function (k) { return shapes[k]; })
      .map(function (k) { return [k, SHAPE_LABELS[k]]; }));
    var search = $("mfSearch"); if (search) search.value = (state.metricFilter || {}).search || "";
  }

  function readMetricFilter() {
    var f = { search: ($("mfSearch").value || "").trim().toLowerCase() };
    MF_SELECTS.forEach(function (id) { f[id] = $(id).value; });
    state.metricFilter = f;
    return f;
  }

  function applyMetricFilter() {
    var rows = state.metricRows || [], table = state.metricTable;
    if (!table) return;
    var f = readMetricFilter(), ui = uiOn();
    if (ui) uiSetupList(UI_LISTS.metrics);
    var words = f.search ? f.search.split(/\s+/) : [];
    var shown = rows.filter(function (tr) {
      var d = tr._mf;
      if (ui ? !CBMGrid.matches(uiRowText(tr), f.search) : words.some(function (w) { return d.text.indexOf(w) < 0; })) return false;
      if (f.mfEntity && d.entity !== f.mfEntity) return false;
      if (f.mfApplies && d.applies.indexOf(f.mfApplies) < 0) return false;
      if (f.mfSource && d.source !== f.mfSource) return false;
      if (f.mfUsed && d.used !== f.mfUsed) return false;
      if (f.mfShape && d.shape !== f.mfShape) return false;
      return true;
    });
    // Rows that do not match are taken out, not hidden, so the grid's
    // alternating colours and its sort stay right.
    var tb = table.tBodies[0];
    while (tb.firstChild) tb.removeChild(tb.firstChild);
    shown.forEach(function (tr) { tb.appendChild(tr); });
    if (state.metricGrid) state.metricGrid.refresh();
    if (ui) { uiAfterFilter(UI_LISTS.metrics, shown, rows, f.search); return; }
    MF_SELECTS.forEach(function (id) { $(id).classList.toggle("is-set", !!f[id]); });
    var filtered = !!f.search || MF_SELECTS.some(function (id) { return !!f[id]; });
    var empty = $("metricEmpty");
    if (!shown.length && rows.length) {
      if (!empty) { empty = h("p", { class: "an__empty", id: "metricEmpty" }, "No metric matches. Change the search or the filters, or click Clear."); table.parentNode.insertBefore(empty, table.nextSibling); }
    } else if (empty) empty.remove();
    $("mfCount").textContent = filtered
      ? shown.length + " of " + rows.length + " metrics"
      : rows.length + " metric" + (rows.length === 1 ? "" : "s");
  }

  function clearMetricFilter() {
    $("mfSearch").value = "";
    MF_SELECTS.forEach(function (id) { $(id).value = ""; });
    applyMetricFilter();
    $("mfSearch").focus();
  }

  // --- row actions: a button, an Other actions menu, and pop-ups ------------
  // Doug's rule (11-15-26, 12-04-26): actions are buttons on the right, the
  // lesser ones under Other actions ▾ with no descriptions, and every action
  // opens a pop-up window. Nothing is hidden or disabled.
  function closeMenus() {
    document.querySelectorAll(".an__menu").forEach(function (m) { m.hidden = true; });
    document.querySelectorAll(".an__menuwrap > button").forEach(function (b) { b.setAttribute("aria-expanded", "false"); });
  }
  document.addEventListener("click", closeMenus);
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") closeMenus(); });

  function rowActions(mainLabel, mainRun, items) {
    var main = h("button", { type: "button", class: "cbm-button an__rowbtn", onClick: mainRun }, mainLabel);
    if (!items.length) return [main];  // a row with one action has no menu
    var more = h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn",
      "aria-haspopup": "menu", "aria-expanded": "false" }, "Other actions ▾");
    var ul = h("ul", { class: "an__menu", role: "menu" }); ul.hidden = true;
    items.forEach(function (it) {
      var b = h("button", { type: "button", role: "menuitem", class: it.danger ? "an__danger" : "",
        onClick: function () { closeMenus(); it.run(); } }, it.label);
      ul.appendChild(h("li", { role: "none" }, b));
    });
    more.addEventListener("click", function (ev) {
      ev.stopPropagation();
      var open = ul.hidden;
      closeMenus();
      if (open) { ul.hidden = false; more.setAttribute("aria-expanded", "true"); }
    });
    return [main, h("span", { class: "an__menuwrap" }, more, ul)];
  }

  // The upgrade's actions on a metric row, first in Other actions.
  function withUpgrade(m, items) {
    if (!state.upgrade) return items;
    return [{ label: "Baseline", run: function () { openBaselineEditor(m); } }].concat(items);
  }

  // --- baselines (the analytics upgrade, AU4) --------------------------------
  // One figure per fiscal year, optional quarter figures that win where
  // given, and whether higher or lower is better.
  async function openBaselineEditor(m) {
    var data;
    try { data = await api("/admin/baselines/" + encodeURIComponent(m.key)); }
    catch (e) { notice(e.message); return; }
    var form = h("div", { class: "an__form" });
    if (data.shape === "rows") {
      openModal("Baseline of “" + data.name + "”", h("p", {}, "This metric is a list of records. A list has no figure to set a baseline for."), []);
      return;
    }
    var higher = h("input", { type: "radio", name: "anBetter", value: "higher" });
    var lower = h("input", { type: "radio", name: "anBetter", value: "lower" });
    (data.higherIsBetter ? higher : lower).checked = true;
    form.appendChild(h("div", { class: "an__form-label" }, "Which side is good"));
    form.appendChild(h("label", { class: "an__chk" }, higher, h("span", {}, "Higher is better")));
    form.appendChild(h("label", { class: "an__chk" }, lower, h("span", {}, "Lower is better")));
    form.appendChild(h("p", { class: "an__hint" }, data.timeAware
      ? "This metric follows the date range, so its yearly figure is spread over the days of the range chosen. Quarter figures, where given, win for their quarter."
      : "This metric counts how things stand now, so its figure is shown as written for the quarter or fiscal year the range ends in."));
    var table = h("table", { class: "an__mtable an__btable" }, h("thead", {}, h("tr", {},
      h("th", { "data-col": "fy" }, "Fiscal year"), h("th", { "data-col": "year" }, "Year"),
      h("th", { "data-col": "q1" }, "Q1"), h("th", { "data-col": "q2" }, "Q2"),
      h("th", { "data-col": "q3" }, "Q3"), h("th", { "data-col": "q4" }, "Q4"),
      h("th", { "data-col": "actions" }, ""))));
    var tb = h("tbody"); table.appendChild(tb);
    var byYear = {};
    (data.figures || []).forEach(function (f) { (byYear[f.fiscal_year] = byYear[f.fiscal_year] || {})[f.quarter] = f.value; });
    function yearRow(fy, vals) {
      vals = vals || {};
      var fyIn = h("input", { type: "number", class: "an__b-fy", value: fy, step: "1", "aria-label": "Fiscal year" });
      var cells = [0, 1, 2, 3, 4].map(function (q) {
        return h("input", { type: "number", step: "any", class: "an__b-v", "data-q": String(q),
          value: vals[q] != null ? String(vals[q]) : "", "aria-label": q ? "Q" + q : "Year" });
      });
      var tr = h("tr", {}, h("td", {}, h("span", {}, "FY"), fyIn));
      cells.forEach(function (c) { tr.appendChild(h("td", {}, c)); });
      tr.appendChild(h("td", {}, h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn",
        onClick: function () { tr.remove(); } }, "Remove")));
      tb.appendChild(tr);
    }
    Object.keys(byYear).sort().forEach(function (fy) { yearRow(fy, byYear[fy]); });
    if (!Object.keys(byYear).length) yearRow(data.currentFiscalYear);
    form.appendChild(table);
    form.appendChild(h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn an__addbtn",
      onClick: function () {
        var last = 0;
        tb.querySelectorAll(".an__b-fy").forEach(function (i) { last = Math.max(last, parseInt(i.value, 10) || 0); });
        yearRow(last ? last + 1 : data.currentFiscalYear);
      } }, "+ Add a fiscal year"));
    form.appendChild(h("p", { class: "an__hint" }, "A fiscal year with no figure carries the last earlier year's figures forward. Leave a quarter empty to spread the year's figure over it."));
    async function save() {
      var figures = [];
      var bad = "";
      tb.querySelectorAll("tr").forEach(function (tr) {
        var fy = parseInt(tr.querySelector(".an__b-fy").value, 10);
        tr.querySelectorAll(".an__b-v").forEach(function (inp) {
          if (inp.value === "") return;
          if (!fy) { bad = "Each row needs its fiscal year."; return; }
          figures.push({ fiscal_year: fy, quarter: parseInt(inp.dataset.q, 10), value: parseFloat(inp.value) });
        });
      });
      if (bad) { notice(bad); return; }
      try {
        await api("/admin/baselines/" + encodeURIComponent(m.key), { method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ higher_is_better: higher.checked, figures: figures }) });
        closeModal(); notice("The baseline of “" + data.name + "” is saved.");
      } catch (e) { notice(e.message); }
    }
    openModal("Baseline of “" + data.name + "”", form, [h("button", { class: "cbm-button", onClick: save }, "Save baseline")]);
  }

  // A pop-up that says what an action will do, and does it on the button.
  // A refusal stays in the pop-up, in words.
  function confirmAction(title, text, label, danger, run) {
    var btn = h("button", { type: "button", class: "cbm-button" + (danger ? " an__danger-btn" : "") }, label);
    btn.addEventListener("click", async function () {
      try { await run(); closeModal(); }
      catch (e) { notice(e.message); }
    });
    openModal(title, h("p", {}, text), [btn]);
  }
  function explainAppData(m) {
    openModal("Edit “" + m.name + "”", h("p", {}, "This built-in metric reads the application's own records, not the CRM, so the metric builder cannot redefine it. You can still place it on a page, or delete it from Other actions."), []);
  }

  function deleteMetric(m) {
    confirmAction("Delete “" + m.name + "”", "The metric is deleted from the library. This cannot be undone. A metric that a page uses cannot be deleted: the message here names the page.",
      "Delete metric", true, async function () { await api("/admin/metrics/" + m.id, { method: "DELETE" }); loadMetrics(); });
  }
  function resetMetric(m) {
    confirmAction("Reset “" + m.name + "” to its default", "Your changes to this built-in metric are discarded and the shipped version comes back.",
      "Reset to default", false, async function () { await api("/admin/metrics/" + m.id, { method: "DELETE" }); loadMetrics(); });
  }
  async function customizeMetric(m) {
    try {
      var r = await api("/admin/metrics/customize/" + encodeURIComponent(m.key), { method: "POST" });
      openMetricEditor(r.metric);
    } catch (e) { notice(e.message); }
  }
  function suppressBuiltin(key, name) {
    confirmAction("Delete “" + name + "”", "The built-in metric is hidden from the library and from every dashboard. It is listed under Deleted built-ins below the library, where Restore brings it back.",
      "Delete metric", true, async function () { await api("/admin/metrics/" + encodeURIComponent(key) + "/suppress", { method: "POST" }); loadMetrics(); });
  }
  function restoreBuiltin(key, name) {
    confirmAction("Restore “" + (name || key) + "”", "The built-in metric returns to the library and to the dashboards that place it.",
      "Restore", false, async function () { await api("/admin/metrics/" + encodeURIComponent(key) + "/restore", { method: "POST" }); loadMetrics(); });
  }

  // --- metric editor ---
  function openMetricEditor(metric) {
    // A draft from the Analytics agent opens unsaved: it has no id (AU9).
    var editing = !!(metric && metric.id);
    var def = (metric && metric.definition) || {};
    var agg = def.aggregation || {};
    var fieldsCache = {};
    var form = h("div", { class: "an__form" });

    var nameInput = h("input", { type: "text", value: (metric && metric.name) || "", placeholder: "e.g. Active partners" });
    var entitySel = h("select", {});
    var entityRow = labeled("Record type", entitySel);
    var filtersBox;
    var kindSel = h("select", {});
    KIND_OPTS.concat(state.upgrade ? UPGRADE_KIND_OPTS : []).forEach(function (k) {
      // With the upgrade a trend has an interval, so it is no longer only monthly.
      var label = state.upgrade && k[0] === "bucket" ? "Over time" : k[1];
      kindSel.appendChild(opt(k[0], label, agg.kind === k[0]));
    });
    // --- the richer builder's controls (AU8) ---
    var field2Sel = h("select", {});
    var field2Row = labeled("Then by (optional)", field2Sel);
    var intervalSel = h("select", {});
    INTERVAL_OPTS.forEach(function (o) {
      // A trend saved before the upgrade keeps the month (AU8).
      var cur = agg.kind === "bucket" ? (agg.interval || "month") : "auto";
      intervalSel.appendChild(opt(o[0], o[1], o[0] === cur));
    });
    var cumBox = h("input", { type: "checkbox" });
    if (agg.cumulative) cumBox.checked = true;
    var bucketWrap = h("div", { class: "an__form" }, labeled("Interval", intervalSel),
      h("label", { class: "an__chk" }, cumBox, h("span", {}, "Running total")));
    function partOptions(sel, cur, label) {
      sel.innerHTML = "";
      if (label) sel.appendChild(opt("", label, !cur));
      state.allMetrics.forEach(function (m) {
        var k = (state.metricKinds || {})[m.key];
        if (k === "ratio" || k === "funnel" || state.metricShapes[m.key] === "rows" || state.metricShapes[m.key] === "matrix") return;
        if (metric && m.key === metric.key) return;
        sel.appendChild(opt(m.key, m.name, m.key === cur));
      });
    }
    var numSel = h("select", {}), denSel = h("select", {});
    var asSel = h("select", {}, opt("percent", "A percentage", agg.as !== "number"), opt("number", "A number", agg.as === "number"));
    var shareBtn = h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn",
      onClick: function () { openShareShortcut(); } }, "Share of these records…");
    var ratioWrap = h("div", { class: "an__form" }, labeled("Divide", numSel), labeled("By", denSel),
      labeled("The result is", asSel),
      h("p", { class: "an__hint" }, "Both metrics are computed over the same date range and filters. A zero divisor shows “—”. To compare a share of records with all of them in one step, use Share of these records."),
      shareBtn);
    var stepsHost = h("div", { class: "an__steps" });
    function stepRow(cur) {
      var sel = h("select", { class: "an__step" }); partOptions(sel, cur);
      var row = h("div", { class: "an__filter" }, sel,
        h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn", onClick: function () { if (row.previousElementSibling) stepsHost.insertBefore(row, row.previousElementSibling); } }, "↑ Up"),
        h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn", onClick: function () { row.remove(); } }, "Remove"));
      return row;
    }
    var funnelWrap = h("div", { class: "an__form" }, h("div", { class: "an__form-label" }, "Steps, first to last"), stepsHost,
      h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn an__addbtn", onClick: function () { stepsHost.appendChild(stepRow()); } }, "+ Add step"),
      h("p", { class: "an__hint" }, "Each step is a saved metric. The funnel shows each step's figure and the share that continues from the step before."));
    function refreshUpgrade() {
      var k = kindSel.value;
      var composite = k === "ratio" || k === "funnel";
      show(field2Row, state.upgrade && k === "group_by");
      show(bucketWrap, state.upgrade && k === "bucket");
      show(ratioWrap, k === "ratio");
      show(funnelWrap, k === "funnel");
      show(entityRow, !composite); show(filtersBox, !composite);
      if (k === "ratio" && !numSel.options.length) { partOptions(numSel, agg.numerator, "Choose a metric"); partOptions(denSel, agg.denominator, "Choose a metric"); }
      if (k === "funnel" && !stepsHost.children.length) {
        (agg.steps && agg.steps.length ? agg.steps : ["", ""]).forEach(function (s) { stepsHost.appendChild(stepRow(s)); });
      }
      var f2cur = field2Sel.value || agg.field2 || "";
      field2Sel.innerHTML = ""; field2Sel.appendChild(opt("", "Nothing: one field", !f2cur));
      (fieldsCache[entitySel.value] || []).forEach(function (f) { field2Sel.appendChild(opt(f.name, f.label + " (" + f.type + ")", f.name === f2cur)); });
    }
    // "Share of these records" (AU8): both counts and the percentage, saved at once.
    function openShareShortcut() {
      var nameIn = h("input", { type: "text", value: nameInput.value, placeholder: "e.g. Share of engagements that are active" });
      var entSel = h("select", {});
      Array.prototype.forEach.call(entitySel.options, function (o) { entSel.appendChild(opt(o.value, o.text, o.value === entitySel.value)); });
      var wholeHost = h("div", { class: "an__filters" }), partHost = h("div", { class: "an__filters" });
      function frow(host) { return function () { host.appendChild(filterRowFor(entSel.value)); }; }
      var form2 = h("div", { class: "an__form" }, labeled("Name", nameIn), labeled("Record type", entSel),
        h("div", { class: "an__form-label" }, "All records are those where (leave empty for every record)"), wholeHost,
        h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn an__addbtn", onClick: frow(wholeHost) }, "+ Add filter"),
        h("div", { class: "an__form-label" }, "The share is the records where"), partHost,
        h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn an__addbtn", onClick: frow(partHost) }, "+ Add filter"),
        h("p", { class: "an__hint" }, "Saves three metrics: a count of all the records, a count of the share, and the share as a percentage, named as above."));
      entSel.onchange = function () { wholeHost.innerHTML = ""; partHost.innerHTML = ""; ensureFields(entSel.value); };
      partHost.appendChild(filterRowFor(entSel.value));
      async function saveShare() {
        if (!nameIn.value.trim()) { notice("Give the share a name."); return; }
        try {
          await api("/admin/metrics/share", jsonBody({ name: nameIn.value.trim(), entity: entSel.value,
            filters: collectFilterRows(wholeHost), part_filters: collectFilterRows(partHost), cache_mode: cacheSel.value }));
          closeModal(); loadMetrics(); notice("The share and its two counts are saved in the library.");
        } catch (e) { notice(e.message); }
      }
      openModal("Share of these records", form2, [h("button", { class: "cbm-button", onClick: saveShare }, "Save the share")]);
    }
    var fieldWrap = h("div", { class: "an__field-row" });
    var fieldSel = h("select", {});
    var filtersHost = h("div", { class: "an__filters" });
    var vizSel = h("select", {});
    var cacheSel = h("select", {}, opt("cached", "Cached (refreshed hourly)", (metric && metric.cache_mode) !== "live"), opt("live", "Live (every view)", (metric && metric.cache_mode) === "live"));
    var linksCache = {};
    var pathsCache = {};
    // A "Rank by" choice is one link, or a link and one more (RK3): its value
    // is "link>link|via record type".
    function pathValue(by, via) { return (Array.isArray(by) ? by : [by]).join(">") + "|" + (via || ""); }
    var appliesHost = h("div", { class: "an__applies" });
    var ctxInput = h("input", { type: "text", list: "anCtxList", value: (metric && metric.context_param) || "", placeholder: "e.g. mentorProfileId" });
    var ctxList = h("datalist", { id: "anCtxList" });
    var ctxWrap = h("div", { class: "an__field-row" }, h("label", { class: "an__field-label" }, "Record link field"),
      h("span", { class: "an__hint" }, "The field that equals the record's id (for record-scoped metrics)."), ctxInput, ctxList);
    var previewHost = h("div", { class: "an__preview" });
    // Ranking (prds/ranking-metrics-plan.md): who is ranked, by what, over
    // which date, and how many places.
    var rankBySel = h("select", {});
    var rankMeasureSel = h("select", {}, opt("count", "Number of records", !agg.field), opt("sum", "Total of a numeric field", !!agg.field));
    var rankFieldSel = h("select", {});
    var rankFieldRow = labeled("Numeric field to total", rankFieldSel);
    var rankDateSel = h("select", {});
    var rankCoBox = h("input", { type: "checkbox" });
    if (agg.kind === "rank" && agg.credit_comentors) rankCoBox.checked = true;
    var rankCoRow = h("div", { class: "an__field-row" },
      h("label", { class: "an__chk" }, rankCoBox, h("span", {}, "Credit co-mentors too")),
      h("span", { class: "an__hint" }, "Each engagement counts in full for its lead mentor and in full for each co-mentor, so the totals can add up to more than the records counted."));
    var rankTopInput = h("input", { type: "number", min: "1", step: "1", placeholder: "Everyone",
      value: agg.kind === "rank" ? (agg.topN ? String(agg.topN) : "") : String(RANK_TOP_DEFAULT) });
    var rankWrap = h("div", { class: "an__form an__rank" },
      labeled("Rank by", rankBySel),
      rankCoRow,
      labeled("Ranked on", rankMeasureSel),
      rankFieldRow,
      labeled("Date that sets the period", rankDateSel),
      h("span", { class: "an__hint" }, "With a date, the ranking covers the date range chosen at the top of the dashboard. Without one, it covers all time."),
      labeled("Show the top", rankTopInput),
      h("span", { class: "an__hint" }, "Places to show. People tied at the last place are all shown. Leave it empty to show everyone."));

    function refreshRank() {
      var isRank = kindSel.value === "rank";
      show(rankWrap, isRank);
      if (!isRank) return;
      var ent = entitySel.value;
      var flds = fieldsCache[ent] || [];
      var curBy = rankBySel.value || (agg.by ? pathValue(agg.by, agg.via_entity) : "");
      rankBySel.innerHTML = "";
      (pathsCache[ent] || []).forEach(function (p) {
        var v = pathValue(p.by, p.via_entity);
        rankBySel.appendChild(opt(v, p.label, v === curBy));
      });
      if (!rankBySel.options.length) rankBySel.appendChild(opt("", "This record type has no one to rank by", true));
      var curField = rankFieldSel.value || agg.field;
      rankFieldSel.innerHTML = "";
      flds.filter(function (f) { return f.numeric; }).forEach(function (f) { rankFieldSel.appendChild(opt(f.name, f.label, f.name === curField)); });
      show(rankFieldRow, rankMeasureSel.value === "sum");
      show(rankCoRow, ranksEngagementMentor());
      var curDate = rankDateSel.dataset.touched ? rankDateSel.value : (agg.kind === "rank" ? (agg.time_field || "") : "");
      rankDateSel.innerHTML = "";
      rankDateSel.appendChild(opt("", "No date: all time", !curDate));
      flds.filter(function (f) { return f.date; }).forEach(function (f) { rankDateSel.appendChild(opt(f.name, f.label, f.name === curDate)); });
    }
    // Co-mentor credit applies only when the ranking credits an engagement's
    // mentor (RK4), the same rule as the server's ranks_engagement_mentor.
    function ranksEngagementMentor() {
      var v = rankBySel.value || "";
      if (entitySel.value === "CEngagement" && v === "mentorProfile|") return true;
      return /^[^>|]+>mentorProfile\|CEngagement$/.test(v);
    }
    rankMeasureSel.onchange = refreshRank;
    rankBySel.onchange = function () { show(rankCoRow, ranksEngagementMentor()); };
    rankDateSel.onchange = function () { rankDateSel.dataset.touched = "1"; };

    function chosenApplies() {
      var out = [];
      appliesHost.querySelectorAll("input[type=checkbox]:checked").forEach(function (cb) { out.push(cb.value); });
      return out.length ? out : ["system"];
    }
    function syncCtx() { show(ctxWrap, chosenApplies().some(function (a) { return a !== "system"; })); }

    function fieldOptions(kind) {
      var flds = fieldsCache[entitySel.value] || [];
      if (kind === "sum" || kind === "avg") return flds.filter(function (f) { return f.numeric; });
      if (kind === "bucket") return flds.filter(function (f) { return f.date; });
      return flds; // group_by: any
    }
    function refreshFieldSel() {
      var kind = kindSel.value;
      var needs = ["sum", "avg", "group_by", "bucket"].indexOf(kind) >= 0;
      show(fieldWrap, needs);
      fieldSel.innerHTML = "";
      if (!needs) return;
      var chosen = agg.field || def.time_field;
      fieldOptions(kind).forEach(function (f) { fieldSel.appendChild(opt(f.name, f.label + " (" + f.type + ")", f.name === chosen)); });
      fieldWrap.querySelector(".an__field-label").textContent = kind === "bucket" ? "Date field" : (kind === "group_by" ? "Group by field" : "Numeric field");
    }
    function refreshViz() {
      var shape = SHAPE_BY_KIND[kindSel.value];
      if (kindSel.value === "group_by" && field2Sel.value) shape = "matrix";
      vizSel.innerHTML = "";
      (VIZ_BY_KIND[kindSel.value] || VIZ_BY_SHAPE[shape] || []).forEach(function (v) { vizSel.appendChild(opt(v[0], v[1], (metric && metric.default_viz) === v[0])); });
    }
    async function loadFields() {
      var ent = entitySel.value;
      if (!fieldsCache[ent]) {
        try {
          var resp = await api("/admin/fields?entity=" + encodeURIComponent(ent));
          fieldsCache[ent] = resp.fields || []; linksCache[ent] = resp.links || []; pathsCache[ent] = resp.rankPaths || [];
        } catch (e) { fieldsCache[ent] = []; linksCache[ent] = []; pathsCache[ent] = []; notice(e.message); }
      }
      refreshFieldSel();
      refreshRank();
      refreshUpgrade();
      // context-param datalist (belongsTo link ids)
      ctxList.innerHTML = "";
      (linksCache[ent] || []).forEach(function (ln) { ctxList.appendChild(opt(ln.param, ln.label + " → " + ln.foreign)); });
      // rebuild filter field selects
      filtersHost.querySelectorAll("select.an__f-field").forEach(function (sel) {
        var cur = sel.value; sel.innerHTML = "";
        (fieldsCache[ent] || []).forEach(function (f) { sel.appendChild(opt(f.name, f.label, f.name === cur)); });
      });
    }

    async function ensureFields(ent) {
      if (fieldsCache[ent]) return;
      try { var resp = await api("/admin/fields?entity=" + encodeURIComponent(ent)); fieldsCache[ent] = resp.fields || []; }
      catch (e) { fieldsCache[ent] = []; notice(e.message); }
    }
    function filterRowFor(ent) { return filterRow(null, ent); }
    function collectFilterRows(host) { return readFilterRows(host); }
    function filterRow(clause, ent) {
      clause = clause || {};
      var fsel = h("select", { class: "an__f-field" });
      (fieldsCache[ent || entitySel.value] || []).forEach(function (f) { fsel.appendChild(opt(f.name, f.label, f.name === clause.attribute)); });
      var osel = h("select", { class: "an__f-op" });
      OPERATORS.forEach(function (o) { osel.appendChild(opt(o[0], o[1], o[0] === clause.type)); });
      var val = h("input", { type: "text", class: "an__f-val", value: Array.isArray(clause.value) ? clause.value.join(", ") : (clause.value != null ? clause.value : "") });
      var usel = h("select", { class: "an__f-unit" });
      DATE_UNITS.forEach(function (u) { usel.appendChild(opt(u[0], u[1], u[0] === clause.unit)); });
      var valWrap = h("span", { class: "an__f-valwrap" }, val, usel);
      function syncVal() {
        var op = osel.value;
        var rel = !!REL_OPS[op];
        var noVal = op === "isNull" || op === "isNotNull";
        valWrap.style.visibility = noVal ? "hidden" : "visible";
        usel.style.display = rel ? "" : "none";
        val.type = rel ? "number" : "text";
        if (rel && !val.value) val.value = "30";
      }
      osel.onchange = syncVal; syncVal();
      var row = h("div", { class: "an__filter" }, fsel, osel, valWrap, h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn", "aria-label": "Remove this filter", onClick: function () { row.remove(); } }, "Remove"));
      return row;
    }

    function readFilterRows(host) {
      var filters = [];
      host.querySelectorAll(".an__filter").forEach(function (row) {
        if (!row.querySelector(".an__f-field")) return;
        var attr = row.querySelector(".an__f-field").value;
        var type = row.querySelector(".an__f-op").value;
        var raw = row.querySelector(".an__f-val").value;
        var clause = { type: type, attribute: attr };
        if (type === "in") clause.value = raw.split(",").map(function (s) { return s.trim(); }).filter(Boolean);
        else if (REL_OPS[type]) {
          clause.value = parseInt(raw, 10) || 0;
          clause.unit = row.querySelector(".an__f-unit").value;
        }
        else if (type !== "isNull" && type !== "isNotNull") clause.value = raw;
        filters.push(clause);
      });
      return filters;
    }
    function collectDefinition() {
      var kind = kindSel.value;
      var filters = (kind === "ratio" || kind === "funnel") ? [] : readFilterRows(filtersHost);
      var aggregation = { kind: kind };
      if (kind === "ratio") { aggregation.numerator = numSel.value; aggregation.denominator = denSel.value; aggregation.as = asSel.value; }
      if (kind === "funnel") {
        aggregation.steps = [];
        stepsHost.querySelectorAll(".an__step").forEach(function (s) { if (s.value) aggregation.steps.push(s.value); });
      }
      if (state.upgrade && kind === "group_by" && field2Sel.value) aggregation.field2 = field2Sel.value;
      if (state.upgrade && kind === "bucket") {
        aggregation.interval = intervalSel.value;
        if (cumBox.checked) aggregation.cumulative = true;
      }
      if (["sum", "avg", "group_by"].indexOf(kind) >= 0) aggregation.field = fieldSel.value;
      var definition = { filters: filters, aggregation: aggregation };
      if (kind === "bucket") definition.time_field = fieldSel.value || "createdAt";
      if (kind === "rank") {
        var top = parseInt(rankTopInput.value, 10);
        var parts = rankBySel.value.split("|");
        aggregation.by = parts[0].split(">");
        if (parts[1]) aggregation.via_entity = parts[1];
        if (ranksEngagementMentor() && rankCoBox.checked) aggregation.credit_comentors = true;
        if (rankMeasureSel.value === "sum" && rankFieldSel.value) aggregation.field = rankFieldSel.value;
        aggregation.topN = top > 0 ? top : 0;
        if (rankDateSel.value) {
          var df = (fieldsCache[entitySel.value] || []).filter(function (f) { return f.name === rankDateSel.value; })[0];
          aggregation.time_field = rankDateSel.value;
          aggregation.time_field_type = df && df.type === "date" ? "date" : "datetime";
        }
      }
      return definition;
    }
    function payload() {
      return { name: nameInput.value.trim(), entity: entitySel.value, definition: collectDefinition(),
        default_viz: vizSel.value, cache_mode: cacheSel.value,
        applies_to: chosenApplies(), context_param: ctxInput.value.trim() || null };
    }

    async function preview() {
      if (rankProblem()) { previewHost.innerHTML = ""; previewHost.appendChild(h("p", { class: "anc-err" }, rankProblem())); return; }
      previewHost.innerHTML = "Computing…";
      try {
        var out = await api("/admin/preview", jsonBody({ entity: entitySel.value, definition: collectDefinition() }));
        previewHost.innerHTML = "";
        CBMCharts.renderPanel(previewHost, { viz: vizSel.value, result: out.result }, { crmUrl: state.crmUrl });
      } catch (e) { previewHost.innerHTML = ""; previewHost.appendChild(h("p", { class: "anc-err" }, e.message)); }
    }
    function rankProblem() {
      if (kindSel.value === "ratio" && (!numSel.value || !denSel.value)) return "Choose the metric to divide and the metric to divide by.";
      if (kindSel.value === "funnel" && collectDefinition().aggregation.steps.length < 2) return "A funnel needs at least two steps.";
      if (kindSel.value !== "rank") return "";
      if (!rankBySel.value) return "Choose who the ranking ranks by. This record type has no one to rank by; pick another record type.";
      if (rankMeasureSel.value === "sum" && !rankFieldSel.value) return "Choose the numeric field to total, or rank on the number of records.";
      return "";
    }
    async function save() {
      var p = payload();
      if (!p.name) { notice("Give the metric a name."); return; }
      if (rankProblem()) { notice(rankProblem()); return; }
      try {
        await api(editing ? "/admin/metrics/" + metric.id : "/admin/metrics", editing ? { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(p) } : jsonBody(p));
        closeModal(); loadMetrics();
      } catch (e) { notice(e.message); }
    }

    // assemble
    form.appendChild(labeled("Name", nameInput));
    form.appendChild(entityRow);
    form.appendChild(labeled("Measure", kindSel));
    fieldWrap.appendChild(h("label", { class: "an__field-label" }, "Field"));
    fieldWrap.appendChild(fieldSel);
    form.appendChild(fieldWrap);
    form.appendChild(rankWrap);
    form.appendChild(field2Row);
    form.appendChild(bucketWrap);
    form.appendChild(ratioWrap);
    form.appendChild(funnelWrap);
    filtersBox = h("div", {}, h("div", { class: "an__form-label" }, "Filters"), filtersHost,
      h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn an__addbtn", onClick: function () { filtersHost.appendChild(filterRow()); } }, "+ Add filter"));
    form.appendChild(filtersBox);
    form.appendChild(labeled("Show as", vizSel));
    form.appendChild(labeled("Data freshness", cacheSel));
    form.appendChild(h("div", { class: "an__form-label" }, "Applies to"));
    form.appendChild(appliesHost);
    form.appendChild(ctxWrap);
    form.appendChild(h("div", { class: "an__form-label" }, "Preview"));
    form.appendChild(previewHost);

    kindSel.onchange = function () { refreshFieldSel(); refreshRank(); refreshUpgrade(); refreshViz(); };
    field2Sel.onchange = refreshViz;
    entitySel.onchange = loadFields;

    // load entities, build the applies-to checkboxes, then fields + filters
    api("/admin/entities").then(function (d) {
      (d.entities || []).forEach(function (e) { entitySel.appendChild(opt(e.entity, e.label, metric && metric.entity === e.entity)); });
      if (!metric) entitySel.value = (d.entities[0] || {}).entity;
      var applies = [{ v: "system", l: "System (org-wide)" }].concat((d.entities || []).map(function (e) { return { v: e.entity, l: e.label }; }));
      var cur = (metric && metric.applies_to) || ["system"];
      applies.forEach(function (o) {
        var cb = h("input", { type: "checkbox", value: o.v });
        if (cur.indexOf(o.v) >= 0) cb.checked = true;
        cb.onchange = syncCtx;
        appliesHost.appendChild(h("label", { class: "an__chk" }, cb, h("span", {}, o.l)));
      });
      syncCtx();
      return loadFields();
    }).then(function () {
      (def.filters || []).forEach(function (cl) { filtersHost.appendChild(filterRow(cl)); });
      refreshFieldSel(); refreshRank(); refreshUpgrade(); refreshViz();
    });

    openModal(editing ? "Edit metric" : (metric ? "New metric from the Analytics agent" : "New metric"), form, [
      h("button", { class: "cbm-button cbm-button--secondary", onClick: preview }, "Preview"),
      h("button", { class: "cbm-button", onClick: save }, "Save metric"),
    ]);
  }

  // --- pages list ---
  async function loadPagesAdmin() {
    var host = $("pageList"); host.innerHTML = "Loading…";
    // ensure the metric map is populated (for the page editor's viz options)
    if (!state.allMetrics.length) { try { await primeMetrics(); } catch (e) { /* ignore */ } }
    var data;
    try { data = await busyOver(host, api("/admin/pages")); } catch (e) { host.innerHTML = ""; host.appendChild(h("p", { class: "an__empty" }, e.message)); return; }
    host.innerHTML = "";
    var scopeLabel = {};
    (state.recordTypes || []).forEach(function (rt) { scopeLabel[rt.entity] = "Record tab: " + rt.label; });
    scopeLabel[HOME_SCOPE] = HOME_SCOPE_LABEL;
    function whereText(scope) { return !scope || scope === "system" ? "System dashboard" : (scopeLabel[scope] || "Record tab: " + scope); }
    // The system page chosen for the home page says so, and who sees it.
    function whereOf(p) { return p.portal_dashboard && (!p.scope || p.scope === "system") ? "Home page: Chapter Analytics, shown to every member" : whereText(p.scope); }
    var table = h("table", { class: "an__mtable" }, h("thead", {}, h("tr", {}, h("th", { "data-col": "title" }, "Title"),
      h("th", { "data-col": "key" }, "Key"), h("th", { "data-col": "where" }, "Where it appears"),
      h("th", { "data-col": "panels" }, "Panels"), h("th", { "data-col": "actions" }, ""))));
    var tb = h("tbody");
    var rows = [];
    function pageRow(p, source, titleCell, panels, actions) {
      var tr = h("tr", {},
        h("td", {}, titleCell), h("td", { class: "an__mono" }, p.key), h("td", {}, whereOf(p)),
        h("td", {}, panels), h("td", { class: "an__row-actions" }, actions));
      tr._pf = { text: [p.title, p.key, whereOf(p)].join(" ").toLowerCase(), scope: p.scope || "system", source: source };
      rows.push(tr);
      return tr;
    }
    var customKeys = {};
    (data.pages || []).forEach(function (p) { customKeys[p.key] = 1; });
    (data.pages || []).forEach(function (p) {
      var title = p.overridesBuiltin ? h("span", {}, p.title, h("span", { class: "an__tag" }, "customized")) : p.title;
      var actions = rowActions("Edit", function () { openPageEditor(p); }, p.overridesBuiltin
        ? [{ label: "Reset to default", run: function () { resetPage(p); } }]
        : [{ label: "Delete", danger: true, run: function () { deletePage(p); } }]);
      tb.appendChild(pageRow(p, p.overridesBuiltin ? "changed" : "yours", title, String((p.panels || []).length), actions));
    });
    (data.builtins || []).forEach(function (p) {
      if (customKeys[p.key]) return;  // represented by its customized DB row above
      // A built-in page has nothing else to do: Edit makes the editable copy.
      var actions = rowActions("Edit", function () { customizePage(p); }, []);
      tb.appendChild(pageRow(p, "builtin", h("span", {}, p.title, h("span", { class: "an__tag" }, "built-in")),
        p.panelCount != null ? String(p.panelCount) : "—", actions));
    });
    table.appendChild(tb); host.appendChild(table);
    state.pageRows = rows; state.pageTable = table;
    state.pageGrid = fitGrid(table, "analytics.pages", uiRestorer(UI_LISTS.pages));
    fillPageFilter(rows, whereText);
    applyPageFilter();
    host.appendChild(h("p", { class: "an__hint" }, "Tip: Edit a built-in page (e.g. Chapter Analytics) to add, remove, or reorder its panels — including your own metrics."));
  }

  // --- the Pages tab's search and filters (as the Metric library's) ---------
  var PF_SELECTS = ["pfScope", "pfSource"];
  function fillPageFilter(rows, whereText) {
    var scopes = {};
    rows.forEach(function (tr) { scopes[tr._pf.scope] = 1; });
    var cur = state.pageFilter || {};
    function fill(id, anyLabel, pairs) {
      var sel = $(id); sel.innerHTML = "";
      sel.appendChild(opt("", anyLabel, !cur[id]));
      var found = false;
      pairs.forEach(function (p) { if (p[0] === cur[id]) found = true; sel.appendChild(opt(p[0], p[1], p[0] === cur[id])); });
      if (cur[id] && !found) sel.appendChild(opt(cur[id], cur[id], true));
    }
    fill("pfScope", "Anywhere", Object.keys(scopes).map(function (k) { return [k, whereText(k)]; })
      .sort(function (a, b) { return a[0] === "system" ? -1 : b[0] === "system" ? 1 : a[1].localeCompare(b[1]); }));
    fill("pfSource", "All sources", [["yours", SOURCE_LABELS.yours], ["builtin", SOURCE_LABELS.builtin], ["changed", SOURCE_LABELS.changed]]);
    $("pfSearch").value = cur.search || "";
  }
  function applyPageFilter() {
    var rows = state.pageRows || [], table = state.pageTable;
    if (!table) return;
    var f = { search: ($("pfSearch").value || "").trim().toLowerCase() }, ui = uiOn();
    if (ui) uiSetupList(UI_LISTS.pages);
    PF_SELECTS.forEach(function (id) { f[id] = $(id).value; });
    state.pageFilter = f;
    var words = f.search ? f.search.split(/\s+/) : [];
    var shown = rows.filter(function (tr) {
      var d = tr._pf;
      if (ui ? !CBMGrid.matches(uiRowText(tr), f.search) : words.some(function (w) { return d.text.indexOf(w) < 0; })) return false;
      if (f.pfScope && d.scope !== f.pfScope) return false;
      if (f.pfSource && d.source !== f.pfSource) return false;
      return true;
    });
    var tb = table.tBodies[0];
    while (tb.firstChild) tb.removeChild(tb.firstChild);
    shown.forEach(function (tr) { tb.appendChild(tr); });
    if (state.pageGrid) state.pageGrid.refresh();
    if (ui) { uiAfterFilter(UI_LISTS.pages, shown, rows, f.search); return; }
    PF_SELECTS.forEach(function (id) { $(id).classList.toggle("is-set", !!f[id]); });
    var filtered = !!f.search || PF_SELECTS.some(function (id) { return !!f[id]; });
    var empty = $("pageEmpty");
    if (!shown.length && rows.length) {
      if (!empty) { empty = h("p", { class: "an__empty", id: "pageEmpty" }, "No page matches. Change the search or the filters, or click Clear."); table.parentNode.insertBefore(empty, table.nextSibling); }
    } else if (empty) empty.remove();
    $("pfCount").textContent = filtered ? shown.length + " of " + rows.length + " pages"
      : rows.length + " page" + (rows.length === 1 ? "" : "s");
  }
  function clearPageFilter() {
    $("pfSearch").value = "";
    PF_SELECTS.forEach(function (id) { $(id).value = ""; });
    applyPageFilter();
    $("pfSearch").focus();
  }
  // --- UI-31 (UI_GRIDS) on the two library lists ------------------------------
  // Filters first, then the search with its Clear (UI-5); a forgiving search
  // over every column shown, highlighted; each set filter marked where it is,
  // with one Clear filters button; a named count ("3 of 40 metrics,
  // filtered"); the member's filters remembered on any computer, the search
  // empty on arrival; UI-29's nothing-found line. Off, both lists behave as
  // before.
  function uiOn() { return document.body.classList.contains("cbm-ui-grids") && window.CBMGrid && CBMGrid.filterChips; }
  var UI_LISTS = {
    metrics: { bar: "metricFilter", search: "mfSearch", oldClear: "mfClear", count: "mfCount", empty: "metricEmpty",
      selects: MF_SELECTS, noun: "metric|metrics", grid: function () { return state.metricGrid; },
      table: function () { return state.metricTable; }, apply: function () { applyMetricFilter(); } },
    pages: { bar: "pageFilter", search: "pfSearch", oldClear: "pfClear", count: "pfCount", empty: "pageEmpty",
      selects: PF_SELECTS, noun: "page|pages", grid: function () { return state.pageGrid; },
      table: function () { return state.pageTable; }, apply: function () { applyPageFilter(); } },
  };
  // A row's text for the search: every column shown but its buttons.
  function uiRowText(tr) {
    return Array.prototype.filter.call(tr.cells, function (td) { return !td.classList.contains("an__row-actions"); })
      .map(function (td) { return td.textContent; }).join(" ");
  }
  function uiFilterLabel(id) {
    var sel = $(id), lab = sel.closest("label"), span = lab && lab.querySelector("span");
    return (span ? span.textContent : id) + ": " + (sel.selectedIndex >= 0 ? sel.options[sel.selectedIndex].text : sel.value);
  }
  function uiActive(cfg) {
    return cfg.selects.filter(function (id) { return !!$(id).value; })
      .map(function (id) { return { key: id, label: uiFilterLabel(id), el: $(id) }; });
  }
  function uiSave(cfg) {
    var g = cfg.grid(); if (!g || !g.saveFilters) return;
    var f = {}; cfg.selects.forEach(function (id) { f[id] = $(id).value; });
    g.saveFilters(f);
  }
  function uiClearFilters(cfg) {
    cfg.selects.forEach(function (id) { $(id).value = ""; });
    uiSave(cfg); cfg.apply();
  }
  function uiClearSearch(cfg) { $(cfg.search).value = ""; cfg.apply(); $(cfg.search).focus(); }
  // The member's remembered filters, once a visit (the list reloads after
  // every save and delete; by then the member's own choices are in force).
  function uiRestorer(cfg) {
    if (!uiOn()) return undefined;
    return function (f) {
      if (cfg.restored || !f || typeof f !== "object") return;
      cfg.restored = true;
      cfg.selects.forEach(function (id) {
        if (typeof f[id] !== "string") return;
        var sel = $(id);
        if (f[id] && !Array.prototype.some.call(sel.options, function (o) { return o.value === f[id]; })) sel.appendChild(opt(f[id], f[id], false));
        sel.value = f[id];
      });
      cfg.apply();
    };
  }
  function uiSetupList(cfg) {
    if (cfg.ready) return;
    cfg.ready = true;
    var bar = $(cfg.bar), search = $(cfg.search), old = $(cfg.oldClear);
    search.placeholder = "Search every column";
    search.value = "";
    var clear = h("button", { type: "button", class: "cbm-button cbm-button--secondary", id: cfg.search + "Clear",
      onClick: function () { uiClearSearch(cfg); } }, "Clear");
    cfg.host = h("span", { id: cfg.bar + "Clear" });
    // Filters first, then the search and its Clear, then Clear filters.
    bar.insertBefore(search, old);
    bar.insertBefore(clear, old);
    bar.insertBefore(cfg.host, old);
    old.remove();   // its two jobs are now the search's Clear and Clear filters
    cfg.selects.forEach(function (id) { $(id).addEventListener("change", function () { uiSave(cfg); }); });
  }
  function uiUnmark(tr) {
    Array.prototype.forEach.call(tr.querySelectorAll("mark.cbm-grid__hit"), function (m) { m.replaceWith(document.createTextNode(m.textContent)); });
    tr.normalize();
  }
  function uiAfterFilter(cfg, shown, rows, q) {
    var words = CBMGrid.queryWords(q || "");
    rows.forEach(uiUnmark);
    if (words.length) shown.forEach(function (tr) { CBMGrid.highlightRow(tr, words); });
    var act = uiActive(cfg);
    CBMGrid.filterChips(cfg.host, act, function () {}, function () { uiClearFilters(cfg); });
    $(cfg.count).textContent = CBMGrid.countText(shown.length, rows.length, cfg.noun);
    var empty = $(cfg.empty), table = cfg.table();
    if (empty) empty.remove();
    if (!shown.length && rows.length) {
      // UI-29: what was searched, with the ways out.
      var text = (q || "").trim();
      empty = h("p", { class: "an__empty", id: cfg.empty },
        "No " + cfg.noun.split("|")[1] + " match" + (text ? " “" + text + "”" : "") +
        (act.length ? " with " + act.map(function (a) { return a.label; }).join(" and ") : "") + ". ");
      if (text) empty.appendChild(h("button", { type: "button", class: "cbm-button cbm-button--secondary", onClick: function () { uiClearSearch(cfg); } }, "Clear search"));
      if (act.length) empty.appendChild(h("button", { type: "button", class: "cbm-button cbm-button--secondary", onClick: function () { uiClearFilters(cfg); } }, "Clear filters"));
      table.parentNode.insertBefore(empty, table.nextSibling);
    }
  }
  // The search narrows after a pause of a fraction of a second (UI-31).
  function onSearchInput(fn) {
    var t = null;
    return function () { clearTimeout(t); if (!uiOn()) { fn(); return; } t = setTimeout(fn, 200); };
  }
  function resetPage(p) {
    confirmAction("Reset “" + p.title + "” to its default", "Your changes to this built-in page are discarded and the shipped version comes back.",
      "Reset to default", false, async function () { await api("/admin/pages/" + p.id, { method: "DELETE" }); loadPagesAdmin(); });
  }
  async function customizePage(p) {
    try {
      var r = await api("/admin/pages/customize/" + encodeURIComponent(p.key), { method: "POST" });
      openPageEditor(r.page);
    } catch (e) { notice(e.message); }
  }
  async function primeMetrics() {
    var data = await api("/admin/metrics");
    state.metricShapes = {}; state.allMetrics = [];
    state.metricKinds = state.metricKinds || {};
    (data.builtins || []).concat(data.metrics || []).forEach(function (m) {
      state.metricShapes[m.key] = m.result_shape;
      state.metricKinds[m.key] = ((m.definition || {}).aggregation || {}).kind;
      state.allMetrics.push({ key: m.key, name: m.name, applies_to: m.applies_to || ["system"] });
    });
    state.recordTypes = data.recordTypes || [];
  }
  function deletePage(p) {
    confirmAction("Delete “" + p.title + "”", "The page and its panels are deleted. The metrics on it stay in the library. This cannot be undone.",
      "Delete page", true, async function () { await api("/admin/pages/" + p.id, { method: "DELETE" }); loadPagesAdmin(); });
  }

  // --- page editor ---
  function openPageEditor(page) {
    var editing = !!page;
    var form = h("div", { class: "an__form" });
    var titleInput = h("input", { type: "text", value: (page && page.title) || "", placeholder: "e.g. Fundraising" });
    var subInput = h("input", { type: "text", value: (page && page.subtitle) || "", placeholder: "Optional subtitle" });
    var scopeSel = h("select", {});
    var curScope = (page && page.scope) || "system";
    scopeSel.appendChild(opt("system", "System (org-wide dashboard)", curScope === "system"));
    (state.recordTypes || []).forEach(function (rt) { scopeSel.appendChild(opt(rt.entity, "Record tab: " + rt.label, curScope === rt.entity)); });
    scopeSel.appendChild(opt(HOME_SCOPE, HOME_SCOPE_LABEL + " (each member's own figures)", curScope === HOME_SCOPE));
    function metricsForScope() {
      var s = scopeSel.value;
      return state.allMetrics.filter(function (m) {
        var a = m.applies_to || ["system"];
        // My Analytics is drawn for a mentor profile, so it also takes the
        // metrics of a mentor's record tab.
        if (s === HOME_SCOPE) return a.indexOf(HOME_SCOPE) >= 0 || a.indexOf(MENTOR_TYPE) >= 0;
        return s === "system" ? a.indexOf("system") >= 0 : a.indexOf(s) >= 0;
      });
    }
    function rebuildPanelMetrics() {
      panelsHost.querySelectorAll(".an__p-metric").forEach(function (sel) {
        var cur = sel.value; sel.innerHTML = "";
        metricsForScope().forEach(function (m) { sel.appendChild(opt(m.key, m.name, m.key === cur)); });
        sel.dispatchEvent(new Event("change"));
      });
    }
    scopeSel.onchange = rebuildPanelMetrics;
    var rangeSel = h("select", {});
    var curRange = (page && page.default_range) || "last12mo";
    if (state.upgrade) {
      // A page's default is a period relative to the day it is viewed.
      if (UPGRADE_DEFAULTS[curRange] == null && LEGACY_TO_FISCAL[curRange]) curRange = LEGACY_TO_FISCAL[curRange];
      Object.keys(UPGRADE_DEFAULTS).forEach(function (k) { rangeSel.appendChild(opt(k, UPGRADE_DEFAULTS[k], curRange === k)); });
    } else {
      ["last7d", "last30d", "last90d", "quarter", "ytd", "last12mo", "all"].forEach(function (k) { rangeSel.appendChild(opt(k, RANGE_LABELS[k], curRange === k)); });
    }
    var pageOpts = (page && page.options) || {};
    var compareSel = h("select", {});
    [["none", "Nothing"], ["previous", "Previous period"], ["year", "Same period last year"]].forEach(function (c) {
      compareSel.appendChild(opt(c[0], c[1], (pageOpts.compare || "none") === c[0]));
    });
    var teamInput = h("input", { type: "text", value: (page && (page.team_gate || []).join(", ")) || "", placeholder: "Teams (comma) — blank = default view team" });
    var portalBox = h("input", { type: "checkbox" });
    if (page && page.portal_dashboard) portalBox.checked = true;
    // Ruling R4 (12-13-26): the page chosen here is Chapter Analytics on the
    // home page, and every member sees it. The line under the box says so.
    var portalWrap = h("div", {},
      h("label", { class: "an__chk" }, portalBox, h("span", {}, "Show this dashboard on the home page, as Chapter Analytics")),
      h("p", { class: "an__hint" }, "Every signed-in member sees this dashboard on their home page, including members who cannot open Analytics. Teams named in the box above limit the whole dashboard to those teams. A panel's Visible to box limits that panel. A list of records shows only to the Analytics team, unless its Visible to box names other teams."));
    var homeNote = h("p", { class: "an__hint" }, "Each member sees this dashboard on their own home page, as My Analytics, with their own figures. A member whose mentor profile has the type Member, or who has no mentor profile, does not see it.");
    function syncPortalOption() { show(portalWrap, scopeSel.value === "system"); show(homeNote, scopeSel.value === HOME_SCOPE); }
    scopeSel.addEventListener("change", syncPortalOption);
    var panelsHost = h("div", { class: "an__panels" });

    function panelRow(p) {
      p = p || {};
      var msel = h("select", { class: "an__p-metric" });
      metricsForScope().forEach(function (m) { msel.appendChild(opt(m.key, m.name, m.key === p.metric_key)); });
      var title = h("input", { type: "text", class: "an__p-title", value: p.title || "", placeholder: "Panel title" });
      var vsel = h("select", { class: "an__p-viz" });
      function fillViz() { var shape = state.metricShapes[msel.value] || "scalar"; var kind = (state.metricKinds || {})[msel.value]; vsel.innerHTML = ""; (VIZ_BY_KIND[kind] || VIZ_BY_SHAPE[shape] || [["stat", "Number"]]).forEach(function (v) { vsel.appendChild(opt(v[0], v[1], v[0] === p.viz)); }); }
      msel.onchange = fillViz; fillViz();
      var width = h("input", { type: "number", class: "an__p-width", min: "3", max: "12", value: p.width || 4, title: "Width (3–12)" });
      var vis = h("input", { type: "text", class: "an__p-vis", value: (p.visibility || []).join(", "), placeholder: "Visible to teams (comma) — blank = all" });
      // Row first, so the ↑/↓/Remove handlers can reference it. Controls live in
      // an always-visible header (they used to sit in a right column that the
      // wide field grid pushed off-screen).
      var row = h("div", { class: "an__panel-row" });
      var head = h("div", { class: "an__panel-head" },
        h("span", { class: "an__panel-h" }, "Panel"),
        h("span", { class: "an__panel-ops" },
          h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn", title: "Move up", onClick: function () { if (row.previousElementSibling) panelsHost.insertBefore(row, row.previousElementSibling); } }, "↑ Up"),
          h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn", title: "Move down", onClick: function () { if (row.nextElementSibling) panelsHost.insertBefore(row.nextElementSibling, row); } }, "↓ Down"),
          h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn", onClick: function () { row.remove(); } }, "Remove")));
      var grid = h("div", { class: "an__panel-grid" },
        labeled("Metric", msel), labeled("Title", title), labeled("Show as", vsel), labeled("Width", width), labeled("Visible to", vis));
      row.appendChild(head);
      row.appendChild(grid);
      return row;
    }
    function collect() {
      var panels = [];
      panelsHost.querySelectorAll(".an__panel-row").forEach(function (row) {
        panels.push({
          metric_key: row.querySelector(".an__p-metric").value,
          title: row.querySelector(".an__p-title").value,
          viz: row.querySelector(".an__p-viz").value,
          width: parseInt(row.querySelector(".an__p-width").value, 10) || 4,
          visibility: row.querySelector(".an__p-vis").value.split(",").map(function (s) { return s.trim(); }).filter(Boolean),
        });
      });
      return { title: titleInput.value.trim(), subtitle: subInput.value.trim(),
        scope: scopeSel.value, portal_dashboard: portalBox.checked,
        default_range: rangeSel.value, team_gate: teamInput.value.split(",").map(function (s) { return s.trim(); }).filter(Boolean),
        panels: panels, options: state.upgrade ? collectOptions() : null };
    }
    async function save() {
      var p = collect();
      if (!p.title) { notice("Give the page a title."); return; }
      if (!p.panels.length) { notice("Add at least one panel."); return; }
      try {
        await api(editing ? "/admin/pages/" + page.id : "/admin/pages", editing ? { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(p) } : jsonBody(p));
        closeModal(); loadPagesAdmin();
      } catch (e) { notice(e.message); }
    }

    form.appendChild(labeled("Title", titleInput));
    form.appendChild(labeled("Subtitle", subInput));
    form.appendChild(labeled("Where it appears", scopeSel));
    form.appendChild(labeled("Default time range", rangeSel));
    // The upgrade's page options (AU3): kept with the page, not as settings.
    function collectOptions() {
      var o = {};
      Object.keys(pageOpts).forEach(function (k) { o[k] = pageOpts[k]; });
      o.compare = compareSel.value;
      o.full_list_teams = fullInput.value.split(",").map(function (s) { return s.trim(); }).filter(Boolean);
      o.filters = collectFilters();
      return o;
    }
    // The page's filters (AU7): a record type, one of its option lists,
    // yes-or-no fields or links, a label, the values offered and a default.
    var filtersHostP = h("div", { class: "an__pfilters" });
    function filterRowP(f) {
      f = f || {};
      var entSel = h("select", { "aria-label": "Record type" });
      (state.recordTypes || []).forEach(function (rt) { entSel.appendChild(opt(rt.entity, rt.label, rt.entity === f.entity)); });
      var fieldSel = h("select", { "aria-label": "Field" });
      var labelIn = h("input", { type: "text", value: f.label || "", placeholder: "Label, e.g. Industry" });
      var valuesSel = h("select", { multiple: "multiple", size: "4", "aria-label": "Values offered" });
      var defSel = h("select", { "aria-label": "Default" });
      var kinds = {};
      async function loadFieldsP() {
        fieldSel.innerHTML = "";
        try {
          var d = await api("/admin/filter-fields?entity=" + encodeURIComponent(entSel.value));
          (d.fields || []).forEach(function (x) { kinds[x.field] = x.kind; fieldSel.appendChild(opt(x.field, x.label, x.field === f.field)); });
          if (!(d.fields || []).length) fieldSel.appendChild(opt("", d.reason || "This record type has no field a filter can use", true));
        } catch (e) { notice(e.message); }
        await loadValuesP();
      }
      async function loadValuesP() {
        valuesSel.innerHTML = ""; defSel.innerHTML = "";
        defSel.appendChild(opt("", "All (no default)", !f.default));
        if (!fieldSel.value) return;
        var chosenVals = {};
        (f.field === fieldSel.value ? (f.values || []) : []).forEach(function (v) { chosenVals[v.value] = 1; });
        try {
          var d = await api("/admin/filter-options?entity=" + encodeURIComponent(entSel.value) +
            "&field=" + encodeURIComponent(fieldSel.value) + "&kind=" + encodeURIComponent(kinds[fieldSel.value] || "enum"));
          (d.options || []).forEach(function (o) {
            var oo = opt(o.value, o.label, !!chosenVals[o.value]); valuesSel.appendChild(oo);
            defSel.appendChild(opt(o.value, o.label, o.value === f.default));
          });
        } catch (e) { notice(e.message); }
      }
      entSel.onchange = function () { f = {}; loadFieldsP(); };
      fieldSel.onchange = function () { if (!labelIn.value) labelIn.value = fieldSel.options[fieldSel.selectedIndex].text.replace(/ \(.*\)$/, ""); loadValuesP(); };
      var row = h("div", { class: "an__pfilter" },
        labeled("Record type", entSel), labeled("Field", fieldSel), labeled("Label", labelIn),
        labeled("Values offered (none chosen = every value)", valuesSel), labeled("Default", defSel),
        h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn", onClick: function () { row.remove(); } }, "Remove"));
      row._collect = function () {
        if (!fieldSel.value) return null;
        var vals = [];
        Array.prototype.forEach.call(valuesSel.options, function (o) { if (o.selected) vals.push({ value: o.value, label: o.text }); });
        return { entity: entSel.value, field: fieldSel.value, kind: kinds[fieldSel.value] || "enum",
          label: labelIn.value.trim(), values: vals, default: defSel.value };
      };
      loadFieldsP();
      return row;
    }
    function collectFilters() {
      var out = [];
      filtersHostP.querySelectorAll(".an__pfilter").forEach(function (r) { var c = r._collect(); if (c) out.push(c); });
      return out;
    }
    (pageOpts.filters || []).forEach(function (f) { filtersHostP.appendChild(filterRowP(f)); });
    var fullInput = h("input", { type: "text", value: (pageOpts.full_list_teams || []).join(", "),
      placeholder: "Teams (comma) — blank = each viewer sees the records within their own access" });
    if (state.upgrade) {
      form.appendChild(labeled("Default comparison", compareSel));
      form.appendChild(labeled("Teams that see full lists", fullInput));
      form.appendChild(h("p", { class: "an__hint" }, "When a viewer opens the records behind a figure, the list is read with their own access and says how many records lie outside it. Members of these teams see every record. CRM administrators always do."));
      form.appendChild(h("div", { class: "an__form-label" }, "Filters"));
      form.appendChild(h("p", { class: "an__hint" }, "Each filter is a drop-down list at the top of the page that narrows every panel at once. A panel whose records are not the filter's record type, and do not link to it, says it is not filtered."));
      form.appendChild(filtersHostP);
      form.appendChild(h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn an__addbtn",
        onClick: function () { filtersHostP.appendChild(filterRowP()); } }, "+ Add filter"));
    }
    form.appendChild(labeled("Who can view", teamInput));
    form.appendChild(portalWrap);
    form.appendChild(homeNote);
    syncPortalOption();
    form.appendChild(h("div", { class: "an__form-label" }, "Panels"));
    form.appendChild(panelsHost);
    form.appendChild(h("button", { type: "button", class: "cbm-button cbm-button--secondary an__rowbtn an__addbtn", onClick: function () { if (!state.allMetrics.length) { notice("Create a metric first."); return; } panelsHost.appendChild(panelRow()); } }, "+ Add panel"));

    (page && page.panels || []).forEach(function (pn) { panelsHost.appendChild(panelRow(pn)); });

    openModal(editing ? "Edit page" : "New page", form, [h("button", { class: "cbm-button", onClick: save }, "Save page")]);
  }

  // An agent draft in the editor's shape: unsaved, so Save creates it.
  function agentMetric(m) {
    return { name: m.name, description: m.description, entity: m.entity, definition: m.definition,
      default_viz: m.viz, cache_mode: "cached", applies_to: ["system"] };
  }

  // --- modal + small helpers ---
  function labeled(label, control) { return h("label", { class: "an__lbl" }, h("span", {}, label), control); }
  function openModal(title, bodyEl, actions) {
    $("editorTitle").textContent = title;
    var body = $("editorBody"); body.innerHTML = ""; body.appendChild(bodyEl);
    var act = $("editorActions"); act.innerHTML = "";
    (actions || []).forEach(function (a) { act.appendChild(a); });
    act.appendChild(h("button", { class: "cbm-button cbm-button--secondary", onClick: closeModal }, "Cancel"));
    show($("editorModal"), true);
  }
  function closeModal() { show($("editorModal"), false); notice(""); }

  // ========================================================================
  // Boot
  // ========================================================================
  async function boot() {
    var session;
    try { session = await api("/session"); }
    catch (e) { if (e.message === "unauth") return; return fail(e.message); }
    state.crmUrl = session.crmUrl;
    state.pages = session.pages || [];
    state.canAuthor = !!session.canAuthor;
    state.authoringAvailable = !!session.authoringAvailable;
    state.upgrade = !!session.upgrade;
    // What the Analytics agent's pane reads of this page (AU9).
    window.CBMAnalytics = {
      view: function () { return viewQuery(); },
      pages: function () { return state.pages; },
      openBuilder: function (m) {
        if (!m) return;
        if (!state.allMetrics.length) primeMetrics().then(function () { openMetricEditor(agentMetric(m)); }).catch(function () { openMetricEditor(agentMetric(m)); });
        else openMetricEditor(agentMetric(m));
      },
    };
    if (window.CBMAgent) CBMAgent.boot(session);
    $("whoName").textContent = session.name || session.userName;
    show($("userCorner"), true);

    if (state.canAuthor && state.authoringAvailable) show($("manageBtn"), true);
    $("manageBtn").onclick = showManage;
    $("backToView").onclick = showViewer;
    document.querySelectorAll(".an__mtab").forEach(function (b) { b.onclick = function () { switchMTab(b.dataset.mtab); }; });
    $("newMetricBtn").onclick = function () { openMetricEditor(null); };
    $("mfSearch").addEventListener("input", onSearchInput(applyMetricFilter));
    MF_SELECTS.forEach(function (id) { $(id).addEventListener("change", applyMetricFilter); });
    $("mfClear").onclick = clearMetricFilter;
    $("pfSearch").addEventListener("input", onSearchInput(applyPageFilter));
    PF_SELECTS.forEach(function (id) { $(id).addEventListener("change", applyPageFilter); });
    $("pfClear").onclick = clearPageFilter;
    $("newPageBtn").onclick = function () { openPageEditor(null); };
    $("editorBackdrop").onclick = closeModal;
    $("editorClose").onclick = closeModal;
    $("rangeSelect").onchange = function () {
      if (this.value === "custom") {
        // A custom range waits for its two days and Apply.
        show($("customRange"), true); $("customFrom").focus(); return;
      }
      state.range = this.value; show($("customRange"), false); loadPage();
    };
    $("customApply").onclick = applyCustomRange;
    $("compareSelect").onchange = function () { state.compare = this.value; loadPage(); };
    $("refreshBtn").onclick = function () { loadPage(true); };
    $("logoutBtn").onclick = async function () { try { await api("/logout", { method: "POST" }); } catch (e) {} location.href = "/"; };

    if (!state.pages.length && !(state.canAuthor && state.authoringAvailable)) {
      return fail("You don't have access to any analytics pages yet.");
    }
    show($("dashView"), true);
    // A bookmarked or sent view (the upgrade): page, range, comparison, filters.
    var addr = new URLSearchParams(location.search);
    if (state.upgrade) {
      state.filters = {};
      addr.forEach(function (v, k) { if (k.indexOf("f.") === 0) state.filters[k.slice(2)] = v; });
      if (addr.get("range")) state.range = addr.get("range");
      if (addr.get("compare")) state.compare = addr.get("compare");
      if (addr.get("from")) $("customFrom").value = addr.get("from");
      if (addr.get("to")) $("customTo").value = addr.get("to");
    }
    var wanted = addr.get("page");
    if (state.pages.length) {
      state.pageKey = state.pages.some(function (p) { return p.key === wanted; }) ? wanted : state.pages[0].key;
      loadPage();
    }
    else { $("panelGrid").innerHTML = '<p class="an__empty">No pages yet — use Manage to create one.</p>'; }
  }

  boot();
})();
