/* Logins and their Contacts (prds/user-administration-plan.md U6, phase 3a).
 * Every login, the Contact its mentor profile names or why there is none,
 * and where the Contact's four fields differ from the login's. Part 1 only
 * links; it never changes a name or a phone. CRM administrators only. */
(function () {
  "use strict";

  var API = "/users/api";
  var report = null;
  var grid = null;
  var TYPE_WORDS = { regular: "Regular", admin: "Administrator", portal: "Portal user",
                     api: "API user", system: "System", "super-admin": "Super administrator" };

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  async function api(path, method) {
    var resp = await fetch(API + path, { method: method || "GET", credentials: "same-origin" });
    var data = null;
    try { data = await resp.json(); } catch (e) {}
    if (!resp.ok) {
      var err = new Error((data && typeof data.detail === "string" && data.detail) || ("Request failed (" + resp.status + ")"));
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  function failed(err) {
    if (err.status === 401) { location.href = "/?next=" + encodeURIComponent("/users/contact-links.html"); return; }
    $("mainView").hidden = true;
    $("msgText").textContent = (err.status === 404 && /Not Found/.test(err.message))
      ? "Linking logins to their Contacts is not switched on for this deployment."
      : err.message;
    $("msgView").hidden = false;
  }

  function linkWords(r) {
    if (r.state === "linked") return "Linked";
    if (r.state === "to_link") return "Not linked yet: the next check links it";
    return r.reason || "";
  }

  // --- the grid's toolbar and filter (UI-31; prds/grid-standard-plan.md) ---------------
  // The toolbar, the filter panel, the count, the search and nothing-found
  // are the shared ones (/shared/gridbar.js). This page declares one filter,
  // Show, and opens on the logins that differ from their Contact (a starting
  // view): those are the ones to act on.
  // Show takes several values (#139; one while the setting FILTER_SEVERAL is
  // off): a login passes when it fits ANY ticked choice. The test is handed
  // one text or the whole list of ticked choices. Its start is written as
  // one value, so the grid opens the same in both states.
  // Its choices are views that do not cover every login, so with both boxes
  // ticked it still filters: only the logins that differ or have no Contact
  // show, and the grid says "Filtered by: Show" (Doug's ruling FM5, 12-16-26;
  // UI-31). The shared toolbar reads every box of a fixed list as no filter,
  // so the choices are given by a function, on purpose; Show everything then
  // unticks both boxes. `views: true` is read by no script, it marks the
  // exception for tests/test_filter_several_views.py.
  var SHOW_VIEWS = [{ value: "differs", label: "Differs from its Contact" },
                    { value: "unlinked", label: "Has no Contact" }];
  function showKnown(v) { return SHOW_VIEWS.some(function (o) { return o.value === v; }); }
  var LINK_FILTERS = [
    { key: "show", label: "Show", kind: "several", was: "one", start: "differs", views: true,
      options: function () { return SHOW_VIEWS; },
      test: function (r, show) {
        return CBMGridBar.listOf(show).some(function (v) {
          return v === "differs" ? !!(r.differences && r.differences.length) : v === "unlinked" ? r.state !== "linked" : false;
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
  function rowText(r) {
    return [r.name, r.userName, TYPE_WORDS[r.type] || r.type, r.contactName, linkWords(r), (r.profiles || []).join(" "),
            (r.differences || []).map(function (x) { return x.label + " " + (x.login || "") + " " + (x.contact || ""); }).join(" ")].join(" ");
  }
  function setupGrid() {
    if (grid) return;
    grid = CBMGrid.enhance($("grid"), {
      key: "users.contactLinks",
      toolbar: { host: $("linksBar"), noun: "login|logins", filters: LINK_FILTERS, text: rowText,
                 actions: $("linksActions"), empty: "No login to show.",
                 address: function () { return knownAddress("show", showKnown); }, onChange: draw },
    });
    grid.bar.ready.then(function () { dropUnknown(grid.bar, "show", showKnown); draw(); });
  }

  function draw() {
    var body = $("gridBody");
    body.textContent = "";
    if (!report) return;
    if (!report.field) {
      $("summary").textContent = "This CRM has no Contact link on user accounts.";
      grid.bar.drawn({ shown: 0, total: 0 });
      return;
    }
    var rows = report.rows.filter(function (r) { return grid.bar.test(r); });
    rows.forEach(function (r) {
      var tr = el("tr");
      var name = el("td"); var a = el("a", null, r.name || r.userName);
      a.href = "/users/?user=" + encodeURIComponent(r.id); name.appendChild(a); tr.appendChild(name);
      tr.appendChild(el("td", null, r.userName));
      tr.appendChild(el("td", null, TYPE_WORDS[r.type] || r.type));
      var c = el("td");
      if (r.contactId && r.contactName) {
        var ca = el("a", null, r.contactName);
        ca.href = "/directory/contacts/record/" + encodeURIComponent(r.contactId); c.appendChild(ca);
      } else { c.textContent = "—"; }
      tr.appendChild(c);
      var l = el("td", r.state === "linked" ? null : "ua__warn", linkWords(r));
      if (r.profiles) l.textContent += ": " + r.profiles.join(", ");
      tr.appendChild(l);
      var d = el("td");
      (r.differences || []).forEach(function (x) {
        d.appendChild(el("div", null, x.label + ": " + (x.login || "(blank)") + " → " + (x.contact || "(blank)")));
      });
      if (!d.childNodes.length) d.textContent = "—";
      tr.appendChild(d);
      body.appendChild(tr);
    });
    $("modeNote").textContent = report.copying
      ? "Copying is on: each night, and when you click Run the check now, every difference below is copied from the Contact to the login."
      : "Copying is off: nothing below is copied. Once it is on, the Contact wins, so correct the Contact first wherever the login holds the better value.";
    // What the check found, over every login: the grid's own count is in its toolbar.
    var n = report.counts || {};
    $("summary").textContent = "The check found " + (n.linked || 0) + " linked, "
      + (n.to_link || 0) + " to link and " + (n.differs || 0) + " that differ from their Contact.";
    grid.refresh();
    grid.bar.drawn({ shown: rows.length, total: report.rows.length, tbody: body });
  }

  function load() {
    var req = api("/contact-links").then(function (data) {
      report = data; $("mainView").hidden = false; setupGrid(); draw();
    }).catch(failed);
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("grid").parentElement, req);
    return req;
  }

  function run() {
    $("runNote").hidden = true;
    var req = api("/contact-links/run", "POST").then(function (data) {
      report = data.report; report.copying = data.copying; draw();
      var said = data.linked === 1 ? "1 login linked to its Contact." : data.linked + " logins linked to their Contacts.";
      if (data.copying) said += " " + data.copied + (data.copied === 1 ? " login" : " logins") + " given the Contact's values.";
      if (data.failed && data.failed.length) {
        said += " The CRM refused " + data.failed.length + ": " + data.failed.map(function (f) {
          return f.userName + " (" + f.error + ")"; }).join("; ");
      }
      $("runNote").textContent = said; $("runNote").hidden = false;
    }).catch(failed);
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("grid").parentElement, req);
  }

  api("/session").then(function (s) {
    $("whoName").textContent = s.name || s.userName;
    $("backBtn").addEventListener("click", function () { location.href = "/users/"; });
    $("runBtn").addEventListener("click", run);
    return load();
  }).catch(failed);
})();
