/* Shared grid behaviour — resizable columns, alternating rows and
 * multi-column sorting for every grid (Doug's ruling 10-27-26: "All grids
 * must have resizable columns, alternating colored rows, multi-column
 * sorting"). Plan: prds/shared-grid-plan.md.
 *
 * A screen keeps drawing its own <table>; this adds the behaviour on top:
 *
 *   var grid = CBMGrid.enhance(tableEl, {
 *     key: "lists.index",            // remembers widths and sort per browser
 *     sort: [{ col: "name", dir: "asc" }],   // the starting sort (optional)
 *     onSort: function (keys) { ... },       // sorting done by the screen or
 *                                            // the server; omit it and the
 *                                            // grid sorts its own rows
 *     serverSort: true,              // the server sorts the rows: onSort is
 *                                    // also called when the member's
 *                                    // remembered sort arrives and differs
 *   });
 *   grid.refresh();   // after the screen redraws its rows or headings
 *
 * Columns are named by data-col on each <th> (else their position). A <th>
 * with data-sortable="false" never sorts — a server-paged grid marks the
 * columns its server cannot sort, and says why in the title. A <td> may
 * carry data-sort="<value>" when its text is not what it should sort by.
 *
 * Sorting: a click sorts by that column alone, a second click reverses it;
 * Shift-click adds the column as the next key (or reverses it if it is one
 * already). The heading shows ▲1 / ▼2; the status line below the grid says
 * the order in words, with Clear sort and Reset columns.
 *
 * Widths: a handle on each heading's right edge drags the width; a
 * double-click fits the column to its widest cell; arrow keys move it when
 * the handle has focus. Visual only — it never disables anything.
 *
 * Fitting the window (UI-37, opts.fit, while UI_GRIDS is on): the table sits
 * in its own sideways-scrolling box; each heading's data-kind (code, name —
 * the default —, date, long, actions) sets its minimum and its opening-fit
 * maximum; every cell but the buttons is held to two lines, with its full
 * text as a tooltip when cut; the first column and the actions column are
 * pinned; widths are kept separately for each kind of screen (mobile,
 * laptop, desktop: bandOf), and opts.widths gives a column a fixed starting
 * width.
 *
 * The toolbar (opts.toolbar; UI-31, prds/grid-standard-plan.md): a grid that
 * declares one gets the one toolbar and filter panel of /shared/gridbar.js
 * as grid.bar, draws no status line below itself (Clear sort and Reset
 * columns are in the toolbar's Options), and remembers the member's sort,
 * widths and filters on the server whatever the UI_GRIDS switch says. A
 * grid without opts.toolbar is unchanged.
 *
 * A host that already has its own menu (a home page panel's Options, UI-38)
 * asks for toolbar: { hosted: true }: no toolbar row and no drop-down are
 * drawn, on a page with or without gridbar.js, and no status line; the
 * host puts grid.choices() (Clear sort, Reset columns; each { label, run })
 * in its own menu and says the count itself. The memory is the toolbar's. */
(function (root) {
  "use strict";
  var STORE = "cbm.grid.";

  // --- pure helpers (no DOM; tested under node) ---------------------------------

  var DATE_RE = /^\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}(:\d{2})?)?/;
  // A date as the pages print it: "Oct 27, 2026" or "Oct 27, 2026, 6:14 PM".
  var SHOWN_DATE_RE = /^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}, \d{4}/;
  var NUM_RE = /^[-+]?[$€£]?\s*[\d,]*\.?\d+\s*%?$/;

  /* What a cell's value sorts as: an empty value last whichever way, a
   * number as a number, a date as a date, anything else as text. */
  function sortValue(v) {
    if (v == null) return { kind: 0, v: "" };
    if (typeof v === "number") return isNaN(v) ? { kind: 0, v: "" } : { kind: 2, v: v };
    var s = String(v).trim();
    if (!s || s === "—" || s === "-") return { kind: 0, v: "" };
    if (NUM_RE.test(s)) {
      var n = parseFloat(s.replace(/[^\d.\-+]/g, ""));
      if (!isNaN(n)) return { kind: 2, v: n };
    }
    if (DATE_RE.test(s)) {
      var t = Date.parse(s.length === 19 ? s.replace(" ", "T") + "Z" : s);
      if (!isNaN(t)) return { kind: 3, v: t };
    }
    if (SHOWN_DATE_RE.test(s)) {
      var shown = Date.parse(s.replace(/,(?=\s*\d{1,2}:)/, ""));
      if (!isNaN(shown)) return { kind: 3, v: shown };
    }
    return { kind: 1, v: s.toLowerCase() };
  }

  function compareValues(a, b) {
    var x = sortValue(a), y = sortValue(b);
    if (x.kind === 0 || y.kind === 0) return x.kind === y.kind ? 0 : (x.kind === 0 ? 1 : -1);
    if (x.kind !== y.kind) return x.kind - y.kind;
    if (x.kind === 1) return x.v.localeCompare(y.v, undefined, { numeric: true });
    return x.v < y.v ? -1 : x.v > y.v ? 1 : 0;
  }

  /* Sort items by the keys, using get(item, col) for each value. Stable; an
   * empty value stays last in both directions. */
  function sortBy(items, keys, get) {
    var indexed = items.map(function (it, i) { return { it: it, i: i }; });
    indexed.sort(function (a, b) {
      for (var k = 0; k < keys.length; k++) {
        var va = get(a.it, keys[k].col), vb = get(b.it, keys[k].col);
        var ea = sortValue(va).kind === 0, eb = sortValue(vb).kind === 0;
        if (ea !== eb) return ea ? 1 : -1;
        var c = compareValues(va, vb);
        if (c) return keys[k].dir === "desc" ? -c : c;
      }
      return a.i - b.i;
    });
    return indexed.map(function (x) { return x.it; });
  }

  /* The keys after a click on col; shift adds or reverses a further key. */
  function nextSort(keys, col, shift) {
    keys = (keys || []).map(function (k) { return { col: k.col, dir: k.dir }; });
    var at = -1;
    for (var i = 0; i < keys.length; i++) if (keys[i].col === col) at = i;
    if (shift) {
      if (at >= 0) keys[at].dir = keys[at].dir === "asc" ? "desc" : "asc";
      else keys.push({ col: col, dir: "asc" });
      return keys;
    }
    if (keys.length === 1 && at === 0) return [{ col: col, dir: keys[0].dir === "asc" ? "desc" : "asc" }];
    return [{ col: col, dir: "asc" }];
  }

  /* The sort in words, for the status line: "Name ▲, then Members ▼". */
  function describeSort(keys, labels) {
    return keys.map(function (k, i) {
      return (i ? "then " : "") + (labels[k.col] || k.col) + (k.dir === "asc" ? " ▲" : " ▼");
    }).join(", ");
  }

  /* The keys as one query value for a server: "name:asc,type:desc". */
  function sortParam(keys) {
    return keys.map(function (k) { return k.col + ":" + k.dir; }).join(",");
  }

  // --- UI-37: kinds of column and kinds of screen (pure; tested under node) ---

  /* Minimum and opening-fit maximum, in characters at the current text size. */
  var KINDS = {
    code: { min: 6, max: 12 }, name: { min: 12, max: 30 }, date: { min: 12, max: 12 },
    long: { min: 25, max: 0 }, actions: null, pick: null,
  };
  /* The kind of screen, from the window's width in CSS pixels at the current
   * text size (Doug, 12-12-26): under 700 mobile, to 1,600 laptop, else desktop. */
  function bandOf(width) {
    return width < 700 ? "mobile" : (width <= 1600 ? "laptop" : "desktop");
  }
  /* The columns' widths for a box of `box` pixels. cols: [{col, kind, natural,
   * saved, fixed}] in pixels, ch the width of one character. A width the
   * member set (saved) or the page fixed comes first, never below the kind's
   * minimum; otherwise the content's width held between minimum and maximum,
   * and a long-text column its minimum. A grid always fills its box (Doug,
   * 12-12-26): room left over goes to the long-text columns, sized or not,
   * else to every column but the buttons, in proportion to its width. */
  function planWidths(cols, box, ch) {
    var out = {}, sum = 0, grow = [];
    cols.forEach(function (c) {
      var k = KINDS.hasOwnProperty(c.kind) ? KINDS[c.kind] : KINDS.name, w;
      if (!k) w = c.saved || c.fixed || c.natural || 48;
      else {
        var min = k.min * ch, max = k.max ? k.max * ch : 0;
        if (c.saved) w = Math.max(min, c.saved);
        else if (c.fixed) w = c.fixed;
        else if (c.kind === "long") { w = min; grow.push(c.col); }
        else w = Math.max(min, Math.min(max, c.natural || min));
      }
      out[c.col] = Math.round(w);
      sum += out[c.col];
      if (c.kind === "long" && (c.saved || c.fixed)) grow.push(c.col);
    });
    var extra = box - sum;
    if (extra > 0) {
      if (grow.length) {
        var each = Math.floor(extra / grow.length);
        grow.forEach(function (col) { out[col] += each; });
        sum += each * grow.length;
      } else {
        var share = cols.filter(function (c) { return KINDS[c.kind] !== null; });
        var base = share.reduce(function (t, c) { return t + out[c.col]; }, 0);
        share.forEach(function (c) {
          var add = base ? Math.floor(extra * out[c.col] / base) : 0;
          out[c.col] += add;
          sum += add;
        });
      }
    }
    return { widths: out, total: sum };
  }
  /* The window's width in CSS pixels at the member's text size (UI-2 zooms
   * the whole page). */
  function viewWidth() {
    var z = 1;
    try { z = parseFloat(root.getComputedStyle(root.document.documentElement).zoom) || 1; } catch (_) { z = 1; }
    return (root.innerWidth || 1200) / z;
  }

  function load(key) {
    if (!key) return {};
    try { return JSON.parse(root.localStorage.getItem(STORE + key) || "{}") || {}; } catch (_) { return {}; }
  }
  function save(key, data) {
    if (!key) return;
    try { root.localStorage.setItem(STORE + key, JSON.stringify(data)); } catch (_) { /* memory only */ }
  }

  // --- the DOM part --------------------------------------------------------------

  var cssDone = false;
  function injectCss() {
    // The shared stylesheet is grid.css; this is the minimum that keeps a page
    // which forgot it usable (handles placed, cursor, the indicator).
    if (cssDone || !root.document) return;
    cssDone = true;
    var tag = root.document.createElement("style");
    tag.setAttribute("data-cbm-grid", "1");
    tag.textContent = ".cbm-grid th{position:relative}.cbm-grid__handle{position:absolute;top:0;right:0;width:12px;height:100%;cursor:col-resize;z-index:2}";
    (root.document.head || root.document.documentElement).appendChild(tag);
  }

  function enhance(table, opts) {
    opts = opts || {};
    injectCss();
    var doc = root.document;
    var stored = load(opts.key);
    var state = {
      keys: stored.sort || opts.sort || [],
      widths: stored.widths || {},
    };
    table.classList.add("cbm-grid");
    // The one toolbar (opts.toolbar): opt-in per grid. Its memory does not
    // wait for the UI_GRIDS switch.
    var hosted = !!(opts.toolbar && opts.toolbar.hosted);
    var barOn = !!opts.toolbar && !hosted && !!root.CBMGridBar;
    var memoryOn = function () { return barOn || hosted || uiGrids(); };
    var bar = null;

    // UI-37: fitting the window, for a grid that asks (opts.fit) while the UI
    // standards are on. Widths are kept per kind of screen; a set saved before
    // there were kinds is read as the desktop's.
    var fitOn = !!opts.fit && uiGrids();
    var scroller = null, natural = {};
    if (fitOn) {
      state.bands = stored.bands || (Object.keys(state.widths).length ? { desktop: state.widths } : {});
      state.band = bandOf(viewWidth());
      state.widths = copyOf(state.bands[state.band]);
      scroller = doc.createElement("div");
      scroller.className = "cbm-grid__scroll";
      table.parentNode.insertBefore(scroller, table);
      scroller.appendChild(table);
      table.classList.add("cbm-grid--fit");
    }

    var status = doc.createElement("div");
    status.className = "cbm-grid__status";
    var statusText = doc.createElement("span");
    var clearBtn = doc.createElement("button"); clearBtn.type = "button"; clearBtn.className = "cbm-grid__link"; clearBtn.textContent = "Clear sort";
    var resetBtn = doc.createElement("button"); resetBtn.type = "button"; resetBtn.className = "cbm-grid__link"; resetBtn.textContent = "Reset columns";
    var countText = doc.createElement("span"); countText.className = "cbm-grid__count"; countText.hidden = true;
    var selText = doc.createElement("span"); selText.className = "cbm-grid__selcount"; selText.hidden = true;
    var selClear = doc.createElement("button"); selClear.type = "button"; selClear.className = "cbm-grid__link"; selClear.textContent = "Clear selection"; selClear.hidden = true;
    var extra = null;
    status.appendChild(countText); status.appendChild(selText); status.appendChild(selClear);
    status.appendChild(statusText); status.appendChild(clearBtn); status.appendChild(resetBtn);
    var host = opts.statusAfter || (table.parentElement && /overflow|tablebox|gridbox/.test(table.parentElement.className) ? table.parentElement : table);
    if (scroller && (host === table || host === scroller)) host = scroller;
    // Nothing sits below a grid that has the toolbar (GS1): its status line
    // is built, for the code that paints it, and never placed.
    if (!barOn && !hosted) host.insertAdjacentElement("afterend", status);

    function heads() { return Array.prototype.slice.call(table.querySelectorAll("thead th")); }
    function colOf(th, i) { return th.getAttribute("data-col") || String(i); }
    // A heading with no words (a tick box or an actions column) never sorts.
    function sortable(th) {
      if (th.getAttribute("data-sortable") === "false" || th.classList.contains("cbm-grid__nosort")) return false;
      return !!(th.getAttribute("data-label") || th.textContent.replace(/[▲▼]\d*/g, "").trim());
    }
    // opts.labels names a sort key that has no column of its own (a grid's
    // default order), so the status line never shows a field name.
    function labels() {
      var out = {};
      Object.keys(opts.labels || {}).forEach(function (k) { out[k] = opts.labels[k]; });
      heads().forEach(function (th, i) { out[colOf(th, i)] = (th.getAttribute("data-label") || th.textContent).replace(/[▲▼]\d*/g, "").trim(); });
      return out;
    }

    function persist() {
      if (fitOn) state.bands[state.band] = copyOf(state.widths);
      var bands = fitOn ? state.bands : undefined;
      save(opts.key, { sort: state.keys, widths: state.widths, bands: bands });
      if (memoryOn()) saveForMember(opts.key, { sort: state.keys, widths: state.widths, filters: state.filters || null, bands: bands });
    }

    function paintStatus() {
      var hasWidths = Object.keys(state.widths).length > 0;
      statusText.textContent = state.keys.length ? "Sorted by " + describeSort(state.keys, labels()) + "." : "";
      clearBtn.hidden = !state.keys.length || !!opts.fixedSort;
      resetBtn.hidden = !hasWidths;
      // UI-31: the count names the whole list, and how much a search or a
      // filter hides ("12 of 184 mentors").
      var counted = uiGrids() ? countRows(table, opts) : "";
      countText.textContent = counted;
      countText.hidden = !counted;
      var sel = extra && extra.selectedCount ? extra.selectedCount() : 0;
      selText.hidden = !sel;
      selClear.hidden = !sel;
      if (sel) selText.textContent = sel + " selected";
      status.hidden = !state.keys.length && !hasWidths && !counted && !sel;
      if (bar) bar.selection(sel, function () { extra.clearSelection(); });
    }

    function paintHeads() {
      heads().forEach(function (th, i) {
        var col = colOf(th, i);
        var old = th.querySelector(".cbm-grid__ind"); if (old) old.remove();
        th.removeAttribute("aria-sort");
        var at = -1;
        for (var k = 0; k < state.keys.length; k++) if (state.keys[k].col === col) at = k;
        if (sortable(th)) {
          th.classList.add("cbm-grid__sortable");
          if (!th.hasAttribute("tabindex")) th.tabIndex = 0;
        }
        if (at >= 0) {
          var ind = doc.createElement("span");
          ind.className = "cbm-grid__ind";
          ind.textContent = (state.keys[at].dir === "asc" ? "▲" : "▼") + (state.keys.length > 1 ? String(at + 1) : "");
          th.appendChild(ind);
          if (at === 0) th.setAttribute("aria-sort", state.keys[0].dir === "asc" ? "ascending" : "descending");
        }
      });
    }

    // The order the page drew its rows in, so a grid with no starting sort
    // returns to it on Clear sort (#133): each row is stamped with its place
    // the first time the grid sees it. When every row is new the page has
    // redrawn, and the stamps start again; a row added to rows already seen
    // goes after them, in the order the page put it.
    var drawnAt = 0;
    function stampRows(rows) {
      var fresh = rows.filter(function (tr) { return typeof tr._cbmDrawn !== "number"; });
      if (!fresh.length) return;
      if (fresh.length === rows.length) drawnAt = 0;
      fresh.forEach(function (tr) { tr._cbmDrawn = drawnAt++; });
    }

    function sortRows() {
      if (opts.onSort) return;
      var tb = table.tBodies[0];
      if (!tb) return;
      var all = Array.prototype.slice.call(tb.rows);
      stampRows(all);
      // Rows level on every key keep the drawn order, so a sort gives the
      // same result whatever order came before it.
      var drawn = all.slice().sort(function (a, b) { return a._cbmDrawn - b._cbmDrawn; });
      if (!state.keys.length) {
        for (var j = 0; j < drawn.length; j++) if (drawn[j] !== all[j]) { drawn.forEach(function (tr) { tb.appendChild(tr); }); break; }
        return;
      }
      all = drawn;
      var index = {};
      heads().forEach(function (th, i) { index[colOf(th, i)] = i; });
      var sorted = sortBy(all, state.keys, function (tr, col) {
        var td = tr.cells[index[col]];
        if (!td) return "";
        return td.hasAttribute("data-sort") ? td.getAttribute("data-sort") : td.textContent;
      });
      sorted.forEach(function (tr) { tb.appendChild(tr); });
    }

    function applySort(keys, quiet) {
      state.keys = keys;
      persist();
      paintHeads();
      paintStatus();
      if (opts.onSort) { if (!quiet) opts.onSort(state.keys.slice()); }
      else sortRows();
    }

    // --- widths ---------------------------------------------------------------

    // Fixed layout with every column but the last at its own width; the last
    // column takes whatever room is left, so the grid still fills its box and
    // the browser never spreads spare width over the columns someone sized.
    function lastIndex() { return heads().length - 1; }
    function layout() {
      if (fitOn) { fitLayout(); return; }
      var hs = heads(), sum = 0;
      // A page that draws its heading row later has none yet; the widths are
      // applied by refresh() once it has (v0.473.1).
      if (!hs.length) return;
      hs.forEach(function (th, i) {
        var col = colOf(th, i);
        th.style.boxSizing = "border-box";   // widths are measured and set as the outer width
        if (i === hs.length - 1) { th.style.width = state.widths[col] ? state.widths[col] + "px" : ""; sum += state.widths[col] || 120; return; }
        th.style.width = Math.round(state.widths[col]) + "px";
        sum += state.widths[col];
      });
      table.style.tableLayout = "fixed";
      // A last column someone sized keeps that width, so its own edge moves
      // too; otherwise the last column fills the room that is left.
      var lastSized = !!state.widths[colOf(hs[hs.length - 1], hs.length - 1)];
      table.style.width = lastSized ? Math.round(sum) + "px" : "100%";
      table.style.minWidth = Math.round(sum) + "px";
    }

    function freeze() {
      // The first resize records every column at its current width, so moving
      // one edge never reflows the others.
      if (fitOn || table.style.tableLayout === "fixed") return;
      heads().forEach(function (th, i) {
        var col = colOf(th, i);
        if (!state.widths[col] && i !== lastIndex()) state.widths[col] = Math.round(th.getBoundingClientRect().width);
      });
      layout();
    }

    function setWidth(th, col, w) {
      w = Math.max(48, Math.round(w));
      if (fitOn) {
        var k = KINDS[kindOf(th)];
        if (k) w = Math.max(Math.round(k.min * charWidth()), w);
      }
      freeze();
      state.widths[col] = w;
      layout();
    }

    function fit(th, col) {
      // Measure the widest cell with the column released for a moment.
      var i = heads().indexOf(th);
      var cells = [th].concat(Array.prototype.slice.call(table.querySelectorAll("tbody tr")).map(function (tr) { return tr.cells[i]; }).filter(Boolean));
      var widest = 0;
      cells.forEach(function (c) {
        var probe = doc.createElement("span");
        probe.style.cssText = "position:absolute;visibility:hidden;white-space:nowrap;font:inherit;";
        probe.textContent = c.textContent;
        c.appendChild(probe);
        var cs = root.getComputedStyle(c);
        widest = Math.max(widest, probe.getBoundingClientRect().width + parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight) + 18);
        probe.remove();
      });
      setWidth(th, col, Math.min(widest, 900));
      persist(); paintStatus();
    }

    // --- UI-37: fitting the window ------------------------------------------

    function kindOf(th) {
      if (th.classList.contains("cbm-grid__pick")) return "pick";
      var k = th.getAttribute("data-kind") || "name";
      return KINDS.hasOwnProperty(k) ? k : "name";
    }
    var chCache = 0;
    function charWidth() {
      if (chCache) return chCache;
      var probe = doc.createElement("span");
      probe.style.cssText = "position:absolute;visibility:hidden;white-space:nowrap;";
      probe.textContent = "0000000000";
      (table.tBodies[0] || table).appendChild(probe);
      chCache = (probe.offsetWidth / 10) || 8;
      probe.remove();
      return chCache;
    }
    // The widest value of a column among the first 200 rows, in pixels; the
    // buttons column by the width of its buttons. Only ever grows, so the
    // columns do not jump as a filter hides and shows rows.
    function measureCol(i, col, kind) {
      var hs = heads(), th = hs[i];
      var rows = Array.prototype.slice.call(table.querySelectorAll("tbody tr")).slice(0, 200);
      var widest = 0;
      if (kind === "actions") {
        rows.forEach(function (tr) {
          var td = tr.cells[i]; if (!td) return;
          var w = 0;
          Array.prototype.forEach.call(td.children, function (c) { w += c.offsetWidth + 8; });
          var cs = root.getComputedStyle(td);
          widest = Math.max(widest, w + parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight));
        });
      } else {
        [th].concat(rows.map(function (tr) { return tr.cells[i]; })).forEach(function (c) {
          if (!c) return;
          var probe = doc.createElement("span");
          probe.style.cssText = "position:absolute;visibility:hidden;white-space:nowrap;font:inherit;";
          probe.textContent = (c === th ? th.textContent.replace(/[▲▼]\d*/g, "") : c.textContent).trim();
          c.appendChild(probe);
          var cs = root.getComputedStyle(c);
          widest = Math.max(widest, probe.offsetWidth + parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight) + (c === th ? 30 : 4));
          probe.remove();
        });
      }
      natural[col] = Math.max(natural[col] || 0, Math.ceil(widest));
      return natural[col];
    }
    function fitLayout() {
      if (!fitOn) return;
      var hs = heads();
      var box = scroller.clientWidth;
      if (!hs.length || !box) return;
      var ch = charWidth();
      var cols = hs.map(function (th, i) {
        var col = colOf(th, i), kind = kindOf(th);
        return { col: col, kind: kind, natural: kind === "long" ? 0 : measureCol(i, col, kind),
                 saved: state.widths[col] || null, fixed: (opts.widths && opts.widths[col]) || null };
      });
      // Two pixels spare, so borders and rounding never make a scroll bar
      // appear for a grid that fits.
      var plan = planWidths(cols, box - 2, ch);
      hs.forEach(function (th, i) {
        th.style.boxSizing = "border-box";
        th.style.width = plan.widths[cols[i].col] + "px";
      });
      table.style.tableLayout = "fixed";
      table.style.width = plan.total + "px";
      table.style.minWidth = plan.total + "px";
      pinAndClip();
    }
    // The first column (after any tick-box column) pinned left, the actions
    // column pinned right; every other cell held to two lines (UI-37), with
    // its full text as a tooltip when it is cut.
    function pinAndClip() {
      var hs = heads(), first = -1, last = -1, offset = 0;
      hs.forEach(function (th, i) {
        var k = kindOf(th);
        if (k === "pick" && first < 0) { offset += th.offsetWidth; return; }
        if (first < 0) first = i;
        if (k === "actions") last = i;
      });
      var rows = [table.tHead ? table.tHead.rows[0] : null].concat(Array.prototype.slice.call(table.tBodies[0] ? table.tBodies[0].rows : []));
      rows.forEach(function (tr) {
        if (!tr) return;
        Array.prototype.forEach.call(tr.cells, function (c, i) {
          c.classList.toggle("cbm-grid__pinl", i === first);
          c.classList.toggle("cbm-grid__pinr", i === last && last !== first);
          c.style.left = i === first ? offset + "px" : "";
          if (c.tagName !== "TD" || !hs[i]) return;
          var k = kindOf(hs[i]);
          if (k === "actions" || k === "pick" || c.querySelector("input, select, textarea, button")) return;
          var clip = c.firstElementChild && c.firstElementChild.classList.contains("cbm-grid__clip") && c.childNodes.length === 1
            ? c.firstElementChild : null;
          if (!clip) {
            clip = doc.createElement("div");
            clip.className = "cbm-grid__clip";
            while (c.firstChild) clip.appendChild(c.firstChild);
            c.appendChild(clip);
          }
          // The full text of a cut cell, shown by the grid's own tooltip.
          if (clip.scrollHeight > clip.clientHeight + 1) clip.setAttribute("data-cbm-full", clip.textContent.replace(/\s+/g, " ").trim());
          else clip.removeAttribute("data-cbm-full");
        });
      });
    }
    // A change of window: a new kind of screen swaps in its own widths;
    // within a kind, the columns nobody sized are fitted again.
    function onResize() {
      if (!fitOn) return;
      var band = bandOf(viewWidth());
      if (band !== state.band) {
        state.bands[state.band] = copyOf(state.widths);
        state.band = band;
        state.widths = copyOf(state.bands[band]);
        paintStatus();
      }
      fitLayout();
    }
    if (fitOn) tipFor(table);
    if (fitOn) {
      var resizeTimer = null;
      var later = function () { clearTimeout(resizeTimer); resizeTimer = setTimeout(onResize, 120); };
      if (root.ResizeObserver) new root.ResizeObserver(later).observe(scroller);
      root.addEventListener("resize", later);
    }

    function addHandles() {
      heads().forEach(function (th, i) {
        if (th.querySelector(".cbm-grid__handle")) return;
        var col = colOf(th, i);
        var h = doc.createElement("span");
        h.className = "cbm-grid__handle";
        h.setAttribute("role", "separator");
        h.setAttribute("aria-orientation", "vertical");
        h.setAttribute("aria-label", "Resize the " + (th.textContent.trim() || "column") + " column");
        h.tabIndex = 0;
        h.addEventListener("click", function (e) { e.stopPropagation(); });
        h.addEventListener("dblclick", function (e) { e.stopPropagation(); e.preventDefault(); fit(th, col); });
        h.addEventListener("keydown", function (e) {
          if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
          e.preventDefault(); e.stopPropagation();
          setWidth(th, col, th.getBoundingClientRect().width + (e.key === "ArrowRight" ? 16 : -16));
          persist(); paintStatus();
        });
        h.addEventListener("pointerdown", function (e) {
          e.preventDefault(); e.stopPropagation();
          var startX = e.clientX, startW = th.getBoundingClientRect().width;
          h.classList.add("is-dragging");
          doc.documentElement.classList.add("cbm-grid-resizing");
          if (h.setPointerCapture) { try { h.setPointerCapture(e.pointerId); } catch (_) {} }
          function move(ev) { setWidth(th, col, startW + (ev.clientX - startX)); }
          function up() {
            h.classList.remove("is-dragging");
            doc.documentElement.classList.remove("cbm-grid-resizing");
            h.removeEventListener("pointermove", move);
            h.removeEventListener("pointerup", up);
            h.removeEventListener("pointercancel", up);
            persist(); paintStatus();
          }
          h.addEventListener("pointermove", move);
          h.addEventListener("pointerup", up);
          h.addEventListener("pointercancel", up);
        });
        th.appendChild(h);
      });
    }

    function applyStoredWidths() {
      if (fitOn) { fitLayout(); return; }
      var cols = Object.keys(state.widths);
      table.style.tableLayout = ""; table.style.width = ""; table.style.minWidth = "";
      heads().forEach(function (th) { th.style.width = ""; });
      if (!cols.length) return;
      // Columns nobody sized keep the width the browser gives them now.
      freeze();
    }

    // --- headings: click and keyboard ---------------------------------------

    function onHeadClick(e) {
      var th = e.target.closest && e.target.closest("thead th");
      if (!th || !table.contains(th) || !sortable(th)) return;
      if (e.target.closest(".cbm-grid__handle")) return;
      var i = heads().indexOf(th);
      applySort(nextSort(state.keys, colOf(th, i), e.shiftKey));
    }
    table.addEventListener("click", onHeadClick);
    table.addEventListener("keydown", function (e) {
      if (e.key !== "Enter" && e.key !== " ") return;
      var th = e.target.closest && e.target.closest("thead th");
      if (!th || e.target !== th) return;
      e.preventDefault();
      onHeadClick({ target: th, shiftKey: e.shiftKey });
    });
    clearBtn.addEventListener("click", function () { api.clearSort(); });
    resetBtn.addEventListener("click", function () { api.resetColumns(); });

    function refresh() {
      if (extra) extra.refresh();
      addHandles();
      // A page that rebuilt its heading row lost the widths set on it.
      var first = heads()[0];
      if (Object.keys(state.widths).length && first && !first.style.width) applyStoredWidths();
      paintHeads();
      paintStatus();
      sortRows();
      if (fitOn) fitLayout();
    }

    var api;
    extra = extend(table, opts, {
      paintStatus: function () { paintStatus(); },
      persist: function () { persist(); },
      state: state,
      host: host,
      api: function () { return api; },
    });
    selClear.addEventListener("click", function () { extra.clearSelection(); });

    addHandles();
    applyStoredWidths();
    paintHeads();
    paintStatus();
    sortRows();
    if (fitOn) fitLayout();

    // UI-31: the member's own widths, sort and filters, on any computer.
    if (memoryOn() && opts.key) {
      loadForMember(opts.key).then(function (v) {
        if (!v) { if (bar) bar._remembered(null); return; }
        if (fitOn) {
          state.bands = v.bands || (v.widths && Object.keys(v.widths).length ? { desktop: v.widths } : state.bands);
          state.widths = copyOf(state.bands[state.band]);
        } else if (v.widths) state.widths = v.widths;
        if (v.filters) state.filters = v.filters;
        applyStoredWidths();
        // A grid whose rows the server sorts (opts.serverSort) is told when the
        // member's remembered sort differs from the one its rows were loaded
        // in, so the heading and the rows never disagree.
        if (v.sort && !opts.fixedSort) applySort(v.sort, !(opts.serverSort && sortParam(v.sort) !== sortParam(state.keys)));
        else { paintHeads(); paintStatus(); }
        if (bar) bar._remembered(v.filters || null);
        else if (v.filters && opts.onFilters) opts.onFilters(v.filters);
      });
    }

    api = {
      refresh: refresh,
      selected: function () { return extra.selected(); },
      clearSelection: function () { extra.clearSelection(); },
      runOnSelected: function (action) { return extra.runOnSelected(action); },
      filters: function () { return state.filters || null; },
      saveFilters: function (f) { state.filters = f || null; persist(); },
      keys: function () { return state.keys.slice(); },
      setSort: function (keys, quiet) { applySort(keys || [], quiet); },
      sortParam: function () { return sortParam(state.keys); },
      band: function () { return state.band || bandOf(viewWidth()); },
      fit: function () { fitLayout(); },
      // For the toolbar's Options (GS7): Clear sort and Reset columns.
      hasSort: function () { return sortParam(state.keys) !== sortParam(opts.sort || []); },
      clearSort: function () { applySort(opts.sort ? opts.sort.slice() : []); },
      hasWidths: function () { return Object.keys(state.widths).length > 0; },
      resetColumns: function () { state.widths = {}; persist(); applyStoredWidths(); paintStatus(); },
      // The grid's own choices, for a host's own menu (toolbar.hosted). Each
      // acts silently when there is nothing to change (GS11).
      choices: function () {
        return [
          { label: "Clear sort", run: function () { if (!opts.fixedSort && api.hasSort()) api.clearSort(); } },
          { label: "Reset columns", run: function () { if (api.hasWidths()) api.resetColumns(); } },
        ];
      },
      bar: null,
      status: status
    };
    if (barOn) {
      bar = api.bar = root.CBMGridBar.attach(table, opts, api);
      if (!opts.key) bar._remembered(null);
    }
    return api;
  }

  // --- The UI standards (UI_GRIDS; UI-22, UI-23, UI-31, UI-34) ------------------

  // --- UI-37: the grid's own tooltip for a cut cell (Doug, 12-12-26: the
  // browser's own was small and in its own colours). Larger text, dark on
  // white with a navy border, after half a second; one box for the page.
  var tipBox = null, tipTimer = null;
  function hideTip() { clearTimeout(tipTimer); if (tipBox) tipBox.hidden = true; }
  function showTip(el) {
    var doc = root.document, text = el.getAttribute("data-cbm-full");
    if (!text) return;
    if (!tipBox) {
      tipBox = doc.createElement("div");
      tipBox.className = "cbm-grid__tip";
      tipBox.setAttribute("role", "tooltip");
      tipBox.hidden = true;
      doc.body.appendChild(tipBox);
    }
    tipBox.textContent = text;
    tipBox.hidden = false;
    var z = 1;
    try { z = parseFloat(root.getComputedStyle(doc.documentElement).zoom) || 1; } catch (_) { z = 1; }
    var r = el.getBoundingClientRect(), vw = root.innerWidth / z, vh = root.innerHeight / z;
    var left = Math.min(r.left / z, vw - tipBox.offsetWidth - 8);
    var top = r.bottom / z + 6;
    if (top + tipBox.offsetHeight > vh - 8) top = Math.max(8, r.top / z - tipBox.offsetHeight - 6);
    tipBox.style.left = Math.max(8, left) + "px";
    tipBox.style.top = top + "px";
  }
  function tipFor(table) {
    table.addEventListener("mouseover", function (e) {
      var el = e.target.closest && e.target.closest(".cbm-grid__clip[data-cbm-full]");
      if (!el) return;
      clearTimeout(tipTimer);
      tipTimer = setTimeout(function () { showTip(el); }, 500);
    });
    table.addEventListener("mouseout", function (e) {
      var el = e.target.closest && e.target.closest(".cbm-grid__clip[data-cbm-full]");
      if (el && !(e.relatedTarget && el.contains(e.relatedTarget))) hideTip();
    });
    root.addEventListener("scroll", hideTip, true);
  }

  function copyOf(o) {
    var out = {};
    Object.keys(o || {}).forEach(function (k) { out[k] = o[k]; });
    return out;
  }
  function uiGrids() {
    return !!(root.document && root.document.body && root.document.body.classList.contains("cbm-ui-grids"));
  }
  function rowsOf(table) {
    var tb = table.tBodies[0];
    return tb ? Array.prototype.slice.call(tb.rows).filter(function (tr) {
      return !tr.classList.contains("cbm-grid__empty") && !tr.hasAttribute("data-cbm-norow");
    }) : [];
  }
  function shown(tr) {
    return !tr.hidden && tr.style.display !== "none" && !tr.classList.contains("cbm-grid__nomatch");
  }
  function plural(n, noun) {
    var word = String(noun || "row|rows").split("|");
    return n + " " + (n === 1 ? word[0] : (word[1] || word[0] + "s"));
  }
  /* "184 mentors", or "12 of 184 mentors" while rows are hidden. A grid paged
   * on the server says its total through opts.total(). */
  function countRows(table, opts) {
    // A grid sorted on the server holds one page: without its total from
    // opts.total() it would understate the list, so it shows no count.
    if (opts.onSort && !opts.total) return "";
    var rows = rowsOf(table);
    var total = opts.total ? opts.total() : rows.length;
    if (!total && !rows.length) return "";
    var seen = rows.filter(shown).length;
    var noun = opts.noun || table.getAttribute("data-noun");
    return seen < total ? seen + " of " + plural(total, noun) : plural(total, noun);
  }

  var saveTimers = {};
  /* One read of a grid's memory per key per page. A page that draws many
   * tables under one key (System Settings: one per group of settings, and
   * again after every save) used to ask the server once per table: 14
   * identical requests at page load (12-13-26). Every grid of that key now
   * shares the one answer, each with its own copy; a save replaces it, so a
   * table drawn later starts from what the member last set. A read that
   * failed is forgotten, so the next grid asks again. */
  var memberMemory = {};
  function ownCopy(v) {
    try { return v == null ? v : JSON.parse(JSON.stringify(v)); } catch (e) { return null; }
  }
  function saveForMember(key, value) {
    if (!key || !root.fetch) return;
    memberMemory[key] = Promise.resolve(ownCopy(value));
    clearTimeout(saveTimers[key]);
    saveTimers[key] = setTimeout(function () {
      root.fetch("/api/portal/preferences/grid." + encodeURIComponent(key), {
        method: "PUT", credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ value: value }),
      }).catch(function () {});
    }, 800);
  }
  function loadForMember(key) {
    if (!root.fetch) return Promise.resolve(null);
    if (!memberMemory[key]) {
      var read = root.fetch("/api/portal/preferences/grid." + encodeURIComponent(key), {
        headers: { Accept: "application/json" }, credentials: "same-origin",
      }).then(function (r) {
        if (!r.ok) throw new Error("not read");
        return r.json();
      }).then(function (d) { return d && d.value; });
      memberMemory[key] = read;
      read.catch(function () { if (memberMemory[key] === read) delete memberMemory[key]; });
    }
    return memberMemory[key].then(ownCopy, function () { return null; });
  }

  /* Forgiving matching (UI-31): any part of a word, capitals or not, accents
   * ignored; every word must match somewhere in the row. */
  function fold(s) {
    return String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  }
  function matches(text, words) {
    var t = fold(text);
    return words.every(function (w) { return t.indexOf(w) >= 0; });
  }

  /* Load a whole list in batches of 200 (UI-22; the CRM refuses more per
   * request). fetchPage(offset, limit) resolves {list, total}; onBatch(rows,
   * done) is called as each batch arrives. Above opts.ceiling rows (default
   * 2000) it stops and says so, for the grid to fall back to scroll-loading. */
  function loadAll(fetchPage, onBatch, opts) {
    opts = opts || {};
    var ceiling = opts.ceiling || 2000, size = 200;
    function next(offset, sofar) {
      return Promise.resolve(fetchPage(offset, size)).then(function (page) {
        var list = (page && page.list) || [];
        var total = page && typeof page.total === "number" ? page.total : sofar + list.length;
        var got = sofar + list.length;
        var done = !list.length || got >= total || got >= ceiling;
        onBatch(list, done, { total: total, loaded: got, capped: got >= ceiling && got < total });
        return done ? { total: total, loaded: got } : next(offset + list.length, got);
      });
    }
    return next(0, 0);
  }

  function extend(table, opts, g) {
    var doc = root.document;
    var selected = [];
    var anchor = null;
    var search = null, searchBox = null;

    // Search (opts.search): one box above the grid.
    if (opts.search) {
      search = doc.createElement("div");
      search.className = "cbm-grid__search";
      searchBox = doc.createElement("input");
      searchBox.type = "search";
      searchBox.placeholder = opts.searchPlaceholder || "Search";
      searchBox.setAttribute("aria-label", opts.searchPlaceholder || "Search this list");
      var clear = doc.createElement("button");
      clear.type = "button"; clear.className = "cbm-grid__link"; clear.textContent = "Clear";
      search.appendChild(searchBox); search.appendChild(clear);
      g.host.insertAdjacentElement("beforebegin", search);
      var t = null;
      searchBox.addEventListener("input", function () { clearTimeout(t); t = setTimeout(applySearch, 200); });
      clear.addEventListener("click", function () { searchBox.value = ""; applySearch(); searchBox.focus(); });
    }
    function unmark(tr) {
      Array.prototype.forEach.call(tr.querySelectorAll("mark.cbm-grid__hit"), function (m) {
        m.replaceWith(doc.createTextNode(m.textContent));
      });
      tr.normalize();
    }
    function markWords(tr, words) {
      var walker = doc.createTreeWalker(tr, 4, null);
      var nodes = [];
      while (walker.nextNode()) nodes.push(walker.currentNode);
      nodes.forEach(function (node) {
        if (node.parentElement && node.parentElement.closest("button, input, select, textarea")) return;
        var src = node.nodeValue, low = fold(src), cuts = [];
        words.forEach(function (w) {
          var at = low.indexOf(w);
          while (at >= 0 && w) { cuts.push([at, at + w.length]); at = low.indexOf(w, at + w.length); }
        });
        if (!cuts.length) return;
        cuts.sort(function (a, b) { return a[0] - b[0]; });
        var frag = doc.createDocumentFragment(), pos = 0;
        cuts.forEach(function (c) {
          if (c[0] < pos) return;
          frag.appendChild(doc.createTextNode(src.slice(pos, c[0])));
          var m = doc.createElement("mark"); m.className = "cbm-grid__hit"; m.textContent = src.slice(c[0], c[1]);
          frag.appendChild(m); pos = c[1];
        });
        frag.appendChild(doc.createTextNode(src.slice(pos)));
        node.replaceWith(frag);
      });
    }
    function applySearch() {
      if (!searchBox) return;
      var words = fold(searchBox.value).split(/\s+/).filter(Boolean);
      rowsOf(table).forEach(function (tr) {
        unmark(tr);
        var hit = !words.length || matches(tr.textContent, words);
        tr.classList.toggle("cbm-grid__nomatch", !hit);
        if (hit && words.length) markWords(tr, words);
      });
      dropHidden();
      g.paintStatus();
    }

    // Selection (opts.select; UI-23).
    var headBox = null;
    function rowBox(tr) { return tr.querySelector("td.cbm-grid__pick input"); }
    function addPickColumn() {
      if (!opts.select) return;
      var hr = table.tHead && table.tHead.rows[0];
      if (hr && !hr.querySelector("th.cbm-grid__pick")) {
        var th = doc.createElement("th");
        th.className = "cbm-grid__pick cbm-grid__nosort";
        th.setAttribute("data-sortable", "false");
        headBox = doc.createElement("input");
        headBox.type = "checkbox";
        headBox.setAttribute("aria-label", "Select every row");
        headBox.addEventListener("click", function () {
          var vis = rowsOf(table).filter(shown);
          var all = vis.length && vis.every(function (tr) { return selected.indexOf(tr) >= 0; });
          selected = all ? [] : vis.slice();
          paintPicks();
        });
        th.appendChild(headBox);
        hr.insertBefore(th, hr.firstChild);
      }
      rowsOf(table).forEach(function (tr) {
        if (tr.querySelector("td.cbm-grid__pick")) return;
        var td = doc.createElement("td");
        td.className = "cbm-grid__pick";
        var cb = doc.createElement("input");
        cb.type = "checkbox";
        cb.setAttribute("aria-label", "Select this row");
        cb.addEventListener("click", function (e) {
          e.stopPropagation();
          pick(tr, e.shiftKey ? "range" : "toggle");
        });
        td.appendChild(cb);
        tr.insertBefore(td, tr.firstChild);
      });
    }
    function pick(tr, how) {
      var rows = rowsOf(table).filter(shown);
      if (how === "range" && anchor && rows.indexOf(anchor) >= 0) {
        var a = rows.indexOf(anchor), b = rows.indexOf(tr);
        rows.slice(Math.min(a, b), Math.max(a, b) + 1).forEach(function (r) {
          if (selected.indexOf(r) < 0) selected.push(r);
        });
      } else {
        var at = selected.indexOf(tr);
        if (at >= 0) selected.splice(at, 1); else selected.push(tr);
        anchor = tr;
      }
      paintPicks();
    }
    function paintPicks() {
      selected = selected.filter(function (tr) { return tr.isConnected; });
      rowsOf(table).forEach(function (tr) {
        var on = selected.indexOf(tr) >= 0;
        tr.classList.toggle("cbm-grid__picked", on);
        tr.setAttribute("aria-selected", on ? "true" : "false");
        var cb = rowBox(tr); if (cb) cb.checked = on;
      });
      if (headBox) {
        var vis = rowsOf(table).filter(shown);
        var n = vis.filter(function (tr) { return selected.indexOf(tr) >= 0; }).length;
        headBox.checked = !!vis.length && n === vis.length;
        headBox.indeterminate = n > 0 && n < vis.length;
      }
      g.paintStatus();
    }
    function dropHidden() {
      var before = selected.length;
      selected = selected.filter(shown);
      if (selected.length !== before) paintPicks();
    }
    if (opts.select) {
      table.addEventListener("click", function (e) {
        var tr = e.target.closest && e.target.closest("tbody tr");
        if (!tr || !table.contains(tr) || (!e.ctrlKey && !e.metaKey && !e.shiftKey)) return;
        // A Ctrl-click on a link keeps the browser's meaning: a new tab.
        if ((e.ctrlKey || e.metaKey) && e.target.closest("a[href]")) return;
        e.preventDefault();
        pick(tr, e.shiftKey ? "range" : "toggle");
      });
      table.addEventListener("mousedown", function (e) {
        if (e.shiftKey && e.target.closest && e.target.closest("tbody")) e.preventDefault();
      });
    }

    /* Run an action on the selected rows (UI-23): the warning, the progress,
     * the result. action = {verb: "Close", noun: "engagement|engagements",
     * name(tr), permitted(tr), run(tr) -> Promise, danger}. */
    function runOnSelected(action) {
      var D = root.CBMDialog;
      var rows = selected.slice();
      if (!rows.length) {
        if (D) D.message({ title: action.verb || "Action", text: "Select at least one row first." });
        return Promise.resolve(null);
      }
      var allowed = rows.filter(function (tr) { return !action.permitted || action.permitted(tr); });
      var refused = rows.length - allowed.length;
      var noun = action.noun || "row|rows";
      var names = rows.map(function (tr) { return action.name ? action.name(tr) : tr.cells[1] ? tr.cells[1].textContent.trim() : ""; });
      // One name per line (UI-16): the first ten, then "and N more".
      var text = doc.createElement("div");
      var q = doc.createElement("p"); q.className = "cbm-dlg__text";
      q.textContent = action.question || (action.verb + " " + plural(rows.length, noun) + "?");
      text.appendChild(q);
      var ul = doc.createElement("ul"); ul.className = "cbm-grid__names";
      names.slice(0, 10).forEach(function (n) { var li = doc.createElement("li"); li.textContent = n; ul.appendChild(li); });
      if (names.length > 10) { var more = doc.createElement("li"); more.textContent = "and " + (names.length - 10) + " more"; ul.appendChild(more); }
      text.appendChild(ul);
      if (refused) {
        var r = doc.createElement("p"); r.className = "cbm-dlg__text";
        r.textContent = refused + " you do not have permission to change will be skipped.";
        text.appendChild(r);
      }
      if (!D) return Promise.resolve(null);
      return new Promise(function (resolve) {
        var started = false;
        var d = D.open({
          title: action.verb || "Action", body: text, size: rows.length > 6 ? "large" : "compact",
          actions: [{ label: (action.verb || "Run") + " " + plural(allowed.length, noun), main: !action.danger,
            danger: !!action.danger, keepOpen: true, run: function (dlg, btn) {
              if (started) return false;
              started = true;
              var ok = [], bad = [], stopped = false, i = 0;
              dlg.ask("0 of " + allowed.length + " done", [{ label: "Stop", run: function () { stopped = true; return false; } }], "Close");
              function step() {
                if (stopped || i >= allowed.length) return finish();
                var tr = allowed[i++];
                return Promise.resolve().then(function () { return action.run(tr); })
                  .then(function () { ok.push(tr); }, function (err) { bad.push({ tr: tr, why: err && err.message ? err.message : String(err) }); })
                  .then(function () { dlg.say(ok.length + bad.length + " of " + allowed.length + " done"); return step(); });
              }
              function finish() {
                if (!bad.length) {
                  dlg.close();
                  selected = []; paintPicks();
                  resolve({ ok: ok, bad: bad, stopped: stopped });
                  return;
                }
                selected = bad.map(function (b) { return b.tr; }); paintPicks();
                dlg.close();
                D.message({ title: (action.verb || "Action") + ": some rows failed",
                  text: bad.map(function (b) { return (action.name ? action.name(b.tr) : "") + ": " + b.why; }).join("\n\n") +
                    "\n\nThe rows that failed are still selected, ready to try again." });
                resolve({ ok: ok, bad: bad, stopped: stopped });
              }
              return step().then(function () { return false; });
            } }],
          close: "Cancel",
          onClose: function () { if (!started) resolve(null); },
        });
        return d;
      });
    }

    // The keyboard (UI-34): a click on a row (away from its links and
    // buttons) makes it the current row; the arrow keys move the current row,
    // Enter opens it, Space ticks it. Rows a page draws after the grid is set
    // up (Client Management draws its rows later) are picked up as they come.
    function keyRows() {
      if (!uiGrids()) return;
      rowsOf(table).forEach(function (tr) { if (!tr.hasAttribute("tabindex")) tr.tabIndex = -1; });
      var first = rowsOf(table).filter(shown)[0];
      if (first && !table.querySelector("tbody tr[tabindex='0']")) first.tabIndex = 0;
    }
    function makeCurrent(tr, focus) {
      rowsOf(table).forEach(function (r) {
        r.tabIndex = r === tr ? 0 : -1;
        r.classList.toggle("cbm-grid__current", r === tr);
      });
      if (focus) {
        try { tr.focus({ preventScroll: false }); } catch (e) { tr.focus(); }
        if (tr.scrollIntoView) tr.scrollIntoView({ block: "nearest" });
      }
    }
    if (root.MutationObserver && table.tBodies[0]) {
      new root.MutationObserver(function () { keyRows(); }).observe(table, { childList: true, subtree: true });
    }
    table.addEventListener("click", function (e) {
      if (!uiGrids()) return;
      var tr = e.target.closest && e.target.closest("tbody tr");
      if (!tr || !table.contains(tr)) return;
      if (e.target.closest("a, button, input, select, textarea, label")) return;
      makeCurrent(tr, true);
    });
    table.addEventListener("keydown", function (e) {
      if (!uiGrids()) return;
      var tr = e.target.closest && e.target.closest("tbody tr");
      if (!tr || e.target !== tr) return;
      var rows = rowsOf(table).filter(shown), at = rows.indexOf(tr);
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        var to = rows[at + (e.key === "ArrowDown" ? 1 : -1)];
        if (to) makeCurrent(to, true);
      } else if (e.key === "Enter") {
        e.preventDefault();
        // A row that opens its record through a link (Client Management's
        // name column) follows the link; otherwise Enter is a double-click.
        var link = tr.querySelector("a[href]");
        if (link) link.click();
        else tr.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
      } else if (e.key === " " && opts.select) {
        e.preventDefault();
        pick(tr, "toggle");
      }
    });

    function refreshExtra() {
      addPickColumn();
      if (searchBox && searchBox.value) applySearch();
      paintPicks();
      keyRows();
    }
    addPickColumn();
    keyRows();
    return {
      refresh: refreshExtra,
      selected: function () { return selected.slice(); },
      selectedCount: function () { return selected.length; },
      clearSelection: function () { selected = []; paintPicks(); },
      runOnSelected: runOnSelected,
    };
  }

  // --- Search, chips and a several-choice filter for a page's own list ---------
  // (UI-31). A page that draws its rows from data filters them itself and
  // calls these, so every list searches, highlights and shows its filters the
  // same way. A page never writes its own versions.

  function queryWords(q) { return fold(q).split(/\s+/).filter(Boolean); }

  /* Mark each search word inside a row (not inside its buttons or fields). */
  function highlightRow(tr, words) {
    var doc = root.document;
    if (!doc || !words.length) return;
    var walker = doc.createTreeWalker(tr, 4, null), nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    nodes.forEach(function (node) {
      // Text in a name drawn as a link button is marked too; a real
      // action button, a field and an existing mark are not.
      if (node.parentElement && node.parentElement.closest("button:not([class*='link']), input, select, textarea, mark")) return;
      var src = node.nodeValue, low = fold(src), cuts = [];
      words.forEach(function (w) {
        var at = low.indexOf(w);
        while (at >= 0 && w) { cuts.push([at, at + w.length]); at = low.indexOf(w, at + w.length); }
      });
      if (!cuts.length) return;
      cuts.sort(function (a, b) { return a[0] - b[0]; });
      var frag = doc.createDocumentFragment(), pos = 0;
      cuts.forEach(function (c) {
        if (c[0] < pos) return;
        frag.appendChild(doc.createTextNode(src.slice(pos, c[0])));
        var m = doc.createElement("mark"); m.className = "cbm-grid__hit"; m.textContent = src.slice(c[0], c[1]);
        frag.appendChild(m); pos = c[1];
      });
      frag.appendChild(doc.createTextNode(src.slice(pos)));
      node.replaceWith(frag);
    });
  }

  /* The active filters (UI-31, revision 0.34; round B3, 12-12-26): no chips.
   * Each active filter's own control is marked where it is (a navy border,
   * its value in bold) when the item carries `el`, and one Clear filters
   * button is always present in `host`, which a page places beside its
   * filters. With nothing filtered, Clear filters says so in the shared
   * pop-up (UI-8). items: [{key, label, el}]; onRemove is kept for the
   * callers' sake and no longer used. */
  function filterChips(host, items, onRemove, onClearAll) {
    var doc = root.document;
    (host._cbmMarked || []).forEach(function (el) { el.classList.remove("cbm-filter--on"); });
    host._cbmMarked = [];
    items.forEach(function (it) {
      if (it.el && it.el.classList) { it.el.classList.add("cbm-filter--on"); host._cbmMarked.push(it.el); }
    });
    host.classList.remove("cbm-grid__chips");
    host.classList.add("cbm-grid__clearbar");
    host.hidden = false;
    var b = host.querySelector(".cbm-grid__clearfilters");
    if (!b) {
      host.textContent = "";
      b = doc.createElement("button"); b.type = "button";
      b.className = "cbm-grid__link cbm-grid__clearfilters"; b.textContent = "Clear filters";
      host.appendChild(b);
    }
    b.onclick = function () {
      if (items.length) { onClearAll(); return; }
      var text = "Nothing is filtered: the list already shows every row.";
      if (root.CBMDialog && root.CBMDialog.message) root.CBMDialog.message({ title: "Clear filters", text: text });
      else b.title = text;
    };
  }

  /* The count line (UI-31): "184 mentors", or "12 of 184 mentors, filtered"
   * while a search or a filter hides some of the list. */
  function countText(seen, total, noun) {
    if (!total) return "";
    return seen < total ? seen + " of " + plural(total, noun) + ", filtered" : plural(total, noun);
  }

  /* A drop-down filter that allows several choices: a button reading
   * "Status: All ▾" (or the choices made) opening a list of check boxes.
   * opts: {label, options: [values], value: [values], onChange(values)}. */
  function multiFilter(opts) {
    var doc = root.document;
    var wrap = doc.createElement("span"); wrap.className = "cbm-grid__multi";
    var btn = doc.createElement("button"); btn.type = "button"; btn.className = "cbm-grid__multibtn";
    btn.setAttribute("aria-haspopup", "true"); btn.setAttribute("aria-expanded", "false");
    var list = doc.createElement("div"); list.className = "cbm-grid__multilist"; list.hidden = true;
    var chosen = (opts.value || []).slice(), options = (opts.options || []).slice();
    function paint() {
      btn.textContent = opts.label + ": " + (chosen.length ? chosen.join(", ") : "All") + " \u25be";
      list.textContent = "";
      options.forEach(function (o) {
        var l = doc.createElement("label"), c = doc.createElement("input");
        c.type = "checkbox"; c.value = o; c.checked = chosen.indexOf(o) >= 0;
        c.addEventListener("change", function () {
          chosen = options.filter(function (x) {
            return x === o ? c.checked : chosen.indexOf(x) >= 0;
          });
          btn.textContent = opts.label + ": " + (chosen.length ? chosen.join(", ") : "All") + " \u25be";
          if (opts.onChange) opts.onChange(chosen.slice());
        });
        l.appendChild(c); l.appendChild(doc.createTextNode(" " + o));
        list.appendChild(l);
      });
    }
    function close() { list.hidden = true; btn.setAttribute("aria-expanded", "false"); }
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      list.hidden = !list.hidden; btn.setAttribute("aria-expanded", String(!list.hidden));
      if (!list.hidden) { var f = list.querySelector("input"); if (f) f.focus(); }
    });
    list.addEventListener("keydown", function (e) { if (e.key === "Escape") { close(); btn.focus(); } });
    doc.addEventListener("click", function (e) { if (!wrap.contains(e.target)) close(); });
    wrap.appendChild(btn); wrap.appendChild(list);
    paint();
    wrap.cbm = {
      values: function () { return chosen.slice(); },
      set: function (vals, newOptions) { if (newOptions) options = newOptions.slice(); chosen = (vals || []).filter(function (v) { return options.indexOf(v) >= 0; }); paint(); },
    };
    return wrap;
  }

  root.CBMGrid = {
    enhance: enhance,
    bandOf: bandOf,
    planWidths: planWidths,
    viewWidth: viewWidth,
    KINDS: KINDS,
    loadAll: loadAll,
    loadForMember: loadForMember,
    saveForMember: saveForMember,
    matches: function (text, q) { return matches(text, fold(q).split(/\s+/).filter(Boolean)); },
    queryWords: queryWords,
    rowMatches: function (tr, words) { return matches(tr.textContent, words); },
    highlightRow: highlightRow,
    filterChips: filterChips,
    countText: countText,
    multiFilter: multiFilter,
    plural: plural,
    countRows: countRows,
    sortBy: sortBy,
    compare: compareValues,
    nextSort: nextSort,
    describeSort: describeSort,
    sortParam: sortParam
  };
})(typeof window !== "undefined" ? window : globalThis);
