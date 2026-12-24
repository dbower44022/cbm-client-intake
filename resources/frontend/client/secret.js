/* The secret of a client's link leaves the page's address at once (#158, task
 * 8): /resources/c/<secret> becomes /resources/c/#<secret>. What follows the #
 * is never sent to a server, and no log and no error report names it, while a
 * bookmark, a reload and a copied address keep working. It runs before every
 * other script of the page. */
(function () {
  "use strict";
  var at = "/resources/c/", p = location.pathname;
  if (p.indexOf(at) === 0 && p.length > at.length) {
    history.replaceState(null, "", at + "#" + p.slice(at.length));
  }
})();
