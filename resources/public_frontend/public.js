/* The public Resources page (#158, task 9). The server makes each page whole
 * (resources/public.py) and every part works without this script. Here the
 * list follows what is typed, a file opens without leaving the page, and a
 * problem is said beside its button. A file's address is asked for at the
 * press, arrives as secretUrl (a name busy.js hides) and is kept nowhere. */
(function () {
  "use strict";
  function $(id) { return document.getElementById(id); }

  // --- the list ---------------------------------------------------------------------------------
  var form = $("findForm"), timer = null, last = null;
  function look() {
    clearTimeout(timer);
    var asked = new URLSearchParams();
    if ($("q").value.trim()) asked.set("q", $("q").value.trim());
    if ($("category").value) asked.set("category", $("category").value);
    var address = location.pathname + (String(asked) ? "?" + asked : "");
    if (address === last) return;
    last = address;
    fetch(address, { credentials: "omit" })
      .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.text(); })
      .then(function (html) {
        if (last !== address) return;   // something newer was asked
        var d = new DOMParser().parseFromString(html, "text/html");
        $("list").replaceWith(d.getElementById("list"));
        $("count").textContent = d.getElementById("count").textContent;
        history.replaceState(null, "", address);   // so that Back returns to this list
      })
      // The server's own page says what is wrong.
      .catch(function () { if (last === address) location.assign(address); });
  }
  if (form) {
    last = location.pathname + location.search;
    $("q").addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(look, 400); });
    $("category").addEventListener("change", look);
    form.addEventListener("submit", function (ev) { ev.preventDefault(); last = null; look(); });
  }

  // --- one resource -----------------------------------------------------------------------------
  // Back to the list as it was left: with its words and its category.
  if ($("back") && document.referrer) {
    var from = new URL(document.referrer);
    if (from.origin === location.origin && from.pathname === $("back").pathname) $("back").href = from.href;
  }
  function say(text) { $("wrong").textContent = text || ""; }
  function ask(f) {
    say();
    return fetch(f.action, { method: "POST", credentials: "omit", headers: { Accept: "application/json" } })
      .catch(function () { throw new Error("The connection was lost. Check it, then try again."); })
      .then(function (r) {
        return r.json().catch(function () { return null; }).then(function (d) {
          if (r.ok && d) return d.link.secretUrl;
          throw new Error(d && typeof d.detail === "string" ? d.detail : "Something went wrong. Try again in a few minutes.");
        });
      });
  }
  function save(address) {
    var a = document.createElement("a");
    a.href = address; a.rel = "noreferrer";
    document.body.appendChild(a); a.click(); a.remove();
  }
  /* A fresh link at every press, and again from where the video stopped. */
  function play(address) {
    var stage = $("stage"), at = stage.firstChild ? stage.firstChild.currentTime || 0 : 0;
    var v = document.createElement("video");
    v.className = "rp__video"; v.controls = true; v.autoplay = true; v.playsInline = true;
    v.setAttribute("aria-label", document.querySelector("h1").textContent);
    if (at) v.addEventListener("loadedmetadata", function () { v.currentTime = at; }, { once: true });
    v.addEventListener("error", function () { say("The video stopped. Press Play video to go on from there."); }, { once: true });
    v.src = address;
    stage.textContent = ""; stage.appendChild(v); v.focus();
  }
  document.querySelectorAll("form[data-act='save'], form[data-act='play']").forEach(function (f) {
    var busy = false;
    f.addEventListener("submit", function (ev) {
      ev.preventDefault();
      if (busy) return;   // one press, one link; its spinner shows
      busy = true;
      ask(f).then(f.dataset.act === "play" ? play : save)
        .catch(function (e) { say(e.message); })
        .finally(function () { busy = false; });
    });
  });
})();
