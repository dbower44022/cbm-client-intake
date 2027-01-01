/* The email template editor (prds/email-template-editor-plan.md, phase 1).
 *
 * A grid of the CRM's email templates under the shared toolbar and filter
 * panel (UI-31: Template set and Category; further rows load on scroll), then
 * one template's page: name, subject, category, body in CBMRichText with
 * pictures refused, attachments, Preview, Save, and Other actions ▾ with
 * Delete. Every call runs as the signed-in member, so the CRM's grants decide
 * what may change; every refusal comes back in words and is shown as it is.
 *
 * ?set=events (Event Administration's door) lists the event templates
 * only. A template a feature finds by its name cannot be renamed or deleted:
 * its name is read-only with the reason beside it, and Delete explains on
 * click why it cannot. Buttons are never disabled and never hidden.
 *
 * While templates are reviewed before release (TEMPLATE_REVIEW), Save makes a
 * draft and the page gains the review's actions: see "drafts and their
 * review" and "the Discussion" below. Off, nothing of it shows and a save goes to the CRM.
 *
 * The central system's Email templates tab is this same page over the shared
 * templates (task 4). It loads this script with no page of its own and calls
 *   CBMTemplateEditor.open({ … });  // what differs, in HOST below
 * central/frontend/templates.js puts the page's markup in the tab, each id
 * with HOST.prefix in front, because the central page has ids of its own. */
(function () {
  "use strict";

  var HOST = {
    api: "/email-templates/api",
    page: "/shared/template-editor.html",   // the address the page keeps itself at
    prefix: "",                             // before each of the page's ids
    shared: false,                          // the templates every chapter receives
    signedOut: function () { location.href = "/?next=" + encodeURIComponent(HOST.page + location.search); },
    message: null,                          // function (text): the page cannot be shown, and why
  };
  var PAGE = 100;      // templates a read; never above the CRM's 200
  var params = new URLSearchParams(location.search);
  var state = {
    orderBy: "name", order: "asc", data: null, cats: null,
    rows: [], total: 0, allTotal: null,
    tpl: null,        // the template open, as last read or saved
    isNew: false,
    editor: null,     // the CBMRichText host
    baseBody: "",     // the body as the editor first held it
    review: false,    // templates are reviewed before release (TEMPLATE_REVIEW)
    page: null,       // while they are: the server's whole answer for the page
    talk: null,       // the Discussion beside a draft (discussion.js)
    fromCentral: false,   // shared templates arrive here (TEMPLATES_FROM_CENTRAL)
    local: false,     // the member chose to make a local version of this one
  };
  var grid = null;
  var loadSeq = 0;        // a later read replaces an earlier one
  var scroller = null;    // further templates as the member scrolls (UI-22)
  var current = null;     // the pop-up last opened: one <dialog> serves them all

  function $(id) { return document.getElementById(HOST.prefix + id); }
  function each(what, fn) {               // in the page's two views
    [$("listView"), $("editView")].forEach(function (v) { Array.prototype.forEach.call(v.querySelectorAll(what), fn); });
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  async function api(method, path, body) {
    var opts = { method: method, credentials: "same-origin", headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    var resp = await fetch(HOST.api + path, opts);
    var data = null;
    try { data = await resp.json(); } catch (e) { /* not JSON */ }
    if (!resp.ok) {
      var detail = data && data.detail;
      var err = new Error((typeof detail === "string" && detail) || (detail && detail.message) ||
                          ("The request failed (" + resp.status + ")."));
      err.status = resp.status;
      err.detail = detail;
      throw err;
    }
    return data;
  }

  function showLogin() { HOST.signedOut(); }
  function showMessage(text) {
    if (HOST.message) { HOST.message(text); return; }
    $("listView").hidden = true; $("editView").hidden = true;
    $("msgText").textContent = text; $("msgView").hidden = false;
  }
  function hideMessage() { if (HOST.message) HOST.message(""); else $("msgView").hidden = true; }
  function failed(err) {
    if (err.status === 401) { showLogin(); return; }
    showMessage(err.message);
  }

  function when(stamp) {
    if (!stamp) return "—";
    var s = String(stamp);
    var d = new Date(s.replace(" ", "T") + (/Z|[+-]\d\d:?\d\d$/.test(s) ? "" : "Z"));
    return isNaN(d) ? s : d.toLocaleString(undefined, { month: "short", day: "numeric", year: "numeric",
                                                         hour: "numeric", minute: "2-digit" });
  }

  // --- pop-ups (never the browser's confirm or alert) -----------------------------------

  function modal(title) {
    var dlg = $("dlg");
    dlg.classList.remove("te__dlg--wide");
    $("dlgTitle").textContent = title;
    var body = $("dlgBody"), foot = $("dlgFoot"), msg = $("dlgMsg");
    body.innerHTML = ""; foot.innerHTML = ""; msg.innerHTML = ""; msg.hidden = true;
    var m = {
      dlg: dlg, body: body, foot: foot,
      p: function (text, cls) { var p = el("p", cls || null, text); body.appendChild(p); return p; },
      list: function (lines) {
        var ul = el("ul", "te__dlg-list");
        lines.forEach(function (t) { ul.appendChild(el("li", null, t)); });
        body.appendChild(ul); return ul;
      },
      say: function (text, isError) {
        msg.innerHTML = "";
        if (!text) { msg.hidden = true; return; }
        String(text).split("\n").forEach(function (line) {
          msg.appendChild(el("p", isError ? "form-error" : null, line));
        });
        msg.hidden = false;
      },
      button: function (label, primary, fn) {
        var b = el("button", "cbm-button" + (primary ? "" : " cbm-button--secondary"), label);
        b.type = "button"; b.addEventListener("click", fn); foot.appendChild(b); return b;
      },
      close: function () { if (dlg.open) dlg.close(); },
    };
    current = m;
    return m;
  }

  function notice(title, lines) {
    var m = modal(title);
    (Array.isArray(lines) ? lines : String(lines).split("\n")).forEach(function (t) { m.p(t); });
    m.button("Close", true, m.close);
    if (!m.dlg.open) m.dlg.showModal();
  }

  // --- the list -------------------------------------------------------------------------

  // --- the list's toolbar and filters (UI-31; prds/grid-standard-plan.md) ---------------
  // The toolbar, the one filter panel, the label, the count, the search and
  // nothing-found are the shared ones (/shared/gridbar.js). This page
  // declares two filters and writes no control of its own. The CRM filters,
  // searches, sorts and counts.
  //
  // Template set is a filter, not a mode: the event emails are the same
  // templates in the same columns, fewer of them. A page opened from Event
  // Administration (?set=events) starts on them: that is its starting view,
  // so Clear returns there and Show everything lifts it (ruling GS5).
  //
  // Template set has one choice, so it stays at one value (#139: a single
  // tick box could never filter). Category takes several values while the
  // setting FILTER_SEVERAL is on: the templates in any ticked category, "Not
  // set" among them, each sent as a repeated name (grid.bar.query).
  var TEMPLATE_FILTERS = [
    { key: "set", label: "Template set", kind: "one", param: "set", why: "one-choice",
      options: [{ value: "events", label: "Event emails" }],
      start: params.get("set") === "events" ? "events" : undefined },
    { key: "category", label: "Category", kind: "several", was: "one", param: "category",
      when: function () { return !state.data || !state.data.has || state.data.has.category !== false; } },
  ];
  function query(offset) {
    var qs = grid.bar.query();
    if (grid.bar.view().search) qs.set("q", grid.bar.view().search);
    qs.set("offset", String(offset));
    qs.set("limit", String(PAGE));
    qs.set("orderBy", state.orderBy);
    qs.set("order", state.order);
    return "/templates?" + qs.toString();
  }

  // The order the server is asked for is the grid's own first sort key, so the
  // heading and the rows always agree.
  function useSort(keys) {
    var k = (keys && keys[0]) || { col: "name", dir: "asc" };
    state.orderBy = k.col === "modifiedAt" || k.col === "subject" ? k.col : "name";
    state.order = k.dir === "desc" ? "desc" : "asc";
  }

  function templateRow(t) {
    var tr = el("tr", "te__row");
    tr.tabIndex = 0;
    var name = el("td");
    name.appendChild(el("span", "te__link", t.name));
    if (t.protected) {
      var pill = el("span", "cbm-pill cbm-tone--navy te__pill", "Found by name");
      pill.title = t.protectedReason;
      name.appendChild(pill);
    }
    tr.appendChild(name);
    tr.appendChild(el("td", null, t.subject || "—"));
    tr.appendChild(el("td", null, t.categoryName || "—"));
    if (state.fromCentral) {
      var sh = el("td"), s = t.shared;
      if (!s) sh.textContent = "—";
      else if (s.compare) sh.appendChild(stateWord("outside", "New shared wording"));
      else sh.textContent = s.local ? "Local version" : "Shared";
      tr.appendChild(sh);
    }
    if (state.review) {
      var draft = el("td");
      draft.appendChild(t.draft ? stateWord(t.draft.state, t.draft.stateLabel) : document.createTextNode("—"));
      if (t.isNew) draft.appendChild(el("span", "te__muted", " · new template"));
      tr.appendChild(draft);
    }
    var changed = el("td", null, when(t.modifiedAt));
    changed.setAttribute("data-sort", t.modifiedAt || "");
    tr.appendChild(changed);
    tr.appendChild(el("td", null, t.modifiedByName || t.createdByName || "—"));
    if (HOST.shared) {
      tr.appendChild(el("td", null, t.revision ? String(t.revision) : "Not released"));
      tr.appendChild(el("td", null, t.local ? (t.local === 1 ? "1 chapter" : t.local + " chapters") : "—"));
    }
    function open() { if (t.isNew) openDraft(t.draft.id); else openTemplate(t.id); }
    tr.addEventListener("click", open);
    tr.addEventListener("keydown", function (e) { if (e.key === "Enter") open(); });
    return tr;
  }
  function listDrawn() {
    grid.bar.drawn({ shown: state.total, total: typeof state.allTotal === "number" ? Math.max(state.allTotal, state.total) : null,
                     tbody: $("gridBody") });
  }

  function drawList(d) {
    var hadCategory = state.data && state.data.has ? state.data.has.category : undefined;
    state.data = d; state.rows = d.templates || []; state.total = d.total || 0;
    state.allTotal = d.allTotal === undefined ? state.total : d.allTotal;
    var body = $("gridBody");
    body.innerHTML = "";
    state.rows.forEach(function (t) { body.appendChild(templateRow(t)); });
    var missing = $("missingNote");
    if (d.missing && d.missing.length) {
      missing.textContent = HOST.shared
        ? "Not released as shared templates yet: " + d.missing.join(", ") + "."
        : "Not in the CRM yet: " + d.missing.join(", ") +
          ". The Event hosting card in System Settings, under Feature readiness, creates the missing ones.";
      missing.hidden = false;
    } else {
      missing.hidden = true;
    }
    // A CRM whose templates have no category offers no Category filter.
    if (d.has && d.has.category !== hadCategory) grid.bar.refresh();
    grid.refresh();
    listDrawn();
    scroller.reset();
  }

  // A new read (a search, a filter, a sort): the first batch, from the top.
  function loadList() {
    var seq = ++loadSeq;
    var p = grid.bar.ready.then(function () { return api("GET", query(0)); })
      .then(function (d) { if (seq === loadSeq) drawList(d); }).catch(failed);
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("grid"), p);
    return p;
  }
  // Further templates as the member nears the end of the list (UI-22).
  async function loadMoreTemplates() {
    if (!state.rows.length || state.rows.length >= state.total) return false;
    var seq = loadSeq;
    try {
      var d = await api("GET", query(state.rows.length));
      if (seq !== loadSeq) return false;
      var more = d.templates || [], body = $("gridBody");
      state.rows = state.rows.concat(more);
      if (typeof d.total === "number") state.total = d.total;
      more.forEach(function (t) { body.appendChild(templateRow(t)); });
      grid.refresh();
      listDrawn();
      return more.length > 0 && state.rows.length < state.total;
    } catch (err) { failed(err); return false; }
  }

  function drawCategories(c) {
    state.cats = c;
    var field = $("fCategory");
    while (field.options.length > 1) field.remove(1);
    (c.categories || []).forEach(function (cat) { field.appendChild(new Option(cat.name, cat.id)); });
    // The same categories are the Category filter's choices.
    if (grid) grid.bar.setOptions("category", (c.categories || []).map(function (cat) { return { value: cat.id, label: cat.name }; }));
    categoryBlanks();
  }

  // "Not set" (#137, ruling FC4): Category offers it while some template has
  // no category. The server answers: one read of the list narrowed to those
  // templates, for its count. The shared toolbar asks only while the two
  // forms are switched on.
  function categoryBlanks() {
    if (!grid) return;
    grid.bar.askNotSet("category", function (blank) {
      return api("GET", "/templates?" + new URLSearchParams({ category: blank, limit: "1" }).toString())
        .then(function (d) { return d.total || 0; });
    });
  }

  function showList() {
    $("editView").hidden = true; hideMessage();
    $("listView").hidden = false;
    state.tpl = null;
    state.page = null;
    if (state.talk) state.talk.text("");
    var qs = new URLSearchParams(location.search); qs.delete("id"); qs.delete("draft"); qs.delete("compare");
    history.replaceState(null, "", HOST.page + (qs.toString() ? "?" + qs.toString() : ""));
    loadList();
  }

  // --- one template ---------------------------------------------------------------------

  function fieldValues() {
    return {
      name: $("fName").value.trim(),
      subject: $("fSubject").value,
      categoryId: $("fCategory").value,
      body: state.editor ? state.editor.getValue() : "",
    };
  }

  function isDirty() {
    if (!state.tpl && !state.isNew) return false;
    var v = fieldValues(), t = state.tpl || { name: "", subject: "", categoryId: "" };
    if (state.isNew) return !!(v.name || v.subject || (v.body && v.body !== state.baseBody));
    return v.name !== (t.name || "") || v.subject !== (t.subject || "") ||
           (v.categoryId || "") !== (t.categoryId || "") || v.body !== state.baseBody;
  }

  function makeEditor(html) {
    var host = $("bodyHost");
    host.innerHTML = "";
    var input = window.CBMRichText && CBMRichText.create(html || "", {
      minHeight: 360,
      imageBlockedMessage: "A picture cannot go in an email template — recipients cannot see it. " +
        "It was removed. Attach the file instead.",
    });
    if (input) {
      host.appendChild(input);
      state.editor = input._cbmRichText;
    } else {
      var ta = el("textarea", "te__plain"); ta.value = html || ""; host.appendChild(ta);
      state.editor = { getValue: function () { return ta.value; }, setValue: function (h) { ta.value = h; } };
    }
    state.baseBody = state.editor.getValue();
  }

  function drawAttachments() {
    var ul = $("atts");
    ul.innerHTML = "";
    var list = (state.tpl && state.tpl.attachments) || [];
    if (!list.length) ul.appendChild(el("li", "te__muted", "No files attached."));
    list.forEach(function (a) {
      var li = el("li", "te__att");
      li.appendChild(el("span", state.review ? "te__att-name" : null, a.name));
      if (state.page && state.page.draft) {
        var open = el("button", "cbm-button cbm-button--secondary te__sm", "Open");
        open.type = "button";
        open.setAttribute("aria-label", "Open " + a.name);
        open.addEventListener("click", function () { openAttachment(a, open); });
        li.appendChild(open);
      }
      var rm = el("button", "cbm-button cbm-button--secondary te__sm", "Remove");
      rm.type = "button";
      rm.addEventListener("click", function () { removeAttachment(a, rm); });
      li.appendChild(rm);
      ul.appendChild(li);
    });
  }

  function drawTemplate(t, isNew) {
    state.tpl = t; state.isNew = !!isNew;
    drawShared(isNew ? null : t.shared);
    $("listView").hidden = true; hideMessage(); $("editView").hidden = false;
    $("editError").hidden = true;
    $("tName").textContent = isNew ? "New template" : t.name;
    $("tNamed").hidden = !(t && t.protected);
    var name = $("fName");
    name.value = (t && t.name) || "";
    name.readOnly = !!(t && t.protected);
    var why = $("nameWhy");
    if (t && t.protected) {
      why.textContent = "This name cannot be changed. " + t.protectedReason;
      why.hidden = false;
    } else {
      why.hidden = true;
    }
    $("fSubject").value = (t && t.subject) || "";
    var has = (t && t.has) || (state.data && state.data.has) || { category: true, attachments: true };
    $("catWrap").hidden = !has.category;
    var catWhy = $("catWhy");
    var cats = state.cats || { available: true, categories: [] };
    var sel = $("fCategory");
    if (t && t.categoryId && !Array.prototype.some.call(sel.options, function (o) { return o.value === t.categoryId; })) {
      sel.appendChild(new Option(t.categoryName || "(the current category)", t.categoryId));
    }
    sel.value = (t && t.categoryId) || "";
    if (has.category && !cats.available && cats.reason) {
      catWhy.textContent = cats.reason; catWhy.hidden = false;
    } else {
      catWhy.hidden = true;
    }
    makeEditor((t && t.body) || "");
    drawAttachments();
    window.scrollTo(0, 0);
  }

  function openTemplate(id) {
    state.local = false;
    var p = api("GET", "/templates/" + encodeURIComponent(id)).then(function (t) {
      if (state.review) { drawPage(t); return; }
      drawTemplate(t, false);
      var qs = new URLSearchParams(location.search); qs.set("id", id); qs.delete("compare");
      history.replaceState(null, "", HOST.page + "?" + qs.toString());
    }).catch(function (err) {
      if (err.status === 401) { showLogin(); return; }
      notice("The template could not be opened", err.message);
    });
    return p;
  }

  function newTemplate() {
    state.local = false;
    drawTemplate({ name: "", subject: "", categoryId: "", body: "", attachments: [],
                   protected: false, has: state.data && state.data.has }, true);
    if (state.review) { state.page = null; drawReview(); drawTalk(); }
    $("fName").focus();
  }

  function showError(text) {
    var box = $("editError");
    box.innerHTML = "";
    String(text).split("\n").forEach(function (line) { box.appendChild(el("p", null, line)); });
    box.hidden = false;
    box.scrollIntoView({ block: "nearest" });
  }

  // UI-18: a success with nothing to decide shows on the pressed button for
  // two seconds, then the button returns to its label. Never a line added to
  // the page: a line that comes and goes moves the buttons under the pointer.
  function saved(btn, text) {
    if (!btn) return;
    if (window.CBMDialog && CBMDialog.done) { CBMDialog.done(btn, text); return; }
    var was = btn.getAttribute("data-label") || btn.textContent;
    btn.setAttribute("data-label", was);
    btn.textContent = text + " \u2713";
    setTimeout(function () { btn.textContent = was; }, 2000);
  }

  // The same for a button inside a pop-up: it reads the success for two
  // seconds, then the pop-up closes. Cancel becomes Close, nothing being lost.
  function savedThenClose(m, btn, text) {
    saved(btn, text);
    var last = m.foot.lastElementChild;
    if (last && last !== btn) last.textContent = "Close";
    setTimeout(function () { if (current === m) m.close(); }, 2000);
  }

  function changesFrom(v) {
    var t = state.tpl, changes = {};
    if (v.name !== t.name) changes.name = v.name;
    if (v.subject !== (t.subject || "")) changes.subject = v.subject;
    if ((v.categoryId || "") !== (t.categoryId || "")) changes.categoryId = v.categoryId;
    if (v.body !== state.baseBody) changes.body = v.body;
    return changes;
  }

  function save() {
    $("editError").hidden = true;
    var v = fieldValues();
    if (!v.name) { showError("Give the template a name."); $("fName").focus(); return; }
    if (state.review) { saveDraft(v); return; }
    if (!state.isNew && Object.keys(changesFrom(v)).length && follows()) { askLocal(save); return; }
    var btn = $("saveBtn");
    var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
    var call;
    if (state.isNew) {
      call = api("POST", "/templates", v);
    } else {
      var t = state.tpl, changes = changesFrom(v);
      if (!Object.keys(changes).length) {
        done();
        notice("Nothing to save", "Nothing has changed since the last save.");
        return;
      }
      call = api("PUT", "/templates/" + encodeURIComponent(t.id), { changes: changes, local: state.local });
    }
    call.then(function (t) {
      var wasNew = state.isNew;
      drawTemplate(t, false);
      var qs = new URLSearchParams(location.search); qs.set("id", t.id);
      history.replaceState(null, "", HOST.page + "?" + qs.toString());
      saved(btn, wasNew ? "Created" : "Saved");
    }).catch(function (err) {
      if (err.status === 401) { showLogin(); return; }
      showError(err.message);
    }).finally(done);
  }

  function commentTyped() { return !!(state.talk && state.talk.text().trim()); }

  function leave(then) {
    if (!isDirty() && !commentTyped()) { then(); return; }
    var m = modal("Leave without saving?");
    if (isDirty()) m.p("Your changes to this template have not been saved.");
    if (commentTyped()) m.p("Your comment has not been posted.");
    m.button("Leave without saving", true, function () { m.close(); then(); });
    m.button("Stay here", false, m.close);
    m.dlg.showModal();
  }

  // --- delete ---------------------------------------------------------------------------

  // Delete; on the central system, Retire: no chapter loses a shared template.
  function askDelete() {
    var t = state.tpl, draft = state.page && state.page.draft, retire = HOST.shared;
    if (state.review && draft && !draft.templateId) {
      notice(retire ? "Nothing to retire" : "Nothing to delete", "This template is not in use yet: it is only a draft. To remove it, choose Discard the draft in Other actions.");
      return;
    }
    if (state.isNew || !t) {
      notice(retire ? "Nothing to retire" : "Nothing to delete", "This template has not been saved yet. Use Back to the list to leave it.");
      return;
    }
    if (t.protected) {
      notice("“" + t.name + "” cannot be " + (retire ? "retired" : "deleted"), [t.protectedReason, retire
        ? "A new chapter needs it for those emails. You may change its subject and body instead."
        : "Deleting it would stop those emails. You may change its subject and body instead."]);
      return;
    }
    var m = modal((retire ? "Retire “" : "Delete “") + t.name + "”?");
    if (retire) {
      m.p("No chapter loses this template. Each chapter that has it keeps it as its own, and a new chapter no longer receives it.");
    } else {
      m.p("This removes the template from the CRM, for everyone. Email windows stop offering it.");
    }
    if (draft) m.p("Its draft, version " + draft.version + ", is discarded with it.");
    m.p("It cannot be undone.", "te__dlg-warn");
    var gone = false;
    var go = m.button(retire ? "Retire the template" : "Delete the template", true, function () {
      if (gone) { m.close(); return; }
      m.say("");
      var done = window.CBMBusy ? CBMBusy.start(go) : function () {};
      api("DELETE", "/templates/" + encodeURIComponent(t.id)).then(function () {
        // The list is redrawn behind the pop-up, and the pressed button says
        // the template is deleted (UI-18). The count line is not used: the
        // list's own redraw rewrote it before it could be read.
        gone = true;
        state.tpl = null; state.isNew = false;
        showList();
        if (retire) savedThenClose(m, go, "Retired"); else savedThenClose(m, go, "Deleted");
      }).catch(function (err) {
        if (err.status === 401) { showLogin(); return; }
        m.say(err.message, true);
      }).finally(done);
    });
    m.button("Cancel", false, m.close);
    m.dlg.showModal();
  }

  // --- attachments ----------------------------------------------------------------------

  function readFile(file) {
    return new Promise(function (resolve, reject) {
      var r = new FileReader();
      r.onload = function () { resolve(String(r.result).split(",")[1] || ""); };
      r.onerror = function () { reject(new Error("The file could not be read.")); };
      r.readAsDataURL(file);
    });
  }

  function pickFile() {
    if (state.isNew || !state.tpl) {
      notice(state.review ? "Save the draft first" : "Save the template first",
             "A file can be attached once the template has been saved. Save it, then attach the file.");
      return;
    }
    function pick() { $("attachFile").value = ""; $("attachFile").click(); }
    if (state.review) mayChange(pick); else if (follows()) askLocal(pick); else pick();
  }

  function attach(file) {
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) {
      notice("The file is too large", "Attach a file smaller than 10 MB — recipients' mail may refuse a larger one.");
      return;
    }
    var btn = $("attachBtn");
    var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
    readFile(file).then(function (b64) {
      if (state.review) return attachToDraft(file, b64);
      return api("POST", "/templates/" + encodeURIComponent(state.tpl.id) + "/attachments" + asLocal(),
                 { filename: file.name, contentType: file.type || "application/octet-stream", dataBase64: b64 });
    }).then(function (t) {
      if (state.review) keepTyped(t); else filesChanged(t);
      saved(btn, "Attached");
    }).catch(function (err) {
      if (err.status === 401) { showLogin(); return; }
      showError(err.message);
    }).finally(done);
  }

  function removeAttachment(a, btn) {
    if (state.review) { mayChange(function () { askRemove(a); }); return; }
    if (follows()) { askLocal(function () { askRemove(a); }); return; }
    askRemove(a);
  }

  function askRemove(a) {
    var m = modal("Remove “" + a.name + "”?");
    m.p(state.review ? "Once this draft is released, emails made from this template no longer carry this file."
                     : "Emails made from this template will no longer carry this file.");
    var gone = false;
    var go = m.button("Remove the file", true, function () {
      if (gone) { m.close(); return; }
      var done = window.CBMBusy ? CBMBusy.start(go) : function () {};
      (state.review ? removeFromDraft(a) :
        api("DELETE", "/templates/" + encodeURIComponent(state.tpl.id) + "/attachments/" + encodeURIComponent(a.id) + asLocal()))
        .then(function (t) {
          gone = true;
          if (state.review) keepTyped(t); else filesChanged(t);
          savedThenClose(m, go, "Removed");
        })
        .catch(function (err) { if (err.status === 401) { showLogin(); return; } m.say(err.message, true); })
        .finally(done);
    });
    m.button("Cancel", false, m.close);
    m.dlg.showModal();
  }

  // --- preview --------------------------------------------------------------------------

  // A body as an email shows it, in a frame that runs nothing.
  function bodyFrame(html, title) {
    var frame = el("iframe", "te__pv-body");
    frame.setAttribute("sandbox", "");
    frame.setAttribute("title", title);
    frame.srcdoc = "<!DOCTYPE html><html><head><meta charset='utf-8'><style>body{font:15px/1.5 Roboto,Arial,sans-serif;margin:12px;color:#111827}</style></head><body>" +
      (html || "") + "</body></html>";
    return frame;
  }

  // The filled template, in a preview pop-up.
  function drawFilled(out, r, name) {
    out.innerHTML = "";
    out.appendChild(el("p", "te__k", "For " + (r.contactName || name)));
    var subj = el("p", "te__pv-subject");
    subj.appendChild(el("strong", null, "Subject: ")); subj.appendChild(document.createTextNode(r.subject || "(no subject)"));
    out.appendChild(subj);
    out.appendChild(bodyFrame(r.bodyHtml, "The filled template"));
    if ((r.attachments || []).length) {
      out.appendChild(el("p", "te__k", "Attached: " + r.attachments.map(function (a) { return a.name; }).join(", ")));
    }
    if ((r.leftoverTokens || []).length && r.version) {
      out.appendChild(el("p", "te__dlg-warn", "Shown as written, because the CRM fills them when the template is used: " +
        r.leftoverTokens.join(", ") + "."));
    } else if ((r.leftoverTokens || []).length) {
      out.appendChild(el("p", "te__dlg-warn", "Not filled for this contact: " + r.leftoverTokens.join(", ") +
        ". The person or record they name was not found."));
    }
    if ((r.appTokens || []).length) {
      out.appendChild(el("p", "te__k", "Filled when the email is sent, not here: " + r.appTokens.join(", ") + "."));
    }
  }

  function openPreview() {
    if (HOST.shared || (state.review && (state.isNew || (state.page && state.page.draft)))) { previewDraft(); return; }
    if (state.isNew || !state.tpl) {
      notice("Save the template first", "Preview fills the template as it is saved in the CRM. Save it, then preview it.");
      return;
    }
    var t = state.tpl;
    var m = modal("Preview “" + t.name + "”");
    if (isDirty()) {
      m.p("You have changes that are not saved. The preview shows the template as last saved — save first to see them.", "te__dlg-warn");
    }
    m.p("Choose a contact. The CRM fills the template for that person, exactly as an email window would.");
    var row = el("div", "te__pick");
    var input = el("input"); input.type = "search"; input.placeholder = "Type two letters of a contact's name";
    input.setAttribute("aria-label", "Contact");
    row.appendChild(input);
    m.body.appendChild(row);
    var results = el("ul", "te__picklist");
    m.body.appendChild(results);
    var out = el("div", "te__preview");
    m.body.appendChild(out);
    var timer = null;
    input.addEventListener("input", function () {
      clearTimeout(timer);
      timer = setTimeout(function () {
        var q = input.value.trim();
        results.innerHTML = "";
        if (q.length < 2) return;
        api("GET", "/contacts?q=" + encodeURIComponent(q)).then(function (d) {
          results.innerHTML = "";
          if (!(d.contacts || []).length) { results.appendChild(el("li", "te__muted", "No contact you may see has that name.")); return; }
          d.contacts.forEach(function (c) {
            var li = el("li");
            var b = el("button", "te__pickbtn", c.name + (c.company ? " — " + c.company : "") + (c.email ? " (" + c.email + ")" : ""));
            b.type = "button";
            b.addEventListener("click", function () { run(c, b); });
            li.appendChild(b); results.appendChild(li);
          });
        }).catch(function (err) { m.say(err.message, true); });
      }, 250);
    });
    function run(c, b) {
      m.say("");
      var done = window.CBMBusy ? CBMBusy.start(b) : function () {};
      api("POST", "/templates/" + encodeURIComponent(t.id) + "/preview", { contactId: c.id }).then(function (r) {
        results.innerHTML = "";
        input.value = c.name;
        drawFilled(out, r, c.name);
      }).catch(function (err) {
        if (err.status === 401) { showLogin(); return; }
        m.say(err.message, true);
      }).finally(done);
    }
    m.button("Close", true, m.close);
    m.dlg.showModal();
    input.focus();
  }

  // --- drafts and their review (TEMPLATE_REVIEW) ------------------------------------------
  //
  // Every rule is the server's (comms/template_review.py). For each action the
  // server says why the member may not do it now (draft.why), and the page
  // shows those words when the button is pressed.

  function stateWord(key, label) { return el("span", "te__state te__state--" + key, label); }

  // The page as the server answered it: the open draft's wording when there is
  // one, else the wording in use.
  function drawPage(p) {
    var d = p.draft;
    state.page = p;
    drawTemplate(Object.assign({}, p, d ? { name: d.name, subject: d.subject, body: d.body, categoryId: d.categoryId,
      categoryName: d.categoryName, attachments: d.attachments } : {}), false);
    drawReview();
    drawTalk();
    pageAddress(p);
  }
  function pageAddress(p) {
    var qs = new URLSearchParams(location.search); qs.delete("id"); qs.delete("draft"); qs.delete("compare");
    if (p.id) qs.set("id", p.id); else if (p.draft) qs.set("draft", p.draft.id);
    history.replaceState(null, "", HOST.page + "?" + qs.toString());
  }
  // After a file was added or removed: the new version and state, with
  // anything typed and not yet saved left as it is.
  function keepTyped(p) {
    state.page = p;
    state.tpl.attachments = p.draft.attachments;
    drawAttachments(); drawReview(); drawTalk(); pageAddress(p);
  }

  function drawReview() {
    var box = $("draftLine"), p = state.page, d = p && p.draft;
    box.innerHTML = ""; box.hidden = false;
    function line(key, label, text) {
      var q = el("p"); q.appendChild(stateWord(key, label)); q.appendChild(document.createTextNode(text));
      box.appendChild(q);
    }
    if (!p) {
      line("draft", "New template", " · Not saved yet. Saving makes a draft. No email can use it until it is released.");
      return;
    }
    if (d) {
      var by = d.state === "review" ? "sent by " + d.submittedByName + ", " + when(d.submittedAt)
        : d.state === "approved" ? "approved by " + d.approvedByName + ", " + when(d.approvedAt)
        : d.state === "returned" ? "returned by " + d.returnedByName + ", " + when(d.returnedAt)
        : "saved by " + d.updatedByName + ", " + when(d.updatedAt);
      line(d.state, d.stateLabel, " · version " + d.version + " · " + by + " · written by " + d.authors.join(", "));
      if (d.returnComment) box.appendChild(el("p", "te__said", d.returnComment));
      box.appendChild(el("p", null, p.gone ? "This template is no longer in the CRM: someone deleted it. Copy the wording into a new template, then discard this draft."
        : p.id && HOST.shared ? "Chapters keep revision " + p.revision + " until this draft is released."
        : p.id ? "Emails keep using the released wording until this draft is released."
        : "No email can use this template until it is released."));
    } else {
      line("inuse", "In use", (HOST.shared ? " · revision " + p.revision : "") + " · No draft. Saving a change starts one, and this wording stays in use until the draft is released.");
    }
    if (p.warning) line("outside", "Cannot be released as it is", " · " + p.warning);
    drawLocal(p.local || []);
    if (p.changedOutside.length) {
      line("outside", "Changed in the CRM", " · " + p.changedOutside.join(", ") + (d
        ? " changed there after this draft was started. Release shows both wordings and changes nothing until you choose."
        : " changed outside the review, after the release here on " + when(p.releasedAt) + "."));
    }
  }

  // Which chapters have a version of their own: by name and date, never the wording.
  function drawLocal(list) {
    if (!HOST.shared || !list.length) return;
    var box = $("draftLine");
    box.appendChild(el("p", null, list.length === 1 ? "1 chapter has a local version, and does not receive this template's changes:"
                                                    : list.length + " chapters have a local version, and do not receive this template's changes:"));
    var ul = el("ul", "te__local");
    list.forEach(function (x) { ul.appendChild(el("li", null, x.chapter + ", since " + when(x.madeAt))); });
    box.appendChild(ul);
  }

  // --- a shared template in this chapter (TEMPLATES_FROM_CENTRAL; RT6) ---------------------
  //
  // It follows the network's wording until the chapter makes a local version,
  // which goes through the chapter's own review like any change.

  function follows() {
    var s = state.tpl && state.tpl.shared;
    return !!s && !s.local && !state.local && !(state.page && state.page.draft);
  }
  function asLocal() { return state.local ? "?local=true" : ""; }
  function filesChanged(t) {
    state.tpl.attachments = t.attachments; state.tpl.shared = t.shared;
    drawAttachments(); drawShared(t.shared);
  }

  function drawShared(s) {
    var box = $("sharedLine");
    box.innerHTML = ""; box.hidden = !s;
    if (!s) return;
    function line(key, label, text) {
      var q = el("p"); q.appendChild(stateWord(key, label)); q.appendChild(document.createTextNode(text)); box.appendChild(q);
    }
    if (!s.local) line("review", "Shared template", " · revision " + s.revision + " · The same wording in every chapter.");
    else line("returned", "Local version", " · since " + when(s.since) + (s.by ? " · made by " + s.by : "") + " · This chapter uses its own wording of a shared template.");
    if (s.compare) line("outside", "New shared wording", " · revision " + s.latest + " · To see both, choose Compare with the shared wording in Other actions.");
    if (s.problem) line("outside", "Waiting", " · " + s.problem);
  }

  var LOCAL_LINES = ["This is a shared template. Its local version replaces it in this chapter only.",
                     "The chapter then no longer receives the network's improvements by itself. It is told of each one, sees both wordings, and chooses."];
  // Said once for each template opened, before the first change.
  function askLocal(then, label) {
    var m = modal("Make a local version of " + named() + "?");
    LOCAL_LINES.forEach(function (t) { m.p(t); });
    if (state.review) m.p("The shared wording stays in use until your draft is released.");
    m.button(label || "Make a local version", true, function () { state.local = true; m.close(); then(); });
    m.button("Cancel", false, m.close);
    m.dlg.showModal();
  }
  function makeLocal() {
    var s = state.tpl && state.tpl.shared;
    if (!s) { notice("This is not a shared template", "It is this chapter's own already, so you can change it as it is."); return; }
    if (s.local) { notice("This is a local version already", "Change it as it is. To see the shared wording beside it, choose Compare with the shared wording."); return; }
    if (state.page && state.page.draft) { notice("This template has a draft", "The draft becomes the local version when it is released."); return; }
    askLocal(function () {
      if (!state.review) { $("fSubject").focus(); return; }
      startDraft({}).then(keepTyped).catch(function (err) {
        if (err.status === 401) { showLogin(); return; }
        notice("The local version was not started", err.message);
      });
    });
  }

  function compareShared() {
    var t = state.tpl, s = t && t.shared, id = t && ((state.page && state.page.id) || t.id);
    if (!s) { notice("This is not a shared template", "There is no shared wording to compare it with."); return; }
    if (!s.local) { notice("There is nothing to compare", "This chapter uses the shared wording."); return; }
    if (isDirty() || commentTyped()) { notice("Save your changes first", "You have typed something that is not saved. Save it or leave it, then compare."); return; }
    var done = window.CBMBusy ? CBMBusy.start($("otherBtn")) : function () {};
    var at = "/templates/" + encodeURIComponent(id) + "/shared";
    api("GET", at).then(function (b) {
      var m = modal("Your version and the shared wording");
      m.dlg.classList.add("te__dlg--wide");
      m.p(b.compare ? "The network released new wording of this template. Until you choose, this chapter uses its own."
                    : "This chapter uses its own wording.");
      var two = el("div", "te__two");
      two.appendChild(wordingBox("Ours, in use in this chapter", b.ours));
      two.appendChild(wordingBox("Shared, revision " + b.revision, b.shared));
      m.body.appendChild(two);
      function choose(label, path, said, explain) {
        var finished = false, b2 = m.button(label, path === "/keep", function () {
          if (finished) { m.close(); return; }
          m.say("");
          var end = window.CBMBusy ? CBMBusy.start(b2) : function () {};
          api("POST", at + path, { revision: b.revision, mark: b.ours.mark }).then(function () {
            finished = true;
            return openTemplate(id).then(function () { savedThenClose(m, b2, said); });
          }).catch(function (err) {
            if (err.status === 401) { showLogin(); return; }
            m.say(err.message, true);
          }).finally(end);
        });
        m.p(explain);
      }
      choose("Keep ours", "/keep", "Kept", "Keep ours: nothing changes. You are told again when the network releases another revision.");
      choose("Use the shared one", "/use", "In use", "Use the shared one: it replaces your version in this chapter, and the template receives the network's improvements again. Your own wording is lost, so copy it first if you may want it.");
      m.button("Close", false, m.close);
      m.dlg.showModal();
    }).catch(function (err) {
      if (err.status === 401) { showLogin(); return; }
      notice("The two wordings could not be compared", err.message);
    }).finally(done);
  }

  function fromCentralOn() {
    state.fromCentral = true;
    var th = el("th", null, "Shared");
    th.setAttribute("data-col", "shared"); th.setAttribute("data-sortable", "false");
    th.title = "The CRM does not know which templates are shared";
    heading("category").after(th);
    each("[data-central]", function (n) { n.hidden = false; });
    $("localItem").addEventListener("click", makeLocal);
    $("compareItem").addEventListener("click", compareShared);
  }

  function openDraft(id) {
    state.local = false;
    return api("GET", "/drafts/" + encodeURIComponent(id)).then(drawPage).catch(function (err) {
      if (err.status === 401) { showLogin(); return; }
      notice("The draft could not be opened", err.message);
    });
  }

  // A change that costs something is said first: an approval ends, and a
  // reviewer who saves becomes an author.
  function mayChange(then) {
    if (follows()) { askLocal(then); return; }
    var p = state.page, d = p && p.draft, lines = [];
    if (d && d.state === "approved") {
      lines.push("This draft is approved. A change cancels the approval, and the draft must be sent for review again.");
    }
    if (d && !d.isAuthor && p.reviewer) {
      lines.push("You have not written any of this draft. If you change it, you become one of its authors and can no longer approve it. To ask for a change instead, press Return with comments.");
    }
    if (!lines.length) { then(); return; }
    var m = modal("Change this draft?");
    lines.forEach(function (t) { m.p(t); });
    m.button("Change the draft", true, function () { m.close(); then(); });
    m.button("Cancel", false, m.close);
    m.dlg.showModal();
  }

  function draftPath(rest) { return "/drafts/" + encodeURIComponent(state.page.draft.id) + (rest || ""); }
  function startDraft(fields) {
    return api("POST", "/drafts", { templateId: (state.page && state.page.id) || "", mark: (state.page && state.page.mark) || "", fields: fields, local: state.local });
  }

  function saveDraft(v) {
    var fields = state.isNew ? v : changesFrom(v);
    if (!Object.keys(fields).length) {
      notice("Nothing to save", "Nothing has changed since the last save.");
      return;
    }
    mayChange(function () {
      var btn = $("saveBtn");
      var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
      (state.page && state.page.draft
        ? api("PUT", draftPath(), { version: state.page.draft.version, changes: fields })
        : startDraft(fields)
      ).then(function (p) {
        drawPage(p);
        saved(btn, "Saved");
      }).catch(function (err) {
        if (err.status === 401) { showLogin(); return; }
        showError(err.message);
      }).finally(done);
    });
  }

  // The draft a file goes on; a template with none gets one, as saving does.
  function withDraft() {
    if (state.page.draft) return Promise.resolve();
    return startDraft({}).then(keepTyped);
  }
  function attachToDraft(file, b64) {
    return withDraft().then(function () {
      return api("POST", draftPath("/attachments"), { version: state.page.draft.version, filename: file.name,
        contentType: file.type || "application/octet-stream", dataBase64: b64 });
    });
  }
  function removeFromDraft(a) {
    return withDraft().then(function () {
      return api("DELETE", draftPath("/attachments/" + encodeURIComponent(a.id || a.file) + "?version=" + state.page.draft.version));
    });
  }

  // One action on the draft: refused at once in words, or asked in a pop-up.
  //   act("approve", { cannot: "…", title: "…", lines: [...], label: "…", done: "…", call: function () {…} })
  function act(key, o) {
    var p = state.page, d = p && p.draft;
    if (!d) {
      notice(o.cannot, state.isNew ? "This template has not been saved yet. Press Save draft first."
                                   : "This template has no draft. Change it and press Save draft to start one.");
      return;
    }
    if (d.why[key]) { notice(o.cannot, d.why[key]); return; }
    if (isDirty() && key !== "discard") {
      if (d.isAuthor) notice("Save your changes first", "You have changes that are not saved. Press Save draft, then try again.");
      else notice("You have typed in this draft", "Go back to the list and leave without saving, then open the draft again. Saving would make you one of its authors, and you could no longer approve it.");
      return;
    }
    if (commentTyped() && key !== "discard") {
      notice("Post your comment first", "You have typed a comment that is not posted. Post it, or clear it, then try again.");
      return;
    }
    var m = modal(o.title);
    if (o.wide) m.dlg.classList.add("te__dlg--wide");
    o.lines.forEach(function (t) { m.p(t); });
    if (o.fields) o.fields(m);
    var finished = false;
    var go = m.button(o.label, true, function () {
      if (finished) { m.close(); return; }
      m.say("");
      var done = window.CBMBusy ? CBMBusy.start(go) : function () {};
      o.call(d).then(function (r) {
        finished = true;
        if (r.closed) showList(); else drawPage(r);
        if (o.then && (r.told || []).length) o.then(r); else savedThenClose(m, go, o.done);
      }).catch(function (err) {
        if (err.status === 401) { showLogin(); return; }
        if (err.detail && err.detail.crm) { showBoth(err); return; }
        m.say(err.message, true);
      }).finally(done);
    });
    m.button("Cancel", false, m.close);
    m.dlg.showModal();
    var first = m.body.querySelector("textarea");
    if (first) first.focus();
  }
  function post(rest, more) {
    return function (d) { return api("POST", draftPath(rest), Object.assign({ version: d.version }, more ? more() : {})); };
  }
  function named() { return "“" + state.tpl.name + "”"; }
  function versionNow() { return state.page && state.page.draft ? state.page.draft.version : ""; }

  // Everyone in the group has a Reminder; the author may name some of them to
  // be emailed as well (RT7). Who they may name is the server's answer.
  function sendForReview() {
    var d = state.page && state.page.draft;
    if (!d || d.why.send || isDirty() || commentTyped()) { askSend({ people: [] }); return; }
    var done = window.CBMBusy ? CBMBusy.start($("sendBtn")) : function () {};
    api("GET", draftPath("/people")).then(askSend, function (err) {
      if (err.status === 401) { showLogin(); return; }
      askSend({ people: [], failed: err.message });
    }).finally(done);
  }
  function askSend(who) {
    var ticks = [];
    act("send", { cannot: "This draft cannot be sent for review", title: "Send " + named() + " for review?",
      lines: ["Someone else on the " + (state.page ? state.page.reviewers : "") + " reads version " + versionNow() + ", then approves it or returns it with comments.",
              "Each of them sees it under Reminders on their home page."],
      fields: function (m) {
        if (who.failed) { m.p("Nobody can be chosen to get an email as well. " + who.failed, "te__dlg-warn"); return; }
        if (!who.people.length) return;
        var set = el("fieldset", "te__people");
        set.appendChild(el("legend", null, "Email these people as well (optional)"));
        who.people.forEach(function (p) {
          var l = el("label"), box = el("input");
          box.type = "checkbox"; box.value = p.id; ticks.push(box);
          l.appendChild(box); l.appendChild(el("span", null, p.name)); set.appendChild(l);
        });
        m.body.appendChild(set);
      },
      label: "Send for review", done: "Sent",
      call: post("/send", function () { return { notify: ticks.filter(function (b) { return b.checked; }).map(function (b) { return b.value; }) }; }),
      then: function (r) { if ((r.told || []).length) notice("Sent for review", r.told); } });
  }
  function approveDraft() {
    var d = state.page && state.page.draft;
    if (!d || d.why.approve) { askApproval([]); return; }
    // The comments as they are now, not as they were when the page opened.
    var done = window.CBMBusy ? CBMBusy.start($("approveBtn")) : function () {};
    api("GET", draftPath("/comments")).then(function (talk) {
      state.talk.show(talk);
      askApproval(talk.comments);
    }).catch(function (err) {
      if (err.status === 401) { showLogin(); return; }
      notice("The Discussion could not be read", [err.message, "Nothing was approved."]);
    }).finally(done);
  }
  function askApproval(comments) {
    var open = comments.filter(function (c) { return !c.dealt; });
    act("approve", { cannot: "You cannot approve this draft", title: "Approve version " + versionNow() + " of " + named() + "?",
      lines: ["The wording in use does not change until you or an author presses Release."], wide: open.length > 0,
      fields: function (m) {
        if (!open.length) { m.p("No comment is open."); return; }
        m.p(open.length === 1 ? "1 comment is still open. You may approve with it open."
                              : open.length + " comments are still open. You may approve with them open.", "te__dlg-warn");
        var ul = el("ul", "cbm-talk__list te__opentalk");
        open.forEach(function (c) { ul.appendChild(CBMDiscussion.row(c, TALK)); });
        m.body.appendChild(ul);
      },
      label: "Approve", done: "Approved", call: post("/approve", function () { return { shown: open.map(function (c) { return c.id; }) }; }) });
  }
  function returnDraft() {
    var box;
    act("return", { cannot: "You cannot return this draft", title: "Return " + named() + " with comments",
      lines: ["The author sees your comment, changes the draft and sends it for review again."],
      fields: function (m) {
        var l = el("label", "te__ef"); l.appendChild(el("span", null, "What should change (required)"));
        box = el("textarea", "te__comment"); l.appendChild(box); m.body.appendChild(l);
      },
      label: "Return the draft", done: "Returned", call: post("/return", function () { return { comment: box.value }; }) });
  }
  function releaseDraft() {
    act("release", { cannot: "This draft cannot be released", title: "Release " + named() + "?",
      lines: HOST.shared
        ? ["Version " + versionNow() + " becomes revision " + (((state.page || {}).revision || 0) + 1) + " of this shared template.",
           "Each chapter receives it the next time it checks in, except a chapter that has a local version."]
        : ["Version " + versionNow() + " becomes the wording in use. Email windows and automatic emails use it from now on."],
      label: "Release", done: "Released", call: post("/release") });
  }
  function takeBack() {
    act("takeBack", { cannot: "This draft cannot be taken back", title: "Take " + named() + " back from review?",
      lines: ["It becomes a draft again, and nobody can approve it until you send it for review again."],
      label: "Take back", done: "Taken back", call: post("/take-back") });
  }
  function discardDraft() {
    var d = state.page && state.page.draft;
    act("discard", { cannot: "This draft cannot be discarded", title: "Discard the draft of " + named() + "?",
      lines: ["Everything written in this draft is lost, and it cannot be undone.",
              d && d.templateId ? "The wording in use stays as it is." : "This template is not in use, so nothing of it remains."],
      label: "Discard the draft", done: "Discarded",
      call: function (dr) { return api("DELETE", draftPath("?version=" + dr.version)); } });
  }

  // One wording, to be read: its fields and its body.
  function wordingBox(title, w) {
    var box = el("section", "te__wording");
    box.appendChild(el("h3", null, title));
    [["Name", w.name], ["Subject", w.subject], ["Category", w.categoryName],
     ["Attachments", (w.attachments || []).map(function (a) { return a.name; }).join(", ")]].forEach(function (f) {
      var p = el("p"); p.appendChild(el("span", "te__k", f[0] + ": "));
      p.appendChild(f[1] ? el("strong", null, f[1]) : el("em", "te__muted", "Not set"));
      box.appendChild(p);
    });
    box.appendChild(bodyFrame(w.body, title));
    return box;
  }

  function showInUse() {
    var p = state.page;
    if (!p || !p.id || p.gone) {
      notice("There is no wording in use", "This template has not been released yet, so no email uses it.");
      return;
    }
    var m = modal("The wording in use");
    m.body.appendChild(wordingBox(p.name, p));
    m.button("Close", true, m.close);
    m.dlg.showModal();
  }

  // The release stopped: the CRM's wording is not the one the draft started from.
  function showBoth(err) {
    var both = err.detail, d = state.page.draft;
    var m = modal("Not released: the wording changed in the CRM");
    m.dlg.classList.add("te__dlg--wide");
    m.p(both.message);
    var two = el("div", "te__two");
    two.appendChild(wordingBox("This draft, version " + d.version, both.draft));
    two.appendChild(wordingBox("In the CRM now, and in use", both.crm));
    m.body.appendChild(two);
    m.p("To keep the CRM's wording, close this and discard the draft. To go on with the draft, press Keep the draft: what the draft changed stays, everything else takes the CRM's wording, and the draft must be reviewed again.");
    var finished = false;
    var go = m.button("Keep the draft", true, function () {
      if (finished) { m.close(); return; }
      m.say("");
      var done = window.CBMBusy ? CBMBusy.start(go) : function () {};
      api("POST", draftPath("/accept-crm"), { version: d.version, mark: both.crm.mark }).then(function (p) {
        finished = true; drawPage(p); savedThenClose(m, go, "Draft kept");
      }).catch(function (e) {
        if (e.status === 401) { showLogin(); return; }
        m.say(e.message, true);
      }).finally(done);
    });
    m.button("Close", false, m.close);
    if (!m.dlg.open) m.dlg.showModal();
  }

  // The draft, filled by the application (comms/template_review.preview says why).
  function previewDraft() {
    var d = state.page && state.page.draft, released = !d && state.page && state.page.id;
    if (!d && !released) { notice("Save the draft first", "Preview shows the draft as last saved. Press Save draft, then preview it."); return; }
    var m = modal(released ? "Preview " + named() : "Preview the draft of " + named());
    if (isDirty()) m.p("You have changes that are not saved. The preview shows " + (released ? "the wording in use." : "version " + d.version + ", as last saved."), "te__dlg-warn");
    m.p("The application fills in an invented person's details. The CRM fills in everything else when the template is used.");
    var out = el("div", "te__preview"), results = el("ul", "te__picklist"), timer = null;
    function run(contact) {
      m.say("");
      return api("POST", released ? "/templates/" + encodeURIComponent(released) + "/preview" : draftPath("/preview"), { contactId: contact ? contact.id : "" }).then(function (r) {
        results.innerHTML = ""; out.innerHTML = "";
        drawFilled(out, r, contact ? contact.name : "");
      }).catch(function (err) {
        if (err.status === 401) { showLogin(); return; }
        m.say(err.message, true);
      });
    }
    if (d && d.isAuthor && !HOST.shared) {       // the central system has no contacts
      var row = el("label", "te__pick"); row.appendChild(el("span", "te__k", "Or fill it for a contact"));
      var input = el("input"); input.type = "search"; input.placeholder = "Type two letters of a contact's name";
      row.appendChild(input); m.body.appendChild(row); m.body.appendChild(results);
      input.addEventListener("input", function () {
        clearTimeout(timer);
        timer = setTimeout(function () {
          var q = input.value.trim();
          results.innerHTML = "";
          if (q.length < 2) return;
          api("GET", "/contacts?q=" + encodeURIComponent(q)).then(function (r) {
            results.innerHTML = "";
            if (!(r.contacts || []).length) { results.appendChild(el("li", "te__muted", "No contact you may see has that name.")); return; }
            r.contacts.forEach(function (c) {
              var li = el("li"), b = el("button", "te__pickbtn", c.name + (c.email ? " (" + c.email + ")" : ""));
              b.type = "button"; b.addEventListener("click", function () { input.value = c.name; run(c); });
              li.appendChild(b); results.appendChild(li);
            });
          }).catch(function (err) { m.say(err.message, true); });
        }, 250);
      });
    }
    m.body.appendChild(out);
    m.button("Close", true, m.close);
    m.dlg.showModal();
    run(null);
  }

  // --- the Discussion beside a draft (RT2, RT3) --------------------------------------------

  function signedOut(err) {        // where leaving the page would lose what was typed
    if (err.status !== 401) throw err;
    throw new Error("Your sign-in has ended. Sign in again in another tab, then press the button again. What you typed is still here.");
  }
  var TALK = {
    when: when,
    pictureUrl: function (id) { return HOST.api + "/comments/" + encodeURIComponent(id) + "/picture"; },
    post: function (text) { return api("POST", draftPath("/comments"), { version: state.page.draft.version, text: text }).catch(signedOut); },
    deal: function (id, dealt) { return api("POST", "/comments/" + encodeURIComponent(id) + "/dealt", { dealt: dealt }).catch(signedOut); },
    markUpLabel: "Mark up this template",
    markUp: markUpDraft,
    picture: addPicture,
    tell: notice,
  };
  function drawTalk() {
    var p = state.page, d = p && p.discussion, on = !!d && (!!p.draft || d.earlier.length > 0);
    $("talk").hidden = !on;
    $("editView").querySelector(".te__form").classList.toggle("te__form--talk", on);
    if (on) state.talk.show(d, !!p.draft);
    if (!p || !p.draft) state.talk.text("");
  }

  // The drawing tool over a picture, posted on the version it was made of.
  function drawOn(o) {
    var id = state.page.draft.id;
    state.talk.text("");           // the comment begun goes with the picture
    return CBMPicture.markUp({ src: o.src, title: o.title, shows: o.shows, text: o.text, opener: o.opener,
      post: function (got) {
        return api("POST", "/drafts/" + encodeURIComponent(id) + "/comments", { version: o.version, text: got.text,
          pictureBase64: got.dataUrl.split(",")[1], pictureText: got.description }).then(function (d) {
          state.talk.show(d);
          var last = d.comments[d.comments.length - 1];
          if (last) state.talk.reveal(last.id);
        }).catch(signedOut);
      },
      onClose: function (text, posted) { if (!posted) state.talk.text(text); },
    }).catch(function (err) { state.talk.text(o.text); throw err; });
  }

  // The draft as last saved, filled with the invented person, as a picture.
  function markUpDraft(text, btn) {
    var d = state.page.draft;
    function go() {
      var done = window.CBMBusy ? CBMBusy.start(btn) : function () {}, version;
      api("POST", draftPath("/preview"), { contactId: "" }).then(function (r) {
        version = r.version;
        return CBMPicture.ofHtml(function (doc) {
          doc.body.style.cssText = "margin:0;padding:16px 20px;font:15px/1.5 Roboto,Arial,sans-serif;color:#111827;background:#fff;overflow-wrap:anywhere";
          doc.body.innerHTML = r.bodyHtml;
          var top = doc.createElement("div");
          top.style.cssText = "border-bottom:1px solid #d7dce2;padding-bottom:10px;margin-bottom:14px";
          [["Subject: ", r.subject || "(no subject)"], ["Attached: ", r.attachments.map(function (a) { return a.name; }).join(", ")]].forEach(function (f) {
            if (!f[1]) return;
            var line = doc.createElement("div"), k = doc.createElement("strong");
            k.textContent = f[0]; line.appendChild(k); line.appendChild(doc.createTextNode(f[1])); top.appendChild(line);
          });
          doc.body.insertBefore(top, doc.body.firstChild);
        });
      }).then(function (src) {
        if (!src) throw new Error("The picture of this draft is too large. Take a picture of the part you mean, then paste it here.");
        return drawOn({ src: src, version: version, text: text, opener: btn, title: "Mark up " + named() + ", version " + version,
          shows: "Version " + version + " of the draft " + named() });
      }).catch(function (err) {
        if (err.status === 401) { showLogin(); return; }
        notice("The picture could not be made", err.message === "late"
          ? "Making the picture took too long. Try again, or paste a picture made elsewhere." : err.message);
      }).finally(done);
    }
    if (!isDirty()) { go(); return; }
    var m = modal("Mark up version " + d.version + "?");
    m.p("You have changes that are not saved. The picture shows version " + d.version + ", as last saved.");
    m.button("Mark up version " + d.version, true, function () { m.close(); go(); });
    m.button("Cancel", false, m.close);
    m.dlg.showModal();
  }

  function addPicture(file, text, btn) {
    var why = CBMPicture.refusal(file);
    if (why) { notice("This picture cannot be added", why); return; }
    var url = URL.createObjectURL(file), version = state.page.draft.version;
    drawOn({ src: url, version: version, text: text, opener: btn, title: "Add a picture to the Discussion" })
      .catch(function (err) { notice("This picture cannot be added", err.message); })
      .finally(function () { URL.revokeObjectURL(url); });
  }

  // A file attached to the draft. The server says what is safe to show; the
  // rest is saved to the computer.
  function openAttachment(a, btn) {
    var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
    fetch(HOST.api + draftPath("/attachments/" + encodeURIComponent(a.file || a.id)), { credentials: "same-origin" }).then(function (resp) {
      if (resp.status === 401) { showLogin(); return; }
      if (!resp.ok) {
        return resp.json().catch(function () { return {}; }).then(function (d) {
          throw new Error(typeof d.detail === "string" ? d.detail : "The request failed (" + resp.status + ").");
        });
      }
      var inline = /^inline/.test(resp.headers.get("Content-Disposition") || "");
      return resp.blob().then(function (blob) {
        var link = el("a"), url = URL.createObjectURL(blob);
        link.href = url;
        if (inline) { link.target = "_blank"; link.rel = "noopener"; } else link.download = a.name;
        document.body.appendChild(link); link.click(); link.remove();
        setTimeout(function () { URL.revokeObjectURL(url); }, 60000);
      });
    }).catch(function (err) { notice("“" + a.name + "” could not be opened", err.message); }).finally(done);
  }

  function heading(col) { return $("grid").querySelector('th[data-col="' + col + '"]'); }
  // The shared templates' own columns and words, before the grid is made.
  function sharedOn() {
    ["category", "draft", "modifiedBy"].forEach(function (col) { heading(col).title = "The list cannot be sorted by this column"; });
    [["local", "Local versions"], ["revision", "Revision"]].forEach(function (c) {
      var th = el("th", null, c[1]);
      th.setAttribute("data-col", c[0]); th.setAttribute("data-sortable", "false"); th.title = heading("category").title;
      heading("modifiedBy").after(th);
    });
    heading("modifiedAt").textContent = "Last released or changed";
    each("[data-shared]", function (n) { n.hidden = false; });
    $("deleteItem").textContent = "Retire";
  }

  // Switched on by the server's session answer, before the grid is made.
  function reviewOn() {
    state.review = true;
    document.body.classList.add("te-review");
    var th = el("th", null, "Draft");
    th.setAttribute("data-col", "draft"); th.setAttribute("data-sortable", "false");
    th.title = "The CRM cannot sort templates by their draft";
    heading("category").after(th);
    TEMPLATE_FILTERS.push({ key: "draft", label: "Draft", kind: "several", param: "draft",
      options: [{ value: "draft", label: "Draft" }, { value: "review", label: "In review" },
                { value: "returned", label: "Returned" }, { value: "approved", label: "Approved" }] });
    each("[data-review]", function (n) { n.hidden = false; });
    $("saveBtn").textContent = "Save draft";
    state.talk = CBMDiscussion.create($("talk"), TALK);
    $("sendBtn").addEventListener("click", sendForReview);
    $("approveBtn").addEventListener("click", approveDraft);
    $("returnBtn").addEventListener("click", returnDraft);
    $("releaseBtn").addEventListener("click", releaseDraft);
    $("inUseItem").addEventListener("click", showInUse);
    $("takeBackItem").addEventListener("click", takeBack);
    $("discardItem").addEventListener("click", discardDraft);
  }

  // --- the Other actions menu -----------------------------------------------------------

  function wireMenu() {
    var btn = $("otherBtn"), menu = $("otherMenu");
    function close() { menu.hidden = true; btn.setAttribute("aria-expanded", "false"); }
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      menu.hidden = !menu.hidden;
      btn.setAttribute("aria-expanded", menu.hidden ? "false" : "true");
    });
    document.addEventListener("click", close);
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
    $("deleteItem").addEventListener("click", function () { close(); askDelete(); });
  }

  // --- start ----------------------------------------------------------------------------

  function wire() {
    $("newBtn").addEventListener("click", newTemplate);
    $("backBtn").addEventListener("click", function () { leave(showList); });
    $("saveBtn").addEventListener("click", save);
    $("previewBtn").addEventListener("click", openPreview);
    $("attachBtn").addEventListener("click", pickFile);
    $("attachFile").addEventListener("change", function () { attach(this.files && this.files[0]); });
    $("fName").addEventListener("click", function () {
      if ($("fName").readOnly && state.tpl) $("nameWhy").scrollIntoView({ block: "nearest" });
    });
    window.addEventListener("beforeunload", function (e) {
      if (isDirty() || commentTyped()) { e.preventDefault(); e.returnValue = ""; }
    });
    wireMenu();
    if (window.CBMGrid) {
      grid = CBMGrid.enhance($("grid"), {
        key: "email-templates.list",
        sort: [{ col: "name", dir: "asc" }],
        serverSort: true,
        onSort: function (keys) { useSort(keys); loadList(); },
        toolbar: {
          host: $("tplBar"), noun: "template|templates", server: true, filters: TEMPLATE_FILTERS,
          search: { placeholder: "Search name or subject" }, actions: $("tplActions"),
          empty: "There are no templates you may see.",
          onChange: function () { loadList(); },
        },
      });
      scroller = CBMGridBar.scrollLoad($("grid"), loadMoreTemplates);
      // The grid remembers the member's sort between visits (UI-31): the first
      // load asks for the order the heading shows, never always name order.
      useSort(grid.keys());
    }
  }

  async function start() {
    try {
      var who = await api("GET", "/session");
      if ($("whoName")) $("whoName").textContent = who.name || who.userName;
      if (who.review) reviewOn();
      if (HOST.shared) sharedOn();
      if (who.fromCentral) fromCentralOn();
    } catch (err) { failed(err); return; }
    wire();
    api("GET", "/categories").then(drawCategories).catch(function () { /* the filter stays "Any" */ });
    $("listView").hidden = false;
    await loadList();
    params = new URLSearchParams(location.search);
    var id = params.get("id");
    if (id) openTemplate(id).then(function () { if (params.get("compare") && state.tpl) compareShared(); });
    else if (state.review && params.get("draft")) openDraft(params.get("draft"));
  }

  window.CBMTemplateEditor = {
    open: function (host) { Object.assign(HOST, host); return start(); },
    // The tab is shown again: the template the address names, or the one left
    // open with anything typed in it, or the list read afresh.
    again: function () {
      var qs = new URLSearchParams(location.search), d = qs.get("draft"), id = qs.get("id"), p = state.page || {};
      if (d && (p.draft || {}).id !== d) leave(function () { openDraft(d); });
      else if (id && p.id !== id) leave(function () { openTemplate(id); });
      else if ($("editView").hidden) loadList();
      else if (state.page) pageAddress(state.page);
    },
  };
  if (!document.querySelector("main.te")) return;      // another page opens it
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
