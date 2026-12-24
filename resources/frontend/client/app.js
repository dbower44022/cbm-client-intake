/* A client's resources (#158, prds/158-resources-design-plan.md, task 8; RS2,
 * RS5, RS17, RS22). One page: the list, and one resource.
 *
 * The link's secret is read from behind the # (secret.js) and sent in the body
 * of each request as secretLink. A file's address arrives as secretUrl, is used
 * at the press and kept nowhere (RD2). Both names begin "secret", so busy.js
 * leaves their values out of every report. */
(function () {
  "use strict";
  var TYPES = { pdf: "PDF", docx: "Word", pptx: "PowerPoint", xlsx: "Excel", png: "Picture", jpg: "Picture", video: "Video" };
  var all = [], found = null, asked = null, kept = 0, left = null, leftIn = "#list";

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function button(label, run, quiet) {
    var b = el("button", "cbm-button" + (quiet ? " cbm-button--secondary" : ""), label);
    b.type = "button";
    b.addEventListener("click", function () { run(b); });
    return b;
  }
  function day(v) {
    var d = new Date(/^\d{4}-\d\d-\d\d$/.test(v) ? v + "T12:00:00" : v);
    return !v || isNaN(d) ? "" : d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  }
  function size(n) {
    return n >= 1e6 ? (n / 1e6).toFixed(n < 1e7 ? 1 : 0) + " MB" : Math.max(1, Math.round(n / 1000)) + " KB";
  }
  function stars(r) {
    return r.rating && r.rating.count ? r.rating.average.toFixed(1) + " of 5 stars, " + r.rating.count
      + (r.rating.count === 1 ? " rating" : " ratings") : "Not rated yet";
  }
  function facts(r) {
    return [(TYPES[r.type] || "File") + (r.size ? ", " + size(r.size) : ""), r.category, stars(r)].filter(Boolean).join(" · ");
  }

  function ask(path, body) {
    var sent = Object.assign({}, body, { secretLink: location.hash.slice(1) });
    return fetch("/resources/api/client" + path, { method: "POST", credentials: "omit",
      headers: { "Content-Type": "application/json", Accept: "application/json" }, body: JSON.stringify(sent) })
      .catch(function () { throw new Error("The connection was lost. Check it, then try again."); })
      .then(function (r) {
        return r.json().catch(function () { return null; }).then(function (d) {
          if (r.ok && d) return d;
          // The link stopped while the page was open: the page says how.
          if (r.status === 403) start();
          var e = new Error(d && typeof d.detail === "string" ? d.detail : "Something went wrong. Try again in a few minutes.");
          e.status = r.status;
          throw e;
        });
      });
  }

  // --- the list -------------------------------------------------------------------------------
  function show(view) {
    ["loading", "closedView", "listView", "oneView"].forEach(function (v) { $(v).hidden = v !== view; });
    $("intro").hidden = view !== "listView";
  }
  function closed(title, words, again) {
    $("closedTitle").textContent = title; $("closedWords").textContent = words;
    $("againBtn").hidden = !again; $("contactLine").hidden = !!again;
    show("closedView");
    document.title = title;
  }
  function start() {
    show("loading");
    ask("/open").then(function (d) {
      if (d.state !== "open") { closed(d.title, d.words); return; }
      all = d.resources; found = null;
      var pick = $("category"), chosen = pick.value;
      pick.textContent = "";
      var used = d.categories.filter(function (c) { return all.some(function (r) { return r.category === c; }); });
      ["All categories"].concat(used).forEach(function (c, i) { var o = el("option", null, c); o.value = i ? c : ""; pick.appendChild(o); });
      pick.value = used.indexOf(chosen) < 0 ? "" : chosen;
      $("until").textContent = d.until ? "Your mentoring has closed. This link works until " + day(d.until) + "." : "";
      $("until").hidden = !d.until;
      return offer();
    }).catch(function (e) {
      if (e.status !== 403) closed("Your resources could not load", e.message, true);
    });
  }
  /* Whether there is an assistant, asked before the list is shown so that the
     page does not move under the reader; the list never waits long for it. */
  function offer() {
    var late = new Promise(function (r) { setTimeout(r, 4000); });
    return Promise.race([ask("/assistant").catch(function () { return null; }), late]).then(function (d) {
      $("askForm").hidden = !(d && d.on);
      if (d && d.on) $("needCount").textContent = "You can ask " + d.questions + (d.questions === 1 ? " question" : " questions") + " a month.";
      if ($("closedView").hidden) route();
    });
  }
  function fold(s) { return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
  function toOne(a, id, from) {
    a.href = location.href; a.dataset.id = id;
    a.addEventListener("click", function (ev) {
      if (ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
      ev.preventDefault(); kept = window.scrollY; left = id; leftIn = from;
      history.pushState({ one: id }, "", location.href); route();
    });
  }
  function draw() {
    var words = fold($("words").value).split(/\s+/).filter(Boolean), category = $("category").value, q = $("words").value.trim();
    var inside = found && found.words === q ? found.ids : [];
    var rows = all.filter(function (r) {
      if (category && r.category !== category) return false;
      var text = fold([r.title, r.description, r.category, TYPES[r.type]].join(" "));
      return inside.indexOf(r.id) >= 0 || words.every(function (w) { return text.indexOf(w) >= 0; });
    });
    if (inside.length) rows.sort(function (a, b) { return (inside.indexOf(a.id) + 1 || 1e6) - (inside.indexOf(b.id) + 1 || 1e6); });
    var list = $("list");
    list.textContent = "";
    rows.forEach(function (r) {
      var li = el("li", "rc__item"), h = el("h2"), a = el("a", null, r.title);
      toOne(a, r.id, "#list");
      h.appendChild(a); li.appendChild(h);
      li.appendChild(el("p", "rc__facts", facts(r)));
      li.appendChild(el("p", "rc__about", r.description));
      list.appendChild(li);
    });
    $("count").textContent = !all.length ? "There are no resources here yet. Ask your mentor what they suggest."
      : !rows.length ? "Nothing fits what you typed or chose. Try other words, or all categories."
      : rows.length === all.length ? all.length + (all.length === 1 ? " resource" : " resources")
      : rows.length + " of " + all.length + " resources";
  }
  /* The words the list shows answer at once; the search that also reads what
     is inside each resource joins them when it answers, best first. */
  function look() {
    draw();
    clearTimeout(look.timer);
    var q = $("words").value.trim();
    if (!q) return;
    look.timer = setTimeout(function () {
      var mine = asked = {};
      ask("/search", { words: q }).then(function (d) {
        if (asked !== mine) return;
        found = { words: q, ids: d.ids }; draw();
      }).catch(function () { /* what the list shows stands */ });
    }, 350);
  }

  // --- describe what you need --------------------------------------------------------------------
  /* Claude's words are shown as text, never as HTML. The question and the
     answer travel under names that begin "secret" and are kept nowhere. */
  var asking = false;
  function describe(ev) {
    ev.preventDefault();
    var need = $("need"), bad = $("needWrong"), out = $("answers");
    if (asking) { say(bad, "Claude is still reading. Wait for its answer first."); return; }
    say(bad);
    if (!need.value.trim()) { say(bad, "Describe what you need."); need.focus(); return; }
    asking = true;
    out.textContent = "";
    out.appendChild(el("p", "rc__waiting", "Claude is reading all the resources. This can take up to a minute."));
    ask("/ask", { secretQuestion: need.value }).then(function (d) {
      var a = d.secretAnswer;
      out.textContent = "";
      if (!a.available) { say(bad, a.message); return; }
      if (!a.recommendations.length) { out.appendChild(el("p", "rc__about", a.message)); return; }
      out.appendChild(el("h2", "rc__fits", a.recommendations.length === 1 ? "This resource fits" : "These resources fit, best first"));
      var ul = el("ul", "rc__list");
      a.recommendations.forEach(function (r) {
        var li = el("li", "rc__item"), h = el("h3"), link = el("a", null, r.title);
        toOne(link, r.id, "#answers");
        h.appendChild(link); li.appendChild(h);
        li.appendChild(el("p", "rc__facts", facts(r)));
        li.appendChild(el("p", "rc__about", r.reason || r.description));
        ul.appendChild(li);
      });
      out.appendChild(ul);
    }).catch(function (e) { out.textContent = ""; say(bad, e.message); })
      .finally(function () { asking = false; });
  }

  // --- one resource ------------------------------------------------------------------------------
  function route() {
    var id = history.state && history.state.one;
    if (!id) {
      show("listView"); document.title = "Resources"; draw(); window.scrollTo(0, kept);
      var from = left && document.querySelector(leftIn + ' a[data-id="' + left + '"]');
      if (from) from.focus({ preventScroll: true });
      left = null;
      return;
    }
    show("loading");
    ask("/items/" + encodeURIComponent(id)).then(function (d) { one(d.resource); })
      .catch(function (e) { if (e.status !== 403) lost(e); });
  }
  function back() {
    var p = el("p", "rc__back"), a = el("a", null, "← Back to all resources");
    a.href = location.href;
    a.addEventListener("click", function (ev) {
      ev.preventDefault();
      // Reached from the list, the browser's own Back does the same; a page opened here has none.
      if (left) history.back(); else { history.replaceState(null, "", location.href); route(); }
    });
    p.appendChild(a);
    return p;
  }
  function lost(e) {
    var box = $("oneView");
    box.textContent = "";
    box.appendChild(back());
    box.appendChild(el("p", "form-error", e.message));
    if (e.status !== 404) box.appendChild(button("Try again", route));
    show("oneView");
  }
  /* A place for a problem, beside what it is about. */
  function wrong(id) { var p = el("p", "form-error"); p.setAttribute("role", "alert"); p.hidden = true; if (id) p.id = id; return p; }
  function say(p, text) { p.textContent = text || ""; p.hidden = !text; }

  function one(r) {
    var box = $("oneView"), video = r.type === "video", site = video && !r.size;
    box.textContent = "";
    box.appendChild(back());
    var h = el("h2", "rc__title", r.title); h.tabIndex = -1;
    box.appendChild(h);
    var line = el("p", "rc__facts", facts(r)); box.appendChild(line);
    box.appendChild(el("p", "rc__text", r.description));
    var bad = wrong(), acts = el("div", "rc__acts"), stage = el("div");
    acts.appendChild(button(site ? "Watch the video" : video ? "Play video" : "Download", function () {
      if (site) return onSite(r, bad);
      if (video) return play(r, stage, bad);
      open(r, {}, bad);
    }));
    if (video && !site) acts.appendChild(button("Get the transcript", function () { open(r, { role: "transcript" }, bad); }, true));
    box.appendChild(stage); box.appendChild(acts);
    if (site) box.appendChild(el("p", "rc__facts", "The video is on a public website and opens in a new tab."));
    box.appendChild(bad);
    if (r.summary) { box.appendChild(el("h3", null, "What is inside")); box.appendChild(el("p", "rc__text", r.summary)); }
    box.appendChild(rating(r, line));
    box.appendChild(problem(r));
    if (r.versions.length > 1) {
      var d = el("details", "rc__versions"), ul = el("ul");
      d.appendChild(el("summary", null, "What changed in each version"));
      r.versions.forEach(function (v) {
        var li = el("li"); li.appendChild(el("b", null, "Version " + v.number)); li.appendChild(document.createTextNode(", " + day(v.publishedAt) + ". " + v.changeNote)); ul.appendChild(li);
      });
      d.appendChild(ul); box.appendChild(d);
    }
    show("oneView"); document.title = r.title;
    window.scrollTo(0, 0); h.focus({ preventScroll: true });
  }
  function fresh(r, body) { return ask("/items/" + encodeURIComponent(r.id) + "/open", body); }
  function open(r, body, bad) {
    say(bad);
    fresh(r, body).then(function (d) {
      var a = el("a"); a.href = d.link.secretUrl; a.rel = "noreferrer";
      document.body.appendChild(a); a.click(); a.remove();
    }).catch(function (e) { say(bad, e.message); });
  }
  function onSite(r, bad) {
    // A new tab may be opened only by the press itself.
    var tab = window.open("", "_blank");
    if (tab) tab.opener = null;
    say(bad);
    fresh(r, {}).then(function (d) { if (tab) tab.location.replace(d.link.secretUrl); else location.href = d.link.secretUrl; })
      .catch(function (e) { if (tab) tab.close(); say(bad, e.message); });
  }
  /* A fresh link at every press, and again from where the video stopped. */
  function play(r, stage, bad) {
    var from = stage.firstChild ? stage.firstChild.currentTime || 0 : 0;
    say(bad);
    fresh(r, {}).then(function (d) {
      var v = el("video", "rc__video");
      v.controls = true; v.autoplay = true; v.playsInline = true; v.setAttribute("aria-label", r.title); v.src = d.link.secretUrl;
      if (from) v.addEventListener("loadedmetadata", function () { v.currentTime = from; }, { once: true });
      v.addEventListener("error", function () { say(bad, "The video stopped. Press Play video to go on from there."); }, { once: true });
      stage.textContent = ""; stage.appendChild(v); v.focus();
    }).catch(function (e) { say(bad, e.message); });
  }

  function rating(r, line) {
    var set = el("fieldset", "rc__box"), row = el("div", "rc__stars"), bad = wrong(), said = el("p", "rc__facts");
    set.appendChild(el("legend", null, "Did it help you?"));
    function paint() {
      Array.prototype.forEach.call(row.children, function (b, i) {
        b.classList.toggle("is-on", i < (r.yourStars || 0)); b.setAttribute("aria-pressed", String(i + 1 === r.yourStars));
      });
      said.textContent = r.yourStars ? "You gave it " + r.yourStars + " of 5 stars. Press a star to change it." : "Press a star, from 1 for not at all to 5 for very much.";
    }
    said.setAttribute("role", "status");
    [1, 2, 3, 4, 5].forEach(function (n) {
      var b = el("button", "rc__star", "★"); b.type = "button"; b.setAttribute("aria-label", n + (n === 1 ? " star" : " stars"));
      b.addEventListener("click", function () {
        say(bad);
        ask("/items/" + encodeURIComponent(r.id) + "/rate", { stars: n }).then(function (d) {
          r.yourStars = d.yourStars; r.rating = d.rating; paint(); line.textContent = facts(r);
          all.forEach(function (x) { if (x.id === r.id) x.rating = d.rating; });
        }).catch(function (e) { say(bad, "Your rating was not saved. " + e.message); });
      });
      row.appendChild(b);
    });
    set.appendChild(row); set.appendChild(said); set.appendChild(bad);
    paint();
    return set;
  }

  var WORD = { fixed: "Fixed", not_a_problem: "Not a problem" };
  function problem(r) {
    var d = el("details", "rc__box"), form = el("form"), note = el("textarea"), bad = wrong("noteWrong"), list = el("ul", "rc__told");
    d.appendChild(el("summary", null, "Report a problem with this resource"));
    var f = el("div", "cbm-field"), l = el("label", null, "What is wrong? "); l.htmlFor = "note";
    l.appendChild(el("span", "rc__need", "Required"));
    note.id = "note"; note.rows = 4; note.maxLength = 2000; note.setAttribute("aria-describedby", "noteHelp noteWrong");
    var help = el("p", "rc__facts", "The people who look after this resource read it. Please leave out your name and your business's name."); help.id = "noteHelp";
    f.appendChild(l); f.appendChild(note); f.appendChild(bad); f.appendChild(help); form.appendChild(f);
    var send = el("button", "cbm-button cbm-button--secondary", "Send report"); send.type = "submit"; form.appendChild(send);
    function paint() {
      list.textContent = ""; list.hidden = !r.yourFlags.length;
      r.yourFlags.forEach(function (x) {
        var li = el("li");
        li.appendChild(el("b", null, (WORD[x.status] || "Waiting for an answer") + ", " + day(x.at)));
        li.appendChild(el("p", null, x.note));
        if (x.reply) li.appendChild(el("p", null, "Our answer: " + x.reply));
        list.appendChild(li);
      });
    }
    var busy = false;
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      say(bad);
      if (busy) return;
      if (!note.value.trim()) { say(bad, "Say what is wrong."); note.focus(); return; }
      busy = true;
      ask("/items/" + encodeURIComponent(r.id) + "/flag", { note: note.value }).then(function (x) {
        r.yourFlags.unshift({ note: x.flag.note, status: x.flag.status, at: new Date().toISOString(), reply: "" });
        note.value = ""; paint();
        thanks.textContent = "Thank you. Your report was sent, and the answer will show here.";
      }).catch(function (e) { say(bad, "Your report was not sent. " + e.message); })
        .finally(function () { busy = false; });
    });
    var thanks = el("p", "rc__thanks"); thanks.setAttribute("role", "status");
    form.appendChild(thanks);
    d.appendChild(form); d.appendChild(list);
    if (r.yourFlags.length) d.open = true;
    paint();
    return d;
  }

  // --- the chapter's contact, and the start ----------------------------------------------------------
  (function () {
    var c = $("contact").dataset, ways = $("contactWays"), first = true;
    [["at ", c.email, "mailto:" + c.email], ["on ", c.phone, "tel:" + String(c.phone).replace(/[^\d+]/g, "")]].forEach(function (w) {
      if (!w[1]) return;
      ways.appendChild(document.createTextNode((first ? " " : ", or ") + w[0]));
      var a = el("a", null, w[1]); a.href = w[2]; ways.appendChild(a); first = false;
    });
  })();
  $("askForm").addEventListener("submit", describe);
  $("words").addEventListener("input", look);
  $("category").addEventListener("change", draw);
  $("findForm").addEventListener("submit", function (ev) { ev.preventDefault(); look(); });
  $("againBtn").addEventListener("click", start);
  window.addEventListener("popstate", function () { if (!$("closedView").hidden) return; route(); });
  window.addEventListener("hashchange", start);
  start();
})();
