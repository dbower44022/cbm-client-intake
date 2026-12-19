/* The member form (#130) — field wiring on the shared CBMWizard. */
(function () {
  "use strict";

  const O = window.MEMBER_OPTIONS;

  function fillSelect(id, values, placeholder) {
    const sel = document.getElementById(id);
    if (placeholder !== undefined) {
      const o = document.createElement("option");
      o.value = "";
      o.textContent = placeholder;
      sel.appendChild(o);
    }
    values.forEach((v) => {
      const o = document.createElement("option");
      o.value = v;
      o.textContent = v;
      sel.appendChild(o);
    });
  }
  fillSelect("phone_type", O.phoneType, "Choose one");
  fillSelect("contact_preference", O.contactPreference, "Choose one");
  fillSelect("how_did_you_hear", O.howDidYouHear, "Choose one");

  // "How would you like to help?": one answer, as round buttons (MR3).
  const helpWrap = document.getElementById("help_with");
  O.helpWith.forEach((v, i) => {
    const label = document.createElement("label");
    const rb = document.createElement("input");
    rb.type = "radio";
    rb.name = "help_with";
    rb.value = v;
    if (i === 0) rb.required = true;
    label.appendChild(rb);
    label.appendChild(document.createTextNode(" " + v));
    helpWrap.appendChild(label);
  });

  const val = (id) => {
    const el = document.getElementById(id);
    return el && el.value.trim() ? el.value.trim() : "";
  };
  const strOrNull = (id) => val(id) || null;
  function helpWith() {
    const c = document.querySelector('input[name="help_with"]:checked');
    return c ? c.value : "";
  }

  // Problems are shown on the page, by the wizard, and name the fields.
  function validateStep(n) {
    const step = document.querySelector('.step[data-step="' + n + '"]');
    const fields = Array.from(step.querySelectorAll("input, select, textarea")).filter(
      (el) => el.offsetParent !== null
    );
    const missing = [];
    fields.forEach((el) => {
      el.classList.add("touched");
      if (!el.checkValidity()) {
        const name = el.type === "radio" ? "How would you like to help?" : fieldName(el);
        if (missing.indexOf(name) < 0) missing.push(name);
      }
    });
    if (missing.length) {
      const list = missing.join("; ");
      return "Complete these fields: " + list + (/[?.]$/.test(list) ? "" : ".");
    }
    if (n === 1) {
      const a = val("email").toLowerCase();
      const b = val("confirm_email").toLowerCase();
      if (a && b && a !== b) return "The two email addresses do not match. Check Email and Confirm Email.";
    }
    if (n === 2) {
      if (!helpWith()) return "Choose how you would like to help.";
      if (!document.getElementById("terms_accepted").checked) {
        return "Tick the box to accept the Code of Conduct, Terms of Use and Privacy Policy.";
      }
    }
    return true;
  }

  // A field's name as its label shows it, without the "Required" word.
  function fieldName(el) {
    if (el.id === "terms_accepted") return "the Code of Conduct, Terms of Use and Privacy Policy box";
    const label = el.id && document.querySelector('label[for="' + el.id + '"]');
    if (!label) return el.id || "a field";
    const copy = label.cloneNode(true);
    copy.querySelectorAll(".cbm-required").forEach((s) => s.remove());
    return copy.textContent.trim();
  }

  // Token and honeypot are added by the wizard.
  function buildPayload() {
    return {
      first_name: val("first_name"),
      middle_initial: strOrNull("middle_initial"),
      last_name: val("last_name"),
      preferred_name: strOrNull("preferred_name"),
      email: val("email"),
      confirm_email: val("confirm_email"),
      street: strOrNull("street"),
      zip_code: val("zip_code"),
      phone: val("phone"),
      phone_type: strOrNull("phone_type"),
      contact_preference: strOrNull("contact_preference"),
      help_with: helpWith(),
      about_yourself: val("about_yourself"),
      how_did_you_hear: strOrNull("how_did_you_hear"),
      terms_accepted: document.getElementById("terms_accepted").checked,
      sms_consent: document.getElementById("sms_consent").checked,
      campaign_id: document.getElementById("campaign_id").value || null,
      campaign_link: document.getElementById("campaign_link").value || null,
      button_placement: document.getElementById("button_placement").value || null,
      prospect_id: document.getElementById("prospect_id").value || null,
      lead_code: (document.getElementById("lead_code") || {}).value || null,
    };
  }

  // A whole address pasted into Street: the ZIP code lifts out; the city and
  // state, which this form does not store, stay in the Street text (UI-13).
  if (window.CBMAddress) {
    window.CBMAddress.attach({
      line1: document.getElementById("street"),
      postalCode: document.getElementById("zip_code"),
      foldUnmapped: true,
    });
  }

  window.CBMWizard.mount({
    slug: "member",
    validateStep: validateStep,
    buildPayload: buildPayload,
  });
})();
