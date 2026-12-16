/* My Email — the unified inbox across every record the signed-in manager
   handles. Read-only view + read-state curation; replying happens on the
   record page (deep-linked from the thread), where the full record-scoped
   compose lives. */
(function () {
  "use strict";

  var API = "/myemail/api";
  var rows = [];            // inbox rows from the server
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
    show($("loadingState")); hide($("emptyState"));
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
        show($("emptyState")); hide($("inboxTable"));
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

  // --- the inbox's toolbar and filter (UI-31; prds/grid-standard-plan.md) ---------------
  // The toolbar, the filter panel, the label, the count, the search and
  // nothing-found are the shared ones (/shared/gridbar.js). This page
  // declares one filter, Show, and writes no control of its own. Every
  // conversation is in the browser, so the filter and the search work there.
  // Show takes several values (#139; one while the setting FILTER_SEVERAL is
  // off): a conversation passes when it fits ANY ticked choice. The test is
  // handed one text or the whole list of ticked choices.
  // Its choices are views that do not cover every conversation, so with both
  // boxes ticked it still filters: only the conversations that are unread or
  // awaiting a reply show, and the grid says "Filtered by: Show" (Doug's
  // ruling FM5, 12-16-26; UI-31). The shared toolbar reads every box of a
  // fixed list as no filter, so the choices are given by a function, on
  // purpose; `views: true` is read by no script, it marks the exception for
  // tests/test_filter_several_views.py.
  var SHOW_VIEWS = [{ value: "unread", label: "Unread" }, { value: "awaiting", label: "Awaiting your reply" }];
  function showKnown(v) { return SHOW_VIEWS.some(function (o) { return o.value === v; }); }
  var INBOX_FILTERS = [
    { key: "show", label: "Show", kind: "several", was: "one", views: true,
      options: function () { return SHOW_VIEWS; },
      test: function (r, show) {
        return CBMGridBar.listOf(show).some(function (v) {
          return v === "unread" ? !!r.unread : v === "awaiting" ? !!r.awaitingReply : false;
        });
      } },
  ];
  // What the shared toolbar does for a fixed list and not for a list given
  // by a function is done here (FM5): a value outside the list, in the page's
  // address or in the member's memory, is dropped. In the address an unknown
  // value becomes a blank in its place, so the address still names the filter
  // for the visit and the first value still decides while the setting is off.
  function knownAddress(key, known) {
    var a = CBMGridBar.addressValues(window.location ? window.location.search : "");
    if (a[key] != null && a[key] !== "") {
      a[key] = [].concat(a[key]).map(function (v) { return known(String(v)) ? String(v) : ""; });
    }
    return a;
  }
  function dropUnknown(bar, key, known) {
    var had = CBMGridBar.listOf(bar.get(key)), ok = had.filter(known);
    if (ok.length !== had.length) bar.set(key, ok, true);
  }
  // The rows carry markers and a snippet, so the grid sorts the data and
  // this page repaints in that order. The server's order (newest first) stays
  // the default.
  function fitGrid() {
    if (grid) return;
    grid = CBMGrid.enhance($("inboxTable"), { key: "myemail.inbox",
      onSort: function () { renderRows(); },
      toolbar: { host: $("inboxBar"), noun: "conversation|conversations", filters: INBOX_FILTERS,
                 actions: $("inboxActions"), empty: "No conversations found on your records yet.",
                 address: function () { return knownAddress("show", showKnown); },
                 onChange: renderRows } });
    grid.bar.ready.then(function () { dropUnknown(grid.bar, "show", showKnown); renderRows(); });
  }

  // Every row that passes the filter is drawn; the search then reads what
  // each row shows, in every column.
  function renderRows() {
    fitGrid();
    var visible = rows.filter(function (r) { return grid.bar.test(r); });
    if (grid.keys().length) visible = CBMGrid.sortBy(visible, grid.keys(), inboxSortVal);
    var body = $("inboxBody"); body.innerHTML = "";
    visible.forEach(function (r) { body.appendChild(buildRow(r)); });
    var seen = grid.bar.prune(body);
    hide($("emptyState"));
    grid.refresh();
    grid.bar.drawn({ shown: seen, total: rows.length, tbody: body });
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
