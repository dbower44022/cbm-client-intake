/* Marketing Management's lists under UI-31 (UI_GRIDS; #114).
 *
 * One place where this application's lists take the shared grid's search
 * and filter pieces (frontend/shared/grid.js: queryWords, rowMatches,
 * highlightRow, filterChips, countText), so every list here behaves the
 * same: filters first, then the search with its own Clear, then Clear
 * filters; a forgiving search over every column shown, highlighted, after a
 * short pause; each set filter marked where it is; a named count; the
 * member's filters remembered on any computer, the search empty on arrival;
 * UI-29's nothing-found line. With the switch off, setup() returns null and
 * every list behaves as before.
 *
 * cfg: {
 *   search:   the list's search box, or null to make one,
 *   anchor:   the element the search, its Clear and Clear filters go before
 *             (after the filters),
 *   selects:  [select elements] — the list's drop-down filters,
 *   count:    the element that shows the count,
 *   noun:     "campaign|campaigns",
 *   grid:     function returning the shared grid (for the memory),
 *   onChange: redraws the list,
 * }
 */
(function () {
  "use strict";

  function on() {
    return document.body.classList.contains("cbm-ui-grids") && window.CBMGrid && CBMGrid.filterChips;
  }

  function button(text, run) {
    var b = document.createElement("button");
    b.type = "button"; b.className = "cbm-button cbm-button--secondary"; b.textContent = text;
    b.addEventListener("click", run);
    return b;
  }

  // A row's shown text, leaving out its buttons (a Copy or Retire button
  // would otherwise match every row).
  function rowText(tr) {
    var out = [], walker = document.createTreeWalker(tr, 4, null);
    while (walker.nextNode()) {
      var n = walker.currentNode;
      if (n.parentElement && n.parentElement.closest("button, select, textarea")) continue;
      out.push(n.nodeValue);
    }
    return out.join(" ");
  }

  function unmark(tr) {
    Array.prototype.forEach.call(tr.querySelectorAll("mark.cbm-grid__hit"), function (m) {
      m.replaceWith(document.createTextNode(m.textContent));
    });
    tr.normalize();
  }

  // "Lead Source: Partner file" — a filter's label and its shown value.
  function labelOf(sel) {
    var lab = sel.closest("label"), words = "";
    if (lab) {
      Array.prototype.forEach.call(lab.childNodes, function (n) {
        if (n === sel) return;
        if (n.nodeType === 3) words += n.nodeValue;
        else if (n.nodeType === 1 && ["SELECT", "INPUT", "DATALIST"].indexOf(n.tagName) < 0) words += n.textContent;
      });
    }
    words = words.trim() || sel.getAttribute("aria-label") || sel.id;
    var shown = sel.tagName === "SELECT" ? (sel.selectedIndex >= 0 ? sel.options[sel.selectedIndex].text : sel.value) : sel.value;
    return words + ": " + shown;
  }

  function setup(cfg) {
    if (!on()) return null;
    var selects = (cfg.selects || []).filter(Boolean);
    var box = cfg.search;
    if (!box) {
      box = document.createElement("input");
      box.type = "search"; box.autocomplete = "off";
    }
    box.value = "";
    box.placeholder = "Search every column";
    box.setAttribute("aria-label", "Search every column");
    var anchor = cfg.anchor;
    anchor.parentNode.insertBefore(box, anchor);
    var clear = button("Clear", function () { box.value = ""; cfg.onChange(); box.focus(); });
    clear.classList.add("cm__uiclear");
    anchor.parentNode.insertBefore(clear, anchor);
    var host = null;
    if (selects.length) {
      host = document.createElement("span");
      anchor.parentNode.insertBefore(host, anchor);
    }
    var t = null;
    box.addEventListener("input", function () { clearTimeout(t); t = setTimeout(cfg.onChange, 200); });
    function save() {
      var g = cfg.grid && cfg.grid();
      if (!g || !g.saveFilters) return;
      var f = {};
      selects.forEach(function (s) { f[s.id] = s.value; });
      g.saveFilters(f);
    }
    selects.forEach(function (s) { s.addEventListener("change", save); });

    function active() {
      return selects.filter(function (s) { return !!s.value; }).map(function (s) { return { key: s.id, label: labelOf(s), el: s }; });
    }
    function clearFilters() {
      selects.forEach(function (s) { s.value = ""; });
      save(); cfg.onChange();
    }
    function clearSearch() { box.value = ""; cfg.onChange(); box.focus(); }

    var restored = false;
    return {
      box: box,
      words: function () { return CBMGrid.queryWords(box.value || ""); },
      // A data row's text matched without drawing it (the call list's open
      // form rides under its call).
      matches: function (text) { return CBMGrid.matches(text, box.value || ""); },
      // The grid's onFilters: the member's filters come back once a visit.
      restore: function (f) {
        if (restored || !f || typeof f !== "object") return;
        restored = true;
        selects.forEach(function (s) {
          if (typeof f[s.id] !== "string") return;
          if (f[s.id] && !Array.prototype.some.call(s.options, function (o) { return o.value === f[s.id]; })) return;
          s.value = f[s.id];
        });
        cfg.onChange();
      },
      /* After the list is drawn into tbody: drop the rows the search does
       * not match (a row marked data-cm-follow goes with the row above it),
       * highlight the rest, mark the set filters, write the count, and say
       * when nothing is found. total is the whole list's length;
       * filteredOut says the filters already left rows out of tbody. */
      draw: function (tbody, total, opts) {
        opts = opts || {};
        var words = CBMGrid.queryWords(box.value || ""), seen = 0, keep = true;
        Array.prototype.slice.call(tbody.rows).forEach(function (tr) {
          if (tr.hasAttribute("data-cm-follow")) { if (!keep) tr.remove(); return; }
          unmark(tr);
          keep = !words.length || CBMGrid.matches(rowText(tr), words.join(" "));
          if (!keep) { tr.remove(); return; }
          if (words.length) CBMGrid.highlightRow(tr, words);
          seen++;
        });
        var act = active();
        if (host) CBMGrid.filterChips(host, act, function () {}, clearFilters);
        if (cfg.count) cfg.count.textContent = CBMGrid.countText(seen, total, cfg.noun) + (opts.suffix || "");
        // A list's own bar stays out of the way while the list is empty.
        if (cfg.bar) cfg.bar.hidden = !total;
        if (!seen && total) {
          // UI-29: what was searched, with the ways out.
          var q = (box.value || "").trim();
          var head = tbody.parentNode.tHead, cols = head && head.rows[0] ? head.rows[0].cells.length : 1;
          var tr = document.createElement("tr"), td = document.createElement("td");
          tr.setAttribute("data-cbm-norow", ""); td.colSpan = cols; td.className = "cm__nomatch";
          td.appendChild(document.createTextNode("No " + cfg.noun.split("|")[1] + " match" + (q ? " “" + q + "”" : "") +
            (act.length ? " with " + act.map(function (a) { return a.label; }).join(" and ") : "") + ". "));
          if (q) td.appendChild(button("Clear search", clearSearch));
          if (act.length) td.appendChild(button("Clear filters", clearFilters));
          tr.appendChild(td); tbody.appendChild(tr);
        }
        return seen;
      },
    };
  }

  /* A list with no search of its own gets a bar above its table: the
   * search, its Clear and the count. Returns the setup() handle, made once
   * per table; null with the switch off. */
  function simple(table, noun, onChange) {
    if (!on() || !table) return null;
    if (table._cmList !== undefined) return table._cmList;
    var bar = document.createElement("div"); bar.className = "cm__controls cm__uibar";
    var count = document.createElement("span"); count.className = "cm__count";
    bar.appendChild(count);
    table.parentNode.insertBefore(bar, table);
    table._cmList = setup({ search: null, anchor: count, selects: [], count: count, noun: noun, onChange: onChange, bar: bar });
    return table._cmList;
  }

  window.CMList = { on: on, setup: setup, simple: simple, labelOf: labelOf, button: button };
})();
