/* Ambassador Activity — the member's page (prds/Ambassador Program/
   ambassador-program-prd.md § 3; decisions AM1, AM3a, AM7).

   1. Ask the server who is signed in. No valid sign-in: draw the shared
      sign-in box here (frontend/shared/signin.js), then the form.
   2. The form: date, one of six activities, who it was (filled in from our
      records when the email or name is known; every field editable, a
      correction saved on the report only), this person is…, follow-up, note.
   3. Save: the same thank-you every time. It never says whether, or where,
      the contact was found.
   4. My activity: the member's own reports, with Correct inside the window.
   5. Which social media platform (rulings AP1 to AP6, Doug 12-13-26): tick
      boxes under the post activity, and "Which one?" beside Other. Offered
      only when the server read the field and its options from the CRM
      (session.platforms); without it the page is as it was.
   6. The ZIP code (ruling AP8): an optional box on every activity but the
      post activity, labelled "Zipcode", on the title and phone row;
      offered only when the CRM has the field (session.zip).
   7. An event and a success story have a form of their own (topic 172 item 3,
      Doug 12-24-26; session.forms): each question only when the CRM has its
      field, and the note asks for the event or the story until then. The
      person block of an event opens only when someone was met
      (activities[].person). What was typed stays in a question that is put
      away, and only the questions on screen are sent.

   Buttons are never disabled for validation: a click says what is missing. */
(function () {
  "use strict";

  var API = "/ambassador/api";
  var $ = function (id) { return document.getElementById(id); };
  var S = {
    session: null, activity: "", kind: "", agree: null, followUp: null,
    met: null, consent: "",   // the person block's question; the story's agreement
    found: null,        // {field: value} filled from our records
    lookedUp: "",       // the email last looked up
    companyId: "", contactId: "", token: "", editing: null, mine: [], grid: null,
    platforms: null, editPlatforms: null   // the two tick-box sets, when the CRM has the field
  };
  var CONTACT_FIELDS = { cEmail: "email", cFirst: "firstName", cLast: "lastName",
                         cOrg: "organization", cTitle: "title", cPhone: "phone" };
  var FIELD_WORDS = { email: "Email", firstName: "First name", lastName: "Last name",
                      organization: "Organization", title: "Title", phone: "Phone" };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }

  function newToken() {
    var a = new Uint8Array(16);
    (window.crypto || window.msCrypto).getRandomValues(a);
    return Array.prototype.map.call(a, function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
  }

  function api(path, opts) {
    opts = opts || {};
    opts.credentials = "same-origin";
    if (opts.body && !opts.headers) opts.headers = { "Content-Type": "application/json" };
    return fetch(API + path, opts).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) {
        if (!r.ok) {
          var detail = d && d.detail;
          if (Array.isArray(detail)) detail = "Something in the form was not accepted. Check each answer.";
          var e = new Error(detail || ("The server answered " + r.status + "."));
          e.status = r.status;
          throw e;
        }
        return d;
      });
    });
  }

  function say(p, text) { p.textContent = text || ""; p.hidden = !text; }

  // --- which social media platform ----------------------------------------------

  // What is missing from a post report's platforms, in the server's own
  // words, or "" when the answer is complete. Pure: no page state.
  function platformProblem(ticked, otherText, def) {
    if (!def) return "";
    if (!ticked || !ticked.length) return def.missing;
    if (ticked.indexOf(def.other) !== -1 && !String(otherText || "").trim()) return def.otherMissing;
    return "";
  }

  // "Facebook, LinkedIn, Other: Nextdoor", for a list row. Pure.
  function platformWords(list, otherText, otherValue) {
    return (list || []).map(function (v) {
      return v === otherValue && otherText ? v + ": " + otherText : v;
    }).join(", ");
  }

  // The ZIP code box's label for an activity, or "" when that activity takes
  // none (the post activity) or the CRM has no such field. Pure.
  function zipLabel(activity, def) {
    return (def && def.labels && def.labels[activity]) || "";
  }

  // What is wrong with a typed ZIP code, or "": empty is allowed. Pure.
  function zipProblem(text, def) {
    var t = String(text || "").trim();
    if (!def || !t) return "";
    return /^\d{5}(-\d{4})?$/.test(t) ? "" : def.invalid;
  }

  // Show the box with the activity's label, or hide and clear it.
  function showZip(fieldId, labelId, inputId, activity) {
    var label = zipLabel(activity, S.session.zip);
    $(fieldId).hidden = !label;
    // In the form the box shares the title and phone row; an event's stands
    // among the event's own questions, and the two are never each other's.
    if (fieldId === "zipQ") {
      var event = activity === S.session.forms.event.activity;
      var home = event ? $("eventGrid") : $("titlePhoneZip");
      if ($("zipQ").parentNode !== home) {
        $(inputId).value = "";
        home.insertBefore($("zipQ"), event ? $("peopleReachedField") : null);
      }
      $("titlePhoneZip").classList.toggle("am__tpz--zip", !!label && !event);
      $("titlePhoneZip").parentNode.classList.toggle("am__grid--zip", !!label && !event);
    }
    if (!label) { $(inputId).value = ""; return; }
    // Marked as its neighbours Title and Phone are: with no "(optional)".
    $(labelId).textContent = label;
  }

  // --- an event's and a story's own questions -------------------------------------

  // The form of an activity that has one (session.forms), or null. Pure.
  function ownForm(activity, forms) {
    var own = null;
    ["event", "story"].forEach(function (k) {
      if (forms && forms[k] && forms[k].activity === activity) own = forms[k];
    });
    return own;
  }

  // What is wrong with an event's or a story's answers, as {field, text}, or
  // null. ``needed(field)`` is false for a report that never had that answer. Pure.
  function ownProblem(own, values, needed) {
    if (!own) return null;
    var empty = own.required.filter(function (f) {
      return needed(f) && !String(values[f] || "").trim();
    })[0];
    if (empty) return { field: empty, text: own.missing[empty] };
    var n = String(values.peopleReached || "").replace(/,/g, "").trim();
    if (own.fields.indexOf("peopleReached") !== -1 && n && !/^[0-9]+$/.test(n)) {
      return { field: "peopleReached", text: own.peopleInvalid };
    }
    return null;
  }

  // The help under the note, for the activity and the follow-up answer. Pure.
  function noteWords(activity, followUp, forms) {
    var plain = "Keep client details and confidential mentoring information out of this form.";
    var own = ownForm(activity, forms);
    if (followUp) {
      return "Tell us what help you need. " + ((own && own.noteHelp)
        || (own ? "" : "An event or organization name helps."));
    }
    if (own && own.noteHelp) return own.noteHelp;
    if (own && own === forms.story) return "Leave out anything said in confidence in a mentoring session.";
    return own ? plain : "An event or organization name helps. " + plain;
  }

  function showNote() {
    $("noteHelp").textContent = noteWords(S.activity, S.followUp, S.session.forms).trim();
  }

  // Each of the five questions, in the form: on screen for its activity, when
  // the CRM has its field.
  function showOwn() {
    var forms = S.session.forms, own = ownForm(S.activity, forms);
    forms.event.fields.concat(forms.story.fields).forEach(function (f) {
      $(f + "Field").hidden = !own || own.fields.indexOf(f) === -1;
    });
    // The event's heading needs a question under it: its ZIP code is one.
    $("eventQ").hidden = !(own && own === forms.event && (own.fields.length || zipLabel(S.activity, S.session.zip)));
  }

  function ownValues() {
    return { eventName: $("eventName").value.trim(), eventHost: $("eventHost").value.trim(),
             peopleReached: $("peopleReached").value.trim(), storyText: $("storyText").value.trim(),
             storyConsent: S.consent };
  }

  // One set of tick boxes with its "Which one?" box: the form has one, the
  // Correct window another.
  function platformPicker(ids, def) {
    var block = $(ids.block), ticks = $(ids.ticks), otherField = $(ids.otherField), other = $(ids.other);
    other.maxLength = def.otherMax;
    def.options.forEach(function (name) {
      var label = el("label", "am__tick");
      var box = document.createElement("input");
      box.type = "checkbox"; box.value = name;
      label.appendChild(box);
      label.appendChild(document.createTextNode(name));
      ticks.appendChild(label);
    });
    function boxes() { return Array.prototype.slice.call(ticks.querySelectorAll("input")); }
    function syncOther() {
      var on = boxes().some(function (b) { return b.checked && b.value === def.other; });
      otherField.hidden = !on;
      if (!on) other.value = "";
    }
    ticks.addEventListener("change", syncOther);
    var api = {
      set: function (values, otherText) {
        boxes().forEach(function (b) { b.checked = (values || []).indexOf(b.value) !== -1; });
        other.value = otherText || "";
        syncOther();
      },
      show: function (on) {
        if (!on) api.set([], "");
        block.hidden = !on;
      },
      showing: function () { return !block.hidden; },
      ticked: function () {
        return boxes().filter(function (b) { return b.checked; }).map(function (b) { return b.value; });
      },
      otherText: function () { return other.value.trim(); },
      // Where the cursor goes when the answer is incomplete.
      focus: function () {
        if (!otherField.hidden && api.ticked().length) other.focus(); else boxes()[0].focus();
      }
    };
    return api;
  }

  function fail(text) {
    say($("msgText"), text);
    $("msgView").hidden = false;
    ["formView", "mineView", "doneView", "signin"].forEach(function (id) { $(id).hidden = true; });
  }

  // --- start: who is signed in ------------------------------------------------

  function start() {
    var p = api("/session").then(function (s) {
      S.session = s;
      $("signin").hidden = true;
      $("userBar").hidden = false;
      $("whoName").textContent = s.user.name || s.user.userName;
      $("reviewLink").hidden = !s.isReviewer;
      if (!s.canLog) {
        fail("Your account is not set up to log ambassador activities. Ask the program team to add you.");
        return;
      }
      if (!s.built) {
        fail("The Ambassador Program is not set up in the CRM yet. Ask the program team.");
        return;
      }
      buildForm();
      resetForm();
      $("formView").hidden = false;
      loadMine();
    }).catch(function (e) {
      if (e.status === 401) {
        $("userBar").hidden = true;
        $("signin").hidden = false;
        CBMSignIn.mount($("signin"), {
          title: "Sign in to log an activity",
          onSignedIn: start
        });
        return;
      }
      if (e.status === 404) { fail("The Ambassador Program is not switched on."); return; }
      fail(e.message);
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(document.querySelector(".am"), p);
  }

  // --- the form ------------------------------------------------------------

  function choiceButton(label, value, attr) {
    var b = el("button", "am__choice", label);
    b.type = "button";
    b.setAttribute("aria-pressed", "false");
    b.setAttribute(attr, value);
    return b;
  }

  function press(container, selector, value, attr) {
    Array.prototype.forEach.call(container.querySelectorAll(selector), function (b) {
      b.setAttribute("aria-pressed", b.getAttribute(attr) === value ? "true" : "false");
    });
  }

  var built = false;
  function buildForm() {
    if (built) return;
    built = true;
    var acts = $("actChoices");
    S.session.activities.forEach(function (a) {
      acts.appendChild(choiceButton(a.label, a.value, "data-act"));
    });
    acts.addEventListener("click", function (ev) {
      var b = ev.target.closest("[data-act]");
      if (!b) return;
      S.activity = b.getAttribute("data-act");
      press(acts, "[data-act]", S.activity, "data-act");
      // Someone already typed is never put out of sight by a new choice.
      S.met = personTyped() ? true : null;
      showContact();
    });
    var kinds = $("kindChoices");
    S.session.personKinds.forEach(function (k) {
      kinds.appendChild(choiceButton(k.label, k.value, "data-kind"));
    });
    kinds.addEventListener("click", function (ev) {
      var b = ev.target.closest("[data-kind]");
      if (!b) return;
      setKind(b.getAttribute("data-kind"));
    });
    document.querySelector("[data-agree]").parentNode.addEventListener("click", function (ev) {
      var b = ev.target.closest("[data-agree]");
      if (!b) return;
      S.agree = b.getAttribute("data-agree") === "yes";
      press(b.parentNode, "[data-agree]", b.getAttribute("data-agree"), "data-agree");
    });
    document.querySelector("[data-fu]").parentNode.addEventListener("click", function (ev) {
      var b = ev.target.closest("[data-fu]");
      if (!b) return;
      S.followUp = b.getAttribute("data-fu") === "yes";
      press(b.parentNode, "[data-fu]", b.getAttribute("data-fu"), "data-fu");
      showNote();
    });
    $("metQ").addEventListener("click", function (ev) {
      var b = ev.target.closest("[data-met]");
      if (!b) return;
      S.met = b.getAttribute("data-met") === "yes";
      showContact();
    });
    var consent = $("consentChoices"), editConsent = $("editConsent");
    S.session.forms.story.consent.forEach(function (c) {
      consent.appendChild(choiceButton(c, c, "data-consent"));
    });
    consent.addEventListener("click", function (ev) {
      var b = ev.target.closest("[data-consent]");
      if (!b) return;
      S.consent = b.getAttribute("data-consent");
      press(consent, "[data-consent]", S.consent, "data-consent");
    });
    [""].concat(S.session.forms.story.consent).forEach(function (c) {
      var o = el("option", null, c || "Not answered"); o.value = c; editConsent.appendChild(o);
    });
    $("storyCare").textContent = S.session.forms.story.care;
    var editType = $("editType");
    S.session.activities.forEach(function (a) {
      var o = el("option", null, a.label); o.value = a.value; editType.appendChild(o);
    });
    if (S.session.platforms) {
      S.platforms = platformPicker({ block: "platformQ", ticks: "platformTicks",
        otherField: "platformOtherField", other: "platformOther" }, S.session.platforms);
      S.editPlatforms = platformPicker({ block: "editPlatformQ", ticks: "editPlatformTicks",
        otherField: "editPlatformOtherField", other: "editPlatformOther" }, S.session.platforms);
      editType.addEventListener("change", function () {
        S.editPlatforms.show(editType.value === S.session.platforms.activity);
      });
    }
    editType.addEventListener("change", function () {
      showZip("editZipField", "editZipLabel", "editZip", editType.value);
      showEditOwn(editType.value);
    });

    $("cEmail").addEventListener("change", lookupEmail);
    $("cEmail").addEventListener("blur", lookupEmail);
    $("cFirst").addEventListener("input", searchPeople);
    $("cLast").addEventListener("input", searchPeople);
    $("cOrg").addEventListener("input", function () { S.companyId = ""; $("companyPick").hidden = true; });
    $("notThisPerson").addEventListener("click", notThisPerson);
    $("reportForm").addEventListener("submit", save);
    $("anotherBtn").addEventListener("click", function () {
      resetForm(); $("doneView").hidden = true; $("formView").hidden = false;
      window.scrollTo(0, 0);
    });
    $("editCancel").addEventListener("click", function () { $("editDialog").hidden = true; });
    $("editSave").addEventListener("click", saveCorrection);
    document.addEventListener("click", function (ev) {
      if (!ev.target.closest("#peopleList") && ev.target.id !== "cFirst" && ev.target.id !== "cLast") {
        $("peopleList").hidden = true;
      }
    });
  }

  function activityDef() {
    var a = null;
    S.session.activities.forEach(function (x) { if (x.value === S.activity) a = x; });
    return a;
  }

  function personTyped() {
    return Object.keys(CONTACT_FIELDS).some(function (id) { return $(id).value.trim(); });
  }

  function showContact() {
    var a = activityDef();
    var person = (a && a.person) || {};
    $("metQ").hidden = !person.ask;
    $("metLabel").textContent = person.ask || "";
    press($("metQ"), "[data-met]", S.met === null ? "" : (S.met ? "yes" : "no"), "data-met");
    var show = a && a.contact !== "none" && (!person.ask || S.met === true);
    $("contactBlock").hidden = !show;
    $("contactLegend").textContent = person.legend || "";
    $("kindQ").hidden = !person.kinds;
    showAgree();
    showOwn();
    showNote();
    // Any other activity hides the platforms and clears them (ruling AP1).
    if (S.platforms) S.platforms.show(S.activity === S.session.platforms.activity);
    // The post activity hides the ZIP code and clears it (ruling AP8).
    showZip("zipQ", "zipLabel", "zipCode", S.activity);
  }

  function setKind(kind) {
    S.kind = kind;
    press($("kindChoices"), "[data-kind]", kind, "data-kind");
    if (S.session.referralKinds.indexOf(kind) === -1) S.agree = null;
    showAgree();
  }

  function showAgree() {
    $("agreeQ").hidden = $("kindQ").hidden || S.session.referralKinds.indexOf(S.kind) === -1;
  }

  function resetForm() {
    S.activity = ""; S.kind = ""; S.agree = null; S.followUp = null;
    S.found = null; S.lookedUp = ""; S.companyId = ""; S.contactId = "";
    S.met = null; S.consent = "";
    S.token = newToken();
    $("actDate").value = S.session.today;
    $("actDate").max = S.session.today;
    Object.keys(CONTACT_FIELDS).forEach(function (id) {
      $(id).value = ""; $(id).classList.remove("am__filled");
    });
    ["note", "eventName", "eventHost", "peopleReached", "storyText"].forEach(function (id) { $(id).value = ""; });
    ["actChoices", "kindChoices"].forEach(function (id) {
      Array.prototype.forEach.call($(id).querySelectorAll(".am__choice"), function (b) {
        b.setAttribute("aria-pressed", "false");
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-agree],[data-fu],[data-met],[data-consent]"), function (b) {
      b.setAttribute("aria-pressed", "false");
    });
    $("contactBlock").hidden = true; $("agreeQ").hidden = true;
    if (S.platforms) S.platforms.show(false);
    showZip("zipQ", "zipLabel", "zipCode", "");
    $("metQ").hidden = true;
    showOwn(); showNote();
    $("foundNote").hidden = true; $("memberNote").hidden = true;
    $("companyPick").hidden = true; $("peopleList").hidden = true;
    say($("formError"), "");
  }

  // --- the lookups (AM3a) ----------------------------------------------------

  function fill(values, fields) {
    S.found = S.found || {};
    fields.forEach(function (f) {
      var id = null;
      Object.keys(CONTACT_FIELDS).forEach(function (k) { if (CONTACT_FIELDS[k] === f) id = k; });
      if (!id) return;
      var v = values[f] || "";
      if (!v) return;
      $(id).value = v;
      $(id).classList.add("am__filled");
      S.found[f] = v;
    });
  }

  function clearFound(keepEmail) {
    Object.keys(CONTACT_FIELDS).forEach(function (id) {
      if (S.found && S.found[CONTACT_FIELDS[id]] !== undefined && !(keepEmail && id === "cEmail")) {
        $(id).value = "";
      }
      $(id).classList.remove("am__filled");
    });
    S.found = null; S.contactId = ""; S.companyId = "";
    $("foundNote").hidden = true;
  }

  function showFound(text) {
    $("foundText").textContent = text;
    $("foundNote").hidden = false;
  }

  function usePerson(res) {
    var p = res.person;
    S.contactId = p.contactId || "";
    S.companyId = p.companyId || "";
    fill(p, ["email", "firstName", "lastName", "organization", "title", "phone"]);
    showFound("From our records.");
    if (res.isPartner && !S.kind) setKind("Existing organization");
  }

  function lookupEmail() {
    var email = $("cEmail").value.trim();
    if (!email || email === S.lookedUp) return;
    S.lookedUp = email;
    $("memberNote").hidden = true;
    $("companyPick").hidden = true;
    if (S.found) clearFound(true);
    api("/lookup/email?email=" + encodeURIComponent(email)).then(function (res) {
      if ($("cEmail").value.trim() !== email) return;
      if (res.kind === "member") { $("memberNote").hidden = false; return; }
      if (res.kind === "person") { usePerson(res); return; }
      if (res.kind === "company") {
        if (res.companies.length === 1) { useCompany(res.companies[0]); return; }
        var box = $("companyChoices"); box.textContent = "";
        res.companies.forEach(function (c) {
          var b = choiceButton(c.organization + (c.website ? " (" + c.website + ")" : ""), c.companyId, "data-company");
          b.addEventListener("click", function () { useCompany(c); $("companyPick").hidden = true; });
          box.appendChild(b);
        });
        var none = choiceButton("None of these", "", "data-company");
        none.addEventListener("click", function () { $("companyPick").hidden = true; });
        box.appendChild(none);
        $("companyPick").hidden = false;
      }
    }).catch(function () { /* a lookup that fails leaves the form as typed */ });
  }

  function useCompany(c) {
    S.companyId = c.companyId;
    fill(c, ["organization"]);
    showFound("Company from our records.");
    if (c.isPartner && !S.kind) setKind("Existing organization");
  }

  var searchTimer = null;
  function searchPeople() {
    if (S.contactId) return;   // a person is already filled in
    clearTimeout(searchTimer);
    var q = ($("cFirst").value.trim() + " " + $("cLast").value.trim()).trim();
    if (q.length < 3) { $("peopleList").hidden = true; return; }
    searchTimer = setTimeout(function () {
      api("/lookup/people?q=" + encodeURIComponent(q)).then(function (res) {
        var list = $("peopleList"); list.textContent = "";
        if (!res.people.length) { list.hidden = true; return; }
        res.people.forEach(function (p) {
          var li = el("li");
          var b = el("button", "am__suggestbtn");
          b.type = "button";
          b.appendChild(el("strong", null, (p.firstName + " " + p.lastName).trim()));
          var sub = [p.organization, p.email].filter(Boolean).join(" · ");
          if (sub) b.appendChild(el("span", null, sub));
          b.addEventListener("click", function () {
            list.hidden = true;
            api("/lookup/person/" + encodeURIComponent(p.contactId)).then(function (res2) {
              S.lookedUp = res2.person.email || "";
              usePerson(res2);
            }).catch(function () { /* left as typed */ });
          });
          li.appendChild(b);
          list.appendChild(li);
        });
        list.hidden = false;
      }).catch(function () { $("peopleList").hidden = true; });
    }, 250);
  }

  function notThisPerson() {
    clearFound(false);
    S.lookedUp = $("cEmail").value.trim();
  }

  function contactValues() {
    var out = { contactId: S.contactId, companyId: S.companyId };
    Object.keys(CONTACT_FIELDS).forEach(function (id) { out[CONTACT_FIELDS[id]] = $(id).value.trim(); });
    // A company name edited away from the one we filled in is a new name.
    if (S.found && S.found.organization !== undefined && out.organization !== S.found.organization) {
      out.companyId = "";
    }
    return out;
  }

  function corrections(values) {
    var out = [];
    if (!S.found || !S.contactId) return out;
    Object.keys(S.found).forEach(function (f) {
      if ((values[f] || "") !== (S.found[f] || "")) {
        out.push({ field: FIELD_WORDS[f] || f, ours: S.found[f] || "", theirs: values[f] || "" });
      }
    });
    return out;
  }

  // --- save -----------------------------------------------------------------

  function save(ev) {
    ev.preventDefault();
    var err = $("formError");
    say(err, "");
    var a = activityDef();
    if (!$("actDate").value) { say(err, "Enter the date you did it."); $("actDate").focus(); return; }
    if ($("actDate").value > S.session.today) { say(err, "The date cannot be in the future."); return; }
    if (!a) { say(err, "Choose what you did."); return; }
    var social = S.platforms && S.platforms.showing() ? S.platforms : null;
    if (social) {
      var missing = platformProblem(social.ticked(), social.otherText(), S.session.platforms);
      if (missing) { say(err, missing); social.focus(); return; }
    }
    var own = ownForm(S.activity, S.session.forms), answers = ownValues();
    var wrong = ownProblem(own, answers, function () { return true; });
    var ofStory = own && own === S.session.forms.story;
    if (wrong && !ofStory) { say(err, wrong.text); $(wrong.field).focus(); return; }
    // Only a person block on screen is sent.
    var values = $("contactBlock").hidden ? null : contactValues();
    var named = values && (values.contactId || values.email || values.firstName || values.lastName
                           || (ofStory && values.organization));
    if (values && a.person.ask && !named) { say(err, a.person.askMissing); $("cEmail").focus(); return; }
    if (a.contact === "required" && !named) {
      say(err, "Say who you referred: their email address, or their name."); $("cEmail").focus(); return;
    }
    if (!$("memberNote").hidden && values && values.email) {
      say(err, "That is a member's address: clear it, or log the activity without a contact."); return;
    }
    var kinds = !!(named && a.person.kinds);
    if (kinds && !S.kind) { say(err, "Answer “This person is…”."); return; }
    var zipOn = !$("zipQ").hidden;
    if (zipOn) {
      var badZip = zipProblem($("zipCode").value, S.session.zip);
      if (badZip) { say(err, badZip); $("zipCode").focus(); return; }
    }
    if (wrong) {
      say(err, wrong.text);
      // The sharing question is a row of choices, not a box.
      (wrong.field === "storyConsent" ? $("consentChoices").querySelector("button") : $(wrong.field)).focus();
      return;
    }
    if (S.followUp === null) { say(err, "Answer “Does {{abbr}} need to follow up?”"); return; }
    if (S.followUp && !$("note").value.trim()) {
      say(err, "You asked for follow-up: say in “Anything we should know?” what help you need.");
      $("note").focus(); return;
    }
    if (own && own.noteMissing && !$("note").value.trim()) { say(err, own.noteMissing); $("note").focus(); return; }
    var body = {
      submissionToken: S.token,
      activityDate: $("actDate").value,
      activityType: S.activity,
      contact: named ? values : null,
      personKind: kinds ? S.kind : "",
      marketingAgreed: !!(kinds && S.agree),
      followUp: S.followUp,
      note: $("note").value.trim(),
      corrections: named ? corrections(values) : []
    };
    if (social) {
      body.socialPlatforms = social.ticked();
      body.socialPlatformOther = social.otherText();
    }
    if (zipOn) body.zipCode = $("zipCode").value.trim();
    if (own) own.fields.forEach(function (f) { body[f] = answers[f]; });
    var btn = $("saveBtn");
    var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
    api("/reports", { method: "POST", body: JSON.stringify(body) }).then(function (res) {
      $("doneRef").textContent = res.reference;
      $("doneFollowUp").hidden = !res.followUp;
      $("formView").hidden = true;
      $("doneView").hidden = false;
      window.scrollTo(0, 0);
      loadMine();
    }).catch(function (e) {
      if (e.status === 401) { start(); return; }
      say(err, e.message);
    }).then(done, done);
  }

  // --- My activity (AM7) -------------------------------------------------------

  function shownDate(iso) {
    if (!iso) return "";
    var d = new Date(iso + "T12:00:00");
    return isNaN(d) ? iso : d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
  }

  function labelFor(value) {
    var label = value;
    (S.session.activities || []).forEach(function (a) { if (a.value === value) label = a.label; });
    return label;
  }

  // A story's first words, so its row stays short; Correct shows it whole. Pure.
  function shorten(text, most) {
    var t = String(text || "").replace(/\s+/g, " ").trim();
    return t.length > most ? t.slice(0, most).replace(/\s+\S*$/, "") + "…" : t;
  }

  function loadMine() {
    var p = api("/mine").then(function (res) {
      S.mine = res.rows || [];
      $("mineHelp").textContent = "You can correct the date, activity"
        + (S.session.platforms ? ", social media platforms" : "")
        + (S.session.zip ? ", Zipcode" : "")
        + (S.session.forms.event.fields.length ? ", event details" : "")
        + (S.session.forms.story.fields.length ? ", success story" : "") + " and note of a report for "
        + (res.editDays || S.session.editDays) + " days after you save it.";
      drawMine();
      $("mineView").hidden = false;
    }).catch(function (e) {
      if (e.status === 401) return;
      $("mineView").hidden = false;
      $("mineHelp").textContent = "Your activity could not be read: " + e.message;
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("mineView"), p);
  }

  // --- My activity: its toolbar (UI-31; prds/grid-standard-plan.md) -------------------------
  // The toolbar is the shared one (/shared/gridbar.js). My activity has no
  // filter: the count, the search and Options.
  function mineGrid() {
    if (S.grid || !window.CBMGrid) return;
    S.grid = CBMGrid.enhance($("mineTable"), {
      key: "ambassador.mine", sort: [{ col: "date", dir: "desc" }],
      toolbar: { host: $("mineBar"), noun: "activity|activities", address: false,
                 empty: "You have not logged an activity yet.", onChange: drawMine },
    });
  }

  function drawMine() {
    mineGrid();
    var body = $("mineBody"); body.textContent = "";
    S.mine.forEach(function (r) {
      var tr = el("tr");
      var td = el("td", null, shownDate(r.activityDate)); td.setAttribute("data-sort", r.activityDate); tr.appendChild(td);
      var what = el("td", null, labelFor(r.activityType));
      if (r.platforms && r.platforms.length) {
        what.appendChild(el("span", "am__platformline", platformWords(
          r.platforms, r.platformOther, S.session.platforms ? S.session.platforms.other : "Other")));
      }
      if (r.storyText) what.appendChild(el("span", "am__platformline", shorten(r.storyText, 90)));
      var place = [r.eventName, r.zipCode ? "Zipcode " + r.zipCode : ""].filter(Boolean).join(" · ");
      if (place) what.appendChild(el("span", "am__platformline", place));
      tr.appendChild(what);
      tr.appendChild(el("td", null, r.contact || "—"));
      var fu = el("td", null, r.followUp || "—");
      if (r.followUp === "Done" && r.followUpNote) fu.title = r.followUpNote;
      tr.appendChild(fu);
      tr.appendChild(el("td", null, r.outcome || "—"));
      var act = el("td");
      if (r.saving) {
        act.appendChild(el("span", "am__saving", r.failed ? "Not recorded yet — the program team has been told" : "Saving…"));
      } else {
        var b = el("button", "cbm-action--second", "Correct");
        b.type = "button";
        b.addEventListener("click", function () { openCorrection(r); });
        act.appendChild(b);
      }
      tr.appendChild(act);
      body.appendChild(tr);
    });
    if (!S.grid) return;
    // The search reads what each row shows; the rows it does not match go.
    var kept = S.grid.bar.prune(body);
    S.grid.refresh();
    S.grid.bar.drawn({ shown: kept, total: S.mine.length, tbody: body });
  }

  // Correct's box for each of the five answers.
  var EDIT_OWN = { eventName: "editEventName", eventHost: "editEventHost", peopleReached: "editPeople",
                   storyText: "editStoryText", storyConsent: "editConsent" };

  function showEditOwn(activity) {
    var own = ownForm(activity, S.session.forms), r = S.editing;
    Object.keys(EDIT_OWN).forEach(function (f) {
      $("edit-" + f).hidden = !own || own.fields.indexOf(f) === -1;
    });
    // Another activity does not hold them: said before it is saved.
    var was = r && r.activityType !== activity ? ownForm(r.activityType, S.session.forms) : null;
    var lost = was && was.fields.some(function (f) { return r[f] !== "" && r[f] !== null && r[f] !== undefined; });
    say($("editClears"), lost ? "Saving with this activity removes "
      + (was === S.session.forms.story ? "the story and the answer about sharing it" : "the event's details")
      + " from the report. Copy what you want to keep into the note." : "");
  }

  function openCorrection(r) {
    if (!r.editable) {
      // Never a hidden or disabled button: the click says why.
      alertBox("This report can no longer be changed: corrections are open for "
        + S.session.editDays + " days after a report is saved. Ask the program team to change it.");
      return;
    }
    S.editing = r;
    $("editDate").value = r.activityDate;
    $("editDate").max = S.session.today;
    $("editType").value = r.activityType;
    $("editNote").value = r.note || "";
    if (S.editPlatforms) {
      S.editPlatforms.show(r.activityType === S.session.platforms.activity);
      if (S.editPlatforms.showing()) S.editPlatforms.set(r.platforms, r.platformOther);
    }
    showZip("editZipField", "editZipLabel", "editZip", r.activityType);
    if (!$("editZipField").hidden) $("editZip").value = r.zipCode || "";
    Object.keys(EDIT_OWN).forEach(function (f) {
      var v = r[f] === null || r[f] === undefined ? "" : String(r[f]);
      // An answer the CRM no longer offers stays as it is until it is changed.
      if (f === "storyConsent" && v && S.session.forms.story.consent.indexOf(v) === -1) {
        var o = el("option", null, v); o.value = v; $("editConsent").appendChild(o);
      }
      $(EDIT_OWN[f]).value = v;
    });
    showEditOwn(r.activityType);
    say($("editError"), "");
    $("editDialog").hidden = false;
    $("editDate").focus();
  }

  function alertBox(text) {
    S.editing = null;
    say($("editError"), text);
    ["editDate", "editType", "editNote"].forEach(function (id) { $(id).parentNode.hidden = true; });
    if (S.editPlatforms) S.editPlatforms.show(false);
    $("editZipField").hidden = true;
    showEditOwn("");
    $("editSave").hidden = true;
    $("editDialog").hidden = false;
    var restore = function () {
      ["editDate", "editType", "editNote"].forEach(function (id) { $(id).parentNode.hidden = false; });
      $("editSave").hidden = false;
      $("editCancel").removeEventListener("click", restore);
    };
    $("editCancel").addEventListener("click", restore);
  }

  function saveCorrection() {
    var r = S.editing;
    if (!r) return;
    var err = $("editError");
    if (!$("editDate").value) { say(err, "Enter the date you did it."); return; }
    var body = { activityDate: $("editDate").value, activityType: $("editType").value,
                 note: $("editNote").value };
    // A report changed away from the post activity sends no platforms: the
    // server clears them (ruling AP6).
    if (S.editPlatforms && S.editPlatforms.showing()) {
      var missing = platformProblem(S.editPlatforms.ticked(), S.editPlatforms.otherText(),
                                    S.session.platforms);
      if (missing) { say(err, missing); S.editPlatforms.focus(); return; }
      body.socialPlatforms = S.editPlatforms.ticked();
      body.socialPlatformOther = S.editPlatforms.otherText();
    }
    // A report changed to the post activity sends no ZIP code: the server
    // clears it (ruling AP8).
    if (!$("editZipField").hidden) {
      var badZip = zipProblem($("editZip").value, S.session.zip);
      if (badZip) { say(err, badZip); $("editZip").focus(); return; }
      body.zipCode = $("editZip").value.trim();
    }
    var own = ownForm($("editType").value, S.session.forms);
    if (own) {
      var answers = {};
      own.fields.forEach(function (f) { answers[f] = $(EDIT_OWN[f]).value.trim(); });
      // A report saved without an answer may stay without it.
      var wrong = ownProblem(own, answers, function (f) {
        return !!r[f] || r.activityType !== own.activity;
      });
      if (wrong) { say(err, wrong.text); $(EDIT_OWN[wrong.field]).focus(); return; }
      own.fields.forEach(function (f) { body[f] = answers[f]; });
    }
    var done = window.CBMBusy ? CBMBusy.start($("editSave")) : function () {};
    api("/mine/" + encodeURIComponent(r.id), { method: "PUT", body: JSON.stringify(body) })
      .then(function () { $("editDialog").hidden = true; loadMine(); })
      .catch(function (e) { say(err, e.message); })
      .then(done, done);
  }

  $("logoutBtn").addEventListener("click", function () {
    api("/logout", { method: "POST" }).then(function () { window.location.reload(); },
                                            function () { window.location.reload(); });
  });

  start();
})();
