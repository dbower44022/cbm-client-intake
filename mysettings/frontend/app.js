/* My settings (prds/member-settings-plan.md, rulings MS1 to MS7). Phase 1:
 * text size, notifications (the Chapter News digest and the training
 * reminders the member turned off), resetting the home page, My access, and
 * the link to the CRM's own preferences.
 *
 * Every save goes to the endpoint that owns the setting, never a copy:
 *   text size     CBMTextSize.set            (/api/portal/preferences/ui.textSize)
 *   digest        /api/portal/preferences/news.digest   {weekly: false} = off
 *   home page     /api/portal/preferences/home.sections {collapsed: [], hidden: []}
 *                 (which panels show, one tick each, and Reset my home page)
 *   reminders     /api/courses/mine, then POST /api/courses/{id}/remind
 *   password      PUT /mysettings/api/password (phase 2, MS5), or
 *                 POST /mysettings/api/password/reset-link
 * A password never stays in the page after a change, and is never logged.
 *   my details    a link to My Profile, the one place a member's name,
 *                 phone and photo are edited (prds/my-profile-plan.md, MP4)
 * Buttons are never disabled; a failure is said in words beside the control.
 */
(function () {
  "use strict";
  var API = "/mysettings/api";
  var PREFS = "/api/portal/preferences/";

  function $(id) { return document.getElementById(id); }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function request(url, opts) {
    opts = opts || {};
    opts.credentials = "same-origin";
    if (opts.body !== undefined) {
      opts.headers = { "Content-Type": "application/json" };
      opts.body = JSON.stringify(opts.body);
    }
    return fetch(url, opts).then(function (resp) {
      return resp.json().catch(function () { return null; }).then(function (data) {
        if (!resp.ok) {
          var err = new Error((data && typeof data.detail === "string" && data.detail) ||
                              ("the server answered " + resp.status));
          err.status = resp.status;
          throw err;
        }
        return data;
      });
    });
  }

  function say(node, text, bad) {
    node.textContent = text || "";
    node.classList.toggle("ms__note--bad", !!bad);
  }

  function showLogin() { location.href = "/?next=" + encodeURIComponent("/mysettings/"); }

  function showMessage(text) {
    $("mainView").hidden = true;
    $("msgText").textContent = text;
    $("msgView").hidden = false;
  }

  // --- date format (UI-32, with UI_HELP on) -------------------------------------
  // The member's choice, kept as the preference ui.dateFormat; CBMFormat
  // (format.js, with UI_GRIDS on) reads it on every page.
  function drawDateFormat() {
    if (!document.body.classList.contains("cbm-ui-help")) return;
    var box = $("dateFormats");
    $("datePanel").hidden = false;
    var choices = [["short", "Dec 9, 2026"], ["numeric", "12/09/2026"], ["iso", "2026-12-09"]];
    var buttons = [], now = "short";
    function mark() {
      buttons.forEach(function (b) {
        var on = b.getAttribute("data-fmt") === now;
        b.classList.toggle("is-on", on);
        b.setAttribute("aria-checked", on ? "true" : "false");
      });
    }
    choices.forEach(function (c) {
      var b = el("button", "ms__choice", c[1]);
      b.type = "button";
      b.setAttribute("role", "radio");
      b.setAttribute("data-fmt", c[0]);
      b.addEventListener("click", function () {
        var done = window.CBMBusy ? CBMBusy.start(b) : function () {};
        fetch("/api/portal/preferences/ui.dateFormat", { method: "PUT", credentials: "same-origin",
          headers: { "Content-Type": "application/json" }, body: JSON.stringify({ value: c[0] }) })
          .then(function (r) {
            if (!r.ok) throw new Error("the server answered " + r.status);
            now = c[0];
            if (window.CBMFormat) window.CBMFormat.setChoice(c[0]);
            say($("dateMsg"), "Your date format is saved: dates now read like " + c[1] + ".");
          })
          .catch(function (e) { say($("dateMsg"), "Your date format was not saved: " + e.message + ".", true); })
          .then(function () { done(); mark(); });
      });
      buttons.push(b);
      box.appendChild(b);
    });
    fetch("/api/portal/preferences/ui.dateFormat", { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d && d.value) now = d.value; mark(); })
      .catch(function () { mark(); });
  }

  // --- text size --------------------------------------------------------------
  function drawTextSize() {
    var ts = window.CBMTextSize, box = $("textSizes");
    if (!ts) { box.appendChild(el("p", "ms__muted", "Text size could not be loaded on this page.")); return; }
    var buttons = [];
    function mark() {
      var now = ts.get();
      buttons.forEach(function (b) {
        var on = b.getAttribute("data-size") === now;
        b.classList.toggle("is-on", on);
        b.setAttribute("aria-checked", on ? "true" : "false");
      });
    }
    ts.sizes.forEach(function (o) {
      var b = el("button", "ms__choice", o.label);
      b.type = "button";
      b.setAttribute("role", "radio");
      b.setAttribute("data-size", o.key);
      b.addEventListener("click", function () {
        say($("textMsg"), "");
        var done = window.CBMBusy ? CBMBusy.start(b) : function () {};
        ts.set(o.key).then(function () {
          say($("textMsg"), "Saved. Every page you open now uses " + o.label + " text.");
        }, function (e) {
          say($("textMsg"), "Your text size applies on this screen but was not saved: " + e.message + ".", true);
        }).then(function () { done(); mark(); });
        mark();
      });
      buttons.push(b);
      box.appendChild(b);
    });
    mark();
    // The saved choice may arrive after the page is drawn (textsize.js reads
    // it once on load); keep the buttons in step with what the page shows.
    if (window.MutationObserver) {
      new MutationObserver(mark).observe(document.documentElement,
                                         { attributes: true, attributeFilter: ["data-text-size"] });
    }
  }

  // --- password (phase 2, MS5) --------------------------------------------------
  function drawPassword(user) {
    $("pwUser").value = user.userName || "";
    var rules = $("pwRules");
    request(API + "/password/rules").then(function (d) {
      rules.textContent = (d && d.known)
        ? (d.rules.length ? "The CRM asks for " + d.rules.join(", ") + "."
                          : "The CRM sets no rules for passwords beyond not being empty.")
        : "The CRM's password rules could not be read; it will say if the new password breaks one.";
    }).catch(function () {
      rules.textContent = "The CRM's password rules could not be read; it will say if the new password breaks one.";
    });
    $("pwShow").addEventListener("change", function () {
      var kind = $("pwShow").checked ? "text" : "password";
      ["pwCurrent", "pwNew", "pwAgain"].forEach(function (id) { $(id).type = kind; });
    });
    $("pwForm").addEventListener("submit", function (ev) {
      ev.preventDefault();
      var msg = $("pwMsg"), cur = $("pwCurrent"), nw = $("pwNew"), again = $("pwAgain");
      say(msg, "");
      if (!cur.value) { say(msg, "Type your current password.", true); cur.focus(); return; }
      if (!nw.value) { say(msg, "Type a new password.", true); nw.focus(); return; }
      if (nw.value !== again.value) {
        say(msg, "The two new passwords are not the same. Type the new one again in both boxes.", true);
        again.focus(); return;
      }
      var done = window.CBMBusy ? CBMBusy.start($("pwSave")) : function () {};
      request(API + "/password", { method: "PUT",
                                   body: { currentPassword: cur.value, newPassword: nw.value } })
        .then(function (d) {
          cur.value = ""; nw.value = ""; again.value = "";
          say(msg, d.message);
        }, function (e) {
          if (e.status === 401) { showLogin(); return; }
          say(msg, e.message, true);
        }).then(done);
    });
    $("pwLink").addEventListener("click", function () {
      var btn = $("pwLink"), msg = $("pwLinkMsg");
      var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
      say(msg, "");
      request(API + "/password/reset-link", { method: "POST", body: {} })
        .then(function (d) { say(msg, d.message); }, function (e) {
          if (e.status === 401) { showLogin(); return; }
          say(msg, e.message, true);
        }).then(done);
    });
  }

  // --- notifications ----------------------------------------------------------
  function drawDigest(body) {
    body.appendChild(el("h3", "ms__h3", "Chapter News"));
    var lab = el("label", "ms__check");
    var cb = el("input"); cb.type = "checkbox"; cb.checked = true;
    lab.appendChild(cb);
    lab.appendChild(document.createTextNode("Email me a weekly digest of unread news"));
    body.appendChild(lab);
    var msg = el("p", "ms__note"); msg.setAttribute("role", "status");
    body.appendChild(msg);
    request(PREFS + "news.digest").then(function (d) {
      cb.checked = !(d && d.value && d.value.weekly === false);
    }).catch(function () { /* unticked only when the member said so: the default stands */ });
    cb.addEventListener("change", function () {
      var want = cb.checked;
      say(msg, "");
      request(PREFS + "news.digest", { method: "PUT", body: { value: { weekly: want } } })
        .then(function () {
          say(msg, want ? "Saved. The weekly digest will be emailed to you."
                        : "Saved. The weekly digest will not be emailed to you.");
        }, function (e) {
          cb.checked = !want;
          say(msg, "Your digest choice was not saved: " + e.message + ".", true);
        });
    });
  }

  function drawReminders(body) {
    body.appendChild(el("h3", "ms__h3", "Training reminders you turned off"));
    var holder = el("div");
    body.appendChild(holder);
    var read = request("/api/courses/mine").then(function (d) {
      var off = ((d && d.courses) || []).filter(function (c) { return c.dismissed; });
      if (!off.length) {
        holder.appendChild(el("p", "ms__muted",
          "None. When you press Don't remind me again on a course, it is listed here so you can undo it."));
        return;
      }
      var list = el("ul", "ms__rows");
      off.forEach(function (c) {
        var li = el("li");
        var name = el("a", null, c.title);
        name.href = c.url;
        li.appendChild(name);
        var right = el("span");
        var btn = el("button", "cbm-button cbm-button--secondary ms__sm", "Remind me again");
        btn.type = "button";
        var msg = el("span", "ms__note"); msg.setAttribute("role", "status");
        btn.addEventListener("click", function () {
          var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
          say(msg, "");
          request("/api/courses/" + encodeURIComponent(c.id) + "/remind", { method: "POST", body: {} })
            .then(function () {
              li.replaceChildren(el("span", null, c.title + " — you will be reminded again."));
            }, function (e) {
              say(msg, " Not changed: " + e.message + ".", true);
            }).then(done);
        });
        right.appendChild(btn);
        right.appendChild(msg);
        li.appendChild(right);
        list.appendChild(li);
      });
      holder.appendChild(list);
    }).catch(function (e) {
      holder.appendChild(el("p", "ms__note ms__note--bad",
        "Your training reminders could not be read: " + e.message + ". Reload the page to try again."));
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(holder, read);
  }

  function drawNotifications(sections) {
    var body = $("notifyBody");
    if (sections.newsDigest) drawDigest(body);
    if (sections.trainingReminders) drawReminders(body);
    if (!sections.newsDigest && !sections.trainingReminders) {
      body.appendChild(el("p", "ms__muted",
        "Nothing here sends you notifications yet on this system."));
    }
  }

  // --- home page --------------------------------------------------------------
  // Which panels the home page shows (Doug, 12-13-26): one tick per panel
  // this member has, saved in the home page's own preference, home.sections
  // {collapsed, hidden}, through the endpoint that owns it. The server names
  // the panels the member is entitled to, by key; their titles are the home
  // page's own list (CBMHome.panels). Chapter News, My Analytics and Chapter
  // Analytics also stay off the home page where they have nothing to show,
  // so this asks what the home page asks before listing them.
  function homeChoice(v) {
    function strings(a) { return Array.isArray(a) ? a.filter(function (k) { return typeof k === "string"; }) : []; }
    return { collapsed: strings(v && v.collapsed), hidden: strings(v && v.hidden) };
  }
  function explain(title, text) {
    if (window.CBMDialog && CBMDialog.message) CBMDialog.message({ title: title, text: text });
    else say($("homePanelsMsg"), text, true);
  }
  function drawHomePanels(keys) {
    var box = $("homePanels"), msg = $("homePanelsMsg");
    var has = {}, absent = {}, newsWaits = false, boxes = {};
    keys.forEach(function (k) { has[k] = true; });
    // In the home page's order, each under the home page's title.
    var panels = (window.CBMHome && CBMHome.panels ? CBMHome.panels() : [])
      .filter(function (p) { return has[p.key]; });
    var checks = [];
    if (has.news) checks.push(request("/api/portal/home/news").then(function (d) {
      if (!d || !d.available) absent.news = true;
      newsWaits = !!(d && d.blocksHiding);
    }, function () { /* the home page shows the panel with a line saying so */ }));
    // My Analytics is a member's only when they have figures of their own;
    // a read that failed keeps the panel, as the home page does.
    if (has.mine) checks.push(request("/api/portal/home/mine").then(function (d) {
      if (!d || (!d.available && d.reason !== "error") || (d.available && !(d.panels || []).length)) absent.mine = true;
    }, function () { /* the home page shows the panel with a line saying so */ }));
    if (has.analytics) checks.push(request("/analytics/api/portal").then(function (d) {
      if (!d || !d.available || !(d.panels || []).length) absent.analytics = true;
    }, function () { absent.analytics = true; }));
    var read = Promise.all(checks).then(function () { return request(PREFS + "home.sections"); })
      .then(function (d) {
        var hidden = homeChoice(d && d.value).hidden;
        box.replaceChildren();
        panels.filter(function (p) { return !absent[p.key]; }).forEach(function (p) {
          var li = el("li"), lab = el("label", "ms__check");
          var cb = el("input"); cb.type = "checkbox";
          cb.checked = hidden.indexOf(p.key) < 0;
          boxes[p.key] = cb;
          lab.appendChild(cb);
          lab.appendChild(document.createTextNode(p.title));
          li.appendChild(lab);
          box.appendChild(li);
          cb.addEventListener("change", function () {
            var shown = cb.checked;
            say(msg, "");
            // The box stays live (never disabled); it says why not.
            if (!shown && p.key === "news" && newsWaits) {
              cb.checked = true;
              explain(p.title + " stays on the page",
                p.title + " can't be hidden while an item asks you to confirm you have read it.");
              return;
            }
            // Read the choice again first, so a panel collapsed on the home
            // page since this page opened stays collapsed.
            request(PREFS + "home.sections").then(function (now) {
              var v = homeChoice(now && now.value);
              v.hidden = v.hidden.filter(function (k) { return k !== p.key; });
              if (!shown) v.hidden.push(p.key);
              return request(PREFS + "home.sections", { method: "PUT", body: { value: v } });
            }).then(function () {
              say(msg, "Saved. " + p.title + (shown ? " is shown on your home page." : " is hidden on your home page."));
            }, function (e) {
              cb.checked = !shown;
              say(msg, "Your choice was not saved: " + e.message + ".", true);
            });
          });
        });
      }).catch(function (e) {
        say(msg, "Your home page panels could not be read: " + e.message + ". Reload the page to try again.", true);
      });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(box, read);
    return boxes;
  }

  function wireHomeReset(boxes) {
    var btn = $("resetHomeBtn");
    btn.addEventListener("click", function () {
      var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
      say($("homeMsg"), "");
      say($("homePanelsMsg"), "");
      request(PREFS + "home.sections", { method: "PUT", body: { value: { collapsed: [], hidden: [] } } })
        .then(function () {
          Object.keys(boxes).forEach(function (k) { boxes[k].checked = true; });
          say($("homeMsg"), "Done. Every panel of your home page is shown and open again.");
        }, function (e) {
          say($("homeMsg"), "Your home page was not reset: " + e.message + ".", true);
        }).then(done);
    });
  }

  // --- my access ---------------------------------------------------------------
  function chips(items, empty) {
    if (!items.length) return el("p", "ms__muted", empty);
    var ul = el("ul", "ms__chips");
    items.forEach(function (t) { ul.appendChild(el("li", "ms__chip", t)); });
    return ul;
  }

  function drawAccess(data) {
    var body = $("accessBody"), a = data.access;
    if (data.user.isAdmin) {
      body.appendChild(el("p", "ms__lead",
        "You are a CRM administrator, so every application is open to you whatever your teams."));
    } else {
      body.appendChild(el("p", "ms__lead",
        "Your teams decide which applications you can open. If one you need is missing, ask an administrator to add you to its team."));
    }
    var grid = el("div", "ms__access");
    var left = el("div"), right = el("div");
    left.appendChild(el("h3", "ms__h3", "Your teams"));
    left.appendChild(chips(a.teams, "You are not in any team."));
    right.appendChild(el("h3", "ms__h3", "Applications open to you"));
    if (!a.apps.length) {
      right.appendChild(el("p", "ms__muted", "No applications are open to you yet."));
    } else {
      var ul = el("ul", "ms__chips");
      a.apps.forEach(function (app) {
        var li = el("li", "ms__chip");
        var link = el("a", null, app.title);
        link.href = app.url;
        if (app.target) link.target = app.target;
        li.appendChild(link);
        ul.appendChild(li);
      });
      right.appendChild(ul);
    }
    if (a.directories.length) {
      right.appendChild(el("h3", "ms__h3", "Directories open to you"));
      right.appendChild(chips(a.directories, ""));
    }
    grid.appendChild(left);
    grid.appendChild(right);
    body.appendChild(grid);
  }

  // --- start -------------------------------------------------------------------
  function start() {
    $("logoutBtn").addEventListener("click", function () {
      request("/api/portal/logout", { method: "POST", body: {} })
        .catch(function () { /* signed out either way below */ })
        .then(function () { location.href = "/"; });
    });
    request(API + "/me").then(function (data) {
      $("whoName").textContent = data.user.name || data.user.userName || "";
      $("mainView").hidden = false;
      if (!data.sections.preferencesSaved) {
        say($("textMsg"), "This system has no database, so your choices apply in this browser only.", true);
      }
      drawTextSize();
    drawDateFormat();
      drawPassword(data.user);
      drawNotifications(data.sections);
      if (data.sections.homePage) {
        $("homePanel").hidden = false;
        wireHomeReset(drawHomePanels(data.homePanels || []));
      }
      drawAccess(data);
    }).catch(function (err) {
      if (err.status === 401) { showLogin(); return; }
      if (err.status === 404) { showMessage("My settings is not switched on for this system."); return; }
      showMessage("My settings could not be loaded: " + err.message + ". Reload the page to try again.");
    });
  }

  start();
})();
