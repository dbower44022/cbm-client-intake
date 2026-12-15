/* Server Administration (prds/server-admin-plan.md § 5.2 and phase 6).
 *
 * Two views on one page. The list (phase 6a): the Set up panel, the
 * application's hosting, and every server in the shared grid; a click
 * chooses a row, a click on the name or a double-click opens it; Add Server,
 * View Server and Other Actions ▾ above it. One server (phase 6b), opened at
 * ?server=<id>: Details, Performance (phase 6c: four wide charts, 24 hours or
 * 30 days), Actions (phase 6d: one Run an action ▾ button and the history)
 * and Logs and security.
 *
 * Buttons are never disabled: a press the signed-in person may not make is
 * answered in words (SA5). */
(function () {
  "use strict";

  var API = "/servers/api";
  var REFRESH_MS = 30000;
  var STATE_WORDS = { waiting: "Writing the database copy", dumping: "Writing the database copy",
    dumped: "Taking the snapshot", snapshotting: "Taking the snapshot", ready: "About to run",
    running: "Running", finished: "Done", failed: "Failed", refused: "Refused by the server" };
  var LEVEL_WORDS = { green: "Normal", amber: "Needs attention", red: "Problem", waiting: "Not connected" };
  var LEVEL_TONE = { green: "green", amber: "amber", red: "red", waiting: "navy" };
  var LEVEL_RANK = { red: 3, amber: 2, waiting: 1, green: 0 };
  var NET_VERSION = "1.3.0";  // the first agent that reads network traffic

  var me = null;
  var data = null;           // the last /servers answer
  var selectedId = null;     // the row chosen on the list
  var serverId = null;       // the server open, or null on the list
  var tab = "details";
  var span = "24h";
  var dropletList = null;
  var grid = null;
  var histGrid = null;

  function $(id) { return document.getElementById(id); }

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
      var err = new Error((body && typeof body.detail === "string" && body.detail) || ("Request failed (" + resp.status + ")"));
      err.status = resp.status;
      throw err;
    }
    return body;
  }

  function showLogin() { location.href = "/?next=" + encodeURIComponent("/servers/" + location.search); }
  function showMessage(text) {
    $("pageView").hidden = true; $("msgText").textContent = text; $("msgView").hidden = false;
  }
  function notice(text) { var n = $("notice"); n.textContent = text || ""; n.hidden = !text; }
  function failed(e) { if (e.status === 401) return showLogin(); notice(e.message); }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  /* A pop-up window for every action (Doug, 12-04-26): title, body, a red
   * line for refusals, buttons at the foot. Escape and Cancel close it. */
  function modal(title) {
    var dlg = el("dialog", "sv__dlg");
    dlg.appendChild(el("h2", "sv__dlg-title", title));
    var body = el("div", "sv__dlg-body"); dlg.appendChild(body);
    var err = el("p", "form-error sv__dlg-err"); err.setAttribute("role", "alert"); err.hidden = true;
    dlg.appendChild(err);
    var foot = el("div", "sv__dlg-foot"); dlg.appendChild(foot);
    function close() { if (dlg.open) dlg.close(); dlg.remove(); }
    dlg.addEventListener("close", function () { dlg.remove(); });
    document.body.appendChild(dlg);
    var m = { dlg: dlg, body: body, foot: foot, close: close,
      say: function (text) { err.textContent = text || ""; err.hidden = !text; },
      button: function (label, primary, fn) {
        var b = el("button", "cbm-button" + (primary ? "" : " cbm-button--secondary"), label); b.type = "button";
        b.addEventListener("click", fn); foot.appendChild(b); return b;
      } };
    return m;
  }
  function field(parent, labelText, control) {
    var l = el("label", "sv__f"); l.appendChild(el("span", null, labelText)); l.appendChild(control); parent.appendChild(l); return control;
  }

  function when(stamp) {
    if (!stamp) return "never";
    var d = new Date(stamp);
    if (isNaN(d)) return String(stamp);
    var mins = Math.round((Date.now() - d.getTime()) / 60000);
    var local = d.toLocaleString();
    if (mins < 1) return local + " (less than a minute ago)";
    if (mins < 120) return local + " (" + mins + " min ago)";
    return local;
  }
  function fmtDate(stamp) { return stamp ? new Date(stamp).toLocaleString() : "never"; }

  function level(s) { return (s.state && s.state.level) || "waiting"; }
  function pill(s) { var l = level(s); return el("span", "cbm-pill cbm-tone--" + LEVEL_TONE[l], LEVEL_WORDS[l] || l); }
  function servers() { return (data && data.servers) || []; }
  function find(id) { return servers().filter(function (s) { return s.id === id; })[0] || null; }
  function older(v, than) {
    var a = String(v || "0").split("."), b = than.split(".");
    for (var i = 0; i < 3; i++) { var d = (parseInt(a[i], 10) || 0) - (parseInt(b[i], 10) || 0); if (d) return d < 0; }
    return false;
  }

  // --- menus: one button, a list of lesser actions under it -----------------------------

  function closeMenus() {
    document.querySelectorAll(".sv__menu").forEach(function (m) { m.hidden = true; });
    document.querySelectorAll("[aria-haspopup=menu]").forEach(function (b) { b.setAttribute("aria-expanded", "false"); });
  }
  function fillMenu(ul, items) {
    ul.innerHTML = "";
    items.forEach(function (it) {
      var li = el("li"); li.setAttribute("role", "none");
      var b = el("button", null, it.label); b.type = "button"; b.setAttribute("role", "menuitem");
      b.addEventListener("click", function () { closeMenus(); notice(""); it.run(); });
      li.appendChild(b); ul.appendChild(li);
    });
  }
  function wireMenu(btn, ul, items) {
    btn.addEventListener("click", function (ev) {
      ev.stopPropagation();
      var open = ul.hidden;
      closeMenus();
      if (open) { fillMenu(ul, items()); ul.hidden = false; btn.setAttribute("aria-expanded", "true"); }
    });
  }
  document.addEventListener("click", closeMenus);
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") closeMenus(); });

  // The server-level actions, on the list (for the chosen row) and on a server's page.
  // `fresh` clears the page's notice first, for a menu the shared toolbar
  // draws (the page's own menus do that when an item is clicked).
  function serverItems(pick, fresh) {
    function with_(fn) { return function () { if (fresh) notice(""); var s = pick(); if (s) fn(s); }; }
    return [
      { label: "Make a new code", run: with_(newCode) },
      { label: "Link to a droplet", run: with_(openLinking) },
      { label: "Remove this server", run: with_(askRemove) },
    ];
  }
  function chosen() {
    var s = selectedId && find(selectedId);
    if (!s) notice("Choose a server in the list first: click its row.");
    return s;
  }
  function current() { return find(serverId); }

  // --- navigation -----------------------------------------------------------------------

  function openServer(id, noPush) {
    serverId = id; selectedId = id; tab = "details";
    if (!noPush) history.pushState({}, "", location.pathname + "?server=" + encodeURIComponent(id));
    notice(""); draw();
    window.scrollTo(0, 0);
  }
  function showList(noPush) {
    serverId = null;
    if (!noPush) history.pushState({}, "", location.pathname);
    notice(""); draw();
  }
  window.addEventListener("popstate", function () {
    var id = new URLSearchParams(location.search).get("server");
    if (id) openServer(id, true); else showList(true);
  });

  function draw() {
    if (!data) return;
    if (serverId && !find(serverId)) {
      notice("That server is not listed any more.");
      serverId = null; history.replaceState({}, "", location.pathname);
    }
    $("listView").hidden = !!serverId;
    $("serverView").hidden = !serverId;
    if (serverId) drawServer(); else drawList();
  }

  // --- the list -------------------------------------------------------------------------

  function fullestDisk(s) {
    var ds = (s.last_reading || {}).disks || [];
    var top = null;
    ds.forEach(function (d) { if (!top || d.percent > top.percent) top = d; });
    return top;
  }
  function certDays(s) {
    var fs = (((s.last_reading || {}).certificate) || {}).files || [];
    var min = null;
    fs.forEach(function (f) { if (f.days_left != null && (min == null || f.days_left < min)) min = f.days_left; });
    return min;
  }
  function dropletName(s) {
    if (!s.droplet_id) return "Not linked";
    var d = s.cloud && s.cloud.droplet;
    return (d && d.name) || "Droplet " + s.droplet_id;
  }

  function cell(tr, text, sort, cls) {
    var td = el("td", cls || null);
    if (text instanceof Node) td.appendChild(text); else td.textContent = text == null ? "" : text;
    if (sort != null) td.dataset.sort = sort;
    tr.appendChild(td);
    return td;
  }

  // --- the list of servers: its toolbar (UI-31; prds/grid-standard-plan.md) ---------------
  // The toolbar is the shared one (/shared/gridbar.js). The list has no
  // filter and is short, so it has no search: the count, this page's two
  // buttons, and Other Actions at the right end, which the shared piece
  // draws and which also holds the grid's own choices (GS10).
  function listGrid() {
    if (grid || !window.CBMGrid) return;
    grid = CBMGrid.enhance($("grid"), {
      key: "servers.list", sort: [{ col: "name", dir: "asc" }],     // the server's own order, for Clear sort
      toolbar: { host: $("listBar"), noun: "server|servers", search: false, address: false, actions: $("listActions"),
                 menu: { label: "Other Actions", items: function () { return serverItems(chosen, true); } },
                 empty: "No server is listed yet. Click Add Server.", onChange: drawList },
    });
  }

  function drawList() {
    hostingStrip(); setupPanel();
    var rows = servers();
    var body = $("gridBody"); body.innerHTML = "";
    rows.forEach(function (s) {
      var tr = el("tr"); tr.dataset.id = s.id;
      if (s.id === selectedId) tr.classList.add("is-selected");
      var a = el("a", "sv__name", s.name); a.href = "?server=" + encodeURIComponent(s.id);
      a.addEventListener("click", function (ev) { ev.preventDefault(); openServer(s.id); });
      cell(tr, a, s.name.toLowerCase());
      var l = level(s);
      cell(tr, pill(s), LEVEL_RANK[l]);
      cell(tr, s.last_report_at ? when(s.last_report_at) : "never", s.last_report_at || "");
      var d = fullestDisk(s);
      cell(tr, d ? d.percent + "% (" + d.mount + ")" : "", d ? d.percent : "");
      var c = certDays(s);
      cell(tr, c == null ? "" : String(c), c == null ? "" : c);
      var dump = (s.last_reading || {}).dump || {};
      cell(tr, dump.newest_at ? when(dump.newest_at) : (s.connected ? "none yet" : ""), dump.newest_at || "");
      var v = s.agent_version || "";
      cell(tr, v, null, v && data.agentVersion && older(v, data.agentVersion) ? "sv__old" : null)
        .title = v && data.agentVersion && older(v, data.agentVersion) ? "Older than " + data.agentVersion + ": reinstall it with Make a new code." : "";
      cell(tr, dropletName(s));
      // Last, so the short columns read first (Doug, 12-04-26): the worst of
      // the server's reasons, the one that sets its Status.
      cell(tr, ((s.state && s.state.reasons) || [])[0] || "");
      tr.addEventListener("click", function () { choose(s.id); });
      tr.addEventListener("dblclick", function () { openServer(s.id); });
      body.appendChild(tr);
    });
    listGrid();
    if (grid) { grid.refresh(); grid.bar.drawn({ shown: rows.length, total: rows.length, tbody: body }); }
  }

  function choose(id) {
    selectedId = id;
    $("gridBody").querySelectorAll("tr").forEach(function (tr) { tr.classList.toggle("is-selected", tr.dataset.id === id); });
  }

  function setupPanel() {
    var box = $("setupPanel"); box.innerHTML = "";
    var steps = data.setup || [];
    var open = steps.filter(function (s) { return !s.done; });
    if (!open.length) { box.hidden = true; return; }
    box.hidden = false;
    box.appendChild(el("h2", null, "Set up — " + open.length + " of " + steps.length + " still to do"));
    box.appendChild(el("p", null, me.isAdmin
      ? "Each step below is checked as it is done. The tokens are given, and checked with DigitalOcean, on System Settings' DigitalOcean set-up."
      : "Only a CRM administrator can do these steps. Ask one to finish them; this panel goes away when they are done."));
    var ol = el("ol");
    var nextSeen = false;
    steps.forEach(function (s) {
      var li = el("li", s.done ? "is-done" : (!nextSeen ? "is-next" : ""));
      li.appendChild(document.createTextNode(s.text + " "));
      if (!s.done && !nextSeen) {
        nextSeen = true;
        if (s.where === "setup") {
          var a = el("a", null, "Open the DigitalOcean set-up");
          a.href = data.setupLink || "/setup/"; a.target = "cbm-setup";
          li.appendChild(a);
        } else if (s.where === "add") {
          var b = el("button", "cbm-button cbm-button--secondary sv__sm", "Add Server"); b.type = "button";
          b.addEventListener("click", openAdd);
          li.appendChild(b);
        }
      }
      ol.appendChild(li);
    });
    box.appendChild(ol);
    box.appendChild(el("p", null, "The staff guide, server-administration.md, explains each step; the Training button teaches the page."));
  }

  function hostingStrip() {
    var h = $("hosting"); h.innerHTML = "";
    var host = data.hosting, acct = data.account;
    if (!data.tokenSet) {
      h.appendChild(el("span", null, "No DigitalOcean token is set, so backups, snapshots, the firewall, spend and this application's hosting are not shown. An administrator sets it at System Settings, Server Administration — DigitalOcean token."));
      return;
    }
    if (host && host.stale) {
      h.appendChild(el("span", "sv__warn", "This application's hosting and spend: not current (last read " + fmtDate(host.read_at) + "); DigitalOcean could not be read."));
      host = null; acct = null;
    }
    if (host) {
      var t = el("span");
      if (host.error) { t.className = "sv__warn"; t.textContent = "This application's hosting: " + host.error; }
      else {
        t.appendChild(el("strong", null, "This application "));
        t.appendChild(document.createTextNode((host.name || "") + ": " + (host.active.phase || "?") + " since " + fmtDate(host.active.updated_at) +
          (host.active.commit ? " · commit " + host.active.commit : "") +
          (host.in_progress ? " · a deployment is " + (host.in_progress.phase || "running").toLowerCase() : "")));
      }
      h.appendChild(t);
    }
    if (acct && acct.stale) {
      h.appendChild(el("span", "sv__warn", "Spend: not current (last read " + fmtDate(acct.read_at) + ")."));
      acct = null;
    }
    if (acct) {
      var a = el("span");
      if (acct.error && /\(403\)/.test(acct.error)) { a.textContent = "Spend not shown: the DigitalOcean token has no billing permission."; }
      else if (acct.error) { a.className = "sv__warn"; a.textContent = "Spend: " + acct.error; }
      else { a.appendChild(el("strong", null, "Spend this month ")); a.appendChild(document.createTextNode("$" + acct.month_to_date_usage)); }
      h.appendChild(a);
    }
  }

  // --- one server -----------------------------------------------------------------------

  function drawServer() {
    var s = current();
    var t = $("srvTitle"); t.innerHTML = "";
    t.appendChild(document.createTextNode(s.name + " "));
    t.appendChild(pill(s));
    document.querySelectorAll(".sv__tab").forEach(function (b) { b.classList.toggle("is-active", b.dataset.tab === tab); });
    ["details", "performance", "actions", "logs"].forEach(function (k) { $("tab-" + k).hidden = k !== tab; });
    if (tab === "details") drawDetails(s);
    else if (tab === "actions") drawActions(s);
    else if (tab === "logs") drawLogs(s);
    else if (tab === "performance") drawPerformance(s);
  }

  function panel(title, cls) {
    var p = el("section", "cbm-panel sv__panel" + (cls ? " " + cls : ""));
    var head = el("div", "cbm-panel__head"); head.appendChild(el("h3", "cbm-panel__title", title));
    p.appendChild(head);
    var body = el("div", "cbm-panel__body cbm-panel__pad"); p.appendChild(body);
    p.body = body;
    return p;
  }
  function factList() {
    var dl = el("dl", "sv__facts");
    dl.row = function (label, value) {
      if (value == null || value === "") return;
      dl.appendChild(el("dt", null, label));
      var dd = el("dd"); if (value instanceof Node) dd.appendChild(value); else dd.textContent = value;
      dl.appendChild(dd);
    };
    return dl;
  }

  // The CRM's version and any newer release (plan phase 7). Shown here only:
  // a newer release never turns a server amber and never alerts (SA14).
  function releaseRows(f, rel) {
    if (!rel.tag) { f.row("CRM version", "not read"); return; }
    if (!rel.exact) {
      f.row("CRM version", rel.tag + " (not an exact release, so newer releases cannot be compared)");
      return;
    }
    f.row("CRM version", rel.version);
    var chk = data.releases || {};
    if (chk.error) { f.row("Newer release", chk.error + (chk.checkedAt ? " (" + fmtDate(chk.checkedAt) + ")" : "")); return; }
    if (!rel.checked) { f.row("Newer release", "not checked yet"); return; }
    var any = false;
    if (rel.patch) { any = true; f.row("Newer release", "Patch " + rel.patch + ": install it from the Actions tab, Run an action ▾, Apply a CRM patch"); }
    if (rel.minor) { any = true; f.row("Newer release", "Version " + rel.minor + ": a new minor version; install it from the Actions tab, Run an action ▾, Apply a CRM patch"); }
    if (rel.major) { any = true; f.row("Newer release", "Version " + rel.major + ": a new major version; upgrade by hand, not by the button"); }
    if (!any) f.row("Newer release", "Up to date (checked " + fmtDate(chk.checkedAt) + ")");
  }

  function drawDetails(s) {
    var box = $("tab-details"); box.innerHTML = "";
    var wrap = el("div", "sv__panels"); box.appendChild(wrap);

    var st = panel("Status");
    st.body.appendChild(pill(s));
    var ul = el("ul", "sv__reasons");
    ((s.state && s.state.reasons) || []).forEach(function (t) { ul.appendChild(el("li", null, t)); });
    st.body.appendChild(ul);
    var f0 = factList();
    f0.row("Last report", when(s.last_report_at));
    f0.row("Agent", s.agent_version ? s.agent_version + (data.agentVersion && older(s.agent_version, data.agentVersion) ? " (older than " + data.agentVersion + ")" : "") : "");
    f0.row("Added", s.created_at ? fmtDate(s.created_at) + (s.created_by ? " by " + s.created_by : "") : "");
    f0.row("Connected", s.enrolled_at ? fmtDate(s.enrolled_at) : "not yet");
    st.body.appendChild(f0);
    wrap.appendChild(st);

    if (!s.connected) {
      var nc = panel("Not connected yet");
      nc.body.appendChild(el("p", null, "Run the install command on the server as root. If the command was lost or has run out, choose Other Actions ▾, Make a new code."));
      wrap.appendChild(nc);
      wrap.appendChild(cloudPanel(s));
      return;
    }
    var r = s.last_reading || {};
    var h = r.host || {};

    var sv = panel("The server");
    var f1 = factList();
    if (h.hostname) f1.row("Name", h.hostname);
    f1.row("System", [h.os, h.kernel ? "kernel " + h.kernel : ""].filter(Boolean).join(" · "));
    if (h.uptime_s != null) { var days = Math.round(h.uptime_s / 86400); f1.row("Up", days === 1 ? "1 day" : days + " days"); }
    if (r.cpu_percent != null) f1.row("Processor", r.cpu_percent + "% busy · load " + (h.load || []).join(" / "));
    var m = r.memory;
    if (m) f1.row("Memory", m.used_mb + " of " + m.total_mb + " MB used" + (m.swap_total_mb ? " · swap " + m.swap_used_mb + " of " + m.swap_total_mb + " MB" : ""));
    (r.disks || []).forEach(function (d) { f1.row("Disk " + d.mount, d.percent + "% full (" + d.used_gb + " of " + d.total_gb + " GB)"); });
    var n = r.network;
    f1.row("Network", n ? (n.in_mbps == null ? "measuring" : n.in_mbps + " Mbit/s in · " + n.out_mbps + " Mbit/s out") + (n.interface ? " (" + n.interface + ")" : "")
      : "not read by this agent");
    sv.body.appendChild(f1);
    wrap.appendChild(sv);

    var crm = panel("The CRM");
    var f2 = factList();
    releaseRows(f2, s.crm_release || {});
    var j = r.jobs || {};
    if (j.ok) f2.row("Scheduled jobs", "last ran " + when(j.last_run_at) + (j.overdue ? " · " + j.overdue + " overdue" : ""));
    ((r.certificate || {}).files || []).forEach(function (f) { f2.row("Certificate", f.days_left + " days left"); });
    var dump = r.dump || {};
    f2.row("Database copy", dump.newest_at ? when(dump.newest_at) + " · " + Math.round((dump.newest_bytes || 0) / 1e6) + " MB · " + dump.count + " kept" : "none yet");
    var u = r.updates || {};
    if (u.waiting != null) f2.row("Updates", u.waiting + " waiting, " + u.security + " security" + (u.reboot_required ? " · reboot needed" : ""));
    var up = r.upload || {};
    if (up.ok === false || up.error) f2.row("Upload folder", up.error || "not owned by the web server");
    crm.body.appendChild(f2);
    wrap.appendChild(crm);

    var cs = r.containers || [];
    var ct = panel("Containers");
    if (!cs.length) ct.body.appendChild(el("p", null, "None read."));
    else {
      var tbl = el("table", "sv__mini");
      var hr = el("tr"); ["Container", "Image", "State", "Restarts", "Started"].forEach(function (x) { hr.appendChild(el("th", null, x)); });
      var th = el("thead"); th.appendChild(hr); tbl.appendChild(th);
      var tb = el("tbody");
      cs.forEach(function (c) {
        var tr = el("tr");
        tr.appendChild(el("td", null, c.name));
        tr.appendChild(el("td", null, c.image || ""));
        var ok = c.state === "running" && (!c.health || c.health === "healthy");
        var tdS = el("td"); tdS.appendChild(el("span", "cbm-pill cbm-tone--" + (ok ? "green" : "red"),
          c.state === "running" ? (c.health || "running") : c.state));
        tr.appendChild(tdS);
        tr.appendChild(el("td", null, String(c.restarts == null ? "" : c.restarts)));
        tr.appendChild(el("td", null, c.started_at ? fmtDate(c.started_at) : ""));
        tb.appendChild(tr);
      });
      tbl.appendChild(tb); ct.body.appendChild(tbl);
    }
    wrap.appendChild(ct);
    wrap.appendChild(cloudPanel(s));
  }

  function cloudPanel(s) {
    var p = panel("DigitalOcean");
    var c = s.cloud, box = p.body;
    if (!s.droplet_id) {
      box.appendChild(el("p", null, "Not linked to a droplet yet. It links itself within five minutes once the DigitalOcean token is set, or link it by hand below."));
    } else if (!c) {
      box.appendChild(el("p", null, "Droplet " + s.droplet_id + ": not read yet. The page reads DigitalOcean when it opens."));
    } else if (c.stale) {
      box.appendChild(el("p", "sv__warn", "Not current: last read " + fmtDate(c.read_at) + " — DigitalOcean could not be read. The page tries again on its next refresh."));
    } else {
      var d = c.droplet || {};
      var dl = factList();
      dl.row("Droplet", (d.name || s.droplet_id) + (d.size ? " · " + d.size : "") + (d.region ? " · " + d.region : ""));
      dl.row("Server backups", d.backups_on === undefined ? "" : d.backups_on ? "on" : "off");
      var b = c.backups || [];
      dl.row("Newest backup", c.backups ? (b.length ? fmtDate(b[0].created_at) + " · " + b.length + " kept" : "none") : "");
      var sn = c.snapshots || [];
      dl.row("Snapshots", c.snapshots ? (sn.length ? sn.length + ", newest " + fmtDate(sn[0].created_at) : "none") : "");
      dl.row("Read", fmtDate(c.read_at));
      box.appendChild(dl);
      var errs = c.errors || {};
      Object.keys(errs).forEach(function (k) { box.appendChild(el("p", "sv__warn", errs[k])); });
    }
    return p;
  }

  // --- Performance ----------------------------------------------------------------------

  function points(sr) { return (sr && sr.points) || []; }

  function drawPerformance(s) {
    document.querySelectorAll(".sv__rangebtn").forEach(function (b) { b.classList.toggle("is-on", b.dataset.span === span); });
    var box = $("perfCharts"); box.innerHTML = "";
    $("perfNote").textContent = "Times are UTC. " + (span === "24h" ? "Each point is a 15-minute average." : "Each point is a 6-hour average.");
    if (!s.connected) { box.appendChild(el("p", null, "Not connected yet: there are no readings.")); return; }
    var charts = [
      ["Processor % busy", "cpu"], ["Memory % used", "memory"], ["Disk % full", "disk"], ["Network, megabits per second", "net"],
    ].map(function (c) {
      var p = panel(c[0], "sv__chartpanel"); box.appendChild(p);
      return { key: c[1], host: p.body };
    });
    var at = span, id = s.id;
    var req = api("/servers/" + encodeURIComponent(id) + "/trend?range=" + at).then(function (t) {
      if (serverId !== id || span !== at || tab !== "performance") return;
      charts.forEach(function (c) {
        var sr = t.series || {}, d = { labels: t.labels || [], series: [], max: 100, unit: "%" };
        if (c.key === "cpu") d.series = [{ name: "Processor", points: points(sr.cpu) }];
        else if (c.key === "memory") d.series = [{ name: "Memory", points: points(sr.memory) }];
        else if (c.key === "disk") {
          var disks = sr.disks || {};
          var names = Object.keys(disks).sort();
          d.series = names.length ? names.map(function (m) { return { name: "Disk " + m, points: points(disks[m]) }; })
            : [{ name: "Fullest disk", points: points(sr.disk) }];
        } else {
          d.max = null; d.unit = "Mbit/s";
          d.series = [{ name: "In", points: points(sr.net_in) }, { name: "Out", points: points(sr.net_out) }];
          if (!t.networkCollected) {
            c.host.innerHTML = "";
            c.host.appendChild(el("p", "anc-empty", older(s.agent_version, NET_VERSION)
              ? "Not collected by this agent (version " + (s.agent_version || "unknown") + "). Reinstall it to collect this: Other Actions ▾, Make a new code, then run the command on the server as root."
              : "No network readings in this period yet."));
            return;
          }
        }
        if (window.CBMCharts && CBMCharts.renderLines) CBMCharts.renderLines(c.host, d);
      });
    }, function (e) {
      if (e.status === 401) return showLogin();
      box.appendChild(el("p", "sv__warn", e.message));
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(box, req);
  }

  // --- Actions --------------------------------------------------------------------------

  function menuItems(s) {
    var allowed = (s.last_reading || {}).actions_allowed;
    return (data.menu || []).map(function (item) {
      var off = allowed && item.key !== "take_snapshot" && allowed.indexOf(item.key) < 0;
      return { label: item.label + (off ? " (off on this server)" : ""), run: function () {
        if (!me.isAdmin) { notice("Only a CRM administrator can run an action on a server."); return; }
        actionDialog(s, item);
      } };
    });
  }

  function actionDialog(s, item) {
    var m = modal(item.label + " on " + s.name);
    m.body.appendChild(el("p", null, item.help + (item.safety ? " First: a database copy on the server, then a DigitalOcean snapshot; if either fails, nothing is run." : "")));
    var params = {};
    if (item.key === "restart_container") {
      var sel = el("select"); sel.appendChild(el("option", null, "Choose…")).value = "";
      ((s.last_reading || {}).containers || []).forEach(function (c) { var o = el("option", null, c.name); o.value = c.name; sel.appendChild(o); });
      params.container = field(m.body, "Container", sel);
    } else if (item.key === "crm_patch") {
      var t = el("input"); t.type = "text"; t.placeholder = "10.1.6-fpm";
      var rel = s.crm_release || {};
      var offer = rel.patch || rel.minor;
      if (offer) t.value = offer + "-fpm";
      params.tag = field(m.body, "New CRM release", t);
      m.body.appendChild(el("p", null, rel.patch
        ? "The newest patch of this server's version is filled in. You can change it."
        : rel.minor
          ? "No newer patch of this server's version is listed; the newest minor version is filled in. You can change it."
          : "No newer patch or minor version is listed. Type a release only if you know it exists."));
    } else if (item.key === "os_updates") {
      var mode = el("select");
      [["security", "Security updates only"], ["all", "All updates"]].forEach(function (x) { var o = el("option", null, x[1]); o.value = x[0]; mode.appendChild(o); });
      params.mode = field(m.body, "Which updates", mode);
    }
    var conf = el("input"); conf.type = "text"; conf.autocomplete = "off"; conf.placeholder = s.name;
    field(m.body, "Type the server's name to confirm", conf);
    var go = m.button("Run it now", true, async function () {
      m.say("");
      var body = { action: item.key, confirm: conf.value, params: {} };
      Object.keys(params).forEach(function (k) { body.params[k] = params[k].value; });
      var done = window.CBMBusy ? CBMBusy.start(go) : function () {};
      try {
        await api("/servers/" + encodeURIComponent(s.id) + "/actions", { method: "POST", body: body });
        m.close(); await load();
      } catch (e) { if (e.status === 401) return showLogin(); m.say(e.message); }
      finally { done(); }
    });
    m.button("Cancel", false, m.close);
    m.dlg.showModal();
    (params.container || params.tag || params.mode || conf).focus();
  }

  // --- a server's actions: the toolbar (UI-31; prds/grid-standard-plan.md) ----------------
  // The history of actions has no filter: the shared toolbar
  // (/shared/gridbar.js) gives the count and the search. Its one drop-down
  // is this tab's own menu, Run an action, declared here and drawn by the
  // shared piece with the grid's own choices at its foot (GS10): a toolbar
  // never has two drop-downs.
  var ACTION_COLUMNS = [["asked", "Asked"], ["action", "Action"], ["by", "Asked by"], ["state", "State"],
                        ["snap", "Snapshot"], ["result", "Result"]];

  function actionRow(a) {
    var tr = el("tr");
    cell(tr, fmtDate(a.asked_at), a.asked_at || "");
    var p = a.params || {}; var ps = Object.keys(p).map(function (k) { return p[k]; }).join(", ");
    cell(tr, a.label + (ps ? " (" + ps + ")" : ""));
    cell(tr, a.asked_by || "");
    cell(tr, STATE_WORDS[a.state] || a.state, null, "sv__state--" + a.state);
    cell(tr, a.snapshot_id || "");
    var td = el("td");
    if (a.output) { var d2 = el("details"); d2.appendChild(el("summary", null, a.output.split("\n")[0].slice(0, 90))); d2.appendChild(el("pre", null, a.output)); td.appendChild(d2); }
    tr.appendChild(td);
    return tr;
  }

  function drawActions(s) {
    var box = $("tab-actions"); box.innerHTML = ""; histGrid = null;
    if (!s.connected) { box.appendChild(el("p", null, "Not connected yet: no action can run until the agent reports.")); return; }
    box.appendChild(el("p", "sv__hint", "Each action that can change data takes a database copy and a DigitalOcean snapshot first."));
    if (!data.snapshotTokenSet) box.appendChild(el("p", "sv__warn", "No snapshot token is set, so only the actions that need no snapshot can run (restart a container, renew the certificate, fix the upload folder). An administrator sets it at System Settings, Server Administration — DigitalOcean snapshot token."));
    var bar = el("div"); box.appendChild(bar);
    var hist = el("div", "sv__gridwrap"); box.appendChild(hist);
    var table = el("table", "sv__hist");
    var head = el("tr");
    ACTION_COLUMNS.forEach(function (h) { var th = el("th", null, h[1]); th.dataset.col = h[0]; head.appendChild(th); });
    var thead = el("thead"); thead.appendChild(head); table.appendChild(thead);
    var tb = el("tbody"); table.appendChild(tb); hist.appendChild(table);
    var rows = null;
    function drawRows() {
      if (!rows) return;
      tb.innerHTML = "";
      rows.forEach(function (a) { tb.appendChild(actionRow(a)); });
      if (!histGrid) return;
      // The search reads what each row shows; the rows it does not match go.
      var kept = histGrid.bar.prune(tb);
      histGrid.refresh();
      histGrid.bar.drawn({ shown: kept, total: rows.length, tbody: tb });
    }
    if (window.CBMGrid) {
      histGrid = CBMGrid.enhance(table, {
        key: "servers.actions", sort: [{ col: "asked", dir: "desc" }],   // newest first, as the server lists them
        toolbar: { host: bar, noun: "action|actions", address: false,
                   menu: { label: "Run an action", items: function () { notice(""); return menuItems(s); } },
                   empty: "No action has been run on this server yet.", onChange: drawRows },
      });
    }
    var req = api("/servers/" + encodeURIComponent(s.id) + "/actions").then(function (d) {
      rows = d.actions || [];
      drawRows();
    }, function (e) { if (e.status === 401) return showLogin(); hist.appendChild(el("p", "sv__warn", e.message)); });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(hist, req);
  }

  // --- Logs and security ----------------------------------------------------------------

  function drawLogs(s) {
    var box = $("tab-logs"); box.innerHTML = "";
    if (!s.connected) { box.appendChild(el("p", null, "Not connected yet.")); return; }
    var wrap = el("div", "sv__panels"); box.appendChild(wrap);
    var r = s.last_reading || {};
    var p1 = panel("Failed SSH sign-ins");
    p1.body.appendChild(el("p", null, r.ssh_failures_1h == null ? "Not read." : r.ssh_failures_1h + " in the last hour."));
    wrap.appendChild(p1);
    var p2 = panel("Ports open to the internet");
    var ports = r.ports || [];
    var pl = el("ul", "sv__list");
    ports.forEach(function (p) { pl.appendChild(el("li", null, p.port + (p.program ? " — " + p.program : ""))); });
    if (!ports.length) pl.appendChild(el("li", null, "Not read yet (agent 1.1.0 or newer)."));
    p2.body.appendChild(pl);
    p2.body.appendChild(el("p", "sv__hint", "A port served by docker-proxy is reachable even if the firewall does not allow it."));
    wrap.appendChild(p2);
    var p3 = panel("DigitalOcean firewall");
    var fws = (s.cloud && s.cloud.firewalls) || null;
    if (!fws) p3.body.appendChild(el("p", null, "Not read."));
    else if (!fws.length) p3.body.appendChild(el("p", null, "No DigitalOcean firewall covers this droplet."));
    else fws.forEach(function (fw) {
      p3.body.appendChild(el("p", null, fw.name));
      var ul = el("ul", "sv__list"); (fw.rules || []).forEach(function (t) { ul.appendChild(el("li", null, t)); }); p3.body.appendChild(ul);
    });
    wrap.appendChild(p3);
    var p4 = panel("CRM administrator accounts");
    var ad = r.crm_admins || {};
    p4.body.appendChild(el("p", null, ad.ok ? (ad.names || []).join(", ") || "none" : ad.error ? "Not readable: " + ad.error : "Not read yet (agent 1.1.0 or newer)."));
    wrap.appendChild(p4);
    var p5 = panel("Recent error lines", "sv__panel--wide");
    p5.body.appendChild(s.last_errors && s.last_errors.length ? el("pre", "sv__pre", s.last_errors.join("\n")) : el("p", null, "None in the last hour."));
    wrap.appendChild(p5);
  }

  // --- the server-level actions -----------------------------------------------------------

  function codeInto(m, name, res) {
    m.body.innerHTML = ""; m.foot.innerHTML = ""; m.say("");
    m.body.appendChild(el("p", null, "Run this command as root on " + name + " within " + res.minutes +
      " minutes. It installs the agent, which connects the server to this page."));
    var pre = el("pre", "sv__cmd", res.command); m.body.appendChild(pre);
    var copy = m.button("Copy the command", true, async function () {
      try { await navigator.clipboard.writeText(res.command); copy.textContent = "Copied"; }
      catch (e) { m.say("The browser would not copy; select the command and copy it by hand."); }
    });
    m.button("Close", false, m.close);
  }

  function openAdd() {
    notice("");
    var m = modal("Add Server");
    var name = el("input"); name.type = "text"; name.maxLength = 120; name.placeholder = "Cleveland production CRM";
    field(m.body, "New server's name", name);
    m.body.appendChild(el("p", "sv__hint", "Adding a server gives a one-time command to run on it as root. Only a CRM administrator can add or remove a server."));
    var go = m.button("Add this server", true, async function () {
      m.say("");
      var n = name.value.trim();
      if (!n) { m.say("Type the new server's name first, such as Cleveland production CRM."); return; }
      var done = window.CBMBusy ? CBMBusy.start(go) : function () {};
      try {
        var res = await api("/servers", { method: "POST", body: { name: n } });
        selectedId = res.server.id;
        codeInto(m, res.server.name, res);
        load();
      } catch (e) { if (e.status === 401) return showLogin(); m.say(e.message); }
      finally { done(); }
    });
    m.button("Cancel", false, m.close);
    name.addEventListener("keydown", function (ev) { if (ev.key === "Enter") { ev.preventDefault(); go.click(); } });
    m.dlg.showModal(); name.focus();
  }

  async function newCode(s) {
    try {
      var res = await api("/servers/" + encodeURIComponent(s.id) + "/code", { method: "POST" });
      var m = modal("Make a new code for " + s.name);
      codeInto(m, s.name, res); m.dlg.showModal();
      load();
    } catch (e) { failed(e); }
  }

  async function openLinking(s) {
    if (!me.isAdmin) { notice("Only a CRM administrator can link a server to its droplet."); return; }
    try { if (!dropletList) dropletList = (await api("/droplets")).droplets; }
    catch (e) { return failed(e); }
    var m = modal("Link " + s.name + " to a droplet");
    var sel = el("select");
    sel.appendChild(el("option", null, "Choose the droplet…")).value = "";
    dropletList.forEach(function (dd) {
      var o = el("option", null, dd.name + " · " + (dd.addresses || []).join(", ")); o.value = dd.id;
      if (String(dd.id) === String(s.droplet_id)) o.selected = true;
      sel.appendChild(o);
    });
    field(m.body, "Droplet", sel);
    var go = m.button("Link this droplet", true, async function () {
      m.say("");
      if (!sel.value) { m.say("Choose the droplet in the list first."); return; }
      try { await api("/servers/" + encodeURIComponent(s.id) + "/droplet", { method: "PUT", body: { dropletId: sel.value } }); m.close(); load(); }
      catch (e) { if (e.status === 401) return showLogin(); m.say(e.message); }
    });
    m.button("Cancel", false, m.close);
    m.dlg.showModal(); sel.focus();
    return go;
  }

  function askRemove(s) {
    if (!me.isAdmin) { notice("Only a CRM administrator can remove a server."); return; }
    var m = modal("Remove " + s.name + "?");
    m.body.appendChild(el("p", null, "The page stops watching it and stops answering its agent. Its readings and action history go with it."));
    m.button("Remove", true, async function () {
      try {
        await api("/servers/" + encodeURIComponent(s.id), { method: "DELETE" });
        m.close();
        if (serverId === s.id) showList();
        if (selectedId === s.id) selectedId = null;
        load();
      } catch (e) { if (e.status === 401) return showLogin(); m.say(e.message); }
    });
    m.button("Cancel", false, m.close);
    m.dlg.showModal();
  }

  // --- loading ----------------------------------------------------------------------------

  async function load() {
    try { data = await api("/servers"); } catch (e) { return failed(e); }
    draw();
  }

  async function start() {
    try { me = await api("/session"); } catch (e) {
      if (e.status === 401) return showLogin();
      return showMessage(e.message);
    }
    $("whoName").textContent = me.name || me.userName;
    $("pageView").hidden = false;
    serverId = new URLSearchParams(location.search).get("server");
    selectedId = serverId;
    $("addBtn").addEventListener("click", openAdd);
    $("viewBtn").addEventListener("click", function () { notice(""); var s = chosen(); if (s) openServer(s.id); });
    wireMenu($("srvMenuBtn"), $("srvMenu"), function () { return serverItems(current); });
    $("backBtn").addEventListener("click", function () { showList(); });
    document.querySelectorAll(".sv__tab").forEach(function (t) {
      t.addEventListener("click", function () { tab = t.dataset.tab; notice(""); draw(); });
    });
    document.querySelectorAll(".sv__rangebtn").forEach(function (b) {
      b.addEventListener("click", function () { span = b.dataset.span; draw(); });
    });
    $("logoutBtn").addEventListener("click", async function () {
      try { await api("/logout", { method: "POST" }); } catch (e) {}
      location.href = "/";
    });
    var p = load();
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("pageView"), p);
    setInterval(function () {
      // Never redraw under an open pop-up, an open menu, or a person
      // reading a chart; the charts are read when their tab or range is chosen.
      if (document.querySelector("dialog[open]")) return;
      if (document.querySelector(".sv__menu:not([hidden]), .cbm-drop__menu:not([hidden])")) return;
      if (serverId && (tab === "performance" || tab === "actions")) return;
      load();
    }, REFRESH_MS);
  }

  start();
})();
