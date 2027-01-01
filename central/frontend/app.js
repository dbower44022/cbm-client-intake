/* Central services (prds/central-services-plan.md, phases 1 to 4).
 *
 * A person arrives from their own chapter's home page (the hand-off, phase 2).
 * The support team, the committee and administrators see four tabs: Reports
 * and Review (phase 4, in reports.js: the report grid, a report's page and
 * the committee's review, every report in full for the support team and the
 * committee, CS11), Chapters and People (administrators only; a click by
 * anyone else says so, UI-36). Everyone else sees the member's page. The role
 * a person holds is shown on the page, under the shared header (UI-30).
 *
 * Two views on one page. The chapters, in the shared grid: a click chooses a
 * row, a double-click or the name opens it; Add a chapter, View chapter and
 * Other Actions ▾ on the right. Every grid here has the one shared toolbar
 * (UI-31, /shared/gridbar.js): this file declares each grid's actions and
 * menu and writes no count, search or drop-down of its own. One chapter,
 * opened at ?chapter=<id>: its
 * record, with Edit and Other Actions ▾ (Issue an enrollment code, Revoke the
 * token, Suspend, Restore, Mark as left).
 *
 * Every action opens a pop-up; a refusal is shown in the pop-up's foot, in the
 * server's words. Buttons are never disabled or hidden (UI-8). A refusal or an
 * ended sign-in is shown in words, never as a blank page (UI-29). */
(function () {
  "use strict";

  var API = "/central/api";
  var REFRESH_MS = 30000;
  var STATUS_TONE = { active: "green", enrolling: "amber", suspended: "red", left: "navy" };
  var STATUS_RANK = { active: 0, enrolling: 1, suspended: 2, left: 3 };
  var RELATION_WORDS = { same: "the same as the central system's",
    behind: "older than the central system's; it is still served",
    ahead: "newer than the central system's; it is served, and its new fields wait for the central system",
    unserved: "one the central system does not serve" };

  var me = null;
  var data = null;
  var people = null;
  var peopleGrid = null;
  var selectedPerson = null;
  var view = "chapters";
  var selectedId = null;
  var chapterId = null;
  var grid = null;

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  async function api(path, opts) {
    opts = opts || {};
    opts.credentials = "same-origin";
    if (opts.body && typeof opts.body !== "string") {
      opts.body = JSON.stringify(opts.body);
      opts.headers = { "Content-Type": "application/json" };
    }
    var resp = await fetch(API + path, opts);
    var body = null;
    try { body = await resp.json(); } catch (e) {}
    if (!resp.ok) {
      var err = new Error((body && typeof body.detail === "string" && body.detail)
        || ("The central system answered with an error (" + resp.status + "). Try again in a few minutes."));
      err.status = resp.status;
      err.body = body;
      throw err;
    }
    return body;
  }

  /* A 401 here is an ended or missing central sign-in: the way back is the
   * chapter's own home page, so the words say so (phase 2). */
  function showLogin(text) {
    showMessage(text || "Your central services sign-in has ended. Open Central services again from your chapter's application.");
  }
  function showMessage(text) {
    $("pageView").hidden = true; $("memberView").hidden = true;
    $("msgText").textContent = text; $("msgView").hidden = false;
  }
  function failed(e, m) {
    if (e.status === 401) return showLogin(e.message);
    if (m) m.say(e.message); else message("Not done", e.message);
  }

  function localTime(stamp) {
    if (!stamp) return "";
    var d = new Date(stamp);
    if (isNaN(d)) return String(stamp);
    return d.toLocaleString(undefined, { month: "short", day: "numeric", year: "numeric",
      hour: "numeric", minute: "2-digit" });
  }
  function ago(stamp) {
    if (!stamp) return "Never";
    var d = new Date(stamp);
    var mins = Math.round((Date.now() - d.getTime()) / 60000);
    if (mins < 1) return localTime(stamp) + " (less than a minute ago)";
    if (mins < 120) return localTime(stamp) + " (" + mins + " min ago)";
    return localTime(stamp);
  }
  function statusWord(c) {
    return el("span", "cs__status cs__status--" + (STATUS_TONE[c.status] || "navy"), c.statusWords);
  }

  /* A pop-up window for every action (UI-10, UI-18): title, body, the
   * message line, buttons at the foot with Cancel or Close rightmost. No
   * corner x; Escape does what Cancel does. */
  function modal(title, compact) {
    var dlg = el("dialog", "cs__dlg" + (compact ? " cs__dlg--compact" : ""));
    dlg.appendChild(el("h2", "cs__dlg-title", title));
    var body = el("div", "cs__dlg-body"); dlg.appendChild(body);
    var err = el("p", "cs__dlg-err"); err.setAttribute("role", "alert"); err.setAttribute("data-cbm-inline", "");
    err.hidden = true;
    var foot = el("div", "cs__dlg-foot");
    dlg.appendChild(err); dlg.appendChild(foot);
    function close() { if (dlg.open) dlg.close(); dlg.remove(); }
    dlg.addEventListener("close", function () { dlg.remove(); });
    document.body.appendChild(dlg);
    return { dlg: dlg, body: body, foot: foot, close: close,
      say: function (text) { err.textContent = text || ""; err.hidden = !text; },
      button: function (label, kind, fn) {
        var cls = kind === "main" ? "cbm-button" : kind === "close" ? "cbm-button cbm-button--secondary cs__closebtn"
          : "cbm-button cbm-button--secondary";
        var b = el("button", cls, label); b.type = "button";
        b.addEventListener("click", fn); foot.appendChild(b); return b;
      },
      show: function () { dlg.showModal(); var f = body.querySelector("input"); if (f) f.focus(); } };
  }
  function message(title, text) {
    var m = modal(title, true);
    m.body.appendChild(el("p", null, text));
    m.button("Close", "close", m.close);
    m.show();
  }
  function confirmAction(title, text, label, run) {
    var m = modal(title, true);
    m.body.appendChild(el("p", null, text));
    m.button(label, "main", async function (ev) {
      m.say("");
      try { await run(m, ev.currentTarget); } catch (e) { failed(e, m); }
    });
    m.button("Cancel", "close", m.close);
    m.show();
  }
  function field(parent, labelText, control, help, required) {
    var l = el("label", "cs__f");
    var t = el("span", "cs__flabel", labelText);
    if (required) t.appendChild(el("small", "cs__req", " Required"));
    l.appendChild(t); l.appendChild(control);
    if (help) l.appendChild(el("small", "cs__fhelp", help));
    parent.appendChild(l);
    return control;
  }
  function input(value, size) {
    var i = el("input"); i.type = "text"; i.value = value || ""; if (size) i.size = size; return i;
  }

  // --- menus -------------------------------------------------------------------------

  function closeMenus() {
    document.querySelectorAll(".cs__menu").forEach(function (m) { m.hidden = true; });
    document.querySelectorAll("[aria-haspopup=menu]").forEach(function (b) { b.setAttribute("aria-expanded", "false"); });
  }
  function fillMenu(ul, items) {
    ul.innerHTML = "";
    items.forEach(function (it) {
      var li = el("li"); li.setAttribute("role", "none");
      var b = el("button", null, it.label); b.type = "button"; b.setAttribute("role", "menuitem");
      b.addEventListener("click", function () { closeMenus(); it.run(); });
      li.appendChild(b); ul.appendChild(li);
    });
  }
  function wireMenu(btn, ul, items) {
    btn.addEventListener("click", function (ev) {
      ev.stopPropagation();
      var open = ul.hidden;
      closeMenus();
      if (open) {
        fillMenu(ul, items()); ul.hidden = false; btn.setAttribute("aria-expanded", "true");
        var first = ul.querySelector("button"); if (first) first.focus();
      }
    });
  }
  document.addEventListener("click", closeMenus);
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") closeMenus(); });

  function chapterItems(pick) {
    return [
      { label: "Issue an enrollment code", run: function () { var c = pick(); if (c) askCode(c); } },
      { label: "Revoke the token", run: function () { var c = pick(); if (c) askRevoke(c); } },
      { label: "Suspend", run: function () { var c = pick(); if (c) askSuspend(c); } },
      { label: "Restore", run: function () { var c = pick(); if (c) askRestore(c); } },
      { label: "Mark as left", run: function () { var c = pick(); if (c) askLeft(c); } },
    ];
  }
  function chapters() { return (data && data.chapters) || []; }
  function find(id) { return chapters().filter(function (c) { return c.id === id; })[0] || null; }
  function chosen() {
    var c = selectedId && find(selectedId);
    if (!c) message("Choose a chapter", "Choose a chapter in the list first: click its row.");
    return c;
  }
  function current() { return find(chapterId); }

  // --- loading and navigation ---------------------------------------------------------

  async function load() {
    data = await api("/chapters");
    draw();
  }
  function reload() {
    return load().catch(function (e) {
      if (e.status === 401) return showLogin(e.message);
      if (e.status === 403) return showMessage(e.message);
      message("The chapters could not load", e.message);
    });
  }

  function openChapter(id, noPush) {
    chapterId = id; selectedId = id;
    if (!noPush) history.pushState({}, "", location.pathname + "?chapter=" + encodeURIComponent(id));
    draw(); window.scrollTo(0, 0);
  }
  function showList(noPush) {
    chapterId = null;
    if (!noPush) history.pushState({}, "", location.pathname);
    draw();
  }
  window.addEventListener("popstate", function () {
    var q = new URLSearchParams(location.search);
    if (q.get("view") === "courses") return showView("courses", true);
    if (q.get("view") === "resources") return showView("resources", true);
    if (q.get("view") === "templates") return showView("templates", true);
    if (q.get("view") === "people") return showView("people", true);
    if (q.get("view") === "history") return showView("history", true);
    if (q.get("report") || q.get("view") === "reports" || q.get("view") === "review") {
      if (!me || !staff()) return;
      view = q.get("view") === "review" ? "review" : "reports";
      // reports.js hides the older views; Back from one of these leaves them to us.
      [["templatesView", "tabTemplates"], ["resourcesView", "tabResources"], ["coursesView", "tabCourses"], ["historyView", "tabHistory"]].forEach(function (x) {
        $(x[0]).hidden = true; $(x[1]).setAttribute("aria-selected", "false");
      });
      return CS.reports.fromAddress();
    }
    view = "chapters";
    var id = q.get("chapter");
    if (id) openChapter(id, true); else showList(true);
  });

  function draw() {
    if (!data || view !== "chapters") return;
    $("tabChapters").setAttribute("aria-selected", "true");
    $("tabPeople").setAttribute("aria-selected", "false");
    $("tabReports").setAttribute("aria-selected", "false");
    $("tabReview").setAttribute("aria-selected", "false");
    $("peopleView").hidden = true;
    $("reportsView").hidden = true;
    $("reportView").hidden = true;
    $("reviewView").hidden = true;
    $("coursesView").hidden = true;
    $("tabCourses").setAttribute("aria-selected", "false");
    $("resourcesView").hidden = true;
    $("tabResources").setAttribute("aria-selected", "false");
    $("templatesView").hidden = true;
    $("tabTemplates").setAttribute("aria-selected", "false");
    if (chapterId && !find(chapterId)) {
      chapterId = null; history.replaceState({}, "", location.pathname);
      message("Chapter not found", "This chapter does not exist or you do not have access to it.");
    }
    $("listView").hidden = !!chapterId;
    $("chapterView").hidden = !chapterId;
    if (chapterId) drawChapter(); else drawList();
    document.title = (chapterId ? current().name + " · " : "") + "Central services";
  }

  // --- the chapters grid (UI-31: the shared toolbar, no filter) -----------------------

  function cell(tr, content, sort) {
    var td = el("td");
    if (content instanceof Node) td.appendChild(content); else td.textContent = content == null ? "" : content;
    if (sort != null) td.dataset.sort = sort;
    tr.appendChild(td);
    return td;
  }

  function drawList() {
    var rows = chapters();
    var body = $("gridBody"); body.innerHTML = "";
    rows.forEach(function (c) {
      var tr = el("tr"); tr.dataset.id = c.id;
      if (c.id === selectedId) tr.classList.add("is-selected");
      var a = el("a", "cs__name", c.name); a.href = "?chapter=" + encodeURIComponent(c.id);
      a.addEventListener("click", function (ev) { ev.preventDefault(); openChapter(c.id); });
      cell(tr, a, c.name.toLowerCase());
      cell(tr, c.abbreviation);
      cell(tr, statusWord(c), STATUS_RANK[c.status]);
      cell(tr, c.lastVersion || "Not reported");
      cell(tr, c.lastReleaseTag || (c.lastVersion ? "Not a release" : "Not reported"));
      cell(tr, ago(c.lastHeardAt), c.lastHeardAt || "");
      cell(tr, c.appUrl || "Not set");
      cell(tr, c.enrollmentWords);
      tr.addEventListener("click", function () { choose(c.id); });
      tr.addEventListener("dblclick", function () { openChapter(c.id); });
      body.appendChild(tr);
    });
    if (!window.CBMGrid) return;
    // A handful of rows: the count, the page's buttons and Other Actions,
    // which the shared toolbar draws with the grid's own choices at its foot
    // (GS10). No search: the list is never long.
    if (!grid) grid = CBMGrid.enhance($("grid"), { key: "central.chapters", toolbar: {
      host: $("chaptersBar"), noun: "chapter|chapters", search: false, actions: $("chaptersActions"),
      menu: { label: "Other Actions", items: function () {
        return [{ label: "Edit", run: function () { var c = chosen(); if (c) openEdit(c); } }].concat(chapterItems(chosen));
      } },
      empty: "No chapter is listed yet. Click Add a chapter to add the first one." } });
    else grid.refresh();
    grid.bar.drawn({ shown: rows.length, total: rows.length, tbody: body });
  }
  function choose(id) {
    selectedId = id;
    $("gridBody").querySelectorAll("tr").forEach(function (tr) { tr.classList.toggle("is-selected", tr.dataset.id === id); });
  }

  // --- one chapter (the Overview: each label beside its value, UI-24's exception) ------

  function fact(dl, label, value, cls) {
    dl.appendChild(el("dt", null, label));
    var dd = el("dd", cls || null);
    if (value instanceof Node) dd.appendChild(value);
    else if (value) dd.textContent = value;
    else { dd.textContent = "Not set"; dd.className = "cs__notset"; }
    dl.appendChild(dd);
  }
  function panel(parent, title) {
    var p = el("section", "cbm-panel cs__panel");
    var head = el("div", "cbm-panel__head"); head.appendChild(el("h3", "cbm-panel__title", title));
    p.appendChild(head);
    var dl = el("dl", "cs__facts"); p.appendChild(dl);
    parent.appendChild(p);
    return dl;
  }
  function link(url) {
    if (!url) return "";
    var a = el("a", null, url); a.href = url; a.target = "_blank"; a.rel = "noopener"; return a;
  }

  function drawChapter() {
    var c = current();
    var t = $("chTitle"); t.innerHTML = ""; t.appendChild(document.createTextNode(c.name + " ")); t.appendChild(statusWord(c));
    var box = $("chBody"); box.innerHTML = "";
    var grid2 = el("div", "cs__panels"); box.appendChild(grid2);

    var who = panel(grid2, "Chapter");
    fact(who, "Name", c.name);
    fact(who, "Abbreviation", c.abbreviation);
    fact(who, "Short name", c.shortName);
    fact(who, "Status", statusWord(c));
    fact(who, "Application", link(c.appUrl));
    fact(who, "CRM", link(c.crmUrl));

    var heard = panel(grid2, "What the chapter last sent");
    fact(heard, "Last heard from", c.lastHeardAt ? ago(c.lastHeardAt) : "Never");
    fact(heard, "Version", c.lastVersion);
    fact(heard, "Release", c.lastReleaseTag || (c.lastVersion ? "Not a release: this build was not cut as one" : ""));
    fact(heard, "Connection version", c.lastApiVersion
      ? c.lastApiVersion + ", " + (RELATION_WORDS[c.apiRelation] || "") : "");

    var enr = panel(grid2, "Enrollment");
    fact(enr, "State", c.enrollmentWords);
    if (c.enrolledAt) fact(enr, "Enrolled on", localTime(c.enrolledAt));
    if (c.codeWaiting) fact(enr, "Code works until", localTime(c.codeExpiresAt));
    if (c.revokedAt) fact(enr, "Token revoked", localTime(c.revokedAt) + (c.revokedBy ? " by " + c.revokedBy : ""));

    var sup = panel(grid2, "Support contacts");
    if (!c.supportContacts.length) {
      fact(sup, "Contacts", "");
    } else {
      c.supportContacts.forEach(function (p) {
        var v = el("div", "cs__contact");
        [p.role, p.email, p.phone].forEach(function (x) { if (x) v.appendChild(el("div", null, x)); });
        fact(sup, p.name, v);
      });
    }

    var book = el("p", "cs__book", "Added on " + localTime(c.createdAt) + (c.createdBy ? " by " + c.createdBy : "")
      + (c.updatedAt ? ". Last changed on " + localTime(c.updatedAt) + "." : "."));
    box.appendChild(book);
  }

  // --- the actions -------------------------------------------------------------------

  function contactsEditor(parent, list) {
    var wrap = el("div", "cs__contacts");
    parent.appendChild(el("span", "cs__flabel", "Support contacts"));
    parent.appendChild(wrap);
    function addRow(p) {
      p = p || {};
      var row = el("div", "cs__crow");
      var parts = {};
      [["name", "Name", 22], ["role", "Role", 18], ["email", "Email", 26], ["phone", "Phone", 16]].forEach(function (f) {
        parts[f[0]] = field(row, f[1], input(p[f[0]], f[2]));
      });
      var rm = el("button", "cbm-button cbm-button--secondary", "Remove"); rm.type = "button";
      rm.addEventListener("click", function () { row.remove(); });
      row.appendChild(rm);
      row._parts = parts;
      wrap.appendChild(row);
    }
    (list || []).forEach(addRow);
    var add = el("button", "cbm-button cbm-button--secondary", "Add a contact"); add.type = "button";
    add.addEventListener("click", function () { addRow(); });
    parent.appendChild(add);
    return function read() {
      return Array.prototype.map.call(wrap.querySelectorAll(".cs__crow"), function (r) {
        var o = {}; Object.keys(r._parts).forEach(function (k) { o[k] = r._parts[k].value.trim(); }); return o;
      }).filter(function (o) { return o.name || o.role || o.email || o.phone; });
    };
  }

  function chapterForm(m, c) {
    var row1 = el("div", "cs__frow"); m.body.appendChild(row1);
    var f = {};
    f.name = field(row1, "Name", input(c.name, 40), "", true);
    f.abbreviation = field(row1, "Abbreviation", input(c.abbreviation, 8), "Letters and digits, such as CBM.");
    f.shortName = field(row1, "Short name", input(c.shortName, 20), "How the chapter is named in a short list, such as Cleveland.");
    var row2 = el("div", "cs__frow"); m.body.appendChild(row2);
    f.appUrl = field(row2, "Application address", input(c.appUrl, 40), "Such as https://apps.example.org.");
    f.crmUrl = field(row2, "CRM address", input(c.crmUrl, 40), "Such as https://crm.example.org.");
    var readContacts = contactsEditor(m.body, c.supportContacts);
    return function values() {
      return { name: f.name.value.trim(), abbreviation: f.abbreviation.value.trim(), shortName: f.shortName.value.trim(),
        appUrl: f.appUrl.value.trim(), crmUrl: f.crmUrl.value.trim(), supportContacts: readContacts() };
    };
  }

  function openAdd() {
    var m = modal("Add a chapter");
    var values = chapterForm(m, { supportContacts: [] });
    m.button("Add chapter", "main", async function () {
      m.say("");
      var v = values();
      if (!v.name) { m.say("Give the chapter a name, such as Cleveland Business Mentors."); return; }
      try {
        var r = await api("/chapters", { method: "POST", body: v });
        m.close();
        await reload();
        openChapter(r.chapter.id);
      } catch (e) { failed(e, m); }
    });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  function openEdit(c) {
    var m = modal("Edit " + c.name);
    var values = chapterForm(m, c);
    var before = JSON.stringify(values());
    m.button("Save", "main", async function (ev) {
      m.say("");
      var v = values();
      var changed = {};
      Object.keys(v).forEach(function (k) {
        var was = k === "supportContacts" ? JSON.stringify(c[k] || []) : (c[k] || "");
        var now = k === "supportContacts" ? JSON.stringify(v[k]) : v[k];
        if (was !== now) changed[k] = v[k];
      });
      if (!Object.keys(changed).length) { m.close(); return; }
      if ("name" in changed && !changed.name) { m.say("Give the chapter a name."); return; }
      try {
        await api("/chapters/" + encodeURIComponent(c.id), { method: "PUT", body: changed });
        m.close(); await reload();
      } catch (e) { failed(e, m); }
    });
    var armed = false;
    var cancel = m.button("Cancel", "close", function () {
      if (armed || JSON.stringify(values()) === before) { m.close(); return; }
      armed = true;
      m.say("Discard your changes? Click Cancel again to discard them, or Save to keep them.");
    });
    m.dlg.addEventListener("cancel", function (ev) { if (JSON.stringify(values()) !== before) { ev.preventDefault(); cancel.click(); } });
    m.show();
  }

  function askCode(c) {
    var hours = (me && me.codeHours) || 72;
    confirmAction("Issue an enrollment code",
      "Issue a one-time enrollment code for " + c.name + "? It works once, for " + Math.round(hours / 24)
        + " days. Any earlier code that was not used stops working.",
      "Issue code", async function (m) {
        var r = await api("/chapters/" + encodeURIComponent(c.id) + "/code", { method: "POST" });
        m.close();
        showCode(c, r);
        reload();
      });
  }
  function copyButton(text) {
    var b = el("button", "cbm-button cbm-button--secondary", "Copy"); b.type = "button";
    b.addEventListener("click", function () {
      navigator.clipboard.writeText(text).then(function () {
        b.textContent = "Copied ✓"; setTimeout(function () { b.textContent = "Copy"; }, 2000);
      }, function () { b.textContent = "Your browser did not allow the copy"; });
    });
    return b;
  }
  function showCode(c, r) {
    var m = modal("Enrollment code for " + c.name);
    m.body.appendChild(el("p", null, "This code is shown only once. Copy it now and give it to " + c.name
      + "'s administrator. It works until " + localTime(r.expiresAt) + "."));
    var line = el("div", "cs__codeline");
    line.appendChild(el("code", "cs__code", r.code)); line.appendChild(copyButton(r.code));
    m.body.appendChild(line);
    m.body.appendChild(el("p", null, "In their own application, at System Settings, they set:"));
    var ul = el("ul", "cs__list");
    ul.appendChild(el("li", null, "Central services — central system's web address: " + r.centralUrl));
    ul.appendChild(el("li", null, "Central services — enrollment code: the code above"));
    ul.appendChild(el("li", null, "Central services — this chapter's connection: on"));
    m.body.appendChild(ul);
    var line2 = el("div", "cs__codeline");
    line2.appendChild(el("span", null, r.centralUrl)); line2.appendChild(copyButton(r.centralUrl));
    m.body.appendChild(line2);
    m.button("Close", "close", m.close);
    m.show();
  }
  function statusAction(c, path) {
    return async function (m) {
      await api("/chapters/" + encodeURIComponent(c.id) + "/" + path, { method: "POST" });
      m.close(); await reload();
    };
  }
  function askRevoke(c) {
    confirmAction("Revoke the token",
      "Revoke " + c.name + "'s token? From now on its application is refused, and it must enroll again with a new enrollment code.",
      "Revoke token", statusAction(c, "revoke"));
  }
  function askSuspend(c) {
    confirmAction("Suspend " + c.name,
      "Suspend " + c.name + "? Its application's requests are refused until you restore it. Its token is kept, so it needs no new code.",
      "Suspend chapter", statusAction(c, "suspend"));
  }
  function askRestore(c) {
    confirmAction("Restore " + c.name,
      "Restore " + c.name + "? A suspended chapter is served again at once. A chapter that left returns as Enrolling and needs a new enrollment code.",
      "Restore chapter", statusAction(c, "restore"));
  }
  function askLeft(c) {
    confirmAction("Mark " + c.name + " as left",
      "Mark " + c.name + " as having left the network? Its token is revoked and any waiting code stops working. You can restore it later.",
      "Mark as left", statusAction(c, "left"));
  }

  // --- the tabs: Chapters and People (phase 2) -----------------------------------------

  function showView(name, noPush) {
    // Chapters and People are for administrators. The tabs stay shown, and a
    // click by anyone else says why (UI-36).
    if ((name === "chapters" || name === "people" || name === "history") && !me.isAdministrator) {
      message(name === "people" ? "People" : name === "history" ? "History" : "Chapters",
        "The chapter screens, the People page and the History are for central services administrators. Ask a central services administrator if you need them.");
      return;
    }
    view = name;
    $("tabChapters").setAttribute("aria-selected", name === "chapters" ? "true" : "false");
    $("tabPeople").setAttribute("aria-selected", name === "people" ? "true" : "false");
    $("tabHistory").setAttribute("aria-selected", name === "history" ? "true" : "false");
    $("historyView").hidden = name !== "history";
    $("tabReports").setAttribute("aria-selected", name === "reports" ? "true" : "false");
    $("tabReview").setAttribute("aria-selected", name === "review" ? "true" : "false");
    $("peopleView").hidden = name !== "people";
    $("reportsView").hidden = name !== "reports";
    $("reportView").hidden = true;
    $("reviewView").hidden = name !== "review";
    // The Courses tab (prds/145-course-editor-plan.md, task 5), in courses.js.
    $("tabCourses").setAttribute("aria-selected", name === "courses" ? "true" : "false");
    $("coursesView").hidden = name !== "courses";
    // The Resources tab (prds/158-resources-design-plan.md, task 6), in resources.js.
    $("tabResources").setAttribute("aria-selected", name === "resources" ? "true" : "false");
    $("resourcesView").hidden = name !== "resources";
    // The Email templates tab (#179, task 4), in templates.js.
    $("tabTemplates").setAttribute("aria-selected", name === "templates" ? "true" : "false");
    $("templatesView").hidden = name !== "templates";
    if (name === "templates") {
      $("listView").hidden = true; $("chapterView").hidden = true;
      return CS.templates.show(noPush);
    }
    if (name === "resources") {
      $("listView").hidden = true; $("chapterView").hidden = true;
      return CS.resources.show(noPush);
    }
    if (name === "courses") {
      $("listView").hidden = true; $("chapterView").hidden = true;
      return CS.courses.show(noPush);
    }
    if (name === "reports" || name === "review") {
      $("listView").hidden = true; $("chapterView").hidden = true;
      return CS.reports.show(name, noPush);
    }
    if (name === "history") {
      $("listView").hidden = true; $("chapterView").hidden = true;
      if (!noPush) history.pushState({}, "", location.pathname + "?view=history");
      document.title = "History · Central services";
      return reloadHistory();
    }
    if (name === "people") {
      $("listView").hidden = true; $("chapterView").hidden = true;
      if (!noPush) history.pushState({}, "", location.pathname + "?view=people");
      document.title = "People · Central services";
      return reloadPeople();
    }
    if (!noPush && new URLSearchParams(location.search).get("view")) history.pushState({}, "", location.pathname);
    draw();
  }

  // --- the people list ----------------------------------------------------------------

  function personKey(p) { return p.chapterId + "/" + p.userId; }
  function persons() { return (people && people.people) || []; }
  function findPerson(key) { return persons().filter(function (p) { return personKey(p) === key; })[0] || null; }
  function chosenPerson() {
    var p = selectedPerson && findPerson(selectedPerson);
    if (!p) message("Choose a person", "Choose a person in the list first: click their row.");
    return p;
  }
  function roleLabel(key) {
    var r = ((people && people.roles) || []).filter(function (x) { return x.key === key; })[0];
    return r ? r.label : key;
  }

  // --- the central system's own history (phase 6) ------------------------------------

  var historyGrid = null;
  var historyRows = [];
  function changesText(fields) {
    return Object.keys(fields || {}).map(function (k) {
      var f = fields[k] || {};
      function words(v) { return Array.isArray(v) ? (v.length ? v.join(", ") : "none") : (v == null || v === "" ? "none" : String(v)); }
      return k + ": " + words(f.from) + " → " + words(f.to);
    }).join("; ");
  }
  function drawHistory(rows) {
    if (rows) historyRows = rows; else rows = historyRows;
    var body = $("historyBody"); body.innerHTML = "";
    rows.forEach(function (r) {
      var tr = el("tr");
      cell(tr, localTime(r.at), r.at || "");
      cell(tr, r.who || "Not recorded");
      cell(tr, r.category);
      cell(tr, r.action);
      cell(tr, changesText(r.fields));
      cell(tr, r.summary);
      body.appendChild(tr);
    });
    if (!window.CBMGrid) return;
    // The shared toolbar (UI-31), with no filter: the count, the search over
    // what the grid shows, and the drop-down at the right end.
    if (!historyGrid) historyGrid = CBMGrid.enhance($("historyGrid"), { key: "central.history", toolbar: {
      host: $("historyBar"), noun: "entry|entries", onChange: function () { drawHistory(); },
      empty: "Nothing has been recorded yet. Every action on the Chapters and People tabs, and every use of the deployment's console, appears here." } });
    var shown = historyGrid.bar.prune(body);
    historyGrid.refresh();
    historyGrid.bar.drawn({ shown: shown, total: rows.length, tbody: body });
  }
  function reloadHistory() {
    var loading = api("/history").then(function (d) { drawHistory(d.history || []); });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("historyView"), loading);
    return loading.catch(function (e) {
      if (e.status === 401) return showLogin(e.message);
      if (e.status === 403) return showMessage(e.message);
      message("The history could not load", e.message);
    });
  }

  // --- claiming the administrator role (phase 6, stop 6a ruling 1) ---------------------

  function askClaim() {
    var m = modal("Claim the administrator role", true);
    m.body.appendChild(el("p", null, "Type the administrator code shown in the deployment's console. It works once. You become a central services administrator straight away."));
    var code = input("", 18);
    code.setAttribute("autocomplete", "off");
    var row = el("div", "cs__frow"); m.body.appendChild(row);
    field(row, "Administrator code", code, "Three groups of four, such as K7QM-2XPA-9RTE.", true);
    m.button("Claim the role", "main", async function () {
      m.say("");
      if (!code.value.trim()) { m.say("Type the administrator code first."); return; }
      try {
        await api("/claim", { method: "POST", body: { code: code.value } });
        m.close();
        location.reload();
      } catch (e) { failed(e, m); }
    });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  // --- the people grid (UI-31: the shared toolbar, no filter) --------------------------

  async function loadPeople() {
    people = await api("/people");
    drawPeople();
  }
  function reloadPeople() {
    var loading = loadPeople();
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("peopleView"), loading);
    return loading.catch(function (e) {
      if (e.status === 401) return showLogin(e.message);
      if (e.status === 403) return showMessage(e.message);
      message("The people list could not load", e.message);
    });
  }

  function drawPeople() {
    var rows = persons();
    var body = $("peopleBody"); body.innerHTML = "";
    rows.forEach(function (p) {
      var tr = el("tr"); tr.dataset.key = personKey(p);
      if (personKey(p) === selectedPerson) tr.classList.add("is-selected");
      cell(tr, el("span", "cs__name", p.name || p.userName || "Not named"), (p.name || "").toLowerCase());
      cell(tr, p.chapterName || "Not listed");
      var roles = el("div", "cs__roles");
      p.roleWords.forEach(function (w) { roles.appendChild(el("div", null, w)); });
      cell(tr, roles, p.roleWords.join(", "));
      cell(tr, p.email);
      cell(tr, p.userName);
      cell(tr, ago(p.lastSeenAt), p.lastSeenAt || "");
      cell(tr, p.rolesChangedAt ? localTime(p.rolesChangedAt) + (p.rolesChangedBy ? " by " + p.rolesChangedBy : "") : "Never",
        p.rolesChangedAt || "");
      tr.addEventListener("click", function () { choosePerson(personKey(p)); });
      tr.addEventListener("dblclick", function () { choosePerson(personKey(p)); askGrant(p); });
      body.appendChild(tr);
    });
    if (!window.CBMGrid) return;
    // The count, the search over what the grid shows, Grant a role, and
    // Other Actions with the grid's own choices at its foot (GS10).
    if (!peopleGrid) peopleGrid = CBMGrid.enhance($("peopleGrid"), { key: "central.people", toolbar: {
      host: $("peopleBar"), noun: "person|people", actions: $("peopleActions"), onChange: drawPeople,
      menu: { label: "Other Actions", items: function () {
        return [{ label: "Remove a role", run: function () { var p = chosenPerson(); if (p) askRemove(p); } },
          { label: "Hand over their reports", run: function () { var p = chosenPerson(); if (p) askHandOver(p); } }];
      } },
      empty: "No one has opened central services yet. A person appears here the first time they click Central services on their chapter's home page." } });
    var shown = peopleGrid.bar.prune(body);
    peopleGrid.refresh();
    peopleGrid.bar.drawn({ shown: shown, total: rows.length, tbody: body });
  }
  function choosePerson(key) {
    selectedPerson = key;
    $("peopleBody").querySelectorAll("tr").forEach(function (tr) { tr.classList.toggle("is-selected", tr.dataset.key === key); });
  }

  // --- granting and removing roles ---------------------------------------------------

  function roleForm(m, p, choices, intro) {
    m.body.appendChild(el("p", null, intro));
    var sel = el("select");
    choices.forEach(function (key) { var o = el("option", null, roleLabel(key)); o.value = key; sel.appendChild(o); });
    var row = el("div", "cs__frow"); m.body.appendChild(row);
    field(row, "Role", sel, "", true);
    return sel;
  }
  function askGrant(p) {
    var all = ((people && people.roles) || []).map(function (r) { return r.key; });
    var open = all.filter(function (k) { return p.roles.indexOf(k) < 0; });
    var who = p.name || p.userName || "This person";
    if (!open.length) { message("Grant a role", who + " already holds every role."); return; }
    var m = modal("Grant a role to " + who, true);
    var sel = roleForm(m, p, open, "Choose the central services role to give " + who + " of "
      + (p.chapterName || "their chapter") + ". It takes effect on their next click in central services.");
    m.button("Grant role", "main", async function () {
      m.say("");
      try {
        await api("/people/" + encodeURIComponent(p.chapterId) + "/" + encodeURIComponent(p.userId) + "/grant",
          { method: "POST", body: { role: sel.value } });
        m.close(); await reloadPeople(); await refreshMe();
      } catch (e) { failed(e, m); }
    });
    m.button("Cancel", "close", m.close);
    m.show();
  }
  function askRemove(p) {
    var who = p.name || p.userName || "This person";
    if (!p.roles.length) { message("Remove a role", who + " holds no role to remove. They are a member."); return; }
    var m = modal("Remove a role from " + who, true);
    var sel = roleForm(m, p, p.roles, "Choose the role to take away from " + who + ". Their next click in central services is refused if it needs that role.");
    m.button("Remove role", "main", async function () {
      m.say("");
      try {
        await api("/people/" + encodeURIComponent(p.chapterId) + "/" + encodeURIComponent(p.userId) + "/remove",
          { method: "POST", body: { role: sel.value } });
        m.close(); await reloadPeople(); await refreshMe();
      } catch (e) { failed(e, m); }
    });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  /* Hand over every open report one person owns (plan, detail 5): an
   * administrator sees a count, never the reports (CS11). */
  function askHandOver(p) {
    var who = p.name || p.userName || "This person";
    var others = persons().filter(function (x) {
      return personKey(x) !== personKey(p) && (x.roles.indexOf("support") >= 0 || x.roles.indexOf("committee") >= 0);
    });
    if (!others.length) {
      message("Hand over their reports", "No one else is on the support team or the committee yet. Grant someone one of those roles first.");
      return;
    }
    var m = modal("Hand over " + who + "'s reports", true);
    m.body.appendChild(el("p", null, "Every open report " + who + " owns moves to the person you choose. Closed reports keep their owner."));
    var sel = el("select");
    others.forEach(function (x) {
      var o = el("option", null, (x.name || x.userName) + (x.chapterName ? ", " + x.chapterName : "") + " (" + x.roleWords.join(", ") + ")");
      o.value = personKey(x); sel.appendChild(o);
    });
    var row = el("div", "cs__frow"); m.body.appendChild(row);
    field(row, "Hand them to", sel, "", true);
    m.button("Hand over reports", "main", async function () {
      m.say("");
      try {
        var r = await api("/people/" + encodeURIComponent(p.chapterId) + "/" + encodeURIComponent(p.userId) + "/handover",
          { method: "POST", body: { to: sel.value } });
        m.close();
        message("Reports handed over", r.moved === 1 ? "1 open report was handed over."
          : r.moved + " open reports were handed over.");
      } catch (e) { failed(e, m); }
    });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  // --- who is signed in ---------------------------------------------------------------

  function drawMe() {
    $("whoName").textContent = me.name || me.userName;
    $("whoMore").textContent = (me.chapterName ? ", " + me.chapterName : "") + " (" + me.roleWords.join(", ") + ")";
    $("bootstrapNote").hidden = !me.bootstrap;
    $("claimNote").hidden = !(me.claimOffered && !me.isAdministrator);
    // The shared header names the person; the page names the role (UI-30;
    // found at stop 2: the header had hidden the old line).
    var roles = me.roleWords.length > 1
      ? me.roleWords.slice(0, -1).join(", ") + " and " + me.roleWords[me.roleWords.length - 1]
      : me.roleWords[0];
    $("roleLine").textContent = (me.chapterName ? "You came here from " + me.chapterName + ". " : "")
      + "Your central services " + (me.roleWords.length > 1 ? "roles: " : "role: ") + roles + ".";
    $("roleLine").hidden = false;
  }
  /* A course role opens the page too, for its Courses tab (topic 145, task 5). */
  function coursesRole() {
    return !!me.coursesOn && (me.roles.indexOf("trainer") >= 0 || me.roles.indexOf("course_approver") >= 0);
  }
  /* So does the Marketing role, for its Email templates tab (#179, task 4). */
  function templatesRole() { return !!me.templatesOn && me.roles.indexOf("marketing") >= 0; }
  function staff() { return me.isAdministrator || me.seesReports || coursesRole() || templatesRole(); }
  /* After a role change the person may have changed their own roles: the page
   * follows what the server now says. */
  async function refreshMe() {
    try { me = await api("/session"); } catch (e) { return failed(e); }
    drawMe();
    if (!staff()) showMember();
  }

  function showMember() {
    $("pageView").hidden = true; $("msgView").hidden = true;
    var extra = me.roles.filter(function (r) { return r !== "administrator"; });
    // The Developer role opens nothing by itself (#170, DR3).
    $("memberRoles").textContent = !extra.length ? ""
      : extra.length === 1 && extra[0] === "developer"
        ? "The Developer role works together with the Support team or the Committee role. Ask a central services administrator for one of them."
        : "The screens for your role arrive in a later release.";
    $("memberView").hidden = false;
    document.title = "Central services";
  }

  // --- start -------------------------------------------------------------------------

  /* The test copy beside the production central system says so on every view,
   * a refusal included, so it is asked before the sign-in (#169). The
   * production central system does not serve the address: no band. */
  function testBand() {
    fetch("/reporting/api/test-copy", { credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { $("testBand").hidden = !(d && d.testCopy); })
      .catch(function () { /* no answer: the page itself says what is wrong */ });
  }

  async function start() {
    testBand();
    try {
      me = await api("/session");
    } catch (e) {
      if (e.status === 401) return showLogin(e.message);
      return showMessage(e.message);
    }
    drawMe();
    $("claimBtn").addEventListener("click", askClaim);
    $("logoutBtn").addEventListener("click", async function () {
      try { await api("/logout", { method: "POST" }); } catch (e) {}
      location.href = "/";
    });
    if (!staff()) return showMember();
    $("pageView").hidden = false;
    $("tabReports").addEventListener("click", function () { showView("reports"); });
    $("tabReview").addEventListener("click", function () { showView("review"); });
    CS.reports.wire();
    // The Courses tab is left out while CENTRAL_COURSES is off (UI-8: a
    // switched-off feature is left out by design).
    $("tabCourses").hidden = !me.coursesOn;
    $("tabCourses").addEventListener("click", function () { showView("courses"); });
    // The Resources tab, left out while CENTRAL_RESOURCES is off.
    $("tabResources").hidden = !me.resourcesOn;
    $("tabResources").addEventListener("click", function () { showView("resources"); });
    // The Email templates tab, left out while CENTRAL_TEMPLATES is off.
    $("tabTemplates").hidden = !me.templatesOn;
    $("tabTemplates").addEventListener("click", function () { showView("templates"); });
    $("tabChapters").addEventListener("click", function () { showView("chapters"); });
    $("tabPeople").addEventListener("click", function () { showView("people"); });
    $("tabHistory").addEventListener("click", function () { showView("history"); });
    $("grantBtn").addEventListener("click", function () { var p = chosenPerson(); if (p) askGrant(p); });
    $("addBtn").addEventListener("click", openAdd);
    $("viewBtn").addEventListener("click", function () { var c = chosen(); if (c) openChapter(c.id); });
    $("backBtn").addEventListener("click", function () { showList(); });
    $("editBtn").addEventListener("click", function () { var c = current(); if (c) openEdit(c); });
    wireMenu($("chMenuBtn"), $("chMenu"), function () { return chapterItems(current); });
    chapterId = new URLSearchParams(location.search).get("chapter");
    var asked = new URLSearchParams(location.search).get("view");
    if (new URLSearchParams(location.search).get("report")) asked = "reports";
    var startView = asked === "people" || asked === "history" || asked === "reports" || asked === "review" ? asked
      : (chapterId || !me.seesReports) && me.isAdministrator ? "chapters" : "reports";
    if (!me.isAdministrator && startView !== "reports" && startView !== "review") startView = "reports";
    if (me.coursesOn && (asked === "courses" || (!me.isAdministrator && !me.seesReports && coursesRole()))) startView = "courses";
    if (me.resourcesOn && asked === "resources") startView = "resources";
    if (me.templatesOn && (asked === "templates" || (startView === "reports" && asked !== "reports" && !me.seesReports && !coursesRole() && templatesRole()))) startView = "templates";
    if (me.isAdministrator) {
      var loading = load();
      if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("pageView"), loading);
      try { await loading; } catch (e) {
        if (e.status === 401) return showLogin(e.message);
        return showMessage(e.message);
      }
    }
    showView(startView, true);
    setInterval(function () {
      if (document.querySelector("dialog[open]") || $("pageView").hidden) return;
      if (view === "courses") return CS.courses.refresh();
      if (view === "resources") return CS.resources.refresh();
      if (view === "templates") return;      // someone may be writing: read afresh when the tab is opened
      if (view === "people") reloadPeople();
      else if (view === "history") reloadHistory();
      else if (view === "reports" || view === "review") CS.reports.refresh();
      else reload();
    }, REFRESH_MS);
  }
  /* The helpers reports.js shares (phase 4). */
  window.CS = window.CS || {};
  CS.api = api; CS.el = el; CS.modal = modal; CS.message = message; CS.field = field; CS.confirm = confirmAction;
  CS.input = input; CS.failed = failed; CS.cell = cell; CS.wireMenu = wireMenu; CS.closeMenus = closeMenus;
  CS.localTime = localTime; CS.showLogin = showLogin;
  CS.me = function () { return me; };
  CS.setView = function (name) { view = name; };
  // reports.js loads after this file: start once every script is in place.
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
