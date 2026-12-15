/* The Analytics agent's pane (prds/analytics-upgrade-plan.md, AU9), loaded
 * after app.js. A viewer describes a chart; the agent drafts it in the metric
 * builder's form and shows a preview, computed with the viewer's own access
 * (or the organisation-wide figures for the named teams). Viewers export it or
 * ask an author to add it; authors also save it to the library or add it to a
 * page. Every action is a button or under Other actions ▾, in pop-ups where it
 * changes something (Doug's rules).
 */
(function () {
  "use strict";
  var API = "/analytics/api";
  var $ = function (id) { return document.getElementById(id); };
  var state = { draftId: null, home: null, draft: null };

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function btn(label, cls, run) { var b = el("button", "cbm-button" + (cls ? " " + cls : ""), label); b.type = "button"; b.addEventListener("click", run); return b; }
  function say(msg) { var n = $("agentNotice"); n.textContent = msg || ""; n.hidden = !msg; }
  async function api(path, opts) {
    var r = await (window.CBMBusy ? CBMBusy.fetch(API + path, opts) : fetch(API + path, opts));
    if (r.status === 401) { location.href = "/?next=/analytics/"; throw new Error("unauth"); }
    var body = null; try { body = await r.json(); } catch (e) { /* not JSON */ }
    if (!r.ok) throw new Error((body && body.detail) || ("Request failed (" + r.status + ")"));
    return body;
  }
  function post(path, obj) { return api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(obj || {}) }); }

  function view() { return (window.CBMAnalytics && CBMAnalytics.view && CBMAnalytics.view()) || {}; }

  async function openPane() {
    $("agentPane").hidden = false;
    try { state.home = await api("/agent"); } catch (e) { say(e.message); return; }
    $("agentAccess").textContent = "Charts here are computed with " + state.home.computedWith + ".";
    fillDrafts();
    if (!state.home.available) say(state.home.words);
    if (state.draftId) loadDraft(state.draftId); else paint(null);
    $("agentInput").focus();
  }
  function fillDrafts() {
    var sel = $("agentDrafts"); sel.innerHTML = "";
    var o = el("option", null, "New conversation"); o.value = ""; sel.appendChild(o);
    (state.home.drafts || []).forEach(function (d) {
      var oo = el("option", null, d.title + (d.status === "suggested" ? " (sent to the authors)" : d.status === "saved" ? " (saved)" : ""));
      oo.value = d.id; if (d.id === state.draftId) oo.selected = true; sel.appendChild(oo);
    });
  }
  async function loadDraft(id) {
    if (!id) { state.draftId = null; paint(null); return; }
    try { paint(await api("/agent/drafts/" + encodeURIComponent(id))); } catch (e) { say(e.message); }
  }
  function paint(d) {
    state.draft = d; state.draftId = d ? d.id : null;
    var turns = $("agentTurns"); turns.innerHTML = "";
    ((d && d.turns) || []).forEach(function (t) {
      var p = el("div", "an__turn an__turn--" + t.role);
      p.appendChild(el("span", "an__turn-who", t.role === "member" ? "You" : "Agent"));
      p.appendChild(el("p", null, t.text));
      turns.appendChild(p);
    });
    if (!turns.children.length) turns.appendChild(el("p", "an__hint", "Describe a chart below. You can refine it in later messages: \"by quarter instead\", \"only active clients\"."));
    turns.scrollTop = turns.scrollHeight;
    var pv = $("agentPreview"); pv.innerHTML = "";
    var acts = $("agentActs"); acts.innerHTML = "";
    var head = $("agentHeadActs"); head.innerHTML = "";
    if (d) menu(head, [{ label: "Delete this conversation", run: confirmDelete }]);
    var shown = d && d.preview;
    if (!shown) { pv.hidden = true; return; }
    pv.hidden = false;
    pv.appendChild(el("h3", null, shown.name));
    pv.appendChild(el("p", "an__hint", (shown.range ? shown.range + " · " : "") + "computed with " + d.computedWith));
    var body = el("div", "an-panel__body"); pv.appendChild(body);
    try { CBMCharts.renderPanel(body, { title: shown.name, viz: shown.viz, result: shown.result }, {}); }
    catch (e) { body.textContent = "Could not draw this chart."; }
    var canAuthor = state.home && state.home.canAuthor;
    if (canAuthor) {
      acts.appendChild(btn("Save to library", "", saveToLibrary));
      acts.appendChild(btn("Add to a page", "cbm-button--secondary", addToPage));
    } else {
      acts.appendChild(btn(d.status === "suggested" ? "Sent to the authors" : "Ask an author to add this", "", suggest));
    }
    var more = [{ label: "Export to Excel", run: function () { CBMDrill.download("/agent/drafts/" + encodeURIComponent(d.id) + "/export", {}, acts); } }];
    if (canAuthor) {
      more.unshift({ label: "Open in the metric builder", run: function () { if (window.CBMAnalytics) CBMAnalytics.openBuilder(d.metric); } });
      more.push({ label: "Ask an author to add this", run: suggest });
    }
    menu(acts, more);
  }
  function menu(host, items) {
    var wrap = el("span", "and__menuwrap");
    var b = el("button", "cbm-button cbm-button--secondary", "Other actions ▾"); b.type = "button";
    var ul = el("ul", "and__menu"); ul.hidden = true;
    items.forEach(function (it) {
      var li = el("li"); var x = el("button", null, it.label); x.type = "button";
      x.addEventListener("click", function () { ul.hidden = true; it.run(); });
      li.appendChild(x); ul.appendChild(li);
    });
    b.addEventListener("click", function (ev) { ev.stopPropagation(); ul.hidden = !ul.hidden; });
    document.addEventListener("click", function () { ul.hidden = true; });
    wrap.appendChild(b); wrap.appendChild(ul); host.appendChild(wrap);
  }
  // A small pop-up for an action that changes something.
  function dialog(title, bodyEl, actionLabel, run) {
    var d = el("dialog", "and__dialog and__dialog--small");
    var h = el("div", "and__head"); h.appendChild(el("h3", "and__title", title)); d.appendChild(h);
    var b = el("div", "and__body"); b.appendChild(bodyEl); var msg = el("p", "anc-err"); msg.hidden = true; b.appendChild(msg); d.appendChild(b);
    var f = el("div", "and__foot");
    f.appendChild(btn(actionLabel, "", async function () {
      try { await run(); d.close(); d.remove(); } catch (e) { msg.textContent = e.message; msg.hidden = false; }
    }));
    f.appendChild(btn("Cancel", "cbm-button--secondary", function () { d.close(); d.remove(); }));
    d.appendChild(f); document.body.appendChild(d); d.showModal();
  }
  function confirmDelete() {
    dialog("Delete this conversation", el("p", null, "The conversation and its chart are deleted. A chart already saved to the library stays there. This cannot be undone."),
      "Delete", async function () {
        await api("/agent/drafts/" + encodeURIComponent(state.draftId), { method: "DELETE" });
        state.draftId = null; await openPane();
      });
  }
  function suggest() {
    if (state.draft && state.draft.status === "suggested") { say("This chart is already with the authors."); return; }
    dialog("Ask an author to add this", el("p", null, "The chart goes to the analytics authors' Suggestions, with its conversation. They can add it to a page."),
      "Send to the authors", async function () {
        paint((await post("/agent/drafts/" + encodeURIComponent(state.draftId) + "/suggest")).draft);
        say("Sent. The analytics authors will see it under Manage, Suggestions.");
      });
  }
  function saveToLibrary() {
    var name = el("input"); name.type = "text"; name.value = (state.draft.metric || {}).name || "";
    var lab = el("label", "an__lbl"); lab.appendChild(el("span", null, "Name in the library")); lab.appendChild(name);
    dialog("Save to library", lab, "Save", async function () {
      var out = await post("/agent/drafts/" + encodeURIComponent(state.draftId) + "/save", { name: name.value.trim() });
      paint(out.draft); say("Saved to the library as “" + out.metric.name + "”.");
    });
  }
  async function addToPage() {
    var pages = (window.CBMAnalytics && CBMAnalytics.pages()) || [];
    var sel = el("select"); pages.forEach(function (p) { var o = el("option", null, p.title); o.value = p.key; sel.appendChild(o); });
    var lab = el("label", "an__lbl"); lab.appendChild(el("span", null, "Dashboard page")); lab.appendChild(sel);
    var wrap = el("div"); wrap.appendChild(lab);
    wrap.appendChild(el("p", "an__hint", "The chart is saved to the library and placed at the end of the page. A built-in page becomes its editable copy."));
    dialog("Add to a page", wrap, "Add to the page", async function () {
      if (!sel.value) throw new Error("There is no dashboard page to add it to.");
      var out = await post("/agent/drafts/" + encodeURIComponent(state.draftId) + "/add-to-page", { page_key: sel.value });
      paint(out.draft); say("Added to the page. Open the page to see it.");
    });
  }
  async function send() {
    var text = $("agentInput").value.trim();
    if (!text) { say("Describe the chart you want first."); return; }
    say("");
    var v = view();
    var done = window.CBMBusy ? CBMBusy.start($("agentSend")) : function () {};
    try {
      var out = await post("/agent/ask", { message: text, draft_id: state.draftId, range: v.range || null, from: v.from || null, to: v.to || null });
      if (out.answered === false && out.words) { say(out.words); return; }
      $("agentInput").value = "";
      paint(out.draft);
      state.home = await api("/agent"); fillDrafts();
    } catch (e) { if (e.message !== "unauth") say(e.message); }
    finally { done(); }
  }

  // --- the Manage view's Suggestions tab ---------------------------------
  // On the one shared toolbar (UI-31): no filter and no search, so the
  // toolbar is the count and the drop-down at its right end.
  var suggestionGrid = null;
  function suggestionGridOn() {
    if (!suggestionGrid && window.CBMGrid) {
      suggestionGrid = CBMGrid.enhance($("suggestionTable"), { key: "analytics.suggestions",
        toolbar: { host: $("suggestionBar"), noun: "suggestion|suggestions", search: false,
          empty: "No suggestions. When a viewer asks an author to add an agent chart, it is listed here." } });
    }
    return suggestionGrid;
  }
  async function loadSuggestions() {
    var grid = suggestionGridOn(), table = $("suggestionTable"), tb = $("suggestionBody");
    var data;
    try { data = await (window.CBMBusy && CBMBusy.loading ? CBMBusy.loading(table, api("/admin/suggestions")) : api("/admin/suggestions")); }
    catch (e) { if (e.message !== "unauth" && window.CBMAnalytics && CBMAnalytics.notice) CBMAnalytics.notice(e.message); return; }
    var rows = data.suggestions || [];
    tb.textContent = "";
    rows.forEach(function (s) {
      var tr = el("tr");
      tr.appendChild(el("td", null, (s.metric && s.metric.name) || s.title));
      tr.appendChild(el("td", null, s.userName || ""));
      tr.appendChild(el("td", null, (s.updatedAt || "").slice(0, 10)));
      var act = el("td", "an__row-actions");
      act.appendChild(btn("Open in the metric builder", "an__rowbtn", function () { if (window.CBMAnalytics) CBMAnalytics.openBuilder(s.metric); }));
      menu(act, [{ label: "Read the conversation", run: function () {
        var box = el("div"); (s.turns || []).forEach(function (t) { box.appendChild(el("p", null, (t.role === "member" ? "Viewer: " : "Agent: ") + t.text)); });
        dialog("The conversation", box, "Close", async function () {});
      } }, { label: "Dismiss", run: function () {
        dialog("Dismiss this suggestion", el("p", null, "The suggestion leaves this list. The viewer's conversation stays theirs."), "Dismiss", async function () {
          await post("/admin/suggestions/" + encodeURIComponent(s.id) + "/dismiss"); loadSuggestions();
        });
      } }]);
      tr.appendChild(act); tb.appendChild(tr);
    });
    if (grid) grid.refresh();
    if (grid && grid.bar) grid.bar.drawn({ shown: rows.length, total: rows.length, tbody: tb });
  }

  function boot(session) {
    if (!session || !session.agent) return;
    $("agentBtn").hidden = false;
    $("agentBtn").addEventListener("click", openPane);
    $("agentClose").addEventListener("click", function () { $("agentPane").hidden = true; });
    $("agentDrafts").addEventListener("change", function () { loadDraft(this.value); });
    $("agentSend").addEventListener("click", send);
    $("agentInput").addEventListener("keydown", function (ev) { if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) send(); });
    if (session.canAuthor) $("suggestionsTab").hidden = false;
  }
  window.CBMAgent = { boot: boot, loadSuggestions: loadSuggestions };
})();
