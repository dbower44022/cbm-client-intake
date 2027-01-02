/* Button busy indicator — product-wide press feedback (Doug's ruling
 * 2026-07-20: "immediately after any button press a spinner is displayed so
 * the user knows the press worked").
 *
 * Why: a button whose action goes to the server looked identical before and
 * after the click. On a slow request the user got no spinner, no progress and
 * nothing to cancel, so a save that was actually in flight read as "nothing
 * happened" — the condition that produced three identical sessions on one
 * engagement (2026-07-17; see CHANGELOG 0.112.0).
 *
 * Usage: include this script. That is all — it wires itself up.
 *
 *   <script src="/shared/busy.js"></script>
 *
 * How it decides: a spinner is for waiting on the SERVER, so this module
 * shows one on the clicked button only when that click actually starts a
 * request. It instruments fetch + XMLHttpRequest (quickmail sends via XHR for
 * upload progress) and attributes any request opened within
 * ``ATTRIBUTION_MS`` of a click to that button; the spinner stays until every
 * request attributed to the click has settled. A button that only changes the
 * page locally (tab switch, modal close) starts no request and so gets no
 * spinner — it already gives instant visual feedback, and a flicker there
 * would be noise.
 *
 * Deliberately VISUAL ONLY: it never sets `disabled`. Apps own their own
 * in-flight guards (e.g. the session editor's), the product rule is that
 * action buttons stay clickable and validate on click, and touching
 * `disabled` here would fight both.
 *
 * Manual control, for a wait this module cannot see (a long local computation,
 * or work started outside a click):
 *
 *   var done = CBMBusy.start(buttonEl);   // spinner on
 *   ...                                   // do the work
 *   done();                               // spinner off (safe to call twice)
 */
(function () {
  "use strict";

  // A request opened within this long after a click is treated as that click's
  // work. Handlers normally call fetch synchronously; the allowance covers a
  // handler that awaits something trivial first (a snapshot, a confirm) before
  // reaching the network.
  var ATTRIBUTION_MS = 150;

  var pendingClick = null;   // {el, until, count, release} — the click being attributed
  var injected = false;

  function injectCss() {
    if (injected) return;
    injected = true;
    var css = [
      /* The spinner sits INSIDE the button, so the button keeps its size and */
      /* the label stays readable — no layout shift on press. */
      ".cbm-busy{position:relative;}",
      ".cbm-busy::after{",
      "  content:'';position:absolute;top:50%;right:.6em;width:.85em;height:.85em;",
      "  margin-top:-.425em;border-radius:50%;",
      "  border:2px solid currentColor;border-right-color:transparent;",
      "  opacity:.85;animation:cbm-busy-spin .6s linear infinite;",
      "}",
      /* Keep the label clear of the spinner while it shows. */
      ".cbm-busy{padding-right:2.2em !important;}",
      "@keyframes cbm-busy-spin{to{transform:rotate(360deg);}}",
      /* Respect the OS "reduce motion" setting: still show a mark, don't spin. */
      "@media (prefers-reduced-motion: reduce){",
      "  .cbm-busy::after{animation:none;border-right-color:currentColor;opacity:.5;}",
      "}",
      /* A grid or panel waiting on the server (CBMBusy.loading): its content */
      /* dimmed, a spinner over it, nothing disabled. */
      ".cbm-loading{position:relative;}",
      ".cbm-loading>*{opacity:.45;transition:opacity .15s;}",
      ".cbm-loading::after{content:'';position:absolute;z-index:5;top:min(45%,6rem);left:50%;",
      "  width:1.8rem;height:1.8rem;margin:-.9rem 0 0 -.9rem;border-radius:50%;",
      "  border:3px solid #173B60;border-right-color:transparent;animation:cbm-busy-spin .7s linear infinite;}",
      /* A link that opens another page: a small spinner after its text. */
      ".cbm-busy-link::after{content:'';display:inline-block;width:.8em;height:.8em;margin-left:.4em;",
      "  vertical-align:-.1em;border-radius:50%;border:2px solid currentColor;border-right-color:transparent;",
      "  animation:cbm-busy-spin .6s linear infinite;}",
      /* A page opening: a pill at the top until its first data has arrived. */
      ".cbm-pageload{position:fixed;z-index:9999;top:calc(.6rem + env(safe-area-inset-top,0px));left:50%;transform:translateX(-50%);",
      "  display:flex;align-items:center;gap:.5rem;padding:.35rem .8rem .35rem .6rem;border-radius:999px;",
      "  background:#173B60;color:#fff;font:500 13px/1.2 system-ui,sans-serif;box-shadow:0 4px 14px rgba(23,59,96,.25);pointer-events:none;}",
      ".cbm-pageload::before{content:'';width:.9rem;height:.9rem;border-radius:50%;border:2px solid #fff;",
      "  border-right-color:transparent;animation:cbm-busy-spin .6s linear infinite;}",
      "@media (prefers-reduced-motion: reduce){",
      "  .cbm-loading::after,.cbm-busy-link::after,.cbm-pageload::before{animation:none;border-right-color:currentColor;opacity:.6;}",
      "}",
    ].join("\n");
    var tag = document.createElement("style");
    tag.setAttribute("data-cbm-busy", "1");
    tag.appendChild(document.createTextNode(css));
    (document.head || document.documentElement).appendChild(tag);
  }

  // Put the spinner on an element; returns an idempotent stop function.
  function start(el) {
    if (!el || !el.classList) return function () {};
    injectCss();
    el.classList.add("cbm-busy");
    var stopped = false;
    return function stop() {
      if (stopped) return;
      stopped = true;
      // The button may have been re-rendered away mid-request (a save that
      // re-opens the record replaces the toolbar) — removing the class from a
      // detached node is harmless, so no isConnected guard is needed.
      el.classList.remove("cbm-busy");
    };
  }

  // --- click attribution ---------------------------------------------------

  function clickable(target) {
    if (!target || !target.closest) return null;
    // Buttons, plus anchors/elements styled as buttons (the apps use both).
    return target.closest("button, .cbm-button, [role='button']");
  }

  document.addEventListener("click", function (e) {
    var el = clickable(e.target);
    if (!el) return;
    // A fresh click supersedes any still-open attribution window.
    if (pendingClick && pendingClick.count === 0) pendingClick.release();
    pendingClick = {
      el: el,
      until: Date.now() + ATTRIBUTION_MS,
      count: 0,
      release: function () { /* replaced below once a request attaches */ },
    };
  }, true);  // capture: run before the app's own handler starts its request

  // Attach the in-flight request to the open click, if there is one.
  function attach() {
    var p = pendingClick;
    if (!p || Date.now() > p.until) return null;
    if (p.count === 0) p.release = start(p.el);
    p.count += 1;
    var settled = false;
    return function done() {
      if (settled) return;
      settled = true;
      p.count -= 1;
      if (p.count <= 0) p.release();
    };
  }

  // --- transport instrumentation ------------------------------------------

  // --- failure reports (v0.260.0) -------------------------------------------
  // A request that never reaches the server leaves no trace in any server log
  // ("Failed to fetch" on the Phase 2 live pass, 10-17-26). Every page loads
  // this file first and every request passes through it, so this is where the
  // browser reports its own failures: a request that got no answer, a timeout,
  // a 5xx, an uncaught script error. POST /api/client-errors writes each as a
  // WARNING "client-error" line (core/client_errors.py). Never a body, never a
  // form field, never a query string — the path, the method, the status, the
  // time and the message. Silent by design: a report never shows the user
  // anything, never blocks a page, never reports itself.
  var REPORT_PATH = "/api/client-errors";
  var REPORT_MAX = 20;            // per page load
  var QUEUE_KEY = "cbm-client-errors";
  var reportsSent = 0;
  var realFetch = window.fetch ? window.fetch.bind(window) : null;

  function pathOf(url) {
    try {
      var u = new URL(String(url), location.href);
      if (u.origin !== location.origin) return null;   // our own requests only
      return u.pathname;
    } catch (_) { return null; }
  }

  function readQueue() {
    try { return JSON.parse(sessionStorage.getItem(QUEUE_KEY) || "[]") || []; } catch (_) { return []; }
  }
  function writeQueue(q) {
    try {
      if (q.length) sessionStorage.setItem(QUEUE_KEY, JSON.stringify(q.slice(-10)));
      else sessionStorage.removeItem(QUEUE_KEY);
    } catch (_) { /* storage blocked: the report is simply lost */ }
  }

  function send(reports) {
    if (!realFetch || !reports.length) return;
    var now = Date.now();
    var body = JSON.stringify({ reports: reports.map(function (r) {
      var out = {}; for (var k in r) out[k] = r[k];
      if (r.at) out.queued = Math.round((now - r.at) / 1000);
      delete out.at;
      return out;
    }) });
    try {
      realFetch(REPORT_PATH, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: body, credentials: "same-origin", keepalive: true,
      }).then(function (resp) {
        if (!resp.ok && resp.status !== 204) writeQueue(readQueue().concat(reports));
      }, function () {
        // The connection is the thing that failed — keep it for the next try.
        writeQueue(readQueue().concat(reports));
      });
    } catch (_) { writeQueue(readQueue().concat(reports)); }
  }

  // The last few failures in this tab, newest last, for a report to central
  // services (prds/central-services-plan.md CS10): Help's report form attaches
  // them. Kept in this tab only and for a day at most; the same fields the
  // log line carries, never a body or a query string.
  var RECENT_KEY = "cbm-recent-failures";
  var RECENT_MAX = 10;
  var RECENT_MS = 24 * 60 * 60 * 1000;
  function recentFailures() {
    var now = Date.now();
    try {
      return (JSON.parse(sessionStorage.getItem(RECENT_KEY) || "[]") || []).filter(function (f) {
        return f && f.t && now - f.t < RECENT_MS;
      }).map(function (f) {
        var out = {}; for (var k in f) if (k !== "t") out[k] = f[k];
        out.at = new Date(f.t).toISOString();
        return out;
      });
    } catch (_) { return []; }
  }
  // A client's own link to the resources (#158) opens them for whoever holds
  // it, so no copy kept here has its secret: "/resources/c/(hidden)". The same
  // rule as hide_client_links in core/email_clean.py.
  var CLIENT_LINK = /((?:\/|%(?:25)*2F)resources(?:\/|%(?:25)*2F)c(?:\/|%(?:25)*2F)(?:#|%(?:25)*23)?)[A-Za-z0-9_-]+|(_resources_c_)[A-Za-z0-9-]{20,}/gi;
  function hideLinks(text) {
    return String(text).replace(CLIENT_LINK, function (_, at, at2) { return (at || at2) + "(hidden)"; });
  }
  function hideIn(item) {
    for (var k in item) if (typeof item[k] === "string") item[k] = hideLinks(item[k]);
    return item;
  }
  function remember(r) {
    try {
      var list = JSON.parse(sessionStorage.getItem(RECENT_KEY) || "[]") || [];
      var item = { t: Date.now(), page: location.pathname };
      ["kind", "method", "url", "status", "ms", "message"].forEach(function (k) {
        if (r[k] != null && r[k] !== "") item[k] = typeof r[k] === "string" ? r[k].slice(0, 300) : r[k];
      });
      list.push(hideIn(item));
      sessionStorage.setItem(RECENT_KEY, JSON.stringify(list.slice(-RECENT_MAX)));
    } catch (_) { /* storage blocked: the report goes without it */ }
  }

  // The last requests this tab made, failed or not, for the same report
  // (Doug, 12-12-26: "the more information the better"): the address path,
  // the method, the answer code and the time only, never what was sent or
  // received.
  var REQUESTS_KEY = "cbm-recent-requests";
  var REQUESTS_MAX = 20;
  // Since #121 (CS10 widened 12-13-26, option B) each entry also carries the
  // request's id, which the server writes into its timing line, and for an
  // answer of 400 or above the server's own message.
  function noteRequest(method, path, status, ms, id, message) {
    try {
      var list = JSON.parse(sessionStorage.getItem(REQUESTS_KEY) || "[]") || [];
      var entry = { t: Date.now(), page: location.pathname, method: method, url: path, status: status, ms: ms };
      if (id) entry.id = id;
      if (message) entry.message = String(message).slice(0, 300);
      list.push(hideIn(entry));
      sessionStorage.setItem(REQUESTS_KEY, JSON.stringify(list.slice(-REQUESTS_MAX)));
    } catch (_) { /* storage blocked: the report goes without it */ }
  }
  function recentRequests() {
    var now = Date.now();
    try {
      return (JSON.parse(sessionStorage.getItem(REQUESTS_KEY) || "[]") || []).filter(function (f) {
        return f && f.t && now - f.t < RECENT_MS;
      }).map(function (f) {
        var out = {}; for (var k in f) if (k !== "t") out[k] = f[k];
        out.at = new Date(f.t).toISOString();
        return out;
      });
    } catch (_) { return []; }
  }

  // --- more for a defect report (#121; prds/central-services-plan.md CS10,
  // widened 12-13-26, Doug's option B) ------------------------------------
  // Kept here because every page loads this file first; sent only when the
  // member sends a report and the chapter's REPORT_DETAIL switch is on.
  //
  // - A request id on every request to this application
  //   (X-CBM-Request-Id), written into the server's timing line, so support
  //   finds the server's side of each request in the log.
  // - What the last 10 requests sent and got back, IN MEMORY ONLY (never in
  //   browser storage, so client data goes when the page does), each side
  //   cut to 8,000 characters, with a password, token, secret or key value
  //   masked.
  // - The last 30 things the member did (clicks, pages opened, a line per
  //   box typed in naming its label and never what was typed, never a
  //   password box, the connection lost and back), the last 20 console
  //   errors and warnings,
  //   and the field that last had the cursor: in this tab's storage, for a day.
  var BODY_MAX = 8000;
  var BODIES_MAX = 10;
  var bodies = [];
  var ACTIONS_KEY = "cbm-recent-actions";
  var ACTIONS_MAX = 30;
  var CONSOLE_KEY = "cbm-recent-console";
  var CONSOLE_MAX = 20;
  var FIELD_KEY = "cbm-last-field";
  var SECRET_KEY = /pass(word|wd)?|token|secret|api_?key|apikey|authorization|cookie|signature/i;
  // A field called "key", or whose name ends in "key", is hidden unless its
  // value is plainly a name (12-13-26, #121: a setting's name read
  // "key":"(hidden)" in a report). A name is short words of letters joined by
  // _ . or -, as in ESPO_BASE_URL, grid.setup.settings or event_hosting; a
  // real key is long, or mixes in digits and symbols. When unsure it stays
  // hidden. central/reports.py holds the same rule.
  var KEY_NAMED = /key$/i;
  function looksLikeName(v) {
    if (typeof v !== "string" || !v || v.length > 64) return false;
    if (!/^[A-Za-z][A-Za-z0-9]*(?:[_.\-][A-Za-z0-9]+)*$/.test(v)) return false;
    return v.split(/[_.\-]/).every(function (w) {
      return w.length <= 15 && w.replace(/[^0-9]/g, "").length <= 2;
    });
  }
  // Fields that hold a secret under an ordinary name, by where they are sent:
  // a setting's new value and a setup wizard's answer (either may be a
  // password or an access key), and a new password typed a second time.
  var SECRET_BY_PATH = [
    [/^\/setup\/api\//, /^(value|answer)$/i],
    [/^\/api\/passwords\//, /^confirm$/i],
  ];
  function secretFieldsFor(path) {
    for (var i = 0; i < SECRET_BY_PATH.length; i++) {
      if (path && SECRET_BY_PATH[i][0].test(path)) return SECRET_BY_PATH[i][1];
    }
    return null;
  }
  function hides(name, v, also) {
    if (v == null || v === "") return false;
    if (SECRET_KEY.test(name) || (also && also.test(name))) return true;
    return KEY_NAMED.test(name) && !looksLikeName(v);
  }
  var SKIP_BODIES = /^\/reporting\/api\/reports$|^\/api\/client-errors$/;

  function newId() {
    var s = "";
    try {
      var a = new Uint8Array(6);
      window.crypto.getRandomValues(a);
      for (var i = 0; i < a.length; i++) s += ("0" + a[i].toString(16)).slice(-2);
    } catch (_) { s = Math.random().toString(16).slice(2, 14); }
    return s;
  }
  function mask(value, also) {
    if (Array.isArray(value)) return value.map(function (v) { return mask(v, also); });
    if (value && typeof value === "object") {
      var out = {};
      for (var k in value) out[k] = hides(k, value[k], also) ? "(hidden)" : mask(value[k], also);
      return out;
    }
    return value;
  }
  // A body as text a reader can use: JSON with its secrets masked, other
  // text as it is, a file or form upload named, never its bytes. sentTo is
  // the path a body was SENT to (never given for an answer): it names the
  // fields that hold a secret there.
  function bodyText(raw, contentType, sentTo) {
    if (raw == null || raw === "") return "";
    var also = secretFieldsFor(sentTo);
    if (typeof raw !== "string") {
      if (window.FormData && raw instanceof window.FormData) {
        var names = [];
        try { raw.forEach(function (v, k) { names.push(hides(k, v, also) ? k + "=(hidden)" : k + (typeof v === "string" ? "=" + v.slice(0, 200) : "=(a file)")); }); } catch (_) {}
        return ("(form data) " + names.join("; ")).slice(0, BODY_MAX);
      }
      if (window.URLSearchParams && raw instanceof window.URLSearchParams) raw = raw.toString();
      else return "(" + (raw && raw.constructor && raw.constructor.name || "binary") + " body, not kept)";
    }
    if (contentType && !/json|text|javascript|xml|x-www-form-urlencoded/i.test(contentType)) {
      return "(" + contentType.split(";")[0] + " answer, not kept)";
    }
    var t = String(raw);
    var trimmed = t.replace(/^\s+/, "");
    if (trimmed.charAt(0) === "{" || trimmed.charAt(0) === "[") {
      try { t = JSON.stringify(mask(JSON.parse(trimmed), also)); } catch (_) { /* not JSON after all */ }
    }
    return t.length > BODY_MAX ? t.slice(0, BODY_MAX) + " … (cut at " + BODY_MAX + " characters of " + t.length + ")" : t;
  }
  function keepBody(entry) {
    if (!entry.url || SKIP_BODIES.test(entry.url)) return;
    bodies.push(hideIn(entry));
    if (bodies.length > BODIES_MAX) bodies.shift();
  }
  function recentBodies() {
    return bodies.map(function (b) {
      var out = {}; for (var k in b) if (k !== "t") out[k] = b[k];
      out.at = new Date(b.t).toISOString();
      return out;
    });
  }
  // The server's own words for a refusal: FastAPI's "detail", else a
  // "message" or "error", else the start of the text.
  function messageOf(text) {
    if (!text) return "";
    try {
      var j = JSON.parse(text);
      var d = j && (j.detail != null ? j.detail : j.message != null ? j.message : j.error);
      if (d != null) return typeof d === "string" ? d : JSON.stringify(d);
    } catch (_) { /* not JSON */ }
    return String(text).replace(/\s+/g, " ").slice(0, 300);
  }

  function readList(key) {
    var now = Date.now();
    try {
      return (JSON.parse(sessionStorage.getItem(key) || "[]") || []).filter(function (f) {
        return f && f.t && now - f.t < RECENT_MS;
      });
    } catch (_) { return []; }
  }
  function pushList(key, item, max) {
    try {
      var list = readList(key);
      item.t = Date.now();
      list.push(hideIn(item));
      sessionStorage.setItem(key, JSON.stringify(list.slice(-max)));
    } catch (_) { /* storage blocked: the report goes without it */ }
  }
  function stamped(list) {
    return list.map(function (f) {
      var out = {}; for (var k in f) if (k !== "t") out[k] = f[k];
      out.at = new Date(f.t).toISOString();
      return out;
    });
  }
  function words(n, max) {
    return (n && n.textContent || "").replace(/\s+/g, " ").trim().slice(0, max || 80);
  }
  function nameOf(n) {
    if (!n || !n.getAttribute) return "";
    var lab = n.getAttribute("aria-label") || "";
    if (!lab && n.id && document.querySelector) {
      try {
        var l = document.querySelector('label[for="' + (window.CSS && CSS.escape ? CSS.escape(n.id) : n.id) + '"]');
        if (l) lab = words(l, 80);
      } catch (_) {}
    }
    if (!lab && n.closest && n.closest("label")) lab = words(n.closest("label"), 80);
    if (!lab && (/^(BUTTON|A|SUMMARY)$/.test(n.tagName) || n.getAttribute("role"))) lab = words(n, 80);
    return lab || n.getAttribute("title") || n.getAttribute("placeholder") || n.name || n.id || n.tagName.toLowerCase();
  }
  function noteAction(what, detail) {
    var item = { what: what, page: location.pathname };
    if (detail) item.detail = String(detail).slice(0, 120);
    pushList(ACTIONS_KEY, item, ACTIONS_MAX);
  }
  var PAGE_OPENED = (window.performance && performance.timeOrigin) || Date.now();
  noteAction("Opened the page", document.title);
  document.addEventListener("click", function (e) {
    var t = e.target && e.target.closest
      && e.target.closest("button, a, summary, [role='tab'], [role='menuitem'], [role='button'], input[type='checkbox'], input[type='radio'], tr");
    if (!t || t.closest("[data-cbm-noshot]")) return;
    var kind = t.tagName === "TR" ? "Clicked a row" : t.getAttribute("role") === "tab" ? "Opened the tab"
      : t.getAttribute("role") === "menuitem" ? "Chose from a menu" : t.tagName === "A" ? "Clicked the link"
      : t.type === "checkbox" ? (t.checked ? "Ticked" : "Cleared") : t.type === "radio" ? "Chose" : "Clicked";
    var label = t.tagName === "TR" && t.cells
      ? Array.prototype.slice.call(t.cells, 0, 3).map(function (c) { return words(c, 40); }).filter(Boolean).join(" | ")
      : nameOf(t);
    noteAction(kind, label);
  }, true);
  document.addEventListener("change", function (e) {
    var t = e.target;
    if (!t || t.tagName !== "SELECT" || (t.closest && t.closest("[data-cbm-noshot]"))) return;
    var chosen = t.options && t.selectedIndex >= 0 ? t.options[t.selectedIndex].text : "";
    noteAction("Chose from a list", nameOf(t) + ": " + chosen);
  }, true);
  // The application's own Help, About, sign-in-again and report pop-ups, and
  // the header: never the member's form, and a box in one is never the
  // member's "field last used" (12-13-26, #121: a report named Help's own
  // "Your question" box). Their parts carry cbm-hdr or cbm-rpt class names;
  // the report form is also marked data-cbm-noshot.
  var OWN_UI = /(^|\s)cbm-(hdr|rpt)(__|\s|$)/;
  function ownUi(n) {
    for (; n && n.nodeType === 1; n = n.parentNode) {
      if (n.hasAttribute("data-cbm-noshot")) return true;
      if (OWN_UI.test(typeof n.className === "string" ? n.className : "")) return true;
    }
    return false;
  }
  document.addEventListener("focusin", function (e) {
    var t = e.target;
    if (!t || !/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) && !t.isContentEditable) return;
    if (ownUi(t)) return;
    try { sessionStorage.setItem(FIELD_KEY, JSON.stringify({ t: Date.now(), page: location.pathname, field: nameOf(t).slice(0, 120) })); } catch (_) {}
  }, true);
  // Typing (Doug's ruling 12-17-26, #122 b): one line per box typed in,
  // named by its visible label ONLY. The typed value is never read here: no
  // line below touches a box's value or its text. A password box, or a box
  // whose name, autocomplete or label says it holds a secret, is never named
  // at all. Only real typing counts: a box filled by a script (a pasted
  // address spread over its boxes) sends untrusted events, which are left out.
  var TYPED_TYPES = /^(text|email|search|tel|url|number|date|time|datetime-local|month|week)$/i;
  var SECRET_LABEL = /pass(word|wd|code|phrase)|secret|token|api.?key|access.?key|private.?key/i;
  function typingBox(t) {
    if (!t || t.nodeType !== 1) return null;
    if (t.tagName === "TEXTAREA") return t;
    if (t.tagName === "INPUT") return TYPED_TYPES.test(String(t.type || "text")) ? t : null;
    if (t.isContentEditable) {
      while (t.parentNode && t.parentNode.isContentEditable) t = t.parentNode;
      return t;
    }
    return null;
  }
  function secretBox(t) {
    if (t.tagName === "INPUT" && String(t.type || "").toLowerCase() === "password") return true;
    var ac = (t.getAttribute && t.getAttribute("autocomplete")) || "";
    return /password|one-time-code/i.test(ac) || SECRET_KEY.test(t.name || "") || SECRET_KEY.test(t.id || "");
  }
  // A label's own words, leaving out any box inside it, so a box wrapped in
  // its label never lends the label its contents.
  function labelWords(el) {
    var out = [];
    (function walk(n) {
      for (var c = n.firstChild; c; c = c.nextSibling) {
        if (c.nodeType === 3) out.push(c.nodeValue);
        else if (c.nodeType === 1 && !/^(INPUT|TEXTAREA|SELECT|OPTION|SCRIPT|STYLE)$/.test(c.tagName) && !c.isContentEditable) walk(c);
      }
    })(el);
    return out.join(" ");
  }
  // The box's label as the member sees it: its accessible name, its label
  // element, its tooltip or the hint inside it. Never its name or id, which
  // the member never sees.
  function boxLabel(t) {
    var lab = t.getAttribute("aria-label") || "";
    var ids = !lab && t.getAttribute("aria-labelledby");
    if (ids && document.getElementById) {
      lab = ids.split(/\s+/).map(function (id) {
        var n = id && document.getElementById(id);
        return n ? labelWords(n) : "";
      }).join(" ");
    }
    if (!lab.trim() && t.id && document.querySelector) {
      try {
        var l = document.querySelector('label[for="' + (window.CSS && CSS.escape ? CSS.escape(t.id) : t.id) + '"]');
        if (l) lab = labelWords(l);
      } catch (_) {}
    }
    if (!lab.trim() && t.closest) {
      var wrap = t.closest("label");
      if (wrap) lab = labelWords(wrap);
    }
    if (!lab.trim()) lab = t.getAttribute("title") || t.getAttribute("placeholder") || "";
    return String(lab).replace(/\s+/g, " ").trim().slice(0, 80);
  }
  var typedIn = null;
  function noteTyping(e) {
    if (!e || e.isTrusted === false) return;
    var t = typingBox(e.target);
    if (!t || t === typedIn || ownUi(t) || secretBox(t)) return;
    typedIn = t;
    var label = boxLabel(t);
    if (SECRET_LABEL.test(label)) return;
    noteAction("Typed in", label || "a box with no label");
  }
  document.addEventListener("focusin", function () { typedIn = null; }, true);
  document.addEventListener("input", noteTyping, true);
  window.addEventListener("offline", function () { noteAction("The connection was lost"); });
  window.addEventListener("online", function () { noteAction("The connection came back"); });
  ["error", "warn"].forEach(function (level) {
    var orig = window.console && window.console[level];
    if (!orig) return;
    window.console[level] = function () {
      try {
        var text = Array.prototype.map.call(arguments, function (a) {
          if (a instanceof Error) return a.message;
          if (typeof a === "object") { try { return JSON.stringify(mask(a)); } catch (_) { return String(a); } }
          return String(a);
        }).join(" ");
        pushList(CONSOLE_KEY, { level: level, message: text.slice(0, 300), page: location.pathname }, CONSOLE_MAX);
      } catch (_) {}
      return orig.apply(this, arguments);
    };
  });
  function recentActions() { return stamped(readList(ACTIONS_KEY)); }
  function recentConsole() { return stamped(readList(CONSOLE_KEY)); }
  function lastField() {
    try {
      var f = JSON.parse(sessionStorage.getItem(FIELD_KEY) || "null");
      return f && f.page === location.pathname && Date.now() - f.t < RECENT_MS ? f.field : "";
    } catch (_) { return ""; }
  }
  function pageAgeMs() { return Date.now() - PAGE_OPENED; }

  function report(r) {
    remember(r);
    if (reportsSent >= REPORT_MAX) return;
    reportsSent += 1;
    r.page = location.pathname;
    r.at = Date.now();
    send([hideIn(r)]);
  }

  // Reports a broken connection could not deliver go with the next request
  // that worked — the connection is back, so this is when they get through.
  function flushQueue() {
    var q = readQueue();
    if (!q.length) return;
    writeQueue([]);
    send(q);
  }

  function watch(promise, method, path, started, id, sent) {
    if (!path || path === REPORT_PATH) return;
    promise.then(function (resp) {
      var ms = Date.now() - started;
      var status = resp ? resp.status : 0;
      var type = resp && resp.headers ? resp.headers.get("content-type") || "" : "";
      // A stream (text/event-stream) is never copied: the copy would hold
      // the whole stream in memory until it ends.
      var readable = resp && resp.clone && /json|text/i.test(type) && !/event-stream/i.test(type);
      // The answer is read from a copy, registered before the caller's own
      // handlers, so the page's own read is untouched.
      if (readable && (status >= 400 || !SKIP_BODIES.test(path))) {
        var copy = resp.clone();
        copy.text().then(function (text) {
          noteRequest(method, path, status, ms, id, status >= 400 ? messageOf(text) : "");
          keepBody({ t: Date.now(), id: id, method: method, url: path, status: status, ms: ms,
                     sent: sent, received: bodyText(text, type) });
        }, function () {
          noteRequest(method, path, status, ms, id, "");
        });
      } else {
        noteRequest(method, path, status, ms, id, "");
        keepBody({ t: Date.now(), id: id, method: method, url: path, status: status, ms: ms, sent: sent,
                   received: type ? "(" + type.split(";")[0] + " answer, not kept)" : "" });
      }
      if (resp && resp.status >= 500) {
        report({ kind: "http", method: method, url: path, status: resp.status,
                 ms: Date.now() - started, message: resp.statusText || "" });
      } else {
        flushQueue();
      }
    }, function (err) {
      var ms = Date.now() - started;
      noteRequest(method, path, 0, ms, id, "");
      keepBody({ t: Date.now(), id: id, method: method, url: path, status: 0, ms: ms, sent: sent,
                 received: "(no answer: " + ((err && (err.message || err.name)) || "the request failed") + ")" });
      var aborted = err && err.name === "AbortError";
      // An abort the page asked for a moment after starting is the page
      // moving on, not a failure; a long one is a timeout.
      if (aborted && ms < 10000) return;
      report({ kind: aborted ? "timeout" : "network", method: method, url: path,
               status: 0, ms: ms, message: (err && (err.message || err.name)) || "" });
    });
  }

  // The browser's own notice that a size watcher changed a size and the rest
  // waits for the next frame. Nothing failed (#161). These two wordings only.
  var SIZE_NOTICES = ["ResizeObserver loop completed with undelivered notifications.",
                      "ResizeObserver loop limit exceeded"];
  window.addEventListener("error", function (e) {
    if (!e || !e.message) return;
    if (SIZE_NOTICES.indexOf(e.message) >= 0) return;
    report({ kind: "script", url: e.filename ? (pathOf(e.filename) || "-") : "-",
             message: e.message + (e.lineno ? " (line " + e.lineno + ")" : "") });
  });
  window.addEventListener("unhandledrejection", function (e) {
    var reason = e && e.reason;
    var msg = reason && (reason.message || String(reason));
    if (!msg) return;
    // A request failure already reported itself above; don't count it twice.
    if (reason && (reason.name === "TypeError" && /fetch/i.test(msg))) return;
    report({ kind: "rejection", message: msg });
  });

  // --- the page-opening spinner ------------------------------------------
  // Every request since the page began is counted; the pill shows from the
  // start and goes once the page has loaded and nothing has been in flight
  // for a moment — that is, once its first data has arrived. Only the
  // opening: later requests are shown on their button or their panel.
  var inflight = 0, opening = true, pill = null, quietTimer = null, PAGE_CAP_MS = 30000;
  function showPill() {
    if (!opening || pill || !document.body) return;
    injectCss();
    pill = document.createElement("div");
    pill.className = "cbm-pageload";
    pill.setAttribute("role", "status");
    pill.textContent = "Loading…";
    document.body.appendChild(pill);
  }
  function endOpening() {
    if (!opening) return;
    opening = false;
    clearTimeout(quietTimer);
    if (pill) { pill.remove(); pill = null; }
  }
  function maybeEnd() {
    if (!opening || inflight > 0 || document.readyState !== "complete") return;
    clearTimeout(quietTimer);
    quietTimer = setTimeout(function () { if (inflight === 0) endOpening(); }, 250);
  }
  function track() {
    inflight += 1;
    clearTimeout(quietTimer);
    var settled = false;
    return function () { if (settled) return; settled = true; inflight -= 1; maybeEnd(); };
  }
  // Shown only when the opening takes long enough to notice: a fast page
  // never flashes it.
  setTimeout(function () {
    if (document.body) showPill();
    else document.addEventListener("DOMContentLoaded", showPill);
  }, 400);
  window.addEventListener("load", maybeEnd);
  setTimeout(endOpening, PAGE_CAP_MS);
  if (document.readyState === "complete") maybeEnd();

  // --- one sign-in per page (SIGNIN_GUARD, v0.403.0; core/signin_guard.py) --
  // One browser holds one sign-in for every tab. Signing in as someone else
  // in one tab used to make every other open tab act as that person, silently
  // (12-07-26: "Your CRM role can't view this" in a tab opened for Joe Mentor).
  // The server names who it served on every staff answer (X-CBM-Signin); this
  // page remembers the first one and sends its id back (X-CBM-As-User), and
  // the server refuses a request from a page opened for someone else (409
  // signed_in_elsewhere). A tab that signs in or out (X-CBM-Signin-Changed)
  // tells the others at once on the "cbm-signin" channel. Either way, a tab
  // opened for someone else covers itself with a pop-up and does nothing more.
  // Staff pages only (those that load textsize.js): a public form is never
  // stopped. With the switch off the server names nobody, so nothing here acts.
  var SG_REASON = "signed_in_elsewhere";
  var sgMe = null, sgKnown = false, sgShown = false, sgChannel = null;
  var sgTab = Math.random().toString(36).slice(2);   // this tab: it never counts itself
  try { sgChannel = new BroadcastChannel("cbm-signin"); } catch (_) { sgChannel = null; }
  function sgStaffPage() { return !!window.CBMTextSize; }
  function sgParse(raw) {
    if (raw === null || raw === undefined) return undefined;   // not stamped
    if (raw === "") return null;                               // signed out
    try { return JSON.parse(decodeURIComponent(raw)); } catch (_) { return undefined; }
  }
  function sgAnnounce(person) {
    if (sgChannel) { try { sgChannel.postMessage({ type: "changed", person: person }); } catch (_) {} }
  }
  // Every answer this page receives: (header getter) -> remember or announce.
  function sgNote(get) {
    var person = sgParse(get("X-CBM-Signin"));
    if (person === undefined) return;
    if (get("X-CBM-Signin-Changed")) {
      // This tab changed who is signed in: it now belongs to that person.
      sgMe = person; sgKnown = true;
      sgAnnounce(person);
      return;
    }
    if (!sgKnown) { sgMe = person; sgKnown = true; }
  }
  function sgRefused(status, readBody) {
    if (status !== 409 || !sgStaffPage()) return;
    readBody().then(function (b) {
      if (b && b.reason === SG_REASON) sgShow(b.signedInAs || null);
    }, function () {});
  }
  function sgAppRoot() {
    var first = location.pathname.split("/")[1];
    return first ? "/" + first + "/" : "";
  }
  var sgWrap = null, sgShownFor;   // the pop-up, and who it says is signed in now
  function sgShow(now) {
    if (!sgStaffPage()) return;
    var nowId = now ? now.id : null;
    if (sgShown && sgShownFor === nowId) return;
    if (!document.body) { document.addEventListener("DOMContentLoaded", function () { sgShow(now); }); return; }
    // A later change (signed out, then signed in as someone) redraws it.
    if (sgWrap) { sgWrap.remove(); sgWrap = null; }
    sgShown = true;
    sgShownFor = nowId;
    if (tm && tm.drop) tm.drop();   // the terms cover belongs to the person who has left
    var was = (sgMe && sgMe.name) || "another person";
    var css = [
      ".cbm-sg{position:fixed;inset:0;z-index:10000;display:flex;align-items:center;justify-content:center;",
      "  background:rgba(23,59,96,.55);padding:1rem;}",
      // Wide enough for its three buttons on one row, in the page's own
      // typeface (Doug, 12-11-26: the buttons wrapped onto two rows).
      ".cbm-sg__card{background:#fff;color:#1d2733;border-radius:10px;box-shadow:0 10px 40px rgba(0,0,0,.3);",
      "  padding:1.4rem 1.6rem;width:min(46rem,100%);font-family:inherit;font-size:15px;line-height:1.45;}",
      ".cbm-sg__card h2{margin:0 0 .6rem;font-size:1.15rem;color:#173B60;}",
      ".cbm-sg__card p{margin:0 0 .8rem;}",
      ".cbm-sg__btns{display:flex;flex-wrap:nowrap;gap:.6rem;justify-content:flex-end;margin-top:1rem;}",
      ".cbm-sg__btns .cbm-button{white-space:nowrap;flex:none;min-height:40px;padding:0 16px;font-size:14px;}",
      "@media (max-width:640px){.cbm-sg__btns{flex-direction:column;align-items:stretch}}",
    ].join("\n");
    if (!document.querySelector("style[data-cbm-sg]")) {
      var style = document.createElement("style");
      style.setAttribute("data-cbm-sg", "1");
      style.appendChild(document.createTextNode(css));
      document.head.appendChild(style);
    }
    var wrap = sgWrap = document.createElement("div");
    wrap.className = "cbm-sg";
    var card = document.createElement("div");
    card.className = "cbm-sg__card";
    card.setAttribute("role", "alertdialog");
    card.setAttribute("aria-modal", "true");
    card.setAttribute("aria-labelledby", "cbmSgTitle");
    var h = document.createElement("h2");
    h.id = "cbmSgTitle";
    var p1 = document.createElement("p"), p2 = document.createElement("p");
    var btns = document.createElement("div");
    btns.className = "cbm-sg__btns";
    function button(label, primary, onClick) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = primary ? "cbm-button" : "cbm-button cbm-button--secondary";
      b.textContent = label;
      b.addEventListener("click", onClick);
      btns.appendChild(b);
      return b;
    }
    var signInAgain = function () {
      var go = function () { location.href = "/" + (sgAppRoot() ? "?next=" + encodeURIComponent(sgAppRoot()) : ""); };
      if (!now) { go(); return; }
      // Signing out here switches the other tab back in its turn; tell it.
      var out = realFetch ? realFetch("/api/portal/logout", { method: "POST", credentials: "same-origin" }) : null;
      sgAnnounce(null);
      if (out && out.then) out.then(go, go); else go();
    };
    // Close this tab (Doug, 12-11-26, option A): close this tab and bring
    // the home page's tab forward, reloaded as whoever is signed in now. A
    // browser lets a page close only a tab a script opened (every
    // application opened from the home page); a tab it cannot close becomes
    // the home page instead. One tab cannot bring an arbitrary other tab to
    // the front, so the home page's tab, found by its name, is where the
    // member lands.
    var closeTab = function () {
      // The home page's own tab is never closed: it reloads as the person now signed in.
      if (window.name === "cbm-home") { location.href = "/"; return; }
      var home = null;
      try {
        if (window.opener && !window.opener.closed && window.opener.name === "cbm-home") home = window.opener;
      } catch (_) { home = null; }
      if (!home) {
        try {
          var w = window.open("", "cbm-home");
          var blank = true;
          try { blank = !w || !w.location.href || w.location.href === "about:blank"; } catch (_) { blank = false; }
          if (w && !blank) home = w;
          else if (w && blank) { try { w.close(); } catch (_) { /* none */ } }
        } catch (_) { home = null; }
      }
      if (home) {
        try { home.location.href = "/"; } catch (_) { /* another origin: leave it */ }
        try { home.focus(); } catch (_) { /* the browser decides */ }
      }
      window.close();
      setTimeout(function () { if (!window.closed) location.href = "/"; }, 300);
    };
    var first;
    if (now) {
      h.textContent = "This browser is now signed in as " + now.name;
      p1.textContent = "This page was opened for " + was + ". Someone signed in as " + now.name
        + " in another tab of this browser, so this page has stopped rather than act as the wrong person.";
      p2.textContent = "Nothing more was done here. Choose how to carry on.";
      first = button("Reload as " + now.name, true, function () { location.reload(); });
      button("Close this tab", false, closeTab);
      button("Sign in again as " + was, false, signInAgain);
    } else {
      h.textContent = "This browser was signed out";
      p1.textContent = "This page was opened for " + was + ", and this browser was signed out in another tab.";
      p2.textContent = "Nothing more was done here. Sign in again to carry on.";
      first = button("Sign in again", true, signInAgain);
      button("Close this tab", false, closeTab);
    }
    [h, p1, p2, btns].forEach(function (n) { card.appendChild(n); });
    wrap.appendChild(card);
    document.body.appendChild(wrap);
    try { first.focus(); } catch (_) {}
  }
  if (sgChannel) {
    sgChannel.onmessage = function (e) {
      var m = e && e.data;
      if (!m) return;
      if (m.type === "changed") {
        if (sgKnown && sgMe && (!m.person || m.person.id !== sgMe.id)) sgShow(m.person || null);
      } else if (m.type === "who") {
        // A tab stopped only by a sign-out still answers: a sign-in as
        // someone else would switch it again.
        if (sgStaffPage() && sgKnown && sgMe && (!sgShown || sgShownFor === null)) {
          try { sgChannel.postMessage({ type: "here", ask: m.ask, from: sgTab, person: sgMe }); } catch (_) {}
        }
      }
    };
  }
  // For the sign-in box: who the other open tabs of this browser belong to.
  function sgOtherTabs(waitMs) {
    return new Promise(function (resolve) {
      if (!window.BroadcastChannel) { resolve([]); return; }
      var ask = Math.random().toString(36).slice(2);
      var seen = [], ch;
      try { ch = new BroadcastChannel("cbm-signin"); } catch (_) { resolve([]); return; }
      ch.onmessage = function (e) {
        var m = e && e.data;
        if (m && m.type === "here" && m.ask === ask && m.from !== sgTab && m.person) seen.push(m.person);
      };
      try { ch.postMessage({ type: "who", ask: ask }); } catch (_) {}
      setTimeout(function () { try { ch.close(); } catch (_) {} resolve(seen); }, waitMs || 300);
    });
  }
  // --- the terms at sign-in (TERMS_AT_SIGN_IN; core/terms.py, UI-19) --------
  // While the switch is on, a staff answer says whether the person still has to
  // accept the terms (X-CBM-Terms: required, or clear). "required" loads
  // terms.js, which covers the page until they do. Staff pages only, and never
  // the central services, which people of every chapter use. With the switch
  // off no answer says anything, so nothing here acts.
  // A page that had any staff answer before the terms were owed was in use, and
  // may hold typing: terms.js uncovers it afterwards and never reloads it. That
  // is noted with the switch off too, for a page opened before it went on.
  var TM_NOT_USE = /\/api\/(client-errors|portal\/(terms|login|forgot-password)|([^/]+\/)?logout)/;
  var tmAsked = false;
  var tm = window.CBMTerms = {
    worked: false,     // this page was already in use before the terms were owed
    send: function (url, opts) { return tmFetch(url, opts); },   // below header.js: no sign-in pop-up
  };
  var tmFetch = null;
  function tmNote(get, path, status) {
    var says = get("X-CBM-Terms");
    // An administrator whose acceptance the CRM would not store: System
    // Settings alone stays open to them, uncovered.
    if (says === "settings") { if (sgAppRoot() === "/setup/") return; says = "required"; }
    if (says !== "required" && !tmAsked && status >= 200 && status < 300
        && path.indexOf("/api/") >= 0 && !TM_NOT_USE.test(path)) tm.worked = true;
    if (says !== "required" || tmAsked || !sgStaffPage() || window.top !== window
        || sgAppRoot() === "/central/") return;
    tmAsked = true;
    var s = document.createElement("script");
    s.src = "/shared/terms.js";
    // Not loaded: the next answer tries again. The server refuses meanwhile.
    s.onerror = function () { s.remove(); tmAsked = false; };
    document.head.appendChild(s);
  }
  tm.again = function () { tmAsked = false; };   // the cover is gone: watch again

  window.CBMSigninGuard = {
    me: function () { return sgMe; },
    otherTabs: sgOtherTabs,
    announce: sgAnnounce,
  };
  function sgSends(path) {
    return !!(path && path !== REPORT_PATH && sgKnown && sgMe && sgMe.id && sgStaffPage());
  }

  if (window.fetch) {
    var wrappedFetch = window.fetch;
    window.fetch = function (input, init) {
      var untrack = track();
      var done = attach();
      var started = Date.now();
      var method = String((init && init.method) || (input && input.method) || "GET").toUpperCase();
      var path = pathOf(input && input.url ? input.url : input);
      var reqId = path && path !== REPORT_PATH ? newId() : "";
      var sentText = "";
      if (reqId && !SKIP_BODIES.test(path)) {
        try { sentText = bodyText(init && init.body, "", path); } catch (_) { sentText = ""; }
      }
      if (reqId || sgSends(path)) {
        try {
          var hs = new Headers((init && init.headers) || (input && input.headers) || undefined);
          if (sgSends(path)) hs.set("X-CBM-As-User", sgMe.id);
          if (reqId) hs.set("X-CBM-Request-Id", reqId);
          var copy = {};
          if (init) for (var k in init) copy[k] = init[k];
          copy.headers = hs;
          init = copy;
        } catch (_) { /* a header we cannot add: the server lets it through */ }
      }
      var out;
      try {
        out = init === undefined ? wrappedFetch.call(this, input) : wrappedFetch.call(this, input, init);
      } catch (err) {
        if (done) done();
        untrack();
        throw err;
      }
      if (out && out.then) out.then(untrack, untrack); else untrack();
      if (done && out && out.then) {
        // Settle on BOTH outcomes; never swallow the result or the rejection.
        out.then(done, done);
      } else if (done) {
        done();
      }
      if (out && out.then) watch(out, method, path, started, reqId, sentText);
      if (path && out && out.then) {
        // Registered before the caller's own handlers, so the clone is taken
        // before anyone reads the body.
        out.then(function (resp) {
          if (!resp || !resp.headers) return;
          sgNote(function (n) { return resp.headers.get(n); });
          tmNote(function (n) { return resp.headers.get(n); }, path, resp.status);
          if (resp.status === 409) {
            var copy = resp.clone();
            sgRefused(409, function () { return copy.json(); });
          }
        }, function () {});
      }
      return out;
    };
    tmFetch = window.fetch.bind(window);
  }

  if (window.XMLHttpRequest) {
    var realOpen = window.XMLHttpRequest.prototype.open;
    window.XMLHttpRequest.prototype.open = function (method, url) {
      this._cbmMethod = String(method || "GET").toUpperCase();
      this._cbmPath = pathOf(url);
      return realOpen.apply(this, arguments);
    };
    var realSend = window.XMLHttpRequest.prototype.send;
    window.XMLHttpRequest.prototype.send = function () {
      var done = attach();
      var xhr = this, started = Date.now();
      if (sgSends(xhr._cbmPath)) {
        try { xhr.setRequestHeader("X-CBM-As-User", sgMe.id); } catch (_) {}
      }
      var xid = xhr._cbmPath && xhr._cbmPath !== REPORT_PATH ? newId() : "";
      var xsent = "";
      if (xid) {
        try { xhr.setRequestHeader("X-CBM-Request-Id", xid); } catch (_) {}
        if (!SKIP_BODIES.test(xhr._cbmPath)) { try { xsent = bodyText(arguments[0], "", xhr._cbmPath); } catch (_) {} }
      }
      if (xhr._cbmPath) {
        xhr.addEventListener("load", function () {
          sgNote(function (n) { return xhr.getResponseHeader(n); });
          tmNote(function (n) { return xhr.getResponseHeader(n); }, xhr._cbmPath, xhr.status);
          sgRefused(xhr.status, function () {
            return new Promise(function (ok) { ok(JSON.parse(xhr.responseText || "null")); });
          });
        });
      }
      this.addEventListener("loadend", track());
      if (done) {
        // loadend fires for success, error, abort and timeout alike.
        this.addEventListener("loadend", done);
      }
      if (xhr._cbmPath && xhr._cbmPath !== REPORT_PATH) {
        xhr.addEventListener("loadend", function () {
          var text = "", type = "";
          try {
            type = xhr.getResponseHeader("content-type") || "";
            if ((!xhr.responseType || xhr.responseType === "text") && /json|text/i.test(type)) text = xhr.responseText || "";
          } catch (_) {}
          var ms = Date.now() - started;
          noteRequest(xhr._cbmMethod, xhr._cbmPath, xhr.status, ms, xid, xhr.status >= 400 ? messageOf(text) : "");
          keepBody({ t: Date.now(), id: xid, method: xhr._cbmMethod, url: xhr._cbmPath, status: xhr.status, ms: ms,
                     sent: xsent, received: text ? bodyText(text, type) : (type ? "(" + type.split(";")[0] + " answer, not kept)" : "") });
        });
        xhr.addEventListener("error", function () {
          report({ kind: "network", method: xhr._cbmMethod, url: xhr._cbmPath, status: 0,
                   ms: Date.now() - started, message: "The request got no answer" });
        });
        xhr.addEventListener("timeout", function () {
          report({ kind: "timeout", method: xhr._cbmMethod, url: xhr._cbmPath, status: 0,
                   ms: Date.now() - started, message: "The request timed out" });
        });
        xhr.addEventListener("load", function () {
          if (xhr.status >= 500) {
            report({ kind: "http", method: xhr._cbmMethod, url: xhr._cbmPath, status: xhr.status,
                     ms: Date.now() - started, message: xhr.statusText || "" });
          }
        });
      }
      return realSend.apply(this, arguments);
    };
  }

  // A page that opens after a broken connection sends what the last one queued.
  setTimeout(flushQueue, 2000);

  // --- request timeout -----------------------------------------------------
  // A request that hangs forever is what made a save look like it had failed
  // (no spinner, no end, nothing to cancel) — the user then acted again. The
  // sessions app has its own tailored timeout (its message can promise no
  // duplicate, because its creates carry an idempotency token); this is the
  // shared one for every other app's api() helper. AbortController aborts a
  // stuck request so it ends in a readable message instead of silence.
  //
  //   var resp = await CBMBusy.fetch(url, opts);   // 60s default
  //
  // Calls the busy-wrapped window.fetch, so the spinner still applies. Throws a
  // timeout Error (``.timeout === true``, ``.status === 0``) that propagates
  // out of api() to the caller's catch, exactly as a network error does today.
  var DEFAULT_TIMEOUT_MS = 60000;

  function fetchWithTimeout(url, opts, timeoutMs) {
    opts = opts || {};
    timeoutMs = timeoutMs || DEFAULT_TIMEOUT_MS;
    // No AbortController, or the caller supplied its own signal => don't
    // interfere; just pass through (still spinner-wrapped).
    if (!window.AbortController || opts.signal) return window.fetch(url, opts);
    var ctl = new AbortController();
    opts.signal = ctl.signal;
    var timedOut = false;
    var timer = setTimeout(function () { timedOut = true; ctl.abort(); }, timeoutMs);
    return window.fetch(url, opts).then(
      function (resp) { clearTimeout(timer); return resp; },
      function (err) {
        clearTimeout(timer);
        if (timedOut) {
          var e = new Error(
            "The server took too long to respond. Nothing you typed has been "
            + "lost — check whether your change was saved before trying again."
          );
          e.status = 0;
          e.timeout = true;
          throw e;
        }
        throw err;
      }
    );
  }

  // --- a grid or panel loading --------------------------------------------
  // Doug's ruling 10-27-26: "Should always show a spinning icon while another
  // page or function is loading" (prds/shared-grid-plan.md).
  //
  //   CBMBusy.loading(gridBox, api("/lists"));   // spinner until it settles
  //   var stop = CBMBusy.loading(panel); ...; stop();
  //
  // Returns the promise it was given (so it can be awaited in place), or a
  // stop function. Visual only: nothing is disabled.
  function loading(el, promise) {
    if (!el || !el.classList) return promise || function () {};
    injectCss();
    el.classList.add("cbm-loading");
    el.setAttribute("aria-busy", "true");
    var count = (el._cbmLoading || 0) + 1;
    el._cbmLoading = count;
    var stopped = false;
    function stop() {
      if (stopped) return;
      stopped = true;
      el._cbmLoading = (el._cbmLoading || 1) - 1;
      if (el._cbmLoading <= 0) { el.classList.remove("cbm-loading"); el.removeAttribute("aria-busy"); }
    }
    if (promise && promise.then) { promise.then(stop, stop); return promise; }
    return stop;
  }

  // --- a link that opens another page --------------------------------------
  // Runs after the page's own handlers (bubble phase). Same tab: the spinner
  // stays until the browser leaves. A new tab, or a link the page handled
  // itself (window.open): a moment, so the press is seen.
  function opensPage(a, e) {
    var href = a.getAttribute("href");
    if (!href || href.charAt(0) === "#" || /^(javascript|mailto|tel|sms|data|blob):/i.test(href) || a.hasAttribute("download")) return false;
    if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return false;
    try {
      var u = new URL(a.href, location.href);
      if (!/^https?:$/.test(u.protocol)) return false;
      var here = location.href.split("#")[0];
      if (u.href.split("#")[0] === here && !a.target) return false;   // a hash on this page
    } catch (_) { return false; }
    return true;
  }
  document.addEventListener("click", function (e) {
    var a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
    if (!a || !opensPage(a, e)) return;
    var stop = start(a);
    if (!a.classList.contains("cbm-button")) {
      // An inline link keeps its size: the spinner sits after the text.
      a.classList.remove("cbm-busy");
      a.classList.add("cbm-busy-link");
      stop = function () { a.classList.remove("cbm-busy-link"); };
    }
    var sameTab = !e.defaultPrevented && (!a.target || a.target === "_self");
    setTimeout(stop, sameTab ? 20000 : 1200);
    if (sameTab) window.addEventListener("pagehide", stop, { once: true });
  });

  // A button whose request is running stays live (UI-8): a second press starts
  // nothing and says so (#147). hold(btn) marks it and returns the release;
  // held(btn, tell) answers true, and calls tell, while it is marked.
  var holding = [];
  function hold(btn) {
    holding.push(btn);
    btn.setAttribute("aria-busy", "true");
    return function release() {
      var i = holding.indexOf(btn);
      if (i >= 0) holding.splice(i, 1);
      if (holding.indexOf(btn) < 0) btn.removeAttribute("aria-busy");
    };
  }
  function held(btn, tell) {
    if (holding.indexOf(btn) < 0) return false;
    if (tell) tell();
    return true;
  }

  window.CBMBusy = { start: start, fetch: fetchWithTimeout, loading: loading };
  window.CBMBusy.hold = hold;
  window.CBMBusy.held = held;
  window.CBMBusy.recentFailures = recentFailures;
  window.CBMBusy.recentRequests = recentRequests;
  window.CBMBusy.recentBodies = recentBodies;
  window.CBMBusy.recentActions = recentActions;
  window.CBMBusy.recentConsole = recentConsole;
  window.CBMBusy.lastField = lastField;
  window.CBMBusy.ownUi = ownUi;
  window.CBMBusy.hideLinks = hideLinks;
  window.CBMBusy.pageAgeMs = pageAgeMs;
})();
