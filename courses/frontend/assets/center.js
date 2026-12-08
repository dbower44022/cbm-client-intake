/* The Training center (prds/training-center-plan.md § 5.1, phase 1): every
   course the member may take, in one panel per team, each once with the
   other teams it is for named on its row. The filter (Available, Completed,
   All) and the search box work in the browser on what /api/courses/center
   returned. Built with DOM calls, never innerHTML from data. Buttons are
   never disabled or hidden (the root CLAUDE.md convention). */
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
    // Restart and History go in Other actions here in phase 2.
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
  $("filter").addEventListener("change", function () { if (data) draw(); });
  $("search").addEventListener("input", function () { if (data) draw(); });
  start();
})();
