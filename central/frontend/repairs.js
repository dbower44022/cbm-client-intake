/* The verification and repair of defects (#170,
 * prds/170-defect-resolution-plan.md, task 2): on the Reports screen the
 * month's spending, the program and what waits for a Developer, with one
 * column and one filter in the grid; on a problem's page the Verification tab,
 * with its findings, its plan and its repair.
 *
 * Shown to the support team and the committee, and only while
 * DEFECT_VERIFICATION is on (`repairsOn` in /session): off, every function
 * here answers with nothing and the page is as it was. Every rule is the
 * server's (central/repairs/service.py): `whyNot` carries the words of a
 * refusal, shown when the button is pressed (UI-8). Findings, plans, changes
 * and comments are other people's text: they are set as text, never as HTML.
 * Every action opens a pop-up (UI-10). */
(function () {
  "use strict";

  var CS = window.CS;
  var el = CS.el;
  var work = null;            // one report's findings, plan and repair
  var workId = null;
  var host = null;            // where the tab draws
  var GROUP_TONE = { developer: "amber", support: "amber", program: "navy", done: "grey", none: "grey" };
  var STAGE_TONE = { release: "green", stopped: "red", plan_rejected: "grey", repair_rejected: "grey" };
  var RESULT_TONE = { reproduced: "amber", not_reproduced: "grey", duplicate: "navy", already_fixed: "green", needs_full: "amber" };
  var CONFIDENCE = { verified: "Verified", partly: "Partly verified", uncertain: "Uncertain" };
  var STATUS = { confirmed: "Confirmed", cant_reproduce: "Can't reproduce", as_designed: "As designed", duplicate: "Duplicate",
    fixed: "Fixed", needs_info: "Needs information" };
  var DECIDED = { approved: "Approved", returned: "Returned", rejected: "Rejected", replaced: "Replaced by a newer one", waiting: "Waiting" };
  var ASKED = { "new": "A new problem is verified by itself", again: "Asked for by ", full: "The full report was released by ",
    returned: "Returned by ", approved: "Approved by " };

  function on() { var me = CS.me(); return !!(me && me.repairsOn && me.seesReports); }
  function kit() { return CS.reports.kit; }
  function when(x) { return kit().when(x); }
  function money(n) { return "$" + Number(n || 0).toFixed(2); }
  function word(tone, text) { return el("span", "cs__status cs__rpword cs__status--" + tone, text); }
  function button(label, run) {
    var b = el("button", "cbm-button cbm-button--secondary", label); b.type = "button";
    b.addEventListener("click", run); return b;
  }
  function path(rest) { return "/repairs/reports/" + encodeURIComponent(workId) + (rest || ""); }
  function plural(n, one, many) { return n + " " + (n === 1 ? one : many); }

  // --- the Reports screen: a column and a filter --------------------------------------

  /* Declared for the shared toolbar (UI-31), drawn by gridbar.js. */
  var FILTERS = [
    { key: "repairs", label: "Verification and repair", kind: "several",
      options: [{ value: "developer", label: "Waits for a Developer" }, { value: "support", label: "Waits for the support team" },
        { value: "program", label: "Waits for the program" }, { value: "done", label: "Nothing to do" },
        { value: "none", label: "Not verified" }],
      test: function (r, value) {
        return CBMGridBar.listOf(value).some(function (v) { return ((r.repairWork || {}).group || "none") === v; });
      } },
  ];
  function filters() { return on() ? FILTERS : []; }
  function column(table) {
    if (!on() || table.querySelector("th[data-col=repairs]")) return;
    var th = el("th", null, "Verification and repair"); th.dataset.col = "repairs"; th.dataset.kind = "name";
    table.querySelector("th[data-col=summary]").before(th);
  }
  function cell(tr, r) {
    if (!on()) return;
    var w = r.repairWork || {};
    CS.cell(tr, r.kind === "problem" && w.stage !== "closed" ? word(STAGE_TONE[w.stage] || GROUP_TONE[w.group] || "grey", w.words || "Not verified") : "",
      ["developer", "support", "program", "done", "none"].indexOf(w.group || "none"));
  }

  // --- the Reports screen: spending, the program, and what waits ------------------------

  function monthName(m) {
    var p = String(m).split("-");
    return new Date(+p[0], +p[1] - 1, 1).toLocaleDateString(undefined, { month: "long" });
  }
  function overview() {
    var box = document.getElementById("repairsPanel");
    if (!on()) { if (box) box.hidden = true; return Promise.resolve(); }
    return CS.api("/repairs/overview").then(drawOverview).catch(function (e) {
      if (e.status === 401) return CS.showLogin(e.message);
      box.hidden = false; box.textContent = "";
      head(box, "Verification and repair");
      var p = el("div", "cs__rprow"); p.appendChild(el("span", null, "This panel could not load. " + e.message));
      p.appendChild(button("Try again", overview)); box.appendChild(p);
    });
  }
  function head(box, title) {
    var h = el("div", "cbm-panel__head"); h.appendChild(el("h2", "cbm-panel__title", title)); box.appendChild(h);
  }
  function line(ul, mark, text, action) {
    var li = el("li", "cbm-row cs__rprow");
    if (mark) li.appendChild(mark);
    li.appendChild(el("span", "cs__rptext", text));
    if (action) li.appendChild(action);
    ul.appendChild(li);
  }
  function drawOverview(d) {
    var box = document.getElementById("repairsPanel");
    box.hidden = false; box.textContent = "";
    head(box, "Verification and repair");
    var ul = el("ul", "cbm-rows"); box.appendChild(ul);
    var left = d.budget <= 0 ? "The month's limit is $0, so nothing runs. An administrator sets it in System Settings."
      : money(d.spent) + " of " + money(d.budget) + " spent in " + monthName(d.month)
        + (d.aside > 0 ? ", " + money(d.aside) + " of it set aside for work under way" : "") + "."
        + (d.blocked ? " " + plural(d.blocked, "report waits", "reports wait") + " for money." : "")
        + (d.oneMore ? " " + d.oneMore + " allowed one more run." : "");
    line(ul, d.budget > 0 && d.left <= 0 ? word("red", "Limit reached") : d.warning ? word("amber", "Over 80 percent") : null, left,
      button("Allow one more run", function () { askOneMore(d); }));
    var p = d.program;
    line(ul, p.silent ? word("red", "Silent") : null,
      !p.keyIssued ? "The program that does this work is not set up yet: no key was issued for it."
        : (p.lastHeardAt ? "The program was last heard from on " + when(p.lastHeardAt) + "." : "The program has not been heard from yet.")
          + (d.queued ? " " + plural(d.queued, "report waits", "reports wait") + " for it." : "")
          + (p.silent ? " That is more than a day. Check that its computer is on." : ""));
    d.waiting.forEach(function (r) {
      line(ul, word("amber", r.words), "", button(r.reference + ": " + r.title, function () { CS.reports.open(r.id, "reports", false, "verification"); }));
    });
    if (!d.waiting.length) line(ul, null, "Nothing waits for a Developer.");
  }
  function askOneMore(d) {
    var title = "Allow one more run";
    if (d.oneMoreWhyNot) { CS.message(title, d.oneMoreWhyNot); return; }
    CS.confirm(title, "The next report that waits starts now, although this month's limit of " + money(d.budget)
      + " does not leave enough for it. It may cost up to its own ceiling. Only one run starts.", "Allow one more run", async function (m) {
      drawOverview(await CS.api("/repairs/one-more", { method: "POST", body: {} }));
      m.close();
    });
  }

  // --- the Verification tab -----------------------------------------------------------------

  function tabs() { return on() ? [["verification", "Verification"]] : []; }
  function draw(box, report) {
    host = box;
    if (workId === report.id && work) paint();
    else { work = null; workId = report.id; }
    var id = report.id, loading = CS.api(path()).then(function (d) { if (workId === id) { work = d; paint(); } });
    if (!work && window.CBMBusy && CBMBusy.loading) CBMBusy.loading(box, loading);
    return loading.catch(function (e) {
      if (e.status === 401) return CS.showLogin(e.message);
      box.textContent = "";
      var p = el("div", "cs__rprow"); p.appendChild(el("span", null, "The verification could not load. " + e.message));
      p.appendChild(button("Try again", function () { work = null; draw(box, report); })); box.appendChild(p);
    });
  }
  /* Every half minute: drawn again only when something changed, so a person
     reading a plan is not sent back to the top. */
  function poll() {
    var id = workId;
    return CS.api(path()).then(function (d) {
      if (workId !== id || !host || !host.isConnected || JSON.stringify(d) === JSON.stringify(work)) return;
      work = d; paint();
    }).catch(function (e) { if (e.status === 401) CS.showLogin(e.message); });
  }

  function paint() {
    host.textContent = "";
    var bar = el("div", "cs__bar cs__rpbar");
    bar.appendChild(button(work.runs.length ? "Verify again" : "Verify", askVerify));
    bar.appendChild(button("Release the full report", askFull));
    bar.appendChild(button("See what Claude reads", seeCleaned));
    host.appendChild(bar);
    drawStands(host);
    if (work.found) drawFound(host);
    if (work.plan) drawPlan(host);
    if (work.repair) drawRepair(host);
    drawEarlier(host);
  }
  function questions(p, list) {
    var box = el("div", "cs__qabox cs__rpqa");
    list.forEach(function (q) {
      if (!q[1] || (Array.isArray(q[1]) && !q[1].length)) return;
      var d = el("div", "cs__qa"); d.appendChild(el("p", "cs__q", q[0]));
      if (q[1] instanceof Node) d.appendChild(q[1]);
      else if (Array.isArray(q[1])) {
        var ul = el("ul", "cs__a cs__rplist");
        q[1].forEach(function (x) { ul.appendChild(x instanceof Node ? x : el("li", null, x)); });
        d.appendChild(ul);
      } else d.appendChild(el(q[2] ? "pre" : "p", q[2] ? "cs__bodytext" : "cs__a", q[1]));
      box.appendChild(d);
    });
    p.appendChild(box);
    return box;
  }

  function next() {
    var n = {
      none: "Nobody has asked for a verification of this report. The support team can, with Verify.",
      closed: "The report is closed, so nothing more is done. Reopened, it can be verified again.",
      waiting: "The program takes it the next time it asks for work, every five minutes while its computer is on.",
      verifying: "The program is reading the cleaned report and trying to see the defect for itself.",
      needs_full: "The cleaned report is not enough. The support team decides whether Claude may read the full report this once.",
      plan_early: "The support team confirms the report first, with Change status. Then a Developer can approve the plan.",
      plan_waits: "A Developer approves the plan, returns it with a comment, or rejects it. Nothing is built before that.",
      queued: work.repairsOn ? "The program starts the repair when " + money(work.repairCeiling) + " is left of the month's limit."
        : "Repairs are not switched on yet, so the approved plan waits.",
      repairing: "The program is making the repair and testing it. Nothing is released.",
      repair_early: "The support team confirms the report first, with Change status. Then a Developer can approve the repair.",
      repair_waits: "A Developer approves the repair for release, returns it with a comment, or rejects it.",
      release: "The coordinator releases exactly this commit, as any other fix. Nothing is released from here.",
      plan_rejected: "Nothing more happens unless the support team asks for it to be verified again.",
      repair_rejected: "Nothing more happens unless the support team asks for it to be verified again.",
      stopped: "The support team can ask for it to be verified again.",
      found: "The program sets no status. The support team decides what happens to the report, with Change status.",
    }[work.stage] || "";
    return work.waitsForMoney ? "It waits for money: this month's limit does not leave enough. " + n : n;
  }
  function drawStands(box) {
    var dl = kit().facts(kit().panel(box, "Where it stands", true)), last = work.runs[0];
    kit().fact(dl, "Now", word(STAGE_TONE[work.stage] || GROUP_TONE[work.group], work.words));
    kit().fact(dl, "Next", next());
    if (!last) return;
    kit().fact(dl, "Asked for", when(last.askedAt) + ". " + asked(last));
    if (last.state === "running") kit().fact(dl, "Started", last.silent
      ? "The program stopped answering. The work is offered again when it returns." : when(last.startedAt));
    if (last.stoppedWhy) kit().fact(dl, "Why the last run stopped", last.stoppedWhy);
    if (last.comment) kit().fact(dl, "The Developer's comment", last.comment);
    kit().fact(dl, "Cost so far", money(work.runs.reduce(function (n, r) { return n + r.cost; }, 0)));
  }
  function asked(r) { return r.how === "new" ? ASKED["new"] + "." : ASKED[r.how] + (r.askedBy || "the central system") + "."; }

  function drawFound(box) {
    var r = work.found, f = r.findings, p = kit().panel(box, "What the program found", true);
    var dl = kit().facts(p);
    kit().fact(dl, "Result", word(RESULT_TONE[r.result], r.resultWords));
    kit().fact(dl, "How sure it is", (CONFIDENCE[f.confidence] || "") + (f.confidenceWhy ? ": " + f.confidenceWhy : ""));
    kit().fact(dl, "Read", r.full ? "The full report, released by " + r.askedBy : "The cleaned report");
    if (f.testedVersion) kit().fact(dl, "Version tested", f.testedVersion);
    if (f.duplicateOf) kit().fact(dl, "Repeats", duplicate(f.duplicateOf));
    if (f.fixedIn) kit().fact(dl, "Fixed in", "Version " + f.fixedIn);
    if (f.suggestedStatus) kit().fact(dl, "Status it suggests", STATUS[f.suggestedStatus] || f.suggestedStatus);
    kit().fact(dl, "Finished", when(r.endedAt));
    var q = questions(p, [["What it did", f.did], ["What it saw", f.saw], ["What is missing from the cleaned report", f.missing],
      ["Why there is no plan", f.noPlanWhy], ["What it could not verify", f.notVerified],
      ["Test records it made, gone by the next morning", f.testRecords], ["A question it suggests for the reporter", f.question]]);
    if (f.question) q.appendChild(button("Ask the reporter this", function () { CS.reports.askQuestion(f.question); }));
  }
  function duplicate(reference) {
    var hit = CS.reports.kit.byReference(reference);
    return hit ? CS.reports.kit.openLink(hit.id, hit.reference + " " + hit.title) : reference;
  }
  function files(list, outside) {
    return list.map(function (f) {
      var li = el("li"); li.appendChild(el("strong", null, f.path));
      if (outside && outside.indexOf(f.path) >= 0) { li.appendChild(document.createTextNode(" ")); li.appendChild(word("amber", "Not in the plan")); }
      if (f.why) li.appendChild(document.createTextNode(": " + f.why));
      return li;
    });
  }
  function decision(dl, x) {
    if (x.state === "waiting") kit().fact(dl, "Decision", word("amber", "Waits for a Developer"));
    else kit().fact(dl, "Decision", word(x.state === "approved" ? "green" : "grey", DECIDED[x.state] || x.state)),
      x.decidedBy && kit().fact(dl, "Decided", when(x.decidedAt) + " by " + x.decidedBy);
    if (x.comment) kit().fact(dl, "Comment", x.comment);
  }
  function choices(p, what, thing) {
    var bar = el("div", "cs__bar cs__rpbar cs__rpchoices");
    [["approve", "Approve the " + thing], ["return", "Return the " + thing], ["reject", "Reject the " + thing]].forEach(function (c) {
      bar.appendChild(button(c[1], function () { askDecide(what, c[0], c[1]); }));
    });
    p.appendChild(bar);
  }
  function drawPlan(box) {
    var x = work.plan, p = kit().panel(box, "The plan, version " + x.version, true), dl = kit().facts(p);
    decision(dl, x);
    kit().fact(dl, "Written", when(x.madeAt));
    kit().fact(dl, "The repair should cost", money(x.cost));
    questions(p, [["Know this first", x.first], ["The cause", x.cause], ["Files to change", files(x.files)], ["What members will notice", x.notice],
      ["The test that proves it", x.test], ["Risks", x.risks]]);
    choices(p, "plan", "plan");
  }
  function drawRepair(box) {
    var x = work.repair, p = kit().panel(box, "The finished repair", true), dl = kit().facts(p);
    decision(dl, x);
    kit().fact(dl, "Commit", x.commit);
    kit().fact(dl, "Branch", x.branch);
    kit().fact(dl, "Finished", when(x.madeAt));
    kit().fact(dl, "How sure it is", (CONFIDENCE[x.confidence] || "") + (x.confidenceWhy ? ": " + x.confidenceWhy : ""));
    var tests = el("span", null, x.suite.passed + " passed, " + x.suite.failed + " failed, " + x.suite.skipped + " skipped");
    if (x.suite.failed) { tests.appendChild(document.createTextNode(" ")); tests.appendChild(word("red", "Tests fail")); }
    kit().fact(dl, "The full test suite", tests);
    if (x.outside.length) kit().fact(dl, "Files outside the plan", word("amber", plural(x.outside.length, "file", "files")));
    var q = questions(p, [["What changed", x.changed], ["What members will notice", x.notice], ["Files changed", files(x.files, x.outside)],
      ["Commit messages", x.commits], ["The test", x.test.name], ["The test before the repair", x.test.before, true], ["The test now", x.test.after, true],
      ["The same steps, repeated", x.reproduction], ["What it could not verify", x.notVerified],
      ["Test records it made, gone by the next morning", x.testRecords]]);
    if (x.pictures.length) {
      var shots = el("div", "cs__rpshots");
      x.pictures.forEach(function (s) {
        var fig = el("figure"), img = el("img", "cs__shot");
        img.alt = (s.moment === "before" ? "Before: " : "After: ") + s.label;
        img.src = "/central/api" + path("/pictures/" + encodeURIComponent(s.id));
        img.addEventListener("error", function () { img.replaceWith(el("p", null, "The picture could not load.")); });
        fig.appendChild(el("figcaption", "cs__q", (s.moment === "before" ? "Before: " : "After: ") + s.label));
        fig.appendChild(img); shots.appendChild(fig);
      });
      q.appendChild(shots);
    }
    q.appendChild(button("See every line that changed", seePatch));
    choices(p, "repair", "repair");
  }
  function drawEarlier(box) {
    var rest = work.runs.slice(1);
    if (!rest.length && !work.olderPlans.length && !work.olderRepairs.length) return;
    var p = kit().panel(box, "Earlier", true), wrap = el("div", "cs__qabox"); p.appendChild(wrap);
    function fold(title, list) {
      var d = el("details", "cs__body"); d.appendChild(el("summary", null, title)); questions(d, list); wrap.appendChild(d);
    }
    rest.forEach(function (r) {
      var f = r.findings || {};
      fold(when(r.askedAt) + " · " + (r.kind === "repair" ? "Repair" : "Verification") + " · "
        + (r.state === "stopped" ? "Stopped" : r.resultWords || "Finished") + " · " + money(r.cost),
      [["Asked for", asked(r)], ["Comment", r.comment], ["Why it stopped", r.stoppedWhy], ["What it had so far", f.soFar],
        ["What it did", f.did], ["What it saw", f.saw], ["What was missing", f.missing],
        ["Cost", r.costKnown ? "" : "The program never said what part of this cost, so the whole ceiling counts against the month."]]);
    });
    work.olderPlans.forEach(function (x) {
      fold("Plan, version " + x.version + " · " + DECIDED[x.state] + (x.decidedBy ? " by " + x.decidedBy : ""),
        [["Comment", x.comment], ["The cause", x.cause], ["Files to change", files(x.files)], ["What members will notice", x.notice],
          ["The test that proves it", x.test], ["Risks", x.risks]]);
    });
    work.olderRepairs.forEach(function (x) {
      fold("Repair at commit " + x.commit.slice(0, 12) + " · " + DECIDED[x.state] + (x.decidedBy ? " by " + x.decidedBy : ""),
        [["Comment", x.comment], ["What changed", x.changed]]);
    });
  }

  // --- the actions ----------------------------------------------------------------------------

  async function send(m, what, body) {
    m.say("");
    try {
      work = await CS.api(path("/" + what), { method: "POST", body: body || {} });
      m.close(); paint(); CS.reports.reloadList();
    } catch (e) { CS.failed(e, m); }
  }
  function askVerify() {
    var title = work.runs.length ? "Verify again" : "Verify";
    if (work.whyNot.verify) { CS.message(title, work.whyNot.verify); return; }
    CS.confirm(title, "The program reads the cleaned report and tries to see the defect for itself. This counts against the month's limit. "
      + (work.plan && work.plan.state === "waiting" ? "The plan that waits now cannot be approved until it finishes, and its findings take that plan's place." : ""),
    title, function (m) { return send(m, "verify"); });
  }
  function askFull() {
    var title = "Release the full report";
    if (work.whyNot.full) { CS.message(title, work.whyNot.full); return; }
    var m = CS.modal(title, true);
    m.body.appendChild(el("p", null, "Claude reads this report as you see it, for one verification: the screenshot, the reporter's name, and every name, number and value in it. Any later verification gets the cleaned report again."));
    m.body.appendChild(el("p", null, "The program says this is missing: " + work.found.findings.missing));
    m.button("Release the full report", "main", function () { return send(m, "full"); });
    m.button("Cancel", "close", m.close);
    m.show();
  }
  function askDecide(what, choice, title) {
    var plan = what === "plan", x = plan ? work.plan : work.repair;
    var why = work.whyNot[what] || (choice === "approve" ? work.whyNot.approve : "");
    if (why) { CS.message(title, why); return; }
    var m = CS.modal(title, true), named = plan ? "version " + x.version + " of the plan" : "commit " + x.commit.slice(0, 12);
    m.body.appendChild(el("p", null, {
      planapprove: "You approve " + named + ", as it is shown here. The program then makes the repair and tests it. Nothing is released: the finished repair needs a second approval.",
      planreturn: "You return " + named + ". The program verifies the report again with your comment and writes a new plan.",
      planreject: "You reject " + named + ". Nothing is built, and the report keeps its status.",
      repairapprove: "You approve " + named + " for release, and no other. The coordinator releases it as any other fix. Nothing is released by this button.",
      repairreturn: "You return " + named + ". The program repairs the defect again with your comment and offers a new commit.",
      repairreject: "You reject " + named + ". It is not released, and the report keeps its status.",
    }[what + choice]));
    if (!plan && choice === "approve" && x.outside.length) {
      m.body.appendChild(el("p", "cs__missing", plural(x.outside.length, "file", "files") + " outside the plan changed: " + x.outside.join(", ")));
    }
    var t = el("textarea", "cs__ta"); t.rows = 4; t.maxLength = 4000;
    CS.field(m.body, { approve: "Comment", "return": "What should change", reject: "Why not" }[choice], t,
      choice === "reject" ? "The support team and the committee read it." : "Claude reads it. Leave out names and client details.", choice !== "approve");
    m.button(title, "main", function () {
      if (choice !== "approve" && !t.value.trim()) { m.say(choice === "return" ? "Write what should change." : "Write why not."); return; }
      var body = { decision: choice, comment: t.value };
      if (plan) body.version = x.version; else body.commit = x.commit;
      return send(m, what, body);
    });
    var cancel = m.button("Cancel", "close", function () {
      if (!t.value.trim() || cancel.dataset.armed) { m.close(); return; }
      cancel.dataset.armed = "1"; m.say("Discard what you wrote? Click Cancel again to discard it.");
    });
    m.show(); t.focus();
  }

  // --- reading more -----------------------------------------------------------------------------

  async function seePatch() {
    var m = CS.modal("Every line that changed");
    m.button("Close", "close", m.close);
    m.show();
    try {
      var d = await CS.api(path("/patch")), pre = el("pre", "cs__rppatch");
      m.body.appendChild(el("p", null, "Commit " + d.commit));
      d.patch.split("\n").forEach(function (text) {
        pre.appendChild(el("span", /^\+(?!\+\+)/.test(text) ? "cs__rpadd" : /^-(?!--)/.test(text) ? "cs__rpdel" : null, text + "\n"));
      });
      m.body.appendChild(pre);
    } catch (e) { CS.failed(e, m); }
  }
  async function seeCleaned() {
    var m = CS.modal("What Claude reads of this report");
    m.button("Close", "close", m.close);
    m.show();
    try {
      var c = (await CS.api(path("/cleaned"))).cleaned;
      m.body.appendChild(el("p", null, "This is the cleaned copy a verification starts from. A word in square brackets stands where something was taken out. Cleaning takes out too much rather than too little, and an uncommon name in small letters can still be missed."));
      questions(m.body, [["Title", c.title], ["What were you trying to do?", c.trying], ["What happened?", c.happened],
        ["What did you expect?", c.expected], ["The conversation", c.conversation.map(function (x) { return (x.from === "reporter" ? "The reporter: " : "Support: ") + x.text; })],
        ["Left out whole", c.withheld.map(function (x) { return x.what + ". " + x.why; })],
        ["Replaced", c.removed.map(function (x) { return "In \u201c" + x.where + "\u201d: " + x.what + (x.count > 1 ? ", " + x.count + " times" : ""); })],
        ["Everything it is given", JSON.stringify(c, null, 2), true]]);
    } catch (e) { CS.failed(e, m); }
  }

  CS.repairs = { on: on, filters: filters, column: column, cell: cell, overview: overview, tabs: tabs, draw: draw, poll: poll };
})();
