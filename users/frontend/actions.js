/* User Administration, phase 3 (prds/user-administration-plan.md): the
 * Other actions menu of a user page (each action in a pop-up) and its
 * Preferences tab.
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

  // --- Other actions: a menu beside Edit, each action in its own pop-up ----------------
  //
  // Doug, 12-04-26: the user page carries two buttons at its right, Edit and
  // Other actions. Other actions lists the account actions; each opens a
  // pop-up that says how the action works and offers it, or Cancel.

  function modal(title) {
    var dlg = el("dialog", "ua__dlg");
    dlg.appendChild(el("h2", "ua__dlg-title", title));
    var body = el("div", "ua__dlg-body"); dlg.appendChild(body);
    var msg = el("div", "ua__dlg-msg"); msg.hidden = true; dlg.appendChild(msg);
    var foot = el("div", "ua__dlg-foot"); dlg.appendChild(foot);
    function close() { if (dlg.open) dlg.close(); dlg.remove(); }
    dlg.addEventListener("close", function () { dlg.remove(); });
    document.body.appendChild(dlg);
    var m = {
      dlg: dlg, body: body, foot: foot, close: close,
      p: function (text, cls) { return body.appendChild(el("p", cls || null, text)); },
      list: function (items) {
        var ul = el("ul", "ua__dlg-list");
        items.forEach(function (t) { ul.appendChild(el("li", null, t)); });
        return body.appendChild(ul);
      },
      say: function (text, bad) {
        msg.innerHTML = "";
        if (text) msg.appendChild(el("p", bad ? "form-error" : "ua__saved", text));
        msg.hidden = !text;
      },
      button: function (label, primary, fn) {
        var b = el("button", "cbm-button" + (primary ? "" : " cbm-button--secondary"), label);
        b.type = "button"; b.addEventListener("click", fn); foot.appendChild(b); return b;
      },
      /* After the action: only a Close button, which refreshes the page. */
      finish: function (onClose) {
        foot.innerHTML = "";
        var c = m.button("Close", true, function () { close(); if (onClose) onClose(); });
        c.focus();
      },
    };
    return m;
  }

  /* An action pop-up: the instructions, then the action button and Cancel.
   * `go(m)` runs the action and returns the words to show, or null when it
   * drew its own answer. */
  function actionDialog(spec, ctx) {
    var m = modal(spec.title);
    spec.help.forEach(function (t) { m.p(t); });
    if (spec.facts && spec.facts.length) m.list(spec.facts);
    if (spec.warn) m.p(spec.warn, "ua__dlg-warn");
    var go = m.button(spec.goLabel, true, function () {
      m.say("");
      var done = window.CBMBusy ? CBMBusy.start(go) : function () {};
      Promise.resolve(spec.go(m)).then(function (words) {
        if (words) m.say(words, false);
        m.finish(spec.changes ? ctx.refresh : null);
      }).catch(function (err) {
        if (err.status === 401) { location.href = "/?next=" + encodeURIComponent(location.pathname + location.search); return; }
        m.say(err.message, true);
      }).finally(done);
    });
    m.button("Cancel", false, m.close);
    m.dlg.showModal();
    go.focus();
    return m;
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

  /* The menu's items for this account, each opening its pop-up. */
  function items(st, ctx) {
    var who = st.name || st.userName;
    var out = [];
    var email = st.emailAddress || "no email address";
    if (st.type !== "api") {
      out.push({ label: "Email a password-change link", run: function () {
        actionDialog({
          title: "Email a password-change link to " + who,
          help: ["Use this when someone has forgotten their password. They are emailed a link; they open it and choose a new password themselves.",
                 "Their current password keeps working until they use the link. Nothing else about the account changes."],
          facts: ["The link goes to: " + email, "The account is " + (st.isActive ? "active." : "inactive: no link is sent until it is activated.")],
          goLabel: "Email the link",
          go: function () { return call("POST", "/users/" + st.id + "/password/link").then(function (r) { return r.message; }); },
        }, ctx);
      } });
      var newPw = st.appPasswordMail ? "Stop the password and email a link" : "Email a new password";
      out.push({ label: newPw, run: function () {
        actionDialog({
          title: (st.appPasswordMail ? "Stop the password of " : "Email a new password to ") + who,
          help: st.appPasswordMail
            ? ["Use this when someone's current password must stop working at once, for example when it may be known to someone else. The current password is replaced straight away, and they are emailed a link to choose a new one; no password is emailed.",
               "Prefer Email a password-change link where it will do: their current password keeps working until they choose a new one."]
            : ["Use this when someone needs a password at once and cannot use a link. The CRM makes a new password and emails it to them; this page never sees it.",
               "Prefer Email a password-change link where it will do: it lets the person choose their own."],
          facts: [(st.appPasswordMail ? "The link goes to: " : "The password goes to: ") + email],
          warn: st.appPasswordMail ? "Their current password stops working at once, before the email arrives."
                                   : "Their current password stops working as soon as the email is sent.",
          goLabel: newPw,
          go: function () { return call("POST", "/users/" + st.id + "/password/generate").then(function (r) { return r.message; }); },
        }, ctx);
      } });
      if (st.type !== "portal") {
        out.push({ label: "Reset two-factor authentication", run: function () {
          actionDialog({
            title: "Reset two-factor authentication for " + who,
            help: ["Use this when someone has lost the phone that makes their sign-in codes. It switches two-factor authentication off for the account; they set it up again from their own Preferences in the CRM.",
                   "Until they do, their password alone signs them in."],
            facts: ["Two-factor authentication is " + (st.twoFactor ? "on" : (st.twoFactor === false ? "off: there is nothing to reset" : "in an unknown state")) + " for this account."],
            goLabel: "Switch it off",
            changes: true,
            go: function () { return call("POST", "/users/" + st.id + "/two-factor/reset").then(function (r) { return r.message; }); },
          }, ctx);
        } });
      }
    } else {
      out.push({ label: "Generate a new API key", run: function () {
        actionDialog({
          title: "Generate a new API key for " + who,
          help: ["Use this when the key may have leaked, or an integration needs a fresh one. The CRM makes a new key and this pop-up shows it once.",
                 "Copy it into the integration that signs in as this account before you close the pop-up."],
          facts: ["This account signs in with " + (st.authMethod === "Hmac" ? "an HMAC key and secret." : "an API key.")],
          warn: "The old key stops working at once. The new key is not kept anywhere: closing this pop-up clears it.",
          goLabel: "Make a new key",
          go: function (m) {
            return call("POST", "/users/" + st.id + "/api-key").then(function (r) {
              m.body.innerHTML = "";
              m.p("Copy it now. It is shown once: it is not kept anywhere, and closing this pop-up clears it.", "ua__dlg-warn");
              m.body.appendChild(copyBox("API key", r.apiKey));
              if (r.secretKey) m.body.appendChild(copyBox("HMAC secret", r.secretKey));
              return null;
            });
          },
        }, ctx);
      } });
    }
    if (st.isActive) {
      out.push({ label: "Deactivate", run: function () {
        actionDialog({
          title: "Deactivate " + who,
          help: ["This is the normal way an account ends. The person can no longer sign in to the CRM or to any of the applications.",
                 "Their records, their history and the account's teams and roles stay. Activate undoes it."],
          goLabel: "Deactivate",
          changes: true,
          go: function () {
            return call("POST", "/users/" + st.id + "/active", { active: false }).then(function (r) {
              ctx.changed(r.detail); return "Deactivated. Activate, in Other actions, undoes it.";
            });
          },
        }, ctx);
      } });
    } else {
      out.push({ label: "Activate", run: function () {
        actionDialog({
          title: "Activate " + who,
          help: ["The account can sign in again, with the teams and roles it had when it was deactivated.",
                 "If the person needs a password, use Email a password-change link afterwards."],
          goLabel: "Activate",
          changes: true,
          go: function () {
            return call("POST", "/users/" + st.id + "/active", { active: true }).then(function (r) {
              ctx.changed(r.detail); return "Activated. The account can sign in again.";
            });
          },
        }, ctx);
      } });
    }
    out.push({ label: "Delete", run: function () { deleteDialog(st, ctx); } });
    return out;
  }

  /* Delete checks first (ruling U2), then either asks or explains. */
  function deleteDialog(st, ctx) {
    var who = st.name || st.userName;
    var m = modal("Delete " + who);
    m.p("Delete is only for an account made by mistake: one that has never signed in and has no record assigned to it. Any other account is deactivated instead, so its history keeps its name.");
    var wait = m.p("Checking the sign-in log and every record type…", "ua__hint");
    var cancel = m.button("Cancel", false, m.close);
    m.dlg.showModal();
    call("GET", "/users/" + st.id + "/delete-check").then(function (c) {
      wait.remove();
      if (!c.allowed) {
        m.p("This account cannot be deleted:");
        m.list(c.reasons);
        m.foot.innerHTML = "";
        if (st.isActive) {
          m.button("Deactivate instead", true, function () {
            m.close();
            var d = items(st, ctx).filter(function (i) { return i.label === "Deactivate"; })[0];
            if (d) d.run();
          });
          m.button("Cancel", false, m.close);
        } else {
          m.p("It is already inactive, which is how a used account ends.");
          m.button("Close", true, m.close);
        }
        return;
      }
      m.p("It has never signed in and no record is assigned to it.");
      m.p("This cannot be undone.", "ua__dlg-warn");
      m.foot.innerHTML = "";
      var go = m.button("Delete it for good", true, function () {
        m.say("");
        var done = window.CBMBusy ? CBMBusy.start(go) : function () {};
        call("DELETE", "/users/" + st.id).then(function (r) {
          m.close(); ctx.deleted(r.message);
        }).catch(function (err) { m.say(err.message, true); }).finally(done);
      });
      m.button("Cancel", false, m.close);
    }).catch(function (err) {
      wait.remove(); m.say(err.message, true);
      cancel.focus();
    });
  }

  function closeMenus() {
    document.querySelectorAll(".ua__menu").forEach(function (u) { u.hidden = true; });
    document.querySelectorAll(".ua__menubtn").forEach(function (b) { b.setAttribute("aria-expanded", "false"); });
  }
  document.addEventListener("click", closeMenus);
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") closeMenus(); });

  /* Wire the Other actions button: each press reads the account's state
   * afresh, so the menu fits it (type, active, two-factor). */
  function wireMenu(btn, ul, userId, ctx) {
    btn.addEventListener("click", function (ev) {
      ev.stopPropagation();
      var opening = ul.hidden;
      closeMenus();
      if (!opening || !userId()) return;
      var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
      call("GET", "/users/" + userId() + "/actions").then(function (st) {
        ul.innerHTML = "";
        items(st, ctx).forEach(function (it) {
          var li = el("li"); li.setAttribute("role", "none");
          var b = el("button", null, it.label); b.type = "button"; b.setAttribute("role", "menuitem");
          b.addEventListener("click", function () { closeMenus(); it.run(); });
          li.appendChild(b); ul.appendChild(li);
        });
        ul.hidden = false; btn.setAttribute("aria-expanded", "true");
        if (window.CBMDropMenu) CBMDropMenu.fit(ul, btn);   // opened late, after the click (#153)
        var first = ul.querySelector("button"); if (first) first.focus();
      }).catch(function (err) {
        if (err.status === 401) { location.href = "/?next=" + encodeURIComponent(location.pathname + location.search); return; }
        var m = modal("Other actions"); m.say(err.message, true); m.button("Close", true, m.close); m.dlg.showModal();
      }).finally(done);
    });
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

  window.UAActions = { wireMenu: wireMenu, loadPrefs: loadPrefs };
})();
