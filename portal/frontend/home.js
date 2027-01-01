/* The new home page (HOME_V2; phase 1 the frame, phase 2 Today and My
   clients, phase 3 Reminders, was Needs you). Plan:
   prds/home-page-plan.md § 4 and § 8; look: /shared/panel.css.

   app.js keeps sign-in, the session, the ?next= redirect and the birthday
   overlay, and calls CBMHome.render(data, hooks) instead of drawing today's
   tiles when the session payload says `homeV2`. Today's events rail and
   analytics panel are MOVED into At the chapter by element id, so their code
   in app.js runs unchanged. Nothing today's page offers disappears.

   Panels, in order: Chapter News, My Events (was Today), Reminders, My
   clients, My Analytics (or At the chapter where Analytics is off), Chapter
   Events (was Upcoming events), Chapter Analytics. The public pages are a
   drop-down in the header bar. The server says which panels this member is
   entitled to (`home.sections`); each frame stands or fails on its own. A member may
   collapse or hide any frame from its Options menu (UI-38); the choice is the
   preference `home.sections` = {collapsed: [...], hidden: [...]}, and a
   hidden frame is shown again in My Settings, under Home page. */
(function () {
  "use strict";

  var PREF_URL = "/api/portal/preferences/home.sections";

  //: The frames, in the plan's order. `note` is the one plain line a frame
  //: shows while it has nothing to show yet.
  var FRAMES = [
    // Chapter News, first (§ 4.1; phase 5). It cannot be hidden while an
    // item to acknowledge waits (§ 4.3).
    { key: "news", title: "Chapter News", col: "main", note: "" },
    // My Events (Doug, 12-13-26; was Today): every member's, which the
    // server says (`home.sections`). Its key is unchanged, so a member's
    // stored choice still applies.
    { key: "today", title: "My Events", col: "today", note: "" },
    { key: "needs", title: "Reminders", col: "main",
      note: "No reminders right now." },
    { key: "clients", title: "My clients", col: "main", link: { title: "Open Client Management", url: "/mentorsessions/", target: "cbm-mentorsessions" },
      note: "Your active clients will show here." },
    // My Analytics (Doug, 12-13-26): the member's own figures, drawn by the
    // Analytics engine. The frame leaves the page when the member has none.
    { key: "mine", title: "My Analytics", col: "main", note: "" },
    // At the chapter: the hand-written figures, kept where Analytics is
    // switched off. The server sends this key or "mine", never both.
    { key: "chapter", title: "At the chapter", col: "main",
      note: "The chapter's numbers are not available at the moment." },
    { key: "events", title: "Chapter Events", col: "rail",
      note: "There are no upcoming events to show." },
    // The public pages are a drop-down in the header bar (Doug, 12-13-26),
    // no longer a panel; a stored choice naming "pages" is dropped by clean().
    // Chapter Analytics, at the end (Doug, 12-13-26): the Analytics engine's
    // page for the home page, which every member sees. It self-gates: the
    // frame is left out when the dashboard does not come up. Open Analytics
    // is offered only to a member who can open the application (`canOpen`).
    { key: "analytics", title: "Chapter Analytics", col: "main", note: "",
      link: { title: "Open Analytics", url: "/analytics/", target: "cbm-analytics", when: "canOpen" } },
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
  // (Doug, 11-18-26: four links took too much room), the marketing
  // applications as one "Marketing" menu (Doug, 12-02-26) and the
  // administration applications as one "System Admin" menu (Doug, 12-13-26).
  function directoriesMenu(dirs) { return dropMenu("Directories", "home2Dirs", dirs); }
  // The public pages (the public forms and the workshops and webinars page)
  // as one "Public pages" menu beside Directories (Doug, 12-13-26; they were
  // a panel). Each opens in a new tab, as the panel's links did.
  function pageLink(p) {
    var a = el("a", "home2__app", p.title);
    a.href = p.url; a.target = "_blank"; a.rel = "noopener";
    a.setAttribute("role", "menuitem");
    return a;
  }
  function pagesMenu(pages) {
    var d = dropShell("Public pages", "home2Pages");
    pages.forEach(function (p) {
      var a = pageLink(p);
      a.addEventListener("click", function () { d.shut(); });
      d.menu.appendChild(a);
    });
    return d.wrap;
  }

  //: The marketing applications, shown as one "Marketing" menu in the bar,
  //: sorted by title (Doug, 12-02-26; Analytics joined 12-13-26). Matched by
  //: address, so a renamed application stays in its menu.
  var MARKETING_URLS = ["/ambassador/review/", "/news/", "/events/",
                        "/campaigns/", "/ops/", "/analytics/"];
  //: The Ambassador activity page has one way in, Log an activity in the
  //: member's own menu, so it is never a link in the bar, in Marketing or in
  //: Applications, and never counts toward Marketing's two (Doug, 12-13-26).
  var MENU_ONLY_URL = "/ambassador/";
  //: Resources is something every member looks things up in, as Directories
  //: is: locked at the end of the row, never under More (Doug, 12-24-26).
  var LOCKED_URL = "/resources/";
  //: The administration applications, one "System Admin" menu (Doug,
  //: 12-13-26). Central services has two addresses and only one ever shows:
  //: a CRM administrator's own way in, and the hand-off every member has
  //: where the chapter is enrolled, which replaces it. With two central
  //: systems (#169) both hand-offs show, Production and Testing. My reports
  //: is not one of them.
  var SYSADMIN_URLS = ["/servers/", "/setup/", "/users/", "/central/", "/reporting/open", "/reporting/open?system=production"];
  //: A group is a menu only when the member has two or more of its
  //: applications; a single one stays a plain link. Marketing stands where
  //: the first of its applications stood; System Admin comes after every
  //: other application, just before Directories.
  var GROUPS = [
    { title: "Marketing", id: "home2Marketing", urls: MARKETING_URLS, last: false },
    { title: "System Admin", id: "home2SysAdmin", urls: SYSADMIN_URLS, last: true },
  ];

  // What the bar shows, in order: one entry per plain link, one per menu.
  // Client Management comes first, so it is the last to move under More
  // (Doug, 12-03-26); the rest keep the server's order.
  function barItems(list) {
    var apps = (list || []).filter(function (a) { return a.url !== MENU_ONLY_URL && a.url !== LOCKED_URL; });
    var cmAt = apps.map(function (a) { return a.url; }).indexOf("/mentorsessions/");
    if (cmAt > 0) apps.unshift(apps.splice(cmAt, 1)[0]);
    var out = [], tail = [], made = {};
    apps.forEach(function (a) {
      var g = GROUPS.filter(function (x) { return x.urls.indexOf(a.url) >= 0; })[0];
      var mine = g ? apps.filter(function (x) { return g.urls.indexOf(x.url) >= 0; }) : [];
      if (mine.length < 2) { out.push({ group: null, id: null, entries: [a] }); return; }
      if (made[g.id]) return;
      made[g.id] = true;
      (g.last ? tail : out).push({ group: g.title, id: g.id, entries: mine.slice().sort(
        function (x, y) { return x.title.localeCompare(y.title); }) });
    });
    return out.concat(tail);
  }

  function dropMenu(title, id, entries) {
    var d = dropShell(title, id);
    entries.forEach(function (e) {
      var a = appLink(e);
      a.setAttribute("role", "menuitem");
      a.addEventListener("click", function () { d.shut(); });
      d.menu.appendChild(a);
    });
    return d.wrap;
  }

  // One bar entry listed inside another menu (More, or Applications on a
  // narrow window): a plain link as itself, a menu as its name with its
  // applications under it. A count shown on the application in the bar shows
  // on its copy too; the copy carries no data-url, so a new count always
  // lands on the bar's own link.
  function listInto(menu, item, shut) {
    if (item.group) menu.appendChild(el("span", "home2__morehead", item.group));
    item.entries.forEach(function (e) {
      var a = appLink(e);
      a.setAttribute("role", "menuitem");
      if (item.group) a.classList.add("home2__app--sub");
      var own = document.querySelector('.home2__app[data-url="' + e.url + '"]');
      delete a.dataset.url;
      if (own) own.querySelectorAll(".portal__tile-badge").forEach(function (b) {
        a.appendChild(b.cloneNode(true));
      });
      a.addEventListener("click", function () { shut(); });
      menu.appendChild(a);
    });
  }

  // The button and the empty menu every drop-down shares: text with a small
  // arrow. The caller fills `menu`, or sets `fill`, which runs each time the
  // menu opens. Keyboard (UI-34): Enter or Space opens it, the arrow keys
  // move through it, Escape closes it. A click outside closes it too. The
  // code is the shared /shared/dropmenu.js (a grid's Options is the same
  // thing, UI-38), given this page's own class names.
  var DROP_CLASSES = {
    wrap: "home2__dirs", btn: "home2__app home2__dirbtn", title: "home2__droptitle",
    caret: "home2__caret", menu: "home2__dirmenu", item: "home2__app home2__optitem",
    tick: "home2__tick", dlg: "home2__dlg", dlgClose: "home2__dlgclose",
  };
  function dropShell(title, id, fill) {
    return window.CBMDropMenu.shell(title, id, fill, DROP_CLASSES);
  }

  // --- one row, always (Doug, option B, 12-02-26) ------------------------------
  // The bar never wraps. On a wide screen the applications that do not fit
  // on the row move, from the right, into a "More" menu at its end, and come
  // back as the row widens; a menu (Marketing, System Admin) moves whole and
  // shows its applications under its name. Below 720px one "Applications"
  // drop-down lists everything (Doug, 12-13-26). Re-measured when the bar
  // changes size (a window resize or a new text size) and when the fonts
  // arrive.
  function priorityNav(nav, items, narrowMenu) {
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
        if (getComputedStyle(narrowMenu).display !== "none") return;   // narrow: the Applications drop-down
        if (fits()) return;
        more.wrap.style.display = "";
        var moved = [];
        for (var n = items.length - 1; n >= 0 && !fits(); n--) {
          items[n].node.style.display = "none";
          moved.unshift(items[n]);
        }
        moved.forEach(function (i) { listInto(more.menu, i, more.shut); });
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

    var nav = el("nav", "home2__nav");
    nav.id = "home2Nav";
    nav.setAttribute("aria-label", "Applications");
    var dirs = data.directories || [], pages = data.forms || [];
    var locked = (data.apps || []).filter(function (a) { return a.url === LOCKED_URL; });
    // What the bar shows, in order, for the More menu and for Applications.
    var items = barItems(data.apps).map(function (it) {
      var node = it.group ? dropMenu(it.group, it.id, it.entries) : appLink(it.entries[0]);
      nav.appendChild(node);
      return { node: node, group: it.group, entries: it.entries };
    });
    if (!items.length && !locked.length && !dirs.length && !pages.length) {
      nav.appendChild(el("span", "home2__who", "No applications are open to you yet."));
    }

    // A window narrower than 720px shows one drop-down in place of the row
    // (Doug, 12-13-26): every application, a menu's applications under its
    // name, the directories last. Filled each time it opens, so it carries
    // the counts the bar's own links show.
    var all = dropShell("Applications", "home2Apps", function (menu) {
      menu.textContent = "";
      items.forEach(function (i) { listInto(menu, i, all.shut); });
      if (locked.length) listInto(menu, { group: null, entries: locked }, all.shut);
      if (pages.length) {
        menu.appendChild(el("span", "home2__morehead", "Public pages"));
        pages.forEach(function (p) {
          var a = pageLink(p);
          a.classList.add("home2__app--sub");
          a.addEventListener("click", function () { all.shut(); });
          menu.appendChild(a);
        });
      }
      if (dirs.length) listInto(menu, { group: "Directories", entries: dirs }, all.shut);
      if (!menu.children.length) menu.appendChild(el("span", "home2__who", "No applications are open to you yet."));
    });
    all.wrap.classList.add("home2__allapps");
    bar.appendChild(all.wrap);

    bar.appendChild(nav);
    state.fitNav = items.length ? priorityNav(nav, items, all.wrap) : function () {};
    // Resources, Public pages and then Directories are locked at the end of
    // the row, after More, and never move under it (Doug, 12-03-26, 12-13-26
    // and 12-24-26).
    locked.forEach(function (a) { nav.appendChild(appLink(a)); });
    if (pages.length) nav.appendChild(pagesMenu(pages));
    if (dirs.length) nav.appendChild(directoriesMenu(dirs));

    // The member's own things in one menu under their name (Doug, option B,
    // 12-02-26): the CRM and documentation links, the text size (or My
    // settings, while it is on) and Sign out.
    var me = el("div", "home2__me");
    var acct = dropShell(data.user.name || data.user.userName, "home2Account");
    acct.wrap.classList.add("home2__account");
    acct.menu.classList.add("home2__dirmenu--right");
    // Log an activity (the Ambassador Program's quick way in, PRD § 3.1):
    // the first of the menu's own items, for a member whose applications
    // include the activity page (Doug, 12-13-26; it stood in the greeting
    // row). The same address and named tab.
    var amb = (data.apps || []).filter(function (a) { return a.url === MENU_ONLY_URL; })[0];
    if (amb) {
      var log = el("a", "home2__app", "Log an activity");
      log.href = amb.url;
      log.target = amb.target || "cbm-ambassador";
      log.addEventListener("click", function () { acct.shut(); });
      acct.menu.appendChild(log);
    }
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
    // My Profile (prds/my-profile-plan.md, MP7): every member's own page,
    // above My settings, in its own named tab. Never a link in the bar.
    if (data.myProfile) {
      var prof = el("a", "home2__app", data.myProfile.title);
      prof.href = data.myProfile.url; prof.target = data.myProfile.target;
      prof.addEventListener("click", function () { acct.shut(); });
      acct.menu.appendChild(prof);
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
    // UI-30 (with UI_HEADER on): the shared menu in UI-30's order, the
    // page's own item (Log an activity), Help, My Profile, My Settings and Sign Out,
    // with the member's initials before their name. The avatar and the name
    // are apart by the button's own gap, never by a space in the text.
    if (window.CBMHeader && document.body.classList.contains("cbm-ui-header")) {
      var who = data.user.name || data.user.userName;
      var av = el("span", "cbm-hdr__avatar", window.CBMHeader.initials(who));
      av.setAttribute("aria-hidden", "true");
      acct.btn.insertBefore(av, acct.btn.firstChild);
      var own = amb ? [{ label: "Log an activity", run: function () {
        state.hooks.openWindow(amb.url, amb.target || "cbm-ambassador");
      } }] : [];
      var refill = function () {
        window.CBMHeader.fillMenu(acct.menu, { appItems: own, signOut: function () { state.hooks.signOut(); } });
      };
      refill();
      acct.fill = refill;
      window.CBMHeader.load().then(function (m) {
        refill();
        // A training sign-in's avatar is amber here, as on every other page.
        if (m && m.training) acct.btn.classList.add("cbm-hdr__me--training");
      });
      acct.menu.addEventListener("click", function (ev) {
        if (ev.target.closest(".cbm-hdr__item")) acct.shut();
      });
    }
    me.appendChild(acct.wrap);
    bar.appendChild(me);
    return bar;
  }

  // The Reminders panel's Training center link (prds/training-center-plan.md
  // decision 11, phase 3): in the panel's Options menu, where My clients
  // keeps Open Client Management, so it is found without sitting among the rows.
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
  // A pop-up message (UI-18): the shared pop-up where a switch has loaded
  // it, else the page's own <dialog>, closed only by its button.
  function tell(title, text) { window.CBMDropMenu.tell(title, text, DROP_CLASSES); }

  // One item of a menu of actions: its name and nothing under it (UI-9).
  // `ticked` makes it a choice that shows a tick while it is on.
  function optItem(d, label, run, ticked) { return window.CBMDropMenu.item(d, label, run, ticked); }

  function foldPanel(sec, collapsed) {
    // An item to acknowledge keeps Chapter News open (§ 4.3): say so.
    if (collapsed && sec._def.key === "news" && state.newsBlocks) {
      tell(sec._def.title + " stays open",
           sec._def.title + " can't be collapsed while an item asks you to confirm you have read it.");
      return;
    }
    toggleList("collapsed", sec._def.key, collapsed);
    apply(); save();
  }
  function hidePanel(sec) {
    var f = sec._def;
    // The item stays in the menu (never disabled or left out); it says why not.
    if (f.key === "news" && state.newsBlocks) {
      tell(f.title + " stays on the page",
           f.title + " can't be hidden while an item asks you to confirm you have read it.");
      return;
    }
    toggleList("hidden", f.key, true);
    apply(); save();
    tell(f.title + " is hidden", state.memberSettings
      ? "You can show it again in My Settings, under Home page."
      : "You can show it again with Hidden panels, at the bottom of this page.");
  }

  // A panel's own controls, all in its one Options menu (UI-38; Doug,
  // 12-13-26): the panel's link to its application, Chapter News's past news
  // and weekly digest, Collapse or Expand, and Hide. Filled each time it
  // opens, so every word follows the panel's state.
  function fillOptions(sec, d) {
    var f = sec._def;
    d.menu.textContent = "";
    // A link to an application the member cannot open is left out (UI-8:
    // no permission of theirs would make it work from here).
    if (f.link && (!f.link.when || state[f.link.when])) {
      optItem(d, f.link.title, function () { state.hooks.openWindow(f.link.url, f.link.target); });
    }
    if (f.key === "news" && sec._past) {
      optItem(d, sec._past.hidden ? "Past news" : "Hide past news", function () { togglePast(sec); });
      if (state.newsDigest) {
        optItem(d, "Email me a weekly digest of unread news",
                function () { setDigest(digestWanted === false); }, digestWanted !== false);
      }
    }
    if (f.key === "events") {
      // Chapter Events' two filters (Doug, 12-13-26; they were tick boxes on
      // the panel). The boxes themselves stay in the page, out of sight:
      // choosing an item presses its box, so the list's own code filters,
      // remembers and saves exactly as before.
      RAIL_FILTERS.forEach(function (flt) {
        var box = document.getElementById(flt.id);
        if (box) optItem(d, flt.title, function () { box.click(); }, !!box.checked);
      });
    }
    var collapsed = sec.classList.contains("cbm-panel--collapsed");
    optItem(d, collapsed ? "Expand" : "Collapse", function () { foldPanel(sec, !collapsed); });
    optItem(d, "Hide", function () { hidePanel(sec); });
    // A grid in the panel (My clients) puts its own choices here, under a
    // ruled line, as a grid's Other Actions does (UI-31, GS10): the panel
    // keeps one Options menu and the grid draws no toolbar of its own.
    if (sec._grid && sec._grid.choices && !collapsed) {
      window.CBMDropMenu.line(d);
      var group = window.CBMDropMenu.group(d, "Grid");
      sec._grid.choices().forEach(function (c) { window.CBMDropMenu.item(d, c.label, c.run, undefined, group); });
    }
  }

  //: Chapter Events' filters: the tick box the list's own code reads, the
  //: item's name in Options, and the words for the panel while it is off.
  var RAIL_FILTERS = [
    { id: "filterInternal", title: "Internal events", off: "internal events are hidden" },
    { id: "filterPublic", title: "Public webinars", off: "public webinars are hidden" },
  ];
  // What Chapter Events must say about itself (UI-31: a filter that is on
  // is marked where it is changed, and the panel says the list is
  // narrowed): `filtered` is the words for the filters that are off, or "";
  // `empty` is the one sentence when the list has no event to show.
  function railState(sec) {
    var rail = document.getElementById("eventsRail");
    if (!rail || rail.hidden || !sec._body.contains(rail)) return { filtered: "", empty: "" };
    var off = RAIL_FILTERS.filter(function (flt) {
      var box = document.getElementById(flt.id);
      return box && !box.checked;
    }).map(function (flt) { return flt.off; });
    var filtered = off.length ? "Filtered: " + off.join(" and ") + "." : "";
    // Empty only when the list's own code says so; while it loads, or when
    // it could not be read, the panel keeps its box and that message (UI-29).
    var msg = document.getElementById("eventsMsg");
    var none = !rail.querySelectorAll(".portal__event").length
      && /^(No upcoming events|You have hidden all events)/.test(msg ? msg.textContent : "");
    var empty = !none ? "" : (off.length ? "No upcoming events. " + filtered : sec._def.note);
    return { filtered: filtered, empty: empty };
  }

  function frame(f) {
    var sec = el("section", "cbm-panel home2__frame");
    sec.dataset.section = f.key;
    var hid = "home2h-" + f.key, bid = "home2b-" + f.key;
    sec.setAttribute("aria-labelledby", hid);

    var head = el("div", "cbm-panel__head");
    var h = el("h2", "cbm-panel__title", f.title); h.id = hid;
    // A grid's count follows the panel's title (UI-6), as My clients' does.
    var count = el("span", "home2__count");
    count.hidden = true;
    h.appendChild(count);
    head.appendChild(h);

    // A panel with nothing to show takes this one line: its sentence beside
    // its title, and no empty box below (UI-38; Doug, 12-13-26).
    var line = el("span", "home2__emptyline");
    line.hidden = true;
    head.appendChild(line);

    var opt = dropShell("Options", "home2o-" + f.key);
    opt.fill = function () { fillOptions(sec, opt); };
    opt.wrap.classList.add("home2__options");
    opt.menu.classList.add("home2__dirmenu--right");
    opt.btn.setAttribute("aria-label", "Options for " + f.title);
    head.appendChild(opt.wrap);
    sec.appendChild(head);

    var body = el("div", "cbm-panel__body"); body.id = bid;
    sec.appendChild(body);
    sec._body = body; sec._def = f; sec._options = opt; sec._line = line; sec._count = count; sec._grid = null;
    return sec;
  }
  function note(body, text) {
    var p = body.querySelector(".cbm-panel__note");
    if (!p) { p = el("p", "cbm-panel__note"); body.appendChild(p); }
    p.textContent = text;
    return p;
  }
  // The one sentence of a panel that has nothing to show. A line that
  // reports a failure is a plain note(), and keeps its full panel.
  function nothing(body, text) {
    var p = note(body, text);
    p.classList.add("home2__nothing");
    return p;
  }
  // The sentence to put on the title line, or "" while the panel has
  // anything else to show: a row, a table, an opened list of past news, a
  // piece moved in that came up.
  function nothingLine(body, railEmpty) {
    var said = "", other = false;
    Array.prototype.forEach.call(body.children, function (c) {
      if (c.hidden || c.classList.contains("home2__filterline")) return;
      if (c.classList.contains("home2__nothing")) { said = c.textContent; return; }
      if (c.classList.contains("home2__chapter")
          && Array.prototype.every.call(c.children, function (n) { return n.hidden; })) return;
      // Chapter Events with no event to list: its sentence, and no box.
      if (c.classList.contains("home2__chapter") && railEmpty) { said = railEmpty; return; }
      other = true;
    });
    return other ? "" : said;
  }

  // --- My clients (phase 2) ------------------------------------------------------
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
    var sec = body.closest(".home2__frame");
    if (sec) { sec._grid = null; sec._count.hidden = true; sec._count.textContent = ""; }
    var why = profileLine(data);
    if (why) { note(body, why); return; }
    var clients = data.clients || [];
    if (!clients.length) { nothing(body, "You have no active clients."); return; }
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
    // The grid standard inside a panel (UI-31, UI-38): the panel's own
    // Options takes Clear sort and Reset columns, the count follows the
    // title, and nothing sits below the grid. No toolbar row is drawn.
    if (sec) {
      sec._count.textContent = clients.length === 1 ? "1 client" : clients.length + " clients";
      sec._count.hidden = false;
    }
    if (window.CBMGrid && CBMGrid.enhance) {
      var grid = CBMGrid.enhance(table, { key: "home.clients", sort: [{ col: "client", dir: "asc" }],
                                          toolbar: { hosted: true } });
      if (sec) sec._grid = grid;
    }
  }

  // The panel as it stands: its box, the answer it shows, and the number of
  // the newest read, so an older answer that arrives late is dropped.
  var mine = { body: null, shown: "", read: 0 };
  function readMentoring(url) {
    var n = ++mine.read;
    return fetch(url, { credentials: "same-origin" }).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) {
        if (!r.ok) throw new Error((d && d.detail) || ("the server answered " + r.status));
        return n === mine.read ? d : null;
      });
    });
  }
  function drawMentoring(data) {
    mine.shown = JSON.stringify(data);
    fillClients(mine.body, data, new Date());
    apply();
  }
  function loadMentoring(frames) {
    mine.body = null; mine.shown = "";
    if (!frames.clients) return;
    var body = mine.body = frames.clients._body;
    var read = readMentoring(MENTORING_URL);
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(body, read);
    read.then(function (data) {
      if (data) drawMentoring(data);
    }).catch(function (e) {
      if (body !== mine.body || mine.shown) return;
      // A failed read empties only this panel, with a line; the rest of
      // the page stands (§ 4.1).
      clearBody(body);
      note(body, "Your clients could not be read: " + e.message + ". Reload the page to try again.");
      apply();
    });
  }
  // Back on this tab: a client may have been accepted, declined or changed in
  // another one (report 17B69304, #169). The list is read afresh and drawn
  // again only when it differs, so nothing moves otherwise. A read that fails
  // leaves the list as it was.
  function rereadMentoring() {
    if (!mine.body) return;
    readMentoring(MENTORING_URL + "?fresh=1").then(function (data) {
      if (data && mine.body && JSON.stringify(data) !== mine.shown) drawMentoring(data);
    }).catch(function () { /* the list shown stays */ });
  }

  // --- My Events (Doug, 12-13-26; was Today) ------------------------------------
  // One read (GET /api/portal/home/myevents): the member's own coming
  // sessions (client, partner and funder) and the chapter events they are
  // registered for, in their next seven days. The window is the member's
  // own: local midnight today to local midnight seven days on, sent as UTC
  // stamps, and the rows are grouped by the member's own day.
  var MYEVENTS_URL = "/api/portal/home/myevents";
  var WEEK_DAYS = 7;
  function stampUtc(d) { return d.toISOString().slice(0, 19).replace("T", " "); }
  function weekWindow(now) {
    return { from: new Date(now.getFullYear(), now.getMonth(), now.getDate()),
             to: new Date(now.getFullYear(), now.getMonth(), now.getDate() + WEEK_DAYS) };
  }
  // "Today", "Tomorrow", then the weekday and date through the shared
  // formatter (UI-32), which follows the member's date format.
  function dayHeading(d, now) {
    if (window.CBMFormat && CBMFormat.day) return CBMFormat.day(d, { weekday: true });
    var diff = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate())
      - new Date(now.getFullYear(), now.getMonth(), now.getDate())) / 86400000);
    if (diff === 0) return "Today";
    if (diff === 1) return "Tomorrow";
    return d.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", year: "numeric" });
  }
  var SESSION_WORD = { client: "Client session", partner: "Partner meeting", funder: "Funder meeting" };

  // Every row of the week, in time order, each with the member's own day.
  function weekRows(data, now) {
    var win = weekWindow(now), rows = [];
    (data.sessions || []).forEach(function (s) {
      var d = utc(s.dateStart);
      if (d && d >= win.from && d < win.to) rows.push({ d: d, session: s });
    });
    (data.events || []).forEach(function (e) {
      var d = e.startsAtUtc ? new Date(e.startsAtUtc) : null;
      if (d && !isNaN(d.getTime()) && d >= win.from && d < win.to) rows.push({ d: d, event: e });
    });
    rows.sort(function (a, b) { return a.d - b.d; });
    return rows;
  }

  function eventRowOf(r) {
    var li = el("li", "cbm-row");
    li.appendChild(el("span", "home2__time", timeText(r.d)));
    var what = el("div", "home2__what"), acts = el("div", "home2__acts");
    if (r.session) {
      var s = r.session;
      what.appendChild(el("div", "cbm-row__name", s["with"]));
      var sub = [SESSION_WORD[s.kind] || "Session", s.name, s.sessionType].filter(function (x) { return x; });
      what.appendChild(el("div", "home2__sub", sub.join(" · ")));
      if (s.videoMeetingLink) {
        // Real navigation to the meeting, in a new tab: a link drawn as a
        // button (UI-9, UI-20). Never gold: a panel has no main action.
        var join = el("a", "cbm-action--second home2__rowact", "Join");
        join.href = s.videoMeetingLink; join.target = "_blank"; join.rel = "noopener";
        join.setAttribute("aria-label", "Join the session with " + s["with"]);
        acts.appendChild(join);
      }
      var open = el("a", "cbm-action--second home2__rowact", "Open");
      open.href = s.url;
      open.setAttribute("aria-label", "Open " + s["with"]);
      open.addEventListener("click", function (ev) {
        ev.preventDefault();
        state.hooks.openWindow(s.url, s.target);
      });
      acts.appendChild(open);
    } else {
      var e = r.event;
      // The event's own member page, in its own named tab, as the events
      // list opens it.
      var a = el("a", "cbm-row__name home2__eventname", e.title);
      a.href = e.url; a.target = e.target;
      what.appendChild(a);
      var words = el("div", "home2__sub", "Chapter event");
      if (e.status === "Waitlisted") {
        words.appendChild(document.createTextNode(" · "));
        words.appendChild(el("span", "home2__waiting", "Waiting list"));
      }
      what.appendChild(words);
    }
    li.appendChild(what);
    li.appendChild(acts);
    return li;
  }

  function fillMyEvents(body, data, now) {
    clearBody(body);
    var rows = weekRows(data, now), today = 0;
    if (!rows.length) nothing(body, "Nothing scheduled in the next 7 days.");
    var ul = null, last = null;
    rows.forEach(function (r) {
      var key = dayKey(r.d);
      if (key === dayKey(now)) today += 1;
      if (key !== last) {
        last = key;
        // A heading, not a field label: sentence case, on its own band.
        body.appendChild(el("h3", "home2__day" + (key === dayKey(now) ? " home2__day--today" : ""),
                            dayHeading(r.d, now)));
        ul = el("ul", "cbm-rows home2__today");
        body.appendChild(ul);
      }
      ul.appendChild(eventRowOf(r));
    });
    var missing = data.unavailable || [];
    if (missing.indexOf("events") >= 0) {
      body.appendChild(el("p", "cbm-panel__note home2__partial",
        "The events you are registered for could not be read. Reload the page to try again."));
    }
    if (missing.indexOf("sessions") >= 0) {
      body.appendChild(el("p", "cbm-panel__note home2__partial",
        "Some of your sessions could not be read. Reload the page to try again."));
    }
    return today;
  }

  function loadMyEvents(frames, now) {
    if (!frames.today) return;
    var body = frames.today._body, win = weekWindow(now);
    var read = fetch(MYEVENTS_URL + "?start=" + encodeURIComponent(stampUtc(win.from))
                     + "&end=" + encodeURIComponent(stampUtc(win.to)), { credentials: "same-origin" })
      .then(readJson);
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(body, read);
    read.then(function (data) {
      state.greet.sessions = fillMyEvents(body, data, now);
      greetText();
      apply();
    }).catch(function (e) {
      clearBody(body);
      note(body, "Your events could not be read: " + e.message + ". Reload the page to try again.");
      apply();
    });
  }

  // The greeting's line (§ 4.1): the date, then "2 sessions today", then
  // "5 reminders", each part as its read arrives.
  function greetText() {
    var g = state.greet;
    if (!g.line) return;
    var parts = [today(g.now)];
    if (g.sessions !== null) parts.push(g.sessions + (g.sessions === 1 ? " event" : " events") + " today");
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
  // The training bar's own channel (frontend/shared/training.js): a course
  // dismissed there leaves this list, and the other way round.
  var courseChannel = window.BroadcastChannel ? new BroadcastChannel("cbm-training") : null;
  // What the panel holds: its box, the server's answer, the rows whose
  // dismissal is on its way, and when Dismiss was last pressed.
  var needs = { body: null, data: null, leaving: {}, pressed: 0 };
  // Every row the member still has, drawn again after each dismissal, so the
  // next rows of a kind move up and the counts stay true.
  function drawNeeds() {
    if (!needs.body || !needs.data) return;
    var items = needs.data.items.filter(function (it) { return !needs.leaving[it.dismiss]; });
    items.forEach(function (it, i) { it.urgent = i === 0 && it.tone === "red"; });
    // Drawn afresh, so the keyboard is put back on the row it was on.
    var on = document.activeElement, was = on && on.closest && on.closest(".home2__need");
    var key = was && needs.body.contains(was) ? was.dataset.dismiss : "";
    var piece = key && on.classList.contains("home2__dismiss") ? ".home2__dismiss" : ".cbm-row__name";
    var more = on && needs.body.contains(on) ? on.dataset.more : "";
    state.greet.needs = fillNeeds(needs.body, {
      items: items, unavailable: needs.data.calendarMissing ? ["calendar"] : needs.data.unavailable,
      dismissalsUnread: needs.data.dismissalsUnread || needs.data.calendarUnread });
    apply();
    greetText();
    if (key) needs.body.querySelectorAll(".home2__need").forEach(function (li) {
      if (li.dataset.dismiss === key && !li.hidden) li.querySelector(piece).focus({ preventScroll: true });
    });
    more = more && needs.body.querySelector('[data-more="' + more + '"]');
    if (more) more.focus({ preventScroll: true });
  }
  // The Calendar rows (#178) come by a read of their own, so the list is
  // drawn without waiting for Google and they take their place in it when
  // they arrive: after the kinds the server names in `after`. Read again when
  // the member comes back to this tab, where a session may have been saved
  // from one of them. A row dismissed here never returns with an older answer.
  var CALENDAR_URL = "/api/portal/home/needs/calendar";
  var calendar = { on: false, answer: null, shown: "", gone: {} };
  function placeCalendar() {
    var d = calendar.answer;
    if (!d || !needs.data) return;
    var text = JSON.stringify(d);
    if (calendar.shown === text) return;
    calendar.shown = text;
    var items = needs.data.items.filter(function (it) { return it.kind !== "calendar"; });
    var rows = (d.items || []).filter(function (it) { return !calendar.gone[it.dismiss]; });
    var missing = (d.unavailable || []).length > 0, was = needs.data;
    if (!rows.length && items.length === was.items.length && missing === !!was.calendarMissing
        && !!d.dismissalsUnread === !!was.calendarUnread) return;     // nothing to draw
    var at = 0;
    while (at < items.length && d.after.indexOf(items[at].kind) >= 0) at++;
    items.splice.apply(items, [at, 0].concat(rows));
    needs.data.items = items;
    needs.data.calendarMissing = missing;
    needs.data.calendarUnread = !!d.dismissalsUnread;
    // The rows may have moved under the pointer: a press meant for the row
    // that was there does nothing.
    needs.pressed = Date.now();
    drawNeeds();
  }
  function readCalendar() {
    if (!calendar.on) return;
    fetch(CALENDAR_URL, { credentials: "same-origin" }).then(function (r) {
      if (r.status === 404) return { items: [], after: [] };     // switched off since
      if (!r.ok) throw new Error("the server answered " + r.status);
      return r.json();
    }).catch(function () {
      // Rows already shown stay; otherwise the panel says some are missing.
      return calendar.answer || { items: [], after: [], unavailable: ["calendar"] };
    }).then(function (d) { calendar.answer = d; placeCalendar(); });
  }
  function dropNeeds(gone) {
    if (!needs.data) return;
    needs.data.items = needs.data.items.filter(function (it) {
      if (!it.dismiss || !gone(it.dismiss)) return true;
      if (it.kind === "calendar") calendar.gone[it.dismiss] = true;
      return false;
    });
    drawNeeds();
  }
  if (dismissChannel) dismissChannel.onmessage = function (ev) {
    if (ev.data && ev.data.key) dropNeeds(function (k) { return k === ev.data.key; });
  };
  if (courseChannel) courseChannel.onmessage = function (ev) {
    var id = ev.data && ev.data.dismissed;
    if (id) dropNeeds(function (k) { return k.indexOf("course:" + id + ":") === 0; });
  };
  function sayNotDismissed(text) {
    if (window.CBMDialog && CBMDialog.message) CBMDialog.message({ title: "Not dismissed", text: text });
    else message(text);
  }
  // The keyboard goes to the Dismiss now in the pressed one's place, else to
  // the panel's Options.
  function focusAfter(at) {
    var left = Array.prototype.filter.call(needs.body.querySelectorAll(".home2__dismiss"), function (b) {
      return !b.closest(".home2__need").hidden;
    });
    var next = left[Math.min(at, left.length - 1)];
    var frame = needs.body.closest(".home2__frame");
    if (!next && frame) next = frame.querySelector(".home2__options button");
    if (next) next.focus({ preventScroll: true });
  }
  function dismissNeed(it, at) {
    var key = it.dismiss, body = { key: key };
    if (typeof it.count === "number") body.count = it.count;
    needs.leaving[key] = true;
    drawNeeds();
    focusAfter(at);
    fetch(it.dismissUrl || DISMISS_URL, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) {
        if (!r.ok) {
          var e = new Error("refused");
          e.detail = d && typeof d.detail === "string" ? d.detail : "";
          throw e;
        }
        delete needs.leaving[key];
        // A staff queue that grew since the page was drawn: nothing was
        // dismissed, and the row returns with its new count.
        if (d && d.dismissed === null) {
          it.count = d.count;
          it.reason = d.reason;
          drawNeeds();
          sayNotDismissed("More items have joined \u201c" + it.name + "\u201d since this page was opened: "
            + d.reason + " now. Press the \u00d7 again to dismiss them all.");
          return;
        }
        dropNeeds(function (k) { return k === key; });
        if (dismissChannel) dismissChannel.postMessage({ key: key });
        if (it.kind === "course" && courseChannel) courseChannel.postMessage({ dismissed: key.split(":")[1] });
      });
    }).catch(function (e) {
      delete needs.leaving[key];
      drawNeeds();
      sayNotDismissed("The reminder stays on the list. "
        + ((e && e.detail) || "The server did not answer. Try again in a minute."));
    });
  }

  // The one drawing of Dismiss on this page (Doug, 12-23-26, #166): a small
  // x in a bordered square, a real button whose tooltip and spoken name say
  // Dismiss. The home page's news rows take it too.
  var X_SVG = '<svg viewBox="0 0 12 12" aria-hidden="true" focusable="false"><path d="M1.5 1.5l9 9m0-9l-9 9" '
    + 'fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/></svg>';
  function dismissButton(name) {
    var b = el("button", "home2__dismiss");
    b.type = "button";
    b.title = "Dismiss";
    b.setAttribute("aria-label", "Dismiss: " + name);
    b.innerHTML = X_SVG;
    return b;
  }

  function needRow(it) {
    var li = el("li", "cbm-row home2__need" + (it.urgent ? " cbm-row--urgent" : ""));
    // A click or double click anywhere on the row opens the item, as the
    // bold name does (Doug, 11-20-26). A double click opens it once.
    var lastOpen = 0;
    li.addEventListener("click", function (ev) {
      if (ev.target.closest && ev.target.closest("a")) return;   // the name's own handler
      var now = Date.now();
      if (now - needs.pressed < DISMISS_PAUSE) return;   // the second click of a double click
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
    // Every row the server gives a key can be dismissed (UI-19): at once,
    // with no pop-up, here and in every other open tab, and stored on the
    // server so it stays away on every computer. It cannot be undone.
    if (it.dismiss) {
      li.dataset.dismiss = it.dismiss;
      var dis = dismissButton(it.name);
      dis.addEventListener("click", function (ev) {
        ev.stopPropagation();
        // The next row moves up under the pointer, and a dismissal is
        // final, so the second click of a double click does nothing.
        var now = Date.now();
        if (now - needs.pressed < DISMISS_PAUSE) return;
        needs.pressed = now;
        var shown = Array.prototype.filter.call(needs.body.querySelectorAll(".home2__dismiss"), function (b) {
          return !b.closest(".home2__need").hidden;
        });
        dismissNeed(it, shown.indexOf(dis));
      });
      li.appendChild(dis);
    }
    return li;
  }

  // How many rows of one kind show before "Show N more" (Doug's option C).
  var NEED_LIMIT = 3;
  var DISMISS_PAUSE = 500;   // milliseconds
  // Each kind's words for one row and for several (UI-32).
  var NEED_MORE_WORDS = {
    contact: ["client to contact", "clients to contact"],
    partner: ["partner to contact", "partners to contact"],
    funder: ["funder to contact", "funders to contact"],
    nocontact: ["client with no contact", "clients with no contact"],
    overdue: ["overdue session", "overdue sessions"],
    notes: ["session without notes", "sessions without notes"],
    email: ["email waiting for a reply", "emails waiting for a reply"],
    summary: ["meeting summary to review", "meeting summaries to review"],
    "new": ["newly assigned client", "newly assigned clients"],
    calendar: ["calendar meeting with no session", "calendar meetings with no session"],
    reportq: ["question about your reports", "questions about your reports"],
    report: ["report update", "report updates"],
    review: ["email template to review", "email templates to review"],
    reviewed: ["email template decided on", "email templates decided on"],
    wording: ["template with new shared wording", "templates with new shared wording"],
    calls: ["call campaign", "call campaigns"],
    declined: ["declined assignment", "declined assignments"],
    feedback: ["new feedback answer", "new feedback answers"],
  };

  var DOWN_SVG = '<svg viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M3 5.5l5 5 5-5" fill="none" '
    + 'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  // The row under a kind's third row: one button as wide as the panel, never
  // a link, that opens the kind's other rows in place and closes them again.
  // Its arrow stands under the x's and turns up while the rows are open.
  function needMore(kind, rows, opened) {
    var extra = rows.slice(NEED_LIMIT);
    var li = el("li", "cbm-row home2__more");
    var btn = el("button", "home2__morebtn");
    btn.type = "button";
    btn.setAttribute("data-more", kind);
    var words = NEED_MORE_WORDS[kind] || ["reminder", "reminders"];
    var closed = "Show " + extra.length + " more " + words[extra.length === 1 ? 0 : 1];
    var fewer = "Show fewer " + words[1];
    var label = el("span", null, closed);
    btn.appendChild(label);
    var arrow = el("span", "home2__morearrow");
    arrow.innerHTML = DOWN_SVG;
    btn.appendChild(arrow);
    btn.setAttribute("aria-expanded", "false");
    if (opened[kind]) {      // still open after a row was dismissed
      extra.forEach(function (r) { r.hidden = false; });
      btn.setAttribute("aria-expanded", "true");
      label.textContent = fewer;
    }
    btn.addEventListener("click", function () {
      var open = btn.getAttribute("aria-expanded") !== "true";
      opened[kind] = open;
      extra.forEach(function (r) { r.hidden = !open; });
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      label.textContent = open ? fewer : closed;
      // Closing returns the button to just under the kind's third row.
      if (!open && btn.scrollIntoView) btn.scrollIntoView({ block: "nearest" });
    });
    li.appendChild(btn);
    return li;
  }

  function fillNeeds(body, data) {
    var opened = body._opened = body._opened || {};   // the kinds showing all their rows
    clearBody(body);
    var items = data.items || [];
    if (!items.length) nothing(body, "No reminders right now.");
    else {
      // One column, always, every kind in it (Doug, 12-23-26, #166).
      var ul = el("ul", "cbm-rows home2__needs");
      // A member's own kinds show NEED_LIMIT rows each, then a button that
      // opens the rest in place (Doug's option C, 12-07-26). Not
      // remembered: every page load starts closed. The counts stay full.
      var groups = {};
      items.forEach(function (it) {
        if (it.kind === "staff" || it.kind === "course") { ul.appendChild(needRow(it)); return; }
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
        if (g.rows.length > NEED_LIMIT) ul.insertBefore(needMore(kind, g.rows, opened), g.last.nextSibling);
      });
      body.appendChild(ul);
    }
    var rc = body.closest && body.closest(".home2__frame");
    rc = rc && rc.querySelector(".home2__needscount");
    if (rc) { rc.textContent = items.length ? String(items.length) : ""; rc.hidden = !items.length; }
    if ((data.unavailable || []).length) {
      var p = el("p", "cbm-panel__note home2__partial",
        "Some items could not be read and are not shown. Reload the page to try again.");
      body.appendChild(p);
    }
    if (data.dismissalsUnread) {
      body.appendChild(el("p", "cbm-panel__note home2__partial",
        "Your dismissed reminders could not be read, so some may show again. Reload the page to try again."));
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
      needs.body = body;
      needs.data = { items: data.items || [], unavailable: data.unavailable, dismissalsUnread: data.dismissalsUnread };
      drawNeeds();
      calendar.shown = "";
      placeCalendar();
      // My Email's unread count came from the same inbox run.
      var n = data.unreadTotal;
      if (n && state.hooks.badge) state.hooks.badge("/myemail/", n, n + " unread conversation" + (n === 1 ? "" : "s"));
    }).catch(function (e) {
      // The panel says one line; the rest of the page stands (§ 4.1). The
      // counts go back on the applications in the bar, so none is lost.
      clearBody(body);
      note(body, "Your reminders could not be read: " + e.message + ". Reload the page to try again.");
      apply();
      if (state.hooks.badgesFallback) state.hooks.badgesFallback();
    });
  }

  // --- My Analytics (Doug, 12-13-26) -------------------------------------------------
  // One read (GET /api/portal/home/mine): the member's own dashboard, drawn
  // by the Analytics engine with the shared chart renderer. No drill-down,
  // download or refresh is offered here. A member with no figures of their
  // own (no mentor profile, a profile typed Member, no dashboard) has no
  // panel; a read that failed says so and offers Try again (UI-29).
  var MINE_URL = "/api/portal/home/mine";

  function asOf(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    return isNaN(d) ? "" : d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  }

  // The engine's panels in the engine's own grid, as the Analytics
  // application lays them out.
  function drawPanels(grid, panels) {
    panels.forEach(function (p) {
      var span = Math.max(3, Math.min(12, p.width || 4));
      var art = el("article", "an-panel"); art.style.setProperty("--span", span);
      var head = el("header", "an-panel__head");
      head.appendChild(el("h3", null, p.title));
      var res = p.result || {};
      head.appendChild(el("span", "an-panel__meta",
        res.error ? "" : (res.cached ? "as of " + asOf(res.computedAt) : "live")));
      var bd = el("div", "an-panel__body");
      art.appendChild(head); art.appendChild(bd); grid.appendChild(art);
      // A figure that has no earlier period to compare with says nothing
      // here; the application's own page gives the reason on hover.
      var shown = p;
      if (p.comparison && !p.comparison.available) {
        shown = {};
        Object.keys(p).forEach(function (k) { if (k !== "comparison") shown[k] = p[k]; });
      }
      try { CBMCharts.renderPanel(bd, shown, {}); }
      catch (e) { bd.appendChild(el("p", "anc-err", "Could not render this panel.")); }
    });
  }

  function mineFailed(frames) {
    var sec = frames.mine, body = sec._body;
    clearBody(body);
    var p = note(body, "This panel could not load. ");
    var again = el("button", "cbm-action--second home2__rowact home2__again", "Try again");
    again.type = "button";
    again.addEventListener("click", function () { loadMine(frames); });
    p.appendChild(again);
    sec._absent = false;
    apply();
  }

  function loadMine(frames) {
    if (!frames.mine) return;
    var sec = frames.mine, body = sec._body;
    clearBody(body);
    var read = fetch(MINE_URL, { credentials: "same-origin" }).then(function (r) {
      if (!r.ok) throw new Error("the server answered " + r.status);
      return r.json();
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(body, read);
    read.then(function (data) {
      if (data && !data.available && data.reason === "error") { mineFailed(frames); return; }
      if (!data || !data.available || !(data.panels || []).length || typeof CBMCharts === "undefined") {
        // Nothing of the member's own to show: no panel at all, never a
        // panel of zeros or an empty box.
        sec._absent = true;
        apply();
        return;
      }
      var box = el("div", "home2__chapter home2__mine");
      var grid = el("div", "an__grid");
      box.appendChild(grid);
      body.appendChild(box);
      drawPanels(grid, data.panels);
      sec._absent = false;
      apply();
    }).catch(function () { mineFailed(frames); });
  }

  // --- At the chapter (phase 4) ----------------------------------------------------
  // One read (GET /api/portal/home/chapter): the chapter's numbers for the
  // calendar year beside the member's own. Since Doug's rulings of 12-13-26
  // this is the page's fallback where Analytics is switched off; the call
  // campaigns that name the member's team are Reminders.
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
    if ((data.unavailable || []).length) {
      note(body, shown
        ? "Part of this panel could not be read. Reload the page to try again."
        : "The chapter's numbers could not be read. Reload the page to try again.");
    } else if (!shown) {
      nothing(body, "The chapter's numbers are not available at the moment.");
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
    read.then(function (data) { fillChapter(body, data); apply(); }).catch(function (e) {
      clearBody(body);
      note(body, "The chapter's numbers could not be read: " + e.message + ". Reload the page to try again.");
      apply();
    });
  }

  // The Analytics frame holds today's analytics panel and Upcoming events holds
  // the events rail, each moved in by id (Doug, 11-18-26: separate panels).
  function moveIn(body, id, def) {
    var box = el("div", "home2__chapter");
    var node = document.getElementById(id);
    if (node) box.appendChild(node);
    body.appendChild(box);
    if (def.note) nothing(body, def.note);
    return node;
  }

  // --- Chapter News (phase 5) -------------------------------------------------------
  // GET /api/portal/home/news: the member's items not yet put away, in order,
  // each Unread or Opened (the server's news/rules.py decides). Dismiss and I
  // have read this act in place (ruling 1); Past news opens below the list.
  var NEWS_URL = "/api/portal/home/news";

  function readJson(r) {
    return r.json().catch(function () { return null; }).then(function (d) {
      if (!r.ok) throw new Error((d && d.detail) || ("the server answered " + r.status));
      return d;
    });
  }

  // Opening an item counts as reading it (Doug, 12-24-26, #172): the number
  // goes down at once and the item stays until it is dismissed. An item to
  // confirm is not read by opening it, and where the CRM cannot record an
  // opening nothing changes. An opening that could not be recorded is not
  // reported: the item is marked Unread again and the text stays open.
  function newsOpened(sec, it) {
    if (!sec._recordsOpening || it.state !== "Unread" || it.importance === "Must acknowledge") return;
    // The item's rows as they are now, in the list and in Past news: either
    // may have been drawn again meanwhile.
    function mark(from, to) {
      sec.querySelectorAll(".news-item").forEach(function (li) {
        if (li._news.id === it.id && li._news.state === from) CBMNews.setState(li, to);
      });
      newsCount(sec);
    }
    mark("Unread", "Opened");
    // Sent after busy.js's 150 ms, so the title shows no spinner: the item is
    // already open and there is nothing to wait for.
    setTimeout(function () {
      fetch(NEWS_URL + "/" + encodeURIComponent(it.id) + "/open", {
        method: "POST", credentials: "same-origin", keepalive: true,
      }).then(readJson).then(function (d) {
        if (d.recorded) mark("Unread", "Opened"); else mark("Opened", "Unread");
      }).catch(function () { mark("Opened", "Unread"); });
    }, 200);
  }

  // The number beside the title: the items in the list still Unread.
  function newsCount(sec) {
    var count = sec.querySelector(".home2__newscount");
    if (!count) return;
    var n = Array.prototype.filter.call(sec._body.querySelectorAll(".news-item"), function (li) {
      return li._news.state === "Unread" && !li.closest(".home2__past");
    }).length;
    count.textContent = n ? n + " unread" : "";
    count.hidden = !n;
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
      // Past news, when it is open, stays open and says how the item now stands.
      loadNews(sec, true, !!(sec._past && !sec._past.hidden));
    }).catch(function (e) {
      done();
      message("That could not be recorded: " + e.message + ".");
    });
  }

  // Past news opens below the list; its switch is in the panel's Options.
  function togglePast(sec) {
    var wrap = sec._past;
    if (!wrap) return;
    var open = wrap.hidden;
    wrap.hidden = !open;
    apply();
    if (!open) return;
    // A collapsed panel opens, so the past news asked for can be seen.
    if (sec.classList.contains("cbm-panel--collapsed")) {
      toggleList("collapsed", sec._def.key, false);
      apply(); save();
    }
    loadPast(sec);
  }

  function loadPast(sec) {
    var wrap = sec._past;
    clearBody(wrap);
    var read = fetch(NEWS_URL + "/past", { credentials: "same-origin" }).then(readJson);
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(wrap, read);
    read.then(function (d) {
      clearBody(wrap);
      wrap.appendChild(el("h3", "cbm-label home2__sublabel", "Past news"));
      var items = d.items || [];
      if (!items.length) { note(wrap, "There is no past news yet."); return; }
      var ul = el("ul", "cbm-rows home2__news");
      items.forEach(function (it) { 
        ul.appendChild(CBMNews.item(it, {
          past: true,
          onOpen: function (item) { newsOpened(sec, item); },
          onAct: function (item, action, btn) { newsAct(sec, item, action, btn); },
          dismissButton: dismissButton,
        }));
      });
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
    sec._recordsOpening = !!data.recordsOpening;
    if (items.length) {
      var ul = el("ul", "cbm-rows home2__news");
      items.forEach(function (it) {
        ul.appendChild(CBMNews.item(it, {
          onOpen: function (item) { newsOpened(sec, item); },
          onAct: function (item, action, btn) { newsAct(sec, item, action, btn); },
          dismissButton: dismissButton,
        }));
      });
      body.appendChild(ul);
    }
    if (!items.length) nothing(body, "No unread news.");
    var past = el("div", "home2__past");
    past.hidden = true;
    body.appendChild(past);
    sec._past = past;
    if (state.newsDigest) loadDigest();
    newsCount(sec);
    apply();
  }

  // The weekly digest's opt-out (phase 7): the preference news.digest,
  // {weekly: false} to stop it. Offered only while the digest is on, as an
  // item of Chapter News's Options that shows a tick while it is on.
  var DIGEST_PREF = "/api/portal/preferences/news.digest";
  var digestWanted = null;
  function loadDigest() {
    if (digestWanted !== null) return;
    fetch(DIGEST_PREF, { credentials: "same-origin" }).then(readJson).then(function (d) {
      digestWanted = !(d && d.value && d.value.weekly === false);
    }).catch(function () { /* the item shows ticked: the default */ });
  }
  function setDigest(want) {
    message("");
    fetch(DIGEST_PREF, {
      method: "PUT", credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ value: { weekly: want } }),
    }).then(readJson).then(function () { digestWanted = want; }).catch(function (e) {
      message("Your digest choice was not saved: " + e.message + ".");
    });
  }

  function loadNews(sec, quiet, pastOpen) {
    if (!sec) return;
    var read = fetch(NEWS_URL, { credentials: "same-origin" }).then(readJson);
    if (!quiet && window.CBMBusy && CBMBusy.loading) CBMBusy.loading(sec._body, read);
    read.then(function (data) {
      // The CRM has no Chapter News yet: the frame stays away.
      if (!data.available) { sec._absent = true; state.newsBlocks = false; apply(); return; }
      sec._absent = false;
      fillNews(sec, data);
      if (pastOpen) { sec._past.hidden = false; apply(); loadPast(sec); }
    }).catch(function (e) {
      clearBody(sec._body);
      note(sec._body, "The news could not be read: " + e.message + ". Reload the page to try again.");
      apply();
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
      // Nothing to show: the sentence moves up beside the title and the box
      // below goes. A collapsed panel is the member's own choice and shows
      // its title alone, so the two are never mistaken for each other.
      var rail = key === "events" ? railState(sec) : null;
      if (rail) {
        // The filter's state in words on the panel, and the mark on Options,
        // where the filter is changed (UI-31).
        sec._filterLine.textContent = rail.filtered;
        sec._filterLine.hidden = !rail.filtered || !!rail.empty;
        sec._options.btn.classList.toggle("home2__dirbtn--filtered", !!rail.filtered);
      }
      var said = nothingLine(sec._body, rail && rail.empty);
      sec.classList.toggle("home2__frame--empty", !!said);
      sec._line.textContent = said;
      sec._line.hidden = !said || collapsed;
      sec.hidden = hidden || !!sec._absent;
      if (hidden && !sec._absent) hiddenNames.push(sec._def);
    });
    // A hidden panel is shown again in My Settings, under Home page. Only
    // where My Settings is switched off does the page keep its own way back:
    // one "Hidden panels" drop-down at the bottom, while something is hidden.
    state.hiddenNames = hiddenNames;
    var bar = view.querySelector(".home2__hidden");
    bar.hidden = state.memberSettings || !hiddenNames.length;
    if (bar.hidden && state.hiddenMenu) state.hiddenMenu.shut();
  }
  function hiddenPanelsMenu() {
    var d = dropShell("Hidden panels", "home2Hidden");
    d.wrap.classList.add("home2__hiddenmenu");
    d.fill = function () {
      d.menu.textContent = "";
      (state.hiddenNames || []).forEach(function (f) {
        optItem(d, "Show " + f.title, function () {
          toggleList("hidden", f.key, false);
          apply(); save();
        });
      });
    };
    return d;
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
  // Back on this tab after My Settings (or another computer) changed which
  // panels show: read the choice again, so the page follows it and a later
  // save here never puts back what was undone there.
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState !== "visible" || !state.view) return;
    loadPrefs();
    rereadMentoring();
    readCalendar();
  });

  // --- render -------------------------------------------------------------------
  function render(data, hooks) {
    state.hooks = hooks || {};
    state.canOpen = false;   // until the Chapter Analytics read says otherwise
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
    if (frames.events) {
      // The line that says the list is narrowed sits above the list.
      // Not a status region: the shared pop-up turns those into pop-ups, and
      // this is a standing fact about the list, not a message.
      var fl = el("p", "home2__filterline"); fl.hidden = true;
      frames.events._body.appendChild(fl);
      frames.events._filterLine = fl;
      // The list is drawn, filtered and redrawn by its own code (app.js):
      // follow it, so the panel's words and its one-line form keep up. (The
      // view is not in the document yet, so the node comes from the move.)
      var railNode = moveIn(frames.events._body, "eventsRail", frames.events._def);
      if (railNode && window.MutationObserver) {
        if (state.railObserver) state.railObserver.disconnect();
        state.railObserver = new MutationObserver(function () { apply(); });
        state.railObserver.observe(railNode, { childList: true, subtree: true, attributes: true,
                                               attributeFilter: ["hidden"] });
      }
    }

    var msg = el("p", "home2__msg"); msg.setAttribute("role", "status"); msg.hidden = true;
    main.appendChild(msg);
    var hiddenBar = el("div", "home2__hidden"); hiddenBar.hidden = true;
    state.memberSettings = !!home.memberSettings;
    state.hiddenMenu = hiddenPanelsMenu();
    hiddenBar.appendChild(state.hiddenMenu.wrap);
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
    loadMentoring(frames);
    loadMyEvents(frames, now);
    loadNeeds(frames);
    calendar = { on: !!(frames.needs && home.calendarReminders), answer: null, shown: "", gone: {} };
    readCalendar();
    loadMine(frames);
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
      if (pair[0] === "analytics") sec._absent = !shown;
    });
    apply();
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
    if (state.railObserver) { state.railObserver.disconnect(); state.railObserver = null; }
    mine.body = null;
    state.fitNav = null;
    document.body.classList.remove("home2-on");
    state.view = null;
  }

  // The panels by key and title, from the one list that defines them, for
  // My Settings' list of what the home page shows.
  function panels() {
    return FRAMES.map(function (f) { return { key: f.key, title: f.title }; });
  }

  // What the Chapter Analytics read said (app.js makes the read): whether
  // this member can open the Analytics application, which decides whether
  // the panel's Options menu offers Open Analytics.
  function dashboard(body) {
    state.canOpen = !!(body && body.available && body.canOpen);
  }

  window.CBMHome = { render: render, chapterSettled: chapterSettled, leave: leave, panels: panels,
                     dashboard: dashboard };
})();
