/* Mentor Admin — list (search/filter/sort) + per-mentor review & edit. */
(function () {
  "use strict";

  var API = "/mentoradmin/api";
  var mentors = [];
  var metricsAvailable = true;   // false = server couldn't read CEngagement
  var fieldSpec = [];      // [{name,label,type,group}]
  var fieldOptions = {};   // {fieldName: [options]}
  var current = null;      // the mentor being edited
  var listDirty = false;   // reload list after an edit
  var isAdmin = false;     // gates the Email Setup screen
  var docsEnabled = false; // GDRIVE_DOCS server-side: shows the Documents tab
  var analyticsEnabled = false; // ANALYTICS_ENABLED: shows the Analytics tab
  var integrityFaults = false; // INTEGRITY_DIGEST: shows the Login faults list
  var historyEnabled = false; // RECORD_HISTORY_TAB: shows the History tab
  var feedbackEnabled = false; // FEEDBACK_SURVEYS: shows the Feedback tab
  var feedbackOpen = null;     // ?response=<id>: open that response at once (an alert's link)
  var feedbackPanel = null;
  var ambassadorEnabled = false; // AMBASSADOR_PROGRAM: the read-only Ambassador tab
  var historyPanel = null;    // the CBMHistory panel for the open mentor
  var filter = { q: "", status: "", record: "", type: "" };

  // Permission-team assignment (Status tab). teamState = the current mentor's
  // {teams, assignedTeamIds, provisioned, available}; loaded lazily when the
  // Status tab is first opened. teamBaseline = the assigned set at load/save,
  // for unsaved-changes detection.
  var teamState = null;
  var teamsLoadedFor = null;
  var teamBaseline = "";
  var NO_LOGIN_TEAM_MSG = "The Mentor is not Active yet, and so cannot be assigned teams.";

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
      ? CBMBusy.fetch(API + path, opts)
      : fetch(API + path, opts));
    var data = null;
    try { data = await resp.json(); } catch (e) {}
    if (!resp.ok) {
      var msg = (data && data.detail) || ("Request failed (" + resp.status + ")");
      var extra = (msg && typeof msg === "object") ? msg : null;
      if (extra && typeof extra.message === "string") msg = extra.message;
      var err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
      err.status = resp.status;
      err.extra = extra;
      throw err;
    }
    return data;
  }

  // --- views ---
  // Not signed in: hand off to the portal, which brings the user back here
  // after login (single sign-on — this app has no login form of its own).
  function showLogin() {
    // Keep a digest deep link (?mentor= / ?faults=1) through the sign-in.
    location.href = "/?next=" + encodeURIComponent("/mentoradmin/" + location.search);
  }
  function showMessage(text) { hideAll(); $("msgText").textContent = text; show($("msgView")); }
  // On boot: 401 = not signed in (go sign in at the portal); 403 = signed in
  // but not entitled to this app (show the exact reason); anything else = the
  // server is down — say so.
  function bootFail(e) {
    if (e && e.status === 401) { showLogin(); return; }
    if (e && e.status === 403) { showMessage(e.message); return; }
    showMessage("The server isn't responding right now. Please try again in a moment.");
  }
  function hideAll() { hide($("msgView")); hide($("listView")); hide($("detailView")); hide($("setupView")); hide($("faultsView")); }
  function showList() { hideAll(); show($("listView")); }
  function showDetail() { hideAll(); show($("detailView")); }
  function showSetup() { hideAll(); show($("setupView")); }

  function setUser(user) {
    $("whoName").textContent = user.name || user.userName;
    isAdmin = !!user.isAdmin;
    docsEnabled = !!user.docsEnabled;
    analyticsEnabled = !!user.analyticsEnabled;
    historyEnabled = !!user.historyEnabled && !!window.CBMHistory;
    feedbackEnabled = !!user.feedbackEnabled && !!window.CBMFeedback;
    ambassadorEnabled = !!user.ambassadorEnabled;
    $("setupBtn").hidden = !isAdmin;
    integrityFaults = !!user.integrityFaults;
    $("faultsBtn").hidden = !integrityFaults;
    // Add a member (#102): shown when the MEMBER_ADD switch is on.
    $("addMemberBtn").hidden = !user.memberAdd;
  }

  function notice(elId, text, kind) {
    var n = $(elId); n.textContent = text;
    n.className = "ma__notice " + (kind === "error" ? "is-error" : kind === "warn" ? "is-warn" : "is-success");
    show(n); n.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function fillSelect(sel, values, placeholder) {
    var cur = sel.value; sel.innerHTML = "";
    sel.appendChild(new Option(placeholder, ""));
    values.forEach(function (v) { sel.appendChild(new Option(v, v)); });
    sel.value = cur;
  }

  $("logoutBtn").addEventListener("click", async function () {
    try { await api("/logout", { method: "POST" }); } catch (e) {}
    location.href = "/";  // back to the portal sign-in
  });
  $("refreshBtn").addEventListener("click", function () { loadMentors(); });
  function returnToList() { showList(); if (listDirty) { listDirty = false; loadMentors(); } }
  $("backBtn").addEventListener("click", function () {
    var changed = unsavedFieldLabels();
    if (changed.length) showDiscardModal(changed, returnToList);
    else returnToList();
  });
  $("search").addEventListener("input", function () { filter.q = this.value; renderTable(); });
  $("statusFilter").addEventListener("change", function () { filter.status = this.value; renderTable(); });
  $("recordFilter").addEventListener("change", function () { filter.record = this.value; renderTable(); });
  $("typeFilter").addEventListener("change", function () { filter.type = this.value; renderTable(); });
  $("setupBtn").addEventListener("click", function () { openSetup(); });
  $("faultsBtn").addEventListener("click", function () { openFaults(); });
  $("addMemberBtn").addEventListener("click", function () { openAddMember(); });
  $("faultsBackBtn").addEventListener("click", function () { showList(); });
  $("faultsRefreshBtn").addEventListener("click", function () { loadFaults(); });
  $("setupBackBtn").addEventListener("click", function () { showList(); });
  $("setupSaveBtn").addEventListener("click", function () { saveSetup(); });
  $("setupTestBtn").addEventListener("click", function () { testSetup(); });
  // Copy-to-clipboard for the scope strings in the setup guide.
  $("setupView").addEventListener("click", function (ev) {
    var btn = ev.target.closest && ev.target.closest(".ma__copy");
    if (!btn) return;
    var text = btn.getAttribute("data-copy") || "";
    var done = function () { btn.classList.add("is-copied"); btn.textContent = "✓"; setTimeout(function () { btn.classList.remove("is-copied"); btn.textContent = "⧉"; }, 1200); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, function () {});
    else { try { var t = document.createElement("textarea"); t.value = text; document.body.appendChild(t); t.select(); document.execCommand("copy"); document.body.removeChild(t); done(); } catch (e) {} }
  });

  // --- list ---
  async function bootList() {
    showList();
    // field spec/options loaded once (used by the detail form)
    var fieldsError = null;
    try {
      var f = await api("/fields"); fieldSpec = f.fields || []; fieldOptions = f.options || {};
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      fieldsError = e.message;
    }
    await loadMentors();  // hides listNotice on entry, so warn afterwards
    // Without the field spec the editor can't render — warn, but still show the
    // roster (read-only) rather than failing the whole view.
    if (fieldsError) {
      notice("listNotice", "Could not load the editable-field definitions, so mentor editing is unavailable. Refresh to retry. (" + fieldsError + ")", "error");
    }
  }

  async function loadMentors() {
    var ln = $("listNotice"); hide(ln);
    show($("loadingState")); hide($("mentorTable")); hide($("emptyState"));
    try {
      var res = await busyOver($("listView"), api("/mentors"));
      mentors = res.mentors || [];
      // False when the server couldn't read CEngagement (metric columns come
      // back blank) — noted on the count line so blanks aren't read as zeros.
      metricsAvailable = res.metricsAvailable !== false;
      fillSelect($("statusFilter"), distinct(function (m) { return [m.status]; }), "All statuses");
      fillSelect($("recordFilter"), distinct(function (m) { return [m.recordStatus]; }), "All record statuses");
      // Type filter = the CRM's full mentorType enum (every type selectable, not
      // just the ones in the roster), plus any stored value the enum no longer has.
      fillSelect($("typeFilter"),
        withOptions(res.mentorTypeOptions || [], distinct(function (m) { return [m.mentorType]; })),
        "All types");
      renderTable();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("listNotice", e.message, "error");
    } finally { hide($("loadingState")); }
  }

  function distinct(getList) {
    var set = {}; mentors.forEach(function (m) { getList(m).forEach(function (v) { if (v) set[v] = true; }); });
    return Object.keys(set).sort();
  }
  // CRM-declared options first (their order), then any row values not in the
  // declared list (e.g. a since-removed enum value still stored on a mentor).
  function withOptions(declared, found) {
    var out = (declared || []).slice();
    found.forEach(function (v) { if (out.indexOf(v) < 0) out.push(v); });
    return out;
  }
  // A spinner over a grid or panel while it waits on the server.
  function busyOver(el, promise) { return window.CBMBusy && CBMBusy.loading ? CBMBusy.loading(el, promise) : promise; }
  function haystack(m) { return [m.name, m.status, m.cbmEmail, m.mentorType, (m.expertise || []).join(" "), (m.focusAreas || []).join(" ")].join(" ").toLowerCase(); }
  // The value a roster column sorts by: Unlimited above every number in
  // Available, a blank count last whichever way (the shared grid's rule).
  function sortVal(m, k) {
    if (k === "availableCapacity") return m.availableCapacity === -1 ? Infinity : (typeof m.availableCapacity === "number" ? m.availableCapacity : null);
    if (k === "activeClients" || k === "maxCapacity" || k === "assignedLast30" || k === "lifetimeClients")
      return typeof m[k] === "number" ? m[k] : null;
    return m[k] == null ? "" : String(m[k]);
  }

  // The shared grid on the roster (prds/shared-grid-plan.md § 9): it holds
  // the sort; the rows are drawn here, after the search and filters.
  var ROSTER_DEFAULT = [{ col: "name", dir: "asc" }];
  var rosterGrid = null;
  function rosterKeys() { var k = rosterGrid ? rosterGrid.keys() : []; return k.length ? k : ROSTER_DEFAULT; }
  function ensureRosterGrid() {
    if (rosterGrid || !window.CBMGrid) return;
    rosterGrid = CBMGrid.enhance($("mentorTable"), { key: "mentoradmin.roster", sort: ROSTER_DEFAULT, onSort: function () { renderTable(); },
      // UI-31: the member's filters come back on the next visit.
      onFilters: uiOn() ? function (f) {
        if (!f || typeof f !== "object") return;
        filter.status = f.status || ""; filter.record = f.record || ""; filter.type = f.type || "";
        uiSyncSelects(); renderTable();
      } : undefined });
  }

  // --- UI-31 (UI_GRIDS): filters first, chips, a forgiving search over every
  // column shown with highlighting, a named count, memory, UI-29. -----------
  function uiOn() { return document.body.classList.contains("cbm-ui-grids") && window.CBMGrid && CBMGrid.filterChips; }
  var UI_FILTERS = [["status", "statusFilter", "Status"], ["record", "recordFilter", "Record"], ["type", "typeFilter", "Type"]];
  function uiSyncSelects() { UI_FILTERS.forEach(function (f) { if ($(f[1])) $(f[1]).value = filter[f[0]]; }); }
  function uiSave() { if (rosterGrid && rosterGrid.saveFilters) rosterGrid.saveFilters({ status: filter.status, record: filter.record, type: filter.type }); }
  function uiActive() { return UI_FILTERS.filter(function (f) { return filter[f[0]]; }); }
  var uiReady = false;
  function uiSetup() {
    if (uiReady || !uiOn()) return;
    uiReady = true;
    var controls = document.querySelector(".ma__controls"), search = $("search");
    controls.appendChild(search);   // filters first, then search (UI-5)
    search.value = ""; filter.q = "";
    search.placeholder = "Search every column";
    var clear = document.createElement("button"); clear.type = "button";
    clear.className = "cbm-button cbm-button--secondary"; clear.id = "uiSearchClear"; clear.textContent = "Clear";
    clear.addEventListener("click", function () { search.value = ""; filter.q = ""; renderTable(); search.focus(); });
    controls.appendChild(clear);
    // Clear filters, beside the filters (UI-31 revision 0.34: no chips).
    var chips = document.createElement("span"); chips.id = "uiChips";
    controls.insertBefore(chips, search);
    UI_FILTERS.forEach(function (f) { if ($(f[1])) $(f[1]).addEventListener("change", uiSave); });
  }
  function uiChips() {
    CBMGrid.filterChips($("uiChips"), uiActive().map(function (f) { return { key: f[0], label: f[2] + ": " + filter[f[0]], el: $(f[1]) }; }),
      function (k) { filter[k] = ""; uiSyncSelects(); uiSave(); renderTable(); },
      function () { filter.status = filter.record = filter.type = ""; uiSyncSelects(); uiSave(); renderTable(); });
  }
  function uiAfterRows(pool) {
    var words = CBMGrid.queryWords(filter.q || ""), seen = 0;
    Array.prototype.slice.call($("mentorBody").rows).forEach(function (tr) {
      if (words.length && !CBMGrid.rowMatches(tr, words)) { tr.remove(); return; }
      if (words.length) CBMGrid.highlightRow(tr, words);
      seen++;
    });
    var noun = "mentor|mentors";
    $("count").textContent = CBMGrid.countText(seen, pool, noun) +
      (metricsAvailable ? "" : " — client counts unavailable (your account can't read engagements)");
    if (!seen) uiEmpty(); else { hide($("emptyState")); show($("mentorTable")); }
  }
  // UI-29: what was searched, with the ways out.
  function uiEmpty() {
    hide($("mentorTable"));
    var e = $("emptyState"), q = (filter.q || "").trim(), act = uiActive();
    if (!q && !act.length) { e.textContent = "No mentors yet."; show(e); return; }
    e.textContent = "No mentors match" + (q ? " \u201c" + q + "\u201d" : "") +
      (act.length ? (q ? " with " : " ") + act.map(function (f) { return f[2] + ": " + filter[f[0]]; }).join(" and ") : "") + ". ";
    if (q) {
      var cs = document.createElement("button"); cs.type = "button"; cs.className = "cbm-button cbm-button--secondary"; cs.textContent = "Clear search";
      cs.addEventListener("click", function () { $("search").value = ""; filter.q = ""; renderTable(); });
      e.appendChild(cs);
    }
    if (act.length) {
      var cf = document.createElement("button"); cf.type = "button"; cf.className = "cbm-button cbm-button--secondary"; cf.textContent = "Clear filters";
      cf.addEventListener("click", function () { filter.status = filter.record = filter.type = ""; uiSyncSelects(); uiSave(); renderTable(); });
      e.appendChild(cf);
    }
    show(e);
  }

  function renderTable() {
    var q = filter.q.trim().toLowerCase();
    if (uiOn()) { uiSetup(); q = ""; }
    var rows = mentors.filter(function (m) {
      if (q && haystack(m).indexOf(q) < 0) return false;
      if (filter.status && m.status !== filter.status) return false;
      if (filter.record && m.recordStatus !== filter.record) return false;
      if (filter.type && m.mentorType !== filter.type) return false;
      return true;
    });
    ensureRosterGrid();
    rows = window.CBMGrid ? CBMGrid.sortBy(rows, rosterKeys(), sortVal) : rows;

    var tb = $("mentorBody"); tb.innerHTML = "";
    if (uiOn()) uiChips();
    else $("count").textContent = "Showing " + rows.length + " of " + mentors.length + " mentors" +
      (metricsAvailable ? "" : " — client counts unavailable (your account can't read engagements)");
    if (!rows.length) { if (uiOn()) { uiAfterRows(mentors.length); return; } show($("emptyState")); hide($("mentorTable")); return; }
    hide($("emptyState"));
    rows.forEach(function (m) {
      var tr = document.createElement("tr"); tr.className = "ma-row";
      var name = document.createElement("td");
      var link = document.createElement("button"); link.type = "button"; link.className = "name-link";
      link.textContent = m.name || "(unnamed)";
      link.addEventListener("click", function () { openMentor(m.id); });
      name.appendChild(link); tr.appendChild(name);
      tr.appendChild(cell(emailLink(m.cbmEmail)));
      tr.appendChild(cell(recordBadge(m.recordStatus)));
      tr.appendChild(cell(badge(m.status)));
      tr.appendChild(cell(m.mentorType || "—"));
      tr.appendChild(cell(fmtDate(m.createdAt)));
      // Client counts are app-computed from CEngagement (Active/Assigned/Pending
      // Acceptance/On-Hold = active); Available = Max Clients − Active Clients.
      tr.appendChild(cell(num(m.activeClients), "num"));
      tr.appendChild(cell(num(m.maxCapacity), "num"));
      tr.appendChild(cell(m.availableCapacity === -1 ? "Unlimited" : num(m.availableCapacity), "num"));
      tr.appendChild(cell(num(m.assignedLast30), "num"));
      tr.appendChild(cell(num(m.lifetimeClients), "num"));
      tb.appendChild(tr);
    });
    show($("mentorTable"));
    if (uiOn()) uiAfterRows(mentors.length);
  }
  function cell(content, cls) { var td = document.createElement("td"); if (cls) td.className = cls; if (content instanceof Node) td.appendChild(content); else td.textContent = content; return td; }
  // Clickable email: opens the app's quick-compose dialog (sends as the
  // signed-in user's CBM mailbox); falls back to mailto: when sending isn't
  // available. Shared widget: /shared/quickmail.js.
  function emailLink(email) {
    if (!email) return document.createTextNode("—");
    if (window.CBMQuickMail) return CBMQuickMail.emailLink(email);
    var a = document.createElement("a"); a.className = "email-link";
    a.href = "mailto:" + email; a.textContent = email;
    return a;
  }
  // The local day, as the profile shows it. A CRM stamp is UTC with no offset,
  // so its first ten characters are the UTC day: an evening create showed
  // tomorrow's date here (#102, 12-13-26). The shared formatter (UI-32) where
  // it is loaded; else the local day as YYYY-MM-DD.
  function fmtDate(v) {
    if (!v) return "—";
    if (window.CBMFormat && CBMFormat.date) return CBMFormat.date(v) || "—";
    var m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?$/.exec(String(v).trim());
    if (!m) return String(v).slice(0, 10);
    var d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +(m[6] || 0)));
    function p2(n) { return (n < 10 ? "0" : "") + n; }
    return d.getFullYear() + "-" + p2(d.getMonth() + 1) + "-" + p2(d.getDate());
  }
  function num(v) { return v == null ? "—" : String(v); }
  function badge(status) { var s = document.createElement("span"); s.className = "status-badge status-" + (status || "none"); s.textContent = status || "—"; return s; }
  function recordBadge(rs) {
    if (!rs) { var d = document.createElement("span"); d.className = "ro-muted"; d.textContent = "—"; return d; }
    var s = document.createElement("span"); s.className = "complete-badge complete-" + rs.toLowerCase(); s.textContent = rs; return s;
  }

  // --- detail / edit ---
  async function openMentor(id) {
    try {
      current = await busyOver($("listView"), api("/mentors/" + encodeURIComponent(id)));
    } catch (e) { if (e.status === 401) { showLogin(); return; } notice("listNotice", e.message, "error"); return; }
    // The detail GET self-heals a drifted recordStatus (persist-on-view). If it
    // changed the stored value, reload the grid on return so the Record column matches.
    var row = mentors.filter(function (m) { return m.id === id; })[0];
    if (row && current.recordStatus && row.recordStatus !== current.recordStatus) listDirty = true;
    $("detailName").textContent = current.name || "(unnamed mentor)";
    hide($("detailNotice"));
    // Team state is per-mentor and loaded lazily on the Status tab — clear it
    // so the newly opened mentor's teams are (re)fetched.
    teamState = null; teamsLoadedFor = null; teamBaseline = "";
    // Save may sit in the last mentor's Edit pop-up, which the form's redraw
    // removes: it goes back to the toolbar first.
    var bar = $("backBtn").parentNode.querySelector(".ma__actions");
    if (bar && !bar.contains($("saveBtn"))) bar.appendChild($("saveBtn"));
    renderReadonly(current);
    renderForm(current);
    pilotSetup(current);
    showDetail();
    window.scrollTo(0, 0);
  }

  // --- The designed View screen (UI-25, UI_PILOT; mentoradmin/views.py) ------
  // The record opens on a Details tab drawn by the shared CBMView from the
  // server's view payload. Edit opens a pop-up holding the form's own fields,
  // grouped in the View screen's order, saved by the same Save as before
  // (they stay inside #editForm, which Save reads); Permission teams are its
  // last section. With the switch off there is no view payload and the page
  // is the tabbed form, unchanged.
  var PILOT_SECTIONS = [
    ["Name", ["name", "firstName", "lastName"]],
    ["Contact and personal", ["cbmEmail", "emailAddress", "phoneNumber", "cLinkedInProfile", "addressStreet",
      "addressCity", "addressState", "addressPostalCode", "description"]],
    ["Mentoring now", ["mentorStatus", "mentorType", "acceptingNewClients", "maximumClientCapacity",
      "mentorPauseStartDate", "mentorPauseEndDate", "mentorStatusNotes"]],
    ["Expertise", ["areaOfExpertise", "industryExperience", "yearsOfExperience", "fluentLanguages", "boardPosition"]],
    ["Joining and compliance", ["mentorStartDate", "ethicsAgreementAccepted", "termsAccepted", "trainingCompleted",
      "felonyConfiction", "backgroundCheckCompleted", "trainingCompletionDate", "duesStatus", "duesPaymentDate",
      "duesRenewalDate", "backgroundCheckDate", "publicProfile", "cEmploymentStatus", "howDidYouHearAboutCBM"]],
    ["Departure", ["departureDate", "departureReason"]],
    ["About them", ["aboutMentor", "mentorProfessionalBio", "mentoringWhyInterested"]],
  ];
  var pilotPop = null;
  function pilotOn() { return !!(current && current.view && window.CBMView); }
  // The pop-up's labels say what the View screen says.
  var PILOT_LABELS = { cbmEmail: "Chapter email", emailAddress: "Personal email", cLinkedInProfile: "LinkedIn profile",
    addressStreet: "Home address", description: "Personal interests" };
  function pilotSetup(m) {
    pilotPop = null;
    if (!pilotOn()) { show($("readonly")); show($("detailName")); return; }
    hide($("readonly"));
    hide($("detailName"));   // the View screen's header names the mentor
    var form = $("editForm"), tabs = $("editTabs");
    // The field panels leave their tabs for the pop-up; the other tabs stay.
    var fieldGroups = {};
    fieldSpec.forEach(function (f) { fieldGroups[f.group] = true; });
    var specOf = {};
    fieldSpec.forEach(function (f) { specOf[f.name] = f; });
    var wraps = {};
    Array.prototype.forEach.call(form.querySelectorAll(".tab-row > *"), function (w) {
      var fld = w.matches("[data-field]") ? w : w.querySelector("[data-field]");
      if (fld) wraps[fld.dataset.field] = w;
      var lab = fld && PILOT_LABELS[fld.dataset.field] && w.querySelector("label");
      if (lab) lab.textContent = PILOT_LABELS[fld.dataset.field];
    });
    var team = form.querySelector('[data-panel="Status"]') && form.querySelector('[data-panel="Status"]').lastElementChild;
    var teamCtl = team && !team.classList.contains("tab-row") ? team : null;
    // The pop-up, inside the form so Save still reads every field.
    var pop = document.createElement("div"); pop.className = "ma__editpop"; pop.hidden = true;
    pop.setAttribute("role", "dialog"); pop.setAttribute("aria-modal", "true"); pop.setAttribute("aria-label", "Edit " + (m.name || "mentor"));
    var card = document.createElement("div"); card.className = "ma__editcard";
    var h = document.createElement("h2"); h.className = "ma__edittitle"; h.textContent = "Edit " + (m.name || "mentor");
    card.appendChild(h);
    var body = document.createElement("div"); body.className = "ma__editbody";
    var placed = {};
    function section(title, names) {
      var sec = document.createElement("section"); sec.className = "ma__editsec";
      var t = document.createElement("h3"); t.textContent = title; sec.appendChild(t);
      var rows = {}, order = [];
      names.forEach(function (n) {
        if (!wraps[n] || placed[n]) return;
        placed[n] = true;
        var r = (specOf[n] && specOf[n].row) || "_" + n;
        if (!rows[r]) { rows[r] = document.createElement("div"); rows[r].className = "tab-row" + (r === "checks" ? " tab-row--checks" : ""); order.push(r); }
        rows[r].appendChild(wraps[n]);
      });
      order.forEach(function (r) { sec.appendChild(rows[r]); });
      if (order.length) body.appendChild(sec);
    }
    PILOT_SECTIONS.forEach(function (sx) { section(sx[0], sx[1]); });
    section("Other", Object.keys(wraps));   // anything the sections do not name
    if (teamCtl) {
      var ts = document.createElement("section"); ts.className = "ma__editsec";
      var tt = document.createElement("h3"); tt.textContent = "Permission teams"; ts.appendChild(tt);
      ts.appendChild(teamCtl); body.appendChild(ts);
    }
    card.appendChild(body);
    var foot = document.createElement("div"); foot.className = "ma__editfoot";
    var cancel = document.createElement("button"); cancel.type = "button";
    cancel.className = "cbm-button cbm-button--secondary"; cancel.textContent = "Cancel";
    cancel.addEventListener("click", pilotCancel);
    var msg = document.createElement("p"); msg.className = "ma__editmsg"; msg.id = "maEditMsg"; msg.hidden = true;
    msg.setAttribute("role", "alert");
    foot.appendChild(msg);
    foot.appendChild(cancel); foot.appendChild($("saveBtn"));
    card.appendChild(foot); pop.appendChild(card);
    pop.addEventListener("keydown", function (e) { if (e.key === "Escape") { e.preventDefault(); pilotCancel(); } });
    // The field tabs and their now-empty panels go.
    Array.prototype.slice.call(tabs.children).forEach(function (b) { if (fieldGroups[b.dataset.tab]) b.remove(); });
    Array.prototype.slice.call(form.children).forEach(function (pn) { if (fieldGroups[pn.dataset.panel]) pn.remove(); });
    // The Details tab, first.
    var dbtn = document.createElement("button");
    dbtn.type = "button"; dbtn.className = "ma__tab"; dbtn.textContent = "Details";
    dbtn.dataset.tab = "__details"; dbtn.setAttribute("role", "tab");
    dbtn.addEventListener("click", function () { activateTab("__details"); });
    tabs.insertBefore(dbtn, tabs.firstChild);
    var dpanel = document.createElement("div"); dpanel.className = "tab-panel"; dpanel.dataset.panel = "__details";
    form.insertBefore(dpanel, form.firstChild);
    form.appendChild(pop);
    pilotPop = pop;
    pilotDraw();
    activateTab("__details");
  }
  function pilotDraw(highlight) {
    var panel = $("editForm").querySelector('[data-panel="__details"]');
    if (!panel || !current || !current.view) return;
    CBMView.render(panel, current.view, { onEdit: pilotOpen, highlight: highlight || [] });
  }
  function pilotOpen() {
    if (!pilotPop) return;
    pilotPop.hidden = false;
    $("maEditMsg").hidden = true;
    ensureTeamsLoaded();
    var first = pilotPop.querySelector("input, select, textarea");
    if (first) first.focus();
  }
  function pilotClose() { if (pilotPop) pilotPop.hidden = true; }
  function pilotCancel() {
    var labels = unsavedFieldLabels();
    if (!labels.length) { pilotClose(); return; }
    modalConfirm({
      title: "Discard unsaved changes?", intro: "You have unsaved changes to these fields:", items: labels,
      outro: "Keep editing to save them, or discard them.", cancelLabel: "Keep editing", confirmLabel: "Discard changes",
      onConfirm: function () { pilotClose(); openMentor(current.id); },
    });
  }
  // After a save: the record is read again for its View screen, and the
  // fields just saved are highlighted for a moment.
  async function pilotAfterSave(changed) {
    if (!pilotPop) return;
    pilotClose();
    try {
      var fresh = await api("/mentors/" + encodeURIComponent(current.id));
      if (fresh && fresh.view) { current.view = fresh.view; current.completeness = fresh.completeness; }
    } catch (e) { /* the saved values stand; the View screen shows what it had */ }
    var map = { firstName: "name", lastName: "name", addressStreet: "address", addressCity: "address",
      addressState: "address", addressPostalCode: "address", mentorPauseEndDate: "mentorPauseStartDate",
      totalSessionsLast30Days: "totalLifetimeSessions", termsAccepted: "ethicsAgreementAccepted",
      trainingCompletionDate: "trainingCompleted", duesPaymentDate: "duesStatus", duesRenewalDate: "duesStatus",
      backgroundCheckDate: "backgroundCheckCompleted", departureReason: "departureDate" };
    pilotDraw((changed || []).map(function (n) { return map[n] || n; }));
  }

  // Compact, read-only summary card: status + contact + activity, at a glance.
  function roItem(box, label, value, wide) {
    if (value == null || value === "") return;
    var d = document.createElement("div"); d.className = "ro-item" + (wide ? " ro-item--wide" : "");
    var l = document.createElement("span"); l.className = "ro-label"; l.textContent = label;
    var v = document.createElement("span"); v.className = "ro-value";
    if (value instanceof Node) v.appendChild(value); else v.textContent = value;
    d.appendChild(l); d.appendChild(v); box.appendChild(d);
  }
  function roLink(href, text) { var a = document.createElement("a"); a.className = "ro-link"; a.href = href; a.textContent = text; return a; }

  // US-style display phone "(216) 555-1234" — the product-wide shared formatter
  // (/shared/phone-format.js); non-10-digit values are shown as-is.
  function formatPhone(raw) {
    if (!raw) return raw;
    return window.CBM && CBM.formatPhone ? CBM.formatPhone(raw) : raw;
  }

  // Two-line address: street on line 1, "City  ZIP" on line 2.
  function addressNode(m) {
    var line2 = [m.contactCity, m.postalCode].filter(Boolean).join("  ");
    if (!m.contactStreet && !line2) return null;
    var wrap = document.createElement("span"); wrap.className = "ro-address";
    [m.contactStreet, line2].forEach(function (line) {
      if (!line) return;
      var s = document.createElement("span"); s.textContent = line; wrap.appendChild(s);
    });
    return wrap;
  }

  function completenessNode(c) {
    var s = document.createElement("span");
    s.className = "complete-badge complete-" + (c.status || "").toLowerCase();
    s.textContent = c.status;
    s.title = "Click for details";
    s.setAttribute("role", "button");
    s.tabIndex = 0;
    s.addEventListener("click", function () { showCompletenessModal(c); });
    s.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); showCompletenessModal(c); }
    });
    return s;
  }

  function showCompletenessModal(c) {
    var prev = document.getElementById("compModal");
    if (prev) prev.remove();
    var overlay = document.createElement("div");
    overlay.id = "compModal"; overlay.className = "modal-overlay";
    var card = document.createElement("div"); card.className = "modal-card";
    var h = document.createElement("h3");
    h.textContent = c.status === "Complete"
      ? "Mentor data is complete" : "Mentor data is incomplete";
    card.appendChild(h);
    if (c.issues && c.issues.length) {
      var p = document.createElement("p"); p.textContent = "The following must be resolved:";
      card.appendChild(p);
      var ul = document.createElement("ul");
      c.issues.forEach(function (i) { var li = document.createElement("li"); li.textContent = i; ul.appendChild(li); });
      card.appendChild(ul);
    } else {
      var ok = document.createElement("p");
      ok.textContent = "All required records, links, and sign-offs are in place.";
      card.appendChild(ok);
    }
    var btn = document.createElement("button");
    btn.type = "button"; btn.className = "cbm-button"; btn.textContent = "Close";
    function close() { overlay.remove(); document.removeEventListener("keydown", onKey); }
    function onKey(e) { if (e.key === "Escape") close(); }
    btn.addEventListener("click", close);
    overlay.addEventListener("click", function (e) { if (e.target === overlay) close(); });
    document.addEventListener("keydown", onKey);
    card.appendChild(btn); overlay.appendChild(card); document.body.appendChild(overlay);
    btn.focus();
  }

  // --- "Update Mentor Status" — bulk login-user + mailbox verification ---
  $("verifyBtn").addEventListener("click", function () { runStatusVerify(); });

  async function runStatusVerify() {
    var btn = $("verifyBtn");
    btn.disabled = true;
    var orig = btn.textContent;
    btn.textContent = "Checking…";
    hide($("listNotice"));
    try {
      var res = await api("/mentors/status-check", { method: "POST" });
      showVerifyModal(res);
      loadMentors(); // the sweep may have re-synced recordStatus values
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("listNotice", e.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = orig;
    }
  }

  function verifyMark(ok, text) {
    var s = document.createElement("span");
    s.className = ok === true ? "verify-ok" : ok === false ? "verify-bad" : "verify-warn";
    s.textContent = (ok === true ? "✓ " : ok === false ? "✗ " : "? ") + text;
    return s;
  }

  function userCell(row) {
    if (row.error) return verifyMark(false, "check failed: " + row.error);
    var u = row.user || {};
    if (u.exists === true) {
      return verifyMark(true, (u.userName || "user") + (u.active ? "" : " (deactivated)"));
    }
    if (u.exists === false) return verifyMark(false, u.detail || "no login User");
    return verifyMark(null, u.detail || "could not verify");
  }

  function mailboxCell(row) {
    if (row.error) return document.createTextNode("—");
    var mb = row.mailbox || {};
    if (mb.status === "exists") return verifyMark(true, mb.email);
    if (mb.status === "missing") return verifyMark(false, "no mailbox for " + mb.email);
    if (mb.status === "no-email") return verifyMark(false, "no {{abbr}} email on the profile");
    if (mb.status === "unavailable") {
      var s = document.createElement("span");
      s.className = "verify-na";
      s.textContent = "n/a — check not configured";
      return s;
    }
    return verifyMark(null, mb.detail || "could not determine");
  }

  function groupCell(row) {
    if (row.error) return document.createTextNode("—");
    var g = row.group || {};
    if (g.status === "member") return verifyMark(true, "in " + g.group);
    if (g.status === "missing") return verifyMark(false, "not in " + g.group);
    if (g.status === "no-email") return document.createTextNode("—");
    if (g.status === "unavailable") {
      var s = document.createElement("span");
      s.className = "verify-na";
      s.textContent = "n/a — check not configured";
      return s;
    }
    return verifyMark(null, g.detail || "could not determine");
  }

  function showVerifyModal(res) {
    var prev = document.getElementById("verifyModal");
    if (prev) prev.remove();
    var overlay = document.createElement("div");
    overlay.id = "verifyModal"; overlay.className = "modal-overlay";
    var card = document.createElement("div"); card.className = "modal-card modal-card--wide";
    var h = document.createElement("h3");
    h.textContent = "Mentor status check";
    card.appendChild(h);

    var rows = res.mentors || [];
    var intro = document.createElement("p");
    intro.textContent = "Checked " + rows.length + " mentor(s): does the login user exist, " +
      "does the @cbmentors.org mailbox exist, and is it in the members group. " +
      "Record statuses were refreshed. Nothing was created — open a mentor to set " +
      "up a missing account.";
    card.appendChild(intro);
    if (!res.mailboxCheckEnabled) {
      var warn = document.createElement("p");
      warn.className = "verify-na";
      warn.textContent = "Mailbox checking is not configured — connect Google Workspace under Email Setup to enable it.";
      card.appendChild(warn);
    } else if (!res.groupCheckEnabled) {
      var gwarn = document.createElement("p");
      gwarn.className = "verify-na";
      gwarn.textContent = "Group checking is not configured — set the members group address under Email Setup to enable it.";
      card.appendChild(gwarn);
    }
    // Mentors accepted but still without an email account: the row this sweep
    // exists to surface, called out above the table so it isn't scrolled past.
    var stranded = rows.filter(function (r) { return r.needsEmailAccount; });
    if (stranded.length) {
      var sp = document.createElement("p");
      sp.className = "verify-bad";
      sp.textContent = stranded.length + " accepted mentor(s) have no email account yet: " +
        stranded.map(function (r) { return r.name || r.id; }).join(", ") +
        ". Open each one and save to set it up.";
      card.appendChild(sp);
    }

    var wrap = document.createElement("div"); wrap.className = "verify-tablewrap";
    var table = document.createElement("table"); table.className = "ma__table verify-table";
    var thead = document.createElement("thead");
    var htr = document.createElement("tr");
    ["Mentor", "Status", "Record", "Login user", "Mailbox", "Members group"].forEach(function (t) {
      var th = document.createElement("th"); th.textContent = t; htr.appendChild(th);
    });
    thead.appendChild(htr); table.appendChild(thead);
    var tbody = document.createElement("tbody");
    rows.forEach(function (row) {
      var tr = document.createElement("tr");
      tr.appendChild(cell(row.name || row.id));
      tr.appendChild(cell(row.mentorStatus || "—"));
      tr.appendChild(cell(row.error ? "—" : (row.recordStatus || "—")));
      tr.appendChild(cell(userCell(row)));
      tr.appendChild(cell(mailboxCell(row)));
      tr.appendChild(cell(groupCell(row)));
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    wrap.appendChild(table);
    card.appendChild(wrap);
    if (window.CBMGrid) CBMGrid.enhance(table, { key: "mentoradmin.verify" });

    var btn = document.createElement("button");
    btn.type = "button"; btn.className = "cbm-button"; btn.textContent = "Close";
    function close() { overlay.remove(); document.removeEventListener("keydown", onKey); }
    function onKey(e) { if (e.key === "Escape") close(); }
    btn.addEventListener("click", close);
    overlay.addEventListener("click", function (e) { if (e.target === overlay) close(); });
    document.addEventListener("keydown", onKey);
    var actions = document.createElement("div"); actions.className = "modal-actions";
    actions.appendChild(btn);
    card.appendChild(actions);
    overlay.appendChild(card); document.body.appendChild(overlay);
    btn.focus();
  }

  function renderReadonly(m) {
    var box = $("readonly"); box.innerHTML = "";
    // data-structure completeness (first, most prominent)
    if (m.completeness) roItem(box, "Data completeness", completenessNode(m.completeness));
    // status
    roItem(box, "Mentoring status", badge(m.mentorStatus));
    roItem(box, "Accepting new clients", m.acceptingNewClients ? "Yes" : "No");
    // contact
    if (m.personalEmail) roItem(box, "Email", emailLink(m.personalEmail));
    if (m.contactPhone) roItem(box, "Phone", roLink("tel:" + m.contactPhone, formatPhone(m.contactPhone)));
    roItem(box, "Address", addressNode(m), true);
    // activity / capacity
    roItem(box, "Assigned user", m.assignedUserName);
    // The same app-computed client counts as the roster grid (clientCounts on
    // the detail response), always shown — "—" when unknown, never omitted.
    var cc = m.clientCounts || {};
    roItem(box, "Active clients", num(cc.activeClients));
    roItem(box, "Max clients", num(cc.maxCapacity));
    roItem(box, "Available", cc.availableCapacity === -1 ? "Unlimited" : num(cc.availableCapacity));
    roItem(box, "Assigned (30d)", num(cc.assignedLast30));
    roItem(box, "Lifetime clients", num(cc.lifetimeClients));
    roItem(box, "Lifetime sessions", m.totalLifetimeSessions);
    roItem(box, "Sessions (30d)", m.totalSessionsLast30Days);
    roItem(box, "Total hours", m.totalMentoringHours);
  }

  // Editable fields, one tab per major area; all panels stay in the DOM (hidden
  // when inactive) so Save still reads every field across all tabs.
  function renderForm(m) {
    var form = $("editForm"); form.innerHTML = "";
    var tabs = $("editTabs"); tabs.innerHTML = "";
    var groups = {}, order = [];
    fieldSpec.forEach(function (f) { if (!groups[f.group]) { groups[f.group] = []; order.push(f.group); } groups[f.group].push(f); });
    order.forEach(function (group) {
      var btn = document.createElement("button");
      btn.type = "button"; btn.className = "ma__tab"; btn.textContent = group;
      btn.dataset.tab = group; btn.setAttribute("role", "tab");
      btn.addEventListener("click", function () { activateTab(group); });
      tabs.appendChild(btn);
      var panel = document.createElement("div"); panel.className = "tab-panel"; panel.dataset.panel = group;
      // Sub-group fields by optional `row` (e.g. Compliance: checks then dates);
      // fields with no `row` share one default row, in declaration order.
      var rows = {}, rowOrder = [];
      groups[group].forEach(function (f) { var r = f.row || "_default"; if (!rows[r]) { rows[r] = []; rowOrder.push(r); } rows[r].push(f); });
      rowOrder.forEach(function (r) {
        var rowEl = document.createElement("div"); rowEl.className = "tab-row" + (r === "checks" ? " tab-row--checks" : "");
        rows[r].forEach(function (f) { rowEl.appendChild(buildField(f, m[f.name])); });
        panel.appendChild(rowEl);
      });
      form.appendChild(panel);
    });
    // Permission-team assignment lives at the bottom of the Status tab (it's a
    // control over the mentor's login User, not a CMentorProfile field, so it
    // has its own load + Save and is not part of the field-diff save).
    var statusPanel = form.querySelector('[data-panel="Status"]');
    if (statusPanel) statusPanel.appendChild(buildTeamControl());
    // Documents (Google Drive, DOC-MGMT) — a non-field tab anchored to the
    // mentor's linked Contact; only when the integration is on server-side.
    if (docsEnabled) {
      var dbtn = document.createElement("button");
      dbtn.type = "button"; dbtn.className = "ma__tab"; dbtn.textContent = "Documents";
      dbtn.dataset.tab = "__documents"; dbtn.setAttribute("role", "tab");
      dbtn.addEventListener("click", function () { activateTab("__documents"); loadMentorDocs(); });
      tabs.appendChild(dbtn);
      form.appendChild(buildDocsPanel());
    }
    // Analytics (record-scoped, served by the analytics app) — a non-field tab.
    if (analyticsEnabled) {
      var abtn = document.createElement("button");
      abtn.type = "button"; abtn.className = "ma__tab"; abtn.textContent = "Analytics";
      abtn.dataset.tab = "__analytics"; abtn.setAttribute("role", "tab");
      abtn.addEventListener("click", function () { activateTab("__analytics"); loadMentorAnalytics(); });
      tabs.appendChild(abtn);
      form.appendChild(buildAnalyticsPanel());
    }
    // History (mentor login integrity step 5) — a non-field tab: what changed
    // on this mentor profile, in the applications and in the CRM directly.
    if (historyEnabled) {
      var hbtn = document.createElement("button");
      hbtn.type = "button"; hbtn.className = "ma__tab"; hbtn.textContent = "History";
      hbtn.dataset.tab = "__history"; hbtn.setAttribute("role", "tab");
      hbtn.addEventListener("click", function () { activateTab("__history"); loadMentorHistory(); });
      tabs.appendChild(hbtn);
      var hpanel = document.createElement("div");
      hpanel.className = "tab-panel"; hpanel.dataset.panel = "__history";
      form.appendChild(hpanel);
      historyPanel = CBMHistory.mount(hpanel, { key: "mentoradmin.history",
        emptyText: "No changes recorded for this mentor yet." });
    }
    // Feedback (feedback surveys, phases 8 and 9; decisions 3 and 4) — a
    // non-field tab: every response about this mentor's engagements, Mark
    // follow-up done, and a survey sent by hand from the shared mailbox.
    if (feedbackEnabled) {
      var fbtn = document.createElement("button");
      fbtn.type = "button"; fbtn.className = "ma__tab"; fbtn.textContent = "Feedback";
      fbtn.dataset.tab = "__feedback"; fbtn.setAttribute("role", "tab");
      fbtn.addEventListener("click", function () { activateTab("__feedback"); loadMentorFeedback(); });
      tabs.appendChild(fbtn);
      var fpanel = document.createElement("div");
      fpanel.className = "tab-panel"; fpanel.dataset.panel = "__feedback";
      fpanel.id = "maFeedback";
      form.appendChild(fpanel);
      feedbackPanel = null;
    }
    // Ambassador (Ambassador Program PRD § 5.3): the mentor's ambassador
    // activities, read-only. Reviewing them is the Ambassador Review page's.
    if (ambassadorEnabled) {
      var abtn = document.createElement("button");
      abtn.type = "button"; abtn.className = "ma__tab"; abtn.textContent = "Ambassador";
      abtn.dataset.tab = "__ambassador"; abtn.setAttribute("role", "tab");
      abtn.addEventListener("click", function () { activateTab("__ambassador"); loadMentorAmbassador(); });
      tabs.appendChild(abtn);
      var apanel = document.createElement("div");
      apanel.className = "tab-panel"; apanel.dataset.panel = "__ambassador";
      apanel.id = "maAmbassador";
      form.appendChild(apanel);
    }
    // Paste a whole address into Street and it splits across City/State/ZIP.
    // These are the linked Contact's fields; `addressStreet` is a textarea, so
    // a unit ("Suite 200") becomes its second line the way the CRM stores it.
    if (window.CBMAddress) window.CBMAddress.attachByFields(form, "address");
    if (order.length) activateTab(order[0]);
  }

  // --- Feedback tab (feedback surveys, phases 8 and 9) ------------------------
  // --- Ambassador tab (read-only) ----------------------------------------------
  function loadMentorAmbassador() {
    var box = $("maAmbassador");
    if (!current || !box) return;
    var id = current.id;
    box.textContent = "Loading\u2026";
    var p = fetch("/ambassador/api/mentor/" + encodeURIComponent(id), { credentials: "same-origin" })
      .then(function (r) {
        return r.json().catch(function () { return null; }).then(function (d) {
          if (!r.ok) throw new Error((d && typeof d.detail === "string" && d.detail) || ("The server answered " + r.status + "."));
          return d;
        });
      })
      .then(function (d) {
        if (!current || current.id !== id) return;
        box.textContent = "";
        if (!d.available) { box.textContent = "The CRM does not have the Ambassador Activity record type yet."; return; }
        if (!d.rows.length) { box.textContent = "This mentor has not logged an ambassador activity yet."; return; }
        var table = document.createElement("table");
        table.className = "ma-amb__table";
        var head = document.createElement("tr");
        ["Date", "Activity", "Contact", "Organization", "Follow-up", "Referral", "Note"].forEach(function (h, i) {
          var th = document.createElement("th"); th.textContent = h; th.dataset.col = "c" + i; head.appendChild(th);
        });
        var thead = document.createElement("thead"); thead.appendChild(head); table.appendChild(thead);
        var tbody = document.createElement("tbody");
        d.rows.forEach(function (r) {
          var tr = document.createElement("tr");
          var fu = r.followUpRequested ? (r.followUpDone ? "Done" : "Requested") : "";
          [r.activityDate, r.activityType, r.contactName || r.name, r.organization, fu,
           r.activityType === "Referred someone" ? (r.referralOutcome || "Not yet") : "", r.note]
            .forEach(function (v) { var td = document.createElement("td"); td.textContent = v || "\u2014"; tr.appendChild(td); });
          tbody.appendChild(tr);
        });
        table.appendChild(tbody);
        box.appendChild(table);
        if (window.CBMGrid) CBMGrid.enhance(table, { key: "mentoradmin.ambassador" });
      })
      .catch(function (e) { box.textContent = "The ambassador activity could not be read: " + e.message; });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(box, p);
  }

  function loadMentorFeedback() {
    if (!current || !$("maFeedback") || !window.CBMFeedback) return;
    var id = current.id;
    var base = "/mentors/" + encodeURIComponent(id) + "/feedback";
    var engagements = [];
    var send = document.createElement("button");
    send.type = "button"; send.className = "cbm-button"; send.textContent = "Send a survey";
    feedbackPanel = CBMFeedback.mount($("maFeedback"), {
      key: "mentoradmin.feedback",
      about: "mentor",
      toolbar: [send],
      openId: feedbackOpen,
      load: function () {
        return api(base).then(function (res) { engagements = res.engagements || []; return res; });
      },
      detail: function (rid) { return api("/feedback/" + encodeURIComponent(rid)); },
      markDone: function (rid, note) {
        return api("/feedback/" + encodeURIComponent(rid) + "/done",
                   { method: "POST", body: JSON.stringify({ note: note }) });
      },
      onError: function (e) { if (e && e.status === 401) { showLogin(); return true; } },
    });
    feedbackOpen = null;
    send.addEventListener("click", function () { feedbackSendDialog(base, engagements); });
  }

  function feedbackSendDialog(base, engagements) {
    var dlg = document.createElement("dialog"); dlg.className = "fb__dialog";
    var body = document.createElement("div"); body.className = "fb__dbody";
    function add(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; body.appendChild(e); return e; }
    add("h3", "fb__dtitle", "Send a feedback survey");
    add("p", "", "The survey goes at once from the shared mailbox to the engagement's primary " +
      "client contact. The quiet period does not apply to a survey sent by hand.");
    var l1 = add("label", "fb__label", "Engagement"); l1.htmlFor = "fbEng";
    var eng = add("select", ""); eng.id = "fbEng";
    var o0 = document.createElement("option"); o0.value = ""; o0.textContent = "Choose an engagement"; eng.appendChild(o0);
    engagements.forEach(function (e) {
      var o = document.createElement("option"); o.value = e.id;
      o.textContent = e.name + (e.status ? " (" + e.status + ")" : ""); eng.appendChild(o);
    });
    var l2 = add("label", "fb__label", "Survey"); l2.htmlFor = "fbSurvey";
    var sv = add("select", ""); sv.id = "fbSurvey";
    [["mentoring-feedback", "Mentoring feedback"], ["evaluation-feedback", "Evaluation feedback"]].forEach(function (x) {
      var o = document.createElement("option"); o.value = x[0]; o.textContent = x[1]; sv.appendChild(o);
    });
    var err = add("p", "fb__notice is-error"); err.hidden = true;
    var foot = document.createElement("div"); foot.className = "fb__dfoot";
    var go = document.createElement("button"); go.type = "button"; go.className = "cbm-button"; go.textContent = "Send";
    var cancel = document.createElement("button"); cancel.type = "button";
    cancel.className = "cbm-button cbm-button--secondary"; cancel.textContent = "Cancel";
    function close() { dlg.close(); dlg.remove(); }
    cancel.addEventListener("click", close);
    go.addEventListener("click", async function () {
      if (!eng.value) {
        err.textContent = engagements.length ? "Choose the engagement to ask about."
          : "This mentor has no engagements to ask about.";
        err.hidden = false; return;
      }
      var done = window.CBMBusy ? CBMBusy.start(go) : function () {};
      try {
        var res = await api(base + "/send", { method: "POST",
          body: JSON.stringify({ engagementId: eng.value, survey: sv.value }) });
        close();
        if (feedbackPanel) feedbackPanel.say("Survey sent to " + (res.sentTo || "the client") + ".", "success");
      } catch (e) {
        if (e.status === 401) { close(); showLogin(); return; }
        err.textContent = e.message; err.hidden = false;
      } finally { done(); }
    });
    foot.appendChild(go); foot.appendChild(cancel);
    dlg.appendChild(body); dlg.appendChild(foot);
    document.body.appendChild(dlg);
    dlg.addEventListener("cancel", function () { setTimeout(close, 0); });
    dlg.showModal();
  }

  // --- History tab ----------------------------------------------------------
  function loadMentorHistory() {
    if (!current || !historyPanel) return;
    historyPanel.load("/mentoradmin/api/mentors/" + encodeURIComponent(current.id) + "/history", true);
  }

  // --- Analytics tab (record-scoped analytics for this mentor) ---------------
  function buildAnalyticsPanel() {
    var panel = document.createElement("div");
    panel.className = "tab-panel"; panel.dataset.panel = "__analytics";
    var msg = document.createElement("p"); msg.className = "ma__muted"; msg.id = "manaMsg";
    msg.textContent = "Loading…";
    var grid = document.createElement("div"); grid.className = "an__grid"; grid.id = "manaGrid";
    panel.appendChild(msg); panel.appendChild(grid);
    return panel;
  }

  var manaLoadedFor = null;
  async function loadMentorAnalytics() {
    if (!current) return;
    var grid = $("manaGrid"), msg = $("manaMsg");
    if (manaLoadedFor === current.id) return;  // one load per open mentor
    manaLoadedFor = current.id;
    grid.innerHTML = ""; msg.hidden = false; msg.textContent = "Loading…";
    try {
      var url = "/analytics/api/record/CMentorProfile/" + encodeURIComponent(current.id);
      // The page's filters (the analytics upgrade, AU7).
      var fq = window.CBMDrill ? CBMDrill.recordQuery("CMentorProfile") : "";
      if (fq) url += "?" + fq;
      var r = await (window.CBMBusy ? CBMBusy.fetch(url) : fetch(url));
      var body = await r.json();
      if (!r.ok) throw new Error((body && body.detail) || ("Request failed (" + r.status + ")"));
      if (window.CBMDrill) CBMDrill.filterBar(grid, body, function () { manaLoadedFor = null; loadMentorAnalytics(); });
      if (!body.available) {
        msg.textContent = "No analytics have been set up for mentors yet. An analytics author can add a Mentor page in the Analytics app.";
        return;
      }
      msg.hidden = true;
      (body.panels || []).forEach(function (p) {
        var span = Math.max(3, Math.min(12, p.width || 4));
        var head = document.createElement("header"); head.className = "an-panel__head";
        var hh = document.createElement("h3"); hh.textContent = p.title; head.appendChild(hh);
        var bodyEl = document.createElement("div"); bodyEl.className = "an-panel__body";
        var art = document.createElement("article"); art.className = "an-panel";
        art.style.setProperty("--span", span);
        art.appendChild(head); art.appendChild(bodyEl);
        // The analytics upgrade: a figure opens its records (AU5), read as the viewer.
        var onDrill = body.upgrade && window.CBMDrill && body.page ? CBMDrill.handler({ page: body.page.key,
          record: { entity: "CMentorProfile", id: current.id } }) : null;
        if (onDrill) CBMDrill.panelMenu(head, p, { page: body.page.key, record: { entity: "CMentorProfile", id: current.id } });
        try { CBMCharts.renderPanel(bodyEl, p, { crmUrl: body.crmUrl, onDrill: onDrill }); }
        catch (e) { bodyEl.innerHTML = '<p class="anc-err">Could not render this panel.</p>'; }
        grid.appendChild(art);
      });
      if (!(body.panels || []).length) msg.hidden = false, msg.textContent = "No panels to show.";
    } catch (e) {
      manaLoadedFor = null;
      msg.hidden = false; msg.textContent = e.message;
    }
  }

  // --- Documents tab (mentor documents on the linked Contact) ---------------

  var mdocTypes = [];
  var mdocMaxMb = 0;       // server upload size cap (from the list endpoint)
  var mdocPendingFile = null;

  function buildDocsPanel() {
    var panel = document.createElement("div");
    panel.className = "tab-panel"; panel.dataset.panel = "__documents";

    var head = document.createElement("div"); head.className = "ma__doc-head";
    // DOC-07: reveal archived rows (soft-deleted — the file sits in the
    // record folder's _Archived subfolder; nothing is ever hard-deleted).
    var archToggle = document.createElement("label");
    archToggle.className = "ma__doc-archtoggle";
    var archBox = document.createElement("input");
    archBox.type = "checkbox"; archBox.id = "mdocIncludeArchived";
    archToggle.appendChild(archBox);
    archToggle.appendChild(document.createTextNode(" Include archived"));
    archBox.addEventListener("change", function () { loadMentorDocs(); });
    head.appendChild(archToggle);
    var pick = document.createElement("button");
    pick.type = "button"; pick.className = "cbm-button"; pick.id = "mdocPickBtn";
    pick.textContent = "⬆ Upload document…";
    head.appendChild(pick); panel.appendChild(head);

    var file = document.createElement("input");
    file.type = "file"; file.id = "mdocFile"; file.hidden = true;
    panel.appendChild(file);

    var pending = document.createElement("div");
    pending.className = "ma__doc-pending"; pending.id = "mdocPending"; pending.hidden = true;
    var pname = document.createElement("span"); pname.className = "ma__doc-pending-name"; pname.id = "mdocPendingName";
    var tlabel = document.createElement("label"); tlabel.className = "ma__doc-type"; tlabel.textContent = "Type ";
    var tsel = document.createElement("select"); tsel.id = "mdocTypeSelect"; tlabel.appendChild(tsel);
    var up = document.createElement("button");
    up.type = "button"; up.className = "cbm-button ma__sm"; up.id = "mdocUploadBtn"; up.textContent = "Upload";
    var cancel = document.createElement("button");
    cancel.type = "button"; cancel.className = "cbm-button cbm-button--secondary ma__sm"; cancel.id = "mdocCancelBtn"; cancel.textContent = "Cancel";
    pending.appendChild(pname); pending.appendChild(tlabel); pending.appendChild(up); pending.appendChild(cancel);
    panel.appendChild(pending);

    var err = document.createElement("p"); err.className = "form-error"; err.id = "mdocError"; err.hidden = true;
    panel.appendChild(err);

    var table = document.createElement("table"); table.className = "ma__table"; table.id = "mdocTable"; table.hidden = true;
    table.innerHTML = "<thead><tr><th scope='col'>File</th><th scope='col'>Type</th>" +
      "<th scope='col'>Uploaded by</th><th scope='col'>Uploaded</th><th scope='col'></th></tr></thead>";
    var tbody = document.createElement("tbody"); tbody.id = "mdocBody"; table.appendChild(tbody);
    panel.appendChild(table);
    if (window.CBMGrid) table._grid = CBMGrid.enhance(table, { key: "mentoradmin.documents" });

    var empty = document.createElement("p"); empty.className = "ma__muted"; empty.id = "mdocEmpty"; empty.hidden = true;
    panel.appendChild(empty);

    pick.addEventListener("click", function () { file.click(); });
    cancel.addEventListener("click", resetMdocPending);
    file.addEventListener("change", function () {
      var f = this.files && this.files[0];
      if (!f) return;
      hide(err);
      // Size gate BEFORE any upload starts (the server enforces the same cap).
      if (mdocMaxMb && f.size > mdocMaxMb * 1024 * 1024) {
        this.value = "";
        err.textContent = "“" + f.name + "” is " +
          (f.size / (1024 * 1024)).toFixed(1) + " MB — the upload limit is " +
          mdocMaxMb + " MB.";
        show(err);
        return;
      }
      mdocPendingFile = f;
      pname.textContent = f.name;
      tsel.innerHTML = "";
      mdocTypes.forEach(function (t) { tsel.appendChild(new Option(t, t)); });
      show(pending);
    });
    up.addEventListener("click", function () { uploadMentorDoc(); });
    return panel;
  }

  function resetMdocPending() {
    mdocPendingFile = null;
    var f = $("mdocFile"); if (f) f.value = "";
    var p = $("mdocPending"); if (p) hide(p);
    var b = $("mdocUploadBtn"); if (b) { b.disabled = false; b.textContent = "Upload"; }
  }

  function fmtDocDate(iso) {
    if (!iso) return "—";
    var d = new Date(iso);
    if (isNaN(d)) return iso;
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) +
      " — " + d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  }

  function mdocListQuery() {
    var box = $("mdocIncludeArchived");
    return box && box.checked ? "?includeArchived=true" : "";
  }

  async function loadMentorDocs() {
    if (!current) return;
    var body = $("mdocBody"); body.innerHTML = "";
    hide($("mdocError")); hide($("mdocTable"));
    var empty = $("mdocEmpty"); empty.textContent = "Loading documents…"; show(empty);
    try {
      var res = await busyOver($("mdocTable").parentElement, api("/mentors/" + encodeURIComponent(current.id) + "/documents" + mdocListQuery()));
      mdocTypes = res.docTypes || [];
      mdocMaxMb = res.maxFileMb || mdocMaxMb;
      renderMentorDocRows(res.documents || []);
      // DOC-02 completion: re-sync modifiedTimes from Drive AFTER the metadata
      // render (never blocks it). Best-effort.
      if ((res.documents || []).length) refreshMentorDocTimes();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      hide(empty);
      $("mdocError").textContent = e.message; show($("mdocError"));
    }
  }

  async function refreshMentorDocTimes() {
    if (!current) return;
    var forId = current.id;
    try {
      var res = await api(
        "/mentors/" + encodeURIComponent(forId) + "/documents/refresh" + mdocListQuery(),
        { method: "POST" }
      );
      if (!current || current.id !== forId) return;  // user moved on
      mdocTypes = res.docTypes || mdocTypes;
      renderMentorDocRows(res.documents || []);
    } catch (e) { /* lazy refresh is best-effort; the metadata render stands */ }
  }

  function renderMentorDocRows(rows) {
    var body = $("mdocBody"); body.innerHTML = "";
    var empty = $("mdocEmpty");
    if (!rows.length) {
      empty.textContent = "No documents yet — use Upload document to add the first one.";
      show(empty); hide($("mdocTable")); return;
    }
    hide(empty); show($("mdocTable"));
    rows.forEach(function (d) {
      var archived = d.status === "archived";
      var tr = document.createElement("tr");
      if (archived) tr.className = "ma__doc-archived-row";
      var c0 = document.createElement("td"); c0.textContent = d.filename || "—";
      if (archived) {
        var aflag = document.createElement("span");
        aflag.className = "ma__doc-flag"; aflag.textContent = "Archived";
        c0.appendChild(aflag);
      }
      if (d.changedInDrive) {
        var flag = document.createElement("span");
        flag.className = "ma__doc-flag"; flag.textContent = "Updated in Drive";
        c0.appendChild(flag);
      }
      var c1 = document.createElement("td"); c1.textContent = d.docType || "";
      var c2 = document.createElement("td"); c2.textContent = d.uploadedBy || "—";
      var c3 = document.createElement("td"); c3.textContent = fmtDocDate(d.uploadedAt); c3.setAttribute("data-sort", d.uploadedAt || "");
      var c4 = document.createElement("td"); c4.className = "ma__doc-acts";
      ["View", "Download", "Open in Drive", archived ? "Restore" : "Archive"].forEach(function (label) {
        var b = document.createElement("button");
        b.type = "button"; b.className = "cbm-button cbm-button--secondary ma__sm";
        b.textContent = label;
        // View (DOC-03), Download (original bytes — opens in the locally
        // installed app), Open in Drive (DOC-05), and Archive/Restore
        // (DOC-07) are all live.
        if (label === "View") {
          b.addEventListener("click", function () { openMdocViewer(d); });
        } else if (label === "Download") {
          b.title = "Download the original file — open it with the application installed for its type";
          b.addEventListener("click", function () { downloadMdoc(d); });
        } else if (label === "Open in Drive") {
          // Never disabled: with no Drive address the press says why.
          b.addEventListener("click", function () {
            if (d.webViewLink) { window.open(d.webViewLink, "_blank", "noopener"); return; }
            var err = $("mdocError");
            err.textContent = "“" + (d.filename || "This file") + "” has no Google Drive address on record, so it cannot be opened in Drive. Use View or Download instead.";
            show(err);
          });
        } else if (label === "Archive" || label === "Restore") {
          var action = archived ? "restore" : "archive";
          b.title = archived
            ? "Move the file back to the record folder and the row back to the list"
            : "Move the file to the record's _Archived folder — it leaves this list but is never deleted";
          b.addEventListener("click", function () { lifecycleMdoc(d, action, b); });
        }
        c4.appendChild(b);
      });
      tr.appendChild(c0); tr.appendChild(c1); tr.appendChild(c2); tr.appendChild(c3); tr.appendChild(c4);
      body.appendChild(tr);
    });
    var grid = $("mdocTable")._grid; if (grid) grid.refresh();
  }

  // Archive/Restore with the product's two-step confirm (the Details-tab
  // Remove precedent): first click arms, second acts; disarms after 4s.
  function lifecycleMdoc(d, action, btn) {
    var idle = action === "archive" ? "Archive" : "Restore";
    if (btn.dataset.armed !== "1") {
      btn.dataset.armed = "1";
      btn.textContent = "Really " + action + "?";
      setTimeout(function () {
        if (btn.isConnected && btn.dataset.armed === "1") {
          btn.dataset.armed = ""; btn.textContent = idle;
        }
      }, 4000);
      return;
    }
    btn.disabled = true; btn.textContent = idle === "Archive" ? "Archiving…" : "Restoring…";
    hide($("mdocError"));
    api(
      "/mentors/" + encodeURIComponent(current.id) + "/documents/" +
      encodeURIComponent(d.id) + "/" + action,
      { method: "POST" }
    ).then(function () {
      notice("detailNotice", action === "archive" ? "Document archived." : "Document restored.", "success");
      loadMentorDocs();
    }).catch(function (e) {
      if (e.status === 401) { showLogin(); return; }
      $("mdocError").textContent = e.message; show($("mdocError"));
      loadMentorDocs();  // re-render — the row's true state may have changed
    });
  }

  // --- in-app document viewer (DOC-03/04/06) ---------------------------------
  // Same behavior as the session tools' viewer: PDFs/text (and Google-native
  // files, which the proxy serves as exported PDF) in an iframe, images inline,
  // anything else falls back to Open in Drive. The proxy URL is versioned by
  // modifiedTime and served immutable — the browser is the cache (DOC-06).

  var MDOC_GOOGLE_NATIVE = {
    "application/vnd.google-apps.document": true,
    "application/vnd.google-apps.spreadsheet": true,
    "application/vnd.google-apps.presentation": true,
  };
  // Office formats also arrive as PDF (server convert-on-view). Keep in sync
  // with core/gdrive.OFFICE_CONVERT_MIMES.
  var MDOC_OFFICE_VIEW = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": true,
    "application/msword": true,
    "application/vnd.oasis.opendocument.text": true,
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": true,
    "application/vnd.ms-excel": true,
    "application/vnd.oasis.opendocument.spreadsheet": true,
    "text/csv": true,
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": true,
    "application/vnd.ms-powerpoint": true,
    "application/vnd.oasis.opendocument.presentation": true,
  };

  function mdocContentUrl(d) {
    return API + "/mentors/" + encodeURIComponent(current.id) + "/documents/" +
      encodeURIComponent(d.id) + "/content?v=" + encodeURIComponent(d.modifiedTime || "");
  }

  function mdocViewMode(d) {
    var mime = (d.mimeType || "").toLowerCase();
    if (mime === "application/pdf" || MDOC_GOOGLE_NATIVE[mime] ||
        MDOC_OFFICE_VIEW[mime] || mime === "text/plain") return "frame";
    if (mime.indexOf("image/") === 0) return "image";
    return "none";
  }

  // The Download action: the stored file's EXACT bytes (no PDF conversion);
  // Google-native files export to their Office equivalent.
  function downloadMdoc(d) {
    var a = document.createElement("a");
    a.href = mdocContentUrl(d) + "&original=true";
    document.body.appendChild(a); a.click(); a.remove();
  }

  function mdocFallback(d, failed) {
    var wrap = document.createElement("div"); wrap.className = "ma__docview-fallback";
    var p = document.createElement("p");
    p.textContent = failed
      ? "The document couldn't be loaded — try again, or use Open in Drive."
      : ("This file type can't be previewed in the app" +
         (d.webViewLink ? " — use Open in Drive to view it." : "."));
    wrap.appendChild(p);
    if (d.webViewLink) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "cbm-button"; b.textContent = "Open in Drive";
      b.addEventListener("click", function () { window.open(d.webViewLink, "_blank", "noopener"); });
      wrap.appendChild(b);
    }
    return wrap;
  }

  function openMdocViewer(d) {
    var overlay = document.createElement("div");
    overlay.className = "modal-overlay"; overlay.id = "mdocViewer";
    var card = document.createElement("div"); card.className = "modal-card modal-card--doc";
    var head = document.createElement("div"); head.className = "ma__docview-head";
    var title = document.createElement("h3"); title.textContent = d.filename || "Document";
    var acts = document.createElement("span"); acts.className = "ma__docview-acts";
    // The viewer may show a PDF rendering (Office/Google-native) — this
    // button always yields the stored file's exact bytes.
    var dl = document.createElement("button");
    dl.type = "button"; dl.className = "cbm-button cbm-button--secondary ma__sm";
    dl.textContent = "Download original";
    dl.addEventListener("click", function () { downloadMdoc(d); });
    acts.appendChild(dl);
    if (d.webViewLink) {
      var db = document.createElement("button");
      db.type = "button"; db.className = "cbm-button cbm-button--secondary ma__sm";
      db.textContent = "Open in Drive";
      db.addEventListener("click", function () { window.open(d.webViewLink, "_blank", "noopener"); });
      acts.appendChild(db);
    }
    var close = document.createElement("button");
    close.type = "button"; close.className = "cbm-button cbm-button--secondary ma__sm";
    close.textContent = "Close";
    close.addEventListener("click", function () { overlay.remove(); });
    acts.appendChild(close);
    head.appendChild(title); head.appendChild(acts);
    card.appendChild(head);
    var view = document.createElement("div"); view.className = "ma__docview";
    var mode = mdocViewMode(d);
    if (mode === "image") {
      var img = document.createElement("img");
      img.className = "ma__docview-img"; img.alt = d.filename || "Document";
      img.addEventListener("error", function () {
        view.innerHTML = ""; view.appendChild(mdocFallback(d, true));
      });
      img.src = mdocContentUrl(d);
      view.appendChild(img);
    } else if (mode === "frame") {
      var frame = document.createElement("iframe");
      frame.className = "ma__docview-frame"; frame.title = d.filename || "Document";
      frame.src = mdocContentUrl(d);
      view.appendChild(frame);
    } else {
      view.appendChild(mdocFallback(d, false));
    }
    card.appendChild(view);
    overlay.appendChild(card);
    overlay.addEventListener("click", function (e) { if (e.target === overlay) overlay.remove(); });
    document.body.appendChild(overlay);
  }

  // XHR (not fetch) so the upload reports progress; a connection that dies
  // mid-upload gets a plain-language message, never a silent reset.
  function mdocXhrUpload(url, file, onProgress) {
    return new Promise(function (resolve, reject) {
      var xhr = new XMLHttpRequest();
      xhr.open("POST", url);
      xhr.setRequestHeader("Content-Type", file.type || "application/octet-stream");
      xhr.upload.onprogress = function (e) {
        if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
      };
      xhr.onload = function () {
        var data = null;
        try { data = JSON.parse(xhr.responseText); } catch (e2) {}
        if (xhr.status >= 200 && xhr.status < 300) { resolve(data); return; }
        var msg = (data && data.detail) || ("Upload failed (" + xhr.status + ")");
        var err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
        err.status = xhr.status;
        reject(err);
      };
      xhr.onerror = xhr.onabort = xhr.ontimeout = function () {
        reject(new Error(
          "The upload was interrupted before it finished — check your " +
          "connection and try again. If it keeps happening, tell {{abbr}} staff " +
          "the file name and size."
        ));
      };
      xhr.send(file);
    });
  }

  async function uploadMentorDoc() {
    if (!mdocPendingFile || !current) return;
    var f = mdocPendingFile;
    var btn = $("mdocUploadBtn");
    btn.disabled = true; btn.textContent = "Uploading…";
    hide($("mdocError"));
    try {
      await mdocXhrUpload(
        API + "/mentors/" + encodeURIComponent(current.id) + "/documents" +
        "?filename=" + encodeURIComponent(f.name) +
        "&docType=" + encodeURIComponent($("mdocTypeSelect").value || ""),
        f,
        function (pct) { btn.textContent = "Uploading… " + pct + "%"; }
      );
      resetMdocPending();
      notice("detailNotice", "Document uploaded.", "success");
      loadMentorDocs();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      btn.disabled = false; btn.textContent = "Upload";
      $("mdocError").textContent = e.message; show($("mdocError"));
    }
  }

  function activateTab(group) {
    Array.prototype.forEach.call($("editTabs").children, function (b) {
      var on = b.dataset.tab === group; b.classList.toggle("is-active", on); b.setAttribute("aria-selected", on);
    });
    Array.prototype.forEach.call($("editForm").children, function (p) { p.hidden = p.dataset.panel !== group; });
    if (group === "Status") ensureTeamsLoaded();
  }

  // --- Permission-team assignment (Status tab) ------------------------------
  // The control renders a checkbox grid of all EspoCRM Permission Teams with the
  // mentor's current teams checked, plus its own Save. Teams live on the login
  // User, so this saves via a dedicated endpoint (not the field-diff save).

  function buildTeamControl() {
    var box = document.createElement("div"); box.className = "ma__teams";
    var h = document.createElement("h4"); h.className = "ma__teams-title"; h.textContent = "Permission teams";
    var hint = document.createElement("p"); hint.className = "ma__teams-hint";
    hint.textContent = "Assign this mentor's login to one or more EspoCRM Permission Teams.";
    var body = document.createElement("div"); body.id = "teamBody"; body.className = "ma__teams-body";
    body.textContent = "Loading teams…";
    var noticeEl = document.createElement("div"); noticeEl.id = "teamNotice"; noticeEl.className = "ma__notice"; noticeEl.hidden = true;
    var actions = document.createElement("div"); actions.className = "ma__teams-actions";
    var save = document.createElement("button");
    save.type = "button"; save.id = "saveTeamsBtn"; save.className = "cbm-button ma__sm"; save.textContent = "Save teams"; save.hidden = true;
    save.addEventListener("click", saveTeams);
    actions.appendChild(save);
    box.appendChild(h); box.appendChild(hint); box.appendChild(body); box.appendChild(noticeEl); box.appendChild(actions);
    return box;
  }

  async function ensureTeamsLoaded() {
    if (!current) return;
    if (teamsLoadedFor === current.id) return;  // loaded (or in flight)
    teamsLoadedFor = current.id;
    var forId = current.id;
    var body = $("teamBody"); if (body) body.textContent = "Loading teams…";
    try {
      var res = await api("/mentors/" + encodeURIComponent(forId) + "/teams");
      if (!current || current.id !== forId) return;  // user moved on
      teamState = res;
      renderTeamControl();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      teamsLoadedFor = null;  // allow a retry on the next Status open
      if (body) body.textContent = "";
      notice("teamNotice", e.message, "error");
    }
  }

  function renderTeamControl() {
    var body = $("teamBody"); if (!body) return;
    body.innerHTML = "";
    var save = $("saveTeamsBtn");
    if (!teamState || teamState.available === false) {
      var p = document.createElement("p"); p.className = "ma__muted";
      p.textContent = (teamState && teamState.reason) || "Team assignment isn't available on this server.";
      body.appendChild(p);
      if (save) save.hidden = true;
      return;
    }
    var grid = document.createElement("div"); grid.className = "checkgrid";
    var assigned = teamState.assignedTeamIds || [];
    (teamState.teams || []).forEach(function (t) {
      var lab = document.createElement("label"); lab.className = "checkgrid__opt";
      var cb = document.createElement("input"); cb.type = "checkbox"; cb.value = t.id;
      cb.checked = assigned.indexOf(t.id) >= 0; cb.dataset.teamCb = "1";
      cb.addEventListener("change", onTeamToggle);
      lab.appendChild(cb); lab.appendChild(document.createTextNode(" " + t.name));
      grid.appendChild(lab);
    });
    if (!(teamState.teams || []).length) {
      var none = document.createElement("p"); none.className = "ma__muted";
      none.textContent = "No Permission Teams are defined in EspoCRM.";
      body.appendChild(none);
    } else {
      body.appendChild(grid);
    }
    if (save) save.hidden = false;
    teamBaseline = assigned.slice().sort().join(",");
  }

  // The control stays active even without a login (Doug's ruling); clicking a
  // team then explains why it can't be assigned yet and reverts the check.
  function onTeamToggle(ev) {
    if (teamState && teamState.provisioned === false) {
      ev.target.checked = false;
      notice("teamNotice", NO_LOGIN_TEAM_MSG, "warn");
    } else {
      hide($("teamNotice"));
    }
  }

  function checkedTeamIds() {
    return Array.prototype.map.call(
      document.querySelectorAll('#teamBody input[data-team-cb]:checked'),
      function (c) { return c.value; }
    );
  }

  function teamsDirty() {
    if (!teamState || teamState.available === false || teamState.provisioned === false) return false;
    return checkedTeamIds().slice().sort().join(",") !== teamBaseline;
  }

  async function saveTeams() {
    if (!current || !teamState) return;
    if (teamState.provisioned === false) { notice("teamNotice", NO_LOGIN_TEAM_MSG, "warn"); return; }
    var ids = checkedTeamIds();
    var btn = $("saveTeamsBtn"), orig = btn.textContent;
    btn.disabled = true; btn.textContent = "Saving…"; hide($("teamNotice"));
    try {
      var res = await api("/mentors/" + encodeURIComponent(current.id) + "/teams",
        { method: "PUT", body: JSON.stringify({ teamIds: ids }) });
      teamState.assignedTeamIds = res.assignedTeamIds || ids;
      teamBaseline = (teamState.assignedTeamIds).slice().sort().join(",");
      notice("teamNotice", "Teams updated.", "success");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("teamNotice", e.message, "error");
    } finally { btn.disabled = false; btn.textContent = orig; }
  }

  function buildField(f, value) {
    var wrap = document.createElement("div"); wrap.className = "cbm-field field-" + f.type;
    var label = document.createElement("label"); label.textContent = f.label; label.setAttribute("for", "f_" + f.name);
    // CBM_EMAIL_LOCK (mentor login integrity plan § 4.4): once the mentor has
    // a login the field shows the login's user name and cannot be edited.
    var lock = f.name === "cbmEmail" && current && current.cbmEmailLock;
    if (lock && lock.locked && lock.login) value = lock.login;
    var input = makeInput(f, value); input.id = "f_" + f.name; input.dataset.field = f.name; input.dataset.type = f.type;
    if (lock && lock.locked) {
      input.readOnly = true;
      input.classList.add("is-locked");
    }
    // Snapshot the initial (normalized) value so Save can send only changed
    // fields — re-sending an unchanged value that has drifted out of its CRM
    // enum options would 400 the whole update.
    input.dataset.original = JSON.stringify(readField(input));
    if (f.type === "bool") {
      wrap.className += " cbm-field--check";
      var lab = document.createElement("label"); lab.appendChild(input); lab.appendChild(document.createTextNode(" " + f.label));
      wrap.appendChild(lab); return wrap;
    }
    wrap.appendChild(label); wrap.appendChild(input);
    if (lock && lock.locked) {
      var why = document.createElement("p"); why.className = "field-note";
      why.textContent = "Locked: this mentor has a login" +
        (lock.login ? " (" + lock.login + ")" : "") +
        ". An administrator changes the login, the Google mailbox and this field together.";
      wrap.appendChild(why);
    }
    return wrap;
  }

  // --- WYSIWYG editor (contenteditable + minimal toolbar; no external deps) ---
  var WYSIWYG_BUTTONS = [
    { title: "Bold", label: "<b>B</b>", cmd: "bold" },
    { title: "Italic", label: "<i>I</i>", cmd: "italic" },
    { title: "Underline", label: "<u>U</u>", cmd: "underline" },
    { title: "Bulleted list", label: "&bull;", cmd: "insertUnorderedList" },
    { title: "Numbered list", label: "1.", cmd: "insertOrderedList" },
    { title: "Link", label: "Link", cmd: "createLink" },
    { title: "Remove formatting", label: "Clear", cmd: "removeFormat" },
  ];

  // Strip dangerous markup before loading CRM HTML into a contenteditable
  // (scripts won't run via innerHTML, but on* handlers / javascript: URLs can).
  function sanitizeHtml(html) {
    var tmp = document.createElement("div"); tmp.innerHTML = html || "";
    Array.prototype.forEach.call(tmp.querySelectorAll("script,style,iframe,object,embed,link,meta"), function (n) { n.remove(); });
    Array.prototype.forEach.call(tmp.querySelectorAll("*"), function (n) {
      Array.prototype.slice.call(n.attributes).forEach(function (a) {
        var name = a.name.toLowerCase(), val = (a.value || "").replace(/\s/g, "").toLowerCase();
        if (name.indexOf("on") === 0) n.removeAttribute(a.name);
        else if ((name === "href" || name === "src") && val.indexOf("javascript:") === 0) n.removeAttribute(a.name);
      });
    });
    return tmp.innerHTML;
  }

  function makeWysiwyg(value) {
    var el = document.createElement("div"); el.className = "wysiwyg";
    var area = document.createElement("div");
    area.className = "wysiwyg__area"; area.contentEditable = "true";
    area.innerHTML = sanitizeHtml(value == null ? "" : String(value));
    var bar = document.createElement("div"); bar.className = "wysiwyg__toolbar";
    WYSIWYG_BUTTONS.forEach(function (b) {
      var btn = document.createElement("button");
      btn.type = "button"; btn.className = "wysiwyg__btn"; btn.title = b.title; btn.innerHTML = b.label;
      // mousedown preventDefault keeps the editor's selection while clicking.
      btn.addEventListener("mousedown", function (ev) { ev.preventDefault(); });
      btn.addEventListener("click", function () {
        if (b.cmd === "createLink") {
          // UI-10: the link's address is asked in a pop-up when the pop-ups
          // are on; the selection is kept and put back before the link is made.
          var sel = window.getSelection();
          var range = sel && sel.rangeCount ? sel.getRangeAt(0).cloneRange() : null;
          var makeLink = function (url) {
            if (!url) return;
            if (range) { var s2 = window.getSelection(); s2.removeAllRanges(); s2.addRange(range); }
            document.execCommand("createLink", false, url);
          };
          if (window.CBMDialog) {
            var box = document.createElement("input");
            box.type = "url"; box.value = "https://"; box.style.width = "100%";
            box.setAttribute("aria-label", "Link address");
            window.CBMDialog.open({ title: "Add a link", size: "compact", body: box,
              actions: [{ label: "Add link", main: true, run: function () { makeLink(box.value.trim()); } }] });
          } else {
            makeLink(window.prompt("Link URL:", "https://")); // ui-10-fallback
          }
        } else {
          document.execCommand(b.cmd, false, null);
        }
      });
      bar.appendChild(btn);
    });
    el.appendChild(bar); el.appendChild(area);
    return el;
  }

  function makeInput(f, value) {
    var el;
    if (f.type === "enum") {
      el = document.createElement("select");
      var opts = (f.options || fieldOptions[f.name] || []).slice();
      // Keep an existing free-text value selectable even if it's not in the list.
      if (value != null && value !== "" && opts.indexOf(value) < 0) opts.unshift(value);
      if (opts.indexOf("") < 0) opts.unshift("");  // allow clearing
      opts.forEach(function (o) { el.appendChild(new Option(o === "" ? "(none)" : o, o)); });
      el.value = value == null ? "" : value;
    } else if (f.type === "multiEnum") {
      // A checkbox grid (flows into as many columns as fit) is far more compact
      // and scannable than a tall <select multiple> for these long lists.
      el = document.createElement("div"); el.className = "checkgrid";
      var sel = value || [];
      (fieldOptions[f.name] || []).forEach(function (o) {
        var lab = document.createElement("label"); lab.className = "checkgrid__opt";
        var cb = document.createElement("input"); cb.type = "checkbox"; cb.value = o; cb.checked = sel.indexOf(o) >= 0;
        lab.appendChild(cb); lab.appendChild(document.createTextNode(" " + o));
        el.appendChild(lab);
      });
    } else if (f.type === "bool") {
      el = document.createElement("input"); el.type = "checkbox"; el.checked = !!value;
    } else if (f.type === "int") {
      el = document.createElement("input"); el.type = "number"; el.value = (value == null) ? "" : value;
    } else if (f.type === "date") {
      el = document.createElement("input"); el.type = "date"; el.value = value || "";
    } else if (f.type === "wysiwyg") {
      // Standard editor (shared CBMRichText/Jodit); legacy contenteditable
      // only if the vendored script failed to load.
      el = (window.CBMRichText && window.CBMRichText.create(value)) || makeWysiwyg(value);
    } else if (f.type === "text") {
      el = document.createElement("textarea"); el.rows = 2; el.value = value == null ? "" : value;
    } else {
      el = document.createElement("input"); el.type = "text"; el.value = value == null ? "" : value;
    }
    return el;
  }

  function readField(el) {
    var t = el.dataset.type;
    if (t === "multiEnum") return Array.prototype.map.call(el.querySelectorAll("input:checked"), function (c) { return c.value; });
    if (t === "bool") return el.checked;
    if (t === "int") return el.value === "" ? null : Number(el.value);
    if (t === "date") return el.value || null;
    if (t === "wysiwyg") {
      if (el._cbmRichText) return el._cbmRichText.getValue();
      var a = el.querySelector(".wysiwyg__area");
      if (!a) return "";
      return a.textContent.trim() === "" ? "" : a.innerHTML;  // empty -> "" not "<br>"
    }
    return el.value;
  }

  function currentFormValues() {
    var v = {};
    Array.prototype.forEach.call($("editForm").querySelectorAll("[data-field]"), function (el) {
      v[el.dataset.field] = readField(el);
    });
    // A locked CBM email shows the login's user name, not the stored value;
    // completeness judges what is stored, as the server's badge does.
    if (current && current.cbmEmailLock && current.cbmEmailLock.locked) v.cbmEmail = current.cbmEmail;
    return v;
  }
  // Completeness issues the staffer must address before saving. Excludes the
  // member/Contact User assignments — the save auto-creates/reconciles those.
  // Each issue carries the editable field it maps to (or null) so the confirm
  // modal can both list it and jump the user to it on Cancel.
  function pendingCompletenessIssues(v) {
    var issues = [];
    if (!current.contactRecordId) issues.push({ field: null, text: "no linked Contact record" });
    // Background check is optional; publicProfile is not part of completeness.
    [["ethicsAgreementAccepted", "ethics agreement"],
     ["trainingCompleted", "training completed"], ["termsAccepted", "terms accepted"]].forEach(function (f) {
      if (!v[f[0]]) issues.push({ field: f[0], text: f[1] + " not confirmed" });
    });
    if (v.mentorStatus === "Active" && !(v.cbmEmail || "").trim()) issues.push({ field: "cbmEmail", text: "no {{abbr}} email address" });
    return issues;
  }

  // Jump to the first issue that maps to an editable field: switch to its tab,
  // focus it (the rich-text area / first checkbox for compound fields), scroll in.
  function focusFirstIssue(issues) {
    for (var i = 0; i < issues.length; i++) {
      if (!issues[i].field) continue;
      var el = $("f_" + issues[i].field);
      if (!el) continue;
      var panel = el.closest && el.closest(".tab-panel");
      if (panel) activateTab(panel.dataset.panel);
      var focusEl = el;
      if (el._cbmRichText) { el._cbmRichText.focus(); focusEl = null; }
      else if (el.classList && el.classList.contains("wysiwyg")) focusEl = el.querySelector(".wysiwyg__area") || el;
      else if (el.classList && el.classList.contains("checkgrid")) focusEl = el.querySelector("input") || el;
      if (focusEl && focusEl.focus) focusEl.focus();
      el.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
  }

  // --- Add a member (#102, MEMBER_ADD) ---
  // A member who does not mentor: the server makes the Contact and a mentor
  // profile typed Member, then the profile opens and the usual provisioning
  // runs (the mailbox at Accepted-Provisional; the mailbox and the login at
  // Active). Every check is made on click, in words; the button never disables.
  // The pop-up is the shared one (UI-18, CBMDialog) where it is switched on;
  // the page's own box stands in only where it is off.
  var AM_STARTS = [
    ["Accepted-Provisional", "Accepted-Provisional"],
    ["Active", "Active"],
  ];
  var AM_START_HELP = {
    "Accepted-Provisional": "Sets up the chapter mailbox now, and the sign-in once they are Active.",
    "Active": "Sets up the chapter mailbox and the sign-in now.",
  };

  // The form, shared by both pop-ups: {node, values(), missing(), dirty()}.
  function addMemberForm() {
    var form = document.createElement("div"); form.className = "ma__addmember";
    function field(id, label, type, cls) {
      var wrap = document.createElement("label"); wrap.className = "ma__addmember-field" + (cls ? " " + cls : "");
      var span = document.createElement("span"); span.textContent = label; wrap.appendChild(span);
      var input = document.createElement("input"); input.type = type; input.id = id;
      wrap.appendChild(input); form.appendChild(wrap); return input;
    }
    var first = field("amFirst", "First name", "text");
    var last = field("amLast", "Last name", "text");
    var email = field("amEmail", "Personal email", "email", "ma__addmember-field--wide");
    var phone = field("amPhone", "Phone (optional)", "tel");
    var sWrap = document.createElement("label"); sWrap.className = "ma__addmember-field";
    var sSpan = document.createElement("span"); sSpan.textContent = "Start at"; sWrap.appendChild(sSpan);
    var status = document.createElement("select"); status.id = "amStatus";
    AM_STARTS.forEach(function (o) {
      var opt = document.createElement("option"); opt.value = o[0]; opt.textContent = o[1]; status.appendChild(opt);
    });
    sWrap.appendChild(status);
    var help = document.createElement("small"); help.className = "ma__addmember-help";
    function showHelp() { help.textContent = AM_START_HELP[status.value] || ""; }
    status.addEventListener("change", showHelp); showHelp();
    sWrap.appendChild(help);
    form.appendChild(sWrap);
    var inputs = [first, last, email, phone];
    return {
      node: form,
      first: first,
      values: function () {
        return { firstName: first.value.trim(), lastName: last.value.trim(),
                 emailAddress: email.value.trim(), phoneNumber: phone.value.trim(),
                 mentorStatus: status.value };
      },
      missing: function () {
        var m = [];
        if (!first.value.trim()) m.push("a first name");
        if (!last.value.trim()) m.push("a last name");
        if (!email.value.trim()) m.push("a personal email address");
        return m.length ? "To add a member, give " + m.join(" and ") + "." : "";
      },
      dirty: function () { return inputs.some(function (i) { return i.value.trim(); }); },
    };
  }

  // After the server made the member: open the profile and run provisioning.
  async function afterMemberAdded(out) {
    listDirty = true;
    await openMentor(out.id);
    var warn = (out.warnings && out.warnings.length) ? " " + out.warnings.join(" ") : "";
    var how = out.contact === "created" ? "with a new contact" : "with the contact already holding that email";
    if (current && current.id === out.id && needsProvisioning(current)) {
      var what = needsEmailAccount(current) ? "email account" : "login";
      notice("detailNotice", "Member added, " + how + ". Setting up their " + what + "…" + warn, warn ? "warn" : "success");
      startProvision(current.id, what);
    } else {
      notice("detailNotice", "Member added, " + how + "." + warn, warn ? "warn" : "success");
    }
  }

  function postMember(values) {
    return api("/mentors", { method: "POST", body: JSON.stringify(values) });
  }

  function openAddMember() {
    if (window.CBMDialog && CBMDialog.open) { openAddMemberShared(); return; }
    openAddMemberOwn();
  }

  // The shared pop-up: Add the member is the main button, Cancel the grey one
  // on the right; a problem goes in the foot, and a repeat offers its profile.
  function openAddMemberShared() {
    var f = addMemberForm();
    var intro = document.createElement("p"); intro.className = "ma__addmember-intro";
    intro.textContent = "For someone who will use the applications but does not mentor. " +
      "This makes their contact and a member profile, then sets up their chapter mailbox and sign-in.";
    var body = document.createElement("div"); body.appendChild(intro); body.appendChild(f.node);
    var d = CBMDialog.open({
      title: "Add a member",
      body: body,
      dirty: f.dirty,
      actions: [{
        label: "Add the member", main: true,
        run: function (dlg) {
          var missing = f.missing();
          if (missing) { dlg.say(missing); return false; }
          dlg.say("");
          return postMember(f.values()).then(function (out) {
            dlg.close();
            afterMemberAdded(out);
            return false;
          }, function (e) {
            if (e.status === 401) { dlg.close(); showLogin(); return false; }
            if (e.status === 409 && e.extra && e.extra.mentorId) {
              var id = e.extra.mentorId;
              dlg.ask(e.message, [{ label: "Open that profile", main: true,
                run: function (h) { h.close(); openMentor(id); return false; } }], "Back");
              return false;
            }
            dlg.say(e.message);
            return false;
          });
        },
      }],
    });
    return d;
  }

  // The page's own box, where the shared pop-up is switched off.
  function openAddMemberOwn() {
    var prev = document.getElementById("addMemberModal"); if (prev) prev.remove();
    var f = addMemberForm();
    var overlay = document.createElement("div"); overlay.id = "addMemberModal"; overlay.className = "modal-overlay";
    var card = document.createElement("div"); card.className = "modal-card ma__addmember-card";
    var h = document.createElement("h3"); h.textContent = "Add a member"; card.appendChild(h);
    var p = document.createElement("p");
    p.textContent = "For someone who will use the applications but does not mentor. " +
      "This makes their contact and a member profile, then sets up their chapter mailbox and sign-in.";
    card.appendChild(p);
    card.appendChild(f.node);
    var msg = document.createElement("div"); msg.className = "ma__notice"; msg.hidden = true; card.appendChild(msg);
    var actions = document.createElement("div"); actions.className = "modal-actions";
    var openBtn = document.createElement("button"); openBtn.type = "button"; openBtn.className = "cbm-button cbm-button--secondary"; openBtn.textContent = "Open that profile"; openBtn.hidden = true;
    var ok = document.createElement("button"); ok.type = "button"; ok.className = "cbm-button"; ok.textContent = "Add the member";
    var cancel = document.createElement("button"); cancel.type = "button"; cancel.className = "cbm-button cbm-button--secondary"; cancel.textContent = "Cancel";
    var existingId = null;
    function say(text) { msg.textContent = text; msg.className = "ma__notice is-error"; msg.hidden = false; }
    function close() { overlay.remove(); document.removeEventListener("keydown", onKey); }
    function onKey(e) { if (e.key === "Escape") close(); }
    cancel.addEventListener("click", close);
    openBtn.addEventListener("click", function () { close(); if (existingId) openMentor(existingId); });
    ok.addEventListener("click", async function () {
      var missing = f.missing();
      if (missing) { say(missing); return; }
      var done = window.CBMBusy ? CBMBusy.start(ok) : function () {};
      try {
        var out = await postMember(f.values());
        close();
        await afterMemberAdded(out);
      } catch (e) {
        if (e.status === 401) { close(); showLogin(); return; }
        if (e.status === 409 && e.extra && e.extra.mentorId) {
          existingId = e.extra.mentorId; openBtn.hidden = false;
        }
        say(e.message);
      } finally { done(); }
    });
    document.addEventListener("keydown", onKey);
    // UI-18: the actions on the left, Cancel the rightmost.
    actions.appendChild(openBtn); actions.appendChild(ok); actions.appendChild(cancel); card.appendChild(actions);
    overlay.appendChild(card); document.body.appendChild(overlay);
    f.first.focus();
  }

  // Generic confirm modal. `opts`: {title, intro, items[], outro, cancelLabel,
  // confirmLabel, onConfirm, onCancel}. Cancel is the safe/default action (focused).
  function modalConfirm(opts) {
    var prev = document.getElementById("confirmModal"); if (prev) prev.remove();
    var overlay = document.createElement("div"); overlay.id = "confirmModal"; overlay.className = "modal-overlay";
    var card = document.createElement("div"); card.className = "modal-card";
    var h = document.createElement("h3"); h.textContent = opts.title; card.appendChild(h);
    if (opts.intro) { var p = document.createElement("p"); p.textContent = opts.intro; card.appendChild(p); }
    if (opts.items && opts.items.length) {
      var ul = document.createElement("ul");
      opts.items.forEach(function (t) { var li = document.createElement("li"); li.textContent = t; ul.appendChild(li); });
      card.appendChild(ul);
    }
    if (opts.outro) { var p2 = document.createElement("p"); p2.textContent = opts.outro; card.appendChild(p2); }
    var actions = document.createElement("div"); actions.className = "modal-actions";
    var cancel = document.createElement("button"); cancel.type = "button"; cancel.className = "cbm-button cbm-button--secondary"; cancel.textContent = opts.cancelLabel;
    var ok = document.createElement("button"); ok.type = "button"; ok.className = "cbm-button"; ok.textContent = opts.confirmLabel;
    function close() { overlay.remove(); document.removeEventListener("keydown", onKey); }
    function onKey(e) { if (e.key === "Escape") close(); }
    cancel.addEventListener("click", function () { close(); if (opts.onCancel) opts.onCancel(); });
    ok.addEventListener("click", function () { close(); opts.onConfirm(); });
    overlay.addEventListener("click", function (e) { if (e.target === overlay) close(); });
    document.addEventListener("keydown", onKey);
    actions.appendChild(cancel); actions.appendChild(ok); card.appendChild(actions);
    overlay.appendChild(card); document.body.appendChild(overlay);
    cancel.focus();
  }

  function showConfirmModal(issues, onConfirm, onCancel) {
    // Cancel returns the user to the first unresolved field rather than dropping
    // them into a multi-tab form with nothing highlighted.
    modalConfirm({
      title: "This record is still incomplete",
      intro: "The following still need attention:",
      items: issues.map(function (i) { return i.text; }),
      outro: "Cancel to fix it, or save anyway?",
      cancelLabel: "Cancel", confirmLabel: "Save anyway",
      onConfirm: onConfirm, onCancel: onCancel,
    });
  }

  // Fields the user has changed but not yet saved (readField != render snapshot).
  function unsavedFieldLabels() {
    var labels = [];
    Array.prototype.forEach.call($("editForm").querySelectorAll("[data-field]"), function (el) {
      if (JSON.stringify(readField(el)) !== el.dataset.original) {
        var spec = fieldSpec.filter(function (f) { return f.name === el.dataset.field; })[0];
        labels.push(spec ? spec.label : el.dataset.field);
      }
    });
    if (teamsDirty()) labels.push("Permission teams");
    return labels;
  }

  // Warn before leaving the detail view with unsaved edits (Save re-baselines the
  // snapshots, so a clean save leaves nothing to warn about).
  function showDiscardModal(labels, onDiscard) {
    modalConfirm({
      title: "Discard unsaved changes?",
      intro: "You have unsaved changes to these fields:",
      items: labels,
      outro: "Keep editing to save them, or discard and return to the list.",
      cancelLabel: "Keep editing", confirmLabel: "Discard changes",
      onConfirm: onDiscard,
    });
  }

  // The two provisioning events, both driven through the live status window
  // rather than the PUT (creating a mailbox yields a temporary password that has
  // to be shown to a human). The server decides WHICH one runs, from the mentor's
  // status — these only decide whether to ask.
  //
  // "Accepted-Provisional" is the signal to create the Google account; the flow
  // then moves the mentor to "Provisional". A mentor already at "Provisional"
  // with no CBM address never got one (or lost it), so that is a recovery run.
  function needsEmailAccount(m) {
    if (m.mentorStatus === "Accepted-Provisional") return true;
    return m.mentorStatus === "Provisional" && !(m.cbmEmail || "").trim();
  }

  // An Approved/Active mentor with no login User needs one provisioned.
  function needsLogin(m) {
    return (m.mentorStatus === "Approved" || m.mentorStatus === "Active") && !m.assignedUserId;
  }

  function needsProvisioning(m) {
    return needsEmailAccount(m) || needsLogin(m);
  }

  // What a message calls the person: a profile typed Member is a member,
  // never a mentor (core/member_kinds.py); everyone else reads as before.
  function personWord(m) { return m && m.mentorType === "Member" ? "member" : "mentor"; }

  function rebaseline() {
    // Re-baseline the change snapshots to the just-saved state, so a later edit
    // that reverts a field to its render-time value is still sent.
    Array.prototype.forEach.call($("editForm").querySelectorAll("[data-field]"), function (el) {
      el.dataset.original = JSON.stringify(readField(el));
    });
  }

  async function doSave(changes) {
    $("saveBtn").disabled = true;
    try {
      // provision:false — the field save never provisions inline; if a login is
      // needed we drive it through the streaming status window below.
      current = await api("/mentors/" + encodeURIComponent(current.id), { method: "PUT", body: JSON.stringify({ changes: changes, provision: false }) });
      listDirty = true;
      rebaseline();
      $("detailName").textContent = current.name || "(unnamed mentor)";
      renderReadonly(current);
      if (pilotPop) pilotAfterSave(Object.keys(changes));
      // Non-fatal server-side notes (e.g. a drifted enum value dropped rather
      // than failing the save) — the save succeeded, but the user should know.
      var warn = (current.warnings && current.warnings.length) ? " " + current.warnings.join(" ") : "";
      if (needsProvisioning(current)) {
        var what = needsEmailAccount(current) ? "email account" : "login";
        notice("detailNotice", "Saved. Setting up the " + personWord(current) + "'s " + what + "…" + warn, warn ? "warn" : "success");
        startProvision(current.id, what);
      } else if (warn) {
        notice("detailNotice", "Saved, with a note:" + warn, "warn");
      } else {
        notice("detailNotice", "Saved.", "success");
      }
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("detailNotice", e.message, "error");
      // In the Edit pop-up the message goes where the member is looking.
      if (pilotPop && !pilotPop.hidden) { $("maEditMsg").textContent = e.message; $("maEditMsg").hidden = false; }
    } finally { $("saveBtn").disabled = false; }
  }

  // --- live provisioning status window (Server-Sent Events) ---
  var PROV_ICON = { running: "⏳", done: "✓", error: "✗" };

  function startProvision(id, what) {
    var modal = buildProvisionModal(what, personWord(current && current.id === id ? current : null));
    streamProvision(id, modal.onEvent)
      .catch(function (e) {
        if (e && e.status === 401) { modal.close(); showLogin(); return; }
        modal.onEvent({ step: "login", status: "error", message: (e && e.message) || "Provisioning failed." });
      })
      .finally(function () { modal.finish(); });
  }

  // POST + read the text/event-stream body (EventSource is GET-only). Parses
  // "data: {json}\n\n" frames and forwards each parsed event.
  async function streamProvision(id, onEvent) {
    var resp = await fetch(API + "/mentors/" + encodeURIComponent(id) + "/provision", {
      method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }
    });
    if (!resp.ok) {
      if (resp.status === 401) { var err = new Error("auth"); err.status = 401; throw err; }
      onEvent({ step: "login", status: "error", message: "Could not start provisioning (" + resp.status + ")." });
      return;
    }
    var reader = resp.body.getReader(), dec = new TextDecoder(), buf = "";
    while (true) {
      var r = await reader.read();
      if (r.done) break;
      buf += dec.decode(r.value, { stream: true });
      var frames = buf.split("\n\n"); buf = frames.pop();
      frames.forEach(function (frame) {
        var data = frame.split("\n").filter(function (l) { return l.indexOf("data:") === 0; })
          .map(function (l) { return l.slice(5).trim(); }).join("");
        if (!data) return;
        try { onEvent(JSON.parse(data)); } catch (e) {}
      });
    }
  }

  function buildProvisionModal(what, who) {
    who = who || "mentor";
    var prev = document.getElementById("provModal"); if (prev) prev.remove();
    var overlay = document.createElement("div"); overlay.id = "provModal"; overlay.className = "modal-overlay";
    var card = document.createElement("div"); card.className = "modal-card";
    var h = document.createElement("h3");
    h.textContent = "Setting up the " + who + "'s " + (what || "login");
    card.appendChild(h);
    var ul = document.createElement("ul"); ul.className = "prov-steps"; card.appendChild(ul);
    var extra = document.createElement("div"); card.appendChild(extra);
    var actions = document.createElement("div"); actions.className = "modal-actions";
    var closeBtn = document.createElement("button"); closeBtn.type = "button"; closeBtn.className = "cbm-button";
    closeBtn.textContent = "Working…"; closeBtn.disabled = true;
    var finished = false;
    function close() {
      overlay.remove(); document.removeEventListener("keydown", onKey);
      // Refresh the detail so the badge + assigned-user reflect the new login.
      if (current) openMentor(current.id);
    }
    function onKey(e) { if (e.key === "Escape" && finished) close(); }
    closeBtn.addEventListener("click", function () { if (finished) close(); });
    document.addEventListener("keydown", onKey);
    actions.appendChild(closeBtn); card.appendChild(actions);
    overlay.appendChild(card); document.body.appendChild(overlay);

    var lines = {};  // step -> <li>
    function upsert(step, status, message) {
      var li = lines[step];
      if (!li) {
        li = document.createElement("li"); li.className = "prov-step";
        var icon = document.createElement("span"); icon.className = "prov-step__icon";
        var txt = document.createElement("span"); txt.className = "prov-step__text";
        li.appendChild(icon); li.appendChild(txt); ul.appendChild(li); lines[step] = li;
      }
      li.className = "prov-step is-" + status;
      li.querySelector(".prov-step__icon").textContent = PROV_ICON[status] || "";
      li.querySelector(".prov-step__text").textContent = message;
    }
    function done() {
      finished = true; closeBtn.disabled = false; closeBtn.textContent = "Close"; closeBtn.focus();
    }
    function showCreds(result) {
      if (!result || !result.tempPassword) return;
      var box = document.createElement("div"); box.className = "prov-creds";
      box.innerHTML = "The " + who + "'s mailbox has been created. Give them this temporary password (they'll be asked to change it at first sign-in):<br>" +
        "Sign-in: <code>" + escapeHtml(result.email || "") + "</code><br>" +
        "Temp password: <code>" + escapeHtml(result.tempPassword) + "</code>" +
        (result.recoveryEmail ? "<br>A password-reset can also be sent to their personal email: <code>" + escapeHtml(result.recoveryEmail) + "</code>." : "");
      extra.appendChild(box);
    }
    return {
      onEvent: function (ev) {
        if (ev.step === "done") { showCreds(ev.result); done(); return; }
        if (!ev.step) return;
        upsert(ev.step, ev.status, ev.message || "");
        if (ev.status === "error") { if (ev.mailboxCreated) showCreds(ev); done(); }
      },
      finish: function () { if (!finished) done(); },
      close: close,
    };
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  // --- Email Setup (admin only) ---
  async function openSetup() {
    hide($("setupNotice"));
    $("setupStatus").textContent = "Loading…";
    showSetup();
    try {
      var s = await api("/setup/google");
      if (!s.available) {
        $("setupStatus").textContent = s.reason || "In-app setup is unavailable on this server.";
        $("setupForm").hidden = true;
        return;
      }
      $("setupForm").hidden = false;
      $("su_admin").value = s.delegatedAdmin || "";
      $("su_json").value = "";
      $("su_json").placeholder = s.configured
        ? "A key is already stored. Leave blank to keep it, or paste a new key to replace it."
        : "Paste the service-account JSON key.";
      $("su_check").checked = s.directoryCheck !== false;
      $("su_create").checked = !!s.createMailbox;
      $("su_group").value = s.membersGroup || "";
      $("setupStatus").textContent = s.configured
        ? ("Configured ✓" + (s.updatedAt ? " — last updated " + String(s.updatedAt).slice(0, 10) : ""))
        : (s.fromSystemSettings
          ? "The Google Workspace connection in use comes from System Settings. Nothing is stored on this screen. Test connection tests that connection."
          : "Not configured yet.");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      $("setupStatus").textContent = ""; notice("setupNotice", e.message, "error");
    }
  }

  function setupPayload() {
    return {
      service_account_json: $("su_json").value,
      delegated_admin: $("su_admin").value.trim(),
      directory_check: $("su_check").checked,
      create_mailbox: $("su_create").checked,
      members_group: $("su_group").value.trim(),
    };
  }

  async function saveSetup() {
    hide($("setupNotice")); $("setupSaveBtn").disabled = true;
    try {
      await api("/setup/google", { method: "PUT", body: JSON.stringify(setupPayload()) });
      notice("setupNotice", "Saved.", "success");
      openSetup();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("setupNotice", e.message, "error");
    } finally { $("setupSaveBtn").disabled = false; }
  }

  async function testSetup() {
    hide($("setupNotice")); $("setupTestBtn").disabled = true;
    notice("setupNotice", "Testing the connection…", "success");
    try {
      var r = await api("/setup/google/test", { method: "POST", body: JSON.stringify(setupPayload()) });
      notice("setupNotice", r.message, r.ok ? "success" : "error");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("setupNotice", e.message, "error");
    } finally { $("setupTestBtn").disabled = false; }
  }

  $("saveBtn").addEventListener("click", function () {
    if (!current) return;
    var changes = {};
    Array.prototype.forEach.call($("editForm").querySelectorAll("[data-field]"), function (el) {
      var cur = readField(el);
      // Only send fields the user actually changed (see buildField snapshot).
      if (JSON.stringify(cur) !== el.dataset.original) changes[el.dataset.field] = cur;
    });
    // Pre-save completeness check: if the record will still be incomplete, ask
    // for confirmation (styled modal). Cancel -> stay in edit mode, no save.
    var issues = pendingCompletenessIssues(currentFormValues());
    if (issues.length) showConfirmModal(issues, function () { doSave(changes); }, function () { focusFirstIssue(issues); });
    else doSave(changes);
  });

  // --- login faults (mentor login integrity plan § 4.2, step 4b) ---
  var faultsGrid = null;
  function fmtDay(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    return isNaN(d) ? "" : d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  }
  function faultBadge(n) {
    var b = $("faultsBtn");
    b.textContent = n ? "Login faults (" + n + ")" : "Login faults";
    b.classList.toggle("is-alert", !!n);
  }
  async function refreshFaultCount() {
    if (!integrityFaults) return;
    try {
      var r = await api("/integrity/faults");
      faultBadge((r.faults || []).filter(function (f) { return !f.acknowledged; }).length);
    } catch (e) {}
  }
  function openFaults() { hideAll(); show($("faultsView")); loadFaults(); }
  async function loadFaults() {
    hide($("faultsNotice"));
    try {
      var r = await busyOver($("faultsView"), api("/integrity/faults"));
      renderFaults(r.faults || []);
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("faultsNotice", "Could not load the login faults: " + e.message, "error");
    }
  }
  function renderFaults(faults) {
    var body = $("faultsBody"); body.innerHTML = "";
    faultBadge(faults.filter(function (f) { return !f.acknowledged; }).length);
    $("faultsTable").hidden = !faults.length;
    $("faultsEmpty").hidden = !!faults.length;
    faults.forEach(function (f) {
      var tr = document.createElement("tr");
      var c1 = document.createElement("td");
      c1.textContent = f.conditionLabel;
      c1.setAttribute("data-sort", String(f.condition));
      if (f.isNew) { var tag = document.createElement("span"); tag.className = "ma__new-tag"; tag.textContent = "New"; c1.appendChild(document.createTextNode(" ")); c1.appendChild(tag); }
      var c2 = document.createElement("td"); c2.textContent = f.summary;
      var c3 = document.createElement("td");
      (f.mentors || []).forEach(function (m, i) {
        if (i) c3.appendChild(document.createTextNode(", "));
        var a = document.createElement("a"); a.href = "?mentor=" + encodeURIComponent(m.id); a.textContent = m.name;
        a.addEventListener("click", function (ev) { ev.preventDefault(); openMentor(m.id); });
        c3.appendChild(a);
      });
      if (!(f.mentors || []).length) c3.textContent = f.login || "";
      var c4 = document.createElement("td"); c4.textContent = fmtDay(f.firstSeen);
      c4.setAttribute("data-sort", f.firstSeen || "");
      var c5 = document.createElement("td");
      renderAck(c5, f);
      [c1, c2, c3, c4, c5].forEach(function (td) { tr.appendChild(td); });
      body.appendChild(tr);
    });
    if (!faultsGrid && window.CBMGrid) faultsGrid = CBMGrid.enhance($("faultsTable"), { key: "mentoradmin.faults" });
  }
  function renderAck(cell, f) {
    cell.innerHTML = "";
    if (f.acknowledged) {
      var who = document.createElement("div");
      who.textContent = (f.acknowledged.by || "Someone") + ", " + fmtDay(f.acknowledged.at);
      var note = document.createElement("div"); note.className = "ma__muted"; note.textContent = f.acknowledged.note;
      cell.appendChild(who); cell.appendChild(note);
      return;
    }
    var btn = document.createElement("button");
    btn.type = "button"; btn.className = "cbm-button cbm-button--secondary ma__sm"; btn.textContent = "Acknowledge";
    btn.addEventListener("click", function () { ackForm(cell, f); });
    cell.appendChild(btn);
  }
  function ackForm(cell, f) {
    cell.innerHTML = "";
    var ta = document.createElement("textarea");
    ta.rows = 2; ta.className = "ma__ack-note"; ta.placeholder = "How is this being handled?";
    ta.setAttribute("aria-label", "Acknowledgement note");
    var err = document.createElement("p"); err.className = "form-error"; err.hidden = true;
    var save = document.createElement("button");
    save.type = "button"; save.className = "cbm-button ma__sm"; save.textContent = "Acknowledge";
    var cancel = document.createElement("button");
    cancel.type = "button"; cancel.className = "cbm-button cbm-button--secondary ma__sm"; cancel.textContent = "Cancel";
    cancel.addEventListener("click", function () { renderAck(cell, f); });
    save.addEventListener("click", async function () {
      err.hidden = true;
      if (!ta.value.trim()) { err.textContent = "Write a note saying how this fault is being handled."; err.hidden = false; ta.focus(); return; }
      try {
        var r = await api("/integrity/faults/" + encodeURIComponent(f.id) + "/acknowledge",
          { method: "POST", body: JSON.stringify({ note: ta.value }) });
        Object.assign(f, r.fault);
        renderAck(cell, f);
        refreshFaultCount();
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        err.textContent = e.message; err.hidden = false;
      }
    });
    cell.appendChild(ta); cell.appendChild(err); cell.appendChild(save); cell.appendChild(cancel);
    ta.focus();
  }

  // --- boot ---
  // Deep links from the integrity digest: ?mentor=<id> opens that mentor,
  // ?faults=1 opens the Login faults list.
  (async function init() {
    try {
      var u = await api("/session"); setUser(u); await bootList();
      refreshFaultCount();
      var q = new URLSearchParams(location.search);
      if (q.get("mentor")) {
        // ?tab=feedback&response=<id>: a follow-up alert's link.
        if (q.get("tab") === "feedback" && feedbackEnabled) feedbackOpen = q.get("response") || null;
        await openMentor(q.get("mentor"));
        if (q.get("tab") === "feedback" && feedbackEnabled && $("maFeedback")) {
          activateTab("__feedback"); loadMentorFeedback();
        }
      }
      else if (q.get("faults") && integrityFaults) openFaults();
    }
    catch (e) { bootFail(e); }
  })();
})();
