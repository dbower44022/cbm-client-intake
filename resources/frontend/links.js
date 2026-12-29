/* A client's link to the resources, and what someone opened (#158,
 * prds/158-resources-design-plan.md, task 8; RS13, RS14, RS19, RS21).
 *
 * Two hosts. Client Management's Resources tab (a mentor):
 *   CBMResourceLinks.mount(hostEl, {
 *     key: "mentorsessions.resources",       // the grid's memory
 *     load: function () { … },               // -> {links, opened, graceDays}
 *     preview: function (contactId) { … },   // -> the pop-up's payload; makes nothing
 *     send: function (body) { … }, off: function (linkId) { … },
 *     onError: function (e) { return true if handled; },
 *   });
 * Mentor Administration's Resources tab (staff), the list alone:
 *   CBMResourceLinks.opened(hostEl, { key, load, empty: function (d) { … }, onError });
 *
 * The link's address never reaches these pages: it is only in the email. */
(function () {
  "use strict";
  if (window.CBMResourceLinks) return;
  var DID = { view: "Opened its page", download: "Downloaded the file", play: "Played the video" };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function button(label, run, main) {
    var b = el("button", "cbm-button" + (main ? "" : " cbm-button--secondary"), label);
    b.type = "button";
    b.addEventListener("click", function () { run(b); });
    return b;
  }
  function day(v) {
    if (!v) return "";
    // A date alone is that day everywhere, never the evening before it.
    var d = new Date(/^\d{4}-\d\d-\d\d$/.test(v) ? v + "T12:00:00" : v);
    if (isNaN(d)) return "";
    return window.CBMFormat && CBMFormat.date ? CBMFormat.date(d)
      : d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  }
  function time(v) {
    var d = new Date(v);
    return isNaN(d) ? "" : day(v) + ", " + d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
  }
  function days(n) { return n === 1 ? "1 day" : n + " days"; }

  // The one shared pop-up (UI-18), fetched where the page has not loaded it.
  var asked = null;
  function dialog() {
    if (window.CBMDialog) return Promise.resolve(CBMDialog);
    return asked || (asked = new Promise(function (yes, no) {
      var css = el("link"), js = el("script");
      css.rel = "stylesheet"; css.href = "/shared/dialog.css"; js.src = "/shared/dialog.js";
      js.onload = function () { yes(window.CBMDialog); };
      js.onerror = function () { asked = null; no(new Error("The window could not be opened. Try again.")); };
      document.head.appendChild(css); document.head.appendChild(js);
    }));
  }
  function tell(title, text) { return dialog().then(function (D) { D.message({ title: title, text: text }); }); }
  function wait(host, promise) { return window.CBMBusy && CBMBusy.loading ? CBMBusy.loading(host, promise) : promise; }

  // --- what was opened: one grid under the shared toolbar (UI-31) ---------------------------
  function openedGrid(host, o, rows, empty) {
    var cols = [["when", "When", "date"], ["title", "Resource", "name"], ["did", "What they did", "name"], ["version", "Version", "code"]];
    if (o.who) cols.splice(1, 0, ["who", "Who", "name"]);
    var barHost = el("div"), wrap = el("div", "rl__gridwrap"), table = el("table", "rl__grid"), head = el("tr"), body = el("tbody");
    cols.forEach(function (c) {
      var th = el("th", null, c[1]);
      th.scope = "col"; th.dataset.col = c[0]; th.dataset.kind = c[2]; head.appendChild(th);
    });
    table.appendChild(el("thead")).appendChild(head); table.appendChild(body); wrap.appendChild(table);
    host.appendChild(barHost); host.appendChild(wrap);
    var grid = CBMGrid.enhance(table, { key: o.key, fit: true, widths: { when: 190 }, toolbar: {
      host: barHost, noun: "time|times", empty: empty, onChange: function () { draw(); } } });
    function draw() {
      body.textContent = "";
      rows.forEach(function (r) {
        var tr = el("tr");
        cols.forEach(function (c) {
          var v = { when: time(r.at), who: r.who, title: r.title || "A resource that is gone", did: DID[r.action] || r.action,
                    version: r.version == null ? "" : String(r.version) }[c[0]];
          var td = el("td", null, v);
          if (c[0] === "when") td.dataset.sort = r.at;
          tr.appendChild(td);
        });
        body.appendChild(tr);
      });
      grid.refresh();
      grid.bar.drawn({ shown: grid.bar.prune(body), total: rows.length, tbody: body });
    }
    draw();
  }

  function failed(host, o, e, again) {
    if (o.onError && o.onError(e)) return;
    host.textContent = "";
    host.appendChild(el("p", "rl__none", e.message || "This could not load."));
    host.appendChild(button("Try again", again));
  }

  function opened(host, o) {
    var turn = host._rl = {};
    host.classList.add("rl");
    wait(host, o.load()).then(function (d) {
      if (!d || host._rl !== turn) return;
      host.textContent = "";
      openedGrid(host, o, d.opened, o.empty(d));
    }).catch(function (e) { if (host._rl === turn) failed(host, o, e, function () { opened(host, o); }); });
  }

  // --- the links -------------------------------------------------------------------------------
  var STATE = { on: ["On", "green"], off: ["Switched off", "grey"], replaced: ["Replaced", "grey"], expired: ["Ended", "amber"] };
  function facts(x, grace) {
    var out = ["Sent " + day(x.sentAt) + " by " + x.sentBy + "."];
    if (x.state === "on") {
      out.push(x.lastOpenedAt ? "The client last opened it " + time(x.lastOpenedAt) + "." : "The client has not opened it yet.");
      out.push(x.until ? "The engagement is closed, so it works until " + day(x.until) + "."
        : "It works while the engagement is open, and for " + days(grace) + " after it closes.");
    } else if (x.state === "expired") out.push("The engagement is closed, and the link worked until " + day(x.until) + ".");
    else if (x.state === "replaced") out.push("It stopped " + day(x.offAt) + ", when a newer link was sent.");
    else out.push("Switched off " + day(x.offAt) + " by " + x.offBy + ".");
    return out.join(" ");
  }

  function mount(host, o) {
    var turn = host._rl = {};
    host.classList.add("rl");
    function again() { mount(host, o); }
    wait(host, o.load()).then(function (d) {
      if (host._rl !== turn) return;
      host.textContent = "";
      var top = el("div", "rl__head");
      top.appendChild(el("h3", null, "The client's link"));
      top.appendChild(button("Send resources link", function () { sendDialog(o, again); }, true));
      host.appendChild(top);
      if (d.links.length) {
        var ul = el("ul", "rl__links");
        d.links.forEach(function (x) {
          var li = el("li", "rl__link" + (x.state === "on" ? " is-on" : "")), text = el("div", "rl__text"), first = el("p");
          first.appendChild(el("span", "rl__word rl__word--" + STATE[x.state][1], STATE[x.state][0]));
          first.appendChild(el("b", null, x.to));
          text.appendChild(first); text.appendChild(el("p", "rl__facts", facts(x, d.graceDays)));
          li.appendChild(text);
          if (x.state === "on") {
            var off = button("Switch off link", function () { offDialog(o, x, again); });
            off.setAttribute("aria-label", "Switch off link to " + x.to);
            li.appendChild(off);
          }
          ul.appendChild(li);
        });
        host.appendChild(ul);
      } else {
        host.appendChild(el("p", "rl__none", "No link has been sent to this client. Send resources link emails one: "
          + "with it they can search, open and rate the resources for clients, with no password."));
      }
      host.appendChild(el("h3", "rl__second", "What the client opened"));
      openedGrid(host, { key: o.key, who: true }, d.opened, "The client has not opened a resource yet.");
    }).catch(function (e) { if (host._rl === turn) failed(host, o, e, again); });
  }

  function offDialog(o, x, done) {
    dialog().then(function (D) {
      D.open({ title: "Switch off " + x.to + "'s link", size: "compact", close: "Cancel",
        body: "The link stops at once, and it cannot be switched on again. A file or a video the client has already opened "
          + "may work for a few hours more. To give them the resources again, send a new link.",
        actions: [{ label: "Switch off link", main: true, run: function () { return o.off(x.id).then(done); } }] });
    }).catch(function (e) { tell("Switch off link", e.message); });
  }

  // --- Send resources link: who, what stops, and the email as it will go ---------------------------
  function sendDialog(o, done) {
    var press = (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : String(Date.now()) + Math.random();
    o.preview("").then(function (d) {
      return dialog().then(function (D) {
        var form = el("div", "rl__send"), left = el("div"), right = el("div"), busy = false, dlg;
        form.appendChild(left); form.appendChild(right);
        draw();
        dlg = D.open({ title: "Send resources link", body: form, size: "large", close: "Cancel",
          actions: [{ label: "Send", main: true, run: function (h) {
            if (busy) { h.say("The email is still being prepared."); return false; }
            if (!d.message) { h.say("None of this client's contacts can be sent a link. The reason is beside each name."); return false; }
            busy = true;
            return o.send({ contactId: d.chosen, mark: d.mark, press: press }).then(function (r) {
              done();
              tell("Link sent", "The link was emailed to " + r.toName + " at " + r.toAddress + "." + (r.warning ? " " + r.warning : ""));
            }).finally(function () { busy = false; });
          } }] });

        function choose(id) {
          busy = true;
          wait(form, o.preview(id)).then(function (x) { d = x; draw(); if (dlg) dlg.say(""); })
            .catch(function (e) { dlg.say(e.message); }).finally(function () { busy = false; });
        }
        function draw() {
          var had = form.contains(document.activeElement) && document.activeElement.value;
          left.textContent = ""; right.textContent = "";
          var set = el("fieldset", "rl__people");
          set.appendChild(el("legend", null, "To"));
          d.contacts.forEach(function (c) {
            var row = el(c.reason ? "div" : "label", "rl__person"), words = el("span");
            if (!c.reason) {
              var i = el("input"); i.type = "radio"; i.name = "rlTo"; i.value = c.id; i.checked = c.id === d.chosen;
              i.addEventListener("change", function () { choose(c.id); });
              row.appendChild(i);
              if (had === c.id) setTimeout(function () { i.focus(); });
            }
            words.appendChild(el("b", null, c.name));
            words.appendChild(el("span", "rl__addr", c.address || ""));
            if (c.primary) words.appendChild(el("span", "rl__addr", "Primary contact"));
            if (c.reason) words.appendChild(el("span", "rl__why", "Cannot be sent a link: " + c.reason));
            row.appendChild(words); set.appendChild(row);
          });
          if (!d.contacts.length) set.appendChild(el("p", "rl__none", "This engagement has no client contact. Add one on the Details tab, then open this window again."));
          left.appendChild(set);
          if (d.stops.length) {
            var stop = el("div", "rl__stop"); stop.setAttribute("role", "status");
            stop.appendChild(el("b", null, "This stops the link they have now."));
            stop.appendChild(el("p", null, "The link sent " + day(d.stops[0].sentAt) + " will no longer open. The client will need the one in this email."));
            left.appendChild(stop);
          }
          left.appendChild(el("p", "rl__facts", "What the client gets: every resource for clients and the public, never one for members only. "
            + (d.until ? "This engagement is closed, so the link works until " + day(d.until) + "."
              : "The link works while the engagement is open, and for " + days(d.graceDays) + " after it closes.")));
          if (!d.message) return;
          right.appendChild(el("p", "rl__label", "Subject"));
          right.appendChild(el("p", "rl__subject", d.message.subject));
          right.appendChild(el("p", "rl__label", "The email, as it will go from your own address"));
          var f = el("iframe", "rl__mail");
          f.title = "The email"; f.setAttribute("sandbox", "allow-same-origin");
          f.srcdoc = "<!doctype html><base target='_blank'><body style=\"margin:14px;font:15px/1.5 Arial,Helvetica,sans-serif;overflow-wrap:anywhere\">" + d.message.bodyHtml + "</body>";
          f.addEventListener("load", function () {
            f.contentDocument.addEventListener("click", function (ev) { ev.preventDefault(); });
            f.style.height = f.contentDocument.documentElement.scrollHeight + 4 + "px";
          });
          right.appendChild(f);
          right.appendChild(el("p", "rl__facts", "The client's own address takes the place of “…” when you send it."));
          if (d.message.blank.length) right.appendChild(el("p", "rl__why", "The CRM left these empty: " + d.message.blank.join(", ")));
        }
      });
    }).catch(function (e) { if (!(o.onError && o.onError(e))) tell("Send resources link", e.message); });
  }

  window.CBMResourceLinks = { mount: mount, opened: opened };
})();
