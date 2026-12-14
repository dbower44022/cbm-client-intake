/* Account health (prds/user-administration-plan.md § 6.4, phase 4). Five
 * sections of standing problems, each naming its fix; every fix is done on
 * the account's own page. Reads only. CRM administrators only. */
(function () {
  "use strict";

  var API = "/users/api";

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

  function failed(err) {
    if (err.status === 401) { location.href = "/?next=" + encodeURIComponent("/users/health.html"); return; }
    $("mainView").hidden = true;
    $("msgText").textContent = (err.status === 404 && /Not Found/.test(err.message))
      ? "User Administration is not switched on for this deployment." : err.message;
    $("msgView").hidden = false;
  }

  function when(iso, unknown) {
    if (unknown) return "Could not be read";
    if (!iso) return "Never";
    var d = new Date(iso);
    return isNaN(d) ? iso : d.toLocaleString();
  }

  function section(s) {
    var wrap = el("section", "ua__health");
    wrap.appendChild(el("h2", "ua__h2", s.title + " (" + s.rows.length + ")"));
    wrap.appendChild(el("p", "ua__hint", s.fix));
    if (!s.rows.length) { wrap.appendChild(el("p", null, "None.")); return wrap; }
    var barHost = el("div");
    wrap.appendChild(barHost);
    var gw = el("div", "ua__gridwrap");
    var t = el("table", "ua__grid");
    var head = el("tr");
    ["Name", "Kind", "User name", "Status", "Last sign-in", "Why"].forEach(function (h) { head.appendChild(el("th", null, h)); });
    var thead = el("thead"); thead.appendChild(head); t.appendChild(thead);
    var body = el("tbody");
    s.rows.forEach(function (r) {
      var tr = el("tr");
      var n = el("td"); var a = el("a", null, r.name || r.userName);
      a.href = "/users/?user=" + encodeURIComponent(r.id); n.appendChild(a); tr.appendChild(n);
      // Person, or a program's sign-in (Doug, 12-04-26).
      tr.appendChild(el("td", r.kind && r.kind !== "Person" ? "ua__warn" : null, r.kind || "Person"));
      tr.appendChild(el("td", null, r.userName));
      tr.appendChild(el("td", null, r.isActive ? "Active" : "Inactive"));
      tr.appendChild(el("td", null, when(r.lastSignIn, r.lastSignInUnknown)));
      tr.appendChild(el("td", null, r.detail || "—"));
      body.appendChild(tr);
    });
    t.appendChild(body); gw.appendChild(t); wrap.appendChild(gw);
    // The shared toolbar (UI-31): no filter, so it is the count and Options.
    var g = CBMGrid.enhance(t, { key: "users.health." + s.key,
      toolbar: { host: barHost, noun: "account|accounts", search: false } });
    g.bar.drawn({ shown: s.rows.length, total: s.rows.length });
    return wrap;
  }

  function draw(data) {
    $("mainView").hidden = false;
    var box = $("sections"); box.textContent = "";
    data.sections.forEach(function (s) { box.appendChild(section(s)); });
    var notes = $("notes"); notes.textContent = "";
    (data.notes || []).forEach(function (n) { notes.appendChild(el("p", "ua__warn", n)); });
    var found = data.sections.reduce(function (a, s) { return a + (s.key === "admins" ? 0 : s.rows.length); }, 0);
    $("count").textContent = data.checked + " person accounts checked · " + found
      + (found === 1 ? " problem" : " problems") + " · " + new Date(data.at).toLocaleString();
  }

  function load() {
    var req = api("/health").then(draw).catch(failed);
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("sections"), req);
    return req;
  }

  api("/session").then(function (s) {
    $("whoName").textContent = s.name || s.userName;
    $("backBtn").addEventListener("click", function () { location.href = "/users/"; });
    $("refreshBtn").addEventListener("click", load);
    return load();
  }).catch(failed);
})();
