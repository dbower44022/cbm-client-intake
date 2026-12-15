/* The Feedback panel (feedback surveys, phases 8 and 9; decisions 3 and 4,
 * 11-20-26; asking for feedback, rulings FS1 to FS6, 12-14-26,
 * prds/feedback-send-plan.md): the surveys sent, the responses about an
 * engagement, a mentor or an event, one response's answers, Mark follow-up
 * done, and the one pop-up that asks a client for feedback. One drawing,
 * three hosts: Client Management's Feedback tab (a mentor), Mentor
 * Administration's Feedback tab and Event Administration's (staff).
 *
 *   var panel = CBMFeedback.mount(hostEl, {
 *     key: "mentorsessions.feedback",      // the shared grid's memory key; the
 *                                          // answers are a grid under the one
 *                                          // shared toolbar (UI-31): no filter,
 *                                          // the count and Options
 *     load: function () { return fetch… }, // -> {available, reason, responses, sent}
 *     detail: function (id) { … },         // -> one response, with sections
 *     markDone: function (id, note) { … }, // staff only; omit for a mentor
 *     about: "engagement" | "mentor" | "event",  // which "About" column
 *     figures: true,                       // staff hosts only (FS6): the average
 *                                          // and the net promoter score. A mentor's
 *                                          // host leaves it out and sees no figures.
 *     toolbar: [buttonEl, …],              // the host's own buttons
 *     openId: "<response id>",             // open at once (an alert's link)
 *     emailLink: function (address) { … }, // -> a compose link (UI-14); optional
 *     send: {                              // hosts that ask for feedback; omit on events
 *       preview: function (params) { … },  // -> the pop-up's payload; creates nothing
 *       send: function (body) { … },       // Send: link, email and record together
 *       remind: function (linkId, body) { … },
 *       cancel: function (row) { … },
 *       engagements: function () { … },    // staff only: [{id, name, status}]
 *     },
 *   });
 *   panel.reload();  panel.openSend();     // the Send feedback survey pop-up
 *
 * The pop-up (FS1) shows, before anything is created: who it goes to, with
 * the address; the survey's questions as the client will see them; the email
 * exactly as it will go; and what is already out. The email is fixed but for
 * a mentor's optional personal note (FS2). While a survey is open the main
 * button reads Send a reminder (FS4).
 *
 * Answers stand out from questions (Doug 11-16-26): each question a small
 * grey label, each answer dark in a tinted box. Buttons are never disabled:
 * a press that cannot act says why. Every text is set with textContent; the
 * one exception is the email preview, which is the server's own escaped
 * HTML shown in a frame that runs no script. */
(function (root) {
  "use strict";

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }

  // A date in full, in the member's own format where the shared formatter
  // is loaded (UI-32), else "Dec 9, 2026".
  function fmtDate(v) {
    if (!v) return "";
    var d = new Date(String(v).replace(" ", "T") + (/[zZ]|[+-]\d\d:?\d\d$/.test(v) ? "" : "Z"));
    if (isNaN(d)) return String(v);
    if (root.CBMFormat && root.CBMFormat.date) return root.CBMFormat.date(d);
    return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  }

  function scoreClass(s) {
    if (s === null || s === undefined || s === "") return "fb__score is-none";
    if (s <= 6) return "fb__score is-low";
    if (s <= 8) return "fb__score is-mid";
    return "fb__score is-high";
  }

  // Net promoter score: % of 9-10 minus % of 0-6, over answered scores.
  function summary(rows) {
    var scores = rows.map(function (r) { return r.score; })
      .filter(function (s) { return typeof s === "number"; });
    var open = rows.filter(function (r) { return r.needsFollowUp && !r.followUpDone; }).length;
    if (!scores.length) return { count: rows.length, open: open };
    var sum = scores.reduce(function (a, b) { return a + b; }, 0);
    var pro = scores.filter(function (s) { return s >= 9; }).length;
    var det = scores.filter(function (s) { return s <= 6; }).length;
    return { count: rows.length, open: open, avg: sum / scores.length,
             nps: Math.round(100 * (pro - det) / scores.length), scored: scores.length };
  }

  function followText(r) {
    if (!r.needsFollowUp) return "";
    return r.followUpDone ? "Done" + (r.followUpDoneAt ? " " + fmtDate(r.followUpDoneAt) : "")
                          : "Needs follow-up";
  }

  function answers(sections) {
    var wrap = el("div", "fb__answers");
    (sections || []).forEach(function (sec) {
      var block = el("section", "fb__section");
      block.appendChild(el("h4", "fb__sectitle", sec.title));
      (sec.items || []).forEach(function (it) {
        var qa = el("div", "fb__qa");
        qa.appendChild(el("p", "fb__q", it.label));
        var a = el("div", "fb__a" + (it.answered ? "" : " is-blank"));
        a.textContent = it.answered ? (it.values || []).join(", ") : "Not answered";
        qa.appendChild(a);
        block.appendChild(qa);
      });
      wrap.appendChild(block);
    });
    return wrap;
  }


  // The summary line (FS6): a mentor's host shows the count of answers and
  // nothing else; a staff host adds the average, the net promoter score and
  // the follow-ups still open.
  function summaryText(rows, figures) {
    var s = summary(rows);
    if (!s.count) return "";
    var parts = [s.count + (s.count === 1 ? " response" : " responses")];
    if (!figures) return parts[0];
    if (s.scored) {
      parts.push("average " + s.avg.toFixed(1) + " out of 10");
      parts.push("net promoter score " + (s.nps > 0 ? "+" : "") + s.nps);
    }
    if (s.open) parts.push(s.open + " to follow up");
    return parts.join(" · ");
  }

  function esc(t) {
    return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#x27;");
  }

  // The mentor's personal note as the email carries it (FS2). The twin of
  // feedback/email.py note_html, held equal by tests/test_feedback_send.py:
  // plain text, every character escaped, a blank line a new paragraph, a
  // line break kept, nothing made a link.
  function noteHtml(note) {
    var text = String(note || "").replace(/\r\n/g, "\n").replace(/\r/g, "\n").trim();
    if (!text) return "";
    return text.split("\n\n").map(function (para) {
      var lines = para.split("\n").map(function (l) { return l.trim(); })
        .filter(function (l) { return l; }).map(esc);
      return lines.length ? "<p>" + lines.join("<br>") + "</p>" : "";
    }).join("");
  }

  var STATE_WORDS = { waiting: "Waiting", answered: "Answered", cancelled: "Cancelled", expired: "Expired" };

  // What a survey's state reads on the list (FS5): a coloured word, then
  // its date.
  function stateText(row) {
    var word = STATE_WORDS[row.state] || "";
    if (row.state === "waiting" && row.until) return [word, "open until " + fmtDate(row.until)];
    if (row.state === "answered" && row.answeredAt) return [word, fmtDate(row.answeredAt)];
    // A survey the closing survey replaced (FS9) is Cancelled, with the reason.
    if (row.state === "cancelled" && row.cancelledAt) {
      return [word, (row.cancelReason ? row.cancelReason + " on " : "") + fmtDate(row.cancelledAt)];
    }
    if (row.state === "expired" && row.until) return [word, fmtDate(row.until)];
    return [word, ""];
  }

  function remindersText(list) {
    if (!list || !list.length) return "";
    return (list.length === 1 ? "1 reminder: " : list.length + " reminders: ")
      + list.map(fmtDate).join(" \u00b7 ");
  }

  // What is already out for one contact, in sentences (FS1 (d), FS4).
  function openText(contact) {
    var open = (contact && contact.open) || [];
    if (!open.length) {
      return ["Nothing is waiting for an answer from " + ((contact && contact.name) || "this contact") + "."];
    }
    var out = [];
    open.forEach(function (o) {
      var line = "A survey was sent to " + (o.toName || contact.name || o.toAddress) + " on "
        + fmtDate(o.sentAt) + " and has not been answered. It stays open until "
        + fmtDate(o.until) + ".";
      if (o.why) line += " " + o.why + ".";
      if (o.reminders && o.reminders.length) {
        line += " " + (o.reminders.length === 1 ? "A reminder went on " : "Reminders went on ")
          + o.reminders.map(fmtDate).join(" and ") + ".";
      }
      out.push(line);
    });
    out.push("A second survey cannot be sent while this one is open. Send a reminder, which "
      + "repeats the same link, or cancel the survey on the Feedback tab and then send a new one.");
    return out;
  }

  function newToken() {
    if (root.crypto && root.crypto.randomUUID) return root.crypto.randomUUID();
    return "t" + Date.now().toString(36) + Math.random().toString(36).slice(2, 14);
  }

  // One pop-up (UI-10, UI-18): the shared CBMDialog where the page has it,
  // else this file's own <dialog> with the same rules: a title and buttons
  // that never scroll away, no corner x, no close on an outside click,
  // Cancel or Close rightmost, Escape does what it does, a message in the
  // foot, and the keyboard returned to the button that opened it (UI-34).
  function popup(o) {
    var handle = { closed: false };
    function runner(a) {
      return function (btn) {
        var out;
        try { out = a.run(handle, btn); } catch (err) { handle.say(err && err.message ? err.message : String(err)); return; }
        if (out && typeof out.then === "function") {
          var stop = root.CBMBusy && root.CBMBusy.start ? root.CBMBusy.start(btn) : function () {};
          out.then(stop, function (err) { stop(); handle.say((err && err.message) || "That did not work. Try again."); });
        }
      };
    }
    if (root.CBMDialog && root.CBMDialog.open) {
      var d = root.CBMDialog.open({
        title: o.title, body: o.body, size: o.size || "large", close: o.close || "Cancel",
        onClose: function () { handle.closed = true; if (o.onClose) o.onClose(); },
        actions: (o.actions || []).map(function (a) {
          var go = runner(a);
          return { label: a.label, main: !!a.main, keepOpen: true,
                   run: function (dd, btn) { go(btn); return false; } };
        }),
      });
      handle.el = d.el; handle.body = d.body;
      handle.say = function (t) { d.say(t); };
      handle.close = function () { d.close(); };
      handle.mainButton = d.el.querySelector(".cbm-dlg__btn--main");
      handle.title = d.el.querySelector(".cbm-dlg__title");
      return handle;
    }
    var opener = document.activeElement;
    var dlg = el("dialog", "fb__dialog fb__dialog--" + (o.size || "large"));
    var tid = "fbPop" + Date.now();
    dlg.setAttribute("aria-labelledby", tid);
    var head = el("div", "fb__dhead");
    var title = el("h3", "fb__dtitle", o.title || ""); title.id = tid;
    head.appendChild(title);
    var body = el("div", "fb__dbody");
    if (o.body) body.appendChild(o.body);
    var foot = el("div", "fb__dfoot");
    var note = el("p", "fb__dnote"); note.hidden = true;
    note.setAttribute("role", "alert"); note.setAttribute("data-cbm-inline", "");
    var buttons = el("div", "fb__dbuttons");
    (o.actions || []).forEach(function (a) {
      var b = el("button", "cbm-button" + (a.main ? "" : " cbm-button--secondary"), a.label);
      b.type = "button";
      if (a.main) { b.setAttribute("data-main", ""); handle.mainButton = b; }
      var go = runner(a);
      b.addEventListener("click", function () { go(b); });
      buttons.appendChild(b);
    });
    var closeBtn = el("button", "cbm-button cbm-button--secondary", o.close || "Cancel");
    closeBtn.type = "button";
    buttons.appendChild(closeBtn);
    foot.appendChild(note); foot.appendChild(buttons);
    dlg.appendChild(head); dlg.appendChild(body); dlg.appendChild(foot);
    handle.el = dlg; handle.body = body; handle.title = title;
    handle.say = function (t) { note.textContent = t || ""; note.hidden = !t; };
    handle.close = function () {
      if (handle.closed) return;
      handle.closed = true;
      try { dlg.close(); } catch (e) { /* already closed */ }
      dlg.remove();
      if (o.onClose) o.onClose();
      if (opener && opener.focus && document.contains(opener)) opener.focus();
    };
    closeBtn.addEventListener("click", handle.close);
    dlg.addEventListener("cancel", function (ev) { ev.preventDefault(); handle.close(); });
    dlg.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter" || ev.shiftKey || ev.isComposing) return;
      var t = ev.target;
      if (!t || t.tagName !== "INPUT" || /^(button|submit|checkbox|radio|file)$/.test(t.type)) return;
      if (handle.mainButton) { ev.preventDefault(); handle.mainButton.click(); }
    });
    document.body.appendChild(dlg);
    dlg.showModal();
    var first = body.querySelector("input, select, textarea, button, a[href]") || handle.mainButton || closeBtn;
    if (first) first.focus();
    return handle;
  }

  function section(title, cls) {
    var s = el("section", "fbs__sec" + (cls ? " " + cls : ""));
    s.appendChild(el("h4", "fbs__h", title));
    return s;
  }

  function labelled(text, control, id) {
    var wrap = el("div", "fbs__field");
    var lab = el("label", "fbs__label", text);
    control.id = id; lab.htmlFor = id;
    wrap.appendChild(lab); wrap.appendChild(control);
    return wrap;
  }

  // The Send feedback survey pop-up (FS1 to FS4). `api` is the host's
  // opts.send; `ctx` is {linkId, engagementId} for a reminder opened from a
  // row; `done(result, kind)` runs after a real send.
  function sendDialog(api, ctx, done, onError) {
    ctx = ctx || {};
    var token = newToken();
    var data = null;          // the preview payload
    var chosen = "";          // contact id
    var busy = false;
    var staff = typeof api.engagements === "function";
    var engagements = staff ? (api.engagements() || []) : [];
    var params = { engagementId: ctx.engagementId || "", survey: "mentoring-feedback", link: ctx.linkId || "" };

    // Three parts, side by side on a wide window so the whole of it is on
    // one screen: who and what is out (and the note); the email; the questions.
    var wrap = el("div", "fbs");
    var main = el("div", "fbs__to");
    var mail = el("div", "fbs__email");
    var side = el("div", "fbs__ask");
    wrap.appendChild(main); wrap.appendChild(mail); wrap.appendChild(side);
    var noteBox = null, counter = null, frame = null;

    var handle = popup({
      title: ctx.linkId ? "Send a reminder" : "Send feedback survey",
      body: wrap, size: "large", close: "Cancel",
      actions: [{ label: ctx.linkId ? "Send a reminder" : "Send", main: true, run: press }],
    });

    function contact() {
      return ((data && data.contacts) || []).filter(function (c) { return c.id === chosen; })[0] || null;
    }
    function mode() {
      var c = contact();
      return c && c.message && c.message.kind === "reminder" ? "reminder" : "survey";
    }
    function relabel() {
      if (handle.mainButton) handle.mainButton.textContent = mode() === "reminder" ? "Send a reminder" : "Send";
    }

    function mailHtml() {
      var c = contact();
      if (!c || !c.message) return "";
      var slot = (data.note && data.note.slot) || "";
      var typed = noteBox ? noteHtml(noteBox.value) : "";
      return slot ? c.message.bodyHtml.split(slot).join(typed) : c.message.bodyHtml;
    }
    function paintMail() {
      if (!frame) return;
      var doc = frame.contentDocument;
      if (!doc || !doc.body) return;
      doc.body.innerHTML = mailHtml();
      frame.style.height = Math.max(120, doc.documentElement.scrollHeight + 4) + "px";
    }
    function paintCounter() {
      if (!noteBox || !counter) return;
      var max = data.note.max, n = noteBox.value.length;
      counter.textContent = n + " of " + max + " characters" + (n >= max ? ". The note is full." : "");
      counter.className = "fbs__help" + (n >= max ? " is-full" : "");
    }

    function drawChoosers() {
      var sec = section("Which survey");
      var row = el("div", "fbs__row");
      var eng = el("select", "fbs__select");
      var o0 = el("option", "", "Choose an engagement"); o0.value = ""; eng.appendChild(o0);
      engagements.forEach(function (e) {
        var o = el("option", "", e.name + (e.status ? " (" + e.status + ")" : "")); o.value = e.id;
        eng.appendChild(o);
      });
      eng.value = params.engagementId;
      var sv = el("select", "fbs__select");
      [["mentoring-feedback", "Mentoring feedback"], ["evaluation-feedback", "Evaluation feedback"]]
        .forEach(function (x) { var o = el("option", "", x[1]); o.value = x[0]; sv.appendChild(o); });
      sv.value = params.survey;
      eng.addEventListener("change", function () { params.engagementId = eng.value; chosen = ""; load(); });
      sv.addEventListener("change", function () { params.survey = sv.value; load(); });
      row.appendChild(labelled("Engagement", eng, "fbsEng"));
      row.appendChild(labelled("Survey", sv, "fbsSurvey"));
      sec.appendChild(row);
      return sec;
    }

    function drawTo() {
      var sec = section("To");
      var list = data.contacts || [];
      if (!list.length) {
        sec.appendChild(el("p", "fbs__none", "This engagement has no client contact to ask. Add one "
          + "on the engagement's Contacts tab, then open this window again."));
        return sec;
      }
      var able = list.filter(function (c) { return !c.reason; });
      var ul = el("ul", "fbs__people");
      list.forEach(function (c, i) {
        var li = el("li", "fbs__person" + (c.reason ? " is-refused" : ""));
        var text = el("span", "fbs__who");
        text.appendChild(el("strong", "fbs__name", c.name || "(no name)"));
        text.appendChild(el("span", "fbs__addr", c.address || "no email address"));
        if (c.primary) text.appendChild(el("span", "fbs__tag", "Primary contact"));
        if (c.reason) {
          li.appendChild(text);
          li.appendChild(el("span", "fbs__why", "Cannot be asked: " + c.reason));
        } else if (list.length > 1 && !data.linkId) {
          var id = "fbsTo" + i;
          var radio = el("input"); radio.type = "radio"; radio.name = "fbsTo"; radio.id = id;
          radio.value = c.id; radio.checked = c.id === chosen;
          radio.addEventListener("change", function () { chosen = c.id; drawBody(); });
          var lab = el("label", "fbs__pick"); lab.htmlFor = id;
          lab.appendChild(radio); lab.appendChild(text);
          li.appendChild(lab);
        } else {
          li.appendChild(text);
        }
        ul.appendChild(li);
      });
      sec.appendChild(ul);
      if (!able.length) {
        sec.appendChild(el("p", "fbs__none", "No client contact on this engagement can be asked, "
          + "so nothing can be sent."));
      }
      return sec;
    }

    function drawOut() {
      var sec = section("Already out");
      openText(contact()).forEach(function (line, i) {
        sec.appendChild(el("p", "fbs__out" + (contact() && contact().open.length && i === 0 ? " is-open" : ""), line));
      });
      return sec;
    }

    function drawNote() {
      var sec = section("Your personal note");
      noteBox = el("textarea", "fbs__note");
      noteBox.rows = 5; noteBox.maxLength = data.note.max;
      noteBox.setAttribute("aria-describedby", "fbsNoteHelp");
      var was = wrap.getAttribute("data-note") || "";
      noteBox.value = was;
      noteBox.addEventListener("input", function () {
        wrap.setAttribute("data-note", noteBox.value);
        paintCounter(); paintMail();
      });
      sec.appendChild(labelled("Personal note (optional)", noteBox, "fbsNote"));
      var help = el("p", "fbs__help", "Plain text, up to " + data.note.max + " characters. It goes after "
        + "the greeting, above the standard text. The rest of the email cannot be changed.");
      help.id = "fbsNoteHelp";
      sec.appendChild(help);
      counter = el("p", "fbs__help"); counter.setAttribute("aria-live", "polite");
      sec.appendChild(counter);
      paintCounter();
      return sec;
    }

    function drawMail() {
      var c = contact();
      var sec = section(mode() === "reminder" ? "The reminder email" : "The email");
      if (!c || !c.message) {
        sec.appendChild(el("p", "fbs__none", "There is no email to show, because nobody can be sent one."));
        frame = null;
        return sec;
      }
      var facts = el("dl", "fbs__facts");
      var whose = data.host === "staff" ? "the shared mailbox" : "your own mailbox";
      [["From", data.sending.from ? data.sending.from + " (" + whose + ")" : whose.charAt(0).toUpperCase() + whose.slice(1)],
       ["To", c.name + " <" + c.address + ">"], ["Subject", c.message.subject]].forEach(function (f) {
        facts.appendChild(el("dt", "", f[0])); facts.appendChild(el("dd", "", f[1]));
      });
      sec.appendChild(facts);
      frame = el("iframe", "fbs__mail");
      frame.title = "The email exactly as it will be sent";
      frame.setAttribute("sandbox", "allow-same-origin");
      // Read, never typed in: the keyboard passes over it, so Tab and
      // Escape stay with the pop-up (UI-34). It is as tall as its text.
      frame.setAttribute("tabindex", "-1");
      frame.srcdoc = "<!doctype html><html><head><style>body{font:15px/1.5 Arial,Helvetica,sans-serif;"
        + "margin:14px;word-wrap:break-word}p{margin:0 0 12px}</style></head><body></body></html>";
      frame.addEventListener("load", paintMail);
      sec.appendChild(frame);
      sec.appendChild(el("p", "fbs__help", "The link is shown as its words. It is made when you press "
        + (mode() === "reminder" ? "Send a reminder; a reminder repeats the survey's own link." : "Send.")));
      return sec;
    }

    function drawQuestions() {
      var sv = data.survey;
      var sec = section("What the client will be asked");
      sec.appendChild(el("p", "fbs__stitle", sv.title));
      if (sv.introduction) sec.appendChild(el("p", "fbs__intro", sv.introduction));
      var ol = el("ol", "fbs__qs");
      (sv.questions || []).forEach(function (q) {
        var li = el("li", "fbs__q");
        var line = el("p", "fbs__qtext", q.label);
        if (q.required) line.appendChild(el("span", "fbs__req", "Required"));
        li.appendChild(line);
        li.appendChild(el("p", "fbs__qhow", "Answered with: " + q.how));
        ol.appendChild(li);
      });
      sec.appendChild(ol);
      sec.appendChild(el("p", "fbs__label", "What the client is told about who reads the answers"));
      sec.appendChild(el("p", "fbs__reads", sv.whoReads));
      return sec;
    }

    var focused = false;   // the keyboard was put in the pop-up's first field once

    // A redraw keeps the keyboard where it was (a contact chosen with the
    // arrow keys, a list just changed). The first time there is something to
    // fill in, the keyboard goes to it and never rests on Send (UI-34).
    function drawBody() {
      var was = document.activeElement && wrap.contains(document.activeElement) ? document.activeElement.id : "";
      paintBody();
      var back = was ? document.getElementById(was) : null;
      if (back) { back.focus(); return; }
      if (focused || !data) return;
      var first = main.querySelector("input[type=radio]:checked, textarea, select");
      if (first) { first.focus(); focused = true; }
    }

    function paintBody() {
      main.textContent = ""; mail.textContent = ""; side.textContent = "";
      noteBox = null; counter = null; frame = null;
      if (staff && !ctx.linkId) main.appendChild(drawChoosers());
      if (!data) {
        main.appendChild(el("p", "fbs__none", staff && !params.engagementId
          ? "Choose the engagement to ask about. The email and the questions appear here before anything is sent."
          : "Loading…"));
        relabel();
        return;
      }
      if (!data.sending.available) {
        var stop = el("p", "fbs__stop", data.sending.reason + " Nothing has been created.");
        stop.setAttribute("role", "status"); stop.setAttribute("data-cbm-inline", "");
        main.appendChild(stop);
      }
      main.appendChild(drawTo());
      if (contact()) main.appendChild(drawOut());
      if (data.note.allowed && data.sending.available && contact() && !contact().reason) main.appendChild(drawNote());
      mail.appendChild(drawMail());
      side.appendChild(drawQuestions());
      relabel();
    }

    function failed(e) {
      if (onError && onError(e) === true) { handle.close(); return true; }
      return false;
    }

    function load() {
      handle.say("");
      if (staff && !params.engagementId) { data = null; drawBody(); return Promise.resolve(); }
      var p = api.preview(params).then(function (res) {
        if (handle.closed) return;
        data = res;
        var ids = (res.contacts || []).map(function (c) { return c.id; });
        if (ids.indexOf(chosen) < 0) chosen = res.defaultContactId || "";
        drawBody();
      }, function (e) {
        if (handle.closed || failed(e)) return;
        data = null; drawBody();
        main.textContent = ""; mail.textContent = ""; side.textContent = "";
        if (staff && !ctx.linkId) main.appendChild(drawChoosers());
        var stop = el("p", "fbs__stop", (e && e.message) || "The survey could not be prepared. Nothing was created.");
        stop.setAttribute("data-cbm-inline", "");
        main.appendChild(stop);
      });
      if (root.CBMBusy && root.CBMBusy.loading) root.CBMBusy.loading(wrap, p);
      return p;
    }

    function press() {
      if (busy) { handle.say("Still sending… Wait a moment; this window closes when the email has gone."); return; }
      if (staff && !params.engagementId) { handle.say("Choose the engagement to ask about first. Nothing was sent."); return; }
      if (!data) { handle.say("The survey is not ready yet. Wait for it to load, then press Send."); return; }
      if (!data.sending.available) { handle.say(data.sending.reason + " Nothing was created."); return; }
      var c = contact();
      if (!c) { handle.say("This engagement has no client contact to ask. Nothing was sent."); return; }
      if (c.reason) {
        handle.say(c.name + " cannot be asked: " + c.reason.charAt(0).toLowerCase() + c.reason.slice(1) + ". Nothing was sent.");
        return;
      }
      var kind = mode();
      var body = { contactId: c.id, note: noteBox ? noteBox.value : "", token: token,
                   engagementId: data.engagementId, survey: params.survey };
      busy = true; handle.say("");
      var call = kind === "reminder" ? api.remind(c.open[c.open.length - 1].linkId, body) : api.send(body);
      return call.then(function (res) {
        busy = false;
        handle.close();
        done(res || {}, kind, c);
      }, function (e) {
        busy = false;
        if (failed(e)) return;
        // A failed email, a survey that turned out to be open already, a
        // contact who can no longer be asked: the reason shows in the foot,
        // and the window is redrawn from the server so it says what is true.
        // The token is kept: pressing again is the same send, never a second one.
        var text = (e && e.message) || "That did not work. Nothing was sent.";
        return load().then(function () { handle.say(text); });
      });
    }

    drawBody();
    load();
    return handle;
  }

  function mount(host, opts) {
    opts = opts || {};
    host.innerHTML = "";
    host.classList.add("fb");
    var head = el("div", "fb__head");
    var sumEl = el("p", "fb__summary");
    var tools = el("div", "fb__tools");
    (opts.toolbar || []).forEach(function (b) { tools.appendChild(b); });
    head.appendChild(sumEl); head.appendChild(tools);
    var note = el("p", "fb__notice"); note.hidden = true; note.setAttribute("role", "status");
    // The surveys sent (FS5): a short list above the answers, on the hosts
    // that ask for feedback. A host with no opts.send (events) has none.
    var sentBox = el("section", "fb__sent"); sentBox.hidden = true;
    sentBox.appendChild(el("h4", "fb__subhead", "Surveys sent"));
    var sentEmpty = el("p", "fb__empty", "No surveys have been sent yet.");
    var sentList = el("ul", "fb__sentlist");
    sentBox.appendChild(sentEmpty); sentBox.appendChild(sentList);
    var answersHead = el("h4", "fb__subhead", "Answers"); answersHead.hidden = true;
    var sent = [];
    // The answers: the shared grid under the one shared toolbar (UI-31,
    // frontend/shared/gridbar.js). No filter: the count and Options. The
    // toolbar is drawn into bar; its one line stands in the grid's place
    // when there is no answer yet.
    var bar = el("div", "fb__bar"); bar.hidden = true;
    var table = el("table", "fb__table");
    var thead = el("thead"); var trh = el("tr");
    var aboutLabel = { engagement: "", mentor: "Client", event: "" }[opts.about || ""] || "";
    var cols = [["submitted", "Received"], ["survey", "Survey"], ["moment", "Moment"],
                ["score", "Score"], ["from", "From"]];
    if (aboutLabel) cols.splice(4, 0, ["about", aboutLabel]);
    cols.push(["follow", "Follow-up"]);
    cols.forEach(function (c) { var th = el("th", "", c[1]); th.setAttribute("data-col", c[0]); trh.appendChild(th); });
    thead.appendChild(trh); table.appendChild(thead);
    var tbody = el("tbody"); table.appendChild(tbody);
    table.hidden = true;
    host.appendChild(head); host.appendChild(note); host.appendChild(sentBox);
    host.appendChild(answersHead); host.appendChild(bar); host.appendChild(table);
    var grid = null;
    var rows = [];
    var dialog = null;

    function say(text, kind) {
      note.textContent = text || "";
      note.className = "fb__notice" + (kind ? " is-" + kind : "");
      note.hidden = !text;
    }

    // The count is the toolbar's; the line above keeps only a staff host's
    // figures (FS6), which the count does not say.
    function paintSummary() { sumEl.textContent = opts.figures ? summaryText(rows, true) : ""; }

    function rowButton(label, run) {
      var b = el("button", "cbm-button cbm-button--secondary fb__rowact", label);
      b.type = "button";
      b.addEventListener("click", function () { run(b); });
      return b;
    }

    function paintSent() {
      if (!opts.send) { sentBox.hidden = true; answersHead.hidden = true; return; }
      sentBox.hidden = false; answersHead.hidden = false;
      sentList.textContent = "";
      sentEmpty.hidden = !!sent.length;
      sent.forEach(function (r) {
        var li = el("li", "fb__sentrow");
        var what = el("div", "fb__sentwhat");
        var to = el("p", "fb__sentto");
        to.appendChild(el("strong", "", r.toName || "(no name)"));
        if (r.toAddress) {
          var addr = el("span", "fb__sentaddr");
          addr.appendChild(opts.emailLink ? opts.emailLink(r.toAddress) : document.createTextNode(r.toAddress));
          to.appendChild(addr);
        }
        what.appendChild(to);
        var bits = [fmtDate(r.sentAt), r.survey, r.why];
        if (opts.about === "mentor" && r.company) bits.splice(1, 0, r.company);
        what.appendChild(el("p", "fb__sentfacts", bits.filter(function (x) { return x; }).join(" \u00b7 ")));
        var rem = remindersText(r.reminders);
        if (rem) what.appendChild(el("p", "fb__sentfacts", rem));
        li.appendChild(what);
        var st = stateText(r);
        var state = el("p", "fb__sentstate");
        state.appendChild(el("span", "fb__state is-" + r.state, st[0]));
        if (st[1]) state.appendChild(el("span", "fb__statewhen", st[1]));
        li.appendChild(state);
        var acts = el("div", "fb__sentacts");
        if (r.state === "waiting") {
          acts.appendChild(rowButton("Send a reminder", function () { openSend(r); }));
          acts.appendChild(rowButton("Cancel the survey", function () { cancelDialog(r); }));
        } else if (r.state === "answered") {
          acts.appendChild(rowButton("Open the answer", function () {
            if (r.responseId) { open(r.responseId); return; }
            popup({ title: "The answer is not here yet", size: "compact", close: "Close",
                    body: el("p", "fb__ptext", "This survey was answered on " + fmtDate(r.answeredAt)
                      + ", but its answer is not in the list below. It may still be on its way to the "
                      + "CRM, or it may be one you do not have access to. Reload the tab in a few minutes.") });
          }));
        }
        li.appendChild(acts);
        sentList.appendChild(li);
      });
    }

    // After a real send or reminder: say so, and show it on the list.
    function sendDone(res, kind, contact) {
      var who = (res && res.toName) || (contact && contact.name) || "the client";
      var addr = (res && res.toAddress) || (contact && contact.address) || "";
      var text = (kind === "reminder" ? "A reminder was sent to " : "The survey was sent to ")
        + who + (addr ? " (" + addr + ")" : "") + "."
        + (res && res.until ? " The survey stays open until " + fmtDate(res.until) + "." : "");
      say(text, "success");
      if (res && res.warning) {
        popup({ title: kind === "reminder" ? "The reminder was sent" : "The survey was sent",
                size: "compact", close: "Close", body: el("p", "fb__ptext", res.warning) });
      }
      reload();
    }

    function openSend(row) {
      if (!opts.send) return null;
      return sendDialog(opts.send, row ? { linkId: row.linkId, engagementId: row.engagementId } : {},
                        sendDone, opts.onError);
    }

    function cancelDialog(r) {
      var who = r.toName || r.toAddress || "the client";
      var body = el("div");
      body.appendChild(el("p", "fb__ptext", "Cancel the survey sent to " + who + " on " + fmtDate(r.sentAt) + "?"));
      body.appendChild(el("p", "fb__ptext", "Its link stops working at once. If " + who + " opens it, they see "
        + "a page saying the link is no longer valid. Nothing they have typed is sent on. You can then "
        + "send a new survey."));
      var busy = false;
      popup({
        title: "Cancel the survey", size: "compact", close: "Close", body: body,
        actions: [{ label: "Cancel the survey", main: true, run: function (h) {
          if (busy) { h.say("Still cancelling\u2026 Wait a moment."); return; }
          busy = true;
          return opts.send.cancel(r).then(function () {
            busy = false; h.close();
            say("The survey sent to " + who + " was cancelled. Its link no longer works.", "success");
            reload();
          }, function (e) {
            busy = false;
            if (opts.onError && opts.onError(e) === true) { h.close(); return; }
            h.say((e && e.message) || "The survey was not cancelled. Try again.");
            reload();
          });
        } }],
      });
    }

    function paint() {
      tbody.innerHTML = "";
      rows.forEach(function (r) {
        var tr = el("tr", r.needsFollowUp && !r.followUpDone ? "fb__row is-open" : "fb__row");
        tr.tabIndex = 0;
        var cells = {
          submitted: fmtDate(r.submittedAt), survey: r.survey, moment: r.moment,
          score: r.score === null || r.score === undefined ? "—" : String(r.score),
          about: opts.about === "mentor" ? r.engagementName : "",
          from: r.contactName, follow: followText(r),
        };
        cols.forEach(function (c) {
          var td = el("td");
          if (c[0] === "score") {
            td.appendChild(el("span", scoreClass(r.score), cells.score));
            td.setAttribute("data-sort", r.score === null || r.score === undefined ? "" : String(r.score));
          } else if (c[0] === "submitted") {
            td.textContent = cells.submitted || "—";
            td.setAttribute("data-sort", r.submittedAt || "");
          } else {
            td.textContent = cells[c[0]] || "—";
          }
          tr.appendChild(td);
        });
        tr.addEventListener("click", function () { open(r.id); });
        tr.addEventListener("keydown", function (e) { if (e.key === "Enter") open(r.id); });
        tbody.appendChild(tr);
      });
      paintSummary();
      if (!root.CBMGrid) { table.hidden = !rows.length; return; }
      if (!grid) {
        grid = root.CBMGrid.enhance(table, { key: opts.key || "feedback",
          toolbar: { host: bar, noun: "response|responses", search: false, empty: "No feedback yet." } });
      } else grid.refresh();
      bar.hidden = false;
      if (grid.bar) grid.bar.drawn({ shown: rows.length, total: rows.length, tbody: tbody });
      else table.hidden = !rows.length;
    }
    // Feedback is not available here: nothing of the grid shows.
    function gridOff() {
      table.hidden = true; bar.hidden = true;
      var none = table.nextElementSibling;
      if (none && none.classList.contains("cbm-bar__none")) none.hidden = true;
    }

    function closeDialog() { if (dialog) { dialog.close(); dialog.remove(); dialog = null; } }

    async function open(id) {
      closeDialog();
      dialog = el("dialog", "fb__dialog");
      dialog.setAttribute("aria-label", "Feedback response");
      var body = el("div", "fb__dbody", "Loading…");
      var foot = el("div", "fb__dfoot");
      var close = el("button", "cbm-button cbm-button--secondary", "Close");
      close.type = "button";
      close.addEventListener("click", closeDialog);
      foot.appendChild(close);
      dialog.appendChild(body); dialog.appendChild(foot);
      document.body.appendChild(dialog);
      dialog.addEventListener("cancel", function () { setTimeout(closeDialog, 0); });
      dialog.showModal();
      var r;
      try {
        r = await opts.detail(id);
      } catch (e) {
        body.textContent = (e && e.message) || "The response could not be loaded.";
        return;
      }
      body.textContent = "";
      var h = el("h3", "fb__dtitle", r.survey + (r.contactName ? " — " + r.contactName : ""));
      body.appendChild(h);
      var facts = el("p", "fb__facts");
      var bits = [];
      if (r.submittedAt) bits.push("Received " + fmtDate(r.submittedAt));
      if (r.moment) bits.push(r.moment);
      if (r.engagementName) bits.push(r.engagementName);
      if (r.eventName) bits.push(r.eventName);
      if (r.mentorName && opts.about !== "engagement") bits.push("Mentor: " + r.mentorName);
      facts.textContent = bits.join(" · ");
      body.appendChild(facts);
      var scoreLine = el("p", "fb__scoreline");
      scoreLine.appendChild(el("span", "", "Recommendation score "));
      scoreLine.appendChild(el("span", scoreClass(r.score),
        r.score === null || r.score === undefined ? "—" : r.score + " out of 10"));
      body.appendChild(scoreLine);
      if (r.needsFollowUp) {
        var box = el("div", "fb__follow" + (r.followUpDone ? " is-done" : ""));
        box.appendChild(el("p", "fb__follow-head",
          r.followUpDone ? "Follow-up done" + (r.followUpDoneAt ? " " + fmtDate(r.followUpDoneAt) : "")
                         : "Needs follow-up"));
        if (r.reasons && r.reasons.length) {
          box.appendChild(el("p", "fb__follow-why", "Why: " + r.reasons.join("; ") + "."));
        }
        if (r.followUpDone && r.followUpNote) box.appendChild(el("p", "fb__follow-note", r.followUpNote));
        if (!r.followUpDone && opts.markDone) {
          var label = el("label", "fb__label", "What was done");
          var ta = el("textarea", "fb__note");
          ta.rows = 3;
          var id2 = "fbNote" + Date.now();
          ta.id = id2; label.htmlFor = id2;
          var err = el("p", "fb__notice is-error"); err.hidden = true;
          var done = el("button", "cbm-button", "Mark follow-up done");
          done.type = "button";
          done.addEventListener("click", async function () {
            if (!ta.value.trim()) {
              err.textContent = "Say what was done in the note, then mark the follow-up done.";
              err.hidden = false; ta.focus(); return;
            }
            var stop = root.CBMBusy ? root.CBMBusy.start(done) : function () {};
            try {
              await opts.markDone(id, ta.value.trim());
              closeDialog();
              say("Follow-up marked done.", "success");
              reload();
            } catch (e) {
              err.textContent = (e && e.message) || "The follow-up could not be marked done.";
              err.hidden = false;
            } finally { stop(); }
          });
          box.appendChild(label); box.appendChild(ta); box.appendChild(err); box.appendChild(done);
        }
        body.appendChild(box);
      }
      body.appendChild(answers(r.sections));
    }

    async function reload() {
      var p = opts.load();
      if (root.CBMBusy && root.CBMBusy.loading) root.CBMBusy.loading(host, p);
      try {
        var res = await p;
        if (res.available === false) {
          rows = []; sent = []; gridOff(); sumEl.textContent = "";
          sentBox.hidden = true; answersHead.hidden = true;
          say(res.reason || "Feedback is not available here yet.", "");
          return res;
        }
        rows = res.responses || [];
        sent = res.sent || [];
        paint();
        paintSent();
        if (opts.openId) { var want = opts.openId; opts.openId = null; open(want); }
        return res;
      } catch (e) {
        if (opts.onError && opts.onError(e) === true) return null;
        say((e && e.message) || "The feedback could not be loaded.", "error");
        return null;
      }
    }

    reload();
    return { reload: reload, open: open, say: say, openSend: function () { return openSend(null); } };
  }

  root.CBMFeedback = { mount: mount, summary: summary, summaryText: summaryText,
                       noteHtml: noteHtml, stateText: stateText, openText: openText,
                       remindersText: remindersText };
})(typeof window !== "undefined" ? window : this);
