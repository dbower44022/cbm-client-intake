/* User Administration, phase 2: the create and edit form
 * (prds/user-administration-plan.md). One form for both. Save sends only
 * what changed. Buttons are never disabled: a missing input is named in
 * words on Save. A user name on a mentor profile is refused with a link to
 * Mentor Administration (ruling U3). A new Regular or Administrator account
 * is made only with the Not a person tick; without it the server refuses and
 * names the registration form, with its address (Doug, 12-14-26).
 *
 *   UAEdit.open(user | null, done)   // done(id, savedPayload) or done(null)
 */
(function () {
  "use strict";

  var API = "/users/api";
  var options = null;     // GET /options, read once
  var start = null;       // the values the form opened with (edit), or null (create)
  var userId = null;
  var onDone = null;
  var cmpTimer = null;

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  async function api(path, opts) {
    opts = opts || {};
    opts.credentials = "same-origin";
    if (opts.body && typeof opts.body !== "string") {
      opts.body = JSON.stringify(opts.body);
      opts.headers = { "Content-Type": "application/json" };
    }
    var resp = await fetch(API + path, opts);
    var data = null;
    try { data = await resp.json(); } catch (e) {}
    if (!resp.ok) {
      var d = data && data.detail;
      var err = new Error((d && (typeof d === "string" ? d : d.message)) || ("Request failed (" + resp.status + ")"));
      err.status = resp.status; err.extra = (d && typeof d === "object") ? d : null;
      throw err;
    }
    return data;
  }

  // --- building blocks --------------------------------------------------------------------

  function field(label, input, hint) {
    var w = el("label", "ua__ef");
    w.appendChild(el("span", "ua__k", label));
    w.appendChild(input);
    if (hint) w.appendChild(el("span", "ua__hint", hint));
    return w;
  }
  function text(name, value) {
    var i = el("input"); i.type = "text"; i.name = name; i.value = value || ""; return i;
  }
  function select(name, choices, value, blank) {
    var s = el("select"); s.name = name;
    if (blank != null) s.appendChild(new Option(blank, ""));
    choices.forEach(function (c) {
      var v = typeof c === "string" ? c : (c.value != null ? c.value : c.id);
      var l = typeof c === "string" ? c : (c.label || c.name);
      s.appendChild(new Option(l, v));
    });
    s.value = value || "";
    return s;
  }
  function box(title) {
    var f = el("fieldset", "ua__section ua__fs");
    f.appendChild(el("legend", null, title));
    return f;
  }

  // --- email addresses and phone numbers --------------------------------------------------

  function contactRows(kind, rows) {
    var wrap = el("div", "ua__contacts"); wrap.dataset.kind = kind;
    var list = el("div"); wrap.appendChild(list);
    function add(r) {
      r = r || {};
      var row = el("div", "ua__crow");
      var v = el("input"); v.type = kind === "email" ? "email" : "tel"; v.className = "ua__cval"; v.value = r.value || "";
      v.placeholder = kind === "email" ? "name@example.org" : "216 555 0100";
      row.appendChild(v);
      if (kind === "phone") {
        var t = select("", options.phoneTypes, r.type || options.phoneTypes[0]); t.className = "ua__ctype"; row.appendChild(t);
      }
      var p = el("label", "ua__tick"); var pr = el("input"); pr.type = "radio"; pr.name = kind + "Primary"; pr.className = "ua__cprim"; pr.checked = !!r.primary;
      p.appendChild(pr); p.appendChild(document.createTextNode(" Primary")); row.appendChild(p);
      var o = el("label", "ua__tick"); var oo = el("input"); oo.type = "checkbox"; oo.className = "ua__copt"; oo.checked = !!r.optOut;
      o.appendChild(oo); o.appendChild(document.createTextNode(" Opted out")); row.appendChild(o);
      var iv = el("label", "ua__tick"); var ii = el("input"); ii.type = "checkbox"; ii.className = "ua__cinv"; ii.checked = !!r.invalid;
      iv.appendChild(ii); iv.appendChild(document.createTextNode(" Invalid")); row.appendChild(iv);
      var rm = el("button", "cbm-button cbm-button--secondary ua__sm", "Remove"); rm.type = "button";
      rm.addEventListener("click", function () { row.remove(); });
      row.appendChild(rm);
      list.appendChild(row);
    }
    (rows || []).forEach(add);
    var more = el("button", "cbm-button cbm-button--secondary ua__sm", kind === "email" ? "Add an email address" : "Add a phone number");
    more.type = "button"; more.addEventListener("click", function () { add({ primary: !list.children.length }); });
    wrap.appendChild(more);
    if (!rows || !rows.length) add({ primary: true });
    return wrap;
  }

  function readContacts(kind) {
    var wrap = document.querySelector('.ua__contacts[data-kind="' + kind + '"]');
    var out = [];
    wrap.querySelectorAll(".ua__crow").forEach(function (row) {
      var v = row.querySelector(".ua__cval").value.trim();
      if (!v) return;
      var r = { value: v, primary: row.querySelector(".ua__cprim").checked,
                optOut: row.querySelector(".ua__copt").checked, invalid: row.querySelector(".ua__cinv").checked };
      if (kind === "phone") r.type = row.querySelector(".ua__ctype").value;
      out.push(r);
    });
    if (out.length && !out.some(function (r) { return r.primary; })) out[0].primary = true;
    return out;
  }

  // --- teams and roles --------------------------------------------------------------------

  function teamsTable(v) {
    var t = el("table", "ua__grid ua__teams");
    var hr = el("tr");
    ["Member", "Team", "Position in the team", "Default team"].forEach(function (h) { hr.appendChild(el("th", null, h)); });
    t.appendChild(el("thead")).appendChild(hr);
    var tb = el("tbody");
    options.teams.forEach(function (team) {
      var tr = el("tr"); tr.dataset.team = team.id;
      var on = (v.teamsIds || []).indexOf(team.id) >= 0;
      var c1 = el("td"); var cb = el("input"); cb.type = "checkbox"; cb.className = "ua__tm"; cb.checked = on;
      cb.setAttribute("aria-label", "Member of " + team.name); c1.appendChild(cb);
      var c3 = el("td"); var pos = el("input"); pos.type = "text"; pos.className = "ua__tpos";
      pos.value = ((v.teamsColumns || {})[team.id] || {}).role || ""; pos.placeholder = "optional";
      c3.appendChild(pos);
      var c4 = el("td"); var df = el("input"); df.type = "radio"; df.name = "defaultTeam"; df.className = "ua__tdef";
      df.checked = v.defaultTeamId === team.id; df.setAttribute("aria-label", "Default team " + team.name); c4.appendChild(df);
      tr.appendChild(c1); tr.appendChild(el("td", null, team.name)); tr.appendChild(c3); tr.appendChild(c4);
      tb.appendChild(tr);
    });
    t.appendChild(tb);
    return t;
  }

  function readTeams() {
    var ids = [], cols = {}, def = null;
    document.querySelectorAll(".ua__teams tbody tr").forEach(function (tr) {
      var id = tr.dataset.team;
      if (tr.querySelector(".ua__tm").checked) {
        ids.push(id);
        cols[id] = { role: tr.querySelector(".ua__tpos").value.trim() };
        if (tr.querySelector(".ua__tdef").checked) def = id;
      }
    });
    return { teamsIds: ids, teamsColumns: cols, defaultTeamId: def };
  }

  function checklist(name, items, chosen) {
    var w = el("div", "ua__checks"); w.dataset.name = name;
    items.forEach(function (it) {
      var l = el("label", "ua__tick"); var c = el("input"); c.type = "checkbox"; c.value = it.id;
      c.checked = (chosen || []).indexOf(it.id) >= 0;
      l.appendChild(c); l.appendChild(document.createTextNode(" " + it.name)); w.appendChild(l);
    });
    if (!items.length) w.textContent = "None in the CRM.";
    return w;
  }
  function readChecks(name) {
    var w = document.querySelector('.ua__checks[data-name="' + name + '"]');
    if (!w) return null;
    return Array.prototype.map.call(w.querySelectorAll("input:checked"), function (c) { return c.value; });
  }

  // --- copy access from another account (plan § 6.3) --------------------------------------

  function copyAccess() {
    var w = el("div", "ua__copy");
    var q = el("input"); q.type = "search"; q.placeholder = "Type two letters of a name or user name";
    var list = el("div", "ua__cmpList");
    w.appendChild(field("Copy teams and roles from another account", q,
      "Replaces the ticks below with that account's teams, positions, default team and roles. Nothing is saved until you press Save."));
    w.appendChild(list);
    q.addEventListener("input", function () {
      clearTimeout(cmpTimer);
      cmpTimer = setTimeout(async function () {
        list.innerHTML = "";
        if (q.value.trim().length < 2) return;
        try {
          var d = await api("/users?filter=&q=" + encodeURIComponent(q.value.trim()));
          d.rows.filter(function (r) { return r.id !== userId; }).slice(0, 8).forEach(function (r) {
            var b = el("button", "cbm-button cbm-button--secondary ua__sm", (r.name || "") + " (" + (r.userName || "") + ")");
            b.type = "button";
            b.addEventListener("click", async function () {
              try {
                var src = await api("/users/" + encodeURIComponent(r.id));
                var v = src.values;
                document.querySelectorAll(".ua__teams tbody tr").forEach(function (tr) {
                  var id = tr.dataset.team, on = v.teamsIds.indexOf(id) >= 0;
                  tr.querySelector(".ua__tm").checked = on;
                  tr.querySelector(".ua__tpos").value = on ? ((v.teamsColumns[id] || {}).role || "") : "";
                  tr.querySelector(".ua__tdef").checked = v.defaultTeamId === id;
                });
                document.querySelectorAll('.ua__checks[data-name="rolesIds"] input').forEach(function (c) {
                  c.checked = v.rolesIds.indexOf(c.value) >= 0;
                });
                list.innerHTML = ""; q.value = "";
                list.appendChild(el("p", "ua__hint", "Copied from " + (src.name || src.userName) + ". Press Save to keep it."));
              } catch (err) { list.textContent = err.message; }
            });
            list.appendChild(b);
          });
          if (!list.children.length) list.textContent = "No other account matches.";
        } catch (err) { list.textContent = err.message; }
      }, 300);
    });
    return w;
  }

  // --- the form ---------------------------------------------------------------------------

  /* Phase 3a (U6): while copying is on, a linked login's salutation, first
   * name, last name and phone are the Contact's, shown here as values with a
   * button to the Contact, and never sent from this form. */
  var owned = null;
  function ownedValue(label, value) {
    var w = el("div", "ua__ef");
    w.appendChild(el("span", "ua__k", label));
    w.appendChild(el("span", null, value || "—"));
    return w;
  }
  function editOnContact() {
    var p = el("p", "ua__hint");
    p.appendChild(document.createTextNode("Salutation, first name, last name and phone come from "
      + (owned.name || "the Contact") + " and are copied here. Change them on the Contact. "));
    var b = el("button", "cbm-button cbm-button--secondary ua__sm", "Edit on the Contact");
    b.type = "button";
    b.addEventListener("click", function () {
      window.open("/directory/contacts/record/" + encodeURIComponent(owned.id), "_blank");
    });
    p.appendChild(b);
    return p;
  }

  function build(v, creating) {
    var form = $("editForm"); form.innerHTML = "";
    owned = (!creating && v.contactOwns && v.contactOwns.id) ? v.contactOwns : null;
    var who = box("Name and sign-in");
    who.appendChild(field("User name", text("userName", v.userName),
      creating ? "Usually the person's email address. Lower case; it is how they sign in."
               : "Changing it changes how the person signs in."));
    if (owned) {
      who.appendChild(editOnContact());
      who.appendChild(ownedValue("Salutation", v.salutationName));
      who.appendChild(ownedValue("First name", v.firstName));
      who.appendChild(field("Middle name", text("middleName", v.middleName)));
      who.appendChild(ownedValue("Last name", v.lastName));
    } else {
      who.appendChild(field("Salutation", select("salutationName", options.salutations, v.salutationName, "—")));
      who.appendChild(field("First name", text("firstName", v.firstName)));
      who.appendChild(field("Middle name", text("middleName", v.middleName)));
      who.appendChild(field("Last name", text("lastName", v.lastName), "Needed."));
    }
    who.appendChild(field("Title", text("title", v.title)));
    who.appendChild(field("Gender", select("gender", options.genders, v.gender, "—")));
    form.appendChild(who);

    var reach = box("Email addresses and phone numbers");
    reach.appendChild(el("p", "ua__k", "Email addresses"));
    reach.appendChild(contactRows("email", v.emailAddressData));
    reach.appendChild(el("p", "ua__k", "Phone numbers"));
    if (owned) {
      reach.appendChild(ownedValue("Primary phone, from the Contact",
        ((v.phoneNumberData || []).filter(function (x) { return x.primary; })[0] || {}).value));
    } else {
      reach.appendChild(contactRows("phone", v.phoneNumberData));
    }
    form.appendChild(reach);

    var acc = box("Teams and Access Control");
    acc.appendChild(field("Type", select("type", options.types, v.type || "regular")));
    var notPerson = null;
    if (creating) {
      var np = el("input"); np.type = "checkbox"; np.id = "notAPerson";
      notPerson = field("Not a person: no mailbox and no member record", np,
        "Tick this for a system account, such as one a script signs in with. A person joins through the registration form.");
      acc.appendChild(notPerson);
    }
    var act = el("input"); act.type = "checkbox"; act.name = "isActive"; act.checked = v.isActive !== false;
    acc.appendChild(field("Active", act, "An inactive account cannot sign in. Its records and history stay."));
    acc.appendChild(copyAccess());
    acc.appendChild(el("p", "ua__k", "Teams"));
    acc.appendChild(teamsTable(v));
    acc.appendChild(el("p", "ua__k", "Roles given to the account itself"));
    acc.appendChild(checklist("rolesIds", options.roles, v.rolesIds));
    acc.appendChild(el("p", "ua__hint", "Most accounts need no role of their own: a team's roles apply to its members."));
    form.appendChild(acc);

    if (options.portals) {
      var por = box("Portal");
      por.appendChild(el("p", "ua__k", "Portals"));
      por.appendChild(checklist("portalsIds", options.portals, v.portalsIds));
      por.appendChild(el("p", "ua__k", "Portal roles"));
      por.appendChild(checklist("portalRolesIds", options.portalRoles, v.portalRolesIds));
      form.appendChild(por);
    }
    var api_ = box("API"); api_.dataset.only = "api";
    api_.appendChild(field("Authentication method", select("authMethod", options.authMethods, v.authMethod || "ApiKey")));
    api_.appendChild(el("p", "ua__hint", "A new key is made on the Account actions tab with Generate a new API key, which shows it once."));
    form.appendChild(api_);
    var misc = box("Misc"); var any = false;
    [["workingTimeCalendar", "Working time calendar"], ["layoutSet", "Layout set"], ["dashboardTemplate", "Dashboard template"]]
      .forEach(function (m) {
        if (options[m[0] + "s"]) { any = true; misc.appendChild(field(m[1], select(m[0] + "Id", options[m[0] + "s"], v[m[0] + "Id"], "—"))); }
      });
    if (any) form.appendChild(misc);

    if (creating) {
      var send = box("The person's sign-in");
      var cb = el("input"); cb.type = "checkbox"; cb.id = "sendAccess"; cb.checked = true;
      send.appendChild(field("Email the sign-in to the person", cb,
        "The CRM makes a password and emails the user name and password to the primary email address. This page never sees the password."));
      form.appendChild(send);
    }
    function showApi() {
      var type = form.querySelector('[name="type"]').value;
      api_.hidden = type !== "api";
      // The tick is asked only of the types a person signs in with.
      if (notPerson) notPerson.hidden = type !== "regular" && type !== "admin";
    }
    form.querySelector('[name="type"]').addEventListener("change", showApi);
    showApi();
  }

  function read() {
    var f = $("editForm");
    var out = {};
    ["userName", "salutationName", "firstName", "middleName", "lastName", "title", "gender", "type", "authMethod",
     "workingTimeCalendarId", "layoutSetId", "dashboardTemplateId"].forEach(function (n) {
      var i = f.querySelector('[name="' + n + '"]');
      if (i) out[n] = i.value.trim();
    });
    if (out.type !== "api") delete out.authMethod;
    out.isActive = f.querySelector('[name="isActive"]').checked;
    var t = readTeams();
    out.teamsIds = t.teamsIds; out.teamsColumns = t.teamsColumns; out.defaultTeamId = t.defaultTeamId || "";
    out.rolesIds = readChecks("rolesIds");
    ["portalsIds", "portalRolesIds"].forEach(function (n) { var c = readChecks(n); if (c) out[n] = c; });
    out.emailAddressData = readContacts("email");
    if (!owned) out.phoneNumberData = readContacts("phone");
    return out;
  }

  /* Equal as values: key order and null-versus-empty never count as a change. */
  function canon(v) {
    if (v == null) return "";
    if (Array.isArray(v)) return v.map(canon);
    if (typeof v === "object") {
      var o = {}; Object.keys(v).sort().forEach(function (k) { o[k] = canon(v[k]); }); return o;
    }
    return v;
  }
  function same(a, b) { return JSON.stringify(canon(a)) === JSON.stringify(canon(b)); }

  /* Only what changed. Teams travel with their positions; a contact list
   * travels whole. */
  function diff(now) {
    var out = {};
    Object.keys(now).forEach(function (k) {
      if (k === "teamsColumns") return;
      var before = start[k];
      if (k === "teamsIds" || k === "rolesIds" || k === "portalsIds" || k === "portalRolesIds") {
        if (!same((before || []).slice().sort(), now[k].slice().sort())) out[k] = now[k];
      } else if (!same(before, now[k])) out[k] = now[k];
    });
    var cols = function (ids, c) { var o = {}; ids.forEach(function (i) { o[i] = ((c || {})[i] || {}).role || ""; }); return o; };
    if (out.teamsIds || !same(cols(now.teamsIds, start.teamsColumns), cols(now.teamsIds, now.teamsColumns))) {
      out.teamsIds = now.teamsIds; out.teamsColumns = now.teamsColumns;
    }
    return out;
  }

  function problem(now, creating) {
    if (!now.userName) return "Give a user name.";
    if (!owned && !now.lastName) return "Give a last name.";
    if (now.defaultTeamId && now.teamsIds.indexOf(now.defaultTeamId) < 0) return "The default team must be one of the ticked teams.";
    if (creating && $("sendAccess").checked && !now.emailAddressData.length)
      return "To email the sign-in, give an email address, or untick Email the sign-in to the person.";
    return null;
  }

  function showError(err) {
    var box_ = $("editError"); box_.innerHTML = "";
    box_.appendChild(document.createTextNode(err.message));
    var mp = err.extra && err.extra.mentorProfile;
    if (mp) {
      box_.appendChild(document.createTextNode(" "));
      var a = el("a", null, "Open " + mp.name + " in Mentor Administration");
      a.href = "/mentoradmin/?mentor=" + encodeURIComponent(mp.id); a.target = "cbm-mentoradmin";
      box_.appendChild(a);
    }
    // A person is not made here: the registration form's address, as a link.
    var reg = err.extra && err.extra.registrationForm;
    if (reg && reg.url) {
      box_.appendChild(document.createTextNode(" The registration form is at "));
      var r = el("a", null, new URL(reg.url, location.origin).href);
      r.href = reg.url; r.target = "_blank"; r.rel = "noopener";
      box_.appendChild(r);
    }
    box_.hidden = false;
  }

  async function save() {
    var creating = !userId;
    var now = read();
    $("editError").hidden = true;
    var why = problem(now, creating);
    if (why) { showError(new Error(why)); return; }
    try {
      if (creating) {
        var made = await api("/users", { method: "POST", body: { fields: now, sendAccess: $("sendAccess").checked,
                                                                 notAPerson: $("notAPerson").checked } });
        close(made.id, null);
      } else {
        var changed = diff(now);
        if (!Object.keys(changed).length) { showError(new Error("Nothing was changed.")); return; }
        var saved = await api("/users/" + encodeURIComponent(userId), { method: "PUT", body: { fields: changed } });
        close(userId, saved);
      }
    } catch (err) {
      if (err.status === 401) { location.href = "/?next=" + encodeURIComponent("/users/"); return; }
      showError(err);
    }
  }

  function close(id, saved) {
    $("editView").hidden = true;
    var done = onDone; onDone = null;
    if (done) done(id, saved);
  }

  async function open(user, done) {
    onDone = done; userId = user ? user.id : null;
    start = user ? user.values : null;
    $("editError").hidden = true;
    $("editTitle").textContent = user ? "Edit " + (user.name || user.userName) : "New account";
    $("editHint").textContent = user
      ? "Only what you change is sent to the CRM, and every change is recorded with its old and new value."
      : "This page makes accounts that are not people, such as an API user. A person joins through the registration form, and Mentor Administration makes their sign-in, with the mailbox and the link to the profile, when they are approved.";
    $("editForm").innerHTML = "";
    $("editView").hidden = false;
    try {
      if (!options) {
        var req = api("/options");
        if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("editForm"), req);
        options = await req;
      }
      build(start || { isActive: true, type: "regular", teamsIds: [], rolesIds: [] }, !user);
    } catch (err) { showError(err); }
  }

  document.addEventListener("DOMContentLoaded", function () {
    $("saveBtn").addEventListener("click", save);
    $("cancelBtn").addEventListener("click", function () { close(null, null); });
  });

  window.UAEdit = { open: open, _diff: function (s, n) { start = s; return diff(n); } };
})();
