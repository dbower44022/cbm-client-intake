/* The new home page (HOME_V2; phase 1 the frame, phase 2 Today and My
   clients, phase 3 Reminders, was Needs you). Plan:
   prds/home-page-plan.md § 4 and § 8; look: /shared/panel.css.

   app.js keeps sign-in, the session, the ?next= redirect and the birthday
   overlay, and calls CBMHome.render(data, hooks) instead of drawing today's
   tiles when the session payload says `homeV2`. Today's events rail and
   analytics panel are MOVED into At the chapter by element id, so their code
   in app.js runs unchanged. Nothing today's page offers disappears.

   Sections (§ 4.1, in order): Today, Reminders, My clients, At the chapter,
   then the public pages. The server says which ones this member is entitled
   to (`home.sections`); each frame stands or fails on its own. A member may
   collapse any frame from its header and hide it; the choice is the
   preference `home.sections` = {collapsed: [...], hidden: [...]}. */
(function () {
  "use strict";

  var PREF_URL = "/api/portal/preferences/home.sections";

  //: The frames, in the plan's order. `note` is the one plain line a frame
  //: shows while it has nothing to show yet.
  var FRAMES = [
    // Chapter News, first (§ 4.1; phase 5). It cannot be hidden while an
    // item to acknowledge waits (§ 4.3).
    { key: "news", title: "Chapter News", col: "main", note: "" },
    { key: "today", title: "Today", col: "today",
      note: "Your sessions for today will show here." },
    { key: "needs", title: "Reminders", col: "main",
      note: "No reminders right now." },
    { key: "clients", title: "My clients", col: "main", link: { title: "Open Client Management", url: "/mentorsessions/", target: "cbm-mentorsessions" },
      note: "Your active clients will show here." },
    { key: "chapter", title: "At the chapter", col: "main",
      note: "The chapter's numbers are not available at the moment." },
    { key: "events", title: "Upcoming events", col: "rail",
      note: "There are no upcoming events to show." },
    { key: "pages", title: "Public pages", col: "rail",
      note: "There are no public pages on this deployment." },
    // The Analytics dashboard, at the end (phase 4, answer 5). It self-gates:
    // the frame is left out when the dashboard does not come up.
    { key: "analytics", title: "Analytics", col: "main", note: "",
      link: { title: "Open Analytics", url: "/analytics/", target: "cbm-analytics" } },
  ];

  var state = { prefs: { collapsed: [], hidden: [] }, view: null, hooks: {}, newsBlocks: false,
                greet: { line: null, now: null, sessions: null, needs: null } };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function org() {
    var m = document.querySelector('meta[name="cbm-org"]');
    return (m && m.content) || "";
  }

  // --- the greeting -----------------------------------------------------------
  function greeting(now) {
    var h = now.getHours();
    return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
  }
  function today(now) {
    return now.toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" });
  }

  // --- the header bar -----------------------------------------------------------
  function appLink(entry) {
    var a = el("a", "home2__app", entry.title);
    a.href = entry.url;
    a.dataset.url = entry.url;      // the attention badges find their app by this
    a.addEventListener("click", function (ev) {
      ev.preventDefault();
      state.hooks.openWindow(entry.url, entry.target || null);
    });
    return a;
  }
  // A drop-down menu in the bar: the directories as one "Directories" menu
  // (Doug, 11-18-26: four links took too much room), and the marketing
  // applications as one "Marketing" menu (Doug, 12-02-26). On a narrow
  // screen a menu opens in place inside the Applications list.
  function directoriesMenu(dirs) { return dropMenu("Directories", "home2Dirs", dirs); }

  //: The marketing applications, shown as one "Marketing" menu in the bar,
  //: sorted by title (Doug, 12-02-26). Matched by address, so a renamed
  //: application stays in its menu.
  var MARKETING_URLS = ["/ambassador/", "/ambassador/review/", "/news/", "/events/",
                        "/campaigns/", "/ops/"];

  function dropMenu(title, id, entries) {
    var d = dropShell(title, id);
    entries.forEach(function (e) {
      var a = appLink(e);
      a.addEventListener("click", function () { d.shut(); });
      d.menu.appendChild(a);
    });
    return d.wrap;
  }

  // The button and the empty menu every drop-down shares; the caller fills
  // `menu`. A click outside or Escape closes it.
  function dropShell(title, id) {
    var wrap = el("div", "home2__dirs");
    var btn = el("button", "home2__app home2__dirbtn");
    btn.type = "button";
    btn.appendChild(document.createTextNode(title + " "));
    btn.appendChild(el("span", "home2__caret", "▾")).setAttribute("aria-hidden", "true");
    btn.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-controls", id);
    var menu = el("div", "home2__dirmenu");
    menu.id = id;
    menu.hidden = true;
    function shut() { menu.hidden = true; btn.setAttribute("aria-expanded", "false"); }
    btn.addEventListener("click", function () {
      var open = menu.hidden;
      menu.hidden = !open;
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("click", function (ev) { if (!wrap.contains(ev.target)) shut(); });
    wrap.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && !menu.hidden) { shut(); btn.focus(); }
    });
    wrap.appendChild(btn);
    wrap.appendChild(menu);
    return { wrap: wrap, btn: btn, menu: menu, shut: shut };
  }

  // --- one row, always (Doug, option B, 12-02-26) ------------------------------
  // The bar never wraps. On a wide screen the applications that do not fit
  // on the row move, from the right, into a "More" menu at its end, and come
  // back as the row widens; a menu (Marketing, Directories) moves whole and
  // shows its applications under its name. Below 720px the Applications
  // menu lists everything, as before. Re-measured when the bar changes size
  // (a window resize or a new text size) and when the fonts arrive.
  function priorityNav(nav, items, menuBtn) {
    var more = dropShell("More", "home2More");
    more.wrap.classList.add("home2__more");
    more.wrap.style.display = "none";
    nav.appendChild(more.wrap);
    function visible() {
      return Array.prototype.filter.call(nav.children, function (c) { return c.style.display !== "none"; });
    }
    function fits() {
      var v = visible();
      if (v.length < 2) return true;
      var top = v[0].getBoundingClientRect().top;
      return v.every(function (c) { return Math.abs(c.getBoundingClientRect().top - top) < 4; });
    }
    var busy = false;
    function fit() {
      if (busy || !nav.isConnected) return;
      busy = true;
      try {
        items.forEach(function (i) { i.node.style.display = ""; });
        more.wrap.style.display = "none";
        more.shut();
        more.menu.innerHTML = "";
        if (getComputedStyle(menuBtn).display !== "none") return;   // narrow: the Applications menu
        if (fits()) return;
        more.wrap.style.display = "";
        var moved = [];
        for (var n = items.length - 1; n >= 0 && !fits(); n--) {
          items[n].node.style.display = "none";
          moved.unshift(items[n]);
        }
        moved.forEach(function (i) {
          if (i.group) more.menu.appendChild(el("span", "home2__morehead", i.group));
          i.entries.forEach(function (e) {
            var a = appLink(e);
            if (i.group) a.classList.add("home2__app--sub");
            a.addEventListener("click", function () { more.shut(); });
            more.menu.appendChild(a);
          });
        });
      } finally { busy = false; }
    }
    return fit;
  }

  // The member's text size (Doug, 11-18-26, option A): /shared/textsize.js
  // applies it on every application page; this is where it is chosen.
  function textSizeControl() {
    var ts = window.CBMTextSize;
    if (!ts) return null;
    var label = el("label", "home2__textsize");
    label.appendChild(document.createTextNode("Text size "));
    var sel = el("select");
    sel.id = "home2TextSize";
    ts.sizes.forEach(function (o) {
      var opt = el("option", null, o.label);
      opt.value = o.key;
      sel.appendChild(opt);
    });
    sel.value = ts.get();
    sel.addEventListener("change", function () {
      message("");
      setTimeout(function () { if (state.fitNav) state.fitNav(); }, 0);
      ts.set(sel.value).catch(function (e) {
        message("Your text size applies on this screen but was not saved: " + e.message + ".");
      });
    });
    label.appendChild(sel);
    return label;
  }

  function header(data) {
    var bar = el("header", "home2__bar");
    bar.appendChild(el("span", "home2__org", org()));

    var menu = el("button", "cbm-action--second home2__menu", "Applications");
    menu.type = "button";
    menu.setAttribute("aria-expanded", "false");
    menu.setAttribute("aria-controls", "home2Nav");
    menu.addEventListener("click", function () {
      var open = !bar.classList.contains("home2__bar--open");
      bar.classList.toggle("home2__bar--open", open);
      menu.setAttribute("aria-expanded", open ? "true" : "false");
    });
    bar.appendChild(menu);

    var nav = el("nav", "home2__nav");
    nav.id = "home2Nav";
    nav.setAttribute("aria-label", "Applications");
    // The marketing applications go into one menu, where the first of them
    // stood, when the member has two or more; a single one stays a link.
    // Client Management comes first, so it is the last to move under More
    // (Doug, 12-03-26); the rest keep the server's order.
    var apps = (data.apps || []).slice();
    var cmAt = apps.map(function (a) { return a.url; }).indexOf("/mentorsessions/");
    if (cmAt > 0) apps.unshift(apps.splice(cmAt, 1)[0]);
    var mkt = apps.filter(function (a) { return MARKETING_URLS.indexOf(a.url) >= 0; });
    var grouped = mkt.length >= 2;
    var placed = false;
    var items = [];      // what the bar shows, in order, for the More menu
    apps.forEach(function (a) {
      if (grouped && MARKETING_URLS.indexOf(a.url) >= 0) {
        if (placed) return;
        placed = true;
        var sorted = mkt.slice().sort(function (x, y) { return x.title.localeCompare(y.title); });
        var m = dropMenu("Marketing", "home2Marketing", sorted);
        nav.appendChild(m);
        items.push({ node: m, group: "Marketing", entries: sorted });
        return;
      }
      var link = appLink(a);
      nav.appendChild(link);
      items.push({ node: link, group: null, entries: [a] });
    });
    if (!nav.children.length && !(data.directories || []).length) {
      nav.appendChild(el("span", "home2__who", "No applications are open to you yet."));
    }
    bar.appendChild(nav);
    state.fitNav = items.length ? priorityNav(nav, items, menu) : function () {};
    // Directories is locked at the end of the row, after More, and never
    // moves under it (Doug, 12-03-26).
    if ((data.directories || []).length) nav.appendChild(directoriesMenu(data.directories));

    // The member's own things in one menu under their name (Doug, option B,
    // 12-02-26): the CRM and documentation links, the text size (or My
    // settings, while it is on) and Sign out.
    var me = el("div", "home2__me");
    var acct = dropShell(data.user.name || data.user.userName, "home2Account");
    acct.wrap.classList.add("home2__account");
    acct.menu.classList.add("home2__dirmenu--right");
    function outLink(title, url) {
      var a = el("a", "home2__app", title);
      a.href = url; a.target = "_blank"; a.rel = "noopener";
      a.addEventListener("click", function () { acct.shut(); });
      acct.menu.appendChild(a);
    }
    if (data.docsUrl) outLink("{{abbr}} Documentation", data.docsUrl);
    // Text size lives in My settings while that page is on (Doug, 12-03-26,
    // after stop 1); the menu keeps it only where My settings is off, so a
    // member always has one place to choose it.
    var size = (data.home && data.home.memberSettings) ? null : textSizeControl();
    if (size) acct.menu.appendChild(size);
    // The Training center (prds/training-center-plan.md, decision 9), above
    // My settings, while Training courses and the Training center are on.
    if (data.home && data.home.trainingCenter) {
      var tc = el("a", "home2__app", "Training center");
      tc.href = "/courses/"; tc.target = "cbm-courses";
      tc.addEventListener("click", function () { acct.shut(); });
      acct.menu.appendChild(tc);
    }
    // My settings (prds/member-settings-plan.md), above Sign out, only while
    // MEMBER_SETTINGS is on. Opened in its own named tab, as every app is.
    if (data.home && data.home.memberSettings) {
      var mine = el("a", "home2__app", "My settings");
      mine.href = "/mysettings/"; mine.target = "cbm-mysettings";
      mine.addEventListener("click", function () { acct.shut(); });
      acct.menu.appendChild(mine);
    }
    var out = el("button", "cbm-action--second home2__signout", "Sign out");
    out.type = "button";
    out.addEventListener("click", function () { state.hooks.signOut(); });
    acct.menu.appendChild(out);
    // UI-30 (with UI_HEADER on): the shared menu in UI-30's order, Help, My
    // Settings and Sign Out, with the member's initials before their name.
    if (window.CBMHeader && document.body.classList.contains("cbm-ui-header")) {
      var who = data.user.name || data.user.userName;
      var av = el("span", "cbm-hdr__avatar", window.CBMHeader.initials(who));
      av.setAttribute("aria-hidden", "true");
      acct.btn.insertBefore(av, acct.btn.firstChild);
      var refill = function () {
        window.CBMHeader.fillMenu(acct.menu, { signOut: function () { state.hooks.signOut(); } });
      };
      refill();
      window.CBMHeader.load().then(refill);
      acct.btn.addEventListener("click", refill);
      acct.menu.addEventListener("click", function (ev) {
        if (ev.target.closest(".cbm-hdr__item")) acct.shut();
      });
    }
    me.appendChild(acct.wrap);
    bar.appendChild(me);
    return bar;
  }

  // The Reminders panel's Training center link (prds/training-center-plan.md
  // decision 11, phase 3): in the panel's heading, where My clients keeps
  // Open Client Management, so it is found without sitting among the rows.
  // Only while Training courses and the Training center are both on; course
  // rows still open the course.
  function needsLink(f, home) {
    if (f.key !== "needs" || !home.trainingCenter) return f;
    var copy = {};
    Object.keys(f).forEach(function (k) { copy[k] = f[k]; });
    copy.link = { title: "Training center", url: "/courses/", target: "cbm-courses" };
    return copy;
  }

  // --- a frame ----------------------------------------------------------------
  function frame(f) {
    var sec = el("section", "cbm-panel home2__frame");
    sec.dataset.section = f.key;
    var hid = "home2h-" + f.key, bid = "home2b-" + f.key;
    sec.setAttribute("aria-labelledby", hid);

    var head = el("div", "cbm-panel__head");
    var h = el("h2", "cbm-panel__title", f.title); h.id = hid;
    head.appendChild(h);

    if (f.link) {
      var go = el("a", "home2__headlink", f.link.title);
      go.href = f.link.url;
      go.addEventListener("click", function (ev) {
        ev.preventDefault();
        state.hooks.openWindow(f.link.url, f.link.target);
      });
      head.appendChild(go);
    }

    var fold = el("button", "cbm-action--quiet");
    fold.type = "button";
    fold.setAttribute("aria-controls", bid);
    fold.appendChild(el("span", "home2__caret", "▾")).setAttribute("aria-hidden", "true");
    fold.appendChild(el("span", "home2__foldword"));
    fold.addEventListener("click", function () {
      toggleList("collapsed", f.key, !sec.classList.contains("cbm-panel--collapsed"));
      apply(); save();
    });
    head.appendChild(fold);

    var hide = el("button", "cbm-action--quiet", "Hide");
    hide.type = "button";
    hide.setAttribute("aria-label", "Hide " + f.title);
    hide.addEventListener("click", function () {
      // The button stays (never disabled or hidden); it says why not.
      if (f.key === "news" && state.newsBlocks) {
        message("Chapter News can't be hidden while an item asks you to confirm you have read it.");
        return;
      }
      toggleList("hidden", f.key, true);
      apply(); save();
    });
    head.appendChild(hide);
    sec.appendChild(head);

    var body = el("div", "cbm-panel__body"); body.id = bid;
    sec.appendChild(body);
    sec._body = body; sec._fold = fold; sec._def = f;
    return sec;
  }
  function note(body, text) {
    var p = body.querySelector(".cbm-panel__note");
    if (!p) { p = el("p", "cbm-panel__note"); body.appendChild(p); }
    p.textContent = text;
    return p;
  }

  function fillPages(body, forms) {
    if (!(forms || []).length) { note(body, "There are no public pages on this deployment."); return; }
    // A compact list: the name on the left, the short address on the right
    // (Doug, 12-02-26), so the side column holds it in half the height.
    var ul = el("ul", "home2__pages");
    forms.forEach(function (p) {
      var li = el("li");
      var a = el("a", null, p.title);
      a.href = p.url; a.target = "_blank"; a.rel = "noopener";
      li.appendChild(a);
      if (p.url.indexOf("/") === 0) {
        li.appendChild(el("code", "shortcut", "/" + p.url.replace(/[^a-z0-9]/gi, "").toLowerCase()));
      }
      ul.appendChild(li);
    });
    body.appendChild(ul);
  }

  // --- Today and My clients (phase 2) -------------------------------------------
  // One read as the member (GET /api/portal/home/mentoring: Client
  // Management's own list). CRM stamps are UTC; "today" is the member's own
  // day in this browser, as Client Management's grid decides it.
  var MENTORING_URL = "/api/portal/home/mentoring";
  var CM = "/mentorsessions/";
  //: The status pill's colour for each active status (plan § 5.3; phase 2
  //: question 1: Pending Acceptance waits on the mentor, so amber).
  var PILL = { "Active": "green", "Assigned": "navy",
               "Pending Acceptance": "amber", "On-Hold": "amber" };

  function utc(stamp) {
    if (!stamp) return null;
    var s = String(stamp);
    var d = new Date(s.length <= 10 ? s + "T00:00:00" : s.replace(" ", "T") + "Z");
    return isNaN(d.getTime()) ? null : d;
  }
  function dayKey(d) { return d.getFullYear() * 10000 + (d.getMonth() + 1) * 100 + d.getDate(); }
  function timeText(d) { return d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" }); }
  function dateText(d) { return d.toLocaleDateString(undefined, { month: "short", day: "numeric" }); }
  function whenText(d, now) {
    if (dayKey(d) === dayKey(now)) return "Today " + timeText(d);
    return d.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" }) + ", " + timeText(d);
  }
  function recordUrl(id, tab) {
    return CM + "record/" + encodeURIComponent(id) + (tab ? "?tab=" + tab : "");
  }
  function openRecord(id, tab) {
    state.hooks.openWindow(recordUrl(id, tab), "cbm-rec-mentorsessions-" + id);
  }
  function recordLink(text, id, tab, cls) {
    var a = el("a", cls || null, text);
    a.href = recordUrl(id, tab);
    a.addEventListener("click", function (ev) { ev.preventDefault(); openRecord(id, tab); });
    return a;
  }
  function clearBody(body) { while (body.firstChild) body.removeChild(body.firstChild); }

  function profileLine(data) {
    if (data.profile === "none") {
      return "No mentor profile is linked to your sign-in, so your clients and sessions cannot be shown. "
        + "Ask an administrator to link your profile in Mentor Administration.";
    }
    if (data.profile === "blocked") {
      return "Your sign-in is linked to more than one mentor profile, so your clients and sessions are not shown. "
        + "Ask an administrator to remove the extra links in Mentor Administration.";
    }
    return "";
  }

  function fillToday(body, data, now) {
    clearBody(body);
    var why = profileLine(data);
    if (why) { note(body, why); return 0; }
    var today = [], later = [];
    var weekEnd = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 8);
    (data.sessions || []).forEach(function (s) {
      var d = utc(s.dateStart);
      if (!d) return;
      if (dayKey(d) === dayKey(now)) today.push({ s: s, d: d });
      else if (d > now && d < weekEnd) later.push({ s: s, d: d });
    });
    if (!today.length) note(body, "You have no sessions today.");
    else {
      var ul = el("ul", "cbm-rows home2__today");
      var goldGiven = false;
      today.forEach(function (t) {
        var s = t.s;
        var li = el("li", "cbm-row");
        li.appendChild(el("span", "home2__time", timeText(t.d)));
        var what = el("div", "home2__what");
        what.appendChild(el("div", "cbm-row__name", s.client));
        var sub = [s.name, s.sessionType].filter(function (x) { return x; });
        if (sub.length) what.appendChild(el("div", "home2__sub", sub.join(" · ")));
        li.appendChild(what);
        var acts = el("div", "home2__acts");
        if (s.videoMeetingLink) {
          // The next session to start gets the main button (phase 2 question 3).
          var main = !goldGiven && t.d.getTime() > now.getTime() - 3600 * 1000;
          if (main) goldGiven = true;
          var join = el("a", main ? "cbm-action" : "cbm-action--second", "Join");
          join.href = s.videoMeetingLink; join.target = "_blank"; join.rel = "noopener";
          join.setAttribute("aria-label", "Join the session with " + s.client);
          acts.appendChild(join);
        }
        var open = recordLink("Open", s.recordId, "sessions", "cbm-action--second");
        open.setAttribute("aria-label", "Open " + s.client + " in Client Management");
        acts.appendChild(open);
        li.appendChild(acts);
        ul.appendChild(li);
      });
      body.appendChild(ul);
    }
    if (later.length) {
      var p = el("p", "cbm-panel__note home2__later");
      p.appendChild(document.createTextNode("Coming up: "));
      later.forEach(function (t, i) {
        if (i) p.appendChild(document.createTextNode(" · "));
        p.appendChild(document.createTextNode(
          t.d.toLocaleDateString(undefined, { weekday: "short" }) + " " + timeText(t.d) + " "));
        p.appendChild(recordLink(t.s.client, t.s.recordId, "sessions"));
      });
      body.appendChild(p);
    }
    return today.length;
  }

  function nextSession(c, now) {
    var best = null;
    (c.sessions || []).forEach(function (stamp) {
      var d = utc(stamp);
      if (!d || (d < now && dayKey(d) !== dayKey(now))) return;
      if (!best || d < best) best = d;
    });
    return best;
  }
  function cell(tr, content, sortValue) {
    var td = el("td");
    if (typeof content === "string") td.textContent = content; else td.appendChild(content);
    if (sortValue !== undefined) td.dataset.sort = sortValue;
    tr.appendChild(td);
    return td;
  }

  function fillClients(body, data, now) {
    clearBody(body);
    var why = profileLine(data);
    if (why) { note(body, why); return; }
    var clients = data.clients || [];
    if (!clients.length) { note(body, "You have no active clients."); return; }
    var wrap = el("div", "home2__tablewrap");
    var table = el("table", "home2__clients");
    var thead = el("thead"), hr = el("tr");
    [["client", "Client"], ["status", "Status"], ["last", "Last contact"], ["next", "Next session"]]
      .forEach(function (h) { var th = el("th", null, h[1]); th.dataset.col = h[0]; th.scope = "col"; hr.appendChild(th); });
    thead.appendChild(hr); table.appendChild(thead);
    var tbody = el("tbody");
    clients.forEach(function (c) {
      var tr = el("tr");
      var who = el("span");
      who.appendChild(recordLink(c.name, c.id, null, "home2__client"));
      if (c.coMentor) who.appendChild(el("span", "home2__co", "co-mentor"));
      cell(tr, who, c.name);
      cell(tr, el("span", "cbm-pill cbm-tone--" + (PILL[c.status] || "navy"), c.status || "—"), c.status || "");
      var last = utc(c.lastContact);
      cell(tr, last ? dateText(last) : "—", last ? last.toISOString() : "");
      var nxt = nextSession(c, now);
      cell(tr, nxt ? whenText(nxt, now) : "—", nxt ? nxt.toISOString() : "");
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    wrap.appendChild(table);
    body.appendChild(wrap);
    if (window.CBMGrid && CBMGrid.enhance) {
      CBMGrid.enhance(table, { key: "home.clients", sort: [{ col: "client", dir: "asc" }] });
    }
  }

  function loadMentoring(frames, greetLine, now) {
    var bodies = ["today", "clients"].filter(function (k) { return frames[k]; })
      .map(function (k) { return frames[k]._body; });
    if (!bodies.length) return;
    var read = fetch(MENTORING_URL, { credentials: "same-origin" }).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) {
        if (!r.ok) throw new Error((d && d.detail) || ("the server answered " + r.status));
        return d;
      });
    });
    bodies.forEach(function (b) { if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(b, read); });
    read.then(function (data) {
      if (frames.today) {
        var n = fillToday(frames.today._body, data, now);
        if (data.profile === "found") { state.greet.sessions = n; greetText(); }
      }
      if (frames.clients) fillClients(frames.clients._body, data, now);
    }).catch(function (e) {
      // A failed read empties only these two sections, with a line; the
      // rest of the page stands (§ 4.1).
      bodies.forEach(function (b) {
        clearBody(b);
        note(b, "Your clients and sessions could not be read: " + e.message
          + ". Reload the page to try again.");
      });
    });
  }

  // The greeting's line (§ 4.1): the date, then "2 sessions today", then
  // "5 reminders", each part as its read arrives.
  function greetText() {
    var g = state.greet;
    if (!g.line) return;
    var parts = [today(g.now)];
    if (g.sessions !== null) parts.push(g.sessions + (g.sessions === 1 ? " session" : " sessions") + " today");
    if (g.needs) parts.push(g.needs + (g.needs === 1 ? " reminder" : " reminders"));
    g.line.textContent = parts.join(" · ");
  }

  // --- Reminders (was Needs you; phase 3) --------------------------------------------------------
  // One read (GET /api/portal/home/needs), sorted by the server: most urgent
  // kind first, then the oldest. Each row's link opens the owning
  // application on the record, in its own named tab (ruling 1). Nothing is
  // acted on here: an item leaves when its application resolves it.
  var NEEDS_URL = "/api/portal/home/needs";

  var DISMISS_URL = "/reporting/api/reminders/dismiss";
  var dismissChannel = window.BroadcastChannel ? new BroadcastChannel("cbm-reminders") : null;
  function dropNeed(key) {
    document.querySelectorAll(".home2__need").forEach(function (li) {
      if (li.dataset.dismiss !== key) return;
      li.parentNode.removeChild(li);
      if (typeof state.greet.needs === "number" && state.greet.needs > 0) {
        state.greet.needs -= 1;
        greetText();
        var rc = document.querySelector(".home2__needscount");
        if (rc) { rc.textContent = state.greet.needs ? String(state.greet.needs) : ""; rc.hidden = !state.greet.needs; }
      }
    });
  }
  if (dismissChannel) dismissChannel.onmessage = function (ev) { if (ev.data && ev.data.key) dropNeed(ev.data.key); };
  function dismissNeed(li, key) {
    li.hidden = true;
    fetch(DISMISS_URL, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key: key }),
    }).then(function (r) {
      if (r.ok) { dropNeed(key); if (dismissChannel) dismissChannel.postMessage({ key: key }); return; }
      return r.json().catch(function () { return null; }).then(function (d) {
        throw new Error((d && d.detail) || ("the server answered " + r.status));
      });
    }).catch(function (e) {
      li.hidden = false;
      var text = "The reminder was not dismissed: " + (e && e.message ? e.message : "the server did not answer")
        + ". It stays on the list. Try again in a minute.";
      if (window.CBMDialog && CBMDialog.message) CBMDialog.message({ title: "Not dismissed", text: text });
      else message(text);
    });
  }

  function needRow(it) {
    var li = el("li", "cbm-row home2__need" + (it.urgent ? " cbm-row--urgent" : ""));
    // A click or double click anywhere on the row opens the item, as the
    // bold name does (Doug, 11-20-26). A double click opens it once.
    var lastOpen = 0;
    li.addEventListener("click", function (ev) {
      if (ev.target.closest && ev.target.closest("a")) return;   // the name's own handler
      var now = Date.now();
      if (now - lastOpen < 800) return;
      lastOpen = now;
      state.hooks.openWindow(it.url, it.target || null);
    });
    li.appendChild(el("span", "cbm-kind-chip cbm-tone--" + it.tone, it.chip));
    var what = el("div", "home2__what");
    var a = el("a", "cbm-row__name", it.name);
    a.href = it.url;
    a.addEventListener("click", function (ev) {
      ev.preventDefault();
      var now = Date.now();
      if (now - lastOpen < 800) return;
      lastOpen = now;
      state.hooks.openWindow(it.url, it.target || null);
    });
    what.appendChild(a);
    what.appendChild(el("div", "home2__sub", it.reason));
    li.appendChild(what);
    // A report Reminder (central services, phase 5) is dismissible (UI-19):
    // at once, with no pop-up, here and in every other open tab, and stored
    // on the server so it stays away on every computer until a newer change.
    if (it.dismiss) {
      li.dataset.dismiss = it.dismiss;
      var dis = el("button", "cbm-action--second home2__dismiss", "Dismiss");
      dis.type = "button";
      dis.addEventListener("click", function (ev) {
        ev.stopPropagation();
        dismissNeed(li, it.dismiss);
      });
      li.appendChild(dis);
    }
    return li;
  }

  // How many rows of one kind show before "Show N more" (Doug's option C).
  var NEED_LIMIT = 3;
  var NEED_MORE_WORDS = {
    nocontact: "clients with no contact",
    overdue: "overdue sessions",
    notes: "sessions without notes",
    email: "emails waiting for a reply",
    summary: "meeting summaries to review",
    "new": "newly assigned clients",
    reportq: "questions about your reports",
    report: "report updates",
  };

  // The row under a kind's third row: a real button, never a link, that
  // opens the kind's other rows in place and closes them again.
  function needMore(kind, rows) {
    var extra = rows.slice(NEED_LIMIT);
    var li = el("li", "cbm-row home2__more");
    var btn = el("button", "cbm-action--second home2__morebtn");
    btn.type = "button";
    var closed = "Show " + extra.length + " more " + (NEED_MORE_WORDS[kind] || "reminders");
    btn.textContent = closed;
    btn.setAttribute("aria-expanded", "false");
    btn.addEventListener("click", function () {
      var open = btn.getAttribute("aria-expanded") !== "true";
      extra.forEach(function (r) { r.hidden = !open; });
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      btn.textContent = open ? "Show fewer" : closed;
      // Closing returns the button to just under the kind's third row.
      if (!open && btn.scrollIntoView) btn.scrollIntoView({ block: "nearest" });
    });
    li.appendChild(btn);
    return li;
  }

  function fillNeeds(body, data) {
    clearBody(body);
    var items = data.items || [];
    if (!items.length) note(body, "No reminders right now.");
    else {
      // A member's own rows one to a line; the short staff-queue and course
      // rows two to a line on a wide panel (Doug, 12-02-26).
      var ul = el("ul", "cbm-rows home2__needs");
      var two = el("ul", "cbm-rows home2__needs home2__needs--two");
      // A member's own kinds show NEED_LIMIT rows each, then a button that
      // opens the rest in place (Doug's option C, 12-07-26). Not
      // remembered: every page load starts closed. The counts stay full.
      var groups = {};
      items.forEach(function (it) {
        if (it.kind === "staff" || it.kind === "course") { two.appendChild(needRow(it)); return; }
        var g = groups[it.kind];
        if (!g) { g = groups[it.kind] = { rows: [] }; }
        var li = needRow(it);
        if (g.rows.length >= NEED_LIMIT) li.hidden = true;
        g.rows.push(li);
        ul.appendChild(li);
        g.last = li;
      });
      Object.keys(groups).forEach(function (kind) {
        var g = groups[kind];
        if (g.rows.length > NEED_LIMIT) ul.insertBefore(needMore(kind, g.rows), g.last.nextSibling);
      });
      if (ul.children.length) body.appendChild(ul);
      if (two.children.length) body.appendChild(two);
    }
    var rc = body.closest && body.closest(".home2__frame");
    rc = rc && rc.querySelector(".home2__needscount");
    if (rc) { rc.textContent = items.length ? String(items.length) : ""; rc.hidden = !items.length; }
    if ((data.unavailable || []).length) {
      var p = el("p", "cbm-panel__note home2__partial",
        "Some items could not be read and are not shown. Reload the page to try again.");
      body.appendChild(p);
    }
    return items.length;
  }

  function loadNeeds(frames) {
    if (!frames.needs) { if (state.hooks.badgesFallback) state.hooks.badgesFallback(); return; }
    var body = frames.needs._body;
    var read = fetch(NEEDS_URL, { credentials: "same-origin" }).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) {
        if (!r.ok) throw new Error((d && d.detail) || ("the server answered " + r.status));
        return d;
      });
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(body, read);
    read.then(function (data) {
      state.greet.needs = fillNeeds(body, data);
      greetText();
      // My Email's unread count came from the same inbox run.
      var n = data.unreadTotal;
      if (n && state.hooks.badge) state.hooks.badge("/myemail/", n, n + " unread conversation" + (n === 1 ? "" : "s"));
    }).catch(function (e) {
      // The panel says one line; the rest of the page stands (§ 4.1). The
      // counts go back on the applications in the bar, so none is lost.
      clearBody(body);
      note(body, "Your reminders could not be read: " + e.message + ". Reload the page to try again.");
      if (state.hooks.badgesFallback) state.hooks.badgesFallback();
    });
  }

  // --- At the chapter (phase 4) ----------------------------------------------------
  // One read (GET /api/portal/home/chapter): the chapter's numbers for the
  // calendar year beside the member's own, and where the member is needed.
  var CHAPTER_URL = "/api/portal/home/chapter";
  var STATS = [["clients", "Clients served"], ["sessions", "Sessions held"], ["hours", "Hours mentored"]];

  function num(n) { return Number(n || 0).toLocaleString(); }

  function fillChapter(body, data) {
    clearBody(body);
    var shown = false;
    if (data.chapter) {
      var grid = el("div", "home2__stats");
      STATS.forEach(function (s) {
        var box = el("div", "home2__stat");
        box.appendChild(el("div", "home2__statlabel", s[1] + " in " + data.year));
        var line = el("div", "home2__statline");
        line.appendChild(el("span", "home2__statnum", num(data.chapter[s[0]])));
        if (data.own) line.appendChild(el("span", "home2__statown", "yours " + num(data.own[s[0]])));
        box.appendChild(line);
        grid.appendChild(box);
      });
      body.appendChild(grid);
      shown = true;
    }
    if ((data.asks || []).length) {
      body.appendChild(el("h3", "cbm-label home2__sublabel", "Where you're needed"));
      var ul = el("ul", "cbm-rows home2__asks");
      data.asks.forEach(function (it) { ul.appendChild(needRow({
        tone: "navy", chip: "Calls", name: it.name, reason: it.reason,
        url: it.url, target: it.target, urgent: false })); });
      body.appendChild(ul);
      shown = true;
    }
    if ((data.unavailable || []).length) {
      note(body, shown
        ? "Part of this panel could not be read. Reload the page to try again."
        : "The chapter's numbers could not be read. Reload the page to try again.");
    } else if (!shown) {
      note(body, "The chapter's numbers are not available at the moment.");
    }
  }

  function loadChapter(frames) {
    if (!frames.chapter) return;
    var body = frames.chapter._body;
    var read = fetch(CHAPTER_URL, { credentials: "same-origin" }).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) {
        if (!r.ok) throw new Error((d && d.detail) || ("the server answered " + r.status));
        return d;
      });
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(body, read);
    read.then(function (data) { fillChapter(body, data); }).catch(function (e) {
      clearBody(body);
      note(body, "The chapter's numbers could not be read: " + e.message + ". Reload the page to try again.");
    });
  }

  // The Analytics frame holds today's analytics panel and Upcoming events holds
  // the events rail, each moved in by id (Doug, 11-18-26: separate panels).
  function moveIn(body, id, def) {
    var box = el("div", "home2__chapter");
    var node = document.getElementById(id);
    if (node) box.appendChild(node);
    body.appendChild(box);
    note(body, def.note);
  }

  // --- Chapter News (phase 5) -------------------------------------------------------
  // GET /api/portal/home/news: the member's unread items, in order (the
  // server's news/rules.py decides). Dismiss and I have read this act in
  // place (ruling 1); Past news opens below the list.
  var NEWS_URL = "/api/portal/home/news";

  function readJson(r) {
    return r.json().catch(function () { return null; }).then(function (d) {
      if (!r.ok) throw new Error((d && d.detail) || ("the server answered " + r.status));
      return d;
    });
  }

  function newsAct(sec, it, action, btn) {
    var done = window.CBMBusy && CBMBusy.start ? CBMBusy.start(btn) : function () {};
    message("");
    fetch(NEWS_URL + "/" + encodeURIComponent(it.id) + "/" + action, {
      method: "POST", credentials: "same-origin",
    }).then(readJson).then(function () {
      done();
      var li = btn.closest("li");
      if (li && li.parentNode) li.parentNode.removeChild(li);
      loadNews(sec, true);
    }).catch(function (e) {
      done();
      message("That could not be recorded: " + e.message + ".");
    });
  }

  function pastBlock(sec) {
    var wrap = el("div", "home2__past");
    wrap.hidden = true;
    var toggle = el("button", "cbm-action--quiet home2__pastbtn", "Past news");
    toggle.type = "button";
    toggle.setAttribute("aria-expanded", "false");
    toggle.addEventListener("click", function () {
      var open = wrap.hidden;
      wrap.hidden = !open;
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      toggle.textContent = open ? "Hide past news" : "Past news";
      if (open) loadPast(wrap);
    });
    sec._pastToggle = toggle;
    return { toggle: toggle, wrap: wrap };
  }

  function loadPast(wrap) {
    clearBody(wrap);
    var read = fetch(NEWS_URL + "/past", { credentials: "same-origin" }).then(readJson);
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(wrap, read);
    read.then(function (d) {
      clearBody(wrap);
      wrap.appendChild(el("h3", "cbm-label home2__sublabel", "Past news"));
      var items = d.items || [];
      if (!items.length) { note(wrap, "There is no past news yet."); return; }
      var ul = el("ul", "cbm-rows home2__news");
      items.forEach(function (it) { ul.appendChild(CBMNews.item(it, { past: true })); });
      wrap.appendChild(ul);
    }).catch(function (e) {
      clearBody(wrap);
      note(wrap, "Past news could not be read: " + e.message + ". Try again in a moment.");
    });
  }

  function fillNews(sec, data) {
    var body = sec._body;
    clearBody(body);
    var items = data.items || [];
    state.newsBlocks = !!data.blocksHiding;
    if (items.length) {
      var ul = el("ul", "cbm-rows home2__news");
      items.forEach(function (it) {
        ul.appendChild(CBMNews.item(it, {
          onAct: function (item, action, btn) { newsAct(sec, item, action, btn); },
        }));
      });
      body.appendChild(ul);
    }
    var past = pastBlock(sec);
    var line = el("p", "cbm-panel__note home2__newsline");
    if (!items.length) line.appendChild(document.createTextNode("No unread news. "));
    line.appendChild(past.toggle);
    if (state.newsDigest) line.appendChild(digestChoice());
    body.appendChild(line);
    body.appendChild(past.wrap);
    var count = sec.querySelector(".home2__newscount");
    if (count) { count.textContent = items.length ? items.length + " unread" : ""; count.hidden = !items.length; }
    apply();
  }

  // The weekly digest's opt-out (phase 7): the preference news.digest,
  // {weekly: false} to stop it. Shown only while the digest is on.
  var DIGEST_PREF = "/api/portal/preferences/news.digest";
  var digestWanted = null;
  function digestChoice() {
    var lab = el("label", "home2__digest");
    var cb = el("input"); cb.type = "checkbox";
    cb.checked = digestWanted !== false;
    lab.appendChild(cb);
    lab.appendChild(document.createTextNode(" Email me a weekly digest of unread news"));
    if (digestWanted === null) {
      fetch(DIGEST_PREF, { credentials: "same-origin" }).then(readJson).then(function (d) {
        digestWanted = !(d && d.value && d.value.weekly === false);
        cb.checked = digestWanted;
      }).catch(function () { /* the box shows ticked: the default */ });
    }
    cb.addEventListener("change", function () {
      var want = cb.checked;
      message("");
      fetch(DIGEST_PREF, {
        method: "PUT", credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ value: { weekly: want } }),
      }).then(readJson).then(function () { digestWanted = want; }).catch(function (e) {
        cb.checked = !want;
        message("Your digest choice was not saved: " + e.message + ".");
      });
    });
    return lab;
  }

  function loadNews(sec, quiet) {
    if (!sec) return;
    var read = fetch(NEWS_URL, { credentials: "same-origin" }).then(readJson);
    if (!quiet && window.CBMBusy && CBMBusy.loading) CBMBusy.loading(sec._body, read);
    read.then(function (data) {
      // The CRM has no Chapter News yet: the frame stays away.
      if (!data.available) { sec._absent = true; state.newsBlocks = false; apply(); return; }
      sec._absent = false;
      fillNews(sec, data);
    }).catch(function (e) {
      clearBody(sec._body);
      note(sec._body, "The news could not be read: " + e.message + ". Reload the page to try again.");
    });
  }

  // --- collapse and hide --------------------------------------------------------
  function toggleList(which, key, on) {
    var list = state.prefs[which].filter(function (k) { return k !== key; });
    if (on) list.push(key);
    state.prefs[which] = list;
  }
  function clean(v) {
    var keys = FRAMES.map(function (f) { return f.key; });
    function pick(a) {
      return Array.isArray(a) ? a.filter(function (k) { return keys.indexOf(k) >= 0; }) : [];
    }
    return { collapsed: pick(v && v.collapsed), hidden: pick(v && v.hidden) };
  }
  function apply() {
    var view = state.view;
    if (!view) return;
    var hiddenNames = [];
    view.querySelectorAll(".home2__frame").forEach(function (sec) {
      var key = sec.dataset.section;
      // An item to acknowledge keeps Chapter News open and shown (§ 4.3),
      // whatever the member chose before; the choice itself is kept.
      var forced = key === "news" && state.newsBlocks;
      var collapsed = !forced && state.prefs.collapsed.indexOf(key) >= 0;
      var hidden = !forced && state.prefs.hidden.indexOf(key) >= 0;
      sec.classList.toggle("cbm-panel--collapsed", collapsed);
      sec._fold.setAttribute("aria-expanded", collapsed ? "false" : "true");
      sec._fold.querySelector(".home2__foldword").textContent = collapsed ? "Expand" : "Collapse";
      sec._fold.setAttribute("aria-label", (collapsed ? "Expand " : "Collapse ") + sec._def.title);
      sec.hidden = hidden || !!sec._absent;
      if (hidden && !sec._absent) hiddenNames.push(sec._def);
    });
    var bar = view.querySelector(".home2__hidden");
    bar.innerHTML = "";
    if (!hiddenNames.length) { bar.hidden = true; return; }
    bar.appendChild(el("span", null, "Hidden panels:"));
    hiddenNames.forEach(function (f) {
      var b = el("button", "cbm-action--second", "Show " + f.title);
      b.type = "button";
      b.addEventListener("click", function () {
        toggleList("hidden", f.key, false);
        apply(); save();
      });
      bar.appendChild(b);
    });
    bar.hidden = false;
  }
  function message(text) {
    var m = state.view && state.view.querySelector(".home2__msg");
    if (!m) return;
    m.textContent = text || "";
    m.hidden = !text;
  }
  function save() {
    message("");
    fetch(PREF_URL, {
      method: "PUT", credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ value: state.prefs }),
    }).then(function (r) {
      if (r.ok) return;
      return r.json().catch(function () { return null; }).then(function (d) {
        message("Your choice applies on this screen but was not saved: "
          + ((d && d.detail) || ("the server answered " + r.status)) + ".");
      });
    }).catch(function () {
      message("Your choice applies on this screen but was not saved: the server did not answer.");
    });
  }
  function loadPrefs() {
    return fetch(PREF_URL, { credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d && d.value) state.prefs = clean(d.value); apply(); })
      .catch(function () { /* the frames show expanded; nothing is lost */ });
  }

  // --- render -------------------------------------------------------------------
  function render(data, hooks) {
    state.hooks = hooks || {};
    // A second sign-in in the same tab: put the moved pieces back first, so
    // the rebuild can move them in again.
    leave();
    var home = data.home || {};
    var allowed = home.sections || [];
    var now = new Date();

    var view = el("div", "home2"); view.id = "home2View";
    // The header bar never scrolls away (#89 part 8; Doug, 11-19-26). It is
    // sticky, and it sits directly in <body> beside the view rather than
    // inside it, so it stays at the top down to the footer: a sticky bar
    // inside the view would be pushed off by the footer below the view.
    var bar = header(data); bar.id = "home2Bar";
    var main = el("div", "home2__main");
    var greet = el("div", "home2__greet");
    greet.appendChild(el("h1", null, greeting(now) + ", " + (home.firstName || data.user.name || "")));
    var greetLine = el("p", null, today(now));
    greet.appendChild(greetLine);
    state.greet = { line: greetLine, now: now, sessions: null, needs: null };
    // The Ambassador Program's quick way in (PRD § 3.1): shown when the
    // member's applications include the activity page.
    var amb = (data.apps || []).filter(function (a) { return a.url === "/ambassador/"; })[0];
    if (amb) {
      // A second button, not the gold one: it is one quick way in, not the
      // page's main action (Doug, 12-02-26).
      var ambLink = el("a", "cbm-action--second home2__ambassador", "Log an activity");
      ambLink.href = amb.url;
      ambLink.target = amb.target || "cbm-ambassador";
      greet.appendChild(ambLink);
    }
    main.appendChild(greet);

    // Two columns (§ 4.1, Doug's option A, 12-02-26): the work in a wide
    // main column, what is glanced at in a narrow side column. Each column
    // stacks its own panels, so a short or hidden panel leaves no hole.
    // Today has a box of its own at the top of the side column, so that on
    // a narrow screen, where the columns stack, it comes first.
    var cols = el("div", "home2__cols");
    var colBox = { today: el("div", "home2__col home2__col--today"),
                   main: el("div", "home2__col home2__col--main"),
                   rail: el("div", "home2__col home2__col--rail") };
    cols.appendChild(colBox.today); cols.appendChild(colBox.main); cols.appendChild(colBox.rail);
    main.appendChild(cols);
    var frames = {};
    FRAMES.forEach(function (f) {
      if (allowed.indexOf(f.key) < 0) return;
      var sec = frame(needsLink(f, home));
      frames[f.key] = sec;
      colBox[f.col || "main"].appendChild(sec);
    });
    if (frames.analytics) moveIn(frames.analytics._body, "analyticsSection", frames.analytics._def);
    if (frames.events) moveIn(frames.events._body, "eventsRail", frames.events._def);
    if (frames.pages) fillPages(frames.pages._body, data.forms);

    var msg = el("p", "home2__msg"); msg.setAttribute("role", "status"); msg.hidden = true;
    main.appendChild(msg);
    var hiddenBar = el("p", "home2__hidden"); hiddenBar.hidden = true;
    main.appendChild(hiddenBar);
    view.appendChild(main);

    var host = document.querySelector("main.portal");
    host.parentNode.insertBefore(bar, host);
    if (state.fitNav) {
      state.fitNav();
      if (window.ResizeObserver) {
        if (state.barObserver) state.barObserver.disconnect();
        state.barObserver = new ResizeObserver(function () { state.fitNav(); });
        state.barObserver.observe(bar);
      }
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { state.fitNav(); });
    }
    host.parentNode.insertBefore(view, host);
    document.body.classList.add("home2-on");
    state.view = view;
    state.newsDigest = !!home.newsDigest;
    apply();
    var waiting = loadPrefs();
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(main, waiting);
    if (frames.news) {
      var cnt = el("span", "cbm-count home2__newscount"); cnt.hidden = true;
      frames.news.querySelector(".cbm-panel__title").appendChild(cnt);
      loadNews(frames.news);
    }
    if (frames.needs) {
      // Reminders shows its count beside its title, as Chapter News does.
      var rc = el("span", "cbm-count home2__newscount home2__needscount"); rc.hidden = true;
      frames.needs.querySelector(".cbm-panel__title").appendChild(rc);
    }
    loadMentoring(frames, greetLine, now);
    loadNeeds(frames);
    loadChapter(frames);
    return { analyticsBody: frames.analytics ? frames.analytics._body : null,
             eventsBody: frames.events ? frames.events._body : null };
  }

  // At the chapter and Upcoming events each say their one plain line only
  // when the piece they hold did not come up (the analytics panel and the
  // rail self-gate).
  function chapterSettled() {
    [["analytics", "analyticsSection"], ["events", "eventsRail"]].forEach(function (pair) {
      var sec = state.view && state.view.querySelector('.home2__frame[data-section="' + pair[0] + '"]');
      if (!sec) return;
      var n = document.getElementById(pair[1]);
      var shown = !!(n && !n.hidden && sec._body.contains(n));
      var p = sec._body.querySelector(".cbm-panel__note");
      if (p) p.hidden = shown;
      // The Analytics frame has no line of its own: a member the dashboard
      // does not come up for never sees the frame.
      if (pair[0] === "analytics") { sec._absent = !shown; apply(); }
    });
  }

  // Back to the signed-out page: the moved pieces return to today's page, so
  // a later render (or today's page, if the switch went off) finds them.
  function leave() {
    var view = document.getElementById("home2View");
    var main = document.querySelector("#homeView .portal__main");
    var body = document.getElementById("homeBody");
    var rail = document.getElementById("eventsRail");
    var ana = document.getElementById("analyticsSection");
    if (rail && body && !body.contains(rail)) body.insertBefore(rail, body.firstChild);
    if (ana && main && !main.contains(ana)) main.insertBefore(ana, main.firstChild);
    if (view) view.parentNode.removeChild(view);
    var bar = document.getElementById("home2Bar");
    if (bar) bar.parentNode.removeChild(bar);
    if (state.barObserver) { state.barObserver.disconnect(); state.barObserver = null; }
    state.fitNav = null;
    document.body.classList.remove("home2-on");
    state.view = null;
  }

  window.CBMHome = { render: render, chapterSettled: chapterSettled, leave: leave };
})();
