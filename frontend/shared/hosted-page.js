/* CBMHostedPage — an Analytics system page drawn inside a team's own
 * application (Doug's rulings AA1, AA2 and AA4, 12-19-26, topic 124;
 * prds/124-analytics-access-plan.md). The server decides who sees it, by the
 * host application's own team gate (analytics/hosts.py); this script only
 * draws what it is sent.
 *
 *   CBMHostedPage.mount(el, { host: "mentoradmin", page: "feedback" })
 *     -> { reload: function (force) }
 *
 * Loaded after busy.js, textsize.js, charts.js and analytics-drill.js, with
 * charts.css and hosted-page.css. It draws the page's own controls (the date
 * range, a custom range, the comparison and the page's filters where the
 * server sends them, and Refresh), then the panels with charts.js. While the
 * analytics upgrade is on, a figure opens its records in a pop-up and each
 * panel's Other actions ▾ holds Export to Excel, as on the Analytics page
 * (analytics-drill.js, sent the host so the server gates the click by it).
 *
 * The host page owns its header and its "← Back to …" (UI-30); this script
 * draws nothing above the controls. Every button stays live (UI-8): a press
 * that cannot act says why in a pop-up (UI-18).
 */
(function () {
  "use strict";

  var API = "/analytics/api/hosted/";
  // The calendar presets' words, while the analytics upgrade is off (the
  // upgrade sends its own words with each range).
  var RANGE_LABELS = {
    last7d: "Last 7 days", last30d: "Last 30 days", last90d: "Last 90 days",
    quarter: "This quarter", ytd: "Year to date", last12mo: "Last 12 months",
    all: "All time",
  };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function opt(value, label, selected) {
    var o = el("option", null, label);
    o.value = value;
    if (selected) o.selected = true;
    return o;
  }
  function button(label, cls) {
    var b = el("button", "cbm-button " + (cls || "cbm-button--secondary"), label);
    b.type = "button";
    return b;
  }
  function fmtWhen(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    return isNaN(d) ? "" : d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  }
  // A message from a button press is a pop-up (UI-18): the drill script's
  // own small pop-up where it is loaded.
  function tell(text) {
    if (window.CBMDrill && CBMDrill.tell) { CBMDrill.tell(text); return; }
    var d = el("dialog", "hp__dialog");
    d.appendChild(el("p", null, text));
    var close = button("Close", "cbm-button--secondary");
    close.addEventListener("click", function () { d.close(); d.remove(); });
    d.appendChild(close);
    document.body.appendChild(d);
    if (d.showModal) d.showModal();
  }

  function mount(root, opts) {
    opts = opts || {};
    if (!root || !opts.host || !opts.page) throw new Error("CBMHostedPage.mount needs an element, a host and a page");
    var base = API + encodeURIComponent(opts.host) + "/" + encodeURIComponent(opts.page);
    var state = { range: null, compare: null, filters: {}, filterKeys: [], upgrade: false };

    root.classList.add("hp");
    root.innerHTML = "";
    var controls = el("div", "hp__controls");
    var rangeLabel = el("label", "hp__label", "Time range");
    var rangeSel = el("select");
    rangeSel.id = "hpRange_" + opts.host;
    rangeLabel.htmlFor = rangeSel.id;
    var custom = el("span", "hp__custom"); custom.hidden = true;
    var fromIn = el("input"); fromIn.type = "date"; fromIn.setAttribute("aria-label", "From");
    var toIn = el("input"); toIn.type = "date"; toIn.setAttribute("aria-label", "To");
    var apply = button("Apply");
    custom.appendChild(el("span", "hp__label", "From")); custom.appendChild(fromIn);
    custom.appendChild(el("span", "hp__label", "To")); custom.appendChild(toIn);
    custom.appendChild(apply);
    var cmpWrap = el("span", "hp__compare"); cmpWrap.hidden = true;
    var cmpSel = el("select"); cmpSel.setAttribute("aria-label", "Compare with");
    cmpWrap.appendChild(el("span", "hp__label", "Compare with")); cmpWrap.appendChild(cmpSel);
    var refresh = button("Refresh");
    controls.appendChild(rangeLabel); controls.appendChild(rangeSel); controls.appendChild(custom);
    controls.appendChild(cmpWrap); controls.appendChild(el("span", "hp__spacer")); controls.appendChild(refresh);
    var fbar = el("div", "hp__fbar"); fbar.hidden = true;
    fbar.setAttribute("role", "group"); fbar.setAttribute("aria-label", "Filters");
    var msg = el("div", "hp__msg"); msg.hidden = true;
    // Why a comparison cannot be made, as the Analytics page says it.
    var note = el("p", "hp__note"); note.hidden = true; note.setAttribute("role", "status");
    var grid = el("div", "an__grid hp__grid");
    root.appendChild(controls); root.appendChild(fbar); root.appendChild(note); root.appendChild(msg); root.appendChild(grid);

    function filterValues() {
      var out = {};
      state.filterKeys.forEach(function (k) { out[k] = state.filters[k] || ""; });
      return out;
    }
    function query() {
      var parts = [];
      if (state.range) parts.push("range=" + encodeURIComponent(state.range));
      if (state.compare) parts.push("compare=" + encodeURIComponent(state.compare));
      var f = filterValues();
      Object.keys(f).forEach(function (k) { parts.push("f." + encodeURIComponent(k) + "=" + encodeURIComponent(f[k])); });
      if (state.range === "custom") {
        parts.push("from=" + encodeURIComponent(fromIn.value || ""));
        parts.push("to=" + encodeURIComponent(toIn.value || ""));
      }
      return parts.length ? "?" + parts.join("&") : "";
    }
    // What a drill-down and a download send (analytics-drill.js).
    function viewQuery() {
      var q = { range: state.range || null, compare: state.compare || null, filters: filterValues() };
      if (state.range === "custom") { q.from = fromIn.value || null; q.to = toIn.value || null; }
      return q;
    }

    function drawRange(tr) {
      rangeSel.innerHTML = "";
      tr = tr || {};
      var isCustom = String(tr.key || "").indexOf("custom") === 0;
      if (tr.options) {
        var groups = {};
        tr.options.forEach(function (o) {
          var g = groups[o.group];
          if (!g) { g = groups[o.group] = el("optgroup"); g.label = o.group; rangeSel.appendChild(g); }
          g.appendChild(opt(o.key, o.label, o.key === tr.key || (isCustom && o.key === "custom")));
        });
        if (!isCustom && !tr.options.some(function (o) { return o.key === tr.key; }))
          rangeSel.appendChild(opt(tr.key, tr.label, true));
      } else {
        (tr.presets || []).forEach(function (k) { rangeSel.appendChild(opt(k, RANGE_LABELS[k] || k, k === tr.key)); });
        if (tr.key && (tr.presets || []).indexOf(tr.key) < 0) rangeSel.appendChild(opt(tr.key, tr.label || tr.key, true));
      }
      state.range = isCustom ? "custom" : tr.key;
      custom.hidden = !isCustom;
      if (isCustom) {
        if (tr.start) fromIn.value = String(tr.start).slice(0, 10);
        if (tr.end) toIn.value = String(tr.end).slice(0, 10);
      }
    }
    function drawCompare(cmp) {
      if (!cmp) { cmpWrap.hidden = true; state.compare = null; return; }
      cmpSel.innerHTML = "";
      (cmp.options || []).forEach(function (o) {
        cmpSel.appendChild(opt(o.key, o.label + (o.key === cmp.default ? " (page default)" : ""), o.key === cmp.mode));
      });
      state.compare = cmp.mode;
      cmpSel.title = cmp.reason || cmp.label || "";
      cmpWrap.hidden = false;
    }
    function drawFilters(bar) {
      fbar.innerHTML = "";
      if (!bar || !bar.length) { fbar.hidden = true; state.filterKeys = []; return; }
      state.filterKeys = bar.map(function (f) { return f.key; });
      bar.forEach(function (f) {
        var sel = el("select");
        sel.setAttribute("aria-label", f.label);
        sel.appendChild(opt("", "All", !f.value));
        (f.options || []).forEach(function (o) { sel.appendChild(opt(o.value, o.label, o.value === f.value)); });
        state.filters[f.key] = f.value || "";
        sel.addEventListener("change", function () { state.filters[f.key] = sel.value; load(false); });
        var item = el("label", "hp__fitem");
        item.appendChild(el("span", null, f.label)); item.appendChild(sel);
        fbar.appendChild(item);
      });
      var clear = button("Clear filters");
      clear.addEventListener("click", function () { state.filterKeys.forEach(function (k) { state.filters[k] = ""; }); load(false); });
      fbar.appendChild(clear);
      fbar.hidden = false;
    }
    function panelCard(panel, body) {
      var span = Math.max(3, Math.min(12, panel.width || 4));
      var res = panel.result || {};
      var meta = res.error ? "" : (res.cached ? "as of " + fmtWhen(res.computedAt) : "live");
      var art = el("article", "an-panel");
      art.style.setProperty("--span", span);
      var head = el("header", "an-panel__head");
      head.appendChild(el("h3", null, panel.title));
      head.appendChild(el("span", "an-panel__meta", meta));
      var bodyEl = el("div", "an-panel__body");
      art.appendChild(head); art.appendChild(bodyEl);
      var onDrill = null;
      if (state.upgrade && window.CBMDrill) {
        var dbase = { page: opts.page, host: opts.host, query: viewQuery };
        onDrill = CBMDrill.handler(dbase);
        CBMDrill.panelMenu(head, panel, dbase);
      }
      try { CBMCharts.renderPanel(bodyEl, panel, { crmUrl: body.crmUrl, onDrill: onDrill }); }
      catch (e) { bodyEl.innerHTML = ""; bodyEl.appendChild(el("p", "anc-err", "This panel could not be drawn.")); }
      return art;
    }
    // A page that cannot load says what happened and offers Try again
    // (UI-29); a refusal names the team, in the server's words.
    function showFailure(text, retry) {
      msg.innerHTML = "";
      msg.appendChild(el("p", "hp__fail", text));
      if (retry) {
        var again = button("Try again");
        again.addEventListener("click", function () { load(false); });
        msg.appendChild(again);
      }
      msg.hidden = false;
    }

    async function load(force) {
      var url = base + (force ? "/refresh" : "") + query();
      var init = force ? { method: "POST" } : undefined;
      var r, body = null;
      var fetching = (async function () {
        r = await (window.CBMBusy ? CBMBusy.fetch(url, init) : fetch(url, init));
        try { body = await r.json(); } catch (e) { /* not JSON */ }
      })();
      try {
        await (window.CBMBusy && CBMBusy.loading ? CBMBusy.loading(grid, fetching) : fetching);
      } catch (e) {
        showFailure("The figures could not be loaded. Check your connection, then try again.", true);
        return false;
      }
      if (r.status === 401) {
        location.href = "/?next=" + encodeURIComponent(location.pathname + location.search);
        return false;
      }
      if (!r.ok) {
        var detail = (body && body.detail) || ("The figures could not be loaded (" + r.status + ").");
        showFailure(detail, r.status >= 500);
        if (opts.onError) opts.onError(r.status, detail);
        return false;
      }
      msg.hidden = true;
      state.upgrade = !!body.upgrade;
      drawRange(body.timeRange); drawCompare(body.compare); drawFilters(body.filters);
      grid.innerHTML = "";
      (body.panels || []).forEach(function (p) { grid.appendChild(panelCard(p, body)); });
      if (!(body.panels || []).length) grid.appendChild(el("p", "anc-empty", "There are no figures on this page for you."));
      note.textContent = (body.compare && body.compare.reason) || "";
      note.hidden = !note.textContent;
      if (opts.onLoad) opts.onLoad(body);
      return true;
    }

    rangeSel.addEventListener("change", function () {
      if (rangeSel.value === "custom") { state.range = "custom"; custom.hidden = false; return; }
      state.range = rangeSel.value; load(false);
    });
    cmpSel.addEventListener("change", function () { state.compare = cmpSel.value; load(false); });
    apply.addEventListener("click", function () {
      var f = fromIn.value, t = toIn.value;
      if (!f || !t) { tell("Choose both a From day and a To day, then click Apply."); return; }
      if (f > t) { tell("The From day is after the To day. Change one of them, then click Apply."); return; }
      state.range = "custom"; load(false);
    });
    refresh.addEventListener("click", async function () {
      var done = window.CBMBusy ? CBMBusy.start(refresh) : function () {};
      try { await load(true); } finally { done(); }
    });

    load(false);
    return { reload: load };
  }

  window.CBMHostedPage = { mount: mount };
})();
