/* Server Administration (prds/server-admin-plan.md § 5.2). Phase 1: the
 * listed servers with their state in words, adding a server, a new
 * enrollment code, removing a server. Phase 2: the Health and Logs and
 * security tabs, trends, what DigitalOcean says about each server, linking a
 * server to its droplet, and the application's own hosting. Buttons are
 * never disabled: a press the signed-in person may not make is answered in
 * words (SA5). */
(function () {
  "use strict";

  var API = "/servers/api";
  var REFRESH_MS = 30000;
  var armedRemove = null;
  var trendOpen = {};      // server id -> "24h" | "30d"
  var dropletList = null;  // the account's droplets, read once when linking
  var linking = {};        // server id -> true while its picker is open

  function $(id) { return document.getElementById(id); }

  async function api(path, opts) {
    opts = opts || {};
    opts.credentials = "same-origin";
    if (opts.body && typeof opts.body !== "string") {
      opts.body = JSON.stringify(opts.body);
      opts.headers = { "Content-Type": "application/json" };
    }
    var resp = await fetch(API + path, opts);
    var data = null;
    try { data = await resp.json(); } catch (e) {}
    if (!resp.ok) {
      var err = new Error((data && typeof data.detail === "string" && data.detail) || ("Request failed (" + resp.status + ")"));
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  function showLogin() { location.href = "/?next=" + encodeURIComponent("/servers/"); }
  function showMessage(text) {
    $("pageView").hidden = true; $("msgText").textContent = text; $("msgView").hidden = false;
  }
  function notice(text) { var n = $("notice"); n.textContent = text || ""; n.hidden = !text; }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function when(stamp) {
    if (!stamp) return "never";
    var d = new Date(stamp);
    if (isNaN(d)) return String(stamp);
    var mins = Math.round((Date.now() - d.getTime()) / 60000);
    var local = d.toLocaleString();
    if (mins < 1) return local + " (just now)";
    if (mins < 120) return local + " (" + mins + " min ago)";
    return local;
  }

  var LEVEL_WORDS = { green: "Normal", amber: "Needs attention", red: "Problem", waiting: "Not connected" };

  function facts(s) {
    var r = s.last_reading || {};
    var dl = el("dl", "sv__facts");
    function row(label, value) {
      if (value == null || value === "") return;
      dl.appendChild(el("dt", null, label)); dl.appendChild(el("dd", null, value));
    }
    row("Last report", when(s.last_report_at));
    var h = r.host || {};
    if (h.hostname) row("Server", h.hostname + " · " + (h.os || "") + " · up " + Math.round((h.uptime_s || 0) / 86400) + " days");
    if (r.cpu_percent != null) row("Processor", r.cpu_percent + "% busy · load " + (h.load || []).join(" / "));
    var m = r.memory;
    if (m) row("Memory", m.used_mb + " of " + m.total_mb + " MB used");
    (r.disks || []).forEach(function (d) {
      row("Disk " + d.mount, d.percent + "% full (" + d.used_gb + " of " + d.total_gb + " GB)");
    });
    var cs = r.containers || [];
    if (cs.length) row("Containers", cs.map(function (c) {
      return c.name + " " + (c.state === "running" ? (c.health ? c.health : "running") : c.state);
    }).join(" · "));
    var j = r.jobs || {};
    if (j.ok) row("Scheduled jobs", "last ran " + when(j.last_run_at) + (j.overdue ? " · " + j.overdue + " overdue" : ""));
    var certs = (r.certificate || {}).files || [];
    certs.forEach(function (f) { row("Certificate", f.days_left + " days left"); });
    var dump = r.dump || {};
    row("Database copy", dump.newest_at ? when(dump.newest_at) + " · " + Math.round((dump.newest_bytes || 0) / 1e6) + " MB · " + dump.count + " kept" : "none yet");
    var u = r.updates || {};
    if (u.waiting != null) row("Updates", u.waiting + " waiting, " + u.security + " security" + (u.reboot_required ? " · reboot needed" : ""));
    if (r.ssh_failures_1h != null) row("Failed SSH sign-ins", r.ssh_failures_1h + " in the last hour");
    row("Agent", s.agent_version || "");
    return dl;
  }

  function fmtDate(stamp) { return stamp ? new Date(stamp).toLocaleString() : "never"; }

  function cloudBlock(s) {
    var c = s.cloud, box = el("div", "sv__cloud");
    box.appendChild(el("h3", null, "DigitalOcean"));
    if (!s.droplet_id) {
      box.appendChild(el("p", null, "Not linked to a droplet yet. It links itself within five minutes once the DigitalOcean token is set, or link it by hand below."));
    } else if (!c) {
      box.appendChild(el("p", null, "Droplet " + s.droplet_id + ": not read yet. DigitalOcean is read every five minutes."));
    } else {
      var d = c.droplet || {};
      var dl = el("dl", "sv__facts");
      function row(k, v) { if (v == null || v === "") return; dl.appendChild(el("dt", null, k)); dl.appendChild(el("dd", null, v)); }
      row("Droplet", (d.name || s.droplet_id) + (d.size ? " · " + d.size : "") + (d.region ? " · " + d.region : ""));
      row("Server backups", d.backups_on === undefined ? "" : d.backups_on ? "on" : "off");
      var b = c.backups || [];
      row("Newest backup", c.backups ? (b.length ? fmtDate(b[0].created_at) + " · " + b.length + " kept" : "none") : "");
      var sn = c.snapshots || [];
      row("Snapshots", c.snapshots ? (sn.length ? sn.length + ", newest " + fmtDate(sn[0].created_at) : "none") : "");
      row("Read", fmtDate(c.read_at));
      box.appendChild(dl);
      var errs = c.errors || {};
      Object.keys(errs).forEach(function (k) { box.appendChild(el("p", "sv__warn", errs[k])); });
    }
    var link = el("div", "sv__link");
    if (linking[s.id] && dropletList) {
      var sel = el("select"); sel.id = "pick-" + s.id;
      sel.appendChild(el("option", null, "Choose the droplet…")).value = "";
      dropletList.forEach(function (d) {
        var o = el("option", null, d.name + " · " + (d.addresses || []).join(", ")); o.value = d.id;
        if (String(d.id) === String(s.droplet_id)) o.selected = true;
        sel.appendChild(o);
      });
      link.appendChild(sel);
      var save = el("button", "cbm-button sv__sm", "Link this droplet"); save.type = "button";
      save.addEventListener("click", function () { linkDroplet(s, sel.value); });
      link.appendChild(save);
    } else {
      var open = el("button", "cbm-button cbm-button--secondary sv__sm", s.droplet_id ? "Change the droplet" : "Link to a droplet");
      open.type = "button";
      open.addEventListener("click", function () { openLinking(s); });
      link.appendChild(open);
    }
    box.appendChild(link);
    return box;
  }

  function trendBlock(s) {
    var box = el("div", "sv__trend");
    var bar = el("div", "sv__trend-bar");
    bar.appendChild(el("span", null, "Trends:"));
    [["", "Hide"], ["24h", "Last 24 hours"], ["30d", "Last 30 days"]].forEach(function (opt) {
      var b = el("button", (trendOpen[s.id] || "") === opt[0] ? "is-on" : "", opt[1]); b.type = "button";
      b.addEventListener("click", function () { trendOpen[s.id] = opt[0]; load(); });
      bar.appendChild(b);
    });
    box.appendChild(bar);
    var span = trendOpen[s.id];
    if (span) {
      var charts = el("div", "sv__charts");
      box.appendChild(charts);
      var p = api("/servers/" + encodeURIComponent(s.id) + "/trend?range=" + span).then(function (t) {
        [["cpu", "Processor % busy"], ["memory", "Memory % used"], ["disk", "Fullest disk % full"]].forEach(function (k) {
          var c = el("div", "sv__chart"); c.appendChild(el("h3", null, k[1] + " (UTC)"));
          var host = el("div"); c.appendChild(host); charts.appendChild(c);
          if (window.CBMCharts) CBMCharts.renderPanel(host, { viz: "line", result: { shape: "series", data: t.series[k[0]] } });
        });
      }, function (e) { charts.appendChild(el("p", "sv__warn", e.message)); });
      if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(charts, p);
    }
    return box;
  }

  function securityCard(s) {
    var c = el("article", "sv__card sv__sec sv__card--" + ((s.state && s.state.level) || "waiting"));
    c.appendChild(el("h2", null, s.name));
    if (!s.connected) { c.appendChild(el("p", null, "Not connected yet.")); return c; }
    var r = s.last_reading || {};
    c.appendChild(el("h3", null, "Failed SSH sign-ins"));
    c.appendChild(el("p", null, r.ssh_failures_1h == null ? "Not read." : r.ssh_failures_1h + " in the last hour."));
    c.appendChild(el("h3", null, "Ports open to the internet"));
    var ports = r.ports || [];
    var pl = el("ul", "sv__list");
    ports.forEach(function (p) { pl.appendChild(el("li", null, p.port + (p.program ? " — " + p.program : ""))); });
    if (!ports.length) pl.appendChild(el("li", null, "Not read yet (agent 1.1.0 or newer)."));
    c.appendChild(pl);
    c.appendChild(el("p", null, "A port served by docker-proxy is reachable even if the firewall does not allow it."));
    var fws = (s.cloud && s.cloud.firewalls) || null;
    c.appendChild(el("h3", null, "DigitalOcean firewall"));
    if (!fws) c.appendChild(el("p", null, "Not read."));
    else if (!fws.length) c.appendChild(el("p", null, "No DigitalOcean firewall covers this droplet."));
    else fws.forEach(function (fw) {
      c.appendChild(el("p", null, fw.name));
      var ul = el("ul", "sv__list"); (fw.rules || []).forEach(function (t) { ul.appendChild(el("li", null, t)); }); c.appendChild(ul);
    });
    c.appendChild(el("h3", null, "CRM administrator accounts"));
    var ad = r.crm_admins || {};
    c.appendChild(el("p", null, ad.ok ? (ad.names || []).join(", ") || "none" : ad.error ? "Not readable: " + ad.error : "Not read yet (agent 1.1.0 or newer)."));
    c.appendChild(el("h3", null, "Recent error lines"));
    c.appendChild(s.last_errors && s.last_errors.length ? el("pre", null, s.last_errors.join("\n")) : el("p", null, "None in the last hour."));
    return c;
  }

  function hostingStrip(data) {
    var h = $("hosting"); h.innerHTML = "";
    var host = data.hosting, acct = data.account;
    if (!data.tokenSet) {
      h.appendChild(el("span", null, "No DigitalOcean token is set, so backups, snapshots, the firewall, spend and this application's hosting are not shown. An administrator sets it at System Settings, Server Administration — DigitalOcean token."));
      return;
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
    if (acct) {
      var a = el("span");
      if (acct.error) { a.className = "sv__warn"; a.textContent = "Spend: " + acct.error; }
      else { a.appendChild(el("strong", null, "Spend this month ")); a.appendChild(document.createTextNode("$" + acct.month_to_date_usage)); }
      h.appendChild(a);
    }
  }

  async function openLinking(s) {
    notice("");
    if (!me.isAdmin) { notice("Only a CRM administrator can link a server to its droplet."); return; }
    try { if (!dropletList) dropletList = (await api("/droplets")).droplets; }
    catch (e) { if (e.status === 401) return showLogin(); notice(e.message); return; }
    linking[s.id] = true; load();
  }

  async function linkDroplet(s, id) {
    notice("");
    if (!id) { notice("Choose the droplet in the list first."); return; }
    try { await api("/servers/" + encodeURIComponent(s.id) + "/droplet", { method: "PUT", body: { dropletId: id } }); linking[s.id] = false; load(); }
    catch (e) { if (e.status === 401) return showLogin(); notice(e.message); }
  }

  function card(s, me) {
    var level = (s.state && s.state.level) || "waiting";
    var c = el("article", "sv__card sv__card--" + level);
    var h = el("h2", null, s.name);
    h.appendChild(el("span", "sv__level sv__level--" + level, LEVEL_WORDS[level] || level));
    c.appendChild(h);
    var ul = el("ul", "sv__reasons");
    ((s.state && s.state.reasons) || []).forEach(function (t) { ul.appendChild(el("li", null, t)); });
    c.appendChild(ul);
    if (s.connected) { c.appendChild(facts(s)); c.appendChild(trendBlock(s)); c.appendChild(cloudBlock(s)); }
    var acts = el("div", "sv__actions");
    if (!s.connected) {
      var b = el("button", "cbm-button cbm-button--secondary sv__sm", "Make a new code");
      b.type = "button";
      b.addEventListener("click", function () { newCode(s); });
      acts.appendChild(b);
    }
    var rm = el("button", "cbm-button cbm-button--secondary sv__sm",
      armedRemove === s.id ? "Press again to remove " + s.name : "Remove this server");
    rm.type = "button";
    rm.addEventListener("click", function () { removeServer(s); });
    acts.appendChild(rm);
    c.appendChild(acts);
    return c;
  }

  var me = null;

  async function load() {
    var data;
    try { data = await api("/servers"); } catch (e) {
      if (e.status === 401) return showLogin();
      notice(e.message); return;
    }
    var box = $("servers");
    box.innerHTML = "";
    (data.servers || []).forEach(function (s) { box.appendChild(card(s, me)); });
    $("empty").hidden = (data.servers || []).length > 0;
    var sec = $("security"); sec.innerHTML = "";
    (data.servers || []).forEach(function (s) { sec.appendChild(securityCard(s)); });
    hostingStrip(data);
  }

  function showCode(name, res) {
    $("codeText").textContent = "Run this command as root on " + name + " within " + res.minutes +
      " minutes. It installs the agent, which connects the server to this page.";
    $("codeCmd").textContent = res.command;
    $("codeBox").hidden = false;
  }

  async function add(ev) {
    ev.preventDefault();
    notice("");
    var name = $("addName").value.trim();
    if (!name) { notice("Type the new server's name first, such as Cleveland production CRM."); return; }
    try {
      var res = await api("/servers", { method: "POST", body: { name: name } });
      $("addName").value = "";
      showCode(res.server.name, res);
      load();
    } catch (e) {
      if (e.status === 401) return showLogin();
      notice(e.message);
    }
  }

  async function newCode(s) {
    notice("");
    try { showCode(s.name, await api("/servers/" + encodeURIComponent(s.id) + "/code", { method: "POST" })); load(); }
    catch (e) { if (e.status === 401) return showLogin(); notice(e.message); }
  }

  async function removeServer(s) {
    notice("");
    if (armedRemove !== s.id) { armedRemove = s.id; load(); return; }
    armedRemove = null;
    try { await api("/servers/" + encodeURIComponent(s.id), { method: "DELETE" }); load(); }
    catch (e) { if (e.status === 401) return showLogin(); notice(e.message); load(); }
  }

  async function copyCmd() {
    try { await navigator.clipboard.writeText($("codeCmd").textContent); notice(""); $("copyBtn").textContent = "Copied"; }
    catch (e) { notice("The browser would not copy; select the command and copy it by hand."); }
  }

  async function start() {
    try { me = await api("/session"); } catch (e) {
      if (e.status === 401) return showLogin();
      return showMessage(e.message);
    }
    $("whoName").textContent = me.name || me.userName;
    $("pageView").hidden = false;
    $("addForm").addEventListener("submit", add);
    $("copyBtn").addEventListener("click", copyCmd);
    $("logoutBtn").addEventListener("click", async function () {
      try { await api("/logout", { method: "POST" }); } catch (e) {}
      location.href = "/";
    });
    var p = load();
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("servers"), p);
    document.querySelectorAll(".sv__tab").forEach(function (t) {
      t.addEventListener("click", function () {
        document.querySelectorAll(".sv__tab").forEach(function (x) { x.classList.toggle("is-active", x === t); });
        $("tab-health").hidden = t.dataset.tab !== "health";
        $("tab-logs").hidden = t.dataset.tab !== "logs";
      });
    });
    setInterval(function () {
      // Never redraw under a person choosing a droplet.
      if (Object.keys(linking).some(function (k) { return linking[k]; })) return;
      load();
    }, REFRESH_MS);
  }

  start();
})();
