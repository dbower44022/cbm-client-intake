/* My Profile — every signed-in member edits their own record
 * (prds/my-profile-plan.md, rulings MP1 to MP7; the page was My Mentor
 * Profile, and keeps its address). What the page shows follows the member's
 * own record, decided on the server: a mentor gets every section and the
 * live website preview; a member typed Member the sections about the
 * person; a sign-in with no member record the details kept on its Contact. */
(function () {
  "use strict";
  // A delete asks first, in the shared pop-up (UI-10; Doug, 12-12-26: every
  // delete of data confirms). Without the shared pop-up, it acts as before.
  function askFirst(text, label) {
    if (!window.CBMDialog || !window.CBMDialog.confirm) return Promise.resolve(true);
    return window.CBMDialog.confirm({ title: "Please confirm", text: text, confirm: label, danger: true });
  }


  var API = "/mentorprofile/api";
  var fieldSpec = [];      // [{name,label,type,group,row?,entity?,preview?}]
  var fieldOptions = {};   // {fieldName: [options]}
  var requiredNames = [];  // CRM-required editable fields
  var record = null;       // the loaded profile record
  var kind = "mentor";     // "mentor" | "member" | "signin", from the server
  var hasPreview = false;  // only a mentor has a website page to preview
  var MAX_PHOTO_BYTES = 5 * 1024 * 1024;

  function $(id) { return document.getElementById(id); }
  function show(el) { el.hidden = false; }
  function hide(el) { el.hidden = true; }

  async function api(path, opts) {
    opts = opts || {};
    opts.headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
    opts.credentials = "same-origin";
    // Timeout-wrapped (CBMBusy.fetch): a hung request ends in a readable
    // message instead of silence. Falls back to plain fetch if busy.js
    // somehow did not load.
    var resp = await (window.CBMBusy && CBMBusy.fetch
      ? CBMBusy.fetch(API + path, opts)
      : fetch(API + path, opts));
    var data = null;
    try { data = await resp.json(); } catch (e) {}
    if (!resp.ok) {
      var msg = (data && data.detail) || ("Request failed (" + resp.status + ")");
      var err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  // --- inline images (the session tools' pattern) ---
  // Only the INTERNAL bio fields take images — aboutMentor feeds the public
  // website and the signature goes into outbound email, and neither audience
  // can reach the app's attachment proxy, so those two editors refuse images
  // with a message saying why (see the wysiwyg branch of makeInput and
  // buildSignaturePanel).
  var IMAGE_FIELDS = { mentorProfessionalBio: 1, mentoringWhyInterested: 1 };
  function inlineImgToDisplay(html) {
    return String(html == null ? "" : html).replace(
      /\?entryPoint=attachment&(?:amp;)?id=([A-Za-z0-9_-]+)/g,
      API + "/attachments/$1"
    );
  }
  var _PROXY_RE = new RegExp(
    (API + "/attachments/").replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "([A-Za-z0-9_-]+)", "g"
  );
  function inlineImgToStored(html) {
    return String(html == null ? "" : html).replace(
      _PROXY_RE, "?entryPoint=attachment&amp;id=$1"
    );
  }
  async function uploadInlineImage(dataUri, field) {
    var m = /^data:([^;,]+);base64,(.+)$/.exec(dataUri || "");
    if (!m) return null;
    var r = await api("/inlineimages", {
      method: "POST",
      body: JSON.stringify({
        filename: "pasted-image", contentType: m[1], dataBase64: m[2], field: field,
      }),
    });
    return API + "/attachments/" + r.id;
  }

  // Not signed in: hand off to the portal, which brings the user back here
  // after login (single sign-on — this app has no login form of its own).
  function showLogin() {
    location.href = "/?next=" + encodeURIComponent("/mentorprofile/");
  }
  function showMessage(text) {
    hide($("mainView")); $("msgText").textContent = text; show($("msgView"));
  }
  function bootFail(e) {
    if (e && e.status === 401) { showLogin(); return; }
    if (e && e.status === 403) { showMessage(e.message); return; }
    showMessage("The server isn't responding right now. Please try again in a moment.");
  }

  function notice(text, kind) {
    var n = $("noticeBox"); n.textContent = text;
    n.className = "mp__notice " + (kind === "error" ? "is-error" : kind === "warn" ? "is-warn" : "is-success");
    show(n); n.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  $("logoutBtn").addEventListener("click", async function () {
    try { await api("/logout", { method: "POST" }); } catch (e) {}
    location.href = "/";  // back to the portal sign-in
  });

  // --- boot ---
  async function boot() {
    try {
      var who = await api("/session");
      $("whoName").textContent = who.name || who.userName;
      var result = await api("/profile");
      if (result.ambiguous) {
        showMessage("Your sign-in is on more than one mentor profile, so your profile cannot be shown. Staff have been told.");
        return;
      }
      // Which member this is comes from the server, with the fields that
      // member is shown; nothing here decides it (MP2, MP5).
      kind = result.kind || "mentor";
      hasPreview = kind === "mentor";
      if (hasPreview && who.sharedPreview) useSharedPreview();
      if (hasPreview) {
        $("pageSub").textContent = "Review and update your own information. The preview shows your page on the {{abbr}} website.";
      } else {
        // No website page to preview: the form takes the whole width.
        hide($("previewCol")); hide($("splitter"));
        $("splitGrid").classList.add("mp__split--solo");
      }
      var f = await api("/fields");
      fieldSpec = f.fields || []; fieldOptions = f.options || {}; requiredNames = f.required || [];
      record = result.record || {};
      show($("mainView")); hide($("msgView"));
      renderForm(record);
      if (result.contactLists) ownContactLists(who.name || who.userName || "");
      renderSince(record.mentorStartDate);  // fills the top-bar badge renderForm created
      refreshPreview();
      loadPhoto(record.profilePhotoId);
      buildSignaturePanel();
    } catch (e) { bootFail(e); }
  }

  // --- Email signature (EspoCRM Preferences.signature — its own panel with
  // its own Save: it isn't a profile/Contact field, so it stays outside the
  // main form's whitelist diff). Every compose dialog product-wide seeds this
  // signature into new emails.
  function buildSignaturePanel() {
    var form = $("editForm");
    var sec = document.createElement("section"); sec.className = "mp__group";
    var h = document.createElement("h2"); h.className = "mp__group-h"; h.textContent = "Email signature";
    sec.appendChild(h);
    var help = document.createElement("p"); help.className = "mp__hint";
    help.textContent = "Added to the bottom of every email you compose in the {{abbr}} tools. " +
      "You can still edit or remove it on any individual message.";
    sec.appendChild(help);
    var wrap = document.createElement("div"); wrap.className = "cbm-field";
    // The editor is built once the saved signature arrives, because the
    // Insert-logo button's config (the org logo URL) rides the same response.
    var editor = null;
    function buildEditor(initial, logo) {
      editor = (window.CBMRichText && window.CBMRichText.create(initial, {
        // No uploadImage hook on purpose: a signature rides outbound email,
        // and recipients can reach neither the app's proxy nor the CRM. The
        // logo button inserts a publicly-hosted image instead — the one kind
        // every recipient can display.
        imageBlockedMessage: "Uploaded images can't be included in your email signature, " +
          "so it was removed. Use the Insert logo toolbar button instead.",
        logo: logo,
      })) || makeWysiwyg(initial);
      wrap.appendChild(editor);
    }
    sec.appendChild(wrap);
    var line = document.createElement("div"); line.className = "mp__row";
    var save = document.createElement("button"); save.type = "button";
    save.className = "cbm-button"; save.textContent = "Save signature";
    var status = document.createElement("span"); status.className = "mp__hint"; status.textContent = "";
    line.appendChild(save); line.appendChild(status);
    sec.appendChild(line);
    // Sits above Personal interests (Doug's ruling keeps that one at the
    // very bottom); where a member has no such section, it is the last.
    var last = form.querySelector('[data-group="Personal interests"]');
    if (last) form.insertBefore(sec, last); else form.appendChild(sec);

    function editorValue() {
      return editor._cbmRichText ? editor._cbmRichText.getValue()
        : (editor.querySelector("[contenteditable]") || {}).innerHTML || "";
    }
    api("/signature").then(function (r) {
      buildEditor((r && r.signature) || "", {
        url: (r && r.logoUrl) || "",
        alt: (r && r.logoAlt) || "logo",
      });
    }).catch(function () {
      status.textContent = "Couldn't load your saved signature.";
      buildEditor("", { url: "" });  // still editable; the button explains itself
    });
    save.addEventListener("click", async function () {
      if (!editor) {
        status.textContent = "Your signature is still loading — try again in a moment.";
        return;
      }
      save.disabled = true; status.textContent = "Saving…";
      try {
        await api("/signature", {
          method: "PUT", body: JSON.stringify({ signature: editorValue() }),
        });
        status.textContent = "Signature saved.";
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        status.textContent = e.message || "Couldn't save the signature.";
      } finally { save.disabled = false; }
    });
  }

  // "Mentoring since mm/dd/yyyy" — the read-only badge between the photo and
  // the status toggles in the top bar (staff-set date; hidden when unset).
  function renderSince(dateStr) {
    var el = $("sinceBadge");
    if (!el) return;
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(dateStr || "");
    if (!m || kind !== "mentor") { hide(el); return; }
    el.textContent = "Mentoring since " + m[2] + "/" + m[3] + "/" + m[1];
    show(el);
  }

  // Groups rendered side by side as one two-panel row (left, right).
  var GROUP_PAIRS = { "Contact information": "Personal details" };
  // No line sits under a group's heading (UI-7): what a member needs to know
  // about a field, such as who can see it, is that field's own line (MP6).

  // --- form (stacked groups; `row` packs fields on one line, full width;
  //     the photo + `toggle` fields form the prominent TOP BAR) ---
  function renderForm(m) {
    var form = $("editForm"); form.innerHTML = "";
    // Top bar: photo control (left) + the prominent status toggles (right).
    var photoField = null, toggles = [];
    var rest = [];
    fieldSpec.forEach(function (f) {
      if (f.type === "image") photoField = f;
      else if (f.toggle) toggles.push(f);
      else rest.push(f);
    });
    if (photoField || toggles.length) {
      // One horizontal top row: photo (left) · "Mentoring since" badge
      // (centered, top-aligned) · status toggles (right). renderSince fills
      // the badge after load; it stays hidden with no start date.
      var top = document.createElement("div"); top.className = "mp__topbar";
      if (photoField) top.appendChild(buildPhotoControl(photoField));
      var since = document.createElement("p");
      since.className = "mp__since"; since.id = "sinceBadge"; since.hidden = true;
      top.appendChild(since);
      if (toggles.length) {
        var panel = document.createElement("div"); panel.className = "mp__toggles";
        toggles.forEach(function (f) {
          var t = buildField(f, m[f.name]);
          t.classList.add("mp__toggle");
          panel.appendChild(t);
        });
        top.appendChild(panel);
      }
      form.appendChild(top);
    }
    // Grouped sections (in spec order), with paired groups side by side.
    var groups = {}, order = [];
    rest.forEach(function (f) {
      if (!groups[f.group]) { groups[f.group] = []; order.push(f.group); }
      groups[f.group].push(f);
    });
    function buildGroup(group) {
      var sec = document.createElement("section"); sec.className = "mp__group";
      sec.setAttribute("data-group", group);
      var h = document.createElement("h2"); h.className = "mp__group-h"; h.textContent = group;
      sec.appendChild(h);
      var rows = {}, rowOrder = [];
      groups[group].forEach(function (f) {
        var r = f.row || "_" + f.name;   // no row => its own line
        if (!rows[r]) { rows[r] = []; rowOrder.push(r); }
        rows[r].push(f);
      });
      rowOrder.forEach(function (r) {
        var rowEl = document.createElement("div"); rowEl.className = "mp__row";
        rows[r].forEach(function (f) { rowEl.appendChild(buildField(f, m[f.name])); });
        sec.appendChild(rowEl);
      });
      return sec;
    }
    var consumed = {};
    order.forEach(function (group) {
      if (consumed[group]) return;
      var partner = GROUP_PAIRS[group];
      if (partner && groups[partner]) {
        var cols = document.createElement("div"); cols.className = "mp__cols";
        var left = buildGroup(group); left.classList.add("mp__cols-main");
        var right = buildGroup(partner); right.classList.add("mp__cols-side");
        cols.appendChild(left); cols.appendChild(right);
        form.appendChild(cols);
        consumed[partner] = true;
      } else {
        form.appendChild(buildGroup(group));
      }
    });
    // One delegated listener drives the live preview (checkboxes fire change,
    // text/wysiwyg fire input).
    form.addEventListener("input", refreshPreview);
    form.addEventListener("change", refreshPreview);
    // Paste a whole address into Street and it splits across City/State/ZIP.
    // Its writes are bubbling input events, so the preview above refreshes for
    // a parsed address exactly as it does for a typed one.
    if (window.CBMAddress) window.CBMAddress.attachByFields(form, "address");
  }

  // === My own emails, phones and postal addresses (#136, task 8) ==============
  // Where the server says a member's details are kept as lists, it sends no
  // single Email, Phone or address box, and the member's own emails, phones
  // and postal addresses are drawn in their place by the shared piece
  // /shared/contact-details.js: the same lists and the same actions as on
  // every screen that edits a contact. The endpoints name no contact: the
  // server uses the member's own. Each action saves at once and opens its own
  // pop-up; none is one of the form's fields, so Save changes never carries
  // them. The piece and its stylesheet load the first time they are needed.
  var contactDetailsPiece = null;
  function loadContactDetailsPiece() {
    if (window.CBMContactDetails) return Promise.resolve();
    if (contactDetailsPiece) return contactDetailsPiece;
    contactDetailsPiece = new Promise(function (resolve, reject) {
      var css = document.createElement("link"); css.rel = "stylesheet"; css.href = "/shared/contact-details.css";
      document.head.appendChild(css);
      var js = document.createElement("script"); js.src = "/shared/contact-details.js";
      js.onload = function () { resolve(); };
      js.onerror = function () { contactDetailsPiece = null; reject(new Error("not loaded")); };
      document.head.appendChild(js);
    });
    return contactDetailsPiece;
  }
  function ownContactLists(name) {
    var group = $("editForm").querySelector('[data-group="Contact information"]');
    if (!group) return;
    var block = document.createElement("div"); block.className = "mp__cdetails";
    var host = document.createElement("div");
    var help = document.createElement("p"); help.className = "mp__seen";
    help.textContent = "A change to these lists is saved when you confirm it. Save changes is for the boxes above. " +
      "Fellow members can see your primary email, your primary phone and the city of your primary address. " +
      "Your chapter email address is kept by staff and is not in these lists.";
    block.appendChild(host); block.appendChild(help);
    group.appendChild(block);
    loadContactDetailsPiece().then(function () {
      window.CBMContactDetails.mount(host, {
        contactName: name,
        request: function (method, path, body) {
          return api("/contactdetails" + (path || ""), { method: method, body: body ? JSON.stringify(body) : undefined });
        },
        signIn: showLogin,
      });
    }, function () {
      var p = document.createElement("p"); p.className = "mp__seen";
      p.textContent = "Your emails, phones and postal addresses could not load. Reload the page and try again.";
      host.appendChild(p);
    });
  }

  function buildField(f, value) {
    var wrap = document.createElement("div");
    wrap.className = "cbm-field field-" + f.type + " fname-" + f.name;
    var label = document.createElement("label"); label.setAttribute("for", "f_" + f.name);
    label.textContent = f.label;
    if (requiredNames.indexOf(f.name) >= 0) {
      var star = document.createElement("span"); star.className = "cbm-required"; star.textContent = " *";
      label.appendChild(star);
    }
    var input = makeInput(f, value);
    input.id = "f_" + f.name; input.dataset.field = f.name; input.dataset.type = f.type;
    // Snapshot the initial (normalized) value so Save can send only changed
    // fields — re-sending an unchanged value that has drifted out of its CRM
    // enum options would 400 the whole update.
    input.dataset.original = JSON.stringify(readField(input));
    if (f.type === "bool") {
      wrap.className += " cbm-field--check";
      var lab = document.createElement("label");
      lab.appendChild(input); lab.appendChild(document.createTextNode(" " + f.label));
      wrap.appendChild(lab); seenLine(wrap, f, input); return wrap;
    }
    wrap.appendChild(label); wrap.appendChild(input); seenLine(wrap, f, input); return wrap;
  }

  // Who can see a field, in one line under it (MP6; UI-28's field help). The
  // words come with the field from the server, so the page and the save
  // whitelist read one list.
  function seenLine(wrap, f, input) {
    // `note` is the same line for a field one team alone reads.
    var words = f.seen || f.note;
    if (!words) return;
    var line = document.createElement("p");
    line.className = "mp__seen"; line.id = "seen_" + f.name; line.textContent = words;
    wrap.appendChild(line);
    if (input) input.setAttribute("aria-describedby", line.id);
  }

  // --- WYSIWYG editor (contenteditable + minimal toolbar; no external deps) ---
  var WYSIWYG_BUTTONS = [
    { title: "Bold", label: "<b>B</b>", cmd: "bold" },
    { title: "Italic", label: "<i>I</i>", cmd: "italic" },
    { title: "Underline", label: "<u>U</u>", cmd: "underline" },
    { title: "Bulleted list", label: "&bull;", cmd: "insertUnorderedList" },
    { title: "Numbered list", label: "1.", cmd: "insertOrderedList" },
    { title: "Link", label: "Link", cmd: "createLink" },
    { title: "Remove formatting", label: "Clear", cmd: "removeFormat" },
  ];

  // Strip dangerous markup before loading CRM HTML into a contenteditable or
  // the preview (scripts won't run via innerHTML, but on* handlers /
  // javascript: URLs can).
  function sanitizeHtml(html) {
    var tmp = document.createElement("div"); tmp.innerHTML = html || "";
    Array.prototype.forEach.call(tmp.querySelectorAll("script,style,iframe,object,embed,link,meta"), function (n) { n.remove(); });
    Array.prototype.forEach.call(tmp.querySelectorAll("*"), function (n) {
      Array.prototype.slice.call(n.attributes).forEach(function (a) {
        var name = a.name.toLowerCase(), val = (a.value || "").replace(/\s/g, "").toLowerCase();
        if (name.indexOf("on") === 0) n.removeAttribute(a.name);
        else if ((name === "href" || name === "src") && val.indexOf("javascript:") === 0) n.removeAttribute(a.name);
      });
    });
    return tmp.innerHTML;
  }

  function makeWysiwyg(value) {
    var el = document.createElement("div"); el.className = "wysiwyg";
    var area = document.createElement("div");
    area.className = "wysiwyg__area"; area.contentEditable = "true";
    area.innerHTML = sanitizeHtml(value == null ? "" : String(value));
    var bar = document.createElement("div"); bar.className = "wysiwyg__toolbar";
    WYSIWYG_BUTTONS.forEach(function (b) {
      var btn = document.createElement("button");
      btn.type = "button"; btn.className = "wysiwyg__btn"; btn.title = b.title; btn.innerHTML = b.label;
      // mousedown preventDefault keeps the editor's selection while clicking.
      btn.addEventListener("mousedown", function (ev) { ev.preventDefault(); });
      btn.addEventListener("click", function () {
        if (b.cmd === "createLink") {
          // UI-10: the link's address is asked in a pop-up when the pop-ups
          // are on; the selection is kept and put back before the link is made.
          var sel = window.getSelection();
          var range = sel && sel.rangeCount ? sel.getRangeAt(0).cloneRange() : null;
          var makeLink = function (url) {
            if (!url) return;
            if (range) { var s2 = window.getSelection(); s2.removeAllRanges(); s2.addRange(range); }
            document.execCommand("createLink", false, url);
          };
          if (window.CBMDialog) {
            var box = document.createElement("input");
            box.type = "url"; box.value = "https://"; box.style.width = "100%";
            box.setAttribute("aria-label", "Link address");
            window.CBMDialog.open({ title: "Add a link", size: "compact", body: box,
              actions: [{ label: "Add link", main: true, run: function () { makeLink(box.value.trim()); } }] });
          } else {
            makeLink(window.prompt("Link URL:", "https://")); // ui-10-fallback
          }
        } else {
          document.execCommand(b.cmd, false, null);
        }
      });
      bar.appendChild(btn);
    });
    el.appendChild(bar); el.appendChild(area);
    return el;
  }

  function makeInput(f, value) {
    var el;
    if (f.type === "enum") {
      el = document.createElement("select");
      var opts = (f.options || fieldOptions[f.name] || []).slice();
      // Keep an existing value selectable even if it's not in the list.
      if (value != null && value !== "" && opts.indexOf(value) < 0) opts.unshift(value);
      if (opts.indexOf("") < 0) opts.unshift("");  // allow clearing
      opts.forEach(function (o) { el.appendChild(new Option(o === "" ? "(none)" : o, o)); });
      el.value = value == null ? "" : value;
    } else if (f.type === "multiEnum") {
      el = document.createElement("div"); el.className = "checkgrid";
      var sel = value || [];
      var opts2 = (fieldOptions[f.name] || []).slice();
      // A stored value that drifted out of the options still renders selected,
      // so a save can't silently drop it.
      sel.forEach(function (v) { if (opts2.indexOf(v) < 0) opts2.push(v); });
      opts2.forEach(function (o) {
        var lab = document.createElement("label"); lab.className = "checkgrid__opt";
        var cb = document.createElement("input"); cb.type = "checkbox"; cb.value = o; cb.checked = sel.indexOf(o) >= 0;
        lab.appendChild(cb); lab.appendChild(document.createTextNode(" " + o));
        el.appendChild(lab);
      });
    } else if (f.type === "bool") {
      el = document.createElement("input"); el.type = "checkbox"; el.checked = !!value;
    } else if (f.type === "int") {
      el = document.createElement("input"); el.type = "number"; el.value = (value == null) ? "" : value;
    } else if (f.type === "date") {
      el = document.createElement("input"); el.type = "date"; el.value = value || "";
    } else if (f.type === "wysiwyg") {
      // Standard editor (shared CBMRichText/Jodit); legacy contenteditable
      // only if the vendored script failed to load. onInput drives the live
      // website preview — Jodit toolbar actions don't fire a native bubbling
      // "input", so the form's delegated listener alone would miss them.
      var richOpts = { onInput: refreshPreview };
      if (IMAGE_FIELDS[f.name]) {
        // Internal bio fields hold images: the editor works in display form
        // (proxy URLs); collectChanges rewrites back to the stored form.
        value = inlineImgToDisplay(value);
        richOpts.uploadImage = function (dataUri) { return uploadInlineImage(dataUri, f.name); };
      } else {
        richOpts.imageBlockedMessage =
          "Images can't be used in this field — it appears on the public " +
          "website, which can't display them — so it was removed.";
      }
      el = (window.CBMRichText && window.CBMRichText.create(value, richOpts)) || makeWysiwyg(value);
    } else if (f.type === "text") {
      el = document.createElement("textarea"); el.rows = f.rows || 2; el.value = value == null ? "" : value;
    } else if (f.type === "url") {
      el = document.createElement("input"); el.type = "url"; el.value = value == null ? "" : value;
      el.placeholder = f.placeholder || "https://www.linkedin.com/in/…";
    } else {
      el = document.createElement("input"); el.type = "text"; el.value = value == null ? "" : value;
    }
    return el;
  }

  function readField(el) {
    var t = el.dataset.type;
    if (t === "multiEnum") return Array.prototype.map.call(el.querySelectorAll("input:checked"), function (c) { return c.value; });
    if (t === "bool") return el.checked;
    if (t === "int") return el.value === "" ? null : Number(el.value);
    if (t === "date") return el.value || null;
    if (t === "wysiwyg") {
      if (el._cbmRichText) return el._cbmRichText.getValue();
      var a = el.querySelector(".wysiwyg__area");
      if (!a) return "";
      return a.textContent.trim() === "" ? "" : a.innerHTML;  // empty -> "" not "<br>"
    }
    return el.value;
  }

  function currentFormValues() {
    var v = {};
    Array.prototype.forEach.call($("editForm").querySelectorAll("[data-field]"), function (el) {
      v[el.dataset.field] = readField(el);
    });
    return v;
  }

  function rebaseline() {
    // Re-baseline the change snapshots to the just-saved state, so a later edit
    // that reverts a field to its render-time value is still sent.
    Array.prototype.forEach.call($("editForm").querySelectorAll("[data-field]"), function (el) {
      el.dataset.original = JSON.stringify(readField(el));
    });
  }

  // --- save (diffed: only fields the user actually changed) ---
  function collectChanges() {
    var changes = {};
    Array.prototype.forEach.call($("editForm").querySelectorAll("[data-field]"), function (el) {
      var v = readField(el);
      if (JSON.stringify(v) !== el.dataset.original) {
        // Editors work in display form; the CRM stores the entryPoint form.
        changes[el.dataset.field] = typeof v === "string" ? inlineImgToStored(v) : v;
      }
    });
    return changes;
  }

  function missingRequired(values) {
    var labels = [];
    requiredNames.forEach(function (name) {
      var v = values[name];
      var empty = v == null || v === "" || (Array.isArray(v) && !v.length);
      if (!empty) return;
      var spec = fieldSpec.filter(function (f) { return f.name === name; })[0];
      labels.push(spec ? spec.label : name);
    });
    return labels;
  }

  $("saveBtn").addEventListener("click", async function () {
    var missing = missingRequired(currentFormValues());
    if (missing.length) {
      notice("Please complete: " + missing.join(", ") + ".", "error");
      return;
    }
    var changes = collectChanges();
    if (!Object.keys(changes).length) { notice("Nothing to save — you haven't changed anything.", "success"); return; }
    $("saveBtn").disabled = true;
    try {
      var result = await api("/profile", { method: "PUT", body: JSON.stringify({ changes: changes }) });
      record = (result && result.record) || record;
      rebaseline();
      // Non-fatal server-side notes (e.g. a drifted option dropped rather than
      // failing the save) — the save succeeded, but the user should know.
      if (result.warnings && result.warnings.length) {
        notice("Saved, with a note: " + result.warnings.join(" "), "warn");
      } else {
        notice("Saved. Your profile is up to date.", "success");
      }
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice(e.message, "error");
    } finally { $("saveBtn").disabled = false; }
  });

  // --- photo (uploaded immediately, outside the Save diff) ---
  function buildPhotoControl(photoSpec) {
    var wrap = document.createElement("div"); wrap.className = "cbm-field mp__photo-field";
    var label = document.createElement("label"); label.textContent = "Profile photo";
    var box = document.createElement("div"); box.className = "mp__photo-box";
    var img = document.createElement("img");
    img.id = "photoThumb"; img.alt = "Your profile photo"; img.hidden = true;
    var ph = document.createElement("div"); ph.className = "mp__photo-ph"; ph.id = "photoPh";
    ph.textContent = "No photo yet";
    var controls = document.createElement("div"); controls.className = "mp__photo-controls";
    var file = document.createElement("input");
    file.type = "file"; file.id = "photoFile"; file.accept = "image/jpeg,image/png,image/webp,image/gif";
    var removeBtn = document.createElement("button");
    removeBtn.type = "button"; removeBtn.className = "cbm-button cbm-button--secondary mp__photo-remove";
    removeBtn.id = "photoRemove"; removeBtn.textContent = "Remove photo"; removeBtn.hidden = true;
    var help = document.createElement("span"); help.className = "cbm-help";
    help.textContent = "JPEG, PNG, WebP, or GIF up to 5 MB. The photo saves immediately when you choose it.";
    controls.appendChild(file); controls.appendChild(removeBtn);
    box.appendChild(img); box.appendChild(ph);
    wrap.appendChild(label); wrap.appendChild(box); wrap.appendChild(controls); wrap.appendChild(help);
    seenLine(wrap, photoSpec || {}, null);
    file.addEventListener("change", onPhotoPicked);
    removeBtn.addEventListener("click", onPhotoRemove);
    return wrap;
  }

  function setPhotoSrc(src) {
    // The hero photo circle keeps its gradient background when there is no
    // image — exactly what the live page's onerror fallback shows.
    ["photoThumb", "pvPhoto"].forEach(function (id) {
      var img = $(id); if (!img) return;
      if (src) { img.src = src; show(img); } else { img.removeAttribute("src"); hide(img); }
    });
    var thumbPh = $("photoPh"), removeBtn = $("photoRemove");
    if (thumbPh) thumbPh.hidden = !!src;
    if (removeBtn) removeBtn.hidden = !src;
    if (sharedPreview) refreshPreview();
  }

  function loadPhoto(photoId) {
    // ?v= busts the browser cache after an upload (the server sends no-store
    // anyway, but the query keeps the two <img> elements honest).
    setPhotoSrc(photoId ? API + "/photo?v=" + encodeURIComponent(photoId) : null);
  }

  async function onPhotoPicked(ev) {
    var input = ev.target;
    var f = input.files && input.files[0];
    if (!f) return;
    if (["image/jpeg", "image/png", "image/webp", "image/gif"].indexOf(f.type) < 0) {
      notice("Please choose a JPEG, PNG, WebP, or GIF image.", "error"); input.value = ""; return;
    }
    if (f.size > MAX_PHOTO_BYTES) {
      notice("That image is too large — please use one under 5 MB.", "error"); input.value = ""; return;
    }
    var prev = $("photoThumb").hidden ? null : $("photoThumb").src;
    var reader = new FileReader();
    reader.onload = async function () {
      var dataUrl = String(reader.result || "");
      setPhotoSrc(dataUrl);  // instant local preview while the upload runs
      var b64 = dataUrl.slice(dataUrl.indexOf(",") + 1);
      try {
        var result = await api("/photo", {
          method: "POST",
          body: JSON.stringify({ filename: f.name, contentType: f.type, dataBase64: b64 }),
        });
        record.profilePhotoId = result.profilePhotoId;
        loadPhoto(result.profilePhotoId);
        notice("Photo saved.", "success");
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        setPhotoSrc(prev);  // revert the optimistic preview
        notice(e.message, "error");
      } finally { input.value = ""; }
    };
    reader.readAsDataURL(f);
  }

  async function onPhotoRemove() {
    if (!(await askFirst("Remove your photo? Your profile shows no photo until you add one.", "Remove photo"))) return;
    try {
      await api("/photo", { method: "DELETE" });
      record.profilePhotoId = null;
      setPhotoSrc(null);
      notice("Photo removed.", "success");
    } catch (e) {
      if (e.status === 401) { showLogin(); return; }
      notice(e.message, "error");
    }
  }

  // --- live website preview (an exact copy of the live page's markup/CSS;
  //     this fill logic mirrors the page's own rendering) ---
  // Absolute external URL for a stored link value — a bare "linkedin.com/…"
  // would otherwise resolve relative to this app's own path.
  function externalHref(v) {
    v = String(v || "").trim();
    return /^https?:\/\//i.test(v) ? v : "https://" + v;
  }

  // The website's expertise list: one row per value — gold dot + bold navy
  // label (the site splits "Label: description" on the first colon; plain
  // enum values have no description, which its script also handles).
  function buildExpertiseList(values) {
    var container = $("pvExpertise"); container.innerHTML = "";
    if (!values.length) return;
    var ul = document.createElement("ul");
    ul.className = "cbm-expertise-list";
    values.forEach(function (item) {
      var li = document.createElement("li");
      li.className = "cbm-expertise-item";
      var dot = document.createElement("div");
      dot.className = "cbm-expertise-dot"; dot.setAttribute("aria-hidden", "true");
      var textWrap = document.createElement("div");
      var colonIndex = item.indexOf(":");
      var label = colonIndex > -1 ? item.substring(0, colonIndex).trim() : item;
      var desc = colonIndex > -1 ? item.substring(colonIndex + 1).trim() : "";
      var labelEl = document.createElement("span");
      labelEl.className = "cbm-expertise-label";
      labelEl.textContent = label + (desc ? ":" : "");
      textWrap.appendChild(labelEl);
      if (desc) {
        var descEl = document.createElement("span");
        descEl.className = "cbm-expertise-desc";
        descEl.textContent = " " + desc;
        textWrap.appendChild(descEl);
      }
      li.appendChild(dot); li.appendChild(textWrap);
      ul.appendChild(li);
    });
    container.appendChild(ul);
  }

  // The About box: the wysiwyg's sanitized HTML; a plain-text value (no tags)
  // is wrapped in <p> so it takes the site's paragraph styling.
  function fillAbout(value) {
    var html = sanitizeHtml(value == null ? "" : String(value)).trim();
    if (html && html.indexOf("<") !== 0) html = "<p>" + html + "</p>";
    $("pvAbout").innerHTML = html;
  }

  // --- the shared preview (MENTOR_PREVIEW_SHARED): the application draws the
  //     page with the website's own renderer, from the unsaved form values ---
  var sharedPreview = false, sharedSeq = 0, sharedTimer = null;

  function useSharedPreview() {
    sharedPreview = true;
    hide($("pvCard")); show($("pvShared"));
    var link = document.createElement("link");
    link.rel = "stylesheet"; link.href = API + "/preview.css";
    link.addEventListener("load", fitPreview);
    document.head.appendChild(link);
    $("pvNote").textContent = "Your page exactly as the website's Find a Mentor shows it "
      + "(desktop layout, scaled to fit). It updates as you type.";
  }

  function renderShared(v) {
    clearTimeout(sharedTimer);
    sharedTimer = setTimeout(async function () {
      var seq = ++sharedSeq;
      var values = Object.assign({}, record || {}, v);
      try {
        var res = await api("/preview", { method: "POST", body: JSON.stringify({ values: values }) });
        if (seq !== sharedSeq) return;  // a later keystroke already asked again
        var box = $("pvShared");
        box.innerHTML = res.html || "";
        Object.keys(res.colors || {}).forEach(function (slug) {
          box.style.setProperty("--wp--preset--color--" + slug, res.colors[slug]);
        });
        fitPreview();
      } catch (e) {
        if (e.status === 401) { showLogin(); return; }
        notice("The preview could not be drawn: " + e.message, "error");
      }
    }, 250);
  }

  function refreshPreview() {
    if (!hasPreview) return;  // a member has no website page (MP2)
    var v = currentFormValues();
    // Unpublished banner + dimmed page (the preview still renders).
    var published = !!v.publicProfile;
    $("pvUnpub").hidden = published;
    $("pvViewport").classList.toggle("is-unpublished", !published);
    if (sharedPreview) { renderShared(v); return; }
    // Hero: name + title
    var first = (v.firstName || "").trim();
    var name = (first + " " + (v.lastName || "").trim()).trim();
    $("pvName").textContent = name || "Your Name";
    $("pvHeadline").textContent = (v.mentorTitle || "").trim();
    // Left column: ABOUT {FIRST} label + short summary (feature-gated field —
    // no editor input until the CRM has it; fall back to the loaded record)
    var aboutWho = "About" + (first ? " " + first : "");
    $("pvAboutLabel").textContent = aboutWho;
    var summary = ("mentorSummary" in v ? v.mentorSummary : (record && record.mentorSummary)) || "";
    $("pvSummary").textContent = summary;
    $("pvSummary").hidden = !summary.trim();
    // LinkedIn: the site renders the button even without a URL — mirror that,
    // but only navigate when a real link is set.
    var li = (v.cLinkedInProfile || "").trim();
    var liBtn = $("pvLinkedin");
    if (li) liBtn.setAttribute("href", externalHref(li));
    else liBtn.setAttribute("href", "");
    // Industry Experience box (semicolon-joined, like the site's post meta)
    var ind = v.industryExperience || [];
    $("pvIndustries").textContent = ind.join("; ");
    $("pvIndustryBox").hidden = !ind.length;
    // Right column: expertise list + About box
    buildExpertiseList(v.areaOfExpertise || []);
    $("pvAboutHead").textContent = aboutWho;
    fillAbout(v.aboutMentor);
    // Bottom panel: "Ready to Connect with {first}?"
    $("pvConnectHead").textContent = "Ready to Connect" + (first ? " with " + first : "") + "?";
    fitPreview();
  }

  // Render the page at the site's 1200px desktop width, scaled to the pane.
  var PV_PAGE_WIDTH = 1200;
  function fitPreview() {
    var vp = $("pvViewport"), sc = $("pvScale");
    if (!vp || !sc) return;
    var w = vp.clientWidth;
    if (!w) return;
    var k = Math.min(1, w / PV_PAGE_WIDTH);
    sc.style.transform = "scale(" + k + ")";
    vp.style.height = Math.ceil(sc.offsetHeight * k) + "px";
  }
  window.addEventListener("resize", fitPreview);
  if (window.ResizeObserver) {
    new ResizeObserver(fitPreview).observe($("pvViewport"));
  }

  // The preview is a rendering, not a navigation surface: its links stay
  // inert, except a real LinkedIn URL (useful to verify) which opens new-tab.
  $("pvCard").addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest("a");
    if (!a) return;
    var isLinkedIn = a.id === "pvLinkedin" && (a.getAttribute("href") || "").trim();
    if (!isLinkedIn) ev.preventDefault();
  });
  // The shared preview: only an outside address (the LinkedIn button) opens,
  // in a new tab; the website's own links go nowhere from here.
  $("pvShared").addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest("a");
    if (!a) return;
    ev.preventDefault();
    var href = a.getAttribute("href") || "";
    if (/^https:\/\//i.test(href)) window.open(href, "_blank", "noopener");
  });

  // --- drag splitter (resize the form/preview split; full-width layout) ---
  (function setupSplitter() {
    var sp = $("splitter"), grid = $("splitGrid");
    if (!sp || !grid) return;
    var dragging = false;
    function clampedWidth(clientX) {
      var rect = grid.getBoundingClientRect();
      var min = 320, max = Math.max(min, rect.width * 0.75);
      return Math.min(max, Math.max(min, clientX - rect.left));
    }
    function onMove(e) {
      if (!dragging) return;
      grid.style.setProperty("--mp-left", clampedWidth(e.clientX) + "px");
      fitPreview();  // keep the scaled page fitted while the pane resizes
      e.preventDefault();
    }
    function stop() {
      if (!dragging) return;
      dragging = false; document.body.classList.remove("mp--resizing");
      fitPreview();
    }
    sp.addEventListener("pointerdown", function (e) {
      dragging = true; document.body.classList.add("mp--resizing"); e.preventDefault();
    });
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", stop);
    window.addEventListener("pointercancel", stop);
  })();

  boot();
})();
