/* CBMHeader — one header, one menu and Help on every staff and mentor page
 * (UI-STANDARDS.md UI-30, UI-33, UI-34; prds/ui-standards-build-plan.md
 * phase 3). Loaded by core/branding.render_page while the UI_HEADER switch is
 * on, with header.css, the shared pop-up (dialog.js) and the body class
 * `cbm-ui-header`. A page is a staff or mentor page when it loads
 * textsize.js (UI-2); public pages are left alone.
 *
 * - The bar: the chapter's and the application's names on the left; Home and
 *   the member's avatar and name on the right, opening the menu. The page's
 *   own title, subtitle and sign-in corner are folded away.
 * - The menu: who is signed in (name, email, a Training sign-in tag), the
 *   application's own items (its Training button, anything marked
 *   data-cbm-menu-item), a line, Help, a line, My Profile, My Settings and
 *   Sign Out.
 * - Help: a large pop-up with the help agent's place, the Documentation and
 *   Training Centers, What's new, Release notes (RELEASE_NOTES, topic 132)
 *   and About. F1 opens it from any page.
 * - The sign-in: renewed while the member is using the page, allowed to end
 *   after 8 hours without use (UI-33). A request answered 401 opens a sign-in
 *   pop-up over the page; once signed in, the request is sent again and the
 *   page carries on as if nothing happened. A different person signing in
 *   reloads the page for them.
 *
 * The home page keeps its own bar and calls CBMHeader.fillMenu for its menu.
 */
(function () {
  "use strict";
  if (window.CBMHeader) return;

  var ME_URL = "/api/portal/me";
  var KEEPALIVE_MS = 10 * 60 * 1000;
  var IDLE_LIMIT_MS = 8 * 60 * 60 * 1000;
  var me = null;
  var lastUse = Date.now();
  var menuOpen = null;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  // The help agent writes button names in bold and steps as lists (Markdown).
  // Draw that as formatting, built as nodes, never as HTML from the reply.
  function inline(parent, text) {
    String(text).split(/(\*\*[^*]+\*\*)/).forEach(function (part) {
      if (/^\*\*[^*]+\*\*$/.test(part)) parent.appendChild(el("strong", null, part.slice(2, -2)));
      else if (part) parent.appendChild(document.createTextNode(part));
    });
  }
  function markdown(text) {
    var box = el("div", "cbm-hdr__chatai cbm-hdr__md");
    var list = null;
    String(text || "").split(/\n/).forEach(function (line) {
      var m = line.match(/^\s*(\d+[.)]|[-*•])\s+(.*)$/);
      if (m) {
        var kind = /\d/.test(m[1]) ? "ol" : "ul";
        if (!list || list.tagName.toLowerCase() !== kind) { list = el(kind); box.appendChild(list); }
        var li = el("li"); inline(li, m[2]); list.appendChild(li);
        return;
      }
      list = null;
      if (!line.trim()) return;
      var para = el("p"); inline(para, line.replace(/^#+\s*/, "")); box.appendChild(para);
    });
    return box;
  }
  // "Dec 10, 2026, 6:30 PM", in the member's own time (UI-32).
  function timeNow() {
    return new Date().toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric",
                                                hour: "numeric", minute: "2-digit" });
  }
  function isStaffPage() {
    return !!document.querySelector('script[src*="textsize.js"]');
  }
  function isHome() { return location.pathname === "/" || location.pathname === "/index.html"; }
  function org() {
    var m = document.querySelector('meta[name="cbm-org"]');
    return m ? m.getAttribute("content") : "";
  }
  function initials(name) {
    var parts = String(name || "").trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return "?";
    return (parts[0][0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
  }

  // --- who is signed in, and keeping the sign-in alive (UI-33) -------------
  var realFetch = window.fetch.bind(window);
  function loadMe() {
    return realFetch(ME_URL, { headers: { Accept: "application/json" }, credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d) me = d; return me; })
      .catch(function () { return me; });
  }
  ["mousedown", "keydown", "wheel", "touchstart"].forEach(function (t) {
    window.addEventListener(t, function () { lastUse = Date.now(); }, { passive: true, capture: true });
  });
  function keepAlive() {
    if (Date.now() - lastUse < IDLE_LIMIT_MS && document.visibilityState !== "hidden") loadMe();
  }

  // A request answered 401 opens the sign-in pop-up, then goes again.
  var signingIn = null;
  function needsSignIn(url) {
    try { var u = new URL(url, location.href); } catch (e) { return false; }
    return u.origin === location.origin && /\/api\//.test(u.pathname)
      && !/\/api\/portal\/(login|forgot-password|logout)$/.test(u.pathname)
      && !/\/api\/client-errors$/.test(u.pathname);
  }
  function loadSignin() {
    if (window.CBMSignIn) return Promise.resolve();
    return new Promise(function (resolve, reject) {
      var css = el("link"); css.rel = "stylesheet"; css.href = "/shared/signin.css";
      document.head.appendChild(css);
      var s = el("script"); s.src = "/shared/signin.js";
      s.onload = function () { resolve(); }; s.onerror = reject;
      document.head.appendChild(s);
    });
  }
  function signInAgain() {
    if (signingIn) return signingIn;
    var before = me && me.userName;
    signingIn = loadSignin().then(function () {
      return new Promise(function (resolve) {
        var box = el("div");
        box.appendChild(el("p", "cbm-hdr__signin-lead",
          "Your sign-in has ended. Sign in again to continue. Nothing on this page is lost."));
        var spot = el("div");
        box.appendChild(spot);
        var done = false;
        var d = window.CBMDialog.open({
          title: "Sign in again", size: "compact", body: box, close: "Cancel",
          onClose: function () { if (!done) resolve(false); },
        });
        window.CBMSignIn.mount(spot, {
          title: "", autofocus: true,
          onSignedIn: function (reply) {
            done = true;
            var who = reply && reply.user && reply.user.userName;
            d.close();
            if (before && who && who.toLowerCase() !== before.toLowerCase()) {
              location.reload();
              return;
            }
            loadMe();
            resolve(true);
          },
        });
      });
    }).then(function (ok) { signingIn = null; return ok; },
            function () { signingIn = null; return false; });
    return signingIn;
  }
  window.fetch = function (input, init) {
    var url = typeof input === "string" ? input : (input && input.url) || "";
    return realFetch(input, init).then(function (resp) {
      // Only a sign-in that has ended: someone who never signed in on this
      // page gets the page's own sign-in, not "Sign in again".
      // The central system alone has no sign-in of its own (central
      // services phase 6): its page says to open it again from the chapter.
      if (resp.status !== 401 || !needsSignIn(url) || !window.CBMDialog || !isStaffPage() || !me
          || me.centralOnly) return resp;
      return signInAgain().then(function (ok) { return ok ? realFetch(input, init) : resp; });
    });
  };

  // --- the menu --------------------------------------------------------------
  function shutMenu() {
    if (!menuOpen) return;
    menuOpen.menu.hidden = true;
    menuOpen.button.setAttribute("aria-expanded", "false");
    menuOpen = null;
  }
  document.addEventListener("click", function (ev) {
    if (menuOpen && !menuOpen.wrap.contains(ev.target)) shutMenu();
  });
  document.addEventListener("keydown", function (ev) {
    if (ev.key === "F1") { ev.preventDefault(); if (!helpOpen) help(); return; }
    if (!menuOpen) return;
    var items = Array.prototype.slice.call(menuOpen.menu.querySelectorAll(".cbm-hdr__item"));
    var at = items.indexOf(document.activeElement);
    if (ev.key === "Escape") { var b = menuOpen.button; shutMenu(); b.focus(); }
    else if (ev.key === "ArrowDown") { ev.preventDefault(); (items[at + 1] || items[0]).focus(); }
    else if (ev.key === "ArrowUp") { ev.preventDefault(); (items[at - 1] || items[items.length - 1]).focus(); }
  });

  function item(label, fn) {
    var b = el("button", "cbm-hdr__item", label);
    b.type = "button";
    b.setAttribute("role", "menuitem");
    b.addEventListener("click", function () { shutMenu(); fn(); });
    return b;
  }
  function signOut() {
    realFetch("/api/portal/logout", { method: "POST", credentials: "same-origin" })
      .catch(function () {}).then(function () { location.href = "/"; });
  }

  // Fill a menu in UI-30's order. opts.signOut overrides how Sign Out works
  // (the home page has its own); opts.appItems are the application's items.
  function fillMenu(menu, opts) {
    opts = opts || {};
    menu.textContent = "";
    menu.setAttribute("role", "menu");
    var who = el("div", "cbm-hdr__who");
    var name = el("div", "cbm-hdr__who-name", me ? me.name : "");
    who.appendChild(name);
    if (me && me.email) who.appendChild(el("div", "cbm-hdr__who-mail", me.email));
    if (me && me.training) who.appendChild(el("span", "cbm-hdr__tag", "Training sign-in"));
    menu.appendChild(who);
    (opts.appItems || []).forEach(function (a) { menu.appendChild(item(a.label, a.run)); });
    menu.appendChild(el("hr", "cbm-hdr__line"));
    menu.appendChild(item("Help", help));
    menu.appendChild(el("hr", "cbm-hdr__line"));
    // My Profile, above My Settings, for every signed-in member (UI-30 as
    // amended 12-13-26; prds/my-profile-plan.md MP7). It opens the way My
    // Settings does: its own named tab from the home page, this tab inside
    // an application.
    if (me && me.links && me.links.myProfile) {
      menu.appendChild(item("My Profile", function () {
        if (isHome()) realOpen.call(window, me.links.myProfile, "cbm-mentorprofile");
        else location.href = me.links.myProfile;
      }));
    }
    if (me && me.links && me.links.mySettings) {
      // From the home page, My Settings opens in its own tab, so the home
      // page stays (UI-30; page audit Shared pieces 9); inside an
      // application it opens in the same tab, with Back.
      menu.appendChild(item("My Settings", function () {
        if (isHome()) realOpen.call(window, me.links.mySettings, "cbm-mysettings");
        else location.href = me.links.mySettings;
      }));
    }
    menu.appendChild(item("Sign Out", opts.signOut || signOut));
  }

  // The application's own items: its Training button, and anything marked.
  function appItems() {
    var out = [];
    document.querySelectorAll(".cbm-training-slot a, .cbm-training-slot button").forEach(function (b) {
      out.push({ label: "Training for this application", run: function () { b.click(); } });
    });
    document.querySelectorAll("[data-cbm-menu-item]").forEach(function (b) {
      out.push({ label: b.getAttribute("data-cbm-menu-item") || b.textContent.trim(), run: function () { b.click(); } });
    });
    return out;
  }

  // --- Help (UI-30) ------------------------------------------------------------
  function linkButton(label, url) {
    var a = el("a", "cbm-hdr__helpbtn", label);
    a.href = url; a.target = "_blank"; a.rel = "noopener";
    return a;
  }
  function section(title) {
    var s = el("section", "cbm-hdr__helpsec");
    s.appendChild(el("h3", "cbm-hdr__helph", title));
    return s;
  }
  // Help is one pop-up: About and the two forms take its place and bring it
  // back when they close, never a second window over it (UI-18; page audit,
  // Help). F1 with Help open does nothing.
  var helpOpen = null;
  function fromHelp(openNext) {
    if (helpOpen) { var h = helpOpen; helpOpen = null; h.close(); }
    openNext(function () { help(); });
  }
  function help() {
    if (!window.CBMDialog || helpOpen) return helpOpen;
    var body = el("div", "cbm-hdr__help");
    var ask = section("Ask a question");
    if (helpOn()) ask.appendChild(chat());
    else ask.appendChild(el("p", null,
      "The help assistant will answer questions about this page here. Until it is switched on, use the documentation or ask a staff administrator."));
    body.appendChild(ask);

    var go = section("Guides and training");
    var row = el("div", "cbm-hdr__helprow");
    if (me && me.links && me.links.docs) row.appendChild(linkButton("Documentation Center", me.links.docs));
    if (me && me.links && me.links.trainingCenter) row.appendChild(linkButton("Training Center", me.links.trainingCenter));
    if (!row.children.length) row.appendChild(el("p", null, "No guides are set up for this chapter yet."));
    go.appendChild(row);
    body.appendChild(go);

    // Tell us: the two buttons open the central report form where this
    // chapter is enrolled and the central system takes reports
    // (prds/central-services-plan.md CS8 as amended 12-12-26); elsewhere they
    // email the alert address, as before (build choice 44).
    var tell = section("Tell us");
    var central = false;
    var row2 = el("div", "cbm-hdr__helprow");
    [["defect", "Report a defect", "problem"], ["enhancement", "Request an enhancement", "idea"]].forEach(function (k) {
      var b = el("button", "cbm-hdr__helpbtn", k[1]);
      b.type = "button";
      b.addEventListener("click", function () {
        fromHelp(function (back) { if (central) centralReport(k[2], back); else reportForm(k[0], k[1], back); });
      });
      row2.appendChild(b);
    });
    var notYet = el("p", null,
      "Report a defect and Request an enhancement will open here. Until then, tell a staff administrator, and quote the reference under About.");
    if (me && me.centralOnly) {
      // The central system alone takes reports from the chapters' own
      // applications (central services phase 6).
      tell.appendChild(el("p", null,
        "Report a defect or request an enhancement from Help in your own chapter's application. It comes straight here."));
    } else {
      tell.appendChild(helpOn() ? row2 : notYet);
    }
    body.appendChild(tell);
    if (!(me && me.centralOnly)) window.fetch("/reporting/api/state", { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (st) {
        if (!st || !st.reports) return;
        central = true;
        reportDetail = !!st.detail;
        reportSystems = !!st.destinations;
        if (notYet.parentNode) notYet.parentNode.replaceChild(row2, notYet);
        // My reports (central services, phase 5): the member's own reports
        // and the network's, in their own tab.
        if (st.myReports && !row2.querySelector(".cbm-hdr__myreports")) {
          var mr = linkButton("My reports", "/reporting/reports/");
          mr.classList.add("cbm-hdr__myreports");
          mr.target = "cbm-reporting";
          row2.appendChild(mr);
        }
      })
      .catch(function () { /* the buttons keep emailing */ });

    var news = section("What's new");
    var list = el("ul", "cbm-hdr__news");
    news.appendChild(list);
    body.appendChild(news);
    realFetch("/shared/whats-new.json", { credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : []; })
      .then(function (rows) {
        (rows || []).slice(0, 8).forEach(function (n) {
          var li = el("li");
          li.appendChild(el("strong", null, n.title));
          li.appendChild(el("span", "cbm-hdr__newsdate", " " + (n.date || "")));
          li.appendChild(el("p", null, n.text));
          list.appendChild(li);
        });
        if (!list.children.length) list.appendChild(el("li", null, "Nothing new to report."));
      })
      .catch(function () { list.appendChild(el("li", null, "What's new could not load.")); });

    // Release notes (prds/132-release-notes-plan.md, task 3): below What's
    // new, which is unchanged (RN6). The server says which weeks and notes
    // this member may read; a 404 means the switch is off, and the section
    // is left out (UI-8). The central system alone shows none (build choice 4).
    if (!(me && me.centralOnly)) releaseNotes(body);

    var d = window.CBMDialog.open({
      title: "Help", body: body, close: "Close",
      onClose: function () { if (helpOpen === d) helpOpen = null; },
      actions: [{ label: "About", keepOpen: true, run: function () {
        fromHelp(function (back) { about(back); }); return false;
      } }],
    });
    helpOpen = d;
    return d;
  }

  // --- Release notes in Help (prds/132-release-notes-plan.md, task 3) --------
  var NOTES_URL = "/reporting/api/release-notes";
  var NOTES_SHOWN = 8;
  // "Week of Dec 7 to Dec 13, 2026" in the member's date format (UI-32).
  function weekWords(start, end) {
    var F = window.CBMFormat;
    var choice = F && F.choice ? F.choice() : "short";
    var a = /^(\d{4})-(\d{2})-(\d{2})$/.exec(start || ""), b = /^(\d{4})-(\d{2})-(\d{2})$/.exec(end || "");
    if (!a || !b) return "Week of " + (start || "") + " to " + (end || "");
    var M = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    if (choice === "short" || !F) {
      var first = M[+a[2] - 1] + " " + (+a[3]) + (a[1] !== b[1] ? ", " + a[1] : "");
      return "Week of " + first + " to " + M[+b[2] - 1] + " " + (+b[3]) + ", " + b[1];
    }
    return "Week of " + F.date(start) + " to " + F.date(end);
  }
  function releaseNotes(body) {
    var sec = section("Release notes");
    sec.classList.add("cbm-hdr__notessec");
    var box = el("div", "cbm-hdr__notesbox");
    sec.appendChild(box);
    function failed() {
      box.textContent = "";
      var p = el("p", null, "Release notes could not load.");
      var again = el("button", "cbm-hdr__helpbtn", "Try again");
      again.type = "button";
      again.addEventListener("click", function () { load(); });
      box.appendChild(p); box.appendChild(again);
      if (!sec.parentNode) body.appendChild(sec);
    }
    function draw(st) {
      box.textContent = "";
      if (st.state !== "ready") { box.appendChild(el("p", null, st.words)); return; }
      var weeks = st.weeks || [];
      if (!weeks.length) { box.appendChild(el("p", null, "No release notes have been published yet.")); return; }
      var list = el("ul", "cbm-hdr__notes");
      box.appendChild(list);
      weeks.forEach(function (w, i) {
        var li = el("li", "cbm-hdr__noteweek");
        if (i >= NOTES_SHOWN) li.hidden = true;
        li.appendChild(el("span", "cbm-hdr__noteweekname", weekWords(w.weekStart, w.weekEnd)));
        var row = el("span", "cbm-hdr__noterow");
        [["executive", "Executive note"], ["technical", "Technical note"]].forEach(function (k) {
          var n = w[k[0]];
          if (!n) return;
          var b = el("button", "cbm-hdr__helpbtn", k[1]);
          b.type = "button";
          b.setAttribute("aria-label", k[1] + ", " + weekWords(w.weekStart, w.weekEnd));
          b.addEventListener("click", function () { fromHelp(function (back) { openNote(n, back); }); });
          row.appendChild(b);
        });
        li.appendChild(row);
        list.appendChild(li);
      });
      if (weeks.length > NOTES_SHOWN) {
        var more = el("button", "cbm-hdr__helpbtn", "Show earlier weeks");
        more.type = "button";
        more.addEventListener("click", function () {
          list.querySelectorAll("li[hidden]").forEach(function (li) { li.hidden = false; });
          more.remove();
        });
        box.appendChild(more);
      }
    }
    function load() {
      box.textContent = "";
      box.appendChild(el("p", null, "Loading…"));
      var req = realFetch(NOTES_URL, { credentials: "same-origin", headers: { Accept: "application/json" } })
        .then(function (r) {
          if (r.status === 404) { if (sec.parentNode) sec.remove(); return null; }
          if (!r.ok) throw new Error("status " + r.status);
          return r.json();
        })
        .then(function (st) {
          if (!st) return;
          if (!sec.parentNode) body.appendChild(sec);
          draw(st);
        })
        .catch(function () { failed(); });
      if (window.CBMBusy && window.CBMBusy.loading && sec.parentNode) window.CBMBusy.loading(box, req);
      return req;
    }
    load();
  }
  // A note arrives as a tree drawn on this application's server from its
  // Markdown (core/note_render.nodes): a text is a string, an element
  // [tag, children]. It is built node by node, never parsed as HTML, and a
  // tag outside the renderer's own list is dropped with its contents.
  var NOTE_TAGS = { h3: 1, h4: 1, h5: 1, h6: 1, p: 1, ul: 1, ol: 1, li: 1, table: 1, thead: 1, tbody: 1,
                    tr: 1, th: 1, td: 1, strong: 1, em: 1, code: 1, pre: 1, hr: 1 };
  function build(parent, items) {
    (items || []).forEach(function (n) {
      if (typeof n === "string") { parent.appendChild(document.createTextNode(n)); return; }
      if (!n || !NOTE_TAGS[n[0]]) return;
      var e = document.createElement(n[0]);
      build(e, n[1]);
      parent.appendChild(e);
    });
  }
  // One note, in place of Help (UI-18, one pop-up at a time), with Back to
  // Help and Close.
  function openNote(n, back) {
    var toHelp = false;
    var body = el("div", "cbm-hdr__note");
    body.appendChild(el("p", null, "Loading…"));
    var d = window.CBMDialog.open({
      title: n.title || "Release note", body: body, close: "Close",
      onClose: function () { if (toHelp && back) back(); },
      actions: [{ label: "Back to Help", run: function () { toHelp = true; } }],
    });
    function get() {
      body.textContent = "";
      body.appendChild(el("p", null, "Loading…"));
      return realFetch(NOTES_URL + "/" + encodeURIComponent(n.id), { credentials: "same-origin", headers: { Accept: "application/json" } })
        .then(function (r) {
          return r.json().catch(function () { return {}; }).then(function (j) { return { ok: r.ok, status: r.status, j: j }; });
        })
        .then(function (res) {
          body.textContent = "";
          if (res.ok && res.j.note) {
            var doc = el("div", "cbm-hdr__notebody");
            build(doc, res.j.note.body || []);
            body.appendChild(doc);
            return;
          }
          var words = res.status === 404 || res.status === 409 ? (res.j.detail || "This release note does not exist or you do not have access to it.")
            : "Release notes could not load.";
          body.appendChild(el("p", null, words));
          if (res.status !== 404 && res.status !== 409) {
            var again = el("button", "cbm-hdr__helpbtn", "Try again");
            again.type = "button";
            again.addEventListener("click", function () { get(); });
            body.appendChild(again);
          }
        })
        .catch(function () {
          body.textContent = "";
          body.appendChild(el("p", null, "Release notes could not load."));
          var again = el("button", "cbm-hdr__helpbtn", "Try again");
          again.type = "button";
          again.addEventListener("click", function () { get(); });
          body.appendChild(again);
        });
    }
    get();
    return d;
  }

  // --- Help completed (UI_HELP): the assistant and the two forms ------------
  function helpOn() { return document.body.classList.contains("cbm-ui-help"); }
  function appNameNow() {
    var a = document.querySelector(".cbm-hdr__app");
    return a ? a.textContent : document.title;
  }
  function chat() {
    var box = el("div", "cbm-hdr__chat");
    var log = el("div", "cbm-hdr__chatlog");
    log.setAttribute("aria-live", "polite");
    var form = el("form", "cbm-hdr__chatform");
    var q = el("textarea", "cbm-hdr__chatq");
    q.rows = 2; q.maxLength = 1000;
    q.id = "cbm-hdr-q";
    q.placeholder = "Ask about this page";
    var qLabel = el("label", "cbm-hdr__label", "Your question");
    qLabel.htmlFor = "cbm-hdr-q";
    box.appendChild(qLabel);
    var send = el("button", "cbm-hdr__helpbtn", "Ask");
    send.type = "submit";
    form.appendChild(q); form.appendChild(send);
    box.insertBefore(log, qLabel); box.appendChild(form);
    // Help's requests go through the sign-in watch (window.fetch), so an
    // ended sign-in opens Sign in again, never "Not authenticated." (UI-33).
    window.fetch("/api/help/state", { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (st) { if (st && !st.available) log.appendChild(el("p", "cbm-hdr__chatsys", st.words)); })
      .catch(function () {});
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var text = q.value.trim();
      if (!text) { window.CBMDialog.message({ title: "Help", text: "Type a question first." }); return; }
      log.appendChild(el("p", "cbm-hdr__chatme", text));
      q.value = "";
      var wait = el("p", "cbm-hdr__chatsys", "Looking in the guides…");
      log.appendChild(wait);
      window.fetch("/api/help/ask", { method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: text, page: location.pathname, appName: appNameNow() }) })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          wait.remove();
          if (d.answered) log.appendChild(markdown(d.answer));
          else log.appendChild(el("p", "cbm-hdr__chatsys", d.words || "Help could not answer. Try again in a minute."));
          log.scrollTop = log.scrollHeight;
        })
        .catch(function () { wait.textContent = "Help could not answer. Try again in a minute."; });
    });
    return box;
  }
  function reportForm(kind, title, back) {
    var box = el("div");
    box.appendChild(el("p", null, kind === "defect"
      ? "Say what you were doing, what you expected, and what happened instead. The page, the version and the time are sent with it."
      : "Say what you would like the application to do, and why it would help. The page you are on is sent with it."));
    var t = el("textarea", "cbm-hdr__chatq");
    t.rows = 6; t.maxLength = 4000;
    t.id = "cbm-hdr-report";
    var tLabel = el("label", "cbm-hdr__label", kind === "defect" ? "What happened" : "What you would like");
    tLabel.htmlFor = "cbm-hdr-report";
    box.appendChild(tLabel);
    box.appendChild(t);
    var sending = false;
    window.CBMDialog.open({
      title: title, body: box, size: "large",
      dirty: function () { return !sending && !!t.value.trim(); },
      onClose: function () { if (back) back(); },
      actions: [{ label: "Send", main: true, keepOpen: true, run: function (d, b) {
        if (sending) return false;
        if (!t.value.trim()) { d.say("Write what you want to tell us first."); t.focus(); return false; }
        sending = true;
        return realFetch("/healthz", { headers: { Accept: "application/json" } })
          .then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; })
          .then(function (h) {
            return window.fetch("/api/help/report", { method: "POST", credentials: "same-origin",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ kind: kind, text: t.value.trim(), page: location.pathname + location.search,
                                     version: h.version || "", browser: navigator.userAgent.slice(0, 290) }) });
          })
          .then(function (r) {
            if (!r.ok) { sending = false; d.say("That could not be sent. Try again in a minute."); return false; }
            // A success with nothing to decide shows on the pressed button,
            // then the form closes back to Help (UI-18; Doug, audit question 11).
            window.CBMDialog.done(b, "Sent");
            setTimeout(function () { d.close(); }, 2000);
            return false;
          });
      } }],
    });
  }

  // The central report form (CS10) lives in its own script, loaded the first
  // time it is wanted, as the sign-in pop-up is.
  var reportLoading = null;
  // The chapter's REPORT_DETAIL switch, read with /reporting/api/state (#121).
  var reportDetail = false;
  // Production and Testing: the form asks where the report goes (#169).
  var reportSystems = false;
  function loadReportForm() {
    if (window.CBMReport) return Promise.resolve();
    if (reportLoading) return reportLoading;
    reportLoading = new Promise(function (resolve, reject) {
      var css = document.createElement("link");
      css.rel = "stylesheet"; css.href = "/shared/reportform.css";
      document.head.appendChild(css);
      var s = document.createElement("script");
      s.src = "/shared/reportform.js";
      s.onload = function () { resolve(); };
      s.onerror = function () { reportLoading = null; reject(new Error("load")); };
      document.head.appendChild(s);
    });
    return reportLoading;
  }
  function centralReport(kind, back) {
    loadReportForm().then(function () {
      window.CBMReport.open({ kind: kind, app: appNameNow(), detail: reportDetail,
        destinations: reportSystems, onClose: back });
    }, function () {
      window.CBMDialog.message({ title: "Report a problem or idea",
        text: "The report form could not load. Check your connection, then open Help again." })
        .then(function () { if (back) back(); });
    });
  }

  function about(back) {
    return Promise.all([
      loadMe(),
      realFetch("/healthz", { headers: { Accept: "application/json" } })
        .then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }),
    ]).then(function (res) {
      var u = res[0] || {}, h = res[1] || {};
      var rows = [
        ["Signed in as", (u.name || "") + (u.userName ? " (" + u.userName + ")" : "")],
        ["Email", u.email || "Not set"],
        ["Training sign-in", u.training ? "Yes" : "No"],
        ["Administrator", u.isAdmin ? "Yes" : "No"],
        ["Teams", (u.teams || []).join("\n") || "None"],
        ["Chapter", u.chapter || org()],
        ["Version", h.version || "Unknown"],
        ["Release", h.releaseTag || "Not a tagged release"],
        ["System", ({ production: "Production", test: "Test", dev: "Development" })[h.environment] || h.environment || "Unknown"],
        ["Page", location.pathname + location.search],
        ["Time", timeNow()],
        ["Browser", navigator.userAgent],
      ];
      // Each label above its value (UI-24).
      var table = el("dl", "cbm-hdr__about");
      rows.forEach(function (r) {
        var pair = el("div", "cbm-hdr__aboutrow");
        pair.appendChild(el("dt", null, r[0]));
        pair.appendChild(el("dd", null, r[1]));
        table.appendChild(pair);
      });
      var text = rows.map(function (r) { return r[0] + ": " + r[1]; }).join("\n");
      window.CBMDialog.open({
        title: "About", body: table, close: "Close",
        onClose: function () { if (back) back(); },
        actions: [{ label: "Copy all", keepOpen: true, run: function (d, b) {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            return navigator.clipboard.writeText(text).then(function () { window.CBMDialog.done(b, "Copied"); return false; },
              function () { d.say("Your browser did not allow the copy. Select the text and copy it by hand."); return false; });
          }
          d.say("Your browser did not allow the copy. Select the text and copy it by hand.");
          return false;
        } }],
      });
    });
  }

  // --- Moving around (UI-30, Doug 12-10-26) -----------------------------------
  // The home page opens each application in its own tab, reused. Inside an
  // application every page opens in the same tab, with "← Back to …" naming
  // where it returns; a client, partner or funder engagement record opens in
  // its own tab with only Close. Back is the browser's own history, so the
  // page returns exactly as it was; the scroll position is kept too.
  var HOME_TAB = "cbm-home";
  var TRAIL = "cbm.trail";
  var ENGAGEMENT = /^\/(mentorsessions|partnersessions|sponsorsessions)\/record\//;

  // Home closes this application's tab and makes the home tab active (Doug,
  // 12-10-26). A browser lets a page close only a tab another page opened:
  // an application opened from the home page closes; one opened some other
  // way (a bookmark) shows the home tab if there is one, else opens home here.
  // With no home page to go to, this tab becomes it and is never closed: the
  // member who had closed the home tab was left with no page at all (#172).
  // A tab keeps its name when it moves on to another page, so the name alone
  // does not make it the home page: it must be showing it.
  function showsHome(w) {
    try { return w !== window && !w.closed && w.name === HOME_TAB && /^\/(index\.html)?$/.test(w.location.pathname); }
    catch (e) { return false; }
  }
  function goHome() {
    var home = window.opener && showsHome(window.opener) ? window.opener : null;
    if (!home) {
      try {
        var w = window.open("", HOME_TAB);
        var blank = true;
        try { blank = !w || !w.location.href || w.location.href === "about:blank"; } catch (e) { blank = false; }
        if (w && !blank) home = showsHome(w) ? w : null;
        else if (w && blank) { try { w.close(); } catch (e) { /* none */ } }
      } catch (e) { home = null; }
    }
    if (!home) { location.href = "/"; return; }
    try { home.focus(); } catch (e) { /* the browser decides */ }
    window.close();
  }

  function readTrail() {
    try { return JSON.parse(sessionStorage.getItem(TRAIL) || "[]") || []; } catch (e) { return []; }
  }
  function writeTrail(t) {
    try { sessionStorage.setItem(TRAIL, JSON.stringify(t.slice(-20))); } catch (e) { /* memory only */ }
  }
  // The trail of pages in this tab: a new page is pushed, a reload changes
  // nothing, a return (Back) pops.
  // A page reached from a link on the last page is pushed after it; a page
  // reached any other way (an address typed, a bookmark, a new tab) starts a
  // new trail, so Back never names the last application merely visited
  // (page audit Shared pieces 17a).
  function cameFrom() {
    try {
      var r = new URL(document.referrer);
      return r.origin === location.origin ? r.pathname + r.search : null;
    } catch (e) { return null; }
  }
  function stepTrail(name) {
    var here = location.pathname + location.search;
    var t = readTrail();
    if (t.length && t[t.length - 1].url === here) { t[t.length - 1].name = name; }
    else if (t.length > 1 && t[t.length - 2].url === here) { t.pop(); }
    else if (t.length && cameFrom() === t[t.length - 1].url) { t.push({ url: here, name: name }); }
    else { t = [{ url: here, name: name }]; }
    writeTrail(t);
    return t;
  }
  function backButton() {
    if (ENGAGEMENT.test(location.pathname)) {
      var close = el("button", "cbm-hdr__back", "Close");
      close.type = "button";
      close.addEventListener("click", function () {
        window.close();
        // A tab the page did not open cannot be closed by it: go to the list.
        setTimeout(function () {
          location.href = "/" + location.pathname.split("/")[1] + "/";
        }, 300);
      });
      return close;
    }
    var t = readTrail();
    var prev = t.length > 1 ? t[t.length - 2] : null;
    if (!prev) return null;
    var b = el("button", "cbm-hdr__back", "\u2190 Back to " + prev.name);
    b.type = "button";
    b.addEventListener("click", function () {
      if (document.referrer && history.length > 1) history.back();
      else location.href = prev.url;
    });
    return b;
  }

  // Inside an application, a page that would open in a tab of its own opens
  // in this tab, except an engagement record. The home page keeps opening
  // applications in their own tabs.
  var realOpen = window.open;
  window.open = function (url, name, features) {
    try {
      if (isStaffPage() && !isHome() && url && name && name !== "_blank" && !features) {
        var u = new URL(url, location.href);
        if (u.origin === location.origin && !ENGAGEMENT.test(u.pathname)) {
          location.assign(u.pathname + u.search + u.hash);
          return window;
        }
      }
    } catch (e) { /* fall through */ }
    return realOpen.apply(window, arguments);
  };

  // The scroll position of each page in this tab, put back on return.
  function keepScroll() {
    var key = "cbm.scroll." + location.pathname + location.search;
    window.addEventListener("pagehide", function () {
      try { sessionStorage.setItem(key, String(window.scrollY)); } catch (e) { /* none */ }
    });
    var y = 0;
    try { y = +sessionStorage.getItem(key) || 0; } catch (e) { y = 0; }
    if (y) setTimeout(function () { window.scrollTo(0, y); }, 700);
  }

  // --- the bar -----------------------------------------------------------------
  function ownHeader() {
    var h = document.querySelector("body > header, main > header, .cbm-container > header");
    if (h && !h.classList.contains("cbm-hdr")) return h;
    var c = document.querySelector("[class$='__header'], [class*='__header '], [class$='__topbar'], [class*='__topbar ']");
    return c && !c.closest(".cbm-hdr") ? c : null;
  }
  // A title made of parts, such as a course's name and its Draft tag, reads
  // "Analytics — building metrics and pages · Draft", never run together.
  function titleOf(node) {
    return Array.prototype.map.call(node.childNodes, function (n) { return (n.textContent || "").trim(); })
      .filter(Boolean).join(" · ");
  }
  function appName(h) {
    var t = h ? h.querySelector("h1") : null;
    if (t && t.textContent.trim()) return titleOf(t);
    var title = document.title || "";
    var parts = title.split(/\s+[—·|-]\s+/);
    return parts.length > 1 ? parts[parts.length - 1] : title;
  }
  // A "Signed in as …" line anywhere on the page, not only in its header
  // (My Profile draws one beside Save changes): the menu says who is
  // signed in, so the line folds away.
  function foldSignedInLines() {
    Array.prototype.forEach.call(document.body.querySelectorAll("*"), function (n) {
      if (n.closest(".cbm-hdr, dialog, .cbm-dlg")) return;
      var first = n.firstChild;
      if (first && first.nodeType === 3 && /^\s*Signed in as\b/.test(first.nodeValue)) n.classList.add("cbm-hdr-folded");
    });
  }
  function foldOwnHeader(h) {
    foldSignedInLines();
    if (!h) return;
    h.querySelectorAll("h1, [class*='__sub'], [class$='-sub']").forEach(function (n) { n.classList.add("cbm-hdr-folded"); });
    // The page's own ways home and out fold away: the bar has Home, and the
    // menu has Sign Out. "Portal" is the old name for Home (page audit).
    var HOMEWARD = /^\s*(Sign out|Home|Portal|All my courses)\s*$/i;
    h.querySelectorAll("button, a").forEach(function (b) {
      if (HOMEWARD.test(b.textContent)) b.classList.add("cbm-hdr-folded");
    });
    // The "Signed in as" corner folds, but never an action it holds, such as
    // Event Administration's Website preview (page audit Shared pieces 10):
    // with an action left in it, only the sign-in words fold.
    h.querySelectorAll("*").forEach(function (n) {
      if (n.children.length === 0 && /^\s*Signed in as\b/.test(n.textContent)) {
        var corner = n.closest("[class*='__user'], [class*='__who'], [class*='usercorner'], [class*='header-user']") || n;
        var acts = Array.prototype.some.call(corner.querySelectorAll("button, a"), function (b) {
          return !b.classList.contains("cbm-hdr-folded") && !b.closest(".cbm-training-slot");
        });
        (acts ? n : corner).classList.add("cbm-hdr-folded");
      }
    });
    h.querySelectorAll(".cbm-training-slot").forEach(function (s) { s.classList.add("cbm-hdr-folded"); });
    var left = Array.prototype.some.call(h.querySelectorAll("input, select, button, a, [role='tab']"), function (n) {
      return !n.closest(".cbm-hdr-folded");
    });
    if (!left) h.classList.add("cbm-hdr-folded");
  }
  function drawBar() {
    var h = ownHeader();
    var bar = el("header", "cbm-hdr");
    var names = el("div", "cbm-hdr__names");
    names.appendChild(el("span", "cbm-hdr__org", org()));
    names.appendChild(el("span", "cbm-hdr__app", appName(h)));
    bar.appendChild(names);
    var back = backButton();
    var right = el("div", "cbm-hdr__right");
    // An engagement record's tab carries only Close (UI-30), on the right
    // where Home sits elsewhere, so it never reads as a stray button (Doug,
    // 12-11-26). Every other page has Back at the top left and Home here.
    if (ENGAGEMENT.test(location.pathname)) {
      if (back) { back.className = "cbm-hdr__home cbm-hdr__close"; right.appendChild(back); }
    } else {
      if (back) bar.insertBefore(back, names);
      var home = el("a", "cbm-hdr__home", "Home");
      home.href = "/";
      // Home switches to the home page's own tab (UI-30), never turning this
      // application's tab into a second home page.
      home.addEventListener("click", function (e) {
        e.preventDefault();
        goHome();
      });
      right.appendChild(home);
    }
    var wrap = el("div", "cbm-hdr__menuwrap");
    var btn = el("button", "cbm-hdr__me");
    btn.type = "button";
    btn.setAttribute("aria-haspopup", "menu");
    btn.setAttribute("aria-expanded", "false");
    var av = el("span", "cbm-hdr__avatar", "");
    av.setAttribute("aria-hidden", "true");
    var nm = el("span", "cbm-hdr__name", "");
    btn.appendChild(av); btn.appendChild(nm); btn.appendChild(el("span", "cbm-hdr__caret", "▾"));
    var menu = el("div", "cbm-hdr__menu");
    menu.hidden = true;
    wrap.appendChild(btn); wrap.appendChild(menu);
    right.appendChild(wrap);
    bar.appendChild(right);
    btn.addEventListener("click", function (ev) {
      ev.stopPropagation();
      if (menuOpen) { shutMenu(); return; }
      fillMenu(menu, { appItems: appItems() });
      menu.hidden = false;
      btn.setAttribute("aria-expanded", "true");
      menuOpen = { wrap: wrap, menu: menu, button: btn };
      var first = menu.querySelector(".cbm-hdr__item");
      if (first) first.focus();
    });
    document.body.insertBefore(bar, document.body.firstChild);
    foldOwnHeader(h);
    // A page that names itself after it loads (Client Management fills its
    // title from its settings) is followed, so the bar never shows a
    // placeholder such as "Sessions".
    var own = h ? h.querySelector("h1") : null;
    if (own) {
      new MutationObserver(function () {
        var name = titleOf(own);
        if (name) {
          bar.querySelector(".cbm-hdr__app").textContent = name;
          // The trail remembers the page by the name it settles on, so the
          // next page's Back names it rightly ("Back to Client Management").
          var tr = readTrail(), here = location.pathname + location.search;
          if (tr.length && tr[tr.length - 1].url === here) { tr[tr.length - 1].name = name; writeTrail(tr); }
        }
      }).observe(own, { childList: true, characterData: true, subtree: true });
    }
    function paintMe() {
      if (!me) return;
      nm.textContent = me.name;
      av.textContent = initials(me.name);
      if (me.training) btn.classList.add("cbm-hdr__me--training");
    }
    loadMe().then(paintMe);
  }

  // --- Drafts waiting to be saved (UI-28, with UI_PILOT on) -----------------
  // A compact reminder (UI-19) under the header: each record with unsaved
  // changes and a button that opens its Edit pop-up with the draft restored.
  // Dismiss throws the drafts away, and asks first.
  function draftsReminder() {
    if (!document.body.classList.contains("cbm-ui-pilot")) return;
    realFetch("/api/portal/drafts", { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        var list = (d && d.drafts) || [];
        var here = location.pathname;
        list = list.filter(function (x) { return x.url && x.url.split("#")[0] !== here; });
        if (!list.length) return;
        var bar = el("div", "cbm-training-bar cbm-hdr__drafts");
        bar.setAttribute("role", "region");
        bar.setAttribute("aria-label", "Unsaved changes");
        var row = el("div", "cbm-training-bar__row");
        var text = el("div", "cbm-training-bar__text");
        text.appendChild(el("strong", null, "You have unsaved changes on " +
          (list.length === 1 ? "1 record: " : list.length + " records: ")));
        row.appendChild(text);
        var acts = el("div", "cbm-training-bar__acts");
        list.slice(0, 5).forEach(function (x) {
          var b = el("button", "cbm-button cbm-button--secondary", x.name || "A record");
          b.type = "button";
          b.addEventListener("click", function () {
            location.href = x.url.split("#")[0] + "?edit=1#details";
          });
          acts.appendChild(b);
        });
        var dis = el("button", "cbm-button cbm-button--secondary", "Dismiss");
        dis.type = "button";
        dis.addEventListener("click", function () {
          if (!window.CBMDialog) return;
          window.CBMDialog.confirm({ title: "Discard unsaved changes?",
            text: "The changes you did not save on " + (list.length === 1 ? "1 record" : list.length + " records") +
              " will be thrown away.", confirm: "Discard changes", danger: true })
            .then(function (yes) {
              if (!yes) return;
              Promise.all(list.map(function (x) {
                return realFetch("/api/portal/drafts/" + encodeURIComponent(x.kind) + "/" + encodeURIComponent(x.id),
                  { method: "DELETE", credentials: "same-origin" }).catch(function () {});
              })).then(function () { bar.remove(); });
            });
        });
        acts.appendChild(dis);
        row.appendChild(acts);
        bar.appendChild(row);
        var after = document.querySelector(".cbm-hdr") || document.querySelector("header");
        if (after && after.parentNode) after.parentNode.insertBefore(bar, after.nextSibling);
        else document.body.insertBefore(bar, document.body.firstChild);
      })
      .catch(function () {});
  }

  function start() {
    if (!isStaffPage()) return;
    if (isHome()) {
      try { window.name = HOME_TAB; } catch (e) { /* none */ }
      writeTrail([]);
    } else {
      stepTrail(appName(ownHeader()));
      keepScroll();
      // A page the browser restores as it was (Back) runs no script again:
      // step the trail back to it here.
      window.addEventListener("pageshow", function (e) {
        if (!e.persisted) return;
        var app = document.querySelector(".cbm-hdr__app");
        stepTrail(app ? app.textContent : document.title);
      });
    }
    if (!isHome()) drawBar();
    else loadMe();
    draftsReminder();
    setInterval(keepAlive, KEEPALIVE_MS);
  }

  window.CBMHeader = { fillMenu: fillMenu, help: help, about: about, me: function () { return me; },
                       load: loadMe, initials: initials };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
