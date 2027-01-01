/* CBMCharts — hand-rolled, dependency-free renderers for the analytics panels
 * (Analytics Phase A; prds/analytics-app-plan.md §11 decision A). Four result
 * shapes → four renderers: stat / series / breakdown / rows. SVG for line/area
 * and pie; HTML for stat, bars, and tables. Theme via the CBM palette below.
 *
 * Public API (attached to window.CBMCharts):
 *   renderPanel(el, panel, ctx)  — dispatch on panel.viz + result.shape
 * where panel = { viz, title, result: { shape, data, error, cached, computedAt } }
 * and ctx = { pages }  (optional: { recordType: "/path/{id}" }, to open a
 *   table row's record in the host application instead of the server's link).
 */
(function () {
  "use strict";

  var PALETTE = [
    "#00205B", "#B58113", "#2E7D8A", "#6A8532",
    "#8E5AA0", "#C0603A", "#3E7CB1", "#A3243B",
  ];

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function svgEl(tag, attrs) {
    var e = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (var k in attrs) if (attrs.hasOwnProperty(k)) e.setAttribute(k, attrs[k]);
    return e;
  }
  function fmtNum(n) {
    if (n == null || isNaN(n)) return "—";
    return Number(n).toLocaleString();
  }
  function fmtVal(n, format) {
    if (n == null || isNaN(n)) return "—";
    if (format === "percent") return Number(n).toLocaleString(undefined, { maximumFractionDigits: 1 }) + "%";
    if (format === "currency") return "$" + Number(n).toLocaleString(undefined, { maximumFractionDigits: 0 });
    return fmtNum(n);
  }
  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }
  // Drill-down (AU5): a clickable element opens the records behind it. Only
  // when the host passes ctx.onDrill; otherwise nothing changes.
  var DRILL_TIP = "Open the records behind this";
  function drillable(node, drill, item) {
    if (!drill) return node;
    node.classList.add("anc-drill");
    node.setAttribute("tabindex", "0");
    node.setAttribute("role", "button");
    if (!node.getAttribute("title")) node.setAttribute("title", DRILL_TIP);
    node.addEventListener("click", function (ev) { ev.stopPropagation(); drill(item); });
    node.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); drill(item); }
    });
    return node;
  }

  // --- a dashboard's table and the grid standard (UI-5, UI-31) ----------------
  /* Every table a dashboard panel draws (the rows table, the ranked list and
   * the two-field table) comes here once it is in the page. `count` is the
   * number of rows it holds; every row is in the page, so the sort is in place
   * and the rows open in the metric's own order until someone sorts.
   *
   * On a page that loads gridbar.js the table is a grid on the one shared
   * toolbar, with no filter and no search and nothing below it. A panel that
   * has its own Other actions ▾ (CBMDrill.panelMenu: the Analytics
   * application's dashboards and a record's Analytics tab) hosts the grid
   * (GS10: one drop-down, never two): no toolbar row; its menu takes Clear
   * sort and Reset columns under a ruled line, and the count follows its
   * title. A panel with no menu gets the toolbar: the count and Options ▾.
   *
   * On a page that does not load gridbar.js, which is the home page, the
   * table is a plain list (Doug's ruling GS12, 12-15-26): it is not made a
   * grid at all, so its headings do not sort, its columns do not resize and
   * nothing sits below it. Loading gridbar.js on the home page would turn
   * its dashboard tables into grids: that ruling says not to.
   *
   * `noun` ("mentor|mentors") names what the count counts: a ranked list
   * names what it ranks, "8 mentors" (Doug's ruling 129 (d), 12-17-26), from
   * the panel's `noun`, which the server gives a ranking whose record type
   * it knows. Unknown, the count says "records". */
  function tableGrid(table, key, panel, count, noun) {
    noun = noun || "record|records";
    if (!window.CBMGrid || !window.CBMGridBar) return;
    var hostMenu = panel && panel._hostMenu;
    try {
      if (hostMenu) {
        hostMenu.grid(window.CBMGrid.enhance(table, { key: key, toolbar: { hosted: true } }), count, noun);
        return;
      }
      var grid = window.CBMGrid.enhance(table, { key: key,
        toolbar: { noun: noun, search: false, address: false } });
      if (grid && grid.bar) grid.bar.drawn({ shown: count, total: count });
    } catch (_) { /* the plain table stays */ }
  }

  // --- stat ------------------------------------------------------------------
  function renderStat(host, data, drill) {
    var wrap = el("div", "anc-stat");
    var v = data && data.value != null ? data.value : null;
    wrap.appendChild(drillable(el("div", "anc-stat__value", fmtVal(v, data && data.format)), drill, {}));
    if (data && data.unit) wrap.appendChild(el("div", "anc-stat__unit", data.unit));
    if (data && data.prior != null && v != null) {
      var delta = v - data.prior;
      var chip = el("div", "anc-stat__delta " + (delta >= 0 ? "is-up" : "is-down"));
      chip.textContent = (delta >= 0 ? "▲ " : "▼ ") + fmtNum(Math.abs(delta));
      wrap.appendChild(chip);
    }
    host.appendChild(wrap);
  }

  // --- series (line / area) --------------------------------------------------
  function renderSeries(host, data, viz, extra) {
    if (!((data && data.points) || []).length) {
      host.appendChild(el("p", "anc-empty", "No data in this range."));
      return;
    }
    // In a panel narrower than the drawing, the drawing would shrink with its
    // labels to a few pixels (#180): there it is drawn at the panel's own
    // width. A scroll bar's width is too little to draw again for.
    var drawn = 0, svg = null;
    function draw(width) {
      var W = width > 0 ? Math.max(200, Math.min(SERIES_W, Math.round(width))) : SERIES_W;
      if (svg && Math.abs(W - drawn) <= 20) return;
      var next = seriesSvg(data, viz, extra, W);
      if (svg) svg.replaceWith(next); else host.appendChild(next);
      svg = next; drawn = W;
    }
    draw(host.clientWidth);
    if (window.ResizeObserver) new ResizeObserver(function (seen) {
      if (svg && svg.parentNode === host && seen[0].contentRect.width > 0) draw(seen[0].contentRect.width);
    }).observe(host);
  }

  var SERIES_W = 640;
  function seriesSvg(data, viz, extra, W) {
    var pts = data.points, narrow = W < SERIES_W;
    extra = extra || {};
    // The comparison's earlier period (AU3), drawn by position as a second,
    // lighter line, and the baseline (AU4) as a dashed line.
    var earlier = extra.earlier || [];
    var base = extra.baseline || [];
    var H = Math.max(160, Math.round(W * 240 / SERIES_W)), padL = 44, padR = 16, padT = 16, padB = 34;
    var max = Math.max.apply(null, pts.map(function (p) { return p.value; })
      .concat(earlier.map(function (p) { return p.value || 0; }))
      .concat(base.map(function (b) { return b || 0; })));
    max = max <= 0 ? 1 : max;
    if (narrow) padL = Math.max(padL, 16 + 8 * fmtVal(max, data.format).length);
    var innerW = W - padL - padR, innerH = H - padT - padB;
    var stepX = pts.length > 1 ? innerW / (pts.length - 1) : 0;
    function x(i) { return padL + stepX * i; }
    function y(val) { return padT + innerH - (val / max) * innerH; }

    var svg = svgEl("svg", {
      viewBox: "0 0 " + W + " " + H, class: "anc-svg" + (narrow ? " anc-svg--narrow" : ""),
      preserveAspectRatio: "xMidYMid meet", role: "img",
    });
    // y baseline + max gridline
    [0, max].forEach(function (val) {
      svg.appendChild(svgEl("line", {
        x1: padL, x2: W - padR, y1: y(val), y2: y(val), class: "anc-grid",
      }));
      svg.appendChild(svgEl("text", {
        x: padL - 8, y: y(val) + 4, class: "anc-axis anc-axis--y",
      })).textContent = fmtVal(val, data.format);
    });

    if (earlier.length) {
      var ec = earlier.slice(0, pts.length).map(function (p, i) { return x(i) + "," + y(p.value || 0); });
      if (ec.length > 1) svg.appendChild(svgEl("polyline", { points: ec.join(" "), class: "anc-line anc-line--earlier" }));
      earlier.slice(0, pts.length).forEach(function (p, i) {
        var d = svgEl("circle", { cx: x(i), cy: y(p.value || 0), r: 2.5, class: "anc-dot anc-dot--earlier" });
        var tt = svgEl("title", {}); tt.textContent = "Earlier, " + p.label + ": " + fmtVal(p.value, data.format);
        d.appendChild(tt); svg.appendChild(d);
      });
    }
    if (base.length) {
      var bc = base.slice(0, pts.length).map(function (b, i) { return x(i) + "," + y(b || 0); });
      if (bc.length > 1) svg.appendChild(svgEl("polyline", { points: bc.join(" "), class: "anc-line anc-line--baseline" }));
    }
    var coords = pts.map(function (p, i) { return x(i) + "," + y(p.value); });
    if (viz === "area") {
      var poly = "M" + padL + "," + y(0) + " L" + coords.join(" L") +
        " L" + x(pts.length - 1) + "," + y(0) + " Z";
      svg.appendChild(svgEl("path", { d: poly, class: "anc-area" }));
    }
    svg.appendChild(svgEl("polyline", { points: coords.join(" "), class: "anc-line" }));
    pts.forEach(function (p, i) {
      var dot = svgEl("circle", { cx: x(i), cy: y(p.value), r: extra.drill ? 5 : 3, class: "anc-dot" });
      var t = svgEl("title", {});
      t.textContent = p.label + ": " + fmtVal(p.value, data.format);
      dot.appendChild(t);
      svg.appendChild(dot);
      if (extra.drill) drillable(dot, extra.drill, { bucket: p.bucket, label: p.label, start: p.start, end: p.end });
    });
    // sparse x labels (first, middle, last)
    var idxs = pts.length <= 3 ? pts.map(function (_, i) { return i; })
      : [0, Math.floor((pts.length - 1) / 2), pts.length - 1];
    idxs.forEach(function (i) {
      // Anchor edge labels inward so the first/last don't clip past the viewBox
      // (inline style beats the class's text-anchor).
      var anchor = i === 0 ? "start" : i === pts.length - 1 ? "end" : "middle";
      var tx = svgEl("text", {
        x: x(i), y: H - 12, class: "anc-axis anc-axis--x",
        style: "text-anchor:" + anchor,
      });
      tx.textContent = pts[i].label;
      svg.appendChild(tx);
    });
    return svg;
  }

  // --- breakdown (bar / pie) -------------------------------------------------
  function renderBars(host, items, format, earlier, drill) {
    var shown = items.map(function (it) { return String(it.label); });
    var max = Math.max.apply(null, items.map(function (i) { return i.value; }));
    max = max <= 0 ? 1 : max;
    var list = el("div", "anc-bars");
    items.forEach(function (it, i) {
      var row = el("div", "anc-bar");
      row.appendChild(el("span", "anc-bar__label", it.label));
      var track = el("span", "anc-bar__track");
      var fill = el("span", "anc-bar__fill");
      fill.style.width = (it.value / max) * 100 + "%";
      fill.style.background = PALETTE[i % PALETTE.length];
      track.appendChild(fill);
      row.appendChild(track);
      var val = el("span", "anc-bar__val", fmtVal(it.value, format));
      var was = earlier ? earlier[String(it.id || it.label)] : undefined;
      if (earlier) {
        // The comparison (AU3): what this bar was in the earlier period.
        var d = (it.value || 0) - (was || 0);
        val.appendChild(el("span", "anc-bar__cmp", " " + (d > 0 ? "▲" : d < 0 ? "▼" : "=") + (d ? fmtNum(Math.abs(d)) : "")));
        val.title = "Earlier: " + fmtVal(was == null ? 0 : was, format);
      }
      row.appendChild(val);
      drillable(row, drill, { label: it.label, id: it.id, shown: shown });
      list.appendChild(row);
    });
    host.appendChild(list);
  }

  function renderPie(host, items, format, drill) {
    var shown = items.map(function (it) { return String(it.label); });
    var total = items.reduce(function (s, i) { return s + (i.value || 0); }, 0);
    if (total <= 0) { host.appendChild(el("p", "anc-empty", "No data.")); return; }
    var R = 80, C = 100, sw = 34, circ = 2 * Math.PI * R;
    var svg = svgEl("svg", {
      viewBox: "0 0 200 200", class: "anc-svg anc-svg--pie",
      preserveAspectRatio: "xMidYMid meet", role: "img",
    });
    var offset = 0;
    items.forEach(function (it, i) {
      var frac = it.value / total;
      var seg = svgEl("circle", {
        cx: C, cy: C, r: R, fill: "none",
        stroke: PALETTE[i % PALETTE.length], "stroke-width": sw,
        "stroke-dasharray": (frac * circ) + " " + circ,
        "stroke-dashoffset": -offset,
        transform: "rotate(-90 " + C + " " + C + ")",
      });
      var t = svgEl("title", {});
      t.textContent = it.label + ": " + fmtVal(it.value, format) +
        " (" + Math.round(frac * 100) + "%)";
      seg.appendChild(t);
      svg.appendChild(seg);
      drillable(seg, drill, { label: it.label, id: it.id, shown: shown });
      offset += frac * circ;
    });
    var wrap = el("div", "anc-pie");
    wrap.appendChild(svg);
    var legend = el("div", "anc-legend");
    items.forEach(function (it, i) {
      var li = el("div", "anc-legend__item");
      var dot = el("span", "anc-legend__dot");
      dot.style.background = PALETTE[i % PALETTE.length];
      li.appendChild(dot);
      li.appendChild(el("span", "anc-legend__label", it.label));
      li.appendChild(el("span", "anc-legend__val", fmtVal(it.value, format)));
      drillable(li, drill, { label: it.label, id: it.id, shown: shown });
      legend.appendChild(li);
    });
    wrap.appendChild(legend);
    host.appendChild(wrap);
  }

  // --- ranked list (a breakdown as places: 1, 2, 2, 4) -----------------------
  // A ranking metric sends each item's place; any other breakdown shown this
  // way is placed here the same way, ties sharing a place.
  function places(items) {
    var place = 0, prev = null;
    return items.map(function (it, i) {
      if (it.rank != null) return it.rank;
      if (it.value !== prev) { place = i + 1; prev = it.value; }
      return place;
    });
  }

  function renderRanked(host, items, format, drill, panel) {
    var ranks = places(items);
    var table = el("table", "anc-table anc-rank");
    var thead = el("thead"), htr = el("tr");
    [["place", "anc-rank__place", "Place"], ["name", null, "Name"], ["total", "is-right", "Total"]].forEach(function (c) {
      var th = el("th", c[1], c[2]);
      th.setAttribute("data-col", c[0]);
      htr.appendChild(th);
    });
    thead.appendChild(htr); table.appendChild(thead);
    var tbody = el("tbody");
    items.forEach(function (it, i) {
      var tr = el("tr", ranks[i] <= 3 ? "anc-rank--top" : null);
      var tied = (ranks[i - 1] === ranks[i]) || (ranks[i + 1] === ranks[i]);
      var td = el("td", "anc-rank__place", (tied ? "=" : "") + ranks[i]);
      td.setAttribute("data-sort", String(ranks[i]));
      tr.appendChild(td);
      tr.appendChild(drillable(el("td", null, it.label == null ? "" : String(it.label)), drill, { label: it.label, id: it.id }));
      tr.appendChild(el("td", "is-right", fmtVal(it.value, format)));
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    host.appendChild(table);
    tableGrid(table, "analytics.rank." + ((panel && panel.key) || "preview"), panel, items.length, panel && panel.noun);
  }

  // --- funnel (AU8): narrowing bars, the conversion between steps ----------
  function renderFunnel(host, items, format, drill) {
    var top = Math.max.apply(null, items.map(function (i) { return i.value || 0; }));
    top = top <= 0 ? 1 : top;
    var list = el("div", "anc-funnel");
    items.forEach(function (it, i) {
      if (i > 0) {
        list.appendChild(el("div", "anc-funnel__conv",
          it.conversion == null ? "↓" : "↓ " + Number(it.conversion).toLocaleString() + "% continue"));
      }
      var row = el("div", "anc-funnel__step");
      var bar = el("div", "anc-funnel__bar");
      bar.style.width = Math.max(2, (it.value || 0) / top * 100) + "%";
      bar.style.background = PALETTE[i % PALETTE.length];
      bar.appendChild(el("span", "anc-funnel__val", fmtVal(it.value, format)));
      row.appendChild(el("span", "anc-funnel__label", it.label));
      row.appendChild(el("div", "anc-funnel__track")).appendChild(bar);
      drillable(row, drill, { label: it.label, key: it.key });
      list.appendChild(row);
    });
    host.appendChild(list);
  }

  // --- grouping by two fields (AU8): stacked, side by side, or a table ------
  function renderMatrix(host, data, viz, drill, panel) {
    var cols = (data && data.columns) || [], rows = (data && data.rows) || [];
    if (!rows.length) { host.appendChild(el("p", "anc-empty", "No data.")); return; }
    var fmt = data.format;
    if (viz === "table") {
      var table = el("table", "anc-table");
      var thead = el("thead"), htr = el("tr");
      htr.appendChild(el("th", null, ""));
      cols.forEach(function (c) { var th = el("th", "is-right", c); th.setAttribute("data-col", c); htr.appendChild(th); });
      htr.appendChild(el("th", "is-right", "Total"));
      thead.appendChild(htr); table.appendChild(thead);
      var tb = el("tbody");
      rows.forEach(function (r) {
        var tr = el("tr");
        tr.appendChild(el("td", null, r.label));
        r.values.forEach(function (v, i) {
          tr.appendChild(drillable(el("td", "is-right", fmtVal(v, fmt)), v ? drill : null, { label: r.label, col: cols[i] }));
        });
        tr.appendChild(drillable(el("td", "is-right", fmtVal(r.total, fmt)), drill, { label: r.label }));
        tb.appendChild(tr);
      });
      table.appendChild(tb); host.appendChild(table);
      tableGrid(table, "analytics.matrix." + ((panel && panel.key) || "preview"), panel, rows.length);
      return;
    }
    var max = 1;
    rows.forEach(function (r) {
      max = Math.max(max, viz === "grouped" ? Math.max.apply(null, r.values.concat([0])) : (r.total || 0));
    });
    var list = el("div", "anc-bars");
    rows.forEach(function (r) {
      var row = el("div", "anc-bar" + (viz === "grouped" ? " anc-bar--grouped" : ""));
      row.appendChild(el("span", "anc-bar__label", r.label));
      var track = el("span", "anc-bar__track anc-bar__track--split");
      r.values.forEach(function (v, i) {
        if (!v) return;
        var seg = el("span", "anc-bar__seg");
        seg.style.width = (v / max) * 100 + "%";
        seg.style.background = PALETTE[i % PALETTE.length];
        seg.title = r.label + " · " + cols[i] + ": " + fmtVal(v, fmt);
        drillable(seg, drill, { label: r.label, col: cols[i] });
        track.appendChild(seg);
      });
      row.appendChild(track);
      row.appendChild(el("span", "anc-bar__val", fmtVal(r.total, fmt)));
      list.appendChild(row);
    });
    host.appendChild(list);
    var legend = el("div", "anc-legend anc-legend--row");
    cols.forEach(function (c, i) {
      var li = el("div", "anc-legend__item");
      var dot = el("span", "anc-legend__dot"); dot.style.background = PALETTE[i % PALETTE.length];
      li.appendChild(dot); li.appendChild(el("span", "anc-legend__label", c));
      legend.appendChild(li);
    });
    host.appendChild(legend);
  }

  function renderBreakdown(host, data, viz, extra) {
    var items = (data && data.items) || [];
    if (!items.length) { host.appendChild(el("p", "anc-empty", "No data.")); return; }
    var drill = extra && extra.drill;
    if (viz === "funnel" || (data.funnel && viz !== "bar" && viz !== "pie")) renderFunnel(host, items, data.format, drill);
    else if (viz === "pie") renderPie(host, items, data.format, drill);
    else if (viz === "rank") renderRanked(host, items, data.format, drill, extra && extra.panel);
    else renderBars(host, items, data.format, extra && extra.earlier, drill);
  }

  // --- the comparison and the baseline (the analytics upgrade) ---------------
  function pctText(p) { return p == null ? "" : " (" + (p > 0 ? "+" : "") + p.toLocaleString() + "%)"; }

  /* "Earlier 52 · ▲ 8 (+15.4%)", its hover naming both spans and, while the
   * period is not over, the earlier period's full total (AU3). A figure with
   * no comparison says so, its reason on hover. */
  function renderComparison(host, cmp, format) {
    if (!cmp) return;
    if (!cmp.available) {
      var none = el("p", "anc-cmp anc-cmp--none", "No comparison");
      none.title = cmp.reason || "";
      none.tabIndex = 0;
      host.appendChild(none);
      return;
    }
    var s = cmp.summary || {};
    var line = el("p", "anc-cmp");
    line.appendChild(el("span", "anc-cmp__label", cmp.modeLabel + ": "));
    line.appendChild(el("strong", null, fmtVal(s.earlier, format)));
    if (s.diff != null) {
      var dir = s.diff > 0 ? "is-up" : s.diff < 0 ? "is-down" : "is-flat";
      line.appendChild(el("span", "anc-cmp__diff " + dir,
        " " + (s.diff > 0 ? "▲ " : s.diff < 0 ? "▼ " : "= ") + fmtVal(Math.abs(s.diff), format) + pctText(s.pct)));
    }
    var tip = "This period: " + (cmp.currentSpan || "") + ". Compared with " + (cmp.earlierSpan || "") + ".";
    if (cmp.partial && cmp.fullTotal != null)
      tip += " The whole earlier period (" + cmp.fullSpan + "): " + fmtVal(cmp.fullTotal, format) + ".";
    line.title = tip;
    line.tabIndex = 0;
    host.appendChild(line);
    host.appendChild(el("p", "anc-cmp__spans", cmp.currentSpan + " against " + cmp.earlierSpan));
  }

  // --- rows (table) ----------------------------------------------------------
  // A row's link is always a page in the applications, set by the server
  // (analytics/links.py), never the CRM: users never sign in to the CRM
  // (#110 (9)). A host may open a record type in its own application.
  function rowHref(ctx, r) {
    var tpl = ctx && ctx.pages && r.pageEntity && ctx.pages[r.pageEntity];
    if (tpl && r.pageId) return tpl.replace("{id}", encodeURIComponent(r.pageId));
    return r.href || null;
  }

  function renderTable(host, data, ctx, gridKey, panel) {
    var cols = (data && data.columns) || [];
    var rows = (data && data.rows) || [];
    if (!rows.length) { host.appendChild(el("p", "anc-empty", "Nothing to show.")); return; }
    var table = el("table", "anc-table");
    var thead = el("thead"), htr = el("tr");
    cols.forEach(function (c) {
      var th = el("th", c.align === "right" ? "is-right" : null, c.label);
      if (c.key) th.setAttribute("data-col", c.key);
      htr.appendChild(th);
    });
    thead.appendChild(htr);
    table.appendChild(thead);
    var tbody = el("tbody");
    rows.forEach(function (r) {
      var tr = el("tr");
      cols.forEach(function (c) {
        var td = el("td", c.align === "right" ? "is-right" : null);
        var val = r[c.key];
        // A "record"-linked column opens the row's page in the applications;
        // a row with none is plain text.
        var href = c.link === "record" ? rowHref(ctx, r) : null;
        if (href) {
          var a = el("a", "anc-link", val == null ? "" : String(val));
          a.href = href; a.target = "_blank"; a.rel = "noopener";
          td.appendChild(a);
        } else {
          td.textContent = val == null ? "—" : String(val);
        }
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    host.appendChild(table);
    tableGrid(table, gridKey, panel, rows.length);
  }

  // --- several lines on one time axis (Server Administration's Performance tab)
  /* renderLines(host, { labels: ["17:00", …], series: [{ name, points: [{label, value}] }],
   *   max: 100 (optional; else the data's own), unit: "%" }) — one coloured
   * line per series, placed by its points' labels on the shared label axis,
   * a gap where a series has no point; y gridlines at quarters; a legend
   * naming each line with its latest value. */
  function renderLines(host, data) {
    clear(host);
    var labels = (data && data.labels) || [];
    var series = ((data && data.series) || []).filter(function (s) { return (s.points || []).length; });
    if (!labels.length || !series.length) {
      host.appendChild(el("p", "anc-empty", "No data in this range."));
      return;
    }
    var unit = data.unit || "";
    var W = 1200, H = 300, padL = 60, padR = 16, padT = 14, padB = 34;
    var innerW = W - padL - padR, innerH = H - padT - padB;
    var max = data.max;
    if (!max) {
      max = 0;
      series.forEach(function (s) { s.points.forEach(function (p) { if (p.value > max) max = p.value; }); });
      max = max <= 0 ? 1 : max * 1.1;
    }
    var pos = {};
    labels.forEach(function (l, i) { pos[l] = i; });
    var stepX = labels.length > 1 ? innerW / (labels.length - 1) : 0;
    function x(i) { return padL + stepX * i; }
    function y(v) { return padT + innerH - (Math.min(v, max) / max) * innerH; }
    // The axis carries the number (and %); the unit of anything else is in
    // the legend and the chart's title, so a long unit never clips the axis.
    function num(v) {
      var digits = max < 1 ? 3 : max < 10 ? 2 : 1;
      var n = Math.round(Number(v) * Math.pow(10, digits)) / Math.pow(10, digits);
      return n.toLocaleString() + (unit === "%" ? "%" : "");
    }
    function fmt(v) { return num(v) + (unit && unit !== "%" ? " " + unit : ""); }
    var svg = svgEl("svg", { viewBox: "0 0 " + W + " " + H, class: "anc-svg anc-svg--lines",
      preserveAspectRatio: "xMidYMid meet", role: "img" });
    [0, 0.25, 0.5, 0.75, 1].forEach(function (f) {
      var v = max * f;
      svg.appendChild(svgEl("line", { x1: padL, x2: W - padR, y1: y(v), y2: y(v), class: "anc-grid" }));
      svg.appendChild(svgEl("text", { x: padL - 8, y: y(v) + 4, class: "anc-axis anc-axis--y" })).textContent = num(v);
    });
    var ticks = Math.min(labels.length, 8);
    for (var t = 0; t < ticks; t++) {
      var i = ticks === 1 ? 0 : Math.round(t * (labels.length - 1) / (ticks - 1));
      var anchor = i === 0 ? "start" : i === labels.length - 1 ? "end" : "middle";
      svg.appendChild(svgEl("text", { x: x(i), y: H - 12, class: "anc-axis anc-axis--x",
        style: "text-anchor:" + anchor })).textContent = labels[i];
    }
    series.forEach(function (s, si) {
      var colour = s.colour || PALETTE[si % PALETTE.length];
      var run = [];
      function flush() {
        if (run.length > 1) svg.appendChild(svgEl("polyline", { points: run.join(" "), fill: "none",
          stroke: colour, "stroke-width": 2.5, "stroke-linejoin": "round", "stroke-linecap": "round" }));
        else if (run.length === 1) { var xy = run[0].split(","); svg.appendChild(svgEl("circle", { cx: xy[0], cy: xy[1], r: 2.5, fill: colour })); }
        run = [];
      }
      var last = -2;
      s.points.forEach(function (p) {
        var i = p.i != null ? p.i : pos[p.label];
        if (i == null || p.value == null) return;
        if (i !== last + 1) flush();
        run.push(x(i) + "," + y(p.value));
        var hit = svgEl("circle", { cx: x(i), cy: y(p.value), r: 6, fill: "transparent" });
        var tt = svgEl("title", {}); tt.textContent = s.name + ", " + p.label + ": " + fmt(p.value);
        hit.appendChild(tt); svg.appendChild(hit);
        last = i;
      });
      flush();
    });
    host.appendChild(svg);
    var legend = el("div", "anc-legend anc-legend--row");
    series.forEach(function (s, si) {
      var li = el("div", "anc-legend__item");
      var dot = el("span", "anc-legend__dot");
      dot.style.background = s.colour || PALETTE[si % PALETTE.length];
      li.appendChild(dot);
      li.appendChild(el("span", "anc-legend__label", s.name));
      var lastPt = s.points[s.points.length - 1];
      li.appendChild(el("span", "anc-legend__val", "latest " + fmt(lastPt.value)));
      legend.appendChild(li);
    });
    host.appendChild(legend);
  }

  // --- dispatch --------------------------------------------------------------
  function renderPanel(host, panel, ctx) {
    clear(host);
    var res = panel.result || {};
    if (res.error) {
      host.appendChild(el("p", "anc-err", res.error));
      return;
    }
    var shape = res.shape, data = res.data, viz = panel.viz;
    var cmp = panel.comparison && panel.comparison.available ? panel.comparison : null;
    var base = panel.baseline && !panel.baseline.hidden ? panel.baseline : null;
    var drill = ctx && ctx.onDrill ? function (item) { ctx.onDrill(panel, item); } : null;
    if (shape === "scalar") renderStat(host, data, drill);
    else if (shape === "series") renderSeries(host, data, viz, { earlier: cmp && cmp.points, baseline: base && base.points, drill: drill });
    else if (shape === "breakdown") renderBreakdown(host, data, viz, { earlier: cmp && cmp.items, drill: drill, panel: panel });
    else if (shape === "rows") renderTable(host, data, ctx, "analytics.rows." + (panel.key || "preview"), panel);
    else if (shape === "matrix") renderMatrix(host, data, viz, drill, panel);
    else host.appendChild(el("p", "anc-err", "Unsupported panel type."));
    renderBaseline(host, panel.baseline, data && data.format);
    renderComparison(host, panel.comparison, data && data.format);
    // A dashboard filter that cannot reach this panel says so (AU7).
    if (panel.filtered && panel.filtered.missed && panel.filtered.missed.length)
      host.appendChild(el("p", "anc-cmp anc-cmp--none", "Not filtered by " + panel.filtered.missed.join(", ")));
  }

  /* "60 · baseline 57 · 5% above", green on the good side, red on the other
   * (AU4). Hidden while a filter is set, in words. */
  function renderBaseline(host, b, format) {
    if (!b) return;
    if (b.hidden) { host.appendChild(el("p", "anc-base anc-base--hidden", b.reason || "No baseline.")); return; }
    var line = el("p", "anc-base anc-base--" + b.side);
    var word = b.diff > 0 ? "above" : b.diff < 0 ? "below" : "on";
    // A spread baseline is a fraction of a count: shown whole, as the figure is.
    var whole = format !== "percent" && Math.abs(b.value) >= 10;
    if (whole) b = Object.assign({}, b, { value: Math.round(b.value), diff: Math.round(b.diff) });
    var amount = b.pct != null ? Math.abs(b.pct).toLocaleString() + "% " : fmtVal(Math.abs(b.diff), format) + " ";
    line.textContent = fmtVal(b.figure, format) + " · baseline " + fmtVal(b.value, format) + " · " +
      (b.diff === 0 ? "on the baseline" : amount + word);
    line.title = (b.higherIsBetter ? "Higher is better." : "Lower is better.") +
      (b.asWritten ? " The baseline is the figure as written for the period." :
        " The baseline is the yearly figure spread over the days of the range.");
    line.tabIndex = 0;
    host.appendChild(line);
  }

  window.CBMCharts = { renderPanel: renderPanel, renderLines: renderLines, PALETTE: PALETTE };
})();
