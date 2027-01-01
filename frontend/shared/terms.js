/* The terms page (TERMS_AT_SIGN_IN; prds/177-terms-at-first-sign-in-plan.md
 * D6; the rules are core/terms.py).
 *
 * One full cover over whichever staff page was opened, until the person
 * accepts the terms of use, the privacy policy and the code of conduct, or
 * signs out. busy.js loads this file when a staff answer says the person owes
 * them; the server refuses everything else meanwhile, so this only shows why.
 *
 * It is a modal <dialog>, so the page beneath can be neither clicked nor
 * tabbed to. The page beneath may still open a pop-up of its own about a
 * refused request; the cover then goes back on top of it.
 *
 * After accepting, the page that was opened loads. A page already in use when
 * the terms became owed (someone signed in again over it) is uncovered
 * instead, so nothing typed there is lost, unless the page was refused
 * something it reads.
 */
(function () {
  "use strict";
  var page = window.CBMTerms;
  if (!page || page.open) return;
  var API = "/api/portal/terms";
  var LOOK_EVERY_MS = 30000;

  function el(tag, attrs, text) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    if (text != null) e.textContent = text;
    return e;
  }
  function dateText(iso) {
    if (window.CBMFormat) return window.CBMFormat.date(iso);
    var p = iso.split("-");
    return new Date(+p[0], p[1] - 1, +p[2]).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  }
  function ask(path, body) {
    var opts = { credentials: "same-origin", headers: { Accept: "application/json" } };
    if (body) {
      opts.method = "POST";
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    return page.send(path, opts).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) {
        // The sign-in ended: the page's own way in is where to go.
        if (r.status === 401) { location.reload(); return new Promise(function () {}); }
        if (!r.ok || !d) {
          var fault = new Error((d && d.detail) || "The server did not answer as it should. Try again in a few minutes.");
          fault.settingsOnly = !!(d && d.settingsOnly);
          throw fault;
        }
        return d;
      });
    }, function () { throw new Error("The server could not be reached. Check your connection, then try again."); });
  }

  // --- the cover -------------------------------------------------------------
  var css = el("link", { rel: "stylesheet", href: "/shared/terms.css" });
  document.head.appendChild(css);
  var cover = el("dialog", { "class": "cbm-terms", "aria-labelledby": "cbmTermsTitle" });
  var card = el("div", { "class": "cbm-terms__card" });
  cover.appendChild(card);

  var nativeShow = window.HTMLDialogElement.prototype.showModal;
  var timer = null, channel = null;
  try { channel = new BroadcastChannel("cbm-terms"); } catch (_) { channel = null; }

  var raising = false, had = null;   // had: what the keyboard was on in the cover
  cover.addEventListener("focusin", function (e) { had = e.target; });
  function onTop() {
    var back = had;
    if (cover.open) { raising = true; cover.close(); }
    nativeShow.call(cover);
    if (back && cover.contains(back)) back.focus();
  }
  // Escape neither accepts nor leaves: signing out by a stray key would be worse.
  cover.addEventListener("keydown", function (e) { if (e.key === "Escape") e.preventDefault(); });
  cover.addEventListener("cancel", function (e) { e.preventDefault(); });
  cover.addEventListener("close", function () {
    if (raising) { raising = false; return; }
    if (page.open) onTop();   // closed by something else, such as a second Escape
  });
  function show() {
    page.open = true;
    window.HTMLDialogElement.prototype.showModal = function () {
      nativeShow.call(this);
      if (page.open && this !== cover) onTop();
    };
    document.body.appendChild(cover);
    nativeShow.call(cover);
    timer = setInterval(look, LOOK_EVERY_MS);
    document.addEventListener("visibilitychange", look);
  }
  page.drop = function () {
    if (!page.open) return;
    page.open = false;
    window.HTMLDialogElement.prototype.showModal = nativeShow;
    clearInterval(timer);
    document.removeEventListener("visibilitychange", look);
    cover.remove();
    if (channel) channel.close();
    page.again();
  };
  function goOn() {
    if (page.worked && !page.missed) page.drop(); else location.reload();
  }
  // Accepted in another tab, or the switch turned off: nobody is kept here.
  function look() {
    if (document.visibilityState === "hidden") return;
    ask(API + "?quick=1").then(function (d) { if (page.open && !d.required) goOn(); }, function () {});
  }
  if (channel) channel.onmessage = function () { if (page.open) goOn(); };

  // --- what it says ------------------------------------------------------------
  function title(text) { return el("h1", { id: "cbmTermsTitle", "class": "cbm-terms__title", tabindex: "-1" }, text); }
  function signOutButton() {
    var b = el("button", { type: "button", "class": "cbm-button cbm-button--secondary cbm-terms__out" }, "Sign Out");
    b.addEventListener("click", function () {
      var home = function () { location.href = "/"; };
      page.send("/api/portal/logout", { method: "POST", credentials: "same-origin" }).then(home, home);
    });
    return b;
  }
  function documentLink(name, url) {
    return el("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, name);
  }

  function draw(d) {
    card.textContent = "";
    card.appendChild(title(d.changedOn ? "The terms have changed" : "Accept the terms to carry on"));
    card.appendChild(el("p", null, d.changedOn
      ? d.organization + " changed its terms on " + dateText(d.changedOn)
        + ". Read them again and accept them, and the page you opened will load."
      : "Everyone who signs in to " + d.organization + " accepts these three documents. "
        + "Read them and accept them, and the page you opened will load."));
    var form = el("form", { novalidate: "novalidate" });
    var label = el("label", { "class": "cbm-terms__agree" });
    var box = el("input", { type: "checkbox", id: "cbmTermsAgree" });
    var words = el("span");
    [document.createTextNode("I have read and agree to the "), documentLink("Code of Conduct", d.documents.conduct),
     document.createTextNode(", "), documentLink("Terms of Use", d.documents.terms),
     document.createTextNode(", and "), documentLink("Privacy Policy", d.documents.privacy),
     document.createTextNode(".")].forEach(function (n) { words.appendChild(n); });
    label.appendChild(box);
    label.appendChild(words);
    form.appendChild(label);
    form.appendChild(el("p", { "class": "cbm-terms__help" }, "Each document opens in a new tab. You are signed in as " + d.name + "."));
    var problem = el("p", { "class": "cbm-terms__problem", role: "alert" });
    problem.hidden = true;
    form.appendChild(problem);
    var buttons = el("div", { "class": "cbm-terms__btns" });
    buttons.appendChild(el("button", { type: "submit", "class": "cbm-button cbm-terms__accept" }, "Accept and continue"));
    buttons.appendChild(signOutButton());
    form.appendChild(buttons);
    // For an administrator the CRM would not record: the one page still open.
    function offerSettings() {
      if (buttons.querySelector("a")) return;
      buttons.insertBefore(el("a", { href: "/setup/", "class": "cbm-button cbm-button--secondary cbm-terms__out" },
        "Open System Settings"), buttons.lastChild);
    }
    if (d.settingsOnly) offerSettings();
    form.appendChild(el("p", { "class": "cbm-terms__ask" },
      "If you have a question, or do not agree, ask an administrator"
      + (d.contact ? " or write to " + d.contact : "") + "."));
    card.appendChild(form);

    function say(text) { problem.textContent = text; problem.hidden = !text; }
    box.addEventListener("change", function () { say(""); });
    var sending = false;
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      if (sending) return;
      if (!box.checked) { say("Tick the box first, to say that you agree."); box.focus(); return; }
      say("");
      sending = true;
      ask(API + "/accept", { agreed: true, userId: d.userId }).then(function () {
        if (channel) { try { channel.postMessage("accepted"); } catch (_) {} }
        goOn();
      }).catch(function (e) { sending = false; say(e.message); if (e.settingsOnly) offerSettings(); });
    });
    box.focus();
  }

  function load() {
    card.textContent = "";
    card.appendChild(title("One moment"));
    card.appendChild(el("p", null, "Opening the terms."));
    ask(API).then(function (d) {
      if (!page.open) return;
      if (d.required) draw(d); else goOn();
    }).catch(function (e) {
      if (!page.open) return;
      card.textContent = "";
      card.appendChild(title("The terms could not be opened"));
      card.appendChild(el("p", { role: "alert" }, e.message));
      var buttons = el("div", { "class": "cbm-terms__btns" });
      var retry = el("button", { type: "button", "class": "cbm-button cbm-terms__accept" }, "Try again");
      retry.addEventListener("click", load);
      buttons.appendChild(retry);
      buttons.appendChild(signOutButton());
      card.appendChild(buttons);
      retry.focus();
    });
  }

  function start() { show(); load(); }
  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
})();
