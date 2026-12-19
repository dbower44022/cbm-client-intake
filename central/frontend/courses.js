/* Central services, the Courses tab (prds/145-course-editor-plan.md, task 5):
 * the course list, the course editor and the approval screen.
 *
 * The list: the one shared toolbar (UI-31, /shared/gridbar.js) with a Status
 * filter, New course and Open course on the right. The editor (CE3): the
 * course details at the top (D4), then the body as a column of cards, the
 * introduction and free sections as text areas, each section of steps with
 * its step cards (the five lines, copy boxes, one picture) and its
 * checkpoint. Cards are added, moved and removed with buttons and the
 * numbers follow; each step keeps its hidden key (D1), which the server
 * gives a new card at its first save. Each text box has Insert ▾ (D5): the
 * tokens are chosen, never typed. The checks at save (D7) show beside their
 * box; a draft is saved whatever they say, and Publish refuses in words.
 *
 * Save is the page's one main action; Preview and Publish beside it; Other
 * Actions ▾ holds the rest, Review this draft first (CE7, task 6): Claude's
 * notes stand beside the box they concern, each place named by the server
 * (course, intro, section:<index>, step:<key>, checkpoint:<key>), marked with
 * the draft version they were made on. Every action opens a pop-up; a refusal is shown in
 * the pop-up's foot in the server's words; buttons are never disabled or
 * hidden (UI-8): the server decides who may do what (central/courses/workflow.py). */
(function () {
  "use strict";

  var CS = window.CS;
  var el = CS.el;
  function $(id) { return document.getElementById(id); }

  var FIELDS = [["where", "Where"], ["action", "Action"], ["see", "You should see"],
    ["ifnot", "If not"], ["why", "What it does"]];
  var STATUS_TONE = { published: "green", draft: "navy", waiting: "amber", retiring: "amber", retired: "grey" };
  var STATUS_WORDS = { published: "Published", draft: "Draft open", waiting: "Waiting for approval",
    retiring: "Retirement asked", retired: "Retired" };
  var FILTERS = [
    { key: "status", label: "Status", kind: "several", field: "status",
      options: Object.keys(STATUS_WORDS).map(function (k) { return { value: k, label: STATUS_WORDS[k] }; }) }];

  var list = null;          // {courses, mayEdit, mayApprove}
  var grid = null;
  var selected = null;
  var page = null;          // one course's payload
  var model = null;         // the form being edited
  var dirty = false;
  var checks = [];
  var view = "list";

  function statusWord(state) {
    return el("span", "cs__status cs__status--" + (STATUS_TONE[state] || "navy"), STATUS_WORDS[state] || state);
  }
  function when(stamp) {
    if (!stamp) return "";
    return window.CBMFormat ? CBMFormat.dateTime(stamp) : CS.localTime(stamp);
  }
  function failed(e, m) {
    if (e.status === 401) return CS.showLogin(e.message);
    if (m) m.say(e.message); else CS.message("Not done", e.message);
  }
  function enc(s) { return encodeURIComponent(s); }
  /* A trainer's words as a sentence: one full stop at the end, never two. */
  function sentence(text) { text = String(text || "").trim(); return /[.!?]$/.test(text) ? text : text + "."; }

  function show(name) {
    view = name;
    $("coursesList").hidden = name !== "list";
    $("courseEdit").hidden = name !== "edit";
    $("courseApproval").hidden = name !== "approval";
  }

  // --- the list --------------------------------------------------------------------------

  function rows() { return (list && list.courses) || []; }
  function find(id) { return rows().filter(function (c) { return c.id === id; })[0] || null; }
  function ensureGrid() {
    if (!grid) grid = CBMGrid.enhance($("coursesGrid"), { key: "central.courses", toolbar: {
      host: $("coursesBar"), noun: "course|courses", filters: FILTERS, actions: $("coursesActions"),
      empty: "No course is held on the central system yet. Create one with New course, or ask the central administrator to copy the repository's courses in.",
      onChange: function () { drawList(); } } });
    return grid;
  }
  function drawList() {
    var body = $("coursesRows"); body.innerHTML = "";
    var g = ensureGrid();
    rows().forEach(function (c) {
      if (!g.bar.test(c)) return;
      var tr = el("tr"); tr.dataset.id = c.id;
      if (c.id === selected) tr.classList.add("is-selected");
      CS.cell(tr, el("span", "cs__name", c.title || c.id), (c.title || "").toLowerCase());
      CS.cell(tr, c.revision || "Not published", c.revision || "");
      CS.cell(tr, statusWord(c.status), c.statusWords);
      CS.cell(tr, c.publishedAt ? when(c.publishedAt) : "Never", c.publishedAt || "");
      CS.cell(tr, (c.editedAt ? when(c.editedAt) : "") + (c.editedBy ? " by " + c.editedBy : ""), c.editedAt || "");
      CS.cell(tr, c.ownChapter ? "The trainee's own chapter" : "The training system");
      CS.cell(tr, c.id);
      tr.addEventListener("click", function () { choose(c.id); });
      tr.addEventListener("dblclick", function () { openCourse(c.id); });
      body.appendChild(tr);
    });
    var shown = g.bar.prune(body);
    g.refresh();
    g.bar.drawn({ shown: shown, total: rows().length, tbody: body });
  }
  function choose(id) {
    selected = id;
    $("coursesRows").querySelectorAll("tr").forEach(function (tr) { tr.classList.toggle("is-selected", tr.dataset.id === id); });
  }
  function loadList() {
    var loading = Promise.all([CS.api("/courses"), ensureGrid().bar.ready]).then(function (got) {
      list = got[0];
      $("coursesNoRole").hidden = true; $("coursesBody").hidden = false;
      drawList();
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("coursesView"), loading);
    return loading.catch(function (e) {
      if (e.status === 401) return CS.showLogin(e.message);
      if (e.status === 403) {
        $("coursesNoRole").textContent = e.message;
        $("coursesNoRole").hidden = false; $("coursesBody").hidden = true;
        return;
      }
      CS.message("The courses could not load", e.message);
    });
  }

  function askNew() {
    var m = CS.modal("New course", true);
    m.body.appendChild(el("p", null, "The course starts as a draft at revision 0.1, seen only by trainers and course approvers. Its id is its address on every chapter and never changes."));
    var row = el("div", "cs__frow"); m.body.appendChild(row);
    var id = CS.field(row, "Id", CS.input("", 30), "Lower case letters, digits and hyphens, such as mentor-basics.", true);
    var title = CS.field(row, "Title", CS.input("", 50), null, true);
    m.button("Create the course", "main", async function () {
      m.say("");
      if (!id.value.trim()) { m.say("Type the course's id first."); return; }
      if (!title.value.trim()) { m.say("Type the course's title first."); return; }
      try {
        var out = await CS.api("/courses", { method: "POST", body: { id: id.value.trim(), title: title.value.trim() } });
        m.close();
        openCourse(out.id);
      } catch (e) { failed(e, m); }
    });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  // --- one course: the editor ------------------------------------------------------------

  async function openCourse(id, noPush) {
    var loading = CS.api("/courses/" + enc(id));
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("coursesView"), loading);
    try { page = await loading; } catch (e) { return failed(e); }
    model = JSON.parse(JSON.stringify(page.model));
    checks = page.checks || [];
    dirty = false;
    selected = id;
    if (!noPush) history.pushState({}, "", location.pathname + "?view=courses&course=" + enc(id));
    drawEditor();
    show("edit");
    document.title = (model.details.title || id) + " · Courses · Central services";
  }

  function markDirty() { dirty = true; }

  function drawHead() {
    $("ceTitle").textContent = model.details.title || page.id;
    var st = $("ceStatus"); st.innerHTML = ""; st.appendChild(statusWord(page.status));
    var facts = [];
    facts.push(page.published ? "Published revision " + page.published.revision + ", " + when(page.published.at)
      + (page.published.by ? " by " + page.published.by : "") : "Never published");
    facts.push("Draft version " + page.version);
    $("ceFacts").textContent = facts.join(" · ");
    var notes = $("ceNotes"); notes.innerHTML = "";
    if (page.ownChapter) {
      notes.appendChild(el("p", "cs__note", "This course runs on the trainee's own chapter, not the training system. Publish it after the release that changes its screens."));
    }
    var rq = page.request;
    if (rq && rq.kind === "revision") {
      notes.appendChild(el("p", "cs__note cc__waiting",
        "Revision " + rq.revision + " is waiting for a Course approver" + (rq.askedBy ? ", asked by " + rq.askedBy : "")
        + (rq.askedAt ? " on " + when(rq.askedAt) : "") + ". Change: " + sentence(rq.change || "not written") + " It is not edited until it is decided or withdrawn."));
    } else if (rq && rq.kind === "retire") {
      notes.appendChild(el("p", "cs__note cc__waiting",
        "A retirement is waiting for a Course approver" + (rq.askedBy ? ", asked by " + rq.askedBy : "")
        + (rq.reason ? ". Reason: " + sentence(rq.reason) : ".")));
    }
    var returned = (page.events || []).filter(function (e) { return e.action === "Return to the trainer"; })[0];
    if (returned && page.status === "draft") {
      notes.appendChild(el("p", "cs__note", "Returned by " + returned.who + " on " + when(returned.at) + ": "
        + returned.summary.replace(/^Returned the draft of [^:]+: /, "")));
    }
  }

  function checksFor(where) { return checks.filter(function (c) { return c.where === where; }); }
  function addChecks(box, where) {
    box.dataset.where = where;
    checksFor(where).forEach(function (c) {
      box.appendChild(el("p", "cc__check" + (c.blocks ? "" : " cc__check--note"), c.text));
    });
  }

  /* Claude's notes (CE7): the latest review of the course, beside the box
   * each concerns. A note is advice: the trainer changes the text or not. */
  function reviewNotes(place) {
    var rv = page.review;
    return rv ? (rv.notes || []).filter(function (n) { return n.place === place; }) : [];
  }
  function addReview(parent, place) {
    var notes = reviewNotes(place);
    if (!notes.length) return;
    var wrap = el("div", "cc__review");
    wrap.appendChild(el("p", "cc__reviewhead", "Claude's " + (notes.length === 1 ? "note" : "notes")
      + (page.review.version !== page.version ? ", on draft version " + page.review.version : "")));
    notes.forEach(function (n) { wrap.appendChild(el("p", "cc__reviewnote", n.note)); });
    parent.appendChild(wrap);
  }

  /* A labelled box bound to obj[key]. `multi` makes a text area; `insert`
   * adds Insert ▾ (D5). */
  function box(parent, label, obj, key, opts) {
    opts = opts || {};
    var wrap = el("div", "cc__box" + (opts.wide ? " cc__box--wide" : ""));
    var head = el("div", "cc__boxhead");
    head.appendChild(el("span", "cs__flabel", label));
    if (opts.required) head.appendChild(el("small", "cs__req", " Required"));
    var control;
    if (opts.multi) {
      control = el("textarea", "cc__ta"); control.rows = opts.rows || 3;
    } else {
      control = el("input", "cc__in"); control.type = opts.type || "text";
      if (opts.size) control.size = opts.size;
    }
    control.value = obj[key] == null ? "" : obj[key];
    control.setAttribute("aria-label", label);
    control.addEventListener("input", function () {
      obj[key] = opts.type === "number" ? (parseInt(control.value, 10) || 0) : control.value;
      markDirty();
      if (opts.onInput) opts.onInput();
    });
    if (opts.insert) head.appendChild(insertMenu(control, obj, key));
    wrap.appendChild(head);
    wrap.appendChild(control);
    if (opts.help) wrap.appendChild(el("small", "cs__fhelp", opts.help));
    if (opts.where) addChecks(wrap, opts.where);
    parent.appendChild(wrap);
    return control;
  }

  // --- Insert ▾ (D5) -------------------------------------------------------------------------

  function insertAt(control, obj, key, text) {
    var start = control.selectionStart == null ? control.value.length : control.selectionStart;
    var end = control.selectionEnd == null ? start : control.selectionEnd;
    control.value = control.value.slice(0, start) + text + control.value.slice(end);
    obj[key] = control.value;
    markDirty();
    control.focus();
    control.selectionStart = control.selectionEnd = start + text.length;
  }
  function insertMenu(control, obj, key) {
    var wrapm = el("span", "cs__menuwrap cc__insert");
    var btn = el("button", "cbm-button cbm-button--secondary", "Insert ▾"); btn.type = "button";
    btn.setAttribute("aria-haspopup", "menu"); btn.setAttribute("aria-expanded", "false");
    var ul = el("ul", "cs__menu"); ul.setAttribute("role", "menu"); ul.hidden = true;
    wrapm.appendChild(btn); wrapm.appendChild(ul);
    CS.wireMenu(btn, ul, function () {
      var items = (page.choices.tokens || []).map(function (t) {
        return { label: t.label, run: function () { insertAt(control, obj, key, t.token); } };
      });
      items.push({ label: "A training sign-in", run: function () { askSignin(control, obj, key); } });
      return items;
    });
    return wrapm;
  }
  function askSignin(control, obj, key) {
    var m = CS.modal("Insert a training sign-in", true);
    m.body.appendChild(el("p", null, "Each chapter shows the sign-in its Training sign-ins setting holds for this role, with a copy button for the username and the password."));
    var list_ = el("div", "cs__moves"); m.body.appendChild(list_);
    var name = "cc-role-" + Math.random().toString(36).slice(2);
    (page.choices.roles || []).forEach(function (r, i) {
      var l = el("label", "cs__move"); var radio = el("input"); radio.type = "radio"; radio.name = name; radio.value = r;
      if (i === 0) radio.checked = true;
      l.appendChild(radio); l.appendChild(document.createTextNode(" " + r)); list_.appendChild(l);
    });
    var l = el("label", "cs__move"); var other = el("input"); other.type = "radio"; other.name = name; other.value = "";
    l.appendChild(other); l.appendChild(document.createTextNode(" A new role")); list_.appendChild(l);
    var row = el("div", "cs__frow"); m.body.appendChild(row);
    var fresh = CS.field(row, "The new role's name", CS.input("", 30),
      "A new role works only once every chapter's Training sign-ins setting gains it. Tell each chapter's administrator.");
    fresh.addEventListener("input", function () { other.checked = true; });
    m.button("Insert the sign-in", "main", function () {
      m.say("");
      var picked = m.body.querySelector("input[name='" + name + "']:checked");
      var role = picked && picked.value ? picked.value : fresh.value.trim();
      if (!role) { m.say("Choose a role, or type the new role's name."); return; }
      if (/[{}]/.test(role)) { m.say("A role's name cannot hold braces."); return; }
      m.close();
      insertAt(control, obj, key, "{{signin:" + role + "}}");
    });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  // --- the details (D4) ------------------------------------------------------------------

  function ticks(parent, label, values, chosen, where, help) {
    var wrap = el("div", "cc__box cc__box--ticks");
    wrap.appendChild(el("span", "cs__flabel", label));
    var grid_ = el("div", "cc__ticks");
    values.forEach(function (v) {
      var l = el("label", "cc__tick"); var cb = el("input"); cb.type = "checkbox";
      cb.checked = chosen.indexOf(v.key) >= 0;
      cb.addEventListener("change", function () {
        var at = chosen.indexOf(v.key);
        if (cb.checked && at < 0) chosen.push(v.key);
        if (!cb.checked && at >= 0) chosen.splice(at, 1);
        markDirty();
      });
      l.appendChild(cb); l.appendChild(document.createTextNode(" " + v.label)); grid_.appendChild(l);
    });
    // A value the course holds that the list does not offer stays visible.
    chosen.forEach(function (k) {
      if (values.some(function (v) { return v.key === k; })) return;
      var l = el("label", "cc__tick"); var cb = el("input"); cb.type = "checkbox"; cb.checked = true;
      cb.addEventListener("change", function () {
        var at = chosen.indexOf(k); if (!cb.checked && at >= 0) chosen.splice(at, 1); markDirty();
      });
      l.appendChild(cb); l.appendChild(document.createTextNode(" " + k + " (not offered)")); grid_.appendChild(l);
    });
    wrap.appendChild(grid_);
    if (help) wrap.appendChild(el("small", "cs__fhelp", help));
    addChecks(wrap, where);
    parent.appendChild(wrap);
  }

  function drawDetails(host) {
    var d = model.details, ch = page.choices;
    var panel = el("section", "cbm-panel cs__panel cc__panel");
    var head = el("div", "cbm-panel__head"); head.appendChild(el("h2", "cbm-panel__title", "Course details"));
    panel.appendChild(head);
    var body = el("div", "cc__panelbody");
    var row = el("div", "cc__row");
    var idBox = el("div", "cc__box"); idBox.appendChild(el("span", "cs__flabel", "Id"));
    idBox.appendChild(el("p", "cc__fixed", d.id || page.id)); row.appendChild(idBox);
    box(row, "Title", d, "title", { size: 60, required: true, where: "details.title", onInput: function () { $("ceTitle").textContent = d.title; } });
    box(row, "Minutes", d, "minutes", { type: "number", size: 5, required: true, where: "details.minutes" });
    var obWrap = el("div", "cc__box"); obWrap.appendChild(el("span", "cs__flabel", "Onboarding"));
    var sel = el("select", "cc__in");
    (ch.onboarding || []).forEach(function (o) {
      var opt = el("option", null, o.label); opt.value = o.key; if (o.key === (d.onboarding || "")) opt.selected = true; sel.appendChild(opt);
    });
    sel.addEventListener("change", function () { d.onboarding = sel.value; markDirty(); });
    obWrap.appendChild(sel);
    obWrap.appendChild(el("small", "cs__fhelp", "A change here waits for a Course approver."));
    addChecks(obWrap, "details.onboarding");
    row.appendChild(obWrap);
    body.appendChild(row);
    box(body, "Summary", d, "summary", { multi: true, rows: 2, required: true, wide: true, where: "details.summary",
      insert: true, help: "One or two sentences: what the course teaches, then who it is for." });
    var row2 = el("div", "cc__row cc__row--ticks");
    ticks(row2, "Applications", ch.applications || [], d.applications, "details.applications",
      "Every application whose work the course teaches. Whoever opens one of them may take the course.");
    ticks(row2, "Teams", (ch.teams || []).map(function (t) { return { key: t, label: t }; }), d.teams, "details.teams",
      "The jobs the course is for, never who may take it.");
    ticks(row2, "Guides", (ch.guides || []).map(function (g) { return { key: g, label: g }; }), d.guides, "details.guides",
      "What I need help reads beside the course.");
    body.appendChild(row2);
    addReview(body, "course");
    panel.appendChild(body);
    host.appendChild(panel);
  }

  // --- the body (CE3) --------------------------------------------------------------------

  function numbering() {
    var n = 0;
    return model.sections.map(function (s) { if (s.kind === "steps") { n += 1; return n; } return 0; });
  }
  function redraw() {
    var y = window.scrollY;
    drawEditor();
    window.scrollTo(0, y);
  }
  function cardButtons(parent, items) {
    var bar = el("div", "cc__cardbtns");
    items.forEach(function (it) {
      var b = el("button", "cbm-button cbm-button--secondary", it[0]); b.type = "button";
      b.addEventListener("click", it[1]); bar.appendChild(b);
    });
    parent.appendChild(bar);
    return bar;
  }
  function move(list_, i, by, what) {
    var j = i + by;
    if (j < 0 || j >= list_.length) {
      CS.message("Not moved", by < 0 ? "This " + what + " is already the first." : "This " + what + " is already the last.");
      return;
    }
    var x = list_[i]; list_[i] = list_[j]; list_[j] = x;
    markDirty(); redraw();
  }
  function askRemove(title, text, run) {
    var m = CS.modal(title, true);
    m.body.appendChild(el("p", null, text));
    m.button(title, "main", function () { m.close(); run(); markDirty(); redraw(); });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  function blankStep() {
    return { key: "", title: "", where: "", action: "", see: "", ifnot: "", why: "", copies: [], picture: null, other: "" };
  }

  function drawStep(host, sec, si, step, num) {
    var card = el("section", "cc__step");
    card.dataset.key = step.key || "";
    var head = el("div", "cc__stephead");
    head.appendChild(el("span", "cc__num", num));
    var titleWrap = el("div", "cc__grow"); head.appendChild(titleWrap);
    box(titleWrap, "Step title", step, "title", { size: 60, where: "step." + step.key + ".title", insert: true });
    cardButtons(head, [
      ["Move up", function () { move(sec.steps, si, -1, "step"); }],
      ["Move down", function () { move(sec.steps, si, 1, "step"); }],
      ["Remove step", function () {
        askRemove("Remove step", "Remove step " + num + (step.title ? ", " + step.title : "") + "? Its text is lost from the draft. The published revision keeps it until you publish.",
          function () { sec.steps.splice(si, 1); });
      }]]);
    card.appendChild(head);
    addReview(card, "step:" + (step.key || ""));
    var grid_ = el("div", "cc__fields");
    FIELDS.forEach(function (f) {
      box(grid_, f[1], step, f[0], { multi: true, rows: f[0] === "action" || f[0] === "see" ? 3 : 2,
        where: "step." + step.key + "." + f[0], insert: true });
    });
    card.appendChild(grid_);
    // Copy boxes: one entry each.
    var copies = el("div", "cc__copies");
    copies.appendChild(el("h4", "cc__sub", "Copy boxes"));
    step.copies.forEach(function (c, ci) {
      var row = el("div", "cc__copy");
      if (c.note) box(row, "Text before this box", c, "note", { multi: true, rows: 2, wide: true, insert: true });
      box(row, "What the box is for (optional)", c, "label", { size: 50, insert: true });
      box(row, "The entry to copy", c, "text", { multi: true, rows: 2, wide: true, insert: true,
        where: "copy." + step.key + "." + ci + ".text" });
      cardButtons(row, [["Remove copy box", function () {
        askRemove("Remove copy box", "Remove this copy box and its entry from the step?", function () { step.copies.splice(ci, 1); });
      }]]);
      copies.appendChild(row);
    });
    cardButtons(copies, [["Add a copy box", function () { step.copies.push({ label: "", text: "", note: "" }); markDirty(); redraw(); }]]);
    card.appendChild(copies);
    drawPicture(card, step);
    if (step.other) {
      box(card, "Other text in this step", step, "other", { multi: true, rows: 3, wide: true, insert: true,
        where: "step." + step.key + ".other", help: "Shown in the step as written. Empty it to remove it." });
    }
    host.appendChild(card);
  }

  function drawPicture(card, step) {
    var wrap = el("div", "cc__picture");
    wrap.appendChild(el("h4", "cc__sub", "Picture, under You should see"));
    var where = "picture." + step.key;
    if (step.picture) {
      var dig = (model.pictures || {})[step.picture.name];
      var row = el("div", "cc__picrow");
      if (dig) {
        var img = el("img", "cc__thumb"); img.src = "/central/api/courses/pictures/" + enc(dig);
        img.alt = step.picture.alt || ""; row.appendChild(img);
      } else {
        row.appendChild(el("p", "cs__muted", "The file " + step.picture.name + " is named, but not yet held here."));
      }
      var col = el("div", "cc__grow");
      box(col, "Description", step.picture, "alt", { size: 70, required: true,
        help: "What the picture shows, for a screen reader and for help. Take every screenshot on the training system." });
      cardButtons(col, [
        ["Replace picture", function () { pickPicture(step); }],
        ["Remove picture", function () {
          askRemove("Remove picture", "Remove the picture from this step?", function () { step.picture = null; });
        }]]);
      row.appendChild(col);
      wrap.appendChild(row);
    } else {
      cardButtons(wrap, [["Add a picture", function () { pickPicture(step); }]]);
    }
    addChecks(wrap, where);
    card.appendChild(wrap);
  }

  function pickPicture(step) {
    var input = el("input"); input.type = "file"; input.accept = "image/png,image/jpeg";
    input.addEventListener("change", function () {
      var file = input.files && input.files[0];
      if (!file) return;
      if (file.size > 2 * 1024 * 1024) {
        CS.message("Picture too large", "The picture is " + (file.size / 1048576).toFixed(1) + " MB; a picture is at most 2 MB. Save the screenshot smaller and choose it again.");
        return;
      }
      var reader = new FileReader();
      reader.onload = async function () {
        try {
          var out = await CS.api("/courses/" + enc(page.id) + "/pictures", { method: "POST",
            body: { name: file.name, data: reader.result } });
          model.pictures = model.pictures || {};
          model.pictures[out.name] = out.digest;
          step.picture = { name: out.name, alt: (step.picture && step.picture.alt) || "" };
          markDirty(); redraw();
        } catch (e) { failed(e); }
      };
      reader.readAsDataURL(file);
    });
    input.click();
  }

  function drawSection(host, sec, i, num) {
    var panel = el("section", "cbm-panel cs__panel cc__panel cc__section");
    var head = el("div", "cbm-panel__head cc__sechead");
    head.appendChild(el("h2", "cbm-panel__title", sec.kind === "steps" ? "Section " + num : "Text section"));
    cardButtons(head, [
      ["Move up", function () { move(model.sections, i, -1, "section"); }],
      ["Move down", function () { move(model.sections, i, 1, "section"); }],
      ["Remove section", function () {
        askRemove("Remove section", "Remove the section" + (sec.title ? " " + sec.title : "")
          + (sec.kind === "steps" ? " and its " + sec.steps.length + " steps" : "") + "? Its text is lost from the draft.",
          function () { model.sections.splice(i, 1); });
      }]]);
    panel.appendChild(head);
    var body = el("div", "cc__panelbody");
    addReview(body, "section:" + i);
    box(body, "Section title", sec, "title", { size: 60, where: "section." + i + ".title", insert: true,
      help: sec.kind === "text" ? "Before you start, and For the trainer (folded away on the trainee's page), are the usual ones." : null });
    box(body, sec.kind === "steps" ? "Text before the steps" : "Text", sec, "text",
      { multi: true, rows: sec.kind === "steps" ? 2 : 6, wide: true, insert: true, where: "section." + i + ".text",
        help: "Plain text. **Bold**, *italic* and `code` are kept; a line starting with - is a list item." });
    if (sec.kind === "steps") {
      sec.steps.forEach(function (st, si) { drawStep(body, sec, si, st, num + "." + (si + 1)); });
      cardButtons(body, [["Add a step", function () { sec.steps.push(blankStep()); markDirty(); redraw(); }]]);
      var cp = sec.checkpoint || { text: "", key: "" };
      var cpBox = box(body, "Checkpoint, ending the section", cp, "text", { multi: true, rows: 2, wide: true, insert: true,
        where: "checkpoint." + i,
        help: "What the trainee types to show the section worked, such as: type the reference shown. Leave it empty for no checkpoint." });
      cpBox.addEventListener("input", function () { sec.checkpoint = cp.text.trim() ? cp : null; });
      if (cp.key) addReview(body, "checkpoint:" + cp.key);
    }
    panel.appendChild(body);
    host.appendChild(panel);
  }

  function drawEditor() {
    drawHead();
    var host = $("ceBody"); host.innerHTML = "";
    var top = el("div", "cc__checksline");
    var blocking = checks.filter(function (c) { return c.blocks; }).length;
    var notes = checks.length - blocking;
    if (blocking || notes) {
      top.appendChild(el("p", "cs__note", (blocking ? blocking + (blocking === 1 ? " thing needs" : " things need") + " attention before this draft can be published. " : "")
        + (notes ? notes + (notes === 1 ? " note" : " notes") + " to read. " : "") + "Each is shown beside its box."));
      host.appendChild(top);
    }
    if (page.review) {
      var rv = page.review;
      host.appendChild(el("p", "cs__note cc__reviewline", "Claude reviewed draft version " + rv.version
        + (rv.at ? " on " + when(rv.at) : "") + (rv.by ? " for " + rv.by : "") + ". "
        + (rv.summary ? sentence(rv.summary) + " " : "")
        + (rv.notes.length ? rv.notes.length + (rv.notes.length === 1 ? " note is" : " notes are") + " shown beside the boxes they concern."
          : "Claude had no notes.")
        + (rv.version !== page.version ? " The draft has been saved since, so a note may no longer apply." : "")));
    }
    drawDetails(host);
    var intro = el("section", "cbm-panel cs__panel cc__panel");
    var ih = el("div", "cbm-panel__head"); ih.appendChild(el("h2", "cbm-panel__title", "Introduction")); intro.appendChild(ih);
    var ib = el("div", "cc__panelbody");
    addReview(ib, "intro");
    box(ib, "Introduction", model, "intro", { multi: true, rows: 4, wide: true, insert: true, where: "intro" });
    intro.appendChild(ib);
    host.appendChild(intro);
    var nums = numbering();
    model.sections.forEach(function (sec, i) { drawSection(host, sec, i, nums[i]); });
    if (checksFor("sections").length) { var w = el("div"); addChecks(w, "sections"); host.appendChild(w); }
    cardButtons(host, [
      ["Add a section of steps", function () {
        model.sections.push({ kind: "steps", title: "", text: "", steps: [blankStep()], checkpoint: null }); markDirty(); redraw();
      }],
      ["Add a text section", function () { model.sections.push({ kind: "text", title: "", text: "" }); markDirty(); redraw(); }]]);
  }

  // --- saving, preview, publishing --------------------------------------------------------

  async function save(btn) {
    var done = btn && window.CBMBusy ? CBMBusy.start(btn) : function () {};
    try {
      var out = await CS.api("/courses/" + enc(page.id) + "/draft", { method: "PUT",
        body: { basedOn: page.version, model: model } });
      page.version = out.version;
      page.status = page.status === "published" ? "draft" : page.status;
      page.ownChapter = out.ownChapter;
      model = out.model; checks = out.checks || []; dirty = false;
      redraw();
      if (btn) { var was = btn.textContent; btn.textContent = "Saved ✓"; setTimeout(function () { btn.textContent = was; }, 2000); }
      return true;
    } catch (e) {
      if (e.status === 401) { CS.showLogin(e.message); return false; }
      CS.message("The draft was not saved", e.message);
      return false;
    } finally { done(); }
  }

  /* An action that works on the saved draft: with changes not yet saved, the
   * pop-up offers to save them first. */
  function savedFirst(title, run) {
    if (!dirty) return run();
    var m = CS.modal(title, true);
    m.body.appendChild(el("p", null, "You have changes that are not saved. " + title + " uses the saved draft. Save your changes first?"));
    m.button("Save and continue", "main", async function () { m.close(); if (await save()) run(); });
    if (title === "Preview") m.button("Use the saved draft", "other", function () { m.close(); run(); });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  function preview(query, label) {
    var m = CS.modal(label || "Preview");
    var frame = el("iframe", "cc__frame");
    frame.title = "The course as a member sees it";
    frame.src = "/central/api/courses/" + enc(page.id) + "/preview" + (query || "?version=" + page.version);
    m.body.appendChild(frame);
    m.button("Close", "close", m.close);
    m.show();
  }

  function askPublish() {
    var m = CS.modal("Publish", true);
    var pub = page.published ? page.published.revision : "";
    m.body.appendChild(el("p", null, pub ? "The published revision is " + pub + "." : "The course has never been published."));
    var kinds = el("div", "cs__moves"); m.body.appendChild(kinds);
    var name = "cc-kind";
    function next(kind) {
      if (!pub) return kind === "significant" ? "1.0" : "0.1";
      var p = pub.split(".");
      return kind === "significant" ? (parseInt(p[0], 10) + 1) + ".0" : p[0] + "." + (parseInt(p[1], 10) + 1);
    }
    [["minor", "Minor: a correction or a clearer word. It goes live at once, and nobody is asked to take the course again."],
     ["significant", "Significant: trainees should take the course again, or it reaches 1.0. A Course approver approves it first."]]
      .forEach(function (k, i) {
        var l = el("label", "cs__move"); var r = el("input"); r.type = "radio"; r.name = name; r.value = k[0];
        if (i === 0) r.checked = true;
        l.appendChild(r); l.appendChild(document.createTextNode(" " + k[1] + " It becomes revision " + next(k[0]) + "."));
        kinds.appendChild(l);
        // The server sends any change of the onboarding choice to approval,
        // even as Minor (workflow.publish: onboarding_changed). The page holds
        // no published onboarding choice to compare, so the warning is general.
        if (k[0] === "minor") kinds.appendChild(el("p", "cs__note",
          "A change of the Onboarding choice since the published revision, or a first publish of an onboarding course, sends even a minor revision to Waiting for approval."));
      });
    var row = el("div", "cs__frow"); m.body.appendChild(row);
    var ta = el("textarea", "cs__ta"); ta.rows = 3;
    CS.field(row, "The change, for the trainee", ta, "A returning reminder shows this. Say what changed in the trainee's words.", true);
    async function go(confirmed) {
      m.say("");
      var kind = m.body.querySelector("input[name='" + name + "']:checked").value;
      if (!ta.value.trim()) { m.say("Write the change for the trainee first."); return; }
      try {
        var out = await CS.api("/courses/" + enc(page.id) + "/publish", { method: "POST",
          body: { version: page.version, kind: kind, change: ta.value, confirmed: !!confirmed } });
        m.close();
        CS.message(out.result === "waiting" ? "Waiting for approval" : "Published", out.words);
        await openCourse(page.id, true);
      } catch (e) {
        if (e.status === 409 && e.body && e.body.warning) return warn(e);
        if (e.status === 400 && e.body && e.body.checks) {
          checks = e.body.checks; redraw();
        }
        failed(e, m);
      }
    }
    function warn(e) {
      var w = e.body.warning;
      var parts = [];
      if (w.added.length) parts.push("Added: " + w.added.join("; ") + ".");
      if (w.removed.length) parts.push("Removed: " + w.removed.join("; ") + ".");
      // One pop-up at a time (UI-18): the warning takes the foot's place.
      m.say(e.message + " " + parts.join(" "));
      m.foot.innerHTML = "";
      m.button("Publish anyway", "main", function () { go(true); });
      m.button("Cancel", "close", m.close);
    }
    m.button("Publish", "main", function () { go(false); });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  function askRetire() {
    var m = CS.modal("Ask to retire the course", true);
    m.body.appendChild(el("p", null, "A Course approver decides. A retired course leaves every chapter's Training center; completions already recorded stay. Nothing is deleted."));
    var row = el("div", "cs__frow"); m.body.appendChild(row);
    var ta = el("textarea", "cs__ta"); ta.rows = 3;
    CS.field(row, "Why the course should be retired", ta, null, true);
    m.button("Ask to retire", "main", async function () {
      m.say("");
      if (!ta.value.trim()) { m.say("Write why the course should be retired first."); return; }
      try {
        await CS.api("/courses/" + enc(page.id) + "/retire", { method: "POST", body: { reason: ta.value } });
        m.close(); await openCourse(page.id, true);
      } catch (e) { failed(e, m); }
    });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  function askWithdraw() {
    CS.confirm("Withdraw the request", "Withdraw the request for approval? The draft opens for editing again, and nothing is published.",
      "Withdraw the request", async function (m) {
        await CS.api("/courses/" + enc(page.id) + "/withdraw", { method: "POST" });
        m.close(); await openCourse(page.id, true);
      });
  }

  /* Review this draft (CE7, D11): one call per press. The server says why
   * when it cannot run (no key, the budget at 0 or spent), in the pop-up's foot. */
  function askReview() {
    var m = CS.modal("Review this draft", true);
    m.body.appendChild(el("p", null, "Claude reads the saved draft, version " + page.version
      + ", with the writing standard and the course's guides, and writes notes beside the steps it would change. "
      + "The notes are advice: you decide what to change. A review takes up to a minute and a half, and its cost counts against this month's budget."));
    m.button("Review the draft", "main", async function () {
      m.say("");
      try {
        var out = await CS.api("/courses/" + enc(page.id) + "/review", { method: "POST", body: { version: page.version } });
        if (!out.reviewed) { m.say(out.words); return; }
        page.review = out.review;
        m.close();
        redraw();
        var n = out.review.notes.length;
        CS.message("Review done", n ? n + (n === 1 ? " note is" : " notes are") + " shown beside the boxes they concern. "
          + "The summary is at the top of the course." : "Claude had no notes on this draft.");
      } catch (e) { failed(e, m); }
    });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  function showRevisions() {
    var m = CS.modal("Revisions");
    if (!page.revisions.length) m.body.appendChild(el("p", null, "No revision has been published yet."));
    var ul = el("ul", "cs__revlist"); m.body.appendChild(ul);
    page.revisions.forEach(function (r) {
      var li = el("li");
      li.appendChild(el("div", "cs__name", "Revision " + r.revision + " · " + (r.kind === "import" ? "copied in from the repository" : r.kind)));
      li.appendChild(el("div", "cs__revline", when(r.at) + (r.by ? " by " + r.by : "") + (r.approvedBy ? ", approved by " + r.approvedBy : "")));
      if (r.change) li.appendChild(el("div", null, r.change));
      var b = el("button", "cbm-button cbm-button--secondary", "Preview revision " + r.revision); b.type = "button";
      b.addEventListener("click", function () { m.close(); preview("?revision=" + enc(r.revision), "Preview of revision " + r.revision); });
      li.appendChild(b);
      ul.appendChild(li);
    });
    m.button("Close", "close", m.close);
    m.show();
  }

  function courseItems() {
    return [
      { label: "Review this draft", run: function () { savedFirst("Review this draft", askReview); } },
      { label: "Review for approval", run: function () { openApproval(); } },
      { label: "Withdraw the request", run: askWithdraw },
      { label: "Ask to retire the course", run: askRetire },
      { label: "Revisions", run: showRevisions },
      { label: "Reload the course", run: function () {
        if (!dirty) return openCourse(page.id, true);
        CS.confirm("Reload the course", "Discard your changes and reload the course as it was last saved?", "Discard and reload",
          async function (m) { m.close(); await openCourse(page.id, true); });
      } },
    ];
  }

  function back() {
    function go() {
      history.pushState({}, "", location.pathname + "?view=courses");
      show("list"); document.title = "Courses · Central services";
      loadList();
    }
    if (!dirty) return go();
    var m = CS.modal("Discard your changes?", true);
    m.body.appendChild(el("p", null, "You have changes that are not saved. Leave the course and lose them?"));
    m.button("Discard and leave", "main", function () { m.close(); dirty = false; go(); });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  // --- the approval screen (D2) ------------------------------------------------------------

  async function openApproval() {
    if (dirty) {
      CS.message("Save first", "Save or discard your changes before reviewing the course for approval.");
      return;
    }
    var rq = page.request;
    if (!rq) {
      CS.message("Nothing is waiting", "Nothing of this course is waiting for a Course approver. A trainer asks for approval from Publish.");
      return;
    }
    var host = $("caBody"); host.innerHTML = "";
    $("caTitle").textContent = (model.details.title || page.id) + (rq.kind === "retire" ? ": retirement" : ": revision " + rq.revision);
    $("caApproveBtn").textContent = rq.kind === "retire" ? "Approve the retirement" : "Approve and publish";
    $("caReturnBtn").textContent = rq.kind === "retire" ? "Keep the course" : "Return to the trainer";
    var facts = el("dl", "cs__facts cc__facts");
    function fact(k, v) { facts.appendChild(el("dt", null, k)); facts.appendChild(el("dd", null, v || "Not recorded")); }
    if (rq.kind === "retire") {
      fact("Asked by", rq.askedBy); fact("Asked on", when(rq.askedAt)); fact("Reason", rq.reason);
    } else {
      fact("Revision", rq.revision + (rq.significant ? ", significant: trainees are asked to take the course again" : ", minor"));
      fact("Asked by", rq.askedBy); fact("Asked on", when(rq.askedAt)); fact("Change", rq.change);
      fact("Reviewed by Claude", rq.reviewed && rq.review
        ? "Yes, draft version " + rq.review.version + (rq.review.at ? " on " + when(rq.review.at) : "")
          + ", " + rq.review.notes.length + (rq.review.notes.length === 1 ? " note" : " notes")
        : "No: this version has not been reviewed.");
    }
    var panel = el("section", "cbm-panel cs__panel cc__panel");
    var ph = el("div", "cbm-panel__head"); ph.appendChild(el("h2", "cbm-panel__title", "The request")); panel.appendChild(ph);
    panel.appendChild(facts); host.appendChild(panel);
    if (rq.kind !== "retire" && rq.reviewed && rq.review) drawReviewed(host, rq.review);
    show("approval");
    history.pushState({}, "", location.pathname + "?view=courses&course=" + enc(page.id) + "&approval=1");
    if (rq.kind === "retire") return;
    var loading = CS.api("/courses/" + enc(page.id) + "/changes");
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("courseApproval"), loading);
    try { drawChanges(host, await loading); } catch (e) { failed(e); }
  }

  /* The approval screen's copy of the review that covers the version
   * waiting: its summary, then each note under the place it concerns. */
  function drawReviewed(host, rv) {
    var panel = el("section", "cbm-panel cs__panel cc__panel");
    var ph = el("div", "cbm-panel__head"); ph.appendChild(el("h2", "cbm-panel__title", "Claude's notes")); panel.appendChild(ph);
    var body = el("div", "cc__panelbody");
    if (rv.summary) body.appendChild(el("p", null, rv.summary));
    if (!rv.notes.length) body.appendChild(el("p", null, "Claude had no notes."));
    var ul = el("ul", "cc__difflist");
    rv.notes.forEach(function (n) {
      var li = el("li"); li.appendChild(el("strong", null, (n.label || n.place) + ": ")); li.appendChild(document.createTextNode(n.note));
      ul.appendChild(li);
    });
    if (rv.notes.length) body.appendChild(ul);
    panel.appendChild(body); host.appendChild(panel);
  }

  function drawChanges(host, d) {
    var panel = el("section", "cbm-panel cs__panel cc__panel");
    var ph = el("div", "cbm-panel__head");
    ph.appendChild(el("h2", "cbm-panel__title", "What changed since " + (d.from ? "revision " + d.from : "nothing was published")));
    panel.appendChild(ph);
    var body = el("div", "cc__panelbody");
    if (d.added.length || d.removed.length) {
      body.appendChild(el("p", "cs__note cc__waiting", (d.added.length ? d.added.length + " step" + (d.added.length === 1 ? "" : "s") + " added. " : "")
        + (d.removed.length ? d.removed.length + " step" + (d.removed.length === 1 ? "" : "s") + " removed." : "")));
    }
    var ch = d.changes;
    if (ch.details.length) {
      body.appendChild(el("h3", "cc__sub", "Course details"));
      var ul = el("ul", "cc__difflist");
      ch.details.forEach(function (f) {
        function words(v) { return Array.isArray(v) ? (v.length ? v.join(", ") : "none") : (v == null || v === "" ? "none" : String(v)); }
        ul.appendChild(el("li", null, f.field + ": " + words(f.from) + " → " + words(f.to)));
      });
      body.appendChild(ul);
    }
    if (!ch.sections.length && !ch.details.length) body.appendChild(el("p", null, "Nothing in the course's text changed."));
    ch.sections.forEach(function (s) {
      body.appendChild(el("h3", "cc__sub", s.title));
      s.items.forEach(function (it) {
        var block = el("div", "cc__diff");
        block.appendChild(el("p", "cc__diffhead", it.label + ": " + ({ added: "added", removed: "removed", changed: "changed", moved: "renumbered" }[it.status] || it.status)));
        var pre = el("div", "cc__difflines");
        it.lines.forEach(function (l) {
          if (it.status === "changed" && l.op === " " && !l.text) return;
          var line = el("div", "cc__dl cc__dl--" + (l.op === "+" ? "add" : l.op === "-" ? "del" : "same"),
            (l.op === "+" ? "+ " : l.op === "-" ? "− " : "  ") + l.text);
          pre.appendChild(line);
        });
        block.appendChild(pre);
        body.appendChild(block);
      });
    });
    panel.appendChild(body);
    host.appendChild(panel);
  }

  function askApprove() {
    var rq = page.request;
    if (!rq) { CS.message("Nothing is waiting", "Nothing of this course is waiting for a Course approver."); return; }
    var retire = rq.kind === "retire";
    CS.confirm(retire ? "Approve the retirement" : "Approve and publish",
      retire ? "Retire this course? It leaves every chapter's Training center after their next check-in. Nothing is deleted."
        : "Publish revision " + rq.revision + "? Every chapter shows it after its next check-in" + (rq.significant ? ", and trainees who completed the course are asked to take it again." : "."),
      retire ? "Retire the course" : "Approve and publish", async function (m) {
        var out = await CS.api("/courses/" + enc(page.id) + "/approve", { method: "POST", body: { version: page.version } });
        m.close();
        CS.message(retire ? "Retired" : "Published", out.words);
        await openCourse(page.id, true);
      });
  }
  function askReturn() {
    var rq = page.request;
    if (!rq) { CS.message("Nothing is waiting", "Nothing of this course is waiting for a Course approver."); return; }
    var m = CS.modal(rq.kind === "retire" ? "Keep the course" : "Return to the trainer", true);
    m.body.appendChild(el("p", null, rq.kind === "retire" ? "The course stays published. The trainer who asked is told why."
      : "The draft opens for editing again, and nothing is published. The trainer sees your reason on the course."));
    var row = el("div", "cs__frow"); m.body.appendChild(row);
    var ta = el("textarea", "cs__ta"); ta.rows = 3;
    CS.field(row, "Reason", ta, null, true);
    m.button(rq.kind === "retire" ? "Keep the course" : "Return to the trainer", "main", async function () {
      m.say("");
      if (!ta.value.trim()) { m.say("Write the reason first."); return; }
      try {
        await CS.api("/courses/" + enc(page.id) + "/return", { method: "POST", body: { reason: ta.value } });
        m.close(); await openCourse(page.id, true);
      } catch (e) { failed(e, m); }
    });
    m.button("Cancel", "close", m.close);
    m.show();
  }

  // --- wiring ------------------------------------------------------------------------------

  var wired = false;
  function wire() {
    if (wired) return;
    wired = true;
    $("newCourseBtn").addEventListener("click", askNew);
    $("openCourseBtn").addEventListener("click", function () {
      if (!selected || !find(selected)) { CS.message("Choose a course", "Choose a course in the list first: click its row."); return; }
      openCourse(selected);
    });
    $("ceBackBtn").addEventListener("click", back);
    $("ceSaveBtn").addEventListener("click", function (ev) { save(ev.currentTarget); });
    $("cePreviewBtn").addEventListener("click", function () { savedFirst("Preview", function () { preview(); }); });
    $("cePublishBtn").addEventListener("click", function () { savedFirst("Publish", askPublish); });
    CS.wireMenu($("ceMenuBtn"), $("ceMenu"), courseItems);
    $("caBackBtn").addEventListener("click", function () { openCourse(page.id); });
    $("caApproveBtn").addEventListener("click", askApprove);
    $("caReturnBtn").addEventListener("click", askReturn);
    $("caPreviewBtn").addEventListener("click", function () { preview("?version=" + page.version, "Preview of the version waiting"); });
  }

  /* Called by app.js's showView("courses"). */
  function showTab(noPush) {
    wire();
    var q = new URLSearchParams(location.search);
    if (!noPush && q.get("view") !== "courses") history.pushState({}, "", location.pathname + "?view=courses");
    document.title = "Courses · Central services";
    if (q.get("course")) {
      return openCourse(q.get("course"), true).then(function () { if (q.get("approval") && page) openApproval(); });
    }
    show("list");
    return loadList();
  }
  function refresh() {
    if (view === "list") loadList();
  }

  CS.courses = { show: showTab, refresh: refresh, busy: function () { return view !== "list"; } };
})();
