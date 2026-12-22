/* The one way a page writes a CSV cell: text is written as text.
 *
 * The page-side twin of core/csv_safe.py, for the files a page builds itself
 * (the activity page's export, Who attended). CBMCsv.text(v) is the value
 * with a leading apostrophe where a spreadsheet program would otherwise read
 * it as something to work out; numbers and telephone numbers are left as they
 * are. CBMCsv.cell(v) is that, quoted for a CSV file. The two files hold one
 * rule, kept alike by tests/test_csv_safe.py. */
(function (root) {
  "use strict";
  // eslint-disable-next-line no-control-regex
  var LEAD = /^[\x00-\x20\x7f-\xa0\u1680\u2000-\u200f\u2028-\u202f\u205f-\u2064\u3000\ufeff]*/;
  var SIGNS = "=+-@\uff1d\uff0b\uff0d\uff20";
  var NUMBER = /^[+-](?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?$/;
  // A number written with hyphens alone is left out on purpose: a spreadsheet
  // does the subtraction and the number is lost.
  var PHONE = new RegExp("^\\+(?:[0-9]{7,15}" +
    "|[0-9]{1,3}(?: [0-9]{2,4}){2,4}" +
    "|[0-9]{1,3} ?\\([0-9]{2,4}\\) ?[0-9]{3,4}[ -]?[0-9]{3,4})$");

  function text(v) {
    if (v == null) return "";
    if (typeof v === "number" || typeof v === "boolean") return String(v);
    var s = String(v);
    var lead = LEAD.exec(s)[0], rest = s.slice(lead.length);
    if (/[\t\r]/.test(lead)) return "'" + s;
    if (rest && SIGNS.indexOf(rest.charAt(0)) >= 0) {
      var body = rest.replace(/ +$/, "");
      if (!NUMBER.test(body) && !PHONE.test(body)) return "'" + s;
    }
    return s;
  }

  function cell(v) {
    var s = text(v);
    return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }

  root.CBMCsv = { text: text, cell: cell };
})(typeof window !== "undefined" ? window : globalThis);
