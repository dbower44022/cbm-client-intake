/* The doors to the email template editor (prds/email-template-editor-plan.md,
 * ruling E1 B): a button marked data-template-door="events" or "all" in
 * Event Administration, Marketing Management and Submission Admin. The page
 * keeps it hidden; this shows it only while the editor is switched on and
 * the member may open it (GET /email-templates/api/door), and opens the
 * editor in its own named browser tab. Load it after busy.js. */
(function () {
  "use strict";

  function start() {
    var doors = document.querySelectorAll("[data-template-door]");
    if (!doors.length) return;
    // A button's own display rule would beat the hidden attribute.
    var css = document.createElement("style");
    css.textContent = "[data-template-door][hidden]{display:none!important}";
    document.head.appendChild(css);
    fetch("/email-templates/api/door", { credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : { on: false }; })
      .then(function (d) {
        if (!d || !d.on) return;
        Array.prototype.forEach.call(doors, function (btn) {
          var which = btn.getAttribute("data-template-door");
          btn.hidden = false;
          btn.addEventListener("click", function () {
            var url = d.url + (which && which !== "all" ? "?set=" + encodeURIComponent(which) : "");
            window.open(url, "cbm-email-templates");
          });
        });
      })
      .catch(function () { /* no door: the application works without it */ });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
