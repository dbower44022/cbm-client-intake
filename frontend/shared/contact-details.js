/* CBMContactDetails — a contact's emails, phones, postal addresses and
 * companies as four lists (#136, prds/136-contact-details-plan.md, rulings
 * CD1, CD3, CD5 and CD7; UI-STANDARDS.md UI-8, UI-9, UI-10, UI-13, UI-18).
 *
 * One shared piece, so every form that edits a contact shows the same lists
 * and the same actions. The host page gives it a place to draw and the way to
 * reach its own endpoints; this file knows nothing about the page it is on.
 *
 *   var cd = CBMContactDetails.mount(hostElement, {
 *     contactName: "Rosa Rivera",
 *     request: function (method, path, body) {},  // -> Promise of the endpoint's JSON;
 *                                                 // path is "" or "/<entry id>[/replace|/end|/primary]";
 *                                                 // a failure rejects with an Error (message, status)
 *     companies: function (text) {},              // -> Promise of [{id, name, website}]
 *     before: function () {},                     // optional: the host gets out of the way before an
 *                                                 // action's pop-up opens (it closes its own pop-up,
 *                                                 // because pop-ups are never stacked, UI-18)
 *     after: function (changed, data, kind) {},   // optional: the action's pop-up has closed
 *     focus: "Email",                             // optional: the list to return the keyboard to
 *                                                 // once drawn (the kind `after` was given)
 *     signIn: function () {},                     // optional: the sign-in has ended (401)
 *     companyRecords: function (row) {},          // optional: ending a company asks about that company's
 *                                                 // records. -> Promise of {records: [{key, name, where,
 *                                                 // canEnd, reason}], hidden: n}; the ticked keys are
 *                                                 // sent with the End as `endRecords`
 *   });
 *   cd.reload()
 *
 *   // A contact's place on a record (ruling CD10): one pop-up for "End on
 *   // this record" and for "Make active again", with its date (CD12).
 *   CBMContactDetails.recordContact({
 *     action: "end" | "start", who: "Rosa Rivera", record: "Lakewood Chamber",
 *     today: "2026-12-15", startDate: "", lastEnded: "",
 *     plannedEnd: "",                             // "end" only: the planned end date already set (CD13)
 *     primary: { is: true, others: [{id, name}] },   // "end" only; others: who may take over
 *     run: function (body) {},                    // -> Promise; body is {endDate|startDate, newPrimaryId}
 *     signIn: function () {},
 *   })                                            // -> Promise of {changed, result}
 *
 * What the member sees. Four lists: Emails, Phones, Postal addresses,
 * Companies. Each row shows the value, its label, the word Primary where it
 * applies, and its start date. Ended entries are listed apart, under the
 * current ones, with both dates. The member sets the dates (ruling CD12):
 * each action's pop-up shows its date, set to today, and Correct can change
 * an entry's dates. End accepts a date after today, a planned end (ruling
 * CD13): the entry stays among the current ones, reading "Ends" with that
 * date, until the day comes. End on such an entry changes the date, or
 * removes it when the date is emptied. Every other date after today is
 * refused. Each list has an Add button; each row has
 * Other Actions ▾ with Correct, Replace, End, Make primary and Remove. Every
 * action opens a pop-up that says what it will do. No button is ever greyed
 * out or left out for want of a permission: a press that cannot act says why
 * in a pop-up. A postal address takes a pasted address (UI-13).
 *
 * The pop-up is the shared CBMDialog where the page has it; where it does
 * not, a pop-up of this file's own that keeps the same rules (no corner x, no
 * close on an outside click, Cancel or Close rightmost, Escape does what
 * Cancel does).
 */
(function (root) {
  "use strict";
  if (root.CBMContactDetails) return;
  var doc = root.document;

  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var PARTS = ["Street", "City", "State", "PostalCode", "Country"];
  var seq = 0;

  function el(tag, cls, text) {
    var e = doc.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function btn(label, cls) {
    var b = el("button", cls || "cbm-cd__btn", label);
    b.type = "button";
    return b;
  }

  // --- how values read (UI-32) ---------------------------------------------
  function fmtDate(iso) {
    var s = String(iso || "").slice(0, 10);
    if (!s) return "";
    if (root.CBMFormat && root.CBMFormat.date) return root.CBMFormat.date(s);
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
    return m ? MONTHS[Number(m[2]) - 1] + " " + Number(m[3]) + ", " + m[1] : s;
  }
  function fmtPhone(v) {
    var m = /^\+1(\d{3})(\d{3})(\d{4})$/.exec(String(v || ""));
    return m ? "(" + m[1] + ") " + m[2] + "-" + m[3] : String(v || "");
  }
  // A postal address as on an envelope: one line per part, empty parts left out.
  function addressLines(a) {
    a = a || {};
    var out = String(a.Street || "").split(/\r?\n/).map(function (s) { return s.trim(); }).filter(Boolean);
    var city = [a.City, [a.State, a.PostalCode].filter(Boolean).join(" ")].filter(Boolean).join(", ");
    if (city) out.push(city);
    if (a.Country) out.push(a.Country);
    return out;
  }
  // An entry in a few words, for a pop-up's sentence.
  function words(row) {
    if (row.kind === "Phone") return fmtPhone(row.value);
    if (row.kind === "Postal address") return addressLines(row.address).join(", ");
    if (row.kind === "Company") return row.companyName || "this company";
    return row.value;
  }
  function bare(noun) { return String(noun || "").replace(/^an? /, ""); }

  // A company name typed and never picked (Doug's rulings 10-30-26; the same
  // rule as the Add a partner dialog's qaddCompanyIntent and the composer's
  // companyIntent, kept identical by a test). Pure. One exact match is used
  // as if picked; anything else asks before a new company is created, with
  // the near matches offered; two same-named companies are never guessed
  // between: both are offered.
  function companyIntent(typed, companies) {
    function norm(s) { return String(s || "").toLowerCase().replace(/\s+/g, " ").trim(); }
    var t = norm(typed);
    if (!t) return { kind: "none" };
    var exact = [], near = [];
    (companies || []).forEach(function (a) {
      var n = norm(a.name);
      if (!n) return;
      if (n === t) exact.push(a);
      else if (n.indexOf(t) !== -1 || (n.length >= 3 && t.indexOf(n) !== -1)) near.push(a);
    });
    if (exact.length === 1) return { kind: "exact", company: exact[0] };
    return {
      kind: "new", name: String(typed).replace(/\s+/g, " ").trim(),
      near: exact.concat(near).slice(0, 8), several: exact.length > 1,
    };
  }

  // --- the pop-up -----------------------------------------------------------
  // CBMDialog where the page has it; else this file's own, with the same rules.
  function popup(opts) {
    if (root.CBMDialog && root.CBMDialog.open) {
      return root.CBMDialog.open({
        title: opts.title, body: opts.body, size: opts.size || "large", close: opts.close || "Cancel",
        actions: (opts.actions || []).map(function (a) {
          return { label: a.label, main: !!a.main, danger: !!a.danger, keepOpen: true,
                   run: function (h) { a.run(h); return false; } };
        }),
        onClose: opts.onClose,
      });
    }
    var opener = doc.activeElement;
    var dlg = el("dialog", "cbm-cd-dlg cbm-cd-dlg--" + (opts.size || "large"));
    var id = "cbmCdT" + (++seq);
    dlg.setAttribute("aria-labelledby", id);
    var head = el("div", "cbm-cd-dlg__head");
    var title = el("h2", "cbm-cd-dlg__title", opts.title || "");
    title.id = id;
    head.appendChild(title);
    var body = el("div", "cbm-cd-dlg__body");
    body.appendChild(opts.body);
    var foot = el("div", "cbm-cd-dlg__foot");
    var note = el("p", "cbm-cd-dlg__note");
    note.setAttribute("role", "alert");
    note.setAttribute("data-cbm-inline", "");
    note.hidden = true;
    var buttons = el("div", "cbm-cd-dlg__buttons");
    var handle = { el: dlg, body: body, closed: false };
    handle.say = function (text) { note.textContent = text || ""; note.hidden = !text; };
    handle.close = function () {
      if (handle.closed) return;
      handle.closed = true;
      try { dlg.close(); } catch (e) { /* already closed */ }
      dlg.remove();
      if (opts.onClose) opts.onClose();
      if (opener && typeof opener.focus === "function" && doc.contains(opener)) opener.focus();
    };
    var mainBtn = null;
    (opts.actions || []).forEach(function (a) {
      var b = btn(a.label, "cbm-cd__btn" + (a.main ? " cbm-cd__btn--main" : ""));
      if (a.main && !a.danger) mainBtn = b;
      b.addEventListener("click", function () { a.run(handle); });
      buttons.appendChild(b);
    });
    // Cancel or Close is the rightmost button (UI-18).
    var close = btn(opts.close || "Cancel", "cbm-cd__btn cbm-cd__btn--close");
    close.addEventListener("click", handle.close);
    buttons.appendChild(close);
    foot.appendChild(note); foot.appendChild(buttons);
    dlg.appendChild(head); dlg.appendChild(body); dlg.appendChild(foot);
    // Escape does what Cancel does; a click outside does nothing.
    dlg.addEventListener("cancel", function (ev) { ev.preventDefault(); handle.close(); });
    dlg.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter" || ev.shiftKey || ev.isComposing || !mainBtn) return;
      var t = ev.target;
      if (!t || t.tagName !== "INPUT" || /^(button|submit|checkbox|radio)$/.test(t.type)) return;
      ev.preventDefault(); mainBtn.click();
    });
    doc.body.appendChild(dlg);
    if (typeof dlg.showModal === "function") dlg.showModal(); else dlg.setAttribute("open", "");
    var first = body.querySelector("input, select, textarea") || mainBtn || close;
    if (first) first.focus();
    return handle;
  }

  // A message with nothing to choose: one Close button.
  function tell(title, text) {
    return new Promise(function (resolve) {
      var body = el("div");
      String(text).split(/\n{2,}/).forEach(function (p) { body.appendChild(el("p", "cbm-cd__say", p)); });
      popup({ title: title, body: body, size: "compact", close: "Close", actions: [], onClose: resolve });
    });
  }

  // --- a row's Other Actions ▾ ----------------------------------------------
  var openMenu = null;
  function closeMenu() {
    if (!openMenu) return;
    var m = openMenu; openMenu = null;
    m.list.remove(); m.btn.setAttribute("aria-expanded", "false");
  }
  doc.addEventListener("click", function (e) {
    if (openMenu && !openMenu.list.contains(e.target) && !openMenu.btn.contains(e.target)) closeMenu();
  });
  root.addEventListener("scroll", closeMenu, true);
  root.addEventListener("resize", closeMenu);

  function menuButton(label, spoken, items) {
    var b = btn(label + " ▾", "cbm-cd__btn cbm-cd__menubtn");
    b.setAttribute("aria-haspopup", "menu");
    b.setAttribute("aria-expanded", "false");
    b.setAttribute("aria-label", label + ": " + spoken);
    function open() {
      closeMenu();
      var list = el("div", "cbm-cd__menu");
      list.setAttribute("role", "menu");
      items.forEach(function (it) {
        var i = btn(it.label, "cbm-cd__menuitem");
        i.setAttribute("role", "menuitem");
        i.addEventListener("click", function () { closeMenu(); it.run(b); });
        list.appendChild(i);
      });
      list.addEventListener("keydown", function (e) {
        var bs = Array.prototype.slice.call(list.querySelectorAll("button")), n = bs.indexOf(doc.activeElement);
        if (e.key === "ArrowDown") { e.preventDefault(); bs[(n + 1) % bs.length].focus(); }
        else if (e.key === "ArrowUp") { e.preventDefault(); bs[(n - 1 + bs.length) % bs.length].focus(); }
        else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeMenu(); b.focus(); }
        else if (e.key === "Tab") { closeMenu(); }
      });
      // Inside a pop-up the list must sit in the pop-up, or it would open
      // behind it; on a page it sits on the page. Fixed to the window either
      // way, so a scrolling box never cuts it off.
      (b.closest("dialog") || doc.body).appendChild(list);
      var r = b.getBoundingClientRect();
      var top = r.bottom + 4;
      if (top + list.offsetHeight > root.innerHeight - 8) top = Math.max(8, r.top - 4 - list.offsetHeight);
      list.style.top = Math.round(top) + "px";
      list.style.left = Math.round(Math.max(8, r.right - list.offsetWidth)) + "px";
      openMenu = { list: list, btn: b };
      b.setAttribute("aria-expanded", "true");
      var f = list.querySelector("button"); if (f) f.focus();
    }
    b.addEventListener("click", function (e) {
      e.stopPropagation();
      if (openMenu && openMenu.btn === b) closeMenu(); else open();
    });
    b.addEventListener("keydown", function (e) { if (e.key === "ArrowDown") { e.preventDefault(); open(); } });
    return b;
  }

  // --- form fields -----------------------------------------------------------
  // A label above its box, the problem under it in words (UI-28).
  function field(labelText, input, opts) {
    opts = opts || {};
    var wrap = el("div", "cbm-cd__field" + (opts.wide ? " cbm-cd__field--wide" : ""));
    var id = "cbmCdF" + (++seq);
    var lab = el("label", "cbm-cd__flabel", labelText);
    lab.htmlFor = id; input.id = id;
    if (opts.required) lab.appendChild(el("span", "cbm-cd__req", " Required"));
    var err = el("p", "cbm-cd__ferr");
    err.id = id + "e"; err.hidden = true;
    err.setAttribute("data-cbm-inline", "");
    wrap.appendChild(lab); wrap.appendChild(input);
    if (opts.help) wrap.appendChild(el("p", "cbm-cd__fhelp", opts.help));
    wrap.appendChild(err);
    var help = wrap.querySelector(".cbm-cd__fhelp");
    return {
      wrap: wrap, input: input,
      fail: function (text) {
        err.textContent = text || ""; err.hidden = !text;
        if (text) input.setAttribute("aria-describedby", err.id); else input.removeAttribute("aria-describedby");
      },
      // Other words for the label and the help line, and whether it is required.
      relabel: function (text, required, helpText) {
        lab.textContent = text;
        if (required) lab.appendChild(el("span", "cbm-cd__req", " Required"));
        if (helpText) {
          if (!help) { help = el("p", "cbm-cd__fhelp"); wrap.insertBefore(help, err); }
          help.textContent = helpText;
        }
      },
    };
  }
  function textInput(type, value, max) {
    var i = el("input", "cbm-cd__input");
    i.type = type || "text"; i.value = value || ""; i.autocomplete = "off";
    if (max) i.maxLength = max;
    return i;
  }

  // The label: a short list, and Other for a label of the member's own.
  function labelControl(list, current, max) {
    var labels = (list.labels || []).slice();
    var select = el("select", "cbm-cd__input");
    select.appendChild(new Option("No label", ""));
    labels.forEach(function (l) { select.appendChild(new Option(l, l)); });
    var own = textInput("text", "", max || 50);
    var ownField = field("Your own label", own, { help: "Up to " + (max || 50) + " characters, such as “Boston chapter”." });
    var hasOther = labels.indexOf("Other") !== -1;
    if (current && labels.indexOf(current) !== -1 && current !== "Other") select.value = current;
    else if (current && hasOther) { select.value = "Other"; own.value = current === "Other" ? "" : current; }
    function sync() { ownField.wrap.hidden = select.value !== "Other"; }
    select.addEventListener("change", sync);
    sync();
    var f = field("Label", select);
    return {
      nodes: [f.wrap, ownField.wrap],
      value: function () { return select.value === "Other" ? (own.value.trim() || "Other") : select.value; },
    };
  }

  // The company picker: type to search, pick from the list. A name that is
  // not picked goes through companyIntent when the action is pressed.
  function companyPicker(opts, row) {
    var input = textInput("text", row ? row.companyName : "");
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-expanded", "false");
    var f = field("Company", input, { required: true, wide: true,
      help: "Type the company's name and choose it from the list." });
    var list = el("div", "cbm-cd__options");
    list.setAttribute("role", "listbox"); list.hidden = true;
    list.id = input.id + "l";
    input.setAttribute("aria-controls", list.id);
    f.wrap.insertBefore(list, input.nextSibling);
    var near = el("div", "cbm-cd__near"); near.hidden = true;
    f.wrap.appendChild(near);
    var chosen = row && row.companyId ? { id: row.companyId, name: row.companyName } : null;
    var pool = [], timer = null, confirmed = "", asked = 0;
    function shut() { list.hidden = true; input.setAttribute("aria-expanded", "false"); }
    function use(a) {
      chosen = { id: a.id, name: a.name }; input.value = a.name || "";
      confirmed = ""; near.hidden = true; shut(); f.fail(""); input.focus();
    }
    function option(a, cls) {
      var b = btn("", cls);
      b.appendChild(el("span", "cbm-cd__optname", a.name || ""));
      if (a.website) b.appendChild(el("span", "cbm-cd__optsite", a.website));
      b.addEventListener("click", function () { use(a); });
      return b;
    }
    function show(rows) {
      list.textContent = "";
      rows.slice(0, 8).forEach(function (a) {
        var b = option(a, "cbm-cd__option"); b.setAttribute("role", "option"); list.appendChild(b);
      });
      list.hidden = !rows.length;
      input.setAttribute("aria-expanded", rows.length ? "true" : "false");
    }
    function search(text) {
      var mine = ++asked;
      return Promise.resolve(opts.companies ? opts.companies(text) : []).then(function (rows) {
        if (mine === asked) pool = rows || [];
        return rows || [];
      }, function () { return []; });
    }
    input.addEventListener("input", function () {
      if (chosen && input.value.trim() !== chosen.name) chosen = null;
      confirmed = ""; near.hidden = true;
      clearTimeout(timer);
      var text = input.value.trim();
      if (text.length < 2) { shut(); return; }
      timer = setTimeout(function () {
        search(text).then(function (rows) { if (doc.activeElement === input && !chosen) show(rows); });
      }, 200);
    });
    input.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !list.hidden) { e.preventDefault(); e.stopPropagation(); shut(); }
      else if (e.key === "ArrowDown" && !list.hidden) { e.preventDefault(); var o = list.querySelector("button"); if (o) o.focus(); }
    });
    list.addEventListener("keydown", function (e) {
      var bs = Array.prototype.slice.call(list.querySelectorAll("button")), n = bs.indexOf(doc.activeElement);
      if (e.key === "ArrowDown") { e.preventDefault(); bs[(n + 1) % bs.length].focus(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); if (n <= 0) input.focus(); else bs[n - 1].focus(); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); shut(); input.focus(); }
    });
    // What to send for the company, or null with the reason shown. A name
    // that is not known is created only on a second press, after the
    // question has been read (the foot of the pop-up asks it).
    function resolve(actionLabel, say) {
      if (chosen) return Promise.resolve({ companyId: chosen.id });
      var typed = input.value.trim();
      if (!typed) { f.fail("Choose a company."); input.focus(); return Promise.resolve(null); }
      clearTimeout(timer); shut();
      return search(typed).then(function () {
        var intent = companyIntent(typed, pool);
        if (intent.kind === "exact") { use(intent.company); return { companyId: intent.company.id }; }
        near.textContent = "";
        if (intent.near.length) {
          near.appendChild(el("p", "cbm-cd__fhelp", intent.several
            ? "Companies with this name:" : "Companies with a similar name:"));
          intent.near.forEach(function (a) { near.appendChild(option(a, "cbm-cd__btn cbm-cd__nearbtn")); });
        }
        near.hidden = !intent.near.length;
        if (intent.several) {
          f.fail("More than one company is named “" + intent.name + "”. Choose one of them below.");
          return null;
        }
        if (confirmed && confirmed === intent.name.toLowerCase()) return { newCompanyName: intent.name };
        confirmed = intent.name.toLowerCase();
        f.fail("");
        say("“" + intent.name + "” is not a company we know. Check the name" +
            (intent.near.length ? ", or choose one of the companies listed under the box" : "") +
            ". To create it as a new company, press " + actionLabel + " again.");
        input.focus();
        return null;
      });
    }
    return { nodes: [f.wrap], resolve: resolve, input: input };
  }

  // The fields of one entry, by kind. `row` prefills them (Correct, Replace).
  function entryForm(list, row, data, opts) {
    var kind = list.kind, nodes = [], checks = [], read;
    var noteIn = textInput("text", row && row.note ? row.note : "", 255);
    var note = field("Note", noteIn, { wide: true });
    if (kind === "Email" || kind === "Phone") {
      var isEmail = kind === "Email";
      var v = textInput(isEmail ? "email" : "tel", row ? (isEmail ? row.value : fmtPhone(row.value)) : "");
      var vf = field(isEmail ? "Email address" : "Phone number", v, { required: true });
      var lab = labelControl(list, row ? row.label : "", data.labelMax);
      nodes = [vf.wrap].concat(lab.nodes, [note.wrap]);
      var checkValue = function () {
        var text = v.value.trim();
        var bad = isEmail
          ? (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(text) ? "Enter a complete email address, such as name@example.com." : "")
          : ((text.replace(/\D/g, "").length < 10 || text.replace(/\D/g, "").length > 15) ? "Enter a phone number with 10 to 15 digits." : "");
        vf.fail(bad);
        return bad ? v : null;
      };
      checks.push(checkValue);
      // Tidied and checked when the member leaves the box, never on each key (UI-28).
      v.addEventListener("blur", function () {
        v.value = isEmail ? v.value.trim().toLowerCase() : v.value.trim();
        if (v.value) checkValue(); else vf.fail("");
      });
      read = function () { return Promise.resolve({ value: v.value.trim(), label: lab.value(), note: noteIn.value.trim() }); };
    } else if (kind === "Postal address") {
      var a = (row && row.address) || {};
      var street = String(a.Street || "").split(/\r?\n/);
      var l1 = textInput("text", street[0] || ""), l2 = textInput("text", street.slice(1).join(" "));
      var city = textInput("text", a.City), state = textInput("text", a.State, 40);
      var zip = textInput("text", a.PostalCode, 20), country = textInput("text", a.Country);
      var f1 = field("Street address", l1, { required: true, wide: true,
        help: "A whole address pasted here fills in the boxes below." });
      var block = el("div", "cbm-cd__addr");
      [f1, field("Apartment, suite or unit", l2, { wide: true }), field("City", city), field("State", state),
       field("ZIP code", zip), field("Country", country)].forEach(function (x) { block.appendChild(x.wrap); });
      // A whole address pasted into the first box splits across the others (UI-13).
      if (window.CBMAddress) {
        window.CBMAddress.attach({
          line1: l1, line2: l2, city: city, state: state, postalCode: zip, country: country, anchor: block,
        });
      }
      var labA = labelControl(list, row ? row.label : "", data.labelMax);
      nodes = [block].concat(labA.nodes, [note.wrap]);
      checks.push(function () {
        var any = [l1, l2, city, state, zip, country].some(function (i) { return i.value.trim(); });
        f1.fail(any ? "" : "Enter at least one line of the postal address.");
        return any ? null : l1;
      });
      read = function () {
        return Promise.resolve({
          address: { Street: [l1.value.trim(), l2.value.trim()].filter(Boolean).join("\n"), City: city.value.trim(),
                     State: state.value.trim(), PostalCode: zip.value.trim(), Country: country.value.trim() },
          label: labA.value(), note: noteIn.value.trim(),
        });
      };
    } else {
      var pick = companyPicker(opts, row);
      var titleIn = textInput("text", row ? row.title : "", data.titleMax || 100);
      var tf = field("Job title", titleIn, { help: "The person's title at this company." });
      nodes = pick.nodes.concat([tf.wrap, note.wrap]);
      read = function (actionLabel, say) {
        return pick.resolve(actionLabel, say).then(function (company) {
          if (!company) return null;
          company.title = titleIn.value.trim(); company.note = noteIn.value.trim();
          return company;
        });
      };
    }
    var grid = el("div", "cbm-cd__form");
    nodes.forEach(function (n) { grid.appendChild(n); });
    return {
      el: grid,
      // The first field that needs attention, or null.
      check: function () {
        var bad = checks.map(function (c) { return c(); }).filter(Boolean);
        return bad.length ? bad : null;
      },
      read: read,
    };
  }

  // --- the dates a member sets (ruling CD12) ----------------------------------
  // Each action's pop-up shows its date, set to today, and the member may
  // change it: Started on Add and Replace, Ended on Replace and End; Correct
  // can change either date of an existing entry. The box is the shared
  // date-only control (UI-11): a date input, which /shared/datefield.js
  // turns into the one date box wherever the page loads it.
  var END_BEFORE_START = "The end date cannot be before the start date.";
  // Drafted with CD12 and CD13 and not yet ruled: a start date, and either
  // date of a Replace, is refused when it is after today. This function is
  // the whole of that rule on the page; return "" to remove it. The end
  // date of an End is never asked here: it may be after today (ruling CD13).
  function afterToday(iso, today, which) {
    return iso && today && iso > today ? "The " + which + " date cannot be after today." : "";
  }
  // The box the member sees: the shared date control's own, where it has
  // taken the date input's place.
  function seen(input) { return doc.getElementById(input.id + "-shown") || input; }
  function dateInput(value) {
    var i = el("input", "cbm-cd__input cbm-cd__date");
    i.type = "date"; i.value = value || "";
    return i;
  }
  // Whether a date is after today: a planned end (CD13).
  function isAhead(iso, today) { return !!(iso && today && iso > today); }
  var END_HELP = "Today or an earlier day ends it now. A later day plans the end: it stays in use until that day.";
  var PLANNED_HELP = "Change the day, or empty the box to remove the planned end date.";
  function datesPart(action, row, data) {
    var today = data.today || "", fields = [], start = null, end = null;
    var correcting = action === "correct";
    // End on an entry whose end date is already set ahead (CD13).
    var planned = action === "end" && row && row.current && row.endDate ? row.endDate : "";
    if (action === "add" || action === "replace" || correcting) {
      start = field("Started", dateInput(correcting ? row.startDate : today), {
        required: !correcting,
        help: correcting ? "Leave it empty when the date is not known."
          : action === "replace" ? "The day the new one came into use." : "",
      });
    }
    if (action === "replace" || action === "end" || (correcting && !row.current)) {
      end = field("Ended", dateInput(correcting ? row.endDate : today), {
        required: true,
        help: action === "replace" ? "The day the old one stopped being used." : "",
      });
      if (action === "end") end.relabel("End date", !planned, planned ? PLANNED_HELP : END_HELP);
      if (planned) end.input.value = planned;
    }
    // Replace reads in the order things happened: the old one ended, the new one started.
    if (action === "replace") fields = [end, start]; else fields = [start, end].filter(Boolean);
    function problems() {
      var bad = [], s = start ? start.input.value : "", e = end ? end.input.value : "";
      var sText = "", eText = "";
      if (start) {
        if (!s && !correcting) sText = "Enter the date it started.";
        else sText = afterToday(s, today, "start");
        start.fail(sText);
        if (sText) bad.push(start.input);
      }
      if (end) {
        // On Replace the end date belongs to the old entry, so it is checked
        // against the old entry's own start date.
        var from = action === "replace" || action === "end" ? (row.startDate || "") : s;
        if (!e) eText = planned ? "" : action === "end" ? "Enter the end date." : "Enter the date it ended.";
        else if (from && e < from) eText = END_BEFORE_START;
        else eText = action === "end" ? "" : afterToday(e, today, "end");
        end.fail(eText);
        if (eText) bad.push(end.input);
      }
      return bad;
    }
    // Checked when the member leaves a box (UI-28), and again at the press.
    fields.forEach(function (f) { f.input.addEventListener("change", problems); });
    return {
      nodes: fields.map(function (f) { return f.wrap; }),
      check: problems,
      end: end, planned: planned,
      // "ahead": the end date is after today; "removed": a planned end emptied; else "".
      plan: function () {
        var e = end ? end.input.value : "";
        return action !== "end" ? "" : isAhead(e, today) ? "ahead" : (planned && !e) ? "removed" : "";
      },
      read: function (body) {
        if (start) body.startDate = start.input.value;
        if (end) body.endDate = end.input.value;
        return body;
      },
      // What the server refused, shown under the field it names; false when
      // the words name neither date.
      fail: function (message) {
        var f = /end date|still current|ended entry/i.test(message) ? end : /start date/i.test(message) ? start : null;
        if (!f) f = /complete date/i.test(message) ? (end || start) : null;
        if (!f) return false;
        f.fail(message); seen(f.input).focus();
        return true;
      },
    };
  }

  // --- mount -----------------------------------------------------------------
  function mount(host, opts) {
    opts = opts || {};
    var data = null, busy = false;
    var who = opts.contactName || "this contact";
    host.classList.add("cbm-cd");

    function line(text, cls) {
      host.textContent = "";
      host.appendChild(el("p", cls || "cbm-cd__wait", text));
    }

    function load() {
      line("Loading…");
      return opts.request("GET", "").then(function (res) {
        data = res || {};
        if (data.name) who = data.name;
        draw();
        if (opts.focus) { back(opts.focus); opts.focus = null; }
        return data;
      }, function (e) {
        if (e && e.status === 401 && opts.signIn) { opts.signIn(); return null; }
        host.textContent = "";
        // UI-29: a panel that fails says so and offers the way forward.
        host.appendChild(el("p", "cbm-cd__wait", "This contact's emails, phones, postal addresses and companies could not load."));
        var again = btn("Try again");
        again.addEventListener("click", load);
        host.appendChild(again);
        return null;
      });
    }

    // The keyboard returns to the list an action came from (UI-34): the
    // list is brought into view and its Add button takes the focus.
    function back(kind) {
      var lists = host.querySelectorAll(".cbm-cd__list");
      var list = Array.prototype.filter.call(lists, function (l) { return l.dataset.kind === kind; })[0];
      if (!list) return;
      if (list.scrollIntoView) list.scrollIntoView({ block: "nearest" });
      var b = list.querySelector("button");
      if (b) b.focus();
    }

    function draw() {
      host.textContent = "";
      if (!data || !data.available) {
        host.appendChild(el("p", "cbm-cd__wait",
          "A history of contact details is not kept here yet. Close this form and open it again."));
        return;
      }
      (data.lists || []).forEach(function (list) { host.appendChild(listEl(list)); });
    }

    function listEl(list) {
      var sec = el("section", "cbm-cd__list");
      sec.dataset.kind = list.kind;
      var head = el("div", "cbm-cd__head");
      var hid = "cbmCdH" + (++seq);
      var h = el("h4", "cbm-cd__title", list.title); h.id = hid;
      sec.setAttribute("aria-labelledby", hid);
      var add = btn("Add " + list.noun);
      add.addEventListener("click", function () { act("add", list, null); });
      head.appendChild(h); head.appendChild(add);
      sec.appendChild(head);
      if (!list.current.length) {
        sec.appendChild(el("p", "cbm-cd__none", list.ended.length
          ? "No current " + bare(list.noun) + "."
          : "No " + bare(list.noun) + " yet."));
      } else {
        sec.appendChild(rowsEl(list, list.current));
      }
      if (list.ended.length) {
        // Ended entries, apart from the current ones, with both dates.
        sec.appendChild(el("div", "cbm-cd__sub", "No longer used"));
        sec.appendChild(rowsEl(list, list.ended));
      }
      return sec;
    }

    function fact(label, value, quiet) {
      var d = el("div", "cbm-cd__fact");
      d.appendChild(el("span", "cbm-cd__factl", label));
      d.appendChild(el("span", "cbm-cd__factv" + (quiet ? " cbm-cd__factv--none" : ""), value));
      return d;
    }

    function rowsEl(list, rows) {
      var ul = el("ul", "cbm-cd__rows");
      rows.forEach(function (row) {
        var li = el("li", "cbm-cd__row" + (row.current ? "" : " cbm-cd__row--ended"));
        var main = el("div", "cbm-cd__main");
        var value = el("div", "cbm-cd__value");
        if (row.kind === "Postal address") {
          addressLines(row.address).forEach(function (l) { value.appendChild(el("div", null, l)); });
        } else {
          value.textContent = words(row);
        }
        main.appendChild(value);
        var tags = el("div", "cbm-cd__words");
        if (row.kind === "Company" && row.title) tags.appendChild(el("span", "cbm-cd__role", row.title));
        if (row.label) tags.appendChild(el("span", "cbm-cd__label", row.label));
        if (row.primary) tags.appendChild(el("span", "cbm-cd__primary", "Primary"));
        if (row.optOut) tags.appendChild(el("span", "cbm-cd__warn", "Opted out of email"));
        if (row.invalid) tags.appendChild(el("span", "cbm-cd__warn", "Marked invalid"));
        if (tags.childNodes.length) main.appendChild(tags);
        if (row.note) main.appendChild(el("div", "cbm-cd__note", row.note));
        li.appendChild(main);
        var dates = el("div", "cbm-cd__dates");
        dates.appendChild(fact("Started", row.startDate ? fmtDate(row.startDate) : "Not known", !row.startDate));
        if (!row.current) dates.appendChild(fact("Ended", fmtDate(row.endDate)));
        // A planned end (CD13): still current, until this day.
        else if (row.endDate) dates.appendChild(fact("Ends", fmtDate(row.endDate)));
        li.appendChild(dates);
        var items = row.current
          ? [["Correct", "correct"], ["Replace", "replace"], ["End", "end"], ["Make primary", "primary"], ["Remove", "remove"]]
          : [["Correct", "correct"], ["Remove", "remove"]];
        li.appendChild(menuButton("Other Actions", words(row), items.map(function (it) {
          return { label: it[0], run: function () { act(it[1], list, row); } };
        })));
        ul.appendChild(li);
      });
      return ul;
    }

    // One action. The host gets out of the way first; then one pop-up says
    // what the action will do, takes what it needs and runs it.
    function act(action, list, row) {
      var noun = bare(list.noun);
      var today = fmtDate(data.today);
      var changed = false, fresh = null, warning = null;

      // A press that cannot act says why, in a pop-up of its own (UI-8).
      var refusal = null;
      if (action === "remove" && !data.canRemove) {
        refusal = ["Remove " + list.noun, "Only a staff administrator can remove an entry. " +
          "Use End for a value that is no longer used."];
      } else if (action === "primary" && row.primary) {
        refusal = ["Make primary", words(row) + " is already the primary " + noun + " of " + who + "."];
      }

      Promise.resolve(opts.before ? opts.before() : null).then(function () {
        if (refusal) return tell(refusal[0], refusal[1]).then(finish);
        // Ending a company asks about that company's records (CD10): they
        // are read before the pop-up opens, so it opens complete.
        if (action === "end" && row.kind === "Company" && opts.companyRecords) {
          return Promise.resolve().then(function () { return opts.companyRecords(row); })
            .then(function (found) { open(found || {}); }, function () { open({ failed: true }); });
        }
        open();
      });

      // The action's pop-up has closed. A note about the save is shown after
      // it, so two pop-ups are never open at once (UI-18).
      function finish() {
        var said = warning ? tell("Saved, with a note", warning) : Promise.resolve();
        said.then(function () {
          if (fresh) data = fresh;
          if (doc.contains(host)) { if (fresh) draw(); back(list.kind); }
          if (opts.after) opts.after(changed, data, list.kind);
        });
      }

      function open(found) {
        var body = el("div", "cbm-cd__act");
        var form = null, label, title, text, choice = null, danger = false, size = "large";
        var records = null;
        var others = list.current.filter(function (r) { return !row || r.id !== row.id; });
        if (action === "add") {
          title = "Add " + list.noun; label = "Add " + noun;
          text = "This adds " + list.noun + " to " + who + ". Its start date is today, " + today +
            ", unless you change it." +
            (others.length ? "" : " It becomes the primary " + noun + ", because " + who + " has no other.");
          form = entryForm(list, null, data, opts);
        } else if (action === "correct") {
          title = "Correct " + list.noun; label = "Save correction";
          text = "This fixes a mistake in " + words(row) + ", or in its dates. No history is kept: the old value " +
            "is not remembered. If " + who + " has changed to a new " + noun + ", use Replace.";
          form = entryForm(list, row, data, opts);
        } else if (action === "replace") {
          title = "Replace " + list.noun; label = "Replace " + noun;
          text = "This ends " + words(row) + " and starts the new " + noun + " below. Each date is today, " + today +
            ", unless you change it. " +
            "The old one stays in the history and still identifies " + who + ". Nothing is sent to it." +
            (row.primary ? " The new one becomes the primary " + noun + "." : "");
          form = entryForm(list, row.kind === "Company" ? null : { label: row.label, address: {}, value: "" }, data, opts);
        } else if (action === "end") {
          title = "End " + list.noun; label = "End " + noun;
          text = "This ends " + words(row) + ", with nothing taking its place. Its end date is today, " + today +
            ", unless you change it. " +
            "It stays in the history and still identifies " + who + ". Nothing is sent to it.";
          // A planned end already set (CD13): the pop-up changes or removes it.
          if (row.endDate) {
            title = "Change the planned end"; label = "Save end date";
            text = words(row) + " is set to end on " + fmtDate(row.endDate) + ". It stays in use until that day. " +
              "Change the day below, or empty the box to remove the planned end date. " +
              "Once ended it stays in the history and still identifies " + who + ". Nothing is sent to it.";
          }
          if (row.primary && others.length) {
            choice = el("fieldset", "cbm-cd__choice");
            choice.appendChild(el("legend", "cbm-cd__flabel", "Which " + noun + " becomes the primary?"));
            others.forEach(function (o, n) {
              var l = el("label", "cbm-cd__radio");
              var r = el("input"); r.type = "radio"; r.name = "cbmCdPrimary"; r.value = o.id; r.checked = n === 0;
              l.appendChild(r); l.appendChild(doc.createTextNode(" " + words(o) + (o.label ? " (" + o.label + ")" : "")));
              choice.appendChild(l);
            });
          } else if (row.primary && !row.endDate) {
            text += " " + who + " will have no current " + noun + ".";
          }
          if (found) records = recordsPart(found, who, words(row));
        } else if (action === "primary") {
          title = "Make primary"; label = "Make primary"; size = "compact";
          var was = list.current.filter(function (r) { return r.primary; })[0];
          text = "This makes " + words(row) + " the primary " + noun + " of " + who + ", the one the application uses." +
            (was ? " " + words(was) + " stays as a current " + noun + "." : "");
        } else {
          title = "Remove " + list.noun; label = "Remove entry"; size = "compact"; danger = true;
          text = "This deletes " + words(row) + " and its dates from the history of " + who + ". It cannot be undone. " +
            "Remove only an entry that was made by mistake. For a value that is no longer used, use End.";
        }
        body.appendChild(el("p", "cbm-cd__say", text));
        // The dates the member may set (CD12), after the entry's own boxes.
        var dates = action === "primary" || action === "remove" ? null : datesPart(action, row, data);
        if (form) body.appendChild(form.el);
        if (dates) {
          var grid = form ? form.el : body.appendChild(el("div", "cbm-cd__form"));
          dates.nodes.forEach(function (n) { grid.appendChild(n); });
        }
        if (choice) body.appendChild(choice);
        // A planned end keeps the primary until the day (CD13): the question
        // is asked only when the entry ends now.
        var later = null;
        if (action === "end" && row.primary && dates && dates.end) {
          later = el("p", "cbm-cd__say cbm-cd__later");
          body.appendChild(later);
          var planSync = function () {
            var plan = dates.plan();
            if (choice) choice.hidden = plan !== "";
            later.hidden = plan === "";
            later.textContent = plan === "ahead"
              ? "Until that day it stays the primary " + noun + "." + (others.length
                ? " On that day the " + noun + " " + who + " has had the longest becomes the primary." : "")
              : plan === "removed" ? "It stays the primary " + noun + "." : "";
          };
          dates.end.input.addEventListener("change", planSync);
          planSync();
        }
        if (records) body.appendChild(records.el);

        var handle = popup({
          title: title, body: body, size: size, close: "Cancel",
          actions: [{ label: label, main: !danger, danger: danger, run: run }],
          onClose: finish,
        });

        function run(h) {
          h = h || handle;
          // A second press while the first is still on its way says so.
          if (busy) { h.say("Still saving…"); return; }
          h.say("");
          var bad = (form ? form.check() || [] : []).concat(dates ? dates.check() : []);
          if (!bad.length) bad = null;
          if (bad) {
            h.say(bad.length === 1 ? "1 field needs attention." : bad.length + " fields need attention.");
            seen(bad[0]).focus();
            return;
          }
          var reading = form ? form.read(label, h.say) : Promise.resolve({});
          busy = true;
          reading.then(function (body) {
            if (!body) { busy = false; return null; }
            if (dates) dates.read(body);
            var method = "POST", path = "";
            if (action === "add") { body.kind = list.kind; }
            else if (action === "correct") { method = "PUT"; path = "/" + encodeURIComponent(row.id); }
            else if (action === "remove") { method = "DELETE"; path = "/" + encodeURIComponent(row.id); body = null; }
            else {
              path = "/" + encodeURIComponent(row.id) + "/" + action;
              if (action === "end" && choice && !choice.hidden) {
                var picked = choice.querySelector("input:checked");
                body.newPrimaryId = picked ? picked.value : "";
              }
              if (action === "end" && records) body.endRecords = records.ticked();
            }
            return opts.request(method, path, body).then(function (res) {
              busy = false; changed = true; fresh = res;
              warning = (res && res.warning) || null;
              handle.close();
            });
          }).catch(function (e) {
            busy = false;
            if (e && e.status === 401 && opts.signIn) { opts.signIn(); return; }
            var said = (e && e.message) || "That did not work. Please try again.";
            // A date the server refused is said under its field (UI-28).
            if (dates && e && e.status === 400 && dates.fail(said)) h.say("1 field needs attention.");
            else h.say(said);
          });
        }
      }
    }

    load();
    return { reload: load, data: function () { return data; } };
  }

  // --- a contact's place on a record (rulings CD10, CD11) ----------------------
  // Ending a company on a contact lists that company's records on which the
  // person is an active contact, each with a tick, on by default. A record
  // the member may not change is listed with the reason and left as it is.
  function recordsPart(found, who, company) {
    var box = el("div", "cbm-cd__records");
    var ticks = [];
    var rows = found.records || [];
    if (found.failed) {
      box.appendChild(el("p", "cbm-cd__say", "The records of " + company + " could not be read. " + who +
        " stays a contact of them; end them from each record."));
      return { el: box, ticked: function () { return []; } };
    }
    var can = rows.filter(function (r) { return r.canEnd; });
    var cannot = rows.filter(function (r) { return !r.canEnd; });
    if (can.length) {
      var set = el("fieldset", "cbm-cd__choice");
      set.appendChild(el("legend", "cbm-cd__flabel", who + " is an active contact of " +
        (can.length === 1 ? "this record" : "these records") + " of " + company +
        ". Leave a tick where they stop being a contact:"));
      can.forEach(function (r) {
        var l = el("label", "cbm-cd__radio cbm-cd__tick");
        var c = el("input"); c.type = "checkbox"; c.value = r.key; c.checked = true;
        l.appendChild(c);
        l.appendChild(doc.createTextNode(" " + (r.name || "A record") + (r.where ? " (" + r.where + ")" : "")));
        set.appendChild(l); ticks.push(c);
      });
      box.appendChild(set);
    }
    if (cannot.length || found.hidden) {
      box.appendChild(el("p", "cbm-cd__flabel cbm-cd__leftl", "Left as they are:"));
      var ul = el("ul", "cbm-cd__left");
      cannot.forEach(function (r) {
        ul.appendChild(el("li", null, (r.name || "A record") + (r.where ? " (" + r.where + ")" : "") + ": " +
          (r.reason || "You cannot change this record's contacts.")));
      });
      if (found.hidden) {
        ul.appendChild(el("li", null, found.hidden === 1
          ? "1 other record, which you do not have access to."
          : found.hidden + " other records, which you do not have access to."));
      }
      box.appendChild(ul);
    }
    return { el: box, ticked: function () {
      return ticks.filter(function (c) { return c.checked; }).map(function (c) { return c.value; });
    } };
  }

  // "End on this record" and "Make active again": one pop-up that says what
  // will happen and shows the date, set to today, which the member may
  // change (CD12). An end date before the start date, a start date before
  // the day the person last ended on the record, and a start date after
  // today are refused in words under the field, as the server refuses them.
  // An end date after today is a planned end (CD13): the person stays an
  // active contact until that day. Where one is already set (o.plannedEnd),
  // the pop-up changes it, or removes it when the date is emptied.
  var START_BEFORE_LAST_END = "The start date cannot be before the day this person last ended on this record.";
  function recordContact(o) {
    o = o || {};
    return new Promise(function (resolve) {
      var ending = o.action === "end";
      var who = o.who || "This person", record = o.record || "this record";
      var today = o.today || "", busy = false, changed = false, result = null;
      var primary = o.primary || {};
      var others = primary.others || [];
      var planned = ending && o.plannedEnd ? o.plannedEnd : "";
      var body = el("div", "cbm-cd__act");
      var text = planned
        ? who + " is set to stop being a contact of " + record + " on " + fmtDate(planned) + ", and is an active " +
          "contact until that day. Change the day below, or empty the box to remove the planned end date."
        : ending
        ? "This makes " + who + " a former contact of " + record + ". The end date is today, " + fmtDate(today) +
          ", unless you change it. " + who + " stays in the history of " + record + " with both dates, and past " +
          "conversations stay where they are. A former contact is not offered when you write an email, " +
          "is not invited to a session and is not sent a survey."
        : "This makes " + who + " an active contact of " + record + " again. The new start date is today, " +
          fmtDate(today) + ", unless you change it. The earlier dates stay in the history.";
      var choice = null;
      if (ending && primary.is && others.length) {
        choice = el("fieldset", "cbm-cd__choice");
        choice.appendChild(el("legend", "cbm-cd__flabel", who + " is the primary contact. Who becomes the primary contact?"));
        others.forEach(function (p, n) {
          var l = el("label", "cbm-cd__radio");
          var r = el("input"); r.type = "radio"; r.name = "cbmCdRecPrimary"; r.value = p.id; r.checked = n === 0;
          l.appendChild(r); l.appendChild(doc.createTextNode(" " + (p.name || "A contact")));
          choice.appendChild(l);
        });
      } else if (ending && primary.is && !planned) {
        text += " " + who + " is still shown as the primary contact of " + record + ".";
      }
      body.appendChild(el("p", "cbm-cd__say", text));
      var date = field(ending ? "Ended" : "Started", dateInput(today), { required: true });
      if (ending) {
        date.relabel("End date", !planned, planned ? PLANNED_HELP
          : "Today or an earlier day ends it now. A later day plans the end: " + who +
            " stays an active contact until that day.");
      }
      if (planned) date.input.value = planned;
      var grid = el("div", "cbm-cd__form");
      grid.appendChild(date.wrap);
      body.appendChild(grid);
      if (choice) body.appendChild(choice);
      // A planned end leaves the primary contact as it is (CD13).
      var later = null;
      if (ending && primary.is) { later = el("p", "cbm-cd__say cbm-cd__later"); body.appendChild(later); }
      function plan() {
        var v = date.input.value;
        return !ending ? "" : isAhead(v, today) ? "ahead" : (planned && !v) ? "removed" : "";
      }
      function planSync() {
        if (choice) choice.hidden = plan() !== "";
        if (later) {
          later.hidden = plan() === "";
          later.textContent = plan() === "" ? "" : who + " stays the primary contact of " + record +
            (plan() === "ahead" ? ". Choose another primary contact on the Contacts tab when you are ready." : ".");
        }
      }
      function problem() {
        var v = date.input.value, bad = "";
        if (!v) bad = planned ? "" : ending ? "Enter the end date." : "Enter the date it started.";
        else if (ending && o.startDate && v < o.startDate) bad = END_BEFORE_START;
        else if (!ending && o.lastEnded && v < o.lastEnded) bad = START_BEFORE_LAST_END;
        else if (!ending) bad = afterToday(v, today, "start");
        date.fail(bad);
        return bad;
      }
      date.input.addEventListener("change", function () { problem(); planSync(); });
      planSync();
      var label = ending ? "End on this record" : "Make active again";
      var press = planned ? "Save end date" : label;
      var handle = popup({
        title: planned ? "Change the planned end" : label, body: body, close: "Cancel",
        actions: [{ label: press, main: true, run: run }],
        onClose: function () { resolve({ changed: changed, result: result }); },
      });
      function run(h) {
        h = h || handle;
        // A second press while the first is still on its way says so.
        if (busy) { h.say("Still saving…"); return; }
        h.say("");
        if (problem()) { h.say("1 field needs attention."); seen(date.input).focus(); return; }
        var sent = {};
        sent[ending ? "endDate" : "startDate"] = date.input.value;
        if (choice && !choice.hidden) {
          var picked = choice.querySelector("input:checked");
          sent.newPrimaryId = picked ? picked.value : "";
        }
        busy = true;
        Promise.resolve().then(function () { return o.run(sent); }).then(function (res) {
          busy = false; changed = true; result = res || {};
          handle.close();
        }, function (e) {
          busy = false;
          if (e && e.status === 401 && o.signIn) { o.signIn(); return; }
          var said = (e && e.message) || "That did not work. Please try again.";
          // A date the server refused is said under its field (UI-28).
          if (e && e.status === 400 && / date /i.test(said)) {
            date.fail(said); h.say("1 field needs attention."); seen(date.input).focus();
          } else h.say(said);
        });
      }
    });
  }

  // --- the lists in a pop-up of their own (added in task 8) -------------------
  // For a screen whose form has no room for the lists (a View screen, a row
  // of a table): one pop-up that holds a contact's lists, with Close. An
  // action's pop-up never opens over it (UI-18: one pop-up at a time): it
  // closes first and opens again, on the list the action came from, when the
  // action is over.
  //
  //   CBMContactDetails.open({
  //     title: "Contact details of Rosa Rivera",
  //     contactName, request, companies, signIn, companyRecords,   // as for mount()
  //     note: "…",                                  // optional: one line under the lists
  //     onClose: function (changed) {},             // the member pressed Close
  //   });
  function open(opts) {
    opts = opts || {};
    var changedAny = false, focus = null;
    function show() {
      var acting = false;
      var body = el("div", "cbm-cd__pop");
      var host = el("div");
      body.appendChild(host);
      body.appendChild(el("p", "cbm-cd__fhelp", opts.note || "A change to these lists is saved when you confirm it."));
      var handle = popup({
        title: opts.title || "Contact details", body: body, size: "large", close: "Close", actions: [],
        onClose: function () { if (!acting && opts.onClose) opts.onClose(changedAny); },
      });
      mount(host, {
        contactName: opts.contactName, request: opts.request, companies: opts.companies,
        signIn: opts.signIn, focus: focus, companyRecords: opts.companyRecords,
        before: function () { acting = true; handle.close(); },
        after: function (changed, data, kind) {
          if (changed) changedAny = true;
          focus = kind;
          show();
        },
      });
    }
    show();
  }

  root.CBMContactDetails = { mount: mount, companyIntent: companyIntent, recordContact: recordContact, open: open };
})(window);
