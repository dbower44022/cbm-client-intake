/* Server Administration (prds/server-admin-plan.md § 5.2), phase 1: the
 * listed servers with their state in words, adding a server, a new
 * enrollment code, removing a server. Buttons are never disabled: a press the
 * signed-in person may not make is answered in words (SA5). */
(function () {
  "use strict";

  var API = "/servers/api";
  var REFRESH_MS = 30000;
  var armedRemove = null;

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

  function card(s, me) {
    var level = (s.state && s.state.level) || "waiting";
    var c = el("article", "sv__card sv__card--" + level);
    var h = el("h2", null, s.name);
    h.appendChild(el("span", "sv__level sv__level--" + level, LEVEL_WORDS[level] || level));
    c.appendChild(h);
    var ul = el("ul", "sv__reasons");
    ((s.state && s.state.reasons) || []).forEach(function (t) { ul.appendChild(el("li", null, t)); });
    c.appendChild(ul);
    if (s.connected) c.appendChild(facts(s));
    if (s.last_errors && s.last_errors.length) {
      var d = el("details", "sv__errors");
      d.appendChild(el("summary", null, "Recent error lines (" + s.last_errors.length + ")"));
      d.appendChild(el("pre", null, s.last_errors.join("\n")));
      c.appendChild(d);
    }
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
    setInterval(load, REFRESH_MS);
  }

  start();
})();
