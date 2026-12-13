/* CBMCopy — a double-click copies the data (UI-STANDARDS.md UI-21;
 * prds/ui-standards-build-plan.md phase 4). Loaded while UI_GRIDS is on, with
 * format.js for the copied formats.
 *
 * Outside a form in edit mode and outside a grid, a double-click:
 * - on a value copies the value, as shown, in full;
 * - on its label copies the value (dt -> dd, *-l -> *-v, *__label -> next);
 * - on a section or panel title copies the section as "Label: value" lines.
 * Dates copy as 12/09/2026 (with " 2:30 PM" when timed), phone numbers as
 * (216) 555-0123, email addresses bare, street addresses one part per line
 * (as formatted text too). A brief "Copied" mark shows; a refusal by the
 * browser says so in a pop-up. Labels carry the tooltip "Double-click to
 * copy". A page may exempt an element with data-cbm-nocopy.
 */
(function () {
  "use strict";
  if (window.CBMCopy) return;

  var LABEL_SEL = "dt, .cbm-label, [class$='-l'], [class*='-l '], [class$='__label'], [class*='__label '], " +
                  "[class$='__lab'], [class$='__q'], [class$='-label'], [class$='__key']";
  var TITLE_SEL = ".cbm-panel__title, [class$='__facts-h'], [class$='__title'], .cbm-dlg__title";
  var SKIP_SEL = "input, textarea, select, button, [contenteditable=''], [contenteditable='true'], " +
                 "table tbody, table thead, .cbm-hdr, [data-cbm-nocopy], .cbm-grid__status, " +
                 "nav, [role='menu'], [role='tab'], [role='tablist']";

  function text(n) { return (n && (n.getAttribute && n.getAttribute("title") && /…$/.test(n.textContent.trim())
    ? n.getAttribute("title") : n.textContent) || "").replace(/\s+\n/g, "\n").trim(); }

  function inEditForm(n) {
    var lab = n.closest && n.closest("label");
    if (lab && (lab.control || lab.querySelector("input, select, textarea"))) return true;
    var f = n.closest && n.closest("form");
    return !!(f && f.querySelector("input:not([type=hidden]):not([readonly]), textarea:not([readonly]), select"));
  }

  // The value a label names.
  function valueFor(label) {
    if (label.tagName === "DT") {
      var dd = label.nextElementSibling;
      while (dd && dd.tagName !== "DD") dd = dd.nextElementSibling;
      return dd;
    }
    var cls = label.className && String(label.className).split(/\s+/).filter(function (c) {
      return /-l$|__label$|__lab$|__q$|-label$|__key$/.test(c);
    })[0];
    if (cls) {
      var guess = cls.replace(/-l$/, "-v").replace(/__label$/, "__value").replace(/__lab$/, "__val")
        .replace(/__q$/, "__a").replace(/-label$/, "-value").replace(/__key$/, "__value");
      var p = label.parentElement;
      var m = p && p.querySelector("." + guess.replace(/([^\w-])/g, "\\$1"));
      if (m) return m;
    }
    return label.nextElementSibling;
  }

  function looksLikeAddress(n) {
    return !!(n.closest && n.closest("address, [class*='address'], [class*='Address']"));
  }

  // The copied form of one value (UI-21).
  function shape(node, raw) {
    var F = window.CBMFormat;
    var link = node.querySelector ? node.querySelector("a[href^='mailto:']") : null;
    if (node.tagName === "A" && /^mailto:/.test(node.getAttribute("href") || "")) link = node;
    if (link) return { text: link.getAttribute("href").replace(/^mailto:/, "").split("?")[0] };
    var s = raw.replace(/\s*✓$/, "").trim();
    if (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(s)) return { text: s };
    if (F && /^\+?[\d\s().-]{10,}$/.test(s) && s.replace(/\D/g, "").length >= 10) return { text: F.phone(s) };
    if (F) {
      var shown = /^(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun), )?(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}, \d{4}(?:,? \d{1,2}:\d{2}\s?[AP]M)?$/i;
      if (shown.test(s) || /^\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}(:\d{2})?)?$/.test(s)) {
        var d = F.toDate(s.replace(/^(Mon|Tue|Wed|Thu|Fri|Sat|Sun), /, "").replace(/, (\d{1,2}:)/, " $1"));
        if (d) return { text: /\d:\d\d/.test(s) ? F.copyDateTime(d) : F.copyDate(d) };
      }
    }
    if (looksLikeAddress(node)) {
      var lines = (node.innerText || s).split(/\n|,\s*(?=[A-Z][a-z]+,?\s+[A-Z]{2}\s+\d{5})/)
        .map(function (l) { return l.trim(); }).filter(Boolean);
      var esc = function (t) { return t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); };
      return { text: lines.join("\n"), html: lines.map(esc).join("<br>") };
    }
    return { text: s };
  }

  // A section: every label and its value inside it, "Label: value" per line.
  function sectionText(title) {
    var box = title.closest(".cbm-panel, section, [class$='__facts'], .cbm-dlg__body, .cbm-dlg") || title.parentElement;
    if (title.matches("[class$='__facts-h']")) {
      var rows = [], n = title.nextElementSibling;
      while (n && !n.matches("[class$='__facts-h']")) { rows.push(n); n = n.nextElementSibling; }
      box = { querySelectorAll: function (sel) {
        var out = [];
        rows.forEach(function (r) { if (r.matches(sel)) out.push(r); out.push.apply(out, r.querySelectorAll(sel)); });
        return out;
      } };
    }
    var lines = [];
    Array.prototype.forEach.call(box.querySelectorAll(LABEL_SEL), function (l) {
      var v = valueFor(l);
      if (!v) return;
      var lt = text(l), vt = shape(v, text(v)).text.replace(/\n/g, ", ");
      if (lt && vt) lines.push(lt.replace(/:$/, "") + ": " + vt);
    });
    return lines.length ? { text: lines.join("\n") } : null;
  }

  function mark(node) {
    node.classList.add("cbm-copied");
    setTimeout(function () { node.classList.remove("cbm-copied"); }, 1100);
  }
  function fail() {
    if (window.CBMDialog) window.CBMDialog.message({ title: "Copy", text: "Your browser did not allow the copy. Select the text and copy it by hand." });
  }
  function write(item, node) {
    var cb = navigator.clipboard;
    if (!cb) { fail(); return; }
    var p;
    if (item.html && window.ClipboardItem && cb.write) {
      p = cb.write([new ClipboardItem({
        "text/plain": new Blob([item.text], { type: "text/plain" }),
        "text/html": new Blob([item.html], { type: "text/html" }),
      })]);
    } else {
      p = cb.writeText(item.text);
    }
    p.then(function () { mark(node); }, fail);
  }

  function onDouble(ev) {
    var t = ev.target;
    if (!t || t.nodeType !== 1 || t.closest(SKIP_SEL) || inEditForm(t)) return;
    var title = t.closest(TITLE_SEL);
    var item = null, node = null;
    if (title) { item = sectionText(title); node = title; }
    if (!item) {
      var label = t.closest(LABEL_SEL);
      if (label) {
        var v = valueFor(label);
        if (v && text(v)) { item = shape(v, text(v)); node = label; }
      }
    }
    if (!item) {
      var link = t.closest("a");
      if (link && !/^mailto:/.test(link.getAttribute("href") || "")) return; // a link copies through its label
      node = t;
      var raw = text(t);
      if (!raw || raw.length > 4000) return;
      item = shape(t, raw);
    }
    if (!item || !item.text) return;
    ev.preventDefault();
    var sel = window.getSelection && window.getSelection();
    if (sel) sel.removeAllRanges();
    write(item, node);
  }

  // The tooltip on every label (UI-21: the member is told).
  function tipLabels(root) {
    Array.prototype.forEach.call((root || document).querySelectorAll(LABEL_SEL), function (l) {
      if (!l.hasAttribute("title") && !l.closest(SKIP_SEL) && !inEditForm(l)) l.setAttribute("title", "Double-click to copy");
    });
  }

  function start() {
    document.addEventListener("dblclick", onDouble);
    tipLabels(document);
    var pending = false;
    new MutationObserver(function () {
      if (pending) return;
      pending = true;
      setTimeout(function () { pending = false; tipLabels(document); }, 300);
    }).observe(document.body, { childList: true, subtree: true });
    var css = document.createElement("style");
    css.textContent = ".cbm-copied{position:relative;outline:2px solid #1D6B34;outline-offset:2px;border-radius:3px}" +
      ".cbm-copied::after{content:'Copied';position:absolute;left:0;top:-1.6em;background:#1D6B34;color:#fff;" +
      "font-size:12px;font-weight:600;padding:1px 6px;border-radius:4px;white-space:nowrap;z-index:5}";
    document.head.appendChild(css);
  }

  window.CBMCopy = { shape: shape, valueFor: valueFor };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
