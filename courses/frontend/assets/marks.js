/* A help answer drawn with its marks (training courses phase 5): Claude
   writes **bold**, *italic* and `code`. The text is escaped first, so only
   those three marks can become markup. Shared by the course page's help
   panel and the training report, so the two always draw an answer alike. */
(function () {
  "use strict";
  function html(text) {
    return String(text || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;")
      .replace(/\*\*([^*\n]+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`\n]+?)`/g, "<code>$1</code>")
      .replace(/(^|[^*\w])\*([^*\n]+?)\*(?![*\w])/g, "$1<em>$2</em>");
  }
  window.CBMCourseMarks = { html: html };
})();
