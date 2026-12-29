/* System Settings' Reminders tab (prds/164-dismiss-reminders-plan.md, task 4;
 * rulings DR8 and DR21): which reminders show on members' home pages, for how
 * many days, and the contact rules. Each change opens a pop-up and is saved,
 * and in force, at once. The server checks every figure and says what is
 * wrong; this page checks nothing of its own, so the two never disagree.
 */
(function () {
  "use strict";
  var api = null, data = null, change = null, opener = null;

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function add(parent) {
    Array.prototype.slice.call(arguments, 1).forEach(function (c) { if (c) parent.appendChild(c); });
    return parent;
  }
  function button(words, label, act) {
    var b = el("button", "cbm-button cbm-button--secondary", words);
    b.type = "button";
    if (label) b.setAttribute("aria-label", label);
    b.addEventListener("click", act);
    return b;
  }
  function days(n) { return n + (n === 1 ? " day" : " days"); }
  function figures(r) { return r.percent + "% of the agreed cadence, or " + days(r.days) + " without one"; }

  // --- the pop-up -------------------------------------------------------------

  // spec: {title, text, fields: [{name, label, value, choices}], save, run(values)}
  function ask(spec) {
    if (!data.inUse) {
      spec = { title: "Not in use on this system", text: "The reminder rules are not in use on this system, so "
        + "nothing can be saved here. Switch on Reminders by rules on the Settings tab first." };
    }
    change = spec;
    opener = document.activeElement;
    $("remTitle").textContent = spec.title;
    $("remText").textContent = spec.text || "";
    $("remText").hidden = !spec.text;
    $("remError").hidden = true;
    $("remFields").textContent = "";
    (spec.fields || []).forEach(function (f) {
      var box = el("div", "su__field"), label = el("label", null, f.label), input;
      if (f.choices) {
        input = el("select");
        f.choices.forEach(function (c) { var o = el("option", null, c[1]); o.value = c[0]; input.appendChild(o); });
      } else {
        input = el("input");
        input.type = "text";
        input.setAttribute("inputmode", "numeric");
        input.autocomplete = "off";
      }
      input.id = "rem-" + f.name;
      input.value = f.value;
      label.htmlFor = input.id;
      $("remFields").appendChild(add(box, label, input));
    });
    $("remSave").hidden = !spec.run;
    $("remSave").textContent = spec.save || "Save";
    $("remCancel").textContent = spec.run ? "Cancel" : "Close";
    $("remOverlay").hidden = false;
    ($("remFields").querySelector("select, input") || $("remCancel")).focus();
  }
  function shut() {
    $("remOverlay").hidden = true;
    change = null;
    // Drawn again after a save: the same button, found by its words.
    var back = opener, label = back && (back.getAttribute("aria-label") || back.textContent);
    if (back && !document.contains(back)) {
      back = Array.prototype.filter.call($("tab-reminders").querySelectorAll("button"), function (b) {
        return (b.getAttribute("aria-label") || b.textContent) === label;
      })[0];
    }
    if (back) back.focus();
  }
  async function submit(ev) {
    ev.preventDefault();
    var spec = change;
    if (!spec || !spec.run || spec.busy) return;
    var values = {};
    (spec.fields || []).forEach(function (f) { values[f.name] = $("rem-" + f.name).value; });
    spec.busy = true;
    $("remError").hidden = true;
    var save = $("remSave");
    try {
      data = await spec.run(values);
    } catch (e) {
      spec.busy = false;
      if (change !== spec) return;
      $("remError").textContent = e.message;
      $("remError").hidden = false;
      return;
    }
    // UI-18: the success shows on the pressed button, then the pop-up closes.
    save.textContent = (spec.done || "Saved") + " \u2713";
    await new Promise(function (done) { setTimeout(done, 900); });
    draw();
    if (change === spec) shut();
  }
  document.addEventListener("DOMContentLoaded", function () {
    $("remForm").addEventListener("submit", submit);
    $("remCancel").addEventListener("click", shut);
    $("remOverlay").addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") { ev.stopPropagation(); shut(); return; }
      if (ev.key !== "Tab") return;               // the keyboard stays in the pop-up (UI-34)
      var all = Array.prototype.filter.call(this.querySelectorAll("select, input, button"),
        function (n) { return !n.hidden; });
      var at = all.indexOf(document.activeElement);
      if (ev.shiftKey ? at <= 0 : at === all.length - 1) {
        ev.preventDefault();
        all[ev.shiftKey ? all.length - 1 : 0].focus();
      }
    });
  });

  // --- the changes --------------------------------------------------------------

  function send(path, method, body) {
    return api("/reminders/" + path, { method: method, body: body ? JSON.stringify(body) : undefined });
  }
  function changeType(t) {
    var fields = [{ name: "on", label: "Show this reminder", value: t.on ? "on" : "off",
                    choices: [["on", "On"], ["off", "Off"]] }];
    if (t.days != null) fields.push({ name: "days", label: "Number of days", value: String(t.days) });
    ask({ title: t.label, text: t.shows, fields: fields, run: function (v) {
      return send("types/" + encodeURIComponent(t.key), "PUT", { on: v.on === "on", days: v.days });
    } });
  }
  // "client", "partner" or "funder": the key is the member's own word.
  function ruleFields(c, r) {
    return [
      { name: "percent", label: "Percentage of the agreed cadence", value: r ? String(r.percent) : "" },
      { name: "days", label: "Number of days for a " + c.key + " with no cadence", value: r ? String(r.days) : "" },
    ];
  }
  function rulePath(c, r) {
    return "contact/" + encodeURIComponent(c.key) + (r ? "/" + encodeURIComponent(r.id) : "");
  }
  function addRule(c) {
    ask({ title: "Add a rule: " + c.label, text: "At 200%, a " + c.key + " with a monthly cadence is listed after "
      + "60 days with no contact.", fields: ruleFields(c, null), save: "Add rule", done: "Added",
      run: function (v) { return send(rulePath(c), "POST", v); } });
  }
  function changeRule(c, r) {
    ask({ title: "Change a rule: " + c.label, text: "A reminder a member dismissed under this rule stays dismissed.",
      fields: ruleFields(c, r), run: function (v) { return send(rulePath(c, r), "PUT", v); } });
  }
  function removeRule(c, r) {
    ask({ title: "Remove a rule: " + c.label, text: "Remove the rule for " + figures(r) + "? Its reminders leave "
      + "every member\u2019s home page.", save: "Remove rule", done: "Removed",
      run: function () { return send(rulePath(c, r), "DELETE"); } });
  }
  function startAgain() {
    if (data.inUse && !data.changed) {
      ask({ title: "Return to the starting rules", text: "The starting rules are already in force. "
        + "There is nothing to return." });
      return;
    }
    ask({ title: "Return to the starting rules", text: "Return every reminder and every contact rule to what a "
      + "chapter starts with? The changes made on this tab are lost; the history keeps a record of them.",
      save: "Return to the starting rules", done: "Returned", run: async function () {
        await api("/settings/home_reminder_settings", { method: "DELETE",
          body: JSON.stringify({ reason: "Returned to the starting rules on the Reminders tab." }) });
        return api("/reminders");
      } });
  }

  // --- the tab -------------------------------------------------------------------

  function table(heads, label) {
    var t = el("table", "su__table su__remtable"), tr = el("tr");
    t.setAttribute("aria-label", label);
    heads.forEach(function (h) { add(tr, el("th", null, h)); });
    var body = el("tbody");
    add(t, add(el("thead"), tr), body);
    return { table: t, body: body };
  }
  function row() {
    var tr = el("tr", "su__remrow");
    Array.prototype.forEach.call(arguments, function (cell) { add(tr, cell); });
    return tr;
  }
  // A state of the tab, not the answer to a press: it stays on the page
  // rather than opening as a pop-up (data-cbm-inline, frontend/shared/dialog.js).
  function inline(n) { n.setAttribute("data-cbm-inline", ""); return n; }
  function banner(words) { return inline(el("div", "su__banner su__banner--warn", words)); }

  function draw() {
    var box = $("tab-reminders");
    box.textContent = "";
    if (!data.inUse) add(box, banner("The reminder rules are not in use on this system. Members see the earlier "
      + "reminders, and nothing can be saved here. Switch on Reminders by rules on the Settings tab first."));
    if (data.problem) add(box, banner("The saved rules could not be read, so the starting rules are in force. "
      + "The next change you save here replaces the saved rules."));

    var types = table(["Reminder", "What it shows", "On or off", "Days", ""], "Reminders");
    data.types.forEach(function (t) {
      add(types.body, row(el("td", "su__remname", t.label), el("td", null, t.shows),
        el("td", t.on ? null : "su__muted", t.on ? "On" : "Off"),
        el("td", null, t.days == null ? "" : days(t.days)),
        add(el("td", "su__remacts"), button("Change", "Change: " + t.label, function () { changeType(t); }))));
    });
    add(box, el("h2", "su__h2", "Which reminders show"), types.table);

    data.contact.forEach(function (c) {
      var head = add(el("div", "su__remhead"), el("h2", "su__h2", c.label + " rules"),
        button("Add a rule", "Add a rule: " + c.label, function () { addRule(c); }));
      var rules = table(["With an agreed cadence", "With no cadence", ""], c.label + " rules");
      c.rules.forEach(function (r) {
        var name = r.percent + "% or " + days(r.days);
        add(rules.body, row(el("td", null, "After " + r.percent + "% of the cadence"), el("td", null, "After " + days(r.days) + " with no cadence"),
          add(el("td", "su__remacts"), button("Change", "Change the rule for " + name, function () { changeRule(c, r); }),
            button("Remove", "Remove the rule for " + name, function () { removeRule(c, r); }))));
      });
      add(box, head, c.on ? null : el("p", "su__hint", c.label + " is off, so these rules list nobody."), rules.table);
    });
    add(box, add(el("div", "su__remfoot"), button("Return to the starting rules", null, startAgain)));
  }

  function open(call) {
    api = call;
    var box = $("tab-reminders");
    var read = api("/reminders");
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(box, read);
    read.then(function (d) { data = d; draw(); }).catch(function (e) {
      box.textContent = "";
      add(box, inline(el("p", "form-error", "The reminder rules could not be read: " + e.message)),
        button("Try again", null, function () { open(call); }));
    });
  }
  window.SetupReminders = { open: open };
})();
