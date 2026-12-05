/* Campaign attribution on a public door (prds/prospect-marketing/build-plan.md
 * § 3.7, § 4, § 5). Loaded by every public intake form after its own inputs
 * exist and before its app.js builds a payload.
 *
 * Reads ?campaign=, ?link= and ?prospect= from the address, fills the hidden
 * inputs #campaign_id, #campaign_link and #prospect_id, shows the banner
 * "You arrived through <campaign>" from the public NAME-ONLY lookup (a 404 or
 * an outage leaves the ids riding silently — the submission still counts), and
 * prefills what a postcard printed: the business name and its mailing address,
 * from the prospect lookup (nothing about a person is ever served). The person's
 * own typed name, email and phone arrive from the landing page in the browser
 * only (sessionStorage, read once here and cleared).
 *
 * ?lead= is the person's lead code (build plan § 7d.3), filled into #lead_code.
 * The prefill then comes from this form's own lookup,
 * /api/campaigns/public/lead/<code>?form=<form>, which answers only what
 * ruling 75 allows this form. With LEAD_PREFILL on, the lookup also answers
 * the person's own details (D2): they are filled in, the banner greets them by
 * first name, and a "Not you? Clear the form" line empties every box this
 * script filled. The lead code stays: the submission is credited to the link
 * that opened the form (ruling 73). Off, the lookup answers the company half.
 * ?prospect= (the CRM id) is still read for one release.
 */
(function () {
  "use strict";
  var ID = /^[A-Za-z0-9]{1,32}$/;
  var TOKEN = /^[a-z0-9]{6,16}$/i;
  var params = new URLSearchParams(window.location.search);
  var campaign = (params.get("campaign") || "").trim();
  var link = (params.get("link") || "").trim().toLowerCase();
  var prospect = (params.get("prospect") || "").trim();
  var lead = (params.get("lead") || "").trim().toLowerCase();
  // The form this page is, by its address, as ruling 75's table names it.
  var FORMS = { "client-intake": 1, "info-request": 1, "volunteer": 1, "partner": 1, "sponsor": 1 };
  var first = (window.location.pathname.split("/")[1] || "");
  var formKey = FORMS[first] ? first : "";

  function set(id, value) { var el = document.getElementById(id); if (el) el.value = value; return el; }
  var filled = [];   // the boxes the lead lookup filled, for "Not you?"
  function fill(id, value, track) {
    var el = document.getElementById(id);
    if (el && value && !el.value) {
      el.value = value;
      el.dispatchEvent(new Event("input", { bubbles: true }));
      if (track) filled.push(el);
    }
  }

  // The banner reads "<First name> — you arrived through <campaign>." once both
  // the campaign's name and the person's first name are known.
  var greetName = "";
  function greet() {
    var banner = document.getElementById("campaign_banner");
    if (!banner || banner.hidden || !greetName) return;
    var lead = banner.firstChild;
    if (lead && lead.nodeType === 3) lead.nodeValue = greetName + " \u2014 you arrived through ";
  }
  function ungreet() {
    var banner = document.getElementById("campaign_banner");
    var lead = banner && banner.firstChild;
    if (lead && lead.nodeType === 3) lead.nodeValue = "You arrived through ";
    greetName = "";
  }

  function offerNotYou() {
    if (!filled.length || document.getElementById("lead_not_you")) return;
    var line = document.createElement("p");
    line.className = "intake__referral intake__not-you";
    line.id = "lead_not_you";
    line.appendChild(document.createTextNode("Not you? "));
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "intake__not-you-btn";
    btn.textContent = "Clear the form";
    btn.addEventListener("click", function () {
      filled.forEach(function (el) {
        el.value = "";
        el.dispatchEvent(new Event("input", { bubbles: true }));
        el.dispatchEvent(new Event("change", { bubbles: true }));
      });
      filled = [];
      ungreet();
      line.remove();
    });
    line.appendChild(btn);
    var banner = document.getElementById("campaign_banner");
    if (banner && banner.parentNode) banner.parentNode.insertBefore(line, banner.nextSibling);
  }

  if (ID.test(campaign)) set("campaign_id", campaign); else campaign = "";
  if (TOKEN.test(link)) set("campaign_link", link); else link = "";
  if (ID.test(prospect)) set("prospect_id", prospect); else prospect = "";
  if (TOKEN.test(lead)) set("lead_code", lead); else lead = "";
  // Which website button brought the visitor (Association ruling 35), such as
  // "mentor-profile". Courtesy data: anything that is not a plain tag is ignored.
  var placement = (params.get("placement") || "").trim().toLowerCase();
  if (/^[a-z0-9-]{1,64}$/.test(placement)) set("button_placement", placement);

  if (campaign) {
    fetch("/api/campaigns/public/" + encodeURIComponent(campaign), { headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (body) {
        var name = body && body.campaign && body.campaign.name;
        var banner = document.getElementById("campaign_banner");
        var slot = document.getElementById("campaign_banner_name");
        if (!name || !banner || !slot) return;
        slot.textContent = name;
        banner.hidden = false;
        greet();
      })
      .catch(function () { /* the id still rides with the submission */ });
  }

  function fillBusiness(p, track) {
    // Each form names its own inputs; fill whichever of the usual ids exist.
    // "company" is the information request's, the partner's and the funder's box.
    fill("business_name", p.businessName, track); fill("company_name", p.businessName, track);
    fill("organization", p.businessName, track); fill("company", p.businessName, track);
    fill("business_website", p.website, track); fill("website", p.website, track);
    fill("business_street", p.street, track); fill("street", p.street, track); fill("address_street", p.street, track);
    fill("business_city", p.city, track); fill("city", p.city, track); fill("address_city", p.city, track);
    fill("business_state", p.state, track); fill("state", p.state, track); fill("address_state", p.state, track);
    fill("business_zip", p.zip, track); fill("zip_code", p.zip, track); fill("zip", p.zip, track);
    fill("address_zip", p.zip, track);
  }

  function fillPerson(l) {
    fill("first_name", l.firstName, true); fill("last_name", l.lastName, true);
    fill("email", l.email, true); fill("confirm_email", l.email, true);
    // The CRM stores +1XXXXXXXXXX; show the number the way a person writes it.
    var phone = l.phone || "";
    var d = phone.replace(/\D/g, "");
    if (d.length === 11 && d.charAt(0) === "1") d = d.slice(1);
    if (d.length === 10) phone = "(" + d.slice(0, 3) + ") " + d.slice(3, 6) + "-" + d.slice(6);
    fill("phone", phone, true);
    if (l.zip) fill("zip_code", l.zip, true);
  }

  if (lead && formKey) {
    fetch("/api/campaigns/public/lead/" + encodeURIComponent(lead) + "?form=" + encodeURIComponent(formKey),
          { headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (body) {
        var l = body && body.lead;
        if (!l) return;   // a code that names nobody: the form opens empty
        // The person's details answer only with LEAD_PREFILL on (the server decides).
        var person = !!(l.firstName || l.lastName || l.email || l.phone);
        if (person) fillPerson(l);
        fillBusiness({ businessName: l.companyName, website: l.companyWebsite, street: l.companyStreet,
                       city: l.companyCity, state: l.companyState, zip: l.companyZip }, person);
        if (person) {
          greetName = l.firstName || "";
          greet();
          offerNotYou();
        }
      })
      .catch(function () {});
  } else if (prospect) {
    fetch("/api/campaigns/prospect/" + encodeURIComponent(prospect), { headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (body) {
        var p = body && body.prospect;
        if (p) fillBusiness(p);
      })
      .catch(function () {});
  }

  // The landing page's handoff: the person's details, in the browser only.
  try {
    var raw = sessionStorage.getItem("cbm-prospect-handoff");
    if (raw && (lead || prospect || campaign)) {
      sessionStorage.removeItem("cbm-prospect-handoff");
      var h = JSON.parse(raw);
      if (h && Date.now() - (h.at || 0) < 15 * 60 * 1000) {
        fill("first_name", h.firstName); fill("last_name", h.lastName);
        fill("email", h.email); fill("confirm_email", h.email); fill("phone", h.phone);
        var mk = document.getElementById("marketing_consent");
        if (mk && h.marketing) mk.checked = true;
        var sms = document.getElementById("sms_consent");
        if (sms && h.sms) sms.checked = true;
      }
    }
  } catch (_) { /* a browser without storage still gets the form */ }
})();
