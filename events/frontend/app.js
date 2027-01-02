/*
 * Event Administration — /events
 *
 * One page, two views: a sortable/searchable grid of every event, and a record
 * detail with Overview / Registrants / Check-in tabs.
 *
 * House conventions honoured here:
 *  - Action buttons are NEVER disabled and never hidden. They validate on click
 *    and say what is missing (product-wide ruling) — a greyed-out button reads
 *    as a bug and generates support calls.
 *  - Counts are whatever the server computed; nothing is derived twice.
 *  - Every write goes through api(), which surfaces the server's own message
 *    rather than a generic failure.
 */
(function () {
  "use strict";
  // A delete asks first, in the shared pop-up (UI-10; Doug, 12-12-26: every
  // delete of data confirms). Without the shared pop-up, it acts as before.
  function askFirst(text, label) {
    if (!window.CBMDialog || !window.CBMDialog.confirm) return Promise.resolve(true);
    return window.CBMDialog.confirm({ title: "Please confirm", text: text, confirm: label, danger: true });
  }


  var API = "/events/api";
  var state = {
    events: [],
    fields: [],
    links: [],         // Phase B: the partner / funder pickers the live CRM supports
    presenters: { enabled: false, available: false },  // F4: the switch, and whether this CRM has CEventPresenter
    options: {},
    optionLabels: {},   // { field: { storedValue: displayLabel } } from the CRM
    chapterKey: "",
    session: {},
    current: null,      // { event, counts, registrations }
  };

  /* ---------- plumbing ---------- */

  function $(id) { return document.getElementById(id); }

  async function api(path, opts) {
    var options = Object.assign({ headers: { "Content-Type": "application/json" } }, opts || {});
    var resp = await fetch(API + path, options);
    if (resp.status === 401) {
      window.location.href = "/?next=/events/";
      throw new Error("Not signed in.");
    }
    var data = null;
    try { data = await resp.json(); } catch (e) { /* empty body is fine */ }
    if (!resp.ok) {
      throw new Error((data && data.detail) || ("Request failed (" + resp.status + ")"));
    }
    return data;
  }

  /* A save that succeeded but deserves a second look (a display time on an
     unticked event, a display time after the start) — never blocking. */
  function noticeWithWarnings(message, warnings) {
    if (warnings && warnings.length) notice(message + " " + warnings.join(" "), "warn");
    else notice(message, "ok");
  }

  function notice(message, kind) {
    // The page banner sits BEHIND the modal overlay, so a message raised while
    // the editor is open (an upload that failed, a graphic saved) went unseen
    // — "the upload does not seem to work" was a CRM error nobody could read.
    // While the modal is up, the modal's own message slot carries it.
    if (!$("modal").hidden) {
      $("modalMsg").textContent = message || "";
      $("modalMsg").className = "ev__modal-msg" + (kind ? " ev__modal-msg--" + kind : "");
      return;
    }
    var box = $("notice");
    box.textContent = message;
    box.className = "ev__notice" + (kind ? " ev__notice--" + kind : "");
    box.hidden = !message;
    if (message) window.clearTimeout(notice._t);
    if (message) notice._t = window.setTimeout(function () { box.hidden = true; }, 8000);
  }

  function esc(value) { return (value == null ? "" : String(value)); }

  function fmtWhen(item) {
    if (!item.date) return "—";
    return (item.monthShort || "") + " " + (item.day || "") + " · " + (item.time || "");
  }

  function pct(rate) {
    return rate == null ? "—" : Math.round(rate * 100) + "%";
  }

  /* ---------- list ---------- */

  /* An event waiting for a human before it can go on the website.
   *
   * A recording link with the website flag off is exactly what the YouTube
   * import creates, and nothing else in this CRM looks like that — the entity
   * doubles as the organisation's internal calendar, and a team meeting has no
   * recording link. That precision is what makes the automatic switch below
   * safe: it can never land the grid on ninety internal meetings.
   *
   * Why this exists: the import creates events UNPUBLISHED on purpose, so a
   * person can check the date (a video's upload date is not the event date).
   * The grid then opened on "Published to the website" and hid every one of
   * them, so an import looked like it had done nothing. */
  function needsReview(e) {
    return !e.publishToWebsite && !!e.recordingUrl;
  }

  // --- the events list's toolbar and filter (UI-31; prds/grid-standard-plan.md) ---
  // The toolbar, the filter panel, the label, the count, the search, Clear
  // and nothing-found are the shared ones (/shared/gridbar.js). This page
  // declares one filter, Show, and writes no control of its own. Every event
  // is in the browser, so the filter and the search work there.
  //
  // The list opens on Shown or scheduled, its starting view (GS5): Clear
  // returns there, and Show everything gives All events.
  var SHOW_START = "published";
  var SHOW_CHOICES = [
    // Leads the list because it is the only choice that names WORK. Its
    // text carries how many events wait (see renderList).
    { value: "review", label: "Needs review" },
    { value: "published", label: "Shown or scheduled" },
    { value: "upcoming", label: "Upcoming" },
    { value: "past", label: "Past" },
  ];
  // Show takes several values (#139; one while the setting FILTER_SEVERAL is
  // off): an event passes when it fits ANY ticked choice, such as Needs
  // review with Past. The test is handed one text (the setting off) or the
  // whole list of ticked choices (on). Its start is written as one value.
  function showFits(e, show, now) {
    if (show === "review") return needsReview(e);
    if (show === "published") return (e.state || {}).key !== "hidden";
    if (show === "upcoming") return !!e.startsAtUtc && e.startsAtUtc >= now;
    if (show === "past") return !!e.startsAtUtc && e.startsAtUtc < now;
    return true;
  }
  var EVENT_FILTERS = [
    { key: "show", label: "Show", kind: "several", was: "one", start: SHOW_START, options: SHOW_CHOICES,
      test: function (e, show) {
        var now = new Date().toISOString();
        return CBMGridBar.listOf(show).some(function (v) { return showFits(e, v, now); });
      } },
  ];
  // What the search reads: every column the grid shows.
  function eventText(e) {
    var counts = e.summary_counts || {};
    return [e.topic, e.summary, e.category, (e.categories || []).join(" "), e.status, e.format, e.location,
            fmtWhen(e), counts.registered, counts.attended, pct(counts.showRate),
            (e.state || {}).label || (e.publishToWebsite ? "Shown" : "Hidden"), e.recordingUrl ? "Yes" : ""].join(" ");
  }

  /* The shared grid (prds/shared-grid-plan.md § 12): the events list and the
   * registrants are ordered here, from their data (the grid holds only the
   * keys); the conversion report sorts in place. A blank value sorts last
   * either way. */
  var EVENT_SORT = [{ col: "startsAtUtc", dir: "desc" }];
  var eventGrid = null;
  var showSettled = false;   // the opening view is chosen once a visit

  function eventGridOn() {
    if (eventGrid) return eventGrid;
    eventGrid = CBMGrid.enhance($("eventGrid"), { key: "events.list", sort: EVENT_SORT, onSort: function () { renderList(); },
      toolbar: { host: $("eventBar"), noun: "event|events", filters: EVENT_FILTERS, text: eventText,
                 actions: $("eventActions"), empty: "No events yet.",
                 // The member chose for themselves: never move them again.
                 onChange: function () { showSettled = true; renderList(); } } });
    return eventGrid;
  }

  /* Open on the work, when there is any: Needs review takes over whenever an
   * event needs review, over the member's remembered choice (Doug, 12-12-26,
   * option A). Once a visit, and only before the member has chosen for
   * themselves; reloading the list later must not yank them back out of the
   * view they picked. The switch is not written to the member's memory, and a
   * remembered Needs review with nothing left to review opens on the
   * starting view instead of an empty list. An address that names Show wins.
   * The visit shows Needs review ALONE, whatever else was ticked (#139), and
   * "a remembered Needs review" is that choice alone: with another choice
   * ticked beside it the list is not empty for that reason, and is left. */
  function chooseShow() {
    if (showSettled) return;
    showSettled = true;
    if (new URLSearchParams(window.location.search).has("show")) return;
    var held = CBMGridBar.listOf(eventGrid.bar.get("show"));
    if (state.events.some(needsReview)) eventGrid.bar.visit("show", "review");
    else if (held.length === 1 && held[0] === "review") eventGrid.bar.visit("show", SHOW_START);
  }

  function visibleEvents() {
    var rows = state.events.filter(function (e) { return eventGrid.bar.test(e); });
    return CBMGrid.sortBy(rows, gridKeys(eventGrid, EVENT_SORT), eventSortValue);
  }

  function gridKeys(grid, fallback) {
    var keys = grid ? grid.keys() : [];
    return keys.length ? keys : (fallback || []);
  }

  function busyOver(el, promise) {
    return window.CBMBusy && window.CBMBusy.loading ? window.CBMBusy.loading(el, promise) : promise;
  }

  function eventSortValue(row, col) {
    var counts = row.summary_counts || {};
    if (col === "name") return row.topic || "";
    if (col === "startsAtUtc") return row.startsAtUtc || null;
    if (col === "registered" || col === "attended" || col === "showRate") {
      return counts[col] == null ? null : Number(counts[col]);
    }
    if (col === "published") return (row.state || {}).label || (row.publishToWebsite ? "Shown" : "Hidden");
    if (col === "recording") return row.recordingUrl ? "Yes" : null;
    return row[col] == null ? null : String(row[col]);
  }

  function registrantSortValue(r, col) {
    if (col === "name") return ((r.firstName || "") + " " + (r.lastName || "")).trim() || null;
    if (col === "email") return r.email || null;
    if (col === "status") return r.attendanceStatus || null;
    if (col === "source") return r.registrationSource || null;
    if (col === "minutes") return r.minutesAttended == null ? null : Number(r.minutesAttended);
    if (col === "emails") {
      var sent = (r.confirmationSentAt ? ["Confirmed"] : []).concat(r.followUpsSent || []);
      return sent.length ? sent.join(" ") : null;
    }
    return null;
  }

  function renderList() {
    eventGridOn();
    var rows = visibleEvents();
    var body = $("eventRows");
    body.innerHTML = "";
    rows.forEach(function (item) {
      var counts = item.summary_counts || {};
      var tr = document.createElement("tr");
      tr.tabIndex = 0;
      tr.addEventListener("click", function () { openEvent(item.id); });

      function cell(text, className) {
        var td = document.createElement("td");
        if (className) td.className = className;
        td.textContent = text;
        tr.appendChild(td);
        return td;
      }
      var nameCell = cell("");
      var strong = document.createElement("strong");
      strong.textContent = item.topic || "(untitled)";
      nameCell.appendChild(strong);
      // One chip per topic (F1-2); `category` alone is a row from a CRM that
      // still holds the single topic.
      var subjects = (item.categories && item.categories.length)
        ? item.categories : (item.category ? [item.category] : []);
      subjects.forEach(function (subject) {
        var chip = document.createElement("span");
        chip.className = "ev__chip";
        chip.textContent = subject;
        nameCell.appendChild(chip);
      });
      cell(fmtWhen(item));
      cell(item.format || "—");
      cell(item.status || "—");
      cell(counts.registered == null ? "—" : counts.registered, "num");
      cell(counts.attended == null ? "—" : counts.attended, "num");
      cell(pct(counts.showRate), "num");
      // Hidden · Appears <date> · Public · Internal · Internal, limited (F2/F3).
      cell((item.state || {}).label || (item.publishToWebsite ? "Shown" : "Hidden"));
      cell(item.recordingUrl ? "Yes" : "—");
      body.appendChild(tr);
    });
    // The Needs review choice says how many events wait.
    var waiting = state.events.filter(needsReview).length;
    var words = waiting ? "Needs review (" + waiting + ")" : "Needs review";
    if (SHOW_CHOICES[0].label !== words) { SHOW_CHOICES[0].label = words; eventGrid.bar.refresh(); }
    eventGrid.refresh();
    eventGrid.bar.drawn({ shown: rows.length, total: state.events.length, tbody: body });
  }

  async function loadEvents() {
    eventGridOn();
    var data = await busyOver(document.querySelector("#listPanel .ev__gridwrap"), api("/events"));
    state.events = data.events || [];
    await eventGrid.bar.ready;   // the member's remembered view is in place
    chooseShow();
    renderList();
  }

  /* ---------- detail ---------- */

  async function openEvent(id) {
    var data = await busyOver(state.current ? $("detailPanel") : $("listPanel"), api("/events/" + id));
    state.current = data;
    $("listPanel").hidden = true;
    $("detailPanel").hidden = false;
    $("detailTitle").textContent = data.event.topic || "(untitled)";
    showTab("overview");
    renderOverview();
    renderRegistrants();
    renderRoster();
    renderFollowUps().catch(function (e) { $("fuNote").textContent = e.message; });
    if (promoteOn()) renderEventCampaigns().catch(function (e) { $("campNote").textContent = e.message; });
  }

  function backToList() {
    state.current = null;
    $("detailPanel").hidden = true;
    $("listPanel").hidden = false;
    loadEvents().catch(function (e) { notice(e.message, "error"); });
  }

  function showTab(name) {
    Array.prototype.forEach.call(document.querySelectorAll(".ev__tab"), function (t) {
      t.classList.toggle("is-active", t.dataset.tab === name);
    });
    Array.prototype.forEach.call(document.querySelectorAll(".ev__tabpanel"), function (p) {
      p.hidden = p.dataset.panel !== name;
    });
    if (name === "history") renderEventHistory();
    if (name === "feedback") renderEventFeedback();
  }

  /* ---------- Feedback tab (feedback surveys, phases 8 and 9) ---------- */
  var feedbackOpenId = null;  // ?tab=feedback&response=<id>: an alert's link
  function feedbackOn() { return !!(state.session && state.session.feedbackEnabled && window.CBMFeedback); }
  function renderEventFeedback() {
    var raw = state.current && state.current.event && state.current.event.raw;
    if (!feedbackOn() || !raw || !raw.id) return;
    var id = raw.id;
    CBMFeedback.mount($("eventFeedback"), {
      key: "events.feedback",
      about: "event",
      figures: true,   // staff see the average and the net promoter score (FS6)
      openId: feedbackOpenId,
      load: function () { return api("/events/" + encodeURIComponent(id) + "/feedback"); },
      detail: function (rid) { return api("/feedback/" + encodeURIComponent(rid)); },
      markDone: function (rid, note) {
        return api("/feedback/" + encodeURIComponent(rid) + "/done",
                   { method: "POST", body: JSON.stringify({ note: note }) });
      },
    });
    feedbackOpenId = null;
  }

  /* ---------- History tab (mentor login integrity step 5b) ---------- */
  var eventHistoryPanel = null;
  function historyOn() { return !!(state.session && state.session.historyEnabled && window.CBMHistory); }
  function renderEventHistory() {
    var raw = state.current && state.current.event && state.current.event.raw;
    if (!historyOn() || !raw || !raw.id) return;
    if (!eventHistoryPanel) eventHistoryPanel = CBMHistory.mount($("eventHistory"), {
      key: "events.history", emptyText: "No changes recorded for this event yet." });
    eventHistoryPanel.load(API + "/events/" + encodeURIComponent(raw.id) + "/history", true);
  }

  /* ---------- overview: the whole record, read-only ----------
   *
   * Staff check an event here without opening the editor (Doug, 2026-09-16):
   * everything the record holds is on this one screen. The facts column is
   * driven by the SAME field spec the editor is built from (/fields), in the
   * editor's group order, so a field added to the spec appears here without a
   * second edit — and one left out of the spec is not on the record at all.
   * The content column carries what the website shows: the graphic, the
   * Summary, the Full description and the Syllabus. */

  var CONTENT_GROUP = "Content";

  /* The stored value of one spec field, formatted for reading. Every type the
     spec uses has a case; "—" is the empty value everywhere, never a blank. */
  function factValue(spec, raw, event) {
    var value = raw[spec.name];
    if (spec.name === "audience" && !value) {
      // The carry-over rule (design § 3.1): an empty audience reads from the tick.
      return ((event.visibility || {}).audience || "—") + " (not set — read from Show this event)";
    }
    switch (spec.type) {
      case "datetime": return fmtStamp(value);
      case "duration":
        return window.CBMDateTime.formatDuration(
          window.CBMDateTime.durationBetween(raw.dateStart, raw.dateEnd)) || "—";
      case "bool": return value ? "Yes" : "No";
      case "multiEnum": {
        var picked = Array.isArray(value) ? value : [];
        if (!picked.length) {
          return spec.name === "internalTeams" ? "Every signed-in member" : "—";
        }
        return picked.map(function (v) { return optionLabel(spec.name, v); }).join(", ");
      }
      case "int":
        if (spec.name === "venueCapacity") return value ? String(value) : "Unlimited";
        return value == null || value === "" ? "—" : String(value);
      case "image":
        // Named even when absent: "none" is the answer to "why has the website
        // card got no picture?".
        return raw.eventGraphicId ? "uploaded (shown at right)"
          : "none — the card falls back to the recording thumbnail";
      case "url":
        if (spec.name === "recordingUrl" && !value) return "not published";
        return value || "—";
      case "varchar":
        if (spec.name === "zoomWebinarId" && !value) return "not created";
        return value || "—";
      default:
        return value == null || String(value).trim() === "" ? "—" : String(value);
    }
  }

  /* The CRM's display label for a stored option value (a chapter's full name
     for its short label), or the value itself when the CRM has none. */
  function optionLabel(fieldName, value) {
    var labels = state.optionLabels[fieldName] || {};
    return labels[value] || value;
  }

  /* The value a control starts with. An empty audience is read by the
     carry-over rule (ticked = Public, unticked = Internal), so the editor shows
     what the record effectively is rather than a blank (design § 3.1). A new
     event starts Public, reach this chapter — the server applies the same. */
  function initialValue(spec, raw) {
    var value = raw[spec.name];
    var isNew = !raw.id;
    if (spec.name === "audience" && !value) {
      var vis = (state.current && !isNew && state.current.event.visibility) || {};
      return vis.audience || "Public";
    }
    if (spec.name === "publicReach" && !value) return "This chapter";
    if (spec.name === "reachChapters") {
      var list = Array.isArray(value) ? value.slice() : [];
      if (state.chapterKey && list.indexOf(state.chapterKey) === -1) list.push(state.chapterKey);
      return list;
    }
    return value;
  }

  /* A CRM UTC stamp as local wall time, the way the editor's date control
     would show it. */
  function fmtStamp(stamp) {
    if (!stamp) return "—";
    var d = window.CBMDateTime.parseCrmStamp(stamp);
    if (!d) return String(stamp);
    return d.toLocaleDateString(undefined, { weekday: "short", year: "numeric",
                                             month: "short", day: "numeric" })
      + " · " + d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  }

  function factRow(host, label, value) {
    var row = document.createElement("div");
    row.className = "ev__fact";
    var key = document.createElement("span");
    key.className = "ev__fact-key";
    key.textContent = label;
    var val = document.createElement("span");
    val.className = "ev__fact-value";
    if (/^https?:\/\//.test(value)) {
      var link = document.createElement("a");
      link.href = value; link.textContent = value;
      link.target = "_blank"; link.rel = "noopener";
      val.appendChild(link);
    } else {
      val.textContent = value;
    }
    row.appendChild(key); row.appendChild(val);
    host.appendChild(row);
  }

  function factGroup(host, label) {
    var head = document.createElement("h4");
    head.className = "ev__fact-group";
    head.textContent = label;
    host.appendChild(head);
  }

  /* Rich text authored in the CRM is HTML, and the website renders it as HTML
     — so this does too, through the shared sanitizer, because staff-authored
     is not the same as trusted. An empty field shows "—" rather than nothing. */
  function setRich(host, html) {
    var clean = window.CBMRichText ? window.CBMRichText.sanitizeHtml(html || "") : "";
    var probe = document.createElement("div");
    probe.innerHTML = clean;
    var empty = probe.textContent.trim() === "" && !probe.querySelector("img,table,hr");
    host.classList.toggle("ev__prose--empty", empty);
    if (empty) { host.textContent = "—"; return; }
    if (!window.CBMRichText) { host.textContent = html || ""; return; }
    host.innerHTML = clean;
  }

  function renderOverview() {
    var event = state.current.event, counts = state.current.counts || {};
    var raw = event.raw || {};
    var tiles = [
      ["Registered", counts.registered == null ? "—" : counts.registered],
      ["Attended", counts.attended == null ? "—" : counts.attended],
      ["Show rate", pct(counts.showRate)],
      ["Waitlisted", counts.waitlisted || 0],
      ["Seats left", counts.seatsRemaining == null ? "Unlimited" : counts.seatsRemaining],
    ];
    $("overviewTiles").innerHTML = "";
    tiles.forEach(function (pair) {
      var box = document.createElement("div");
      box.className = "ev__tile";
      var value = document.createElement("span");
      value.className = "ev__tile-value";
      value.textContent = pair[1];
      var label = document.createElement("span");
      label.className = "ev__tile-label";
      label.textContent = pair[0];
      box.appendChild(value); box.appendChild(label);
      $("overviewTiles").appendChild(box);
    });

    // --- facts: every spec field, in the editor's groups and order ---
    var host = $("overviewFacts");
    host.innerHTML = "";
    var lastGroup = null;
    state.fields.forEach(function (spec) {
      // The long-form content has its own column; the Summary goes with it.
      if (spec.group === CONTENT_GROUP && spec.type !== "image") return;
      if (spec.name === "description") return;
      if (spec.group !== lastGroup) {
        factGroup(host, spec.group);
        lastGroup = spec.group;
        if (spec.group === "Event") {
          // Not in the spec because it is the CRM's own workflow field, not
          // something the editor writes — but it is on the record.
          factRow(host, "Status", raw.status || "—");
        }
      }
      // Hosting is for an online event; the CRM holds a default on every one.
      if (spec.name === "hostedBy" && raw.format === "In-Person") return;
      factRow(host, spec.label, factValue(spec, raw, event));
    });
    // What the app derives from the record, after what the record stores.
    factGroup(host, "On the website");
    factRow(host, "Public page", event.url || "—");
    factRow(host, "Registration", event.registrationOpen ? "Open" : "Closed");
    factRow(host, "When (as shown)", fmtWhen(event));
    // Phase B: who sponsors it. Every live link renders, "—" when empty, and
    // an unreadable link is "—" too rather than a false "none".
    if (state.links.length) {
      factGroup(host, state.links[0].group || "Sponsorship");
      var sponsors = state.current.sponsors || {};
      state.links.forEach(function (link) {
        var rows = sponsors[link.name];
        factRow(host, link.label, rows && rows.length
          ? rows.map(function (r) { return r.name; }).join(", ") : "—");
      });
    }
    // F4: who presents it, in order. null = the feature is off or the CRM
    // lacks the record type (no group at all); [] = none ("—").
    if (state.presenters.enabled && Array.isArray(state.current.presenters)) {
      factGroup(host, "Presenters");
      var people = state.current.presenters;
      if (!people.length) factRow(host, "Presenters", "—");
      people.forEach(function (p, i) {
        factRow(host, i === 0 ? "Presenters" : "",
          p.name + (p.title ? " — " + p.title : "") + (p.company ? ", " + p.company : ""));
      });
    }

    // --- content: what the website shows, read the way the website reads it ---
    var graphicId = raw.eventGraphicId || "";
    var img = $("overviewGraphic");
    if (graphicId && raw.id) {
      // Served through the app's staff proxy, so it also shows for an
      // unpublished event — the public route is gated on publishing.
      img.src = API + "/events/" + encodeURIComponent(raw.id)
        + "/graphic?v=" + encodeURIComponent(graphicId);
      img.hidden = false;
      $("overviewGraphicEmpty").hidden = true;
    } else {
      img.removeAttribute("src");
      img.hidden = true;
      $("overviewGraphicEmpty").hidden = false;
    }
    $("overviewSummary").textContent = event.summary || "—";
    setRich($("overviewDescription"), event.overview);
    setRich($("overviewSyllabus"), event.syllabus);
  }

  // --- the registrants' toolbar and filter (UI-31; prds/grid-standard-plan.md) ---
  // The shared toolbar again: the count, the search and one declared filter,
  // Status, as tick boxes. Its choices are the statuses the application
  // writes, then any other this event's registrations hold.
  var REG_STATUSES = ["Registered", "Waitlisted", "Attended", "No-Show", "Cancelled"];
  var REG_FILTERS = [
    { key: "status", label: "Status", kind: "several", field: "attendanceStatus",
      options: function () {
        var out = REG_STATUSES.slice();
        ((state.current && state.current.registrations) || []).forEach(function (r) {
          if (r.attendanceStatus && out.indexOf(r.attendanceStatus) < 0) out.push(r.attendanceStatus);
        });
        return out;
      } },
  ];
  function registrantText(r) {
    return [r.firstName, r.lastName, r.email, r.attendanceStatus, r.registrationSource, r.minutesAttended,
            r.confirmationSentAt ? "Confirmed " + fmtStamp(r.confirmationSentAt) : "",
            (r.followUpsSent || []).join(" ")].join(" ");
  }
  var regGrid = null;
  function regGridOn() {
    if (regGrid) return regGrid;
    // The Emails heading carries no data-col in the page (a test reads it
    // as plain <th>Emails</th>), so it is named here before the grid sees it.
    Array.prototype.forEach.call($("regTable").querySelectorAll("thead th"), function (th) {
      if (!th.hasAttribute("data-col") && th.textContent.trim() === "Emails") th.setAttribute("data-col", "emails");
    });
    function redraw() { if (state.current) renderRegistrants(); }
    regGrid = CBMGrid.enhance($("regTable"), { key: "events.registrants", onSort: redraw,
      toolbar: { host: $("regBar"), noun: "registrant|registrants", filters: REG_FILTERS, text: registrantText,
                 actions: $("regActions"), address: false, empty: "Nobody has registered yet.", onChange: redraw } });
    regGrid.bar.ready.then(redraw);
    return regGrid;
  }

  function registrantRows() {
    regGridOn();
    var rows = (state.current.registrations || []).filter(function (r) { return regGrid.bar.test(r); });
    return CBMGrid.sortBy(rows, gridKeys(regGrid), registrantSortValue);
  }

  /* D3-3/D3-4: an Outside host event takes no registrations with us. */
  function outsideHost() {
    var v = state.current && state.current.event && state.current.event.visibility;
    return !!(v && v.outsideHost);
  }

  function renderRegistrants() {
    $("regHostNote").hidden = !outsideHost();
    var rows = registrantRows();
    var body = $("regRows");
    body.innerHTML = "";
    rows.forEach(function (r) {
      var tr = document.createElement("tr");
      function cell(text, className) {
        var td = document.createElement("td");
        if (className) td.className = className;
        td.textContent = text;
        tr.appendChild(td);
        return td;
      }
      cell(((r.firstName || "") + " " + (r.lastName || "")).trim() || "—");
      cell(r.email || "—");
      cell(r.attendanceStatus || "—");
      cell(r.registrationSource || "—");
      cell(r.minutesAttended == null ? "—" : r.minutesAttended, "num");
      tr.appendChild(ledgerCell(r));

      var actions = document.createElement("td");
      actions.appendChild(rowButton("Attended", function () {
        setAttendance(r.id, "Attended");
      }));
      actions.appendChild(rowButton("No-show", function () {
        setAttendance(r.id, "No-Show");
      }));
      actions.appendChild(rowButton("Cancel", function () {
        cancelRegistration(r.id);
      }));
      tr.appendChild(actions);
      body.appendChild(tr);
    });
    regGrid.refresh();
    regGrid.bar.drawn({ shown: rows.length, total: (state.current.registrations || []).length, tbody: body });
  }

  /* The emails this registrant has received: the confirmation (D3) and each
     follow-up kind, from the ledgers on the row. "—" when none. */
  function ledgerCell(r) {
    var td = document.createElement("td");
    td.className = "ev__ledgercell";
    var chips = [];
    if (r.confirmationSentAt) chips.push("Confirmed " + fmtStamp(r.confirmationSentAt));
    (r.followUpsSent || []).forEach(function (kind) { chips.push(kind); });
    if (!chips.length) { td.textContent = "—"; return td; }
    chips.forEach(function (text) {
      var chip = document.createElement("span");
      chip.className = "ev__ledger";
      chip.textContent = text;
      td.appendChild(chip);
    });
    return td;
  }

  /* ---------- follow-up tab (EV-64) ----------
   *
   * One card per kind. Preview runs the same planner the send runs, as a dry
   * run, and shows exactly who would receive it and who is skipped and why.
   * Send is two clicks: the first previews and names the count, the second
   * sends. Buttons are never disabled — a click explains itself. */

  async function renderFollowUps() {
    var host = $("fuCards");
    host.innerHTML = "";
    if (!state.followups) state.followups = await api("/followups");
    var cat = state.followups;
    var parts = [];
    parts.push(cat.enabled
      ? "Sending is configured: emails go out as the shared mailbox, once per registrant per kind."
      : "Sending is not configured on this deployment (Events, Gmail sync and the shared mailbox are all needed). Preview still works; Send will say so.");
    parts.push(cat.remindersAutomatic
      ? "Reminders also go out automatically the day before."
      : "Reminders are not automatic here; send them from this tab.");
    var conf = cat.confirmations || {};
    parts.push(conf.enabled
      ? "Registration confirmations are on: each registrant received theirs when they registered (the Emails column on the Registrants tab)."
      : "Registration confirmations are off (System Settings → Registration confirmation emails).");
    if (outsideHost()) {
      parts.unshift("This event is run by an outside host: registrations are taken on the host's site, so there is nobody here to email.");
    }
    $("fuNote").textContent = parts.join(" ");
    (cat.kinds || []).forEach(function (kind) { host.appendChild(followUpCard(kind)); });
  }

  function followUpCard(kind) {
    var card = document.createElement("section");
    card.className = "ev__fu";
    var title = document.createElement("h3");
    title.textContent = kind.kind;
    card.appendChild(title);
    var desc = document.createElement("p");
    desc.className = "ev__fu-desc";
    desc.textContent = kind.description || "";
    card.appendChild(desc);
    var meta = document.createElement("p");
    meta.className = "ev__fu-meta";
    var fbSurvey = kind.kind === "Survey" && !!(state.followups || {}).feedbackSurveys;
    if (fbSurvey) {
      // Feedback surveys on (decisions 3 and 7): each attendee gets their own
      // survey link from the shared mailbox; no marketing opt-in needed.
      desc.textContent = "The event feedback survey: each attendee gets their own link, with a 0-to-10 recommendation score.";
      meta.textContent = "The feedback survey's own email · goes to Attended · no marketing opt-in needed · never sent twice to one person";
    } else {
      meta.textContent = "Template " + kind.template + " · goes to " + (kind.statuses || []).join(", ")
        + (kind.needsOptIn ? " · marketing opt-in required" : "");
    }
    card.appendChild(meta);
    var actions = document.createElement("div");
    actions.className = "ev__fu-actions";
    var previewBtn = document.createElement("button");
    previewBtn.type = "button";
    previewBtn.className = "cbm-button cbm-button--secondary";
    previewBtn.textContent = "Preview";
    var sendBtn = document.createElement("button");
    sendBtn.type = "button";
    sendBtn.className = "cbm-button";
    sendBtn.textContent = "Send";
    actions.appendChild(previewBtn);
    actions.appendChild(sendBtn);
    card.appendChild(actions);
    var result = document.createElement("div");
    result.className = "ev__fu-result";
    card.appendChild(result);

    var planned = null;   // the last preview, so Send knows the count it names

    function showPlan(plan) {
      result.innerHTML = "";
      if (plan.warning) {
        // EH12: an Other-platform event whose attendance nobody has marked.
        var warn = document.createElement("p");
        warn.className = "ev__fu-error";
        warn.textContent = plan.warning;
        result.appendChild(warn);
      }
      var head = document.createElement("p");
      var n = (plan.recipients || []).length, m = (plan.skipped || []).length;
      head.textContent = n + (n === 1 ? " registrant would receive it" : " registrants would receive it")
        + (m ? ", " + m + " skipped" : "") + ".";
      result.appendChild(head);
      if (n) {
        var ul = document.createElement("ul");
        plan.recipients.forEach(function (p) {
          var li = document.createElement("li");
          li.textContent = (p.name ? p.name + " — " : "") + (p.email || "");
          ul.appendChild(li);
        });
        result.appendChild(ul);
      }
      if (m) {
        var reasons = {};
        plan.skipped.forEach(function (s) { reasons[s.reason] = (reasons[s.reason] || 0) + 1; });
        var why = document.createElement("p");
        why.className = "ev__fu-meta";
        why.textContent = "Skipped: " + Object.keys(reasons).map(function (k) { return reasons[k] + " " + k; }).join(", ") + ".";
        result.appendChild(why);
      }
      (plan.errors || []).forEach(function (err) {
        var e = document.createElement("p");
        e.className = "ev__fu-error";
        e.textContent = err;
        result.appendChild(e);
      });
    }

    async function preview() {
      result.textContent = "Checking…";
      planned = await api("/events/" + state.current.event.id + "/followups", {
        method: "POST", body: JSON.stringify({ kind: kind.kind, preview: true }),
      });
      showPlan(planned);
      sendBtn.textContent = planned.recipients.length
        ? "Send to " + planned.recipients.length : "Send";
      return planned;
    }

    previewBtn.addEventListener("click", function () {
      preview().catch(function (e) { result.textContent = e.message; });
    });
    sendBtn.addEventListener("click", async function () {
      try {
        if (!planned) {
          await preview();
          if (planned.recipients.length) {
            notice("Previewed: " + planned.recipients.length + " would receive the " + kind.kind
              + " email. Click Send to " + planned.recipients.length + " again to send it.", "warn");
          }
          return;
        }
        if (!planned.recipients.length) {
          notice("Nobody would receive the " + kind.kind + " email right now — see the skipped reasons.", "warn");
          return;
        }
        if (!fbSurvey && !(state.followups || {}).enabled) {
          notice("Sending is not configured on this deployment (Events, Gmail sync and the shared mailbox are all needed).", "error");
          return;
        }
        var done = window.CBMBusy ? window.CBMBusy.start(sendBtn) : function () {};
        var sent;
        try {
          sent = await api("/events/" + state.current.event.id + "/followups", {
            method: "POST", body: JSON.stringify({ kind: kind.kind, preview: false }),
          });
        } finally { done(); }
        planned = null;
        sendBtn.textContent = "Send";
        showPlan(sent);
        var okMsg = "Sent the " + kind.kind + " email to " + sent.sent + (sent.sent === 1 ? " registrant." : " registrants.");
        notice((sent.errors || []).length ? okMsg + " " + sent.errors.length + " could not be sent — see the card." : okMsg,
               (sent.errors || []).length ? "warn" : "ok");
        // The ledger chips on the Registrants tab come from the row; re-read.
        var fresh = await api("/events/" + state.current.event.id);
        state.current = fresh;
        renderRegistrants();
      } catch (e) {
        notice(e.message, "error");
      }
    });
    return card;
  }

  function rowButton(label, onClick) {
    var button = document.createElement("button");
    button.type = "button";
    button.className = "ev__rowbtn";
    button.textContent = label;
    button.addEventListener("click", function (e) { e.stopPropagation(); onClick(); });
    return button;
  }

  function renderRoster() {
    var needle = ($("checkinSearch").value || "").trim().toLowerCase();
    var host = $("roster");
    host.innerHTML = "";
    (state.current.registrations || [])
      .filter(function (r) {
        if (!needle) return true;
        return [r.firstName, r.lastName, r.email].join(" ").toLowerCase().indexOf(needle) !== -1;
      })
      .forEach(function (r) {
        var li = document.createElement("li");
        li.className = "ev__rosteritem" + (r.attendanceStatus === "Attended" ? " is-in" : "");
        var who = document.createElement("span");
        who.className = "ev__rostername";
        who.textContent = ((r.firstName || "") + " " + (r.lastName || "")).trim() || r.email || "—";
        li.appendChild(who);
        var action = document.createElement("button");
        action.type = "button";
        action.className = "cbm-button" + (r.attendanceStatus === "Attended" ? " cbm-button--secondary" : "");
        action.textContent = r.attendanceStatus === "Attended" ? "Here ✓" : "Check in";
        action.addEventListener("click", function () { checkIn(r.id); });
        li.appendChild(action);
        host.appendChild(li);
      });
  }

  function activeTab() {
    var tab = document.querySelector(".ev__tab.is-active");
    return tab ? tab.dataset.tab : "overview";
  }

  async function refreshDetail() {
    if (!state.current) return;
    // Keep the operator where they were. Bouncing back to Overview after every
    // check-in means re-clicking the tab for each person in the queue.
    var tab = activeTab();
    await openEvent(state.current.event.id);
    showTab(tab);
  }

  /* ---------- writes ---------- */

  async function setAttendance(id, status) {
    try {
      await api("/registrations/" + id + "/attendance", {
        method: "PUT", body: JSON.stringify({ status: status }),
      });
      notice("Attendance recorded.", "ok");
      await refreshDetail();
    } catch (e) { notice(e.message, "error"); }
  }

  async function checkIn(id) {
    try {
      await api("/registrations/" + id + "/checkin", { method: "POST" });
      await refreshDetail();
    } catch (e) { notice(e.message, "error"); }
  }

  async function cancelRegistration(id) {
    try {
      var result = await api("/registrations/" + id + "/cancel", { method: "POST" });
      notice(result.promoted
        ? "Cancelled — the next person on the waitlist has been given the seat."
        : "Registration cancelled.", "ok");
      await refreshDetail();
    } catch (e) { notice(e.message, "error"); }
  }

  /* ---------- M10: Promote this event and the Campaigns tab ----------
   *
   * Both ride EVENT_PROMOTE, which the session reports. Promote makes one Draft
   * campaign per ticked channel through Marketing Management's API (the user
   * needs that team as well; the server says so in words). The Campaigns tab is
   * read from this app's own events API under the org-wide key. */

  // No default sort: the server's order puts the linked campaigns first.
  var campGrid = null;

  function promoteOn() { return !!(state.session && state.session.promote); }

  function campaignHref(id) { return "/campaigns/record/" + encodeURIComponent(id); }

  async function marketingApi(path, opts) {
    var options = Object.assign({ headers: { "Content-Type": "application/json" } }, opts || {});
    var resp = await fetch("/campaigns/api" + path, options);
    if (resp.status === 401) { window.location.href = "/?next=/events/"; throw new Error("Not signed in."); }
    var data = null;
    try { data = await resp.json(); } catch (e) { /* empty body */ }
    if (!resp.ok) throw new Error((data && data.detail) || ("Request failed (" + resp.status + ")"));
    return data;
  }

  async function openPromote() {
    if (!state.current) return;
    var ev = state.current.event;
    var opts = await busyOver($("detailPanel"), marketingApi("/promote/options?event=" + encodeURIComponent(ev.id)));
    var rows = [];
    openModal("Promote this event", function (body) {
      var intro = document.createElement("p");
      intro.className = "ev__rephint";
      intro.textContent = "Tick the channels to promote “" + (opts.event.name || "this event") + "” by. "
        + "Each makes a draft campaign linked to this event, with a link to its page and the list you choose. "
        + "You then build and sign off each campaign in Marketing Management.";
      body.appendChild(intro);
      var grid = document.createElement("div");
      grid.className = "ev__promote";
      ["Channel", "Campaign name", "List"].forEach(function (h) {
        var d = document.createElement("span"); d.className = "ev__promote-head"; d.textContent = h; grid.appendChild(d);
      });
      opts.channels.forEach(function (ch) {
        var lab = document.createElement("label"); lab.className = "ev__multi-item";
        var box = document.createElement("input"); box.type = "checkbox"; box.checked = !!ch.ticked;
        box.setAttribute("aria-label", ch.words);
        var word = document.createElement("span"); word.textContent = ch.words;
        lab.appendChild(box); lab.appendChild(word); grid.appendChild(lab);
        var name = document.createElement("input"); name.type = "text"; name.value = ch.name || "";
        name.maxLength = 150; name.setAttribute("aria-label", ch.words + " campaign name");
        var pick = document.createElement("select"); pick.setAttribute("aria-label", ch.words + " list");
        var blank = document.createElement("option"); blank.value = ""; blank.textContent = "— choose a list —";
        pick.appendChild(blank);
        (opts.lists || []).forEach(function (l) {
          var o = document.createElement("option"); o.value = l.id;
          o.textContent = l.name + (l.system ? " (ready-made)" : "");
          if (l.id === ch.listId) o.selected = true;
          pick.appendChild(o);
        });
        if (ch.refusal) {
          var off = document.createElement("p"); off.className = "ev__promote-off"; off.textContent = ch.refusal;
          grid.appendChild(off);
        } else {
          grid.appendChild(name); grid.appendChild(pick);
        }
        rows.push({ ch: ch, box: box, name: name, pick: pick });
      });
      body.appendChild(grid);
    }, async function () {
      $("modalMsg").textContent = "";
      var ticked = rows.filter(function (r) { return r.box.checked; });
      if (!ticked.length) { $("modalMsg").textContent = "Tick at least one channel."; return; }
      for (var i = 0; i < ticked.length; i++) {
        var r = ticked[i];
        if (r.ch.refusal) { $("modalMsg").textContent = r.ch.refusal; return; }
        if (!r.name.value.trim()) { $("modalMsg").textContent = "The " + r.ch.words.toLowerCase() + " campaign needs a name."; r.name.focus(); return; }
        if (!r.pick.value) { $("modalMsg").textContent = "Choose the list the " + r.ch.words.toLowerCase() + " campaign sends to."; r.pick.focus(); return; }
      }
      var res = await marketingApi("/promote", { method: "POST", body: JSON.stringify({
        eventId: ev.id,
        channels: ticked.map(function (r) { return { kind: r.ch.kind, name: r.name.value.trim(), listId: r.pick.value }; }),
      }) });
      showPromoted(res);
      renderEventCampaigns().catch(function () { /* the tab says so when opened */ });
    }, "Make the campaigns", { wide: true });
  }

  function showPromoted(res) {
    var made = res.campaigns || [];
    var body = $("modalBody"); body.innerHTML = "";
    var p = document.createElement("p");
    p.textContent = "Made " + made.length + " draft campaign" + (made.length === 1 ? "" : "s")
      + ". Open each to build its list and sign it off:";
    body.appendChild(p);
    var ul = document.createElement("ul"); ul.className = "ev__promote-made";
    made.forEach(function (m) {
      var li = document.createElement("li");
      var a = document.createElement("a"); a.href = campaignHref(m.id); a.textContent = m.name;
      a.addEventListener("click", function (e) { e.preventDefault(); window.open(a.href, "cbm-rec-campaigns-" + m.id); });
      li.appendChild(a);
      (m.warnings || []).forEach(function (w) {
        var s = document.createElement("div"); s.className = "ev__promote-warn"; s.textContent = w; li.appendChild(s);
      });
      ul.appendChild(li);
    });
    body.appendChild(ul);
    $("modalMsg").textContent = "";
    $("modalSave").textContent = "Done";
    modalSave = async function () { closeModal(); showTab("campaigns"); };
    var warned = made.some(function (m) { return (m.warnings || []).length; });
    notice("Made " + made.length + " campaign" + (made.length === 1 ? "" : "s") + " to promote this event."
      + (warned ? " Some need a step by hand — see the list." : ""), warned ? "warn" : "ok");
  }

  function campSortValue(row, col) { return row[col]; }

  async function renderEventCampaigns() {
    if (!state.current || !promoteOn()) return;
    var id = state.current.event.id;
    // No filter (UI-31): the count, the page's Refresh and Options.
    if (!campGrid) {
      campGrid = CBMGrid.enhance($("campTable"), { key: "events.campaigns",
        onSort: function () { drawEventCampaigns(); },
        toolbar: { host: $("campBar"), noun: "campaign|campaigns", search: false, address: false,
                   actions: $("campActions"),
                   empty: "No campaign promotes this event yet. Promote this event, at the top of the page, "
                     + "makes one for each channel." } });
    }
    state.campaigns = await busyOver($("campTable").closest(".ev__tabpanel"), api("/events/" + id + "/campaigns"));
    $("campPeople").hidden = true;
    drawEventCampaigns();
  }

  function numberCell(value, campaignId, measure, label) {
    var td = document.createElement("td"); td.className = "num";
    if (value === null || value === undefined) { td.textContent = "—"; return td; }
    if (!value) { td.textContent = "0"; return td; }
    var b = document.createElement("button"); b.type = "button"; b.className = "ev__numbtn"; b.textContent = String(value);
    b.addEventListener("click", function (e) {
      e.stopPropagation();
      showCampaignPeople(campaignId, measure, label).catch(function (err) { notice(err.message, "error"); });
    });
    td.appendChild(b); return td;
  }

  function drawEventCampaigns() {
    var d = state.campaigns || { rows: [] };
    var rows = (d.rows || []).slice();
    if (campGrid && campGrid.keys().length) rows = CBMGrid.sortBy(rows, campGrid.keys(), campSortValue);
    var tb = $("campRows"); tb.innerHTML = "";
    rows.forEach(function (r) {
      var tr = document.createElement("tr");
      var name = document.createElement("td");
      var a = document.createElement("a"); a.href = campaignHref(r.campaignId); a.textContent = r.name;
      a.addEventListener("click", function (e) { e.preventDefault(); window.open(a.href, "cbm-rec-campaigns-" + r.campaignId); });
      name.appendChild(a);
      if (!r.linked) { var t = document.createElement("span"); t.className = "ev__tag"; t.textContent = "not linked"; t.title = "A registration for this event came through this campaign, but the campaign is not linked to the event."; name.appendChild(t); }
      tr.appendChild(name);
      [r.channel || "—", r.status || "—"].forEach(function (v) { var td = document.createElement("td"); td.textContent = v; tr.appendChild(td); });
      tr.appendChild(numberCell(r.reached, r.campaignId, "reached", r.name));
      tr.appendChild(numberCell(r.registered, r.campaignId, "registered", r.name));
      tr.appendChild(numberCell(r.attended, r.campaignId, "attended", r.name));
      tb.appendChild(tr);
    });
    var none = d.noCampaign || { registered: 0, attended: 0 };
    var tr = document.createElement("tr");
    var lab = document.createElement("td"); lab.textContent = "No campaign"; tr.appendChild(lab);
    ["", "", "num"].forEach(function (cls) { var td = document.createElement("td"); td.textContent = "—"; td.className = cls; tr.appendChild(td); });
    tr.appendChild(numberCell(none.registered, "none", "registered", "No campaign"));
    tr.appendChild(numberCell(none.attended, "none", "attended", "No campaign"));
    tb.appendChild(tr);
    if (campGrid) {
      campGrid.refresh();
      campGrid.bar.drawn({ shown: rows.length, total: rows.length, tbody: tb });
    }
    if (d.creditAvailable === false) {
      $("campNote").textContent = "This CRM does not record which campaign brought a registration, so every "
        + "registration is counted under No campaign.";
    }
  }

  var MEASURE_WORDS = { reached: "Reached by", registered: "Registered through", attended: "Attended through" };

  async function showCampaignPeople(campaignId, measure, label) {
    var id = state.current.event.id;
    var res = await busyOver($("campTable").closest(".ev__tabpanel"), api("/events/" + id + "/campaigns/people?campaign="
      + encodeURIComponent(campaignId) + "&measure=" + encodeURIComponent(measure)));
    var people = res.people || [];
    $("campPeopleTitle").textContent = (campaignId === "none"
      ? (measure === "attended" ? "Attended, no campaign" : "Registered, no campaign")
      : MEASURE_WORDS[measure] + " “" + label + "”") + " — " + people.length;
    var ul = $("campPeopleList"); ul.innerHTML = "";
    people.forEach(function (p) {
      var li = document.createElement("li");
      li.textContent = p.name + (p.email ? " · " + p.email : "") + (p.detail ? " · " + p.detail : "");
      ul.appendChild(li);
    });
    $("campPeople").hidden = false;
    $("campPeople").scrollIntoView({ block: "nearest" });
  }

  /* ---------- modal ---------- */

  var modalSave = null;

  function openModal(title, bodyBuilder, onSave, saveLabel, opts) {
    opts = opts || {};
    $("modalTitle").textContent = title;
    $("modalBody").innerHTML = "";
    $("modalMsg").textContent = "";
    // A record editor opens as a full workspace; a four-field dialog does not.
    // Clear any size the user dragged onto the card last time, or the compact
    // dialog inherits the editor's 80vw.
    var card = document.querySelector(".ev__modal");
    card.classList.toggle("ev__modal--wide", !!opts.wide);
    card.style.width = ""; card.style.height = "";
    bodyBuilder($("modalBody"));
    $("modalSave").textContent = saveLabel || "Save";
    // "Cancel" beside "Cancel the event" would read as the same thing.
    $("modalCancel").textContent = opts.cancelLabel || "Cancel";
    modalSave = onSave;
    $("modal").hidden = false;
    $("modalBody").scrollTop = 0;
  }

  function closeModal() { $("modal").hidden = true; modalSave = null; }

  /* One control per field spec. `opts.big` marks a field the spec wants to give
     room to; the layout classes carry that through to the stylesheet. */
  function field(host, name, label, type, value, options, help, opts) {
    opts = opts || {};
    // A group of checkboxes cannot sit inside one <label>: a click anywhere in
    // it would toggle the first box.
    var wrap = document.createElement(type === "multiEnum" ? "div" : "label");
    wrap.className = "ev__field ev__field--" + type;
    if (opts.big) wrap.classList.add("ev__field--wide");
    var caption = document.createElement("span");
    caption.textContent = label;
    if (opts.required) {
      var req = document.createElement("small");
      req.className = "ev__req"; req.textContent = " Required";
      caption.appendChild(req);
      wrap.dataset.required = label;
    }
    wrap.appendChild(caption);
    var input;
    if (type === "enum") {
      input = document.createElement("select");
      var blank = document.createElement("option");
      blank.value = ""; blank.textContent = "—";
      input.appendChild(blank);
      (options || []).forEach(function (option) {
        var node = document.createElement("option");
        node.value = option; node.textContent = optionLabel(name, option);
        if (option === value) node.selected = true;
        input.appendChild(node);
      });
    } else if (type === "multiEnum") {
      // A row of checkboxes. The group carries the name; the boxes do not, so
      // collectForm reads the group once and gets a list.
      input = document.createElement("div");
      input.className = "ev__multi";
      var chosen = Array.isArray(value) ? value : [];
      var known = (options || []).slice();
      // A stored value no longer offered stays visible (and is dropped by the
      // server on save, because the CRM would refuse the whole save for it).
      chosen.forEach(function (v) { if (known.indexOf(v) === -1) known.push(v); });
      known.forEach(function (option) {
        var item = document.createElement("label");
        item.className = "ev__multi-item";
        var box = document.createElement("input");
        box.type = "checkbox";
        box.value = option;
        box.checked = chosen.indexOf(option) !== -1;
        var text = document.createElement("span");
        var gone = (options || []).indexOf(option) === -1;
        text.textContent = optionLabel(name, option) + (gone ? " (no longer an option)" : "");
        item.appendChild(box); item.appendChild(text);
        input.appendChild(item);
      });
      if (!known.length) {
        var none = document.createElement("small");
        none.textContent = "The CRM offers no options for this field yet.";
        input.appendChild(none);
      }
    } else if (type === "bool") {
      input = document.createElement("input");
      input.type = "checkbox";
      input.checked = !!value;
      wrap.classList.add("ev__field--check");
    } else if (type === "wysiwyg") {
      // The standard rich-text editor product-wide (CBMRichText/Jodit) — these
      // fields hold the website's own event copy, and staff were typing raw
      // HTML into a textarea. create() returns null when the vendor bundle
      // hasn't loaded, so the plain textarea stays as the fallback.
      input = window.CBMRichText
        && window.CBMRichText.create(value == null ? "" : String(value), { minHeight: 280 });
      if (!input) {
        input = document.createElement("textarea");
        input.rows = 14;
        input.value = value == null ? "" : value;
        type = "text";   // read back as a plain value below
      }
    } else if (type === "text") {
      input = document.createElement("textarea");
      input.rows = opts.big ? 5 : 3;
      input.value = value == null ? "" : value;
    } else if (type === "duration") {
      // The shared Duration control — human-labelled presets, matching the
      // session editor. `value` arrives already in seconds (see eventForm).
      input = window.CBMDateTime.createDuration({ value: value, options: options });
    } else if (type === "datetime") {
      // The shared CBMDateTime control (frontend/shared/datetime.js). It owns
      // the local<->UTC conversion; a raw datetime-local input does not, which
      // is how every event created before v0.192.2 was stored four hours early.
      input = window.CBMDateTime.create({ value: value });
    } else {
      input = document.createElement("input");
      input.type = type === "int" ? "number" : "text";
      input.value = value == null ? "" : value;
    }
    // setAttribute, not `.name =` — the datetime control is a <div>, where the
    // property is inert and querySelectorAll("[name]") would never see it.
    input.setAttribute("name", name);
    input.dataset.type = type;
    wrap.appendChild(input);
    if (help) {
      var hint = document.createElement("small");
      hint.textContent = help;
      wrap.appendChild(hint);
    }
    host.appendChild(wrap);
    return input;
  }

  /* The website card image. A CRM file field can't ride the generic field PUT,
     so it gets its own control and its own endpoint — and, since the browser
     can't reach EspoCRM, the preview is proxied by the app. */
  function graphicField(host, raw, spec) {
    var wrap = document.createElement("div");
    wrap.className = "ev__field ev__field--graphic";
    var caption = document.createElement("span");
    caption.textContent = spec.label;
    wrap.appendChild(caption);

    if (!raw.id) {
      var later = document.createElement("small");
      later.textContent = "Save the event first, then add its graphic here.";
      wrap.appendChild(later);
      host.appendChild(wrap);
      return;
    }

    var preview = document.createElement("img");
    preview.className = "ev__graphic";
    preview.alt = "";
    function showPreview() {
      if (raw.eventGraphicId) {
        preview.src = API + "/events/" + encodeURIComponent(raw.id)
          + "/graphic?v=" + encodeURIComponent(raw.eventGraphicId);
        preview.hidden = false;
      } else {
        preview.removeAttribute("src");
        preview.hidden = true;
      }
    }
    showPreview();
    wrap.appendChild(preview);

    // The browser's own file input is the one control here that can't be made
    // to look like CBM, so it is hidden and driven by a real CBM button; the
    // chosen filename is reported beside it so nothing is lost by hiding it.
    var file = document.createElement("input");
    file.type = "file";
    file.className = "ev__filepick";
    file.accept = "image/png,image/jpeg,image/webp,image/gif";
    file.tabIndex = -1;
    wrap.appendChild(file);

    var actions = document.createElement("div");
    actions.className = "ev__graphicactions";
    function button(label) {
      var node = document.createElement("button");
      node.type = "button";
      node.className = "cbm-button cbm-button--secondary";
      node.textContent = label;
      actions.appendChild(node);
      return node;
    }
    var choose = button("Choose image…");
    var upload = button("Upload graphic");
    var remove = button("Remove graphic");
    var chosenName = document.createElement("span");
    chosenName.className = "ev__filename";
    chosenName.textContent = "No image chosen";
    actions.appendChild(chosenName);
    wrap.appendChild(actions);

    choose.addEventListener("click", function () { file.click(); });
    file.addEventListener("change", function () {
      var picked = file.files && file.files[0];
      chosenName.textContent = picked ? picked.name : "No image chosen";
    });

    // Never disabled — validate on click and say what is missing.
    upload.addEventListener("click", function () {
      var chosen = file.files && file.files[0];
      if (!chosen) { notice("Choose an image file first.", "warn"); return; }
      var reader = new FileReader();
      reader.onload = async function () {
        var base64 = String(reader.result || "").split(",")[1] || "";
        try {
          var result = await api("/events/" + encodeURIComponent(raw.id) + "/graphic", {
            method: "POST",
            body: JSON.stringify({
              filename: chosen.name,
              contentType: chosen.type,
              dataBase64: base64,
            }),
          });
          raw.eventGraphicId = (result.raw || {}).eventGraphicId || "";
          showPreview();
          // Refresh the record behind the modal so the Overview tab shows the
          // new picture immediately, whether or not the form is then saved.
          if (state.current) renderOverview();
          notice("Graphic saved.", "ok");
        } catch (err) { notice(err.message, "error"); }
      };
      reader.readAsDataURL(chosen);
    });

    remove.addEventListener("click", async function () {
      if (!raw.eventGraphicId) { notice("This event has no graphic.", "warn"); return; }
      if (!(await askFirst("Remove the event's graphic? The event shows no picture until you upload one.", "Remove graphic"))) return;
      try {
        await api("/events/" + encodeURIComponent(raw.id) + "/graphic", { method: "DELETE" });
        raw.eventGraphicId = "";
        file.value = "";
        chosenName.textContent = "No image chosen";
        showPreview();
        if (state.current) renderOverview();
        notice("Graphic removed.", "ok");
      } catch (err) { notice(err.message, "error"); }
    });

    if (spec.help) {
      var hint = document.createElement("small");
      hint.textContent = spec.help;
      wrap.appendChild(hint);
    }
    host.appendChild(wrap);
  }

  function eventForm(host, raw) {
    raw = raw || {};
    var groups = {};
    state.fields.forEach(function (spec) {
      // App-managed fields (slug, Zoom ids) are the app's business — except the
      // graphic, which is app-managed only because it uploads separately, and a
      // field the spec unlocks under a condition (the Join URL, Internal events
      // only), which renders as a control shown under that condition.
      if (spec.hidden) return;   // derived, not entered (dateEnd)
      if (spec.appManaged && spec.type !== "image" && !spec.editableWhen) return;
      (groups[spec.group] = groups[spec.group] || []).push(spec);
    });
    Object.keys(groups).forEach(function (groupName) {
      var section = document.createElement("fieldset");
      section.className = "ev__group";
      var legend = document.createElement("legend");
      legend.textContent = groupName;
      section.appendChild(legend);
      groups[groupName].forEach(function (spec) {
        if (spec.type === "image") { graphicField(section, raw, spec); return; }
        var value = initialValue(spec, raw);
        if (spec.type === "duration") {
          // `duration` is VIRTUAL in EspoCRM (dateEnd - dateStart) and is often
          // null on the record, so derive it rather than trusting the field.
          value = window.CBMDateTime.durationBetween(raw.dateStart, raw.dateEnd);
        }
        var control = field(section, spec.name, spec.label, spec.type, value,
                            state.options[spec.name], spec.help, { big: spec.big, required: spec.required });
        // showWhen: every rule must hold; editableWhen: any one unlocks it.
        var rule = spec.showWhen ? { all: spec.showWhen }
          : (spec.editableWhen ? { any: spec.editableWhen } : null);
        if (rule) control.closest(".ev__field").dataset.showWhen = JSON.stringify(rule);
      });
      host.appendChild(section);
    });
    sponsorshipGroup(host, raw);
    presentersGroup(host, raw);
    hostingControls(host, raw);
    applyShowWhen(host);
    host.addEventListener("change", function () { applyShowWhen(host); });
  }

  /* The hosting method (event hosting plan step 5, rulings EH4 and EH5). Under
     the choice, one line on what it means for attendees, with the reason when
     its integration is not set up — a method is never hidden for that. A new
     event starts on its audience's default and follows the audience until
     staff pick a method themselves. Once anyone has registered the line says
     the choice is fixed; the server refuses a change (EH4). */
  function hostingMeta(value) {
    var list = (state.hosting && state.hosting.methods) || [];
    for (var i = 0; i < list.length; i++) if (list[i].value === value) return list[i];
    return null;
  }

  function liveRegistrations() {
    return ((state.current && state.current.registrations) || []).filter(function (r) {
      return r.attendanceStatus === "Registered" || r.attendanceStatus === "Waitlisted";
    }).length;
  }

  function hostingControls(host, raw) {
    var sel = host.querySelector('[name="hostedBy"]');
    if (!sel || !state.hosting) return;
    var audienceSel = host.querySelector('[name="audience"]');
    var isNew = !raw.id;
    var touched = false;
    var live = isNew ? 0 : liveRegistrations();
    function audience() { return (audienceSel && audienceSel.value) || "Public"; }
    function offered(value) {
      return Array.prototype.some.call(sel.options, function (o) { return o.value === value; });
    }
    function applyDefault() {
      var d = (state.hosting.defaults || {})[audience()];
      if (d && offered(d)) sel.value = d;
    }
    var webinars = state.hosting.webinars;   // the stored value for Zoom Webinars
    if (isNew) applyDefault();
    else if (!sel.value && offered(webinars)) sel.value = webinars;   // empty is Zoom Webinars

    var line = document.createElement("p");
    line.className = "ev__hosting-explain";
    sel.closest(".ev__field").appendChild(line);

    function update() {
      var meta = hostingMeta(sel.value || webinars);
      var members = audience() === "Internal";
      var text = meta ? (members ? meta.explainMembers : meta.explain) : "";
      // On a members-only event only Zoom Meetings is the application's to set up.
      var counts = meta && (!members || meta.value === "Zoom Meetings");
      var notReady = !!counts && !meta.ready;
      if (notReady) text += " " + meta.reason;
      if (live) {
        text += " Fixed: " + live + (live === 1 ? " person is" : " people are")
          + " registered. To change it, cancel their registrations first.";
      }
      line.textContent = text;
      line.classList.toggle("ev__hosting-explain--warn", notReady);
    }
    sel.addEventListener("change", function () { touched = true; update(); });
    if (audienceSel) {
      // Runs before the form's own change listener, so the show-when rules
      // see the new default.
      audienceSel.addEventListener("change", function () {
        if (isNew && !touched) applyDefault();
        update();
      });
    }
    update();
  }

  /* The check before a save (EH6): the platform in words when the save makes
     or ends a Zoom event, the capacity and overlap warnings, and a refusal the
     save would meet. Anything to confirm turns Save into a second click; a
     change to the form re-checks. */
  var pendingCheck = null;

  async function checkBeforeSave(eventId, changes) {
    var key = (eventId || "new") + "|" + JSON.stringify(changes);
    if (pendingCheck === key) { pendingCheck = null; return true; }
    var res = await api(eventId ? "/events/" + eventId + "/check" : "/events/check", {
      method: "POST", body: JSON.stringify({ changes: changes }),
    });
    var msg = $("modalMsg");
    if (res.refusal) {
      pendingCheck = null;
      msg.className = "ev__modal-msg";
      msg.textContent = res.refusal;
      return false;
    }
    var lines = res.confirm || [];
    if (!lines.length) return true;
    pendingCheck = key;
    msg.className = "ev__modal-msg ev__modal-msg--warn ev__modal-msg--lines";
    msg.textContent = lines.join("\n");
    $("modalSave").textContent = (res.zoom && res.zoom.words) ? "Save and go ahead" : "Save anyway";
    return false;
  }

  /* Phase B — who sponsors this event. One checkbox list per link the live CRM
     has (Partners, Funders), with a filter box because a chapter can hold a
     few dozen partners. These are RELATIONSHIPS: collectForm skips them and
     saveSponsors() sends the exact set to its own endpoint. A role that may
     not list the far entity (options === null) gets the current names and an
     explanation rather than an empty list that reads as "no partners". */
  function sponsorshipGroup(host, raw) {
    if (!state.links.length) return;
    var current = (state.current && raw.id && state.current.sponsors) || {};
    var section = document.createElement("fieldset");
    section.className = "ev__group";
    var legend = document.createElement("legend");
    legend.textContent = state.links[0].group || "Sponsorship";
    section.appendChild(legend);
    state.links.forEach(function (link) {
      var chosen = (current[link.name] || []).map(function (r) { return r.id; });
      var wrap = document.createElement("div");
      wrap.className = "ev__field ev__field--link ev__field--wide";
      var caption = document.createElement("span");
      caption.textContent = link.label;
      wrap.appendChild(caption);
      var box = document.createElement("div");
      box.className = "ev__linkpick";
      box.setAttribute("name", link.name);
      box.dataset.type = "link";
      if (link.options === null) {
        // Read-only: the user's CRM role cannot list the far entity.
        box.dataset.readonly = "1";
        var names = (current[link.name] || []).map(function (r) { return r.name; });
        var note = document.createElement("small");
        note.textContent = (names.length ? names.join(", ") + ". " : "")
          + "Your CRM role cannot list " + link.label.toLowerCase()
          + ", so this cannot be changed here.";
        box.appendChild(note);
      } else {
        var filter = document.createElement("input");
        filter.type = "search";
        filter.placeholder = "Filter " + link.label.toLowerCase() + "…";
        filter.className = "ev__linkpick-filter";
        filter.setAttribute("aria-label", "Filter " + link.label.toLowerCase());
        box.appendChild(filter);
        var list = document.createElement("div");
        list.className = "ev__multi ev__linkpick-list";
        var known = link.options.slice();
        // A linked record the list no longer offers stays visible (and selected),
        // the same rule as a multi-choice value that has drifted out of its enum.
        (current[link.name] || []).forEach(function (r) {
          if (!known.some(function (o) { return o.id === r.id; })) known.push(r);
        });
        known.forEach(function (option) {
          var item = document.createElement("label");
          item.className = "ev__multi-item";
          var check = document.createElement("input");
          check.type = "checkbox";
          check.value = option.id;
          check.checked = chosen.indexOf(option.id) !== -1;
          var text = document.createElement("span");
          text.textContent = option.name;
          item.appendChild(check); item.appendChild(text);
          list.appendChild(item);
        });
        if (!known.length) {
          var none = document.createElement("small");
          none.textContent = "The CRM has no " + link.label.toLowerCase() + " yet.";
          list.appendChild(none);
        }
        filter.addEventListener("input", function () {
          var needle = filter.value.trim().toLowerCase();
          Array.prototype.forEach.call(list.querySelectorAll(".ev__multi-item"), function (item) {
            var hit = !needle || item.textContent.toLowerCase().indexOf(needle) !== -1;
            // A ticked item never hides, or the filter would silently drop it from view.
            item.hidden = !(hit || item.querySelector("input").checked);
          });
        });
        box.appendChild(list);
      }
      wrap.appendChild(box);
      section.appendChild(wrap);
    });
    host.appendChild(section);
  }

  /* The exact set per EDITABLE link, or null when the form has no pickers. */
  function collectLinks() {
    var picks = $("modalBody").querySelectorAll('[data-type="link"]');
    if (!picks.length) return null;
    var out = {};
    Array.prototype.forEach.call(picks, function (box) {
      if (box.dataset.readonly) return;
      out[box.getAttribute("name")] = Array.prototype.filter.call(
        box.querySelectorAll('input[type="checkbox"]'), function (b) { return b.checked; }
      ).map(function (b) { return b.value; });
    });
    return out;
  }

  function sameIds(a, b) {
    var x = (a || []).slice().sort(), y = (b || []).slice().sort();
    return x.length === y.length && x.every(function (v, i) { return v === y[i]; });
  }

  /* Send the pickers' sets when they differ from what the record held. Its own
     request: a relationship cannot ride the record PUT. Errors surface as the
     notice — the event itself has already saved. */
  async function saveSponsors(eventId, picked, before) {
    if (!picked) return null;
    var changed = {};
    Object.keys(picked).forEach(function (name) {
      var had = ((before || {})[name] || []).map(function (r) { return r.id; });
      if (!sameIds(had, picked[name])) changed[name] = picked[name];
    });
    if (!Object.keys(changed).length) return null;
    return api("/events/" + encodeURIComponent(eventId) + "/sponsors", {
      method: "PUT", body: JSON.stringify({ links: changed }),
    });
  }

  /* Conditional fields (F2/F3): Reach only for a Public event, Chapters only
     for a Selected reach, the team limit and Takes registrations only for an
     Internal one; Hosted by only for a Public online event, and the Join URL
     for an Internal event or an Outside host (D3-3). A rule holds when the
     field it depends on is itself shown and holds one of the listed values —
     so Chapters disappears with Reach when the event turns Internal. A field
     is shown when ALL its show rules hold, or ANY of its unlock rules. Hidden
     controls keep their values and are still posted; the server applies the
     rules. */
  function applyShowWhen(host) {
    var wraps = Array.prototype.slice.call(host.querySelectorAll("[data-show-when]"));
    function controlOf(name) { return host.querySelector('[name="' + name + '"]'); }
    function holds(rule) {
      var parent = controlOf(rule.field);
      if (!parent) return false;
      var parentWrap = parent.closest(".ev__field");
      if (parentWrap && parentWrap.dataset.showWhen && !isShown(parentWrap)) return false;
      return rule.values.indexOf(parent.value) !== -1;
    }
    function isShown(wrap) {
      var rule = JSON.parse(wrap.dataset.showWhen);
      return rule.all ? rule.all.every(holds) : (rule.any || []).some(holds);
    }
    wraps.forEach(function (wrap) { wrap.hidden = !isShown(wrap); });
    // The Join URL by hosting method: the host's link on an Outside host
    // event (D3-3), the shared link on Other platform (EH13), and Zoom's own —
    // never typed, so not shown — on Zoom Meetings, members-only included.
    var join = controlOf("virtualMeetingUrl");
    var hosted = controlOf("hostedBy");
    if (join) {
      var joinWrap = join.closest(".ev__field");
      var caption = joinWrap.querySelector("span");
      var method = hosted && !hosted.closest(".ev__field").hidden ? hosted.value : "";
      if (method === "Zoom Meetings") joinWrap.hidden = true;
      if (caption) {
        caption.textContent = method === "Outside host" ? "Host's link (join or registration page)"
          : method === "Other platform" ? "Shared join link (sent to registrants only)"
          : "Join URL";
      }
    }
  }

  // A start or end with a date and no time is refused in words under its
  // field, never saved as empty (#133, UI-28).
  function dateTimeRefused() {
    var bad = window.CBMDateTime && window.CBMDateTime.check ? window.CBMDateTime.check($("modalBody")) : [];
    if (!bad.length) return false;
    $("modalMsg").textContent = bad.join(" ");
    return true;
  }

  // A field the CRM requires is asked for here, by its label, never by the
  // CRM's refusal (UI-28). Only the fields on screen and empty count.
  function requiredMissing(changes) {
    var missing = Array.prototype.filter.call($("modalBody").querySelectorAll("[data-required]"), function (wrap) {
      if (wrap.hidden) return false;
      var v = changes[wrap.querySelector("[name]").getAttribute("name")];
      return v == null || (Array.isArray(v) ? !v.length : String(v).trim() === "");
    });
    if (!missing.length) return false;
    var labels = missing.map(function (w) { return w.dataset.required; });
    $("modalMsg").textContent = labels.length === 1
      ? labels[0] + " is required. Fill it in, then save."
      : "These are required: " + labels.join(", ") + ". Fill them in, then save.";
    missing[0].scrollIntoView({ block: "center" });
    var input = missing[0].querySelector("select, input, textarea");
    if (input) input.focus();
    return true;
  }

  function collectForm() {
    var changes = {};
    Array.prototype.forEach.call($("modalBody").querySelectorAll("[name]"), function (input) {
      var type = input.dataset.type;
      var value;
      if (type === "link") return;   // relationships go through saveSponsors()
      if (type === "bool") value = input.checked;
      else if (type === "multiEnum") {
        value = Array.prototype.filter.call(
          input.querySelectorAll('input[type="checkbox"]'), function (b) { return b.checked; }
        ).map(function (b) { return b.value; });
      }
      else if (type === "int") value = input.value === "" ? null : parseInt(input.value, 10);
      else if (type === "duration") value = window.CBMDateTime.readDuration(input);
      else if (type === "datetime") value = window.CBMDateTime.read(input);
      // The rich-text host is a <div>: its value lives on the control, and
      // getValue() re-sanitizes and returns "" for an untouched empty editor.
      else if (type === "wysiwyg") {
        value = input._cbmRichText ? input._cbmRichText.getValue() : input.value;
      }
      else value = input.value;
      changes[input.getAttribute("name")] = value;
    });
    // `duration` is VIRTUAL in the CRM (dateEnd - dateStart), so sending it
    // stores nothing — which is why every event kept a null duration AND a null
    // dateEnd until v0.192.4. Translate it into the recomputed dateEnd, the same
    // way the session editor does, and drop the virtual field.
    if (changes.duration != null && changes.dateStart) {
      var end = window.CBMDateTime.endStamp(changes.dateStart, changes.duration);
      if (end) changes.dateEnd = end;
    }
    delete changes.duration;
    return changes;
  }

  /* ---------- reports (EV-73 / EV-74) ---------- */

  function tile(host, label, value) {
    var box = document.createElement("div");
    box.className = "ev__tile";
    var v = document.createElement("span");
    v.className = "ev__tile-value";
    v.textContent = value;
    var l = document.createElement("span");
    l.className = "ev__tile-label";
    l.textContent = label;
    box.appendChild(v); box.appendChild(l);
    host.appendChild(box);
  }

  function pctOrDash(rate) {
    return rate == null ? "—" : Math.round(rate * 100) + "%";
  }

  // --- the conversion grid's toolbar and filter (UI-31; prds/grid-standard-plan.md) ---
  // The period is one declared filter, a list of steps (GS6), never two
  // typed dates and a Run button. The server answers it (start and end), and
  // the programme totals follow the same period. The reports open on the
  // last twelve months, the period staff ask about: a starting view (GS5), so
  // Clear returns there and Show everything gives All time. The search works
  // in the browser, over the rows the period brought.
  var PERIOD_START = "12m";
  var PERIODS = [
    { value: "30", label: "Last 30 days" },
    { value: "90", label: "Last 90 days" },
    { value: "12m", label: "Last 12 months" },
    { value: "year", label: "This year" },
    { value: "lastyear", label: "Last year" },
  ];
  function localDay(d) {
    function two(n) { return (n < 10 ? "0" : "") + n; }
    return d.getFullYear() + "-" + two(d.getMonth() + 1) + "-" + two(d.getDate());
  }
  /* A step as the server's start and end days, both included. A period that
   * runs to the present ends today, so an event still to come is never
   * counted as held. */
  function periodRange(step, today) {
    var now = today || new Date(), y = now.getFullYear(), m = now.getMonth(), d = now.getDate();
    if (step === "lastyear") return { start: (y - 1) + "-01-01", end: (y - 1) + "-12-31" };
    if (step === "year") return { start: y + "-01-01", end: localDay(now) };
    if (step === "12m") return { start: localDay(new Date(y - 1, m, d)), end: localDay(now) };
    var n = parseInt(step, 10);
    if (n > 0) return { start: localDay(new Date(y, m, d - n)), end: localDay(now) };
    return { end: localDay(now) };   // All time
  }
  var CONV_FILTERS = [
    { key: "period", label: "Period", kind: "steps", start: PERIOD_START, options: PERIODS,
      param: function (value) { return periodRange(value); } },
  ];
  function conversionText(r) {
    return [r.engagement || "(unnamed)", r.status, (r.firstAttendedUtc || "").slice(0, 10),
            (r.engagementCreatedUtc || "").slice(0, 10)].join(" ");
  }
  var convGrid = null;
  var convRows = [];
  function convGridOn() {
    if (convGrid) return convGrid;
    convGrid = CBMGrid.enhance($("repConvTable"), { key: "events.conversion",
      toolbar: { host: $("convBar"), noun: "conversion|conversions", filters: CONV_FILTERS, text: conversionText,
                 address: false, empty: "No conversions yet.",
                 // A search only narrows the rows already here; a new period asks the server.
                 onChange: function (view, info) {
                   if (info && info.why === "search") drawConversions(); else runReports();
                 } } });
    return convGrid;
  }

  function showReports() {
    $("listPanel").hidden = true;
    $("detailPanel").hidden = true;
    $("reportsPanel").hidden = false;
    runReports();
  }

  function drawConversions() {
    var rows = convRows.filter(function (r) { return convGrid.bar.test(r); });
    var body = $("repConvRows");
    body.innerHTML = "";
    rows.forEach(function (r) {
      var tr = document.createElement("tr");
      [r.engagement || "(unnamed)", r.status || "—",
       (r.firstAttendedUtc || "").slice(0, 10),
       (r.engagementCreatedUtc || "").slice(0, 10)].forEach(function (text) {
        var td = document.createElement("td");
        td.textContent = text;
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
    convGrid.refresh();
    // The size of the whole list is known only for All time.
    var all = convGrid.bar.get("period") ? null : convRows.length;
    convGrid.bar.drawn({ shown: rows.length, total: all, tbody: body });
  }

  var reportRun = 0;
  async function runReports() {
    convGridOn();
    await convGrid.bar.ready;
    var asked = ++reportRun;
    var range = convGrid.bar.params();
    if (!range.end) range = periodRange("");
    var qs = "?start=" + encodeURIComponent(range.start || "")
           + "&end=" + encodeURIComponent(range.end || "");
    try {
      var totals = await busyOver($("reportsPanel"), api("/reports/program" + qs));
      var conv = await busyOver($("reportsPanel"), api("/reports/conversion" + qs));
      if (asked !== reportRun) return;   // a later period was chosen meanwhile
      var host = $("repTotals");
      host.innerHTML = "";
      tile(host, "Events held", totals.eventsHeld);
      tile(host, "Unique attendees", totals.uniqueAttendees);
      tile(host, "Total attendances", totals.totalAttendances);
      tile(host, "Came more than once", totals.repeatAttendees);
      tile(host, "Repeat rate", pctOrDash(totals.repeatRate));

      var chost = $("repConvTiles");
      chost.innerHTML = "";
      tile(chost, "Attendees", conv.attendees);
      tile(chost, "Became clients", conv.converted);
      tile(chost, "Conversion rate", pctOrDash(conv.conversionRate));

      convRows = conv.rows || [];
      drawConversions();
    } catch (e) {
      notice(e.message, "error");
    }
  }

  /* ---------- presenters (Track F, F4) ----------
     Who presents this event. Entries are RECORDS (CEventPresenter) saved as
     they are edited through their own endpoints, independent of the event
     form's Save — the graphic's pattern, not the sponsors'. Nothing in this
     group carries a [name] attribute: collectForm must never read these as
     event fields. Design: prds/events/CBM_Events_Presenters_Design.md § 4. */

  function presentersGroup(host, raw) {
    var info = state.presenters || {};
    if (!info.enabled) return;
    var section = document.createElement("fieldset");
    section.className = "ev__group ev__group--presenters";
    var legend = document.createElement("legend");
    legend.textContent = "Presenters";
    section.appendChild(legend);
    var note = document.createElement("small");
    note.className = "ev__presenters-note";
    if (!info.available) {
      note.textContent = "Presenters need the CEventPresenter record type in this CRM — see the Events CRM handoff.";
      section.appendChild(note); host.appendChild(section); return;
    }
    if (!raw.id) {
      note.textContent = "Save the event first, then add its presenters here.";
      section.appendChild(note); host.appendChild(section); return;
    }
    var list = document.createElement("div");
    list.className = "ev__presenters";
    section.appendChild(list);
    renderPresenterList(list, raw);
    presenterAdd(section, raw, list);
    host.appendChild(section);
  }

  function presenterRows() {
    return (state.current && Array.isArray(state.current.presenters)) ? state.current.presenters : [];
  }

  async function reloadPresenters(raw, list) {
    var data = await api("/events/" + encodeURIComponent(raw.id) + "/presenters");
    if (state.current) state.current.presenters = data.presenters || [];
    renderPresenterList(list, raw);
    if (state.current) renderOverview();
  }

  function renderPresenterList(list, raw) {
    list.innerHTML = "";
    var rows = presenterRows();
    if (!rows.length) {
      var empty = document.createElement("small");
      empty.textContent = "No presenters yet.";
      list.appendChild(empty);
      return;
    }
    rows.forEach(function (p, i) { list.appendChild(presenterCard(p, i, rows.length, raw, list)); });
  }

  function presenterMedia(p, size) {
    var media = document.createElement("div");
    media.className = "ev__presenter-media";
    if (p.photoUrl) {
      var img = document.createElement("img");
      img.className = "ev__presenter-photo";
      img.alt = "";
      img.src = p.photoUrl;
      media.appendChild(img);
    } else {
      var initials = document.createElement("span");
      initials.className = "ev__presenter-initials";
      var parts = String(p.name || "").trim().split(/\s+/).filter(Boolean);
      initials.textContent = (parts.length ? parts[0][0] : "") + (parts.length > 1 ? parts[parts.length - 1][0] : "");
      media.appendChild(initials);
    }
    return media;
  }

  function smallButton(label, cls) {
    var node = document.createElement("button");
    node.type = "button";
    node.className = "cbm-button cbm-button--secondary ev__presenter-btn" + (cls ? " " + cls : "");
    node.textContent = label;
    return node;
  }

  function presenterCard(p, index, total, raw, list) {
    var card = document.createElement("div");
    card.className = "ev__presenter";
    card.appendChild(presenterMedia(p));
    var body = document.createElement("div");
    body.className = "ev__presenter-body";
    var name = document.createElement("strong");
    name.textContent = p.name || "(unnamed)";
    body.appendChild(name);
    var role = [p.title, p.company].filter(Boolean).join(" · ");
    var roleLine = document.createElement("div");
    roleLine.className = "ev__presenter-role";
    roleLine.textContent = role || "—";
    body.appendChild(roleLine);
    var bioLine = document.createElement("div");
    bioLine.className = "ev__presenter-biopreview";
    var tmp = document.createElement("div");
    tmp.innerHTML = p.biography || "";
    var text = (tmp.textContent || "").trim();
    bioLine.textContent = text ? (text.length > 140 ? text.slice(0, 140) + "…" : text) : "No biography yet.";
    body.appendChild(bioLine);
    card.appendChild(body);

    var actions = document.createElement("div");
    actions.className = "ev__presenter-actions";
    var up = smallButton("Up"), down = smallButton("Down"), edit = smallButton("Edit"), remove = smallButton("Remove");
    [up, down, edit, remove].forEach(function (b) { actions.appendChild(b); });
    card.appendChild(actions);

    // Never disabled: an edge move explains itself.
    async function move(delta) {
      var ids = presenterRows().map(function (r) { return r.id; });
      var to = index + delta;
      if (to < 0 || to >= ids.length) { notice(delta < 0 ? "Already first." : "Already last.", "warn"); return; }
      ids.splice(to, 0, ids.splice(index, 1)[0]);
      try {
        await api("/events/" + encodeURIComponent(raw.id) + "/presenters/order", {
          method: "PUT", body: JSON.stringify({ ids: ids }),
        });
        await reloadPresenters(raw, list);
      } catch (err) { notice(err.message, "error"); }
    }
    up.addEventListener("click", function () { move(-1); });
    down.addEventListener("click", function () { move(1); });
    edit.addEventListener("click", function () { presenterEditor(card, p, raw, list); });
    remove.addEventListener("click", function () {
      // One-line confirmation in place, the rail's pattern.
      actions.innerHTML = "";
      var q = document.createElement("span");
      q.className = "ev__presenter-confirm";
      q.textContent = "Remove " + (p.name || "this presenter") + " from this event?";
      var yes = smallButton("Yes"), no = smallButton("No");
      actions.appendChild(q); actions.appendChild(yes); actions.appendChild(no);
      no.addEventListener("click", function () { renderPresenterList(list, raw); });
      yes.addEventListener("click", async function () {
        try {
          await api("/events/" + encodeURIComponent(raw.id) + "/presenters/" + encodeURIComponent(p.id), { method: "DELETE" });
          notice("Presenter removed.", "ok");
          await reloadPresenters(raw, list);
        } catch (err) { notice(err.message, "error"); }
      });
    });
    return card;
  }

  /* Edit in place: title, company, the biography in the shared rich-text
     editor WITHOUT an uploadImage hook (public text; its readers cannot reach
     the attachment proxy — the mentor-biography rule), and the photo, which
     uploads at once like the event graphic. */
  function presenterEditor(card, p, raw, list) {
    card.innerHTML = "";
    card.classList.add("ev__presenter--editing");
    var base = "/events/" + encodeURIComponent(raw.id) + "/presenters/" + encodeURIComponent(p.id);

    var photoWrap = document.createElement("div");
    photoWrap.className = "ev__presenter-photoedit";
    var media = presenterMedia(p);
    photoWrap.appendChild(media);
    var file = document.createElement("input");
    file.type = "file"; file.className = "ev__filepick";
    file.accept = "image/png,image/jpeg,image/webp,image/gif"; file.tabIndex = -1;
    photoWrap.appendChild(file);
    var choose = smallButton("Choose photo…"), uploadBtn = smallButton("Upload photo"), clearBtn = smallButton("Remove photo");
    var chosenName = document.createElement("span");
    chosenName.className = "ev__filename"; chosenName.textContent = "No image chosen";
    var photoActions = document.createElement("div");
    photoActions.className = "ev__graphicactions";
    [choose, uploadBtn, clearBtn, chosenName].forEach(function (n) { photoActions.appendChild(n); });
    photoWrap.appendChild(photoActions);
    choose.addEventListener("click", function () { file.click(); });
    file.addEventListener("change", function () {
      var picked = file.files && file.files[0];
      chosenName.textContent = picked ? picked.name : "No image chosen";
    });
    uploadBtn.addEventListener("click", function () {
      var chosen = file.files && file.files[0];
      if (!chosen) { notice("Choose an image file first.", "warn"); return; }
      var reader = new FileReader();
      reader.onload = async function () {
        var base64 = String(reader.result || "").split(",")[1] || "";
        try {
          var result = await api(base + "/photo", {
            method: "POST",
            body: JSON.stringify({ filename: chosen.name, contentType: chosen.type, dataBase64: base64 }),
          });
          p = result.presenter || p;
          photoWrap.replaceChild(presenterMedia(p), media); media = photoWrap.firstChild;
          notice("Photo saved. The mentor's own profile photo is unchanged.", "ok");
        } catch (err) { notice(err.message, "error"); }
      };
      reader.readAsDataURL(chosen);
    });
    clearBtn.addEventListener("click", async function () {
      if (!p.photoUrl) { notice("This presenter has no photo.", "warn"); return; }
      if (!(await askFirst("Remove this presenter's photo? The mentor's own profile photo is unchanged.", "Remove photo"))) return;
      try {
        var result = await api(base + "/photo", { method: "DELETE" });
        p = result.presenter || p;
        photoWrap.replaceChild(presenterMedia(p), media); media = photoWrap.firstChild;
        notice("Photo removed.", "ok");
      } catch (err) { notice(err.message, "error"); }
    });
    card.appendChild(photoWrap);

    var form = document.createElement("div");
    form.className = "ev__presenter-form";
    var heading = document.createElement("strong");
    heading.textContent = p.name || "(unnamed)";
    form.appendChild(heading);
    function textInput(label, value) {
      var wrap = document.createElement("label");
      wrap.className = "ev__field";
      var cap = document.createElement("span"); cap.textContent = label; wrap.appendChild(cap);
      var input = document.createElement("input");
      input.type = "text"; input.value = value || "";
      wrap.appendChild(input); form.appendChild(wrap);
      return input;
    }
    var title = textInput("Title", p.title);
    var company = textInput("Company", p.company);
    var bioWrap = document.createElement("div");
    bioWrap.className = "ev__field ev__field--wide";
    var bioCap = document.createElement("span"); bioCap.textContent = "Biography (for this event)"; bioWrap.appendChild(bioCap);
    var bio = window.CBMRichText && window.CBMRichText.create(p.biography || "", { minHeight: 180 });
    if (!bio) { bio = document.createElement("textarea"); bio.rows = 8; bio.value = p.biography || ""; }
    bioWrap.appendChild(bio);
    var hint = document.createElement("small");
    hint.textContent = "Copied once from a mentor's profile when they were added; edit it for this event. It is never updated from the profile, and images are not allowed here.";
    bioWrap.appendChild(hint);
    form.appendChild(bioWrap);

    var buttons = document.createElement("div");
    buttons.className = "ev__presenter-actions";
    var save = smallButton("Save presenter", "cbm-button--primary"), cancel = smallButton("Cancel");
    buttons.appendChild(save); buttons.appendChild(cancel);
    form.appendChild(buttons);
    card.appendChild(form);

    cancel.addEventListener("click", function () { renderPresenterList(list, raw); });
    save.addEventListener("click", async function () {
      var changes = {
        presenterTitle: title.value,
        presenterCompany: company.value,
        biography: bio._cbmRichText ? bio._cbmRichText.getValue() : bio.value,
      };
      try {
        await api(base, { method: "PUT", body: JSON.stringify({ changes: changes }) });
        notice("Presenter saved.", "ok");
        await reloadPresenters(raw, list);
      } catch (err) { notice(err.message, "error"); }
    });
  }

  /* Add a presenter: search the CRM's Contacts by name or email, or add a
     new person — found by email and reused, else created (F4-3). */
  function presenterAdd(section, raw, list) {
    var box = document.createElement("div");
    box.className = "ev__presenters-add";
    var cap = document.createElement("span");
    cap.className = "ev__presenters-addcap";
    cap.textContent = "Add a presenter";
    box.appendChild(cap);
    var search = document.createElement("input");
    search.type = "search"; search.className = "ev__presenters-search";
    search.placeholder = "Search contacts by name or email…";
    box.appendChild(search);
    var results = document.createElement("div");
    results.className = "ev__presenters-results";
    box.appendChild(results);

    var timer = null;
    search.addEventListener("input", function () {
      clearTimeout(timer);
      var q = search.value.trim();
      if (q.length < 2) { results.innerHTML = ""; return; }
      timer = setTimeout(async function () {
        try {
          var data = await api("/presenters/search?q=" + encodeURIComponent(q));
          results.innerHTML = "";
          var rows = data.contacts || [];
          if (!rows.length) {
            var none = document.createElement("small");
            none.textContent = "No contact matches. Add them as a new presenter below.";
            results.appendChild(none);
          }
          rows.forEach(function (c) {
            var hit = document.createElement("button");
            hit.type = "button"; hit.className = "ev__presenters-hit";
            hit.textContent = c.name + (c.email ? " — " + c.email : "") + (c.company ? " · " + c.company : "") + (c.isMentor ? "  [Mentor]" : "");
            hit.addEventListener("click", function () { addPresenter({ contactId: c.id }); });
            results.appendChild(hit);
          });
        } catch (err) { notice(err.message, "error"); }
      }, 250);
    });

    var newToggle = smallButton("+ New presenter");
    box.appendChild(newToggle);
    var form = document.createElement("div");
    form.className = "ev__presenters-newform";
    form.hidden = true;
    function input(label, type) {
      var wrap = document.createElement("label");
      wrap.className = "ev__field";
      var c = document.createElement("span"); c.textContent = label; wrap.appendChild(c);
      var i = document.createElement("input"); i.type = type || "text"; wrap.appendChild(i);
      form.appendChild(wrap); return i;
    }
    var first = input("First name"), last = input("Last name"), email = input("Email", "email"),
        title = input("Title"), company = input("Company");
    var addBtn = smallButton("Add presenter", "cbm-button--primary");
    form.appendChild(addBtn);
    box.appendChild(form);
    newToggle.addEventListener("click", function () { form.hidden = !form.hidden; });
    addBtn.addEventListener("click", function () {
      // Validate on click and name what is missing — never a disabled button.
      if (!first.value.trim() || !last.value.trim()) { notice("A new presenter needs a first and last name.", "warn"); return; }
      if (!email.value.trim() || email.value.indexOf("@") === -1) { notice("A new presenter needs an email address.", "warn"); return; }
      addPresenter({ firstName: first.value, lastName: last.value, email: email.value, title: title.value, company: company.value });
    });

    async function addPresenter(payload) {
      try {
        await api("/events/" + encodeURIComponent(raw.id) + "/presenters", {
          method: "POST", body: JSON.stringify(payload),
        });
        search.value = ""; results.innerHTML = "";
        [first, last, email, title, company].forEach(function (i) { i.value = ""; });
        form.hidden = true;
        notice("Presenter added.", "ok");
        await reloadPresenters(raw, list);
      } catch (err) { notice(err.message, "error"); }
    }
    section.appendChild(box);
  }

  /* ---------- actions ---------- */

  function newEvent() {
    pendingCheck = null;
    openModal("New event", function (host) { eventForm(host, {}); }, async function () {
      if (dateTimeRefused()) return false;
      var changes = collectForm();
      if (!changes.name || !changes.name.trim()) {
        $("modalMsg").textContent = "An event needs a title.";
        return false;
      }
      if (requiredMissing(changes)) return false;
      if (!(await checkBeforeSave(null, changes))) return false;
      var picked = collectLinks();
      var result = await api("/events", {
        method: "POST", body: JSON.stringify({ changes: changes }),
      });
      var sponsorError = null;
      try { await saveSponsors(result.raw.id, picked, {}); }
      catch (e) { sponsorError = e; }
      closeModal();
      noticeWithWarnings("Event created.", result.warnings);
      if (sponsorError) notice("The event was created, but its partners and funders were not saved: " + sponsorError.message, "error");
      await loadEvents();
      await openEvent(result.raw.id);
    }, "Create event", { wide: true });
  }

  function editEvent() {
    var raw = state.current.event.raw || {};
    pendingCheck = null;
    openModal("Edit event", function (host) { eventForm(host, raw); }, async function () {
      if (dateTimeRefused()) return false;
      var changes = collectForm();
      if (!changes.name || !changes.name.trim()) {
        $("modalMsg").textContent = "An event needs a title.";
        return false;
      }
      if (requiredMissing(changes)) return false;
      if (!(await checkBeforeSave(raw.id, changes))) return false;
      var picked = collectLinks();
      var result = await api("/events/" + raw.id, {
        method: "PUT", body: JSON.stringify({ changes: changes }),
      });
      var sponsorError = null;
      try { await saveSponsors(raw.id, picked, state.current.sponsors); }
      catch (e) { sponsorError = e; }
      closeModal();
      if (sponsorError) notice("Saved, but the partners and funders were not: " + sponsorError.message, "error");
      var zoom = result.zoom || {};
      noticeWithWarnings(zoom.ok && zoom.action && zoom.action !== "skipped"
        ? "Saved. " + zoomNoun(zoom.product) + " " + zoom.action + "."
        : (zoom.disabled && zoom.reason ? "Saved. " + zoom.reason + "." : "Saved."),
        result.warnings);
      await refreshDetail();
    }, "Save", { wide: true });
  }

  function addRegistrant(walkIn) {
    openModal(walkIn ? "Add walk-in" : "Add registrant", function (host) {
      field(host, "firstName", "First name", "varchar", "");
      field(host, "lastName", "Last name", "varchar", "");
      field(host, "email", "Email", "varchar", "",
            null, "Optional, but without it they cannot become a CRM contact.");
      field(host, "phone", "Phone", "varchar", "");
    }, async function () {
      var values = collectForm();
      if (!values.firstName || !values.firstName.trim()) {
        $("modalMsg").textContent = "A first name is required.";
        return false;
      }
      values.walkIn = !!walkIn;
      await api("/events/" + state.current.event.raw.id + "/registrants", {
        method: "POST", body: JSON.stringify(values),
      });
      closeModal();
      notice(walkIn ? "Walk-in checked in." : "Registrant added.", "ok");
      await refreshDetail();
    }, walkIn ? "Add and check in" : "Add");
  }

  function addRecording() {
    var raw = state.current.event.raw || {};
    openModal("Recording", function (host) {
      field(host, "url", "YouTube URL", "varchar", raw.recordingUrl || "",
            null, "Upload the recording to YouTube, then paste the watch link here. Leave blank to remove.");
    }, async function () {
      await api("/events/" + raw.id + "/recording", {
        method: "POST", body: JSON.stringify({ url: collectForm().url || "" }),
      });
      closeModal();
      notice("Recording updated.", "ok");
      await refreshDetail();
    });
  }

  function zoomNoun(product) {
    return product === "meeting" ? "Zoom Meeting" : "Zoom webinar";
  }

  /* The Zoom button. It names the platform before it acts (EH6): the first
     click asks the check what it would do and says so in words; the second,
     within the minute, goes ahead. */
  var zoomArmed = 0;

  async function syncZoom() {
    var raw = state.current.event.raw || {};
    var info = (state.current.event.visibility || {}).hosting || {};
    // Never disabled: explain rather than grey out (product-wide ruling).
    if (!info.product) {
      notice(info.method === "Other platform" || info.method === "Outside host"
        ? "This event is hosted on another platform, so it has no Zoom event."
        : "This event has no Zoom event to make: a members-only event gets one only "
          + "on Zoom Meetings, and an in-person event never does.", "error");
      return;
    }
    if (info.ready === false) {
      notice((info.label || zoomNoun(info.product)) + " is not set up yet, so no Zoom "
           + "event can be made. Ask an administrator to set it up in System Settings.",
             "error");
      return;
    }
    try {
      if (Date.now() - zoomArmed > 60000) {
        var check = await api("/events/" + raw.id + "/check?force=true", {
          method: "POST", body: JSON.stringify({ changes: {} }),
        });
        var words = (check.zoom || {}).words;
        if (words) {
          zoomArmed = Date.now();
          noticeWithWarnings(words + " Click the Zoom button again to go ahead.",
                             (check.confirm || []).slice(1));
          return;
        }
      }
      zoomArmed = 0;
      var result = await api("/events/" + raw.id + "/zoom", { method: "POST" });
      var zoom = result.zoom || {};
      notice(zoom.ok ? zoomNoun(zoom.product || info.product) + " " + zoom.action + "."
                     : (zoom.error || zoom.reason || "Zoom did nothing."),
             zoom.ok ? "ok" : "error");
      await refreshDetail();
    } catch (e) { notice(e.message, "error"); }
  }

  /* ---------- Cancel event (prds/events/event-cancellation-plan.md) ---------- */
  function cancelOn() { return !!(state.session && state.session.cancelEnabled); }

  function textP(host, text, cls) {
    var p = document.createElement("p"); p.textContent = text;
    if (cls) p.className = cls;
    host.appendChild(p); return p;
  }

  async function openCancel() {
    var raw = (state.current && state.current.event && state.current.event.raw) || {};
    if (!raw.id) { notice("Open an event first.", "error"); return; }
    var info;
    try { info = await api("/events/" + encodeURIComponent(raw.id) + "/cancel"); }
    catch (e) { notice(e.message, "error"); return; }
    if (info.refusal) {
      openModal("Cancel event", function (host) {
        host.classList.add("ev__cancel");
        textP(host, info.refusal);
      }, async function () { closeModal(); }, "Close");
      return;
    }
    var c = info.counts || {};
    var told = (c.registered || 0) + (c.waitlisted || 0);
    var reasonBox;
    openModal("Cancel event", function (host) {
      host.classList.add("ev__cancel");
      textP(host, "Cancel " + (info.name || "this event") + (info.when ? ", " + info.when : "") + "?");
      textP(host, (c.registered || 0) + " registered and " + (c.waitlisted || 0) + " on the waiting list.");
      var what = "The event is taken off every page and stops taking registrations.";
      if (info.zoom) what += " Its Zoom event is deleted, without Zoom's own email.";
      what += told
        ? (info.emailReady
            ? " All " + told + " are sent the EventCancelled email."
            : " Email is not set up on this system, so nobody will be told: tell them another way.")
        : " Nobody is registered, so no email is sent.";
      textP(host, what);
      textP(host, "This cannot be undone.", "ev__modal-msg--warn");
      var label = document.createElement("label");
      label.textContent = "Reason, shown in the email (optional)";
      reasonBox = document.createElement("textarea");
      reasonBox.id = "cancelReason";
      label.appendChild(reasonBox);
      host.appendChild(label);
    }, async function () {
      var result = await api("/events/" + encodeURIComponent(raw.id) + "/cancel", {
        method: "POST", body: JSON.stringify({ reason: reasonBox ? reasonBox.value : "" }),
      });
      showCancelResult(result);
      await refreshDetail();
    }, "Cancel the event", { cancelLabel: "Keep the event" });
  }

  function showCancelResult(result) {
    var emails = result.emails || {};
    openModal("Event cancelled", function (host) {
      host.classList.add("ev__cancel");
      var z = result.zoom || {};
      textP(host, "The event is cancelled.");
      textP(host, z.action === "cancelled" ? "Its Zoom event is deleted."
                : (z.ok ? "It had no Zoom event." : "Its Zoom event could not be deleted."));
      textP(host, (emails.sent || 0) + " email(s) sent"
            + (emails.failed ? ", " + emails.failed + " could not be sent" : "")
            + (emails.skipped ? ", " + emails.skipped + " skipped" : "") + ".");
      (result.warnings || []).forEach(function (w) { textP(host, w, "ev__modal-msg--warn"); });
      var odd = (emails.results || []).filter(function (r) { return !r.ok; });
      if (odd.length) {
        var ul = document.createElement("ul"); ul.className = "ev__cancel-result";
        odd.forEach(function (r) {
          var li = document.createElement("li");
          li.textContent = (r.to || "(no address)") + ": " + (r.error || r.skipped || "");
          ul.appendChild(li);
        });
        host.appendChild(ul);
      }
    }, async function () { closeModal(); }, "Close");
  }

  function wireOtherActions() {
    var btn = $("otherBtn"), menu = $("otherMenu");
    function close() { menu.hidden = true; btn.setAttribute("aria-expanded", "false"); }
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      menu.hidden = !menu.hidden;
      btn.setAttribute("aria-expanded", menu.hidden ? "false" : "true");
    });
    document.addEventListener("click", close);
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
    $("cancelEventItem").addEventListener("click", function () {
      close();
      openCancel().catch(function (e) { notice(e.message, "error"); });
    });
  }

  /* ---------- boot ---------- */

  function wire() {
    $("reportsBtn").addEventListener("click", showReports);
    $("reportsBack").addEventListener("click", function () {
      $("reportsPanel").hidden = true;
      $("listPanel").hidden = false;
    });
    $("refreshBtn").addEventListener("click", function () {
      loadEvents().then(function () { notice("Refreshed.", "ok"); })
                  .catch(function (e) { notice(e.message, "error"); });
    });
    $("newEventBtn").addEventListener("click", newEvent);
    $("backBtn").addEventListener("click", backToList);
    $("editBtn").addEventListener("click", editEvent);
    $("zoomBtn").addEventListener("click", syncZoom);
    $("recordingBtn").addEventListener("click", addRecording);
    $("promoteBtn").addEventListener("click", function () {
      openPromote().catch(function (e) { notice(e.message, "error"); });
    });
    $("campRefreshBtn").addEventListener("click", function () {
      renderEventCampaigns().catch(function (e) { notice(e.message, "error"); });
    });
    wireOtherActions();
    $("addRegBtn").addEventListener("click", function () { addRegistrant(false); });
    $("walkInBtn").addEventListener("click", function () { addRegistrant(true); });

    $("checkinSearch").addEventListener("input", renderRoster);

    Array.prototype.forEach.call(document.querySelectorAll(".ev__tab"), function (tab) {
      tab.addEventListener("click", function () { showTab(tab.dataset.tab); });
    });

    $("modalClose").addEventListener("click", closeModal);
    $("modalCancel").addEventListener("click", closeModal);
    $("modalSave").addEventListener("click", async function () {
      if (!modalSave) return;
      try { await modalSave(); }
      catch (e) { $("modalMsg").textContent = e.message; }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !$("modal").hidden) closeModal();
    });
  }

  async function boot() {
    wire();
    try {
      state.session = await api("/session");
      $("whoName").textContent = state.session.name || state.session.userName || "";
      $("userCorner").hidden = false;
      $("promoteBtn").hidden = !promoteOn();
      $("otherWrap").hidden = !cancelOn();
      $("campaignsTabBtn").hidden = !promoteOn();
      $("historyTabBtn").hidden = !historyOn();
      $("feedbackTabBtn").hidden = !feedbackOn();
      var fieldData = await api("/fields");
      state.fields = fieldData.fields || [];
      state.links = fieldData.links || [];
      state.presenters = fieldData.presenters || { enabled: false, available: false };
      state.options = fieldData.options || {};
      state.optionLabels = fieldData.optionLabels || {};
      // Event hosting plan step 5: each method's explanation, readiness, and
      // the defaults per audience (EH4, EH5).
      state.hosting = fieldData.hosting || null;
      state.chapterKey = fieldData.chapterKey || "";
      await loadEvents();
      if (!state.session.websiteLive) {
        notice("The public website is not reading from this app yet — events "
             + "here are not visible on the chapter's website.", "warn");
      }
      // A deep link straight to one event — `/events/?event=<id>` — the
      // address the Campaign Management Responses tab uses for a registration
      // (the registrants are on the event's own Registrants tab).
      var wanted = deepLinkedEvent();
      if (wanted) {
        var q = new URLSearchParams(window.location.search);
        var toFeedback = q.get("tab") === "feedback" && feedbackOn();
        if (toFeedback) feedbackOpenId = q.get("response") || null;
        await openEvent(wanted);
        if (toFeedback) showTab("feedback");
      }
    } catch (e) {
      notice(e.message, "error");
    }
  }

  function deepLinkedEvent() {
    try {
      var v = (new URLSearchParams(window.location.search).get("event") || "").trim();
      return /^[A-Za-z0-9]{1,32}$/.test(v) ? v : null;
    } catch (_) { return null; }
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
