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

  function wanted(r, show) {
    if (show === "differs") return !!(r.differences && r.differences.length);
    if (show === "unlinked") return r.state !== "linked";
    return true;
  }

  function draw() {
    var body = $("gridBody");
    body.textContent = "";
    if (!report.field) {
      $("count").textContent = "This CRM has no Contact link on user accounts.";
      return;
    }
    var show = $("show").value;
    var rows = report.rows.filter(function (r) { return wanted(r, show); });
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
    if (!rows.length) {
      var tr = el("tr"); var td = el("td", "ua__empty", "No login to show.");
      td.colSpan = 6; tr.appendChild(td); body.appendChild(tr);
    }
    $("modeNote").textContent = report.copying
      ? "Copying is on: each night, and when you click Run the check now, every difference below is copied from the Contact to the login."
      : "Copying is off: nothing below is copied. Once it is on, the Contact wins, so correct the Contact first wherever the login holds the better value.";
    var n = report.counts || {};
    $("count").textContent = report.rows.length + " logins · " + (n.linked || 0) + " linked · "
      + (n.to_link || 0) + " to link · " + (n.differs || 0) + " differ from their Contact";
    if (!grid && window.CBMGrid) grid = CBMGrid.enhance($("grid"), { key: "users.contactLinks" });
    else if (grid && grid.refresh) grid.refresh();
  }

  function load() {
    var req = api("/contact-links").then(function (data) {
      report = data; $("mainView").hidden = false; draw();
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
    $("show").addEventListener("change", draw);
    $("runBtn").addEventListener("click", run);
    return load();
  }).catch(failed);
})();
