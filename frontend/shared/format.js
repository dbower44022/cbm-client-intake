/* CBMFormat — dates, times and numbers in one style on every screen
 * (UI-STANDARDS.md UI-32), and the fixed formats copying uses (UI-21).
 * prds/ui-standards-build-plan.md phase 4; loaded while UI_GRIDS is on.
 *
 *   CBMFormat.date(value)            "Dec 9, 2026" (or the member's choice)
 *   CBMFormat.date(value, {weekday}) "Wed, Dec 9, 2026"
 *   CBMFormat.time(value)            "2:30 PM"
 *   CBMFormat.dateTime(value)        "Dec 9, 2026, 2:30 PM"
 *   CBMFormat.day(value)             "Today", "Yesterday", "Tomorrow" or the date
 *   CBMFormat.ago(value)             "2 days ago" under a week old, else the date
 *   CBMFormat.duration(minutes)      "1 hr 30 min", "45 min"
 *   CBMFormat.number(n)              "1,234"
 *   CBMFormat.money(n, {cents})      "$1,234.50" / "$12,000"
 *   CBMFormat.percent(fraction)      "45%"
 *   CBMFormat.count(n, "client")     "1 client", "3 clients"
 *   CBMFormat.phone(text)            "(216) 555-0123"
 *   CBMFormat.copyDate(value)        "12/09/2026" — the copied form, never the member's choice
 *   CBMFormat.copyDateTime(value)    "12/09/2026 2:30 PM"
 *
 * A value is a Date, a CRM stamp ("2026-12-09 19:30:00", UTC with no
 * offset), a date-only "2026-12-09" (a calendar day, never shifted), or
 * epoch milliseconds. The member's date format is the preference
 * ui.dateFormat: "short" (the default), "numeric" or "iso".
 */
(function (root) {
  "use strict";
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  var choice = "short";

  function toDate(v) {
    if (v == null || v === "") return null;
    if (v instanceof Date) return isNaN(v) ? null : v;
    if (typeof v === "number") return new Date(v);
    var s = String(v).trim();
    var dOnly = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
    if (dOnly) return new Date(+dOnly[1], +dOnly[2] - 1, +dOnly[3]);
    var crm = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?$/.exec(s);
    if (crm) return new Date(Date.UTC(+crm[1], +crm[2] - 1, +crm[3], +crm[4], +crm[5], +(crm[6] || 0)));
    var d = new Date(s);
    return isNaN(d) ? null : d;
  }
  function pad(n) { return (n < 10 ? "0" : "") + n; }

  function date(v, opts) {
    var d = toDate(v);
    if (!d) return "";
    var out;
    if (choice === "numeric") out = pad(d.getMonth() + 1) + "/" + pad(d.getDate()) + "/" + d.getFullYear();
    else if (choice === "iso") out = d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
    else out = MONTHS[d.getMonth()] + " " + d.getDate() + ", " + d.getFullYear();
    return opts && opts.weekday ? DAYS[d.getDay()] + ", " + out : out;
  }
  function time(v, opts) {
    var d = toDate(v);
    if (!d) return "";
    var h = d.getHours(), m = d.getMinutes();
    var t = ((h % 12) || 12) + ":" + pad(m) + " " + (h < 12 ? "AM" : "PM");
    if (opts && opts.zone) {
      try {
        var z = new Intl.DateTimeFormat("en-US", { timeZoneName: "short" }).formatToParts(d)
          .filter(function (p) { return p.type === "timeZoneName"; })[0];
        if (z) t += " " + z.value.replace(/^E[SD]T$/, "ET").replace(/^C[SD]T$/, "CT")
          .replace(/^M[SD]T$/, "MT").replace(/^P[SD]T$/, "PT");
      } catch (e) { /* no zone name */ }
    }
    return t;
  }
  function dateTime(v, opts) {
    var d = toDate(v);
    return d ? date(d, opts) + ", " + time(d, opts) : "";
  }
  function startOfDay(d) { return new Date(d.getFullYear(), d.getMonth(), d.getDate()); }
  function day(v, opts) {
    var d = toDate(v);
    if (!d) return "";
    var diff = Math.round((startOfDay(d) - startOfDay(new Date())) / 86400000);
    if (diff === 0) return "Today";
    if (diff === -1) return "Yesterday";
    if (diff === 1) return "Tomorrow";
    return date(d, opts);
  }
  function ago(v) {
    var d = toDate(v);
    if (!d) return "";
    var s = (Date.now() - d.getTime()) / 1000;
    if (s < 0 || s >= 7 * 86400) return date(d);
    if (s < 60) return "less than a minute ago";
    if (s < 3600) return count(Math.floor(s / 60), "minute") + " ago";
    if (s < 86400) return count(Math.floor(s / 3600), "hour") + " ago";
    return count(Math.floor(s / 86400), "day") + " ago";
  }
  function duration(minutes) {
    var m = Math.round(Number(minutes) || 0);
    var h = Math.floor(m / 60), r = m % 60;
    if (!h) return r + " min";
    return h + " hr" + (r ? " " + r + " min" : "");
  }
  function number(n) {
    var x = Number(n);
    return isNaN(x) ? "" : x.toLocaleString("en-US", { maximumFractionDigits: 2 });
  }
  function money(n, opts) {
    var x = Number(n);
    if (isNaN(x)) return "";
    var cents = opts && opts.cents != null ? opts.cents : Math.round(x * 100) % 100 !== 0;
    return (x < 0 ? "-$" : "$") + Math.abs(x).toLocaleString("en-US",
      { minimumFractionDigits: cents ? 2 : 0, maximumFractionDigits: cents ? 2 : 0 });
  }
  function percent(f) {
    var x = Number(f);
    return isNaN(x) ? "" : Math.round(x * 100) + "%";
  }
  function count(n, noun, plural) {
    var x = Number(n) || 0;
    return number(x) + " " + (x === 1 ? noun : (plural || noun + "s"));
  }
  function phone(text) {
    var s = String(text || "").trim();
    if (/^\+(?!1)/.test(s)) return s;
    var digits = s.replace(/\D/g, "");
    if (digits.length === 11 && digits[0] === "1") digits = digits.slice(1);
    if (digits.length !== 10) return s;
    return "(" + digits.slice(0, 3) + ") " + digits.slice(3, 6) + "-" + digits.slice(6);
  }
  function copyDate(v) {
    var d = toDate(v);
    return d ? pad(d.getMonth() + 1) + "/" + pad(d.getDate()) + "/" + d.getFullYear() : "";
  }
  function copyDateTime(v) {
    var d = toDate(v);
    if (!d) return "";
    var h = d.getHours(), m = d.getMinutes();
    var hasTime = h || m;
    return copyDate(d) + (hasTime ? " " + ((h % 12) || 12) + ":" + pad(m) + " " + (h < 12 ? "AM" : "PM") : "");
  }

  function setChoice(c) { if (c === "short" || c === "numeric" || c === "iso") choice = c; }

  root.CBMFormat = {
    date: date, time: time, dateTime: dateTime, day: day, ago: ago, duration: duration,
    number: number, money: money, percent: percent, count: count, phone: phone,
    copyDate: copyDate, copyDateTime: copyDateTime, toDate: toDate,
    choice: function () { return choice; }, setChoice: setChoice,
  };

  // The member's chosen date format (My Settings, UI-30), read once.
  // Staff and mentor pages only (they load textsize.js); public pages have
  // no member to ask.
  function readChoice() {
    if (!root.document.querySelector('script[src*="textsize.js"]')) return;
    root.fetch("/api/portal/preferences/ui.dateFormat", { headers: { Accept: "application/json" }, credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d && d.value) setChoice(d.value); })
      .catch(function () {});
  }
  if (root.fetch && root.document && root.location && /^https?:/.test(root.location.protocol)) {
    if (root.document.readyState === "loading") root.document.addEventListener("DOMContentLoaded", readChoice);
    else readChoice();
  }
})(typeof window !== "undefined" ? window : globalThis);
