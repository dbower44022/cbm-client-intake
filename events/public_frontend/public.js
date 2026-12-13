/* The public workshops-and-webinars programme, at /webinars/.
 *
 * This is the page the marketing site redirects to. It drives the SAME renderer
 * the website preview drives (/events-plugin/cbm-events.js) against this
 * deployment's own public API, so what a visitor sees here and what staff see
 * in the preview are one code path, not two that have to be kept in step.
 *
 * Public and unauthenticated: it reads only /api/events/*, which serves
 * published, non-cancelled events and nothing else. The publish gate is the
 * whole boundary to this page.
 */
(function () {
  "use strict";

  function $(id) { return document.getElementById(id); }

  var signupModal = null;
  //: The search text the list currently reflects, so clearing the box can tell
  //: "there was a search to undo" from "there never was one".
  var lastQuery = "";

  function message(text, kind) {
    var box = $("msg");
    if (!box) return;
    box.textContent = text || "";
    box.className = "pub__msg" + (kind ? " pub__msg--" + kind : "");
    box.hidden = !text;
  }

  async function getJson(path) {
    var resp = await fetch(path, { credentials: "omit" });
    if (!resp.ok) throw new Error("Request failed (" + resp.status + ")");
    return resp.json();
  }

  /* The real registration POST behind the modal's submit.
   *
   * `consent` is now what the visitor actually TICKED (Doug, 2026-09-13). The
   * dialog names the three documents and links them, and refuses to submit
   * until the box is ticked, so a true here means a person agreed to the three
   * things the record is about to claim they agreed to. It used to be hardcoded
   * false — the old line mentioned only emails, so recording three acceptances
   * would have been untrue, and recording none was the lesser wrong. */
  // Campaign attribution (prospect marketing § 3.7): the id and link token a
  // visitor arrived with ride the registration (the calendar modal) and are
  // carried on every event address this page renders (Phase 2, the
  // carry-through), so the event page's own form receives them too. Honest
  // limit: a visitor who types an event's address afresh has left the campaign.
  function campaignParam(name) {
    try {
      var v = (new URLSearchParams(window.location.search).get(name) || "").trim();
      return v && /^[A-Za-z0-9]{1,32}$/.test(v) ? v : null;
    } catch (_) { return null; }
  }

  function campaignQuery() {
    var c = campaignParam("campaign"), l = campaignParam("link");
    if (!c) return "";
    var d = campaignParam("lead");
    return "campaign=" + encodeURIComponent(c) + (l ? "&link=" + encodeURIComponent(l) : "")
      + (d ? "&lead=" + encodeURIComponent(d) : "");
  }

  async function register(item, fields) {
    var body = {
      submission_token: (window.crypto && window.crypto.randomUUID)
        ? window.crypto.randomUUID()
        : "web-" + String(Date.now()) + "-" + String(Math.floor(Math.random() * 1e9)),
      company_url: "",          // the honeypot; real visitors never fill it
      first_name: fields.firstName,
      last_name: fields.lastName,
      email: fields.email,
      phone: fields.phone,
      zip_code: fields.zip,
      consent: !!fields.consent,
      sms_consent: !!fields.smsConsent,
      campaign_id: campaignParam("campaign"),
      campaign_link: campaignParam("link"),
      lead_code: campaignParam("lead"),   // the person's lead code (build plan § 7d.3)
    };
    var resp = await fetch(
      "/api/events/" + encodeURIComponent(item.slug || "") + "/register",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        credentials: "omit",
      }
    );
    var data = null;
    try { data = await resp.json(); } catch (e) { /* no body */ }
    if (!resp.ok) {
      throw new Error((data && (data.detail || data.message)) || ("HTTP " + resp.status));
    }
    return data || {};
  }

  async function loadCalendar() {
    var data = await getJson("/api/events/upcoming");
    var items = data.webinars || [];
    window.CBMEvents.renderCalendar($("calendar"), items, {
      onSignUp: function (item) {
        // Buttons are never disabled — say what is wrong on click. An event
        // with no slug has no registration address, which is a staff-side data
        // gap, not something the visitor did.
        if (!item.slug) {
          message(
            "This session cannot be registered for online yet. Please contact us and we will sign you up.",
            "error"
          );
          return;
        }
        signupModal.open(item);
      },
    });
  }

  /* The topic dropdown is filled from the response, which lists only subjects
   * that actually have a recording. Rebuilt only when the set changes, so the
   * reader's current choice is never yanked out from under them by a reload. */
  function fillTopics(topics) {
    var select = $("topicFilter");
    var signature = (topics || []).join("|");
    if (select.dataset.signature === signature) return;
    select.dataset.signature = signature;
    var chosen = select.value;
    select.innerHTML = "";
    var all = document.createElement("option");
    all.value = "";
    all.textContent = "All topics";
    select.appendChild(all);
    (topics || []).forEach(function (topic) {
      var option = document.createElement("option");
      option.value = topic;
      option.textContent = topic;
      select.appendChild(option);
    });
    // Keep the chosen topic if it still exists; otherwise fall back to all.
    select.value = (topics || []).indexOf(chosen) >= 0 ? chosen : "";
    // One topic is not a choice, it is furniture.
    $("topicFilterRow").hidden = (topics || []).length < 2;
    describeSearchScope();
  }

  /* Say what the search box will actually search. The topic narrows first and
   * the search runs inside it, which the reading order implies and this makes
   * explicit — otherwise an empty result while a topic is set looks like the
   * search is broken rather than scoped. */
  function describeSearchScope() {
    var topic = ($("topicFilter").value || "").trim();
    $("searchBox").placeholder = topic
      ? "Search within " + topic + "…"
      : "Search recorded webinars…";
  }

  async function loadRecordings() {
    var q = ($("searchBox").value || "").trim();
    var topic = ($("topicFilter").value || "").trim();
    lastQuery = q;
    var data = await getJson(
      "/api/events/recordings?limit=24"
      + (q ? "&q=" + encodeURIComponent(q) : "")
      + (topic ? "&topic=" + encodeURIComponent(topic) : "")
    );
    var items = data.recordings || [];
    fillTopics(data.topics);
    // The site labels its default list "Most Recent". A filtered or searched
    // list is not that, so the label goes away while one is showing.
    $("recordingsLabel").hidden = !!q || !!topic || !items.length;
    window.CBMEvents.renderRecordings($("recordings"), items, {
      onPlay: function (item) {
        if (item.recordingUrl) window.open(item.recordingUrl, "_blank", "noopener");
      },
    });
  }

  async function loadAll() {
    message("");
    try {
      await Promise.all([loadCalendar(), loadRecordings()]);
    } catch (err) {
      message(
        "The programme could not load. Try again in a moment.",
        "error"
      );
    }
  }

  function wireContact() {
    // The address is substituted server-side into the markup; with none
    // configured the invitation still reads sensibly, it just has no mailto.
    var link = $("contactLink");
    var address = link ? (link.textContent || "").trim() : "";
    var looksLikeAddress = address.indexOf("@") > 0;
    if (looksLikeAddress) {
      link.href = "mailto:" + address;
      $("contactLine").hidden = false;
      $("contactBtn").href = "mailto:" + address;
    } else {
      // No address: the button falls back to the website's own contact page
      // rather than sitting there doing nothing.
      var back = document.querySelector(".pub__back");
      $("contactBtn").href = back ? back.getAttribute("href") : "#";
    }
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

  document.addEventListener("DOMContentLoaded", function () {
    wireLogo();
    wireContact();
    if (!window.CBMEvents) {
      message("The programme could not be loaded. Please try again shortly.", "error");
      return;
    }
    // Each event's own page is served by this app at /webinars/<slug>.
    window.CBMEvents.config.eventUrlBase = "/webinars/";
    // The campaign carry-through: a campaign on THIS page rides to every event
    // page it links to (prospect marketing § 3.7).
    window.CBMEvents.config.eventUrlQuery = campaignQuery();
    // The three documents the consent tick names. Substituted server-side as
    // this file is served, so a chapter points at its own without a code
    // change; the renderer itself is served without substitution, which is why
    // it takes them from here rather than carrying them.
    window.CBMEvents.config.policies = {
      terms: "{{policyTerms}}",
      privacy: "{{policyPrivacy}}",
      conduct: "{{policyClientConduct}}",
    };
    signupModal = window.CBMEvents.mountSignupModal(
      document.querySelector(".cbm-wb"), {
        register: register,
        // A campaign link's person fills the window in (D2; LEAD_PREFILL).
        prefill: function () {
          return window.CBMLeadPrefill ? window.CBMLeadPrefill.get("event-registration") : null;
        },
      }
    );
    $("searchBtn").addEventListener("click", function () {
      loadRecordings().catch(function () {
        message("The recording search did not work. Try again in a moment.", "error");
      });
    });
    $("searchBox").addEventListener("keydown", function (ev) {
      if (ev.key === "Enter") { ev.preventDefault(); $("searchBtn").click(); }
    });
    // Choosing a topic filters immediately — a dropdown that needs a second
    // button pressed after it reads as broken.
    $("topicFilter").addEventListener("change", function () {
      describeSearchScope();
      loadRecordings().catch(function () {
        message("The recordings could not be filtered. Try again in a moment.", "error");
      });
    });
    // Clearing the box restores the full list on its own. The native clear
    // control in a search field is an "x" that looks like it undoes the search,
    // so leaving the old results up until Search is pressed again reads as
    // broken. Fires on the "x", on select-all-delete, and on backspacing to
    // empty; `input` rather than the `search` event because Firefox does not
    // raise that one. Only when it BECOMES empty, so it is not a keystroke
    // search.
    $("searchBox").addEventListener("input", function () {
      if (($("searchBox").value || "").trim() === "" && lastQuery !== "") {
        loadRecordings().catch(function () {
          message("The recordings could not be reloaded. Try again in a moment.", "error");
        });
      }
    });
    loadAll();
  });
})();
