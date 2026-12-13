/* Shared divider between a grid and its preview pane (Doug's ruling
 * 10-27-26: "a divider bar to resize the preview pane"). Plan:
 * prds/shared-grid-plan.md.
 *
 *   var split = CBMSplit.attach(leftEl, rightEl, {
 *     key: "lists.preview",   // remembers the width per browser
 *     initial: 420, min: 280, max: 900   // the right pane's width, px
 *   });
 *
 * The bar goes between the two panes, which must be siblings in a flex row.
 * Drag it; with focus, the arrow keys move it 24px; a double-click puts it
 * back. The bar hides itself while the right pane is hidden, and when the
 * row wraps the panes onto separate lines (a narrow window).
 *
 * The preview toggle (UI-37, opts.toggle: the element to hold the button):
 * a Hide preview / Show preview button the member controls. While the pane
 * is on it keeps its width, and the grid beside it scrolls sideways; when the
 * left side can no longer show opts.minLeft() pixels (the grid's first
 * column), the pane closes and the button reads Show preview. Nothing but the
 * member opens it again. The toggle and the pane's width are kept for each
 * kind of screen (CBMGrid.bandOf), for the member on any computer while the
 * UI standards are on, else in this browser; the pane starts on for desktop
 * and laptop, off for mobile. */
(function (root) {
  "use strict";
  var STORE = "cbm.split.";

  function load(key) {
    try { var v = parseInt(root.localStorage.getItem(STORE + key), 10); return isNaN(v) ? null : v; } catch (_) { return null; }
  }
  function save(key, v) {
    try { root.localStorage.setItem(STORE + key, String(Math.round(v))); } catch (_) { /* memory only */ }
  }

  function attach(left, right, opts) {
    opts = opts || {};
    var doc = root.document;
    var min = opts.min || 260, max = opts.max || 1000, initial = opts.initial || 420;
    var width = (opts.key && load(opts.key)) || initial;
    var toggleMode = !!opts.toggle;
    var bar = doc.createElement("div");
    bar.className = "cbm-split__bar";
    bar.setAttribute("role", "separator");
    bar.setAttribute("aria-orientation", "vertical");
    bar.setAttribute("aria-label", opts.label || "Resize the preview pane");
    bar.setAttribute("aria-valuemin", String(min));
    bar.setAttribute("aria-valuemax", String(max));
    bar.tabIndex = 0;
    bar.title = "Drag to resize. Double-click to reset.";
    right.parentNode.insertBefore(bar, right);
    left.classList.add("cbm-split__left");
    right.classList.add("cbm-split__right");

    function clamp(w) {
      if (toggleMode) return Math.max(min, Math.min(max, w));
      var room = (right.parentNode.getBoundingClientRect().width || 0) - 320;
      return Math.max(min, Math.min(max, room > min ? Math.min(w, room) : w));
    }
    function apply() {
      right.style.boxSizing = "border-box";   // the width is the pane's outer width
      right.style.flex = "0 0 " + Math.round(width) + "px";
      right.style.maxWidth = "none";
      bar.setAttribute("aria-valuenow", String(Math.round(width)));
    }
    function set(w, keep) {
      width = clamp(w);
      apply();
      if (keep !== false && opts.key) toggleMode ? remember() : save(opts.key, width);
      if (toggleMode) check();
    }
    function sync() {
      if (toggleMode) check();
      // Hidden right pane, or panes wrapped onto separate lines: no bar.
      var wrapped = right.hidden ? false : Math.abs(right.getBoundingClientRect().top - left.getBoundingClientRect().top) > 4;
      bar.hidden = right.hidden || wrapped;
    }

    bar.addEventListener("pointerdown", function (e) {
      e.preventDefault();
      var startX = e.clientX, startW = right.getBoundingClientRect().width;
      bar.classList.add("is-dragging");
      if (bar.setPointerCapture) { try { bar.setPointerCapture(e.pointerId); } catch (_) {} }
      function move(ev) { set(startW - (ev.clientX - startX), false); }
      function up() {
        bar.classList.remove("is-dragging");
        bar.removeEventListener("pointermove", move);
        bar.removeEventListener("pointerup", up);
        bar.removeEventListener("pointercancel", up);
        if (opts.key) toggleMode ? remember() : save(opts.key, width);
      }
      bar.addEventListener("pointermove", move);
      bar.addEventListener("pointerup", up);
      bar.addEventListener("pointercancel", up);
    });
    bar.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft") { e.preventDefault(); set(width + 24); }
      else if (e.key === "ArrowRight") { e.preventDefault(); set(width - 24); }
    });
    bar.addEventListener("dblclick", function () { set(initial); });

    // --- the preview toggle (UI-37) ------------------------------------------
    var on = true, band = "desktop", bands = {}, button = null, touched = false;
    function bandNow() { return root.CBMGrid && root.CBMGrid.bandOf ? root.CBMGrid.bandOf(root.CBMGrid.viewWidth()) : "desktop"; }
    function memberMemory() { return !!(doc.body && doc.body.classList.contains("cbm-ui-grids") && root.fetch && opts.key); }
    function loadBands() {
      try { return JSON.parse(root.localStorage.getItem(STORE + opts.key + ".bands") || "{}") || {}; } catch (_) { return {}; }
    }
    function remember() {
      bands[band] = { on: on, width: Math.round(width) };
      try { root.localStorage.setItem(STORE + opts.key + ".bands", JSON.stringify(bands)); } catch (_) { /* memory only */ }
      if (memberMemory()) {
        root.fetch("/api/portal/preferences/split." + encodeURIComponent(opts.key), {
          method: "PUT", credentials: "same-origin", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ value: bands }),
        }).catch(function () {});
      }
    }
    function useBand() {
      var saved = bands[band] || {};
      on = saved.on === undefined ? band !== "mobile" : !!saved.on;
      width = clamp(saved.width || initial);
    }
    function paintToggle() {
      right.hidden = !on;
      apply();
      if (button) {
        button.textContent = on ? "Hide preview" : "Show preview";
        button.setAttribute("aria-pressed", on ? "true" : "false");
      }
    }
    function roomFor() { return opts.minLeft ? opts.minLeft() : 0; }
    // The pane closes when the left side can no longer show its first column.
    function check() {
      // A new kind of screen brings its own toggle and width, on or off.
      var b = bandNow();
      if (b !== band) { band = b; useBand(); paintToggle(); }
      if (!on) return;
      if (left.clientWidth && left.clientWidth < roomFor()) {
        on = false;
        paintToggle();
        remember();
      }
    }
    if (toggleMode) {
      bands = loadBands();
      band = bandNow();
      useBand();
      button = doc.createElement("button");
      button.type = "button";
      button.className = opts.toggleClass || "cbm-action--second";
      button.addEventListener("click", function () {
        touched = true;
        on = !on;
        paintToggle();
        // Turned on in a window too narrow for it: say why, and stay off.
        if (on && left.clientWidth && left.clientWidth < roomFor()) {
          on = false;
          paintToggle();
          var text = "The window is too narrow to show the preview beside the list. Widen the window, then press Show preview.";
          if (root.CBMDialog) root.CBMDialog.message({ title: "Preview", text: text });
          else { button.textContent = "Window too narrow"; setTimeout(paintToggle, 2500); }
          return;
        }
        remember();
      });
      opts.toggle.appendChild(button);
      paintToggle();
      if (memberMemory()) {
        root.fetch("/api/portal/preferences/split." + encodeURIComponent(opts.key), {
          headers: { Accept: "application/json" }, credentials: "same-origin",
        }).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) {
          if (!d || !d.value || touched) return;
          bands = d.value;
          useBand();
          paintToggle();
          check();
        }).catch(function () {});
      }
    }

    if (root.MutationObserver) new root.MutationObserver(sync).observe(right, { attributes: true, attributeFilter: ["hidden"] });
    root.addEventListener("resize", sync);
    // A change of text size (UI-2) resizes the page without a window resize.
    if (toggleMode && root.ResizeObserver) new root.ResizeObserver(function () { sync(); }).observe(right.parentNode);
    apply();
    sync();

    return { sync: sync, width: function () { return width; }, set: set, bar: bar,
             on: function () { return on; } };
  }

  root.CBMSplit = { attach: attach };
})(typeof window !== "undefined" ? window : globalThis);
