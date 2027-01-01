/* Resources: the chapter's resources committee (#158, task 7; RS3, RS15), and
 * the page of one resource for the people working on it, a member's own
 * suggestion included.
 *
 * Our resources: every one our chapter made, drafts and retired ones too.
 * Three queues: members' suggestions, problems reported on our resources, and
 * what was sent to the network with the central Committee's answer. The server
 * refuses every action here to anyone outside the committee's team. */
(function () {
  "use strict";
  var RS = window.RS, $ = RS.$, el = RS.el, api = RS.api, post = RS.post, state = RS.state, quiet = RS.quiet;
  function item(id) { return "/committee/items/" + encodeURIComponent(id); }
  function version(id, v) { return item(id) + "/versions/" + encodeURIComponent(v); }

  // --- words -------------------------------------------------------------------------------------
  var STATUS = { draft: ["Draft", "grey"], submitted: ["Waiting for the network", "amber"],
                 published: ["Published", "green"], retired: ["Retired", "grey"],
                 suggested: ["Suggested", "amber"], declined: ["Suggestion declined", "grey"] };
  /* A member's suggestion is a draft the committee has not taken up. */
  function statusOf(r) {
    return r.status !== "draft" ? r.status : r.suggestion === "waiting" ? "suggested" : r.suggestion === "declined" ? "declined" : "draft";
  }
  function statusWord(r) {
    var s = STATUS[statusOf(r)] || [r.status, "navy"], out = el("span");
    out.appendChild(RS.word(s[0], s[1]));
    if (r.submitted && r.status === "published") { out.appendChild(document.createTextNode(" · ")); out.appendChild(RS.word("Waiting for the network", "amber")); }
    return out;
  }
  var ANSWER = { waiting: ["Waiting", "amber"], approved: ["Approved", "green"], returned: ["Returned", "amber"], declined: ["Declined", "grey"] };
  function answerWord(s) { var w = ANSWER[s] || [s, "navy"]; return RS.word(w[0], w[1]); }
  function fileWord(f) {
    if (f.state === "passed") return RS.word("Checked", "green");
    if (f.state === "refused") return RS.word("Not accepted", "red");
    return f.state === "waiting" ? RS.word("Being checked", "amber") : RS.word("Not sent completely", "amber");
  }

  // --- the grids (each with the shared toolbar, which RS.grid gives it) ---------------------------------
  function statusFilter(label, map, field) {
    return { key: "status", label: label, kind: "several", field: field, notSet: false,
             options: Object.keys(map).map(function (k) { return { value: k, label: map[k][0] }; }) };
  }
  var make = {
    own: function () {
      return RS.grid("own", {
        noun: "resource|resources", askTitle: "Open resource", widths: { added: 118 },
        filters: [statusFilter("Status", STATUS, statusOf), RS.filters.category, RS.filters.audience, RS.filters.listed],
        empty: "Your chapter has made no resources yet. Choose Add a resource to make the first one.",
        href: function (r) { return "?work=" + encodeURIComponent(r.id); }, open: function (id) { RS.go({ work: id }); },
        cells: function (r) {
          return [r.title, statusWord(r), r.category, RS.AUDIENCE[r.audience], RS.typeWord(r.type), r.version || "",
            r.listed ? "Yes" : "", r.createdBy, { v: RS.day(r.createdAt), sort: r.createdAt || "" }];
        } });
    },
    suggestions: function () {
      return RS.grid("suggestions", {
        noun: "suggestion|suggestions", askTitle: "Open suggestion", empty: "No suggestions are waiting.",
        href: function (r) { return "?work=" + encodeURIComponent(r.id); }, open: function (id) { RS.go({ work: id }); },
        cells: function (r) {
          return [r.title, r.createdBy, { v: RS.day(r.createdAt), sort: r.createdAt || "" }, r.category, r.suggestionNote];
        } });
    },
    flags: function () {
      return RS.grid("flags", {
        noun: "problem|problems", askTitle: "Problems", empty: "No problems are waiting for an answer.",
        href: function (f) { return "?work=" + encodeURIComponent(f.resourceId); }, open: answerFlag,
        cells: function (f) { return [f.title, f.version || "", f.by, { v: RS.day(f.at), sort: f.at || "" }, f.note]; } });
    },
    submissions: function () {
      return RS.grid("submissions", {
        noun: "resource|resources", askTitle: "Open resource",
        filters: [statusFilter("Answer", ANSWER, "status")],
        empty: "Your chapter has sent no resource to the network yet. Open one of your resources and choose Send to the network.",
        href: function (s) { return where(s, true); }, open: function (id) { RS.go(where(row("submissions", id))); },
        cells: function (s) {
          return [s.title || "A resource", answerWord(s.status), s.submittedBy, { v: RS.day(s.submittedAt), sort: s.submittedAt || "" },
            { v: RS.day(s.decidedAt), sort: s.decidedAt || "" }, s.decisionNote];
        } });
    },
  };
  /* An approved resource is the network's from then on, so its page is the readers' one. */
  function where(s, text) {
    var to = s.status === "approved" ? { resource: s.resourceId } : { work: s.resourceId };
    return text ? "?" + new URLSearchParams(to) : to;
  }
  function row(name, id) { return RS.grids[name].rows.filter(function (r) { return r.id === id; })[0]; }
  function grid(name) { return RS.grids[name] || make[name](); }

  RS.committee = async function (part) {
    if (!make[part]) part = "own";
    Object.keys(make).forEach(function (k) { $(k + "Part").hidden = k !== part; });
    Array.prototype.forEach.call($("parts").children, function (b) { b.setAttribute("aria-selected", String(b.dataset.part === part)); });
    var g = grid(part), queues = api("/committee/queues").then(function (q) {
      count("suggestions", q.suggestions.length); count("flags", q.flags.length);
      count("submissions", q.submissions.filter(function (s) { return s.status === "waiting"; }).length);
      return q;
    });
    var asked = part === "own" ? Promise.all([api("/committee/own"), queues]).then(function (a) { return a[0].resources; })
      : queues.then(function (q) { return q[part]; });
    g.set(await CBMBusy.loading($(part + "Part"), asked));
  };
  function count(part, n) {
    var b = $("parts").querySelector("[data-part=" + part + "]"), old = b.querySelector(".rs__n");
    if (old) old.remove();
    if (n) b.appendChild(el("span", "rs__n", String(n)));
  }

  function answerFlag(id) {
    var f = row("flags", id); if (!f) return;
    RS.grids.flags.choose(id);
    var form = el("div", "rs__form"), reply = RS.area("", 2000, 4), how = null;
    var said = el("div", "rs__field rs__field--wide");
    said.appendChild(el("p", "rs__label", f.by + " wrote on " + RS.day(f.at) + (f.version ? ", about version " + f.version : "")));
    said.appendChild(el("p", "rs__text", f.note)); form.appendChild(said);
    var set = RS.radios("Your answer", [["fixed", "It is fixed"], ["not_a_problem", "It is not a problem"]], "", function (v) { how = v; });
    form.appendChild(set);
    var fr = RS.field("Your reply", reply, { need: "Required", size: "wide", help: "The person who reported it reads this.",
      check: function () { return reply.value.trim() ? "" : "Write a reply."; } });
    form.appendChild(fr);
    CBMDialog.open({ title: "Problem with " + f.title, body: form, dirty: function () { return !!reply.value.trim(); },
      actions: [
        { label: "Open the resource", run: function (dlg) {
          if (reply.value.trim()) { dlg.say("Send your answer first, or choose Cancel."); return false; }
          RS.go({ work: f.resourceId }); } },
        { label: "Send answer", main: true, run: function (dlg) {
          if (!how) { dlg.say("Choose whether it is fixed or is not a problem."); return false; }
          if (!RS.ready([fr], dlg)) return false;
          return post("/committee/flags/" + encodeURIComponent(id) + "/decide", { status: how, reply: reply.value }).then(function () { RS.route(); });
        } }] });
  }

  // --- our chapter's list (RS9) ------------------------------------------------------------------------
  RS.list = function (r, after) {
    var on = !r.listed, open = r.audience === "public";
    // One the chapter made is under Our chapter already (#175): say what the press adds.
    var words = r.owner === "central"
      ? "“" + r.title + "” will show under Our chapter" + (open ? ", and on your chapter's public Resources page once that page is switched on."
        : ". Only resources for the Public show on a public page.")
      : "“" + r.title + "” is under Our chapter already, because your chapter made it. This marks it as on your chapter's list" + (open
        ? ", and it will show on your chapter's public Resources page once that page is switched on."
        : ". Only resources for the Public show on a public page.");
    CBMDialog.open({ size: "compact", title: on ? "Put on our chapter's list" : "Take off our chapter's list",
      body: on ? words
        : "“" + r.title + "” will leave your chapter's list. The resource itself stays, and members still find it under All chapters.",
      actions: [{ label: on ? "Put on our list" : "Take off our list", main: true, run: function () {
        return post(item(r.id) + "/list", { listed: on }).then(function () { RS.changed(); after(); });
      } }] });
  };

  // --- making and changing -----------------------------------------------------------------------------------
  function details(r) {
    var title = RS.input(r.title, "text", 200), about = RS.area(r.description, 5000, 4), cat = RS.categorySelect(r.categoryId);
    var forWhom = RS.select([["members", "Members"], ["clients", "Clients"], ["public", "Public"]], r.audience || "members");
    var out = { fields: [
      RS.field("Title", title, { need: "Required", check: function () { return title.value.trim() ? "" : "Enter a title."; } }),
      RS.field("Category", cat, { size: "short", need: "Needed to publish" }),
      RS.field("For", forWhom, { size: "short", help: "Clients see Clients and Public resources, never Members." }),
      RS.field("Description", about, { need: "Needed to publish", size: "wide", help: "People read it to choose. Say what it is and who it helps." })] };
    out.values = function () { return { title: title.value, description: about.value, categoryId: cat.value, audience: forWhom.value }; };
    out.audience = forWhom;
    var was = JSON.stringify(out.values());
    out.dirty = function () { return JSON.stringify(out.values()) !== was; };
    return out;
  }
  /* What a version holds: a file, with a transcript for a video, or a public video's address. */
  function content(form, only, held) {
    var kind = "file", c = {}, film = !!held && held.files.some(function (f) { return f.role === "main" && f.type === "video" && f.state === "passed"; });
    var url = RS.input("", "url", 1000);
    var fFile = RS.fileField(film ? "Another video or file" : "The file", "main", { need: film ? "" : "Required",
      help: "Word, PowerPoint, Excel, PDF, PNG, JPEG or MP4. It may not carry macros or other files inside it." });
    var fWords = RS.fileField("The video's transcript", "transcript", { help: "Optional. A .txt, .vtt or .srt file. The draft summary is made from it." });
    var fUrl = RS.field("The video's address", url, { need: "Required", size: "wide", help: "Anyone can open it, so the resource must be for the Public.",
      check: function () { return /^https:\/\/\S+\.\S+/.test(url.value.trim()) ? "" : "Enter a full web address starting with https://."; } });
    function draw() {
      fFile.hidden = kind !== "file"; fUrl.hidden = kind === "file";
      fWords.hidden = kind !== "file" || (fFile.pick.file() ? fFile.pick.type() !== "video/mp4" : !film);
    }
    if (!only) form.appendChild(RS.radios("What it is", [["file", "A file, or a video you send"], ["site", "A video on a public website"]], kind,
      function (v) { kind = v; draw(); }));
    var old = fFile.pick.changed;
    fFile.pick.changed = function () { old(); draw(); };
    c.fields = [fFile, fWords, fUrl];
    c.fields.forEach(function (f) { form.appendChild(f); });
    c.url = function () { return kind === "site" ? url.value.trim() : ""; };
    c.files = function () { return kind === "site" ? [] : [fFile, fWords].filter(function (f) { return !f.hidden && f.pick.file(); }).map(function (f) { return f.pick; }); };
    c.dirty = function () { return !!(url.value.trim() || fFile.pick.file() || fWords.pick.file()); };
    draw();
    return c;
  }
  function reader(id) { return function () { return api(item(id)).then(function (d) { return d.resource; }); }; }
  /* A pop-up that makes something once, then sends its files; pressed again
     after a refusal, it sends a new file to the same draft. */
  function sendingForm(o) {
    var form = el("div", "rs__form"), at = null, done = false, parts = o.build(form), t = RS.transfer(form);
    CBMDialog.open({ title: o.title, body: form,
      onCloseRequest: function (dlg) {
        if (t.busy) { t.close(dlg); return; }
        if (!at && parts.dirty()) {
          dlg.ask("Discard what you entered?", [{ label: "Discard it", run: function () { dlg.close(); } }], "Keep editing");
        } else dlg.close();
      },
      onClose: function () { if (at) { RS.changed(); RS.go({ work: at.resource }, o.stay); } },
      actions: [{ label: o.action, main: true, keepOpen: true, run: async function (dlg) {
        if (t.busy) { dlg.say("The file is still being sent."); return false; }
        if (done) { dlg.close(); return false; }
        if (!RS.ready(parts.fields, dlg)) return false;
        at = await o.make(at);
        var files = parts.files();
        if (files.length) await t.run(files, at, reader(at.resource));
        done = true; dlg.close();
        return false;
      } }] });
  }
  function add() {
    var d, c, id = null;
    sendingForm({ title: "Add a resource", action: "Add as a draft",
      build: function (form) {
        d = details({}); d.fields.forEach(function (f) { form.appendChild(f); });
        c = content(form);
        return { fields: d.fields.concat(c.fields), files: c.files, dirty: function () { return d.dirty() || c.dirty(); } };
      },
      make: async function (at) {
        if (at) return at;
        var url = c.url();
        if (url && d.values().audience !== "public") throw new Error("A video on a public website can be seen by anyone, so choose Public under For. To keep a video for members or clients, send the video itself.");
        if (!id) id = (await post("/committee/new", d.values())).resourceId;
        var v = await post(item(id) + "/versions/new", { changeNote: "First version", videoUrl: url });
        return { resource: id, version: v.versionId };
      } });
  }
  function addVersion(r) {
    var note = RS.area("", 2000), c;
    sendingForm({ title: "Add a version of " + r.title, action: "Add as a draft", stay: true,
      build: function (form) {
        var f = RS.field("What changed", note, { need: "Required", size: "wide", help: "Everyone who can see the resource reads this.",
          check: function () { return note.value.trim() ? "" : "Say what changed in this version."; } });
        form.appendChild(f); c = content(form);
        return { fields: [f].concat(c.fields), files: c.files, dirty: function () { return !!note.value.trim() || c.dirty(); } };
      },
      make: async function (at) {
        return at || { resource: r.id, version: (await post(item(r.id) + "/versions/new", { changeNote: note.value, videoUrl: c.url() })).versionId };
      } });
  }
  function sendAgain(r, v, mine) {
    var form = el("div", "rs__form"), c = content(form, true, v), t = RS.transfer(form), sent = false;
    CBMDialog.open({ title: "Send a file for " + r.title, body: form,
      onCloseRequest: function (dlg) { t.close(dlg); }, onClose: function () { if (sent) RS.route(); },
      actions: [{ label: "Send file", main: true, keepOpen: true, run: async function (dlg) {
        if (t.busy) { dlg.say("The file is still being sent."); return false; }
        if (!RS.ready(c.fields, dlg)) return false;
        if (!c.files().length) { dlg.say("Choose a file or a transcript first."); return false; }
        sent = true;
        await t.run(c.files(), { resource: r.id, version: v.id }, mine ? function () { return api("/mine/" + r.id).then(function (d) { return d.resource; }); } : reader(r.id));
        dlg.close();
        return false;
      } }] });
  }
  function edit(r) {
    var form = el("div", "rs__form"), d = details(r);
    d.fields.forEach(function (f) { form.appendChild(f); });
    CBMDialog.open({ title: "Edit " + r.title, body: form, dirty: d.dirty,
      actions: [{ label: "Save", main: true, run: function (dlg) {
        if (!RS.ready(d.fields, dlg)) return false;
        var now = d.values(), changed = {};
        Object.keys(now).forEach(function (k) { if (now[k] !== (r[k] || "")) changed[k] = now[k]; });
        if (!Object.keys(changed).length) return undefined;
        return post(item(r.id) + "/edit", changed).then(function () { RS.changed(); RS.route(); });
      } }] });
  }
  function drafts(r) { return r.versions.filter(function (v) { return v.number == null; }); }
  function readyToRead(v) {
    if (v.files.some(function (f) { return f.state !== "passed"; })) return false;
    return !!v.videoUrl || v.files.some(function (f) { return f.role === "main" && f.state === "passed"; });
  }

  /* Publishing is the committee's approval (RS3), its check of the summary included (RS11). */
  function publish(r) {
    var v = drafts(r).filter(readyToRead)[0];
    if (!v) {
      RS.tell("Publish", r.status === "retired" ? "This resource is retired, so it cannot be published."
        : drafts(r).some(function (d) { return d.files.some(function (f) { return f.role === "transcript" && f.state === "refused"; }); })
          ? "The draft's transcript was not accepted. " + RS.STUCK + " Choose Send the draft's file under Other Actions."
        : drafts(r).length ? "The draft has no file that passed its check yet. Send its file, or wait until the check is done."
        : "There is no draft to publish. Choose Add a version under Other Actions first.");
      return;
    }
    if (!r.description || !r.categoryId) {
      RS.tell("Publish", "Write a description and choose a category first: people read them to choose. Choose Edit details under Other Actions.");
      return;
    }
    var form = el("div", "rs__form"), words = RS.area(v.summary, 10000, 9), was = v.summary, unseen = false, note = el("p", "rs__help rs__field--wide");
    note.setAttribute("role", "status");
    var f = RS.field("What is inside", words, { size: "wide", help: "A summary of the content. Search reads it, and so do the people who may see the resource. Open the file and check it before you publish." });
    form.appendChild(f); form.appendChild(note);
    CBMDialog.open({ title: "Publish " + r.title, body: form, dirty: function () { return words.value !== was; },
      actions: [
        { label: "Open the file", keepOpen: true, run: function () { return RS.open(r.id, { versionId: v.id }, !!v.videoUrl).catch(quiet); } },
        { label: "Publish", main: true, run: async function () {
          // A draft that is not in the box must not be published unread, so an empty box is saved as such.
          if (words.value !== v.summary || unseen) { await post(version(r.id, v.id) + "/summary", { summary: words.value }); v.summary = was = words.value; unseen = false; }
          await post(version(r.id, v.id) + "/publish");
          RS.changed(); RS.route();
        } }] });
    // No draft will come: the published version's summary is the start, for the committee to correct (#175).
    function startFromLast(why) {
      var last = r.versions.filter(function (x) { return x.id === r.currentVersionId; })[0];
      if (!last || !last.summary || words.value.trim()) { note.textContent = why; return; }
      words.value = was = last.summary;
      note.textContent = why + " The box starts with the summary of version " + last.number + ". Correct it for this version before you publish.";
    }
    // A draft of the summary is made once a version, when it is opened for approval.
    if (!v.summary) {
      note.textContent = "Claude is writing a draft of the summary. This can take up to a minute and a half. You can write it yourself meanwhile.";
      unseen = true;
      post(version(r.id, v.id) + "/summary", {}, 110000).then(function (d) {
        if (d.summary && words.value.trim()) { note.textContent = "Claude's draft was not used, because you wrote your own."; return; }
        if (d.summary) { words.value = was = v.summary = d.summary; unseen = false; }
        if (d.summary || d.late) note.textContent = d.message;
        else startFromLast(d.message);
      }, function (e) {
        if (e.timeout || e.status === 504 || e.status === 524 || e instanceof TypeError)
          note.textContent = "No answer came yet. Close this window, then choose Publish again in a minute or two: a finished draft is kept and will be here. You can also write the summary by hand.";
        else startFromLast("No draft was written: " + e.message + " Write the summary by hand.");
      });
    }
  }
  function submit(r) {
    var ready = drafts(r).filter(readyToRead).slice(0, 1), current = r.versions.filter(function (v) { return v.id === r.currentVersionId; });
    var choices = ready.concat(current);
    if (r.submitted) { RS.tell("Send to the network", "This resource is already waiting for the central Committee's answer."); return; }
    if (!choices.length) { RS.tell("Send to the network", "There is no version to send yet. Add a file and wait until it has passed its check."); return; }
    var form = el("div", "rs__form"), note = RS.area("", 2000), chosen = choices[0].id;
    form.appendChild(el("p", "rs__field rs__field--wide", "The central Committee decides whether every chapter may use it. While it waits, nobody can change it. If it is approved, the network looks after it from then on."));
    if (choices.length > 1) form.appendChild(RS.radios("Which version", choices.map(function (v) {
      return [v.id, v.number == null ? "The draft: " + v.changeNote : "Version " + v.number + ", published"]; }), chosen, function (v) { chosen = v; }));
    form.appendChild(RS.field("Your note to the central Committee", note, { size: "wide" }));
    CBMDialog.open({ title: "Send " + r.title + " to the network", body: form, dirty: function () { return !!note.value.trim(); },
      actions: [{ label: "Send to the network", main: true, run: function () {
        return post(item(r.id) + "/submit", { versionId: chosen, note: note.value }).then(function () { RS.changed(); RS.route(); });
      } }] });
  }
  function retire(r) {
    if (r.status === "retired") { RS.tell("Retire", "This resource is already retired."); return; }
    CBMDialog.open({ title: "Retire " + r.title, size: "compact",
      body: "Nobody will find or open it any more, on any list or page. Its versions and history are kept, but it cannot be brought back.",
      actions: [{ label: "Retire resource", danger: true, run: function () {
        return post(item(r.id) + "/retire").then(function () { RS.changed(); RS.route(); });
      } }] });
  }
  function decide(r, decision) {
    var no = decision === "declined", form = el("div", "rs__form"), reply = RS.area("", 2000, 4);
    var f = RS.field("Your reply to " + (r.createdBy || "the member"), reply, { need: no ? "Required" : "Optional", size: "wide",
      check: function () { return no && !reply.value.trim() ? "Say why, so the member knows." : ""; } });
    form.appendChild(f);
    CBMDialog.open({ title: no ? "Decline this suggestion" : "Take up this suggestion", body: form, dirty: function () { return !!reply.value.trim(); },
      actions: [{ label: no ? "Decline suggestion" : "Take it up as a draft", main: true, run: function (dlg) {
        if (!RS.ready([f], dlg)) return false;
        return post(item(r.id) + "/suggestion", { decision: decision, reply: reply.value }).then(function () { RS.route(); });
      } }] });
  }

  // --- one resource, for the people working on it ---------------------------------------------------------------
  RS.work = async function (id, mine) {
    await RS.basics();
    var box = $("workView"), r = (await api(mine ? "/mine/" + encodeURIComponent(id) : item(id))).resource;
    var able = state.committee && !mine;
    box.textContent = "";
    document.title = r.title + " · Resources";
    box.appendChild(mine ? RS.back("My suggestions", { view: "mine" }) : RS.back("Committee", { view: "committee" }));
    if (r.suggestion === "waiting") box.appendChild(banner(r, able));
    else if (mine && r.suggestionReply) box.appendChild(replied(r));
    var acts = able ? [RS.button("Publish", function () { publish(r); }, true), RS.menu(function () {
      var draft = drafts(r)[0];
      return [
        { label: "Edit details", run: function () { edit(r); } },
        { label: "Add a version", run: function () { addVersion(r); } },
        { label: "Send the draft's file", run: function () {
          if (!draft) RS.tell("Send the draft's file", "There is no draft. Choose Add a version first.");
          else if (draft.videoUrl) RS.tell("Send the draft's file", "The draft points to a video on a website, so it holds no file. Choose Add a version to send one.");
          else sendAgain(r, draft);
        } },
        { label: r.listed ? "Take off our list" : "Put on our list", line: true, run: function () {
          if (r.status !== "published") RS.tell("Put on our list", "Publish the resource first; then put it on your chapter's list.");
          else RS.list(r, RS.route);
        } },
        { label: "Send to the network", run: function () { submit(r); } },
        { label: "See the page members see", run: function () {
          if (r.status !== "published") RS.tell("The page members see", "Members cannot see it until it is published.");
          else RS.go({ resource: r.id });
        } },
        { label: "Retire", line: true, run: function () { retire(r); } }];
    })] : null;
    var top = RS.panel(r.title, acts);
    top.body.appendChild(RS.facts([[mine ? "Answer" : "Status", mine ? RS.suggestionWord(r) : statusWord(r)], ["Category", r.category || "Not set"],
      ["For", RS.AUDIENCE[r.audience]], ["Type", RS.typeWord(r.type)], ["On our chapter's list", able ? (r.listed ? "Yes" : "No") : ""],
      ["Added by", (r.createdBy || "A member") + ", " + RS.day(r.createdAt)]]));
    var about = el("p", r.description ? "rs__text" : "rs__text rs__none", r.description || "No description yet");
    about.style.marginTop = "12px"; top.body.appendChild(about);
    box.appendChild(top);
    var versions = RS.panel("Versions"), ul = el("ul", "rs__list");
    r.versions.forEach(function (v) { ul.appendChild(versionRow(r, v, mine)); });
    if (!r.versions.length) ul.appendChild(el("li", "rs__none", "No version yet. Choose Add a version under Other Actions."));
    versions.body.replaceWith(ul); box.appendChild(versions);
    if (r.submissions.length && able) {
      var sent = RS.panel("Sent to the network"), sl = el("ul", "rs__list");
      r.submissions.forEach(function (s) {
        var li = el("li"), h = el("div", "rs__itemhead");
        h.appendChild(answerWord(s.status)); h.appendChild(el("span", "rs__muted", "Sent by " + (s.submittedBy || "a member") + ", " + RS.day(s.submittedAt)
          + (s.decidedAt ? "; answered " + RS.day(s.decidedAt) : "")));
        li.appendChild(h);
        if (s.note) { li.appendChild(el("p", "rs__label", "Our note")); li.appendChild(el("p", "rs__note", s.note)); }
        if (s.decisionNote) { li.appendChild(el("p", "rs__label", "The central Committee's note")); li.appendChild(el("p", "rs__note", s.decisionNote)); }
        sl.appendChild(li);
      });
      sent.body.replaceWith(sl); box.appendChild(sent);
    }
    // A file that is still being checked: look again by itself while the page is open.
    clearTimeout(RS.work.again);
    if (r.versions.some(function (v) { return v.files.some(function (f) { return f.state === "waiting"; }); })) {
      var here = location.search;
      RS.work.again = setTimeout(function () {
        if (location.search === here && !document.querySelector("dialog[open]")) RS.route();
      }, 8000);
    }
  };
  function banner(r, able) {
    var b = el("section", "rs__banner"), h = el("div", "rs__itemhead");
    h.appendChild(el("b", null, able ? "Suggested by " + (r.createdBy || "a member") : "Your suggestion is waiting for the committee's answer"));
    if (able) {
      var a = el("div", "rs__itemacts");
      a.appendChild(RS.button("Take it up", function () { decide(r, "taken"); }));
      a.appendChild(RS.button("Decline it", function () { decide(r, "declined"); }));
      h.appendChild(a);
    }
    b.appendChild(h);
    if (r.suggestionNote) { b.appendChild(el("p", "rs__label", able ? "Note to the committee" : "Your note to the committee")); b.appendChild(el("p", "rs__note", r.suggestionNote)); }
    return b;
  }
  function replied(r) {
    var b = el("section", "rs__banner");
    b.appendChild(el("p", "rs__label", "The committee's reply")); b.appendChild(el("p", "rs__note", r.suggestionReply));
    return b;
  }
  function versionRow(r, v, mine) {
    var li = el("li"), h = el("div", "rs__itemhead"), acts = el("div", "rs__itemacts"), name = v.number == null ? "Draft" : "Version " + v.number;
    h.appendChild(el("b", null, name));
    if (v.id === r.currentVersionId) h.appendChild(RS.word("Current", "green"));
    h.appendChild(el("span", "rs__muted", v.publishedAt ? "Published " + RS.day(v.publishedAt) + (v.approvedBy ? " by " + v.approvedBy : "")
      : "Added " + RS.day(v.createdAt) + (v.createdBy ? " by " + v.createdBy : "")));
    h.appendChild(acts); li.appendChild(h);
    li.appendChild(el("p", "rs__note", v.changeNote));
    function open(label, body, site) {
      var b = RS.button(label, function () { RS.open(r.id, body, site).catch(quiet); });
      b.setAttribute("aria-label", label + ", " + name); acts.appendChild(b);
    }
    if (v.videoUrl) {
      li.appendChild(el("p", "rs__note rs__muted", "A video on a public website: " + v.videoUrl));
      open("Open video", { versionId: v.id }, true);
    }
    v.files.forEach(function (f) {
      var p = el("p", "rs__note");
      p.appendChild(el("span", null, (f.role === "transcript" ? "Transcript" : RS.typeWord(f.type) || "File") + ", " + RSSend.words(f.size) + ": "));
      p.appendChild(fileWord(f));
      if (f.message) p.appendChild(el("span", null, ". " + f.message));
      if (f.state === "refused" && f.role === "transcript") p.appendChild(el("span", null, " " + RS.STUCK));
      li.appendChild(p);
      if (f.state === "passed") open(f.role === "transcript" ? "Open transcript" : "Open file", { versionId: v.id, role: f.role });
    });
    if (v.number == null && !v.videoUrl) {
      if (!v.files.some(function (f) { return f.role === "main"; })) li.appendChild(el("p", "rs__note rs__none", "No file yet"));
      if (mine && r.suggestion === "waiting" && !readyToRead(v)) acts.appendChild(RS.button("Send the file", function () { sendAgain(r, v, true); }));
    }
    return li;
  }

  RS.wire = function () {
    $("parts").addEventListener("click", function (ev) {
      var b = ev.target.closest("[data-part]"); if (b) RS.go({ view: "committee", part: b.dataset.part });
    });
    $("openOwnBtn").addEventListener("click", function () { grid("own").openChosen(); });
    $("addBtn").addEventListener("click", add);
    $("openSuggestionBtn").addEventListener("click", function () { grid("suggestions").openChosen(); });
    $("answerFlagBtn").addEventListener("click", function () { grid("flags").openChosen(); });
    $("openFlagBtn").addEventListener("click", function () {
      var f = row("flags", grid("flags").chosen);
      if (f) RS.go({ work: f.resourceId }); else RS.tell("Open resource", "Choose a problem in the list first.");
    });
    $("openSubmissionBtn").addEventListener("click", function () { grid("submissions").openChosen(); });
  };
})();
