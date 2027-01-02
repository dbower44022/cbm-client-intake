/* Session Management — one frontend, three domains. The domain (and API base)
   is the first segment of this page's own URL (/mentorsessions, /partnersessions,
   /sponsorsessions), so the same files serve all three routes. */
(function () {
  "use strict";

  // "/mentorsessions/..." -> API base "/mentorsessions/api".
  // "/mentorsessions/record/<id>" = the dedicated RECORD PAGE: boots straight
  // into that record — no list is loaded and there is no back-to-list.
  var _segs = location.pathname.split("/");
  var SLUG = (_segs[1] || "").toLowerCase();
  var API = "/" + SLUG + "/api";
  var RECORD_ID = _segs[2] === "record" ? decodeURIComponent(_segs[3] || "") : null;

  var config = null;        // from /session (title, columns, parentLabel, …)
  var fieldSpec = [];       // CSession editable-field spec
  var fieldOptions = {};    // {fieldName: [options]}
  var fieldRequired = [];   // field names the CRM marks required (e.g. dateStart)
  var defaultMeetingLink = ""; // acting user's Zoom PMI link ("" = Meet default)
  var records = [];         // owned parents (grid)
  var mineState = "";       // how the server answered which rows are the person's own (#154)
  var currentDetail = null; // the open parent detail (has contacts/sessions)
  var currentSession = null;// the session being edited (null attendees only for new)
  var editorSnapshot = {};  // {field: JSON of value at render} — save diffs against this
  // Duplicate-save protection. saveSession has THREE entry points (the Save
  // button, the unsaved-changes dialog's "Save changes", and the calendar
  // prompt's two buttons) and only the button could be disabled — so a save
  // in flight could be fired again from the other two, creating a second
  // identical session (it happened: 3 on one engagement, 2026-07-17). The flag
  // guards saveSession itself, so it covers every entry point; the token makes
  // the CREATE idempotent server-side for retries the flag can't see (lost
  // response, reload, second tab). One token per open new-session editor.
  var savingSession = false;
  var editorCreateToken = null;
  var confirmOnSave = null, confirmOnDiscard = null;  // unsaved-changes dialog callbacks
  var confirmOnCancel = null;  // what the way back does besides closing (#167)
  var currentDetails = null;// Details tab payload for the open record (lazy-loaded)
  var detailsSnapshot = {}; // editKey -> {field: JSON of value at edit-render}
  var detailsEditSet = {};  // editKey ("parent"/"orgN"/"cN"/"bN") -> true when editing
  var detailsAdd = null;    // open add-contact flow: "client-menu"|"client-existing"|"client-new"|"cbm-menu"|"cbm-pick"
  var detailsDraftApply = {}; // editKey -> draft values to merge into the next form build (Restore)

  // --- Edit-draft protection (Doug's 2026-07-19 ruling: typed work must
  // survive accidents — crash, tab close, session expiry). Dirty edit-form
  // fields autosave to localStorage (7-day expiry) and are offered back when
  // the form reopens; a successful save (or a confirmed discard) clears the
  // draft. Same pattern as the compose dialogs (v0.88.0). ---
  // NOTE: names must not collide with the COMPOSE draft helpers
  // (draftKey/loadDraft/storeDraft/clearDraft, the v0.88.0 email-draft
  // persistence further down this file) — in one shared scope the later
  // function declaration silently wins, which mis-keyed these drafts once.
  var EDIT_DRAFT_TTL_MS = 7 * 24 * 3600 * 1000;
  function editDraftKey(entity, id, part) {
    return "cbmEditDraft:" + SLUG + ":" + entity + ":" + id + (part ? ":" + part : "");
  }
  function saveEditDraft(key, values) {
    try { localStorage.setItem(key, JSON.stringify({ t: Date.now(), v: values })); } catch (_) {}
  }
  function readEditDraft(key) {
    try {
      var d = JSON.parse(localStorage.getItem(key));
      if (!d || Date.now() - d.t > EDIT_DRAFT_TTL_MS) return null;
      return d.v;
    } catch (_) { return null; }
  }
  function clearEditDraft(key) { try { localStorage.removeItem(key); } catch (_) {} }

  // Warn before leaving the page with unsaved edits (the .sxf__dirty marks
  // the live diff scan maintains, the Overview notes editor's own flag, and
  // an open session editor with changes).
  var overallNotesDirty = false;
  window.addEventListener("beforeunload", function (e) {
    var ev = document.getElementById("editorView");
    if (document.querySelector(".sxf__dirty") || overallNotesDirty ||
        (ev && !ev.hidden && editorHasUnsavedChanges())) {
      e.preventDefault(); e.returnValue = "";
    }
  });
  var currentViewSessions = []; // ordered session rows for the read-only view's prev/next
  var currentViewIndex = -1;    // position within currentViewSessions
  var senderMailbox;        // the user's own From address (/api/mailbox); undefined = not fetched yet
  var senderSignature;      // their EspoCRM Preferences signature (rides /api/mailbox)
  var composeGuard = null;  // open compose dialog's close-guard: {dirty(), discard(), send(), backConvId}
  var commTrapEl = null;    // focus-trap root while the comm modal is open
  var recordUnread = {};        // id -> {unread:N, awaiting:bool} (async, §4.2)
  var anyUnread = false;        // the list's Mail filter is offered only while a record has unread mail
  var docArchived = false;      // Documents: Include archived, in the toolbar's Options
  var attNames = false;         // Who attended: Show names, in the toolbar's Options

  function $(id) { return document.getElementById(id); }
  function show(el) { el.hidden = false; }
  function hide(el) { el.hidden = true; }

  // A request that hangs forever is what made a save look like it had failed
  // (no spinner, no end, nothing to cancel) — the user then saved again and
  // again. Generous, because a real save can legitimately take a while: a big
  // notes body, the CRM write, the calendar hook. Long enough that a normal
  // save never trips it; short enough that a dead request ends in a readable
  // message instead of silence.
  var API_TIMEOUT_MS = 60000;

  async function api(path, opts) {
    opts = opts || {};
    opts.headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
    opts.credentials = "same-origin";
    var ctl = window.AbortController ? new AbortController() : null;
    var timedOut = false;
    var timer = null;
    if (ctl && !opts.signal) {
      opts.signal = ctl.signal;
      timer = setTimeout(function () { timedOut = true; ctl.abort(); }, API_TIMEOUT_MS);
    }
    var resp;
    try {
      resp = await fetch(API + path, opts);
    } catch (e) {
      if (timedOut) {
        // Deliberately says a retry is safe: session creates carry an
        // idempotency token (v0.112.0), so saving again after a timeout
        // returns the session already created rather than duplicating it.
        var t = new Error(
          "The server is taking too long to respond. Nothing you typed has been "
          + "lost. Refresh the record to see whether it saved — and if it didn't, "
          + "saving again is safe (it won't create a duplicate)."
        );
        t.status = 0;
        t.timeout = true;
        throw t;
      }
      throw e;
    } finally {
      if (timer) clearTimeout(timer);
    }
    var data = null;
    try { data = await resp.json(); } catch (e) {}
    if (!resp.ok) {
      var msg = (data && data.detail) || ("Request failed (" + resp.status + ")");
      var err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
      err.status = resp.status;
      // A refusal that carries more than words (a calendar entry's code,
      // #178) keeps it here; the message above is as it always was.
      if (msg && typeof msg === "object") err.detail = msg;
      throw err;
    }
    return data;
  }

  // --- views ---
  function showLogin() { location.href = "/?next=" + encodeURIComponent("/" + SLUG + "/"); }
  function showMessage(text) { hideAll(); $("msgText").textContent = text; show($("msgView")); }
  function bootFail(e) {
    if (e && e.status === 401) { showLogin(); return; }
    if (e && e.status === 403) { showMessage(e.message); return; }
    showMessage("The server isn't responding right now. Please try again in a moment.");
  }
  function hideAll() { uiEditorClose(); hide($("msgView")); hide($("blockedView")); hide($("listView")); hide($("detailView")); hide($("editorView")); hide($("sessionView")); }
  function showList() { hideAll(); show($("listView")); }
  function showBlocked() { hideAll(); show($("blockedView")); }
  function showDetail() { hideAll(); show($("detailView")); }
  function showEditor() { hideAll(); show($("editorView")); if (uiOn()) uiEditorOpen(); }
  // UI-10, UI-25, UI-28 (UI_SESSIONS): a new or changed session opens in a
  // pop-up over the record, never in place of it. The editor itself moves
  // into the pop-up, so its tabs, checks, draft and save are unchanged; the
  // pop-up's Save session presses the editor's own, and Cancel goes through
  // the editor's own "Unsaved changes" question.
  var uiEditorDlg = null, uiEditorHome = null;
  // Escape on an open drop-down closes the drop-down only (#140, fault 5 of
  // the live check, 12-17-26). The browser draws a list's choices itself and
  // tells the page nothing while they are open, and Chrome also passes that
  // Escape to the pop-up as a Cancel; so the page notes a list it saw
  // opened (a press on it, or the keys that open it) and forgets it once a
  // choice is made or the focus leaves. A Cancel that comes while such a
  // list still has the focus is that Escape: it is spent on the list.
  var uiOpenList = null;
  ["mousedown", "keydown", "change", "input", "blur"].forEach(function (type) {
    document.addEventListener(type, function (ev) {
      var t = ev.target;
      if (!t || t.tagName !== "SELECT" || !t.closest || !t.closest("#editorView")) return;
      if (type === "mousedown") { uiOpenList = uiOpenList === t ? null : t; return; }
      if (type === "keydown") {
        var opens = ev.key === " " || ev.key === "F4" || (ev.altKey && (ev.key === "ArrowDown" || ev.key === "ArrowUp"));
        if (opens) uiOpenList = t;
        else if (ev.key === "Enter" || ev.key === "Tab") uiOpenList = null;
        return;
      }
      if (uiOpenList === t) uiOpenList = null;
    }, true);
  });
  function uiSelectEscape() {
    var t = uiOpenList;
    uiOpenList = null;
    return !!(t && document.activeElement === t);
  }
  function uiEditorOpen() {
    if (uiEditorDlg) return;
    var v = $("editorView");
    uiEditorHome = document.createComment("editor");
    v.parentNode.insertBefore(uiEditorHome, v);
    show($("detailView"));   // the record stays behind the pop-up
    uiEditorDlg = window.CBMDialog.open({
      title: ($("editorTitle").textContent || "Session").trim(), body: v, size: "large", close: "Cancel",
      actions: [{ label: "Save session", main: true, keepOpen: true, run: function () { $("saveSessionBtn").click(); return false; } }],
      onCloseRequest: function () { if (!uiSelectEscape()) leaveEditor(); },
      onClose: function () {
        uiEditorDlg = null;
        if (uiEditorHome && uiEditorHome.parentNode) { uiEditorHome.parentNode.insertBefore(v, uiEditorHome); uiEditorHome.remove(); }
        uiEditorHome = null;
        hide(v);
      },
    });
    v.classList.add("ui-editorview");
  }
  function uiEditorClose() { if (uiEditorDlg) { var h = uiEditorDlg; uiEditorDlg = null; h.close(); } }
  function showSessionView() { hideAll(); show($("sessionView")); if (typeof uiNameBack === "function") uiNameBack(); }

  // --- The UI standards, converted (UI_SESSIONS; page audit, phase 6) -----
  function uiOn() { return document.body.classList.contains("cbm-ui-sessions") && !!window.CBMDialog; }
  // A confirmation is a pop-up naming what will happen (UI-10, UI-18), never
  // a button that changes its words and waits for a second click.
  function uiConfirm(text, confirmLabel, danger) {
    return window.CBMDialog.confirm({ title: "Please confirm", text: text, confirm: confirmLabel, danger: !!danger });
  }
  // The button the member last pressed, for a success shown on it (UI-18).
  var uiPressed = null;
  document.addEventListener("click", function (ev) {
    var b = ev.target && ev.target.closest ? ev.target.closest("button") : null;
    if (b && !b.closest(".cbm-dlg")) uiPressed = b;
  }, true);
  // Dates in one style (UI-32), through the shared formatter.
  function uiDate(v) { return window.CBMFormat ? CBMFormat.date(String(v).slice(0, 10)) : String(v).slice(0, 10); }
  function uiDateTime(v) { return window.CBMFormat ? CBMFormat.dateTime(v) : String(v); }

  // A button the member can see now (in the page, drawn, not hidden).
  function uiVisible(b) { return !!(b && document.contains(b) && b.getClientRects().length); }
  // Where a success shows when the pressed button has gone from view (the
  // editor's pop-up closed and the record was drawn again): the region's
  // own lasting button.
  var NOTICE_STANDIN = { detailNotice: "newSessionBtn", viewNotice: "viewEditBtn", editorNotice: "saveSessionBtn" };
  // words: the short outcome for the button (UI-18), such as "Invitation
  // sent"; without it a short text is shown as it is, a long one as "Done".
  function notice(elId, text, kind, words) {
    var n = $(elId);
    // UI-18: a failure or a warning opens a pop-up; a success shows on the
    // button that was pressed. The page's line stays hidden.
    if (uiOn()) {
      hide(n);
      if (kind === "error" || kind === "warn") {
        // A message about a window that is open is said in that window's own
        // foot, never in a second pop-up: that one opened out of sight behind
        // the window and was read only after it closed (#168).
        var win = n.closest(".sx__modal");
        if (win && !win.hidden) {
          n.textContent = text;
          n.className = "sx__notice sx__footnote " + (kind === "error" ? "is-error" : "is-warn");
          show(n);
          return;
        }
        window.CBMDialog.message({ title: kind === "error" ? "That did not work" : "Please check", text: String(text) });
        return;
      }
      var target = uiVisible(uiPressed) ? uiPressed : $(NOTICE_STANDIN[elId] || "");
      if (uiVisible(target)) {
        var short = String(text).replace(/[.!]$/, "");
        window.CBMDialog.done(target, words || (short.length <= 22 ? short : "Done"));
      }
      return;
    }
    n.textContent = text;
    n.className = "sx__notice " + (n.closest(".sx__modal") ? "sx__footnote " : "") +
      (kind === "error" ? "is-error" : kind === "warn" ? "is-warn" : "is-success");
    show(n); n.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  $("logoutBtn").addEventListener("click", async function () {
    try { await api("/logout", { method: "POST" }); } catch (e) {}
    location.href = "/";
  });
  $("refreshBtn").addEventListener("click", function () { loadRecords(); });
  $("newSessionBtn").addEventListener("click", function () { openEditor(null); });
  $("editorBackBtn").addEventListener("click", function () { leaveEditor(); });
  // Session-editor draft autosave: any interaction inside the editor view
  // (typing, checking attendees, rich-text toolbar clicks) debounces a stash.
  ["input", "change", "keyup", "click"].forEach(function (ev) {
    $("editorView").addEventListener(ev, function () {
      clearTimeout(sessionStashTimer);
      sessionStashTimer = setTimeout(stashSessionDraft, 300);
    });
  });
  $("saveSessionBtn").addEventListener("click", function () { saveSession(); });
  $("inviteOtherBtn").addEventListener("click", function () { invOpenInviteOther(); });
  // Read-only session view.
  $("viewBackBtn").addEventListener("click", function () { showDetail(); });
  // "← Back to Brightline Bakehouse — Mentoring" (UI-30: Back names where it returns).
  function uiNameBack() {
    if (uiOn() && currentDetail) $("viewBackBtn").textContent = "\u2190 Back to " + (currentDetail.name || "the record");
  }
  $("viewPrevBtn").addEventListener("click", function () { stepSessionView(-1); });
  $("viewNextBtn").addEventListener("click", function () { stepSessionView(1); });
  $("viewEditBtn").addEventListener("click", function () {
    var s = currentViewSessions[currentViewIndex]; if (s) openEditor(s.id);
  });
  document.addEventListener("keydown", function (e) {
    if ($("sessionView").hidden) return;
    if (e.key === "ArrowLeft") { stepSessionView(-1); } else if (e.key === "ArrowRight") { stepSessionView(1); }
  });

  // Detail tabs are built from the domain config (see buildDetailTabs, called
  // once config loads).
  // Details tab uses per-panel Edit/Save/Cancel, wired per panel in renderDetails.
  // Pop-up detail modal.
  $("peekClose").addEventListener("click", closePeek);
  $("peekCopy").addEventListener("click", function () {
    if (!peekCopyText) return;
    var btn = $("peekCopy");
    var done = function () { btn.textContent = "✓ Copied"; setTimeout(function () { btn.textContent = "⧉ Copy"; }, 1500); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(peekCopyText).then(done, function () { fallbackCopy(peekCopyText); done(); });
    } else { fallbackCopy(peekCopyText); done(); }
  });
  $("peekBackdrop").addEventListener("click", closePeek);
  // Communications: compose + view/reply modal.
  $("composeBtn").addEventListener("click", function () { composeMessage(null); });
  $("addEmailsBtn").addEventListener("click", function () { addEmailsDialog(); });
  $("commModalClose").addEventListener("click", requestCloseComm);
  $("commBackdrop").addEventListener("click", requestCloseComm);
  // Unsaved-changes confirm dialog (leaving the session editor).
  $("confirmSave").addEventListener("click", function () { hide($("confirmModal")); if (confirmOnSave) confirmOnSave(); });
  $("confirmDiscard").addEventListener("click", function () { hide($("confirmModal")); if (confirmOnDiscard) confirmOnDiscard(); });
  $("confirmCancel").addEventListener("click", function () { cancelConfirm(); });
  $("confirmBackdrop").addEventListener("click", function () { cancelConfirm(); });
  // Calendar-invite prompt before saving a new Scheduled session.
  $("gcalCreate").addEventListener("click", function () { hide($("gcalModal")); saveSession("create"); });
  $("gcalSkip").addEventListener("click", function () { hide($("gcalModal")); saveSession("skip"); });
  $("gcalCancel").addEventListener("click", function () { hide($("gcalModal")); });
  $("gcalBackdrop").addEventListener("click", function () { hide($("gcalModal")); });
  document.addEventListener("keydown", function (e) {
    // Ctrl/Cmd+Enter sends from anywhere inside an open compose dialog.
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter" &&
        !$("commModal").hidden && composeGuard && composeGuard.send) {
      e.preventDefault(); composeGuard.send(); return;
    }
    // Keep keyboard focus inside the comm modal while it's open (focus trap).
    if (e.key === "Tab" && commTrapEl && $("confirmModal").hidden) {
      var focusables = commTrapEl.querySelectorAll(
        "button, [href], input, select, textarea, [contenteditable=true], [tabindex]:not([tabindex='-1'])"
      );
      var list = Array.prototype.filter.call(focusables, function (el) {
        return !el.hidden && el.offsetParent !== null && !el.disabled;
      });
      if (list.length) {
        var first = list[0], last = list[list.length - 1];
        if (e.shiftKey && (document.activeElement === first || !commTrapEl.contains(document.activeElement))) {
          e.preventDefault(); last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault(); first.focus();
        } else if (!commTrapEl.contains(document.activeElement)) {
          e.preventDefault(); first.focus();
        }
      }
    }
    if (e.key !== "Escape") return;
    if (!$("confirmModal").hidden) { cancelConfirm(); }  // Escape = keep editing
    else if (!$("gcalModal").hidden) { hide($("gcalModal")); }
    else if (!$("commModal").hidden) requestCloseComm();
    else if (!$("peekModal").hidden) closePeek();
    else if ($("evlModal") && !$("evlModal").hidden) closeEvl();
  });

  // Build the detail tab bar from config.detailTabs. Built-in keys (overview/
  // contacts/sessions) map to the static panels in index.html; a tab flagged
  // placeholder gets a generated "coming soon" panel.
  function buildDetailTabs() {
    var nav = $("detailTabs"); nav.innerHTML = "";
    var tabs = (config && config.detailTabs) || [
      { key: "overview", label: "Overview" },
      { key: "contacts", label: "Contacts" },
      { key: "sessions", label: "Sessions" },
    ];
    if (uiOn()) tabs = uiTabOrder(tabs);
    tabs.forEach(function (t, i) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "sx__tab" + (i === 0 ? " is-active" : "");
      b.dataset.dtab = t.key; b.setAttribute("role", "tab"); b.textContent = t.label;
      b.addEventListener("click", function () { activateDetailTab(t.key); });
      nav.appendChild(b);
      if (t.placeholder) ensurePlaceholderPanel(t);
      if (t.key === "history") ensureHistoryPanel();
    });
    if (uiOn()) uiTabsMore(nav);
  }

  // UI-36 and Doug's ruling on audit question 8, overturned 12-11-26: the
  // record opens on Overview, its own tab, which shows as much as it can
  // with no clicking; Details second, the page for editing; then the
  // record's own work tabs; then Contacts, Documents, Communications and
  // Analytics; History last.
  var UI_TAB_ORDER = ["overview", "details", "sessions", "evaluations", "feedback", "resources", "referredClients",
    "contributions", "grants", "events", "sponsoredEvents", "sponsoredCampaigns",
    "contacts", "documents", "communications", "analytics", "history"];
  function uiTabOrder(tabs) {
    var keep = tabs.slice();
    return keep.map(function (t, i) { return { t: t, i: i }; }).sort(function (a, b) {
      var x = UI_TAB_ORDER.indexOf(a.t.key), y = UI_TAB_ORDER.indexOf(b.t.key);
      if (x < 0) x = 10.5; if (y < 0) y = 10.5;   // an unknown work tab sits before Contacts
      return x - y || a.i - b.i;
    }).map(function (o) { return o.t; });
  }
  // A tab shows its count where a count means something (UI-36).
  function uiTabCount(key, n) {
    var b = document.querySelector('#detailTabs [data-dtab="' + key + '"]');
    if (!b) return;
    if (!b.dataset.label) b.dataset.label = b.textContent;
    b.textContent = b.dataset.label + (n ? " " + n : "");
  }

  function ensurePlaceholderPanel(t) {
    if (document.querySelector('[data-dpanel="' + t.key + '"]')) return;
    var div = document.createElement("div");
    div.className = "sx__dpanel"; div.dataset.dpanel = t.key; div.hidden = true;
    var box = document.createElement("div"); box.className = "sx__placeholder";
    var h = document.createElement("h3"); h.textContent = t.label;
    var p = document.createElement("p"); p.className = "sx__muted";
    p.textContent = "This section is coming soon.";
    box.appendChild(h); box.appendChild(p); div.appendChild(box);
    $("detailView").appendChild(div);
  }

  function activateDetailTab(tab) {
    Array.prototype.forEach.call($("detailTabs").children, function (b) {
      var on = b.dataset.dtab === tab;
      b.classList.toggle("is-active", on); b.setAttribute("aria-selected", on);
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-dpanel]"), function (p) {
      p.hidden = p.dataset.dpanel !== tab;
    });
    if (uiOn()) { $("detailTabs").dataset.open = tab; uiTabsFit(); }
    // The open tab is part of the page's address (UI-36), so a reload, Back
    // or a link lands on it.
    if (uiOn() && RECORD_ID) {
      try {
        var q = new URLSearchParams(location.search);
        if (tab === "overview") q.delete("tab"); else q.set("tab", tab);
        var s = q.toString();
        history.replaceState(history.state, "", location.pathname + (s ? "?" + s : "") + location.hash);
      } catch (e) { /* the address stays as it was */ }
    }
    if (tab === "details") ensureDetails();
    if (tab === "contributions") renderContributions();
    if (tab === "grants") renderGrants();
    if (tab === "referredClients") renderReferredClients();
    if (tab === "events") renderEvents();
    if (tab === "evaluations") renderEvaluations(true);  // always fresh: statuses move as the client answers
    if (tab === "feedback") renderFeedback();
    if (tab === "resources") renderResources();
    if (tab === "sponsoredEvents") renderSponsoredEvents();
    if (tab === "sponsoredCampaigns") renderSponsoredCampaigns();
    if (tab === "communications") renderComms();
    if (tab === "documents") renderDocuments();
    if (tab === "analytics") renderAnalytics();
    if (tab === "history") renderHistory();
  }

  // The History tab (partner and funder only; mentor login integrity step
  // 5b). The server refuses it for Client Management as well.
  var historyPanel = null;
  function ensureHistoryPanel() {
    if (document.querySelector('[data-dpanel="history"]') || !window.CBMHistory) return;
    var div = document.createElement("div");
    div.className = "sx__dpanel"; div.dataset.dpanel = "history"; div.hidden = true;
    $("detailView").appendChild(div);
    historyPanel = CBMHistory.mount(div, { key: (config && config.domain || "sessions") + ".history",
      emptyText: "No changes recorded for this " + ((config && config.parentLabel) || "record").toLowerCase() + " yet." });
  }
  function renderHistory() {
    if (!historyPanel || !currentDetail) return;
    historyPanel.load(API + "/records/" + encodeURIComponent(currentDetail.id) + "/history", true);
  }

  // Draggable splitters on the Overview grid: the facts rail (--ov-left, wider
  // = more room for the mentoring need) and, where the Discussion pane exists,
  // the notes/Discussion boundary (--ov-right, measured from the grid's RIGHT
  // edge). Both clamped to sane bounds and keyboard-adjustable.
  (function setupSplitters() {
    var grid = $("ovGrid");
    if (!grid) return;

    function setup(sp, cssVar, fromRight, fallback) {
      if (!sp) return;
      var dragging = false;
      function clamped(clientX) {
        var rect = grid.getBoundingClientRect();
        var raw = fromRight ? rect.right - clientX : clientX - rect.left;
        var min = fromRight ? 240 : 260;
        var max = Math.max(min, rect.width * 0.72);
        return Math.min(max, Math.max(min, raw));
      }
      function onMove(e) {
        if (!dragging) return;
        grid.style.setProperty(cssVar, clamped(e.clientX) + "px");
        e.preventDefault();
      }
      function stop() { dragging = false; document.body.classList.remove("sx--resizing"); }
      sp.addEventListener("pointerdown", function (e) {
        dragging = true; document.body.classList.add("sx--resizing"); e.preventDefault();
      });
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", stop);
      window.addEventListener("pointercancel", stop);
      sp.addEventListener("keydown", function (e) {
        var cur = parseInt(getComputedStyle(grid).getPropertyValue(cssVar), 10) || fallback;
        // Arrow keys always grow/shrink the pane the handle belongs to.
        var grow = fromRight ? "ArrowLeft" : "ArrowRight";
        if (e.key === grow) { grid.style.setProperty(cssVar, (cur + 24) + "px"); e.preventDefault(); }
        else if (e.key === (fromRight ? "ArrowRight" : "ArrowLeft")) {
          grid.style.setProperty(cssVar, Math.max(fromRight ? 240 : 260, cur - 24) + "px");
          e.preventDefault();
        }
      });
    }

    setup($("ovSplitter"), "--ov-left", false, 340);
    setup($("ovSplitter2"), "--ov-right", true, 360);
  })();

  // --- boot ---
  $("blockedReloadBtn").addEventListener("click", function () { location.reload(); });

  // --- Single-tab guard (Doug 2026-07-19): the same engagement open in two
  // browser tabs invites dirty-data edits — each tab saves values that are
  // stale relative to the other. On the dedicated record page we elect ONE
  // owner tab per record via a BroadcastChannel; a second tab opening the same
  // record yields and shows the blocked view. Deterministic tiebreak on
  // (openedAt, tabId) so even simultaneous opens pick a single owner. When the
  // owner tab closes, a blocked tab reloads to take over. Degrades to "allow"
  // where BroadcastChannel is unavailable (the named-tab reuse still helps).
  function acquireRecordLock(key) {
    return new Promise(function (resolve) {
      var BC = window.BroadcastChannel;
      if (!BC) { resolve(true); return; }
      var ch;
      try { ch = new BC("cbm-record-lock"); } catch (_) { resolve(true); return; }
      var me = { openedAt: Date.now(), tabId: Math.random().toString(36).slice(2) + "-" + Date.now() };
      var decided = false, owner = true;
      function isOlder(a, b) {
        return a.openedAt < b.openedAt || (a.openedAt === b.openedAt && a.tabId < b.tabId);
      }
      ch.onmessage = function (ev) {
        var m = ev.data || {};
        if (!m || m.key !== key || m.tabId === me.tabId) return;
        if (m.type === "hello") {
          // Announce myself so the newcomer can compare against me.
          try { ch.postMessage({ type: "present", key: key, openedAt: me.openedAt, tabId: me.tabId }); } catch (_) {}
        }
        if ((m.type === "hello" || m.type === "present") && isOlder(m, me) && !decided) {
          decided = true; owner = false; resolve(false);   // an older tab owns it — I'm the duplicate
        }
        if (m.type === "bye" && m.owner && !owner) {
          location.reload();   // the owner left — reclaim by re-running the election
        }
      };
      try { ch.postMessage({ type: "hello", key: key, openedAt: me.openedAt, tabId: me.tabId }); } catch (_) {}
      window.__cbmRecordLock = ch;   // keep the channel alive (GC guard)
      window.addEventListener("pagehide", function () {
        try { ch.postMessage({ type: "bye", key: key, tabId: me.tabId, owner: owner }); } catch (_) {}
      });
      setTimeout(function () { if (!decided) { decided = true; resolve(true); } }, 350);
    });
  }

  (async function init() {
    try {
      config = await api("/session");
      $("title").textContent = config.title || "Sessions";
      $("subtitle").textContent = config.subtitle || "";
      document.title = "{{abbr}} — " + (config.title || "Sessions");
      $("whoName").textContent = config.name || config.userName;
      if (config.emptyMessage) gridEmpty("recordsTable", config.emptyMessage);
      buildDetailTabs();
      if (RECORD_ID) {
        // Single-tab guard: if this engagement is already open in another tab,
        // block this one before loading/rendering anything editable.
        var owned = await acquireRecordLock(SLUG + ":" + RECORD_ID);
        if (!owned) { showBlocked(); return; }
        // Record page: fields only (for the session editor) — the list is
        // never fetched here.
        try {
          var rf = await api("/fields");
          fieldSpec = rf.fields || []; fieldOptions = rf.options || {}; fieldRequired = rf.required || [];
          defaultMeetingLink = rf.defaultMeetingLink || "";
        } catch (e) { if (e.status === 401) { showLogin(); return; } }
        await openDetail(RECORD_ID);
      } else {
        await bootList();
      }
    } catch (e) { bootFail(e); }
  })();

  async function bootList() {
    showList();
    initQuickAdd();
    var fieldsError = null;
    try {
      var f = await api("/fields"); fieldSpec = f.fields || []; fieldOptions = f.options || {}; fieldRequired = f.required || [];
      defaultMeetingLink = f.defaultMeetingLink || "";
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      fieldsError = e.message;
    }
    await loadRecords();
    if (fieldsError) {
      notice("listNotice", "Could not load the session field definitions, so editing is unavailable. Refresh to retry. (" + fieldsError + ")", "error");
    }
  }

  // --- list ---
  async function loadRecords() {
    hide($("listNotice"));
    show($("loadingState")); gridWait("recordsTable");
    try {
      var res = await busyOver($("listView"), api("/records"));
      records = res.records || [];
      mineState = res.mineState || "";
      // The Next Session column derives ONLY from the row's real sessions:
      // soonest SCHEDULED session that is today (viewer-local) or later. The
      // stored CEngagement.nextSessionDateTime the server row carries is
      // deliberately DISCARDED (Doug's ruling 2026-07-22): staff can hand-fill
      // that field in the CRM UI, and a stale agreed-date there showed as a
      // ghost "next session" no session record supported (the Calvin Boss
      // report). Done here so column sorting works on the derived value.
      records.forEach(function (r) {
        var next = (r.upcomingSessions || []).filter(function (s) {
          return statusClass(s.status) === "scheduled" &&
            (isTodayLocal(s.dateStart) || (parseNaive(s.dateStart) || 0) >= Date.now());
        })[0];
        r.nextSession = next ? next.dateStart : "";
      });
      // Both empty states are normal, not errors, but they read differently:
      // profileFound=false means no CMentorProfile is linked to this login (an
      // administrator has to link it — say so), while an empty list on a linked
      // profile just gets the domain's plain empty message. A Refresh picks up
      // either fix (re-queried each call).
      gridEmpty("recordsTable", res.profileFound === false
        ? (config.noProfileMessage || "Your login isn't linked to a profile — ask an administrator.")
        : (config.emptyMessage || "No records found."));
      renderProfileChoice(res.profileChoice);
      renderTable();
      loadUnreadChips();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("listNotice", e.message, "error");
    } finally { hide($("loadingState")); }
  }

  // A login linked to SEVERAL mentor profiles is a data fault the person can
  // see but not fix (the server picks the Active one; the others are a mass
  // "Assigned Users" edit gone wrong). Name every profile and the one this
  // page acts as, so an administrator knows which Assigned Users to clear.
  function renderProfileChoice(choice) {
    var el = $("profileNotice");
    if (!el) return;
    if (!choice || !choice.candidates || choice.candidates.length < 2) { hide(el); return; }
    if (choice.blocked) {
      // MANAGER_PROFILE_STRICT would not guess which profile is this login's.
      el.textContent = "Your login is linked to more than one mentor profile — staff have been told.";
      show(el);
      return;
    }
    var chosen = choice.candidates.filter(function (c) { return c.id === choice.chosenId; })[0];
    var names = choice.candidates.map(function (c) {
      return c.name + (c.status ? " (" + c.status + ")" : "");
    });
    el.textContent = "Your login is linked to " + choice.candidates.length +
      " mentor profiles: " + names.join(", ") + ". This page shows " +
      (chosen ? chosen.name : "the first") + ". Ask an administrator to remove " +
      "your login from the Assigned Users of the others.";
    show(el);
  }

  // Grid unread/awaiting chips (§4.2): fetched AFTER the grid renders so a
  // slow conversation read never blocks the page. Best-effort decoration —
  // any failure just leaves the grid chip-less. Re-renders once the counts
  // arrive; the list's Mail filter is offered only while a record has unread mail.
  async function loadUnreadChips() {
    if (!commsOn() || !records.length) return;
    try {
      var res = await api("/records/unread", {
        method: "POST",
        body: JSON.stringify({ recordIds: records.map(function (r) { return r.id; }) }),
      });
      recordUnread = (res && res.records) || {};
    } catch (e) {
      recordUnread = {};   // decoration failed — no chips, no error surfaced
      return;
    }
    anyUnread = Object.keys(recordUnread).some(function (id) {
      return (recordUnread[id] || {}).unread > 0;
    });
    var bar = gridBar("recordsTable");
    if (bar) bar.refresh();
    renderTable();
  }

  // The blue "● N unread" / amber "● awaiting" chip for a record's name cell.
  function unreadChip(recId) {
    var u = recordUnread[recId];
    if (!u || (!u.unread && !u.awaiting)) return null;
    var span = document.createElement("span"); span.className = "sx__unreadchip";
    if (u.unread) {
      var b = document.createElement("span"); b.className = "sx__unreadchip-n";
      b.textContent = "● " + u.unread + " unread";
      b.title = u.unread + " unread conversation" + (u.unread === 1 ? "" : "s");
      span.appendChild(b);
    } else if (u.awaiting) {
      var a = document.createElement("span"); a.className = "sx__unreadchip-aw";
      a.textContent = "● awaiting reply";
      a.title = "The newest message is from them — a reply is owed";
      span.appendChild(a);
    }
    return span;
  }

  function columns() { return (config && config.columns) || []; }
  // All grid columns = the configured columns + the trailing date column.
  function allColumns() {
    var cols = columns().slice();
    if (config && config.dateColumn) cols.push({ key: config.dateColumn.key, label: config.dateColumn.label, date: true });
    return cols;
  }

  // Make a non-button interactive element (a sortable <th>) keyboard-operable:
  // focusable + activate on click AND Enter/Space, so sorting isn't mouse-only.
  // The <th> keeps its columnheader role (no role override).
  function onActivate(el, fn) {
    el.tabIndex = 0;
    el.addEventListener("click", fn);
    el.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fn(e); }
    });
  }

  // --- the grids' toolbars and filters (UI-31) -------------------------------
  // Every grid here is the shared grid (prds/shared-grid-plan.md § 10) under
  // the one shared toolbar and filter panel (frontend/shared/gridbar.js;
  // prds/grid-standard-plan.md, rulings GS1 to GS11). This block DECLARES each
  // grid: its memory key, its starting sort, its noun, its filters, its own
  // buttons and its own choices. The page writes no filter control, search
  // box, count, Clear, drop-down or "nothing found" line of its own, and
  // nothing sits below a grid. One declaration serves Client, Partner and
  // Funder Management alike; the memory is kept per application (SLUG).
  //
  // Every grid has all its rows in the browser. A painter orders its rows
  // with gridOrder, keeps the ones gridTest passes, draws them, and ends with
  // gridDrawn, which writes the count and shows the grid or its one line.
  // A grid is enhanced the first time it is used, so a page never asks for
  // the memory of a grid it does not show.
  var sharedGrids = {};
  var GRIDS = {};
  function declareGrid(id, spec) { GRIDS[id] = spec; }
  function gridEl(v) { return typeof v === "string" ? $(v) : v; }
  function fitGrid(id) {
    var t = $(id), spec = GRIDS[id];
    if (!t || !spec || !window.CBMGrid) return null;
    if (sharedGrids[id]) return sharedGrids[id];
    var more = { key: SLUG + "." + spec.key, sort: spec.sort || [],
                 onSort: spec.repaint ? function () { spec.repaint(); } : undefined };
    if (spec.bar) {
      var bar = Object.assign({ search: false }, spec.bar);
      bar.host = gridEl(bar.host) || undefined;
      bar.actions = [].concat(bar.actions || []).map(gridEl).filter(Boolean);
      if (!bar.onChange && spec.repaint) bar.onChange = function () { spec.repaint(); };
      spec.live = more.toolbar = bar;
    }
    var g = sharedGrids[id] = CBMGrid.enhance(t, more);
    // The member's remembered filters arrive after the first paint.
    if (g.bar && spec.repaint && (spec.bar.filters || []).length) g.bar.ready.then(function () { spec.repaint(); });
    return g;
  }
  function gridBar(id) { var g = fitGrid(id); return (g && g.bar) || null; }
  function gridOrder(id, list, val) {
    var g = fitGrid(id), keys = g ? g.keys() : [];
    if (!keys.length) return list;
    return CBMGrid.sortBy(list, keys, function (r, col) {
      var v = val(r, col);
      return v === "" || v === undefined ? null : v;
    });
  }
  // A spinner over a grid's panel (or any element) while it waits on the server.
  function busyOver(el, promise) {
    if (typeof el === "string") { var t = $(el); el = t && t.parentElement; }
    return window.CBMBusy && CBMBusy.loading && el ? CBMBusy.loading(el, promise) : promise;
  }
  function gridRefresh(id) { var g = fitGrid(id); if (g) g.refresh(); }
  // Does this data row pass the grid's filters? (The search reads the rows
  // as drawn, in gridDrawn.)
  function gridTest(id, row) { var b = gridBar(id); return b ? b.test(row) : true; }
  // The line a grid shows in its own place when it holds no rows (UI-29).
  function gridEmpty(id, text) {
    var spec = GRIDS[id];
    if (!spec || !spec.bar) return;
    spec.bar.empty = text;
    if (spec.live) spec.live.empty = text;
  }
  function gridParts(id) {
    var t = $(id), g = sharedGrids[id], out = [];
    if (g && g.bar) {
      out.push(g.bar.el, g.bar.panel);
      var none = t.nextElementSibling;
      if (none && none.classList.contains("cbm-bar__none")) out.push(none);
    }
    return out;
  }
  // The rows are drawn: the count, the search over what the grid shows, and
  // the grid or its one line. total is the whole list before any filter.
  function gridDrawn(id, total) {
    var t = $(id), b = gridBar(id);
    if (!t) return;
    var body = t.tBodies[0];
    gridRefresh(id);
    if (!b) { t.hidden = !body.rows.length; return; }
    b.el.hidden = false;
    var shown = GRIDS[id].live.search === false ? body.rows.length : b.prune(body);
    b.drawn({ shown: shown, total: total == null ? shown : total, tbody: body });
  }
  // While a grid waits on the server, or its load failed: its rows and its
  // one line step aside; the toolbar, with the page's own buttons, stays.
  function gridWait(id) {
    var t = $(id), b = GRIDS[id] && GRIDS[id].late && !sharedGrids[id] ? null : gridBar(id);
    if (!t) return;
    t.hidden = true;
    gridParts(id).forEach(function (el) { if (!b || el !== b.el) el.hidden = true; });
    if (b) { b.el.hidden = false; b.close(); var l = b.el.querySelector(".cbm-bar__label"); if (l) l.textContent = ""; }
  }
  // A grid whose feature is not available here: nothing of it shows.
  function gridOff(id) {
    var t = $(id);
    if (!t) return;
    t.hidden = true;
    if (sharedGrids[id] && sharedGrids[id].bar) sharedGrids[id].bar.close();
    gridParts(id).forEach(function (el) { el.hidden = true; });
  }

  function gridNoun() {
    return SLUG === "partnersessions" ? "partner|partners"
      : SLUG === "sponsorsessions" ? "funder|funders" : "engagement|engagements";
  }
  // The statuses the rows hold, for a Status filter whose choices follow them.
  function gridStatuses(rows, key) {
    var seen = {}, vals = [];
    (rows || []).forEach(function (r) { var v = key && r[key]; if (v && !seen[v]) { seen[v] = 1; vals.push(v); } });
    return vals.sort();
  }

  // Why "My partners" / "My funders" shows no row, in words; "" when the
  // person does manage some and another filter or the search hides them.
  function mineNone() {
    var many = gridNoun().split("|")[1];
    if (mineState === "noProfile") return "Your sign-in is not linked to a member profile, so none of these " + many +
      " can be shown as yours. Ask a staff administrator to link it.";
    if (mineState === "several") return "Your sign-in is linked to more than one member profile, so the page cannot tell which " +
      many + " are yours. Ask a staff administrator to correct it.";
    if (mineState !== "ok") return "The CRM did not say which " + many + " are yours. Choose Refresh to try again.";
    if (records.some(function (r) { return r.mine; })) return "";
    return "You do not manage any of these " + many + ". This choice shows the " + many + " that name you as " +
      config.mine.managerLabel + " or as an additional manager.";
  }

  // The record list. Status takes several values and follows the statuses
  // the list holds; Mail is offered only while a record has unread mail.
  // Status is declared by `field`, never by a test of its own: the shared
  // toolbar then compares the value itself and offers "Not set" while a
  // record's status is blank (#137, ruling FC4), also when every one is.
  declareGrid("recordsTable", { key: "records", late: true, repaint: function () { renderTable(); }, bar: {
    host: "recordsBar", actions: "recordsActions", noun: gridNoun(), search: true,
    filters: [
      { key: "status", label: "Status", kind: "several",
        options: function () { return gridStatuses(records, config && config.statusKey); },
        when: function () { return !!(config && config.statusKey); },
        field: function (r) { return r[config && config.statusKey]; } },
      // The person's own records, as the manager or an additional manager
      // (#154). The server marks the rows; Client Management has no such
      // filter, because its list is the mentor's own already.
      { key: "manager", label: "Manager", kind: "one", why: "one-choice",
        options: function () { return config && config.mine ? [{ value: "mine", label: config.mine.label }] : []; },
        when: function () { return !!(config && config.mine); },
        test: function (r) { return !!r.mine; },
        none: function () { return mineNone(); } },
      // One choice only, so it keeps one value (#139): a single tick box
      // could never filter, because every box ticked is no filter.
      { key: "mail", label: "Mail", kind: "one", why: "one-choice", options: [{ value: "unread", label: "Unread only" }],
        when: function () { return anyUnread; },
        test: function (r) { return (recordUnread[r.id] || {}).unread > 0; } },
    ],
  } });

  // On a record. None of these has a filter: the count, the page's own
  // buttons and Options.
  declareGrid("sessionsTable", { key: "sessions", repaint: function () { if (currentDetail) renderSessions(currentDetail); },
    bar: { noun: "session|sessions", empty: "No sessions recorded yet." } });
  declareGrid("inboxTable", { key: "conversations", late: true, repaint: function () { renderConversationRows(convRows); },
    bar: { noun: "conversation|conversations", actions: ["addEmailsBtn", "composeBtn"],
           empty: "No email conversations found for this record yet." } });
  declareGrid("evlTable", { key: "evaluations", repaint: function () { paintEvl(); },
    sort: [{ col: "round", dir: "desc" }, { col: "area", dir: "asc" }],
    bar: { noun: "evaluation|evaluations",
           empty: "No evaluation has been sent to this client yet. Send Evaluation offers one." } });
  declareGrid("evlItemsTable", { key: "actionitems", repaint: function () { paintEvlItems(); },
    sort: [{ col: "dueDate", dir: "asc" }],
    bar: { noun: "action item|action items",
           empty: "No action items yet. They are agreed when a report is released to the client." } });
  // Documents. Include archived is a choice about the list itself (DOC-07),
  // not a filter: an item of Options (GS7), which asks the server again.
  declareGrid("docsTable", { key: "documents", bar: {
    host: "docsBar", noun: "document|documents", actions: "docPickBtn",
    empty: "No documents yet. Choose Upload document to add the first one.",
    options: function () {
      return [{ label: "Include archived", ticked: docArchived,
                run: function () { docArchived = !docArchived; if (docsOn() && currentDetail) loadDocuments(); } }];
    },
  } });
  // Referred clients (partner): Status, from the statuses the rows hold, and
  // a search over every column shown.
  declareGrid("rclTable", { key: "referred", repaint: function () { paintRcl(); }, bar: {
    noun: "referred client|referred clients", search: true, empty: "No referred clients.",
    filters: [
      { key: "status", label: "Status", kind: "several", field: "status",
        options: function () { return gridStatuses(rcl.rows, "status"); } },
    ],
  } });
  // Events (client): a search.
  declareGrid("evtTable", { key: "events", repaint: function () { paintEvt(); },
    sort: [{ col: "startsAtUtc", dir: "desc" }],
    bar: { noun: "event|events", search: true,
           empty: "Nobody from this client has attended a {{abbr}} event yet." } });
  // Events (partner and funder), and who attended one of them. Show names
  // changes what the attendance grid is (a People column), so it is an item
  // of Options (GS7), never a filter.
  declareGrid("speTable", { key: "sponsoredEvents", repaint: function () { paintSpe(); },
    sort: [{ col: "startsAtUtc", dir: "desc" }],
    bar: { noun: "event|events", actions: "speAttAll",
           empty: "No {{abbr}} event is linked to this record yet. Partners and funders are added to an event in Event Administration." } });
  declareGrid("speAttTable", { key: "attendance", late: true, repaint: function () { paintAtt(); },
    sort: [{ col: "company", dir: "asc" }],
    bar: { noun: "company|companies", actions: ["speAttCopy", "speAttCsv", "speAttClose"],
           empty: "Nobody was marked as attended at this event.",
           options: function () {
             return [{ label: "Show names", ticked: attNames, run: function () { attNames = !attNames; paintAtt(); } }];
           } } });
  declareGrid("spcTable", { key: "campaigns",
    bar: { noun: "campaign|campaigns",
           empty: "No campaign names this record yet. Partners and funders are named on a campaign in Marketing Management." } });
  declareGrid("ctbTable", { key: "contributions", repaint: function () { paintCtbTable(); },
    bar: { noun: "contribution|contributions", empty: "No contributions recorded." } });
  declareGrid("grtTable", { key: "grants", repaint: function () { paintGrtTable(); },
    bar: { noun: "grant|grants", empty: "No grants recorded." } });
  declareGrid("ctbPeriodTable", { key: "contributionPeriods", bar: { noun: "period|periods" } });
  declareGrid("grtDelivTable", { key: "deliverables",
    bar: { noun: "deliverable|deliverables", empty: "No deliverables on this grant yet." } });
  // A table built afresh at each paint (a record's contacts, a session's
  // attendees): the same toolbar, with the count and Options.
  function gridFresh(table, key, noun, empty) {
    if (!window.CBMGrid) return;
    var g = CBMGrid.enhance(table, { key: SLUG + "." + key, toolbar: { noun: noun, search: false, empty: empty } });
    var n = Array.prototype.filter.call(table.tBodies[0].rows, function (tr) { return !tr.classList.contains("sxd__editrow"); }).length;
    if (g.bar) g.bar.drawn({ shown: n, total: n });
  }

  // The record list's heading follows the domain's columns; it is rebuilt
  // only when they change, so the grid keeps its handles and widths.
  var recordsHeadSig = "";
  function recordSortVal(r, col) { return r[col] == null ? "" : r[col]; }

  function renderTable() {
    var cols = allColumns();
    var sig = cols.map(function (c) { return c.key + ":" + c.label; }).join("|");
    if (sig !== recordsHeadSig) {
      recordsHeadSig = sig;
      var head = $("recordsHead"); head.innerHTML = "";
      var htr = document.createElement("tr");
      cols.forEach(function (c) {
        var th = document.createElement("th"); th.scope = "col";
        th.textContent = c.label; th.setAttribute("data-col", c.key);
        htr.appendChild(th);
      });
      head.appendChild(htr);
      if (sharedGrids.recordsTable) gridRefresh("recordsTable");
      else fitGrid("recordsTable");
    }

    var rows = gridOrder("recordsTable", records.filter(function (r) { return gridTest("recordsTable", r); }), recordSortVal);
    var tb = $("recordsBody"); tb.innerHTML = "";
    var contactKey = config && config.contactKey;
    var companyKey = config && config.companyKey;
    rows.forEach(function (r) {
      var tr = document.createElement("tr");
      cols.forEach(function (c, i) {
        var td = document.createElement("td");
        if (i === 0) {
          // A real link to the record's own PAGE. A plain click opens it in a
          // STABLE per-record tab (window name), so re-clicking the same record
          // reuses that tab instead of spawning a duplicate — several DIFFERENT
          // records still open side by side. Modifier/middle clicks fall through
          // to the browser (a new tab); the record page's single-tab guard then
          // blocks that duplicate.
          var link = document.createElement("a");
          link.className = "sx__link";
          link.href = "/" + SLUG + "/record/" + encodeURIComponent(r.id);
          link.textContent = r[c.key] || "(unnamed)";
          (function (recId, href) {
            link.addEventListener("click", function (ev) {
              if (ev.defaultPrevented || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
              ev.preventDefault();
              window.open(href, "cbm-rec-" + SLUG + "-" + recId);
            });
          })(r.id, link.href);
          // A record with a session scheduled TODAY (viewer-local, from the
          // server's upcomingSessions window) reads red + bold in the grid.
          if ((r.upcomingSessions || []).some(isTodaySession)) {
            link.classList.add("sx__link--today");
            link.title = "Session scheduled today";
          }
          td.appendChild(link);
          var chip = unreadChip(r.id);
          if (chip) td.appendChild(chip);
        } else if (c.key === companyKey && r.companyPeek && r[c.key]) {
          // Company link -> the standard company/client pop-up (sections the
          // user's ACL can't read are omitted, so an unassigned user sees
          // only the company information).
          var comp = document.createElement("button");
          comp.type = "button"; comp.className = "sx__link";
          comp.textContent = r[c.key];
          comp.addEventListener("click", function () { openAggregatePeek(r.companyPeek, r[c.key]); });
          td.appendChild(comp);
        } else if (c.date || c.type === "date") {
          td.textContent = fmtDate(r[c.key]);
        } else if (c.type === "datetime") {
          td.textContent = fmtSessionDate(r[c.key], "short");  // "Mon, Aug 4 — 3:30 PM"
        } else if (c.key === contactKey && r.contactId && r[c.key]) {
          var cl = document.createElement("button");
          cl.type = "button"; cl.className = "sx__link";
          cl.textContent = r[c.key];
          cl.addEventListener("click", function () { openPeek("Contact", r.contactId, r[c.key]); });
          td.appendChild(cl);
        } else if (c.key === "mentor" && r.mentorId && r[c.key]) {
          // Assigned Mentor / Partner Manager -> the mentor-profile pop-up
          // (CBM + personal email render as compose/mailto links there, so
          // the assigned manager can be emailed in two clicks).
          var ml = document.createElement("button");
          ml.type = "button"; ml.className = "sx__link";
          ml.textContent = r[c.key];
          ml.addEventListener("click", function () { openPeek("CMentorProfile", r.mentorId, r[c.key]); });
          td.appendChild(ml);
        } else if (config.statusAccept && c.key === config.statusKey &&
                   r[c.key] === config.statusAccept.from) {
          // Status cell of a Pending Acceptance engagement -> a two-step accept
          // button (product convention: no browser confirm dialogs). Second
          // click sets the status to Assigned via the server (stale-guarded).
          if (config.statusDecline) {
            // Decline is offered (the CRM has the decline record type): the
            // status as a word, then Accept and Decline as two buttons.
            td.appendChild(statusAcceptDecline(r));
          } else {
            td.appendChild(statusAcceptButton(r));
          }
        } else {
          td.textContent = r[c.key] || "—";
        }
        tr.appendChild(td);
      });
      tb.appendChild(tr);
    });
    gridDrawn("recordsTable", records.length);
  }

  // The grid's accept action: first click arms ("Accept — set to Assigned?"),
  // second click posts. A 400 means the row went stale (someone else changed
  // the status) — the message shows and the grid reloads to correct itself.
  function statusAcceptButton(r, label) {
    var btn = document.createElement("button");
    btn.type = "button"; btn.className = label ? "cbm-button cbm-button--secondary sx__sm" : "sx__link sx__accept";
    btn.textContent = label || r[config.statusKey];
    btn.title = "Click to accept this engagement (sets the status to " + config.statusAccept.to + ")";
    var armed = false;
    btn.addEventListener("click", async function () {
      if (uiOn()) {
        if (!(await uiConfirm("Accept this engagement? Its status becomes " + config.statusAccept.to + ".",
                              "Accept engagement"))) return;
      } else if (!armed) { armed = true; btn.textContent = "Accept — set to " + config.statusAccept.to + "?"; return; }
      btn.disabled = true; btn.textContent = "Saving…";
      try {
        var res = await api("/records/" + encodeURIComponent(r.id) + "/accept", { method: "POST" });
        r[config.statusKey] = (res && res.to) || config.statusAccept.to;
        notice("listNotice", "Engagement accepted — the status is now " + r[config.statusKey] + ".", "success");
        renderTable();
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        notice("listNotice", e.message, "error");
        loadRecords();  // stale guard / failure — re-sync the grid with the CRM
      }
    });
    return btn;
  }

  // Decline, Accept's sibling (Doug's rulings D1, D2, 12-13-26). The cell
  // shows the status as a word, then the two actions as buttons, both always
  // live (UI-8). Accept keeps its own confirmation; Decline opens a pop-up
  // that names the client and asks for the reason.
  function statusAcceptDecline(r) {
    var wrap = document.createElement("span"); wrap.className = "sx__offer";
    var word = document.createElement("span"); word.className = "sx__offer-status";
    word.textContent = r[config.statusKey];
    var dec = document.createElement("button");
    dec.type = "button"; dec.className = "cbm-button cbm-button--secondary sx__sm sx__declinebtn";
    dec.textContent = "Decline";
    dec.addEventListener("click", function () { openDeclineDialog(r, dec); });
    // The two buttons stay side by side; in a narrow column they move, as a
    // pair, under the status word.
    var acts = document.createElement("span"); acts.className = "sx__offer-acts";
    acts.appendChild(statusAcceptButton(r, "Accept"));
    acts.appendChild(dec);
    wrap.appendChild(word);
    wrap.appendChild(acts);
    return wrap;
  }

  // The words the pop-up and the server share, with the server's own as the
  // source when the page has them.
  function declineReasonNeeded() {
    return (config.statusDecline && config.statusDecline.reasonRequired) ||
      "Give your reason for declining. Staff read it when they choose another mentor for this client.";
  }
  function declineLimit() { return (config.statusDecline && config.statusDecline.reasonMax) || 2000; }
  function declineCountText(n) {
    var max = declineLimit(), fmt = function (x) { return String(x).replace(/\B(?=(\d{3})+(?!\d))/g, ","); };
    return n >= max ? "You have reached the limit of " + fmt(max) + " characters."
      : fmt(n) + " of " + fmt(max) + " characters";
  }

  // The form inside the pop-up: who is being declined, the reason box and its
  // count. One form for both pop-up shells.
  function declineForm(r) {
    var box = document.createElement("div"); box.className = "sx__decline";
    var who = document.createElement("p"); who.className = "sx__decline-who";
    who.appendChild(document.createTextNode("You are declining "));
    var nm = document.createElement("strong"); nm.textContent = r.name || r.client || "this client";
    who.appendChild(nm);
    who.appendChild(document.createTextNode(". Staff will choose another mentor for this client."));
    var lab = document.createElement("label"); lab.className = "sx__decline-label"; lab.htmlFor = "declineReason";
    lab.appendChild(document.createTextNode("Your reason "));
    var req = document.createElement("span"); req.className = "sx__decline-req"; req.textContent = "Required";
    lab.appendChild(req);
    var ta = document.createElement("textarea");
    ta.id = "declineReason"; ta.className = "sx__decline-text"; ta.rows = 6;
    ta.maxLength = declineLimit();
    ta.setAttribute("aria-describedby", "declineHelp declineCount");
    var help = document.createElement("p"); help.className = "sx__decline-help"; help.id = "declineHelp";
    help.textContent = "Write it in your own words. Staff read it when they choose another mentor.";
    var count = document.createElement("p"); count.className = "sx__decline-count"; count.id = "declineCount";
    count.setAttribute("aria-live", "polite");
    function sync() {
      count.textContent = declineCountText(ta.value.length);
      count.classList.toggle("is-full", ta.value.length >= declineLimit());
    }
    ta.addEventListener("input", sync); sync();
    box.appendChild(who); box.appendChild(lab); box.appendChild(ta); box.appendChild(help); box.appendChild(count);
    return { el: box, text: ta };
  }

  // One request per pop-up at a time: a second click while the first is on
  // its way does nothing but say so (the server also keeps one record per
  // press). A failure leaves the pop-up open with what was typed.
  async function sendDecline(r, form, say) {
    if (form.busy) { say("Still saving. Wait a moment."); return false; }
    var reason = form.text.value.trim();
    if (!reason) { say(declineReasonNeeded()); form.text.focus(); return false; }
    form.busy = true;
    try {
      await api("/records/" + encodeURIComponent(r.id) + "/decline",
                { method: "POST", body: JSON.stringify({ reason: reason }) });
      return true;
    } catch (e) {
      if (e.status === 401) { showLogin(); return false; }
      say(e.message || "That did not work. Please try again.");
      return false;
    } finally {
      form.busy = false;
    }
  }

  function declineDone(r) {
    var text = "You declined " + (r.name || "this client") + ". Staff have your reason and will choose " +
      "another mentor. The client is no longer in your list.";
    if (window.CBMDialog) window.CBMDialog.message({ title: "Assignment declined", text: text });
    else notice("listNotice", text, "success");
    loadRecords();
  }

  function openDeclineDialog(r, opener) {
    var form = declineForm(r);
    if (window.CBMDialog) {
      window.CBMDialog.open({
        title: "Decline this assignment",
        body: form.el,
        opener: opener,
        close: "Cancel",
        dirty: function () { return !!form.text.value.trim() && !form.sent; },
        actions: [{
          label: "Decline the assignment", main: true, keepOpen: true,
          run: async function (d) {
            var ok = await sendDecline(r, form, d.say);
            if (ok) { form.sent = true; d.close(); declineDone(r); }
            return false;
          },
        }],
      });
      return;
    }
    // The page's own pop-up shell, where the shared pop-up is not loaded.
    var overlay = document.createElement("div"); overlay.className = "sx__modal sx__declinemodal";
    overlay.setAttribute("role", "dialog"); overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-labelledby", "declineTitle");
    var backdrop = document.createElement("div"); backdrop.className = "sx__modal-backdrop";
    var card = document.createElement("div"); card.className = "sx__modal-card sx__confirm sx__decline-card";
    var h = document.createElement("h3"); h.className = "sx__confirm-title"; h.id = "declineTitle";
    h.textContent = "Decline this assignment";
    var msg = document.createElement("p"); msg.className = "sx__decline-msg"; msg.setAttribute("role", "alert");
    msg.setAttribute("data-cbm-inline", ""); msg.hidden = true;
    var acts = document.createElement("div"); acts.className = "sx__confirm-actions";
    var go = document.createElement("button"); go.type = "button"; go.className = "cbm-button";
    go.textContent = "Decline the assignment";
    var cancel = document.createElement("button"); cancel.type = "button";
    cancel.className = "cbm-button cbm-button--secondary"; cancel.textContent = "Cancel";
    function say(text) { msg.textContent = text || ""; msg.hidden = !text; }
    function close() { overlay.remove(); document.removeEventListener("keydown", onKey, true); if (opener && document.contains(opener)) opener.focus(); }
    function onKey(e) { if (e.key === "Escape") { e.stopPropagation(); close(); } }
    go.addEventListener("click", async function () {
      var done = window.CBMBusy && CBMBusy.start ? CBMBusy.start(go) : null;
      var ok = await sendDecline(r, form, say);
      if (done) done();
      if (ok) { close(); declineDone(r); }
    });
    cancel.addEventListener("click", close);
    document.addEventListener("keydown", onKey, true);
    acts.appendChild(go); acts.appendChild(cancel);
    card.appendChild(h); card.appendChild(form.el); card.appendChild(msg); card.appendChild(acts);
    overlay.appendChild(backdrop); overlay.appendChild(card);
    document.body.appendChild(overlay);
    form.text.focus();
  }

  function fmtDate(v) { return v ? (uiOn() ? uiDate(v) : String(v).slice(0, 10)) : "—"; }
  // Stored UTC stamp → "YYYY-MM-DD HH:MM" in the viewer's local time; a value
  // without a time component (date-only) is shown as-is.
  function fmtWhen(v) {
    if (!v) return "—";
    var s = String(v);
    if (uiOn() && window.CBMFormat) return /[T ]\d{2}:\d{2}/.test(s) ? uiDateTime(s) : uiDate(s);
    if (!/[T ]\d{2}:\d{2}/.test(s)) return s.slice(0, 16).replace("T", " ");
    var d = parseNaive(s);
    if (!d) return s.slice(0, 16).replace("T", " ");
    return d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate()) +
           " " + pad2(d.getHours()) + ":" + pad2(d.getMinutes());
  }
  // US display phone "(216) 555-1234" via the shared formatter
  // (/shared/phone-format.js); edit inputs and tel: hrefs keep the raw value.
  function fmtPhone(v) {
    if (!v) return "";
    return window.CBM && CBM.formatPhone ? CBM.formatPhone(v) : String(v);
  }
  // Absolute external URL for a stored website/link value — a bare
  // "example.com" would otherwise resolve relative to this app's own path
  // (e.g. /mentorsessions/example.com).
  function externalHref(v) {
    v = String(v || "").trim();
    return /^https?:\/\//i.test(v) ? v : "https://" + v;
  }

  // --- detail ---
  async function openDetail(id) {
    try { currentDetail = await api("/records/" + encodeURIComponent(id)); }
    catch (e) {
      if (e.status === 401) { showLogin(); return; }
      if (RECORD_ID) { showMessage(e.message); return; }
      notice("listNotice", e.message, "error"); return;
    }
    if (RECORD_ID) document.title = (currentDetail.name || "Record") + (uiOn() && config && config.title
      ? " · " + config.title : " — {{abbr}}");   // UI-30: the record, then the application
    $("detailName").textContent = currentDetail.name || "(unnamed)";
    $("detailKind").textContent = currentDetail.parentLabel || "";
    currentDetails = null;  // Details tab reloads for the new record on activation
    hide($("detailNotice"));
    renderOverview(currentDetail);
    renderSessions(currentDetail);
    // A record page opened with ?tab=<key> (the draft-ready email links to
    // ?tab=evaluations) opens on that tab when the record has it.
    var wantTab = RECORD_ID ? new URLSearchParams(location.search).get("tab") : "";
    activateDetailTab(wantTab && document.querySelector('[data-dtab="' + wantTab.replace(/[^A-Za-z]/g, "") + '"]')
      ? wantTab.replace(/[^A-Za-z]/g, "") : "overview");
    if (uiOn()) uiTabCount("sessions", (currentDetail.sessions || []).length);
    showDetail();
    window.scrollTo(0, 0);
    openLinkedConversation(wantTab);
    openFromCalendar();
  }

  // --- Overview tab: facts rail + aggregated session-notes feed ---
  function renderOverview(d) {
    var sections = $("factSections"); sections.innerHTML = "";
    var blocks = $("factBlocks"); blocks.innerHTML = "";

    // Fact cards, one per section (key identity, then activity), in config order.
    var order = [], bySection = {};
    (d.overview || []).forEach(function (item) {
      if (item.block) { blocks.appendChild(factBlock(item)); return; }
      var s = item.section || "key";
      if (!bySection[s]) { bySection[s] = []; order.push(s); }
      bySection[s].push(item);
    });
    order.forEach(function (s) {
      var card = document.createElement("div"); card.className = "sx__facts";
      bySection[s].forEach(function (item) {
        var row = document.createElement("div"); row.className = "sx__fact";
        var l = document.createElement("span"); l.className = "sx__fact-l"; l.textContent = item.label;
        var v = document.createElement("span"); v.className = "sx__fact-v";
        renderValue(v, item);
        row.appendChild(l); row.appendChild(v); card.appendChild(row);
      });
      // With the UI standards, these facts are the record's one summary (the
      // Details strip below would repeat them), so the first card carries the
      // strip's Edit, which opens the record's fields in the Edit pop-up.
      if (uiOn() && s === order[0]) {
        var eb = document.createElement("button");
        eb.type = "button"; eb.className = "sxd__btn ui-factsedit"; eb.textContent = "Edit";
        eb.addEventListener("click", function () {
          Promise.resolve(ensureDetails()).then(function () {
            if (!parentEditable || parentEditable()) { detailsEditSet.parent = true; repaintDetails("parent"); }
            else notice("detailNotice", "You don't have permission to edit this record. Ask a staff administrator if you need it.", "error");
          });
        });
        card.insertBefore(eb, card.firstChild);
      }
      sections.appendChild(card);
    });

    renderNextSession(d);
    renderOtherContacts(d);
    renderPartnerTies(d);
    renderOverallNotes(d);
    renderNoteFeed(d.noteFeed || []);
    renderDiscussion(d);
  }

  // --- Discussion pane (partner + sponsor): a staff-internal, attributed,
  // append-only comment stream — the managers of a partner/funder leaving
  // running notes to each other about the record, separate from its Notes
  // field. App-only (never written to the CRM). Enabled by
  // config.discussionEnabled; when off (mentor, or no durable store) the pane
  // stays hidden and the Overview grid keeps its 3-column layout.
  function discussionOn() { return !!(config && config.discussionEnabled); }

  function commentTime(s) {
    var d = s ? new Date(String(s).indexOf("T") < 0 ? String(s).replace(" ", "T") + "Z" : s) : null;
    if (!d || isNaN(d)) return "";
    if (uiOn() && window.CBMFormat) return CBMFormat.dateTime(d);
    return d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  }
  function commentInitials(name) {
    var parts = String(name || "?").trim().split(/\s+/);
    return ((parts[0] || "?")[0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
  }
  function commentAvatar(name) {
    var a = document.createElement("span"); a.className = "sx__av";
    a.textContent = commentInitials(name); a.title = name || ""; return a;
  }

  function renderDiscussion(d) {
    var grid = $("ovGrid");
    var pane = $("discussionPane");
    var split = $("ovSplitter2");  // the notes/Discussion handle rides with the pane
    if (!discussionOn()) {
      if (pane) hide(pane);
      if (split) hide(split);
      if (grid) grid.classList.remove("sx__ov--discuss");
      return;
    }
    // The record read (get_detail) omits `comments` only when the durable store
    // isn't configured — hide the pane in that case (mirrors comms/docs).
    if (d && !("comments" in d)) {
      if (pane) hide(pane);
      if (split) hide(split);
      if (grid) grid.classList.remove("sx__ov--discuss");
      return;
    }
    if (grid) grid.classList.add("sx__ov--discuss");
    if (pane) show(pane);
    if (split) show(split);

    var box = $("discussion"); box.innerHTML = "";
    var head = document.createElement("div"); head.className = "sx__disc-head";
    var h = document.createElement("h3"); h.className = "sx__overall-h"; h.textContent = "Discussion";
    var hint = document.createElement("span"); hint.className = "sx__disc-hint";
    hint.textContent = "internal · staff only";
    head.appendChild(h); head.appendChild(hint); box.appendChild(head);

    var list = document.createElement("div"); list.className = "sx__disc-list";
    var comments = (d && d.comments) || [];
    if (!comments.length) {
      var empty = document.createElement("p"); empty.className = "sx__muted";
      empty.textContent = "No comments yet. Start the thread for the team.";
      list.appendChild(empty);
    } else {
      comments.forEach(function (c) { list.appendChild(commentRow(c)); });
    }
    box.appendChild(list);

    // Add box.
    var add = document.createElement("div"); add.className = "sx__disc-add";
    var ta = document.createElement("textarea");
    ta.placeholder = "Add a comment for the team…"; ta.rows = 3;
    var row = document.createElement("div"); row.className = "sx__disc-add-row";
    var btn = document.createElement("button");
    btn.type = "button"; btn.className = "cbm-button"; btn.textContent = "Comment";
    btn.addEventListener("click", async function () {
      var text = ta.value.trim();
      if (!text) { ta.focus(); return; }
      try {
        var res = await api("/records/" + encodeURIComponent(d.id) + "/comments",
          { method: "POST", body: JSON.stringify({ body: text }) });
        d.comments = (d.comments || []).concat(res.comment);
        // Append on success (no full refetch — the /ops pattern).
        if (list.querySelector(".sx__muted")) list.innerHTML = "";
        list.appendChild(commentRow(res.comment));
        ta.value = "";
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        notice("detailNotice", e.message, "error");
      }
    });
    row.appendChild(btn); add.appendChild(ta); add.appendChild(row);
    box.appendChild(add);
  }

  function commentRow(c) {
    var row = document.createElement("div"); row.className = "sx__comment";
    row.appendChild(commentAvatar(c.author_name || c.author));
    var b = document.createElement("div"); b.className = "sx__comment-body";
    var meta = document.createElement("div"); meta.className = "sx__comment-meta";
    var who = document.createElement("b"); who.textContent = c.author_name || c.author;
    var when = document.createElement("time"); when.textContent = commentTime(c.created_at);
    meta.appendChild(who); meta.appendChild(when);
    var p = document.createElement("p"); p.textContent = c.body;
    b.appendChild(meta); b.appendChild(p); row.appendChild(b);
    return row;
  }

  // Bold, easy-to-read "Next session" panel (soonest upcoming session), on the
  // rail under the activity facts and above Other contacts.
  function renderNextSession(d) {
    var box = $("nextSession"); box.innerHTML = "";
    var ns = d.nextSession;
    if (!ns) return;
    var card = document.createElement("div"); card.className = "sx__next";
    var l = document.createElement("div"); l.className = "sx__next-l"; l.textContent = "Next session";
    var when = document.createElement("div"); when.className = "sx__next-when";
    when.textContent = fmtSessionDate(ns.dateStart, "short"); when.title = ns.dateStart || "";
    card.appendChild(l); card.appendChild(when);
    // The meeting link itself, visible + copyable (not just behind the button),
    // so it can be pasted into an email or agenda.
    var vlink = ns.videoMeetingLink && String(ns.videoMeetingLink).trim();
    if (vlink) {
      var lrow = document.createElement("div"); lrow.className = "sx__next-link";
      lrow.appendChild(linkWithCopy(vlink));
      card.appendChild(lrow);
    }
    // Start/Open: a quick way to open the session (and launch the video call if
    // one is scheduled) for editing.
    var btn = document.createElement("button");
    btn.type = "button"; btn.className = "cbm-button sx__next-btn";
    btn.textContent = vlink ? "Start Session" : "Open Session";
    btn.addEventListener("click", function () { startSession(ns); });
    card.appendChild(btn);
    box.appendChild(card);
  }

  // Launch the video call (if the session has a link) in a new tab, then open the
  // session for editing.
  function startSession(ns) {
    var link = ns.videoMeetingLink && String(ns.videoMeetingLink).trim();
    if (link) {
      window.open(externalHref(link), "_blank", "noopener");
    }
    openEditor(ns.id);
  }

  // Overall notes about the whole engagement / partner / sponsor — above the
  // per-session feed, since they're usually the most important. The panel
  // always renders when the domain has a notes field (empty => a muted
  // placeholder), so the record-level notes are always visible at the top —
  // and editable IN PLACE (Doug's ruling 2026-07-18: notes are the most
  // important item on partners/sponsors, so no trip to the Details tab).
  // The Edit button is always active; a user without the CRM edit grant
  // gets the readable 403 on Save (buttons-never-disabled convention).
  // Long notes (Doug's rulings 2026-07-19): the panel body caps at 50% of
  // the page height (scrolls inside); a horizontal splitter under it drags
  // the cap; a View button (and right-click → View) opens the whole notes
  // in a full-page, freely resizable pop-up.
  var notesPanelPx = null;  // user-dragged cap (px); survives re-renders this page
  function renderOverallNotes(d) {
    // The notes' Edit pop-up closes when the editor is done (saved or cancelled).
    if (uiNotesDlg && !uiNotesOpening) { var nd = uiNotesDlg; uiNotesDlg = null; nd.close(); }
    overallNotesDirty = false;  // read view = nothing unsaved in this panel
    var box = $("overallNotes"); box.innerHTML = "";
    var n = d.overallNotes;
    if (!n) return;
    var card = document.createElement("div"); card.className = "sx__overall";
    var head = document.createElement("div"); head.className = "sx__overall-head";
    var h = document.createElement("h3"); h.className = "sx__overall-h"; h.textContent = n.label;
    head.appendChild(h);
    var btns = document.createElement("span"); btns.className = "sx__overall-btns";
    var vb = document.createElement("button");
    vb.type = "button"; vb.className = "sxd__btn"; vb.textContent = "View";
    vb.title = "Open the full " + String(n.label || "notes").toLowerCase() + " in a resizable window";
    vb.addEventListener("click", function () { viewOverallNotes(d); });
    btns.appendChild(vb);
    if (n.entity && n.attr) {
      var eb = document.createElement("button");
      eb.type = "button"; eb.className = "sxd__btn"; eb.textContent = "Edit";
      eb.addEventListener("click", function () { editOverallNotes(d); });
      btns.appendChild(eb);
    }
    head.appendChild(btns);
    var body = document.createElement("div"); body.className = "sx__overall-body sx__overall-clip";
    if (notesPanelPx) body.style.maxHeight = notesPanelPx + "px";
    var raw = n.value == null ? "" : String(n.value);
    // A wysiwyg field that's "empty" can still hold blank markup (<p><br></p>).
    var isEmpty = !raw.trim();
    if (!isEmpty && n.type === "html") {
      var probe = document.createElement("div"); probe.innerHTML = notesHtml(raw);
      isEmpty = !(probe.textContent || "").trim();
    }
    if (isEmpty) {
      body.className += " sx__muted";
      body.textContent = "No " + String(n.label || "notes").toLowerCase() + " recorded yet.";
    } else if (n.type === "html") { body.innerHTML = notesHtml(raw); }
    else { body.className += " sx__pre"; body.textContent = raw; }
    card.appendChild(head); card.appendChild(body);
    card.appendChild(notesResizeBar(body));
    // Right-click anywhere on the panel: View / Edit (assignments' every-
    // function-right-clickable convention).
    card.addEventListener("contextmenu", function (e) {
      e.preventDefault();
      var items = [{ label: "View", fn: function () { viewOverallNotes(d); } }];
      if (n.entity && n.attr) items.push({ label: "Edit", fn: function () { editOverallNotes(d); } });
      openContextMenu(e.clientX, e.clientY, items);
    });
    // Double-click = the fastest route to the full-page View (Doug's
    // 2026-07-19 follow-up). Not when the double-click lands on a button
    // or the drag bar — those have their own jobs.
    card.addEventListener("dblclick", function (e) {
      if (e.target.closest("button") || e.target.closest(".sx__overall-resize")) return;
      viewOverallNotes(d);
    });
    box.appendChild(card);
  }

  // The horizontal drag handle under the notes body: dragging changes the
  // body's max-height (min 6rem, max 90% of the viewport).
  function notesResizeBar(body) {
    var bar = document.createElement("div"); bar.className = "sx__overall-resize";
    bar.setAttribute("role", "separator"); bar.setAttribute("aria-orientation", "horizontal");
    bar.title = "Drag to resize the notes panel";
    bar.addEventListener("pointerdown", function (e) {
      e.preventDefault();
      try { bar.setPointerCapture(e.pointerId); } catch (_) { /* synthetic events */ }
      var startY = e.clientY, startH = body.getBoundingClientRect().height;
      function move(ev) {
        var h = Math.min(window.innerHeight * 0.9, Math.max(96, startH + (ev.clientY - startY)));
        notesPanelPx = Math.round(h);
        body.style.maxHeight = notesPanelPx + "px";
        ev.preventDefault();
      }
      function up() {
        window.removeEventListener("pointermove", move);
        window.removeEventListener("pointerup", up);
        window.removeEventListener("pointercancel", up);
      }
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", up);
      window.addEventListener("pointercancel", up);
    });
    return bar;
  }

  // Small floating context menu (fixed at the cursor); click-away/Escape closes.
  function openContextMenu(x, y, items) {
    closeContextMenu();
    var m = document.createElement("div"); m.className = "sx__ctxmenu"; m.id = "sxCtxMenu";
    items.forEach(function (it) {
      var b = document.createElement("button"); b.type = "button"; b.textContent = it.label;
      b.addEventListener("click", function () { closeContextMenu(); it.fn(); });
      m.appendChild(b);
    });
    m.style.left = x + "px"; m.style.top = y + "px";
    document.body.appendChild(m);
    // Keep it on-screen if opened near the edge.
    var r = m.getBoundingClientRect();
    if (r.right > window.innerWidth) m.style.left = Math.max(0, window.innerWidth - r.width - 4) + "px";
    if (r.bottom > window.innerHeight) m.style.top = Math.max(0, window.innerHeight - r.height - 4) + "px";
    setTimeout(function () {
      document.addEventListener("click", closeContextMenu, { once: true });
      document.addEventListener("contextmenu", closeContextMenu, { once: true });
    }, 0);
    document.addEventListener("keydown", ctxEscClose);
  }
  function ctxEscClose(e) { if (e.key === "Escape") closeContextMenu(); }
  function closeContextMenu() {
    var m = document.getElementById("sxCtxMenu");
    if (m) m.remove();
    document.removeEventListener("keydown", ctxEscClose);
  }

  // Full-page, freely resizable pop-up with the complete notes (for very long
  // notes the capped panel clips). CSS resize on the card; Escape / × /
  // backdrop close.
  function viewOverallNotes(d) {
    var n = d.overallNotes;
    if (!n) return;
    var overlay = document.createElement("div"); overlay.className = "sx__modal sx__notesview";
    var backdrop = document.createElement("div"); backdrop.className = "sx__modal-backdrop";
    backdrop.addEventListener("click", close);
    var card = document.createElement("div"); card.className = "sx__notesview-card";
    var head = document.createElement("div"); head.className = "sx__modal-head";
    var t = document.createElement("h3"); t.className = "sx__modal-name"; t.textContent = n.label;
    var x = document.createElement("button");
    x.type = "button"; x.className = "sxd__btn"; x.textContent = "Close"; x.addEventListener("click", close);
    head.appendChild(t); head.appendChild(x);
    var body = document.createElement("div"); body.className = "sx__overall-body sx__notesview-body";
    var raw = n.value == null ? "" : String(n.value);
    if (!raw.trim()) { body.className += " sx__muted"; body.textContent = "No " + String(n.label || "notes").toLowerCase() + " recorded yet."; }
    else if (n.type === "html") { body.innerHTML = notesHtml(raw); }
    else { body.className += " sx__pre"; body.textContent = raw; }
    card.appendChild(head); card.appendChild(body);
    overlay.appendChild(backdrop); overlay.appendChild(card);
    document.body.appendChild(overlay);
    function esc(e) { if (e.key === "Escape") close(); }
    function close() { overlay.remove(); document.removeEventListener("keydown", esc); }
    document.addEventListener("keydown", esc);
  }

  // Swap the notes panel for an inline editor (CBMRichText for wysiwyg notes,
  // a textarea for plain-text ones). Save PUTs through the same whitelisted
  // /details endpoint the Details tab uses, then re-renders the panel; the
  // Details tab's cached copy is invalidated so it re-reads on next activation.
  function editOverallNotes(d) {
    var n = d.overallNotes;
    var box = $("overallNotes"); box.innerHTML = "";
    var card = document.createElement("div"); card.className = "sx__overall";
    var head = document.createElement("div"); head.className = "sx__overall-head";
    var h = document.createElement("h3"); h.className = "sx__overall-h"; h.textContent = n.label;
    head.appendChild(h);
    var stored = n.value == null ? "" : n.value;
    var dkey = editDraftKey(n.entity, d.id, n.attr);
    var draft = readEditDraft(dkey);
    var ftype = n.type === "html" ? "wysiwyg" : "text";
    // A stashed draft from an earlier visit opens IN the editor (with a
    // "Start fresh" escape back to the stored value — quickmail pattern).
    var input = makeInput({ name: n.attr, type: ftype, entity: n.entity }, draft != null ? draft : stored);
    input.dataset.field = n.attr; input.dataset.type = ftype;
    if (ftype === "text") input.rows = 8;
    overallNotesDirty = draft != null;
    var closed = false;  // stops the autosave debounce once the editor is done
    var err = document.createElement("p"); err.className = "sx__notice"; err.hidden = true;
    // Save/Cancel at BOTH the top (in the header, always in reach on a long
    // editor) and the bottom (Doug's ruling 2026-07-19). Shared handlers.
    var saveBtns = [];
    function doCancel(ev) {
      var btn = ev.currentTarget;
      // Compute dirtiness AT CLICK TIME (never trust the debounced flag —
      // a click inside the debounce window must still get the two-step).
      var dirtyNow = overallNotesDirty ||
        JSON.stringify(readField(input)) !== JSON.stringify(stored);
      if (dirtyNow && uiOn()) {
        var discardNotes = function () { closed = true; clearEditDraft(dkey); overallNotesDirty = false; renderOverallNotes(d); };
        if (uiNotesDlg) {   // the question takes the pop-up's foot (UI-18: one pop-up at a time)
          uiNotesDlg.ask("Discard your changes to the notes?", [
            { label: "Discard changes", danger: true, run: function () { discardNotes(); return false; } },
          ], "Keep editing");
          return;
        }
        uiConfirm("Discard your changes to the notes?", "Discard changes", true).then(function (yes) { if (yes) discardNotes(); });
        return;
      }
      if (dirtyNow && btn.dataset.armed !== "1") {  // two-step discard
        btn.dataset.armed = "1"; btn.textContent = "Discard changes?";
        return;
      }
      closed = true; clearEditDraft(dkey); overallNotesDirty = false;
      renderOverallNotes(d);
    }
    async function doSave() {
      var val = readField(input);
      saveBtns.forEach(function (b) { b.disabled = true; }); err.hidden = true;
      try {
        var changes = {}; changes[n.attr] = val;
        storedFormChanges(changes);  // proxy image URLs -> CRM-native references
        await api("/details/" + encodeURIComponent(n.entity) + "/" + encodeURIComponent(d.id),
          { method: "PUT", body: JSON.stringify({ changes: changes }) });
        n.value = changes[n.attr];
        closed = true; clearEditDraft(dkey); overallNotesDirty = false;
        currentDetails = null;  // the Details tab re-reads on next activation
        renderOverallNotes(d);
        notice("detailNotice", n.label + " saved.", "success");
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        saveBtns.forEach(function (b) { b.disabled = false; });
        err.textContent = e.status === 403
          ? "You don't have permission to edit " + n.label + "."
          : "Couldn't save: " + e.message;
        err.hidden = false; err.classList.add("is-error");
        err.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    }
    function buttonPair(cls) {
      var row = document.createElement("span"); row.className = cls;
      var cancel = document.createElement("button");
      cancel.type = "button"; cancel.className = "cbm-button cbm-button--secondary"; cancel.textContent = "Cancel";
      cancel.addEventListener("click", doCancel);
      var save = document.createElement("button");
      save.type = "button"; save.className = "cbm-button"; save.textContent = "Save";
      save.addEventListener("click", doSave);
      row.appendChild(cancel); row.appendChild(save);
      saveBtns.push(save);
      return row;
    }
    head.appendChild(buttonPair("sx__overall-btns"));
    card.appendChild(head);
    if (draft != null) {
      var bar = document.createElement("div"); bar.className = "sxf__draftbar";
      var msg = document.createElement("span");
      msg.textContent = "Restored your unsaved changes from earlier.";
      var fresh = document.createElement("button");
      fresh.type = "button"; fresh.className = "sxd__btn"; fresh.textContent = "Start fresh";
      fresh.addEventListener("click", function () {
        closed = true; clearEditDraft(dkey); overallNotesDirty = false; editOverallNotes(d);
      });
      bar.appendChild(msg); bar.appendChild(fresh);
      card.appendChild(bar);
    }
    card.appendChild(input);
    card.appendChild(err);
    card.appendChild(buttonPair("sx__overall-actions"));
    // Autosave the draft as the user types (debounced; keyup/click cover the
    // rich-text editor, which fires no native input events on toolbar use).
    var stashTimer = null;
    function stash() {
      if (closed) return;  // a late debounce must not resurrect a cleared draft
      var v = readField(input);
      overallNotesDirty = JSON.stringify(v) !== JSON.stringify(stored);
      if (overallNotesDirty) saveEditDraft(dkey, v); else clearEditDraft(dkey);
    }
    ["input", "change", "keyup", "click"].forEach(function (ev) {
      card.addEventListener(ev, function () { clearTimeout(stashTimer); stashTimer = setTimeout(stash, 300); });
    });
    box.appendChild(card);
    if (uiOn()) uiNotesInDialog(d, card, n.label);
  }

  // UI-10, UI-28 (UI_SESSIONS): the record's notes are edited in a pop-up.
  // The page keeps the notes' read view; the pop-up holds the notes' own
  // editor, so its draft, discard question and save are unchanged.
  var uiNotesDlg = null, uiNotesOpening = false;
  function uiNotesInDialog(d, card, label) {
    if (uiNotesDlg) { var old = uiNotesDlg; uiNotesDlg = null; old.close(); }
    card.remove();
    var keep = overallNotesDirty;
    uiNotesOpening = true; renderOverallNotes(d); uiNotesOpening = false;
    overallNotesDirty = keep;
    card.classList.add("ui-editform");
    function press(label) {
      var b = Array.prototype.find.call(card.querySelectorAll(".sx__overall-actions button"), function (x) {
        return (x.textContent || "").trim() === label;
      });
      if (b) b.click();
    }
    var dlg = window.CBMDialog.open({
      title: "Edit " + String(label || "notes").toLowerCase(), body: card, size: "large", close: "Cancel",
      actions: [{ label: "Save notes", main: true, keepOpen: true, run: function () { press("Save"); return false; } }],
      onCloseRequest: function () { press("Cancel"); },
      onClose: function () { if (uiNotesDlg === dlg) uiNotesDlg = null; },
    });
    uiNotesDlg = dlg;
  }

  // "Other contacts" (engagement contacts besides the primary, labeled) + the
  // co-mentors list — on the Overview rail, above the mentoring-need block.
  function renderOtherContacts(d) {
    var box = $("otherContacts"); box.innerHTML = "";
    var others = (d.contacts || []).filter(function (c) { return c.id !== d.primaryContactId; });
    var coMentors = (d.supportsComentor && d.coMentors) || [];
    if (!others.length && !coMentors.length) return;

    var card = document.createElement("div"); card.className = "sx__facts sx__ocard";
    if (others.length) {
      card.appendChild(cardHead("Other contacts"));
      others.forEach(function (c) {
        var row = document.createElement("div"); row.className = "sx__oc";
        var b = document.createElement("button"); b.type = "button"; b.className = "sx__peek";
        b.textContent = c.name || "(unnamed)";
        b.addEventListener("click", function () { openPeek("Contact", c.id, c.name || ""); });
        row.appendChild(b);
        if (c.title) { var t = document.createElement("span"); t.className = "sx__oc-role"; t.textContent = c.title; row.appendChild(t); }
        card.appendChild(row);
      });
    }
    if (coMentors.length) {
      card.appendChild(cardHead("{{abbr}} Contacts"));
      coMentors.forEach(function (m) {
        var row = document.createElement("div"); row.className = "sx__oc";
        if (m.contactId) {  // link to the co-mentor's contact info (email/phone) pop-up
          var b = document.createElement("button"); b.type = "button"; b.className = "sx__peek";
          b.textContent = m.name || m.id;
          b.addEventListener("click", function () { openPeek("Contact", m.contactId, m.name || ""); });
          row.appendChild(b);
        } else {
          var n = document.createElement("span"); n.textContent = m.name || m.id; row.appendChild(n);
        }
        card.appendChild(row);
      });
    }
    box.appendChild(card);
  }

  // --- Partners and funders (engagements only; prds/partner-association-plan.md):
  // the partners and funders associated with the client's company, and a
  // mentor's *Refer to a partner*, which records the referral for good.
  async function renderPartnerTies(d) {
    var box = $("partnerTies"); if (!box) return;
    box.innerHTML = "";
    if (!config || config.parentEntity !== "CEngagement" || !d || !d.id) return;
    var forId = d.id, res;
    try { res = await api("/records/" + encodeURIComponent(d.id) + "/partnerties"); }
    catch (e) { return; }
    if (!currentDetail || currentDetail.id !== forId || !res || !res.available) return;
    var card = document.createElement("div"); card.className = "sx__facts sx__ocard";
    card.appendChild(cardHead("Partners and funders"));
    if (!(res.ties || []).length) {
      var none = document.createElement("div"); none.className = "sx__muted"; none.textContent = "None associated yet.";
      card.appendChild(none);
    }
    (res.ties || []).forEach(function (t) {
      var row = document.createElement("div"); row.className = "sx__oc";
      var who = document.createElement("strong"); who.textContent = t.partner || t.funder || "—";
      row.appendChild(who);
      var why = document.createElement("span"); why.className = "sx__oc-role";
      why.textContent = (t.funder ? "funder · " : "") + (t.why || t.reason || "") +
        (t.event ? " — " + t.event : "");
      row.appendChild(why);
      card.appendChild(row);
    });
    var open = document.createElement("button"); open.type = "button";
    open.className = "cbm-button cbm-button--secondary sx__sm"; open.textContent = "Refer to a partner";
    // Shown and hidden by style, not the hidden attribute: .sx__oc sets
    // display:flex, which beats [hidden] (found in the live pass, 10-28-26).
    var form = document.createElement("div"); form.className = "sx__oc"; form.style.display = "none";
    var sel = document.createElement("select"); sel.setAttribute("aria-label", "The partner the client was referred to");
    var blank = document.createElement("option"); blank.value = ""; blank.textContent = "— choose a partner —"; sel.appendChild(blank);
    (res.partners || []).forEach(function (p) { var o = document.createElement("option"); o.value = p.id; o.textContent = p.name; sel.appendChild(o); });
    var go = document.createElement("button"); go.type = "button"; go.className = "cbm-button sx__sm"; go.textContent = "Record the referral";
    var msg = document.createElement("div"); msg.className = "sx__muted";
    form.appendChild(sel); form.appendChild(go);
    open.addEventListener("click", function () {
      var showing = form.style.display !== "none";
      form.style.display = showing ? "none" : "flex";
      if (!showing) sel.focus();
    });
    go.addEventListener("click", async function () {
      if (!sel.value) { msg.textContent = "Choose the partner the client was referred to."; return; }
      try {
        var r = await api("/records/" + encodeURIComponent(forId) + "/partnerreferral",
                          { method: "POST", body: JSON.stringify({ partnerId: sel.value }) });
        msg.textContent = "Recorded: referred to " + (r.partner || "the partner") + ".";
        renderPartnerTies(currentDetail);
      } catch (e) { msg.textContent = e.message || "The referral could not be recorded."; }
    });
    card.appendChild(open); card.appendChild(form); card.appendChild(msg);
    box.appendChild(card);
  }

  function cardHead(text) {
    var h = document.createElement("div"); h.className = "sx__facts-h"; h.textContent = text; return h;
  }

  // A full-width emphasized block for a long rich-text/message overview item
  // (the mentoring need, partner notes, sponsor message).
  function factBlock(item) {
    var box = document.createElement("div"); box.className = "sx__block";
    var h = document.createElement("h4"); h.className = "sx__block-h"; h.textContent = item.label;
    var body = document.createElement("div"); body.className = "sx__block-body";
    if (item.type === "html") { body.innerHTML = notesHtml(item.value || ""); }
    else { body.className += " sx__pre"; body.textContent = item.value == null ? "—" : String(item.value); }
    box.appendChild(h); box.appendChild(body); return box;
  }

  // Render a single overview value into `el` by its type (badge/chips/date/
  // currency/link/text). Links become buttons that open the pop-up detail panel.
  function renderValue(el, item) {
    var t = item.type, v = item.value;
    if (item.link) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "sx__peek"; b.textContent = v == null ? "(view)" : String(v);
      if (item.link.aggregate) {
        b.addEventListener("click", function () { openAggregatePeek(item.link.aggregate, String(v || "")); });
      } else {
        b.addEventListener("click", function () { openPeek(item.link.entity, item.link.id, String(v || "")); });
      }
      el.appendChild(b); return;
    }
    if (t === "badge") {
      var b = badge(v);
      // Click the status badge to change it (mentor domain: config.statusEdit).
      if (item.statusEdit && config && config.statusEdit) makeStatusEditable(b, v);
      el.appendChild(b); return;
    }
    if (t === "multiEnum" && Array.isArray(v)) {
      v.forEach(function (o) { var c = document.createElement("span"); c.className = "sx__chip"; c.textContent = o; el.appendChild(c); });
      return;
    }
    if (t === "date") { el.textContent = fmtDate(v); return; }
    if (t === "datetime") { el.textContent = fmtWhen(v); return; }
    if (t === "currency") { el.className += " sx__stat"; el.textContent = fmtMoney(v, item.currency); return; }
    el.textContent = v == null || v === "" ? "—" : String(v);
  }

  function badge(v) {
    var s = document.createElement("span"); s.className = "sx__badge";
    s.classList.add("sx__badge--" + String(v || "").toLowerCase().replace(/[^a-z0-9]+/g, "-"));
    s.textContent = v || "—"; return s;
  }

  // --- Overview status picker (mentor domain: click the status badge) ---------
  var statusOptionsCache = null;   // live options, fetched once per page

  // Turn a status badge into a click-to-change control: a caret is appended and
  // clicking opens a small picker menu of the live statuses.
  function makeStatusEditable(badgeEl, current) {
    badgeEl.classList.add("sx__badge--editable");
    badgeEl.title = "Change status";
    var caret = document.createElement("span"); caret.className = "sx__badge-caret"; caret.textContent = "▾";
    badgeEl.appendChild(caret);
    badgeEl.addEventListener("click", function (e) {
      e.stopPropagation();
      openStatusMenu(badgeEl, current);
    });
  }

  function closeStatusMenu() {
    var m = document.getElementById("sxStatusMenu");
    if (m) m.parentNode.removeChild(m);
    document.removeEventListener("click", closeStatusMenu);
  }

  async function openStatusMenu(anchor, current) {
    closeStatusMenu();
    var menu = document.createElement("div"); menu.className = "sx__statusmenu"; menu.id = "sxStatusMenu";
    menu.appendChild(loadingRow("Loading…"));
    document.body.appendChild(menu);
    positionMenu(menu, anchor);
    // Close when clicking elsewhere (next tick so this click doesn't self-close).
    setTimeout(function () { document.addEventListener("click", closeStatusMenu); }, 0);

    var options;
    try {
      if (!statusOptionsCache) {
        var res = await api("/statusoptions");
        statusOptionsCache = res.options || [];
      }
      options = statusOptionsCache;
    } catch (e) {
      menu.innerHTML = ""; menu.appendChild(loadingRow(e.message || "Could not load statuses."));
      return;
    }
    menu.innerHTML = "";
    if (!options.length) { menu.appendChild(loadingRow("No statuses available.")); return; }
    options.forEach(function (opt) {
      var b = document.createElement("button"); b.type = "button"; b.className = "sx__statusmenu-item";
      if (opt === current) b.className += " is-current";
      b.textContent = opt;
      b.addEventListener("click", function (e) { e.stopPropagation(); changeStatus(opt, current); });
      menu.appendChild(b);
    });
    window.CBMDropMenu.fit(menu, anchor);   // filled late: placed again (#153)
  }

  function loadingRow(text) {
    var p = document.createElement("div"); p.className = "sx__statusmenu-note"; p.textContent = text; return p;
  }

  function positionMenu(menu, anchor) {
    var r = anchor.getBoundingClientRect();
    menu.style.top = (window.scrollY + r.bottom + 4) + "px";
    menu.style.left = (window.scrollX + r.left) + "px";
  }

  async function changeStatus(newStatus, current) {
    closeStatusMenu();
    if (!currentDetail || newStatus === current) return;
    try {
      var res = await api("/records/" + encodeURIComponent(currentDetail.id) + "/status",
        { method: "POST", body: JSON.stringify({ status: newStatus }) });
      await openDetail(currentDetail.id);   // refresh the badge + everything derived from status
      notice("detailNotice", res && res.changed === false
        ? "Status is already " + newStatus + "."
        : "Status changed to " + newStatus + ".", "success");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("detailNotice", e.message || "Could not change the status.", "error");
    }
  }

  function fmtMoney(v, cur) {
    if (v == null || v === "") return "—";
    var n = Number(v); if (isNaN(n)) return String(v);
    var s = n.toLocaleString(undefined, { minimumFractionDigits: 0, maximumFractionDigits: 2 });
    return (cur === "USD" || !cur ? "$" : cur + " ") + s;
  }

  // Overview "Session notes" summary — the Session Summary Display Standard
  // (v0.2). Two-zone cards (tinted header band by temporal state + white body),
  // grouped Upcoming/Past, most-relevant-first, notes clamped to 4 lines.
  function renderNoteFeed(feed) {
    var box = $("noteFeed"); box.innerHTML = "";
    $("notesCount").textContent = feed.length ? "(" + feed.length + ")" : "";  // counts all
    $("noNotes").hidden = feed.length > 0;
    var upcoming = [], past = [];
    // A scheduled session TODAY belongs under Upcoming even if its start time
    // has already passed — it's the day's business, not history.
    feed.forEach(function (s) { (isTodaySession(s) || isFutureSession(s) ? upcoming : past).push(s); });
    upcoming.sort(function (a, b) { return cmpSessionDate(a, b); });    // soonest first
    past.sort(function (a, b) { return cmpSessionDate(b, a); });        // most recent first
    // The Upcoming / Past sections ALWAYS render when there are any sessions
    // (Doug's 2026-07-16 ruling — the old "only when both groups are big
    // enough" heuristic made the split appear on some records and not others).
    if (!feed.length) return;
    box.appendChild(feedLabel("Upcoming"));
    if (upcoming.length) upcoming.forEach(function (s) { box.appendChild(sessionCard(s)); });
    else box.appendChild(feedEmpty("No upcoming sessions scheduled."));
    box.appendChild(feedLabel("Past"));
    if (past.length) past.forEach(function (s) { box.appendChild(sessionCard(s)); });
    else box.appendChild(feedEmpty("No past sessions yet."));
  }

  function feedLabel(text) {
    var d = document.createElement("div"); d.className = "sx__feed-label"; d.textContent = text; return d;
  }
  function feedEmpty(text) {
    var d = document.createElement("div"); d.className = "sx__feed-none sx__muted"; d.textContent = text; return d;
  }

  // One session-summary card per the standard.
  function sessionCard(s) {
    var scls = statusClass(s.status);
    var future = isFutureSession(s);
    var card = document.createElement("div");
    // Temporal state on the whole card (not just the header band) so an
    // upcoming session reads as distinct top-to-bottom — the header tint alone
    // left the notes body identical to a past card.
    card.className = "sx__scard " + (isTodaySession(s) ? "sx__scard--today" : future ? "sx__scard--future" : "sx__scard--past");

    var head = document.createElement("div");
    head.className = "sx__scard-head " + (isTodaySession(s) ? "is-today" : future ? "is-future" : "is-past");
    var date = document.createElement("span"); date.className = "sx__scard-date";
    date.textContent = fmtSessionDate(s.dateStart); date.title = s.dateStart || "";  // ISO in tooltip
    head.appendChild(date);
    var dur = fmtDuration(sessionDurationSeconds(s));
    if (dur) { var du = document.createElement("span"); du.className = "sx__scard-dur"; du.textContent = dur; head.appendChild(du); }
    if (s.sessionType) { var tc = document.createElement("span"); tc.className = "sx__chip-type"; tc.textContent = s.sessionType; head.appendChild(tc); }
    if (s.status) { var sc = document.createElement("span"); sc.className = "sx__chip-status sx__chip-" + scls; sc.textContent = s.status; head.appendChild(sc); }
    var custom = customSessionTitle(s.name);
    if (custom) { var t = document.createElement("span"); t.className = "sx__scard-title"; t.textContent = custom; head.appendChild(t); }
    var acts = document.createElement("span"); acts.className = "sx__scard-acts";
    acts.appendChild(scardBtn("View", function () { openSessionView(s.id); }));
    acts.appendChild(scardBtn("Edit", function () { openEditor(s.id); }));
    head.appendChild(acts);
    card.appendChild(head);

    var body = document.createElement("div"); body.className = "sx__scard-body";
    var att = document.createElement("div"); att.className = "sx__scard-att";
    var al = document.createElement("div"); al.className = "sx__scard-att-l"; al.textContent = "Attendees"; att.appendChild(al);
    var names = s.attendees || [];
    if (names.length) { names.forEach(function (n) { var a = document.createElement("div"); a.className = "sx__scard-att-n"; a.textContent = n; att.appendChild(a); }); }
    else { var none = document.createElement("div"); none.className = "sx__scard-att-n sx__muted"; none.textContent = "—"; att.appendChild(none); }
    body.appendChild(att);

    var notes = document.createElement("div"); notes.className = "sx__scard-notes";
    var hasNotes = s.notes && String(s.notes).trim() !== "";
    var hasNext = s.nextSteps && String(s.nextSteps).trim() !== "";
    if (hasNotes) {
      var nb = document.createElement("div"); nb.className = "sx__scard-notebody is-clamped";
      nb.innerHTML = sanitizeHtml(String(s.notes)); notes.appendChild(nb);
    } else {
      var copy = emptyNoteCopy(scls);
      if (copy) { var em = document.createElement("p"); em.className = "sx__scard-empty"; em.textContent = copy; notes.appendChild(em); }
    }
    if (hasNext) notes.appendChild(nextStepsCallout(s.nextSteps));
    body.appendChild(notes);
    card.appendChild(body);
    return card;
  }

  function scardBtn(label, fn) {
    var b = document.createElement("button"); b.type = "button"; b.className = "sx__scard-btn"; b.textContent = label;
    b.addEventListener("click", fn); return b;
  }
  function nextStepsCallout(html) {
    var box = document.createElement("div"); box.className = "sx__scallout";
    var l = document.createElement("span"); l.className = "sx__scallout-l"; l.textContent = "Next steps";
    var b = document.createElement("div"); b.className = "sx__scallout-b"; b.innerHTML = sanitizeHtml(String(html));
    box.appendChild(l); box.appendChild(b); return box;
  }
  // Auto-generated titles look like "YYYY-MM-DD - <parent>" — not shown (they
  // duplicate the date). A mentor's custom title is shown in the header.
  function customSessionTitle(name) {
    if (!name) return null;
    return /^\d{4}-\d{2}-\d{2}\s*-\s*/.test(String(name)) ? null : name;
  }
  function emptyNoteCopy(cls) {
    if (cls === "scheduled") return "Scheduled. Notes are recorded when the session is held.";
    if (cls === "cancelled" || cls === "noshow") return null;  // no empty-state copy
    return "No notes recorded for this session.";              // completed / other
  }

  // --- session status + date helpers (Session Summary Display Standard) ---
  function statusClass(status) {
    var s = String(status || "").toLowerCase().replace(/[^a-z]/g, "");
    if (s === "scheduled" || s === "planned") return "scheduled";
    if (s === "completed" || s === "held" || s === "done") return "completed";
    if (s === "cancelled" || s === "canceled") return "cancelled";
    if (s === "noshow") return "noshow";
    return "other";
  }
  // Parse the CRM's "YYYY-MM-DD HH:MM:SS" as UTC (EspoCRM's API speaks UTC),
  // so the resulting Date renders in the viewer's local timezone — keeping the
  // app, the EspoCRM UI, and calendar events synced from the CRM in agreement.
  // A date-only "YYYY-MM-DD" stays a local calendar date (no day shift).
  function pad2(n) { return (n < 10 ? "0" : "") + n; }
  function parseNaive(v) {
    if (!v) return null;
    var m = String(v).replace("T", " ").match(/^(\d{4})-(\d{2})-(\d{2})(?:[ ](\d{2}):(\d{2}))?/);
    if (!m) return null;
    if (m[4] == null) return new Date(+m[1], +m[2] - 1, +m[3]);
    return new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]));
  }
  // Mirrors the server's past-date guard (sessions/gcal.py): a session
  // recorded after the fact never creates a calendar event, so the pre-save
  // invite prompt must not ask about invitations that won't be sent.
  function startsInPast(stamp) {
    var d = parseNaive(stamp);
    return d != null && d.getTime() < Date.now() - 5 * 60000;
  }
  function isFutureSession(s) {
    if (statusClass(s.status) !== "scheduled") return false;
    var d = parseNaive(s.dateStart);
    return d != null && d.getTime() >= Date.now();
  }
  // "Scheduled for today" — the viewer's LOCAL today (parseNaive already
  // converts the CRM's UTC stamp). A 9 AM session still counts at 5 PM: it
  // needs attention (notes, status) until its status moves off Scheduled.
  function isTodayLocal(stamp) {
    var d = parseNaive(stamp);
    if (!d) return false;
    var n = new Date();
    return d.getFullYear() === n.getFullYear() && d.getMonth() === n.getMonth() && d.getDate() === n.getDate();
  }
  function isTodaySession(s) {
    return statusClass(s.status) === "scheduled" && isTodayLocal(s.dateStart);
  }
  function cmpSessionDate(a, b) {
    var da = parseNaive(a.dateStart), db = parseNaive(b.dateStart);
    return (da ? da.getTime() : 0) - (db ? db.getTime() : 0);
  }
  // --- duration (CRM-virtual: dateEnd − dateStart, in seconds) ---
  // Preset choices mirroring the CRM duration field's options; used only when
  // the live metadata options aren't available.
  // Duration helpers now live in the shared control (frontend/shared/datetime.js)
  // so the session and event editors cannot drift apart. Thin wrappers keep the
  // call sites below unchanged.
  var DURATION_OPTIONS = window.CBMDateTime.DURATION_OPTIONS;
  function sessionDurationSeconds(s) {
    return window.CBMDateTime.durationBetween(s && s.dateStart, s && s.dateEnd);
  }
  function fmtDuration(secs) { return window.CBMDateTime.formatDuration(secs); }
  // "YYYY-MM-DD HH:MM:SS" (UTC) + seconds → same format, still UTC (the result
  // goes back to the CRM as dateEnd).
  function stampPlusSeconds(stamp, secs) {
    return window.CBMDateTime.endStamp(stamp, secs);
  }

  // "Weekday, Month D — h:mm AM/PM"; year appended only when not the current year.
  // weekdayStyle: "long" (default, e.g. Monday) or "short" (e.g. Mon).
  function fmtSessionDate(v, weekdayStyle) {
    var d = parseNaive(v); if (!d) return "—";
    var opts = { weekday: weekdayStyle || "long", month: "long", day: "numeric" };
    if (d.getFullYear() !== new Date().getFullYear()) opts.year = "numeric";
    return d.toLocaleDateString(undefined, opts) + " — " +
           d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  }

  function tag(text, kind) {
    var s = document.createElement("span"); s.className = "sx__tag sx__tag--" + kind; s.textContent = text; return s;
  }

  // --- Documents tab (Google Drive, DOC-MGMT Phases 1+2) -----------------------
  // ENABLED (config.docsEnabled, GDRIVE_DOCS server-side): list this record's
  // documents from the app's metadata table + upload new files to the shared
  // drive. DISABLED: a "coming soon" placeholder. Phase 2: View streams the
  // bytes through the app proxy into an in-app overlay (PDFs/images/text;
  // Google-native files arrive as exported PDF); the proxy URL is versioned by
  // modifiedTime and served immutable, so the BROWSER is the cache (DOC-06);
  // a lazy refresh re-syncs modifiedTimes after the metadata render (DOC-02).
  // Archive/Restore (DOC-07, Phase 3): soft delete — the file moves to the
  // record folder's /_Archived subfolder and the row leaves the default
  // list; the "Include archived" toggle reveals archived rows.

  var docTypes = [];        // upload doc-type choices (from the list endpoint)
  var docMaxMb = 0;         // server upload size cap (from the list endpoint)
  var pendingDocFile = null;  // the picked File awaiting its doc type + confirm

  function docsOn() { return !!(config && config.docsEnabled); }

  function renderDocuments() {
    hide($("docsError")); hide($("docsNotice"));
    resetDocPending();
    docArchived = false;
    if (!docsOn()) {
      $("docPickBtn").hidden = true;
      gridOff("docsTable");
      show($("noDocs"));
      return;
    }
    hide($("noDocs"));
    $("docPickBtn").hidden = false;
    loadDocuments();
  }

  // The "Include archived" choice (the toolbar's Options) rides every
  // list/refresh call as a query param, so the server returns exactly the
  // rows it asks for.
  function docListQuery() { return docArchived ? "?includeArchived=true" : ""; }

  async function loadDocuments() {
    if (!currentDetail) return;
    $("docsBody").innerHTML = "";
    gridWait("docsTable");
    try {
      var res = await busyOver("docsTable", api("/records/" + encodeURIComponent(currentDetail.id) + "/documents" + docListQuery()));
      docTypes = res.docTypes || [];
      docMaxMb = res.maxFileMb || docMaxMb;
      renderDocumentRows(res.documents || []);
      // DOC-02 completion: re-sync modifiedTimes from Drive AFTER the metadata
      // render (never blocks it). Best-effort — a failure leaves the list as is.
      if ((res.documents || []).length) refreshDocumentTimes();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      $("docsError").textContent = e.message; show($("docsError"));
    }
  }

  async function refreshDocumentTimes() {
    if (!currentDetail) return;
    var forId = currentDetail.id;
    try {
      var res = await api(
        "/records/" + encodeURIComponent(forId) + "/documents/refresh" + docListQuery(),
        { method: "POST" }
      );
      // The user may have moved to another record while Drive was queried.
      if (!currentDetail || currentDetail.id !== forId) return;
      docTypes = res.docTypes || docTypes;
      renderDocumentRows(res.documents || []);
    } catch (e) { /* lazy refresh is best-effort; the metadata render stands */ }
  }

  function renderDocumentRows(rows) {
    var body = $("docsBody"); body.innerHTML = "";
    rows.forEach(function (d) {
      var archived = d.status === "archived";
      var tr = document.createElement("tr");
      if (archived) tr.className = "sx__doc-archived-row";
      var c0 = document.createElement("td"); c0.className = "sx__doc-file"; c0.textContent = d.filename || "—";
      if (archived) c0.appendChild(tag("Archived", "flag"));
      if (d.changedInDrive) c0.appendChild(tag("Updated in Drive", "flag"));
      var c1 = document.createElement("td"); if (d.docType) c1.appendChild(tag(d.docType, "type"));
      var c2 = document.createElement("td"); c2.textContent = d.uploadedBy || "—";
      var c3 = document.createElement("td"); c3.textContent = fmtSessionDate(d.uploadedAt, "short"); c3.setAttribute("data-sort", d.uploadedAt || "");
      var c4 = document.createElement("td"); c4.className = "sx__doc-acts";
      ["View", "Download", "Open in Drive", archived ? "Restore" : "Archive"].forEach(function (label) {
        var b = document.createElement("button");
        b.type = "button"; b.className = "cbm-button cbm-button--secondary sx__sm";
        b.textContent = label;
        // View (DOC-03), Download (the original bytes — opens in the locally
        // installed app), Open in Drive (DOC-05), and Archive/Restore
        // (DOC-07) are all live.
        if (label === "View") {
          b.addEventListener("click", function () { openDocViewer(d); });
        } else if (label === "Download") {
          b.title = "Download the original file — open it with the application installed for its type";
          b.addEventListener("click", function () { downloadDoc(d); });
        } else if (label === "Open in Drive") {
          // Never disabled: with no Drive address the press says why.
          b.addEventListener("click", function () {
            if (d.webViewLink) { window.open(d.webViewLink, "_blank", "noopener"); return; }
            notice("docsNotice", "“" + (d.filename || "This file") + "” has no Google Drive address on record, so it cannot be opened in Drive. Use View or Download instead.", "error");
          });
        } else if (label === "Archive" || label === "Restore") {
          var action = archived ? "restore" : "archive";
          b.title = archived
            ? "Move the file back to the record folder and the row back to the list"
            : "Move the file to the record's _Archived folder — it leaves this list but is never deleted";
          b.addEventListener("click", function () { lifecycleDoc(d, action, b); });
        }
        c4.appendChild(b);
      });
      tr.appendChild(c0); tr.appendChild(c1); tr.appendChild(c2); tr.appendChild(c3); tr.appendChild(c4);
      body.appendChild(tr);
    });
    gridDrawn("docsTable");
  }

  // Archive/Restore with the product's two-step confirm (the Details-tab
  // Remove precedent): first click arms the button, second click acts;
  // the armed state disarms itself after a few seconds.
  function lifecycleDoc(d, action, btn) {
    var idle = action === "archive" ? "Archive" : "Restore";
    // A press while the request runs starts nothing and says so (UI-8, #147).
    if (CBMBusy.held(btn, function () {
      notice("docsNotice", action === "archive" ? "Still archiving the document." : "Still restoring the document.", "warn");
    })) return;
    if (uiOn() && btn.dataset.confirmed !== "1") {
      uiConfirm((action === "archive" ? "Archive" : "Restore") + " the document " + (d.name || "") + "?",
                action === "archive" ? "Archive document" : "Restore document", action === "archive")
        .then(function (yes) { if (yes) { btn.dataset.armed = "1"; btn.dataset.confirmed = "1"; lifecycleDoc(d, action, btn); } });
      return;
    }
    if (!uiOn() && btn.dataset.armed !== "1") {
      btn.dataset.armed = "1";
      btn.textContent = "Really " + action + "?";
      setTimeout(function () {
        if (btn.isConnected && btn.dataset.armed === "1") {
          btn.dataset.armed = ""; btn.textContent = idle;
        }
      }, 4000);
      return;
    }
    btn.dataset.confirmed = ""; btn.dataset.armed = "";
    var free = CBMBusy.hold(btn);
    btn.textContent = idle === "Archive" ? "Archiving…" : "Restoring…";
    hide($("docsError")); hide($("docsNotice"));
    api(
      "/records/" + encodeURIComponent(currentDetail.id) + "/documents/" +
      encodeURIComponent(d.id) + "/" + action,
      { method: "POST" }
    ).then(function () {
      notice("docsNotice", action === "archive" ? "Document archived." : "Document restored.", "success");
      loadDocuments();
    }).catch(function (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("docsNotice", e.message, "error");
      loadDocuments();  // re-render — the row's true state may have changed
    }).finally(free);
  }

  // --- in-app document viewer (DOC-03/04/06) ---------------------------------

  // Google-native editor formats have no native bytes; the proxy serves them
  // as exported PDF (DOC-04), so they render in the PDF frame.
  var GOOGLE_NATIVE_MIMES = {
    "application/vnd.google-apps.document": true,
    "application/vnd.google-apps.spreadsheet": true,
    "application/vnd.google-apps.presentation": true,
  };
  // Office formats also arrive as PDF — the server converts on view
  // (copy-as-Google-format → export → delete temp; the stored file is
  // untouched). Keep in sync with core/gdrive.OFFICE_CONVERT_MIMES.
  var OFFICE_VIEW_MIMES = {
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

  function docContentUrl(d) {
    // Versioned by modifiedTime: the response is immutable per URL, so the
    // browser caches the bytes and a Drive edit (new modifiedTime after the
    // lazy refresh) busts the cache automatically (DOC-06).
    return API + "/records/" + encodeURIComponent(currentDetail.id) +
      "/documents/" + encodeURIComponent(d.id) + "/content?v=" +
      encodeURIComponent(d.modifiedTime || "");
  }

  function docViewMode(d) {
    var mime = (d.mimeType || "").toLowerCase();
    if (mime === "application/pdf" || GOOGLE_NATIVE_MIMES[mime] ||
        OFFICE_VIEW_MIMES[mime] || mime === "text/plain") return "frame";
    if (mime.indexOf("image/") === 0) return "image";
    return "none";  // anything else (zip, video, …) — Open in Drive fallback
  }

  // The Download action: the stored file's EXACT bytes (formulas and all —
  // no PDF conversion), as an attachment. Google-native files export to
  // their Office equivalent (Sheets → .xlsx), like Drive's own Download.
  function downloadDoc(d) {
    var a = document.createElement("a");
    a.href = docContentUrl(d) + "&original=true";
    document.body.appendChild(a); a.click(); a.remove();
  }

  function docViewerFallback(d, failed) {
    var wrap = document.createElement("div"); wrap.className = "sx__docview-fallback";
    var p = document.createElement("p");
    p.textContent = failed
      ? "The document couldn't be loaded — try again, or use Open in Drive."
      : ("This file type can't be previewed in the app" +
         (d.webViewLink ? " — use Open in Drive to view it." : "."));
    wrap.appendChild(p);
    if (d.webViewLink) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "cbm-button";
      b.textContent = "Open in Drive";
      b.addEventListener("click", function () {
        window.open(d.webViewLink, "_blank", "noopener");
      });
      wrap.appendChild(b);
    }
    return wrap;
  }

  function openDocViewer(d) {
    var body = $("docModalBody"); body.innerHTML = "";
    $("docModalKind").textContent = d.docType || "Document";
    $("docModalTitle").textContent = d.filename || "Document";
    var driveBtn = $("docModalDrive");
    // "Download original" in the viewer header (created here, not in the
    // HTML): what the viewer SHOWS may be a PDF rendering (Office /
    // Google-native), so the browser PDF viewer's own download button saves
    // the rendering — this one always yields the stored file's exact bytes.
    var dlBtn = $("docModalDownload");
    if (!dlBtn) {
      dlBtn = document.createElement("button");
      dlBtn.type = "button"; dlBtn.id = "docModalDownload";
      dlBtn.className = "cbm-button cbm-button--secondary sx__sm";
      dlBtn.textContent = "Download original";
      driveBtn.parentNode.insertBefore(dlBtn, driveBtn);
    }
    dlBtn.onclick = function () { downloadDoc(d); };
    driveBtn.hidden = !d.webViewLink;
    driveBtn.onclick = d.webViewLink ? function () {
      window.open(d.webViewLink, "_blank", "noopener");
    } : null;
    var mode = docViewMode(d);
    if (mode === "image") {
      var img = document.createElement("img");
      img.className = "sx__docview-img"; img.alt = d.filename || "Document";
      img.addEventListener("error", function () {
        body.innerHTML = ""; body.appendChild(docViewerFallback(d, true));
      });
      img.src = docContentUrl(d);
      body.appendChild(img);
    } else if (mode === "frame") {
      var frame = document.createElement("iframe");
      frame.className = "sx__docview-frame"; frame.title = d.filename || "Document";
      frame.src = docContentUrl(d);
      body.appendChild(frame);
    } else {
      body.appendChild(docViewerFallback(d, false));
    }
    show($("docModal"));
  }

  function closeDocViewer() {
    hide($("docModal"));
    $("docModalBody").innerHTML = "";  // stop the PDF plugin / drop the bytes
  }

  $("docModalClose").addEventListener("click", closeDocViewer);
  $("docModalBackdrop").addEventListener("click", closeDocViewer);

  function resetDocPending() {
    pendingDocFile = null;
    $("docFile").value = "";
    hide($("docPending"));
    $("docUploadBtn").textContent = "Upload";
  }

  // XHR (not fetch) so the upload reports progress — a large file on a slow
  // uplink shows "Uploading… N%" instead of an inscrutable frozen button. A
  // connection that dies mid-upload gets a plain-language message, never a
  // silent reset.
  function docXhrUpload(url, file, onProgress) {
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

  $("docPickBtn").addEventListener("click", function () { $("docFile").click(); });
  $("docCancelBtn").addEventListener("click", resetDocPending);
  $("docFile").addEventListener("change", function () {
    var f = this.files && this.files[0];
    if (!f) return;
    hide($("docsError")); hide($("docsNotice"));
    // Size gate BEFORE any upload starts: the server enforces the same cap,
    // but a clear immediate message beats a long doomed upload.
    if (docMaxMb && f.size > docMaxMb * 1024 * 1024) {
      this.value = "";
      notice("docsNotice", "“" + f.name + "” is " +
        (f.size / (1024 * 1024)).toFixed(1) + " MB — the upload limit is " +
        docMaxMb + " MB.", "error");
      return;
    }
    pendingDocFile = f;
    $("docPendingName").textContent = f.name;
    var sel = $("docTypeSelect"); sel.innerHTML = "";
    docTypes.forEach(function (t) {
      var o = document.createElement("option"); o.value = t; o.textContent = t; sel.appendChild(o);
    });
    show($("docPending"));
  });
  $("docUploadBtn").addEventListener("click", async function () {
    if (!pendingDocFile || !currentDetail) return;
    var f = pendingDocFile;
    var btn = $("docUploadBtn");
    if (CBMBusy.held(btn, function () { notice("docsNotice", "Still uploading the document.", "warn"); })) return;
    var free = CBMBusy.hold(btn);
    btn.textContent = "Uploading…";
    hide($("docsError")); hide($("docsNotice"));
    try {
      // Raw bytes (not JSON) — filename/docType ride as query params, the MIME
      // type as the Content-Type header.
      await docXhrUpload(
        API + "/records/" + encodeURIComponent(currentDetail.id) + "/documents" +
        "?filename=" + encodeURIComponent(f.name) +
        "&docType=" + encodeURIComponent($("docTypeSelect").value || ""),
        f,
        function (pct) { btn.textContent = "Uploading… " + pct + "%"; }
      );
      resetDocPending();
      notice("docsNotice", "Document uploaded.", "success");
      loadDocuments();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      btn.textContent = "Upload";
      // The notice bar sits ABOVE the table and scrolls itself into view —
      // failures must never be silent (or hidden below the fold).
      notice("docsNotice", e.message, "error");
    } finally { free(); }
  });

  // --- Communications tab -----------------------------------------------------
  // Two modes, switched by config.commsEnabled (GMAIL_SYNC server-side):
  //  * ENABLED: real conversations from the CRM (synced from the managers'
  //    Gmail — prds/communications-gmail-integration.md): conversation list →
  //    thread view (two-zone bodies, optional AI summary) → reply/compose →
  //    curation (remove / add-by-search).
  //  * DISABLED: the original sample-data scaffold so the layout stays
  //    reviewable before the integration is switched on.

  function commsOn() { return !!(config && config.commsEnabled); }

  // The conversation list is a shared grid; its head is built once and kept
  // across tab revisits so the widths survive.
  var convRows = [];
  var CONV_COLUMNS = [
    { key: "status", label: "Status" },
    { key: "participants", label: "Participants" },
    { key: "subject", label: "Conversation" },
    { key: "lastMessageAt", label: "Last activity" }
  ];

  function buildConvHead() {
    var head = $("inboxHead");
    if (head.dataset.built === "conv") return;
    head.dataset.built = "conv";
    head.innerHTML = "";
    CONV_COLUMNS.forEach(function (c) {
      var th = document.createElement("th");
      th.scope = "col"; th.textContent = c.label; th.setAttribute("data-col", c.key);
      head.appendChild(th);
    });
    if (sharedGrids.inboxTable) gridRefresh("inboxTable");
    else fitGrid("inboxTable");
  }

  function renderComms() {
    if (!commsOn()) { renderSampleComms(); return; }
    hide($("commBanner"));
    $("addEmailsBtn").hidden = false;
    hide($("commError"));
    buildConvHead();
    loadConversations();
  }

  async function loadConversations() {
    if (!currentDetail) return;
    // Warm the mailbox/signature cache: Reply All excludes the user's own
    // address, and the compose seeds their signature — both ride /mailbox.
    if (senderMailbox === undefined && commsOn()) {
      api("/mailbox").then(function (r) {
        senderMailbox = (r && r.mailbox) || null;
        senderSignature = (r && r.signature) || "";
      }).catch(function () { /* compose refetches on open */ });
    }
    var body = $("inboxBody"); body.innerHTML = "";
    gridWait("inboxTable");
    try {
      var res = await busyOver("inboxTable", api("/records/" + encodeURIComponent(currentDetail.id) + "/conversations"));
      convRows = res.conversations || [];
      renderConversationRows(convRows);
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      $("commError").textContent = e.message; show($("commError"));
    }
  }

  function convSortVal(c, k) {
    if (k === "lastMessageAt") return c.lastMessageAt || "";  // UTC stamps compare as strings
    return (c[k] || "").toString().toLowerCase();
  }

  function renderConversationRows(rows) {
    var body = $("inboxBody"); body.innerHTML = "";
    rows = gridOrder("inboxTable", rows.slice(), convSortVal);
    rows.forEach(function (c) {
      var tr = document.createElement("tr");
      // Unread (this user hasn't opened it since the last message) reads bold
      // with the classic inbox dot; opening the thread clears it.
      tr.className = "sx__inbox-row" + (c.unread ? " is-unread" : "");
      tr.tabIndex = 0; tr.setAttribute("role", "button");

      var c0 = document.createElement("td"); c0.className = "sx__inbox-dir";
      if (c.status) c0.appendChild(tag(c.status, c.status === "Open" ? "status" : "type"));
      if (c.bounced) {
        var bn = document.createElement("span"); bn.className = "sx__chip-bounced";
        bn.textContent = "✕ delivery failed";
        bn.title = "The newest message is a bounce — the last email did NOT reach the recipient.";
        c0.appendChild(bn);
      } else if (c.awaitingReply) {
        var aw = document.createElement("span"); aw.className = "sx__chip-awaiting";
        aw.textContent = "Awaiting reply"; aw.title = "The last message is from them — the ball is in your court.";
        c0.appendChild(aw);
      }

      var c1 = document.createElement("td"); c1.className = "sx__inbox-party";
      c1.textContent = c.participants || "—";

      var c2 = document.createElement("td"); c2.className = "sx__inbox-subj";
      var subj = document.createElement("span"); subj.className = "sx__inbox-subject";
      subj.textContent = (c.subject || "(no subject)") + (c.messageCount ? " (" + c.messageCount + ")" : "");
      var sn = document.createElement("span"); sn.className = "sx__inbox-snippet";
      sn.textContent = snippet(c.summary || "", 110);
      c2.appendChild(subj); c2.appendChild(sn);

      var c3 = document.createElement("td"); c3.className = "sx__inbox-date";
      c3.textContent = fmtSessionDate(c.lastMessageAt, "short");

      tr.appendChild(c0); tr.appendChild(c1); tr.appendChild(c2); tr.appendChild(c3);
      tr.addEventListener("click", function () { viewConversation(c.id); });
      tr.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); viewConversation(c.id); } });
      body.appendChild(tr);
    });
    gridDrawn("inboxTable");
    updateCommTabBadge();
  }

  // The Communications tab button carries the record's unread count.
  function updateCommTabBadge() {
    var btn = document.querySelector('[data-dtab="communications"]');
    if (!btn) return;
    var label = "Communications";
    ((config && config.detailTabs) || []).forEach(function (t) {
      if (t.key === "communications") label = t.label || label;
    });
    var n = convRows.filter(function (c) { return c.unread; }).length;
    btn.textContent = n ? label + " (" + n + ")" : label;
  }

  // Per-message attachment chips (email-quality §3.1): filed/duplicate link
  // to the record's Documents copy; too_large/failed/excluded say so and point
  // at View original (the bytes are always one click away there).
  function attachmentChips(m, c, convId) {
    var wrap = document.createElement("div"); wrap.className = "sx__msg-atts";
    (m.attachments || []).forEach(function (a) {
      var label = "📎 " + (a.filename || "attachment") +
        (a.size ? " (" + fmtBytes(a.size) + ")" : "");
      if ((a.status === "filed" || a.status === "duplicate") && a.documentId && currentDetail) {
        var link = document.createElement("a");
        link.className = "sx__att-chip";
        link.href = API + "/records/" + encodeURIComponent(currentDetail.id) +
          "/documents/" + encodeURIComponent(a.documentId) + "/content?v=email";
        link.target = "_blank"; link.rel = "noopener";
        link.textContent = label;
        link.title = a.status === "duplicate"
          ? "This file was already in Documents — the chip opens the existing copy."
          : "Filed in this record's Documents tab — click to view.";
        wrap.appendChild(link);
      } else {
        var span = document.createElement("span");
        span.className = "sx__att-chip sx__att-chip--muted";
        span.textContent = label + (a.status === "too_large"
          ? " — too large to file"
          : a.status === "excluded"
            ? " — not filed (excluded file type)"
            : " — not filed yet");
        span.title = "Use View original to see the message with this attachment.";
        wrap.appendChild(span);
      }
    });
    return wrap;
  }

  // View original (email-quality §3.2): the complete message as it arrived —
  // real formatting + inline images — fetched from the source mailbox and
  // rendered in a sandboxed iframe (styles isolated, scripts blocked).
  async function viewOriginal(m, c, convId) {
    var body = $("commModalBody");
    $("commModalTitle").textContent = (c.subject || "(no subject)") + " — original";
    body.innerHTML = "<p class='sx__muted'>Loading the original message…</p>";
    var foot = $("commModalFoot"); foot.innerHTML = "";
    var back = document.createElement("button"); back.type = "button";
    back.className = "cbm-button cbm-button--secondary";
    back.textContent = "← Back to conversation";
    back.addEventListener("click", function () { viewConversation(convId); });
    foot.appendChild(back);
    try {
      var o = await api("/communications/" + encodeURIComponent(m.id) + "/original");
    } catch (e) {
      if (e.status === 401) { closeComm(); showLogin(); return; }
      body.innerHTML = "";
      var p = document.createElement("p"); p.className = "form-error";
      p.textContent = e.message; body.appendChild(p);
      return;
    }
    body.innerHTML = "";
    var meta = document.createElement("div"); meta.className = "sx__orig-meta";
    [["From", o.from || o.fromAddress], ["To", o.to], ["Cc", o.cc],
     ["Date", fmtSessionDate(o.sentAt, "short")], ["Subject", o.subject]
    ].forEach(function (pair) {
      if (!pair[1]) return;
      var row = document.createElement("div");
      var l = document.createElement("span"); l.className = "sx__orig-l";
      l.textContent = pair[0] + ": ";
      var v = document.createElement("span"); v.textContent = pair[1];
      row.appendChild(l); row.appendChild(v); meta.appendChild(row);
    });
    body.appendChild(meta);
    var atts = (o.attachments || []).filter(function (a) { return !a.inline; });
    if (atts.length) {
      var al = document.createElement("div"); al.className = "sx__orig-atts";
      al.textContent = "Attachments: " + atts.map(function (a) {
        return (a.filename || "attachment") + (a.size ? " (" + fmtBytes(a.size) + ")" : "");
      }).join(", ");
      body.appendChild(al);
    }
    var frame = document.createElement("iframe");
    frame.className = "sx__orig-frame";
    frame.setAttribute("sandbox", "allow-same-origin allow-popups allow-popups-to-escape-sandbox");
    frame.srcdoc = "<!doctype html><html><head><style>" +
      "body{margin:12px;font-family:Arial,Helvetica,sans-serif;color:#222;background:#fff;word-break:break-word}" +
      "img{max-width:100%}" +
      "</style><base target=\"_blank\"></head><body>" +
      (o.bodyHtml || "<p>(no content)</p>") + "</body></html>";
    body.appendChild(frame);
  }

  // ?tab=communications&conversation=<id> opens that conversation's window,
  // with its Reply buttons, as the record page opens (the home page's Needs
  // you Email rows and My Email's "reply there" button link here; Doug,
  // 11-19-26: a reply within one or two clicks). Once per page load: the
  // record re-renders after a save and must not reopen it.
  var linkedConversationDone = false;
  function openLinkedConversation(wantTab) {
    if (linkedConversationDone || wantTab !== "communications" || !commsOn()) return;
    linkedConversationDone = true;
    var id = new URLSearchParams(location.search).get("conversation");
    if (id) viewConversation(id);
  }

  async function viewConversation(convId) {
    openComm("Conversation", "Loading…");
    var body = $("commModalBody");
    try {
      // parentId scopes the per-message attachment chips to THIS record's
      // filed documents (filings are per record).
      var c = await api("/conversations/" + encodeURIComponent(convId) +
        (currentDetail ? "?parentId=" + encodeURIComponent(currentDetail.id) : ""));
    } catch (e) {
      if (e.status === 401) { closeComm(); showLogin(); return; }
      body.innerHTML = ""; var p = document.createElement("p"); p.className = "form-error";
      p.textContent = e.message; body.appendChild(p); return;
    }
    $("commModalTitle").textContent = c.subject || "(no subject)";
    body.innerHTML = "";
    // The server stamped this thread read on the fetch — reflect it locally.
    convRows.forEach(function (r) { if (r.id === convId) r.unread = false; });
    renderConversationRows(convRows);

    // Optional AI summary block (empty when the summary layer is off).
    if (c.summary || (c.actionItems || []).length) {
      var sum = document.createElement("div"); sum.className = "sx__conv-summary";
      if (c.status) sum.appendChild(tag(c.status, c.status === "Open" ? "status" : "type"));
      if (c.summary) { var st = document.createElement("p"); st.textContent = c.summary; sum.appendChild(st); }
      if ((c.actionItems || []).length) {
        var cal = document.createElement("div"); cal.className = "sx__scallout";
        var l = document.createElement("span"); l.className = "sx__scallout-l"; l.textContent = "Action items";
        var b = document.createElement("div"); b.className = "sx__scallout-b";
        var ul = document.createElement("ul");
        c.actionItems.forEach(function (a) { var li = document.createElement("li"); li.textContent = a; ul.appendChild(li); });
        b.appendChild(ul); cal.appendChild(l); cal.appendChild(b); sum.appendChild(cal);
      }
      body.appendChild(sum);
    }

    var lastInbound = null;
    var msgs = c.messages || [];
    msgs.forEach(function (m, i) {
      if (m.direction === "Inbound" && !m.bounce) lastInbound = m;
      if (i === 0) body.appendChild(CBMConversation.startedDivider(m, {
        fmtWhen: function (v) { return fmtSessionDate(v, "short"); },
      }));
      // A delivery-status bounce reads as "your send did NOT arrive" — the red
      // treatment, never an ordinary received message. Leading with WHO wrote
      // it (a mentor and co-mentor can both send on the same engagement) is now
      // the shared card's job — see conversation.js.
      body.appendChild(CBMConversation.messageCard(m, {
        sanitizeHtml: sanitizeHtml,
        fmtWhen: function (v) { return fmtSessionDate(v, "short"); },
        gmailMailbox: senderMailbox || null,
        onViewOriginal: function (mm) { viewOriginal(mm, c, convId); },
        attachmentsNode: function (mm) {
          return (mm.attachments || []).length ? attachmentChips(mm, c, convId) : null;
        },
      }));
    });
    if (!msgs.length) {
      var none = document.createElement("p"); none.className = "sx__muted";
      none.textContent = "No messages stored for this conversation."; body.appendChild(none);
    }

    var foot = $("commModalFoot"); foot.innerHTML = "";
    // The message being answered rides into the compose as a quoted block, so
    // the writer still sees what they're replying to (the compose replaces
    // this thread view in the modal).
    var lastMsg = (c.messages || [])[(c.messages || []).length - 1] || null;
    var quoteSrc = lastInbound || lastMsg;
    function quoteOf(m) {
      if (!m || !m.bodyHtml) return null;
      return {
        html: m.bodyHtml,
        from: m.from || m.fromAddress || "",
        date: m.sentAt || "",
      };
    }
    // Every address seen on the thread (senders + To + Cc), minus the user's
    // own mailbox — the Reply All recipient set.
    function threadParticipants() {
      var seen = {}, out = [];
      (c.messages || []).forEach(function (m) {
        [m.fromAddress].concat(
          String(m.to || "").split(/[,;]+/),
          String(m.cc || "").split(/[,;]+/)
        ).forEach(function (a) {
          a = extractEmail(a || "").toLowerCase();
          if (!a || a.indexOf("@") === -1 || seen[a]) return;
          if (senderMailbox && a === String(senderMailbox).toLowerCase()) return;
          seen[a] = 1; out.push(a);
        });
      });
      return out;
    }
    function openReply(toList) {
      composeMessage({
        to: toList.join(", "),
        subject: replySubject(c.subject),
        replyToId: lastInbound ? lastInbound.id : null,
        quote: quoteOf(quoteSrc),
        backToConv: convId,
      });
    }
    var reply = document.createElement("button"); reply.type = "button"; reply.className = "cbm-button";
    reply.textContent = "↩ Reply";
    reply.addEventListener("click", function () {
      openReply(lastInbound && lastInbound.fromAddress ? [lastInbound.fromAddress] : []);
    });
    foot.appendChild(reply);
    var participants = threadParticipants();
    if (participants.length > 1) {
      var replyAll = document.createElement("button"); replyAll.type = "button";
      replyAll.className = "cbm-button cbm-button--secondary";
      replyAll.textContent = "↩ Reply all (" + participants.length + ")";
      replyAll.addEventListener("click", function () { openReply(participants); });
      foot.appendChild(replyAll);
    }
    // Forward the latest message to someone new: nobody pre-selected, the
    // message rides along as a forwarded block (headers + body).
    if (lastMsg && lastMsg.bodyHtml) {
      var fwd = document.createElement("button"); fwd.type = "button";
      fwd.className = "cbm-button cbm-button--secondary"; fwd.textContent = "↪ Forward";
      fwd.addEventListener("click", function () {
        var s = String(c.subject || "");
        composeMessage({
          subject: /^fwd:/i.test(s) ? s : "Fwd: " + s,
          forward: {
            html: lastMsg.bodyHtml,
            from: lastMsg.from || lastMsg.fromAddress || "",
            date: lastMsg.sentAt || "",
            to: lastMsg.to || "",
            subject: c.subject || "",
          },
          // The original's real attachments ride along — fetched by the
          // server at send time (§4.1); prefilled as chips on open.
          forwardCommunicationId: lastMsg.id,
          backToConv: convId,
        });
      });
      foot.appendChild(fwd);
    }
    foot.appendChild(removeConversationBtn(convId));
    var close = document.createElement("button"); close.type = "button";
    close.className = "cbm-button cbm-button--secondary"; close.textContent = "Close";
    close.addEventListener("click", closeComm);
    foot.appendChild(close);
  }

  // Two-step "Not related — remove" (no browser confirm dialogs).
  function removeConversationBtn(convId) {
    var btn = document.createElement("button"); btn.type = "button";
    btn.className = "cbm-button cbm-button--secondary"; btn.textContent = "Not related — remove";
    var armed = false;
    btn.addEventListener("click", async function () {
      if (uiOn()) {
        if (!(await uiConfirm("Remove this conversation from the record? It stays in the mailbox.",
                              "Remove conversation", true))) return;
      } else if (!armed) { armed = true; btn.textContent = "Really remove from this record?"; return; }
      btn.disabled = true;
      try {
        await api("/records/" + encodeURIComponent(currentDetail.id) +
                  "/conversations/" + encodeURIComponent(convId) + "/exclude", { method: "POST" });
        closeComm(); loadConversations();
      } catch (e) {
        if (e.status === 401) { closeComm(); showLogin(); return; }
        btn.disabled = false; btn.textContent = e.message;
      }
    });
    return btn;
  }

  // "Add emails…": live search of YOUR mailbox, add a thread to this record.
  function addEmailsDialog() {
    openComm("Add emails", "Find a conversation in your mailbox");
    var body = $("commModalBody");
    var row = document.createElement("div"); row.className = "sx__msg-field";
    var input = document.createElement("input"); input.type = "text"; input.className = "sx__msg-input";
    input.placeholder = "Search your mailbox (sender, subject, words…)";
    var go = document.createElement("button"); go.type = "button"; go.className = "cbm-button"; go.textContent = "Search";
    row.appendChild(input); row.appendChild(go); body.appendChild(row);
    var results = document.createElement("div"); body.appendChild(results);

    async function run() {
      var q = input.value.trim(); if (!q) return;
      results.innerHTML = "<p class='sx__muted'>Searching…</p>";
      try {
        var res = await api("/mailsearch?q=" + encodeURIComponent(q));
        results.innerHTML = "";
        var threads = res.threads || [];
        if (!threads.length) { results.innerHTML = "<p class='sx__muted'>No matching conversations.</p>"; return; }
        threads.forEach(function (t) {
          var card = document.createElement("div"); card.className = "sx__msg-card";
          var head = document.createElement("div"); head.className = "sx__msg-head";
          var who = document.createElement("span"); who.className = "sx__msg-who";
          who.textContent = (t.from || "") + " — " + (t.subject || "(no subject)");
          var when = document.createElement("span"); when.className = "sx__msg-when";
          when.textContent = fmtSessionDate(t.date, "short");
          head.appendChild(who); head.appendChild(when);
          var add = document.createElement("button"); add.type = "button";
          add.className = "cbm-button sx__sm"; add.textContent = "Add to this record";
          add.addEventListener("click", async function () {
            add.disabled = true; add.textContent = "Adding…";
            try {
              await api("/records/" + encodeURIComponent(currentDetail.id) + "/conversations/include", {
                method: "POST", body: JSON.stringify({ gmailThreadId: t.gmailThreadId })
              });
              add.textContent = "Added ✓"; loadConversations();
            } catch (e) {
              if (e.status === 401) { closeComm(); showLogin(); return; }
              add.disabled = false; add.textContent = e.message;
            }
          });
          head.appendChild(add);
          card.appendChild(head);
          var sn = document.createElement("p"); sn.className = "sx__muted"; sn.textContent = t.snippet || "";
          card.appendChild(sn);
          results.appendChild(card);
        });
      } catch (e) {
        if (e.status === 401) { closeComm(); showLogin(); return; }
        results.innerHTML = ""; var p = document.createElement("p"); p.className = "form-error";
        p.textContent = e.message; results.appendChild(p);
      }
    }
    go.addEventListener("click", run);
    input.addEventListener("keydown", function (e) { if (e.key === "Enter") run(); });
    var foot = $("commModalFoot"); foot.innerHTML = "";
    var close = document.createElement("button"); close.type = "button";
    close.className = "cbm-button cbm-button--secondary"; close.textContent = "Close";
    close.addEventListener("click", closeComm);
    foot.appendChild(close);
    input.focus();
  }

  // --- sample-data scaffold (shown until GMAIL_SYNC is enabled) ---------------
  var SAMPLE_MESSAGES = [
    { id: "s1", direction: "received", from: "Pat Rivera <pat.rivera@example.com>",
      to: "mentor@cbmentors.org", subject: "Re: Agenda for our next meeting",
      date: "2026-07-08 14:22:00", unread: true,
      body: "Thanks for sending the agenda over. I had a couple of questions about the marketing plan we discussed — mainly around budget and timing. Could we walk through those first? Looking forward to it." },
    { id: "s2", direction: "sent", from: "mentor@cbmentors.org",
      to: "Pat Rivera <pat.rivera@example.com>", subject: "Agenda for our next meeting",
      date: "2026-07-07 09:10:00", unread: false,
      body: "Hi Pat,\n\nHere's what I'd like to cover on Thursday:\n\n1. Review last month's numbers\n2. Marketing plan next steps\n3. Hiring timeline\n\nLet me know if you'd like to add anything.\n\nBest," },
    { id: "s3", direction: "received", from: "Pat Rivera <pat.rivera@example.com>",
      to: "mentor@cbmentors.org", subject: "Thank you!", // ui-27-data: a sample email a client wrote, not screen text
      date: "2026-06-30 17:45:00", unread: false,
      body: "Just wanted to say thanks for all your help this month — the introductions you made were incredibly valuable." }, // ui-27-data
  ];

  function partyName(addr) {
    // "Name <email>" -> "Name"; a bare address -> the address.
    var m = /^\s*"?([^"<]+?)"?\s*</.exec(addr || "");
    return (m ? m[1] : (addr || "")).trim() || "(unknown)";
  }
  function extractEmail(addr) {
    // "Name <email>" -> "email"; a bare address passes through.
    var m = /<([^>]+)>/.exec(addr || "");
    return (m ? m[1] : String(addr || "")).trim();
  }
  function snippet(body, n) {
    var t = String(body || "").replace(/\s+/g, " ").trim();
    n = n || 90;
    return t.length > n ? t.slice(0, n - 1) + "…" : t;
  }
  function replySubject(subj) {
    var s = String(subj || "");
    return /^re:/i.test(s) ? s : "Re: " + s;
  }

  function renderSampleComms() {
    var body = $("inboxBody"); if (!body) return;
    show($("commBanner")); $("addEmailsBtn").hidden = true;
    body.innerHTML = "";
    var msgs = SAMPLE_MESSAGES;
    if (!msgs.length) { hide($("inboxTable")); show($("noMessages")); return; }
    hide($("noMessages")); show($("inboxTable"));
    msgs.forEach(function (m) {
      var tr = document.createElement("tr");
      tr.className = "sx__inbox-row" + (m.unread ? " is-unread" : "");
      tr.tabIndex = 0; tr.setAttribute("role", "button");

      var c0 = document.createElement("td"); c0.className = "sx__inbox-dir";
      c0.appendChild(tag(m.direction === "sent" ? "Sent" : "Received",
        m.direction === "sent" ? "type" : "status"));

      var c1 = document.createElement("td"); c1.className = "sx__inbox-party";
      c1.textContent = partyName(m.from) +
        (m.direction === "sent" ? " → " + partyName(m.to) : "");

      var c2 = document.createElement("td"); c2.className = "sx__inbox-subj";
      var subj = document.createElement("span"); subj.className = "sx__inbox-subject";
      subj.textContent = m.subject || "(no subject)";
      var sn = document.createElement("span"); sn.className = "sx__inbox-snippet";
      sn.textContent = snippet(m.body);
      c2.appendChild(subj); c2.appendChild(sn);

      var c3 = document.createElement("td"); c3.className = "sx__inbox-date";
      c3.textContent = fmtSessionDate(m.date, "short");

      tr.appendChild(c0); tr.appendChild(c1); tr.appendChild(c2); tr.appendChild(c3);
      tr.addEventListener("click", function () { viewMessage(m); });
      tr.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); viewMessage(m); } });
      body.appendChild(tr);
    });
  }

  // Generic styled confirm (the #confirmModal shell): every caller sets ALL
  // the labels, so the dialog never leaks a previous caller's wording.
  function openConfirm(opts) {
    $("confirmTitle").textContent = opts.title || "Are you sure?";
    $("confirmMsg").textContent = opts.msg || "";
    var save = $("confirmSave");
    save.hidden = !opts.onSave;
    save.textContent = opts.saveLabel || "Save";
    $("confirmDiscard").hidden = !opts.onDiscard;
    $("confirmDiscard").textContent = opts.discardLabel || "Discard";
    $("confirmCancel").textContent = opts.cancelLabel || "Cancel";
    confirmOnSave = opts.onSave || null;
    confirmOnDiscard = opts.onDiscard || null;
    confirmOnCancel = opts.onCancel || null;
    show($("confirmModal"));
    (opts.onSave ? save : $("confirmCancel")).focus();
  }
  function cancelConfirm() { hide($("confirmModal")); if (confirmOnCancel) confirmOnCancel(); }

  // --- Communications: view / compose / reply modal ---
  function openComm(kind, title) {
    composeGuard = null;  // any (re)open resets the compose close-guard
    $("commModalKind").textContent = kind || "";
    $("commModalTitle").textContent = title || "";
    $("commModalBody").innerHTML = ""; $("commModalFoot").innerHTML = "";
    show($("commModal"));
    commTrapEl = document.querySelector("#commModal .sx__modal-card");
  }
  function closeComm() { composeGuard = null; commTrapEl = null; hide($("commModal")); }

  // Closing the comm modal by Escape / × / backdrop / Cancel: a compose with
  // real content asks before discarding (the draft also survives in
  // localStorage either way — "Discard draft" is what deletes it).
  function requestCloseComm() {
    if (!composeGuard || !composeGuard.dirty()) {
      var back = composeGuard && composeGuard.backConvId;
      closeComm();
      if (back) viewConversation(back);  // a reply returns to its thread
      return;
    }
    var g = composeGuard;
    openConfirm({
      title: "Discard this draft?",
      msg: "Your message hasn't been sent. It stays saved as a draft unless you discard it.",
      discardLabel: "Discard draft",
      cancelLabel: "Keep writing",
      onDiscard: function () {
        g.discard();
        closeComm();
        if (g.backConvId) viewConversation(g.backConvId);
      },
    });
  }

  function fmtBytes(n) {
    if (!n && n !== 0) return "";
    if (n < 1024) return n + " B";
    if (n < 1024 * 1024) return (n / 1024).toFixed(n < 10240 ? 1 : 0) + " KB";
    return (n / (1024 * 1024)).toFixed(1) + " MB";
  }

  // Searchable dropdown (template picker, company picker): one input, a
  // filtered list below it. opts: {placeholder, options: [{id,label,muted}],
  // emptyLabel, onSelect(id|null, option), allowClear}. Returns {el, setOptions,
  // setText, close}.
  function makeCombobox(opts) {
    var wrap = document.createElement("div"); wrap.className = "sx__combo";
    var input = document.createElement("input");
    input.type = "text"; input.className = "sx__msg-input";
    input.placeholder = opts.placeholder || "";
    input.setAttribute("role", "combobox"); input.setAttribute("aria-expanded", "false");
    var list = document.createElement("ul"); list.className = "sx__combo-list"; list.hidden = true;
    wrap.appendChild(input); wrap.appendChild(list);
    var options = opts.options || [];
    var active = -1, visible = [];
    function close() { list.hidden = true; input.setAttribute("aria-expanded", "false"); active = -1; }
    function render(filter) {
      list.innerHTML = ""; visible = []; active = -1;
      if (opts.allowClear) visible.push({ id: null, label: opts.emptyLabel || "(none)", muted: true });
      options.forEach(function (o) {
        if (filter && String(o.label || "").toLowerCase().indexOf(filter.toLowerCase()) === -1) return;
        visible.push(o);
      });
      visible.forEach(function (o, i) {
        var li = document.createElement("li");
        li.textContent = o.label; if (o.muted) li.className = "is-muted";
        li.addEventListener("mousedown", function (e) { e.preventDefault(); pick(i); });
        list.appendChild(li);
      });
      list.hidden = !visible.length;
      input.setAttribute("aria-expanded", String(!visible.length ? false : true));
      if (!list.hidden) placeList();
    }
    // Open upward when the space below is too tight (Doug's ruling
    // 11-01-26, option A): the list sits inside a scrolling dialog, whose
    // edge clipped it. Height shrinks to the roomier side.
    function placeList() {
      list.classList.remove("is-up"); list.style.maxHeight = "";
      var box = input.getBoundingClientRect();
      var top = 0, bottom = window.innerHeight;
      for (var p = wrap.parentElement; p && p !== document.body; p = p.parentElement) {
        var oy = getComputedStyle(p).overflowY;
        if (oy === "auto" || oy === "scroll" || oy === "hidden") {
          var r = p.getBoundingClientRect();
          top = Math.max(top, r.top); bottom = Math.min(bottom, r.bottom);
        }
      }
      var below = bottom - box.bottom - 8, above = box.top - top - 8;
      var want = Math.min(list.scrollHeight, 256);
      if (below < want && above > below) {
        list.classList.add("is-up");
        list.style.maxHeight = Math.max(80, Math.min(256, above)) + "px";
      } else {
        list.style.maxHeight = Math.max(80, Math.min(256, below)) + "px";
      }
    }
    function highlight() {
      Array.prototype.forEach.call(list.children, function (li, i) {
        li.className = (visible[i] && visible[i].muted ? "is-muted" : "") + (i === active ? " is-active" : "");
        if (i === active) li.scrollIntoView({ block: "nearest" });
      });
    }
    function pick(i) {
      var o = visible[i];
      if (!o) return;
      input.value = o.id === null ? "" : o.label;
      close();
      opts.onSelect(o.id, o);
    }
    input.addEventListener("input", function () { render(input.value); });
    input.addEventListener("focus", function () { render(input.value); });
    input.addEventListener("blur", function () { setTimeout(close, 150); });
    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { if (list.hidden) render(input.value); active = Math.min(active + 1, visible.length - 1); highlight(); e.preventDefault(); }
      else if (e.key === "ArrowUp") { active = Math.max(active - 1, 0); highlight(); e.preventDefault(); }
      else if (e.key === "Enter") { if (!list.hidden && active >= 0) { pick(active); e.preventDefault(); } else if (!list.hidden && visible.length === 1) { pick(0); e.preventDefault(); } }
      else if (e.key === "Escape" && !list.hidden) { close(); e.stopPropagation(); }
    });
    return {
      el: wrap,
      input: input,
      setOptions: function (o) { options = o || []; },
      setText: function (t) { input.value = t || ""; },
      close: close,
    };
  }

  function commHeaderRow(label, value) {
    var row = document.createElement("div"); row.className = "sx__fact";
    var l = document.createElement("span"); l.className = "sx__fact-l"; l.textContent = label;
    var v = document.createElement("span"); v.className = "sx__fact-v"; v.textContent = value || "—";
    row.appendChild(l); row.appendChild(v); return row;
  }

  function viewMessage(m) {
    if (m.unread) { m.unread = false; renderSampleComms(); }
    openComm(m.direction === "sent" ? "Sent message" : "Received message", m.subject || "(no subject)");
    var body = $("commModalBody");
    body.appendChild(commHeaderRow("From", m.from));
    body.appendChild(commHeaderRow("To", m.to));
    body.appendChild(commHeaderRow("Date", fmtSessionDate(m.date, "short")));
    var pre = document.createElement("div"); pre.className = "sx__msg-body"; pre.textContent = m.body || "";
    body.appendChild(pre);
    var reply = document.createElement("button"); reply.type = "button"; reply.className = "cbm-button";
    reply.textContent = "↩ Reply";
    reply.addEventListener("click", function () {
      composeMessage({ to: m.from, subject: replySubject(m.subject) });
    });
    var close = document.createElement("button"); close.type = "button";
    close.className = "cbm-button cbm-button--secondary"; close.textContent = "Close";
    close.addEventListener("click", closeComm);
    $("commModalFoot").appendChild(reply); $("commModalFoot").appendChild(close);
  }

  // Product-wide rule (Doug, 2026-07-16): an email address shown anywhere in
  // the UI opens the compose dialog pre-filled with that address. The link
  // keeps a real mailto: href (middle-click/copy still work), and a plain
  // click falls back to mailto: only when comms is off or there's no open
  // record to send from (e.g. a company peek on the grid page).
  function emailComposeLink(email) {
    if (!email) return document.createTextNode("—");
    // No open record (grid-page peeks): the record-scoped compose can't be
    // used, so delegate to the shared quick-compose widget (which itself
    // falls back to mailto: when sending isn't available). Render-time
    // check is safe — the grid and record views are separate pages.
    if (!currentDetail && window.CBMQuickMail) return CBMQuickMail.emailLink(email);
    var a = document.createElement("a");
    a.href = "mailto:" + email; a.textContent = email; a.title = "Send email";
    a.addEventListener("click", function (e) {
      if (!commsOn() || !currentDetail) return;
      e.preventDefault();
      composeMessage({ to: email });
    });
    return a;
  }

  // The composer is the shared component (frontend/shared/compose.js, Doug's
  // ruling 10-25-26: one composer for the session tools and the lead's page).
  // This page hands it its own modal, its API, the record's address book and
  // every feature; the returned guard drives Escape / × / backdrop / Ctrl+Enter.
  function composeMessage(pre) {
    var rec = currentDetail || {};
    var base = "/records/" + encodeURIComponent(rec.id || "");
    composeGuard = CBMCompose.open({
      apiBase: API,
      api: function (path, opts) {
        opts = opts || {};
        var o = { method: opts.method || "GET" };
        if (opts.body !== undefined) o.body = JSON.stringify(opts.body);
        return api(path, o);
      },
      endpoints: {
        mailbox: "/mailbox",
        templates: "/emailtemplates",
        parse: function (tid) { return base + "/emailtemplates/" + encodeURIComponent(tid) + "/parse"; },
        messages: base + "/messages",
        forwardAttachments: function (cid) { return base + "/communications/" + encodeURIComponent(cid) + "/attachments"; },
        documents: base + "/documents",
        contactLookup: function (email) { return "/contactlookup?email=" + encodeURIComponent(email); },
        companies: "/companies",
        addContact: base + "/contacts",
        addComentor: base + "/comentors",
        writeBack: "/emailwriteback",
      },
      features: { cc: true, templates: true, attachments: true, documents: docsOn(), drafts: true, reply: true, addressBook: true },
      record: { id: rec.id, name: rec.name || "", contacts: rec.contacts || [],
                kind: String((config && config.parentLabel) || "").toLowerCase(),
                supportsComentor: !!(config && config.supportsComentor) },
      sendingEnabled: commsOn(),
      mailbox: {
        get: function () { return senderMailbox === undefined ? undefined : { mailbox: senderMailbox, signature: senderSignature || "" }; },
        set: function (mb, sig) { senderMailbox = mb; senderSignature = sig || ""; },
      },
      modal: {
        open: openComm, close: closeComm,
        body: function () { return $("commModalBody"); },
        foot: function () { return $("commModalFoot"); },
        setTitle: function (t) { $("commModalTitle").textContent = t || ""; },
      },
      requestClose: requestCloseComm,
      isInternal: function (a) { return /@cbmentors\.org$/.test(a); },
      fmtWhen: function (v) { return fmtSessionDate(v, "short"); },
      onSent: function () { loadConversations(); },
      onUnauthorized: showLogin,
      notice: function (t, k) { notice("detailNotice", t, k); },
    }, pre || {});
  }

  // --- pop-up detail (peek) ---
  var peekCopyText = "";  // paste-ready contact card for the modal's Copy button
  function peekOpen(name) {
    $("peekName").textContent = name || "…"; $("peekKind").textContent = "";
    $("peekBody").innerHTML = "<p class='sx__muted'>Loading…</p>";
    peekCopyText = ""; $("peekCopy").hidden = true; $("peekCopy").textContent = "⧉ Copy";
    show($("peekModal"));
  }
  function peekFail(e) {
    if (e.status === 401) { closePeek(); showLogin(); return true; }
    var body = $("peekBody"); body.innerHTML = "";
    var p = document.createElement("p"); p.className = "form-error"; p.textContent = e.message; body.appendChild(p);
    return true;
  }
  function peekFieldsInto(container, fields) {
    (fields || []).forEach(function (f) {
      var row = document.createElement("div"); row.className = "sx__fact";
      var l = document.createElement("span"); l.className = "sx__fact-l"; l.textContent = f.label;
      var v = document.createElement("span"); v.className = "sx__fact-v"; renderPeekValue(v, f);
      row.appendChild(l); row.appendChild(v); container.appendChild(row);
    });
  }

  // Single record.
  async function openPeek(entity, id, name) {
    peekOpen(name);
    try {
      var res = await api("/peek/" + encodeURIComponent(entity) + "/" + encodeURIComponent(id));
      $("peekName").textContent = res.name || name || "(unnamed)";
      $("peekKind").textContent = peekLabel(entity);
      if (res.copyText) { peekCopyText = res.copyText; $("peekCopy").hidden = false; }
      var body = $("peekBody"); body.innerHTML = "";
      if (res.restricted) { body.innerHTML = "<p class='sx__muted'>You don't have permission to view this record.</p>"; return; }
      if (!res.fields || !res.fields.length) { body.innerHTML = "<p class='sx__muted'>No additional details available.</p>"; return; }
      peekFieldsInto(body, res.fields);
    } catch (e) { peekFail(e); }
  }

  // Aggregated: several 1:1 org records (company Account + profile) in one modal,
  // one titled section each.
  async function openAggregatePeek(pairs, name) {
    peekOpen(name);
    $("peekKind").textContent = "Company";
    var results = [];
    for (var i = 0; i < pairs.length; i++) {
      try {
        results.push({ entity: pairs[i].entity,
          data: await api("/peek/" + encodeURIComponent(pairs[i].entity) + "/" + encodeURIComponent(pairs[i].id)) });
      } catch (e) {
        if (e.status === 401) { closePeek(); showLogin(); return; }
        results.push({ entity: pairs[i].entity, error: e.message });
      }
    }
    var title = name;
    results.forEach(function (r) { if (!title && r.data && r.data.name) title = r.data.name; });
    $("peekName").textContent = title || "(details)";
    var body = $("peekBody"); body.innerHTML = "";
    // Sections the user's ACL can't read are OMITTED (an unassigned user
    // just sees the company information — no permission noise).
    var visible = results.filter(function (r) { return !(r.data && r.data.restricted); });
    if (!visible.length) {
      body.innerHTML = "<p class='sx__muted'>No details available.</p>"; return;
    }
    visible.forEach(function (r) {
      var sec = document.createElement("div"); sec.className = "sx__peek-sec";
      var h = document.createElement("div"); h.className = "sx__peek-sec-h"; h.textContent = peekLabel(r.entity);
      sec.appendChild(h);
      if (r.error) { var p = document.createElement("p"); p.className = "form-error"; p.textContent = r.error; sec.appendChild(p); }
      else if (!r.data.fields || !r.data.fields.length) { var m = document.createElement("p"); m.className = "sx__muted sx__peek-empty"; m.textContent = "No details available."; sec.appendChild(m); }
      else { peekFieldsInto(sec, r.data.fields); }
      body.appendChild(sec);
    });
  }

  function renderPeekValue(el, f) {
    var v = f.value;
    if (f.type === "email" && v) { el.appendChild(emailComposeLink(String(v))); return; }
    if (f.type === "phone" && v) { var p = document.createElement("a"); p.href = "tel:" + v; p.textContent = fmtPhone(v); p.title = String(v); el.appendChild(p); return; }
    if (f.type === "url" && v) { var u = document.createElement("a"); u.href = externalHref(v); u.target = "_blank"; u.rel = "noopener"; u.textContent = v; el.appendChild(u); return; }
    if (f.type === "multiEnum" && Array.isArray(v)) { v.forEach(function (o) { var c = document.createElement("span"); c.className = "sx__chip"; c.textContent = o; el.appendChild(c); }); return; }
    if (f.type === "date") { el.textContent = fmtDate(v); return; }
    if (f.type === "currency") { el.textContent = fmtMoney(v, null); return; }
    if (f.type === "longtext") { el.className += " sx__pre"; el.textContent = v == null ? "—" : String(v); return; }
    el.textContent = v == null || v === "" ? "—" : String(v);
  }

  function peekLabel(entity) {
    if (entity === "Contact") return "Contact";
    if (entity === "Account") return "Company";
    if (entity === "CClientProfile") return "Client business profile";
    if (entity === "CPartnerProfile") return "Partnership profile";
    if (entity === "CSponsorProfile") return "Funder profile";
    if (entity === "CMentorProfile") return "Mentor profile";
    return entity;
  }

  function closePeek() { hide($("peekModal")); }

  // Clipboard fallback for when the async Clipboard API is unavailable (e.g.
  // non-secure origins) or denied.
  function fallbackCopy(text) {
    var ta = document.createElement("textarea"); ta.value = text;
    ta.style.position = "fixed"; ta.style.opacity = "0"; document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (e) { /* best effort */ }
    document.body.removeChild(ta);
  }

  // --- Details tab (mockup v4): engagement summary strip + composed org cards +
  //     contact tables (Client Contacts / CBM Contacts) with per-section editing ---
  async function ensureDetails() {
    if (!currentDetail) return;
    if (currentDetails && currentDetails._for === currentDetail.id) return;
    await loadDetails(currentDetail.id);
  }

  async function loadDetails(id) {
    show($("detailsLoading")); $("detailsSections").innerHTML = ""; hide($("detailsNotice"));
    detailsEditSet = {}; detailsSnapshot = {}; detailsAdd = null;
    // A save reloads the details: every Edit pop-up and + Add pop-up closes.
    if (typeof uiEditDlgs === "object") {
      Object.keys(uiEditDlgs).forEach(function (k) { var h = uiEditDlgs[k]; delete uiEditDlgs[k]; h.close(); });
    }
    if (uiAddDlg) { var ad = uiAddDlg; uiAddDlg = null; ad.close(); }
    try {
      var res = await api("/details/" + encodeURIComponent(id));
      res._for = id; currentDetails = res;
      renderDetails();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("detailsNotice", e.message, "error");
    } finally { hide($("detailsLoading")); }
  }

  // Top to bottom, single column: summary strip (the parent record) → org cards
  // (Company / profile) → Client Contacts table → CBM Contacts table. No
  // page-global Edit bar — the strip, each card, and each contact row edit
  // independently.
  function renderDetails() {
    if (!currentDetails) return;
    hide($("detailsNotice"));
    var host = $("detailsSections"); host.innerHTML = "";
    (currentDetails.sections || []).forEach(function (sec, i) {
      host.appendChild(sec.kind === "parent" ? parentStrip(sec, "parent") : orgCard(sec, "org" + i));
    });
    if (currentDetails.intakeLink) host.appendChild(intakeLinkCard());
    host.appendChild(clientContactsCard());
    var formerCard = formerContactsCard();
    if (formerCard) host.appendChild(formerCard);
    if (currentDetails.cbmContacts) host.appendChild(cbmContactsCard());
  }

  // Re-render only the element owning `key` so an open edit form elsewhere keeps
  // its typed input. A contact-row key repaints its whole card (the row lives in
  // its table); an unknown/missing key falls back to a full re-render.
  // UI-10, UI-28 (UI_SESSIONS): a Details section's Edit opens in a pop-up.
  // The page keeps the section's read-only view; the pop-up holds the
  // section's own form, so its checks, drafts and save are unchanged. The
  // pop-up's Save and Cancel press the form's own buttons, and it closes when
  // the form leaves edit mode (saved, or cancelled after its discard question).
  var uiEditDlgs = {};
  // The pop-up's Save presses the form's own Save; while a save is still
  // running, it says so rather than doing nothing.
  function uiPressForm(form, label, d) {
    var b = Array.prototype.find.call(form.querySelectorAll(".sx__dpanel-actions button"), function (x) {
      return (x.textContent || "").trim() === label;
    });
    if (!b) return;
    if (b.disabled) { if (d) d.say("Still saving…"); return; }
    if (d) d.say("");
    b.click();
  }

  // UI-10 (UI_SESSIONS): a contact row's Edit opens that contact's form in a
  // pop-up titled with the contact's name. The form, its checks, drafts and
  // save are the row form's own; the table stays as it was.
  var uiRowSecs = {};
  function uiRowEdit(key) {
    var info = uiRowSecs[key];
    if (!info) return;
    if (uiEditDlgs[key]) { var old = uiEditDlgs[key]; delete uiEditDlgs[key]; old.close(); }
    var form = panelEditForm(info.sec, key);
    form.classList.add("ui-editform");
    var d = window.CBMDialog.open({
      title: "Edit contact: " + info.name,
      body: form, size: "large", close: "Cancel",
      actions: [{ label: "Save changes", main: true, keepOpen: true, run: function (h) { uiPressForm(form, "Save changes", h); return false; } }],
      onCloseRequest: function () { uiPressForm(form, "Cancel"); },
      onClose: function () {
        if (uiEditDlgs[key] !== d) return;
        delete uiEditDlgs[key];
        if (detailsEditSet[key]) { delete detailsEditSet[key]; repaintDetails(key); }
      },
    });
    uiEditDlgs[key] = d;
  }

  // UI-10 (UI_SESSIONS): + Add's choices (link an existing contact, create a
  // new one, pick a {{abbr}} member) open in a pop-up instead of a panel at
  // the top of the card. The panel is the same; the pop-up closes when the
  // panel does (added, or Cancel).
  var uiAddDlg = null, uiAddKey = null;
  function uiAddSync(cardKey) {
    var want = detailsAdd && /^(client-existing|client-new|cbm-pick)$/.test(detailsAdd) ? detailsAdd : null;
    var wantCard = want ? (want.indexOf("client") === 0 ? "clientContacts" : "cbmContacts") : null;
    if (wantCard && wantCard !== cardKey) return;
    if (!want) {
      if (uiAddDlg && uiAddKey && (uiAddKey.indexOf("client") === 0 ? "clientContacts" : "cbmContacts") === cardKey) {
        var h = uiAddDlg; uiAddDlg = null; uiAddKey = null; h.close();
      }
      return;
    }
    if (uiAddDlg && uiAddKey === want) return;
    if (uiAddDlg) { var o = uiAddDlg; uiAddDlg = null; o.close(); }
    var panel = want === "client-existing" ? addExistingPanel() : want === "client-new" ? addNewPanel() : cbmPickPanel();
    panel.classList.add("ui-addpanel");
    var head = panel.querySelector(".sxd__addpanel-h");
    var title = head ? head.textContent : "Add a contact";
    if (head) head.remove();
    // The panel's own Cancel becomes the pop-up's Cancel, at the foot.
    var own = Array.prototype.filter.call(panel.querySelectorAll("button"), function (b) {
      return (b.textContent || "").trim() === "Cancel";
    });
    own.forEach(function (b) { b.hidden = true; });
    var mainBtn = Array.prototype.find.call(panel.querySelectorAll("button.cbm-button:not(.cbm-button--secondary)"), function (b) { return !b.hidden; });
    var actions = [];
    if (mainBtn) {
      mainBtn.hidden = true;
      actions.push({ label: (mainBtn.textContent || "").trim(), main: true, keepOpen: true, run: function (h) {
        if (mainBtn.disabled) { h.say("Still saving…"); return false; }
        h.say(""); mainBtn.click(); return false;
      } });
    }
    var d = window.CBMDialog.open({
      title: title, body: panel, size: want === "client-new" ? "large" : "compact", close: "Cancel", actions: actions,
      onClose: function () {
        if (uiAddDlg !== d) return;
        uiAddDlg = null; uiAddKey = null;
        if (detailsAdd === want) { detailsAdd = null; repaintDetails(cardKey); }
      },
    });
    uiAddDlg = d; uiAddKey = want;
    var first = panel.querySelector("input, select, textarea");
    if (first) first.focus();
  }

  // UI-9 (UI_SESSIONS): a row's lesser actions sit in an Other Actions ▾ list
  // beside its Edit. The list is fixed to the window, so a table's scrolling
  // box never cuts it off; arrows move through it and Escape closes it.
  var uiOpenMenu = null;
  function uiCloseMenu() {
    if (!uiOpenMenu) return;
    var m = uiOpenMenu; uiOpenMenu = null;
    m.list.remove(); m.btn.setAttribute("aria-expanded", "false");
  }
  document.addEventListener("click", function (e) {
    if (uiOpenMenu && !uiOpenMenu.list.contains(e.target) && e.target !== uiOpenMenu.btn) uiCloseMenu();
  });
  window.addEventListener("scroll", uiCloseMenu, true);
  window.addEventListener("resize", uiCloseMenu);
  function uiOtherActions(items) {
    var btn = document.createElement("button"); btn.type = "button";
    btn.className = "sxd__rowedit ui-otherbtn"; btn.textContent = "Other Actions ▾";
    return uiMenuButton(btn, function () { return items; });
  }
  // A button that opens a list of items ({label, run}) under it; the items
  // are read when it opens, so a label can follow a count.
  function uiMenuButton(btn, getItems) {
    btn.setAttribute("aria-haspopup", "menu"); btn.setAttribute("aria-expanded", "false");
    function open() {
      var items = getItems();
      uiCloseMenu();
      var list = document.createElement("div"); list.className = "ui-othermenu"; list.setAttribute("role", "menu");
      items.forEach(function (it) {
        var b = document.createElement("button"); b.type = "button"; b.setAttribute("role", "menuitem");
        b.textContent = it.label;
        b.addEventListener("click", function () { uiCloseMenu(); it.run(btn); });
        list.appendChild(b);
      });
      list.addEventListener("keydown", function (e) {
        var bs = Array.prototype.slice.call(list.querySelectorAll("button")), i = bs.indexOf(document.activeElement);
        if (e.key === "ArrowDown") { e.preventDefault(); bs[(i + 1) % bs.length].focus(); }
        else if (e.key === "ArrowUp") { e.preventDefault(); bs[(i - 1 + bs.length) % bs.length].focus(); }
        else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); uiCloseMenu(); btn.focus(); }
        else if (e.key === "Tab") { uiCloseMenu(); }
      });
      document.body.appendChild(list);
      window.CBMDropMenu.under(btn, list);   // where all of it can be seen (#153)
      uiOpenMenu = { list: list, btn: btn };
      btn.setAttribute("aria-expanded", "true");
      var f = list.querySelector("button"); if (f) f.focus();
    }
    btn.addEventListener("click", function (e) { e.stopPropagation(); if (uiOpenMenu && uiOpenMenu.btn === btn) uiCloseMenu(); else open(); });
    btn.addEventListener("keydown", function (e) { if (e.key === "ArrowDown") { e.preventDefault(); open(); } });
    return btn;
  }

  // UI-36 (UI_SESSIONS, Doug 12-11-26, option B): every tab that fits on one
  // line stays in the bar; only the tabs that would wrap go under More ▾.
  // Fitted again when the window changes size. A tab opened from the list
  // names itself on the button ("More: History ▾"), underlined as open.
  function uiTabsMore(nav) {
    var more = document.createElement("button"); more.type = "button";
    more.className = "sx__tab ui-tabmore"; more.textContent = "More ▾"; more.hidden = true;
    uiMenuButton(more, function () {
      return Array.prototype.map.call(nav.querySelectorAll(".ui-tab-more"), function (b) {
        return { label: b.textContent, run: function () { activateDetailTab(b.dataset.dtab); } };
      });
    });
    nav.appendChild(more);
    uiTabsFit();
  }
  function uiTabsFit() {
    var nav = $("detailTabs"), more = nav && nav.querySelector(".ui-tabmore");
    if (!more || !nav.getClientRects().length) return;
    var bs = Array.prototype.slice.call(nav.querySelectorAll("[data-dtab]"));
    bs.forEach(function (b) { b.classList.remove("ui-tab-more"); });
    more.hidden = true;
    function oneLine(last) { return !bs.length || last.offsetTop === bs[0].offsetTop; }
    if (!oneLine(bs[bs.length - 1])) {
      more.hidden = false;
      for (var i = bs.length - 1; i > 0 && !oneLine(more); i--) bs[i].classList.add("ui-tab-more");
    }
    uiTabsMoreMark(nav.dataset.open || "");
  }
  var uiFitTimer = null;
  window.addEventListener("resize", function () {
    clearTimeout(uiFitTimer); uiFitTimer = setTimeout(uiTabsFit, 120);
  });
  function uiTabsMoreMark(tab) {
    var more = document.querySelector("#detailTabs .ui-tabmore");
    if (!more) return;
    var b = document.querySelector('#detailTabs .ui-tab-more[data-dtab="' + tab + '"]');
    more.textContent = b ? "More: " + b.textContent + " ▾" : "More ▾";
    more.classList.toggle("is-active", !!b);
    if (b) more.setAttribute("aria-selected", "true"); else more.removeAttribute("aria-selected");
  }
  // A row action already running answers a second press in words (Doug's
  // rule: never a greyed-out button).
  var uiRowBusy = false;
  function uiStillSaving() {
    window.CBMDialog.message({ title: "Still saving", text: "Still saving… Wait a moment; the table updates when it is done." });
  }

  function uiSectionEdit(key) {
    var host = $("detailsSections");
    var el = host.querySelector('[data-dkey="' + key + '"]');
    if (!detailsEditSet[key]) {
      if (uiEditDlgs[key]) { var h = uiEditDlgs[key]; delete uiEditDlgs[key]; h.close(); }
      var ro0 = buildDetailsKey(key);
      if (el && ro0) el.parentNode.replaceChild(ro0, el); else renderDetails();
      return;
    }
    var form = buildDetailsKey(key);
    delete detailsEditSet[key];
    var ro = buildDetailsKey(key);
    detailsEditSet[key] = true;
    if (el && ro) el.parentNode.replaceChild(ro, el);
    if (!form) return;
    var title = key === "parent" ? ((config && config.parentLabel) || "Record")
      : ((ro && ro.querySelector(".sxd__card-t")) || {}).textContent || "Section";
    form.classList.add("ui-editform");
    function press(label) {
      var b = Array.prototype.find.call(form.querySelectorAll(".sx__dpanel-actions button"), function (x) {
        return (x.textContent || "").trim() === label;
      });
      if (b) b.click();
    }
    if (uiEditDlgs[key]) { var old = uiEditDlgs[key]; delete uiEditDlgs[key]; old.close(); }
    var d = window.CBMDialog.open({
      title: "Edit " + String(title).trim().toLowerCase().replace(/^./, function (c) { return c; }),
      body: form, size: "large", close: "Cancel",
      actions: [{ label: "Save changes", main: true, keepOpen: true, run: function () { press("Save changes"); return false; } }],
      onCloseRequest: function () { press("Cancel"); },
      onClose: function () {
        if (uiEditDlgs[key] === d) delete uiEditDlgs[key];
        if (detailsEditSet[key]) { delete detailsEditSet[key]; uiSectionEdit(key); }
      },
    });
    uiEditDlgs[key] = d;
  }

  function repaintDetails(key) {
    if (!currentDetails) return;
    if (uiOn() && window.CBMDialog && (key === "parent" || /^org\d+$/.test(key))) { uiSectionEdit(key); return; }
    // Row edit keys are "c<idx>" / "b<idx>" — match exactly, since the card key
    // "cbmContacts" also starts with "c" (mapping it to clientContacts left the
    // CBM card unrepainted, so its + Add menu never opened).
    if (uiOn() && window.CBMDialog && /^[cb]\d+$/.test(key)) {
      if (detailsEditSet[key]) { uiRowEdit(key); return; }
      if (uiEditDlgs[key]) { var rh = uiEditDlgs[key]; delete uiEditDlgs[key]; rh.close(); }
    }
    if (/^c\d+$/.test(key)) key = "clientContacts";
    if (/^b\d+$/.test(key)) key = "cbmContacts";
    if (uiOn() && window.CBMDialog && (key === "clientContacts" || key === "cbmContacts")) uiAddSync(key);
    var host = $("detailsSections");
    var el = host.querySelector('[data-dkey="' + key + '"]');
    var next = buildDetailsKey(key);
    if (el && next) { el.parentNode.replaceChild(next, el); } else { renderDetails(); }
  }

  function buildDetailsKey(key) {
    var secs = (currentDetails && currentDetails.sections) || [];
    if (key === "parent") {
      for (var i = 0; i < secs.length; i++) if (secs[i].kind === "parent") return parentStrip(secs[i], key);
      return null;
    }
    if (key.indexOf("org") === 0) {
      var idx = Number(key.slice(3));
      return secs[idx] ? orgCard(secs[idx], key) : null;
    }
    if (key === "clientContacts") return clientContactsCard();
    if (key === "formerContacts") return formerContactsCard();
    if (key === "cbmContacts") return cbmContactsCard();
    if (key === "intakeLink") return currentDetails.intakeLink ? intakeLinkCard() : null;
    return null;
  }

  // The record's own public intake link (partner domain, 2026-10-12): the
  // address a partner places in an email or on their website so that every
  // mentor request made through it credits them as the referring partner.
  // Read-only — the server derives it from the deployment's address — with a
  // Copy button; the result shows on the Referred Clients tab.
  function intakeLinkCard() {
    var info = currentDetails.intakeLink || {};
    var card = document.createElement("div"); card.className = "sxd__card"; card.dataset.dkey = "intakeLink";
    card.appendChild(cardHeadEl(info.label || "Client intake link", null));
    var body = document.createElement("div"); body.className = "sxd__card-b sxd__intake-link";
    var help = document.createElement("p"); help.className = "cbm-help";
    help.textContent = "Give this link to the partner for their emails or website. Every mentor request made through it names them as the referring partner, and those requests appear on the Referred Clients tab.";
    var row = document.createElement("div"); row.className = "sxd__intake-link-row";
    var inp = document.createElement("input"); inp.type = "text"; inp.readOnly = true; inp.value = info.url || "";
    inp.setAttribute("aria-label", info.label || "Client intake link");
    inp.addEventListener("focus", function () { inp.select(); });
    var btn = document.createElement("button"); btn.type = "button"; btn.className = "sxd__btn"; btn.textContent = "Copy link";
    btn.addEventListener("click", function () {
      var text = inp.value;
      var done = function () { btn.textContent = "Copied"; setTimeout(function () { btn.textContent = "Copy link"; }, 1500); };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, function () { fallbackCopy(text); done(); });
      } else { fallbackCopy(text); done(); }
    });
    row.appendChild(inp); row.appendChild(btn);
    body.appendChild(help); body.appendChild(row);
    card.appendChild(body);
    return card;
  }

  // === Section edit screens (prompt v0.2 / Company mockup v3) ================
  // Each entity's edit form is a curated 12-column grid: labeled groups of rows,
  // field widths as mocked. Cell shapes: {name, span[, label]} = one field;
  // {checks:[names]} = a two-column checkbox set; {addr: prefix[, sameAs]} = the
  // shared postal address block; {ro, label} = a read-only value from the
  // section (e.g. the assigned mentor — reassignment stays in Client
  // Administration, Doug's 2026-07-13 ruling). Editable fields the layout
  // doesn't place land in an "Additional details" group so nothing the CRM
  // exposes becomes uneditable — EXCEPT layouts flagged `noExtras: true`
  // (prompt v0.2 standing rule 2: unplaced schema fields are candidates that
  // need an explicit placement/exclusion decision, never auto-rendered);
  // names in the domain's exclude set never render anywhere.
  var DETAILS_LAYOUTS = {
    // Engagement panel per the mockup-v4 process (2026-07-16): every schema
    // field placed or excluded (`noExtras`). Session statistics (totals,
    // last/next session) and the Assign-action date stamp are CRM/app-
    // maintained — excluded from EDIT (DETAILS_REMOVED_FIELDS) but still
    // shown on the summary strip; `description` is Client Administration's
    // staff-only notes (server-side exclude). Mentor stays read-only —
    // reassignment belongs to Client Administration (Doug's 2026-07-13
    // ruling).
    CEngagement: { noExtras: true, groups: [
      { label: "Engagement", grow: 2, basis: 46, rows: [
        // The record name leads (Doug, 2026-08-22): intake names an engagement
        // "First Last — Intake <date>", which carries more noise than meaning
        // once a mentor is working it, so the name is theirs to change. It is
        // still kept off the summary strip — the page header shows it, and
        // `refreshRecordViews` re-reads the record so a rename lands there
        // immediately.
        [{ name: "name", span: 6, label: "Engagement name" },
        // The referring-partner link picker (curated link field — Doug's
        // 2026-07-22 report: there was no way to set it in the app).
         { name: "referringPartnerId", span: 6, label: "Referring partner" }],
        [{ name: "engagementStatus", span: 3 }, { name: "engagementStartDate", span: 3 },
         { ro: "mentorProfileName", label: "Mentor", span: 3 }, { name: "meetingCadence", span: 3 }],
        [{ name: "holdEndDate", span: 4 }, { name: "closeDate", span: 4 }, { name: "closeReason", span: 4 }],
      ] },
      { label: "Outcomes", grow: 2, basis: 40, rows: [
        [{ checks: [{ name: "newBusinessStarted", label: "New business started" },
                    { name: "newLocationOpened", label: "New location opened" },
                    { name: "significantRevenueIncrease", label: "Significant revenue increase" },
                    { name: "significantEmploymentIncrease", label: "Significant employment increase" }] }],
        [{ name: "revenueIncreasePercentage", span: 4, label: "Revenue increase %" },
         { name: "employmentIncreasePercentage", span: 4, label: "Employment increase %" }],
      ] },
      { label: "Mentoring need & focus", grow: 3, basis: 52, rows: [
        [{ name: "mentoringFocusAreas", span: 12 }],
        [{ name: "mentoringNeedsDescription", span: 12 }],
      ] },
      { label: "Engagement notes", grow: 2, basis: 44, rows: [
        [{ name: "engagementNotes", span: 12 }],
      ] },
    ] },
    // Company form per mockup v3 (prompt v0.2): Identity / Web presence /
    // Addresses / Notes, in that order. `noExtras` — schema fields the mockup
    // doesn't place are candidates, not requirements (standing rule 2): they
    // never auto-render in an "Additional details" dump; placing one is an
    // explicit layout decision.
    Account: { noExtras: true, groups: [
      { label: "Identity", grow: 3, basis: 52, rows: [
        [{ name: "name", span: 6, label: "Company name" }, { name: "phoneNumber", span: 3 }, { name: "emailAddress", span: 3 }],
        [{ name: "cOrganizationType", span: 3 }, { name: "cBusinessStage", span: 3 },
         { name: "industry", span: 3 }, { name: "sicCode", span: 3, label: "SIC code" }],
        [{ name: "cIndustrySector", span: 6 }, { name: "cIndustrySubsector", span: 6 }],
      ] },
      { label: "Web presence", grow: 1, basis: 28, rows: [
        [{ name: "website", span: 6 }, { name: "cLinkedInPage", span: 6, label: "LinkedIn page" }],
      ] },
      // Billing left, shipping right (the shared address block includes Country).
      { label: "Addresses", grow: 3, basis: 52, rows: [
        [{ addr: "billingAddress", span: 6, title: "Billing" },
         { addr: "shippingAddress", span: 6, title: "Shipping", sameAs: "billingAddress" }],
      ] },
      { label: "Notes", grow: 2, basis: 44, rows: [
        [{ name: "description", span: 12 }],
        [{ name: "cClientNotes", span: 12, label: "Client notes" }],
      ] },
    ] },
    // Client Business Profile per the mockup-v4 process (2026-07-16): every
    // schema field explicitly placed or excluded (`noExtras`), groups sized
    // as packable panels. The previously-unplaced fields (state of formation,
    // industry sector, employees, fiscal year end, social media, local
    // licenses) now have homes; the read-only revenue figure shows inside
    // Financials; the record name + revenue Currency/Converted companions
    // are excluded (DETAILS_REMOVED_FIELDS).
    CClientProfile: { noExtras: true, groups: [
      { label: "Business structure", grow: 2, basis: 46, rows: [
        // Go To Market Date: the first day the business offered its products
        // in the market (Doug, 12-13-26), beside the formation date. Its help
        // line and its no-later-than-today rule come with the field from the
        // server; absent until the CRM has the field.
        [{ name: "legalEntityType", span: 4 }, { name: "stateOfFormation", span: 4 }, { name: "formationDate", span: 4 },
         { name: "goToMarketDate", span: 4, label: "Go To Market Date" }],
        [{ name: "industrySector", span: 6 }, { name: "numberOfEmployees", span: 3 }, { name: "fiscalYearEndMonth", span: 3 }],
        [{ checks: [{ name: "isHomeBased", label: "Home based" },
                    { name: "federalEinOnFile", label: "Federal EIN on file" },
                    { name: "ohioVendorsLicenseOnFile", label: "Ohio vendors license on file" },
                    { name: "registeredOnSamGov", label: "Registered on SAM.gov" }] }],
        [{ name: "localLicensesAndPermits", span: 12 }],
      ] },
      { label: "Financials", grow: 2, basis: 40, rows: [
        [{ name: "annualRevenueRange", span: 4 }, { name: "revenueTrend", span: 4 }, { name: "profitabilityStatus", span: 4 }],
        [{ name: "mostRecentFullYearRevenue", span: 6, label: "Most recent full-year revenue" }],
        [{ name: "fundingSourcesUsedToDate", span: 12 }],
      ] },
      { label: "Sales & market", grow: 2, basis: 44, rows: [
        [{ name: "primaryCustomerType", span: 8 }, { name: "geographicMarketReach", span: 4 }],
        [{ name: "salesChannels", span: 6 }, { name: "socialMediaPresence", span: 6 }],
        [{ checks: [{ name: "conductsBusinessOnline", label: "Conducts business online" },
                    { name: "hasGoogleBusinessProfile", label: "Has Google Business Profile" },
                    { name: "usesEmailMarketing", label: "Uses email marketing" }] }],
      ] },
      { label: "Certifications & owner demographics", grow: 2, basis: 40, rows: [
        [{ name: "certificationsHeld", span: 12 }],
        [{ name: "clientEthnicity", span: 4 }, { name: "clientRace", span: 4 }, { name: "clientVeteranStatus", span: 4 }],
      ] },
      { label: "Goals", grow: 2, basis: 44, rows: [[{ name: "description", span: 12, label: "What does the client want help with?" }]] },
    ] },
    // Partnership profile (Doug's 2026-07-18 report): a curated form instead
    // of the generic "Additional details" dump. `description` (the intake
    // form's enum-drift triage note) is excluded server-side; **Partner
    // Notes is THE notes field** — it feeds the Overview's Partner Notes
    // panel. The record name mirrors the company (excluded, header shows it).
    CPartnerProfile: { noExtras: true, groups: [
      { label: "Partnership", grow: 2, basis: 46, rows: [
        // The company the partnership is WITH (curated link picker, Doug
        // 2026-08-16) — first, because it identifies the organisation, and the
        // only way in the app to attach a company to a partner that has none.
        // Its "+ New company" creates the Account when the CRM hasn't got it.
        [{ name: "partnerCompanyId", span: 6, label: "Company" }],
        // Partner manager is a curated link picker (CPartnerProfile.partnerManager
        // → CMentorProfile), which is how the partner gets re-assigned — it rides
        // in the top row because it decides who owns the relationship.
        [{ name: "partnershipStatus", span: 3 }, { name: "partnershipType", span: 3 },
         { name: "partnerManagerId", span: 3, label: "Partner manager" },
         { name: "partnerContactCadence", span: 3, label: "Contact cadence" }],
        [{ name: "partnershipStartDate", span: 4 }, { name: "partnershipAgreementDate", span: 4 },
         { name: "lastContacted", span: 4 }],
      ] },
      { label: "Value & goals", grow: 2, basis: 40, rows: [
        [{ name: "partnershipValue", span: 6 }, { name: "cBMValueProvided", span: 6 }],
        [{ name: "relationGoalsEst", span: 6, label: "Relationship goals established" }],
      ] },
      { label: "Partner notes", grow: 3, basis: 52, rows: [
        [{ name: "partnerNotes", span: 12 }],
      ] },
    ] },
    // Funder profile (same pass as partner, Doug's 2026-07-18 ruling): curated
    // form, no generic dump. Here `description` IS the funder-notes field (it
    // feeds the Overview's Funder Notes panel), so it stays — labeled "Funder
    // notes" since v0.153.0. Total contribution is CRM-computed (read-only on
    // the strip); its currency companion is excluded like the client profile's
    // revenue companions.
    CSponsorProfile: { noExtras: true, groups: [
      { label: "Funding", grow: 1, basis: 32, rows: [
        // The funder's company (curated link picker, Doug 2026-08-16) — same
        // role as on the partner form, including "+ New company" for a funder
        // the CRM has no Account for (prod's only funder was in exactly that
        // state).
        [{ name: "sponsorCompanyId", span: 6, label: "Company" }],
        // Funder manager is the curated link picker (CSponsorProfile.cBMSponsorManager
        // → CMentorProfile) — how a funder gets re-assigned. Leads the row for the
        // same reason it does on the partner form: it decides who owns the record.
        [{ name: "cBMSponsorManagerId", span: 4, label: "Funder manager" },
         { name: "lastContribution", span: 4 }, { name: "lastContacted", span: 4 }],
        // Ruling 67: the funder status; absent until the CRM has the field.
        // The contact cadence likewise, the partner form's twin (#164).
        [{ name: "funderStatus", span: 4, label: "Funder status" },
         { name: "funderContactCadence", span: 4, label: "Contact cadence" }],
      ] },
      { label: "Funder notes", grow: 3, basis: 52, rows: [
        [{ name: "description", span: 12, label: "Funder notes" }],
      ] },
    ] },
    // Contact form — curated for a FAST add/edit (Doug's 2026-07-23 ruling:
    // the create-contact screen must let staff add a session / partner / funder
    // contact as quickly as possible). `noExtras` — like every other entity,
    // unplaced schema fields are dropped, never dumped into an "Additional
    // details" pile. Deliberately OMITTED: the consent bools (privacy policy /
    // terms of use / code of conduct — staff can't accept these on the
    // contact's behalf) and the CRM fields this app never uses (opportunity
    // role, the three acceptance-status enums, account role, spouse name,
    // personal profile, suffix / middle name, how-heard, employment
    // status, meeting preference, LinkedIn, description). The essentials pack
    // into one band: who they are, how to reach them, their role, address.
    Contact: { noExtras: true, groups: [
      { label: "Name", grow: 1, basis: 30, rows: [
        [{ name: "salutationName", span: 2, label: "Salutation" }, { name: "firstName", span: 4 },
         { name: "lastName", span: 4 }, { name: "cPreferredName", span: 2, label: "Preferred" }],
        // The contact's birthday (Doug, 12-13-26): the Contact's own Birthday
        // field. The server leaves it off the {{abbr}} contacts' forms, whose
        // birthdays are edited in My Profile.
        [{ name: "cBirthday", span: 4, label: "Birthday" }],
      ] },
      { label: "Contact information", grow: 2, basis: 38, rows: [
        [{ name: "emailAddress", span: 6 }, { name: "phoneNumber", span: 3 }, { name: "title", span: 3, label: "Job title" }],
        [{ name: "cContactType", span: 12, label: "Contact type" }],
      ] },
      { label: "Address", grow: 2, basis: 38, rows: [[{ addr: "address", span: 12 }]] },
      { label: "Preferences", grow: 1, basis: 26, rows: [
        [{ name: "cPreferredContactMethod", span: 6, label: "Contact via" }, { name: "cNotificationPreference", span: 6 }],
        [{ checks: [{ name: "doNotCall", label: "Do not call" },
                    { name: "cMarketingOptIn", label: "Marketing opt-in" }] }],
      ] },
    ] },
  };

  // Account fields by business relationship. The system discriminators are
  // edited nowhere (intake/orchestrators own them); each domain's Company form
  // additionally excludes the OTHER domains' relationship fields (mentor-domain
  // accounts are client accounts — Doug's 2026-07-13 scoping ruling).
  var ACCOUNT_SYSTEM_FIELDS = ["cAccountType", "cClientStatus", "cCompanyType", "type"];
  // Removed from this app's forms entirely (mockup-v4 field triage — the CRM
  // fields stay untouched for other workflows). Account (prompt v0.2): the
  // sponsor pledge currency + partner-org target population, the system-
  // managed applicant timestamp, and the contact-level role attribute.
  // CClientProfile: the record name (intake-derived; the card title already
  // identifies the record) and the revenue Currency/Converted companions of
  // the read-only revenue figure.
  var DETAILS_REMOVED_FIELDS = {
    Account: ["cAnnualPledgeAmountCurrency", "cTargetPopulation",
      "cApplicantSinceTimestamp", "contactRole"],
    CClientProfile: ["name", "mostRecentFullYearRevenueCurrency",
      "mostRecentFullYearRevenueConverted"],
    // CEngagement: the Assign-action date stamp and the session statistics the
    // CRM/app maintain — still visible on the summary strip, just never
    // hand-editable. `name` is NOT here: it is editable on the Engagement panel
    // (see DETAILS_LAYOUTS). It stays out of the strip's cells the same way
    // every entity's name does — `stripCells` skips it because the page header
    // already shows it.
    CEngagement: ["engagementAssignedDate", "lastSessionDate",
      "nextSessionDateTime", "totalSessions", "totalSessionsLast30Days",
      "totalSessionHours"],
    // CPartnerProfile: the record name mirrors the company (header shows it);
    // `description` is excluded server-side.
    CPartnerProfile: ["name"],
    // CSponsorProfile: name as above; the currency companion of the computed
    // total-contribution figure (the figure itself stays on the strip).
    CSponsorProfile: ["name", "totalContributionCurrency"],
  };
  // Account-level partner fields. The five that DUPLICATED CPartnerProfile
  // (status / type / cadence / start date / agreement date) were deleted from
  // the CRM 2026-07-24 after they drifted apart from the partnership record
  // that the grid and Overview actually read — the cPartnerNotes lesson
  // (v0.91.0) repeated across five fields. What remains: the organization type
  // (no twin on CPartnerProfile) and the retired notes twin.
  var ACCOUNT_PARTNER_FIELDS = ["cPartnerOrganizationType", "cPartnerNotes"];
  var ACCOUNT_SPONSOR_FIELDS = ["cSponsorshipLevel", "cSponsorshipStartDate", "cSponsorshipRenewalDate", "cSponsorNotes"];
  // The other domains keep a curated group of their own relationship fields.
  var ACCOUNT_DOMAIN_GROUPS = {
    // No cPartnerNotes row: the Account-level notes twin confused edits —
    // the ONE Partner Notes field is CPartnerProfile.partnerNotes (it feeds
    // the Overview panel), edited on the Partnership strip (Doug's
    // 2026-07-18 report: notes typed here never showed on the Overview).
    // Status / type / cadence / dates used to live here too; those Account
    // fields were deleted CRM-side (see ACCOUNT_PARTNER_FIELDS) — the
    // partnership record is the single source. What's left is genuinely
    // company-level.
    partnersessions: { label: "Partnership", rows: [
      [{ name: "cPartnerOrganizationType", span: 6 }],
      [{ checks: ["cPublicAnnouncementAllowed"] }],
    ] },
    // No cSponsorNotes row (same fix as partner): the Account-level notes
    // twin is retired — the ONE Sponsor Notes field is
    // CSponsorProfile.description (it feeds the Overview panel), edited on
    // the Sponsorship strip.
    sponsorsessions: { label: "Sponsorship", rows: [
      [{ name: "cSponsorshipLevel", span: 4 }, { name: "cSponsorshipStartDate", span: 4 }, { name: "cSponsorshipRenewalDate", span: 4 }],
      [{ checks: ["cPublicAnnouncementAllowed"] }],
    ] },
  };

  // The exclude set for an entity's form AND view (the view must not display
  // fields the edit form doesn't manage).
  function detailsExcludes(entity) {
    var ex = {};
    (DETAILS_REMOVED_FIELDS[entity] || []).forEach(function (n) { ex[n] = 1; });
    if (entity !== "Account") return ex;
    ACCOUNT_SYSTEM_FIELDS.forEach(function (n) { ex[n] = 1; });
    if (SLUG === "mentorsessions") {
      ACCOUNT_PARTNER_FIELDS.concat(ACCOUNT_SPONSOR_FIELDS).forEach(function (n) { ex[n] = 1; });
      ex.cPublicAnnouncementAllowed = 1;
    } else if (SLUG === "partnersessions") {
      ACCOUNT_SPONSOR_FIELDS.forEach(function (n) { ex[n] = 1; });
      // Client-specific notes have no place on a partner's company (Doug's
      // 2026-07-18 report), and the Account-level partner-notes twin is
      // retired — CPartnerProfile.partnerNotes is the one notes field.
      ["description", "cClientNotes", "cPartnerNotes"].forEach(function (n) { ex[n] = 1; });
    } else if (SLUG === "sponsorsessions") {
      ACCOUNT_PARTNER_FIELDS.forEach(function (n) { ex[n] = 1; });
      // Client-specific notes have no place on a sponsor's company, and the
      // Account-level sponsor-notes twin is retired —
      // CSponsorProfile.description is the one notes field.
      ["description", "cClientNotes", "cSponsorNotes"].forEach(function (n) { ex[n] = 1; });
    }
    return ex;
  }

  function detailsLayoutFor(entity) {
    var base = DETAILS_LAYOUTS[entity];
    if (entity === "Account" && ACCOUNT_DOMAIN_GROUPS[SLUG]) {
      return { noExtras: base.noExtras, groups: base.groups.concat([ACCOUNT_DOMAIN_GROUPS[SLUG]]) };
    }
    return base || { groups: [] };
  }

  // Build one section's grouped form body. Returns the element; every editable
  // input carries data-field, so the snapshot/diff save machinery is unchanged.
  function layoutForm(sec, layout) {
    var byName = {}; (sec.fields || []).forEach(function (f) {
      // Stamp each field with its section's entity so a wysiwyg editor's
      // image-upload hook can name the record type it stores against.
      f.entity = sec.entity;
      byName[f.name] = f;
    });
    var exclude = detailsExcludes(sec.entity);
    var used = {};
    var body = document.createElement("div"); body.className = "sxf";

    function fieldCell(cell) {
      var f = byName[cell.name];
      used[cell.name] = 1;
      if (!f || exclude[cell.name]) return null;
      if (cell.label) f = Object.assign({}, f, { label: cell.label });
      var el = f.editable ? detailsEditField(f) : detailsReadField(f);
      el.classList.add("sxf__c" + (cell.span || 12));
      return el;
    }

    // Each layout row is ONE flex line (fields never orphan onto random
    // lines); the group's rows live in a .sxf__rows stack.
    function grid(rows) {
      var g = document.createElement("div"); g.className = "sxf__rows";
      rows.forEach(function (row) {
        var line = document.createElement("div"); line.className = "sxf__row";
        row.forEach(function (cell) {
          var el = null;
          if (cell.name) el = fieldCell(cell);
          else if (cell.checks) {
            var box = document.createElement("div"); box.className = "sxf__checks sxf__c12";
            cell.checks.forEach(function (n) {
              var nm = n.name || n;
              used[nm] = 1;
              var f = byName[nm];
              if (!f || !f.editable || exclude[nm]) return;
              if (n.label) f = Object.assign({}, f, { label: n.label });
              box.appendChild(detailsEditField(f));
            });
            el = box.childNodes.length ? box : null;
          } else if (cell.addr) {
            el = addressBlock(byName, used, cell.addr, cell.sameAs, cell.span, cell.title);
          } else if (cell.ro) {
            var v = dv(sec, cell.ro);
            if (v) {
              el = document.createElement("div"); el.className = "cbm-field sxf__c" + (cell.span || 3);
              var lab = document.createElement("label"); lab.textContent = cell.label || cell.ro;
              var inp = document.createElement("input"); inp.type = "text"; inp.value = String(v); inp.disabled = true;
              tieLabel(lab, inp, lab.textContent);
              el.appendChild(lab); el.appendChild(inp);
            }
          }
          if (el) line.appendChild(el);
        });
        if (line.childNodes.length) g.appendChild(line);
      });
      return g;
    }

    // Groups are PACKABLE PANELS (mockup v4): each has a natural width
    // (`basis` rem, sized to its widest row) and a `grow` weight; panels
    // flow left-to-right and every band always fills the window width.
    (layout.groups || []).forEach(function (g) {
      var wrap = document.createElement("div"); wrap.className = "sxf__group";
      wrap.style.flex = (g.grow || 2) + " 1 " + (g.basis || 44) + "rem";
      if (g.label) {
        var h = document.createElement("div"); h.className = "sxf__glabel"; h.textContent = g.label;
        wrap.appendChild(h);
      }
      var gr = grid(g.rows || []);
      if (!gr.childNodes.length) return;  // whole group missing on this CRM — skip
      wrap.appendChild(gr);
      body.appendChild(wrap);
    });

    // Everything editable the layout didn't place (and read-only computed
    // values). Suppressed for layouts flagged `noExtras` (prompt v0.2 standing
    // rule 2): unplaced schema fields need an explicit placement decision.
    var leftovers = layout.noExtras ? []
      : (sec.fields || []).filter(function (f) { return !used[f.name] && !exclude[f.name]; });
    if (leftovers.length) {
      var wrap2 = document.createElement("div"); wrap2.className = "sxf__group";
      wrap2.style.flex = "2 1 44rem";
      if ((layout.groups || []).length) {
        var h2 = document.createElement("div"); h2.className = "sxf__glabel"; h2.textContent = "Additional details";
        wrap2.appendChild(h2);
      }
      var g2 = document.createElement("div"); g2.className = "sxf__rows";
      var line2 = document.createElement("div"); line2.className = "sxf__row";
      leftovers.forEach(function (f) {
        var wide = f.type === "text" || f.type === "wysiwyg";
        var el = f.editable ? detailsEditField(f) : detailsReadField(f);
        el.classList.add(wide ? "sxf__c12" : "sxf__c4");
        line2.appendChild(el);
      });
      g2.appendChild(line2);
      wrap2.appendChild(g2);
      body.appendChild(wrap2);
    }
    return body;
  }

  // --- Reusable address block (postal layout; built once, used everywhere) ---
  // Row 1: Address line 1 (8) | Address line 2 (4); Row 2: City (6) | State
  // (2, select) | ZIP (4). EspoCRM stores one multi-line street field — line 1
  // is its first line, line 2 the rest (rejoined on save via readField's
  // "addressStreet" handling). `sameAs` adds the "Same as billing address"
  // checkbox: checked = shipping inputs dimmed/disabled and mirrored from
  // billing (the CRM models this as copied values — there is no flag).
  var US_STATES = ["AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL",
    "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH",
    "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT",
    "VA", "WA", "WV", "WI", "WY"];

  function addressBlock(byName, used, prefix, sameAs, span, title) {
    ["Street", "City", "State", "PostalCode", "Country"].forEach(function (s) { used[prefix + s] = 1; });
    if (!byName[prefix + "Street"] && !byName[prefix + "City"]) return null;  // entity has no such address
    var outer = document.createElement("div"); outer.className = "sxf__c" + (span || 12);
    var tl = null;
    if (title) {
      tl = document.createElement("div"); tl.className = "sxf__sublabel"; tl.textContent = title;
      outer.appendChild(tl);
    }
    var block = document.createElement("div"); block.className = "sxf__addr";

    function labeled(label, input, span) {
      var w = document.createElement("div"); w.className = "cbm-field sxf__c" + span;
      var l = document.createElement("label"); l.textContent = label;
      tieLabel(l, input, label);
      w.appendChild(l); w.appendChild(input); return w;
    }
    // Street: two visible line inputs, ONE data-field (the line-1 cell) so the
    // save/diff machinery sees one street value; readField("addressStreet")
    // finds line 2 through the shared grid and rejoins them.
    var street = String((byName[prefix + "Street"] || {}).value || "");
    var parts = street.split("\n");
    var a1 = document.createElement("input"); a1.type = "text"; a1.className = "sxf__a1"; a1.value = parts[0] || "";
    var a2 = document.createElement("input"); a2.type = "text"; a2.className = "sxf__a2"; a2.value = parts.slice(1).join(", ");
    var sw = labeled("Address line 1", a1, 8);
    sw.dataset.field = prefix + "Street"; sw.dataset.type = "addressStreet";
    block.appendChild(sw); block.appendChild(labeled("Address line 2", a2, 4));

    function plain(suffix, label, span, makeEl) {
      var f = byName[prefix + suffix];
      var input = makeEl();
      input.dataset.field = prefix + suffix; input.dataset.type = "varchar";
      input.value = f && f.value != null ? String(f.value) : "";
      block.appendChild(labeled(label, input, span));
      return input;
    }
    var city = plain("City", "City", 6, function () { var i = document.createElement("input"); i.type = "text"; return i; });
    var state = plain("State", "State", 2, function () {
      var sel = document.createElement("select");
      var cur = String((byName[prefix + "State"] || {}).value || "");
      var opts = US_STATES.slice();
      if (cur && opts.indexOf(cur) < 0) opts.unshift(cur);
      sel.appendChild(new Option("", ""));
      opts.forEach(function (s) { sel.appendChild(new Option(s, s)); });
      return sel;
    });
    state.value = String((byName[prefix + "State"] || {}).value || "");
    var zip = plain("PostalCode", "ZIP", 4, function () { var i = document.createElement("input"); i.type = "text"; return i; });
    // Country belongs with the rest of the address, not off in Additional details.
    var country = byName[prefix + "Country"]
      ? plain("Country", "Country", 6, function () { var i = document.createElement("input"); i.type = "text"; return i; })
      : null;

    if (sameAs) {
      var same = document.createElement("label"); same.className = "sxf__same";
      var cb = document.createElement("input"); cb.type = "checkbox";
      same.appendChild(cb); same.appendChild(document.createTextNode(" Same as billing"));
      // Inline in the column's sub-header (mockup v3), else on its own line.
      (tl || outer).appendChild(same);
      var mine = { City: city, State: state, PostalCode: zip, Country: country };
      function mirror() {
        if (!cb.checked) return;
        var form = outer.closest(".sxf"); if (!form) return;
        var bs = form.querySelector('[data-field="' + sameAs + 'Street"]');
        if (bs) {
          a1.value = bs.querySelector(".sxf__a1").value;
          a2.value = bs.parentNode.querySelector(".sxf__a2").value;
        }
        ["City", "State", "PostalCode", "Country"].forEach(function (s) {
          var src = form.querySelector('[data-field="' + sameAs + s + '"]');
          var dst = mine[s];
          if (!src || !dst) return;
          if (dst.tagName === "SELECT" && src.value &&
              !Array.prototype.some.call(dst.options, function (o) { return o.value === src.value; })) {
            dst.appendChild(new Option(src.value, src.value));
          }
          dst.value = src.value;
        });
      }
      function setDim(on) {
        block.classList.toggle("sxf__dim", on);
        [a1, a2, city, state, zip, country].forEach(function (i) { if (i) i.disabled = on; });
      }
      // Checking copies billing over the shipping inputs (the save then writes
      // billing values); unchecking restores what was there before.
      var stash = null;
      cb.addEventListener("change", function () {
        if (cb.checked) {
          stash = { a1: a1.value, a2: a2.value, city: city.value, state: state.value,
                    zip: zip.value, country: country ? country.value : "" };
          setDim(true); mirror();
        } else {
          setDim(false);
          if (stash) {
            a1.value = stash.a1; a2.value = stash.a2; city.value = stash.city;
            state.value = stash.state; zip.value = stash.zip;
            if (country) country.value = stash.country;
          }
        }
      });
      // Keep mirroring while checked when the billing fields are edited.
      setTimeout(function () {
        var form = outer.closest(".sxf"); if (!form) return;
        form.addEventListener("input", function (e) {
          if (!cb.checked || !e.target.closest) return;
          if (String((e.target.dataset || {}).field || "").indexOf(sameAs) === 0) { mirror(); return; }
          // The street line inputs carry no data-field of their own — match by
          // their address grid containing the billing street cell.
          var grid3 = e.target.closest(".sxf__addr");
          if (grid3 && grid3.querySelector('[data-field="' + sameAs + 'Street"]')) mirror();
        });
        // Pre-check when shipping already equals billing (and isn't empty).
        var same0 = true, any = false;
        var bs = form.querySelector('[data-field="' + sameAs + 'Street"]');
        var bvals = {
          street: bs ? (bs.querySelector(".sxf__a1").value + "\n" + bs.parentNode.querySelector(".sxf__a2").value).replace(/\n$/, "") : "",
          city: (form.querySelector('[data-field="' + sameAs + 'City"]') || {}).value || "",
          state: (form.querySelector('[data-field="' + sameAs + 'State"]') || {}).value || "",
          zip: (form.querySelector('[data-field="' + sameAs + 'PostalCode"]') || {}).value || "",
          country: (form.querySelector('[data-field="' + sameAs + 'Country"]') || {}).value || "",
        };
        var svals = {
          street: (a1.value + "\n" + a2.value).replace(/\n$/, ""),
          city: city.value, state: state.value, zip: zip.value,
          country: country ? country.value : "",
        };
        Object.keys(bvals).forEach(function (k) {
          if (bvals[k] || svals[k]) any = true;
          if (bvals[k] !== svals[k]) same0 = false;
        });
        if (any && same0) { cb.checked = true; setDim(true); }
      }, 0);
    }
    outer.appendChild(block);
    // Paste a whole address into line 1 and it splits across this block. One
    // attach() covers all three blocks the layouts build (the Contact address,
    // and Company billing + shipping). The shared module writes through
    // bubbling `input` events, which is what keeps the "Same as billing"
    // mirror above in step, and it refuses a State the <select> does not offer.
    if (window.CBMAddress) {
      window.CBMAddress.attach({
        line1: a1, line2: a2, city: city, state: state,
        postalCode: zip, country: country, anchor: block,
      });
    }
    return outer;
  }

  // === Edit mode (per section): the grouped form + Save/Cancel ===
  function panelEditForm(sec, key) {
    var dkey = editDraftKey(sec.entity, sec.id);
    var draft = readEditDraft(dkey);
    // Restore (the banner's button) re-renders the form with the stashed
    // values merged in; those fields then always count as changes (their
    // snapshot is a sentinel), so Save writes exactly what was restored.
    var applying = detailsDraftApply[key];
    delete detailsDraftApply[key];
    var buildSec = sec;
    if (applying) {
      buildSec = Object.assign({}, sec, {
        fields: (sec.fields || []).map(function (f) {
          return applying[f.name] !== undefined
            ? Object.assign({}, f, { value: applying[f.name] }) : f;
        }),
      });
    }
    // Contact details (#136): where the server marks the contact, its email,
    // phone, postal address and job title leave the form and are shown as
    // four lists under it (contactDetailsBlock).
    var listsOn = sec.entity === "Contact" && sec.contactDetails === true;
    var body = layoutForm(buildSec, listsOn ? contactLayoutWithLists() : detailsLayoutFor(sec.entity));
    var snap = {};
    Array.prototype.forEach.call(body.querySelectorAll("[data-field]"), function (el) {
      snap[el.dataset.field] = JSON.stringify(readField(el));
    });
    if (applying) {
      Object.keys(applying).forEach(function (fn) {
        if (fn in snap) snap[fn] = "restored-draft";  // never equals a JSON.stringify result => dirty
      });
    }
    detailsSnapshot[key] = snap;
    var notice = document.createElement("p"); notice.className = "sx__dpanel-error"; notice.hidden = true;
    // Save/Cancel render at BOTH the top of the form and the (sticky) bottom
    // (Doug's ruling 2026-07-19: the top pair means no scrolling to save on a
    // long form). Both pairs share state — one dirty scan drives them all.
    var saveBtns = [], statusEls = [];
    function countDirty() {
      var n = 0;
      Array.prototype.forEach.call(body.querySelectorAll("[data-field]"), function (el) {
        if (JSON.stringify(readField(el)) !== snap[el.dataset.field]) n++;
      });
      return n;
    }
    function doSave() { savePanel(sec, key, body, saveBtns, notice); }
    function doCancel(ev) {
      var btn = ev.currentTarget;
      // Discarding typed work needs a second click (two-step, no browser
      // dialogs — the Remove-button convention). A clean form just closes.
      if (countDirty() && uiOn()) {
        var discard = function () { clearEditDraft(dkey); delete detailsEditSet[key]; repaintDetails(key); };
        // In its Edit pop-up, the question takes the foot's place (UI-18:
        // one pop-up at a time).
        if (uiEditDlgs[key]) {
          uiEditDlgs[key].ask("Discard your changes?", [
            { label: "Discard changes", danger: true, run: function () { discard(); return false; } },
          ], "Keep editing");
          return;
        }
        uiConfirm("Discard your changes to this section?", "Discard changes", true).then(function (yes) { if (yes) discard(); });
        return;
      }
      if (countDirty() && btn.dataset.armed !== "1") {
        btn.dataset.armed = "1"; btn.textContent = "Discard changes?";
        return;
      }
      clearEditDraft(dkey);
      delete detailsEditSet[key]; repaintDetails(key);
    }
    function actionsRow(cls) {
      var row = document.createElement("div"); row.className = "sx__dpanel-actions " + cls;
      var status = document.createElement("span"); status.className = "sxf__savestatus"; status.textContent = "No changes yet";
      var cancel = document.createElement("button"); cancel.type = "button"; cancel.className = "cbm-button cbm-button--secondary"; cancel.textContent = "Cancel";
      cancel.addEventListener("click", doCancel);
      var save = document.createElement("button"); save.type = "button"; save.className = "cbm-button"; save.textContent = "Save changes";
      // NEVER disabled on a clean form (the standing rule, and Doug's 2026-08-16
      // report: opening the Company card and pressing Save did nothing, reading
      // as an unresponsive app). Save on an unchanged form is a legitimate
      // action — it means "I'm done here" — and savePanel closes the panel
      // without a CRM write. Only the in-flight disable below remains.
      save.addEventListener("click", doSave);
      row.appendChild(status); row.appendChild(cancel); row.appendChild(save);
      saveBtns.push(save); statusEls.push(status);
      return row;
    }
    // Live diff feedback: a gold dot marks each field that differs from its
    // loaded value, and the bars narrate what a Save will write. The
    // scan reuses the snapshot/readField diff the save itself runs; "click"
    // covers rich-text toolbar actions, which fire no native input event.
    // The same scan AUTOSAVES the dirty fields as the localStorage draft.
    var scanTimer = null;
    function scanDirty() {
      // The form may have been saved/cancelled while this debounce was
      // pending — never let a late scan resurrect the cleared draft.
      if (!detailsEditSet[key]) return;
      var n = 0, dirtyVals = {};
      Array.prototype.forEach.call(body.querySelectorAll("[data-field]"), function (el) {
        var v = readField(el);
        var dirty = JSON.stringify(v) !== snap[el.dataset.field];
        (el.closest(".cbm-field") || el).classList.toggle("sxf__dirty", dirty);
        if (dirty) { n++; dirtyVals[el.dataset.field] = v; }
      });
      var label = n ? n + (n === 1 ? " field" : " fields") + " changed" : "No changes yet";
      // The status text carries "how much will be written"; the button stays
      // clickable either way (see actionsRow).
      statusEls.forEach(function (s) { s.textContent = label; });
      if (n) saveEditDraft(dkey, dirtyVals); else clearEditDraft(dkey);
    }
    ["input", "change", "click", "keyup"].forEach(function (ev) {
      body.addEventListener(ev, function () { clearTimeout(scanTimer); scanTimer = setTimeout(scanDirty, 150); });
    });
    var wrap = document.createElement("div");
    wrap.appendChild(actionsRow("sx__dpanel-actions--top"));
    // A stashed draft from an earlier visit is OFFERED, never silently applied.
    if (draft && !applying) {
      var bar = document.createElement("div"); bar.className = "sxf__draftbar";
      var msg = document.createElement("span");
      msg.textContent = "You have unsaved changes on this form from earlier.";
      var restore = document.createElement("button"); restore.type = "button"; restore.className = "sxd__btn"; restore.textContent = "Restore them";
      restore.addEventListener("click", function () {
        detailsDraftApply[key] = draft; repaintDetails(key);
      });
      var discard = document.createElement("button"); discard.type = "button"; discard.className = "sxd__btn"; discard.textContent = "Discard";
      discard.addEventListener("click", function () { clearEditDraft(dkey); bar.remove(); });
      bar.appendChild(msg); bar.appendChild(restore); bar.appendChild(discard);
      wrap.appendChild(bar);
    }
    wrap.appendChild(body);
    // Every address of a contact (#136): the server sends the list only
    // where the feature is switched on, and only for the record's own contacts.
    if (listsOn) {
      wrap.appendChild(contactDetailsBlock(sec, key, function () {
        // What the member has typed in the form and not saved, for the
        // form's return after an action's pop-up.
        var vals = {}, n = 0;
        Array.prototype.forEach.call(body.querySelectorAll("[data-field]"), function (el) {
          var v = readField(el);
          if (JSON.stringify(v) !== snap[el.dataset.field]) { vals[el.dataset.field] = v; n++; }
        });
        return n ? vals : null;
      }));
    } else if (sec.entity === "Contact" && currentDetails && currentDetails.allAddresses && ("otherEmails" in sec)) {
      wrap.appendChild(otherEmailsBlock(sec));
    }
    wrap.appendChild(notice);
    wrap.appendChild(actionsRow("sx__dpanel-actions--sticky"));
    return wrap;
  }

  // === Contact details: four lists (#136, task 4; CONTACT_DETAILS) ===
  // A contact's emails, phones, postal addresses and companies, each with
  // its label and dates, ended entries apart, drawn by the shared piece
  // /shared/contact-details.js so every form that edits a contact shows the
  // same lists. One code path for Client, Partner and Funder Management:
  // nothing here reads SLUG. Each action saves at once through the contact's
  // own endpoints; none is one of the form's fields, so Save changes and the
  // draft never carry them.
  var CONTACT_LIST_FIELDS = { emailAddress: 1, phoneNumber: 1, title: 1 };
  // The Contact form without the fields the lists replace.
  function contactLayoutWithLists() {
    var base = DETAILS_LAYOUTS.Contact;
    return { noExtras: base.noExtras, groups: base.groups.map(function (g) {
      return Object.assign({}, g, { rows: g.rows.map(function (row) {
        return row.filter(function (cell) { return !cell.addr && !CONTACT_LIST_FIELDS[cell.name]; });
      }).filter(function (row) { return row.length; }) });
    }).filter(function (g) { return g.rows.length; }) };
  }
  // The shared piece and its stylesheet load the first time a form needs
  // them, so a chapter with the feature off loads neither.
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
  // After an action, the record's contacts are read again and their values
  // put into the sections the page already holds, so the contacts table and
  // a reopened form show the new primary values. Nothing is repainted here.
  // The read takes seconds on a real CRM, with both windows closed: the table
  // shows the spinner meanwhile (#147). Answers false when the read failed.
  function refreshContactValues() {
    if (!currentDetail || !currentDetails) return Promise.resolve();
    var id = currentDetail.id;
    return busyOver(document.querySelector('#detailsSections [data-dkey="clientContacts"]'), api("/details/" + encodeURIComponent(id)).then(function (res) {
      if (!currentDetails || currentDetails._for !== id) return;
      var fresh = {};
      (res.contacts || []).forEach(function (c) { fresh[c.id] = c; });
      (currentDetails.contacts || []).forEach(function (c) {
        var f = fresh[c.id];
        if (f) { c.values = f.values; c.fields = f.fields; c.name = f.name; c.title = f.title; }
      });
    }, function () { return false; }));
  }
  var contactListsReturn = null;
  function contactDetailsBlock(sec, key, unsaved) {
    var block = document.createElement("div"); block.className = "sxd__cdetails";
    var host = document.createElement("div");
    var help = document.createElement("p"); help.className = "sxf__help sxd__cdetails-help";
    help.textContent = "A change to these lists is saved when you confirm it. Save changes is for the boxes above.";
    block.appendChild(host); block.appendChild(help);
    // An action's pop-up never opens over the contact's own Edit pop-up
    // (UI-18: one pop-up at a time). The Edit pop-up closes first, keeping
    // what was typed in it, and opens again when the action is over.
    var stash = null, reopen = false;
    // The list to return the keyboard to, when this form is the one opened
    // again after an action.
    var focus = contactListsReturn && contactListsReturn.id === sec.id ? contactListsReturn.kind : null;
    contactListsReturn = null;
    loadContactDetailsPiece().then(function () {
      window.CBMContactDetails.mount(host, {
        focus: focus,
        contactName: uiRowSecs[key] ? uiRowSecs[key].name : (sec.name || ""),
        request: function (method, path, body) {
          return api("/contacts/" + encodeURIComponent(sec.id) + "/details" + (path || ""),
            { method: method, body: body ? JSON.stringify(body) : undefined });
        },
        companies: function (text) {
          return api("/contactcompanies?q=" + encodeURIComponent(text)).then(function (r) { return (r && r.companies) || []; });
        },
        signIn: showLogin,
        // Ending a company asks about that company's records (task 5).
        companyRecords: function (row) {
          return api("/contacts/" + encodeURIComponent(sec.id) + "/details/" + encodeURIComponent(row.id) + "/records");
        },
        before: function () {
          stash = unsaved();
          var d = uiEditDlgs[key];
          reopen = !!d;
          if (d) { delete uiEditDlgs[key]; delete detailsEditSet[key]; d.close(); }
        },
        after: function (changed, data, kind) {
          var back = reopen, typed = stash;
          stash = null; reopen = false;
          // Ending a company may have ended this person on the record that
          // is open (task 5): they are a former contact now, so the page
          // reloads its contacts and their form does not open again.
          var endedHere = changed && data && currentDetail && (data.recordsEnded || []).some(function (r) {
            return r.recordId === currentDetail.id;
          });
          if (endedHere) { loadDetails(currentDetail.id).then(function () { refreshRecordViews(); }); return; }
          (changed ? refreshContactValues() : Promise.resolve()).then(function (read) {
            if (read !== false) return;
            var text = "Your change is saved. This page could not be read again, so it still shows the old value. Reload the page to see the new one.";
            if (window.CBMDialog) return CBMDialog.message({ title: "Saved, but not shown yet", text: text });
            notice("detailNotice", text, "warn");
          }).then(function () {
            if (!back) return;          // the form is on the page and never left
            if (changed) repaintDetails("clientContacts");
            var k = key;
            Object.keys(uiRowSecs).forEach(function (x) { if (/^c\d+$/.test(x) && uiRowSecs[x].sec.id === sec.id) k = x; });
            if (typed) detailsDraftApply[k] = typed;
            contactListsReturn = { id: sec.id, kind: kind };
            detailsEditSet[k] = true; repaintDetails(k);
          });
        },
      });
    }, function () {
      var p = document.createElement("p"); p.className = "sx__muted";
      p.textContent = "This contact's emails, phones, postal addresses and companies could not load. Reload the page and try again.";
      host.appendChild(p);
    });
    return block;
  }

  // A contact's other email addresses, one per line, with Add (#136). Mail
  // from any of them is filed on the contact's records. Add writes at once,
  // through the contact's own endpoint, and leaves the rest of the form and
  // anything typed in it as it is; it is not one of the form's fields, so
  // Save changes and the draft never carry it. The button is never greyed
  // out: a press that cannot act says why under the box (UI-8, UI-28).
  var otherEmailsSeq = 0;
  function otherEmailsBlock(sec) {
    // The form's own group markup (layoutForm), so the block reads as one
    // more group of the form and stacks in a narrow window.
    var block = document.createElement("div"); block.className = "sxf sxd__otheremails";
    var group = document.createElement("div"); group.className = "sxf__group";
    var glabel = document.createElement("div"); glabel.className = "sxf__glabel"; glabel.textContent = "Other email addresses";
    var rowsEl = document.createElement("div"); rowsEl.className = "sxf__rows";
    var row = document.createElement("div"); row.className = "sxf__row";
    var have = document.createElement("div"); have.className = "sxf__c6";
    var list = document.createElement("div");
    have.appendChild(list);
    function draw() {
      list.textContent = "";
      var rows = sec.otherEmails;
      var line;
      if (rows == null) {
        line = document.createElement("p"); line.className = "sx__muted";
        line.textContent = "This contact's other addresses could not be read. Close this form and open it again.";
        list.appendChild(line);
      } else if (!rows.length) {
        line = document.createElement("p"); line.className = "sx__muted";
        line.textContent = "None.";
        list.appendChild(line);
      } else {
        rows.forEach(function (a) {
          var d = document.createElement("div"); d.textContent = a; list.appendChild(d);
        });
      }
    }
    draw();
    var add = document.createElement("div"); add.className = "cbm-field sxf__c6";
    var id = "otherEmailAdd" + (++otherEmailsSeq);
    var addLabel = document.createElement("label"); addLabel.textContent = "Add an email address"; addLabel.htmlFor = id;
    var input = document.createElement("input"); input.type = "email"; input.id = id; input.autocomplete = "off";
    var help = document.createElement("p"); help.className = "sxf__help";
    help.textContent = "Mail from this address is filed on this contact's records, past mail included.";
    var msg = document.createElement("p"); msg.className = "sxf__fielderr"; msg.hidden = true;
    msg.setAttribute("role", "alert"); msg.setAttribute("data-cbm-inline", "");
    var btn = document.createElement("button"); btn.type = "button"; btn.className = "sxd__btn";
    btn.textContent = "Add email address";
    function say(text) { msg.textContent = text || ""; msg.hidden = !text; }
    var busy = false;
    async function addAddress() {
      if (busy) { say("Still saving…"); return; }
      var v = input.value.trim().toLowerCase();
      if (!v) { say("Type the email address to add first."); input.focus(); return; }
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v)) {
        say("That does not look like an email address. Check it and try again."); input.focus(); return;
      }
      if (v === String((sec.values || {}).emailAddress || "").trim().toLowerCase()) {
        say("That is already this contact's main email address."); input.focus(); return;
      }
      if ((sec.otherEmails || []).indexOf(v) >= 0) {
        say("This contact already has that address."); input.focus(); return;
      }
      busy = true; say("");
      try {
        await api("/contacts/" + encodeURIComponent(sec.id) + "/addresses",
          { method: "POST", body: JSON.stringify({ address: v }) });
        sec.otherEmails = (sec.otherEmails || []).concat([v]);
        input.value = ""; draw();
        if (window.CBMDialog) window.CBMDialog.done(btn, "Added");
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        say(e.status === 403
          ? "You don't have permission to change this contact. Ask {{abbr}} staff if you need it."
          : "The address was not added. " + e.message);
      } finally { busy = false; }
    }
    btn.addEventListener("click", addAddress);
    // Enter in this box adds the address; it never saves the whole form.
    input.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter" || ev.isComposing) return;
      ev.preventDefault(); ev.stopPropagation(); addAddress();
    });
    // The button keeps its own width: a field's direct children stretch.
    var btnRow = document.createElement("div"); btnRow.appendChild(btn);
    add.appendChild(addLabel); add.appendChild(input); add.appendChild(help); add.appendChild(msg);
    add.appendChild(btnRow);
    row.appendChild(have); row.appendChild(add);
    rowsEl.appendChild(row); group.appendChild(glabel); group.appendChild(rowsEl);
    block.appendChild(group);
    return block;
  }

  // A Details save can change what the read-only tabs show (Partner Notes on
  // the Overview, a renamed record in the header, contact lists) — re-fetch
  // the record payload and re-render them. Best-effort: the Details tab is
  // already refreshed, so a failed refresh here just leaves the old Overview
  // until the next full load (Doug's 2026-07-18 report: partner notes saved
  // in Details never appeared on the Overview without a page reload).
  async function refreshRecordViews() {
    if (!currentDetail) return;
    try {
      currentDetail = await api("/records/" + encodeURIComponent(currentDetail.id));
      $("detailName").textContent = currentDetail.name || "(unnamed)";
      renderOverview(currentDetail);
      renderSessions(currentDetail);
    } catch (_) { /* keep the stale Overview rather than fail the save UX */ }
  }

  // Save one section; on failure keep the edit view open and show the error inline.
  // ``saveBtn`` may be one button or the list of paired top/bottom buttons.
  async function savePanel(sec, key, body, saveBtn, errEl) {
    var btns = Array.isArray(saveBtn) ? saveBtn : [saveBtn];
    // A half-filled date and time is refused before the diff, which would
    // read it as empty (#133, UI-28); its words are under its field.
    var dtBad = dateTimeProblems(body);
    if (dtBad.length) {
      errEl.textContent = dtBad.length === 1 ? "1 field needs attention." : dtBad.length + " fields need attention.";
      errEl.hidden = false;
      if (uiEditDlgs[key] && uiEditDlgs[key].say) uiEditDlgs[key].say(errEl.textContent);
      return;
    }
    var snap = detailsSnapshot[key] || {}, changes = {};
    Array.prototype.forEach.call(body.querySelectorAll("[data-field]"), function (el) {
      var v = readField(el);
      if (JSON.stringify(v) !== snap[el.dataset.field]) changes[el.dataset.field] = v;
    });
    if (!Object.keys(changes).length) { delete detailsEditSet[key]; repaintDetails(key); return; }
    // A changed date that may not be after today is refused here, with the
    // reason under its box; the server refuses it too.
    var late = Array.prototype.filter.call(body.querySelectorAll("[data-not-after-today]"), function (el) {
      return (el.dataset.field in changes) && checkNotAfterToday(el);
    });
    if (late.length) {
      errEl.textContent = late.length === 1 ? "1 field needs attention." : late.length + " fields need attention.";
      errEl.hidden = false;
      // In its Edit pop-up the count shows in the foot, beside the buttons (UI-28).
      if (uiEditDlgs[key] && uiEditDlgs[key].say) uiEditDlgs[key].say(errEl.textContent);
      late[0].scrollIntoView({ behavior: "smooth", block: "center" }); late[0].focus();
      return;
    }
    // Inline-image references go back to the CRM-native stored form
    // (?entryPoint=attachment&amp;id=…) so EspoCRM binds + renders them.
    storedFormChanges(changes);
    btns.forEach(function (b) { b.disabled = true; }); errEl.hidden = true;
    try {
      var saved = await api("/details/" + encodeURIComponent(sec.entity) + "/" + encodeURIComponent(sec.id),
        { method: "PUT", body: JSON.stringify({ changes: changes }) });
      clearEditDraft(editDraftKey(sec.entity, sec.id));  // saved => the stashed draft is obsolete
      delete detailsEditSet[key];
      await loadDetails(currentDetail.id);  // refresh values, everything back to view
      refreshRecordViews();  // Overview (e.g. Partner Notes) reflects the save too
      // A field the CRM dropped (a role's field rule answers 200 and stores
      // nothing) is named, never passed over as saved.
      if (saved && saved.warning) notice("detailsNotice", saved.warning, "warn");
      else notice("detailsNotice", sec.title + " saved.", "success");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      btns.forEach(function (b) { b.disabled = false; });
      errEl.textContent = e.status === 403
        ? "You don't have permission to edit " + sec.title + "."
        : "Couldn't save: " + e.message;
      errEl.hidden = false;
      errEl.scrollIntoView({ behavior: "smooth", block: "nearest" });  // visible from the TOP bar too
    }
  }

  function detailsReadField(f) {
    var row = document.createElement("div"); row.className = "sx__fact";
    var l = document.createElement("span"); l.className = "sx__fact-l"; l.textContent = f.label;
    var v = document.createElement("span"); v.className = "sx__fact-v";
    var t = f.type, val = f.value;
    if (t === "linkselect") { t = "varchar"; val = f.valueName; }  // show the name, not the id
    if (t === "multiEnum" && Array.isArray(val)) val = val.filter(function (o) { return o != null && String(o).trim() !== ""; });  // #136: no blank chip
    if (val == null || val === "" || (Array.isArray(val) && !val.length)) { v.textContent = "—"; v.className += " sx__muted"; }
    else if (t === "multiEnum" && Array.isArray(val)) { val.forEach(function (o) { var c = document.createElement("span"); c.className = "sx__chip"; c.textContent = o; v.appendChild(c); }); }
    else if (t === "bool") { v.textContent = val ? "Yes" : "No"; }
    else if (t === "date") { v.textContent = fmtDate(val); }
    else if (t === "datetime") { v.textContent = fmtWhen(val); }
    else if (t === "wysiwyg") { v.innerHTML = notesHtml(val); }
    else if (t === "text") { v.className += " sx__pre"; v.textContent = String(val); }
    // A read-only mirror of an email address (EspoCRM "foreign" field, e.g. the
    // partnership's Primary contact email) still opens the compose dialog — no
    // bare address anywhere in the staff UIs.
    else if (f.display === "email") { v.appendChild(emailComposeLink(String(val))); }
    else { v.textContent = String(val); }
    row.appendChild(l); row.appendChild(v); return row;
  }

  function detailsEditField(f) {
    var wrap = document.createElement("div"); wrap.className = "cbm-field field-" + f.type;
    var input = makeInput(f, f.value); input.dataset.field = f.name; input.dataset.type = f.type;
    if (f.type === "bool") {
      wrap.className += " cbm-field--check";
      var lab = document.createElement("label"); lab.appendChild(input); lab.appendChild(document.createTextNode(" " + f.label));
      wrap.appendChild(lab); return wrap;
    }
    var label = document.createElement("label"); label.textContent = f.label;
    tieLabel(label, input, f.label);
    wrap.appendChild(label); wrap.appendChild(input);
    // One line of help under the field, sent with it by the server (UI-28).
    if (f.help) {
      var hp = document.createElement("p"); hp.className = "sxf__help"; hp.textContent = f.help;
      wrap.appendChild(hp);
    }
    // A date that records something that has happened: checked when the
    // member leaves the field, and again on Save (UI-28).
    if (f.notAfterToday) {
      input.dataset.notAfterToday = f.notAfterToday;
      input.addEventListener("change", function () { checkNotAfterToday(input); });
    }
    return wrap;
  }

  // True when the date box holds a date after today; the reason then shows
  // under the box, in the words the server sent with the field.
  function checkNotAfterToday(el) {
    var wrap = el.closest(".cbm-field") || el.parentNode;
    var old = wrap.querySelector(".sxf__fielderr"); if (old) old.remove();
    var now = new Date();
    var today = now.getFullYear() + "-" + pad2(now.getMonth() + 1) + "-" + pad2(now.getDate());
    if (!el.value || el.value <= today) { el.removeAttribute("aria-invalid"); return false; }
    var p = document.createElement("p"); p.className = "sxf__fielderr"; p.setAttribute("role", "alert");
    p.textContent = el.dataset.notAfterToday;
    wrap.appendChild(p); el.setAttribute("aria-invalid", "true");
    return true;
  }

  // A birthday in a list reads as its month and day ("Jun 14"); the year
  // stays in the edit form.
  function birthdayText(v) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v || ""));
    if (!m) return "";
    var mon = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][Number(m[2]) - 1];
    return mon ? mon + " " + Number(m[3]) : "";
  }

  // --- shared value helpers ---
  function dv(sec, name) { return (sec.values || {})[name]; }
  function dvs(sec, name) { var v = dv(sec, name); return v == null ? "" : String(v); }
  function dvArr(sec, name) { var v = dv(sec, name); return Array.isArray(v) ? v : []; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function cityLine(city, state, zip) {
    var region = [state, zip].filter(Boolean).join(" ");
    return [city, region].filter(Boolean).join(", ");
  }
  function fmtLongDate(v) { if (uiOn() && v) return uiDate(v); var d = parseNaive(v); return d ? d.toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" }) : String(v); }
  function fmtMonthYear(v) { var d = parseNaive(v); return d ? d.toLocaleDateString(undefined, { year: "numeric", month: "long" }) : String(v); }
  function txtLine(t) { var d = document.createElement("div"); d.textContent = t; return d; }
  function namesOf(v) { return v && typeof v === "object" ? Object.keys(v).map(function (k) { return v[k]; }).join(", ") : ""; }
  function noDetails() { var p = document.createElement("p"); p.className = "sx__muted sxd__none"; p.textContent = "No details on file."; return p; }
  function badgeEl(cls, text) { var s = document.createElement("span"); s.className = cls; s.textContent = text; return s; }
  function bold(s) { return "<b>" + esc(s) + "</b>"; }
  var SEP = '<span class="sxd__sep">|</span>';
  function chipsNode(vals) {
    var wrap = document.createElement("span"); wrap.className = "sxd__chips";
    vals.forEach(function (o) { var c = document.createElement("span"); c.className = "sx__chip"; c.textContent = o; wrap.appendChild(c); });
    return wrap;
  }
  // A labeled card row: fixed small uppercase label, composed value. `value` is
  // a Node or a PRE-ESCAPED html string (composers escape via esc()/bold()).
  function drow(label, value) {
    var row = document.createElement("div"); row.className = "sxd__row";
    var k = document.createElement("span"); k.className = "sxd__row-k"; k.textContent = label;
    var v = document.createElement("span"); v.className = "sxd__row-v";
    if (typeof value === "string") v.innerHTML = value; else v.appendChild(value);
    row.appendChild(k); row.appendChild(v); return row;
  }
  // Edit buttons are NEVER hidden for permission reasons (Doug's ruling
  // 2026-07-19): a missing button reads as a bug ("the button is missing"),
  // so it always renders, and clicking without the CRM edit grant explains
  // exactly that. `editable` = the per-record ACL verdict from the server;
  // `what` names the record in the message ("the Partnership", "this contact").
  function detailsEditBtn(key, editable, what) {
    var b = document.createElement("button"); b.type = "button"; b.className = "sxd__btn"; b.textContent = "Edit";
    b.addEventListener("click", function () {
      if (editable === false) {
        notice("detailsNotice", "You don't have permission to edit " + (what || "this record") +
          " — ask {{abbr}} staff if you need it.", "error");
        return;
      }
      detailsEditSet[key] = true; repaintDetails(key);
    });
    return b;
  }
  function cardHeadEl(title, countText) {
    var h = document.createElement("div"); h.className = "sxd__card-h";
    var t = document.createElement("span"); t.className = "sxd__card-t"; t.textContent = title;
    h.appendChild(t);
    if (countText) { var c = document.createElement("span"); c.className = "sxd__count"; c.textContent = countText; h.appendChild(c); }
    return h;
  }

  // === 1. Summary strip: the parent record as one slim labeled bar ===========
  // Short strip labels for the known parent fields (fallback: the spec label).
  var STRIP_LABELS = {
    engagementStatus: "Status", engagementStartDate: "Started", meetingCadence: "Cadence",
    totalSessions: "Sessions", totalSessionHours: "Hours", totalSessionsLast30Days: "Last 30 days",
    lastSessionDate: "Last session", nextSessionDateTime: "Next session",
    engagementAssignedDate: "Assigned", closeDate: "Closed", closeReason: "Close reason",
    holdEndDate: "Hold ends", mentoringFocusAreas: "Focus areas",
    referringPartnerId: "Referring partner",
    revenueIncreasePercentage: "Revenue growth %", employmentIncreasePercentage: "Employment growth %",
    significantRevenueIncrease: "Sig. revenue growth", significantEmploymentIncrease: "Sig. employment growth",
    newBusinessStarted: "New business", newLocationOpened: "New location",
    partnershipStatus: "Status", partnershipType: "Type", partnershipStartDate: "Started",
    partnershipAgreementDate: "Agreement", partnerContactCadence: "Cadence", funderContactCadence: "Cadence",
    lastContacted: "Last contacted", lastContribution: "Last contribution",
  };
  // Lead cells in mockup order; "@mentor" is the display-only mentor link.
  // The company leads the partner/funder strip for the same reason it leads
  // their edit form: it identifies the organisation the relationship is with.
  // Without it here the cell sorted to the end, behind the dates.
  var STRIP_ORDER = [
    "engagementStatus", "engagementStartDate", "@mentor", "meetingCadence", "totalSessions",
    "partnerCompanyId", "sponsorCompanyId",
    "partnershipStatus", "partnershipType", "partnershipStartDate",
  ];

  // A section the user's CRM role can't read renders as a titled card with a
  // plain explanation instead of failing the whole tab (server marks it
  // restricted — sessions/details.py).
  function restrictedCard(sec, key) {
    var card = document.createElement("div"); card.className = "sxd__card"; card.dataset.dkey = key;
    card.appendChild(cardHeadEl(sec.title, null));
    var p = document.createElement("p"); p.className = "sx__muted sxd__none";
    p.textContent = "You do not have access to this section. Ask a staff administrator if you need it.";
    card.appendChild(p);
    return card;
  }

  function parentStrip(sec, key) {
    if (sec.restricted) return restrictedCard(sec, key);
    if (detailsEditSet[key]) {  // editing: the strip becomes a full-form card
      var card = document.createElement("div"); card.className = "sxd__card"; card.dataset.dkey = key;
      card.appendChild(cardHeadEl(sec.title, null));
      card.appendChild(panelEditForm(sec, key));
      return card;
    }
    var strip = document.createElement("div"); strip.className = "sxd__strip"; strip.dataset.dkey = key;
    stripCells(sec).forEach(function (c) { strip.appendChild(c); });
    var b = detailsEditBtn(key, sec.editable, "the " + (sec.title || "record"));
    b.className += " sxd__strip-edit";
    strip.appendChild(b);
    return strip;
  }

  // Every parent field that carries information becomes a cell (long-form text/
  // wysiwyg stays on the Overview and in the edit form; empties and "No" omitted).
  function stripCells(sec) {
    var cells = [], done = {};
    function add(label, value) {
      var cell = document.createElement("span"); cell.className = "sxd__cell";
      var k = document.createElement("span"); k.className = "sxd__cell-k"; k.textContent = label;
      var v = document.createElement("span"); v.className = "sxd__cell-v";
      if (typeof value === "string") v.textContent = value; else v.appendChild(value);
      cell.appendChild(k); cell.appendChild(v); cells.push(cell);
    }
    function addField(f) {
      if (done[f.name] || f.name === "name") return; done[f.name] = 1;  // page header shows the name
      if (f.type === "text" || f.type === "wysiwyg") return;
      // Link picker: show the linked record's NAME — and show "—" when there
      // isn't one. Empty scalars are omitted here on purpose (density), but a
      // link picker is different: this cell is the ONLY signpost to the picker
      // behind Edit, so an unset one used to vanish completely — and the record
      // with no company is exactly the record the picker exists to repair
      // (Doug's report, 2026-08-16). Same rule the Overview rail already
      // follows: an empty slot that disappears reads as a missing feature.
      if (f.type === "linkselect") {
        add(STRIP_LABELS[f.name] || f.label, f.valueName ? String(f.valueName) : "—");
        return;
      }
      var v = f.value;
      if (v == null || v === "" || v === false || (Array.isArray(v) && !v.length)) return;
      var label = STRIP_LABELS[f.name] || f.label;
      if (f.type === "enum" && /status$/i.test(f.name)) {
        add(label, badgeEl("sxd__pill", String(v))); return;
      }
      // An email address is always click-to-compose, here too (the partnership's
      // read-only Primary contact email).
      if (f.display === "email") { add(label, emailComposeLink(String(v))); return; }
      add(label, f.type === "bool" ? "Yes"
        : f.type === "date" ? fmtLongDate(v)
        : f.type === "datetime" ? fmtSessionDate(v, "short")
        : Array.isArray(v) ? v.join(", ") : String(v));
    }
    var byName = {};
    (sec.fields || []).forEach(function (f) { byName[f.name] = f; });
    STRIP_ORDER.forEach(function (name) {
      if (name === "@mentor") {
        var m = dvs(sec, "mentorProfileName") || namesOf(dv(sec, "assignedUsersNames"));
        if (m) add("Mentor", m);
        return;
      }
      if (byName[name]) addField(byName[name]);
    });
    (sec.fields || []).forEach(addField);
    return cells;
  }

  // === 2/3. Org cards (Company / profile): two-column labeled row grid =======
  function orgCard(sec, key) {
    if (sec.restricted) return restrictedCard(sec, key);
    var card = document.createElement("div"); card.className = "sxd__card"; card.dataset.dkey = key;
    var editing = !!detailsEditSet[key];
    var head = cardHeadEl(sec.title, null);
    if (!editing) head.appendChild(detailsEditBtn(key, sec.editable, "the " + (sec.title || "record")));
    card.appendChild(head);
    card.appendChild(editing ? panelEditForm(sec, key) : orgCardBody(sec));
    return card;
  }

  function orgCardBody(sec) {
    var used = {};  // field names the composed rows consumed
    var cols = sec.entity === "Account" ? companyRows(sec, used)
      : sec.entity === "CClientProfile" ? clientProfileRows(sec, used)
      : { left: [], right: [] };
    appendLeftoverRows(sec, used, cols);
    if (!cols.left.length && !cols.right.length) return noDetails();
    var body = document.createElement("div"); body.className = "sxd__card-b";
    var grid = document.createElement("div"); grid.className = "sxd__rows2";
    [cols.left, cols.right].forEach(function (rows) {
      var col = document.createElement("div");
      rows.forEach(function (r, i) { if (i === 0) r.className += " nb"; col.appendChild(r); });
      grid.appendChild(col);
    });
    body.appendChild(grid);
    return body;
  }

  function companyRows(sec, used) {
    ["billingAddressStreet", "billingAddressCity", "billingAddressState", "billingAddressPostalCode",
     "billingAddressCountry", "phoneNumber", "website", "emailAddress",
     "cOrganizationType", "cBusinessStage", "industry", "cIndustrySector", "cIndustrySubsector",
     "shippingAddressStreet", "shippingAddressCity", "shippingAddressState",
     "shippingAddressPostalCode", "shippingAddressCountry",
     "cPublicAnnouncementAllowed",
    ].forEach(function (n) { used[n] = 1; });
    // The view must not display fields the edit form doesn't manage — the
    // domain's excluded Account fields (partnership/account group on the mentor
    // domain, the other domains' relationship fields elsewhere) never render.
    Object.keys(detailsExcludes(sec.entity)).forEach(function (n) { used[n] = 1; });
    var left = [], right = [];
    // Directory block: name, billing address, phone · website, email.
    var dir = document.createElement("div"); dir.className = "sxd__dir";
    var nm = document.createElement("div"); nm.className = "sxd__dir-name"; nm.textContent = sec.name || "Company"; dir.appendChild(nm);
    if (dvs(sec, "billingAddressStreet")) dir.appendChild(txtLine(dvs(sec, "billingAddressStreet")));
    var bcl = cityLine(dvs(sec, "billingAddressCity"), dvs(sec, "billingAddressState"), dvs(sec, "billingAddressPostalCode"));
    if (bcl) dir.appendChild(txtLine(bcl));
    var line3 = document.createElement("div");
    if (dvs(sec, "phoneNumber")) line3.appendChild(document.createTextNode(fmtPhone(dvs(sec, "phoneNumber"))));
    var web = dvs(sec, "website");
    if (web) {
      if (line3.childNodes.length) line3.appendChild(document.createTextNode(" · "));
      var a = document.createElement("a"); a.href = externalHref(web);
      a.target = "_blank"; a.rel = "noopener"; a.textContent = web.replace(/^https?:\/\//i, "");
      line3.appendChild(a);
    }
    if (line3.childNodes.length) dir.appendChild(line3);
    var email = dvs(sec, "emailAddress");
    if (email) { var ed = document.createElement("div"); ed.appendChild(emailComposeLink(email)); dir.appendChild(ed); }
    var dirRow = document.createElement("div"); dirRow.className = "sxd__row sxd__row--dir"; dirRow.appendChild(dir);
    left.push(dirRow);
    // Business: org type | stage | industry (general + sector / subsector).
    var biz = [];
    if (dvs(sec, "cOrganizationType")) biz.push(bold(dvs(sec, "cOrganizationType")));
    if (dvs(sec, "cBusinessStage")) biz.push(bold(dvs(sec, "cBusinessStage")));
    var ind = [dvs(sec, "industry"), dvs(sec, "cIndustrySector"), dvs(sec, "cIndustrySubsector")]
      .filter(Boolean).join(" / ");
    if (ind) biz.push(esc(ind));
    var bizRow = biz.length ? drow("Business", biz.join(SEP)) : null;
    // Shipping — only when it differs from billing.
    var bill = [dvs(sec, "billingAddressStreet"), bcl].filter(Boolean).join(", ");
    var ship = [dvs(sec, "shippingAddressStreet"),
                cityLine(dvs(sec, "shippingAddressCity"), dvs(sec, "shippingAddressState"), dvs(sec, "shippingAddressPostalCode"))].filter(Boolean).join(", ");
    var shipRow = (ship && ship !== bill) ? drow("Shipping", esc(ship)) : null;
    if (SLUG === "mentorsessions") {
      // Mentor domain (edit mockup v2): no Account / Cadence / Announcements
      // rows — the right column carries the Business and Shipping rows.
      if (bizRow) right.push(bizRow);
      if (shipRow) right.push(shipRow);
      return { left: left, right: right };
    }
    if (bizRow) left.push(bizRow);
    if (shipRow) left.push(shipRow);
    // Right (partner/funder domains): announcements (a meaningful negative).
    // The old "Cadence … partner contact" row read the Account's own cadence
    // twin, which contradicted the partnership record's Contact cadence shown
    // on the Overview — that field is gone from the CRM (2026-07-24).
    if (dv(sec, "cPublicAnnouncementAllowed") === false) right.push(drow("Announcements", badgeEl("sxd__badge-warn", "Not allowed")));
    return { left: left, right: right };
  }

  function clientProfileRows(sec, used) {
    ["legalEntityType", "formationDate", "isHomeBased", "annualRevenueRange", "revenueTrend",
     "profitabilityStatus", "primaryCustomerType", "salesChannels", "geographicMarketReach",
     "federalEinOnFile", "hasGoogleBusinessProfile", "ohioVendorsLicenseOnFile", "registeredOnSamGov",
     "certificationsHeld", "fundingSourcesUsedToDate", "description",
    ].forEach(function (n) { used[n] = 1; });
    // The view must not display fields the edit form doesn't manage.
    Object.keys(detailsExcludes(sec.entity)).forEach(function (n) { used[n] = 1; });
    var left = [], right = [];
    var ent = [];
    if (dvs(sec, "legalEntityType")) ent.push(bold(dvs(sec, "legalEntityType")));
    if (dv(sec, "formationDate")) ent.push("formed " + esc(fmtMonthYear(dv(sec, "formationDate"))));
    if (dv(sec, "isHomeBased") === true) ent.push("home-based");
    if (ent.length) left.push(drow("Entity", ent.join(", ")));
    var rev = [];
    if (dvs(sec, "annualRevenueRange")) rev.push(bold(dvs(sec, "annualRevenueRange")));
    if (dvs(sec, "revenueTrend")) rev.push(esc(dvs(sec, "revenueTrend").toLowerCase()));
    if (dvs(sec, "profitabilityStatus")) rev.push(bold(dvs(sec, "profitabilityStatus").toLowerCase()));
    if (rev.length) left.push(drow("Revenue", rev.join(SEP)));
    var sells = [];
    var ct = dvArr(sec, "primaryCustomerType"); if (ct.length) sells.push(bold(ct.join(", ")));
    var sc = dvArr(sec, "salesChannels"); if (sc.length) sells.push(esc(sc.join(", ")));
    if (dvs(sec, "geographicMarketReach")) sells.push(esc(dvs(sec, "geographicMarketReach")) + " reach");
    if (sells.length) left.push(drow("Sells", sells.join(SEP)));
    var onfile = [];
    if (dv(sec, "federalEinOnFile") === true) onfile.push("Federal EIN");
    if (dv(sec, "hasGoogleBusinessProfile") === true) onfile.push("Google Business Profile");
    if (dv(sec, "ohioVendorsLicenseOnFile") === true) onfile.push("Ohio vendor's license");
    if (dv(sec, "registeredOnSamGov") === true) onfile.push("SAM.gov registration");
    if (onfile.length) left.push(drow("On file", esc(onfile.join(" · "))));
    var certs = dvArr(sec, "certificationsHeld"); if (certs.length) right.push(drow("Certifications", chipsNode(certs)));
    var funds = dvArr(sec, "fundingSourcesUsedToDate"); if (funds.length) right.push(drow("Funding to date", chipsNode(funds)));
    var goal = dvs(sec, "description");
    if (goal) { var q = document.createElement("i"); q.textContent = "“" + goal + "”"; right.push(drow("Client goal", q)); }
    return { left: left, right: right };
  }

  // Any informative field the curated rows didn't consume still shows as a
  // labeled row (balanced across the two columns) — nothing with a value hides.
  function appendLeftoverRows(sec, used, cols) {
    (sec.fields || []).forEach(function (f) {
      if (used[f.name] || f.name === "name") return;  // the card title already shows the name
      if (f.type === "text" || f.type === "wysiwyg") return;  // long-form: edit/Overview only
      var v = f.value;
      if (v == null || v === "" || v === false || (Array.isArray(v) && !v.length)) return;
      var node = (f.type === "multiEnum" && Array.isArray(v)) ? chipsNode(v)
        : bold(f.type === "bool" ? "Yes"
          : f.type === "date" ? fmtLongDate(v)
          : f.type === "datetime" ? fmtSessionDate(v, "short") : String(v));
      (cols.left.length <= cols.right.length ? cols.left : cols.right).push(drow(f.label, node));
    });
  }

  // === 4/5. Contact tables (Client Contacts / CBM Contacts) ==================
  var CONTACT_AGREEMENTS = ["cPrivacyPolicyAccepted", "cTermsOfUseAccepted", "cCodeOfConductAccepted"];

  // Which columns/actions this domain's contacts card uses (server config —
  // partner/funder drop Role + Agreements and gain "Make primary").
  function contactsCfg() { return (config && config.contacts) || {}; }

  function clientContactsCard() {
    var contacts = (currentDetails.contacts || []).slice();
    // The primary contact leads the table (it's the one staff look for).
    var primaryId = currentDetails.primaryContactId;
    if (primaryId) {
      contacts.sort(function (a, b) {
        return (b.id === primaryId ? 1 : 0) - (a.id === primaryId ? 1 : 0);
      });
    }
    var card = document.createElement("div"); card.className = "sxd__card"; card.dataset.dkey = "clientContacts";
    var head = cardHeadEl(contactsCfg().label || "Client Contacts");
    if (currentDetails.contactsRestricted) {
      card.appendChild(head);
      var p = document.createElement("p"); p.className = "sx__muted sxd__none";
      p.textContent = "Your CRM role can't view this record's contacts " +
        "(no read access to Contact records) — ask {{abbr}} staff if you need it.";
      card.appendChild(p);
      return card;
    }
    head.appendChild(addMenuEl("client"));
    card.appendChild(head);
    // With the UI standards these panels open in a pop-up (uiAddSync).
    if (!uiOn() && detailsAdd === "client-existing") card.appendChild(addExistingPanel());
    if (!uiOn() && detailsAdd === "client-new") card.appendChild(addNewPanel());
    card.appendChild(contactsTable(contacts, true));
    return card;
  }

  function cbmContactsCard() {
    var rows = currentDetails.cbmContacts || [];
    var card = document.createElement("div"); card.className = "sxd__card"; card.dataset.dkey = "cbmContacts";
    var head = cardHeadEl("{{abbr}} Contacts");
    head.appendChild(addMenuEl("cbm"));
    card.appendChild(head);
    if (!uiOn() && detailsAdd === "cbm-pick") card.appendChild(cbmPickPanel());
    card.appendChild(contactsTable(rows, false));
    return card;
  }

  // One table for all of a card's contacts. Client rows are contact sections;
  // CBM rows wrap {role, name, contact: section|null}. A row's Edit expands a
  // full-width row holding that contact's field form. Empty cells stay empty.
  function contactsTable(items, isClient) {
    var wrap = document.createElement("div"); wrap.className = "sxd__scroll";
    var table = document.createElement("table"); table.className = "sxd__contacts";
    var thead = document.createElement("thead"); var htr = document.createElement("tr");
    // Role and Agreements are per-domain: a partner's/funder's contacts all have
    // the same relationship to CBM, and the consent bools behind "Agreements"
    // are a client-intake concept (Doug's ruling 2026-07-24).
    var showRole = contactsCfg().showRole !== false;
    var showAgreements = contactsCfg().showAgreements !== false;
    var showBirthday = isClient && (currentDetails.contactSpec || []).some(function (f) { return f.name === "cBirthday"; });
    var cols = isClient
      ? ["Name"].concat(showRole ? ["Role"] : [], ["Phone", "Email", "City"],
                        showBirthday ? ["Birthday"] : [], ["Contact via"],
                        showAgreements ? ["Agreements"] : [], [""])
      : ["Name", "Role", "Phone", "Email", "Contact via", ""];
    // No sorting here: a contact's Edit opens its form as the next row, and a
    // sort would separate the two (prds/shared-grid-plan.md § 10).
    cols.forEach(function (c) { var th = document.createElement("th"); th.textContent = c; th.setAttribute("data-sortable", "false"); htr.appendChild(th); });
    thead.appendChild(htr); table.appendChild(thead);
    var tb = document.createElement("tbody");
    items.forEach(function (item, i) {
      var sec = isClient ? item : item.contact;
      var vals = (sec && sec.values) || {};
      var editKey = (isClient ? "c" : "b") + i;
      // With the UI standards the row's form opens in a pop-up, so the table
      // never holds it and the row keeps its buttons.
      var editing = !!detailsEditSet[editKey] && !uiOn();
      if (sec) uiRowSecs[editKey] = { sec: sec, name: (isClient
        ? ([vals.firstName, vals.lastName].filter(Boolean).join(" ") || sec.name)
        : (item.name || sec.name)) || "this contact" };
      var tr = document.createElement("tr");
      var nameTd = nameCell(item, sec, isClient);
      // A planned end (#136, CD13): still an active contact, until this day.
      if (isClient && sec && sec.recordPlannedEnd) {
        var ends = document.createElement("span"); ends.className = "sxd__ends";
        ends.textContent = "Ends " + recordDate(sec.recordPlannedEnd);
        nameTd.appendChild(ends);
      }
      tr.appendChild(nameTd);
      if (!isClient || showRole) tr.appendChild(roleCell(item, vals, isClient));
      tr.appendChild(tdText(fmtPhone(vals.phoneNumber)));
      tr.appendChild(emailCell(vals.emailAddress));
      if (isClient) tr.appendChild(tdText(vals.addressCity || ""));
      if (showBirthday) tr.appendChild(tdText(birthdayText(vals.cBirthday)));
      tr.appendChild(tdText(vals.cPreferredContactMethod || ""));
      if (isClient && showAgreements) tr.appendChild(agreementsCell(vals));
      var act = document.createElement("td"); act.className = "sxd__actions";
      var others = [];
      if (sec && !editing) {
        var e = document.createElement("button"); e.type = "button"; e.className = "sxd__rowedit"; e.textContent = "Edit";
        var rowEditable = sec.editable, rowName = (sec.name || "this contact");
        e.addEventListener("click", function () {
          if (rowEditable === false) {  // never hidden — explain on click
            notice("detailsNotice", "You don't have permission to edit " + rowName +
              " — ask {{abbr}} staff if you need it.", "error");
            return;
          }
          detailsEditSet[editKey] = true; repaintDetails(editKey);
        });
        act.appendChild(e);
      }
      // "Make primary" — the easy way to designate/change the record's primary
      // contact (Doug's 2026-07-24 ask). Only where the domain owns that link
      // (partner/funder), and never on the row that already IS primary — that
      // row carries the chip instead.
      if (isClient && contactsCfg().primarySettable && sec && sec.id &&
          !editing && sec.id !== currentDetails.primaryContactId) {
        if (uiOn()) others.push({ label: "Make primary", run: function (b) { uiMakePrimary(sec, b); } });
        else act.appendChild(makePrimaryBtn(sec));
      }
      // The same one click on a CBM row (v0.253.0, Doug's request 2026-10-12):
      // an additional manager becomes the record's manager and the former
      // manager stays on as an additional one. Never on the manager's own row
      // (it carries the role badge), and only where the domain owns the link
      // (partner / funder — the engagement's mentor is Client Administration's).
      if (!isClient && currentDetails.managerSettable && item.profileId && !item.primary && !editing) {
        if (uiOn()) others.push({ label: "Make primary", run: function (b) { uiMakePrimaryManager(item, b); } });
        else act.appendChild(makePrimaryManagerBtn(item));
      }
      // Remove = an unrelate on the PARENT record. The assigned Mentor row is
      // never removable here (that link is managed in Client Administration —
      // a design exclusion, not a permission hide); a user without edit on the
      // parent still SEES Remove and gets the permission message on click.
      var removable = !editing &&
        (isClient ? !!(sec && sec.id) : item.role !== "Mentor" && !!item.profileId);
      if (removable && isClient && currentDetails.recordContacts) {
        // A record's contacts have a history (#136, CD10): Remove is End on
        // this record. Nobody is unlinked; the person moves to the former
        // contacts, with the date.
        if (uiOn()) others.push({ label: "End on this record", run: function () { endOnRecord(sec); } });
        else act.appendChild(recordContactBtn("End on this record", function () { endOnRecord(sec); }));
      } else if (removable) {
        if (uiOn()) others.push({ label: "Remove", run: function () { uiRemoveContact(item, sec, isClient); } });
        else act.appendChild(removeContactBtn(item, sec, isClient));
      }
      if (others.length) act.appendChild(uiOtherActions(others));
      tr.appendChild(act);
      tb.appendChild(tr);
      if (editing && sec) {
        var er = document.createElement("tr"); er.className = "sxd__editrow";
        var td = document.createElement("td"); td.colSpan = cols.length;
        td.appendChild(panelEditForm(sec, editKey));
        er.appendChild(td); tb.appendChild(er);
      }
    });
    table.appendChild(tb); wrap.appendChild(table);
    gridFresh(table, "contacts." + (isClient ? "client" : "cbm"), "contact|contacts", "No contacts on file.");
    return wrap;
  }

  // === Former contacts (#136, task 5; rulings CD10, CD11, CD12) ================
  // A contact ended on this record is listed apart from the active ones, in
  // a card of its own, with the dates they started and ended, and can be
  // made active again. One code for Client, Partner and Funder Management:
  // nothing here asks which application it is in. The card is there only
  // where the server sends former contacts (CONTACT_DETAILS on, and a CRM
  // with the Contact Detail record type).
  function formerContactsCard() {
    var former = (currentDetails && currentDetails.formerContacts) || [];
    if (!currentDetails || !currentDetails.recordContacts || !former.length) return null;
    var card = document.createElement("div"); card.className = "sxd__card"; card.dataset.dkey = "formerContacts";
    card.appendChild(cardHeadEl("Former " + (contactsCfg().label || "Client Contacts")));
    var wrap = document.createElement("div"); wrap.className = "sxd__scroll";
    var table = document.createElement("table"); table.className = "sxd__contacts";
    var thead = document.createElement("thead"); var htr = document.createElement("tr");
    ["Name", "Phone", "Email", "Started", "Ended", ""].forEach(function (c) {
      var th = document.createElement("th"); th.textContent = c; th.setAttribute("data-sortable", "false"); htr.appendChild(th);
    });
    thead.appendChild(htr); table.appendChild(thead);
    var tb = document.createElement("tbody");
    former.forEach(function (sec) {
      var vals = sec.values || {};
      var tr = document.createElement("tr");
      tr.appendChild(nameCell(sec, sec, true));
      tr.appendChild(tdText(fmtPhone(vals.phoneNumber)));
      // Plain text, never a compose link: nothing is sent to a former contact.
      tr.appendChild(tdText(vals.emailAddress || ""));
      tr.appendChild(tdText(sec.recordStartDate ? recordDate(sec.recordStartDate) : "Not known"));
      tr.appendChild(tdText(sec.recordEndDate ? recordDate(sec.recordEndDate) : ""));
      var act = document.createElement("td"); act.className = "sxd__actions";
      act.appendChild(recordContactBtn("Make active again", function () { makeActiveAgain(sec); }));
      tr.appendChild(act);
      tb.appendChild(tr);
    });
    table.appendChild(tb); wrap.appendChild(table);
    gridFresh(table, "contacts.former", "former contact|former contacts", "No former contacts.");
    card.appendChild(wrap);
    return card;
  }
  function recordDate(v) {
    return window.CBMFormat && CBMFormat.date ? CBMFormat.date(String(v).slice(0, 10)) : String(v).slice(0, 10);
  }
  // A row's own button. Never greyed out: a press that cannot act says why.
  function recordContactBtn(label, run) {
    var b = document.createElement("button"); b.type = "button"; b.className = "sxd__rowedit";
    b.textContent = label;
    b.addEventListener("click", run);
    return b;
  }
  var recordContactBusy = false;
  // One pop-up, the shared piece's own, for End on this record and for Make
  // active again: it says what will happen and shows the date, set to today,
  // which the member may change (CD12).
  async function recordContactAction(action, sec) {
    var failed = function (text) { notice("detailsNotice", text, "error"); };
    if (recordContactBusy || uiRowBusy) { failed("Still saving. Wait a moment; the table updates when it is done."); return; }
    if (!parentEditable()) {
      failed("You don't have permission to change this record's contacts. Ask {{abbr}} staff if you need it.");
      return;
    }
    recordContactBusy = true;
    try {
      try { await loadContactDetailsPiece(); }
      catch (e) { failed("This could not open. Reload the page and try again."); return; }
      var ending = action === "end";
      var primaryId = currentDetails.primaryContactId;
      var takeOver = ending && contactsCfg().primarySettable
        ? (currentDetails.contacts || []).filter(function (c) { return c.id !== sec.id; })
            .map(function (c) { return { id: c.id, name: uiContactName(c) }; })
        : [];
      var done = await window.CBMContactDetails.recordContact({
        action: action, who: uiContactName(sec), record: (currentDetail && currentDetail.name) || "this record",
        today: currentDetails.today || "", startDate: ending ? (sec.recordStartDate || "") : "",
        lastEnded: ending ? "" : (sec.recordEndDate || ""),
        plannedEnd: ending ? (sec.recordPlannedEnd || "") : "",
        primary: { is: ending && !!primaryId && sec.id === primaryId, others: takeOver },
        signIn: showLogin,
        run: function (body) {
          return api("/records/" + encodeURIComponent(currentDetail.id) + "/contacts/" +
            encodeURIComponent(sec.id) + "/" + action, { method: "POST", body: JSON.stringify(body) });
        },
      });
      if (done && done.changed) {
        await loadDetails(currentDetail.id);
        refreshRecordViews();   // the Overview, the composer's list and the attendee choices follow
      }
    } catch (e) {
      if (e && e.status === 401) { showLogin(); return; }
      failed((e && e.message) || "That did not work. Please try again.");
    } finally { recordContactBusy = false; }
  }
  function endOnRecord(sec) { return recordContactAction("end", sec); }
  function makeActiveAgain(sec) { return recordContactAction("start", sec); }

  function nameCell(item, sec, isClient) {
    var td = document.createElement("td"); td.className = "sxd__cname";
    var vals = (sec && sec.values) || {};
    if (isClient && vals.salutationName) {
      var s = document.createElement("span"); s.className = "sxd__sal"; s.textContent = vals.salutationName + " ";
      td.appendChild(s);
    }
    var name = isClient
      ? ([vals.firstName, vals.lastName].filter(Boolean).join(" ") || sec.name || "(unnamed)")
      : (item.name || (sec && sec.name) || "(unnamed)");
    // The name opens the read-only contact pop-up (Doug's request 2026-07-25) —
    // a peek link whenever we have a resolvable Contact id (client rows carry
    // it on the section; CBM rows only when the profile's contact resolved).
    var contactId = sec && sec.id;
    if (contactId) {
      var link = document.createElement("button");
      link.type = "button"; link.className = "sxd__cnamelink";
      link.textContent = name;
      link.title = "View contact";
      link.addEventListener("click", function () { openPeek("Contact", contactId, name); });
      td.appendChild(link);
    } else {
      td.appendChild(document.createTextNode(name));
    }
    // The record's primary contact is marked in the table (it was previously
    // only visible on the Overview rail).
    if (isClient && sec && sec.id && sec.id === currentDetails.primaryContactId) {
      td.appendChild(badgeEl("sxd__badge-primary", "Primary"));
    }
    return td;
  }

  // One-click primary designation. Non-destructive and instantly reversible by
  // clicking another row, so it needs no two-step arming; the button is never
  // hidden for permissions — a user without edit on the parent gets the reason
  // on click ([[buttons-never-disabled-validate-on-click]]).
  function makePrimaryBtn(sec) {
    var btn = document.createElement("button"); btn.type = "button";
    btn.className = "sxd__rowedit sxd__rowprimary"; btn.textContent = "Make primary";
    btn.addEventListener("click", async function () {
      if (!parentEditable()) {
        notice("detailsNotice", "You don't have permission to change this record's primary contact — " +
          "ask {{abbr}} staff if you need it.", "error");
        return;
      }
      btn.disabled = true;
      try {
        var res = await api("/records/" + encodeURIComponent(currentDetail.id) + "/primarycontact",
          { method: "POST", body: JSON.stringify({ contactId: sec.id }) });
        await loadDetails(currentDetail.id);
        refreshRecordViews();  // the Overview's Primary contact fact follows
        notice("detailsNotice",
          (res.contactName || "That contact") + " is now the primary contact.", "success");
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        btn.disabled = false;
        notice("detailsNotice", e.message, "error");
      }
    });
    return btn;
  }
  // The CBM-contacts twin of makePrimaryBtn: POST …/comentors/{profile}/primary.
  // Non-destructive (the former manager becomes an additional manager) and
  // undone by clicking their row, so no two-step arming; a user without edit
  // on the parent gets the reason on click, never a hidden button.
  function makePrimaryManagerBtn(item) {
    var btn = document.createElement("button"); btn.type = "button";
    btn.className = "sxd__rowedit sxd__rowprimary"; btn.textContent = "Make primary";
    btn.addEventListener("click", async function () {
      if (!parentEditable()) {
        notice("detailsNotice", "You don't have permission to change who manages this record — " +
          "ask {{abbr}} staff if you need it.", "error");
        return;
      }
      btn.disabled = true;
      try {
        var res = await api("/records/" + encodeURIComponent(currentDetail.id) +
          "/comentors/" + encodeURIComponent(item.profileId) + "/primary", { method: "POST" });
        await loadDetails(currentDetail.id);
        refreshRecordViews();  // the Overview's manager fact and CBM list follow
        notice("detailsNotice",
          (res && res.warning) || ((res.name || item.name || "That contact") + " is now the primary {{abbr}} contact." +
            (res.formerName ? " " + res.formerName + " stays on as an additional manager." : "")),
          res && res.warning ? "error" : "success");
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        btn.disabled = false;
        notice("detailsNotice", e.message, "error");
      }
    });
    return btn;
  }
  function roleCell(item, vals, isClient) {
    var td = document.createElement("td"); td.className = "sxd__roles";
    if (isClient) {
      (Array.isArray(vals.cContactType) ? vals.cContactType : []).forEach(function (r) {
        td.appendChild(badgeEl("sxd__badge-role", r));
      });
      if (vals.title) { var t = document.createElement("span"); t.className = "sx__muted"; t.textContent = vals.title; td.appendChild(t); }
    } else if (item.role) {
      td.appendChild(badgeEl("sxd__badge-role", item.role));
    }
    return td;
  }
  function tdText(t) { var td = document.createElement("td"); td.textContent = t; return td; }
  function emailCell(email) {
    var td = document.createElement("td"); td.className = "sxd__cemail";
    if (email) td.appendChild(emailComposeLink(email));
    return td;
  }
  // One status badge for privacy policy + terms + code of conduct — never three
  // separate lines. Unset counts as pending.
  function agreementsCell(vals) {
    var td = document.createElement("td");
    var pending = CONTACT_AGREEMENTS.filter(function (n) { return vals[n] !== true; }).length;
    td.appendChild(pending === 0 ? badgeEl("sxd__badge-ok", "Complete") : badgeEl("sxd__badge-warn", pending + " pending"));
    return td;
  }

  // Whether the signed-in user can edit the parent record itself (its details
  // section carries the per-record ACL verdict) — gates row removal, which is a
  // relation write on the parent.
  function parentEditable() {
    var secs = (currentDetails && currentDetails.sections) || [];
    for (var i = 0; i < secs.length; i++) {
      if (secs[i].kind === "parent") return !!secs[i].editable;
    }
    return false;
  }

  // UI_SESSIONS: the row's Other Actions, each asking first in a pop-up and
  // never greyed out while it runs (a second press says "Still saving…").
  function uiContactName(c) {
    var v = (c && c.values) || {};
    return [v.firstName, v.lastName].filter(Boolean).join(" ") || (c && c.name) || "this contact";
  }
  async function uiRowRun(work, okText) {
    if (uiRowBusy) { uiStillSaving(); return; }
    uiRowBusy = true;
    try {
      var res = await work();
      await loadDetails(currentDetail.id);
      refreshRecordViews();
      // The table itself shows the change (the chip moves, the row goes);
      // only a warning from the server opens a pop-up.
      if (typeof okText === "function") okText(res);
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("detailsNotice", e.message, "error");
    } finally { uiRowBusy = false; }
  }
  async function uiMakePrimary(sec) {
    if (uiRowBusy) { uiStillSaving(); return; }
    if (!parentEditable()) {
      notice("detailsNotice", "You don't have permission to change this record's primary contact. Ask {{abbr}} staff if you need it.", "error");
      return;
    }
    var name = uiContactName(sec);
    var former = (currentDetails.contacts || []).find(function (c) { return c.id === currentDetails.primaryContactId; });
    var text = "Make " + name + " the primary contact?" + (former ? " " + uiContactName(former) + " stops being the primary contact." : "");
    if (!(await uiConfirm(text, "Make primary", false))) return;
    uiRowRun(function () {
      return api("/records/" + encodeURIComponent(currentDetail.id) + "/primarycontact",
        { method: "POST", body: JSON.stringify({ contactId: sec.id }) });
    }, function (res) { return ((res && res.contactName) || name) + " is now the primary contact."; });
  }
  async function uiMakePrimaryManager(item) {
    if (uiRowBusy) { uiStillSaving(); return; }
    if (!parentEditable()) {
      notice("detailsNotice", "You don't have permission to change who manages this record. Ask {{abbr}} staff if you need it.", "error");
      return;
    }
    var name = item.name || "this member";
    var former = (currentDetails.cbmContacts || []).find(function (c) { return c.primary; });
    var text = "Make " + name + " this record's manager?" +
      (former && former.name ? " " + former.name + " stays on as an additional manager." : "");
    if (!(await uiConfirm(text, "Make primary", false))) return;
    uiRowRun(function () {
      return api("/records/" + encodeURIComponent(currentDetail.id) +
        "/comentors/" + encodeURIComponent(item.profileId) + "/primary", { method: "POST" });
    }, function (res) {
      if (res && res.warning) { notice("detailsNotice", res.warning, "error"); return ""; }
      return ((res && res.name) || name) + " is now the primary {{abbr}} contact." +
        (res && res.formerName ? " " + res.formerName + " stays on as an additional manager." : "");
    });
  }
  async function uiRemoveContact(item, sec, isClient) {
    if (uiRowBusy) { uiStillSaving(); return; }
    if (!parentEditable()) {
      notice("detailsNotice", "You don't have permission to change this record's contacts. Ask {{abbr}} staff if you need it.", "error");
      return;
    }
    var name = isClient ? uiContactName(sec) : (item.name || "this member");
    if (!(await uiConfirm("Remove " + name + " from this record? The contact stays in the CRM.", "Remove contact", true))) return;
    uiRowRun(function () {
      var path = isClient
        ? "/records/" + encodeURIComponent(currentDetail.id) + "/contacts/" + encodeURIComponent(sec.id)
        : "/records/" + encodeURIComponent(currentDetail.id) + "/comentors/" + encodeURIComponent(item.profileId);
      return api(path, { method: "DELETE" });
    }, name + " was removed from this record.");
  }

  // Two-step "Remove" (no browser confirm dialogs — same pattern as the
  // Communications "Not related" button). Unlinks the relation only: the
  // contact / mentor profile record itself stays in the CRM.
  function removeContactBtn(item, sec, isClient) {
    var btn = document.createElement("button"); btn.type = "button";
    btn.className = "sxd__rowedit sxd__rowremove"; btn.textContent = "Remove";
    var armed = false;
    btn.addEventListener("click", async function () {
      // The unrelate is a write on the PARENT record — without edit on it,
      // explain on click rather than hiding the button (Doug's ruling).
      if (!parentEditable()) {
        notice("detailsNotice", "You don't have permission to change this record's contacts — " +
          "ask {{abbr}} staff if you need it.", "error");
        return;
      }
      if (uiOn()) {
        if (!(await uiConfirm(isClient ? "Remove this contact from the record?" : "Remove this contact from the record?",
                              "Remove contact", true))) return;
      } else if (!armed) { armed = true; btn.textContent = "Really remove?"; return; }
      btn.disabled = true;
      var path = isClient
        ? "/records/" + encodeURIComponent(currentDetail.id) + "/contacts/" + encodeURIComponent(sec.id)
        : "/records/" + encodeURIComponent(currentDetail.id) + "/comentors/" + encodeURIComponent(item.profileId);
      try {
        await api(path, { method: "DELETE" });
        await loadDetails(currentDetail.id);
        refreshRecordViews();
        notice("detailsNotice", isClient ? "Contact removed from this record." : "{{abbr}} contact removed.", "success");
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        btn.disabled = false; armed = false; btn.textContent = "Remove";
        notice("detailsNotice", e.message, "error");
      }
    });
    return btn;
  }

  // === + Add flows ============================================================
  function addMenuEl(side) {  // side: "client" | "cbm"
    var wrap = document.createElement("span"); wrap.className = "sxd__addwrap";
    var btn = document.createElement("button"); btn.type = "button"; btn.className = "sxd__btn"; btn.textContent = "+ Add";
    var menuKey = side + "-menu", cardKey = side === "client" ? "clientContacts" : "cbmContacts";
    // Client Management names what each button adds, and its CBM card has
    // one choice only, so that button opens the co-mentor picker directly
    // (Doug's request 11-11-26). Partner and Funder Management keep "+ Add".
    var engagement = SLUG === "mentorsessions";
    if (engagement) btn.textContent = side === "client" ? "Add Client Contacts" : "Add Co-Mentors";
    if (engagement && side === "cbm") menuKey = "cbm-pick";
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      detailsAdd = detailsAdd === menuKey ? null : menuKey;
      repaintDetails(cardKey);
    });
    wrap.appendChild(btn);
    if (detailsAdd === menuKey && menuKey === side + "-menu") {
      var menu = document.createElement("div"); menu.className = "sxd__menu";
      menu.dataset.cbmMenu = "";   // kept inside the window by the shared dropmenu.js (#153)
      if (side === "client") {
        menu.appendChild(menuItem("Select existing contact…", function () { detailsAdd = "client-existing"; repaintDetails(cardKey); }));
        menu.appendChild(menuItem("Create new contact…", function () { detailsAdd = "client-new"; repaintDetails(cardKey); }));
      } else {
        // CBM contacts are mentor profiles; new ones are onboarded via Mentor
        // Administration, so only select-existing is offered here.
        menu.appendChild(menuItem("Select existing {{abbr}} contact…", function () { detailsAdd = "cbm-pick"; repaintDetails(cardKey); }));
      }
      wrap.appendChild(menu);
    }
    return wrap;
  }
  function menuItem(label, fn) {
    var b = document.createElement("button"); b.type = "button"; b.textContent = label;
    b.addEventListener("click", function (e) { e.stopPropagation(); fn(); });
    return b;
  }
  // Any outside click closes an open + Add menu (matches the mockup behavior).
  document.addEventListener("click", function () {
    if (!currentDetails) return;
    if (detailsAdd === "client-menu" || detailsAdd === "cbm-menu") {
      var key = detailsAdd === "client-menu" ? "clientContacts" : "cbmContacts";
      detailsAdd = null; repaintDetails(key);
    }
  });

  function addPanelShell(title) {
    var panel = document.createElement("div"); panel.className = "sxd__addpanel";
    var h = document.createElement("div"); h.className = "sxd__addpanel-h"; h.textContent = title;
    panel.appendChild(h);
    return panel;
  }
  function addCancelBtn(cardKey) {
    var cancel = document.createElement("button"); cancel.type = "button";
    cancel.className = "cbm-button cbm-button--secondary"; cancel.textContent = "Cancel";
    cancel.addEventListener("click", function () { detailsAdd = null; repaintDetails(cardKey); });
    return cancel;
  }

  // Select existing contact: search the CRM (as the user), click a result to link
  // it to this record (engagementContacts / contacts / sponsorContacts relation).
  function addExistingPanel() {
    var panel = addPanelShell("Link an existing contact");
    var input = document.createElement("input"); input.type = "search";
    input.className = "sx__search sxd__addsearch"; input.placeholder = "Search contacts by name (2+ characters)…";
    input.setAttribute("aria-label", "Search contacts by name");
    panel.appendChild(input);
    var results = document.createElement("div"); results.className = "sxd__results"; panel.appendChild(results);
    var err = document.createElement("p"); err.className = "sx__dpanel-error"; err.hidden = true; panel.appendChild(err);
    var timer = null;
    input.addEventListener("input", function () {
      clearTimeout(timer);
      var q = input.value.trim();
      if (q.length < 2) { results.innerHTML = ""; return; }
      timer = setTimeout(async function () {
        try {
          var res = await api("/contacts?q=" + encodeURIComponent(q));
          results.innerHTML = "";
          var list = res.contacts || [];
          if (!list.length) { results.innerHTML = "<p class='sx__muted'>No matching contacts.</p>"; return; }
          list.forEach(function (c) {
            var b = document.createElement("button"); b.type = "button"; b.className = "sxd__result";
            b.textContent = (c.name || "(unnamed)") + (c.email ? " — " + c.email : "") + (c.company ? " (" + c.company + ")" : "");
            b.addEventListener("click", function () { linkExistingContact(c.id, b, err); });
            results.appendChild(b);
          });
        } catch (e) {
          if (e.status === 401) { showLogin(); return; }
          err.textContent = e.message; err.hidden = false;
        }
      }, 250);
    });
    var actions = document.createElement("div"); actions.className = "sx__dpanel-actions";
    actions.appendChild(addCancelBtn("clientContacts"));
    panel.appendChild(actions);
    setTimeout(function () { input.focus(); }, 0);
    return panel;
  }

  async function linkExistingContact(id, btn, errEl) {
    btn.disabled = true; errEl.hidden = true;
    try {
      await api("/records/" + encodeURIComponent(currentDetail.id) + "/contacts",
        { method: "POST", body: JSON.stringify({ contactId: id }) });
      detailsAdd = null;
      await loadDetails(currentDetail.id);
      refreshRecordViews();
      notice("detailsNotice", "Contact linked.", "success");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      btn.disabled = false;
      errEl.textContent = e.message; errEl.hidden = false;
    }
  }

  // Create new contact: the full contact form (from the live field spec), saved
  // and linked in one operation.
  function addNewPanel() {
    var panel = addPanelShell("New contact");
    // The same grouped Contact form (Form 4) as row edits, empty.
    var emptySec = {
      entity: "Contact", values: {},
      fields: (currentDetails.contactSpec || []).filter(function (f) { return f.editable; })
        .map(function (f) { return Object.assign({}, f, { value: f.type === "multiEnum" ? [] : null }); }),
    };
    var body = layoutForm(emptySec, detailsLayoutFor("Contact"));
    panel.appendChild(body);
    var err = document.createElement("p"); err.className = "sx__dpanel-error"; err.hidden = true; panel.appendChild(err);
    var actions = document.createElement("div"); actions.className = "sx__dpanel-actions";
    var save = document.createElement("button"); save.type = "button"; save.className = "cbm-button"; save.textContent = "Create contact";
    save.addEventListener("click", async function () {
      var dtBad = dateTimeProblems(body);  // #133: never drop a half-filled date
      if (dtBad.length) { err.textContent = dtBad.join(" "); err.hidden = false; return; }
      var changes = {};
      Array.prototype.forEach.call(body.querySelectorAll("[data-field]"), function (el) {
        var v = readField(el);
        if (v == null || v === "" || v === false || (Array.isArray(v) && !v.length)) return;
        changes[el.dataset.field] = v;
      });
      if (!changes.firstName && !changes.lastName) {
        err.textContent = "A first or last name is required."; err.hidden = false; return;
      }
      save.disabled = true; err.hidden = true;
      try {
        var added = await api("/records/" + encodeURIComponent(currentDetail.id) + "/contacts",
          { method: "POST", body: JSON.stringify({ changes: changes }) });
        detailsAdd = null;
        await loadDetails(currentDetail.id);
        refreshRecordViews();
        // A known email reuses the existing contact (the doors' rule).
        notice("detailsNotice", added && added.matched
          ? (added.name || "A contact") + " already had this email, so that contact was linked." +
            " Only its empty fields were filled in."
          : "Contact created and linked.", "success");
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        save.disabled = false;
        err.textContent = e.message; err.hidden = false;
      }
    });
    actions.appendChild(addCancelBtn("clientContacts")); actions.appendChild(save);
    panel.appendChild(actions);
    return panel;
  }

  // Add a CBM contact: pick an existing mentor profile (attached via the
  // engagement's additionalMentors relation).
  function cbmPickPanel() {
    var panel = addPanelShell(SLUG === "mentorsessions" ? "Add a co-mentor" : "Add a {{abbr}} contact");
    var row = document.createElement("div"); row.className = "sx__inline";
    var sel = document.createElement("select"); sel.className = "sxd__addselect";
    sel.setAttribute("aria-label", "Choose a {{abbr}} contact");
    sel.appendChild(new Option("Loading…", ""));
    api("/mentors").then(function (res) {
      sel.innerHTML = "";
      sel.appendChild(new Option("Choose a {{abbr}} contact…", ""));
      (res.mentors || []).forEach(function (m) { sel.appendChild(new Option(m.name || m.id, m.id)); });
    }).catch(function (e) {
      if (e.status === 401) { showLogin(); return; }
      sel.innerHTML = ""; sel.appendChild(new Option("Couldn't load {{abbr}} contacts", ""));
    });
    var err = document.createElement("p"); err.className = "sx__dpanel-error"; err.hidden = true;
    var add = document.createElement("button"); add.type = "button"; add.className = "cbm-button"; add.textContent = "Add";
    add.addEventListener("click", async function () {
      // A press with nothing chosen says what to do (never a silent button).
      if (!sel.value) { err.textContent = "Choose a {{abbr}} contact from the list first."; err.hidden = false; return; }
      add.disabled = true; err.hidden = true;
      try {
        var res = await api("/records/" + encodeURIComponent(currentDetail.id) + "/comentors",
          { method: "POST", body: JSON.stringify({ mentorProfileId: sel.value }) });
        detailsAdd = null;
        await loadDetails(currentDetail.id);
        refreshRecordViews();
        notice("detailsNotice", (res && res.warning) || "{{abbr}} contact added.",
          res && res.warning ? "error" : "success");
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        add.disabled = false;
        err.textContent = e.message; err.hidden = false;
      }
    });
    row.appendChild(sel); row.appendChild(add); row.appendChild(addCancelBtn("cbmContacts"));
    panel.appendChild(row); panel.appendChild(err);
    return panel;
  }

  // The Sessions grid (shared grid): the server's order (most recent first)
  // until a heading is clicked.
  function sessionSortVal(s, k) {
    if (k === "duration") return sessionDurationSeconds(s) || 0;
    if (k === "participants") return (s.participants || []).join(", ");
    return s[k] == null ? "" : s[k];
  }

  function renderSessions(d) {
    var list = (d.sessions || []).slice();
    var tb = $("sessionsBody"); tb.innerHTML = "";
    list = gridOrder("sessionsTable", list, sessionSortVal);
    list.forEach(function (s) {
      var tr = document.createElement("tr");
      var nameCell = document.createElement("td");
      var link = document.createElement("button"); link.type = "button"; link.className = "sx__link";
      link.textContent = s.name || "(untitled)";
      link.addEventListener("click", function () { openSessionView(s.id); });
      nameCell.appendChild(link); tr.appendChild(nameCell);
      tr.appendChild(td(s.status || "—"));
      tr.appendChild(td(s.sessionType || "—"));
      tr.appendChild(td(fmtWhen(s.dateStart)));
      tr.appendChild(td(fmtDuration(sessionDurationSeconds(s)) || "—"));
      // One name per line (UI-16), with the UI standards on.
      var pc = td((s.participants || []).join(uiOn() ? "\n" : ", ") || "—");
      if (uiOn()) pc.style.whiteSpace = "pre-line";
      tr.appendChild(pc);
      var actions = document.createElement("td");
      var edit = document.createElement("button"); edit.type = "button"; edit.className = "cbm-button cbm-button--secondary sx__sm";
      edit.textContent = "Edit"; edit.addEventListener("click", function () { openEditor(s.id); });
      actions.appendChild(edit); tr.appendChild(actions);
      tb.appendChild(tr);
    });
    gridDrawn("sessionsTable");
  }
  function td(text) { var c = document.createElement("td"); c.textContent = text; return c; }


  // --- Referred Clients tab (partner domain only) ---------------------------
  // The client engagements that name this partner as their referring partner
  // (CEngagement.referringPartner). Panel + endpoint exist only when the domain
  // declared the tab (the server registers nothing elsewhere). Read-only: a
  // status filter (left) + search (middle); clicking an engagement name opens
  // it in the MENTOR domain's own record page — a stable per-record window, so
  // re-clicking reuses the tab and that page's own single-tab guard blocks a
  // genuine duplicate ("duplicate tab control").
  var rcl = { forId: null, rows: [] };

  function rclSortVal(r, k) {
    if (k === "totalSessions") return Number(r.totalSessions) || 0;
    return r[k] == null ? "" : r[k];
  }

  // A cell whose value opens a read-only pop-up (the mentor / primary contact);
  // plain text when there's no linked record to peek.
  function rclPeekCell(name, entity, id) {
    var cell = document.createElement("td");
    if (name && id) {
      var b = document.createElement("button"); b.type = "button"; b.className = "sx__link";
      b.textContent = name;
      b.addEventListener("click", function () { openPeek(entity, id, name); });
      cell.appendChild(b);
    } else { cell.textContent = name || "—"; }
    return cell;
  }

  function rclCannotOpen() {
    var text = "You do not have access to this client's record. This list shows everything that is shared here. " +
      "If you need to see more, ask staff.";
    if (uiOn()) window.CBMDialog.message({ title: "You cannot open this client", text: text });
    else notice("rclNotice", text, "warn");
  }

  // Every cell after the client's name.
  function rclRest(tr, r) {
    tr.appendChild(td(fmtDate(r.startDate)));
    tr.appendChild(td(fmtDate(r.lastContact)));
    tr.appendChild(rclPeekCell(r.mentorName, "CMentorProfile", r.mentorId));
    tr.appendChild(rclPeekCell(r.contactName, "Contact", r.contactId));
    tr.appendChild(td(r.totalSessions == null ? "—" : String(r.totalSessions)));
  }

  function paintRcl() {
    var list = rcl.rows.filter(function (r) { return gridTest("rclTable", r); });
    list = gridOrder("rclTable", list, rclSortVal);
    var tb = $("rclBody"); tb.innerHTML = "";
    list.forEach(function (r) {
      var tr = document.createElement("tr");
      var nameCell = document.createElement("td");
      // A client whose record this person may not open: the press says so
      // here, and never leads to a page that refuses them (UI-8).
      if (r.canOpen === false) {
        var no = document.createElement("button"); no.type = "button"; no.className = "sx__link";
        no.textContent = r.name || "(unnamed)";
        no.addEventListener("click", rclCannotOpen);
        nameCell.appendChild(no); tr.appendChild(nameCell);
        rclRest(tr, r); tb.appendChild(tr);
        return;
      }
      var link = document.createElement("a"); link.className = "sx__link";
      var href = "/mentorsessions/record/" + encodeURIComponent(r.id);
      link.href = href; link.textContent = r.name || "(unnamed)";
      (function (recId, h) {
        link.addEventListener("click", function (ev) {
          if (ev.defaultPrevented || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
          ev.preventDefault();
          window.open(h, "cbm-rec-mentorsessions-" + recId);
        });
      })(r.id, href);
      nameCell.appendChild(link); tr.appendChild(nameCell);
      rclRest(tr, r); tb.appendChild(tr);
    });
    gridDrawn("rclTable", rcl.rows.length);
  }

  // --- Analytics tab (this record's dashboard, served by the analytics app) --
  // The whole panel is a read-only render of /analytics/api/record/{entity}/{id}
  // — that endpoint reads the record AS THE USER first, so opening the record IS
  // the permission check and every number is ACL-bounded to this viewer.
  var anaLoadedFor = null;

  async function fetchDashboard(entity, id) {
    var url = "/analytics/api/record/" + encodeURIComponent(entity) + "/" +
      encodeURIComponent(id);
    // The page's filters (the analytics upgrade, AU7).
    var fq = window.CBMDrill ? CBMDrill.recordQuery(entity) : "";
    if (fq) url += "?" + fq;
    var r = await (window.CBMBusy ? CBMBusy.fetch(url) : fetch(url));
    var body = await r.json();
    if (!r.ok) throw new Error((body && body.detail) || ("Request failed (" + r.status + ")"));
    return body;
  }

  function paintDashboardSection(grid, body, headingText) {
    if (headingText) {
      var head = document.createElement("h3");
      head.className = "an__section-head";
      head.textContent = headingText;
      grid.appendChild(head);
    }
    (body.panels || []).forEach(function (p) {
      var art = document.createElement("article");
      art.className = "an-panel";
      art.style.setProperty("--span", Math.max(3, Math.min(12, p.width || 4)));
      var h3 = document.createElement("h3"); h3.textContent = p.title;
      var head2 = document.createElement("header"); head2.className = "an-panel__head";
      head2.appendChild(h3);
      var bodyEl = document.createElement("div"); bodyEl.className = "an-panel__body";
      art.appendChild(head2); art.appendChild(bodyEl);
      // Engagements open here in Client Management, where a mentor can read
      // them, rather than in Client Administration (#110 (9)).
      var pages = SLUG === "mentorsessions" ? { CEngagement: "/mentorsessions/record/{id}" } : null;
      // The analytics upgrade: a figure opens its records (AU5), read as the viewer.
      var onDrill = body.upgrade && window.CBMDrill && body.page ? CBMDrill.handler({ page: body.page.key,
        record: { entity: body.record.entity, id: body.record.id }, pages: pages }) : null;
      if (onDrill) CBMDrill.panelMenu(head2, p, { page: body.page.key, record: { entity: body.record.entity, id: body.record.id } });
      try { CBMCharts.renderPanel(bodyEl, p, { pages: pages, onDrill: onDrill }); }
      catch (e) { bodyEl.innerHTML = '<p class="anc-err">Could not render this panel.</p>'; }
      grid.appendChild(art);
    });
  }

  async function renderAnalytics(force) {
    if (!currentDetail) return;
    var entity = config && config.parentEntity;
    if (!entity) return;
    if (!force && anaLoadedFor === currentDetail.id) return;  // one load per open record
    anaLoadedFor = currentDetail.id;
    var grid = $("anaGrid"), msg = $("anaMsg");
    grid.innerHTML = "";
    msg.hidden = false; msg.textContent = "Loading…";
    try {
      // Primary dashboard: this record's own scope.
      var primary = await fetchDashboard(entity, currentDetail.id);
      if (window.CBMDrill) CBMDrill.filterBar(grid, primary, function () { renderAnalytics(true); });
      if (primary.available) {
        // A record page with two dashboards labels each; a page with only its
        // own leaves it unlabeled to keep the layout compact.
        var primaryHeading = currentDetail.clientProfileId ? (primary.pages && primary.pages[0] && primary.pages[0].title) || null : null;
        paintDashboardSection(grid, primary, primaryHeading);
      }
      // Extra section — the engagement's linked client (§17.5 ruling 2): a
      // second dashboard rendered on the same tab so the mentor sees the
      // engagement's story AND the client business's story on one screen.
      if (currentDetail.clientProfileId) {
        var client = await fetchDashboard("CClientProfile", currentDetail.clientProfileId);
        if (client.available) {
          paintDashboardSection(grid, client, (client.pages && client.pages[0] && client.pages[0].title) || "Client Analytics");
        }
      }
      if (grid.children.length) {
        msg.hidden = true;
      } else {
        msg.textContent = "No analytics have been set up for this record type yet. " +
          "An analytics author can publish a dashboard for it in the Analytics app.";
      }
    } catch (e) {
      anaLoadedFor = null;                      // let the next open/refresh retry
      if (e.status === 401) { showLogin(); return; }
      msg.hidden = false; msg.textContent = e.message;
    }
  }

  if ($("anaRefresh")) {
    $("anaRefresh").addEventListener("click", function () { renderAnalytics(true); });
  }

  async function renderReferredClients() {
    if (!currentDetail) return;
    if (rcl.forId === currentDetail.id) { paintRcl(); return; }
    rcl.forId = currentDetail.id;
    rcl.rows = [];
    hide($("rclNotice")); gridWait("rclTable");
    show($("rclLoading"));
    try {
      var res = await busyOver("rclTable", api("/records/" + encodeURIComponent(currentDetail.id) + "/referredclients"));
      rcl.rows = res.records || [];
      paintRcl();
    } catch (e) {
      rcl.forId = null;   // the next visit asks again, never "No referred clients."
      if (e.status === 401) { showLogin(); return; }
      notice("rclNotice", e.message, "error");
    } finally { hide($("rclLoading")); }
  }

  // --- Events tab (EV-72 — mentor domain only) ------------------------------
  // Events attended across ALL of the engagement's contacts, deduplicated by
  // event, newest first, each row naming who went. The server does the rollup
  // (events/reporting.engagement_rollup); this paints it.
  var evt = { forId: null, rows: [] };
  function evtSortVal(r, k) { return k === "attendees" ? (r.attendees || []).length : (r[k] == null ? "" : r[k]); }

  function paintEvt() {
    var rows = gridOrder("evtTable", evt.rows.slice(), evtSortVal);

    var body = $("evtBody");
    body.innerHTML = "";
    rows.forEach(function (r) {
      var tr = document.createElement("tr");
      function cell(text, cls) {
        var td = document.createElement("td");
        if (cls) td.className = cls;
        td.textContent = text == null || text === "" ? "—" : text;
        tr.appendChild(td);
        return td;
      }
      cell(r.dateLabel || "—");
      cell(r.title);
      cell(r.category);
      // Naming the people is the point: "did this client engage" is answered by
      // WHO went, not just that somebody did.
      cell((r.attendees || []).join(", "));
      body.appendChild(tr);
    });
    gridDrawn("evtTable", evt.rows.length);
  }

  async function renderEvents() {
    if (!currentDetail) return;
    // Defensive: the renderer and its markup are in different files, and a
    // parallel commit once shipped one without the other (2026-08-16). A tab
    // that quietly does nothing beats one that throws.
    if (!$("evtBody")) return;
    if (evt.forId === currentDetail.id) { paintEvt(); return; }
    evt.forId = currentDetail.id;
    evt.rows = [];
    hide($("evtNotice")); gridWait("evtTable");
    show($("evtLoading"));
    try {
      var res = await busyOver("evtTable", api("/records/" + encodeURIComponent(currentDetail.id) + "/events"));
      evt.rows = res.events || [];
      paintEvt();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("evtNotice", e.message, "error");
    } finally { hide($("evtLoading")); }
  }


  // --- Evaluations tab (Business Evaluation phase 2, Client Management only) --
  // One row per Business Evaluation record, newest round first; a row opens
  // the client's answers, read-only. The server feature-detects the CRM
  // entity and answers available:false with the reason. The link's address
  // never reaches this page except inside the email (ruling BE12).
  var evl = { forId: null, rows: [], rounds: [], areas: [], advisedMax: 3 };
  var EVL_LINK_WORDS = { open: "Open", expired: "Expired", ended: "Ended", none: "—" };

  function evlSortVal(r, k) { return r[k] == null ? "" : r[k]; }

  function paintEvl() {
    var rows = gridOrder("evlTable", evl.rows.slice(), evlSortVal);
    var body = $("evlBody");
    body.innerHTML = "";
    rows.forEach(function (r) {
      var tr = document.createElement("tr");
      tr.tabIndex = 0;
      tr.title = "Open the client's answers";
      function cell(text) {
        var td = document.createElement("td");
        td.textContent = text == null || text === "" ? "—" : text;
        tr.appendChild(td);
      }
      cell("Round " + r.round);
      cell(r.area);
      cell(r.status);
      cell(r.sentAt ? fmtSessionDate(r.sentAt, "short") : "");
      cell(r.submittedAt ? fmtSessionDate(r.submittedAt, "short") : "");
      cell(r.linkLabel);
      tr.addEventListener("click", function () { openEvlAnswers(r); });
      tr.addEventListener("keydown", function (e) { if (e.key === "Enter") openEvlAnswers(r); });
      body.appendChild(tr);
    });
    gridDrawn("evlTable");
    paintEvlRounds();
  }

  // One line per round, newest first, with its link and the round's
  // actions. Every button stays visible; a refusal is named on click.
  function paintEvlRounds() {
    var box = $("evlRounds");
    box.innerHTML = "";
    evl.rounds.forEach(function (round) {
      var line = document.createElement("div"); line.className = "evl__round";
      var label = document.createElement("span"); label.className = "evl__round-label";
      label.textContent = "Round " + round.round + " · link: " + evlLinkLabel(round.link);
      if (round.reviewSession) label.textContent += " · review session: " + (round.reviewSession.name || "linked");
      line.appendChild(label);
      line.appendChild(evlButton("Schedule review session", true, function () { evlReviewSession(round.round, this); }));
      line.appendChild(evlButton("Resend", true, function () { evlResend(round.round, this); }));
      line.appendChild(evlButton("Expire", true, function () {
        evlConfirm("Expire round " + round.round + "?",
          "The link stops working, and the areas the client has not submitted become Expired. " +
          "Resend opens them again with a new link.", "Expire", "expire", round.round);
      }));
      line.appendChild(evlButton("Record a decline", true, function () {
        evlConfirm("Record that the client declined round " + round.round + "?",
          "Every area the client has not submitted becomes Declined, and the link stops working. " +
          "Submitted areas are kept.", "Record the decline", "decline", round.round);
      }));
      box.appendChild(line);
    });
    box.hidden = !evl.rounds.length;
  }

  function evlRoundPath(round, act) {
    return "/records/" + encodeURIComponent(currentDetail.id) + "/evaluations/rounds/" +
      encodeURIComponent(round) + "/" + act;
  }

  // Opens the shared composer with the evaluation email filled in: the mentor
  // reads and edits it, and nothing goes until they press Send there.
  function evlOpenEmail(email, round) {
    if (!email) return;
    composeMessage({ to: email.to || "", subject: email.subject || "", bodyHtml: email.bodyHtml || "",
                     documents: email.documents || [],
                     draftName: "evaluation-r" + round + "-" + Date.now() });
  }

  async function evlResend(round, btn) {
    var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
    try {
      var res = await api(evlRoundPath(round, "resend"), { method: "POST", body: "{}" });
      notice("evlNotice", "Round " + round + " has a new link; the old one no longer works. " +
        "Send the email to give it to the client.", "success");
      renderEvaluations(true);
      evlOpenEmail(res.email, round);
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("evlNotice", e.message, "error");
    } finally { done(); }
  }

  function evlConfirm(title, text, label, act, round) {
    openEvl(title);
    $("evlModalBody").appendChild(evlPara(text));
    var err = evlPara("", "sx__notice is-error"); err.hidden = true;
    $("evlModalBody").appendChild(err);
    var go = evlButton(label, false, async function () {
      var done = window.CBMBusy ? CBMBusy.start(go) : function () {};
      try {
        var res = await api(evlRoundPath(round, act), { method: "POST", body: "{}" });
        closeEvl();
        notice("evlNotice", "Round " + round + ": " + res.changed +
          (res.changed === 1 ? " area " : " areas ") +
          (act === "expire" ? "expired." : "recorded as declined."), "success");
        renderEvaluations(true);
      } catch (e) {
        if (e.status === 401) { closeEvl(); showLogin(); return; }
        err.textContent = e.message; err.hidden = false;
      } finally { done(); }
    });
    $("evlModalFoot").appendChild(go);
    $("evlModalFoot").appendChild(evlButton("Cancel", true, closeEvl));
  }

  function evlLinkLabel(link) {
    if (!link) return "—";
    var word = EVL_LINK_WORDS[link.state] || "—";
    if (link.state === "open" && link.expiresAt) return "Open until " + fmtDate(link.expiresAt);
    if (link.state === "expired" && link.expiresAt) return "Expired " + fmtDate(link.expiresAt);
    if (link.state === "ended" && link.endedAt) return "Ended " + fmtDate(link.endedAt);
    return word;
  }

  // --- Feedback (feedback surveys, phases 8 and 9; rulings FS1 to FS7) ---
  // The surveys sent and the responses about this engagement, as the mentor
  // reads them (the CRM shows only those stamped with them; no figures,
  // FS6), and Send feedback survey: one pop-up, drawn by the shared
  // frontend/shared/feedback.js, that shows who it goes to, the questions
  // and the email before anything is created, and sends from the mentor's
  // own mailbox. Nothing here opens the composer.
  var fbOpened = false;   // ?response=<id> opens that answer once (a Reminders row's link)
  function renderFeedback() {
    if (!currentDetail || !$("fbPanel") || !window.CBMFeedback) return;
    var base = "/records/" + encodeURIComponent(currentDetail.id) + "/feedback";
    function post(path, body) { return api(base + path, { method: "POST", body: JSON.stringify(body || {}) }); }
    var send = document.createElement("button");
    send.type = "button"; send.className = "cbm-button";
    send.textContent = "Send feedback survey";
    var want = null;
    if (RECORD_ID && !fbOpened) {
      fbOpened = true;
      want = new URLSearchParams(location.search).get("response") || null;
    }
    var panel = CBMFeedback.mount($("fbPanel"), {
      key: SLUG + ".feedback",
      about: "engagement",
      figures: false,
      toolbar: [send],
      openId: want,
      emailLink: emailComposeLink,
      load: function () { return api(base); },
      detail: function (id) { return api(base + "/" + encodeURIComponent(id)); },
      send: {
        preview: function (q) { return api(base + "/send-preview" + (q.link ? "?link=" + encodeURIComponent(q.link) : "")); },
        send: function (body) { return post("/send", body); },
        remind: function (linkId, body) { return post("/sends/" + encodeURIComponent(linkId) + "/remind", body); },
        cancel: function (row) { return post("/sends/" + encodeURIComponent(row.linkId) + "/cancel"); },
      },
      onError: function (e) { if (e && e.status === 401) { showLogin(); return true; } },
    });
    send.addEventListener("click", function () { panel.openSend(); });
  }

  // --- Resources (#158, task 8): the client's own link, and what they opened ---
  // Drawn by /resources/links.js, which Mentor Administration shares. The
  // link's address never reaches this page: it is only in the email.
  function renderResources() {
    if (!currentDetail || !$("resPanel") || !window.CBMResourceLinks) return;
    var base = "/records/" + encodeURIComponent(currentDetail.id) + "/resourcelinks";
    CBMResourceLinks.mount($("resPanel"), {
      key: SLUG + ".resources",
      load: function () { return api(base); },
      preview: function (contact) { return api(base + "/preview" + (contact ? "?contact=" + encodeURIComponent(contact) : "")); },
      send: function (body) { return api(base + "/send", { method: "POST", body: JSON.stringify(body) }); },
      off: function (id) { return api(base + "/" + encodeURIComponent(id) + "/off", { method: "POST" }); },
      onError: function (e) { if (e && e.status === 401) { showLogin(); return true; } },
    });
  }

  async function renderEvaluations(force) {
    if (!currentDetail || !$("evlBody")) return;
    if (!force && evl.forId === currentDetail.id) { paintEvl(); return; }
    evl.forId = currentDetail.id;
    evl.rows = []; evl.rounds = [];
    gridWait("evlTable"); hide($("evlUnavailable")); hide($("evlRounds"));
    if (!force) hide($("evlNotice"));
    show($("evlLoading"));
    try {
      var res = await busyOver("evlTable", api("/records/" + encodeURIComponent(currentDetail.id) + "/evaluations"));
      if (res.available === false) {
        evl.forId = null;
        $("evlUnavailable").textContent = res.reason || "Business Evaluations are not available on this CRM yet.";
        gridOff("evlTable");
        show($("evlUnavailable"));
        return;
      }
      evl.areas = res.areas || [];
      evl.advisedMax = res.advisedMax || 3;
      evl.rounds = res.rounds || [];
      (res.rounds || []).forEach(function (round) {
        var label = evlLinkLabel(round.link);
        (round.records || []).forEach(function (rec) {
          evl.rows.push({ id: rec.id, round: round.round, area: rec.area, status: rec.status,
                          sentAt: rec.sentAt, submittedAt: rec.submittedAt,
                          linkState: round.link && round.link.state, linkLabel: label });
        });
      });
      paintEvl();
      renderEvlItems();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      evl.forId = null;
      notice("evlNotice", e.message, "error");
    } finally { hide($("evlLoading")); }
  }

  // --- Phase 5: action items (ruling BE20) ---
  // The engagement's CActionItem records, agreed at release. Status is the
  // one thing changed here (Open, Done, Dropped); the rest is in the CRM.
  var evlItems = [];
  var EVL_ITEM_STATUSES = ["Open", "Done", "Dropped"];
  function evlItemSortVal(r, k) { return r[k] == null ? "" : r[k]; }

  function paintEvlItems() {
    var rows = gridOrder("evlItemsTable", evlItems.slice(), evlItemSortVal);
    var body = $("evlItemsBody");
    body.innerHTML = "";
    rows.forEach(function (it) {
      var tr = document.createElement("tr");
      function cell(text, title) {
        var td = document.createElement("td");
        td.textContent = text == null || text === "" ? "—" : text;
        if (title) td.title = title;
        tr.appendChild(td);
      }
      cell(it.title, it.reason || "");
      cell(it.owner);
      cell(it.dueDate ? fmtDate(it.dueDate) : "");
      cell(it.evaluation);
      var td = document.createElement("td");
      var sel = document.createElement("select");
      sel.setAttribute("aria-label", "Status of " + it.title);
      EVL_ITEM_STATUSES.forEach(function (st) {
        var o = document.createElement("option"); o.value = st; o.textContent = st;
        if (st === it.status) o.selected = true;
        sel.appendChild(o);
      });
      sel.addEventListener("change", async function () {
        var to = sel.value, was = it.status;
        try {
          await api("/records/" + encodeURIComponent(currentDetail.id) + "/actionitems/" +
            encodeURIComponent(it.id), { method: "PUT", body: JSON.stringify({ status: to }) });
          it.status = to;
          notice("evlItemsNotice", "\u201c" + it.title + "\u201d is " + to + ".", "success");
        } catch (e) {
          if (e.status === 401) { showLogin(); return; }
          sel.value = was;
          notice("evlItemsNotice", e.message, "error");
        }
      });
      td.appendChild(sel); tr.appendChild(td);
      body.appendChild(tr);
    });
    gridDrawn("evlItemsTable");
  }

  async function renderEvlItems() {
    if (!currentDetail || !$("evlItems")) return;
    try {
      var res = await busyOver("evlItemsTable",
        api("/records/" + encodeURIComponent(currentDetail.id) + "/actionitems"));
      if (res.available === false) { hide($("evlItems")); return; }
      evlItems = res.items || [];
      show($("evlItems"));
      paintEvlItems();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      show($("evlItems"));
      notice("evlItemsNotice", e.message, "error");
    }
  }

  // ``wide``: the reading view (answers and draft report) fills 90% of the
  // window (Doug, 11-14-26); the Send and confirm dialogs stay compact.
  function openEvl(title, wide) {
    $("evlModal").classList.toggle("evl--wide", !!wide);
    $("evlModalTitle").textContent = title || "";
    $("evlModalBody").innerHTML = ""; $("evlModalFoot").innerHTML = "";
    evl.closeGuard = null;
    show($("evlModal"));
  }
  // A report with unsaved edits asks once before closing (phase 4): the
  // first Close says so, the second closes. evl.closeGuard is set by the
  // report editor and cleared by every openEvl.
  function closeEvl() {
    if (evl.closeGuard && !evl.closeGuard()) return;
    evl.closeGuard = null;
    hide($("evlModal"));
  }
  if ($("evlClose")) {
    $("evlClose").addEventListener("click", closeEvl);
    $("evlBackdrop").addEventListener("click", closeEvl);
  }
  function evlPara(text, cls) {
    var p = document.createElement("p"); if (cls) p.className = cls; p.textContent = text; return p;
  }
  function evlButton(text, secondary, onClick) {
    var b = document.createElement("button"); b.type = "button";
    b.className = "cbm-button" + (secondary ? " cbm-button--secondary" : "");
    b.textContent = text; b.addEventListener("click", onClick); return b;
  }

  // The client's answers, read-only: the area's answers, then the business
  // profile. Both arrive as the server's question-and-answer HTML, built
  // from escaped text (evaluation/service.readable_html).
  async function openEvlAnswers(row) {
    openEvl(row.area + " — round " + row.round, true);
    var body = $("evlModalBody");
    body.appendChild(evlPara("Loading…", "sx__loading"));
    // Retry (ruling BE15) is always shown; the server names why when the
    // draft report did not fail.
    var retry = evlButton("Retry draft report", true, function () { evlRetry(row, retry); });
    $("evlModalFoot").appendChild(retry);
    $("evlModalFoot").appendChild(evlButton("Close", true, closeEvl));
    try {
      var r = await api("/records/" + encodeURIComponent(currentDetail.id) + "/evaluations/" + encodeURIComponent(row.id));
      body.innerHTML = "";
      body.appendChild(evlPara("Status: " + (r.status || "—") +
        (r.submittedAt ? " · submitted " + fmtSessionDate(r.submittedAt, "short") : ""), "sx__muted"));
      // Phase 4: with a draft, the dialog is the review screen — the
      // reviewed report in the editor, the draft and the answers beside it.
      if (r.draftHtml) { evlReviewScreen(row, r, body, retry); return; }
      // The draft report (phase 3): reviewers only, never the client (BE17).
      var hd = document.createElement("h4"); hd.textContent = "Draft report"; body.appendChild(hd);
      if (r.draftHtml) {
        body.appendChild(evlPara("Written by the AI service " +
          (r.analyzedAt ? fmtSessionDate(r.analyzedAt, "short") + " " : "") +
          "(" + [r.promptVersion, r.rubricVersion].filter(Boolean).join(", ") +
          "). Your client has not seen it.", "sx__muted"));
        var d = document.createElement("div"); d.className = "evl__answers evl__draft";
        d.innerHTML = sanitizeHtml(String(r.draftHtml));
        body.appendChild(d);
      } else if (r.status === "Analysis Failed") {
        body.appendChild(evlPara("The draft report could not be written: " +
          (r.analysisError || "no reason was recorded.") + " Press Retry draft report to try again.",
          "sx__notice is-error"));
      } else if (r.status === "Submitted") {
        body.appendChild(evlPara("The draft report is being written. It usually takes a few minutes.", "sx__muted"));
      } else {
        body.appendChild(evlPara("There is no draft report until the client submits this survey.", "sx__muted"));
      }
      var h1 = document.createElement("h4"); h1.textContent = r.area + " answers"; body.appendChild(h1);
      if (r.answersHtml) {
        var a = document.createElement("div"); a.className = "evl__answers";
        a.innerHTML = sanitizeHtml(String(r.answersHtml));
        body.appendChild(a);
      } else {
        body.appendChild(evlPara("The client has not submitted this survey yet.", "sx__muted"));
      }
      var h2 = document.createElement("h4"); h2.textContent = "Business profile"; body.appendChild(h2);
      if (r.profileHtml) {
        var b = document.createElement("div"); b.className = "evl__answers";
        b.innerHTML = sanitizeHtml(String(r.profileHtml));
        body.appendChild(b);
      } else {
        body.appendChild(evlPara(r.profileNote || "No business profile yet.", "sx__muted"));
      }
    } catch (e) {
      if (e.status === 401) { closeEvl(); showLogin(); return; }
      body.innerHTML = "";
      body.appendChild(evlPara(e.message, "form-error"));
    }
  }

  // --- Phase 4: review and approval (plan § 3 step 5; BE17, BE18) ---
  // Every reviewer (the mentor and every co-mentor) edits the reviewed
  // report; only the engagement's mentor approves, and the server says so
  // to anyone else — Approve is never hidden or disabled. A saved change to
  // an Approved report withdraws the approval (Doug, 11-14-26). No images:
  // the client version is emailed, and its readers cannot reach the proxy.
  function evlStatusLine(r) {
    var bits = ["Status: " + (r.status || "—")];
    if (r.submittedAt) bits.push("submitted " + fmtSessionDate(r.submittedAt, "short"));
    if (r.status === "Approved" && r.approvedAt) {
      bits.push("approved " + (r.approvedBy ? "by " + r.approvedBy + " " : "") +
        fmtSessionDate(r.approvedAt, "short"));
    }
    return bits.join(" · ");
  }

  function evlReviewScreen(row, r, body, retry) {
    // base: the text in the editor at the last load or save (what "unsaved
    // changes" compares against). stored: the text as the CRM holds it, sent
    // with each save so a save over someone else's newer one is refused.
    var base = String(r.reviewedHtml || "");
    var stored = base;
    var status = evlPara(evlStatusLine(r), "sx__muted"); body.appendChild(status);
    var msg = evlPara("", "sx__notice"); msg.hidden = true; body.appendChild(msg);
    function say(text, kind) {
      msg.textContent = text; msg.className = "sx__notice" + (kind ? " is-" + kind : "");
      msg.hidden = !text;
    }
    var grid = document.createElement("div"); grid.className = "evl__review"; body.appendChild(grid);

    var left = document.createElement("div"); left.className = "evl__review-edit"; grid.appendChild(left);
    var lh = document.createElement("h4"); lh.textContent = "Reviewed report"; left.appendChild(lh);
    // Phase 5: a released report is final (Doug, 11-15-26) — shown, not edited.
    var released = r.status === "Reviewed with Client";
    left.appendChild(evlPara(released
      ? "This report was released to the client" +
        (r.releasedAt ? " on " + fmtSessionDate(r.releasedAt, "short") : "") +
        ". A released report is final; their copy is on the Documents tab."
      : "The client reads this report after the mentor approves it and " +
        "releases it at the review session. If you change an approved report, it must be " +
        "approved again.", "sx__muted"));
    var rt = !released && window.CBMRichText && CBMRichText.create(base, {
      minHeight: 420,
      imageBlockedMessage: "Pictures can't go in the report: the client's copy is emailed, " +
        "and they could not see them. Put the picture on the Documents tab instead.",
    });
    if (released) {
      var ro = document.createElement("div"); ro.className = "evl__answers evl__draft";
      ro.innerHTML = sanitizeHtml(base); left.appendChild(ro);
    } else if (!rt) {
      left.appendChild(evlPara("The report editor could not load. Reload the page and try again.", "form-error"));
    } else { left.appendChild(rt); }
    function current() { return rt ? rt._cbmRichText.getValue() : base; }
    function dirty() { return rt && current() !== base; }

    var right = document.createElement("div"); right.className = "evl__review-side"; grid.appendChild(right);
    var tabs = document.createElement("div"); tabs.className = "evl__side-tabs"; tabs.setAttribute("role", "tablist");
    right.appendChild(tabs);
    var pane = document.createElement("div"); pane.className = "evl__side-pane"; right.appendChild(pane);
    var sides = [
      { key: "draft", label: "Draft report", fill: function () {
        pane.appendChild(evlPara("Written by the AI service " +
          (r.analyzedAt ? fmtSessionDate(r.analyzedAt, "short") + " " : "") +
          "(" + [r.promptVersion, r.rubricVersion].filter(Boolean).join(", ") +
          "). It is kept unchanged, and your client never sees it.", "sx__muted"));
        var d = document.createElement("div"); d.className = "evl__answers evl__draft";
        d.innerHTML = sanitizeHtml(String(r.draftHtml)); pane.appendChild(d);
      } },
      { key: "answers", label: r.area + " answers", fill: function () {
        if (!r.answersHtml) { pane.appendChild(evlPara("The client has not submitted this survey yet.", "sx__muted")); return; }
        var a = document.createElement("div"); a.className = "evl__answers";
        a.innerHTML = sanitizeHtml(String(r.answersHtml)); pane.appendChild(a);
      } },
      { key: "profile", label: "Business profile", fill: function () {
        if (!r.profileHtml) { pane.appendChild(evlPara(r.profileNote || "No business profile yet.", "sx__muted")); return; }
        var b = document.createElement("div"); b.className = "evl__answers";
        b.innerHTML = sanitizeHtml(String(r.profileHtml)); pane.appendChild(b);
      } },
    ];
    function pick(key) {
      Array.prototype.forEach.call(tabs.children, function (t) {
        var on = t.dataset.key === key;
        t.classList.toggle("is-active", on); t.setAttribute("aria-selected", on ? "true" : "false");
      });
      pane.innerHTML = "";
      sides.forEach(function (sd) { if (sd.key === key) sd.fill(); });
    }
    sides.forEach(function (sd) {
      var t = document.createElement("button"); t.type = "button"; t.className = "evl__side-tab";
      t.dataset.key = sd.key; t.textContent = sd.label; t.setAttribute("role", "tab");
      t.addEventListener("click", function () { pick(sd.key); });
      tabs.appendChild(t);
    });
    pick("draft");

    var warned = false;
    evl.closeGuard = function () {
      if (!dirty() || warned) return true;
      warned = true;
      say("You have changes that are not saved. Press Save report to keep them, or close again to discard them.", "warn");
      return false;
    };

    var foot = $("evlModalFoot"); foot.innerHTML = "";
    var saveBtn = evlButton("Save report", false, async function () {
      if (released) { say("This report was released to the client, so it is final and cannot be changed.", "error"); return; }
      if (!rt) { say("The report editor did not load, so there is nothing to save.", "error"); return; }
      var html = current();
      if (html === base) { say("Nothing has changed since the report was last saved.", ""); return; }
      var done = window.CBMBusy ? CBMBusy.start(saveBtn) : function () {};
      try {
        var res = await api("/records/" + encodeURIComponent(currentDetail.id) + "/evaluations/" +
          encodeURIComponent(row.id) + "/report", { method: "PUT", body: JSON.stringify({ html: html, base: stored }) });
        base = html; warned = false;
        if (typeof res.stored === "string") stored = res.stored;
        r.status = res.status;
        if (res.approvalWithdrawn) { r.approvedAt = null; r.approvedBy = ""; }
        status.textContent = evlStatusLine(r);
        var text = res.approvalWithdrawn
          ? "Report saved. You changed an approved report, so it must be approved again. Its status is back to Draft Ready."
          : "Report saved.";
        say(res.warning ? text + " " + res.warning : text, res.warning || res.approvalWithdrawn ? "warn" : "success");
        renderEvaluations(true);
      } catch (e) {
        if (e.status === 401) { closeEvl(); showLogin(); return; }
        say(e.message, "error");
      } finally { done(); }
    });
    var approveBtn = evlButton("Approve", false, async function () {
      if (dirty()) { say("Save your changes first: Approve approves the report as it was last saved.", "error"); return; }
      var done = window.CBMBusy ? CBMBusy.start(approveBtn) : function () {};
      try {
        var ap = await api("/records/" + encodeURIComponent(currentDetail.id) + "/evaluations/" +
          encodeURIComponent(row.id) + "/approve", { method: "POST", body: "{}" });
        r.status = "Approved"; r.approvedAt = ap.approvedAt; r.approvedBy = ap.approvedBy || "";
        status.textContent = evlStatusLine(r);
        say("Approved. When every report in round " + row.round + " is approved, schedule the " +
          "review session from the round's line on the Evaluations tab.", "success");
        renderEvaluations(true);
      } catch (e) {
        if (e.status === 401) { closeEvl(); showLogin(); return; }
        say(e.message, "error");
      } finally { done(); }
    });
    // Release (phase 5): always shown; the server names why it cannot yet.
    var releaseBtn = evlButton("Release to client", false, function () {
      if (dirty()) { say("Save your changes first: the client gets the report as it was last saved and approved.", "error"); return; }
      evlRelease(row, releaseBtn, say);
    });
    foot.appendChild(saveBtn);
    foot.appendChild(approveBtn);
    foot.appendChild(releaseBtn);
    foot.appendChild(retry);
    foot.appendChild(evlButton("Close", true, closeEvl));
  }

  // --- Phase 5: Release (plan § 3 step 7; rulings BE19, BE20) ---
  // One dialog per area (Doug, 11-15-26): the action items read from the
  // report, each ticked if the client agreed, with an owner and a due date,
  // plus any added by hand; the client's copy below. Release writes the
  // items, files the PDF on the Documents tab, marks the report Reviewed
  // with Client, then opens the email with the PDF attached.
  async function evlRelease(row, btn, say) {
    var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
    var v;
    try {
      v = await api("/records/" + encodeURIComponent(currentDetail.id) + "/evaluations/" +
        encodeURIComponent(row.id) + "/release");
    } catch (e) {
      if (e.status === 401) { closeEvl(); showLogin(); return; }
      say(e.message, "error"); return;
    } finally { done(); }
    if (v.blocked) { say(v.blocked, "error"); return; }
    openEvl("Release " + v.area + " to the client", true);
    var body = $("evlModalBody");
    body.appendChild(evlPara("Tick each action item the client agreed to at the review session" +
      (v.reviewSession ? " (" + v.reviewSession + ")" : "") + ", and choose who will do it and by when. " +
      "Release then files the client's copy, a PDF, on the Documents tab, marks the report " +
      "Reviewed with Client, and opens the email with the PDF attached for you to check and send. " +
      "A released report cannot be changed.", ""));
    if (!v.itemsAvailable) {
      body.appendChild(evlPara("Action items cannot be saved on this CRM yet, so leave them all " +
        "unticked to release the report without them.", "sx__notice is-warn"));
    }
    var err = evlPara("", "sx__notice is-error"); err.hidden = true; body.appendChild(err);
    var h = document.createElement("h4"); h.textContent = "Action items"; body.appendChild(h);
    var list = document.createElement("div"); list.className = "evl__release-items"; body.appendChild(list);
    var lines = [];
    function ownerSelect(chosen) {
      var sel = document.createElement("select");
      var blank = document.createElement("option"); blank.value = ""; blank.textContent = "Who…";
      sel.appendChild(blank);
      (v.owners || []).forEach(function (o) {
        var opt = document.createElement("option"); opt.value = o.id;
        opt.textContent = o.name + (o.kind === "mentor" ? " (mentor)" : "");
        if (o.id === chosen) opt.selected = true;
        sel.appendChild(opt);
      });
      return sel;
    }
    function addLine(it, ticked) {
      var n = lines.length + 1;
      var line = document.createElement("div"); line.className = "evl__release-item";
      var tick = document.createElement("input"); tick.type = "checkbox"; tick.checked = !!ticked;
      tick.id = "evlRelTick" + n; tick.setAttribute("aria-label", "The client agreed to item " + n);
      var title = document.createElement("input"); title.type = "text"; title.value = it.title || "";
      title.className = "evl__release-title"; title.placeholder = "What was agreed";
      title.setAttribute("aria-label", "Action item " + n);
      var owner = ownerSelect(v.defaultOwner || "");
      owner.setAttribute("aria-label", "Who does item " + n);
      var due = document.createElement("input"); due.type = "date"; due.value = it.due || "";
      due.setAttribute("aria-label", "Item " + n + " due by");
      var meta = evlPara([it.priority, it.timeHorizon].filter(Boolean).join(" · "), "sx__muted");
      line.appendChild(tick); line.appendChild(title); line.appendChild(owner); line.appendChild(due);
      line.appendChild(meta);
      list.appendChild(line);
      lines.push({ it: it, tick: tick, title: title, owner: owner, due: due });
    }
    (v.items || []).forEach(function (it) { addLine(it, false); });
    if (!(v.items || []).length) {
      list.appendChild(evlPara("No action items could be read from the report. Add the ones the client agreed to.", "sx__muted"));
    }
    var add = evlButton("Add an item", true, function () {
      var d = new Date(); d.setDate(d.getDate() + 30);
      addLine({ title: "", due: d.toISOString().slice(0, 10) }, true);
    });
    body.appendChild(add);
    var det = document.createElement("details"); det.className = "evl__release-copy";
    var sum = document.createElement("summary"); sum.textContent = "The client's copy (without the reviewers-only sections)";
    det.appendChild(sum);
    var copy = document.createElement("div"); copy.className = "evl__answers evl__draft";
    copy.innerHTML = sanitizeHtml(String(v.clientHtml || "")); det.appendChild(copy);
    body.appendChild(det);

    var go = evlButton("Release", false, async function () {
      err.hidden = true;
      var items = [];
      for (var i = 0; i < lines.length; i++) {
        var l = lines[i];
        if (!l.tick.checked) continue;
        items.push({ title: l.title.value, reason: l.it.reason || "", ownerId: l.owner.value,
                     due: l.due.value, priority: l.it.priority || "", timeHorizon: l.it.timeHorizon || "" });
      }
      var d2 = window.CBMBusy ? CBMBusy.start(go) : function () {};
      try {
        var res = await api("/records/" + encodeURIComponent(currentDetail.id) + "/evaluations/" +
          encodeURIComponent(row.id) + "/release", { method: "POST", body: JSON.stringify({ items: items }) });
        closeEvl();
        notice("evlNotice", v.area + " was released: the client's copy is on the Documents tab" +
          (items.length ? ", and " + items.length + " action item" + (items.length === 1 ? " was" : "s were") + " saved" : "") +
          ". Check the email and press Send.", "success");
        renderEvaluations(true);
        evlOpenEmail(res.email, row.round);
      } catch (e) {
        if (e.status === 401) { closeEvl(); showLogin(); return; }
        err.textContent = e.message; err.hidden = false;
        body.scrollTop = 0;
      } finally { d2(); }
    });
    $("evlModalFoot").appendChild(go);
    $("evlModalFoot").appendChild(evlButton("Back to the report", true, function () { openEvlAnswers(row); }));
    $("evlModalFoot").appendChild(evlButton("Cancel", true, closeEvl));
  }

  // --- The review session (plan § 3 step 6) ---
  // Offered on every round's line. The server says whether the round is
  // ready (every report with a draft approved); then the mentor picks an
  // upcoming session or makes a new one in the session editor, and the
  // session is linked to every record of the round.
  var evlReviewRound = null;  // set while a new session is being made for a round

  async function evlReviewSession(round, btn) {
    var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
    var res;
    try {
      res = await api(evlRoundPath(round, "review-session"));
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("evlNotice", e.message, "error"); return;
    } finally { done(); }
    if (!res.ready) { notice("evlNotice", "Round " + round + ": " + res.message, "error"); return; }
    openEvl("Review session — round " + round);
    var body = $("evlModalBody");
    body.appendChild(evlPara("Approved: " + res.approved.join(", ") + ". Choose the session where " +
      "you will go through the results with the client.", ""));
    if (res.current) {
      body.appendChild(evlPara("Linked now: " + (res.current.name || "a session") +
        ". Choosing another replaces it.", "sx__muted"));
    }
    var err = evlPara("", "sx__notice is-error"); err.hidden = true; body.appendChild(err);
    var chosen = null;
    var h = document.createElement("h4"); h.textContent = "Use an upcoming session"; body.appendChild(h);
    if (res.upcoming && res.upcoming.length) {
      var list = document.createElement("div"); list.className = "evl__areas evl__sessions";
      res.upcoming.forEach(function (sx) {
        var lab = document.createElement("label"); lab.className = "evl__area";
        var rb = document.createElement("input"); rb.type = "radio"; rb.name = "evlReviewPick"; rb.value = sx.id;
        rb.addEventListener("change", function () { chosen = sx.id; });
        lab.appendChild(rb);
        lab.appendChild(document.createTextNode(" " + fmtSessionDate(sx.dateStart, "short") + " — " + (sx.name || "Session")));
        list.appendChild(lab);
      });
      body.appendChild(list);
    } else {
      body.appendChild(evlPara("No session is scheduled on this engagement yet.", "sx__muted"));
    }
    var use = evlButton("Use this session", false, async function () {
      if (!chosen) {
        err.textContent = res.upcoming && res.upcoming.length
          ? "Choose one of the upcoming sessions, or press Schedule a new session."
          : "There is no upcoming session to choose. Press Schedule a new session.";
        err.hidden = false; return;
      }
      var d2 = window.CBMBusy ? CBMBusy.start(use) : function () {};
      try {
        var out = await evlLinkReviewSession(round, chosen);
        closeEvl();
        notice("evlNotice", "Round " + round + ": the review session is " + (out.session.name || "linked") + ".", "success");
        renderEvaluations(true);
      } catch (e) {
        if (e.status === 401) { closeEvl(); showLogin(); return; }
        err.textContent = e.message; err.hidden = false;
      } finally { d2(); }
    });
    var fresh = evlButton("Schedule a new session", true, async function () {
      closeEvl();
      await openEditor(null);
      evlReviewRound = round;
      var nameEl = $("sessionForm") && $("sessionForm").querySelector('[data-field="name"]');
      if (nameEl && "value" in nameEl) nameEl.value = defaultSessionName() + " - Business Evaluation review";
    });
    $("evlModalFoot").appendChild(use);
    $("evlModalFoot").appendChild(fresh);
    $("evlModalFoot").appendChild(evlButton("Cancel", true, closeEvl));
  }

  function evlLinkReviewSession(round, sessionId) {
    return api(evlRoundPath(round, "review-session"), {
      method: "POST", body: JSON.stringify({ sessionId: sessionId }) });
  }

  async function evlRetry(row, btn) {
    var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
    try {
      await api("/records/" + encodeURIComponent(currentDetail.id) + "/evaluations/" +
        encodeURIComponent(row.id) + "/retry", { method: "POST", body: "{}" });
      closeEvl();
      notice("evlNotice", row.area + ": the draft report will be written again in the next few minutes.", "success");
      renderEvaluations(true);
    } catch (e) {
      if (e.status === 401) { closeEvl(); showLogin(); return; }
      var err = evlPara(e.message, "sx__notice is-error");
      $("evlModalBody").insertBefore(err, $("evlModalBody").firstChild);
    } finally { done(); }
  }

  // Send Evaluation (ruling BE10): any number of areas; two or three are
  // advised, more than three warns and still sends. The button is never
  // disabled — choosing nothing is named on click.
  function openEvlSend() {
    if (!currentDetail) return;
    if (!evl.areas.length) {
      notice("evlNotice", "No evaluation areas are available to send here yet.", "error");
      return;
    }
    openEvl("Send Evaluation");
    var body = $("evlModalBody");
    body.appendChild(evlPara("Choose the areas the client wants evaluated. The client gets " +
      "one email with one link. They answer a short business profile the first time, then " +
      "one survey for each area."));
    body.appendChild(evlPara("Two or three areas at a time works best: clients finish them. " +
      "You can send more areas in a later round.", "sx__muted"));
    var list = document.createElement("div"); list.className = "evl__areas";
    evl.areas.forEach(function (a) {
      var lab = document.createElement("label"); lab.className = "evl__area";
      var cb = document.createElement("input"); cb.type = "checkbox"; cb.value = a.key;
      lab.appendChild(cb); lab.appendChild(document.createTextNode(" " + a.title));
      list.appendChild(lab);
    });
    body.appendChild(list);
    var warn = evlPara("", "sx__notice is-warn"); warn.hidden = true; body.appendChild(warn);
    var err = evlPara("", "sx__notice is-error"); err.hidden = true; body.appendChild(err);
    function picked() {
      return Array.prototype.filter.call(list.querySelectorAll("input"), function (c) { return c.checked; })
        .map(function (c) { return c.value; });
    }
    list.addEventListener("change", function () {
      var n = picked().length;
      warn.hidden = n <= evl.advisedMax;
      warn.textContent = "You chose " + n + " areas. Clients finish two or three at a time " +
        "far more often than more. You can still send all of them.";
    });
    var sending = false;
    var sendBtn = evlButton(uiOn() ? "Send evaluation" : "Send", false, async function () {
      if (sending) return;
      var areas = picked();
      if (!areas.length) { err.textContent = "Choose at least one area to send."; err.hidden = false; return; }
      err.hidden = true; sending = true;
      var done = window.CBMBusy ? CBMBusy.start(sendBtn) : function () {};
      try {
        var res = await api("/records/" + encodeURIComponent(currentDetail.id) + "/evaluations/send",
                            { method: "POST", body: JSON.stringify({ areas: areas }) });
        closeEvl();
        notice("evlNotice", "Round " + res.round + " created: " + (res.areas || []).join(", ") +
          ". The email is open: read it, change anything you like, and press Send.", "success");
        renderEvaluations(true);
        evlOpenEmail(res.email, res.round);
      } catch (e) {
        if (e.status === 401) { closeEvl(); showLogin(); return; }
        err.textContent = e.message; err.hidden = false;
      } finally { sending = false; done(); }
    });
    $("evlModalFoot").appendChild(sendBtn);
    $("evlModalFoot").appendChild(evlButton("Cancel", true, closeEvl));
  }
  if ($("evlSendBtn")) $("evlSendBtn").addEventListener("click", openEvlSend);

  // --- Events tab (partner + funder domains) ---------------------------------
  // Phase B of prds/mailing-list-and-event-sponsorship-plan.md. The server
  // computes every number (events/reporting.sponsor_rollup); a count the CRM
  // could not supply arrives as null and renders "—", never 0. The endpoint
  // answers available:false with a reason on a CRM that lacks the link.
  var spe = { forId: null, rows: [], totals: null };

  function speNum(v) { return v == null ? "—" : String(v); }

  function paintSpe() {
    // A count the CRM could not supply (null) sorts last, like a blank.
    var rows = gridOrder("speTable", spe.rows.slice(), function (r, k) { return r[k] == null ? "" : r[k]; });
    var tiles = $("speTiles");
    tiles.innerHTML = "";
    var t = spe.totals || {};
    [["Events", t.events], ["Registered", t.registered], ["Attended", t.attended],
     ["Became clients", t.clients]].forEach(function (pair) {
      var box = document.createElement("div"); box.className = "ctb__tile";
      var v = document.createElement("div"); v.className = "ctb__tile-value"; v.textContent = speNum(pair[1]);
      var l = document.createElement("div"); l.className = "ctb__tile-label"; l.textContent = pair[0];
      box.appendChild(v); box.appendChild(l); tiles.appendChild(box);
    });
    var body = $("speBody");
    body.innerHTML = "";
    rows.forEach(function (r) {
      var tr = document.createElement("tr");
      function cell(text, cls) {
        var td = document.createElement("td");
        if (cls) td.className = cls;
        td.textContent = text == null || text === "" ? "—" : text;
        tr.appendChild(td);
      }
      cell(r.dateLabel);
      cell(r.title);
      cell(r.status);
      cell(speNum(r.registered), "sx__num");
      cell(speNum(r.attended), "sx__num");
      cell(speNum(r.clients), "sx__num");
      var act = document.createElement("td"); act.className = "att__act";
      var b = document.createElement("button");
      b.type = "button"; b.className = "cbm-button cbm-button--secondary sx__sm";
      b.textContent = "Who attended"; b.setAttribute("data-att-event", r.id);
      b.addEventListener("click", function () { openAttendance(r.id); });
      act.appendChild(b); tr.appendChild(act);
      body.appendChild(tr);
    });
    tiles.hidden = !rows.length;
    gridDrawn("speTable");
  }

  async function renderSponsoredEvents() {
    if (!currentDetail) return;
    if (!$("speBody")) return;
    if (spe.forId === currentDetail.id) { paintSpe(); return; }
    spe.forId = currentDetail.id;
    spe.rows = []; spe.totals = null;
    speAttState.data = null; hide($("speAtt"));
    hide($("speNotice")); gridWait("speTable"); hide($("speTiles"));
    hide($("speUnavailable"));
    show($("speLoading"));
    try {
      var res = await busyOver("speTable", api("/records/" + encodeURIComponent(currentDetail.id) + "/sponsoredevents"));
      if (res.available === false) {
        $("speUnavailable").textContent = res.reason || "Events are not available on this CRM yet.";
        gridOff("speTable");
        show($("speUnavailable"));
        return;
      }
      spe.rows = res.events || [];
      spe.totals = res.totals || null;
      paintSpe();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      spe.forId = null;   // so the next visit retries
      notice("speNotice", e.message, "error");
    } finally { hide($("speLoading")); }
  }

  // --- Who attended, by company (prds/partner-attendance-report-plan.md) ----
  // Attended registrations only, grouped by the company the person
  // registered under (events/reporting.sponsor_attendance). Names stay
  // hidden until Show names is chosen in the grid's Options (attNames), in
  // the grid, the Copy text and the download alike. Nothing is stored; Copy and Download build from the rows.
  var speAttState = { data: null, eventId: null, headSig: "" };

  function attColumns() {
    var cols = [{ key: "company", label: "Company" }, { key: "attended", label: "Attended" }];
    if (!speAttState.eventId) cols.push({ key: "events", label: "Events" });
    if (attNames) cols.push({ key: "names", label: "People" });
    return cols;
  }
  function attCell(r, key) {
    if (key === "events" || key === "names") return (r[key] || []).join(", ");
    return r[key] == null ? "" : r[key];
  }
  function attRows() {
    var rows = ((speAttState.data && speAttState.data.rows) || []).slice();
    var none = rows.filter(function (r) { return r.companyId == null; });
    var some = rows.filter(function (r) { return r.companyId != null; });
    // The no-company bucket stays last whatever the sort.
    return gridOrder("speAttTable", some, attCell).concat(none);
  }
  function attTitle() {
    var d = speAttState.data || {}, evs = d.events || [];
    if (speAttState.eventId) return (evs[0] && evs[0].title) || "This event";
    if (!evs.length) return "All events";
    var first = evs[0].dateLabel, last = evs[evs.length - 1].dateLabel;
    return first === last ? "All events, " + first : "All events, " + first + " to " + last;
  }

  function paintAtt() {
    if (!speAttState.data) return;
    var d = speAttState.data, cols = attColumns();
    $("speAttTitle").textContent = "Who attended — " + attTitle();
    $("speAttSummary").textContent = d.people + (d.people === 1 ? " person" : " people") + " attended";
    var sig = cols.map(function (c) { return c.key; }).join("|");
    if (sig !== speAttState.headSig) {
      speAttState.headSig = sig;
      var head = $("speAttHead"); head.innerHTML = "";
      var htr = document.createElement("tr");
      cols.forEach(function (c) {
        var th = document.createElement("th"); th.scope = "col";
        th.textContent = c.label; th.setAttribute("data-col", c.key);
        htr.appendChild(th);
      });
      head.appendChild(htr);
      if (sharedGrids.speAttTable) gridRefresh("speAttTable");
      else fitGrid("speAttTable");
    }
    var body = $("speAttBody"); body.innerHTML = "";
    attRows().forEach(function (r) {
      var tr = document.createElement("tr");
      cols.forEach(function (c) {
        var td = document.createElement("td");
        if (c.key === "attended") td.className = "sx__num";
        var v = attCell(r, c.key);
        td.textContent = v === "" ? "—" : String(v);
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
    gridEmpty("speAttTable", speAttState.eventId
      ? "Nobody was marked as attended at this event."
      : "Nobody was marked as attended at any of these events.");
    gridDrawn("speAttTable");
  }

  async function openAttendance(eventId) {
    if (!currentDetail) return;
    speAttState.eventId = eventId || null; speAttState.data = null;
    var panel = $("speAtt");
    hide($("speAttNotice")); gridWait("speAttTable");
    $("speAttTitle").textContent = "Who attended";
    $("speAttSummary").textContent = "Loading…";
    show(panel);
    panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
    var url = "/records/" + encodeURIComponent(currentDetail.id) + "/sponsoredevents/attendance" +
      (eventId ? "?event=" + encodeURIComponent(eventId) : "");
    try {
      var res = await busyOver(panel, api(url));
      if (res.available === false) {
        $("speAttSummary").textContent = "";
        notice("speAttNotice", res.reason || "Events are not available on this CRM yet.", "warn");
        return;
      }
      speAttState.data = res;
      paintAtt();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      $("speAttSummary").textContent = "";
      notice("speAttNotice", e.message, "error");
    }
  }

  function attPlainText() {
    var names = attNames;
    return attRows().map(function (r) {
      var line = r.company + " — " + r.attended + " attended";
      if (names && (r.names || []).length) line += " (" + r.names.join(", ") + ")";
      return line;
    }).join("\n");
  }
  function csvField(v) { return CBMCsv.cell(v); }   // frontend/shared/csvsafe.js
  function attCsv() {
    var cols = attColumns();
    var lines = [cols.map(function (c) { return csvField(c.label); }).join(",")];
    attRows().forEach(function (r) {
      lines.push(cols.map(function (c) { return csvField(attCell(r, c.key)); }).join(","));
    });
    return lines.join("\r\n") + "\r\n";
  }
  function fileSlug(text) {
    return String(text || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60) || "record";
  }

  $("speAttAll").addEventListener("click", function () { openAttendance(null); });
  $("speAttClose").addEventListener("click", function () { hide($("speAtt")); });
  $("speAttCopy").addEventListener("click", function () {
    if (!speAttState.data) { notice("speAttNotice", "Nothing to copy yet — the list is still loading.", "warn"); return; }
    var text = attPlainText(), btn = $("speAttCopy");
    var done = function () { btn.textContent = "✓ Copied"; setTimeout(function () { btn.textContent = "Copy"; }, 1500); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { fallbackCopy(text); done(); });
    } else { fallbackCopy(text); done(); }
  });
  $("speAttCsv").addEventListener("click", function () {
    if (!speAttState.data) { notice("speAttNotice", "Nothing to download yet — the list is still loading.", "warn"); return; }
    var ev = speAttState.eventId && (speAttState.data.events || [])[0];
    var name = fileSlug(currentDetail && currentDetail.name) + "-attendance-" +
      (ev ? fileSlug(ev.title) : "all") + ".csv";
    var blob = new Blob(["\ufeff" + attCsv()], { type: "text/csv;charset=utf-8" });
    var href = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = href; a.download = name; a.style.display = "none";
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(href); }, 1000);
  });

  // --- Campaigns tab (partner, CM-5; funder, ruling 57) -----------------------
  // The campaigns this partner or funder is named on. Counts come from the application's
  // own records (links, visits, submissions); a count the server could not
  // supply arrives as null and renders "—". A row opens the campaign for a user
  // the Campaign Management tile admits, else it is plain text.
  var spc = { forId: null, rows: [], canOpen: false };

  function paintSpc() {
    var body = $("spcBody");
    body.innerHTML = "";
    spc.rows.forEach(function (r) {
      var tr = document.createElement("tr");
      var nameTd = document.createElement("td");
      if (spc.canOpen) {
        var a = document.createElement("a");
        a.className = "sx__link"; a.textContent = r.name || "(unnamed)";
        a.href = "/campaigns/record/" + encodeURIComponent(r.id);
        a.addEventListener("click", function (ev) {
          if (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.button === 1) return;
          ev.preventDefault(); window.open(a.href, "cbm-rec-campaigns-" + r.id);
        });
        nameTd.appendChild(a);
      } else nameTd.textContent = r.name || "(unnamed)";
      tr.appendChild(nameTd);
      function cell(text, cls) {
        var td = document.createElement("td");
        if (cls) td.className = cls;
        td.textContent = text == null || text === "" ? "—" : text;
        tr.appendChild(td);
      }
      cell(r.kind); cell(r.status);
      cell((r.startDate || r.endDate) ? ((r.startDate || "…") + " – " + (r.endDate || "…")) : null);
      cell(speNum(r.links), "sx__num"); cell(speNum(r.visits), "sx__num"); cell(speNum(r.submissions), "sx__num");
      body.appendChild(tr);
    });
    gridDrawn("spcTable");
  }

  async function renderSponsoredCampaigns() {
    if (!currentDetail || !$("spcBody")) return;
    if (spc.forId === currentDetail.id) { paintSpc(); return; }
    spc.forId = currentDetail.id;
    spc.rows = [];
    hide($("spcNotice")); gridWait("spcTable"); hide($("spcUnavailable"));
    show($("spcLoading"));
    try {
      var res = await busyOver("spcTable", api("/records/" + encodeURIComponent(currentDetail.id) + "/sponsoredcampaigns"));
      if (res.available === false) {
        $("spcUnavailable").textContent = res.reason || "Campaigns are not available on this CRM yet.";
        gridOff("spcTable");
        show($("spcUnavailable"));
        return;
      }
      spc.rows = res.campaigns || [];
      spc.canOpen = !!res.canOpen;
      paintSpc();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      spc.forId = null;
      notice("spcNotice", e.message, "error");
    } finally { hide($("spcLoading")); }
  }

  // --- Contributions tab (the funder ledger — sponsor domain only) ----------
  // prds/funder-contributions-plan.md. Panel + endpoints exist only when the
  // domain config declared the tab (the server registers nothing elsewhere).
  // Totals count Received only; Cancelled/Unsuccessful rows render dimmed and
  // are excluded server-side; soft delete = the editor's status → Cancelled.
  var ctb = {
    forId: null, rows: [], summary: null, parentName: "",
    spec: null, options: {}, required: [],
    periodMode: "half",
    editing: null,        // the row being edited (null = create)
    fieldEls: {},         // field name -> input element
    snapshot: {},         // field name -> value at render (diffed on save)
    nameAuto: "",         // last auto-generated title (user edits win)
    discardArmed: false,
    saving: false,
  };

  function ctbMoney(v, cur) {
    if (v == null || v === "") return "—";
    var n = Number(v);
    if (isNaN(n)) return String(v);
    try {
      return new Intl.NumberFormat("en-US", {
        style: "currency", currency: cur || (ctb.summary && ctb.summary.currency) || "USD",
        minimumFractionDigits: 0, maximumFractionDigits: n % 1 ? 2 : 0,
      }).format(n);
    } catch (e) { return "$" + n; }
  }

  function ctbDate(v) {
    if (!v) return "—";
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v));
    if (!m) return String(v);
    // Built from parts — new Date("YYYY-MM-DD") parses as UTC and can shift a day.
    var d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
    return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  }

  // What New contribution and New grant need before they can open: the form's
  // fields, read once and shared by the tab and the button. A button pressed
  // before the read is done waits for it with the spinner on it, then opens;
  // answers whether to open. A failed read is said once, however many waited
  // for it, and the next press reads again (#168).
  function readOnce(box, read, usable) {
    if (!box.reading) {
      var mine = box.reading = read().then(function () { if (!usable()) box.reading = null; },
        function (e) { if (box.reading === mine) box.reading = null; throw e; });
    }
    return box.reading;
  }
  function sayFailedRead(noticeId, e) {
    if (e.status === 401) { showLogin(); return; }
    if (e.said) return;
    e.said = true;
    notice(noticeId, e.message, "error");
  }
  async function pressWaits(btn, read, noticeId) {
    if (btn._waits || !currentDetail) return false;
    var id = currentDetail.id, stop = window.CBMBusy ? CBMBusy.start(btn) : function () {};
    btn._waits = true;
    try { await read(); }
    catch (e) { sayFailedRead(noticeId, e); return false; }
    finally { stop(); btn._waits = false; }
    // The member may have moved on while it waited.
    return !!currentDetail && currentDetail.id === id && !btn.closest(".sx__dpanel").hidden;
  }

  function readCtbFields() {
    return readOnce(ctb, async function () {
      var f = await api("/contributionfields");
      ctb.spec = f.fields || []; ctb.options = f.options || {}; ctb.required = f.required || [];
    }, function () { return ctb.spec.length > 0; });
  }

  async function renderContributions() {
    if (!currentDetail) return;
    if (ctb.forId === currentDetail.id && ctb.summary) { paintContributions(); return; }
    ctb.forId = currentDetail.id;
    ctb.rows = []; ctb.summary = null; ctb.parentName = currentDetail.name || "";
    hide($("ctbNotice")); hide($("ctbTiles")); hide($("ctbRecency"));
    gridWait("ctbTable"); hide($("ctbPeriods"));
    show($("ctbLoading"));
    try {
      await readCtbFields();
      var res = await busyOver("ctbTable", api("/records/" + encodeURIComponent(currentDetail.id) + "/contributions"));
      ctb.rows = res.records || [];
      ctb.summary = res.summary || null;
      ctb.parentName = res.parentName || currentDetail.name || "";
      paintContributions();
    } catch (e) {
      sayFailedRead("ctbNotice", e);
    } finally { hide($("ctbLoading")); }
  }

  function paintContributions() {
    paintCtbTiles();
    paintCtbRecency();
    paintCtbPeriods();
    paintCtbTable();
  }

  function ctbTile(value, label, sub) {
    var t = document.createElement("div"); t.className = "ctb__tile";
    var v = document.createElement("div"); v.className = "ctb__tile-value"; v.textContent = value;
    var l = document.createElement("div"); l.className = "ctb__tile-label"; l.textContent = label;
    t.appendChild(v); t.appendChild(l);
    if (sub) { var s = document.createElement("div"); s.className = "ctb__tile-sub"; s.textContent = sub; t.appendChild(s); }
    return t;
  }

  function paintCtbTiles() {
    var s = ctb.summary; var box = $("ctbTiles"); box.innerHTML = "";
    if (!s) { hide(box); return; }
    box.appendChild(ctbTile(String(s.totalCount), "Contributions", "received"));
    box.appendChild(ctbTile(ctbMoney(s.totalAmount), "Total received"));
    box.appendChild(ctbTile(ctbMoney(s.last12MonthsAmount), "Last 12 months", "rolling"));
    box.appendChild(ctbTile(
      ctbMoney(s.scheduledAmount), "Scheduled (upcoming)",
      s.scheduledCount ? s.scheduledCount + " pledged/committed" : "nothing scheduled"
    ));
    show(box);
  }

  function paintCtbRecency() {
    var s = ctb.summary; var el = $("ctbRecency");
    if (!s) { hide(el); return; }
    el.classList.remove("is-stale");
    if (!s.lastReceived) {
      el.textContent = "No contributions received yet.";
    } else {
      var lr = s.lastReceived;
      // Under one whole month: "this month" only while the date is in the
      // current calendar month, else "less than a month ago" (#133).
      var nowD = new Date();
      var thisMonth = nowD.getFullYear() + "-" + ("0" + (nowD.getMonth() + 1)).slice(-2);
      var ago = lr.monthsAgo === 0
        ? (String(lr.date || "").slice(0, 7) === thisMonth ? "this month" : "less than a month ago")
        : lr.monthsAgo + (lr.monthsAgo === 1 ? " month ago" : " months ago");
      var text = "Last received: " + ctbMoney(lr.amount) + " on " + ctbDate(lr.date) + " — " + ago + ".";
      if (s.nextExpected) {
        text += " Next expected: " + ctbMoney(s.nextExpected.amount) + " on " + ctbDate(s.nextExpected.date) + ".";
      }
      el.textContent = text;
      if (lr.monthsAgo > 6) el.classList.add("is-stale");  // the continuity nudge
    }
    show(el);
  }

  function paintCtbPeriods() {
    var s = ctb.summary;
    if (!s || $("ctbPeriods").hidden) return;
    $("ctbHalfBtn").classList.toggle("is-active", ctb.periodMode === "half");
    $("ctbYearBtn").classList.toggle("is-active", ctb.periodMode === "year");
    var rows = (s.periods && s.periods[ctb.periodMode]) || [];
    var tb = $("ctbPeriodBody"); tb.innerHTML = "";
    rows.forEach(function (w) {
      var tr = document.createElement("tr");
      tr.appendChild(td(ctbDate(w.start) + " – " + ctbDate(w.end)));
      tr.appendChild(td(w.count ? String(w.count) : "—"));
      tr.appendChild(td(w.count ? ctbMoney(w.total) : "—"));
      if (!w.count) tr.className = "ctb__period-empty";
      tr.cells[0].setAttribute("data-sort", w.start || "");
      tb.appendChild(tr);
    });
    gridDrawn("ctbPeriodTable");
  }

  function ctbSortVal(r, k) {
    if (k === "amount") return r.amount == null || r.amount === "" ? "" : Number(r.amount);
    if (k === "acknowledgmentSent") return r.acknowledgmentSent ? 1 : 0;
    return r[k] == null ? "" : r[k];
  }

  function paintCtbTable() {
    var list = ctb.rows.slice();
    var tb = $("ctbBody"); tb.innerHTML = "";
    list = gridOrder("ctbTable", list, ctbSortVal);
    list.forEach(function (r) {
      var tr = document.createElement("tr");
      if (r.excluded) tr.className = "ctb__row--excluded";
      else if (r.upcoming) tr.className = "ctb__row--upcoming";
      var nameCell = document.createElement("td");
      var link = document.createElement("button"); link.type = "button"; link.className = "sx__link";
      link.textContent = r.name || "(untitled)";
      link.addEventListener("click", function () { openContribEditor(r); });
      nameCell.appendChild(link); tr.appendChild(nameCell);
      tr.appendChild(td(r.contributionType || "—"));
      var st = document.createElement("td"); st.textContent = r.status || "—";
      if (r.excluded) {
        var tag = document.createElement("span"); tag.className = "ctb__tag";
        tag.textContent = "not counted"; st.appendChild(tag);
      } else if (r.upcoming) {
        var utag = document.createElement("span"); utag.className = "ctb__tag ctb__tag--up";
        utag.textContent = "upcoming"; st.appendChild(utag);
      }
      tr.appendChild(st);
      tr.appendChild(td(ctbMoney(r.amount, r.amountCurrency)));
      tr.appendChild(td(ctbDate(r.expectedPaymentDate)));
      tr.appendChild(td(ctbDate(r.receivedDate)));
      tr.appendChild(td(r.giftType || "—"));
      tr.appendChild(td(r.acknowledgmentSent ? "✓" : "—"));
      var actions = document.createElement("td");
      var edit = document.createElement("button"); edit.type = "button";
      edit.className = "cbm-button cbm-button--secondary sx__sm"; edit.textContent = "Edit";
      edit.addEventListener("click", function () { openContribEditor(r); });
      actions.appendChild(edit); tr.appendChild(actions);
      tb.appendChild(tr);
    });
    gridDrawn("ctbTable");
  }

  $("ctbPeriodBtn").addEventListener("click", function () {
    var p = $("ctbPeriods");
    p.hidden = !p.hidden;
    if (!p.hidden) paintCtbPeriods();
  });
  $("ctbHalfBtn").addEventListener("click", function () { ctb.periodMode = "half"; paintCtbPeriods(); });
  $("ctbYearBtn").addEventListener("click", function () { ctb.periodMode = "year"; paintCtbPeriods(); });
  $("ctbAddBtn").addEventListener("click", async function () {
    if (await pressWaits(this, readCtbFields, "ctbNotice")) openContribEditor(null);
  });

  // --- contribution editor (modal) ---
  function ctbDefaultName(type) {
    var today = new Date();
    var iso = today.getFullYear() + "-" + String(today.getMonth() + 1).padStart(2, "0")
      + "-" + String(today.getDate()).padStart(2, "0");
    return iso + " — " + (ctb.parentName || "Contribution") + (type ? " " + type : "");
  }

  function ctbFieldValue(name) {
    var el = ctb.fieldEls[name];
    if (!el) return "";
    if (el._cbmRichText) return el._cbmRichText.getValue();
    if (el.type === "checkbox") return el.checked;
    return el.value;
  }

  async function openContribEditor(row) {
    hide($("ctbFormNotice"));
    ctb.editing = row || null;
    ctb.discardArmed = false;
    $("ctbModalTitle").textContent = row ? (row.name || "Contribution") : "New contribution";
    var full = row;
    if (row) {
      // The list rows omit notes/description — fetch the full record for edit.
      try { full = await api("/contributions/" + encodeURIComponent(row.id)); }
      catch (e) { notice("ctbNotice", e.message, "error"); return; }
      ctb.editing = full;
    }
    buildContribForm(full);
    show($("ctbModal"));
  }

  function closeContribModal() {
    hide($("ctbModal"));
    ctb.editing = null; ctb.fieldEls = {}; ctb.snapshot = {};
  }

  function ctbDirty() {
    for (var name in ctb.snapshot) {
      // The auto title on a pristine NEW form is a default, not a user edit.
      if (!ctb.editing && name === "name" && ctbFieldValue("name") === ctb.nameAuto) continue;
      if (String(ctbFieldValue(name)) !== String(ctb.snapshot[name])) return true;
    }
    return false;
  }

  function requestCloseContrib() {
    if (ctbDirty() && !ctb.discardArmed) {
      ctb.discardArmed = true;
      $("ctbCancelBtn").textContent = "Discard changes?";
      notice("ctbFormNotice", "You have unsaved changes — Cancel again to discard them, or Save.", "error");
      return;
    }
    $("ctbCancelBtn").textContent = "Cancel";
    closeContribModal();
  }

  function buildContribForm(rec) {
    var form = $("ctbForm"); form.innerHTML = "";
    ctb.fieldEls = {}; ctb.snapshot = {};
    $("ctbCancelBtn").textContent = "Cancel";
    var groups = [];   // preserve spec order
    var byGroup = {};
    (ctb.spec || []).forEach(function (f) {
      if (!byGroup[f.group]) { byGroup[f.group] = []; groups.push(f.group); }
      byGroup[f.group].push(f);
    });
    groups.forEach(function (g) {
      var panel = document.createElement("fieldset"); panel.className = "ctb__group";
      var legend = document.createElement("legend"); legend.textContent = g; panel.appendChild(legend);
      var rows = [], byRow = {};
      byGroup[g].forEach(function (f) {
        var key = f.row || f.name;
        if (!byRow[key]) { byRow[key] = []; rows.push(key); }
        byRow[key].push(f);
      });
      rows.forEach(function (rk) {
        var line = document.createElement("div"); line.className = "ctb__line";
        var inkindLine = byRow[rk].every(function (f) { return f.inKindOnly; });
        if (inkindLine) line.dataset.inkind = "1";
        byRow[rk].forEach(function (f) { line.appendChild(ctbField(f, rec)); });
        panel.appendChild(line);
      });
      form.appendChild(panel);
    });
    // In-kind pair only shows for In-Kind gifts (display only — values kept).
    var gift = ctb.fieldEls.giftType;
    function syncInKind() {
      var on = gift && gift.value === "In-Kind";
      Array.prototype.forEach.call(form.querySelectorAll("[data-inkind]"), function (el) {
        el.hidden = !on;
      });
    }
    if (gift) gift.addEventListener("change", syncInKind);
    syncInKind();
    // New contributions get an auto title the user can overwrite; picking a
    // type refreshes it only while the title is still the auto value.
    if (!rec) {
      var nameEl = ctb.fieldEls.name, typeEl = ctb.fieldEls.contributionType;
      if (nameEl) { ctb.nameAuto = ctbDefaultName(""); nameEl.value = ctb.nameAuto; }
      if (typeEl && nameEl) {
        typeEl.addEventListener("change", function () {
          if (nameEl.value === ctb.nameAuto) {
            ctb.nameAuto = ctbDefaultName(typeEl.value);
            nameEl.value = ctb.nameAuto;
          }
        });
      }
    }
    // Snapshot AFTER defaults so an untouched form is clean — but the default
    // title on a create must reach the save payload, so snapshot it as empty.
    (ctb.spec || []).forEach(function (f) {
      ctb.snapshot[f.name] = rec ? String(ctbFieldValue(f.name)) : (f.name === "name" ? "" : String(ctbFieldValue(f.name)));
    });
  }

  function ctbField(f, rec) {
    var value = rec ? rec[f.name] : null;
    var wrap = document.createElement("div");
    wrap.className = "ctb__field" + (f.big ? " ctb__field--big" : "");
    var label = document.createElement("label"); label.className = "ctb__label";
    label.textContent = f.label + (ctb.required.indexOf(f.name) >= 0 ? " *" : "");
    wrap.appendChild(label);
    var el;
    if (f.type === "enum") {
      el = document.createElement("select");
      var blank = document.createElement("option"); blank.value = ""; blank.textContent = "—";
      el.appendChild(blank);
      var opts = (ctb.options[f.name] || []).slice();
      // A stored value drifted out of the live options still renders selected
      // (and re-saves unchanged) instead of silently vanishing from the form.
      if (value && opts.indexOf(value) < 0) opts.push(value);
      opts.forEach(function (o) {
        var op = document.createElement("option"); op.value = o; op.textContent = o;
        el.appendChild(op);
      });
      el.value = value || "";
    } else if (f.type === "bool") {
      el = document.createElement("input"); el.type = "checkbox"; el.checked = !!value;
    } else if (f.type === "date") {
      el = document.createElement("input"); el.type = "date";
      el.value = value ? String(value).slice(0, 10) : "";
    } else if (f.type === "currency") {
      el = document.createElement("input"); el.type = "number";
      el.step = "0.01"; el.min = "0"; el.inputMode = "decimal";
      el.value = value == null ? "" : value;
    } else if (f.type === "text") {
      el = document.createElement("textarea"); el.rows = 3; el.value = value || "";
    } else if (f.type === "wysiwyg") {
      el = window.CBMRichText && window.CBMRichText.create(value || "", { minHeight: 180 });
      if (!el) { el = document.createElement("textarea"); el.rows = 6; el.value = value || ""; }
    }
    if (!el) { el = document.createElement("input"); el.type = "text"; el.value = value || ""; }
    el.className = (el.className ? el.className + " " : "") + "ctb__input";
    ctb.fieldEls[f.name] = el;
    wrap.appendChild(el);
    if (el.type !== "checkbox") tieLabel(label, el, f.label);   // a tick box sits inside its label
    return el.type === "checkbox" ? ctbCheckWrap(wrap, label, el) : wrap;
  }

  function ctbCheckWrap(wrap, label, el) {
    // Checkbox reads better with the box before the text on one line.
    wrap.innerHTML = ""; wrap.classList.add("ctb__field--check");
    var line = document.createElement("label"); line.className = "ctb__checkline";
    line.appendChild(el); line.appendChild(document.createTextNode(" " + label.textContent));
    wrap.appendChild(line);
    return wrap;
  }

  async function saveContribution() {
    if (ctb.saving) return;
    hide($("ctbFormNotice"));
    var changes = {};
    (ctb.spec || []).forEach(function (f) {
      var raw = ctbFieldValue(f.name);
      if (String(raw) === String(ctb.snapshot[f.name])) return;  // unchanged
      changes[f.name] = f.type === "currency" ? (raw === "" ? null : Number(raw)) : raw;
    });
    // Required check (from live CRM metadata): the FORM value must be present.
    var missing = [];
    (ctb.spec || []).forEach(function (f) {
      if (ctb.required.indexOf(f.name) >= 0) {
        var v = ctbFieldValue(f.name);
        if (v === "" || v == null) missing.push(f.label);
      }
    });
    if (missing.length) {
      notice("ctbFormNotice", "Please complete: " + missing.join(", ") + ".", "error");
      return;
    }
    if (ctb.editing && !Object.keys(changes).length) { closeContribModal(); return; }
    ctb.saving = true; $("ctbSaveBtn").disabled = true;
    try {
      if (ctb.editing) {
        await api("/contributions/" + encodeURIComponent(ctb.editing.id),
          { method: "PUT", body: JSON.stringify({ changes: changes }) });
      } else {
        await api("/records/" + encodeURIComponent(currentDetail.id) + "/contributions",
          { method: "POST", body: JSON.stringify({ changes: changes }) });
      }
      closeContribModal();
      ctb.forId = null;              // force a refetch (summary must recompute)
      await renderContributions();
      notice("ctbNotice", "Contribution saved.", "success");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("ctbFormNotice", e.message, "error");
    } finally { ctb.saving = false; $("ctbSaveBtn").disabled = false; }
  }

  $("ctbSaveBtn").addEventListener("click", saveContribution);
  $("ctbCancelBtn").addEventListener("click", requestCloseContrib);
  $("ctbClose").addEventListener("click", requestCloseContrib);
  $("ctbBackdrop").addEventListener("click", requestCloseContrib);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !$("ctbModal").hidden) requestCloseContrib();
  });

  // --- Grants tab (the funder grant book — sponsor domain only) -------------
  // prds/grant-management-plan.md. The GRANT is the hub: contributions are its
  // payments and deliverables its obligations, siblings under it rather than a
  // chain. Phase 2 is manual measurement — "to date" is typed in; a deliverable
  // that names a measure will compute its own number later, and only
  // grtProgressCell() has to change when it does.
  //
  // Two gates, both server-side: the grants_enabled setting decides whether the
  // tab exists at all, and the load asks the CRM whether CGrant really exists
  // (res.available) so a flag switched on ahead of the CRM build explains
  // itself instead of erroring.
  var grt = {
    forId: null, rows: [], summary: null, parentName: "", available: true,
    editing: null,                                   // the grant being edited
    g: { spec: [], options: {}, required: [], fieldEls: {}, snapshot: {} },
    d: { spec: [], options: {}, required: [], fieldEls: {}, snapshot: {} },
    editingDeliv: null,                              // the deliverable being edited
    nameAuto: "", discardArmed: false, saving: false, savingDeliv: false,
  };

  function grtMoney(v, cur) {
    if (v == null || v === "") return "—";
    var n = Number(v);
    if (isNaN(n)) return String(v);
    try {
      return new Intl.NumberFormat("en-US", {
        style: "currency", currency: cur || (grt.summary && grt.summary.currency) || "USD",
        minimumFractionDigits: 0, maximumFractionDigits: n % 1 ? 2 : 0,
      }).format(n);
    } catch (e) { return "$" + n; }
  }

  function grtNum(v) {
    if (v == null || v === "") return "—";
    var n = Number(v);
    if (isNaN(n)) return String(v);
    return String(Math.round(n * 100) / 100);
  }

  // A CRM without the record types yet is asked again each time: they may be
  // there now.
  function readGrtFields() {
    return readOnce(grt, async function () {
      var f = await api("/grantfields");
      grt.available = f.available !== false;
      grt.g.spec = f.fields || []; grt.g.options = f.options || {}; grt.g.required = f.required || [];
      var d = f.deliverable || {};
      grt.d.spec = d.fields || []; grt.d.options = d.options || {}; grt.d.required = d.required || [];
    }, function () { return grt.g.spec.length > 0; });
  }

  async function renderGrants() {
    if (!currentDetail) return;
    if (grt.forId === currentDetail.id && grt.summary) { paintGrants(); return; }
    grt.forId = currentDetail.id;
    grt.rows = []; grt.summary = null; grt.parentName = currentDetail.name || "";
    hide($("grtNotice")); hide($("grtTiles")); hide($("grtRecency"));
    gridWait("grtTable"); hide($("grtUnavailable"));
    show($("grtLoading"));
    try {
      await readGrtFields();
      var res = await busyOver("grtTable", api("/records/" + encodeURIComponent(currentDetail.id) + "/grants"));
      grt.available = res.available !== false;
      grt.rows = res.records || [];
      grt.summary = res.summary || null;
      grt.parentName = res.parentName || currentDetail.name || "";
      paintGrants();
    } catch (e) {
      sayFailedRead("grtNotice", e);
    } finally { hide($("grtLoading")); }
  }

  function paintGrants() {
    // The CRM hasn't got the entities yet: say so, and hide every control that
    // would only produce a failing save. The Add button stays visible but
    // explains itself on click (buttons are never hidden for a missing
    // capability — a missing button reads as a bug).
    $("grtUnavailable").hidden = grt.available;
    if (!grt.available) {
      hide($("grtTiles")); hide($("grtRecency")); gridOff("grtTable");
      return;
    }
    paintGrtTiles();
    paintGrtRecency();
    paintGrtTable();
  }

  function paintGrtTiles() {
    var s = grt.summary, box = $("grtTiles"); box.innerHTML = "";
    if (!s) { hide(box); return; }
    box.appendChild(ctbTile(String(s.activeCount), "Active grants",
      s.totalCount !== s.activeCount ? s.totalCount + " in total" : ""));
    box.appendChild(ctbTile(grtMoney(s.awardedAmount), "Awarded", "live grants"));
    box.appendChild(ctbTile(
      s.deliverablesTotal ? s.deliverablesMet + " of " + s.deliverablesTotal : "—",
      "Deliverables met", s.deliverablesTotal ? "" : "none recorded"));
    box.appendChild(ctbTile(
      s.nextReportDue ? ctbDate(s.nextReportDue) : "—", "Next report due",
      s.overdueReports ? s.overdueReports + " overdue" : ""));
    show(box);
  }

  function paintGrtRecency() {
    var s = grt.summary, el = $("grtRecency");
    if (!s) { hide(el); return; }
    el.classList.remove("is-stale");
    if (!grt.rows.length) {
      el.textContent = "No grants recorded for this funder.";
    } else if (s.overdueReports) {
      el.textContent = s.overdueReports === 1
        ? "One grant report is past its due date."
        : s.overdueReports + " grant reports are past their due date.";
      el.classList.add("is-stale");
    } else if (s.nextReportDue) {
      el.textContent = "Next report due " + ctbDate(s.nextReportDue) + ".";
    } else {
      el.textContent = "No reporting dates recorded yet.";
    }
    show(el);
  }

  function grtSortVal(r, k) {
    if (k === "awardAmount") return r.awardAmount == null || r.awardAmount === "" ? "" : Number(r.awardAmount);
    if (k === "deliverables") return Number(r.deliverableCount) || 0;
    return r[k] == null ? "" : r[k];
  }

  function grtPeriodText(r) {
    if (!r.periodStart && !r.periodEnd) return "—";
    return ctbDate(r.periodStart) + " – " + ctbDate(r.periodEnd);
  }

  function paintGrtTable() {
    var list = grt.rows.slice(), tb = $("grtBody");
    tb.innerHTML = "";
    list = gridOrder("grtTable", list, grtSortVal);
    list.forEach(function (r) {
      var tr = document.createElement("tr");
      if (r.excluded) tr.className = "grt__row--excluded";
      else if (r.reportOverdue) tr.className = "grt__row--overdue";
      var nameCell = document.createElement("td");
      var link = document.createElement("button");
      link.type = "button"; link.className = "sx__link";
      link.textContent = r.name || "(untitled)";
      link.addEventListener("click", function () { openGrantEditor(r); });
      nameCell.appendChild(link);
      if (r.awardNumber) {
        var an = document.createElement("span");
        an.className = "grt__tag"; an.textContent = r.awardNumber;
        nameCell.appendChild(an);
      }
      tr.appendChild(nameCell);
      tr.appendChild(td(r.grantStatus || "—"));
      tr.appendChild(td(grtMoney(r.awardAmount, r.awardAmountCurrency)));
      tr.appendChild(td(grtPeriodText(r)));
      var due = document.createElement("td");
      due.textContent = r.reportDue ? ctbDate(r.reportDue) : "—";
      if (r.reportOverdue) {
        var tag = document.createElement("span");
        tag.className = "grt__tag grt__tag--overdue"; tag.textContent = "overdue";
        due.appendChild(tag);
      }
      tr.appendChild(due);
      var dl = document.createElement("td");
      dl.textContent = r.deliverableCount
        ? r.deliverablesMet + " of " + r.deliverableCount + " met" : "—";
      tr.appendChild(dl);
      var actions = document.createElement("td");
      var edit = document.createElement("button"); edit.type = "button";
      edit.className = "cbm-button cbm-button--secondary sx__sm"; edit.textContent = "Open";
      edit.addEventListener("click", function () { openGrantEditor(r); });
      actions.appendChild(edit); tr.appendChild(actions);
      tb.appendChild(tr);
    });
    gridDrawn("grtTable");
  }

  // --- shared field builder (grant + deliverable use the same one) ----------
  // ``ctx`` is grt.g or grt.d — spec, live CRM options, required list, and the
  // element/snapshot maps the save diffs against.
  function grtCtxValue(ctx, name) {
    var el = ctx.fieldEls[name];
    if (!el) return "";
    if (el._cbmRichText) return el._cbmRichText.getValue();
    if (el.type === "checkbox") return el.checked;
    return el.value;
  }

  function grtField(ctx, f, rec) {
    var value = rec ? rec[f.name] : null;
    var wrap = document.createElement("div");
    wrap.className = "ctb__field" + (f.big ? " ctb__field--big" : "");
    var label = document.createElement("label"); label.className = "ctb__label";
    label.textContent = f.label + (ctx.required.indexOf(f.name) >= 0 ? " *" : "");
    wrap.appendChild(label);
    var el;
    if (f.type === "enum") {
      el = document.createElement("select");
      var blank = document.createElement("option"); blank.value = ""; blank.textContent = "—";
      el.appendChild(blank);
      var opts = (ctx.options[f.name] || []).slice();
      // A stored value that drifted out of the live options keeps its place, so
      // a save can never silently drop what the CRM already holds.
      if (value && opts.indexOf(value) < 0) opts.push(value);
      opts.forEach(function (o) {
        var op = document.createElement("option"); op.value = o; op.textContent = o;
        el.appendChild(op);
      });
      el.value = value || "";
    } else if (f.type === "bool") {
      el = document.createElement("input"); el.type = "checkbox"; el.checked = !!value;
    } else if (f.type === "date") {
      el = document.createElement("input"); el.type = "date";
      el.value = value ? String(value).slice(0, 10) : "";
    } else if (f.type === "currency" || f.type === "float") {
      el = document.createElement("input"); el.type = "number";
      el.step = "0.01"; el.inputMode = "decimal";
      if (f.type === "currency") el.min = "0";
      el.value = value == null ? "" : value;
    } else if (f.type === "int") {
      el = document.createElement("input"); el.type = "number";
      el.step = "1"; el.inputMode = "numeric";
      el.value = value == null ? "" : value;
    } else if (f.type === "text") {
      el = document.createElement("textarea"); el.rows = 3; el.value = value || "";
    } else if (f.type === "wysiwyg") {
      el = window.CBMRichText && window.CBMRichText.create(value || "", { minHeight: 180 });
      if (!el) { el = document.createElement("textarea"); el.rows = 6; el.value = value || ""; }
    }
    if (!el) { el = document.createElement("input"); el.type = "text"; el.value = value || ""; }
    el.className = (el.className ? el.className + " " : "") + "ctb__input";
    ctx.fieldEls[f.name] = el;
    wrap.appendChild(el);
    if (el.type !== "checkbox") tieLabel(label, el, f.label);
    if (f.help) {
      var help = document.createElement("span");
      help.className = "sx__muted grt__bar-label"; help.textContent = f.help;
      wrap.appendChild(help);
    }
    return el.type === "checkbox" ? ctbCheckWrap(wrap, label, el) : wrap;
  }

  function grtBuildForm(ctx, form, rec) {
    form.innerHTML = "";
    ctx.fieldEls = {}; ctx.snapshot = {};
    var groups = [], byGroup = {};
    (ctx.spec || []).forEach(function (f) {
      if (!byGroup[f.group]) { byGroup[f.group] = []; groups.push(f.group); }
      byGroup[f.group].push(f);
    });
    groups.forEach(function (g) {
      var panel = document.createElement("fieldset"); panel.className = "ctb__group";
      var legend = document.createElement("legend"); legend.textContent = g;
      panel.appendChild(legend);
      var rows = [], byRow = {};
      byGroup[g].forEach(function (f) {
        var key = f.row || f.name;
        if (!byRow[key]) { byRow[key] = []; rows.push(key); }
        byRow[key].push(f);
      });
      rows.forEach(function (rk) {
        var line = document.createElement("div"); line.className = "ctb__line";
        byRow[rk].forEach(function (f) {
          var cell = grtField(ctx, f, rec);
          // The rating scale only means anything on a Rate deliverable; it is
          // hidden rather than removed, so its value is never lost on a save.
          if (f.ratingOnly) cell.dataset.ratingonly = "1";
          line.appendChild(cell);
        });
        panel.appendChild(line);
      });
      form.appendChild(panel);
    });
    (ctx.spec || []).forEach(function (f) {
      ctx.snapshot[f.name] = String(grtCtxValue(ctx, f.name));
    });
  }

  function grtChanges(ctx) {
    var changes = {};
    (ctx.spec || []).forEach(function (f) {
      var raw = grtCtxValue(ctx, f.name);
      if (String(raw) === String(ctx.snapshot[f.name])) return;      // unchanged
      if (f.type === "currency" || f.type === "float" || f.type === "int") {
        changes[f.name] = raw === "" ? null : Number(raw);
      } else {
        changes[f.name] = raw;
      }
    });
    return changes;
  }

  function grtMissing(ctx) {
    var missing = [];
    (ctx.spec || []).forEach(function (f) {
      if (ctx.required.indexOf(f.name) < 0) return;
      var v = grtCtxValue(ctx, f.name);
      if (v === "" || v == null) missing.push(f.label);
    });
    return missing;
  }

  // --- grant editor ---------------------------------------------------------
  function grtDefaultName() {
    var y = new Date().getFullYear();
    return y + " — " + (grt.parentName || "Funder") + " grant";
  }

  async function openGrantEditor(row) {
    if (!grt.available) {
      notice("grtNotice", "Grants aren’t built in this CRM yet — the Grant and " +
        "Grant Deliverable entities have to exist first.", "error");
      return;
    }
    hide($("grtFormNotice"));
    grt.discardArmed = false;
    grt.editingDeliv = null;
    var full = row;
    if (row) {
      try { full = await api("/grants/" + encodeURIComponent(row.id)); }
      catch (e) { notice("grtNotice", e.message, "error"); return; }
    }
    grt.editing = full || null;
    $("grtModalTitle").textContent = full ? (full.name || "Grant") : "New grant";
    $("grtCancelBtn").textContent = "Cancel";
    grtBuildForm(grt.g, $("grtForm"), full);
    if (!full) {
      var nameEl = grt.g.fieldEls.name;
      if (nameEl) {
        grt.nameAuto = grtDefaultName();
        nameEl.value = grt.nameAuto;
        grt.g.snapshot.name = "";   // the default title must reach the create
      }
    }
    paintDeliverables();
    show($("grtModal"));
  }

  function closeGrantModal() {
    hide($("grtModal"));
    grt.editing = null; grt.editingDeliv = null;
    grt.g.fieldEls = {}; grt.g.snapshot = {};
    grt.d.fieldEls = {}; grt.d.snapshot = {};
    hide($("grtDelivForm")); hide($("grtDelivActions"));
  }

  function grtDirty() {
    for (var name in grt.g.snapshot) {
      if (!grt.editing && name === "name" && grtCtxValue(grt.g, "name") === grt.nameAuto) continue;
      if (String(grtCtxValue(grt.g, name)) !== String(grt.g.snapshot[name])) return true;
    }
    return !$("grtDelivForm").hidden;   // an open deliverable form counts as work
  }

  function requestCloseGrant() {
    if (grtDirty() && !grt.discardArmed) {
      grt.discardArmed = true;
      $("grtCancelBtn").textContent = "Discard changes?";
      notice("grtFormNotice",
        "You have unsaved changes — Cancel again to discard them, or Save.", "error");
      return;
    }
    $("grtCancelBtn").textContent = "Cancel";
    closeGrantModal();
  }

  async function saveGrant() {
    if (grt.saving) return;
    hide($("grtFormNotice"));
    var missing = grtMissing(grt.g);
    if (missing.length) {
      notice("grtFormNotice", "Please complete: " + missing.join(", ") + ".", "error");
      return;
    }
    var changes = grtChanges(grt.g);
    if (grt.editing && !Object.keys(changes).length) { closeGrantModal(); return; }
    grt.saving = true; $("grtSaveBtn").disabled = true;
    try {
      var saved;
      if (grt.editing) {
        saved = await api("/grants/" + encodeURIComponent(grt.editing.id),
          { method: "PUT", body: JSON.stringify({ changes: changes }) });
      } else {
        saved = await api("/records/" + encodeURIComponent(currentDetail.id) + "/grants",
          { method: "POST", body: JSON.stringify({ changes: changes }) });
      }
      grt.forId = null;                     // force a refetch (tiles recompute)
      await renderGrants();
      // A brand-new grant stays open on its saved self, because the next thing
      // anyone wants is to add the deliverables it came with.
      var isNew = !grt.editing;
      grt.editing = saved;
      grt.discardArmed = false;
      $("grtModalTitle").textContent = saved.name || "Grant";
      $("grtCancelBtn").textContent = "Cancel";
      grtBuildForm(grt.g, $("grtForm"), saved);
      paintDeliverables();
      notice("grtFormNotice",
        isNew ? "Grant saved — add its deliverables below." : "Grant saved.", "success");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("grtFormNotice", e.message, "error");
    } finally { grt.saving = false; $("grtSaveBtn").disabled = false; }
  }

  // --- deliverables (inside the grant) --------------------------------------
  function grtProgressCell(d) {
    var cell = document.createElement("td");
    if (d.percent == null) { cell.textContent = "—"; return cell; }
    var bar = document.createElement("div"); bar.className = "grt__bar";
    var fill = document.createElement("div"); fill.className = "grt__bar-fill";
    if (d.status === "Met") fill.className += " is-met";
    else if (d.status === "Behind") fill.className += " is-behind";
    fill.style.width = Math.max(0, Math.min(100, d.percent)) + "%";
    bar.appendChild(fill);
    var lab = document.createElement("div"); lab.className = "grt__bar-label";
    lab.textContent = Math.round(d.percent) + "%";
    cell.appendChild(bar); cell.appendChild(lab);
    return cell;
  }

  function paintDeliverables() {
    var open = !!(grt.editing && grt.editing.id);
    $("grtDeliverables").hidden = !open;
    $("grtDelivLocked").hidden = open;
    if (!open) return;
    var list = (grt.editing.deliverables || []), tb = $("grtDelivBody");
    tb.innerHTML = "";
    list.forEach(function (d) {
      var tr = document.createElement("tr");
      var nameCell = document.createElement("td");
      var link = document.createElement("button");
      link.type = "button"; link.className = "sx__link";
      link.textContent = d.name || "(untitled)";
      link.addEventListener("click", function () { openDelivEditor(d); });
      nameCell.appendChild(link);
      tr.appendChild(nameCell);
      tr.appendChild(td(d.deliverableType || "—"));
      tr.appendChild(td(d.targetValue == null || d.targetValue === ""
        ? "—" : grtNum(d.targetValue) + (d.unit ? " " + d.unit : "")));
      tr.appendChild(td(grtNum(d.currentValue)));
      tr.appendChild(grtProgressCell(d));
      var st = document.createElement("td");
      st.textContent = d.status || "—";
      if (d.status === "Met") {
        var tag = document.createElement("span");
        tag.className = "grt__tag grt__tag--met"; tag.textContent = "met";
        st.appendChild(tag);
      }
      tr.appendChild(st);
      var actions = document.createElement("td");
      var edit = document.createElement("button"); edit.type = "button";
      edit.className = "cbm-button cbm-button--secondary sx__sm"; edit.textContent = "Edit";
      edit.addEventListener("click", function () { openDelivEditor(d); });
      actions.appendChild(edit); tr.appendChild(actions);
      tb.appendChild(tr);
    });
    gridDrawn("grtDelivTable");
  }

  function syncDelivRating() {
    var typeEl = grt.d.fieldEls.deliverableType;
    var on = typeEl && typeEl.value === "Rate";
    Array.prototype.forEach.call(
      $("grtDelivForm").querySelectorAll("[data-ratingonly]"),
      function (el) { el.hidden = !on; }
    );
  }

  function openDelivEditor(row) {
    hide($("grtFormNotice"));
    grt.editingDeliv = row || null;
    grtBuildForm(grt.d, $("grtDelivForm"), row);
    var typeEl = grt.d.fieldEls.deliverableType;
    if (typeEl) typeEl.addEventListener("change", syncDelivRating);
    syncDelivRating();
    show($("grtDelivForm")); show($("grtDelivActions"));
    $("grtDelivSaveBtn").textContent = row ? "Save deliverable" : "Add deliverable";
  }

  function closeDelivEditor() {
    hide($("grtFormNotice"));
    hide($("grtDelivForm")); hide($("grtDelivActions"));
    grt.editingDeliv = null; grt.d.fieldEls = {}; grt.d.snapshot = {};
  }

  async function saveDeliverable() {
    if (grt.savingDeliv) return;
    hide($("grtFormNotice"));
    if (!grt.editing || !grt.editing.id) {
      notice("grtFormNotice", "Save the grant first — a deliverable attaches to it.", "error");
      return;
    }
    var missing = grtMissing(grt.d);
    if (missing.length) {
      notice("grtFormNotice", "Please complete: " + missing.join(", ") + ".", "error");
      return;
    }
    var changes = grtChanges(grt.d);
    if (grt.editingDeliv && !Object.keys(changes).length) { closeDelivEditor(); return; }
    grt.savingDeliv = true; $("grtDelivSaveBtn").disabled = true;
    try {
      if (grt.editingDeliv) {
        await api("/deliverables/" + encodeURIComponent(grt.editingDeliv.id),
          { method: "PUT", body: JSON.stringify({ changes: changes }) });
      } else {
        await api("/grants/" + encodeURIComponent(grt.editing.id) + "/deliverables",
          { method: "POST", body: JSON.stringify({ changes: changes }) });
      }
      closeDelivEditor();
      // Re-read the grant (its deliverable rollup changed) and the grid behind
      // it (the Deliverables-met tile counts across every grant).
      grt.editing = await api("/grants/" + encodeURIComponent(grt.editing.id));
      paintDeliverables();
      grt.forId = null;
      await renderGrants();
      notice("grtFormNotice", "Deliverable saved.", "success");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("grtFormNotice", e.message, "error");
    } finally { grt.savingDeliv = false; $("grtDelivSaveBtn").disabled = false; }
  }

  $("grtAddBtn").addEventListener("click", async function () {
    if (await pressWaits(this, readGrtFields, "grtNotice")) openGrantEditor(null);
  });
  $("grtSaveBtn").addEventListener("click", saveGrant);
  $("grtCancelBtn").addEventListener("click", requestCloseGrant);
  $("grtClose").addEventListener("click", requestCloseGrant);
  $("grtBackdrop").addEventListener("click", requestCloseGrant);
  $("grtDelivAddBtn").addEventListener("click", function () { openDelivEditor(null); });
  $("grtDelivSaveBtn").addEventListener("click", saveDeliverable);
  $("grtDelivCancelBtn").addEventListener("click", closeDelivEditor);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !$("grtModal").hidden) requestCloseGrant();
  });

  // --- quick add: a new partner / funder ------------------------------------
  // The grid's "+ Add partner" / "+ Add funder" button. The form is built from
  // the server's create spec (/createfields) exactly like the contribution
  // editor is built from CONTRIBUTION_FIELDS — one spec, so a field added
  // server-side appears here with no frontend change. Present only when
  // config.createRecord is set (the domain owns the feature AND the deployment
  // has it enabled); otherwise the button stays absent.
  var qadd = {
    spec: null,        // [{name,label,type,section,group,row,required,default}]
    options: {},       // {field: [enum options]}
    managers: [],      // [{id,name}] for the manager picker
    defaultManagerId: null,
    fieldEls: {},
    nameAuto: "",      // the auto-filled record name, while still untouched
    loaded: false,
    saving: false,
    discardArmed: false,
  };

  function quickAddOn() { return !!(config && config.createRecord); }

  function initQuickAdd() {
    var btn = $("addRecordBtn");
    if (!btn || !quickAddOn()) return;
    btn.textContent = config.createRecord.label || "+ Add";
    show(btn);
  }

  function qaddValue(name) {
    var el = qadd.fieldEls[name];
    if (!el) return "";
    if (el._cbmRichText) return el._cbmRichText.getValue();
    if (el.type === "checkbox") return el.checked;
    return el.value;
  }

  async function openQuickAdd() {
    if (!quickAddOn()) return;
    qaddHideConfirm();
    hide($("qaddNotice"));
    qadd.discardArmed = false;
    $("qaddCancelBtn").textContent = "Cancel";
    $("qaddKind").textContent = config.parentLabel || "Record";
    $("qaddTitle").textContent = (config.createRecord && config.createRecord.title) || "Add";
    $("qaddForm").innerHTML = "";
    show($("qaddModal"));
    if (!qadd.loaded) {
      show($("qaddLoading"));
      try {
        var res = await api("/createfields");
        qadd.spec = res.fields || [];
        qadd.options = res.options || {};
        qadd.managers = res.managers || [];
        qadd.defaultManagerId = res.defaultManagerId || null;
        // The Company picker's options (v0.254.0): every company, read under
        // the org-wide key. Best-effort — without the list the form falls
        // back to the typed name and the name-and-website rule.
        try {
          var comp = await api("/createcompanies");
          qadd.companies = (comp && comp.companies) || [];
        } catch (e2) { qadd.companies = []; }
        qadd.loaded = true;
      } catch (e) {
        hide($("qaddLoading"));
        if (e.status === 401) { showLogin(); return; }
        notice("qaddNotice", e.message, "error");
        return;
      }
      hide($("qaddLoading"));
    }
    buildQuickAddForm();
  }

  function closeQuickAdd() {
    hide($("qaddModal"));
    qaddHideConfirm();
    qadd.companyCombo = null; qadd.companyNewBox = null;
    qadd.fieldEls = {};
    qadd.nameAuto = "";
    qadd.companyChoice = null;
    qadd.discardArmed = false;
  }

  function qaddDirty() {
    return (qadd.spec || []).some(function (f) {
      // The mirrored record name on an untouched form is a default, not input.
      if (f.name === "name" && String(qaddValue("name")) === qadd.nameAuto) return false;
      var v = qaddValue(f.name);
      if (f.type === "managerselect") return String(v || "") !== String(qadd.defaultManagerId || "");
      if (f["default"]) return String(v) !== String(f["default"]);
      return v !== "" && v != null && v !== false;
    });
  }

  function requestCloseQuickAdd() {
    if (qaddDirty() && !qadd.discardArmed) {
      qadd.discardArmed = true;
      $("qaddCancelBtn").textContent = "Discard this entry?";
      notice("qaddNotice", "You've typed something — Cancel again to discard it, or Create.", "error");
      return;
    }
    closeQuickAdd();
  }

  function buildQuickAddForm() {
    var form = $("qaddForm"); form.innerHTML = "";
    qadd.fieldEls = {};
    var groups = [], byGroup = {};
    (qadd.spec || []).forEach(function (f) {
      if (!byGroup[f.group]) { byGroup[f.group] = []; groups.push(f.group); }
      byGroup[f.group].push(f);
    });
    groups.forEach(function (g) {
      var panel = document.createElement("fieldset"); panel.className = "qadd__group";
      var legend = document.createElement("legend"); legend.textContent = g;
      panel.appendChild(legend);
      var rows = [], byRow = {};
      byGroup[g].forEach(function (f) {
        var key = f.row || f.name;
        if (!byRow[key]) { byRow[key] = []; rows.push(key); }
        byRow[key].push(f);
      });
      rows.forEach(function (rk) {
        var line = document.createElement("div"); line.className = "qadd__line";
        byRow[rk].forEach(function (f) { line.appendChild(qaddField(f)); });
        panel.appendChild(line);
      });
      form.appendChild(panel);
    });
    // The record name mirrors the company as it's typed, until the user edits
    // it — a partnership is usually named for the organization, but not always.
    var companyEl = qadd.fieldEls.company, nameEl = qadd.fieldEls.name;
    if (companyEl && nameEl) {
      companyEl.addEventListener("input", function () {
        if (nameEl.value === qadd.nameAuto) {
          qadd.nameAuto = companyEl.value;
          nameEl.value = qadd.nameAuto;
        }
      });
    }
    if (companyEl && !companyEl.hidden) companyEl.focus();
    else if (companyEl && companyEl.parentNode) {
      var picker = companyEl.parentNode.querySelector("input[role=combobox]");
      if (picker) picker.focus();
    }
  }

  function qaddField(f) {
    var wrap = document.createElement("div");
    wrap.className = "qadd__field" + (f.type === "wysiwyg" || f.type === "text" ? " qadd__field--wide" : "");
    var label = document.createElement("label"); label.className = "qadd__label";
    label.textContent = f.label + (f.required ? " *" : "");
    wrap.appendChild(label);
    var el;
    if (f.name === "company" && qadd.companies && qadd.companies.length) {
      // The Company picker (v0.254.0, Doug's request 2026-10-12): choose an
      // existing company and the add uses its id — no name match, no website
      // check. "+ New company…" reveals the typed-name box, which is the
      // original path (name match + the website rule). The typed box is the
      // field element, so qaddValue("company") stays the NEW company's name
      // and the chosen id rides separately as companyId.
      qadd.companyChoice = null;
      var newBox = document.createElement("input"); newBox.type = "text";
      newBox.placeholder = "New company name"; newBox.hidden = true;
      var combo = makeCombobox({
        placeholder: "Type to search companies…",
        onSelect: function (id, o) {
          if (id === "__new__") {
            qadd.companyChoice = null; newBox.hidden = false; newBox.focus();
            if (qadd.fieldEls.name && qadd.fieldEls.name.value === qadd.nameAuto) {
              qadd.nameAuto = ""; qadd.fieldEls.name.value = "";
            }
          } else {
            qadd.companyChoice = { id: id, name: o.name || o.label };
            newBox.hidden = true; newBox.value = "";
            // The record name mirrors the chosen company until the user edits it.
            if (qadd.fieldEls.name && qadd.fieldEls.name.value === qadd.nameAuto) {
              qadd.nameAuto = qadd.companyChoice.name; qadd.fieldEls.name.value = qadd.nameAuto;
            }
          }
        },
      });
      var opts = qadd.companies.map(function (a) {
        return { id: a.id, name: a.name, label: qaddCompanyLabel(a) };
      });
      opts.push({ id: "__new__", label: "+ New company…", muted: true });
      combo.setOptions(opts);
      combo.input.className += " qadd__input";
      wrap.appendChild(combo.el);
      qadd.companyCombo = combo; qadd.companyNewBox = newBox;
      el = newBox;
    } else if (f.type === "enum") {
      el = document.createElement("select");
      var blank = document.createElement("option"); blank.value = ""; blank.textContent = "—";
      el.appendChild(blank);
      (qadd.options[f.name] || []).forEach(function (o) {
        var op = document.createElement("option"); op.value = o; op.textContent = o;
        el.appendChild(op);
      });
      el.value = f["default"] || "";
    } else if (f.type === "managerselect") {
      el = document.createElement("select");
      var none = document.createElement("option"); none.value = ""; none.textContent = "— none —";
      el.appendChild(none);
      qadd.managers.forEach(function (m) {
        var op = document.createElement("option"); op.value = m.id; op.textContent = m.name;
        el.appendChild(op);
      });
      el.value = qadd.defaultManagerId || "";
      if (!qadd.managers.length) {
        // Never a hidden or disabled control — say why it's empty instead.
        label.textContent += " (no mentor profiles are readable by your login — set this on the Details tab)";
      }
    } else if (f.type === "text") {
      el = document.createElement("textarea"); el.rows = 3;
    } else if (f.type === "wysiwyg") {
      el = window.CBMRichText && window.CBMRichText.create("", { minHeight: 110 });
      if (!el) { el = document.createElement("textarea"); el.rows = 4; }
    }
    if (!el) { el = document.createElement("input"); el.type = "text"; }
    el.className = (el.className ? el.className + " " : "") + "qadd__input";
    qadd.fieldEls[f.name] = el;
    wrap.appendChild(el);
    // The Company box is the search; the box for a new company's name has
    // no label of its own on the screen, so it is named here.
    if (el === qadd.companyNewBox) {
      tieLabel(label, qadd.companyCombo.input, f.label);
      el.setAttribute("aria-label", "New company name");
    } else tieLabel(label, el, f.label);
    return wrap;
  }

  function qaddCompanyLabel(a) {
    var site = (a.website || "").replace(/^https?:\/\//i, "").replace(/^www\./i, "").replace(/\/$/, "");
    return a.name + (site ? " — " + site : "");
  }

  // What a typed-but-unpicked company name means. Pure, so a test can run it.
  // {kind:"none"} — nothing typed; {kind:"exact", company} — exactly one
  // company has that name (capitals and spacing ignored); {kind:"new", name,
  // near, several} — create it after confirming, offering the near matches
  // (the companies the search would have shown) instead. Two companies with
  // the same name are never guessed between: both are offered.
  function qaddCompanyIntent(typed, companies) {
    function norm(s) { return String(s || "").toLowerCase().replace(/\s+/g, " ").trim(); }
    var t = norm(typed);
    if (!t) return { kind: "none" };
    var exact = [], near = [];
    (companies || []).forEach(function (a) {
      var n = norm(a.name);
      if (!n) return;
      if (n === t) exact.push(a);
      else if (n.indexOf(t) !== -1 || (n.length >= 3 && t.indexOf(n) !== -1)) near.push(a);
    });
    if (exact.length === 1) return { kind: "exact", company: exact[0] };
    return {
      kind: "new", name: String(typed).replace(/\s+/g, " ").trim(),
      near: exact.concat(near).slice(0, 8), several: exact.length > 1,
    };
  }

  // Whether the record name should follow a company name corrected on the
  // confirmation: only when it still reads exactly as the misspelled name
  // (capitals and spacing ignored) and the name really changed. Pure.
  function qaddFollowsCorrection(recordName, typed, corrected) {
    function norm(s) { return String(s || "").toLowerCase().replace(/\s+/g, " ").trim(); }
    var r = norm(recordName), t = norm(typed);
    return !!r && r === t && norm(corrected) !== t;
  }

  // Use an existing company, exactly as picking it from the list would.
  function qaddUseCompany(a) {
    qadd.companyChoice = { id: a.id, name: a.name };
    if (qadd.companyCombo) qadd.companyCombo.setText(qaddCompanyLabel(a));
    if (qadd.companyNewBox) { qadd.companyNewBox.hidden = true; qadd.companyNewBox.value = ""; }
    qaddMirrorName(a.name);
  }

  // The record name follows the company until the user edits it.
  function qaddMirrorName(n) {
    var el = qadd.fieldEls.name;
    if (el && el.value === qadd.nameAuto) { qadd.nameAuto = n; el.value = n; }
  }

  function qaddHideConfirm() {
    var box = $("qaddConfirm");
    if (box) { hide(box); box.innerHTML = ""; }
    show($("qaddForm")); show($("qaddHint")); show($("qaddActions"));
  }

  // "Create it as a new company?" — shown in place of the form, with the
  // typed name editable so a typo can be fixed before anything is created.
  function qaddShowConfirm(intent) {
    var box = $("qaddConfirm"); box.innerHTML = "";
    hide($("qaddNotice")); hide($("qaddForm")); hide($("qaddHint")); hide($("qaddActions"));
    var title = document.createElement("p"); title.className = "qadd__confirm-title";
    title.textContent = intent.several
      ? "More than one company is named “" + intent.name + "”."
      : "“" + intent.name + "” isn't a company we know.";
    box.appendChild(title);
    var ask = document.createElement("p");
    ask.textContent = "Create it as a new company? Correct the name first if it's misspelled.";
    box.appendChild(ask);
    var label = document.createElement("label"); label.className = "qadd__label";
    label.textContent = "New company name";
    var input = document.createElement("input"); input.type = "text";
    input.className = "qadd__input"; input.value = intent.name;
    label.appendChild(input); box.appendChild(label);
    var msg = document.createElement("p"); msg.className = "sx__notice"; msg.hidden = true;
    box.appendChild(msg);
    if (intent.near && intent.near.length) {
      var or = document.createElement("p");
      or.textContent = "Or use a company we already have:";
      box.appendChild(or);
      var ul = document.createElement("ul"); ul.className = "qadd__confirm-near";
      intent.near.forEach(function (a) {
        var li = document.createElement("li");
        var b = document.createElement("button"); b.type = "button"; b.className = "sx__link";
        b.textContent = qaddCompanyLabel(a);
        b.addEventListener("click", function () {
          qaddUseCompany(a); qaddHideConfirm(); saveQuickAdd();
        });
        li.appendChild(b); ul.appendChild(li);
      });
      box.appendChild(ul);
    }
    var actions = document.createElement("div"); actions.className = "qadd__form-actions";
    var back = document.createElement("button"); back.type = "button";
    back.className = "cbm-button cbm-button--secondary"; back.textContent = "Back";
    back.addEventListener("click", function () {
      qaddHideConfirm();
      if (qadd.companyCombo) qadd.companyCombo.input.focus();
    });
    var go = document.createElement("button"); go.type = "button"; go.className = "cbm-button";
    go.textContent = "Create company and " + String(config.parentLabel || "record").toLowerCase();
    go.addEventListener("click", function () {
      var n = input.value.replace(/\s+/g, " ").trim();
      if (!n) { msg.className = "sx__notice is-error"; msg.textContent = "Type the company's name, or choose Back."; show(msg); input.focus(); return; }
      // A record name still holding exactly the misspelled company name
      // follows the correction, even if it was typed (Doug's ruling 10-30-26).
      if (qaddFollowsCorrection(qaddValue("name"), intent.name, n)) qadd.nameAuto = qaddValue("name");
      // A corrected name that now matches one known company uses it — never a duplicate.
      var again = qaddCompanyIntent(n, qadd.companies);
      if (again.kind === "exact") qaddUseCompany(again.company);
      else {
        qadd.companyChoice = null;
        qadd.companyNewBox.value = n; qadd.companyNewBox.hidden = false;
        qadd.companyCombo.setText("+ New company…");
        qaddMirrorName(n);
      }
      qaddHideConfirm(); saveQuickAdd();
    });
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); go.click(); }
    });
    actions.appendChild(back); actions.appendChild(go); box.appendChild(actions);
    show(box); input.focus(); input.select();
  }

  async function saveQuickAdd() {
    if (qadd.saving || !qadd.spec) return;
    hide($("qaddNotice"));
    var changes = {}, missing = [];
    var chosen = qadd.companyChoice && qadd.companyChoice.id ? qadd.companyChoice : null;
    // A name typed in the company search box but never picked (Doug's
    // ruling 10-30-26, option C): one exact match is used as if picked;
    // anything else asks "create it as a new company?" before saving.
    var pending = null;
    if (!chosen && qadd.companyCombo && qadd.companyNewBox && qadd.companyNewBox.hidden) {
      var intent = qaddCompanyIntent(qadd.companyCombo.input.value, qadd.companies);
      if (intent.kind === "exact") { qaddUseCompany(intent.company); chosen = qadd.companyChoice; }
      else if (intent.kind === "new") pending = intent;
    }
    (qadd.spec || []).forEach(function (f) {
      var v = qaddValue(f.name);
      if (f.name === "company" && (chosen || pending)) return;  // the picker answered it
      // An empty record name is filled from the company the user confirms.
      if (f.name === "name" && pending && (v === "" || v == null)) return;
      if (f.required && (v === "" || v == null)) {
        missing.push(f.name === "company" && qadd.companies && qadd.companies.length
          ? "Company (pick one, or choose \"+ New company…\" and type its name)" : f.label);
      }
      if (v !== "" && v != null && v !== false) changes[f.name] = v;
    });
    if (chosen) changes.companyId = chosen.id;
    if (missing.length) {
      notice("qaddNotice", "Please complete: " + missing.join(", ") + ".", "error");
      return;
    }
    if (pending) { qaddShowConfirm(pending); return; }
    qadd.saving = true; $("qaddSaveBtn").disabled = true;
    try {
      var res = await api("/records", { method: "POST", body: JSON.stringify({ changes: changes }) });
      closeQuickAdd();
      await loadRecords();
      quickAddCreatedNotice(res);
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("qaddNotice", e.message, "error");
    } finally { qadd.saving = false; $("qaddSaveBtn").disabled = false; }
  }

  function quickAddCreatedNotice(res) {
    // Says what was CREATED versus REUSED — a staffer typing a company CBM
    // already knows should see that it was matched, not silently deduped.
    var parts = [(config.parentLabel || "Record") + " " + (res.name || "") + " created."];
    if (res.contactId) {
      parts.push(res.contactInheritedFrom
        ? "Primary contact copied from the company's " + String(res.contactInheritedFrom).toLowerCase() + " record."
        : (res.contactCreated ? "New contact added." : "Matched the existing contact."));
    }
    if (!res.accountCreated) parts.push("Linked to the existing company.");
    if (res.contactId && !res.contactLinked) {
      parts.push("The contact couldn't be added to the Contacts list — add it on the Details tab.");
    }
    notice("listNotice", parts.join(" "), "success");
    var n = $("listNotice");
    var open = document.createElement("a");
    open.className = "sx__link"; open.style.marginLeft = "8px";
    open.href = "/" + SLUG + "/record/" + encodeURIComponent(res.id);
    open.textContent = "Open it →";
    open.addEventListener("click", function (ev) {
      if (ev.defaultPrevented || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
      ev.preventDefault();
      window.open(open.href, "cbm-rec-" + SLUG + "-" + res.id);
    });
    n.appendChild(open);
  }

  if ($("addRecordBtn")) $("addRecordBtn").addEventListener("click", function () { openQuickAdd(); });
  $("qaddSaveBtn").addEventListener("click", saveQuickAdd);
  $("qaddCancelBtn").addEventListener("click", requestCloseQuickAdd);
  $("qaddClose").addEventListener("click", requestCloseQuickAdd);
  $("qaddBackdrop").addEventListener("click", requestCloseQuickAdd);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !$("qaddModal").hidden) requestCloseQuickAdd();
  });

  // --- read-only session view (with prev/next through the record's sessions) ---
  function openSessionView(sessionId) {
    currentViewSessions = (currentDetail && currentDetail.sessions) || [];
    currentViewIndex = -1;
    for (var i = 0; i < currentViewSessions.length; i++) {
      if (currentViewSessions[i].id === sessionId) { currentViewIndex = i; break; }
    }
    if (currentViewIndex < 0) {  // not in the list (shouldn't happen) — view it alone
      currentViewSessions = [{ id: sessionId }]; currentViewIndex = 0;
    }
    showSessionView();
    loadSessionView();
  }

  // The two arrows are never disabled (UI-8, #133, Doug 12-17-26): at the
  // end of the list a press says why it cannot move. Null means it can.
  function viewStepWords(index, count, delta) {
    var i = index + delta;
    if (delta < 0 && i < 0) return "This is the first session.";
    if (delta > 0 && i >= count) return "This is the last session.";
    return null;
  }

  function sayViewStep(words) {
    if (window.CBMDialog) {
      window.CBMDialog.message({ title: words.indexOf("first") >= 0 ? "No earlier session" : "No later session", text: words });
      return;
    }
    notice("viewNotice", words, "warn");
  }

  function stepSessionView(delta) {
    var words = viewStepWords(currentViewIndex, currentViewSessions.length, delta);
    if (words) { sayViewStep(words); return; }
    currentViewIndex += delta; loadSessionView();
  }

  // The arrows stay live while a session loads: a later press wins, and a
  // slower earlier answer is dropped rather than drawn over it.
  var viewLoadSeq = 0;
  async function loadSessionView() {
    var row = currentViewSessions[currentViewIndex];
    var seq = ++viewLoadSeq;
    hide($("viewNotice"));
    $("viewPos").textContent = currentViewSessions.length ? (currentViewIndex + 1) + " of " + currentViewSessions.length : "";
    try {
      var s = await api("/sessions/" + encodeURIComponent(row.id));
      if (seq !== viewLoadSeq) return;
      renderSessionView(s);
    } catch (e) {
      if (seq !== viewLoadSeq) return;
      if (e.status === 401) { showLogin(); return; }
      notice("viewNotice", e.message, "error");
    }
  }

  // Session detail View (Display Standard §12, extended 2026-07-12 per Doug's
  // session-details rulings): summary header card (tinted band per §4 — now
  // carrying the TIME RANGE, so no Duration row; a video link renders as the
  // band's Join button, not a grid row) → key-value grid (each fact exactly
  // once) → ATTENDEE GRID (name/role/company/email/phone/status, contact &
  // company peeks, copy tools) → Session notes → Action items callout →
  // Transcript zone (§12.5 feature-gated: rendered only when the CRM field
  // exists; scrolls in its own allotment with find-in-transcript).
  function renderSessionView(s) {
    var scls = statusClass(s.status);
    var future = isFutureSession(s);
    // §12.1 nav row — the position only; the arrows are never disabled (#133).
    $("viewPos").textContent = currentViewSessions.length ? (currentViewIndex + 1) + " of " + currentViewSessions.length : "";

    var body = $("viewBody"); body.innerHTML = "";

    // === §12.2 Summary header card ===
    var hcard = document.createElement("div"); hcard.className = "sx__vcard";
    var band = document.createElement("div");
    band.className = "sx__vband " + (isTodaySession(s) ? "is-today" : future ? "is-future" : "is-past");
    // Band line 1, three zones: date range (left) · STATUS (center, large —
    // it's the key value, Doug's 2026-07-12 ruling) · the join action (right).
    // The type chip only appears when it differs from the domain default —
    // "Client Session" on every mentor session says nothing.
    var l1 = document.createElement("div"); l1.className = "sx__vband-1";
    var left = document.createElement("span"); left.className = "sx__vband-side";
    var date = document.createElement("span"); date.className = "sx__vband-date";
    date.textContent = fmtSessionRange(s);
    date.title = (s.dateStart || "") + (s.dateEnd ? " → " + s.dateEnd : "");  // ISO in tooltip
    left.appendChild(date);
    if (s.sessionType && s.sessionType !== (config && config.defaultSessionType)) {
      left.appendChild(vChip("type", s.sessionType));
    }
    l1.appendChild(left);
    if (s.status) {
      var statusChip = vChip("status", s.status, scls);
      statusChip.className += " sx__vband-status";
      l1.appendChild(statusChip);
    }
    var right = document.createElement("span"); right.className = "sx__vband-side sx__vband-right";
    if (s.videoMeetingLink) {
      var join = document.createElement("a");
      join.className = "cbm-button sx__vjoin";
      join.href = externalHref(s.videoMeetingLink);
      join.target = "_blank"; join.rel = "noopener";
      join.textContent = future ? "Start Session" : "Open Meeting Link";
      right.appendChild(join);
    }
    l1.appendChild(right);
    band.appendChild(l1);
    var l2 = document.createElement("div"); l2.className = "sx__vband-2";
    var custom = customSessionTitle(s.name);  // auto-generated titles never shown
    if (custom) { var ct = document.createElement("span"); ct.className = "sx__vband-title"; ct.textContent = custom; l2.appendChild(ct); }
    var eng = document.createElement("span"); eng.textContent = engagementLine(); l2.appendChild(eng);
    band.appendChild(l2);
    hcard.appendChild(band);

    var grid = document.createElement("div"); grid.className = "sx__vgrid";
    addKV(grid, "Meeting type", s.meetingType, "multiEnum");
    addKV(grid, "Location", locationValue(s), "text");
    addKV(grid, "Meeting link", (s.videoMeetingLink || "").trim(), "copylink");
    // The permanent transcript/recording link — Google Doc (Meet) or Fathom
    // share URL (feature-gated: the value only rides the payload once the CRM
    // has transcriptDocUrl and the worker filled it).
    addKV(grid, "Transcript / recording link", (s.transcriptDocUrl || "").trim(), "copylink");
    addKV(grid, "Next session", s.nextSessionDateTime, "datetime");
    if (grid.children.length) hcard.appendChild(grid);   // no empty box (a cancel clears a Meet link)
    body.appendChild(hcard);

    // === Attendee grid (Doug's 2026-07-12 ruling; §12.4 keeps the No Show
    // vocabulary — who was EXPECTED). One grid, all invitees.
    body.appendChild(renderViewAttendees(s, scls));
    // === The Invitation section (#140): only where invitations are present.
    var invZone = invSection(s);
    if (invZone) body.appendChild(invZone);

    // === §12.3.1 Session notes (full-width reading block; no clamp) ===
    // The /sessions/{id} payload carries the raw CRM name ``sessionNotes``
    // (only the Overview feed maps it to ``notes``) — reading ``s.notes`` here
    // meant the view never showed notes. ``notes`` stays as a fallback.
    var notesVal = s.sessionNotes != null ? s.sessionNotes : s.notes;
    var notesZone = vZone("SESSION NOTES");
    if (notesVal && String(notesVal).trim() !== "") {
      var nb = document.createElement("div"); nb.className = "sx__vzone-body"; nb.innerHTML = sanitizeHtml(String(notesVal));
      notesZone.appendChild(nb);
    } else {
      var copy = emptyNoteCopy(scls);  // scheduled/completed get copy; cancelled/noshow get none
      if (copy) { var em = document.createElement("p"); em.className = "sx__vzone-empty"; em.textContent = copy; notesZone.appendChild(em); }
    }
    body.appendChild(notesZone);

    // === §12.3.2 Action items / next steps (gold callout; only if present) ===
    if (s.nextSteps && String(s.nextSteps).trim() !== "") {
      var cal = document.createElement("div"); cal.className = "sx__vcallout";
      var cl = document.createElement("div"); cl.className = "sx__vcallout-l"; cl.textContent = "ACTION ITEMS / NEXT STEPS";
      var cb = document.createElement("div"); cb.className = "sx__vcallout-b"; cb.innerHTML = sanitizeHtml(String(s.nextSteps));
      cal.appendChild(cl); cal.appendChild(cb); body.appendChild(cal);
    }

    // === AI Summary (Fathom note taker — feature-gated on the CRM field;
    // unlike the transcript zone, an empty value renders nothing: the summary
    // is optional AI output, not a capability to educate about).
    var az = renderViewAiSummary(s);
    if (az) body.appendChild(az);

    // === §12.3.3 Transcript (§12.5 feature-gated — nothing renders until the
    // CRM field exists; the zone then explains an empty transcript instead of
    // silently omitting the capability).
    var tz = renderViewTranscript(s, scls);
    if (tz) body.appendChild(tz);
  }

  function renderViewAiSummary(s) {
    if (!s.aiSummaryFieldExists) return null;
    var text = s.sessionAiSummary;
    if (!text || !String(text).trim()) return null;
    var zone = vZone("AI SUMMARY");
    var bodyEl = document.createElement("div"); bodyEl.className = "sx__vzone-body";
    bodyEl.innerHTML = sanitizeHtml(String(text));
    zone.appendChild(bodyEl);
    return zone;
  }

  // The band's one time statement (each fact exactly once — no Duration row):
  // "Wednesday, July 9 — 2:00 PM–3:00 PM" when the end is known.
  function fmtSessionRange(s) {
    var base = fmtSessionDate(s.dateStart);
    if (base === "—") return base;
    var secs = sessionDurationSeconds(s);
    var start = parseNaive(s.dateStart);
    if (!secs || !start) return base;
    var end = new Date(start.getTime() + secs * 1000);
    return base + "–" + end.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  }

  // Per-person invited/attended state is not modeled (a planned CRM ruling);
  // the whole grid derives one honest status from the session itself.
  function attendeeStatusLabel(scls) {
    if (scls === "completed") return "Attended";
    if (scls === "noshow") return "Expected";
    if (scls === "cancelled") return "Cancelled";   // #140: never "Invited" once cancelled
    return "Invited";
  }

  // Role from the open record's own lists: a related contact is a Client
  // contact; a co-mentor's contact is CBM; anything else is just a Contact.
  function attendeeRole(id) {
    var d = currentDetail || {};
    var list = d.contacts || [];
    for (var i = 0; i < list.length; i++) { if (list[i].id === id) return "Client"; }
    var cm = d.coMentors || [];
    for (var j = 0; j < cm.length; j++) { if (cm[j].contactId === id) return "{{abbr}}"; }
    return "Contact";
  }

  function renderViewAttendees(s, scls) {
    var zone = vZone(scls === "noshow" ? "EXPECTED ATTENDEES" : "ATTENDEES");
    var rows = s.attendeeDetails || [];
    if (!rows.length && (s.attendeeNames || []).length) {
      // Older payload shape (names only) — the grid still renders honestly.
      rows = s.attendeeNames.map(function (n) { return { name: n }; });
    }
    if (!rows.length) {
      var em = document.createElement("p"); em.className = "sx__vzone-empty";
      em.textContent = "No attendees are on this session yet — add them in Edit.";
      zone.appendChild(em); return zone;
    }
    var label = zone.querySelector(".sx__vzone-l");
    var tools = document.createElement("span"); tools.className = "sx__att-tools";
    tools.appendChild(copyTool("⧉ Copy grid", function () { return attendeeTsv(rows, scls); }));
    tools.appendChild(copyTool("⧉ Copy emails", function () {
      return rows.map(function (r) { return r.email; }).filter(Boolean).join(", ");
    }));
    label.appendChild(tools);

    var table = document.createElement("table"); table.className = "sx__table sx__attgrid";
    var thead = document.createElement("thead");
    var hr = document.createElement("tr");
    ["Name", "Role", "Company", "Email", "Phone", "Status"].forEach(function (h) {
      var th = document.createElement("th"); th.scope = "col"; th.textContent = h; hr.appendChild(th);
    });
    thead.appendChild(hr); table.appendChild(thead);
    var tbody = document.createElement("tbody");
    var status = attendeeStatusLabel(scls);
    rows.forEach(function (r) {
      var tr = document.createElement("tr");
      var nameCell = document.createElement("td");
      if (r.id) {
        var nb = document.createElement("button"); nb.type = "button"; nb.className = "sx__link";
        nb.textContent = r.name || "(unnamed)";
        nb.addEventListener("click", function () { openPeek("Contact", r.id, r.name || ""); });
        nameCell.appendChild(nb);
      } else { nameCell.textContent = r.name || "(unnamed)"; }
      tr.appendChild(nameCell);
      tr.appendChild(td(r.id ? attendeeRole(r.id) : "—"));
      var compCell = document.createElement("td");
      if (r.companyId) {
        var cb = document.createElement("button"); cb.type = "button"; cb.className = "sx__link";
        cb.textContent = r.companyName || "Company";
        cb.addEventListener("click", function () { openPeek("Account", r.companyId, r.companyName || ""); });
        compCell.appendChild(cb);
      } else { compCell.textContent = r.companyName || "—"; }
      tr.appendChild(compCell);
      tr.appendChild(emailCopyCell(r.email));
      tr.appendChild(copyableCell(r.phone, "phone"));
      var st = document.createElement("td");
      var chip = document.createElement("span"); chip.className = "sx__chip"; chip.textContent = status;
      st.appendChild(chip); tr.appendChild(st);
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    // The grid's columns don't wrap (emails/phones must stay whole lines), so
    // on a narrow window the TABLE scrolls inside the card — never the page.
    var wrap = document.createElement("div"); wrap.className = "sx__attwrap";
    wrap.appendChild(table);
    gridFresh(table, "attendees", "attendee|attendees");
    zone.appendChild(wrap);
    return zone;
  }

  // A clickable link followed by a copy-to-clipboard button — so a meeting URL
  // can be opened OR copied (e.g. to paste into an email or agenda).
  function linkWithCopy(url) {
    var span = document.createElement("span"); span.className = "sx__linkcopy";
    var a = document.createElement("a");
    a.href = externalHref(url); a.target = "_blank"; a.rel = "noopener";
    a.textContent = url.replace(/^https?:\/\//, ""); a.title = url;
    span.appendChild(a);
    var b = document.createElement("button"); b.type = "button"; b.className = "sx__copycell";
    b.title = "Copy meeting link"; b.setAttribute("aria-label", "Copy meeting link"); b.textContent = "⧉";
    b.addEventListener("click", function () { copyToClipboard(url, b); });
    span.appendChild(b);
    return span;
  }

  // Attendee-grid email: compose-on-click address + the copy button.
  function emailCopyCell(email) {
    var cell = document.createElement("td");
    if (!email) { cell.textContent = "—"; return cell; }
    cell.appendChild(emailComposeLink(email));
    cell.appendChild(document.createTextNode(" "));
    var b = document.createElement("button"); b.type = "button"; b.className = "sx__copycell";
    b.title = "Copy email"; b.setAttribute("aria-label", "Copy email"); b.textContent = "⧉";
    b.addEventListener("click", function () { copyToClipboard(email, b); });
    cell.appendChild(b);
    return cell;
  }

  function copyableCell(value, what) {
    var cell = document.createElement("td");
    if (!value) { cell.textContent = "—"; return cell; }
    // A phone reads (216) 555-0188 (UI-32); the copy keeps the same form.
    if (what === "phone" && uiOn()) value = fmtPhone(value);
    cell.appendChild(document.createTextNode(value + " "));
    var b = document.createElement("button"); b.type = "button"; b.className = "sx__copycell";
    b.title = "Copy " + what; b.setAttribute("aria-label", "Copy " + what); b.textContent = "⧉";
    b.addEventListener("click", function () { copyToClipboard(value, b); });
    cell.appendChild(b);
    return cell;
  }

  function copyTool(labelText, getText) {
    var b = document.createElement("button"); b.type = "button"; b.className = "sx__copybtn";
    b.textContent = labelText;
    b.addEventListener("click", function () { copyToClipboard(getText(), b); });
    return b;
  }

  function copyToClipboard(text, btn) {
    if (!text) return;
    navigator.clipboard.writeText(text).then(function () {
      var old = btn.textContent;
      btn.textContent = "✓ Copied"; btn.disabled = true;
      setTimeout(function () { btn.textContent = old; btn.disabled = false; }, 1500);
    }).catch(function () {
      notice("viewNotice", "Copy failed — the browser blocked clipboard access.", "error");
    });
  }

  // Tab-separated with headers so a paste lands in Excel/Sheets as columns.
  function attendeeTsv(rows, scls) {
    var status = attendeeStatusLabel(scls);
    var lines = ["Name\tRole\tCompany\tEmail\tPhone\tStatus"];
    rows.forEach(function (r) {
      lines.push([
        r.name || "", r.id ? attendeeRole(r.id) : "", r.companyName || "",
        r.email || "", r.phone || "", status,
      ].map(CBMCsv.text).join("\t"));
    });
    return lines.join("\n");
  }

  function renderViewTranscript(s, scls) {
    if (!s.transcriptFieldExists) return null;  // §12.5: no stub until the CRM field lands
    var text = s.sessionTranscription;
    if (!text || !String(text).trim()) {
      if (scls === "cancelled" || scls === "noshow") return null;  // §12.4: omit, never empty boxes
      var zone0 = vZone("TRANSCRIPT");
      var em = document.createElement("p"); em.className = "sx__vzone-empty";
      em.textContent = "No transcript is attached. Automatic transcription isn't connected yet — paste the meeting transcript into the Transcript box in Edit.";
      zone0.appendChild(em); return zone0;
    }
    var zone = vZone("TRANSCRIPT");
    // The transcript is the session's longest text: it scrolls within its own
    // allotment, so the browser's Ctrl+F can't see the clipped part — the zone
    // carries its own find with an honest match count.
    var label = zone.querySelector(".sx__vzone-l");
    var find = document.createElement("input");
    find.type = "search"; find.className = "sx__tfind";
    find.placeholder = "Find in transcript…"; find.setAttribute("aria-label", "Find in transcript");
    var count = document.createElement("span"); count.className = "sx__tcount";
    label.appendChild(find); label.appendChild(count);
    var bodyEl = document.createElement("div"); bodyEl.className = "sx__vzone-body sx__transcript";
    bodyEl.innerHTML = sanitizeHtml(String(text));
    var base = bodyEl.innerHTML;
    find.addEventListener("input", function () {
      bodyEl.innerHTML = base;
      var needle = find.value.trim();
      if (!needle) { count.textContent = ""; return; }
      var n = markMatches(bodyEl, needle);
      count.textContent = n + (n === 1 ? " match" : " matches");
      var first = bodyEl.querySelector("mark");
      if (first && first.scrollIntoView) first.scrollIntoView({ block: "nearest" });
    });
    zone.appendChild(bodyEl);
    return zone;
  }

  // Wrap every case-insensitive match in <mark>, walking TEXT nodes only —
  // never a regex over serialized HTML (attribute text must not match).
  function markMatches(root, needle) {
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    var nodes = []; var nd;
    while ((nd = walker.nextNode())) nodes.push(nd);
    var lower = needle.toLowerCase(); var total = 0;
    nodes.forEach(function (node) {
      var text = node.nodeValue; var hay = text.toLowerCase();
      var idx = hay.indexOf(lower);
      if (idx < 0) return;
      var frag = document.createDocumentFragment(); var pos = 0;
      while (idx >= 0) {
        frag.appendChild(document.createTextNode(text.slice(pos, idx)));
        var m = document.createElement("mark"); m.textContent = text.slice(idx, idx + needle.length);
        frag.appendChild(m); total++;
        pos = idx + needle.length; idx = hay.indexOf(lower, pos);
      }
      frag.appendChild(document.createTextNode(text.slice(pos)));
      node.parentNode.replaceChild(frag, node);
    });
    return total;
  }

  // Reuse the summary card's chip classes/tokens (no new colors).
  function vChip(kind, text, cls) {
    var c = document.createElement("span");
    c.className = kind === "status" ? "sx__chip-status sx__chip-" + (cls || statusClass(text)) : "sx__chip-type";
    c.textContent = text; return c;
  }
  function vZone(label) {
    var z = document.createElement("div"); z.className = "sx__vzone";
    var l = document.createElement("div"); l.className = "sx__vzone-l"; l.textContent = label; z.appendChild(l); return z;
  }
  // "{parent} — {primary contact} {parentLabel}" (e.g. "Agape W8 Loss — James Koran engagement").
  function engagementLine() {
    var d = currentDetail; if (!d) return "";
    var pieces = [];
    if (d.name) pieces.push(d.name);
    var pc = viewPrimaryContactName(); if (pc) pieces.push(pc);
    var line = pieces.join(" — ");
    var label = (d.parentLabel || "").toLowerCase();
    return label ? (line + " " + label).trim() : line;
  }
  function viewPrimaryContactName() {
    var d = currentDetail; if (!d) return null;
    var list = d.contacts || [];
    for (var i = 0; i < list.length; i++) { if (list[i].id === d.primaryContactId) return list[i].name; }
    return null;
  }
  function locationValue(s) {
    return [s.meetingLocationType, s.locationDetails].filter(function (x) { return x && String(x).trim(); }).join(" — ");
  }
  // A key-value grid cell; empty values are omitted entirely (no empty boxes).
  function addKV(grid, label, value, type, span) {
    if (value == null || value === "" || (Array.isArray(value) && !value.length)) return;
    var cell = document.createElement("div"); cell.className = "sx__vkv" + (span ? " sx__vkv--span" : "");
    var l = document.createElement("div"); l.className = "sx__vkv-l"; l.textContent = label;
    var v = document.createElement("div"); v.className = "sx__vkv-v";
    if ((type === "multiEnum" || type === "chips") && Array.isArray(value)) {
      value.forEach(function (o) { var c = document.createElement("span"); c.className = "sx__chip"; c.textContent = o; v.appendChild(c); });
    } else if (type === "datetime") { v.textContent = fmtSessionDate(value); v.title = value || ""; }
    else if (type === "link") {
      var a = document.createElement("a"); a.href = externalHref(value); a.target = "_blank"; a.rel = "noopener"; a.textContent = value; v.appendChild(a);
    } else if (type === "copylink") {
      v.appendChild(linkWithCopy(String(value)));
    } else { v.textContent = String(value); }
    cell.appendChild(l); cell.appendChild(v); grid.appendChild(cell);
  }

  // Default title shown pre-filled for a NEW session so the user sees what will
  // be stored if they don't change it: "YYYY-MM-DD - <parent name>". The user can
  // edit it; on create the app always sends the name (see saveSession), and the
  // CRM name formula is set to keep any value already present.
  function defaultSessionName() {
    var d = new Date();
    function p(n) { return (n < 10 ? "0" : "") + n; }
    var date = d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate());
    var parent = (currentDetail && currentDetail.name) || "";
    return parent ? date + " - " + parent : date;
  }

  // --- session editor ---
  // A fresh idempotency key for one new-session editor (every save attempt of
  // that editor carries it, so the server can tell a retry from a new session).
  function newCreateToken() {
    if (window.crypto && window.crypto.randomUUID) return window.crypto.randomUUID();
    return "t-" + Date.now() + "-" + Math.random().toString(36).slice(2, 10);
  }

  // --- a session made from an entry in the member's own Google Calendar ---
  // (#178, prds/178-calendar-meetings-without-a-session-plan.md, ruling CW3.)
  // The address ?tab=sessions&fromCalendar=<entry id> opens a new session
  // filled in from the entry and saves it tied to that entry: Google is asked
  // to change nothing and to send nothing. While CALENDAR_REMINDERS is off the
  // server answers 404 and the page opens on the Sessions tab, as before.
  var calendarEntry = null;   // the entry the open new-session form is tied to
  var ENTRY_HELP = "This session uses the entry already in your Google Calendar. Saving it sends nothing.";

  function openFromCalendar() {
    if (!RECORD_ID) return;
    var q = new URLSearchParams(location.search);
    var id = q.get("fromCalendar");
    if (!id) return;
    // Used once: a save draws the record again, and must not open it afresh.
    q.delete("fromCalendar");
    var s = q.toString();
    try { history.replaceState(history.state, "", location.pathname + (s ? "?" + s : "") + location.hash); } catch (e) {}
    busyOver($("detailView"), api("/records/" + encodeURIComponent(currentDetail.id) + "/calendarentry/" + encodeURIComponent(id)))
      .then(function (entry) { return openEditor(null, entry); }, function (e) {
        if (e.status === 401) { showLogin(); return; }
        if (e.status === 404) return;   // switched off
        var why = e.detail && e.detail.calendarEntry;
        if (!why) { notice("detailNotice", e.message, "error"); return; }
        entryNotOpened(e.detail.message, why === "tied");
      });
  }

  // The entry could not be used: why, and the way on. A meeting that already
  // has a session is offered no second one.
  function entryNotOpened(text, tied) {
    if (tied) {
      if (window.CBMDialog) CBMDialog.message({ title: "This meeting has a session", text: text + " Look for it in the list of sessions." });
      else notice("detailNotice", text + " Look for it in the list of sessions.", "warn");
      return;
    }
    var title = "This meeting could not be used";
    var say = text + " You can add an ordinary session instead.", label = "Add an ordinary session";
    if (window.CBMDialog) {
      CBMDialog.open({ title: title, body: say, size: "compact", close: "Cancel", opener: $("newSessionBtn"),
        actions: [{ label: label, main: true, run: function (h) { h.close(); openEditor(null); return false; } }] });
    } else openConfirm({ title: title, msg: say, saveLabel: label, onSave: function () { openEditor(null); } });
  }

  // What the member has changed from what the form was filled in with, in
  // words: "title", "date", "time", "length". Pure.
  function entryChanged(was, now) {
    var out = [];
    if ((now.name || "").trim() !== (was.name || "").trim()) out.push("title");
    var a = parseNaive(was.dateStart), b = parseNaive(now.dateStart);
    if (a && b) {
      if (a.toDateString() !== b.toDateString()) out.push("date");
      if (a.getHours() !== b.getHours() || a.getMinutes() !== b.getMinutes()) out.push("time");
    }
    if (now.duration && was.duration && now.duration !== was.duration) out.push("length");
    return out;
  }
  // The help under the title (UI-28): what saving does, and, once the form
  // differs from the entry, that the entry stays as it is. Pure.
  function entryHelpWords(changed, others, organizer) {
    if (!changed.length) return ENTRY_HELP;
    var what = changed.length === 1 ? changed[0]
      : changed.slice(0, -1).join(", ") + " and " + changed[changed.length - 1];
    if (others) {
      return ENTRY_HELP + " The entry is on " + (organizer ? organizer + "'s" : "another person's") +
        " calendar and keeps its own " + what + ". Ask them to change it there.";
    }
    return ENTRY_HELP + " The calendar entry keeps its own " + what + " until you send an update.";
  }
  function entryHelpSay() {
    var p = $("entryHelp");
    if (!p) return;
    if (!calendarEntry) { p.remove(); return; }
    var now = { name: editorFieldValue("name"), dateStart: editorFieldValue("dateStart"), duration: editorFieldValue("duration") };
    var org = calendarEntry.organizer || {};
    var text = entryHelpWords(entryChanged(calendarEntry.filled, now), calendarEntry.othersEntry, org.name || org.email);
    if (p.textContent !== text) p.textContent = text;
  }
  function entryHelpDraw() {
    var box = $("sessionForm").querySelector('[data-field="name"]');
    if (!calendarEntry || !box) return;
    var p = document.createElement("p"); p.className = "sxf__help"; p.id = "entryHelp";
    p.setAttribute("aria-live", "polite");
    box.setAttribute("aria-describedby", p.id);
    box.parentNode.insertBefore(p, box.nextSibling);
    entryHelpSay();
  }
  ["input", "change", "click", "keyup"].forEach(function (type) {
    // The date and time control reports some choices by a press alone.
    $("sessionForm").addEventListener(type, function () { if (calendarEntry) setTimeout(entryHelpSay, 0); });
  });

  // The save was refused because the entry can no longer be used: nothing was
  // saved, and what was typed stays. The question takes the form's own foot,
  // one pop-up at a time (UI-18), as the past-date question does.
  function askOrdinary(text, followUpDecision) {
    var say = text + " Nothing was saved. You can save an ordinary session instead. You are asked before any invitation is sent.";
    var yes = "Save an ordinary session";
    function ordinary() {
      clearEditDraft(sessionDraftKey());
      calendarEntry = null;
      entryHelpSay();
      stashSessionDraft();
      invEditorStart();
      saveSession(undefined, followUpDecision);
    }
    if (!uiEditorDlg) {
      openConfirm({ title: "This meeting could not be used", msg: say, saveLabel: yes, cancelLabel: "Cancel", onSave: ordinary });
      return;
    }
    var dlg = uiEditorDlg.el, back = null, going = false;
    uiEditorDlg.ask(say, [{ label: yes, main: true, run: function () { going = true; back.click(); ordinary(); return false; } }], "Cancel");
    back = dlg.querySelector(".cbm-dlg__buttons .cbm-dlg__btn--close");
    back.addEventListener("click", function () {
      pastStartBack = null;
      var name = $("sessionForm").querySelector('[data-field="name"]');
      if (!going && name) name.focus();
    });
    pastStartBack = function () { back.click(); };   // Escape does what Cancel does
  }

  async function openEditor(sessionId, entry) {
    calendarEntry = null;
    evlReviewRound = null;  // set again by the caller when this is a review session
    pastStartAgreed = null; pastStartBack = null;  // the past-date question (#167)
    editorCreateToken = sessionId ? null : newCreateToken();
    busyCache = {};  // fresh calendar-conflict data per editor open
    if (sessionId) {
      try { currentSession = await api("/sessions/" + encodeURIComponent(sessionId)); }
      catch (e) { if (e.status === 401) { showLogin(); return; } notice("detailNotice", e.message, "error"); return; }
      // Duration is virtual (dateEnd − dateStart) — derive the select's value.
      currentSession.duration = sessionDurationSeconds(currentSession);
      $("editorTitle").textContent = "Edit session";
    } else {
      currentSession = {
        // EVERY contact on the record — the client/engagement contacts AND the
        // CBM contacts — starts INVITED on a new session (Doug's 2026-07-13
        // ruling; widens the CBM-only default of 2026-07-12). Pre-checked here
        // so it lands in the dirty-tracking baseline and unchecking is an
        // explicit choice, never a silent default.
        id: null, attendees: defaultAttendees(),
        status: "Scheduled",
        sessionType: (config && config.defaultSessionType) || "",
        name: defaultSessionName(),
        duration: 3600,  // the CRM duration field's default (1 hour)
        // The mentor's preferred meeting link (Zoom PMI, from their profile).
        // A present link means the calendar hook uses it instead of creating
        // a Google Meet; clearing the field opts back into a Meet.
        videoMeetingLink: defaultMeetingLink || "",
      };
      if (entry) {
        // The entry's own values. Its link, or none: the member's preferred
        // link was never given to the guests.
        currentSession.attendees = entry.attendees || [];
        currentSession.name = entry.title || currentSession.name;
        currentSession.dateStart = entry.dateStart;
        currentSession.dateEnd = entry.dateEnd;
        currentSession.duration = sessionDurationSeconds(currentSession);
        currentSession.videoMeetingLink = entry.meetingLink || "";
        currentSession.locationDetails = entry.location || "";
        calendarEntry = Object.assign({}, entry, { filled: {
          name: currentSession.name, dateStart: entry.dateStart, duration: currentSession.duration } });
      }
      $("editorTitle").textContent = "New session";
    }
    hide($("editorNotice"));
    renderForm(currentSession);
    snapshotForm();
    renderAttendees();
    // Session invitations (#140): nothing while switched off, and nothing for
    // a session made from a calendar entry, whose save sends nothing (#178).
    if (calendarEntry) invEditorReset(); else invEditorStart();
    // A stashed draft from an earlier visit (crash, tab close, session
    // expiry) is OFFERED back, never silently applied.
    var oldBar = document.getElementById("sessionDraftBar");
    if (oldBar) oldBar.remove();
    var dkey = sessionDraftKey();
    var draft = dkey ? readEditDraft(dkey) : null;
    if (draft) offerSessionDraft(dkey, draft);
    showEditor();
    window.scrollTo(0, 0);
  }

  // Baseline every field's rendered value so saveSession can send only what the
  // user actually changed. Re-sending an unchanged enum whose stored value has
  // drifted out of the CRM's current options would make EspoCRM 400 the whole
  // update (validationFailure), so an untouched field must never be resent.
  function snapshotForm() {
    editorSnapshot = {};
    Array.prototype.forEach.call($("sessionForm").querySelectorAll("[data-field]"), function (el) {
      editorSnapshot[el.dataset.field] = JSON.stringify(readField(el));
    });
  }

  // --- session-editor draft autosave (extends the v0.99.0 edit-loss
  // protection to the most-typed surface in the app). Dirty fields + a
  // changed attendee set stash to localStorage as the user types; reopening
  // the same session (or the record's New-session form) offers them back. ---
  function sessionDraftKey() {
    if (!currentDetail) return null;
    // A session made from a calendar entry keeps its own draft (#178): an
    // unfinished ordinary session is never offered on it, nor the reverse.
    if (calendarEntry) return editDraftKey("CSession", currentDetail.id, "entry-" + calendarEntry.entryId);
    return currentSession && currentSession.id
      ? editDraftKey("CSession", currentSession.id)
      : editDraftKey("CSession", currentDetail.id, "new");
  }
  var sessionStashTimer = null;
  function stashSessionDraft() {
    if ($("editorView").hidden) return;  // saved/left — never resurrect a cleared draft
    var dk = sessionDraftKey();
    if (!dk) return;
    var fields = {}, n = 0;
    Array.prototype.forEach.call($("sessionForm").querySelectorAll("[data-field]"), function (el) {
      var v = readField(el);
      if (JSON.stringify(v) !== editorSnapshot[el.dataset.field]) { fields[el.dataset.field] = v; n++; }
    });
    var orig = ((currentSession && currentSession.attendees) || []).slice().sort().join(",");
    var now = chosenAttendees();
    var attendeesDirty = orig !== now.slice().sort().join(",");
    var msgDirty = inv.on && $("invMessage").value !== inv.baseline;   // the message (#140)
    if (!n && !attendeesDirty && !msgDirty) { clearEditDraft(dk); return; }
    var d = { fields: fields };
    if (attendeesDirty) d.attendees = now;
    if (msgDirty) d.message = $("invMessage").value;
    saveEditDraft(dk, d);
  }

  // Re-render the editor with the stashed values merged in. Drafted fields'
  // snapshots become a sentinel (never equals a JSON.stringify result), so
  // they read as changes and an UPDATE save sends exactly what was restored.
  // Drafted attendees re-check the boxes only — the baseline
  // (currentSession.attendees) stays original, so the diff sees them too.
  function applySessionDraft(draft) {
    renderForm(Object.assign({}, currentSession, draft.fields || {}));
    snapshotForm();
    Object.keys(draft.fields || {}).forEach(function (fn) {
      if (fn in editorSnapshot) editorSnapshot[fn] = "restored-draft";
    });
    renderAttendees();
    if (draft.attendees) {
      Array.prototype.forEach.call(document.querySelectorAll("#attendees .sx__attendee, #outsideAttendees .sx__attendee"), function (cb) {
        cb.checked = draft.attendees.indexOf(cb.value) >= 0;
      });
    }
    if (typeof draft.message === "string") { inv.draftMessage = draft.message; $("invMessage").value = draft.message; }
  }

  function offerSessionDraft(dkey, draft) {
    var bar = document.createElement("div"); bar.className = "sxf__draftbar"; bar.id = "sessionDraftBar";
    var msg = document.createElement("span");
    msg.textContent = "You have unsaved changes to this session from earlier.";
    var restore = document.createElement("button");
    restore.type = "button"; restore.className = "sxd__btn"; restore.textContent = "Restore them";
    restore.addEventListener("click", function () { applySessionDraft(draft); bar.remove(); });
    var discard = document.createElement("button");
    discard.type = "button"; discard.className = "sxd__btn"; discard.textContent = "Discard";
    discard.addEventListener("click", function () { clearEditDraft(dkey); bar.remove(); });
    bar.appendChild(msg); bar.appendChild(restore); bar.appendChild(discard);
    var tabs = $("editorTabs");
    tabs.parentNode.insertBefore(bar, tabs);
  }

  function renderForm(values) {
    var form = $("sessionForm"); form.innerHTML = "";
    var tabs = $("editorTabs"); tabs.innerHTML = "";
    var groups = {}, order = [];
    fieldSpec.forEach(function (f) { if (!groups[f.group]) { groups[f.group] = []; order.push(f.group); } groups[f.group].push(f); });
    order.forEach(function (group) {
      var btn = document.createElement("button");
      btn.type = "button"; btn.className = "sx__tab"; btn.textContent = group; btn.dataset.tab = group;
      btn.setAttribute("role", "tab");
      btn.addEventListener("click", function () { activateTab(group); });
      tabs.appendChild(btn);
      var panel = document.createElement("div"); panel.className = "tab-panel"; panel.dataset.panel = group;
      var rows = {}, rowOrder = [];
      groups[group].forEach(function (f) { var r = f.row || "_d"; if (!rows[r]) { rows[r] = []; rowOrder.push(r); } rows[r].push(f); });
      rowOrder.forEach(function (r) {
        var rowEl = document.createElement("div"); rowEl.className = "tab-row";
        rows[r].forEach(function (f) { rowEl.appendChild(buildField(f, values[f.name])); });
        panel.appendChild(rowEl);
      });
      form.appendChild(panel);
    });
    if (order.length) activateTab(order[0]);
    entryHelpDraw();
  }

  function activateTab(group) {
    Array.prototype.forEach.call($("editorTabs").children, function (b) {
      var on = b.dataset.tab === group; b.classList.toggle("is-active", on); b.setAttribute("aria-selected", on);
    });
    Array.prototype.forEach.call($("sessionForm").children, function (p) { p.hidden = p.dataset.panel !== group; });
  }

  function buildField(f, value) {
    var wrap = document.createElement("div"); wrap.className = "cbm-field field-" + f.type;
    if (f.big) wrap.className += " cbm-field--big";  // large, prominent editor (notes/action items)
    // Session-editor time pickers (Start, Next session) shade slots that
    // conflict with the user's own calendar; Details-tab datetime fields
    // (built elsewhere) don't set the flag and stay plain.
    var spec = f.type === "datetime" ? Object.assign({ busyCheck: true }, f) : f;
    var input = makeInput(spec, value); input.dataset.field = f.name; input.dataset.type = f.type;
    var required = fieldRequired.indexOf(f.name) >= 0;
    if (required) { input.dataset.required = "1"; input.dataset.label = f.label; }
    if (f.type === "bool") {
      wrap.className += " cbm-field--check";
      var lab = document.createElement("label"); lab.appendChild(input); lab.appendChild(document.createTextNode(" " + f.label));
      wrap.appendChild(lab); return wrap;
    }
    var label = document.createElement("label"); label.textContent = f.label;
    if (required) { var star = document.createElement("span"); star.className = "sx__req"; star.textContent = " *"; label.appendChild(star); }
    tieLabel(label, input, f.label);
    wrap.appendChild(label); wrap.appendChild(input); return wrap;
  }

  // A field's label is tied to its box (UI-34, #133, sitting of 12-19-26: the
  // session form's labels had no `for`, so a screen reader could not name the
  // Status box). A box is tied by `for`; a date and time pair is named
  // "<label> date" and "<label> time", its date box tied by `for`; a group of
  // chips or a rich text editor is named by the label (aria-labelledby).
  var fieldLabelSeq = 0;
  function tieLabel(label, el, text) {
    fieldLabelSeq += 1;
    var box = /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName) ? el : null;
    if (!box && el.querySelector) {
      var dt = el.querySelector(".cbm-dt__date");
      if (dt) {
        var tm = el.querySelector(".cbm-dt__time");
        dt.setAttribute("aria-label", text + " date");
        if (tm) tm.setAttribute("aria-label", text + " time");
        box = dt;
      } else if (el.classList && el.classList.contains("sxf__lcreate")) {
        box = el.querySelector("select");
      }
    }
    if (box) {
      if (!box.id) box.id = "sxf-box-" + fieldLabelSeq;
      label.htmlFor = box.id;
      return;
    }
    if (!label.id) label.id = "sxf-label-" + fieldLabelSeq;
    var named = (el.querySelector && el.querySelector("[contenteditable='true']")) || el;
    if (named === el && !el.getAttribute("role")) el.setAttribute("role", "group");
    named.setAttribute("aria-labelledby", label.id);
  }

  // datetime helpers: the CRM stores "YYYY-MM-DD HH:MM:SS" in UTC; the
  // datetime-local input speaks the viewer's local wall clock. Convert both
  // ways so the stored instant — not the raw digits — is what round-trips.
  function toLocalInput(v) {
    var d = parseNaive(v);
    if (!d) return "";
    return d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate()) +
           "T" + pad2(d.getHours()) + ":" + pad2(d.getMinutes());
  }
  function fromLocalInput(v) {
    var m = v ? v.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/) : null;
    if (!m) return null;
    var d = new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]);
    return d.getUTCFullYear() + "-" + pad2(d.getUTCMonth() + 1) + "-" + pad2(d.getUTCDate()) +
           " " + pad2(d.getUTCHours()) + ":" + pad2(d.getUTCMinutes()) + ":00";
  }

  // --- Time picker: the shared CBMDateTime control (frontend/shared/datetime.js).
  // Extracted from here in v0.192.2 and adopted project-wide; it owns the
  // local<->UTC conversion, so nothing below does date arithmetic. The thin
  // wrappers keep the existing call sites unchanged.
  function fmtTimeText(h, m) { return window.CBMDateTime.formatTime(h, m); }
  function parseTimeText(s) { return window.CBMDateTime.parseTime(s); }
  function makeDateTimeInput(value, busyFetch) {
    return window.CBMDateTime.create({ value: value, busyFetch: busyFetch });
  }
  // The half-filled date-and-time controls in a form, each now showing its
  // problem under it; empty means the save may go ahead (#133).
  function dateTimeProblems(root) {
    return window.CBMDateTime && window.CBMDateTime.check ? window.CBMDateTime.check(root) : [];
  }

  // Busy blocks on the signed-in user's own calendar for one local day
  // ("YYYY-MM-DD"), for the time picker's conflict shading. Cached per
  // (day, session) for the life of one editor (openEditor clears it) so
  // opening the popover repeatedly doesn't refetch. Resolves [] on any
  // failure — shading is decoration, never an error the user sees.
  var busyCache = {};
  function sessionBusyFetch(dateStr) {
    if (!config || !config.gcalEnabled) return Promise.resolve([]);
    var m = (dateStr || "").match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (!m) return Promise.resolve([]);
    function utcStamp(d) {
      return d.getUTCFullYear() + "-" + pad2(d.getUTCMonth() + 1) + "-" + pad2(d.getUTCDate()) +
             " " + pad2(d.getUTCHours()) + ":" + pad2(d.getUTCMinutes()) + ":00";
    }
    var dayStart = new Date(+m[1], +m[2] - 1, +m[3], 0, 0);  // local midnight
    var from = utcStamp(dayStart);
    var to = utcStamp(new Date(dayStart.getTime() + 24 * 3600 * 1000));
    var sid = (currentSession && currentSession.id) || "";
    var key = from + "|" + sid;
    if (!busyCache[key]) {
      busyCache[key] = api("/calendar/busy?timeMin=" + encodeURIComponent(from) +
                           "&timeMax=" + encodeURIComponent(to) +
                           (sid ? "&session=" + encodeURIComponent(sid) : ""))
        .then(function (r) { return (r && r.available && r.busy) || []; })
        .catch(function () { return []; });
    }
    return busyCache[key];
  }

  function makeInput(f, value) {
    var el;
    if (f.type === "enum") {
      el = document.createElement("select");
      var opts = (f.options || fieldOptions[f.name] || []).slice();
      if (value != null && value !== "" && opts.indexOf(value) < 0) opts.unshift(value);
      if (opts.indexOf("") < 0) opts.unshift("");
      opts.forEach(function (o) { el.appendChild(new Option(o === "" ? "(none)" : o, o)); });
      el.value = value == null ? "" : value;
    } else if (f.type === "multiEnum") {
      // Tap-to-toggle chip selector (never a multi-select list box). Options come
      // from the CRM field definitions; a stored value that has drifted out of the
      // options still renders (selected) so it isn't silently lost by a save.
      el = document.createElement("div"); el.className = "sx__chipsel";
      // A blank stored value is no choice and never a chip (#136, sitting of
      // 12-19-26: an empty, unnamed chip after Sponsor in Contact type).
      var sel = (value || []).filter(function (v) { return v != null && String(v).trim() !== ""; });
      var copts = (f.options || fieldOptions[f.name] || []).filter(function (o) { return o !== ""; });
      sel.forEach(function (v) { if (copts.indexOf(v) < 0) copts.push(v); });
      copts.forEach(function (o) {
        var chip = document.createElement("button"); chip.type = "button";
        chip.className = "sx__chipopt" + (sel.indexOf(o) >= 0 ? " on" : "");
        chip.textContent = o; chip.dataset.v = o;
        chip.addEventListener("click", function () { chip.classList.toggle("on"); });
        el.appendChild(chip);
      });
      if (!copts.length) {
        var none = document.createElement("span"); none.className = "sx__muted"; none.textContent = "No options available.";
        el.appendChild(none);
      }
    } else if (f.type === "bool") {
      el = document.createElement("input"); el.type = "checkbox"; el.checked = !!value;
    } else if (f.type === "int") {
      el = document.createElement("input"); el.type = "number"; el.value = value == null ? "" : value;
    } else if (f.type === "date") {
      el = document.createElement("input"); el.type = "date"; el.value = value || "";
    } else if (f.type === "datetime") {
      el = makeDateTimeInput(value, f.busyCheck ? sessionBusyFetch : null);
    } else if (f.type === "linkselect") {
      // Curated link picker (e.g. the engagement's Referring partner): a select
      // over the foreign records the user can read (detailsData.linkOptions,
      // server-supplied). The stored link renders selected even when it isn't
      // in the option list (unreadable/archived record) so a save can't drop it.
      el = document.createElement("select");
      var lopts = ((currentDetails && currentDetails.linkOptions &&
                    currentDetails.linkOptions[f.linkEntity]) || []).slice();
      if (value && !lopts.some(function (o) { return o.id === value; })) {
        lopts.unshift({ id: value, name: f.valueName || "(current value)" });
      }
      el.appendChild(new Option("(none)", ""));
      lopts.forEach(function (o) { el.appendChild(new Option(o.name || o.id, o.id)); });
      el.value = value == null ? "" : value;
      // Company pickers can also CREATE the foreign record — picking alone is
      // not enough for a partner/funder whose company the CRM has never held.
      if (f.creatable) el = linkCreateWrap(f, el);
    } else if (f.type === "duration") {
      // Select of the CRM's preset choices (seconds); a stored duration outside
      // the presets is offered as-is so an existing value is never lost.
      el = document.createElement("select");
      var dopts = (fieldOptions[f.name] || DURATION_OPTIONS).slice();
      if (value != null && dopts.indexOf(value) < 0) { dopts.push(value); dopts.sort(function (a, b) { return a - b; }); }
      if (value == null) el.appendChild(new Option("(not set)", ""));
      dopts.forEach(function (secs) { el.appendChild(new Option(fmtDuration(secs), String(secs))); });
      el.value = value == null ? "" : String(value);
    } else if (f.type === "wysiwyg") {
      // Standard editor (shared CBMRichText/Jodit); legacy contenteditable
      // only if the vendored script failed to load. minHeight is inline in
      // Jodit, so the big-editor height rides the option, not CSS. Stored
      // inline-image references open in display (proxy) form; a pasted image
      // is uploaded as a CRM attachment via the hook (save rewrites back).
      el = (window.CBMRichText && window.CBMRichText.create(inlineImgToDisplay(plainToHtml(value)), {
        minHeight: f.big ? 360 : 160,
        uploadImage: function (dataUri) { return uploadInlineImage(dataUri, f.name, f.entity); },
      })) || makeWysiwyg(plainToHtml(value));
    } else if (f.type === "text") {
      el = document.createElement("textarea"); el.rows = 3; el.value = value == null ? "" : value;
    } else {
      el = document.createElement("input"); el.type = "text"; el.value = value == null ? "" : value;
    }
    return el;
  }

  // A link picker that can also CREATE its foreign record (today: the partner's
  // and funder's Company). The <select> stays the value carrier — readField digs
  // it back out of the wrapper — so the snapshot/diff save machinery is
  // untouched: creating a company only SELECTS it here, and the panel's own Save
  // writes the link through the same whitelisted PUT as every other field. That
  // keeps one write path for the link, and an abandoned create leaves a reusable
  // company rather than a half-changed record.
  function linkCreateWrap(f, sel) {
    var wrap = document.createElement("div"); wrap.className = "sxf__lcreate";
    var top = document.createElement("div"); top.className = "sxf__lcreate-top";
    var add = document.createElement("button");
    add.type = "button"; add.className = "sxd__btn"; add.textContent = "+ New company";
    top.appendChild(sel); top.appendChild(add);

    var form = document.createElement("div"); form.className = "sxf__lcreate-form"; form.hidden = true;
    var nameEl = document.createElement("input");
    nameEl.type = "text"; nameEl.placeholder = "Company name"; nameEl.className = "sxf__lcreate-name";
    var siteEl = document.createElement("input");
    siteEl.type = "text"; siteEl.placeholder = "Website (optional)";
    var go = document.createElement("button");
    go.type = "button"; go.className = "sxd__btn sxd__btn--primary"; go.textContent = "Create";
    var cancel = document.createElement("button");
    cancel.type = "button"; cancel.className = "sxd__btn"; cancel.textContent = "Cancel";
    form.appendChild(nameEl); form.appendChild(siteEl); form.appendChild(go); form.appendChild(cancel);

    var msg = document.createElement("div"); msg.className = "sxf__lcreate-msg"; msg.hidden = true;
    wrap.appendChild(top); wrap.appendChild(form); wrap.appendChild(msg);

    function closeForm() {
      form.hidden = true; add.hidden = false; nameEl.value = ""; siteEl.value = "";
    }
    add.addEventListener("click", function () {
      form.hidden = false; add.hidden = true; msg.hidden = true; nameEl.focus();
    });
    cancel.addEventListener("click", function () { closeForm(); msg.hidden = true; });
    go.addEventListener("click", async function () {
      // Validate on click; the button is never disabled or hidden.
      var label = nameEl.value.trim();
      msg.hidden = true; msg.className = "sxf__lcreate-msg";
      if (!label) {
        msg.textContent = "Enter the company name."; msg.hidden = false; nameEl.focus(); return;
      }
      var done = window.CBMBusy ? window.CBMBusy.start(go) : function () {};
      try {
        var res = await api("/records/" + encodeURIComponent(currentDetail.id) + "/company", {
          method: "POST",
          body: JSON.stringify({ name: label, website: siteEl.value.trim() }),
        });
        // Keep the payload's option list in step, so a repaint of this panel
        // (or another section's) still offers the new company.
        var opts = (currentDetails.linkOptions = currentDetails.linkOptions || {});
        var list = (opts[f.linkEntity] = opts[f.linkEntity] || []);
        if (!list.some(function (o) { return o.id === res.id; })) list.push({ id: res.id, name: res.name });
        if (!Array.prototype.some.call(sel.options, function (o) { return o.value === res.id; })) {
          sel.appendChild(new Option(res.name, res.id));
        }
        sel.value = res.id;
        closeForm();
        msg.textContent = (res.created ? "Created " : "Matched the existing company ") +
          res.name + " — press Save to link it.";
        msg.hidden = false;
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        msg.className = "sxf__lcreate-msg sxf__lcreate-msg--err";
        msg.textContent = e.status === 403
          ? "You don't have permission to create a company."
          : "Couldn't create the company: " + e.message;
        msg.hidden = false;
      } finally { done(); }
    });
    return wrap;
  }

  function readField(el) {
    var t = el.dataset.type;
    if (t === "multiEnum") return Array.prototype.map.call(el.querySelectorAll(".sx__chipopt.on"), function (c) { return c.dataset.v; });
    if (t === "bool") return el.checked;
    if (t === "int") return el.value === "" ? null : Number(el.value);
    if (t === "date") return el.value || null;
    if (t === "datetime") {
      // The shared control returns the CRM's UTC "YYYY-MM-DD HH:MM:SS" stamp,
      // or null when either half is unset. It owns the local->UTC conversion.
      if (el.querySelector(".cbm-dt__date")) return window.CBMDateTime.read(el);
      return fromLocalInput(el.value);            // (legacy shape)
    }
    if (t === "addressStreet") {
      // The postal address block's two street lines rejoin into EspoCRM's single
      // multi-line street field (line 2 is stored as the second line).
      var l1 = el.querySelector(".sxf__a1").value.trim();
      var grid2 = el.parentNode, a22 = grid2 ? grid2.querySelector(".sxf__a2") : null;
      var l2 = a22 ? a22.value.trim() : "";
      return l2 ? l1 + "\n" + l2 : l1;
    }
    if (t === "duration") return el.value === "" ? null : Number(el.value);
    if (t === "linkselect") {
      // A creatable picker wraps its select (linkCreateWrap); the select is the
      // value carrier either way. "" = clear the link.
      var lsel = el.tagName === "SELECT" ? el : el.querySelector("select");
      return (lsel && lsel.value) || null;
    }
    if (t === "wysiwyg") {
      if (el._cbmRichText) return el._cbmRichText.getValue();
      var a = el.querySelector(".wysiwyg__area");
      if (!a) return "";
      return a.textContent.trim() === "" ? "" : a.innerHTML;
    }
    return el.value;
  }

  // --- WYSIWYG (contenteditable + minimal toolbar; no external deps) ---
  var WYSIWYG_BUTTONS = [
    { title: "Bold", label: "<b>B</b>", cmd: "bold" },
    { title: "Italic", label: "<i>I</i>", cmd: "italic" },
    { title: "Bulleted list", label: "&bull;", cmd: "insertUnorderedList" },
    { title: "Numbered list", label: "1.", cmd: "insertOrderedList" },
    { title: "Remove formatting", label: "Clear", cmd: "removeFormat" },
  ];

  // --- inline images (pasted into notes) ---
  // Stored HTML references a pasted image the EspoCRM-native way —
  // <img src="?entryPoint=attachment&amp;id=X"> — so the CRM UI renders it and
  // EspoCRM's saver binds the attachment to the session. The browser can't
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
  // Applied to an outgoing changes payload just before a save: any string
  // field carrying proxy image URLs goes back to the CRM-native form.
  function storedFormChanges(changes) {
    Object.keys(changes || {}).forEach(function (k) {
      if (typeof changes[k] === "string") changes[k] = inlineImgToStored(changes[k]);
    });
    return changes;
  }
  async function uploadInlineImage(dataUri, field, entity) {
    var m = /^data:([^;,]+);base64,(.+)$/.exec(dataUri || "");
    if (!m) return null;
    var body = {
      filename: "pasted-image", contentType: m[1], dataBase64: m[2],
      field: field || "sessionNotes",
    };
    // A Details-tab editor stores against its own record type; the session
    // editor's fields carry no entity and default to CSession server-side.
    if (entity && entity !== "CSession") body.entity = entity;
    var r = await api("/inlineimages", {
      method: "POST",
      body: JSON.stringify(body),
    });
    return API + "/attachments/" + r.id;
  }

  // A notes value stored before its field went rich is plain text. Handed to
  // an HTML editor or rendered as HTML as-is, its line breaks collapse into one
  // run (and its first save would store it that way), so it is escaped and
  // <br>-joined on the way in. Anything already carrying markup passes through.
  // The Client Administration Notes column has the same helper; the two must
  // agree. Found by review before the funder-notes pass (v0.252.2).
  function plainToHtml(s) {
    if (!s || /<[a-z][\s\S]*>/i.test(s)) return s || "";
    return String(s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/\r?\n/g, "<br>");
  }

  // Display form of a wysiwyg NOTES value: legacy plain text up-converted,
  // then sanitized. Only for record notes — a transcript or AI summary is
  // plain text by design and keeps its own rendering.
  function notesHtml(raw) {
    return sanitizeHtml(plainToHtml(raw == null ? "" : String(raw)));
  }

  function sanitizeHtml(html) {
    var tmp = document.createElement("div");
    // Display choke point: every notes render goes through here, so stored
    // inline-image references become viewable proxy URLs everywhere at once.
    tmp.innerHTML = inlineImgToDisplay(html || "");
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
    var bar = document.createElement("div"); bar.className = "wysiwyg__toolbar";
    WYSIWYG_BUTTONS.forEach(function (b) {
      var btn = document.createElement("button");
      btn.type = "button"; btn.className = "wysiwyg__btn"; btn.title = b.title; btn.innerHTML = b.label;
      btn.addEventListener("mousedown", function (ev) { ev.preventDefault(); });
      btn.addEventListener("click", function () { document.execCommand(b.cmd, false, null); });
      bar.appendChild(btn);
    });
    var area = document.createElement("div"); area.className = "wysiwyg__area"; area.contentEditable = "true";
    area.innerHTML = sanitizeHtml(value == null ? "" : String(value));
    el.appendChild(bar); el.appendChild(area);
    return el;
  }

  // === Session invitations: the pop-ups (#140, task 5; rulings SI2 to SI5) ===
  // prds/140-session-invitations-plan.md, "What the member sees", items 1 to 6.
  // Present only where the server says so: a saved session carries
  // invitationsEnabled, and the preview of a new one answers enabled (404 while
  // SESSION_INVITATIONS is off). Otherwise inv.on stays false, nothing below
  // draws anything, and the editor and its "Create & send invite" dialog are
  // exactly as before. One code path for Client, Partner and Funder
  // Management: nothing here reads the domain. No button is ever disabled: a
  // press that cannot act says why (UI-8).
  var inv = {
    on: false,          // this editor's session has invitations
    token: 0,           // the editor open the answers belong to
    baseline: "",       // the message box's text when the editor opened
    draftMessage: null, // a restored draft's message, kept over the baseline
    outside: [],        // others invited: [{id, name, email, inviteAt, chapterMember}]
    asking: false,      // the preview before a save is on its way
    cancelInEditor: null, // set while a pop-up stands in the editor's pop-up
    ready: null,        // the editor's start, while it is on its way (a save waits for it)
    waiting: false,     // a save is waiting for the start
    transcribe: null,   // the pop-up's transcript choice: true, false, or null (none asked)
  };
  var INV_CHOICES = ["send", "withoutNotifying", "withoutInviting"];

  // Which pop-up a save opens, from the server's preview: "invitation",
  // "update" or null (save at once, no choice sent). Pure.
  //  - a session with no invitation, Scheduled and in the future: Send
  //    invitation; a saved session the member saved without inviting is not
  //    asked again (the Invitation section's Send invitation does that);
  //  - a session with an invitation, when its time, title, invitees or
  //    message changed: Send update. A notes-only save opens nothing.
  function invAskFor(p, isNew) {
    if (!p || !p.enabled) return null;
    if (p.kind === "invitation") return (!isNew && p.status === "Not invited") ? null : "invitation";
    if (p.kind === "update" && (p.changes || []).length) return "update";
    return null;
  }

  // What the save sends for the member's choice: the choice ("send",
  // "withoutNotifying", "withoutInviting") and the message. The message rides
  // with a send (the pop-up showed it, so it is what goes out) and whenever
  // the member changed it. transcribe: the pop-up's transcript choice (#140,
  // task 6; ruling SI7), true or false, sent only when the member made one.
  // Nothing at all with invitations off. Pure.
  function invSaveFields(on, decision, message, baseline, transcribe) {
    if (!on) return {};
    var out = {};
    if (INV_CHOICES.indexOf(decision) >= 0) out.invitation = decision;
    if (decision === "send" || message !== baseline) out.invitationMessage = message;
    if (transcribe === true || transcribe === false) out.meetingTranscribed = transcribe;
    return out;
  }

  // "Wed, Dec 16, 2:00 PM" in the member's own time, from a CRM UTC stamp.
  function invWhen(stamp) {
    var d = parseNaive(stamp);
    if (!d) return stamp ? String(stamp) : "";
    return d.toLocaleString("en-US", { weekday: "short", month: "short", day: "numeric",
      hour: "numeric", minute: "2-digit" });
  }
  function invDay(stamp) {
    var d = parseNaive(stamp);
    if (!d) return stamp ? String(stamp) : "";
    return d.toLocaleString("en-US", { weekday: "short", month: "short", day: "numeric" });
  }
  function invWhenRange(start, end) {
    var a = invWhen(start);
    var e = parseNaive(end);
    if (!a || !e) return a || "No time set";
    return a + " to " + e.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
  }

  // The pop-up's contents, as words, from the preview (Pure; the page draws
  // it with invPopupBody). ask: "invitation" or "update". opts.section: opened
  // from the saved session's Invitation section, where there is nothing to
  // save, so the only actions are the send and Cancel. opts.outside: the ids
  // of the session's others invited.
  function invPopupModel(p, ask, opts) {
    opts = opts || {};
    var update = ask === "update";
    var org = p.organizer || {};
    var whose = org.isYou ? "your calendar" : (org.name || "another member") + "'s calendar";
    var from = (update ? "The update comes from " : "The invitation comes from ") + whose +
      (org.mailbox ? " (" + org.mailbox + ")" : "") + "." +
      (update && !org.isYou ? " The event is on that calendar, so every change goes out from it." : "");
    var outside = opts.outside || [];
    var model = {
      title: update ? "Send update" : "Send invitation",
      changes: update ? ((p.changes || []).length ? p.changes.slice()
        : ["The invitees have not been told of the last change."]) : [],
      from: from,
      problem: p.problem || "",
      invited: (p.invited || []).map(function (r) {
        return { name: r.name || r.email, email: r.email,
          mark: r.member && outside.indexOf(r.id) >= 0 ? "chapter member, not on this record" : "" };
      }),
      notInvited: (p.notInvited || []).map(function (r) { return { name: r.name || "A contact", reason: r.reason }; }),
      facts: [
        ["Title", p.title || ""],
        ["Date and time", invWhenRange(p.dateStart, p.dateEnd)],
        ["Meeting link", p.meetingLink || (p.meetWillBeMade ? "A Google Meet link will be made." : "None")],
      ],
      message: p.message || "",
      layout: "Google lays out the rest of the invitation around this message.",
      notes: [],
      buttons: update
        ? [{ label: "Send update", choice: "send", main: true }, { label: "Save without notifying", choice: "withoutNotifying" }]
        : [{ label: "Send invitation", choice: "send", main: true }, { label: "Save without inviting", choice: "withoutInviting" }],
      cancel: "Cancel",
    };
    if (!model.invited.length) model.notes.push("Nobody ticked can be invited, so the invitation would go to nobody.");
    var items = p.changeItems || [];
    if (update && items.some(function (c) { return c.what === "time"; })) {
      model.notes.push("A change of time sets every invitee's answer back to No answer yet.");
    }
    if (update && items.some(function (c) { return c.what === "removed"; })) {
      model.notes.push("Google sends each person removed a cancellation.");
    }
    if (update && p.tied) {
      model.notes.push("With Send update, the message above replaces any description typed in the calendar entry.");
    }
    if (opts.section) {
      model.buttons = model.buttons.slice(0, 1);
    } else {
      model.cost = update
        ? "Save without notifying sends no email. The invitees are not told of this change until you send an update."
        : "Save without inviting makes no calendar event. You can send the invitation later from the session's Invitation section.";
    }
    model.transcript = invTranscriptModel(p.transcript);
    return model;
  }

  // The transcript warning and choice (#140, task 6; ruling SI7), or null.
  // Shown only when an invited chapter member is not on this record and the
  // meeting would be transcribed (the server's preview decides: warn). Google
  // lets every invitee in the chapter open a meeting's transcript. A choice
  // made before ("Yes") is ticked; otherwise nothing is, and the member must
  // choose before sending. Pure.
  function invTranscriptModel(t) {
    if (!t || !t.warn || !(t.people || []).length) return null;
    var names = t.people.map(function (r) { return r.name || r.email; });
    var one = names.length === 1;
    return {
      label: "Transcript",
      warning: one
        ? names[0] + " is a chapter member who is not on this record. Google lets every invitee " +
          "from the chapter open the meeting's transcript, so " + names[0] +
          " will be able to open this meeting's transcript in Google."
        : "These chapter members are not on this record. Google lets every invitee from the chapter " +
          "open the meeting's transcript, so each of them will be able to open this meeting's transcript in Google.",
      people: one ? [] : names,
      choices: [{ label: "Transcribe this meeting", value: true },
                { label: "Do not transcribe this meeting", value: false }],
      selected: t.current === true ? true : null,
      missing: "Choose Transcribe this meeting or Do not transcribe this meeting first.",
    };
  }

  // The Invitation section's state, in words, from the stored state. Pure.
  // kind: "sent", "none", "notSent" or "notNotified"; button: its label.
  // cancelled: the session's status is Cancelled. Its kinds: "cancelled"
  // (the cancellation went out: when and by whom, kept in the sent fields),
  // "cancelNotSent" (the event still stands), or null (nothing to say: the
  // session never had an invitation).
  function invSectionState(st, cancelled) {
    st = st || {};
    if (st.othersEntry && st.hasEvent) {   // #178: never changed or cancelled from here
      return { kind: "others", button: null, line: "This meeting is on another person's calendar. " +
        (cancelled ? "Cancelling this session did not cancel it there." : "A change to this session does not change it there.") };
    }
    if (cancelled) {
      if (st.hasEvent) {
        return { kind: "cancelNotSent", button: null,
          line: (st.note ? "The cancellation was not sent: " + _invSentence(st.note)
            : "The cancellation was not sent.") + " Open the session and press Save session to try again." };
      }
      if (st.status || !st.sentAt) return null;
      return { kind: "cancelled", button: null,
        line: "Cancelled " + invWhen(st.sentAt) + (st.sentBy ? " by " + st.sentBy : "") +
          ". The invitees were sent a cancellation." };
    }
    if (st.status === "Not sent") {
      return { kind: "notSent", button: "Send again",
        line: st.note ? "The invitation was not sent: " + st.note : "The invitation was not sent." };
    }
    if (st.status === "Not notified") {
      return { kind: "notNotified", button: "Send update",
        line: "Saved without notifying" + (st.sentAt ? " on " + invDay(st.sentAt) : "") +
          ": the invitees have not been told of the last change." };
    }
    // Tied to an entry typed in Google Calendar and never updated since
    // (#178). A session made before #140 has no organizer stored.
    if (st.hasEvent && !st.status && st.organizerId) {
      return { kind: "tied", button: "Send update",
        line: "This session uses an entry typed in Google Calendar. Nothing has been sent from here." };
    }
    if (st.status === "Sent" || (st.hasEvent && st.status !== "Not invited")) {
      var line = st.sentAt ? "Invitation sent " + invWhen(st.sentAt) : "Invitation sent";
      if (st.sentBy) line += " by " + st.sentBy;
      return { kind: "sent", button: null, line: line };
    }
    return { kind: "none", button: "Send invitation", line: "No invitation was sent." };
  }

  // What a save, or a send from the section, did to the invitation, in the
  // section's words. lead: "Session saved." after a save, "" after a send.
  // {text, error} or null where the answer carries no invitation. Pure.
  function invOutcomeWords(cal, lead) {
    if (cal && cal.failed === "tie") return { text: cal.error, error: true };   // #178
    if (!cal || !cal.invitation) return null;
    var pre = lead ? lead + " " : "";
    var tail = cal.stateError ? " " + cal.stateError : "";
    var tr = cal.transcription;
    if (tr && tr.ok === false && (tr.choice === true || tr.choice === false)) {
      tail += tr.choice === false
        ? " Google did not accept the change, so the meeting is still set to be transcribed. Open the session and save it again to try once more."
        : " Google did not accept the change, so the meeting is still set not to be transcribed. Open the session and save it again to try once more.";
    }
    if (cal.sandbox) return { text: pre + "No calendar event was made: " + (cal.note || "this is a test system") + "." };
    if (cal.ok === false && !cal.disabled) {
      if (cal.refused) return { text: (cal.error || "Nothing was sent.") + tail, error: true };
      if (cal.organizerGone || cal.failed === "organizer") {
        return { text: (lead ? "Session saved, but the invitation could not be changed. " : "") + _invSentence(cal.error) + tail, error: true };
      }
      var why = cal.reason || cal.error || "The reason was not given.";
      var next = cal.passing ? " Wait a minute, then open the session and press Send again."
        : " Open the session and press Send again.";
      var what = cal.failed === "cancel" ? "the invitation was not cancelled. " :
        cal.failed === "update" ? "the update was not sent. " : "the invitation was not sent. ";
      return { text: (lead ? "Session saved, but " + what : what.charAt(0).toUpperCase() + what.slice(1)) +
        why + (cal.failed === "cancel" ? "" : next) + tail, error: true };
    }
    var words = {
      sent: "The invitation was sent.",
      updated: "The update was sent to the invitees.",
      notNotified: "The invitees were not notified.",
      notInvited: "No invitation was sent.",
      cancelled: "The invitation was cancelled, and the invitees were sent a cancellation.",
    }[cal.action];
    if (cal.action === "notNotified" && lead) return { text: "Session saved without notifying the invitees." + tail, error: !!tail };
    return { text: (pre + (words || "")).trim() + tail, error: !!tail };
  }
  // The outcome in short words for the pressed button (UI-18; Doug's ruling
  // 12-17-26): "Invitation sent", "Update sent", "Saved, not sent" (saved
  // without inviting or without notifying), "Cancellation sent". null for a
  // failure, or where the answer carries no invitation. choice: the button
  // the member pressed in the pop-up ("send", "withoutNotifying",
  // "withoutInviting"), if any. Pure.
  function invButtonWords(cal, choice) {
    if (!cal || !cal.invitation || cal.sandbox || cal.stateError) return null;
    if (cal.ok === false && !cal.disabled) return null;
    var words = {
      sent: "Invitation sent",
      updated: "Update sent",
      notNotified: "Saved, not sent",
      notInvited: "Saved, not sent",
      cancelled: "Cancellation sent",
    }[cal.action];
    if (words) return words;
    if (choice === "withoutInviting" || choice === "withoutNotifying") return "Saved, not sent";
    return null;
  }
  function _invSentence(t) { t = String(t || "").trim(); return t ? t.charAt(0).toUpperCase() + t.slice(1) + (/[.!?]$/.test(t) ? "" : ".") : ""; }

  // A person's answer as a coloured word (UI-6, UI-20).
  function invAnswerClass(answer) {
    return { "Accepted": "is-yes", "Declined": "is-no", "Maybe": "is-maybe" }[answer] || "is-none";
  }

  // --- the editor's parts: Others invited, the message box ---
  function invEditorReset() {
    inv.cancelInEditor = null;
    inv.on = false; inv.token += 1; inv.baseline = ""; inv.draftMessage = null; inv.outside = [];
    inv.asking = false; inv.ready = null; inv.waiting = false; inv.transcribe = null;
    $("invOthers").hidden = true; $("invMessageBox").hidden = true;
    $("outsideAttendees").innerHTML = ""; $("invMessage").value = "";
  }

  // The form's values as the preview reads them (as saveSession sends them).
  function invFormChanges() {
    var isNew = !(currentSession && currentSession.id);
    var changes = {};
    Array.prototype.forEach.call($("sessionForm").querySelectorAll("[data-field]"), function (el) {
      var v = readField(el);
      if (isNew || JSON.stringify(v) !== editorSnapshot[el.dataset.field]) changes[el.dataset.field] = v;
    });
    if ("dateStart" in changes || "duration" in changes) {
      var ds = editorFieldValue("dateStart"), dur = editorFieldValue("duration");
      if (ds && dur) changes.dateEnd = stampPlusSeconds(ds, dur);
    }
    delete changes.duration;
    return changes;
  }
  function invTimeZone() {
    try { return Intl.DateTimeFormat().resolvedOptions().timeZone || ""; } catch (_) { return ""; }
  }
  function invPreviewRequest(sessionId, form) {
    var body = { timeZone: invTimeZone() };
    if (sessionId) body.sessionId = sessionId; else body.parentId = currentDetail && currentDetail.id;
    if (form) {
      body.changes = invFormChanges();
      body.attendees = chosenAttendees();
      var msg = $("invMessage").value;
      if (msg !== inv.baseline) body.invitationMessage = msg;
    }
    return api("/sessions/invitation/preview", { method: "POST", body: JSON.stringify(body) });
  }

  // Opening the editor: ask the server whether this session has invitations,
  // and for the message box's text. Off (404, or enabled false): nothing.
  // A saved session's others invited are on the session already, so they are
  // drawn at once, before the server answers: a save can never leave them
  // out (fault 3 of the live check, 12-17-26). A save pressed before the
  // answer waits for it (invWaitForStart).
  function invEditorStart() {
    invEditorReset();
    var token = inv.token;
    var saved = currentSession && currentSession.id;
    if (saved && !currentSession.invitationsEnabled) return;
    if (!currentDetail) return;
    if (saved) {
      inv.outside = ((currentSession && currentSession.attendeeDetails) || [])
        .filter(function (d) { return d.kind === "outside"; })
        .map(function (d) {
          return { id: d.id, name: d.name, email: d.email, chapterMember: !!d.chapterMember,
            inviteAt: d.chapterMember ? (d.chapterEmail || "") : d.email };
        });
      $("invOthers").hidden = false;
      invRenderOthers();
    }
    var ready = (async function () {
      var p;
      try {
        p = await invPreviewRequest(saved ? currentSession.id : null, !saved);
      } catch (e) {
        if (e.status !== 404) console.warn("session invitations: preview failed", e);
        return;
      }
      if (token !== inv.token || !p || !p.enabled) return;
      inv.on = true;
      inv.baseline = p.message || p.standardMessage || "";
      $("invMessage").value = inv.draftMessage != null ? inv.draftMessage : inv.baseline;
      $("invOthers").hidden = false; $("invMessageBox").hidden = false;
      invRenderOthers();
    })();
    inv.ready = ready;
    ready.then(function () { if (inv.ready === ready) inv.ready = null; });
    return ready;
  }

  // A save pressed while the editor's start is still on its way waits for
  // it, with the spinner on Save and a line in the pop-up's foot saying why
  // (UI-1, UI-8): until then the page does not know whether the save asks
  // Send invitation or Send update. Answers true when the save may go on
  // now, false when a save is already waiting (the press is told so).
  async function invWaitForStart() {
    if (!inv.ready) return true;
    function say(t) {
      if (uiEditorDlg) uiEditorDlg.say(t);
      else { var n = $("editorNotice"); n.textContent = t; n.className = "sx__notice"; if (t) show(n); else hide(n); }
    }
    if (inv.waiting) { say("Still loading. The save goes ahead as soon as the session has loaded."); return false; }
    inv.waiting = true;
    var token = inv.token, wait = inv.ready;
    say("The session is still loading. The save goes ahead as soon as it has loaded.");
    var btn = (uiEditorDlg && uiEditorDlg.el.querySelector(".cbm-dlg__btn--main")) || $("saveSessionBtn");
    var done = window.CBMBusy && CBMBusy.start ? CBMBusy.start(btn) : null;
    try { await wait; } finally { if (done) done(); }
    if (token !== inv.token) return false;   // the editor closed meanwhile
    inv.waiting = false;
    say("");
    return true;
  }

  // "Others invited": the session's outside invitees, each with a tick, one
  // per line with the address an invitation uses (UI-16). The ticks already
  // on the page are kept; a person just added is ticked.
  function invRenderOthers(tickId) {
    var box = $("outsideAttendees");
    var was = {};
    Array.prototype.forEach.call(box.querySelectorAll(".sx__attendee"), function (cb) { was[cb.value] = cb.checked; });
    var chosen = (currentSession && currentSession.attendees) || [];
    box.innerHTML = "";
    if (!inv.outside.length) {
      var none = document.createElement("p"); none.className = "sx__muted sx__inv-none";
      none.textContent = "Nobody else is invited.";
      box.appendChild(none);
    }
    inv.outside.forEach(function (o) {
      var lab = document.createElement("label"); lab.className = "checkgrid__opt sx__inv-other";
      var cb = document.createElement("input"); cb.type = "checkbox"; cb.value = o.id; cb.className = "sx__attendee";
      cb.checked = o.id === tickId ? true : (o.id in was ? was[o.id] : chosen.indexOf(o.id) >= 0);
      lab.appendChild(cb);
      var who = document.createElement("span"); who.className = "sx__inv-who";
      who.textContent = " " + (o.name || o.email || o.id);
      lab.appendChild(who);
      var addr = document.createElement("span"); addr.className = "sx__inv-addr";
      addr.textContent = o.inviteAt || o.email || "no email address";
      lab.appendChild(addr);
      if (o.chapterMember) {
        var mark = document.createElement("span"); mark.className = "sx__inv-mark";
        mark.textContent = "chapter member, not on this record";
        lab.appendChild(mark);
      }
      box.appendChild(lab);
    });
  }

  // --- the pop-up's host: one pop-up at a time (UI-18) ---
  // Inside the session editor's own pop-up (UI_SESSIONS), the editor steps
  // aside and the pop-up takes its place, title and buttons; Cancel brings
  // the editor back as it was. Elsewhere the shared pop-up, or the page's own.
  // spec: {title, body, actions: [{label, main, run(host, button)}], cancel}.
  // host: {say(text), close()}.
  function invHost(spec) {
    if (uiEditorDlg && !$("editorView").hidden) return invHostInEditor(spec);
    if (window.CBMDialog) {
      var h = window.CBMDialog.open({
        title: spec.title, body: spec.body, size: "large", close: spec.cancel || "Cancel",
        actions: spec.actions.map(function (a) {
          return { label: a.label, main: !!a.main, keepOpen: true,
            run: function (d, b) { return a.run(host, b); } };
        }),
      });
      var host = { say: function (t) { h.say(t); }, close: function () { h.close(); } };
      return host;
    }
    return invHostOwn(spec);
  }

  function invHostInEditor(spec) {
    var dlg = uiEditorDlg.el, body = uiEditorDlg.body, view = $("editorView");
    var titleEl = dlg.querySelector(".cbm-dlg__title");
    var buttons = dlg.querySelector(".cbm-dlg__buttons");
    var note = dlg.querySelector(".cbm-dlg__note");
    var oldTitle = titleEl ? titleEl.textContent : "";
    var oldButtons = Array.prototype.slice.call(buttons.childNodes);
    var panel = document.createElement("div"); panel.className = "sx__inv-host";
    panel.appendChild(spec.body);
    view.hidden = true;
    body.appendChild(panel); body.scrollTop = 0;
    if (titleEl) titleEl.textContent = spec.title;
    var host = {
      say: function (t) { if (note) { note.textContent = t || ""; note.hidden = !t; } },
      close: function () {
        if (inv.cancelInEditor !== cancel) return;
        inv.cancelInEditor = null;
        // The editor's pop-up already closed (a save that went through):
        // nothing to bring back.
        if (!document.contains(dlg)) return;
        panel.remove(); view.hidden = false;
        if (titleEl) titleEl.textContent = oldTitle;
        buttons.textContent = ""; oldButtons.forEach(function (n) { buttons.appendChild(n); });
        host.say("");
      },
    };
    function cancel() { host.close(); }
    buttons.textContent = "";
    spec.actions.forEach(function (a) {
      var b = document.createElement("button"); b.type = "button";
      b.className = "cbm-dlg__btn cbm-dlg__btn--" + (a.main ? "main" : "second");
      b.textContent = a.label;
      b.addEventListener("click", function () { a.run(host, b); });
      buttons.appendChild(b);
    });
    var c = document.createElement("button"); c.type = "button";
    c.className = "cbm-dlg__btn cbm-dlg__btn--close"; c.textContent = spec.cancel || "Cancel";
    c.addEventListener("click", cancel);
    buttons.appendChild(c);
    inv.cancelInEditor = cancel;
    host.say("");
    var first = body.querySelector("input, textarea") || buttons.querySelector(".cbm-dlg__btn--main");
    if (first) first.focus();
    return host;
  }

  // The page's own pop-up shell, where the shared pop-up is not loaded.
  function invHostOwn(spec) {
    var overlay = document.createElement("div"); overlay.className = "sx__modal sx__inv-modal";
    overlay.setAttribute("role", "dialog"); overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-labelledby", "invModalTitle");
    var backdrop = document.createElement("div"); backdrop.className = "sx__modal-backdrop";
    var card = document.createElement("div"); card.className = "sx__modal-card sx__confirm sx__inv-card";
    var h = document.createElement("h3"); h.className = "sx__confirm-title"; h.id = "invModalTitle";
    h.textContent = spec.title;
    var scroll = document.createElement("div"); scroll.className = "sx__inv-scroll";
    scroll.appendChild(spec.body);
    var msg = document.createElement("p"); msg.className = "sx__decline-msg"; msg.setAttribute("role", "alert");
    msg.setAttribute("data-cbm-inline", ""); msg.hidden = true;
    var acts = document.createElement("div"); acts.className = "sx__confirm-actions";
    var opener = document.activeElement;
    var host = {
      say: function (t) { msg.textContent = t || ""; msg.hidden = !t; },
      close: function () {
        overlay.remove(); document.removeEventListener("keydown", onKey, true);
        if (opener && document.contains(opener) && opener.focus) opener.focus();
      },
    };
    function onKey(e) { if (e.key === "Escape") { e.stopPropagation(); host.close(); } }
    spec.actions.forEach(function (a) {
      var b = document.createElement("button"); b.type = "button";
      b.className = "cbm-button" + (a.main ? "" : " cbm-button--secondary"); b.textContent = a.label;
      b.addEventListener("click", function () { a.run(host, b); });
      acts.appendChild(b);
    });
    var c = document.createElement("button"); c.type = "button";
    c.className = "cbm-button cbm-button--secondary"; c.textContent = spec.cancel || "Cancel";
    c.addEventListener("click", function () { host.close(); });
    acts.appendChild(c);
    document.addEventListener("keydown", onKey, true);
    card.appendChild(h); card.appendChild(scroll); card.appendChild(msg); card.appendChild(acts);
    overlay.appendChild(backdrop); overlay.appendChild(card);
    document.body.appendChild(overlay);
    var first = card.querySelector("input, textarea") || acts.querySelector("button");
    if (first) first.focus();
    return host;
  }

  // A press that sends something: one at a time, with the spinner (UI-1).
  // A second press while the first is on its way says so (UI-8).
  async function invPress(host, btn, work) {
    if (btn.getAttribute("data-inv-busy")) { host.say("Still sending…"); return; }
    btn.setAttribute("data-inv-busy", "1");
    var done = window.CBMBusy && CBMBusy.start ? CBMBusy.start(btn) : null;
    try { await work(); }
    finally { btn.removeAttribute("data-inv-busy"); if (done) done(); }
  }

  // --- the Send invitation / Send update pop-up (items 3 and 4) ---
  function invPopupBody(model) {
    var root = document.createElement("div"); root.className = "sx__inv-pop";
    function section(label) {
      var s = document.createElement("div"); s.className = "sx__inv-sec";
      var l = document.createElement("div"); l.className = "sx__inv-label"; l.textContent = label;
      s.appendChild(l); root.appendChild(s); return s;
    }
    function lines(parent, rows, cls) {
      var ul = document.createElement("ul"); ul.className = "sx__inv-lines" + (cls ? " " + cls : "");
      rows.forEach(function (r) {
        var li = document.createElement("li");
        if (typeof r === "string") li.textContent = r;
        else r(li);
        ul.appendChild(li);
      });
      parent.appendChild(ul); return ul;
    }
    if (model.problem) {
      var pr = document.createElement("p"); pr.className = "sx__inv-problem"; pr.textContent = model.problem;
      root.appendChild(pr);
    }
    if (model.changes.length) lines(section("What changed"), model.changes);
    var from = document.createElement("p"); from.className = "sx__inv-from"; from.textContent = model.from;
    root.appendChild(from);
    var inv1 = section(model.invited.length === 1 ? "Invited: 1 person" : "Invited: " + model.invited.length + " people");
    lines(inv1, model.invited.map(function (r) {
      return function (li) {
        var n = document.createElement("span"); n.className = "sx__inv-who"; n.textContent = r.name;
        var a = document.createElement("span"); a.className = "sx__inv-addr"; a.textContent = r.email;
        li.appendChild(n); li.appendChild(a);
        if (r.mark) { var m = document.createElement("span"); m.className = "sx__inv-mark"; m.textContent = r.mark; li.appendChild(m); }
      };
    }));
    if (model.notInvited.length) {
      lines(section("Ticked but not invited"), model.notInvited.map(function (r) {
        return function (li) {
          var n = document.createElement("span"); n.className = "sx__inv-who"; n.textContent = r.name;
          var a = document.createElement("span"); a.className = "sx__inv-why"; a.textContent = r.reason;
          li.appendChild(n); li.appendChild(a);
        };
      }));
    }
    var facts = document.createElement("dl"); facts.className = "sx__inv-facts";
    model.facts.forEach(function (f) {
      var dt = document.createElement("dt"); dt.textContent = f[0];
      var dd = document.createElement("dd"); dd.textContent = f[1];
      facts.appendChild(dt); facts.appendChild(dd);
    });
    root.appendChild(facts);
    var ms = section("Message to invitees");
    var ta = document.createElement("textarea"); ta.className = "sx__inv-msg"; ta.rows = 7;
    ta.value = model.message; ta.setAttribute("aria-label", "Message to invitees");
    ms.appendChild(ta);
    var lay = document.createElement("p"); lay.className = "sx__inv-help"; lay.textContent = model.layout;
    ms.appendChild(lay);
    var transcript = null;
    if (model.transcript) {
      var t = model.transcript;
      var ts = section(t.label);
      // Amber: must be acknowledged (UI-6). Styled here, from the tokens, so
      // the sessions stylesheet is unchanged.
      var w = document.createElement("p"); w.className = "sx__inv-from sx__inv-transcript"; w.textContent = t.warning;
      w.style.color = "var(--cbm-marker-amber, #7a4a00)";
      ts.appendChild(w);
      if (t.people.length) lines(ts, t.people);
      var group = "invTranscript" + Math.random().toString(36).slice(2, 8);
      var radios = t.choices.map(function (c) {
        var lab = document.createElement("label"); lab.className = "sx__inv-choice";
        lab.style.display = "flex"; lab.style.alignItems = "center"; lab.style.gap = "8px";
        var r = document.createElement("input"); r.type = "radio"; r.name = group;
        r.checked = t.selected === c.value;
        lab.appendChild(r); lab.appendChild(document.createTextNode(" " + c.label));
        ts.appendChild(lab);
        return { input: r, value: c.value };
      });
      transcript = function () {
        for (var i = 0; i < radios.length; i++) if (radios[i].input.checked) return radios[i].value;
        return null;
      };
    }
    if (model.notes.length) lines(root, model.notes, "sx__inv-notes");
    if (model.cost) {
      var cost = document.createElement("p"); cost.className = "sx__inv-help sx__inv-cost"; cost.textContent = model.cost;
      root.appendChild(cost);
    }
    return { el: root, message: ta, transcript: transcript };
  }

  // Before a save: ask the server what the save would send, then open the
  // pop-up, or save at once ("asked": no pop-up needed). Never two at once.
  async function invBeforeSave(isNew) {
    if (inv.asking) return;
    inv.asking = true;
    var btn = $("saveSessionBtn");
    var done = window.CBMBusy && CBMBusy.start ? CBMBusy.start(btn) : null;
    var p;
    try {
      p = await invPreviewRequest(isNew ? null : currentSession.id, true);
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice("editorNotice", "Nothing was saved. The invitation could not be prepared: " + e.message +
        " Try again in a moment.", "error");
      return;
    } finally { inv.asking = false; if (done) done(); }
    var ask = invAskFor(p, isNew);
    if (!ask) { saveSession("asked"); return; }
    invOpenPopup(p, ask, {
      outside: inv.outside.map(function (o) { return o.id; }),
      choose: async function (choice, message, transcribe) {
        inv.transcribe = (transcribe === true || transcribe === false) ? transcribe : null;
        $("invMessage").value = message;
        return await saveSession(choice);
      },
    });
  }

  // The pop-up itself. opts.choose(choice, message) does the work and
  // answers true when it is done (the pop-up then closes) or a sentence to
  // show in the pop-up's foot.
  function invOpenPopup(p, ask, opts) {
    var model = invPopupModel(p, ask, opts);
    var drawn = invPopupBody(model);
    var host = invHost({
      title: model.title, body: drawn.el, cancel: model.cancel,
      actions: model.buttons.map(function (b) {
        return { label: b.label, main: b.main, run: function (h, btn) {
          return invPress(h, btn, async function () {
            // UI-8: the button stays live; with no transcript choice made, the
            // press says what to do. "Save without inviting" makes no meeting.
            var transcribe = drawn.transcript ? drawn.transcript() : null;
            if (drawn.transcript && transcribe === null && b.choice !== "withoutInviting") {
              h.say(model.transcript.missing);
              return;
            }
            var out = await opts.choose(b.choice, drawn.message.value, transcribe);
            if (out === true) { h.close(); }
            else if (typeof out === "string") h.say(out);
            else h.close();
          });
        } };
      }),
    });
    return host;
  }

  // --- Invite someone else (item 1; rulings SI2, SI4) ---
  function invField(label, type, required, help) {
    var wrap = document.createElement("label"); wrap.className = "sx__inv-field";
    var l = document.createElement("span"); l.className = "sx__inv-flabel"; l.textContent = label;
    if (required) { var r = document.createElement("span"); r.className = "sx__inv-req"; r.textContent = "Required"; l.appendChild(r); }
    var input = document.createElement("input"); input.type = type || "text";
    wrap.appendChild(l); wrap.appendChild(input);
    if (help) { var hp = document.createElement("span"); hp.className = "sx__inv-help"; hp.textContent = help; wrap.appendChild(hp); }
    return { el: wrap, input: input };
  }

  // The three required values, checked on the press: the sentence naming
  // what is missing, or "" when all three are there. Pure.
  function invMissing(values) {
    var names = [["firstName", "the first name"], ["lastName", "the last name"], ["emailAddress", "the email address"]];
    var gone = names.filter(function (n) { return !String(values[n[0]] || "").trim(); }).map(function (n) { return n[1]; });
    if (!gone.length) {
      return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(values.emailAddress).trim()) ? ""
        : "\"" + String(values.emailAddress).trim() + "\" is not an email address. Check it and try again.";
    }
    var said = gone.length === 1 ? gone[0] : gone.slice(0, -1).join(", ") + " and " + gone[gone.length - 1];
    return "Enter " + said + ".";
  }

  // The person found, in the pop-up's words: who they are, their company,
  // whether they are a chapter member, and where the invitation goes. Pure.
  function invPersonLines(c) {
    var out = [c.name + (c.companyName ? ", " + c.companyName : "")];
    if (c.kind === "member") out.push("One of this record's members. Add to this session ticks them in the list.");
    else if (c.kind === "contact" && !c.former) out.push("Already a contact of this record. Add to this session ticks them in the list.");
    else if (!c.canInvite) out.push(c.message || ("This person cannot be invited: " + (c.reason || "no reason was given") + "."));
    else if (c.chapterMember) out.push("Chapter member, not on this record. The invitation goes to " + c.inviteAt + ".");
    else out.push("Not a chapter member. The invitation goes to " + (c.inviteAt || c.email) + ".");
    return out;
  }

  function invOpenInviteOther() {
    if (!currentDetail) return;
    if (!inv.on) {   // UI-8: the press says why it cannot act
      notice("editorNotice", inv.ready ? "The invitation is still loading. Try again in a moment."
        : "The invitation could not be loaded, so nobody can be added now. Close the session and open it again.", "error");
      return;
    }
    var root = document.createElement("div"); root.className = "sx__inv-pop sx__inv-other-pop";
    var row = document.createElement("div"); row.className = "sx__inv-row";
    var first = invField("First name", "text", true), last = invField("Last name", "text", true),
      email = invField("Email address", "email", true);
    row.appendChild(first.el); row.appendChild(last.el); row.appendChild(email.el);
    root.appendChild(row);
    var found = document.createElement("div"); found.className = "sx__inv-found"; found.hidden = true;
    root.appendChild(found);
    // The short form (SI4): phone and company, both optional.
    var shortForm = document.createElement("div"); shortForm.className = "sx__inv-short"; shortForm.hidden = true;
    var intro = document.createElement("p"); intro.className = "sx__inv-help";
    intro.textContent = "Nobody with this address is known yet. A new contact is made for this person; the phone and the company are optional.";
    shortForm.appendChild(intro);
    var srow = document.createElement("div"); srow.className = "sx__inv-row";
    var phone = invField("Phone", "tel", false);
    srow.appendChild(phone.el);
    var compWrap = document.createElement("label"); compWrap.className = "sx__inv-field sx__inv-company";
    var cl = document.createElement("span"); cl.className = "sx__inv-flabel"; cl.textContent = "Company";
    compWrap.appendChild(cl);
    var company = { choice: null, list: [], confirmed: "" };
    var combo = makeCombobox({
      placeholder: "Type to search companies…",
      onSelect: function (id, o) { company.choice = id ? { id: id, name: o.name || o.label } : null; },
    });
    var searchTimer = null;
    combo.input.addEventListener("input", function () {
      company.choice = null;
      clearTimeout(searchTimer);
      var text = combo.input.value.trim();
      if (text.length < 2) { company.list = []; combo.setOptions([]); return; }
      searchTimer = setTimeout(function () {
        api("/contactcompanies?q=" + encodeURIComponent(text)).then(function (r) {
          company.list = (r && r.companies) || [];
          combo.setOptions(company.list.map(function (a) { return { id: a.id, name: a.name, label: a.name }; }));
          if (document.activeElement === combo.input) combo.input.dispatchEvent(new Event("focus"));
        }, function () { /* the typed name still works */ });
      }, 250);
    });
    compWrap.appendChild(combo.el);
    srow.appendChild(compWrap);
    shortForm.appendChild(srow);
    root.appendChild(shortForm);

    var state = { step: "ask", person: null };
    function values() {
      return { firstName: first.input.value.trim(), lastName: last.input.value.trim(),
        emailAddress: email.input.value.trim().toLowerCase() };
    }
    var mainBtn = null;
    function setStep(step) {
      state.step = step;
      found.hidden = step !== "found"; shortForm.hidden = step !== "new";
      if (mainBtn) mainBtn.textContent = step === "found" ? "Add to this session"
        : step === "new" ? "Create and add to this session" : "Look up";
    }
    // A changed address starts the look-up again.
    [first.input, last.input, email.input].forEach(function (i) {
      i.addEventListener("input", function () { if (state.step !== "ask" && i === email.input) { state.person = null; setStep("ask"); } });
    });

    function added(contact) {
      var known = inv.outside.filter(function (o) { return o.id === contact.id; })[0];
      if (!known) {
        inv.outside.push({ id: contact.id, name: contact.name, email: contact.email,
          inviteAt: contact.inviteAt || contact.email, chapterMember: !!contact.chapterMember });
      }
      invRenderOthers(contact.id);
      stashSessionDraft();
    }
    function tickOnRecord(contact) {
      var cb = Array.prototype.filter.call($("attendees").querySelectorAll(".sx__attendee"), function (x) {
        return x.value === contact.id;
      })[0];
      if (cb) { cb.checked = true; return true; }
      return false;
    }
    async function send(mode, extra) {
      var body = Object.assign(values(), { mode: mode }, extra || {});
      return api("/records/" + encodeURIComponent(currentDetail.id) + "/outside-invitees",
        { method: "POST", body: JSON.stringify(body) });
    }
    function companyChoice(h) {
      if (company.choice) return { accountId: company.choice.id };
      var typed = combo.input.value.replace(/\s+/g, " ").trim();
      if (!typed) return {};
      var intent = qaddCompanyIntent(typed, company.list);
      if (intent.kind === "exact") return { accountId: intent.company.id };
      if (intent.several) {
        h.say("More than one company is named \"" + typed + "\". Pick one from the list.");
        return null;
      }
      if (company.confirmed === typed.toLowerCase()) return { newCompanyName: typed };
      company.confirmed = typed.toLowerCase();
      h.say("\"" + typed + "\" is not a company we know. To create it as a new company, press " +
        "Create and add to this session again. To choose a known company, pick it from the list.");
      return null;
    }

    var host = invHost({
      title: "Invite someone else", body: root, cancel: "Cancel",
      actions: [{ label: "Look up", main: true, run: function (h, btn) {
        mainBtn = btn;
        return invPress(h, btn, async function () {
          var missing = invMissing(values());
          if (missing) { h.say(missing); return; }
          h.say("");
          try {
            if (state.step === "ask") {
              var r = await send("find");
              if (r.found && r.contact) {
                state.person = r.contact;
                found.innerHTML = "";
                invPersonLines(r.contact).forEach(function (t, i) {
                  var p = document.createElement("p"); p.className = i ? "sx__inv-help" : "sx__inv-who";
                  p.textContent = t; found.appendChild(p);
                });
                setStep("found");
              } else {
                setStep("new");
                phone.input.focus();
              }
              return;
            }
            if (state.step === "found") {
              var c = state.person;
              if (c.kind === "member" || (c.kind === "contact" && !c.former)) {
                if (tickOnRecord(c)) { h.close(); return; }
                h.say(c.name + " is on this record but not in the list of people to invite.");
                return;
              }
              if (!c.canInvite) { h.say(c.message || "This person cannot be invited."); return; }
              var a = await send("add");
              if (a.added && a.contact) { added(a.contact); h.close(); return; }
              h.say(a.message || "This person was not added.");
              return;
            }
            var extra = companyChoice(h);
            if (extra === null) return;
            if (phone.input.value.trim()) extra.phoneNumber = phone.input.value.trim();
            var made = await send("create", extra);
            if (made.added && made.contact) {
              added(made.contact);
              h.close();
              if (made.phoneDropped) notice("editorNotice", "The phone number did not look like a phone number, so it was not stored.", "warn");
              return;
            }
            if (made.contact && made.contact.kind !== "outside") {
              if (tickOnRecord(made.contact)) { h.close(); return; }
            }
            h.say(made.message || "This person was not added.");
          } catch (e) {
            if (e.status === 401) { showLogin(); return; }
            h.say(e.message || "That did not work. Try again.");
          }
        });
      } }],
    });
    // The main button is the host's; find it so its words can follow the step.
    if (!mainBtn) {
      var scope = (uiEditorDlg && uiEditorDlg.el) || document;
      var btns = scope.querySelectorAll(".cbm-dlg__btn--main, .sx__inv-modal .cbm-button:not(.cbm-button--secondary)");
      mainBtn = btns[btns.length - 1] || null;
    }
    first.input.focus();
    return host;
  }

  // --- the Invitation section on a saved session (item 5) ---
  function invSection(s) {
    if (!s.invitationsEnabled) return null;
    var st = s.invitation || {};
    var cancelled = statusClass(s.status) === "cancelled";
    var scheduledFuture = isFutureSession(s);
    if (!cancelled && !st.status && !st.hasEvent && !scheduledFuture) return null;
    var state = invSectionState(st, cancelled);
    if (!state) return null;
    var zone = vZone("INVITATION");
    zone.classList.add("sx__inv-zone");
    var head = document.createElement("div"); head.className = "sx__inv-head";
    var line = document.createElement("p"); line.className = "sx__inv-state is-" + state.kind;
    line.textContent = state.line + (state.kind === "sent" ? "." : "");
    head.appendChild(line);
    if (cancelled) { zone.appendChild(head); return zone; }   // nothing more to read from Google
    if (state.button) {
      var b = document.createElement("button"); b.type = "button"; b.className = "cbm-button cbm-button--secondary sx__inv-act";
      b.textContent = state.button;
      b.addEventListener("click", function () { invSectionPress(s, state, b); });
      head.appendChild(b);
    }
    zone.appendChild(head);
    if (state.kind === "none" || state.kind === "others") return zone;
    var list = document.createElement("div"); list.className = "sx__inv-answers";
    list.textContent = st.hasEvent ? "Reading the answers from Google…" : "";
    zone.appendChild(list);
    var sid = s.id;
    var load = api("/sessions/" + encodeURIComponent(sid) + "/invitation").then(function (r) {
      invDrawAnswers(list, line, state, r, !!st.hasEvent);
    }, function () {
      list.textContent = "The answers could not be read. Open the session again in a minute.";
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(list, load);
    return zone;
  }

  function invDrawAnswers(list, line, state, r, hasEvent) {
    list.innerHTML = "";
    if (!r || !r.enabled) return;
    var org = r.organizer || {};
    if (state.kind === "sent" && org.name) {
      line.textContent = state.line + ", from " + (org.isYou ? "your calendar" : org.name + "'s calendar") + ".";
    }
    var ul = document.createElement("ul"); ul.className = "sx__inv-lines";
    (r.invitees || []).forEach(function (p) {
      var li = document.createElement("li");
      var n = document.createElement("span"); n.className = "sx__inv-who"; n.textContent = p.name || p.email;
      li.appendChild(n);
      var a = document.createElement("span"); a.className = "sx__inv-addr"; a.appendChild(emailComposeLink(p.email));
      li.appendChild(a);
      if (r.repliesRead) {
        var w = document.createElement("span");
        var word = p.onEvent === false ? "Not on the invitation yet" : (p.answer || "No answer yet");
        w.className = "sx__inv-answer " + (p.onEvent === false ? "is-none" : invAnswerClass(p.answer));
        w.textContent = word;
        li.appendChild(w);
      }
      ul.appendChild(li);
    });
    if ((r.invitees || []).length) list.appendChild(ul);
    else { var none = document.createElement("p"); none.className = "sx__muted"; none.textContent = "Nobody is invited."; list.appendChild(none); }
    if (hasEvent && !r.repliesRead) {
      var q = document.createElement("p"); q.className = "sx__inv-help"; q.textContent = "The answers could not be read. Open the session again in a minute.";
      list.appendChild(q);
    }
    if ((r.notInvited || []).length) {
      var l2 = document.createElement("div"); l2.className = "sx__inv-label"; l2.textContent = "Ticked but not invited";
      list.appendChild(l2);
      var ul2 = document.createElement("ul"); ul2.className = "sx__inv-lines";
      r.notInvited.forEach(function (p) {
        var li = document.createElement("li");
        var n = document.createElement("span"); n.className = "sx__inv-who"; n.textContent = p.name || "A contact";
        var y = document.createElement("span"); y.className = "sx__inv-why"; y.textContent = p.reason;
        li.appendChild(n); li.appendChild(y); ul2.appendChild(li);
      });
      list.appendChild(ul2);
    }
  }

  // The section's buttons: Send invitation and Send update open the pop-up
  // first (nothing goes out unseen); Send again sends at once, since the
  // member saw the pop-up when the first attempt was made.
  function invSectionPress(s, state, btn) {
    if (btn.getAttribute("data-inv-busy")) { notice("viewNotice", "Still sending…", "warn"); return; }
    btn.setAttribute("data-inv-busy", "1");
    var done = window.CBMBusy && CBMBusy.start ? CBMBusy.start(btn) : null;
    function finish() { btn.removeAttribute("data-inv-busy"); if (done) done(); }
    if (state.kind === "notSent") {
      invSendNow(s.id, null).then(function (out) {
        finish();
        if (typeof out === "string") notice("viewNotice", out, "error");
      });
      return;
    }
    api("/sessions/invitation/preview", { method: "POST",
      body: JSON.stringify({ sessionId: s.id, timeZone: invTimeZone() }) }).then(function (p) {
      finish();
      var ask = state.kind === "notNotified" || state.kind === "tied" ? "update" : "invitation";
      if (!p || !p.enabled) { notice("viewNotice", "Invitations are not available on this system.", "error"); return; }
      if (ask === "invitation" && p.kind !== "invitation") {
        notice("viewNotice", p.problem || (p.past ? "This session starts in the past, so no invitation can be sent."
          : "Only a session whose status is Scheduled has an invitation, so nothing can be sent."), "error");
        return;
      }
      if (p.problem) { notice("viewNotice", p.problem, "error"); return; }
      if (state.kind === "tied" && !(p.changes || []).length) {
        notice("viewNotice", "The calendar entry already has this session's title, time and guests, so there is nothing to send.", "warn");
        return;
      }
      invOpenPopup(p, ask, {
        section: true,
        outside: (s.outsideInvitees || []),
        choose: function (choice, message, transcribe) { return invSendNow(s.id, message, transcribe); },
      });
    }, function (e) {
      finish();
      if (e.status === 401) { showLogin(); return; }
      notice("viewNotice", "The invitation could not be prepared: " + e.message, "error");
    });
  }

  // Send invitation / Send again / Send update from the section. Answers
  // true when done, or the failure in words for the pop-up's foot.
  async function invSendNow(sessionId, message, transcribe) {
    var out;
    var body = message == null ? {} : { invitationMessage: message };
    if (transcribe === true || transcribe === false) body.meetingTranscribed = transcribe;
    try {
      out = await api("/sessions/" + encodeURIComponent(sessionId) + "/invitation/send", {
        method: "POST", body: JSON.stringify(body),
      });
    } catch (e) {
      if (e.status === 401) { showLogin(); return true; }
      return e.message || "That did not work. Try again.";
    }
    var words = invOutcomeWords(out && out.calendar, "");
    if (words && words.error && message != null) return words.text;
    await loadSessionView();
    if (words) notice("viewNotice", words.text, words.error ? "error" : "success",
      invButtonWords(out && out.calendar, "send") || undefined);
    return true;
  }

  // --- attendees ---
  // The record's CBM contacts (the server-resolved set: assigned manager +
  // co-mentors, each with a real Contact id) — attendee-picker options
  // alongside the client contacts.
  function cbmAttendeeOptions() {
    return ((currentDetail && currentDetail.cbmContacts) || [])
      .filter(function (c) { return c.contactId; })
      .map(function (c) { return { id: c.contactId, name: c.name }; });
  }

  // Default invitees on a NEW session: every related contact (client/partner/
  // sponsor contacts) plus every CBM contact, deduped.
  function defaultAttendees() {
    var ids = ((currentDetail && currentDetail.contacts) || []).map(function (c) { return c.id; });
    cbmAttendeeOptions().forEach(function (c) { if (ids.indexOf(c.id) < 0) ids.push(c.id); });
    return ids;
  }

  function renderAttendees() {
    var box = $("attendees"); box.innerHTML = "";
    var contacts = (currentDetail && currentDetail.contacts) || [];
    var chosen = (currentSession && currentSession.attendees) || [];
    var seen = {};
    contacts.forEach(function (c) { seen[c.id] = true; });
    var cbm = cbmAttendeeOptions().filter(function (c) { return !seen[c.id]; });
    $("noAttendeeOptions").hidden = contacts.length + cbm.length > 0;
    function option(c, tagText) {
      var lab = document.createElement("label"); lab.className = "checkgrid__opt";
      var cb = document.createElement("input"); cb.type = "checkbox"; cb.value = c.id; cb.checked = chosen.indexOf(c.id) >= 0;
      cb.className = "sx__attendee";
      lab.appendChild(cb); lab.appendChild(document.createTextNode(" " + (c.name || c.id) + (tagText ? " " + tagText : "")));
      box.appendChild(lab);
    }
    contacts.forEach(function (c) { option(c, ""); });
    cbm.forEach(function (c) { option(c, "({{abbr}})"); });
    if (inv.on) invRenderOthers();   // Others invited (#140)
  }

  // The ticked attendees: the record's people, and the others invited (#140;
  // that list is empty while session invitations are off).
  function chosenAttendees() {
    return Array.prototype.map.call(document.querySelectorAll("#attendees .sx__attendee:checked, #outsideAttendees .sx__attendee:checked"), function (c) { return c.value; });
  }

  // The editor form's CURRENT value for a field (changed or not).
  function editorFieldValue(name) {
    var el = $("sessionForm").querySelector('[data-field="' + name + '"]');
    return el ? readField(el) : null;
  }

  // True if the editor form or attendees differ from their render-time values.
  function editorHasUnsavedChanges() {
    var dirty = false;
    Array.prototype.forEach.call($("sessionForm").querySelectorAll("[data-field]"), function (el) {
      if (JSON.stringify(readField(el)) !== editorSnapshot[el.dataset.field]) dirty = true;
    });
    if (dirty) return true;
    if (inv.on && $("invMessage").value !== inv.baseline) return true;   // the message (#140)
    var orig = ((currentSession && currentSession.attendees) || []).slice().sort().join(",");
    var now = chosenAttendees().slice().sort().join(",");
    return orig !== now;
  }

  // Leaving the editor: if there are unsaved changes, offer to Save / Discard /
  // Keep editing (Save persists then returns; Discard drops them and returns).
  function leaveEditor() {
    // A session invitations pop-up standing in the editor's pop-up (#140):
    // Cancel and Escape bring the editor back.
    if (inv.cancelInEditor) { inv.cancelInEditor(); return; }
    // Escape on the past-date question (#167) does what its way back does.
    if (pastStartBack) { pastStartBack(); return; }
    if (!currentDetail) return;
    if (!editorHasUnsavedChanges()) { openDetail(currentDetail.id); return; }
    if (uiEditorDlg) {   // one pop-up at a time: the question takes the session pop-up's foot (UI-18)
      uiEditorDlg.ask("You have unsaved changes. Save them before going back?", [
        { label: "Save changes", main: true, run: function () { saveSession(); return false; } },
        { label: "Discard", danger: true, run: function () {
          var dk = sessionDraftKey(); if (dk) clearEditDraft(dk);
          openDetail(currentDetail.id); return false;
        } },
      ], "Keep editing");
      return;
    }
    openConfirm({
      title: "Unsaved changes",
      msg: "You have unsaved changes. Save them before going back?",
      saveLabel: "Save changes", discardLabel: "Discard", cancelLabel: "Keep editing",
      onSave: function () { saveSession(); },  // saveSession returns to the record on success
      onDiscard: function () {
        var dk = sessionDraftKey();  // deliberate discard clears the stash too
        if (dk) clearEditDraft(dk);
        openDetail(currentDetail.id);
      },
    });
  }

  // A save that leaves the session Completed with a future "Next session" date
  // auto-creates the agreed follow-up session server-side (all client + CBM
  // contacts invited). This mirrors the server's own guards so the invite
  // prompt only appears when a follow-up will actually be created: the value
  // must be a future date, the save must establish it (new session, or status/
  // next-date changed on an edit), and no session may already sit at that
  // date/time nor any upcoming Scheduled session exist on the record.
  function followUpPlan() {
    if (!currentDetail) return null;
    if ((editorFieldValue("status") || "") !== "Completed") return null;
    var nd = editorFieldValue("nextSessionDateTime");
    if (!nd) return null;
    var t = parseNaive(nd);
    if (!t || t <= Date.now()) return null;
    var isNew = !(currentSession && currentSession.id);
    if (!isNew &&
        JSON.stringify(editorFieldValue("status")) === editorSnapshot.status &&
        JSON.stringify(nd) === editorSnapshot.nextSessionDateTime) return null;
    var blocked = ((currentDetail.sessions) || []).some(function (s) {
      if (s.dateStart === nd) return true;
      var d = parseNaive(s.dateStart);
      return statusClass(s.status) === "scheduled" && d && d > Date.now();
    });
    return blocked ? null : { when: nd };
  }

  // A Scheduled session whose start has already passed is asked about before
  // it is saved (#167): a question, never a refusal. Asked when the session is
  // new, or when its start or its status changed in this edit, so an old
  // Scheduled session saved for its notes is not. The start agreed to is
  // remembered until the editor opens again, so every later step of the same
  // save (the calendar and invitation pop-ups enter saveSession again) goes
  // on without asking twice, and another past date is asked about afresh.
  var pastStartAgreed = null;
  var pastStartBack = null;   // the way back, while the question stands in the pop-up's foot
  function pastStartToAsk(isNew) {
    var start = editorFieldValue("dateStart"), status = editorFieldValue("status");
    if ((status || (isNew ? "Scheduled" : "")) !== "Scheduled") return null;
    var d = parseNaive(start);
    if (!d || d.getTime() >= Date.now() || start === pastStartAgreed) return null;
    if (!isNew && JSON.stringify(start) === editorSnapshot.dateStart &&
        JSON.stringify(status) === editorSnapshot.status) return null;
    return start;
  }
  // The date as the page shows dates, in the member's own time; with the time
  // when the day is today, where the date alone would not read as past.
  function pastStartWords(start) {
    var d = parseNaive(start), today = isTodayLocal(start);
    var day = window.CBMFormat ? CBMFormat.date(d)
      : d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
    return "This date is in the past: " + day +
      (today ? ", " + fmtTimeText(d.getHours(), d.getMinutes()) : "") + ". Is that right?";
  }
  function focusSessionStart() {
    var el = $("sessionForm").querySelector('[data-field="dateStart"]');
    if (!el) return;
    var panel = el.closest(".tab-panel");
    if (panel && panel.hidden) activateTab(panel.dataset.panel);
    var box = el.querySelector(".cbm-date__box") || el.querySelector(".cbm-dt__date") || el;
    if (box.scrollIntoView) box.scrollIntoView({ block: "center" });
    box.focus();
  }
  function askPastStart(start) {
    var text = pastStartWords(start), yes = "Save with this date", no = "Change the date";
    if (!uiEditorDlg) {   // the page's own form
      openConfirm({
        title: "Check the date", msg: text, saveLabel: yes, cancelLabel: no,
        onSave: function () { pastStartAgreed = start; saveSession(); },
        onCancel: focusSessionStart,
      });
      return;
    }
    // One pop-up at a time: the question takes the session pop-up's foot
    // (UI-18). Either answer first puts the pop-up's own buttons back.
    var dlg = uiEditorDlg.el, back = null;
    uiEditorDlg.ask(text, [{ label: yes, main: true, run: function () {
      pastStartAgreed = start;
      back.click();
      dlg.querySelector(".cbm-dlg__btn--main").click();   // the pop-up's own Save session
      return false;
    } }], no);
    back = dlg.querySelector(".cbm-dlg__buttons .cbm-dlg__btn--close");
    back.addEventListener("click", function () {
      pastStartBack = null;
      if (pastStartAgreed !== start) focusSessionStart();
    });
    pastStartBack = function () { back.click(); };
  }

  // calendarDecision: undefined = not asked yet; "create" = auto-create the
  // Google Calendar event as usual; "skip" = the user chose to schedule the
  // meeting manually (the session still saves, no event/invitations).
  // followUpDecision: undefined = not asked yet; "invite"/"skip" = whether the
  // auto-created follow-up session should send calendar invitations.
  async function saveSession(calendarDecision, followUpDecision) {
    if (!currentDetail) return;
    // A save is already in flight. Guarding here (not on the Save button) is
    // what makes this cover the dialog and calendar-prompt entry points too.
    if (savingSession) return;
    // A date and time with only one half filled in is refused in words under
    // its field, never saved without it (#133, UI-28): Next session's date
    // was once dropped behind "Session saved".
    var dtProblems = dateTimeProblems($("sessionForm"));
    if (dtProblems.length) { notice("editorNotice", "Not saved. " + dtProblems.join(" "), "error"); return; }
    // Enforce the CRM's required fields (e.g. dateStart) client-side so the user
    // gets a clear message instead of a raw CRM 400 (validationFailure).
    var missing = [];
    Array.prototype.forEach.call($("sessionForm").querySelectorAll("[data-required]"), function (el) {
      var v = readField(el);
      if (v == null || v === "" || (Array.isArray(v) && v.length === 0)) missing.push(el.dataset.label || el.dataset.field);
    });
    if (missing.length) { notice("editorNotice", "Please complete: " + missing.join(", "), "error"); return; }
    var isNew = !(currentSession && currentSession.id);
    // The past-date question (#167) comes before every other question; a
    // decision already taken means it has been passed.
    if (calendarDecision === undefined && followUpDecision === undefined) {
      var pastStart = pastStartToAsk(isNew);
      if (pastStart) { askPastStart(pastStart); return; }
    }
    // A session made from a calendar entry sends nothing, so nothing is asked (#178).
    if (calendarEntry && calendarDecision === undefined) calendarDecision = "asked";
    // Session invitations (#140): a save pressed while the editor is still
    // asking the server about its invitation waits for the answer.
    if (calendarDecision === undefined && inv.ready) {
      if (await invWaitForStart()) saveSession(calendarDecision, followUpDecision);
      return;
    }
    // Session invitations (#140): the server says what the save would send,
    // and the Send invitation or Send update pop-up asks first. Re-enters
    // with the member's choice. Off: inv.on is false and nothing changes.
    if (calendarDecision === undefined && inv.on && config && config.gcalEnabled) {
      invBeforeSave(isNew);
      return;
    }
    // A NEW Scheduled session with a start time would auto-create a Google
    // Calendar event and email invitations — ask first, so the user can save
    // without an invite and schedule the meeting manually. The chosen button
    // re-enters saveSession with the decision; Keep editing just closes.
    if (isNew && calendarDecision === undefined && config && config.gcalEnabled
        && (editorFieldValue("status") || "Scheduled") === "Scheduled"
        && editorFieldValue("dateStart")
        && !startsInPast(editorFieldValue("dateStart"))) {
      show($("gcalModal"));
      $("gcalCreate").focus();
      return;
    }
    // Closing a session with an agreed next date books the follow-up session —
    // ask whether to send its calendar invitations (the follow-up is created
    // either way; Keep editing aborts the save). Mutually exclusive with the
    // new-Scheduled prompt above (this one requires status Completed).
    var followUp = followUpDecision === undefined ? followUpPlan() : null;
    if (followUp && config && config.gcalEnabled) {
      openConfirm({
        title: "Schedule the next session",
        msg: "This will create the agreed next session on " + fmtWhen(followUp.when) +
          " for all client and {{abbr}} contacts. Send calendar invitations now?",
        saveLabel: "Send invites", discardLabel: "Don't send invites",
        cancelLabel: "Keep editing",
        onSave: function () { saveSession(calendarDecision, "invite"); },
        onDiscard: function () { saveSession(calendarDecision, "skip"); },
      });
      return;
    }
    var changes = {};
    Array.prototype.forEach.call($("sessionForm").querySelectorAll("[data-field]"), function (el) {
      var v = readField(el);
      // On create send every field (it's a new record, and the pre-filled name
      // must reach the CRM verbatim). On update send only fields the user changed
      // (diff vs. the render-time snapshot) so a drifted, untouched enum isn't
      // re-sent and rejected.
      if (isNew || JSON.stringify(v) !== editorSnapshot[el.dataset.field]) changes[el.dataset.field] = v;
    });
    // Duration is virtual in the CRM (dateEnd − dateStart): when the start or the
    // duration changed, store it by sending the recomputed dateEnd instead.
    if ("dateStart" in changes || "duration" in changes) {
      var ds = editorFieldValue("dateStart"), dur = editorFieldValue("duration");
      if (ds && dur) changes.dateEnd = stampPlusSeconds(ds, dur);
    }
    delete changes.duration;
    // Pasted-image references go back to the CRM-native stored form
    // (?entryPoint=attachment&amp;id=…) so EspoCRM binds + renders them.
    storedFormChanges(changes);
    var attendees = chosenAttendees();
    var dkey = sessionDraftKey();  // captured now — a create's "new" key is gone after
    savingSession = true;
    $("saveSessionBtn").disabled = true;
    try {
      var saved;
      if (currentSession && currentSession.id) {
        saved = await api("/sessions/" + encodeURIComponent(currentSession.id), {
          method: "PUT", body: JSON.stringify(Object.assign({
            changes: changes, attendees: attendees,
            skipFollowUpInvite: followUpDecision === "skip",
          }, invSaveFields(inv.on, calendarDecision, $("invMessage").value, inv.baseline, inv.transcribe)))
        });
      } else {
        saved = await api("/records/" + encodeURIComponent(currentDetail.id) + "/sessions", {
          method: "POST",
          body: JSON.stringify(Object.assign({
            changes: changes, attendees: attendees,
            skipCalendar: calendarDecision === "skip",
            skipFollowUpInvite: followUpDecision === "skip",
            submissionToken: editorCreateToken,
          }, calendarEntry ? { calendarEntryId: calendarEntry.entryId } : {}, invSaveFields(inv.on, calendarDecision, $("invMessage").value, inv.baseline, inv.transcribe)))
        });
      }
      if (dkey) clearEditDraft(dkey);  // saved => the stashed draft is obsolete
      // A new session made from an evaluation round (phase 4) is linked to the
      // round's records; a failed link is a warning, the session stands.
      var reviewExtra = "";
      if (isNew && evlReviewRound && saved && saved.id) {
        var rr = evlReviewRound; evlReviewRound = null;
        try {
          await evlLinkReviewSession(rr, saved.id);
          reviewExtra = " It is the review session for evaluation round " + rr + ".";
        } catch (le) {
          reviewExtra = " It could not be linked as round " + rr + "'s review session (" +
            le.message + "): link it from the Evaluations tab.";
        }
      }
      // Await the re-fetch: openDetail hides detailNotice while rendering, so
      // showing the notice first would get it wiped a moment later.
      await openDetail(currentDetail.id);
      // The calendar hook is best-effort (the session saved either way) — the
      // notice just tells the user what happened to the Google Calendar event.
      // A completed session on a still-Assigned engagement also moves the
      // engagement to Active server-side; tell the user when that happened.
      var eng = saved && saved.engagement;
      var engExtra = "";
      if (eng && eng.activated) engExtra = " The engagement status is now Active.";
      else if (eng) engExtra = " (The engagement status could not be updated to Active: " + (eng.error || "unknown error") + ")";
      // A follow-up write failing after the session exists (attendee attach,
      // invite send) is a WARNING on a successful save — never a failure that
      // invites re-creating the session.
      var warnExtra = "";
      if (saved && saved.warning) warnExtra += " " + saved.warning;
      var cal = saved && saved.calendar;
      // Session invitations (#140): the outcome in the Invitation section's words.
      var invWords = invOutcomeWords(cal, "Session saved.");
      if (cal && cal.ok && cal.inviteError && !invWords) warnExtra += " " + cal.inviteError;
      // The auto-created follow-up session (Completed save with a next date).
      var fu = saved && saved.followUp;
      // No calendar event on a test system (an invented training address):
      // the member is told in a pop-up, never only "Done" on the button
      // (#133 S3b-2, sitting of 12-19-26: Send invites showed nothing).
      var noEvent = !!(cal && cal.sandbox) || !!(fu && fu.created && fu.calendar && fu.calendar.sandbox);
      if (fu && fu.created) {
        engExtra += " The next session was scheduled for " + fmtWhen(fu.dateStart) + ".";
        var fcal = fu.calendar;
        var fuWords = invOutcomeWords(fcal, "");
        if (fuWords) {
          if (fuWords.error) warnExtra += " For the next session: " + fuWords.text;
          else if (fuWords.text) engExtra += " For the next session: " + fuWords.text;
        } else if (fcal && fcal.ok === false && !fcal.disabled) {
          warnExtra += " The next session's calendar invitation was not sent: " + (fcal.error || "the reason was not given") + ". Open that session and press Save session to send it.";
        } else if (fcal && fcal.ok && fcal.declined) {
          engExtra += " No calendar invite was sent for it.";
        } else if (fcal && fcal.sandbox) {
          engExtra += " No calendar event was made for it: " + fcal.note + ".";
        }
        if (fu.warning) warnExtra += " " + fu.warning;
      } else if (fu && fu.created === false) {
        warnExtra += " The agreed next session could not be created automatically (" +
          (fu.error || "unknown error") + ") — add it with the Add Session button.";
      }
      var msg, style = warnExtra ? "error" : noEvent ? "warn" : "success";
      if (cal && cal.notice) {   // the entry is another person's (#178): what to ask them
        msg = "Session saved. " + cal.notice;
        if (style === "success") style = "warn";
      } else if (invWords) {
        msg = invWords.text;
        if (invWords.error) style = "error";
      } else if (cal && cal.ok === false && !cal.disabled) {
        msg = "Session saved, but the Google Calendar invitation failed: " + (cal.error || "unknown error");
        style = "error";
      } else if (cal && cal.ok && cal.meetLink) {
        msg = cal.inviteError ? "Session saved. The calendar event was created." : "Session saved. The calendar invitations were sent.";
      } else if (cal && cal.ok && cal.cancelled) {
        msg = "Session saved. The calendar event was cancelled.";
      } else if (cal && cal.ok && cal.updated) {
        msg = "Session saved. The calendar event was updated.";
      } else if (cal && cal.sandbox) {
        msg = "Session saved. No calendar event was made: " + cal.note + ".";
      } else if (cal && cal.ok && cal.declined) {
        msg = "Session saved. No calendar invitation was made, so send one yourself.";
      } else {
        msg = "Session saved.";
      }
      notice("detailNotice", msg + engExtra + reviewExtra + warnExtra, style,
        invButtonWords(cal, calendarDecision) || undefined);   // #140: the outcome on the button
      return true;
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      if (e.detail && e.detail.calendarEntry) {   // #178: the entry cannot be used now
        askOrdinary(e.detail.message, followUpDecision);
        return false;
      }
      // A bare "Request failed (NNN)" means the server (or the platform edge —
      // e.g. a 504) answered without a readable detail. Say what the user
      // actually needs to know: nothing typed is lost, and what to do next.
      var m = e.message || "The save failed.";
      var bare = /^Request failed \((\d+)\)$/.exec(m);
      if (bare) {
        m = "The save failed (server error " + bare[1] + "). Nothing you typed "
          + "has been lost — it is still in this editor and auto-saved as a "
          + "draft. Please try again; if it keeps failing, tell {{abbr}} staff "
          + "which record and the time it happened.";
      }
      notice("editorNotice", m, "error");
      return false;
    } finally { savingSession = false; $("saveSessionBtn").disabled = false; }
  }
})();
