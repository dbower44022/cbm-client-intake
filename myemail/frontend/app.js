/* My Email — the unified inbox across every record the signed-in manager
   handles. Read-only view + read-state curation; replying happens on the
   record page (deep-linked from the thread), where the full record-scoped
   compose lives. */
(function () {
  "use strict";

  var API = "/myemail/api";
  var rows = [];            // inbox rows from the server
  var filter = "all";       // all | unread | awaiting
  var search = "";
  var grid = null;          // the shared grid (frontend/shared/grid.js)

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
      throw err;
    }
    return data;
  }

  // Signing in returns to this address, the ?conversation= link included.
  function showLogin() { location.href = "/?next=" + encodeURIComponent("/myemail/" + location.search); }
  function showMessage(text) {
    hide($("inboxView")); $("msgText").textContent = text; show($("msgView"));
  }

  function notice(text, kind) {
    var n = $("notice");
    n.textContent = text;
    n.className = "me__notice" + (kind === "error" ? " is-error" : "");
    show(n);
  }

  // Minimal sanitizer for stored (already server-cleaned) message HTML.
  function sanitizeHtml(html) {
    var tpl = document.createElement("template");
    tpl.innerHTML = String(html || "");
    tpl.content.querySelectorAll("script, style, iframe, object, embed").forEach(function (el) { el.remove(); });
    tpl.content.querySelectorAll("*").forEach(function (el) {
      Array.prototype.slice.call(el.attributes).forEach(function (a) {
        var n = a.name.toLowerCase();
        if (n.indexOf("on") === 0) el.removeAttribute(a.name);
        if ((n === "href" || n === "src") && /^\s*javascript:/i.test(a.value)) el.removeAttribute(a.name);
      });
    });
    return tpl.innerHTML;
  }

  function fmtWhen(stamp) {
    if (!stamp) return "—";
    // CRM stamps are UTC "YYYY-MM-DD HH:MM:SS"; render viewer-local.
    var d = new Date(String(stamp).replace(" ", "T") + "Z");
    if (isNaN(d)) return stamp;
    var today = new Date();
    var sameDay = d.toDateString() === today.toDateString();
    if (sameDay) return d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    return d.toLocaleDateString([], { weekday: "short", month: "short", day: "numeric" }) +
      " " + d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  }

  // --- boot ---
  (async function init() {
    try {
      var s = await api("/session");
      $("whoName").textContent = s.name || s.userName;
      if (!s.commsEnabled) {
        showMessage("The email integration isn't enabled on this deployment.");
        return;
      }
      show($("inboxView"));
      await loadInbox();
      openLinkedConversation();
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      showMessage(e.message || "The server isn't responding right now.");
    }
  })();

  $("logoutBtn").addEventListener("click", async function () {
    try { await api("/logout", { method: "POST" }); } catch (e) {}
    location.href = "/";
  });
  $("refreshBtn").addEventListener("click", loadInbox);
  var searchTimer = null;
  $("search").addEventListener("input", function () {
    var box = this;
    // UI-31: the search narrows after a pause of a fraction of a second.
    if (!uiOn()) { search = box.value; renderRows(); return; }
    clearTimeout(searchTimer);
    searchTimer = setTimeout(function () { search = box.value; renderRows(); }, 200);
  });
  Array.prototype.forEach.call(document.querySelectorAll(".me__filter"), function (b) {
    b.addEventListener("click", function () {
      filter = b.dataset.filter;
      Array.prototype.forEach.call(document.querySelectorAll(".me__filter"), function (x) {
        x.classList.toggle("is-active", x === b);
      });
      renderRows();
    });
  });
  $("markAllBtn").addEventListener("click", async function () {
    var unreadIds = rows.filter(function (r) { return r.unread; }).map(function (r) { return r.id; });
    if (!unreadIds.length) { notice("Nothing unread — you're all caught up."); return; }
    try {
      await api("/markallread", { method: "POST", body: JSON.stringify({ conversationIds: unreadIds }) });
      rows.forEach(function (r) { r.unread = false; });
      renderRows();
      notice("Marked " + unreadIds.length + " conversation" + (unreadIds.length === 1 ? "" : "s") + " as read.");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice(e.message, "error");
    }
  });
  $("threadClose").addEventListener("click", closeThread);
  $("threadBackdrop").addEventListener("click", closeThread);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !$("threadModal").hidden) closeThread();
  });

  // /myemail/?conversation=<id> opens that one conversation (the home
  // page's Needs you Email rows link here; HOME_V2, phase 3). Its inbox row
  // when the list has it, else the thread alone: the thread read is the
  // member's own CRM read, so a conversation they cannot see says so.
  function openLinkedConversation() {
    var id = new URLSearchParams(location.search).get("conversation");
    if (!id) return;
    var row = rows.filter(function (r) { return r.id === id; })[0];
    openThread(row || { id: id, records: [], subject: "" });
  }

  async function loadInbox() {
    hide($("notice"));
    show($("loadingState")); hide($("inboxTable")); hide($("emptyState"));
    try {
      var req = api("/inbox");
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("inboxTable").parentElement, req);
    var res = await req;
      rows = res.conversations || [];
      hide($("loadingState"));
      if (res.profileFound === false) {
        $("emptyState").textContent =
          "Your login isn't linked to a {{abbr}} Mentor profile yet, so there is no email to show. " +
          "Ask an administrator to link your profile in the CRM, then Refresh.";
        show($("emptyState"));
        return;
      }
      renderRows();
    } catch (e) {
      hide($("loadingState"));
      if (e.status === 401) { showLogin(); return; }
      if (e.status === 503) { showMessage(e.message); return; }
      notice(e.message, "error");
    }
  }

  function matchesSearch(r, q) {
    if (!q) return true;
    var hay = [
      r.subject, r.participants, r.summary,
      (r.records || []).map(function (x) { return x.name; }).join(" "),
    ].join(" ").toLowerCase();
    return hay.indexOf(q.toLowerCase()) !== -1;
  }

  // What a conversation sorts by in each column (prds/shared-grid-plan.md
  // § 12): the record names, the people, the subject, and the stamp itself
  // for Last message; blank sorts last.
  function inboxSortVal(r, col) {
    var v;
    if (col === "record") v = (r.records || []).map(function (x) { return x.name || ""; }).join(", ");
    else if (col === "people") v = r.participants;
    else if (col === "subject") v = r.subject;
    else if (col === "lastMessageAt") v = r.lastMessageAt;
    return v == null || v === "" ? null : v;
  }

  // The rows carry chips, links and a snippet, so the grid sorts the data and
  // this page repaints in that order. The server's order (newest first) stays
  // the default.
  function fitGrid() {
    if (grid || !window.CBMGrid) return;
    grid = CBMGrid.enhance($("inboxTable"), { key: "myemail.inbox",
      onSort: function () { renderRows(); },
      // UI-31: the member's Show choice comes back on the next visit.
      onFilters: uiOn() ? function (f) {
        if (!f || ["all", "unread", "awaiting"].indexOf(f.show) < 0) return;
        filter = f.show; renderRows();
      } : undefined });
  }

  // --- UI-31 (UI_GRIDS) -------------------------------------------------------
  // The All / Unread / Awaiting buttons become one drop-down list, Show, with
  // their counts in its choices; the search covers every column shown, with
  // its own Clear, and highlights; Clear filters; a named count; the Show
  // choice remembered, the search empty on arrival; UI-29's nothing-found
  // line. Off, the inbox is as before.
  function uiOn() { return document.body.classList.contains("cbm-ui-grids") && window.CBMGrid && CBMGrid.filterChips; }
  var uiReady = false;
  var SHOW_LABELS = { all: "All conversations", unread: "Unread", awaiting: "Awaiting your reply" };
  function uiSetup() {
    if (uiReady || !uiOn()) return;
    uiReady = true;
    var controls = document.querySelector(".me__controls"), buttons = document.querySelector(".me__filters");
    var lab = document.createElement("label"); lab.className = "me__show";
    var span = document.createElement("span"); span.textContent = "Show";
    var sel = document.createElement("select"); sel.id = "showFilter"; sel.setAttribute("aria-label", "Show");
    ["all", "unread", "awaiting"].forEach(function (k) {
      var o = document.createElement("option"); o.value = k; o.textContent = SHOW_LABELS[k]; sel.appendChild(o);
    });
    sel.addEventListener("change", function () { filter = sel.value; uiSave(); renderRows(); });
    lab.appendChild(span); lab.appendChild(sel);
    controls.insertBefore(lab, buttons);
    buttons.hidden = true;   // replaced by the Show list
    var box = $("search");
    box.type = "search"; box.value = ""; search = "";
    box.placeholder = "Search every column"; box.setAttribute("aria-label", "Search your email");
    var clear = document.createElement("button"); clear.type = "button"; clear.id = "searchClear";
    clear.className = "cbm-button cbm-button--secondary me__sm"; clear.textContent = "Clear";
    clear.addEventListener("click", uiClearSearch);
    box.insertAdjacentElement("afterend", clear);
    var host = document.createElement("span"); host.id = "uiClearFilters";
    clear.insertAdjacentElement("afterend", host);
    var count = document.createElement("p"); count.id = "uiCount"; count.className = "me__uicount";
    controls.insertAdjacentElement("afterend", count);
  }
  function uiSave() { if (grid && grid.saveFilters) grid.saveFilters({ show: filter }); }
  function uiActive() {
    return filter === "all" ? [] : [{ key: "show", label: "Show: " + SHOW_LABELS[filter], el: $("showFilter") }];
  }
  function uiClearFilters() { filter = "all"; uiSave(); renderRows(); }
  function uiClearSearch() { $("search").value = ""; search = ""; renderRows(); $("search").focus(); }
  function uiPaint(unread, awaiting) {
    var sel = $("showFilter");
    sel.options[1].textContent = "Unread" + (unread ? " (" + unread + ")" : "");
    sel.options[2].textContent = "Awaiting your reply" + (awaiting ? " (" + awaiting + ")" : "");
    sel.value = filter;
    CBMGrid.filterChips($("uiClearFilters"), uiActive(), function () {}, uiClearFilters);
  }
  // UI-29: what was searched, with the ways out.
  function uiNothingFound() {
    var e = $("emptyState"), q = (search || "").trim(), act = uiActive();
    e.textContent = "No conversations match" + (q ? " \u201c" + q + "\u201d" : "") +
      (act.length ? " with " + act.map(function (a) { return a.label; }).join(" and ") : "") + ". ";
    function btn(text, run) {
      var b = document.createElement("button"); b.type = "button";
      b.className = "cbm-button cbm-button--secondary me__sm"; b.textContent = text;
      b.addEventListener("click", run); e.appendChild(b);
    }
    if (q) btn("Clear search", uiClearSearch);
    if (act.length) btn("Clear filters", uiClearFilters);
  }

  function renderRows() {
    fitGrid();
    var ui = uiOn();
    if (ui) uiSetup();
    var unread = rows.filter(function (r) { return r.unread; }).length;
    var awaiting = rows.filter(function (r) { return r.awaitingReply; }).length;
    var uc = $("unreadCount"), ac = $("awaitingCount");
    uc.textContent = unread; uc.hidden = !unread;
    ac.textContent = awaiting; ac.hidden = !awaiting;
    if (ui) uiPaint(unread, awaiting);

    var visible = rows.filter(function (r) {
      if (filter === "unread" && !r.unread) return false;
      if (filter === "awaiting" && !r.awaitingReply) return false;
      return ui || matchesSearch(r, search);
    });
    var body = $("inboxBody"); body.innerHTML = "";
    if (ui) return uiDraw(visible, body);
    if (!visible.length) {
      $("emptyState").textContent = rows.length
        ? "No conversations match this view."
        : "No conversations found on your records yet.";
      show($("emptyState")); hide($("inboxTable"));
      return;
    }
    hide($("emptyState")); show($("inboxTable"));
    if (grid && grid.keys().length) visible = CBMGrid.sortBy(visible, grid.keys(), inboxSortVal);
    visible.forEach(function (r) { body.appendChild(buildRow(r)); });
  }

  // UI_GRIDS: every row drawn, then the search over each row's shown text.
  function uiDraw(visible, body) {
    if (grid && grid.keys().length) visible = CBMGrid.sortBy(visible, grid.keys(), inboxSortVal);
    var words = CBMGrid.queryWords(search || ""), seen = 0;
    visible.forEach(function (r) {
      var tr = buildRow(r);
      if (words.length && !CBMGrid.rowMatches(tr, words)) return;
      if (words.length) CBMGrid.highlightRow(tr, words);
      body.appendChild(tr); seen++;
    });
    $("uiCount").textContent = CBMGrid.countText(seen, rows.length, "conversation|conversations");
    if (!seen) {
      if (rows.length) uiNothingFound();
      else $("emptyState").textContent = "No conversations found on your records yet.";
      show($("emptyState")); hide($("inboxTable"));
      return;
    }
    hide($("emptyState")); show($("inboxTable"));
    if (grid) grid.refresh();
  }

  function buildRow(r) {
    var tr = document.createElement("tr");
    tr.className = "me__row" + (r.unread ? " is-unread" : "");
    tr.tabIndex = 0; tr.setAttribute("role", "button");

    var c0 = document.createElement("td");
    if (r.unread) {
      var dot = document.createElement("span"); dot.className = "me__dot"; dot.title = "Unread";
      c0.appendChild(dot);
    }
    if (r.bounced) {
      var bchip = document.createElement("span"); bchip.className = "me__chip me__chip--bounced";
      bchip.textContent = "✕ delivery failed";
      bchip.title = "The newest message is a bounce — the last email did NOT reach the recipient.";
      c0.appendChild(bchip);
    } else if (r.awaitingReply) {
      var chip = document.createElement("span"); chip.className = "me__chip me__chip--awaiting";
      chip.textContent = "Awaiting reply";
      c0.appendChild(chip);
    }

    var c1 = document.createElement("td");
    // The record's name is a label, not a link: a click anywhere on the
    // row opens the email (Doug, 11-20-26). The record opens from the
    // email's window, with its "reply there" button.
    (r.records || []).forEach(function (rec) {
      var tag = document.createElement("span");
      tag.className = "me__rec";
      tag.textContent = rec.name || rec.id;
      c1.appendChild(tag);
    });

    var c2 = document.createElement("td"); c2.className = "me__party";
    c2.textContent = r.participants || "—";

    var c3 = document.createElement("td");
    var subj = document.createElement("span"); subj.className = "me__subject";
    subj.textContent = (r.subject || "(no subject)") +
      (r.messageCount ? " (" + r.messageCount + ")" : "");
    c3.appendChild(subj);
    if (r.summary) {
      var sn = document.createElement("span"); sn.className = "me__snippet";
      sn.textContent = r.summary;
      c3.appendChild(sn);
    }

    var c4 = document.createElement("td"); c4.className = "me__date";
    c4.textContent = fmtWhen(r.lastMessageAt);

    tr.appendChild(c0); tr.appendChild(c1); tr.appendChild(c2); tr.appendChild(c3); tr.appendChild(c4);
    tr.addEventListener("click", function () { openThread(r); });
    tr.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openThread(r); }
    });
    return tr;
  }

  async function openThread(row) {
    $("threadKind").textContent = (row.records || []).map(function (x) { return x.name; }).join(" · ");
    $("threadTitle").textContent = row.subject || "(no subject)";
    $("threadBody").innerHTML = "<p class='me__muted' style='padding:0 1rem'>Loading…</p>";
    $("threadFoot").innerHTML = "";
    show($("threadModal"));
    var c;
    try {
      c = await api("/conversations/" + encodeURIComponent(row.id));
    } catch (e) {
      if (e.status === 401) { closeThread(); showLogin(); return; }
      $("threadBody").innerHTML = "";
      var p = document.createElement("p"); p.className = "form-error"; p.textContent = e.message;
      $("threadBody").appendChild(p);
      return;
    }
    // Opening marks it read server-side — reflect that immediately.
    row.unread = false;
    renderRows();

    var body = $("threadBody"); body.innerHTML = "";
    var msgs = c.messages || [];
    msgs.forEach(function (m, i) {
      if (i === 0) body.appendChild(CBMConversation.startedDivider(m, { fmtWhen: fmtWhen }));
      body.appendChild(CBMConversation.messageCard(m, {
        sanitizeHtml: sanitizeHtml,
        fmtWhen: fmtWhen,
      }));
    });
    if (!msgs.length) {
      var none = document.createElement("p"); none.className = "me__muted";
      none.style.padding = "0 1rem";
      none.textContent = "No messages stored for this conversation.";
      body.appendChild(none);
    }

    var foot = $("threadFoot");
    var recWrap = document.createElement("div"); recWrap.className = "me__openrec";
    (c.records && c.records.length ? c.records : row.records || []).forEach(function (rec) {
      if (!rec.slug && !rec.href) return;
      var a = document.createElement("a");
      a.className = "cbm-button";
      // Opens the record's Communications tab with this conversation's
      // window open, Reply one click away (Doug, 11-19-26), in the record's
      // own named tab.
      a.href = rec.href || ("/" + rec.slug + "/record/" + encodeURIComponent(rec.id)
        + "?tab=communications&conversation=" + encodeURIComponent(row.id));
      a.target = rec.href ? "_blank" : "cbm-rec-" + rec.slug + "-" + rec.id;
      if (rec.href) a.rel = "noopener";
      a.textContent = "Open " + (rec.name || "record") + " — reply there";
      recWrap.appendChild(a);
    });
    foot.appendChild(recWrap);
    var close = document.createElement("button"); close.type = "button";
    close.className = "cbm-button cbm-button--secondary"; close.textContent = "Close";
    close.addEventListener("click", closeThread);
    foot.appendChild(close);
  }

  function closeThread() { hide($("threadModal")); }
})();
