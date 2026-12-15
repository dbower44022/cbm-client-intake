/* View Contact page — /directory/contacts/record/{id}. Its own tab (opened
   from the Contacts/Mentors directory grids via a stable named window), two
   tabs: Overview (the contact's CRM-layout-driven panels, shared with the
   grid pop-up via detail-render.js) and Communications (the signed-in user's
   own email conversations with THIS contact — list, thread view, reply /
   reply-all / forward, compose with templates + signature + attachments,
   Add emails, Remove). The comms UI is a port of the session tools'
   Communications tab scoped to one contact; the server enforces the
   only-my-conversations rule. Fresh single IIFE — helpers are ported ONCE
   (the known shared-scope collision burn). */
(function () {
  "use strict";

  var segs = location.pathname.split("/"); // ["", "directory", "contacts", "record", "<id>"]
  var KIND = (segs[2] || "contacts").toLowerCase();
  var RECORD_ID = segs[4] || "";
  var API = "/directory/" + KIND + "/api";

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function show(e) { if (e) e.hidden = false; }
  function hide(e) { if (e) e.hidden = true; }

  var R = window.CBMDirRender;

  var session = null;          // /session payload (commsEnabled etc.)
  var detail = null;           // /records/{id} payload (name + panels)
  var contactEmails = [];      // [{name, email}] — the contact's own addresses
  var convRows = [];

  // ---- the shared grid (frontend/shared/grid.js; prds/shared-grid-plan.md § 12)
  // Each table has the shared toolbar (UI-31, /shared/gridbar.js): none has a
  // filter, so the toolbar is the count and Options. `bar` gives the
  // toolbar's element, the noun, and what an empty list says.
  var sharedGrids = {}, gridBars = {};
  function fitGrid(id, key, repaint, bar) {
    var t = $(id);
    if (!t || !window.CBMGrid) return null;
    if (!sharedGrids[id]) {
      gridBars[id] = { host: $(bar.host), noun: bar.noun, search: false, empty: bar.empty, usual: bar.empty,
                       actions: bar.actions ? $(bar.actions) : null };
      sharedGrids[id] = CBMGrid.enhance(t, { key: "directory.record." + key,
        onSort: repaint ? function () { repaint(); } : undefined, toolbar: gridBars[id] });
    } else sharedGrids[id].refresh();
    return sharedGrids[id];
  }
  // After a table's rows are drawn: its count, or its empty line in the
  // table's place. `why` replaces the usual words (a notice from the server).
  function gridDrawn(id, n, why) {
    var g = sharedGrids[id];
    if (!g || !g.bar) return;
    gridBars[id].empty = why || gridBars[id].usual;
    g.bar.drawn({ shown: n, total: n });
  }
  function gridOrder(id, list, val) {
    var g = sharedGrids[id], keys = g ? g.keys() : [];
    if (!keys.length) return list;
    return CBMGrid.sortBy(list, keys, function (r, col) {
      var v = val(r, col);
      return v === "" || v === undefined ? null : v;
    });
  }
  function busyOver(el, promise) {
    return window.CBMBusy && CBMBusy.loading && el ? CBMBusy.loading(el, promise) : promise;
  }
  var senderMailbox;           // undefined = not fetched; null = none
  var senderSignature = "";
  var composeGuard = null;     // {dirty(), discard(), backConvId}
  var confirmOnDiscard = null;

  // ---- API helpers ---------------------------------------------------------
  async function api(path, opts) {
    opts = opts || {};
    opts.headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
    opts.credentials = "same-origin";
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

  // POST with upload progress (an email with attachments is one big JSON
  // body — fetch gives no upload feedback). Mirrors api()'s error contract.
  function apiPostProgress(path, payload, onProgress) {
    return new Promise(function (resolve, reject) {
      var xhr = new XMLHttpRequest();
      xhr.open("POST", API + path);
      xhr.setRequestHeader("Content-Type", "application/json");
      xhr.withCredentials = true;
      if (xhr.upload && onProgress) {
        xhr.upload.addEventListener("progress", function (ev) {
          if (ev.lengthComputable) onProgress(Math.round((ev.loaded / ev.total) * 100));
        });
      }
      xhr.onload = function () {
        var data = null;
        try { data = JSON.parse(xhr.responseText); } catch (e) {}
        if (xhr.status >= 200 && xhr.status < 300) { resolve(data); return; }
        var msg = (data && data.detail) || ("Request failed (" + xhr.status + ")");
        var err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
        err.status = xhr.status;
        reject(err);
      };
      xhr.onerror = xhr.onabort = xhr.ontimeout = function () {
        reject(new Error("The send was interrupted — check your connection and try again."));
      };
      xhr.send(JSON.stringify(payload));
    });
  }

  function goLogin() {
    location.href = "/?next=" + encodeURIComponent(location.pathname);
  }

  function fail(e) {
    if (e && e.status === 401) { goLogin(); return; }
    hide($("crMainView"));
    $("crMsgText").textContent = (e && e.message) || "Something went wrong.";
    show($("crMsgView"));
  }

  function notify(msg) {
    var n = $("crNotice");
    n.textContent = msg; show(n);
    clearTimeout(notify._t);
    notify._t = setTimeout(function () { hide(n); }, 6000);
  }

  // ---- small text helpers --------------------------------------------------
  function fmtWhen(v) { return R.fmtDateTime(v); }
  function sanitizeHtml(html) {
    if (window.CBMRichText && window.CBMRichText.sanitizeHtml) return window.CBMRichText.sanitizeHtml(String(html || ""));
    var d = el("div"); d.textContent = String(html || "").replace(/<[^>]*>/g, " "); return d.innerHTML;
  }
  function partyName(addr) {
    var m = /^\s*"?([^"<]+?)"?\s*</.exec(addr || "");
    return (m ? m[1] : (addr || "")).trim() || "(unknown)";
  }
  function extractEmail(addr) {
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
  function fmtBytes(n) {
    if (!n && n !== 0) return "";
    if (n < 1024) return n + " B";
    if (n < 1024 * 1024) return (n / 1024).toFixed(n < 10240 ? 1 : 0) + " KB";
    return (n / (1024 * 1024)).toFixed(1) + " MB";
  }
  // "a@b.c, Jane Doe <jane@x.org>; bob@y.io" -> {emails, invalid}.
  function parseAddrList(str) {
    var emails = [], invalid = [], seen = {};
    String(str || "").split(/[,;\n]+/).forEach(function (tok) {
      tok = tok.trim();
      if (!tok) return;
      var m = /<([^>]+)>/.exec(tok);
      var addr = (m ? m[1] : tok).trim();
      if (!m && /\s/.test(addr)) {
        var parts = addr.split(/\s+/).filter(function (p) { return p.indexOf("@") !== -1; });
        if (parts.length === 1) addr = parts[0];
      }
      if (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(addr)) {
        var k = addr.toLowerCase();
        if (!seen[k]) { seen[k] = 1; emails.push(addr); }
      } else {
        invalid.push(tok);
      }
    });
    return { emails: emails, invalid: invalid };
  }

  function commsOn() { return !!(session && session.commsEnabled); }

  // ---- styled confirm (discard-draft guard) --------------------------------
  function openConfirm(opts) {
    $("crConfirmTitle").textContent = opts.title || "Are you sure?";
    $("crConfirmMsg").textContent = opts.msg || "";
    $("crConfirmDiscard").textContent = opts.discardLabel || "Discard";
    $("crConfirmCancel").textContent = opts.cancelLabel || "Cancel";
    confirmOnDiscard = opts.onDiscard || null;
    show($("crConfirmModal"));
    $("crConfirmCancel").focus();
  }
  function closeConfirm() { confirmOnDiscard = null; hide($("crConfirmModal")); }

  // ---- single-tab guard (the sessions record-page pattern) -----------------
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
          try { ch.postMessage({ type: "present", key: key, openedAt: me.openedAt, tabId: me.tabId }); } catch (_) {}
        }
        if ((m.type === "hello" || m.type === "present") && isOlder(m, me) && !decided) {
          decided = true; owner = false; resolve(false);
        }
        if (m.type === "bye" && m.owner && !owner) {
          location.reload();
        }
      };
      try { ch.postMessage({ type: "hello", key: key, openedAt: me.openedAt, tabId: me.tabId }); } catch (_) {}
      window.__cbmRecordLock = ch;
      window.addEventListener("pagehide", function () {
        try { ch.postMessage({ type: "bye", key: key, tabId: me.tabId, owner: owner }); } catch (_) {}
      });
      setTimeout(function () { if (!decided) { decided = true; resolve(true); } }, 350);
    });
  }

  // ---- tabs ----------------------------------------------------------------
  var commsLoaded = false;
  function switchTab(key) {
    document.querySelectorAll("#crTabs .cr__tab").forEach(function (b) {
      b.classList.toggle("is-active", b.dataset.crtab === key);
    });
    document.querySelectorAll(".cr__panel").forEach(function (p) {
      p.hidden = p.dataset.crpanel !== key;
    });
    if (key === "communications" && !commsLoaded) {
      commsLoaded = true;
      renderComms();
    }
    if (key === "contacts") renderContacts();
    if (key === "events") renderEventHistory();
    if (key === "analytics") renderAnalytics();
  }

  // ---- events tab (EV-71 — this person's CBM event history) ----------------
  // Served by the directory's own endpoint, not /events/api: that app is gated
  // to the Marketing Admin Team while this page is read by the Mentor Team.
  var evtLoaded = false;

  async function renderEventHistory() {
    if (evtLoaded) return;
    evtLoaded = true;
    hide($("crEvtNotice"));
    show($("crEvtLoading"));
    try {
      var res = await busyOver($("crEvtTable").parentElement, api("/records/" + encodeURIComponent(RECORD_ID) + "/events"));
      var rows = res.events || [];
      var body = $("crEvtBody");
      body.innerHTML = "";
      // A company's tab names who went: a Person column after Event.
      var byPerson = !!res.byPerson;
      var headRow = $("crEvtTable").querySelector("thead tr");
      if (byPerson && !headRow.querySelector('[data-col="person"]')) {
        var pth = document.createElement("th"); pth.scope = "col"; pth.textContent = "Person";
        pth.setAttribute("data-col", "person");
        headRow.insertBefore(pth, headRow.children[2]);
      }
      rows.forEach(function (r) {
        var tr = document.createElement("tr");
        function cell(text, sortAs) {
          var td = document.createElement("td");
          td.textContent = text == null || text === "" ? "—" : text;
          if (sortAs !== undefined) td.setAttribute("data-sort", sortAs || "");
          tr.appendChild(td);
        }
        // The date shows as "Oct 27, 2026" and sorts by the start itself.
        cell(r.dateLabel, r.startsAtUtc || "");
        cell(r.title);
        if (byPerson) cell(r.person);
        cell(r.category);
        // The status IS the outcome — "Registered" on a past event means they
        // never showed and attendance was never resolved, which is worth seeing.
        cell(r.status);
        cell(r.minutesAttended == null ? "" : String(r.minutesAttended));
        body.appendChild(tr);
      });
      fitGrid("crEvtTable", "events", null,
        { host: "crEvtBar", noun: "event|events", empty: "This person has not registered for a {{abbr}} event." });
      gridDrawn("crEvtTable", rows.length);
    } catch (e) {
      evtLoaded = false;      // let a retry happen on the next visit
      var n = $("crEvtNotice");
      n.textContent = e.message;
      show(n);
    } finally { hide($("crEvtLoading")); }
  }

  // ---- analytics tab (this contact's dashboard, from the analytics app) -----
  // Read-only. The endpoint reads the contact AS THE USER first, so opening
  // this page is itself the permission check.
  var anaLoaded = false;

  async function renderAnalytics(force) {
    if (anaLoaded && !force) return;
    anaLoaded = true;
    var grid = $("crAnaGrid"), msg = $("crAnaMsg");
    grid.innerHTML = "";
    msg.hidden = false; msg.textContent = "Loading…";
    try {
      var url = "/analytics/api/record/" + encodeURIComponent(session.entity) + "/" + encodeURIComponent(RECORD_ID);
      // The page's filters (the analytics upgrade, AU7).
      var fq = window.CBMDrill ? CBMDrill.recordQuery(session.entity) : "";
      if (fq) url += "?" + fq;
      var r = await (window.CBMBusy ? CBMBusy.fetch(url) : fetch(url));
      var body = await r.json();
      if (!r.ok) throw new Error((body && body.detail) || ("Request failed (" + r.status + ")"));
      if (window.CBMDrill) CBMDrill.filterBar(grid, body, function () { renderAnalytics(true); });
      if (!body.available) {
        var kindLabel = (session && session.title) ? session.title.toLowerCase() : "this record type";
        msg.textContent = "No analytics have been set up for " + kindLabel + " yet. " +
          "An analytics author can publish a dashboard for this record type in the Analytics app.";
        return;
      }
      var panels = body.panels || [];
      if (!panels.length) { msg.textContent = "No panels to show."; return; }
      msg.hidden = true;
      panels.forEach(function (p) {
        var art = document.createElement("article");
        art.className = "an-panel";
        art.style.setProperty("--span", Math.max(3, Math.min(12, p.width || 4)));
        var head = document.createElement("header"); head.className = "an-panel__head";
        var h = document.createElement("h3"); h.textContent = p.title; head.appendChild(h);
        var bodyEl = document.createElement("div"); bodyEl.className = "an-panel__body";
        art.appendChild(head); art.appendChild(bodyEl);
        // The analytics upgrade: a figure opens its records (AU5), read as the viewer.
        var onDrill = body.upgrade && window.CBMDrill && body.page ? CBMDrill.handler({ page: body.page.key,
          record: { entity: session.entity, id: RECORD_ID } }) : null;
        if (onDrill) CBMDrill.panelMenu(head, p, { page: body.page.key, record: { entity: session.entity, id: RECORD_ID } });
        try { CBMCharts.renderPanel(bodyEl, p, { crmUrl: body.crmUrl, onDrill: onDrill }); }
        catch (e) { bodyEl.innerHTML = '<p class="anc-err">Could not render this panel.</p>'; }
        grid.appendChild(art);
      });
    } catch (e) {
      anaLoaded = false;                         // let a re-click retry
      msg.hidden = false; msg.textContent = e.message;
    }
  }

  // ---- Overview ------------------------------------------------------------
  function renderOverview() {
    var body = $("crOverviewBody");
    body.innerHTML = "";
    if (pilotView) { renderPilot(); return; }
    R.panelsInto(body, detail.panels);
    if (!body.children.length) body.appendChild(el("p", "dir__restricted", "No details to show."));
  }

  // ---- The designed View screen and Edit pop-up (UI_PILOT; UI-25, UI-28) ---
  // The Company record is the pilot: its View screen is designed in
  // directory/views.py, read from /records/{id}/view, and edited in the
  // shared Edit pop-up, which keeps unsaved changes as a draft.
  var pilotView = null, pilotDraft = null;
  function pilotOn() {
    return document.body.classList.contains("cbm-ui-pilot") && window.CBMView && window.CBMEdit
      && session && (session.viewScreen || session.companyPage);
  }
  async function loadPilot() {
    pilotView = await api("/records/" + encodeURIComponent(RECORD_ID) + "/view");
    try {
      var r = await fetch("/api/portal/drafts/" + encodeURIComponent(KIND) + "/" + encodeURIComponent(RECORD_ID),
        { credentials: "same-origin", headers: { Accept: "application/json" } });
      var d = r.ok ? await r.json() : null;
      pilotDraft = d && d.draft && d.draft.fields && Object.keys(d.draft.fields).length ? d.draft : null;
    } catch (e) { pilotDraft = null; }
  }
  function renderPilot(highlight) {
    var body = $("crOverviewBody");
    body.textContent = "";
    // The View screen takes the whole width, not one column of the CRM
    // panels' grid (UI-4, UI-24; page audit: it sat in a sixth of the window).
    body.classList.add("cr__overview--view");
    CBMView.render(body, pilotView, {
      onEdit: function () { openPilotEdit(false); },
      highlight: highlight || [],
      draft: pilotDraft ? { savedAt: pilotDraft.savedAt, onReview: function () { openPilotEdit(true); } } : null,
      contactsTab: KIND === "companies" ? function () { switchTab("contacts"); } : null,
    });
  }
  function openPilotEdit(restore) {
    CBMEdit.open({
      title: "Edit " + (pilotView.name || (KIND === "contacts" ? "contact" : "company")),
      groups: pilotView.edit.groups,
      values: pilotView.edit.values,
      restoreDraft: !!restore,
      draft: { kind: KIND, id: RECORD_ID, name: pilotView.name || "", url: location.pathname + "#details" },
      save: function (changes) {
        return api("/records/" + encodeURIComponent(RECORD_ID) + "/view", {
          method: "PUT", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ changes: changes }),
        });
      },
      onSaved: async function (changes) {
        await loadPilot();
        if (pilotView.name) { $("crTitle").textContent = pilotView.name; }
        renderPilot(Object.keys(changes));
      },
    });
  }

  // ---- Other actions: a menu at the right, each action in a pop-up ---------
  // Doug, 12-04-26: New code moved off the Overview into this menu, with a
  // pop-up that explains it and offers it or Cancel (prospect marketing
  // ruling 134). New code itself is build plan § 7d.1.

  function crModal(title) {
    var dlg = el("dialog", "cr__dlg");
    dlg.appendChild(el("h2", "cr__dlg-title", title));
    var body = el("div", "cr__dlg-body"); dlg.appendChild(body);
    var msg = el("div", "cr__dlg-msg"); msg.hidden = true; dlg.appendChild(msg);
    var foot = el("div", "cr__dlg-foot"); dlg.appendChild(foot);
    function close() { if (dlg.open) dlg.close(); dlg.remove(); }
    dlg.addEventListener("close", function () { dlg.remove(); });
    document.body.appendChild(dlg);
    var m = {
      dlg: dlg, body: body, foot: foot, close: close,
      p: function (text, cls) { return body.appendChild(el("p", cls || null, text)); },
      say: function (text, bad) {
        msg.innerHTML = "";
        if (text) msg.appendChild(el("p", bad ? "form-error" : "cr__dlg-ok", text));
        msg.hidden = !text;
      },
      button: function (label, primary, fn) {
        var b = el("button", "cbm-button" + (primary ? "" : " cbm-button--secondary"), label);
        b.type = "button"; b.addEventListener("click", fn); foot.appendChild(b); return b;
      },
    };
    return m;
  }

  function newCodeDialog() {
    var who = (detail && detail.name) || "this contact";
    var m = crModal("New code for " + who);
    m.p("Every contact has a short personal code. Campaign links carry it, so a form opened from a personal link knows who is filling it in.");
    m.p("Use this when a personal link has reached the wrong person, or has been passed on. The contact gets a new code, and every link sent from now on carries it.");
    m.p("Every link already sent with the old code stops naming this person at once: it still opens the campaign, but with no one on it. A mailing already handed to the mailing service carries the old code until its next update.", "cr__dlg-warn");
    var go = m.button("Make a new code", true, async function () {
      m.say("");
      var done = window.CBMBusy ? CBMBusy.start(go) : function () {};
      try {
        var res = await api("/records/" + encodeURIComponent(RECORD_ID) + "/leadcode", { method: "POST" });
        m.say((res.replaced ? "Code replaced." : "Code made.") + " New links for this person end in " + res.code + ".", false);
        m.foot.innerHTML = "";
        m.button("Close", true, m.close).focus();
      } catch (e) {
        m.say(e.message, true);
      } finally { done(); }
    });
    m.button("Cancel", false, m.close);
    m.dlg.showModal();
    go.focus();
  }

  // ---- A contact's lists (#136, task 8; CONTACT_DETAILS) --------------------
  // A contact's emails, phones, postal addresses and companies, each with its
  // label and dates, ended entries apart, in a pop-up of their own drawn by
  // the shared piece /shared/contact-details.js: the same lists and the same
  // actions as in Client, Partner and Funder Management, Mentor
  // Administration and My Profile. The piece and its stylesheet load the
  // first time they are needed, so a chapter with the feature off loads
  // neither.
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
  function openContactLists(contactId, name, changed) {
    var base = "/contacts/" + encodeURIComponent(contactId) + "/details";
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
        signIn: goLogin,
        onClose: function (any) { if (any && changed) changed(); },
      });
    }, function () {
      notify("This contact's emails, phones, postal addresses and companies could not load. Reload the page and try again.");
    });
  }
  // After a change in the lists, the page reads the record again.
  async function refreshAfterLists() {
    try {
      detail = await api("/records/" + encodeURIComponent(RECORD_ID));
      contactEmails = collectContactEmails();
      if (pilotView) await loadPilot();
      renderOverview();
      if (KIND === "companies") {
        contactsPreviewCache = {}; contactsRendered = false;
        if (!document.querySelector('[data-crpanel="contacts"]').hidden) renderContacts();
      }
    } catch (e) { notify(e.message); }
  }

  function otherItems() {
    var out = [];
    if (KIND === "contacts" && session && session.contactLists) {
      out.push({ label: "Change contact details", run: function () {
        openContactLists(RECORD_ID, (pilotView && pilotView.name) || (detail && detail.name), refreshAfterLists);
      } });
    }
    if (KIND === "contacts" && session && session.leadCodeAdmin) {
      out.push({ label: "New code", run: newCodeDialog });
    }
    return out;
  }

  function closeCrMenu() {
    var ul = $("crOtherMenu"), b = $("crOtherBtn");
    if (ul) ul.hidden = true;
    if (b) b.setAttribute("aria-expanded", "false");
  }

  function wireOtherActions() {
    var items = otherItems(), wrap = $("crMenuWrap"), btn = $("crOtherBtn"), ul = $("crOtherMenu");
    if (!wrap || !items.length) return;
    wrap.hidden = false;
    btn.addEventListener("click", function (ev) {
      ev.stopPropagation();
      var opening = ul.hidden;
      closeCrMenu();
      if (!opening) return;
      ul.innerHTML = "";
      items.forEach(function (it) {
        var li = el("li"); li.setAttribute("role", "none");
        var b = el("button", null, it.label); b.type = "button"; b.setAttribute("role", "menuitem");
        b.addEventListener("click", function () { closeCrMenu(); it.run(); });
        li.appendChild(b); ul.appendChild(li);
      });
      ul.hidden = false; btn.setAttribute("aria-expanded", "true");
      ul.querySelector("button").focus();
    });
    document.addEventListener("click", closeCrMenu);
    document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") closeCrMenu(); });
  }

  // ---- Contacts tab (Company record page) ---------------------------------
  // Lists the company's linked contacts (from detail.contacts). Row click ->
  // preview the contact's full detail on the right. Name click -> open the
  // full View Contact page in its own stable named tab (same as the
  // directory grid's row-name behavior).
  var contactsRendered = false;
  var contactsPreviewCache = {};
  var contactsSelectedId = null;
  var contactsById = {};
  // A date in the member's own format where the page has the shared formats (UI-32).
  function listDate(v) {
    var day = String(v || "").slice(0, 10);
    return window.CBMFormat && window.CBMFormat.date ? window.CBMFormat.date(day) : R.fmtDate(day);
  }

  function openContactWindow(contactId) {
    var url = "/directory/contacts/record/" + encodeURIComponent(contactId);
    var w = window.open(url, "cbm-contact-" + contactId);
    if (w) w.focus();
  }

  function renderContacts() {
    if (contactsRendered) return;
    contactsRendered = true;
    // Where a history is kept (#136), the people come from the engine: each
    // with their title here, the current ones first, then the former ones
    // with the dates they were here.
    var lists = !!(session && session.contactLists && detail && detail.formerContacts);
    var list = ((detail && detail.contacts) || []).map(function (c) { return Object.assign({ former: false }, c); })
      .concat(lists ? detail.formerContacts.map(function (c) { return Object.assign({ former: true }, c); }) : []);
    contactsById = {};
    list.forEach(function (c) { contactsById[c.id] = c; });
    var headRow = $("crContactsTable").querySelector("thead tr");
    if (lists && !headRow.querySelector("[data-col=title]")) {
      [["title", "Title"], ["here", "At the company"]].forEach(function (h) {
        var th = el("th", null, h[1]); th.setAttribute("data-col", h[0]); th.scope = "col"; headRow.appendChild(th);
      });
    }
    var tbody = $("crContactsBody");
    tbody.innerHTML = "";
    list.forEach(function (c) {
      var tr = el("tr"); tr.dataset.id = c.id;
      var nameTd = el("td");
      var a = el("a", null, c.name || "(no name)");
      a.href = "/directory/contacts/record/" + encodeURIComponent(c.id);
      a.addEventListener("click", function (ev) {
        if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button !== 0) return;
        ev.preventDefault(); ev.stopPropagation();
        openContactWindow(c.id);
      });
      nameTd.appendChild(a); tr.appendChild(nameTd);
      var phoneTd = el("td"); R.renderValue(phoneTd, "phone", c.phone); tr.appendChild(phoneTd);
      var emailTd = el("td"); R.renderValue(emailTd, "email", c.email); tr.appendChild(emailTd);
      if (lists) {
        tr.appendChild(el("td", null, c.title || ""));
        var from = c.startDate ? listDate(c.startDate) : "start not known";
        tr.appendChild(el("td", null, c.former
          ? "Former: " + from + " to " + listDate(c.endDate)
          : "Current" + (c.startDate ? ", since " + from : "")));
      }
      tr.addEventListener("click", function () { selectContact(c.id); });
      tbody.appendChild(tr);
    });
    // Every contact is here, so the shared grid sorts the rows in place.
    fitGrid("crContactsTable", "contacts", null,
      { host: "crContactsBar", noun: "contact|contacts", empty: "No contacts linked to this company." });
    gridDrawn("crContactsTable", list.length);
    // Auto-select the first row so the preview isn't empty on first open.
    if (list.length) selectContact(list[0].id);
  }

  function selectContact(id) {
    contactsSelectedId = id;
    document.querySelectorAll("#crContactsBody tr").forEach(function (tr) {
      tr.classList.toggle("is-selected", tr.dataset.id === id);
    });
    renderContactPreview(id);
  }

  async function renderContactPreview(id) {
    var pane = $("crContactsPreview");
    pane.innerHTML = "";
    if (contactsPreviewCache[id]) {
      paintContactPreview(pane, contactsPreviewCache[id]);
      return;
    }
    pane.appendChild(el("p", "dir__preview-empty", "Loading…"));
    try {
      var d = await api("/contactdetail/" + encodeURIComponent(id));
      contactsPreviewCache[id] = d;
      // The user may have clicked a different row while this was in flight.
      if (contactsSelectedId !== id) return;
      pane.innerHTML = "";
      paintContactPreview(pane, d);
    } catch (e) {
      pane.innerHTML = "";
      pane.appendChild(el("p", "dir__restricted", e.message));
    }
  }

  function paintContactPreview(pane, d) {
    var head = el("h2"); head.textContent = d.name || "(no name)";
    // Clicking the header name opens the full View Contact page too.
    if (d.id) {
      var link = el("a", null, d.name || "(no name)");
      link.href = "/directory/contacts/record/" + encodeURIComponent(d.id);
      link.addEventListener("click", function (ev) {
        if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button !== 0) return;
        ev.preventDefault(); openContactWindow(d.id);
      });
      head.innerHTML = ""; head.appendChild(link);
    }
    pane.appendChild(head);
    // The person's lists, in their own pop-up (#136): the same lists and
    // actions as on the Contact page. A button, on the right (UI-9).
    if (d.id && d.contactLists) {
      var acts = el("div");
      acts.style.cssText = "display:flex;justify-content:flex-end;margin:4px 0 8px";
      var b = el("button", "cbm-button cbm-button--secondary dir__sm", "Change contact details");
      b.type = "button";
      b.addEventListener("click", function () { openContactLists(d.id, d.name, refreshAfterLists); });
      acts.appendChild(b); pane.appendChild(acts);
    }
    R.panelsInto(pane, d.panels);
  }

  // The contact's own email addresses, pulled from the detail panels (fields
  // the CRM types as email) — the compose checklist + known-recipient set.
  // Where the contact's details are kept as lists (#136, task 7) the other
  // CURRENT addresses are offered too, each named with its label ("Sends
  // from email"); the primary is the one ticked at first (``other`` marks
  // the rest). An ended address is shown as text under History and is
  // never collected here, so it is never offered.
  function collectContactEmails() {
    var seen = {}, out = [];
    function add(v, label, other) {
      var a = String(v).trim();
      var k = a.toLowerCase();
      if (a && !seen[k]) { seen[k] = 1; out.push({ name: detail.name || a, email: a, label: label, other: other }); }
    }
    (detail.panels || []).forEach(function (p) {
      (p.fields || []).forEach(function (f) {
        if (f.type !== "email" || !f.value || f.detail) return;
        (Array.isArray(f.value) ? f.value : [f.value]).forEach(function (v) { add(v, "", false); });
      });
    });
    var own = out.length;
    (detail.panels || []).forEach(function (p) {
      (p.fields || []).forEach(function (f) {
        if (f.type !== "email" || !f.value || !f.detail || !detail.contactLists) return;
        add(f.value, String(f.label || "Other email"), true);
      });
    });
    if (out.length > own) {
      // Several addresses: each row says which one it is.
      out.forEach(function (c, i) {
        c.name = (detail.name || c.email) + " (" + (c.other ? c.label : (i === 0 ? "Primary email" : "Email")) + ")";
      });
    }
    return out;
  }

  // ---- Communications: conversation list ----------------------------------
  var CONV_COLUMNS = [
    { key: "status", label: "Status" },
    { key: "participants", label: "Participants" },
    { key: "subject", label: "Conversation" },
    { key: "lastMessageAt", label: "Last activity" }
  ];

  function buildConvHead() {
    var head = $("crInboxHead");
    if (head.dataset.built === "conv") return;
    head.dataset.built = "conv";
    head.innerHTML = "";
    var tr = el("tr");
    CONV_COLUMNS.forEach(function (c) {
      var th = el("th", null, c.label);
      th.setAttribute("data-col", c.key);
      tr.appendChild(th);
    });
    head.appendChild(tr);
    // The rows carry chips and a snippet, so the grid sorts the data and this
    // page repaints in that order.
    fitGrid("crInboxTable", "conversations", function () { renderConversationRows(convRows); },
      { host: "crInboxBar", noun: "conversation|conversations", empty: "No email conversations yet.",
        actions: "crCommActions" });
  }

  function renderComms() {
    if (!commsOn()) {
      // Buttons stay visible (they explain on click) — only the list area
      // carries the why-empty message.
      $("crNoMessages").textContent = "The email integration isn't enabled on this deployment, so conversations can't be shown here.";
      show($("crNoMessages"));
      return;
    }
    buildConvHead();
    loadConversations();
  }

  async function loadConversations() {
    // Warm the mailbox/signature cache (Reply All + the compose signature).
    if (senderMailbox === undefined && commsOn()) {
      api("/mailbox").then(function (r) {
        senderMailbox = (r && r.mailbox) || null;
        senderSignature = (r && r.signature) || "";
      }).catch(function () { /* compose refetches on open */ });
    }
    var body = $("crInboxBody"); body.innerHTML = "";
    hide($("crCommError"));
    $("crNoMessages").textContent = "Loading conversations…";
    show($("crNoMessages"));
    try {
      var res = await busyOver($("crInboxTable").parentElement, api("/records/" + encodeURIComponent(RECORD_ID) + "/conversations"));
      if (res.notice) {
        convRows = [];
        hide($("crNoMessages"));
        gridDrawn("crInboxTable", 0, res.notice);
        updateCommTabBadge();
        return;
      }
      convRows = res.conversations || [];
      renderConversationRows(convRows);
    } catch (e) {
      if (e.status === 401) { goLogin(); return; }
      hide($("crNoMessages"));
      $("crCommError").textContent = e.message; show($("crCommError"));
    }
  }

  // What a conversation sorts by in each column: the stamp itself for Last
  // activity (an ISO-like CRM stamp), the words otherwise; blank sorts last.
  function convSortVal(c, k) {
    if (k === "lastMessageAt") return c.lastMessageAt || null;
    if (k === "subject") return c.subject || null;
    var v = c[k];
    return v == null || v === "" ? null : String(v);
  }

  function renderConversationRows(rows) {
    var body = $("crInboxBody"); body.innerHTML = "";
    hide($("crNoMessages"));
    if (!rows.length) {
      gridDrawn("crInboxTable", 0, "No email conversations between you and " +
        ((detail && detail.name) || "this contact") +
        " yet. Compose to start one, or use “Add emails…” to attach an existing thread from your mailbox.");
      updateCommTabBadge();
      return;
    }
    rows = gridOrder("crInboxTable", rows.slice(), convSortVal);
    rows.forEach(function (c) {
      var tr = el("tr", "cr__inbox-row" + (c.unread ? " is-unread" : ""));
      tr.tabIndex = 0; tr.setAttribute("role", "button");

      var c0 = el("td", "cr__inbox-dir");
      if (c.status) c0.appendChild(el("span", "cr__tag", c.status));
      if (c.bounced) {
        var bn = el("span", "cr__chip-bounced", "✕ delivery failed");
        bn.title = "The newest message is a bounce — the last email did NOT reach the recipient.";
        c0.appendChild(bn);
      } else if (c.awaitingReply) {
        var aw = el("span", "cr__chip-awaiting", "Awaiting reply");
        aw.title = "The last message is from them — the ball is in your court.";
        c0.appendChild(aw);
      }

      var c1 = el("td", "cr__inbox-party", c.participants || "—");

      var c2 = el("td", "cr__inbox-subj");
      c2.appendChild(el("span", "cr__inbox-subject",
        (c.subject || "(no subject)") + (c.messageCount ? " (" + c.messageCount + ")" : "")));
      c2.appendChild(el("span", "cr__inbox-snippet", snippet(c.summary || "", 110)));

      var c3 = el("td", "cr__inbox-date", fmtWhen(c.lastMessageAt));

      tr.appendChild(c0); tr.appendChild(c1); tr.appendChild(c2); tr.appendChild(c3);
      tr.addEventListener("click", function () { viewConversation(c.id); });
      tr.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); viewConversation(c.id); } });
      body.appendChild(tr);
    });
    gridDrawn("crInboxTable", rows.length);
    updateCommTabBadge();
  }

  function updateCommTabBadge() {
    var btn = document.querySelector('[data-crtab="communications"]');
    if (!btn) return;
    var n = convRows.filter(function (c) { return c.unread; }).length;
    btn.textContent = n ? "Communications (" + n + ")" : "Communications";
  }

  // ---- comm modal shell ----------------------------------------------------
  function openComm(kind, title) {
    composeGuard = null;
    $("crCommKind").textContent = kind || "";
    $("crCommTitle").textContent = title || "";
    $("crCommBody").innerHTML = ""; $("crCommFoot").innerHTML = "";
    show($("crCommModal"));
  }
  function closeComm() { composeGuard = null; hide($("crCommModal")); }

  function requestCloseComm() {
    if (!composeGuard || !composeGuard.dirty()) {
      var back = composeGuard && composeGuard.backConvId;
      closeComm();
      if (back) viewConversation(back);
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

  function commHeaderRow(label, value) {
    var row = el("div", "cr__fact");
    row.appendChild(el("span", "cr__fact-l", label));
    row.appendChild(el("span", "cr__fact-v", value || "—"));
    return row;
  }

  function commField(label, id, value, isTextarea, opts) {
    opts = opts || {};
    if (isTextarea && window.CBMRichText) {
      var minH = opts.minHeight || Math.max(240, Math.floor(window.innerHeight * 0.32));
      var rich = window.CBMRichText.create(value || "", { minHeight: minH, onInput: opts.onInput });
      if (rich) {
        var rwrap = el("div", "cr__msg-field");
        rwrap.appendChild(el("span", "cr__msg-label", label));
        rich.id = id; rich.classList.add("cr__msg-rich");
        rwrap.appendChild(rich); return rwrap;
      }
    }
    var wrap = el("div", "cr__msg-field");
    var l = el("label", "cr__msg-label", label);
    l.htmlFor = id;
    var input = isTextarea ? el("textarea") : el("input");
    input.id = id; input.className = "cr__msg-input";
    if (isTextarea) { input.rows = 10; } else { input.type = "text"; }
    if (opts.placeholder) input.placeholder = opts.placeholder;
    input.value = value || "";
    if (opts.onInput) input.addEventListener("input", opts.onInput);
    wrap.appendChild(l); wrap.appendChild(input); return wrap;
  }

  function commBodyValue() {
    var e = $("crMsgBody");
    if (!e) return "";
    return e._cbmRichText ? e._cbmRichText.getValue() : e.value;
  }

  // Searchable dropdown (template picker). opts: {placeholder, emptyLabel,
  // onSelect(id, option), allowClear}. Returns {el, input, setOptions, setText}.
  function makeCombobox(opts) {
    var wrap = el("div", "cr__combo");
    var input = el("input");
    input.type = "text"; input.className = "cr__msg-input";
    input.placeholder = opts.placeholder || "";
    input.setAttribute("role", "combobox"); input.setAttribute("aria-expanded", "false");
    var list = el("ul", "cr__combo-list"); list.hidden = true;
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
        var li = el("li", o.muted ? "is-muted" : null, o.label);
        li.addEventListener("mousedown", function (e) { e.preventDefault(); pick(i); });
        list.appendChild(li);
      });
      list.hidden = !visible.length;
      input.setAttribute("aria-expanded", String(!!visible.length));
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
    };
  }

  // ---- compose draft persistence -------------------------------------------
  function draftKey(replyToId) {
    return "cbmDraft:contact:" + RECORD_ID + ":" + (replyToId || "new");
  }
  function loadDraft(replyToId) {
    try {
      var raw = localStorage.getItem(draftKey(replyToId));
      if (!raw) return null;
      var d = JSON.parse(raw);
      if (!d || !d.ts || Date.now() - d.ts > 7 * 24 * 3600 * 1000) return null;
      return d;
    } catch (e) { return null; }
  }
  function storeDraft(replyToId, state) {
    try { localStorage.setItem(draftKey(replyToId), JSON.stringify(state)); } catch (e) {}
  }
  function clearDraft(replyToId) {
    try { localStorage.removeItem(draftKey(replyToId)); } catch (e) {}
  }

  // ---- thread view ---------------------------------------------------------
  async function viewConversation(convId) {
    openComm("Conversation", "Loading…");
    var body = $("crCommBody");
    try {
      var c = await api("/conversations/" + encodeURIComponent(convId));
    } catch (e) {
      if (e.status === 401) { goLogin(); return; }
      body.innerHTML = ""; body.appendChild(el("p", "form-error", e.message)); return;
    }
    $("crCommTitle").textContent = c.subject || "(no subject)";
    body.innerHTML = "";
    // The server stamped this thread read on the fetch — reflect it locally.
    convRows.forEach(function (r) { if (r.id === convId) r.unread = false; });
    renderConversationRows(convRows);

    if (c.summary || (c.actionItems || []).length) {
      var sum = el("div", "cr__conv-summary");
      if (c.status) sum.appendChild(el("span", "cr__tag", c.status));
      if (c.summary) sum.appendChild(el("p", null, c.summary));
      if ((c.actionItems || []).length) {
        var ul = el("ul");
        c.actionItems.forEach(function (a) { ul.appendChild(el("li", null, a)); });
        sum.appendChild(ul);
      }
      body.appendChild(sum);
    }

    var lastInbound = null;
    var msgs = c.messages || [];
    msgs.forEach(function (m, i) {
      if (m.direction === "Inbound" && !m.bounce) lastInbound = m;
      if (i === 0) body.appendChild(CBMConversation.startedDivider(m, { fmtWhen: fmtWhen }));
      body.appendChild(CBMConversation.messageCard(m, {
        sanitizeHtml: sanitizeHtml,
        fmtWhen: fmtWhen,
        gmailMailbox: senderMailbox || null,
        onViewOriginal: function (mm) { viewOriginal(mm, c, convId); },
      }));
    });
    if (!msgs.length) {
      body.appendChild(el("p", "dir__restricted", "No messages stored for this conversation."));
    }

    var foot = $("crCommFoot"); foot.innerHTML = "";
    var lastMsg = (c.messages || [])[(c.messages || []).length - 1] || null;
    var quoteSrc = lastInbound || lastMsg;
    function quoteOf(m) {
      if (!m || !m.bodyHtml) return null;
      return { html: m.bodyHtml, from: m.from || m.fromAddress || "", date: m.sentAt || "" };
    }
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
    var reply = el("button", "cbm-button", "↩ Reply"); reply.type = "button";
    reply.addEventListener("click", function () {
      openReply(lastInbound && lastInbound.fromAddress ? [lastInbound.fromAddress] : []);
    });
    foot.appendChild(reply);
    var participants = threadParticipants();
    if (participants.length > 1) {
      var replyAll = el("button", "cbm-button cbm-button--secondary", "↩ Reply all (" + participants.length + ")");
      replyAll.type = "button";
      replyAll.addEventListener("click", function () { openReply(participants); });
      foot.appendChild(replyAll);
    }
    if (lastMsg && lastMsg.bodyHtml) {
      var fwd = el("button", "cbm-button cbm-button--secondary", "↪ Forward"); fwd.type = "button";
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
          backToConv: convId,
        });
      });
      foot.appendChild(fwd);
    }
    foot.appendChild(removeConversationBtn(convId));
    var close = el("button", "cbm-button cbm-button--secondary", "Close"); close.type = "button";
    close.addEventListener("click", closeComm);
    foot.appendChild(close);
  }

  async function viewOriginal(m, c, convId) {
    var body = $("crCommBody");
    $("crCommTitle").textContent = (c.subject || "(no subject)") + " — original";
    body.innerHTML = "";
    body.appendChild(el("p", "dir__restricted", "Loading the original message…"));
    var foot = $("crCommFoot"); foot.innerHTML = "";
    var back = el("button", "cbm-button cbm-button--secondary", "← Back to conversation"); back.type = "button";
    back.addEventListener("click", function () { viewConversation(convId); });
    foot.appendChild(back);
    try {
      var o = await api("/communications/" + encodeURIComponent(m.id) + "/original");
    } catch (e) {
      if (e.status === 401) { goLogin(); return; }
      body.innerHTML = ""; body.appendChild(el("p", "form-error", e.message)); return;
    }
    body.innerHTML = "";
    var meta = el("div", "cr__orig-meta");
    [["From", o.from || o.fromAddress], ["To", o.to], ["Cc", o.cc],
     ["Date", fmtWhen(o.sentAt)], ["Subject", o.subject]
    ].forEach(function (pair) {
      if (!pair[1]) return;
      var row = el("div");
      row.appendChild(el("span", "cr__orig-l", pair[0] + ": "));
      row.appendChild(el("span", null, pair[1]));
      meta.appendChild(row);
    });
    body.appendChild(meta);
    var atts = (o.attachments || []).filter(function (a) { return !a.inline; });
    if (atts.length) {
      body.appendChild(el("div", "cr__orig-atts", "Attachments: " + atts.map(function (a) {
        return (a.filename || "attachment") + (a.size ? " (" + fmtBytes(a.size) + ")" : "");
      }).join(", ")));
    }
    var frame = el("iframe", "cr__orig-frame");
    frame.setAttribute("sandbox", "allow-same-origin allow-popups allow-popups-to-escape-sandbox");
    frame.srcdoc = "<!doctype html><html><head><style>" +
      "body{margin:12px;font-family:Arial,Helvetica,sans-serif;color:#222;background:#fff;word-break:break-word}" +
      "img{max-width:100%}" +
      "</style><base target=\"_blank\"></head><body>" +
      (o.bodyHtml || "<p>(no content)</p>") + "</body></html>";
    body.appendChild(frame);
  }

  // Two-step "Remove from this contact" (no browser confirm dialogs).
  function removeConversationBtn(convId) {
    var btn = el("button", "cbm-button cbm-button--secondary", "Not related — remove"); btn.type = "button";
    var armed = false;
    btn.addEventListener("click", async function () {
      if (!armed) { armed = true; btn.textContent = "Really remove from this contact?"; return; }
      btn.disabled = true;
      try {
        await api("/records/" + encodeURIComponent(RECORD_ID) +
                  "/conversations/" + encodeURIComponent(convId) + "/exclude", { method: "POST" });
        closeComm(); loadConversations();
      } catch (e) {
        if (e.status === 401) { goLogin(); return; }
        btn.disabled = false; btn.textContent = e.message;
      }
    });
    return btn;
  }

  // ---- "Add emails…" — mailbox search, attach a thread to this contact -----
  function addEmailsDialog() {
    openComm("Add emails", "Find a conversation in your mailbox");
    var body = $("crCommBody");
    var row = el("div", "cr__msg-field cr__search-row");
    var input = el("input"); input.type = "text"; input.className = "cr__msg-input";
    input.placeholder = "Search your mailbox (sender, subject, words…)";
    var go = el("button", "cbm-button", "Search"); go.type = "button";
    row.appendChild(input); row.appendChild(go); body.appendChild(row);
    var results = el("div"); body.appendChild(results);

    async function run() {
      var q = input.value.trim(); if (!q) return;
      results.innerHTML = "";
      results.appendChild(el("p", "dir__restricted", "Searching…"));
      try {
        var res = await api("/mailsearch?q=" + encodeURIComponent(q));
        results.innerHTML = "";
        var threads = res.threads || [];
        if (!threads.length) { results.appendChild(el("p", "dir__restricted", "No matching conversations.")); return; }
        threads.forEach(function (t) {
          var card = el("div", "cr__msg-card");
          var head = el("div", "cr__msg-head");
          head.appendChild(el("span", "cr__msg-who", (t.from || "") + " — " + (t.subject || "(no subject)")));
          head.appendChild(el("span", "cr__msg-when", fmtWhen(t.date)));
          var add = el("button", "cbm-button dir__sm", "Add to this contact"); add.type = "button";
          add.addEventListener("click", async function () {
            add.disabled = true; add.textContent = "Adding…";
            try {
              await api("/records/" + encodeURIComponent(RECORD_ID) + "/conversations/include", {
                method: "POST", body: JSON.stringify({ gmailThreadId: t.gmailThreadId })
              });
              add.textContent = "Added ✓"; loadConversations();
            } catch (e) {
              if (e.status === 401) { goLogin(); return; }
              add.disabled = false; add.textContent = e.message;
            }
          });
          head.appendChild(add);
          card.appendChild(head);
          card.appendChild(el("p", "dir__restricted", t.snippet || ""));
          results.appendChild(card);
        });
      } catch (e) {
        if (e.status === 401) { goLogin(); return; }
        results.innerHTML = ""; results.appendChild(el("p", "form-error", e.message));
      }
    }
    go.addEventListener("click", run);
    input.addEventListener("keydown", function (e) { if (e.key === "Enter") run(); });
    var foot = $("crCommFoot"); foot.innerHTML = "";
    var close = el("button", "cbm-button cbm-button--secondary", "Close"); close.type = "button";
    close.addEventListener("click", closeComm);
    foot.appendChild(close);
    input.focus();
  }

  // ---- compose -------------------------------------------------------------
  function composeMessage(pre) {
    pre = pre || {};
    var replyKey = pre.replyToId || null;
    openComm((detail && detail.name) || "",
      pre.forward ? "Forward" : (pre.replyToId ? "Reply" : "New email"));
    var body = $("crCommBody");

    var fromRow = commHeaderRow("From", senderMailbox || "…");
    body.appendChild(fromRow);
    function setFrom(text) { fromRow.querySelector(".cr__fact-v").textContent = text; }
    function seedIfReady() { if (senderSignature) seedSignature(); }
    if (senderMailbox === undefined) {
      api("/mailbox").then(function (r) {
        senderMailbox = (r && r.mailbox) || null;
        senderSignature = (r && r.signature) || "";
        setFrom(senderMailbox || "no {{abbr}} email on your profile — sending won't work");
        seedIfReady();
      }).catch(function () { setFrom("your {{abbr}} email address"); });
    } else if (senderMailbox === null) {
      setFrom("no {{abbr}} email on your profile — sending won't work");
    }

    // To: the contact's own addresses as checkboxes — all checked on a fresh
    // compose; a reply pre-checks only the replied-to addresses; a forward
    // starts with nobody selected.
    var preAddrs = String(pre.to || "").split(/[,;\s]+/).filter(Boolean)
      .map(function (a) { return extractEmail(a); });
    var preKeys = preAddrs.map(function (a) { return a.toLowerCase(); });
    var recipChecks = [];
    if (contactEmails.length) {
      var toWrap = el("div", "cr__msg-field");
      var toHead = el("div", "cr__to-head");
      toHead.appendChild(el("span", "cr__msg-label", "To"));
      toWrap.appendChild(toHead);
      var listEl = el("div", "cr__to-list");
      contactEmails.forEach(function (c) {
        var lab = el("label", "cr__addr-check");
        var box = el("input"); box.type = "checkbox";
        // A fresh compose ticks the contact's own address; another current
        // address (#136) is offered unticked, for the member to pick.
        box.checked = pre.forward ? false
          : (pre.to ? preKeys.indexOf(c.email.toLowerCase()) !== -1 : !c.other);
        box.addEventListener("change", onRecipientsChanged);
        lab.appendChild(box);
        lab.appendChild(document.createTextNode(" " + (c.name || c.email) + " — " + c.email));
        listEl.appendChild(lab);
        recipChecks.push({ email: c.email, box: box });
      });
      toWrap.appendChild(listEl);
      body.appendChild(toWrap);
    }
    var knownEmails = {};
    recipChecks.forEach(function (r) { knownEmails[r.email.toLowerCase()] = 1; });
    var extra = preAddrs.filter(function (a) { return !knownEmails[a.toLowerCase()]; }).join(", ");
    var addrPlaceholder = "name@example.com, another@example.com";
    var otherWrap = commField(contactEmails.length ? "Other recipients" : "To",
      "crMsgTo", extra, false, { placeholder: addrPlaceholder, onInput: onRecipientsChanged });
    var otherLab = otherWrap.querySelector(".cr__msg-label");
    var toggles = el("span", "cr__ccbcc-toggles");
    var ccLink = el("button", "cr__link-btn", "Cc"); ccLink.type = "button";
    var bccLink = el("button", "cr__link-btn", "Bcc"); bccLink.type = "button";
    toggles.appendChild(ccLink); toggles.appendChild(bccLink);
    var labLine = el("div", "cr__to-head");
    otherWrap.insertBefore(labLine, otherLab);
    labLine.appendChild(otherLab); labLine.appendChild(toggles);
    body.appendChild(otherWrap);
    var ccField = commField("Cc", "crMsgCc", "", false, { placeholder: addrPlaceholder, onInput: onRecipientsChanged });
    var bccField = commField("Bcc", "crMsgBcc", "", false, { placeholder: addrPlaceholder, onInput: onRecipientsChanged });
    ccField.hidden = true; bccField.hidden = true;
    body.appendChild(ccField); body.appendChild(bccField);
    ccLink.addEventListener("click", function () { ccField.hidden = false; ccLink.hidden = true; $("crMsgCc").focus(); });
    bccLink.addEventListener("click", function () { bccField.hidden = false; bccLink.hidden = true; $("crMsgBcc").focus(); });

    function fieldAddrs(id) {
      var e = $(id);
      return e && !e.closest(".cr__msg-field").hidden ? parseAddrList(e.value) : { emails: [], invalid: [] };
    }
    function recipientSets() {
      var seen = {};
      function dedupe(list) {
        var out = [];
        list.forEach(function (a) {
          var k = a.toLowerCase();
          if (!seen[k]) { seen[k] = 1; out.push(a); }
        });
        return out;
      }
      var toParsed = fieldAddrs("crMsgTo"), ccParsed = fieldAddrs("crMsgCc"), bccParsed = fieldAddrs("crMsgBcc");
      var checked = [];
      recipChecks.forEach(function (r) { if (r.box.checked) checked.push(r.email); });
      return {
        to: dedupe(checked.concat(toParsed.emails)),
        cc: dedupe(ccParsed.emails),
        bcc: dedupe(bccParsed.emails),
        invalid: toParsed.invalid.concat(ccParsed.invalid, bccParsed.invalid),
      };
    }
    function recipientList() {
      var s = recipientSets();
      return s.to.concat(s.cc, s.bcc);
    }

    // --- template picker (ET): EspoCRM renders server-side; the parse feeds
    // this contact as the {Parent.*}/{Contact.*} context.
    var templateAttachments = [];   // {id, name} chips from the selected template
    var localAttachments = [];      // {filename, contentType, dataBase64, size}
    var tplConfirmEl = null, preTplSnapshot = null;
    var tplWrap = el("div", "cr__msg-field");
    tplWrap.hidden = true;
    var tplLab = el("span", "cr__msg-label", "Template");
    var tplCombo = makeCombobox({
      placeholder: "Search templates…",
      allowClear: true,
      emptyLabel: "No template",
      onSelect: function (id) { onTemplatePicked(id); },
    });
    var tplNotice = el("p", "cr__notice-line"); tplNotice.hidden = true;
    tplWrap.appendChild(tplLab); tplWrap.appendChild(tplCombo.el); tplWrap.appendChild(tplNotice);
    body.appendChild(tplWrap);
    if (commsOn()) {
      api("/emailtemplates").then(function (r) {
        var tpls = (r && r.templates) || [];
        if (tpls.length) {
          tplCombo.setOptions(tpls.map(function (t) { return { id: t.id, label: t.name }; }));
          tplWrap.hidden = false;
        }
      }).catch(function () { /* no picker — compose works without it */ });
    }

    var quoteHtml = pre.quote ? buildQuoteHtml(pre.quote)
      : (pre.forward ? buildForwardHtml(pre.forward) : "");
    var initialSubject = pre.subject || "";
    var pristineBodies = {};
    function markPristine(v) { pristineBodies[String(v || "")] = 1; }
    function bodyPristine() { return !!pristineBodies[String(commBodyValue() || "")]; }
    function seedSignature() {
      if (!senderSignature) return;
      if (!bodyPristine()) return;  // the user already typed — never overwrite
      setMsgBody("<p><br></p><p><br></p>" + senderSignature +
        (quoteHtml ? "<p><br></p>" + quoteHtml : ""));
      markPristine(commBodyValue());
    }
    function draftHasContent() {
      return !!($("crMsgSubject").value.trim() !== initialSubject.trim() && $("crMsgSubject").value.trim()) ||
        !bodyPristine() ||
        localAttachments.length > 0;
    }
    function setMsgBody(html) {
      var e = $("crMsgBody");
      if (!e) return;
      if (e._cbmRichText) e._cbmRichText.setValue(html);
      else e.value = html.replace(/<br\s*\/?>/gi, "\n").replace(/<\/p\s*>/gi, "\n\n").replace(/<[^>]+>/g, "");
    }
    function buildQuoteHtml(q) {
      var head = "On " + (q.date ? fmtWhen(q.date) : "an earlier date") +
        ", " + (q.from || "they") + " wrote:";
      var p = el("p", null, head);  // textContent escapes the name
      return "<blockquote class=\"quoted-reply\">" + p.outerHTML + (q.html || "") + "</blockquote>";
    }
    function buildForwardHtml(f) {
      var lines = [
        "---------- Forwarded message ----------",
        "From: " + (f.from || "?"),
        f.date ? "Date: " + fmtWhen(f.date) : "",
        f.subject ? "Subject: " + f.subject : "",
        f.to ? "To: " + f.to : "",
      ].filter(Boolean);
      var headHtml = lines.map(function (t) { return el("p", null, t).outerHTML; }).join("");
      return "<blockquote class=\"quoted-reply\">" + headHtml + (f.html || "") + "</blockquote>";
    }
    function onTemplatePicked(id) {
      if (tplConfirmEl) { tplConfirmEl.remove(); tplConfirmEl = null; }
      if (!id) {
        if (preTplSnapshot) {
          $("crMsgSubject").value = preTplSnapshot.subject;
          setMsgBody(preTplSnapshot.body);
          if (preTplSnapshot.pristine) markPristine(commBodyValue());
          templateAttachments = preTplSnapshot.tplAttach.slice();
          renderAttachChips();
          preTplSnapshot = null;
          tplNotice.hidden = true;
          markEdited();
        }
        return;
      }
      if (!draftHasContent()) { applyTemplate(id); return; }
      tplConfirmEl = el("div", "cr__notice-line is-warn");
      tplConfirmEl.appendChild(document.createTextNode("Replace current content? "));
      var yes = el("button", "cbm-button", "Replace"); yes.type = "button";
      var no = el("button", "cbm-button cbm-button--secondary", "Keep my draft"); no.type = "button";
      yes.addEventListener("click", function () { tplConfirmEl.remove(); tplConfirmEl = null; applyTemplate(id); });
      no.addEventListener("click", function () { tplConfirmEl.remove(); tplConfirmEl = null; tplCombo.setText(""); });
      tplConfirmEl.appendChild(yes); tplConfirmEl.appendChild(document.createTextNode(" "));
      tplConfirmEl.appendChild(no);
      tplWrap.appendChild(tplConfirmEl);
    }
    async function applyTemplate(id) {
      tplNotice.hidden = true;
      preTplSnapshot = {
        subject: $("crMsgSubject").value,
        body: String(commBodyValue() || ""),
        pristine: bodyPristine(),
        tplAttach: templateAttachments.slice(),
      };
      try {
        var r = await api("/records/" + encodeURIComponent(RECORD_ID) +
          "/emailtemplates/" + encodeURIComponent(id) + "/parse", {
          method: "POST",
          body: JSON.stringify({ emailAddress: recipientList()[0] || "" }),
        });
        $("crMsgSubject").value = r.subject || "";
        setMsgBody((r.bodyHtml || "") +
          (senderSignature ? "<p><br></p>" + senderSignature : "") +
          (quoteHtml ? "<p><br></p>" + quoteHtml : ""));
        templateAttachments = (r.attachments || []).slice();
        renderAttachChips();
        if ((r.leftoverTokens || []).length) {
          tplNotice.textContent = "Some placeholders couldn't be filled: " +
            r.leftoverTokens.join(", ") + " — review the draft before sending.";
          tplNotice.className = "cr__notice-line is-warn"; tplNotice.hidden = false;
        }
        markEdited();
      } catch (e) {
        if (e.status === 401) { flushDraft(); goLogin(); return; }
        preTplSnapshot = null;
        tplNotice.textContent = e.message || "Couldn't apply the template.";
        tplNotice.className = "cr__notice-line is-error"; tplNotice.hidden = false;
        tplCombo.setText("");
      }
    }

    body.appendChild(commField("Subject", "crMsgSubject", pre.subject, false, { onInput: markEdited }));
    body.appendChild(commField("Message", "crMsgBody", "", true, { onInput: markEdited }));
    markPristine("");
    if (quoteHtml) {
      setMsgBody("<p><br></p>" + quoteHtml);
      markPristine(commBodyValue());
    }
    if (senderSignature) seedSignature();

    // --- attachments: template chips + local uploads (20 MB total cap).
    var attachWrap = el("div", "cr__msg-field");
    var chipsEl = el("div", "cr__attach-chips");
    var attachTotalEl = el("p", "cr__attach-total"); attachTotalEl.hidden = true;
    var attachLine = el("div", "cr__opt-line");
    var fileBtn = el("button", "cbm-button cbm-button--secondary", "Attach files…"); fileBtn.type = "button";
    var fileInput = el("input"); fileInput.type = "file"; fileInput.multiple = true; fileInput.hidden = true;
    fileBtn.addEventListener("click", function () { fileInput.click(); });
    attachLine.appendChild(fileBtn); attachLine.appendChild(fileInput);
    attachWrap.appendChild(el("span", "cr__msg-label", "Attachments"));
    attachWrap.appendChild(chipsEl); attachWrap.appendChild(attachTotalEl); attachWrap.appendChild(attachLine);
    body.appendChild(attachWrap);
    var MAX_ATTACH_TOTAL = 20 * 1024 * 1024;
    function attachTotal() {
      return localAttachments.reduce(function (n, f) { return n + (f.size || 0); }, 0);
    }
    function renderAttachChips() {
      chipsEl.innerHTML = "";
      function chip(name, size, onRemove) {
        var c = el("span", "cr__attach-chip");
        c.appendChild(document.createTextNode(name + " "));
        if (size) c.appendChild(el("span", "cr__attach-size", "(" + fmtBytes(size) + ") "));
        var x = el("button", "cr__chip-x", "✕"); x.type = "button"; x.title = "Remove attachment";
        x.addEventListener("click", onRemove);
        c.appendChild(x); chipsEl.appendChild(c);
      }
      templateAttachments.forEach(function (a, i) {
        chip(a.name || "attachment", a.size || 0, function () {
          templateAttachments.splice(i, 1); renderAttachChips(); markEdited();
        });
      });
      localAttachments.forEach(function (f, i) {
        chip(f.filename, f.size || 0, function () {
          localAttachments.splice(i, 1); renderAttachChips(); markEdited();
        });
      });
      var total = attachTotal();
      attachTotalEl.hidden = !localAttachments.length;
      attachTotalEl.textContent = "Total " + fmtBytes(total) + " of 20 MB";
    }
    fileInput.addEventListener("change", function () {
      Array.prototype.forEach.call(fileInput.files || [], function (file) {
        if (attachTotal() + file.size > MAX_ATTACH_TOTAL) {
          footErr("“" + file.name + "” would push the attachments over 20 MB — remove something first.");
          return;
        }
        var reader = new FileReader();
        reader.onload = function () {
          var b64 = String(reader.result || "").split(",")[1] || "";
          localAttachments.push({
            filename: file.name,
            contentType: file.type || "application/octet-stream",
            dataBase64: b64,
            size: file.size,
          });
          renderAttachChips();
          markEdited();
        };
        reader.readAsDataURL(file);
      });
      fileInput.value = "";
    });
    function attachmentPayload() {
      return templateAttachments.map(function (a) {
        return { espoId: a.id, filename: a.name };
      }).concat(localAttachments.map(function (f) {
        return { filename: f.filename, contentType: f.contentType, dataBase64: f.dataBase64 };
      }));
    }

    var allowUnknown = false;
    var resolvedAddresses = {};   // addresses handled (added) this compose
    var commResolvers = null;     // one entry per unknown recipient, built once
    var optionsPanel = el("div");
    body.appendChild(optionsPanel);

    // --- footer: status line + Cancel + Send.
    var foot = $("crCommFoot"); foot.innerHTML = "";
    var footMsg = el("p", "cr__foot-msg form-error"); footMsg.hidden = true;
    var footSummary = el("p", "cr__foot-summary");
    var cancel = el("button", "cbm-button cbm-button--secondary", "Cancel"); cancel.type = "button";
    cancel.addEventListener("click", requestCloseComm);
    var send = el("button", "cbm-button", "Send"); send.type = "button";
    foot.appendChild(footSummary); foot.appendChild(footMsg);
    foot.appendChild(cancel); foot.appendChild(send);

    function footErr(text) {
      footMsg.textContent = text; footMsg.className = "cr__foot-msg form-error";
      footMsg.hidden = false; footSummary.hidden = true;
    }
    function footWarn(text) {
      footMsg.textContent = text; footMsg.className = "cr__foot-msg cr__notice-line is-warn";
      footMsg.hidden = false; footSummary.hidden = true;
    }
    function clearFootMsg() { footMsg.hidden = true; footSummary.hidden = false; }
    function updateSummary() {
      var s = recipientSets();
      var n = s.to.length + s.cc.length + s.bcc.length;
      if (!n) { footSummary.textContent = "No recipients selected."; return; }
      var parts = [];
      if (s.cc.length || s.bcc.length) {
        parts.push(s.to.length + " To");
        if (s.cc.length) parts.push(s.cc.length + " Cc");
        if (s.bcc.length) parts.push(s.bcc.length + " Bcc");
      }
      footSummary.textContent = "Sending to " + n + (n === 1 ? " recipient" : " recipients") +
        (parts.length ? " (" + parts.join(", ") + ")" : "");
    }

    var sendArmed = false;
    function disarmSend() {
      if (sendArmed) { sendArmed = false; send.textContent = commResolvers ? "Add & Send" : "Send"; }
    }
    function onRecipientsChanged() {
      if (commResolvers) {
        commResolvers = null; allowUnknown = false;
        optionsPanel.innerHTML = "";
        send.textContent = "Send";
      }
      disarmSend(); clearFootMsg(); updateSummary(); markEdited();
    }
    updateSummary();

    // --- draft persistence.
    var draftTimer = null;
    function draftState() {
      return {
        ts: Date.now(),
        subject: $("crMsgSubject").value,
        body: String(commBodyValue() || ""),
        to: $("crMsgTo").value,
        cc: $("crMsgCc") ? $("crMsgCc").value : "",
        bcc: $("crMsgBcc") ? $("crMsgBcc").value : "",
        ccShown: !ccField.hidden, bccShown: !bccField.hidden,
        checked: recipChecks.filter(function (r) { return r.box.checked; })
          .map(function (r) { return r.email.toLowerCase(); }),
        tplAttach: templateAttachments,
      };
    }
    function flushDraft() {
      if (draftTimer) { clearTimeout(draftTimer); draftTimer = null; }
      if (draftHasContent()) storeDraft(replyKey, draftState());
    }
    function markEdited() {
      disarmSend();
      if (draftTimer) clearTimeout(draftTimer);
      draftTimer = setTimeout(function () {
        draftTimer = null;
        if (draftHasContent()) storeDraft(replyKey, draftState());
        else clearDraft(replyKey);
      }, 800);
    }
    var savedDraft = loadDraft(replyKey);
    if (savedDraft && (savedDraft.subject || savedDraft.body || savedDraft.to)) {
      $("crMsgSubject").value = savedDraft.subject || "";
      if (savedDraft.body) setMsgBody(savedDraft.body);
      $("crMsgTo").value = savedDraft.to || "";
      if (savedDraft.ccShown || savedDraft.cc) { ccField.hidden = false; ccLink.hidden = true; $("crMsgCc").value = savedDraft.cc || ""; }
      if (savedDraft.bccShown || savedDraft.bcc) { bccField.hidden = false; bccLink.hidden = true; $("crMsgBcc").value = savedDraft.bcc || ""; }
      if (savedDraft.checked && recipChecks.length) {
        var wanted = {};
        savedDraft.checked.forEach(function (a) { wanted[a] = 1; });
        recipChecks.forEach(function (r) { r.box.checked = !!wanted[r.email.toLowerCase()]; });
      }
      templateAttachments = (savedDraft.tplAttach || []).slice();
      renderAttachChips();
      updateSummary();
      var note = el("div", "cr__notice-line cr__draft-note");
      note.appendChild(document.createTextNode("Restored your unsent draft."));
      var fresh = el("button", "cr__link-btn", "Start fresh"); fresh.type = "button";
      fresh.addEventListener("click", function () {
        clearDraft(replyKey);
        note.remove();
        $("crMsgSubject").value = initialSubject;
        setMsgBody("");
        markPristine("");
        if (quoteHtml) { setMsgBody("<p><br></p>" + quoteHtml); markPristine(commBodyValue()); }
        seedSignature();
        $("crMsgTo").value = extra;
        if ($("crMsgCc")) $("crMsgCc").value = "";
        if ($("crMsgBcc")) $("crMsgBcc").value = "";
        recipChecks.forEach(function (r) {
          r.box.checked = pre.forward ? false
            : (pre.to ? preKeys.indexOf(r.email.toLowerCase()) !== -1 : true);
        });
        templateAttachments = []; localAttachments = [];
        renderAttachChips(); updateSummary(); clearFootMsg();
      });
      note.appendChild(fresh);
      body.insertBefore(note, body.firstChild);
    }

    composeGuard = {
      dirty: function () { return draftHasContent(); },
      discard: function () {
        if (draftTimer) { clearTimeout(draftTimer); draftTimer = null; }
        clearDraft(replyKey);
      },
      backConvId: pre.backToConv || null,
    };

    // Recipients that are neither this contact's addresses nor CBM-internal.
    function unknownRecipients(recipients) {
      var known = {};
      contactEmails.forEach(function (c) { known[c.email.toLowerCase()] = 1; });
      return recipients.filter(function (a) {
        a = a.toLowerCase();
        return !known[a] && !resolvedAddresses[a] && !/@cbmentors\.org$/.test(a);
      });
    }

    // The unknown-recipient panel, contact-scoped: an address the CRM doesn't
    // know can be ADDED TO THIS CONTACT (their second address — common case);
    // an address that belongs to someone else just receives the email. No
    // create-contact/company branch here — that lives on the record pages.
    async function buildUnknownPanel(unknown) {
      optionsPanel.innerHTML = "";
      optionsPanel.appendChild(el("p", "dir__restricted", "Checking the CRM for " +
        (unknown.length === 1 ? "this address…" : "these addresses…")));
      var lookups = {};
      for (var i = 0; i < unknown.length; i++) {
        try { lookups[unknown[i]] = await api("/contactlookup?email=" + encodeURIComponent(unknown[i])); }
        catch (e) {
          if (e.status === 401) { flushDraft(); goLogin(); return; }
          lookups[unknown[i]] = { found: false };
        }
      }
      optionsPanel.innerHTML = "";
      var head = el("p", "cr__notice-line is-warn",
        (unknown.length === 1 ? "This recipient isn't" : "These recipients aren't") +
        " one of " + ((detail && detail.name) || "this contact") + "'s known addresses." +
        " Leave the box checked to save a new address on this contact, or uncheck to send without saving it." +
        " Then click Add & Send.");
      optionsPanel.appendChild(head);
      commResolvers = [];
      unknown.forEach(function (addr) {
        optionsPanel.appendChild(addressRow(addr, lookups[addr] || { found: false }));
      });
      send.textContent = "Add & Send";
      optionsPanel.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function addressRow(addr, lookup) {
      var row = el("div", "cr__msg-field cr__addr-row");
      var head = el("div", "cr__opt-line");
      var who = el("span", "cr__msg-label");
      var checkLab = el("label", "cr__addr-check");
      var check = el("input"); check.type = "checkbox";
      checkLab.appendChild(check);
      var checkText = document.createTextNode("");
      checkLab.appendChild(checkText);
      head.appendChild(who); head.appendChild(checkLab);
      row.appendChild(head);
      var err = el("p", "form-error"); err.hidden = true;

      var resolver;
      if (lookup.found && lookup.contact) {
        // Belongs to someone else in the CRM — never graft their address onto
        // THIS contact; they simply receive the email.
        var c = lookup.contact;
        var kind = c.isCbmMember ? "a {{abbr}} member" : (c.company ? c.company : "an existing contact");
        who.textContent = addr + " — " + (c.name || "?") + " (" + kind + ", already in the CRM)";
        check.checked = false; check.disabled = true;
        checkText.textContent = " Will receive the email";
        resolver = async function () { return false; };
      } else {
        who.textContent = addr + " — not one of this contact's saved addresses";
        check.checked = true;
        checkText.textContent = " Add this address to " + ((detail && detail.name) || "the contact");
        resolver = async function () {
          if (!check.checked) return false;
          await api("/contacts/" + encodeURIComponent(RECORD_ID) + "/addresses", {
            method: "POST", body: JSON.stringify({ address: addr }),
          });
          resolvedAddresses[addr.toLowerCase()] = 1;
          contactEmails.push({ name: (detail && detail.name) || addr, email: addr });
          return true;
        };
      }
      row.appendChild(err);
      commResolvers.push({ addr: addr, resolve: resolver, errEl: err });
      return row;
    }

    async function doSend() {
      var sets = recipientSets();
      if (sets.invalid.length) {
        footErr("These don't look like email addresses: " + sets.invalid.join(", ") +
          " — fix or remove them. Separate addresses with commas.");
        return;
      }
      var recipients = sets.to.concat(sets.cc, sets.bcc);
      if (!recipients.length) {
        footErr("Choose at least one recipient.");
        $("crMsgTo").focus();
        return;
      }
      if (bodyPristine() && !pre.forward) {
        footErr("Write a message first.");
        var bodyEl = $("crMsgBody");
        if (bodyEl && bodyEl._cbmRichText) bodyEl._cbmRichText.focus();
        else if (bodyEl) bodyEl.focus();
        return;
      }
      var holdups = [];
      if (!$("crMsgSubject").value.trim()) holdups.push("it has no subject");
      var tokenScan = ($("crMsgSubject").value + " " + String(commBodyValue() || ""))
        .replace(new RegExp("<blockquote[\\s\\S]*$"), "");
      var leftover = tokenScan.match(/\{[A-Za-z][A-Za-z0-9]*\.[A-Za-z0-9_]+\}/g);
      if (leftover) holdups.push("it still contains unfilled placeholders (" + leftover.slice(0, 3).join(", ") + ")");
      if (holdups.length && !sendArmed) {
        sendArmed = true;
        footWarn("Before this goes out: " + holdups.join(", and ") + ". Click “Send anyway” to send it as is.");
        send.textContent = "Send anyway";
        return;
      }
      clearFootMsg();
      var unknown = unknownRecipients(recipients);
      if (unknown.length && commResolvers === null) {
        await buildUnknownPanel(unknown);   // first click: show the rows
        return;
      }
      if (commResolvers) {
        for (var ri = 0; ri < commResolvers.length; ri++) {
          var r = commResolvers[ri];
          if (resolvedAddresses[r.addr.toLowerCase()]) continue;
          r.errEl.hidden = true;
          try {
            var did = await r.resolve();
            if (!did) allowUnknown = true;
          } catch (e) {
            if (e.status === 401) { flushDraft(); goLogin(); return; }
            r.errEl.textContent = e.message; r.errEl.hidden = false;
            r.errEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
            footErr("Fix the highlighted recipient above (or uncheck it), then Send again.");
            return;
          }
        }
      }
      send.disabled = true; send.textContent = "Sending…";
      var payload = {
        to: sets.to,
        cc: sets.cc,
        bcc: sets.bcc,
        subject: $("crMsgSubject").value,
        body: commBodyValue(),
        replyToCommunicationId: pre.replyToId || null,
        allowUnknownRecipients: allowUnknown,
        attachments: attachmentPayload(),
      };
      var showProgress = JSON.stringify(payload).length > 300 * 1024;
      try {
        var sendResult = await apiPostProgress(
          "/records/" + encodeURIComponent(RECORD_ID) + "/messages",
          payload,
          showProgress ? function (pct) { send.textContent = "Sending… " + pct + "%"; } : null
        );
        clearDraft(replyKey);
        if (sendResult && sendResult.writeBack && sendResult.writeBack.ok === false) {
          composeGuard = null;
          showWriteBackRetry(sendResult.writeBack);
          loadConversations();
          return;
        }
        closeComm();
        if (sendResult && sendResult.ingestWarning) {
          notify("Email sent. " + sendResult.ingestWarning);
        } else {
          notify("Email sent.");
        }
        loadConversations();
      } catch (e) {
        if (e.status === 401) { flushDraft(); goLogin(); return; }
        footErr(e.message);
        send.disabled = false; send.textContent = commResolvers ? "Add & Send" : "Send";
        sendArmed = false;
        if (e.status === 400 && /aren't contacts/.test(e.message || "")) {
          commResolvers = null;
          var still = unknownRecipients(recipientList());
          if (still.length) await buildUnknownPanel(still);
        }
      }
    }
    send.addEventListener("click", doSend);

    // Sent-but-not-recorded: swap the dialog to a retry screen (ET-142).
    function showWriteBackRetry(writeBack) {
      $("crCommBody").innerHTML = "";
      var note = el("p", "cr__notice-line is-error",
        writeBack.error || "The message WAS sent, but recording it in the CRM failed.");
      $("crCommBody").appendChild(note);
      $("crCommFoot").innerHTML = "";
      var retry = el("button", "cbm-button", "Retry recording"); retry.type = "button";
      var close = el("button", "cbm-button cbm-button--secondary", "Close"); close.type = "button";
      retry.addEventListener("click", async function () {
        retry.disabled = true; retry.textContent = "Recording…";
        try {
          await api("/emailwriteback", {
            method: "POST", body: JSON.stringify(writeBack.retryPayload || {}),
          });
          closeComm();
          notify("Email sent and recorded in the CRM.");
        } catch (e) {
          if (e.status === 401) { goLogin(); return; }
          note.textContent = (e.message || "Still couldn't record it.") + " Try again?";
          retry.disabled = false; retry.textContent = "Retry recording";
        }
      });
      close.addEventListener("click", closeComm);
      $("crCommFoot").appendChild(retry); $("crCommFoot").appendChild(close);
    }

    // Keyboard start: the first thing that still needs filling in.
    var focusTarget = null;
    if (!recipientList().length) focusTarget = $("crMsgTo");
    else if (!$("crMsgSubject").value.trim()) focusTarget = $("crMsgSubject");
    if (focusTarget) focusTarget.focus();
    else {
      var be = $("crMsgBody");
      if (be && be._cbmRichText) be._cbmRichText.focus();
      else if (be) be.focus();
    }
  }

  // ---- wiring --------------------------------------------------------------
  function wire() {
    document.querySelectorAll("#crTabs .cr__tab").forEach(function (b) {
      b.addEventListener("click", function () { switchTab(b.dataset.crtab); });
    });
    // The Analytics tab only exists where analytics is switched on.
    if (session && session.analyticsEnabled) $("crAnaTab").hidden = false;
    // Only a Contact has an event history, and only when Events is on.
    if (session && session.eventsEnabled && !session.companyPage) {
      $("crEventsTab").hidden = false;
    }
    // Communications is contact-scoped (per-contact conversations). Company
    // records don't carry it — talk to their people instead.
    if (!(session && session.contactPage)) {
      var commsTabBtn = document.querySelector('[data-crtab="communications"]');
      if (commsTabBtn) commsTabBtn.hidden = true;
    }
    // The Contacts tab lives on the Company record page — the people at this
    // company, with a preview pane like the Contacts directory.
    if (session && session.companyPage) $("crContactsTab").hidden = false;
    $("crAnaRefresh").addEventListener("click", function () { renderAnalytics(true); });
    $("crComposeBtn").addEventListener("click", function () {
      if (!commsOn()) { notify("The email integration isn't enabled on this deployment."); return; }
      composeMessage({});
    });
    $("crAddEmailsBtn").addEventListener("click", function () {
      if (!commsOn()) { notify("The email integration isn't enabled on this deployment."); return; }
      addEmailsDialog();
    });
    $("crRefreshBtn").addEventListener("click", function () {
      if (commsOn()) loadConversations();
    });
    $("crCommClose").addEventListener("click", requestCloseComm);
    $("crCommModal").addEventListener("click", function (e) { if (e.target === $("crCommModal")) requestCloseComm(); });
    $("crConfirmCancel").addEventListener("click", closeConfirm);
    $("crConfirmDiscard").addEventListener("click", function () {
      var fn = confirmOnDiscard; closeConfirm();
      if (fn) fn();
    });
    $("crConfirmModal").addEventListener("click", function (e) { if (e.target === $("crConfirmModal")) closeConfirm(); });
    document.addEventListener("keydown", function (e) {
      if (e.key !== "Escape") return;
      if (!$("crConfirmModal").hidden) closeConfirm();
      else if (!$("crCommModal").hidden) requestCloseComm();
    });
    $("crReloadBtn").addEventListener("click", function () { location.reload(); });
    $("crLogoutBtn").addEventListener("click", async function () {
      try { await api("/logout", { method: "POST" }); } catch (e) {}
      location.href = "/";
    });
  }

  (async function init() {
    try { if (window.CBMQuickMail) window.CBMQuickMail.apiBase = API; } catch (e) {}
    if (!RECORD_ID) { fail(new Error("No record id in the address.")); return; }
    var owner = await acquireRecordLock(KIND + ":" + RECORD_ID);
    if (!owner) { hide($("crMainView")); show($("crBlockedView")); wire(); return; }
    try {
      session = await api("/session");
      detail = await api("/records/" + encodeURIComponent(RECORD_ID));
      document.title = "{{abbr}} — " + (detail.name || (session.title || "Record"));
      $("crTitle").textContent = detail.name || "(no name)";
      $("crWhoName").textContent = session.name || session.userName;
      contactEmails = collectContactEmails();
      if (pilotOn()) {
        try { await loadPilot(); } catch (e) { pilotView = null; }
        // UI-36: the record opens on Overview (Doug, 12-11-26), and the open
        // tab is in the address.
        document.querySelectorAll("#crTabs .cr__tab").forEach(function (b) {
          b.addEventListener("click", function () {
            // The full address, so the page's base never turns it into the
            // grid's (page audit: a tab dropped the record from the address).
            history.replaceState(null, "", location.pathname + location.search + "#" +
              b.dataset.crtab);
          });
        });
        document.title = (pilotView && pilotView.name ? pilotView.name : detail.name || "Record") + " · " +
          (KIND === "contacts" ? "Contacts" : "Companies");
      }
      renderOverview();
      if (pilotView) {
        var want = (location.hash || "").replace(/^#/, "");
        if (want && want !== "overview" && want !== "details" && document.querySelector('#crTabs .cr__tab[data-crtab="' + want + '"]:not([hidden])')) switchTab(want);
        if (/[?&]edit=1/.test(location.search)) openPilotEdit(true);
      }
      wireOtherActions();
      wire();
      show($("crMainView"));
    } catch (e) { fail(e); }
  })();
})();
