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

  root.CBMDropMenu = { shell: shell, item: item, line: line, group: group, tell: tell, DEFAULTS: DEFAULTS };
})(typeof window !== "undefined" ? window : globalThis);
