/* The Email templates tab (prds/179-review-email-templates-plan.md, task 4):
 * the templates every chapter receives, written, discussed, approved and
 * released by the Marketing role.
 *
 * The page is the chapters' own template editor (/shared/template-editor.js,
 * its markup, its Discussion and its drawing tool), and nothing of it is
 * written again here. This file fetches that page's markup, puts "shared-"
 * before each id, because this page has ids of its own, and says what differs:
 * the address of the API and what a refusal does. Everything is fetched the
 * first time the tab is opened, so the other tabs cost no more than before.
 * Every rule is the server's (comms/template_review.py, central/templates/). */
(function () {
  "use strict";
  var CS = window.CS;
  var PAGE = "/shared/template-editor.html", PREFIX = "shared-";
  var STYLES = ["vendor/jodit/jodit.min.css", "discussion.css", "picture.css", "template-editor.css"];
  // In the order that page loads them; the rest of its scripts are here already.
  var SCRIPTS = ["vendor/jodit/jodit.min.js", "richtext.js", "picture.js", "discussion.js", "template-editor.js"];
  var opening = null;

  function $(id) { return document.getElementById(id); }

  function add(tag, values) {
    return new Promise(function (resolve, reject) {
      var n = Object.assign(document.createElement(tag), values);
      n.onload = resolve;
      n.onerror = function () { n.remove(); reject(new Error("Part of the page could not load. Check your connection, then open the tab again.")); };
      document.head.appendChild(n);
    });
  }

  function markup() {
    return fetch(PAGE, { credentials: "same-origin" }).then(function (r) {
      if (!r.ok) throw new Error("The page could not load (" + r.status + "). Open the tab again in a few minutes.");
      return r.text();
    }).then(function (html) {
      var doc = new DOMParser().parseFromString(html, "text/html"), host = $("templatesBody");
      host.textContent = "";
      ["listView", "editView", "dlg"].forEach(function (id) {
        var part = doc.getElementById(id);
        [part].concat(Array.prototype.slice.call(part.querySelectorAll("[id], [aria-labelledby]"))).forEach(function (n) {
          if (n.id) n.id = PREFIX + n.id;
          var by = n.getAttribute("aria-labelledby");
          if (by) n.setAttribute("aria-labelledby", PREFIX + by);
        });
        host.appendChild(document.adoptNode(part));
      });
    });
  }

  function noRole(text) {
    $("templatesNoRole").textContent = text || "";
    $("templatesNoRole").hidden = !text;
    $("templatesBody").hidden = !!text;
  }

  function open() {
    return Promise.all([markup()].concat(STYLES.map(function (s) { return add("link", { rel: "stylesheet", href: "/shared/" + s }); })))
      .then(function () {
        return SCRIPTS.reduce(function (before, s) { return before.then(function () { return add("script", { src: "/shared/" + s }); }); }, Promise.resolve());
      }).then(function () {
        return CBMTemplateEditor.open({ api: "/central/api/email-templates", page: location.pathname, prefix: PREFIX, shared: true,
          signedOut: function () { CS.showLogin(); }, message: noRole });
      });
  }

  function show(noPush) {
    if (!noPush && new URLSearchParams(location.search).get("view") !== "templates") {
      history.pushState({}, "", location.pathname + "?view=templates");
    }
    $("tabTemplates").scrollIntoView({ block: "nearest", inline: "nearest" });     // the tabs scroll in a narrow window
    document.title = "Email templates \u00b7 Central services";
    if (opening) return opening.then(function () { if ($("templatesNoRole").hidden) CBMTemplateEditor.again(); }, function () {});
    // Who may use it is asked before anything is fetched for them.
    opening = CS.api("/email-templates/session").then(function () { noRole(""); return open(); });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("templatesView"), opening);
    return opening.catch(function (e) {
      opening = null;                          // the next click tries again
      if (e.status === 401) return CS.showLogin(e.message);
      noRole(e.message);
    });
  }

  CS.templates = { show: show };
})();
