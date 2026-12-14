/* The activity page (mentor login integrity step 6, plan § 4.5): every
 * change by one person, or in a period, across every record. The list is
 * the shared History panel (frontend/shared/history.js) with a Record
 * column. ONE toolbar and ONE filter panel (UI-31, prds/grid-standard-plan.md):
 * this page declares the two filters the server answers, Person and Period,
 * and writes no control of its own; the panel adds Kind of change. The
 * server needs a person or a period to answer at all, so the list OPENS on
 * the last 7 days for everyone (its starting view, GS5): the shortest
 * standard step, and the one a busy chapter's week fits inside the server's
 * limit of 1,000 lines a source. The export writes what the filters show. */
(function () {
  "use strict";

  var API = "/activity/api";
  var panel = null;

  function $(id) { return document.getElementById(id); }

  async function api(path, opts) {
    opts = opts || {};
    opts.credentials = "same-origin";
    var resp = await (window.CBMBusy && CBMBusy.fetch ? CBMBusy.fetch(API + path, opts) : fetch(API + path, opts));
    var data = null;
    try { data = await resp.json(); } catch (e) {}
    if (!resp.ok) {
      var err = new Error((data && typeof data.detail === "string" && data.detail) || ("Request failed (" + resp.status + ")"));
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  function showLogin() { location.href = "/?next=" + encodeURIComponent("/activity/"); }
  function showMessage(text) {
    $("pageView").hidden = true; $("msgText").textContent = text; $("msgView").hidden = false;
  }

  // --- the filters the server answers (UI-31) ---
  var STARTING_PERIOD = "7";
  function activityFilters() {
    return [
      { key: "person", label: "Person", kind: "long", many: false, any: "Everyone", param: "person",
        load: function () {
          return api("/people").then(function (r) {
            return (r.people || []).map(function (p) {
              return { value: p.id, label: p.name + (p.active ? "" : " (no longer active)") };
            });
          });
        } },
      { key: "period", label: "Period", kind: "steps", dates: true, options: CBMHistory.WHEN_STEPS,
        any: "Any time", start: STARTING_PERIOD,
        // Local days, sent as the CRM's UTC stamps.
        param: function (step) {
          var r = CBMHistory.stepRange(step);
          return r ? { since: CBMHistory.utcStamp(r.from, false), until: CBMHistory.utcStamp(r.to, true) } : {};
        } },
    ];
  }
  // The server's own rule: a person, or a period. Neither: nothing to ask.
  function changesUrl(params) {
    if (!params.person && !(params.since && params.until)) return null;
    return API + "/changes?" + Object.keys(params).map(function (k) {
      return k + "=" + encodeURIComponent(params[k]);
    }).join("&");
  }

  function exportCsv() {
    if (!panel) return;
    var shown = panel.filtered();
    if (!shown.length) {
      CBMDropMenu.tell("Export CSV", "There is nothing to export. No change matches the filters.");
      return;
    }
    var blob = new Blob(["\ufeff" + CBMHistory.toCsv(shown)], { type: "text/csv;charset=utf-8" });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "activity-" + new Date().toISOString().slice(0, 10) + ".csv";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  }

  async function boot() {
    try {
      var user = await api("/session");
      $("whoName").textContent = user.name || user.userName;
      $("pageView").hidden = false;
      // The page's own action, in the toolbar (GS1).
      var exportBtn = document.createElement("button");
      exportBtn.type = "button"; exportBtn.className = "cbm-bar__btn"; exportBtn.id = "exportBtn";
      exportBtn.textContent = "Export CSV";
      exportBtn.addEventListener("click", exportCsv);
      panel = CBMHistory.mount($("results"), {
        key: "activity", withRecord: true, actions: exportBtn,
        server: {
          filters: activityFilters(), url: changesUrl,
          idle: "Choose a person or a period. Every change by everyone, with no period, is too long a list to show.",
          idleAction: { label: "Show the last 7 days", run: function () { panel.bar.clear(); } },
        },
      });
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      showMessage(e.message);
    }
  }

  $("logoutBtn").addEventListener("click", async function () {
    try { await api("/logout", { method: "POST" }); } catch (e) {}
    location.href = "/";
  });
  boot();
})();
