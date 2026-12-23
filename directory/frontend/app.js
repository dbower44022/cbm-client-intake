/* Workspace Directory — one shared frontend for all four kinds. Derives its
   kind (companies / contacts / mentors / partners) and API base from its own
   URL. Grid (the shared toolbar and filter panel, UI-31) + preview pane +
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
    pageSize: 100, pages: 0, total: 0, allTotal: null,
    sort: "", detailCache: {},
  };
  var grid = null;          // the shared grid (frontend/shared/grid.js)
  var headSig = "";         // the columns the heading row was built for
  var loadSeq = 0;          // a later read replaces an earlier one, never the reverse
  var scroller = null;      // further rows as the member scrolls (UI-22)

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
  // The CRM searches, filters, sorts and counts; the list loads a batch of
  // rows, then further batches as the member scrolls (UI-22). The shared grid
  // holds the sort keys and the server sorts (several columns where the CRM
  // has its sorted-list endpoint, else the first). prds/shared-grid-plan.md § 12.
  function sortKeys(sort) {
    return String(sort || "").split(",").filter(Boolean).map(function (p) {
      var kv = p.split(":"); return { col: kv[0], dir: kv[1] === "desc" ? "desc" : "asc" };
    });
  }

  // --- the grid's toolbar and filters (UI-31; prds/grid-standard-plan.md) ------
  // The toolbar, the one filter panel, the label, the count, the search and
  // nothing-found are the shared ones (/shared/gridbar.js). This page
  // declares its filters here, from the fields the session names
  // (directory/config.py, resolved against the CRM), and writes no filter
  // control of its own. A field with several values on one record takes
  // several values; so does a field with one value (#139; one value while
  // the setting FILTER_SEVERAL is off): a record whose value is any of those
  // ticked passes. A Yes or No field keeps one value. How each is drawn is
  // the shared toolbar's business (UI-31). The server already reads each
  // filter as a list (directory/service.py `_where`: "in"), and dirApplied
  // sends one text or several as a list alike.
  var NOUNS = { companies: "company|companies", contacts: "contact|contacts", mentors: "mentor|mentors",
                partners: "partner|partners" };
  function dirFilters() {
    return (state.session.filters || []).map(function (f) {
      if (f.type === "bool") {
        // A Yes or No field is never blank in the CRM: no "Not set".
        return { key: f.key, label: f.label, kind: "one", why: "yes-no", param: f.key, notSet: false,
                 options: [{ value: "yes", label: "Yes" }, { value: "no", label: "No" }] };
      }
      if (f.type === "multi") {
        return { key: f.key, label: f.label, kind: "several", options: f.options, param: f.key };
      }
      return { key: f.key, label: f.label, kind: "several", was: "one", options: f.options, param: f.key };
    });
  }
  // The filters that are on, in the one value the server reads: a list of
  // the values chosen, or true / false for a Yes or No field.
  function dirApplied() {
    var on = grid.bar.params(), out = {};
    (state.session.filters || []).forEach(function (f) {
      var v = on[f.key];
      if (v == null) return;
      out[f.key] = f.type === "bool" ? v === "yes" : [].concat(v);
    });
    return out;
  }
  function dirQuery(page) {
    var params = new URLSearchParams({ q: grid.bar.view().search, page: String(page), pageSize: String(state.pageSize), words: "1" });
    if (state.sort) params.set("sort", state.sort);
    var applied = dirApplied();
    if (Object.keys(applied).length) params.set("filters", JSON.stringify(applied));
    return "/records?" + params.toString();
  }
  // "Not set" (#137, ruling FC4): each list filter offers it while some record
  // of the directory has no value for that field. The server answers: one
  // read of the list per filter, narrowed to the blank records, for its
  // count. The shared toolbar asks only while the two forms are switched on.
  function dirBlanks() {
    (state.session.filters || []).forEach(function (f) {
      if (f.type === "bool") return;
      grid.bar.askNotSet(f.key, function (blank) {
        var applied = {}; applied[f.key] = [blank];
        var params = new URLSearchParams({ page: "1", pageSize: "1", filters: JSON.stringify(applied) });
        return api("/records?" + params.toString()).then(function (d) { return d.total || 0; });
      });
    });
  }
  function setupGrid() {
    var nouns = (NOUNS[KIND] || "record|records").split("|")[1];
    grid = CBMGrid.enhance($("grid"), {
      key: "directory." + KIND,
      onSort: function (keys) { state.sort = CBMGrid.sortParam(keys); loadRecords(); },
      toolbar: {
        host: $("dirBar"), noun: NOUNS[KIND] || "record|records", server: true, filters: dirFilters(),
        actions: $("dirActions"), empty: "No " + nouns + " yet.",
        onChange: function () { loadRecords(); },
      },
    });
    scroller = CBMGridBar.scrollLoad($("grid"), loadMore);
    // The member's remembered sort and filters are in place before the first read.
    return grid.bar.ready.then(function () { state.sort = grid.sortParam(); });
  }
  // After a read: the count against the whole list, the search's words
  // highlighted, nothing found in the grid's place.
  function dirDrawn() {
    grid.bar.drawn({ shown: state.total, total: typeof state.allTotal === "number" ? Math.max(state.allTotal, state.total) : null,
                     tbody: $("gridBody"), none: state.message });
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

  function rowFor(r) {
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
    return row;
  }

  function renderGrid() {
    var body = $("gridBody");
    body.innerHTML = "";
    renderHead();
    state.rows.forEach(function (r) { body.appendChild(rowFor(r)); });
    grid.refresh();
    dirDrawn();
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
  // A new read (a search, a filter, a sort, Refresh): the first batch, from the top.
  async function loadRecords() {
    var seq = ++loadSeq;
    var req = api(dirQuery(1));
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("grid").parentElement, req);
    try {
      var data = await req;
      if (seq !== loadSeq) return;         // the list was asked for again meanwhile
      state.columns = data.columns; state.rows = data.rows;
      state.total = data.total; state.allTotal = data.allTotal; state.pages = 1;
      state.message = data.message || "";
      $("grid").parentElement.scrollTop = 0;
      renderGrid();
      scroller.reset();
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
  // Further rows as the member nears the end of the list (UI-22): the next
  // batch of the same query, added under the rows already shown.
  async function loadMore() {
    if (!state.rows.length || state.rows.length >= state.total) return false;
    var seq = loadSeq;
    try {
      var data = await api(dirQuery(state.pages + 1));
      if (seq !== loadSeq) return false;
      state.pages += 1;
      var have = {};
      state.rows.forEach(function (r) { have[r.id] = true; });
      var more = (data.rows || []).filter(function (r) { return !have[r.id]; });
      state.rows = state.rows.concat(more);
      if (typeof data.total === "number") state.total = data.total;
      var body = $("gridBody");
      more.forEach(function (r) { body.appendChild(rowFor(r)); });
      grid.refresh();
      dirDrawn();
      return (data.rows || []).length > 0 && data.hasMore === true;
    } catch (e) { if (e.status === 401) { fail(e); return false; } notify(e.message); return false; }
  }
  // After an edit: the one row again, in its place, so the member stays
  // where they were in the list.
  async function reloadRow(id) {
    var at = -1;
    state.rows.forEach(function (r, i) { if (r.id === id) at = i; });
    if (at < 0) return loadRecords();
    var seq = loadSeq;
    try {
      var data = await api(dirQuery(Math.floor(at / state.pageSize) + 1));
      if (seq !== loadSeq) return;
      var fresh = (data.rows || []).filter(function (r) { return r.id === id; })[0];
      var tr = $("gridBody").querySelector('tr[data-id="' + String(id).replace(/"/g, "") + '"]');
      if (!fresh || !tr) return loadRecords();     // it moved or left the list: read again
      state.rows[at] = fresh;
      tr.replaceWith(rowFor(fresh));
      grid.refresh();
      dirDrawn();
    } catch (e) { notify(e.message); }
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
    // Every row is here, so the shared grid sorts them in place; its toolbar
    // (UI-31) says how many there are.
    var cg = CBMGrid.enhance(table, { key: "directory.companyContacts",
      toolbar: { noun: "contact|contacts", search: false } });
    cg.bar.drawn({ shown: contacts.length, total: contacts.length });
  }

  // ---- A contact's lists (#136, task 8; CONTACT_DETAILS) --------------------
  // A contact's emails, phones, postal addresses and companies, in a pop-up
  // of their own drawn by the shared piece /shared/contact-details.js: the
  // same lists and actions as on every other screen that edits a contact.
  // The piece and its stylesheet load the first time they are needed.
  var contactDetailsPiece = null;
  function loadContactDetailsPiece() {
    if (window.CBMContactDetails) return Promise.resolve();
    if (contactDetailsPiece) return contactDetailsPiece;
    contactDetailsPiece = new Promise(function (resolve, reject) {
      var css = document.createElement("link"); css.rel = "stylesheet"; css.href = "/shared/contact-details.css";
      document.head.appendChild(css);
      var js = document.createElement("script"); js.src = "/shared/contact-details.js";
      js.onload = function () { resolve(); };
      js.onerror = function () { contactDetailsPiece = null; reject(new Error("not loaded")); };
      document.head.appendChild(js);
    });
    return contactDetailsPiece;
  }
  // The View pop-up closes first (one pop-up at a time, UI-18) and opens
  // again, with the record read afresh, when the lists are closed.
  function openContactLists(id, name) {
    var base = "/contacts/" + encodeURIComponent(id) + "/details";
    closeModal();
    loadContactDetailsPiece().then(function () {
      window.CBMContactDetails.open({
        title: "Contact details of " + (name || "this contact"),
        contactName: name || "",
        request: function (method, path, body) {
          return api(base + (path || ""), { method: method, body: body ? JSON.stringify(body) : undefined });
        },
        companies: function (text) {
          return api(base + "/companies?q=" + encodeURIComponent(text)).then(function (r) { return (r && r.companies) || []; });
        },
        // Ending a company asks about that company's records (task 5's rule).
        companyRecords: function (row) { return api(base + "/" + encodeURIComponent(row.id) + "/records"); },
        signIn: function () { location.href = "/?next=" + encodeURIComponent(location.pathname); },
        onClose: function (changed) {
          if (changed) {
            delete state.detailCache[id];
            reloadRow(id);
            if (state.selectedId === id) renderPreview(id);
          }
          openView(id);
        },
      });
    }, function () {
      notify("This contact's emails, phones, postal addresses and companies could not load. Reload the page and try again.");
    });
  }
  function contactListsButton(d, id) {
    var old = document.getElementById("modalListsBtn");
    if (old) old.remove();
    if (!d.contactLists) return;
    var b = el("button", "cbm-button cbm-button--secondary dir__sm", "Change contact details");
    b.type = "button"; b.id = "modalListsBtn";
    b.addEventListener("click", function () { openContactLists(id, d.name); });
    var eb = $("modalEditBtn");
    eb.parentNode.insertBefore(b, eb.nextSibling);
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
      contactListsButton(d, id);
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
    var lb = document.getElementById("modalListsBtn");
    if (lb) lb.remove();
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
      reloadRow(id);                    // refresh the row's values, in place
      if (state.selectedId === id) renderPreview(id);
    } catch (e) { $("saveInfo").textContent = e.message; $("modalSaveBtn").disabled = false; }
  }

  // ---- tab de-duplication (workspace windowing) ---------------------------
  function openWindow(url, name) {
    var w = window.open(url, name);
    try { if (w) w.focus(); } catch (e) {}
    return w;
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
    $("viewBtn").addEventListener("click", function () { if (state.selectedId) openView(state.selectedId); else notify("Select a record first, then click View."); });
    $("editBtn").addEventListener("click", function () { if (state.selectedId) openEdit(state.selectedId); else notify("Select a record first, then click Edit."); });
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
      await setupGrid();    // before the first read, so the remembered sort and filters are used
      await loadRecords();
      dirBlanks();
    } catch (e) { fail(e); }
  })();
})();
