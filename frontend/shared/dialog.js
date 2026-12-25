/* CBMDialog — the one pop-up of the UI standards (UI-STANDARDS.md UI-10,
 * UI-18, UI-34; prds/ui-standards-build-plan.md phase 2).
 *
 * Loaded on every page by core/branding.render_page while the UI_POPUPS
 * switch is on, with /shared/dialog.css and the body class `cbm-ui-popups`.
 * Built on the browser's own modal <dialog>, so the page behind is dimmed and
 * cannot be reached by mouse or keyboard while a pop-up is open.
 *
 *   var d = CBMDialog.open({
 *     title: "Assign a mentor",
 *     body: node | "plain text",          // text is never parsed as HTML
 *     size: "large" | "compact" | "beside", // default: large, or compact for a short message
 *     actions: [{ label: "Assign mentor", main: true, run: function (d) { ... } }],
 *     close: "Cancel" | "Close",           // the rightmost, grey button; default Cancel
 *     dirty: function () { return true while closing would lose typing },
 *     onClose: function () { ... },
 *     onCloseRequest: function (d) { ... },  // Cancel and Escape call this instead of closing
 *   });
 *   d.say("text")            // a message in the pop-up's foot, above its buttons
 *   d.ask("text", actions, "Keep editing")  // a question in place of the buttons;
 *                                          // the last label is the grey way back
 *   d.close()
 *
 *   CBMDialog.message({ title, text, reference })   -> Promise, resolved on close
 *   CBMDialog.confirm({ title, text, confirm, danger }) -> Promise<boolean>
 *   CBMDialog.done(button, "Saved")                  // success on the pressed button
 *
 * The rules it keeps (UI-18): no corner x and no close on an outside click;
 * Cancel or Close is the rightmost button, grey, with the actions to its left;
 * the title and the buttons never scroll away; Escape does what Cancel or
 * Close does; Enter in a one-line field does the main action unless it deletes;
 * the keyboard returns to the button that opened the pop-up (UI-34).
 *
 * The bridge: with the switch on, a message a page writes into one of its own
 * message regions (role="alert", .form-error, data-cbm-message, or a class
 * naming an error or a warning), outside any pop-up, moves into a message
 * pop-up with its buttons and links, so no message sits unnoticed on a page.
 * One pop-up per region, which follows the page's later changes to it and
 * closes when the page clears it. Left in place: a region marked
 * data-cbm-inline, a field's own message (UI-28), and a whole-page failure
 * (UI-29). The bridge never runs on a public page, which loads none of the
 * UI switches' scripts (UI-STANDARDS.md, Public pages).
 */
(function () {
  "use strict";
  if (window.CBMDialog) return;

  var stack = [];
  // Escape that closes something open inside the top pop-up (a time grid, a
  // rich text menu, a list) closes only that. Seen first, on the window,
  // before the control's own handler closes it.
  var innerEscapeAt = 0;
  window.addEventListener("keydown", function (ev) {
    if (ev.key !== "Escape" || !stack.length) return;
    var top = stack[stack.length - 1].el;
    var open = Array.prototype.some.call(top.querySelectorAll(
      ".cbm-dt__pop, .cbm-date__pop, .jodit-popup, [role='listbox'], [role='menu'], [class*='dropdown'], [class*='__menu']"),
      function (n) { return !n.hidden && n.getClientRects().length; });
    if (open) innerEscapeAt = Date.now();
  }, true);

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function button(label, kind) {
    var b = el("button", "cbm-dlg__btn cbm-dlg__btn--" + kind, label);
    b.type = "button";
    return b;
  }

  function focusables(root) {
    return Array.prototype.slice.call(root.querySelectorAll(
      'input:not([type="hidden"]), select, textarea, button, a[href], [tabindex]:not([tabindex="-1"])'
    )).filter(function (n) { return !n.hidden && n.offsetParent !== null; });
  }

  // The last button or link the member pressed, for a pop-up the page opens
  // itself (the bridge), where the focus may already sit on the message.
  var lastPressed = null, pressCount = 0;
  document.addEventListener("click", function (ev) {
    var t = ev.target && ev.target.closest ? ev.target.closest("button, a[href], [role='button']") : null;
    if (t && !t.closest(".cbm-dlg")) { lastPressed = t; pressCount += 1; }
  }, true);

  function open(opts) {
    opts = opts || {};
    var opener = opts.opener || document.activeElement;
    var dlg = el("dialog", "cbm-dlg cbm-dlg--" + (opts.size || "large"));
    dlg.setAttribute("aria-labelledby", "cbm-dlg-t-" + (stack.length + 1));
    var head = el("div", "cbm-dlg__head");
    var title = el("h2", "cbm-dlg__title", opts.title || "");
    title.id = "cbm-dlg-t-" + (stack.length + 1);
    head.appendChild(title);
    var body = el("div", "cbm-dlg__body");
    if (opts.body instanceof Node) body.appendChild(opts.body);
    else if (opts.body != null) {
      String(opts.body).split(/\n{2,}/).forEach(function (para) {
        body.appendChild(el("p", "cbm-dlg__text", para));
      });
    }
    var foot = el("div", "cbm-dlg__foot");
    var note = el("p", "cbm-dlg__note");
    note.setAttribute("role", "alert");
    note.setAttribute("data-cbm-inline", "");
    note.hidden = true;
    var buttons = el("div", "cbm-dlg__buttons");
    foot.appendChild(note);
    foot.appendChild(buttons);
    dlg.appendChild(head);
    dlg.appendChild(body);
    dlg.appendChild(foot);

    var handle = { el: dlg, body: body, closed: false };
    var mainAction = null;

    function drawButtons(actions, closeLabel, onCloseClick) {
      buttons.textContent = "";
      mainAction = null;
      (actions || []).forEach(function (a) {
        var b = button(a.label, a.main ? "main" : (a.danger ? "danger" : "second"));
        if (a.main) mainAction = a;
        b.addEventListener("click", function () { run(a, b); });
        buttons.appendChild(b);
      });
      var c = button(closeLabel, "close");
      c.addEventListener("click", onCloseClick);
      buttons.appendChild(c);
    }

    function run(a, b) {
      if (!a.run) { handle.close(); return; }
      var out;
      try { out = a.run(handle, b); } catch (err) { handle.say(err && err.message ? err.message : String(err)); return; }
      if (out && typeof out.then === "function") {
        b.setAttribute("aria-busy", "true");
        out.then(function (keep) {
          b.removeAttribute("aria-busy");
          if (keep !== false && !handle.closed && !a.keepOpen) handle.close();
        }, function (err) {
          b.removeAttribute("aria-busy");
          handle.say(err && err.message ? err.message : "That did not work. Please try again.");
        });
      } else if (out !== false && !a.keepOpen) {
        handle.close();
      }
    }

    function tryClose() {
      // A form that owns its own Cancel (a page's section form moved into a
      // pop-up) decides what Cancel and Escape do, and closes it itself.
      if (opts.onCloseRequest) { opts.onCloseRequest(handle); return; }
      if (opts.dirty && opts.dirty()) {
        handle.ask("Discard your changes?", [
          { label: "Discard changes", danger: true, run: function () { handle.close(); return false; } },
        ], "Keep editing");
        return;
      }
      handle.close();
    }

    var closeLabel = opts.close || "Cancel";
    function restore() {
      note.hidden = true; note.textContent = "";
      drawButtons(opts.actions, closeLabel, tryClose);
    }

    handle.say = function (text) {
      note.textContent = text || "";
      note.hidden = !text;
    };
    handle.ask = function (text, actions, backLabel) {
      note.textContent = text;
      note.hidden = false;
      buttons.textContent = "";
      (actions || []).forEach(function (a) {
        var b = button(a.label, a.main ? "main" : (a.danger ? "danger" : "second"));
        b.addEventListener("click", function () { run(a, b); });
        buttons.appendChild(b);
      });
      // The way back is always the rightmost, grey button (UI-18).
      var back = button(backLabel || "Cancel", "close");
      back.addEventListener("click", restore);
      buttons.appendChild(back);
      var first = buttons.querySelector("button");
      if (first) first.focus();
    };
    handle.close = function () {
      if (handle.closed) return;
      handle.closed = true;
      releaseAdopted(dlg);
      try { dlg.close(); } catch (e) { /* already closed */ }
      dlg.remove();
      stack.splice(stack.indexOf(handle), 1);
      if (opts.onClose) opts.onClose();
      if (opener && typeof opener.focus === "function" && document.contains(opener)) opener.focus();
    };

    drawButtons(opts.actions, closeLabel, tryClose);

    // Escape does what Cancel or Close does; a click outside does nothing.
    // An Escape that closes something open inside the pop-up (a time grid, a
    // rich text menu, a list) closes only that.
    dlg.addEventListener("cancel", function (ev) {
      ev.preventDefault();
      if (Date.now() - innerEscapeAt < 300) return;
      tryClose();
    });
    // Chrome closes a modal dialog on a second Escape without a click in
    // between, whatever the page says. If that happens, the pop-up opens
    // again and Escape goes through its own Cancel, as UI-18 wants.
    dlg.addEventListener("close", function () {
      if (handle.closed || !document.contains(dlg)) return;
      try { dlg.showModal(); } catch (e) { dlg.setAttribute("open", ""); }
      if (Date.now() - innerEscapeAt >= 300) tryClose();
    });
    // Over a window of the page's own, Escape closes this pop-up alone: the
    // window's handler listens on the document and would cancel it too (#173).
    dlg.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && handle.under.length
          && !adopted.some(function (a) { return a.into === dlg; })) ev.stopPropagation();
    });
    // Enter in a one-line field does the main action, unless it deletes.
    dlg.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter" || ev.shiftKey || ev.isComposing) return;
      var t = ev.target;
      if (!t || t.tagName !== "INPUT" || /^(button|submit|checkbox|radio|file)$/.test(t.type)) return;
      if (!mainAction || mainAction.danger) return;
      ev.preventDefault();
      var b = buttons.querySelector(".cbm-dlg__btn--main");
      if (b) b.click();
    });

    handle.under = pageOverlays();
    document.body.appendChild(dlg);
    stack.push(handle);
    if (typeof dlg.showModal === "function") dlg.showModal();
    else dlg.setAttribute("open", "");
    var f = focusables(body)[0] || buttons.querySelector(".cbm-dlg__btn--main") || buttons.querySelector("button");
    if (f) f.focus();
    return handle;
  }

  function message(opts) {
    opts = opts || {};
    return new Promise(function (resolve) {
      var text = opts.text || "";
      var body = el("div");
      text.split(/\n{2,}/).forEach(function (p) { body.appendChild(el("p", "cbm-dlg__text", p)); });
      if (opts.reference) {
        var ref = el("p", "cbm-dlg__ref");
        ref.appendChild(document.createTextNode("Reference for support: "));
        ref.appendChild(el("code", null, opts.reference));
        body.appendChild(ref);
      }
      open({
        title: opts.title || "Message",
        body: body,
        size: opts.size || (text.length < 220 && !opts.reference ? "compact" : "large"),
        actions: opts.actions || [],
        close: "Close",
        onClose: resolve,
      });
    });
  }

  function confirmDialog(opts) {
    opts = opts || {};
    return new Promise(function (resolve) {
      var answered = false;
      open({
        title: opts.title || "Please confirm",
        body: opts.text || "",
        size: "compact",
        actions: [{ label: opts.confirm || "Continue", main: !opts.danger, danger: !!opts.danger,
                    run: function () { answered = true; resolve(true); } }],
        close: "Cancel",
        onClose: function () { if (!answered) resolve(false); },
      });
    });
  }

  // UI-18: a success with nothing to decide shows on the pressed button.
  function done(btn, text) {
    if (!btn) return;
    var was = btn.textContent;
    btn.textContent = (text || "Done") + " ✓";
    btn.classList.add("cbm-dlg-done");
    setTimeout(function () {
      if (btn.textContent.indexOf("✓") >= 0) btn.textContent = was;
      btn.classList.remove("cbm-dlg-done");
    }, 2000);
  }

  // --- The bridge: page alerts become message pop-ups ----------------------
  function inPopup(node) {
    return !!(node.closest && node.closest(
      "dialog, [aria-modal='true'], [role='dialog'], [data-cbm-inline], .cbm-dlg, " +
      "[class*='overlay'], [class*='modal'], [class*='dialog'], [class*='__dlg']"));
  }
  // A page's message regions (v0.434.0, page audit Shared pieces 1): the alert
  // role, the shared form error, a region a page marks data-cbm-message, and
  // any class naming an error or a warning (cm__notice--warn, sx__notice
  // is-error, sx__dpanel-error, ...). A status line that names neither is a
  // success, left on the page until its screen is converted (choice 7).
  var REGIONS = "[role='alert'], .form-error, [data-cbm-message], .is-error, .is-warn, " +
    "[class*='--error'], [class*='__error'], [class*='-error'], [class*='--warn'], [class*='--bad']";
  // A field's own message sits under its field (UI-28), not in a pop-up.
  function isFieldNote(region) {
    return /(^|[\s_-])field/i.test(region.className || "") || !!region.closest("label");
  }
  // A whole-page failure stays on the page (UI-29): hiding it would leave a
  // blank page behind the pop-up (page audit Shared pieces 4).
  function isWholePage(region) {
    var box = region.closest("main") || document.body;
    var rest = (box.innerText || "").length - (region.innerText || "").length;
    Array.prototype.forEach.call(box.querySelectorAll(".cbm-hdr, header, footer, .cbm-train, [class*='reminder']"), function (n) {
      if (!n.contains(region)) rest -= (n.innerText || "").length;
    });
    return rest < 80;
  }
  var shown = new WeakMap();   // region -> the open pop-up's handle
  var closedWith = new WeakMap();  // region -> its text when its pop-up closed
  function bridge(region) {
    if (inPopup(region) || isFieldNote(region)) return;
    var text = (region.textContent || "").trim();
    if (!text || region.hidden) { closedWith.delete(region); return; }
    // Already read: only a new message, or the same one after a new press, reopens.
    var was = closedWith.get(region);
    if (was && was.text === text && was.presses === pressCount) return;
    var visible = region.classList.contains("cbm-dlg-moved")
      ? !!(region.parentElement && region.parentElement.offsetParent !== null)
      : region.offsetParent !== null;
    if (!visible || shown.get(region)) return;
    if (isWholePage(region)) return;
    // The region itself moves into the pop-up, so its own buttons and links
    // keep working and the page's later changes to it show there, in the one
    // pop-up, never a second one stacked on it (page audit Shared pieces 2, 3).
    var home = document.createComment("cbm-dlg-bridge");
    region.parentNode.insertBefore(home, region);
    region.classList.remove("cbm-dlg-moved");
    var opener = lastPressed && document.contains(lastPressed) ? lastPressed : null;
    var handle = open({ title: "Message", body: region, size: text.length < 220 ? "compact" : "large",
                        close: "Close", opener: opener,
                        onClose: function () {
                          shown.delete(region);
                          closedWith.set(region, { text: (region.textContent || "").trim(), presses: pressCount });
                          watcher.disconnect();
                          if (home.parentNode) { home.parentNode.insertBefore(region, home); home.remove(); }
                          region.classList.add("cbm-dlg-moved");
                        } });
    shown.set(region, handle);
    // The page cleared or hid its message: the pop-up goes with it.
    var watcher = new MutationObserver(function () {
      if (region.hidden || !(region.textContent || "").trim()) handle.close();
    });
    watcher.observe(region, { subtree: true, childList: true, characterData: true,
                              attributes: true, attributeFilter: ["hidden"] });
  }
  function watch() {
    var mo = new MutationObserver(function (records) {
      var seen = [];
      records.forEach(function (r) {
        var n = r.target.nodeType === 1 ? r.target : r.target.parentElement;
        var region = n && n.closest ? n.closest(REGIONS) : null;
        if (region && seen.indexOf(region) < 0) seen.push(region);
        if (r.type === "childList") {
          Array.prototype.forEach.call(r.addedNodes, function (a) {
            if (a.nodeType === 1 && a.matches && a.matches(REGIONS) && seen.indexOf(a) < 0) seen.push(a);
          });
        }
      });
      seen.forEach(bridge);
    });
    mo.observe(document.body, { subtree: true, childList: true, characterData: true,
                                attributes: true, attributeFilter: ["hidden", "class", "style"] });
  }

  // --- Every application's own pop-ups keep UI-18 (v0.435.1) ---------------
  // Until each application is converted, its hand-built pop-ups are brought
  // to UI-18's rules here (Doug, 12-11-26: "Check them all"): the corner x is
  // hidden and a grey Close takes its place at the foot, rightmost; an
  // existing Cancel or Close moves to the right; and a click on the dimmed
  // page behind does nothing. A corner x is a button reading x whose label
  // is "Close", or whose class names a close or an x.
  var CORNER = "button";
  function isCornerX(b) {
    var txt = (b.textContent || "").trim();
    if (!/^(\u00d7|\u2715|x|X)$/.test(txt)) return false;
    if (b.closest(".cbm-dlg")) return false;
    var label = (b.getAttribute("aria-label") || "").trim();
    return label === "Close" || /(close|__x\b|-x\b)/i.test(b.className || "");
  }
  function modalRoot(b) {
    var n = b.parentElement;
    while (n && n !== document.body) {
      var cs = window.getComputedStyle(n);
      if (cs.position === "fixed" || n.tagName === "DIALOG") return n;
      n = n.parentElement;
    }
    return null;
  }
  function cardOf(root, x) {
    var n = x.parentElement, card = null;
    while (n && n !== root) {
      if (n.querySelector && (n.scrollHeight > 80)) card = n;
      n = n.parentElement;
    }
    return card || root;
  }
  var CLOSE_WORDS = /^(Close|Cancel|Keep editing|Keep writing)$/;
  // A button in the pop-up's own head, looked for inside the pop-up only
  // (the page's body carries the class cbm-ui-header).
  function inHead(b, card) {
    for (var n = b.parentElement; n && n !== card; n = n.parentElement) {
      if (/head/i.test(n.className || "")) return true;
    }
    return false;
  }
  function fixPopup(x) {
    var root = modalRoot(x);
    // A fixed element has no offsetParent; it is shown when it has a box.
    if (!root || !root.getClientRects().length) return;
    root.setAttribute("data-cbm-popup", "");
    x.classList.add("cbm-dlg-x");
    var card = cardOf(root, x);
    // A pop-up holding a form or a table covers about 90% of the window's
    // width (UI-18); a short message keeps its own size.
    if (!card.hasAttribute("data-cbm-sized") && card !== root &&
        card.querySelector("input:not([type='hidden']), select, textarea, table")) {
      card.setAttribute("data-cbm-sized", "");
      card.style.width = "90%";
      card.style.maxWidth = "none";
    }
    // The pop-up's own foot, when it is showing; a foot shown only in an edit
    // mode is passed over, and a foot of our own is added instead.
    var foot = card.querySelector(":scope > [class*='foot'], :scope > [class*='actions']:not([class*='head'])");
    if (!foot || !foot.getClientRects().length) {
      foot = card.querySelector(":scope > .cbm-dlg-foot");
      if (!foot) { foot = document.createElement("div"); foot.className = "cbm-dlg-foot"; card.appendChild(foot); }
    }
    // The pop-up's own Cancel or Close, where one is showing (an edit mode's
    // Cancel), goes grey and rightmost; else the added Close shows.
    var added = foot.querySelector(".cbm-dlg-added");
    var allAdded = card.querySelectorAll(".cbm-dlg-added");
    var closers = Array.prototype.filter.call(card.querySelectorAll("button"), function (b) {
      return Array.prototype.indexOf.call(allAdded, b) < 0 && b !== x && CLOSE_WORDS.test((b.textContent || "").trim()) && b.getClientRects().length &&
        !inHead(b, card);
    });
    if (closers.length) {
      closers.forEach(function (b) {
        b.classList.add("cbm-dlg-closebtn");
        if (b.parentElement && b.parentElement.lastElementChild !== b) b.parentElement.appendChild(b);
      });
      // Any Close added earlier, and a foot of our own, give way to it.
      Array.prototype.forEach.call(card.querySelectorAll(".cbm-dlg-added"), function (c) { c.hidden = true; });
      Array.prototype.forEach.call(card.querySelectorAll(".cbm-dlg-foot"), function (f) {
        f.hidden = !f.querySelector("button:not([hidden])");
      });
      return;
    }
    if (added) { added.hidden = false; foot.hidden = false; return; }
    // A Close in the pop-up's head moves to its foot (UI-18).
    var headClose = Array.prototype.find.call(card.querySelectorAll("button"), function (b) {
      return b !== x && CLOSE_WORDS.test((b.textContent || "").trim()) && b.getClientRects().length && inHead(b, card);
    });
    if (headClose) {
      headClose.classList.add("cbm-dlg-closebtn");
      foot.appendChild(headClose);
      foot.hidden = false;
      return;
    }
    var c = document.createElement("button");
    c.type = "button";
    c.className = "cbm-dlg-closebtn cbm-dlg-added";
    c.textContent = "Close";
    c.addEventListener("click", function () { x.click(); });
    foot.appendChild(c);
  }
  // A page's own pop-up opened while a shared pop-up is showing (a session
  // editor's "Unsaved changes" question, inside the session's pop-up) would
  // sit under the shared pop-up, which the browser keeps above everything and
  // whose page behind cannot be clicked. Such a pop-up is taken into the
  // shared pop-up while it shows, and put back where it came from after.
  var adopted = [];   // {el, home, into}
  // A window that was open before the shared pop-up stays under it: Help,
  // opened with F1 over a mentor's window, was covered by that window (#173).
  function pageOverlays() {
    return Array.prototype.filter.call(document.querySelectorAll(
      "[role='dialog'], [role='alertdialog'], [aria-modal='true'], [class*='modal'], [class*='overlay']"), function (n) {
      return !n.closest(".cbm-dlg") && n.getClientRects().length && window.getComputedStyle(n).position === "fixed";
    });
  }
  function adoptOverlays() {
    if (!stack.length) return;
    var handle = stack[stack.length - 1], top = handle.el, now = pageOverlays();
    // One that has closed since counts as new when it opens again.
    handle.under = (handle.under || []).filter(function (u) { return now.indexOf(u) !== -1; });
    now.forEach(function (n) {
      if (n.closest(".cbm-dlg") || n.contains(top)) return;
      if (handle.under.some(function (u) { return u === n || u.contains(n); })) return;
      if (adopted.some(function (a) { return a.el === n || a.el.contains(n); })) return;
      var home = document.createComment("cbm-dlg-adopted");
      n.parentNode.insertBefore(home, n);
      top.appendChild(n);
      adopted.push({ el: n, home: home, into: top });
    });
    adopted = adopted.filter(function (a) {
      if (a.el.getClientRects().length && document.contains(a.el)) return true;
      putBack(a);
      return false;
    });
  }
  function putBack(a) {
    if (a.home.parentNode) { a.home.parentNode.insertBefore(a.el, a.home); a.home.remove(); }
  }
  function releaseAdopted(dlg) {
    adopted = adopted.filter(function (a) {
      if (a.into !== dlg) return true;
      putBack(a);
      return false;
    });
  }
  // One pop-up at a time (UI-18): of an application's pop-ups showing
  // together (Mentor detail over Available Mentors), only the top one shows;
  // the one underneath comes back when the top one closes.
  function onePopupAtATime() {
    var roots = Array.prototype.filter.call(document.querySelectorAll("[data-cbm-popup]"), function (r) {
      return r.getClientRects().length || r.classList.contains("cbm-dlg-under");
    });
    var shown = roots.filter(function (r) {
      if (!r.classList.contains("cbm-dlg-under")) return true;
      r.classList.remove("cbm-dlg-under");
      var on = !!r.getClientRects().length;
      r.classList.add("cbm-dlg-under");
      return on;
    });
    if (shown.length < 2) { roots.forEach(function (r) { r.classList.remove("cbm-dlg-under"); }); return; }
    var top = shown.reduce(function (a, b) {
      var za = parseInt(window.getComputedStyle(a).zIndex, 10) || 0, zb = parseInt(window.getComputedStyle(b).zIndex, 10) || 0;
      if (za !== zb) return zb > za ? b : a;
      return (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING) ? b : a;
    });
    shown.forEach(function (r) { r.classList.toggle("cbm-dlg-under", r !== top); });
  }
  function sweepPopups() {
    adoptOverlays();
    Array.prototype.forEach.call(document.querySelectorAll(CORNER), function (b) {
      if (b.getClientRects().length && isCornerX(b)) fixPopup(b);
    });
    onePopupAtATime();
  }
  function watchPopups() {
    document.addEventListener("click", function (ev) {
      var t = ev.target;
      if (!t || !t.closest) return;
      var root = t.closest("[data-cbm-popup]");
      if (!root) return;
      var onBackdrop = t === root || /backdrop/i.test(t.className || "") ||
        (t.hasAttribute && t.hasAttribute("data-close") && t.tagName !== "BUTTON");
      if (onBackdrop) { ev.stopPropagation(); ev.preventDefault(); }
    }, true);
    var queued = false;
    new MutationObserver(function () {
      if (queued) return;
      queued = true;
      (window.requestAnimationFrame || setTimeout)(function () { queued = false; sweepPopups(); });
    }).observe(document.body, { subtree: true, childList: true, attributes: true,
                                attributeFilter: ["hidden", "class", "style", "open"] });
    sweepPopups();
  }

  window.CBMDialog = { open: open, message: message, confirm: confirmDialog, done: done };
  // The bridge runs only with the pop-ups switch (UI_POPUPS); the header can
  // load this file without it, for its own pop-ups.
  function watchIfOn() { if (document.body.classList.contains("cbm-ui-popups")) { watch(); watchPopups(); } }
  if (document.body) watchIfOn();
  else document.addEventListener("DOMContentLoaded", watchIfOn);
})();
