/* Central services, the Resources tab (prds/158-resources-design-plan.md,
 * task 6): the Committee's review of what chapters submit, the network's
 * resources, their flags and the category list, and the administrator's
 * part, each chapter's monthly limit (RD7) and a person's history (RD5).
 *
 * Five parts, each a grid under the one shared toolbar (UI-31,
 * /shared/gridbar.js), and one page: a submission's or a resource's. Who may
 * do what is the server's to decide (central/resources/review.py); a refusal
 * is shown in its words, and no button is ever disabled or hidden (UI-8).
 *
 * A file opens by an address that expires, asked for at each press and never
 * kept: whoever has it can use it. A typed summary is kept while the page is
 * open (`typed`), whatever is redrawn, and is sent with the decision, so what
 * is approved is what the reviewer read. */
(function () {
  "use strict";

  var CS = window.CS;
  var el = CS.el;
  var API = "/resources";
  function $(id) { return document.getElementById(id); }
  function enc(s) { return encodeURIComponent(s); }

  var PARTS = [["submissions", "Submissions"], ["library", "Network resources"], ["flags", "Flags"],
    ["categories", "Categories"], ["limits", "Administration"]];
  var TYPE_WORDS = { docx: "Word document", pptx: "PowerPoint presentation", xlsx: "Excel workbook", pdf: "PDF file",
    png: "PNG picture", jpg: "JPEG picture", video: "Video", mp4: "Video", txt: "Text file", vtt: "Caption file",
    srt: "Caption file" };
  var AUDIENCE_WORDS = { members: "Members", clients: "Clients", public: "Public" };
  var SUBMISSION_WORDS = { waiting: "Waiting", approved: "Approved", returned: "Returned", declined: "Declined" };
  var FLAG_WORDS = { open: "Open", fixed: "Fixed", not_a_problem: "Not a problem" };
  var TONE = { waiting: "amber", approved: "green", returned: "navy", declined: "grey", published: "green",
    retired: "grey", open: "amber", fixed: "green", not_a_problem: "grey" };
  var COMMITTEE = "This is for the Committee. Ask a central services administrator if you need that role.";

  var over = null;                        // what the person may do, and what waits
  var part = "submissions";
  var page = null;                        // {kind, data}
  var lists = {}, grids = {}, selected = {};
  var typed = {};                         // version id -> {text, base}: a summary not saved yet
  var poll = null;

  // --- words -----------------------------------------------------------------------------

  function word(text, tone) { return el("span", "cs__status cs__status--" + (tone || "navy"), text); }
  function when(stamp) {
    if (!stamp) return "";
    return window.CBMFormat ? CBMFormat.dateTime(stamp) : CS.localTime(stamp);
  }
  function day(stamp) { return stamp ? window.CBMFormat ? CBMFormat.date(stamp) : CS.localTime(stamp) : ""; }
  function money(n) {
    return "$" + Number(n || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  function count(n, one, many) { return n.toLocaleString("en-US") + " " + (n === 1 ? one : many || one + "s"); }
  function size(n) {
    if (!n) return "";
    if (n < 1048576) return Math.max(1, Math.round(n / 1024)) + " KB";
    if (n < 1073741824) return (n / 1048576).toFixed(n < 10485760 ? 1 : 0) + " MB";
    return (n / 1073741824).toFixed(1) + " GB";
  }
  function rating(r) { return r && r.count ? r.average.toFixed(1) + " from " + count(r.count, "rating") : "Not rated"; }
  function button(label, run, main) {
    var b = el("button", "cbm-button" + (main ? "" : " cbm-button--secondary"), label); b.type = "button";
    b.addEventListener("click", function () { run(b); });
    return b;
  }
  /* A success with nothing to decide shows on the button (UI-18). */
  function flash(b, text) {
    var was = b.textContent;
    b.textContent = text + " ✓";
    setTimeout(function () { b.textContent = was; }, 2000);
  }
  function post(path, body) { return CS.api(API + path, { method: "POST", body: body || {} }); }
  function busy(promise) {
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading($("resourcesView"), promise);
    return promise;
  }

  // --- the grids (UI-31: the filters are declared here, drawn by gridbar.js) ----------------

  function uniq(name, key) {
    return (lists[name] || []).map(function (r) { return r[key]; })
      .filter(function (x, i, all) { return x && all.indexOf(x) === i; }).sort();
  }
  function choices(words) { return Object.keys(words).map(function (k) { return { value: k, label: words[k] }; }); }
  function types(name) {
    return function () { return uniq(name, "type").map(function (k) { return { value: k, label: TYPE_WORDS[k] || k }; }); };
  }
  function of(name, key) { return function () { return uniq(name, key); }; }
  function link(text, query, run) {
    var a = el("a", "cs__name", text); a.href = "?view=resources&" + query;
    a.addEventListener("click", function (ev) { ev.preventDefault(); run(); });
    return a;
  }
  var AUDIENCES = { key: "audience", label: "Audience", kind: "several", field: "audience", options: choices(AUDIENCE_WORDS), notSet: false };

  var GRIDS = {
    submissions: { box: "resSubmissions", path: "/submissions", noun: "submission|submissions",
      open: function (r) { openPage("submission", r.id); },
      empty: "No chapter has submitted a resource yet. A submission appears here once a chapter's committee sends one.",
      filters: [
        { key: "status", label: "Status", kind: "several", field: "status", options: choices(SUBMISSION_WORDS), start: ["waiting"],
          none: function (v) { return v.length === 1 && v[0] === "waiting" ? "No submission is waiting for a decision." : ""; } },
        { key: "chapter", label: "Chapter", kind: "several", field: "chapter", address: "resourceChapter", options: of("submissions", "chapter") },
        { key: "type", label: "Type", kind: "several", field: "type", options: types("submissions"), notSet: false },
        AUDIENCES,
        { key: "category", label: "Category", kind: "several", field: "category", options: of("submissions", "category"), notSet: false }],
      cells: function (r) {
        return [[link(r.title, "submission=" + enc(r.id), function () { openPage("submission", r.id); }), r.title.toLowerCase()],
          [r.chapter], [TYPE_WORDS[r.type] || ""], [AUDIENCE_WORDS[r.audience] || ""], [r.category],
          [day(r.submittedAt), r.submittedAt], [r.submittedBy], [word(SUBMISSION_WORDS[r.status], TONE[r.status]), r.status],
          [r.mayDecide ? "You can decide" : r.status === "waiting" ? "Another chapter decides" : r.decidedBy + ", " + day(r.decidedAt)],
          [r.note]];
      } },
    library: { box: "resLibrary", path: "/library", noun: "resource|resources",
      open: function (r) { openPage("resource", r.id); },
      empty: "The network has no resources yet. A chapter's resource becomes one when its submission is approved.",
      filters: [
        { key: "status", label: "Status", kind: "several", field: "status", start: ["published"],
          options: [{ value: "published", label: "Published" }, { value: "retired", label: "Retired" }] },
        { key: "category", label: "Category", kind: "several", field: "category", options: of("library", "category") },
        { key: "type", label: "Type", kind: "several", field: "type", options: types("library") },
        AUDIENCES,
        { key: "chapter", label: "First made by", kind: "several", field: "chapter", address: "resourceChapter", options: of("library", "chapter") }],
      cells: function (r) {
        return [[link(r.title, "resource=" + enc(r.id), function () { openPage("resource", r.id); }), r.title.toLowerCase()],
          [TYPE_WORDS[r.type] || ""], [r.category], [AUDIENCE_WORDS[r.audience]],
          [r.version + (r.draft ? ", next one started" : ""), r.version], [day(r.publishedAt), r.publishedAt],
          [rating(r.rating), r.rating.average], [r.openFlags ? word(String(r.openFlags), "amber") : "None", r.openFlags],
          [r.chapter], [word(r.status === "retired" ? "Retired" : "Published", TONE[r.status]), r.status], [r.description]];
      } },
    flags: { box: "resFlags", path: "/flags", noun: "flag|flags",
      open: function (r) { askFlag(r); },
      empty: "Nobody has flagged a problem with one of the network's resources.",
      filters: [
        { key: "status", label: "Status", kind: "several", field: "status", options: choices(FLAG_WORDS), start: ["open"],
          none: function (v) { return v.length === 1 && v[0] === "open" ? "No flag is waiting for an answer." : ""; } },
        { key: "chapter", label: "Chapter", kind: "several", field: "chapter", address: "resourceChapter", options: of("flags", "chapter") }],
      cells: function (r) {
        return [[link(r.title, "resource=" + enc(r.resourceId), function () { openPage("resource", r.resourceId); }), r.title.toLowerCase()],
          [r.version], [day(r.at), r.at], [raisedBy(r)], [word(FLAG_WORDS[r.status], TONE[r.status]), r.status], [r.note], [r.reply]];
      } },
    categories: { box: "resCategories", path: "/categories", noun: "category|categories",
      open: function (r) { askCategory(r); },
      empty: "No category yet. Every resource needs one, so add the first with Add a category.",
      filters: [
        { key: "status", label: "Status", kind: "several", start: ["offered"],
          options: [{ value: "offered", label: "Offered" }, { value: "retired", label: "Retired" }],
          test: function (r, v) { return CBMGridBar.listOf(v).indexOf(r.retired ? "retired" : "offered") >= 0; } }],
      menu: function () {
        function on(run) { return function () { var c = chosen("categories", "a category"); if (c) run(c); }; }
        return [{ label: "Edit", run: on(askCategory) }, { label: "Move up", run: on(function (c) { moveCategory(c, -1); }) },
          { label: "Move down", run: on(function (c) { moveCategory(c, 1); }) },
          { label: "Retire", run: on(askRetireCategory) }, { label: "Bring back", run: on(askRestoreCategory) }];
      },
      cells: function (r) {
        return [[el("span", "cs__name", r.name), r.name.toLowerCase()], [word(r.retired ? "Retired" : "Offered", r.retired ? "grey" : "green")],
          [String(r.used), r.used], [r.description]];
      } },
    limits: { box: "resLimits", path: "/limits", noun: "chapter|chapters",
      open: function (r) { askLimit(r); },
      empty: "No chapter is listed yet. Add the first on the Chapters tab.",
      cells: function (r) {
        var state = r.limit <= 0 ? ["Off", "grey"] : r.spent >= r.limit ? ["Limit reached", "red"]
          : r.warning ? ["Over 80% used", "amber"] : ["Within the limit", "green"];
        return [[el("span", "cs__name", r.name), r.name.toLowerCase()],
          [money(r.limit) + (r.own ? "" : " (starting limit)"), r.limit], [money(r.spent), r.spent], [word(state[0], state[1])],
          [r.changedAt ? when(r.changedAt) + " by " + r.changedBy : "Never", r.changedAt || ""]];
      } },
  };
  function raisedBy(f) { return (f.personKind === "client" ? "A client of " : "A member of ") + (f.chapter || "a chapter no longer listed"); }

  function ensureGrid(name) {
    var g = GRIDS[name];
    if (!grids[name]) grids[name] = CBMGrid.enhance($(g.box + "Grid"), { key: "central.resources." + name, fit: true, toolbar: {
      host: $(g.box + "Bar"), noun: g.noun, filters: g.filters || [], actions: $(g.box + "Actions"), empty: g.empty,
      menu: g.menu ? { label: "Other Actions", items: g.menu } : undefined,
      onChange: function () { drawGrid(name); } } });
    return grids[name];
  }
  function drawGrid(name) {
    var g = GRIDS[name], grid = ensureGrid(name), body = $(g.box + "Rows"), all = lists[name] || [];
    body.innerHTML = "";
    all.forEach(function (r) {
      if (!grid.bar.test(r)) return;
      var tr = el("tr"); tr.dataset.id = r.id;
      if (r.id === selected[name]) tr.classList.add("is-selected");
      g.cells(r).forEach(function (c) { CS.cell(tr, c[0], c.length > 1 ? c[1] == null ? "" : c[1] : null); });
      tr.addEventListener("click", function () { choose(name, r.id); });
      tr.addEventListener("dblclick", function () { choose(name, r.id); g.open(r); });
      body.appendChild(tr);
    });
    var shown = grid.bar.prune(body);
    grid.refresh();
    grid.bar.drawn({ shown: shown, total: all.length, tbody: body });
  }
  function choose(name, id) {
    selected[name] = id;
    $(GRIDS[name].box + "Rows").querySelectorAll("tr").forEach(function (tr) { tr.classList.toggle("is-selected", tr.dataset.id === id); });
  }
  function chosen(name, what) {
    var r = (lists[name] || []).filter(function (x) { return x.id === selected[name]; })[0];
    if (!r) CS.message("Choose " + what, "Choose " + what + " in the list first: click its row.");
    return r;
  }
  function took(name, d) {
    lists[name] = d[name === "library" ? "resources" : name === "limits" ? "chapters" : name];
    if (name === "limits") lists.starting = d.starting;
  }
  function loadList(name) {
    var loading = Promise.all([CS.api(API + GRIDS[name].path), ensureGrid(name).bar.ready]).then(function (got) {
      took(name, got[0]); drawGrid(name);
    });
    return busy(loading).catch(function (e) {
      if (e.status === 401) return CS.showLogin(e.message);
      CS.message("The list could not load", e.message);
    });
  }

  // --- the parts ----------------------------------------------------------------------------

  function may(name) { return name === "limits" ? over.mayAdminister : over.mayReview; }
  function drawTabs() {
    var nav = $("resTabs"); nav.innerHTML = "";
    PARTS.forEach(function (p) {
      var b = el("button", "cs__tab", p[1]); b.type = "button"; b.setAttribute("role", "tab");
      b.setAttribute("aria-selected", p[0] === part ? "true" : "false");
      var n = p[0] === "submissions" ? over.waiting : p[0] === "flags" ? over.openFlags : 0;
      if (n) { b.appendChild(document.createTextNode(" ")); b.appendChild(word(n + (p[0] === "flags" ? " open" : " waiting"), "amber")); }
      b.addEventListener("click", function () { showPart(p[0]); });
      nav.appendChild(b);
    });
    // In a narrow window both rows of tabs scroll: the open ones stay in sight (UI-35).
    [$("tabResources"), nav.querySelector("[aria-selected=true]")].forEach(function (b) {
      if (b) b.parentNode.scrollLeft = Math.max(0, b.offsetLeft - b.parentNode.offsetLeft + b.offsetWidth - b.parentNode.clientWidth);
    });
  }
  /* What waits is counted again after every decision. */
  function recount() {
    return CS.api(API).then(function (d) { over = d; drawTabs(); }, function () {});
  }
  function address(query) { return location.pathname + "?view=resources" + (query ? "&" + query : ""); }
  function hideAll() {
    clearTimeout(poll); poll = null;
    PARTS.forEach(function (p) { $(GRIDS[p[0]].box + "Part").hidden = true; });
    $("resPage").hidden = true;
  }
  function showPart(name, noPush) {
    if (!may(name)) {
      CS.message(PARTS.filter(function (p) { return p[0] === name; })[0][1], name === "limits"
        ? "This is for central services administrators. Ask one of them if you need it." : COMMITTEE);
      return Promise.resolve();
    }
    part = name; page = null;
    hideAll(); drawTabs();
    $(GRIDS[name].box + "Part").hidden = false;
    if (!noPush) history.pushState({}, "", address("part=" + name));
    document.title = PARTS.filter(function (p) { return p[0] === name; })[0][1] + " · Resources · Central services";
    return loadList(name);
  }

  // --- one page: a submission or a resource ---------------------------------------------------

  function pathOf() { return page.kind === "submission" ? "/submissions/" + enc(page.data.id) : "/library/" + enc(page.data.id); }
  function openPage(kind, id, noPush) {
    var loading = CS.api(API + (kind === "submission" ? "/submissions/" : "/library/") + enc(id)).then(function (d) {
      page = { kind: kind, data: d[kind], from: part };
      if (!noPush) history.pushState({}, "", address(kind + "=" + enc(id)));
      drawPage(); window.scrollTo(0, 0);
    });
    return busy(loading).catch(function (e) {
      if (e.status === 401) return CS.showLogin(e.message);
      CS.message(kind === "submission" ? "The submission could not open" : "The resource could not open", e.message);
      if (noPush && !page) return showPart(over.mayReview ? "submissions" : "limits", true);
    });
  }
  function redraw(data) { page.data = data; drawPage(); }
  function drawPage() {
    hideAll();
    part = page.kind === "submission" ? "submissions" : page.from === "flags" ? "flags" : "library";
    drawTabs();
    var host = $("resPage"); host.innerHTML = ""; host.hidden = false;
    document.title = page.data.title + " · Resources · Central services";
    if (page.kind === "submission") drawSubmission(host, page.data); else drawResource(host, page.data);
    watch();
  }

  function bar(host, title, state, buttons, menu) {
    var b = el("div", "cs__bar");
    var names = { submissions: "Submissions", library: "Network resources", flags: "Flags" };
    b.appendChild(button("← Back to " + names[part], function () { showPart(part); }));
    var h = el("h2", "cs__title"); h.appendChild(el("span", null, title)); h.appendChild(state); b.appendChild(h);
    b.appendChild(el("span", "cs__spacer"));
    buttons.forEach(function (x) { b.appendChild(x); });
    if (menu) {
      // The shared drop-down, which the arrow keys move through (UI-34).
      var d = CBMDropMenu.shell("Other Actions", "resPageMenu", function (ul) {
        ul.innerHTML = ""; menu.forEach(function (x) { CBMDropMenu.item(d, x.label, x.run); });
      });
      d.wrap.classList.add("cbm-bar__other"); d.btn.classList.add("cbm-bar__btn"); d.menu.classList.add("cbm-drop__menu--right");
      b.appendChild(d.wrap);
    }
    host.appendChild(b);
  }
  function panel(host, title, wide) {
    var p = el("section", "cbm-panel cs__panel" + (wide ? " cs__panel--wide" : ""));
    var head = el("div", "cbm-panel__head"); head.appendChild(el("h3", "cbm-panel__title", title)); p.appendChild(head);
    var body = el("div", "rs__body"); p.appendChild(body); host.appendChild(p);
    return body;
  }
  function facts(body, rows) {
    var dl = el("dl", "cs__facts rs__facts");
    rows.forEach(function (r) {
      dl.appendChild(el("dt", null, r[0]));
      var dd = el("dd", r[1] ? null : "cs__notset");
      if (r[1] instanceof Node) dd.appendChild(r[1]); else dd.textContent = r[1] || "Not set";
      dl.appendChild(dd);
    });
    body.appendChild(dl);
  }
  function text(body, words, empty) {
    body.appendChild(el("p", words ? "rs__text" : "cs__muted", words || empty));
  }

  function drawSubmission(host, s) {
    var v = s.version;
    bar(host, s.title, word(SUBMISSION_WORDS[s.status], TONE[s.status]), [
      button("Approve", function () { decide("approve"); }, true),
      button("Return with a note", function () { decide("return"); }),
      button("Decline", function () { decide("decline"); })]);
    host.appendChild(el("p", "cs__facts-line", "Submitted by " + (s.submittedBy || "a member") + " of " + (s.chapter || "a chapter no longer listed")
      + " on " + when(s.submittedAt)));
    if (s.status === "waiting" && s.ownChapter) {
      host.appendChild(el("p", "cs__note", "Your own chapter submitted this resource, so a Committee member of another chapter decides it. You can read it here."));
    }
    if (s.status !== "waiting") {
      var done = panel(host, "The decision", true);
      facts(done, [["Decision", word(SUBMISSION_WORDS[s.status], TONE[s.status])],
        ["Decided by", s.decidedBy + (s.decidedByChapter ? " of " + s.decidedByChapter : "")], ["Decided on", when(s.decidedAt)],
        ["Note to the chapter", s.decisionNote || "None"]]);
      if (s.status === "approved") {
        var row = el("div", "rs__buttons"); done.appendChild(row);
        row.appendChild(button("Open the network's resource", function () { openPage("resource", s.resourceId); }));
      } else {
        text(done, "The resource belongs to " + s.chapter + " again, so its file and summary are no longer shown here. The chapter may change it and submit it again.");
      }
    }
    if (v) {
      if (s.status === "waiting" && v.noTranscript) noTranscript(host, "Watch the video before you approve it, or return it and ask for a transcript.");
      var two = el("div", "cs__panels rs__panels"); host.appendChild(two);
      if (s.status === "waiting") drawFiles(panel(two, v.type === "video" ? "The video" : "The file"), v, false);
      facts(panel(two, "The resource"), [["Audience", AUDIENCE_WORDS[s.audience]], ["Category", s.category],
        ["In the chapter", s.inUse ? "Published there" + (s.rating.count ? ", rated " + rating(s.rating) : "") : s.status === "waiting" ? "Not published there yet" : "The network's now"],
        ["The chapter's note", s.note || "None"], ["What changed", v.changeNote]]);
      text(panel(two, "Description"), s.description, "No description.");
      if (s.status === "waiting") drawSummary(panel(host, "Summary", true), v, s.ownChapter);
    }
    if (s.earlier.length) history_(panel(host, "Earlier versions in the chapter", true), s.earlier);
    if (s.decisions.length) {
      var ul = el("ul", "cs__revlist"); panel(host, "Earlier decisions on this resource", true).appendChild(ul);
      s.decisions.forEach(function (d) {
        var li = el("li"); li.appendChild(word(SUBMISSION_WORDS[d.status], TONE[d.status]));
        li.appendChild(el("div", "cs__revline", when(d.decidedAt) + " by " + d.decidedBy + (d.decidedByChapter ? " of " + d.decidedByChapter : "")));
        if (d.decisionNote) li.appendChild(el("div", null, d.decisionNote));
        ul.appendChild(li);
      });
    }
  }
  function noTranscript(host, what) {
    host.appendChild(el("p", "cs__note rs__warn", "This video has no transcript. A draft summary can be made from its description alone, and a person who cannot hear the video has nothing to read. " + what));
  }
  function history_(body, versions) {
    var ul = el("ul", "cs__revlist"); body.appendChild(ul);
    versions.forEach(function (v) {
      var li = el("li"); li.appendChild(el("div", "cs__name", "Version " + v.number + (v.id && v.id === page.data.currentVersionId ? " (current)" : "")));
      li.appendChild(el("div", "cs__revline", when(v.publishedAt) + (v.approvedBy ? " by " + v.approvedBy : "")));
      li.appendChild(el("div", "rs__pre", v.changeNote));
      if (v.id) {
        var row = el("div", "rs__buttons"); li.appendChild(row);
        row.appendChild(openButton(v, "main"));
        if (v.files.some(function (f) { return f.role === "transcript"; })) row.appendChild(openButton(v, "transcript"));
      }
      ul.appendChild(li);
    });
  }

  // --- the file, opened by an address that expires (RD2) --------------------------------------

  function openButton(v, role) {
    var label = role === "transcript" ? "Open the transcript" : v.type === "video" ? "Play the video" : "Open the file";
    return button(label, function (b) { openFile(v, role, b); });
  }
  async function openFile(v, role, b) {
    try {
      var got = (await post(pathOf() + "/open", { versionId: v.id, role: role })).secretLink;
      if (got.play && !got.site) return play(got.url);
      // A new tab: a file saves from it, and what is typed here is safe
      // whatever the storage answers.
      var a = el("a"); a.href = got.url; a.target = "_blank"; a.rel = "noopener noreferrer";
      document.body.appendChild(a); a.click(); a.remove();
      flash(b, "Opened");
    } catch (e) { CS.failed(e); }
  }
  function play(url) {
    var m = CS.modal(page.data.title);
    var video = el("video", "rs__video"); video.controls = true; video.src = url;
    video.addEventListener("error", function () { if (video.isConnected) m.say("The video could not be played. Close this window and press Play the video again."); });
    m.body.appendChild(video);
    m.dlg.addEventListener("close", function () { video.pause(); video.removeAttribute("src"); video.load(); });
    m.button("Close", "close", m.close);
    m.show(); video.focus();
  }

  var FILE_STATE = { passed: ["Checked", "green"], waiting: ["Being checked", "amber"], uploading: ["Not arrived", "amber"], refused: ["Refused", "red"] };
  /* The version's file and, for a video, its transcript. `mine`: a draft of
   * the Committee's own, whose files it sends and removes. */
  function drawFiles(body, v, mine) {
    body.innerHTML = "";
    function one(role, name, missing) {
      var f = v.files.filter(function (x) { return x.role === role; })[0];
      var box = el("div", "rs__file"), line = el("p", "rs__fileline"); box.appendChild(line);
      line.appendChild(el("span", "rs__filename", name));
      if (role === "main" && v.videoUrl) {
        line.appendChild(el("span", null, v.videoUrl));
        line.appendChild(word("On a public website", "navy"));
      } else if (f) {
        line.appendChild(el("span", null, f.type === "video" ? size(f.size) : (TYPE_WORDS[f.type] || "File") + ", " + size(f.size)));
        line.appendChild(word(FILE_STATE[f.state][0], FILE_STATE[f.state][1]));
      } else line.appendChild(word(missing, "amber"));
      if (f && f.state === "refused") box.appendChild(el("p", "rs__refused", f.message));
      if (f && f.state === "waiting") box.appendChild(el("p", "cs__muted", "The check takes a minute or two. This page shows the result by itself."));
      if (f && f.state === "uploading") box.appendChild(el("p", "cs__muted", "The sending was started and did not finish. Send the file again."));
      var row = el("div", "rs__buttons"); box.appendChild(row);
      if (f || role === "main") row.appendChild(openButton(v, role));
      if (mine) {
        var what = role === "transcript" ? "transcript" : "file";
        if (role === "main" && v.videoUrl) row.appendChild(button("Change the address", function () { askNote(v); }));
        else row.appendChild(button((f ? "Replace the " : "Send the ") + what, function () { askFile(v, role); }));
        if (f) row.appendChild(button("Remove the " + what, function () { askRemoveFile(v, f, what); }));
      }
      body.appendChild(box);
    }
    one("main", v.type === "video" ? "Video" : "File", "No file yet");
    if (v.type === "video" || v.files.some(function (f) { return f.role === "transcript"; })) one("transcript", "Transcript", "None");
    var stored = v.files.some(function (f) { return f.state === "passed"; });
    if (stored) body.appendChild(el("p", "cs__muted", "Each press makes a new link, and what you open is recorded. A link works for "
      + count(over.fileMinutes, "minute") + (v.type === "video" ? ", or " + count(over.videoHours, "hour") + " for a video." : ".")));
  }

  /* The page looks again while a file waits for its check, and redraws the
   * files alone, so nothing typed is touched. */
  function watch() {
    clearTimeout(poll); poll = null;
    var d = page && page.kind === "resource" && page.data.drafts[0];
    if (!d || !d.files.some(function (f) { return f.state === "waiting"; })) return;
    var at = page;
    poll = setTimeout(async function () {
      try {
        var got = (await CS.api(API + pathOf())).resource;
        if (page !== at) return;
        var now = got.drafts[0];
        if (now && now.id === d.id && at.files) {
          if (JSON.stringify(now.files) !== JSON.stringify(d.files)) { d.files = now.files; drawFiles(at.files, d, true); }
        }
      } catch (e) { if (e.status === 401) return CS.showLogin(e.message); }
      if (page === at) watch();
    }, 5000);
  }

  // --- the summary (RS11) ---------------------------------------------------------------------

  function current(v) { return typed[v.id] ? typed[v.id].text : v.summary; }
  /* What a decision sends: the text on the screen, and the one it began from. */
  function withSummary(v, more) {
    var out = { summary: current(v), basedOn: typed[v.id] ? typed[v.id].base : v.summary };
    Object.keys(more || {}).forEach(function (k) { out[k] = more[k]; });
    return out;
  }
  function drawSummary(body, v, readOnly) {
    var state = el("p", "rs__state"); body.appendChild(state);
    var ta = el("textarea", "cs__ta rs__summary"); ta.rows = 7; ta.value = current(v); ta.maxLength = 10000;
    ta.setAttribute("aria-label", "Summary"); ta.readOnly = !!readOnly;
    function say() {
      state.innerHTML = "";
      if (typed[v.id]) state.appendChild(word("Not saved yet. Saving, approving or publishing keeps it.", "amber"));
      else if (!v.summary) state.appendChild(word("No summary yet", "amber"));
      else if (v.summarySource === "assistant") state.appendChild(word("Claude's draft. Read it and correct it first.", "amber"));
      else state.appendChild(word("Written or corrected by a person", "green"));
    }
    ta.addEventListener("input", function () {
      if (ta.value === v.summary) delete typed[v.id];
      else typed[v.id] = { text: ta.value, base: typed[v.id] ? typed[v.id].base : v.summary };
      say();
    });
    function took(got) {
      v.summary = got.summary; delete typed[v.id];
      ta.value = v.summary;
    }
    say();
    body.appendChild(ta);
    body.appendChild(el("small", "cs__fhelp rs__help", "People and the assistant find the resource by this text. Say what is in it and whom it suits."));
    var row = el("div", "rs__buttons"); body.appendChild(row);
    row.appendChild(button("Save the summary", async function (b) {
      try {
        var before = v.summary, got = await post(summaryPath(v), withSummary(v));
        took(got); if (before !== got.summary) v.summarySource = got.summary ? "person" : "";
        say(); flash(b, "Saved");
      } catch (e) { CS.failed(e); }
    }));
    row.appendChild(button("Draft with Claude", async function () {
      if (current(v).trim() && !readOnly) {
        CS.message("There is a summary already", "Claude drafts a summary only where there is none. To have a draft, clear the text and save it, then press Draft with Claude again.");
        return;
      }
      try {
        var got = await post(summaryPath(v), { draft: true });
        if (got.summary) { took(got); if (got.drafted) v.summarySource = "assistant"; say(); }
        if (got.message) CS.message(got.drafted ? "The draft is ready" : "No draft was written", got.message);
      } catch (e) {
        if (e.status !== 504 && e.status !== 524) return CS.failed(e);
        CS.message("The draft is not here yet", "It is taking longer than usual. Press Draft with Claude again in a minute or two: a finished draft is kept and will be shown. You can also write the summary by hand.");
      }
    }));
  }
  function summaryPath(v) { return page.kind === "submission" ? pathOf() + "/summary" : versionPath(v) + "/summary"; }
  function versionPath(v) { return pathOf() + "/versions/" + enc(v.id); }

  // --- deciding a submission (RS4, RS16) --------------------------------------------------------

  var CLOSED = "This submission has already been decided.";
  var OWN = "Your own chapter submitted this resource, so a Committee member of another chapter decides it.";
  function note(m, label, help, required) {
    var ta = el("textarea", "cs__ta"); ta.rows = 4; ta.maxLength = 2000;
    CS.field(m.body, label, ta, help, required);
    return ta;
  }
  /* A short field keeps the width of what it holds (UI-28). */
  function short(m, label, control, help, required) {
    var row = el("div", "cs__frow"); m.body.appendChild(row);
    return CS.field(row, label, control, help, required);
  }
  /* The keyboard goes to the first field, whatever kind it is (UI-34). */
  function show_(m) { m.show(); var f = m.body.querySelector("input, select, textarea"); if (f) f.focus(); }
  /* A pop-up with one main action. A refusal is said in its foot. */
  function dialog(title, compact, label, run) {
    var m = CS.modal(title, compact);
    m.ready = function () {
      m.button(label, "main", async function () { m.say(""); try { await run(m); } catch (e) { CS.failed(e, m); } });
      m.button("Cancel", "close", m.close);
      show_(m);
    };
    return m;
  }
  var DECIDE = {
    approve: ["Approve", "Approve", "The resource becomes the whole network's. Every chapter can use it from this moment, and the chapter that made it can no longer change it.",
      "Note to the chapter", "The chapter sees it with the decision."],
    return: ["Return with a note", "Return to the chapter", "The resource goes back to the chapter, which can change it and submit it again.",
      "What the chapter needs to change", "The chapter sees it with the decision."],
    decline: ["Decline", "Decline", "The resource stays the chapter's own and does not become the network's.",
      "Why it is declined", "The chapter sees it with the decision."] };
  function decide(what) {
    var s = page.data, w = DECIDE[what];
    if (s.status !== "waiting") { CS.message(w[0], CLOSED); return; }
    if (s.ownChapter) { CS.message(w[0], OWN); return; }
    if (what === "approve" && !current(s.version).trim()) {
      CS.message("Write the summary first", "Members, clients and the assistant find the resource by its summary. Write one, or press Draft with Claude, then approve.");
      return;
    }
    var m = dialog(w[0] + ": " + s.title, true, w[1], async function () {
      if (what !== "approve" && !ta.value.trim()) { m.say("Write the note first: the chapter needs the reason."); return; }
      var body = { note: ta.value };
      var got = await post(pathOf() + "/" + what, what === "approve" ? withSummary(s.version, body) : body);
      if (s.version) delete typed[s.version.id];
      m.close(); redraw(got.submission); recount();
    });
    m.body.appendChild(el("p", null, w[2]));
    if (what === "approve" && s.version.noTranscript) m.body.appendChild(el("p", null, "This video has no transcript."));
    var ta = note(m, w[3], w[4], what !== "approve");
    m.ready();
  }

  // --- one of the network's resources (RS5) ----------------------------------------------------

  function drawResource(host, r) {
    var d = r.drafts[0], retired = r.status === "retired";
    var publish = button("Publish the revision", function () { askPublish(d); }, !!d);
    var prepare = button("Prepare a revision", function () { askRevision(); }, !d);
    bar(host, r.title, word(retired ? "Retired" : "Published", TONE[r.status]), d ? [publish, prepare] : [prepare, publish], [
      { label: "Edit the details", run: askEdit }, { label: "Retire the resource", run: askRetire }]);
    host.appendChild(el("p", "cs__facts-line", "Version " + r.version + ", published " + when(r.publishedAt) + ". First made by "
      + (r.chapter || "a chapter no longer listed") + "."));
    if (retired) host.appendChild(el("p", "cs__note", "Retired on " + when(r.retiredAt) + " by " + r.retiredBy + ". It is in no chapter's list, and its versions are kept."));
    if (d) {
      host.appendChild(el("h3", "rs__part", "The next version, not published yet"));
      if (d.noTranscript) noTranscript(host, "Send one below if you can.");
      var two = el("div", "cs__panels rs__panels"); host.appendChild(two);
      page.files = panel(two, d.type === "video" ? "The new video" : "The new file"); drawFiles(page.files, d, true);
      var what = panel(two, "What changes"); text(what, d.changeNote);
      what.appendChild(el("p", "cs__muted", "Started by " + d.createdBy + " on " + when(d.createdAt)));
      var row = el("div", "rs__buttons"); what.appendChild(row);
      row.appendChild(button("Change this text", function () { askNote(d); }));
      drawSummary(panel(host, "Summary of the new version", true), d);
      host.appendChild(el("h3", "rs__part", "What every chapter shows now"));
    }
    var now = el("div", "cs__panels rs__panels"); host.appendChild(now);
    var v = r.versions.filter(function (x) { return x.id === r.currentVersionId; })[0];
    facts(panel(now, "Details"), [["Audience", AUDIENCE_WORDS[r.audience]], ["Category", r.category], ["Rating", rating(r.rating)]]);
    if (v) drawFiles(panel(now, v.type === "video" ? "The video" : "The file"), v, false);
    text(panel(now, "Description"), r.description, "No description.");
    text(panel(now, "Summary"), r.summary, "No summary.");
    if (r.flags.length) {
      var ul = el("ul", "cs__revlist"); panel(host, "Flags", true).appendChild(ul);
      r.flags.forEach(function (f) {
        var li = el("li"); li.appendChild(word(FLAG_WORDS[f.status], TONE[f.status]));
        li.appendChild(el("div", "cs__revline", raisedBy(f) + " on " + when(f.at) + ", about version " + f.version));
        li.appendChild(el("div", "rs__pre", f.note));
        if (f.reply) li.appendChild(el("div", "cs__revline", "Reply: " + f.reply));
        if (f.status === "open") { var row = el("div", "rs__buttons"); row.appendChild(button("Answer the flag", function () { askFlag(f); })); li.appendChild(row); }
        ul.appendChild(li);
      });
    }
    history_(panel(host, "Versions", true), r.versions);
  }
  function reload(got) { redraw(got.resource); }
  function act(path, body, m) { return post(path, body).then(function (got) { m.close(); reload(got); }); }

  function askRevision() {
    var r = page.data;
    if (r.status === "retired") { CS.message("Prepare a revision", "This resource is retired, so it takes no new version."); return; }
    if (r.drafts.length) { CS.message("Prepare a revision", "The next version is already started and is shown on this page. Change that one, or publish it first."); return; }
    var m = dialog("Prepare a revision", true, "Start the revision", async function () {
      if (!ta.value.trim()) { m.say("Write what changes first."); return; }
      await act(pathOf() + "/versions", { changeNote: ta.value, videoUrl: url.value }, m);
    });
    m.body.appendChild(el("p", null, "The new version is seen only here until you publish it. You send its file in the next step."));
    var ta = note(m, "What changes in this version", "Everyone who can see the resource can read it.", true);
    var url = short(m, "Address of a public video", CS.input("", 50), "Only for a video on a public website, such as https://www.youtube.com/watch?v=…. Leave it empty to send a file.");
    m.ready();
  }
  function askNote(v) {
    var m = dialog("What changes in this version", true, "Save", async function () {
      if (!ta.value.trim()) { m.say("Write what changes first."); return; }
      await act(versionPath(v) + "/edit", { changeNote: ta.value, videoUrl: url ? url.value : "" }, m);
    });
    var ta = note(m, "What changes", "Everyone who can see the resource can read it.", true); ta.value = v.changeNote;
    var url = v.videoUrl ? short(m, "Address of the video", CS.input(v.videoUrl, 50), "", true) : null;
    m.ready();
  }

  function askFile(v, role) {
    var transcript = role === "transcript";
    var exts = Object.keys(over.types).filter(function (k) { return (over.transcripts.indexOf(over.types[k]) >= 0) === transcript; });
    var sending = null;
    var m = dialog(transcript ? "Send the transcript" : "Send the file", true, transcript ? "Send the transcript" : "Send the file", async function () {
      if (sending) { m.say("The file is still being sent. Wait for it to finish, or press Cancel to stop."); return; }
      var f = pick.files[0];
      if (!f) { m.say("Choose a file first."); return; }
      var ext = f.name.split(".").pop().toLowerCase(), kind = over.types[ext === "jpeg" ? "jpg" : ext];
      if (exts.indexOf(ext === "jpeg" ? "jpg" : ext) < 0) {
        m.say(transcript ? "A transcript is a text or caption file: .txt, .vtt or .srt."
          : "This type of file is not accepted. Use a Word, PowerPoint, Excel or PDF file, a PNG or JPEG picture, or an MP4 video.");
        return;
      }
      sending = new XMLHttpRequest();
      try {
        var up = (await post(versionPath(v) + "/upload", { contentType: kind, size: f.size, role: role })).secretUpload;
        await send(sending, up, f, bar_);
        await act(versionPath(v) + "/uploaded", { fileId: up.fileId }, m);
      } finally { sending = null; bar_.hidden = true; }
    });
    var pick = el("input"); pick.type = "file";
    pick.accept = exts.map(function (k) { return "." + k; }).concat(transcript ? [] : [".jpeg"]).join(",");
    short(m, transcript ? "Transcript" : "File", pick, transcript ? "A text or caption file: .txt, .vtt or .srt."
      : "A Word, PowerPoint, Excel or PDF file, a PNG or JPEG picture, or an MP4 video. A file with macros or other files inside is refused.", true);
    var bar_ = el("div", "rs__progress"); bar_.hidden = true; bar_.setAttribute("role", "status"); m.body.appendChild(bar_);
    m.dlg.addEventListener("close", function () { if (sending) sending.abort(); });
    m.ready();
  }
  /* Straight to the storage, never through an application (RD2). */
  function send(x, up, f, box) {
    return new Promise(function (ok, no) {
      var meter = el("progress"), words = el("span"); meter.max = 100; meter.value = 0;
      box.innerHTML = ""; box.appendChild(meter); box.appendChild(words); box.hidden = false;
      function failed() { no(new Error("The file could not be sent. Check your connection and send it again.")); }
      x.open("PUT", up.url);
      Object.keys(up.headers).forEach(function (k) { x.setRequestHeader(k, up.headers[k]); });
      x.upload.addEventListener("progress", function (ev) {
        if (!ev.lengthComputable) return;
        meter.value = Math.round(100 * ev.loaded / ev.total); words.textContent = meter.value + "% sent";
      });
      x.addEventListener("load", function () { if (x.status >= 200 && x.status < 300) ok(); else failed(); });
      x.addEventListener("error", failed);
      x.addEventListener("abort", function () { no(new Error("The sending was stopped.")); });
      x.send(f);
    });
  }
  function askRemoveFile(v, f, what) {
    var m = dialog("Remove the " + what, true, "Remove the " + what, function () {
      return act(versionPath(v) + "/remove-file", { fileId: f.id }, m);
    });
    m.body.appendChild(el("p", null, "Remove the " + what + " from the new version? It is deleted and must be sent again if it is needed. The published version is not touched."));
    m.ready();
  }
  function askPublish(d) {
    if (!d) { CS.message("Publish the revision", "No new version is started. Press Prepare a revision first."); return; }
    var waits = d.files.filter(function (f) { return f.state !== "passed"; })[0];
    if (waits) {
      var name = waits.role === "transcript" ? "transcript" : "file";
      CS.message("Publish the revision", waits.state === "waiting" ? "The " + name + " is still being checked. Publish once it reads Checked."
        : waits.state === "refused" ? "The " + name + " was refused. Replace it or remove it, then publish." : "The " + name + " has not arrived. Send it again or remove it, then publish.");
      return;
    }
    if (!d.videoUrl && !d.files.some(function (f) { return f.role === "main"; })) { CS.message("Publish the revision", "The new version has no file yet. Press Send the file first."); return; }
    if (!current(d).trim()) { CS.message("Write the summary first", "Members, clients and the assistant find the resource by its summary. Write one, or press Draft with Claude, then publish."); return; }
    var m = dialog("Publish the revision", true, "Publish the revision", async function () {
      await act(versionPath(d) + "/publish", withSummary(d), m); delete typed[d.id];
    });
    m.body.appendChild(el("p", null, "Every chapter shows the new version from this moment. The version before it is kept, and members can still open it."));
    if (d.noTranscript) m.body.appendChild(el("p", null, "This video has no transcript."));
    m.ready();
  }

  async function askEdit() {
    var r = page.data;
    if (r.status === "retired") { CS.message("Edit the details", "This resource is retired, so its details are kept as they are."); return; }
    var offered;
    try { offered = (await CS.api(API + "/categories")).categories.filter(function (c) { return !c.retired; }); } catch (e) { return CS.failed(e); }
    var m = CS.modal("Edit " + r.title);
    var title = CS.field(m.body, "Title", CS.input(r.title, 60), "", true); title.maxLength = 200;
    var desc = el("textarea", "cs__ta"); desc.rows = 7; desc.value = r.description; desc.maxLength = 5000;
    CS.field(m.body, "Description", desc, "Members and clients read it to choose.", true);
    var row = el("div", "cs__frow"); m.body.appendChild(row);
    var cat = el("select");
    if (!offered.some(function (c) { return c.id === r.categoryId; })) { var o = el("option", null, (r.category || "None") + (r.category ? " (retired)" : "")); o.value = r.categoryId; cat.appendChild(o); }
    offered.forEach(function (c) { var o = el("option", null, c.name); o.value = c.id; cat.appendChild(o); });
    cat.value = r.categoryId; CS.field(row, "Category", cat, "", true);
    var aud = el("select");
    Object.keys(AUDIENCE_WORDS).forEach(function (k) { var o = el("option", null, AUDIENCE_WORDS[k]); o.value = k; aud.appendChild(o); });
    aud.value = r.audience;
    CS.field(row, "Audience", aud, "Clients opens it to every chapter's clients as well as members. Public also lets a chapter list it on its website.", true);
    function changes() {
      var out = {};
      if (title.value.trim() !== r.title) out.title = title.value;
      if (desc.value.trim() !== r.description) out.description = desc.value;
      if (cat.value !== r.categoryId) out.categoryId = cat.value;
      if (aud.value !== r.audience) out.audience = aud.value;
      return out;
    }
    m.button("Save", "main", async function () {
      m.say("");
      if (!Object.keys(changes()).length) { m.close(); return; }
      try { await act(pathOf() + "/edit", changes(), m); } catch (e) { CS.failed(e, m); }
    });
    var armed = false;
    var cancel = m.button("Cancel", "close", function () {
      if (armed || !Object.keys(changes()).length) { m.close(); return; }
      armed = true; m.say("Discard your changes? Press Cancel again to discard them, or Save to keep them.");
    });
    m.dlg.addEventListener("cancel", function (ev) { if (Object.keys(changes()).length) { ev.preventDefault(); cancel.click(); } });
    m.show();
  }
  function askRetire() {
    var r = page.data;
    if (r.status === "retired") { CS.message("Retire the resource", "This resource is already retired."); return; }
    var m = dialog("Retire " + r.title, true, "Retire the resource", function () { return act(pathOf() + "/retire", {}, m).then(recount); });
    m.body.appendChild(el("p", null, "It leaves every chapter's list and every client's page at once, and nobody can open it from there. Nothing is deleted: its versions, ratings and history stay here. It cannot be brought back from this page."));
    m.ready();
  }

  // --- flags (RS17) -----------------------------------------------------------------------------

  function askFlag(f) {
    if (f.status !== "open") { CS.message("Answer the flag", "This flag has already been answered: " + FLAG_WORDS[f.status] + ". " + f.reply); return; }
    var m = dialog("A flag on " + f.title, true, "Send the answer", async function () {
      var picked = m.body.querySelector("input[name=rs-flag]:checked");
      if (!picked) { m.say("Choose Fixed or Not a problem first."); return; }
      if (!ta.value.trim()) { m.say("Write the reply first."); return; }
      await post("/flags/" + enc(f.id) + "/decide", { status: picked.value, reply: ta.value });
      m.close(); recount();
      if (page) openPage("resource", f.resourceId, true); else loadList("flags");
    });
    var qa = el("div"); m.body.appendChild(qa);
    qa.appendChild(el("p", "cs__q", raisedBy(f) + " on " + when(f.at) + ", about version " + f.version));
    qa.appendChild(el("p", "cs__a", f.note));
    var row = el("div", "cs__moves"); row.setAttribute("role", "radiogroup"); row.setAttribute("aria-label", "Answer"); m.body.appendChild(row);
    [["fixed", "Fixed"], ["not_a_problem", "Not a problem"]].forEach(function (x) { row.appendChild(radio("rs-flag", x[0], x[1])); });
    var ta = note(m, "Reply", "The person who raised the flag reads it.", true);
    m.ready();
  }
  function radio(name, value, label, on) {
    var l = el("label", "cs__move"), i = el("input"); i.type = "radio"; i.name = name; i.value = value; i.checked = !!on;
    l.appendChild(i); l.appendChild(document.createTextNode(" " + label));
    return l;
  }

  // --- categories (RS10) --------------------------------------------------------------------------

  function categoryAct(path, body, m) {
    return post("/categories" + path, body).then(function (d) { if (m) m.close(); took("categories", d); drawGrid("categories"); });
  }
  function askCategory(c) {
    var m = dialog(c ? "Edit " + c.name : "Add a category", true, c ? "Save" : "Add the category", async function () {
      if (!name.value.trim()) { m.say("Type the category's name first."); return; }
      await categoryAct(c ? "/" + enc(c.id) + "/edit" : "", { name: name.value, description: desc.value }, m);
    });
    var name = short(m, "Name", CS.input(c && c.name, 40), "Every chapter shows this name.", true); name.maxLength = 120;
    var desc = short(m, "Description", CS.input(c && c.description, 60), "One line that says what belongs in it."); desc.maxLength = 255;
    m.ready();
  }
  function moveCategory(c, by) { categoryAct("/" + enc(c.id) + "/move", { by: by }).catch(function (e) { CS.failed(e); }); }
  function askRetireCategory(c) {
    if (c.retired) { CS.message("Retire a category", c.name + " is already retired."); return; }
    var m = dialog("Retire " + c.name, true, "Retire the category", function () { return categoryAct("/" + enc(c.id) + "/retire", {}, m); });
    m.body.appendChild(el("p", null, "Nobody can choose this category for a resource any more. " + (c.used
      ? count(c.used, "resource has", "resources have") + " it now and " + (c.used === 1 ? "keeps" : "keep") + " it until someone chooses another." : "No resource has it now.")));
    m.ready();
  }
  function askRestoreCategory(c) {
    if (!c.retired) { CS.message("Bring back a category", c.name + " is not retired."); return; }
    var m = dialog("Bring back " + c.name, true, "Bring back the category", function () { return categoryAct("/" + enc(c.id) + "/restore", {}, m); });
    m.body.appendChild(el("p", null, "Every chapter can choose this category again."));
    m.ready();
  }

  // --- the administrator's part (RD5, RD7) ----------------------------------------------------------

  function askLimit(c) {
    var m = dialog("The assistant's limit for " + c.name, true, "Save the limit", async function () {
      var own = m.body.querySelector("input[name=rs-limit]:checked").value === "own", limit = null;
      if (own) {
        var t = amount.value.replace(/[$,\s]/g, "");
        if (!/^\d+(\.\d{1,2})?$/.test(t)) { m.say("Type the limit in dollars, such as 25 or 40.50."); return; }
        limit = parseFloat(t);
      }
      var d = await post("/limits/" + enc(c.id), { limit: limit });
      m.close(); took("limits", d); drawGrid("limits");
    });
    m.body.appendChild(el("p", null, "The limit is for one calendar month and covers the assistant's answers and draft summaries. At the limit the assistant stops for that chapter until the next month, and ordinary search goes on working. " + c.name + " has spent " + money(c.spent) + " this month."));
    var row = el("div", "cs__moves"); row.setAttribute("role", "radiogroup"); row.setAttribute("aria-label", "Limit"); m.body.appendChild(row);
    row.appendChild(radio("rs-limit", "starting", "The starting limit every chapter has, " + money(lists.starting) + " a month", !c.own));
    row.appendChild(radio("rs-limit", "own", "A limit of its own", c.own));
    var amount = short(m, "Dollars a month", CS.input(c.own ? String(c.limit) : "", 10), "0 turns the assistant off for this chapter.");
    amount.addEventListener("input", function () { m.body.querySelector("input[value=own]").checked = true; });
    m.ready();
  }

  function askPerson() {
    var m = CS.modal("Remove a person's history");
    var sel = el("select"), first = el("option", null, "Choose a chapter"); first.value = ""; sel.appendChild(first);
    (lists.limits || []).forEach(function (c) { var o = el("option", null, c.name); o.value = c.id; sel.appendChild(o); });
    short(m, "The person's chapter", sel, "", true);
    var row = el("div", "cs__moves"); row.setAttribute("role", "radiogroup"); row.setAttribute("aria-label", "Member or client"); m.body.appendChild(row);
    row.appendChild(radio("rs-kind", "member", "A member")); row.appendChild(radio("rs-kind", "client", "A client"));
    var id = short(m, "The person's id", CS.input("", 30), "Ask the chapter's administrator. It is the last part of the web address when the person's record is open in the chapter's CRM: the user record for a member, the Contact record for a client.", true);
    id.setAttribute("autocomplete", "off");
    m.button("Find the history", "main", async function () {
      m.say("");
      var kind = m.body.querySelector("input[name=rs-kind]:checked");
      if (!sel.value) { m.say("Choose the person's chapter first."); return; }
      if (!kind) { m.say("Say whether the person is a member or a client first."); return; }
      if (!id.value.trim()) { m.say("Enter the person's id first."); return; }
      var body = { chapterId: sel.value, kind: kind.value, personId: id.value };
      try { var got = (await post("/person", body)).person; m.close(); confirmPerson(got, body); } catch (e) { CS.failed(e, m); }
    });
    m.button("Cancel", "close", m.close);
    show_(m);
  }
  /* What goes, what stays, asked once (RD5). */
  function confirmPerson(p, body) {
    var m = dialog("Remove this person's history?", false, "Remove the history", async function () {
      await post("/person/remove", body);
      m.close(); CS.message("The history is removed", "Nobody can see any more what this person opened, rated or flagged. The counts are unchanged.");
    });
    var member = p.kind === "member";
    m.body.appendChild(el("p", "rs__who", (p.name || (member ? "A member" : "A client")) + " of " + p.chapter + ", id " + p.personId));
    function list(title, items) {
      m.body.appendChild(el("h3", "rs__part", title));
      var ul = el("ul", "cs__list"); m.body.appendChild(ul);
      items.forEach(function (t) { ul.appendChild(el("li", null, t)); });
    }
    list("What is removed", ["Who it was on " + count(p.opened, "page, file or video opened", "pages, files and videos opened"),
      "Who it was on " + count(p.rated, "rating"), "Who it was on " + count(p.flagged, "flag")]);
    list("What stays", ["Every count of views and downloads", "The stars given, without the person",
      "The words written in a flag, without the person",
      member ? "The person's name on resources they added, submitted or decided, and in the central history" : "The record that the client was sent a link, which the chapter needs to switch it off",
      "What the assistant's answers cost, with the person's id"]);
    m.body.appendChild(el("p", null, "This cannot be undone. " + (p.liveLink
      ? "This client's link still works, so what they open from now on is recorded again. Ask the chapter to switch the link off first."
      : "What the person opens from now on is recorded again.")));
    m.ready();
  }

  // --- wiring -----------------------------------------------------------------------------------------

  var wired = false;
  function wire() {
    if (wired) return;
    wired = true;
    function on(id, run) { $(id).addEventListener("click", run); }
    function picked(name, what, run) { return function () { var r = chosen(name, what); if (r) run(r); }; }
    on("resSubOpenBtn", picked("submissions", "a submission", GRIDS.submissions.open));
    on("resLibOpenBtn", picked("library", "a resource", GRIDS.library.open));
    on("resFlagAnswerBtn", picked("flags", "a flag", askFlag));
    on("resFlagOpenBtn", picked("flags", "a flag", function (f) { openPage("resource", f.resourceId); }));
    on("resCatAddBtn", function () { askCategory(null); });
    on("resLimitBtn", picked("limits", "a chapter", askLimit));
    on("resPersonBtn", askPerson);
  }

  /* Called by app.js's showView("resources"). */
  function show(noPush) {
    wire();
    var q = new URLSearchParams(location.search), here = q.get("view") === "resources";
    if (!noPush && !here) history.pushState({}, "", address());
    document.title = "Resources · Central services";
    return CS.api(API).then(function (d) {
      over = d;
      var none = !d.mayReview && !d.mayAdminister;
      $("resNoRole").hidden = !none; $("resBody").hidden = none;
      if (none) { $("resNoRole").textContent = "The Resources tab is for the Committee and central services administrators. Ask a central services administrator if you need one of those roles."; return; }
      if (here && d.mayReview && q.get("submission")) return openPage("submission", q.get("submission"), true);
      if (here && d.mayReview && q.get("resource")) return openPage("resource", q.get("resource"), true);
      var asked = here && PARTS.some(function (p) { return p[0] === q.get("part"); }) ? q.get("part") : "";
      return showPart(asked && may(asked) ? asked : d.mayReview ? "submissions" : "limits", true);
    }).catch(function (e) {
      if (e.status === 401) return CS.showLogin(e.message);
      CS.message("The resources could not load", e.message);
    });
  }
  function refresh() { if (over && !page && may(part)) { recount(); loadList(part); } }

  CS.resources = { show: show, refresh: refresh };
})();
