/* CBMDiscussion — comments beside a piece of writing under review, each open
 * or dealt with, with or without a picture
 * (prds/179-review-email-templates-plan.md, task 2; RT2, RT3).
 *
 *   var talk = CBMDiscussion.create(host, {
 *     when: function (stamp) -> words,
 *     pictureUrl: function (commentId) -> address,
 *     post: function (text) -> Promise of the comments,
 *     deal: function (commentId, dealt) -> Promise of the comments,
 *     markUp: function (text, button),            // "Mark up …" pressed
 *     picture: function (file, text, button),     // a picture chosen or pasted
 *     markUpLabel: "Mark up this template",
 *     tell: function (title, text),               // a message in a pop-up
 *   });
 *   talk.show({ comments: […], earlier: [{ releasedAt, comments }] }, open)
 *   talk.text() / talk.text("…")                  // the comment being typed
 *   CBMDiscussion.row(comment, o)                 // one comment, to be read only
 *
 * It knows nothing of what is discussed: the page gives it the comments and
 * says what each button does. Every rule is the server's. A redraw never
 * touches the comment being typed. All text is set as text, never as HTML. */
(function () {
  "use strict";
  if (window.CBMDiscussion) return;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function button(label, fn) {
    var b = el("button", "cbm-button cbm-button--secondary", label);
    b.type = "button";
    b.addEventListener("click", function () { fn(b); });
    return b;
  }

  function row(c, o, act) {
    var li = el("li", "cbm-talk__row");
    li.setAttribute("data-comment", c.id);
    var top = el("p", "cbm-talk__top");
    top.appendChild(el("strong", "cbm-talk__who", c.author));
    top.appendChild(document.createTextNode(" · " + o.when(c.at) + " · version " + c.version + " · "));
    top.appendChild(el("span", "cbm-talk__state cbm-talk__state--" + (c.dealt ? "dealt" : "open"), c.dealt ? "Dealt with" : "Open"));
    li.appendChild(top);
    if (c.text) li.appendChild(el("p", "cbm-talk__text", c.text));
    if (c.picture) {
      var src = o.pictureUrl(c.id), img = el("img", "cbm-talk__img");
      img.alt = c.pictureText; img.loading = "lazy"; img.src = src;
      var holder = act ? el("button", "cbm-talk__pic") : el("div", "cbm-talk__pic");
      img.addEventListener("error", function () { holder.replaceWith(el("p", "cbm-talk__none", "The picture could not load. It shows: " + c.pictureText)); });
      if (act) {
        holder.type = "button"; holder.title = "Show the picture large";
        holder.addEventListener("click", function () {
          window.CBMPicture.view({ src: src, title: "Picture by " + c.author + ", version " + c.version, text: c.pictureText, opener: holder })
            .catch(function (e) { o.tell("The picture could not be shown", e.message); });
        });
      }
      holder.appendChild(img);
      li.appendChild(holder);
    }
    if (c.dealt) li.appendChild(el("p", "cbm-talk__by", "Dealt with by " + c.dealtBy + ", " + o.when(c.dealtAt)));
    if (act) li.appendChild(button(c.dealt ? "Open again" : "Mark as dealt with", function (b) { act(c, b); }));
    return li;
  }

  function create(host, o) {
    var busy = false;
    host.textContent = "";
    host.classList.add("cbm-talk");
    var head = el("div", "cbm-panel__head"), title = el("h3", "cbm-panel__title", "Discussion ");
    var count = el("span", "cbm-talk__count");
    title.appendChild(count); head.appendChild(title); host.appendChild(head);
    var body = el("div", "cbm-panel__body cbm-talk__body");
    var list = el("ul", "cbm-talk__list"), none = el("p", "cbm-talk__none", "No comments yet.");
    var write = el("div", "cbm-talk__write"), earlier = el("div", "cbm-talk__earlier");
    [none, list, write, earlier].forEach(function (n) { body.appendChild(n); });
    host.appendChild(body);

    var label = el("label", "cbm-talk__field");
    label.appendChild(el("span", "cbm-talk__label", "Add a comment"));
    var box = el("textarea", "cbm-talk__input"); box.rows = 3; box.maxLength = 4000;
    label.appendChild(box);
    write.appendChild(label);
    write.appendChild(el("p", "cbm-talk__by", "To add a picture made elsewhere, paste it here."));
    var file = el("input"); file.type = "file"; file.accept = "image/png,image/jpeg"; file.hidden = true;
    file.addEventListener("change", function () { if (file.files[0]) use(file.files[0]); });
    var row1 = el("div", "cbm-talk__btns");
    row1.appendChild(button("Post comment", function (b) {
      if (!box.value.trim()) { o.tell("There is no comment to post", "Write your comment first. To post a picture, press " + o.markUpLabel + " or Add a picture."); return; }
      run(b, function () { return o.post(box.value.trim()); }, "The comment was not posted", function (d) {
        box.value = "";
        var last = d.comments[d.comments.length - 1];
        if (last) reveal(last.id);
      });
    }));
    row1.appendChild(button(o.markUpLabel, function (b) { o.markUp(box.value, b); }));
    var add = button("Add a picture", function () { file.value = ""; file.click(); });
    row1.appendChild(add);
    write.appendChild(row1); write.appendChild(file);

    function use(f) { o.picture(f, box.value, add); }
    // A picture is pasted into the comment, or anywhere on the page that is
    // not a field of its own and with no pop-up open.
    document.addEventListener("paste", function (e) {
      if (host.hidden || write.hidden || !host.offsetParent || document.querySelector("dialog[open]")) return;
      var t = e.target;
      if (t !== box && t.closest && t.closest("input, textarea, select, [contenteditable='true'], .jodit-container")) return;
      var f = window.CBMPicture.pasted(e);
      if (f) { e.preventDefault(); use(f); }
    });

    function run(b, call, failed, then) {
      if (busy) return;
      busy = true;
      var done = window.CBMBusy ? window.CBMBusy.start(b) : function () {};
      call().then(function (d) { show(d); if (then) then(d); })
        .catch(function (e) { if (e.message) o.tell(failed, e.message); })
        .finally(function () { busy = false; done(); });
    }
    function act(c, b) {
      run(b, function () { return o.deal(c.id, !c.dealt); }, "The comment was not marked", function () {
        var now = find(c.id), again = now && now.querySelector(":scope > .cbm-button");
        if (again) again.focus();
      });
    }
    function find(id) { return host.querySelector('[data-comment="' + id + '"]'); }
    function reveal(id) { var n = find(id); if (n) n.scrollIntoView({ block: "nearest" }); }

    var was = { comments: [], earlier: [] }, canWrite = false;
    function show(d, open) {
      was = d;
      if (open !== undefined) canWrite = open;
      var openNow = d.comments.filter(function (c) { return !c.dealt; }).length;
      count.textContent = openNow ? openNow + " open" : "";
      list.textContent = "";
      d.comments.forEach(function (c) { list.appendChild(row(c, o, act)); });
      list.hidden = !d.comments.length;
      none.hidden = !canWrite || !!d.comments.length;
      write.hidden = !canWrite;
      var unfolded = !!earlier.querySelector("details[open]");
      earlier.textContent = "";
      if (d.earlier.length) {
        var more = el("details", "cbm-talk__more");
        more.open = unfolded || !canWrite;
        more.appendChild(el("summary", null, "Earlier reviews"));
        d.earlier.forEach(function (r) {
          more.appendChild(el("h4", "cbm-talk__when", "Released " + o.when(r.releasedAt)));
          var ul = el("ul", "cbm-talk__list");
          r.comments.forEach(function (c) { ul.appendChild(row(c, o, act)); });
          more.appendChild(ul);
        });
        earlier.appendChild(more);
      }
      earlier.hidden = !d.earlier.length;
    }
    return { show: show, reveal: reveal, last: function () { return was; },
             text: function (v) { if (v !== undefined) box.value = v; return box.value; } };
  }

  window.CBMDiscussion = { create: create, row: row };
})();
