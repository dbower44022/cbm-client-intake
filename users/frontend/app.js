/* User Administration (prds/user-administration-plan.md). The list of
 * CRM user accounts, one account's fields in the CRM's own
 * sections, what the account may do in words (with a second account to
 * compare), and the person behind it. CRM administrators only (ruling U1);
 * a refusal is shown in words. */
(function () {
  "use strict";

  var API = "/users/api";
  var state = { q: "", filter: "active", page: 1, sort: "", data: null, user: null,
                accessMain: null, accessCmp: null };
  var grid = null;
  var searchTimer = null;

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

  // --- the list -------------------------------------------------------------------------

  function drawFilters(filters) {
    var sel = $("filter");
    if (sel.options.length) return;
    sel.appendChild(new Option("All accounts", ""));
    filters.forEach(function (f) { sel.appendChild(new Option(f.label, f.key)); });
    sel.value = state.filter;
  }

  function drawList(data) {
    state.data = data;
    drawFilters(data.filters || []);
    var head = $("gridHead"), body = $("gridBody");
    head.innerHTML = ""; body.innerHTML = "";
    data.columns.forEach(function (c) {
      var th = el("th", null, c.label);
      th.dataset.col = c.key;
      if (!c.sortable) { th.dataset.sortable = "false"; th.title = "The CRM cannot sort by this column."; }
      head.appendChild(th);
    });
    data.rows.forEach(function (r) {
      var tr = el("tr", "ua__row");
      tr.tabIndex = 0;
      data.columns.forEach(function (c) {
        var td = el("td", null, cellText(r[c.key]));
        if (c.link) { td.className = "ua__link"; }
        tr.appendChild(td);
      });
      tr.addEventListener("click", function () { openUser(r.id); });
      tr.addEventListener("keydown", function (e) { if (e.key === "Enter") openUser(r.id); });
      body.appendChild(tr);
    });
    if (!data.rows.length) {
      var tr = el("tr"); var td = el("td", "ua__empty", "No user account matches.");
      td.colSpan = data.columns.length || 1; tr.appendChild(td); body.appendChild(tr);
    }
    $("count").textContent = data.total + (data.total === 1 ? " account" : " accounts");
    var pages = Math.max(1, Math.ceil(data.total / data.pageSize));
    $("pageText").textContent = "Page " + data.page + " of " + pages;
    if (!grid && window.CBMGrid) {
      grid = CBMGrid.enhance($("grid"), {
        key: "users.list",
        onSort: function (keys) {
          state.sort = (keys || []).slice(0, 1).map(function (k) { return k.col + ":" + k.dir; }).join(",");
          state.page = 1; loadList();
        },
      });
    } else if (grid) { grid.refresh(); }
  }

  function loadList() {
    var qs = "?q=" + encodeURIComponent(state.q) + "&filter=" + encodeURIComponent(state.filter)
      + "&page=" + state.page + "&sort=" + encodeURIComponent(state.sort);
    var req = api("/users" + qs).then(drawList).catch(failed);
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("grid").parentElement, req);
    return req;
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
      var tb = el("tbody");
      var adminA = a.administrator ? "Everything (administrator)" : "No access";
      var adminB = b.administrator ? "Everything (administrator)" : "No access";
      scopes.forEach(function (k) {
        var wa = ia[k] ? ia[k].words : adminA, wb = ib[k] ? ib[k].words : adminB;
        var tr = el("tr", wa === wb ? null : "ua__diff");
        tr.appendChild(el("td", null, (ia[k] || ib[k]).label));
        tr.appendChild(el("td", null, wa));
        tr.appendChild(el("td", null, wb));
        tb.appendChild(tr);
      });
      t.appendChild(tb);
      box.appendChild(el("p", "ua__hint", "Rows where the two accounts differ are highlighted."));
      box.appendChild(t);
      if (window.CBMGrid) CBMGrid.enhance(t, { key: "users.compare" });
      return;
    }

    var t2 = el("table", "ua__grid");
    var h2 = el("tr");
    ["Record type", "What it may do", "Granted by"].forEach(function (h) { h2.appendChild(el("th", null, h)); });
    t2.appendChild(el("thead")).appendChild(h2);
    var b2 = el("tbody");
    a.scopes.forEach(function (s) {
      var tr = el("tr");
      tr.appendChild(el("td", null, s.label));
      var w = el("td"), g = el("td");
      s.actions.forEach(function (x) {
        w.appendChild(el("div", null, x.words));
        g.appendChild(el("div", null, x.from && x.from.length ? x.from.join("; ") : "—"));
      });
      tr.appendChild(w); tr.appendChild(g);
      b2.appendChild(tr);
    });
    t2.appendChild(b2);
    box.appendChild(t2);
    if (window.CBMGrid) CBMGrid.enhance(t2, { key: "users.access" });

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
      loadList().then(function () { $("count").textContent = message; });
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
      $("whoName").textContent = s.name || s.userName;
    } catch (err) { failed(err); return; }
    $("filter").addEventListener("change", function () { state.filter = this.value; state.page = 1; loadList(); });
    $("q").addEventListener("input", function () {
      clearTimeout(searchTimer);
      var v = this.value;
      searchTimer = setTimeout(function () { state.q = v; state.page = 1; loadList(); }, 300);
    });
    $("prevBtn").addEventListener("click", function () {
      if (state.page <= 1) { $("count").textContent = "This is the first page."; return; }
      state.page -= 1; loadList();
    });
    $("nextBtn").addEventListener("click", function () {
      if (!state.data || !state.data.hasMore) { $("count").textContent = "This is the last page."; return; }
      state.page += 1; loadList();
    });
    $("backBtn").addEventListener("click", function () { showList(); });
    $("listOtherBtn").addEventListener("click", function (ev) {
      ev.stopPropagation();
      var open = $("listOtherMenu").hidden;
      $("listOtherMenu").hidden = !open;
      $("listOtherBtn").setAttribute("aria-expanded", open ? "true" : "false");
    });
    // Phase 3a (U6): each person's login and its Contact, on a page of its own.
    // Phase 4 (§ 6.4): standing problems with the accounts, on a page of its own.
    $("healthItem").addEventListener("click", function () {
      location.href = "/users/health.html";
    });
    $("contactLinksItem").addEventListener("click", function () {
      location.href = "/users/contact-links.html";
    });
    $("newBtn").addEventListener("click", function () {
      $("listView").hidden = true;
      UAEdit.open(null, function (id) { if (id) { state.data = null; openUser(id); } else { showList(true); } });
    });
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
