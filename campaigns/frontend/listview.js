/* The list builder's rules, with no page in them (#141, task 4; rulings LF2,
   LF8 and LF9): a group's conditions as a tree of "all of" and "any of" sets,
   and finding a field by its label among the records a kind of member links
   to. tests/test_campaign_list_builder.py runs this part under node. */
(function (root) {
  "use strict";
  // The engine's own bounds (campaigns/audience_sql.py); a test holds them equal.
  var MAX_DEPTH = 20, MAX_CONDITIONS = 200;
  var SHOWN_FIELDS = 100, SHOWN_LINKS = 20;
  var NO_VALUE = ["isEmpty", "isNotEmpty", "isTrue", "isFalse"];
  var TYPE_WORDS = { choice: "Choice", multi: "Several choices", text: "Text", date: "Date", number: "Number", bool: "Yes or no", link: "Linked record" };

  // --- the tree ------------------------------------------------------------------
  function blank() { return { field: "", op: "", value: null }; }
  function isSet(x) { return !!x && (Array.isArray(x.all) || Array.isArray(x.any)); }
  function joinOf(set) { return Array.isArray(set.all) ? "all" : "any"; }
  function itemsOf(set) { return set[joinOf(set)]; }
  function setJoin(set, join) { var items = itemsOf(set); delete set.all; delete set.any; set[join] = items; }
  function conditionsIn(set) {
    return itemsOf(set).reduce(function (out, x) { return out.concat(isSet(x) ? conditionsIn(x) : [x]); }, []);
  }
  function depthOf(set) {
    return 1 + itemsOf(set).reduce(function (deep, x) { return Math.max(deep, isSet(x) ? depthOf(x) : 0); }, 0);
  }
  // Take a condition or a set out; a set left empty goes with it.
  function takeOut(tree, from, item) {
    var items = itemsOf(from);
    items.splice(items.indexOf(item), 1);
    (function sweep(set) {
      var inside = itemsOf(set);
      for (var i = inside.length - 1; i >= 0; i--) if (isSet(inside[i])) { sweep(inside[i]); if (!itemsOf(inside[i]).length) inside.splice(i, 1); }
    })(tree);
    if (!itemsOf(tree).length) itemsOf(tree).push(blank());
  }

  // --- moving a condition (141.10) --------------------------------------------------
  // Where an item stands in a tree, as the positions down to it ([] for the
  // tree itself); null when it is not there.
  function pathOf(tree, item) {
    if (tree === item) return [];
    var items = isSet(tree) ? itemsOf(tree) : [];
    for (var i = 0; i < items.length; i++) { var below = pathOf(items[i], item); if (below) return [i].concat(below); }
    return null;
  }
  function parentOf(tree, item) {
    if (!isSet(tree)) return null;
    var items = itemsOf(tree);
    if (items.indexOf(item) >= 0) return tree;
    for (var i = 0; i < items.length; i++) { var up = parentOf(items[i], item); if (up) return up; }
    return null;
  }
  // A set still holding only the empty condition it was made with.
  function onlyBlank(set) { var items = itemsOf(set); return items.length === 1 && !isSet(items[0]) && !items[0].field; }
  // Why a condition of the group ``g`` cannot go into the group ``to``; "" when it can.
  function moveStop(g, to) {
    if (to === g) return "";
    if (to.type !== g.type) return "type";
    if (conditionsIn(g.tree).length === 1) return "last";
    return conditionsIn(to.tree).length >= MAX_CONDITIONS ? "many" : "";
  }
  // One set as the pop-up draws it, in order: {at}, a place the condition can
  // go; {here}, where it is now; {set}, a set inside. The places right before
  // and after the condition itself would change nothing and are left out; so is
  // the second of the two beside a set that goes when the condition leaves it.
  function placesIn(set, cond) {
    var items = itemsOf(set), here = items.indexOf(cond), out = [];
    if (here < 0 && onlyBlank(set)) return [{ at: 0, blank: true }];
    function goes(x) { return isSet(x) && conditionsIn(x).length === 1 && conditionsIn(x)[0] === cond; }
    for (var i = 0; i <= items.length; i++) {
      if ((here < 0 || (i !== here && i !== here + 1)) && !(i && goes(items[i - 1]))) out.push({ at: i });
      if (i === here) out.push({ here: true });
      else if (i < items.length && isSet(items[i])) out.push({ set: items[i] });
    }
    return out;
  }
  // What the move does to the conditions that stay. ``alone``: the item left
  // by itself in an "any of", which that set then needs. ``joined``: the item
  // that was by itself in an "any of" and is then one of two.
  function moveEffects(g, cond, to) {
    var out = { alone: null, joined: null }, gone = cond, set = parentOf(g.tree, cond);
    function blankOne(x) { return !isSet(x) && !x.field; }
    // A set left empty goes too, so its own set is the one that loses an item.
    while (set && set !== to && itemsOf(set).length === 1) { gone = set; set = parentOf(g.tree, set); }
    if (set === to) return out;
    if (set && joinOf(set) === "any" && itemsOf(set).length === 2) out.alone = itemsOf(set).filter(function (x) { return x !== gone; })[0];
    if (joinOf(to) === "any" && itemsOf(to).length === 1) out.joined = itemsOf(to)[0];
    if (out.alone && blankOne(out.alone)) out.alone = null;
    if (out.joined && blankOne(out.joined)) out.joined = null;
    return out;
  }
  // The move itself: the condition goes, as it is, before the item that now
  // stands at ``at`` in the set ``to``. Nothing else is touched, but a set it
  // leaves empty goes, and one holding only its empty condition is filled.
  function moveTo(g, cond, to, at) {
    var from = parentOf(g.tree, cond), items = itemsOf(to);
    if (from === to) {
      var was = items.indexOf(cond);
      items.splice(was, 1);
      items.splice(at > was ? at - 1 : at, 0, cond);
      return;
    }
    if (onlyBlank(to)) items.length = 0;
    items.splice(at, 0, cond);
    takeOut(g.tree, from, cond);
  }

  function copy(x) { return JSON.parse(JSON.stringify(x)); }
  // A group as saved -> as the builder holds it: always one tree. A group
  // saved as a plain list of conditions opens as one "all of".
  function openGroup(g) {
    g = copy(g);
    if (g.kind !== "match") return g;
    if (!isSet(g.tree)) g.tree = { all: g.conditions || [] };
    delete g.conditions;
    return g;
  }
  // And back: one "all of" with no set inside it is a plain list again, so a
  // list made before the builder is saved as it was.
  function closeGroup(g) {
    g = copy(g);
    if (g.kind !== "match" || !isSet(g.tree)) return g;
    var tree = g.tree;
    delete g.tree;
    g.conditions = conditionsIn(tree);
    if (joinOf(tree) !== "all" || itemsOf(tree).some(isSet)) g.tree = tree;
    return g;
  }
  function eachSide(recipe, fn) {
    return { include: ((recipe && recipe.include) || []).map(fn), exclude: ((recipe && recipe.exclude) || []).map(fn) };
  }
  function openRecipe(r) { return eachSide(r, openGroup); }
  function closeRecipe(r) { return eachSide(r, closeGroup); }

  // What a condition still needs, in words; "" when it is complete. A field
  // that is no longer offered is left as it was saved.
  function missing(cond, field) {
    if (!cond.field) return "Choose a field.";
    if (!field || NO_VALUE.indexOf(cond.op) >= 0) return "";
    var v = cond.value;
    if (Array.isArray(v) ? v.length : String(v == null ? "" : v).trim()) return "";
    if (cond.op === "after" || cond.op === "before") return "Give a date.";
    if (["lastDays", "olderDays", "atLeast", "atMost"].indexOf(cond.op) >= 0) return "Give a number.";
    if ((field.options || []).length || field.family === "link") return "Tick at least one value.";
    return "Type the text to match.";
  }
  // Does every record the set selects pass one of these tests? Inside "all
  // of" one item is enough; inside "any of" every item must.
  function always(set, test) {
    var items = itemsOf(set);
    function ok(x) { return isSet(x) ? always(x, test) : test(x); }
    return joinOf(set) === "all" ? items.some(ok) : items.length > 0 && items.every(ok);
  }

  // --- the fields -----------------------------------------------------------------
  function fold(s) { return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
  function wordsOf(q) { return fold(q).split(/\s+/).filter(Boolean); }
  function byLabel(a, b) { return a.label.localeCompare(b.label, undefined, { sensitivity: "base" }); }
  function named(list, key, name) { for (var i = 0; i < list.length; i++) if (list[i][key] === name) return list[i]; return null; }

  // The records reached by a run of links from a kind's own record.
  function walk(cat, kind, names) {
    var type = cat.types[kind], rec = type && cat.records[type.entity], links = [];
    for (var i = 0; rec && i < names.length; i++) {
      var link = named(rec.links, "link", names[i]);
      if (!link) return null;
      links.push(link);
      rec = cat.records[link.entity];
    }
    return rec ? { record: rec, links: links } : null;
  }
  // A saved field name as what the builder shows; null when it is not offered.
  function lookup(cat, kind, name) {
    var parts = String(name || "").split("."), leaf = parts.pop();
    if (!leaf || parts.length > cat.maxLinks) return null;
    var at = walk(cat, kind, parts), field = at && named(at.record.fields, "field", leaf);
    return field ? { name: name, field: field, label: field.label, links: at.links, record: at.record } : null;
  }
  function linkLabel(cat, from, link) {
    // Two links of one record may carry one label: the record tells them apart.
    var twin = from && from.links.some(function (x) { return x !== link && x.label === link.label; });
    var rec = cat.records[link.entity];
    return twin && rec ? link.label + " (" + rec.label + ")" : link.label;
  }
  // Where a field is found, always in full: "Lead", "Company", "Contacts".
  function steps(cat, one, kind, links) {
    var rec = cat.records[cat.types[kind].entity], out = [one];
    links.forEach(function (link) { out.push(linkLabel(cat, rec, link)); rec = cat.records[link.entity]; });
    return out;
  }
  function pathWords(cat, one, kind, links) { return steps(cat, one, kind, links).join(" → "); }
  function manyLinks(links) { return links.filter(function (x) { return x.many; }); }

  // Every run of links out of one record, nearest first.
  function pathsFrom(cat, kind, trail) {
    var start = walk(cat, kind, trail), out = [];
    if (!start) return out;
    var level = [{ names: trail, links: start.links, record: start.record, last: "", text: "" }];
    for (var depth = trail.length; level.length; depth++) {
      out = out.concat(level);
      if (depth >= cat.maxLinks) break;
      level = level.reduce(function (next, p) {
        p.record.links.forEach(function (link) {
          var rec = cat.records[link.entity];
          if (!rec) return;
          var last = fold(linkLabel(cat, p.record, link) + " " + rec.label);
          next.push({ names: p.names.concat(link.link), links: p.links.concat(link), record: rec, last: last, text: p.text + " " + last });
        });
        return next;
      }, []);
    }
    return out;
  }

  // What the search shows below one record: every typed word must be in the
  // field's label or in the names of the records on the way to it, and at
  // least one in the label itself. Nearest fields first, then the ones
  // reached through fewer links to many records, then the closest label. A
  // real CRM has tens of thousands of ways to a field, so only the fields
  // shown are made; the rest are counted. ``aliases`` is {field name: the
  // name lists have used for it}, searched too.
  function search(cat, kind, trail, q, aliases) {
    var words = wordsOf(q), links = [], hits = {}, near = {}, all = 0, fields = [], extra = [];
    if (!words.length) return { fields: [], links: [], more: 0 };
    function close(label) { var t = fold(label); return t === words.join(" ") ? 0 : t.indexOf(words[0]) === 0 ? 1 : 2; }
    // One record's matching fields, in three lists by how close the label is.
    function matching(rec, left) {
      var key = rec.entity + "|" + left.join(" ");
      if (!hits[key]) {
        hits[key] = [[], [], []];
        rec.fields.filter(function (f) {
          var t = fold(f.label);
          return left.length ? left.every(function (w) { return t.indexOf(w) >= 0; }) : words.some(function (w) { return t.indexOf(w) >= 0; });
        }).sort(byLabel).forEach(function (f) { hits[key][close(f.label)].push(f); });
      }
      return hits[key];
    }
    pathsFrom(cat, kind, trail).forEach(function (p) {
      var left = words.filter(function (w) { return p.text.indexOf(w) < 0; });
      var got = matching(p.record, left), n = got[0].length + got[1].length + got[2].length;
      if (n) {
        all += n;
        var at = p.links.length * 10 + manyLinks(p.links).length;
        (near[at] = near[at] || []).push({ path: p, got: got });
      }
      if (p.names.length > trail.length && !left.length && links.length < SHOWN_LINKS && words.some(function (w) { return p.last.indexOf(w) >= 0; }))
        links.push({ names: p.names, links: p.links, record: p.record, label: p.links[p.links.length - 1].label });
    });
    // A name lists have used comes first: it is what the member typed.
    var prefix = trail.length ? trail.join(".") + "." : "";
    Object.keys(aliases || {}).forEach(function (name) {
      var t = fold(aliases[name]), x;
      if (name.indexOf(prefix) !== 0 || !words.every(function (w) { return t.indexOf(w) >= 0; }) || !(x = lookup(cat, kind, name))) return;
      var before = fold(pathWords(cat, "", kind, x.links) + " " + x.label);
      if (!words.every(function (w) { return before.indexOf(w) >= 0; })) { extra.push(x); all++; }
    });
    fields = extra.slice();
    Object.keys(near).map(Number).sort(function (a, b) { return a - b; }).forEach(function (at) {
      for (var c = 0; c < 3; c++) for (var i = 0; i < near[at].length && fields.length < SHOWN_FIELDS; i++) {
        var p = near[at][i].path;
        near[at][i].got[c].forEach(function (f) {
          if (fields.length < SHOWN_FIELDS) fields.push({ name: p.names.concat(f.field).join("."), field: f, label: f.label, links: p.links, record: p.record });
        });
      }
    });
    return { fields: fields, links: links, more: Math.max(0, all - fields.length) };
  }
  // What one record offers before anything is typed.
  function browse(cat, kind, trail) {
    var at = walk(cat, kind, trail);
    if (!at) return { at: [], fields: [], links: [] };
    var prefix = trail.length ? trail.join(".") + "." : "";
    return {
      at: at.links,
      fields: at.record.fields.map(function (f) { return { name: prefix + f.field, field: f, label: f.label, links: at.links, record: at.record }; }).sort(byLabel),
      links: trail.length >= cat.maxLinks ? [] : at.record.links.map(function (l) {
        return { names: trail.concat(l.link), links: at.links.concat(l), record: cat.records[l.entity], label: l.label };
      }).sort(byLabel)
    };
  }
  // What kind of value a field holds, and a few of its choices: enough to
  // tell two fields of one record apart when they share a label.
  function typeWords(field) {
    var some = (field.options || []).filter(function (o) { return o !== "__none__"; });
    return (TYPE_WORDS[field.family] || "Text") + (some.length ? ": " + some.slice(0, 3).join(", ") + (some.length > 3 ? ", …" : "") : "");
  }

  root.CBMListRules = {
    MAX_DEPTH: MAX_DEPTH, MAX_CONDITIONS: MAX_CONDITIONS, NO_VALUE: NO_VALUE, blank: blank, isSet: isSet, joinOf: joinOf, itemsOf: itemsOf,
    setJoin: setJoin, conditionsIn: conditionsIn, depthOf: depthOf, takeOut: takeOut,
    pathOf: pathOf, parentOf: parentOf, moveStop: moveStop, placesIn: placesIn, moveEffects: moveEffects, moveTo: moveTo, openRecipe: openRecipe, closeRecipe: closeRecipe, closeGroup: closeGroup,
    missing: missing, always: always, fold: fold, wordsOf: wordsOf, lookup: lookup, steps: steps, pathWords: pathWords, manyLinks: manyLinks,
    search: search, browse: browse, typeWords: typeWords
  };
})(typeof window !== "undefined" ? window : globalThis);

/* The Lists tab redesigned (build plan § 7e.14) — one screen per job.

   The list view is what the tab opens on: a search over every list's name
   and notes, filters, and a grid with the full name, type, members, last
   used, updated, the Constant Contact copy and the notes. Preview is a
   switch: the row a click or an arrow key selects shows in a panel on the
   right. Edit replaces the list view on the same page — the settings, and
   who is on the list: the Include and Leave out builder, recounted after
   each change, for a dynamic list; the members, Add people and Remove for a
   static one. View opens the members in a browser tab of its own
   (list-members.html).

   Loaded by index.html before lists.js, which hands this file the tab while
   the session says listScreensOn. Reaches the page only through
   window.CBMMarketing; its element ids are prefixed lv_. Buttons are never
   disabled: each checks on click and says what is missing. */
(function () {
  "use strict";
  var M = window.CBMMarketing;
  if (!M) return;
  var API_BASE = "/campaigns/api";
  var PREVIEW_KEY = "cbm.lists.preview";
  var show = M.show, hide = M.hide, text = M.text, el = M.el, fmtDate = M.fmtDate, notice = M.notice, ask = M.ask;
  function $(id) { return document.getElementById(id); }
  var R = window.CBMListRules;
  // A run or a count can take minutes: a longer wait than the page's default.
  function api(path, opts) { opts = opts || {}; if (!opts.timeoutMs) opts.timeoutMs = 120000; return M.api(path, opts); }
  function enc(v) { return encodeURIComponent(v); }
  function plural(n, one, many) { return Number(n || 0).toLocaleString() + " " + (n === 1 ? one : (many || one + "s")); }
  function num(n) { return n == null ? "—" : Number(n).toLocaleString(); }
  var TYPE_ONE = { lead: "Lead", contact: "Contact", client: "Client", partner: "Partner", funder: "Funder" };
  function copyOn() { var s = M.session(); return !!(s && s.listSyncOn); }
  function viewUrl(id) { return "/campaigns/lists/" + enc(id) + "/members"; }
  function viewTab(id) { return "cbm-list-" + id; }
  function openView(id) { window.open(viewUrl(id), viewTab(id)); }

  var st = {
    loaded: false, cat: null, lists: [],
    grid: null, memGrid: null, memScroll: null, memQuiet: false, sel: null, preview: false, screen: "index",
    details: {}, previewSeq: 0, names: {},
    edit: null
  };
  try { st.preview = localStorage.getItem(PREVIEW_KEY) === "1"; } catch (_) { st.preview = false; }

  // --- the hash ----------------------------------------------------------------------

  function writeHash() {
    if (M.recordId) return;
    var h = "#lists";
    if (st.screen === "edit" && st.edit) h += "?list=" + enc(st.edit.id) + "&edit=1";
    else if (st.sel) h += "?list=" + enc(st.sel);
    try { history.replaceState(null, "", h); } catch (_) {}
  }

  // --- the lists ---------------------------------------------------------------------

  async function loadLists() {
    var res = await busy(st.screen === "index" ? $("lv_listbox") : null, api("/lists"));
    st.lists = res.lists || [];
    renderIndex();
  }

  function listById(id) { for (var i = 0; i < st.lists.length; i++) if (st.lists[i].id === id) return st.lists[i]; return null; }

  // The members a row shows: the stored count when there is one, else the
  // rows on the list (a static list's people, a dynamic list's last run).
  function membersOf(l) {
    if (l.counts && l.counts.people != null) return l.counts.people;
    if (l.members != null) return l.members;
    return null;
  }

  // What each column sorts by, for the shared grid's multi-column sort.
  function sortValue(l, col) {
    if (col === "members") return membersOf(l);
    if (col === "kind") return l.kind === "dynamic" ? "Dynamic" : "Static";
    if (col === "lastUsed") return l.lastUsed || "";
    if (col === "updatedAt") return l.updatedAt || "";
    if (col === "cc") return l.ccSync ? "Linked" : "";
    if (col === "notes") return l.notes || "";
    if (col === "partners" || col === "events" || col === "funders") return (l[col] || []).join(", ");
    return l.name || "";
  }

  function visibleLists() {
    // The rows the declared filters and the search leave (LIST_FILTERS, below).
    var bar = st.grid && st.grid.bar;
    var rows = st.lists.filter(function (l) { return !bar || bar.test(l); });
    var keys = st.grid ? st.grid.keys() : [];
    if (!keys.length) keys = [{ col: "name", dir: "asc" }];
    return window.CBMGrid ? CBMGrid.sortBy(rows, keys, sortValue) : rows;
  }

  // The shared loading spinner over a grid or panel while it waits.
  function busy(target, promise) { return window.CBMBusy && CBMBusy.loading && target ? CBMBusy.loading(target, promise) : promise; }

  function kindBadge(kind) {
    return el("span", "lv__kind lv__kind--" + kind, kind === "dynamic" ? "Dynamic" : "Static");
  }

  function renderIndex() {
    var rows = visibleLists();
    var tb = $("lv_rows");
    tb.textContent = "";
    var cc = copyOn();
    $("lv_ccHead").hidden = !cc;
    if (st.sel && !rows.some(function (l) { return l.id === st.sel; })) st.sel = null;
    rows.forEach(function (l) {
      var tr = el("tr");
      tr.setAttribute("data-id", l.id);
      tr.tabIndex = l.id === st.sel ? 0 : -1;
      if (l.id === st.sel) tr.className = "is-sel";
      var name = el("td", "lv__name");
      name.appendChild(el("span", "lv__nm", l.name));
      if (l.system) name.appendChild(el("span", "lv__tag lv__tag--ready", "Ready-made"));
      if (l.status === "retired") name.appendChild(el("span", "lv__tag", "Retired"));
      if (l.needsRebuild) name.appendChild(el("span", "lv__tag lv__tag--warn", "Check and save"));
      tr.appendChild(name);
      var kt = el("td"); kt.appendChild(kindBadge(l.kind)); tr.appendChild(kt);
      var m = membersOf(l);
      tr.appendChild(el("td", "lv__num", m == null ? "Not counted yet" : num(m)));
      tr.appendChild(el("td", "lv__date", l.lastUsed ? fmtDate(l.lastUsed) : "Never"));
      tr.appendChild(el("td", "lv__date", l.updatedAt ? fmtDate(l.updatedAt) : "—"));
      if (cc) {
        var ct = el("td");
        if (l.ccSync) { var s = el("span", "lv__cc"); s.appendChild(el("span", "lv__ccdot")); s.appendChild(document.createTextNode("Linked")); ct.appendChild(s); }
        else ct.textContent = "—";
        tr.appendChild(ct);
      }
      ["partners", "events", "funders"].forEach(function (k) { tr.appendChild(el("td", "lv__orgs", (l[k] || []).join(", "))); });
      tr.appendChild(el("td", "lv__notes", l.notes || ""));
      tr.addEventListener("click", function () { select(l.id, false); });
      tr.addEventListener("dblclick", function () { openEdit(l.id); });
      tb.appendChild(tr);
    });
    if (st.grid) {
      st.grid.refresh();
      st.grid.bar.drawn({ shown: rows.length, total: st.lists.length, tbody: tb });
    }
    renderPreview();
  }

  function rowFor(id) { return document.querySelector('#lv_rows tr[data-id="' + (window.CSS && CSS.escape ? CSS.escape(id) : id) + '"]'); }

  function select(id, focus) {
    st.sel = id;
    Array.prototype.forEach.call(document.querySelectorAll("#lv_rows tr"), function (tr) {
      var on = tr.getAttribute("data-id") === id;
      tr.classList.toggle("is-sel", on);
      tr.tabIndex = on ? 0 : -1;
    });
    var tr = rowFor(id);
    if (tr && focus) { tr.focus(); tr.scrollIntoView({ block: "nearest" }); }
    writeHash();
    renderPreview();
  }

  function move(step) {
    var rows = visibleLists();
    if (!rows.length) return;
    var at = -1;
    for (var i = 0; i < rows.length; i++) if (rows[i].id === st.sel) at = i;
    var next = at < 0 ? 0 : Math.max(0, Math.min(rows.length - 1, at + step));
    select(rows[next].id, true);
  }

  function onGridKey(e) {
    if (e.target && e.target.tagName === "INPUT") return;
    if (e.key === "ArrowDown") { e.preventDefault(); move(1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); move(-1); }
    else if (e.key === "Enter" && st.sel) { e.preventDefault(); openEdit(st.sel); }
    else if ((e.key === "v" || e.key === "V") && st.sel && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); openView(st.sel); }
  }

  // "/" puts the cursor in the search — only while the list view is showing
  // and nobody is typing somewhere else.
  function onPageKey(e) {
    if (e.key !== "/" || st.screen !== "index" || $("lv_root").hidden || $("listsPanel").hidden) return;
    var t = e.target, tag = t && t.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (t && t.isContentEditable)) return;
    e.preventDefault();
    var box = st.grid && st.grid.bar.el.querySelector("input");
    if (box) box.focus();
  }

  // --- Preview -------------------------------------------------------------------------

  function setPreview(on) {
    st.preview = on;
    try { localStorage.setItem(PREVIEW_KEY, on ? "1" : "0"); } catch (_) {}
    // The toggle is a button among the toolbar's actions (UI-37).
    $("lv_previewSwitch").textContent = on ? "Hide preview" : "Show preview";
    $("lv_previewSwitch").setAttribute("aria-pressed", on ? "true" : "false");
    renderPreview();
  }

  async function detailOf(id, fresh) {
    if (!fresh && st.details[id]) return st.details[id];
    var both = await Promise.all([api("/lists/" + enc(id)), api("/lists/" + enc(id) + "/used-by")]);
    st.details[id] = { detail: both[0], usedBy: both[1].usedBy || [] };
    return st.details[id];
  }

  function figures(counts) {
    var box = el("div", "lv__figs");
    [["people", counts ? counts.people : null, "people"], ["email", counts ? counts.email : null, "by email"],
     ["text", counts ? counts.text : null, "by text"], ["postcard", counts ? counts.postcard : null, "by postcard"]].forEach(function (f) {
      var d = el("div", "lv__fig");
      d.appendChild(el("div", "lv__figv", num(f[1])));
      d.appendChild(el("div", "lv__figl", f[2]));
      box.appendChild(d);
    });
    return box;
  }

  function sentencesBlock(detail) {
    var wrap = el("div");
    var l = detail.list;
    if (l.kind === "static") { wrap.appendChild(el("p", "lv__plain", "Exactly the people added by hand. Nothing changes unless someone adds or removes them.")); return wrap; }
    var s = detail.sentences || { include: [], exclude: [] };
    if (!s.include.length) wrap.appendChild(el("p", "lv__plain", "Nobody yet — open Edit and add an Include group."));
    s.include.forEach(function (t, i) {
      if (i) wrap.appendChild(el("div", "lv__or", "or"));
      wrap.appendChild(el("div", "lv__rule", t));
    });
    s.exclude.forEach(function (t) { wrap.appendChild(el("div", "lv__rule lv__rule--out", "Leaving out: " + t)); });
    return wrap;
  }

  function usedBlock(usedBy) {
    var wrap = el("div");
    if (!usedBy.length) { wrap.appendChild(el("p", "lv__plain", "No campaign uses this list yet.")); return wrap; }
    var dl = el("dl", "lv__kv");
    usedBy.forEach(function (u) {
      dl.appendChild(el("dt", null, u.date ? fmtDate(u.date) : "—"));
      var dd = el("dd");
      var a = el("a", "cm__link", u.name);
      a.href = "/campaigns/record/" + enc(u.campaignId); a.target = "cbm-rec-campaigns-" + u.campaignId;
      dd.appendChild(a);
      dd.appendChild(document.createTextNode(" · " + (u.status || "—") + (u.reach == null ? "" : " · " + num(u.reach) + " reached")));
      var orgs = [["partners", u.partners], ["events", u.events], ["funders", u.funders]].filter(function (x) { return (x[1] || []).length; });
      if (orgs.length) dd.appendChild(el("div", "lv__muted lv__small", orgs.map(function (x) {
        return x[0].charAt(0).toUpperCase() + x[0].slice(1) + ": " + x[1].map(function (o) { return o.name; }).join(", ");
      }).join(" · ")));
      dl.appendChild(dd);
    });
    wrap.appendChild(dl);
    return wrap;
  }

  function section(title, body) {
    var s = el("div", "lv__ps");
    s.appendChild(el("h4", null, title));
    s.appendChild(body);
    return s;
  }

  async function renderPreview() {
    var box = $("lv_preview");
    if (!st.preview) { hide(box); return; }
    show(box);
    var l = st.sel ? listById(st.sel) : null;
    box.textContent = "";
    if (!l) { box.appendChild(el("p", "lv__plain lv__pad", "Click a list, or move with the arrow keys, to see it here.")); return; }
    var seq = ++st.previewSeq;
    var head = el("div", "lv__ph");
    head.appendChild(kindBadge(l.kind));
    head.appendChild(el("h3", "lv__ptitle", l.name));
    var acts = el("div", "lv__pacts");
    var edit = el("button", "cbm-button", "Edit"); edit.type = "button";
    edit.addEventListener("click", function () { openEdit(l.id); });
    var view = el("a", "cbm-button cbm-button--secondary", "View members ↗");
    view.href = viewUrl(l.id); view.target = viewTab(l.id); view.rel = "noopener";
    var refresh = el("button", "cm__rowbtn", "Refresh"); refresh.type = "button";
    refresh.addEventListener("click", function () { refreshList(l.id); });
    acts.appendChild(edit); acts.appendChild(view); acts.appendChild(refresh);
    head.appendChild(acts);
    box.appendChild(head);
    var body = el("div", "lv__pb");
    var reach = el("div");
    reach.appendChild(figures(l.counts));
    reach.appendChild(el("div", "lv__muted lv__small", l.countedAt ? "Counted " + fmtDate(l.countedAt) +
      (l.counts && l.counts.notReachable ? " · " + num(l.counts.notReachable) + " by none of email, text or postcard" : "")
      : "Not counted yet — press Refresh, or wait for tonight's count."));
    body.appendChild(section("Reaches", reach));
    var who = el("div", "lv__muted", "Reading the list…");
    var used = el("div", "lv__muted", "Reading…");
    body.appendChild(section("Who is on it", who));
    var aims = [["Partners", l.partners], ["Events", l.events], ["Funders", l.funders]].filter(function (x) { return (x[1] || []).length; });
    if (aims.length) {
      var adl = el("dl", "lv__kv");
      aims.forEach(function (x) { adl.appendChild(el("dt", null, x[0])); adl.appendChild(el("dd", null, x[1].join(", "))); });
      body.appendChild(section("Built to reach", adl));
    }
    body.appendChild(section("Used by", used));
    var dl = el("dl", "lv__kv");
    function kv(k, v) { dl.appendChild(el("dt", null, k)); dl.appendChild(el("dd", null, v)); }
    if (copyOn()) kv("Constant Contact", l.ccSync ? (l.ccStatus || "Linked") + (l.ccLastSyncAt ? " · synced " + fmtDate(l.ccLastSyncAt) : "") : "No copy kept");
    kv("Created by", l.createdBy || "—");
    kv("Updated", (l.updatedAt ? fmtDate(l.updatedAt) : "—") + (l.updatedBy ? " by " + l.updatedBy : ""));
    kv("Version", String(l.version));
    kv("Notes", l.notes || "—");
    body.appendChild(section("Details", dl));
    box.appendChild(body);
    try {
      var d = await busy(body, detailOf(l.id));
      if (seq !== st.previewSeq) return;
      who.replaceWith(sentencesBlock(d.detail));
      used.replaceWith(usedBlock(d.usedBy));
    } catch (e) {
      if (seq !== st.previewSeq) return;
      text(who, "Could not read the list: " + e.message);
      text(used, "");
    }
  }

  // A count's answer is on the screen at once, not after the lists are read
  // again, which takes some seconds (#180).
  function countedNow(id, res) {
    var l = listById(id);
    if (l) { l.counts = res.counts; l.countedAt = res.countedAt; }
    if (st.edit && st.edit.id === id) {
      st.edit.detail.list.counts = res.counts; st.edit.detail.list.countedAt = res.countedAt;
      if (st.screen === "edit") renderLive();
    } else if (l && st.screen === "index") renderIndex();
  }

  async function refreshList(id) {
    var l = listById(id);
    if (!l) return;
    if (l.status === "retired") { notice("A retired list is not counted — reactivate it first.", "warn"); return; }
    notice("Counting \"" + l.name + "\" — a large list takes a minute.", "ok");
    try {
      var res = await api("/lists/" + enc(id) + "/refresh", { method: "POST", timeoutMs: 300000 });
      var c = res.counts || {};
      countedNow(id, res);
      notice("\"" + l.name + "\": " + plural(c.people, "person", "people") + " — email " + num(c.email) +
             ", text " + num(c.text) + ", postcard " + num(c.postcard) + ".", "ok");
      delete st.details[id];
      await loadLists();
      if (st.screen === "edit" && st.edit && st.edit.id === id) await reopenEdit();
    } catch (e) { notice(e.message, "error"); }
  }

  // --- New list -------------------------------------------------------------------------

  function staticLists(exceptId) {
    return st.lists.filter(function (l) { return l.kind === "static" && l.status !== "retired" && l.id !== exceptId; });
  }

  function selectBox(options, value, onChange, label) {
    var sel = document.createElement("select");
    if (label) sel.setAttribute("aria-label", label);
    options.forEach(function (o) {
      var opt = document.createElement("option");
      opt.value = o[0]; opt.textContent = o[1];
      if (o[0] === value) opt.selected = true;
      sel.appendChild(opt);
    });
    sel.addEventListener("change", function () { onChange(sel.value); });
    return sel;
  }

  async function newList() {
    if (!(await leaveEdit())) return;
    var body = el("div");
    var nameLab = el("label", "cm__field cm__field--wide");
    nameLab.appendChild(el("span", null, "Name — say who is on it, for example: Downtown manufacturers with 10 or more staff"));
    var nameIn = el("input"); nameIn.type = "text"; nameIn.maxLength = 200; nameLab.appendChild(nameIn); body.appendChild(nameLab);
    var kinds = el("fieldset", "ls__kinds");
    kinds.appendChild(el("legend", null, "Kind — fixed once the list is created"));
    [["dynamic", "Dynamic — a search: who to include and who to leave out, run again before every send"],
     ["static", "Static — exactly the people you add to it, by name or by conditions"]].forEach(function (k, i) {
      var lab = el("label", "cm__check");
      var r = el("input"); r.type = "radio"; r.name = "lv_newKind"; r.value = k[0]; r.checked = i === 0;
      lab.appendChild(r); lab.appendChild(document.createTextNode(" " + k[1]));
      kinds.appendChild(lab);
    });
    body.appendChild(kinds);
    var exLab = el("label", "cm__field cm__field--wide");
    exLab.appendChild(el("span", null, "Leave out an exclusion list (optional)"));
    var exSel = selectBox([["", "— none —"]].concat(staticLists(null).map(function (l) { return [l.id, l.name]; })), "", function () {});
    exLab.appendChild(exSel); body.appendChild(exLab);
    body.appendChild(el("p", "cm__hint", "An exclusion list is a static list of people a dynamic list must never reach — for example, Do not invite."));
    function kindNow() { var c = body.querySelector('input[name="lv_newKind"]:checked'); return c ? c.value : "dynamic"; }
    body.addEventListener("change", function () { exLab.hidden = kindNow() !== "dynamic"; });
    M.openModal("New list", body, async function () {
      var name = nameIn.value.trim();
      if (!name) { M.modalMsg("Give the list a name.", "error"); return; }
      var kind = kindNow();
      var recipe = { include: [], exclude: [] };
      if (kind === "dynamic" && exSel.value) recipe.exclude.push({ kind: "list", listId: exSel.value });
      var res = await api("/lists", { method: "POST", body: { name: name, kind: kind, recipe: recipe } });
      M.closeModal();
      await loadLists();
      await openEdit(res.list.id, true, true);
      if (kind === "dynamic") { addGroup("include", "match"); notice("List created. Build who it includes — the count updates as you go — then Save list.", "ok"); }
      else { openDrawer(); notice("List created. Find people by name or by conditions, tick them and press Add.", "ok"); }
    }, "Create");
    setTimeout(function () { nameIn.focus(); }, 0);
  }

  // --- Edit -----------------------------------------------------------------------------

  function fieldsFor(type) { return ((st.cat && st.cat.types[type]) || { fields: [] }).fields; }
  function fieldInfo(type, name) {
    var f = fieldsFor(type);
    for (var i = 0; i < f.length; i++) if (f[i].field === name) return f[i];
    return null;
  }
  function typeOptions() { return Object.keys(st.cat.types).map(function (t) { return [t, st.cat.types[t].label]; }); }
  function blankCondition() { return { field: "", op: "", value: null }; }
  function noTypeLabel(f, opt) { return opt === "__none__" ? (f.noTypeLabel || "No type") : opt; }

  function showScreen(name) {
    st.screen = name;
    $("lv_index").hidden = name !== "index";
    $("lv_edit").hidden = name !== "edit";
    if (name !== "edit") closeDrawer();
    writeHash();
  }

  async function openEdit(id, force, isNew) {
    if (!force && !(await leaveEdit())) return;
    try {
      var d = await busy($("lv_root"), api("/lists/" + enc(id)));
      st.details[id] = null;
      st.edit = {
        id: id, detail: d, recipe: openedRecipe(d.list.recipe),
        isNew: !!isNew, dirty: false, counts: {}, liveSeq: 0, liveTimer: null, live: null,
        mem: { limit: 50, total: 0, all: null, ticked: {}, rows: [], seq: 0 },
        drawer: { type: "all", found: [], keys: [], ticked: {}, find: freshMatch("lead") }
      };
      // Each saved group's sentence, for one that today's panel cannot show.
      st.edit.said = new Map();
      ["include", "exclude"].forEach(function (side) {
        st.edit.recipe[side].forEach(function (g, i) { st.edit.said.set(g, ((d.sentences || {})[side] || [])[i]); });
      });
      st.edit.saved = JSON.stringify(outRecipe(st.edit.recipe));
      st.sel = id;
      // Each list's members open with an empty search.
      if (st.memGrid) { st.memQuiet = true; st.memGrid.bar.clearSearch(); st.memQuiet = false; }
      showScreen("edit");
      renderEdit();
      loadUsed();
      if (d.list.kind === "static") await loadEditMembers();
      window.scrollTo(0, 0);
    } catch (e) { notice(e.message, "error"); }
  }

  async function reopenEdit() { if (st.edit) await openEdit(st.edit.id, true); }

  async function leaveEdit() {
    if (!st.edit || !st.edit.dirty) return true;
    var leave = !!(await ask("Unsaved changes", "\"" + st.edit.detail.list.name + "\" has changes that are not saved. Leave them?", { ok: "Leave them" }));
    if (leave) st.edit.dirty = false;
    return leave;
  }

  async function backToIndex() {
    if (!(await leaveEdit())) return;
    st.edit = null;
    showScreen("index");
    await loadLists();
    var tr = st.sel && rowFor(st.sel);
    if (tr) tr.focus();
  }

  function isDynamic() { return st.edit && st.edit.detail.list.kind === "dynamic"; }

  function renderEdit() {
    var d = st.edit.detail, l = d.list, dynamic = isDynamic();
    var kb = $("lv_eKind"); kb.textContent = ""; kb.appendChild(kindBadge(l.kind));
    $("lv_eName").value = l.name;
    $("lv_eNotes").value = l.notes || "";
    $("lv_eView").href = viewUrl(l.id); $("lv_eView").target = viewTab(l.id);
    text($("lv_retireBtn"), l.status === "retired" ? "Reactivate" : "Retire");
    var note = $("lv_eNote"), msgs = [];
    $("lv_eReady").hidden = !l.system;
    if (l.status === "retired") msgs.push("This list is retired: no campaign can choose it, and it cannot be changed. Reactivate it under More.");
    if (l.needsRebuild) msgs.push("This list was built with steps the new builder does not have. Check who is on it, then Save list.");
    (d.problems || []).forEach(function (p) {
      if (p.side !== "include" || p.group) { msgs.push(plainWords(p.message)); return; }
      // No Include group yet: nothing is wrong with a list made a moment ago (#168).
      if (!st.edit.isNew) msgs.push("This list includes nobody yet. Under Include, press + Records matching conditions or another of the buttons there.");
    });
    note.textContent = "";
    msgs.forEach(function (m) { note.appendChild(el("p", null, m)); });
    note.hidden = !msgs.length;
    renderCopy(l);
    columnsButton();
    $("lv_eWho").hidden = !dynamic;
    $("lv_eMembers").hidden = dynamic;
    $("lv_eDiff").hidden = true;
    if (dynamic) renderGroups();
    renderLive();
    setDirty(false);
  }

  function renderCopy(l) {
    $("lv_eCc").hidden = !copyOn();
    if (!copyOn()) return;
    $("lv_eCcSwitch").setAttribute("aria-checked", l.ccSync ? "true" : "false");
    var failed = l.ccLastSync && l.ccLastSync.ok === false;
    var s = $("lv_eCcStatus");
    s.className = failed ? "lv__error" : "lv__muted";
    text(s, (l.ccStatus || "") + (l.ccLastSyncAt && l.ccSync ? " Last sync " + fmtDate(l.ccLastSyncAt) + "." : ""));
  }

  function setDirty(on, what) {
    st.edit.dirty = on;
    $("lv_saveBar").hidden = !on;
    if (on) text($("lv_saveText"), what || "Unsaved changes");
  }

  function changed(what) { setDirty(true, what); scheduleLive(); }

  // --- the builder -----------------------------------------------------------------

  function addGroup(side, kind) {
    var l = st.edit.detail.list;
    if (l.status === "retired" || l.system) { notice(l.system ? "A ready-made list cannot be changed — Copy it under More." : "A retired list cannot be changed — reactivate it first.", "warn"); return; }
    var g = blankGroup(kind);
    st.edit.recipe[side].push(g);
    changed("Unsaved changes — a group added");
    renderGroups();
  }

  function blankGroup(kind) {
    if (kind === "list") return { kind: "list", listId: "" };
    if (kind === "import") return { kind: "import", type: "lead", values: [] };
    if (kind === "associated") return { kind: "associated", partners: [], funders: [], reasons: [], every: false, names: {} };
    if (kind === "attended") return { kind: "attended", events: [], status: "attended", every: false, names: {} };
    return freshMatch("lead");
  }

  // The chosen partners, funders or events as removable tags, with a picker to
  // add one. Names are kept in the group so the list view never asks the CRM.
  function chooser(g, key, options, placeholder) {
    var wrap = el("div", "lv__ticks lv__indent");
    (g[key] || []).forEach(function (id, j) {
      var tag = el("span", "lv__tick is-on", g.names[id] || id);
      var x = el("button", "cm__rowbtn", "×"); x.type = "button"; x.setAttribute("aria-label", "Remove " + (g.names[id] || id));
      x.addEventListener("click", function () { g[key].splice(j, 1); changed(); renderGroups(); });
      tag.appendChild(x); wrap.appendChild(tag);
    });
    var opts = [["", placeholder]].concat((options || []).filter(function (o) { return (g[key] || []).indexOf(o.id) < 0; })
      .map(function (o) { return [o.id, o.name]; }));
    wrap.appendChild(selectBox(opts, "", function (v) {
      if (!v) return;
      var o = (options || []).filter(function (x) { return x.id === v; })[0];
      g[key].push(v); g.names[v] = o ? o.name : v; changed(); renderGroups();
    }, placeholder));
    return wrap;
  }

  function orgGroupBody(g, card) {
    var orgs = (st.cat && st.cat.orgs) || {};
    if (g.kind === "associated") {
      card.appendChild(el("div", "lv__lab lv__indent", "Partners"));
      card.appendChild(chooser(g, "partners", orgs.partners, "+ Add a partner"));
      card.appendChild(el("div", "lv__lab lv__indent", "Funders"));
      card.appendChild(chooser(g, "funders", orgs.funders, "+ Add a funder"));
      var reasons = el("div", "lv__ticks lv__indent");
      reasons.appendChild(el("span", "lv__muted", "Only when they"));
      (orgs.reasons || []).forEach(function (r) {
        var on = g.reasons.indexOf(r.value) >= 0;
        var lab = el("label", "lv__tick" + (on ? " is-on" : ""));
        var cb = document.createElement("input"); cb.type = "checkbox"; cb.checked = on;
        cb.addEventListener("change", function () {
          var at = g.reasons.indexOf(r.value);
          if (cb.checked && at < 0) g.reasons.push(r.value);
          if (!cb.checked && at >= 0) g.reasons.splice(at, 1);
          changed(); renderGroups();
        });
        lab.appendChild(cb); lab.appendChild(document.createTextNode(r.label)); reasons.appendChild(lab);
      });
      reasons.appendChild(el("span", "lv__muted", "— none ticked means any reason"));
      card.appendChild(reasons);
    } else {
      card.appendChild(chooser(g, "events", orgs.events, "+ Add an event"));
      var st2 = el("div", "lv__ticks lv__indent");
      st2.appendChild(selectBox([["attended", "who attended"], ["registered", "who registered (attended or not)"]], g.status,
        function (v) { g.status = v; changed(); renderGroups(); }, "Attended or registered"));
      card.appendChild(st2);
    }
    var every = el("label", "cm__check lv__indent");
    var cb = document.createElement("input"); cb.type = "checkbox"; cb.checked = !!g.every;
    cb.addEventListener("change", function () { g.every = cb.checked; changed(); });
    every.appendChild(cb);
    every.appendChild(document.createTextNode(" Every contact at the company, not only the person"));
    card.appendChild(every);
  }

  function renderGroups(focus) {
    if (building()) keepFocus($("lv_eWho"), focus, drawGroups);
    else drawGroups();
  }

  function drawGroups() {
    ["include", "exclude"].forEach(function (side) {
      var host = $(side === "include" ? "lv_eInc" : "lv_eExc");
      host.textContent = "";
      var gs = st.edit.recipe[side];
      if (!gs.length) host.appendChild(el("p", "lv__plain", side === "include" ? "No groups yet — add one below." : "Nobody is left out."));
      gs.forEach(function (g, i) {
        if (i) host.appendChild(el("div", "lv__or", "or"));
        host.appendChild(groupCard(side, g, i));
      });
    });
  }

  function groupCount(side, i) {
    var c = st.edit.counts[side + (i + 1)];
    if (!c) return "";
    return (side === "include" ? num(c.count) : "− " + num(c.count)) + (c.unmatched ? " · " + plural(c.unmatched, "row") + " matched nothing" : "");
  }

  function groupCard(side, g, i) {
    var card = el("div", "lv__group" + (side === "exclude" ? " lv__group--out" : ""));
    var head = el("div", "lv__ghead");
    head.appendChild(selectBox((st.cat.groupKinds || []).filter(function (k) { return k.kind !== "builtin" || g.kind === "builtin"; })
      .map(function (k) { return [k.kind, k.label]; }), g.kind, function (v) {
      var fresh = blankGroup(v);
      Object.keys(g).forEach(function (k) { delete g[k]; });
      Object.keys(fresh).forEach(function (k) { g[k] = fresh[k]; });
      changed(); renderGroups();
    }, "Kind of group"));
    if (g.kind === "associated" || g.kind === "attended" || g.kind === "builtin") {
      var cnt0 = el("span", "lv__gcount", groupCount(side, i));
      cnt0.setAttribute("data-count", side + (i + 1));
      head.appendChild(cnt0);
      var del0 = el("button", "cm__rowbtn", "Remove group"); del0.type = "button";
      del0.addEventListener("click", function () { st.edit.recipe[side].splice(i, 1); st.edit.counts = {}; changed("Unsaved changes — a group removed"); renderGroups(); });
      head.appendChild(del0);
      card.appendChild(head);
      if (g.kind !== "builtin") orgGroupBody(g, card);
      return card;
    }
    if (g.kind === "list") {
      var lists = [["", "— choose a list —"]].concat(st.lists.filter(function (l) {
        return l.id !== st.edit.id && (l.status !== "retired" || l.id === g.listId);
      }).map(function (l) { return [l.id, l.name + (l.kind === "static" ? " (static)" : " (dynamic)")]; }));
      head.appendChild(selectBox(lists, g.listId || "", function (v) { g.listId = v; changed(); }, "Which list"));
    } else {
      head.appendChild(selectBox(typeOptions(), g.type, function (v) {
        g.type = v; if (g.kind === "match") resetConditions(g); changed(); renderGroups();
      }, "Record type"));
      if (g.kind === "match") head.appendChild(el("span", "lv__muted", "where"));
    }
    var cnt = el("span", "lv__gcount", groupCount(side, i));
    cnt.setAttribute("data-count", side + (i + 1));
    head.appendChild(cnt);
    var del = el("button", "cm__rowbtn", "Remove group"); del.type = "button";
    del.addEventListener("click", function () { st.edit.recipe[side].splice(i, 1); st.edit.counts = {}; changed("Unsaved changes — a group removed"); renderGroups(); });
    head.appendChild(del);
    card.appendChild(head);
    if (g.kind === "list") return card;
    if (g.kind === "import") { card.appendChild(importBox(g)); return card; }
    if (building()) { treeBox(g, card, side + i, function () { changed(); }, renderGroups, side === "include"); return card; }
    if (g.tree) { nestedAsWords(card, g); return card; }
    conditionRows(g, card, function () { changed(); }, renderGroups);
    if (side === "include" && g.type === "contact") {
      card.appendChild(el("p", "lv__hint lv__indent", "A group of contacts must name the contact types it reaches: add a condition \"Contact type includes any of …\"."));
    }
    return card;
  }

  // --- the builder with Campaign list query on (#141, task 4) ---------------------
  // The catalogue then says engine "database" and carries every field a list
  // may use. A match group is held as one tree of "all of" and "any of" sets
  // (CBMListRules, at the top of this file) and leaves the page as it was
  // saved. With the switch off none of this runs: today's panel is below.

  function building() { return !!(st.cat && st.cat.engine === "database" && st.cat.fieldCatalogue); }
  function openedRecipe(r) { r = r || { include: [], exclude: [] }; return building() ? R.openRecipe(r) : JSON.parse(JSON.stringify(r)); }
  function outRecipe(r) { return building() ? R.closeRecipe(r) : r; }
  function resetConditions(g) {
    if (building()) g.tree = { all: [R.blank()] };
    else { g.conditions = [blankCondition()]; delete g.tree; }
  }
  function freshMatch(type) { var g = { kind: "match", type: type }; resetConditions(g); return g; }
  function oneOf(type) { return TYPE_ONE[type] || type; }
  function found(type, name) { return name ? R.lookup(st.cat.fieldCatalogue, type, name) : null; }
  function whereWords(type, links) { return R.pathWords(st.cat.fieldCatalogue, oneOf(type), type, links); }
  // The names lists have used for a field ("Arrived" for the CRM's "Created
  // at"): the sentence on the list still says them, so the search knows them.
  function aliasesOf(type) {
    var out = {};
    fieldsFor(type).forEach(function (f) { out[f.field] = f.label; });
    return out;
  }
  // A server message may quote a field's internal name; a member never reads one.
  function plainWords(msg) {
    return building() ? String(msg || "").replace(/\b(the|The) field ['"][^'"]*['"]/g, function (_, the) { return the === "The" ? "A field" : "a field"; }) : msg;
  }

  function missingIn(g) {
    return R.conditionsIn(g.tree).map(function (c) {
      var f = found(g.type, c.field);
      return { cond: c, label: f ? f.label : "", why: R.missing(c, f && f.field) };
    }).filter(function (m) { return m.why; });
  }
  function groupMissing(g) {
    if (!R.conditionsIn(g.tree).length) return "A group has no conditions. Add one, or remove the group.";
    var m = missingIn(g)[0];
    return !m ? "" : m.cond.field ? m.label + ": " + m.why.charAt(0).toLowerCase() + m.why.slice(1) : "Choose a field for each condition.";
  }
  // Save with something unfinished: say how many, mark each, go to the first.
  function refuseMissing() {
    var n = 0, r = st.edit.recipe;
    r.include.concat(r.exclude).forEach(function (g) {
      if (g.kind === "match") n += R.conditionsIn(g.tree).length ? missingIn(g).length : 1;
    });
    if (!n) return false;
    st.edit.showMissing = true;
    renderGroups();
    var first = document.querySelector("#lv_eWho .lv__need:not([hidden])");
    var words = n === 1 ? "One condition is not finished. Complete it or remove it, then save again."
                        : n + " conditions are not finished. Complete or remove them, then save again.";
    function goTo() {
      var box = first && first.closest(".lv__c").querySelector(".is-blank, .lv__val input, .lv__choices input");
      if (first) first.scrollIntoView({ block: "center" });
      if (box) box.focus();
    }
    goTo();
    if (window.CBMDialog) CBMDialog.message({ title: "The list was not saved", text: words }).then(goTo);
    else notice("The list was not saved. " + words, "warn");
    return true;
  }

  // A redraw replaces every control: the keyboard goes back to where it was,
  // or to the control the change calls for next.
  function keepFocus(host, want, draw) {
    var at = document.activeElement;
    if (typeof want !== "string") want = at && host.contains(at) ? at.getAttribute("data-k") : null;
    draw();
    if (!want) return;
    var all = host.querySelectorAll("[data-k]");
    for (var i = 0; i < all.length; i++) if (all[i].getAttribute("data-k") === want) { all[i].focus(); return; }
  }
  function keyed(node, k) { node.setAttribute("data-k", k); return node; }
  function smallButton(label, k, run, aria) {
    var b = keyed(el("button", "cbm-button cbm-button--secondary lv__sbtn", label), k);
    b.type = "button";
    if (aria) b.setAttribute("aria-label", aria);
    b.addEventListener("click", run);
    return b;
  }

  function contactTypeField() {
    var t = st.cat.fieldCatalogue.types.contact, rec = t && st.cat.fieldCatalogue.records[t.entity];
    return rec ? rec.fields.filter(function (f) { return f.noTypeLabel; })[0] : null;
  }

  function treeBox(g, host, key, onChange, redraw, include) {
    host.appendChild(setBox(g, g.tree, null, key, 1, onChange, redraw));
    var ct = include && g.type === "contact" && contactTypeField();
    if (ct && !R.always(g.tree, function (c) { return c.field === ct.field && c.op === "anyOf"; })) {
      var p = el("div", "lv__typehint");
      p.appendChild(el("span", "lv__muted", "A group of contacts must say which contact types it reaches."));
      p.appendChild(smallButton("Add " + ct.label, key + "/type", function () {
        var cond = { field: ct.field, op: "anyOf", value: null };
        if (R.joinOf(g.tree) === "all") {
          // An empty first condition is filled in, not left behind.
          if (g.tree.all.length === 1 && !R.isSet(g.tree.all[0]) && !g.tree.all[0].field) g.tree.all = [cond];
          else g.tree.all.unshift(cond);
        } else g.tree = { all: [cond, g.tree] };
        onChange(); redraw(key + "/0/test");
      }));
      host.appendChild(p);
    }
  }

  // One set: its word, its conditions and the sets inside it, and what adds more.
  function setBox(g, set, parent, key, depth, onChange, redraw) {
    var join = R.joinOf(set), items = R.itemsOf(set);
    var box = el("div", "lv__set" + (parent ? " lv__set--in" : ""));
    box.setAttribute("role", "group");
    box.setAttribute("aria-label", join === "all" ? "All of these conditions" : "Any of these conditions");
    var head = el("div", "lv__sethead");
    head.appendChild(keyed(selectBox([["all", "All of"], ["any", "Any of"]], join, function (v) {
      R.setJoin(set, v); onChange(); redraw();
    }, "Must all of these conditions hold, or any one of them?"), key + "/join"));
    head.appendChild(el("span", "lv__muted", join === "all" ? "these must be true" : "these may be true: one is enough"));
    if (parent) {
      head.appendChild(el("span", "lv__grow"));
      head.appendChild(smallButton("Remove set", key + "/drop", function () { R.takeOut(g.tree, parent, set); onChange(); redraw(); },
                                   "Remove this set and the conditions in it"));
    }
    box.appendChild(head);
    items.forEach(function (item, j) {
      if (j) box.appendChild(el("div", "lv__joinword", join === "all" ? "and" : "or"));
      var k = key + "/" + j;
      box.appendChild(R.isSet(item) ? setBox(g, item, set, k, depth + 1, onChange, redraw) : condBox(g, item, set, k, onChange, redraw));
    });
    if (join === "all") sharedManyNotes(g, items).forEach(function (t) { box.appendChild(el("p", "lv__hint", t)); });
    var foot = el("div", "lv__addrow");
    foot.appendChild(smallButton("+ Condition", key + "/add", function () {
      if (full(g)) return;
      items.push(R.blank()); onChange(); redraw(key + "/" + (items.length - 1) + "/field");
    }));
    foot.appendChild(smallButton("+ Set of conditions", key + "/addset", function () {
      if (full(g)) return;
      if (depth >= R.MAX_DEPTH) { notice("Sets can be placed inside one another " + R.MAX_DEPTH + " deep, and this one is at that depth. Add a condition here, or add the set further out.", "warn"); return; }
      // The other word: a set of the same word inside this one would add nothing.
      items.push(join === "all" ? { any: [R.blank()] } : { all: [R.blank()] });
      onChange(); redraw(key + "/" + (items.length - 1) + "/0/field");
    }, "Add a set of conditions inside this one"));
    box.appendChild(foot);
    return box;
  }
  function full(g) {
    if (R.conditionsIn(g.tree).length < R.MAX_CONDITIONS) return false;
    notice("A group holds at most " + R.MAX_CONDITIONS + " conditions. Split it into two groups.", "warn");
    return true;
  }

  // --- Move (141.10): one condition to another place ---------------------------------
  // The pop-up shows the list's groups and the sets in them, in the page's
  // order. Every place is a button; a group that cannot take the condition
  // says why, there and when pressed.

  function valueWords(f, cond) {
    if (R.NO_VALUE.indexOf(cond.op) >= 0) return "";
    var link = f.field.family === "link", all;
    if (link || (f.field.options || []).length) all = chosenOf(cond).map(function (v) {
      return link ? st.names[f.field.target + ":" + v] || "a chosen record" : noTypeLabel(f.field, v);
    });
    else all = [].concat(cond.value == null ? [] : cond.value).map(String);
    return all.slice(0, 3).join(" or ") + (all.length > 3 ? " or " + (all.length - 3) + " more" : "");
  }
  function condWords(g, cond) {
    var f = found(g.type, cond.field);
    if (!f) return cond.field ? "A field that is no longer offered" : "A condition with no field yet";
    var op = f.field.operators.filter(function (o) { return o.op === cond.op; })[0], value = valueWords(f, cond);
    // "within the last N days" with its number in place.
    if (op && value && /\bN days\b/.test(op.label)) return f.label + " " + op.label.replace("N days", value === "1" ? "1 day" : value + " days");
    return f.label + (op ? " " + op.label : "") + (value ? " " + value : "");
  }
  function setWords(g, set) {
    var items = R.itemsOf(set), more = items.length - 2;
    return items.slice(0, 2).map(function (x) {
      return R.isSet(x) ? "a set of " + plural(R.conditionsIn(x).length, "condition") : condWords(g, x);
    }).join(R.joinOf(set) === "all" ? " and " : " or ") + (more > 0 ? ", and " + more + " more" : "");
  }
  function itemWords(g, x) {
    if (R.isSet(x)) return "the set \"" + setWords(g, x) + "\"";
    return found(g.type, x.field) ? condWords(g, x) : condWords(g, x).replace(/^A /, "a ");
  }
  function quoted(g, x) { return R.isSet(x) ? itemWords(g, x) : "\"" + condWords(g, x) + "\""; }
  // The groups a condition can move among, each with the start of its controls' keys.
  function moveGroups(g) {
    if (g === st.edit.drawer.find) return [{ g: g, key: "find", name: "This search" }];
    var out = [];
    ["include", "exclude"].forEach(function (side) {
      st.edit.recipe[side].forEach(function (x, i) {
        if (x.kind === "match") out.push({ g: x, key: side + i, name: (side === "include" ? "Include" : "Leave out") + " group " + (i + 1) });
      });
    });
    return out;
  }
  function stopWords(why, g) {
    if (why === "type") return "This group looks at a different kind of record. A condition moves only between " + oneOf(g.type) +
      " groups. Add a new condition to this group instead.";
    if (why === "last") return "The group it is in would be left with no conditions. Add another condition there first.";
    return "This group already holds " + R.MAX_CONDITIONS + " conditions, the most a group can hold.";
  }

  function openMove(g, cond, onChange, redraw) {
    var pop = null, first = null, places = 0, body = el("div", "lv lv__move");
    body.appendChild(el("p", "lv__movewhat", condWords(g, cond)));
    body.appendChild(el("p", "lv__hint", "Choose where the condition goes. The order inside a set never changes who is on the list." +
      (R.itemsOf(g.tree).indexOf(cond) < 0 && R.placesIn(R.parentOf(g.tree, cond), cond).length === 1 ? " It is the only condition in its set, so the empty set is removed." : "")));

    function go(to, set, at) {
      pop.close();
      R.moveTo(g, cond, set, at);
      onChange();
      // The keyboard follows the condition to its new place.
      var k = [to.key].concat(R.pathOf(to.g.tree, cond)).join("/") + "/move";
      redraw(k);
      var b = document.querySelector('[data-k="' + k + '"]');
      if (!b) return;
      b.scrollIntoView({ block: "nearest" });
      text(b, "Moved ✓");
      setTimeout(function () { text(b, "Move"); }, 2000);
    }
    function place(host, words, why, run) {
      var li = el("li"), b = el("button", "lv__place"); b.type = "button";
      b.appendChild(el("span", "lv__optname", words));
      if (why) b.appendChild(el("span", "lv__optat", why));
      b.addEventListener("click", why ? function () { pop.say(why); } : run);
      if (!why && !first) first = b;
      places += 1; li.appendChild(b); host.appendChild(li);
    }
    function setPlaces(host, to, set) {
      var all = R.joinOf(set) === "all", items = R.itemsOf(set), fx = R.moveEffects(g, cond, set);
      var name = all ? "All of these must be true" : "Any of these: one is enough", ul = el("ul", "lv__places");
      host.appendChild(el("p", "lv__placeset", name));
      if (fx.joined) host.appendChild(el("p", "lv__hint", "This set needs " + quoted(to.g, fx.joined) + " now. With a second condition beside it, either one is enough."));
      if (fx.alone) host.appendChild(el("p", "lv__hint", "A move here leaves " + quoted(g, fx.alone) + " alone in an \"any of\" set. That set then needs it."));
      ul.setAttribute("aria-label", name);
      host.appendChild(ul);
      R.placesIn(set, cond).forEach(function (p) {
        if (p.here) ul.appendChild(el("li", "lv__placehere", condWords(g, cond) + " (here now)"));
        else if (p.set) { var li = el("li", "lv__placein"); ul.appendChild(li); setPlaces(li, to, p.set); }
        else place(ul, p.blank ? "In place of the empty condition" : p.at ? "After " + itemWords(to.g, items[p.at - 1]) : "First, before " + itemWords(to.g, items[0]),
                   "", function () { go(to, set, p.at); });
      });
    }
    moveGroups(g).forEach(function (to) {
      var stop = R.moveStop(g, to.g), box = el("section", "lv__placegroup");
      box.appendChild(el("h3", "lv__placeh", to.name + ": " + st.cat.types[to.g.type].label + (to.g === g && to.key !== "find" ? ", the group it is in" : "")));
      body.appendChild(box);
      if (!stop) { setPlaces(box, to, to.g.tree); return; }
      // What stops a whole group is said once.
      var ul = el("ul", "lv__places"); box.appendChild(ul);
      place(ul, setWords(to.g, to.g.tree), stopWords(stop, g));
    });
    if (!places) {
      notice("There is nowhere else to move this condition. Add another condition, or press + Set of conditions to make a set to move it into.", "warn");
      return;
    }
    pop = popUp("Move a condition", body);
    (first || body.querySelector("button")).focus();
  }

  // Two conditions through the same link to many records are each met by any
  // one of those records, not by one record that meets both.
  function sharedManyNotes(g, items) {
    var seen = {}, out = [];
    items.forEach(function (c) {
      var f = R.isSet(c) ? null : found(g.type, c.field);
      if (!f || !R.manyLinks(f.links).length) return;
      var at = whereWords(g.type, f.links);
      seen[at] = (seen[at] || 0) + 1;
      if (seen[at] === 2) out.push("More than one condition here reads " + at + ". Each is checked on its own, so a different linked record may meet each one.");
    });
    return out;
  }

  function condBox(g, cond, set, k, changedHere, redraw) {
    var f = found(g.type, cond.field), row = el("div", "lv__c"), line = el("div", "lv__cline"), need = el("p", "lv__error lv__need");
    // What is still missing, shown once a save or a search was refused for it.
    function tell() {
      var why = R.missing(cond, f && f.field);
      text(need, why); need.hidden = !why || !(st.edit && st.edit.showMissing);
    }
    function onChange() { tell(); changedHere(); }
    var pick = keyed(el("button", "lv__fieldbtn" + (cond.field ? "" : " is-blank")), k + "/field");
    pick.type = "button";
    pick.setAttribute("aria-haspopup", "dialog");
    if (f) {
      pick.appendChild(el("span", "lv__fieldname", f.label));
      pick.appendChild(el("span", "lv__fieldat", whereWords(g.type, f.links)));
      pick.setAttribute("aria-label", "Field: " + f.label + ", from " + whereWords(g.type, f.links) + ". Press to change it.");
    } else pick.appendChild(el("span", "lv__fieldname", cond.field ? "A field that is no longer offered" : "Choose a field"));
    pick.addEventListener("click", function () {
      openPicker(g.type, f, function (hit) {
        if (hit.name !== cond.field) { cond.field = hit.name; cond.op = hit.field.operators[0].op; cond.value = null; onChange(); }
        redraw(k + "/test");
      });
    });
    line.appendChild(pick);
    if (f) {
      var tests = f.field.operators.map(function (o) { return [o.op, o.label]; });
      if (!tests.some(function (o) { return o[0] === cond.op; })) tests.unshift([cond.op, "Choose a test"]);
      line.appendChild(keyed(selectBox(tests, cond.op, function (v) {
        // Two tests that take the same kind of value keep it.
        var same = valueShape(f.field, v) === valueShape(f.field, cond.op);
        cond.op = v; if (!same) cond.value = null;
        onChange(); redraw();
      }, "Test for " + f.label), k + "/test"));
      line.appendChild(valueBox(g, f, cond, k + "/value", onChange));
    }
    var move = smallButton("Move", k + "/move", function () { openMove(g, cond, onChange, redraw); }, "Move the condition" + (f ? " on " + f.label : ""));
    move.setAttribute("aria-haspopup", "dialog");
    line.appendChild(move);
    line.appendChild(smallButton("Remove", k + "/x", function () {
      if (R.conditionsIn(g.tree).length === 1) { notice(g === (st.edit && st.edit.drawer.find) ? "A search needs at least one condition." : "A group needs at least one condition. Use Remove group to take the whole group away.", "warn"); return; }
      R.takeOut(g.tree, set, cond); onChange(); redraw(k.replace(/\/\d+$/, "") + "/add");
    }, "Remove the condition" + (f ? " on " + f.label : "")));
    row.appendChild(line);
    if (f && R.manyLinks(f.links).length)
      row.appendChild(el("p", "lv__hint", "Met when at least one of the linked records matches (" + R.manyLinks(f.links).map(function (l) { return l.label; }).join(", ") + ")."));
    if (cond.field && !f) row.appendChild(el("p", "lv__error", "The CRM no longer has this field, or an administrator has withheld it. Choose another field or remove the condition."));
    tell();
    row.appendChild(need);
    return row;
  }

  function valueShape(field, op) {
    if (R.NO_VALUE.indexOf(op) >= 0) return "none";
    if (["in", "notIn", "anyOf", "noneOf"].indexOf(op) >= 0) return "several";
    if (op === "after" || op === "before") return "date";
    if (op === "lastDays" || op === "olderDays") return "days";
    return op === "atLeast" || op === "atMost" ? "number" : "text";
  }

  function valueBox(g, f, cond, k, onChange) {
    var shape = valueShape(f.field, cond.op);
    if (shape === "none") return el("span");
    if (shape === "several" && f.field.family === "link") return recordChoices(g, f, cond, k, onChange);
    if (shape === "several" && (f.field.options || []).length) return choices(f, cond, k, onChange);
    var wrap = el("span", "lv__val"), input = keyed(el("input"), k);
    input.type = shape === "date" ? "date" : shape === "days" || shape === "number" ? "number" : "text";
    if (input.type === "number") { input.className = "lv__numin"; input.step = shape === "days" ? "1" : "any"; if (shape === "days") input.min = "0"; }
    if (shape === "several") input.placeholder = "Separate with commas";
    input.setAttribute("aria-label", "Value for " + f.label);
    input.value = cond.value == null ? "" : Array.isArray(cond.value) ? cond.value.join(", ") : String(cond.value);
    input.addEventListener("input", function () { cond.value = input.value; onChange(); });
    wrap.appendChild(input);
    if (shape === "days") wrap.appendChild(el("span", "lv__muted", "days"));
    return wrap;
  }

  function tickBox(value, label, cond, k, onChange) {
    var chosen = Array.isArray(cond.value) ? cond.value : [];
    var lab = el("label", "lv__tick" + (chosen.indexOf(value) >= 0 ? " is-on" : "")), cb = el("input");
    cb.type = "checkbox"; cb.checked = chosen.indexOf(value) >= 0; keyed(cb, k + "/" + value);
    cb.addEventListener("change", function () {
      var now = (Array.isArray(cond.value) ? cond.value : []).filter(function (v) { return v !== value; });
      if (cb.checked) now.push(value);
      cond.value = now;
      lab.classList.toggle("is-on", cb.checked);
      onChange();
    });
    lab.appendChild(cb); lab.appendChild(document.createTextNode(label));
    return lab;
  }
  function chosenOf(cond) { return Array.isArray(cond.value) ? cond.value.slice() : cond.value ? String(cond.value).split(",").map(function (v) { return v.trim(); }).filter(Boolean) : []; }
  function narrowBox(label, k, onType) {
    var q = keyed(el("input", "lv__narrow"), k); q.type = "search"; q.autocomplete = "off"; q.placeholder = "Type to narrow";
    q.setAttribute("aria-label", label);
    q.addEventListener("input", function () { onType(q.value); });
    return q;
  }

  // The CRM's own choices, as tick boxes; more than twelve get a box to narrow them.
  function choices(f, cond, k, onChange) {
    var wrap = el("div", "lv__choices"), box = el("div", "lv__ticks lv__ticks--box");
    box.setAttribute("role", "group"); box.setAttribute("aria-label", "Values for " + f.label);
    if (!Array.isArray(cond.value)) { var typed = chosenOf(cond); if (typed.length) cond.value = typed; }
    var options = f.field.options.slice();
    // A saved value the CRM no longer lists stays in view, so it can be unticked.
    var gone = chosenOf(cond).filter(function (v) { return options.indexOf(v) < 0; });
    function draw(q) {
      var words = R.wordsOf(q), shown = 0;
      box.textContent = "";
      gone.concat(options).forEach(function (o) {
        var name = noTypeLabel(f.field, o) + (gone.indexOf(o) >= 0 ? " (no longer in the CRM's list)" : ""), t = R.fold(name);
        if (!words.every(function (w) { return t.indexOf(w) >= 0; })) return;
        shown++; box.appendChild(tickBox(o, name, cond, k, onChange));
      });
      if (!shown) box.appendChild(el("span", "lv__muted", "No value matches \"" + q + "\"."));
    }
    if (options.length > 12) wrap.appendChild(narrowBox("Narrow the values for " + f.label, k + "/narrow", draw));
    draw("");
    wrap.appendChild(box);
    return wrap;
  }

  // Records of a link, found by name: the ticked ones first, then what the search finds.
  function recordChoices(g, f, cond, k, onChange) {
    var wrap = el("div", "lv__choices"), box = el("div", "lv__ticks lv__ticks--box"), seq = 0, timer = null;
    box.setAttribute("role", "group"); box.setAttribute("aria-label", "Records for " + f.label);
    var note = el("span", "lv__muted lv__small"); note.setAttribute("role", "status");
    var ask = "/lists/search/choices?type=" + enc(g.type) + "&field=" + enc(f.name);
    function nameOf(id) { return st.names[f.field.target + ":" + id]; }
    function keep(rows) { (rows || []).forEach(function (r) { st.names[f.field.target + ":" + r.value] = r.label; }); }
    var curated = fieldInfo(g.type, f.name);
    if (curated) keep(curated.options);
    function draw(rows) {
      var chosen = chosenOf(cond);
      box.textContent = "";
      chosen.forEach(function (id) { box.appendChild(tickBox(id, nameOf(id) || "Reading the name…", cond, k, onChange)); });
      (rows || []).forEach(function (r) { if (chosen.indexOf(r.value) < 0) box.appendChild(tickBox(r.value, r.label, cond, k, onChange)); });
    }
    async function read(q) {
      var mine = ++seq;
      text(note, "Searching…");
      try {
        var res = await api(ask + "&q=" + enc(q));
        if (mine !== seq) return;
        keep(res.choices); draw(res.choices);
        text(note, res.choices.length ? (res.more ? "The first " + res.choices.length + " are shown. Type more of the name to find others." : "") : q ? "No name matches \"" + q + "\"." : "There are no records to choose from.");
      } catch (err) { if (mine === seq) text(note, plainWords(err.message)); }
    }
    async function readNames(ids) {
      try { keep((await api(ask + "&ids=" + enc(ids.join(",")))).choices); } catch (_) { /* said below */ }
      ids.forEach(function (id) { if (!nameOf(id)) st.names[f.field.target + ":" + id] = "A record that can no longer be read"; });
      if (!seq) draw([]);
    }
    var q = narrowBox("Find a record for " + f.label + " by name", k, function (v) { clearTimeout(timer); timer = setTimeout(function () { read(v.trim()); }, 300); });
    q.placeholder = "Type a name";
    q.addEventListener("focus", function () { if (!seq) read(""); });
    wrap.appendChild(q); wrap.appendChild(box); wrap.appendChild(note);
    draw([]);
    var unnamed = chosenOf(cond).filter(function (id) { return !nameOf(id); });
    if (unnamed.length) readNames(unnamed);
    return wrap;
  }

  // The page's pop-up (CBMDialog), or the browser's own dialog drawn the same
  // way where the shared one is not loaded (UI-18).
  // ``more`` (the columns): {main: {label, run}, onCloseRequest}. The pop-up
  // says a message, or asks a question, in its foot (say, ask).
  function popUp(title, body, more) {
    more = more || {};
    if (window.CBMDialog) return CBMDialog.open({ title: title, body: body, close: "Cancel", onCloseRequest: more.onCloseRequest,
      actions: more.main ? [{ label: more.main.label, main: true, run: function (d) { return more.main.run(d); } }] : [] });
    var opener = document.activeElement, dlg = el("dialog", "lv__dlg"), h = el("h2", "lv__dlgh", title);
    h.id = "lv_dlgH"; dlg.setAttribute("aria-labelledby", h.id);
    var mid = el("div", "lv__dlgb"); mid.appendChild(body);
    var foot = el("div", "lv__dlgf"), note = el("p", "lv__dlgnote"), buttons = el("div", "lv__dlgbtns");
    note.setAttribute("role", "alert"); note.setAttribute("data-cbm-inline", ""); note.hidden = true;
    foot.appendChild(note); foot.appendChild(buttons);
    function button(label, main, run) {
      var b = el("button", "cbm-button" + (main ? "" : " cbm-button--secondary"), label); b.type = "button";
      b.addEventListener("click", run); buttons.appendChild(b); return b;
    }
    function leave() { if (more.onCloseRequest) more.onCloseRequest(handle); else handle.close(); }
    function usual() {
      buttons.textContent = "";
      if (more.main) button(more.main.label, true, function () {
        Promise.resolve().then(function () { return more.main.run(handle); })
          .then(function (keep) { if (keep !== false) handle.close(); }, function (err) { handle.say(err.message); });
      });
      button("Cancel", false, leave);
    }
    dlg.appendChild(h); dlg.appendChild(mid); dlg.appendChild(foot);
    var handle = {
      el: dlg, close: function () { dlg.close(); dlg.remove(); if (opener && document.contains(opener)) opener.focus(); },
      say: function (words) { note.textContent = words || ""; note.hidden = !words; },
      ask: function (words, actions, back) {
        handle.say(words); buttons.textContent = "";
        actions.forEach(function (a) { button(a.label, false, a.run); });
        button(back, false, function () { handle.say(""); usual(); }).focus();
      }
    };
    usual();
    dlg.addEventListener("cancel", function (ev) { ev.preventDefault(); leave(); });
    document.body.appendChild(dlg);
    dlg.showModal();
    return handle;
  }

  // Choose a field: type part of its name, or open a linked record and read
  // what it holds. The search looks below the record that is open.
  function openPicker(type, now, onPick) {
    var pop = null, picker = fieldPicker(type, {
      cat: st.cat.fieldCatalogue, mark: function (name) { return now && now.name === name ? "Chosen now" : ""; },
      pick: function (x) { pop.close(); onPick(x); }, escape: function () { pop.close(); }
    });
    pop = popUp("Choose a field", picker.body);
    picker.draw();
    picker.focus();
  }

  // The picker itself. ``o``: cat, the fields it offers; mark(name), what a
  // field that is already in use says; pick(x); escape(); and extras(words),
  // rows of the host's own shown first: {title, rows: [{label, small, run}]}.
  function fieldPicker(type, o) {
    var cat = o.cat, aliases = aliasesOf(type), trail = [], rows = [], at = -1, timer = null;
    var body = el("div", "lv lv__pick");
    var crumbs = el("nav", "lv__crumbs"); crumbs.setAttribute("aria-label", "The record you are looking in");
    var bar = el("div", "lv__pickbar"), q = el("input"), clear = el("button", "cbm-button cbm-button--secondary lv__sbtn", "Clear");
    q.type = "text"; q.autocomplete = "off"; q.id = "lv_pickQ"; q.placeholder = "Type part of a name, for example: city";
    clear.type = "button";
    var qLab = el("label", "lv__picklab", "Find a field"); qLab.htmlFor = q.id;
    var status = el("p", "lv__muted lv__small lv__pickstatus"); status.setAttribute("role", "status");
    var list = el("div", "lv__picklist"); list.id = "lv_pickList"; list.setAttribute("role", "listbox"); list.setAttribute("aria-label", "Fields and linked records");
    [["role", "combobox"], ["aria-expanded", "true"], ["aria-controls", list.id], ["aria-autocomplete", "list"]].forEach(function (a) { q.setAttribute(a[0], a[1]); });
    bar.appendChild(q); bar.appendChild(clear);
    [crumbs, qLab, bar, status, list].forEach(function (n) { body.appendChild(n); });

    function mark(i, scroll) {
      if (rows[at]) { rows[at].node.classList.remove("is-at"); rows[at].node.setAttribute("aria-selected", "false"); }
      at = rows.length ? Math.max(0, Math.min(rows.length - 1, i)) : -1;
      if (at < 0) { q.removeAttribute("aria-activedescendant"); return; }
      rows[at].node.classList.add("is-at"); rows[at].node.setAttribute("aria-selected", "true");
      q.setAttribute("aria-activedescendant", rows[at].node.id);
      if (scroll) rows[at].node.scrollIntoView({ block: "nearest" });
    }
    function addRow(host, cls, name, small, run) {
      var n = el("div", "lv__opt " + cls); n.id = "lv_opt" + rows.length; n.setAttribute("role", "option"); n.setAttribute("aria-selected", "false");
      n.appendChild(el("span", "lv__optname", name));
      small.forEach(function (t) { if (t) n.appendChild(el("span", "lv__optat", t)); });
      n.addEventListener("click", run);
      rows.push({ node: n, run: run }); host.appendChild(n);
    }
    // Fields on the left, linked records beside them where the window is wide.
    function group(title, side) {
      var col = list.querySelector(side ? ".lv__pickside" : ".lv__pickmain");
      var g = el("div", "lv__optgroup"); g.setAttribute("role", "group"); g.setAttribute("aria-label", title);
      var h = el("div", "lv__optgrouph", title); h.setAttribute("aria-hidden", "true"); g.appendChild(h);
      var inner = el("div", "lv__opts"); inner.setAttribute("role", "presentation"); g.appendChild(inner);
      col.appendChild(g); return inner;
    }
    function fieldRow(host, x, withPath, label) {
      var marked = o.mark(x.name), alias = aliases[x.name], also = !label && alias && R.fold(alias) !== R.fold(x.label) ? "Also called " + alias : "";
      addRow(host, marked ? "is-now" : "", label || x.label, [withPath ? whereWords(type, x.links) : "", also, R.typeWords(x.field), marked], function () { o.pick(x); });
    }
    function linkRow(host, x, withPath) {
      var link = x.links[x.links.length - 1];
      addRow(host, "lv__opt--open", x.label + " ›", [withPath ? whereWords(type, x.links.slice(0, -1)) : "",
        "Opens " + x.record.label + (link.many ? ", many records" : "")], function () { goTo(x.names); });
      rows[rows.length - 1].link = true;
    }
    function goTo(names) { clearTimeout(timer); trail = names; q.value = ""; draw(); q.focus(); }

    function draw() {
      var open = R.browse(cat, type, trail), typed = q.value.trim();
      timer = null;
      crumbs.textContent = "";
      crumbs.appendChild(el("span", "lv__muted", "Looking in"));
      R.steps(cat, oneOf(type), type, open.at).forEach(function (name, i) {
        if (i) crumbs.appendChild(el("span", "lv__muted", "→"));
        // The record that is open is a word; the ones above it are ways back.
        if (i === trail.length) { var here = el("strong", null, name); here.setAttribute("aria-current", "true"); crumbs.appendChild(here); return; }
        var b = el("button", "cbm-button cbm-button--secondary lv__sbtn", name); b.type = "button";
        b.addEventListener("click", function () { goTo(trail.slice(0, i)); });
        crumbs.appendChild(b);
      });
      list.textContent = ""; rows = []; at = -1;
      [["lv__pickmain"], ["lv__pickside"]].forEach(function (c) { var d = el("div", c[0]); d.setAttribute("role", "presentation"); list.appendChild(d); });
      var extra = o.extras && !trail.length ? o.extras(R.wordsOf(typed)) : null;
      if (extra && extra.rows.length) { var xg = group(extra.title); extra.rows.forEach(function (x) { addRow(xg, "", x.label, [x.small], x.run); }); }
      if (typed) {
        var res = R.search(cat, type, trail, typed, aliases);
        if (res.fields.length) { var fg = group("Fields"); res.fields.forEach(function (x) { fieldRow(fg, x, true); }); }
        if (res.links.length) { var lg = group("Linked records to look in", true); res.links.forEach(function (x) { linkRow(lg, x, true); }); }
        text(status, !rows.length ? "" : plural(res.fields.length + res.more, "field") + " found." + (res.more ? " The nearest " + res.fields.length + " are shown. Type another word to narrow them." : ""));
        if (!rows.length) {
          text(status, "No field matches \"" + typed + "\". Try another word" + (trail.length ? ", or go back to " + oneOf(type) + " above to search every record." : ", or press Clear and open a linked record."));
        }
      } else {
        var known = trail.length ? [] : Object.keys(aliases).map(function (n) { return R.lookup(cat, type, n); }).filter(Boolean);
        if (known.length) { var kg = group("Often used in lists"); known.forEach(function (x) { fieldRow(kg, x, x.links.length > 0, aliases[x.name]); }); }
        if (open.fields.length) { var og = group("Every field of " + (trail.length ? whereWords(type, open.at) : "the " + oneOf(type).toLowerCase())); open.fields.forEach(function (x) { fieldRow(og, x, false); }); }
        if (open.links.length) { var ng = group("Linked records: open one to see its fields", true); open.links.forEach(function (x) { linkRow(ng, x, false); }); }
        text(status, plural(open.fields.length, "field") + (open.links.length ? " and " + plural(open.links.length, "linked record") : "") + ". Click one, or use the arrow keys and Enter." + (open.links.length ? " The right arrow goes to the linked records." : ""));
      }
      list.scrollTop = 0;
      mark(0, false);
    }

    q.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(draw, 120); });
    clear.addEventListener("click", function () { clearTimeout(timer); q.value = ""; draw(); q.focus(); });
    body.addEventListener("keydown", function (ev) {
      // The list here is always open, so Escape closes the pop-up itself.
      if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); clearTimeout(timer); o.escape(); return; }
      if (ev.target !== q) return;
      var step = { ArrowDown: 1, ArrowUp: -1, PageDown: 10, PageUp: -10 }[ev.key];
      if (step) { ev.preventDefault(); mark(at + step, true); }
      else if (!q.value && (ev.key === "ArrowRight" || ev.key === "ArrowLeft")) {
        var want = ev.key === "ArrowRight";
        for (var i = 0; i < rows.length; i++) if (!!rows[i].link === want) { ev.preventDefault(); mark(i, true); break; }
      }
      else if (ev.key === "Enter") {
        ev.preventDefault(); ev.stopPropagation();
        // Enter straight after typing acts on what was typed, not on the older list.
        if (timer) { clearTimeout(timer); draw(); }
        if (rows[at]) rows[at].run();
      }
      else if (ev.key === "Backspace" && !q.value && trail.length) { ev.preventDefault(); goTo(trail.slice(0, -1)); }
    });
    // ``keep`` leaves the list where it was scrolled: a row was only marked.
    return { body: body, focus: function () { q.focus(); },
             draw: function (keep) { var top = list.scrollTop; draw(); if (keep) list.scrollTop = top; } };
  }

  // --- the list's own columns (#141, task 5; rulings LF1 and LF10) ------------------
  // The list's editor chooses the whole set and its order, for every viewer
  // and for the export. A field reached through many records is a condition
  // and never a column. Saved by itself: who is on the list does not change.

  // "Email" beside "Email address", and "Text", say nothing by themselves.
  var REACH_WORDS = { reachEmail: "Whether email reaches them", reachText: "Whether a text reaches them", reachPostcard: "Whether a postcard reaches them" };
  function standardWords(key) { return REACH_WORDS[key] || "Standard column"; }
  var NAME_FIRST = "Name stays first, so it is in view while the grid scrolls sideways.";
  function columnFields() {
    if (st.colFields) return st.colFields;
    var cat = st.cat.fieldCatalogue, not = st.cat.columns.not, records = {};
    Object.keys(cat.records).forEach(function (key) {
      var r = cat.records[key];
      records[key] = { entity: r.entity, label: r.label, links: r.links.filter(function (l) { return !l.many; }),
                       fields: r.fields.filter(function (f) { return not.indexOf(key + "." + f.field) < 0; }) };
    });
    return (st.colFields = { maxLinks: cat.maxLinks, types: cat.types, records: records });
  }
  // The kind of member most of the list is likely to hold, to look in first.
  function likelyKind() {
    var groups = isDynamic() ? st.edit.recipe.include : st.edit.mem.rows;
    for (var i = 0; i < groups.length; i++) if (TYPE_ONE[groups[i].type]) return groups[i].type;
    return "lead";
  }

  function openColumns() {
    var e = st.edit, l = e && e.detail.list;
    if (!l) return;
    if (l.system || l.status === "retired") { notice(l.system ? "A ready-made list keeps its columns. Copy it under More to choose your own." : "A retired list cannot be changed. Reactivate it first.", "warn"); return; }
    var standard = st.cat.columns.standard.filter(function (c) { return isDynamic() || c.key !== "broughtInBy"; });
    var held = e.detail.columns, kind = likelyKind(), pop = null, picker = null;
    var cols = held.shown.map(function (c) { return { key: c.key, label: c.label, small: c.standard ? standardWords(c.key) : fromWords(c.key) }; })
      .concat(held.gone.map(function (key) { return { key: key, label: "A field that is no longer offered", small: "The CRM no longer has it, or an administrator has withheld it", gone: true }; }));
    var before = keysOf();
    function keysOf() { return cols.map(function (c) { return c.key; }).join("\n"); }
    function has(key) { return cols.some(function (c) { return c.key === key; }); }
    function fromWords(key) {
      var type = key.split(":")[0], x = R.lookup(columnFields(), type, key.slice(type.length + 1));
      return x ? R.pathWords(columnFields(), oneOf(type), type, x.links) : oneOf(type);
    }

    var body = el("div", "lv lv__columns"), left = el("div", "lv__colset"), right = el("div", "lv__coladd");
    var head = el("div", "lv__colhead"), count = el("h3", "lv__colh"), list = el("ol", "lv__collist");
    count.setAttribute("role", "status");
    head.appendChild(count); head.appendChild(el("span", "lv__grow"));
    head.appendChild(smallButton("Use the standard columns", "std", function () {
      cols = standard.map(function (c) { return { key: c.key, label: c.label, small: standardWords(c.key) }; });
      draw(); picker.draw(true); pop.say("");
    }));
    left.appendChild(head); left.appendChild(list);

    function draw(focus) {
      keepFocus(list, focus, function () {
        text(count, plural(cols.length, "column") + ", in order");
        list.textContent = "";
        cols.forEach(function (c, i) {
          var row = el("li", "lv__colrow" + (c.gone ? " is-gone" : "")), words = el("span", "lv__colwords"), say = c.label;
          words.appendChild(el("span", "lv__optname", c.label)); words.appendChild(el("span", "lv__optat", c.small));
          row.appendChild(words);
          row.appendChild(smallButton("Up", c.key + "/up", function () { move(c, i, -1); }, "Move " + say + " up"));
          row.appendChild(smallButton("Down", c.key + "/down", function () { move(c, i, 1); }, "Move " + say + " down"));
          row.appendChild(smallButton("Remove", c.key + "/x", function () {
            if (c.key === "name") { pop.say("The Name column cannot be removed: it says who each row is."); return; }
            cols.splice(i, 1); pop.say("");
            draw(cols[Math.min(i, cols.length - 1)].key + "/x"); picker.draw(true);
          }, "Remove " + say));
          list.appendChild(row);
        });
      });
    }
    function move(c, i, step) {
      var to = i + step;
      if (c.key === "name" || to === 0) { pop.say(NAME_FIRST); return; }
      if (to >= cols.length) { pop.say(c.label + " is already the last column."); return; }
      cols.splice(i, 1); cols.splice(to, 0, c); pop.say(""); draw(c.key + (step < 0 ? "/up" : "/down"));
      list.children[to].scrollIntoView({ block: "nearest" });
    }
    function add(col) {
      if (has(col.key)) { pop.say("\"" + col.label + "\" is already a column of this list."); return; }
      if (cols.length >= st.cat.columns.max) { pop.say("A list may have at most " + st.cat.columns.max + " columns. Remove one first."); return; }
      cols.push(col); pop.say(""); draw(); picker.draw(true);
      list.lastElementChild.scrollIntoView({ block: "nearest" });
    }

    var bar = el("div", "lv__colbar"), where = el("label", "lv__picklab", "Add a field of ");
    where.appendChild(selectBox(Object.keys(columnFields().types).filter(function (t) { return columnFields().types[t].available; })
      .map(function (t) { return [t, oneOf(t)]; }), kind, function (t) { kind = t; showPicker(); }));
    bar.appendChild(where); bar.appendChild(el("span", "lv__hint", "The column is blank for the other kinds on the list."));
    var place = el("div", "lv__colpick");
    right.appendChild(bar); right.appendChild(place);
    function showPicker() {
      picker = fieldPicker(kind, {
        cat: columnFields(), escape: function () { leave(pop); },
        mark: function (name) { return has(kind + ":" + name) ? "On the list" : ""; },
        pick: function (x) { add({ key: kind + ":" + x.name, label: x.label, small: whereWords(kind, x.links) }); },
        extras: function (words) {
          return { title: "Standard columns", rows: standard.filter(function (c) {
            return !has(c.key) && words.every(function (w) { return R.fold(c.label).indexOf(w) >= 0; });
          }).map(function (c) { return { label: c.label, small: standardWords(c.key), run: function () { add({ key: c.key, label: c.label, small: standardWords(c.key) }); } }; }) };
        }
      });
      place.textContent = ""; place.appendChild(picker.body); picker.draw();
    }
    function leave(p) {
      if (keysOf() === before) { p.close(); return; }
      p.ask("Discard your changes to the columns?", [{ label: "Discard changes", run: function () { p.close(); return false; } }], "Keep editing");
    }
    body.appendChild(left); body.appendChild(right);
    showPicker(); draw();
    pop = popUp("Columns of " + l.name, body, { onCloseRequest: leave, main: { label: "Save columns", run: async function () {
      var res = await api("/lists/" + enc(e.id) + "/columns", { method: "PUT", body: { columns: cols.map(function (c) { return c.key; }) } });
      e.detail.columns = res.columns;
      notice("Columns saved. Everyone who opens the list sees them, and the export carries them.", "ok");
    } } });
    // The picker's list is always open, so the shared pop-up takes Escape for
    // closing that list: Escape is answered here wherever the keyboard is.
    (pop.el || body).addEventListener("keydown", function (ev) {
      if (ev.key !== "Escape") return;
      ev.preventDefault(); ev.stopPropagation(); leave(pop);
    });
    picker.focus();
  }

  // The button is drawn here because it exists only with the switch on.
  function columnsButton() {
    var b = $("lv_eColsBtn"), on = building() && !!st.edit.detail.columns;
    if (!b && on) {
      b = el("button", "lv__btnlight", "Columns"); b.type = "button"; b.id = "lv_eColsBtn";
      b.setAttribute("aria-haspopup", "dialog");
      b.addEventListener("click", openColumns);
      $("lv_eView").parentNode.insertBefore(b, $("lv_eView"));
    }
    if (b) b.hidden = !on;
  }

  // Where Campaign list query is off, a group saved with sets in it is read
  // here and not changed: today's panel cannot show it as it is.
  function nestedAsWords(card, g) {
    card.appendChild(el("p", "lv__plain lv__indent", st.edit.said.get(g) || "This group holds sets of conditions."));
    card.appendChild(el("p", "lv__hint lv__indent", "This group holds sets of conditions, which can be changed and run only where Campaign list query is switched on."));
  }

  // --- today's condition panel (Campaign list query off) ----------------------------

  function conditionRows(g, host, onChange, redraw) {
    g.conditions.forEach(function (cond, j) { host.appendChild(condRow(g, cond, j, onChange, redraw)); });
    var add = el("button", "cm__rowbtn", "+ Condition"); add.type = "button";
    add.addEventListener("click", function () { g.conditions.push(blankCondition()); onChange(); redraw(); });
    var wrap = el("div", "lv__indent"); wrap.appendChild(add);
    host.appendChild(wrap);
  }

  function condRow(g, cond, j, onChange, redraw) {
    var row = el("div", "lv__cond");
    if (j) row.appendChild(el("span", "lv__and", "and"));
    var fields = fieldsFor(g.type);
    var fOpts = [["", "— choose a field —"]].concat(fields.map(function (f) { return [f.field, f.label]; }));
    var known = fieldInfo(g.type, cond.field);
    if (cond.field && !known) fOpts.push([cond.field, cond.field + " (no longer offered)"]);
    row.appendChild(selectBox(fOpts, cond.field, function (v) {
      cond.field = v; var f = fieldInfo(g.type, v);
      cond.op = f ? f.operators[0].op : ""; cond.value = null; onChange(); redraw();
    }, "Field"));
    if (known) {
      row.appendChild(selectBox(known.operators.map(function (o) { return [o.op, o.label]; }), cond.op, function (v) {
        cond.op = v; cond.value = null; onChange(); redraw();
      }, "Test"));
      row.appendChild(valueInput(known, cond, onChange));
    } else if (cond.field) {
      row.appendChild(el("span", "lv__error", "This field is no longer offered — choose another or remove the condition."));
    }
    var x = el("button", "cm__rowbtn", "Remove"); x.type = "button";
    x.setAttribute("aria-label", "Remove this condition");
    x.addEventListener("click", function () {
      if (g.conditions.length === 1) { notice("A group needs at least one condition — remove the group instead.", "warn"); return; }
      g.conditions.splice(j, 1); onChange(); redraw();
    });
    row.appendChild(x);
    return row;
  }

  function valueInput(f, cond, onChange) {
    var op = cond.op;
    if (["isEmpty", "isNotEmpty", "isTrue", "isFalse"].indexOf(op) >= 0) return el("span");
    if (f.options && ["in", "notIn", "anyOf", "noneOf"].indexOf(op) >= 0) {
      var box = el("div", "lv__ticks");
      var chosen = Array.isArray(cond.value) ? cond.value.slice() : [];
      f.options.forEach(function (o) {
        var val = typeof o === "object" ? o.value : o, name = typeof o === "object" ? o.label : noTypeLabel(f, o);
        var lab = el("label", "lv__tick" + (chosen.indexOf(val) >= 0 ? " is-on" : ""));
        var cb = document.createElement("input"); cb.type = "checkbox"; cb.checked = chosen.indexOf(val) >= 0;
        cb.addEventListener("change", function () {
          var at = chosen.indexOf(val);
          if (cb.checked && at < 0) chosen.push(val);
          if (!cb.checked && at >= 0) chosen.splice(at, 1);
          lab.classList.toggle("is-on", cb.checked);
          cond.value = chosen.slice(); onChange();
        });
        lab.appendChild(cb); lab.appendChild(document.createTextNode(name));
        box.appendChild(lab);
      });
      if (!f.options.length) box.appendChild(el("span", "lv__muted", "The CRM offers no values to choose from."));
      return box;
    }
    var input = document.createElement("input");
    input.setAttribute("aria-label", "Value");
    if (op === "after" || op === "before") input.type = "date";
    else if (["lastDays", "olderDays", "atLeast", "atMost"].indexOf(op) >= 0) { input.type = "number"; input.min = "0"; input.className = "lv__numin"; }
    else { input.type = "text"; input.placeholder = op === "in" ? "e.g. 44113, 44114" : ""; }
    input.value = cond.value == null ? "" : String(cond.value);
    input.addEventListener("input", function () { cond.value = input.value; onChange(); });
    return input;
  }

  function importBox(g) {
    var wrap = el("div", "lv__indent lv__import");
    var ta = document.createElement("textarea");
    ta.rows = 4; ta.placeholder = "One CRM id or email address per line";
    ta.setAttribute("aria-label", "CRM ids or email addresses");
    ta.value = (g.values || []).join("\n");
    ta.addEventListener("input", function () { g.values = ta.value.split(/[\s,;]+/).filter(Boolean); changed(); });
    var file = document.createElement("input"); file.type = "file"; file.accept = ".csv,.txt,text/csv,text/plain";
    file.setAttribute("aria-label", "Read the ids or addresses from a file");
    file.addEventListener("change", function () {
      var f = file.files && file.files[0];
      if (!f) return;
      var reader = new FileReader();
      reader.onload = function () {
        var vals = String(reader.result || "").split(/[\s,;]+/).map(function (v) { return v.replace(/^"|"$/g, ""); })
          .filter(function (v) { return v && (v.indexOf("@") >= 0 || /^[0-9a-f]{12,24}$/i.test(v)); });
        g.values = vals; ta.value = vals.join("\n"); changed();
        notice("Read " + vals.length + " ids or email addresses from " + f.name + ".", "ok");
      };
      reader.readAsText(f);
    });
    wrap.appendChild(ta);
    wrap.appendChild(file);
    wrap.appendChild(el("p", "lv__hint", "Leads and contacts match by CRM id or email address; clients, partners and funders by CRM id. A row matching nothing is counted, never created."));
    return wrap;
  }

  // --- the live count and who the change moves -------------------------------------

  function savedPeople() {
    var l = st.edit.detail.list;
    if (l.counts && l.counts.people != null) return l.counts.people;
    var row = listById(l.id);
    return row ? row.members : null;
  }

  function renderLive() {
    var box = $("lv_eLive"), l = st.edit.detail.list, live = st.edit.live;
    box.textContent = "";
    if (live && live.error) {
      box.appendChild(el("span", "lv__livel", "With these changes"));
      box.appendChild(el("span", "lv__livemsg", live.error));
      return;
    }
    if (live && live.counting) {
      box.appendChild(el("span", "lv__livel", "With these changes"));
      box.appendChild(el("span", "lv__liveb" + (building() ? " lv__liveb--busy" : ""), "Counting…"));
      if (live.slow) box.appendChild(el("span", "lv__livel", "Still counting. This can take several seconds."));
      return;
    }
    if (live) {
      box.appendChild(el("span", "lv__livel", "With these changes"));
      box.appendChild(el("span", "lv__liveb", plural(live.total, "person", "people")));
      var saved = savedPeople();
      if (saved != null) {
        var d = live.total - saved;
        box.appendChild(el("span", "lv__delta", d === 0 ? "the same as the saved list" : (d > 0 ? "+ " : "− ") + num(Math.abs(d)) + " compared with the saved list"));
      }
      box.appendChild(el("span", "lv__livel", num(live.included) + " included · " + num(live.leftOut) + " left out"));
      return;
    }
    box.appendChild(el("span", "lv__livel", l.kind === "dynamic" ? "Who it reaches now" : "Who it reaches"));
    box.appendChild(el("span", "lv__liveb", savedPeople() == null ? "Not counted yet" : plural(savedPeople(), "person", "people")));
    var c = l.counts;
    box.appendChild(el("span", "lv__livel", c ? "Email " + num(c.email) + " · Text " + num(c.text) + " · Postcard " + num(c.postcard) : "Press Refresh to count it."));
    if (l.countedAt) box.appendChild(el("span", "lv__livel", "Counted " + fmtDate(l.countedAt)));
  }

  // Recounted a moment after each change; an older answer never overwrites a newer one.
  function scheduleLive() {
    if (!isDynamic()) return;
    clearTimeout(st.edit.liveTimer);
    st.edit.liveTimer = setTimeout(runLive, 700);
  }

  function recipeReady(r) {
    if (!r.include.length) return "Add an Include group to count who it reaches.";
    var all = r.include.concat(r.exclude);
    for (var i = 0; i < all.length; i++) {
      var g = all[i];
      if (g.kind === "list" && !g.listId) return "Choose the list each list group names.";
      if (g.kind === "associated" && !(g.partners.length || g.funders.length)) return "Choose a partner or funder for each association group.";
      if (g.kind === "attended" && !g.events.length) return "Choose an event for each event group.";
      if (g.kind === "match" && building()) { var why = groupMissing(g); if (why) return why; }
      else if (g.kind === "match") for (var j = 0; j < g.conditions.length; j++) if (!g.conditions[j].field) return "Choose a field for each condition.";
    }
    return "";
  }

  async function runLive() {
    var e = st.edit;
    if (!e) return;
    var why = recipeReady(e.recipe);
    if (why) { e.live = { error: why }; renderLive(); $("lv_eDiff").hidden = true; return; }
    var seq = ++e.liveSeq;
    e.live = { counting: true }; renderLive();
    var slow = building() ? setTimeout(function () {
      if (st.edit === e && seq === e.liveSeq && e.live.counting) { e.live.slow = true; renderLive(); }
    }, 2500) : null;
    try {
      var res = await busy($("lv_eDiff"), api("/lists/preview", { method: "POST", body: { recipe: outRecipe(e.recipe), listId: e.id }, timeoutMs: 300000 }));
      if (st.edit !== e || seq !== e.liveSeq) return;
      e.counts = {};
      (res.groups || []).forEach(function (g) { e.counts[g.side + g.group] = g; });
      Array.prototype.forEach.call(document.querySelectorAll("#lv_edit [data-count]"), function (s) {
        var key = s.getAttribute("data-count");
        text(s, groupCount(key.indexOf("include") === 0 ? "include" : "exclude", Number(key.replace(/\D/g, "")) - 1));
      });
      e.live = { total: res.total, included: res.included, leftOut: res.leftOut };
      renderLive();
      renderDiff(res.diff);
    } catch (err) {
      if (st.edit !== e || seq !== e.liveSeq) return;
      e.live = { error: plainWords(err.message) }; renderLive();
    } finally { clearTimeout(slow); }
  }

  function renderDiff(diff) {
    var box = $("lv_eDiff"), body = $("lv_eDiffBody");
    if (!diff) { box.hidden = true; return; }
    box.hidden = false;
    body.textContent = "";
    if (!diff.comesOn && !diff.dropsOff) { body.appendChild(el("p", "lv__plain", "Nobody comes on or drops off compared with the last run.")); return; }
    body.appendChild(el("p", "lv__muted lv__small", num(diff.comesOn) + " come on · " + num(diff.dropsOff) + " drop off, compared with the run of " + fmtDate(diff.lastRunAt) + "."));
    var t = el("table", "lv__grid lv__grid--tight");
    var th = el("thead"), hr = el("tr"); hr.appendChild(el("th", null, "Person")); hr.appendChild(el("th", null, "Change")); th.appendChild(hr); t.appendChild(th);
    var tb = el("tbody");
    diff.comingOn.forEach(function (m) { var r = el("tr"); r.appendChild(el("td", null, m.name)); r.appendChild(el("td", "lv__plus", "Comes on")); tb.appendChild(r); });
    diff.droppingOff.forEach(function (m) { var r = el("tr"); r.appendChild(el("td", null, m.name)); r.appendChild(el("td", "lv__minus", "Drops off")); tb.appendChild(r); });
    t.appendChild(tb);
    var scroll = el("div", "lv__difflist"); scroll.appendChild(t);
    body.appendChild(scroll);
    if (window.CBMGrid) CBMGrid.enhance(t, { key: "lists.diff" });
    var more = (diff.comesOn - diff.comingOn.length) + (diff.dropsOff - diff.droppingOff.length);
    if (more > 0) body.appendChild(el("p", "lv__muted lv__small", "… and " + plural(more, "more person", "more people") + " not named here."));
  }

  // --- used by ---------------------------------------------------------------------

  async function loadUsed() {
    var e = st.edit, host = $("lv_eUsed");
    text(host, "Reading…");
    try {
      var res = await api("/lists/" + enc(e.id) + "/used-by");
      if (st.edit !== e) return;
      host.textContent = "";
      host.appendChild(usedBlock(res.usedBy || []));
      if ((res.usedBy || []).length && e.detail.list.kind === "dynamic") host.appendChild(el("p", "lv__muted lv__small", "Saving changes who each of these sends to at its next send. A campaign already signed off keeps the list it was signed off with."));
    } catch (err) { text(host, err.message); }
  }

  // --- save, discard, More -------------------------------------------------------

  async function save() {
    var e = st.edit;
    if (!e) return;
    var l = e.detail.list;
    var name = $("lv_eName").value.trim();
    if (!name) { notice("Give the list a name.", "error"); $("lv_eName").focus(); return; }
    if (l.status === "retired") { notice("A retired list cannot be changed — reactivate it first.", "warn"); return; }
    var recipe = l.kind === "dynamic" ? outRecipe(e.recipe) : { include: [], exclude: [] };
    if (l.kind === "dynamic" && building() && JSON.stringify(recipe) !== e.saved && refuseMissing()) return;
    try {
      var res = await api("/lists/" + enc(e.id), { method: "PUT", body: { name: name, notes: $("lv_eNotes").value, kind: l.kind, recipe: recipe } });
      setDirty(false);
      var newVersion = res.list.version !== l.version;
      notice("Saved" + (newVersion ? " — version " + res.list.version + "." : ".") + (res.copyNote ? " " + res.copyNote : ""),
             res.copyNote && res.copyNote.indexOf("keeps its old name") >= 0 ? "warn" : "ok");
      delete st.details[e.id];
      if (newVersion && l.kind === "dynamic") { await refreshList(e.id); return; }
      await loadLists();
      await reopenEdit();
    } catch (err) { notice(plainWords(err.message), "error"); }
  }

  async function discard() {
    if (!st.edit) return;
    if (!(await ask("Discard the changes", "Throw away the changes to \"" + st.edit.detail.list.name + "\"?", { ok: "Discard" }))) return;
    st.edit.dirty = false;
    await reopenEdit();
  }

  function toggleMenu(open) {
    var menu = $("lv_moreMenu");
    var on = open == null ? menu.hidden : open;
    menu.hidden = !on;
    $("lv_moreBtn").setAttribute("aria-expanded", on ? "true" : "false");
    if (on) { var first = menu.querySelector("button"); if (first) first.focus(); }
  }

  async function copyList() {
    toggleMenu(false);
    var e = st.edit;
    if (e.dirty) { notice("Save the list first — Copy takes the saved list's members.", "warn"); return; }
    var stamp = new Date().toISOString().slice(0, 10);
    var name = await ask("Copy to a new static list",
      "The members as they are now — a dynamic list is run for it — become a static list that never changes by itself. Campaigns stay on this list.",
      { input: "Name of the new static list", value: e.detail.list.name + " — " + stamp, required: true, ok: "Copy" });
    if (name == null) return;
    try {
      var res = await api("/lists/" + enc(e.id) + "/copy", { method: "POST", body: { name: name }, timeoutMs: 300000 });
      notice("Copied " + plural(res.members, "member") + " to the static list \"" + res.list.name + "\".", "ok");
      await loadLists();
      await openEdit(res.list.id, true);
      refreshList(res.list.id);
    } catch (err) { notice(err.message, "error"); }
  }

  async function retireOrReactivate() {
    toggleMenu(false);
    var e = st.edit, retired = e.detail.list.status === "retired";
    if (!retired && !(await ask("Retire the list", "Campaigns that used it keep their record; no new campaign can choose it. You can reactivate it later.", { ok: "Retire" }))) return;
    try {
      await api("/lists/" + enc(e.id) + (retired ? "/reactivate" : "/retire"), { method: "POST" });
      await loadLists();
      await reopenEdit();
    } catch (err) { notice(err.message, "error"); }
  }

  async function deleteList() {
    toggleMenu(false);
    var e = st.edit;
    if (!(await ask("Delete the list", "Only a list no campaign has used, and no other list names, can be deleted. Deleting \"" + e.detail.list.name + "\" cannot be undone.", { ok: "Delete" }))) return;
    try {
      await api("/lists/" + enc(e.id), { method: "DELETE" });
      e.dirty = false; st.edit = null; st.sel = null;
      showScreen("index");
      await loadLists();
      notice("List deleted.", "ok");
    } catch (err) { notice(err.message, "error"); }
  }

  async function setCopy() {
    var e = st.edit, l = e.detail.list, on = $("lv_eCcSwitch").getAttribute("aria-checked") !== "true";
    if (e.dirty) { notice("Save the list first — the copy follows the saved list.", "warn"); return; }
    if (on && l.status === "retired") { notice("A retired list keeps no copy — reactivate it first.", "warn"); return; }
    try {
      var res = await api("/lists/" + enc(e.id) + "/cc-copy", { method: "PUT", body: { on: on } });
      e.detail.list = res.list;
      renderCopy(res.list);
      notice(on ? "The list now keeps a copy in Constant Contact. Press Sync now to make it at once, or tonight's mailing pass makes it."
                : "The list no longer keeps a copy. The copy at Constant Contact is kept as it was.", "ok");
      await loadLists();
    } catch (err) { notice(err.message, "error"); }
  }

  async function syncNow() {
    var e = st.edit, l = e.detail.list;
    if (!l.ccSync) { notice("Switch on Keep a copy in Constant Contact first — this list keeps no copy.", "warn"); return; }
    if (e.dirty) { notice("Save the list first — Sync now uses the saved list.", "warn"); return; }
    try {
      var res = await api("/lists/" + enc(e.id) + "/sync-now", { method: "POST", timeoutMs: 70000 });
      var sm = res.summary || {};
      notice("Synced: " + plural(sm.audience || 0, "person", "people") + " on the copy — " + num(sm.added || 0) + " added, " + num(sm.removed || 0) + " removed" +
             (sm.withheld ? ", " + num(sm.withheld) + " withheld as unsubscribed" : "") + ".", "ok");
      e.detail.list = res.list;
      renderCopy(res.list);
    } catch (err) { notice(err.message, "error"); }
  }

  // --- a static list: its members, Remove ---------------------------------------

  function reachCell(reach, letter) {
    if (reach == null) return el("td", "lv__muted", "?");
    return reach.indexOf(letter) >= 0 ? el("td", "lv__yes", "✓") : el("td", "lv__no", "—");
  }

  function editMemberRow(r) {
    var m = st.edit.mem, tr = el("tr");
    if (m.ticked[r.key]) tr.className = "is-ticked";
    var td = el("td");
    var cb = el("input"); cb.type = "checkbox"; cb.checked = !!m.ticked[r.key];
    cb.setAttribute("aria-label", "Select " + (r.name || "this person"));
    cb.addEventListener("change", function () {
      if (cb.checked) m.ticked[r.key] = r.name || r.key; else delete m.ticked[r.key];
      tr.classList.toggle("is-ticked", cb.checked);
      $("lv_eAll").checked = m.rows.every(function (x) { return m.ticked[x.key]; });
      renderBulk();
    });
    td.appendChild(cb); tr.appendChild(td);
    tr.appendChild(el("td", r.missing ? "lv__error" : null, r.name));
    tr.appendChild(el("td", "lv__muted", TYPE_ONE[r.type] || r.type));
    tr.appendChild(reachCell(r.reach, "e")); tr.appendChild(reachCell(r.reach, "t")); tr.appendChild(reachCell(r.reach, "p"));
    return tr;
  }
  // The rows read so far; the count, the search's words and nobody-yet are
  // the toolbar's (memDrawn, below).
  function renderEditMembers() {
    var m = st.edit.mem, tb = $("lv_eMemRows");
    tb.textContent = "";
    m.rows.forEach(function (r) { tb.appendChild(editMemberRow(r)); });
    memDrawn();
  }

  function renderBulk() {
    var n = Object.keys(st.edit.mem.ticked).length;
    $("lv_eBulk").hidden = !n;
    text($("lv_eBulkCount"), plural(n, "person", "people") + " selected");
  }

  async function removeTicked() {
    var e = st.edit, keys = Object.keys(e.mem.ticked);
    if (!keys.length) { notice("Tick the people to remove first.", "warn"); return; }
    if (e.detail.list.status === "retired") { notice("A retired list cannot be changed — reactivate it first.", "warn"); return; }
    if (!(await ask("Remove from the list", "Take " + plural(keys.length, "person", "people") + " off \"" + e.detail.list.name + "\"?", { ok: "Remove" }))) return;
    var done = 0;
    try {
      for (var i = 0; i < keys.length; i++) {
        await api("/lists/" + enc(e.id) + "/unmark", { method: "POST", body: { key: keys[i] } });
        done++;
      }
      notice("Removed " + plural(done, "person", "people") + ".", "ok");
    } catch (err) { notice((done ? "Removed " + plural(done, "person", "people") + ", then: " : "") + err.message, "error"); }
    e.mem.ticked = {};
    await loadEditMembers();
    recountQuietly(e.id);
  }

  // A static list's count after an add or a remove, without holding the page.
  function recountQuietly(id) {
    api("/lists/" + enc(id) + "/refresh", { method: "POST", timeoutMs: 300000 }).then(async function (res) {
      if (st.edit && st.edit.id === id) {
        st.edit.detail.list.counts = res.counts; st.edit.detail.list.countedAt = res.countedAt;
        renderLive();
        await loadEditMembers();
      }
      delete st.details[id];
      try { await loadLists(); } catch (_) {}
    }).catch(function () { /* the next count catches up */ });
  }

  // --- Add people: the drawer ------------------------------------------------------

  function openDrawer() {
    var e = st.edit;
    if (!e || isDynamic()) return;
    if (e.detail.list.status === "retired") { notice("A retired list cannot be changed — reactivate it first.", "warn"); return; }
    text($("lv_drawerH"), "Add people to " + e.detail.list.name);
    renderDrawerTypes();
    renderFindForm();
    renderFound();
    show($("lv_drawer"));
    $("lv_dQ").focus();
  }

  function closeDrawer() { hide($("lv_drawer")); }

  function renderDrawerTypes() {
    var host = $("lv_dTypes"), d = st.edit.drawer;
    host.textContent = "";
    [["all", "Everyone"]].concat(typeOptions()).forEach(function (o) {
      var b = el("button", "lv__chip" + (d.type === o[0] ? " is-on" : ""), o[1]); b.type = "button";
      b.setAttribute("aria-pressed", d.type === o[0] ? "true" : "false");
      b.addEventListener("click", function () { d.type = o[0]; renderDrawerTypes(); searchNames(); });
      host.appendChild(b);
    });
  }

  function renderFindForm(focus) {
    var d = st.edit.drawer, sel = $("lv_dFindType");
    if (!sel.options.length) typeOptions().forEach(function (o) { var opt = document.createElement("option"); opt.value = o[0]; opt.textContent = o[1]; sel.appendChild(opt); });
    sel.value = d.find.type;
    var host = $("lv_dConds");
    $("lv_dAddCond").hidden = building();
    if (building()) {
      keepFocus(host, focus, function () { host.textContent = ""; treeBox(d.find, host, "find", function () {}, renderFindForm, false); });
      return;
    }
    host.textContent = "";
    d.find.conditions.forEach(function (cond, j) { host.appendChild(condRow(d.find, cond, j, function () {}, renderFindForm)); });
  }

  function renderFound() {
    var d = st.edit.drawer, host = $("lv_dRows");
    host.textContent = "";
    d.found.forEach(function (r) {
      var on = !!r.onList;
      var row = el("label", "lv__res" + (d.ticked[r.key] ? " is-ticked" : "") + (on ? " is-on" : ""));
      var cb = el("input"); cb.type = "checkbox"; cb.checked = on || !!d.ticked[r.key];
      if (on) { cb.setAttribute("aria-label", (r.name || "This person") + " is already on the list"); cb.addEventListener("click", function (ev) { ev.preventDefault(); notice((r.name || "This person") + " is already on the list.", "ok"); }); }
      else cb.addEventListener("change", function () { if (cb.checked) d.ticked[r.key] = true; else delete d.ticked[r.key]; row.classList.toggle("is-ticked", cb.checked); $("lv_dAll").checked = false; renderTicked(); });
      row.appendChild(cb);
      var txt = el("span", "lv__restext");
      txt.appendChild(el("span", "lv__resname", r.name || r.key));
      txt.appendChild(el("span", "lv__muted lv__small", TYPE_ONE[r.type] || r.type));
      row.appendChild(txt);
      if (on) row.appendChild(el("span", "lv__already", "On the list"));
      host.appendChild(row);
    });
    var total = d.keys.length;
    text($("lv_dCount"), !total ? "" : (total > d.found.length ? "Showing " + d.found.length + " of " + plural(total, "match", "matches") : plural(total, "match", "matches")));
    renderTicked();
  }

  function renderTicked() {
    var n = Object.keys(st.edit.drawer.ticked).length;
    text($("lv_dTicked"), plural(n, "ticked", "ticked"));
    text($("lv_dAdd"), n ? "Add " + plural(n, "person", "people") : "Add people");
  }

  var nameTimer = null;
  function searchNames() {
    clearTimeout(nameTimer);
    nameTimer = setTimeout(async function () {
      var e = st.edit; if (!e) return;
      var q = $("lv_dQ").value.trim();
      if (q.length < 2) return;
      try {
        var res = await busy($("lv_dRows"), api("/lists/search/records?type=" + enc(e.drawer.type) + "&q=" + enc(q) + "&listId=" + enc(e.id)));
        if (st.edit !== e) return;
        e.drawer.found = res.records || [];
        e.drawer.keys = e.drawer.found.filter(function (r) { return !r.onList; }).map(function (r) { return r.key; });
        e.drawer.ticked = {}; $("lv_dAll").checked = false;
        renderFound();
        if (!e.drawer.found.length) text($("lv_dCount"), "Nothing matches \"" + q + "\".");
      } catch (err) { notice(err.message, "error"); }
    }, 350);
  }

  async function findByConditions() {
    var e = st.edit;
    if (building()) {
      var why = groupMissing(e.drawer.find);
      if (why) { e.showMissing = true; renderFindForm(); notice(why, "warn"); return; }
    }
    try {
      var res = await busy($("lv_dRows"), api("/lists/" + enc(e.id) + "/find", { method: "POST", body: { group: building() ? R.closeGroup(e.drawer.find) : e.drawer.find }, timeoutMs: 180000 }));
      e.drawer.found = res.records || [];
      e.drawer.keys = res.keys || [];
      e.drawer.ticked = {}; $("lv_dAll").checked = false;
      renderFound();
      if (!e.drawer.keys.length) text($("lv_dCount"), "Nothing matches those conditions.");
    } catch (err) { notice(plainWords(err.message), "error"); }
  }

  function selectAllFound() {
    var d = st.edit.drawer;
    d.ticked = {};
    if ($("lv_dAll").checked) d.keys.forEach(function (k) { d.ticked[k] = true; });
    renderFound();
  }

  async function addTicked() {
    var e = st.edit, keys = Object.keys(e.drawer.ticked);
    if (!keys.length) { notice("Tick at least one person to add — find them by name or by conditions first.", "warn"); return; }
    try {
      var res = await api("/lists/" + enc(e.id) + "/add-people", { method: "POST", body: { keys: keys } });
      notice("Added " + plural(res.added, "person", "people") + " to \"" + e.detail.list.name + "\"" + (res.alreadyOn ? "; " + num(res.alreadyOn) + " were already on it." : "."), "ok");
      e.drawer = { type: e.drawer.type, found: [], keys: [], ticked: {}, find: e.drawer.find };
      $("lv_dQ").value = ""; $("lv_dAll").checked = false;
      closeDrawer();
      await loadEditMembers();
      recountQuietly(e.id);
    } catch (err) { notice(err.message, "error"); }
  }

  // --- the tab ------------------------------------------------------------------------

  // Every field of every linked record takes longer to read than today's
  // short list, so the spinner shows for it, and only for it: with Campaign
  // list query off the tab opens as it always has.
  function catalogue() {
    var reading = api("/lists/catalogue"), here = false;
    reading.then(function () { here = true; }, function () { here = true; });
    api("/lists/engine").then(function (r) {
      if (r.engine === "database" && !here) busy($("lv_listbox"), reading.catch(function () { /* said by onShow */ }));
    }).catch(function () { /* no spinner */ });
    return reading;
  }

  async function onShow(params) {
    show($("lv_root"));
    // The member's remembered filters are in place before the first drawing.
    indexGrid();
    if (st.grid) await st.grid.bar.ready;
    if (!st.loaded) {
      try { st.cat = await catalogue(); } catch (e) { notice(e.message, "error"); return; }
      st.loaded = true;
      setPreview(st.preview);
      var assoc = (st.cat.groupKinds || []).some(function (k) { return k.kind === "associated"; });
      Array.prototype.forEach.call(document.querySelectorAll("#lv_eWho [data-needs-assoc]"), function (b) { b.hidden = !assoc; });
    }
    try { await loadLists(); } catch (e) { notice(e.message, "error"); return; }
    var want = params && params.list;
    if (want && params.edit) { await openEdit(want, true); return; }
    if (st.screen === "edit" && st.edit && !want) { writeHash(); return; }
    showScreen("index");
    if (want && listById(want)) select(want, true);
    else writeHash();
  }

  async function onLeave() { return leaveEdit(); }

  // --- the list of lists' toolbar and filters (UI-31; prds/grid-standard-plan.md) ------------
  // The toolbar, the one filter panel, the label, the count, the search and
  // nothing-found are the shared ones (/shared/gridbar.js). This script
  // declares the filters and writes no filter control of its own. Every list
  // is read at once, so the filters and the search work here, in the
  // browser. The list opens on the active lists: Status starts on Active, and
  // Show everything in the panel brings the retired ones in. Type is a
  // field's values, so it takes several (#139; one while the setting
  // FILTER_SEVERAL is off); In Constant Contact is a Yes or No question and
  // keeps one value.
  var LIST_FILTERS = [
    { key: "type", label: "Type", kind: "several", was: "one", field: "kind",
      options: [{ value: "dynamic", label: "Dynamic" }, { value: "static", label: "Static" }] },
    { key: "cc", label: "In Constant Contact", kind: "one", why: "yes-no", when: copyOn,
      options: [{ value: "yes", label: "Yes" }, { value: "no", label: "No" }],
      test: function (l, value) { return !!l.ccSync === (value === "yes"); } },
    { key: "status", label: "Status", kind: "several", options: ["Active", "Retired"], start: ["Active"],
      test: function (l, chosen) { return chosen.indexOf(l.status === "retired" ? "Retired" : "Active") >= 0; } },
  ];
  // What the search reads: every column the grid shows.
  function listText(l) {
    var m = membersOf(l);
    return [l.name, l.system ? "Ready-made" : "", l.status === "retired" ? "Retired" : "", l.kind === "dynamic" ? "Dynamic" : "Static",
            m == null ? "Not counted yet" : num(m), l.lastUsed ? fmtDate(l.lastUsed) : "Never", l.updatedAt ? fmtDate(l.updatedAt) : "",
            copyOn() && l.ccSync ? "Linked" : "", (l.partners || []).join(" "), (l.events || []).join(" "), (l.funders || []).join(" "),
            l.notes || ""].join(" ");
  }
  // The shared grid (frontend/shared/grid.js): resizable columns, the
  // stripe, multi-column sorting done here in the browser.
  function indexGrid() {
    if (st.grid || !window.CBMGrid) return;
    st.grid = CBMGrid.enhance($("lv_grid"), {
      key: "lists.index", sort: [{ col: "name", dir: "asc" }],
      onSort: function () { renderIndex(); },
      toolbar: { host: $("lv_bar"), noun: "list|lists", filters: LIST_FILTERS, text: listText, actions: $("lv_actions"), address: false,
                 empty: "No lists yet. Start with + New list.", onChange: function () { renderIndex(); } }
    });
    // The down arrow goes from the search into the rows, as it always did.
    var box = st.grid.bar.el.querySelector("input");
    if (box) box.addEventListener("keydown", function (e) { if (e.key === "ArrowDown") { e.preventDefault(); move(st.sel ? 0 : 1); } });
  }

  // --- Edit list's members: its toolbar (UI-31) -----------------------------------------------
  // A static list's people, on the Edit screen. No filter: the same toolbar
  // with the count, the search and the drop-down. The server searches (by
  // name), sorts and counts; the grid loads 50 people, then further batches
  // as the member scrolls (UI-22). Ticks are kept by person, across batches.
  function memGridOn() {
    if (st.memGrid || !window.CBMGrid) return;
    st.memGrid = CBMGrid.enhance($("lv_eMemGrid"), {
      key: "lists.editMembers",
      onSort: function () { if (st.edit) loadEditMembers(); },
      toolbar: { host: $("lv_eMemBar"), noun: "person|people", server: true, actions: $("lv_eMemActions"), address: false,
                 search: { placeholder: "Search by name" }, empty: "Nobody yet. Choose + Add people.",
                 onChange: function () { if (st.edit && !st.memQuiet) loadEditMembers(); } }
    });
    st.memScroll = CBMGridBar.scrollLoad($("lv_eMemGrid"), loadMoreEditMembers);
  }
  function memPath(e, offset) {
    var sort = st.memGrid ? st.memGrid.sortParam() : "", q = st.memGrid ? st.memGrid.bar.view().search : "";
    return "/lists/" + enc(e.id) + "/members?offset=" + offset + "&limit=" + e.mem.limit +
      (q ? "&q=" + enc(q) : "") + (sort ? "&sort=" + enc(sort) : "");
  }
  function memDrawn() {
    var m = st.edit.mem, tb = $("lv_eMemRows");
    if (st.memGrid) {
      st.memGrid.refresh();
      st.memGrid.bar.drawn({ shown: m.total, total: m.all == null ? m.total : m.all, tbody: tb });
    }
    $("lv_eAll").checked = m.rows.length > 0 && m.rows.every(function (r) { return m.ticked[r.key]; });
    renderBulk();
  }
  async function loadEditMembers() {
    var e = st.edit, m = e.mem;
    memGridOn();
    if (st.memGrid) await st.memGrid.bar.ready;
    var seq = m.seq = (m.seq || 0) + 1;
    try {
      var res = await busy($("lv_eMembers"), api(memPath(e, 0)));
      if (st.edit !== e || seq !== m.seq) return;
      m.total = res.total; m.all = res.all; m.rows = res.members || [];
      renderEditMembers();
      if (st.memScroll) st.memScroll.reset();
    } catch (err) { notice(err.message, "error"); }
  }
  // Further people as the member nears the end of the list (UI-22).
  async function loadMoreEditMembers() {
    var e = st.edit;
    if (!e || !e.mem.rows.length || e.mem.rows.length >= e.mem.total) return false;
    var m = e.mem, seq = m.seq;
    try {
      var res = await api(memPath(e, m.rows.length));
      if (st.edit !== e || seq !== m.seq) return false;   // the list was searched again meanwhile
      var more = res.members || [], tb = $("lv_eMemRows");
      m.rows = m.rows.concat(more);
      more.forEach(function (r) { tb.appendChild(editMemberRow(r)); });
      memDrawn();
      return more.length > 0 && m.rows.length < m.total;
    } catch (err) { notice(err.message, "error"); return false; }
  }

  window.CBMListView = { onShow: onShow, onLeave: onLeave };

  // --- wiring -------------------------------------------------------------------------

  $("lv_previewSwitch").addEventListener("click", function () { setPreview(!st.preview); });
  $("lv_newBtn").addEventListener("click", newList);
  // The divider between the grid and Preview (frontend/shared/splitpane.js).
  if (window.CBMSplit) CBMSplit.attach($("lv_listbox"), $("lv_preview"), { key: "lists.preview", initial: 440, min: 300, max: 900 });
  $("lv_rows").addEventListener("keydown", onGridKey);
  document.addEventListener("keydown", onPageKey);

  $("lv_back").addEventListener("click", function (e) { e.preventDefault(); backToIndex(); });
  $("lv_eRefreshBtn").addEventListener("click", function () {
    if (st.edit && st.edit.dirty) { notice("Save the list first — Refresh counts the saved list.", "warn"); return; }
    if (st.edit) refreshList(st.edit.id);
  });
  $("lv_eName").addEventListener("input", function () { setDirty(true, "Unsaved changes — the name"); });
  $("lv_eNotes").addEventListener("input", function () { setDirty(true, "Unsaved changes — the notes"); });
  Array.prototype.forEach.call(document.querySelectorAll("#lv_eWho [data-add]"), function (b) {
    b.addEventListener("click", function () { addGroup(b.getAttribute("data-add"), b.getAttribute("data-kind")); });
  });
  $("lv_saveBtn").addEventListener("click", save);
  $("lv_discardBtn").addEventListener("click", discard);
  $("lv_moreBtn").addEventListener("click", function () { toggleMenu(); });
  $("lv_moreMenu").addEventListener("keydown", function (e) { if (e.key === "Escape") { toggleMenu(false); $("lv_moreBtn").focus(); } });
  document.addEventListener("click", function (e) {
    if (!$("lv_moreMenu").hidden && !e.target.closest(".lv__menu")) toggleMenu(false);
  });
  $("lv_copyBtn").addEventListener("click", copyList);
  $("lv_retireBtn").addEventListener("click", retireOrReactivate);
  $("lv_deleteBtn").addEventListener("click", deleteList);
  $("lv_eCcSwitch").addEventListener("click", setCopy);
  $("lv_eSyncBtn").addEventListener("click", syncNow);

  $("lv_addBtn").addEventListener("click", openDrawer);
  $("lv_eAll").addEventListener("change", function () {
    var m = st.edit.mem, on = $("lv_eAll").checked;
    m.rows.forEach(function (r) { if (on) m.ticked[r.key] = r.name || r.key; else delete m.ticked[r.key]; });
    renderEditMembers();
  });
  $("lv_removeBtn").addEventListener("click", removeTicked);
  $("lv_clearBtn").addEventListener("click", function () { st.edit.mem.ticked = {}; renderEditMembers(); });
  $("lv_drawerClose").addEventListener("click", closeDrawer);
  $("lv_dCancel").addEventListener("click", closeDrawer);
  $("lv_drawer").addEventListener("keydown", function (e) { if (e.key === "Escape") closeDrawer(); });
  $("lv_dQ").addEventListener("input", searchNames);
  $("lv_dFindType").addEventListener("change", function () { st.edit.drawer.find = freshMatch($("lv_dFindType").value); renderFindForm(); });
  $("lv_dAddCond").addEventListener("click", function () { st.edit.drawer.find.conditions.push(blankCondition()); renderFindForm(); });
  $("lv_dFind").addEventListener("click", findByConditions);
  $("lv_dAll").addEventListener("change", selectAllFound);
  $("lv_dAdd").addEventListener("click", addTicked);

  window.addEventListener("beforeunload", function (e) { if (st.edit && st.edit.dirty) { e.preventDefault(); e.returnValue = ""; } });
})();
