/* CBMReport — the central report form (prds/central-services-plan.md CS8,
 * CS10, CS20; phase 3). Opened by Help's Report a defect (Problem) and
 * Request an enhancement (Idea) where this chapter is enrolled at the central
 * system and the central system takes reports (header.js loads this file the
 * first time). Needs dialog.js.
 *
 *   CBMReport.open({ kind: "problem" | "idea", app: "Client Management", onClose: fn });
 *
 * The member chooses Problem or Idea, gives a short title, answers the three
 * questions and says how urgent it is. The application adds the rest on the
 * server: the chapter, the page address and the record id, the version and
 * release tag, the member, the browser and the time; the page sends the
 * browser's recent failures (CBMBusy.recentFailures) and the screenshot,
 * which the member sees before sending and may remove.
 *
 * UI-28: labels above their fields, "Required" in words, a field checked when
 * the member leaves it and every field again on Send, a problem under its
 * field and the count in the foot. Typing is kept in this tab while the form
 * is open, and offered back if the form is closed and opened again; closing
 * with typing asks first (UI-18). Send saves the report in the chapter's own
 * database and says so on the button; the chapter sends it on (CS20).
 */
(function () {
  "use strict";
  if (window.CBMReport) return;

  var DRAFT_KEY = "cbm-report-draft";
  var URGENCY = [["stops", "It stops my work"], ["slows", "It slows me down"], ["can_wait", "It can wait"]];
  var QUESTIONS = [
    ["trying", "What were you trying to do?"],
    ["happened", "What happened?"],
    ["expected", "What did you expect?"],
  ];

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function readDraft() {
    try { return JSON.parse(sessionStorage.getItem(DRAFT_KEY) || "null"); } catch (_) { return null; }
  }
  function writeDraft(v) {
    try {
      if (v) sessionStorage.setItem(DRAFT_KEY, JSON.stringify(v)); else sessionStorage.removeItem(DRAFT_KEY);
    } catch (_) { /* storage blocked: the typing stays in the open form only */ }
  }
  function timeOf(ms) {
    var d = new Date(ms);
    return window.CBMFormat && window.CBMFormat.dateTime ? window.CBMFormat.dateTime(d.toISOString())
      : d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  }

  /* The screenshot. Set by the method chosen at stop 3a; until then none is
   * taken and the form says so. Returns a Promise of a data address
   * (data:image/png;base64,… or JPEG) or null. */
  function capture() { return Promise.resolve(null); }

  function open(opts) {
    if (!window.CBMDialog) return null;
    opts = opts || {};
    var form = el("form", "cbm-rpt");
    form.noValidate = true;
    form.addEventListener("submit", function (e) { e.preventDefault(); });
    var grid = el("div", "cbm-rpt__grid");
    form.appendChild(grid);
    var fields = {};

    function field(name, label, control, o) {
      o = o || {};
      var wrap = el("div", "cbm-rpt__field" + (o.wide ? " cbm-rpt__field--wide" : ""));
      var lab = el(o.group ? "span" : "label", "cbm-rpt__label", label);
      lab.id = "cbm-rpt-l-" + name;
      if (!o.group) { control.id = "cbm-rpt-" + name; lab.htmlFor = control.id; }
      else control.setAttribute("aria-labelledby", lab.id);
      if (o.required) lab.appendChild(el("span", "cbm-rpt__req", " Required"));
      wrap.appendChild(lab);
      wrap.appendChild(control);
      if (o.help) wrap.appendChild(el("p", o.warn ? "cbm-rpt__warn" : "cbm-rpt__help", o.help));
      var err = el("p", "cbm-rpt__err");
      err.setAttribute("data-cbm-inline", "");
      err.hidden = true;
      wrap.appendChild(err);
      (o.into || grid).appendChild(wrap);
      fields[name] = { c: control, err: err, check: o.check };
      control.addEventListener("blur", function () { check(name); }, true);
      return control;
    }
    function check(name) {
      var f = fields[name];
      var why = f.check ? f.check() : "";
      f.err.textContent = why;
      f.err.hidden = !why;
      if (f.c.classList) f.c.classList.toggle("cbm-rpt--bad", !!why);
      return !why;
    }

    // Problem or Idea: Report a defect chose Problem, Request an enhancement
    // chose Idea; the member may change it.
    var kinds = el("div", "cbm-rpt__kinds");
    kinds.setAttribute("role", "radiogroup");
    [["problem", "Problem: something is broken"], ["idea", "Idea: something to add or change"]].forEach(function (k) {
      var lab = el("label", "cbm-rpt__kind");
      var r = el("input"); r.type = "radio"; r.name = "cbm-rpt-kind"; r.value = k[0];
      r.checked = (opts.kind || "problem") === k[0];
      lab.appendChild(r); lab.appendChild(document.createTextNode(k[1]));
      kinds.appendChild(lab);
    });
    field("kind", "What is it?", kinds, { group: true, required: true, wide: true });
    function kind() { var r = kinds.querySelector("input:checked"); return r ? r.value : ""; }

    var title = el("input", "cbm-rpt__input"); title.type = "text"; title.maxLength = 200;
    field("title", "Title", title, { required: true, wide: true,
      help: "Do not type a client's name or other personal details. Describe the page and what happened instead.",
      warn: true,
      check: function () { return title.value.trim() ? "" : "Give the report a short title."; } });

    QUESTIONS.forEach(function (q) {
      var t = el("textarea", "cbm-rpt__input"); t.rows = 4; t.maxLength = 4000;
      field(q[0], q[1], t, { wide: true, check: function () {
        var any = QUESTIONS.some(function (x) { return fields[x[0]] && fields[x[0]].c.value.trim(); });
        return any || q[0] !== "happened" ? "" : "Answer at least one of the three questions.";
      } });
    });

    var urgency = el("select", "cbm-rpt__input");
    urgency.appendChild(el("option", null, "Choose one")).value = "";
    URGENCY.forEach(function (u) { var o = el("option", null, u[1]); o.value = u[0]; urgency.appendChild(o); });
    field("urgency", "How urgent is it?", urgency, { required: true,
      check: function () { return urgency.value ? "" : "Choose how urgent it is."; } });

    // The screenshot, shown before sending, with a button to remove it.
    var shot = null;
    var shotBox = el("div", "cbm-rpt__shot");
    field("screenshot", "Screenshot of the page", shotBox, { group: true, wide: true,
      help: "It may show client details. Only you, the support team and the committee can see it." });
    function drawShot(text) {
      shotBox.textContent = "";
      if (!shot) { shotBox.appendChild(el("p", "cbm-rpt__shotnone", text || "No screenshot is attached.")); return; }
      var img = el("img", "cbm-rpt__shotimg");
      img.src = shot; img.alt = "The screenshot sent with this report";
      shotBox.appendChild(img);
      var rm = el("button", "cbm-dlg__btn cbm-dlg__btn--second", "Remove screenshot");
      rm.type = "button";
      rm.addEventListener("click", function () { shot = null; drawShot("You removed the screenshot. The report is sent without it."); });
      shotBox.appendChild(rm);
    }
    drawShot("Taking the screenshot…");
    capture().then(function (data) { shot = data || null; drawShot(); },
                   function () { shot = null; drawShot("The screenshot could not be taken. The report is sent without it."); });

    // What is sent with it, folded away.
    var failures = window.CBMBusy && window.CBMBusy.recentFailures ? window.CBMBusy.recentFailures() : [];
    var sent = el("details", "cbm-rpt__sent");
    sent.appendChild(el("summary", null, "Sent with your report"));
    var facts = el("dl", "cbm-rpt__facts");
    [["Page", location.pathname + location.search], ["Application", opts.app || document.title],
     ["Also sent", "Your name and email, the version, the time and your browser"],
     ["Recent problems in this tab", failures.length ? failures.length + (failures.length === 1 ? " problem" : " problems") : "None"]]
      .forEach(function (p) { facts.appendChild(el("dt", null, p[0])); facts.appendChild(el("dd", null, p[1])); });
    sent.appendChild(facts);
    if (failures.length) {
      var ul = el("ul", "cbm-rpt__fails");
      failures.forEach(function (f) {
        ul.appendChild(el("li", null, [f.method, f.url, f.status ? "(" + f.status + ")" : "", f.message]
          .filter(Boolean).join(" ")));
      });
      sent.appendChild(ul);
    }
    form.appendChild(sent);

    function values() {
      var v = { kind: kind(), title: title.value, urgency: urgency.value };
      QUESTIONS.forEach(function (q) { v[q[0]] = fields[q[0]].c.value; });
      return v;
    }
    function typed() {
      var v = values();
      return !!(v.title.trim() || v.trying.trim() || v.happened.trim() || v.expected.trim());
    }
    function restore(v) {
      kinds.querySelectorAll("input").forEach(function (r) { r.checked = r.value === v.kind; });
      title.value = v.title || ""; urgency.value = v.urgency || "";
      QUESTIONS.forEach(function (q) { fields[q[0]].c.value = v[q[0]] || ""; });
    }
    var sending = false, done = false;
    function keep() { if (!done) writeDraft(typed() ? { at: Date.now(), values: values() } : null); }
    form.addEventListener("input", keep);
    form.addEventListener("change", keep);

    var dlg = window.CBMDialog.open({
      title: "Report a problem or idea", body: form, size: "large",
      dirty: function () { return !done && !sending && typed(); },
      onClose: function () {
        // Closing after "Discard changes" throws the typing away; closing
        // after sending has nothing left to keep.
        if (!typed() || done) writeDraft(null);
        if (opts.onClose) opts.onClose();
      },
      actions: [{ label: "Send report", main: true, keepOpen: true, run: function (d, b) {
        if (sending) return false;
        var bad = Object.keys(fields).filter(function (n) { return !check(n); });
        if (bad.length) {
          d.say(bad.length === 1 ? "1 field needs attention." : bad.length + " fields need attention.");
          var first = fields[bad[0]].c;
          if (first.scrollIntoView) first.scrollIntoView({ block: "center" });
          if (first.focus) first.focus();
          return false;
        }
        sending = true;
        d.say("");
        var v = values();
        var body = { kind: v.kind, title: v.title.trim(), trying: v.trying.trim(), happened: v.happened.trim(),
          expected: v.expected.trim(), urgency: v.urgency, app: opts.app || document.title,
          page: location.pathname + location.search, failures: failures, screenshot: shot || "" };
        return window.fetch("/reporting/api/reports", { method: "POST", credentials: "same-origin",
          headers: { "Content-Type": "application/json", Accept: "application/json" }, body: JSON.stringify(body) })
          .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { r: r, j: j }; }); })
          .then(function (res) {
            sending = false;
            if (!res.r.ok) {
              d.say((res.j && typeof res.j.detail === "string" && res.j.detail)
                || "The report was not saved. Your typing is kept. Try again in a minute.");
              return false;
            }
            // Saved in this chapter's database: a success with nothing to
            // decide shows on the pressed button (UI-18), then the form
            // closes back to Help. The chapter sends it on (CS20).
            done = true;
            writeDraft(null);
            window.CBMDialog.done(b, "Saved");
            setTimeout(function () { d.close(); }, 2000);
            return false;
          }, function () {
            sending = false;
            d.say("The report was not saved: the connection failed. Your typing is kept. Try again in a minute.");
            return false;
          });
      } }],
    });

    // Typing from a form closed earlier in this tab: offer it back (UI-28).
    var earlier = readDraft();
    if (earlier && earlier.values) {
      dlg.ask("You have a report you did not send, from " + timeOf(earlier.at) + ".", [
        { label: "Restore", main: true, run: function () {
          restore(earlier.values); dlg.el.querySelector(".cbm-dlg__btn--close").click(); return false; } },
        { label: "Discard", danger: true, run: function () {
          writeDraft(null); dlg.el.querySelector(".cbm-dlg__btn--close").click(); return false; } },
      ], "Not now");
    }
    return dlg;
  }

  window.CBMReport = { open: open, setCapture: function (fn) { capture = fn; } };
})();
