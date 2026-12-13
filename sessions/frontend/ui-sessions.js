/* Client, Partner and Funder Management's own pop-ups, made to keep UI-18
 * while UI_SESSIONS is on (page audit, phase 6; UI-STANDARDS.md UI-18).
 *
 * The page draws several pop-ups of its own (contribution, grant, quick add,
 * evaluation, a name's details, a conversation, a document, the full notes).
 * With the switch on, each is closed only by a button at its foot: the
 * corner x is hidden (styles.css), a click on the dimmed page behind does
 * nothing, and the foot always ends with a grey Cancel or Close, rightmost.
 * The list's status column becomes a chip with its word (UI-6).
 *
 * Loaded after app.js; does nothing while the switch is off.
 */
(function () {
  "use strict";
  function on() { return document.body && document.body.classList.contains("cbm-ui-sessions"); }

  // A click on a pop-up's dimmed background does nothing (UI-18).
  document.addEventListener("click", function (ev) {
    if (!on()) return;
    var t = ev.target;
    if (t && t.classList && (t.classList.contains("sx__modal-backdrop") ||
        (t.classList.contains("sx__modal") && !t.closest(".sx__modal-card")))) {
      ev.stopPropagation();
      ev.preventDefault();
    }
  }, true);

  var CLOSE_WORDS = /^(Close|Cancel|Keep editing|Keep writing|Back)$/;
  // The foot ends with Cancel or Close, grey and rightmost.
  function fixFoot(modal) {
    var card = modal.querySelector(".sx__modal-card, [class*='-card']");
    if (!card) return;
    var x = card.querySelector(".sx__modal-close");
    var foot = card.querySelector(".sx__modal-foot");
    if (!foot) {
      foot = document.createElement("div");
      foot.className = "sx__modal-foot ui-foot";
      card.appendChild(foot);
    }
    // The pop-up's own Cancel or Close, wherever it sits outside the head,
    // goes grey and rightmost in its row; only without one is Close added.
    var added = foot.querySelector(".ui-added");
    var closers = Array.prototype.filter.call(card.querySelectorAll("button"), function (b) {
      return b !== added && CLOSE_WORDS.test((b.textContent || "").trim()) && b.getClientRects().length &&
        !b.closest(".sx__modal-head");
    });
    if (closers.length) {
      closers.forEach(function (b) {
        b.classList.add("ui-closebtn");
        if (b.parentElement.lastElementChild !== b) b.parentElement.appendChild(b);
        // The buttons sit at the right of the foot (UI-18, UI-9).
        b.parentElement.classList.add("ui-actsright");
      });
      if (added) added.hidden = true;
      if (foot.classList.contains("ui-foot") && !foot.querySelector("button:not([hidden])")) foot.hidden = true;
      return;
    }
    if (added) { added.hidden = false; foot.hidden = false; return; }
    // A Close in the pop-up's head moves to its foot (UI-18).
    var headClose = Array.prototype.find.call(card.querySelectorAll(".sx__modal-head button"), function (b) {
      return CLOSE_WORDS.test((b.textContent || "").trim()) && b.getClientRects().length;
    });
    if (headClose) {
      headClose.classList.add("ui-closebtn");
      foot.appendChild(headClose);
      foot.hidden = false;
      return;
    }
    if (!x) return;
    var close = document.createElement("button");
    close.type = "button";
    close.className = "ui-closebtn ui-added";
    close.textContent = "Close";
    close.addEventListener("click", function () { x.click(); });
    foot.appendChild(close);
  }

  function sweep(root) {
    if (!on()) return;
    Array.prototype.forEach.call((root || document).querySelectorAll(".sx__modal"), function (m) {
      // A fixed pop-up has no offsetParent; it is shown when it has a box.
      if (!m.hidden && m.getClientRects().length) fixFoot(m);
    });
    statusChips();
  }

  // UI-6: the list's status is a chip with its word, green for healthy,
  // amber for waiting, red for at risk.
  function statusChips() {
    var table = document.getElementById("recordsTable");
    if (!table || table.hidden) return;
    var heads = Array.prototype.map.call(table.querySelectorAll("thead th"), function (th) {
      return (th.textContent || "").trim().toLowerCase();
    });
    var col = heads.findIndex(function (h) { return /status/.test(h); });
    if (col < 0) return;
    Array.prototype.forEach.call(table.querySelectorAll("tbody tr"), function (tr) {
      var td = tr.children[col];
      if (!td || td.querySelector(".ui-status") || td.querySelector("button")) return;
      var word = (td.textContent || "").trim();
      if (!word || word === "—") return;
      var chip = document.createElement("span");
      chip.className = "ui-status " + (
        /^(active|mou|signed|committed|current)/i.test(word) ? "ui-status--green" :
        /(hold|pending|submitted|assigned|candidate|prospect|waiting|draft)/i.test(word) ? "ui-status--amber" :
        /(closed|declined|lost|lapsed|at risk|overdue|inactive)/i.test(word) ? "ui-status--red" : "");
      chip.textContent = word;
      td.textContent = "";
      td.appendChild(chip);
    });
  }

  var queued = false;
  new MutationObserver(function () {
    if (queued) return;
    queued = true;
    requestAnimationFrame(function () { queued = false; sweep(); });
  }).observe(document.documentElement, { subtree: true, childList: true, attributes: true, attributeFilter: ["hidden"] });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { sweep(); });
  else sweep();
})();
