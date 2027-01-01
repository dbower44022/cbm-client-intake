/* CBMEdit — the one Edit pop-up (UI-STANDARDS.md UI-28; the pilot of
 * prds/ui-standards-build-plan.md phase 5, behind UI_PILOT). Needs dialog.js.
 *
 *   CBMEdit.open({
 *     title: "Edit Riverside Bakery",
 *     groups: [{ title, fields: [{ name, label, type, required, options, help, parts }] }],
 *     values: { name: "...", ... },          // the record as read
 *     save: function (changes) { return Promise },  // only the changed fields
 *     draft: { kind: "companies", id: "...", name: "Riverside Bakery", url: location.href },
 *     onSaved: function (changes) { ... },   // the View screen redraws and highlights
 *   });
 *
 * Types: varchar, text, enum, multiEnum, bool, int, date, datetime, address
 * (its parts are Street, City, State, PostalCode, Country, with the address
 * paste-parser when the page has it). Labels sit above their fields;
 * "Required" follows a required label in words; a field is checked when the
 * member leaves it and every field again on Save; a problem shows under its
 * field in red, and the foot says how many need attention. Values are tidied
 * on leaving a field (phone, spaces, email). Enter in a one-line field saves.
 * Only changed fields are sent. A draft is kept every 30 seconds and when the
 * page is left, in the application, never in the record; opening Edit again
 * offers to restore it. Text is never parsed as HTML.
 */
(function () {
  "use strict";
  if (window.CBMEdit) return;
  var DRAFT_MS = 30 * 1000;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function draftUrl(d) {
    return "/api/portal/drafts/" + encodeURIComponent(d.kind) + "/" + encodeURIComponent(d.id);
  }
  function tidy(f, v) {
    if (typeof v !== "string") return v;
    var s = v.replace(/\s+$/, "").replace(/^\s+/, "");
    if (/phone/i.test(f.name) && window.CBMFormat) s = window.CBMFormat.phone(s);
    if (/email/i.test(f.name)) s = s.toLowerCase();
    return s;
  }
  function problem(f, v) {
    var empty = v == null || v === "" || (Array.isArray(v) && !v.length);
    if (f.required && empty) return "Enter " + f.label.toLowerCase() + ".";
    if (empty) return "";
    if (/email/i.test(f.name) && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v)) return "Enter an email address like name@example.com.";
    if (/website|url/i.test(f.name) && !/^https?:\/\/\S+\.\S+/.test(v) && !/^\S+\.\S+$/.test(v)) return "Enter a web address like example.org.";
    if (f.type === "int" && isNaN(Number(v))) return "Enter a number.";
    if (/PostalCode$/.test(f.name) && !/^\d{5}(-\d{4})?$/.test(v)) return "Enter a 5-digit ZIP code.";
    return "";
  }

  function control(f, value) {
    var c;
    if (f.type === "text" || f.type === "wysiwyg") {
      c = el("textarea", "cbm-edit__input");
      c.rows = 5;
      c.value = value == null ? "" : String(value);
    } else if (f.type === "enum") {
      c = el("select", "cbm-edit__input");
      c.appendChild(el("option", null, "Not set")).value = "";
      (f.options || []).forEach(function (o) { var op = el("option", null, o); op.value = o; c.appendChild(op); });
      c.value = value == null ? "" : value;
    } else if (f.type === "multiEnum") {
      c = el("div", "cbm-edit__checks");
      var vals = Array.isArray(value) ? value : [];
      (f.options || []).forEach(function (o) {
        var lab = el("label", "cbm-edit__check");
        var cb = el("input"); cb.type = "checkbox"; cb.value = o; cb.checked = vals.indexOf(o) >= 0;
        lab.appendChild(cb); lab.appendChild(document.createTextNode(" " + o));
        c.appendChild(lab);
      });
    } else if (f.type === "bool") {
      c = el("input", "cbm-edit__bool"); c.type = "checkbox"; c.checked = !!value;
    } else if (f.type === "date" || f.type === "datetime") {
      if (window.CBMDateTime && f.type === "datetime") {
        c = window.CBMDateTime.create({ value: value || null });
        c.classList.add("cbm-edit__dt");
      } else {
        c = el("input", "cbm-edit__input"); c.type = "date"; c.value = value ? String(value).slice(0, 10) : "";
      }
    } else {
      c = el("input", "cbm-edit__input");
      c.type = "text";
      c.value = value == null ? "" : String(value);
      if (f.type === "int") c.inputMode = "numeric";
      // Fields sized to what they hold (UI-4).
      if (/PostalCode$|State$/.test(f.name)) c.classList.add("cbm-edit__input--short");
    }
    return c;
  }
  function read(f, c) {
    if (f.type === "multiEnum") {
      return Array.prototype.slice.call(c.querySelectorAll("input:checked")).map(function (x) { return x.value; });
    }
    if (f.type === "bool") return c.checked;
    if (f.type === "datetime" && window.CBMDateTime && c.classList.contains("cbm-edit__dt")) return window.CBMDateTime.read(c);
    return c.value === "" ? null : c.value;
  }
  function same(a, b) {
    if (a == null || a === "") a = null;
    if (b == null || b === "") b = null;
    return JSON.stringify(a) === JSON.stringify(b);
  }

  function open(opts) {
    if (!window.CBMDialog) return null;
    var fields = [];
    var form = el("form", "cbm-edit");
    form.noValidate = true;
    form.addEventListener("submit", function (e) { e.preventDefault(); });

    function addField(box, f, value) {
      var wrap = el("div", "cbm-edit__field" + (f.type === "text" || f.type === "multiEnum" ? " cbm-edit__field--wide" : ""));
      var id = "cbm-edit-" + f.name;
      var lab = el("label", "cbm-edit__label", f.label);
      lab.htmlFor = id;
      if (f.required) lab.appendChild(el("span", "cbm-edit__req", " Required"));
      var c = control(f, value);
      c.id = id;
      // A phone shows tidied, "(216) 555-0188", from the start (UI-28).
      if (c.tagName === "INPUT" && typeof value === "string" && /phone/i.test(f.name)) c.value = tidy(f, value);
      wrap.appendChild(lab);
      wrap.appendChild(c);
      if (f.help) wrap.appendChild(el("p", "cbm-edit__help", f.help));
      var err = el("p", "cbm-edit__err");
      err.setAttribute("data-cbm-inline", "");
      err.hidden = true;
      wrap.appendChild(err);
      box.appendChild(wrap);
      var rec = { f: f, c: c, err: err, start: value };
      fields.push(rec);
      c.addEventListener("blur", function () {
        if (c.tagName === "INPUT" && c.type === "text") { var t = tidy(f, c.value); if (t !== c.value) c.value = t; }
        check(rec);
      }, true);
      return rec;
    }
    function check(rec) {
      // A date and time with one half filled reads as empty; the control
      // shows its own words under itself, so this field's line stays quiet
      // and the field still counts as needing attention (#133).
      if (rec.f.type === "datetime" && window.CBMDateTime && window.CBMDateTime.problem &&
          rec.c.classList.contains("cbm-edit__dt") && window.CBMDateTime.problem(rec.c)) {
        window.CBMDateTime.check(rec.c, { focus: false });
        rec.err.hidden = true;
        return false;
      }
      var why = problem(rec.f, read(rec.f, rec.c));
      rec.err.textContent = why;
      rec.err.hidden = !why;
      rec.c.classList.toggle("cbm-edit--bad", !!why);
      return !why;
    }

    (opts.groups || []).forEach(function (g) {
      var sec = el("fieldset", "cbm-edit__group");
      sec.appendChild(el("legend", "cbm-edit__legend", g.title));
      var grid = el("div", "cbm-edit__grid");
      sec.appendChild(grid);
      (g.fields || []).forEach(function (f) {
        if (f.type === "address") {
          var parts = f.parts || [];
          var words = ["Street", "City", "State", "ZIP code", "Country"];
          var made = parts.map(function (p, i) {
            // "Street", not "Address: Street" (UI-24; page audit).
            return addField(grid, { name: p, label: words[i], type: i === 0 ? "text" : "varchar" },
              (opts.values || {})[p]);
          });
          if (window.CBMAddress && made.length >= 4) {
            try {
              window.CBMAddress.attach({ line1: made[0].c, city: made[1].c, state: made[2].c,
                postalCode: made[3].c, country: made[4] ? made[4].c : null });
            } catch (e) { /* the paste-parser is a help, never a requirement */ }
          }
        } else {
          addField(grid, f, (opts.values || {})[f.name]);
        }
      });
      form.appendChild(sec);
    });

    function changes() {
      var out = {};
      fields.forEach(function (r) {
        var v = read(r.f, r.c);
        if (typeof v === "string") v = tidy(r.f, v);
        // The stored value is tidied the same way before comparing, so a
        // phone stored as "+12165550188" is not a change merely by being
        // shown as "(216) 555-0188" (page audit: Escape asked "Discard your
        // changes?" with nothing typed).
        var start = typeof r.start === "string" ? tidy(r.f, r.start) : r.start;
        if (!same(v, start)) out[r.f.name] = v;
      });
      return out;
    }
    function dirty() { return Object.keys(changes()).length > 0; }

    // Drafts (UI-28): every 30 seconds and when the page is left.
    var d = opts.draft;
    // lastSent is what the server has answered that it keeps, so a draft that
    // was refused or got no answer goes again at the next turn. mayBeKept says
    // one was sent at all: the page leaving hears no answer, and a draft that
    // may be there is taken away when nothing is left to keep.
    var timer = null, lastSent = "", mayBeKept = false, turn = 0;
    function keepDraft(beacon) {
      if (!d) return;
      var ch = changes();
      var body = JSON.stringify({ fields: ch, name: d.name || "", url: d.url || location.href });
      if (body === lastSent) return;
      if (!Object.keys(ch).length) { if (mayBeKept) dropDraft(); return; }
      mayBeKept = true;
      var mine = ++turn;
      if (beacon && navigator.sendBeacon) {
        navigator.sendBeacon(draftUrl(d), new Blob([body], { type: "application/json" }));
      } else {
        fetch(draftUrl(d), { method: "PUT", credentials: "same-origin",
          headers: { "Content-Type": "application/json" }, body: body })
          .then(function (r) { if (r.ok && mine === turn) lastSent = body; }, function () {});
      }
    }
    function dropDraft() {
      lastSent = ""; mayBeKept = false; turn += 1;
      if (d) fetch(draftUrl(d), { method: "DELETE", credentials: "same-origin" }).catch(function () {});
    }
    function onLeave() { keepDraft(true); }

    var dlg = window.CBMDialog.open({
      title: opts.title || "Edit",
      body: form,
      dirty: dirty,
      actions: [{ label: "Save", main: true, keepOpen: true, run: function (h) {
        var bad = fields.filter(function (r) { return !check(r); });
        if (bad.length) {
          h.say(bad.length === 1 ? "1 field needs attention." : bad.length + " fields need attention.");
          bad[0].c.scrollIntoView({ block: "center" });
          if (bad[0].c.classList.contains("cbm-dt")) window.CBMDateTime.check(bad[0].c);
          else if (bad[0].c.focus) bad[0].c.focus();
          return false;
        }
        var ch = changes();
        if (!Object.keys(ch).length) { h.close(); return false; }
        return Promise.resolve(opts.save(ch)).then(function () {
          dropDraft();
          h.close();
          if (opts.onSaved) opts.onSaved(ch);
          return false;
        });
      } }],
      close: "Cancel",
      onClose: function () {
        clearInterval(timer);
        window.removeEventListener("pagehide", onLeave);
      },
    });
    if (d) {
      timer = setInterval(function () { keepDraft(false); }, DRAFT_MS);
      window.addEventListener("pagehide", onLeave);
      dlg.discardDraft = dropDraft;
      // A draft from before: offer it.
      fetch(draftUrl(d), { credentials: "same-origin", headers: { Accept: "application/json" } })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (res) {
          var dr = res && res.draft;
          if (!dr || !dr.fields || !Object.keys(dr.fields).length) return;
          var when = window.CBMFormat && dr.savedAt ? window.CBMFormat.dateTime(dr.savedAt) : "earlier";
          function restore() {
            fields.forEach(function (r) {
              if (!(r.f.name in dr.fields)) return;
              var v = dr.fields[r.f.name];
              if (r.f.type === "multiEnum") {
                r.c.querySelectorAll("input").forEach(function (cb) { cb.checked = (v || []).indexOf(cb.value) >= 0; });
              } else if (r.f.type === "bool") r.c.checked = !!v;
              else if (r.c.tagName === "INPUT" || r.c.tagName === "SELECT" || r.c.tagName === "TEXTAREA") r.c.value = v == null ? "" : v;
            });
          }
          if (opts.restoreDraft) { restore(); return; }
          function back() { dlg.el.querySelector(".cbm-dlg__buttons .cbm-dlg__btn--close").click(); }
          function offer() {
            dlg.ask("You have unsaved changes from " + when + ".", [
              { label: "Restore", main: true, run: function () { restore(); back(); return false; } },
              { label: "Discard", danger: true, run: function () {
                // Discarding throws away typing, so it asks first (UI-28),
                // in the same pop-up's foot (one pop-up at a time, UI-18).
                dlg.ask("Throw away the changes you did not save?", [
                  { label: "Discard changes", danger: true, run: function () { dropDraft(); back(); return false; } },
                ], "Keep them");
                return false;
              } },
            ], "Not now");
          }
          offer();
        }).catch(function () {});
    }
    return dlg;
  }

  window.CBMEdit = { open: open, problem: problem, tidy: tidy };
})();
