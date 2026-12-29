/* Resources (#158, prds/158-resources-design-plan.md, task 7; RS8, RS15).
 *
 * Four tabs over the shared grid and its one toolbar (UI-5, UI-31): All
 * chapters and Our chapter (RS9), My suggestions, and, for the chapter's
 * resources committee, Committee (committee.js). A row opens the resource's
 * page: what it is, its file or video, the ratings with the member's own
 * stars, the versions, and Flag a problem.
 *
 * The central system says who sees what, and the server who is in the
 * committee; this page shows their answers. A file's address is asked for at
 * the press, used at once and kept nowhere (RD2). While the central system is
 * down the page says so in words (RS20). */
(function () {
  "use strict";
  var API = "/resources/api";
  var RS = window.RS = {};
  var AUDIENCE = { members: "Members", clients: "Clients", "public": "Public" };
  var TYPES = { pdf: "PDF", docx: "Word", pptx: "PowerPoint", xlsx: "Excel", png: "Picture", jpg: "Picture",
                video: "Video", txt: "Text" };
  var state = { view: "all", committee: false, accepts: {}, transcripts: [], categories: [] };
  RS.state = state; RS.AUDIENCE = AUDIENCE; RS.TYPES = TYPES;

  // --- small pieces, shared with committee.js -------------------------------------------------
  var $ = RS.$ = function (id) { return document.getElementById(id); };
  var el = RS.el = function (tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  };
  var button = RS.button = function (label, run, main) {
    var b = el("button", "cbm-button" + (main ? "" : " cbm-button--secondary"), label);
    b.type = "button";
    b.addEventListener("click", function () { run(b); });
    return b;
  };
  RS.word = function (text, tone) { return el("span", "rs__word rs__word--" + (tone || "navy"), text); };
  RS.tell = function (title, text) { return CBMDialog.message({ title: title, text: text }); };
  RS.day = function (stamp) {
    if (!stamp) return "";
    if (window.CBMFormat) return CBMFormat.date(stamp);
    var d = new Date(stamp);
    return isNaN(d) ? "" : d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  };
  RS.typeWord = function (t) { return TYPES[t] || ""; };

  var api = RS.api = function (path, opts) {
    opts = opts || {};
    opts.credentials = "same-origin";
    opts.headers = { Accept: "application/json" };
    if (opts.body) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(opts.body); }
    return CBMBusy.fetch(API + path, opts, opts.wait).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) {
        if (r.ok && d) return d;
        if (r.status === 401) {
          location.href = "/?next=" + encodeURIComponent(location.pathname + location.search);
        }
        var said = d && typeof d.detail === "string" && d.detail;
        var e = new Error(r.status === 401 ? "Your sign-in has ended. Sign in again."
          : said || "The application did not answer as it should. Try again in a few minutes.");
        e.status = r.status || 500;
        throw e;
      });
    });
  };
  /* wait: how long the page waits for the answer, in milliseconds; a minute unless given. */
  var post = RS.post = function (path, body, wait) { return api(path, { method: "POST", body: body || {}, wait: wait }); };
  /* A press whose failure is said in a pop-up (UI-18). */
  RS.attempt = function (title, promise) {
    return promise.catch(function (e) { RS.tell(title, e.message); throw e; });
  };
  var quiet = RS.quiet = function () {};

  // --- forms (UI-28) ----------------------------------------------------------------------------
  /* One field: RS.field("Title", input, {need: "Required", help, size: "wide"|"short"}).
     .wrong(text) says a problem under it. */
  var ids = 0;
  RS.field = function (label, input, o) {
    o = o || {};
    var box = el("div", "rs__field" + (o.size ? " rs__field--" + o.size : "")), id = "rsf" + (++ids);
    var target = o.target || input;
    target.id = id;
    var l = el("label", null, label); l.htmlFor = id;
    if (o.need) l.appendChild(el("span", "rs__need", o.need));
    box.appendChild(l); box.appendChild(input);
    var wrong = el("p", "rs__wrong field-wrong"); wrong.id = id + "w"; wrong.hidden = true; box.appendChild(wrong);
    if (o.help) { var h = el("p", "rs__help", o.help); h.id = id + "h"; target.setAttribute("aria-describedby", h.id); box.appendChild(h); }
    box.wrong = function (text) {
      wrong.textContent = text || ""; wrong.hidden = !text;
      box.classList.toggle("is-wrong", !!text);
      target.setAttribute("aria-invalid", text ? "true" : "false");
      target.setAttribute("aria-describedby", [text ? wrong.id : "", o.help ? id + "h" : ""].filter(Boolean).join(" "));
      return !text;
    };
    if (o.check) {
      box.check = function () { return box.wrong(o.check()); };
      target.addEventListener("input", function () { if (box.classList.contains("is-wrong")) box.check(); });
      target.addEventListener("blur", function () { if (target.value || box.classList.contains("is-wrong")) box.check(); });
    }
    return box;
  };
  /* Every field checked: false, with the foot's words and the first one focused. */
  RS.ready = function (fields, dlg) {
    var bad = fields.filter(function (f) { return !f.hidden && f.check && !f.check(); });
    if (!bad.length) { dlg.say(""); return true; }
    dlg.say(bad.length === 1 ? "One field needs attention." : bad.length + " fields need attention.");
    var first = bad[0].querySelector("input:not([type=file]), select, textarea, button");
    if (first) { first.scrollIntoView({ block: "center" }); first.focus(); }
    return false;
  };
  RS.input = function (value, type, max) {
    var i = el("input"); i.type = type || "text"; i.value = value || ""; if (max) i.maxLength = max; return i;
  };
  RS.area = function (value, max, rows) {
    var t = el("textarea"); t.value = value || ""; if (max) t.maxLength = max; t.rows = rows || 3; return t;
  };
  RS.select = function (pairs, value) {
    var s = el("select");
    pairs.forEach(function (p) { var o = el("option", null, p[1]); o.value = p[0]; s.appendChild(o); });
    s.value = value || ""; if (s.selectedIndex < 0) s.selectedIndex = 0;
    return s;
  };
  RS.categorySelect = function (value) {
    var pairs = [["", "Not chosen yet"]].concat(state.categories.map(function (c) { return [c.id, c.name]; }));
    return RS.select(pairs, value);
  };
  RS.radios = function (label, pairs, value, change) {
    var set = el("fieldset", "rs__choices"), name = "rsr" + (++ids);
    set.appendChild(el("legend", "rs__legend", label));
    pairs.forEach(function (p) {
      var l = el("label"), i = el("input"); i.type = "radio"; i.name = name; i.value = p[0]; i.checked = p[0] === value;
      i.addEventListener("change", function () { set.value = i.value; if (change) change(i.value); });
      l.appendChild(i); l.appendChild(document.createTextNode(p[1])); set.appendChild(l);
    });
    set.value = value;
    return set;
  };
  /* A box that takes a file: a button and the file's name. role: main or transcript. */
  RS.filePick = function (role) {
    var exts = role === "transcript" ? state.transcripts
      : Object.keys(state.accepts).filter(function (x) { return state.transcripts.indexOf(x) < 0; });
    var box = el("div", "rs__pick"), input = el("input"), name = el("span", "rs__none", "No file chosen");
    input.type = "file"; input.hidden = true; input.tabIndex = -1;
    input.accept = exts.map(function (x) { return "." + x; }).join(",");
    var b = button("Choose a file", function () { input.click(); });
    box.appendChild(b); box.appendChild(name); box.appendChild(input);
    box.pressed = b; box.role = role;
    box.file = function () { return input.files && input.files[0] || null; };
    box.type = function () { return state.accepts[RSSend.extOf((box.file() || {}).name)] || ""; };
    box.wrong = function (needed) {
      var f = box.file();
      if (!f) return needed ? "Choose a file." : "";
      if (exts.indexOf(RSSend.extOf(f.name)) < 0) {
        return role === "transcript" ? "A transcript is a text or caption file: .txt, .vtt or .srt."
          : "This type of file is not accepted. Use a Word (.docx), PowerPoint (.pptx), Excel (.xlsx) or PDF file, a PNG or JPEG picture, or an MP4 video.";
      }
      return f.size ? "" : "The file is empty.";
    };
    input.addEventListener("change", function () {
      var f = box.file();
      name.textContent = f ? f.name + " (" + RSSend.words(f.size) + ")" : "No file chosen";
      name.className = f ? "" : "rs__none";
      if (box.changed) box.changed();
    });
    return box;
  };
  RS.fileField = function (label, role, o) {
    var pick = RS.filePick(role), f;
    o = o || {};
    f = RS.field(label, pick, { need: o.need, help: o.help, size: o.size, target: pick.pressed,
      check: function () { return pick.wrong(!!o.need); } });
    pick.changed = function () { f.check(); };
    f.pick = pick;
    return f;
  };

  /* The transfer inside a pop-up: a bar, what is happening, and no way to
     close by accident. RS.transfer(dlg, form) -> { files(list, read) }. */
  RS.STUCK = "Send another transcript in its place: one that was sent cannot be taken away, and the version cannot be published until its transcript passes.";
  RS.transfer = function (form) {
    var box = el("div", "rs__progress"), said = el("p"), bar = el("progress"), job = null, t = {};
    box.setAttribute("role", "status"); bar.max = 1; bar.setAttribute("aria-label", "Sent so far");
    box.hidden = true; box.appendChild(said); box.appendChild(bar); form.appendChild(box);
    function say(text, part) {
      box.hidden = false; said.textContent = text; said.className = "";
      bar.hidden = part === undefined; if (part == null) bar.removeAttribute("value"); else bar.value = part;
    }
    t.busy = false;
    t.close = function (dlg) {
      if (!t.busy) { dlg.close(); return; }
      dlg.ask("The file is still being sent. Closing stops it.", [
        { label: "Stop sending", run: function () { if (job) job.stop(); dlg.close(); } }], "Keep sending");
    };
    /* files: [{pick, role}]; at: {resource, version}; read(): the resource as its makers see it. */
    t.run = async function (picks, at, read) {
      // What already passed is not sent again when only the other file was refused.
      var files = picks.filter(function (p) { return p.passed !== p.file(); });
      t.busy = true;
      try {
        for (var i = 0; i < files.length; i++) {
          var pick = files[i], lead = files.length > 1 ? (pick.role === "transcript" ? "Transcript: " : "File: ") : "";
          job = RSSend.send({ api: api, resource: at.resource, version: at.version, file: pick.file(), role: pick.role,
            type: pick.type(), say: function (text, part) { say(lead + text, part); } });
          await job.promise;
        }
      } catch (e) { box.hidden = true; throw e; } finally { t.busy = false; job = null; }
      for (i = 0; i < files.length; i++) {
        var f = await RSSend.checked(read, at.version, files[i].role, function (text) { say(text); });
        if (f && f.state === "refused") { box.hidden = true; throw new Error(files[i].role === "transcript"
          ? "The transcript was not accepted. " + f.message + " " + RS.STUCK : "The file was not accepted. " + f.message); }
        if (!f) { say("The check is taking longer than usual. You can close this; the result will show on the resource's page."); return false; }
        files[i].passed = files[i].file();
      }
      say("The file passed its check."); said.className = "rs__done";
      return true;
    };
    return t;
  };

  // --- one grid -----------------------------------------------------------------------------------
  /* RS.grid("own", {noun, filters, cells(row) -> [{text|node, sort}], open(id), empty, text}) */
  var grids = {};
  RS.grid = function (name, o) {
    var g = grids[name] = { rows: [], chosen: null, o: o };
    var table = $(name + "Grid"), body = $(name + "Rows");
    var spec = { host: $(name + "Bar"), noun: o.noun, actions: $(name + "Actions"), filters: o.filters || [],
                 empty: o.empty, onChange: function () { if (o.changed) o.changed(); g.draw(); } };
    if (o.text) spec.text = o.text;
    g.spec = spec;
    g.grid = CBMGrid.enhance(table, { key: "resources." + name, fit: true, widths: o.widths, toolbar: spec });
    g.bar = g.grid.bar;
    g.set = function (rows) { g.rows = rows; g.draw(); };
    g.draw = function () { g.bar.ready.then(paint); };
    g.choose = function (id) {
      g.chosen = id;
      Array.prototype.forEach.call(body.rows, function (tr) { tr.classList.toggle("is-selected", tr.dataset.id === id); });
    };
    /* Back from a resource: the keyboard is on the row it left. */
    g.focus = function () {
      g.bar.ready.then(function () {
        var tr = Array.prototype.filter.call(body.rows, function (x) { return x.dataset.id === g.chosen; })[0];
        if (tr) tr.querySelector("a").focus({ preventScroll: true });
      });
    };
    g.openChosen = function () {
      var there = g.chosen && Array.prototype.some.call(body.rows, function (tr) { return tr.dataset.id === g.chosen; });
      if (there) o.open(g.chosen); else RS.tell(o.askTitle || "Open", "Choose a row in the list first.");
    };
    function paint() {
      var rows = g.rows.filter(function (r) { return g.bar.test(r); });
      if (o.order) rows = o.order(rows);
      body.textContent = "";
      rows.forEach(function (r) {
        var tr = el("tr"); tr.dataset.id = r.id;
        if (r.id === g.chosen) tr.classList.add("is-selected");
        o.cells(r).forEach(function (c, i) {
          var td = el("td"), v = c && c.v !== undefined ? c.v : c;
          if (i === 0) {
            var a = el("a", "rs__name", v); a.href = o.href(r);
            a.addEventListener("click", function (ev) {
              if (ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
              ev.preventDefault(); g.choose(r.id); o.open(r.id);
            });
            td.appendChild(a);
          } else if (v instanceof Node) td.appendChild(v);
          else td.textContent = v == null ? "" : v;
          if (c && c.sort != null) td.dataset.sort = String(c.sort);
          tr.appendChild(td);
        });
        tr.addEventListener("click", function () { g.choose(r.id); });
        tr.addEventListener("dblclick", function () { o.open(r.id); });
        body.appendChild(tr);
      });
      var shown = o.text ? rows.length : g.bar.prune(body);
      g.grid.refresh();
      g.bar.drawn({ shown: shown, total: g.rows.length, tbody: body });
    }
    return g;
  };
  RS.grids = grids;
  function categoryNames() { return state.categories.map(function (c) { return c.name; }); }
  RS.filters = {
    category: { key: "category", label: "Category", kind: "several", field: "category", options: categoryNames },
    audience: { key: "audience", label: "For", kind: "several", field: "audience", notSet: false,
                options: Object.keys(AUDIENCE).map(function (k) { return { value: k, label: AUDIENCE[k] }; }) },
    listed: { key: "listed", label: "On our list", kind: "one", why: "yes-no",
              options: [{ value: "yes", label: "Yes" }, { value: "no", label: "No" }],
              test: function (r, v) { return !!r.listed === (v === "yes"); } },
  };

  // --- the catalogue: All chapters and Our chapter ----------------------------------------------------
  var lists = {};           // scope -> rows
  var hits = null;          // {scope, words, ids}: the central system's own search
  function scope() { return state.view === "chapter" ? "chapter" : "all"; }
  function typeOptions() {
    var seen = {};
    (lists[scope()] || []).forEach(function (r) { if (RS.typeWord(r.type)) seen[RS.typeWord(r.type)] = 1; });
    return Object.keys(seen).sort();
  }
  function fold(s) { return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
  function hitAt(r) {
    var q = catalogue().bar.view().search;
    return hits && hits.scope === scope() && hits.words === q ? hits.ids.indexOf(r.id) : -1;
  }
  function catalogue() {
    return grids.catalogue || RS.grid("catalogue", {
      noun: "resource|resources", askTitle: "Open resource", widths: { updated: 118 },
      filters: [RS.filters.category, RS.filters.audience,
        { key: "type", label: "Type", kind: "several", options: typeOptions, field: function (r) { return RS.typeWord(r.type); } },
        { key: "stars", label: "Rating at least", kind: "steps",
          options: [{ value: "4", label: "4 stars" }, { value: "3", label: "3 stars" }, { value: "2", label: "2 stars" }],
          test: function (r, v) { return r.rating.count > 0 && r.rating.average >= Number(v); } },
        { key: "owner", label: "From", kind: "several", field: "owner", notSet: false,
          options: [{ value: "central", label: "The whole network" }, { value: "chapter", label: "Our chapter" }] },
        RS.filters.listed],
      // The words the row shows, or a row the central system's search found by
      // what is inside the resource: that row fits whatever was typed.
      text: function (r) {
        return hitAt(r) >= 0 ? catalogue().bar.view().search
          : [r.title, r.category, AUDIENCE[r.audience], RS.typeWord(r.type), r.description].join(" ");
      },
      order: function (rows) {
        if (!hits || !catalogue().bar.view().search) return rows;
        return rows.slice().sort(function (a, b) {
          var x = hitAt(a), y = hitAt(b);
          return (x < 0 ? 1e6 : x) - (y < 0 ? 1e6 : y);
        });
      },
      changed: lookInside,
      href: function (r) { return "?resource=" + encodeURIComponent(r.id); }, open: function (id) { go({ resource: id }); },
      cells: function (r) {
        return [{ v: r.title, sort: fold(r.title) }, r.category, AUDIENCE[r.audience] || "", RS.typeWord(r.type),
          { v: r.rating.count ? r.rating.average.toFixed(1) + " ★ (" + r.rating.count + ")" : "", sort: r.rating.count ? r.rating.average : "" },
          r.listed ? "Yes" : "", r.owner === "central" ? "The whole network" : "Our chapter",
          { v: RS.day(r.publishedAt), sort: r.publishedAt || "" }, r.description];
      },
    });
  }
  /* The central system's search reads the summary of what is inside each
     resource too. The rows that show the words are there at once; its finds
     join them when it answers, best first. */
  function lookInside() {
    var q = catalogue().bar.view().search, s = scope();
    if (!q || (hits && hits.words === q && hits.scope === s)) return;
    var asked = lookInside.asked = {};
    api("/search?scope=" + s + "&words=" + encodeURIComponent(q)).then(function (d) {
      if (lookInside.asked !== asked) return;
      hits = { scope: s, words: q, ids: d.ids || [] };
      catalogue().draw();
    }).catch(quiet);   // the rows already shown stand
  }
  RS.changed = function () { lists = {}; hits = null; };

  function take(d) {
    state.categories = d.categories; state.committee = d.committee;
    state.accepts = d.accepts; state.transcripts = d.transcripts;
    $("committeeTab").hidden = !d.committee;
    $("describeBtn").hidden = !d.assistant;   // left out where the chapter has no assistant (UI-8)
  }
  RS.basics = function () {
    return state.basics || (state.basics = api("/list?scope=all").then(function (d) { take(d); lists.all = d.resources; },
      function (e) { state.basics = null; throw e; }));
  };
  /* What was read last shows at once; the list is asked for again each time,
     so a new version shows on the next visit. */
  async function openCatalogue(first) {
    var s = scope(), g = catalogue();
    g.spec.empty = s === "all" ? "No resources yet. Choose Suggest a resource to send one to your chapter's resources committee."
      : "Your chapter has no resources of its own and has put none on its list yet. All chapters shows the whole network's.";
    if (lists[s]) { g.set(lists[s]); g.bar.refresh(); if (first) return; }
    var d = await CBMBusy.loading($("catalogueView"), api("/list?scope=" + s));
    take(d); lists[s] = d.resources;
    if (scope() !== s) return;
    g.set(lists[s]); g.bar.refresh();
  }

  // --- describe what you need (task 10) --------------------------------------------------------------
  /* The assistant. The question and the answer stay in this page's memory, so
     opening the pop-up again shows them, and go nowhere else: both travel
     under names that begin "secret", which busy.js leaves out of a report.
     What Claude wrote is shown as text, never as HTML. */
  var asked = { question: "", answer: null, busy: false, shown: null };
  function describe() {
    var form = el("div", "rs__form"), need = RS.area(asked.question, 2000, 4), out = el("div", "rs__found");
    need.name = "secretQuestion";
    var f = RS.field("What do you need?", need, { need: "Required", size: "wide",
      help: "Describe the situation and leave out names. Claude, an AI service made by Anthropic, reads your question and normally deletes it within 30 days. "
        + "We keep a lasting record that you asked and when, and never your question or the answer.",
      check: function () { return need.value.trim() ? "" : "Describe what you need."; } });
    out.setAttribute("role", "status");
    form.appendChild(f); form.appendChild(out);
    need.addEventListener("input", function () { asked.question = need.value; });
    var d = CBMDialog.open({ title: "Describe what you need", body: form, close: "Close",
      onClose: function () { asked.shown = null; },
      actions: [{ label: "Find resources", main: true, keepOpen: true, run: function (dlg) {
        if (asked.busy) { dlg.say("Claude is still reading. Wait for its answer first."); return false; }
        if (!RS.ready([f], dlg)) return false;
        asked.busy = true; asked.answer = null; asked.shown.draw();
        return post("/ask", { secretQuestion: need.value }).then(function (x) { asked.answer = x.secretAnswer; },
          function (e) { asked.answer = { available: false, message: e.message }; })
          .then(function () { asked.busy = false; if (asked.shown) asked.shown.draw(); });
      } }] });
    /* The pop-up that is open now draws the answer, also when another one asked. */
    asked.shown = { draw: function () {
      var a = asked.answer;
      out.textContent = "";
      d.say(a && !a.available ? a.message : "");
      if (asked.busy) out.appendChild(el("p", "rs__waiting", "Claude is reading the whole library. This can take up to a minute."));
      if (!a || !a.available) return;
      if (!a.recommendations.length) { out.appendChild(el("p", "rs__text", a.message)); return; }
      out.appendChild(el("h3", "rs__foundhead", a.recommendations.length === 1 ? "This resource fits" : "These resources fit, best first"));
      var ul = el("ul", "rs__list");
      a.recommendations.forEach(function (r) {
        var li = el("li"), link = el("a", "rs__name", r.title);
        link.href = "?resource=" + encodeURIComponent(r.id);
        link.addEventListener("click", function (ev) {
          if (ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
          ev.preventDefault(); d.close(); go({ resource: r.id });
        });
        li.appendChild(link);
        li.appendChild(el("p", "rs__muted", [RS.typeWord(r.type), r.category,
          r.rating && r.rating.count ? r.rating.average.toFixed(1) + " ★ (" + r.rating.count + ")" : ""].filter(Boolean).join(" · ")));
        li.appendChild(el("p", "rs__note", r.reason || r.description));
        ul.appendChild(li);
      });
      out.appendChild(ul);
      out.scrollIntoView({ block: "nearest" });
    } };
    asked.shown.draw();
  }

  // --- my suggestions ------------------------------------------------------------------------------------
  RS.suggestionWord = function (r) {
    if (r.suggestion === "declined") return RS.word("Declined", "grey");
    if (r.status === "published") return RS.word("Published", "green");
    if (r.status === "retired") return RS.word("Retired", "grey");
    if (r.suggestion === "taken") return RS.word("Taken up", "navy");
    if (r.file === "refused") return RS.word("Its file was not accepted", "red");
    if (r.file === "uploading" || r.file === "") return RS.word("Its file is missing", "red");
    return RS.word("Waiting", "amber");
  };
  async function openMine() {
    await RS.basics();
    var g = grids.mine || RS.grid("mine", {
      noun: "suggestion|suggestions", askTitle: "Open suggestion",
      empty: "You have not suggested a resource yet. Choose Suggest a resource to send one to your chapter's resources committee.",
      href: function (r) { return "?mine=" + encodeURIComponent(r.id); }, open: function (id) { go({ mine: id }); },
      cells: function (r) {
        return [r.title, RS.suggestionWord(r), { v: RS.day(r.createdAt), sort: r.createdAt || "" }, r.category, r.suggestionReply];
      },
    });
    var d = await CBMBusy.loading($("mineView"), api("/mine"));
    g.set(d.resources.slice().sort(function (a, b) { return a.createdAt < b.createdAt ? 1 : -1; }));
  }

  function suggest() {
    RS.basics().then(function () {
      var form = el("div", "rs__form"), at = null, done = false;
      var title = RS.input("", "text", 200), about = RS.area("", 5000), note = RS.area("", 2000), cat = RS.categorySelect("");
      var fTitle = RS.field("Title", title, { need: "Required", check: function () { return title.value.trim() ? "" : "Enter a title."; } });
      var fFile = RS.fileField("The file", "main", { need: "Required",
        help: "Word, PowerPoint, Excel, PDF, PNG, JPEG or MP4. It may not carry macros or other files inside it." });
      var fields = [fTitle, RS.field("Category", cat, { size: "short" }), fFile,
        RS.field("What it is, and who it helps", about, { size: "wide" }),
        RS.field("Your note to the committee", note, { size: "wide", help: "Only the committee reads it." })];
      fields.forEach(function (f) { form.appendChild(f); });
      var t = RS.transfer(form);
      CBMDialog.open({
        title: "Suggest a resource", body: form,
        onCloseRequest: function (dlg) {
          if (t.busy || done || at) { t.close(dlg); return; }
          if (title.value.trim() || about.value.trim() || note.value.trim() || fFile.pick.file()) {
            dlg.ask("Discard your suggestion?", [{ label: "Discard it", run: function () { dlg.close(); } }], "Keep writing");
          } else dlg.close();
        },
        onClose: function () { if (at && state.view === "mine" && !$("listView").hidden) openMine().catch(quiet); },
        actions: [{ label: "Send suggestion", main: true, keepOpen: true, run: async function (dlg) {
          if (t.busy) { dlg.say("The file is still being sent."); return false; }
          if (!RS.ready(fields, dlg)) return false;
          if (!at) {
            var made = await post("/suggest", { title: title.value, description: about.value, categoryId: cat.value, note: note.value });
            at = { resource: made.resourceId, version: made.versionId };
          }
          var passed = await t.run([fFile.pick], at, function () { return api("/mine/" + at.resource).then(function (d) { return d.resource; }); });
          done = true;
          dlg.close();
          RS.tell("Suggestion sent", (passed ? "Your file passed its check, and your" : "Your") + " suggestion is with your chapter's resources committee. "
            + (passed ? "" : "Its file is still being checked; the result will show under My suggestions. ") + "Look under My suggestions for the committee's answer.");
          return false;
        } }],
      });
    }).catch(function (e) { RS.tell("Suggest a resource", e.message); });
  }

  // --- opening a file (RD2) ------------------------------------------------------------------------------
  /* Asks for a fresh link at the press and hands it to the browser. body may
     name a version, a draft or the transcript. */
  RS.open = function (id, body, site) {
    // A page on another site opens in its own tab, which only the press itself may open.
    var tab = site ? window.open("", "_blank") : null;
    if (tab) tab.opener = null;
    return RS.attempt("The file could not be opened", post("/items/" + encodeURIComponent(id) + "/open", body).then(function (d) {
      if (d.link.site) {
        if (tab) tab.location.replace(d.link.secretUrl); else location.href = d.link.secretUrl;
        return;
      }
      var a = el("a"); a.href = d.link.secretUrl; a.rel = "noreferrer";
      if (d.link.play) a.target = "_blank";
      document.body.appendChild(a); a.click(); a.remove();
    }, function (e) { if (tab) tab.close(); throw e; }));
  };

  // --- one resource ----------------------------------------------------------------------------------------
  RS.back = function (label, where) {
    var p = el("p", "rs__back");
    p.appendChild(button("← Back to " + label, function () {
      if (state.within) { history.back(); return; }
      go(where, true);
    }));
    return p;
  };
  RS.panel = function (title, acts) {
    var s = el("section", "cbm-panel rs__panel"), h = el("div", "cbm-panel__head");
    h.appendChild(el("h2", "cbm-panel__title", title));
    if (acts) { var box = el("div", "rs__headacts"); acts.forEach(function (a) { box.appendChild(a); }); h.appendChild(box); }
    s.appendChild(h);
    s.body = el("div", "cbm-panel__pad"); s.appendChild(s.body);
    return s;
  };
  RS.facts = function (pairs) {
    var dl = el("dl", "rs__facts");
    pairs.forEach(function (p) {
      if (p[1] == null || p[1] === "") return;
      var d = el("div", "rs__fact"), v = el("dd");
      d.appendChild(el("dt", null, p[0]));
      if (p[1] instanceof Node) v.appendChild(p[1]); else v.textContent = p[1];
      d.appendChild(v); dl.appendChild(d);
    });
    return dl;
  };
  RS.menu = function (items) {
    var d = CBMDropMenu.shell("Other Actions", "rsm" + (++ids), function (menu) {
      menu.textContent = "";
      items().forEach(function (i) { if (i.line) CBMDropMenu.line(d); CBMDropMenu.item(d, i.label, i.run); });
    });
    d.wrap.className += " cbm-bar__other"; d.btn.className += " cbm-bar__btn"; d.menu.className += " cbm-drop__menu--right";
    return d.wrap;
  };
  function text(body, label, value, none) {
    body.appendChild(el("p", "rs__label", label));
    body.appendChild(el("p", value ? "rs__text" : "rs__text rs__none", value || none));
  }

  async function openPage(id) {
    await RS.basics();
    var box = $("pageView");
    var d = await api("/items/" + encodeURIComponent(id)), r = d.resource;
    box.textContent = "";
    box.appendChild(RS.back("Resources", { view: "all" }));
    document.title = r.title + " · Resources";
    var video = r.type === "video", site = video && !r.size;
    var main = button(site ? "Watch the video" : video ? "Play video" : "Download", function () {
      if (site) return RS.open(id, {}, true).catch(quiet);
      if (video) return play();
      return RS.open(id, {}).catch(quiet);
    }, true);
    var acts = [main];
    if (d.committee) {
      acts.push(RS.menu(function () {
        return [{ label: "Flag a problem", run: function () { flag(r, flags); } },
          { label: r.listed ? "Take off our list" : "Put on our list", line: true, run: function () { RS.list(r, function () { route(); }); } },
          { label: "Manage this resource", run: function () {
            if (r.owner === "chapter") go({ work: r.id });
            else RS.tell("Manage this resource", "This resource belongs to the whole network, so the central Committee looks after it. "
              + "Your committee can put it on your chapter's list or take it off.");
          } }];
      }));
    } else acts.push(button("Flag a problem", function () { flag(r, flags); }));
    var top = RS.panel(r.title, acts);
    top.body.appendChild(RS.facts([["Type", RS.typeWord(r.type) + (r.size ? ", " + RSSend.words(r.size) : "")], ["Category", r.category],
      ["For", AUDIENCE[r.audience]], ["From", r.owner === "central" ? "The whole network" : "Our chapter"],
      ["On our chapter's list", r.listed ? "Yes" : "No"], ["Version", r.version + ", " + RS.day(r.publishedAt)]]));
    box.appendChild(top);

    var cols = el("div", "rs__cols"), leftSide = el("div"), rightSide = el("div");
    cols.appendChild(leftSide); cols.appendChild(rightSide); box.appendChild(cols);
    var stage = null;
    if (video) {
      var vp = RS.panel("Video", site ? null : [button("Get the transcript", function () {
        post("/items/" + encodeURIComponent(id) + "/open", { role: "transcript" }).then(function (x) {
          var a = el("a"); a.href = x.link.secretUrl; a.rel = "noreferrer"; document.body.appendChild(a); a.click(); a.remove();
        }).catch(function (e) { RS.tell("Transcript", e.message); });
      })]);
      stage = el("p", "rs__text", site ? "This video is on a public website. Watch the video opens it in a new tab."
        : "Press Play video to watch it here.");
      vp.body.appendChild(stage);
      leftSide.appendChild(vp);
    }
    /* A fresh link at every press, and again where the video stopped. */
    function play(from) {
      return RS.attempt("The video could not be played", post("/items/" + encodeURIComponent(id) + "/open", {})).then(function (x) {
        var v = el("video", "rs__video");
        v.controls = true; v.autoplay = true; v.src = x.link.secretUrl; v.setAttribute("aria-label", r.title);
        if (from) v.addEventListener("loadedmetadata", function () { v.currentTime = from; }, { once: true });
        v.addEventListener("error", function () {
          var at = v.currentTime || 0;
          CBMDialog.open({ title: "The video stopped", size: "compact", close: "Close",
            body: "The video could not be read. The link to it may have ended, or the connection was cut.",
            actions: [{ label: "Play from where it stopped", main: true, run: function () { play(at); } }] });
        }, { once: true });
        stage.replaceWith(v); stage = v; v.focus();
      }, quiet);
    }
    var about = RS.panel("About");
    text(about.body, "Description", r.description, "No description yet");
    text(about.body, "What is inside", r.summary, "No summary yet");
    leftSide.appendChild(about);
    rightSide.appendChild(ratingPanel(r));
    var flags = flagPanel(r); rightSide.appendChild(flags);
    var versions = RS.panel("Versions"), ul = el("ul", "rs__list");
    r.versions.forEach(function (v) {
      var li = el("li"), h = el("div", "rs__itemhead");
      h.appendChild(el("b", null, "Version " + v.number));
      if (v.number === r.version) h.appendChild(RS.word("Current", "green"));
      h.appendChild(el("span", "rs__muted", RS.day(v.publishedAt)));
      if (v.number !== r.version) {
        var b = el("div", "rs__itemacts"), o = button("Open", function () { RS.open(id, { version: v.number }).catch(quiet); });
        o.setAttribute("aria-label", "Open version " + v.number); b.appendChild(o); h.appendChild(b);
      }
      li.appendChild(h); li.appendChild(el("p", "rs__note", v.changeNote)); ul.appendChild(li);
    });
    versions.body.replaceWith(ul); rightSide.appendChild(versions);
  }

  function ratingPanel(r) {
    var p = RS.panel("Rating"), avg = el("p", "rs__average"), stars = el("div", "rs__stars"), mine = el("p", "rs__label");
    function draw() {
      avg.textContent = "";
      if (r.rating.count) {
        avg.appendChild(el("b", null, r.rating.average.toFixed(1)));
        avg.appendChild(document.createTextNode(" of 5, from " + r.rating.count + (r.rating.count === 1 ? " rating" : " ratings")));
      } else avg.appendChild(el("span", "rs__none", "No ratings yet"));
      mine.textContent = r.yourStars ? "Your rating: " + r.yourStars + " of 5. Press a star to change it." : "Your rating: press a star.";
      Array.prototype.forEach.call(stars.children, function (b, i) {
        b.classList.toggle("is-on", i < (r.yourStars || 0));
        b.setAttribute("aria-pressed", String(i + 1 === r.yourStars));
      });
    }
    stars.setAttribute("role", "group"); stars.setAttribute("aria-label", "Your rating");
    [1, 2, 3, 4, 5].forEach(function (n) {
      var b = el("button", "rs__star", "★"); b.type = "button"; b.setAttribute("aria-label", n + (n === 1 ? " star" : " stars"));
      b.addEventListener("click", function () {
        RS.attempt("Your rating was not saved", post("/items/" + encodeURIComponent(r.id) + "/rate", { stars: n })).then(function (d) {
          r.yourStars = d.yourStars; r.rating = d.rating; draw(); RS.changed();
        }, quiet);
      });
      stars.appendChild(b);
    });
    p.body.appendChild(avg); p.body.appendChild(mine); p.body.appendChild(stars);
    draw();
    return p;
  }
  RS.flagWord = function (s) {
    return s === "fixed" ? RS.word("Fixed", "green") : s === "not_a_problem" ? RS.word("Not a problem", "navy") : RS.word("Waiting for an answer", "amber");
  };
  function flagPanel(r) {
    var p = RS.panel("Problems you reported"), ul = el("ul", "rs__list");
    p.body.replaceWith(ul);
    p.draw = function () {
      ul.textContent = ""; p.hidden = !r.yourFlags.length;
      r.yourFlags.forEach(function (f) {
        var li = el("li"), h = el("div", "rs__itemhead");
        h.appendChild(RS.flagWord(f.status)); h.appendChild(el("span", "rs__muted", RS.day(f.at)));
        li.appendChild(h); li.appendChild(el("p", "rs__note", f.note));
        if (f.reply) { li.appendChild(el("p", "rs__label", "The committee's reply")); li.appendChild(el("p", "rs__note", f.reply)); }
        ul.appendChild(li);
      });
    };
    p.draw();
    return p;
  }
  function flag(r, panel) {
    var form = el("div", "rs__form"), note = RS.area("", 2000, 5);
    var f = RS.field("What is wrong?", note, { need: "Required", size: "wide",
      help: r.owner === "central" ? "The network's central Committee reads it and answers here." : "Your chapter's resources committee reads it and answers here.",
      check: function () { return note.value.trim() ? "" : "Say what is wrong."; } });
    form.appendChild(f);
    CBMDialog.open({ title: "Flag a problem with " + r.title, body: form, dirty: function () { return !!note.value.trim(); },
      actions: [{ label: "Send", main: true, run: function (dlg) {
        if (!RS.ready([f], dlg)) return false;
        return post("/items/" + encodeURIComponent(r.id) + "/flag", { note: note.value }).then(function (d) {
          r.yourFlags.unshift({ id: d.flag.id, note: note.value.trim(), status: d.flag.status, at: new Date().toISOString(), reply: "" });
          panel.draw();
        });
      } }] });
  }

  // --- moving around -----------------------------------------------------------------------------------------
  /* The page's address says what is open: ?view= and part=, ?resource=, ?mine=, ?work=. */
  var place = null, kept = 0, away = false;
  var go = RS.go = function (to, replace) {
    var q = new URLSearchParams(to).toString();
    if (!$("listView").hidden) kept = window.scrollY;
    history[replace ? "replaceState" : "pushState"]({ within: !replace }, "", location.pathname + (q ? "?" + q : ""));
    return route();
  };
  function fail(e, page) {
    ["listView", "pageView", "workView"].forEach(function (v) { $(v).hidden = true; });
    $("msgText").textContent = e.message; $("msgView").hidden = false;
    $("msgBackBtn").hidden = !page;
    $("retryBtn").hidden = e.status === 404;
  }
  async function route() {
    var q = new URLSearchParams(location.search), mark = place = {};
    state.within = !!(history.state && history.state.within);
    var page = q.get("resource") ? "pageView" : q.get("work") || q.get("mine") ? "workView" : "listView";
    var shown = page;
    try {
      $("msgView").hidden = true;
      if (page === "listView") {
        document.title = "Resources";
        var first = !state.basics;
        await RS.basics();
        if (mark !== place) return;
        var view = q.get("view"), views = { all: 1, chapter: 1, mine: 1, committee: state.committee };
        state.view = views[view] ? view : "all";
        show(shown);
        Array.prototype.forEach.call($("tabs").children, function (b) { b.setAttribute("aria-selected", String(b.dataset.view === state.view)); });
        $("catalogueView").hidden = state.view !== "all" && state.view !== "chapter";
        $("mineView").hidden = state.view !== "mine"; $("committeeView").hidden = state.view !== "committee";
        await (state.view === "mine" ? openMine() : state.view === "committee" ? RS.committee(q.get("part") || "own") : openCatalogue(first));
        if (mark !== place) return;
        window.scrollTo(0, kept);
        if (away) {
          away = false;
          var g = grids[state.view === "mine" ? "mine" : state.view === "committee" ? q.get("part") || "own" : "catalogue"];
          if (g) g.focus();
        }
        return;
      }
      show(null);
      var stop = CBMBusy.loading(document.querySelector("main"));
      try {
        if (page === "pageView") await openPage(q.get("resource"));
        else await RS.work(q.get("work") || q.get("mine"), !!q.get("mine"));
      } finally { stop(); }
      if (mark !== place) return;
      show(page); window.scrollTo(0, 0); away = true;
      var title = $(page).querySelector("h2"); title.tabIndex = -1; title.focus();
    } catch (e) { if (mark === place) fail(e, page !== "listView"); }
  }
  RS.route = route;
  function show(page) { ["listView", "pageView", "workView"].forEach(function (v) { $(v).hidden = v !== page; }); }

  window.addEventListener("popstate", route);
  document.addEventListener("DOMContentLoaded", function () {
    $("tabs").addEventListener("click", function (ev) {
      var b = ev.target.closest("[data-view]"); if (!b) return;
      kept = 0; go({ view: b.dataset.view });
    });
    document.querySelectorAll("[role=tablist]").forEach(function (list) {
      list.addEventListener("keydown", function (ev) {
        var way = ev.key === "ArrowRight" ? 1 : ev.key === "ArrowLeft" ? -1 : 0; if (!way) return;
        var tabs = Array.prototype.filter.call(list.children, function (b) { return !b.hidden; });
        var next = tabs[(tabs.indexOf(document.activeElement) + way + tabs.length) % tabs.length];
        ev.preventDefault(); next.focus();
      });
    });
    document.querySelectorAll("[data-act=suggest]").forEach(function (b) { b.addEventListener("click", suggest); });
    $("describeBtn").addEventListener("click", describe);
    $("openBtn").addEventListener("click", function () { catalogue().openChosen(); });
    $("openMineBtn").addEventListener("click", function () { grids.mine.openChosen(); });
    $("retryBtn").addEventListener("click", function () { state.basics = null; route(); });
    $("msgBackBtn").addEventListener("click", function () { go({ view: "all" }, true); });
    RS.wire();
    route();
  });
})();
