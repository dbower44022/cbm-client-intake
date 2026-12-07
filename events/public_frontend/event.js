/* One event's public page, at /webinars/<slug>.
 *
 * The head of this document — title, description, Open Graph tags — is filled
 * SERVER-SIDE before the page is sent, because a social crawler runs no
 * JavaScript. What this script does is fill the body and run the registration
 * form. The slug is on <body data-event-slug>, put there by the same server
 * render, so this page never has to parse its own URL.
 *
 * Reads the public API only, so the publish gate applies: an unpublished event
 * never reaches here — the server 404s first.
 */
(function () {
  "use strict";

  function $(id) { return document.getElementById(id); }

  function message(text, kind) {
    var box = $("msg");
    box.textContent = text || "";
    box.className = "pub__msg" + (kind ? " pub__msg--" + kind : "");
    box.hidden = !text;
  }

  function slug() {
    return (document.body.getAttribute("data-event-slug") || "").trim();
  }

  /* The body — hero, eyebrow, title, when-line, summary, facts, overview and
     syllabus — is rendered by /shared/event-body.js, which the portal's member
     page shares (F5-1). This file keeps the page's chrome and its sign-up form. */

  async function getJson(path) {
    var resp = await fetch(path, { credentials: "omit" });
    if (!resp.ok) throw new Error("Request failed (" + resp.status + ")");
    return resp.json();
  }

  function wireLogo() {
    var img = $("brandLogo");
    if (!img) return;
    var src = (img.getAttribute("src") || "").trim();
    if (src && src.indexOf("{{") !== 0) {
      img.hidden = false;
      img.addEventListener("error", function () { img.hidden = true; });
    }
  }

  // Whether the loaded session is full, for the answer after a registration.
  var sessionFull = false;

  async function load() {
    var s = slug();
    if (!s) {
      message("This event could not be found.", "error");
      return;
    }
    var event;
    try {
      event = (await getJson("/api/events/" + encodeURIComponent(s))).event;
    } catch (err) {
      message("We could not load this session just now. Please try again shortly.", "error");
      return;
    }

    CBMEventBody.fill(event, event.seatsRemaining != null
      ? [["Seats remaining", String(event.seatsRemaining)]] : []);

    // Registration closed is a fact about the event, not an error — say so
    // where the form would have been, and keep the page readable.
    if (!event.registrationOpen) {
      $("signupSub").textContent =
        "Registration for this session is closed. Browse what else is coming up.";
      var grid = document.querySelector(".pub__signupgrid");
      if (grid) grid.hidden = true;
      $("registerBtn").textContent = "See other sessions";
      $("registerBtn").addEventListener("click", function () {
        window.location.href = "/webinars/";
      });
    } else if (event.hostUrl) {
      // Run by an outside host (D3-4): no form here, the host takes it.
      $("signupSub").textContent =
        "This session is run by an outside host. Register on their site.";
      Array.prototype.forEach.call(
        document.querySelectorAll(".pub__signupgrid, .pub__consent"),
        function (node) { node.hidden = true; }
      );
      $("registerBtn").textContent = "Register with the host";
      $("registerBtn").addEventListener("click", function () {
        window.open(event.hostUrl, "_blank", "noopener");
      });
    } else {
      sessionFull = !!event.full;
      if (event.full) {
        // Full is not closed (EV-15): the registration joins the waiting list.
        $("signupSub").textContent =
          "This session is full. Register to join the waiting list.";
        $("registerBtn").textContent = "Join the waiting list";
      }
      $("registerBtn").addEventListener("click", submit);
    }

    $("eventBody").hidden = false;
    prefillFromLink();
  }

  // A campaign link's person fills the form in (build plan § 7d.6 D2;
  // LEAD_PREFILL). "Not you?" empties what was filled; the lead code still
  // rides the registration (ruling 73).
  var PERSON = ["firstName", "lastName", "email", "phone", "zip"];
  function prefillFromLink() {
    if (!window.CBMLeadPrefill || !$("notYou")) return;
    window.CBMLeadPrefill.get("event-registration").then(function (v) {
      if (!v) return;
      var any = false;
      PERSON.forEach(function (id) {
        var box = $(id);
        if (box && v[id] && !box.value) { box.value = v[id]; any = true; }
      });
      $("notYou").hidden = !any;
    });
    $("notYouBtn").addEventListener("click", function () {
      PERSON.forEach(function (id) { var box = $(id); if (box) box.value = ""; });
      $("notYou").hidden = true;
      $("firstName").focus();
    });
  }

  function campaignParam(name) {
    try {
      var v = (new URLSearchParams(window.location.search).get(name) || "").trim();
      return v && /^[A-Za-z0-9]{1,32}$/.test(v) ? v : null;
    } catch (_) { return null; }
  }

  async function submit() {
    var out = $("registerResult");
    out.hidden = false;
    var body = {
      submission_token: (window.crypto && window.crypto.randomUUID)
        ? window.crypto.randomUUID()
        : "web-" + String(Date.now()) + "-" + String(Math.floor(Math.random() * 1e9)),
      company_url: ($("companyUrl").value || ""),   // honeypot
      first_name: ($("firstName").value || "").trim(),
      last_name: ($("lastName").value || "").trim(),
      email: ($("email").value || "").trim(),
      phone: ($("phone").value || "").trim(),
      zip_code: ($("zip").value || "").trim(),
      // What the visitor actually ticked. The label names the three documents
      // and links them, so a true here is a real agreement rather than an
      // assumption drawn from small print.
      consent: !!$("consent").checked,
      sms_consent: !!($("smsConsent") && $("smsConsent").checked),
      campaign_id: campaignParam("campaign"),
      campaign_link: campaignParam("link"),
      lead_code: campaignParam("lead"),   // the person's lead code (build plan § 7d.3)
    };
    // Never disable the button — validate on click and name what is missing.
    if (!body.first_name || !body.email) {
      out.textContent = "Please give at least your first name and email address.";
      out.className = "pub__result pub__result--error";
      return;
    }
    if (!body.consent) {
      out.textContent = "Please tick the box to agree before registering.";
      out.className = "pub__result pub__result--error";
      return;
    }
    out.textContent = "Registering…";
    out.className = "pub__result";
    try {
      var resp = await fetch("/api/events/" + encodeURIComponent(slug()) + "/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        credentials: "omit",
      });
      var data = null;
      try { data = await resp.json(); } catch (e) { /* no body */ }
      if (!resp.ok) {
        throw new Error((data && (data.detail || data.message))
          || "We could not complete your registration.");
      }
      // With async delivery the response returns before the orchestrator has
      // run, so whether this became a seat or a waiting-list place is NOT
      // known here (capacity is evaluated at delivery time, EV-15). Say the
      // one thing that is true either way; the confirmation email carries
      // which it was.
      out.textContent = (data && data.waitlisted) || sessionFull
        ? "You are on the waiting list. We will email you if a place opens up."
        : "Thanks \u2014 we have your registration. Check your email for the details.";
      out.className = "pub__result pub__result--ok";
      // The form is finished: lock the fields and the button so the same
      // registration cannot be typed over or sent twice (a second click used
      // to post again and land in the near-duplicate hold).
      ["firstName", "lastName", "email", "phone", "zip", "consent", "smsConsent"].forEach(function (id) {
        var elx = $(id); if (elx) elx.disabled = true;
      });
      $("registerBtn").disabled = true;
      $("registerBtn").textContent = "Registered";
    } catch (err) {
      out.textContent = err.message;
      out.className = "pub__result pub__result--error";
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    wireLogo();
    load();
  });
})();
