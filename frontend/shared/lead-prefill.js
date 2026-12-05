/* The person's details for a form opened from a campaign link (build plan
 * § 7d.4 and § 7d.6 D2; rulings 73, 75). Used by the event registration doors
 * (the event's page and the calendar's sign-up window); the five intake forms
 * do the same inside /shared/campaign-link.js.
 *
 *   CBMLeadPrefill.get("event-registration")  -> Promise<values | null>
 *
 * Reads ?lead= from the address and asks the form's own lookup,
 * /api/campaigns/public/lead/<code>?form=<form>, which answers only what
 * ruling 75 allows that form, and the person's half only with LEAD_PREFILL on.
 * Resolves null when there is no code, the code names nobody, the switch is
 * off, or anything fails: the form then simply opens empty. The phone comes
 * back as a person writes it. Asked once per page; later calls share the
 * answer.
 */
(function () {
  "use strict";
  var TOKEN = /^[a-z0-9]{6,16}$/;
  var cache = {};

  function phone(raw) {
    var p = raw || "";
    var d = p.replace(/\D/g, "");
    if (d.length === 11 && d.charAt(0) === "1") d = d.slice(1);
    return d.length === 10 ? "(" + d.slice(0, 3) + ") " + d.slice(3, 6) + "-" + d.slice(6) : p;
  }

  function get(form) {
    if (cache[form]) return cache[form];
    var code = "";
    try { code = (new URLSearchParams(window.location.search).get("lead") || "").trim().toLowerCase(); }
    catch (_) { code = ""; }
    if (!TOKEN.test(code)) return (cache[form] = Promise.resolve(null));
    cache[form] = fetch("/api/campaigns/public/lead/" + encodeURIComponent(code)
                        + "?form=" + encodeURIComponent(form),
                        { headers: { Accept: "application/json" }, credentials: "omit" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (body) {
        var l = body && body.lead;
        if (!l || !(l.firstName || l.lastName || l.email || l.phone)) return null;
        return { firstName: l.firstName || "", lastName: l.lastName || "", email: l.email || "",
                 phone: phone(l.phone), zip: l.zip || "" };
      })
      .catch(function () { return null; });
    return cache[form];
  }

  window.CBMLeadPrefill = { get: get, formatPhone: phone };
})();
