/* User Administration (prds/user-administration-plan.md). The list of
 * CRM user accounts, one account's fields in the CRM's own
 * sections, what the account may do in words (with a second account to
 * compare), and the person behind it. CRM administrators only (ruling U1);
 * a refusal is shown in words. */
(function () {
  "use strict";

  var API = "/users/api";
  var BATCH = 100;          // accounts a read; never above the CRM's 200
  var state = { sort: "", data: null, rows: [], total: 0, allTotal: null, user: null,
                accessMain: null, accessCmp: null, session: null };
  var grid = null;
  var searchTimer = null;
  var loadSeq = 0;          // a later read replaces an earlier one
  var scroller = null;      // further accounts as the member scrolls (UI-22)

  function $(id) { return document.getElementById(id); }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  async function api(path) {
    var resp = await fetch(API + path, { credentials: "same-origin" });
    var data = null;
    try { data = await resp.json(); } catch (e) {}
    if (!resp.ok) {
      var err = new Error((data && typeof data.detail === "string" && data.detail) || ("Request failed (" + resp.status + ")"));
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  function showLogin() { location.href = "/?next=" + encodeURIComponent("/users/" + location.search); }
  function showMessage(text) {
    $("listView").hidden = true; $("userView").hidden = true;
    $("msgText").textContent = text; $("msgView").hidden = false;
  }
  function failed(err) {
    if (err.status === 401) { showLogin(); return; }
    if (err.status === 404 && /Not Found/.test(err.message)) {
      showMessage("User Administration is not switched on for this deployment."); return;
    }
    showMessage(err.message);
  }

  function when(stamp) {
    if (!stamp) return "—";
    var d = new Date(String(stamp).replace(" ", "T") + (/Z|[+-]\d\d:?\d\d$/.test(stamp) ? "" : "Z"));
    return isNaN(d) ? String(stamp) : d.toLocaleString();
  }

  function cellText(v) {
    if (v == null || v === "") return "—";
    if (Array.isArray(v)) return v.length ? v.join(", ") : "—";
    if (v === true) return "Yes";
    if (v === false) return "No";
    return String(v);
  }

  // --- the list's toolbar and filters (UI-31; prds/grid-standard-plan.md) ---------------
  // The toolbar, the one filter panel, the label, the count, the search and
  // nothing-found are the shared ones (/shared/gridbar.js). This page
  // declares two filters, Status and Type, with the choices the session
  // names, and the list's Other Actions. The CRM filters, searches, sorts and
  // counts. The list opens on the active accounts (a starting view).
  function listFilters() {
    var f = (state.session && state.session.listFilters) || {};
    return [
      // Active or Inactive is a Yes or No question in other words, which the
      // server reads as one true-or-false field: it keeps one value (#139).
      { key: "status", label: "Status", kind: "one", why: "yes-no", options: f.statuses || [],
        start: f.startStatus || undefined, param: "status" },
      { key: "type", label: "Type", kind: "several", options: f.types || [], param: "type" },
      // Who has accepted the terms (#177), while the page at sign-in is on.
      { key: "terms", label: "Terms accepted", kind: "one", why: "yes-no", options: f.terms || [],
        param: "terms", when: function () { return !!f.terms; } },
    ];
  }
  function listActions() {
    return [
      // Phase 4 (§ 6.4): standing problems with the accounts, on a page of its own.
      { label: "Account health", run: function () { location.href = "/users/health.html"; } },
      // Phase 3a (U6): each person's login and its Contact, on a page of its own.
      { label: "Logins and their Contacts", run: function () { location.href = "/users/contact-links.html"; } },
    ];
  }
  function listQuery(offset) {
    var on = grid.bar.params(), qs = new URLSearchParams();
    qs.set("q", grid.bar.view().search);
    qs.set("filter", "");                      // the older one-list filter is not used
    if (on.status) qs.set("status", on.status);
    if (on.terms) qs.set("terms", on.terms);
    [].concat(on.type || []).forEach(function (t) { qs.append("type", t); });
    qs.set("offset", String(offset)); qs.set("limit", String(BATCH));
    qs.set("sort", state.sort);
    return "/users?" + qs.toString();
  }
  function setupList() {
    if (grid) return grid.bar.ready;
    grid = CBMGrid.enhance($("grid"), {
      key: "users.list",
      sort: [{ col: "name", dir: "asc" }],
      onSort: function (keys) {
        state.sort = (keys || []).slice(0, 1).map(function (k) { return k.col + ":" + k.dir; }).join(",");
        loadList();
      },
      toolbar: {
        host: $("listBar"), noun: "account|accounts", server: true, filters: listFilters(),
        search: { placeholder: "Search name, user name, email, title or type" },
        menu: { label: "Other Actions", id: "listOtherBtn", items: listActions },
        empty: "No user accounts yet.",
        onChange: function () { loadList(); },
      },
    });
    scroller = CBMGridBar.scrollLoad($("grid"), loadMoreAccounts);
    return grid.bar.ready.then(function () {
      state.sort = grid.keys().slice(0, 1).map(function (k) { return k.col + ":" + k.dir; }).join(",");
    });
  }

  function accountRow(r, columns) {
    var tr = el("tr", "ua__row");
    tr.tabIndex = 0;
    columns.forEach(function (c) {
      var td = el("td", null, cellText(r[c.key]));
      if (c.link) { td.className = "ua__link"; }
      tr.appendChild(td);
    });
    tr.addEventListener("click", function () { openUser(r.id); });
    tr.addEventListener("keydown", function (e) { if (e.key === "Enter") openUser(r.id); });
    return tr;
  }
  function listDrawn() {
    grid.bar.drawn({ shown: state.total, total: typeof state.allTotal === "number" ? Math.max(state.allTotal, state.total) : null,
                     tbody: $("gridBody") });
  }

  function drawList(data) {
    state.data = data; state.rows = data.rows; state.total = data.total; state.allTotal = data.allTotal;
    var head = $("gridHead"), body = $("gridBody");
    body.innerHTML = "";
    if (!head.children.length) {
      data.columns.forEach(function (c) {
        var th = el("th", null, c.label);
        th.dataset.col = c.key;
        if (!c.sortable) { th.dataset.sortable = "false"; th.title = "The CRM cannot sort by this column."; }
        head.appendChild(th);
      });
    }
    data.rows.forEach(function (r) { body.appendChild(accountRow(r, data.columns)); });
    grid.refresh();
    listDrawn();
    scroller.reset();
  }

  // A new read (a search, a filter, a sort): the first batch, from the top.
  function loadList() {
    var req = Promise.resolve(setupList()).then(function () {
      var seq = ++loadSeq;
      return api(listQuery(0)).then(function (data) { if (seq === loadSeq) drawList(data); });
    }).catch(failed);
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("grid").parentElement, req);
    return req;
  }
  // Further accounts as the member nears the end of the list (UI-22).
  async function loadMoreAccounts() {
    if (!state.data || !state.rows.length || state.rows.length >= state.total) return false;
    var seq = loadSeq;
    try {
      var data = await api(listQuery(state.rows.length));
      if (seq !== loadSeq) return false;
      var more = data.rows || [], body = $("gridBody");
      state.rows = state.rows.concat(more);
      if (typeof data.total === "number") state.total = data.total;
      more.forEach(function (r) { body.appendChild(accountRow(r, state.data.columns)); });
      grid.refresh();
      listDrawn();
      return more.length > 0 && state.rows.length < state.total;
    } catch (err) { failed(err); return false; }
  }

  // --- one account ----------------------------------------------------------------------

  function valueNode(f) {
    var box = el("div", "ua__v");
    var v = f.value;
    if (f.kind === "emails" || f.kind === "phones") {
      if (!v || !v.length) { box.textContent = "—"; return box; }
      v.forEach(function (x) {
        var line = el("div", null, x.value + (x.type ? " (" + x.type + ")" : ""));
        if (x.primary && v.length > 1) line.appendChild(el("span", "ua__chip", "Primary"));
        if (x.optOut) line.appendChild(el("span", "ua__chip ua__chip--warn", "Opted out"));
        if (x.invalid) line.appendChild(el("span", "ua__chip ua__chip--warn", "Invalid"));
        box.appendChild(line);
      });
    } else if (f.kind === "teams") {
      if (!v || !v.length) { box.textContent = "No team"; box.classList.add("ua__warn"); return box; }
      v.forEach(function (t) {
        box.appendChild(el("div", null, t.name + (t.position ? " — position: " + t.position : "")));
      });
    } else if (f.kind === "list") {
      box.textContent = v && v.length ? v.map(function (x) { return x.name; }).join(", ") : "—";
    } else if (f.kind === "link") {
      if (v && v.url && v.id) {
        // Opens the record page in the same named tab the Directories use,
        // so a second click reuses it.
        var a = el("a", "ua__reclink", v.name || "Open the record");
        a.href = v.url; a.rel = "noopener";
        a.target = (v.url.indexOf("/contacts/") >= 0 ? "cbm-contact-" : "cbm-company-") + v.id;
        box.appendChild(a);
      } else {
        box.textContent = (v && v.name) || "—";
      }
    } else if (f.kind === "bool") {
      box.textContent = v ? "Yes" : "No";
    } else if (f.kind === "parts") {
      box.textContent = v.parts.map(function (p) {
        return p.date ? (window.CBMFormat ? CBMFormat.date(p.date) : new Date(p.date + "T12:00:00").toLocaleDateString()) : p;
      }).join("");
      if (v.tone) box.classList.add("ua__warn");
    } else if (f.kind === "datetime") {
      box.textContent = when(v) + (f.by ? " by " + f.by : "");
    } else {
      box.textContent = cellText(v);
    }
    return box;
  }

  function drawUser(u) {
    state.user = u;
    $("uName").textContent = u.name || u.userName;
    $("uType").textContent = u.typeWords;
    $("uActive").textContent = u.isActive ? "Active" : "Inactive";
    $("uActive").className = "ua__chip" + (u.isActive ? "" : " ua__chip--warn");
    $("uUserName").textContent = "User name: " + u.userName;
    var box = $("tab-details"); box.innerHTML = "";
    u.sections.forEach(function (s) {
      var sec = el("section", "ua__section");
      sec.appendChild(el("h3", null, s.title));
      var dl = el("div", "ua__fields");
      s.fields.forEach(function (f) {
        var row = el("div", "ua__field");
        row.appendChild(el("div", "ua__k", f.label));
        row.appendChild(valueNode(f));
        dl.appendChild(row);
      });
      sec.appendChild(dl);
      box.appendChild(sec);
    });
  }

  // --- what the account may do ----------------------------------------------------------

  function accessIndex(a) {
    var idx = {};
    (a && a.scopes || []).forEach(function (s) {
      idx[s.scope] = { label: s.label, words: s.actions.map(function (x) { return x.words; }).join(" · ") };
    });
    return idx;
  }

  // A table of record types under the shared toolbar (UI-31): no filter, so
  // the toolbar is the count, the search and Options. Every row is in the
  // browser, so the search and the sort work there.
  function tableWithBar(table, key, rows, textOf, rowFor) {
    var body = table.tBodies[0];
    var g = CBMGrid.enhance(table, { key: key,
      toolbar: { noun: "record type|record types", text: textOf, onChange: draw } });
    function draw() {
      var shown = rows.filter(function (r) { return g.bar.test(r); });
      body.innerHTML = "";
      shown.forEach(function (r) { body.appendChild(rowFor(r)); });
      g.refresh();
      g.bar.drawn({ shown: shown.length, total: rows.length, tbody: body });
    }
    draw();
  }

  function drawAccess() {
    var box = $("accessBox"); box.innerHTML = "";
    var a = state.accessMain, b = state.accessCmp;
    if (!a) return;
    box.appendChild(el("p", "ua__summary", a.summary));
    if (b) box.appendChild(el("p", "ua__summary", "Compared with " + b.name + ": " + b.summary));
    if (a.administrator && !b) return;

    if (b) {
      var ia = accessIndex(a), ib = accessIndex(b);
      var scopes = Object.keys(ia).concat(Object.keys(ib).filter(function (k) { return !ia[k]; }));
      scopes.sort(function (x, y) { return ((ia[x] || ib[x]).label).localeCompare((ia[y] || ib[y]).label); });
      var t = el("table", "ua__grid ua__cmp");
      var hr = el("tr");
      ["Record type", a.name, b.name].forEach(function (h) { hr.appendChild(el("th", null, h)); });
      t.appendChild(el("thead")).appendChild(hr);
      t.appendChild(el("tbody"));
      var adminA = a.administrator ? "Everything (administrator)" : "No access";
      var adminB = b.administrator ? "Everything (administrator)" : "No access";
      var pairs = scopes.map(function (k) {
        return { label: (ia[k] || ib[k]).label, a: ia[k] ? ia[k].words : adminA, b: ib[k] ? ib[k].words : adminB };
      });
      box.appendChild(el("p", "ua__hint", "Rows where the two accounts differ are highlighted."));
      box.appendChild(t);
      tableWithBar(t, "users.compare", pairs, function (r) { return r.label + " " + r.a + " " + r.b; }, function (r) {
        var tr = el("tr", r.a === r.b ? null : "ua__diff");
        tr.appendChild(el("td", null, r.label));
        tr.appendChild(el("td", null, r.a));
        tr.appendChild(el("td", null, r.b));
        return tr;
      });
      return;
    }

    var t2 = el("table", "ua__grid");
    var h2 = el("tr");
    ["Record type", "What it may do", "Granted by"].forEach(function (h) { h2.appendChild(el("th", null, h)); });
    t2.appendChild(el("thead")).appendChild(h2);
    t2.appendChild(el("tbody"));
    box.appendChild(t2);
    tableWithBar(t2, "users.access", a.scopes, function (s) {
      return s.label + " " + s.actions.map(function (x) { return x.words + " " + (x.from || []).join(" "); }).join(" ");
    }, function (s) {
      var tr = el("tr");
      tr.appendChild(el("td", null, s.label));
      var w = el("td"), g = el("td");
      s.actions.forEach(function (x) {
        w.appendChild(el("div", null, x.words));
        g.appendChild(el("div", null, x.from && x.from.length ? x.from.join("; ") : "—"));
      });
      tr.appendChild(w); tr.appendChild(g);
      return tr;
    });

    if (a.noAccess && a.noAccess.length) {
      box.appendChild(el("h3", null, "No access"));
      box.appendChild(el("p", null, a.noAccess.join(", ")));
    }
    if (a.permissions && a.permissions.length) {
      box.appendChild(el("h3", null, "Other permissions"));
      var ul = el("ul", "ua__perms");
      a.permissions.forEach(function (p) {
        ul.appendChild(el("li", null, p.label + ": " + p.words
          + (p.from && p.from.length ? " — from " + p.from.join("; ") : "")));
      });
      box.appendChild(ul);
    }
  }

  function loadAccess() {
    var box = $("accessBox");
    var req = api("/users/" + state.user.id + "/access").then(function (a) {
      state.accessMain = a; drawAccess();
    }).catch(function (err) { box.textContent = err.message; });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(box, req);
  }

  function searchCompare() {
    var q = $("cmpQ").value.trim(), list = $("cmpList");
    list.innerHTML = "";
    if (q.length < 2) return;
    api("/users?filter=&q=" + encodeURIComponent(q)).then(function (d) {
      list.innerHTML = "";
      d.rows.filter(function (r) { return r.id !== state.user.id; }).slice(0, 8).forEach(function (r) {
        var b = el("button", "cbm-button cbm-button--secondary ua__sm", cellText(r.name) + " (" + cellText(r.userName) + ")");
        b.type = "button";
        b.addEventListener("click", function () {
          list.innerHTML = ""; $("cmpQ").value = "";
          var req = api("/users/" + r.id + "/access").then(function (x) {
            state.accessCmp = x; drawAccess();
          }).catch(function (err) { list.textContent = err.message; });
          if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("accessBox"), req);
        });
        list.appendChild(b);
      });
      if (!list.children.length) list.textContent = "No other account matches.";
    }).catch(function (err) { list.textContent = err.message; });
  }

  // --- the person -----------------------------------------------------------------------

  function line(parent, label, node) {
    var row = el("div", "ua__field");
    row.appendChild(el("div", "ua__k", label));
    var v = el("div", "ua__v");
    if (typeof node === "string") v.textContent = node; else v.appendChild(node);
    row.appendChild(v);
    parent.appendChild(row);
  }

  function link(text, href) {
    var a = el("a", null, text); a.href = href; a.target = "_blank"; a.rel = "noopener";
    return a;
  }

  function drawPerson(p) {
    var box = $("personBox"); box.innerHTML = "";
    var sec = el("section", "ua__section");
    sec.appendChild(el("h3", null, "Who this account belongs to"));
    var f = el("div", "ua__fields");
    line(f, "Own Contact", p.contact ? link(p.contact.name || "Open the Contact", p.contact.url)
                                     : "No Contact is linked to this login.");
    if (p.mentorProfiles === null) {
      line(f, "Mentor profile", p.mentorError || "Could not be read.");
    } else if (!p.mentorProfiles.length) {
      line(f, "Mentor profile", "None. This login is on no mentor profile.");
    } else {
      var mp = el("div");
      p.mentorProfiles.forEach(function (m) {
        var d = el("div");
        d.appendChild(m.url ? link(m.name, m.url) : el("span", null, m.name));
        d.appendChild(document.createTextNode(" — " + (m.mentorStatus || "no status")
          + ", CBM email " + (m.cbmEmail || "blank")));
        if (!m.matchesLogin) d.appendChild(el("span", "ua__chip ua__chip--warn", "Differs from the login"));
        mp.appendChild(d);
      });
      line(f, "Mentor profile", mp);
    }
    line(f, "Google Workspace mailbox", p.mailbox.words);
    if (p.faults === null) {
      line(f, "Login faults", "The daily login check is not switched on here.");
    } else if (!p.faults.length) {
      line(f, "Login faults", "None open.");
    } else {
      var fl = el("div");
      p.faults.forEach(function (x) {
        fl.appendChild(el("div", "ua__warn", x.summary + (x.acknowledged ? " (acknowledged)" : "")
          + " — first seen " + when(x.firstSeen)));
      });
      line(f, "Login faults", fl);
    }
    line(f, "Drive folders", "Not shown yet: Drive access is not recorded per person (plan § 6.1).");
    sec.appendChild(f);
    box.appendChild(sec);
    if (p.notes && p.notes.length) {
      var n = el("section", "ua__section ua__notes");
      n.appendChild(el("h3", null, "Worth a look"));
      p.notes.forEach(function (t) { n.appendChild(el("p", null, t)); });
      box.appendChild(n);
    }
  }

  function loadPerson() {
    var box = $("personBox");
    var req = api("/users/" + state.user.id + "/person").then(drawPerson)
      .catch(function (err) { box.textContent = err.message; });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(box, req);
  }

  // --- Other actions and Preferences (phase 3, actions.js) ----------------------------

  var actionsCtx = {
    refresh: function () {
      if (!state.user) return;
      api("/users/" + encodeURIComponent(state.user.id)).then(function (u) {
        drawUser(u); state.data = null;
        loaded.access = false; loaded.person = false;
        $("accessBox").innerHTML = ""; $("personBox").innerHTML = "";
      }).catch(failed);
    },
    changed: function (detail) {
      drawUser(detail); state.data = null;
      loaded.access = false; loaded.person = false;
      $("accessBox").innerHTML = ""; $("personBox").innerHTML = "";
    },
    deleted: function (message) {
      state.data = {};  // a placeholder, so showList does not load too
      showList();
      loadList().then(function () { if (message && window.CBMDropMenu) CBMDropMenu.tell("Account deleted", message); });
    },
  };

  // --- navigation -----------------------------------------------------------------------

  var loaded = {};

  function showTab(name) {
    UAActions.wireMenu($("otherBtn"), $("otherMenu"), function () { return state.user && state.user.id; }, actionsCtx);
    document.querySelectorAll(".ua__tab").forEach(function (b) {
      b.classList.toggle("is-active", b.dataset.tab === name);
    });
    ["details", "access", "person", "prefs"].forEach(function (t) { $("tab-" + t).hidden = t !== name; });
    if (name === "access" && !loaded.access) { loaded.access = true; loadAccess(); }
    if (name === "person" && !loaded.person) { loaded.person = true; loadPerson(); }
    if (name === "prefs" && !loaded.prefs) { loaded.prefs = true; UAActions.loadPrefs($("tab-prefs"), state.user.id); }
  }

  function openUser(id, noPush) {
    $("savedNote").hidden = true; $("editView").hidden = true;
    if (!noPush) history.pushState({ user: id }, "", "?user=" + encodeURIComponent(id));
    loaded = {}; state.accessMain = null; state.accessCmp = null;
    $("accessBox").innerHTML = ""; $("personBox").innerHTML = "";
    $("tab-prefs").innerHTML = "";
    $("listView").hidden = true; $("userView").hidden = false;
    showTab("details");
    var req = api("/users/" + encodeURIComponent(id)).then(drawUser).catch(failed);
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("tab-details"), req);
  }

  function showList(noPush) {
    if (!noPush) history.pushState({}, "", location.pathname);
    $("userView").hidden = true; $("listView").hidden = false;
    if (!state.data) loadList();
  }

  function route() {
    var id = new URLSearchParams(location.search).get("user");
    if (id) openUser(id, true); else showList(true);
  }

  async function start() {
    try {
      var s = await api("/session");
      state.session = s;
      $("whoName").textContent = s.name || s.userName;
    } catch (err) { failed(err); return; }
    $("backBtn").addEventListener("click", function () { showList(); });
    $("editBtn").addEventListener("click", function () {
      if (!state.user) return;
      $("userView").hidden = true;
      UAEdit.open(state.user, function (id, saved) {
        $("userView").hidden = false;
        if (saved) {
          drawUser(saved.detail); loaded = {}; state.data = null;
          var n = $("savedNote");
          n.textContent = saved.changed.length ? "Saved: " + saved.changed.join(", ") + "." : "Saved; nothing had changed.";
          n.hidden = false;
          showTab("details");
        }
      });
    });
    document.querySelectorAll(".ua__tab").forEach(function (b) {
      b.addEventListener("click", function () { showTab(b.dataset.tab); });
    });
    $("cmpQ").addEventListener("input", function () {
      clearTimeout(searchTimer); searchTimer = setTimeout(searchCompare, 300);
    });
    $("cmpClear").addEventListener("click", function () {
      if (!state.accessCmp) { $("cmpList").textContent = "No second account is being compared."; return; }
      state.accessCmp = null; drawAccess();
    });
    $("logoutBtn").addEventListener("click", async function () {
      try { await fetch(API + "/logout", { method: "POST", credentials: "same-origin" }); } catch (e) {}
      location.href = "/";
    });
    window.addEventListener("popstate", route);
    route();
  }

  start();
})();
