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
 * click why it cannot. Buttons are never disabled and never hidden. */
(function () {
  "use strict";

  var API = "/email-templates/api";
  var PAGE = 100;      // templates a read; never above the CRM's 200
  var params = new URLSearchParams(location.search);
  var state = {
    orderBy: "name", order: "asc", data: null, cats: null,
    rows: [], total: 0, allTotal: null,
    tpl: null,        // the template open, as last read or saved
    isNew: false,
    editor: null,     // the CBMRichText host
    baseBody: "",     // the body as the editor first held it
  };
  var grid = null;
  var loadSeq = 0;        // a later read replaces an earlier one
  var scroller = null;    // further templates as the member scrolls (UI-22)
  var current = null;     // the pop-up last opened: one <dialog> serves them all

  function $(id) { return document.getElementById(id); }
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
    var resp = await fetch(API + path, opts);
    var data = null;
    try { data = await resp.json(); } catch (e) { /* not JSON */ }
    if (!resp.ok) {
      var err = new Error((data && typeof data.detail === "string" && data.detail) ||
                          ("The request failed (" + resp.status + ")."));
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  function here() { return "/shared/template-editor.html" + location.search; }
  function showLogin() { location.href = "/?next=" + encodeURIComponent(here()); }
  function showMessage(text) {
    $("listView").hidden = true; $("editView").hidden = true;
    $("msgText").textContent = text; $("msgView").hidden = false;
  }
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
    m.dlg.showModal();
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
    var changed = el("td", null, when(t.modifiedAt));
    changed.setAttribute("data-sort", t.modifiedAt || "");
    tr.appendChild(changed);
    tr.appendChild(el("td", null, t.modifiedByName || t.createdByName || "—"));
    function open() { openTemplate(t.id); }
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
      missing.textContent = "Not in the CRM yet: " + d.missing.join(", ") +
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
    $("editView").hidden = true; $("msgView").hidden = true;
    $("listView").hidden = false;
    state.tpl = null;
    var qs = new URLSearchParams(location.search); qs.delete("id");
    history.replaceState(null, "", "/shared/template-editor.html" + (qs.toString() ? "?" + qs.toString() : ""));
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
      li.appendChild(el("span", null, a.name));
      var rm = el("button", "cbm-button cbm-button--secondary te__sm", "Remove");
      rm.type = "button";
      rm.addEventListener("click", function () { removeAttachment(a, rm); });
      li.appendChild(rm);
      ul.appendChild(li);
    });
  }

  function drawTemplate(t, isNew) {
    state.tpl = t; state.isNew = !!isNew;
    $("listView").hidden = true; $("msgView").hidden = true; $("editView").hidden = false;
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
    var p = api("GET", "/templates/" + encodeURIComponent(id)).then(function (t) {
      drawTemplate(t, false);
      var qs = new URLSearchParams(location.search); qs.set("id", id);
      history.replaceState(null, "", "/shared/template-editor.html?" + qs.toString());
    }).catch(function (err) {
      if (err.status === 401) { showLogin(); return; }
      notice("The template could not be opened", err.message);
    });
    return p;
  }

  function newTemplate() {
    drawTemplate({ name: "", subject: "", categoryId: "", body: "", attachments: [],
                   protected: false, has: state.data && state.data.has }, true);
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

  function save() {
    $("editError").hidden = true;
    var v = fieldValues();
    if (!v.name) { showError("Give the template a name."); $("fName").focus(); return; }
    var btn = $("saveBtn");
    var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
    var call;
    if (state.isNew) {
      call = api("POST", "/templates", v);
    } else {
      var t = state.tpl, changes = {};
      if (v.name !== t.name) changes.name = v.name;
      if (v.subject !== (t.subject || "")) changes.subject = v.subject;
      if ((v.categoryId || "") !== (t.categoryId || "")) changes.categoryId = v.categoryId;
      if (v.body !== state.baseBody) changes.body = v.body;
      if (!Object.keys(changes).length) {
        done();
        notice("Nothing to save", "Nothing has changed since the last save.");
        return;
      }
      call = api("PUT", "/templates/" + encodeURIComponent(t.id), { changes: changes });
    }
    call.then(function (t) {
      var wasNew = state.isNew;
      drawTemplate(t, false);
      var qs = new URLSearchParams(location.search); qs.set("id", t.id);
      history.replaceState(null, "", "/shared/template-editor.html?" + qs.toString());
      saved(btn, wasNew ? "Created" : "Saved");
    }).catch(function (err) {
      if (err.status === 401) { showLogin(); return; }
      showError(err.message);
    }).finally(done);
  }

  function leave(then) {
    if (!isDirty()) { then(); return; }
    var m = modal("Leave without saving?");
    m.p("Your changes to this template have not been saved.");
    m.button("Leave without saving", true, function () { m.close(); then(); });
    m.button("Stay here", false, m.close);
    m.dlg.showModal();
  }

  // --- delete ---------------------------------------------------------------------------

  function askDelete() {
    var t = state.tpl;
    if (state.isNew || !t) {
      notice("Nothing to delete", "This template has not been saved yet. Use Back to the list to leave it.");
      return;
    }
    if (t.protected) {
      notice("“" + t.name + "” cannot be deleted", [t.protectedReason,
        "Deleting it would stop those emails. You may change its subject and body instead."]);
      return;
    }
    var m = modal("Delete “" + t.name + "”?");
    m.p("This removes the template from the CRM, for everyone. Email windows stop offering it.");
    m.p("It cannot be undone.", "te__dlg-warn");
    var gone = false;
    var go = m.button("Delete the template", true, function () {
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
        savedThenClose(m, go, "Deleted");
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
      notice("Save the template first", "A file can be attached once the template has been saved. Save it, then attach the file.");
      return;
    }
    $("attachFile").value = "";
    $("attachFile").click();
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
      return api("POST", "/templates/" + encodeURIComponent(state.tpl.id) + "/attachments",
                 { filename: file.name, contentType: file.type || "application/octet-stream", dataBase64: b64 });
    }).then(function (t) {
      state.tpl.attachments = t.attachments; drawAttachments();
      saved(btn, "Attached");
    }).catch(function (err) {
      if (err.status === 401) { showLogin(); return; }
      showError(err.message);
    }).finally(done);
  }

  function removeAttachment(a, btn) {
    var m = modal("Remove “" + a.name + "”?");
    m.p("Emails made from this template will no longer carry this file.");
    var gone = false;
    var go = m.button("Remove the file", true, function () {
      if (gone) { m.close(); return; }
      var done = window.CBMBusy ? CBMBusy.start(go) : function () {};
      api("DELETE", "/templates/" + encodeURIComponent(state.tpl.id) + "/attachments/" + encodeURIComponent(a.id))
        .then(function (t) { gone = true; state.tpl.attachments = t.attachments; drawAttachments(); savedThenClose(m, go, "Removed"); })
        .catch(function (err) { if (err.status === 401) { showLogin(); return; } m.say(err.message, true); })
        .finally(done);
    });
    m.button("Cancel", false, m.close);
    m.dlg.showModal();
  }

  // --- preview --------------------------------------------------------------------------

  function openPreview() {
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
        out.innerHTML = "";
        out.appendChild(el("p", "te__k", "For " + (r.contactName || c.name)));
        var subj = el("p", "te__pv-subject");
        subj.appendChild(el("strong", null, "Subject: ")); subj.appendChild(document.createTextNode(r.subject || "(no subject)"));
        out.appendChild(subj);
        var frame = el("iframe", "te__pv-body");
        frame.setAttribute("sandbox", "");
        frame.setAttribute("title", "The filled template");
        frame.srcdoc = "<!DOCTYPE html><html><head><meta charset='utf-8'><style>body{font:15px/1.5 Roboto,Arial,sans-serif;margin:12px;color:#111827}</style></head><body>" +
          (r.bodyHtml || "") + "</body></html>";
        out.appendChild(frame);
        if ((r.attachments || []).length) {
          out.appendChild(el("p", "te__k", "Attached: " + r.attachments.map(function (a) { return a.name; }).join(", ")));
        }
        if ((r.leftoverTokens || []).length) {
          out.appendChild(el("p", "te__dlg-warn", "Not filled for this contact: " + r.leftoverTokens.join(", ") +
            ". The person or record they name was not found."));
        }
        if ((r.appTokens || []).length) {
          out.appendChild(el("p", "te__k", "Filled when an event email is sent, not here: " + r.appTokens.join(", ") + "."));
        }
      }).catch(function (err) {
        if (err.status === 401) { showLogin(); return; }
        m.say(err.message, true);
      }).finally(done);
    }
    m.button("Close", true, m.close);
    m.dlg.showModal();
    input.focus();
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
      if (isDirty()) { e.preventDefault(); e.returnValue = ""; }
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
    wire();
    try {
      var who = await api("GET", "/session");
      $("whoName").textContent = who.name || who.userName;
    } catch (err) { failed(err); return; }
    api("GET", "/categories").then(drawCategories).catch(function () { /* the filter stays "Any" */ });
    $("listView").hidden = false;
    await loadList();
    var id = params.get("id");
    if (id) openTemplate(id);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
