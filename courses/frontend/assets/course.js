/* One training course (prds/training-app-plan.md § 5.2).

   The course's sections come from the server, drawn by courses/render.py
   from the repository's Markdown with every text escaped. A tick saves as it
   is made and an answer as it is typed (decision 6), so the course can be
   stopped and resumed on another computer. Ticking collapses the step and
   brings the next open step or checkpoint to the top of the window, below
   the sticky bar (Step-by-Step Instructions, rule 1). Complete course is
   never disabled: pressed early it names what is missing (decision 7).

   Each step is section.step[data-key] with id "step-<key>". Phase 5 puts an
   I need help button on each (decision 13). It opens the side panel, which
   never covers the step (the course gives up the panel's width while it is
   open) and keeps that step as its subject until the trainee ticks it or asks
   about another step. The button is never disabled or hidden: when help is
   unavailable, the panel says so in the server's words.

   Every save names the person the page was opened for (asUser). If this
   browser has since signed in as someone else, the server refuses with 409
   and the page says so and offers a reload (v0.362.2): one browser holds one
   sign-in per site, and on the Association the exercises are this same site. */
(function () {
  "use strict";

  var API = "/api/courses";
  var courseId = decodeURIComponent(window.location.pathname.replace(/^\/courses\//, "").replace(/\/.*$/, ""));
  var S = { data: null, progress: {} };
  var SAVE_DELAY_MS = 700;

  function $(id) { return document.getElementById(id); }

  function api(path, opts) {
    opts = opts || {};
    var init = { method: opts.method || "GET", credentials: "same-origin" };
    if (opts.body !== undefined) {
      init.headers = { "Content-Type": "application/json" };
      init.body = JSON.stringify(opts.body);
    }
    return fetch(API + path, init).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) {
        if (!r.ok) {
          var detail = d && d.detail;
          if (Array.isArray(detail)) detail = "That answer is too long (2,000 characters at most).";
          var e = new Error(detail || ("The server answered " + r.status + "."));
          e.status = r.status;
          throw e;
        }
        return d;
      });
    });
  }

  function fail(text) {
    $("msgText").textContent = text;
    $("msgView").hidden = false;
    $("courseView").hidden = true;
    $("signin").hidden = true;
  }

  function barMsg(text) { $("barMsg").textContent = text || ""; }

  /* The body of every save: who the page is for (see the header comment). */
  function who(extra) {
    var body = { asUser: S.data.user.id, asName: S.data.user.name };
    Object.keys(extra || {}).forEach(function (k) { body[k] = extra[k]; });
    return body;
  }

  /* A save refused because the browser's sign-in changed: say so, offer a reload. */
  function wrongPerson(e) {
    if (e.status !== 409) return false;
    var bar = $("barMsg");
    bar.textContent = e.message + " ";
    var b = document.createElement("button");
    b.type = "button";
    b.className = "cbm-action--second";
    b.textContent = "Reload this page";
    b.addEventListener("click", function () { window.location.reload(); });
    bar.appendChild(b);
    return true;
  }

  function steps() { return Array.prototype.slice.call(document.querySelectorAll("#course .step")); }
  function checkpoints() { return Array.prototype.slice.call(document.querySelectorAll("#course .checkpoint")); }

  function paint() {
    var st = steps(), cp = checkpoints();
    var ticked = st.filter(function (s) { return s.querySelector(".step-tick").checked; }).length;
    var answered = cp.filter(function (c) { return c.classList.contains("answered"); }).length;
    var text = ticked + " of " + st.length + " steps";
    if (cp.length) text += " · " + answered + " of " + cp.length + " checkpoints";
    $("count").textContent = text;
    paintRail(ticked);
  }

  // --- UI-26 (with UI_COURSES on): the section list and Before you start ----
  function coursesOn() { return document.body.classList.contains("cbm-ui-courses"); }
  // The course's sections: each h2 with the steps that follow it.
  function sections() {
    var out = [], cur = null;
    Array.prototype.forEach.call(document.querySelectorAll("#course > *"), function (n) {
      if (n.tagName === "H2") { cur = { head: n, steps: [] }; out.push(cur); }
      else if (cur && n.classList && n.classList.contains("step")) cur.steps.push(n);
    });
    return out;
  }
  function buildRail() {
    if (!coursesOn() || $("tcRail")) return;
    var course = $("course");
    var wrap = document.createElement("div");
    wrap.className = "tc__layout";
    var rail = document.createElement("nav");
    rail.className = "tc__rail";
    rail.id = "tcRail";
    rail.setAttribute("aria-label", "The course's sections");
    var t = document.createElement("h2"); t.textContent = "Sections"; rail.appendChild(t);
    course.parentNode.insertBefore(wrap, course);
    wrap.appendChild(rail);
    wrap.appendChild(course);
    wireSplitter(wrap, rail);
    sections().forEach(function (sec, i) {
      if (!sec.steps.length) return;
      var b = document.createElement("button");
      b.type = "button";
      b.setAttribute("data-sec", String(i));
      b.addEventListener("click", function () { sec.head.scrollIntoView({ block: "start" }); });
      rail.appendChild(b);
    });
  }
  // One step at a time (UI-17, UI-26): the current step or checkpoint is
  // open, steps done shrink to a ticked line, steps to come show their title;
  // a click on a title opens it to look ahead.
  function currentItem() {
    var all = Array.prototype.slice.call(document.querySelectorAll("#course .step, #course .checkpoint"));
    return all.filter(isOpen)[0] || null;
  }
  function focusSteps() {
    if (!coursesOn()) return;
    var cur = currentItem();
    Array.prototype.forEach.call(document.querySelectorAll("#course .step"), function (s) {
      var done = s.querySelector(".step-tick").checked;
      s.classList.toggle("tc-cur", s === cur);
      s.classList.toggle("tc-later", !done && s !== cur);
      if (s === cur) s.classList.remove("tc-peek");
    });
    Array.prototype.forEach.call(document.querySelectorAll("#course .checkpoint"), function (c) {
      c.classList.toggle("tc-cur", c === cur);
      c.classList.toggle("tc-later", c !== cur && !c.classList.contains("answered"));
    });
  }
  function wireFocus(card) {
    if (!coursesOn()) return;
    var head = card.querySelector(".step-head");
    // The title opens a step to look at; only the checkbox or Done ticks it.
    head.addEventListener("click", function (e) {
      if (e.target.classList && e.target.classList.contains("step-tick")) return;
      e.preventDefault();
      if (card.classList.contains("tc-cur")) return;
      card.classList.toggle("tc-peek");
    });
    var foot = document.createElement("div");
    foot.className = "tc-foot";
    var done = document.createElement("button");
    done.type = "button";
    // The course page's one main action, the shared gold (UI-20; Doug, 12-12-26, option A).
    done.className = "cbm-action tc-donebtn";
    done.textContent = "Done \u2014 next step";
    done.addEventListener("click", function () {
      var box = card.querySelector(".step-tick");
      if (box.checked) { bringToTop(nextOpen(card)); return; }
      box.checked = true;
      box.dispatchEvent(new Event("change", { bubbles: true }));
    });
    foot.appendChild(done);
    var help = card.querySelector(".tc-helpbtn");
    if (help) foot.appendChild(help);
    card.querySelector(".step-body").appendChild(foot);
  }
  function wireCheckpointSave(cp) {
    if (!coursesOn()) return;
    var area = cp.querySelector(".checkpoint-a");
    area.rows = 1;
    var b = document.createElement("button");
    b.type = "button";
    b.className = "cbm-action tc-donebtn tc-cpsave";
    b.textContent = "Save \u2014 next step";
    b.addEventListener("click", function () {
      if (!area.value.trim()) { area.focus(); return; }
      area.dispatchEvent(new Event("blur"));
      setTimeout(function () { paint(); bringToTop(nextOpen(cp)); }, 600);
    });
    area.insertAdjacentElement("afterend", b);
  }

  // The splitter between the section list and the course: the list stays in
  // place in its own scrolling pane; dragging the bar, or the arrow keys on
  // it, change its width, remembered in this browser; a double-click resets.
  var RAIL_KEY = "cbm.course.railWidth";
  function wireSplitter(wrap, rail) {
    var bar = document.createElement("div");
    bar.className = "tc__split";
    bar.setAttribute("role", "separator");
    bar.setAttribute("aria-orientation", "vertical");
    bar.setAttribute("aria-label", "Resize the section list");
    bar.tabIndex = 0;
    rail.insertAdjacentElement("afterend", bar);
    function set(w) {
      w = Math.max(180, Math.min(560, Math.round(w)));
      wrap.style.setProperty("--tc-rail-w", w + "px");
      try { localStorage.setItem(RAIL_KEY, String(w)); } catch (e) { /* memory only */ }
    }
    try { var saved = +localStorage.getItem(RAIL_KEY); if (saved) set(saved); } catch (e) { /* none */ }
    bar.addEventListener("pointerdown", function (e) {
      e.preventDefault();
      var x0 = e.clientX, w0 = rail.getBoundingClientRect().width;
      try { bar.setPointerCapture(e.pointerId); } catch (_) {}
      function move(ev) { set(w0 + ev.clientX - x0); }
      function up() { bar.removeEventListener("pointermove", move); bar.removeEventListener("pointerup", up); }
      bar.addEventListener("pointermove", move);
      bar.addEventListener("pointerup", up);
    });
    bar.addEventListener("keydown", function (e) {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      e.preventDefault();
      set(rail.getBoundingClientRect().width + (e.key === "ArrowRight" ? 24 : -24));
    });
    bar.addEventListener("dblclick", function () {
      wrap.style.removeProperty("--tc-rail-w");
      try { localStorage.removeItem(RAIL_KEY); } catch (e) { /* none */ }
    });
  }

  function paintRail(ticked) {
    if (!coursesOn()) return;
    focusSteps();
    var secs = sections();
    var cur = currentItem();
    Array.prototype.forEach.call(document.querySelectorAll("#tcRail button[data-sec]"), function (b) {
      var sec = secs[+b.getAttribute("data-sec")];
      if (!sec) return;
      var done = sec.steps.filter(function (s) { return s.querySelector(".step-tick").checked; }).length;
      var all = done === sec.steps.length;
      b.textContent = "";
      var name = document.createElement("span");
      name.className = "tc__railname";
      name.textContent = (all ? "\u2713 " : "") + sec.head.textContent;
      var meter = document.createElement("span");
      meter.className = "tc__railbar";
      meter.setAttribute("aria-label", done + " of " + sec.steps.length + " steps done");
      var fill = document.createElement("span");
      fill.style.width = (sec.steps.length ? Math.round(100 * done / sec.steps.length) : 0) + "%";
      meter.appendChild(fill);
      b.appendChild(name);
      b.appendChild(meter);
      b.classList.toggle("is-done", all);
      var here = !!cur && (sec.steps.indexOf(cur) >= 0 || (cur.classList.contains("checkpoint") &&
        cur.previousElementSibling && sec.steps.indexOf(cur.previousElementSibling) >= 0));
      b.classList.toggle("is-current", here);
      if (here) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
    });
    // Before you start folds to one line once the trainee has begun.
    secs.forEach(function (sec) {
      if (!/^before you start/i.test(sec.head.textContent.trim())) return;
      var body = sec.head.nextElementSibling;
      if (!body || !body.classList.contains("text")) return;
      if (ticked && !sec.head.getAttribute("data-folded")) {
        sec.head.setAttribute("data-folded", "1");
        body.hidden = true;
        var line = document.createElement("div");
        line.className = "tc__fold";
        var show = document.createElement("button");
        show.type = "button"; show.textContent = "Show";
        show.addEventListener("click", function () {
          var open = body.hidden;
          body.hidden = !open;
          show.textContent = open ? "Hide" : "Show";
        });
        sec.head.appendChild(document.createTextNode(" "));
        line.appendChild(show);
        sec.head.insertAdjacentElement("afterend", line);
      }
    });
  }

  function barHeight() {
    // The shared header (UI_HEADER) sits above the bar, so a step brought to
    // the top clears both.
    var shared = document.querySelector(".cbm-hdr");
    var h = $("bar").getBoundingClientRect().height + 8 + (shared ? shared.getBoundingClientRect().height : 0);
    document.documentElement.style.setProperty("--tc-bar-h", h + "px");
  }

  function isOpen(node) {
    if (node.classList.contains("step")) return !node.querySelector(".step-tick").checked;
    return !node.classList.contains("answered");
  }

  /* The next open step or checkpoint after ``from``, else the first open one. */
  function nextOpen(from) {
    var all = Array.prototype.slice.call(document.querySelectorAll("#course .step, #course .checkpoint"));
    var i = all.indexOf(from);
    var after = all.slice(i + 1).filter(isOpen)[0];
    return after || all.filter(isOpen)[0] || null;
  }

  function bringToTop(node) {
    if (!node) return;
    barHeight();
    node.scrollIntoView({ block: "start",
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }

  // --- I need help (phase 5) ----------------------------------------------
  var H = { step: "", busy: false };

  function stepTitle(key) {
    var card = document.getElementById("step-" + key);
    var t = card && card.querySelector(".step-title");
    return t ? t.textContent : "";
  }

  function helpLine(kind, text) {
    var p = document.createElement("p");
    p.className = "tc-help__" + kind;
    p.textContent = text;
    $("helpLog").appendChild(p);
    $("helpLog").scrollTop = $("helpLog").scrollHeight;
    return p;
  }

  /* An answer keeps Claude's marks (/courses/assets/marks.js). */
  function helpAnswer(text) {
    var p = helpLine("a", "");
    p.innerHTML = CBMCourseMarks.html(text);   // escaped before any mark is drawn
    $("helpLog").scrollTop = $("helpLog").scrollHeight;
  }

  function helpSubject(key) {
    if (key === H.step) return;
    H.step = key;
    $("helpTitle").textContent = "Help with step " + key;
    $("helpSubject").textContent = stepTitle(key);
    if ($("helpLog").childNodes.length) helpLine("sys", "Now about step " + key + ": " + stepTitle(key));
  }

  function openHelp(key) {
    helpSubject(key);
    var h = (S.data && S.data.help) || {};
    $("helpNotice").textContent = h.notice || "";
    $("helpPanel").hidden = false;
    document.body.classList.add("tc-help-open");
    if (!h.available && !$("helpLog").querySelector(".tc-help__sys--warn")) {
      helpLine("sys tc-help__sys--warn", h.words || "Help is unavailable at the moment. Ask your trainer.");
    }
    var card = document.getElementById("step-" + key);
    if (card) bringToTop(card);
    $("helpQuestion").focus();
  }

  function closeHelp() {
    $("helpPanel").hidden = true;
    document.body.classList.remove("tc-help-open");
  }

  function ask(ev) {
    if (ev) ev.preventDefault();
    var q = $("helpQuestion").value.trim();
    if (!q) { helpLine("sys tc-help__sys--warn", "Type your question in the box first."); return; }
    if (H.busy) { helpLine("sys", "Help is still answering your last question."); return; }
    if (!H.step) { helpLine("sys tc-help__sys--warn", "Press I need help on the step you are on first."); return; }
    H.busy = true;
    helpLine("q", q);
    $("helpQuestion").value = "";
    $("helpCount").textContent = "";
    var waiting = helpLine("sys", "Help is reading the step and the training system… this can take up to a minute.");
    var done = window.CBMBusy ? CBMBusy.start($("helpAsk")) : function () {};
    api("/" + encodeURIComponent(courseId) + "/help",
        { method: "POST", body: who({ step: H.step, question: q }) }).then(function (d) {
      done(); H.busy = false; waiting.remove();
      if (d.answered) helpAnswer(d.answer);
      else helpLine("sys tc-help__sys--warn", d.words);
    }).catch(function (e) {
      done(); H.busy = false; waiting.remove();
      if (e.status === 409) { helpLine("sys tc-help__sys--warn", e.message); return; }
      helpLine("sys tc-help__sys--warn", "Help could not answer: " + e.message + " Ask your trainer.");
    });
  }

  function wireHelp(card) {
    var key = card.getAttribute("data-key");
    var b = document.createElement("button");
    b.type = "button";
    b.className = "cbm-action--second tc-helpbtn";
    b.textContent = "I need help";
    b.setAttribute("aria-label", "I need help with step " + key);
    b.addEventListener("click", function () { openHelp(key); });
    card.appendChild(b);
  }

  /* The trainee moved on: ticking the help's step moves its subject to the next open step. */
  function helpMovedOn(card) {
    if ($("helpPanel").hidden || card.getAttribute("data-key") !== H.step) return;
    var all = steps(), i = all.indexOf(card);
    var next = all.slice(i + 1).filter(function (c) { return !c.querySelector(".step-tick").checked; })[0];
    if (next) helpSubject(next.getAttribute("data-key"));
  }

  function wireStep(card) {
    var key = card.getAttribute("data-key"), box = card.querySelector(".step-tick");
    box.checked = !!S.progress[key];
    card.classList.toggle("done", box.checked);
    box.addEventListener("change", function () {
      var on = box.checked;
      card.classList.toggle("done", on);
      paint();
      barMsg("");
      if (on) { helpMovedOn(card); bringToTop(nextOpen(card)); }
      api("/" + encodeURIComponent(courseId) + "/items/" + encodeURIComponent(key),
          { method: "PUT", body: who({ done: on }) }).then(function () {
        if (on) S.progress[key] = {}; else delete S.progress[key];
      }).catch(function (e) {
        box.checked = !on;
        card.classList.toggle("done", !on);
        paint();
        if (!wrongPerson(e)) barMsg("Step " + key + " was not saved: " + e.message + " Tick it again.");
      });
    });
  }

  function wireCheckpoint(cp) {
    var key = cp.getAttribute("data-key"), area = cp.querySelector(".checkpoint-a"),
        said = cp.querySelector(".checkpoint-saved"), timer = null, sent = "";
    var have = S.progress[key];
    area.value = (have && have.answer) || "";
    sent = area.value.trim();
    cp.classList.toggle("answered", !!sent);

    function save() {
      timer = null;
      var value = area.value.trim();
      if (value === sent) return;
      said.textContent = "Saving…";
      api("/" + encodeURIComponent(courseId) + "/items/" + encodeURIComponent(key),
          { method: "PUT", body: who({ answer: value }) }).then(function () {
        sent = value;
        cp.classList.toggle("answered", !!value);
        said.textContent = value ? "Saved." : "Answer cleared.";
        paint();
      }).catch(function (e) {
        said.textContent = "Not saved.";
        if (!wrongPerson(e)) said.textContent = "Not saved: " + e.message;
      });
    }
    area.addEventListener("input", function () {
      said.textContent = "";
      if (timer) clearTimeout(timer);
      timer = setTimeout(save, SAVE_DELAY_MS);
    });
    area.addEventListener("blur", function () {
      if (timer) { clearTimeout(timer); }
      save();
    });
  }

  function wireCopy() {
    Array.prototype.forEach.call(document.querySelectorAll("#course .copybtn"), function (b) {
      b.addEventListener("click", function () {
        var code = b.previousElementSibling, text = code.textContent;
        var ok = function () { b.textContent = "Copied"; setTimeout(function () { b.textContent = "Copy"; }, 1500); };
        var pick = function () {
          var r = document.createRange(); r.selectNodeContents(code);
          var s = getSelection(); s.removeAllRanges(); s.addRange(r);
        };
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(ok, pick);
        else pick();
      });
    });
  }

  function showDone(completion) {
    var b = $("doneBanner");
    b.hidden = !completion;
    if (completion) {
      b.textContent = "You completed this course, revision " + completion.revision + ", on " + completion.date + ".";
    }
  }

  // The mentor onboarding tick (TR10): what happened to the mentor
  // profile's Training completed box, in words. Nothing when it does not apply.
  function showOnboarding(o) {
    var p = $("onboarding");
    p.hidden = !(o && o.words);
    if (o && o.words) {
      p.textContent = o.words;
      p.setAttribute("data-state", o.state || "");
    }
  }

  function li(text, href) {
    var item = document.createElement("li");
    var a = document.createElement("a");
    a.href = href;
    a.textContent = text;
    item.appendChild(a);
    return item;
  }

  function showMissing(m) {
    var box = $("missing");
    box.textContent = "";
    var p = document.createElement("p");
    p.textContent = "The course is not complete yet. Still to do:";
    box.appendChild(p);
    if (m.steps.length) {
      var h = document.createElement("strong");
      h.textContent = m.steps.length === 1 ? "1 step not ticked" : m.steps.length + " steps not ticked";
      box.appendChild(h);
      var ul = document.createElement("ul");
      m.steps.forEach(function (s) { ul.appendChild(li(s.label, "#step-" + s.key)); });
      box.appendChild(ul);
    }
    if (m.checkpoints.length) {
      var h2 = document.createElement("strong");
      h2.textContent = m.checkpoints.length === 1 ? "1 checkpoint not answered"
        : m.checkpoints.length + " checkpoints not answered";
      box.appendChild(h2);
      var ul2 = document.createElement("ul");
      m.checkpoints.forEach(function (c) { ul2.appendChild(li("The checkpoint of " + c.label, "#" + c.key)); });
      box.appendChild(ul2);
    }
    box.hidden = false;
    var n = m.steps.length + m.checkpoints.length;
    barMsg(n === 1 ? "1 thing still to do: see the list at the end." : n + " things still to do: see the list at the end.");
  }

  function complete(btn) {
    // A checkpoint answer still waiting for its pause is sent first.
    Array.prototype.forEach.call(document.querySelectorAll("#course .checkpoint-a"), function (a) {
      a.dispatchEvent(new Event("blur"));
    });
    var done = window.CBMBusy ? CBMBusy.start(btn) : function () {};
    setTimeout(function () {
      api("/" + encodeURIComponent(courseId) + "/complete", { method: "POST", body: who() }).then(function (d) {
        done();
        if (!d.completed) {
          showMissing(d.missing);
          if (btn.id === "completeTop") $("missing").scrollIntoView({ block: "center" });
          return;
        }
        $("missing").hidden = true;
        barMsg("");
        showDone(d.completion);
        showOnboarding(d.onboarding);
        window.scrollTo(0, 0);
      }).catch(function (e) {
        done();
        if (!wrongPerson(e)) barMsg("The course was not completed: " + e.message);
      });
    }, 300);
  }

  // A step's picture (CE8, D8). The server draws its description in place;
  // the picture replaces it once it has loaded, with the description as its
  // alt text, and a missing file leaves the description where it was.
  function showPictures() {
    var figs = document.querySelectorAll("#course figure.step-picture[data-picture]");
    Array.prototype.forEach.call(figs, function (fig) {
      var img = new Image();
      img.className = "step-picture-img";
      img.alt = fig.getAttribute("data-alt") || "";
      img.onload = function () {
        var text = fig.querySelector(".step-picture-text");
        if (text) text.hidden = true;
        // A click, Enter or Space opens the picture large (#145, Doug 12-19-26).
        var open = document.createElement("button");
        open.type = "button";
        open.className = "step-picture-open";
        open.appendChild(img);
        var hint = document.createElement("span");
        hint.className = "step-picture-hint";
        hint.textContent = "Click the picture to enlarge it";
        open.appendChild(hint);
        open.addEventListener("click", function () { openPicture(open, img, text); });
        fig.appendChild(open);
      };
      img.src = API + "/" + encodeURIComponent(courseId) + "/pictures/" +
        encodeURIComponent(fig.getAttribute("data-picture"));
    });
  }

  // The enlarged picture: a pop-up over the page (UI-18, UI-34). Its name is
  // the picture's description; Close or Escape closes it, a click outside
  // does not, and the focus goes back to the picture. A second click of a
  // double click lands on the pop-up, and an open pop-up is never opened again.
  var zoom = null;
  function openPicture(opener, img, text) {
    if (zoom) return;
    var box = document.createElement("div");
    box.className = "tc-zoom";
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("aria-labelledby", "tcZoomTitle");
    var back = document.createElement("div");
    back.className = "tc-zoom__backdrop";
    var card = document.createElement("div");
    card.className = "tc-zoom__card";
    var title = document.createElement("p");
    title.className = "tc-zoom__title";
    title.id = "tcZoomTitle";
    if (text) {
      // The description as the server drew it (escaped by courses/render.py).
      Array.prototype.forEach.call(text.childNodes, function (n) { title.appendChild(n.cloneNode(true)); });
    } else {
      title.textContent = img.alt;
    }
    var body = document.createElement("div");
    body.className = "tc-zoom__body";
    var big = document.createElement("img");
    big.className = "tc-zoom__img";
    big.src = img.src;
    big.alt = img.alt;
    body.appendChild(big);
    var foot = document.createElement("div");
    foot.className = "tc-zoom__foot";
    var close = document.createElement("button");
    close.type = "button";
    close.className = "tc-zoom__close";
    close.textContent = "Close";
    foot.appendChild(close);
    card.appendChild(title);
    card.appendChild(body);
    card.appendChild(foot);
    box.appendChild(back);
    box.appendChild(card);

    var overflow = document.body.style.overflow;
    function shut() {
      if (!zoom) return;
      document.removeEventListener("keydown", onKey, true);
      box.parentNode.removeChild(box);
      document.body.style.overflow = overflow;
      zoom = null;
      opener.focus();
    }
    function onKey(e) {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); shut(); }
      else if (e.key === "Tab") { e.preventDefault(); close.focus(); }   // the one control; focus stays in
    }
    close.addEventListener("click", shut);
    document.addEventListener("keydown", onKey, true);
    document.body.style.overflow = "hidden";
    document.body.appendChild(box);
    zoom = box;
    close.focus();
  }

  function start() {
    if (!courseId) { fail("No course was named in the address."); return; }
    var p = api("/" + encodeURIComponent(courseId)).then(function (d) {
      S.data = d;
      S.progress = d.progress || {};
      $("signin").hidden = true;
      $("userBar").hidden = false;
      $("whoName").textContent = d.user.name;
      document.title = d.title;
      $("courseTitle").textContent = d.heading;
      if (d.draft) {
        var tag = document.createElement("span");
        tag.className = "tc__draft";
        tag.textContent = "Draft";
        $("courseTitle").appendChild(tag);
      }
      $("revisionLine").innerHTML = d.revisionLine;   // escaped server-side by courses/render.py
      $("course").innerHTML = d.html;                   // escaped server-side by courses/render.py
      showPictures();
      $("notice").hidden = !d.notice;
      $("notice").textContent = d.notice || "";
      steps().forEach(wireStep);
      steps().forEach(wireHelp);
      steps().forEach(wireFocus);
      checkpoints().forEach(wireCheckpoint);
      checkpoints().forEach(wireCheckpointSave);
      wireCopy();
      showDone(d.completion);
      $("courseView").hidden = false;
      buildRail();
      paint();
      barHeight();
      if (!d.completion) {
        var first = document.querySelector("#course .step, #course .checkpoint");
        var open = first && (isOpen(first) ? first : nextOpen(first));
        if (open && Object.keys(S.progress).length) bringToTop(open);
      }
    }).catch(function (e) {
      if (e.status === 401) {
        $("userBar").hidden = true;
        $("signin").hidden = false;
        CBMSignIn.mount($("signin"), { title: "Sign in to take this course", onSignedIn: start });
        return;
      }
      fail(e.message);
    });
    if (window.CBMBusy && CBMBusy.loading) CBMBusy.loading(document.querySelector(".tc"), p);
  }

  $("helpForm").addEventListener("submit", ask);
  $("helpClose").addEventListener("click", closeHelp);
  $("helpQuestion").addEventListener("input", function () {
    var n = $("helpQuestion").value.length;
    $("helpCount").textContent = n > 800 ? (1000 - n) + " characters left" : "";
  });
  $("helpQuestion").addEventListener("keydown", function (e) {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) ask(e);
  });
  $("completeTop").addEventListener("click", function () { complete($("completeTop")); });
  $("completeEnd").addEventListener("click", function () { complete($("completeEnd")); });
  window.addEventListener("resize", barHeight);
  start();
})();
