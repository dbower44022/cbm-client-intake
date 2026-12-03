# Putting the chapter applications on your website — a guide for chapters

Last Updated: 12-03-26 01:00 · Revision 0.1 — change log at the end.

**For:** whoever looks after your chapter's public website, on any platform.
**Status:** Draft. Written for Boston Business Mentors (Squarespace) first; the
Squarespace and Wix steps are to be checked on a real site before this
revision becomes 1.0.

Your chapter's applications — the system the Association runs for you, at an
address such as `https://apps.yourchapter.org` — include public pages: the
forms people fill in to ask for a mentor, volunteer, partner or fund you, the
newsletter signup, and the events page. This guide says what those pages are,
what your website needs to show them, and how to put them on a site built
with Squarespace, WordPress, Wix, Google Sites or plain HTML.

Two words used throughout:

- **Your applications' address** — the web address of your chapter
  applications, written below as `APPS-ADDRESS` (for Boston,
  `apps.bbmentors.org`). Put your own in its place everywhere.
- **Embedding** — showing one of our pages *inside* a page of your website,
  in a frame, so the visitor never leaves your site. The alternative is a
  **link**, which opens our page on its own.

---

## 1. What we offer

### 1.1 The five forms

Each form saves what the visitor types straight into your chapter's CRM, and
the right person in your chapter sees it there.

| Form | Its address | What it creates in your CRM |
|---|---|---|
| Request a Mentor | `https://APPS-ADDRESS/client-intake/` | The business, the person, a client profile and an engagement waiting for a mentor |
| Volunteer as a mentor | `https://APPS-ADDRESS/volunteer/` | The person and a mentor profile to review |
| Ask a question | `https://APPS-ADDRESS/info-request/` | The person and an information request to answer |
| Become a partner | `https://APPS-ADDRESS/partner/` | The organization, its contact and a partner profile |
| Become a funder | `https://APPS-ADDRESS/sponsor/` | The organization, its contact and a funder profile |

Every form ends with a consent box linking to your chapter's four policy
pages (section 2), so those must exist first.

### 1.2 The newsletter signup

`https://APPS-ADDRESS/newsletter/` records the person in your CRM with their
newsletter consent. It is switched on by the Association when you ask
(section 2); until then the address answers *not found*.

### 1.3 The events page

`https://APPS-ADDRESS/webinars/` lists your chapter's public workshops and
webinars, each with its own registration page. It is ready to link to today.

### 1.4 Links that credit someone

- **A partner's referral link.** Each partner has its own Request a Mentor
  link, which credits the partner with every client it sends. Your Partner
  Management team copies it from the partner's record and gives it to them.
- **Campaign links.** Your marketing team makes trackable links in Marketing
  Management, one per place you post one (a newsletter, a flyer, a social
  post), and sees which ones bring people in.

### 1.5 Pages inside a WordPress template site

A chapter whose website is the Association's WordPress template also gets,
through the template's add-on, **Find a Mentor** (the mentor directory and a
page per mentor) and **Events** drawn inside its own pages, in its own
colours. On other platforms these are not yet available as embedded pages:
link to the events page instead (1.3); the mentor directory is in section 6.

---

## 2. What to send the Association first

Your chapter's administrator enters these in the applications' System
Settings; send them to whoever does that for you. Nothing appears correctly
on your site until the first three are in.

1. **Your website's addresses**, scheme and host only, every form of it that
   visitors use, such as `https://www.yourchapter.org` and
   `https://yourchapter.org`. **Only these addresses may embed the forms**: a
   frame on any other site stays blank, which protects your forms from being
   shown on someone else's site.
2. **The addresses of your four policy pages**: client code of conduct, mentor
   code of ethics, terms of use, privacy policy. The forms' consent box links
   to them.
3. **Your website's colours and fonts**: background, text, your main brand
   colour and its lighter tint, and the heading and body fonts. Embedded forms
   take these, so they look like part of your site.
4. **Your public details**: contact email, phone, mailing address, EIN,
   donation page address, social media links and your logo's address.
5. **Whether you want the newsletter signup** (1.2).

Once these are in, the administrator switches on **Forms in website frames**
(and the newsletter signup if wanted). Then embedding works.

---

## 3. Embedding a form: the one piece of code

Every platform below puts the same thing on your page: a frame showing the
form, and, where the platform allows it, a few lines of script that let the
frame grow to the form's height.

**The frame.** Add `?embed=1` to the form's address: the form then drops its
own heading, footer and background and takes your site's colours and fonts.

```html
<iframe src="https://APPS-ADDRESS/client-intake/?embed=1"
        title="Request a mentor"
        style="width:100%; border:0; min-height:1100px"
        loading="lazy"></iframe>
```

**The height script** (once per page, however many forms the page holds).
Each form tells the page holding it how tall it is; this listens and sizes
the frame, so it never shows a scroll bar of its own:

```html
<script>
window.addEventListener("message", function (e) {
  if (e.origin !== "https://APPS-ADDRESS") return;
  var d = e.data || {};
  if (d.type !== "cmw:frame-height" || !d.height) return;
  var frames = document.getElementsByTagName("iframe");
  for (var i = 0; i < frames.length; i++) {
    if (frames[i].contentWindow === e.source) frames[i].style.height = d.height + "px";
  }
});
</script>
```

**Without the script** the form still works: the frame keeps its
`min-height` and scrolls inside itself when the form is taller. Pick a height
that fits the form's first screen.

**A link instead** — a button or menu item pointing at the form's own address
(without `?embed=1`) — works on every platform with no setup at all.

---

## 4. Platform by platform

### 4.1 Squarespace

1. Edit the page, add a block, and choose **Code** (or **Embed**, then *Code
   snippet*). The exact menu names depend on your Squarespace version.
2. Paste the frame (section 3) and, below it, the height script.
3. Save, then view the page *outside* the editor: Squarespace does not run
   scripts while you edit.

Squarespace runs scripts in a Code block only on plans that allow custom code
(not yet checked against Squarespace's current plans). On a plan that does
not, paste the frame alone and give it a `min-height` that fits the form.
For the events page and the newsletter, add a button or a navigation link.

### 4.2 WordPress

- **The Association's template:** nothing to paste. The template's add-on
  holds the forms, Find a Mentor and Events; your setup follows the chapter
  deployment guide's stage 13.
- **Any other WordPress site:** add a **Custom HTML** block and paste the
  frame and the height script. A site administrator's account is needed to
  save a script.

### 4.3 Wix

Add **Embed code** (*Embed HTML* or *Custom embed*), choose *Code*, and paste
the frame. Wix places the code inside a frame of its own, so the height
script cannot reach your page (inferred from how Wix embeds, not yet
checked): set the embed element's height to fit the form instead, or use a
link.

### 4.4 Google Sites

**Insert → Embed → Embed code**, paste the frame. As on Wix, the height
script cannot reach the page; size the embed by dragging it, or use a link.

### 4.5 A plain HTML site, or anything else

Paste the frame where the form should appear and the height script once
before `</body>`. Any platform that accepts HTML accepts these.

---

## 5. Check it works

1. **On a computer and a phone,** open each page holding a form. The form
   should show in your colours, with no grey heading of its own, and grow to
   its full length without a scroll bar inside it (or scroll inside a fixed
   frame, where the platform cannot run the script).
2. **Send one test** through each form, marked TEST in its name field, and
   ask your chapter's administrator to confirm it reached the CRM — and to
   delete it.
3. **A blank frame** means your site's address is missing from the addresses
   in section 2, item 1: send the address you see in your browser's address
   bar.
4. **A form in the wrong colours** means the colours (section 2, item 3) are
   not entered yet.

---

## 6. Coming later

These are planned; none can be switched on yet. When each arrives, this guide
gains its section and your administrator switches it on.

- **Our Partners** — a page listing the organizations that partner with your
  chapter, drawn from the partner records your Partner Management team keeps,
  with each partner's description and website.
- **Our Sponsors** (funders) — the same for the organizations that fund you,
  drawn from your funder records, so a new funder appears once its record says
  so.
- **Client Stories** — short accounts of businesses your mentors have helped,
  published only with the client's permission.
- **Recordings** — past webinars' recordings from your chapter's YouTube
  channel, beside the events page. Available today on the WordPress template
  once your YouTube key is set up.
- **Find a Mentor on any platform** — the mentor directory and each mentor's
  page as an embed for Squarespace, Wix and plain HTML sites, as the WordPress
  template has today.
- **Events inside your own page** on any platform, in place of the link.

If your chapter wants one of these sooner, tell the Association: what your
chapter needs decides the order.

---

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-03-26 01:00 | Claude (Claude Code) | First draft (Doug, 12-03-26: a chapter-facing guide for many chapters and platforms, with a section on future pages). The addresses, the `?embed=1` behaviour, the height message and the address check were read from the applications' code; the Squarespace, Wix and Google Sites behaviour is from their general documentation and is still to be checked on a real site. |
