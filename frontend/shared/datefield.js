/* CBMDateField — the shared date-only control (UI-STANDARDS.md UI-11, UI-32,
 * UI-34; v0.436.0). Loaded with the grids, copying and formats (UI_GRIDS).
 *
 * Every <input type="date"> on a staff or mentor page is enhanced in place:
 * the browser's own date box is hidden and a text box shows the date in the
 * member's format (Dec 9, 2026), with a calendar that opens on a click, on
 * the calendar button, or on Alt+ArrowDown. A date typed by hand is read in
 * any common form (12/9/2026, 2026-12-09, Dec 9 2026, 9 December 2026).
 *
 * The original input stays in the page and keeps the value as YYYY-MM-DD, so
 * a page that reads or sets `.value`, or listens for input and change, works
 * unchanged. A page that sets `.value` itself is followed.
 *
 *   CBMDateField.enhance(input)   enhance one input (done for every date input)
 *   CBMDateField.parse(text)      "YYYY-MM-DD" or null
 */
(function () {
  "use strict";
  if (window.CBMDateField) return;

  var MONTHS = ["January", "February", "March", "April", "May", "June", "July",
                "August", "September", "October", "November", "December"];
  var SHORT = MONTHS.map(function (m) { return m.slice(0, 3); });
  var DAYS = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"];
  var native = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value");

  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function iso(y, m, d) { return y + "-" + pad(m + 1) + "-" + pad(d); }
  function fromIso(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || "");
    if (!m) return null;
    var d = new Date(+m[1], +m[2] - 1, +m[3]);
    return d.getMonth() === +m[2] - 1 ? d : null;
  }
  function shown(s) {
    if (!s) return "";
    if (window.CBMFormat && window.CBMFormat.date) return window.CBMFormat.date(s);
    var d = fromIso(s);
    return d ? SHORT[d.getMonth()] + " " + d.getDate() + ", " + d.getFullYear() : s;
  }
  function monthOf(word) {
    var w = String(word).slice(0, 3).toLowerCase();
    for (var i = 0; i < 12; i++) if (SHORT[i].toLowerCase() === w) return i;
    return -1;
  }
  function valid(y, m, d) {
    if (y < 100) y += 2000;
    var t = new Date(y, m, d);
    return t.getFullYear() === y && t.getMonth() === m && t.getDate() === d ? iso(y, m, d) : null;
  }
  // A date typed by hand, in any common form; null when it is not a date.
  function parse(text) {
    var s = String(text || "").trim().replace(/,/g, " ").replace(/\s+/g, " ");
    if (!s) return null;
    var m;
    if ((m = /^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$/.exec(s))) return valid(+m[1], +m[2] - 1, +m[3]);
    if ((m = /^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$/.exec(s))) return valid(+m[3], +m[1] - 1, +m[2]);
    if ((m = /^([A-Za-z]+)\.? (\d{1,2}) (\d{2,4})$/.exec(s)) && monthOf(m[1]) >= 0) return valid(+m[3], monthOf(m[1]), +m[2]);
    if ((m = /^(\d{1,2}) ([A-Za-z]+)\.? (\d{2,4})$/.exec(s)) && monthOf(m[2]) >= 0) return valid(+m[3], monthOf(m[2]), +m[1]);
    return null;
  }

  var openPop = null, seq = 0;
  function closeOpen() { if (openPop) { openPop.close(); openPop = null; } }
  document.addEventListener("click", function (e) {
    if (openPop && !openPop.wrap.contains(e.target)) closeOpen();
  });
  // One of the calendar and the time grid (datetime.js) is open at a time.
  document.addEventListener("cbm-pop-open", function (e) { if (e.detail !== "date") closeOpen(); });
  // Escape closes an open calendar and nothing else, wherever the keyboard
  // is: taken before the handler of a pop-up around the field (UI-18).
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape" || !openPop) return;
    var wrap = openPop.wrap, seen = wrap.getClientRects().length;
    closeOpen();
    if (!seen) return;
    e.preventDefault();
    e.stopPropagation();
    wrap.querySelector(".cbm-date__box").focus();
  }, true);

  function enhance(input) {
    if (!input || input.dataset.cbmDate || input.type !== "date") return;
    input.dataset.cbmDate = "1";
    var wrap = document.createElement("span");
    wrap.className = "cbm-date";
    var box = document.createElement("input");
    box.type = "text";
    box.className = "cbm-date__box " + (input.className || "");
    box.autocomplete = "off";
    box.placeholder = "Choose a date";
    box.id = (input.id || "cbm-date-" + (++seq)) + "-shown";
    // The field's label names the box: one pointing at the input, one around
    // it, or one standing just before it in the same field.
    var label = input.id && document.querySelector('label[for="' + input.id + '"]');
    if (!label) label = input.closest("label");
    if (!label && input.parentNode) {
      var lone = input.parentNode.querySelector(":scope > label");
      if (lone && !lone.htmlFor && !lone.querySelector("input, select, textarea")) label = lone;
    }
    if (label && label.tagName === "LABEL" && !label.contains(input)) label.htmlFor = box.id;
    box.setAttribute("aria-label", input.getAttribute("aria-label") || (label ? label.textContent.trim() : "Date"));
    if (input.required) { box.required = true; input.required = false; }
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "cbm-date__btn";
    btn.setAttribute("aria-label", "Choose a date");
    btn.textContent = "▦";
    var pop = document.createElement("div");
    pop.className = "cbm-date__pop";
    pop.setAttribute("role", "dialog");
    pop.setAttribute("aria-label", "Choose a date");
    pop.hidden = true;
    var err = document.createElement("span");
    err.className = "cbm-date__err";
    err.setAttribute("role", "status");
    err.hidden = true;
    // The control takes the width the browser's date box had: the whole line
    // when that box filled it, its own width otherwise.
    var cs = window.getComputedStyle(input);
    var parentW = input.parentNode && input.parentNode.clientWidth;
    if (cs.display === "block" || /%$/.test(cs.width) ||
        (input.offsetWidth && parentW && input.offsetWidth >= parentW - 4)) {
      wrap.classList.add("cbm-date--full");
    }
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);
    wrap.appendChild(box);
    wrap.appendChild(btn);
    wrap.appendChild(pop);
    wrap.appendChild(err);
    input.classList.add("cbm-date__native");

    function current() { return native.get.call(input); }
    function refresh(force) {
      if (force || document.activeElement !== box) box.value = shown(current());
      box.disabled = input.disabled;
      box.readOnly = input.readOnly;
      // Never a greyed-out button: a date that cannot be changed has none.
      btn.hidden = input.disabled || input.readOnly;
      box.removeAttribute("aria-invalid");
      err.hidden = true;
    }
    // A page that sets .value itself is followed.
    Object.defineProperty(input, "value", {
      configurable: true,
      get: function () { return native.get.call(this); },
      set: function (v) { native.set.call(this, v); refresh(true); },
    });
    function set(v) {
      if (current() === (v || "")) { refresh(); return; }
      native.set.call(input, v || "");
      refresh(true);
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }

    var view = null, focusDay = null;
    function inRange(s) {
      return (!input.min || s >= input.min) && (!input.max || s <= input.max);
    }
    // The month's name and its arrows are made once and stay on the page. An
    // arrow that redrew itself left the page in the middle of its own click,
    // which then read as a click outside and closed the calendar (12-23-26).
    var head = document.createElement("div");
    head.className = "cbm-date__head";
    var prev = document.createElement("button"); prev.type = "button"; prev.className = "cbm-date__nav";
    prev.textContent = "‹"; prev.setAttribute("aria-label", "Previous month");
    var next = document.createElement("button"); next.type = "button"; next.className = "cbm-date__nav";
    next.textContent = "›"; next.setAttribute("aria-label", "Next month");
    var title = document.createElement("span"); title.className = "cbm-date__title";
    title.setAttribute("aria-live", "polite");
    prev.addEventListener("click", function () { view = new Date(view.getFullYear(), view.getMonth() - 1, 1); draw(); });
    next.addEventListener("click", function () { view = new Date(view.getFullYear(), view.getMonth() + 1, 1); draw(); });
    head.appendChild(prev); head.appendChild(title); head.appendChild(next);
    pop.appendChild(head);
    function draw() {
      while (head.nextSibling) pop.removeChild(head.nextSibling);
      title.textContent = MONTHS[view.getMonth()] + " " + view.getFullYear();
      var grid = document.createElement("div");
      grid.className = "cbm-date__grid";
      grid.setAttribute("role", "grid");
      DAYS.forEach(function (d) { var h = document.createElement("span"); h.className = "cbm-date__dow"; h.textContent = d; grid.appendChild(h); });
      var first = new Date(view.getFullYear(), view.getMonth(), 1).getDay();
      for (var i = 0; i < first; i++) grid.appendChild(document.createElement("span"));
      var days = new Date(view.getFullYear(), view.getMonth() + 1, 0).getDate();
      var today = new Date(), todayIso = iso(today.getFullYear(), today.getMonth(), today.getDate());
      for (var day = 1; day <= days; day++) {
        (function (day) {
          var s = iso(view.getFullYear(), view.getMonth(), day);
          var b = document.createElement("button");
          b.type = "button"; b.className = "cbm-date__day"; b.textContent = day;
          b.dataset.date = s;
          b.setAttribute("aria-label", shown(s));
          if (s === current()) { b.classList.add("is-picked"); b.setAttribute("aria-pressed", "true"); }
          if (s === todayIso) b.classList.add("is-today");
          if (!inRange(s)) { b.classList.add("is-out"); b.setAttribute("aria-disabled", "true"); }
          b.tabIndex = s === focusDay ? 0 : -1;
          b.addEventListener("click", function () {
            if (!inRange(s)) { say(rangeText()); return; }
            set(s); close(); box.focus();
          });
          grid.appendChild(b);
        })(day);
      }
      pop.appendChild(grid);
      var foot = document.createElement("div");
      foot.className = "cbm-date__foot";
      var t = document.createElement("button"); t.type = "button"; t.className = "cbm-date__act"; t.textContent = "Today";
      t.addEventListener("click", function () {
        if (!inRange(todayIso)) { say(rangeText()); return; }
        set(todayIso); close(); box.focus();
      });
      var c = document.createElement("button"); c.type = "button"; c.className = "cbm-date__act"; c.textContent = "Clear";
      c.addEventListener("click", function () { set(""); close(); box.focus(); });
      foot.appendChild(t); foot.appendChild(c);
      pop.appendChild(foot);
      var note = document.createElement("div");
      note.className = "cbm-date__note"; note.setAttribute("role", "status"); note.hidden = true;
      pop.appendChild(note);
    }
    function rangeText() {
      if (input.min && input.max) return "Choose a date from " + shown(input.min) + " to " + shown(input.max) + ".";
      if (input.min) return "Choose a date on or after " + shown(input.min) + ".";
      return "Choose a date on or before " + shown(input.max) + ".";
    }
    function say(text) {
      var n = pop.querySelector(".cbm-date__note");
      if (n) { n.textContent = text; n.hidden = false; }
    }
    function focusOn(s) {
      var d = fromIso(s);
      if (!d) return;
      if (d.getMonth() !== view.getMonth() || d.getFullYear() !== view.getFullYear()) {
        view = new Date(d.getFullYear(), d.getMonth(), 1);
      }
      focusDay = s;
      draw();
      var b = pop.querySelector('[data-date="' + s + '"]');
      if (b) b.focus();
    }
    function open() {
      if (input.disabled || input.readOnly) return;
      closeOpen();
      document.dispatchEvent(new CustomEvent("cbm-pop-open", { detail: "date" }));
      var d = fromIso(current()) || new Date();
      view = new Date(d.getFullYear(), d.getMonth(), 1);
      focusDay = iso(d.getFullYear(), d.getMonth(), d.getDate());
      draw();
      pop.hidden = false;
      openPop = { wrap: wrap, close: close };
    }
    function close() {
      pop.hidden = true;
      if (openPop && openPop.wrap === wrap) openPop = null;
    }
    pop.addEventListener("keydown", function (e) {
      var at = e.target.dataset && e.target.dataset.date;
      if (e.key === "Escape") { e.preventDefault(); close(); box.focus(); return; }
      if (!at) return;
      var d = fromIso(at), step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[e.key];
      if (step) {
        e.preventDefault();
        var n = new Date(d.getFullYear(), d.getMonth(), d.getDate() + step);
        focusOn(iso(n.getFullYear(), n.getMonth(), n.getDate()));
      }
    });
    btn.addEventListener("click", function (e) { e.stopPropagation(); if (pop.hidden) open(); else close(); });
    box.addEventListener("click", function (e) { e.stopPropagation(); if (pop.hidden) open(); });
    box.addEventListener("keydown", function (e) {
      if ((e.altKey && e.key === "ArrowDown") || (e.key === "ArrowDown" && pop.hidden)) {
        e.preventDefault(); open();
        var b = pop.querySelector(".cbm-date__day[tabindex='0']");
        if (b) b.focus();
      } else if (e.key === "Escape" && !pop.hidden) { e.preventDefault(); close(); }
      // Enter confirms the typed date and nothing more: inside a pop-up it
      // must not also press the pop-up's Save (found 12-11-26, when a typed
      // date was saved by the Enter that confirmed it).
      else if (e.key === "Enter") { e.preventDefault(); e.stopPropagation(); commit(); }
    });
    function commit() {
      var text = box.value.trim();
      if (!text) { set(""); return; }
      var v = parse(text);
      if (v && inRange(v)) { set(v); box.value = shown(v); err.hidden = true; }
      else {
        box.setAttribute("aria-invalid", "true");
        err.textContent = v ? rangeText() : "Enter a date such as Dec 9, 2026 or 12/9/2026.";
        err.hidden = false;
      }
    }
    box.addEventListener("blur", function () { setTimeout(function () { if (document.activeElement !== box && !pop.contains(document.activeElement)) commit(); }, 0); });
    box.addEventListener("focus", function () { box.removeAttribute("aria-invalid"); err.hidden = true; });
    new MutationObserver(function () { refresh(); }).observe(input, { attributes: true, attributeFilter: ["disabled", "readonly", "min", "max"] });
    refresh();
  }

  function sweep(root) {
    Array.prototype.forEach.call((root || document).querySelectorAll('input[type="date"]:not([data-cbm-date])'), enhance);
  }
  function start() {
    // Staff and mentor pages only (they load textsize.js); public pages keep theirs.
    if (!document.querySelector('script[src*="textsize.js"]')) return;
    sweep();
    new MutationObserver(function (records) {
      for (var i = 0; i < records.length; i++) {
        if (records[i].addedNodes.length) { sweep(); return; }
      }
    }).observe(document.body, { childList: true, subtree: true });
  }

  window.CBMDateField = { enhance: enhance, parse: parse };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
