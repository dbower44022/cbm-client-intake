/* User Administration, phase 3 (prds/user-administration-plan.md): the
 * Account actions tab and the Preferences tab of a user page.
 *
 * Every action is the CRM's own, run with the administrator's sign-in
 * (ruling U1). Buttons are never disabled; a refusal comes back in words.
 * A new API key is shown once, here, and nowhere else (ruling 12-03-26,
 * option A): it is never stored, and leaving the page clears it. */
(function () {
  "use strict";

  var API = "/users/api";

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function button(text, secondary) {
    var b = el("button", "cbm-button ua__sm" + (secondary ? " cbm-button--secondary" : ""), text);
    b.type = "button";
    return b;
  }

  async function call(method, path, body) {
    var opts = { method: method, credentials: "same-origin", headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    var resp = await fetch(API + path, opts);
    var data = null;
    try { data = await resp.json(); } catch (e) {}
    if (!resp.ok) {
      var d = data && data.detail;
      var msg = (d && typeof d === "object" ? d.message : d) || ("Request failed (" + resp.status + ")");
      var err = new Error(msg);
      err.status = resp.status;
      err.data = d;
      throw err;
    }
    return data;
  }

  function note(box, text, bad) {
    box.innerHTML = "";
    box.appendChild(el("p", bad ? "form-error" : "ua__saved", text));
    box.hidden = false;
  }

  // --- Account actions ------------------------------------------------------------------

  /* One action: a button, a sentence saying what it does, and a place for
   * its confirmation and its answer. `confirm` (words) asks first. */
  function actionRow(list, spec) {
    var row = el("div", "ua__act");
    var head = el("div", "ua__act-head");
    var btn = button(spec.label, !spec.primary);
    head.appendChild(btn);
    head.appendChild(el("span", "ua__act-what", spec.what));
    row.appendChild(head);
    var out = el("div", "ua__act-out");
    out.hidden = true;
    row.appendChild(out);
    list.appendChild(row);

    function run() {
      out.innerHTML = ""; out.hidden = true;
      var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
      Promise.resolve(spec.run(out)).then(function (msg) {
        if (msg) note(out, msg, false);
      }).catch(function (err) {
        if (err.status === 401) { location.href = "/?next=" + encodeURIComponent(location.pathname + location.search); return; }
        note(out, err.message, true);
      }).finally(done);
    }

    btn.addEventListener("click", function () {
      if (!spec.confirm) { run(); return; }
      out.innerHTML = "";
      var p = el("div", "ua__confirm");
      p.appendChild(el("p", null, spec.confirm));
      var yes = button(spec.confirmLabel || "Yes, go ahead", false);
      var no = button("Cancel", true);
      yes.addEventListener("click", run);
      no.addEventListener("click", function () { out.innerHTML = ""; out.hidden = true; });
      p.appendChild(yes); p.appendChild(no);
      out.appendChild(p); out.hidden = false;
    });
    return { row: row, out: out };
  }

  function copyBox(label, value) {
    var wrap = el("div", "ua__secret");
    wrap.appendChild(el("div", "ua__k", label));
    var line = el("div", "ua__secret-line");
    var code = el("code", null, value);
    var copy = button("Copy", true);
    copy.addEventListener("click", function () {
      var done = function () { copy.textContent = "Copied"; setTimeout(function () { copy.textContent = "Copy"; }, 1500); };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(value).then(done, function () { copy.textContent = "Select and copy it by hand"; });
      } else { copy.textContent = "Select and copy it by hand"; }
    });
    line.appendChild(code); line.appendChild(copy);
    wrap.appendChild(line);
    return wrap;
  }

  function drawActions(box, st, ctx) {
    box.innerHTML = "";
    var facts = el("section", "ua__section");
    facts.appendChild(el("h3", null, "This account now"));
    var f = el("div", "ua__fields");
    function fact(k, v) {
      f.appendChild(el("div", "ua__k", k)); f.appendChild(el("div", "ua__v", v));
    }
    fact("Status", st.isActive ? "Active: it can sign in" : "Inactive: it cannot sign in");
    if (st.type === "api") {
      fact("Signs in with", (st.authMethod === "Hmac" ? "an HMAC key and secret" : "an API key")
        + (st.apiKeySet ? "" : " (none set yet)"));
    } else {
      fact("Email address", st.emailAddress || "None: the CRM cannot email this account");
      if (st.twoFactor !== null && st.twoFactor !== undefined) {
        fact("Two-factor authentication", st.twoFactor ? "On" : "Off");
      }
    }
    facts.appendChild(f);
    box.appendChild(facts);

    var list = el("section", "ua__section ua__acts");
    list.appendChild(el("h3", null, "Account actions"));
    var who = st.name || st.userName;

    if (st.type !== "api") {
      actionRow(list, {
        label: "Email a password-change link",
        what: "The CRM emails a link to choose a new password. The current password keeps working until the link is used.",
        run: function () {
          return call("POST", "/users/" + st.id + "/password/link").then(function (r) { return r.message; });
        },
      });
      actionRow(list, {
        label: "Email a new password",
        what: "The CRM makes a new password and emails it. The old password stops working at once.",
        confirm: "Email " + who + " a new password? Their current password stops working at once.",
        confirmLabel: "Yes, email a new password",
        run: function () {
          return call("POST", "/users/" + st.id + "/password/generate").then(function (r) { return r.message; });
        },
      });
      if (st.type !== "portal") {
        actionRow(list, {
          label: "Reset two-factor authentication",
          what: "Switches two-factor authentication off, for someone who has lost their phone. They set it up again themselves.",
          confirm: "Switch off two-factor authentication for " + who + "? Until they set it up again, their password alone signs them in.",
          confirmLabel: "Yes, switch it off",
          run: function () {
            return call("POST", "/users/" + st.id + "/two-factor/reset").then(function (r) {
              ctx.refresh(); return r.message;
            });
          },
        });
      }
    } else {
      actionRow(list, {
        label: "Generate a new API key",
        what: "The CRM makes a new key. The old key stops working at once, so every integration using it must get the new one.",
        confirm: "Make a new API key for " + who + "? The old key stops working at once. The new key is shown once, here.",
        confirmLabel: "Yes, make a new key",
        run: function (out) {
          return call("POST", "/users/" + st.id + "/api-key").then(function (r) {
            out.innerHTML = "";
            var b = el("div", "ua__secretbox");
            b.appendChild(el("p", "ua__warn", "Copy it now. This page shows it once: it is not kept anywhere, and leaving or reloading this page clears it."));
            b.appendChild(copyBox("API key", r.apiKey));
            if (r.secretKey) b.appendChild(copyBox("HMAC secret", r.secretKey));
            out.appendChild(b); out.hidden = false;
            return null;
          });
        },
      });
    }

    actionRow(list, st.isActive ? {
      label: "Deactivate",
      what: "The normal way an account ends: it can no longer sign in to the CRM or any application. Its records and history stay.",
      confirm: "Deactivate " + who + "? They can no longer sign in to the CRM or any application. Activate undoes it.",
      confirmLabel: "Yes, deactivate",
      run: function () {
        return call("POST", "/users/" + st.id + "/active", { active: false }).then(function (r) {
          ctx.changed(r.detail); return "Deactivated. Activate undoes it.";
        });
      },
    } : {
      label: "Activate",
      what: "Lets the account sign in again, with the teams and roles it had.",
      run: function () {
        return call("POST", "/users/" + st.id + "/active", { active: true }).then(function (r) {
          ctx.changed(r.detail); return "Activated. It can sign in again.";
        });
      },
    });

    var del = actionRow(list, {
      label: "Delete",
      what: "Only for an account that has never signed in and has no record assigned to it. Any other account is deactivated instead.",
      run: function (out) {
        out.innerHTML = ""; out.hidden = false;
        out.appendChild(el("p", "ua__hint", "Checking the sign-in log and every record type…"));
        return call("GET", "/users/" + st.id + "/delete-check").then(function (c) {
          out.innerHTML = "";
          if (!c.allowed) {
            var p = el("div", "form-error");
            p.appendChild(el("p", null, "This account cannot be deleted here:"));
            var ul = el("ul");
            c.reasons.forEach(function (r) { ul.appendChild(el("li", null, r)); });
            p.appendChild(ul);
            p.appendChild(el("p", null, st.isActive ? "Use Deactivate instead." : "It is already inactive, which is how a used account ends."));
            out.appendChild(p);
            return null;
          }
          var conf = el("div", "ua__confirm");
          conf.appendChild(el("p", null, "Delete " + who + " for good? It has never signed in and no record is assigned to it. This cannot be undone."));
          var yes = button("Yes, delete it", false), no = button("Cancel", true);
          yes.addEventListener("click", function () {
            var done = window.CBMBusy ? CBMBusy.start(yes) : function () {};
            call("DELETE", "/users/" + st.id).then(function (r) {
              ctx.deleted(r.message);
            }).catch(function (err) { note(out, err.message, true); }).finally(done);
          });
          no.addEventListener("click", function () { out.innerHTML = ""; out.hidden = true; });
          conf.appendChild(yes); conf.appendChild(no);
          out.appendChild(conf);
          return null;
        });
      },
    });
    del.row.classList.add("ua__act--danger");
    box.appendChild(list);
  }

  function loadActions(box, userId, ctx) {
    var req = call("GET", "/users/" + userId + "/actions").then(function (st) {
      drawActions(box, st, ctx);
    }).catch(function (err) { note(box, err.message, true); });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(box, req);
    return req;
  }

  // --- Preferences ----------------------------------------------------------------------

  function prefInput(f, logo) {
    var wrap = el("label", "ua__ef");
    wrap.appendChild(el("span", null, f.label));
    var get;
    if (f.kind === "bool") {
      wrap.className = "ua__tick";
      var cb = el("input"); cb.type = "checkbox"; cb.checked = !!f.value;
      wrap.insertBefore(cb, wrap.firstChild);
      get = function () { return cb.checked; };
    } else if (f.kind === "enum" || f.kind === "int") {
      var sel = el("select");
      // The value shown is the one the CRM uses: the account's own, else the
      // CRM's system setting. "Not set" appears only when it has neither.
      if (f.value == null) sel.appendChild(new Option("Not set", ""));
      f.options.forEach(function (o) { sel.appendChild(new Option(o.label, String(o.value))); });
      sel.value = f.value == null ? "" : String(f.value);
      wrap.appendChild(sel);
      get = function () {
        if (sel.value === "") return null;
        return f.kind === "int" ? parseInt(sel.value, 10) : sel.value;
      };
    } else if (f.kind === "multi") {
      wrap = el("div", "ua__ef");
      wrap.appendChild(el("span", null, f.label));
      var box = el("div", "ua__checks");
      var ticks = [];
      f.options.forEach(function (o) {
        var l = el("label", "ua__tick");
        var c = el("input"); c.type = "checkbox"; c.value = o.value;
        c.checked = (f.value || []).indexOf(o.value) >= 0;
        l.appendChild(c); l.appendChild(document.createTextNode(o.label));
        box.appendChild(l); ticks.push(c);
      });
      wrap.appendChild(box);
      get = function () { return ticks.filter(function (c) { return c.checked; }).map(function (c) { return c.value; }); };
    } else if (f.kind === "html") {
      wrap = el("div", "ua__ef ua__ef--wide");
      wrap.appendChild(el("span", null, f.label));
      // No uploadImage hook on purpose: a signature rides outbound email,
      // and recipients can reach neither the app nor the CRM. The logo
      // button places the publicly hosted organisation logo instead.
      var ed = window.CBMRichText && CBMRichText.create(f.value || "", {
        imageBlockedMessage: "Uploaded images can't be included in an email signature, so it was removed. Use the Insert logo toolbar button instead.",
        logo: logo,
      });
      if (ed) {
        wrap.appendChild(ed);
        get = function () { return ed._cbmRichText.getValue(); };
      } else {
        var ta = el("textarea"); ta.value = f.value || ""; ta.rows = 6;
        wrap.appendChild(ta);
        get = function () { return ta.value; };
      }
    } else {
      var inp = el("input"); inp.type = "text"; inp.value = f.value || "";
      wrap.appendChild(inp);
      get = function () { return inp.value; };
    }
    return { node: wrap, get: get };
  }

  function same(a, b) {
    if (Array.isArray(a) || Array.isArray(b)) {
      return JSON.stringify((a || []).slice().sort()) === JSON.stringify((b || []).slice().sort());
    }
    var x = (a === "" || a == null) ? null : a, y = (b === "" || b == null) ? null : b;
    return x === y;
  }

  function drawPrefs(box, userId, form) {
    box.innerHTML = "";
    var msg = el("div"); msg.hidden = true;
    var grid = el("div", "ua__prefs");
    var inputs = [];
    var logo = { url: form.logoUrl || "", alt: form.logoAlt || "logo" };
    form.sections.forEach(function (s) {
      var sec = el("fieldset", "ua__section ua__fs");
      sec.appendChild(el("legend", null, s.title));
      s.fields.forEach(function (f) {
        var i = prefInput(f, logo);
        // The starting value is read from the drawn control, so an editor
        // that normalises its HTML does not count as a change.
        inputs.push({ name: f.name, get: i.get, initial: null });
        sec.appendChild(i.node);
      });
      grid.appendChild(sec);
    });
    box.appendChild(grid);
    inputs.forEach(function (i) { i.initial = i.get(); });
    if (form.crmOnly && form.crmOnly.length) {
      box.appendChild(el("p", "ua__hint", "Changed only in the CRM's own Preferences screen: " + form.crmOnly.join(", ") + "."));
    }
    var bar = el("p", "ua__actions");
    var save = button("Save Preferences", false);
    bar.appendChild(save);
    box.appendChild(bar);
    box.appendChild(msg);
    save.addEventListener("click", function () {
      var fields = {};
      inputs.forEach(function (i) {
        var v = i.get();
        if (!same(v, i.initial)) fields[i.name] = v;
      });
      if (!Object.keys(fields).length) { note(msg, "Nothing was changed.", true); return; }
      var done = window.CBMBusy ? CBMBusy.start(save) : function () {};
      call("PUT", "/users/" + userId + "/preferences", { fields: fields }).then(function (r) {
        inputs.forEach(function (i) { if (i.name in fields) i.initial = fields[i.name]; });
        note(msg, "Saved: " + r.changed.join(", ") + ".", false);
      }).catch(function (err) { note(msg, err.message, true); }).finally(done);
    });
  }

  function loadPrefs(box, userId) {
    var req = call("GET", "/users/" + userId + "/preferences").then(function (form) {
      drawPrefs(box, userId, form);
    }).catch(function (err) { note(box, err.message, true); });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(box, req);
    return req;
  }

  window.UAActions = { load: loadActions, loadPrefs: loadPrefs };
})();
