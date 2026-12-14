/* My training record (prds/training-center-plan.md decision 10, § 5.2;
   phase 3): every completion the signed-in member has, every course and
   every attempt, newest first, in the shared grid, under the shared toolbar
   (UI-31, prds/grid-standard-plan.md): no filter, so the toolbar holds the
   count, Print, Download CSV and Options. Print is the browser's
   own print (the print rules in styles.css keep the name and the date and
   drop the buttons); Download CSV fetches /api/courses/record.csv with the
   browser's time zone, so the file's times read as the page's do. Built
   with DOM calls, never innerHTML from data. Buttons are never disabled or
   hidden (the root CLAUDE.md convention). */
(function () {
  "use strict";

  var API = "/api/courses";
  var st = { data: null, grid: null };
  function $(id) { return document.getElementById(id); }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }

  function api(path) {
    return fetch(API + path, { credentials: "same-origin" }).then(function (r) {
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
    $("recordView").hidden = true;
    $("signin").hidden = true;
  }

  function say(text) { $("barMsg").textContent = text || ""; }

  function two(n) { return (n < 10 ? "0" : "") + n; }

  // A completion's date and time in the member's own time, MM-DD-YY HH:MM,
  // as the Training center's History pop-up shows it (center.js when()).
  function when(r) {
    var d = new Date(r.completedAt);
    if (isNaN(d.getTime())) return r.date;
    return two(d.getMonth() + 1) + "-" + two(d.getDate()) + "-" + two(d.getFullYear() % 100) +
      " " + two(d.getHours()) + ":" + two(d.getMinutes());
  }

  function today() {
    var d = new Date();
    return two(d.getMonth() + 1) + "-" + two(d.getDate()) + "-" + two(d.getFullYear() % 100);
  }

  function zone() {
    try { return Intl.DateTimeFormat().resolvedOptions().timeZone || ""; } catch (e) { return ""; }
  }

  function draw() {
    var rows = st.data.rows;
    var body = $("rows");
    body.textContent = "";
    rows.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", "trc__course", r.title));
      tr.appendChild(el("td", "", r.revision));
      tr.appendChild(el("td", "", String(r.attempt)));
      var at = el("td", "", when(r));
      at.setAttribute("data-sort", r.completedAt);
      tr.appendChild(at);
      tr.appendChild(el("td", r.note ? "tr__note" : "", r.note || ""));
      body.appendChild(tr);
    });
    // The printed page names whose record it is and when it was printed.
    $("printedLine").textContent = "Training record of " + st.data.user.name + ", printed " + today() + ".";
    if (!st.grid) {
      st.grid = CBMGrid.enhance($("grid"), {
        key: "courses.record", sort: [{ col: "completed", dir: "desc" }],
        // No filter, and a short list: the count, the page's actions, Options.
        toolbar: {
          host: $("recordBar"), noun: "completion|completions", search: false,
          actions: $("recordActions"),
          empty: "You have not completed a course yet. Your completions are listed here as you finish them.",
        },
      });
    } else st.grid.refresh();
    st.grid.bar.drawn({ shown: rows.length, total: rows.length });
  }

  function download() {
    if (!st.data) { say("Your record has not been read yet. Reload the page, then press Download CSV."); return; }
    var done = window.CBMBusy && CBMBusy.start ? CBMBusy.start($("downloadBtn")) : function () {};
    fetch(API + "/record.csv?tz=" + encodeURIComponent(zone()), { credentials: "same-origin" }).then(function (r) {
      if (!r.ok) return r.json().catch(function () { return null; }).then(function (d) {
        throw new Error((d && d.detail) || ("The server answered " + r.status + "."));
      });
      var name = (r.headers.get("Content-Disposition") || "").replace(/^.*filename="([^"]+)".*$/, "$1") || "training-record.csv";
      return r.blob().then(function (b) {
        var a = el("a");
        a.href = URL.createObjectURL(b);
        a.download = name;
        document.body.appendChild(a);
        a.click();
        setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
        say("Downloaded " + name + ".");
      });
    }).catch(function (e) { say("The file could not be made: " + e.message); })
      .then(function () { done(); });
  }

  function start() {
    var p = api("/record").then(function (d) {
      st.data = d;
      $("signin").hidden = true;
      $("userBar").hidden = false;
      $("whoName").textContent = d.user.name;
      $("recordView").hidden = false;
      draw();
    }).catch(function (e) {
      if (e.status === 401) {
        $("userBar").hidden = true;
        $("signin").hidden = false;
        CBMSignIn.mount($("signin"), { title: "Sign in to see your training record", onSignedIn: start });
        return;
      }
      if (e.status === 404) { fail("The Training center is not switched on."); return; }
      fail(e.message);
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(document.querySelector(".tc"), p);
  }

  $("homeBtn").addEventListener("click", function () { location.href = "/"; });
  $("centerBtn").addEventListener("click", function () { location.href = "/courses/"; });
  $("printBtn").addEventListener("click", function () {
    if (!st.data) { say("Your record has not been read yet. Reload the page, then press Print."); return; }
    window.print();
  });
  $("downloadBtn").addEventListener("click", download);
  // Sign out, as in every other application: the portal ends the session.
  $("logoutBtn").addEventListener("click", function () {
    fetch("/api/portal/logout", { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" }, body: "{}" })
      .catch(function () {})
      .then(function () { location.href = "/"; });
  });
  start();
})();
