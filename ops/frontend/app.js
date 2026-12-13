/* Submission Admin console — vanilla JS. Sign-in happens once at the portal
   (/), which sends the user back here after login.

   Rebuilt 2026-07-19 (Doug's spec): full-height grid on the shared grid
   (frontend/shared/grid.js — resizable columns, alternating rows, sorting on
   several columns), center search; a sessions-style
   tabbed detail view (Overview with facts rail + editable staff notes +
   the email conversation with the submitter; Details with the raw
   payload/progress/error; Communications with the full thread + compose
   via the shared quick-mail widget). */
(function () {
  "use strict";
  // A delete asks first, in the shared pop-up (UI-10; Doug, 12-12-26: every
  // delete of data confirms). Without the shared pop-up, it acts as before.
  function askFirst(text, label) {
    if (!window.CBMDialog || !window.CBMDialog.confirm) return Promise.resolve(true);
    return window.CBMDialog.confirm({ title: "Please confirm", text: text, confirm: label, danger: true });
  }


  var API = "/ops/api";
  var STATUSES = ["pending", "processing", "retry", "completed", "needs_attention", "held_honeypot", "held_review", "held_duplicate", "held_company", "held_mentor", "discarded"];
  // ONE vocabulary (the intake-receipt redesign, 2026-07-27): every screen
  // speaks Received / Completed / Held-Spam / Held-Email / Error / Discarded —
  // the same words the CRM receipt's Intake Status uses. The machine words
  // above are internal and never rendered.
  var STATUS_LABELS = {
    pending: "Received", processing: "Received", retry: "Received",
    completed: "Completed", needs_attention: "Error",
    held_honeypot: "Held-Spam", held_review: "Held-Email",
    held_duplicate: "Held-Duplicate", held_company: "Held-Company", discarded: "Discarded",
    // A volunteer who already has a mentor profile: a duplicate person, in
    // the receipt's word; "Why it is held" names the profile.
    held_mentor: "Held-Duplicate",
  };
  function statusLabel(s) { return STATUS_LABELS[s] || (s || "").replace(/_/g, " "); }
  // INTAKE STATUS — "what happened to this arrival?" — is its own grid column
  // and filter, straight from the receipt vocabulary. Each label carries a cell
  // color class (.state-<cell>) and a count-chip class (existing .status-*).
  var INTAKE = {
    "Received":   { cell: "received",  chip: "status-pending" },
    "Completed":  { cell: "completed", chip: "status-completed" },
    "Held-Spam":  { cell: "heldspam",  chip: "status-held_honeypot" },
    "Held-Email": { cell: "heldemail", chip: "status-held_review" },
    "Held-Duplicate": { cell: "heldduplicate", chip: "status-held_duplicate" },
    // The company named exists at a different web address — staff decide
    // same / different company (company-website-hold-plan.md).
    "Held-Company": { cell: "heldcompany", chip: "status-held_company" },
    "Error":      { cell: "error",     chip: "status-needs_attention" },
    "Discarded":  { cell: "discarded", chip: "status-discarded" },
  };
  var INTAKE_LABELS = ["Received", "Completed", "Held-Spam", "Held-Email", "Held-Duplicate", "Held-Company", "Error", "Discarded"];
  var INTAKE_RANK = { "Error": 0, "Held-Duplicate": 1, "Held-Company": 2, "Held-Email": 3, "Held-Spam": 4, "Received": 5, "Completed": 6, "Discarded": 7 };
  // RESPONSE STATUS — "where does the reply conversation stand?" — its own
  // column and filter. The reply lifecycle (owed / waiting / responded) only
  // applies once the item is a LIVE REQUEST — a delivered form or an APPROVED
  // email. Before that a held email is "Awaiting review", and spam / errored /
  // discarded arrivals have no conversation at all ("—"). This is why a
  // Held-Email can never read "Waiting on them".
  var LIVE_REQUEST = { pending: 1, processing: 1, retry: 1, completed: 1 };
  var RESPONSE_LABELS = ["Awaiting review", "New", "In progress", "Reply owed", "Waiting on them", "Responded", "Delivery failed", "Closed"];
  var RESPONSE_RANK = { "Reply owed": 0, "Delivery failed": 1, "Awaiting review": 2, "In progress": 3, "New": 4, "Waiting on them": 5, "Responded": 6, "Closed": 7, "—": 8 };
  // info-email = an inbound email to the shared info@ mailbox, captured by the
  // worker's poller (held_review until staff Approve or Discard it).
  // event-registration = a webinar sign-up; prospect-response = a postcard
  // landing-page response (prospect marketing § 4). Both are delivery-only
  // kinds that land here like any other row.
  var FORMS = ["client-intake", "volunteer", "info-request", "partner", "sponsor", "info-email",
               "event-registration", "prospect-response"];
  // Re-drive includes discarded so a mistaken discard can be undone (re-queued).
  var REDRIVABLE = { held_honeypot: 1, held_review: 1, held_duplicate: 1, needs_attention: 1, retry: 1, discarded: 1 };
  // A company hold is resolved through its own two-way control, never a bare
  // re-drive (which would hit the same conflict again).
  var COMPANY_HELD = { held_company: 1 };
  // A volunteer who already has a mentor profile: "Make a second profile
  // anyway" or Discard — never a bare re-drive, which would hold again.
  var MENTOR_HELD = { held_mentor: 1 };
  // Discard resolves a stuck row that can't be re-driven (e.g. a bad payload).
  var DISCARDABLE = { held_honeypot: 1, held_review: 1, held_duplicate: 1, held_company: 1, held_mentor: 1, needs_attention: 1, retry: 1 };

  // Filters run client-side over the loaded rows, so the count chips can double
  // as one-click filters.
  //   intake   — an INTAKE_LABELS value ("Received", "Error", …)
  //   response — a RESPONSE_LABELS value, or "open" (everything not Closed)
  // The page opens on the WORK QUEUE, not the archive: response defaults to
  // "open" so a closed submission is out of the way until someone asks for it.
  // "Clear filters" still clears to "" (show everything) — that is what clear
  // means, and it is the one control that reaches the closed rows in the grid.
  var state = { intake: "", response: "open", form: "", search: "" };
  var rows = [];                 // the loaded submissions
  var countsCache = {};          // last /submissions counts, so chips redraw on filter
  var subGrid = null;            // the shared grid on the queue (CBMGrid)
  var corrGrid = null;           // the shared grid on Other correspondence
  var config = null;             // /session payload (recordPages, commsEnabled)
  var current = null;            // the open submission row (full detail)
  var messages = null;           // cached conversation for the open submission
  var messagesReason = null;     // why the conversation is unavailable (if it is)
  var closeReasons = [];         // /session closeReasons — the disposition list
  var presenceTimer = null;      // periodic presence poll on the open detail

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
    try { data = await resp.json(); } catch (e) { /* none */ }
    if (!resp.ok) {
      var msg = (data && data.detail) || ("Request failed (" + resp.status + ")");
      var err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  function showLogin() { location.href = "/?next=" + encodeURIComponent("/ops/"); }
  function showMessage(text) { hide($("dashView")); hide($("detailView")); $("msgText").textContent = text; show($("msgView")); }
  function bootFail(e) {
    if (e && e.status === 401) { showLogin(); return; }
    if (e && e.status === 403) { showMessage(e.message); return; }
    showMessage("The server isn't responding right now. Please try again in a moment.");
  }
  function notice(elId, text, kind) {
    var n = $(elId); n.textContent = text;
    n.className = "ops__notice " + (kind === "error" ? "is-error" : "is-success");
    show(n);
  }
  function clearNotice(elId) { hide($(elId)); }

  // Minimal HTML sanitizer for rendering cleaned email bodies (the server's
  // clean_email output; scripts/styles/handlers stripped again client-side).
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

  function parseTs(s) {
    if (!s) return null;
    var d = new Date(s.indexOf("T") < 0 ? s.replace(" ", "T") + "Z" : s);
    return isNaN(d) ? null : d;
  }
  function fmtDate(s) {
    var d = parseTs(s);
    return d ? d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : (s || "—");
  }
  // Compact relative time ("less than a minute ago", "12 min ago", "3 hr ago", "2 days ago").
  function relTime(s) {
    var d = parseTs(s); if (!d) return "";
    var sec = Math.round((Date.now() - d.getTime()) / 1000);
    if (sec < 45) return "less than a minute ago";
    if (sec < 3600) return Math.round(sec / 60) + " min ago";
    if (sec < 86400) return Math.round(sec / 3600) + " hr ago";
    var days = Math.round(sec / 86400);
    return days + (days === 1 ? " day ago" : " days ago");
  }

  function badgeEl(status) {
    var b = document.createElement("span");
    b.className = "status-badge status-" + status;
    b.textContent = statusLabel(status);
    return b;
  }

  // Two-step confirm on a button (product convention: no browser dialogs).
  function twoStep(btn, armedText, fn) {
    var armed = false;
    btn.addEventListener("click", function (ev) {
      ev.stopPropagation();
      if (!armed) { armed = true; btn.dataset.orig = btn.textContent; btn.textContent = armedText; return; }
      armed = false; btn.textContent = btn.dataset.orig;
      fn();
    });
    btn.addEventListener("blur", function () {
      if (armed) { armed = false; btn.textContent = btn.dataset.orig; }
    });
  }

  $("logoutBtn").addEventListener("click", async function () {
    try { await api("/logout", { method: "POST" }); } catch (e) {}
    location.href = "/";
  });
  $("refreshBtn").addEventListener("click", loadData);
  $("syncReceiptsBtn").addEventListener("click", async function () {
    clearNotice("notice");
    try {
      var s = await api("/receipts/sync", { method: "POST" });
      notice("notice",
        "Receipts synced to the CRM: " + s.checked + " checked, " + s.created +
        " created, " + s.updated + " updated" +
        (s.failed ? ", " + s.failed + " FAILED (see the error log)" : "") + ".",
        s.failed ? "error" : "success");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("notice", e.message, "error");
    }
  });
  // All three filters run client-side over the loaded rows (null-guarded so a
  // browser holding a stale cached index.html can't die on boot).
  bindFilter("intakeFilter", "intake");
  bindFilter("responseFilter", "response");
  bindFilter("formFilter", "form");
  function bindFilter(id, key) {
    var el = $(id);
    if (el) el.addEventListener("change", function () { state[key] = this.value; renderTable(); });
  }
  $("searchBox").addEventListener("input", function () { state.search = this.value.trim().toLowerCase(); renderTable(); });
  $("backBtn").addEventListener("click", function () { stopPresencePoll(); hide($("detailView")); show($("dashView")); loadData(); });
  $("corrBtn").addEventListener("click", showCorrespondence);
  $("corrBackBtn").addEventListener("click", function () { hide($("corrView")); show($("dashView")); loadData(); });
  $("corrRefreshBtn").addEventListener("click", loadCorrespondence);
  $("corrModalClose").addEventListener("click", closeCorrModal);
  $("corrModalBackdrop").addEventListener("click", closeCorrModal);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !$("corrModal").hidden) closeCorrModal();
  });

  function fillSelect(sel, values, placeholder) {
    sel.innerHTML = "";
    sel.appendChild(new Option(placeholder, ""));
    values.forEach(function (v) { sel.appendChild(new Option(v.replace(/_/g, " "), v)); });
  }

  // --- list -----------------------------------------------------------------
  // The spinner over a grid while its rows load (busy.js; a page without it
  // just waits).
  function busyOver(el, promise) {
    return window.CBMBusy && CBMBusy.loading && el ? CBMBusy.loading(el, promise) : promise;
  }

  async function loadData() {
    clearNotice("notice");
    show($("loadingState")); hide($("subTable")); hide($("emptyState"));
    try {
      // Load everything; intake / response / form / search all filter client-side
      // (so the count chips can apply the same filters with one click).
      var data = await busyOver($("gridWrap"), api("/submissions"));
      rows = data.submissions || [];
      countsCache = data.counts || {};
      renderTable();   // renders the grid AND the count chips (renderCounts)
      loadReplyStates();
      api("/metrics").then(renderMetrics).catch(function () {
        $("metrics").textContent = "metrics unavailable";
        $("metrics").className = "ops__metrics is-muted";
      });
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("notice", e.message, "error");
    } finally { hide($("loadingState")); }
  }

  function renderMetrics(m) {
    // The OPEN failures are the actionable ones (a closed row has had its
    // decision made) — and they are what alerts count, so the two agree.
    var open = m.needsAttentionOpen != null ? m.needsAttentionOpen : (m.needsAttention || 0);
    var bits = ["backlog: " + (m.backlog || 0), "needs attention: " + open];
    if (m.oldestPendingAgeSeconds != null) bits.push("oldest pending: " + Math.round(m.oldestPendingAgeSeconds / 60) + " min");
    if (m.avgLatencySeconds != null) bits.push("avg delivery: " + Math.round(m.avgLatencySeconds) + "s");
    $("metrics").textContent = bits.join("  ·  ");
    $("metrics").className = "ops__metrics" + (open ? " is-alert" : "");
  }

  // A count chip that doubles as a filter: clicking it applies the same filter
  // that produced the count (click again to clear). Keyboard-operable.
  function countChip(text, cls, onClick, active) {
    var chip = document.createElement("span");
    chip.className = "count-chip" + (cls ? " " + cls : "") + (onClick ? " is-clickable" : "") + (active ? " is-active" : "");
    chip.textContent = text;
    if (onClick) {
      chip.setAttribute("role", "button"); chip.tabIndex = 0;
      chip.addEventListener("click", onClick);
      chip.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onClick(); }
      });
    }
    return chip;
  }

  function renderCounts(counts) {
    counts = counts || countsCache;
    var box = $("counts"); box.innerHTML = "";
    var total = 0;
    // Intake-status chips (the receipt vocabulary; pending/processing/retry all
    // read "Received", so they merge). Clicking one filters to that status.
    var byLabel = {};
    STATUSES.forEach(function (s) {
      var n = counts[s] || 0; total += n;
      if (!n) return;
      byLabel[statusLabel(s)] = (byLabel[statusLabel(s)] || 0) + n;
    });
    INTAKE_LABELS.forEach(function (lbl) {
      if (!byLabel[lbl]) return;
      box.appendChild(countChip(lbl + ": " + byLabel[lbl], (INTAKE[lbl] || {}).chip,
        function () { applyFilter("intake", lbl); }, state.intake === lbl));
    });
    box.appendChild(countChip("total: " + total, "", clearFilters));
    // Open vs resolved (the work-queue split), from the loaded rows. These
    // filter on response status: open = not Closed, resolved = Closed.
    var resolved = rows.filter(function (r) { return r.closed_at; }).length;
    box.appendChild(countChip("open: " + (rows.length - resolved), "chip-open",
      function () { applyFilter("response", "open"); }, state.response === "open"));
    if (resolved) {
      box.appendChild(countChip("resolved: " + resolved, "chip-resolved",
        function () { applyFilter("response", "Closed"); }, state.response === "Closed"));
    }
  }

  // Apply a chip's filter (toggle off if it's already the active one), keeping
  // the matching <select> in sync so the two controls never disagree.
  function applyFilter(key, value) {
    state[key] = (state[key] === value) ? "" : value;
    syncFilterSelects();
    uiSave();
    renderTable();
  }
  function clearFilters() {
    state.intake = ""; state.response = ""; state.form = "";
    syncFilterSelects();
    uiSave();
    renderTable();
  }

  // --- UI-31 (UI_GRIDS): filters first, then search; chips for the active
  // filters; a forgiving search over every column shown with highlighting;
  // a named count; memory; UI-29. The count chips stay as the queue's
  // summary (Doug, 12-12-26, option A), styled apart from the filter chips.
  function uiOn() { return document.body.classList.contains("cbm-ui-grids") && window.CBMGrid && CBMGrid.filterChips; }
  var uiQuery = "";
  function uiSave() { if (uiOn() && subGrid && subGrid.saveFilters) subGrid.saveFilters({ intake: state.intake, response: state.response, form: state.form }); }
  function uiActive() {
    var out = [];
    if (state.intake) out.push({ key: "intake", label: "Intake: " + state.intake, el: $("intakeFilter") });
    if (state.response) out.push({ key: "response", label: "Response: " + state.response, el: $("responseFilter") });
    if (state.form) out.push({ key: "form", label: "Form: " + state.form.replace(/_/g, " "), el: $("formFilter") });
    return out;
  }
  var uiReady = false;
  function uiSetup() {
    if (uiReady || !uiOn()) return;
    uiReady = true;
    var controls = document.querySelector(".ops__controls"), search = $("searchBox");
    var anchor = $("counts");
    search.value = ""; state.search = ""; uiQuery = "";
    search.placeholder = "Search every column";
    controls.insertBefore(search, anchor);   // filters first, then search (UI-5)
    var clear = document.createElement("button"); clear.type = "button";
    clear.className = "cbm-button cbm-button--secondary"; clear.id = "uiSearchClear"; clear.textContent = "Clear";
    clear.addEventListener("click", function () { search.value = ""; state.search = ""; uiQuery = ""; renderTable(); search.focus(); });
    controls.insertBefore(clear, anchor);
    anchor.classList.add("ui-summary");
    anchor.setAttribute("aria-label", "Counts");
    // Clear filters, beside the filters (UI-31 revision 0.34: no chips).
    var chips = document.createElement("span"); chips.id = "uiChips";
    controls.insertBefore(chips, search);
    var count = document.createElement("p"); count.id = "uiCount"; count.className = "ops__count";
    controls.insertAdjacentElement("afterend", count);
    ["intakeFilter", "responseFilter", "formFilter"].forEach(function (id) { if ($(id)) $(id).addEventListener("change", uiSave); });
    search.addEventListener("input", function () { uiQuery = search.value; });
  }
  function syncFilterSelects() {
    var i = $("intakeFilter"); if (i) i.value = INTAKE_LABELS.indexOf(state.intake) >= 0 ? state.intake : "";
    var r = $("responseFilter"); if (r) r.value = state.response;
    var f = $("formFilter"); if (f) f.value = state.form;
  }

  // Two plainly-separate columns: INTAKE STATUS (what happened to the arrival)
  // and RESPONSE STATUS (where the reply conversation stands) — no blended
  // "State". Plus a "Last activity" collision signal.
  var COLUMNS = [
    { key: "id", label: "Reference", get: function (r) { return (r.id || "").slice(0, 8); } },
    { key: "form_slug", label: "Form" },
    { key: "_intake", label: "Intake status" },
    { key: "_response", label: "Response status" },
    { key: "email", label: "Submitter" },
    { key: "_lastact", label: "Last activity" },
    { key: "received_at", label: "Received", fmt: fmtDate },
    { key: "_actions", label: "", sort: false },
  ];

  // Intake status: straight from the receipt vocabulary.
  function intakeInfo(r) {
    var label = statusLabel(r.status);
    return { label: label, cls: (INTAKE[label] || {}).cell || "received" };
  }
  // Response status. Closed always wins. A NON-live-request arrival has no
  // reply conversation: a held email is "Awaiting review" (it needs triage, not
  // a reply), and spam / errored / discarded show "—". Only a live request runs
  // the reply lifecycle — so "Held-Email + Waiting on them" is impossible.
  function responseInfo(r) {
    if (r.closed_at) return { label: "Closed", cls: "closed", reason: r.close_reason };
    if (!LIVE_REQUEST[r.status]) {
      if (r.status === "held_review" || r.status === "held_duplicate" || r.status === "held_company" || r.status === "held_mentor")
        return { label: "Awaiting review", cls: "review" };
      return { label: "—", cls: "none" };
    }
    var rs = r._replyState;
    if (rs === "owed") return { label: "Reply owed", cls: "owed" };
    if (rs === "bounced") return { label: "Delivery failed", cls: "bounced" };
    if (rs === "waiting") return { label: "Waiting on them", cls: "wait" };
    if (r.request_status === "Responded") return { label: "Responded", cls: "prog" };
    if (r.request_status === "In Progress" || r.baseState === "in_progress") return { label: "In progress", cls: "prog" };
    return { label: "New", cls: "new" };
  }

  // A pill for either derived status: colored dot + label (+ optional tooltip).
  function statusPill(info) {
    var wrap = document.createElement("span"); wrap.className = "state state-" + info.cls;
    if (info.cls !== "none") {   // "—" (no conversation) carries no status dot
      var dot = document.createElement("span"); dot.className = "state-dot"; wrap.appendChild(dot);
    }
    var t = document.createElement("span"); t.textContent = info.label; wrap.appendChild(t);
    if (info.reason) wrap.title = "Closed — " + info.reason;
    return wrap;
  }
  function lastActCell(r) {
    var s = document.createElement("span"); s.className = "lastact";
    if (!r.last_activity_at) { s.innerHTML = "<span class='is-muted'>—</span>"; return s; }
    var who = document.createElement("b"); who.textContent = r.last_activity_by || "—";
    var t = document.createElement("span"); t.className = "is-muted";
    t.textContent = " · " + relTime(r.last_activity_at);
    s.appendChild(who); s.appendChild(t); return s;
  }

  function rowMatches(r) {
    if (state.intake && intakeInfo(r).label !== state.intake) return false;
    if (state.response) {
      if (state.response === "open") { if (r.closed_at) return false; }
      else if (responseInfo(r).label !== state.response) return false;
    }
    if (state.form && r.form_slug !== state.form) return false;
    if (!state.search) return true;
    var hay = [r.id, r.form_slug, intakeInfo(r).label, responseInfo(r).label, r.close_reason,
               r.email, r.first_name, r.last_name, r.company,
               r.last_error, r.last_activity_by, fmtDate(r.received_at)]
      .filter(Boolean).join(" ").toLowerCase();
    // Forgiving (UI-31): every word somewhere, capitals and accents ignored.
    if (uiOn()) return CBMGrid.matches(hay + " " + String(r.form_slug || "").replace(/_/g, " "), state.search);
    return hay.indexOf(state.search) >= 0;
  }

  /* What a queue row sorts by in a column (the shared grid orders the rows
   * from their data — the status cells are pills and the action cell holds
   * controls). The two statuses sort by their work-queue rank, not their
   * words; a dated column by its time; a blank ("—") sorts last. */
  function queueSortVal(r, col) {
    if (col === "_intake") return INTAKE_RANK[intakeInfo(r).label];
    if (col === "_response") {
      var lbl = responseInfo(r).label;
      return lbl === "—" ? null : RESPONSE_RANK[lbl];
    }
    if (col === "_lastact" || col === "received_at") {
      var d = parseTs(r[col === "_lastact" ? "last_activity_at" : "received_at"]);
      return d ? d.getTime() : null;
    }
    if (col === "id") return (r.id || "").slice(0, 8);
    var v = r[col];
    return v == null ? "" : v;
  }

  // The heading row is built once; the shared grid keeps its widths and sort.
  function ensureQueueGrid() {
    if (subGrid) return;
    var head = $("subHead"); head.innerHTML = "";
    var htr = document.createElement("tr");
    COLUMNS.forEach(function (c) {
      var th = document.createElement("th");
      if (c.cls) th.className = c.cls;
      th.setAttribute("data-col", c.key);
      if (c.sort === false) th.setAttribute("data-sortable", "false");
      th.textContent = c.label;
      htr.appendChild(th);
    });
    head.appendChild(htr);
    if (window.CBMGrid) {
      subGrid = CBMGrid.enhance($("subTable"), {
        key: "ops.queue",
        // No starting sort: the queue opens in the server's order, as before.
        onSort: function () { renderTable(); },
        // UI-31: the member's filters come back on the next visit (Response:
        // open on a first visit, as before).
        onFilters: uiOn() ? function (f) {
          if (!f || typeof f !== "object") return;
          ["intake", "response", "form"].forEach(function (k) { if (typeof f[k] === "string") state[k] = f[k]; });
          syncFilterSelects(); renderTable();
        } : undefined,
      });
    }
  }

  function renderTable() {
    renderCounts();   // keep the count chips (and their active-filter highlight) in step
    ensureQueueGrid();
    if (uiOn()) uiSetup();
    var list = rows.filter(rowMatches);
    if (subGrid && subGrid.keys().length) list = CBMGrid.sortBy(list, subGrid.keys(), queueSortVal);
    var body = $("subBody"); body.innerHTML = "";
    if (uiOn()) {
      CBMGrid.filterChips($("uiChips"), uiActive(), function (k) { state[k] = ""; syncFilterSelects(); uiSave(); renderTable(); }, clearFilters);
      var noun = "submission|submissions";
      $("uiCount").textContent = CBMGrid.countText(list.length, rows.length, noun);
      if (!list.length && rows.length && (state.search || uiActive().length)) {
        // UI-29: what was searched, with the ways out.
        var e = $("emptyState"), q = (state.search || "").trim(), act = uiActive();
        e.textContent = "No submissions match" + (q ? " \u201c" + q + "\u201d" : "") +
          (act.length ? (q ? " with " : " ") + act.map(function (a) { return a.label; }).join(" and ") : "") + ". ";
        if (q) {
          var cs = document.createElement("button"); cs.type = "button"; cs.className = "cbm-button cbm-button--secondary"; cs.textContent = "Clear search";
          cs.addEventListener("click", function () { $("searchBox").value = ""; state.search = ""; uiQuery = ""; renderTable(); });
          e.appendChild(cs);
        }
        if (act.length) {
          var cf = document.createElement("button"); cf.type = "button"; cf.className = "cbm-button cbm-button--secondary"; cf.textContent = "Clear filters";
          cf.addEventListener("click", clearFilters);
          e.appendChild(cf);
        }
        hide($("subTable")); show(e);
        return;
      }
    }
    if (!list.length) {
      hide($("subTable"));
      $("emptyState").textContent = state.search ? "No submissions match your search." : "No submissions match.";
      show($("emptyState"));
      return;
    }
    hide($("emptyState"));
    list.forEach(function (r) { body.appendChild(buildRow(r)); });
    show($("subTable"));
    if (subGrid) subGrid.refresh();
    if (uiOn() && state.search) {
      var words = CBMGrid.queryWords(state.search);
      Array.prototype.forEach.call(body.rows, function (tr) { CBMGrid.highlightRow(tr, words); });
    }
  }

  function buildRow(r) {
    var tr = document.createElement("tr");
    tr.addEventListener("click", function () { openDetail(r.id); });

    COLUMNS.forEach(function (c) {
      var td = document.createElement("td");
      if (c.cls) td.className = c.cls;
      if (c.key === "id") {
        var link = document.createElement("button");
        link.type = "button"; link.className = "ref-link";
        link.textContent = (r.id || "").slice(0, 8);
        link.addEventListener("click", function (ev) { ev.stopPropagation(); openDetail(r.id); });
        td.appendChild(link);
      } else if (c.key === "_intake") {
        td.appendChild(statusPill(intakeInfo(r)));
      } else if (c.key === "_response") {
        td.appendChild(statusPill(responseInfo(r)));
      } else if (c.key === "_lastact") {
        td.appendChild(lastActCell(r));
      } else if (c.key === "_actions") {
        td.className = "actions";
        if (REDRIVABLE[r.status]) td.appendChild(redriveBtn(r, "notice"));
        if (COMPANY_HELD[r.status]) td.appendChild(companyControl(r, "notice"));
        if (MENTOR_HELD[r.status]) td.appendChild(mentorProfileControl(r, "notice"));
        if (DISCARDABLE[r.status]) td.appendChild(discardControl(r, "notice"));
      } else {
        var v = c.get ? c.get(r) : r[c.key];
        if (c.fmt) v = c.fmt(v);
        td.textContent = v == null || v === "" ? "—" : v;
      }
      tr.appendChild(td);
    });
    return tr;
  }

  async function loadReplyStates() {
    if (!config || config.commsEnabled === false) return;
    // Only live requests have a reply lifecycle (held / spam / errored rows show
    // "Awaiting review" / "—"), so we don't probe their threads.
    var open = rows.filter(function (r) { return !r.closed_at && r.email && LIVE_REQUEST[r.status]; }).slice(0, 30);
    if (!open.length) return;
    open.forEach(function (r) { if (!r._replyState) r._replyState = "pending"; });
    renderTable();
    try {
      var res = await api("/replystates", {
        method: "POST", body: JSON.stringify({ ids: open.map(function (r) { return r.id; }) })
      });
      var states = (res && res.states) || {};
      rows.forEach(function (r) {
        if (states[r.id]) { r._replyState = states[r.id].state; r._replyDate = states[r.id].date || ""; }
        else if (r._replyState === "pending") { r._replyState = ""; }
      });
    } catch (e) {
      rows.forEach(function (r) { if (r._replyState === "pending") r._replyState = ""; });
    }
    renderTable();
  }

  // `big` = full-size (detail header, to match the Close button); default is the
  // compact `row-btn` used inside the grid.
  function actionBtn(label, armedText, fn, big) {
    var btn = document.createElement("button");
    btn.type = "button"; btn.className = "cbm-button cbm-button--secondary" + (big ? "" : " row-btn");
    btn.textContent = label;
    twoStep(btn, armedText, fn);
    return btn;
  }

  // Re-drive, labelled for what it means on this row: approving a held
  // inbound email DELIVERS it (creates the CRM records) — same endpoint,
  // honest words.
  function redriveBtn(r, noticeEl, big) {
    // A held DUPLICATE approves the same way: the reviewer judged it a
    // genuine separate request, so delivering it creates its own records.
    var approve =
      (r.form_slug === "info-email" && r.status === "held_review") ||
      r.status === "held_duplicate";
    return actionBtn(
      approve ? "Approve" : "Re-drive",
      approve ? "Create CRM records?" : "Re-drive?",
      function () { redrive(r, noticeEl); },
      big
    );
  }

  async function redrive(r, noticeEl) {
    try {
      await api("/submissions/" + encodeURIComponent(r.id) + "/redrive", { method: "POST" });
      notice(noticeEl, "Re-queued " + r.id.slice(0, 8) + " — the worker will pick it up.", "success");
      if (noticeEl === "notice") loadData(); else refreshDetailRow();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice(noticeEl, e.message, "error");
    }
  }

  async function discard(r, noticeEl, reason, note) {
    if (!(await askFirst("Discard submission " + r.id.slice(0, 8) + " (" + reason + ")? It leaves the queue and is never delivered.", "Discard submission"))) return;
    try {
      await api("/submissions/" + encodeURIComponent(r.id) + "/discard",
        { method: "POST", body: JSON.stringify({ reason: reason, note: note || "" }) });
      notice(noticeEl, "Discarded " + r.id.slice(0, 8) + " — " + reason + ".", "success");
      if (noticeEl === "notice") loadData(); else refreshDetailRow();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice(noticeEl, e.message, "error");
    }
  }

  // Discard ▾ — a BUSINESS DECISION, so it always carries a reason (recorded
  // on the row, the activity feed, AND the CRM receipt). Mirrors closeControl.
  var DISCARD_REASONS = ["Spam", "Junk / solicitation", "Duplicate", "Not actionable", "Other"];
  function discardControl(r, noticeEl, big) {
    var wrap = document.createElement("span"); wrap.className = "closewrap";
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "cbm-button cbm-button--secondary" + (big ? "" : " row-btn");
    btn.textContent = "Discard ▾";
    var menu = document.createElement("div"); menu.className = "closemenu"; menu.hidden = true;
    var h = document.createElement("h5"); h.textContent = "Discard — why?"; menu.appendChild(h);
    var note = document.createElement("input");
    note.type = "text"; note.className = "closemenu__note";
    note.placeholder = "Optional note (required for Other)…";
    note.addEventListener("click", function (e) { e.stopPropagation(); });
    menu.appendChild(note);
    DISCARD_REASONS.forEach(function (reason) {
      var b = document.createElement("button"); b.type = "button"; b.className = "closemenu__opt";
      b.textContent = reason;
      b.addEventListener("click", function (e) {
        e.stopPropagation();
        var extra = note.value.trim();
        if (reason === "Other" && !extra) {
          note.placeholder = "A reason is required — type it here…";
          note.focus();
          return;
        }
        menu.hidden = true;
        discard(r, noticeEl, reason === "Other" ? extra : reason,
                reason === "Other" ? "" : extra);
      });
      menu.appendChild(b);
    });
    btn.addEventListener("click", function (e) {
      e.stopPropagation(); menu.hidden = !menu.hidden; if (!menu.hidden) note.focus();
    });
    document.addEventListener("click", function (ev) { if (!wrap.contains(ev.target)) menu.hidden = true; });
    wrap.appendChild(btn); wrap.appendChild(menu);
    return wrap;
  }

  // Company ▾ — resolves a Held-Company row (the company named already exists
  // at a different web address). Two decisions, both re-queue the delivery:
  // "Same company" sets the submitted website aside so the name match reuses
  // the company on file; "Different company" takes a qualified name and
  // delivers as a new company. Mirrors discardControl's menu.
  function companyControl(r, noticeEl, big) {
    var wrap = document.createElement("span"); wrap.className = "closewrap";
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "cbm-button" + (big ? "" : " row-btn");
    btn.textContent = "Company ▾";
    var menu = document.createElement("div"); menu.className = "closemenu"; menu.hidden = true;
    var h = document.createElement("h5"); h.textContent = "Is this the company already on file?"; menu.appendChild(h);
    var same = document.createElement("button"); same.type = "button"; same.className = "closemenu__opt";
    same.textContent = "Same company — use the one on file";
    same.addEventListener("click", function (e) {
      e.stopPropagation(); menu.hidden = true;
      resolveCompany(r, noticeEl, "same", "");
    });
    menu.appendChild(same);
    var name = document.createElement("input");
    name.type = "text"; name.className = "closemenu__note";
    name.placeholder = "Different company — name that tells them apart (e.g. a city)…";
    name.addEventListener("click", function (e) { e.stopPropagation(); });
    menu.appendChild(name);
    var diff = document.createElement("button"); diff.type = "button"; diff.className = "closemenu__opt";
    diff.textContent = "Different company — create it under that name";
    diff.addEventListener("click", function (e) {
      e.stopPropagation();
      var v = name.value.trim();
      if (!v) { name.placeholder = "A distinguishing name is required — type it here…"; name.focus(); return; }
      menu.hidden = true;
      resolveCompany(r, noticeEl, "different", v);
    });
    menu.appendChild(diff);
    btn.addEventListener("click", function (e) {
      e.stopPropagation(); menu.hidden = !menu.hidden; if (!menu.hidden) name.focus();
    });
    document.addEventListener("click", function (ev) { if (!wrap.contains(ev.target)) menu.hidden = true; });
    wrap.appendChild(btn); wrap.appendChild(menu);
    return wrap;
  }

  // Profile ▾ — resolves a held volunteer application whose sender already
  // has a mentor profile (VOLUNTEER_PROFILE_HOLD). One decision re-queues the
  // delivery with a second profile; "same person" is Discard, beside it.
  function mentorProfileControl(r, noticeEl, big) {
    var wrap = document.createElement("span"); wrap.className = "closewrap";
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "cbm-button" + (big ? "" : " row-btn");
    btn.textContent = "Profile ▾";
    var menu = document.createElement("div"); menu.className = "closemenu"; menu.hidden = true;
    // A Contact match cannot take a second profile (Doug, 12-07-26, option
    // B): the choice stays (buttons are never hidden) and the server's
    // refusal says why; the menu says it first.
    var byContact = (r.last_error || "").indexOf("Matched by the contact") >= 0;
    var h = document.createElement("h5");
    h.textContent = byContact
      ? "This application matched the person's existing contact."
      : "This person already has a mentor profile. Is this a different person?";
    menu.appendChild(h);
    var make = document.createElement("button"); make.type = "button"; make.className = "closemenu__opt";
    make.textContent = "Make a second profile anyway";
    make.addEventListener("click", function (e) {
      e.stopPropagation(); menu.hidden = true;
      makeSecondProfile(r, noticeEl);
    });
    menu.appendChild(make);
    var hint = document.createElement("p"); hint.className = "closemenu__hint";
    hint.textContent = byContact
      ? "A second profile would take that contact from the first profile, so it cannot be made. Use Discard, and copy anything new onto the existing profile first."
      : "The same person? Use Discard, and copy anything new onto the existing profile first.";
    menu.appendChild(hint);
    btn.addEventListener("click", function (e) { e.stopPropagation(); menu.hidden = !menu.hidden; });
    document.addEventListener("click", function (ev) { if (!wrap.contains(ev.target)) menu.hidden = true; });
    wrap.appendChild(btn); wrap.appendChild(menu);
    return wrap;
  }

  async function makeSecondProfile(r, noticeEl) {
    try {
      await api("/submissions/" + encodeURIComponent(r.id) + "/second-profile", { method: "POST", body: "{}" });
      notice(noticeEl, "Making a second profile — re-queued " + r.id.slice(0, 8) + "; the worker will pick it up.", "success");
      if (noticeEl === "notice") loadData(); else refreshDetailRow();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice(noticeEl, e.message, "error");
    }
  }

  async function resolveCompany(r, noticeEl, decision, name) {
    try {
      await api("/submissions/" + encodeURIComponent(r.id) + "/company",
        { method: "POST", body: JSON.stringify({ decision: decision, name: name }) });
      notice(noticeEl, (decision === "same" ? "Using the company on file" : "Delivering as \"" + name + "\"")
        + " — re-queued " + r.id.slice(0, 8) + "; the worker will pick it up.", "success");
      if (noticeEl === "notice") loadData(); else refreshDetailRow();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice(noticeEl, e.message, "error");
    }
  }

  // --- detail view ----------------------------------------------------------
  var TABS = [
    { key: "overview", label: "Overview" },
    { key: "details", label: "Details" },
    { key: "communications", label: "Communications" },
  ];

  function activateTab(key) {
    Array.prototype.forEach.call($("detailTabs").children, function (b) {
      var on = b.dataset.tab === key;
      b.classList.toggle("is-active", on); b.setAttribute("aria-selected", on);
    });
    Array.prototype.forEach.call(document.querySelectorAll(".ops__panel"), function (p) {
      p.hidden = p.dataset.panel !== key;
    });
  }

  async function openDetail(id) {
    clearNotice("detailNotice");
    try { current = await api("/submissions/" + encodeURIComponent(id)); }
    catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("notice", e.message, "error"); return;
    }
    messages = null; messagesReason = null;
    hide($("dashView")); show($("detailView"));
    $("detailTitle").textContent = "Submission " + (current.id || "").slice(0, 8) + " — " + (current.form_slug || "");
    var badgeBox = $("detailBadge"); badgeBox.innerHTML = ""; badgeBox.appendChild(badgeEl(current.status));
    renderDetailActions();
    var tabs = $("detailTabs"); tabs.innerHTML = "";
    TABS.forEach(function (t) {
      var b = document.createElement("button");
      b.type = "button"; b.dataset.tab = t.key; b.textContent = t.label;
      b.setAttribute("role", "tab");
      b.addEventListener("click", function () { activateTab(t.key); });
      tabs.appendChild(b);
    });
    renderPresence();
    renderOverview();
    renderDetailsTab();
    renderComms();       // both surfaces render from the same fetch
    activateTab("overview");
    loadMessages();
    startPresencePoll();
    window.scrollTo(0, 0);
  }

  // Presence: re-check who else is looking every ~20s while a detail is open.
  function startPresencePoll() {
    stopPresencePoll();
    presenceTimer = setInterval(async function () {
      if (!current) { stopPresencePoll(); return; }
      try {
        var d = await api("/submissions/" + encodeURIComponent(current.id) + "/presence");
        current.viewers = d.viewers || [];
        renderPresence();
      } catch (e) { /* transient — keep the last presence line */ }
    }, 20000);
  }
  function stopPresencePoll() { if (presenceTimer) { clearInterval(presenceTimer); presenceTimer = null; } }

  // Re-read the open submission after an action (status changed).
  async function refreshDetailRow() {
    if (!current) return;
    try {
      current = await api("/submissions/" + encodeURIComponent(current.id));
      var badgeBox = $("detailBadge"); badgeBox.innerHTML = ""; badgeBox.appendChild(badgeEl(current.status));
      renderDetailActions();
      renderPresence();
      renderOverview();
      renderDetailsTab();
    } catch (e) { /* keep the stale view; the list refresh will correct */ }
  }

  function renderDetailActions() {
    var box = $("detailActions"); box.innerHTML = "";
    if (current.closed_at) {
      // Closed: show the disposition + a Reopen escape hatch.
      var lbl = document.createElement("span"); lbl.className = "closed-label";
      lbl.textContent = "Closed — " + (current.close_reason || "");
      if (current.closed_by) lbl.title = "Closed by " + current.closed_by;
      box.appendChild(lbl);
      var reopen = document.createElement("button");
      reopen.type = "button"; reopen.className = "cbm-button cbm-button--secondary";
      reopen.textContent = "Reopen";
      reopen.addEventListener("click", reopenSubmission);
      box.appendChild(reopen);
    } else {
      box.appendChild(closeControl());  // the single terminal action
    }
    // Full-size (big=true) so Re-drive / Approve / Discard match the Close button.
    if (REDRIVABLE[current.status]) box.appendChild(redriveBtn(current, "detailNotice", true));
    if (COMPANY_HELD[current.status]) box.appendChild(companyControl(current, "detailNotice", true));
    if (MENTOR_HELD[current.status]) box.appendChild(mentorProfileControl(current, "detailNotice", true));
    if (DISCARDABLE[current.status]) box.appendChild(discardControl(current, "detailNotice", true));
  }

  // Close ▾ — one deliberate action with a disposition reason (+ optional note).
  function closeControl() {
    var wrap = document.createElement("span"); wrap.className = "closewrap";
    var btn = document.createElement("button");
    btn.type = "button"; btn.className = "cbm-button"; btn.textContent = "Close ▾";
    var menu = document.createElement("div"); menu.className = "closemenu"; menu.hidden = true;
    var h = document.createElement("h5"); h.textContent = "Close this request — reason"; menu.appendChild(h);
    var note = document.createElement("input");
    note.type = "text"; note.className = "closemenu__note"; note.placeholder = "Optional note…";
    menu.appendChild(note);
    (closeReasons.length ? closeReasons : ["Responded — resolved"]).forEach(function (reason) {
      var b = document.createElement("button"); b.type = "button"; b.className = "closemenu__opt";
      b.textContent = reason;
      b.addEventListener("click", function () { menu.hidden = true; closeSubmission(reason, note.value.trim()); });
      menu.appendChild(b);
    });
    btn.addEventListener("click", function (e) {
      e.stopPropagation(); menu.hidden = !menu.hidden; if (!menu.hidden) note.focus();
    });
    document.addEventListener("click", function (ev) { if (!wrap.contains(ev.target)) menu.hidden = true; });
    wrap.appendChild(btn); wrap.appendChild(menu);
    return wrap;
  }

  function syncListRow() {
    var row = rows.filter(function (r) { return r.id === current.id; })[0];
    if (!row) return;
    row.resolved_at = current.resolved_at; row.resolved_by = current.resolved_by;
    row.closed_at = current.closed_at; row.close_reason = current.close_reason;
    row.baseState = current.baseState; row.request_status = current.request_status;
    row.last_activity_at = current.last_activity_at; row.last_activity_by = current.last_activity_by;
  }

  async function closeSubmission(reason, note) {
    clearNotice("detailNotice");
    try {
      var res = await api("/submissions/" + encodeURIComponent(current.id) + "/close",
        { method: "POST", body: JSON.stringify({ reason: reason, note: note || "" }) });
      // crmWarning = the CRM write failed and the two may disagree (red).
      // crmNote = the linked CRM record is gone, so there was nothing to
      // update — a fact about the close, not a failure of it.
      if (res && res.crmWarning) notice("detailNotice", res.crmWarning, "error");
      else notice("detailNotice", "Closed — " + reason + "."
        + (res && res.crmNote ? " " + res.crmNote : ""), "success");
      await refreshDetailRow(); syncListRow();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("detailNotice", e.message, "error");
    }
  }

  async function reopenSubmission() {
    clearNotice("detailNotice");
    try {
      await api("/submissions/" + encodeURIComponent(current.id) + "/reopen", { method: "POST" });
      notice("detailNotice", "Reopened — back in the open queue.", "success");
      await refreshDetailRow(); syncListRow();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("detailNotice", e.message, "error");
    }
  }

  // Payload keys shown first, with curated labels; every OTHER payload field
  // renders after them with a humanized label (Doug's ruling 2026-07-22 —
  // nothing the submitter typed should be visible only as raw JSON).
  var PAYLOAD_FACTS = [
    ["Name", function (p) { return [p.first_name, p.last_name].filter(Boolean).join(" "); }],
    ["Email", "email"],
    ["Phone", "phone"],
    ["Company", "company"],
    ["Website", "business_website"],
    ["How they heard", "how_did_you_hear"],
    ["Subject", "subject"],
    ["Message", "message"],
  ];
  // Keys the curated facts above already consume.
  var CURATED_KEYS = { first_name: 1, last_name: 1, email: 1, phone: 1, company: 1,
                       business_website: 1, how_did_you_hear: 1, subject: 1, message: 1 };
  // Internal/system fields never shown as facts (honeypot, idempotency token,
  // the email-capture thread anchor).
  var HIDDEN_PAYLOAD_KEYS = { company_url: 1, submission_token: 1, gmail_thread_id: 1 };

  function humanizeKey(key) {
    var s = String(key).replace(/_/g, " ");
    return s.charAt(0).toUpperCase() + s.slice(1);
  }

  // A payload value as display text; null = skip the row (empty). File uploads
  // (base64 objects, e.g. the volunteer resume) show name + size, never bytes.
  function payloadValueText(v) {
    if (v == null || v === "") return null;
    if (Array.isArray(v)) return v.length ? v.map(String).join(", ") : null;
    if (typeof v === "boolean") return v ? "Yes" : "No";
    if (typeof v === "object") {
      if (v.data_base64) {
        var kb = Math.round((v.data_base64.length * 3) / 4 / 1024);
        return (v.filename || "attached file") + " (" + kb + " KB)";
      }
      try { return JSON.stringify(v); } catch (e) { return String(v); }
    }
    return String(v);
  }

  function fact(label, value) {
    var row = document.createElement("div"); row.className = "ops__fact";
    var l = document.createElement("span"); l.className = "ops__fact-l"; l.textContent = label;
    var v = document.createElement("span"); v.className = "ops__fact-v";
    if (value instanceof Node) v.appendChild(value);
    else v.textContent = value == null || value === "" ? "—" : String(value);
    row.appendChild(l); row.appendChild(v);
    return row;
  }

  function renderOverview() {
    var box = $("ovFacts"); box.innerHTML = "";
    var p = current.payload || {};
    box.appendChild(fact("Reference", (current.id || "").slice(0, 8)));
    box.appendChild(fact("Form", current.form_slug));
    box.appendChild(fact("Intake status", badgeEl(current.status)));
    box.appendChild(fact("Request status", current.request_status || "New"));
    box.appendChild(fact("Received", fmtDate(current.received_at)));
    if (current.processed_at) box.appendChild(fact("Processed", fmtDate(current.processed_at)));
    box.appendChild(fact("Attempts", current.attempt_count || 0));
    if (current.resolved_at) {
      box.appendChild(fact("Resolved", fmtDate(current.resolved_at) +
        (current.resolved_by ? " by " + current.resolved_by : "")));
    }
    if (current.acted_by) box.appendChild(fact("Last acted by", current.acted_by));
    PAYLOAD_FACTS.forEach(function (f) {
      var label = f[0], src = f[1];
      var v = typeof src === "function" ? src(p) : p[src];
      if (v == null || v === "") return;
      if (label === "Email" && window.CBMQuickMail) {
        box.appendChild(fact(label, CBMQuickMail.emailLink(String(v))));
      } else {
        box.appendChild(fact(label, v));
      }
    });
    // Every remaining payload field, humanized — the complete submission is
    // readable here without opening the raw JSON on the Details tab.
    Object.keys(p).sort().forEach(function (k) {
      if (CURATED_KEYS[k] || HIDDEN_PAYLOAD_KEYS[k]) return;
      var t = payloadValueText(p[k]);
      if (t == null) return;
      box.appendChild(fact(humanizeKey(k), t));
    });
    renderDiscussion();
    renderActivity();
  }

  // Initials for a small avatar, from a display name.
  function initials(name) {
    var parts = (name || "?").trim().split(/\s+/);
    return ((parts[0] || "?")[0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
  }
  function avatar(name, cls) {
    var a = document.createElement("span"); a.className = "av" + (cls ? " " + cls : "");
    a.textContent = initials(name); a.title = name || ""; return a;
  }

  // --- presence line: who else is looking at this right now ------------------
  function renderPresence() {
    var box = $("presence"); box.innerHTML = "";
    var live = document.createElement("span"); live.className = "presence__live";
    live.textContent = "You're viewing this";
    box.appendChild(live);
    var viewers = current.viewers || [];
    viewers.slice(0, 6).forEach(function (v) {
      var span = document.createElement("span"); span.className = "presence__who";
      span.appendChild(avatar(v.display_name || v.user_name, "p"));
      var t = document.createElement("span");
      t.textContent = (v.display_name || v.user_name) + " · viewed " + relTime(v.viewed_at);
      span.appendChild(t); box.appendChild(span);
    });
    show(box);
  }

  // --- discussion: attributed internal comments among admins -----------------
  function renderDiscussion() {
    var col = $("discussionCol"); col.innerHTML = "";
    col.className = "ops__col";
    var head = document.createElement("div"); head.className = "ops__col-head";
    var h = document.createElement("h3"); h.textContent = "Discussion";
    var hint = document.createElement("span"); hint.className = "ops__col-hint"; hint.textContent = "internal · staff only";
    head.appendChild(h); head.appendChild(hint); col.appendChild(head);

    var body = document.createElement("div"); body.className = "ops__col-body";
    var comments = current.comments || [];
    if (!comments.length) {
      var empty = document.createElement("p"); empty.className = "is-muted";
      empty.textContent = "No comments yet — start the thread for other admins.";
      body.appendChild(empty);
    } else {
      comments.forEach(function (c) {
        var row = document.createElement("div"); row.className = "comment";
        row.appendChild(avatar(c.author_name || c.author, "g"));
        var b = document.createElement("div"); b.className = "comment__body";
        var meta = document.createElement("div"); meta.className = "comment__meta";
        var who = document.createElement("b"); who.textContent = c.author_name || c.author;
        var when = document.createElement("time"); when.textContent = relTime(c.created_at);
        when.title = fmtDate(c.created_at);
        meta.appendChild(who); meta.appendChild(when);
        var p = document.createElement("p"); p.textContent = c.body;
        b.appendChild(meta); b.appendChild(p); row.appendChild(b); body.appendChild(row);
      });
    }
    // add box, pinned to the bottom
    var addbox = document.createElement("div"); addbox.className = "comment__add";
    var ta = document.createElement("textarea"); ta.placeholder = "Add a comment for the team…";
    var r = document.createElement("div"); r.className = "comment__add-row";
    var btn = document.createElement("button"); btn.type = "button";
    btn.className = "cbm-button"; btn.textContent = "Comment";
    btn.addEventListener("click", async function () {
      var text = ta.value.trim();
      if (!text) { ta.focus(); return; }
      btn.disabled = true;
      try {
        var res = await api("/submissions/" + encodeURIComponent(current.id) + "/comments",
          { method: "POST", body: JSON.stringify({ body: text }) });
        current.comments = (current.comments || []).concat(res.comment);
        // reflect the touch: this row is now "in progress" + last-activity is us
        current.baseState = "in_progress";
        current.last_activity_at = res.comment.created_at;
        current.last_activity_by = (config && (config.name || config.userName)) || current.last_activity_by;
        renderDiscussion(); loadActivity(); syncListRow();
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        btn.disabled = false;
        notice("detailNotice", e.message, "error");
      }
    });
    r.appendChild(btn); addbox.appendChild(ta); addbox.appendChild(r);
    body.appendChild(addbox);
    col.appendChild(body);
  }

  // --- activity feed: the automatic, ordered log -----------------------------
  var ACT_ICON = {
    submitted: "✦", delivered: "✓", inbound_received: "↓", comment_added: "💬",
    reply_sent: "↑", status_changed: "•", resolved: "✓", reopened: "↺",
    closed: "✓", redriven: "↻", discarded: "✕",
  };
  var ACT_TONE = { reply_sent: "send", closed: "close", resolved: "close",
                   inbound_received: "in", discarded: "crit" };
  function renderActivity() {
    var col = $("activityCol"); col.innerHTML = "";
    col.className = "ops__col";
    var head = document.createElement("div"); head.className = "ops__col-head";
    var h = document.createElement("h3"); h.textContent = "Activity";
    var hint = document.createElement("span"); hint.className = "ops__col-hint"; hint.textContent = "automatic";
    head.appendChild(h); head.appendChild(hint); col.appendChild(head);
    var body = document.createElement("div"); body.className = "ops__col-body";
    var feed = document.createElement("div"); feed.className = "feed";
    var events = current.activity || [];
    if (!events.length) {
      var e = document.createElement("p"); e.className = "is-muted"; e.textContent = "No activity yet.";
      body.appendChild(e);
    } else {
      events.forEach(function (ev) {
        var row = document.createElement("div"); row.className = "ev";
        var ic = document.createElement("span"); ic.className = "ev__ic" + (ACT_TONE[ev.kind] ? " ev__ic--" + ACT_TONE[ev.kind] : "");
        ic.textContent = ACT_ICON[ev.kind] || "•"; row.appendChild(ic);
        var txt = document.createElement("div"); txt.className = "ev__txt";
        var line = document.createElement("span");
        var who = ev.actor_name || ev.actor || "system";
        line.innerHTML = "<b></b> ";
        line.querySelector("b").textContent = who === "system" ? "System" : who;
        line.appendChild(document.createTextNode(" " + ev.summary));
        var t = document.createElement("time"); t.textContent = relTime(ev.created_at); t.title = fmtDate(ev.created_at);
        txt.appendChild(line); txt.appendChild(t); row.appendChild(txt); feed.appendChild(row);
      });
    }
    body.appendChild(feed); col.appendChild(body);
  }

  // Re-fetch just the activity feed (after posting a comment / action).
  async function loadActivity() {
    try {
      var d = await api("/submissions/" + encodeURIComponent(current.id));
      current.activity = d.activity || current.activity;
      current.viewers = d.viewers || current.viewers;
      renderActivity(); renderPresence();
    } catch (e) { /* keep the current feed */ }
  }

  // --- details tab (raw payload / progress / error + CRM record links) ------
  function field(label, value) {
    var wrap = document.createElement("div"); wrap.className = "detail-field";
    var h = document.createElement("h3"); h.textContent = label; wrap.appendChild(h);
    var pre = document.createElement("pre"); pre.textContent = value; wrap.appendChild(pre);
    return wrap;
  }

  // result ids -> EspoCRM deep links (accountId -> #Account/view/<id> etc.).
  // A delivery's result id -> the record type and the words for its link. A
  // type with no page in the applications (client profile, information
  // request) gets no link.
  var RESULT_ENTITIES = {
    accountId: ["Account", "Open the company"], contactId: ["Contact", "Open the contact"],
    clientProfileId: ["CClientProfile", ""], engagementId: ["CEngagement", "Open the engagement"],
    mentorProfileId: ["CMentorProfile", "Open the mentor"],
    partnerProfileId: ["CPartnerProfile", "Open the partner"],
    sponsorProfileId: ["CSponsorProfile", "Open the funder"],
    informationRequestId: ["CInformationRequest", ""],
  };

  function renderDetailsTab() {
    var body = $("detailBody"); body.innerHTML = "";
    body.appendChild(field("Intake status", statusLabel(current.status) + "  (attempts: " + (current.attempt_count || 0) + ")"));
    if (current.last_error) {
      // A held row's text is the reason it is held, not an error.
      var held = current.status === "held_company" || current.status === "held_mentor";
      body.appendChild(field(held ? "Why it is held" : "Last error", current.last_error));
      var prof = current.status === "held_mentor" && /CMentorProfile\/([A-Za-z0-9]+)/.exec(current.last_error);
      if (prof) {
        // The existing profile, opened in Mentor Administration in its own tab.
        var a = document.createElement("a");
        a.href = "/mentoradmin/?mentor=" + encodeURIComponent(prof[1]);
        a.target = "cbm-mentoradmin"; a.rel = "noopener";
        a.textContent = "Open the existing mentor profile in Mentor Administration";
        var p = document.createElement("p"); p.appendChild(a); body.appendChild(p);
      }
    }
    if (current.delivery_overrides) body.appendChild(field("Delivery overrides (staff decision)", JSON.stringify(current.delivery_overrides, null, 2)));
    body.appendChild(field("Payload", JSON.stringify(current.payload, null, 2)));
    if (current.progress) body.appendChild(field("Progress (created so far)", JSON.stringify(current.progress, null, 2)));
    if (current.result) {
      body.appendChild(field("Result", JSON.stringify(current.result, null, 2)));
      // Links to the records this delivery created, on their pages in the
      // applications; never the CRM (#110 (4)).
      var pages = (config && config.recordPages) || {};
      var links = document.createElement("div"); links.className = "record-links";
      Object.keys(current.result).forEach(function (k) {
        var spec = RESULT_ENTITIES[k];
        var id = current.result[k];
        var tpl = spec && pages[spec[0]];
        if (!tpl || !spec[1] || !id || typeof id !== "string") return;
        var a = document.createElement("a");
        a.href = tpl.replace("{id}", encodeURIComponent(id));
        a.target = "_blank"; a.rel = "noopener";
        a.textContent = spec[1];
        links.appendChild(a);
      });
      if (links.childNodes.length) body.appendChild(links);
    }
  }

  // --- conversation (Overview list + Communications tab) --------------------
  // Compose options for "Email the submitter": an existing conversation makes
  // the send a REPLY on its newest Gmail thread (subject + In-Reply-To /
  // References; build_mime chains them); a fresh conversation on an
  // info-request pre-applies the canned reply template (silent fallback to a
  // blank compose when no template with that name exists).
  function composeOpts() {
    // Every ops compose carries the submission id: the server anchors the
    // sent message's Gmail thread to the submission, and the conversation
    // view reads exactly the anchored threads (never an address search).
    var opts = { extra: { submissionId: current.id } };
    var last = messages && messages.length ? messages[0] : null;  // newest first
    if (last) {
      var subj = last.subject || "";
      if (subj && !/^re:/i.test(subj)) subj = "Re: " + subj;
      opts.subject = subj;
      opts.reply = {
        threadId: last.threadId || null,
        inReplyTo: last.rfcMessageId || "",
        references: last.references || "",
      };
      return opts;
    }
    if (current.form_slug === "info-request" && config && config.replyTemplate) {
      opts.template = config.replyTemplate;
    }
    return opts;
  }

  // A reply to a Held-Email approves it first (Option A): tell the user the
  // status change and WHY before anything is sent, then approve + open compose.
  function confirmApproveReply(openCompose) {
    confirmDialog(
      "Approve and reply?",
      "<p>This email is still <strong>Awaiting review</strong> — nothing has been " +
      "created in the CRM yet.</p>" +
      "<p>Sending a reply <strong>approves it</strong>: the Intake status changes from " +
      "<strong>Held-Email</strong> to <strong>Received</strong>, and the CRM records " +
      "(a Contact and an Information Request) are created — because replying to a " +
      "submitter is a real request.</p>",
      "Approve & write reply",
      async function () {
        try {
          await api("/submissions/" + encodeURIComponent(current.id) + "/redrive", { method: "POST" });
          current.status = "pending";   // reflect "Received" immediately
          notice("detailNotice", "Approved " + current.id.slice(0, 8) +
            " — the CRM records are being created.", "success");
          renderDetailActions(); renderOverview(); refreshDetailRow();
        } catch (e) {
          if (e.status === 401) { showLogin(); return; }
          notice("detailNotice", e.message, "error");
          return;   // approval failed — don't open the compose
        }
        openCompose();
      }
    );
  }

  // Lightweight OK/Cancel modal (Escape / backdrop / Cancel dismiss). bodyHtml
  // is trusted static copy — never user input.
  function confirmDialog(title, bodyHtml, okLabel, onOk) {
    var back = document.createElement("div"); back.className = "ops__confirm-backdrop";
    var card = document.createElement("div"); card.className = "ops__confirm-card"; card.setAttribute("role", "dialog");
    var h = document.createElement("h4"); h.textContent = title; card.appendChild(h);
    var body = document.createElement("div"); body.innerHTML = bodyHtml; card.appendChild(body);
    var acts = document.createElement("div"); acts.className = "ops__confirm-actions";
    var cancel = document.createElement("button"); cancel.type = "button";
    cancel.className = "cbm-button cbm-button--secondary"; cancel.textContent = "Cancel";
    var ok = document.createElement("button"); ok.type = "button";
    ok.className = "cbm-button"; ok.textContent = okLabel;
    function close() { back.remove(); document.removeEventListener("keydown", onKey); }
    function onKey(e) { if (e.key === "Escape") close(); }
    cancel.addEventListener("click", close);
    ok.addEventListener("click", function () { close(); onOk(); });
    back.addEventListener("click", function (e) { if (e.target === back) close(); });
    document.addEventListener("keydown", onKey);
    acts.appendChild(cancel); acts.appendChild(ok); card.appendChild(acts);
    back.appendChild(card); document.body.appendChild(back); ok.focus();
  }

  function emailButton() {
    var addr = (current.payload || {}).email;
    if (!addr) return null;
    var replying = messages && messages.length;
    var label = replying ? "↩ Reply to the submitter" : "✉ Email the submitter";
    if (config && config.commsEnabled && window.CBMQuickMail) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "small-btn"; b.textContent = label;
      b.addEventListener("click", function () {
        var openCompose = function () { CBMQuickMail.composeIfEnabled(String(addr), composeOpts()); };
        // Replying to a not-yet-triaged inbound email IS approving it — a reply
        // is a real request, so it must exist in the CRM first. Confirm the
        // status change before opening the compose.
        if (current.form_slug === "info-email" && current.status === "held_review") {
          confirmApproveReply(openCompose);
        } else {
          openCompose();
        }
      });
      return b;
    }
    var m = document.createElement("a");
    m.className = "small-btn"; m.href = "mailto:" + addr; m.textContent = label;
    return m;
  }

  function refreshMsgButton() {
    var b = document.createElement("button");
    b.type = "button"; b.className = "small-btn"; b.textContent = "Refresh";
    b.addEventListener("click", function () { loadMessages(true); });
    return b;
  }

  async function loadMessages(force) {
    if (messages !== null && !force) { renderConversation(); renderComms(); return; }
    var conv = $("convList"); conv.innerHTML = "<p class='is-muted'>Loading conversation…</p>";
    try {
      var res = await api("/submissions/" + encodeURIComponent(current.id) + "/messages");
      messages = res.messages || [];
      messagesReason = res.reason || null;
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      messages = []; messagesReason = e.message;
    }
    renderConversation();
    renderComms();
  }

  function msgCard(m, expandable) {
    var isSent = m.direction === "sent";
    var dir = m.bounce ? "bounce" : (isSent ? "out" : "in");
    var card = document.createElement("div");
    card.className = "msg msg--" + (isSent ? "sent" : "received");
    if (m.bounce) card.className += " msg--bounce";

    var senderName = m.bounce ? "Delivery failed"
      : (isSent ? (m.fromName ? CBMConversation.partyName(m.fromName) : "We")
                : CBMConversation.partyName(m.fromName || m.fromAddress));
    var avatar = document.createElement("div"); avatar.className = "msg__avatar";
    avatar.textContent = m.bounce ? "!" : CBMConversation.initials(senderName);
    avatar.style.background = m.bounce ? "#b3261e"
      : CBMConversation.avatarColor(m.fromAddress || m.fromName || senderName);
    card.appendChild(avatar);

    var main = document.createElement("div"); main.className = "msg__main";

    var head = document.createElement("div"); head.className = "msg__head";
    var who = document.createElement("span"); who.className = "msg__who"; who.textContent = senderName;
    head.appendChild(who);
    head.appendChild(CBMConversation.badge(dir));
    if (isSent && m.to && !m.bounce) {
      head.appendChild(CBMConversation.el("span", "msg__to", "to " + CBMConversation.partyName(m.to)));
    }
    var date = document.createElement("span"); date.className = "msg__date"; date.textContent = fmtDate(m.date);
    head.appendChild(date);
    var subj = document.createElement("span"); subj.className = "msg__subject"; subj.textContent = m.subject;
    head.appendChild(subj);
    main.appendChild(head);

    if (m.bounce) {
      var warn = document.createElement("div"); warn.className = "msg__bounce-note";
      warn.textContent = "Your reply could NOT be delivered — the address rejected it. " +
        "Check the address for typos (open this notice for the mail system's reason).";
      main.appendChild(warn);
    }

    if (expandable) {
      var snip = document.createElement("div"); snip.className = "msg__snippet"; snip.textContent = m.snippet || "";
      main.appendChild(snip);
      var bodyEl = null;
      head.addEventListener("click", function () {
        if (bodyEl) { bodyEl.remove(); bodyEl = null; snip.hidden = false; return; }
        snip.hidden = true;
        bodyEl = document.createElement("div"); bodyEl.className = "msg__body";
        bodyEl.innerHTML = sanitizeHtml(m.bodyHtml || "") || "<p class='is-muted'>(no content)</p>";
        main.appendChild(bodyEl);
      });
    } else {
      var s = document.createElement("div"); s.className = "msg__snippet"; s.textContent = m.snippet || "";
      main.appendChild(s);
      card.style.cursor = "pointer";
      card.addEventListener("click", function () { activateTab("communications"); });
    }
    card.appendChild(main);
    return card;
  }

  // Overview: the latest few messages, newest first, below the notes.
  function renderConversation() {
    var box = $("convList"); box.innerHTML = "";
    var actions = $("convActions"); actions.innerHTML = "";
    var eb = emailButton(); if (eb) actions.appendChild(eb);
    actions.appendChild(refreshMsgButton());
    if (messagesReason && !(messages && messages.length)) {
      var p = document.createElement("p"); p.className = "is-muted"; p.textContent = messagesReason;
      box.appendChild(p); return;
    }
    if (!messages || !messages.length) {
      var e = document.createElement("p"); e.className = "is-muted";
      e.textContent = "No emails with this submitter yet — use “Email the submitter” to start the conversation.";
      box.appendChild(e); return;
    }
    messages.slice(0, 5).forEach(function (m) { box.appendChild(msgCard(m, false)); });
    if (messages.length > 5) {
      var more = document.createElement("button");
      more.type = "button"; more.className = "small-btn";
      more.textContent = "Show all " + messages.length + " messages";
      more.addEventListener("click", function () { activateTab("communications"); });
      box.appendChild(more);
    }
  }

  // Communications tab: the full history, expandable bodies, compose.
  function renderComms() {
    var box = $("commList"); box.innerHTML = "";
    var actions = $("commActions"); actions.innerHTML = "";
    var eb = emailButton(); if (eb) actions.appendChild(eb);
    actions.appendChild(refreshMsgButton());
    if (config && config.commsEnabled === false) {
      var off = document.createElement("p"); off.className = "is-muted";
      off.textContent = "Email isn't enabled on this deployment.";
      box.appendChild(off); return;
    }
    if (messagesReason && !(messages && messages.length)) {
      var p = document.createElement("p"); p.className = "is-muted"; p.textContent = messagesReason;
      box.appendChild(p); return;
    }
    if (!messages || !messages.length) {
      var e = document.createElement("p"); e.className = "is-muted";
      e.textContent = "No emails with this submitter yet.";
      box.appendChild(e); return;
    }
    messages.forEach(function (m) { box.appendChild(msgCard(m, true)); });
  }

  // --- Other correspondence (Phase 3) --------------------------------------
  var corrThreads = [];

  function corrAvailable() {
    return !!(config && config.commsEnabled && config.opsMailbox);
  }

  function showCorrespondence() {
    hide($("dashView")); hide($("detailView")); show($("corrView"));
    $("corrMailbox").textContent = (config && config.opsMailbox) || "the shared mailbox";
    loadCorrespondence();
  }

  async function loadCorrespondence() {
    clearNotice("corrNotice");
    show($("corrLoading")); hide($("corrTable")); hide($("corrEmpty"));
    try {
      var res = await busyOver($("corrTable").parentElement, api("/correspondence"));
      corrThreads = res.threads || [];
      if (res.reason) { notice("corrNotice", res.reason, "warn"); }
    } catch (e) {
      hide($("corrLoading"));
      if (e.status === 401) { showLogin(); return; }
      notice("corrNotice", e.message, "error");
      return;
    }
    hide($("corrLoading"));
    renderCorrespondence();
  }

  // UI-31 (UI_GRIDS) on Other correspondence: a search with Clear and a
  // named count.
  var corrQuery = "", corrUiReady = false;
  function corrUiSetup() {
    if (corrUiReady || !uiOn()) return;
    corrUiReady = true;
    var bar = document.createElement("div"); bar.className = "ops__controls"; bar.id = "corrControls";
    var box = document.createElement("input"); box.type = "search"; box.id = "corrSearch";
    box.placeholder = "Search every column"; box.setAttribute("aria-label", "Search correspondence"); box.autocomplete = "off";
    var t = null;
    box.addEventListener("input", function () { clearTimeout(t); t = setTimeout(function () { corrQuery = box.value; renderCorrespondence(); }, 200); });
    var clear = document.createElement("button"); clear.type = "button"; clear.className = "cbm-button cbm-button--secondary"; clear.textContent = "Clear";
    clear.addEventListener("click", function () { box.value = ""; corrQuery = ""; renderCorrespondence(); box.focus(); });
    var count = document.createElement("p"); count.id = "corrCount"; count.className = "ops__count";
    bar.appendChild(box); bar.appendChild(clear);
    var intro = document.querySelector(".ops__corr-intro");
    intro.insertAdjacentElement("afterend", bar);
    bar.insertAdjacentElement("afterend", count);
  }

  function renderCorrespondence() {
    var body = $("corrBody"); body.innerHTML = "";
    corrUiSetup();
    if (!corrThreads.length) { show($("corrEmpty")); hide($("corrTable")); if ($("corrCount")) $("corrCount").textContent = ""; return; }
    hide($("corrEmpty")); show($("corrTable"));
    corrThreads.forEach(function (t) {
      var tr = document.createElement("tr");
      tr.className = "ops__row"; tr.tabIndex = 0; tr.setAttribute("role", "button");

      var c0 = document.createElement("td");
      if (t.awaitingReply) {
        var chip = document.createElement("span");
        chip.className = "ops__chip ops__chip--owed"; chip.textContent = "Reply owed";
        c0.appendChild(chip);
      }
      var c1 = document.createElement("td");
      c1.textContent = CBMConversation.partyName(t.withName || t.withAddress);
      var c2 = document.createElement("td");
      var subj = document.createElement("div"); subj.textContent = t.subject || "(no subject)";
      var snip = document.createElement("div"); snip.className = "ops__snip";
      snip.textContent = t.snippet || "";
      c2.appendChild(subj); c2.appendChild(snip);
      c2.setAttribute("data-sort", t.subject || "");   // sorts by subject, not snippet
      var c3 = document.createElement("td"); c3.className = "ops__nowrap";
      c3.textContent = fmtDate(t.lastAt);
      var at = parseTs(t.lastAt);
      c3.setAttribute("data-sort", at ? at.toISOString() : "");

      tr.appendChild(c0); tr.appendChild(c1); tr.appendChild(c2); tr.appendChild(c3);
      tr.addEventListener("click", function () { openCorrThread(t); });
      tr.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openCorrThread(t); }
      });
      body.appendChild(tr);
    });
    if (uiOn()) {
      var words = CBMGrid.queryWords(corrQuery), seen = 0, noun = "thread|threads";
      Array.prototype.slice.call(body.rows).forEach(function (tr) {
        if (words.length && !CBMGrid.rowMatches(tr, words)) { tr.remove(); return; }
        if (words.length) CBMGrid.highlightRow(tr, words);
        seen++;
      });
      $("corrCount").textContent = seen < corrThreads.length ? seen + " of " + CBMGrid.plural(corrThreads.length, noun) : CBMGrid.plural(corrThreads.length, noun);
      if (!seen) {
        var tr0 = document.createElement("tr"), td0 = document.createElement("td");
        td0.colSpan = 4; td0.textContent = "No threads match \u201c" + corrQuery.trim() + "\u201d. ";
        var cs0 = document.createElement("button"); cs0.type = "button"; cs0.className = "cbm-button cbm-button--secondary"; cs0.textContent = "Clear search";
        cs0.addEventListener("click", function () { $("corrSearch").value = ""; corrQuery = ""; renderCorrespondence(); });
        td0.appendChild(cs0); tr0.setAttribute("data-cbm-norow", ""); tr0.appendChild(td0); body.appendChild(tr0);
      }
    }
    if (!corrGrid && window.CBMGrid) {
      // In place: the grid orders these rows by their cells. No starting
      // sort — the threads open in the server's order, as before.
      corrGrid = CBMGrid.enhance($("corrTable"), { key: "ops.correspondence" });
    } else if (corrGrid) corrGrid.refresh();
  }

  async function openCorrThread(t) {
    $("corrModalTitle").textContent = t.subject || "(no subject)";
    $("corrModalBody").innerHTML = "<p class='is-muted'>Loading conversation…</p>";
    $("corrModalReply").innerHTML = "";
    show($("corrModal"));
    var msgs;
    try {
      var res = await api("/correspondence/" + encodeURIComponent(t.threadId));
      msgs = res.messages || [];
    } catch (e) {
      if (e.status === 401) { closeCorrModal(); showLogin(); return; }
      $("corrModalBody").innerHTML = "";
      var p = document.createElement("p"); p.className = "form-error"; p.textContent = e.message;
      $("corrModalBody").appendChild(p); return;
    }
    var box = $("corrModalBody"); box.innerHTML = "";
    if (!msgs.length) {
      box.innerHTML = "<p class='is-muted'>No readable messages in this conversation.</p>";
    } else {
      msgs.forEach(function (m) { box.appendChild(msgCard(m, true)); });
    }
    // Reply: send as the shared identity, staying on this Gmail thread. The
    // newest message (msgs[0]) carries the threading fields; reply TO the last
    // party who isn't us.
    if (config && config.commsEnabled && window.CBMQuickMail) {
      var last = msgs.length ? msgs[0] : null;
      var replyBtn = document.createElement("button");
      replyBtn.type = "button"; replyBtn.className = "small-btn";
      replyBtn.textContent = "↩ Reply";
      replyBtn.addEventListener("click", function () {
        var subj = t.subject || "";
        if (subj && !/^re:/i.test(subj)) subj = "Re: " + subj;
        CBMQuickMail.composeIfEnabled(t.withAddress, {
          subject: subj,
          reply: last ? {
            threadId: last.threadId || t.threadId,
            inReplyTo: last.rfcMessageId || "",
            references: last.references || "",
          } : { threadId: t.threadId },
        });
      });
      $("corrModalReply").appendChild(replyBtn);
    }
  }

  function closeCorrModal() { hide($("corrModal")); }

  // --- boot -----------------------------------------------------------------
  (function () {
    var intake = $("intakeFilter");
    if (intake) {
      intake.innerHTML = "";
      intake.appendChild(new Option("All intake statuses", ""));
      INTAKE_LABELS.forEach(function (l) { intake.appendChild(new Option(l, l)); });
    }
    var resp = $("responseFilter");
    if (resp) {
      resp.innerHTML = "";
      resp.appendChild(new Option("All response statuses", ""));
      resp.appendChild(new Option("Open (not closed)", "open"));
      RESPONSE_LABELS.forEach(function (l) { resp.appendChild(new Option(l, l)); });
    }
  })();
  fillSelect($("formFilter"), FORMS, "All forms");
  // Show the selects the state they actually boot with — the response filter
  // starts on "Open (not closed)", so the control has to say so.
  syncFilterSelects();
  (async function init() {
    try {
      config = await api("/session");
      closeReasons = config.closeReasons || [];
      $("whoName").textContent = config.name || config.userName;
      show($("userCorner"));
      if (corrAvailable()) show($("corrBtn"));
      hide($("msgView")); show($("dashView"));
      await loadData();
      // Deep link: alert emails (and any other pointer at one submission) link
      // to ?submission=<id>, which opens that submission's detail directly.
      // openDetail fetches by id, so it works even when the row is filtered
      // out of the grid — a closed one, say, under the default Open filter.
      var deepLink = new URLSearchParams(location.search).get("submission");
      if (deepLink) openDetail(deepLink);
    } catch (e) { bootFail(e); }
  })();
})();
