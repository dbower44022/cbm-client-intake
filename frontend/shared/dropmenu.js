/* CBMDropMenu — the one text drop-down of the UI standards (UI-30's header
 * drop-downs, UI-38's Options ▾ on a home page panel and on a grid's toolbar).
 *
 * Moved here from portal/frontend/home.js on 12-14-26 so that a panel's
 * Options ▾ and a grid's Options ▾ are one piece of code (prds/
 * grid-standard-plan.md, GS7). The home page passes its own class names, so
 * its markup and look are unchanged; every other page takes the defaults,
 * styled in /shared/gridbar.css.
 *
 *   var d = CBMDropMenu.shell("Options", "someId", fill, classes);
 *     d.wrap  the element to place     d.btn   the button (text and a small arrow)
 *     d.menu  the empty menu           d.fill  runs each time the menu opens
 *     d.open(byKeyboard)  d.shut()  d.pick()   (close, keyboard back on the button)
 *   CBMDropMenu.item(d, "Clear sort", run);            // a plain item
 *   CBMDropMenu.item(d, "Include archived", run, true); // a choice, ticked while on
 *   CBMDropMenu.line(d);                               // a ruled line between groups
 *   var g = CBMDropMenu.group(d, "Grid");              // a named group (the name is spoken,
 *   CBMDropMenu.item(d, "Clear sort", run, undefined, g);   // never shown); items go into it
 *   CBMDropMenu.tell("Title", "A sentence.");          // a message pop-up (UI-18)
 *   CBMDropMenu.under(btn, menu);  // place a page's own menu, fixed to the window, under its button
 *   CBMDropMenu.fit(menu, btn);    // move an open menu so all of it is inside the window
 *
 * Every menu opens where all of it can be seen (#153): under its button, else
 * above it, and never past a side. A page that draws its own menu gets this
 * too, with no call: after a click or a key press, every open element with
 * role="menu", or marked data-cbm-menu, is fitted before the page is painted.
 *
 * Keyboard (UI-34): Enter or Space opens it, the arrow keys move through it,
 * Escape closes it with the keyboard back on the button. A click outside
 * closes it. Items carry no description (UI-9). Nothing here is ever disabled. */
(function (root) {
  "use strict";

  var DEFAULTS = {
    wrap: "cbm-drop", btn: "cbm-drop__btn", title: "cbm-drop__title", caret: "cbm-drop__caret",
    menu: "cbm-drop__menu", item: "cbm-drop__item", tick: "cbm-drop__tick",
    line: "cbm-drop__line", group: "cbm-drop__group",
    dlg: "cbm-drop__dlg", dlgClose: "cbm-drop__dlgclose",
  };
  function names(cls) {
    var out = {};
    Object.keys(DEFAULTS).forEach(function (k) { out[k] = (cls && cls[k]) || DEFAULTS[k]; });
    return out;
  }
  function el(tag, cls, text) {
    var e = root.document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }

  // --- where a menu opens (#153) -------------------------------------------
  var EDGE = 8, GAP = 4;
  // The page may be zoomed to the member's text size (UI-2): what the window
  // measures is divided by the zoom to give the page's own pixels.
  function zoomOf() {
    try { return parseFloat(root.getComputedStyle(root.document.documentElement).zoom) || 1; } catch (_) { return 1; }
  }
  // The first line of the window a menu may use: below the header, which
  // stays at the top of the page and is drawn over the page's own menus.
  function topEdge(menu) {
    var bar = root.document.querySelector(".cbm-hdr");
    if (!bar || bar.contains(menu)) return EDGE;
    var r = bar.getBoundingClientRect();
    return r.top < r.height && r.bottom > EDGE ? r.bottom + GAP : EDGE;
  }
  // Where the menu's box goes, in the window's pixels. Pure, so a test can
  // run it. `m` is where the menu stands, `b` its button (or null), `w` the
  // part of the window it may use. Below the button when it fits; else above
  // it; else wherever all of it shows; a menu taller than the window takes
  // its whole height and scrolls.
  function spot(m, b, w) {
    var h = m.bottom - m.top, wide = m.right - m.left, top = m.top, scrolls = false;
    if (h > w.bottom - w.top) { top = w.top; scrolls = true; }
    else if (m.bottom > w.bottom) {
      var above = b ? b.top - GAP - h : -1;
      top = b && above >= w.top ? above : w.bottom - h;
    } else if (m.top < w.top) top = w.top;
    var left = Math.max(w.left, Math.min(m.left, w.right - wide));
    return { top: top, left: left, height: scrolls ? w.bottom - w.top : null };
  }
  function buttonOf(menu) {
    var doc = root.document, b = null;
    if (menu.id) {
      Array.prototype.some.call(doc.querySelectorAll("[aria-controls]"), function (x) {
        if (x.getAttribute("aria-controls") === menu.id) { b = x; return true; }
        return false;
      });
    }
    if (!b && menu.parentElement && menu.parentElement !== doc.body) {
      b = menu.parentElement.querySelector("[aria-haspopup]");
    }
    return b && b.getClientRects().length && !menu.contains(b) ? b : null;
  }
  // Would a box around the menu cut it off there? A menu drawn inside a
  // table's scrolling box or a card shows only the part inside that box.
  function cutOff(menu, to, m) {
    if (root.getComputedStyle(menu).position !== "absolute") return false;
    var bottom = to.top + (to.height === null ? m.bottom - m.top : to.height), right = to.left + m.right - m.left;
    for (var p = menu.parentElement; p && p !== root.document.body; p = p.parentElement) {
      var cs = root.getComputedStyle(p);
      if (cs.overflowX !== "visible" || cs.overflowY !== "visible") {
        var r = p.getBoundingClientRect();
        if (to.top < r.top - 1 || bottom > r.bottom + 1 || to.left < r.left - 1 || right > r.right + 1) return true;
      }
      if (cs.position === "fixed") return false;
    }
    return false;
  }
  var FITTED = ["transform", "maxHeight", "overflowY"], LIFTED = ["position", "top", "left", "right", "bottom", "width"];
  function fit(menu, btn) {
    if (!menu || !menu.getBoundingClientRect || !root.getComputedStyle) return;
    var was = menu.scrollTop;        // a tall menu keeps its place
    if (menu._cbmFit) {              // measured afresh each time
      FITTED.concat(menu._cbmLifted ? LIFTED : []).forEach(function (k) { menu.style[k] = ""; });
      menu._cbmFit = menu._cbmLifted = false;
    }
    if (menu.hidden || !menu.getClientRects().length) return;
    btn = btn || menu._cbmBtn || buttonOf(menu);
    var z = zoomOf(), wide = root.innerWidth, bar = wide - root.document.documentElement.clientWidth;
    if (bar > 0 && bar < 40) wide -= bar;      // the page's scroll bar
    var m = menu.getBoundingClientRect(), b = btn ? btn.getBoundingClientRect() : null;
    var to = spot(m, b, { top: topEdge(menu), left: EDGE, right: wide - EDGE,
                          bottom: root.innerHeight - EDGE });
    if (cutOff(menu, to, m)) {       // fixed to the window, no box cuts it off
      menu.style.width = Math.ceil((m.right - m.left) / z) + "px";
      menu.style.position = "fixed";
      menu.style.top = menu.style.left = "0px";
      menu.style.right = menu.style.bottom = "auto";
      menu._cbmFit = menu._cbmLifted = true;
      m = menu.getBoundingClientRect();
    }
    var dx = to.left - m.left, dy = to.top - m.top;
    if (Math.abs(dx) < 1 && Math.abs(dy) < 1 && to.height === null) return;
    menu._cbmFit = true;
    if (to.height !== null) {
      menu.style.maxHeight = Math.floor(to.height / z) + "px";
      menu.style.overflowY = "auto";
      menu.scrollTop = was;
    }
    menu.style.transform = "translate(" + Math.round(dx / z) + "px, " + Math.round(dy / z) + "px)";
  }
  // A page's own menu, fixed to the window under its button, the right edges
  // in line, so a table's scrolling box never cuts it off.
  function under(btn, menu) {
    var z = zoomOf(), r = btn.getBoundingClientRect();
    menu._cbmBtn = btn;
    menu.style.top = Math.round(r.bottom / z + GAP) + "px";
    menu.style.left = Math.round(r.right / z - menu.offsetWidth) + "px";
    fit(menu, btn);
  }
  function fitOpen() {
    Array.prototype.forEach.call(root.document.querySelectorAll('[role="menu"], [data-cbm-menu]'),
                                 function (m) { fit(m); });
  }
  // On the window and before any page's own listener, because a page may stop
  // the event; the fitting itself waits for the page to have drawn its menu.
  if (root.addEventListener && root.requestAnimationFrame) {
    var asked = false;
    var soon = function () {
      if (asked) return;
      asked = true;
      root.requestAnimationFrame(function () { asked = false; fitOpen(); });
    };
    ["click", "keydown", "contextmenu"].forEach(function (t) { root.addEventListener(t, soon, true); });
    root.addEventListener("resize", soon);
    // A menu fixed to the window follows its button when the page scrolls.
    root.addEventListener("scroll", function (ev) {
      var t = ev.target;
      if (t && t.closest && t.closest('[role="menu"], [data-cbm-menu]')) return;   // the menu's own scrolling
      if (Array.prototype.some.call(root.document.querySelectorAll('[role="menu"], [data-cbm-menu]'),
                                    function (m) { return m._cbmLifted && !m.hidden; })) soon();
    }, true);
  }

  // The button and the empty menu every drop-down shares: text with a small
  // arrow. The caller fills `menu`, or sets `fill`, which runs each time the
  // menu opens.
  function shell(title, id, fill, cls) {
    var doc = root.document, c = names(cls);
    var wrap = el("div", c.wrap);
    var btn = el("button", c.btn);
    btn.type = "button";
    btn.appendChild(el("span", c.title, title));
    btn.appendChild(el("span", c.caret, "▾")).setAttribute("aria-hidden", "true");
    btn.setAttribute("aria-haspopup", "menu");
    btn.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-controls", id);
    var menu = el("div", c.menu);
    menu.id = id;
    menu.hidden = true;
    menu.setAttribute("role", "menu");
    var d = { wrap: wrap, btn: btn, menu: menu, fill: fill || null, classes: c };
    function stops() {
      return Array.prototype.slice.call(menu.querySelectorAll("a, button, select"));
    }
    d.shut = function () { menu.hidden = true; btn.setAttribute("aria-expanded", "false"); };
    // An item was chosen: close, and leave the keyboard on the button.
    d.pick = function () { d.shut(); btn.focus(); };
    d.open = function (byKeyboard) {
      if (d.fill) d.fill(menu);
      menu.hidden = false;
      btn.setAttribute("aria-expanded", "true");
      fit(menu, btn);      // before the keyboard moves in, so the page never jumps
      var first = stops()[0];
      if (byKeyboard && first) first.focus();
    };
    btn.addEventListener("click", function (ev) {
      if (menu.hidden) d.open(ev.detail === 0); else d.shut();
    });
    doc.addEventListener("click", function (ev) { if (!wrap.contains(ev.target)) d.shut(); });
    wrap.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && !menu.hidden) { ev.stopPropagation(); d.pick(); return; }
      if (ev.key !== "ArrowDown" && ev.key !== "ArrowUp") return;
      if (ev.target.tagName === "SELECT") return;       // a list keeps its own arrow keys
      ev.preventDefault();
      if (menu.hidden) { d.open(true); return; }
      var list = stops(), at = list.indexOf(doc.activeElement);
      var next = ev.key === "ArrowDown" ? (list[at + 1] || list[0])
                                        : (list[at - 1] || list[list.length - 1]);
      if (next) next.focus();
    });
    wrap.appendChild(btn);
    wrap.appendChild(menu);
    return d;
  }

  // One item of a menu of actions: its name and nothing under it (UI-9).
  // `ticked` (true or false) makes it a choice that shows a tick while it is on.
  function item(d, label, run, ticked, into) {
    var c = d.classes || names(null);
    var b = el("button", c.item);
    b.type = "button";
    if (ticked === undefined) b.setAttribute("role", "menuitem");
    else {
      b.setAttribute("role", "menuitemcheckbox");
      b.setAttribute("aria-checked", ticked ? "true" : "false");
      b.appendChild(el("span", c.tick, ticked ? "✓" : "")).setAttribute("aria-hidden", "true");
    }
    b.appendChild(root.document.createTextNode(label));
    b.addEventListener("click", function () { d.pick(); run(b); });
    (into || d.menu).appendChild(b);
    return b;
  }

  // A ruled line between two groups of a menu.
  function line(d, into) {
    var c = d.classes || names(null);
    var l = el("div", c.line);
    l.setAttribute("role", "separator");
    (into || d.menu).appendChild(l);
    return l;
  }
  // A group of items with a name for screen readers (UI-34); the name is
  // never shown, because items carry no words but their own (UI-9).
  function group(d, name) {
    var c = d.classes || names(null);
    var g = el("div", c.group);
    g.setAttribute("role", "group");
    g.setAttribute("aria-label", name);
    d.menu.appendChild(g);
    return g;
  }

  // A message pop-up (UI-18): the shared pop-up where it is loaded, else a
  // small one of this page's own, closed only by its button.
  function tell(title, text, cls) {
    var doc = root.document, c = names(cls);
    if (root.CBMDialog && root.CBMDialog.message) { root.CBMDialog.message({ title: title, text: text }); return; }
    var back = doc.activeElement;
    var d = el("dialog", c.dlg);
    d.appendChild(el("h2", null, title));
    d.appendChild(el("p", null, text));
    var close = el("button", c.dlgClose, "Close");
    close.type = "button";
    close.addEventListener("click", function () { if (d.close) d.close(); else d.dispatchEvent(new root.Event("close")); });
    d.addEventListener("close", function () {
      if (d.parentNode) d.parentNode.removeChild(d);
      if (back && back.focus && back.isConnected !== false) back.focus();
    });
    d.appendChild(close);
    doc.body.appendChild(d);
    if (d.showModal) d.showModal(); else d.setAttribute("open", "");
  }

  root.CBMDropMenu = { shell: shell, item: item, line: line, group: group, tell: tell, fit: fit, under: under, spot: spot, DEFAULTS: DEFAULTS };
})(typeof window !== "undefined" ? window : globalThis);
