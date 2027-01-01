/* The practice mailbox (prds/156-practice-mailbox-plan.md). Trainees read the
 * practice mail of the courses here and answer it as an invented person. What
 * may be read and who may be written to is decided on the server; this page
 * only draws it. An email's own HTML is shown in a sandboxed frame that runs
 * no script, and its links open in a new tab. */
(function () {
  "use strict";
  var API = "/practicemail/api";
  var KEEP = "cbm-practicemail";
  var info = null, rows = [], more = false, open = null, asked = 0;
  var mine = { first: "", last: "", person: "" };
  try { mine = Object.assign(mine, JSON.parse(localStorage.getItem(KEEP) || "{}")); } catch (e) { /* start afresh */ }

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function keep() { try { localStorage.setItem(KEEP, JSON.stringify(mine)); } catch (e) { /* this visit only */ } }
  function request(path, body) {
    var opts = { credentials: "same-origin", headers: { Accept: "application/json" } };
    if (body) {
      opts.method = "POST";
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    return fetch(API + path, opts).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) {
        if (r.status === 401) { location.href = "/?next=" + encodeURIComponent("/practicemail/"); }
        if (!r.ok) throw new Error(d && typeof d.detail === "string" ? d.detail : "The page did not get an answer. Try again in a minute.");
        return d;
      });
    }, function () { throw new Error("The application did not answer. Check your connection, then try again."); });
  }
  function tell(title, text) { return window.CBMDialog.message({ title: title, text: text }); }
  function when(stamp) { return window.CBMFormat.dateTime(stamp); }

  // --- who the trainee is ------------------------------------------------------
  function initials() { return mine.first && mine.last ? mine.first + mine.last : ""; }
  function myPeople() {
    var two = initials();
    return two ? info.people.map(function (p) {
      return { key: p.key, address: p.key + "." + two.toLowerCase() + "@" + info.domain, name: p.name + " " + two };
    }) : [];
  }
  function option(value, text) { var o = el("option", null, text); o.value = value; return o; }
  function fillInitials(select, value) {
    select.appendChild(option("", "–"));
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("").forEach(function (c) { select.appendChild(option(c, c)); });
    select.value = value;
  }
  function drawPeople() {
    var select = $("person"), known = {}, counts = {}, others = {};
    rows.forEach(function (r) { counts[r.person] = (counts[r.person] || 0) + 1; others[r.person] = r.personName; });
    function add(box, address, name) {
      known[address] = true;
      box.appendChild(option(address, name + (counts[address] ? " (" + counts[address] + ")" : "")));
    }
    select.textContent = "";
    select.appendChild(option("", "Everyone"));
    if (initials()) {
      var own = el("optgroup"); own.label = "My practice people";
      myPeople().forEach(function (p) { add(own, p.address, p.name); });
      select.appendChild(own);
    }
    var rest = el("optgroup"); rest.label = "Everyone else with mail";
    Object.keys(others).filter(function (a) { return !known[a]; })
      .sort(function (a, b) { return others[a].localeCompare(others[b]); })
      .forEach(function (a) { add(rest, a, others[a]); });
    if (rest.children.length) select.appendChild(rest);
    // A remembered person whose mail has gone stays chosen, and says so below.
    if (mine.person && !known[mine.person]) add(select, mine.person, mine.person);
    select.value = mine.person;
    $("who").textContent = mine.person ? "Mail to and from " + mine.person : (initials() ? "" : "Choose your two initials to get your practice people.");
  }

  // --- the list ----------------------------------------------------------------
  function shown() {
    var words = $("search").value.toLowerCase().split(/\s+/).filter(Boolean);
    return rows.filter(function (r) {
      if (mine.person && r.person !== mine.person) return false;
      var text = [r.subject, r.personName, r.person, r.last, r.snippet].join(" ").toLowerCase();
      return words.every(function (w) { return text.indexOf(w) >= 0; });
    });
  }
  function drawList() {
    var list = $("list"), here = shown();
    list.textContent = "";
    here.forEach(function (r) {
      var b = el("button", "pm__row");
      b.type = "button";
      if (open && open.threadId === r.threadId && open.person === r.person) b.setAttribute("aria-current", "true");
      var top = el("span", "pm__top");
      top.appendChild(el("span", null, r.last));
      top.appendChild(el("span", null, when(r.lastAt)));
      b.appendChild(top);
      b.appendChild(el("span", "pm__subject", r.subject + (r.count > 1 ? " (" + r.count + ")" : "")));
      b.appendChild(el("span", "pm__small", r.snippet));
      if (!mine.person) b.appendChild(el("span", "pm__small", "Mail of " + r.personName));
      if (r.spam) b.appendChild(el("span", "pm__small", "Google put this in Spam"));
      b.addEventListener("click", function () { read(r.threadId, r.person, true); });
      var li = el("li"); li.appendChild(b); list.appendChild(li);
    });
    $("count").textContent = here.length + (here.length === 1 ? " email" : " emails") +
      (more ? ", from the newest 500 messages" : "");
    var empty = $("empty");
    empty.hidden = here.length > 0;
    empty.textContent = $("search").value.trim()
      ? "Nothing here matches “" + $("search").value.trim() + "”. Empty the Search box, or choose Everyone in Show mail of."
      : "No mail " + (mine.person ? "for this person " : "") + "in the last " + info.days +
        " days. New mail can take a minute or two. Press Check for new mail.";
  }
  function load() {
    var work = request("/conversations").then(function (d) {
      rows = d.conversations; more = d.more;
      drawPeople(); drawList();
    });
    window.CBMBusy.loading($("listBox"), work.catch(function () {}));
    return work;
  }

  // --- one email -----------------------------------------------------------------
  function frame(html) {
    var f = el("iframe", "pm__mail");
    f.title = "The email's text";
    f.setAttribute("sandbox", "allow-same-origin allow-popups allow-popups-to-escape-sandbox");
    f.setAttribute("referrerpolicy", "no-referrer");
    f.addEventListener("load", function () {
      function fit() { var d = f.contentDocument; if (d) f.style.height = d.documentElement.offsetHeight + 4 + "px"; }
      fit();
      if (window.ResizeObserver && f.contentDocument) new ResizeObserver(fit).observe(f.contentDocument.documentElement);
    });
    f.srcdoc = "<!doctype html><html><head><meta name=\"referrer\" content=\"no-referrer\"><base target=\"_blank\"><style>" +
      "html{overflow-x:auto;overflow-y:hidden}body{margin:0;font:16px/1.5 Arial,Helvetica,sans-serif;color:#222;background:#fff;word-break:break-word}" +
      "img{max-width:100%}</style></head><body>" + html + "</body></html>";
    return f;
  }
  function read(threadId, person, move) {
    var ticket = ++asked;
    open = { threadId: threadId, person: person, answer: null };
    drawList();
    var work = request("/conversation?id=" + encodeURIComponent(threadId) + "&person=" + encodeURIComponent(person));
    window.CBMBusy.loading($("thread"), work.catch(function () {}));
    return work.then(function (d) {
      if (ticket !== asked) return;
      open.answer = d.answer;
      open.subject = d.subject;
      $("hMail").textContent = d.subject;
      var box = $("thread");
      box.textContent = "";
      var last = null;
      d.messages.forEach(function (m) {
        var card = window.CBMConversation.messageCard(
          { direction: m.direction, from: m.from, sentAt: m.sentAt, bodyHtml: "" }, { fmtWhen: when });
        var body = card.querySelector(".cbmc-html");
        body.appendChild(el("p", "pm__to", "From " + m.fromAddress + " to " + m.to));
        body.appendChild(frame(m.bodyHtml));
        if (m.attachments.length) body.appendChild(el("p", "pm__to", "Attached, not opened here: " + m.attachments.join(", ")));
        if (m.id === d.answer) open.to = m.from;
        box.appendChild(card);
        last = card;
      });
      if (!move) return;
      $("reader").focus({ preventScroll: true });
      if (window.matchMedia("(max-width: 700px)").matches) $("reader").scrollIntoView();
      else if (last && d.messages.length > 1) last.scrollIntoView({ block: "nearest" });
    }).catch(function (e) {
      if (ticket !== asked) return;
      open = null; drawList();
      $("hMail").textContent = "Email";
      $("thread").textContent = "";
      $("thread").appendChild(el("p", "pm__empty", "Choose an email from the list to read it."));
      tell("The email did not open", e.message);
    });
  }

  // --- writing ---------------------------------------------------------------------
  function labelled(text, control) { var l = el("label", null, text); l.appendChild(control); return l; }
  // Send once: a second press while the first is on its way says so.
  function sender(send) {
    var busy = false;
    return { label: "Send", main: true, run: function (d) {
      if (busy) { d.say("Still sending…"); return false; }
      busy = true;
      d.say("");
      return send().then(function (r) {
        busy = false;
        mine.person = r.person; keep();
        $("search").value = "";
        // Closed first: a list that cannot load must not read as a failed send.
        load().then(function () { if (r.threadId) return read(r.threadId, r.person, false); })
          .catch(function (e) { tell("The message was sent", "The list could not load again. " + e.message); });
      }, function (e) { busy = false; throw e; });
    } };
  }
  function write() {
    var people = myPeople();
    if (!people.length) {
      tell("Choose your initials first", "Your two initials give you practice people of your own, such as Riley Asker JS. " +
        "Choose both letters in Your initials, then press Write again.");
      return;
    }
    var form = el("div", "pm__form");
    var from = el("select"), to = el("input"), subject = el("input"), body = el("textarea");
    people.forEach(function (p) { from.appendChild(option(p.key, p.name + ", " + p.address)); });
    var chosen = people.filter(function (p) { return p.address === mine.person; })[0];
    if (chosen) from.value = chosen.key;
    to.type = "text"; to.inputMode = "email"; to.autocomplete = "off"; to.value = info.sharedMailbox;
    subject.type = "text"; subject.maxLength = 200;
    form.appendChild(labelled("From", from));
    form.appendChild(labelled("To", to));
    form.appendChild(el("p", "pm__small", "Only " + (info.sharedMailbox ? info.sharedMailbox + " or " : "") +
      "an address ending @" + info.domain + "."));
    form.appendChild(labelled("Subject", subject));
    form.appendChild(labelled("Message", body));
    window.CBMDialog.open({
      title: "Write a practice email", body: form, close: "Cancel",
      dirty: function () { return !!(subject.value.trim() || body.value.trim()); },
      actions: [sender(function () {
        return request("/write", { person: from.value, initials: initials(), to: to.value, subject: subject.value, body: body.value });
      })],
    });
  }
  function reply() {
    if (!open) { tell("No email is open", "Choose an email from the list first, then press Reply."); return; }
    if (!open.answer) {
      tell("There is nothing to answer yet", "Every message here was written by " + open.person +
        ". Press Check for new mail to see whether an answer has come, or press Write to start a new message.");
      return;
    }
    var on = open, form = el("div", "pm__form"), body = el("textarea");
    form.appendChild(el("p", null, "From " + on.person));
    form.appendChild(el("p", null, "To " + on.to));
    form.appendChild(labelled("Message", body));
    window.CBMDialog.open({
      title: "Reply: " + on.subject, body: form, close: "Cancel",
      dirty: function () { return !!body.value.trim(); },
      actions: [sender(function () { return request("/reply", { messageId: on.answer, person: on.person, body: body.value }); })],
    });
  }

  // --- start -------------------------------------------------------------------------
  function chose() {
    var before = myPeople().map(function (p) { return p.address; });
    mine.first = $("first").value; mine.last = $("last").value;
    var now = myPeople();
    // New initials: go to the trainee's own Riley, unless they chose somebody else's mail.
    if (now.length && (!mine.person || before.indexOf(mine.person) >= 0)) mine.person = now[0].address;
    else if (!now.length && before.indexOf(mine.person) >= 0) mine.person = "";
    keep(); drawPeople(); drawList();
  }
  function start() {
    $("msgView").hidden = true;
    request("/me").then(function (d) {
      info = d;
      // What an older visit remembered may belong to another training domain.
      if (mine.person && mine.person.split("@")[1] !== info.domain) mine.person = "";
      if (!$("first").children.length) { fillInitials($("first"), mine.first); fillInitials($("last"), mine.last); }
      $("mainView").hidden = false;
      drawPeople();
      return load();
    }).catch(function (e) {
      $("mainView").hidden = true;
      $("msgText").textContent = e.message;
      $("msgView").hidden = false;
    });
  }
  $("first").addEventListener("change", chose);
  $("last").addEventListener("change", chose);
  $("person").addEventListener("change", function () { mine.person = this.value; keep(); drawPeople(); drawList(); });
  $("search").addEventListener("input", drawList);
  $("checkBtn").addEventListener("click", function () {
    var b = this;
    load().then(function () {
      window.CBMDialog.done(b, "Checked");
      if (open) return read(open.threadId, open.person, false);
    }).catch(function (e) { tell("The mail could not be checked", e.message); });
  });
  // The chosen person's address, for a form of the course that asks for it.
  $("copyBtn").addEventListener("click", function () {
    var b = this;
    if (!mine.person) { tell("Nobody is chosen", "Choose a person in Show mail of first. Then this button copies their address."); return; }
    function byHand() { tell("Your browser did not allow the copy", "Select this address and press Ctrl+C: " + mine.person); }
    if (!navigator.clipboard) { byHand(); return; }
    navigator.clipboard.writeText(mine.person).then(function () { window.CBMDialog.done(b, "Copied"); }, byHand);
  });
  $("writeBtn").addEventListener("click", write);
  $("replyBtn").addEventListener("click", reply);
  $("retryBtn").addEventListener("click", start);
  start();
})();
