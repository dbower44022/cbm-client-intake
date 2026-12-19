/* CBMView — a View screen built for reading (UI-STANDARDS.md UI-24, UI-25;
 * the pilot of prds/ui-standards-build-plan.md phase 5, behind UI_PILOT).
 *
 *   CBMView.render(container, payload, {
 *     onEdit: function () { ... },        // the Edit button; omitted when not editable
 *     draft: { savedAt, onReview },       // the "Unsaved changes" line (UI-28)
 *     highlight: ["phoneNumber", ...],    // fields just saved, briefly highlighted
 *     contactsTab: function () { ... },   // the related-records summary's button
 *   });
 *
 * The payload is directory/viewservice.view_payload's: name, status, facts,
 * groups of items {name, label, kind, value, always, attention}, contacts.
 * Labels sit above strong values; an empty ALWAYS field reads "Not set", in
 * amber words when it matters; long text has its own full-width section; the
 * record's bookkeeping comes last and muted. Text is never parsed as HTML.
 */
(function () {
  "use strict";
  if (window.CBMView) return;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  var F = function () { return window.CBMFormat; };

  // The status chip's colour, from UI-6's fixed meanings.
  function tone(v) {
    var s = String(v || "").toLowerCase();
    if (/^(active|approved|accepted|current)/.test(s)) return "green";
    if (/(risk|overdue|declined|rejected|lost)/.test(s)) return "red";
    if (/(hold|pending|waiting|candidate|new|assigned|provisional)/.test(s)) return "amber";
    return "navy";
  }
  function chip(text, t) { return el("span", "cbm-view__chip cbm-tone--" + (t || "navy"), text); }

  // How long ago a date was, in years and months: "2 years ago".
  function since(day) {
    var d = new Date(String(day).slice(0, 10) + "T12:00:00");
    if (isNaN(d.getTime())) return "";
    var now = new Date(), months = (now.getFullYear() - d.getFullYear()) * 12 + now.getMonth() - d.getMonth();
    if (now.getDate() < d.getDate()) months -= 1;
    if (months < 0) return "";
    // Under one whole month: "this month" only while the date is in the
    // current calendar month; Nov 24 on Dec 19 is "less than a month ago" (#133).
    if (months < 1) {
      return now.getFullYear() === d.getFullYear() && now.getMonth() === d.getMonth()
        ? "this month" : "less than a month ago";
    }
    if (months < 12) return months + (months === 1 ? " month ago" : " months ago");
    var y = Math.floor(months / 12);
    return y + (y === 1 ? " year ago" : " years ago");
  }
  // A combined value's parts (the mentor screen's pause, dues, training…):
  // text, {date} drawn in the member's date format, {since} as the date and
  // how long ago. Dates are never formatted by hand (UI-32).
  function partsText(parts) {
    return (parts || []).map(function (pt) {
      if (pt == null) return "";
      if (typeof pt === "string") return pt;
      if (pt.date) return F() ? F().date(String(pt.date).slice(0, 10)) : String(pt.date).slice(0, 10);
      if (pt.since) {
        var when = F() ? F().date(String(pt.since).slice(0, 10)) : String(pt.since).slice(0, 10);
        var ago = since(pt.since);
        return ago ? when + ", " + ago : when;
      }
      return "";
    }).join("");
  }

  function valueNode(item) {
    var v = item.value;
    var box = el("div", "cbm-view__v");
    if (v == null) {
      box.classList.add("cbm-view__v--unset");
      box.textContent = "Not set";
      if (item.attention) {
        box.textContent = "";
        box.appendChild(chip(item.attention, "amber"));
      }
      return box;
    }
    switch (item.kind) {
      case "parts":
        box.textContent = partsText(v.parts);
        if (v.tone) box.classList.add("cbm-view__v--" + v.tone);
        break;
      case "count":
        // A count against its limit: "2 of 3 clients", with a small bar.
        var nouns = String(v.noun || "item|items").split("|");
        var n = v.n == null ? null : Number(v.n), of = v.of == null || Number(v.of) === -1 ? null : Number(v.of);
        box.appendChild(document.createTextNode(n == null ? "Not counted" :
          (of != null ? n + " of " + of + " " + (of === 1 ? nouns[0] : nouns[1] || nouns[0])
                      : n + " " + (n === 1 ? nouns[0] : nouns[1] || nouns[0]))));
        if (n != null && of) {
          var bar = el("span", "cbm-view__bar"), fill = el("span", "cbm-view__barfill");
          fill.style.width = Math.min(100, Math.round(100 * n / of)) + "%";
          if (n >= of) fill.classList.add("cbm-view__barfill--full");
          bar.appendChild(fill); box.appendChild(bar);
        }
        break;
      case "file":
        if (item.href) {
          var fl = el("a", "cbm-view__link", String(v.name || "Open"));
          fl.href = item.href; fl.target = "_blank"; fl.rel = "noopener";
          box.appendChild(fl);
        } else box.textContent = String(v.name || "");
        break;
      case "money":
        var amt = Number(v.amount);
        box.textContent = F() && F().money && !isNaN(amt) && (v.currency || "USD") === "USD"
          ? F().money(amt) : String(v.amount) + " " + (v.currency || "");
        break;
      case "link":
        // A related record: its name, a link to its page when it has one.
        if (item.href) {
          var ln = el("a", "cbm-view__link", String(v.name || ""));
          ln.href = item.href;
          if (item.newTab) { ln.target = "_blank"; ln.rel = "noopener"; }
          box.appendChild(ln);
        } else box.textContent = String(v.name || "");
        break;
      case "multi":
        (Array.isArray(v) ? v : [v]).forEach(function (x) { box.appendChild(chip(String(x), "navy")); });
        box.classList.add("cbm-view__v--chips");
        break;
      case "address":
        var addr = el("address", "cbm-view__addr");
        (Array.isArray(v) ? v : [String(v)]).forEach(function (line, i) {
          if (i) addr.appendChild(document.createElement("br"));
          addr.appendChild(document.createTextNode(line));
        });
        box.appendChild(addr);
        break;
      case "email":
        if (window.CBMQuickMail && window.CBMQuickMail.emailLink) box.appendChild(window.CBMQuickMail.emailLink(String(v)));
        else box.textContent = String(v);
        break;
      case "url":
        var href = /^https?:\/\//i.test(v) ? String(v) : "https://" + v;
        var a = el("a", "cbm-view__link", String(v).replace(/^https?:\/\//i, "").replace(/\/$/, ""));
        a.href = href; a.target = "_blank"; a.rel = "noopener";
        box.appendChild(a);
        break;
      case "phone":
        box.textContent = F() ? F().phone(String(v)) : String(v);
        break;
      case "date":
        box.textContent = F() ? F().date(String(v).slice(0, 10)) : String(v).slice(0, 10);
        break;
      case "datetime":
        box.textContent = F() ? F().dateTime(v) : String(v);
        break;
      case "bool":
        box.textContent = v ? "Yes" : "No";
        break;
      case "longtext":
        box.classList.add("cbm-view__v--long");
        box.textContent = String(v);
        break;
      default:
        box.textContent = Array.isArray(v) ? v.join(", ") : String(v);
    }
    return box;
  }

  function render(container, p, opts) {
    opts = opts || {};
    container.textContent = "";
    var root = el("div", "cbm-view" + (p.compact ? " cbm-view--compact" : ""));

    // The header: who or what this is, and how it is doing.
    var head = el("div", "cbm-view__head");
    var who = el("div", "cbm-view__who");
    if (p.photo) {
      var img = el("img", "cbm-view__photo"); img.src = p.photo; img.alt = "";
      img.addEventListener("error", function () { img.remove(); });
      who.appendChild(img);
    }
    var title = el("h2", "cbm-view__name", p.name || "");
    who.appendChild(title);
    if (p.status) who.appendChild(chip(String(p.status.value), tone(p.status.value)));
    head.appendChild(who);
    if ((p.facts || []).length) {
      var facts = el("div", "cbm-view__facts");
      p.facts.forEach(function (f) {
        var v = Array.isArray(f.value) ? f.value.join(", ") : String(f.value);
        facts.appendChild(el("span", "cbm-view__fact", v));
      });
      head.appendChild(facts);
    }
    // Facts at a glance inside the header, in columns with almost no labels
    // (the mentor screen, Doug 12-13-26): a bare value needs none, a short
    // muted tag says what the rest are ("Chapter", "Birthday"); a column may
    // carry a small title ("Personal interests"). Empty ALWAYS values read
    // "<label> not set".
    if ((p.header || []).length) {
      var hg = el("div", "cbm-view__headcols"), cols = {};
      p.header.forEach(function (item) {
        var c = String(item.col || 1);
        if (!cols[c]) {
          cols[c] = el("div", "cbm-view__headcol");
          var t = (p.headerTitles || {})[c];
          if (t) cols[c].appendChild(el("div", "cbm-view__headtitle", t));
        }
        var line = el("div", "cbm-view__headline");
        line.setAttribute("data-field", item.name);
        if (item.value == null) {
          line.appendChild(el("span", "cbm-view__headunset", (item.label || "") + " not set"));
        } else {
          if (item.tag) line.appendChild(el("span", "cbm-view__headtag", item.tag));
          if (item.kind === "url" && item.label) {
            var u = String(item.value), a = el("a", "cbm-view__link", item.label);
            a.href = /^https?:\/\//i.test(u) ? u : "https://" + u; a.target = "_blank"; a.rel = "noopener";
            line.appendChild(a);
          } else line.appendChild(valueNode(item));
        }
        if ((opts.highlight || []).indexOf(item.name) >= 0) line.classList.add("cbm-view__item--saved");
        cols[c].appendChild(line);
      });
      Object.keys(cols).sort().forEach(function (k) { hg.appendChild(cols[k]); });
      head.appendChild(hg);
    }
    var acts = el("div", "cbm-view__acts");
    // UI-8: Edit is never hidden. Without permission, a click says why.
    if (opts.onEdit) {
      var edit = el("button", "cbm-view__edit", "Edit");
      edit.type = "button";
      edit.addEventListener("click", function () {
        if (p.editable) { opts.onEdit(); return; }
        if (window.CBMDialog) {
          window.CBMDialog.message({ title: "Edit",
            text: "You do not have permission to edit " + (p.name || "this record") +
              ". Ask a staff administrator if you need it." });
        }
      });
      acts.appendChild(edit);
    }
    if (opts.extraActions) acts.appendChild(opts.extraActions);
    head.appendChild(acts);
    root.appendChild(head);

    // Anything needing attention, under the name (UI-6's colours, UI-25).
    if ((p.alerts || []).length) {
      var alerts = el("div", "cbm-view__alerts");
      p.alerts.forEach(function (a) {
        alerts.appendChild(el("span", "cbm-view__alert cbm-tone--" + (a.tone || "amber"), partsText(a.parts)));
      });
      root.appendChild(alerts);
    }

    // Unsaved changes (UI-28).
    if (opts.draft) {
      var line = el("div", "cbm-view__draft");
      var when = F() && opts.draft.savedAt ? F().dateTime(opts.draft.savedAt) : "earlier";
      line.appendChild(el("span", null, "Unsaved changes from " + when));
      var rev = el("button", "cbm-view__draftbtn", "Review and save");
      rev.type = "button";
      rev.addEventListener("click", opts.draft.onReview);
      line.appendChild(rev);
      root.appendChild(line);
    }

    // The groups, in reading order.
    (p.groups || []).forEach(function (g) {
      var sec = el("section", "cbm-view__group" + (g.long ? " cbm-view__group--long" : "") + (g.muted ? " cbm-view__group--muted" : ""));
      sec.appendChild(el("h3", "cbm-view__gtitle", g.title));
      var grid = el("dl", "cbm-view__grid");
      g.items.forEach(function (item) {
        var cell = el("div", "cbm-view__item" + (item.kind === "longtext" ? " cbm-view__item--wide" : ""));
        cell.setAttribute("data-field", item.name);
        var dt = el("dt", "cbm-view__l", item.label);
        var dd = el("dd", "cbm-view__dd");
        dd.appendChild(valueNode(item));
        cell.appendChild(dt); cell.appendChild(dd);
        if ((opts.highlight || []).some(function (n) { return n === item.name || n.indexOf(item.name) === 0; })) {
          cell.classList.add("cbm-view__item--saved");
        }
        grid.appendChild(cell);
      });
      sec.appendChild(grid);
      // The muted bookkeeping goes last; everything else in order.
      root.appendChild(sec);
    });

    // Related records, summed up (UI-25).
    if (p.contacts) {
      var rel = el("section", "cbm-view__group");
      rel.appendChild(el("h3", "cbm-view__gtitle", "People"));
      var n = p.contacts.length;
      var sum = el("p", "cbm-view__related", n ? (n + (n === 1 ? " contact: " : " contacts: ") +
        p.contacts.slice(0, 3).map(function (c) { return c.name; }).join(", ") + (n > 3 ? " and " + (n - 3) + " more" : "")) : "No contacts yet.");
      rel.appendChild(sum);
      if (n && opts.contactsTab) {
        var go = el("button", "cbm-view__relbtn", "Open the Contacts tab");
        go.type = "button";
        go.addEventListener("click", opts.contactsTab);
        rel.appendChild(go);
      }
      var muted = root.querySelector(".cbm-view__group--muted");
      root.insertBefore(rel, muted || null);
    }

    container.appendChild(root);
    setTimeout(function () {
      root.querySelectorAll(".cbm-view__item--saved").forEach(function (c) { c.classList.remove("cbm-view__item--saved"); });
    }, 2500);
    return root;
  }

  window.CBMView = { render: render, tone: tone };
})();
