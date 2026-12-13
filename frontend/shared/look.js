/* The look (UI_LOOK; UI-STANDARDS.md UI-18, UI-20; round B1b, 12-12-26).
 * A page's own Cancel and Close buttons take the Cancel-or-Close look,
 * white with a navy border: each is marked .cbm-btn--close, now and as the
 * page draws more. Staff and mentor pages only (they load textsize.js). */
(function () {
  "use strict";
  if (window.CBMLook) return;
  var WORDS = /^(cancel|close)$/i;
  function mark(root) {
    var list = (root && root.querySelectorAll) ? root.querySelectorAll("button, a.cbm-button, input[type=button]") : [];
    Array.prototype.forEach.call(list, function (b) {
      var t = (b.value || b.textContent || "").trim();
      if (WORDS.test(t)) b.classList.add("cbm-btn--close");
    });
    // An attachment's x becomes a named Remove button (UI-20, round B2).
    var xs = (root && root.querySelectorAll) ? root.querySelectorAll(".sx__chip-x:not(.cbm-btn--remove), .cr__chip-x:not(.cbm-btn--remove)") : [];
    Array.prototype.forEach.call(xs, function (x) {
      x.classList.add("cbm-btn--remove");
      x.textContent = "Remove";
    });
  }
  function start() {
    if (!document.body.classList.contains("cbm-ui-look")) return;
    mark(document);
    var pending = false;
    new MutationObserver(function () {
      if (pending) return;
      pending = true;
      setTimeout(function () { pending = false; mark(document); }, 50);
    }).observe(document.body, { childList: true, subtree: true, characterData: true });
  }
  window.CBMLook = { mark: mark };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
