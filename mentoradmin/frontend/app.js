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
  var hostedFigures = false;   // HOSTED_FIGURES + feedback surveys: the Feedback figures button (topic 124)
  var historyEnabled = false; // RECORD_HISTORY_TAB: shows the History tab
  var feedbackEnabled = false; // FEEDBACK_SURVEYS: shows the Feedback tab
  var feedbackOpen = null;     // ?response=<id>: open that response at once (an alert's link)
  var feedbackPanel = null;
  var ambassadorEnabled = false; // AMBASSADOR_PROGRAM: the read-only Ambassador tab
  var resourcesEnabled = false;  // RESOURCES_CLIENT_LINKS: what the member opened (#158)
  var tempPasswordEmail = false; // TEMP_PASSWORD_EMAIL: Other Actions ▾ with Send a new temporary password (topic 149)
  var memberRegistration = false; // MEMBER_REGISTRATION: teams chosen before approval; a Member's own checks (#130)
  var historyPanel = null;    // the CBMHistory panel for the open mentor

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
      var err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
      err.status = resp.status;
      err.code = resp.headers.get("X-CBM-Refusal") || "";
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
    resourcesEnabled = !!user.resourcesEnabled && !!window.CBMResourceLinks;
    $("setupBtn").hidden = !isAdmin;
    integrityFaults = !!user.integrityFaults;
    $("faultsBtn").hidden = !integrityFaults;
    // Feedback figures (topic 124, AA4): the Feedback page in this
    // application. Left out while the switch or the page's own is off.
    hostedFigures = !!user.hostedFigures && !!user.feedbackEnabled;
    $("figuresBtn").hidden = !hostedFigures;
    tempPasswordEmail = !!user.tempPasswordEmail;
    memberRegistration = !!user.memberRegistration;
    setupOtherActions();
  }

  function notice(elId, text, kind) {
    var n = $(elId); n.textContent = text;
    n.className = "ma__notice " + (kind === "error" ? "is-error" : kind === "warn" ? "is-warn" : "is-success");
    show(n); n.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  // A press while the button's own request is still running (UI-8, #147): it
  // starts nothing and says so. True when it was such a press.
  function stillBusy(btn, noticeId, text) {
    return CBMBusy.held(btn, function () { notice(noticeId, text, "warn"); });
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
  $("setupBtn").addEventListener("click", function () { openSetup(); });
  $("faultsBtn").addEventListener("click", function () { openFaults(); });
  $("figuresBtn").addEventListener("click", function () { openFigures(); });

  // --- Feedback figures (topic 124, AA4) ---
  // A page of its own in the same tab (figures.html), whose "← Back to
  // Mentors" returns to the roster as it was (UI-30): the filters and sort
  // are the toolbar's own memory; the search and where the list was
  // scrolled are kept here for the one return.
  var RETURN_KEY = "mentoradmin.rosterReturn";
  function rosterScroller() {
    var n = $("mentorTable").parentElement;
    while (n && n !== document.body) {
      if (n.scrollHeight > n.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(n).overflowY)) return n;
      n = n.parentElement;
    }
    return null;
  }
  function openFigures() {
    try {
      var box = $("rosterBar").querySelector(".cbm-bar__searchbox");
      var sc = rosterScroller();
      sessionStorage.setItem(RETURN_KEY, JSON.stringify({
        search: box ? box.value : "", y: window.scrollY || 0, top: sc ? sc.scrollTop : 0,
      }));
    } catch (e) { /* storage refused: the roster opens at its top */ }
    location.href = "/mentoradmin/figures.html";
  }
  function restoreRoster() {
    var saved = null;
    try { saved = JSON.parse(sessionStorage.getItem(RETURN_KEY) || "null"); sessionStorage.removeItem(RETURN_KEY); }
    catch (e) { saved = null; }
    if (!saved) return;
    var box = $("rosterBar").querySelector(".cbm-bar__searchbox");
    if (box && saved.search) {
      box.value = saved.search;
      box.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    }
    setTimeout(function () {
      var sc = rosterScroller();
      if (sc && saved.top) sc.scrollTop = saved.top;
      if (saved.y) window.scrollTo(0, saved.y);
    }, 0);
  }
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
    show($("loadingState")); hide($("mentorTable"));
    ensureRosterGrid();
    try {
      var res = await busyOver($("listView"), api("/mentors"));
      mentors = res.mentors || [];
      // False when the server couldn't read CEngagement (metric columns come
      // back blank) — noted on the count line so blanks aren't read as zeros.
      metricsAvailable = res.metricsAvailable !== false;
      mentorTypeOptions = res.mentorTypeOptions || [];
      termsAvailable = "termsAvailable" in res ? res.termsAvailable : null;
      rosterLoaded = true;
      // The member's remembered filters are in place before the first draw.
      if (rosterGrid && rosterGrid.bar) await rosterGrid.bar.ready;
      if (rosterGrid && rosterGrid.bar) rosterGrid.bar.refresh();   // the choices follow the roster
      renderTable();
      // Blank client counts must not be read as zeros.
      if (!metricsAvailable) notice("listNotice", "Client counts are unavailable: your account cannot read engagements.", "warn");
      else if (termsAvailable === false) notice("listNotice", "Who has accepted the terms could not be read, so that filter is missing. Reload the page to try again.", "warn");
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
  // The value a roster column sorts by: Unlimited above every number in
  // Available, a blank count last whichever way (the shared grid's rule).
  function sortVal(m, k) {
    if (k === "availableCapacity") return m.availableCapacity === -1 ? Infinity : (typeof m.availableCapacity === "number" ? m.availableCapacity : null);
    if (k === "activeClients" || k === "maxCapacity" || k === "assignedLast30" || k === "lifetimeClients")
      return typeof m[k] === "number" ? m[k] : null;
    return m[k] == null ? "" : String(m[k]);
  }

  // --- the roster's toolbar and filters (UI-31) ---
  // The toolbar, the filter panel, the label, the count, the search and
  // nothing-found are the shared ones (/shared/gridbar.js): this page
  // declares three filters and writes no control of its own. Status takes
  // several values (a roster is read as "Active and Provisional"); so do
  // Record and Type (#139; one value each while the setting FILTER_SEVERAL
  // is off). Their choices come from the roster itself; Type also offers
  // every type the CRM has. All three are compared by `field` in the browser.
  var mentorTypeOptions = [];   // the CRM's full mentorType list
  var rosterLoaded = false;
  var termsAvailable = null;    // null: the terms page is off; false: not readable now
  function rosterFilters() {
    return [
      { key: "status", label: "Status", kind: "several", field: "status",
        options: function () { return distinct(function (m) { return [m.status]; }); } },
      { key: "record", label: "Record", kind: "several", was: "one", field: "recordStatus",
        options: function () { return distinct(function (m) { return [m.recordStatus]; }); } },
      { key: "type", label: "Type", kind: "several", was: "one", field: "mentorType",
        options: function () { return withOptions(mentorTypeOptions, distinct(function (m) { return [m.mentorType]; })); } },
      // Who has accepted the terms (#177), while the page at sign-in is on.
      // One value: a Yes or No question.
      { key: "terms", label: "Terms accepted", kind: "one", why: "yes-no", field: "termsAccepted", notSet: false,
        when: function () { return termsAvailable === true; },
        options: [{ value: "Yes", label: "Yes" }, { value: "No", label: "No" }] },
    ];
  }
  // What the search reads: every column the roster shows, and the expertise
  // and focus areas the search has always read.
  function rosterText(m) {
    return [m.name, m.cbmEmail, m.recordStatus, m.status, m.mentorType, fmtDate(m.createdAt),
            num(m.activeClients), num(m.maxCapacity), m.availableCapacity === -1 ? "Unlimited" : num(m.availableCapacity),
            num(m.assignedLast30), num(m.lifetimeClients),
            (m.expertise || []).join(" "), (m.focusAreas || []).join(" ")].join(" ");
  }

  // The shared grid on the roster (prds/shared-grid-plan.md § 9): it holds
  // the sort; the rows are drawn here, after the search and filters.
  var ROSTER_DEFAULT = [{ col: "name", dir: "asc" }];
  var rosterGrid = null;
  function rosterKeys() { var k = rosterGrid ? rosterGrid.keys() : []; return k.length ? k : ROSTER_DEFAULT; }
  function ensureRosterGrid() {
    if (rosterGrid || !window.CBMGrid) return;
    // UI-37: the roster fits the window and scrolls sideways in its own box,
    // with the mentor's name pinned, so the page itself never scrolls sideways.
    rosterGrid = CBMGrid.enhance($("mentorTable"), { key: "mentoradmin.roster", sort: ROSTER_DEFAULT, onSort: function () { renderTable(); },
      fit: true,
      toolbar: {
        host: $("rosterBar"), noun: "mentor|mentors", filters: rosterFilters(), text: rosterText,
        actions: $("rosterActions"), empty: "No mentors yet.",
        onChange: function () { renderTable(); },
      } });
  }

  function renderTable() {
    ensureRosterGrid();
    if (!rosterLoaded) return;
    var bar = rosterGrid && rosterGrid.bar;
    var rows = mentors.filter(function (m) { return !bar || bar.test(m); });
    rows = window.CBMGrid ? CBMGrid.sortBy(rows, rosterKeys(), sortVal) : rows;

    var tb = $("mentorBody"); tb.innerHTML = "";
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
    if (rosterGrid) rosterGrid.refresh();
    if (bar) bar.drawn({ shown: rows.length, total: mentors.length, tbody: tb });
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
    // Other Actions ▾ stays after Save changes (UI-9; topic 149).
    if (bar && $("maOtherActions")) bar.appendChild($("maOtherActions"));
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
    ["Mentor Status", ["mentorStatus", "mentorType", "acceptingNewClients", "maximumClientCapacity",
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
    var cdBlock = form.querySelector("[data-cdetails]");
    PILOT_SECTIONS.forEach(function (sx) {
      section(sx[0], sx[1]);
      // The Contact's lists follow the section whose boxes they replace.
      if (sx[0] === "Contact and personal" && cdBlock) {
        var cs = document.createElement("section"); cs.className = "ma__editsec";
        var ct = document.createElement("h3"); ct.textContent = "Emails, phones, postal addresses and companies";
        cs.appendChild(ct); cs.appendChild(cdBlock); body.appendChild(cs);
      }
    });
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
    foot.appendChild($("saveBtn")); foot.appendChild(cancel);   // Cancel rightmost (UI-18)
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
    if (footBack) { footBack(); return; }   // Escape over a question goes back to the form
    var labels = unsavedFieldLabels();
    if (!labels.length) { pilotClose(); return; }
    modalConfirm({
      title: "Discard unsaved changes?", intro: "You have unsaved changes to these fields:", items: labels,
      outro: "Keep editing to save them, or discard them.", cancelLabel: "Keep editing", confirmLabel: "Discard changes",
      onConfirm: function () { pilotClose(); openMentor(current.id); },
    });
  }
  // After a save: the View screen is drawn from the save's own answer, which
  // carries it (#146), and the fields just saved are highlighted for a
  // moment. Only an answer without it means reading the record again.
  async function pilotAfterSave(changed, saved) {
    if (!pilotPop) return;
    pilotClose();
    if (saved && saved.view) current.view = saved.view;
    else {
      try {
        var fresh = await api("/mentors/" + encodeURIComponent(current.id));
        if (fresh && fresh.view) { current.view = fresh.view; current.completeness = fresh.completeness; }
      } catch (e) { /* the saved values stand; the View screen shows what it had */ }
    }
    var map = { firstName: "name", lastName: "name", addressStreet: "address", addressCity: "address",
      addressState: "address", addressPostalCode: "address", mentorPauseEndDate: "mentorPauseStartDate",
      totalSessionsLast30Days: "totalLifetimeSessions", termsAccepted: "ethicsAgreementAccepted",
      trainingCompletionDate: "trainingCompleted", duesPaymentDate: "duesStatus", duesRenewalDate: "duesStatus",
      backgroundCheckDate: "backgroundCheckCompleted", departureReason: "departureDate" };
    pilotDraw((changed || []).map(function (n) { return map[n] || n; }));
  }

  // --- Other Actions ▾ and Send a new temporary password (topic 149) --------
  // Beside Save changes (UI-9), while TEMP_PASSWORD_EMAIL is on; off, the menu
  // is left out (UI-8's switched-off exception). The item always opens a
  // pop-up (UI-10): what the press will do, or why it cannot (UI-8). The
  // server writes every sentence; the password never reaches the page.
  function setupOtherActions() {
    if (!tempPasswordEmail || !window.CBMDropMenu || $("maOtherActions")) return;
    var d = CBMDropMenu.shell("Other Actions", "maOtherMenu", function (menu) {
      menu.innerHTML = "";
      CBMDropMenu.item(d, "Send a new temporary password", function () { openNewPassword(); });
    }, { wrap: "cbm-drop ma__other", btn: "cbm-button cbm-button--secondary ma__otherbtn",
         menu: "cbm-drop__menu cbm-drop__menu--right" });
    d.wrap.id = "maOtherActions";
    var bar = $("backBtn").parentNode.querySelector(".ma__actions");
    if (bar) bar.appendChild(d.wrap);
  }

  async function openNewPassword() {
    if (!current) return;
    var id = current.id, check;
    try {
      check = await api("/mentors/" + encodeURIComponent(id) + "/new-password");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      newPasswordPopup({ title: "Send a new temporary password", paragraphs: [e.message], canSend: false });
      return;
    }
    newPasswordPopup(check, id);
  }

  // The pop-up (UI-10, UI-18): the server's words; Send new password (the
  // main action) and Cancel, rightmost. The answer goes in the foot; after a
  // success only Close is left, so a second password is never set by mistake.
  function newPasswordPopup(check, id) {
    var prev = $("newPwModal"); if (prev) prev.remove();
    var back = document.activeElement;
    var overlay = document.createElement("div"); overlay.id = "newPwModal"; overlay.className = "modal-overlay";
    var card = document.createElement("div"); card.className = "modal-card ma__newpw";
    card.setAttribute("role", "dialog"); card.setAttribute("aria-modal", "true");
    card.setAttribute("aria-labelledby", "newPwTitle");
    var h = document.createElement("h3"); h.id = "newPwTitle"; h.textContent = check.title || "Send a new temporary password";
    card.appendChild(h);
    (check.paragraphs || []).forEach(function (t) {
      var p = document.createElement("p"); p.textContent = t; card.appendChild(p);
    });
    var msg = document.createElement("p"); msg.className = "ma__newpw-msg"; msg.hidden = true;
    msg.setAttribute("role", "status"); msg.setAttribute("aria-live", "polite");
    card.appendChild(msg);
    var actions = document.createElement("div"); actions.className = "modal-actions";
    var send = null;
    var cancel = document.createElement("button"); cancel.type = "button";
    cancel.className = "cbm-button cbm-button--secondary";
    cancel.textContent = check.canSend ? "Cancel" : "Close";
    function close() {
      overlay.remove(); document.removeEventListener("keydown", onKey, true);
      if (back && back.focus && back.isConnected) back.focus();
    }
    function onKey(e) { if (e.key === "Escape") { e.preventDefault(); close(); } }
    cancel.addEventListener("click", close);
    if (check.canSend) {
      send = document.createElement("button"); send.type = "button"; send.className = "cbm-button";
      send.textContent = "Send new password";
      var sending = false;
      send.addEventListener("click", async function () {
        if (sending) return;   // one press at a time; the spinner shows it went (UI-1)
        sending = true;
        var res;
        try {
          res = await api("/mentors/" + encodeURIComponent(id) + "/new-password", { method: "POST" });
        } catch (e) {
          if (e.status === 401) { close(); showLogin(); return; }
          res = { ok: false, passwordSet: false, message: e.message };
        } finally { sending = false; }
        msg.textContent = res.message || "";
        msg.className = "ma__newpw-msg " + (res.ok ? "is-success" : "is-warn");
        msg.hidden = !msg.textContent;
        cancel.textContent = "Close";
        // Sent, or refused with nothing changed: only Close is left. A password
        // set but not emailed keeps Send new password, which sets another.
        if (res.ok || !res.passwordSet) send.remove();
        cancel.focus();
      });
      actions.appendChild(send);
    }
    actions.appendChild(cancel);
    card.appendChild(actions);
    overlay.appendChild(card); document.body.appendChild(overlay);
    document.addEventListener("keydown", onKey, true);
    (send || cancel).focus();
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
    document.addEventListener("keydown", onKey);
    card.appendChild(btn); overlay.appendChild(card); document.body.appendChild(overlay);
    btn.focus();
  }

  // --- "Update Mentor Status" — bulk login-user + mailbox verification ---
  $("verifyBtn").addEventListener("click", function () { runStatusVerify(); });

  async function runStatusVerify() {
    var btn = $("verifyBtn");
    if (stillBusy(btn, "listNotice", "Still checking. The results open when the check is finished.")) return;
    var free = CBMBusy.hold(btn);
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
      free();
      btn.textContent = orig;
    }
  }

  function verifyMark(ok, text) {
    var s = document.createElement("span");
    s.className = ok === true ? "verify-ok" : ok === false ? "verify-bad" : "verify-warn";
    s.textContent = (ok === true ? "✓ " : ok === false ? "✗ " : "? ") + text;
    return s;
  }

  // A plain reading with no tick or cross: nothing is wrong and nothing is owed.
  function verifyNote(text) {
    var s = document.createElement("span");
    s.className = "verify-na";
    s.textContent = text;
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
    // A training mentor has no email account by design (topic 146, TM3).
    if (mb.status === "training") return verifyNote("training mentor, no email account");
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
    if (g.status === "training") return verifyNote("training mentor");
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
      "does the mentor's mailbox exist, and is it in the members group. " +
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
    table.appendChild(tbody);
    wrap.appendChild(table);
    // The shared toolbar (UI-31): no filter here, so the count, the search
    // and Options. The search reads what each row shows.
    var vbar = document.createElement("div");
    card.appendChild(vbar);
    card.appendChild(wrap);
    var vgrid = CBMGrid.enhance(table, { key: "mentoradmin.verify",
      toolbar: { host: vbar, noun: "mentor|mentors", empty: "No mentor was checked.", onChange: function () { drawVerify(); } } });
    function drawVerify() {
      tbody.innerHTML = "";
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
      vgrid.refresh();
      vgrid.bar.drawn({ shown: vgrid.bar.prune(tbody), total: rows.length, tbody: tbody });
    }
    drawVerify();

    var btn = document.createElement("button");
    btn.type = "button"; btn.className = "cbm-button"; btn.textContent = "Close";
    function close() { overlay.remove(); document.removeEventListener("keydown", onKey); }
    function onKey(e) { if (e.key === "Escape") close(); }
    btn.addEventListener("click", close);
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
    if (m.appliedToMentor) {   // a member who filled in the volunteer form (#130, D2)
      var day = m.appliedToMentor.date;
      roItem(box, "Applied to mentor", (window.CBMFormat ? CBMFormat.date(day) : fmtDate(day)) +
        ", submission " + m.appliedToMentor.reference);
    }
    if (m.terms) {   // while the terms page at sign-in is on (#177)
      roItem(box, "Terms accepted on", m.terms.parts.map(function (p) {
        return p.date ? (window.CBMFormat ? CBMFormat.date(p.date) : fmtDate(p.date)) : p;
      }).join(""));
    }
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
  // === The linked Contact's lists (#136, task 8; CONTACT_DETAILS) ============
  // Where the server says a contact's details are kept as lists
  // (m.contactLists), the form leaves out its single Email, Phone and
  // address boxes, and the Contact's emails, phones, postal addresses and
  // companies are drawn in their place by the shared piece
  // /shared/contact-details.js: the same lists and the same actions as in
  // Client, Partner and Funder Management. Each action saves at once through
  // the mentor's own endpoints; none is one of the form's fields, so Save
  // changes never carries them. The piece and its stylesheet load the first
  // time they are needed, so a chapter with the feature off loads neither.
  var CONTACT_LIST_FIELDS = { emailAddress: 1, phoneNumber: 1, addressStreet: 1, addressCity: 1,
    addressState: 1, addressPostalCode: 1 };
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
  function contactListsBlock(m) {
    var block = document.createElement("div"); block.className = "ma__cdetails"; block.setAttribute("data-cdetails", "");
    var host = document.createElement("div");
    var help = document.createElement("p"); help.className = "ma__cdetails-help";
    help.textContent = "A change to these lists is saved when you confirm it. Save changes is for the boxes above.";
    block.appendChild(host); block.appendChild(help);
    var base = "/mentors/" + encodeURIComponent(m.id) + "/contactdetails";
    // An action's pop-up never opens over the Edit pop-up (UI-18: one pop-up
    // at a time). The Edit pop-up steps aside, keeping what was typed in it,
    // and comes back when the action is over.
    var reopen = false;
    loadContactDetailsPiece().then(function () {
      window.CBMContactDetails.mount(host, {
        contactName: m.name || "",
        request: function (method, path, body) {
          return api(base + (path || ""), { method: method, body: body ? JSON.stringify(body) : undefined });
        },
        companies: function (text) {
          return api(base + "/companies?q=" + encodeURIComponent(text)).then(function (r) { return (r && r.companies) || []; });
        },
        // Ending a company asks about that company's records (task 5's rule).
        companyRecords: function (row) { return api(base + "/" + encodeURIComponent(row.id) + "/records"); },
        signIn: showLogin,
        before: function () {
          reopen = !!(pilotPop && !pilotPop.hidden);
          if (reopen) pilotPop.hidden = true;
        },
        after: function (changed) {
          var back = reopen; reopen = false;
          var done = function () { if (back && pilotPop) pilotPop.hidden = false; };
          if (!changed || !current || current.id !== m.id) { done(); return; }
          listDirty = true;       // the roster's email and phone may have changed
          // The View screen behind the pop-up is read again; the form and
          // anything typed in it stay as they are.
          api("/mentors/" + encodeURIComponent(m.id)).then(function (fresh) {
            if (fresh && fresh.view && current && current.id === m.id) { current.view = fresh.view; pilotDraw(); }
          }, function () { /* the View screen catches up at the next open */ }).then(done);
        },
      });
    }, function () {
      var p = document.createElement("p"); p.className = "ro-muted";
      p.textContent = "This contact's emails, phones, postal addresses and companies could not load. Reload the page and try again.";
      host.appendChild(p);
    });
    return block;
  }

  function renderForm(m) {
    var form = $("editForm"); form.innerHTML = "";
    var tabs = $("editTabs"); tabs.innerHTML = "";
    var groups = {}, order = [];
    var lists = !!(m && m.contactLists);
    fieldSpec.forEach(function (f) {
      if (lists && CONTACT_LIST_FIELDS[f.name]) return;     // the lists take their place
      if (!groups[f.group]) { groups[f.group] = []; order.push(f.group); } groups[f.group].push(f);
    });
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
    // The linked Contact's lists, under the Contact tab's own boxes.
    var contactPanel = form.querySelector('[data-panel="Contact"]');
    if (lists && contactPanel) contactPanel.appendChild(contactListsBlock(m));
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
    // Resources (#158, RS21): what this member opened, read-only.
    if (resourcesEnabled) {
      var rbtn = document.createElement("button");
      rbtn.type = "button"; rbtn.className = "ma__tab"; rbtn.textContent = "Resources";
      rbtn.dataset.tab = "__resources"; rbtn.setAttribute("role", "tab");
      rbtn.addEventListener("click", function () { activateTab("__resources"); loadMentorResources(); });
      tabs.appendChild(rbtn);
      var rpanel = document.createElement("div");
      rpanel.className = "tab-panel"; rpanel.dataset.panel = "__resources";
      rpanel.id = "maResources";
      form.appendChild(rpanel);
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
        var abar = document.createElement("div");
        box.appendChild(abar);
        var table = document.createElement("table");
        table.className = "ma-amb__table";
        var head = document.createElement("tr");
        ["Date", "Activity", "Contact", "Organization", "Follow-up", "Referral", "Note"].forEach(function (h, i) {
          var th = document.createElement("th"); th.textContent = h; th.dataset.col = "c" + i; head.appendChild(th);
        });
        var thead = document.createElement("thead"); thead.appendChild(head); table.appendChild(thead);
        var tbody = document.createElement("tbody");
        table.appendChild(tbody);
        box.appendChild(table);
        // The shared toolbar (UI-31): no filter, so the count, the search and
        // Options. The search reads what each row shows.
        var agrid = CBMGrid.enhance(table, { key: "mentoradmin.ambassador",
          toolbar: { host: abar, noun: "activity|activities",
                     empty: "This mentor has not logged an ambassador activity yet.",
                     onChange: function () { drawAmbassador(); } } });
        function drawAmbassador() {
          tbody.innerHTML = "";
          d.rows.forEach(function (r) {
            var tr = document.createElement("tr");
            var fu = r.followUpRequested ? (r.followUpDone ? "Done" : "Requested") : "";
            [r.activityDate, r.activityType, r.contactName || r.name, r.organization, fu,
             r.activityType === "Referred someone" ? (r.referralOutcome || "Not yet") : "",
             // An event's and a story's own answers, in words, before the note.
             (r.answers || []).concat(r.note || []).join("\n")]
              .forEach(function (v) { var td = document.createElement("td"); td.textContent = v || "\u2014"; tr.appendChild(td); });
            tbody.appendChild(tr);
          });
          agrid.refresh();
          agrid.bar.drawn({ shown: agrid.bar.prune(tbody), total: d.rows.length, tbody: tbody });
        }
        drawAmbassador();
      })
      .catch(function (e) { box.textContent = "The ambassador activity could not be read: " + e.message; });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(box, p);
  }

  // The Resources tab: the list the shared /resources/links.js draws.
  function loadMentorResources() {
    var box = $("maResources");
    if (!current || !box) return;
    var id = current.id;
    CBMResourceLinks.opened(box, {
      key: "mentoradmin.resources",
      load: function () {
        return api("/mentors/" + encodeURIComponent(id) + "/resources").then(function (d) {
          return current && current.id === id ? d : null;
        });
      },
      empty: function (d) {
        return d.signIn ? "This member has not opened a resource yet."
          : "This member has no sign-in yet, so they cannot have opened a resource.";
      },
      onError: function (e) { if (e && e.status === 401) { showLogin(); return true; } },
    });
  }

  // The Feedback tab: every response about the mentor's engagements, with
  // the figures (staff, FS6), the surveys sent, and Send feedback survey,
  // the same pop-up as a mentor's own (frontend/shared/feedback.js, rulings
  // FS1 to FS5), from the shared mailbox and with no personal note.
  function loadMentorFeedback() {
    if (!current || !$("maFeedback") || !window.CBMFeedback) return;
    var id = current.id;
    var base = "/mentors/" + encodeURIComponent(id) + "/feedback";
    var engagements = [];
    function post(path, body) { return api(base + path, { method: "POST", body: JSON.stringify(body || {}) }); }
    var send = document.createElement("button");
    send.type = "button"; send.className = "cbm-button"; send.textContent = "Send feedback survey";
    feedbackPanel = CBMFeedback.mount($("maFeedback"), {
      key: "mentoradmin.feedback",
      about: "mentor",
      figures: true,
      toolbar: [send],
      openId: feedbackOpen,
      emailLink: emailLink,
      load: function () {
        return api(base).then(function (res) { engagements = res.engagements || []; return res; });
      },
      detail: function (rid) { return api("/feedback/" + encodeURIComponent(rid)); },
      markDone: function (rid, note) {
        return api("/feedback/" + encodeURIComponent(rid) + "/done",
                   { method: "POST", body: JSON.stringify({ note: note }) });
      },
      send: {
        engagements: function () { return engagements; },
        preview: function (q) {
          return api(base + "/send-preview?engagementId=" + encodeURIComponent(q.engagementId || "")
            + "&survey=" + encodeURIComponent(q.survey || "") + (q.link ? "&link=" + encodeURIComponent(q.link) : ""));
        },
        send: function (body) { return post("/send", body); },
        remind: function (linkId, body) { return post("/sends/" + encodeURIComponent(linkId) + "/remind", body); },
        cancel: function (row) {
          return post("/sends/" + encodeURIComponent(row.linkId) + "/cancel", { engagementId: row.engagementId });
        },
      },
      onError: function (e) { if (e && e.status === 401) { showLogin(); return true; } },
    });
    feedbackOpen = null;
    send.addEventListener("click", function () { feedbackPanel.openSend(); });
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

    // The shared toolbar (UI-31): no filter, so the count and the page's
    // own Upload button. Include archived is a choice about the list itself
    // (DOC-07: an archived file sits in the record folder's _Archived
    // subfolder; nothing is ever hard-deleted), so it is an item of the
    // toolbar's Options (GS7) and asks the server again.
    mdocArchived = false;
    var head = document.createElement("div"); head.id = "mdocBar";
    var pick = document.createElement("button");
    pick.type = "button"; pick.className = "cbm-button"; pick.id = "mdocPickBtn";
    pick.textContent = "⬆ Upload document…";
    panel.appendChild(head);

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
    table.innerHTML = "<thead><tr><th scope='col' data-kind='name'>File</th><th scope='col' data-kind='code'>Type</th>" +
      "<th scope='col' data-kind='name'>Uploaded by</th><th scope='col' data-kind='date'>Uploaded</th><th scope='col' data-kind='actions'></th></tr></thead>";
    var tbody = document.createElement("tbody"); tbody.id = "mdocBody"; table.appendChild(tbody);
    panel.appendChild(table);
    // UI-37: the list scrolls sideways in its own box, File and the buttons
    // pinned, so a narrow window never scrolls the page sideways.
    table._grid = CBMGrid.enhance(table, { key: "mentoradmin.documents", fit: true,
      toolbar: {
        host: head, noun: "document|documents", search: false, actions: pick,
        empty: "No documents yet. Choose Upload document to add the first one.",
        options: function () {
          return [{ label: "Include archived", ticked: mdocArchived,
                    run: function () { mdocArchived = !mdocArchived; loadMentorDocs(); } }];
        },
      } });
    // Fitted, the table sits in the grid's scrolling box, and the toolbar
    // shows and hides that box rather than the table: the box starts hidden.
    if (table.parentNode !== panel) { table.parentNode.hidden = true; table.hidden = false; }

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
    var b = $("mdocUploadBtn"); if (b) b.textContent = "Upload";
  }

  function fmtDocDate(iso) {
    if (!iso) return "—";
    var d = new Date(iso);
    if (isNaN(d)) return iso;
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) +
      " — " + d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  }

  var mdocArchived = false;   // Include archived, in the toolbar's Options
  function mdocListQuery() { return mdocArchived ? "?includeArchived=true" : ""; }

  async function loadMentorDocs() {
    if (!current) return;
    var body = $("mdocBody"); body.innerHTML = "";
    hide($("mdocError"));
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
    var grid = $("mdocTable")._grid;
    if (grid) { grid.refresh(); grid.bar.drawn({ shown: rows.length, total: rows.length, tbody: body }); }
  }

  // Archive/Restore with the product's two-step confirm (the Details-tab
  // Remove precedent): first click arms, second acts; disarms after 4s.
  function lifecycleMdoc(d, action, btn) {
    var idle = action === "archive" ? "Archive" : "Restore";
    if (stillBusy(btn, "detailNotice", action === "archive" ? "Still archiving the document." : "Still restoring the document.")) return;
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
    var free = CBMBusy.hold(btn);
    btn.dataset.armed = ""; btn.textContent = idle === "Archive" ? "Archiving…" : "Restoring…";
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
      // Not in mdocError: the reload below clears it before it can be read (#147).
      notice("detailNotice", e.message, "error");
      loadMentorDocs();  // re-render — the row's true state may have changed
    }).finally(free);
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
    if (stillBusy(btn, "detailNotice", "Still uploading the document.")) return;
    var free = CBMBusy.hold(btn);
    btn.textContent = "Uploading…";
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
      btn.textContent = "Upload";
      $("mdocError").textContent = e.message; show($("mdocError"));
    } finally { free(); }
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
    var hint = document.createElement("p"); hint.className = "ma__teams-hint"; hint.id = "teamHint";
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

  // With MEMBER_REGISTRATION on (#130, MR6) the teams of a person with no
  // sign-in can be chosen now: the server keeps the choice, and approval
  // gives them. Off, a person with no sign-in cannot be given teams.
  function teamsBeforeApproval() {
    return !!(teamState && teamState.provisioned === false && teamState.chosenBeforeApproval);
  }
  function teamsLocked() {
    return !!(teamState && teamState.provisioned === false && !teamState.chosenBeforeApproval);
  }

  function renderTeamControl() {
    var body = $("teamBody"); if (!body) return;
    if (teamsBeforeApproval() && $("teamHint")) {
      $("teamHint").textContent = "These teams are given when this person is approved.";
    }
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
    if (teamsLocked()) {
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
    if (!teamState || teamState.available === false || teamsLocked()) return false;
    return checkedTeamIds().slice().sort().join(",") !== teamBaseline;
  }

  async function saveTeams() {
    if (!current || !teamState) return;
    if (teamsLocked()) { notice("teamNotice", NO_LOGIN_TEAM_MSG, "warn"); return; }
    var ids = checkedTeamIds();
    var btn = $("saveTeamsBtn");
    if (stillBusy(btn, "teamNotice", "Still saving the teams.")) return;
    var orig = btn.textContent, free = CBMBusy.hold(btn);
    btn.textContent = "Saving…"; hide($("teamNotice"));
    try {
      var res = await api("/mentors/" + encodeURIComponent(current.id) + "/teams",
        { method: "PUT", body: JSON.stringify({ teamIds: ids }) });
      teamState.assignedTeamIds = res.assignedTeamIds || ids;
      teamBaseline = (teamState.assignedTeamIds).slice().sort().join(",");
      if (teamsBeforeApproval()) {
        teamState.hasChoice = !!res.hasChoice;
        renderTeamControl();   // a mentor with none chosen shows the default team again
        if ($("maEditMsg")) $("maEditMsg").hidden = true;
        if (teamState.hasChoice) notice("teamNotice", "Teams saved. They are given when this person is approved.", "success");
        else if (teamState.member) notice("teamNotice", "No teams are chosen. This member can't be approved until you choose their teams.", "warn");
        else notice("teamNotice", "No teams are chosen, so this mentor is given the " + teamState.defaultTeam + " when they are approved.", "success");
        return;
      }
      notice("teamNotice", "Teams updated.", "success");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("teamNotice", e.message, "error");
    } finally { free(); btn.textContent = orig; }
  }

  // What a member wrote on their form is about them, not about mentoring (#130, MR9).
  function fieldLabel(f) {
    return memberRegistration && f.name === "mentoringWhyInterested" && personWord(current) === "member"
      ? "About this applicant" : f.label;
  }

  function buildField(f, value) {
    var wrap = document.createElement("div"); wrap.className = "cbm-field field-" + f.type;
    var label = document.createElement("label"); label.textContent = fieldLabel(f); label.setAttribute("for", "f_" + f.name);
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

  // The form's own fields: the boxes buildField made, each carrying its type.
  // The View screen's cells carry data-field too (viewscreen.js) and are
  // drawn inside #editForm, so a bare [data-field] would count them as
  // fields: a save stamped them with a baseline they never match, and the
  // next Back listed every one, by raw name, as unsaved (#146).
  function formFields() { return $("editForm").querySelectorAll("[data-field][data-type]"); }

  function currentFormValues() {
    var v = {};
    Array.prototype.forEach.call(formFields(), function (el) {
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
      // A member's form never asks for the ethics agreement (#130, D3).
      if (memberRegistration && f[0] === "ethicsAgreementAccepted" && v.mentorType === "Member") return;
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

  // Generic confirm modal. `opts`: {title, intro, items[], outro, cancelLabel,
  // confirmLabel, onConfirm, onCancel}. Cancel is the safe/default action (focused).
  // Asked from the open Edit pop-up, the question is in that pop-up's foot, in
  // place of its buttons: one pop-up at a time (UI-18, #147).
  function modalConfirm(opts) {
    if (pilotPop && !pilotPop.hidden) { footConfirm(opts); return; }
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
    document.addEventListener("keydown", onKey);
    actions.appendChild(ok); actions.appendChild(cancel); card.appendChild(actions);
    overlay.appendChild(card); document.body.appendChild(overlay);
    cancel.focus();
  }

  var footBack = null;   // the open question's way back; Escape takes it
  function footConfirm(opts) {
    var foot = $("maEditMsg").parentNode;
    if (footBack) footBack();
    $("maEditMsg").hidden = true;
    var box = document.createElement("div"); box.className = "ma__editask";
    box.setAttribute("role", "alertdialog"); box.setAttribute("aria-labelledby", "maEditAskTitle");
    var words = document.createElement("div"); words.className = "ma__editaskwords"; box.appendChild(words);
    function line(text, id) {
      if (!text) return;
      var p = document.createElement("p"); p.textContent = text; if (id) p.id = id; words.appendChild(p);
    }
    line(opts.title, "maEditAskTitle");
    line(opts.intro);
    if (opts.items && opts.items.length) {
      var ul = document.createElement("ul");
      opts.items.forEach(function (t) { var li = document.createElement("li"); li.textContent = t; ul.appendChild(li); });
      words.appendChild(ul);
    }
    line(opts.outro);
    var ok = document.createElement("button"); ok.type = "button"; ok.className = "cbm-button"; ok.textContent = opts.confirmLabel;
    var back = document.createElement("button"); back.type = "button";
    back.className = "cbm-button cbm-button--secondary"; back.textContent = opts.cancelLabel;
    function done() { box.remove(); foot.classList.remove("is-asking"); footBack = null; }
    footBack = function () { done(); $("saveBtn").focus(); if (opts.onCancel) opts.onCancel(); };
    ok.addEventListener("click", function () { done(); opts.onConfirm(); });
    back.addEventListener("click", function () { footBack(); });
    var acts = document.createElement("div"); acts.className = "modal-actions";
    acts.appendChild(ok); acts.appendChild(back); box.appendChild(acts);
    foot.classList.add("is-asking"); foot.appendChild(box);
    back.focus();
  }

  // An approval that was not made (#130, MR6). From the Edit pop-up it is said
  // in that pop-up's foot, as every failed save is (UI-18: one pop-up at a
  // time); from the tabbed form, in a message pop-up of its own. Every button
  // stays live (UI-8).
  function refuseApproval(text) {
    if (pilotPop && !pilotPop.hidden) {
      $("maEditMsg").textContent = text; $("maEditMsg").hidden = false;
      $("maEditMsg").parentNode.classList.add("is-refused");
      return;
    }
    var prev = $("refusedModal"); if (prev) prev.remove();
    var overlay = document.createElement("div"); overlay.id = "refusedModal"; overlay.className = "modal-overlay";
    var card = document.createElement("div"); card.className = "modal-card";
    card.setAttribute("role", "alertdialog"); card.setAttribute("aria-modal", "true");
    card.setAttribute("aria-labelledby", "refusedTitle"); card.setAttribute("aria-describedby", "refusedText");
    var h = document.createElement("h3"); h.id = "refusedTitle"; h.textContent = "Not approved"; card.appendChild(h);
    var p = document.createElement("p"); p.id = "refusedText"; p.textContent = text; card.appendChild(p);
    var actions = document.createElement("div"); actions.className = "modal-actions";
    var ok = document.createElement("button"); ok.type = "button";
    ok.className = "cbm-button cbm-button--secondary"; ok.textContent = "Close";
    function close() {
      overlay.remove(); document.removeEventListener("keydown", onKey, true);
      $("saveBtn").focus();   // the button that opened it (UI-34)
    }
    function onKey(e) {
      if (e.key === "Escape") { e.preventDefault(); close(); }
      else if (e.key === "Tab") { e.preventDefault(); ok.focus(); }   // Close is its one control
    }
    ok.addEventListener("click", close);
    actions.appendChild(ok); card.appendChild(actions);
    overlay.appendChild(card); document.body.appendChild(overlay);
    document.addEventListener("keydown", onKey, true);
    ok.focus();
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
    Array.prototype.forEach.call(formFields(), function (el) {
      if (JSON.stringify(readField(el)) !== el.dataset.original) {
        // A field is named as the form shows it (the Edit pop-up renames a
        // few), never by its name in the CRM.
        var lab = el.id ? $("editForm").querySelector('label[for="' + el.id + '"]') : null;
        var spec = fieldSpec.filter(function (f) { return f.name === el.dataset.field; })[0];
        labels.push((lab && lab.textContent.trim()) || (spec && spec.label) || "A field without a label");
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

  // An Approved/Active mentor with no login User needs one provisioned. The
  // login is assignedUserId on a single-assignee CRM and the first of
  // assignedUsersIds on one with Multiple Assigned Users, where assignedUserId
  // reads null (as the server's assigned_user_id reads it; #133, 12-19-26).
  function needsLogin(m) {
    var hasLogin = m.assignedUserId || (m.assignedUsersIds || []).length;
    return (m.mentorStatus === "Approved" || m.mentorStatus === "Active") && !hasLogin;
  }

  function needsProvisioning(m) {
    return needsEmailAccount(m) || needsLogin(m);
  }

  // What a message calls the person: a profile typed Member is a member,
  // never a mentor (core/member_kinds.py); everyone else reads as before.
  function personWord(m) { return m && m.mentorType === "Member" ? "member" : "mentor"; }

  // What a set-up window is setting up, after "Setting up ": "the mentor's
  // email account" or "the mentor's login"; for a training mentor (topic 146,
  // answer 146.3), who gets no email account, "a training mentor" or "a
  // training mentor's login". The server says who is one (trainingMentor).
  function setupWords(who, what, training) {
    what = what || "login";
    if (training) return "a training " + who + (what === "login" ? "'s login" : "");
    return "the " + who + "'s " + what;
  }

  function rebaseline() {
    // Re-baseline the change snapshots to the just-saved state, so a later edit
    // that reverts a field to its render-time value is still sent.
    Array.prototype.forEach.call(formFields(), function (el) {
      el.dataset.original = JSON.stringify(readField(el));
    });
  }

  async function doSave(changes) {
    var free = CBMBusy.hold($("saveBtn"));
    try {
      // provision:false — the field save never provisions inline; if a login is
      // needed we drive it through the streaming status window below.
      current = await api("/mentors/" + encodeURIComponent(current.id), { method: "PUT", body: JSON.stringify({ changes: changes, provision: false }) });
      listDirty = true;
      rebaseline();
      $("detailName").textContent = current.name || "(unnamed mentor)";
      renderReadonly(current);
      if (pilotPop) pilotAfterSave(Object.keys(changes), current);
      // Non-fatal server-side notes (e.g. a drifted enum value dropped rather
      // than failing the save) — the save succeeded, but the user should know.
      var warn = (current.warnings && current.warnings.length) ? " " + current.warnings.join(" ") : "";
      // The teams shown before approval depend on the type just saved (#130).
      if (teamsBeforeApproval() && "mentorType" in changes && !teamsDirty()) {
        teamsLoadedFor = null;
        if ((pilotPop && !pilotPop.hidden) || !pilotPop) ensureTeamsLoaded();
      }
      if (needsProvisioning(current)) {
        var what = needsEmailAccount(current) ? "email account" : "login";
        notice("detailNotice", "Saved. Setting up " + setupWords(personWord(current), what, current.trainingMentor) + "…" + warn, warn ? "warn" : "success");
        startProvision(current.id, what);
      } else if (warn) {
        notice("detailNotice", "Saved, with a note:" + warn, "warn");
      } else {
        notice("detailNotice", "Saved.", "success");
      }
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      if (e.code === "member-teams") { refuseApproval(e.message); return; }
      notice("detailNotice", e.message, "error");
      // In the Edit pop-up the message goes where the member is looking.
      if (pilotPop && !pilotPop.hidden) { $("maEditMsg").textContent = e.message; $("maEditMsg").hidden = false; }
    } finally { free(); }
  }

  // --- live provisioning status window (Server-Sent Events) ---
  // "warning": a step that did not complete but does not stop the run, drawn
  // amber, such as a temporary password that could not be emailed (topic 149).
  var PROV_ICON = { running: "⏳", done: "✓", error: "✗", warning: "!" };

  function startProvision(id, what) {
    var m = current && current.id === id ? current : null;
    var modal = buildProvisionModal(what, personWord(m), !!(m && m.trainingMentor));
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

  function buildProvisionModal(what, who, training) {
    who = who || "mentor";
    var prev = document.getElementById("provModal"); if (prev) prev.remove();
    var overlay = document.createElement("div"); overlay.id = "provModal"; overlay.className = "modal-overlay";
    var card = document.createElement("div"); card.className = "modal-card";
    var h = document.createElement("h3");
    h.textContent = "Setting up " + setupWords(who, what, training);
    card.appendChild(h);
    var ul = document.createElement("ul"); ul.className = "prov-steps"; card.appendChild(ul);
    var extra = document.createElement("div"); card.appendChild(extra);
    var actions = document.createElement("div"); actions.className = "modal-actions";
    var closeBtn = document.createElement("button"); closeBtn.type = "button"; closeBtn.className = "cbm-button";
    // Never disabled (Doug's rule, #118 (e)): while the run works, a press
    // says so in the window's foot and keeps the window open, because the
    // run's result, a temporary password included, is shown only here.
    closeBtn.textContent = "Close";
    var busyMsg = document.createElement("p"); busyMsg.className = "prov-busy"; busyMsg.hidden = true;
    busyMsg.setAttribute("role", "status");
    var finished = false;
    function close() {
      overlay.remove(); document.removeEventListener("keydown", onKey);
      // Refresh the detail so the badge + assigned-user reflect the new login.
      if (current) openMentor(current.id);
    }
    function stillWorking() {
      busyMsg.textContent = "Still setting up " + setupWords(who, what, training) +
        "… Wait until every step above has finished, then press Close. " +
        "Closing now would lose the result, including any temporary password.";
      busyMsg.hidden = false;
    }
    function closeOrSay() { if (finished) close(); else stillWorking(); }
    function onKey(e) { if (e.key === "Escape") closeOrSay(); }
    closeBtn.addEventListener("click", closeOrSay);
    document.addEventListener("keydown", onKey);
    card.appendChild(busyMsg);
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
      finished = true; busyMsg.hidden = true; closeBtn.focus();
    }
    function showCreds(result) {
      // With TEMP_PASSWORD_EMAIL on (topic 149) the server never sends the
      // password, so nothing is shown here: the "password" step line says
      // where it was emailed, or why it was not.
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
    if (stillBusy($("setupSaveBtn"), "setupNotice", "Still saving.")) return;
    hide($("setupNotice")); var free = CBMBusy.hold($("setupSaveBtn"));
    try {
      await api("/setup/google", { method: "PUT", body: JSON.stringify(setupPayload()) });
      notice("setupNotice", "Saved.", "success");
      openSetup();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("setupNotice", e.message, "error");
    } finally { free(); }
  }

  async function testSetup() {
    if (stillBusy($("setupTestBtn"), "setupNotice", "Still testing the connection.")) return;
    hide($("setupNotice")); var free = CBMBusy.hold($("setupTestBtn"));
    notice("setupNotice", "Testing the connection…", "success");
    try {
      var r = await api("/setup/google/test", { method: "POST", body: JSON.stringify(setupPayload()) });
      notice("setupNotice", r.message, r.ok ? "success" : "error");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("setupNotice", e.message, "error");
    } finally { free(); }
  }

  $("saveBtn").addEventListener("click", function () {
    if (!current) return;
    if (CBMBusy.held($("saveBtn"), function () {
      // In the Edit pop-up it is said in the pop-up's foot (UI-18).
      if (pilotPop && !pilotPop.hidden) { $("maEditMsg").textContent = "Still saving…"; $("maEditMsg").hidden = false; }
      else notice("detailNotice", "Still saving your changes.", "warn");
    })) return;
    var changes = {};
    Array.prototype.forEach.call(formFields(), function (el) {
      var cur = readField(el);
      // Only send fields the user actually changed (see buildField snapshot).
      if (JSON.stringify(cur) !== el.dataset.original) changes[el.dataset.field] = cur;
    });
    if (memberRegistration) {
      if ($("maEditMsg")) $("maEditMsg").hidden = true;
      // Ticked teams are saved by Save teams. Approving with unsaved ticks
      // would give the teams as last saved, not the ones on the screen (#130).
      var status = currentFormValues().mentorStatus;
      if (teamsBeforeApproval() && teamsDirty() && (status === "Approved" || status === "Active")) {
        refuseApproval("This " + personWord(current) + " was not approved. The teams you ticked are not saved yet. " +
          "Press Save teams under Permission teams, then approve again.");
        return;
      }
    }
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
      ensureFaultsGrid();
      var r = await busyOver($("faultsView"), api("/integrity/faults"));
      if (faultsGrid && faultsGrid.bar) await faultsGrid.bar.ready;   // the remembered filter is in place
      renderFaults(r.faults || []);
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("faultsNotice", "Could not load the login faults: " + e.message, "error");
    }
  }
  // The shared toolbar (UI-31). One filter, Acknowledged (Yes or No): the
  // list holds that state on every fault, so it is tested in the browser.
  // The list opens on the faults no one has acknowledged (Doug's ruling
  // 129 (c), 12-17-26; a grid may open narrowed, GS5): Clear returns there,
  // and the panel's Show everything shows the acknowledged ones too.
  var faultRows = [];
  function ensureFaultsGrid() {
    if (faultsGrid || !window.CBMGrid) return;
    faultsGrid = CBMGrid.enhance($("faultsTable"), { key: "mentoradmin.faults",
      toolbar: {
        host: $("faultsBar"), noun: "fault|faults", actions: $("faultsActions"), empty: "No open login faults.",
        filters: [{ key: "acknowledged", label: "Acknowledged", kind: "one", why: "yes-no",
                    options: [{ value: "yes", label: "Yes" }, { value: "no", label: "No" }], start: "no",
                    test: function (f, value) { return !!f.acknowledged === (value === "yes"); } }],
        text: function (f) {
          return [f.conditionLabel, f.summary, (f.mentors || []).map(function (m) { return m.name; }).join(" "), f.login || "",
                  fmtDay(f.firstSeen), f.acknowledged ? (f.acknowledged.by || "") + " " + (f.acknowledged.note || "") : ""].join(" ");
        },
        onChange: function () { renderFaults(faultRows); },
      } });
  }
  function renderFaults(faults) {
    faultRows = faults;
    ensureFaultsGrid();
    var bar = faultsGrid && faultsGrid.bar;
    var body = $("faultsBody"); body.innerHTML = "";
    faultBadge(faults.filter(function (f) { return !f.acknowledged; }).length);
    $("faultsTable").hidden = false;
    var shown = faults.filter(function (f) { return !bar || bar.test(f); });
    shown.forEach(function (f) {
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
    if (faultsGrid) faultsGrid.refresh();
    if (bar) bar.drawn({ shown: shown.length, total: faults.length, tbody: body });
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
      restoreRoster();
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
