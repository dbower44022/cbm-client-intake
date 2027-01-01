/* System Settings (/setup) — admin-only control panel over the runtime settings.
 *
 * Conventions this page follows deliberately:
 *   - buttons are never disabled and never hidden; validation happens on click
 *     and the message names what is missing;
 *   - no page width cap — density comes from packing the full width;
 *   - busy.js is loaded first and wraps fetch, so presses get feedback free.
 */
(function () {
  "use strict";
  // A delete asks first, in the shared pop-up (UI-10; Doug, 12-12-26: every
  // delete of data confirms). Without the shared pop-up, it acts as before.
  function askFirst(text, label) {
    if (!window.CBMDialog || !window.CBMDialog.confirm) return Promise.resolve(true);
    return window.CBMDialog.confirm({ title: "Please confirm", text: text, confirm: label, danger: true });
  }


  var API = "/setup/api";
  var state = { page: null, tab: "settings", editing: null, subtab: null, area: "", closed: {}, dialog: null };

  function $(id) { return document.getElementById(id); }
  function text(el, value) { el.textContent = value == null ? "" : String(value); }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  async function api(path, options) {
    var resp = await fetch(API + path, Object.assign({
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
    }, options || {}));
    if (resp.status === 401) {
      window.location.href = "/?next=setup";
      throw new Error("unauthenticated");
    }
    var body = null;
    try { body = await resp.json(); } catch (e) { body = null; }
    if (!resp.ok) {
      var detail = (body && (body.detail || body.error)) || ("HTTP " + resp.status);
      throw new Error(detail);
    }
    return body;
  }

  var REMINDER_KEY = "home_reminder_settings";
  var RESTART_GROUP = "Restart required";
  var WEBSITE_GROUP = "Website";

  function showMessage(msg) {
    $("bodyView").hidden = true;
    $("msgView").hidden = false;
    text($("msgText"), msg);
  }

  // --- rendering: settings ---------------------------------------------------

  function sourceChip(row) {
    if (row.source === "override") return '<span class="su__chip su__chip--override">Override</span>';
    if (row.source === "overlay") return '<span class="su__chip">Deployment</span>';
    return '<span class="su__chip su__chip--muted">Default</span>';
  }

  function badges(row) {
    var out = "";
    if (row.pendingRestart) {
      out += '<span class="su__chip su__chip--pending" title="Saved, but this process is '
           + 'still running the value it started with. It will take effect when the app '
           + 'restarts \u2014 a redeploy, or Restart from the DigitalOcean console.">'
           + 'Waiting for restart</span>';
    } else if (row.restart) {
      out += '<span class="su__chip su__chip--muted" title="Read once while the process '
           + 'starts. Saving a change here stores it; it takes effect on the next '
           + 'restart.">In force</span>';
    }
    if (row.editable === false) {
      out += '<span class="su__chip su__chip--muted" title="Shown so it is never hidden, '
           + 'but it cannot be set from here">Read-only</span>';
    }
    if (row.component && row.component !== "web") {
      out += '<span class="su__chip su__chip--muted" title="Which process reads this setting">'
           + esc(row.component) + "</span>";
    }
    var o = row.override;
    if (o && o.scoped) {
      var who = (o.scopeTeams || []).concat(o.scopeUsers || []).join(", ");
      out += '<span class="su__chip su__chip--scope">Only: ' + esc(who) + "</span>";
    }
    if (o && o.temporary) {
      out += '<span class="su__chip su__chip--warn">Temporary'
           + (o.reviewAt ? " — review " + esc(o.reviewAt.slice(0, 10)) : "") + "</span>";
    }
    return out;
  }

  // The page's name for a stored choice ("CBM Zoom" is shown as "Zoom Webinars").
  function choiceLabel(row, value) {
    var labels = row.choiceLabels || {};
    return Object.prototype.hasOwnProperty.call(labels, value) ? labels[value] : value;
  }

  function valueCell(row) {
    if (row.secret) return row.isSet ? "set" : "not set";
    if (row.key === REMINDER_KEY) return row.value === "" ? "Starting rules" : "Changed";
    if (row.kind === "bool") return row.value === "true" ? "On" : "Off";
    if (row.kind === "choice" && row.value !== "") return esc(choiceLabel(row, row.value));
    return row.value === "" ? "—" : esc(row.value) + (row.unit ? " " + esc(row.unit) : "");
  }

  function settingRow(row) {
    // Ruling 2: when an override disagrees with the overlay, show BOTH so the
    // overlay never silently lies about what the app is doing.
    var disagree = row.differs && row.key !== REMINDER_KEY
      ? '<div class="su__disagree">Deployment says <code>' + esc(row.envValue)
        + "</code> · override says <code>" + esc(row.value) + "</code></div>"
      : "";
    // A restart-required setting that has been changed is running the OLD
    // value. Say both, plainly, rather than showing the stored one as if it
    // were live.
    if (row.pendingRestart) {
      disagree += '<div class="su__pending">Running <code>' + esc(row.inForce)
        + "</code> now \u2014 will become <code>" + esc(row.value)
        + "</code> when the app restarts.</div>";
    }
    return ''
      + '<tr class="su__row' + (row.overridden ? " is-overridden" : "") + '" data-key="' + esc(row.key) + '">'
      + '  <td class="su__namecell">'
      + (row.editable === false
          ? '    <span class="su__linkbtn su__linkbtn--off">' + esc(row.label) + "</span>"
          : '    <button type="button" class="su__linkbtn" data-edit="' + esc(row.key) + '">' + esc(row.label) + "</button>")
      + '    <div class="su__key">' + esc(row.key) + "</div>"
      + (row.help ? '<div class="su__rowhelp">' + esc(row.help) + "</div>" : "")
      + disagree
      + "  </td>"
      + '  <td class="su__valuecell">' + valueCell(row) + "</td>"
      + '  <td class="su__metacell">' + sourceChip(row) + badges(row) + "</td>"
      + "</tr>";
  }

  // Every setting is on this page, including the ones a running process cannot
  // pick up. Those say so here rather than being left off — a setting you
  // cannot see is a setting nobody can fix.
  function groupNote(name) {
    if (name !== RESTART_GROUP) return "";
    var r = (state.page && state.page.restart) || {};
    var note = '<p class="su__note">These are read <strong>once, while the app '
      + "starts</strong> \u2014 they decide which parts of the product are mounted, how "
      + "requests are limited and how much is logged. You can change any of them here "
      + "and the change is stored immediately, but <strong>the running app keeps the "
      + "value it started with until it restarts</strong>. Each row shows which value is "
      + "in force now. Restart from the DigitalOcean console, or redeploy.</p>";
    if (r.bootOutcome === "failed") {
      note += '<p class="su__note su__note--warn"><strong>Stored settings could not be '
        + "read when this app started</strong>, so none of them are in force here \u2014 "
        + "the app is running entirely on its deployment configuration. "
        + esc(r.bootDetail || "") + "</p>";
    }
    if (r.count) {
      note += '<p class="su__note su__note--warn"><strong>' + r.count + " change"
        + (r.count === 1 ? " is" : "s are") + " waiting for a restart:</strong> "
        + r.pending.map(function (x) { return "<code>" + esc(x.key) + "</code>"; }).join(", ")
        + ".</p>";
    }
    return note;
  }

  /* ---------- the shared grid (prds/shared-grid-plan.md § 12) ----------
   * Settings are a form laid out in rows (a Change button per setting, in
   * the group's own order), so their tables resize and shade but never sort;
   * so does the run history, whose report opens as an extra row under its
   * run, and the change history, which the server lists newest first. The
   * read-only lists, all settings and the environment diff, sort in place.
   * The Settings tab, all settings, the diff, the runs and the history each
   * have the one toolbar of every grid (UI-31). The Integrations tab's short
   * tables are rebuilt by innerHTML, so each is enhanced again; its widths
   * come back from the grid's own store. */
  var SETTINGS_HEAD = '<thead><tr><th data-col="setting" data-sortable="false">Setting</th>'
    + '<th data-col="value" data-sortable="false">Value</th>'
    + '<th data-col="source" data-sortable="false">Source</th></tr></thead>';

  function fitGrid(table, key) {
    if (!table || !window.CBMGrid) return null;
    if (!table._grid) table._grid = window.CBMGrid.enhance(table, { key: key });
    return table._grid;
  }

  function busyOver(el, promise) {
    return el && window.CBMBusy && window.CBMBusy.loading ? window.CBMBusy.loading(el, promise) : promise;
  }

  // Which sub-tab was open is navigation, not a filter: kept in this browser,
  // as before.
  var AREA_KEY = "setup.settingsArea";

  function rememberedArea() {
    try { return window.localStorage.getItem(AREA_KEY) || ""; } catch (e) { return ""; }
  }

  function rememberArea(name) {
    try { window.localStorage.setItem(AREA_KEY, name); } catch (e) { /* private window */ }
  }

  /* ---------- the Settings tab: one toolbar, one table ----------
   * The toolbar and the filter panel are the shared ones (UI-31;
   * /shared/gridbar.js): this page declares the filters and writes no filter
   * control, count, search or drop-down of its own. Every group of settings
   * is a part of ONE table, under its own heading row, so one toolbar, one
   * count ("12 of 184 settings") and one column layout serve them all.
   *
   * The sub-tabs (SETTINGS_AREAS, prds/settings-page-areas-plan.md) are
   * navigation and always work the same way: the one that is chosen decides
   * which area's settings are listed, and "All areas" lists every area. The
   * search and the filters always cover EVERY setting: the count is of all of
   * them, and while they are on each sub-tab says how many of its settings
   * match. One rule moves the member: when the chosen area has no match and
   * another has, the page goes to All areas, so a search never looks empty
   * while it has found something. */
  var ALL_AREAS = "All areas";
  var IMAGES_AREA = "Website and branding";
  var YES_NO = [{ value: "yes", label: "Yes" }, { value: "no", label: "No" }];
  function yesNo(flag) {
    return function (row, value) { return !!flag(row) === (value === "yes"); };
  }
  var SETTINGS_FILTERS = [
    { key: "overridden", label: "Overridden", kind: "one", why: "yes-no", options: YES_NO,
      test: yesNo(function (r) { return r.overridden; }) },
    { key: "overrideKind", label: "Kind of override", kind: "several",
      options: [{ value: "temporary", label: "Temporary" }, { value: "scoped", label: "For some teams or people only" }],
      test: function (row, chosen) {
        var o = row.override || {};
        return (chosen.indexOf("temporary") >= 0 && !!o.temporary) || (chosen.indexOf("scoped") >= 0 && !!o.scoped);
      } },
    { key: "restart", label: "Needs a restart", kind: "one", why: "yes-no", options: YES_NO,
      test: yesNo(function (r) { return r.restart; }) },
    // Read by takes several values while FILTER_SEVERAL is on (#139): a
    // setting is shown when its own value is any ticked one.
    { key: "component", label: "Read by", kind: "several", was: "one", field: "component",
      options: [{ value: "web", label: "The web part" }, { value: "worker", label: "The worker" }, { value: "both", label: "Both" }] },
    { key: "readonly", label: "Read-only", kind: "one", why: "yes-no", options: YES_NO,
      test: yesNo(function (r) { return r.editable === false; }) },
  ];
  var SOURCE_WORDS = { override: "Override", overlay: "Deployment", "default": "Default" };

  // What the search reads of a setting: every column the table shows, and
  // the area and heading it sits under.
  function settingText(row) {
    var value = row.secret ? (row.isSet ? "set" : "not set")
      : row.kind === "bool" ? (row.value === "true" ? "On" : "Off")
      : row.kind === "choice" ? choiceLabel(row, row.value) : row.value;
    return [row.label, row.key, row.help, row.area, row.heading, row.group, value,
            SOURCE_WORDS[row.source], row.pendingRestart ? "Waiting for restart" : "",
            row.editable === false ? "Read-only" : "", row.component].filter(Boolean).join(" ");
  }

  function findArea(name) {
    return ((state.page && state.page.areas) || []).filter(function (a) { return a.name === name; })[0] || null;
  }

  function areaOfKey(key) {
    var found = null;
    ((state.page && state.page.areas) || []).forEach(function (a) {
      a.headings.forEach(function (h) {
        h.settings.forEach(function (r) { if (r.key === key) found = a.name; });
      });
    });
    return found;
  }

  var settingsGrid = null;
  function ensureSettingsGrid() {
    if (settingsGrid) return settingsGrid;
    settingsGrid = window.CBMGrid.enhance($("settingsTable"), {
      // One key, as before: one column layout for every group of settings.
      key: "setup.settings", fixedSort: true,
      toolbar: {
        host: $("settingsBar"), noun: "setting|settings", filters: SETTINGS_FILTERS, text: settingText,
        search: { placeholder: "Search settings" },
        actions: $("settingsActions"),
        empty: "There are no settings to list.",
        onChange: function () { followMatches(); renderSettings(); },
      },
    });
    // The member's remembered filters arrive after the first draw.
    settingsGrid.bar.ready.then(function () { if (state.page) { followMatches(); renderSettings(); } });
    return settingsGrid;
  }

  // A filter or a search is on.
  function settingsNarrowed() {
    var bar = ensureSettingsGrid().bar;
    return bar.active().length > 0 || !!bar.view().search;
  }

  function areaMatches(area) {
    var bar = ensureSettingsGrid().bar, n = 0;
    area.headings.forEach(function (h) {
      h.settings.forEach(function (r) { if (bar.test(r)) n++; });
    });
    return n;
  }

  // The one rule that moves the member: the chosen area has no match and
  // another has, so the page goes to All areas. The member's own choice of
  // area stays remembered for the next visit.
  function followMatches() {
    var areas = (state.page && state.page.areas) || [];
    if (!areas.length || state.area === ALL_AREAS || !settingsNarrowed()) return;
    var area = findArea(state.area);
    if (area && !areaMatches(area) && areas.some(areaMatches)) state.area = ALL_AREAS;
  }

  // Every waiting restart, named and linked, above the sub-tabs (ruling Q1:
  // the nine no longer sit in one group, so the summary has to lead).
  function restartNotice() {
    var r = (state.page && state.page.restart) || {};
    var html = "";
    if (r.bootOutcome === "failed") {
      html += '<p class="su__note su__note--warn"><strong>Stored settings could not be '
        + "read when this app started</strong>, so none of the restart-required ones are "
        + "in force here — the app is running on its deployment configuration. "
        + esc(r.bootDetail || "") + "</p>";
    }
    if (r.count) {
      html += '<p class="su__note su__note--warn"><strong>' + r.count + " change"
        + (r.count === 1 ? " is" : "s are") + " waiting for a restart:</strong> "
        + r.pending.map(function (x) {
            return '<a href="#settings" class="su__goto" data-goto="' + esc(x.key) + '">'
              + esc(x.label) + "</a>";
          }).join(", ")
        + ". These are read once, while the app starts; the running app keeps the value "
        + "it started with until it restarts. Restart from the DigitalOcean console, or redeploy.</p>";
    }
    return html;
  }

  // A heading inside the one table: a row across every column. Not a setting,
  // so the grid never counts it.
  function headRow(tag, cls, name) {
    return '<tr class="su__headrow ' + cls + '" data-cbm-norow><td colspan="3"><' + tag + ' class="su__' + tag
      + '">' + esc(name) + "</" + tag + "></td></tr>";
  }
  function wideRow(html) {
    return '<tr class="su__widerow" data-cbm-norow><td colspan="3">' + html + "</td></tr>";
  }
  var IMAGES_ROW = '<div id="websiteImages" class="su__images"></div>';

  // The sub-tabs layout. Returns the rows to draw and counts every setting.
  function areaRows(bar, counts) {
    var areas = state.page.areas, narrowed = settingsNarrowed();
    if (state.area !== ALL_AREAS && !findArea(state.area)) {
      var kept = rememberedArea();
      state.area = kept === ALL_AREAS || findArea(kept) ? kept : (areas[0] ? areas[0].name : ALL_AREAS);
    }
    var matches = {}, all = 0, html = "", listed = 0;
    areas.forEach(function (a) {
      var showing = state.area === ALL_AREAS || state.area === a.name, body = "", n = 0;
      a.headings.forEach(function (h) {
        var rows = h.settings.filter(function (r) { return bar.test(r); });
        counts.total += h.settings.length;
        n += rows.length;
        if (showing && rows.length) body += headRow("h3", "su__headrow--heading", h.name) + rows.map(settingRow).join("");
      });
      matches[a.name] = n; all += n;
      counts.shown += n;
      if (!showing) return;
      listed += n;
      if (body && state.area === ALL_AREAS) html += headRow("h2", "su__headrow--area", a.name);
      html += body;
      // The website's images sit with their area's settings.
      if (a.name === IMAGES_AREA && (n || !narrowed)) html += wideRow(IMAGES_ROW);
    });
    function tab(name, count) {
      var active = name === state.area;
      return '<button type="button" class="su__subtab' + (active ? " is-active" : "")
        + (narrowed && !count ? " is-empty" : "") + '" data-area="' + esc(name) + '" role="tab"'
        + ' aria-selected="' + (active ? "true" : "false") + '">' + esc(name)
        + (narrowed ? ' <span class="su__count">(' + count + ")</span>" : "") + "</button>";
    }
    $("areaTabs").hidden = false;
    $("areaTabs").innerHTML = tab(ALL_AREAS, all) + areas.map(function (a) { return tab(a.name, matches[a.name]); }).join("");
    $("areaNotice").innerHTML = restartNotice();
    // Said plainly, while it matters: the search and the filters cover every
    // area, whichever sub-tab is open.
    $("areaHow").hidden = !narrowed;
    text($("areaHow"), narrowed
      ? "The search and the filters cover every area. Each area shows how many of its settings match; All areas lists them together."
      : "");
    if (narrowed && all && !listed) {
      html += wideRow('<p class="su__hint">No setting in ' + esc(state.area) + " matches. Choose All areas to see the "
        + all + " that " + (all === 1 ? "does" : "do") + ".</p>");
    }
    return html;
  }

  // The layout without sub-tabs: every group, one after another.
  function groupRows(bar, counts) {
    var html = "";
    $("areaTabs").hidden = true;
    $("areaHow").hidden = true;
    $("areaNotice").innerHTML = "";
    state.page.groups.forEach(function (group) {
      var rows = group.settings.filter(function (r) { return bar.test(r); });
      counts.total += group.settings.length;
      counts.shown += rows.length;
      if (!rows.length) return;
      html += headRow("h2", "su__headrow--area", group.name);
      var note = groupNote(group.name);
      if (note) html += wideRow(note);
      html += rows.map(settingRow).join("");
      if (group.name === WEBSITE_GROUP) html += wideRow(IMAGES_ROW);
    });
    return html;
  }

  function selectArea(name) {
    if (name !== ALL_AREAS && !findArea(name)) return;
    state.area = name;
    rememberArea(name);
    renderSettings();
  }

  // What the search reads of a setting that is not curated for editing.
  function otherText(r) {
    return [r.label, r.key, r.secret ? (r.isSet ? "set" : "not set") : r.value,
            r.denylisted ? "Never editable" : ""].filter(Boolean).join(" ");
  }
  var otherGrid = null;
  function renderOther() {
    var all = (state.page && state.page.other) || [];
    if (!otherGrid) {
      // No filter: the toolbar gives the count, the search and Options.
      otherGrid = window.CBMGrid.enhance($("otherTable"), {
        key: "setup.allSettings",
        toolbar: { host: $("otherBar"), noun: "setting|settings", text: otherText,
                   empty: "There are no other settings.", onChange: renderOther },
      });
    }
    var rows = all.filter(function (r) { return otherGrid.bar.test(r); });
    $("otherRows").innerHTML = rows.map(function (r) {
      return "<tr><td>" + esc(r.label) + '<div class="su__key">' + esc(r.key) + "</div></td>"
        + "<td>" + (r.secret ? (r.isSet ? "set" : "not set") : esc(r.value || "—")) + "</td>"
        + "<td>" + (r.denylisted ? '<span class="su__chip su__chip--muted">Never editable</span>' : "") + "</td></tr>";
    }).join("");
    otherGrid.refresh();
    otherGrid.bar.drawn({ shown: rows.length, total: all.length, tbody: $("otherRows") });
  }

  function renderSettings() {
    var page = state.page;
    var grid = ensureSettingsGrid(), bar = grid.bar;
    var counts = { shown: 0, total: 0 };
    $("settingsRows").innerHTML = page.areas ? areaRows(bar, counts) : groupRows(bar, counts);
    renderWebsiteImages();
    grid.refresh();
    bar.drawn({ shown: counts.shown, total: counts.total, tbody: $("settingsRows") });
    renderOther();

    text($("overrideStat"),
      page.overrideCount + " override" + (page.overrideCount === 1 ? "" : "s")
      + (page.scopedCount ? " · " + page.scopedCount + " scoped" : "")
      + (page.temporaryCount ? " · " + page.temporaryCount + " temporary" : ""));
  }

  // Confirm-or-revert. This banner is the entire safety net for the settings
  // that can lock an admin out, so it leads the page and counts down out loud.
  var confirmTimer = null;

  function renderConfirm() {
    var pending = (state.page && state.page.awaitingConfirmation) || [];
    var el = $("confirmBanner");
    if (confirmTimer) { clearInterval(confirmTimer); confirmTimer = null; }
    if (!pending.length) { el.hidden = true; return; }
    el.hidden = false;

    function paint() {
      var html = "<strong>" + pending.length + " change"
        + (pending.length === 1 ? "" : "s")
        + " will undo " + (pending.length === 1 ? "itself" : "themselves")
        + " unless you confirm the system still works.</strong> "
        + "Check that you can still sign in and use the app, then confirm. "
        + "Doing nothing is safe \u2014 it reverts.<ul class=\"su__confirmlist\">";
      pending.forEach(function (p) {
        var left = p.revertAt ? Math.max(0, Math.round((new Date(p.revertAt) - Date.now()) / 1000)) : null;
        var mins = left == null ? "" : Math.floor(left / 60) + ":" + String(left % 60).padStart(2, "0");
        html += "<li><code>" + esc(p.key) + "</code> \u2014 " + esc(p.label)
          + (left == null ? "" : ' <span class="su__countdown">' + mins + "</span> left")
          + ' <button type="button" class="cbm-button cbm-button--secondary" data-confirm="'
          + esc(p.key) + '">It works \u2014 keep it</button></li>';
      });
      el.innerHTML = html + "</ul>";
    }
    paint();
    confirmTimer = setInterval(paint, 1000);
  }

  async function confirmSetting(key) {
    try {
      var result = await api("/settings/" + encodeURIComponent(key) + "/confirm", { method: "POST" });
      state.page = result.page;
      renderAll();
    } catch (e) {
      window.console && window.console.warn("confirm failed", e);
    }
  }

  // One entry point, so a new banner cannot be forgotten by a call site.
  function renderAll() {
    renderSettings();
    renderIntegrations();
    renderOverdue();
    renderConfirm();
  }

  function renderOverdue() {
    var overdue = (state.page && state.page.overdue) || [];
    var el = $("overdueBanner");
    if (!overdue.length) { el.hidden = true; return; }
    el.hidden = false;
    el.innerHTML = "<strong>" + overdue.length + " temporary change"
      + (overdue.length === 1 ? " is" : "s are") + " past review:</strong> "
      + overdue.map(function (o) { return "<code>" + esc(o.key) + "</code>"; }).join(", ")
      + ". Nothing reverts on its own — decide whether each should stay.";
  }

  // --- editing ---------------------------------------------------------------

  function findRow(key) {
    var found = null;
    state.page.groups.forEach(function (g) {
      g.settings.forEach(function (r) { if (r.key === key) found = r; });
    });
    // With the Integrations tab on, an integration's settings live on its
    // sub-tab and are edited by the same dialog and the same save path.
    (state.page.integrations || []).forEach(function (i) {
      integrationRows(i).forEach(function (r) { if (r.key === key) found = r; });
    });
    return found;
  }

  // Why a setting cannot go to specific teams or people, said for each part
  // of the application that reads it (#142: it read "the both process").
  function readBy(component) {
    var tail = " has no signed-in user, so this setting cannot be rolled out to "
      + "specific teams or people.";
    if (component === "both") {
      return "This setting is read by both the web process and the worker. The worker" + tail;
    }
    if (component === "worker") return "This setting is read by the worker, which" + tail;
    return "This setting is read by a process that" + tail;
  }

  // What a save stored, in the words the row shows (never a secret's value).
  function savedValue(row, value) {
    if (row.secret) return value === "" ? "no value" : "a new value, which is not shown";
    if (value === "") return "empty";
    if (row.kind === "bool") return value === "true" ? "On" : "Off";
    if (row.kind === "choice") return choiceLabel(row, value);
    return "\u201c" + value + (row.unit ? " " + row.unit : "") + "\u201d";
  }

  // The page's answer to a save (#142: a plain save closed the pop-up and
  // said nothing). It stays on the page until the next save, and the row
  // saved is marked for a few seconds.
  function saveSaid(row, value, result) {
    var v = result.verification || {};
    var html = "<strong>" + esc(row.label) + " is saved as " + esc(savedValue(row, value)) + ".</strong>";
    if (v.outcome === "ok") {
      html += " It was checked. " + esc(v.detail || "The check passed.");
    } else if (v.outcome === "unknown") {
      html += " It could not be checked. " + esc(v.detail || "")
        + " The value was stored because a check that cannot run must not block "
        + "you from fixing configuration during an outage, but nothing has "
        + "confirmed it works.";
    } else {
      html += " This setting has no check, so nothing was checked.";
    }
    if (result.restart) {
      html += " It is read while the app starts, so the running app keeps its current "
        + "value until it restarts: redeploy, or use Restart in the "
        + "DigitalOcean console. The row below shows which value is in force now.";
    }
    if (result.confirmBy) {
      html += " It undoes itself unless you confirm it; see the notice on this page.";
    }
    return html;
  }

  function flashRow(key) {
    var rows = document.querySelectorAll('tr.su__row[data-key="' + key + '"]');
    Array.prototype.forEach.call(rows, function (tr) {
      tr.classList.add("is-flash");
      setTimeout(function () { tr.classList.remove("is-flash"); }, 4000);
    });
  }

  function openEditor(key) {
    var row = findRow(key);
    if (!row) return;
    // The reminder rules are one setting, changed on their own tab.
    if (key === REMINDER_KEY) { selectTab("reminders"); window.scrollTo(0, 0); return; }
    state.editing = row;
    text($("editTitle"), row.label);
    text($("editKey"), row.key);
    text($("editHelp"), row.help || "");
    $("editError").hidden = true;

    var control = $("editControl");
    if (row.kind === "bool") {
      control.innerHTML = '<select id="editValue"><option value="true">On</option>'
        + '<option value="false">Off</option></select>';
    } else if (row.kind === "choice") {
      control.innerHTML = '<select id="editValue">'
        + row.choices.map(function (c) { return '<option value="' + esc(c) + '">' + esc(choiceLabel(row, c)) + "</option>"; }).join("")
        + "</select>";
    } else {
      control.innerHTML = '<input type="text" id="editValue" />';
    }
    // A secret is never sent to the browser, so there is nothing to prefill and
    // the box means "the NEW value" rather than "the current one".
    $("editValue").value = row.secret ? "" : row.value;
    if (row.secret) {
      $("editValue").setAttribute("placeholder",
        row.isSet ? "A value is set. Type a new one to replace it."
                  : "Not set. Type a value.");
    } else {
      $("editValue").removeAttribute("placeholder");
    }

    text($("editEnvNote"), row.overridden
      ? "This is currently overridden. The deployment overlay says \"" + row.envValue
        + "\" — resetting returns it to that."
      : "The deployment value is \"" + row.envValue + "\".");

    $("editReason").value = "";
    $("editTemporary").checked = !!(row.override && row.override.temporary);
    $("editReviewAt").disabled = !$("editTemporary").checked;
    $("editReviewAt").value = row.override && row.override.reviewAt
      ? row.override.reviewAt.slice(0, 10) : "";
    $("editScopeTeams").value = row.override ? (row.override.scopeTeams || []).join(", ") : "";
    $("editScopeUsers").value = row.override ? (row.override.scopeUsers || []).join(", ") : "";

    // Scoping needs a signed-in user to evaluate against, so it only exists for
    // web-side settings. Show why rather than hiding the control silently.
    $("scopeField").classList.toggle("is-disabled", !row.scopable);
    $("editScopeTeams").disabled = !row.scopable;
    $("editScopeUsers").disabled = !row.scopable;
    text($("scopeHint"), row.scopable
      ? "Leave blank to change it for everyone."
      : readBy(row.component));

    $("editReset").hidden = !row.overridden;
    $("editOverlay").hidden = false;
  }

  function closeEditor() {
    $("editOverlay").hidden = true;
    state.editing = null;
  }

  function csv(value) {
    return (value || "").split(",").map(function (s) { return s.trim(); })
      .filter(function (s) { return s; });
  }

  async function saveEdit() {
    var row = state.editing;
    if (!row) return;
    var err = $("editError");
    err.hidden = true;
    var temporary = $("editTemporary").checked;
    var reviewAt = $("editReviewAt").value;
    if (temporary && !reviewAt) {
      err.hidden = false;
      text(err, "Pick a review date — that is what makes it temporary.");
      return;
    }
    var sent = $("editValue").value;
    try {
      var result = await api("/settings/" + encodeURIComponent(row.key), {
        method: "PUT",
        body: JSON.stringify({
          value: sent,
          reason: $("editReason").value,
          temporary: temporary,
          reviewAt: temporary ? new Date(reviewAt + "T12:00:00Z").toISOString() : null,
          scopeTeams: row.scopable ? csv($("editScopeTeams").value) : [],
          scopeUsers: row.scopable ? csv($("editScopeUsers").value) : [],
        }),
      });
      state.page = result.page;
      var rb = $("restartBanner");
      if (result.reverted) {
        closeEditor();
        renderAll();
        rb.hidden = false;
        rb.innerHTML = "<strong>" + esc(row.label) + " was undone.</strong> "
          + "It saved, but the system stopped working with it, so the previous "
          + "value was put back automatically: " + esc(result.reverted);
        return;
      }
      // UI-18: the success shows on the pressed button, briefly, and then the
      // pop-up closes (UI-28) and the page says in words what was saved.
      var said = saveSaid(row, sent, result);
      var btn = $("editSave"), was = btn.textContent;
      btn.textContent = "Saved \u2713";
      state.editing = null;   // a second press in this moment saves nothing twice
      await new Promise(function (done) { setTimeout(done, 900); });
      btn.textContent = was;
      if (!state.editing) closeEditor();
      renderAll();
      rb.hidden = false;
      rb.innerHTML = said;
      flashRow(row.key);
      // On a page scrolled down, the answer would be out of sight above.
      var at = rb.getBoundingClientRect();
      var head = document.querySelector("header");
      var under = head ? head.getBoundingClientRect().bottom : 0;   // the header stays on top
      if (at.top < under || at.bottom > window.innerHeight) window.scrollTo(0, 0);
    } catch (e) {
      err.hidden = false;
      text(err, e.message);
    }
  }

  async function resetEdit() {
    var row = state.editing;
    if (!row) return;
    try {
      var result = await api("/settings/" + encodeURIComponent(row.key), {
        method: "DELETE",
        body: JSON.stringify({ reason: $("editReason").value }),
      });
      state.page = result.page;
      closeEditor();
      renderAll();
    } catch (e) {
      $("editError").hidden = false;
      text($("editError"), e.message);
    }
  }

  // --- integrations (prds/integrations-tab-plan.md) ---------------------------
  // One sub-tab per outside service, shown only while INTEGRATIONS_TAB is on.
  // Its settings are rendered by settingRow, the Settings tab's own row, and
  // edited by the same dialog through the same checked save path.

  function integrationRows(i) {
    var rows = (i.settings || []).slice();
    (i.sections || []).forEach(function (s) { rows = rows.concat(s.settings || []); });
    return rows;
  }

  function findIntegration(key) {
    return ((state.page && state.page.integrations) || []).filter(function (i) { return i.key === key; })[0] || null;
  }

  // Which folds the administrator left open, kept in this browser only.
  var OPEN_KEY = "cbm.setup.open";
  function openMap() {
    try { return JSON.parse(window.localStorage.getItem(OPEN_KEY) || "{}") || {}; } catch (e) { return {}; }
  }
  function isOpen(id) { return !!openMap()[id]; }
  function setOpen(id, open) {
    try {
      var m = openMap();
      if (open) m[id] = true; else delete m[id];
      window.localStorage.setItem(OPEN_KEY, JSON.stringify(m));
    } catch (e) { /* not remembered: the fold opens closed next time */ }
  }

  // The status screen's one line: in use, switched on, credentials, last test.
  function statusParts(i) {
    var st = i.status || {};
    var parts = [];
    if (st.alwaysInUse) parts.push("always in use");
    else parts.push(st.inUse ? "in use" : "not used by this chapter");
    if (i.key === "espocrm") {
      parts.push(st.dryRun ? "dry run — nothing is written to the CRM" : "writing to the CRM");
    } else if (!st.hasSwitches) {
      parts.push("no feature switch");
    } else {
      parts.push(st.on ? "on (" + st.onSwitches.join(", ") + ")" : "off");
    }
    var missing = st.credentialsMissing || [];
    parts.push(missing.length ? "credentials missing: " + missing.join(", ") : "credentials set");
    var run = st.tested;
    parts.push(run ? testedText(run) + (run.runBy ? ", run by " + run.runBy : "") + (run.trigger === "nightly" ? ", nightly" : "")
      : "not tested yet");
    return parts.join(" · ");
  }

  // Where an integration stands, and the one button that follows from it
  // (Doug's rulings 11-15-26, after the phase 11 review): Setup when it is not
  // set up, Fix when a result says there is a problem, Test Integration when
  // nothing is known to be wrong. Checked in this order.
  function integrationState(i) {
    var st = i.status || {}, w = i.wizard || null, run = st.tested;
    if (st.inUse === false) return { key: "unused", badge: "Not used by this chapter", action: w ? "setup" : "test" };
    if (w && w.inProgress) {
      return { key: "progress", badge: "Setup in progress · step " + w.position + " of " + w.total, action: "continue" };
    }
    if (run && run.outcome !== "ok") {
      var failed = (run.checks || []).filter(function (c) { return c.outcome === "failed"; }).length;
      return { key: "bad", action: w ? "fix" : "test",
               badge: run.outcome === "failed" ? "Needs attention · " + failed + (failed === 1 ? " check fails" : " checks fail")
                 : "Needs attention · the last test could not be completed" };
    }
    if (!run) {
      if ((st.credentialsMissing || []).length && w) return { key: "none", badge: "Not set up", action: "setup" };
      return { key: "none", badge: "Not tested yet", action: "test" };
    }
    // A passing test means the setup was completed, so a step left stopped
    // in the dialog never overrules it (Doug, 12-02-26, option A: the
    // Association's Zoom Meetings read "Setup not finished" from a failure
    // stored on its last step on 11-18-26, under a test that passed).
    return { key: "ok", badge: "Set up", action: "test" };
  }

  var ACTION_LABEL = { setup: "Setup", fix: "Fix", "continue": "Continue setup", test: "Test Integration",
                       review: "Review the setup", restart: "Start the setup again" };
  var ACTION_HINT = {
    test: "Run every check again now. Nothing is changed.",
    review: "Open the setup at its first step, to see or change any answer.",
    restart: "Open the setup at the first step that does not pass.",
  };

  function primaryLabel(i, action) {
    if (action === "setup" || action === "fix") return ACTION_LABEL[action] + " " + i.name;
    return ACTION_LABEL[action];
  }

  // Other Actions: everything the one button is not.
  function otherActions(i, action) {
    var w = i.wizard;
    var list = { fix: ["test", "review", "restart"], setup: ["test", "review"], "continue": ["test", "review", "restart"],
                 test: ["review", "restart"] }[action] || [];
    return list.filter(function (a) { return a === "test" ? i.testable : !!w; });
  }

  // MM-DD-YY HH:MM, local time.
  function stamp(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    if (isNaN(d.getTime())) return "";
    function two(n) { return (n < 10 ? "0" : "") + n; }
    return two(d.getMonth() + 1) + "-" + two(d.getDate()) + "-" + two(d.getFullYear() % 100)
      + " " + two(d.getHours()) + ":" + two(d.getMinutes());
  }

  var OUTCOME_WORDS = {
    ok: "passed",
    failed: "failed",
    unknown: "could not be completed",
  };

  function testedText(run) {
    if (!run) return "Not tested yet";
    return "last test " + (OUTCOME_WORDS[run.outcome] || run.outcome) + " " + stamp(run.finishedAt || run.startedAt);
  }

  function outcomeIcon(outcome) {
    if (outcome === "ok") return '<span class="su__ok" title="ok">\u2713</span>';
    if (outcome === "failed") return '<span class="su__bad" title="failed">\u2717</span>';
    if (outcome === "skipped") return '<span class="su__muted" title="not checked">\u2013</span>';
    return '<span class="su__unknown" title="unknown">?</span>';
  }

  // The last test's result: failed checks first, then the rest, then the facts.
  function checksBlock(i) {
    var run = (i.status || {}).tested;
    if (!run) return '<p class="su__cardline">No test has run yet. The setup runs each check as you reach its step.</p>';
    var order = { failed: 0, unknown: 1, ok: 2, skipped: 3 };
    var checks = (run.checks || []).slice().sort(function (a, b) {
      return (order[a.outcome] == null ? 9 : order[a.outcome]) - (order[b.outcome] == null ? 9 : order[b.outcome]);
    });
    var html = '<h3 class="su__h3">Checks from the last test</h3><ul class="su__itestchecks">' + checks.map(function (c) {
      return '<li class="su__itestcheck su__itestcheck--' + esc(c.outcome) + '">' + outcomeIcon(c.outcome)
        + " <strong>" + esc(c.label) + "</strong>"
        + (c.detail ? ' <span class="su__itestdetail">' + esc(c.detail) + "</span>" : "") + "</li>";
    }).join("") + "</ul>";
    var facts = run.facts || [];
    if (facts.length) {
      html += '<h3 class="su__h3">Integration facts</h3><dl class="su__facts">' + facts.map(function (f) {
        return "<dt>" + esc(f.label) + "</dt><dd>" + esc(f.value) + "</dd>";
      }).join("") + "</dl>";
    }
    return html;
  }

  function statusCard(i) {
    var s = integrationState(i);
    var others = otherActions(i, s.action);
    var html = '<section class="su__card"><div class="su__cardtop"><div class="su__cardhead">'
      + '<div class="su__cardname"><h2 class="su__h2">' + esc(i.name) + '</h2><span class="su__badge su__badge--' + esc(s.key) + '">'
      + esc(s.badge) + "</span></div>"
      + '<p class="su__cardline">' + esc(statusParts(i)) + "</p></div>"
      + '<div class="su__cardbtns"><button type="button" class="cbm-button" data-ia="' + esc(i.key + "|" + s.action) + '">'
      + esc(primaryLabel(i, s.action)) + "</button>";
    if (others.length) {
      html += '<div class="su__menuwrap"><button type="button" class="cbm-button cbm-button--secondary" data-menu="' + esc(i.key)
        + '" aria-haspopup="menu" aria-expanded="false">Other Actions ▾</button>'
        + '<ul class="su__menu" role="menu" hidden>' + others.map(function (a) {
          return '<li role="none"><button type="button" role="menuitem" data-ia="' + esc(i.key + "|" + a) + '">'
            + esc(ACTION_LABEL[a]) + '<small>' + esc(ACTION_HINT[a] || "") + "</small></button></li>";
        }).join("") + "</ul></div>";
    }
    html += '</div></div><p class="form-error" id="testError" role="alert" hidden></p>' + checksBlock(i) + "</section>";
    return html;
  }

  async function runTest(key, btn) {
    var i = findIntegration(key);
    if (!i) return;
    var err = $("testError");
    if (err) err.hidden = true;
    try {
      var result = await api("/integrations/" + encodeURIComponent(key) + "/test", { method: "POST" });
      i.status.tested = result.run;
      renderIntegrations();
      // The wizard is worked out on the server from the stored runs: read
      // the page again so it is not left stale.
      await refreshPage();
    } catch (e) {
      err = $("testError");
      if (err) { err.hidden = false; text(err, e.message); }
    }
  }

  // Reads the whole page payload again (settings, status lines, the
  // wizards, Claude's spend) and redraws. Never throws.
  async function refreshPage() {
    try {
      state.page = await api("/settings");
      renderAll();
    } catch (e) { /* the page keeps what it showed */ }
  }

  function money(n) { return "$" + (Math.round((n || 0) * 100) / 100).toFixed(2); }

  // The setup runs in a dialog (Doug's ruling 11-15-26): one step at a time —
  // what, why, how — checked before the next. The guide chooses the steps
  // (W2); Claude helps only when asked (W6). Closing keeps the place, for
  // every administrator.
  var wizPoll = null;

  var DIALOG_VERB = { fix: "Fix", setup: "Setup", "continue": "Setup", review: "Review the setup of", restart: "Setup" };

  function openDialog(key, mode) {
    state.dialog = { key: key, mode: mode };
    renderDialog();
    var first = $("wizOverlay").querySelector(".su__wizfoot .cbm-button:not(.cbm-button--secondary), .su__wizfoot button");
    if (first) first.focus();
  }

  function closeDialog() {
    state.dialog = null;
    $("wizOverlay").hidden = true;
  }

  // A failure the stored test already shows, so a Fix opens with it named.
  function upfrontFailure(w) {
    if (w.failure) return w.failure.reason;
    var s = w.screen || {}, now = w.checkNow;
    if (!now || now.result !== "fail" || String(s.check || "").indexOf("test:") !== 0) return "";
    if (/has not been run yet/.test(now.reason || "")) return "";
    return now.reason || "";
  }

  function renderDialog() {
    var d = state.dialog;
    if (!d) { $("wizOverlay").hidden = true; return; }
    var i = findIntegration(d.key);
    if (!i || !i.wizard) { closeDialog(); return; }
    var w = i.wizard;
    $("wizOverlay").hidden = false;
    text($("wizTitle"), (DIALOG_VERB[d.mode] || "Setup") + " " + i.name);
    var body = "", foot = "";
    var close = '<button type="button" class="cbm-button" data-wizclose="1">Close</button>';
    if (w.status === "done" || w.status === "ended") {
      text($("wizStep"), "");
      $("wizBar").style.width = "100%";
      body = '<p class="su__wizdone">' + (w.status === "done" ? "✓ " + esc(i.name) + " is set up. Every check passes." : esc(w.ended)) + "</p>";
      $("wizBody").innerHTML = body;
      $("wizFoot").innerHTML = "<span></span>" + close;
      return;
    }
    var s = w.screen;
    text($("wizStep"), "Step " + w.position + " of " + w.total + " · closing keeps your place");
    $("wizBar").style.width = Math.round(100 * w.position / Math.max(1, w.total)) + "%";
    var failure = upfrontFailure(w);
    var help = w.help && w.help.screen === s.id ? w.help : null;
    var agent = i.agent || {};
    if (failure) {
      if (!help && agent.stored) {
        body += '<p class="su__hint">Ask Claude has spent ' + esc(money(agent.spent)) + " of the "
          + esc(money(agent.budget)) + " monthly budget this month.</p>";
      }
      body += '<div class="su__wizfail"><p><strong>Not done yet:</strong> ' + esc(failure) + "</p>"
        + (s.ifNot ? "<p><strong>If not:</strong> " + esc(s.ifNot) + "</p>" : "") + "</div>";
    }
    if (help && help.status === "running") {
      body += '<p class="su__hint">Claude is looking into it. This takes up to a minute; the dialog updates by itself.</p>';
    } else if (help && help.text) {
      body += '<div class="su__wizhelp"><p class="su__wizlabel">Claude</p><p>' + esc(help.text) + "</p>"
        + (help.cost != null ? '<p class="su__diagmeta">cost ' + esc(money(help.cost)) + "</p>" : "") + "</div>";
    }
    body += '<h3 class="su__wiztitle">' + esc(s.title) + "</h3><dl class=\"su__wizwh\">"
      + (s.what ? "<dt>What</dt><dd>" + esc(s.what) + "</dd>" : "")
      + (s.why ? "<dt>Why</dt><dd>" + esc(s.why) + "</dd>" : "")
      // After a failure the button reads Check again, so the guide's "Click Done" follows it.
      + (s.how ? "<dt>How</dt><dd>" + esc(failure && s.kind === "done" ? s.how.replace(/\bClick Done\b/g, "Click Check again") : s.how) + "</dd>" : "")
      + (s.see ? "<dt>You should see</dt><dd>" + esc(s.see) + "</dd>" : "") + "</dl>";
    (s.copy || []).forEach(function (c, n) {
      var cid = "wizcopy-" + n;
      body += '<div class="su__diagcopy"><code id="' + cid + '">' + esc(c) + '</code> <button type="button" class="cbm-button cbm-button--secondary" data-copy="' + cid + '">Copy</button></div>';
    });
    if (s.kind === "enter") {
      body += '<div class="su__wizbox"><input type="' + (s.secret ? "password" : "text") + '" class="su__wizinput" id="wizValue" autocomplete="off" value="'
        + esc(s.secret ? "" : (s.value || "")) + '" placeholder="' + esc(s.secret ? (s.isSet ? "Set — paste a new value to replace it" : "Paste it here") : "")
        + '" aria-label="' + esc(s.title) + '" />'
        // View: shows what is in the box, so a paste can be checked before it
        // is saved (Doug, 11-16-26). Never the stored secret: it never reaches the page.
        + (s.secret ? ' <button type="button" class="cbm-button cbm-button--secondary" data-wizreveal="1" aria-pressed="false">View</button>' : "")
        + "</div>";
    }
    body += '<p class="form-error" id="wizError" role="alert" hidden></p>';
    $("wizBody").innerHTML = body;

    foot = w.canBack ? '<button type="button" class="cbm-button cbm-button--secondary" data-wiz="' + esc(i.key + "|back|") + '">← Back</button>' : "<span></span>";
    foot += '<div class="su__wizfootright">';
    if (failure && !help) {
      foot += '<button type="button" class="cbm-button cbm-button--secondary" data-wiz="' + esc(i.key + "|ask|" + s.id) + '">Ask Claude about this</button>';
    }
    if (s.kind === "question") {
      s.answers.forEach(function (a) {
        foot += '<button type="button" class="cbm-button" data-wiz="' + esc(i.key + "|answer|" + s.id + "|" + a) + '">' + esc(a) + "</button>";
      });
    } else if (s.kind === "enter") {
      foot += '<button type="button" class="cbm-button" data-wiz="' + esc(i.key + "|enter|" + s.id) + '">Save and check</button>';
    } else if (s.kind === "action") {
      foot += '<button type="button" class="cbm-button" data-wiz="' + esc(i.key + "|run|" + s.id) + '">' + esc(s.runLabel || "Run") + "</button>";
    } else if (s.kind === "connect") {
      // Leaves for the vendor's sign-in; the page reopens this step on return.
      foot += '<button type="button" class="cbm-button cbm-button--secondary" data-wiz="' + esc(i.key + "|done|" + s.id) + '">Done</button>'
        + '<a class="cbm-button" href="/api/setup/mailing/connect">Connect</a>';
    } else {
      foot += '<button type="button" class="cbm-button" data-wiz="' + esc(i.key + "|done|" + s.id) + '">' + (failure ? "Check again" : "Done") + "</button>";
    }
    foot += "</div>";
    $("wizFoot").innerHTML = foot;
  }

  async function wizardAction(spec) {
    var a = spec.split("|");
    var key = a[0], action = a[1], screen = a[2] || "", answer = a.slice(3).join("|");
    var body = { screen: screen, answer: answer, value: "" };
    if (action === "enter") { var box = $("wizValue"); body.value = box ? box.value : ""; }
    try {
      var r = await api("/integrations/" + encodeURIComponent(key) + "/wizard/" + action, { method: "POST", body: JSON.stringify(body) });
      state.page = r.page;
      renderAll();
      return true;
    } catch (e) {
      var err = state.dialog ? $("wizError") : $("testError");
      if (err) { err.hidden = false; text(err, e.message); }
      return false;
    }
  }

  // The status screen's button and its Other Actions.
  async function integrationAction(spec) {
    var a = spec.split("|"), key = a[0], action = a[1];
    var i = findIntegration(key);
    if (!i) return;
    closeMenus();
    if (action === "test") { await runTest(key); return; }
    var w = i.wizard || {};
    if (action === "fix" || action === "restart") {
      if (await wizardAction(key + "|restart|")) openDialog(key, action === "fix" ? "fix" : "restart");
      return;
    }
    if (action === "review") {
      if (await wizardAction(key + "|review|")) openDialog(key, "review");
      return;
    }
    if (action === "setup" && (w.status === "done" || w.status === "ended")) {
      if (await wizardAction(key + "|restart|")) openDialog(key, "setup");
      return;
    }
    openDialog(key, action);
  }

  function closeMenus() {
    Array.prototype.forEach.call(document.querySelectorAll(".su__menu"), function (m) { m.hidden = true; });
    Array.prototype.forEach.call(document.querySelectorAll("[data-menu]"), function (b) { b.setAttribute("aria-expanded", "false"); });
  }

  function pollWizard() {
    if (wizPoll) return;
    wizPoll = setTimeout(async function () { wizPoll = null; await refreshPage(); }, 5000);
  }

  function settingsTable(rows) {
    if (!rows.length) return "";
    return '<table class="su__table su__table--settings">' + SETTINGS_HEAD + "<tbody>"
      + rows.map(settingRow).join("") + "</tbody></table>";
  }

  function usedByBlock(i) {
    var list = i.usedBy || [];
    if (!list.length) return "";
    return '<section class="su__group"><h2 class="su__h2">Used by</h2>'
      + '<p class="su__note">These stay where they are and are changed there. '
      + "A row marked <em>needs " + esc(i.name) + "</em> cannot work without it.</p>"
      + '<table class="su__table su__table--usedby"><thead><tr>'
      + '<th data-col="setting" data-sortable="false">Setting</th>'
      + '<th data-col="value" data-sortable="false">Value</th>'
      + '<th data-col="where" data-sortable="false">Where it is changed</th></tr></thead><tbody>'
      + list.map(function (u) {
          return "<tr><td>" + esc(u.label) + '<div class="su__key">' + esc(u.key) + "</div></td>"
            + '<td class="su__valuecell">' + valueCell(u) + "</td>"
            + '<td><a href="#settings" class="su__goto" data-goto="' + esc(u.key) + '">'
            + ((state.page.areas ? u.area : u.group) ? "Settings tab, " + esc(state.page.areas ? u.area : u.group) : "Settings tab") + "</a>"
            + (u.blocks ? ' <span class="su__chip su__chip--warn">needs ' + esc(i.name) + "</span>" : "")
            + "</td></tr>";
        }).join("") + "</tbody></table></section>";
  }

  function renderIntegrations() {
    var page = state.page;
    var on = !!(page && page.integrationsTab);
    $("integrationsTabBtn").hidden = !on;
    if (!on) {
      if (state.tab === "integrations") selectTab("settings");
      return;
    }
    var list = page.integrations || [];
    if (!state.subtab || !findIntegration(state.subtab)) state.subtab = list.length ? list[0].key : null;
    $("integrationTabs").innerHTML = list.map(function (i) {
      var unused = i.status && i.status.inUse === false;
      var st = integrationState(i);
      return '<button type="button" class="su__subtab' + (i.key === state.subtab ? " is-active" : "")
        + (unused ? " is-unused" : "") + '" data-subtab="' + esc(i.key) + '" role="tab" title="' + esc(st.badge) + '">'
        + '<span class="su__dot su__dot--' + esc(st.key) + '" aria-hidden="true"></span>'
        + esc(i.name) + "</button>";
    }).join("");
    var i = findIntegration(state.subtab);
    if (!i) { $("integrationBody").innerHTML = ""; return; }
    var html = statusCard(i);
    if (i.wizard && i.wizard.help && i.wizard.help.status === "running") pollWizard();
    if (i.status && i.status.inUse === false) {
      html += '<p class="su__note su__note--warn"><strong>Not used by this chapter.</strong> '
        + "Its settings stay here and can still be changed. Its warnings are left out of "
        + "Feature readiness, and none of its features can be switched on until it is "
        + "marked in use.</p>";
    }
    var openId = i.key + "/__settings";
    html += '<details class="su__section su__settingsfold" data-open="' + esc(openId) + '"' + (isOpen(openId) ? " open" : "")
      + "><summary>Settings and what uses " + esc(i.name) + '</summary><div class="su__foldbody">' + settingsTable(i.settings || []);
    (i.sections || []).forEach(function (s) {
      var id = i.key + "/" + s.key;
      html += '<details class="su__section" data-section="' + esc(id) + '"'
        + (state.closed[id] ? "" : " open") + "><summary>" + esc(s.title) + "</summary>"
        + (settingsTable(s.settings || []) || '<p class="su__hint">Nothing here.</p>') + "</details>";
    });
    html += usedByBlock(i);
    if ((i.runbooks || []).length) {
      html += '<p class="su__hint">Runbook' + (i.runbooks.length === 1 ? "" : "s") + " in the repository: "
        + i.runbooks.map(function (r) { return "<code>" + esc(r) + "</code>"; }).join(", ") + "</p>";
    }
    html += "</div></details>";
    $("integrationBody").innerHTML = html;
    renderDialog();
    Array.prototype.forEach.call($("integrationBody").querySelectorAll("table"), function (t) {
      fitGrid(t, t.classList.contains("su__table--usedby") ? "setup.usedBy" : "setup.settings");
    });
  }

  function selectSubtab(key) {
    if (!findIntegration(key)) return;
    state.subtab = key;
    if (state.tab !== "integrations") selectTab("integrations");
    else renderIntegrations();
    history.replaceState(null, "", window.location.pathname + "#integrations/" + key);
  }

  // A "Used by" link: the setting is changed on the Settings tab, so go there,
  // make sure no filter hides it, and bring its row into view.
  function gotoSetting(key) {
    ensureSettingsGrid().bar.clear();
    var area = areaOfKey(key);
    if (area) { state.area = area; rememberArea(area); }
    selectTab("settings");
    renderSettings();
    var tr = document.querySelector('#settingsRows tr[data-key="' + key + '"]');
    if (!tr) return;
    tr.scrollIntoView({ block: "center" });
    tr.classList.add("is-flash");
    setTimeout(function () { tr.classList.remove("is-flash"); }, 2500);
  }

  // --- readiness -------------------------------------------------------------

  function checkIcon(ok) {
    if (ok === true) return '<span class="su__ok">✓</span>';
    if (ok === false) return '<span class="su__bad">✗</span>';
    return '<span class="su__unknown">?</span>';
  }

  // Every switch the worker runs with differently from the web part, in the
  // server's own words, whether or not a card below carries it (#133). A
  // difference that is expected, such as a switch only the worker reads,
  // takes a tick; any other takes a cross.
  function renderWorkerSwitches(list) {
    if (!list || !list.length) return "";
    var faults = list.filter(function (r) { return !r.expected; }).length;
    var items = list.map(function (r) {
      return "<li>" + checkIcon(r.expected ? true : false) + " " + esc(r.text) + "</li>";
    }).join("");
    return '<section class="su__feature su__feature--' + (faults ? "blocked" : "ready")
      + '" id="workerSwitches"><h3>The worker\u2019s switches</h3>'
      + '<ul class="su__checks">' + items + "</ul></section>";
  }

  async function loadReadiness() {
    var data = await api("/readiness");
    text($("readinessHint"),
      "CRM: " + data.crm + (data.dryRun ? " (dry-run)" : "")
      + (data.crmReachable ? "" : " — could not be read, so CRM checks show as unknown")
      + " · worker heartbeat: "
      + (data.workerHeartbeatAgeSeconds == null
          ? "never seen"
          : Math.round(data.workerHeartbeatAgeSeconds) + "s ago")
      + (data.workerStale ? " (stale)" : "")
      + (data.counts
          ? " \u00b7 " + data.counts.blocked + " blocked, " + data.counts.unknown + " unknown"
            + (data.counts.notUsed ? " (" + data.counts.notUsed + " left out: not used by this chapter)" : "")
          : ""));

    $("readinessRows").innerHTML = renderWorkerSwitches(data.workerSwitches) + data.features.map(function (f) {
      var checks = f.checks.map(function (c) {
        // A line the application can fix offers a button (event hosting plan
        // § 8 item 3, ruling R2): the first click says exactly what changes,
        // the second does it. Never disabled, never hidden.
        var fix = c.fix
          ? ' <button type="button" class="cbm-button cbm-button--secondary su__mini" data-fix="'
            + esc(c.fix.action) + '" data-fix-confirm="' + esc(c.fix.confirm) + '">'
            + esc(c.fix.button) + "</button>"
            + ' <span class="su__fixmsg" data-fix-msg="' + esc(c.fix.action) + '"></span>'
          : "";
        return "<li>" + checkIcon(c.ok) + " " + esc(c.label)
          + ' <span class="su__muted">' + esc(c.detail) + "</span>" + fix + "</li>";
      }).join("");
      var warn = f.workerWarning
        ? '<p class="su__disagree">This runs on the worker, and the worker has not '
          + "checked in recently — the flag is on but nothing will happen.</p>"
        : "";
      return '<section class="su__feature su__feature--' + esc(f.status) + '">'
        + '<h3>' + esc(f.name) + ' <span class="su__chip su__chip--' + esc(f.status) + '">'
        + esc(f.status) + "</span>"
        + '<span class="su__chip su__chip--muted">' + esc(f.component) + "</span></h3>"
        + (f.note ? '<p class="su__rowhelp">' + esc(f.note) + "</p>" : "")
        + (f.excludedNote ? '<p class="su__note su__note--warn">' + esc(f.excludedNote) + "</p>" : "")
        + (f.integration
            ? '<p class="su__rowhelp"><a href="#integrations/' + esc(f.integration) + '" data-subtab="'
              + esc(f.integration) + '">' + esc(f.integrationName) + " settings</a></p>"
            : "")
        + warn
        + (checks ? "<ul class=\"su__checks\">" + checks + "</ul>" : "")
        + (f.key === "mailing" ? renderMailing(data.mailing) : "")
        + (f.key === "central_reporting" ? renderCentral(data.central) : "")
        + "</section>";
    }).join("");
  }

  // --- central services: this chapter's connection (central services phase 1) ---
  // The status in words from reporting/service.status, with the times in the
  // reader's own clock. Check now is never hidden or disabled: with the
  // connection switched off, the server answers why.
  function localTime(stamp) {
    if (!stamp) return "";
    var d = new Date(stamp);
    if (isNaN(d)) return String(stamp);
    return d.toLocaleString(undefined, { month: "short", day: "numeric", year: "numeric",
      hour: "numeric", minute: "2-digit" });
  }
  // Two connections (#169): c.production is there only while the second one is
  // switched on, or while reports saved for production still wait. Each part
  // then carries its own heading; Check now checks both.
  function centralLines(c, production) {
    var lines = ['<p class="su__mailing-line"><strong>' + esc(c.summary || "") + "</strong></p>"];
    if (c.message) lines.push('<p class="su__mailing-line">' + esc(c.message) + "</p>");
    if (c.enrolledAt) lines.push('<p class="su__mailing-line">Enrolled on ' + esc(localTime(c.enrolledAt)) + ".</p>");
    // Switched off, the second connection's record is not read: say nothing of it.
    if (c.on || !production) lines.push('<p class="su__mailing-line">' + (c.heardAt
      ? "The central system last heard from this application on " + esc(localTime(c.heardAt)) + "."
      : "The central system has not heard from this application yet.") + "</p>");
    if (c.attemptAt) lines.push('<p class="su__mailing-line su__muted">Last attempt: ' + esc(localTime(c.attemptAt)) + ".</p>");
    if (c.templates) lines.push('<p class="su__mailing-line">' + esc(c.templates) + "</p>");
    // Phase 3: where Help's report buttons go, and what waits to be sent.
    if (c.on && !production) lines.push('<p class="su__mailing-line">' + (c.reportsOn
      ? "Help's Report a defect and Request an enhancement send reports to central services."
      : "Help's Report a defect and Request an enhancement send email, because the central system does not take reports from this chapter yet.") + "</p>");
    if (c.reportsWaiting != null) lines.push('<p class="su__mailing-line">' + (c.reportsWaiting
      ? (c.reportsWaiting === 1 ? "1 report is" : c.reportsWaiting + " reports are") + " saved here and waiting to be sent. "
        + (production && !c.on ? (c.reportsWaiting === 1 ? "It is" : "They are") + " sent once the second connection is switched on again." : "Check now sends them.")
      : "No report is waiting to be sent.") + "</p>");
    return lines.join("");
  }
  function renderCentral(c) {
    if (!c) return "";
    var body = c.production
      ? '<h4 class="su__wizlabel">Testing: this chapter\u2019s own connection</h4>' + centralLines(c, false)
        + '<div class="su__mailing"><h4 class="su__wizlabel">Production: the second connection</h4>'
        + centralLines(c.production, true) + "</div>"
      : centralLines(c, false);
    return '<div class="su__mailing" id="centralCard">' + body
      + '<p class="su__mailing-actions"><button type="button" class="cbm-button cbm-button--secondary" data-central-check="1">Check now</button>'
      + ' <span class="su__fixmsg" id="centralMsg" role="alert"></span></p></div>';
  }
  async function centralCheck(btn) {
    var msg = $("centralMsg");
    if (msg) text(msg, "");
    try {
      await api("/central/check", { method: "POST", body: "{}" });
      await loadReadiness();
    } catch (e) {
      if (msg) text(msg, e.message);
    }
  }

  // --- mailing service connection (Phase C) -----------------------------------
  // The credential here is a GRANT: after the client ID and secret are set, an
  // administrator connects the account in a browser round trip. The redirect
  // address is computed server-side from APP_BASE_URL and shown here with a
  // copy button, so the value registered on the vendor's application is the
  // value used. Buttons are never hidden or disabled (convention): Connect
  // explains itself server-side with a 400 when something is missing.
  function renderMailing(mail) {
    if (!mail) return "";
    var conn = mail.connection;
    var line;
    if (conn && conn.status === "connected") {
      line = "Connected as <strong>" + esc(conn.accountLabel || "the mailing account") + "</strong>"
        + (conn.connectedBy ? " by " + esc(conn.connectedBy) : "")
        + (conn.connectedAt ? " on " + esc(conn.connectedAt.slice(0, 10)) : "")
        + (conn.lastRefreshAt ? " · token refreshed " + esc(conn.lastRefreshAt.slice(0, 16).replace("T", " ")) : "")
        + "."
        + (conn.lastPushSummary
            ? " Last push " + esc((conn.lastPushAt || "").slice(0, 16).replace("T", " "))
              + ": audience " + esc(String(conn.lastPushSummary.audience))
              + ", added " + esc(String(conn.lastPushSummary.added))
              + ", removed " + esc(String(conn.lastPushSummary.removed))
              + (conn.lastPushSummary.partial ? ' <span class="su__bad">(partial)</span>' : "")
              + "."
            : " No push has run yet.");
    } else if (conn) {
      line = '<span class="su__bad">Needs re-authorisation</span>'
        + (conn.lastError ? " — " + esc(conn.lastError) : "")
        + ". Connect again to restore the push and pull.";
    } else {
      line = "Not connected.";
    }
    var redirect = mail.redirectUri
      ? '<code class="su__code" id="mailingRedirect">' + esc(mail.redirectUri) + "</code> "
        + '<button type="button" class="cbm-button cbm-button--secondary su__mini" data-copy="mailingRedirect">Copy</button>'
      : '<span class="su__bad">APP_BASE_URL is not set, so the address cannot be built.</span>';
    return '<div class="su__mailing">'
      + '<p class="su__mailing-line">' + line + "</p>"
      + '<p class="su__rowhelp">Redirect address to register on the developer application: ' + redirect + "</p>"
      + '<p class="su__mailing-actions">'
      + '<a class="cbm-button" href="/api/setup/mailing/connect" data-mailing-connect="1">'
      + (conn ? "Reconnect" : "Connect") + "</a> "
      + '<button type="button" class="cbm-button cbm-button--secondary" data-mailing-disconnect="1">Disconnect</button>'
      + '<span class="su__muted" id="mailingMsg"></span>'
      + "</p></div>";
  }

  async function copyText(id, btn) {
    var el = $(id);
    if (!el) return;
    var value = el.textContent;
    try {
      await navigator.clipboard.writeText(value);
      var was = btn.textContent; btn.textContent = "Copied";
      setTimeout(function () { btn.textContent = was; }, 1200);
    } catch (e) {
      var range = document.createRange(); range.selectNodeContents(el);
      var sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(range);
    }
  }

  // --- the Event hosting card's fixes (plan § 8 item 3, ruling R2) ------------
  var fixArmed = { action: "", at: 0 };

  async function runFix(btn) {
    var action = btn.dataset.fix;
    var msgs = document.querySelectorAll('[data-fix-msg="' + action + '"]');
    function say(t) { Array.prototype.forEach.call(msgs, function (m) { text(m, t); }); }
    var now = Date.now();
    if (fixArmed.action !== action || now - fixArmed.at > 15000) {
      fixArmed = { action: action, at: now };
      say(btn.dataset.fixConfirm);
      return;
    }
    fixArmed = { action: "", at: 0 };
    say("Working…");
    try {
      var r = await api("/readiness/fix", {
        method: "POST", body: JSON.stringify({ action: action }),
      });
      say(r.message);
      if (r.ok) setTimeout(function () { loadReadiness().catch(function () {}); }, 2500);
    } catch (e) {
      say(e.message);
    }
  }

  var mailingDisconnectArmed = 0;

  async function disconnectMailing(btn) {
    var msg = $("mailingMsg");
    // Two clicks inside five seconds: the page cannot show a confirm() dialog,
    // and the button must never be hidden. Reversible anyway — Connect again.
    var now = Date.now();
    if (now - mailingDisconnectArmed > 5000) {
      mailingDisconnectArmed = now;
      text(msg, "Click Disconnect again within five seconds to remove the connection.");
      return;
    }
    mailingDisconnectArmed = 0;
    try {
      var r = await fetch("/api/setup/mailing/disconnect", {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
      });
      var body = null; try { body = await r.json(); } catch (e) { body = null; }
      if (!r.ok) throw new Error((body && body.detail) || ("HTTP " + r.status));
      text(msg, body.removed ? "Disconnected." : "There was no connection to remove.");
      loadReadiness().catch(function () {});
    } catch (e) {
      text(msg, e.message);
    }
  }

  async function connectMailing(ev) {
    // A plain link would land on a JSON 400 when something is missing; ask
    // first so the reason shows here, and only then let the browser go.
    ev.preventDefault();
    var msg = $("mailingMsg");
    text(msg, "");
    try {
      var r = await fetch("/api/setup/mailing/connect", { credentials: "same-origin", redirect: "manual" });
      if (r.status === 400) {
        var body = null; try { body = await r.json(); } catch (e) { body = null; }
        text(msg, (body && body.detail) || "Connect is not possible yet.");
        return;
      }
    } catch (e) { /* an opaque redirect response is the success case */ }
    window.location.href = "/api/setup/mailing/connect";
  }

  function announceMailingOutcome() {
    var q = new URLSearchParams(window.location.search);
    var outcome = q.get("mailing");
    if (!outcome) return false;
    var detail = q.get("detail") || "";
    var banner = $("restartBanner");
    var wording = {
      connected: "Mailing service connected" + (detail ? " as " + detail : "") + ".",
      declined: "The mailing service authorisation was declined" + (detail ? ": " + detail : "") + ".",
      failed: "The mailing service could not be connected" + (detail ? ": " + detail : "") + ".",
    }[outcome] || ("Mailing service: " + outcome);
    banner.textContent = wording;
    banner.hidden = false;
    // Never leave the outcome in the address bar — a reload would re-announce it.
    history.replaceState(null, "", window.location.pathname + "#readiness");
    return true;
  }

  // --- environment diff ------------------------------------------------------

  // No filter: the toolbar gives the count, the search and Options. The
  // message in the grid's place says what there is to see (UI-29).
  var diffGrid = null, diffData = null;
  var DIFF_BAR = {
    noun: "difference|differences",
    text: function (d) { return [d.label, d.key, d.local, d.peer, d.localOverridden || d.peerOverridden ? "override" : ""].filter(function (x) { return x != null && x !== ""; }).join(" "); },
    empty: "Choose Compare with the other environment to see where the two differ.",
    onChange: function () { renderDiff(); },
  };
  function ensureDiffGrid() {
    if (diffGrid) return diffGrid;
    DIFF_BAR.host = $("diffBar");
    DIFF_BAR.actions = $("diffActions");
    diffGrid = window.CBMGrid.enhance($("diffTable"), { key: "setup.diff", toolbar: DIFF_BAR });
    renderDiff();
    return diffGrid;
  }
  // A heading's words, kept clear of the grid's own handle inside it.
  function headText(th, value) {
    var n = th.firstChild;
    if (n && n.nodeType === 3) n.nodeValue = value;
    else th.insertBefore(document.createTextNode(value), n);
  }
  function renderDiff() {
    var grid = ensureDiffGrid(), all = (diffData && diffData.differences) || [];
    var rows = all.filter(function (d) { return grid.bar.test(d); });
    $("diffBody").innerHTML = rows.map(function (d) {
      return "<tr><td>" + esc(d.label) + '<div class="su__key">' + esc(d.key) + "</div></td>"
        + "<td>" + esc(d.local == null ? "—" : d.local)
        + (d.localOverridden ? ' <span class="su__chip su__chip--override">override</span>' : "")
        + "</td><td>" + esc(d.peer == null ? "—" : d.peer)
        + (d.peerOverridden ? ' <span class="su__chip su__chip--override">override</span>' : "")
        + "</td></tr>";
    }).join("");
    grid.refresh();
    grid.bar.drawn({ shown: rows.length, total: all.length, tbody: $("diffBody") });
  }

  async function loadDiff() {
    ensureDiffGrid();
    var data = await busyOver($("diffRows"), api("/diff"));
    if (!data.ok) {
      diffData = null;
      DIFF_BAR.empty = data.error || "The other environment could not be read.";
      text($("diffStat"), "");
      renderDiff();
      return;
    }
    diffData = data;
    DIFF_BAR.empty = "The two environments agree on every curated setting.";
    text($("diffStat"), data.sameCount + " identical");
    var heads = $("diffTable").querySelectorAll("thead th");
    headText(heads[1], data.localEnvironment || "here");
    headText(heads[2], data.peerEnvironment || "peer");
    renderDiff();
  }

  // --- operations ------------------------------------------------------------

  // The last result per job, so a re-render of the job list cannot lose the
  // plan you are supposed to be reviewing. runJob used to write the output
  // into the job's panel and then call loadJobs(), which rebuilds the panel's
  // innerHTML — the plan flashed and vanished, leaving a history row saying
  // "done" and nothing to review. That defeated the point of dry-run-then-apply.
  var lastResult = {};

  function jobOutput(run) {
    if (!run) return "";
    var cls = run.status === "done" ? "" : " su__pre--warn";
    return '<pre class="su__pre' + cls + '">' + esc(run.error ? run.error + "\n\n" + run.output : run.output) + "</pre>";
  }

  async function loadJobs() {
    var data = await busyOver($("jobHistory"), api("/jobs"));
    if (!data.available) {
      $("jobRows").innerHTML = '<p class="su__hint">No database is attached, so jobs '
        + "cannot be run or recorded here.</p>";
      renderRuns([]);
      return;
    }
    // A redraw keeps what the administrator typed in each Reason box: a Dry
    // run redraws every card, and an emptied box refused the Apply that
    // followed it (tester sitting 12-18-26, #142).
    var typed = {};
    Array.prototype.forEach.call(document.querySelectorAll("[data-reason]"), function (el) {
      typed[el.dataset.reason] = el.value;
    });
    $("jobRows").innerHTML = data.jobs.map(function (j) {
      var actions = j.runnable
        ? '<button type="button" class="cbm-button cbm-button--secondary" data-dry="' + esc(j.key) + '">'
          + (j.twoStep ? "Dry run" : "Run") + "</button>"
          + (j.twoStep ? '<button type="button" class="cbm-button" data-apply="' + esc(j.key) + '">Apply the plan</button>' : "")
        : '<p class="su__disagree">' + esc(j.unavailableReason) + "</p>";
      return '<section class="su__job" data-job="' + esc(j.key) + '">'
        + "<h3>" + esc(j.name)
        + (j.mutating ? ' <span class="su__chip su__chip--warn">changes data</span>'
                      : ' <span class="su__chip su__chip--muted">read-only</span>') + "</h3>"
        + "<p>" + esc(j.description) + "</p>"
        + (j.runnable && j.mutating
            ? '<div class="su__field su__reasonfield">'
              + '<label for="jobReason-' + esc(j.key) + '">Reason'
              + ' <span class="su__req">Required to apply</span></label>'
              + '<input type="text" class="su__reason" id="jobReason-' + esc(j.key)
              + '" data-reason="' + esc(j.key) + '" value="' + esc(typed[j.key] || "") + '" />'
              + "</div>" : "")
        + '<div class="su__jobactions">'
        + actions + "</div>"
        + '<div class="su__joboutput" data-output="' + esc(j.key) + '"></div>'
        + "</section>";
    }).join("");

    Object.keys(lastResult).forEach(function (key) {
      var slot = document.querySelector('[data-output="' + key + '"]');
      if (slot) slot.innerHTML = resultBlock(lastResult[key]);
    });

    // Every past run keeps its report: a run that says "done" and shows nothing
    // is not a record of anything (and an apply is judged against the plan it
    // was applied from, which has to stay readable afterwards).
    jobRuns = {};
    data.recent.forEach(function (r) { jobRuns[r.id] = r; });
    renderRuns(data.recent);
  }

  // The run history: no filter and no search. Its toolbar gives the count
  // and Options; it lists the most recent runs only, which the count says.
  var runsGrid = null;
  function renderRuns(recent) {
    if (!runsGrid) {
      runsGrid = window.CBMGrid.enhance($("runsTable"), {
        key: "setup.runs", fixedSort: true,
        toolbar: { host: $("runsBar"), noun: "recent run|recent runs", search: false,
                   empty: "No jobs have been run yet." },
      });
    }
    $("runsBody").innerHTML = recent.map(function (r, i) {
      var has = !!(r.output || r.error);
      return "<tr" + (i % 2 ? ' class="su__alt"' : "") + "><td>" + esc((r.startedAt || "").replace("T", " ").slice(0, 16)) + "</td>"
        + "<td>" + esc(r.name) + "</td><td>" + esc(r.mode) + "</td>"
        + '<td><span class="su__chip su__chip--' + esc(r.status) + '">' + esc(r.status) + "</span></td>"
        + "<td>" + esc(r.actor) + "</td><td>" + esc(r.reason) + "</td>"
        + "<td>" + (has
            ? '<button type="button" class="su__linkbtn" data-run="' + esc(r.id) + '">Show</button>'
            : '<span class="su__hint">—</span>') + "</td></tr>"
        + '<tr class="su__runrow" data-runrow="' + esc(r.id) + '" data-cbm-norow hidden>'
        + '<td colspan="7"></td></tr>';
    }).join("");
    runsGrid.refresh();
    runsGrid.bar.drawn({ shown: recent.length, total: recent.length });
  }

  function resultBlock(result) {
    if (!result) return "";
    return (result.error ? '<p class="form-error">' + esc(result.error) + "</p>" : "")
      + jobOutput(result);
  }

  var lastPlan = {};
  var jobRuns = {};   // id -> the recent-run row, for the history "Show" toggle

  function toggleRunOutput(runId) {
    var row = document.querySelector('[data-runrow="' + runId + '"]');
    var run = jobRuns[runId];
    if (!row || !run) return;
    if (row.hidden) {
      row.cells[0].innerHTML = resultBlock(run);
      row.hidden = false;
    } else {
      row.hidden = true;
    }
  }

  // A message from a job's button is a pop-up, never text on the page
  // (UI-18): the shared pop-up where the page has it, else the page's own.
  function jobMessage(title, msg, then) {
    if (window.CBMDialog && CBMDialog.message) {
      CBMDialog.message({ title: title, text: msg }).then(function () { if (then) then(); });
      return;
    }
    text($("jobMsgTitle"), title);
    text($("jobMsgText"), msg);
    jobMsgThen = then || null;
    $("jobMsgOverlay").hidden = false;
    $("jobMsgClose").focus();
  }
  var jobMsgThen = null;
  function closeJobMessage() {
    $("jobMsgOverlay").hidden = true;
    var then = jobMsgThen;
    jobMsgThen = null;
    if (then) then();
  }

  async function runJob(key, apply) {
    var out = document.querySelector('[data-output="' + key + '"]');
    var reasonEl = document.querySelector('[data-reason="' + key + '"]');
    var reason = reasonEl ? reasonEl.value : "";
    if (apply && reasonEl && !reason.trim()) {
      jobMessage("The plan was not applied",
        "Applying a change needs a reason, because the reason is recorded with the run. "
        + "Type it in the Reason box above the job's buttons, then press Apply the plan again.",
        function () { reasonEl.focus(); });
      return;
    }
    var before = out.innerHTML;
    out.innerHTML = '<p class="su__hint">Running…</p>';
    try {
      var result = await api("/jobs/" + encodeURIComponent(key) + (apply ? "/apply" : "/dry-run"), {
        method: "POST",
        body: JSON.stringify({ reason: reason, planId: apply ? (lastPlan[key] || "") : "" }),
      });
      if (!apply && result.id) lastPlan[key] = result.id;
      lastResult[key] = result;
      out.innerHTML = resultBlock(result);
      await loadJobs();   // restores the block above from lastResult
    } catch (e) {
      out.innerHTML = before;
      jobMessage(apply ? "The plan was not applied" : "The job did not run", e.message);
    }
  }

  // --- history ---------------------------------------------------------------

  // The server filters, searches and counts, a batch at a time; further
  // changes load as the administrator scrolls (UI-22), so nothing is cut
  // off and the count is of the whole history. Newest first, always.
  var HISTORY_BATCH = 100;
  var historyGrid = null, historyScroll = null, historySeq = 0;
  var historySeen = { loaded: 0, total: 0, all: 0 };

  // Every setting that can be changed here, by its name, for the Setting filter.
  function settingChoices() {
    var page = state.page || {}, seen = {}, out = [];
    function take(r) {
      if (!r || seen[r.key]) return;
      seen[r.key] = true;
      out.push({ value: r.key, label: r.label + " (" + r.key + ")" });
    }
    (page.groups || []).forEach(function (g) { g.settings.forEach(take); });
    (page.areas || []).forEach(function (a) { a.headings.forEach(function (h) { h.settings.forEach(take); }); });
    (page.integrations || []).forEach(function (i) {
      (i.settings || []).forEach(take);
      (i.sections || []).forEach(function (sec) { (sec.settings || []).forEach(take); });
    });
    return out.sort(function (a, b) { return a.label.localeCompare(b.label); });
  }
  var HISTORY_FILTERS = [
    // Setting takes several values while FILTER_SEVERAL is on (#139): the
    // changes to any ticked setting. The server reads `key` once or several times.
    { key: "setting", label: "Setting", kind: "several", was: "one", options: settingChoices, param: "key" },
    { key: "when", label: "When", kind: "steps", dates: true,
      // The instant the step's first day began, in the administrator's own time.
      param: function (value, range) { return { since: new Date(range.from + "T00:00:00").toISOString() }; } },
  ];
  function ensureHistoryGrid() {
    if (historyGrid) return historyGrid;
    historyGrid = window.CBMGrid.enhance($("historyTable"), {
      key: "setup.history", fixedSort: true,
      toolbar: {
        host: $("historyBar"), noun: "change|changes", server: true, filters: HISTORY_FILTERS,
        empty: "No setting has been changed yet.",
        onChange: function () { loadHistory().catch(function () {}); },
      },
    });
    historyScroll = window.CBMGridBar.scrollLoad($("historyTable"), moreHistory);
    return historyGrid;
  }
  function historyPath(offset) {
    // The filters first, then the search, the batch and where it starts, as
    // before #139; several ticked settings repeat `key` once for each.
    var bar = historyGrid.bar;
    return "/history?" + bar.query({ q: bar.view().search, limit: HISTORY_BATCH, offset: offset }).toString();
  }
  function historyRow(h) {
    // The reason says what changed in the reminder rules; the stored value
    // itself reads as code.
    var change = h.key === REMINDER_KEY ? (h.action === "clear" ? "returned to the starting rules" : "changed")
      : h.action === "clear"
      ? "reset (was " + esc(h.oldValue) + ")"
      : esc(h.oldValue == null ? "—" : h.oldValue) + " → " + esc(h.newValue);
    return "<tr><td>" + esc((h.at || "").replace("T", " ").slice(0, 16)) + "</td>"
      + "<td>" + esc(h.key) + "</td><td>" + change + "</td>"
      + "<td>" + esc(h.actor) + "</td><td>" + esc(h.reason) + "</td></tr>";
  }
  function historyDrawn(data) {
    historySeen.total = data.total == null ? historySeen.loaded : data.total;
    historySeen.all = data.allTotal == null ? historySeen.total : data.allTotal;
    historyGrid.refresh();
    historyGrid.bar.drawn({ shown: historySeen.total, total: historySeen.all, tbody: $("historyRows") });
  }

  // From the top: a new visit, a new filter or a new search.
  async function loadHistory() {
    ensureHistoryGrid();
    await historyGrid.bar.ready;
    var seq = ++historySeq, data;
    $("historyError").hidden = true;
    try {
      data = await busyOver($("historyTable"), api(historyPath(0)));
    } catch (e) {
      if (seq !== historySeq) return;
      text($("historyError"), "The history could not be read: " + e.message);
      $("historyError").hidden = false;
      return;
    }
    if (seq !== historySeq) return;          // a newer read is on its way
    $("historyRows").innerHTML = data.history.map(historyRow).join("");
    historySeen.loaded = data.history.length;
    historyDrawn(data);
    historyScroll.reset();
  }

  // The next batch, as the administrator nears the end of the list.
  async function moreHistory() {
    if (historySeen.loaded >= historySeen.total) return false;
    var seq = historySeq;
    var data = await api(historyPath(historySeen.loaded));
    if (seq !== historySeq) return false;
    $("historyRows").insertAdjacentHTML("beforeend", data.history.map(historyRow).join(""));
    historySeen.loaded += data.history.length;
    historyDrawn(data);
    return data.history.length > 0 && historySeen.loaded < historySeen.total;
  }

  // --- tabs + boot -----------------------------------------------------------

  function selectTab(name) {
    if (name === "integrations" && !(state.page && state.page.integrationsTab)) name = "settings";
    state.tab = name;
    ["settings", "integrations", "reminders", "readiness", "diff", "jobs", "history"].forEach(function (t) {
      $("tab-" + t).hidden = t !== name;
    });
    Array.prototype.forEach.call(document.querySelectorAll(".su__tab"), function (b) {
      b.classList.toggle("is-active", b.dataset.tab === name);
    });
    if (name === "readiness") loadReadiness().catch(function (e) {
      $("readinessRows").innerHTML = '<p class="form-error">' + esc(e.message) + "</p>";
    });
    if (name === "jobs") loadJobs().catch(function (e) {
      $("jobRows").innerHTML = '<p class="form-error">' + esc(e.message) + "</p>";
    });
    if (name === "history") loadHistory().catch(function () {});
    if (name === "diff") ensureDiffGrid();
    if (name === "reminders") window.SetupReminders.open(api);
    if (name === "integrations") {
      renderIntegrations();
      history.replaceState(null, "", window.location.pathname + "#integrations/" + (state.subtab || ""));
    } else if (window.location.hash.indexOf("#integrations") === 0) {
      history.replaceState(null, "", window.location.pathname + (name === "settings" ? "" : "#" + name));
    }
  }

  /* ---------- Website images (prds/chapter-website-plan.md, decision 4.3) ----------
   * The logo and header graphic the chapter website shows. Each has an Upload
   * and a Remove button, never disabled: a click with nothing to act on says
   * why. The preview is admin-only and works before the website is connected. */
  var websiteImages = null;
  var websiteImagesNote = {};

  function imageCard(img) {
    var note = websiteImagesNote[img.name];
    var preview = img.set
      ? '<img class="su__imgpreview" alt="' + esc(img.label) + '" src="' + API + "/website/images/"
        + encodeURIComponent(img.name) + "?v=" + esc((img.sha256 || "").slice(0, 12)) + '">'
      : '<div class="su__imgempty">No image uploaded</div>';
    var facts = img.set
      ? esc(img.contentType) + " \u00b7 " + Math.ceil((img.size || 0) / 1024) + " KB"
        + (img.updatedBy ? " \u00b7 by " + esc(img.updatedBy) : "")
      : "PNG, JPEG or WebP, up to 2 MB.";
    return '<div class="su__imgcard">'
      + '<div class="su__imgname">' + esc(img.label) + "</div>" + preview
      + '<div class="su__hint">' + facts + "</div>"
      + '<div class="su__imgactions">'
      + '<button type="button" class="cbm-button cbm-button--secondary" data-img-upload="' + esc(img.name) + '">Upload\u2026</button> '
      + '<button type="button" class="cbm-button cbm-button--secondary" data-img-remove="' + esc(img.name) + '">Remove</button>'
      + "</div>"
      + (note ? '<p class="' + (note.error ? "form-error" : "su__hint") + '">' + esc(note.text) + "</p>" : "")
      + '<input type="file" accept="image/png,image/jpeg,image/webp" hidden data-img-file="' + esc(img.name) + '">'
      + "</div>";
  }

  function renderWebsiteImages() {
    var box = $("websiteImages");
    if (!box) return;
    if (!websiteImages) { box.innerHTML = '<p class="su__hint">Loading the website images\u2026</p>'; return; }
    if (websiteImagesNote._all) {
      box.innerHTML = '<p class="form-error">The website images could not be read: ' + esc(websiteImagesNote._all.text) + "</p>";
      return;
    }
    if (!websiteImages.available) {
      box.innerHTML = '<p class="su__note">Website images need a database, and this deployment has none.</p>';
      return;
    }
    box.innerHTML = '<h3 class="su__h3">Website images</h3>'
      + '<p class="su__note">The logo appears beside the website\u2019s name; the header graphic '
      + "under its header \u2014 tall on the home page, a narrow strip on other pages.</p>"
      + '<div class="su__imggrid">' + websiteImages.images.map(imageCard).join("") + "</div>";
  }

  async function loadWebsiteImages() {
    try {
      websiteImages = await api("/website/images");
      delete websiteImagesNote._all;
    } catch (e) {
      websiteImages = { available: true, images: [] };
      websiteImagesNote._all = { error: true, text: e.message };
    }
    renderWebsiteImages();
  }

  function findImage(name) {
    return ((websiteImages && websiteImages.images) || []).filter(function (i) { return i.name === name; })[0];
  }

  function uploadImage(input) {
    var name = input.dataset.imgFile;
    var file = input.files && input.files[0];
    if (!file) return;
    if (file.size > 2 * 1024 * 1024) {
      websiteImagesNote[name] = { error: true, text: "That file is larger than 2 MB. Save it smaller and try again." };
      renderWebsiteImages();
      return;
    }
    var reader = new FileReader();
    reader.onload = async function () {
      try {
        websiteImages = await api("/website/images/" + encodeURIComponent(name), {
          method: "PUT", body: JSON.stringify({ data: reader.result }),
        });
        websiteImagesNote[name] = { error: false, text: "Uploaded. The website shows it within a few minutes." };
      } catch (e) {
        websiteImagesNote[name] = { error: true, text: e.message };
      }
      renderWebsiteImages();
    };
    reader.readAsDataURL(file);
  }

  async function removeImage(name) {
    var img = findImage(name);
    if (!img || !img.set) {
      websiteImagesNote[name] = { error: true, text: "There is no image to remove." };
      renderWebsiteImages();
      return;
    }
    if (!(await askFirst("Remove this website image? The website shows no image in its place until you upload one.", "Remove image"))) return;
    try {
      websiteImages = await api("/website/images/" + encodeURIComponent(name), { method: "DELETE" });
      websiteImagesNote[name] = { error: false, text: "Removed." };
    } catch (e) {
      websiteImagesNote[name] = { error: true, text: e.message };
    }
    renderWebsiteImages();
  }

  async function boot() {
    try {
      var page = await busyOver($("bodyView").hidden ? null : $("bodyView"), api("/settings"));
      state.page = page;
    } catch (e) {
      showMessage(e.message);
      return;
    }
    $("bodyView").hidden = false;
    $("msgView").hidden = true;
    $("breakGlass").hidden = !state.page.breakGlass;
    // "Signed in as": the name was never filled before v0.366.2. The corner
    // stays visible on every view, so Sign out is always offered.
    text($("whoName"), (state.page.user && state.page.user.name) || "an administrator");
    text($("pageSubtitle"),
      "This deployment: " + state.page.environment
      + (state.page.writable ? "" : " · read-only (no database attached)"));
    renderAll();
    loadWebsiteImages();
    var hash = window.location.hash || "";
    if (announceMailingOutcome() || hash === "#readiness") selectTab("readiness");
    else if (hash === "#reminders") selectTab("reminders");
    else if (hash.indexOf("#integrations") === 0 && state.page.integrationsTab) {
      // A deep link to one integration: /setup/#integrations/zoom
      var sub = hash.split("/")[1] || "";
      if (findIntegration(sub)) state.subtab = sub;
      selectTab("integrations");
      // The nightly alert's link, /setup/#integrations/zoom/wizard: the
      // status screen, whose button reads Fix after a failure. Nothing
      // changes until a button is clicked.
      if (hash.split("/")[2] === "wizard") {
        var card = document.querySelector(".su__card");
        if (card) card.scrollIntoView({ block: "start" });
      }
      // Back from Constant Contact's Connect: reopen the setup on that step.
      var back = findIntegration(state.subtab);
      if (back && back.wizard && back.wizard.inProgress && back.wizard.screen && back.wizard.screen.kind === "connect") {
        openDialog(back.key, "continue");
      }
    }
  }

  document.addEventListener("click", function (ev) {
    var t = ev.target;
    // The status screen: its button, Other Actions and the setup dialog. These
    // carry markup inside them, so the click is matched on the button itself.
    var hit = t.closest ? t.closest("[data-ia],[data-menu],[data-wizclose],[data-subtab]") : null;
    if (hit && hit.dataset.ia) { integrationAction(hit.dataset.ia); return; }
    if (hit && hit.dataset.menu) {
      var menu = hit.parentNode.querySelector(".su__menu");
      var opening = menu.hidden;
      closeMenus();
      menu.hidden = !opening;
      hit.setAttribute("aria-expanded", String(opening));
      if (opening) menu.querySelector("button").focus();
      return;
    }
    if (hit && hit.dataset.wizclose) { closeDialog(); return; }
    if (t.dataset && t.dataset.wizreveal) {
      var box = $("wizValue");
      if (box) {
        var showing = box.type === "password";
        box.type = showing ? "text" : "password";
        t.textContent = showing ? "Hide" : "View";
        t.setAttribute("aria-pressed", String(showing));
      }
      return;
    }
    if (hit && hit.dataset.subtab) { ev.preventDefault(); closeMenus(); selectSubtab(hit.dataset.subtab); return; }
    var areaBtn = t.closest ? t.closest("[data-area]") : null;
    if (areaBtn) { selectArea(areaBtn.dataset.area); return; }
    if (!(t.closest && t.closest(".su__menuwrap"))) closeMenus();
    if (t.id === "wizOverlay") { closeDialog(); return; }
    // The search marks the words it found inside a setting's name, so the
    // click may land on the mark: match the button, not the element clicked.
    var editBtn = t.closest ? t.closest("[data-edit]") : null;
    if (editBtn) { openEditor(editBtn.dataset.edit); return; }
    if (t.dataset && t.dataset.test) { runTest(t.dataset.test, t); return; }
    if (t.dataset && t.dataset.wiz) { wizardAction(t.dataset.wiz); return; }
    if (t.dataset && t.dataset.goto) { ev.preventDefault(); gotoSetting(t.dataset.goto); return; }
    if (t.dataset && t.dataset.confirm) { confirmSetting(t.dataset.confirm); return; }
    if (t.dataset && t.dataset.dry) { runJob(t.dataset.dry, false); return; }
    if (t.dataset && t.dataset.apply) { runJob(t.dataset.apply, true); return; }
    if (t.dataset && t.dataset.run) { toggleRunOutput(t.dataset.run); return; }
    if (t.dataset && t.dataset.copy) { copyText(t.dataset.copy, t); return; }
    if (t.dataset && t.dataset.mailingDisconnect) { disconnectMailing(t); return; }
    if (t.dataset && t.dataset.fix) { runFix(t); return; }
    if (t.dataset && t.dataset.centralCheck) { centralCheck(t); return; }
    if (t.dataset && t.dataset.mailingConnect) { connectMailing(ev); return; }
    if (t.dataset && t.dataset.imgUpload) {
      var input = document.querySelector('input[data-img-file="' + t.dataset.imgUpload + '"]');
      if (input) { input.value = ""; input.click(); }
      return;
    }
    if (t.dataset && t.dataset.imgRemove) { removeImage(t.dataset.imgRemove); return; }
    if (t.classList && t.classList.contains("su__tab")) { selectTab(t.dataset.tab); return; }
  });

  document.addEventListener("DOMContentLoaded", function () {
    document.addEventListener("change", function (ev) {
      if (ev.target && ev.target.dataset && ev.target.dataset.imgFile) uploadImage(ev.target);
    });
    // Remember which Google sections were folded, so a save's re-render keeps them.
    document.addEventListener("toggle", function (ev) {
      var d = ev.target;
      if (d && d.dataset && d.dataset.section) state.closed[d.dataset.section] = !d.open;
      if (d && d.dataset && d.dataset.open) setOpen(d.dataset.open, d.open);
    }, true);
    // Escape closes an open Other Actions menu, else the setup dialog (its
    // place is kept: closing never undoes a step).
    document.addEventListener("keydown", function (ev) {
      if (ev.key !== "Escape") return;
      var open = document.querySelector(".su__menu:not([hidden])");
      if (open) { closeMenus(); var b = open.parentNode.querySelector("[data-menu]"); if (b) b.focus(); return; }
      if (!$("jobMsgOverlay").hidden) { closeJobMessage(); return; }
      if (state.dialog) closeDialog();
    });
    $("jobMsgClose").addEventListener("click", closeJobMessage);
    $("reloadBtn").addEventListener("click", boot);
    $("editCancel").addEventListener("click", closeEditor);
    $("editSave").addEventListener("click", saveEdit);
    $("editReset").addEventListener("click", resetEdit);
    $("editTemporary").addEventListener("change", function () {
      $("editReviewAt").disabled = !this.checked;
    });
    $("diffBtn").addEventListener("click", function () {
      loadDiff().catch(function (e) {
        diffData = null;
        DIFF_BAR.empty = "The other environment could not be read: " + e.message;
        text($("diffStat"), "");
        renderDiff();
      });
    });
    $("logoutBtn").addEventListener("click", function () {
      fetch("/api/portal/logout", { method: "POST", credentials: "same-origin" })
        .finally(function () { window.location.href = "/"; });
    });
    boot();
  });
})();
