/* CBMGridBar — the one toolbar and the one filter panel of every grid
 * (UI-STANDARDS.md UI-5, UI-31, UI-38; prds/grid-standard-plan.md, Doug's
 * rulings GS1 to GS12 of 12-14-26, and prds/137-filter-consistency-plan.md,
 * his rulings FC1 to FC5 of 12-15-26, which replace GS6).
 *
 * A page DECLARES its grid's filters as data and writes no filter control,
 * count line, label, Clear button, Options menu or "nothing found" message of
 * its own. It asks for the toolbar through the shared grid:
 *
 *   var grid = CBMGrid.enhance(table, {
 *     key: "news.items",                     // the member's memory, as before
 *     toolbar: {
 *       host: element,                       // an empty element above the grid
 *       noun: "item|items",
 *       server: false,                       // true: the server filters and counts
 *       search: true,                        // or false, or { placeholder, pause }
 *       text: function (row) { return "…"; },// what the search reads of a data row
 *       filters: [ …one spec per filter, below… ],
 *       actions: element,                    // the page's own buttons, as today
 *       menu: { label: "Other Actions", id: "actionsBtn",      // the page's Other Actions
 *               items: function () { return [{ label, run, line, danger }]; } },
 *       options: function () { return [{ label, run, ticked }]; },  // the grid's own choices
 *       empty: "No news yet. Choose Create to write the first item.",
 *       address: { status: "Draft" },        // optional: the address's values, when
 *                                            // the page keeps them somewhere unusual
 *       onChange: function (view) { … },     // redraw (browser) or reload (server)
 *     },
 *   });
 *   var bar = grid.bar;
 *   bar.ready.then(firstLoad);    // the member's remembered view is in place
 *   bar.test(row)                 // browser: does this data row pass filters and search
 *   bar.params()                  // server: the filters as query parameters
 *   bar.view()                    // { filters: {key: value}, search: "…", words: […] }
 *   bar.drawn({ shown, total, tbody })   // after the rows are drawn: the label, the
 *                                 // count, the highlighting, nothing found
 *   bar.visit(key, value)         // set a filter for this visit only (below)
 *
 * A filter set for this visit only. A page that chooses where the member lands,
 * such as Event Administration opening on Needs review while an event waits,
 * sets the filter with bar.visit; the member's remembered choice is kept. It is
 * the address's rule (GS9) called from script, with one difference: a save of
 * any other change still writes the remembered value for that filter, until the
 * member changes that filter, Clear or Show everything themselves. It repaints
 * the toolbar and an open panel but does not call onChange, so call it before
 * the page draws its rows, or draw after it:
 *
 *   await grid.bar.ready;
 *   if (events.some(needsReview)) grid.bar.visit("show", "review");
 *   draw();
 *
 * One spec per filter:
 *   { key: "status",              // its name in the memory and in the address
 *     label: "Status",            // plain words; this is what "Filtered by:" names
 *     kind: "several",            // several | one | steps | typed: what the
 *                                 // filter IS, never how it looks (below)
 *     was: "one",                 // #139: this several-value filter took one value
 *                                 // before; read as one value while the setting
 *                                 // FILTER_SEVERAL is off (below)
 *     why: "yes-no",              // #139: why a `one` filter keeps one value:
 *                                 // yes-no | steps | one-choice. The toolbar reads
 *                                 // nothing from it; it is there for the reader
 *     options: ["Draft", …]       // fixed; or [{value, label}]; or a function
 *                                 // returning either (from the rows); or
 *     load: function () { return fetch(…).then(…); },   // from the server
 *     start: ["Draft", "Published"],   // the starting view (GS5); omit for none
 *     field: "status",            // browser: the row's value to compare, or
 *     test: function (row, value) { return true; },     // the page's own test
 *     param: "status",            // server: the query parameter's name, or
 *     param: function (value, range) { return { arrivedFrom: range.from }; },
 *     dates: true,                // steps: the standard date steps, tested on `field`
 *     placeholder: "44102 or Lakewood",     // typed: the hint inside the empty box
 *     keep: function (value) { return "From 2026-01-01"; },  // names a value no
 *                                 // list holds (an address's custom date)
 *     when: function () { return true; },   // offered right now (a CRM feature)
 *     none: function (value) { return "…"; },   // nothing found while this filter
 *                                 // is on: why, in words, in place of "No … match";
 *                                 // "" for the usual line (#154)
 *     notSet: function () { return true; }, // "Not set" is offered right now (below);
 *                                 // false: never offered for this filter
 *     address: "app" }            // its name in the address when not `key`
 *
 * The kinds say what a filter is: several — several values may be chosen;
 * one — only one value makes sense, a Yes or No question included; steps — one
 * step for a date or a number, never two typed dates or a typed number; typed —
 * a typed box, only for a value no list could hold. A page never declares a
 * look: there is no `long` kind and no `wide`, `any` or `many`, and a test
 * fails on a page script that writes one. The "no filter" choice reads "Any"
 * on every grid.
 *
 * What the member sees (GS1 to GS12): one toolbar, in one order — Filter,
 * Clear, the label and the count, the search with its own Clear, the page's
 * own actions, and one drop-down at the right end — and nothing below the grid.
 * That drop-down is the page's Other Actions ▾ where it declares one, with the
 * grid's own choices (the page's, then Clear sort and Reset columns) as a
 * group at its foot under a ruled line; otherwise Options ▾, holding only
 * those choices (GS10). A page never builds the merged menu itself.
 * Filter opens one panel, in the page, under the toolbar. The grid updates as
 * choices change; there is no Apply. Clear returns to the starting view every
 * time and never shows a message (GS11). The label names what is
 * filtered and never the values. The member's filters, sort and widths are
 * remembered on the server whatever the UI switches say; every visit starts
 * with an empty search; values in the page's address replace the remembered
 * filters for that visit.
 *
 * The two forms of the panel (#137, rulings FC1 to FC5; UI-31). On every
 * system, with no setting, the panel is drawn in ONE form, chosen here by
 * counting when the panel opens, never by the page:
 *   the open form — the list filters together offer 30 choices or fewer and
 *     no one filter offers more than 15: every choice is on the panel, each
 *     filter a column, its choices running down (two columns above 8);
 *   the closed form — every other grid: each filter is one box that says what
 *     is chosen ("Any", the values in words, "3 chosen") and opens its list
 *     under it (a narrowing box and a scrolling list above 12 choices).
 * In both, a filter that takes several values is tick boxes and a filter that
 * takes one value, steps included, is round buttons with "Any" first. "Any"
 * is not counted, a typed box is not counted and is drawn the same in both
 * forms, and a filter left out because it has nothing to choose (FC5) is not
 * counted; it stays while it holds a remembered choice, so that it can be
 * turned off. A member's remembered filters are keyed by `key` and hold the
 * values alone, so a choice remembered under the drawing before #137 loads
 * unchanged.
 *
 * "Not set" (ruling FC4). A list filter offers one more choice, "Not set",
 * last in its list, while some record's value for it is blank; it finds those
 * records, and it counts toward the rule above. Its value is
 * CBMGridBar.NOT_SET, one reserved value that is never a record's own value,
 * so a real choice named "Not set" stays a different choice.
 *   - A filter the browser tests by `field` gets it by itself: the toolbar
 *     looks at every row the page tests (bar.test) and offers the choice from
 *     the next bar.drawn while a row's value is empty.
 *   - A filter with its own `test`, and a filter the server answers, gets it
 *     by declaration: `notSet` (true, or a function asked each time), or
 *     bar.setNotSet(key, true) once the server has said some record is blank;
 *     bar.askNotSet(key, ask) asks the server through the page's own list
 *     read and sets it.
 *     The page's `test`, or the server, receives CBMGridBar.NOT_SET as the
 *     value (alone, or among the values of a several-value filter).
 * A filter that holds "Not set" keeps the choice while no record is blank, so
 * it can be turned off.
 *
 * Filters that take several values (#139, rulings FM1 to FM4;
 * prds/139-filter-multi-select-plan.md), behind the setting FILTER_SEVERAL.
 * A filter that chooses from a list takes several values; ticked choices mean
 * "any of these". A page converts a one-value filter by declaring it
 * kind: "several" and marking what it was:
 *
 *   { key: "kind", label: "Kind", kind: "several", was: "one", … }
 *
 * THE MARK. `was: "one"` is read only on a filter of kind "several", and only
 * to answer one question: is the setting on? The setting reaches the page as
 * the body class `cbm-filter-several` (core/branding.py), read once when the
 * grid's toolbar is made.
 *   - Setting OFF: the marked filter is in every way a filter of kind "one",
 *     exactly as before #139: round buttons with "Any" first, one text as its
 *     value, one text in the memory and in bar.params().
 *   - Setting ON: the marked filter is a filter of kind "several": tick boxes,
 *     a list as its value. Nothing ticked, or every box ticked, is no filter.
 * A filter with no mark is untouched by the setting. A marked filter's `start`
 * is written as ONE value (a text, or a list of one), so the grid opens the
 * same in both states: one round button on, or one box ticked.
 *
 * WHAT A PAGE RECEIVES for a marked filter, in its own `test(row, value)`, in
 * a `param(value)` function, in bar.get(key), bar.view().filters[key] and
 * bar.params():
 *   - setting off: one text, such as "Fixed". Never a list.
 *   - setting on: the list of ticked values, such as ["open", "Fixed"]. Never
 *     one text.
 * A `test` and a `param` function are called only while the filter is on, so
 * neither ever receives "" or an empty list. The test is called once for each
 * row with the WHOLE list, never once for each value: a test written for one
 * text, such as `row.status === value`, fails silently on a list. So a page
 * never reads the value directly. It calls one of the two helpers:
 *
 *   CBMGridBar.listOf(value)  ->  a list of texts, whatever it was given
 *       "Fixed" -> ["Fixed"]     ["open", "Fixed"] -> ["open", "Fixed"]
 *       "", null, undefined, [] -> []     (blank entries are dropped)
 *   CBMGridBar.query(params, more…)  ->  a URLSearchParams
 *       Each argument is an object of name -> text or list. A list is sent as
 *       a REPEATED name, one for each value, never joined by commas, so a
 *       value that holds a comma stays whole. null, undefined and "" are left
 *       out. Use it in place of `new URLSearchParams(bar.params())` and of
 *       any joining by hand.
 *       CBMGridBar.query({ kind: ["Problem", "Idea"], batch: "Spring, 2026", q: "" })
 *         .toString()  ->  "kind=Problem&kind=Idea&batch=Spring%2C+2026"
 *   bar.query(more…)  ->  CBMGridBar.query(bar.params(), more…)
 *
 * WORKED EXAMPLE, a filter the browser applies. By `field`, the mark alone is
 * the whole change (the toolbar compares the row's value with one text or
 * with any of the list):
 *
 *   { key: "kind", label: "Kind", kind: "several", was: "one",
 *     options: ["Problem", "Idea"], field: "kind" }
 *
 * By the page's own `test`, the test passes a row that fits ANY ticked choice,
 * and takes one text as well as a list, so it is right in both states:
 *
 *   { key: "status", label: "Status", kind: "several", was: "one",
 *     options: [{ value: "open", label: "Open" }, { value: "New", label: "New" },
 *               { value: "Fixed", label: "Fixed" }],
 *     test: function (row, value) {
 *       return CBMGridBar.listOf(value).some(function (v) {
 *         return v === "open" ? !row.closed : row.status === v;   // a group, or a value
 *       });
 *     } }
 *
 * WORKED EXAMPLE, a filter the server applies. The declaration names the
 * parameter; the page's request is built by the helper; the server reads the
 * name once or several times alike (in FastAPI,
 * `category: list[str] = Query(default=[])`) and applies "one of":
 *
 *   { key: "category", label: "Category", kind: "several", was: "one",
 *     param: "category", load: loadCategories }
 *
 *   function listUrl(offset) {
 *     return "/api/templates?" + grid.bar.query({
 *       q: grid.bar.view().search, offset: offset, limit: 200 }).toString();
 *   }
 *   // off, Category "News":             category=News&offset=0&limit=200
 *   // on, "News" and "Events, 2027":    category=News&category=Events%2C+2027&offset=0&limit=200
 *
 * A `param` function does the same with the list:
 *     param: function (value) { return { reach: CBMGridBar.listOf(value) }; }
 * The toolbar itself sends nothing to a server: bar.params() is an object,
 * and a list in it reaches the server only through CBMGridBar.query.
 *
 * THE MEMORY AND THE ADDRESS need no conversion; either shape loads in either
 * state:
 *   - a remembered single text, "Fixed": off, the round button Fixed; on,
 *     the one ticked box Fixed;
 *   - a remembered list, ["New", "Fixed"]: on, both boxes ticked; off, its
 *     first value, the round button New;
 *   - an address that names the filter once, ?kind=Idea: off, "Idea"; on,
 *     ["Idea"]. For a marked filter the one text is ONE value and is never
 *     split at commas (?batch=Spring%2C+2026 is the batch "Spring, 2026"). A
 *     several-value filter with no mark still reads ?status=A,C as two values,
 *     as before #139;
 *   - an address that repeats the name, ?kind=Problem&kind=Idea
 *     (CBMGridBar.addressValues gives a list): on, both; off, the first.
 * A value outside a fixed list is dropped, as for every filter.
 *
 * In a test under node the setting is on when the stand-in document's body
 * has the class: `document.body.className = "cbm-filter-several"` before the
 * toolbar or the model is made. Task 7 of the plan removes the setting and
 * the marks; `listOf` and `query` stay.
 *
 * The pure part (model, names, countLine, dateRange, formOf, boxWords, listOf,
 * query) runs under node. */
(function (root) {
  "use strict";

  // --- pure helpers (no DOM; tested under node) ---------------------------------

  var DATE_STEPS = [
    { value: "7", label: "Last 7 days" }, { value: "30", label: "Last 30 days" },
    { value: "90", label: "Last 90 days" }, { value: "year", label: "This year" },
  ];

  function fold(s) {
    return String(s == null ? "" : s).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  }
  function wordsOf(q) { return fold(q).split(/\s+/).filter(Boolean); }
  function textMatches(text, words) {
    var t = fold(text);
    return words.every(function (w) { return t.indexOf(w) >= 0; });
  }
  function num(n) { return Number(n).toLocaleString("en-US"); }
  function plural(n, noun) {
    var word = String(noun || "row|rows").split("|");
    return num(n) + " " + (n === 1 ? word[0] : (word[1] || word[0] + "s"));
  }
  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function dayOf(d) { return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); }

  /* A date step as a range of local days, both ends included: "30" is the
   * last 30 days up to today, "year" is this calendar year. */
  function dateRange(step, today) {
    var now = today ? new Date(today.getTime()) : new Date();
    if (step === "year") return { from: now.getFullYear() + "-01-01", to: now.getFullYear() + "-12-31" };
    var n = parseInt(step, 10);
    if (!n || n < 0) return null;
    var from = new Date(now.getFullYear(), now.getMonth(), now.getDate() - n);
    return { from: dayOf(from), to: dayOf(now) };
  }
  /* The local day of a row's date: a day as written, or a CRM stamp
   * ("2026-12-09 19:30:00", UTC) turned to the member's own day. */
  function localDay(v) {
    if (!v) return "";
    if (v instanceof Date) return isNaN(v) ? "" : dayOf(v);
    var s = String(v);
    if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s;
    var d = new Date(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}/.test(s) ? s.replace(" ", "T") + "Z" : s);
    return isNaN(d) ? "" : dayOf(d);
  }

  /* "Status, Audience", or the first three then "and N more" (GS4). */
  function names(labels) {
    if (labels.length <= 3) return labels.join(", ");
    return labels.slice(0, 3).join(", ") + " and " + (labels.length - 3) + " more";
  }

  /* The label and the count (GS4). o: {shown, total, noun, names: [labels of
   * the filters that are on], searching}. Nothing hidden: "184 items". Rows
   * hidden by filters: "Filtered by: Status, Audience · 12 of 184 items". A
   * search alone is said the way UI-31 words it: "12 of 184 items, filtered".
   * total null: the whole list's size is not known yet. */
  function countLine(o) {
    var shown = o.shown || 0, total = o.total, on = o.names || [];
    if (total == null) {
      return (on.length ? "Filtered by: " + names(on) + " · " : "") + plural(shown, o.noun);
    }
    if (!total && !shown) return "";
    if (shown >= total) return plural(total, o.noun);
    var count = num(shown) + " of " + plural(total, o.noun);
    if (on.length) return "Filtered by: " + names(on) + " · " + count;
    return o.searching ? count + ", filtered" : count;
  }

  // --- filters that take several values (#139; the header says it in full) -----

  /* The body class the setting FILTER_SEVERAL puts on a staff page
   * (core/branding.py). */
  var SEVERAL_CLASS = "cbm-filter-several";
  function severalOn() {
    var body = root.document && root.document.body;
    return !!(body && body.classList && body.classList.contains(SEVERAL_CLASS));
  }
  /* A several-value filter that took one value before #139 (`was: "one"`). */
  function marked(f) { return f.kind === "several" && f.was === "one"; }
  /* Whether a filter takes several values NOW. A marked filter does only
   * while the setting is on; a model pins the answer when it is made
   * (`_several`), so a filter never changes shape under a page. */
  function isMany(f) {
    if (f.kind !== "several") return false;
    if (f.was !== "one") return true;
    return f._several === undefined ? severalOn() : f._several;
  }
  /* A filter's value as a list of texts, whatever shape it has: one text
   * (the setting off) or a list (the setting on). Blank entries are dropped. */
  function listOf(value) {
    return (Array.isArray(value) ? value : [value]).filter(function (x) {
      return x != null && typeof x !== "object" && String(x) !== "";
    }).map(String);
  }
  /* A request's query from objects of name -> text or list. A list is a
   * repeated name, one for each value, never joined by commas, so a value
   * that holds a comma stays whole. null, undefined and "" are left out. */
  function query() {
    var qs = new root.URLSearchParams();
    Array.prototype.forEach.call(arguments, function (params) {
      Object.keys(params || {}).forEach(function (name) {
        var v = params[name];
        (Array.isArray(v) ? v : [v]).forEach(function (x) {
          if (x == null || String(x) === "") return;
          qs.append(name, String(x));
        });
      });
    });
    return qs;
  }
  function pairs(list) {
    return (list || []).map(function (o) {
      if (o && typeof o === "object") return { value: String(o.value), label: String(o.label == null ? o.value : o.label) };
      return { value: String(o), label: String(o) };
    });
  }
  /* A filter's own choices now: set by the server (load / setOptions), given
   * fixed, worked out by the page's function, or the standard date steps. */
  function realOptions(f) {
    if (f._options) return f._options;
    if (typeof f.options === "function") return pairs(f.options());
    if (f.options) return pairs(f.options);
    if (f.kind === "steps" && f.dates) return DATE_STEPS;
    return [];
  }

  // --- "Not set" (#137, ruling FC4) ---------------------------------------------

  /* The one reserved value of the "Not set" choice. It is never a record's
   * own value: a real choice named "Not set" has the value "Not set". */
  var NOT_SET = "__cbm_not_set__";
  /* Whether a filter may ever hold "Not set": the page did not refuse it,
   * and the filter chooses from a list. A list of steps takes it only by
   * declaration. */
  function mayBeBlank(f) {
    if (f.notSet === false) return false;
    if (f.kind === "several" || f.kind === "one") return true;
    return f.kind === "steps" && !f.dates && !!f.notSet;
  }
  /* A filter the toolbar watches by itself: the browser compares the row's
   * `field`, and the page declared nothing about blanks. */
  function watched(f) {
    return mayBeBlank(f) && f.field != null && !f.test && f.notSet === undefined && f.kind !== "steps";
  }
  /* Whether "Not set" is offered now: the page's declaration, else what the
   * toolbar saw in the rows or was told by the page (`_blank`). */
  function blankOffered(f) {
    if (!mayBeBlank(f)) return false;
    if (typeof f.notSet === "function") { try { return !!f.notSet(); } catch (_) { return false; } }
    return f.notSet === true || !!f._blank;
  }
  /* A row's value is blank: nothing, an empty text, an empty list. */
  function isBlank(rv) {
    return (Array.isArray(rv) ? rv : [rv]).every(function (x) { return String(x == null ? "" : x).trim() === ""; });
  }
  /* The choice itself. Where a real choice already reads "Not set", this one
   * says what it is, so the two can be told apart. */
  function notSetChoice(real) {
    var taken = real.some(function (o) { return fold(o.label).trim() === "not set"; });
    return { value: NOT_SET, label: taken ? "Not set (blank)" : "Not set" };
  }
  /* A filter's choices now, "Not set" last while it is offered. */
  function optionsOf(f) {
    var real = realOptions(f);
    return blankOffered(f) ? real.filter(function (o) { return o.value !== NOT_SET; }).concat([notSetChoice(real)]) : real;
  }
  /* A fixed list written into the declaration: a value outside it is never
   * accepted. */
  function fixedOptions(f) {
    return Array.isArray(f.options) || (f.kind === "steps" && f.dates && !f.options);
  }
  /* Whether every choice is known: a fixed list, or one the server gave.
   * A list worked out from the rows on screen is not. */
  function completeOptions(f) { return fixedOptions(f) || !!(f._options && f._options.length); }
  /* A value made safe for its filter: the right shape, and — where the
   * choices are a fixed list — only values the list holds, so an old stored
   * value or a mistyped address does no harm. */
  function normalize(f, v) {
    var opts = optionsOf(f), known = opts.map(function (o) { return o.value; });
    var strict = fixedOptions(f) && known.length > 0;
    function ok(x) {
      // "Not set" is kept wherever the filter may hold it, also while no
      // record is blank; a filter that never takes it drops it.
      if (x === NOT_SET) return mayBeBlank(f);
      return !strict || known.indexOf(x) >= 0 || !!(f.keep && f.keep(x));
    }
    if (isMany(f)) {
      var list = Array.isArray(v) ? v : (v == null || v === "" ? [] : [v]);
      var seen = {};
      return list.map(String).filter(function (x) {
        if (!x || seen[x] || !ok(x)) return false;
        seen[x] = true; return true;
      });
    }
    if (Array.isArray(v)) v = v[0];
    if (v == null || typeof v === "object") return "";
    v = String(v);
    if (f.kind === "typed") return v.slice(0, 200);
    return ok(v) ? v : "";
  }
  /* A filter is on when its value narrows the list. Several: nothing ticked
   * and every box ticked both mean "no filter". */
  function isActive(f, v) {
    if (isMany(f)) {
      if (!v || !v.length) return false;
      var opts = optionsOf(f);
      if (completeOptions(f) && opts.length && opts.every(function (o) { return v.indexOf(o.value) >= 0; })) return false;
      return true;
    }
    return String(v == null ? "" : v).trim() !== "";
  }
  function same(f, a, b) {
    if (!isMany(f)) return String(a || "").trim() === String(b || "").trim();
    var x = isActive(f, a) ? a.slice().sort() : [], y = isActive(f, b) ? b.slice().sort() : [];
    return x.join("\u0001") === y.join("\u0001");
  }
  function clone(v) { return Array.isArray(v) ? v.slice() : v; }

  // --- the two forms of a panel (#137, rulings FC1 to FC5) ----------------------

  /* The numbers of the rule. total, one: the open form holds 30 choices or
   * fewer in all and 15 or fewer in any one filter (FC2). columns: an open
   * filter with more than 8 choices runs down two columns. narrow: a closed
   * filter's list with more than 12 choices has the narrowing box and
   * scrolls. words: the letters a closed box is taken to hold where the page
   * cannot be measured. */
  var FORM = { total: 30, one: 15, columns: 8, narrow: 12, words: 24 };

  /* The choices a list filter shows, "Any" left out: its own, then any value
   * it holds that its list does not (an address's own, a remembered one). */
  function choicesOf(f, v) {
    var real = realOptions(f), out = real.filter(function (o) { return o.value !== NOT_SET; });
    var held = isMany(f) ? (Array.isArray(v) ? v : []) : [String(v == null ? "" : v)];
    held.forEach(function (x) {
      if (x && x !== NOT_SET && !out.some(function (o) { return o.value === x; })) out.push({ value: x, label: (f.keep && f.keep(x)) || x });
    });
    // "Not set" is the last choice (FC4): while some record is blank, and
    // while the filter holds it, so that it can be turned off.
    if (blankOffered(f) || (mayBeBlank(f) && held.indexOf(NOT_SET) >= 0)) out.push(notSetChoice(real));
    return out;
  }
  /* The form of a panel (FC2): "open" when the list filters together offer
   * 30 choices or fewer and no one of them more than 15, else "closed".
   * `filters` are the filters the panel shows; a typed box is not counted. */
  function formOf(filters, values) {
    var total = 0, most = 0;
    (filters || []).forEach(function (f) {
      if (f.kind === "typed") return;
      var n = 0;
      try { n = choicesOf(f, (values || {})[f.key]).length; } catch (_) { n = 0; }
      total += n;
      if (n > most) most = n;
    });
    return total <= FORM.total && most <= FORM.one ? "open" : "closed";
  }
  /* What a closed filter's box says: "Any" with nothing chosen, the chosen
   * values in words while they fit, "3 chosen" beyond that. One value is
   * always said in words. fits(text) answers whether the box holds the text. */
  function boxWords(labels, fits) {
    if (!labels || !labels.length) return "Any";
    if (labels.length === 1) return labels[0];
    var all = labels.join(", ");
    return (fits ? fits(all) : all.length <= FORM.words) ? all : labels.length + " chosen";
  }
  /* The labels of what a filter holds, in the order of its list. */
  function chosenLabels(f, v) {
    var held = isMany(f) ? (Array.isArray(v) ? v : []) : (v ? [String(v)] : []);
    return choicesOf(f, v).filter(function (o) { return held.indexOf(o.value) >= 0; })
      .map(function (o) { return o.label; });
  }

  /* The filters' state and rules, with no document: every toolbar has one. */
  function model(filters, today) {
    var values = {}, search = "";
    // What the rows a page tests say about blanks (FC4), until m.swept.
    var pending = {}, tested = 0;
    // #139: whether a marked filter takes several values is settled here,
    // once, for this model's life.
    filters.forEach(function (f) { if (marked(f)) f._several = severalOn(); });
    function offered(f) { return !f.when || !!f.when(); }
    function startOf(f) { return f.start === undefined ? (isMany(f) ? [] : "") : normalize(f, f.start); }
    function emptyOf(f) { return isMany(f) ? [] : ""; }
    function reset() { filters.forEach(function (f) { values[f.key] = startOf(f); }); }
    reset();
    var m = {
      filters: filters,
      get: function (key) { return clone(values[key]); },
      set: function (key, v) {
        var f = m.filter(key);
        if (f) values[key] = normalize(f, v);
      },
      filter: function (key) { return filters.filter(function (f) { return f.key === key; })[0] || null; },
      values: function () { var out = {}; filters.forEach(function (f) { out[f.key] = clone(values[f.key]); }); return out; },
      search: function (q) { if (q !== undefined) search = String(q || ""); return search; },
      words: function () { return wordsOf(search); },
      offered: offered,
      hasStart: function () { return filters.some(function (f) { return f.start !== undefined && isActive(f, startOf(f)); }); },
      /* Clear (GS3): back to the starting view, with an empty search. */
      clear: function () { reset(); search = ""; },
      clearFilters: function () { reset(); },
      /* Show everything (GS5): no filter at all. A several-choice filter
       * that opens narrowed shows every box ticked, so the member sees what
       * changed; every other filter goes back to its "no filter" choice. */
      showEverything: function () {
        filters.forEach(function (f) {
          var all = f.start !== undefined && isMany(f) && completeOptions(f);
          values[f.key] = all ? optionsOf(f).map(function (o) { return o.value; }) : emptyOf(f);
        });
        search = "";
      },
      atStart: function () {
        return !search.trim() && filters.every(function (f) { return same(f, values[f.key], startOf(f)); });
      },
      filtersAtStart: function () { return filters.every(function (f) { return same(f, values[f.key], startOf(f)); }); },
      /* The filters that are on, in the order they were declared. */
      active: function () { return filters.filter(function (f) { return offered(f) && isActive(f, values[f.key]); }); },
      names: function () { return m.active().map(function (f) { return f.label; }); },
      range: function (f) { return f.kind === "steps" && f.dates ? dateRange(values[f.key], today) : null; },
      /* Browser: does this data row pass every filter that is on? */
      passes: function (row) {
        // The rows a page tests say whether a watched filter has a blank
        // record (FC4); m.swept, at the next drawing, takes the answer.
        tested++;
        filters.forEach(function (f) {
          if (pending[f.key] || !watched(f)) return;
          if (isBlank(typeof f.field === "function" ? f.field(row) : row[f.field])) pending[f.key] = true;
        });
        return m.active().every(function (f) {
          var v = values[f.key];
          if (f.test) return !!f.test(row, clone(v), m.range(f));
          if (f.field == null) return true;
          var rv = typeof f.field === "function" ? f.field(row) : row[f.field];
          if (f.kind === "steps" && f.dates) {
            var r = m.range(f), day = localDay(rv);
            return !r || (!!day && day >= r.from && day <= r.to);
          }
          if (f.kind === "typed") return fold(rv).indexOf(fold(v).trim()) >= 0;
          var have = (Array.isArray(rv) ? rv : [rv]).map(function (x) { return String(x == null ? "" : x); });
          if (isMany(f)) return have.some(function (x) { return v.indexOf(x) >= 0; }) || (v.indexOf(NOT_SET) >= 0 && isBlank(rv));
          return String(v) === NOT_SET ? isBlank(rv) : have.indexOf(String(v)) >= 0;
        });
      },
      /* The rows were drawn: each watched filter offers "Not set" while a row
       * tested since the last drawing was blank. With no row tested the
       * answer stands, unless the list is empty (total 0). True when a
       * filter's choices changed. */
      swept: function (total) {
        var changed = false;
        if (tested || total === 0) {
          filters.forEach(function (f) {
            if (!watched(f)) return;
            var blank = !!pending[f.key];
            if (!!f._blank !== blank) changed = true;
            f._blank = blank;
          });
        }
        pending = {}; tested = 0;
        return changed;
      },
      /* The page says whether some record is blank for a filter it tests
       * itself or the server answers. True when the choice came or went. */
      setBlank: function (key, on) {
        var f = m.filter(key);
        if (!f || !!f._blank === !!on) return false;
        f._blank = !!on;
        return true;
      },
      /* Browser: the row passes the filters, and its text holds every word
       * of the search. */
      test: function (row, text) {
        if (!m.passes(row)) return false;
        var w = m.words();
        return !w.length || text == null || textMatches(text, w);
      },
      /* Server: the filters that are on, as an object of parameter name ->
       * value. A several-value filter's value is a list. The toolbar sends
       * nothing itself: the page builds its request with CBMGridBar.query,
       * which repeats the name once for each value of a list. */
      params: function () {
        var out = {};
        m.active().forEach(function (f) {
          var v = clone(values[f.key]), add = null;
          if (typeof f.param === "function") add = f.param(v, m.range(f));
          else if (f.param) { add = {}; add[f.param] = typeof v === "string" ? v.trim() : v; }
          Object.keys(add || {}).forEach(function (k) { if (add[k] != null && add[k] !== "") out[k] = add[k]; });
        });
        return out;
      },
      /* The member's memory (GS9). The mark `bar` tells this shape from the
       * shapes pages stored before the toolbar: those are ignored. */
      toMemory: function () { return { bar: 1, values: m.values() }; },
      fromMemory: function (mem) {
        if (!mem || mem.bar !== 1 || !mem.values || typeof mem.values !== "object") return false;
        filters.forEach(function (f) {
          if (Object.prototype.hasOwnProperty.call(mem.values, f.key)) values[f.key] = normalize(f, mem.values[f.key]);
        });
        return true;
      },
      /* The address (UI-31): its values replace the remembered filters for
       * this visit. A filter the address does not name is at its start. */
      fromAddress: function (addr) {
        if (!addr || typeof addr !== "object") return false;
        var named = filters.filter(function (f) {
          var name = f.address === false ? null : (f.address || f.key);
          return name && Object.prototype.hasOwnProperty.call(addr, name) && addr[name] != null && addr[name] !== "";
        });
        if (!named.length) return false;
        reset();
        named.forEach(function (f) {
          var raw = addr[f.address || f.key];
          // One text for a several-value filter is split at commas, as it
          // always was. For a filter that took one value before (#139) the
          // text is one value, so a link to "Spring, 2026" still works;
          // several values arrive as a repeated name (addressValues).
          if (isMany(f) && typeof raw === "string" && !marked(f)) raw = raw.split(",");
          values[f.key] = normalize(f, raw);
        });
        return true;
      },
    };
    return m;
  }

  /* The address's query as an object; a repeated name becomes an array. */
  function addressValues(search) {
    var out = {};
    String(search || "").replace(/^\?/, "").split("&").forEach(function (kv) {
      if (!kv) return;
      var at = kv.indexOf("="), k, v;
      try {
        k = decodeURIComponent((at < 0 ? kv : kv.slice(0, at)).replace(/\+/g, " "));
        v = decodeURIComponent((at < 0 ? "" : kv.slice(at + 1)).replace(/\+/g, " "));
      } catch (_) { return; }
      if (Object.prototype.hasOwnProperty.call(out, k)) out[k] = [].concat(out[k], v);
      else out[k] = v;
    });
    return out;
  }

  // --- the DOM part --------------------------------------------------------------

  var serial = 0;

  function attach(table, opts, grid) {
    var doc = root.document, t = opts.toolbar || {};
    var filters = (t.filters || []).map(function (f) {
      var c = {}; Object.keys(f).forEach(function (k) { c[k] = f[k]; }); return c;
    });
    var m = model(filters);
    var noun = t.noun || opts.noun || table.getAttribute("data-noun") || "row|rows";
    var searchOn = t.search !== false;
    var sOpts = t.search && typeof t.search === "object" ? t.search : {};
    var id = "cbmBar" + (++serial);
    var last = { shown: null, total: null };
    var readyDone = false, addressed = false, readyResolve;
    // Filters set for this visit only (bar.visit): key -> { value, kept },
    // `kept` being the member's remembered value, which every save writes.
    var visiting = {};
    var Drop = root.CBMDropMenu;
    // The form of the panel (#137, FC2): "open" or "closed", chosen each time
    // the panel opens; null until then. `boxes` are the closed form's filters
    // by key, `openKey` the one whose list is open.
    var form = null, formSettled = true, boxes = {}, openKey = null;

    function el(tag, cls, text) {
      var e = doc.createElement(tag);
      if (cls) e.className = cls;
      if (text !== undefined && text !== null) e.textContent = text;
      return e;
    }
    function button(text, cls, run) {
      var b = el("button", "cbm-bar__btn" + (cls ? " " + cls : ""), text);
      b.type = "button";
      if (run) b.addEventListener("click", run);
      return b;
    }
    function say(title, text) {
      if (Drop && Drop.tell) Drop.tell(title, text);
      else if (root.CBMDialog && root.CBMDialog.message) root.CBMDialog.message({ title: title, text: text });
    }
    function nounMany() { var w = String(noun).split("|"); return w[1] || w[0] + "s"; }

    // --- the toolbar (GS1): Filter, Clear, the label and the count, the
    // search with its own Clear, the page's own actions, Options at the end.
    var box = (table.parentNode && table.parentNode.classList.contains("cbm-grid__scroll")) ? table.parentNode : table;
    var host = t.host;
    if (!host) { host = el("div"); box.parentNode.insertBefore(host, box); }
    host.textContent = "";
    host.classList.add("cbm-bar");
    host.setAttribute("role", "group");
    host.setAttribute("aria-label", "List controls");

    var left = el("div", "cbm-bar__left");
    var filterBtn = null, clearBtn = null;
    if (filters.length) {
      filterBtn = button("Filter", "cbm-bar__filter", function () { toggle(); });
      filterBtn.setAttribute("aria-expanded", "false");
      filterBtn.setAttribute("aria-controls", id + "p");
      clearBtn = button("Clear", "cbm-bar__clear", function () { clearAll(clearBtn); });
      clearBtn.setAttribute("aria-label", "Clear the filters");
      left.appendChild(filterBtn); left.appendChild(clearBtn);
    }
    var label = el("span", "cbm-bar__label");
    label.setAttribute("role", "status");
    label.setAttribute("aria-live", "polite");
    left.appendChild(label);
    var selBox = el("span", "cbm-bar__sel"); selBox.hidden = true;
    left.appendChild(selBox);
    host.appendChild(left);

    var searchBox = null, searchTimer = null;
    if (searchOn) {
      var sw = el("div", "cbm-bar__search");
      searchBox = el("input", "cbm-bar__searchbox");
      searchBox.type = "search"; searchBox.autocomplete = "off";
      searchBox.placeholder = sOpts.placeholder || "Search every column";
      searchBox.setAttribute("aria-label", sOpts.placeholder || "Search every column");
      var sClear = button("Clear", "cbm-bar__searchclear", function () { clearSearch(); searchBox.focus(); });
      sClear.setAttribute("aria-label", "Clear the search");
      searchBox.addEventListener("input", function () {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(function () { m.search(searchBox.value); changed(0, "search"); },
          sOpts.pause || (t.server ? 500 : 200));
      });
      searchBox.addEventListener("keydown", function (ev) {
        if (ev.key !== "Enter") return;
        ev.preventDefault(); clearTimeout(searchTimer);
        if (m.search() !== searchBox.value) { m.search(searchBox.value); changed(0, "search"); }
      });
      sw.appendChild(searchBox); sw.appendChild(sClear);
      host.appendChild(sw);
    }

    var actions = el("div", "cbm-bar__actions");
    [].concat(t.actions || []).forEach(function (a) { if (a) actions.appendChild(a); });
    host.appendChild(actions);

    // The one drop-down at the toolbar's right end (GS7, GS10; UI-9, UI-38).
    // A page that declares its Other Actions menu (toolbar.menu) gets that
    // menu, with the grid's own choices as a group at its foot under a ruled
    // line. A page with no such menu gets Options, holding only the grid's
    // choices. Never both.
    var options = null;
    function gridChoices(d, into) {
      (t.options ? t.options() || [] : []).forEach(function (o) {
        Drop.item(d, o.label, o.run, o.ticked, into);
      });
      // A reset to a standard setting acts and says nothing, also when the
      // grid is already there (GS11): its result is on the grid to see. Only
      // a press that cannot act explains itself (UI-8).
      Drop.item(d, "Clear sort", function () {
        if (opts.fixedSort) { say("Clear sort", "This list has one order, which cannot be changed."); return; }
        if (grid.hasSort()) grid.clearSort();
      }, undefined, into);
      Drop.item(d, "Reset columns", function () {
        if (grid.hasWidths()) grid.resetColumns();
      }, undefined, into);
    }
    if (Drop && t.menu) {
      options = Drop.shell(t.menu.label || "Other Actions", id + "o");
      options.wrap.classList.add("cbm-bar__other");
      options.btn.classList.add("cbm-bar__btn");      // Other Actions is a button (UI-9)
      if (t.menu.id) options.btn.id = t.menu.id;
      options.menu.classList.add("cbm-drop__menu--right");
      options.fill = function () {
        options.menu.textContent = "";
        (t.menu.items ? t.menu.items() || [] : []).forEach(function (o) {
          if (o.line) Drop.line(options);
          var b = Drop.item(options, o.label, function () { o.run(options.btn); }, o.ticked);
          if (o.danger) b.classList.add("cbm-drop__item--danger");
        });
        Drop.line(options);
        gridChoices(options, Drop.group(options, "Grid"));
      };
      host.appendChild(options.wrap);
    } else if (Drop) {
      options = Drop.shell("Options", id + "o");
      options.wrap.classList.add("cbm-bar__options");
      options.menu.classList.add("cbm-drop__menu--right");
      options.btn.setAttribute("aria-label", "Options for this list");
      options.fill = function () {
        options.menu.textContent = "";
        gridChoices(options, Drop.group(options, "Grid"));
      };
      host.appendChild(options.wrap);
    }

    // --- the panel (GS2; FC1 to FC5): in the page, under the toolbar. One group
    // per filter; a foot with the count, Clear, Show everything and Close.
    var panel = el("div", "cbm-bar__panel");
    panel.id = id + "p";
    panel.hidden = true;
    panel.setAttribute("role", "group");
    panel.setAttribute("aria-label", "Filters");
    var groups = el("div", "cbm-bar__filters");
    var foot = el("div", "cbm-bar__panelfoot");
    // The toolbar's label is the one announced; this repeats it for the eye.
    var panelCount = el("span", "cbm-bar__panelcount");
    foot.appendChild(panelCount);
    var footBtns = el("div", "cbm-bar__panelbtns");
    var pClear = button("Clear", null, function () { clearAll(pClear); });
    pClear.setAttribute("aria-label", "Clear the filters");
    footBtns.appendChild(pClear);
    var pAll = null;
    if (m.hasStart()) {
      pAll = button("Show everything", null, function () { showEverything(); });
      footBtns.appendChild(pAll);
    }
    footBtns.appendChild(button("Close", "cbm-bar__close", function () { toggle(false); filterBtn.focus(); }));
    foot.appendChild(footBtns);
    panel.appendChild(groups); panel.appendChild(foot);
    host.insertAdjacentElement("afterend", panel);
    panel.addEventListener("keydown", function (ev) {
      if (ev.key !== "Escape") return;
      // An open list closes first; a second Escape closes the panel.
      if (openKey) { ev.stopPropagation(); closeList(true); return; }
      ev.stopPropagation(); toggle(false); filterBtn.focus();
    });
    if (filterBtn) filterBtn.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && !panel.hidden) { ev.stopPropagation(); toggle(false); }
    });

    // Nothing found (UI-29): in the grid's place, never under it.
    var none = el("div", "cbm-bar__none");
    none.hidden = true;
    box.insertAdjacentElement("afterend", none);

    // A filter that is on is marked inside the panel, so twelve can be read
    // at a glance.
    function mark(wrap, f) {
      wrap.classList.toggle("is-on", isActive(f, m.get(f.key)));
      if (boxes[f.key] && boxes[f.key].wrap === wrap) reword(f.key);
    }

    // --- one group per filter, drawn for the panel's form (#137) -------------

    function narrowList(list, text) {
      var w = wordsOf(text);
      Array.prototype.forEach.call(list.children, function (lab) {
        var c = lab.querySelector("input");
        if (!c) return;
        lab.hidden = !!w.length && !c.checked && !textMatches(lab.getAttribute("data-text"), w);
      });
    }
    /* A list filter's choices, the same in both forms: tick boxes where
     * several values may be chosen, round buttons with "Any" first where one
     * makes sense (FC3). onPick runs after a press on a choice. */
    function choiceList(f, wrap, onPick) {
      var many = isMany(f), v = m.get(f.key), name = id + "r" + f.key;
      var choices = choicesOf(f, v);
      var list = el("div", "cbm-bar__choices");
      function row(value, text) {
        var lab = el("label", "cbm-bar__tick");
        var c = el("input");
        c.type = many ? "checkbox" : "radio"; c.value = value;
        if (!many) c.name = name;
        c.checked = many ? v.indexOf(value) >= 0 : String(v || "") === value;
        c.addEventListener("change", function () {
          claim(f.key);
          if (!many) m.set(f.key, value);
          else {
            var cur = m.get(f.key), at = cur.indexOf(value);
            if (c.checked && at < 0) cur.push(value);
            if (!c.checked && at >= 0) cur.splice(at, 1);
            m.set(f.key, cur);
          }
          mark(wrap, f); changed(t.server ? 250 : 0, "filter");
        });
        if (onPick) c.addEventListener("click", function () { onPick(many); });
        lab.appendChild(c); lab.appendChild(el("span", null, text));
        lab.setAttribute("data-text", fold(text));
        list.appendChild(lab);
      }
      if (!many) row("", "Any");
      choices.forEach(function (o) { row(o.value, o.label); });
      if (!choices.length) list.appendChild(el("p", "cbm-bar__nochoice", f._loading ? "Loading…" : "Nothing to choose from yet."));
      return { list: list, count: choices.length, rows: choices.length + (many ? 0 : 1) };
    }
    function typedGroup(f) {
      var wrap = el("label", "cbm-bar__group cbm-bar__group--typed");
      wrap.appendChild(el("span", "cbm-bar__flabel", f.label));
      var ctl = el("input", "cbm-bar__typed");
      ctl.type = "text"; ctl.autocomplete = "off";
      if (f.placeholder) ctl.placeholder = f.placeholder;
      ctl.value = m.get(f.key) || "";
      var timer = null;
      var go = function () {
        clearTimeout(timer);
        if (m.get(f.key) === ctl.value.slice(0, 200)) return;
        claim(f.key); m.set(f.key, ctl.value); mark(wrap, f); changed(0, "filter");
      };
      ctl.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(go, t.server ? 500 : 250); });
      ctl.addEventListener("change", go);
      ctl.addEventListener("keydown", function (ev) { if (ev.key === "Enter") { ev.preventDefault(); go(); } });
      wrap.appendChild(ctl);
      return wrap;
    }
    /* The open form (FC1, FC3): the filter is a column, its label, then its
     * choices running down; more than eight run down two columns. */
    function openGroup(f) {
      var wrap = el("fieldset", "cbm-bar__group");
      wrap.appendChild(el("legend", "cbm-bar__flabel", f.label));
      var c = choiceList(f, wrap, null);
      if (c.count > FORM.columns) {
        c.list.classList.add("cbm-bar__choices--two");
        c.list.style.gridTemplateRows = "repeat(" + Math.ceil(c.rows / 2) + ", auto)";
      }
      wrap.appendChild(c.list);
      return wrap;
    }
    /* The closed form: the filter is one box that says what is chosen; a
     * press opens its list under it. A several-value list stays open while
     * the member ticks; a one-value list closes on the choice. */
    function closedGroup(f) {
      var wrap = el("div", "cbm-bar__group cbm-bar__group--box");
      wrap.setAttribute("role", "group");
      wrap.setAttribute("aria-label", f.label);
      wrap.appendChild(el("span", "cbm-bar__flabel", f.label));
      var box = el("button", "cbm-bar__box");
      box.type = "button";
      var words = el("span", "cbm-bar__boxwords");
      box.appendChild(words);
      box.appendChild(el("span", "cbm-bar__boxcaret", "▾")).setAttribute("aria-hidden", "true");
      box.setAttribute("aria-haspopup", "true");
      box.setAttribute("aria-expanded", "false");
      box.setAttribute("aria-controls", id + "d" + f.key);
      var drop = el("div", "cbm-bar__drop");
      drop.id = id + "d" + f.key;
      drop.hidden = true;
      drop.setAttribute("role", "group");
      drop.setAttribute("aria-label", f.label + " choices");
      var c = choiceList(f, wrap, function (many) { if (!many) closeList(true); });
      var narrow = null;
      if (c.count > FORM.narrow) {
        narrow = el("input", "cbm-bar__narrow");
        narrow.type = "search"; narrow.autocomplete = "off";
        narrow.placeholder = "Type to narrow this list";
        narrow.setAttribute("aria-label", "Narrow the " + f.label + " list");
        narrow.addEventListener("input", function () { narrowList(c.list, narrow.value); });
        drop.appendChild(narrow);
        c.list.classList.add("cbm-bar__choices--scroll");
      }
      drop.appendChild(c.list);
      box.addEventListener("click", function () { if (openKey === f.key) closeList(true); else openList(f.key); });
      // Keyboard as a menu (UI-34): Enter or Space opens (the button's own
      // press), the arrow keys open it and move through it, Enter or Space
      // ticks. An arrow key never chooses by itself.
      box.addEventListener("keydown", function (ev) {
        if (ev.key !== "ArrowDown" && ev.key !== "ArrowUp") return;
        ev.preventDefault();
        if (openKey !== f.key) openList(f.key);
      });
      drop.addEventListener("keydown", function (ev) {
        var at = ev.target;
        if (ev.key === "Enter") {
          ev.preventDefault();
          if (at !== narrow && at.click) at.click();
          return;
        }
        if (ev.key !== "ArrowDown" && ev.key !== "ArrowUp") return;
        ev.preventDefault();
        var stops = Array.prototype.filter.call(drop.querySelectorAll("input"), function (i) {
          return i === narrow || !(i.parentNode && i.parentNode.hidden);
        });
        var i = stops.indexOf(at);
        var next = ev.key === "ArrowDown" ? (stops[i + 1] || stops[0]) : (stops[i - 1] || stops[stops.length - 1]);
        if (next) next.focus();
      });
      // The keyboard leaving the filter closes its list.
      wrap.addEventListener("focusout", function (ev) {
        if (openKey === f.key && ev.relatedTarget && !wrap.contains(ev.relatedTarget)) closeList(false);
      });
      wrap.appendChild(box); wrap.appendChild(drop);
      boxes[f.key] = { f: f, wrap: wrap, box: box, words: words, drop: drop, list: c.list, narrow: narrow };
      return wrap;
    }
    /* The box's words: measured where the page is laid out, else by length. */
    function reword(key) {
      var b = boxes[key]; if (!b) return;
      var labels = chosenLabels(b.f, m.get(key));
      var text = boxWords(labels, function (all) {
        b.words.textContent = all;
        if (!b.words.clientWidth) return all.length <= FORM.words;
        return b.words.scrollWidth <= b.words.clientWidth;
      });
      b.words.textContent = text;
      var full = labels.join(", ");
      if (full && full !== text) b.box.setAttribute("title", full); else b.box.removeAttribute("title");
      b.box.setAttribute("aria-label", b.f.label + ": " + (full || "Any"));
    }
    function rewordAll() { Object.keys(boxes).forEach(reword); }
    function closeList(toBox) {
      var b = openKey && boxes[openKey];
      openKey = null;
      if (!b) return;
      b.drop.hidden = true;
      b.box.setAttribute("aria-expanded", "false");
      b.wrap.classList.remove("is-open");
      if (b.narrow && b.narrow.value) { b.narrow.value = ""; narrowList(b.list, ""); }
      if (toBox) b.box.focus();
    }
    /* One list open at a time. The keyboard moves into the list: to its
     * narrowing box, else to the choice that is on, else to the first. */
    function openList(key, quiet) {
      if (openKey && openKey !== key) closeList(false);
      var b = boxes[key]; if (!b) return;
      openKey = key;
      b.drop.hidden = false;
      b.box.setAttribute("aria-expanded", "true");
      b.wrap.classList.add("is-open");
      if (quiet) return;
      if (b.drop.scrollIntoView) b.drop.scrollIntoView({ block: "nearest" });
      var ins = Array.prototype.slice.call(b.list.querySelectorAll("input"));
      var first = b.narrow || ins.filter(function (i) { return i.checked; })[0] || ins[0];
      if (first) first.focus();
    }
    // A press outside an open list closes it.
    doc.addEventListener("click", function (ev) {
      var b = openKey && boxes[openKey];
      if (b && !b.wrap.contains(ev.target)) closeList(false);
    });
    // A window that changes width changes what a box can say in words.
    if (root.addEventListener) root.addEventListener("resize", function () { if (form === "closed" && !panel.hidden) rewordAll(); });
    function chooseForm() {
      var shown = filters.filter(usable);
      form = formOf(shown, m.values());
      formSettled = !shown.some(function (f) { return f._loading; });
    }
    /* The panel drawn in its one form. The keyboard, an open list, what was
     * typed into its narrowing box and how far it was scrolled are kept. */
    function drawForms() {
      // A list that was still loading when the panel opened has arrived: the
      // count is taken again, once every list is in.
      if (!formSettled) chooseForm();
      var a = doc.activeElement, held = null, was = openKey && boxes[openKey];
      if (a && groups.contains(a)) {
        var g = a.closest("[data-filter]");
        held = g ? { key: g.getAttribute("data-filter"), value: a.value, type: a.type, box: a.classList.contains("cbm-bar__box") } : null;
      }
      var open = was ? { key: openKey, narrow: was.narrow ? was.narrow.value : "", top: was.list.scrollTop || 0 } : null;
      panel.classList.toggle("cbm-bar__panel--open", form === "open");
      panel.classList.toggle("cbm-bar__panel--closed", form === "closed");
      groups.textContent = "";
      boxes = {}; openKey = null;
      var wraps = {};
      filters.forEach(function (f) {
        if (!usable(f)) return;
        var wrap = f.kind === "typed" ? typedGroup(f) : form === "open" ? openGroup(f) : closedGroup(f);
        wrap.setAttribute("data-filter", f.key);
        wraps[f.key] = wrap;
        groups.appendChild(wrap);
        mark(wrap, f);
      });
      rewordAll();
      if (open && boxes[open.key]) {
        var b = boxes[open.key];
        openList(open.key, true);
        if (b.narrow && open.narrow) { b.narrow.value = open.narrow; narrowList(b.list, open.narrow); }
        if (open.top) b.list.scrollTop = open.top;
      }
      if (held && wraps[held.key]) {
        var back = held.box && boxes[held.key] ? boxes[held.key].box
          : Array.prototype.filter.call(wraps[held.key].querySelectorAll("input"), function (c) {
            return c.type === held.type && ((held.type !== "checkbox" && held.type !== "radio") || c.value === held.value);
          })[0];
        if (back) back.focus();
      }
    }
    /* Where the keyboard goes when the panel opens: the first filter's first
     * control, never a choice inside a list that is still shut. */
    function firstStop() {
      return Array.prototype.filter.call(groups.querySelectorAll("button, input"), function (c) {
        return !c.closest(".cbm-bar__drop");
      })[0] || null;
    }

    /* A filter is offered in the panel only when it has something to choose
     * (UI-31: a grid with no filter has no Filter and no Clear). A list whose
     * choices follow the rows, such as a Status filter where no row has a
     * status, has none, and is left out. It stays while it holds a value, so
     * a remembered choice that now hides every row can still be unticked,
     * and while its choices are loading. A typed box and the date steps
     * always have something to choose. */
    function usable(f) {
      if (!m.offered(f)) return false;
      if (f.kind === "typed" || f._loading) return true;
      // A page's function for its choices may read data not loaded yet; if
      // it fails, the filter is offered, as it was before this rule.
      try { return optionsOf(f).length > 0 || isActive(f, m.get(f.key)); } catch (_) { return true; }
    }
    function anyUsable() { return filters.some(usable); }

    function drawPanel() {
      if (!form) chooseForm();
      drawForms();
    }
    function toggle(open) {
      if (!filterBtn) return;
      if (open === undefined) open = panel.hidden;
      if (open && !anyUsable()) open = false;     // never an empty panel
      // The form is chosen each time the panel opens (#137, FC2).
      closeList(false);
      if (open) { chooseForm(); drawPanel(); }
      panel.hidden = !open;
      filterBtn.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) {
        rewordAll();     // the boxes can be measured now
        var first = firstStop();
        if (first) first.focus();
      }
    }

    // --- what the toolbar says ---------------------------------------------------

    function paint() {
      var on = m.names();
      var line = last.shown == null ? "" : countLine({
        shown: last.shown, total: last.total, noun: noun, names: on, searching: m.words().length > 0 });
      label.textContent = line;
      label.classList.toggle("is-filtered", line.indexOf("Filtered by:") === 0);
      if (filterBtn) {
        filterBtn.classList.toggle("is-on", on.length > 0);
        // With nothing to choose in any filter just now, the toolbar is that
        // of a grid with no filter (UI-31): no Filter and no Clear, and the
        // panel closes. They come back as soon as a filter has a choice.
        var any = anyUsable();
        filterBtn.hidden = clearBtn.hidden = !any;
        if (!any && !panel.hidden) {
          var inside = panel.contains(doc.activeElement);
          toggle(false);
          if (inside && searchBox) searchBox.focus();
        }
      }
      panelCount.textContent = last.shown == null ? "" :
        (last.total == null || last.shown >= last.total ? plural(last.shown, noun)
          : "Showing " + num(last.shown) + " of " + plural(last.total, noun));
    }
    /* A filter that is on and knows why no row can pass it says so (#154). */
    function whyNone() {
      for (var i = 0; i < filters.length; i++) {
        var f = filters[i], v = m.get(f.key), why = f.none && isActive(f, v) ? f.none(v) : "";
        if (why) return why;
      }
      return "";
    }
    function paintNone(info) {
      none.textContent = "";
      var shown = info.shown;
      if (shown > 0) { none.hidden = true; box.hidden = false; return; }
      var on = m.names(), q = m.search().trim(), p = el("p", "cbm-bar__nonetext");
      if (!q && !on.length) {
        // An empty list (UI-29): what would be there, and the first action.
        p.textContent = t.empty || ("No " + nounMany() + " yet.");
      } else {
        p.textContent = info.none || whyNone() || "No " + nounMany() + " match" + (q ? " “" + q + "”" : "") +
          (on.length ? " with the filter" + (on.length === 1 ? " " : "s ") + names(on) : "") + ".";
      }
      none.appendChild(p);
      var acts = el("div", "cbm-bar__noneacts");
      if (q) acts.appendChild(button("Clear search", null, function () { clearSearch(); if (searchBox) searchBox.focus(); }));
      if (on.length) {
        // At the starting view, Clear filters would change nothing: the way
        // out is Show everything.
        if (m.filtersAtStart() && m.hasStart()) acts.appendChild(button("Show everything", null, function () { showEverything(); }));
        else acts.appendChild(button("Clear filters", null, function () { visiting = {}; m.clearFilters(); afterSet("filter"); }));
      }
      if (!q && !on.length && t.emptyAction) acts.appendChild(button(t.emptyAction.label, null, t.emptyAction.run));
      if (acts.children.length) none.appendChild(acts);
      none.hidden = false;
      box.hidden = true;
    }

    // --- changes -------------------------------------------------------------------

    var changeTimer = null;
    /* The member's memory (GS9): what is on screen, except that a filter set
     * for this visit only keeps the member's remembered value. */
    function save() {
      if (!readyDone) return;
      var mem = m.toMemory();
      Object.keys(visiting).forEach(function (k) { mem.values[k] = clone(visiting[k].kept); });
      grid.saveFilters(mem);
    }
    /* The member chose this filter: from now on it is theirs to remember. */
    function claim(key) { delete visiting[key]; }
    function fire(why) {
      clearTimeout(changeTimer); changeTimer = null;
      if (t.onChange) t.onChange(api.view(), { why: why });
    }
    function changed(delay, why) {
      save();
      paint();
      clearTimeout(changeTimer);
      if (delay) changeTimer = setTimeout(function () { fire(why); }, delay);
      else fire(why);
    }
    function afterSet(why) {
      if (searchBox && searchBox.value !== m.search()) searchBox.value = m.search();
      if (!panel.hidden) drawPanel();
      changed(0, why);
    }
    function clearSearch() {
      clearTimeout(searchTimer);
      if (searchBox) searchBox.value = "";
      if (!m.search()) return;
      m.search(""); changed(0, "search");
    }
    /* Clear (GS3, GS11): one click back to the starting view, every time,
     * and never a message. Already there, the press leaves the grid at its
     * starting view and says nothing. It never needs the panel open, and the
     * keyboard stays on the button. */
    function clearAll(from) {
      clearTimeout(searchTimer);
      if (searchBox && searchBox.value !== m.search()) m.search(searchBox.value);
      visiting = {};
      if (!m.atStart()) { m.clear(); afterSet("clear"); }
      else if (searchBox) searchBox.value = "";
      if (from && from.focus) from.focus();
    }
    function showEverything() {
      visiting = {};
      if (m.active().length || m.search()) { m.showEverything(); afterSet("everything"); }
      if (pAll && !panel.hidden) pAll.focus();
    }

    // --- the member's memory and the address (GS9) -------------------------------

    function readAddress() {
      var a = typeof t.address === "function" ? t.address() : t.address;
      if (a === false) return null;
      if (a === undefined) a = addressValues(root.location ? root.location.search : "");
      return a;
    }
    addressed = m.fromAddress(readAddress());
    var ready = new Promise(function (resolve) { readyResolve = resolve; });
    function becomeReady(mem) {
      if (readyDone) return;
      if (!addressed && mem) m.fromMemory(mem);
      // A filter set for the visit before the memory arrived: the memory's
      // value is the one to keep, the visit's the one to show.
      Object.keys(visiting).forEach(function (k) {
        visiting[k].kept = m.get(k);
        m.set(k, visiting[k].value);
      });
      readyDone = true;
      if (!panel.hidden) drawPanel();
      paint();
      readyResolve(api);
    }
    // A memory that never answers must not hold the page.
    setTimeout(function () { becomeReady(null); }, 3000);

    // Choices from the server.
    filters.forEach(function (f) {
      if (!f.load) return;
      f._loading = true;
      Promise.resolve().then(function () { return f.load(); }).then(function (list) {
        f._loading = false; f._options = pairs(list || []);
      }, function () { f._loading = false; f._options = []; }).then(function () {
        if (!panel.hidden) drawPanel();
        paint();
      });
    });
    // Filter and Clear show from the first moment only where a filter has a
    // choice (above, in paint).
    paint();

    function unmark(tr) {
      Array.prototype.forEach.call(tr.querySelectorAll("mark.cbm-grid__hit"), function (mk) {
        mk.replaceWith(doc.createTextNode(mk.textContent));
      });
      tr.normalize();
    }
    function rowText(tr) {
      var out = [], walker = doc.createTreeWalker(tr, 4, null);
      while (walker.nextNode()) {
        var n = walker.currentNode;
        if (n.parentElement && n.parentElement.closest("button, select, textarea")) continue;
        out.push(n.nodeValue);
      }
      return out.join(" ");
    }

    var api = {
      ready: ready,
      el: host, panel: panel, model: m,
      view: function () { return { filters: m.values(), search: m.search().trim(), words: m.words() }; },
      /* Browser: does this data row pass the filters and the search? The
       * search reads `text`, or the toolbar's text(row). */
      test: function (row, text) {
        if (text === undefined && t.text) text = t.text(row);
        return m.test(row, text);
      },
      /* Browser, for a page that draws every filtered row and lets the search
       * read what the grid shows: drops the rows the search does not match
       * (never text inside a button or a list) and returns how many stay. */
      prune: function (tbody) {
        var w = m.words(), kept = 0;
        Array.prototype.slice.call(tbody.rows).forEach(function (tr) {
          if (tr.hasAttribute("data-cbm-norow")) return;
          if (w.length && !textMatches(rowText(tr), w)) { tr.remove(); return; }
          kept++;
        });
        return kept;
      },
      params: function () { return m.params(); },
      /* Server: the request's query, the filters first, then the page's own
       * names; a list is a repeated name (#139, CBMGridBar.query). */
      query: function () {
        return query.apply(null, [m.params()].concat(Array.prototype.slice.call(arguments)));
      },
      active: function () { return m.active().map(function (f) { return f.key; }); },
      get: function (key) { return m.get(key); },
      /* Set a filter from the page (an address read late, a link on the page). */
      set: function (key, value, quiet) {
        claim(key);
        m.set(key, value);
        if (!panel.hidden) drawPanel();
        if (quiet) { save(); paint(); } else changed(0, "filter");
      },
      /* Set a filter for this visit only (see the header): shown now, never
       * written to the member's memory. No onChange; the page draws. */
      visit: function (key, value) {
        if (!m.filter(key)) return;
        if (!visiting[key]) visiting[key] = { kept: m.get(key) };
        m.set(key, value);
        visiting[key].value = m.get(key);
        if (!panel.hidden) drawPanel();
        paint();
      },
      /* Filter values from the address, read after the page opened (a link
       * that changes only the address). True when it named a filter. */
      fromAddress: function (addr) {
        var took = m.fromAddress(addr);
        if (took) { addressed = true; if (!panel.hidden) drawPanel(); paint(); }
        return took;
      },
      setOptions: function (key, list) {
        var f = m.filter(key); if (!f) return;
        f._options = pairs(list || []);
        if (!panel.hidden) drawPanel();
        paint();
      },
      /* "Not set" (FC4) for a filter the page tests itself or the server
       * answers: offered while the page says some record is blank. */
      setNotSet: function (key, on) {
        if (!m.setBlank(key, on)) return;
        if (!panel.hidden) drawPanel();
        paint();
      },
      /* "Not set" for a filter the server answers: ask(value) is the page's
       * own read of its list narrowed to that filter's blank records (the
       * filter's value is `value`), resolving to how many there are. A read
       * that fails offers nothing. */
      askNotSet: function (key, ask) {
        if (!m.filter(key)) return Promise.resolve(false);
        return Promise.resolve().then(function () { return ask(NOT_SET); }).then(function (n) {
          api.setNotSet(key, Number(n) > 0);
          return Number(n) > 0;
        }, function () { return false; });
      },
      /* A filter's `when` changed (a CRM feature came or went). */
      refresh: function () { if (!panel.hidden) drawPanel(); paint(); },
      /* After the rows are drawn: the label and the count, the search's
       * words highlighted, and nothing found in the grid's place; `none` is
       * the server's own sentence for why a search found nothing. */
      drawn: function (info) {
        info = info || {};
        last = { shown: info.shown || 0, total: info.total === undefined ? (info.shown || 0) : info.total,
                 none: info.none || "" };
        // A watched filter gained or lost its "Not set" choice (FC4).
        if (m.swept(last.total) && !panel.hidden) drawPanel();
        paint();
        var w = m.words();
        if (info.tbody && root.CBMGrid && root.CBMGrid.highlightRow) {
          Array.prototype.forEach.call(info.tbody.rows, function (tr) {
            unmark(tr);
            if (w.length) root.CBMGrid.highlightRow(tr, w);
          });
        }
        paintNone(last);
      },
      clear: function () { clearAll(null); },
      showEverything: showEverything,
      clearSearch: clearSearch,
      open: function () { toggle(true); },
      close: function () { toggle(false); },
      /* The rows the member ticked (UI-23), said beside the count. */
      selection: function (n, clear) {
        selBox.textContent = "";
        selBox.hidden = !n;
        if (!n) return;
        selBox.appendChild(el("span", "cbm-bar__selcount", num(n) + " selected"));
        selBox.appendChild(button("Clear selection", null, clear));
      },
      /* The grid's own read of the member's memory arrived (or failed). */
      _remembered: function (mem) { becomeReady(mem || null); },
    };
    return api;
  }

  /* A grid the server searches a batch at a time (UI-22): further rows load
   * as the member nears the end of the list. more() loads the next batch and
   * resolves true while there may be more. Returns { reset() } for a new
   * search, which starts again from the top. */
  function scrollLoad(table, more) {
    var doc = root.document;
    var box = (table.parentNode && table.parentNode.classList.contains("cbm-grid__scroll")) ? table.parentNode : table;
    var mark = doc.createElement("div");
    mark.className = "cbm-bar__more";
    mark.setAttribute("aria-live", "polite");
    box.insertAdjacentElement("afterend", mark);
    var loading = false, finished = false, near = false;
    function pull() {
      if (loading || finished || !near) return;
      loading = true;
      mark.textContent = "Loading more…";
      Promise.resolve().then(more).then(function (again) { finished = !again; }, function () { finished = true; })
        .then(function () {
          loading = false; mark.textContent = "";
          // Still in view (a tall window): keep going until the list ends.
          setTimeout(check, 30);
        });
    }
    function check() {
      var r = mark.getBoundingClientRect(), h = root.innerHeight || doc.documentElement.clientHeight;
      near = r.top < h + 400 && r.bottom >= 0 && mark.getClientRects().length > 0;
      pull();
    }
    if (root.IntersectionObserver) {
      new root.IntersectionObserver(function (entries) {
        near = entries.some(function (e) { return e.isIntersecting; });
        pull();
      }, { rootMargin: "400px" }).observe(mark);
    }
    root.addEventListener("scroll", check, true);
    root.addEventListener("resize", check);
    return {
      reset: function () { finished = false; setTimeout(check, 30); },
      done: function () { finished = true; mark.textContent = ""; },
    };
  }

  root.CBMGridBar = {
    attach: attach,
    scrollLoad: scrollLoad,
    model: model,
    names: names,
    countLine: countLine,
    dateRange: dateRange,
    localDay: localDay,
    normalize: normalize,
    isActive: isActive,
    optionsOf: optionsOf,
    addressValues: addressValues,
    DATE_STEPS: DATE_STEPS,
    FORM: FORM,
    NOT_SET: NOT_SET,
    formOf: formOf,
    choicesOf: choicesOf,
    boxWords: boxWords,
    listOf: listOf,
    query: query,
    SEVERAL_CLASS: SEVERAL_CLASS,
  };
})(typeof window !== "undefined" ? window : globalThis);
