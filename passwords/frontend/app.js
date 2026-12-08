/* The set-password page (passwords/router.py). No CRM id, no password ever
   leaves this page except in the one POST that sets it. */
(function () {
  "use strict";
  var token = location.pathname.split("/").filter(Boolean).pop() || "";
  var api = "/api/passwords/" + encodeURIComponent(token);
  function $(id) { return document.getElementById(id); }
  function show(el, on) { el.hidden = !on; }
  function fail(el, text) { el.textContent = text; show(el, true); }
  function detail(resp, fallback) {
    return resp.json().then(function (b) { return (b && b.detail) || fallback; },
                            function () { return fallback; });
  }

  fetch(api, { headers: { Accept: "application/json" } }).then(function (resp) {
    show($("loading"), false);
    if (!resp.ok) {
      return detail(resp, "This link is no longer valid.").then(function (t) { fail($("pageError"), t); });
    }
    return resp.json().then(function (info) {
      $("userName").textContent = info.userName || "";
      $("username").value = info.userName || "";
      show($("who"), !!info.userName);
      var ul = $("rules");
      (info.rules || []).forEach(function (r) {
        var li = document.createElement("li");
        li.textContent = r;
        ul.appendChild(li);
      });
      show($("pwForm"), true);
      $("password").focus();
    });
  }, function () {
    show($("loading"), false);
    fail($("pageError"), "The page could not reach the server. Check your connection and reload.");
  });

  $("show").addEventListener("change", function () {
    var type = this.checked ? "text" : "password";
    $("password").type = type;
    $("confirm").type = type;
  });

  $("pwForm").addEventListener("submit", function (ev) {
    ev.preventDefault();
    var err = $("formError");
    show(err, false);
    var pw = $("password").value, again = $("confirm").value;
    if (!pw) { fail(err, "Type the new password."); return; }
    if (pw !== again) { fail(err, "The two passwords are not the same."); return; }
    var done = window.CBMBusy ? CBMBusy.start($("setBtn")) : function () {};
    fetch(api, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ password: pw, confirm: again, company_url: $("company_url").value })
    }).then(function (resp) {
      if (!resp.ok) {
        return detail(resp, "The password was not set. Try again.").then(function (t) { fail(err, t); });
      }
      return resp.json().then(function (b) {
        $("password").value = "";
        $("confirm").value = "";
        show($("pwForm"), false);
        $("doneText").textContent = (b && b.message) || "Your password is set.";
        show($("done"), true);
      });
    }, function () {
      fail(err, "The page could not reach the server. Nothing was changed; try again.");
    }).then(done, done);
  });
})();
