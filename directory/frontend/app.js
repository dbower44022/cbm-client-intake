/* Workspace Directory — one shared frontend for all three kinds. Derives its
   kind (companies / contacts / mentors) and API base from its own URL. Grid
   (toolbar: Filter left, Search center, View/Edit right) + preview pane +
   detail pop-up (all data in view mode, switch to edit for owned records). */
(function () {
  "use strict";

  var segs = location.pathname.split("/");           // ["", "directory", "<kind>", ...]
  var KIND = (segs[2] || "companies").toLowerCase();
  var API = "/directory/" + KIND + "/api";

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function show(e) { if (e) e.hidden = false; }
  function hide(e) { if (e) e.hidden = true; }

  var state = {
    session: null, columns: [], rows: [], selectedId: null,
    page: 1, pageSize: 50, total: 0, hasMore: false,
    sort: "", q: "", applied: {}, detailCache: {},
  };
  var grid = null;          // the shared grid (frontend/shared/grid.js)
  var headSig = "";         // the columns the heading row was built for

  // ---- API helper ---------------------------------------------------------
  async function api(path, opts) {
    opts = opts || {};
    opts.headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
    opts.credentials = "same-origin";
    // Timeout-wrapped (CBMBusy.fetch): a hung request ends in a readable
    // message instead of silence. Falls back to plain fetch if busy.js
    // somehow did not load.
    var resp = await (window.CBMBusy && CBMBusy.fetch
      ? CBMBusy.fetch(API + path, opts)
      : fetch(API + path, opts));
    var data = null;
    try { data = await resp.json(); } catch (e) {}
    if (!resp.ok) {
      var msg = (data && data.detail) || ("Request failed (" + resp.status + ")");
      var err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  function fail(e) {
    if (e && e.status === 401) { location.href = "/?next=" + encodeURIComponent("/directory/" + KIND + "/"); return; }
    hide($("mainView"));
    $("msgText").textContent = (e && e.message) || "Something went wrong.";
    show($("msgView"));
  }

  function notify(msg) {
    var n = $("notice");
    n.textContent = msg; show(n);
    clearTimeout(notify._t);
    notify._t = setTimeout(function () { hide(n); }, 6000);
  }

  // ---- value rendering: shared with the View Contact page (detail-render.js).
  var R = window.CBMDirRender;
  var fmtDate = R.fmtDate, fmtDateTime = R.fmtDateTime, fmtPhone = R.fmtPhone;
  var emailLink = R.emailLink, renderValue = R.renderValue;

  // Compact grid-cell rendering (single-line-ish).
  function cellInto(td, type, value) {
    if (value == null || value === "" || (Array.isArray(value) && !value.length)) { td.textContent = ""; return; }
    if (type === "array") { td.textContent = (Array.isArray(value) ? value : [value]).join(", "); return; }
    if (type === "email") { td.appendChild(emailLink(String(value))); return; }
    if (type === "phone") { td.textContent = fmtPhone(String(value)); return; }
    if (type === "bool") { td.textContent = value ? "Yes" : "No"; return; }
    if (type === "date") { td.textContent = fmtDate(value); return; }
    if (type === "datetime") { td.textContent = fmtDateTime(value); return; }
    if (type === "url") { var u = String(value); var l = el("a", null, u); l.href = /^https?:\/\//i.test(u) ? u : "https://" + u; l.target = "_blank"; l.rel = "noopener"; td.appendChild(l); return; }
    if (type === "html") { td.textContent = String(value).replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim(); return; }
    td.textContent = String(value);
  }

  // ---- grid ---------------------------------------------------------------
  // The rows are paged by the server, so the shared grid only holds the sort
  // keys and the server sorts (several columns where the CRM has its
  // sorted-list endpoint, else the first). prds/shared-grid-plan.md § 12.
  function sortKeys(sort) {
    return String(sort || "").split(",").filter(Boolean).map(function (p) {
      var kv = p.split(":"); return { col: kv[0], dir: kv[1] === "desc" ? "desc" : "asc" };
    });
  }

  function fitGrid() {
    if (!window.CBMGrid) return;
    if (!grid) {
      grid = CBMGrid.enhance($("grid"), {
        key: "directory." + KIND,
        statusAfter: $("grid").parentElement,
        onSort: function (keys) { state.sort = CBMGrid.sortParam(keys); state.page = 1; loadRecords(); },
        // UI-31: the member's filters come back on the next visit.
        onFilters: uiOn() ? function (f) {
          if (!f || typeof f !== "object") return;
          state.applied = f; state.page = 1; renderFilters(); loadRecords();
        } : undefined,
      });
      state.sort = grid.sortParam();
    } else grid.refresh();
  }

  // The heading row follows the CRM's list layout; it is rebuilt only when
  // the columns change, so the grid keeps its handles and widths.
  function renderHead() {
    var sig = state.columns.map(function (c) { return c.key + ":" + c.label + ":" + (c.sortable ? 1 : 0); }).join("|");
    if (sig === headSig) return;
    headSig = sig;
    var head = $("gridHead"); head.innerHTML = "";
    var tr = el("tr");
    state.columns.forEach(function (c) {
      var th = el("th", null, c.label);
      th.setAttribute("data-col", c.key);
      if (!c.sortable) {
        th.setAttribute("data-sortable", "false");
        th.title = "The CRM cannot sort by this column.";
      }
      tr.appendChild(th);
    });
    head.appendChild(tr);
  }

  function renderGrid() {
    var body = $("gridBody");
    body.innerHTML = "";
    renderHead();

    state.rows.forEach(function (r) {
      var row = el("tr");
      row.dataset.id = r.id;
      if (r.id === state.selectedId) row.classList.add("is-selected");
      state.columns.forEach(function (c, i) {
        var td = el("td");
        if (i === 0) {  // name column: link opens the rich profile / View Contact page / View
          var a = el("a", null, r[c.key] || "(no name)");
          var contactId = contactPageId(r);
          if (KIND === "mentors") {
            // Mentors open the rich, read-only mentor PROFILE page in a stable
            // named tab (re-clicking reuses it). Every mentor row has a profile
            // (the row IS the CMentorProfile), so this is always available —
            // no linked-contact gymnastics.
            a.href = "/directory/mentors/record/" + encodeURIComponent(r.id);
            a.addEventListener("click", function (ev) {
              if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button !== 0) return;
              ev.preventDefault(); ev.stopPropagation();
              selectRow(r.id);
              openWindow(a.href, "cbm-mentor-" + r.id);
            });
          } else if (contactId) {
            // Contacts: the name opens the full View Contact page in its own
            // STABLE named tab — re-clicking reuses the tab. Modifier/middle
            // clicks fall through to the real href. The View button / pop-up
            // stay as they were.
            a.href = "/directory/contacts/record/" + encodeURIComponent(contactId);
            a.addEventListener("click", function (ev) {
              if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button !== 0) return;
              ev.preventDefault(); ev.stopPropagation();
              selectRow(r.id);
              openWindow(a.href, "cbm-contact-" + contactId);
            });
          } else if (KIND === "companies" && state.session && state.session.companyPage) {
            // Companies: the name opens the full Company record page in its
            // own STABLE named tab. Modifier/middle clicks fall through to
            // the real href. The View button / pop-up + preview strip stay as
            // they were for quick browsing.
            a.href = "/directory/companies/record/" + encodeURIComponent(r.id);
            a.addEventListener("click", function (ev) {
              if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button !== 0) return;
              ev.preventDefault(); ev.stopPropagation();
              selectRow(r.id);
              openWindow(a.href, "cbm-company-" + r.id);
            });
          } else {
            a.href = "#";
            a.addEventListener("click", function (ev) {
              ev.preventDefault(); ev.stopPropagation();
              selectRow(r.id);
              openView(r.id);
            });
          }
          td.appendChild(a);
        } else { cellInto(td, c.type, r[c.key]); }
        row.appendChild(td);
      });
      row.addEventListener("click", function () { selectRow(r.id); });
      row.addEventListener("dblclick", function () { openView(r.id); });
      body.appendChild(row);
    });
    fitGrid();

    var from = state.total ? (state.page - 1) * state.pageSize + 1 : 0;
    var to = (state.page - 1) * state.pageSize + state.rows.length;
    if (uiOn()) { uiAfterRender(from, to); return; }
    $("pageInfo").textContent = state.total ? ("Showing " + from + "–" + to + " of " + state.total) : "No records";
  }

  // --- UI-31 (UI_GRIDS): search every column shown, chips, a named count,
  // the member's memory, and UI-29's empty message. The search runs on the
  // server (this grid is paged), word by word over every column shown.
  function uiOn() { return document.body.classList.contains("cbm-ui-grids") && window.CBMGrid && CBMGrid.filterChips; }
  function uiNoun() {
    return { companies: "company|companies", contacts: "contact|contacts", mentors: "mentor|mentors",
             partners: "partner|partners" }[KIND] || "record|records";
  }
  function uiFilterLabel(key, v) {
    var f = (state.session.filters || []).filter(function (x) { return x.key === key; })[0];
    var label = f ? f.label : key;
    if (typeof v === "boolean") return label + ": " + (v ? "Yes" : "No");
    return label + ": " + (Array.isArray(v) ? v.join(", ") : v);
  }
  function uiActive() {
    return Object.keys(state.applied).filter(function (k) {
      var v = state.applied[k]; return !(v == null || v === "" || (Array.isArray(v) && !v.length));
    });
  }
  function uiSaveFilters() { if (grid && grid.saveFilters) grid.saveFilters(state.applied); }
  function uiChips() {
    var host = $("uiChips");
    if (!host) return;
    var items = uiActive().map(function (k) {
      return { key: k, label: uiFilterLabel(k, state.applied[k]), el: document.querySelector('#filterBar select[data-key="' + k + '"]') };
    });
    CBMGrid.filterChips(host, items, function (k) {
      delete state.applied[k]; uiSaveFilters(); renderFilters(); state.page = 1; loadRecords();
    }, function () {
      state.applied = {}; uiSaveFilters(); renderFilters(); state.page = 1; loadRecords();
    });
  }
  function uiAfterRender(from, to) {
    var words = CBMGrid.queryWords(state.q || "");
    if (words.length) Array.prototype.forEach.call($("gridBody").rows, function (tr) { CBMGrid.highlightRow(tr, words); });
    uiChips();
    var noun = uiNoun(), all = typeof state.allTotal === "number" ? state.allTotal : state.total;
    var count = CBMGrid.countText(state.total, Math.max(all, state.total), noun);
    var pages = Math.ceil(state.total / state.pageSize);
    $("pageInfo").textContent = count + (pages > 1 ? " · showing " + from + "–" + to : "");
    if (!state.total) uiEmpty();
  }
  // UI-29: what was searched, with the ways out.
  function uiEmpty() {
    var q = (state.q || "").trim(), active = uiActive();
    var row = el("tr"), td = el("td");
    td.colSpan = Math.max(1, state.columns.length);
    td.className = "dir__emptyrow";
    var nouns = uiNoun().split("|")[1];
    if (!q && !active.length) { td.textContent = "No " + nouns + " yet."; }
    else {
      td.appendChild(document.createTextNode("No " + nouns + " match" + (q ? " \u201c" + q + "\u201d" : "") +
        (active.length ? (q ? " with " : " ") + active.map(function (k) { return uiFilterLabel(k, state.applied[k]); }).join(" and ") : "") + ". "));
      if (q) {
        var cs = el("button", "cbm-button cbm-button--secondary dir__sm", "Clear search"); cs.type = "button";
        cs.addEventListener("click", function () { $("search").value = ""; state.q = ""; state.page = 1; loadRecords(); });
        td.appendChild(cs);
      }
      if (active.length) {
        var cf = el("button", "cbm-button cbm-button--secondary dir__sm", "Clear filters"); cf.type = "button";
        cf.addEventListener("click", function () { state.applied = {}; uiSaveFilters(); renderFilters(); state.page = 1; loadRecords(); });
        td.appendChild(cf);
      }
    }
    row.setAttribute("data-cbm-norow", "");
    row.appendChild(td); $("gridBody").appendChild(row);
    $("pageInfo").textContent = "";
  }
  function uiSetup() {
    if (!uiOn()) return;
    var search = $("search");
    search.value = ""; state.q = "";
    search.placeholder = "Search every column";
    var clear = el("button", "cbm-button cbm-button--secondary dir__sm", "Clear"); clear.type = "button"; clear.id = "uiSearchClear";
    clear.addEventListener("click", function () { search.value = ""; state.q = ""; state.page = 1; loadRecords(); search.focus(); });
    search.insertAdjacentElement("afterend", clear);
    // Clear filters, beside the filters (UI-31 revision 0.34: no chips).
    var chips = el("span"); chips.id = "uiChips";
    var fb = $("filterBar");
    if (fb) fb.insertAdjacentElement("afterend", chips);
  }

  // The Contact id a row's name click opens the View Contact page for: the row
  // itself on the contacts kind; null = no contact page (mentors get the rich
  // mentor profile page instead, handled inline in renderGrid).
  function contactPageId(r) {
    if (state.session && state.session.contactPage) return r.id;
    return null;
  }

  function selectRow(id) {
    state.selectedId = id;
    $("gridBody").querySelectorAll("tr").forEach(function (tr) { tr.classList.toggle("is-selected", tr.dataset.id === id); });
    renderPreview(id);
  }

  var toldOneColumn = false;
  async function loadRecords() {
    var params = new URLSearchParams({ q: state.q, page: String(state.page), pageSize: String(state.pageSize) });
    if (uiOn()) params.set("words", "1");
    if (state.sort) params.set("sort", state.sort);
    if (Object.keys(state.applied).length) params.set("filters", JSON.stringify(state.applied));
    var req = api("/records?" + params.toString());
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("grid").parentElement, req);
    try {
      var data = await req;
      state.columns = data.columns; state.rows = data.rows;
      state.total = data.total; state.hasMore = data.hasMore; state.allTotal = data.allTotal;
      renderGrid();
      // A CRM without the sorted-list endpoint sorted by the first column
      // only: say so once, and show the sort that was used.
      if (data.multiSort === false && !toldOneColumn) {
        notify("This CRM sorts the directory by one column at a time, so only the first column you chose was used.");
        toldOneColumn = true;
      }
      // The heading shows the order the server used (a column it could not
      // sort is dropped).
      if (grid && typeof data.sort === "string" && data.sort !== state.sort) {
        state.sort = data.sort;
        grid.setSort(sortKeys(state.sort), true);
      }
    } catch (e) { if (e.status === 401) return fail(e); notify(e.message); }
  }

  // ---- preview pane -------------------------------------------------------
  async function getDetail(id) {
    if (state.detailCache[id]) return state.detailCache[id];
    var d = await api("/records/" + id);
    state.detailCache[id] = d; return d;
  }

  var panelsInto = R.panelsInto;

  async function renderPreview(id) {
    var pane = $("preview");
    pane.innerHTML = "";
    pane.appendChild(el("p", "dir__preview-empty", "Loading…"));
    try {
      var d = await getDetail(id);
      pane.innerHTML = "";
      pane.appendChild(el("h2", null, d.name || "(no name)"));
      panelsInto(pane, d.panels);
    } catch (e) { pane.innerHTML = ""; pane.appendChild(el("p", "dir__restricted", e.message)); }
  }

  // ---- detail pop-up (view + edit) ---------------------------------------
  var editing = null;   // { id, snapshot: {name:value}, fields: [{name,type,options,getVal}] }

  function openModal() { show($("modal")); }
  function closeModal() { hide($("modal")); editing = null; hide($("modalFoot")); }

  function contactsInto(container, contacts) {
    if (!contacts || !contacts.length) return;
    var block = el("div", "dir__panel");
    block.appendChild(el("h3", null, "Company Contacts"));
    var table = el("table", "dir__contacts");
    var thead = el("thead"); var htr = el("tr");
    [["name", "Name"], ["phone", "Phone"], ["email", "Email"]].forEach(function (h) {
      var th = el("th", null, h[1]); th.setAttribute("data-col", h[0]); htr.appendChild(th);
    });
    thead.appendChild(htr); table.appendChild(thead);
    var tbody = el("tbody");
    contacts.forEach(function (c) {
      var tr = el("tr");
      var nameTd = el("td");
      var a = el("a", null, c.name || "(no name)"); a.href = "#";
      a.addEventListener("click", function (ev) { ev.preventDefault(); openContactPeek(c.id); });
      nameTd.appendChild(a); tr.appendChild(nameTd);
      var phoneTd = el("td"); renderValue(phoneTd, "phone", c.phone); tr.appendChild(phoneTd);
      var emailTd = el("td"); renderValue(emailTd, "email", c.email); tr.appendChild(emailTd);
      tbody.appendChild(tr);
    });
    table.appendChild(tbody); block.appendChild(table); container.appendChild(block);
    // Every row is here, so the shared grid sorts them in place.
    if (window.CBMGrid) CBMGrid.enhance(table, { key: "directory.companyContacts" });
  }

  async function openView(id) {
    try {
      var d = await getDetail(id);
      $("modalTitle").textContent = d.name || "(no name)";
      var body = $("modalBody"); body.innerHTML = "";
      panelsInto(body, d.panels);
      contactsInto(body, d.contacts);
      editing = null; hide($("modalFoot"));
      var eb = $("modalEditBtn"); eb.textContent = "Edit"; show(eb);
      eb.onclick = function () { openEdit(id); };
      openModal();
    } catch (e) { notify(e.message); }
  }

  async function openContactPeek(contactId) {
    var body = $("peekBody"); body.innerHTML = "";
    $("peekTitle").textContent = "Loading…";
    show($("peekModal"));
    try {
      var d = await api("/contactdetail/" + contactId);
      $("peekTitle").textContent = d.name || "Contact";
      panelsInto(body, d.panels);
      if (!body.children.length) body.appendChild(el("p", "dir__restricted", "No details to show."));
    } catch (e) { $("peekTitle").textContent = "Contact"; body.appendChild(el("p", "dir__restricted", e.message)); }
  }

  function fieldInput(f) {
    var wrap = el("div", "dir__field");
    if (f.type === "longtext" || f.type === "html") wrap.classList.add("dir__field--wide");
    var lab = el("label", null, f.label); wrap.appendChild(lab);
    var getVal, ctrl, richt = null;
    var opts = f.options || null;
    if (f.type === "array" && opts) {
      var grid = el("div", "dir__checkgrid");
      var cur = Array.isArray(f.value) ? f.value.slice() : [];
      opts.forEach(function (o) {
        var l = el("label"); var cb = el("input"); cb.type = "checkbox"; cb.value = o; cb.checked = cur.indexOf(o) >= 0;
        cb.addEventListener("change", markChanged); l.appendChild(cb); l.appendChild(document.createTextNode(o)); grid.appendChild(l);
      });
      wrap.appendChild(grid);
      getVal = function () { return Array.prototype.slice.call(grid.querySelectorAll("input:checked")).map(function (c) { return c.value; }); };
    } else if (opts) {  // single enum
      ctrl = el("select");
      ctrl.appendChild(el("option", null, "—")).value = "";
      opts.forEach(function (o) { var op = el("option", null, o); op.value = o; if (f.value === o) op.selected = true; ctrl.appendChild(op); });
      if (opts.indexOf(f.value) < 0 && f.value) { var ex = el("option", null, f.value + " (current)"); ex.value = f.value; ex.selected = true; ctrl.insertBefore(ex, ctrl.children[1]); }
      ctrl.addEventListener("change", markChanged); wrap.appendChild(ctrl);
      getVal = function () { return ctrl.value; };
    } else if (f.type === "bool") {
      ctrl = el("input"); ctrl.type = "checkbox"; ctrl.checked = !!f.value; ctrl.addEventListener("change", markChanged);
      lab.insertBefore(ctrl, lab.firstChild); lab.insertBefore(document.createTextNode(" "), ctrl.nextSibling);
      getVal = function () { return ctrl.checked; };
    } else if (f.type === "html") {
      var holder = el("div"); wrap.appendChild(holder);
      richt = (window.CBMRichText && window.CBMRichText.create) ? window.CBMRichText.create(f.value || "", { onInput: markChanged }) : null;
      if (richt) { holder.appendChild(richt); getVal = function () { return richt._cbmRichText.getValue(); }; }
      else { ctrl = el("textarea"); ctrl.value = f.value || ""; ctrl.addEventListener("input", markChanged); wrap.appendChild(ctrl); getVal = function () { return ctrl.value; }; }
    } else if (f.type === "longtext") {
      ctrl = el("textarea"); ctrl.value = f.value || ""; ctrl.addEventListener("input", markChanged); wrap.appendChild(ctrl);
      getVal = function () { return ctrl.value; };
    } else {
      ctrl = el("input"); ctrl.type = f.type === "int" ? "number" : (f.type === "date" ? "date" : (f.type === "datetime" ? "datetime-local" : "text"));
      ctrl.value = f.value == null ? "" : (f.type === "datetime" ? String(f.value).replace(" ", "T").slice(0, 16) : (f.type === "date" ? String(f.value).slice(0, 10) : f.value));
      ctrl.addEventListener("input", markChanged); wrap.appendChild(ctrl);
      getVal = function () { var v = ctrl.value; return f.type === "int" ? (v === "" ? null : Number(v)) : v; };
    }
    return { wrap: wrap, name: f.key, type: f.type, getVal: getVal };
  }

  function sameVal(a, b) {
    if (Array.isArray(a) || Array.isArray(b)) { a = a || []; b = b || []; return a.length === b.length && a.every(function (x) { return b.indexOf(x) >= 0; }); }
    if (a == null) a = ""; if (b == null) b = "";
    return String(a) === String(b);
  }

  function markChanged() {
    if (!editing) return;
    var changed = 0;
    editing.fields.forEach(function (f) {
      var now = f.getVal();
      var was = editing.snapshot[f.name];
      var dirty = !sameVal(now, was);
      f.control.wrap.classList.toggle("is-changed", dirty);
      if (dirty) changed++;
    });
    $("saveInfo").textContent = changed ? (changed + (changed === 1 ? " field changed" : " fields changed")) : "No changes yet";
  }

  async function openEdit(id) {
    var d;
    try { d = await getDetail(id); } catch (e) { return notify(e.message); }
    // Mentors (and any handoff kind) edit in their own tool — own record only.
    if (d.editHandoff) {
      if (d.isOwn) { openWindow(d.editHandoff, "cbm-mentorprofile"); closeModal(); }
      else notify("You can only edit your own profile here. Open the CRM to edit other mentors, or ask {{abbr}} staff.");
      return;
    }
    if (!d.editable) { notify("You can only edit records you own — ask {{abbr}} staff if you need access."); return; }

    $("modalTitle").textContent = d.name || "(no name)";
    var body = $("modalBody"); body.innerHTML = "";
    editing = { id: id, snapshot: {}, fields: [] };
    function registerField(grid, f) {
      var ctl = fieldInput(f);
      ctl.control = ctl;   // self-ref used by markChanged toggling
      grid.appendChild(ctl.wrap);
      editing.snapshot[f.key] = f.value == null ? (f.type === "array" ? [] : "") : f.value;
      editing.fields.push({ name: f.key, type: f.type, getVal: ctl.getVal, control: ctl });
      return ctl;
    }
    // Paste a whole address into the Street sub-field and it splits across the
    // rest. Sub-field keys are matched by SUFFIX, never by exact name — the
    // prefix comes from the CRM layout and varies by entity (address,
    // billingAddress, shippingAddress).
    function wireAddressPaste(subFields, ctls) {
      if (!window.CBMAddress) return;
      var els = {};
      subFields.forEach(function (sf, i) {
        var m = /(Street|City|State|PostalCode|Country)$/.exec(String(sf.key || ""));
        var input = ctls[i] && ctls[i].wrap.querySelector("input, select, textarea");
        if (m && input) els[m[1]] = input;
      });
      if (!els.Street) return;
      window.CBMAddress.attach({
        line1: els.Street, city: els.City, state: els.State,
        postalCode: els.PostalCode, country: els.Country,
      });
    }
    d.panels.forEach(function (p) {
      // An address field is editable via its sub-fields (Street/City/…).
      var editable = p.fields.filter(function (f) {
        return f.editable && (f.type !== "address" || (f.subFields && f.subFields.length));
      });
      if (!editable.length) return;
      var panel = el("div", "dir__form-panel");
      if (p.title) panel.appendChild(el("h3", null, p.title));
      var grid = el("div", "dir__form-grid");
      editable.forEach(function (f) {
        if (f.type === "address") {
          var ctls = f.subFields.map(function (sf) { return registerField(grid, sf); });
          wireAddressPaste(f.subFields, ctls);
        }
        else { registerField(grid, f); }
      });
      panel.appendChild(grid); body.appendChild(panel);
    });
    hide($("modalEditBtn"));
    show($("modalFoot"));
    $("saveInfo").textContent = "No changes yet"; $("modalSaveBtn").disabled = false;
    openModal();
  }

  async function saveEdit() {
    if (!editing) return;
    var changes = {};
    editing.fields.forEach(function (f) {
      var now = f.getVal();
      if (!sameVal(now, editing.snapshot[f.name])) changes[f.name] = now;
    });
    // Never disabled (house rule): a Save with nothing changed says so.
    if (!Object.keys(changes).length) { $("saveInfo").textContent = "Nothing has changed yet — edit a field, then save."; return; }
    $("modalSaveBtn").disabled = true; $("saveInfo").textContent = "Saving…";
    try {
      await api("/records/" + editing.id, { method: "PUT", body: JSON.stringify({ changes: changes }) });
      delete state.detailCache[editing.id];
      var id = editing.id; closeModal();
      notify("Saved.");
      loadRecords();                    // refresh grid values
      if (state.selectedId === id) renderPreview(id);
    } catch (e) { $("saveInfo").textContent = e.message; $("modalSaveBtn").disabled = false; }
  }

  // ---- tab de-duplication (workspace windowing) ---------------------------
  function openWindow(url, name) {
    var w = window.open(url, name);
    try { if (w) w.focus(); } catch (e) {}
    return w;
  }

  // ---- filters ------------------------------------------------------------
  // One drop-down list per filter, as in Available Mentors (Doug, 12-06-26,
  // option A). The first entry shows every record; choosing a value filters
  // the grid at once, on the server (the grid is paged).
  function renderFilters() {
    var bar = $("filterBar"); bar.innerHTML = "";
    (state.session.filters || []).forEach(function (f) {
      var sel = el("select", "dir__filter");
      sel.dataset.key = f.key;
      sel.setAttribute("aria-label", f.label);
      sel.appendChild(new Option(f.allLabel || ("All: " + f.label), ""));
      if (f.type === "bool") {
        sel.appendChild(new Option(f.label + ": Yes", "yes"));
        sel.appendChild(new Option(f.label + ": No", "no"));
        var b = state.applied[f.key];
        sel.value = b === true ? "yes" : (b === false ? "no" : "");
      } else {
        f.options.forEach(function (o) { sel.appendChild(new Option(o, o)); });
        var cur = state.applied[f.key];
        sel.value = Array.isArray(cur) ? (cur[0] || "") : (cur || "");
      }
      sel.addEventListener("change", function () {
        var v = sel.value;
        if (!v) delete state.applied[f.key];
        else if (f.type === "bool") state.applied[f.key] = (v === "yes");
        else state.applied[f.key] = [v];
        if (uiOn()) uiSaveFilters();
        state.page = 1; loadRecords();
      });
      bar.appendChild(sel);
    });
  }

  // ---- splitter -----------------------------------------------------------
  function initSplitter() {
    var split = $("split"), preview = $("preview");
    split.addEventListener("mousedown", function (e) {
      e.preventDefault();
      var startX = e.pageX, startW = preview.offsetWidth;
      function mv(ev) { preview.style.flexBasis = Math.max(180, startW - (ev.pageX - startX)) + "px"; }
      function up() { document.removeEventListener("mousemove", mv); document.removeEventListener("mouseup", up); }
      document.addEventListener("mousemove", mv); document.addEventListener("mouseup", up);
    });
  }

  // ---- wiring -------------------------------------------------------------
  function wire() {
    var t = null;
    $("search").addEventListener("input", function () { clearTimeout(t); t = setTimeout(function () { state.q = $("search").value.trim(); state.page = 1; loadRecords(); }, 300); });
    $("viewBtn").addEventListener("click", function () { if (state.selectedId) openView(state.selectedId); else notify("Select a record first, then click View."); });
    $("editBtn").addEventListener("click", function () { if (state.selectedId) openEdit(state.selectedId); else notify("Select a record first, then click Edit."); });
    // Never disabled (house rule): a click with nowhere to go says why.
    $("prevBtn").addEventListener("click", function () { if (state.page > 1) { state.page--; loadRecords(); } else notify("This is the first page."); });
    $("nextBtn").addEventListener("click", function () { if (state.hasMore) { state.page++; loadRecords(); } else notify("This is the last page."); });
    $("modalClose").addEventListener("click", closeModal);
    $("modalCancelBtn").addEventListener("click", closeModal);
    $("modalSaveBtn").addEventListener("click", saveEdit);
    $("modal").addEventListener("click", function (e) { if (e.target === $("modal")) closeModal(); });
    $("peekClose").addEventListener("click", function () { hide($("peekModal")); });
    $("peekModal").addEventListener("click", function (e) { if (e.target === $("peekModal")) hide($("peekModal")); });
    document.addEventListener("keydown", function (e) {
      if (e.key !== "Escape") return;
      if (!$("peekModal").hidden) hide($("peekModal"));   // close the nested one first
      else if (!$("modal").hidden) closeModal();
    });
    $("logoutBtn").addEventListener("click", async function () { try { await api("/logout", { method: "POST" }); } catch (e) {} location.href = "/"; });
    initSplitter();
  }

  (async function init() {
    try { if (window.CBMQuickMail) window.CBMQuickMail.apiBase = API; } catch (e) {}
    try {
      var s = await api("/session");
      state.session = s;
      document.title = "{{abbr}} — " + s.title;
      $("title").textContent = s.title;
      $("whoName").textContent = s.name || s.userName;
      show($("mainView"));
      wire();
      uiSetup();
      renderFilters();
      fitGrid();            // before the first load, so a remembered sort is used
      await loadRecords();
    } catch (e) { fail(e); }
  })();
})();
