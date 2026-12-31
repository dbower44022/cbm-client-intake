/* CBMPicture — pictures of a page, and marks drawn on a picture.
 *
 *   CBMPicture.capture()                  a picture of the window as it is now
 *   CBMPicture.ofHtml(fill)               a picture of a page nobody sees, built by fill(document)
 *   CBMPicture.refusal(file)              why a file cannot be used, or ""
 *   CBMPicture.markUp({ src, … })         the drawing tool, in a pop-up
 *
 * capture() is the report form's method (reportform.js), moved here unchanged
 * when a second page needed it (prds/179-review-email-templates-plan.md, task
 * 2). The drawing tool belongs to no page: it is given a picture and hands
 * back a flat JPEG of 1.5 MB at most, with a written description.
 */
(function () {
  "use strict";
  if (window.CBMPicture) return;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  // --- taking a picture ------------------------------------------------------------------

  /* The page (stop 3a, Doug 12-12-26: automatic, option C). It draws itself
   * into a picture with the vendored modern-screenshot, so no browser prompt
   * appears; embedded frames come out blank. Anything marked data-cbm-noshot
   * is left out. A JPEG scaled to fit the central system's 1.5 MB limit; after
   * 8 seconds it gives up. Returns a Promise of a data address, or null. */
  var SHOT_MAX = 1500000;
  var SHOT_MS = 8000;
  var shotLib = null;
  function loadShotLib() {
    if (window.modernScreenshot) return Promise.resolve();
    if (shotLib) return shotLib;
    shotLib = new Promise(function (resolve, reject) {
      var sc = document.createElement("script");
      sc.src = "/shared/vendor/modern-screenshot/modern-screenshot.js";
      sc.onload = function () { resolve(); };
      sc.onerror = function () { shotLib = null; reject(new Error("load")); };
      document.head.appendChild(sc);
    });
    return shotLib;
  }
  function bytesOf(dataUrl) { return Math.floor((dataUrl.length - dataUrl.indexOf(",") - 1) * 3 / 4); }
  /* The page's own web fonts, as rules the picture can carry. Their
   * stylesheet is another site's, which the tool may not read from the page,
   * so it drew every report in a wider font inside boxes measured for ours:
   * words wrapped over the line below, and a report showed an overlap the
   * member never had (#172). Only the faces in use, so it stays small. A
   * failure costs the fonts, never the picture. */
  var FONT_MS = 2500;
  // Written alike: the browser says U+0-FF where the stylesheet says U+0000-00FF.
  function clean(s) { return String(s || "").replace(/["'\s]/g, "").toLowerCase().replace(/(u\+|-)0+(?=[0-9a-f])/g, "$1"); }
  function dataUrlOf(blob) {
    return new Promise(function (resolve, reject) {
      var rd = new FileReader();
      rd.onload = function () { resolve(String(rd.result)); };
      rd.onerror = reject;
      rd.readAsDataURL(blob);
    });
  }
  function pageFonts() {
    var used = {};
    if (document.fonts) document.fonts.forEach(function (f) {
      if (f.status === "loaded") used[[clean(f.family), clean(f.weight), clean(f.style), clean(f.unicodeRange)].join("|")] = true;
    });
    var links = [].slice.call(document.querySelectorAll('link[rel="stylesheet"][href*="//fonts.googleapis.com/"]'));
    var read = Promise.all(links.map(function (l) {
      return fetch(l.href, { credentials: "omit" }).then(function (r) { return r.ok ? r.text() : ""; });
    })).then(function (texts) {
      return (texts.join("\n").match(/@font-face\s*{[^}]*}/g) || []).filter(function (face) {
        function of(name) { var m = new RegExp("(?:^|[;{\\s])" + name + "\\s*:\\s*([^;}]+)").exec(face); return clean(m && m[1]); }
        return used[[of("font-family"), of("font-weight"), of("font-style"), of("unicode-range")].join("|")];
      });
    }).then(function (faces) {
      // The tool takes the rules as they are, and a picture may load nothing:
      // each file goes into its rule. One file often serves several weights.
      var files = {};
      return Promise.all(faces.map(function (face) {
        var m = /url\(\s*["']?(https:[^"')]+)["']?\s*\)/.exec(face);
        if (!m) return face;
        files[m[1]] = files[m[1]] || fetch(m[1], { credentials: "omit" }).then(function (r) {
          if (!r.ok) throw new Error("font");
          return r.blob();
        }).then(dataUrlOf);
        return files[m[1]].then(function (data) { return face.replace(m[0], function () { return "url(" + data + ")"; }); });
      }));
    }).then(function (faces) { return faces.join("\n"); }).catch(function () { return ""; });
    var late = new Promise(function (resolve) { setTimeout(function () { resolve(""); }, FONT_MS); });
    return Promise.race([read, late]);
  }
  function capture() {
    var fonts = "";
    var root = document.documentElement;
    var width = Math.max(root.scrollWidth, window.innerWidth || 0) || 1600;
    function draw(scale, quality) {
      return window.modernScreenshot.domToJpeg(root, {
        scale: scale, quality: quality, backgroundColor: "#ffffff",
        width: window.innerWidth, height: window.innerHeight,
        font: fonts ? { cssText: fonts } : undefined,
        style: { transform: "translateY(-" + (window.scrollY || 0) + "px)" },
        filter: function (node) {
          return !(node && node.nodeType === 1 && node.hasAttribute && node.hasAttribute("data-cbm-noshot"));
        },
      });
    }
    var work = loadShotLib().then(pageFonts).then(function (css) {
      fonts = css;
      var scale = Math.min(1, 1600 / width);
      return draw(scale, 0.8).then(function (url) {
        return bytesOf(url) <= SHOT_MAX ? url : draw(scale * 0.6, 0.6).then(function (u2) {
          return bytesOf(u2) <= SHOT_MAX ? u2 : null;
        });
      });
    });
    var late = new Promise(function (resolve) { setTimeout(function () { resolve("late"); }, SHOT_MS); });
    return Promise.race([work, late]).then(function (r) {
      if (r === "late") throw new Error("late");
      return r;
    });
  }

  /* One element, whole, however far it runs past the window. No web fonts of
   * its own: ofHtml's page uses the computer's. */
  function captureNode(node) {
    var w = node.scrollWidth || 1, h = node.scrollHeight || 1;
    var tries = [[2, 0.9], [1.5, 0.8], [1, 0.75], [0.6, 0.6]];
    function draw(i) {
      if (i >= tries.length) return Promise.resolve(null);
      // A browser draws no picture taller than about 16,000 pixels.
      return window.modernScreenshot.domToJpeg(node, { scale: Math.min(tries[i][0], 12000 / h), quality: tries[i][1],
        backgroundColor: "#ffffff", width: w, height: h })
        .then(function (url) { return bytesOf(url) <= SHOT_MAX ? url : draw(i + 1); });
    }
    var late = new Promise(function (_, reject) { setTimeout(function () { reject(new Error("late")); }, SHOT_MS); });
    return Promise.race([loadShotLib().then(function () { return draw(0); }), late]);
  }

  /* A picture of a page nobody sees: fill(document) builds it in a frame that
   * may run nothing. The library copies what it draws into this page, where a
   * leftover onerror="…" would run, so everything that could act is taken out
   * first, by the browser's own reading of the page. */
  function ofHtml(fill, width) {
    var frame = el("iframe", "cbm-pic__frame");
    frame.setAttribute("sandbox", "allow-same-origin");
    frame.setAttribute("aria-hidden", "true");
    frame.tabIndex = -1;
    frame.style.width = (width || 720) + "px";
    function gone() { frame.remove(); }
    var work = new Promise(function (resolve, reject) {
      frame.onload = function () {
        frame.onload = null;
        try {
          var doc = frame.contentDocument;
          fill(doc);
          disarm(doc);
          resolve(captureNode(doc.body));
        } catch (e) { reject(e); }
      };
      frame.srcdoc = "<!DOCTYPE html><html><head><meta charset='utf-8'></head><body></body></html>";
      document.body.appendChild(frame);
    });
    work.then(gone, gone);
    return work;
  }
  function disarm(doc) {
    doc.querySelectorAll("script, iframe, frame, object, embed, link, meta, base, template, use, animate, set").forEach(function (n) {
      if (!doc.head.contains(n)) n.remove();
    });
    doc.querySelectorAll("*").forEach(function (n) {
      Array.prototype.slice.call(n.attributes).forEach(function (a) {
        if (/^on/i.test(a.name) || /^\s*(javascript|vbscript):/i.test(a.value.replace(/[\u0000-\u0020]/g, ""))) n.removeAttribute(a.name);
      });
    });
  }

  // --- a picture that a member chose or pasted ----------------------------------------

  var KINDS = ["image/png", "image/jpeg"];
  function refusal(file) {
    if (KINDS.indexOf(file.type) < 0) return "Only a PNG or JPEG picture can be added. This file is " + (file.type || "of another kind") + ".";
    if (file.size > SHOT_MAX) {
      return "The picture is " + (file.size / 1000000).toFixed(1) + " MB, and 1.5 MB is the most that can be added. Use a picture of a smaller part of the screen.";
    }
    return "";
  }
  /* The picture on the clipboard, or null. A copy that also holds words is
   * words: a cell copied from a spreadsheet brings a picture of itself. */
  function pasted(e) {
    var d = e.clipboardData;
    if (!d || (d.getData("text/plain") || "").trim()) return null;
    return Array.prototype.filter.call(d.files || [], function (f) { return /^image\//.test(f.type); })[0] || null;
  }

  // --- the drawing tool -----------------------------------------------------------------
  //
  // A mark is kept in the picture's own pixels: {kind, x, y, w, h} for a box and
  // a text box (whose h follows its words), {kind, x, y, x2, y2} for an arrow
  // that points at x2, y2. It is shown as SVG over the picture and drawn once,
  // on a canvas, when the picture is posted.

  var RED = "#C8102E", INK = "#111827", HALO = "rgba(255,255,255,.75)";
  var NAMES = { box: "Box", arrow: "Arrow", text: "Text box" };

  function ensureDialog() {
    if (window.CBMDialog) return Promise.resolve();
    return new Promise(function (resolve, reject) {
      var css = document.createElement("link");
      css.rel = "stylesheet"; css.href = "/shared/dialog.css";
      document.head.appendChild(css);
      var sc = document.createElement("script");
      sc.src = "/shared/dialog.js";
      sc.onload = function () { resolve(); };
      sc.onerror = function () { reject(new Error("The drawing tool could not load. Check your connection, then try again.")); };
      document.head.appendChild(sc);
    });
  }
  function loadImage(src) {
    return new Promise(function (resolve, reject) {
      var img = new Image();
      img.onload = function () { resolve(img); };
      img.onerror = function () { reject(new Error("The picture could not be read. Use another PNG or JPEG picture.")); };
      img.src = src;
    });
  }

  /* markUp({ src, title, shows, text, post, onClose, opener })
   *   shows     what the picture shows, in words, to which the marks are added;
   *             left out, the member says it
   *   text      a comment begun already
   *   post      function ({ dataUrl, description, text }) -> Promise; a refusal
   *             is shown in the pop-up and nothing is lost
   *   onClose   function (text, posted): the comment comes back when not posted */
  function markUp(o) {
    return ensureDialog().then(function () { return loadImage(o.src); }).then(function (img) { return tool(o, img); });
  }

  function tool(o, img) {
    var W = img.naturalWidth, H = img.naturalHeight;
    var u = Math.max(W, 600) / 720;            // the size of a line and a letter, in the picture's pixels
    var FONT = 16 * u, LINE = 20 * u, PAD = 6 * u;
    var pen = document.createElement("canvas").getContext("2d");
    var marks = [], chosen = null, armed = "", drag = null, ownWords = !o.shows, sending = false, posted = false;

    // --- the pop-up's parts
    var root = el("div", "cbm-pic");
    var side = el("div", "cbm-pic__side"), tools = el("div", "cbm-pic__tools");
    tools.setAttribute("role", "group"); tools.setAttribute("aria-label", "Marks");
    var buttons = {};
    ["box", "arrow", "text"].forEach(function (kind) {
      var b = el("button", "cbm-dlg__btn cbm-dlg__btn--second cbm-pic__tool", NAMES[kind]);
      b.type = "button"; b.setAttribute("aria-pressed", "false");
      b.addEventListener("click", function (e) {
        dlg.say("");
        if (e.detail === 0) { arm(""); addInMiddle(kind); } else arm(armed === kind ? "" : kind);
      });
      buttons[kind] = b; tools.appendChild(b);
    });
    var removeBtn = el("button", "cbm-dlg__btn cbm-dlg__btn--second", "Remove mark");
    removeBtn.type = "button";
    removeBtn.addEventListener("click", function () {
      if (!chosen) { dlg.say("Choose a mark on the picture first, then press Remove mark."); return; }
      remove(chosen);
    });
    tools.appendChild(removeBtn);
    side.appendChild(tools);
    var how = el("p", "cbm-pic__help");
    side.appendChild(how);
    function field(label, required, control, help) {
      var l = el("label", "cbm-pic__field"), k = el("span", "cbm-pic__label", label);
      if (required) k.appendChild(el("span", "cbm-pic__req", " Required"));
      l.appendChild(k); l.appendChild(control);
      if (help) l.appendChild(el("span", "cbm-pic__help", help));
      side.appendChild(l);
      return l;
    }
    var words = el("textarea", "cbm-pic__input"); words.rows = 2; words.maxLength = 500;
    var wordsField = field("Words in the text box", false, words);
    wordsField.hidden = true;
    words.addEventListener("input", function () { if (chosen) { chosen.text = words.value; draw(); describe(); } });
    var comment = el("textarea", "cbm-pic__input"); comment.rows = 4; comment.maxLength = 4000; comment.value = o.text || "";
    field("Comment", false, comment);
    var shows = el("textarea", "cbm-pic__input"); shows.rows = 3; shows.maxLength = 1000;
    field("What the picture shows", true, shows, "Read out to anyone who cannot see the picture.");
    shows.addEventListener("input", function () { ownWords = true; });
    side.appendChild(el("p", "cbm-pic__warn", "Never post a picture that shows a client's name or other details."));
    var said = el("p", "cbm-pic__said"); said.setAttribute("role", "status");
    side.appendChild(said);

    var scroller = el("div", "cbm-pic__scroll"), stage = el("div", "cbm-pic__stage");
    img.alt = o.shows || "The picture to mark up"; img.className = "cbm-pic__img"; img.draggable = false;
    stage.style.maxWidth = (W > 1200 ? W / 1.5 : W) + "px";
    stage.style.minWidth = Math.min(W, 560) + "px";      // on a phone it scrolls, and can be read
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, "class": "cbm-pic__svg", role: "group", "aria-label": "The marks on the picture" });
    stage.appendChild(img); stage.appendChild(svg); scroller.appendChild(stage);
    root.appendChild(scroller); root.appendChild(side);

    // --- marks
    function sv(tag, attrs, parent) {
      var n = document.createElementNS("http://www.w3.org/2000/svg", tag);
      Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
      if (parent) parent.appendChild(n);
      return n;
    }
    function font() { return "600 " + FONT + "px Arial, Helvetica, sans-serif"; }
    function linesOf(m) {
      pen.font = font();
      var out = [], room = m.w - 2 * PAD;
      (m.text || "").split("\n").forEach(function (para) {
        var line = "";
        para.split(" ").forEach(function (word) {
          var next = line ? line + " " + word : word;
          if (pen.measureText(next).width <= room) { line = next; return; }
          if (line) out.push(line);
          // A word longer than the box is cut where the box ends.
          while (word.length > 1 && pen.measureText(word).width > room) {
            var n = word.length;
            while (n > 1 && pen.measureText(word.slice(0, n)).width > room) n--;
            out.push(word.slice(0, n)); word = word.slice(n);
          }
          line = word;
        });
        out.push(line);
      });
      return out;
    }
    function heightOf(m) { return m.kind === "text" ? linesOf(m).length * LINE + 2 * PAD : m.h; }
    function around(m) {
      if (m.kind !== "arrow") return { x: m.x, y: m.y, w: m.w, h: heightOf(m) };
      return { x: Math.min(m.x, m.x2), y: Math.min(m.y, m.y2), w: Math.abs(m.x2 - m.x), h: Math.abs(m.y2 - m.y) };
    }
    function clamp(v, low, high) { return Math.max(low, Math.min(Math.max(low, high), v)); }
    function move(m, dx, dy) {
      var a = around(m);
      dx = clamp(a.x + dx, 0, W - a.w) - a.x; dy = clamp(a.y + dy, 0, H - a.h) - a.y;
      m.x += dx; m.y += dy;
      if (m.kind === "arrow") { m.x2 += dx; m.y2 += dy; }
    }
    function stretch(m, x, y) {      // the corner, or the arrow's point, to x, y
      if (m.kind === "arrow") { m.x2 = clamp(x, 0, W); m.y2 = clamp(y, 0, H); return; }
      m.w = clamp(x - m.x, 24 * u, W - m.x);
      if (m.kind === "text") m.w = clamp(m.w, 60 * u, W - m.x); else m.h = clamp(y - m.y, 16 * u, H - m.y);
    }
    function head(m) {               // the two ends of an arrow's head
      var a = Math.atan2(m.y2 - m.y, m.x2 - m.x), n = 16 * u;
      return [0.5, -0.5].map(function (t) { return [m.x2 - n * Math.cos(a + t), m.y2 - n * Math.sin(a + t)]; });
    }
    function arrowPath(m) {
      var h = head(m);
      return "M" + m.x + " " + m.y + "L" + m.x2 + " " + m.y2 + "M" + h[0].join(" ") + "L" + m.x2 + " " + m.y2 + "L" + h[1].join(" ");
    }
    function nameOf(m) {
      var n = marks.filter(function (k) { return k.kind === m.kind; }).indexOf(m) + 1;
      return NAMES[m.kind] + " " + n + (m.kind === "text" && m.text ? ": " + m.text : "");
    }

    function draw() {
      var focused = svg.contains(document.activeElement);
      svg.textContent = "";
      marks.forEach(function (m) {
        var g = sv("g", { tabindex: "0", role: "button", "aria-label": nameOf(m), "aria-pressed": m === chosen ? "true" : "false", "class": "cbm-pic__mark" }, svg);
        g.mark = m;
        if (m.kind === "arrow") {
          [[HALO, 6], [RED, 3.5]].forEach(function (s) {
            sv("path", { d: arrowPath(m), fill: "none", stroke: s[0], "stroke-width": s[1] * u, "stroke-linecap": "round", "stroke-linejoin": "round" }, g);
          });
          sv("path", { d: "M" + m.x + " " + m.y + "L" + m.x2 + " " + m.y2, stroke: "transparent", "stroke-width": 24 * u }, g);
        } else if (m.kind === "box") {
          sv("rect", { x: m.x, y: m.y, width: m.w, height: m.h, fill: "none", stroke: HALO, "stroke-width": 6 * u }, g);
          sv("rect", { x: m.x, y: m.y, width: m.w, height: m.h, fill: "transparent", stroke: RED, "stroke-width": 3.5 * u }, g);
        } else {
          sv("rect", { x: m.x, y: m.y, width: m.w, height: heightOf(m), fill: "#fff", stroke: RED, "stroke-width": 2 * u }, g);
          linesOf(m).forEach(function (line, i) {
            sv("text", { x: m.x + PAD, y: m.y + PAD + LINE * i + FONT * 0.95, fill: INK, style: "font:" + font() + ";white-space:pre" }, g).textContent = line;
          });
        }
        if (m === chosen) {
          var a = around(m), gap = 6 * u;
          sv("rect", { x: a.x - gap, y: a.y - gap, width: a.w + 2 * gap, height: a.h + 2 * gap, "class": "cbm-pic__chosen", "stroke-width": 1.5 * u, "stroke-dasharray": 5 * u + " " + 4 * u }, g);
          var at = m.kind === "arrow" ? [m.x2, m.y2] : [m.x + m.w, m.y + a.h];
          sv("circle", { cx: at[0], cy: at[1], r: 8 * u, "class": "cbm-pic__handle", "stroke-width": 2 * u }, g);
        }
        if (focused && m === chosen) g.focus({ preventScroll: true });
      });
      wordsField.hidden = !(chosen && chosen.kind === "text");
      if (!wordsField.hidden && words.value !== chosen.text) words.value = chosen.text;
    }
    function focusMark() {
      Array.prototype.forEach.call(svg.children, function (g) { if (g.mark === chosen) g.focus(); });
    }
    function choose(m) { if (chosen !== m) { chosen = m; draw(); } }
    function arm(kind) {
      armed = kind;
      Object.keys(buttons).forEach(function (k) { buttons[k].setAttribute("aria-pressed", k === kind ? "true" : "false"); });
      svg.classList.toggle("is-armed", !!kind);
      how.textContent = kind ? "Now drag on the picture to draw the " + NAMES[kind].toLowerCase() + "."
        : "Press Box, Arrow or Text box, then drag on the picture. With the keyboard, Enter on one of them adds the mark; the arrow keys move it, Shift with an arrow key changes its size, and Delete removes it.";
    }
    function added(m) {
      chosen = m; draw(); describe();
      if (m.kind === "text") words.focus(); else focusMark();
      said.textContent = nameOf(m) + " added.";
    }
    function sized(kind, x, y) {     // a mark of the usual size at x, y
      x = clamp(x, 0, W); y = clamp(y, 0, H);
      if (kind === "arrow") return { kind: kind, x: clamp(x - 90 * u, 0, W), y: clamp(y + 60 * u, 0, H), x2: x, y2: y };
      var w = Math.min((kind === "text" ? 200 : 160) * u, W);
      var m = { kind: kind, x: clamp(x, 0, W - w), y: y, w: w, h: Math.min(60 * u, H), text: "" };
      m.y = clamp(y, 0, H - heightOf(m));
      return m;
    }
    function addInMiddle(kind) {     // of the part of the picture in sight
      var k = H / (stage.clientHeight || H), n = marks.length % 5 * 20 * u;
      function middle(from, size, whole) { return clamp((from + size / 2) * k, 0, whole) + n; }
      var m = sized(kind, middle(scroller.scrollLeft, Math.min(scroller.clientWidth, stage.clientWidth), W),
                    middle(scroller.scrollTop, scroller.clientHeight, H));
      marks.push(m); added(m);
    }
    function remove(m) {
      var name = nameOf(m), i = marks.indexOf(m);
      marks.splice(i, 1);
      chosen = marks[Math.min(i, marks.length - 1)] || null;
      draw(); describe();
      if (chosen) focusMark(); else buttons.box.focus();
      said.textContent = name + " removed.";
    }

    // --- the mouse, a finger or a pen
    function at(e) {
      var r = svg.getBoundingClientRect();
      return { x: clamp((e.clientX - r.left) / r.width * W, 0, W), y: clamp((e.clientY - r.top) / r.height * H, 0, H) };
    }
    svg.addEventListener("pointerdown", function (e) {
      if (e.button) return;
      var p = at(e), g = e.target.closest(".cbm-pic__mark");
      dlg.say("");
      if (armed) {
        var m = armed === "arrow" ? { kind: "arrow", x: p.x, y: p.y, x2: p.x, y2: p.y } : { kind: armed, x: p.x, y: p.y, w: 1, h: 1, text: "" };
        drag = { m: m, how: "new", from: p };
        marks.push(m); chosen = m; draw();
      } else if (g) {
        drag = { m: g.mark, how: e.target.classList.contains("cbm-pic__handle") ? "stretch" : "move", last: p };
        choose(g.mark); focusMark();
      } else { choose(null); return; }
      e.preventDefault();
      svg.setPointerCapture(e.pointerId);
    });
    svg.addEventListener("pointermove", function (e) {
      if (!drag) return;
      var p = at(e), m = drag.m;
      if (drag.how === "move") { move(m, p.x - drag.last.x, p.y - drag.last.y); drag.last = p; }
      else if (drag.how === "stretch" || m.kind === "arrow") stretch(m, p.x, p.y);
      else {
        m.x = Math.min(p.x, drag.from.x); m.y = Math.min(p.y, drag.from.y);
        m.w = Math.max(1, Math.abs(p.x - drag.from.x)); m.h = Math.max(1, Math.abs(p.y - drag.from.y));
      }
      draw();
    });
    function up() {
      if (!drag) return;
      var d = drag, m = d.m;
      drag = null;
      if (d.how !== "new") return;
      var a = around(m), small = 10 * u;
      if (m.kind === "arrow" ? a.w < small && a.h < small : m.w < small || (m.kind === "box" && m.h < small)) {
        marks[marks.indexOf(m)] = m = sized(m.kind, d.from.x, d.from.y);    // a click, not a drag
      } else if (m.kind === "text") { m.w = Math.max(m.w, 80 * u); move(m, 0, 0); }
      arm(""); added(m);
    }
    svg.addEventListener("pointerup", up);
    svg.addEventListener("pointercancel", up);

    // --- the keyboard
    svg.addEventListener("focusin", function (e) { var g = e.target.closest(".cbm-pic__mark"); if (g && !drag) choose(g.mark); });
    svg.addEventListener("keydown", function (e) {
      var g = e.target.closest(".cbm-pic__mark"), m = g && g.mark;
      if (!m) return;
      var step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
      if (step) {
        e.preventDefault();
        var by = 10 * u;
        if (e.shiftKey) {
          var a = around(m), x = m.kind === "arrow" ? m.x2 : m.x + m.w, y = m.kind === "arrow" ? m.y2 : m.y + a.h;
          stretch(m, x + step[0] * by, y + step[1] * by);
        } else move(m, step[0] * by, step[1] * by);
        draw();
      } else if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); remove(m); }
      else if ((e.key === "Enter" || e.key === " ") && m.kind === "text") { e.preventDefault(); words.focus(); }
    });

    // --- the words, and the flat picture
    function describe() {
      if (ownWords) return;
      var parts = [["box", "box", "boxes"], ["arrow", "arrow", "arrows"]].map(function (k) {
        var n = marks.filter(function (m) { return m.kind === k[0]; }).length;
        return n ? n + " " + k[n === 1 ? 1 : 2] : "";
      }).concat(marks.filter(function (m) { return m.kind === "text" && m.text.trim(); })
        .map(function (m) { return "the words “" + m.text.trim().replace(/\s+/g, " ") + "”"; })).filter(Boolean);
      var last = parts.pop();
      shows.value = (o.shows + (last ? ", with " + (parts.length ? parts.join(", ") + " and " : "") + last : "") + ".").slice(0, 1000);
    }
    function flat() {
      var scale = Math.min(1, 4000 / Math.max(W, H)), quality = 0.9;
      for (var i = 0; i < 12; i++) {
        var c = document.createElement("canvas"), x = c.getContext("2d");
        c.width = Math.max(1, Math.round(W * scale)); c.height = Math.max(1, Math.round(H * scale));
        x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height);
        x.scale(c.width / W, c.height / H);
        x.drawImage(img, 0, 0, W, H);
        x.lineCap = x.lineJoin = "round";
        marks.forEach(function (m) { paint(x, m); });
        var url = c.toDataURL("image/jpeg", quality);
        if (bytesOf(url) <= SHOT_MAX) return url;
        if (quality > 0.7) quality -= 0.1; else scale *= 0.8;
      }
      throw new Error("The picture is too large to post. Use a picture of a smaller part of the screen.");
    }
    function paint(x, m) {
      function line(colour, width, path) { x.strokeStyle = colour; x.lineWidth = width * u; x.stroke(path); }
      if (m.kind === "text") {
        x.fillStyle = "#fff"; x.fillRect(m.x, m.y, m.w, heightOf(m));
        x.strokeStyle = RED; x.lineWidth = 2 * u; x.strokeRect(m.x, m.y, m.w, heightOf(m));
        x.fillStyle = INK; x.font = font();
        linesOf(m).forEach(function (t, i) { x.fillText(t, m.x + PAD, m.y + PAD + LINE * i + FONT * 0.95); });
        return;
      }
      var p = new Path2D();
      if (m.kind === "box") p.rect(m.x, m.y, m.w, m.h); else p = new Path2D(arrowPath(m));
      line(HALO, 6, p); line(RED, 3.5, p);
    }

    var dlg = window.CBMDialog.open({
      title: o.title || "Mark up the picture", body: root, size: "large", opener: o.opener,
      dirty: function () { return !posted && (marks.length > 0 || (ownWords && !!shows.value.trim())); },
      onClose: function () { if (o.onClose) o.onClose(comment.value, posted); },
      actions: [{ label: "Post", main: true, run: function (d) {
        if (sending) return false;
        d.say("");
        if (o.shows && !marks.length && !comment.value.trim()) { d.say("Mark something on the picture, or write a comment, then press Post."); return false; }
        if (marks.some(function (m) { return m.kind === "text" && !m.text.trim(); })) {
          chosen = marks.filter(function (m) { return m.kind === "text" && !m.text.trim(); })[0]; draw(); words.focus();
          d.say("A text box has no words. Type them, or press Remove mark."); return false;
        }
        if (!shows.value.trim()) { d.say("Say in words what the picture shows."); shows.focus(); return false; }
        var url = flat();
        sending = true;
        return o.post({ dataUrl: url, description: shows.value.trim(), text: comment.value.trim() })
          .then(function () { posted = true; }, function (e) { sending = false; throw e; });
      } }],
    });
    dlg.el.classList.add("cbm-pic-dlg");
    arm(""); describe();
    buttons.box.focus();
    return dlg;
  }

  /* One picture, large: view({ src, title, text, opener }). */
  function view(o) {
    return ensureDialog().then(function () {
      var box = el("div", "cbm-pic__view"), img = el("img", "cbm-pic__whole");
      img.src = o.src; img.alt = o.text || "";
      box.appendChild(img);
      if (o.text) box.appendChild(el("p", "cbm-pic__help", o.text));
      return window.CBMDialog.open({ title: o.title || "Picture", body: box, size: "large", close: "Close", opener: o.opener });
    });
  }

  window.CBMPicture = { capture: capture, ofHtml: ofHtml, refusal: refusal, pasted: pasted, markUp: markUp, view: view };
})();
