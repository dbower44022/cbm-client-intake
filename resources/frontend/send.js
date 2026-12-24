/* Resources: sending a file (#158, task 7; RD2, RD4).
 *
 * The browser sends the file straight to the network's storage, by a link the
 * application asks for at that moment. The link is never kept: a new try asks
 * for a new one. Nothing here ends a slow transfer: it is given up and started
 * again only when the line is cut, or when nothing at all has moved for STILL.
 *
 *   var job = RSSend.send({ api, resource, version, file, role, type, say });
 *   job.promise   resolves when the storage has the file and it waits for its
 *                 check; rejects in words. say(text, fraction or null).
 *   job.stop()    the member stopped it; the promise rejects with .stopped.
 *   RSSend.checked(read, version, role, say)   resolves with the file once it
 *                 has passed or was refused, or null after a long wait. */
(function (root) {
  "use strict";
  var TRIES = 4, STILL = 180000, CHECK_EVERY = 3000, CHECK_FOR = 300000;

  function words(bytes) {
    var mb = bytes / 1048576;
    if (mb < 0.95) return Math.max(1, Math.round(bytes / 1024)) + " KB";
    return (mb < 10 ? mb.toFixed(1) : String(Math.round(mb))) + " MB";
  }
  function extOf(name) {
    var m = /\.([A-Za-z0-9]{1,5})$/.exec(name || "");
    return m ? m[1].toLowerCase() : "";
  }
  function left(seconds) {
    if (seconds < 60) return "less than a minute left";
    var m = Math.round(seconds / 60);
    if (m < 60) return "about " + m + (m === 1 ? " minute" : " minutes") + " left";
    var h = Math.round(m / 60);
    return "about " + h + (h === 1 ? " hour" : " hours") + " left";
  }
  function wait(ms) { return new Promise(function (ok) { setTimeout(ok, ms); }); }
  function online() {
    if (navigator.onLine !== false) return Promise.resolve();
    return new Promise(function (ok) { root.addEventListener("online", ok, { once: true }); });
  }
  function stoppedError() { var e = new Error("Sending was stopped."); e.stopped = true; return e; }

  function send(o) {
    var over = false, xhr = null, wake = null;
    var stopping = new Promise(function (_, no) { wake = no; });
    stopping.catch(function () {});
    function orStopped(p) { return Promise.race([p, stopping]); }

    function put(link) {
      return new Promise(function (ok, no) {
        var x = xhr = new XMLHttpRequest(), began = Date.now(), timer = null;
        function lost() { var e = new Error("cut"); e.cut = true; no(e); }
        function alive() { clearTimeout(timer); timer = setTimeout(function () { x.abort(); lost(); }, STILL); }
        x.open("PUT", link.secretUrl);
        Object.keys(link.headers || {}).forEach(function (h) { x.setRequestHeader(h, link.headers[h]); });
        x.upload.onprogress = function (ev) {
          alive();
          var sent = Math.min(ev.loaded, o.file.size), took = (Date.now() - began) / 1000;
          var text = words(sent) + " of " + words(o.file.size) + " sent";
          if (took > 4 && sent > 0 && sent < o.file.size) text += ", " + left(took * (o.file.size - sent) / sent);
          o.say(sent >= o.file.size ? "All sent. Waiting for the storage to answer…" : text, sent / o.file.size);
        };
        x.onload = function () {
          clearTimeout(timer);
          if (x.status >= 200 && x.status < 300) { ok(); return; }
          no(new Error("The storage did not accept the file. Choose the file again, then press the button again."));
        };
        x.onerror = function () { clearTimeout(timer); lost(); };
        x.onabort = function () { clearTimeout(timer); lost(); };
        alive();
        x.send(o.file);
      });
    }

    async function tell(fileId) {
      for (var n = 1; ; n++) {
        try {
          return await orStopped(o.api("/items/" + o.resource + "/versions/" + o.version + "/uploaded",
            { method: "POST", body: { fileId: fileId } }));
        } catch (e) {
          if (e.stopped || n >= TRIES || (e.status && e.status !== 503)) throw e;
          await orStopped(wait(2000 * n)); await orStopped(online());
        }
      }
    }

    async function run() {
      for (var n = 1; ; n++) {
        if (n === 1) o.say("Starting…", 0);
        try {
          var up = (await orStopped(o.api("/items/" + o.resource + "/versions/" + o.version + "/upload",
            { method: "POST", body: { contentType: o.type, size: o.file.size, role: o.role || "main" } }))).upload;
          await orStopped(put(up));
          return (await tell(up.fileId)).file;
        } catch (e) {
          if (over || e.stopped) throw stoppedError();
          // Refused in words: the file is not accepted, or the resource is held.
          if (e.status && e.status !== 503) throw e;
          if (n >= TRIES) {
            throw new Error(e.cut || e.timeout || e instanceof TypeError ? "The file could not be sent: the connection was cut " + TRIES
              + " times. Nothing you typed is lost. Check your connection, then press the button again." : e.message);
          }
          o.say(navigator.onLine === false ? "The connection is lost. Sending starts again by itself when it is back."
            : (e.cut ? "The connection was cut." : "That did not work.") + " Sending the file again (try " + (n + 1) + " of " + TRIES + ")…", null);
          await orStopped(online());
          await orStopped(wait(1500 * n));
        }
      }
    }
    return { promise: run(), stop: function () { over = true; wake(stoppedError()); if (xhr) xhr.abort(); } };
  }

  async function checked(read, version, role, say) {
    var began = Date.now();
    say("The file arrived. It is being checked; this usually takes less than a minute.");
    while (Date.now() - began < CHECK_FOR) {
      await wait(CHECK_EVERY);
      var r;
      try { r = await read(); } catch (e) { if (e.status && e.status !== 503) throw e; continue; }
      var v = (r.versions || []).filter(function (x) { return x.id === version; })[0];
      var f = v && (v.files || []).filter(function (x) { return x.role === role; })[0];
      if (f && (f.state === "passed" || f.state === "refused")) return f;
    }
    return null;
  }

  root.RSSend = { send: send, checked: checked, words: words, extOf: extOf };
})(window);
