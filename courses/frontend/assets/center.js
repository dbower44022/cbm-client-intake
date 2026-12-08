/* The Training center (prds/training-center-plan.md § 5.1, phase 1): every
   course the member may take, in one panel per team, each once with the
   other teams it is for named on its row. The filter (Available, Completed,
   All) and the search box work in the browser on what /api/courses/center
   returned. Built with DOM calls, never innerHTML from data. Buttons are
   never disabled or hidden (the root CLAUDE.md convention).

   Phase 2: Other actions ▾ holds Restart (completed courses) and History
   (any course with a completion); each opens a pop-up, never the browser's
   confirm or alert (the Manage view's action rules, v0.394.0). */
(function () {
  "use strict";

  var API = "/api/courses";
  var data = null;
  function $(id) { return document.getElementById(id); }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }

  function api(path, opts) {
    var o = opts || {};
    o.credentials = "same-origin";
    return fetch(API + path, o).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) {
        if (!r.ok) {
          var e = new Error((d && d.detail) || ("The server answered " + r.status + "."));
          e.status = r.status;
          throw e;
        }
        return d;
      });
    });
  }

  function fail(text) {
    $("msgText").textContent = text;
    $("msgView").hidden = false;
    $("listView").hidden = true;
    $("signin").hidden = true;
  }

  function notice(text) {
    $("notice").textContent = text || "";
    $("notice").hidden = !text;
  }

  // --- Other actions ▾ and the pop-up --------------------------------------
  function closeMenus() {
    Array.prototype.forEach.call(document.querySelectorAll(".tcc__menu"), function (m) { m.hidden = true; });
    Array.prototype.forEach.call(document.querySelectorAll(".tcc__menuwrap > button"), function (b) {
      b.setAttribute("aria-expanded", "false");
    });
  }
  document.addEventListener("click", closeMenus);
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Escape") return;
    closeMenus();
    if (!$("popup").hidden) closePopup();
  });

  function otherActions(title, items) {
    var wrap = el("span", "tcc__menuwrap");
    var more = el("button", "cbm-action--second", "Other actions ▾");
    more.type = "button";
    more.setAttribute("aria-haspopup", "menu");
    more.setAttribute("aria-expanded", "false");
    more.setAttribute("aria-label", "Other actions for " + title);
    var ul = el("ul", "tcc__menu");
    ul.setAttribute("role", "menu");
    ul.hidden = true;
    items.forEach(function (it) {
      var li = el("li");
      li.setAttribute("role", "none");
      var b = el("button", "", it.label);
      b.type = "button";
      b.setAttribute("role", "menuitem");
      b.addEventListener("click", function (ev) { ev.stopPropagation(); closeMenus(); it.run(); });
      li.appendChild(b);
      ul.appendChild(li);
    });
    more.addEventListener("click", function (ev) {
      ev.stopPropagation();
      var open = ul.hidden;
      closeMenus();
      if (open) { ul.hidden = false; more.setAttribute("aria-expanded", "true"); }
    });
    wrap.appendChild(more);
    wrap.appendChild(ul);
    return wrap;
  }

  var lastFocus = null;
  function popupMsg(text) {
    $("popupMsg").textContent = text || "";
    $("popupMsg").hidden = !text;
  }
  function openPopup(title, body, actions) {
    lastFocus = document.activeElement;
    $("popupTitle").textContent = title;
    var b = $("popupBody");
    b.textContent = "";
    body.forEach(function (n) { b.appendChild(n); });
    popupMsg("");
    var act = $("popupActions");
    act.textContent = "";
    (actions || []).forEach(function (a) { act.appendChild(a); });
    var cancel = el("button", "cbm-action--second", actions && actions.length ? "Cancel" : "Close");
    cancel.type = "button";
    cancel.addEventListener("click", closePopup);
    act.appendChild(cancel);
    $("popup").hidden = false;
    (act.firstChild || $("popupClose")).focus();
  }
  function closePopup() {
    $("popup").hidden = true;
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  // Restart (decision 6): what it clears, what it keeps, then Restart or Cancel.
  function restartPopup(c) {
    var go = el("button", "cbm-action", "Restart");
    go.type = "button";
    go.addEventListener("click", function () {
      var done = window.CBMBusy ? CBMBusy.start(go) : function () {};
      api("/" + encodeURIComponent(c.id) + "/restart", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ asUser: data.user.id, asName: data.user.name })
      }).then(function () {
        done();
        closePopup();
        reload("You restarted " + c.title + ". Continue opens it at the first step; your earlier completions are kept.");
      }).catch(function (e) {
        done();
        popupMsg(e.message);
      });
    });
    openPopup("Restart " + c.title, [
      el("p", "", "Restart clears your ticks and your checkpoint answers in this course at revision " + c.revision + ", so you can work it again from the first step."),
      el("p", "", "It keeps every completion and its date. They stay in History, and finishing the course again records another completion beside them."),
    ], [go]);
  }

  // A completion's date and time in the member's own time, MM-DD-YY HH:MM:
  // two completions on one day must not read the same.
  function when(h) {
    var d = new Date(h.completedAt);
    if (isNaN(d.getTime())) return h.date;
    function two(n) { return (n < 10 ? "0" : "") + n; }
    return two(d.getMonth() + 1) + "-" + two(d.getDate()) + "-" + two(d.getFullYear() % 100) +
      " " + two(d.getHours()) + ":" + two(d.getMinutes());
  }

  // History: every completion of the course, newest first.
  function historyPopup(c) {
    var ul = el("ul", "tcc-history");
    c.history.forEach(function (h) {
      var li = el("li");
      li.appendChild(el("span", "tcc-history__rev", "Revision " + h.revision + ", attempt " + h.attempt));
      li.appendChild(el("span", "tcc-history__date", "Completed " + when(h)));
      ul.appendChild(li);
    });
    var n = c.history.length;
    openPopup("History of " + c.title, [
      el("p", "", n === 1 ? "You have completed this course once." : "You have completed this course " + n + " times, newest first."),
      ul,
    ], []);
  }

  function pill(tone, text) { return el("span", "cbm-pill cbm-tone--" + tone, text); }

  // What the filter keeps: Available is everything not completed at the
  // current revision (decision 5).
  function shown(c, filter, words) {
    var done = c.status.state === "completed";
    if (filter === "available" && done) return false;
    if (filter === "completed" && !done) return false;
    return !words || c.title.toLowerCase().indexOf(words) !== -1;
  }

  function remind(c, btn) {
    api("/" + encodeURIComponent(c.id) + "/remind", { method: "POST" }).then(function () {
      c.dismissed = false;
      notice("The reminder for " + c.title + " is on again.");
      draw();
    }).catch(function (e) {
      notice("The reminder could not be turned back on: " + e.message);
      btn.focus();
    });
  }

  function row(c) {
    var li = el("li", "cbm-row tcc__row");
    li.dataset.course = c.id;

    var main = el("div", "tcc__main");
    var head = el("div", "tcc__title");
    head.appendChild(el("span", "cbm-row__name", c.title));
    if (c.draft) head.appendChild(pill("navy", "Draft"));
    if (c["new"]) head.appendChild(pill("navy", "New"));
    if (c.updated) head.appendChild(pill("amber", "Updated"));
    main.appendChild(head);
    if (c.updated && c.change) main.appendChild(el("p", "tcc__change", "What changed: " + c.change));
    if (c.alsoFor && c.alsoFor.length) main.appendChild(el("p", "tcc__also", "Also for: " + c.alsoFor.join(", ")));
    li.appendChild(main);

    li.appendChild(el("span", "tcc__minutes", c.minutes ? "About " + c.minutes + " minutes" : ""));

    var st = el("span", "tcc__state tc__state--" + c.status.state, c.status.words);
    if (c.dismissed) st.appendChild(el("span", "tcc__off", "Reminder off"));
    li.appendChild(st);

    var acts = el("div", "tcc__acts");
    if (c.dismissed) {
      var again = el("button", "cbm-action--second", "Remind me again");
      again.type = "button";
      again.addEventListener("click", function () { remind(c, again); });
      acts.appendChild(again);
    }
    var label = c.status.state === "in_progress" ? "Continue"
      : (c.status.state === "completed" ? "Open" : "Start");
    var go = el("button", "cbm-action", label);
    go.type = "button";
    go.setAttribute("aria-label", label + " " + c.title);
    go.addEventListener("click", function () { window.location.href = c.url; });
    acts.appendChild(go);
    var items = [];
    if (c.status.state === "completed") items.push({ label: "Restart", run: function () { restartPopup(c); } });
    if (c.history && c.history.length) items.push({ label: "History", run: function () { historyPopup(c); } });
    if (items.length) acts.appendChild(otherActions(c.title, items));
    li.appendChild(acts);
    return li;
  }

  function draw() {
    var filter = $("filter").value;
    var words = $("search").value.trim().toLowerCase();
    var box = $("groups");
    box.textContent = "";
    var total = 0, count = 0;
    data.groups.forEach(function (g) {
      total += g.courses.length;
      var keep = g.courses.filter(function (c) { return shown(c, filter, words); });
      if (!keep.length) return;
      count += keep.length;
      var sec = el("section", "cbm-panel tcc__group");
      var head = el("div", "cbm-panel__head");
      var h = el("h2", "cbm-panel__title", g.team);
      h.appendChild(el("span", "cbm-count cbm-tone--navy", String(keep.length)));
      head.appendChild(h);
      sec.appendChild(head);
      var ul = el("ul", "cbm-rows");
      keep.forEach(function (c) { ul.appendChild(row(c)); });
      sec.appendChild(ul);
      box.appendChild(sec);
    });
    $("shownText").textContent = count + " of " + total + " courses shown";
    var none = $("noneText");
    if (!total) {
      none.textContent = "There are no courses for the applications you use yet.";
    } else if (!count) {
      none.textContent = words ? "No course title matches your search."
        : (filter === "completed" ? "You have not completed any course at its current revision yet."
          : "You have completed every course. Choose All to see them.");
    }
    none.hidden = count > 0;
  }

  // After a restart: read the list again and keep the filter and search.
  function reload(text) {
    var p = api("/center").then(function (d) {
      data = d;
      draw();
      notice(text);
    }).catch(function (e) { notice("The list could not be read again: " + e.message + " Reload the page."); });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("groups"), p);
  }

  function start() {
    var p = api("/center").then(function (d) {
      data = d;
      $("signin").hidden = true;
      $("userBar").hidden = false;
      $("whoName").textContent = d.user.name;
      // The report team's way in (TC2): shown only to them.
      $("reportLink").hidden = !d.reportAllowed;
      $("listView").hidden = false;
      draw();
    }).catch(function (e) {
      if (e.status === 401) {
        $("userBar").hidden = true;
        $("signin").hidden = false;
        CBMSignIn.mount($("signin"), { title: "Sign in to see your courses", onSignedIn: start });
        return;
      }
      if (e.status === 404) { fail("The Training center is not switched on."); return; }
      fail(e.message);
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(document.querySelector(".tc"), p);
  }

  // Sign out, as in every other application: the portal ends the session.
  $("logoutBtn").addEventListener("click", function () {
    fetch("/api/portal/logout", { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" }, body: "{}" })
      .catch(function () {})
      .then(function () { location.href = "/"; });
  });
  // My training record (phase 3, decision 10): every completion, printable.
  $("recordBtn").addEventListener("click", function () { location.href = "/courses/record"; });
  $("popupClose").addEventListener("click", closePopup);
  $("popupBackdrop").addEventListener("click", closePopup);
  $("filter").addEventListener("change", function () { if (data) draw(); });
  $("search").addEventListener("input", function () { if (data) draw(); });
  start();
})();
