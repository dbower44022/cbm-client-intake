/* CBMDrill — the records behind an analytics figure, bar or slice
 * (prds/analytics-upgrade-plan.md, AU5). Shared by the Analytics page and the
 * record views' Analytics tabs; loaded after charts.js.
 *
 *   CBMDrill.handler(base)  -> function (panel, item) for CBMCharts' ctx.onDrill.
 *     base = { page: "<page key>", query: function () { return {range, from, to,
 *              filters} }, record: { entity, id } (record tabs only),
 *              pages: { CEngagement: "/mentorsessions/record/{id}" } (optional),
 *              host: "<host key>" (a hosted page, analytics/hosts.py; topic 124) }
 *
 * A pop-up lists the records with the CRM's own list layout in the shared grid,
 * says how many lie outside the viewer's access, and opens each row's page in
 * the applications, never the CRM. A figure that cannot name its records
 * answers in words. Other Actions ▾ holds Export to Excel (AU6).
 * CBMDrill.panelMenu puts the same menu on a panel's header.
 *
 * The list is on the grid standard (UI-22, UI-31) wherever the page loads
 * gridbar.js: the one toolbar above the table, with no filter and no search
 * (the count, and Other Actions ▾ holding Export to Excel and the grid's own
 * choices), and further rows load as the member scrolls. On a page without
 * gridbar.js, the home page among them, the pop-up is as it was: Other
 * actions ▾ in its header and Show more under the list.
 */
(function () {
  "use strict";

  var API = "/analytics/api";

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  async function post(path, body) {
    var opts = { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
    var r = await (window.CBMBusy ? CBMBusy.fetch(API + path, opts) : fetch(API + path, opts));
    var data = null;
    try { data = await r.json(); } catch (e) { /* not JSON */ }
    if (r.status === 401) { location.href = "/?next=" + encodeURIComponent(location.pathname + location.search); throw new Error("unauth"); }
    if (!r.ok) throw new Error((data && data.detail) || ("Request failed (" + r.status + ")"));
    return data;
  }

  function fmt(v, type) {
    if (v == null || v === "") return "—";
    if (Array.isArray(v)) return v.join(", ");
    if ((type === "date" || type === "datetime" || type === "datetimeOptional") && typeof v === "string") {
      var m = v.match(/^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2}))?/);
      if (m) {
        var d = m[4] != null ? new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5])) : new Date(+m[1], +m[2] - 1, +m[3]);
        return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
      }
    }
    if (typeof v === "boolean") return v ? "Yes" : "No";
    if (typeof v === "number") return v.toLocaleString();
    return String(v);
  }

  function rowHref(pages, r) {
    var tpl = pages && r.pageEntity && pages[r.pageEntity];
    if (tpl && r.pageId) return tpl.replace("{id}", encodeURIComponent(r.pageId));
    return r.href || null;
  }

  // One pop-up at a time, reused.
  var dlg = null;
  var loader = null;   // the open list's scroll-loading, where the toolbar is loaded
  function dialog() {
    if (dlg) return dlg;
    dlg = el("dialog", "and__dialog");
    dlg.setAttribute("aria-labelledby", "andTitle");
    var head = el("div", "and__head");
    var titles = el("div", "and__titles");
    var h = el("h3", "and__title"); h.id = "andTitle";
    titles.appendChild(h);
    titles.appendChild(el("p", "and__sub"));
    head.appendChild(titles);
    var acts = el("div", "and__acts");
    head.appendChild(acts);
    dlg.appendChild(head);
    var body = el("div", "and__body");
    dlg.appendChild(body);
    var foot = el("div", "and__foot");
    var close = el("button", "cbm-button cbm-button--secondary", "Close");
    close.type = "button";
    close.addEventListener("click", function () { dlg.close(); });
    foot.appendChild(close);
    dlg.appendChild(foot);
    dlg.addEventListener("click", function (ev) { if (ev.target === dlg) dlg.close(); });
    // Escape with the toolbar's drop-down open closes the drop-down, not the
    // pop-up with it (UI-34).
    var menuWasOpen = false;
    dlg.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") menuWasOpen = !!dlg.querySelector(".cbm-drop__menu:not([hidden])");
    }, true);
    dlg.addEventListener("cancel", function (ev) { if (menuWasOpen) { ev.preventDefault(); menuWasOpen = false; } });
    document.body.appendChild(dlg);
    return dlg;
  }

  // Other actions ▾ in the pop-up's header (Doug's rule: every action a
  // button or a menu item, never a link, nothing hidden or disabled).
  // ``items`` is a list, or a function giving one, read each time the menu
  // opens. An item { line: true } is a ruled line; items carrying a
  // ``group`` name sit in a group of that name for screen readers (UI-34).
  function actionsMenu(host, items) {
    host.innerHTML = "";
    var list = typeof items === "function" ? items : function () { return items; };
    if (!list().length) return;
    var wrap = el("span", "and__menuwrap");
    var btn = el("button", "cbm-button cbm-button--secondary", "Other actions ▾");
    btn.type = "button"; btn.setAttribute("aria-haspopup", "menu"); btn.setAttribute("aria-expanded", "false");
    var ul = el("ul", "and__menu"); ul.setAttribute("role", "menu"); ul.hidden = true;
    function fill() {
      ul.innerHTML = "";
      var groups = {};
      list().forEach(function (it) {
        if (it.line) { var sep = el("li", "and__menuline"); sep.setAttribute("role", "separator"); ul.appendChild(sep); return; }
        var li = el("li"); li.setAttribute("role", "none");
        var b = el("button", null, it.label); b.type = "button"; b.setAttribute("role", "menuitem");
        b.addEventListener("click", function () { ul.hidden = true; btn.setAttribute("aria-expanded", "false"); it.run(); });
        li.appendChild(b);
        if (!it.group) { ul.appendChild(li); return; }
        if (!groups[it.group]) {
          var gli = el("li"); gli.setAttribute("role", "none");
          var gul = el("ul", "and__menugroup"); gul.setAttribute("role", "group"); gul.setAttribute("aria-label", it.group);
          gli.appendChild(gul); ul.appendChild(gli); groups[it.group] = gul;
        }
        groups[it.group].appendChild(li);
      });
    }
    fill();
    btn.addEventListener("click", function (ev) {
      ev.stopPropagation();
      if (ul.hidden) fill();
      ul.hidden = !ul.hidden; btn.setAttribute("aria-expanded", ul.hidden ? "false" : "true");
    });
    document.addEventListener("click", function () { ul.hidden = true; btn.setAttribute("aria-expanded", "false"); });
    wrap.appendChild(btn); wrap.appendChild(ul);
    host.appendChild(wrap);
  }

  function itemWords(item) {
    if (!item) return "";
    return item.label != null ? String(item.label) : "";
  }

  async function open(base, panel, item) {
    var d = dialog();
    var title = d.querySelector(".and__title"), sub = d.querySelector(".and__sub");
    var body = d.querySelector(".and__body"), acts = d.querySelector(".and__acts");
    title.textContent = panel.title + (itemWords(item) ? " — " + itemWords(item) : "");
    sub.textContent = ""; body.innerHTML = ""; acts.innerHTML = "";
    // A list still loading for an earlier figure stops here.
    if (loader) { loader.done(); loader = null; }
    if (!d.open) d.showModal();
    var q = (base.query && base.query()) || (base.record ? { filters: recordFilterValues(base.record.entity) } : {});
    var req = { page: base.page, panel: panel.key, item: item || {}, range: q.range || null,
      from: q.from || null, to: q.to || null, filters: q.filters || null, record: base.record || null, host: base.host || null, offset: 0 };
    var table = null, tbody = null, grid = null, more = null, cols = [];
    function addRows(rows) {
      rows.forEach(function (r) {
        var tr = el("tr");
        cols.forEach(function (c) {
          var td = el("td");
          var href = c.link === "record" ? rowHref(base.pages, r) : null;
          if (href) {
            var a = el("a", "anc-link", fmt(r[c.key], c.type));
            a.href = href; a.target = "_blank"; a.rel = "noopener";
            td.appendChild(a);
          } else {
            td.textContent = fmt(r[c.key], c.type);
            if (c.type === "date" || c.type === "datetime") td.setAttribute("data-sort", r[c.key] || "");
          }
          tr.appendChild(td);
        });
        tbody.appendChild(tr);
      });
      if (grid) grid.refresh();
    }
    async function load() {
      var out = await post("/drill", req);
      if (!out.available) {
        body.innerHTML = "";
        body.appendChild(el("p", "and__reason", out.reason));
        return null;
      }
      return out;
    }
    var first;
    try {
      first = await (window.CBMBusy && CBMBusy.loading ? CBMBusy.loading(body, load()) : load());
    } catch (e) {
      if (e.message !== "unauth") { body.innerHTML = ""; body.appendChild(el("p", "anc-err", e.message)); }
      return;
    }
    if (!first) return;
    sub.textContent = first.heading + (first.range ? " · " + first.range : "") +
      (first.readAs === "full" ? " · full list" : "");
    if (first.note) body.appendChild(el("p", "and__note", first.note));
    if (!first.rows.length) {
      body.appendChild(el("p", "anc-empty", first.outside ? "None of these records is within your access." : "No records."));
    }
    cols = first.columns || [];
    table = el("table", "anc-table and__table");
    var thead = el("thead"), htr = el("tr");
    cols.forEach(function (c) { var th = el("th", null, c.label); th.setAttribute("data-col", c.key); htr.appendChild(th); });
    thead.appendChild(htr); table.appendChild(thead);
    tbody = el("tbody"); table.appendChild(tbody);
    if (first.rows.length) body.appendChild(table);
    var next = first.nextOffset;
    function exportRows() { download("/export/drill", Object.assign({}, req, { offset: 0 }), acts); }
    // --- the drill-down's list on the grid standard ---------------------------
    var barOn = !!(window.CBMGrid && window.CBMGridBar && first.rows.length);
    if (barOn) {
      try {
        grid = window.CBMGrid.enhance(table, { key: "analytics.drill." + first.entity,
          toolbar: { noun: "record|records", search: false, address: false,
            menu: { label: "Other Actions", items: function () { return [{ label: "Export to Excel", run: exportRows }]; } } } });
      } catch (_) { grid = null; }
      barOn = !!(grid && grid.bar);
    }
    addRows(first.rows);
    if (barOn) {
      // The count is of the whole list, never of the rows loaded so far (UI-22).
      var whole = first.total != null ? first.total : null;
      var counted = function () { grid.bar.drawn({ shown: whole != null ? whole : tbody.rows.length, total: whole }); };
      counted();
      if (next != null) {
        loader = window.CBMGridBar.scrollLoad(table, async function () {
          if (next == null || tbody !== table.tBodies[0] || !table.isConnected) return false;
          req.offset = next;
          try {
            var page = await post("/drill", req);
            addRows(page.rows || []);
            next = page.nextOffset;
            counted();
          } catch (e) { body.appendChild(el("p", "anc-err", e.message)); return false; }
          return next != null;
        });
      }
      return;
    }
    // --- a page without the toolbar's script: as it was -----------------------
    if (window.CBMGrid && first.rows.length) {
      try { grid = window.CBMGrid.enhance(table, { key: "analytics.drill." + first.entity }); } catch (_) { grid = null; }
      if (grid) grid.refresh();
    }
    if (next != null) {
      more = el("button", "cbm-button cbm-button--secondary and__more", "Show more");
      more.type = "button";
      more.addEventListener("click", async function () {
        if (next == null) { more.textContent = "Every record is shown"; return; }
        req.offset = next;
        var done = window.CBMBusy ? CBMBusy.start(more) : function () {};
        try {
          var page = await post("/drill", req);
          addRows(page.rows || []);
          next = page.nextOffset;
          if (next == null) more.textContent = "Every record is shown";
        } catch (e) { body.appendChild(el("p", "anc-err", e.message)); }
        finally { done(); }
      });
      body.appendChild(more);
    }
    actionsMenu(acts, [{ label: "Export to Excel", run: exportRows }]);
  }

  function handler(base) {
    return function (panel, item) { open(base, panel, item); };
  }

  // --- Excel downloads (AU6) -------------------------------------------------
  function fileNameOf(r) {
    var cd = r.headers.get("Content-Disposition") || "";
    var m = cd.match(/filename="([^"]+)"/);
    return m ? m[1] : "analytics.xlsx";
  }
  async function download(path, body, nearEl) {
    var opts = { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
    var done = window.CBMBusy && nearEl ? CBMBusy.start(nearEl) : function () {};
    try {
      var r = await (window.CBMBusy ? CBMBusy.fetch(API + path, opts) : fetch(API + path, opts));
      if (!r.ok) {
        var msg = "The download failed (" + r.status + ").";
        try { msg = (await r.json()).detail || msg; } catch (e) { /* not JSON */ }
        throw new Error(msg);
      }
      var blob = await r.blob();
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = fileNameOf(r);
      document.body.appendChild(a); a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    } catch (e) {
      tell(e.message);
    } finally { done(); }
  }
  // A failed download says so in a small pop-up, never the browser's alert.
  function tell(text) {
    var d = el("dialog", "and__dialog and__dialog--small");
    d.appendChild(el("div", "and__body", text));
    var foot = el("div", "and__foot");
    var ok = el("button", "cbm-button", "Close"); ok.type = "button";
    ok.addEventListener("click", function () { d.close(); d.remove(); });
    foot.appendChild(ok); d.appendChild(foot);
    document.body.appendChild(d); d.showModal();
  }

  /* Other actions ▾ on a panel's header: Export to Excel (AU6), the panel's
   * figures as shown and the records behind them that the viewer could see. */
  // A panel with this menu hosts its table's grid (UI-31, UI-38, ruling
  // GS10: one drop-down, never two). The menu is drawn before the panel's
  // chart, so it leaves panel._hostMenu for CBMCharts' table: given the
  // grid, the menu ends with a ruled line, Clear sort and Reset columns
  // (each silent when there is nothing to change, GS11), and the count
  // follows the panel's title. A panel holding no table has neither.
  function panelMenu(headerEl, panel, base) {
    if (!headerEl || !base) return;
    var host = el("span", "and__panelacts");
    headerEl.appendChild(host);
    var count = el("span", "and__panelcount"); count.hidden = true;
    var title = headerEl.querySelector("h3");
    if (title) title.insertAdjacentElement("afterend", count); else headerEl.insertBefore(count, host);
    var grid = null;
    var items = [{ label: "Export to Excel", run: function () {
      var q = (base.query && base.query()) || (base.record ? { filters: recordFilterValues(base.record.entity) } : {});
      download("/export/panel", { page: base.page, panel: panel.key, item: {}, range: q.range || null,
        from: q.from || null, to: q.to || null, compare: q.compare || null, filters: q.filters || null,
        record: base.record || null, host: base.host || null }, host);
    } }].concat(base.extraItems ? base.extraItems(panel) : []);
    actionsMenu(host, function () {
      if (!grid) return items;
      return items.concat([{ line: true }], grid.choices().map(function (c) {
        return { label: c.label, run: c.run, group: "Grid" };
      }));
    });
    panel._hostMenu = {
      // `noun` ("mentor|mentors") names what is counted: a ranked list's
      // count names what it ranks (#129 (d)); unknown, "records".
      grid: function (g, n, noun) {
        grid = g;
        var w = String(noun || "record|records").split("|");
        count.textContent = n === 1 ? "1 " + w[0] : Number(n).toLocaleString() + " " + (w[1] || w[0] + "s");
        count.hidden = false;
      },
    };
  }

  // --- a record tab's filters (AU7) -------------------------------------------
  // The record page's own address belongs to the record, so a record tab's
  // filter values live here, per record type, for as long as the page is open.
  var recordFilters = {};
  function recordQuery(entity) {
    var f = recordFilters[entity] || {};
    return Object.keys(f).map(function (k) { return "f." + encodeURIComponent(k) + "=" + encodeURIComponent(f[k]); }).join("&");
  }
  /* Draw the page's filter bar just before ``gridEl`` (once; redrawn on each
   * load) and call ``reload`` when a value changes. Nothing when the page
   * offers no filters. */
  function filterBar(gridEl, body, reload) {
    if (!gridEl || !gridEl.parentNode) return;
    var entity = body && body.record && body.record.entity;
    var bar = gridEl.previousElementSibling && gridEl.previousElementSibling.classList.contains("and__fbar")
      ? gridEl.previousElementSibling : null;
    if (!body || !body.filters || !body.filters.length || !entity) { if (bar) bar.remove(); return; }
    if (!bar) { bar = el("div", "and__fbar"); bar.setAttribute("role", "group"); bar.setAttribute("aria-label", "Filters"); gridEl.parentNode.insertBefore(bar, gridEl); }
    bar.innerHTML = "";
    var mine = recordFilters[entity] = recordFilters[entity] || {};
    body.filters.forEach(function (f) {
      var lab = el("label", "and__fitem");
      lab.appendChild(el("span", null, f.label));
      var sel = el("select"); sel.setAttribute("aria-label", f.label);
      var all = el("option", null, "All"); all.value = ""; sel.appendChild(all);
      f.options.forEach(function (o) { var oo = el("option", null, o.label); oo.value = o.value; if (o.value === f.value) oo.selected = true; sel.appendChild(oo); });
      mine[f.key] = f.value || "";
      sel.addEventListener("change", function () { mine[f.key] = sel.value; reload(); });
      lab.appendChild(sel); bar.appendChild(lab);
    });
  }
  function recordFilterValues(entity) { return recordFilters[entity] || {}; }

  window.CBMDrill = { handler: handler, open: open, panelMenu: panelMenu, download: download, tell: tell,
    filterBar: filterBar, recordQuery: recordQuery, recordFilterValues: recordFilterValues };
})();
