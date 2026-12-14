/* Mentor assignment dashboard — vanilla JS, no build step.
 *
 * Flow: check session -> dashboard (sign-in happens once at the portal `/`;
 * unauthenticated visits are sent there and come back after login). The
 * dashboard lists Submitted engagements, each with a dropdown of eligible
 * mentors; choosing one and confirming POSTs the assignment, which the server
 * performs as the logged-in EspoCRM user.
 */
(function () {
  "use strict";

  var API = "/assignments/api";
  var mentors = [];
  var selectedStatuses = [];   // engagementStatus values currently filtered to
  var statusFilterBuilt = false;
  // Whether CEngagement.description is a wysiwyg field on the live CRM — the
  // server feature-detects it per load (see live_wysiwyg_fields). Off = the
  // Notes column keeps its plain textarea, exactly as before.
  var notesRich = false;

  // --- tiny DOM helpers ---
  function $(id) { return document.getElementById(id); }
  function show(el) { el.hidden = false; }
  function hide(el) { el.hidden = true; }

  async function api(path, opts) {
    opts = opts || {};
    opts.headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
    opts.credentials = "same-origin";
    // Timeout-wrapped (CBMBusy.fetch): a hung request ends in a readable
    // message instead of silence. Falls back to plain fetch if busy.js
    // somehow did not load.
    var resp = await (window.CBMBusy && CBMBusy.fetch
      ? CBMBusy.fetch(API + path, opts, opts.timeoutMs)
      : fetch(API + path, opts));
    var data = null;
    try { data = await resp.json(); } catch (e) { /* no body */ }
    if (!resp.ok) {
      var msg = (data && (data.detail || data.message)) || ("Request failed (" + resp.status + ")");
      var err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  // --- inline images (the session tools' pattern) ---
  // Stored HTML references an image the EspoCRM-native way —
  // <img src="?entryPoint=attachment&amp;id=X"> — so the CRM UI renders it and
  // EspoCRM's saver binds the attachment to the engagement. The browser can't
  // reach the CRM, so display rewrites the reference to the app's streaming
  // proxy; saves rewrite it back to the stored form.
  function inlineImgToDisplay(html) {
    return String(html == null ? "" : html).replace(
      /\?entryPoint=attachment&(?:amp;)?id=([A-Za-z0-9_-]+)/g,
      API + "/attachments/$1"
    );
  }
  var _PROXY_RE = new RegExp(
    (API + "/attachments/").replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "([A-Za-z0-9_-]+)", "g"
  );
  function inlineImgToStored(html) {
    return String(html == null ? "" : html).replace(
      _PROXY_RE, "?entryPoint=attachment&amp;id=$1"
    );
  }
  async function uploadInlineImage(dataUri, field) {
    var m = /^data:([^;,]+);base64,(.+)$/.exec(dataUri || "");
    if (!m) return null;
    var r = await api("/inlineimages", {
      method: "POST",
      body: JSON.stringify({
        filename: "pasted-image", contentType: m[1], dataBase64: m[2],
        field: field || "description",
      }),
    });
    return API + "/attachments/" + r.id;
  }

  // A value stored before the field went rich is plain text — handing it to
  // an HTML editor as-is would collapse its line breaks, so it is escaped and
  // <br>-joined on the way in. Anything already carrying markup passes through.
  function plainToHtml(s) {
    if (!s || /<[a-z][\s\S]*>/i.test(s)) return s || "";
    return String(s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/\r?\n/g, "<br>");
  }

  // --- views ---
  // Not signed in: hand off to the portal, which brings the user back here
  // after login (single sign-on — this app has no login form of its own).
  function showLogin() {
    location.href = "/?next=" + encodeURIComponent("/assignments/");
  }

  function showMessage(text) {
    hide($("dashView"));
    var m = $("msgView");
    $("msgText").textContent = text;
    show(m);
  }

  // On boot: 401 = not signed in (go sign in at the portal); 403 = signed in
  // but not entitled to this app (show the exact reason); anything else = the
  // server is down — say so.
  function bootFail(e) {
    if (e && e.status === 401) { showLogin(); return; }
    if (e && e.status === 403) { showMessage(e.message); return; }
    showMessage("The server isn't responding right now. Please try again in a moment.");
  }

  var historyEnabled = false;  // RECORD_HISTORY_TAB: the popup's History tab
  var historyPanel = null;
  var profileEnabled = false;  // INTAKE_SURVEY: the popup's Business profile tab
  var matchEnabled = false;    // MENTOR_MATCH: the popup's Mentor match tab
  function tabsEnabled() { return historyEnabled || profileEnabled || matchEnabled; }

  function showDashboard(user) {
    historyEnabled = !!user.historyEnabled && !!window.CBMHistory;
    profileEnabled = !!user.businessProfileEnabled;
    document.querySelector('#modalTabs [data-mtab="history"]').hidden = !historyEnabled;
    document.querySelector('#modalTabs [data-mtab="profile"]').hidden = !profileEnabled;
    matchEnabled = !!user.mentorMatchEnabled;
    document.querySelector('#modalTabs [data-mtab="match"]').hidden = !matchEnabled;
    hide($("msgView"));
    $("whoName").textContent = user.name || user.userName;
    show($("userChip"));
    show($("dashView"));
    loadData();
  }

  function notice(text, kind) {
    var n = $("notice");
    n.textContent = text;
    n.className = "assign__notice " + (kind === "error" ? "is-error" : "is-success");
    show(n);
    // Bring the confirmation into view — the user may have assigned from a row
    // far down the grid, leaving the notice off-screen at the top.
    n.scrollIntoView({ behavior: "smooth", block: "center" });
  }
  function clearNotice() { hide($("notice")); }

  $("logoutBtn").addEventListener("click", async function () {
    try { await api("/logout", { method: "POST" }); } catch (e) { /* ignore */ }
    location.href = "/";  // back to the portal sign-in
  });

  $("refreshBtn").addEventListener("click", loadData);

  // Close the status dropdown when clicking outside it (the selection is already
  // applied live on each change, so closing just dismisses the panel). Escape
  // closes it too.
  document.addEventListener("click", function (ev) {
    var details = $("statusFilter");
    if (details && details.open && !details.contains(ev.target)) {
      details.open = false;
    }
  });
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Escape") return;
    // The TOPMOST open modal — the mentor detail popup stacks above the
    // Available Mentors list, and later-in-DOM is higher in the stack.
    var openModals = document.querySelectorAll(".modal:not([hidden])");
    var openModal = openModals.length ? openModals[openModals.length - 1] : null;
    if (openModal) {
      if (openModal.id === "engModal") closeModal(); else hide(openModal);
      return;
    }
    var details = $("statusFilter");
    if (details && details.open) details.open = false;
  });

  // --- status filter ---
  function statusQuery() {
    return selectedStatuses
      .map(function (s) { return "status=" + encodeURIComponent(s); })
      .join("&");
  }

  function statusOptionBoxes() {
    return $("statusPanel").querySelectorAll("input[type=checkbox][data-status]");
  }

  function updateStatusSummary() {
    var s = $("statusSummary");
    var total = statusOptionBoxes().length;
    if (!selectedStatuses.length) s.textContent = "Status: none selected";
    else if (total && selectedStatuses.length === total) s.textContent = "Status: All";
    else if (selectedStatuses.length <= 2) s.textContent = "Status: " + selectedStatuses.join(", ");
    else s.textContent = "Status: " + selectedStatuses.length + " selected";
  }

  function syncStatusAllToggle() {
    var all = $("statusAllToggle");
    if (!all) return;
    var total = statusOptionBoxes().length;
    all.checked = total > 0 && selectedStatuses.length === total;
    all.indeterminate = selectedStatuses.length > 0 && selectedStatuses.length < total;
  }

  function buildStatusFilter(allStatuses) {
    var panel = $("statusPanel");
    panel.innerHTML = "";
    // "All" master toggle — one click to see engagements in every status.
    var allLabel = document.createElement("label");
    allLabel.className = "statusfilter__opt statusfilter__opt--all";
    var allCb = document.createElement("input");
    allCb.type = "checkbox";
    allCb.id = "statusAllToggle";
    allCb.addEventListener("change", onStatusAllChange);
    allLabel.appendChild(allCb);
    allLabel.appendChild(document.createTextNode(" All"));
    panel.appendChild(allLabel);
    allStatuses.forEach(function (st) {
      var label = document.createElement("label");
      label.className = "statusfilter__opt";
      var cb = document.createElement("input");
      cb.type = "checkbox";
      cb.value = st;
      cb.dataset.status = st;
      cb.checked = selectedStatuses.indexOf(st) >= 0;
      cb.addEventListener("change", onStatusChange);
      label.appendChild(cb);
      label.appendChild(document.createTextNode(" " + st));
      panel.appendChild(label);
    });
    statusFilterBuilt = true;
    syncStatusAllToggle();
    updateStatusSummary();
  }

  function onStatusAllChange() {
    var check = this.checked;
    Array.prototype.forEach.call(statusOptionBoxes(), function (c) { c.checked = check; });
    onStatusChange();
  }

  function onStatusChange() {
    var cbs = statusOptionBoxes();
    selectedStatuses = Array.prototype.filter.call(cbs, function (c) { return c.checked; })
      .map(function (c) { return c.value; });
    syncStatusAllToggle();
    updateStatusSummary();
    if (uiOn()) uiSaveStatuses();
    reloadEngagements();
  }

  // --- data + rendering ---
  async function fetchEngagements() {
    var qs = statusQuery();
    var eng = await busyOver($("tableWrap"), api("/engagements" + (qs ? "?" + qs : "")));
    notesRich = !!eng.notesRich;
    if (typeof eng.allTotal === "number") engAllTotal = eng.allTotal;
    return eng;
  }
  var engAllTotal = null;

  // --- UI-31 (UI_GRIDS): chips, a forgiving search over every column shown
  // with highlighting, a named count, memory, UI-29. ------------------------
  function uiOn() { return document.body.classList.contains("cbm-ui-grids") && window.CBMGrid && CBMGrid.filterChips; }
  function uiAllStatuses() { return Array.prototype.map.call(statusOptionBoxes(), function (c) { return c.value; }); }
  function uiStatusesFiltered() { var all = uiAllStatuses(); return all.length && selectedStatuses.length < all.length; }
  function uiSaveStatuses() { if (engGrid && engGrid.saveFilters) engGrid.saveFilters({ statuses: selectedStatuses.slice() }); }
  function uiSetStatuses(list) {
    selectedStatuses = list.slice();
    Array.prototype.forEach.call(statusOptionBoxes(), function (c) { c.checked = selectedStatuses.indexOf(c.value) >= 0; });
    syncStatusAllToggle(); updateStatusSummary(); uiSaveStatuses(); reloadEngagements();
  }
  var uiReady = false;
  function uiSetup() {
    if (uiReady || !uiOn()) return;
    uiReady = true;
    var search = $("engSearch");
    search.value = ""; engQuery = "";
    search.placeholder = "Search every column";
    var clear = document.createElement("button"); clear.type = "button";
    clear.className = "cbm-button cbm-button--secondary"; clear.id = "uiSearchClear"; clear.textContent = "Clear";
    clear.addEventListener("click", function () { search.value = ""; engQuery = ""; repaintEngagements(); search.focus(); });
    search.insertAdjacentElement("afterend", clear);
    // Clear filters, beside the status filter (UI-31 revision 0.34: no chips).
    var chips = document.createElement("span"); chips.id = "uiChips";
    $("statusFilter").insertAdjacentElement("afterend", chips);
    var count = document.createElement("p"); count.id = "uiCount"; count.className = "assign__count";
    document.querySelector(".assign__controls").insertAdjacentElement("afterend", count);
  }
  function uiChips() {
    var items = uiStatusesFiltered() ? [{ key: "status", label: "Status: " + selectedStatuses.join(", "), el: $("statusSummary") }] : [];
    CBMGrid.filterChips($("uiChips"), items, function () { uiSetStatuses(uiAllStatuses()); },
      function () { uiSetStatuses(uiAllStatuses()); });
  }
  function uiCount(seen) {
    var noun = "engagement|engagements";
    var all = typeof engAllTotal === "number" ? engAllTotal : engRows.length;
    $("uiCount").textContent = CBMGrid.countText(seen, all, noun);
  }

  async function loadData() {
    clearNotice();
    show($("loadingState"));
    hide($("engTable"));
    hide($("emptyState"));
    // Load each independently with a labeled error, so a failure tells the user
    // which part broke (mentors vs. engagements) instead of one generic message.
    try {
      var mres, eng;
      try { mres = await api("/mentors"); }
      catch (e) { if (e.status === 401) { showLogin(); return; } notice("Couldn't load mentors: " + e.message, "error"); return; }
      try { eng = await fetchEngagements(); }
      catch (e) { if (e.status === 401) { showLogin(); return; } notice("Couldn't load engagements: " + e.message, "error"); return; }
      mentors = mres.mentors || [];
      selectedStatuses = eng.selectedStatuses || selectedStatuses;
      buildStatusFilter(eng.allStatuses || []);
      renderTable(eng.engagements || []);
    } finally {
      hide($("loadingState"));
    }
  }

  async function reloadEngagements() {
    clearNotice();
    if (!selectedStatuses.length) {
      renderTable([]);
      notice("Select at least one status to view engagements.", "error");
      return;
    }
    show($("loadingState"));
    hide($("engTable"));
    hide($("emptyState"));
    try {
      var eng = await fetchEngagements();
      renderTable(eng.engagements || []);
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice(e.message, "error");
    } finally {
      hide($("loadingState"));
    }
  }

  // --- engagement grid sorting + search (client-side, like the mentors grid) ---
  var engRows = [];                     // last-loaded rows, in server order (newest first)
  var engQuery = "";                    // full-text search over the loaded rows

  // --- Declined assignments (Doug's ruling D5, 12-13-26) ---------------------
  // Who has declined each engagement, newest first: from the grid's rows
  // (declinedBy, no reasons) and from an opened engagement (with reasons).
  // A mark is for THAT engagement only, never for another.
  var declinesByEng = {};
  function declinesFor(engId) { return declinesByEng[engId] || []; }
  function declineOf(engId, mentorId) {
    if (!engId || !mentorId) return null;
    return declinesFor(engId).filter(function (d) { return d.mentorId === mentorId; })[0] || null;
  }
  function declinedMark(d) { return "Declined " + (formatDate(d.declinedAt) || ""); }
  function declinedSentence(mentorName, d) {
    return (mentorName || d.mentorName || "This mentor") + " declined this client on " +
      (formatDate(d.declinedAt) || "an earlier date") + ".";
  }
  function declinedWord(d) {
    var sp = document.createElement("span");
    sp.className = "mentor-declined";
    sp.textContent = declinedMark(d);
    return sp;
  }
  // The name a confirmation uses: the roster's own, never an option's label.
  function mentorNameById(id, fallback) {
    var m = mentors.concat(reviewMentors).filter(function (x) { return x.id === id; })[0];
    return (m && m.name) || fallback || "This mentor";
  }

  function renderTable(engagements) {
    engagements.forEach(function (e) { if (e.declinedBy) declinesByEng[e.id] = e.declinedBy; });
    engRows = engagements;
    repaintEngagements();
  }

  function engHaystack(e) {
    return [
      e.name, e.status, e.clientName, e.companyName, e.contactName, e.mentorName, e.notes,
      (e.createdAt || "").slice(0, 10), (e.assignedDate || "").slice(0, 10),
      (e.lastContactDate || "").slice(0, 10),
    ].join(" ").toLowerCase();
  }

  $("engSearch").addEventListener("input", function () {
    engQuery = this.value;
    repaintEngagements();
  });

  // The value an engagement column sorts by — read from the row's data, never
  // from the cell, because two cells hold controls (the mentor picker and the
  // notes editor). A blank returns null or "" so it sorts last either way.
  function engSortVal(e, k) {
    if (k === "assignedDate") return e.assignedDate || "";   // a UTC CRM stamp
    if (k === "lastContactDate") return e.lastContactDate || "";
    if (k === "daysPending") return daysPending(e);            // a number, or null
    if (k === "notes") return notesPreviewText(e.notes || "");
    return e[k] == null ? "" : String(e[k]);
  }

  // The shared grid on the engagement list (prds/shared-grid-plan.md § 11):
  // it holds the sort; the rows are drawn here, after the search. No default
  // sort — until a heading is clicked the list keeps the server order, newest
  // first.
  var engGrid = null;
  function ensureEngGrid() {
    if (engGrid || !window.CBMGrid) return;
    engGrid = CBMGrid.enhance($("engTable"), { key: "assignments.engagements", onSort: function () { repaintEngagements(); },
      // UI-31: the member's statuses come back on the next visit.
      onFilters: uiOn() ? function (f) {
        if (!f || !Array.isArray(f.statuses) || !f.statuses.length) return;
        selectedStatuses = f.statuses.slice();
        Array.prototype.forEach.call(statusOptionBoxes(), function (c) { c.checked = selectedStatuses.indexOf(c.value) >= 0; });
        syncStatusAllToggle(); updateStatusSummary(); reloadEngagements();
      } : undefined });
  }
  // A spinner over a grid or panel while it waits on the server.
  function busyOver(el, promise) { return window.CBMBusy && CBMBusy.loading ? CBMBusy.loading(el, promise) : promise; }

  function repaintEngagements() {
    var body = $("engBody");
    body.innerHTML = "";
    ensureEngGrid();
    var rows = engRows.slice();
    var q = engQuery.trim().toLowerCase();
    if (uiOn()) {
      uiSetup(); uiChips();
      // Forgiving: any part of a word, capitals and accents ignored, every
      // word somewhere in the row's columns.
      if (q) rows = rows.filter(function (e) { return CBMGrid.matches(engHaystack(e), engQuery); });
      uiCount(rows.length);
      if (!rows.length && engRows.length) {
        var e = $("emptyState"), act = uiStatusesFiltered();
        e.textContent = "No engagements match" + (q ? " \u201c" + engQuery.trim() + "\u201d" : "") +
          (act ? (q ? " with " : " ") + "Status: " + selectedStatuses.join(", ") : "") + ". ";
        if (q) {
          var cs = document.createElement("button"); cs.type = "button"; cs.className = "cbm-button cbm-button--secondary"; cs.textContent = "Clear search";
          cs.addEventListener("click", function () { $("engSearch").value = ""; engQuery = ""; repaintEngagements(); });
          e.appendChild(cs);
        }
        if (act) {
          var cf = document.createElement("button"); cf.type = "button"; cf.className = "cbm-button cbm-button--secondary"; cf.textContent = "Clear filters";
          cf.addEventListener("click", function () { uiSetStatuses(uiAllStatuses()); });
          e.appendChild(cf);
        }
        hide($("engTable")); show(e);
        return;
      }
    } else if (q) {
      rows = rows.filter(function (e) { return engHaystack(e).indexOf(q) >= 0; });
    }
    if (!rows.length) {
      $("emptyState").textContent = engRows.length
        ? "No engagements match your search."
        : "No submitted engagements awaiting assignment. 🎉";
      hide($("engTable"));
      show($("emptyState"));
      return;
    }
    hide($("emptyState"));
    var keys = engGrid ? engGrid.keys() : [];
    if (keys.length) rows = CBMGrid.sortBy(rows, keys, engSortVal);
    rows.forEach(function (eng) { body.appendChild(buildRow(eng)); });
    show($("engTable"));
    if (engGrid) engGrid.refresh();
    if (uiOn() && q) {
      var words = CBMGrid.queryWords(engQuery);
      Array.prototype.forEach.call(body.rows, function (tr) { CBMGrid.highlightRow(tr, words); });
    }
  }

  // --- row selection (click) + context menu (right-click) ---
  var selectedEngId = null;

  function selectRow(engId) {
    selectedEngId = engId;
    Array.prototype.forEach.call(document.querySelectorAll("#engBody tr"), function (tr) {
      tr.classList.toggle("is-selected", tr.dataset.engId === engId);
    });
  }

  function selectedEngagement() {
    if (!selectedEngId) return null;
    return engRows.filter(function (e) { return e.id === selectedEngId; })[0] || null;
  }

  function buildRow(eng) {
    var tr = document.createElement("tr");
    tr.dataset.engId = eng.id;
    if (eng.id === selectedEngId) tr.classList.add("is-selected");

    // Click anywhere non-interactive selects the row (toggle); right-click
    // selects it AND opens the row's context menu.
    tr.addEventListener("click", function (ev) {
      if (ev.target.closest("button, select, a, input, textarea, label")) return;
      selectRow(eng.id === selectedEngId ? null : eng.id);
    });
    tr.addEventListener("contextmenu", function (ev) {
      ev.preventDefault();
      selectRow(eng.id);
      showContextMenu(ev.clientX, ev.clientY, rowMenuItems(tr, eng));
    });

    var tdEng = document.createElement("td");
    var name = document.createElement("button");
    name.type = "button";
    name.className = "eng-name eng-name--link";
    name.textContent = eng.name || "(unnamed engagement)";
    name.addEventListener("click", function () { openDetail(eng.id); });
    tdEng.appendChild(name);
    var meta = document.createElement("span");
    meta.className = "eng-meta";
    var bits = [];
    // The client profile's name — usually the same string as the company, so
    // it only earns a place here when it says something the Company column
    // doesn't. Status has its own column (below) and is no longer repeated here.
    if (eng.clientName && eng.clientName !== eng.companyName) bits.push(eng.clientName);
    if (eng.contactName) bits.push(eng.contactName);
    if (eng.createdAt) bits.push("created " + eng.createdAt.slice(0, 10));
    meta.textContent = bits.join(" · ");
    tdEng.appendChild(meta);
    tr.appendChild(tdEng);
    tr.appendChild(buildStatusCell(eng));
    tr.appendChild(buildCompanyCell(eng));

    var tdAssign = document.createElement("td");
    if (eng.mentorId) {
      // Already assigned — show the mentor; no picker/Assign button.
      var assigned = document.createElement("span");
      assigned.className = "assigned-mentor";
      assigned.textContent = eng.mentorName || "Assigned";
      tdAssign.appendChild(assigned);
      tr.appendChild(tdAssign);
      tr.appendChild(buildAssignedDateCell(eng));
    tr.appendChild(buildLastContactCell(eng));
      tr.appendChild(buildDaysCell(eng));
      tr.appendChild(buildNotesCell(eng));
      return tr;
    }

    var cell = document.createElement("div");
    cell.className = "assign-cell";

    var select = document.createElement("select");
    select.appendChild(new Option("Select a mentor…", ""));
    mentors.forEach(function (m) {
      var label = m.name;
      // availableCapacity is app-computed (Max Clients − Active Clients);
      // -1 = unlimited, shown with no suffix.
      if (typeof m.availableCapacity === "number" && m.availableCapacity >= 0) {
        label += " (capacity " + m.availableCapacity + ")";
      }
      var dcl = declineOf(eng.id, m.id);
      if (dcl) label += " \u2014 " + declinedMark(dcl);
      select.appendChild(new Option(label, m.id));
    });

    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "cbm-button";
    btn.textContent = "Assign";

    // Never disabled (Doug's ruling: buttons stay active) — clicking without a
    // mentor chosen explains what's needed instead of being grayed out.
    btn.addEventListener("click", function () {
      if (!select.value) {
        notice(
          "Select a mentor for “" + (eng.name || "this engagement") +
          "” from its dropdown before clicking Assign.",
          "error"
        );
        select.focus();
        return;
      }
      doAssign(tr, eng, select.value, select.options[select.selectedIndex].text);
    });

    cell.appendChild(select);
    cell.appendChild(btn);
    tdAssign.appendChild(cell);
    tr.appendChild(tdAssign);
    tr.appendChild(buildAssignedDateCell(eng));
    tr.appendChild(buildLastContactCell(eng));
    tr.appendChild(buildDaysCell(eng));
    tr.appendChild(buildNotesCell(eng));
    return tr;
  }

  // CEngagement.engagementStatus — its own column since staff filter and sort
  // on it; an engagement always has one, so no "—" fallback is expected.
  function buildStatusCell(eng) {
    var td = document.createElement("td");
    td.className = "status-cell";
    if (eng.status) {
      var badge = document.createElement("span");
      badge.className = "eng-status";
      badge.textContent = eng.status;
      td.appendChild(badge);
    } else {
      td.textContent = "—";
    }
    return td;
  }

  // The client's company. Blank when the CRM holds none for the client (the
  // server already resolves it through the client profile) — an empty cell
  // renders "—" rather than vanishing.
  function buildCompanyCell(eng) {
    var td = document.createElement("td");
    td.className = "company-cell";
    td.textContent = eng.companyName || "—";
    return td;
  }

  // When the mentor was assigned (engagementAssignedDate — stamped by the
  // Assign action; pre-0.27.0 assignments have none, unassigned rows show —).
  function buildAssignedDateCell(eng) {
    var td = document.createElement("td");
    td.className = "assigned-date-cell";
    td.textContent = formatDate(eng.assignedDate) || "—";
    return td;
  }

  // The last contact with the client (CEngagement.lastContactDate, a date
  // field kept current by Client Management); — when never recorded.
  function buildLastContactCell(eng) {
    var td = document.createElement("td");
    td.className = "assigned-date-cell";
    td.textContent = formatDate(eng.lastContactDate) || "—";
    return td;
  }

  // Whole calendar days between the assigned date and today (local calendar,
  // matching the date shown in the Assigned Date column); null when unassigned.
  function daysSinceAssigned(stamp) {
    if (!stamp) return null;
    var d;
    if (stamp.length <= 10) {          // date-only "YYYY-MM-DD" — no TZ shift
      var p = stamp.split("-");
      d = new Date(+p[0], +p[1] - 1, +p[2]);
    } else {                           // UTC datetime -> local calendar date
      var utc = new Date(stamp.replace(" ", "T") + "Z");
      if (isNaN(utc.getTime())) return null;
      d = new Date(utc.getFullYear(), utc.getMonth(), utc.getDate());
    }
    if (isNaN(d.getTime())) return null;
    var now = new Date();
    var today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    return Math.round((today - d) / 86400000);
  }

  // Days the engagement has been waiting in "Pending Acceptance". The Assign
  // action is what sets that status, stamping engagementAssignedDate at the
  // same moment — so for a row still pending, days-since-stamp IS days pending.
  // Any other status (or a hand-set pending row with no stamp) shows —.
  function daysPending(eng) {
    if (eng.status !== "Pending Acceptance") return null;
    return daysSinceAssigned(eng.assignedDate);
  }

  function buildDaysCell(eng) {
    var td = document.createElement("td");
    td.className = "days-cell";
    var days = daysPending(eng);
    td.textContent = days == null ? "—" : String(days);
    return td;
  }

  // --- notes column (internal process notes -> CEngagement.description) ---
  // Click the cell to edit; Save PUTs /engagements/{id}/notes, Cancel/Escape
  // reverts. These are staff-only triage notes — the description field is not
  // shown in any other tool.
  function buildNotesCell(eng) {
    var td = document.createElement("td");
    td.className = "notes-cell";
    renderNotesView(td, eng);
    return td;
  }

  // The cell's read view is a one-line text preview whichever way the field is
  // stored — rich notes render fully in the editor and the detail popup, not
  // in a grid cell. An image-only note still gets a visible marker.
  function notesPreviewText(html) {
    if (!/<[a-z][\s\S]*>/i.test(html || "")) return html || "";
    var tmp = document.createElement("div");
    tmp.innerHTML = html;
    var text = tmp.textContent.replace(/\s+/g, " ").trim();
    var imgs = tmp.querySelectorAll("img").length;
    if (imgs) text = (text ? text + " " : "") + "📷" + (imgs > 1 ? "×" + imgs : "");
    return text;
  }

  function renderNotesView(td, eng) {
    td.innerHTML = "";
    var view = document.createElement("button");
    view.type = "button";
    view.className = "notes-view" + (eng.notes ? "" : " notes-view--empty");
    view.textContent = notesPreviewText(eng.notes) || "Add notes…";
    view.title = "Click to edit internal notes";
    view.addEventListener("click", function () { openNotesEditor(td, eng); });
    td.appendChild(view);
  }

  function openNotesEditor(td, eng) {
    td.innerHTML = "";
    // Rich editor when the live CRM stores description as wysiwyg (the server
    // says so per load); the plain textarea otherwise, exactly as before.
    var rich = null;
    if (notesRich && window.CBMRichText && window.CBMRichText.create) {
      rich = window.CBMRichText.create(inlineImgToDisplay(plainToHtml(eng.notes || "")), {
        minHeight: 140,
        uploadImage: function (dataUri) { return uploadInlineImage(dataUri, "description"); },
      });
    }
    var ta = null;
    if (!rich) {
      ta = document.createElement("textarea");
      ta.className = "notes-input";
      ta.rows = 3;
      ta.value = eng.notes || "";
      ta.placeholder = "Internal notes about this client assignment…";
    }

    var actions = document.createElement("div");
    actions.className = "notes-actions";
    var save = document.createElement("button");
    save.type = "button";
    save.className = "cbm-button";
    save.textContent = "Save";
    var cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "cbm-button cbm-button--secondary";
    cancel.textContent = "Cancel";

    function closeEditor() { renderNotesView(td, eng); }
    cancel.addEventListener("click", closeEditor);
    if (ta) ta.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { e.stopPropagation(); closeEditor(); }
    });
    save.addEventListener("click", async function () {
      // Rich value goes back to the CRM-native stored form
      // (?entryPoint=attachment&amp;id=…) so EspoCRM binds + renders it.
      var value = rich
        ? inlineImgToStored(rich._cbmRichText.getValue())
        : ta.value.trim();
      save.disabled = true;
      cancel.disabled = true;
      try {
        var res = await api("/engagements/" + encodeURIComponent(eng.id) + "/notes", {
          method: "PUT",
          body: JSON.stringify({ notes: value }),
        });
        eng.notes = res.notes || "";
        renderNotesView(td, eng);
      } catch (e) {
        save.disabled = false;
        cancel.disabled = false;
        if (e.status === 401) { showLogin(); return; }
        notice("Couldn't save notes: " + e.message, "error");
      }
    });

    actions.appendChild(save);
    actions.appendChild(cancel);
    td.appendChild(rich || ta);
    td.appendChild(actions);
    if (ta) {
      ta.focus();
      ta.setSelectionRange(ta.value.length, ta.value.length);
    } else if (rich._cbmRichText.focus) {
      rich._cbmRichText.focus();
    }
  }

  // --- engagement detail modal ---
  var currentDetailId = null;   // the engagement the popup is showing

  // Details | History. History hides the read view and the Edit button;
  // Details brings them back. Editing always starts from Details.
  function showModalTab(which) {
    var history = which === "history", profile = which === "profile", match = which === "match";
    Array.prototype.forEach.call(document.querySelectorAll("#modalTabs [data-mtab]"), function (b) {
      var on = b.dataset.mtab === which;
      b.classList.toggle("is-active", on); b.setAttribute("aria-selected", on ? "true" : "false");
    });
    $("modalHistory").hidden = !history;
    $("modalProfile").hidden = !profile;
    $("modalMatch").hidden = !match;
    $("modalView").hidden = history || profile || match;
    if (profile && currentDetailId) loadBusinessProfile(currentDetailId);
    if (match && currentDetailId) loadMentorMatch(currentDetailId);
    if (history && currentDetailId) {
      if (!historyPanel) historyPanel = CBMHistory.mount($("modalHistory"), { key: "assignments.history",
        emptyText: "No changes recorded for this engagement yet." });
      historyPanel.load(API + "/engagements/" + encodeURIComponent(currentDetailId) + "/history", true);
    }
  }
  Array.prototype.forEach.call(document.querySelectorAll("#modalTabs [data-mtab]"), function (b) {
    b.addEventListener("click", function () { showModalTab(b.dataset.mtab); });
  });

  // The Business profile tab (Business Evaluation phase 6, BE26): the
  // client's business profile answers and the evaluation areas they picked,
  // area and status only. Never a report (BE17).
  function profilePara(text, cls) {
    var p = document.createElement("p");
    if (cls) p.className = cls;
    p.textContent = text;
    return p;
  }

  // Each question a small grey label; each answer dark, in a tinted box; a
  // multi-select answer as one chip per choice; "Not answered" pale
  // (Doug 11-16-26: the answers must stand out from the questions).
  function profileAnswers(sections) {
    var wrap = document.createElement("div");
    wrap.className = "bprofile__answers";
    sections.forEach(function (sec) {
      var block = document.createElement("section");
      block.className = "bprofile__section";
      var h = document.createElement("h4");
      h.className = "bprofile__sectitle";
      h.textContent = sec.title;
      block.appendChild(h);
      sec.items.forEach(function (it) {
        var qa = document.createElement("div");
        qa.className = "bprofile__qa";
        var q = document.createElement("p");
        q.className = "bprofile__q";
        q.textContent = it.label;
        qa.appendChild(q);
        var a = document.createElement("div");
        a.className = "bprofile__a" + (it.answered ? "" : " is-blank");
        if (!it.answered) {
          a.textContent = "Not answered";
        } else if (it.multiple) {
          it.values.forEach(function (v) {
            var chip = document.createElement("span");
            chip.className = "bprofile__chip";
            chip.textContent = v;
            a.appendChild(chip);
          });
        } else {
          a.textContent = it.values.join(", ");
        }
        qa.appendChild(a);
        block.appendChild(qa);
      });
      wrap.appendChild(block);
    });
    return wrap;
  }

  async function loadBusinessProfile(id) {
    var host = $("modalProfile");
    host.innerHTML = "";
    host.appendChild(profilePara("Loading…", "bprofile__note"));
    var data;
    try {
      data = await busyOver(host, api("/engagements/" + encodeURIComponent(id) + "/business-profile"));
    } catch (e) {
      if (currentDetailId !== id) return;
      host.innerHTML = "";
      host.appendChild(profilePara(e.message || "The business profile could not be loaded.", "bprofile__note is-error"));
      return;
    }
    if (currentDetailId !== id) return;
    host.innerHTML = "";
    var h = document.createElement("h3");
    h.className = "modal__h";
    h.textContent = "Business profile";
    host.appendChild(h);
    if (data.profile) {
      if (data.profileAt) {
        var at = new Date(String(data.profileAt).replace(" ", "T") + "Z");
        host.appendChild(profilePara("Answered " + at.toLocaleDateString(undefined,
          { year: "numeric", month: "long", day: "numeric" }) + ".", "bprofile__note"));
      }
      host.appendChild(profileAnswers(data.profile));
    } else {
      host.appendChild(profilePara(data.profileNote || "The client has not answered the business profile yet.", "bprofile__note"));
    }
    var h2 = document.createElement("h3");
    h2.className = "modal__h";
    h2.textContent = "Areas the client picked";
    host.appendChild(h2);
    if (data.areas && data.areas.length) {
      var ul = document.createElement("ul");
      ul.className = "bprofile__areas";
      data.areas.forEach(function (a) {
        var li = document.createElement("li");
        li.textContent = a.area + " (" + a.status + ")" + (a.round > 1 ? ", round " + a.round : "");
        ul.appendChild(li);
      });
      host.appendChild(ul);
    } else if (data.areasNote) {
      host.appendChild(profilePara(data.areasNote, "bprofile__note is-error"));
    } else {
      host.appendChild(profilePara(data.declined ? "The client chose not to pick areas."
        : "The client has not picked any areas.", "bprofile__note"));
    }
  }

  // The Mentor match tab (Business Evaluation phase 7, BE28): the AI
  // analysis's latest kept run and a button to run it. Advice only: nothing
  // here assigns (Doug 11-19-26). A mentor's name opens the read-only mentor
  // popup, whose own footer button only explains how to assign.
  function matchSection(title) {
    var h = document.createElement("h3");
    h.className = "modal__h";
    h.textContent = title;
    return h;
  }

  function renderMentorMatch(host, id, data, message) {
    host.innerHTML = "";
    var head = document.createElement("div");
    head.className = "mmatch__head";
    var h = document.createElement("h3");
    h.className = "modal__h";
    h.textContent = "Mentor match";
    head.appendChild(h);
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "cbm-button";
    btn.textContent = data && data.latest ? "Run again" : "Run AI analysis";
    btn.addEventListener("click", function () { runMentorMatch(id, btn); });
    head.appendChild(btn);
    host.appendChild(head);
    var msg = document.createElement("p");
    msg.className = "mmatch__msg" + (message ? " is-error" : "");
    msg.id = "mmatchMsg";
    msg.textContent = message || "";
    msg.hidden = !message;
    host.appendChild(msg);
    var run = data && data.latest;
    if (!run) {
      host.appendChild(profilePara(data && data.assignedTo
        ? "This engagement is already assigned to " + data.assignedTo + ". The mentor match is for engagements waiting for a mentor."
        : "No AI analysis has been run for this engagement yet. Run it to get the client's needs, the kind of mentor that would suit, and up to three mentors with a reason each. It takes about half a minute.",
        "bprofile__note"));
      host.appendChild(profilePara("Advice only: you choose the mentor and use Assign. Mentors with fuller profiles are easier to match, so a mentor with a thin profile may be a better fit than the advice suggests.", "mmatch__help"));
      return;
    }
    var r = run.result || {};
    var when = formatDateTime(String(run.runAt || "").replace("T", " ").slice(0, 19)) || "";
    host.appendChild(profilePara("Run " + when + (run.runByName ? " by " + run.runByName : "") +
      ". Mentors' room is as it was then; run again for today's numbers." +
      (run.notKept ? " This run was not saved." : ""), "bprofile__note"));
    host.appendChild(profilePara("Advice only: you choose the mentor and use Assign. Mentors with fuller profiles are easier to match, so a mentor with a thin profile may be a better fit than the advice suggests.", "mmatch__help"));
    (r.notes || []).forEach(function (n) { host.appendChild(profilePara(n, "bprofile__note is-error")); });
    host.appendChild(matchSection("What this client needs"));
    host.appendChild(profilePara(r.clientNeeds || "", "mmatch__text"));
    host.appendChild(matchSection("The kind of mentor who would suit"));
    host.appendChild(profilePara(r.mentorKind || "", "mmatch__text"));
    host.appendChild(matchSection("Suggested mentors"));
    var list = r.suggestions || [];
    if (!list.length) host.appendChild(profilePara("The analysis did not suggest a mentor. See the points to check.", "bprofile__note"));
    var ol = document.createElement("ol");
    ol.className = "mmatch__list";
    list.forEach(function (sg) {
      var li = document.createElement("li");
      li.className = "mmatch__item";
      var top = document.createElement("div");
      top.className = "mmatch__who";
      var name = document.createElement("button");
      name.type = "button";
      name.className = "mentor-name-link mmatch__name";
      name.textContent = sg.name || "(unnamed)";
      name.title = "Open this mentor's profile";
      name.addEventListener("click", function () {
        // The popup's Assign this mentor button completes the assignment on THIS
        // engagement (Doug 11-20-26: a button that only explains was confusing).
        // Staff still choose; the usual confirmation follows.
        var eng = engRows.filter(function (e) { return e.id === id; })[0] ||
          { id: id, name: $("modalTitle").textContent || "" };
        mentorReviewCtx = { tr: document.querySelector('tr[data-eng-id="' + id + '"]'),
                            eng: eng, mode: "assign", fromMatch: true };
        openMentorDetail({ id: sg.mentorProfileId, name: sg.name,
          activeClients: typeof sg.activeClients === "number" ? sg.activeClients : null,
          maxCapacity: typeof sg.maximumClients === "number" ? sg.maximumClients : (sg.maximumClients === "no limit" ? -1 : null),
          availableCapacity: typeof sg.available === "number" ? sg.available : (sg.available === "no limit" ? -1 : null) });
      });
      top.appendChild(name);
      var dcl = declineOf(id, sg.mentorProfileId);
      if (dcl) top.appendChild(declinedWord(dcl));
      var room = document.createElement("span");
      room.className = "mmatch__room" + (sg.atCapacity ? " is-full" : "");
      room.textContent = sg.available === "no limit" ? sg.activeClients + " clients, no limit"
        : sg.activeClients + " of " + sg.maximumClients + " clients" +
          (sg.atCapacity ? ", at capacity" : (typeof sg.available === "number" ? ", " + sg.available + " available" : ""));
      top.appendChild(room);
      // The last time this mentor was given a new client (Doug 11-20-26): between
      // two close matches, staff may pick the one who has waited longer.
      if (sg.lastAssigned) {
        var last = document.createElement("span");
        last.className = "mmatch__last";
        var d = /^\d{4}-\d{2}-\d{2}$/.test(sg.lastAssigned)
          ? new Date(sg.lastAssigned + "T12:00:00Z").toLocaleDateString(undefined,
              { year: "numeric", month: "short", day: "numeric" }) : "";
        last.textContent = d ? "Last new client " + d : "No new client recorded";
        top.appendChild(last);
      }
      li.appendChild(top);
      li.appendChild(profilePara(sg.reason || "", "mmatch__reason"));
      ol.appendChild(li);
    });
    host.appendChild(ol);
    var pts = r.pointsToCheck || [];
    if (pts.length) {
      host.appendChild(matchSection("Points to check"));
      var ul = document.createElement("ul");
      ul.className = "mmatch__points";
      pts.forEach(function (p) {
        var li = document.createElement("li");
        li.textContent = p;
        ul.appendChild(li);
      });
      host.appendChild(ul);
    }
  }

  async function loadMentorMatch(id) {
    var host = $("modalMatch");
    host.innerHTML = "";
    host.appendChild(profilePara("Loading…", "bprofile__note"));
    var data;
    try {
      data = await busyOver(host, api("/engagements/" + encodeURIComponent(id) + "/mentor-match"));
    } catch (e) {
      if (currentDetailId !== id) return;
      if (e.status === 401) { showLogin(); return; }
      host.innerHTML = "";
      host.appendChild(profilePara(e.message || "The mentor match could not be loaded.", "bprofile__note is-error"));
      return;
    }
    if (currentDetailId !== id) return;
    renderMentorMatch(host, id, data, "");
  }

  var matchRunning = false;
  async function runMentorMatch(id, btn) {
    if (matchRunning) return;
    matchRunning = true;
    var msg = $("mmatchMsg");
    if (msg) { msg.hidden = false; msg.className = "mmatch__msg"; msg.textContent = "Running the AI analysis. This takes about half a minute…"; }
    var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
    try {
      var data = await api("/engagements/" + encodeURIComponent(id) + "/mentor-match",
        { method: "POST", body: "{}", timeoutMs: 200000 });
      if (currentDetailId === id) renderMentorMatch($("modalMatch"), id, data, "");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      if (currentDetailId === id && msg) {
        msg.className = "mmatch__msg is-error";
        msg.textContent = e.message || "The AI analysis could not be run.";
      }
    } finally {
      matchRunning = false;
      done();
    }
  }

  // `force` skips the unsaved-changes guard (used after a successful save).
  function closeModal(force) {
    if (!force && inEditMode() && editDirty()) {
      showConfirmModal({
        title: "Discard your changes?",
        body: "The edits you made to this engagement have not been saved.",
        cancelLabel: "Keep editing",
        confirmLabel: "Discard changes",
      }, function () { closeModal(true); });
      return;
    }
    exitEditMode();
    currentDetailId = null;
    hide($("engModal"));
  }

  // Rich-text (wysiwyg) rendering. Formatting tags are kept; everything risky is
  // stripped (scripts, event handlers, styles, unknown tags), so CRM/intake HTML
  // renders safely without a build step or external sanitizer.
  var RICH_ALLOWED = {
    A: 1, B: 1, STRONG: 1, I: 1, EM: 1, U: 1, S: 1, STRIKE: 1, P: 1, BR: 1,
    UL: 1, OL: 1, LI: 1, H1: 1, H2: 1, H3: 1, H4: 1, H5: 1, H6: 1, BLOCKQUOTE: 1,
    SPAN: 1, DIV: 1, PRE: 1, CODE: 1, HR: 1, TABLE: 1, THEAD: 1, TBODY: 1,
    TR: 1, TD: 1, TH: 1, SUB: 1, SUP: 1, IMG: 1,
  };
  var RICH_DROP = {
    SCRIPT: 1, STYLE: 1, IFRAME: 1, OBJECT: 1, EMBED: 1, LINK: 1, META: 1,
    SVG: 1, MATH: 1, FORM: 1, INPUT: 1, BUTTON: 1, TEXTAREA: 1,
  };

  function sanitizeBody(body) {
    var els = Array.prototype.slice.call(body.querySelectorAll("*"));
    var drop = [], unwrap = [];
    els.forEach(function (el) {
      var tag = el.tagName;
      if (RICH_DROP[tag]) { drop.push(el); return; }
      Array.prototype.slice.call(el.attributes).forEach(function (a) {
        var keep = (tag === "A" && a.name.toLowerCase() === "href" &&
          /^(https?:|mailto:|tel:)/i.test(a.value.trim())) ||
          // Only the app's own attachment proxy may feed an image — an
          // arbitrary external src would leak the viewer's IP to its host.
          (tag === "IMG" && a.name.toLowerCase() === "src" &&
            a.value.indexOf(API + "/attachments/") === 0);
        if (!keep) el.removeAttribute(a.name);
      });
      if (tag === "IMG" && !el.getAttribute("src")) { drop.push(el); return; }
      if (!RICH_ALLOWED[tag]) {
        unwrap.push(el);
      } else if (tag === "A") {
        el.setAttribute("target", "_blank");
        el.setAttribute("rel", "noopener noreferrer");
      }
    });
    drop.forEach(function (n) { if (n.parentNode) n.parentNode.removeChild(n); });
    unwrap.forEach(function (n) {
      if (!n.parentNode) return;
      while (n.firstChild) n.parentNode.insertBefore(n.firstChild, n);
      n.parentNode.removeChild(n);
    });
  }

  function renderRichText(target, html) {
    target.innerHTML = "";
    // Stored inline-image references become viewable proxy URLs on the way in.
    var raw = inlineImgToDisplay((html || "").trim());
    if (!raw) { target.textContent = "—"; return; }
    var doc = new DOMParser().parseFromString(raw, "text/html");
    sanitizeBody(doc.body);
    if (!doc.body.textContent.trim() && !doc.body.querySelector("br,hr,img")) {
      target.textContent = "—";
      return;
    }
    // Import the cleaned nodes (no scripts remain) rather than re-parsing a string.
    Array.prototype.slice.call(doc.body.childNodes).forEach(function (n) {
      target.appendChild(document.importNode(n, true));
    });
  }

  function formatDateTime(s) {
    if (!s) return null;
    // EspoCRM datetimes are UTC "YYYY-MM-DD HH:MM:SS".
    var d = new Date(s.replace(" ", "T") + "Z");
    if (isNaN(d.getTime())) return s;
    return d.toLocaleString(undefined, {
      year: "numeric", month: "short", day: "numeric",
      hour: "numeric", minute: "2-digit",
    });
  }

  // Date-only display. A UTC datetime stamp shows as the LOCAL calendar date;
  // a date-only value ("YYYY-MM-DD") is a plain calendar date — no shift.
  function formatDate(s) {
    if (!s) return null;
    var opts = { year: "numeric", month: "short", day: "numeric" };
    if (s.length <= 10) {
      var p = s.split("-");
      var cal = new Date(+p[0], +p[1] - 1, +p[2]);
      return isNaN(cal.getTime()) ? s : cal.toLocaleDateString(undefined, opts);
    }
    var d = new Date(s.replace(" ", "T") + "Z");
    if (isNaN(d.getTime())) return s.slice(0, 10);
    return d.toLocaleDateString(undefined, opts);
  }

  // US display phone "(216) 555-1234" — the product-wide shared formatter
  // (/shared/phone-format.js); tel: hrefs keep the raw stored value.
  function formatPhone(raw) {
    if (!raw) return raw;
    return window.CBM && CBM.formatPhone ? CBM.formatPhone(raw) : raw;
  }

  function addContactField(dl, label, value, href) {
    if (!value) return;
    var dt = document.createElement("dt");
    dt.textContent = label;
    var dd = document.createElement("dd");
    if (href) {
      var a = document.createElement("a");
      a.href = href;
      a.textContent = value;
      dd.appendChild(a);
    } else {
      dd.textContent = value;
    }
    dl.appendChild(dt);
    dl.appendChild(dd);
  }

  function fillDetail(d) {
    $("modalTitle").textContent = d.name || "Engagement";
    var st = $("modalStatus");
    if (d.status) { st.textContent = d.status; st.hidden = false; } else { st.hidden = true; }
    setReferralBand(d.referringPartner, false, d.referringPartners);

    // Top panel split into two columns: contact identity on the left, the
    // engagement meta (meeting cadence + create date) on the right.
    var c = d.contact || {};
    var left = document.createElement("dl");
    left.className = "contact-dl";
    addContactField(left, "Name", c.name);
    addContactField(left, "Title", c.title);
    addContactField(left, "Company", c.company || d.clientName);
    // Email opens the quick-compose dialog (mailto: fallback) — /shared/quickmail.js.
    if (c.email && window.CBMQuickMail) {
      var edt = document.createElement("dt"); edt.textContent = "Email";
      var edd = document.createElement("dd"); edd.appendChild(CBMQuickMail.emailLink(c.email));
      left.appendChild(edt); left.appendChild(edd);
    } else {
      addContactField(left, "Email", c.email, c.email ? "mailto:" + c.email : null);
    }
    addContactField(left, "Phone", formatPhone(c.phone), c.phone ? "tel:" + c.phone : null);

    var right = document.createElement("dl");
    right.className = "contact-dl";
    addContactField(right, "Meeting", d.meetingCadence);
    addContactField(right, "Created", formatDateTime(d.createdAt));
    // Requested mentor (DAT-026), when set. A linked-but-nameless value means the
    // referenced mentor profile was deleted — surface that rather than hide it.
    if (d.requestedMentor) {
      addContactField(right, "Requested mentor", d.requestedMentor.name || "(no longer in the system)");
    }

    var contact = $("modalContact");
    contact.innerHTML = "";
    contact.appendChild(left);
    contact.appendChild(right);

    var focus = $("modalFocus");
    focus.innerHTML = "";
    if (d.focusAreas && d.focusAreas.length) {
      d.focusAreas.forEach(function (f) {
        var chip = document.createElement("span");
        chip.className = "chip";
        chip.textContent = f;
        focus.appendChild(chip);
      });
    } else {
      focus.textContent = "—";
    }

    fillDeclines(d);
    renderRichText($("modalNeeds"), d.needs);
    renderRichText($("modalNotes"), d.notes);
    // The grid's internal process notes (CEngagement.description). Rendered
    // as rich text when the LIVE field is wysiwyg (crm-test and production
    // since 10-11-26 — a plain textContent render showed the stored <p> tags
    // as literal text, Doug 10-12-26); a plain field still renders as text.
    // A legacy plain note on a rich field keeps its line breaks (plainToHtml).
    var internal = $("modalInternalNotes");
    if (notesRich) {
      internal.className = "modal__rich";
      renderRichText(internal, plainToHtml(d.internalNotes || ""));
    } else {
      internal.className = "modal__plain";
      internal.textContent = d.internalNotes || "—";
    }
  }

  // The engagement's declines (ruling D5): who, when and the reason in full,
  // newest first. Left out on a CRM without the decline record type; with
  // none it says so, because an empty slot that vanishes reads as missing.
  function fillDeclines(d) {
    var host = $("modalDeclines");
    if (!host) return;
    var block = d.declines || {};
    host.innerHTML = "";
    host.hidden = !block.available;
    if (!block.available) return;
    var list = block.list || [];
    if (!block.unreadable && currentDetailId) declinesByEng[currentDetailId] = list;
    var h = document.createElement("h3");
    h.className = "modal__h";
    h.textContent = "Declined by";
    host.appendChild(h);
    if (block.unreadable || !list.length) {
      var none = document.createElement("p");
      none.className = "declines__none";
      none.textContent = block.unreadable
        ? "The declines could not be read. Close this window and open the engagement again."
        : "No mentor has declined this client.";
      host.appendChild(none);
      return;
    }
    var ol = document.createElement("ol");
    ol.className = "declines";
    list.forEach(function (x) {
      var li = document.createElement("li");
      li.className = "declines__item";
      var top = document.createElement("p");
      top.className = "declines__who";
      var who = document.createElement("strong");
      who.textContent = x.mentorName || "A mentor";
      top.appendChild(who);
      var when = document.createElement("span");
      when.className = "declines__when";
      when.textContent = formatDateTime(x.declinedAt) || "";
      top.appendChild(when);
      if (x.declinedByName && x.declinedByName !== x.mentorName) {
        var by = document.createElement("span");
        by.className = "declines__by";
        by.textContent = "Recorded by " + x.declinedByName;
        top.appendChild(by);
      }
      li.appendChild(top);
      var why = document.createElement("p");
      why.className = "declines__reason";
      why.textContent = x.reason || "";
      li.appendChild(why);
      ol.appendChild(li);
    });
    host.appendChild(ol);
  }

  // The referring partner band in the popup head (Doug, 2026-10-12): the
  // partner whose intake link brought the request in, named where it cannot
  // be missed — in view AND edit mode, since the head is outside the body the
  // two modes swap. A linked-but-nameless value means the partner record was
  // deleted; say so rather than hide it. No partner ⇒ the band still renders,
  // muted, saying so: an empty slot that disappears reads as a missing
  // feature (Doug's screenshot 10-12-26 asked where the partner was).
  // The band names EVERY referring partner (prospect marketing ruling 30): the
  // partner's own intake link first, then the partners a campaign credited.
  // `partners` is the server's deduplicated union; `partner` the single link,
  // kept as the fallback for a payload from before the union shipped.
  function setReferralBand(partner, loading, partners) {
    var band = $("modalReferral");
    if (!band) return;
    band.innerHTML = "";
    if (loading) { band.hidden = true; return; }
    var list = (partners && partners.length) ? partners : (partner ? [partner] : []);
    if (!list.length) {
      band.className = "modal__referral modal__referral--none";
      band.textContent = "Referring partner: none recorded";
    } else {
      band.className = "modal__referral";
      band.appendChild(document.createTextNode(list.length > 1 ? "Referred by " : "Referred by "));
      list.forEach(function (p, i) {
        if (i > 0) band.appendChild(document.createTextNode(i === list.length - 1 ? " and " : ", "));
        var strong = document.createElement("strong");
        strong.textContent = p.name || "(partner no longer in the system)";
        band.appendChild(strong);
      });
    }
    band.hidden = false;
  }

  async function openDetail(id) {
    currentDetailId = id;
    exitEditMode();
    $("modalTabs").hidden = !tabsEnabled();
    showModalTab("view");
    $("modalTitle").textContent = "Loading…";
    $("modalStatus").hidden = true;
    setReferralBand(null, true);
    $("modalContact").innerHTML = "";
    $("modalFocus").innerHTML = "";
    $("modalNeeds").textContent = "";
    $("modalNotes").textContent = "";
    $("modalInternalNotes").textContent = "";
    $("modalEnrichment").innerHTML = "";
    show($("engModal"));
    try {
      fillDetail(await api("/engagements/" + encodeURIComponent(id)));
      // The business picture: the client's company researched by the AI model,
      // findings accepted or rejected here only (ruling E19). Hidden while dark.
      if (window.CBMEnrichment && currentDetailId === id) {
        window.CBMEnrichment.panel($("modalEnrichment"), { targetType: "company", recordId: id });
      }
    } catch (e) {
      closeModal();
      if (e.status === 401) { showLogin(); return; }
      notice(e.message, "error");
    }
  }

  // Generic modal close: clicking a [data-close] element (backdrop or ×) closes
  // its containing modal.
  document.addEventListener("click", function (ev) {
    var t = ev.target;
    if (t && t.hasAttribute && t.hasAttribute("data-close")) {
      var m = t.closest(".modal");
      if (!m) return;
      // The engagement popup can hold unsaved edits, so it closes through its
      // own guard; the others are read-only.
      if (m.id === "engModal") closeModal(); else hide(m);
    }
  });

  // --- engagement detail: Edit mode ------------------------------------------
  // The popup opens read-only; Edit swaps the body for a form built from the
  // server's field spec (ENGAGEMENT_EDIT_FIELDS), which is also the update
  // whitelist — so the layout and what may be written can never drift apart.
  // Enum options come from live CRM metadata, and Save sends ONLY the fields
  // the user actually touched: re-sending an unchanged value that has since
  // drifted out of its CRM enum would drop it for no reason.

  var editState = null;   // { fields: [{name, type, initial, getVal}], busy: bool }

  function modalMsg(text, kind) {
    var m = $("modalMsg");
    m.textContent = text || "";
    m.className = "modal__msg" + (kind ? " is-" + kind : "");
  }

  function inEditMode() { return !!editState; }

  function setEditMode(on) {
    if (on && tabsEnabled()) showModalTab("view");
    if (tabsEnabled()) $("modalTabs").hidden = on;
    $("modalView").hidden = on;
    $("modalEdit").hidden = !on;
    $("modalViewActions").hidden = on;
    $("modalEditActions").hidden = !on;
  }

  function exitEditMode() {
    editState = null;
    $("modalEdit").innerHTML = "";
    setEditMode(false);
    modalMsg("");
  }

  // Values are compared as JSON so a multi-enum array diffs like a scalar.
  function sameValue(a, b) { return JSON.stringify(a) === JSON.stringify(b); }

  function labelled(field, cls) {
    var lab = document.createElement("label");
    lab.className = "edit-field" + (cls ? " " + cls : "");
    var span = document.createElement("span");
    span.textContent = field.label + (field.required ? " *" : "");
    lab.appendChild(span);
    return lab;
  }

  function addHelp(host, text) {
    if (!text) return;
    var p = document.createElement("p");
    p.className = "edit-help";
    p.textContent = text;
    host.appendChild(p);
  }

  function buildEditField(field) {
    var initial = field.value;
    var getVal;

    if (field.type === "multiEnum") {
      // A div, not a <label>: a label wraps its own control, so one label
      // around many checkboxes makes every chip click the first one.
      var wrap = document.createElement("div");
      wrap.className = "edit-field edit-field--chips";
      var lg = document.createElement("span");
      lg.textContent = field.label;
      wrap.appendChild(lg);
      var chips = document.createElement("div");
      chips.className = "edit-chips";
      var options = (field.options || []).slice();
      // A stored value the CRM no longer offers still shows, ticked — the user
      // decides whether to drop it; the save never does it behind their back.
      (initial || []).forEach(function (v) {
        if (options.indexOf(v) < 0) options.push(v);
      });
      options.forEach(function (o) {
        var chip = document.createElement("label");
        chip.className = "edit-chip";
        var cb = document.createElement("input");
        cb.type = "checkbox";
        cb.value = o;
        cb.checked = (initial || []).indexOf(o) >= 0;
        chip.classList.toggle("is-on", cb.checked);
        cb.addEventListener("change", function () { chip.classList.toggle("is-on", cb.checked); });
        chip.appendChild(cb);
        chip.appendChild(document.createTextNode(o));
        chips.appendChild(chip);
      });
      wrap.appendChild(chips);
      if (field.optionsUnavailable) {
        addHelp(wrap, "The CRM's option list could not be read — only the stored values are shown.");
      }
      getVal = function () {
        return Array.prototype.slice.call(chips.querySelectorAll("input:checked"))
          .map(function (c) { return c.value; });
      };
      return { el: wrap, name: field.name, initial: initial || [], getVal: getVal, label: field.label };
    }

    if (field.type === "enum" || field.type === "link") {
      var lab = labelled(field);
      if (field.optionsUnavailable) {
        // Degrade to read-only rather than offering an empty picker: a list the
        // user's CRM role forbids must not look like "there is nothing to pick".
        var ro = document.createElement("input");
        ro.type = "text";
        ro.readOnly = true;
        ro.value = (field.type === "link" ? field.valueName : initial) || "—";
        lab.appendChild(ro);
        addHelp(lab, "Your CRM role can't read this list, so it can't be changed here.");
        return { el: lab, name: field.name, initial: initial, getVal: function () { return initial; }, label: field.label };
      }
      var sel = document.createElement("select");
      var blank = new Option(field.required ? "Select…" : "— none —", "");
      sel.appendChild(blank);
      (field.options || []).forEach(function (o) {
        var isLink = field.type === "link";
        sel.appendChild(new Option(isLink ? o.name : o, isLink ? o.id : o));
      });
      sel.value = initial || "";
      // A stored value outside the live options keeps its place in the list, so
      // saving an unrelated field can never silently drop it.
      if (initial && sel.value !== initial) {
        var extra = new Option(
          (field.type === "link" ? (field.valueName || initial) : initial) + " (current)", initial
        );
        sel.insertBefore(extra, sel.children[1] || null);
        sel.value = initial;
      }
      lab.appendChild(sel);
      return { el: lab, name: field.name, initial: initial, getVal: function () { return sel.value; }, label: field.label };
    }

    if (field.type === "wysiwyg") {
      var rich = labelled(field, "edit-field--rich");
      // The editor works in display form (proxy image URLs, plain legacy text
      // up-converted); the descriptor's initial matches, so the dirty-diff
      // compares like with like. saveEdit rewrites changed values back to the
      // CRM-native stored form.
      initial = inlineImgToDisplay(plainToHtml(initial || ""));
      var host = window.CBMRichText && CBMRichText.create
        ? CBMRichText.create(initial, {
            minHeight: 180,
            uploadImage: function (dataUri) { return uploadInlineImage(dataUri, field.name); },
          })
        : null;
      if (host) {
        rich.appendChild(host);
        getVal = function () { return host._cbmRichText.getValue(); };
      } else {
        // Jodit failed to load — a plain textarea still saves the field.
        var ta = document.createElement("textarea");
        ta.value = initial || "";
        rich.appendChild(ta);
        getVal = function () { return ta.value; };
      }
      addHelp(rich, field.help);
      return { el: rich, name: field.name, initial: initial, getVal: getVal, label: field.label };
    }

    if (field.type === "text") {
      var tl = labelled(field, "edit-field--wide");
      var area = document.createElement("textarea");
      area.value = initial || "";
      tl.appendChild(area);
      addHelp(tl, field.help);
      return { el: tl, name: field.name, initial: initial, getVal: function () { return area.value; }, label: field.label };
    }

    var vl = labelled(field, "edit-field--wide");
    var input = document.createElement("input");
    input.type = "text";
    input.value = initial || "";
    vl.appendChild(input);
    addHelp(vl, field.help);
    return { el: vl, name: field.name, initial: initial, getVal: function () { return input.value; }, label: field.label };
  }

  // The mentor is shown here but not edited: swapping `mentorProfile` re-homes
  // the contacts, client profile, company and sessions, stamps the mentor and
  // records the change — that is the Assign/Reassign action, so this row hands
  // off to it rather than writing the link as if it were a field.
  function buildMentorRow(eng) {
    var row = document.createElement("div");
    row.className = "edit-field edit-field--wide edit-mentor";
    var label = document.createElement("span");
    label.textContent = "Assigned mentor:";
    var value = document.createElement("strong");
    value.textContent = (eng && eng.mentorName) || "None yet";
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "cbm-button cbm-button--secondary";
    btn.textContent = (eng && eng.mentorId) ? "Reassign mentor…" : "Assign mentor…";
    btn.addEventListener("click", function () {
      if (!eng) {
        modalMsg("Reopen this engagement from the grid to change its mentor.", "error");
        return;
      }
      if (editDirty()) {
        modalMsg("Save or cancel your changes first — changing the mentor is a "
          + "separate action.", "error");
        return;
      }
      // It rewrites records this popup is displaying, so close it rather than
      // leave a stale form behind the picker.
      closeModal(true);
      openMentorPicker(rowFor(eng.id), eng, eng.mentorId ? "reassign" : "assign");
    });
    row.appendChild(label);
    row.appendChild(value);
    row.appendChild(btn);
    addHelp(row, "Changing the mentor also moves the client's contacts, records and "
      + "sessions, so it runs as its own action — and is recorded in the engagement's history.");
    return row;
  }

  async function openEditForm() {
    if (!currentDetailId) return;
    modalMsg("Loading the editable fields…");
    var form;
    try {
      form = await api("/engagements/" + encodeURIComponent(currentDetailId) + "/edit");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      modalMsg(e.message, "error");
      return;
    }
    var host = $("modalEdit");
    host.innerHTML = "";
    var built = [];
    var groups = {};
    (form.fields || []).forEach(function (f) {
      var key = f.group || "Engagement";
      if (!groups[key]) {
        var fs = document.createElement("fieldset");
        fs.className = "edit-group";
        var lg = document.createElement("legend");
        lg.textContent = key;
        fs.appendChild(lg);
        groups[key] = fs;
        host.appendChild(fs);
      }
      var b = buildEditField(f);
      groups[key].appendChild(b.el);
      built.push(b);
    });
    // The mentor row belongs with the other attribution facts.
    (groups.Attribution || groups.Engagement || host).appendChild(
      buildMentorRow(engRows.filter(function (e) { return e.id === currentDetailId; })[0])
    );

    editState = { fields: built, busy: false };
    setEditMode(true);
    modalMsg("Editing — only the fields you change are saved.");
  }

  function cancelEdit() {
    if (!editState) return;
    if (!editDirty()) { exitEditMode(); return; }
    showConfirmModal({
      title: "Discard your changes?",
      body: "The edits you made to this engagement have not been saved.",
      cancelLabel: "Keep editing",
      confirmLabel: "Discard changes",
    }, exitEditMode);
  }

  function editDirty() {
    return !!(editState && editState.fields.some(function (f) {
      return !sameValue(f.getVal(), f.initial);
    }));
  }

  async function saveEdit() {
    if (!editState || editState.busy) return;
    var changes = {}, changed = 0;
    editState.fields.forEach(function (f) {
      var v = f.getVal();
      if (sameValue(v, f.initial)) return;
      // Editors work in display form; the CRM stores the entryPoint form.
      if (typeof v === "string") v = inlineImgToStored(v);
      changes[f.name] = v;
      changed += 1;
    });
    if (!changed) {
      // Never disable the button — say what is missing instead (Doug's ruling).
      modalMsg("Nothing has changed yet.", "error");
      return;
    }
    editState.busy = true;
    modalMsg("Saving…");
    try {
      var res = await api("/engagements/" + encodeURIComponent(currentDetailId), {
        method: "PUT",
        body: JSON.stringify({ changes: changes }),
      });
      var detail = res.detail;
      exitEditMode();          // clears the popup message, so report after it
      if (detail) fillDetail(detail); else await openDetail(currentDetailId);
      var msg = "Saved: " + (res.changedFields || []).join(", ") + ".";
      var dropped = res.droppedValues || [];
      if (dropped.length) {
        // The CRM no longer offers these values, so they were left out rather
        // than 400-ing the whole save. Say so — a silent drop reads as a bug.
        msg += " ⚠ " + dropped.join(", ") + " is no longer an option in the CRM "
          + "and was not saved.";
      }
      // Both surfaces: the popup covers the page notice, and the notice is what
      // the user still sees once they close the popup.
      modalMsg(msg, dropped.length ? "error" : "success");
      notice(msg, dropped.length ? "error" : "success");
      // The grid shows name, status, company and notes — all editable here.
      await reloadEngagements();
    } catch (e) {
      editState.busy = false;
      if (e.status === 401) { showLogin(); return; }
      modalMsg(e.message, "error");
    }
  }

  $("modalEditBtn").addEventListener("click", openEditForm);
  $("modalCancelBtn").addEventListener("click", cancelEdit);
  $("modalSaveBtn").addEventListener("click", saveEdit);

  // --- mentor review ---
  function chipRow(values) {
    var wrap = document.createElement("div");
    wrap.className = "chips";
    if (!values || !values.length) { wrap.textContent = "—"; return wrap; }
    values.forEach(function (v) {
      var chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = v;
      wrap.appendChild(chip);
    });
    return wrap;
  }

  // The review list is the full roster (any status), distinct from the eligible
  // `mentors` used by the assign dropdown.
  var reviewMentors = [];
  // False when the server couldn't read CEngagement (metric columns come back
  // blank) — surfaced on the count line so blanks aren't mistaken for zeros.
  var reviewMetricsAvailable = true;
  // The CRM's full mentorType enum — the filter offers every type, not just the
  // ones present in the current roster.
  var reviewMentorTypes = [];
  // Default to Active mentors, highest capacity first (best fit to take a
  // new client); the admin can widen to other statuses.
  var mentorFilter = { q: "", status: "Active", type: "", industry: "", expertise: "", availOnly: false };

  // mentorType may be a single enum (string) or a multi-enum (array); normalize
  // to a list so the column/filter/search handle both.
  function mentorTypes(m) {
    if (Array.isArray(m.mentorType)) return m.mentorType.filter(Boolean);
    return m.mentorType ? [m.mentorType] : [];
  }

  function mentorAvail(m) {
    return m.availableCapacity === -1 ? Infinity
      : (typeof m.availableCapacity === "number" ? m.availableCapacity : -Infinity);
  }
  function mentorHasCapacity(m) { return mentorAvail(m) > 0; }

  function mentorHaystack(m) {
    return [m.name, (m.industryExperience || []).join(" "), mentorTypes(m).join(" "),
            (m.expertise || []).join(" ")].join(" ").toLowerCase();
  }

  // The value a mentor column sorts by (the Mentor Administration rule):
  // Unlimited above every number in Available, a blank count last whichever
  // way (the shared grid's rule for null and "").
  function sortVal(m, k) {
    if (k === "availableCapacity") return m.availableCapacity === -1 ? Infinity : (typeof m.availableCapacity === "number" ? m.availableCapacity : null);
    if (k === "maxCapacity" || k === "activeClients" || k === "coMentorClients" ||
        k === "assignedLast30" || k === "lifetimeClients")
      return typeof m[k] === "number" ? m[k] : null;
    if (k === "lastClientAssigned") return m.lastClientAssigned || "";
    if (k === "acceptingNewClients") return m.acceptingNewClients ? "Yes" : "No";
    if (k === "mentorType") return (Array.isArray(m.mentorType) ? m.mentorType.filter(Boolean) : (m.mentorType ? [m.mentorType] : [])).join(", ");
    if (k === "industryExperience") return (m.industryExperience || []).join(", ");
    return m[k] == null ? "" : String(m[k]);
  }

  // The shared grid on Available Mentors (prds/shared-grid-plan.md § 11): it
  // holds the sort; the rows are drawn here, after the search and filters.
  var MENTOR_DEFAULT = [{ col: "maxCapacity", dir: "desc" }];
  var mentorGrid = null;
  function mentorKeys() { var k = mentorGrid ? mentorGrid.keys() : []; return k.length ? k : MENTOR_DEFAULT; }
  function ensureMentorGrid() {
    if (mentorGrid || !window.CBMGrid) return;
    mentorGrid = CBMGrid.enhance($("mentorTable"), { key: "assignments.mentors", sort: MENTOR_DEFAULT, onSort: function () { applyMentorFilter(); },
      // UI-31: the member's filters come back the next time the list opens.
      onFilters: uiOn() ? function (f) {
        if (!f || typeof f !== "object") return;
        MF_KEYS.forEach(function (k) { if (typeof f[k] === "string") mentorFilter[k] = f[k]; });
        mentorFilter.availOnly = !!f.availOnly;
        mfSyncControls(); applyMentorFilter();
      } : undefined });
  }

  function distinct(getList) {
    var set = {};
    reviewMentors.forEach(function (m) {
      getList(m).forEach(function (v) { if (v) set[v] = true; });
    });
    return Object.keys(set).sort();
  }

  // CRM-declared options first (their order), then any row values not in the
  // declared list (e.g. a since-removed enum value still stored on a mentor).
  function withOptions(declared, found) {
    var out = (declared || []).slice();
    found.forEach(function (v) { if (out.indexOf(v) < 0) out.push(v); });
    return out;
  }

  function fillFilterSelect(sel, values, placeholder) {
    var current = sel.value;
    sel.innerHTML = "";
    sel.appendChild(new Option(placeholder, ""));
    values.forEach(function (v) { sel.appendChild(new Option(v, v)); });
    sel.value = current;  // preserve selection across re-fills
  }

  // A member is never offered as a mentor (core/member_kinds, #102): the
  // roster carries members, shown when browsing from Review Mentors (Doug,
  // 12-05-26, option B) and left out when the list was opened from an
  // engagement to choose who to assign.
  function isMember(m) { return mentorTypes(m).indexOf("Member") >= 0; }
  function mentorPool() {
    return mentorReviewCtx
      ? reviewMentors.filter(function (m) { return !isMember(m); })
      : reviewMentors;
  }

  // --- UI-31 (UI_GRIDS) on Available Mentors: filters first, Capacity as a
  // drop-down, chips, a forgiving search over every column shown with
  // highlighting, a named count, memory, UI-29. ------------------------------
  var MF_KEYS = ["status", "type", "industry", "expertise"];
  var MF_LABELS = { status: "Status", type: "Type", industry: "Industry", expertise: "Expertise" };
  var MF_SELECTS = { status: "mentorStatusFilter", type: "mentorTypeFilter", industry: "mentorIndustryFilter", expertise: "mentorExpertiseFilter" };
  function mfSyncControls() {
    MF_KEYS.forEach(function (k) { if ($(MF_SELECTS[k])) $(MF_SELECTS[k]).value = mentorFilter[k]; });
    if ($("mfCapacity")) $("mfCapacity").value = mentorFilter.availOnly ? "yes" : "";
    if ($("mentorAvailOnly")) $("mentorAvailOnly").checked = mentorFilter.availOnly;
  }
  function mfSave() {
    if (!mentorGrid || !mentorGrid.saveFilters) return;
    var f = { availOnly: mentorFilter.availOnly };
    MF_KEYS.forEach(function (k) { f[k] = mentorFilter[k]; });
    mentorGrid.saveFilters(f);
  }
  function mfActive() {
    var out = MF_KEYS.filter(function (k) { return mentorFilter[k]; })
      .map(function (k) { return { key: k, label: MF_LABELS[k] + ": " + mentorFilter[k], el: $(MF_SELECTS[k]) }; });
    if (mentorFilter.availOnly) out.push({ key: "availOnly", label: "Capacity: Has capacity", el: $("mfCapacity") });
    return out;
  }
  function mfClearAll() { MF_KEYS.forEach(function (k) { mentorFilter[k] = ""; }); mentorFilter.availOnly = false; mfSyncControls(); mfSave(); applyMentorFilter(); }
  var mfReady = false;
  function mfSetup() {
    if (mfReady || !uiOn()) return;
    mfReady = true;
    var controls = document.querySelector("#mentorModal .mentor-controls"), search = $("mentorSearch");
    // Capacity: Any / Has capacity, a drop-down in place of the check box.
    var avail = document.querySelector("#mentorModal .mentor-availonly");
    if (avail) avail.style.display = "none";
    var cap = document.createElement("select"); cap.id = "mfCapacity"; cap.setAttribute("aria-label", "Filter by capacity");
    cap.appendChild(new Option("Capacity: Any", "")); cap.appendChild(new Option("Has capacity", "yes"));
    cap.value = mentorFilter.availOnly ? "yes" : "";
    cap.addEventListener("change", function () { mentorFilter.availOnly = cap.value === "yes"; mfSave(); applyMentorFilter(); });
    controls.appendChild(cap);
    controls.appendChild(search);    // filters first, then search (UI-5)
    search.value = ""; mentorFilter.q = "";
    search.placeholder = "Search every column";
    var clear = document.createElement("button"); clear.type = "button";
    clear.className = "cbm-button cbm-button--secondary"; clear.id = "mfSearchClear"; clear.textContent = "Clear";
    clear.addEventListener("click", function () { search.value = ""; mentorFilter.q = ""; applyMentorFilter(); search.focus(); });
    controls.appendChild(clear);
    // Clear filters, beside the filters (UI-31 revision 0.34: no chips).
    var chips = document.createElement("span"); chips.id = "mfChips";
    controls.insertBefore(chips, search);
    MF_KEYS.forEach(function (k) { if ($(MF_SELECTS[k])) $(MF_SELECTS[k]).addEventListener("change", mfSave); });
  }
  function mfAfterRows(pool) {
    CBMGrid.filterChips($("mfChips"), mfActive(), function (k) {
      if (k === "availOnly") mentorFilter.availOnly = false; else mentorFilter[k] = "";
      mfSyncControls(); mfSave(); applyMentorFilter();
    }, mfClearAll);
    var words = CBMGrid.queryWords(mentorFilter.q || ""), seen = 0;
    var tb = $("mentorTbody");
    Array.prototype.slice.call(tb.rows).forEach(function (tr) {
      if (tr.querySelector(".mentor-empty")) { tr.remove(); return; }
      if (words.length && !CBMGrid.rowMatches(tr, words)) { tr.remove(); return; }
      if (words.length) CBMGrid.highlightRow(tr, words);
      seen++;
    });
    var noun = "mentor|mentors";
    $("mentorCount").textContent = CBMGrid.countText(seen, pool, noun) +
      (reviewMetricsAvailable ? "" : " — client counts unavailable (your account can't read engagements)");
    if (seen) return;
    // UI-29: what was searched, with the ways out.
    var q = (mentorFilter.q || "").trim(), act = mfActive();
    var tr = document.createElement("tr"), td = document.createElement("td");
    td.colSpan = 13; td.className = "mentor-empty";
    if (!q && !act.length) td.textContent = "No mentors yet.";
    else {
      td.textContent = "No mentors match" + (q ? " \u201c" + q + "\u201d" : "") +
        (act.length ? (q ? " with " : " ") + act.map(function (a) { return a.label; }).join(" and ") : "") + ". ";
      if (q) {
        var cs = document.createElement("button"); cs.type = "button"; cs.className = "cbm-button cbm-button--secondary"; cs.textContent = "Clear search";
        cs.addEventListener("click", function () { $("mentorSearch").value = ""; mentorFilter.q = ""; applyMentorFilter(); });
        td.appendChild(cs);
      }
      if (act.length) {
        var cf = document.createElement("button"); cf.type = "button"; cf.className = "cbm-button cbm-button--secondary"; cf.textContent = "Clear filters";
        cf.addEventListener("click", mfClearAll);
        td.appendChild(cf);
      }
    }
    tr.setAttribute("data-cbm-norow", "");
    tr.appendChild(td); tb.appendChild(tr);
  }

  function applyMentorFilter() {
    var q = mentorFilter.q.trim().toLowerCase();
    if (uiOn()) { mfSetup(); q = ""; }
    var pool = mentorPool();
    var rows = pool.filter(function (m) {
      if (q && mentorHaystack(m).indexOf(q) < 0) return false;
      if (mentorFilter.status && m.status !== mentorFilter.status) return false;
      if (mentorFilter.type && mentorTypes(m).indexOf(mentorFilter.type) < 0) return false;
      if (mentorFilter.industry && (m.industryExperience || []).indexOf(mentorFilter.industry) < 0) return false;
      if (mentorFilter.expertise && (m.expertise || []).indexOf(mentorFilter.expertise) < 0) return false;
      if (mentorFilter.availOnly && !mentorHasCapacity(m)) return false;
      return true;
    });
    ensureMentorGrid();
    if (window.CBMGrid) rows = CBMGrid.sortBy(rows, mentorKeys(), sortVal);
    renderMentorRows(rows);
    if (uiOn()) mfAfterRows(pool.length);
    else $("mentorCount").textContent =
      "Showing " + rows.length + " of " + pool.length + " mentors" +
      (reviewMetricsAvailable ? "" :
        " — client counts unavailable (your account can't read engagements)");
    if (mentorGrid) mentorGrid.refresh();
  }

  function renderMentorRows(rows) {
    var tb = $("mentorTbody");
    tb.innerHTML = "";
    if (!rows.length) {
      var tr = document.createElement("tr");
      var td = document.createElement("td");
      td.colSpan = 13;
      td.className = "mentor-empty";
      td.textContent = "No mentors match the current filters.";
      tr.appendChild(td);
      tb.appendChild(tr);
      return;
    }
    rows.forEach(function (m) {
      var tr = document.createElement("tr");
      // The name opens the read-only mentor detail popup (every field value).
      var nameTd = document.createElement("td");
      nameTd.className = "mentor-name-cell";
      var nameBtn = document.createElement("button");
      nameBtn.type = "button";
      nameBtn.className = "mentor-name-link";
      nameBtn.textContent = m.name || "(unnamed)";
      nameBtn.addEventListener("click", function () { openMentorDetail(m); });
      nameTd.appendChild(nameBtn);
      // Opened from an engagement: a mentor who declined THAT client says so.
      var dcl = mentorReviewCtx ? declineOf(mentorReviewCtx.eng.id, m.id) : null;
      if (dcl) nameTd.appendChild(declinedWord(dcl));
      tr.appendChild(nameTd);
      tr.appendChild(cell(m.status || "—"));
      var types = mentorTypes(m);
      tr.appendChild(cell(types.length ? types.join(", ") : "—"));
      tr.appendChild(cell(m.acceptingNewClients ? "Yes" : "No"));
      // Client counts are app-computed from CEngagement (Active/Assigned/Pending
      // Acceptance/On-Hold = active); Available = Max − Active; Max is the stored
      // maximumClientCapacity exactly as on the CRM record (blank there = blank here).
      // CoMentors = active engagements where this mentor is a non-primary
      // (additionalMentors) mentor — not part of Active or Available.
      tr.appendChild(cell(numText(m.activeClients), "num"));
      tr.appendChild(cell(numText(m.coMentorClients), "num"));
      tr.appendChild(cell(numText(m.maxCapacity), "num"));
      tr.appendChild(cell(m.availableCapacity === -1 ? "Unlimited" : numText(m.availableCapacity), "num"));
      tr.appendChild(cell(numText(m.assignedLast30), "num"));
      // The mentor-side stamp (CMentorProfile.lastClientAssignedDate, written by
      // Assign/Reassign). "—" covers both "never" and "the CRM field isn't built
      // yet" — the count columns beside it are what say whether they have clients.
      tr.appendChild(cell(formatDate(m.lastClientAssigned) || "—", "date"));
      tr.appendChild(cell(numText(m.lifetimeClients), "num"));
      var ieTd = document.createElement("td"); ieTd.appendChild(chipRow(m.industryExperience)); tr.appendChild(ieTd);
      var exTd = document.createElement("td"); exTd.appendChild(chipRow(m.expertise)); tr.appendChild(exTd);
      tb.appendChild(tr);
    });
  }

  function cell(text, cls) {
    var td = document.createElement("td");
    if (cls) td.className = cls;
    td.textContent = text;
    return td;
  }

  function numText(v) { return v == null ? "—" : String(v); }

  // When the review modal is opened FROM an engagement's Assign/Reassign flow
  // it carries that engagement, so the detail popup's footer button can
  // complete the assignment (Doug's ruling 2026-09-01). The toolbar button
  // passes a click Event, which has no .eng — i.e. an unscoped browse.
  var mentorReviewCtx = null;   // { tr, eng, mode } | null

  async function openMentorReview(ctx) {
    mentorReviewCtx = (ctx && ctx.eng) ? ctx : null;
    $("mentorModalTitle").textContent = mentorReviewCtx
      ? (mentorReviewCtx.mode === "reassign" ? "Reassign" : "Assign") + " \u201c" +
        (mentorReviewCtx.eng.name || "engagement") + "\u201d \u2014 Available Mentors"
      : "Available Mentors";
    clearNotice();
    // The window opens at once; on the first open its grid shows the spinner
    // while the roster loads.
    show($("mentorModal"));
    try {
      if (!reviewMentors.length) {
        var res = await busyOver($("mentorTable").parentElement, api("/mentors?all=true"));
        reviewMentors = res.mentors || [];
        reviewMetricsAvailable = res.metricsAvailable !== false;
        reviewMentorTypes = res.mentorTypeOptions || [];
      }
      fillFilterSelect($("mentorStatusFilter"),
        distinct(function (m) { return [m.status]; }), "All statuses");
      // Reflect the default/persisted status filter in the dropdown.
      $("mentorStatusFilter").value = mentorFilter.status;
      fillFilterSelect($("mentorTypeFilter"),
        withOptions(reviewMentorTypes, distinct(function (m) { return mentorTypes(m); })),
        "All types");
      $("mentorTypeFilter").value = mentorFilter.type;
      fillFilterSelect($("mentorIndustryFilter"),
        distinct(function (m) { return m.industryExperience || []; }), "All industry experience");
      fillFilterSelect($("mentorExpertiseFilter"),
        distinct(function (m) { return m.expertise || []; }), "All areas of expertise");
      applyMentorFilter();
      $("mentorSearch").focus();
    } catch (e) {
      hide($("mentorModal"));
      if (e.status === 401) { showLogin(); return; }
      notice(e.message, "error");
    }
  }

  // --- Mentor detail popup ---------------------------------------------------
  // Click a name in the Available Mentors list -> a read-only popup of ALL the
  // mentor's field values (the CRM's own detail layout + Contact + Other
  // fields), served by /mentors/{id}/detail as the signed-in user. The footer
  // button completes the assignment when the list was opened from an
  // engagement's Assign/Reassign flow (Doug's ruling 2026-09-01); view-only
  // otherwise — editing stays in Mentor Administration.
  var mentorDetailCurrent = null;   // the roster row the popup is showing

  function mentorDetailMsg(text, kind) {
    var m = $("mentorDetailMsg");
    m.textContent = text || "";
    m.className = "modal__msg" + (kind ? " is-" + kind : "");
  }

  function renderMentorDetailStats(m) {
    var bits = [
      ["Active", numText(m.activeClients)],
      ["CoMentors", numText(m.coMentorClients)],
      ["Max", numText(m.maxCapacity)],
      ["Available", m.availableCapacity === -1 ? "Unlimited" : numText(m.availableCapacity)],
      ["Assigned 30d", numText(m.assignedLast30)],
      ["Last assigned", formatDate(m.lastClientAssigned) || "\u2014"],
    ];
    var wrap = $("mentorDetailStats");
    wrap.innerHTML = "";
    bits.forEach(function (b) {
      var s = document.createElement("span");
      s.className = "mentor-detail-stat";
      var lab = document.createElement("small"); lab.textContent = b[0];
      var val = document.createElement("strong"); val.textContent = b[1];
      s.appendChild(lab); s.appendChild(val);
      wrap.appendChild(s);
    });
  }

  async function openMentorDetail(m) {
    mentorDetailCurrent = m;
    $("mentorDetailTitle").textContent = m.name || "(unnamed)";
    var chip = $("mentorDetailStatus");
    chip.textContent = m.status || "";
    chip.hidden = !m.status;
    renderMentorDetailStats(m);
    mentorDetailMsg("");
    hide($("mentorDetailError"));
    $("mentorDetailPanels").innerHTML = "";
    $("mentorDetailAssignBtn").textContent =
      mentorReviewCtx && mentorReviewCtx.mode === "reassign"
        ? "Reassign to this mentor" : "Assign this mentor";
    show($("mentorDetailModal"));
    if (mentorViewOn()) { await openMentorView(m); return; }
    try {
      var d = await api("/mentors/" + encodeURIComponent(m.id) + "/detail");
      if (mentorDetailCurrent !== m) return;   // another row opened meanwhile
      if (!window.CBMDirRender) throw new Error("The detail renderer did not load \u2014 hard-refresh the page.");
      CBMDirRender.panelsInto($("mentorDetailPanels"), d.panels, { showEmpty: true });
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      var err = $("mentorDetailError");
      err.textContent = e.message;
      show(err);
    }
  }

  // The designed View screen (UI-25, UI_PILOT): the same screen as Mentor
  // Administration's, view-only (editing stays there by ruling), with a
  // button that opens the mentor there. The client count is the roster row's,
  // so the pop-up and the list agree. The pop-up's own header facts give way
  // to the View screen's header.
  function mentorViewOn() { return document.body.classList.contains("cbm-ui-pilot") && !!window.CBMView; }
  async function openMentorView(m) {
    $("mentorDetailTitle").textContent = "Mentor";
    hide($("mentorDetailStatus")); $("mentorDetailStats").innerHTML = "";
    try {
      var v = await api("/mentors/" + encodeURIComponent(m.id) + "/view");
      if (mentorDetailCurrent !== m) return;   // another row opened meanwhile
      var counted = m.activeClients != null;
      if (counted) {
        var cap = m.maxCapacity, noun = cap === 1 ? "client" : "clients";
        var line = cap == null || cap === -1 ? m.activeClients + " " + (m.activeClients === 1 ? "client" : "clients")
          : m.activeClients + " of " + cap + " " + noun;
        (v.facts || []).forEach(function (f) { if (f.name === "clients") f.value = line; });
        if (!(v.facts || []).some(function (f) { return f.name === "clients"; })) v.facts.splice(1, 0, { name: "clients", value: line });
        (v.groups || []).forEach(function (g) { g.items.forEach(function (it) {
          if (it.name === "maximumClientCapacity") it.value = { n: m.activeClients, of: cap, noun: "client|clients" };
        }); });
      }
      var open = document.createElement("a");
      open.className = "cbm-button cbm-button--secondary";
      open.href = "/mentoradmin/?mentor=" + encodeURIComponent(m.id);
      open.target = "cbm-mentoradmin"; open.rel = "noopener";
      open.textContent = "Open in Mentor Administration";
      CBMView.render($("mentorDetailPanels"), v, { extraActions: open });
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      var err = $("mentorDetailError");
      err.textContent = e.message;
      show(err);
    }
  }

  // Confirm wrapper for a reassignment started from the detail popup — the
  // same wording the picker card carries, then the existing reassign path.
  // The one added sentence when the chosen mentor declined this client.
  function declinedNote(eng, mentorProfileId) {
    var d = declineOf(eng && eng.id, mentorProfileId);
    return d ? " " + declinedSentence(mentorNameById(mentorProfileId, d.mentorName), d) : "";
  }

  // Ruling D10: a reassign from Assignment Declined asks the new mentor to
  // accept. From every other status the reassign leaves the status alone.
  var STATUS_ASSIGNMENT_DECLINED = "Assignment Declined";
  function restartNote(eng) {
    return eng && eng.status === STATUS_ASSIGNMENT_DECLINED
      ? " The new mentor will be asked to accept this client." : "";
  }

  function doReassign(tr, eng, mentorProfileId, mentorLabel) {
    showConfirmModal({
      title: "Reassign \u201c" + (eng.name || "this engagement") + "\u201d to " + mentorLabel + "?",
      body: "Current mentor: " + (eng.mentorName || "unknown") + ". The engagement, " +
        "its contacts, client records, and sessions all move to the new mentor, " +
        "and the change is recorded in the engagement's history." + restartNote(eng) +
        declinedNote(eng, mentorProfileId),
      confirmLabel: "Reassign",
    }, function () { performReassign(tr, eng, mentorProfileId); });
  }

  // Never disabled, never hidden: without an engagement in context the click
  // explains how to get one (Doug's buttons ruling).
  $("mentorDetailAssignBtn").addEventListener("click", function () {
    var m = mentorDetailCurrent;
    if (!m) return;
    var ctx = mentorReviewCtx;
    if (!ctx) {
      mentorDetailMsg(
        "To assign this mentor, start from the engagement: use its Assign " +
        "dropdown (or right-click the row \u2192 Assign/Reassign mentor) and choose " +
        "\u201cBrowse the full mentor list\u2026\u201d.", "error");
      return;
    }
    if (ctx.mode === "reassign" && m.id === ctx.eng.mentorId) {
      mentorDetailMsg((m.name || "This mentor") + " is already this engagement's mentor.", "error");
      return;
    }
    hide($("mentorDetailModal"));
    hide($("mentorModal"));
    // From the Mentor match tab: close the engagement popup so the grid shows
    // the result of the assignment.
    if (ctx.fromMatch) { mentorReviewCtx = null; closeModal(true); }
    if (ctx.mode === "reassign") doReassign(ctx.tr, ctx.eng, m.id, m.name);
    else doAssign(ctx.tr, ctx.eng, m.id, m.name || "this mentor");
  });

  $("reviewMentorsBtn").addEventListener("click", openMentorReview);
  $("mentorSearch").addEventListener("input", function () {
    mentorFilter.q = this.value; applyMentorFilter();
  });
  $("mentorStatusFilter").addEventListener("change", function () {
    mentorFilter.status = this.value; applyMentorFilter();
  });
  $("mentorTypeFilter").addEventListener("change", function () {
    mentorFilter.type = this.value; applyMentorFilter();
  });
  $("mentorIndustryFilter").addEventListener("change", function () {
    mentorFilter.industry = this.value; applyMentorFilter();
  });
  $("mentorExpertiseFilter").addEventListener("change", function () {
    mentorFilter.expertise = this.value; applyMentorFilter();
  });
  $("mentorAvailOnly").addEventListener("change", function () {
    mentorFilter.availOnly = this.checked; applyMentorFilter();
  });
  function doAssign(tr, eng, mentorProfileId, mentorLabel) {
    if (!mentorProfileId) return;
    showConfirmModal({
      title: "Assign “" + (eng.name || "this engagement") + "” to " + mentorLabel + "?",
      body: "This sets the engagement to “Pending Acceptance” and reassigns its " +
        "contact(s) and client records to the mentor's user." + declinedNote(eng, mentorProfileId),
      confirmLabel: "Assign",
    }, function () { performAssign(tr, eng, mentorProfileId); });
  }

  async function performAssign(tr, eng, mentorProfileId) {
    clearNotice();
    // `tr` can be absent when the action was started from the detail popup and
    // the row has since been filtered out of the grid (performReassign has
    // always guarded this; performAssign threw).
    if (tr) tr.classList.add("row-busy");
    try {
      var res = await api("/engagements/" + encodeURIComponent(eng.id) + "/assign", {
        method: "POST",
        body: JSON.stringify({ mentorProfileId: mentorProfileId }),
      });
      // Re-fetch so the grid reflects the current filter (the engagement is now
      // Pending Acceptance — it stays if that status is selected, else drops off).
      await reloadEngagements();
      // repaired = the engagement already had THIS mentor (a previous attempt
      // died mid re-homing); the server re-ran the re-homing instead of a 400.
      var summary = res.repaired
        ? "Finished the earlier assignment of “" + (eng.name || "engagement") +
          "” to " + res.mentorName + " (repair run — " + res.contactsUpdated +
          " contact(s)" +
          (res.clientProfileUpdated ? ", client profile" : "") +
          (res.accountUpdated ? ", account" : "") + " re-homed)."
        : "Assigned “" + (eng.name || "engagement") + "” to " + res.mentorName +
          " — status now Pending Acceptance (" + res.contactsUpdated + " contact(s)" +
          (res.clientProfileUpdated ? ", client profile" : "") +
          (res.accountUpdated ? ", account" : "") + " reassigned).";
      var errs = res.reassignmentErrors || [];
      if (errs.length) {
        // The engagement WAS assigned, but some related records didn't re-home —
        // tell the staffer exactly which, so they can fix them in the CRM.
        notice(
          summary + " ⚠ " + errs.length + " related record(s) could not be reassigned: " +
          errs.map(function (e) { return e.entity; }).join(", ") +
          ". The assignment itself succeeded; reassign those records in the CRM.",
          "error"
        );
      } else {
        notice(summary, "success");
      }
      // Offer the assignment-notice email to the mentor: the standard compose
      // dialog, To = the mentor's CBM address, with the MentorAssignmentNotice
      // template pre-applied. Best-effort — a missing/erroring template just
      // leaves the blank compose, and when app-sending is unavailable
      // (Gmail integration off / no mailbox) nothing opens.
      // NOT on a repair run: the mentor was notified at the original
      // assignment — a repair only re-applies their record access.
      if (window.CBMQuickMail && !res.repaired) {
        var mentor = mentors.filter(function (m) { return m.id === mentorProfileId; })[0];
        CBMQuickMail.composeIfEnabled(
          (mentor && mentor.cbmEmail) || "",
          { template: "MentorAssignmentNotice" }
        );
      }
    } catch (e) {
      if (tr) tr.classList.remove("row-busy");
      if (e.status === 401) { showLogin(); return; }
      if (e.status === 400) {
        // Rejected as stale (already assigned / no longer Submitted) or an
        // ineligible mentor — re-fetch so this grid stops showing the old state.
        try { await reloadEngagements(); } catch (_) { /* keep the error notice */ }
      }
      notice(e.message, "error");
    }
  }

  // --- Repair assignment -----------------------------------------------------
  // The UI door to the server's repair run (P1-9): re-assigning the SAME
  // mentor re-executes the idempotent re-homing — merging the mentor's (and
  // co-mentors') users back onto the engagement's contacts, client profile,
  // and company. The fix for "the mentor can't attach a client contact as a
  // session attendee" (edit-on-the-foreign-record 403, Anthony Sacco
  // 2026-07-20) and any other half-applied assignment, without touching the
  // engagement's status or date, and without a notice email.
  function repairAssignment(tr, eng) {
    showConfirmModal({
      title: "Repair the assignment of “" + (eng.name || "this engagement") + "”?",
      body: "Re-applies " + (eng.mentorName || "the assigned mentor") + "'s " +
        "access to the engagement's contacts, client profile, and company " +
        "(fixes permission errors like a mentor being unable to add a client " +
        "contact to a session). The mentor, status, and assigned date are " +
        "unchanged, and no notice email is sent.",
      confirmLabel: "Repair",
    }, function () { performAssign(tr, eng, eng.mentorId); });
  }

  // --- Reassign Mentor -------------------------------------------------------

  function rowFor(engId) {
    return document.querySelector('#engBody tr[data-eng-id="' + engId + '"]');
  }

  // The toolbar button acts on the selected row; never disabled — a click
  // without the needed state explains itself (Doug's ruling).
  $("reassignBtn").addEventListener("click", function () {
    var eng = selectedEngagement();
    if (!eng) {
      notice("Click an engagement row to select it, then press Reassign Mentor "
        + "(or right-click the row).", "error");
      return;
    }
    if (!eng.mentorId) {
      notice("“" + (eng.name || "This engagement") + "” has no mentor yet — "
        + "use its Assign dropdown (or right-click → Assign mentor) instead.", "error");
      return;
    }
    openMentorPicker(rowFor(eng.id), eng, "reassign");
  });

  // Mentor picker dialog (assign for unassigned rows, reassign for assigned).
  function openMentorPicker(tr, eng, mode) {
    var overlay = document.createElement("div");
    overlay.className = "modal-overlay"; overlay.id = "mentorPickModal";
    var card = document.createElement("div"); card.className = "modal-card";

    var h = document.createElement("h3");
    h.textContent = (mode === "reassign" ? "Reassign" : "Assign") + " “" +
      (eng.name || "this engagement") + "”";
    card.appendChild(h);
    var p = document.createElement("p");
    p.textContent = mode === "reassign"
      ? "Current mentor: " + (eng.mentorName || "unknown") + ". Choose the new " +
        "primary mentor — the engagement, its contacts, client records, and " +
        "sessions all move to them, and the change is recorded in the " +
        "engagement's history." + restartNote(eng)
      : "Choose the mentor for this engagement.";
    card.appendChild(p);

    var select = document.createElement("select");
    select.className = "mentor-pick-select";
    select.appendChild(new Option("Select a mentor…", ""));
    mentors.forEach(function (m) {
      if (mode === "reassign" && m.id === eng.mentorId) return;
      var label = m.name;
      if (typeof m.availableCapacity === "number" && m.availableCapacity >= 0) {
        label += " (capacity " + m.availableCapacity + ")";
      }
      var dcl = declineOf(eng.id, m.id);
      if (dcl) label += " \u2014 " + declinedMark(dcl);
      select.appendChild(new Option(label, m.id));
    });
    card.appendChild(select);

    // The full roster browser, scoped to this engagement — from there a
    // mentor's name opens their detail popup, whose footer button completes
    // this same assignment.
    var browse = document.createElement("button");
    browse.type = "button"; browse.className = "mentor-browse-link";
    browse.textContent = "Browse the full mentor list\u2026";
    browse.addEventListener("click", function () {
      close();
      openMentorReview({ tr: tr, eng: eng, mode: mode });
    });
    card.appendChild(browse);

    var err = document.createElement("p");
    err.className = "form-error"; err.hidden = true;
    card.appendChild(err);

    var actions = document.createElement("div"); actions.className = "modal-actions";
    var cancel = document.createElement("button"); cancel.type = "button";
    cancel.className = "cbm-button cbm-button--secondary"; cancel.textContent = "Cancel";
    var ok = document.createElement("button"); ok.type = "button";
    ok.className = "cbm-button";
    ok.textContent = mode === "reassign" ? "Reassign" : "Assign";
    function close() { overlay.remove(); document.removeEventListener("keydown", onKey); }
    function onKey(e) { if (e.key === "Escape") close(); }
    cancel.addEventListener("click", close);
    overlay.addEventListener("click", function (e) { if (e.target === overlay) close(); });
    document.addEventListener("keydown", onKey);
    ok.addEventListener("click", function () {
      if (!select.value) {
        err.textContent = "Select a mentor first.";
        err.hidden = false;
        select.focus();
        return;
      }
      var mentorId = select.value;
      close();
      if (declineOf(eng.id, mentorId)) {
        // A mentor who declined this client stays selectable (UI-8); the
        // usual confirmation says so before anything is written.
        if (mode === "reassign") doReassign(tr, eng, mentorId, mentorNameById(mentorId));
        else doAssign(tr, eng, mentorId, mentorNameById(mentorId));
        return;
      }
      if (mode === "reassign") performReassign(tr, eng, mentorId);
      else performAssign(tr, eng, mentorId);
    });
    actions.appendChild(cancel); actions.appendChild(ok); card.appendChild(actions);
    overlay.appendChild(card); document.body.appendChild(overlay);
    select.focus();
  }

  async function performReassign(tr, eng, mentorProfileId) {
    clearNotice();
    if (tr) tr.classList.add("row-busy");
    try {
      var res = await api("/engagements/" + encodeURIComponent(eng.id) + "/reassign", {
        method: "POST",
        body: JSON.stringify({ mentorProfileId: mentorProfileId }),
      });
      await reloadEngagements();
      var summary =
        "Reassigned “" + (eng.name || "engagement") + "” from " +
        (res.oldMentorName || "the previous mentor") + " to " + res.mentorName +
        " (" + res.contactsUpdated + " contact(s)" +
        (res.clientProfileUpdated ? ", client profile" : "") +
        (res.accountUpdated ? ", company" : "") +
        ", " + res.sessionsUpdated + " of " + res.sessionsTotal + " session(s) moved)." +
        (res.acceptanceRestarted ? " The status is now " + res.engagementStatus +
          ": the new mentor is asked to accept." : "");
      var errs = res.reassignmentErrors || [];
      if (errs.length) {
        notice(
          summary + " ⚠ " + errs.length + " related record(s) could not be re-homed: " +
          errs.map(function (e) { return e.entity; }).join(", ") +
          ". The mentor change itself succeeded; fix those records in the CRM.",
          "error"
        );
      } else {
        notice(summary, "success");
      }
      // Same follow-up as an initial assignment: offer the assignment-notice
      // email to the NEW mentor (silent fallbacks — see performAssign).
      if (window.CBMQuickMail) {
        var mentor = mentors.filter(function (m) { return m.id === mentorProfileId; })[0];
        CBMQuickMail.composeIfEnabled(
          (mentor && mentor.cbmEmail) || "",
          { template: "MentorAssignmentNotice" }
        );
      }
    } catch (e) {
      if (tr) tr.classList.remove("row-busy");
      if (e.status === 401) { showLogin(); return; }
      if (e.status === 400) {
        try { await reloadEngagements(); } catch (_) { /* keep the error notice */ }
      }
      notice(e.message, "error");
    }
  }

  // --- row context menu ------------------------------------------------------
  // Right-click covers everything the buttons can do for a row.
  function rowMenuItems(tr, eng) {
    var items = [
      { label: "View details", action: function () { openDetail(eng.id); } },
    ];
    if (eng.mentorId) {
      items.push({
        label: "Reassign mentor…",
        action: function () { openMentorPicker(tr, eng, "reassign"); },
      });
      items.push({
        label: "Repair assignment…",
        action: function () { repairAssignment(tr, eng); },
      });
    } else {
      items.push({
        label: "Assign mentor…",
        action: function () { openMentorPicker(tr, eng, "assign"); },
      });
    }
    items.push({
      label: "Edit notes",
      action: function () {
        var view = tr.querySelector(".notes-view");
        if (view) view.click();
      },
    });
    items.push({ label: "Refresh list", action: loadData });
    return items;
  }

  function closeContextMenu() {
    var m = document.getElementById("ctxMenu");
    if (m) m.remove();
  }

  function showContextMenu(x, y, items) {
    closeContextMenu();
    var menu = document.createElement("div");
    menu.id = "ctxMenu"; menu.className = "ctx-menu";
    menu.setAttribute("role", "menu");
    items.forEach(function (it) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "ctx-menu__item";
      b.setAttribute("role", "menuitem");
      b.textContent = it.label;
      b.addEventListener("click", function () { closeContextMenu(); it.action(); });
      menu.appendChild(b);
    });
    document.body.appendChild(menu);
    // Keep the menu inside the viewport.
    var mw = menu.offsetWidth, mh = menu.offsetHeight;
    menu.style.left = Math.min(x, window.innerWidth - mw - 8) + "px";
    menu.style.top = Math.min(y, window.innerHeight - mh - 8) + "px";
  }

  document.addEventListener("click", closeContextMenu);
  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") closeContextMenu();
  });

  // Styled confirm dialog — matches the modal-card popups used elsewhere in the
  // app (e.g. Mentor Administration) instead of the browser's native confirm().
  function showConfirmModal(opts, onConfirm) {
    var prev = document.getElementById("confirmModal");
    if (prev) prev.remove();
    var overlay = document.createElement("div");
    overlay.id = "confirmModal"; overlay.className = "modal-overlay";
    var card = document.createElement("div"); card.className = "modal-card";
    var h = document.createElement("h3"); h.textContent = opts.title; card.appendChild(h);
    if (opts.body) { var p = document.createElement("p"); p.textContent = opts.body; card.appendChild(p); }
    var actions = document.createElement("div"); actions.className = "modal-actions";
    var cancel = document.createElement("button"); cancel.type = "button";
    cancel.className = "cbm-button cbm-button--secondary"; cancel.textContent = opts.cancelLabel || "Cancel";
    var ok = document.createElement("button"); ok.type = "button";
    ok.className = "cbm-button"; ok.textContent = opts.confirmLabel || "Confirm";
    function close() { overlay.remove(); document.removeEventListener("keydown", onKey); }
    function onKey(e) { if (e.key === "Escape") close(); }
    cancel.addEventListener("click", close);
    ok.addEventListener("click", function () { close(); onConfirm(); });
    overlay.addEventListener("click", function (e) { if (e.target === overlay) close(); });
    document.addEventListener("keydown", onKey);
    actions.appendChild(cancel); actions.appendChild(ok); card.appendChild(actions);
    overlay.appendChild(card); document.body.appendChild(overlay);
    ok.focus();
  }

  // A deep link straight to one engagement's popup — `/assignments/?engagement=<id>`
  // — the address the Campaign Management Responses tab and alert emails use.
  // Read once at boot; a malformed id is ignored.
  function deepLinkedEngagement() {
    try {
      var v = (new URLSearchParams(location.search).get("engagement") || "").trim();
      return /^[A-Za-z0-9]{1,32}$/.test(v) ? v : null;
    } catch (_) { return null; }
  }

  // --- boot ---
  (async function init() {
    try {
      var user = await api("/session");
      showDashboard(user);
      var wanted = deepLinkedEngagement();
      if (wanted) openDetail(wanted).catch(function (e) { notice(e.message || "That engagement could not be opened.", "error"); });
    } catch (e) {
      bootFail(e);
    }
  })();
})();
